"""The book as one HTML document: a title page, every leaf in its order, and the edition's
own pages after the last.

**One document, so that every link in it lands**: the back matter is the EPUB's
(`harness/epub/`), whose parts are here all given one file's name.

**Imports no store**: it is given the joined TEI, the printed lines and the pictures'
addresses.
"""
from __future__ import annotations

import copy
import re
from collections.abc import Callable
from html import escape
from itertools import groupby
from pathlib import Path

from lxml import etree

from ..epub import back, package, xhtml
from ..epub.back import _make
from ..epub.xhtml import Part, name_of, plain
from ..ns import TEI_NS, XML_ID
from . import sheet
from .place import head_line, place
from .sheet import Head, Mark, Shown
from .stream import Text

_T = f"{{{TEI_NS}}}"
_HERE = Path(__file__).parent
FACES = ("Set in the Brill typeface (brill.com/brill-typeface), which may be used without "
         "leave where nothing is sold. This file is for its maker’s own use, and is not to be "
         "sold or handed out. Each page holds what the printed page holds, line for line; what "
         "is the edition’s own stands after the last of them.")
#: What a kind of part stands under in the bookmarks, and over its pages.
_GROUPS = {"notice": "Notices and supplements", "supplement": "Notices and supplements",
           "entities": "Encyclopedia", "lexicon": "Lexicon", "index": "Index of places",
           "misprints": "Misprints"}


class _Leaves:
    """What the TEI says of each leaf: its number, its kind, and what stands on it."""

    def __init__(self, doc):
        text = doc.find(_T + "text")
        self.order: list[str] = []
        self.n: dict[str, str] = {}
        self.kind: dict[str, str] = {}
        self.ids: dict[str, list[str]] = {}
        self.plate: dict[str, str] = {}
        #: `{division: the leaf it starts on}`, in the book's order.
        self.starts: dict[str, str] = {}
        self.chapter: dict[str, str] = {}
        #: `{annotation: [(how deep what it is attached to stands, the leaf)]}`.
        self.ana: dict[str, list[tuple[int, str]]] = {}
        self.sics: list[tuple[str, str, str]] = []
        self._leaf = ""
        self._loose: list = []
        for home in (text.find(_T + "front"), text.find(_T + "body")):
            if home is not None:
                self._walk(home, 0, "", None)

    def _turn(self, el) -> None:
        self._leaf = ref = (el.get(XML_ID) or "").removeprefix("leaf-")
        self.order.append(ref)
        self.kind[ref] = el.get("type") or ""
        if el.get("n"):
            self.n[ref] = el.get("n")

    def _walk(self, el, depth: int, chapter: str, note: str | None) -> None:
        name, ident = name_of(el), el.get(XML_ID)
        if name == "pb":
            self._turn(el)
            self._attach(el, 0)
            return
        kids = list(el)
        if name == "div":
            # A division that opens on a leaf's mark opens on that leaf.
            while kids and name_of(kids[0]) == "pb" and not (el.text or "").strip():
                self._walk(kids.pop(0), depth, chapter, note)
            chapter = ident if el.get("type") == "chapter" else chapter
            if ident:
                self.starts[ident] = self._leaf
                self.chapter[ident] = chapter
            self._attach(el, depth + 1)
        elif name == "note" and el.get("place") == "bottom":
            note = (el.get("corresp") or "").removeprefix("#leaf-")
        elif name == "figure" and el.get("type") == "plate" and el.get("n"):
            self.plate[self._leaf] = el.get("n")
        elif name == "choice":
            sic, corr = el.find(_T + "sic"), el.find(_T + "corr")
            if sic is not None and corr is not None:
                self.sics.append((note or self._leaf, _words(sic), _words(corr)))
        if ident:
            self.ids.setdefault(note or self._leaf, []).append(ident)
        for k in kids:
            if name_of(k):
                self._walk(k, depth + (name == "div"), chapter, note)

    def _attach(self, el, depth: int) -> None:
        for ident in (el.get("ana") or "").split():
            self.ana.setdefault(ident.removeprefix("#"), []).append((depth, self._leaf))

    def number_after(self) -> int:
        return max([int(n) for n in self.n.values() if n.isdigit()], default=0) + 1

    def label(self, ref: str) -> str:
        return self.n.get(ref) or (f"Plate {self.plate[ref]}" if ref in self.plate else ref)


def _words(el) -> str:
    return " ".join("".join(el.itertext()).split())


def _names(doc) -> dict[str, tuple[int, str]]:
    """`{division: (its depth in the printed Contents, its name there)}`, in their order."""
    out: dict[str, tuple[int, str]] = {}

    def rows(lst, depth: int) -> None:
        for item in lst.iterfind(_T + "item"):
            ref, sub = item.find(_T + "ref"), item.find(_T + "list")
            if ref is not None and (ref.get("target") or "").startswith("#"):
                out[ref.get("target")[1:]] = depth, " ".join(plain(ref).split())
            if sub is not None:
                rows(sub, depth + 1)
    for div in doc.iterfind(f"{_T}text/{_T}front/{_T}div"):
        if div.get("type") == "contents" and (lst := div.find(_T + "list")) is not None:
            rows(lst, 1)
    return out


def _misprints(leaves: _Leaves, names: dict[str, str]) -> Part | None:
    """What the pages print amiss, and what the edition reads."""
    if not leaves.sics:
        return None
    lst = _make("list")
    for ref, sic, corr in leaves.sics:
        item = _make("item")
        item.append(_make("ref", xhtml.called(names[ref]), target=f"#leaf-{ref}"))
        item[0].tail = f": {sic}, for {corr}"
        lst.append(item)
    div = _make("div", type="misprints", id="misprints")
    div.extend([_make("head", "Misprints"), lst])
    return Part("", "Misprints", div, "misprints")


def _back(doc, leaves: _Leaves) -> list[Part]:
    """The edition's own pages. Changes `doc`."""
    names, said = xhtml.leaf_names(doc), back.mentions(doc)
    parts = [p for p in xhtml.split(doc) if p.kind in ("notice", "supplement")]
    return [*parts, *back.entity_parts(doc, said, names), *back.lexicon_parts(doc, said, names),
            *filter(None, (back.place_index(doc, said, names), _misprints(leaves, names)))]


def _first(parts: list[Part]) -> str:
    return parts[0].el.get(XML_ID) if parts else ""


def first_back(doc) -> str:
    """The id of the first of the edition's own pages."""
    return _first(_back(copy.deepcopy(doc), _Leaves(doc)))


def labels(doc) -> list[tuple[str, str]]:
    """`(an id, what the page it falls on is called)`, for each page that starts a label;
    after the last, the pages count on."""
    leaves, first = _Leaves(doc), first_back(doc)
    return [("title", "Title page"), ("colophon", "Colophon"),
            *((f"leaf-{r}", leaves.label(r)) for r in leaves.order),
            *([(first, str(leaves.number_after()))] if first else [])]


def contents(doc) -> list[tuple[int, str, str]]:
    """The bookmarks: `(level, name, id)`."""
    leaves = _Leaves(doc)
    held = {i for ids in leaves.ids.values() for i in ids}
    out = [(1, "Title page", "title"), (1, "Colophon", "colophon"),
           *((depth, name, ident) for ident, (depth, name) in _names(doc).items()
             if ident in held)]
    group = ""
    for part in _back(copy.deepcopy(doc), leaves):
        over, ident = _GROUPS[part.kind], part.el.get(XML_ID)
        if over != group:
            out.append((1, over, ident))
            group = over
        if part.kind not in ("index", "misprints"):
            out.append((2, part.title, ident))
    # A bookmark may open one level under the last, and no more.
    fit: list[tuple[int, str, str]] = []
    for level, name, ident in out:
        fit.append((min(level, fit[-1][0] + 1 if fit else 1), name, ident))
    return fit


def _heads(leaves: _Leaves, names: dict[str, tuple[int, str]], doc) -> dict[str, tuple[str, str]]:
    """`{leaf: (its chapter, its section)}`: the last to have started by the foot of it."""
    said = {d.get(XML_ID): " ".join(plain(d.find(_T + "head")).split())
            for d in doc.iter(_T + "div") if d.find(_T + "head") is not None}
    begun: dict[str, list[str]] = {}
    for ident, ref in leaves.starts.items():
        begun.setdefault(ref, []).append(ident)
    out, chapter, section = {}, "", ""
    for ref in leaves.order:
        for ident in begun.get(ref, []):
            name = names.get(ident, (0, said.get(ident, "")))[1]
            if not name:
                continue
            if leaves.chapter[ident] in ("", ident):
                chapter, section = name, ""
            else:
                section = name
        out[ref] = chapter, section
    return out


def _marks(doc, leaves: _Leaves, number: Callable[[str], int | None]) -> dict[str, list[Mark]]:
    """Each annotation, on the first leaf of the narrowest thing it is attached to."""
    out: dict[str, list[Mark]] = {}
    for div in doc.iter(_T + "div"):
        ident = div.get(XML_ID)
        if div.get("type") in ("notice", "supplement") and ident in leaves.ana:
            deepest = max(depth for depth, _ in leaves.ana[ident])
            ref = next(r for depth, r in leaves.ana[ident] if depth == deepest)
            title = f"{div.get('type').capitalize()}: {_words(div.find(_T + 'head'))}"
            out.setdefault(ref, []).append(Mark(title, ident, number(ident)))
    return out


def _own(part: Part, places: xhtml.Places, picture: Callable[[str], str]) -> str:
    """One of the edition's own pages, as the EPUB sets it."""
    urls = {xhtml.picture_name(g.get("url")): g.get("url") for g in part.el.iter(_T + "graphic")}
    body = xhtml.render(part, places).find(f"{{{xhtml.XHTML}}}body")
    for el in body.iter(etree.Element):
        el.tag = etree.QName(el).localname
        for k in [k for k in el.attrib if k.startswith("{")]:
            del el.attrib[k]
        if el.tag == "img":
            el.set("src", picture(urls[el.get("src")]))
    etree.cleanup_namespaces(body)
    said = "".join(etree.tostring(k, encoding="unicode", method="html") for k in body)
    return re.sub(r' xmlns(:\w+)?="[^"]*"', "", said)


def _styles(after: int, before: int) -> str:
    """The stylesheets. **The EPUB's holds for the edition's own pages only**, and Chromium
    counts a file's pages from one whatever it is told, so the numbers after the last leaf
    are a list of their own."""
    epub = (_HERE.parent / "epub" / xhtml.CSS).read_text(encoding="utf-8")
    epub = re.sub(r"@font-face\s*\{[^}]*\}", "", epub)
    numbers = " ".join(f'"{n}"' for n in range(after, after + 3000))
    pages = "".join(
        f'@page {kind} {{ size: 612pt 846pt; margin: 88pt 92pt 72pt; '
        f'@top-center {{ content: "{words.upper()}."; {_OVER} font-size: 9pt; }} '
        f'@top-right {{ content: counter(page, folio); {_OVER} font-size: 12pt; }} }}\n'
        f".own.{kind} {{ page: {kind}; }}\n" for kind, words in _PAGES.items())
    return (f"{(_HERE / 'pdf.css').read_text(encoding='utf-8')}\n.own {{\n{epub}\n}}\n"
            f"@counter-style folio {{ system: fixed {before + 1}; symbols: {numbers}; }}\n{pages}"
            f"{(_HERE / 'own.css').read_text(encoding='utf-8')}")


_PAGES = {"annotations": "Notices and supplements", "entities": "Encyclopedia",
          "lexicon": "Lexicon", "index": "Index of places", "misprints": "Misprints"}
_OVER = "font-family: Brill; vertical-align: bottom; padding-bottom: 12pt;"


def document(doc, leaves: dict[str, list[dict]], shown: dict[str, list[Shown]],
             scans: Callable[[str], str], picture: Callable[[str], str],
             measure: Callable[[str, float], float], address: str, modified: str,
             pages: dict[str, int] | None = None) -> str:
    """The book as HTML. `leaves` are each leaf's printed lines and `shown` its pictures and
    captions; `scans` gives the address of a leaf's scan and `picture` of what a
    `<graphic>`'s names; `pages` is where in the file the last printing put each id, None
    the first time. `doc` is left as it was."""
    text, book, said = Text(doc), package.about(doc), _Leaves(doc)
    work = copy.deepcopy(doc)
    split = xhtml.split(copy.deepcopy(doc))
    parts = _back(work, said)
    after, first = said.number_after(), _first(parts)

    def number(ident: str) -> int | None:
        return after + pages[ident] - pages[first] if pages and ident in pages else None

    front = [package.title_page(book, address), package.colophon(book, address, modified, FACES)]
    marks, heads = _marks(doc, said, number), _heads(said, _names(doc), doc)
    tops = head_line(leaves)
    title = f"{book['filed'].partition(',')[0]}, {book['title']}.".upper()
    out = []
    for ref in said.order:
        ids, here = said.ids.get(ref, []), shown.get(ref, [])
        if ref in leaves:
            head = None
            if any((r["zone"] or "").startswith("RunningTitle") for r in leaves[ref]):
                head = Head(title, *heads[ref], said.n.get(ref, ""))
            out.append(sheet.leaf(place(ref, leaves[ref], tops[ref], measure), text, head, here,
                                  marks.get(ref, []), ids))
        elif said.kind[ref] == "plate" and here:
            over = (_series(book["series"]), f"Plate {said.plate[ref]}." if ref in said.plate
                    else "", f"{book['title']}.")
            out.append(sheet.plate(ref, text, here, over, ids))
        elif said.kind[ref] == "blank":
            out.append(sheet.blank(ref, ids))
        else:
            out.append(sheet.scan(ref, scans(ref), ids))

    for part in [*front, *split, *parts]:
        part.name = "book"
    places = xhtml.Places([*front, *split, *parts], doc)
    # Chromium says where an id fell only if a link points at it.
    wanted = "".join(f'<a href="#{escape(i)}"></a>' for i in dict.fromkeys(
        [i for i, _ in labels(doc)] + [i for _, _, i in contents(doc)]))
    own = {"notice": "annotations", "supplement": "annotations"}
    sections = lambda some: "".join(
        f'<section class="own {kind}">{"".join(_own(p, places, picture) for p in run)}</section>\n'
        for kind, run in groupby(some, lambda p: own.get(p.kind, p.kind)))
    return (f'<!doctype html>\n<html lang="{book["lang"]}"><head><meta charset="utf-8">'
            f"<title>{escape(book['title'])}</title><style>{_styles(after, pages[first] if pages else 0)}</style></head>\n"
            f'<body>{sections(front).replace(">", f"><nav class=\"wanted\">{wanted}</nav>", 1)}'
            f"{''.join(out)}{sections(parts)}"
            f"<script>{sheet.FIT}</script></body></html>\n")


def _series(words: str) -> str:
    """`The Jesup North Pacific Expedition, Volume VII`, as the plates print it."""
    return words.removeprefix("The ").replace("Volume", "Vol.") + ("." if words else "")
