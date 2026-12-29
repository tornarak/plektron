"""What a page prints beside its lines, and what the edition leaves out of it.

The 1900 *Materials* numbers its lines in the margin, and a reader keyed each number with the
line it stands by. Its Chukchi is not transcribed (the editor, 2026-11-16), which a page says
in the web edition's words (`tei_html.el_gap`), and what is under it moves up.

**What is a number and what is left out, the TEI says**; the scan says only where.
"""
from __future__ import annotations

import re
from collections import Counter
from itertools import groupby, pairwise, takewhile
from statistics import median

from .place import Line, _baseline, _zone
from .stream import GAPS, Text

#: The zones `ready` makes, which no store has.
NUMBER, GAP = "Printed-Number", "Printed-Gap"
#: Edges as near as this are one, and a number is as wide as this for each of its digits. In
#: dots of 300 to the inch, as all here is.
_OUT, _DIGIT = 25, 14
#: Between a number at the left and its line; and how wide one of its digits is set.
_CLEAR, _SET = 22, 18
#: How many of the lines about a line say where its column is.
_NEAR = 8
#: The most the halves of one line stand apart up and down: under one line's pitch.
_SAME = 40
#: How far short of the margin a line's box stops where it leaves out the dash at its end.
_DASH = 130
_BEFORE, _AFTER = re.compile(r"(\d+)(?: |$)"), re.compile(r"(?:^| )(\d+)$")
#: From what is said of the lines left out to the first line after them.
_UNDER = 90
_SECTION = re.compile(r"\b[IVX]+, ?\d+(?: ?[-–—] ?\d+)?")


def section(recs: list[dict]) -> str:
    """The part and the text a running head names, `I,10.`"""
    said = " ".join(r["text"] for r in recs if _zone(r, "RunningTitle"))
    found = _SECTION.search(said)
    return found[0].replace(" ", "") + "." if found else ""


def _wording(quantity: str, unit: str, reason: str) -> str:
    if unit == "column" and quantity == "1":
        return f"[a printed column {reason} here]"
    if not quantity:
        return f"[printed text {reason} here]"
    return f"[{quantity} printed {unit}{'' if quantity == '1' else 's'} {reason} here]"


def _edges(r: dict, others: list[dict]) -> tuple[float, float]:
    """Where the lines about this one begin and end."""
    def usual(values: list[float]) -> float:
        return max(values, key=lambda v: (sum(abs(v - w) < _OUT / 2 for w in values), -v))
    near = sorted(others, key=lambda o: abs(_baseline(o) - _baseline(r)))[:_NEAR]
    if not near:
        return r["hpos"], r["hpos"] + r["width"]
    return usual([o["hpos"] for o in near]), usual([o["hpos"] + o["width"] for o in near])


def _parted(recs: list[dict], text: Text, ref: str) -> list[dict]:
    """Each line that has a number beside it, and the number."""
    said = set(text.numbers[ref])

    def number(r: dict) -> re.Match | None:
        words = r["text"].strip()
        if not _zone(r, "Main") or text.has(ref, words):
            return None
        return next((m for m in (_BEFORE.match(words), _AFTER.search(words))
                     if m and m[1] in said), None)
    beside = {id(r): m for r in recs if (m := number(r))}
    plain = [r for r in recs if _zone(r, "Main") and r["text"].strip() and id(r) not in beside]
    out = []
    for r in recs:
        if not (m := beside.get(id(r))):
            out.append(r)
            continue
        first, wide, end = not m.start(), _DIGIT * len(m[1]), r["hpos"] + r["width"]
        left, right = _edges(r, plain)
        x0, x1 = (left, end) if first else (r["hpos"], right)
        rest = m.string[m.end():] if first else m.string[:m.start()]
        if rest:
            out.append(r | {"text": rest, "hpos": x0, "width": x1 - x0})
        out.append(r | {"text": m[1], "zone": NUMBER, "width": wide,
                        "hpos": min(r["hpos"], left - _CLEAR - _SET * len(m[1]))
                        if first and rest else r["hpos"] if first else end - wide})
    return out


def _level(recs: list[dict], low: list[dict]) -> list[dict]:
    """The lines, each with its baseline where its letters stand: `low` have their box's
    bottom, and a box that took in some of the line over it is no lower for that. **One out
    of place between two that are not** stands half way."""
    usual, at = median(r["height"] for r in low), {}
    for r in low:
        at[id(r)] = float(r["baseline"].split()[1]) - .4 * min(r["height"], usual)
    rows = sorted((r for r in low if _zone(r, "Main") and r["width"] > 4 * _OUT),
                  key=lambda r: at[id(r)])
    ys = [at[id(r)] for r in rows]
    step = median([b - a for a, b in pairwise(ys)] or [0])
    for i in range(1, len(rows) - 1):
        if abs(ys[i + 1] - ys[i - 1] - 2 * step) < _OUT / 2 and \
                min(ys[i] - ys[i - 1], ys[i + 1] - ys[i]) > .6 * step:
            ys[i] = at[id(rows[i])] = (ys[i - 1] + ys[i + 1]) / 2
    return [r | {"baseline": " ".join(str(at[id(r)]) if i % 2 else n
                                      for i, n in enumerate(r["baseline"].split()))}
            if id(r) in at else r for r in recs]


def mended(recs: list[dict]) -> list[dict]:
    """A leaf's lines as its print has them, where they are a PDF's text layer: that gives a
    box for each, and now and then two for one. A leaf whose lines were drawn on their
    letters is left as it is."""
    said = [r for r in recs if r["text"].strip()]
    low = [r for r in said if float(r["baseline"].split()[1]) >= r["vpos"] + .8 * r["height"]]
    return _dashed(_whole(_down(_within(_level(recs, low))))) if len(low) > len(said) / 2 else recs


def lost(recs: list[dict], made: list[dict]) -> str:
    """What the lines have and the mended ones do not, but for a sliver that repeats the line
    it stands in: a leaf is read back against its mended lines, which cannot tell."""
    def signs(some: list[dict]) -> Counter:
        return Counter(c for r in some for c in r["text"] if not c.isspace())
    gone = signs(recs) - signs(made)
    for r in recs if gone else ():
        if any(r is not o and len(r["text"]) < len(o["text"]) and r["text"] in o["text"]
               and abs(_baseline(r) - _baseline(o)) < _SAME for o in recs):
            gone -= signs([r])
    return "".join(sorted(gone.elements()))


def _within(recs: list[dict]) -> list[dict]:
    """The lines, a box that begins off the leaf cut to the column."""
    main = [r for r in recs if _zone(r, "Main") and r["text"].strip() and r["hpos"] >= 0]
    out = []
    for r in recs:
        if r["hpos"] < 0 and r["width"] > 5 * _OUT and _zone(r, "Main") and main:
            x0, x1 = _edges(r, main)
            ys = r["baseline"].split()[1::2]
            r = r | {"hpos": x0, "width": x1 - x0, "baseline": f"{x0} {ys[0]} {x1} {ys[-1]}"}
        out.append(r)
    return out


def _down(recs: list[dict]) -> list[dict]:
    """The lines, the pieces of a number that stands beside a note made one: each lies in the
    one before."""
    out: list[dict] = []
    for r in recs:
        last = out[-1] if out else r
        if last is not r and _zone(r, "MarginText") and r["text"].strip() and \
                last["zone"] == r["zone"] and last["hpos"] < r["hpos"] and \
                r["hpos"] + r["width"] <= last["hpos"] + last["width"] + 2 and \
                abs(_baseline(r) - _baseline(last)) < _OUT:
            more = r["text"].strip()
            out[-1] = last | {"text": last["text"].strip() + " " * (more not in ".,") + more}
        else:
            out.append(r)
    return out


def _dashed(recs: list[dict]) -> list[dict]:
    """The lines, one that ends in a dash its box left out drawn to the margin."""
    main = [r for r in recs if _zone(r, "Main") and r["text"].strip()]
    out = []
    for r in recs:
        if r["text"].rstrip().endswith("—") and any(r is o for o in main) and len(main) > 1:
            end = r["hpos"] + r["width"]
            right = _edges(r, [o for o in main if o is not r])[1]
            if 0 < right - end < _DASH:
                r = r | {"width": right - r["hpos"]}
        out.append(r)
    return out


def _whole(recs: list[dict]) -> list[dict]:
    """The lines, where the scan's reader took one for two: its halves made one again, and a
    sliver of it that says over what the line has already dropped."""
    main = [r for r in recs if _zone(r, "Main") and r["text"].strip()]
    gone, made = set(), {}
    for r in recs:
        if (words := r["text"].strip()) and any(
                o is not r and o["width"] > 5 * r["width"] and words in o["text"] and
                o["hpos"] <= r["hpos"] and r["hpos"] + r["width"] <= o["hpos"] + o["width"] and
                abs(_baseline(o) - _baseline(r)) < _OUT for o in recs):
            gone.add(id(r))
    rows = sorted((r for r in main if id(r) not in gone), key=_baseline)
    for n, a in enumerate(rows):
        near = [r for r in rows[max(0, n - _NEAR):n + _NEAR + 1] if r is not a]
        if not near:
            continue
        left, right = _edges(a, near)
        if abs(a["hpos"] - left) > _OUT or a["hpos"] + a["width"] > right - _OUT:
            continue
        line = [a, *sorted((r for r in near if abs(_baseline(r) - _baseline(a)) < _SAME and
                            r["hpos"] > left + 2 * _OUT), key=lambda r: r["hpos"])]
        end = line[-1]["hpos"] + line[-1]["width"]
        if len(line) < 2 or abs(end - right) > _OUT or \
                not .8 < sum(r["width"] for r in line) / (right - left) < 1.2:
            continue
        # In a list of two columns the lines over and under it are two as well.
        ids = {id(r) for r in line}
        rest = [r for r in rows if id(r) not in ids]
        at = sum(_baseline(r) < _baseline(a) for r in rest)
        if any(abs(_baseline(r) - _baseline(o)) <= _OUT
               for k in (at - 1, at) if 0 <= k < len(rest) for r in [rest[k]]
               for o in rest[max(0, k - 1):k + 2] if o is not r):
            continue
        words = a["text"].strip()
        for r in line[1:]:
            more = r["text"].strip()
            words += " " * (more[0] not in "!?,.;:»)") + more
        level, x0 = max(line, key=lambda r: r["width"]), a["hpos"]
        ys = level["baseline"].split()[1::2]
        made[id(a)] = level | {"text": words, "hpos": x0, "width": end - x0, "index": a["index"],
                               "baseline": f"{x0} {ys[0]} {end} {ys[-1]}"}
        gone |= ids - {id(a)}
    return [made.get(id(r), r) for r in recs if id(r) not in gone]


def _up(r: dict, by: float) -> dict:
    xy = [float(n) for n in r["baseline"].split()]
    return r | {"vpos": r["vpos"] - by, "baseline": " ".join(
        str(n - by * (i % 2)) for i, n in enumerate(xy))}


def _said_at(r: dict, one: tuple[str, str, str], x: float, y: float, width: float) -> dict:
    return r | {"text": _wording(*one), "zone": GAP, "hpos": x, "width": width, "vpos": y - 40,
                "height": 50, "baseline": f"{x} {y} {x + width} {y}"}


def _beside(rows: list[dict], gaps: list[tuple[str, str, str]]) -> list[dict]:
    """The lines, with what is said of the one column left out in its place: at the left,
    level with the first line of the column beside it."""
    main = [r for r in rows if _zone(r, "Main") and r["text"].strip()]
    if {unit for _, unit, _ in gaps} != {"column"} or not main:
        return []
    wide = [*main, *(r for r in rows if _zone(r, "RunningTitle"))]
    left, right = min(r["hpos"] for r in wide), max(r["hpos"] + r["width"] for r in wide)
    column = [r for r in main if r["hpos"] > (left + right) / 2 - _OUT and "Other" not in r["zone"]]
    if len(column) < len(gaps):
        return []
    # One under another are parted where the lines beside them stand furthest apart.
    parted = sorted(range(1, len(column)), reverse=True,
                    key=lambda i: _baseline(column[i]) - _baseline(column[i - 1]))
    opens = {id(column[i]): one for i, one in zip(
        sorted([0, *parted[:len(gaps) - 1]]), gaps, strict=True)}
    out = []
    for r in rows:
        if id(r) in opens:
            out.append(_said_at(r, opens[id(r)], left, _baseline(r), r["hpos"] - left - _OUT))
        out.append(r)
    return out


def _closed(recs: list[dict], gaps: list[tuple[str, str, str]], ref: str) -> list[dict]:
    """The lines with what is said of those left out, and each after them moved up."""
    rows = sorted(recs, key=_baseline)
    runs = [list(g) for left_out, g in groupby(
        (r for r in rows if not _zone(r, "RunningTitle")),
        lambda r: not r["text"].strip()) if left_out]
    if beside := _beside([r for r in rows if r["text"].strip()], gaps):
        return beside
    columns = list(takewhile(lambda gap: gap[1] == "column", gaps))
    if columns and runs and (beside := _beside(rows, columns)):
        rows, gaps = beside, gaps[len(columns):]
    if not runs:
        raise ValueError(f"{ref}: the scan has no place for what the text says is "
                         "not transcribed")
    # A speck the scan's reader took for a line is a run too, and the shortest of them.
    kept = sorted(sorted(runs, key=len, reverse=True)[:len(gaps)], key=lambda g: _baseline(g[0]))
    # Fewer runs than omissions: the last holds what is left of them.
    said = [gaps[i:i + 1] for i in range(len(kept) - 1)] + [gaps[len(kept) - 1:]]
    opens = {id(g[0]): (g, words) for g, words in zip(kept, said, strict=True)}
    skip = {id(r) for g in runs for r in g}
    out, by, due = [], 0.0, None
    for r in rows:
        if id(r) in opens:
            g, words = opens[id(r)]
            # Two with no line between them stand one under the other.
            wide = max(n["width"] for n in g)
            at = next(n for n in g if n["width"] > wide / 2)      # and not a speck over it
            top = due if due is not None else _baseline(at) - by
            for i, one in enumerate(words):
                y = top + i * _UNDER * .7
                out.append(_said_at(at, one, at["hpos"], y, at["width"]))
            due = top + (len(words) - 1) * _UNDER * .7 + _UNDER
        elif id(r) not in skip:
            if due is not None and not _zone(r, "RunningTitle"):
                by, due = _baseline(r) - due, None
            out.append(_up(r, by) if by and _zone(r, "Main") else r)
    return out


def levels(text: Text, ref: str, lines: list[Line]) -> list[float | None]:
    """How far down the page each of the leaf's headings has its first line. None for one the
    print has no line of."""
    def bare(words: str) -> str:
        return "".join(c for c in words if c not in GAPS)
    rows = [(bare(ln.text), ln.y) for ln in sorted(lines, key=lambda ln: ln.y)
            if ln.kind not in ("number", "folio", "gap")]
    out, at = [], 0
    for title in map(bare, text.titles.get(ref, [])):
        i = next((i for i in range(at, len(rows)) if rows[i][0] and title.startswith(rows[i][0])),
                 None)
        out.append(None if i is None else rows[i][1])
        at = at if i is None else i + 1
    return out


def ready(recs: list[dict], text: Text, ref: str) -> list[dict]:
    """A leaf's lines as its page is set from them."""
    if gaps := text.gaps.get(ref):
        recs = _closed(recs, gaps, ref)
    recs = _parted(recs, text, ref) if ref in text.numbers else recs
    return [r | {"small": True} if _zone(r, "Main") and text.small(ref, r["text"]) else r
            for r in recs]
