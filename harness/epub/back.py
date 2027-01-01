"""What the EPUB has that no page of the book has: the editor's notices and supplements
where they attach, an entry for each thing and word the book names, and a place index.

All of it is in the joined TEI already, at its back or beside it. This arranges it: it
says of each entry which pages name it, and files a word's spellings and forms under it. **It works in TEI**, on the
one document, and `xhtml` sets the result; call these before `xhtml.Places` is made.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator

from lxml import etree

from .. import addresses, langs
from ..ns import TEI_NS, XML_ID, XML_LANG
from ..tei_text import is_translation, mark_phrases, unmarked_phrases
from .xhtml import Known, Part, Unknown, name_of, plain

_T = f"{{{TEI_NS}}}"

#: What a reader is told a class of entity is, in the order they are filed.
CLASSES = {"person": "Persons", "people": "Peoples", "place": "Places",
           "land": "Lands and islands", "river": "Rivers", "water": "Seas, bays and lakes",
           "animal": "Animals by name", "being": "Spirits and beings",
           "event": "Expeditions and events", "sky": "The sky",
           "taxon": "Animals and plants", "institution": "Institutions",
           "source": "Works cited", "disambig": "Ambiguous terms"}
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


def place_annotations(part: Part, doc) -> None:
    """At the head of what an editor's notice or supplement attaches to in `part`, one line
    that links to it, as the PDF has it in the margin: the whole is a page at the back. Where
    it attaches to a division and to one inside it, the inner says so; where it attaches to
    pages alone, the first division with one."""
    if part.kind in ("notice", "supplement"):
        return
    whole = Known("annotation", ((f"#{d.get(XML_ID)}", d) for d in doc.iter(_T + "div")
                                 if d.get("type") in ("notice", "supplement")))
    spots: dict[str, list] = {}
    for el in part.el.iter(_T + "div", _T + "pb"):
        for ident in (el.get("ana") or "").split():
            spots.setdefault(ident, []).append(el)
    for ident, at in sorted(spots.items()):
        src = whole[ident]
        homes = [d for d in at if name_of(d) == "div"] or [next(at[0].iterancestors(_T + "div"))]
        outer = {a for d in homes for a in d.iterancestors(_T + "div")}
        for home in homes:
            if home in outer:
                continue
            note = _make("note", plain(src.find(_T + "head")), type=src.get("type"),
                         target=ident)
            note.tail = "\n"
            kids = list(home)
            heads = [i for i, k in enumerate(kids) if name_of(k) == "head"]
            i = heads[0] + 1 if heads else 0
            while i < len(kids) and kids[i].get("type") in ("notice", "supplement"):
                i += 1
            home.insert(i, note)


# ------------------------------------------------------------- one link where two would stand


def _phrases(doc) -> dict[str, str]:
    """`{a phrase with an entry: its id}`."""
    return {form: e.get(XML_ID) for e in doc.iter(f"{_T}entry")
            if " " in (form := " ".join(plain(e.find(f".//{_T}orth")).split()))}


def join_links(doc) -> None:
    """One link for a phrase of a caption or an interlinear gloss, where the TEI can mark
    none, and for a name the page turn cut, with the page's mark inside it."""
    phrases = _phrases(doc)
    for home in doc.iter(_T + "figDesc", _T + "lg") if phrases else ():
        if name_of(home) == "figDesc" or home.get("type") == "interlinear":
            for el in list(home.iter(etree.Element)):
                if name_of(el) not in ("phr", "sic", "foreign"):
                    mark_phrases(el, phrases, "#mz")
    for pb in list(doc.iter(_T + "pb")):
        inside = pb.getparent() if pb.getparent().get("ref") else None     # `Rein-`, `deer X`
        a = pb.getprevious() if inside is None else inside
        b = (pb if inside is None else a).getnext()
        if a is None or b is None or not a.get("ref") or a.get("ref") != b.get("ref") \
                or {name_of(a), name_of(b)} - {"rs", "name"} or (a.tail or "").strip() \
                or (inside is None and (pb.tail or "").strip()):
            continue
        _add(a, a.tail or "")
        if inside is None:
            a.append(pb)
        a.tail, b.tail = b.tail, None
        _add(a, b.text or "")
        a.extend(list(b))
        b.getparent().remove(b)


def _add(el, text: str) -> None:
    """`text` at the end of `el`."""
    if len(el):
        el[-1].tail = (el[-1].tail or "") + text
    else:
        el.text = (el.text or "") + text


# ------------------------------------------------------------------------ where it is said


def mentions(doc) -> dict[str, list[str]]:
    """`{the id of an entry: the leaves that name it}`, in the book's order.

    **A footnote is on its own page**, which it says itself: it stands at its chapter's
    end, after every page mark. What the editor wrote and what a misprint prints are not
    the book naming anything."""
    out: dict[str, set[str]] = {}
    leaf = ""
    phrases = _phrases(doc)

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
        said += [phrases.get(run, "") for run, _ in unmarked_phrases(el)]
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
    """Where a name is filed: by its letters alone, whatever marks they carry, the 1900
    notation's own as the website files them (`addresses.sort_key`)."""
    plain = addresses.ascii_letters(text)
    return re.sub(r"[^a-zа-я0-9]", "", plain.lower()), text


def _named(el) -> str:
    """The name an entry goes by, which is its first child's."""
    return " ".join(plain(el[0]).split())


#: What tells two places of one name apart.
_KIND = {"place": "settlement", "land": "land", "river": "river", "water": "water"}


def _apart(rows: list[tuple[etree._Element, str]]) -> None:
    """Say of each reference whose words another of `rows` has too what kind of place it is.
    A row is `(the reference, its entry's id)`."""
    said = Counter(plain(ref) for ref, _ in rows)
    for ref, ident in rows:
        if said[plain(ref)] > 1 and (kind := _KIND.get(ident.split(".")[0])):
            ref.tail = f" ({kind}){ref.tail or ''}"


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
            if cls == "disambig":
                _apart([(r, r.get("target")[1:]) for r in el.iterfind(f"{_T}list//{_T}ref")])
        box[:] = sorted(box, key=lambda el: _key(_named(el)))
        box.set(XML_ID, f"entities-{cls}")
        out.append(Part(f"entities-{cls}.xhtml", CLASSES.get(cls, cls), box, "entities"))
    return out


#: What a reading in the lexicon is, at its head: each one is, so none is marked.
READINGS = ("What a word means here is a language model’s reading of the book, which nobody has "
            "checked. A word’s other spellings and its forms are under it.")
#: What the mark on a reading elsewhere means, in the colophon.
MARKS = ("A reading marked #llm was made by a language model, and no person has checked it. "
         "So was every meaning in the lexicon.")

#: A language with this many words is divided by letter.
_BY_LETTER = 60

#: The heading of such a language's prefixes and suffixes, after its last letter.
AFFIXES = "Prefixes and suffixes"
#: What a description opens with that says the form is one: "a superlative prefix".
_AFFIX = re.compile(r"(?:an?|the|two)(?: \w+)? (?:pre|suf)fix(?:es)?\b")


def _gram(el) -> str:
    return " ".join(plain(g) for g in el.iter(_T + "gram"))


def _filed(entries: dict[str, etree._Element]) -> dict[str, list[tuple[str, str]]]:
    """`{a word's id: [(what of it, the id of a spelling or form)]}`, as the site's lexicon
    files them (`edition._glossary`): a spelling, a plural and the like under their word, and
    of two that differ in a capital, one under the other where they mean the same or only
    one is said to mean anything."""
    says = {i: "".join(etree.tostring(k, encoding="unicode", with_tail=False)
                       for k in el if name_of(k) in ("sense", "gramGrp")
                       or k.get("type") in ("form-of", "spelling-of"))
            for i, el in entries.items()}
    cases: dict[str, list[str]] = {}
    for i in sorted(entries, key=lambda i: _named(entries[i][0]), reverse=True):  # small first
        cases.setdefault(_named(entries[i][0]).casefold(), []).append(i)

    def of(i: str) -> str:
        """The word its entry says it is of, or itself."""
        return next((to for xr in entries[i].iterfind(_T + "xr")
                     if xr.get("type") in ("form-of", "spelling-of")
                     and (to := xr[0].get("target")[1:]) in entries), i)

    def up(i: str) -> tuple[str, str]:
        if (to := of(i)) != i:
            return to, _gram(entries[i])
        # Never under a spelling of itself, or each would be under the other.
        twins = [t for t in cases[_named(entries[i][0]).casefold()] if t == i or of(t) != i]
        same = [t for t in twins if says[t] and says[t] == says[i]] if says[i] else \
            [t for t in twins if says[t]] or twins
        return same[0], ""

    out: dict[str, list[tuple[str, str]]] = {}
    for i in entries:
        at, gram, seen = i, "", {i}
        while (more := up(at))[0] not in seen:
            at, gram = more[0], gram or more[1]
            seen.add(at)
        if at == i:
            out.setdefault(i, [])
        else:
            out.setdefault(at, []).append((gram, i))
    return out


def _unstopped(gloss: str) -> str:
    """The book's words without the stop of the line they were in, and a comma between two."""
    return re.sub(r"[.,;]?”(?=\s+“)", "”,", re.sub(r"[.,;]”(?!\s+“)", "”", gloss))


def _worded(entries: dict, ident: str, others: list[tuple[str, str]], said: dict,
            names: dict) -> etree._Element:
    """A word's entry with its spellings and forms in it, and the pages any of them is on."""
    el = entries[ident]
    means = el.find(_T + "sense") is not None
    for k in list(el):
        if name_of(k) == "xr" and k.get("type") != "has-word" and (
                means or k.get("type") not in ("names", "in-phrase")):
            el.remove(k)
    for gloss in el.iterfind(f"{_T}sense/{_T}gloss"):
        gloss.text = _unstopped(gloss.text or "")
    for pron in el.iterfind(f"{_T}form/{_T}pron"):
        pron.getparent().remove(pron)
    groups: dict[str, list[str]] = {}
    for gram, i in sorted(others, key=lambda o: o[0]):
        groups.setdefault(gram, []).append(i)
    for gram, ids in groups.items():
        note = _make("note", type="others", n=gram)
        for i in ids:
            form = entries[i].find(f".//{_T}orth")
            note.append(_make("seg", plain(form), id=i, lang=form.get(XML_LANG) or "und"))
        el.append(note)
    if leaves := sorted({x for i in (ident, *(i for _, i in others)) for x in said.get(i, ())}):
        note = _make("note", type="pages")
        note.extend(_pages(leaves, names))
        el.append(note)
    return el


def _is_affix(el) -> bool:
    """A prefix or a suffix: printed with the hyphen it joins a word by, or said to be one."""
    name, told = _named(el[0]), el.find(f"{_T}sense/{_T}def")
    return name[:1] == "-" or name[-1:] == "-" or (
        told is not None and bool(_AFFIX.match(plain(told))))


def _tongue(el) -> str:
    """The language a word is filed under, by its code; of several, `mul`."""
    has = {o.get(XML_LANG) or "und" for o in el.iter(_T + "orth")}
    return has.pop() if len(has) == 1 else "mul"


def lexicon_parts(doc, said: dict[str, list[str]], names: dict[str, str],
                  limit: int = LIMIT) -> list[Part]:
    """The lexicon as the site has it: a language each, a letter where one has many words, a
    word with its spellings and forms under it. The prefixes and suffixes of such a language
    stand together after its letters, which the site's do not. A new file at a letter once
    one has grown to `limit`, and after the book's main language."""
    lexicon = next((d for d in doc.iterfind(f"{_T}text/{_T}back/{_T}div")
                    if d.get("type") == "lexicon"), None)
    if lexicon is None:
        return []
    entries = {e.get(XML_ID): e for e in lexicon.iterfind(_T + "entry")}
    tongues: dict[str, list] = {}
    filed = _filed(entries)
    for ident in entries:
        if ident in filed:
            tongues.setdefault(_tongue(entries[ident]), []).append(ident)
    order = [*langs.LANGS]
    order.sort(key=lambda c: (c == "und", c == "mul"))
    files: list[list[tuple[str, str, list]]] = [[]]
    size = 0
    for lang in sorted(tongues, key=lambda c: order.index(c) if c in order else -1):
        letters: dict[str, list] = {}
        long = len(tongues[lang]) >= _BY_LETTER
        for ident in sorted(tongues[lang], key=lambda i: long and _is_affix(entries[i])):
            first = "" if not long else AFFIXES if _is_affix(entries[ident]) else (
                _key(_named(entries[ident][0]))[0][:1].upper() or "–")
            letters.setdefault(first, []).append(
                _worded(entries, ident, filed[ident], said, names))
        for letter, els in letters.items():
            more = sum(len(etree.tostring(e)) for e in els)
            first_lang = files[0] and files[0][0][0]
            if files[-1] and (size + more > limit or (
                    files[0][0][1] and files[-1][-1][0] == first_lang != lang)):
                files.append([])
                size = 0
            files[-1].append((lang, letter, els))
            size += more
    name = plain(lexicon.find(_T + "head"))
    out = []
    for n, blocks in enumerate(files, 1):
        title = name
        if one := len(files) > 1 and blocks[0][1] and blocks[0][0] == files[0][0][0]:
            has = [letter for _, letter, _ in blocks if letter != AFFIXES]
            span = ", ".join(filter(None, (
                "–".join(dict.fromkeys((has[0], has[-1]))) if has else "",
                AFFIXES.lower() if blocks[-1][1] == AFFIXES else "")))
            title += f": {langs.name(blocks[0][0])}, {span}"
        elif len(files) > 1:
            title += ": other languages" if n > 1 else ""
        div = _make("div", type="lexicon", id="lexicon" if n == 1 else f"lexicon-{n}")
        div.append(_make("head", title))
        if n == 1:
            div.append(_make("p", READINGS))
        into, last = div, None
        for lang, letter, els in blocks:
            if lang != last and not one:
                into = _make("div", type="language")
                into.append(_make("head", langs.name(lang)))
                div.append(into)
            last = lang
            home = into
            if letter:
                home = _make("div", type="letter")
                home.append(_make("head", letter))
                into.append(home)
            home.extend(els)
        out.append(Part(f"lexicon-{n}.xhtml", title, div, "lexicon"))
    return out


def place_index(doc, said: dict[str, list[str]], names: dict[str, str]) -> Part | None:
    """Every place the book names, under every spelling it gives it, in place of the
    atlas."""
    rows, named = [], []
    for box in doc.iterfind(f"{_T}standOff/{_T}listPlace"):
        for el in box if box.get("type") in GEO else ():
            ident = el.get(XML_ID)
            if not said.get(ident):
                continue                    # here only for what is within it
            name = _named(el)
            item = _make("item")
            item.append(_make("ref", name, target=f"#{ident}"))
            item[0].tail = ", "
            named.append((item[0], ident))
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
    _apart(named)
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
