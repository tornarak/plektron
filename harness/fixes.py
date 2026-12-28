"""A page's lines put right before its text is in, and the numbers they go by.

**A fix is a row over the machine's lines, never a change to them**: `mz/ocr/` is made again
by any run of `lines predict`, and what a person said about it must outlive that. The
editor's rows are `gt/lines/<page>.json` and an agent's `llm/lines/<page>.json`:

- `add`: a printed line the machine missed, by its `box`;
- `split`: the `line` with this box is two, parted at x `at`;
- `box`: the `line` with this box ends at `to`;
- `drop`: the `line` with this box is no printed line;
- `move`: the `line` with this box is read straight `before` or `after` that one.

**A row names a line by its place on the page, never by number or id**: lines found again
use the same numbers for other lines. A row whose line is no longer there is not applied,
and `unfit` lists it. The editor's rows go on first, and an agent's does not touch a line one
of them made or changed. Boxes are in raster pixels.

**Numbers.** Until somebody starts to read a page its lines are numbered down the page.
Then answers hang on them, so `freeze` writes the order down in `review/PP-NNN/lines.json`,
which only `rekey` changes; a line added later goes after the last. Once the page is in the
text (`gt/ocr/`, `llm/ocr/`) the number is the line's place in that file.
"""
from __future__ import annotations

import json
from pathlib import Path

from .atomic import write_atomic
from .layout import stem_for
from .refs import norm_ref

ED = "ed"
GT_LINES, LLM_LINES = "gt/lines", "llm/lines"
CORR_ID_PREFIX = "corr_"
#: Two boxes are one line where they share this much of what they cover together.
SAME = 0.6


# ------------------------------------------------------------------------ the rows

def store_of(by: str) -> str:
    return GT_LINES if by == ED else LLM_LINES


def fixes_path(ref: str, root: Path, by: str = ED) -> Path:
    return Path(root) / store_of(by) / f"{stem_for(norm_ref(ref), root)}.json"


def _read(p: Path) -> dict:
    from .corrections import read_rulings
    return read_rulings(p)


def load(ref: str, root: Path) -> list[dict]:
    """The page's rows, the editor's and then agents', each with its `by` and the `page`
    size its boxes are in."""
    out = []
    for by in (ED, "model"):
        doc = _read(fixes_path(ref, root, by))
        out += [{**r, "by": ED if by == ED else r["by"], "page": doc["page"]}
                for r in doc.get("fixes", ())]
    return out


def said(row: dict) -> dict:
    """What a row says, whoever says it."""
    return {k: v for k, v in row.items() if k not in ("by", "page")}


def write(ref: str, rows: list[dict], root: Path, by: str) -> Path:
    """Replace the rows of one store; none takes the file away."""
    p = fixes_path(ref, root, by)
    if not rows:
        p.unlink(missing_ok=True)
        return p
    from .zones import raster_size
    size = rows[0].get("page") or list(raster_size(ref, root))
    drop = ("page", "by") if by == ED else ("page",)
    kept = [{k: v for k, v in r.items() if k not in drop} for r in rows]
    p.parent.mkdir(parents=True, exist_ok=True)
    body = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in kept)
    write_atomic(p, f'{{"page": {json.dumps(list(size))}, "fixes": [\n{body}\n]}}\n')
    return p


def change(ref: str, root: Path, by: str, add: dict | None = None,
           drop: dict | None = None) -> None:
    """Put a row in, or take one out, keeping the numbers of a page being read."""
    held = being_read(ref, root)
    if held:
        freeze(ref, root)
    rows = [r for r in load(ref, root) if store_of(r["by"]) == store_of(by)]
    if drop is not None:
        rows.remove(drop)
    if add is not None:
        rows.append({**add, "by": by})
    write(ref, rows, root, by)
    if held:
        _extend(ref, root)


# --------------------------------------------------------------------------- place

def overlap(a, b) -> float:
    """What two `(x0, y0, x1, y1)` share of what they cover together."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    both = w * h
    return both / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - both)


def inside(a, b) -> bool:
    """Whether `a`'s centre lies in `b`."""
    x, y = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
    return b[0] <= x <= b[2] and b[1] <= y <= b[3]


def covers(a, b) -> bool:
    """Whether `a` has `b`'s centre and most of its width."""
    return inside(b, a) and min(a[2], b[2]) - max(a[0], b[0]) >= 0.8 * (b[2] - b[0])


def box_of(rec: dict, sx: float = 1.0, sy: float = 1.0) -> tuple | None:
    if None in (rec.get("hpos"), rec.get("vpos"), rec.get("width"), rec.get("height")):
        return None
    return (rec["hpos"] * sx, rec["vpos"] * sy, (rec["hpos"] + rec["width"]) * sx,
            (rec["vpos"] + rec["height"]) * sy)


def match(old: list[tuple | None], new: list[tuple | None]) -> dict[int, int]:
    """Which of `new` is which of `old`, by place: the closest pairs first, each once."""
    pairs = sorted(((overlap(a, b), i, j) for i, a in enumerate(old) if a
                    for j, b in enumerate(new) if b and inside(a, b)), reverse=True)
    out: dict[int, int] = {}
    for share, i, j in pairs:
        if share >= SAME and i not in out and j not in out.values():
            out[i] = j
    return out


# ------------------------------------------------------------------------- applying

class _Page:
    """A page's records with its rows going on, in raster pixels throughout."""

    def __init__(self, recs: list[dict], size: tuple[float, float], page: list[int]):
        self.recs = recs
        self.sx, self.sy = (p / a if a else 1.0 for p, a in zip(page, size, strict=True))
        self.past: dict[str, list[tuple]] = {}
        self.hit: list[tuple[dict, str]] = []

    def box(self, rec: dict) -> tuple | None:
        return box_of(rec, self.sx, self.sy)

    def at(self, box, past: bool = False) -> dict | None:
        """The line at `box`; with `past`, also one that was there before another row."""
        best, share = None, 0.0
        for r in self.recs:
            if (b := self.box(r)) and (s := overlap(b, box)) >= SAME and s > share:
                best, share = r, s
        # Where a line is now comes first: another may have stood there before it.
        for r in self.recs if past and best is None else ():
            for b in self.past.get(r["line_id"], ()):
                if (s := overlap(b, box)) >= SAME and s > share:
                    best, share = r, s
        return best

    def set(self, rec: dict, box, by: str) -> None:
        """Give a record this box, and every shape that follows from it."""
        if was := self.box(rec):
            self.past.setdefault(rec["line_id"], []).append(was)
        x0, x1 = (round(v / self.sx) for v in (box[0], box[2]))
        y0, y1 = (round(v / self.sy) for v in (box[1], box[3]))
        base = (rec.get("baseline") or "").split()
        y = int(float(base[1])) if len(base) > 1 else y1
        y = y if y0 < y <= y1 else y1
        rec.update(hpos=x0, vpos=y0, width=x1 - x0, height=y1 - y0, fixed=by,
                   baseline=f"{x0} {y} {x1} {y}",
                   points=f"{x0} {y0} {x1} {y0} {x1} {y1} {x0} {y1}")

    def new(self, ident: str, box, by: str) -> dict:
        rec = {"index": None, "line_id": ident, "block_id": f"{ident}_block", "zone": "",
               "text": "", "baseline": None, "src": "corr", "in_figdesc": None,
               "in_graphic": None, "figdesc_straddle": None}
        self.set(rec, box, by)
        self.recs.append(rec)
        return rec

    def apply(self, row: dict) -> bool:
        by = row["by"]
        if row["op"] == "add":
            if any(r["line_id"] == row["id"] or (b := self.box(r))
                   and (inside(b, row["box"]) or inside(row["box"], b)) for r in self.recs):
                return False
            self.new(row["id"], row["box"], by)
            self.hit.append((row, row["id"]))
            return True
        # What the editor has put right, an agent's row no longer changes.
        rec = self.at(row["line"])
        if rec is None or (by != ED and rec.get("fixed") == ED):
            return False
        if row["op"] == "drop":
            self.recs.remove(rec)
        elif row["op"] == "box":
            self.set(rec, row["to"], by)
        else:
            x0, y0, x1, y1 = self.box(rec)
            if not x0 < row["at"] < x1:
                return False
            self.set(rec, (x0, y0, row["at"], y1), by)
            rec["text"] = ""
            right = self.new(row["id"], (row["at"], y0, x1, y1), by)
            right["baseline"] = " ".join(
                (str(right["hpos"]), (y := rec["baseline"].split()[1]),
                 str(right["hpos"] + right["width"]), y))
        self.hit.append((row, rec["line_id"]))
        return True


def page_size(page) -> tuple[float, float]:
    """An ALTO `Page`'s own size, or nothing where it has none."""
    return ((float(page.get("WIDTH") or 0), float(page.get("HEIGHT") or 0))
            if page is not None else (0.0, 0.0))


def laid_page(recs: list[dict], page, size: list[int]) -> _Page:
    """`recs`, read off the ALTO `page`, ready to take boxes given at `size`."""
    return _Page(recs, page_size(page), size)


def states(ref: str, root: Path) -> list[list[dict]]:
    """The page's rows as they stand, and as they stood before the last of either store, the
    last two, and so on back to none. Rows are only added at the end, so a review of the page
    was made over one of these."""
    rows = load(ref, root)
    ed = [r for r in rows if r["by"] == ED]
    agents = rows[len(ed):]
    return [ed[:i] + agents[:j] for i, j in sorted(
        ((i, j) for i in range(len(ed) + 1) for j in range(len(agents) + 1)),
        key=lambda n: -sum(n))]


def lay(recs: list[dict], ref: str, root: Path, size: tuple[float, float], order,
        rows: list[dict] | None = None
        ) -> tuple[list[dict], list[dict], list[tuple[dict, str]]]:
    """The machine's records with the page's rows on them, in `order`'s order and then the
    rows' own: `(records, the rows that fit nothing, each other row and the line it hit)`.
    `size` is the file's own page size; `rows` stand in for the page's own."""
    rows = load(ref, root) if rows is None else rows
    if not rows:
        return order(recs), [], []
    page = _Page(recs, size, rows[0]["page"])
    left = [r for r in rows if r["op"] != "move"]
    # One row may make the line another names, whoever wrote either.
    while hit := next((r for r in left if page.apply(r)), None):
        left.remove(hit)
    out = order(page.recs)
    page.recs = out
    # Last said, last obeyed: the editor's.
    for row in sorted((r for r in rows if r["op"] == "move"), key=lambda r: r["by"] == ED):
        side = "before" if "before" in row else "after"
        rec, by = page.at(row["line"], past=True), page.at(row[side], past=True)
        if rec is None or by is None or rec is by:
            left.append(row)
            continue
        out.remove(rec)
        out.insert(out.index(by) + (side == "after"), rec)
        rec["fixed"] = row["by"]
        page.hit.append((row, rec["line_id"]))
    for rank, r in enumerate(out):
        r["y_rank"] = rank
    return out, left, page.hit


def _machine(ref: str, root: Path):
    """The machine's page as it stands, laid with its rows: `lay`'s answer."""
    from lxml import etree

    from .lines import _alto_records, reading_order
    p = machine_alto(ref, root)
    if not p.exists():
        return [], load(ref, root), []
    tree = etree.parse(str(p))
    return lay(_alto_records(tree), ref, root,
               page_size(tree.getroot().find(".//{*}Page")), reading_order)


def machine_alto(ref: str, root: Path) -> Path:
    return Path(root) / "mz" / "ocr" / f"{stem_for(norm_ref(ref), root)}.xml"


def unfit(ref: str, root: Path) -> list[dict]:
    """The rows whose line is not on the page any more, or an `add` over a line the machine
    has found since. None once a page is checked text: they are in it."""
    from .readings import GT_RANK, text_source
    if not load(ref, root):
        return []
    path, rank = text_source(ref, root)
    if path.exists() and rank == GT_RANK:
        return []
    return [{k: v for k, v in r.items() if k != "page"} for r in _machine(ref, root)[1]]


def hits(ref: str, root: Path) -> list[tuple[dict, str]]:
    """Each row that is on the page and the `@ID` of the line it acts on."""
    return _machine(ref, root)[2]


# ------------------------------------------------------------------------- numbers

def numbers_path(ref: str, root: Path) -> Path:
    return Path(root) / "review" / norm_ref(ref) / "lines.json"


def numbers(ref: str, root: Path) -> list[list] | None:
    """`[id, x0, y0, x1, y1]` for each line of a page being read, a line's number its place;
    None where nobody has started."""
    p = numbers_path(ref, root)
    return json.loads(p.read_text(encoding="utf-8"))["lines"] if p.exists() else None


def in_text(ref: str, root: Path) -> bool:
    from .readings import text_source
    return text_source(ref, root)[0].exists()


def started(ref: str, root: Path) -> bool:
    """Whether anything hangs on the page's numbers yet."""
    d = Path(root) / "review" / norm_ref(ref)
    return (in_text(ref, root)
            or any((d / f).exists() for f in ("lines.json", "proposal.json", "decision.json")))


def being_read(ref: str, root: Path) -> bool:
    return started(ref, root) and not in_text(ref, root)


def number(recs: list[dict], ref: str, root: Path) -> list[dict]:
    """Give the lines of a page in no text yet their numbers."""
    if (held := numbers(ref, root)) is not None:
        at = {row[0]: i for i, row in enumerate(held)}
        extra = len(held)
    elif started(ref, root):
        # Read before the order was written down: the file's own, and added lines after.
        at = {r["line_id"]: r["index"] for r in recs if r["index"] is not None}
        extra = len(at)
    else:
        at, extra = {}, 0
    for r in recs:
        if r["line_id"] in at:
            r["index"] = at[r["line_id"]]
        else:
            r["index"], extra = extra, extra + 1
    return recs


def freeze(ref: str, root: Path) -> None:
    """Write down the numbers a page's lines have, as somebody starts to read it. Once, and
    never for a page in the text."""
    ref = norm_ref(ref)
    if (numbers_path(ref, root).exists() or in_text(ref, root)
            or not machine_alto(ref, root).exists()):
        return
    _write_numbers(ref, root, sorted(_lines(ref, root), key=lambda r: r["index"]))


def _lines(ref: str, root: Path) -> list[dict]:
    from .lines import page_lines
    return page_lines(machine_alto(ref, root), root, ref=ref)


def _row(rec: dict) -> list:
    return [rec["line_id"], *(round(v) for v in box_of(rec) or (0, 0, 0, 0))]


def _write_numbers(ref: str, root: Path, recs: list) -> None:
    rows = [r if isinstance(r, list) else _row(r) for r in recs]
    p = numbers_path(ref, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, '{"lines": [\n' + ",\n".join(" " + json.dumps(r) for r in rows) + "\n]}\n")


def _extend(ref: str, root: Path) -> None:
    """After a fix to a page being read: the lines it made go after the last number, and
    one it took away leaves its number unused."""
    now = {r["line_id"]: r for r in _lines(ref, root)}
    held = [_row(now[row[0]]) if row[0] in now else row for row in numbers(ref, root) or []]
    known = {row[0] for row in held}
    _write_numbers(ref, root, held + [r for i, r in now.items() if i not in known])


def reorder(ref: str, root: Path, order: list[str]) -> None:
    """Set the written numbers to `order`, the `@ID`s of the page's lines."""
    if (held := numbers(ref, root)) is None:
        return
    at = {row[0]: row for row in held}
    now = [at.get(i, [i, 0, 0, 0, 0]) for i in order]
    if now != held:
        _write_numbers(ref, root, now)


# --------------------------------------------------------------- finding lines again

def settle(tree, ref: str, root: Path) -> tuple[bool, str]:
    """Whether the machine's new page may take the old one's place, and what to say of it.

    Before anybody reads a page, always. After, only where every line came out where it
    was: the new page then takes the old lines' ids and order, in `tree`, and what is new is
    its text. A page whose lines came out different keeps the old ones. With no old page to
    keep (a fresh copy of the project), the new one goes in, each line it shares with what
    is known of the page under its old id."""
    from lxml import etree

    from .lines import _alto_records
    if not started(ref, root):
        return True, ""
    new = _alto_records(tree)
    dest = machine_alto(ref, root)
    if dest.exists():
        old = _alto_records(etree.parse(str(dest)))
        pairs = match([box_of(r) for r in old], [box_of(r) for r in new])
        if len(pairs) < max(len(old), len(new)):
            return False, (f"its lines came out different, {len(pairs)} of {len(old)} where "
                           f"they were, and it is being read: kept as it was")
        _rename(tree, [r["line_id"] for r in old], pairs)
        return True, ""
    known = _known(ref, root)
    pairs = match([k[1] for k in known], [box_of(r) for r in new])
    _rename(tree, [k[0] for k in known], pairs)
    if len(pairs) == len(known) == len(new):
        return True, ""
    return True, (f"its lines came out different: {len(pairs)} of the {len(known)} known "
                  f"found, of {len(new)}") if known else ""


def _known(ref: str, root: Path) -> list[tuple[str, tuple | None]]:
    """The machine's lines as whatever holds the page remembers them."""
    from lxml import etree

    from .lines import _alto_records
    from .readings import text_source
    path = text_source(ref, root)[0]
    if path.exists():
        rows = [(r["line_id"], box_of(r)) for r in _alto_records(etree.parse(str(path)))]
    else:
        rows = [(row[0], tuple(row[1:])) for row in numbers(ref, root) or ()]
    return [r for r in rows if not r[0].startswith(CORR_ID_PREFIX)]


def _rename(tree, ids: list[str], pairs: dict[int, int]) -> None:
    """Give the lines of `tree` that `pairs` names the ids and order of `ids`, the rest an
    id of nobody's after them."""
    lines = list(tree.iter("{*}TextLine"))
    if not lines:
        return
    block = lines[0].getparent()
    kept = [lines[pairs[i]] for i in sorted(pairs)]
    rest = [tl for tl in lines if not any(tl is k for k in kept)]
    taken = set(ids)
    for i in pairs:
        lines[pairs[i]].set("ID", ids[i])
    for tl in rest:
        ident = tl.get("ID")
        while ident in taken:
            ident += "b"
        taken.add(ident)
        tl.set("ID", ident)
    for tl in lines:
        tl.getparent().remove(tl)
    block.extend([*kept, *rest])
