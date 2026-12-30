"""What the EPUB has at the back of the book, and the editor's blocks in it
(`harness/epub/back.py`)."""
from __future__ import annotations

import copy
from collections import Counter

import pytest
from lxml import etree

from harness.epub import back, xhtml
from harness.ns import TEI_NS, XML_ID, XML_LANG
from harness.tests import test_epub_xhtml as pages
from harness.tests.test_epub_xhtml import BOOKS, NS, T, _all, _said

RECORDS = """<standOff>
<listPerson type="person"><person xml:id="person.pavlutsky" resp="#ed" ana="#supplement.war">
  <persName>Pavlutsky</persName><persName type="form" xml:lang="ckt">Yäkuˊnnin</persName>
  <note type="gloss"><p>A major (<ref target="#leaf-1-044">1-044</ref>).</p></note>
  <note type="see"><ref target="https://w.example/Q1">wikidata</ref></note></person></listPerson>
<listPlace type="place">
  <place xml:id="place.markovo" resp="#llm"><placeName>Markovo</placeName>
    <placeName type="form">Mariinsky Post</placeName><location><geo>64.68 170.42</geo></location>
    <note type="within"><ref target="#river.anadyr">Anadyr</ref></note></place>
  <place xml:id="place.unnamed"><placeName>Unnamed</placeName></place></listPlace>
<listPlace type="river"><place xml:id="river.anadyr"><placeName>Anadyr</placeName></place></listPlace>
<listBibl type="source"><bibl xml:id="source.sauer"><title>Sauer</title><author>M. Sauer</author>
  <title type="full" xml:lang="ru">Опытъ</title><title type="translation">An Account</title>
  <pubPlace>London</pubPlace><date>1802</date>
  <note type="see" resp="#llm"><ref target="https://a.example/s">copy</ref></note></bibl></listBibl>
<list type="disambig"><item xml:id="disambig.post"><name>Post</name><list type="may-mean">
  <item><ref target="#place.markovo">Markovo</ref></item></list></item></list></standOff>"""


def _entry(name: str, form: str, more: str = "") -> str:
    return (f'<entry xml:id="word-{name}"><form><orth xml:lang="ckt" resp="#llm">{form}</orth>'
            f'<pron notation="ipa" resp="#mz">a</pron></form>{more}</entry>')


def _xr(kind: str, name: str, form: str, more: str = "") -> str:
    resp = "#mz" if kind == "in-phrase" else "#llm"
    return (f'<xr type="{kind}" resp="{resp}"><ref target="#word-{name}">{form}</ref>'
            f"{more}</xr>")


LEXICON = ('<div type="lexicon" xml:id="lexicon"><head>Lexicon</head>'
           + _entry("anqa-1", "aˊñqᴀ", '<sense resp="#llm"><gloss>“sea”</gloss></sense>'
                    '<note type="editor" resp="#ed"><p>As he says.</p></note>'
                    + _xr("in-phrase", "anqa-vai-4", "aˊñqᴀ vai"))
           + _entry("anqat-2", "aˊñqᴀt", '<gramGrp><gram resp="#llm">plural</gram></gramGrp>'
                    + _xr("form-of", "anqa-1", "aˊñqᴀ", "<gloss>“sea”</gloss>"))
           + _entry("anka-3", "aˊnkᴀ", _xr("spelling-of", "anqa-1", "aˊñqᴀ"))
           + _entry("anqa-vai-4", "aˊñqᴀ vai", '<sense resp="#llm"><def>a sea</def></sense>')
           + "</div>")
NOTES = "".join(
    f'<div type="{kind}" xml:id="{kind}.{name}" resp="#ed"><head>{name.capitalize()}</head>'
    f'<div type="summary"><p>In short, {name}.</p></div>'
    f'<div type="full"><p>At length.</p></div></div>'
    for kind, name in (("notice", "souls"), ("supplement", "war")))
MARK = '<ref type="note" n="1" target="#note-1-045-1">¹</ref>'
FOOT = ('<note place="bottom" n="1" xml:id="note-1-045-1" corresp="#leaf-1-045">See '
        '<rs ref="source:sauer">Sauer</rs>.</note>')


def _doc(chapter: str, ana: str = ""):
    text = (f'<div xml:id="chI" n="I" type="chapter"{ana}>'
            f'<pb n="16" xml:id="leaf-1-044"/><head>I. Names</head>{chapter}</div>')
    return etree.fromstring(
        f'<TEI xmlns="{TEI_NS}">{RECORDS}<text xml:lang="en"><front/><body>{text}</body><back>'
        f'<div type="annotations" xml:id="annotations"><head>Notices</head>{NOTES}</div>'
        f"{LEXICON}</back></text></TEI>")


def _set(doc) -> dict[str, etree._Element]:
    """Every page of the book, as `package` will make them."""
    parts = xhtml.split(doc)
    back.place_annotations(parts, doc)
    names, said = xhtml.leaf_names(doc), back.mentions(doc)
    parts += [*back.entity_parts(doc, said, names), *back.lexicon_parts(doc, said, names),
              *filter(None, [back.place_index(doc, said, names)])]
    places = xhtml.Places(parts, doc)
    return {p.name: xhtml.render(p, places) for p in parts}


def _by_id(page, ident: str):
    el, = _all(page, f"//h:*[@id='{ident}']")
    return el


# --------------------------------------------------------------------- the editor's blocks


def _where(doc) -> dict[str, tuple]:
    """Each block set in the chapter: `(the division it is in, its place there)`."""
    part, *_ = parts = xhtml.split(doc)
    back.place_annotations(parts, doc)
    return {n.get("target"): (n.getparent().get(XML_ID), n.getparent().index(n),
                              len(n.getparent()))
            for n in part.el.iter(T + "note") if n.get("type") in ("notice", "supplement")}


SECTIONS = ('<div type="section" xml:id="chI.1"{}><p>a</p></div>'
            '<div type="section" xml:id="chI.2"{}><p>b</p><p>c</p></div>')


def test_a_notice_opens_the_narrowest_section_it_attaches_to():
    doc = _doc(SECTIONS.format("", ' ana="#notice.souls #supplement.war"'),
               ' ana="#notice.souls"')
    assert _where(doc) == {"#notice.souls": ("chI.2", 0, 4), "#supplement.war": ("chI.2", 3, 4)}


def test_an_annotation_stands_once_a_chapter_however_often_it_attaches():
    doc = _doc(SECTIONS.format(*[' ana="#notice.souls"'] * 2)
               + '<pb n="17" xml:id="leaf-1-045" ana="#notice.souls"/>')
    assert _where(doc) == {"#notice.souls": ("chI.1", 0, 2)}


def test_one_attached_to_a_page_alone_stands_at_the_chapters_top_or_foot():
    doc = _doc('<p>a<pb n="17" xml:id="leaf-1-045" ana="#notice.souls #supplement.war"/>b</p>')
    assert _where(doc) == {"#notice.souls": ("chI", 2, 5), "#supplement.war": ("chI", 4, 5)}


def _chapters(*anas: str) -> dict[str, etree._Element]:
    """A book of chapters I, II, …, each of one section with the `ana` given it."""
    doc = _doc("<p>a</p>")
    body = doc.find(f".//{T}body")
    body[:] = [etree.fromstring(
        f'<div xmlns="{TEI_NS}" xml:id="ch{n}" n="{n}" type="chapter"><head>{n}. Of it</head>'
        f'<pb n="{n}" xml:id="leaf-1-04{3 + len(n)}"/>{ana}</div>') for n, ana in zip(("I", "II", "III"), anas, strict=False)]
    return _set(doc)


def test_a_box_stands_once_in_the_book_and_other_sections_it_attaches_to_point_at_it():
    """A page of the site is met by itself; a book is read through."""
    one = '<div type="section" xml:id="ch{}.{}" ana="#supplement.war"><p>a</p></div>'
    pages = _chapters(one.format("I", 1), one.format("II", 1) + one.format("II", 2),
                      '<p>c<pb n="9" xml:id="leaf-1-050" ana="#supplement.war"/>d</p>')
    assert not _all(pages["ch-i.xhtml"], "//h:aside")
    see, = _all(pages["ch-i.xhtml"], "//h:p[@class='see']")
    assert _said(see) == "See the editor’s supplement, War."
    assert _all(see, ".//h:a/@href") == ["ch-ii.xhtml#box.supplement.war"]
    assert len(_all(pages["ch-ii.xhtml"], "//h:aside[@id='box.supplement.war']")) == 1
    assert not _all(pages["ch-ii.xhtml"], "//h:p[@class='see']")
    assert "War" not in _said(pages["ch-iii.xhtml"])


def test_a_supplement_at_a_chapters_foot_stands_above_the_footnotes():
    doc = _doc(f'<p>a<pb n="17" xml:id="leaf-1-045"/>{MARK}</p>{FOOT}',
               ' ana="#supplement.war"')
    kids = [k.get("class") or k.tag.split("}")[1] for k in _all(
        _set(doc)["ch-i.xhtml"], "//h:section[@id='chI']/*")]
    assert kids == ["span", "h1", "p", "supplement", "note"]


def test_a_block_is_title_summary_and_a_link_to_the_whole():
    block, = _all(_set(_doc("<p>a</p>", ' ana="#notice.souls"'))["ch-i.xhtml"], "//h:aside")
    assert [_said(k) for k in block] == ["Souls", "In short, souls.", "Read more"]
    assert [a.get("href") for a in _all(block, ".//h:a")] == ["notice.souls.xhtml#notice.souls"]


def test_each_annotation_is_a_page_of_its_own():
    pages = _set(_doc("<p>a</p>"))
    assert "annotations.xhtml" not in pages
    page = pages["supplement.war.xhtml"]
    assert _said(_all(page, "//h:h1")[0]) == "War"
    assert "At length." in _said(page) and "Souls" not in _said(page)


def _pictured() -> dict[str, etree._Element]:
    doc = _doc('<p><rs ref="place:markovo">M</rs></p>')
    place, = doc.xpath("//*[@xml:id='place.markovo']")
    for kind, url, said in (
            ("picture", "https://x.example/entity/place/markovo/image-1920.jpg", "Jane · CC0"),
            ("map", "https://x.example/map/place/markovo.png", "Markovo, on the map")):
        place.append(etree.fromstring(
            f'<note xmlns="{TEI_NS}" type="{kind}" resp="#mz"><figure><graphic url="{url}"/>'
            f"<p>{said}</p></figure></note>"))
    return _set(doc)


def test_an_entry_shows_its_picture_with_its_credit_and_its_map():
    entry = _by_id(_pictured()["entities-place.xhtml"], "place.markovo")
    photo, chart = _all(entry, ".//h:figure")
    assert [(f.get("class"), _all(f, "h:img")[0].get("src"), _all(f, "h:img")[0].get("alt"),
             _said(f)) for f in (photo, chart)] == [
        ("portrait", "img/place-markovo-image-1920.jpg", "Markovo", "Jane · CC0"),
        ("map", "img/map-place-markovo.jpg", "Markovo, on the map", "")]


def test_a_name_and_a_word_are_coloured_by_what_they_are():
    page = _set(_doc('<p><rs ref="place:markovo">M</rs> <foreign corresp="#word-anqa-1">x'
                     "</foreign></p>"))["ch-i.xhtml"]
    assert [a.get("class") for a in _all(page, "//h:p/h:a")] == ["ent place", "word"]


@pytest.mark.parametrize("break_it, name", [
    (lambda doc: doc.xpath("//*[@xml:id='chI']")[0].set("ana", "#notice.gone"), "notice.gone"),
    (lambda doc: doc.xpath("//*[@xml:id='person.pavlutsky']")[0].set("ana", "#notice.gone"),
     "notice.gone"),
    (lambda doc: doc.xpath("//t:note[@place]", namespaces=NS)[0].set("corresp", "#leaf-9-999"),
     "9-999")])
def test_a_pointer_at_nothing_is_refused_by_name(break_it, name):
    doc = _doc(f"<p>a{MARK}</p>{FOOT}")
    break_it(doc)
    with pytest.raises(xhtml.Unknown, match=name):
        _set(doc)


@pytest.mark.parametrize("lang", ["ru", None])
@pytest.mark.parametrize("title, said", [("Acta Soc.etc", "Acta Soc.etc."),
                                         ("Acta Soc.", "Acta Soc.")])
def test_a_works_title_ends_in_one_full_stop(title, said, lang):
    doc = _doc('<p><rs ref="source:sauer">S</rs></p>')
    el, = doc.xpath("//t:title[@type='full']", namespaces=NS)
    el.getparent().remove(el.getnext())
    el.text = title
    if lang is None:
        del el.attrib[XML_LANG]
    work, = _all(_set(doc)["entities-source.xhtml"], "//h:p[@class='work']")
    assert said in _said(work) and ".." not in _said(work)


def test_two_boxes_of_one_class_are_refused():
    doc = _doc("<p>a</p>")
    stand = doc.find(T + "standOff")
    stand.append(etree.fromstring(f'<listPlace xmlns="{TEI_NS}" type="place"/>'))
    with pytest.raises(xhtml.Unknown, match="place"):
        back.entity_parts(doc, {}, {})


# ------------------------------------------------------------------------- where it is said


def test_a_mention_in_a_footnote_is_on_the_page_the_note_is_on():
    doc = _doc(f'<p><rs ref="person:pavlutsky">P</rs><pb n="17" xml:id="leaf-1-045"/>{MARK}'
               '<foreign corresp="#word-anqa-1">x</foreign></p><p><pb n="18" '
               'xml:id="leaf-1-046"/><choice><sic><rs ref="person:pavlutsky">Q</rs></sic>'
               f'<corr>q</corr></choice><rs ref="source:sauer">S</rs></p>{FOOT}',
               ' ana="#notice.souls"')
    back.place_annotations(xhtml.split(doc), doc)
    assert back.mentions(doc) == {"person.pavlutsky": ["1-044"], "word-anqa-1": ["1-045"],
                                  "source.sauer": ["1-045", "1-046"]}


def test_runs_of_pages_are_closed_up():
    names = {f"1-{n:03}": str(n) for n in range(30, 60)} | {
        "1-060": "plate II", "1-061": "after p. 59", "1-062": "after p. 59", "1-005": "xii"}
    said = lambda *leaves: ", ".join(text for _, text in back.pages(leaves, names))
    assert said("1-030", "1-035", "1-036", "1-037", "1-038") == "30, 35–38"
    assert said("1-005", "1-035", "1-036", "1-060", "1-061", "1-062") == (
        "xii, 35, 36, plate II, after p. 59")


# --------------------------------------------------------------------------- the entries


@pytest.fixture
def book() -> dict[str, etree._Element]:
    return _set(_doc(
        '<p><rs ref="person:pavlutsky">P</rs> <name ref="place:markovo">M</name> '
        '<foreign corresp="#word-anqa-1">x</foreign> <rs ref="river:anadyr">A</rs>'
        f'<pb n="17" xml:id="leaf-1-045"/>{MARK}</p>{FOOT}'))


def test_an_entitys_entry_lists_its_spellings_and_pages(book):
    entry = _by_id(book["entities-person.xhtml"], "person.pavlutsky")
    lines = [_said(k) for k in entry]
    assert lines[:2] == ["Pavlutsky", "Also Yäkuˊnnin"]
    assert "A major (p. 16)." in lines and "Pages: 16" in lines
    assert "Supplement: War" in lines and "Elsewhere: wikidata" in lines
    assert _all(entry, ".//h:p[@class='pages']/h:a/@href") == ["ch-i.xhtml#leaf-1-044"]


def test_a_place_says_where_it_is_and_an_unchecked_entry_that_it_is(book):
    entry = _by_id(book["entities-place.xhtml"], "place.markovo")
    lines = [_said(k) for k in entry]
    assert lines[0] == "Markovo #llm"
    assert "64.68° N, 170.42° E" in lines and "Within Anadyr" in lines


def test_a_cited_work_has_its_full_title(book):
    entry = _by_id(book["entities-source.xhtml"], "source.sauer")
    assert _said(entry[1]) == "M. Sauer. Опытъ [An Account]. London, 1802."
    assert "Elsewhere: copy #llm" in [_said(k) for k in entry]


def test_a_contested_name_says_what_it_may_mean(book):
    entry = _by_id(book["entities-disambig.xhtml"], "disambig.post")
    assert [_said(k) for k in entry] == ["Post", "Markovo"]


def test_a_words_entry_lists_its_other_spellings_its_plural_its_phrases_and_pages(book):
    lines = [_said(k) for k in _by_id(book["lexicon-1.xhtml"], "word-anqa-1")]
    assert lines[:2] == ["aˊñqᴀ Chukchi [a] (imputed)", "“sea” #llm"]
    assert set(lines[2:]) == {"plural: aˊñqᴀt", "Also spelled aˊnkᴀ", "In aˊñqᴀ vai",
                              "As he says.", "Pages: 16"}
    phrase = [_said(k) for k in _by_id(book["lexicon-1.xhtml"], "word-anqa-vai-4")]
    assert "Its words: aˊñqᴀ" in phrase


@pytest.mark.parametrize("resp, said", [("#llm", "yep Chukchi #llm [a] (imputed)"),
                                        ("#gt", "yep Chukchi [a] (imputed)")])
def test_an_unchecked_language_is_tagged_where_nothing_else_in_the_entry_is(resp, said):
    doc = _doc("<p>a</p>")
    lexicon, = doc.xpath("//t:div[@type='lexicon']", namespaces=NS)
    lexicon.append(etree.fromstring(_entry("yep-5", "yep").replace(
        "<entry", f'<entry xmlns="{TEI_NS}"').replace("#llm", resp)))
    entry = _by_id(_set(doc)["lexicon-1.xhtml"], "word-yep-5")
    assert [_said(k) for k in entry] == [said]


def test_an_unchecked_reading_carries_its_tag(book):
    page = book["lexicon-1.xhtml"]
    reads = lambda i: _said(_by_id(page, i)[1])
    assert reads("word-anqat-2") == "plural of aˊñqᴀ, “sea” #llm"
    assert reads("word-anka-3") == "another spelling of aˊñqᴀ #llm"
    note, = _all(page, "//h:div[@class='editor']")
    assert _said(note) == "As he says."                          # `#ed`, so no tag


def test_the_lexicon_is_cut_between_entries():
    doc = _doc("<p>a</p>")
    lexicon = doc.xpath("//t:div[@type='lexicon']", namespaces=NS)[0]
    for n in range(40):
        lexicon.append(copy.deepcopy(lexicon[1]))
        lexicon[-1].set(XML_ID, f"word-b{n:02}-9")
    names = xhtml.leaf_names(doc)
    parts = back.lexicon_parts(doc, {}, names, limit=6000)
    assert len(parts) > 2 and [p.name for p in parts[:2]] == ["lexicon-1.xhtml",
                                                              "lexicon-2.xhtml"]
    assert sum(len(p.el.findall("t:entry", NS)) for p in parts) == 44
    assert parts[0].title == "Lexicon, A–B" and parts[-1].title == "Lexicon, B"


def test_the_place_index_files_every_spelling(book):
    page = book["places.xhtml"]
    assert [_said(h) for h in _all(page, "//h:h2")] == ["A", "M"]
    rows = [_said(li) for li in _all(page, "//h:li")]
    assert rows == ["Anadyr, 16", "Mariinsky Post, see Markovo", "Markovo, 16"]
    assert "Unnamed" not in rows                       # the text never names it


# -------------------------------------------------------------------------- the whole books


@pytest.mark.parametrize("name", BOOKS)
def test_the_whole_book_is_set_and_every_link_lands(name):
    doc, _ = pages._live(name)
    doc = copy.deepcopy(doc)
    out = _set(doc)
    ids = {f: Counter(p.xpath("//@id")) for f, p in out.items()}
    assert [i for c in ids.values() for i, n in c.items() if n > 1] == []
    for file, page in out.items():
        for href in page.xpath("//@href"):
            to, hash_, ident = href.partition("#")
            assert href.startswith("http") or not hash_ or ident in ids[to or file], href
    # Every record and every entry of the document is in one of them.
    held = {i for c in ids.values() for i in c}
    want = {e.get(XML_ID) for e in doc.iter(T + "entry", T + "person", T + "org", T + "place")}
    assert want <= held
    # A map's caption is its picture's `alt`.
    words = lambda el: {w.strip(".,[]()") for w in " ".join(
        [*el.itertext(), *el.xpath(".//@alt")]).split()}
    for box in doc.find("t:standOff", NS):
        for geo in list(box.iter(T + "geo")):
            geo.text = ""
        for ref in box.iter(T + "ref"):
            if xhtml.names_a_scan(ref):
                ref.text = ""
        assert words(box) - words(out[f"entities-{box.get('type')}.xhtml"]) == set()
    assert all(o.get(XML_LANG) for o in doc.iter(T + "orth"))
