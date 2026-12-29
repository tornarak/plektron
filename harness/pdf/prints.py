"""What a page prints beside its lines, and what the edition leaves out of it.

The 1900 *Materials* numbers its lines in the margin, and a reader keyed each number with the
line it stands by. Its Chukchi is not transcribed (the editor, 2026-11-16), which a page says
in the web edition's words (`tei_html.el_gap`), and what is under it moves up.

**What is a number and what is left out, the TEI says**; the scan says only where.
"""
from __future__ import annotations

import re
from itertools import groupby

from .place import Line, _baseline, _zone
from .stream import GAPS, Text

#: The zones `ready` makes, which no store has.
NUMBER, GAP = "Printed-Number", "Printed-Gap"
#: Edges as near as this are one, and a number is as wide as this for each of its digits. In
#: dots of 300 to the inch, as all here is.
_OUT, _DIGIT = 25, 14
#: How many of the lines about a line say where its column is.
_NEAR = 8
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
                        "hpos": r["hpos"] if first else end - wide})
    return out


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
    main = [r for r in rows if _zone(r, "Main")]
    if len(gaps) != 1 or gaps[0][1] != "column" or not main:
        return []
    left, right = min(r["hpos"] for r in main), max(r["hpos"] + r["width"] for r in main)
    column = [r for r in main if r["hpos"] > (left + right) / 2 - _OUT and "Other" not in r["zone"]]
    if not column:
        return []
    first = column[0]
    said = _said_at(first, gaps[0], left, _baseline(first), first["hpos"] - left - _OUT)
    at = rows.index(first)
    return [*rows[:at], said, *rows[at:]]


def _closed(recs: list[dict], gaps: list[tuple[str, str, str]], ref: str) -> list[dict]:
    """The lines with what is said of those left out, and each after them moved up."""
    rows = sorted(recs, key=_baseline)
    runs = [list(g) for left_out, g in groupby(
        (r for r in rows if not _zone(r, "RunningTitle")),
        lambda r: not r["text"].strip()) if left_out]
    if not runs and (beside := _beside(rows, gaps)):
        return beside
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
            top = due if due is not None else _baseline(g[0]) - by
            for i, one in enumerate(words):
                y = top + i * _UNDER * .7
                out.append(_said_at(r, one, r["hpos"], y, r["width"]))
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
