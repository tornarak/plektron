"""A text and its translation side by side, in two columns with a line printed between them:
which line is in which column, and which paragraph stands beside which.

*Chukchee Mythology* sets 71 of its pages so, English on the left and Chukchee on the right. **The
printed line says where the columns are**, and where a tale ends, since it is broken for a title:
read off the scan, it was found on all 71 and needs no model (2027-01-01).

**A paragraph and its translation start level**, so the two are paired by their openings, in
order. Of 306 in the left column 261 were level with one in the right, some 33 a row to three
off it, mostly at the foot of a page, and a dozen had none: such a paragraph stays with the one
over it, a second paragraph of that pair (`openings`).

**The text is read pair by pair**, the left paragraph whole and then the right (`order`), so that
a word broken at a row's end goes on in its own column. Only for the pages a manifest names
(`layout.two_columns`); every other page is left as it was.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from statistics import median

from .layout import px, stem_for, two_columns

#: All in pixels at 300 dpi (`layout.px`). How high a piece of ink must stand, unbroken, to be
#: the printed line and no letter.
TALL = 60
#: A gap in the line longer than this is a title between two tales; the scan breaks it by up to
#: 100, and the shortest title takes 275.
BREAK = 150
#: How far past the line's own ends a row's middle may still stand.
REACH = 25
#: The same of a broken piece at the end of a line already found: still taller than a letter.
PIECE = 42
#: How much bare paper a row has on either side of where the line would stand, where the line
#: stops short of it: twice what parts two words. And how far below the line's end it may begin.
GUTTER, SHORT = 10, 55
#: The least height of a row of type, and the most ink, in dots, that the worn line leaves in the
#: bare paper beside it.
ROW, WORN = 18, 12
#: A line this far over the printed line on both sides is two lines misread as one.
OVER = 12
#: How far in from its column's edge a paragraph opens.
INDENT = (22, 95)
#: Rows by which two openings may miss each other and still be a pair.
SLACK = 3.6
#: The part of the leaf's width the line may stand in.
MIDDLE = (0.29, 0.81)

LEFT, RIGHT = "left", "right"


@dataclass(frozen=True)
class Stretch:
    """A run of the printed line: its ends, and where it stands along the way, since a scan
    leans."""

    top: int
    foot: int
    at: tuple[tuple[int, float], ...]

    def x(self, y: float) -> float:
        import numpy as np
        return float(np.interp(y, [p[0] for p in self.at], [p[1] for p in self.at]))


@dataclass(frozen=True)
class Place:
    """Where a line stands: the stretch, its column, and the pair its paragraph is in. Pair 0
    is what comes on from above, where the column opens in the middle of a paragraph."""

    stretch: int
    side: str
    pair: int
    #: Does a paragraph open here?
    opens: bool


def stretches(ref: str, root: Path = Path(".")) -> tuple[Stretch, ...]:
    """The runs of the printed line on this page, top to bottom; none where the manifest does
    not say the page is in columns, or there is no scan."""
    root = Path(root)
    scan = root / "scans" / f"{stem_for(ref, root)}.png"
    if not two_columns(root, ref) or not scan.exists():
        return ()
    return _stretches(str(scan), scan.stat().st_mtime_ns, px(root, 1000) / 1000)


@lru_cache(maxsize=256)
def _stretches(scan: str, _now: int, scale: float) -> tuple[Stretch, ...]:
    import numpy as np
    from PIL import Image
    step = max(1, round(TALL * scale / 3))
    with Image.open(scan) as img:
        lo, hi = (round(img.width * m) for m in MIDDLE)
        ink = np.asarray(img.convert("L").crop((lo, 0, hi, img.height))) < 128
    n = len(ink) // step
    full = ink[:n * step].reshape(n, step, -1).all(axis=1)
    # Three steps of ink on end: taller than any letter is.
    tall = np.zeros_like(full)
    three = full[:-2] & full[1:-1] & full[2:]
    for k in range(3):
        tall[k:n - 2 + k] |= three
    rows, cols = np.nonzero(tall)
    if not len(rows):
        return ()
    middle = np.median(cols)
    at = [(int((r + 0.5) * step), float(lo + here.mean())) for r in np.unique(rows)
          if len(here := cols[(rows == r) & (abs(cols - middle) < OVER * 4 * scale)])]
    runs: list[list] = []
    for p in at:
        if runs and p[0] - runs[-1][-1][0] < BREAK * scale + step:
            runs[-1].append(p)
        else:
            runs.append([p])
    out = []
    for r in runs:
        top, foot = r[0][0] - step // 2, r[-1][0] + step // 2
        # Upside down, the page's top is its foot.
        up, x = ink[::-1], r[0][1] - lo
        top = _on(up, len(ink) - top, x, scale)
        top = len(ink) - max(top, _row_below(up, top, x, scale))
        foot = _on(ink, foot, r[-1][1] - lo, scale)
        out.append(Stretch(top, max(foot, _row_below(ink, foot, r[-1][1] - lo, scale)), tuple(r)))
    return tuple(out)


def _on(ink, foot: int, x: float, scale: float) -> int:
    """Where the printed line ends, its broken pieces counted: what stands on end at `x` below
    `foot` and is taller than a letter."""
    import numpy as np
    near, x = round(3 * scale), round(x)
    from_ = max(0, foot - round(TALL * scale))
    band = ink[from_:foot + round(BREAK * scale), x - near:x + near + 1].any(axis=1)
    ends = np.flatnonzero(np.diff(np.r_[False, band, False]))
    return max([foot, *(from_ + int(b) for a, b in zip(ends[::2], ends[1::2], strict=True)
                        if b - a >= PIECE * scale)])


def _row_below(ink, foot: int, x: float, scale: float) -> int:
    """The foot of the row that stands under the printed line's end in two columns still
    (`1-115`, and over its head on `1-099`), or 0: bare paper where the line would be, and words on both sides of it."""
    import numpy as np
    clear, near = round(GUTTER * scale), round(SHORT * scale)
    x = round(x)
    rows = np.flatnonzero(np.diff(np.r_[False, ink[foot:foot + 4 * near].sum(axis=1) > 2, False]))
    for top, end in zip(rows[::2], rows[1::2], strict=True):
        # What the row at the line's end reaches below it, or a speck, is no row.
        row = ink[foot + top:foot + end]
        if top == 0 or end - top < ROW * scale:
            if top and row.any(axis=0).mean() > 0.5:        # the line over the notes, and all below is theirs
                return 0
            continue
        if top > near or row[:, x - clear:x + clear].sum() > WORN * scale ** 2 \
                or not (row[:, :x - clear].any() and row[:, x + clear:].any()):
            return 0
        # And the next, where the line is worn away for more than one (`1-115`).
        return max(foot + int(end), _row_below(ink, foot + int(end), x, scale))
    return 0


def printed_line(ref: str, root: Path = Path(".")) -> list[tuple[int, int, int, int]]:
    """Where the printed line stands, as boxes `(x, y, width, height)` that follow its lean."""
    wide, out = px(root, 5), []
    for s in stretches(ref, root):
        ends = [(s.top, s.at[0][1]), *s.at, (s.foot, s.at[-1][1])]
        for (y0, a), (y1, b) in zip(ends, ends[1:], strict=False):
            out.append((round(min(a, b)) - wide, y0, round(abs(a - b)) + 2 * wide, y1 - y0 + 1))
    return out


def _middle(rec: dict) -> float:
    return rec["vpos"] + rec["height"] / 2


def _in(y: float, runs: tuple[Stretch, ...], root: Path) -> int | None:
    reach = px(root, REACH)
    return next((i for i, s in enumerate(runs) if s.top - reach <= y <= s.foot + reach), None)


def openings(left: list[float], right: list[float], pitch: float) -> list[tuple[int, int]]:
    """Which opening of the left column goes with which of the right, in order: of all ways to
    pair them off, the one that leaves fewest over and sets the rest most nearly level."""
    alone = SLACK / 2
    cost = [[(i + j) * alone for j in range(len(right) + 1)] for i in range(len(left) + 1)]
    for i, a in enumerate(left, 1):
        for j, b in enumerate(right, 1):
            off = abs(a - b) / pitch
            cost[i][j] = min(cost[i - 1][j] + alone, cost[i][j - 1] + alone,
                             cost[i - 1][j - 1] + (off if off <= SLACK else float("inf")))
    out, i, j = [], len(left), len(right)
    while i and j:
        if cost[i][j] == cost[i - 1][j] + alone:
            i -= 1
        elif cost[i][j] == cost[i][j - 1] + alone:
            j -= 1
        else:
            i, j = i - 1, j - 1
            out.append((i, j))
    return out[::-1]


def _edge(off: list[float], near: float) -> float:
    """Where a column's lines begin: the furthest left that a fifth of them, and two at least,
    share. Not the commonest, since half a short column may be openings."""
    off = sorted(off)
    for o in off:
        here = [p for p in off if o <= p <= o + near]
        if len(here) >= max(2, len(off) / 5):
            return median(here)
    return off[0]


def places(recs: list[dict], ref: str, root: Path = Path(".")) -> dict[str, Place]:
    """`{line id: where it stands}` for the lines of the page that are in its columns. A title,
    a note and the running head are in none."""
    root = Path(root)
    runs = stretches(ref, root)
    got: dict[str, tuple[int, str, dict, float]] = {}
    for r in recs if runs else ():
        if r.get("vpos") is None or not r.get("width"):
            continue
        y = _middle(r)
        if (i := _in(y, runs, root)) is not None:
            x = runs[i].x(y)
            side = LEFT if r["hpos"] + r["width"] / 2 < x else RIGHT
            got[r["line_id"]] = i, side, r, r["hpos"] - x
    # The edge of each column is the book's, so the whole page says where it is.
    near, far = (px(root, v) for v in INDENT)
    edge = {side: _edge(off, near) for side in (LEFT, RIGHT)
            if (off := [o for _, s, _, o in got.values() if s == side])}
    opens = {k for k, (_, side, _, off) in got.items() if near < off - edge[side] < far}
    out: dict[str, Place] = {}
    for i in range(len(runs)):
        here = {s: sorted(((_middle(r), k) for k, (n, side, r, _) in got.items()
                           if n == i and side == s)) for s in (LEFT, RIGHT)}
        steps = sorted(b - a for s in here.values()
                       for (a, _), (b, _) in zip(s, s[1:], strict=False) if b - a > near)
        pitch = median(steps) if steps else 1.0
        first = {s: [(y, k) for y, k in here[s] if k in opens] for s in here}
        pairs = openings([y for y, _ in first[LEFT]], [y for y, _ in first[RIGHT]], pitch)
        for n, side in enumerate((LEFT, RIGHT)):
            begins = {first[side][p[n]][1] for p in pairs}
            pair = 0
            for _, k in here[side]:
                pair += k in begins
                out[k] = Place(i, side, pair, k in opens)
    return out


def order(recs: list[dict], ref: str, root: Path = Path(".")) -> list[dict]:
    """The page's lines as they are read, from their order down the page: each pair's left
    paragraph, then its right."""
    at = places(recs, ref, root)
    if not at:
        return recs
    out, done = [], set()
    for r in recs:
        if (p := at.get(r["line_id"])) is None:
            out.append(r)
        elif p.stretch not in done:
            done.add(p.stretch)
            # `sorted` keeps each column's own order.
            out += sorted((q for q in recs if (w := at.get(q["line_id"]))
                           and w.stretch == p.stretch),
                          key=lambda q: (at[q["line_id"]].pair, at[q["line_id"]].side == RIGHT))
    for rank, r in enumerate(out):
        r["y_rank"] = rank
    return out


def opens(recs: list[dict], ref: str, root: Path = Path(".")) -> str:
    """Does the page open in the middle of a paragraph? `continued` or `fresh` where its two
    columns say the same, each a witness of its own; else `""`."""
    heads, at = {}, places(recs, ref, root)
    for r in recs:
        if (p := at.get(r["line_id"])) is None:
            if heads:
                break
            continue
        if p.stretch:
            break
        heads.setdefault(p.side, p.opens)
    if len(heads) < 2 or len(set(heads.values())) > 1:
        return ""
    return "fresh" if heads[LEFT] else "continued"


def cut(lines: list, ref: str, root: Path = Path(".")) -> list:
    """The segmenter's lines, each that runs over the printed line made two."""
    import dataclasses

    from shapely.geometry import Polygon, box
    root = Path(root)
    runs, over, out = stretches(ref, root), px(root, OVER), []
    for ln in lines if runs else ():
        xs, ys = zip(*(ln.boundary or ln.baseline), strict=True)
        i = _in((min(ys) + max(ys)) / 2, runs, root)
        x = runs[i].x((min(ys) + max(ys)) / 2) if i is not None else 0
        if i is None or not ln.boundary or not ln.baseline \
                or not min(xs) + over < x < max(xs) - over:
            out.append(ln)
            continue
        whole = Polygon(ln.boundary).buffer(0)
        ink = _inked(ref, root, round(min(xs)), min(ys), round(max(xs)), max(ys))
        for a, b in ((min(xs), x - over / 2), (x + over / 2, max(xs))):
            # To its own first letter: the indent is what says a paragraph opens.
            on = [p for p in ink if a <= p <= b]
            if not on:
                continue
            a, b = max(a, on[0] - over / 2), min(b, on[-1] + over / 2)
            part = whole.intersection(box(a, min(ys), b, max(ys)))
            part = max(getattr(part, "geoms", [part]), key=lambda g: g.area)
            out.append(dataclasses.replace(
                ln, baseline=_between(ln.baseline, a, b),
                boundary=[(round(p), round(q)) for p, q in part.exterior.coords]))
    return out if runs else list(lines)


def _inked(ref: str, root: Path, x0: int, y0: float, x1: int, y1: float) -> list[int]:
    """The columns of the scan that hold ink in this box, specks aside."""
    import numpy as np
    from PIL import Image
    with Image.open(root / "scans" / f"{stem_for(ref, root)}.png") as img:
        ink = np.asarray(img.convert("L").crop((x0, round(y0), x1, round(y1)))) < 128
    return [int(x0 + c) for c in np.flatnonzero(ink.sum(axis=0) >= px(root, 2))]


def _between(baseline: list, a: float, b: float) -> list[tuple[int, int]]:
    """The part of a baseline from `a` to `b`."""
    import numpy as np
    pts = sorted((float(p[0]), float(p[1])) for p in baseline)
    xs, ys = zip(*pts, strict=True)
    return [(round(x), round(float(np.interp(x, xs, ys))))
            for x in (a, *(x for x in xs if a < x < b), b)]


def structure(root: Path, ref: str, first: str, last: str) -> str:
    """The two-column band from `first` to `last` as a structure patch sets it (`ruling patch`):
    a table of two cells to a row, a row to a pair. A paragraph that opens beside none is a second one
    in its cell. Blank for a band that is not one stretch of the page's columns."""
    from xml.sax.saxutils import escape

    from .text import book
    root = Path(root).resolve()
    if not two_columns(root, ref):
        return ""
    recs = book(root).lines(ref)
    at, ids = places(recs, ref, root), {r["index"]: r["line_id"] for r in recs}
    rows = [(ids[i], text) for _, lines in book(root).rows(ref)[0] for i, text in lines]
    names = [line for line, _ in rows]
    if first not in names or last not in names:
        return ""
    rows = rows[names.index(first):names.index(last) + 1]
    if not all(k in at for k, _ in rows) or len({at[k].stretch for k, _ in rows}) != 1:
        return ""
    pairs: dict[int, dict[str, list[list[str]]]] = {}
    for k, text in rows:
        p = at[k]
        cell = pairs.setdefault(p.pair, {LEFT: [], RIGHT: []})[p.side]
        if not cell or p.opens:
            cell.append([])
        cell[-1].append(text)

    def said(cell: list[list[str]]) -> str:
        # A line whose only word went to the line before it says nothing.
        paras = [escape(t) for p in cell if (t := " ".join(x for x in p if x.strip()))]
        return paras[0] if len(paras) == 1 else "".join(f"<p>{t}</p>" for t in paras)
    return ('<table type="columns">\n' + "\n".join(
        f"    <row><cell>{said(c[LEFT])}</cell><cell>{said(c[RIGHT])}</cell></row>"
        for _, c in sorted(pairs.items())) + "\n  </table>")
