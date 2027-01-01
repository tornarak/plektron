"""The joined book (`harness/tei_book.py`): one TEI document made of a text's pages.

The unit tests drive the join on pages made up here. The live tests build both books, and
hold their references to the answers the reading view gives.
"""
from __future__ import annotations

import copy
import json
import shutil
import unicodedata
from collections import Counter
from pathlib import Path

import pytest
from lxml import etree

from harness import schema, tei_book, tei_english
from harness.ns import TEI_NS
from harness.tei_book import LISTS as _LISTS
from harness.tests.test_generate import ruled

REPO = Path(__file__).resolve().parents[2]
BOOKS = ("bogoras-chukchee", "bogoras-materials")
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"
NS = {"t": TEI_NS}
LISTS = tuple(_LISTS.values())


def _el(xml: str):
    return etree.fromstring(f'<body xmlns="{TEI_NS}">{xml}</body>')


def _leaf(ref: str, xml: str, cut: str = "") -> tei_book.Leaf:
    return tei_book.Leaf(ref, list(_el(f'<pb xml:id="leaf-{ref}"/>{xml}')), cut)


def _joined(*leaves):
    problems: list[dict] = []
    out = tei_book.join(list(leaves), problems)
    body = _el("")
    body.extend(out)
    return body, problems


def _said(el) -> str:
    return " ".join("".join(el.itertext()).split())


# ------------------------------------------------------------------- the page turn


def test_a_paragraph_the_page_turn_cut_is_one_with_the_page_mark_inside():
    body, problems = _joined(_leaf("1-031", '<p part="I">He came</p>'),
                             _leaf("1-032", '<p part="F">home.</p><p>Next.</p>'))
    ps = body.findall("t:p", NS)
    assert [_said(p) for p in ps] == ["He came home.", "Next."]
    assert ps[0].find("t:pb", NS).get(XML_ID) == "leaf-1-032"
    assert ps[0].get("part") is None and problems == []


def test_a_paragraph_over_three_pages_is_one():
    body, _ = _joined(_leaf("1-031", '<p part="I">a</p>'),
                      _leaf("1-032", '<p part="M">b</p>'),
                      _leaf("1-033", '<p part="F">c</p>'))
    assert [_said(p) for p in body.findall("t:p", NS)] == ["a b c"]


def test_what_stands_between_the_halves_goes_in_where_it_stands():
    """A plate's leaf bound into a sentence, and the untranscribed stream above it."""
    body, _ = _joined(
        _leaf("1-031", '<p part="I">a</p>'),
        _leaf("1-032", '<figure xml:id="plate-I"/>'),
        _leaf("1-033", '<gap reason="not transcribed"/><p part="F">b</p>'))
    p = body.find("t:p", NS)
    assert [etree.QName(k).localname for k in p] == ["pb", "figure", "pb", "gap"]
    assert _said(p) == "a b"


def test_a_word_whose_end_was_all_that_ran_over_holds_the_page_mark():
    """The paragraph ends with the word, so nothing on the next page goes on with it."""
    body, problems = _joined(
        _leaf("1-071", "<p>they will show.</p>"),
        _leaf("1-072", '<gap reason="not transcribed"/><p>Next.</p>', cut="ow."))
    first, second = body.findall("t:p", NS)
    pb = first.find("t:pb", NS)
    assert pb.get("break") == "no" and pb.tail == "ow." and problems == []
    assert _said(first) == "they will show." and _said(second) == "Next."
    assert len(body.findall(".//t:pb", NS)) == 2


def test_a_word_the_page_turn_cut_holds_the_page_mark_where_it_was_cut():
    body, problems = _joined(_leaf("1-075", '<p part="I">they went seaward</p>'),
                             _leaf("1-076", '<p part="F">and back.</p>', cut="ward"))
    pb = body.find("t:p/t:pb", NS)
    assert pb.get("break") == "no"
    assert pb.getprevious() is None and pb.getparent().text == "they went sea"
    assert pb.tail.startswith("ward")
    assert _said(body.find("t:p", NS)) == "they went seaward and back."
    assert problems == []


def test_a_cut_word_inside_a_name_is_found_there():
    body, _ = _joined(
        _leaf("1-203", '<p part="I">at <name>St. Petersburg.</name></p>'),
        _leaf("1-204", '<p part="F">Then</p>', cut="burg."))
    assert body.find("t:p/t:name/t:pb", NS).tail == "burg."


def test_a_cut_word_may_run_over_into_the_text_after_its_element():
    body, problems = _joined(
        _leaf("1-156", '<p part="I">his <foreign>Torganra</foreign>.</p>'),
        _leaf("1-157", '<p part="F">Then</p>', cut="ganra."))
    pb = body.find("t:p/t:foreign/t:pb", NS)
    assert pb.getparent().text == "Tor" and pb.tail == "ganra"
    assert _said(body.find("t:p", NS)) == "his Torganra. Then" and problems == []


def test_a_cut_word_that_is_not_there_is_reported_and_the_mark_stands_after():
    body, problems = _joined(_leaf("1-075", '<p part="I">they went</p>'),
                             _leaf("1-076", '<p part="F">back.</p>', cut="ward"))
    assert body.find("t:p/t:pb", NS).get("break") is None
    assert [p["page"] for p in problems] == ["1-076"]


def test_a_quotation_is_joined_and_so_is_its_paragraph():
    body, _ = _joined(
        _leaf("1-031", '<quote next="#quote-1-032-1"><p>x</p><p part="I">a</p></quote>'),
        _leaf("1-032", '<quote xml:id="quote-1-032-1"><p part="F">b</p><p>y</p></quote>'))
    q = body.findall("t:quote", NS)
    assert len(q) == 1 and q[0].get("next") is None
    assert [_said(p) for p in q[0]] == ["x", "a b", "y"]


def test_a_quotation_that_resumes_at_a_new_paragraph_keeps_its_paragraphs_apart():
    body, _ = _joined(
        _leaf("1-031", '<quote next="#quote-1-032-1"><p>x</p></quote>'),
        _leaf("1-032", '<quote xml:id="quote-1-032-1"><p>y</p></quote>'))
    q, = body.findall("t:quote", NS)
    assert [etree.QName(k).localname for k in q] == ["p", "pb", "p"]


def test_a_lists_item_runs_on_only_where_it_is_linked():
    body, _ = _joined(
        _leaf("1-046", '<list next="#list-1-047-1"><item>a</item>'
                       '<item next="#item-1-047-1">b</item></list>'),
        _leaf("1-047", '<list xml:id="list-1-047-1"><item xml:id="item-1-047-1">c</item>'
                       '<item>d</item></list>'))
    items = body.findall("t:list/t:item", NS)
    assert [_said(i) for i in items] == ["a", "b c", "d"]


def test_halves_that_do_not_meet_are_reported_and_never_joined():
    body, problems = _joined(_leaf("1-031", '<p part="I">a</p>'),
                             _leaf("1-032", '<p>b</p>'))
    assert len(body.findall("t:p", NS)) == 2
    assert len(problems) == 1


def test_an_attribution_travels_to_the_end_of_its_text():
    body, _ = _joined(
        _leaf("1-058", '<p rend="attribution">Told by A.</p><p part="I">a</p>'),
        _leaf("1-059", '<p part="F">b</p><p>c</p>'
                       '<milestone unit="section" n="n2"/><p>d</p>'))
    kinds = [_said(e) or etree.QName(e).localname for e in body]
    assert kinds == ["pb", "a b", "c", "Told by A.", "milestone", "d"]


def test_an_attribution_the_book_sets_in_place_stays():
    body, _ = _joined(_leaf(
        "1-058", '<p rend="attribution in-place">Told by A.</p><p>c</p>'))
    assert [_said(e) for e in body.findall("t:p", NS)] == ["Told by A.", "c"]


# ------------------------------------------------------------------- the divisions

TOC = [{"id": "front.intro", "level": 0, "title": "Introductory", "page_start": 1},
       {"id": "chI", "level": 1, "chapter": "I", "number": "I", "title": "Names"},
       {"id": "chI.1", "level": 2, "chapter": "I", "title": "The Name"},
       {"id": "chII", "level": 1, "chapter": "II", "number": "II", "title": "Trade"}]


def _divided(xml: str, toc=TOC, level: int = 1):
    return tei_book.divide(list(_el(xml)), toc, level)


def _divided_from(xml: str, opens: dict):
    return tei_book.divide(list(_el(xml)), TOC, 1, "en", opens)


def test_leaves_with_a_page_of_their_own_after_a_chapter_are_no_part_of_it():
    front, body = _divided_from(
        '<milestone unit="chapter" n="chI"/><milestone unit="section" n="chI.1"/><p>a</p>'
        '<pb xml:id="leaf-1-359"/><p>names</p><pb xml:id="leaf-1-361"/>'
        '<milestone unit="chapter" n="chII"/><p>b</p>',
        {"leaf-1-359": {"id": "map", "title": "Map"}})
    assert not len(front)
    assert [(d.get(XML_ID), d.get("type")) for d in body] == [
        ("chI", "chapter"), ("map", "section"), ("chII", "chapter")]
    assert _said(body[1]) == "Map names" and "names" not in _said(body[0])


def test_the_contents_nests_the_divisions():
    front, body = _divided(
        '<pb/><p>before</p><milestone unit="chapter" n="chI"/>'
        '<milestone unit="section" n="chI.1"/><p>a</p>'
        '<milestone unit="chapter" n="chII"/><p>b</p>')
    assert _said(front) == "before"
    assert [(d.get(XML_ID), d.get("type")) for d in body] == [
        ("chI", "chapter"), ("chII", "chapter")]
    inner = body[0].find("t:div", NS)
    assert inner.get(XML_ID) == "chI.1" and inner.get("type") == "section"
    assert _said(inner.find("t:p", NS)) == "a"


def test_front_matter_begins_where_the_editor_or_the_contents_says():
    front, _ = _divided_from('<pb xml:id="leaf-1-015"/><p>a</p><closer>S.</closer>'
                             '<pb xml:id="leaf-1-021"/><p><label type="heading">INTRO'
                             '.</label></p><p>b</p>'
                             '<milestone unit="chapter" n="chI"/><p>c</p>',
                             {"leaf-1-015": {"id": "foreword", "title": "Foreword"},
                              "leaf-1-021": TOC[0]})
    assert [(d.get(XML_ID), _said(d.find("t:head", NS))) for d in front] == [
        ("foreword", "Foreword"), ("front.intro", "INTRO.")]


def test_a_part_the_editor_calls_otherwise_than_its_page_has_both():
    """The lists of the map's names are headed EXPLANATORY NOTE, which says nothing of what
    they are; the editor lists them as Place Names."""
    names = {"id": "place-names", "title": "Place Names", "called": True}
    page = '<pb xml:id="leaf-1-359"/><p><label type="heading">{}</label></p><p>b</p>'
    page += '<milestone unit="chapter" n="chI"/><p>c</p>'
    front, _ = _divided_from(page.format("EXPLANATORY NOTE."), {"leaf-1-359": names})
    assert [(h.get("type"), _said(h)) for h in front[0].findall("t:head", NS)] == [
        ("supplied", "Place Names"), (None, "EXPLANATORY NOTE.")]
    front, _ = _divided_from(page.format("PLACE NAMES."), {"leaf-1-359": names})
    assert [_said(h) for h in front[0].findall("t:head", NS)] == ["PLACE NAMES."]


def test_a_text_that_opens_no_heading_is_all_body():
    front, body = _divided("<p>a</p>")
    assert not len(front) and _said(body) == "a"


def test_a_page_mark_just_before_a_heading_goes_in_with_it():
    _, body = _divided('<milestone unit="chapter" n="chI"/><p>a</p>'
                       '<pb xml:id="leaf-1-055"/><milestone unit="chapter" n="chII"/>'
                       '<p>b</p>')
    assert body[1].find("t:pb", NS) is not None
    assert body[0].find("t:pb", NS) is None


def test_a_leaf_that_is_no_text_page_is_not_drawn_into_the_heading_after_it():
    front, body = _divided('<pb type="blank"/><pb/><milestone unit="chapter" n="chI"/>'
                           '<p>a</p>')
    assert len(front.findall("t:pb", NS)) == 1 and len(body[0].findall("t:pb", NS)) == 1


def test_a_division_no_page_opens_is_made_for_what_it_holds():
    """The *Materials*' Sections: in the Contents, over texts that have a heading."""
    toc = [{"id": "secI", "level": 1, "number": "I", "title": "Texts"},
           {"id": "n1", "level": 2, "number": "1", "title": "Tale"}]
    _, body = _divided('<milestone unit="section" n="n1"/><p>a</p>', toc, 2)
    assert body[0].get(XML_ID) == "secI" and _said(body[0].find("t:head", NS)) == "I. Texts"
    assert body[0].find("t:div", NS).get(XML_ID) == "n1"


def test_a_heading_the_page_does_not_print_is_supplied_from_the_contents():
    _, body = _divided('<milestone unit="chapter" n="chII"/><p>b</p>')
    head = body[0].find("t:head", NS)
    assert _said(head) == "II. Trade" and head.get("resp") == "#mz"


def test_a_heading_run_into_its_paragraph_stays_in_it_and_is_not_said_twice():
    _, body = _divided('<milestone unit="chapter" n="chI"/><milestone unit="section" '
                       'n="chI.1"/><p><label>THE NAME.</label> — It is</p>')
    div = body[0].find("t:div", NS)
    assert div.find("t:head", NS) is None
    assert div.find("t:p/t:label", NS) is not None


def test_two_headings_run_into_one_paragraph_are_neither_said_twice():
    """`WARS. Seventeenth Century Wars. — Soon after`: a section and its first subsection."""
    two = ('<milestone unit="chapter" n="chI"/><milestone unit="section" n="chI.1"/>'
           '<milestone unit="subsection" n="chI.2"/><p>{}<label>Of Men.</label> — It is</p>')
    toc = [*TOC[:3], {"id": "chI.2", "level": 3, "chapter": "I", "title": "Of Men"}, TOC[3]]
    _, body = _divided(two.format("<label>THE NAME.</label> "), toc)
    outer = body[0].find("t:div", NS)
    assert outer.find("t:head", NS) is None and _said(outer) == "THE NAME. Of Men. — It is"
    _, body = _divided(two.format(""), toc)              # the page prints the inner alone
    assert _said(body[0].find("t:div", NS)) == "The Name Of Men. — It is"


def test_a_heading_on_a_line_of_its_own_is_the_head():
    _, body = _divided('<milestone unit="chapter" n="chII"/>'
                       '<p><label>TRADE.</label><ref type="note" n="1">¹</ref></p><p>b</p>')
    heads = body[0].findall("t:head", NS)
    assert [_said(h) for h in heads] == ["TRADE.¹"]
    assert [_said(p) for p in body[0].findall("t:p", NS)] == ["b"]


def test_a_chapters_heading_kept_for_its_note_is_worded_as_the_others_are():
    """The pages drop `II. — TRADE.`, which the Contents say; chapter XXIII's has a footnote."""
    _, body = _divided('<milestone unit="chapter" n="chII"/><p><label>II. — TRADE.</label>'
                       '<ref type="note" n="1">¹</ref></p><p>b</p>')
    head, = body[0].findall("t:head", NS)
    assert _said(head) == "II. Trade¹" and head.get("type") == tei_book.SUPPLIED
    assert head.find("t:ref", NS) is not None


def test_a_texts_number_and_title_lines_are_its_heads():
    toc = [{"id": "n1", "level": 1, "number": "1", "title": "Tale"}]
    _, body = _divided('<milestone unit="section" n="n1"/><p>1.</p>'
                       '<p><label type="heading">Lead</label></p><gap/>'
                       '<p><label>Tale.</label></p><p>a</p>', toc)
    assert [_said(h) for h in body[0].findall("t:head", NS)] == ["1.", "Lead", "Tale."]


def test_the_first_of_a_row_of_smaller_headings_is_no_head_of_the_section_above():
    """`TRANSLATIONS OF INCANTATIONS.`, then `1. INCANTATIONS FOR TAMING …`, the first of
    fourteen ruled headings that no milestone opens."""
    _, body = _divided('<milestone unit="chapter" n="chI"/><p><label>THE NAME.</label></p>'
                       '<p><label type="heading">1. ONE.</label></p><p>a</p>'
                       '<p><label type="heading">2. TWO.</label></p><p>b</p>')
    assert [_said(h) for h in body[0].findall("t:head", NS)] == ["THE NAME."]
    assert [_said(p) for p in body[0].findall("t:p", NS)] == ["1. ONE.", "a", "2. TWO.", "b"]


def test_two_sets_of_notes_to_one_text_are_told_apart():
    """The *Materials*' text 29 is two tales, `а)` and `b)`, each with its notes from 1."""
    def note(n, label):
        return (f'<ab type="commentary"><note type="commentary" n="{n}">'
                f'<label>{label}</label> x</note></ab>')
    text = _el('<div type="section" xml:id="n29">' + note(1, "а) 1 (стр. 1).")
               + note(2, "2 (стр. 10).") + note(1, "b) 1 (стр. 6).")
               + note(2, "2 (стр. 6).") + '</div><div type="section" xml:id="n30">'
               + note(1, "1 (стр. 2).") + "</div>")
    problems: list[dict] = []
    tei_book._commentary(text, 2, problems)
    assert [n.get(XML_ID) for n in text.iter(f"{{{TEI_NS}}}note")] == [
        "c-n29-a-1", "c-n29-a-2", "c-n29-b-1", "c-n29-b-2", "c-n30-1"]
    assert problems == []


# ------------------------------------------------------------------ the live books


@pytest.fixture(scope="module", params=BOOKS)
def built(request):
    root = REPO / "jesup" / request.param
    if not any((root / "tei").glob("*-1-*.xml")):
        pytest.skip("no pages generated here")
    return root, tei_book.build(root)


def test_the_book_is_tei_and_every_pointer_in_it_lands(built):
    root, got = built
    assert schema.check(got.doc, root) == []
    ids = Counter(got.doc.xpath("//@xml:id"))
    assert [i for i, n in ids.items() if n > 1] == []
    aims = {t[1:] for t in got.doc.xpath("//@target | //@corresp | //@next | //@ana")
            for t in t.split() if t.startswith("#")}
    assert aims - set(ids) == set()


def test_no_word_of_any_page_is_lost_or_said_twice(built):
    """Counted, since an attribution moves and the notes stand at their chapter's end."""
    from harness import tei_html
    from harness.layout import page_files
    root, got = built
    pages: Counter = Counter()
    # A chapter's heading kept for its note, which the book words as the Contents do.
    reworded = {tei_book._letters(_said(h)) for h in got.doc.xpath(
        "//t:head[@type='supplied'][t:ref]", namespaces=NS)}
    for p in page_files(root / "tei", ".xml", root):
        body = etree.parse(str(p)).find(f".//{{{TEI_NS}}}body")
        etree.strip_tags(body, etree.Comment)
        for el in body.findall("t:p[t:label]", NS):
            if tei_book._letters(_said(el)) in reworded:
                tei_book.remove(el)
        pages.update("".join(tei_book.spaced(body)).split())
    text = copy.deepcopy(tei_english.one(got.doc, "ru").find(f"{{{TEI_NS}}}text"))
    for el in text.xpath("//t:note[@type='editorial']", namespaces=NS):
        tei_book.remove(el)                     # the editor's words, on no page
    for el in text.xpath("//t:graphic/t:desc", namespaces=NS):
        tei_book.remove(el)                     # what a picture shows, printed on none
    for el in text.xpath("//t:head[@type='supplied'] | //t:div[@type='contents'] | //t:back",
                         namespaces=NS):
        tei_book.remove(el)
    for el in text.xpath(f"t:front/t:div[{' or '.join(f'@type={t!r}' for t in LISTS)}]",
                         namespaces=NS):
        tei_book.remove(el)
    # What a leaf with no page of its own shows: a plate's pictures and their captions.
    bare = set(tei_html.exempt(root))
    for el in text.xpath("//t:figure[@xml:id]", namespaces=NS):
        ref = el.get(XML_ID).removeprefix("fig-").rsplit("-", 1)[0]
        if (el.get("type") == "plate" or ref in bare) and el.getparent() is not None:
            tei_book.remove(el)
    joined = Counter("".join(tei_book.spaced(text)).split())
    assert not pages - joined, (pages - joined).most_common(12)
    assert not joined - pages, (joined - pages).most_common(12)


def test_every_word_a_page_turn_cut_is_marked_where_it_was_cut(built):
    from harness import tei_html
    from harness.text import book, held
    root, got = built
    with held():
        cut = {r for r in tei_html.readable(root) if book(root).page(r)["turns"]}
    marked = {p.get(XML_ID).removeprefix("leaf-")
              for p in got.doc.xpath("//t:pb[@break='no']", namespaces=NS)}
    # A turn between halves that do not meet is left as the pages have it.
    apart = {p["page"] for p in got.problems}
    assert cut and cut - apart == marked


def test_the_book_and_the_reading_view_point_a_picture_reference_at_the_same_place(built):
    from harness import targets, tei_html
    from harness.web import edition, stores
    root, got = built
    if not stores.loi_run(root):
        pytest.skip("this text prints no List of Illustrations")
    want: Counter = Counter()
    for r in edition.figref_census(root, tei_html.readable(root))["rows"]:
        if r["state"] == "link":
            kind, _, number = r["prints"].partition(" ")
            want[targets.plate_id(number) if kind == "Plate" and "," not in number
                 else targets.figure_id(r["points_at"].split()[0])] += 1
    have = Counter(t[1:] for t in got.doc.xpath(
        "//t:text//t:ref[@type='figure' or @type='plate']/@target", namespaces=NS))
    assert have == want


def test_every_entity_named_in_the_text_has_its_record(built):
    _, got = built
    named = {i for r in got.doc.xpath("//t:text//@ref", namespaces=NS) for i in r.split()}
    from harness.targets import entity_id
    records = set(got.doc.xpath("//t:standOff//@xml:id", namespaces=NS))
    assert {entity_id(i) for i in named} <= records


# ------------------------------------------------------------------ a leaf that is a map

FOLDED = {"id": "map", "title": "Map", "under": "part-1", "refs": ["1-022"], "pictures": [
    {"key": "whole", "caption": "Map of the tribes", "shows": "A map in colour."},
    {"key": "mouth", "caption": "Mouth of the Kolyma", "shows": "An inset.",
     "box": [10, 20, 30, 40]}]}


def _folded(root: Path, run: dict) -> Path:
    from harness.zones import set_splits
    _page(root, "<p>Names.</p>")
    set_splits({"1-022": "map"}, root)
    (root / "edition").mkdir(exist_ok=True)
    (root / "edition" / "runs.json").write_text(json.dumps({"runs": [], "text_runs": [
        {"id": "place-names", "title": "Place Names", "refs": ["1-021"]}, run]}))
    return root


def test_the_folded_map_is_a_part_of_its_own_with_its_pictures(small):
    """It stood unseen at the end of the list of its names, where two links led."""
    doc = tei_book.build(_folded(small, FOLDED)).doc
    part, = doc.xpath("//t:div[@xml:id='map']", namespaces=NS)
    assert _said(part.find("t:head", NS)) == "Map"
    assert part.find("t:pb", NS).get(XML_ID) == "leaf-1-022"
    whole, mouth = part.findall("t:figure", NS)
    assert _said(whole.find("t:figDesc", NS)) == "Map of the tribes"
    urls = [f.find("t:graphic", NS).get("url") for f in (whole, mouth)]
    assert urls[0].endswith("/leaf/1-022.png") and urls[1] == urls[0] + "#xywh=10,20,30,40"
    said = mouth.find("t:graphic/t:desc", NS)
    assert (said.text, said.get("type"), said.get("resp")) == ("An inset.", "alt", "#llm")
    assert schema.check(doc, small) == []


def test_a_map_with_no_pictures_named_heads_no_empty_part(small):
    doc = tei_book.build(_folded(small, {k: v for k, v in FOLDED.items() if k != "pictures"})).doc
    assert doc.xpath("//t:div[@xml:id='map']", namespaces=NS) == []


# ---------------------------------------------------------------------- the lexicon

OWNER, OWNERS, CHIEF = "êˊtɪn", "êˊtɪnvɪt", "eˊrɪm"


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def _page(root: Path, body: str, ref: str = "1-021") -> None:
    (root / "tei" / f"chukchi-{ref}.xml").write_text(_nfd(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc/></teiHeader><text xml:lang="en">'
        f'<body><pb n="{int(ref[2:]) - 20}"/>{body}</body></text></TEI>'), encoding="utf-8")


def _ckt(form: str, resp: str = "#llm", lang: str = "ckt") -> str:
    return f'<foreign xml:lang="{lang}" resp="{resp}">{form}</foreign>'


@pytest.fixture
def native(small: Path) -> Path:
    """`small`, made a text that sets native words and has a dictionary."""
    from conftest import write_project
    write_project(small)
    _page(small, f"<p>The {_ckt(OWNERS)} came, said the {_ckt(OWNER)}’s son.</p>")
    ruled(small, "dictionary", f"{OWNER} | | owner | the master of a herd",
          f"{OWNERS} | {OWNER} | plural | |")
    return small


def _entry(root: Path, form: str):
    from harness.targets import word_id
    doc = tei_book.build(root).doc
    assert schema.check(doc, root) == []
    got = doc.xpath(f"//t:back//t:entry[@xml:id='{word_id(_nfd(form))}']", namespaces=NS)
    assert len(got) < 2
    return got[0] if got else None


def _refs(entry, kind: str) -> list[tuple[str, str]]:
    return [(r.get("target"), _said(r)) for r in entry.xpath(
        f"t:xr[@type='{kind}']/t:ref", namespaces=NS)]


def test_a_native_word_points_at_its_entry(native):
    from harness.targets import word_id
    doc = tei_book.build(native).doc
    aims = [f.get("corresp") for f in doc.iter(f"{{{TEI_NS}}}foreign")
            if next(f.iterancestors(f"{{{TEI_NS}}}body"), None) is not None]
    assert aims == [f"#{word_id(_nfd(OWNERS))}", f"#{word_id(_nfd(OWNER))}"]


def test_the_words_stand_in_the_order_the_website_has_them(native):
    """The 1900 book's letters among the Latin ones: `ӈ` was no letter to the sorter, and
    `ӈа́нко` stood under A."""
    forms = ["ӈа́нко", "Ӄаӄа́", "а́ма", "ђо́lђо"]
    _page(native, "<p>" + ", ".join(map(_ckt, forms)) + ".</p>")
    ruled(native, "language", *(f"{f} | ckt" for f in forms))
    doc = tei_book.build(native).doc
    said = [_said(o) for o in doc.iterfind(f".//{{{TEI_NS}}}entry/{{{TEI_NS}}}form/{{{TEI_NS}}}orth")]
    assert [f for f in said if f in map(_nfd, forms)] == [
        _nfd(f) for f in ("а́ма", "ђо́lђо", "ӈа́нко", "Ӄаӄа́")]


def test_an_entry_says_what_the_card_says(native):
    e = _entry(native, OWNER)
    assert _said(e.find("t:form/t:orth", NS)) == _nfd(OWNER)
    assert e.find("t:form/t:orth", NS).get(LANG) == "ckt"
    sense = e.find("t:sense", NS)
    assert sense.get("resp") == "#llm"
    assert (_said(sense.find("t:gloss", NS)), _said(sense.find("t:def", NS))) == (
        "“owner”", "the master of a herd")


def test_a_native_word_in_a_meaning_points_at_its_entry(native):
    from harness.targets import word_id
    ruled(native, "dictionary", f"{OWNER} | | owner | not the {CHIEF} of a herd",
          f"{OWNERS} | {OWNER} | plural | |", f"{CHIEF} | | strong man | a chief")
    _page(native, f"<p>The {_ckt(OWNERS)} came, and the {_ckt(CHIEF)}.</p>")
    said = _entry(native, OWNER).find("t:sense/t:def", NS)
    assert _said(said) == _nfd(f"not the {CHIEF} of a herd")
    assert [(r.get("target"), r.get("resp")) for r in said] == [
        (f"#{word_id(_nfd(CHIEF))}", "#mz")]


def test_a_word_of_several_languages_names_them(native):
    ruled(native, "language", f"{OWNER} | ckt kpy")
    _page(native, f"<p>The {_ckt(OWNER, lang='mul')} came.</p>")
    said = _entry(native, OWNER).findall("t:form/t:orth", NS)
    assert [(o.get(LANG), o.get("resp")) for o in said] == [("ckt", "#llm"), ("kpy", "#llm")]


def test_the_word_a_plural_is_of_has_an_entry_though_no_page_sets_it(native):
    _page(native, f"<p>The {_ckt(OWNERS)} came.</p>")
    from harness.targets import word_id
    e = _entry(native, OWNERS)
    assert _said(e.find("t:gramGrp/t:gram", NS)) == "plural" and e.find("t:sense", NS) is None
    assert _refs(e, "form-of") == [(f"#{word_id(_nfd(OWNER))}", _nfd(OWNER))]
    assert _entry(native, OWNER) is not None


def test_a_russian_ending_is_not_part_of_the_word(native):
    from harness.targets import word_id
    ending = f"{OWNER}’а"
    (native / "config" / "marks.json").write_text(json.dumps(
        {"contrasts": [], "_none": "a test's", "rare_max_pct": 1.0,
         "min_types": 1, "stem_boundary": "’"}))
    keying = native / "config" / "keying.json"
    keying.write_text(json.dumps(
        json.loads(keying.read_text()) | {"prose_alphabet": {"Cyrl": "а"}}))
    _page(native, f"<p>{_ckt(ending)}</p>")
    doc = tei_book.build(native).doc
    assert doc.find(f".//{{{TEI_NS}}}body//{{{TEI_NS}}}foreign").get(
        "corresp") == f"#{word_id(_nfd(OWNER))}"


def test_a_phrase_has_an_entry_and_the_entries_of_its_words_point_at_it(native):
    from harness.targets import word_id
    phrase = f"{OWNER} {CHIEF}"
    ruled(native, "dictionary", f"{OWNER} | | owner |", f"{phrase} | | “master chief” |")
    _page(native, f'<p><phr resp="#llm">{_ckt(OWNER)}\n{_ckt(CHIEF)}</phr></p>')
    e = _entry(native, phrase)
    assert _said(e.find("t:sense/t:gloss", NS)) == "“master chief”"
    for word in (OWNER, CHIEF):
        assert _refs(_entry(native, word), "in-phrase") == [
            (f"#{word_id(_nfd(phrase))}", _nfd(phrase))]


def test_a_phrases_entry_points_at_its_words(native):
    from harness.targets import word_id
    phrase = f"{OWNER} {CHIEF}"
    ruled(native, "dictionary", f"{phrase} | | “master chief” |")
    _page(native, f'<p><phr resp="#llm">{_ckt(OWNER)} {_ckt(CHIEF)}</phr></p>')
    assert _refs(_entry(native, phrase), "has-word") == [
        (f"#{word_id(_nfd(w))}", _nfd(w)) for w in (OWNER, CHIEF)]


@pytest.mark.parametrize("body", [
    "<figure><figDesc>Fig. 1. {} {} (“master chief”).</figDesc></figure>",
    "<figure><figDesc>Fig. 1.<list><item>{} {} (“master chief”)</item></list></figDesc></figure>",
    '<lg type="interlinear"><l><seg>“{}</seg> <seg>{}</seg>;”</l><l>master chief</l></lg>'])
def test_a_phrase_of_a_caption_or_an_interlinear_has_its_entry_and_its_page(native, body):
    """No `<phr>` is round it: TEI takes none in a caption, and a gloss parts its words."""
    from harness.epub.back import mentions
    from harness.targets import word_id
    phrase = f"{OWNER} {CHIEF}"
    ruled(native, "dictionary", f"{phrase} | | “master chief” |")
    _page(native, body.format(_ckt(OWNER), _ckt(CHIEF)) + "<p>So.</p>")
    to = word_id(_nfd(phrase))
    assert _said(_entry(native, phrase).find("t:sense/t:gloss", NS)) == "“master chief”"
    for word in (OWNER, CHIEF):
        assert _refs(_entry(native, word), "in-phrase") == [(f"#{to}", _nfd(phrase))]
    assert mentions(tei_book.build(native).doc)[to] == ["1-021"]


def test_words_a_caption_parts_are_no_phrase(native):
    phrase = f"{OWNER} {CHIEF}"
    ruled(native, "dictionary", f"{phrase} | | “master chief” |")
    _page(native, f"<figure><figDesc>{_ckt(OWNER)} or {_ckt(CHIEF)}</figDesc></figure><p>So.</p>")
    assert _entry(native, phrase) is None


def test_another_spelling_of_a_phrase_has_an_entry_pointing_at_the_phrase(native):
    from harness.targets import word_id
    phrase, other = f"{OWNER} {CHIEF}", f"{OWNERS} {CHIEF}"
    ruled(native, "dictionary", f"{phrase} | | “master chief” |", f"{other} | {phrase} | |")
    _page(native, f'<p><phr resp="#llm">{_ckt(OWNERS)} {_ckt(CHIEF)}</phr></p>')
    assert _refs(_entry(native, other), "spelling-of")[0][0] == f"#{word_id(_nfd(phrase))}"
    assert _entry(native, phrase) is not None


def test_a_form_ruled_not_native_has_no_entry(native):
    """German out of a span, and a handle the language table rules no foreign word."""
    ruled(native, "language", f"{OWNER} | none")
    _page(native, f'<p>{_ckt("Hälfte", lang="de")} <foreign index="1">{OWNER}</foreign></p>')
    doc = tei_book.build(native).doc
    assert doc.find(f".//{{{TEI_NS}}}back") is None
    assert not doc.xpath("//t:body//t:foreign/@corresp", namespaces=NS)


def test_a_misprints_form_has_no_entry_and_its_correction_has(native):
    _page(native, f"<p><choice><sic>{_ckt(CHIEF)}</sic>"
                  f'<corr resp="#llm">{_ckt(OWNER)}</corr></choice></p>')
    assert _entry(native, CHIEF) is None and _entry(native, OWNER) is not None


def test_ipa_is_there_only_where_every_letter_resolved(native):
    from harness.ipa import impute
    unread = "□□"
    _page(native, f"<p>{_ckt(OWNER)} {_ckt(unread)}</p>")
    pron = _entry(native, OWNER).find("t:form/t:pron", NS)
    assert (pron.text, pron.get("resp")) == (impute(OWNER).ipa, "#mz")
    assert _entry(native, unread).find("t:form/t:pron", NS) is None


@pytest.mark.parametrize("status, resp", [("proposed", "#llm"), ("ratified", "#ed")])
def test_an_unapproved_note_is_llm_and_an_approved_one_ed(native, status, resp):
    ruled(native, "dictionary", f"{OWNERS} | | | | | | Said of *many* (1-021).", status=status)
    e = _entry(native, OWNERS)
    note = e.find("t:note", NS)
    assert (note.get("type"), note.get("resp")) == ("editor", resp)
    assert _said(note) == "Said of many (p. 1)."
    assert note.find(".//t:ref", NS).get("target") == "#leaf-1-021"


def test_a_word_that_names_an_entry_points_at_its_record(native):
    _entity(native, "person:owner", "The Owner", OWNER)
    assert _refs(_entry(native, OWNER), "names") == []      # no page names it: no record
    _page(native, f'<p><rs ref="person:owner" resp="#mz">{_ckt(OWNER)}</rs></p>')
    assert _refs(_entry(native, OWNER), "names") == [("#person.owner", "The Owner")]


# ------------------------------------------------------------- the editor's annotations


def test_a_note_run_over_joins_the_page_befores_last_note(native):
    """The print sets it above the page's own notes and `tei generate` below them (`2-039`,
    `3-147`): either way it is the rest of the note the page before broke off."""
    note = lambda n, said: f'<note{f' n="{n}"' if n else ""} place="bottom">{said}</note>'
    for ref, foot in (("1-022", note("1", "Own.") + note("", "to Paren.")),
                      ("1-023", note("", "<p>to Itkana.</p>") + note("1", "Mine."))):
        _page(native, "<p>a</p>" + note("1", "First.") + note("2", "It belongs"))
        _page(native, f"<p>b</p>{foot}", ref)
        notes = {n.get(XML_ID): _said(n) for n in _whole(native).doc.xpath(
            "//t:text//t:note[@place='bottom']", namespaces=NS)}
        (native / "tei" / f"chukchi-{ref}.xml").unlink()
        own = "Own." if ref == "1-022" else "Mine."
        rest = "to Paren." if ref == "1-022" else "to Itkana."
        assert notes == {"note-1-021-1": "First.", "note-1-021-2": f"It belongs {rest}",
                         f"note-{ref}-1": own}


def test_a_divided_note_run_over_says_where_the_page_turns(native):
    """`1-048` of the *Materials*: paragraphs, with nothing to join a half onto."""
    _page(native, '<p>a</p><note n="1" place="bottom"><p>The ticket.</p></note>')
    _page(native, '<p>b</p><note place="bottom"><p>The decree.</p></note>', "1-022")
    note, = _whole(native).doc.xpath("//t:text//t:note[@place='bottom']", namespaces=NS)
    assert [(etree.QName(k).localname, k.get("corresp")) for k in note] == [
        ("p", None), ("anchor", "#leaf-1-022"), ("p", None)]


def _entity(root: Path, ident: str, title: str, alias: str = "") -> None:
    cls, slug = ident.split(":")
    row = f"| {alias} | | yes | |\n" if alias else ""
    p = root / "edition" / "entities" / cls / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_nfd(f"# {ident} — {title}\n\n- by: ed\n- review: ed\n\n## aliases\n\n"
                      f"| form | lang | auto | note |\n|---|---|---|---|\n{row}\n"
                      "## gloss\n\n(unwritten)\n"), encoding="utf-8")


def _annotate(root: Path, ident: str, *attaches: str, status: str = "approved",
              summary: str = "In short.", full: str = "", links: str = "",
              image: str = "") -> None:
    cls, slug = ident.split(":")
    p = root / "edition" / "annotations" / cls / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    at = "".join(f"- attaches: {a}\n" for a in attaches)
    rows = ("## links\n\n| alias | url | title | note |\n|---|---|---|---|\n"
            f"{links}\n\n") if links else ""
    p.write_text(f"# {ident} — About it\n\n- status: {status}\n{at}{image}\n{rows}"
                 f"## summary\n\n{summary}\n\n## full\n\n{full}\n", encoding="utf-8")


@pytest.fixture
def annotated(native: Path) -> Path:
    """`native` with a chapter, a named person and a notice on the chapter, the page and
    the person."""
    (native / "edition").mkdir(exist_ok=True)
    (native / "edition" / "toc.json").write_text(json.dumps([
        {"id": "chI", "level": 1, "chapter": "I", "number": "I", "title": "Names",
         "page_start": 1}]))
    _entity(native, "person:owner", "The Owner")
    _page(native, '<milestone unit="chapter" n="chI"/><p>Said of '
                  '<rs ref="person:owner" resp="#mz">him</rs>.</p>')
    _annotate(native, "notice:one", "toc:chI", "page:1-021", "entity:person:owner")
    return native


def _whole(root: Path):
    got = tei_book.build(root)
    assert schema.check(got.doc, root) == []
    return got


def _ana(doc, ident: str) -> str | None:
    el, = doc.xpath(f"//*[@xml:id='{ident}']")
    return el.get("ana")


def test_each_target_points_at_the_annotation(annotated):
    doc = _whole(annotated).doc
    assert {_ana(doc, i) for i in ("chI", "leaf-1-021", "person.owner")} == {"#notice.one"}
    div, = doc.xpath("//t:back//t:div[@xml:id='notice.one']", namespaces=NS)
    assert (div.get("type"), div.get("resp"), _said(div.find("t:head", NS))) == (
        "notice", "#ed", "About it")
    assert _said(div.find("t:div[@type='summary']", NS)) == "In short."


def test_two_annotations_on_one_page_are_both_in_its_ana(annotated):
    _annotate(annotated, "supplement:two", "page:1-021")
    assert _ana(_whole(annotated).doc, "leaf-1-021") == "#notice.one #supplement.two"


def test_an_unapproved_annotation_is_not_in_the_file(annotated):
    _annotate(annotated, "notice:one", "toc:chI", status="proposed")
    got = _whole(annotated)
    assert not got.doc.xpath("//t:div[@type='notice'] | //@ana", namespaces=NS)
    assert got.counts["annotations"] == 0


def test_an_annotation_on_a_section_the_book_lacks_is_listed(annotated):
    _annotate(annotated, "notice:one", "toc:chX")
    got = _whole(annotated)
    assert "notice:one on toc:chX" in [p["what"] for p in got.problems]
    assert got.doc.xpath("//t:div[@type='notice']", namespaces=NS)


def test_an_entity_only_an_annotation_names_has_its_record(annotated):
    _entity(annotated, "person:other", "The Other")
    _annotate(annotated, "notice:one", "toc:chI", full="### On him\n\nSee [[person:other]].")
    doc = _whole(annotated).doc
    assert doc.xpath("//t:standOff//*[@xml:id='person.other']", namespaces=NS)
    full, = doc.xpath("//t:div[@type='full']", namespaces=NS)
    assert full.find(".//t:ref", NS).get("target") == "#person.other"
    assert _said(full.find("t:p/t:label", NS)) == "On him"


def test_a_scan_named_bare_in_an_annotation_is_a_reference_to_its_leaf(annotated):
    _annotate(annotated, "notice:one", "toc:chI",
              summary="So he says (1-021), and not (1-999).")
    doc = _whole(annotated).doc
    refs = doc.xpath("//t:div[@type='summary']//t:ref", namespaces=NS)
    assert [(r.get("target"), r.text) for r in refs] == [("#leaf-1-021", "p. 1")]


def test_a_range_of_pages_in_an_annotation_is_not_a_scan(annotated):
    _annotate(annotated, "notice:one", "toc:chI",
              summary="Marett, pp. 1-021, p.1-021. In camp. 1-021 says so.")
    ref, = _whole(annotated).doc.xpath("//t:div[@type='summary']//t:ref", namespaces=NS)
    assert ref.tail == " says so."


def test_an_annotations_links_and_picture_come_with_it(annotated):
    _annotate(annotated, "supplement:two", "page:1-021", summary="See [[film]].",
              links="| film | https://a.example/b?c=1&d=2 | A *Film* | an hour |",
              image="- image: file:edition/images/a.jpg\n- image-source: https://a.example/p\n"
                    "- image-caption: A house.\n")
    div, = _whole(annotated).doc.xpath("//t:div[@xml:id='supplement.two']", namespaces=NS)
    assert _said(div.find("t:div[@type='summary']", NS)) == "See A Film."
    item = div.find(".//t:list[@type='links']/t:item", NS)
    assert item.find("t:ref", NS).get("target") == "https://a.example/b?c=1&d=2"
    assert _said(item) == "A Film, an hour"
    assert div.find("t:figure/t:graphic", NS).get("url").endswith(
        "/annotation/supplement/two/image-1920.jpg")
    assert _said(div.find("t:figure", NS)) == "A house."


# ------------------------------------------------------- what an entry shows on the site


def _shown(root: Path, ident: str) -> dict[str, tuple]:
    """`{picture or map: (its rank, its address, what is said under it)}`."""
    rec, = _whole(root).doc.xpath(f"//t:standOff//*[@xml:id='{ident}']", namespaces=NS)
    return {n.get("type"): (n.get("resp"), n.find(".//t:graphic", NS).get("url"),
                            _said(n.find("t:figure", NS)))
            for n in rec.findall("t:note", NS) if n.get("type") in ("picture", "map")}


def _fields(root: Path, ident: str, fields: str) -> None:
    cls, slug = ident.split(":")
    p = root / "edition" / "entities" / cls / f"{slug}.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "- by: ed\n- review: ed\n", f"- by: ed\n- review: ed\n{fields}", 1), encoding="utf-8")


def test_an_entry_shows_the_picture_its_card_does_at_its_rank_with_its_credit(annotated):
    from harness.tests.test_pictures import _ledger, _row
    _ledger(annotated, {"Q1": "A.jpg"}, {"A.jpg": _row(licence="CC BY 4.0", artist="Jane Doe",
                                                      licence_url="https://cc.example/by")})
    _fields(annotated, "person:owner", "- link: wikidata:Q1\n")
    rank, url, said = _shown(annotated, "person.owner")["picture"]
    assert (rank, url) == (
        "#mz", "https://commons.wikimedia.org/wiki/Special:FilePath/A.jpg?width=1920")
    assert said == "Jane Doe · CC BY 4.0 · Wikimedia Commons, via Wikidata"


def test_a_picture_an_editor_chose_is_the_editors(annotated):
    _fields(annotated, "person:owner", "- image: file:edition/images/a.jpg\n"
            "- image-source: https://a.example/p\n- image-caption: The owner.\n")
    rank, url, said = _shown(annotated, "person.owner")["picture"]
    assert (rank, said) == ("#ed", "The owner.")
    assert url.endswith("/entity/person/owner/image-1920.jpg")


def test_a_place_the_atlas_draws_has_its_map_and_one_it_does_not_has_none(
        annotated, monkeypatch):
    monkeypatch.setattr(tei_book, "map_shows", tei_book.on_the_map)       # no land here
    _entity(annotated, "place:camp", "The Camp")
    _fields(annotated, "place:camp", "- geo: 64.5 177.5\n")
    _page(annotated, '<p><rs ref="place:camp" resp="#mz">x</rs> '
                     '<rs ref="person:owner" resp="#mz">y</rs></p>')
    rank, url, said = _shown(annotated, "place.camp")["map"]
    assert (rank, said) == ("#mz", "The Camp, on the map")
    assert url.endswith("/map/place/camp.png")
    _entity(annotated, "land:shore", "The Shore")
    _fields(annotated, "place:camp", "- within: land:shore\n")
    assert _shown(annotated, "place.camp")["map"][2] == "The Camp, within The Shore"
    assert _shown(annotated, "person.owner") == {}


@pytest.mark.parametrize(("ident", "says"), [
    ("place:uelen", "Uelen, within Chukchi Peninsula"),
    ("people:naukans", "Naukans, within Siberian Yupik"),       # hung by `part-of:`
    ("people:koryak", "Koryak, on the map"),
    ("place:khatyrka", "Khatyrka, within Khatyrka (river)")])
def test_a_map_says_what_it_shows_and_what_that_is_in(ident, says):
    from harness import entities
    assert entities.map_text(ident, entities.load(REPO / "jesup" / "bogoras-chukchee")) == says


def _descs(el) -> list[tuple]:
    return [(d.get("type"), d.get("resp"), d.text) for d in el.iter(f"{{{TEI_NS}}}desc")]


def test_a_picture_carries_what_it_shows_at_its_rank(annotated):
    from harness.tests.test_pictures import _ledger, _row
    _ledger(annotated, {"Q1": "A.jpg"}, {"A.jpg": _row()})
    _fields(annotated, "person:owner", "- link: wikidata:Q1\n")
    ruled(annotated, "picture_text", "commons:A.jpg | A man in furs. | A man in furs, seated.")
    rec, = _whole(annotated).doc.xpath("//t:standOff//*[@xml:id='person.owner']", namespaces=NS)
    assert _descs(rec) == [("alt", "#llm", "A man in furs."),
                           ("longer", "#llm", "A man in furs, seated.")]
    ruled(annotated, "picture_text", "commons:A.jpg | A man in furs. | ", by="ed")
    rec, = _whole(annotated).doc.xpath("//t:standOff//*[@xml:id='person.owner']", namespaces=NS)
    assert _descs(rec) == [("alt", "#ed", "A man in furs.")]


def test_each_box_of_a_figure_has_its_own_description(native):
    from harness.picture_text import Said
    pages = tei_book._Pages(native, {}, [])
    pages.described = {"fig:chukchi-1-021/001": Said("A bow.", "", "#llm")}
    assert _descs(pages.graphic("1-021", "001")) == [("alt", "#llm", "A bow.")]
    assert _descs(pages.graphic("1-021", "002")) == []


def test_a_map_that_would_show_no_land_or_land_as_sea_is_left_out_of_a_book():
    from harness import entities
    root = REPO / "jesup" / "bogoras-chukchee"
    store = entities.load(root)
    shows = lambda i: tei_book.map_shows(i, store, root)
    assert all(map(shows, ("land:chukotka", "river:anadyr", "place:uelen", "people:koryak",
                             "place:markovo")))
    # Past the land the atlas has; a dot inland; a people drawn on its parent's area; and
    # names over names.
    assert not any(map(shows, ("place:st-petersburg", "water:smith-sound", "place:irkutsk",
                               "land:alaska", "land:palpal", "people:chuvans",
                               "people:reindeer-chukchi", "people:maritime-chukchi")))


@pytest.mark.skipif(shutil.which("node") is None, reason="the atlas is composed under Node")
def test_the_maps_the_book_names_are_the_ones_the_atlas_draws():
    from harness import entities
    from harness.web import stores
    root = REPO / "jesup" / "bogoras-chukchee"
    store = entities.load(root)
    assert {i for i in store if tei_book.on_the_map(i, store, root)} == set(
        stores.map_svgs(root))


def test_what_a_work_is_in_is_said_by_its_title_and_never_by_its_key():
    works = {"a": {"title": "Of colours", "in": "vega1882"}, "vega1882": {"title": "Vega"},
             "b": {"title": "Of ice", "in": "nowhere"}}
    said = lambda key: [el.text for el in tei_book._work({"authority": key}, works)]
    assert said("a") == ["Of colours", "Vega"]
    assert said("b") == ["Of ice"]


def test_a_pointer_at_nothing_is_taken_off_and_said():
    doc = _el('<p corresp="#a #b" ana="#c"><ref type="page" n="4" target="#d">x</ref>'
              '<seg xml:id="a"/></p>')
    problems: list[dict] = []
    tei_book._drop_dangling(doc, problems)
    p = doc.find("t:p", NS)
    assert (p.get("corresp"), p.get("ana"), p.find("t:ref", NS).get("target")) == (
        "#a", None, None)
    assert [x["what"] for x in problems] == ["p", "p", "page 4"]


# ------------------------------------------------------------------ the printed lists


@pytest.fixture
def listed(annotated: Path) -> Path:
    """`annotated` with a List of Illustrations over two leaves, Authorities Quoted and an
    alphabet, their leaves marked as the build marks a leaf that is no text page."""
    ed = annotated / "edition"
    fig = lambda n, cap, folio, ref, **k: {"kind": "figure", "numbers": n, "caption": cap,
                                           "folio": folio, "ref": ref, **k}
    (ed / "loi.json").write_text(json.dumps({
        "source": {"refs": ["1-014", "1-015"], "printed_folios": ["xii", "xiii"]},
        "figures": [fig([1], f"Sledge of an {OWNER}", 1, "1-014", tier1_spans=[OWNER]),
                    fig([2, 3], "Harpoons", 9, "1-015")],
        "plates": []}))
    block = lambda lang, kind, text: {"ref": "1-016", "folio": "3", "lang": lang,
                                      "kind": kind, "text": text}
    work = lambda key, ref, *printed, **k: {"key": key, "ref": ref, "printed": list(printed),
                                            "cited_as": [], **k}
    (ed / "authorities.json").write_text(json.dumps({
        "source": {"refs": ["1-016"], "printed_folios": ["3"], "unprinted": ["later1905"],
                   "closing_note": "For other authorities see references in the text."},
        "authorities": [
            work("early1802", "1-016", block("ru", "entry", "Г. Сарычевъ. Путешествіе."),
                 block("en", "translation", "[G. SARYTCHEFF. Journey.]"),
                 author="Gavriil Sarychev", title="Путешествіе", title_en="Journey",
                 lang="ru", year=1802, place="С.-Петербургъ",
                 url={"url": "https://a.example/s", "provenance": "#llm"}),
            work("later1905", None, author="W. J.", title="The Koryak", lang="en",
                 year=1905)]}))
    (ed / "alphabet.json").write_text(json.dumps({
        "source": {"refs": ["1-017"], "printed_folios": ["10"]},
        "keys": [{"id": "key", "ref": "1-017", "opening": "The following alphabet:"},
                 {"id": "myth", "external": True, "opening": "Another:"}],
        "sorts": [{"sort": s, "ref": "1-017", "glosses": [
            {"key": "key", "text": "continental", "shared_with": [o]},
            {"key": "myth", "text": "elsewhere", "shared_with": [o]}]}
            for s, o in (("a", "e"), ("e", "a"))] + [
            *({"sort": s, "ref": "1-017", "glosses": [
                {"key": "key", "text": "a spirant added", "shared_with": [o]}]}
              for s, o in (("b'", "p'"), ("p'", "b'"))),
            {"sort": "ei", "ref": "1-017", "glosses": [
                {"key": "key", "text": "named under e.", "unprinted": True}]}],
        "rules": [{"key": "key", "text": "A rule."}, {"key": "myth", "text": "Not ours."}],
        "notes": []}))
    run = lambda i, kind, refs, src, **k: {"id": i, "kind": kind, "title": i.capitalize(),
                                           "refs": refs, "source": f"edition/{src}.json", **k}
    (ed / "runs.json").write_text(json.dumps({"runs": [
        run("contents", "toc", ["1-007"], "toc"),
        run("illustrations", "loi", ["1-014", "1-015"], "loi"),
        run("authorities", "authorities", ["1-016"], "authorities",
            toc_id="front.authorities"),
        run("alphabet", "alphabet", ["1-017"], "alphabet")]}))
    (ed / "toc.json").write_text(json.dumps([
        {"id": "front.authorities", "level": 0, "title": "Authorities", "page_start": 3},
        {"id": "chI", "level": 1, "chapter": "I", "number": "I", "title": "Names",
         "page_start": 1}]))
    for ref in ("1-014", "1-015", "1-016", "1-017"):
        split = annotated / "gt" / "zones" / "_apparatus.lst"
        split.parent.mkdir(parents=True, exist_ok=True)
        split.write_text((split.read_text() if split.exists() else "") + f"{ref}\n")
    _entity(annotated, "source:early-1802", "Sarytcheff")
    p = ed / "entities" / "source" / "early-1802.md"
    p.write_text(p.read_text().replace("- by: ed\n- review: ed\n",
                                       "- by: ed\n- review: ed\n- authority: early1802\n"))
    return annotated


def _list_div(doc, kind: str):
    div, = doc.xpath(f"//t:front/t:div[@type='{kind}']", namespaces=NS)
    return div


def test_an_illustration_points_at_its_page_and_a_native_form_in_it_is_unchecked(listed):
    div = _list_div(_whole(listed).doc, "illustrations")
    one = div.find("t:list/t:item", NS)
    assert _said(one) == _nfd(f"Fig. 1. Sledge of an {OWNER}, p. 1")
    assert one.findall("t:ref", NS)[-1].get("target") == "#leaf-1-021"
    assert one.find("t:foreign", NS).get("resp") == "#llm"
    assert _said(div.findall("t:list/t:item", NS)[1]) == "Figs. 2, 3. Harpoons, p. 9"


@pytest.mark.parametrize("pictures, aim", [
    ([("1-031", "001")], "#fig-1-031-001"),
    ([("1-031", "001"), ("1-040", "002")], None), ([], None)])
def test_a_number_two_pictures_have_is_said_and_not_linked(pictures, aim):
    from types import SimpleNamespace
    to = SimpleNamespace(by_plate={}, folio=lambda n: ("1-037", ""), by_number={
        "1": [{"ref": r, "key": k, "keys": [k]} for r, k in pictures]})
    problems: list[dict] = []
    got = tei_book._illustration(
        {"kind": "figure", "numbers": [1], "caption": "Sledge", "folio": 17, "ref": "1-014"},
        to, {"fig-1-031-001", "fig-1-040-002"}, problems)
    assert got.find("t:label/t:ref", NS).get("target") == aim
    assert _said(got) == "Fig. 1. Sledge, p. 17" and bool(problems) == (aim is None)


def test_a_printed_lists_leaves_stand_inside_it_each_before_its_first_entry(listed):
    doc = _whole(listed).doc
    kids = [k.get(XML_ID) or k.get("n") for k in _list_div(doc, "illustrations").find("t:list", NS)]
    assert kids == ["1", "leaf-1-015", "2 3"]
    assert doc.xpath("//t:pb[@xml:id='leaf-1-015']/@n", namespaces=NS) == ["xiii"]
    assert not doc.xpath("//t:front/t:pb[@xml:id='leaf-1-016']", namespaces=NS)


def test_an_authority_is_what_the_page_prints_in_its_language(listed):
    div = _list_div(_whole(listed).doc, "authorities")
    item, = div.findall("t:list/t:item", NS)        # and no `later1905`, which it leaves out
    assert item.get(XML_ID) == "authority-early1802"
    assert item.get("corresp") == "#source.early-1802"
    assert [(b.get(LANG), b.get("type"), _said(b)) for b in item] == [
        ("ru", "entry", _nfd("Г. Сарычевъ. Путешествіе.")),
        ("en", "translation", "[G. SARYTCHEFF. Journey.]")]
    assert _said(div.find("t:p", NS)) == "For other authorities see references in the text."


def test_a_work_under_a_rule_has_the_rule(listed):
    """Without it a second work of the author above reads as nobody's."""
    p = listed / "edition" / "authorities.json"
    store = json.loads(p.read_text(encoding="utf-8"))
    store["authorities"][0]["author_printed"] = "rule"
    store["authorities"][0]["printed"][1]["text"] = "[Journey.]"
    p.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")
    item = _list_div(_whole(listed).doc, "authorities").find("t:list/t:item", NS)
    assert [_said(b) for b in item] == [_nfd("——— Г. Сарычевъ. Путешествіе."),
                                        "[——— Journey.]"]


def test_a_misprint_in_a_printed_work_has_its_correction(listed):
    p = listed / "edition" / "authorities.json"
    store = json.loads(p.read_text(encoding="utf-8"))
    store["authorities"][0]["printed"][0]["misprints"] = [["Путешествіе", "Путешествія"]]
    p.write_text(json.dumps(store, ensure_ascii=False), encoding="utf-8")
    item = _list_div(_whole(listed).doc, "authorities").find("t:list/t:item", NS)
    choice, = item.iterfind("t:bibl/t:choice", NS)
    assert [_said(k) for k in choice] == [_nfd("Путешествіе"), _nfd("Путешествія")]
    assert choice.find("t:corr", NS).get("resp") == "#llm" and choice.tail == "."


def test_a_work_cited_has_its_full_title(listed):
    rec, = _whole(listed).doc.xpath("//t:bibl[@xml:id='source.early-1802']", namespaces=NS)
    assert [(t.get("type"), t.text) for t in rec.findall("t:title", NS)] == [
        (None, "Sarytcheff"), ("full", "Путешествіе"), ("translation", "Journey")]
    assert (rec.find("t:author", NS).text, rec.find("t:date", NS).text) == (
        "Gavriil Sarychev", "1802")
    assert rec.find("t:note[@type='see']", NS).get("resp") == "#llm"


def test_a_list_opens_on_its_own_leaf_and_the_contents_leaves_stand_inside_it(listed):
    """A division whose heading comes before its leaf's mark would open on the leaf before."""
    (listed / "edition" / "toc.json").write_text(json.dumps([
        {"id": "front.authorities", "level": 0, "title": "Authorities", "page_start": 3,
         "ref": "1-007"},
        {"id": "chI", "level": 1, "chapter": "I", "number": "I", "title": "Names",
         "page_start": 1, "ref": "1-008"}]))
    (listed / "gt" / "zones" / "_apparatus.lst").open("a").write("1-007\n1-008\n")
    runs = json.loads((listed / "edition" / "runs.json").read_text())
    runs["runs"][0]["refs"] = ["1-007", "1-008"]
    (listed / "edition" / "runs.json").write_text(json.dumps(runs))
    doc = _whole(listed).doc
    for kind, ref in (("contents", "1-007"), ("illustrations", "1-014"),
                      ("authorities", "1-016"), ("alphabet", "1-017")):
        assert _list_div(doc, kind)[0].get(XML_ID) == f"leaf-{ref}", kind
    rows = _list_div(doc, "contents").find("t:list", NS)
    assert [k.get(XML_ID) or _said(k) for k in rows] == ["Authorities", "leaf-1-008", "I. Names"]


def test_the_contents_points_at_the_printed_lists(listed):
    doc = _whole(listed).doc
    assert _list_div(doc, "authorities").get(XML_ID) == "front.authorities"
    assert doc.xpath("//t:div[@type='contents']//t:ref/@target", namespaces=NS) == [
        "#front.authorities", "#chI"]


def test_a_list_whose_leaf_has_its_page_number_recorded_is_still_one_division(listed):
    """*The Koryak*'s works cited, on the page the Contents gives them: once, as the list."""
    (listed / "gt" / "zones" / "_folios.json").write_text(
        json.dumps({"1-016": {"n": "3", "printed": True}}))
    ids = _whole(listed).doc.xpath("//t:div/@xml:id", namespaces=NS)
    assert ids.count("front.authorities") == 1


def test_the_alphabet_is_page_tens_and_not_the_other_volumes(listed):
    """Nor the edition's own account of a letter the page gives no line to. Each sign has the
    edition's IPA, by rule; those with none stay together, as printed."""
    div = _list_div(_whole(listed).doc, "alphabet")
    head, *rows = div.findall("t:table/t:row", NS)
    assert head.get("role") == "label" and len(head) == 4
    assert [[_said(c) for c in r] for r in rows] == [
        ["a", "[aː]", "/a/", "continental"], ["e", "[eː]", "/e/", "continental"],
        ["b', p'", "[bʰ], [pʰ]", "none", "a spirant added"]]
    assert [c.get("resp") for c in rows[0]] == [None, "#mz", "#mz", None]
    assert [_said(p) for p in div.findall("t:p", NS)] == ["The following alphabet:", "A rule."]
    how, unsaid = div.findall("t:ab[@type='edition']", NS)      # and never as his words
    assert "Square brackets" in _said(how) and "ˊ" in _said(unsaid)


# ------------------------------------------------------------ the command, the site


@pytest.fixture
def small(tmp_path: Path) -> Path:
    """A text of one page, with a header."""
    from harness.tests.test_corpus_header import header
    header(tmp_path)
    (tmp_path / "gt" / "ocr").mkdir(parents=True)
    (tmp_path / "gt" / "ocr" / "chukchi-1-021.xml").write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
        '<Page WIDTH="2824" HEIGHT="3897"><PrintSpace/></Page></Layout></alto>')
    (tmp_path / "tei" / "chukchi-1-021.xml").write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc/></teiHeader><text xml:lang="en">'
        '<body><pb n="1"/><!-- a flag --><p>Said.</p></body></text></TEI>')
    return tmp_path


def _cli(root: Path) -> int:
    from harness.cli import main
    return main(["tei", "book", "--root", str(root)])


def test_the_command_writes_the_file(small):
    assert _cli(small) == 0
    doc = etree.parse(str(small / tei_book.FILE))
    assert _said(doc.find(".//t:text", NS)) == "Said."
    assert not list(doc.iter(etree.Comment))


def test_a_book_that_is_not_tei_is_not_written(small, monkeypatch, capsys):
    monkeypatch.setattr(tei_book, "errors", lambda *a: ["no such element"])
    assert _cli(small) == 1 and "no such element" in capsys.readouterr().out
    assert not (small / tei_book.FILE).exists()


def test_a_text_with_no_header_has_no_book(small):
    (small / "tei" / "corpus-header.xml").unlink()
    assert _cli(small) == 1


def test_the_site_offers_the_book_and_serves_it(small):
    from harness.tests.test_edition_runs import _app
    site = _app(small)
    assert "/edition/chukchi.xml" in site.get("/edition/").text
    got = site.get("/edition/chukchi.xml")
    assert got.status_code == 200 and got.headers["content-type"] == "application/xml"
    assert b"Said." in got.content
    assert site.get("/edition/koryak.xml").status_code == 404


def test_a_static_build_writes_the_book_as_a_file(small, tmp_path_factory):
    from harness.web.build import build
    out = tmp_path_factory.mktemp("site") / "out"
    build(small, out, base="/b", jobs=1)
    assert b"Said." in (out / "chukchi.xml").read_bytes()
