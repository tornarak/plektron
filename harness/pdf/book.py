"""The book as `book.typ` is given it: a title page, every leaf in its order, and the
edition's own pages after the last. What those hold is the EPUB's to say (`harness/epub/`).

**Imports no store**: it is given the joined TEI, the printed lines and the pictures' files.
"""
from __future__ import annotations

import copy
import re
from collections.abc import Callable
from itertools import groupby
from pathlib import Path

from ..epub import back, package, xhtml
from ..epub.back import _make
from ..epub.xhtml import Part, name_of, plain
from ..ns import TEI_NS, XML_ID
from . import facing, lists, own, prints, sheet
from .place import head_line, place, printed
from .press import Held
from .shape import CHUKCHEE, Shape
from .sheet import Head, Mark, Shown
from .stream import Text

_T = f"{{{TEI_NS}}}"
_HERE = Path(__file__).parent
HOLDS = ("Up to its last printed page this is the book as it was printed, page for page and line "
         "for line; only its contents, lists and alphabet are set anew. After that come this "
         "edition’s own pages: notices and supplements, an encyclopedia, a lexicon of the native "
         "words, an index of places, the misprints, and the sources and licences. Words in "
         "colour lead to them.")
FACES = ("Set in the Brill typeface (brill.com/brill-typeface), which is free to use where nothing "
         "is sold. This file is for personal use, and is not to be sold or handed out.")
FACING = ("On the left is the book as it was printed, page for page and line for line, and on the "
          "right its English. Its title pages and contents are set anew, and its empty leaves are "
          "left out. After its last page come this edition’s own: an encyclopedia, a lexicon of "
          "the native words, an index of places, the misprints, and the sources and licences. "
          "Words in colour lead to them.")
TRANSLATED = ("The English was made by a language model, and no person has checked it against the "
              "original.")
#: What a kind of part is set as, and what stands over its pages and them in the bookmarks.
_GROUPS = {"notice": ("annotations", "Notices and supplements"),
           "supplement": ("annotations", "Notices and supplements"),
           "entities": ("entities", "Encyclopedia"), "lexicon": ("lexicon", "Lexicon"),
           "index": ("index", "Index of places"), "misprints": ("misprints", "Misprints"),
           "sources": ("sources", "Sources and licences")}
#: In points: what the edition's own pages leave bare at their sides, and between two columns;
#: and how high a picture may be. An entry's stands in one of two columns.
_SIDES, _GUTTER = 184, 16
_HIGH = {"entities": 120}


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
        # A Contents the leaves' marks come after stands on the first leaf of such.
        lists_on = next((r for r in self.order if self.kind[r] == "apparatus"), "")
        for ident in [i for i, ref in self.starts.items() if not ref] if lists_on else ():
            self.starts[ident] = lists_on
            self.ids[""].remove(ident)
            self.ids.setdefault(lists_on, []).insert(0, ident)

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
            if len(kids) > 1 and kids[0].get("type") == "supplied" and name_of(kids[1]) == "pb":
                kids[:2] = kids[1::-1]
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
    # A footnote stands after the text in the TEI, and on its page in the book.
    for ref, sic, corr in sorted(leaves.sics, key=lambda s: leaves.order.index(s[0])):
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
            *filter(None, (back.place_index(doc, said, names), _misprints(leaves, names))),
            package.own_page("sources", "Sources and licences",
                             *package.rights(package.about(doc)))]


def _first(parts: list[Part]) -> str:
    return parts[0].el.get(XML_ID) if parts else ""


def first_back(doc) -> str:
    """The id of the first of the edition's own pages."""
    return _first(_back(copy.deepcopy(doc), _Leaves(doc)))


def labels(doc, english=None) -> list[tuple[str, str]]:
    """`(an id, what the page it falls on is called)`, for each page that starts a label;
    after the last, the pages count on."""
    leaves, first = _Leaves(doc), first_back(doc if english is None else english)
    return [("title", "Title page"), ("about", "About this edition"),
            *((f"leaf-{side}{r}", leaves.label(r) + more) for r in _set(leaves, english)
              for side, more in (("", ""), ("en-", " English"))[:1 if english is None else 2]),
            *([(first, str(leaves.number_after()))] if first else [])]


def contents(doc) -> list[tuple[int, str, str]]:
    """The bookmarks: `(level, name, id)`."""
    leaves = _Leaves(doc)
    held = {i for ids in leaves.ids.values() for i in ids}
    names = _names(doc)
    # The Contents names neither itself nor the lists printed before the text.
    unnamed = [(1, _words(div.find(_T + "head")), div.get(XML_ID))
               for div in doc.iterfind(f"{_T}text/{_T}front/{_T}div")
               if div.get("type") in (*lists.KINDS, "introduction") and div.get(XML_ID) not in names
               and div.find(_T + "head") is not None]
    out = [(1, "Title page", "title"), (1, "About this edition", "about"),
           *(row for row in unnamed if row[2] in held),
           *((depth, name, ident) for ident, (depth, name) in names.items() if ident in held)]
    group = ""
    for part in _back(copy.deepcopy(doc), leaves):
        over, ident = _GROUPS[part.kind][1], part.el.get(XML_ID)
        if over != group:
            out.append((1, over, ident))
            group = over
        if part.kind not in ("index", "misprints", "sources"):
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


def _marks(doc, leaves: _Leaves) -> dict[str, list[Mark]]:
    """Each annotation, on the first leaf of the narrowest thing it is attached to."""
    out: dict[str, list[Mark]] = {}
    for div in doc.iter(_T + "div"):
        ident = div.get(XML_ID)
        if div.get("type") in ("notice", "supplement") and ident in leaves.ana:
            deepest = max(depth for depth, _ in leaves.ana[ident])
            ref = next(r for depth, r in leaves.ana[ident] if depth == deepest)
            title = f"{div.get('type').capitalize()}: {_words(div.find(_T + 'head'))}"
            out.setdefault(ref, []).append(Mark(title, ident))
    return out


def _own(part: Part, places: xhtml.Places, picture: own.Picture, shape: Shape) -> dict:
    """One of the edition's own pages, as the EPUB has it."""
    urls = {xhtml.picture_name(g.get("url")): g.get("url") for g in part.el.iter(_T + "graphic")}
    body = xhtml.render(part, places).find(f"{{{xhtml.XHTML}}}body")
    wide = shape.page[0] - _SIDES
    room = ((wide - _GUTTER) / 2 if part.kind == "entities" else wide, _HIGH.get(part.kind, 420))
    return own.node(body, lambda src: picture(urls[src]), room)


def _colours() -> dict[str, str]:
    """`{a link's class: its colour}`, and `a` for any other: the EPUB's, read off its
    stylesheet. One that takes the text's colour is not there."""
    css = (_HERE.parent / "epub" / xhtml.CSS).read_text(encoding="utf-8")
    return {name.strip().removeprefix("a.") or "a": rule[2]
            for rule in re.finditer(r"^(a[^{}]*)\{ color: (#\w+)", css, re.MULTILINE)
            for name in rule[1].split(",")}


def _running(book: dict) -> str:
    return f"{book['filed'].partition(',')[0]}, {book['title']}.".upper()


def document(doc, leaves: dict[str, list[dict]], shown: dict[str, list[Shown]],
             scans: Callable[[str], str], picture: own.Picture,
             measure: Callable[[str, float], float], address: str, modified: str,
             shape: Shape = CHUKCHEE, english=None, rows: dict[str, lists.Row] | None = None,
             beside: Callable[[str, str], str] = lambda form, lang: "") -> dict:
    """The book as data. `leaves` are each leaf's printed lines and `shown` its pictures and
    captions; `scans` gives the file of a leaf's scan and `picture` of what a `<graphic>`'s
    address names. `english` is a translated book in English, which stands opposite and gives
    the edition's own pages. `doc` is left as it was."""
    text, said = Text(doc), _Leaves(doc)
    leaves = {ref: prints.ready(recs, text, ref) for ref, recs in leaves.items()}
    ours = doc if english is None else english
    book = package.about(ours)
    split = xhtml.split(copy.deepcopy(ours))
    parts = _back(copy.deepcopy(ours), said)
    front = [package.title_page(book, address), package.own_page(
        "about", "About this edition",
        *(_make("p", w) for w in ([HOLDS] if english is None else [FACING, TRANSLATED, *shape.note])),
        *package.about_the_file(address, modified),
        _make("p", FACES if shape.face == "Brill" else f"Set in {shape.face}."))]
    if shape.title:
        front[0].el[0].addnext(_make("p", shape.title, rend="also"))
    marks, heads = _marks(doc, said), _heads(said, _names(doc), doc)
    tops, title = head_line(leaves), _running(book)
    printed_lists = lists.leaves(doc, said, title, rows)
    on = {ident: ref for ref, ids in said.ids.items() for ident in ids}
    starts: dict[str, list] = {}
    for level, name, ident in contents(ours):
        starts.setdefault(on.get(ident, ident), []).append([level, name])

    levels: dict[str, list[tuple[str, float | None]]] = {}

    def page(ref: str) -> dict:
        here = shown.get(ref, [])
        if ref in leaves:
            head = None
            if any((r["zone"] or "").startswith("RunningTitle") for r in leaves[ref]):
                head = Head(title, *heads[ref], said.n.get(ref, ""))
                if shape.heads:
                    head = Head("", "", prints.section(leaves[ref]), said.n.get(ref, ""))
            set_out = place(ref, leaves[ref], tops[ref], measure, shape)
            if english is not None:
                levels[ref] = list(zip(text.titles.get(ref, []),
                                       prints.levels(text, ref, set_out.lines), strict=True))
            return sheet.leaf(set_out, text, head, here, marks.get(ref, []))
        if said.kind[ref] == "plate" and here:
            return sheet.plate(text, ref, here, (
                _series(book["series"]),
                f"Plate {said.plate[ref]}." if ref in said.plate else "", f"{book['title']}."),
                shape)
        if ref in printed_lists:
            return printed_lists[ref].page
        if ref in shape.titles:
            return _title(shape.titles[ref])
        if said.kind[ref] == "blank":
            return {"kind": "blank"}
        return {"kind": "scan", "picture": scans(ref)}

    for part in [*front, *split, *parts]:
        part.name = "book"
    places = xhtml.Places([*front, *split, *parts], ours)

    def group(kind: str, over: str, some) -> dict:
        return {"kind": kind, "over": over, "parts": [
            {"id": p.el.get(XML_ID), "node": _own(p, places, picture, shape),
             "starts": starts.get(p.el.get(XML_ID), [])} for p in some]}
    pages = [{"ref": ref, "ids": said.ids.get(ref, []), "starts": starts.get(ref, [])} | page(ref)
             for ref in _set(said, english)]
    if english is not None:
        known = {i for ids in said.ids.values() for i in ids} | {
            f"leaf-{ref}" for ref in said.order} | {
            el.get(XML_ID) for p in parts for el in p.el.iter() if name_of(el) and el.get(XML_ID)}
        opposite = _opposite(english, known, said, shape, rows, beside, levels)
        pages = [p for one in pages for p in (one, opposite[one["ref"]])]
    return {
        "page": shape.page, "face": shape.face, "spare": shape.spare, "facing": english is not None,
        "about": {"title": book["title"], "author": book["author"], "lang": book["langs"][0],
                  "description": ". ".join(filter(None, (
                      book["sub"], book["series"], book["imprint"]))), "modified": modified},
        "colours": _colours(), "after": said.number_after(),
        "front": [group(p.el.get(XML_ID), "", [p]) for p in front],
        "leaves": pages,
        "back": [group(*of, some) for of, some in groupby(parts, lambda p: _GROUPS[p.kind])]}


def _title(rows: list[list], english: bool = False) -> dict:
    """A title leaf, set anew: `Shape.titles` has what a row is."""
    out = []
    for y, *more in rows:
        row = {"y": y}
        if more:
            size, ours, theirs = more
            words = theirs if english else ours
            row |= {"size": size, "words" if isinstance(words, str) else "columns": words}
        out.append(row)
    return {"kind": "title", "over": [], "rows": out}


def _title_words(leaf: dict) -> list[str]:
    return [w for r in leaf["rows"] for w in (
        [r["words"]] if "words" in r else [w for c in r.get("columns", []) for w in c])]


def _set(leaves: _Leaves, english) -> list[str]:
    """The leaves that have a page: opposite an empty one there is nothing to put."""
    return [r for r in leaves.order if english is None or leaves.kind[r] != "blank" or r in leaves.n]


def _running_name(name: str) -> str:
    """What stands over an English page: a text with no title of its own has its number."""
    number, _, rest = name.partition(". ")
    return f"No. {number}" if rest == "[untitled]" else name


def _opposite(english, known: set[str], said: _Leaves, shape: Shape, rows, beside,
              levels: dict[str, list[tuple[str, float | None]]]) -> dict[str, dict]:
    """What stands opposite each leaf: its English, or the English of its printed list."""
    pages, there = facing.pages(english, known, beside), _Leaves(english)
    heads, (wide, tall) = _heads(there, _names(english), english), shape.page
    listed = lists.leaves(english, there, "", rows, english=True)
    out = {}
    for ref in said.order:
        one = {"ref": f"en-{ref}", "ids": [], "starts": []}
        if ref in listed:
            out[ref] = one | listed[ref].page
        elif ref in shape.titles:
            out[ref] = one | _title(shape.titles[ref], english=True)
        elif pages[ref]["k"]:
            facing.level(pages[ref], levels.get(ref, []))
            chapter, section = heads[ref]
            over = [sheet._over(at, shape.head, size, words) for at, words, size in (
                ("middle", _running_name(section or chapter), 9.5), ("right", said.n.get(ref, ""), 11))]
            out[ref] = one | {"kind": "english", "over": over, "node": pages[ref],
                              "left": wide / 2 - 181, "right": wide / 2 + 181,
                              "top": shape.head + 18, "foot": tall - 66}
        else:
            out[ref] = one | {"kind": "blank"}
    return out


def held(doc, made: dict, leaves: dict[str, list[dict]], shown: dict[str, list[Shown]],
         pages: dict[str, int], count: int,
         rows: dict[str, lists.Row] | None = None) -> list[Held]:
    """What each page must read back as. **A leaf's words are the printed lines and the
    captions it was made from**, not what `document` made of them. `pages` is where each leaf
    and each of the edition's own pages starts, and `count` how many there are."""
    in_lists = lists.leaves(doc, _Leaves(doc), _running(package.about(doc)), rows)
    text = Text(doc)
    leaves = {ref: prints.ready(recs, text, ref) for ref, recs in leaves.items()}
    out = []
    for leaf in made["leaves"]:
        ref, at = leaf["ref"], pages[f"leaf-{leaf['ref']}"]
        if leaf["kind"] == "english":
            out.append(Held(ref, at, at + 1, own.words(leaf["node"])))
        if leaf["kind"] == "title":
            out.append(Held(ref, at, at + 1, _title_words(leaf)))
            continue
        if ref.startswith("en-"):
            continue
        out.append(Held(ref, at, at + 1, in_lists[ref].words if ref in in_lists else [
            *(r["text"] for r in printed(leaves.get(ref, []))),
            *(w for s in shown.get(ref, []) if not s.picture for w in s.words)]))
    ends = sorted([*pages.values(), count])
    for group in [*made["front"], *made["back"]]:
        for part in group["parts"]:
            ident = part["id"]
            last = next(n for n in ends if n > pages[ident])
            out.append(Held(ident, pages[ident], last, own.words(part["node"]), group["over"]))
    return out


def _series(words: str) -> str:
    """`The Jesup North Pacific Expedition, Volume VII`, as the plates print it."""
    return words.removeprefix("The ").replace("Volume", "Vol.") + ("." if words else "")
