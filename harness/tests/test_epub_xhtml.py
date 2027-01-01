"""The joined book as an EPUB's pages (`harness/epub/xhtml.py`).

The unit tests set one small chapter. The live tests hold both whole books to two things:
no word of the TEI is lost, and every link lands.
"""
from __future__ import annotations

import copy
import unicodedata
from collections import Counter
from functools import cache
from pathlib import Path

import pytest
from lxml import etree

from harness import tei_book
from harness.epub import xhtml
from harness.ns import TEI_NS, XML_ID, XML_LANG

REPO = Path(__file__).resolve().parents[2]
BOOKS = ("bogoras-chukchee", "bogoras-materials")
T = f"{{{TEI_NS}}}"
OPS = "{http://www.idpf.org/2007/ops}type"
NS = {"t": TEI_NS, "h": "http://www.w3.org/1999/xhtml"}

RECORDS = """<standOff><listPerson><person xml:id="person.pavlutsky">
  <persName>Pavlutsky</persName></person></listPerson></standOff>"""
LEXICON = """<div type="lexicon" xml:id="lexicon"><entry xml:id="word-x"/></div>"""


def _doc(body: str, front: str = "", annotations: str = ""):
    return etree.fromstring(
        f'<TEI xmlns="{TEI_NS}">{RECORDS}<text xml:lang="en"><front>{front}</front>'
        f"<body>{body}</body><back>{annotations}{LEXICON}</back></text></TEI>")


def _chapter(inner: str, n: str = "I") -> str:
    return (f'<div xml:id="ch{n}" n="{n}" type="chapter"><pb n="16" xml:id="leaf-1-044"/>'
            f"<head>{n}. Names</head>{inner}</div>")


def _places(doc, parts) -> xhtml.Places:
    """`Places` over `parts`, with what Task 6 cuts standing in as two files."""
    back = [xhtml.Part("entities-person.xhtml", "", doc.find("t:standOff", NS), "entities"),
            xhtml.Part("lexicon.xhtml", "", doc.xpath("//t:div[@type='lexicon']",
                                                      namespaces=NS)[0], "lexicon")]
    return xhtml.Places([*parts, *back], doc)


def _pages(doc) -> dict[str, etree._Element]:
    parts = xhtml.split(doc)
    places = _places(doc, parts)
    return {p.name: xhtml.render(p, places) for p in parts}


def _page(inner: str, **kw):
    return _pages(_doc(_chapter(inner), **kw))["ch-i.xhtml"]


def _all(page, path: str) -> list:
    return page.xpath(path, namespaces=NS | {"epub": "http://www.idpf.org/2007/ops"})


def _said(el) -> str:
    return " ".join("".join(el.itertext()).split())


# ------------------------------------------------------------------------- the links


def test_a_name_is_a_quiet_link_and_a_word_inside_it_is_not_a_second():
    page = _page('<p><rs ref="person:pavlutsky">'
                 '<foreign xml:lang="ckt" corresp="#word-x">Y</foreign></rs></p>')
    a, = _all(page, "//h:p//h:a")
    assert (a.get("class"), a.get("href")) == (
        "ent person", "entities-person.xhtml#person.pavlutsky")
    span, = a
    assert (span.get("lang"), span.get("{http://www.w3.org/XML/1998/namespace}lang"),
            span.text) == ("ckt", "ckt", "Y")


def test_a_native_word_opens_its_entry():
    a, = _all(_page('<p><foreign xml:lang="ckt" corresp="#word-x">Y</foreign></p>'),
              "//h:p//h:a")
    assert (a.get("class"), a.get("href"), a.get("lang")) == (
        "word", "lexicon.xhtml#word-x", "ckt")


TWO = '<foreign xml:lang="ckt">Y</foreign> <foreign corresp="#word-y" xml:lang="ckt">Z{}</foreign>'


def test_a_phrase_is_one_link_to_its_own_entry():
    page = _page(f'<p><phr corresp="#word-x">{TWO.format("")}</phr></p>')
    a, = _all(page, "//h:p//h:a")
    assert (a.get("class"), a.get("href"), _said(a)) == ("word", "lexicon.xhtml#word-x", "Y Z")
    assert [s.get("lang") for s in a] == ["ckt", "ckt"]


def test_a_phrase_with_a_misprint_in_it_is_one_link_and_the_mark_stands_after():
    page = _page('<p><phr corresp="#word-x"><foreign>Y</foreign> <choice><sic>Q</sic><corr>'
                 '<foreign corresp="#word-x">Z</foreign></corr></choice></phr></p>')
    a, mark = _all(page, "//h:p[not(ancestor::h:aside)]//h:a")
    assert _said(a) == "Y Z" and mark.get("href") == "#misprint-a"


def test_a_footnote_mark_inside_a_name_keeps_its_link_and_the_name_gives_way():
    page = _page('<p><rs ref="person:pavlutsky">Pavlutsky<ref type="note" n="1" '
                 'target="#note-1-044-1">¹</ref></rs></p>'
                 '<note place="bottom" n="1" xml:id="note-1-044-1" corresp="#leaf-1-044">'
                 "A major.</note>")
    a, = _all(page, "//h:p[not(ancestor::h:aside)]//h:a")
    assert a.get("href") == "#note-1-044-1" and a.text == "¹"


def test_a_word_or_a_name_in_a_heading_links_nowhere():
    page = _page('<div type="section" xml:id="chI.1"><head><rs ref="person:pavlutsky">P</rs> '
                 '<foreign corresp="#word-x">Y</foreign></head><p>'
                 '<label>THE <foreign corresp="#word-x">Y</foreign>.</label> Text.</p></div>')
    assert not _all(page, "//h:a")
    assert _said(_all(page, "//h:h2")[0]) == "P Y"


def test_a_scan_an_essay_names_is_shown_by_its_printed_page():
    essay = ('<div type="annotations" xml:id="annotations"><head>Notices</head>'
             '<div type="notice" xml:id="notice.a"><head>A</head>'
             '<p>So (<ref target="#leaf-1-044">1-044</ref>), and '
             '<ref target="#leaf-1-045">1-045</ref>; <ref target="#leaf-1-044">here</ref>'
             "</p></div></div>")
    pages = _pages(_doc(_chapter('<pb xml:id="leaf-1-045" type="blank"/><p>x</p>'),
                        annotations=essay))
    p, = _all(pages["notice.a.xhtml"], "//h:p")
    assert _said(p) == "So (p. 16), and after p. 16; here"
    assert [a.get("href") for a in p] == [
        "ch-i.xhtml#leaf-1-044", "ch-i.xhtml#leaf-1-045", "ch-i.xhtml#leaf-1-044"]


def test_an_essays_quotation_marks_are_set_as_the_books():
    said = ('<p>"Each family\'s <hi>"fire"</hi>", ("so") of \'soul\' or \'spirit,\' and '
            '<foreign xml:lang="ckt">e\'un</foreign>" x</p><p>"Two"</p>')
    essay = ('<div type="annotations" xml:id="annotations"><head>Notices</head>'
             f'<div type="notice" xml:id="notice.a"><head>A</head>{said}</div></div>')
    pages = _pages(_doc(_chapter('<p>"x"</p>'), annotations=essay))
    assert [_said(p) for p in _all(pages["notice.a.xhtml"], "//h:p")] == [
        "“Each family’s “fire””, (“so”) of ‘soul’ or ‘spirit,’ and e'un” x", "“Two”"]
    assert '"x"' in _said(pages["ch-i.xhtml"])


@pytest.mark.parametrize("extra", ['<div type="glossary" xml:id="g"><p>x</p></div>',
                                   '<div type="annotations"><p>loose</p></div>'])
def test_back_matter_nothing_here_sets_is_refused(extra):
    with pytest.raises(xhtml.Unknown):
        xhtml.split(_doc(_chapter("<p>x</p>"), annotations=extra))


def test_a_reference_into_another_chapter_names_its_file():
    pages = _pages(_doc(_chapter('<p>see <ref type="chapter" target="#chII">II</ref> and '
                                 '<ref type="page" target="#leaf-1-044">p. 16</ref></p>')
                        + '<div xml:id="chII" n="II" type="chapter"><p>x</p></div>'))
    assert [a.get("href") for a in _all(pages["ch-i.xhtml"], "//h:a")] == [
        "ch-ii.xhtml#chII", "#leaf-1-044"]
    assert _all(pages["ch-ii.xhtml"], "//h:section/@id") == ["chII"]


def test_a_link_to_nothing_in_the_book_is_refused():
    with pytest.raises(xhtml.Unknown, match="word-gone"):
        _page('<p><foreign corresp="#word-gone">Y</foreign></p>')


# ---------------------------------------------------------------- the notes, the pages


def test_a_footnote_is_an_aside_and_links_back_to_each_of_its_marks():
    mark = '<ref type="note" n="1" target="#note-1-044-1">¹</ref>'
    page = _page(f'<p>a{mark} b{mark}</p><note place="bottom" n="1" xml:id="note-1-044-1" '
                 'corresp="#leaf-1-044">See <hi rend="italic">it</hi>.</note>')
    marks = _all(page, "//h:a[@epub:type='noteref'][@role='doc-noteref']")
    assert [m.get("href") for m in marks] == ["#note-1-044-1"] * 2
    aside, = _all(page, "//h:aside[@epub:type='footnote'][@role='doc-footnote']")
    assert aside.get("id") == "note-1-044-1" and "See it." in _said(aside)
    assert [a.get("href") for a in _all(aside, ".//h:a[@role='doc-backlink']")] == [
        f"#{m.get('id')}" for m in marks]
    assert len({m.get("id") for m in marks}) == 2


def test_a_note_in_parts_keeps_them_in_their_order():
    mark = '<ref type="note" n="1" target="#note-1-044-1">¹</ref>'
    page = _page(f'<p>a{mark}</p><note place="bottom" n="1" xml:id="note-1-044-1" '
                 'corresp="#leaf-1-044"><p>As follows: —</p><list><item>Mei</item></list>'
                 '<p>Then they enter.</p></note>')
    aside, = _all(page, "//h:aside")
    assert [etree.QName(k).localname for k in aside] == ["p", "ul", "p"]
    assert "As follows" in "".join(aside[0].itertext()) and "1." in "".join(aside[0].itertext())
    assert aside[2].find(".//{*}a") is not None, "the way back, at its end"


def test_a_note_nothing_points_at_is_not_one_a_reader_app_may_hide():
    """Apple Books shows an `epub:type="footnote"` only when its mark is tapped."""
    aside, = _all(_page('<note place="bottom" xml:id="note-1-044-u1" corresp="#leaf-1-044">'
                        "Loose.</note>"), "//h:aside")
    assert aside.get(OPS) is None and not _all(aside, ".//h:a")


def test_a_page_mark_is_a_labelled_break():
    page = _page('<p>a<pb xml:id="leaf-1-045" type="blank"/>b</p>')
    mark, = _all(page, "//h:span[@id='leaf-1-044']")
    assert (mark.get(OPS), mark.get("role"), mark.get("aria-label")) == (
        "pagebreak", "doc-pagebreak", "16")
    blank, = _all(page, "//h:span[@id='leaf-1-045']")
    assert blank.get(OPS) is None                      # a leaf that prints no number


def test_a_leaf_is_called_by_its_number_its_plate_or_the_page_before():
    names = xhtml.leaf_names(_doc(
        _chapter('<pb xml:id="leaf-1-045" type="plate"/><figure type="plate" n="I" '
                 'xml:id="plate-I"><figure xml:id="fig-1-045-002"/></figure>'
                 '<pb xml:id="leaf-1-046" type="blank"/><p>x</p>'),
        front='<pb xml:id="leaf-1-001" type="cover"/>'))
    assert names == {"1-001": "front matter", "1-044": "16", "1-045": "plate I",
                     "1-046": "after p. 16"}


def test_a_leaf_loose_in_the_front_goes_to_the_part_after_it():
    doc = _doc(_chapter("<p>x</p>"), front='<pb xml:id="leaf-1-001" type="cover"/>')
    part, = xhtml.split(doc)
    assert part.name == "ch-i.xhtml" and part.el[0].get(XML_ID) == "leaf-1-001"


def test_a_misprint_shows_the_correction_and_a_lettered_note_gives_the_print():
    page = _page("<p>a <choice><sic>wrod</sic><corr>word</corr></choice> here</p>")
    p = _all(page, "//h:p")[0]
    assert _said(p) == "a worda here"
    assert _all(p, ".//h:sup/h:a[@epub:type='noteref']/@href") == ["#misprint-a"]
    aside, = _all(page, "//h:aside[@id='misprint-a']")
    assert "Printed: wrod" in _said(aside)


def test_a_misprint_inside_a_reference_has_its_mark_after_the_link():
    page = _page('<p>see <ref target="#leaf-1-044">p. <choice><sic>61</sic><corr>16</corr>'
                 "</choice></ref>, he says</p>")
    p, = _all(page, "//h:section/h:p")
    assert _said(p) == "see p. 16a, he says"
    assert [a.get("href") for a in _all(p, ".//h:a")] == ["#leaf-1-044", "#misprint-a"]
    assert not _all(page, "//h:a//h:a")
    assert "Printed: 61" in _said(_all(page, "//h:aside[@id='misprint-a']")[0])


def test_a_name_with_a_misprint_in_it_is_one_link_and_the_mark_stands_after():
    page = _page('<p>the <rs ref="person:pavlutsky">Mayor <choice><sic>Pavlutzky</sic>'
                 "<corr>Pavlutsky</corr></choice></rs> came</p>")
    p, = _all(page, "//h:p[contains(., 'came')]")
    a, mark = _all(p, ".//h:a")
    assert _said(a) == "Mayor Pavlutsky" and mark.get("href") == "#misprint-a"


def test_a_choice_of_more_than_a_misprint_and_its_correction_is_refused():
    with pytest.raises(xhtml.Unknown, match="choice"):
        _page("<p><choice><sic>a</sic><corr>b</corr><corr>c</corr></choice></p>")


@pytest.mark.parametrize("inner, name", [
    ('<p><ref target="#leaf-9-999">9-999</ref></p>', "9-999"),
    ('<p><seg xml:id="a">x</seg></p><transpose><ptr target="#a"/><ptr target="#gone"/>'
     "</transpose>", "gone")])
def test_a_pointer_at_nothing_is_refused_by_name(inner, name):
    with pytest.raises(xhtml.Unknown, match=name):
        _page(inner)


def test_the_way_back_from_a_note_is_to_the_file_its_mark_is_in():
    pages = _pages(_doc(
        _chapter('<p>said<ref type="note" n="1" target="#note-1">¹</ref></p>')
        + '<div xml:id="chII" n="II" type="chapter"><pb n="17" xml:id="leaf-1-045"/><head>II. '
          'Next</head><note place="bottom" n="1" xml:id="note-1" corresp="#leaf-1-044">So.'
          "</note></div>"))
    assert _all(pages["ch-ii.xhtml"], "//h:aside//h:a/@href") == ["ch-i.xhtml#mark-note-1"]


def test_a_range_of_pages_is_not_taken_for_a_scan():
    p, = _all(_page('<p><ref target="#leaf-1-044">1-103</ref></p>'), "//h:p")
    assert _said(p) == "1-103"


# ------------------------------------------------------------------------ the blocks


def test_a_paragraph_a_run_in_heading_opens_is_classed_past_a_page_mark():
    """What indents it as any other: it opens a section that has no heading to stand under."""
    page = _page('<p><pb xml:id="leaf-1-045" n="17"/><label>NAMES.</label> — The name.</p>'
                 '<p>Some <label>NAMES.</label> in it.</p><p>He came.</p>')
    assert [p.get("class") for p in _all(page, "//h:p")] == ["headed", None, None]


def test_a_run_in_heading_stays_in_its_paragraph():
    page = _page('<div type="section" xml:id="chI.1"><p><label>NAMES.</label> — The name.'
                 '</p><p><label type="heading">II.</label></p></div>')
    p, = _all(page, "//h:p")
    assert _said(p) == "NAMES. — The name." and p[0].get("class") == "runin"
    assert p.get("class") == "headed"
    assert [_said(h) for h in _all(page, "//h:h2")] == ["II."]


def test_a_plate_that_is_a_picture_and_holds_pictures_shows_them_all():
    page = _page('<figure type="plate" n="I" xml:id="plate-I"><head>Plate I</head>'
                 '<graphic url="https://x.example/a/fig/1-044/001.png"/><figure>'
                 '<graphic url="https://x.example/a/fig/1-044/002.png"/></figure></figure>')
    assert _all(page, "//h:img/@src") == ["img/fig-1-044-001.jpg", "img/fig-1-044-002.jpg"]


def test_a_plate_is_headed_by_its_number_and_its_titles_are_said_once():
    page = _page('<figure type="plate" n="IV" xml:id="plate-IV"><head type="supplied">Herd; Corral'
                 '</head><figure><figDesc>Fig. 1. Herd.</figDesc>'
                 '<graphic url="https://x.example/a/fig/1-044/001.png"/></figure></figure>')
    plate, = _all(page, "//h:figure[@id='plate-IV']")
    assert _said(plate) == "Plate IVFig. 1. Herd."
    assert plate[0].get("class") == "plate-number made"


def test_a_plate_with_no_caption_keeps_its_title():
    page = _page('<figure type="plate" n="V" xml:id="plate-V"><head type="supplied">Driving</head>'
                 '<graphic url="https://x.example/a/fig/1-044/001.png"/></figure>')
    assert _said(_all(page, "//h:figure")[0]) == "Plate VDriving"


@pytest.mark.parametrize(("sic", "corr", "said"), [
    ("wrod", "word", "Printed: wrod"),
    ("and iron.", "and iron.”", "Printed: and iron. Corrected: and iron.”"),
    ("Ceˊčin", "Čeˊčin", "Printed: Ceˊčin")])
def test_a_correction_of_a_stop_shows_both(sic, corr, said):
    page = _page(f"<p><choice><sic>{sic}</sic><corr>{corr}</corr></choice></p>")
    assert said + " " in _said(_all(page, "//h:aside")[0]) + " "
    assert ("Corrected" in said) == ("Corrected" in _said(_all(page, "//h:aside")[0]))


def test_an_editors_note_opens_on_the_words_it_is_about_and_a_colon():
    page = _page('<p>a</p><note type="editorial"><q>in 1882</q> The print has 1822.</note>')
    assert _said(_all(page, "//h:p")[1]) == "Editor’s note: “in 1882”: The print has 1822."


def test_a_long_caption_is_cut_in_the_alternative_text_and_whole_below():
    said = "Fig. 3. " + "Boat of skin. " * 20
    page = _page(f'<figure xml:id="fig-1-044-001"><figDesc>{said}</figDesc>'
                 '<graphic url="https://x.example/a/b/fig/1-044/001.png"/></figure>')
    alt, = _all(page, "//h:img/@alt")
    assert len(alt) <= 140 and alt.startswith("Fig. 3. Boat") and alt.endswith("…")
    assert _said(_all(page, "//h:figcaption")[0]) == said.strip()


def test_a_picture_in_a_paragraph_stands_below_it():
    page = _page('<p>he<figure xml:id="fig-1-044-001" n="3"><figDesc>Fig. 3. Boat.</figDesc>'
                 '<graphic url="https://x.example/a/b/fig/1-044/001.png"/></figure>re</p>')
    p, = _all(page, "//h:p")
    fig = p.getnext()
    assert _said(p) == "here" and fig.get("id") == "fig-1-044-001"
    assert [etree.QName(k).localname for k in fig] == ["img", "figcaption"]
    assert fig[0].get("src") == "img/fig-1-044-001.jpg" and fig[0].get("alt")


def test_a_picture_cut_in_two_can_be_pointed_at_by_either():
    page = _page('<figure xml:id="fig-1-044-001"><figDesc>x</figDesc>'
                 '<graphic url="https://x.example/fig/1-044/001.png"/>'
                 '<graphic xml:id="fig-1-044-002" url="https://x.example/fig/1-044/002.png"/>'
                 "</figure>")
    assert _all(page, "//h:img/@id") == ["fig-1-044-002"]


def test_a_corner_with_nothing_in_it_heads_no_column():
    page = _page('<table><row role="label"><cell/><cell>Male</cell></row>'
                 "<row><cell>a</cell><cell>b</cell></row></table>")
    corner, head = _all(page, "//h:thead/h:tr")[0]
    assert (corner.tag, corner.get("scope")) == (f"{{{xhtml.XHTML}}}td", None)
    assert (head.tag, head.get("scope")) == (f"{{{xhtml.XHTML}}}th", "col")


def test_a_language_with_a_code_of_two_letters_goes_by_it():
    """BCP 47 has no `ipk`: an app would not know the word for I\u00f1upiaq."""
    page = _page('<p><foreign xml:lang="ipk">a</foreign> <foreign xml:lang="ckt">b</foreign></p>')
    assert [(e.get("lang"), e.get(XML_LANG)) for e in _all(page, "//h:p/h:*[@lang]")] == [
        ("ik", "ik"), ("ckt", "ckt")]


def test_a_page_mark_between_rows_or_items_goes_into_the_next():
    page = _page('<list><item>a</item><pb xml:id="leaf-1-045" n="17"/><item>b</item></list>'
                 '<table><head>T</head><row role="label"><cell>h</cell></row>'
                 '<pb xml:id="leaf-1-046" n="18"/><row><cell cols="2">c</cell></row></table>')
    assert [k.tag for k in _all(page, "//h:ul")[0]] == [f"{{{NS['h']}}}li"] * 2
    assert _all(page, "//h:li[2]/h:span/@id") == ["leaf-1-045"]
    assert _all(page, "//h:tbody/h:tr/h:td[@colspan='2']/h:span/@id") == ["leaf-1-046"]
    assert _said(_all(page, "//h:thead//h:th")[0]) == "h"


def test_an_element_nobody_wrote_a_rule_for_is_refused_by_name():
    with pytest.raises(xhtml.Unknown, match="<formula>.*chI"):
        _page("<p>x <formula>y</formula></p>")


# --------------------------------------------------------------------- the whole books


@cache
def _live(name: str):
    root = REPO / "jesup" / name
    if not any((root / "tei").glob("*-?-???.xml")):
        pytest.skip(f"{name}'s pages are not generated here")
    doc = copy.deepcopy(tei_book.build(root).doc)
    return doc, _pages(doc)


_BLOCK = {"section", "p", "div", "aside", "figure", "figcaption", "ul", "ol", "li", "table",
          "caption", "thead", "tbody", "tr", "td", "th", "blockquote", "br", "img", "h1", "h2",
          "h3", "h4", "h5", "h6"}


def _words(el) -> str:
    """The page's words but for what the converter set there itself."""
    if "made" in (el.get("class") or "").split():
        return ""
    gap = " " * (etree.QName(el).localname in _BLOCK or el.get("class") == "english")
    return (gap + (el.text or "") + "".join(_words(k) + (k.tail or "") for k in el) + gap)


@pytest.mark.parametrize("name", BOOKS)
def test_no_word_of_the_book_is_lost_or_said_twice(name):
    doc, pages = _live(name)
    for part in xhtml.split(copy.deepcopy(doc)):
        for ref in part.el.iter(T + "ref"):
            if xhtml.names_a_scan(ref):
                ref.text = ""
        for sic in list(part.el.iter(T + "sic")):          # the note at the foot has it
            sic.tail = None
            part.el.append(sic)
            sic.tail = " "
        for sic in part.el.iterchildren(T + "sic"):
            sic.tag = T + "p"
        for note in part.el.xpath(".//t:note[@type='translator' or @type='editorial']",
                                  namespaces={"t": TEI_NS}):     # below its paragraph
            tei_book.remove(note)
            note.tail = None
            part.el.append(note)
        for q in part.el.iter(T + "q"):
            mine = q.getparent().get("type") == "editorial" and q is q.getparent()[0]
            q.text, q.tail = f"“{q.text}", f"”{':' * mine}{q.tail or ''}"
        for head in part.el.xpath(".//t:figure[@type='plate'][.//t:figDesc]/t:head",
                                  namespaces={"t": TEI_NS}):    # its captions say it
            tei_book.remove(head)
        for desc in list(part.el.iter(T + "desc")):       # said of a picture, and not shown
            tei_book.remove(desc)
        for work in part.el.iterfind(f".//{T}item/{T}bibl"):    # each a paragraph
            work.tail = " "
        want = Counter("".join(tei_book.spaced(part.el)).split())
        got = Counter(_words(pages[part.name].find("h:body", NS)).split())
        assert (want - got, got - want) == (Counter(), Counter()), part.name
        assert unicodedata.is_normalized("NFD", etree.tostring(pages[part.name],
                                                               encoding="unicode"))


@pytest.mark.parametrize("name", BOOKS)
def test_every_link_lands_and_no_id_is_said_twice(name):
    _, pages = _live(name)
    ids = {f: Counter(p.xpath("//@id")) for f, p in pages.items()}
    assert [i for c in ids.values() for i, n in c.items() if n > 1] == []
    links = {(f, a) for f, p in pages.items() for a in _all(p, "//h:a/@href")
             if not a.startswith("http")}
    split = {(a.partition("#")[0] or f, a.partition("#")[2]) for f, a in links}
    assert sorted((f, i) for f, i in split if f in pages and i not in ids[f]) == []
    assert {f for f, _ in split} - set(pages) <= {"entities-person.xhtml", "lexicon.xhtml"}


def _desc(alt: str, resp: str = "#llm", longer: str = "") -> str:
    more = f'<desc type="longer" resp="{resp}">{longer}</desc>' if longer else ""
    return f'<desc type="alt" resp="{resp}">{alt}</desc>{more}'


def test_a_described_picture_says_what_it_shows_and_its_neighbour_the_caption():
    page = _page('<figure xml:id="fig-1-044-001"><figDesc>Fig. 3. Boats.</figDesc>'
                 '<graphic url="https://x.example/fig/1-044/001.png">'
                 f'{_desc("A &quot;bow&quot; &amp; &lt;arrow&gt;.", longer="A bow and an arrow, side by side.")}'
                 '</graphic><graphic url="https://x.example/fig/1-044/002.png"/></figure>')
    assert _all(page, "//h:img/@alt") == ['A "bow" & <arrow>.', "Fig. 3. Boats."]
    assert _said(_all(page, "//h:figure")[0]) == "Fig. 3. Boats."
