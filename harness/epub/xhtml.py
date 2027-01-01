"""The joined book's TEI as an EPUB's pages: cut into parts, then each part set as XHTML.

**An element with no rule here is refused by name** (`Unknown`), and so is a link to an id
no part holds: text is never dropped in silence and no link is written that does not land.

What the page is made of follows the reading view's (`tei_html.Renderer`), without its
scripts. What this module writes of its own (a note's number, a way back, a scan's printed
page) is marked `class="made"`; every other word is the TEI's.

A rule takes the page being set and the element, and answers with markup.
"""
from __future__ import annotations

import copy
import hashlib
import re
import textwrap
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from html import escape
from urllib.parse import urlsplit

from lxml import etree

from .. import langs, targets
from ..ns import TEI_NS, XML_ID, XML_LANG
from ..picture_names import ALT
from ..tei_text import UNTRANSLATED, is_translation

_T = f"{{{TEI_NS}}}"
XHTML = "http://www.w3.org/1999/xhtml"
OPS = "http://www.idpf.org/2007/ops"
CSS = "epub.css"

#: The text of a reference an editor's essay makes by scan: `2-003`.
_SCAN = re.compile(r"\d-\d{3}")
_ROLES = {"chapter": ' epub:type="chapter" role="doc-chapter"',
          "introduction": ' epub:type="introduction" role="doc-introduction"'}


class Unknown(ValueError):
    """Something the converter has no rule for, and where it stands."""

    def __init__(self, what: str, el=None):
        at = next((a.get(XML_ID) for a in [el, *el.iterancestors()] if a.get(XML_ID)),
                  "") if el is not None else ""
        super().__init__(f"{what}, at {at}" if at else what)


class Known(dict):
    """What the book holds of one kind, which refuses by name what it does not hold."""

    def __init__(self, what: str, held=()):
        super().__init__(held)
        self.what = what

    def __missing__(self, key):
        raise Unknown(f"no {self.what} in the book is {key}")


@dataclass
class Part:
    """One file of the EPUB. `el` is still TEI."""

    name: str
    title: str
    el: etree._Element
    kind: str
    #: The language it is written in, where that is not the book's: the edition's own pages.
    lang: str = ""


def name_of(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _kids(el) -> Iterator:
    return (k for k in el if isinstance(k.tag, str))


# ------------------------------------------------------------------------- the parts


def split(doc) -> list[Part]:
    """A part for each division of the front and the body, and the back's annotations.
    Changes `doc`: a leaf's mark loose between two divisions goes to the head of the
    second, since a reference may point at it."""
    text = doc.find(f"{_T}text")
    front, body, back = (text.find(_T + n) for n in ("front", "body", "back"))
    parts, loose = [], []
    for home in (front, body):
        for el in list(_kids(home)) if home is not None else []:
            if name_of(el) == "pb":
                loose.append(el)
            elif name_of(el) == "div":
                for at, pb in enumerate(loose):
                    pb.tail = None
                    el.insert(at, pb)
                loose = []
                parts.append(_part(el))
            else:
                raise Unknown(f"<{name_of(el)}> outside every division of the "
                              f"{name_of(home)}", el)
    if loose and parts:
        parts[-1].el.extend(loose)
    if back is not None:
        for box in _kids(back):
            if box.get("type") == "annotations":      # each notice and supplement a page
                head, *notes = _kids(box)
                if stray := [k for k in notes if name_of(k) != "div"]:
                    raise Unknown(f"<{name_of(stray[0])}> outside every annotation", stray[0])
                if name_of(head) != "head":
                    raise Unknown(f"<{name_of(head)}> where the annotations' heading is", head)
                for note in notes:
                    curl(note)
                parts += map(_part, notes)
            elif box.get("type") != "lexicon":        # `back.lexicon_parts` cuts that
                raise Unknown(f"no rule for back matter of the type {box.get('type')}", box)
    names = [p.name for p in parts]
    for p in parts:             # a number two parts of the book both have: by its id
        if p.kind == "chapter" and names.count(p.name) > 1:
            p.name = file_name(p.el.get(XML_ID))
    names = [p.name for p in parts]
    if twice := {n for n in names if names.count(n) > 1}:
        raise ValueError(f"two parts of the book would be {', '.join(sorted(twice))}")
    return parts


#: What a quotation opens after, besides a space or nothing.
_BEFORE_QUOTE = "([{—–/“‘"
#: What stands inside a line; anything else begins one.
_IN_LINE = {"hi", "ref", "rs", "name", "persName", "placeName", "title", "q", "emph", "foreign",
            "seg", "term", "lb", "date", "num"}


def curl(el) -> None:
    """The editor's essays are keyed with straight quotation marks, and the book is printed
    with curly ones: theirs are set as the book's. A word in another language is left as it
    is, since an apostrophe may be a letter there."""
    last = ""

    def turned(text: str | None, ours: bool) -> str | None:
        nonlocal last
        out = []
        for c in text or "":
            if ours and c in "\"'":
                opens = not last or last.isspace() or last in _BEFORE_QUOTE
                c = ("“" if opens else "”") if c == '"' else ("‘" if opens else "’")
            out.append(c)
            last = c
        return "".join(out) or text

    def walk(e, ours: bool) -> None:
        nonlocal last
        if name_of(e) not in _IN_LINE:
            last = ""
        mine = ours and name_of(e) != "foreign" and (e.get(XML_LANG) or "en") == "en"
        e.text = turned(e.text, mine)
        for k in e:
            if isinstance(k.tag, str):
                walk(k, mine)
                if name_of(k) not in _IN_LINE:
                    last = ""
            k.tail = turned(k.tail, mine)

    walk(el, True)


def file_name(ident: str) -> str:
    """`front.alphabet` → `front.alphabet.xhtml`: lowercase, for `addresses.SAFE`."""
    return re.sub(r"[^a-z0-9._-]", "-", ident.lower()) + ".xhtml"


def _part(div) -> Part:
    kind, head = div.get("type") or "", div.find(_T + "head")
    ident = (f"ch-{div.get('n')}" if kind == "chapter" and div.get("n")
             else div.get(XML_ID) or kind)
    title = " ".join(plain(head).split()) if head is not None else kind.capitalize()
    return Part(file_name(ident), title, div, kind)


def plain(el) -> str:
    """An element's words with no note marks, and of a misprint the correction. A
    heading's English goes after it."""
    def walk(e) -> Iterator[str]:
        yield (" / " if is_translation(e) else "") + (e.text or "")
        for k in e:
            if name_of(k) and name_of(k) not in ("sic", "note", "figure", "desc") and not (
                    name_of(k) == "ref" and k.get("type") == "note"):
                yield from walk(k)
            yield k.tail or ""
    return "".join(walk(el))


def leaf_names(doc) -> dict[str, str]:
    """`{leaf: what a reader calls it}`: the number it prints, `16`; for one that prints
    none its plate, `plate XV`; else `after p. 38`, or `front matter` before any number."""
    plates: dict[str, list[str]] = {}
    for fig in doc.iter(_T + "figure"):
        if fig.get("type") == "plate" and fig.get("n"):
            leaf = next((k.get(XML_ID)[4:].rpartition("-")[0]
                         for k in fig.iterchildren(_T + "figure")
                         if (k.get(XML_ID) or "").startswith("fig-")), "")
            plates.setdefault(leaf, []).append(fig.get("n"))
    out, last = Known("leaf"), ""
    for pb in doc.iter(_T + "pb"):
        leaf = (pb.get(XML_ID) or "").removeprefix("leaf-")
        last = pb.get("n") or last
        out[leaf] = (pb.get("n")
                     or (f"plate {', '.join(plates[leaf])}" if leaf in plates else "")
                     or (f"after p. {last}" if last else "front matter"))
    return out


def called(name: str) -> str:
    """A leaf's name in a sentence: `p. 16`, `plate XV`."""
    return name if " " in name else f"p. {name}"


class Places:
    """Which file holds each id, made once every part is cut. **Gives each footnote mark an
    id**, so that its note can link back."""

    def __init__(self, parts: list[Part], doc):
        self.lang = doc.find(f"{_T}text").get(XML_LANG) or "en"
        self.names = leaf_names(doc)
        self.marks: dict[str, list[str]] = {}
        self._file: dict[str, str] = {}
        self.files = {part.name for part in parts}
        #: What a link to an entry is classed: by the kind of thing, or as a word.
        self.classes: dict[str, str] = {}
        for part in parts:
            for ref in part.el.iter(_T + "ref"):
                note = (ref.get("target") or "")[1:]
                if (ref.get("type") == "note" and note
                        and next(ref.iterancestors(_T + "sic"), None) is None):
                    marks = self.marks.setdefault(note, [])
                    mark = f"mark-{note}" + (f".{len(marks) + 1}" if marks else "")
                    ref.set(XML_ID, mark)
                    marks.append(mark)
            for el in part.el.iter(etree.Element):
                if el.get(XML_ID):
                    self._file[el.get(XML_ID)] = part.name
            for el in _kids(part.el) if part.kind in ("entities", "lexicon") else ():
                if ident := el.get(XML_ID):
                    self.classes[ident] = ("word" if part.kind == "lexicon"
                                           else f"ent {ident.partition('.')[0]}")

    def __contains__(self, target: str) -> bool:
        return target.removeprefix("#") in self._file

    def href(self, target: str, here: str) -> str:
        """`#chXII.3` from the file `here`: `ch-xii.xhtml#chXII.3`. A web address as it is."""
        if not target.startswith("#"):
            return target
        ident = target[1:]
        if ident not in self._file:
            raise Unknown(f"nothing in the book is {ident}, which {here} points at")
        file = self._file[ident]
        return target if file == here else f"{file}{target}"


# ----------------------------------------------------------------------- one page set


class Page:
    """A part being set: where it is, and what waits for a place of its own."""

    def __init__(self, part: Part, places: Places):
        self.part, self.places = part, places
        #: Inside a link, or a misprint's printed reading: nothing in it links.
        self.flat = False
        #: The marks of lettered notes met inside a link, which stand after it.
        self.after: list[str] | None = None
        #: Inside a heading, where a name and a word link nowhere.
        self.in_head = False
        #: Blocks found inside a paragraph, which HTML cannot hold: set after it.
        self.held: list[str] | None = None
        #: The lettered notes: misprints, and lines the print transposes.
        self.lettered: list[str] = []
        #: `{segment id: the one read in its place}`.
        self.swaps: dict[str, object] = {}
        ids = Known("line", ((el.get(XML_ID), el) for el in part.el.iter(_T + "seg")
                             if el.get(XML_ID)))
        for t in part.el.iter(_T + "transpose"):
            pair = [ids[p.get("target")[1:]] for p in _kids(t)]
            if len(pair) == 2:
                a, b = pair
                self.swaps |= {a.get(XML_ID): b, b.get(XML_ID): a}

    def set(self, el) -> str:
        rule = RULES.get(name_of(el))
        if rule is None:
            raise Unknown(f"no rule for <{name_of(el)}>", el)
        return rule(self, el)

    def inline(self, el) -> str:
        """An element's words and what its children are set as. A comment is a question to
        whoever works on the page, and is not the reader's."""
        out = [made("[Not translated] ") * (UNTRANSLATED in (el.get("rend") or "").split()),
               escape(el.text or "", quote=False)]
        for k in el:
            if isinstance(k.tag, str):
                out.append(self.set(k))
            out.append(escape(k.tail or "", quote=False))
        return "".join(out)

    def within(self, el, **state) -> str:
        """`inline`, with this page's state changed for as long as it takes."""
        was = {k: getattr(self, k) for k in state}
        for k, v in state.items():
            setattr(self, k, v)
        try:
            return self.inline(el)
        finally:
            for k, v in was.items():
                setattr(self, k, v)

    def holding(self, tag: str, el, attrs: str) -> str:
        """A `<p>` or heading, and after it the blocks that stood inside it."""
        held: list[str] = []
        body = self.within(el, held=held, in_head=self.in_head or tag != "p")
        if tag == "p" and held and not _WORDS.search(re.sub(r"<[^>]*>", "", body)):
            return body + "".join(held)
        return f"<{tag}{attrs}>{body}</{tag}>" + "".join(held)

    def block(self, html: str) -> str:
        """A block, here or, inside a paragraph, after it."""
        if self.held is None:
            return html
        self.held.append(html)
        return ""

    def link(self, el, target: str, cls: str, body: str = "", more: str = "") -> str:
        """`el` as a link, its own words in it unless `body` is given, and after it the
        marks of any misprint in them."""
        after: list[str] = []
        body = body or self.within(el, flat=True, after=after)
        href = escape(self.places.href(target, self.part.name))
        return f'<a{attrs(el, cls)}{more} href="{href}">{body}</a>{"".join(after)}'

    def level(self, el) -> int:
        """The rank of a heading standing in `el`: how many headed divisions of this page
        hold it."""
        n = 0
        for d in el.iterancestors(_T + "div"):
            n += d.find(_T + "head") is not None
            if d is self.part.el:
                break
        return min(max(n, 1), 6)

    def letter(self, body: Callable[[str], str]) -> str:
        """A lettered note of the edition's at the page's foot, and the mark for it. The
        book numbers its own, and one of these must never be taken for Bogoras's. Inside a
        link the mark waits for its end; what a misprint prints has no notes."""
        if self.flat and self.after is None:
            return ""
        i, n = len(self.lettered), ""
        while i >= 0:
            i, n = i // 26 - 1, chr(97 + i % 26) + n
        self.lettered.append(
            f'<aside epub:type="footnote" role="doc-footnote" class="note" id="misprint-{n}">'
            f'<p><span class="made">{n}. </span>{body(n)} '
            f'{back([f"#misprint-mark-{n}"])}</p></aside>')
        mark = (f'<sup class="made"><a epub:type="noteref" role="doc-noteref" '
                f'id="misprint-mark-{n}" href="#misprint-{n}">{n}</a></sup>')
        if self.after is None:
            return mark
        self.after.append(mark)
        return ""


_WORDS = re.compile(r"\S")


#: A language's code to BCP 47, which takes the one of two letters where there is one.
_TAGS = {"ipk": "ik"}


def attrs(el, cls: str = "") -> str:
    """An element's `id`, class and language."""
    out = f' id="{escape(el.get(XML_ID))}"' if el.get(XML_ID) else ""
    if cls := " ".join(cls.split()):
        out += f' class="{cls}"'
    if lang := _TAGS.get(el.get(XML_LANG), el.get(XML_LANG)):
        out += f' lang="{escape(lang)}" xml:lang="{escape(lang)}"'
    return out


def back(hrefs: list[str]) -> str:
    """The ways back from a note, one for each of its marks."""
    many = len(hrefs) > 1
    return " ".join(
        f'<a class="made back" epub:type="backlink" role="doc-backlink" href="{escape(h)}" '
        f'aria-label="Back to the text{f", mark {i} of {len(hrefs)}" if many else ""}">↑</a>'
        for i, h in enumerate(hrefs, 1))


def render(part: Part, places: Places) -> etree._Element:
    """The part as an XHTML document."""
    page = Page(part, places)
    body = page.set(part.el)
    foot = f'<section class="misprints">{"".join(page.lettered)}</section>' * bool(
        page.lettered)
    return etree.fromstring(
        f'<html xmlns="{XHTML}" xmlns:epub="{OPS}" lang="{part.lang or places.lang}" '
        f'xml:lang="{part.lang or places.lang}"><head><title>{escape(part.title)}</title>'
        f'<link rel="stylesheet" type="text/css" href="{CSS}"/></head>'
        f"<body>{body}{foot}</body></html>")


# -------------------------------------------------------------------- inside a line


def _through(page: Page, el) -> str:
    return page.inline(el)


def _nothing(page: Page, el) -> str:
    return ""


def _span(cls: str) -> Callable:
    return lambda page, el: f"<span{attrs(el, cls)}>{page.inline(el)}</span>"


def _holds_a_link(el) -> bool:
    """Is there a footnote's mark or a reference in `el`, which a link round it would cost? A
    misprint's mark is none: it stands after the link (`Page.letter`)."""
    return any(k is not el and k.get("target") for k in el.iter(_T + "ref"))


def _named(page: Page, el) -> str:
    """A name. **The entity wins over the word inside it, and gives way to a footnote's
    mark**: no link stands inside a link. A misprint's mark stands after it."""
    ref = el.get("ref")
    if not ref or page.flat or page.in_head or _holds_a_link(el):
        return page.inline(el)
    return page.link(el, f"#{targets.entity_id(ref)}", f"ent {ref.partition(':')[0]}")


def _foreign(page: Page, el) -> str:
    word = el.get("corresp")
    if not word or page.flat or page.in_head or _holds_a_link(el):
        return f"<span{attrs(el)}>{page.inline(el)}</span>"
    return page.link(el, word, "word")


def _phrase(page: Page, el) -> str:
    """A phrase with an entry is one link, to that; its entry links its words. It gives way
    to a footnote's mark, and a misprint's stands after it."""
    to = el.get("corresp")
    if not to or page.flat or page.in_head or _holds_a_link(el):
        return page.inline(el)
    return page.link(el, to, "word")


def names_a_scan(ref) -> bool:
    """Is this reference's text the scan it points at, which no reader can look up? A
    range of pages, `1-103`, may be written as one, and points elsewhere."""
    said = "".join(ref.itertext()).strip()
    return bool(_SCAN.fullmatch(said)) and ref.get("target") == f"#leaf-{said}"


def _ref(page: Page, el) -> str:
    target = el.get("target")
    if names_a_scan(el):
        name = called(page.places.names[target.removeprefix("#leaf-")])
        shown = f'<span class="made">{escape(name)}</span>'
        return shown if page.flat else page.link(el, target, "xref", shown)
    if not target or page.flat:
        return page.inline(el)
    if el.get("type") == "note":
        return page.link(el, target, "noteref",
                         more=' epub:type="noteref" role="doc-noteref"')
    entry = page.places.classes.get(target.removeprefix("#"))
    return page.link(el, target, entry or (
        "xref" if target.startswith("#") or target in page.places.files else "ext"))


def _hi(page: Page, el) -> str:
    """A face the print sets, which is not emphasis."""
    body, rend = page.inline(el), set((el.get("rend") or "italic").split())
    for faces, tag in (({"smallcaps", "sc"}, 'span class="sc"'),
                       ({"spaced", "sp"}, 'span class="spaced"'),
                       ({"bold", "b"}, "b"), ({"italic", "i"}, "i")):
        if rend & faces:
            body = f"<{tag}>{body}</{tag.split()[0]}>"
    return body


def _choice(page: Page, el) -> str:
    """A misprint: the correction in the text, and what the page prints in a note."""
    sic, corr = el.find(_T + "sic"), el.find(_T + "corr")
    if sic is None or corr is None or len(list(_kids(el))) != 2:
        raise Unknown("a <choice> that is not a misprint and its correction", el)
    printed = page.within(sic, flat=True, after=None)
    said = f'<span class="made">Printed: </span><span class="sic">{printed}</span>'
    if _letters(sic) == _letters(corr):       # a stop or a quotation mark: show it both ways
        right = page.within(corr, flat=True, after=None)
        said += f'<span class="made"> Corrected: {right}</span>'
    return page.inline(corr) + page.letter(lambda _: said)


def _letters(el) -> str:
    """The letters of `el`, their marks with them, and none of its stops and spaces."""
    return "".join(c for c in plain(el) if unicodedata.category(c)[0] in "LMNS")


def _seg(page: Page, el) -> str:
    """A line the print sets the other way round with the next, in the reading order; or a
    block's translation."""
    if is_translation(el):
        return _translation(page, el)
    if el.get("type") == "page-no":                 # `contents.complete`'s
        return f'<span class="page-no">{page.inline(el)}</span>'
    other = page.swaps.get(el.get(XML_ID) or "")
    if other is None:
        return page.inline(el)
    first = next(s for s in page.part.el.iter(_T + "seg") if s is el or s is other) is el
    if not first:
        return page.inline(other)

    def opening(seg) -> str:
        return escape(" ".join(plain(seg).split()[:3]))
    return page.inline(other) + page.letter(
        lambda _: '<span class="made">The print sets these two lines the other way round: '
                  f"“{opening(el)} …” above “{opening(other)} …”</span>")


def _translation(page: Page, el) -> str:
    """The English of a block, a paragraph below it. A heading's stands in the heading."""
    if page.in_head or name_of(el.getparent()) == "ref":
        return f"<span{attrs(el, 'english')}>{page.inline(el)}</span>"
    held: list[str] = []
    body = page.within(el, held=held)
    return page.block(f"<p{attrs(el, 'english')}>{body}</p>{''.join(held)}")


def _lb(page: Page, el) -> str:
    """A line's end. One with a number is the count the print sets beside its prose, which
    ends no line here."""
    return "" if el.get("n") else "<br/>"


def _pb(page: Page, el) -> str:
    """A leaf's mark. One with a printed number is a page break to the reader app; the
    rest are only places a reference points at."""
    if n := el.get("n"):
        return (f'<span epub:type="pagebreak" role="doc-pagebreak"{attrs(el)} '
                f'aria-label="{escape(n)}"></span>')
    return f"<span{attrs(el)}></span>"


def _label(page: Page, el) -> str:
    """A heading the compositor ran into its paragraph, or an entry's own label."""
    cls = "runin" if name_of(el.getparent()) == "p" else "label"
    return f'<span class="{cls}">{page.within(el, in_head=True)}</span>'


# --------------------------------------------------------------------------- blocks


def _div(page: Page, el) -> str:
    role = _ROLES.get(page.part.kind, "") if el is page.part.el else ""
    return f"<section{role}{attrs(el, el.get('type') or '')}>{page.inline(el)}</section>"


def _head(page: Page, el) -> str:
    # The page's own heading, under the one the edition gives the part.
    under = any(h.get("type") == "supplied" for h in el.itersiblings(_T + "head", preceding=True))
    return page.holding(f"h{min(page.level(el) + under, 6)}", el, attrs(el))


def _only_label(p):
    """The label a paragraph is nothing but, pages' marks aside."""
    label = p.find(_T + "label")
    rest = [k for k in _kids(p) if k is not label and name_of(k) != "pb"]
    words = (p.text or "") + "".join(k.tail or "" for k in p)
    return label if label is not None and not rest and not words.strip() else None


def _p(page: Page, el) -> str:
    if (label := _only_label(el)) is not None:
        tag = f"h{min(page.level(el) + 1, 6)}"
        marks = "".join(page.set(k) for k in _kids(el) if k is not label)
        return marks + page.holding(tag, label, attrs(el, f"block {label.get('type') or ''}"))
    opens = next((k for k in _kids(el) if name_of(k) != "pb"), None)
    words = (el.text or "") + "".join(k.tail or "" for k in el[:el.index(opens)]) \
        if opens is not None else ""
    headed = opens is not None and name_of(opens) == "label" and not words.strip()
    return page.holding("p", el, attrs(el, f"{el.get('rend') or ''} {'headed' * headed}"))


#: Whose a short note in the text is, which it opens with.
_SHORT = {"translator": "Translator’s note: ", "editorial": "Editor’s note: "}


def _note(page: Page, el) -> str:
    """The book's own notes: a footnote, at its chapter's end, or one of the *Materials*'
    commentary, where the book sets it."""
    if el.get("type") in ("notice", "supplement"):
        return _annotation(page, el)
    if el.get("type") in _SHORT:
        if len(el) and name_of(el[0]) == "q" and (el[0].tail or "").startswith(" "):
            el = copy.deepcopy(el)
            el[0].tail = ":" + el[0].tail
        return page.block(f'<p{attrs(el, "inote")}>{made(_SHORT[el.get("type")])}'
                          f'{page.within(el, held=None)}</p>')
    if el.get("type") == "commentary":
        return page.holding("p", el, attrs(el, "commentary"))
    if el.get("place") != "bottom":
        raise Unknown(f"no rule for a <note> of the type {el.get('type')}", el)
    marks = [page.places.href(f"#{m}", page.part.name)
             for m in page.places.marks.get(el.get(XML_ID) or "", [])]
    leaf = page.places.names.get((el.get("corresp") or "").removeprefix("#leaf-"), "")
    n = ", ".join(x for x in (called(leaf) if leaf else "",
                              f"note {el.get('n')}" if el.get("n") else "") if x)
    # A reader app may show a "footnote" only when its mark is tapped, so one with no
    # mark is not called one.
    role = ' epub:type="footnote" role="doc-footnote"' * bool(marks)
    number = f'<span class="made n">{escape(n)}.</span> '
    if any(name_of(k) == "p" for k in _kids(el)) and not (el.text or "").strip():
        # A note a patch divides: its paragraphs, lists and tables, as they come.
        body = page.within(el, held=None).strip()
        opens = re.match(r"<p\b[^>]*>", body)
        body = (f"{opens[0]}{number}{body[opens.end():]}" if opens else
                f"<p>{number}</p>{body}")
        end = f" {back(marks)}" if marks else ""
        body = f"{body[:-4]}{end}</p>" if body.endswith("</p>") else body + f"<p>{end}</p>" * bool(end)
        return f'<aside{role}{attrs(el, "note")}>{body}</aside>'
    held: list[str] = []
    body = page.within(el, held=held)
    return (f'<aside{role}{attrs(el, "note")}><p>{number}'
            f'{body} {back(marks)}</p>{"".join(held)}</aside>')


def _gap(page: Page, el) -> str:
    """What the edition does not transcribe, said so where it stands."""
    n, unit = el.get("quantity") or "", el.get("unit") or "line"
    lines = f"{n} printed {unit}{'' if n == '1' else 's'}" if n else "Printed text"
    tag = "p" if page.held is None else "span"
    after = " " if tag == "span" and (el.tail or "")[:1].strip() else ""
    return (f'<{tag} class="gap made">[{escape(lines)} '
            f'{escape(el.get("reason") or "omitted")} here]</{tag}>{after}')


def picture_name(url: str) -> str:
    """The file a `<graphic>` is in the EPUB, by the last of its address:
    `…/fig/1-049/002.png` → `img/fig-1-049-002.jpg`. A long one, as an escaped Cyrillic
    title is, is cut and told apart by a hash: a filesystem takes 255 bytes of name. A piece
    of a picture (`#xywh=…`) has its place after the name."""
    at = urlsplit(url)
    stem = "-".join(at.path.rpartition(".")[0].split("/")[-3:]).lower()
    if at.fragment.startswith("xywh="):
        stem += "-" + at.fragment.removeprefix("xywh=").replace(",", "-")
    if len(stem) > 80:
        stem = f"{stem[:60]}-{hashlib.sha256(url.encode()).hexdigest()[:12]}"
    return "img/" + re.sub(r"[^a-z0-9_-]", "-", stem) + ".jpg"


def described(graphic) -> str:
    """What a picture shows, where somebody has said (`picture_text`)."""
    return next((k.text or "" for k in graphic.iterchildren(_T + "desc")
                 if k.get("type") == "alt"), "")


def _figure(page: Page, el) -> str:
    """A picture and its caption, or a plate and its pictures."""
    images, said, inner = [], [], []
    was, page.held = page.held, None
    caption = " ".join(" ".join(plain(k) for k in _kids(el)
                                if name_of(k) in ("head", "figDesc", "p")).split())
    # The caption is under it whole, and a screen reader reads both.
    short = textwrap.shorten(caption, ALT, placeholder=" …") or "A picture with no caption"
    for k in _kids(el):
        if name_of(k) == "graphic":
            images.append(f'<img{attrs(k)} src="{escape(picture_name(k.get("url")))}" '
                          f'alt="{escape(described(k) or short)}"/>')
        elif name_of(k) in ("head", "figDesc", "p"):
            held: list[str] = []
            said.append(page.within(k, held=held) + "".join(held))
        else:
            inner.append(page.set(k))
    page.held = was
    if el.get("type") == "plate" and el.get("n"):
        # The Contents' title of a plate is its captions in a row: said once, by them.
        if any(True for _ in el.iter(_T + "figDesc")):
            said = []
        number = f'<p class="plate-number made">Plate {escape(el.get("n"))}</p>'
        images.insert(0, number)
    cap = f"<figcaption>{' '.join(said)}</figcaption>" * bool(said)
    body = [*images, cap, *inner]
    return page.block(f"<figure{attrs(el, el.get('type') or '')}>{''.join(body)}</figure>")


def _list(page: Page, el) -> str:
    """A list. A leaf's mark between two items goes into the second."""
    if name_of(el.getparent()) == "standOff":
        return _records(page, el)
    was, page.held = page.held, None
    before, items, lead = "", [], ""
    for k in _kids(el):
        name = name_of(k)
        if name == "head":
            before += f'<p class="list-head">{page.within(k, in_head=True)}</p>'
        elif name in ("item", "label"):
            more = ""
            if name == "item" and el.get("type") == "authorities" and k.get("corresp"):
                more = " " + page.link(etree.Element("x"), k.get("corresp"), "made",
                                       "Full title, and where it is cited")
            cls = "label" if name == "label" else k.get("type") or ""
            items.append([attrs(k, cls), lead + page.inline(k) + more])
            lead = ""
        else:
            lead += page.set(k)
    if lead and items:
        items[-1][1] += lead
    page.held = was
    rows = "".join(f"<li{a}>{body}</li>" for a, body in items)
    return page.block(f"{before}<ul{attrs(el, 'list ' + (el.get('type') or ''))}>{rows}</ul>")


def _table(page: Page, el) -> str:
    """A table under its printed heading. The label rows it opens with are its head."""
    was, page.held = page.held, None
    caption, rows, after, lead = "", [], "", ""
    for k in _kids(el):
        name = name_of(k)
        if name == "head":
            caption += page.inline(k)
        elif name == "row":
            rows.append((k.get("role") == "label", _row(page, k, lead)))
            lead = ""
        elif name == "pb":
            lead += page.set(k)
        else:
            after += page.set(k)
    page.held = was
    n = next((i for i, (label, _) in enumerate(rows) if not label), len(rows))
    head, body = ("".join(h for _, h in r) for r in (rows[:n], rows[n:]))
    return page.block(
        f'<div class="table"><table{attrs(el)}>'
        + f"<caption>{caption}</caption>" * bool(caption)
        + f"<thead>{head}</thead>" * bool(head) + f"<tbody>{body}</tbody>" * bool(body)
        + f"</table></div>{lead}{after}")


def _row(page: Page, el, lead: str = "") -> str:
    heads, out = el.get("role") == "label", ""
    for k in _kids(el):
        if name_of(k) == "pb":
            lead += page.set(k)
            continue
        if name_of(k) != "cell":
            raise Unknown(f"no rule for <{name_of(k)}> in a row", k)
        # A corner with nothing in it heads nothing.
        said = page.inline(k)
        tag = "th" if (heads or k.get("role") == "label") and said.strip() else "td"
        span = "".join(f' {a}="{k.get(b)}"' for a, b in (("colspan", "cols"),
                                                         ("rowspan", "rows"))
                       if (k.get(b) or "").isdigit())
        scope = f' scope="{"col" if heads else "row"}"' * (tag == "th")
        out += f"<{tag}{attrs(k, k.get('rend') or '')}{span}{scope}>{lead}{said}</{tag}>"
        lead = ""
    return f"<tr>{out}</tr>"


def _box(tag: str, cls: str = "") -> Callable:
    """A block that holds blocks."""
    return lambda page, el: page.block(
        f"<{tag}{attrs(el, f'{cls} {el.get('type') or ''}')}>"
        f"{page.within(el, held=None)}</{tag}>")


def _line(cls: str) -> Callable:
    """A block that holds a line of text."""
    return lambda page, el: page.holding("p", el, attrs(el, cls))


def _sp(page: Page, el) -> str:
    """A speech: the speaker run in, as the print sets the name at the head of the line."""
    held: list[str] = []
    said = " ".join(page.within(k, held=held) if name_of(k) == "p" else page.set(k)
                    for k in _kids(el))
    return f'<p{attrs(el, "sp")}>{said}</p>{"".join(held)}'


def _bibl(page: Page, el) -> str:
    """A work in the printed list, a paragraph a language; elsewhere, words in a line."""
    if name_of(el.getparent()) == "item" and el.get("type"):
        return page.holding("p", el, attrs(el, f"bibl {el.get('type')}"))
    return page.inline(el)


# ------------------------------------------------- the edition's own: blocks, entries


def _annotation(page: Page, el) -> str:
    """Where an editor's notice or supplement attaches (`back.place_annotations`): a line
    with its name, which opens it."""
    there = page.link(etree.Element("x"), el.get("target"), "made",
                      f"{el.get('type').capitalize()}: {plain(el)}")
    return page.block(f'<p class="see made"><span class="i" aria-hidden="true">i</span> '
                      f"{there}</p>")


def tag(el) -> str:
    """The mark on what a model wrote and no one has checked, as on the site."""
    return ' <span class="made rank">#llm</span>' if el.get("resp") == "#llm" else ""


def made(text: str) -> str:
    return f'<span class="made">{escape(text)}</span>'


def _joined(page: Page, els: list, between: str = ", ") -> str:
    return between.join(f"<span{attrs(k)}>{page.inline(k)}</span>" if k.get(XML_LANG)
                        else page.inline(k) for k in els)


def _records(page: Page, el) -> str:
    """One class of the encyclopedia."""
    return (f'<section{attrs(el, "records")}><h1>{escape(page.part.title)}</h1>'
            f'{"".join(_record(page, r) for r in _kids(el))}</section>')


#: What names a thing in its record: the first is its entry's, those of a `@type` its others.
_NAMES = ("persName", "orgName", "placeName", "name", "label", "title")
_OF_A_WORK = ("author", "title", "pubPlace", "date")
#: The `@type` of a name no book prints, such as a river's modern one.
UNPRINTED = "unprinted"


def _record(page: Page, el) -> str:
    """A thing's entry: its name, its other names, what the edition says of it, where the
    book names it, and who else describes it."""
    names = [k for k in _kids(el) if name_of(k) in _NAMES and k.get("type") in (None, "form")]
    # A name kept as the text has it, cut before its bracket closes, is a link's and no name.
    cut = [k for k in names[1:] if plain(k).count("(") != plain(k).count(")")]
    names = [k for k in names if k not in cut]
    lines = [f"<h2>{_joined(page, names[:1])}{tag(el)}</h2>"]
    if names[1:]:
        lines.append(f'<p class="also">{made("Also ")}{_joined(page, names[1:])}</p>')
    if other := [k for k in _kids(el) if k.get("type") == UNPRINTED]:
        lines.append(f'<p class="also">{made("Not in the book: ")}{_joined(page, other)}</p>')
    if work := _work(page, el):
        lines.append(f'<p class="work">{work}</p>')
    see, shown = [], []
    for k in _kids(el):
        kind = k.get("type")
        if k in names or k in cut or kind == UNPRINTED or (
                name_of(el) == "bibl" and name_of(k) in _OF_A_WORK):
            continue
        if name_of(k) == "location":
            lat, lon = map(float, "".join(k.itertext()).split())
            lines.append(f'<p class="at">{abs(lat):.2f}° {"N" if lat >= 0 else "S"}, '
                         f'{abs(lon):.2f}° {"E" if lon >= 0 else "W"}</p>')
        elif name_of(k) == "list":
            lines.append(page.set(k))
        elif name_of(k) != "note":
            raise Unknown(f"no rule for <{name_of(k)}> in an entry", k)
        elif kind == "see":
            see.append(page.inline(k) + tag(k))
        elif kind in _LINES:
            lines.append(_said(page, k, _LINES[kind]))
        elif kind == "gloss":
            lines.append(f'<div class="gloss">{page.inline(k)}</div>')
        elif kind in ("picture", "map"):
            shown.append(_shown(page, k, plain(names[0])))
        else:
            raise Unknown(f"no rule for a <note> of the type {kind}", k)
    if see:
        lines.append(f'<p class="see">{made("Elsewhere: ")}{", ".join(see)}</p>')
    lines[1:1] = shown                    # under the name, beside what is said of it
    return f'<section{attrs(el, "entry")}>{"".join(lines)}</section>'


def _shown(page: Page, note, name: str) -> str:
    """An entry's picture with its credit, or its map, which its name says all of."""
    fig, = _kids(note)
    graphic, says = _kids(fig)
    chart = note.get("type") == "map"
    alt = described(graphic) or " ".join((plain(says) if chart else name).split())
    credit = "" if chart else f"<figcaption>{page.inline(says)}</figcaption>"
    return (f'<figure class="{"map" if chart else "portrait"}">'
            f'<img src="{escape(picture_name(graphic.get("url")))}" alt="{escape(alt)}"/>'
            f"{credit}</figure>")


def _work(page: Page, el) -> str:
    """What the bibliography says of a cited work, as one sentence would."""
    if name_of(el) != "bibl":
        return ""
    has = {name_of(k) + (f".{k.get('type')}" if k.get("type") else ""): k for k in _kids(el)}
    say = lambda key, a="", b="": (a + _joined(page, [has[key]]) + b) if key in has else ""
    title = say("title.full", "<cite>", "</cite>")
    parts = [say("author"), " ".join(filter(None, (title, say("title.translation", "[", "]")))),
             say("title.in", made("In ") + "<cite>", "</cite>"),
             ", ".join(filter(None, (say("pubPlace"), say("date"))))]
    return " ".join(p if re.sub(r"<[^>]*>", "", p).endswith(".") else f"{p}."
                    for p in parts if p)


#: A line of an entry, by its note's or its reference's type: what is said before it.
_LINES = {"within": "Within ", "part-of": "Part of ", "pages": "Pages: ",
          "notice": "Notice: ", "supplement": "Supplement: "}


def _said(page: Page, el, before: str) -> str:
    return f'<p class="{el.get("type")}">{made(before)}{page.inline(el)}{tag(el)}</p>'


def _entry(page: Page, el) -> str:
    """A native word's entry in the lexicon (`back.lexicon_parts`), one paragraph: the word,
    what it means, its other spellings and its forms, and the pages it is on."""
    orth, line = list(el.iter(_T + "orth")), []
    head = f"<b{attrs(orth[0])}>{page.inline(orth[0])}</b> "
    if len(orth) > 1:
        tongues = (langs.name(o.get(XML_LANG)) for o in orth)
        head += f'<span class="lang">{escape(", ".join(tongues))}</span> '
    after, pointed = "", {}
    for k in _kids(el):
        kind = k.get("type")
        if name_of(k) == "form" or name_of(k) == "gramGrp":
            continue
        if name_of(k) == "sense":
            line.append(f'<span class="reads">{_joined(page, list(_kids(k)), " — ")}</span>')
        elif name_of(k) == "xr" and kind in _POINTS:
            pointed.setdefault(kind, []).append(page.inline(k))
        elif kind == "others":
            forms = ", ".join(f"<i{attrs(s)}>{page.inline(s)}</i>" for s in _kids(k))
            line.append(f'<span class="others">{made((k.get("n") or "also") + " ")}{forms}</span>')
        elif kind == "pages":
            line.append(f'<span class="pages">{page.inline(k)}</span>')
        elif kind == "editor":
            after = f'<div class="editor">{page.inline(k)}{tag(k)}</div>'
        else:
            raise Unknown(f"no rule for <{name_of(k)}> of the type {kind} in an entry", k)
    said = {kind: f'<span class="{kind}">{made(_POINTS[kind])}{", ".join(to)}</span>'
            for kind, to in pointed.items()}
    if words := said.pop("has-word", ""):       # after what the phrase means
        line.insert(next((i for i, s in enumerate(line) if 'class="pages"' in s), len(line)),
                    words)
    line[:0] = said.values()
    return f'<div{attrs(el, "entry word")}><p>{head}{"; ".join(line)}</p>{after}</div>'


#: What a word with no meaning of its own points at, or a phrase, and what is said before it.
_POINTS = {"names": "names ", "in-phrase": "in ", "has-word": "its words: "}

#: Element name to its rule: the whole of what this converter knows.
RULES: dict[str, Callable[[Page, etree._Element], str]] = {
    **dict.fromkeys(("sic", "corr", "term", "num", "measure", "measureGrp", "title",
                     "author", "date"), _through),
    **dict.fromkeys(("rs", "name"), _named),
    "foreign": _foreign, "phr": _phrase, "ref": _ref, "hi": _hi, "choice": _choice, "seg": _seg,
    "pb": _pb, "label": _label, "bibl": _bibl, "gap": _gap,
    "lb": _lb, "q": lambda page, el: f"“{page.inline(el)}”",
    "emph": lambda page, el: f"<em>{page.inline(el)}</em>",
    **dict.fromkeys(("code", "gi"), lambda page, el: f"<code>{page.inline(el)}</code>"),
    "unclear": _span("unclear"), "supplied": _span("supplied"), "speaker": _span("speaker"),
    "listTranspose": _nothing, "anchor": _nothing, "entry": _entry,
    **dict.fromkeys(("listPerson", "listOrg", "listPlace", "listBibl", "listEvent"), _records),
    "div": _div, "head": _head, "p": _p, "note": _note, "figure": _figure,
    "list": _list, "table": _table, "sp": _sp,
    "quote": _box("blockquote"), "ab": lambda page, el: _box(
        "div", f"ab {el.get('type') or ''}")(page, el), "closer": _box("div", "closer"),
    "lg": _box("div", "lg"), "l": _line("l"), "trailer": _line("trailer"),
    "signed": _line("signed"), "dateline": _line("dateline"),
}
