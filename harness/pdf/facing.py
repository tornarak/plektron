"""A translated book's English, a page for each of the print's, to stand opposite it.

The joined TEI has the English with every leaf's mark in it, where the page turn cut the
paragraph (`harness/tei_english.py`), so a page's English is what stands between two marks.
What each thing on it is set as is the EPUB's to say (`harness/epub/xhtml.py`).
"""
from __future__ import annotations

import copy
import re
from collections.abc import Callable

from lxml import etree

from ..epub import xhtml
from ..epub.back import _make
from ..epub.xhtml import Part, name_of
from ..ns import TEI_NS, XML_ID, XML_LANG
from . import own
from .lists import KINDS

_T = f"{{{TEI_NS}}}"
#: An id on the English page; the print's page opposite has it plain.
EN = "en."


class _Cut:
    """The text's blocks, parted at each leaf's mark."""

    def __init__(self):
        self.leaves: dict[str, etree._Element] = {}
        self.notes: dict[str, list] = {}
        #: What is open here: `(its element in the TEI, its copy on this leaf)`.
        self._open: list[tuple] = []

    def _add(self, words: str | None) -> None:
        if not words or not self._open:
            return
        at = self._open[-1][1]
        if len(at):
            at[-1].tail = (at[-1].tail or "") + words
        else:
            at.text = (at.text or "") + words

    def _begin(self, el, again: bool = False):
        """A copy of `el` on this leaf, without what is in it."""
        if name_of(el) == "note" and el.get("type") == "commentary":
            new = _make("p", rend="commentary")
        else:
            new = etree.Element(el.tag, dict(el.attrib), nsmap=el.nsmap)
        if again:
            new.attrib.pop(XML_ID, None)
            new.set("rend", f"{new.get('rend') or ''} continued".strip())
        elif el.get(XML_ID):
            new.set(XML_ID, el.get(XML_ID))
        (self._open[-1][1] if self._open else self._leaf).append(new)
        self._open.append((el, new))
        return new

    def _turn(self, ref: str) -> None:
        self._leaf = self.leaves[ref] = _make("div", type="english")
        was, self._open = self._open, []
        for el, before in was:
            said = "".join(before.itertext()).strip()
            if name_of(el) == "note" and len(before) == 1 and name_of(before[0]) == "label" and (
                    said == "".join(before[0].itertext()).strip()):
                # Its number alone goes with the words it is the number of.
                before.getparent().remove(before)
                self._begin(el).append(before[0])
                self._add(" ")
                continue
            self._begin(el, again=bool(said))

    def walk(self, el) -> None:
        name = name_of(el)
        if name == "pb":
            self._turn((el.get(XML_ID) or "").removeprefix("leaf-"))
        elif name == "div" and el.get("type") in KINDS:
            for pb in el.iter(_T + "pb"):
                self.walk(pb)
        elif name in ("div", "ab"):
            for k in el:
                if name_of(k):
                    self.walk(k)
        elif name == "note" and el.get("place") == "bottom":
            for ref, note in _over(el):
                self.notes.setdefault(ref, []).append(note)
        elif name == "gap" or name == "head" and el.get("type") == "supplied":
            # The print's page says the one, and the leaf before it the other.
            return
        elif name:
            self._begin(el)
            self._add(el.text)
            for k in el:
                if name_of(k):
                    self.walk(k)
                self._add(k.tail)
            self._open.pop()


def _over(el) -> list[tuple[str, etree._Element]]:
    """A footnote, and what of it runs over to each leaf after its own."""
    note = copy.deepcopy(el)
    note.tail = None
    out = [(el.get("corresp").removeprefix("#leaf-"), note)]
    for k in list(note):
        if name_of(k) == "anchor" and k.get("type") == "turn":
            out.append((k.get("corresp").removeprefix("#leaf-"),
                        _make("note", (k.tail or "").lstrip(), place="bottom")))
            note.remove(k)
        elif len(out) > 1:
            out[-1][1].append(k)
    return out


def _put_right(div) -> None:
    """Each misprint is its correction: the list of them has what the print's page says."""
    for el in list(div.iter(_T + "choice")):
        right, over = el.find(_T + "corr"), el.getparent()
        right.tail, right.tag = el.tail, _T + "seg"
        right.attrib.clear()
        over.replace(el, right)


def _empty(el) -> bool:
    """Has it no word in it, nor a picture?"""
    return not re.search(r"\w", "".join(el.itertext())) and el.find(f".//{_T}graphic") is None


#: What closes a sentence, and what may stand after it.
_CLOSED = re.compile(r"[.!?…:;][\"'”’)\]]*$")


def _carried(leaves: list) -> None:
    """Marks each leaf's first paragraph that goes on from the leaf before. **The join parts
    one where lines not transcribed stand between its halves, and does not say so**: a note's
    second half has no number, and a paragraph's follows a sentence not closed."""
    last = ""
    for div in leaves:
        first = next(iter(div), None)
        if first is None:
            continue
        words = " ".join("".join(first.itertext()).split())
        kind = (first.get("rend") or "").split()
        if name_of(first) == "p" and "continued" not in kind and (
                first.get(XML_ID) is None if "commentary" in kind
                else words[:1].islower() or last and not _CLOSED.search(last)):
            first.set("rend", " ".join([*kind, "continued"]))
        last = " ".join("".join(div[-1].itertext()).split()) if name_of(div[-1]) == "p" else ""


def _footnote(note):
    """A footnote as a paragraph with its number; or, where a patch divides it into paragraphs
    and tables, as a block of them, the number at the head of the first."""
    if any(name_of(k) == "p" for k in note) and not (note.text or "").strip():
        block, first = _make("ab", type="foot"), next(k for k in note if name_of(k))
        if note.get(XML_ID):
            block.set(XML_ID, note.get(XML_ID))
        block.extend(list(note))
        if name_of(first) != "p":
            first = _make("p")
            block.insert(0, first)
        first.set("rend", "foot")
        if note.get("n"):
            first.insert(0, _make("label", f"{note.get('n')}."))
            first[0].tail, first.text = " " + (first.text or "").lstrip(), None
        return block
    p = _make("p", rend="foot")
    if note.get(XML_ID):
        p.set(XML_ID, note.get(XML_ID))
    if note.get("n"):
        p.append(_make("label", f"{note.get('n')}."))
        p[0].tail = " " + (note.text or "").lstrip()
    else:
        p.text = note.text
    p.extend(list(note))
    return p


def pages(doc, known: set[str],
          beside: Callable[[str, str], str] = lambda form, lang: "") -> dict[str, dict]:
    """`{leaf: its English, as `book.typ` sets one}`. `known` is every id a link may lead to
    that is not on these pages, and `beside` gives what is set after a native word the first
    time a page has it. `doc` is the book in English, and is left as it was."""
    cut = _Cut()
    body = doc.find(f"{_T}text/{_T}body")
    for home in (doc.find(f"{_T}text/{_T}front"), body):
        for el in home if home is not None else ():
            if name_of(el):
                cut.walk(el)
    parts = {}
    for div in cut.leaves.values():
        for k in list(div):
            if _empty(k):
                div.remove(k)
    _carried(list(cut.leaves.values()))
    for ref, div in cut.leaves.items():
        div.extend(map(_footnote, cut.notes.get(ref, [])))
        _put_right(div)
        parts[ref] = Part("book", "", div, "english")
    here = {el.get(XML_ID) for p in parts.values() for el in p.el.iter(etree.Element)
            if el.get(XML_ID)}
    places = xhtml.Places(list(parts.values()), doc)
    places._file |= dict.fromkeys(known, "book")
    out = {}
    for ref, part in parts.items():
        forms = {xhtml.plain(f): f.get(XML_LANG) or "" for f in part.el.iter(_T + "foreign")}
        body = xhtml.render(part, places).find(f"{{{xhtml.XHTML}}}body")
        out[ref] = _placed(own.node(body[0], _no_picture, (0, 0)), here)
        _spelled(out[ref], {form: more for form, lang in forms.items()
                            if (more := beside(form, lang).strip())})
    return out


def _is_title(n) -> bool:
    return isinstance(n, dict) and (n["t"] in ("h1", "h2", "h3", "h4") or "notes" in n["c"])


def level(n: dict, opposite: list[tuple[str, float | None]]) -> None:
    """Tells each heading of an English page how far down its own stands `opposite`. **Where
    one has fewer**, a Chukchi title left out or a line more, those that read alike are paired
    from the top and the rest from the foot."""
    ours = [k for k in n["k"] if _is_title(k)]
    alike = 0
    for k, (words, _) in zip(ours, opposite, strict=False):
        if own._said(k).split() != words.split():
            break
        alike += 1
    # Of the rest as many as both have: the last with the last.
    rest = min(len(ours), len(opposite)) - alike
    for k, (_, y) in [*zip(ours[:alike], opposite, strict=False),
                      *zip(ours[len(ours) - rest:], opposite[len(opposite) - rest:], strict=True)]:
        if y is not None:
            k["y"] = y


def _spelled(n: dict, more: dict[str, str], phrase: bool = False) -> None:
    """With each word's other spelling after it, where it first stands: in a `phrase`, which
    is one link, after the word of it."""
    kids = []
    for k in n["k"]:
        kids.append(k)
        if isinstance(k, dict):
            word = "word" in k["c"]
            if (word or phrase) and (said := more.pop(own._said(k), "")):
                kids += [" ", {"t": "span", "c": ["cp"], "k": [said]}]
            elif not word or " " in own._said(k):
                _spelled(k, more, word)
    n["k"] = kids


def _no_picture(url: str):
    raise ValueError(f"a picture among the English: {url}")


def _placed(n: dict, here: set[str]) -> dict:
    """With the ids of these pages told from the print's, and each link led to the English
    where there is one."""
    if "id" in n:
        n["id"] = EN + n["id"]
    if n.get("to", "").startswith("#") and (n["to"][1:] in here):
        n["to"] = f"#{EN}{n['to'][1:]}"
    for k in n["k"]:
        if isinstance(k, dict):
            _placed(k, here)
    return n
