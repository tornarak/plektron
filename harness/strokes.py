"""The strokes a reader of a page leaves out unseen: a dash, and a stress mark over a letter.

Nothing in the text shows one is gone, since the words read well without it. So the thin
marks on a line's scan are counted by their shape and set beside the line's own. **Report
only, and one way only**: a line whose scan shows more than its text. One the text has and
the shape was not found for is the check's own miss, and `seen` counts those.

Sizes are shares of a small letter's height, measured on each line, so that a book in
smaller type needs no numbers of its own.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .figures import page_zones
from .keying import rules
from .lines import ink_mask, page_lines
from .paths import scan_for
from .readings import text_source

DASH = "—"
#: Stress as a mark over the letter. A book that prints it beside the letter (`ˊ`) is asked
#: of dashes alone: that mark is some six pixels, and no shape tells it from a speck.
OVER = ("\u0301", "\u0300")
#: A letter with a free top of its own, or whose top breaks off in the print, and how many
#: letters to either side it hides: a mark's place in the line is an estimate.
TOPPED = (("йЙ", 4), ("бБ", 2))
MARKS = ("dash", "stress")
#: Printed as long as a dash: the hyphen of a range (`1811-12`, `a-c`), a fraction's bar.
LIKE_A_DASH = re.compile(r"\d[-–/]\d|\b\w[-–]\w\b")


def missing(ref: str, root: Path) -> dict:
    """`rows`, the lines of this page whose scan shows more dashes or stress marks than their
    text has; and `seen`, per mark, how many the text has and how many of those were found."""
    root = Path(root)
    over = OVER[0] in rules(root).inventory
    lines = [r for r in page_lines(text_source(ref, root)[0], root, ref=ref)
             if (r.get("text") or "").strip() and r.get("hpos") is not None]
    seen = {m: (0, 0) for m in MARKS if m == "dash" or over}
    rows: list[dict] = []
    if not lines:
        return {"rows": rows, "seen": seen}
    ink = ink_mask(scan_for(ref, root)).copy()
    for z in page_zones(ref, root):
        x, y = max(0, int(z["hpos"])), max(0, int(z["vpos"]))
        ink[y:y + int(z["height"]), x:x + int(z["width"])] = False
    ends = sorted(r["hpos"] + r["width"] for r in lines)
    column = int(ends[int(len(ends) * .8)])          # where a line's box may stop short of
    for r in lines:
        text = unicodedata.normalize("NFC", r["text"])
        beside = [int(q["hpos"]) for q in lines if q["hpos"] >= r["hpos"] + r["width"] * .9
                  and abs(q["vpos"] + q["height"] / 2 - r["vpos"] - r["height"] / 2)
                  < r["height"] / 2]                 # a table's next column
        dashes, over_letters = _strokes(ink, r, min([column, *beside]), min(beside, default=0))
        width = int(r["width"])
        there = [round(x / width * len(text)) for x in over_letters]
        got = {"dash": [round(x / width * len(text)) for x in dashes],
               "stress": [i for i in there if not any(
                   c in tops for tops, n in TOPPED for c in text[max(0, i - n):i + n + 1])]}
        nfd = unicodedata.normalize("NFD", text)
        has = {"dash": text.count(DASH), "stress": sum(nfd.count(c) for c in OVER)}
        spare = {"dash": len(LIKE_A_DASH.findall(text)), "stress": 0}
        for m in seen:
            n = len(got[m])
            seen[m] = (seen[m][0] + has[m], seen[m][1] + min(has[m], n))
            if n > has[m] + spare[m]:
                rows.append({"ref": ref, "line": r["index"], "mark": m, "text": has[m],
                             "scan": n, "near": " | ".join(
                                 text[max(0, i - 6):i + 6].strip() for i in got[m]),
                             "says": text})
    return {"rows": rows, "seen": seen}


def _strokes(ink, line: dict, column: int, stop: int) -> tuple[list[int], list[int]]:
    """Where along a line its dashes stand, and the slanted marks over its letters. Looked for
    a little past the line's box and as far as the `column` runs, and never past `stop`, where
    another line begins (0, none does)."""
    import numpy as np
    from scipy import ndimage
    x, y, w, h = (int(line[k]) for k in ("hpos", "vpos", "width", "height"))
    x, top = max(0, x), max(0, y - h // 8)
    end = max(x + w + h, column + h // 6)
    strip = ink[top:y + h, x:min(end, stop) if stop else end]
    if not strip.size:
        return [], []
    label, _n = ndimage.label(strip, structure=np.ones((3, 3)))
    parts = ndimage.find_objects(label)
    size = [(p[0].stop - p[0].start, p[1].stop - p[1].start) for p in parts]
    tall = sorted(a for a, b in size if a > h * .2 and b > h * .08)
    if len(tall) < 4:
        return [], []
    small = tall[len(tall) // 3]                      # a small letter's height
    letters = [p for p, (a, b) in zip(parts, size, strict=True)
               if a >= small * .8 and b >= small * .3]
    if not letters:
        return [], []
    foot = float(np.median([p[0].stop for p in letters]))
    dashes, over = [], []
    for k, (p, (a, b)) in enumerate(zip(parts, size, strict=True), 1):
        middle = (p[0].start + p[0].stop) / 2
        if (b >= small * .8 and a <= small * .3 and b > 4 * a
                and foot - small * .85 < middle < foot - small * .12):
            dashes.append(p[1].start)
        elif (small * .28 <= a <= small * .65 and small * .15 <= b <= small * .55
              and p[0].start > 0 and foot - small * 1.95 <= p[0].start
              and p[0].stop <= foot - small * .88):
            ys, xs = np.nonzero(label[p] == k)
            slant = abs(np.corrcoef(xs, ys)[0, 1]) if len(set(xs)) > 2 else 0
            centre = (p[1].start + p[1].stop) / 2
            if slant >= .2 and .25 < len(xs) / (a * b) < .8 and any(
                    q[1].start - small * .1 <= centre <= q[1].stop + small * .25
                    and -small * .1 <= q[0].start - p[0].stop <= small * .6 for q in letters):
                over.append(p[1].start)
    return dashes, over
