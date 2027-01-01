"""The joined TEI as each leaf's characters, and a printed line found among them.

`gt/ocr/` says where a line stands and the TEI says what its words lead to; they are one
text by two roads. A line is found letter for letter, leaving out spaces and the hyphens a
line end puts in, and one that is not there is a fault in either, so it is refused.

**Imports no store**: it is given the document.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from functools import cached_property

from lxml import etree

from harness import targets
from harness.ns import TEI_NS, XML_ID, XML_LANG

_T = f"{{{TEI_NS}}}"
#: What a line end, or the space between two words, may differ by.
GAPS = set(" \n\t\r\u00a0-\u2010\u00ad")
_SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


class Unmatched(ValueError):
    """A printed line whose words the TEI does not hold on its leaf."""


@dataclass(frozen=True, slots=True)
class Char:
    ch: str
    href: str = ""
    cls: str = ""
    italic: bool = False
    #: Part of a heading run into its paragraph.
    label: bool = False
    #: The table cell it is in: which one, and its column; one over several columns is in -1.
    cell: tuple[int, int] | None = None
    #: Of the notes on a text, or of who told it: the print has both in its smaller type.
    small: bool = False

    @property
    def look(self) -> tuple[str, str, bool]:
        return self.href, self.cls, self.italic


class _Run:
    """Characters in order, and their plain text beside them, so that a search is a find."""

    def __init__(self, chars=()):
        self.chars: list[Char] = list(chars)
        self.plain = "".join(c.ch for c in self.chars)

    @cached_property
    def folded(self) -> str:
        return _fold(self.plain)

    def __add__(self, other: _Run) -> _Run:
        return _Run(self.chars + other.chars)


def _fold(s: str) -> str:
    """Lower case, one character for one."""
    return "".join(low if len(low := c.lower()) == 1 else c for c in s)


def _said(el) -> str:
    return " ".join("".join(el.itertext()).split())


def _letters(s: str) -> str:
    return "".join(c for c in _fold(s) if c.isalnum() or unicodedata.combining(c))


class Text:
    """The book's front and body, leaf by leaf.

    **A leaf's paragraphs and its footnotes are two runs.** What the TEI joins across a page
    turn, a broken word or a note run over, is looked for in the run it belongs to."""

    def __init__(self, doc):
        self._latin = _latin_names(doc)
        self._body: dict[str, list[Char]] = {}
        self._notes: dict[str, list[Char]] = {}
        self._captions: dict[str, list[Char]] = {}
        #: Headings the TEI supplies: said, but not in the words the page prints them in.
        self._heads: dict[str, list[str]] = {}
        #: What the print has in the margin by a line, and the lines left out: how many, of
        #: what, and why.
        self.numbers: dict[str, list[str]] = {}
        self.gaps: dict[str, list[tuple[str, str, str]]] = {}
        #: Each heading's words, and those over a text's notes, in the order they stand in.
        self.titles: dict[str, list[str]] = {}
        self._leaf, self._cells = "", 0
        text = doc.find(_T + "text")
        for home in (text.find(_T + "front"), text.find(_T + "body")):
            if home is not None:
                self._walk(home, Char(""), None)
        self.leaves = list(self._body)
        body = {k: _Run(v) for k, v in self._body.items()}
        notes = {k: _Run(v) for k, v in self._notes.items()}
        self._runs = {k: body[k] + notes.get(k, _Run()) for k in self.leaves}
        self._before: dict[str, list[_Run]] = {}
        for part in (body, notes):
            last = _Run()
            for k in self.leaves:
                here = part.get(k, _Run())
                self._before.setdefault(k, []).append(last + here)
                last = here if here.chars else last
        self._at: dict[str, int] = {}

    # ---------------------------------------------------------------- out of the TEI

    def _put(self, s: str | None, look: Char, note: str | None) -> None:
        """`note` is the leaf a footnote is on, and "" inside a caption."""
        if not s or not (leaf := note or self._leaf):
            return
        into = (self._captions if note == "" else self._notes if note else self._body
                ).setdefault(leaf, [])
        made = {c: replace(look, ch=c) for c in set(s) - GAPS}
        into += [made[c] for c in s if c in made]

    def _walk(self, el, look: Char, note: str | None) -> None:
        name = etree.QName(el).localname
        if name == "pb":
            self._leaf = (el.get(XML_ID) or "").removeprefix("leaf-")
            self._body.setdefault(self._leaf, [])
            return
        if name == "graphic":           # its `<desc>` is said of it, and printed nowhere
            return
        if name in ("corr", "listTranspose"):
            # The leaf may turn inside a corrected word (`west|ward`, 1-075).
            for pb in el.iter(_T + "pb"):
                self._walk(pb, look, note)
            return
        if name == "lb" and el.get("n"):
            self.numbers.setdefault(self._leaf, []).append(el.get("n"))
        if name == "gap":
            self.gaps.setdefault(self._leaf, []).append((
                el.get("quantity") or "", el.get("unit") or "line", el.get("reason") or "omitted"))
        if name == "figDesc":
            note = ""
        if name == "head" and el.get("type") == "supplied":
            self._heads.setdefault(self._leaf, []).append(_said(el))
            return
        if name == "head" or el.get("type") == "notes":
            self.titles.setdefault(self._leaf, []).append(_said(el))
        if name == "note":
            if el.get("type") in ("notice", "supplement", "editorial"):
                return
            if el.get("place") == "bottom":
                note = (el.get("corresp") or "").removeprefix("#leaf-")
                self._put((el.get("n") or "").translate(_SUPERSCRIPT), Char(""), note)
        if name in ("p", "note") and not look.small and _aside(el):
            look = replace(look, small=True)
        look = self._look(el, name, look)
        self._put(el.text, look, note)
        for k in el:
            if isinstance(k.tag, str):
                self._walk(k, look, note)
            self._put(k.tail, look, note)

    def _look(self, el, name: str, look: Char) -> Char:
        """**The outermost link wins**, as in the EPUB, but for a reference inside a name."""
        if name == "cell":
            self._cells += 1
            before = sum(int(c.get("cols", 1)) for c in el.itersiblings("{*}cell", preceding=True))
            over = int(el.get("cols", 1)) > 1
            look = replace(look, cell=(self._cells, -1 if over else before))
        if look.cls == "-":
            return look
        if name in ("head", "label"):
            return Char("", cls="-", cell=look.cell, small=look.small,
                        label=name == "label" and el.getparent().tag == _T + "p"
                        and el.get("type") != "notes")
        if name == "ref" and (target := el.get("target") or "").startswith("#"):
            return replace(look, href=target,
                           cls="noteref" if el.get("type") == "note" else "xref")
        ref = el.get("ref") or ""
        if ":" in ref:
            if ref in self._latin and (said := _said(el)) and (
                    said in self._latin[ref] or
                    re.sub("[^a-z]+", "-", said.lower()) == ref.partition(":")[2]):
                look = replace(look, italic=True)
            if not look.href:
                look = replace(look, href=f"#{targets.entity_id(ref)}",
                               cls=ref.partition(":")[0])
        elif name in ("foreign", "phr") and el.get("corresp") and not look.href:
            look = replace(look, href=el.get("corresp"), cls="word")
        return look

    # ------------------------------------------------------------------- a line of it

    def line(self, leaf: str, words: str) -> list[Char]:
        """`words` as the page prints them, each character with what it leads to.

        **Asked in printed order**: a line said twice on its leaf is the next one."""
        bare = "".join(c for c in words if c not in GAPS)
        found = self._find(leaf, bare)
        if found is None and (opens := re.match(r"(\d+)\)", bare)):
            # A note opens `1)` where the TEI has its number raised, as its mark is.
            raised = opens[1].translate(_SUPERSCRIPT)
            if rest := self._find(leaf, raised + bare[opens.end():]):
                found = [Char(c) for c in opens[0]] + rest[len(raised):]
        if found is None:
            raise Unmatched(f"{leaf}: the line {words!r} is not in the book's TEI")
        return _set(words, found)

    def caption(self, leaf: str, words: str) -> list[Char]:
        """The same of a line of a caption."""
        bare = "".join(c for c in words if c not in GAPS)
        chars = self._captions.get(leaf, [])
        plain, key = "".join(c.ch for c in chars), f"{leaf} captions"
        if (at := plain.find(bare, self._at.get(key, 0))) < 0 and (at := plain.find(bare)) < 0:
            raise Unmatched(f"{leaf}: the caption's line {words!r} is not in the book's TEI")
        self._at[key] = at + len(bare)
        return _set(words, chars[at:at + len(bare)])

    def has(self, leaf: str, words: str) -> bool:
        """Do these words stand on the leaf, just so?"""
        bare = "".join(c for c in words if c not in GAPS)
        return any(bare in run.plain for run in [self._runs.get(leaf, _Run()),
                                                 *self._before.get(leaf, [])])

    def small(self, leaf: str, words: str) -> bool:
        """Has the print these words in its smaller type, by what the TEI says they are?"""
        bare = "".join(c for c in words if c not in GAPS)
        for run in (self._runs.get(leaf, _Run()), *self._before.get(leaf, [])):
            if bare and (at := run.plain.find(bare)) >= 0:
                return run.chars[at].small
        return False

    def _find(self, leaf: str, bare: str) -> list[Char] | None:
        run = self._runs.get(leaf, _Run())
        for at in (run.plain.find(bare, self._at.get(leaf, 0)), run.plain.find(bare)):
            if at >= 0:
                self._at[leaf] = at + len(bare)
                return _plain(run.chars[at:at + len(bare)])
        for joined in self._before.get(leaf, []):
            if (at := joined.plain.rfind(bare)) >= 0:
                return _plain(joined.chars[at:at + len(bare)])
        if bare.upper() != bare or len(_letters(bare)) < 3:
            return None
        if (at := run.folded.find(_fold(bare))) >= 0:
            return _plain(run.chars[at:at + len(bare)])
        if any(_letters(bare) in _letters(h) for h in self._heads.get(leaf, [])):
            return [Char(c) for c in bare]
        return None


def _aside(el) -> bool:
    """Is this a note on the text, its heading or what follows that, or who told the text?"""
    if el.get("type") == "commentary" or el.get("rend") == "attribution":
        return True
    return etree.QName(el).localname == "p" and any(
        k.find(f"{_T}label[@type='notes']") is not None
        for k in (el, *el.itersiblings(_T + "p", preceding=True)))


def _set(words: str, found: list[Char]) -> list[Char]:
    looks = iter(found)
    out = [None if c in GAPS else replace(next(looks), ch=c) for c in words]
    return [c or _gap(words[i], out, i) for i, c in enumerate(out)]


def _plain(chars: list[Char]) -> list[Char]:
    return [replace(c, cls="") if c.cls == "-" else c for c in chars]


def _gap(ch: str, out: list[Char | None], i: int) -> Char:
    """A space inside one link is the link's; a hyphen at the line's end is its word's;
    and one inside a table's cell is the cell's."""
    before = next((c for c in reversed(out[:i]) if c), None)
    after = next((c for c in out[i + 1:] if c), None)
    if before and (before.look == after.look if after else not ch.isspace()):
        return replace(before, ch=ch)
    same = before and after and before.cell == after.cell
    return Char(ch, cell=before.cell if same else None)


def _latin_names(doc) -> dict[str, set[str]]:
    """`{taxon: its spellings marked Latin}`."""
    out: dict[str, set[str]] = {}
    for item in doc.iterfind(f".//{_T}standOff//{_T}item"):
        ident = item.get(XML_ID) or ""
        if ident.startswith("taxon."):
            out[ident.replace(".", ":", 1)] = {
                _said(n) for n in item.findall(_T + "name")
                if n.get("type") == "form" and n.get(XML_LANG) == "la"}
    return out
