"""Repairs to a page's lines, and the line half of the ink question.

**A repair works wherever the page has got to.** On a page in the text it changes the text's
file, words and all; on one in no text yet it is a row over the machine's lines (`fixes`).
`by` says whose it is, `ed` or `model:NAME`, and an agent's never touches what the editor has
checked (`may_fix`).

Two ink checks run over these pages and ask **different questions**:

- `zones check --ink`: is this ink inside any zone? Ink outside every zone is a defect
  in the zoning.
- `lines gaps`: is this ink inside any line? Ink no `TextLine` covers is a dropped line,
  invisible to every text-level check because the text that is there is correct.

**So each has its own exemption file, never merged**: in one file, a band marked "scanner
smudge" during zoning would also stop the line check from ever reporting that strip. Each
editor shows the other's layer.

**Authority runs downstream only.** A line-layer ruling settles any band, in a zone or
not; a zone-layer ruling settles only what is outside every zone. A line ruling is not
confined to zones because the two checks do not see the same ink: `zones.uncovered_ink`
masks coverage by row and `lines.line_gaps` by box, so a band *beside* a zone (`1-034`)
is reported only by the second, and `lines omit` is the only place to rule on it.

But `lines add` refuses a line outside every zone, naming
`zones edit`: a line inside no region would mean a region is missing.

The mechanism both layers share lives here, and `zones.py` calls it for its own
directory: a ruling is scoped to a band and carries a required reason. Which question a
file answers is what its `_about` says.
"""
from __future__ import annotations

import json
from pathlib import Path

from lxml import etree

from . import fixes
from .atomic import write_atomic
from .fixes import CORR_ID_PREFIX, ED, GT_LINES
from .layout import px
from .refs import norm_ref, parse_ref

INK_EXEMPT_JSON = "_ink_exempt.json"


LINE_EXEMPT_ABOUT = (
    "Bands of ink that a human has ruled are not a dropped line, in a zone or "
    "beside one. Three dispositions: without `covered_by` the ruling says the ink is not "
    "type — a printed rule, a footnote separator, a smudge the zoning covers. "
    "With `covered_by: N` it says the ink IS type and IS keyed, in line N, whose "
    "box strangled it; a clipped folio is the standing case. With `untranscribed` "
    "it says the ink IS type and is deliberately NOT keyed, and `x0`/`x1` name "
    "its column: the Chukchi column of a parallel text (`1-203`). Each carries the "
    "reason it was ruled so, and each is scoped to its own band: exempting a "
    "whole page would hide the next dropped line on it. A matched band still "
    "reports, flagged `exempted` and carrying its note. This is the *line* "
    "layer; a ruling made during zoning lives in gt/zones/_ink_exempt.json. Keyed PP-NNN. "
    "On a page in no text yet a line is named by its box, `line`, not its number.")


def lines_dir(root: Path = Path(".")) -> Path:
    """The editor's line fixes and ink rulings. Authored and tracked, like `gt/zones/`."""
    return Path(root) / GT_LINES


# ------------------------------------------------------------- whose, and on what

def _page_alto(ref: str, root: Path) -> Path:
    """The page's own lines: the text's where it is in the text, else the machine's."""
    from .readings import text_source
    path = text_source(ref, root)[0]
    return path if path.exists() else fixes.machine_alto(ref, root)


def _lines(ref: str, root: Path) -> list[dict]:
    from .lines import page_lines
    alto = _page_alto(ref, root)
    return page_lines(alto, root, ref=ref) if alto.exists() else []


def _scale(ref: str, root: Path) -> tuple[float, float]:
    """What a box of the page's own file is multiplied by to be in raster pixels."""
    from .zones import raster_size
    page = etree.parse(str(_page_alto(ref, root))).find(".//{*}Page")
    w, h = raster_size(ref, root)
    return w / float(page.get("WIDTH") or w), h / float(page.get("HEIGHT") or h)


def _boxed(ref: str, root: Path) -> list[tuple[dict, tuple]]:
    """The page's lines, each with its box in raster pixels."""
    recs = _lines(ref, root)
    if not recs:
        return []
    sx, sy = _scale(ref, root)
    return [(r, b) for r in recs if (b := fixes.box_of(r, sx, sy))]


def may_fix(ref: str, root: Path, by: str, rec: dict | None = None) -> None:
    """Refuse an agent's fix to what the editor has checked: a page of `gt/ocr/`, a line they
    have answered for, a line they have fixed."""
    from .readings import checked, text_source
    from .rulings_db import MAKER
    if not MAKER.fullmatch(by):
        raise ValueError(f"--by {by!r}: `ed`, or `model:NAME`")
    if by == ED:
        return
    done = checked(ref, root)
    if done is None and text_source(ref, root)[0].exists():
        raise ValueError(f"{ref} is checked text, which only the editor changes: bring them "
                         "what is wrong with it")
    if rec is not None and ((done and rec["index"] in done) or rec.get("fixed") == ED):
        raise ValueError(f"{ref} line {rec['index']} is the editor's, and stays as they left it")


def _line(ref: str, index: int, root: Path) -> tuple[dict, tuple]:
    have = {r["index"]: (r, b) for r, b in _boxed(ref, root)}
    if index not in have:
        raise ValueError(f"{ref}: no line {index} — the page holds {len(have)}")
    return have[index]


def _bands(ref: str, root: Path) -> list[dict]:
    """The zones a line may be given a box in: the page's own, else the machine's."""
    from .readings import zone_source
    from .zones import MZDIR, has_zones, read_zones
    for store in (zone_source(ref, root)[0], MZDIR):
        if has_zones(ref, root, store):
            return read_zones(ref, root, store=store)
    raise ValueError(f"{ref} has no zoning, and a line is added inside a zone: key it "
                     f"in `harness zones edit {ref}`, or run `harness zones predict {ref}`")


def withdraw_fix(ref: str, op: str, index: int, root: Path, commit: bool, by: str) -> dict:
    """Take back the last `op` on line `index` of a page whose text is not in."""
    ref = norm_ref(ref)
    rec, _ = _line(ref, index, root)
    may_fix(ref, root, by)
    if fixes.in_text(ref, root):
        raise ValueError(f"{ref} is in the text, with its fixes in it: put the line right "
                         "again instead")
    hit = [r for r, i in fixes.hits(ref, root) if r["op"] == op
           and rec["line_id"] in (i, r.get("id"))]
    if not hit:
        raise ValueError(f"{ref}: line {index} has no {op} to take back")
    may_fix(ref, root, by, {**rec, "fixed": hit[-1]["by"]})
    if commit:
        fixes.change(ref, root, hit[-1]["by"], drop=hit[-1])
    return {"ref": ref, "withdrawn": {k: v for k, v in hit[-1].items() if k != "page"},
            "commit": commit}


def _box(edges: dict[str, int]) -> dict[str, int]:
    box = {k: int(edges[k]) for k in ("x0", "x1", "y0", "y1")}
    if not (0 <= box["x0"] < box["x1"] and 0 <= box["y0"] < box["y1"]):
        raise ValueError(f"an empty box, {box}")
    return box


def add_line(ref: str, edges: dict[str, int], root: Path = Path("."),
             commit: bool = False, withdraw: bool = False, by: str = ED) -> dict:
    """Give a printed line the segmenter missed a box, holding no text.

    **Refused in no zone**: ink no region covers means the zoning missed a region, and a
    line recorded inside none would leave it missing. Refused too over a line that is
    there, whose box `box_line` moves. `withdraw` takes back the added line with this
    centre, unless it is in the text by now. Report by default; `commit` writes.
    """
    from .lines import _band_zone
    from .zones import raster_size
    ref, box = norm_ref(ref), _box(edges)
    here = tuple(box[k] for k in ("x0", "y0", "x1", "y1"))
    may_fix(ref, root, by)
    rep = {"ref": ref, **box, "commit": commit}
    if withdraw:
        rows = [r for r in fixes.load(ref, root) if r["op"] == "add"]
        hit = [r for r in rows if fixes.inside(here, r["box"])]
        if not hit:
            raise ValueError(f"{ref}: no added line at {box}")
        row = hit[-1]
        rec = next((r for r in _lines(ref, root) if r["line_id"] == row["id"]), {})
        if rec.get("text"):
            raise ValueError(f"{ref}: the line there is keyed, {rec['text']!r}; a line "
                             "that is read is not withdrawn")
        may_fix(ref, root, by, {"index": rec.get("index"), "fixed": row["by"]})
        if commit:
            fixes.change(ref, root, row["by"], drop=row)
        return {**rep, "withdrawn": 1}
    w, h = raster_size(ref, root)
    if box["x1"] > w or box["y1"] > h:
        raise ValueError(f"{ref}: {box} leaves the page, {w}×{h}")
    zone = _band_zone({"hpos": box["x0"], "vpos": box["y0"],
                       "width": box["x1"] - box["x0"],
                       "height": box["y1"] - box["y0"]}, _bands(ref, root))
    if not zone:
        raise ValueError(f"{ref}: {box} lies in no zone, so it is the zoning that is short: "
                         f"draw the zone in `harness zones edit {ref}`, or say the ink is "
                         "no type with `harness lines omit --kind ink`")
    have = _boxed(ref, root)
    over = [r["index"] for r, b in have if fixes.inside(here, b) or fixes.inside(b, here)]
    if over:
        raise ValueError(f"{ref}: {box} lies over line {', '.join(map(str, over))}, which "
                         "is there already; `harness lines box` moves its edges")
    ident = f"{CORR_ID_PREFIX}{ref}-{box['y0']}"
    if ident in {r["line_id"] for r, _ in have}:
        ident += f"-{box['x0']}"
    if commit:
        fixes.change(ref, root, by, add={"op": "add", "box": list(here), "id": ident})
    return {**rep, "zone": zone, "line_id": ident}


# --------------------------------------------------------------- splitting a line

#: Half-width of the strip at the cut that must hold no ink: a cut through a
#: letter would part a glyph between two lines.
SPLIT_CLEAR_PX = 4
#: The widest a printed column rule stands, its slant over a line's height with it: 5 px at
#: 600 dpi on Jesup Volume I, 4-071.
RULE_PX = 4


def _inked(ref: str, root: Path, strips: dict[str, tuple[int, int, int, int]]):
    """Each strip `(x0, y0, x1, y1)` of the scan that holds ink, by name, and the scan's."""
    from .lines import ink_mask
    from .paths import scan_for
    mask = ink_mask(scan_for(ref, root))
    for name, (x0, y0, x1, y1) in strips.items():
        if mask[max(0, y0):y1, max(0, x0):x1].any():
            yield name, mask


def cut_fault(mask, box: tuple, at: int, root: Path) -> str:
    """Why a line in `box` may not be cut at x `at`, or `""`: the scan's `mask` holds ink
    there, across the line."""
    c = px(root, SPLIT_CLEAR_PX)
    if not _type_at(mask, box, root)[max(0, at - c):at + c + 1].any():
        return ""
    near = sorted(cuts(mask, box, root), key=lambda r: max(r[0] - at, at - r[1]))[:3]
    return (f"there is ink at x {at} across the line — a cut there parts a letter. " + (
        "The nearest places it may be cut are x " + ", ".join(f"{a}–{b}" for a, b in near)
        if near else "It may be cut nowhere: leave it whole, and say so in a note"))


def _runs(flags) -> list[tuple[int, int]]:
    """Each unbroken run of true in `flags`, as `(first, last)`."""
    runs, start = [], None
    for i, v in enumerate([*flags, False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i - 1))
            start = None
    return runs


def _type_at(mask, box, root: Path):
    """Which columns of the scan hold type at the height of `box`. **A printed column rule is
    none**: a table's cells stand nearer to it than `SPLIT_CLEAR_PX`, so with the rule for ink
    no cut between two cells was allowed (4-071 of Jesup Volume I, line 13, where two agents
    tried for one until they were stopped). It is told from a letter by running on, unbroken, for a line's height more."""
    y0, y1 = max(0, box[1]), box[3]
    top, slant = max(0, y0 - (y1 - y0)), px(root, 1)
    held = mask[y0:y1].any(axis=0)
    for a, b in _runs(held):
        if b - a < px(root, RULE_PX):
            down = mask[top:y1 + y1 - y0, max(0, a - slant):b + 1 + slant].any(axis=1)
            if any(p <= y0 - top and q >= y1 - 1 - top and q - p + 1 >= 2 * (y1 - y0)
                   for p, q in _runs(down)):
                held[a:b + 1] = False
    return held


def cuts(mask, box, root: Path) -> list[tuple[int, int]]:
    """Every run of x at which the line in `box` may be cut, left to right."""
    c, (x0, _, x1, _) = px(root, SPLIT_CLEAR_PX), box
    return [(x0 + a + c, x0 + b - c)
            for a, b in _runs(~_type_at(mask, box, root)[x0:x1]) if b - a >= 2 * c]


def holds_alone(mask, box, others) -> bool:
    """Whether more than a sliver of the ink in `box` is in none of the `others`."""
    x0, y0, x1, y1 = (max(0, round(v)) for v in box)
    here = mask[y0:y1, x0:x1].copy()
    all_of_it = here.sum()
    for a0, b0, a1, b1 in others:
        here[max(0, round(b0) - y0):max(0, round(b1) - y0),
             max(0, round(a0) - x0):max(0, round(a1) - x0)] = False
    return bool(here.sum() > 0.1 * all_of_it)


def _same_space(ref: str, root: Path) -> None:
    if _scale(ref, root) != (1.0, 1.0):
        raise ValueError(f"{ref}: the page's lines are at another size than its scan, and "
                         "the ink check needs one coordinate space")


def _note(ref: str, root: Path, index: int, note: str) -> None:
    """Keep `note` on a line's row in `decision.json`, where it has one."""
    dec = Path(root) / "review" / ref / "decision.json"
    if not dec.exists():
        return
    data = json.loads(dec.read_text(encoding="utf-8"))
    if (line := (data.get("lines") or {}).get(str(index))) is not None:
        line["note"] = "; ".join(x for x in (line.get("note", ""), note) if x)
        # The review server's own format, to the byte: indent 1, no final newline.
        write_atomic(dec, json.dumps(data, ensure_ascii=False, indent=1))


def split_line(ref: str, index: int, at: int, before: str | None = None,
               root: Path = Path("."), commit: bool = False, by: str = ED) -> dict:
    """Part one line that the segmenter ran across a gutter into two.

    `1-100`'s colour list is the case: two columns, four rows boxed across both. **The
    left part keeps the line's identity** (`index`, `@ID`), its box cut at x `at`;
    **the right part becomes a line of its own**, under a `corr_` id.

    **In the text**, the words are divided before `before`, a substring that must occur
    once in the line and not at its start, so nothing is retyped; the right part stands
    straight after the left, and every key after it moves down one (`line_order.rekey`).
    **Before that** both parts start empty, for the reader to type, and a reading the line
    already had is taken out (`dropped`), since it reads neither.

    **The cut must fall on bare paper**: no ink in the strip `SPLIT_CLEAR_PX` either side of
    `at` across the line's height, on the scan, a printed column rule aside. Report by default; `commit` writes.
    """
    import unicodedata

    ref = norm_ref(ref)
    rec, box = _line(ref, index, root)
    may_fix(ref, root, by, rec)
    x0, y0, x1, y1 = (round(v) for v in box)
    if not x0 < at < x1:
        raise ValueError(f"{ref} line {index}: x {at} is not inside its box, {x0}–{x1}")
    in_text = fixes.in_text(ref, root)
    left = right = ""
    if in_text:
        text = rec["text"]
        before = unicodedata.normalize("NFD", before or "")  # the store is NFD; a typed Č is not
        if not before or text.count(before) != 1 or text.startswith(before):
            raise ValueError(f"{ref} line {index}: --before {before!r} must occur exactly "
                             f"once, and not at the start, in {text!r}")
        cut = text.index(before)
        left, right = text[:cut].rstrip(), text[cut:].strip()
    elif before is not None:
        raise ValueError(f"{ref} is in no text yet, so there are no words to divide: both "
                         "parts start empty. Leave --before out")
    _same_space(ref, root)
    from .lines import ink_mask
    from .paths import scan_for
    if why := cut_fault(ink_mask(scan_for(ref, root)), (x0, y0, x1, y1), at, root):
        raise ValueError(f"{ref} line {index}: {why}")

    cid = f"{CORR_ID_PREFIX}{ref}-{y0}-{at}"
    row = {"op": "split", "line": [x0, y0, x1, y1], "at": at, "id": cid}
    rep = {"ref": ref, "index": index, "line_id": rec["line_id"], "at": at,
           "left": left, "right": right, "right_id": cid, "commit": commit}
    if not in_text:
        dropped = _drop_reading(ref, index, root, commit)
        if commit:
            fixes.change(ref, root, by, add=row)
        return {**rep, "dropped": dropped}
    if not commit:
        return rep

    from .line_order import lay_text, new_line, rekey, set_shape, write_tree
    alto = _page_alto(ref, root)
    tree = etree.parse(str(alto))
    lines = list(tree.iter("{*}TextLine"))
    tl = next(x for x in lines if x.get("ID") == rec["line_id"])
    page = fixes.laid_page([rec], tree.getroot().find(".//{*}Page"), _size_of(ref, root))
    page.apply({**row, "by": by})
    half = page.recs[-1]
    set_shape(tl, rec)
    lay_text(tree, {rec["line_id"]: left})
    old = [ln.get("ID") for ln in lines]
    tl.addnext(new_line(tl.getparent(), half, right))
    new = [ln.get("ID") for ln in tree.iter("{*}TextLine")]
    write_tree(tree, alto)
    rekey(ref, root, old, new, commit=True)
    _divide(ref, index, at, left, right, cid, rec["line_id"], root)
    _remember(ref, root, by, row)
    return rep


def _size_of(ref: str, root: Path) -> list[int]:
    from .zones import raster_size
    return list(raster_size(ref, root))


def _remember(ref: str, root: Path, by: str, row: dict) -> None:
    """Keep a fix to an unchecked page as a row too: accepting its reading again lays the
    page anew off the machine's lines."""
    from .readings import GT_RANK, text_source
    if text_source(ref, root)[1] != GT_RANK:
        fixes.change(ref, root, by, add=row)


def _drop_reading(ref: str, index: int, root: Path, commit: bool) -> dict:
    """Take the reading and the answer of a line no longer there out of the page's review:
    `{file: the text it had}`."""
    out = {}
    for name in ("proposal", "decision"):
        p = Path(root) / "review" / ref / f"{name}.json"
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        if (was := (data.get("lines") or {}).pop(str(index), None)) is None:
            continue
        out[name] = was.get("text", "")
        if commit:
            write_atomic(p, json.dumps(data, ensure_ascii=False,
                                       indent=1 if name == "decision" else 2)
                         + ("\n" if name == "proposal" else ""))
    return out


def _divide(ref: str, index: int, at: int, left: str, right: str, cid: str, line_id: str,
            root: Path) -> None:
    """Split a line's answer, and an unchecked page's reading of it, with the line, so
    neither puts the whole line back. The other half is named by its id: an index moves with
    the next edit."""
    from .readings import GT_RANK, text_source
    names = ["decision"] + ["proposal"] * (text_source(ref, root)[1] != GT_RANK)
    for name in names:
        p = Path(root) / "review" / ref / f"{name}.json"
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        lines = data.get("lines") or {}
        if (line := lines.get(str(index))) is None:
            continue
        line["text"] = left
        line.pop("as_typed", None)
        said = f"split at x {at}: the right column's text is {cid}"
        line["note"] = "; ".join(n for n in (line.get("note"), said) if n)
        lines[str(index + 1)] = {"text": right, "note": f"split at x {at} from {line_id}"} | (
            {"edited": False} if name == "decision" else {})
        data["lines"] = {k: lines[k] for k in sorted(lines, key=int)}
        write_atomic(p, json.dumps(data, ensure_ascii=False, indent=1)
                     if name == "decision" else
                     json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def box_line(ref: str, index: int, edges: dict[str, int | None], note: str,
             root: Path = Path("."), commit: bool = False, by: str = ED) -> dict:
    """Move edges of one line's box: `x0 x1 y0 y1`, each given or kept.

    For a box that misses its ink (`1-172`'s `25.`, 50 px above its digits). A line's
    identity is its `@ID` and its place on the page, neither of which this touches. Two
    things are refused:

    - **changing the line's zone**: a line belongs to the band holding its vertical
      centre (`lines._line_zone`), so an edge may not move the centre into another band;
    - **cutting a letter**: every moved edge must fall on bare paper, `split_line`'s rule.

    In the text, box, baseline, polygon and the line's one `String` move together, and the
    note goes on the line's row in `decision.json` where it has one. Report by default;
    `commit` writes.
    """
    from .lines import _line_zone

    ref = norm_ref(ref)
    note = (note or "").strip()
    if not note:
        raise ValueError("a box needs a note: it is the record of what the box missed")
    rec, box = _line(ref, index, root)
    may_fix(ref, root, by, rec)
    old = dict(zip(("x0", "y0", "x1", "y1"), (round(v) for v in box), strict=True))
    new = {k: (old[k] if edges.get(k) is None else int(edges[k])) for k in old}
    if not (new["x0"] < new["x1"] and new["y0"] < new["y1"]):
        raise ValueError(f"{ref} line {index}: an empty box, {new}")
    _same_space(ref, root)
    w, h = _size_of(ref, root)
    if not (0 <= new["x0"] and new["x1"] <= w and 0 <= new["y0"] and new["y1"] <= h):
        raise ValueError(f"{ref} line {index}: {new} leaves the page, {w}×{h}")

    try:
        zones = _bands(ref, root)
    except ValueError:
        zones = []
    was = _line_zone({"vpos": old["y0"], "height": old["y1"] - old["y0"]}, zones)
    now = _line_zone({"vpos": new["y0"], "height": new["y1"] - new["y0"]}, zones)
    if was != now:
        raise ValueError(f"{ref} line {index}: the box's centre moves from "
                         f"{was or 'no zone'} to {now or 'no zone'} — a line's zone "
                         "is the keying's, and `zones edit` is where it changes")

    c = px(root, SPLIT_CLEAR_PX)
    strips = {k: ((new[k] - c, new["y0"], new[k] + c + 1, new["y1"]) if k[0] == "x" else
                  (new["x0"], new[k] - c, new["x1"], new[k] + c + 1))
              for k in new if new[k] != old[k]}
    for k, _ in _inked(ref, root, strips):
        raise ValueError(f"{ref} line {index}: there is ink at {k} {new[k]} across "
                         "the box — an edge there cuts a letter")

    rep = {"ref": ref, "index": index, "line_id": rec["line_id"],
           "text": rec["text"], "zone": was,
           "was": old, "now": new, "note": note, "commit": commit}
    if not commit or new == old:
        return rep
    row = {"op": "box", "line": list(old.values()), "to": list(new.values()), "note": note}
    if not fixes.in_text(ref, root):
        fixes.change(ref, root, by, add=row)
        return rep
    from .line_order import set_shape, write_tree
    alto = _page_alto(ref, root)
    tree = etree.parse(str(alto))
    tl = next(x for x in tree.iter("{*}TextLine") if x.get("ID") == rec["line_id"])
    page = fixes.laid_page([rec], tree.getroot().find(".//{*}Page"), [w, h])
    page.apply({**row, "by": by})
    set_shape(tl, rec)
    write_tree(tree, alto)
    _note(ref, root, index, note)
    _remember(ref, root, by, row)
    return rep


def omit_ink(ref: str, edges: dict[str, int], kind: str, note: str,
             root: Path = Path("."), commit: bool = False, line: int | None = None,
             withdraw: bool = False, by: str = ED) -> dict:
    """Say why a patch of ink has no line of its own: `clean_regions`' three dispositions.

    `ink` is no type at all; `keyed` is type `line` already holds; `column` is type
    deliberately not transcribed. `1-203`'s oath sets the Chukchi beside its Russian, and
    the edition keys only the Russian. A zone is a full-width band, so a `DiscardZone`
    cannot say this of one column; `tei generate` sets a `<gap>` where it stands.

    **A column is refused where a line with text lies wholly inside it**, which would say
    it was transcribed. An empty line there may stand, and so may one whose box runs across
    the gutter into the keyed column (`1-204`'s margin numbers). Before the page is in the
    text nothing there is transcribed yet, and the reader leaves those lines empty. `withdraw` takes back the
    ruling with this box.
    """
    ref, box = norm_ref(ref), _box(edges)
    may_fix(ref, root, by)
    if withdraw:
        hit = [(b, r) for b in ((ED, "model") if by == ED else ("model",))
               for r in _ink_of(root, b).get(ref, []) if {k: r.get(k) for k in box} == box]
        if not hit:
            raise ValueError(f"{ref}: no such ruling, at {box}")
        for b, r in hit if commit else ():
            _set_ink(ref, [x for x in _ink_of(root, b)[ref] if x != r], root, b)
        return {"ref": ref, "withdrawn": [r for _, r in hit], "commit": commit}
    if (kind == "keyed") != (line is not None):
        raise ValueError("--in names the line that holds the ink, and goes with "
                         "--kind keyed alone")
    alto = _page_alto(ref, root)
    if kind != "ink" and not alto.exists():
        raise ValueError(f"{ref}: no page of lines to check this against")
    said: dict = {"untranscribed": True} if kind == "column" else {}
    if kind == "keyed":
        named = next((b for r, b in _boxed(ref, root) if r["index"] == line), None)
        if named is None:
            raise ValueError(f"{ref} has no line {line}")
        # Lines found again reuse the numbers, so until the page is in the text the line is
        # named by its place.
        said = {"covered_by": line} if fixes.in_text(ref, root) else {
            "line": [round(v) for v in named]}
    region = clean_regions(ref, [{**box, "note": note, **said}])[0]
    if by != ED:
        region["by"] = by
    have = _ink_of(root, by).get(ref, [])
    inside = []
    for i, tl in enumerate(etree.parse(str(alto)).iter("{*}TextLine")
                           if kind == "column" and fixes.in_text(ref, root) else ()):
        x, w = int(tl.get("HPOS")), int(tl.get("WIDTH"))
        cy = int(tl.get("VPOS")) + int(tl.get("HEIGHT")) / 2
        text = "".join(s.get("CONTENT") or "" for s in tl.iter("{*}String")).strip()
        if (text and region["y0"] <= cy <= region["y1"]
                and region["x0"] <= x and x + w <= region["x1"]):
            inside.append(i)
    if inside:
        raise ValueError(f"{ref}: line(s) {', '.join(map(str, inside))} are keyed "
                         "inside the column — a transcribed line there contradicts "
                         "the ruling")
    rep = {"ref": ref, "ruling": region, "commit": commit}
    if region in have:
        rep["already"] = True
        return rep
    if commit:
        _set_ink(ref, [*have, region], root, by)
    return rep


# --------------------------------------------------------------- the shared core

def read_rulings(p: Path) -> dict:
    """A ruling file's object, `{}` when it is absent; one that will not parse is refused.

    **Damaged is not empty**: a writer reads the whole file, changes one page and writes
    the whole back, so a damaged file read as empty would lose every other page's rulings
    at the next save."""
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{p} is damaged and nothing was read from it: {e}. Restore it "
                         "(git holds the last one committed) before going on") from e
    if not isinstance(data, dict):
        raise ValueError(f"{p} is damaged and nothing was read from it: it holds a "
                         f"{type(data).__name__}, not rulings by page")
    return data


def load_exemptions(store: Path, name: str = INK_EXEMPT_JSON
                    ) -> dict[str, list[dict]]:
    """Every ruling in one layer's file, keyed by ref. `{}` when absent.

    `name` picks the ledger: `_para_exempt.json`, say, holds measured indents that are not
    paragraph openings.
    """
    data = read_rulings(Path(store) / name)
    return {k: list(v) for k, v in data.items() if not k.startswith("_")}


def clean_regions(ref: str, regions: list[dict] | None) -> list[dict]:
    """Validate and normalise one page's rulings.

    **A reason is required**: the note is all that tells a ruled artifact from a hidden
    mistake.

    **Three dispositions.** Bare, a ruling says *not type*: a smudge, a gutter blob,
    offset from the facing page. `covered_by: N` says *type, and already keyed*: ink of
    line N that N's box cut off, for a box a human leaves as it is (one that plainly
    misses its ink can be corrected with `lines box`). `untranscribed` says *type, and
    deliberately not keyed*, and needs `x0`/`x1`.
    """
    clean = []
    for r in regions or []:
        note = (r.get("note") or "").strip()
        if not note:
            raise ValueError(
                f"ink exemption for {ref} at y={r.get('y0')} has no reason — the "
                "reason is the record; without it the entry is indistinguishable "
                "from a hidden mistake")
        y0, y1 = sorted((int(r["y0"]), int(r["y1"])))
        out = {"y0": y0, "y1": y1, "note": note}
        has_x = [r.get(k) not in (None, "") for k in ("x0", "x1")]
        if any(has_x):
            if not all(has_x):
                raise ValueError(f"ink exemption for {ref} at y={y0} gives one of "
                                 "x0/x1 — a column is both its edges")
            out["x0"], out["x1"] = sorted((int(r["x0"]), int(r["x1"])))
        if r.get("untranscribed"):
            # Scoped to its column, since a line dropped beside it must still report.
            if r.get("covered_by") not in (None, ""):
                raise ValueError(f"ink exemption for {ref} at y={y0} is both "
                                 "covered and untranscribed — keyed, or not")
            if "x0" not in out:
                raise ValueError(f"ink exemption for {ref} at y={y0} is untranscribed "
                                 "with no x0/x1 — it names a column, not a page's rows")
            out["untranscribed"] = True
        if r.get("covered_by") not in (None, ""):
            idx = int(r["covered_by"])
            if idx < 0:
                raise ValueError(
                    f"ink exemption for {ref} at y={y0} names covered_by={idx} — "
                    "a line index, and no line has a negative one")
            out["covered_by"] = idx
        if r.get("line"):
            out["line"] = [int(v) for v in r["line"]]
        clean.append(out)
    clean.sort(key=lambda r: r["y0"])
    return clean


def write_exemptions(store: Path, data: dict[str, list[dict]],
                     about: str) -> Path:
    """One layer's file, refs in page order, carrying what it is for.

    **Through `atomic.write_atomic`**: the file holds *every* page's rulings and has no
    `.prev`, so a torn write would lose them all. It is always whole, but the
    read-modify-write is not safe: of two writers the last wins.
    """
    p = Path(store) / INK_EXEMPT_JSON
    doc: dict = {"_about": about}
    doc.update({k: data[k] for k in sorted(data, key=parse_ref)})
    write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return p


def ink_excuse(band: dict, regions: list[dict]) -> dict | None:
    """The recorded region covering this band, if any.

    Matched on the band's **midpoint**, not its edges: the band is re-measured on every
    run and its extent moves by a pixel or two with any change to a neighbouring zone, so
    an edge test would silently stop matching.
    """
    mid = band["vpos"] + band["height"] / 2
    for r in regions:
        if not r["y0"] <= mid <= r["y1"]:
            continue
        # A region scoped to a column answers only for the ink in it.
        if "x0" in r and not r["x0"] <= band["hpos"] + band["width"] / 2 <= r["x1"]:
            continue
        return r
    return None


def untranscribed(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's `untranscribed` rulings, which `tei generate` sets as `<gap>`s."""
    return [r for r in page_rulings(ref, root)
            if r.get("untranscribed")]


# --------------------------------------------------------------- the line layer

def _ink_of(root: Path, by: str) -> dict[str, list[dict]]:
    return load_exemptions(Path(root) / fixes.store_of(by))


def load_ink_exempt(root: Path = Path(".")) -> dict[str, list[dict]]:
    """Every line-level ruling, bands that are not dropped lines: the editor's, and after
    them agents', which carry `by`."""
    out = _ink_of(root, ED)
    for ref, rows in _ink_of(root, "model").items():
        out[ref] = [*out.get(ref, []), *rows]
    return out


def page_rulings(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's line-level rulings, one that names its line by place (`line`) given the
    number that line has now (`covered_by`), or -1 where it is gone."""
    ref = norm_ref(ref)
    rows = load_ink_exempt(root).get(ref, [])
    if not any("line" in r for r in rows):
        return rows
    have = _boxed(ref, root)
    at = [fixes.match([tuple(r["line"])] if "line" in r else [None], [b for _, b in have])
          for r in rows]
    return [r if "line" not in r else
            {**r, "covered_by": have[hit[0]][0]["index"] if hit else -1}
            for r, hit in zip(rows, at, strict=True)]


def set_ink_exempt(ref: str, regions: list[dict], root: Path = Path("."), by: str = ED
                   ) -> dict:
    """Replace this page's line-level rulings in one store; none withdraws them.

    Scoped to bands, never to the page: the next dropped line on the same leaf must still
    report. The zone layer's equivalent is `zones.set_ink_exempt`, and the two files are
    never merged: see this module's docstring for why.
    """
    ref = norm_ref(ref)
    return _set_ink(ref, clean_regions(ref, regions), root, by)


def _set_ink(ref: str, rows: list[dict], root: Path, by: str) -> dict:
    data = _ink_of(root, by)
    if rows:
        data[ref] = sorted(rows, key=lambda r: r["y0"])
    else:
        data.pop(ref, None)
    write_exemptions(Path(root) / fixes.store_of(by), data, LINE_EXEMPT_ABOUT)
    return {"ref": ref, "ink_exempt": data.get(ref, [])}
