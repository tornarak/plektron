"""Do a page's paragraphs open where its lines are set in? `zones indents`.

A reviewer's word for an indent is no evidence: one model "confirmed in zoom" paragraphs that open
flush, on three pages of *The Koryak*. A line's box says where it starts, so every reviewed page is
held to that. `faults` is pure. Each line is set against those beside it in its own zone, since a
column narrows by a picture and leans on a page that was scanned crooked.
"""
from __future__ import annotations

from pathlib import Path
from statistics import median

from .shortfalls import EVEN, SET_IN

OPENS, RUNS_ON = "MainZone-P", "MainZone-Continued"


def _inward(lines: list[dict], i: int, tall: float) -> float | None:
    """How far line `i` starts to the right of those beside it, in lines' heights. None where
    nothing beside it says: it is alone, or what follows is ragged."""
    at = lines[i]["hpos"]
    beside = [r["hpos"] for r in (lines[max(i - 1, 0):i] + lines[i + 1:i + 3])]
    if not beside or max(beside) - min(beside) > EVEN * tall:
        return None
    return (at - median(beside)) / tall


def faults(zones: list[dict], lines: list[dict]) -> list[dict]:
    """`{line, zone, what, heights, text}` for each line that is set in and opens nothing, and
    each paragraph that opens flush."""
    from .lines import line_band
    lines = [r for r in lines if r.get("height") and r.get("hpos") is not None]
    if not lines:
        return []
    tall, by, out = median(r["height"] for r in lines), {}, []
    for r in lines:
        if (z := line_band(r, zones)) is not None:
            by.setdefault(z, []).append(r)
    for z, mine in by.items():
        label = zones[z]["label"]
        if label not in (OPENS, RUNS_ON):
            continue
        mine = sorted(mine, key=lambda r: r["vpos"])
        for i, r in enumerate(mine):
            inward = _inward(mine, i, tall)
            if inward is None:
                continue
            set_in = SET_IN[0] < inward < SET_IN[1]
            if i and set_in:
                what = "set in, and opens nothing"
            # Far to the left of what follows is a line over a picture, and no witness.
            elif not i and label == OPENS and abs(inward) <= EVEN:
                what = "a paragraph that opens flush"
            elif not i and label == RUNS_ON and set_in:
                what = "runs on, and is set in"
            else:
                continue
            out.append({"line": r["index"], "zone": label, "what": what,
                        "heights": round(inward, 2), "text": (r.get("text") or "")[:60]})
    return out


def over(refs: list[str], root: Path, tick=None) -> list[dict]:
    """The faults of these pages as their zones stand: the editor's, a model's, or what a review
    not yet taken in makes of them."""
    from .parallel import ptrack
    from .zones_accept import standing
    out = []
    for ref in ptrack(refs, tick):
        now = standing(ref, root)
        out += [{"ref": ref, **f} for f in faults(now.get("zones") or [], now.get("lines") or [])]
    return out
