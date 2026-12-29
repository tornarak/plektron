"""A leaf of the book as HTML: every line where Brill's stood.

Small capitals and italics are set by rule, since the text records neither: a heading run
into its paragraph by how it is keyed (`keying_spec.md` §2.13), the letters of a figure, and
a species by its Latin name (`stream.py`).

**Imports no store**: it is given the lines, the words and the pictures' addresses.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from html import escape
from itertools import groupby

from .place import ACROSS, HEAD, MIDDLE, Leaf, Line
from .stream import Char, Text

#: How far a line's box reaches above its baseline: `pdf.css`'s `ascent-override`.
ASCENT = .8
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
    page: int | None


@dataclass(frozen=True)
class Shown:
    """A picture, by its address, or a caption, by its words. **A caption with both is
    shown as its picture**: nobody has read it whole. `box` is the scan's: left, top, width
    and height. `turn` is how far clockwise it is to be turned to stand upright, as the
    picture's file already does; it is shown as the page prints it."""
    box: tuple[float, float, float, float]
    picture: str = ""
    words: str = ""
    turn: int = 0


def _pt(n: float) -> str:
    return f"{round(n, 3):g}pt"


def _style(**at: float) -> str:
    return ";".join(f"{k.replace('_', '-')}:{_pt(v)}" for k, v in at.items())


def _ids(ids: Iterable[str]) -> str:
    return "".join(f'<span class="id" id="{escape(i)}"></span>' for i in ids)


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


def inline(chars: Sequence[Char], heading: bool = False) -> str:
    """Characters as HTML: links, italics, small capitals."""
    words = "".join(c.ch for c in chars)
    chars, small = list(chars), [False] * len(words)
    run_in = next((i for i, c in enumerate(chars) if not c.label), len(chars))
    said = words if heading else words[:run_in].rstrip()
    if said and said == said.upper():
        small[:len(said)] = _small(said)
    elif said:
        chars[:len(said)] = [replace(c, italic=True) for c in chars[:len(said)]]
    for m in _LETTERS.finditer(words):
        for i in range(*m.span(1)):
            if words[i].isalpha():
                chars[i] = replace(chars[i], italic=True)
    wide = {m.end() - 1 for m in _SENTENCE.finditer(words)}

    out = []
    for (href, cls), link in groupby(enumerate(chars), lambda p: (p[1].href, p[1].cls)):
        body = ""
        for (it, sc), run in groupby(link, lambda p: (p[1].italic, small[p[0]])):
            said = "".join(('<b class="s"></b>' if i in wide else "")
                           + escape(c.ch.lower() if sc else c.ch, quote=False) for i, c in run)
            face = " ".join(n for n, on in (("it", it), ("sc", sc)) if on)
            body += f'<span class="{face}">{said}</span>' if face else said
        if href:
            kind = cls if cls in ("word", "xref", "noteref") else f"ent {cls}"
            body = f'<a class="{kind}" href="{escape(href)}">{body}</a>'
        out.append(body)
    return "".join(out)


def _line(line: Line, chars: Sequence[Char], leaf: Leaf) -> str:
    centre = line.kind in ("chapter", "heading", "folio")
    size = line.size * (1.12 if line.kind == "chapter" else 1)
    x, width = (leaf.left, leaf.right - leaf.left) if centre else (line.x, line.width)
    how = " centre" if centre else " full" if line.full else ""
    return (f'<div class="l {line.kind}{how}" data-w="{round(width, 2)}" style="'
            f'{_style(left=x, top=line.y - ASCENT * size, font_size=size)}">'
            f"{inline(chars, heading=line.kind == 'heading')}</div>")


def _cells(lines: list[tuple[Line, list[Char]]]) -> list[tuple[Line, list[Char]]]:
    """A line that holds two cells of a table, parted. **The second stands where its column
    does on the nearest row that shows it**; where none does, the line is left whole."""
    edges = [(chars[0].cell[1], line) for line, chars in lines if chars and chars[0].cell]
    out = []
    for line, chars in lines:
        parts = [list(run) for _, run in groupby(chars, lambda c: c.cell)]
        parts = [p for p in parts if any(not c.ch.isspace() for c in p)]
        if len(parts) < 2 or not all(p[0].cell for p in parts):
            out.append((line, chars))
            continue
        for i, part in enumerate(parts):
            near = [e for col, e in edges if col == part[0].cell[1] and e is not line]
            if i and not near:
                out[-1] = (out[-1][0], [*out[-1][1], Char("\u2003"), *part])
                continue
            x = min(near, key=lambda e: abs(e.y - line.y)).x if i else line.x
            while part and part[-1].ch.isspace():
                part.pop()
            while part and part[0].ch.isspace():
                part.pop(0)
            out.append((replace(line, x=x, full=False), part))
    return out


def _head(head: Head, leaf: Leaf) -> str:
    chapter = ("chapter-name", escape(head.chapter), 8.5)
    number = ("number", escape(head.folio), 12)
    odd = not head.folio.isdigit() or int(head.folio) % 2
    section = (head.section or head.chapter).upper().rstrip(".") + "."
    title = ("title", escape(section if odd else head.title), 9)
    out = []
    for at, (_, words, size) in zip(("left", "middle", "right"),
                                    (chapter, title, number) if odd else
                                    (number, title, chapter)):
        it = " it" if size == 8.5 else ""
        out.append(f'<div class="l head-{at}{it}" data-w="{round(leaf.right - leaf.left, 2)}" '
                   f'style="{_style(left=leaf.left, top=HEAD - ASCENT * size, font_size=size)}">'
                   f"{words}</div>")
    return "".join(out)


def _shown(ref: str, text: Text, one: Shown, x, y, scale: float) -> str:
    left, top, width, height = one.box
    w, h = width * scale, height * scale
    x0, y0 = x(left), y(top) + (y(top + height) - y(top) - h) / 2
    turned = f";transform:rotate({-one.turn}deg)" if one.turn else ""
    if one.turn in (90, 270):
        x0, y0, w, h = x0 + (w - h) / 2, y0 + (h - w) / 2, h, w
    if one.picture:
        return (f'<img src="{escape(one.picture)}" alt="{escape(one.words)}" '
                f'style="{_style(left=x0, top=y0, width=w, height=h)}{turned}">')
    # A little wider than the box, which is drawn close round the ink.
    return (f'<div class="cap" style="{_style(left=x0 - 3, top=y0, width=w + 6, height=h)}'
            f'{turned}"><div>{inline(text.caption(ref, one.words))}</div></div>')


def _marks(marks: list[Mark], leaf: Leaf, odd: bool) -> str:
    if not marks:
        return ""
    top = min((ln.y for ln in leaf.lines), default=HEAD + 20) - 7
    left = leaf.right + 9 if odd else leaf.left - 9 - 74
    said = "".join(f'<a href="#{escape(m.target)}">◆ {escape(m.title)}'
                   f'{f", p. {m.page}" if m.page else ""}</a>' for m in marks)
    return f'<div class="mark" style="{_style(left=left, top=top)}">{said}</div>'


def _odd(leaf: Leaf, head: Head | None) -> bool:
    folio = head.folio if head else next(
        (ln.text.strip("[]") for ln in leaf.lines if ln.kind == "folio"), "1")
    return not folio.isdigit() or int(folio) % 2 == 1


def _page(ref: str, body: str, kind: str = "") -> str:
    return f'<div class="leaf{kind}" id="leaf-{ref}">{body}</div>\n'


def leaf(place: Leaf, text: Text, head: Head | None, shown: list[Shown],
         marks: list[Mark], ids: list[str]) -> str:
    said = [(ln, [Char(c) for c in ln.text] if ln.kind == "folio"
             else text.line(place.ref, ln.text)) for ln in place.lines]
    rule = "" if place.rule is None else (
        f'<div class="rule" style="'
        f'{_style(left=place.left, top=place.rule, width=place.right - place.left)}"></div>')
    return _page(place.ref, "".join((
        _ids(ids), _head(head, place) if head else "",
        *(_shown(place.ref, text, s, place.x, place.y, ACROSS) for s in shown),
        *(_line(ln, chars, place) for ln, chars in _cells(said)), rule,
        _marks(marks, place, _odd(place, head)))))


def plate(ref: str, text: Text, shown: list[Shown], heads: tuple[str, str, str],
          ids: list[str]) -> str:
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

    over = "".join(
        f'<div class="l head-{at}" data-w="{right - left}" '
        f'style="{_style(left=left, top=base - ASCENT * 9, font_size=9)}">{escape(words)}</div>'
        for at, base, words in zip(("left", "right", "middle"), (50, 50, 806), heads))
    return _page(ref, _ids(ids) + over + "".join(
        _shown(ref, text, s, x, y, scale) for s in shown), " plate")


def scan(ref: str, picture: str, ids: Iterable[str] = ()) -> str:
    """A leaf that is only its scan."""
    return _page(ref, f'{_ids(ids)}<img src="{escape(picture)}" alt="">', " scan")


def blank(ref: str, ids: Iterable[str] = ()) -> str:
    return _page(ref, _ids(ids), " blank")


#: Run in the page: spaces each full line out to its width, puts the centred ones in the
#: middle, and leaves what it drew together as the document's title, which a PDF keeps.
#: **Every width is read before anything is set**, or a book of 30,000 lines is laid out as
#: many times.
FIT = """
(async () => {
  await Promise.all([document.fonts.load('10pt Brill'), document.fonts.load('italic 10pt Brill')]);
  const PT = 96 / 72, tight = [];
  const lines = [...document.querySelectorAll('.leaf .l')].map(e => ({
    e, w: +e.dataset.w, nat: e.getBoundingClientRect().width / PT,
    size: parseFloat(e.style.fontSize), n: e.textContent.length,
    gaps: (e.textContent.match(/ /g) || []).length }));
  const caps = [...document.querySelectorAll('.cap')].map(e => ({
    e, room: e.offsetHeight, tall: e.firstChild.offsetHeight }));
  const has = (l, c) => l.e.classList.contains(c);
  const move = (l, by) => l.e.style.left = parseFloat(l.e.style.left) + by + 'pt';
  for (const [i, l] of lines.entries()) {
    if (has(l, 'centre')) move(l, (l.w - l.nat) / 2);
    else if (has(l, 'head-right')) move(l, l.w - l.nat);
    else if (has(l, 'head-middle')) {
      const a = lines[i - 1], b = lines[i + 1];
      const beside = a && has(a, 'head-left') && b && has(b, 'head-right');
      const from = beside ? a.nat + 10 : 0, to = l.w - (beside ? b.nat + 10 : 0);
      const k = Math.min(1, (to - from) / l.nat), w = l.nat * k;
      l.e.style.fontSize = l.size * k + 'pt';
      l.e.style.top = parseFloat(l.e.style.top) + .8 * l.size * (1 - k) + 'pt';
      move(l, Math.min(Math.max((l.w - w) / 2, from), to - w));
    } else if (has(l, 'full') && l.gaps) {
      const free = l.w - l.nat + .06 * l.size * l.gaps;
      let ws = free / l.gaps / l.size, ls = 0;
      if (ws < -.07) { ls = (free + .07 * l.size * l.gaps) / l.n / l.size; ws = -.07; }
      else if (ws > .45) {
        ls = Math.min(.03, (free - .45 * l.size * l.gaps) / l.n / l.size);
        ws = (free - ls * l.size * l.n) / l.gaps / l.size;
      }
      l.e.style.wordSpacing = ws + 'em';
      l.e.style.letterSpacing = ls + 'em';
      if (ls < -.02) tight.push([l.e.closest('.leaf').id.slice(5), +ls.toFixed(3),
                                 l.e.textContent.slice(0, 60)]);
    }
  }
  for (const c of caps) if (c.tall > c.room * 1.15)
    c.e.style.fontSize = 7.4 * Math.max(.8, Math.sqrt(c.room * 1.15 / c.tall)) + 'pt';
  document.title = JSON.stringify(tight);
})();
"""
