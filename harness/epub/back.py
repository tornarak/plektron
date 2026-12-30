"""What the EPUB has that no page of the book has: the editor's notices and supplements
where they attach, an entry for each thing and word the book names, and a place index.

All of it is in the joined TEI already, at its back or beside it. This arranges it: it
says of each entry which pages name it, and reads backwards what the TEI says one way (a
plural names its word, and here the word names its plural). **It works in TEI**, on the
one document, and `xhtml` sets the result; call these before `xhtml.Places` is made.
"""
from __future__ import annotations

import copy
import re
from collections.abc import Iterator

from lxml import etree

from .. import addresses
from ..ns import TEI_NS, XML_ID, XML_LANG
from ..tei_text import is_translation
from .xhtml import Known, Part, Unknown, name_of, plain

_T = f"{{{TEI_NS}}}"

#: What a reader is told a class of entity is, in the order they are filed.
CLASSES = {"person": "Persons", "people": "Peoples", "place": "Places",
           "land": "Lands and islands", "river": "Rivers", "water": "Seas, bays and lakes",
           "animal": "Animals by name", "being": "Spirits and beings",
           "event": "Expeditions and events", "sky": "The sky",
           "taxon": "Animals and plants", "institution": "Institutions",
           "source": "Works cited", "disambig": "Names with more than one meaning"}
GEO = ("place", "land", "river", "water")

#: The size, in TEI, at which the lexicon goes on in another file.
LIMIT = 250_000


def _make(name: str, text: str = "", **attrs):
    el = etree.Element(_T + name, nsmap={None: TEI_NS})
    el.text = text or None
    for k, v in attrs.items():
        el.set({"id": XML_ID, "lang": XML_LANG}.get(k, k), v)
    return el


# --------------------------------------------------------------------- the editor's blocks


def place_annotations(parts: list[Part], doc) -> None:
    """Set each notice and supplement into the book once: a notice above and a supplement
    below the narrowest division it attaches to, in the part with the most of them. A
    division of another part it attaches to points there. One that attaches to pages
    alone stands at the head or foot of the first part with one; beside a division, a page
    says nothing: the site shows a page by itself, and a book is read through."""
    whole = Known("annotation", ((f"#{d.get(XML_ID)}", d) for d in doc.iter(_T + "div")
                                 if d.get("type") in ("notice", "supplement")))
    spots: dict[str, list[tuple]] = {}
    for part in parts:
        if part.kind in ("notice", "supplement"):
            continue
        for el in part.el.iter(_T + "div", _T + "pb"):
            for ident in (el.get("ana") or "").split():
                spots.setdefault(ident, []).append((part, el))
    for ident, at in sorted(spots.items()):
        src = whole[ident]
        divs: dict[int, list] = {}
        for part, el in at:
            if name_of(el) == "div":
                divs.setdefault(id(part), []).append(el)
        if not divs:
            _insert(at[0][0].el, _box(src, ident))
            continue
        # The first of those as narrow, and of the parts with as many.
        narrow = [max(els, key=lambda d: sum(1 for _ in d.iterancestors(_T + "div")))
                  for els in divs.values()]
        most = max(range(len(narrow)), key=lambda i: len(list(divs.values())[i]))
        for i, home in enumerate(narrow):
            _insert(home, _box(src, ident) if i == most else _pointer(src, ident))


def _box(src, ident: str):
    note = _make("note", type=src.get("type"), target=ident, id=f"box.{ident[1:]}")
    note.append(copy.deepcopy(src.find(_T + "head")))
    for box in src.iterfind(_T + "div"):
        if box.get("type") == "summary":
            note.extend(copy.deepcopy(k) for k in box)
    return note


def _pointer(src, ident: str):
    """`See the editor's supplement, War.`, to where that stands."""
    return _make("note", plain(src.find(_T + "head")), type=src.get("type"), subtype="see",
                 target=f"#box.{ident[1:]}")


def _insert(home, note) -> None:
    """A notice under the heading, after any there; a supplement above the footnotes."""
    note.tail = "\n"
    kids = list(home)
    if note.get("type") == "notice":
        head = home.find(_T + "head")
        at = kids.index(head) + 1 if head is not None else 0
        while at < len(kids) and kids[at].get("type") == "notice":
            at += 1
    else:
        at = next((i for i, k in enumerate(kids)
                   if name_of(k) == "note" and k.get("place") == "bottom"), len(kids))
    home.insert(at, note)


# ------------------------------------------------------------------------ where it is said


def mentions(doc) -> dict[str, list[str]]:
    """`{the id of an entry: the leaves that name it}`, in the book's order.

    **A footnote is on its own page**, which it says itself: it stands at its chapter's
    end, after every page mark. What the editor wrote and what a misprint prints are not
    the book naming anything."""
    out: dict[str, set[str]] = {}
    leaf = ""

    def walk(el, on: str = "") -> None:
        nonlocal leaf
        name = name_of(el)
        if name == "pb":
            leaf = (el.get(XML_ID) or "").removeprefix("leaf-")
        elif name == "note":
            if el.get("type") in ("notice", "supplement"):
                return
            if el.get("place") == "bottom":
                on = (el.get("corresp") or "").removeprefix("#leaf-")
        elif name == "sic" or is_translation(el):      # its own words named it already
            return
        said = [el.get("ref", "").replace(":", ".", 1)]
        if name in ("foreign", "name", "term", "phr", "item"):
            said.append((el.get("corresp") or "")[1:])
        for ident in filter(None, said):
            out.setdefault(ident, set()).add(on or leaf)
        for k in el:
            if isinstance(k.tag, str):
                walk(k, on)

    text = doc.find(f"{_T}text")
    for home in (text.find(_T + "front"), text.find(_T + "body")):
        if home is not None:
            walk(home)
    return {i: sorted(leaves) for i, leaves in out.items()}


def pages(leaves: list[str], names: dict[str, str]) -> list[tuple[str, str]]:
    """`[(the leaf to go to, what it is called)]`, three pages running or more as one:
    `16`, `35–38`."""
    runs: list[list[tuple[str, str]]] = []
    for leaf in leaves:
        name = names[leaf]
        last = runs[-1][-1][1] if runs else ""
        if name == last:
            continue
        if name.isdigit() and last.isdigit() and int(name) == int(last) + 1:
            runs[-1].append((leaf, name))
        else:
            runs.append([(leaf, name)])
    out = []
    for run in runs:
        out += [(run[0][0], f"{run[0][1]}–{run[-1][1]}")] if len(run) > 2 else run
    return out


def _pages(leaves: list[str], names: dict[str, str]) -> Iterator:
    """`pages` as references, a comma between."""
    for i, (leaf, text) in enumerate(got := pages(leaves, names)):
        ref = _make("ref", text, target=f"#leaf-{leaf}")
        ref.tail = ", " if i + 1 < len(got) else None
        yield ref


def _add_pages(el, said: dict[str, list[str]], names: dict[str, str]) -> None:
    if leaves := said.get(el.get(XML_ID) or ""):
        note = _make("note", type="pages")
        note.extend(_pages(leaves, names))
        el.append(note)


# -------------------------------------------------------------------------- the entries


def _key(text: str) -> tuple[str, str]:
    """Where a name is filed: by its letters alone, whatever marks they carry."""
    return re.sub(r"[^a-zа-я0-9]", "", addresses.ascii_letters(text).lower()), text


def _named(el) -> str:
    """The name an entry goes by, which is its first child's."""
    return " ".join(plain(el[0]).split())


def entity_parts(doc, said: dict[str, list[str]], names: dict[str, str]) -> list[Part]:
    """The encyclopedia, a file a class, each filed by name. An entry says the pages that
    name it and the annotations about it."""
    title = Known("annotation", (
        (f"#{d.get(XML_ID)}", (d.get("type"), plain(d.find(_T + "head"))))
        for d in doc.iter(_T + "div") if d.get("type") in ("notice", "supplement")))
    out = []
    boxes: dict[str, etree._Element] = {}
    for box in doc.iterfind(f"{_T}standOff/*"):
        if not box.get("type") or box.get("type") in boxes:
            raise Unknown(f"a second <standOff> list, or one with no type: "
                          f"{box.get('type') or name_of(box)}", box)
        boxes[box.get("type")] = box
    for cls in [*CLASSES, *(c for c in boxes if c not in CLASSES)]:
        if (box := boxes.get(cls)) is None:
            continue
        for el in box:
            for ident in (el.get("ana") or "").split():
                kind, head = title[ident]
                note = _make("note", type=kind)
                note.append(_make("ref", head, target=ident))
                el.append(note)
            _add_pages(el, said, names)
        box[:] = sorted(box, key=lambda el: _key(_named(el)))
        box.set(XML_ID, f"entities-{cls}")
        out.append(Part(f"entities-{cls}.xhtml", CLASSES.get(cls, cls), box, "entities"))
    return out


def _read_backwards(entries: dict[str, etree._Element]) -> None:
    """Give a word the spellings, the forms and the words that point at it."""
    more: dict[tuple[str, str, str], list] = {}
    for ident, el in entries.items():
        for xr in el.iterfind(_T + "xr"):
            to = xr[0].get("target")[1:]
            gram = " ".join(plain(g) for g in el.iter(_T + "gram"))
            kind = {"spelling-of": "spellings", "form-of": "has-form",
                    "in-phrase": "words"}.get(xr.get("type"))
            if kind and to in entries:
                more.setdefault((to, kind, gram if kind == "has-form" else ""), []).append(
                    (ident, _named(el[0])))
    for (to, kind, gram), refs in more.items():
        xr = _make("xr", type=kind)
        if gram:
            xr.set("n", gram)
        for i, (ident, form) in enumerate(refs):
            xr.append(_make("ref", form, target=f"#{ident}"))
            xr[-1].tail = ", " if i + 1 < len(refs) else None
        entries[to].append(xr)


#: What the marks on a reading mean: at the lexicon's head, where nearly all of them are, and
#: in the colophon.
MARKS = ("A reading marked #llm was made by a language model, and no person has "
         "checked it. A pronunciation marked “imputed” is worked out by rule "
         "from the book’s account of its own letters: nobody recorded it.")


def lexicon_parts(doc, said: dict[str, list[str]], names: dict[str, str],
                  limit: int = LIMIT) -> list[Part]:
    """The lexicon, cut between entries where a file has grown to `limit`."""
    lexicon = next((d for d in doc.iterfind(f"{_T}text/{_T}back/{_T}div")
                    if d.get("type") == "lexicon"), None)
    if lexicon is None:
        return []
    entries = {e.get(XML_ID): e for e in lexicon.iterfind(_T + "entry")}
    _read_backwards(entries)
    cuts: list[list] = [[]]
    size = 0
    for el in entries.values():
        _add_pages(el, said, names)
        size += len(etree.tostring(el))
        if size > limit and cuts[-1]:
            cuts.append([])
            size = len(etree.tostring(el))
        cuts[-1].append(el)
    out = []
    for n, cut in enumerate(cuts, 1):
        ends = [m[1].upper() if (m := re.match(r"word-([a-zа-я])", e.get(XML_ID))) else ""
                for e in (cut[0], cut[-1])] if cut else []
        title = plain(lexicon.find(_T + "head"))
        if len(cuts) > 1 and (span := "–".join(dict.fromkeys(filter(None, ends)))):
            title += f", {span}"
        div = _make("div", type="lexicon", id="lexicon" if n == 1 else f"lexicon-{n}")
        div.append(_make("head", title))
        if n == 1:
            div.append(_make("p", MARKS))
        div.extend(cut)
        out.append(Part(f"lexicon-{n}.xhtml", title, div, "lexicon"))
    return out


def place_index(doc, said: dict[str, list[str]], names: dict[str, str]) -> Part | None:
    """Every place the book names, under every spelling it gives it, in place of the
    atlas."""
    rows = []
    for box in doc.iterfind(f"{_T}standOff/{_T}listPlace"):
        for el in box if box.get("type") in GEO else ():
            ident = el.get(XML_ID)
            if not said.get(ident):
                continue                    # here only for what is within it
            name = _named(el)
            item = _make("item")
            item.append(_make("ref", name, target=f"#{ident}"))
            item[0].tail = ", "
            item.extend(_pages(said[ident], names))
            rows.append((_key(name), item))
            for other in el.iterfind(_T + "placeName[@type='form']"):
                item = _make("item")
                item.append(_make("seg", plain(other)))
                if other.get(XML_LANG):
                    item[0].set(XML_LANG, other.get(XML_LANG))
                item[0].tail = ", see "
                item.append(_make("ref", name, target=f"#{ident}"))
                rows.append((_key(plain(other)), item))
    if not rows:
        return None
    out = _make("div", type="index", id="places")
    out.append(_make("head", "Index of places"))
    letter = None
    for (key, _), item in sorted(rows, key=lambda r: r[0]):
        if key[:1] != letter:
            letter = key[:1]
            div = _make("div", type="letter")
            div.extend([_make("head", letter.upper() or "–"), _make("list", type="index")])
            out.append(div)
        out[-1][1].append(item)
    return Part("places.xhtml", "Index of places", out, "index")
