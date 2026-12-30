"""A line's outline and baseline drawn from its ink, for a page whose boxes were not.

A PDF's text layer gives a line a rectangle made of font metrics (`textlayer`). It can stop
short of a final stop or dash, cut the accent off a capital, or stand half a line high on a
heading. Zones and crops do not mind. A recognizer does: shown a line whose text ends in a
stop and whose picture has none, it learns to put stops where it sees none.

**`fit` never asks the text**, so that lines a model is trained on and lines it is given to
read are cut alike. `astray` does, for training alone: it says how badly a line's words suit
the ink they were given, which shows a box that stands a whole line off.

Sizes are shares of `small`, the height of a small letter, measured on each line.
"""
from __future__ import annotations

from dataclasses import dataclass

#: A box is `(x0, y0, x1, y1)` in raster pixels.
Box = tuple[int, int, int, int]

#: From a line's foot, in small letters: how far up its accents reach, and how far down its
#: tails and commas do.
UP, DOWN = 2.3, 0.75
#: How wide a space may be and what stands after it still be the line's, at its right end.
#: A dash is set off by a space there. At the left nothing is: what stands off is a line
#: number or a note's, so only what all but touches is taken.
REACH_RIGHT, REACH_LEFT = 1.3, 0.3
#: The share of a line's letters that stand on its foot; tails and capitals' feet are the
#: rest. A box with fewer lies across two lines.
ON_ONE_FOOT = 0.6
#: Less ink than a square of this side is a speck.
SPECK = 0.12


@dataclass(frozen=True)
class Fit:
    """A line as its ink has it: the outline, clockwise, and the baseline's two ends."""
    points: list[tuple[int, int]]
    baseline: tuple[tuple[int, int], tuple[int, int]]

    @property
    def box(self) -> Box:
        xs, ys = zip(*self.points, strict=True)
        return min(xs), min(ys), max(xs), max(ys)


def fit(ink, boxes: list[Box]) -> list[Fit | None]:
    """Each box's line as its ink has it, or `None` where the box holds no letter or lies
    across two lines.

    Give it **every** line of the page, those with no text too: a mark goes to the line it
    sits on, and a line left out loses its marks to its neighbours.
    """
    import numpy as np
    from scipy import ndimage
    if not boxes:
        return []
    label, n = ndimage.label(ink, structure=np.ones((3, 3)))
    if not n:
        return [None] * len(boxes)
    area = np.bincount(label.ravel())[1:]
    at = np.array([(s[1].start, s[0].start, s[1].stop, s[0].stop)
                   for s in ndimage.find_objects(label)])
    left, top, right, foot = at.T
    high, wide = foot - top, right - left
    lines = np.array(boxes)
    usual = float(np.median(lines[:, 3] - lines[:, 1]))

    # The letters of each line: the tall marks, each to the box it lies in most.
    tall = np.flatnonzero((high >= .3 * usual) & (high <= 2 * usual) & (wide <= 4 * usual))
    share = np.stack([
        np.clip(np.minimum(foot[tall], y1) - np.maximum(top[tall], y0), 0, None)
        * (np.minimum(right[tall], x1) - np.maximum(left[tall], x0) > 0)
        for x0, y0, x1, y1 in boxes])
    whose = np.where(share.max(axis=0) > 0, share.argmax(axis=0), -1)
    feet, small, ends = {}, {}, {}
    for i in range(len(boxes)):
        mine = tall[whose == i]
        if not len(mine):
            continue
        h = np.sort(high[mine])
        # The lower third is small letters, but in a line of three or four figures.
        small[i] = float(h[len(h) // 3]) if len(h) > 4 else float(h[-1]) * .7
        level = np.sort(foot[mine])[len(mine) // 2]     # a letter's own, never a mean of two
        body = mine[np.abs(foot[mine] - level) <= .25 * small[i]]
        if len(mine) >= 6 and len(body) < ON_ONE_FOOT * len(mine):
            continue
        slope = 0.0
        if len(body) >= 8:
            slope = float(np.polyfit(left[body], foot[body], 1)[0])
            if abs(slope) > .02:                    # a crooked fit, not a crooked line
                slope = 0.0
        feet[i] = (slope, float(np.median(foot[body] - slope * left[body])))
        ends[i] = (int(left[mine].min()), int(right[mine].max()))
    if not feet:
        return [None] * len(boxes)

    # Every mark that is no speck, to the line it sits on.
    middle, centre = (top + foot) / 2, (left + right) / 2
    keep = np.flatnonzero((high <= 2.6 * usual) & (wide <= 4 * usual))
    owner = np.full(n, -1)
    best = np.full(n, np.inf)
    for i, (slope, base) in feet.items():
        s = small[i]
        line = slope * centre[keep] + base
        a, b = ends[i]
        x0, _, x1, _ = boxes[i]
        near = ((area[keep] >= (SPECK * s) ** 2)
                & (top[keep] >= line - UP * s - .3 * s) & (middle[keep] >= line - UP * s)
                & (foot[keep] <= line + DOWN * s)
                & (right[keep] > min(a, x0) - 6 * s) & (left[keep] < max(b, x1) + 6 * s))
        # How far off the line's own band, from its foot to a small letter's top.
        off = np.maximum(line - s - foot[keep], top[keep] - line).clip(0) \
            + .01 * np.abs(middle[keep] - (line - .5 * s))
        better = near & (off < best[keep])
        best[keep[better]] = off[better]
        owner[keep[better]] = i
    # A letter off every band is still its box's; a tall comma is its band's.
    owner[tall] = np.where((owner[tall] < 0) & (whose >= 0), whose, owner[tall])

    out: list[Fit | None] = []
    for i in range(len(boxes)):
        if i not in feet:
            out.append(None)
            continue
        mine = np.flatnonzero(owner == i)
        s = small[i]
        a, b = ends[i]
        mine = mine[np.argsort(left[mine])]
        inside = mine[(right[mine] > a) & (left[mine] < b)]
        if not len(inside):                         # its letters were all another line's
            out.append(None)
            continue
        a, b = min(a, int(left[inside].min())), max(b, int(right[inside].max()))
        for k in mine[left[mine] >= b]:             # on to the right, a space at a time
            if left[k] - b > REACH_RIGHT * s:
                break
            inside, b = np.append(inside, k), max(b, int(right[k]))
        for k in mine[right[mine] <= a][::-1]:
            if a - right[k] > REACH_LEFT * s:
                break
            inside, a = np.append(inside, k), min(a, int(left[k]))
        out.append(_outline(at[inside], a, b, feet[i], s, ink.shape))
    return out


def _outline(marks, a: int, b: int, foot: tuple[float, float], s: float,
             size: tuple[int, int]) -> Fit:
    """Round the line's own marks, step by step, so that a neighbour's tail stays out."""
    import numpy as np
    height, width = size
    pad = max(2, round(.1 * s))
    a, b = max(0, a - pad), min(width - 1, b + pad)
    slope, base = foot
    n = max(1, round((b - a) / s))
    cuts = np.linspace(a, b, n + 1).round().astype(int)
    tops, feet = [], []
    for x0, x1 in zip(cuts[:-1], cuts[1:], strict=True):
        here = marks[(marks[:, 2] > x0 - pad) & (marks[:, 0] < x1 + pad)]
        line = slope * (x0 + x1) / 2 + base
        tops.append(min([line - 1.1 * s, *(here[:, 1] - pad)]))
        feet.append(max([line + .1 * s, *(here[:, 3] + pad)]))
    up = [int(v) for v in np.clip(tops, 0, height - 1)]
    down = [int(v) for v in np.clip(feet, 0, height - 1)]
    steps = list(zip(cuts[:-1], cuts[1:], strict=True))
    points = [(int(x), y) for (x0, x1), y in zip(steps, up, strict=True) for x in (x0, x1)]
    points += [(int(x), y) for (x0, x1), y in zip(steps[::-1], down[::-1], strict=True)
               for x in (x1, x0)]

    def on(x: int) -> tuple[int, int]:
        return x, int(np.clip(round(slope * x + base), 0, height - 1))
    return Fit(points, (on(int(a)), on(int(b))))


#: How wide a character is beside a small letter, near enough to say where the spaces fall.
_WIDTHS = {**dict.fromkeys("іїјl.,;:!'’()[]1", .55), **dict.fromkeys("шщжмюыфѡШЩЖМЮФwm", 1.45),
           "—": 1.6}
_SPACE = .7


def astray(ink, line: Fit, text: str) -> float | None:
    """How far, in letters, the gaps in a line's ink lie from its text's spaces on average.

    A line of its own words is a third of a letter off; one with another line's, two and
    more. `None` for fewer than two spaces, which say nothing.
    """
    import unicodedata

    import numpy as np

    from .lines import _runs
    plain = [c for c in unicodedata.normalize("NFD", text.strip())
             if not unicodedata.combining(c)]
    along, spaces = 0.0, []
    for c in plain:
        wide = _SPACE if c == " " else _WIDTHS.get(c, 1.25 if c.isupper() else 1)
        if c == " ":
            spaces.append(along + wide / 2)
        along += wide
    if len(spaces) < 2:
        return None
    x0, _, x1, _ = line.box
    there = np.zeros(x1 - x0, bool)
    steps = len(line.points) // 4
    for k in range(steps):                          # the outline's own steps, top and foot
        (a, up), (b, _) = line.points[2 * k:2 * k + 2]
        down = line.points[-1 - 2 * k][1]
        there[a - x0:b - x0] = ink[up:down, a:b].any(axis=0)
    gaps = [(b - a, (a + b) / 2) for a, b in _runs(~there) if a > 0 and b < len(there)]
    if len(gaps) < len(spaces):
        return float(len(plain))
    found = np.sort([at for _, at in sorted(gaps, reverse=True)[:len(spaces)]]) / len(there)
    return float(np.mean(np.abs(found - np.array(spaces) / along)) * len(plain))
