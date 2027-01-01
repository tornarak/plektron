"""The line edits of a zone review: what its reviewer says of the page's lines.

The reviewer sees the page with its lines numbered and is the first to look at them, before
any answer or ruling hangs on their numbers. Six ops, beside `zones_review`'s own:

- `add-line` `x0 y0 x1 y1`: a printed line the machine missed;
- `split-line` `line`, `at`: one that ran across a gutter, parted at x `at`. The part right of
  the cut is `"12b"` to a `move-line`, the next `"12c"`;
- `move-line` `line`, `before` or `after`: one read elsewhere than its place says;
- `box-line` `line`, `x0 y0 x1 y1`: one whose box is not where its type is;
- `drop-line` `line`: a number on no printed line, or a second one on another's;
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
          "move-line": ("line",), "box-line": ("line", "x0", "y0", "x1", "y1"),
          "drop-line": ("line",), "omit": ("x0", "y0", "x1", "y1")}
SIDES = ("before", "after")
#: One of these to a line.
ONE = ("split-line", "box-line", "drop-line")


def _whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _box(e: dict, size: tuple[int, int]) -> list[int] | None:
    x0, y0, x1, y1 = got = [e.get(k) for k in FIELDS["omit"]]
    if not all(_whole(v) for v in got):
        return None
    return got if 0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1] else None


def _in_turn(moves: list[tuple]) -> list[tuple] | None:
    """`(…, old, new)` boxes so that none lands on a line still waiting to leave: a row names
    its line by place. None where they go in a ring."""
    out, left = [], list(moves)
    while left:
        free = next((m for m in left if not any(
            o is not m and fixes.overlap(m[-1], o[-2]) >= fixes.SAME for o in left)), None)
        if free is None:
            return None
        left.remove(free)
        out.append(free)
    return out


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
    cuts: dict[int, list[tuple[int, dict]]] = {}
    changed: dict[int, str] = {}
    moved, dropped = [], []
    for k, e in edits:
        if e["op"] not in ONE or not (was := mine(k, e, e["line"])):
            continue
        index = int(e["line"])
        if changed.setdefault(index, e["op"]) != e["op"] or (
                e["op"] != "split-line" and any(index == n for _, _, n, *_ in moved + dropped)):
            err(k, e, f"line {index} takes one of {', '.join(ONE[:2])} and {ONE[2]}, once")
        elif e["op"] == "split-line":
            cuts.setdefault(index, []).append((k, e))
        elif recs[index].get("fixed") == corr.ED:
            err(k, e, f"line {index} is the editor's, and stays as they left it")
        elif e["op"] == "drop-line":
            dropped.append((k, e, index, was))
        elif (b := _box(e, size)) is None:
            err(k, e, f"not a box on the {size[0]}x{size[1]} page")
        elif not ink[b[1]:b[3], b[0]:b[2]].any():
            err(k, e, "there is no ink in that box")
        elif why := next((w for x, o in ((b[0], was[0]), (b[2], was[2])) if x != o
                          and (w := corr.cut_fault(ink, tuple(b), x, root))), ""):
            err(k, e, why)
        else:
            moved.append((k, e, index, was, b))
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
    # The dropped go first, so that no line is given the place of one still there.
    for _, e, index, was in dropped:
        out.append({"op": "drop", "line": was, "note": e["why"]})
        del box[str(index)]
    if (turns := _in_turn(moved)) is None:
        err(*moved[0][:2], "these boxes change places with one another: `move-line` sets an order")
    for _, e, index, was, b in turns or ():
        out.append({"op": "box", "line": was, "to": b, "note": e["why"]})
        box[str(index)] = b
    for k, e, index, _, b in moved:
        if over := [n for n, have in box.items() if n != str(index)
                    and (fixes.inside(b, have) or fixes.inside(have, b))]:
            err(k, e, f"line {', '.join(over)} is there already")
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
    held = [*box.values(), *([o[k] for k in FIELDS["omit"]] for o in omits)]
    for k, e, index, was in dropped:
        if corr.holds_alone(ink, was, held):
            err(k, e, f"line {index} has print no other line holds: give that a line, or `omit` "
                      "it if it is no type")
    if edits and fixes.in_text(ref, root):
        # What was put into the text before the page was read stands.
        known = [fixes.said(r) for r in fixes.load(ref, root)]
        inked = [[r.get(f) for f in FIELDS["omit"]]
                 for r in corr.load_ink_exempt(root).get(ref, [])]
        if errors or any(fixes.said(r) not in known for r in out) or any(
                [o[f] for f in FIELDS["omit"]] not in inked for o in omits):
            return [], [], [f"edit {edits[0][0]}: the page is read, and a line of it is no longer "
                            "yours to change: say in a note what is wrong"]
    return out, omits, errors
