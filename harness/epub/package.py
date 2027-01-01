"""The EPUB file: the parts of the joined book in reading order, its pictures and faces, the
contents and the page list, zipped; and EPUBCheck, which decides whether it is one.

Two builds of one document at one date are the same bytes, so nothing here reads a clock.
"""
from __future__ import annotations

import copy
import io
import json
import os
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import escape
from pathlib import Path

from lxml import etree

from .. import langs
from ..ns import TEI_NS, XML_ID, XML_LANG
from . import back, contents, xhtml
from .xhtml import Part, plain

_T = f"{{{TEI_NS}}}"
_HERE = Path(__file__).parent
FONTS = ("Regular", "Bold", "Italic", "BoldItalic")

#: The megabytes the book is meant to stay under. More is said, and refuses nothing.
MEANT = 50
#: A picture's longest side, an entry's picture's, and the JPEG quality: what keeps it so.
SIDE, ENTRY_SIDE, QUALITY = 1200, 640, 75
#: A whole leaf's, the folded map: its names are to be read.
LEAF_SIDE = 2400

_TYPES = {".xhtml": "application/xhtml+xml", ".css": "text/css", ".jpg": "image/jpeg",
          ".ttf": "font/ttf", ".txt": "text/plain"}


def jpeg(source: Path | bytes, side: int = SIDE) -> bytes:
    """A picture as the EPUB carries it."""
    from PIL import Image
    with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as im:
        if "A" in im.getbands() or "transparency" in im.info:
            im = im.convert("RGBA")       # JPEG has no transparency: what shows through
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)   # is white
        im = im.convert("L" if im.mode in ("1", "L") else "RGB")
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=QUALITY, optimize=True)
    return buf.getvalue()


# --------------------------------------------------------------------------- the pages


def _make(name: str, text: str = "", **attrs):
    return back._make(name, text, **attrs)


def _words(el) -> str:
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def own_page(kind: str, title: str, *kids) -> Part:
    div = _make("div", type=kind, id=kind)
    div.append(_make("head", title))
    div.extend(kids)
    return Part(f"{kind}.xhtml", title, div, kind)


#: What an edition's subtitle says of its translation, and the text without one does not.
_WITH = ", with a translation into English"


def about(doc, text: str = "") -> dict:
    """What the header says the book is. `text` is which of its languages the file holds
    (`make.texts`): the English goes by the short title the site heads it with."""
    head = doc.find(f"{_T}teiHeader")
    at = lambda path: head.find("/".join(_T + p for p in path.split("/")))
    titles = {t.get("type") or "main": _words(t)
              for t in head.iterfind(f"{_T}fileDesc/{_T}titleStmt/{_T}title")}
    author = at("fileDesc/titleStmt/author")
    surname = author.find(f".//{_T}surname") if author is not None else None
    forename = author.find(f".//{_T}forename") if author is not None else None
    print_ = at("fileDesc/sourceDesc/biblStruct")
    imprint = print_.find(f".//{_T}imprint") if print_ is not None else None
    series = print_.find(f"{_T}series") if print_ is not None else None
    licences = list(head.iter(_T + "licence"))
    main, short = titles.get("main", ""), titles.get("short", "")
    own, both = doc.find(f"{_T}text").get(XML_LANG) or "en", "-" in text
    names = [short, main] if text == "en" else [main, short] if both else [main]
    sub = titles.get("sub", "")
    return {
        "title": " / ".join(filter(None, names)) if both else names[0] or main,
        "names": list(filter(None, names)) or [main], "printed": main, "short": short,
        "sub": sub.removesuffix(_WITH) if text and text != "en" and not both else sub,
        "author": _words(author),
        "filed": (f"{_words(surname)}, {_words(forename)}"
                  if surname is not None and forename is not None else _words(author)),
        "editor": _words(at("fileDesc/titleStmt/editor")),
        "publisher": _words(at("fileDesc/publicationStmt/authority")),
        "series": ", ".join(_words(k) for k in series
                            if xhtml.name_of(k) in ("title", "biblScope"))
        if series is not None else "",
        "set": (_words(series.find(f"{_T}title")), series.find(f"{_T}biblScope").get("n") or "")
        if series is not None and series.find(f"{_T}biblScope") is not None else ("", ""),
        "about": [_words(p) for p in head.iterfind(f"{_T}profileDesc/{_T}abstract/{_T}p")],
        "subjects": [_words(t) for t in head.iter(_T + "term")
                     if xhtml.name_of(t.getparent()) == "keywords"],
        "imprint": ", ".join(_words(k) for k in imprint
                             if xhtml.name_of(k) in ("pubPlace", "date"))
        if imprint is not None else "",
        "rights": "; ".join(
            f"{_words(li.find(f'.//{_T}hi'))} ({li.get('target')})" for li in licences),
        "availability": at("fileDesc/publicationStmt/availability"),
        "langs": [own, "en"] if both else [own],
        "tongue": next((t.get(XML_LANG) for t in head.iterfind(
            f"{_T}fileDesc/{_T}titleStmt/{_T}title[@type='main']")), None) or own,
    }


def title_page(book: dict, address: str) -> Part:
    say = lambda cls, text: [_make("p", text, rend=cls)] if text else []
    online = _make("p", rend="address")
    online.append(_make("ref", address, target=address))
    page = own_page(
        "title", book["names"][0], *say("also", " ".join(book["names"][1:])),
        *say("sub", book["sub"]), *say("author", book["author"]),
        *say("editor", book["editor"] and f"Edited by {book['editor']}"),
        *say("series", book["series"]), *say("imprint", book["imprint"]),
        *say("publisher", book["publisher"]), online)
    page.title = "Title page"
    if book["langs"][0] != "en" or len(book["names"]) > 1:      # each name in its language
        page.el.find(_T + "head").set(XML_LANG, book["langs"][0])
        for also in page.el.iterfind(f"{_T}p[@rend='also']"):
            also.set(XML_LANG, "en" if book["langs"][0] != "en" else book["tongue"])
    return page


def _translated(address: str) -> Part:
    """What the English is, in the words the site says it in."""
    p = _make("p", "This is a good-faith attempt at AI transcription and translation, supervised "
                   "by an individual with no working knowledge of Russian or Chukchi. Do NOT cite "
                   "this in serious academic work, and consult ")
    p.append(_make("ref", "the original scans", target=address))
    p[0].tail = " if something looks doubtful!"
    return own_page("translation", "The translation", p)


def _charis() -> str:
    ofl = (_HERE / "fonts" / "OFL.txt").read_text(encoding="utf-8")
    return (f"Set in Charis SIL. {' '.join(ofl.partition('\n\n')[0].split())} It is "
            "under the SIL Open Font License, Version 1.1, whose text is in this "
            "file as fonts/ofl.txt.")


def _day(modified: str) -> str:
    day = date.fromisoformat(modified[:10])
    return f"{day.day} {day:%B %Y}"


def about_the_file(address: str, modified: str) -> list:
    """What this is a copy of, and what the edition's marks mean."""
    made = _make("p", "This is the edition" + (
        "" if modified.startswith("1980") else f" as it stood on {_day(modified)}")
        + ". It is kept up at ")
    made.append(_make("ref", address, target=address))
    made[0].tail = "."
    return [made, _make("p", back.MARKS)]


def rights(book: dict) -> list:
    """On what terms it may be used, and what it is made from: the header's own words."""
    out = []
    for el in (book["availability"] if book["availability"] is not None else ()):
        name = xhtml.name_of(el)
        for p in ([el] if name == "p" else el.iterfind(_T + "p")):
            out.append(copy.deepcopy(p))
            out[-1].tail = "\n"
        if name == "licence" and el.get("target"):
            terms = _make("p")
            terms.append(_make("ref", el.get("target"), target=el.get("target")))
            out.append(terms)
    return out


#: Said where a caption has one (`figures.catalogue_numbers`).
NUMBERS = ("The numbers in the captions, as 70/7982, are the American Museum of Natural "
           "History’s. The scan hardly holds them: language models read them, and a "
           "question mark is a digit they could not make out.")


def _colophon(book: dict, address: str, modified: str, faces: str, numbers: bool) -> Part:
    return own_page("colophon", "Colophon", *about_the_file(address, modified),
                    *([_make("p", NUMBERS)] if numbers else []), *rights(book),
                    _make("p", faces))


# ------------------------------------------------------------------- the contents, pages


def _tongue(places: xhtml.Places) -> str:
    """The attributes of the book's own words on a page that is in English."""
    return "" if places.lang == "en" else f' lang="{places.lang}" xml:lang="{places.lang}"'


def _nested(printed, places: xhtml.Places) -> dict[str, tuple[str, str]]:
    """`{a part's id: (the Contents' name for it, what it nests under it)}`, the second as
    a nav list."""
    tongue = _tongue(places)

    def rows(lst) -> str:
        out = ""
        for item in lst.iterfind(_T + "item"):
            ref, sub = item.find(_T + "ref"), item.find(_T + "list")
            target = ref.get("target") if ref is not None else None
            words = escape(" ".join(plain(ref if ref is not None else item).split()))
            link = (f'<a{tongue} href="{places.href(target, "nav.xhtml")}">{words}</a>' if target
                    else f"<span>{words}</span>")
            under = rows(sub) if sub is not None else ""
            if target or under:           # a heading with nothing to open or to hold is none
                out += f"<li>{link}{f'<ol>{under}</ol>' if under else ''}</li>"
        return out
    if printed is None:
        return {}
    return {ref.get("target")[1:]: (
                " ".join(plain(ref).split()),
                rows(sub) if (sub := item.find(_T + "list")) is not None else "")
            for item in printed.el.iterfind(f"{_T}list/{_T}item")
            if (ref := item.find(_T + "ref")) is not None and ref.get("target")}


#: The entry of the contents that files of a kind stand under.
_GROUPS = contents.ADDED


def _nav(parts: list[Part], places: xhtml.Places, title: str,
         within: dict[int, str]) -> bytes:
    """The contents, as the book's own nests, under its parts (`contents.in_parts`); the
    printed page numbers; where things are."""
    under = _nested(next((p for p in parts if p.kind == "contents"), None), places)
    rows, group = [], {}
    for part in parts:
        named, nested = under.get(part.el.get(XML_ID) or "", (part.title, ""))
        link = f'<a{"" if part.lang else _tongue(places)} href="{part.name}">{escape(named)}</a>'
        if under_one := _GROUPS.get(part.kind):       # one entry, its files under it
            if under_one not in group:
                group[under_one] = len(rows)
                rows.append([f'<a href="{part.name}">{under_one}</a>', ""])
            rows[group[under_one]][1] += f"<li>{link}</li>"
        elif over := within.get(id(part)):
            if over not in group:
                group[over] = len(rows)
                rows.append([f'<a href="{part.name}">{escape(over)}</a>', ""])
            rows[group[over]][1] += f"<li>{link}{f'<ol>{nested}</ol>' if nested else ''}</li>"
        else:
            rows.append([link, nested])
    toc = "".join(f"<li>{a}{f'<ol>{sub}</ol>' if sub else ''}</li>" for a, sub in rows)
    numbers = "".join(
        f'<li><a href="{part.name}#{pb.get(XML_ID)}">{escape(pb.get("n"))}</a></li>'
        for part in parts for pb in part.el.iter(_T + "pb") if pb.get("n"))
    first, printed = (next((p.name for p in parts if p.kind == k), "")
                      for k in ("chapter", "contents"))
    marks = "".join(
        f'<li><a epub:type="{kind}" href="{href}">{words}</a></li>' for kind, href, words in (
            ("titlepage", "title.xhtml", "Title page"), ("toc", printed, "Contents"),
            ("bodymatter", first, "The text")) if href)
    pages = (f'<nav epub:type="page-list" id="pages" hidden="hidden"><h2>Pages</h2>'
             f"<ol>{numbers}</ol></nav>") if numbers else ""
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="{xhtml.XHTML}" xmlns:epub="{xhtml.OPS}" lang="en" xml:lang="en">'
            f"<head><title>{escape(title)}</title>"
            f'<link rel="stylesheet" type="text/css" href="{xhtml.CSS}"/></head><body>'
            f'<nav epub:type="toc" role="doc-toc" id="toc"><h1>Contents</h1><ol>{toc}</ol></nav>{pages}'
            f'<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h2>Landmarks</h2>'
            f"<ol>{marks}</ol></nav></body></html>\n").encode()


#: What each of a translated text's files holds, at the end of what is said of it.
_HOLDS = {"en": "This file has the English.", "own": "This file has the text as printed.",
          "both": "This file has the text as printed, with the English under each paragraph."}


def filed_as(book: dict, text: str) -> str:
    """What a library lists the file by: a title each, and none of the length a page gives two.
    **It ends on what the edition adds**, in the one form Kindle takes for a book that is in
    the public domain."""
    short = book["short"] or book["printed"]
    if "-" in text:
        return f"{short}, {' and '.join(map(langs.name, book['langs']))} (Translated)"
    return f"{short} (Translated)" if text == "en" else f"{book['printed']} (Annotated)"


def accessibility(described: int, unread: int, shown: int) -> list[tuple[str, str]]:
    """What the file says of its pictures' alternative text: `described` of the `shown` have
    their own, and `unread` of those the editor has not checked. **It claims no more.**"""
    if described < shown:
        return [("accessibilitySummary",
                 f"{described} of {shown} pictures have alternative text of their own; the rest "
                 "are described by their captions alone.")]
    checked = "Every picture has alternative text, checked by the editor."
    was, has = ("was", "has") if unread == 1 else ("were", "have")
    return [("accessibilityFeature", "alternativeText"), ("accessibilitySummary", (
        f"Every picture has alternative text. {unread} of the {shown} descriptions {was} "
        f"written by a language model and {has} not been checked by the editor."
        if unread else checked))]


def _described(parts: list[Part]) -> tuple[int, int, int]:
    """`accessibility`'s counts, each picture once. An entry's map says what it is by rule and
    is none of them."""
    ranks: dict[str, str] = {}
    for part in parts:
        for g in part.el.iter(_T + "graphic"):
            holder = g.getparent().getparent()
            if holder is None or holder.get("type") != "map":
                ranks[g.get("url")] = next(
                    (d.get("resp") for d in g.iterchildren(_T + "desc")), "")
    return (sum(map(bool, ranks.values())), sum(r == "#llm" for r in ranks.values()), len(ranks))


def _opf(book: dict, spine: list[str], files: list[str], address: str, modified: str,
         paged: bool, text: str = "", pictured: tuple[int, int, int] = (0, 0, 0)) -> bytes:
    e = lambda s: escape(s, quote=False)
    ident = uuid.uuid5(uuid.NAMESPACE_URL, address + (f"#{text}" if text else ""))
    printed = ". ".join(filter(None, (book["printed"], book["series"], book["imprint"])))
    meta = [
        f'<dc:identifier id="id">urn:uuid:{ident}</dc:identifier>',
        f'<dc:title id="title">{e(filed_as(book, text))}</dc:title>',
        '<meta refines="#title" property="title-type">main</meta>']
    if book["sub"]:
        # Not `subtitle`, which reader apps set in the title.
        meta += [f'<dc:title id="edition">{e(book["sub"])}</dc:title>',
                 '<meta refines="#edition" property="title-type">edition</meta>']
    meta += [f"<dc:language>{e(x)}</dc:language>" for x in book["langs"]]
    if book["author"]:
        meta += [f'<dc:creator id="author">{e(book["author"])}</dc:creator>',
                 '<meta refines="#author" property="role" scheme="marc:relators">aut</meta>',
                 f'<meta refines="#author" property="file-as">{e(book["filed"])}</meta>']
    if book["editor"]:
        meta += [f'<dc:contributor id="editor">{e(book["editor"])}</dc:contributor>',
                 '<meta refines="#editor" property="role" scheme="marc:relators">edt</meta>']
    name, number = book["set"]
    if name and number:
        meta += [f'<meta property="belongs-to-collection" id="set">{e(name)}</meta>',
                 '<meta refines="#set" property="collection-type">series</meta>',
                 f'<meta refines="#set" property="group-position">{e(number)}</meta>']
    if not modified.startswith("1980"):
        meta.append(f"<dc:date>{modified[:10]}</dc:date>")
    if about := book["about"]:
        holds = _HOLDS["both" if "-" in text else text if text == "en" else "own"] if text else ""
        meta.append(f"<dc:description>{e('\n\n'.join(filter(None, (*about, holds))))}</dc:description>")
    meta += [f"<dc:subject>{e(s)}</dc:subject>" for s in book["subjects"]]
    if book["publisher"]:
        meta.append(f'<dc:publisher>{e(book["publisher"])}</dc:publisher>')
    if book["rights"]:
        meta.append(f'<dc:rights>{e(book["rights"])}</dc:rights>')
    if paged and printed:
        meta += [f'<dc:source id="print">{e(printed)}</dc:source>',
                 '<meta refines="#print" property="source-of">pagination</meta>']
    meta += [f'<meta property="dcterms:modified">{modified}</meta>',
             *(f'<meta property="schema:{k}">{v}</meta>' for k, v in (
                 ("accessMode", "textual"), ("accessMode", "visual"),
                 ("accessModeSufficient", "textual,visual"),
                 ("accessibilityFeature", "tableOfContents"),
                 ("accessibilityFeature", "structuralNavigation"),
                 *((("accessibilityFeature", "pageNavigation"),
                    ("accessibilityFeature", "pageBreakMarkers")) if paged else ()),
                 ("accessibilityHazard", "none"),
                 *(accessibility(*pictured) if pictured[2] else ())))]
    props = {"nav.xhtml": ' properties="nav"', "img/cover.jpg": ' properties="cover-image"'}
    # An id may not hold a slash; the files at the top keep their names as ids.
    items = "".join(
        f'<item id="{f.replace("/", ".")}" href="{f}" '
        f'media-type="{_TYPES[Path(f).suffix]}"{props.get(f, "")}/>\n' for f in files)
    refs = "".join(f'<itemref idref="{f}"/>\n' for f in spine)
    return (f'<?xml version="1.0" encoding="utf-8"?>\n'
            f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
            f'unique-identifier="id" xml:lang="en">\n'
            f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n{"\n".join(meta)}\n'
            f"</metadata>\n<manifest>\n{items}</manifest>\n<spine>\n{refs}</spine>\n"
            f"</package>\n").encode()


_CONTAINER = b"""<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>
<rootfile full-path="epub/package.opf" media-type="application/oebps-package+xml"/>
</rootfiles></container>
"""


# ---------------------------------------------------------------------------- the file


def _pictures(parts: list[Part],
              find: Callable[[str], Path | bytes | None]) -> dict[str, bytes]:
    """Every picture the parts show, by its name in the EPUB. One that is not there is
    refused by its address: a clone has no crops, and a broken picture says nothing."""
    found: dict[str, tuple[Path | bytes, int]] = {}
    urls: dict[str, str] = {}
    for part in parts:
        for g in part.el.iter(_T + "graphic"):
            url = g.get("url")
            name = xhtml.picture_name(url)
            if urls.setdefault(name, url) != url:
                raise ValueError(f"{url} and {urls[name]} would be one file, {name}")
            if name in found:
                continue
            got = find(url)
            if got is None or (isinstance(got, Path) and not got.is_file()):
                raise ValueError(f"no picture file for {url}"
                                 + (f": {got} is not there" if got else ""))
            found[name] = got, (LEAF_SIDE if "/leaf/" in url else
                                ENTRY_SIDE if part.kind == "entities" else SIDE)
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return dict(zip(found, pool.map(lambda at: jpeg(at[0], side=at[1]), found.values()),
                        strict=True))


def cover_of(data: bytes) -> bytes | None:
    """The cover in a finished EPUB, a JPEG."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.read("epub/img/cover.jpg") if "epub/img/cover.jpg" in z.namelist() else None


def build(doc, pictures: Callable[[str], Path | bytes | None], address: str, modified: str,
          cover: bytes | None = None, text: str = "",
          translators: list[str] | None = None,
          said: dict[str, list[str]] | None = None) -> bytes:
    """The EPUB of a joined book, as bytes. `pictures` gives the file a `<graphic>`'s address
    names; `address` is where the text is published, which its identifier is made of;
    `modified` is `CCYY-MM-DDThh:mm:ssZ`; `cover` is a JPEG. `text` is the languages of the book `doc` holds, where
    it has a translation, `translators` who made that, and `said` the leaves of the book that name each
    thing (`back.mentions`), which its English need not. `doc` is left as it was."""
    doc = copy.deepcopy(doc)
    book = about(doc, text)
    back.join_links(doc)
    parts = xhtml.split(doc)
    for part in parts:
        back.place_annotations(part, doc)
    said = back.mentions(doc) if said is None else said
    names = xhtml.leaf_names(doc)
    index = back.place_index(doc, said, names)
    said_by = [_translated(address)] if translators else []
    own = {id(p) for p in parts if p.kind not in ("notice", "supplement")}
    parts = [title_page(book, address), *said_by, *parts, *back.entity_parts(doc, said, names),
             *back.lexicon_parts(doc, said, names), *([index] if index else []),
             _colophon(book, address, modified, _charis(),
                       numbers=next(doc.iter(_T + "num"), None) is not None)]
    for p in parts:
        p.lang = "" if id(p) in own else "en"
    within = contents.in_parts(parts, doc)
    contents.complete(parts, doc)
    places = xhtml.Places(parts, doc)
    files = {p.name: etree.tostring(xhtml.render(p, places), encoding="utf-8",
                                    xml_declaration=True, doctype="<!DOCTYPE html>")
             for p in parts}
    spine = list(files)
    if cover is not None:
        # Declared and on no page: a reader app shows it, and Kindle would show it twice.
        files["img/cover.jpg"] = cover
    files["nav.xhtml"] = _nav(parts, places, book["title"], within)
    files[xhtml.CSS] = (_HERE / xhtml.CSS).read_bytes()
    for face in FONTS:
        files[f"fonts/charissil-{face.lower()}.ttf"] = (
            _HERE / "fonts" / f"CharisSIL-{face}.ttf").read_bytes()
    files["fonts/ofl.txt"] = (_HERE / "fonts" / "OFL.txt").read_bytes()
    files |= _pictures(parts, pictures)
    paged = any(pb.get("n") for p in parts for pb in p.el.iter(_T + "pb"))
    opf = _opf(book, spine, list(files), address, modified, paged, text,
               _described(parts))
    return _zip({"META-INF/container.xml": _CONTAINER, "epub/package.opf": opf,
                 **{f"epub/{name}": data for name, data in files.items()}})


def _zip(files: dict[str, bytes]) -> bytes:
    """The archive, `mimetype` first and stored, every entry dated alike."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in ({"mimetype": b"application/epub+zip"} | files).items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            packed = name == "mimetype" or name.endswith(".jpg")
            info.compress_type = zipfile.ZIP_STORED if packed else zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return buf.getvalue()


# ----------------------------------------------------------------------------- the gate


def checker() -> list[str] | None:
    """The command that runs EPUBCheck: `$EPUBCHECK`, a jar, or `epubcheck` on the path.
    None where there is none, or no Java to run the jar."""
    if jar := os.environ.get("EPUBCHECK"):
        java = shutil.which("java")
        return [java, "-jar", jar] if java and Path(jar).is_file() else None
    found = shutil.which("epubcheck")
    return [found] if found else None


def check(data: bytes) -> list[str]:
    """What EPUBCheck finds wrong, each with where; its warnings are not errors."""
    command = checker()
    if command is None:
        raise ValueError("EPUBCheck is not installed")
    with tempfile.TemporaryDirectory() as tmp:
        book, report = Path(tmp) / "book.epub", Path(tmp) / "report.json"
        book.write_bytes(data)
        ran = subprocess.run([*command, str(book), "--json", str(report)],
                             capture_output=True, text=True, check=False)
        try:
            messages = json.loads(report.read_text(encoding="utf-8"))["messages"]
        except (OSError, ValueError, KeyError):
            return [f"EPUBCheck gave no report: {(ran.stderr or ran.stdout).strip()[-500:]}"]
    out = []
    for m in messages:
        if m["severity"] in ("ERROR", "FATAL"):
            at = [f"{w['path']}:{w['line']}" for w in m.get("locations", ())]
            more = f" and {len(at) - 3} more" if len(at) > 3 else ""
            out.append(f"{m['ID']} {', '.join(at[:3])}{more} {m['message']}")
    if ran.returncode and not out:
        out = [f"EPUBCheck exited {ran.returncode}: {ran.stderr.strip()[-500:]}"]
    return out
