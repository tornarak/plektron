"""A book's English beside its own words, in the joined TEI (`tei_book`).

**Where it stands.** In every block with a translation (`translation.key` says which), after
the block's own words: a `<seg type="translation" xml:lang="en" resp="#llm">`, one for each
paragraph the English is set in. So a reader of the file can take either language, or both
(`one`). A heading's is the Contents' own (`title_en`); a commentary note's opener and the
commentary's heading are the numbers they print, in a fixed English frame, at `#mz`.

**A paragraph the page turn cut is one in both languages** (`English.join`): an
`<anchor type="turn">` in the English says where, naming the leaf, since the page's mark
itself stands in the book's own words.

**The short notes** go in with it: a translator's (`⟦Tr. …⟧`) where it stands in the English,
the editor's own (`editorial`) in the English or, for words of the print, at the block's end.
A draft of the editor's is left out, as an unratified annotation is.
"""
from __future__ import annotations

import copy
import re
import unicodedata
from pathlib import Path

from lxml import etree

from . import editorial, english_text
from . import translation as T
from .ns import TEI_NS, XML_ID, XML_LANG
from .tei_html import _only_label, _prose_outside_foreign
from .tei_text import TRANSLATION, UNTRANSLATED, is_translation

_T = f"{{{TEI_NS}}}"

def _name(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _make(tag: str, text: str = "", **attrs):
    el = etree.Element(_T + tag, nsmap={None: TEI_NS})
    el.text = text or None
    for k, v in attrs.items():
        if v:
            el.set(XML_ID if k == "id" else XML_LANG if k == "lang" else k, v)
    return el


def _say(into, text: str | None) -> None:
    if not text:
        return
    if len(into):
        into[-1].tail = (into[-1].tail or "") + text
    else:
        into.text = (into.text or "") + text


def _seg(resp: str, text: str = ""):
    return _make("seg", text, type=TRANSLATION, lang="en", resp=resp)


def translated(el) -> list:
    """A block's English, its own and not a nested block's."""
    return [k for k in el if is_translation(k)]


class English:
    """The English of a book's blocks, held beside them until the pages are joined."""

    def __init__(self, root: Path, problems: list[dict]):
        from .layout import native_langs
        from .marks import stem
        self.root, self.problems = Path(root), problems
        self.kept = T.has_store(self.root)
        self.native = native_langs(self.root)
        self.stem = lambda f: stem(f, self.root)
        self.of: dict = {}          # block → its segs
        self.on: dict = {}          # block → the editor's notes on its own words
        #: `(note, its words)`: said once the book knows what it has a record of.
        self.words: list[tuple] = []
        self.count = 0
        self._units: dict[str, set[str]] = {}

    # -- a page ------------------------------------------------------------------------

    def read(self, ref: str, body) -> None:
        """Take up the English of one page's blocks, its references already aimed."""
        said = T.lookup(self.root, ref) or {}
        notes = {src: [n for n in ns if n.status == "ratified"]
                 for src, ns in editorial.of_page(self.root, ref).items()}
        if not (self.kept or notes):
            return
        for el in T.blocks_of(body):
            src = T.key(el)
            if not src:
                continue
            mine, en = notes.pop(src, []), said.get(src)
            if en:
                gone = editorial.unplaced(mine, en)
                self.of[el] = self._segs(el, editorial.lay(
                    en, [n for n in mine if n.after not in gone]))
                self.count += 1
                mine = [n for n in mine if n.after in gone]
            elif self.kept and src in self._wanted(ref):
                el.set("rend", f"{el.get('rend') or ''} {UNTRANSLATED}".strip())
                self.problems.append({"page": ref, "what": T.source_text(el)[:40],
                                      "why": "it has no English"})
            if mine:
                self.on[el] = [self._note("editorial", n.after, n.text) for n in mine]

    def _wanted(self, ref: str) -> set[str]:
        """What of the page is to be translated, by the English step's own test: a line
        that is all native form has nothing to."""
        if ref not in self._units:
            self._units = {ref: {u["src"] for u in T.units(self.root, ref)}}
        return self._units[ref]

    def _segs(self, el, en: str) -> list:
        forms = T.forms_of(el, self.native, self.stem, lambda f: T.plain(f, self.root))
        left = T.mentions(el)
        aims = {r.get("n"): r.get("target") for r in el.iter(_T + "ref")
                if r.get("type") == "note" and r.get("target")}
        out = []
        for para in T.paragraphs(en, T.kind(el)):
            seg = _seg(T.RESP)
            for p in english_text.pieces(para, forms, left):
                self._put(seg, p, aims)
            out.append(seg)
        return out

    def _put(self, seg, p: english_text.Piece, aims: dict[str, str]) -> None:
        if p.kind == "text":
            _say(seg, p.text)
        elif p.kind == "break":
            seg.append(_make("lb"))
        elif p.kind == "ref":
            seg.append(_make("ref", p.text, type="note", n=p.of, target=aims.get(p.of)))
        elif p.kind == "form":
            seg.append(_make("foreign", p.text, lang=p.of, resp=T.RESP))
        elif p.kind == "name":
            rs = _make("rs", ref=p.of["ref"], resp=p.of["resp"])
            for q in p.within:
                self._put(rs, q, aims)
            seg.append(rs)
        else:
            seg.append(self._note({"Tr.": "translator"}.get(p.kind, "editorial"), p.of, p.text))

    def _note(self, kind: str, lemma: str, words: str):
        note = _make("note", type=kind, lang="en", resp="#ed" if kind == "editorial" else T.RESP)
        if lemma:
            note.append(_make("q", lemma))
            note[-1].tail = " "
        self.words.append((note, words))
        return note

    # -- the page turn -----------------------------------------------------------------

    def join(self, a, b, leaf: str = "") -> None:
        """`b`, the next page's half of a block, is joined onto `a`."""
        first, rest = self.of.get(a), self.of.pop(b, None)
        if rest:
            if first:
                if leaf:
                    first[-1].append(_make("anchor", type="turn", corresp=f"#{leaf}"))
                _say(first[-1], " " + (rest[0].text or ""))
                first[-1].extend(list(rest[0]))
                first += rest[1:]
            else:
                self.of[a] = rest
        if b in self.on:
            self.on.setdefault(a, []).extend(self.on.pop(b))

    # -- the whole book ----------------------------------------------------------------

    def names(self) -> dict[str, str]:
        """`{entity: ""}`: what the notes link."""
        from .entities import WIKILINK
        return {i: "" for _, words in self.words for i in WIKILINK.findall(words)}

    def lay(self, text, toc: list[dict], lang: str) -> None:
        """Set it all into the joined text, and the English of its headings."""
        for el, segs in self.of.items():
            label = _only_label(el) if _name(el) == "p" else None
            (el if label is None else label).extend(segs)
        for el, notes in self.on.items():
            if (table := _table_of(el)) is None:
                el.extend(notes)
                continue
            for note in reversed(notes):
                table.addnext(note)
        if self.kept:
            _headings(text, self.root, toc, lang)

    def fill(self, turn) -> None:
        """Say each note's words. `turn` sets the editor's markup as TEI, in a list of
        `<p>`; a short note is one."""
        for note, words in self.words:
            for p in turn(words):
                _say(note, p.text)
                note.extend(list(p))


def _table_of(el):
    """The table an editor's note on this block goes under: the one it is a cell of, or the
    one its last words bring in (`in the following manner: —`)."""
    if _name(el) == "cell":
        return next(el.iterancestors(_T + "table"), None)
    after = el.getnext()
    while after is not None and _name(after) in ("", "pb"):
        after = after.getnext()
    if after is not None and _name(after) == "table" \
            and re.search(r":\s*[—–-]?\s*$", "".join(el.itertext())):
        return after
    return None


# ----------------------------------------------------------------------- the headings

#: What may stand between two lines of one heading: the *Materials* set the native text
#: there, and it is not transcribed.
_BETWEEN = ("pb", "gap", "figure", "table")


def _words(el) -> list[str]:
    return "".join(el.itertext()).split()


def _letters(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if c.isalpha())


def _heads(div) -> list:
    """The lines of a division's heading: its `<head>`s, and the label of a paragraph that
    is nothing else, which a line set below the native text is."""
    out = []
    for k in div:
        only = _only_label(k) if _name(k) == "p" else None
        if _name(k) == "head":
            out.append(k)
        elif only is not None and only.get("type") != "notes":
            out.append(only)
        elif _name(k) not in _BETWEEN:
            break
    return out


def _headings(text, root: Path, toc: list[dict], lang: str) -> None:
    """The Contents' English on the headings it is of: on the line in the book's prose, or,
    where the print has only a number or a native title, on the last. A line `rulings/band`
    rules a heading is a block with English of its own."""
    from . import chapters
    said = {r["toc_id"] or r["id"]: r for r in chapters.declared(root)}
    said |= {e["id"]: chapters.shown(e, lang) for e in toc if e.get("id")}
    for div in text.iter(_T + "div"):
        heads, e = _heads(div), said.get(div.get(XML_ID) or "") or {}
        title = e.get("title_en") or ("Contents" if div.get("type") == "contents" else "")
        bare = [h for h in heads if _prose_outside_foreign(h) and not translated(h)]
        if not title or not heads or (not bare and any(map(translated, heads))):
            continue
        if any(" ".join(_words(h)) == title for h in heads):
            continue                        # supplied, and in English already
        if any(_letters("".join(h.itertext())) == _letters(e.get("title") or "")
               and not _prose_outside_foreign(h) for h in heads):
            continue                        # a native name, and nothing else
        number = f"{e['number']}." if e.get("number") else ""
        apart = any(" ".join(_words(h)) == number for h in heads)
        (bare or heads)[-1].append(_seg(T.RESP, title if apart or not number
                                        else f"{number} {title}"))
    for item in text.iterfind(f".//{_T}div[@type='contents']//{_T}item"):
        at = item.find(_T + "ref")
        e = said.get((at.get("target") or "")[1:]) if at is not None else None
        if e and e.get("title_en"):
            at.append(_seg(T.RESP, chapters.titles(e, lang)[1]))
    for label in text.iter(_T + "label"):
        if words := english_text.label(label):
            label.append(_seg("#mz", words))


# ----------------------------------------------------------- the book in one text, or two


def one(doc, keep: str):
    """A copy of the joined book for a reader of `keep`: `en`, its English; its own
    language, `ru`; or `ru-en`, which holds both."""
    doc = copy.deepcopy(doc)
    text = doc.find(f"{_T}text")
    if keep == "en":
        _english(text)
    elif "-" in keep:
        _both(text)
    else:
        _own(text)
    return doc


def _own(text) -> None:
    """The book's words. The editor's notes stay, and a translator's go with the English."""
    for el in list(text.iter(_T + "seg")):
        if is_translation(el):
            for note in list(el.iter(_T + "note")):
                if note.get("type") == "editorial":
                    note.tail = None
                    el.getparent().append(note)
            _remove(el)
    for el in _untranslated(text):
        left = [w for w in el.get("rend").split() if w != UNTRANSLATED]
        el.attrib.pop("rend")
        if left:
            el.set("rend", " ".join(left))


def _both(text) -> None:
    """The two together, each number said once: a commentary note's opener is the first
    words of its English, and the Contents' numbers are the book's own."""
    for label in list(text.iter(_T + "label")):
        for seg in translated(label):
            up = label.getparent()
            segs = translated(up)
            if up.get("type") == "commentary":
                label.remove(seg) if not seg.tail else _remove(seg)
                if segs:
                    segs[0].text = f"{seg.text} {segs[0].text or ''}"
    for ref in text.iterfind(f".//{_T}div[@type='contents']//{_T}ref"):
        number = re.match(r"\S+\.\s", ref.text or "")
        for seg in translated(ref) if number else ():
            seg.text = (seg.text or "").removeprefix(number[0])


def _english(text) -> None:
    own = text.get(XML_LANG)
    unsaid = _untranslated(text)
    for el in unsaid:
        el.set(XML_LANG, own)
    for div in text.iter(_T + "div"):
        heads = _heads(div)
        # The title in the Contents is of all the lines the print sets it on.
        last = next((h for h in reversed(heads) if translated(h)), None)
        if last is not None:
            for h in heads:
                if h is not last and _prose_outside_foreign(h) and not translated(h) and (
                        h not in unsaid and h.getparent() not in unsaid):
                    for r in [r for r in h.iter(_T + "ref") if r.get("type") == "note"]:
                        r.tail = None
                        last.append(r)
                    _remove(h if _name(h) == "head" else h.getparent())
    for el in [e for e in text.iter(etree.Element) if any(map(is_translation, e))]:
        _in_english(el)
    text.set(XML_LANG, "en")


def _untranslated(text) -> list:
    return [e for e in text.iter(etree.Element)
            if UNTRANSLATED in (e.get("rend") or "").split()]


def _remove(el) -> None:
    from .tei_book import remove
    remove(el)


#: What stands in a paragraph's own words and is no part of them: the page's mark, and a
#: picture or a passage left out that the page turn set between its halves.
_STANDS = ("pb", "figure", "gap")


def _in_english(el) -> None:
    """Set a block's English in place of its own words. What is not words stays: each page
    mark at its turn, a picture where it stood, and a footnote's mark the English lost. A
    misprint of a native word stays with the word, where the English has it."""
    segs = translated(el)
    if _name(el) == "head":
        for seg in segs:
            el.remove(seg)
        keep, words = not _prose_outside_foreign(el), "".join(el.itertext())
        if keep:                            # a number, or a native title: the English after it
            _say(el, "" if words.endswith(" ") else " ")
            if any(c.isalpha() for c in words):
                el.append(_make("lb"))
            for seg in segs:
                _say(el, seg.text)
                el.extend(list(seg))
            return
        el.extend(segs)
    own = [k for k in el if k not in segs]
    stands = [s for k in own for s in ([k] if _name(k) in _STANDS else
                                       [d for d in k.iter(etree.Element) if _name(d) in _STANDS
                                        and _name(d.getparent()) not in _STANDS])]
    label = own[0] if own and _name(own[0]) == "label" and (
        translated(own[0]) or not _prose_outside_foreign(own[0])) else None
    notes = [k for k in own if _name(k) == "note"]
    fixes = [c for k in own for c in k.iter(_T + "choice")]
    lost = [r for k in own for r in k.iter(_T + "ref") if r.get("type") == "note"
            and next(r.iterancestors(_T + "sic"), None) is None
            and not any(r.get("n") == s.get("n") for seg in segs for s in seg.iter(_T + "ref"))]
    for k in own:
        el.remove(k)
    for seg in segs:
        el.remove(seg)
    el.text = None
    for c in fixes:
        _with_misprint(c, segs)
    turns = {a.get("corresp"): a for seg in segs for a in seg.iter(_T + "anchor")
             if a.get("type") == "turn"}
    # What follows a page's mark is at the head of that page; a leaf the paragraph runs past,
    # a plate's, goes where the next mark goes.
    waiting, at = [], None
    for s in stands:
        turn = turns.get(f"#{s.get(XML_ID)}") if _name(s) == "pb" else None
        if at is not None and not waiting and _name(s) != "pb":
            s.tail, at.tail = at.tail, None
            at.addnext(s)
            at = s
            continue
        waiting.append(s)
        if turn is not None:
            for w in waiting:
                w.tail = None
                turn.addprevious(w)
            s.tail, turn.tail = turn.tail, None
            turn.getparent().remove(turn)
            waiting, at = [], s
    for w in waiting:
        if at is not None:
            w.tail, at.tail = at.tail, None
            at.addnext(w)
        else:
            w.tail, segs[0].text = segs[0].text, None
            segs[0].insert(0, w)
        at = w
    for r in lost:
        r.tail = None
        segs[-1].append(r)
    for n in notes:
        n.tail = None
        segs[-1].append(n)
    if label is not None:
        label.tail = " "
        el.append(label)
    up, at = el.getparent(), el
    for i, seg in enumerate(segs):
        into = el
        if i and _name(el) == "p":
            into = _make("p")
            into.tail, at.tail = at.tail, "\n"
            up.insert(up.index(at) + 1, into)
            at = into
        elif i:
            into.append(_make("lb"))
        _say(into, seg.text)
        into.extend(list(seg))


def _with_misprint(choice, segs: list) -> None:
    """The misprint's note onto the native word it corrects, where the English has it."""
    corr = choice.find(_T + "corr")
    word = corr.find(f".//{_T}foreign") if corr is not None else None
    said = "".join(word.itertext()) if word is not None else ""
    for seg in segs:
        for f in seg.iter(_T + "foreign"):
            now = "".join(f.itertext())
            if now and said.startswith(now) and next(
                    f.iterancestors(_T + "choice"), None) is None:
                fix = _make("choice")
                fix.append(copy.deepcopy(choice.find(_T + "sic")))
                fix.append(_make("corr", resp=corr.get("resp")))
                for k in fix:
                    k.tail = None
                fix.tail, f.tail = f.tail, None
                f.getparent().replace(f, fix)
                fix[-1].append(f)
                return
