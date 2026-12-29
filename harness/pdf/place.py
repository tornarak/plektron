"""Where each printed line of a leaf goes on a page of the PDF.

**Straightened, not traced.** A scan is skewed and its lines were found one by one, so
margins that are one edge in the print are a few pixels apart here, and so are baselines.
Edges near one another are drawn together and the lines of a paragraph put at one spacing.

**Imports no store**: it is given the lines, as `lines.page_lines` returns them.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from statistics import mean, median

from .shape import CHUKCHEE, Shape

#: The scan is 300 dpi. Down the page a little more, or the dot under a `g̣` hangs over the
#: next line's letters.
ACROSS, DOWN = .24, .24 * 1.045
#: How much of the size at which a line would fill its width a page is set at, at most.
_ROOM = .93
#: Pixels: one edge, one row, and one paragraph's spacing.
_EDGE, _ROW, _STEP = 12, 16, 10


@dataclass(frozen=True)
class Line:
    text: str
    x: float
    y: float
    width: float
    size: float
    kind: str
    full: bool
    index: int
    #: It ends where its line does: dots lead to it.
    right: bool = False


@dataclass(frozen=True)
class Leaf:
    ref: str
    lines: list[Line]
    left: float
    right: float
    rule: float | None
    x: Callable[[float], float]
    y: Callable[[float], float]
    shape: Shape = CHUKCHEE


def _baseline(rec: dict) -> float:
    """**A line somebody added has its box's bottom for one, or nearly**, which hangs below
    the letters."""
    y = mean(float(n) for n in rec["baseline"].split()[1::2])
    top, tall = rec.get("vpos"), rec.get("height")
    return top + .6 * tall if tall and y >= top + .9 * tall else y


def _zone(rec: dict, name: str) -> bool:
    return (rec["zone"] or "").startswith(name)


def head_line(pages: dict[str, list[dict]]) -> dict[str, float]:
    """Each leaf's running head's baseline, or its part's where it has none."""
    said = {ref: mean(map(_baseline, heads)) for ref, recs in pages.items()
            if (heads := [r for r in recs if _zone(r, "RunningTitle")])}
    parts: dict[str, list[float]] = {}
    for ref, y in said.items():
        parts.setdefault(ref[0], []).append(y)

    def guess(ref: str) -> float:
        if near := parts.get(ref[0]) or list(said.values()):
            return median(near)
        # A book with none: a line above the first.
        return min(map(_baseline, pages[ref]), default=0) - 60
    return {ref: said[ref] if ref in said else guess(ref) for ref in pages}


def _together(values, gap: float) -> dict[float, float]:
    """`{value: the edge it belongs to}`."""
    groups: list[list[float]] = []
    for v in sorted(set(values)):
        if groups and v - groups[-1][-1] <= gap:
            groups[-1].append(v)
        else:
            groups.append([v])
    return {v: median(g) for g in groups for v in g}


def _kind(rec: dict, left: float, right: float) -> str:
    text, x, end = rec["text"], rec["hpos"], rec["hpos"] + rec["width"]
    if _zone(rec, "QuireMarks"):
        return "folio"
    if _zone(rec, "Printed-"):
        return rec["zone"].removeprefix("Printed-").lower()
    if _zone(rec, "MarginText"):
        return "note"
    if rec.get("small"):
        return "table"
    if re.match(r"[IVX]+\. — [A-Z]", text) and text == text.upper():
        return "chapter"
    if text.isupper() and abs(x + end - left - right) < 80 and x > left + 250:
        return "heading"
    return "table" if "Other" in rec["zone"] else "body"


def _small(body: list[dict], kinds: dict[int, str], measure, shape: Shape) -> set[int]:
    """The lines of the text that are in the quotations' type and in no zone of their own:
    they stand close together, and one of them holds more than its size has room for."""
    text = sorted((r for r in body if kinds[id(r)] == "body"), key=_baseline)
    fills = {id(r): r["width"] * ACROSS / measure(r["text"], 1) for r in text}
    usual = median([fills[id(r)] for r in text if r["width"] > shape.narrow / 2] or [0])
    runs: list[list[dict]] = []
    for r in text:
        if runs and _baseline(r) - _baseline(runs[-1][-1]) < shape.close:
            runs[-1].append(r)
        else:
            runs.append([r])
    return {id(r) for run in runs if len(run) > 1 for r in run
            if any(q["width"] > shape.narrow / 2 and fills[id(q)] < .88 * usual for q in run)}


def _even(rows: list[list[dict]], kinds: dict[int, str]) -> list[float]:
    """Each row's baseline, put on the straight line that fits its paragraph's best."""
    ys = [mean(map(_baseline, row)) for row in rows]
    sorts = [kinds[id(row[0])] for row in rows]
    steps = [b - a for a, b in pairwise(ys)]
    i = 0
    while i < len(rows):
        near = [s for k, s in enumerate(steps[i:i + 5], i) if sorts[k + 1] == sorts[i]]
        j = i + 1
        while j < len(rows) and sorts[j] == sorts[i] and \
                abs(steps[j - 1] - median(near)) < _STEP:
            j += 1
        if (n := j - i) > 2:
            at, y = (n - 1) / 2, mean(ys[i:j])
            step = (sum((k - at) * (ys[i + k] - y) for k in range(n))
                    / sum((k - at) ** 2 for k in range(n)))
            ys[i:j] = [y + step * (k - at) for k in range(n)]
        i = j
    return ys


def printed(recs: list[dict]) -> list[dict]:
    """The lines a page is set from: not its running head, nor the printer's marks at the
    foot, but for the number a chapter's first page has there."""
    return [r for r in recs if r["text"].strip() and (
        _zone(r, "Main") or _zone(r, "MarginText") or _zone(r, "Printed-") or
        _zone(r, "QuireMarks") and re.fullmatch(r"\[\d+\]", r["text"].strip()))]


def place(ref: str, recs: list[dict], top: float,
          measure: Callable[[str, float], float], shape: Shape = CHUKCHEE) -> Leaf:
    """`recs` on the page. `top` is the running head's baseline in the scan, and
    `measure(words, size)` the width the font gives them."""
    body = printed(recs)
    lefts = _together([r["hpos"] for r in body], _EDGE)
    rights = _together([r["hpos"] + r["width"] for r in body], _EDGE)

    def edges(r: dict) -> tuple[float, float]:
        return lefts[r["hpos"]], rights[r["hpos"] + r["width"]]

    text = [r for r in body if _zone(r, "Main")] or body
    left, right = min(edges(r)[0] for r in text), max(edges(r)[1] for r in text)
    if right - left < shape.narrow:
        heads = [r for r in recs if _zone(r, "RunningTitle")]
        left = min([left, *(r["hpos"] for r in heads)])
        right = max([right, *(r["hpos"] + r["width"] for r in heads)])
    middle = (left + right) / 2

    def x(px: float) -> float:
        return shape.middle + (px - middle) * ACROSS

    def y(px: float) -> float:
        return shape.head + (px - top) * DOWN

    kinds = {id(r): _kind(r, left, right) for r in body}
    kinds |= dict.fromkeys(_small(body, kinds, measure, shape), "table")
    rows: list[list[dict]] = []
    for r in sorted(body, key=_baseline):
        if rows and _baseline(r) - mean(map(_baseline, rows[-1])) < _ROW:
            rows[-1].append(r)
        else:
            rows.append([r])
    at = {id(r): px for row, px in zip(rows, _even(rows, kinds), strict=True) for r in row}

    ends = Counter(edges(r)[1] for r in body)

    def loose(r: dict) -> bool:
        """A cell that ends where others do, and does not fill its width."""
        return kinds[id(r)] == "table" and \
            measure(r["text"], shape.sizes["table"]) < .85 * r["width"] * ACROSS

    def beside(r: dict) -> bool:
        """It is as wide as its column: the next begins where it ends."""
        return kinds[id(r)] == "note" and any(
            abs(o["hpos"] - r["hpos"] - r["width"]) < _EDGE and
            abs(_baseline(o) - _baseline(r)) < _ROW for o in body)

    full = {id(r): kinds[id(r)] in ("body", "table", "note") and not loose(r) and not beside(r) and
            (ends[edges(r)[1]] >= 3 or edges(r)[1] > right - _EDGE) for r in body}
    size = dict(shape.sizes)
    for kind in ("body", "table", "note"):
        fills = [r["width"] * ACROSS / measure(r["text"], 1) for r in body
                 if kinds[id(r)] == kind and full[id(r)] and r["width"] > shape.narrow / 2]
        if len(fills) >= 3:
            size[kind] = min(size[kind], _ROOM * median(fills))
    out = [Line(r["text"].strip(), x(edges(r)[0]), y(at[id(r)]),
                (edges(r)[1] - edges(r)[0]) * ACROSS, size[kinds[id(r)]], kinds[id(r)],
                full[id(r)], r["index"]) for r in body]
    said = [o.y for o in out if o.kind not in ("note", "folio", "number")]
    notes = [o.y for o in out if o.kind == "note"]
    rule = None
    if notes:
        last = max(said, default=shape.head)
        # Clear of the letters over it, and of the accents under it.
        rule = min(last + .45 * (min(notes) - last), max(min(notes) - shape.clear, last + 3))
    return Leaf(ref, out, x(left), x(right), rule, x, y, shape)
