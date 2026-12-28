"""The line edits of a zone review: what its reviewer says of the page's lines.

The reviewer sees the page with its lines numbered and is the first to look at them, before
any answer or ruling hangs on their numbers. Four ops, beside `zones_review`'s own:

- `add-line` `x0 y0 x1 y1`: a printed line the machine missed;
- `split-line` `line`, `at`: one that ran across a gutter, parted at x `at`. The part right of
  the cut is `"12b"` to a `move-line`, the next `"12c"`;
- `move-line` `line`, `before` or `after`: one read elsewhere than its place says;
- `omit` `x0 y0 x1 y1`: ink with no line that is no type.

Each becomes what the same act by hand becomes (`fixes`, `corrections.omit_ink`): a row that
names its line by place. Nothing here writes one; `zones accept` does.
"""
from __future__ import annotations

from pathlib import Path

from . import corrections as corr
from . import fixes
from .refs import norm_ref

FIELDS = {"add-line": ("x0", "y0", "x1", "y1"), "split-line": ("line", "at"),
          "move-line": ("line",), "omit": ("x0", "y0", "x1", "y1")}
SIDES = ("before", "after")


def _whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _box(e: dict, size: tuple[int, int]) -> list[int] | None:
    x0, y0, x1, y1 = got = [e.get(k) for k in FIELDS["omit"]]
    if not all(_whole(v) for v in got):
        return None
    return got if 0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1] else None


def rows(ref: str, edits: list[tuple[int, dict]], lines: list[dict], root: Path, ink,
         free: frozenset[int] = frozenset()) -> tuple[list[dict], list[dict], list[str]]:
    """`(fixes, omissions, errors)` for the line edits, each `(its place in the verdict, the
    edit)`. `lines` are the page's as the reviewer saw them, `free` those in no band, and `ink` its scan's mask."""
    ref = norm_ref(ref)
    size = (ink.shape[1], ink.shape[0])
    recs = {int(r["index"]): r for r in lines}
    box = {str(i): [round(v) for v in b] for i, r in recs.items() if (b := fixes.box_of(r))}
    out, omits, errors = [], [], []

    def err(k: int, e: dict, why: str) -> None:
        errors.append(f"edit {k} ({e['op']}): {why}")

    def mine(k: int, e: dict, name) -> list[int] | None:
        """The box of the line an edit names, `12` or, once it is split, `"12b"`."""
        if (got := box.get(str(name))) is None:
            err(k, e, f"line {name!r} is not a line of the page")
        return got

    ids = {r["line_id"] for r in lines}
    if edits and fixes.in_text(ref, root):
        return [], [], [f"edit {edits[0][0]}: the page is read, and a line of it is no longer "
                        "yours to change: say in a note what is wrong"]
    cuts: dict[int, list[tuple[int, dict]]] = {}
    for k, e in edits:
        if e["op"] == "split-line" and mine(k, e, e["line"]):
            cuts.setdefault(int(e["line"]), []).append((k, e))
    for index, some in cuts.items():
        x0, y0, x1, y1 = box[str(index)]
        if recs[index].get("fixed") == corr.ED:
            err(*some[0], f"line {index} is the editor's, and stays as they left it")
            continue
        left = x0
        for n, (k, e) in enumerate(sorted(some, key=lambda s: str(s[1]["at"]).zfill(9))):
            at = e["at"]
            if not _whole(at) or not left < at < x1:
                err(k, e, f"x {at!r} is not inside the line, {left}-{x1}")
                break
            if why := corr.cut_fault(ink, (left, y0, x1, y1), at, root):
                err(k, e, why)
                break
            out.append({"op": "split", "line": [left, y0, x1, y1], "at": at,
                        "id": f"{fixes.CORR_ID_PREFIX}{ref}-{y0}-{at}"})
            box[str(index) if not n else f"{index}{chr(97 + n)}"] = [left, y0, at, y1]
            box[f"{index}{chr(98 + n)}"] = [at, y0, x1, y1]
            left = at
    for k, e in edits:
        if e["op"] not in ("add-line", "omit"):
            continue
        if (b := _box(e, size)) is None:
            err(k, e, f"not a box on the {size[0]}x{size[1]} page")
            continue
        # A smudge the machine took for a line may be omitted whole, but no line of a band.
        if over := [n for n, have in box.items()
                    if (fixes.inside(b, have) or fixes.inside(have, b)) and not (
                        e["op"] == "omit" and n.isdigit() and int(n) in free
                        and fixes.covers(b, have))]:
            err(k, e, f"line {', '.join(over)} is there already")
        elif not ink[b[1]:b[3], b[0]:b[2]].any():
            err(k, e, "there is no ink in that box")
        elif e["op"] == "omit":
            omits.append({**dict(zip(FIELDS["omit"], b, strict=True)), "note": e["why"]})
        else:
            ident = f"{fixes.CORR_ID_PREFIX}{ref}-{b[1]}"
            if ident in ids:
                ident += f"-{b[0]}"
            ids.add(ident)
            out.append({"op": "add", "box": b, "id": ident})
            box[ident] = b
    for k, e in edits:
        if e["op"] != "move-line":
            continue
        side = [s for s in SIDES if s in e]
        if len(side) != 1:
            err(k, e, "takes one of `before` and `after`")
            continue
        a, b = mine(k, e, e["line"]), mine(k, e, e[side[0]])
        if a and b:
            if a == b:
                err(k, e, "a line is not read before or after itself")
            else:
                out.append({"op": "move", "line": a, side[0]: b, "note": e["why"]})
    return out, omits, errors
