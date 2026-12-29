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

from .place import ACROSS, HEAD, MIDDLE, Leaf, Line
from .stream import Char, Text

_SMALL = {"OF", "AND", "THE", "IN", "TO", "WITH", "FOR", "ON", "FROM"}
_LETTERS = re.compile(r"Figs?\. \d+[¹²³]?((?:, ?[a-z](?:-[a-z])?(?![a-z]))+)")
_SENTENCE = re.compile(r"(?<!\b[A-Z])(?<!\bMr)(?<!\bDr)(?<!\bSt)[.?!][”’)]?[¹²³⁴-⁹]? (?=[“(]?[A-Z])")
#: What a plate may fill, in points: left, top, right, bottom.
_PLATE = (76, 66, 536, 786)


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


def inline(chars: Sequence[Char], heading: bool = False) -> Runs:
    """Characters as runs: links, italics, small capitals."""
    words = "".join(c.ch for c in chars)
    chars, small = list(chars), [False] * len(words)
    run_in = next((i for i, c in enumerate(chars) if not c.label), len(chars))
    head = words if heading else words[:run_in].rstrip()
    if head and head == head.upper():
        small[:len(head)] = _small(head)
    elif head:
        chars[:len(head)] = [replace(c, italic=True) for c in chars[:len(head)]]
    for m in _LETTERS.finditer(words):
        for i in range(*m.span(1)):
            if words[i].isalpha():
                chars[i] = replace(chars[i], italic=True)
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
        "how": "centre" if centre else "full" if line.full else "", "kind": line.kind,
        "runs": inline(chars, heading=line.kind == "heading")}


def _wide(words: str, size: float) -> float:
    """About how wide some words are."""
    return .45 * size * sum(not unicodedata.combining(c) for c in words)


def _cells(lines: list[tuple[Line, list[Char]]]) -> list[tuple[Line, list[Char]]]:
    """A line that holds two cells of a table, parted. **The second stands where its column
    does on the nearest row that shows it, if that is inside the line and past the cell
    before**; where none is, it follows that cell."""
    edges = [(chars[0].cell[1], line) for line, chars in lines if chars and chars[0].cell]
    out = []
    for line, chars in lines:
        parts = [list(run) for _, run in groupby(chars, lambda c: c.cell)]
        parts = [p for p in parts if any(not c.ch.isspace() for c in p)]
        if len(parts) < 2 or not all(p[0].cell for p in parts):
            out.append((line, chars))
            continue
        past = line.x + 1
        for i, part in enumerate(parts):
            near = [e for col, e in edges
                    if col == part[0].cell[1] and past < e.x < line.x + line.width]
            if i and not near:
                out[-1] = (out[-1][0], [*out[-1][1], Char("\u2003"), *part])
                past += _wide("".join(c.ch for c in part), line.size) + line.size
                continue
            x = min(near, key=lambda e: abs(e.y - line.y)).x if i else line.x
            past = x + _wide("".join(c.ch for c in part), line.size)
            while part and part[-1].ch.isspace():
                part.pop()
            while part and part[0].ch.isspace():
                part.pop(0)
            out.append((replace(line, x=x, full=False), part))
    return out


def _right(folio: str) -> bool:
    """Is it a right-hand page? A roman number is even where it ends as an even one does."""
    if folio.isdigit():
        return int(folio) % 2 == 1
    return not re.search(r"(?:^|[^I])(?:II|IV|VI|X|VIII)$", folio.upper())


def _over(at: str, y: float, size: float, words: str, face: str = "") -> dict:
    return {"at": at, "y": y, "size": size, "words": words, "face": face}


def over(head: Head) -> list[dict]:
    """What stands over a page: at its left, in its middle and at its right."""
    odd = _right(head.folio)
    chapter, number = (head.chapter, 8.5, "it"), (head.folio, 12, "")
    section = (head.section or head.chapter).upper().rstrip(".") + "."
    title = (section if odd else head.title, 9, "")
    return [_over(at, HEAD, size, words, face) for at, (words, size, face) in zip(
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
            "picture": one.picture, "alt": " ".join(one.words)}
    # The box is drawn close round the ink, and a caption of one line may need a little more.
    more = 3 if len(one.words) == 1 else 0
    return _round(x=x0 - more, y=y0, w=w + 2 * more, h=h) | turn | {
        "caption": [inline(text.caption(ref, words)) for words in one.words]}


def _marks(marks: list[Mark], leaf: Leaf, odd: bool) -> dict | None:
    if not marks:
        return None
    top = min((ln.y for ln in leaf.lines), default=HEAD + 20) - 7
    return _round(x=leaf.right + 9 if odd else leaf.left - 9 - 74, y=top) | {
        "said": [[m.title, f"#{m.target}"] for m in marks]}


def _odd(leaf: Leaf, head: Head | None) -> bool:
    folio = head.folio if head else next(
        (ln.text.strip("[]") for ln in leaf.lines if ln.kind == "folio"), "1")
    return not folio.isdigit() or int(folio) % 2 == 1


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
    lines = [(ln, [Char(c) for c in ln.text] if ln.kind == "folio"
              else text.line(place.ref, ln.text)) for ln in place.lines]
    pictures = [_shown(place.ref, text, s, place.x, place.y, ACROSS) for s in shown]
    return {"kind": "text", "over": _clear(over(head) if head else [], pictures, place),
            "left": place.left, "right": place.right, "rule": place.rule,
            "shown": pictures,
            "lines": [_line(ln, chars, place) for ln, chars in _cells(lines)],
            "marks": _marks(marks, place, _odd(place, head))}


def plate(text: Text, ref: str, shown: list[Shown], heads: tuple[str, str, str]) -> dict:
    """A plate: its pictures and captions, as large as they are on the scan or as the page
    has room for. `heads` are what stands over it at either side, and under it."""
    left, top, right, bottom = _PLATE
    x0, y0 = min(s.box[0] for s in shown), min(s.box[1] for s in shown)
    x1 = max(s.box[0] + s.box[2] for s in shown)
    y1 = max(s.box[1] + s.box[3] for s in shown)
    scale = min(ACROSS, (right - left) / (x1 - x0), (bottom - top) / (y1 - y0))

    def x(px: float) -> float:
        return MIDDLE + (px - (x0 + x1) / 2) * scale

    def y(px: float) -> float:
        return (top + bottom) / 2 + (px - (y0 + y1) / 2) * scale

    return {"kind": "plate", "left": left, "right": right,
            "over": [_over(at, base, 9, words) for at, base, words in zip(
                ("left", "right", "middle"), (50, 50, 806), heads, strict=True)],
            "shown": [_shown(ref, text, s, x, y, scale) for s in shown]}
