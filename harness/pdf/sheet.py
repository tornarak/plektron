"""What stands on a leaf of the book, as `book.typ` is given it: every line where Brill's
stood, in points from the page's corner.

**Runs** are how every word reaches the page: `[what it leads to, its kind, [[words, face],
...]]`, where a face is `it`, `sc`, both, or `gap`, the wider space after a sentence.

Small capitals and italics are set by rule, since the text records neither: a heading run
into its paragraph by how it is keyed (`keying_spec.md` §2.13), the letters of a figure, and
a species by its Latin name (`stream.py`).

**Imports no store**: it is given the lines, the words and the pictures' files.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import groupby

from .place import ACROSS, Leaf, Line
from .shape import CHUKCHEE, Shape
from .stream import Char, Text

_SMALL = {"OF", "AND", "THE", "IN", "TO", "WITH", "FOR", "ON", "FROM"}
_LETTERS = re.compile(r"Figs?\. \d+[¹²³]?((?:, ?[a-z](?:-[a-z])?(?![a-z]))+)")
_CAPITALS = re.compile(r"\b[А-ЯѢІѲ]{6,}\b|\b[А-ЯѢІѲ]{2,}(?: [А-ЯѢІѲ]{2,})+\b")
_LINE = re.compile(r"\(стр\. [^)]*\)\.?")
_SENTENCE = re.compile(r"(?<!\b[A-Z])(?<!\bMr)(?<!\bDr)(?<!\bSt)[.?!][”’)]?[¹²³⁴-⁹]? (?=[“(]?[A-Z])")
#: What a plate leaves bare, in points: at either side, above and below.
_BARE = (76, 66, 60)


@dataclass(frozen=True)
class Head:
    """What stands over a page: the book, the chapter, the section, and the number."""
    title: str
    chapter: str
    section: str
    folio: str


@dataclass(frozen=True)
class Mark:
    title: str
    target: str


@dataclass(frozen=True)
class Shown:
    """A picture, by its file's name, or a caption, by its printed lines. **A caption with both is
    shown as its picture**: nobody has read it whole. `box` is the scan's: left, top, width
    and height. `turn` is how far clockwise it is to be turned to stand upright, as the
    picture's file already does; it is shown as the page prints it."""
    box: tuple[float, float, float, float]
    picture: str = ""
    words: Sequence[str] = ()
    turn: int = 0
    #: What a picture shows, for a reader who cannot see it.
    alt: str = ""


Runs = list[list]


def run(words: str, to: str = "", cls: str = "", face: str = "") -> list:
    return [to, cls, [[words, face]]]


def said(runs: Runs) -> str:
    """The words of some runs."""
    return "".join(w for _, _, parts in runs for w, _ in parts)


def _round(**at: float) -> dict[str, float]:
    return {k: round(v, 3) for k, v in at.items()}


def _small(words: str) -> list[bool]:
    """Which letters of a heading in capitals are small ones."""
    out = [False] * len(words)
    for w in re.finditer(r"[^ \-]+", words):
        minor = w.start() and w[0].strip(".,;") in _SMALL
        for i in range(w.start() + (not minor), w.end()):
            out[i] = True
        if minor:
            out[w.start() - 1] = True
    return out


def inline(chars: Sequence[Char], heading: bool = False, upright: bool = False) -> Runs:
    """Characters as runs: links, italics, small capitals. `upright` is the shape's."""
    words = "".join(c.ch for c in chars)
    chars, small = list(chars), [False] * len(words)
    run_in = next((i for i, c in enumerate(chars) if not c.label), len(chars))
    head = words if heading else words[:run_in].rstrip()
    if head and head == head.upper():
        small[:len(head)] = _small(head)
    elif head and not upright:
        chars[:len(head)] = [replace(c, italic=True) for c in chars[:len(head)]]
    for m in _LETTERS.finditer(words):
        for i in range(*m.span(1)):
            if words[i].isalpha():
                chars[i] = replace(chars[i], italic=True)
    for m in _LINE.finditer(words) if upright else ():
        chars[m.start():m.end()] = [replace(c, italic=True) for c in chars[m.start():m.end()]]
    for m in _CAPITALS.finditer(words):
        if not any(small[m.start():m.end()]) and len(m[0]) > 5:
            small[m.start():m.end()] = _small(m[0])
    wide = {m.end() - 1 for m in _SENTENCE.finditer(words)}

    out = []
    for (href, cls), link in groupby(enumerate(chars), lambda p: (p[1].href, p[1].cls)):
        parts: list[list[str]] = []
        for i, c in link:
            face = "it" * c.italic + "sc" * small[i]
            if i in wide:
                parts.append(["", "gap"])
            if not parts or parts[-1][1] != face:
                parts.append(["", face])
            parts[-1][0] += c.ch.lower() if small[i] else c.ch
        out.append([href, cls if href else "", parts])
    return out


def _line(line: Line, chars: Sequence[Char], leaf: Leaf) -> dict:
    centre = line.kind in ("chapter", "heading", "folio")
    x, width = (leaf.left, leaf.right - leaf.left) if centre else (line.x, line.width)
    return _round(x=x, y=line.y, w=width,
                  size=line.size * (1.12 if line.kind == "chapter" else 1)) | {
        "how": ("centre" if centre else "right" if line.right else "full" if line.full else ""),
        "kind": line.kind,
        "runs": inline(chars, heading=line.kind == "heading", upright=leaf.shape.upright)}


def _wide(words: str, size: float) -> float:
    """About how wide some words are."""
    return .45 * size * sum(not unicodedata.combining(c) for c in words)


def _bare(chars: list[Char]) -> list[Char]:
    """Some characters without the spaces at their ends."""
    solid = [i for i, c in enumerate(chars) if not c.ch.isspace()]
    return chars[solid[0]:solid[-1] + 1]


def _cells(lines: list[tuple[Line, list[Char]]]) -> list[tuple[Line, list[Char]]]:
    """A line that holds several cells of a table, parted. **The last ends where the line does;
    another begins, or else ends, where its column does on the nearest row that shows it**,
    if there is room there. One of no known place goes with the cell after it, or else with
    the one before. A cell with a line to itself ends where that does if dots lead to it: the
    scan's line takes in the dots, which are not in its text."""
    def wide(line: Line, chars: list[Char]) -> float:
        return _wide("".join(c.ch for c in chars), line.size)

    rows: list[tuple[Line, list[Char], list[list[Char]]]] = []
    begins, ends = [], []
    for line, chars in lines:
        parts = [list(run) for _, run in groupby(chars, lambda c: c.cell)]
        parts = [_bare(p) for p in parts if any(not c.ch.isspace() for c in p)]
        if not parts or not all(p[0].cell for p in parts):
            parts = []
        elif len(parts) == 1 and parts[0][0].cell[1] \
                and wide(line, chars) < min(.7 * line.width, line.width - 2 * line.size):
            line = replace(line, right=True, full=False)
        if parts:
            if not line.right:
                begins.append((parts[0][0].cell[1], line.y, line.x))
            ends.append((parts[-1][0].cell[1], line.y, line.x + line.width))
        rows.append((line, chars, parts))

    def near(marks: list, column: int, y: float, low: float, high: float) -> float | None:
        fit = [(abs(at - y), x) for col, at, x in marks if col == column and low < x < high]
        return min(fit)[1] if fit else None

    out = []
    for line, chars, parts in rows:
        if len(parts) < 2:
            out.append((line, chars))
            continue
        close = line.x + line.width
        placed: list[tuple[Line, list[Char]]] = []
        past, waits = line.x - 1, []
        for i, part in enumerate(parts):
            column, last = part[0].cell[1], i == len(parts) - 1
            run = [*waits, *part]
            w = wide(line, run)
            x = line.x if not i else None if waits else near(begins, column, line.y, past, close)
            if x is not None and last and abs(x + w - close) > .2 * w:
                x = None
            if x is not None:
                placed.append((replace(line, x=x, full=False), run))
                past, waits = x + w + .3 * line.size, []
                continue
            end = close if last else near(ends, column, line.y, past + w, close)
            if end is not None and end - w > past:
                placed.append((replace(line, x=end - 2 * w, width=2 * w, right=True, full=False),
                               run))
                past, waits = end + .3 * line.size, []
            elif last:
                placed[-1] = (placed[-1][0], [*placed[-1][1], Char("\u2003"), *run])
            else:
                waits = [*run, Char("\u2003")]
        out += placed
    return out


def _right(folio: str) -> bool:
    """Is it a right-hand page? A roman number is even where it ends as an even one does."""
    if folio.isdigit():
        return int(folio) % 2 == 1
    return not re.search(r"(?:^|[^I])(?:II|IV|VI|X|VIII)$", folio.upper())


def _over(at: str, y: float, size: float, words: str, face: str = "") -> dict:
    return {"at": at, "y": y, "size": size, "words": words, "face": face}


def over(head: Head, shape: Shape = CHUKCHEE) -> list[dict]:
    """What stands over a page: at its left, in its middle and at its right."""
    odd = _right(head.folio)
    if shape.heads:
        middle, number, part = shape.heads[odd], (head.folio, 11), (head.section, 9)
        return [_over(at, shape.head, size, words) for at, (words, size) in zip(
            ("left", "middle", "right"),
            (part, (middle, 9), number) if odd else (number, (middle, 9), part), strict=True)]
    chapter, number = (head.chapter, 8.5, "it"), (head.folio, 12, "")
    section = (head.section or head.chapter).upper().rstrip(".") + "."
    title = (section if odd else head.title, 9, "")
    return [_over(at, shape.head, size, words, face) for at, (words, size, face) in zip(
        ("left", "middle", "right"),
        (chapter, title, number) if odd else (number, title, chapter), strict=True)]


def _shown(ref: str, text: Text, one: Shown, x, y, scale: float) -> dict:
    left, top, width, height = one.box
    w, h = width * scale, height * scale
    x0, y0 = x(left), y(top) + (y(top + height) - y(top) - h) / 2
    if one.turn in (90, 270):
        x0, y0, w, h = x0 + (w - h) / 2, y0 + (h - w) / 2, h, w
    turn = {"turn": -one.turn}
    if one.picture:
        return _round(x=x0, y=y0, w=w, h=h) | turn | {
            "picture": one.picture, "alt": one.alt or " ".join(one.words)}
    # The box is drawn close round the ink, and a caption of one line may need a little more.
    more = 3 if len(one.words) == 1 else 0
    return _round(x=x0 - more, y=y0, w=w + 2 * more, h=h) | turn | {
        "caption": [inline(text.caption(ref, words)) for words in one.words]}


def _marks(marks: list[Mark], leaf: Leaf, odd: bool) -> dict | None:
    if not marks:
        return None
    top = min((ln.y for ln in leaf.lines), default=leaf.shape.head + 20) - 7
    return _round(x=leaf.right + 9 if odd else leaf.left - 9 - 74, y=top) | {
        "said": [[m.title, f"#{m.target}"] for m in marks]}


def _odd(leaf: Leaf, head: Head | None) -> bool:
    folio = head.folio if head else next(
        (ln.text.strip("[]") for ln in leaf.lines if ln.kind == "folio"), "1")
    return not folio.isdigit() or int(folio) % 2 == 1


def _rule(place: Leaf, shown: list[dict]) -> float | None:
    """The rule over the notes, which a picture between them and the text puts lower."""
    if place.rule is None:
        return None
    top = min(ln.y for ln in place.lines if ln.kind == "note")
    ends = [s["y"] + (s["h"] + (s["w"] if s["turn"] in (90, -90) else s["h"])) / 2 for s in shown]
    last = max((y for y in ends if y < top - 4), default=0)
    return max(place.rule, last + .3 * (top - last))


def _clear(heads: list[dict], shown: list[dict], place: Leaf) -> list[dict]:
    """What stands over a page, without what a picture covers: printed up there, it has the
    print's own running head on it."""
    def covered(o: dict) -> bool:
        wide = _wide(o["words"], o["size"])
        x = {"left": place.left, "right": place.right - wide,
             "middle": (place.left + place.right - wide) / 2}[o["at"]]
        return any("picture" in s and s["x"] < x + wide and x < s["x"] + s["w"]
                   and s["y"] < o["y"] for s in shown)
    return [o for o in heads if not covered(o)]


def leaf(place: Leaf, text: Text, head: Head | None, shown: list[Shown],
         marks: list[Mark]) -> dict:
    lines = [(ln, [Char(c) for c in ln.text] if ln.kind in ("folio", "number", "gap")
              else text.line(place.ref, ln.text)) for ln in place.lines]
    pictures = [_shown(place.ref, text, s, place.x, place.y, ACROSS) for s in shown]
    return {"kind": "text", "over": _clear(over(head, place.shape) if head else [], pictures, place),
            "left": place.left, "right": place.right, "rule": _rule(place, pictures),
            "shown": pictures,
            "lines": [_line(ln, chars, place) for ln, chars in _cells(lines)],
            "marks": _marks(marks, place, _odd(place, head))}


def plate(text: Text, ref: str, shown: list[Shown], heads: tuple[str, str, str],
          shape: Shape = CHUKCHEE) -> dict:
    """A plate: its pictures and captions, as large as they are on the scan or as the page
    has room for. `heads` are what stands over it at either side, and under it."""
    (wide, tall), (side, top, foot) = shape.page, _BARE
    left, right, bottom = side, wide - side, tall - foot
    x0, y0 = min(s.box[0] for s in shown), min(s.box[1] for s in shown)
    x1 = max(s.box[0] + s.box[2] for s in shown)
    y1 = max(s.box[1] + s.box[3] for s in shown)
    scale = min(ACROSS, (right - left) / (x1 - x0), (bottom - top) / (y1 - y0))

    def x(px: float) -> float:
        return shape.middle + (px - (x0 + x1) / 2) * scale

    def y(px: float) -> float:
        return (top + bottom) / 2 + (px - (y0 + y1) / 2) * scale

    return {"kind": "plate", "left": left, "right": right,
            "over": [_over(at, base, 9, words) for at, base, words in zip(
                ("left", "right", "middle"), (top - 16, top - 16, bottom + 20), heads, strict=True)],
            "shown": [_shown(ref, text, s, x, y, scale) for s in shown]}
