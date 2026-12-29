"""The whole book as one HTML document (`harness/pdf/book.py`)."""
from __future__ import annotations

from collections import Counter

from lxml import etree, html

from harness.pdf import book
from harness.pdf.sheet import Shown
from harness.tests import test_epub_back as back
from harness.tests.test_epub import HEADER, PLATE

ADDRESS, WHEN = "https://plectrum.example/a/b", "2026-12-27T10:00:00Z"
SECTIONS = ('<div type="section" xml:id="chI.1"><p>See <rs ref="person:pavlutsky">Pavlutsky</rs>'
            '’s <foreign corresp="#word-anqa-1">aˊñqᴀ</foreign>.<ref type="note" n="1" '
            'target="#note-1-045-1">¹</ref></p></div><div type="section" xml:id="chI.2">'
            '<pb n="17" xml:id="leaf-1-045"/><p>He was <choice><sic>spririts</sic>'
            '<corr>spirits</corr></choice>, by <ref target="#fig-1-046-001">Fig. 1</ref>.</p>'
            f'<pb type="plate" xml:id="leaf-1-046"/>{PLATE.replace("1-045", "1-046")}'
            '<pb type="blank" xml:id="leaf-1-047"/><pb type="map" xml:id="leaf-1-048"/></div>'
            f"{back.FOOT}")


def _doc(ana: str = ' ana="#notice.souls"'):
    doc = back._doc(SECTIONS, ana)
    doc.insert(0, etree.fromstring(HEADER))
    doc.find(f".//{back.T}head[.='I. Names']").set("type", "supplied")
    front = doc.find(f"{back.T}text/{back.T}front")
    front.append(etree.fromstring(f'<pb xmlns="{back.TEI_NS}" xml:id="leaf-1-001" type="cover"/>'))
    front.append(etree.fromstring(
        f'<div xmlns="{back.TEI_NS}" type="contents" xml:id="contents"><head>Contents</head><list>'
        '<item><ref target="#chI">I. Of names</ref><list><item><ref target="#chI.1">Of the people'
        '</ref></item><item><ref target="#chI.2">Of the spirits</ref></item></list></item></list>'
        "</div>"))
    return doc


def _rec(i, words, zone="MainZone-P"):
    return {"text": words, "hpos": 366, "width": 1780, "zone": zone, "index": i,
            "baseline": f"366 {518 + 60 * i} 2146 {518 + 60 * i}"}


LEAVES = {
    "1-044": [_rec(1, "I. — NAMES."), _rec(2, "See Pavlutsky’s aˊñqᴀ.¹")],
    "1-045": [_rec(0, "17", "RunningTitleZone"), _rec(1, "He was spririts, by Fig. 1."),
              _rec(2, "¹ See Sauer.", "MarginTextZone-Notes")]}
SHOWN = {"1-046": [Shown((300, 300, 2000, 1000), "file:///a.png"),
                   Shown((300, 1350, 2000, 60), words="Fig. 1. A camp.")]}


def _made(doc=None, leaves=LEAVES, **kw):
    said = book.document(doc if doc is not None else _doc(), leaves, SHOWN,
                         scans=lambda ref: f"file:///scan/{ref}.png",
                         picture=lambda url: f"file:///pic/{url}",
                         measure=lambda words, size: 427 * size / 15, address=ADDRESS,
                         modified=WHEN, **kw)
    return html.fromstring(said)


def _leaves(page) -> list[tuple[str, str]]:
    return [(d.get("id"), d.get("class")) for d in page.xpath("//div[contains(@class,'leaf')]")]


def test_the_leaves_are_in_order_and_none_is_left_out():
    assert _leaves(_made()) == [("leaf-1-001", "leaf scan"), ("leaf-1-044", "leaf"),
                                ("leaf-1-045", "leaf"), ("leaf-1-046", "leaf plate"),
                                ("leaf-1-047", "leaf blank"), ("leaf-1-048", "leaf scan")]


def test_every_link_lands_and_no_id_is_said_twice():
    page = _made()
    ids = Counter(page.xpath("//@id"))
    assert [i for i, n in ids.items() if n > 1] == []
    links = [a for a in page.xpath("//a/@href") if not a.startswith("http")]
    assert len(links) > 10
    assert [a for a in links if not a.startswith("#") or a[1:] not in ids] == []


def test_the_ids_stand_on_their_own_leaves():
    page = _made()
    at = {i: d.get("id") for d in page.xpath("//div[contains(@class,'leaf')]")
          for i in d.xpath(".//@id")}
    assert (at["chI"], at["chI.1"], at["chI.2"]) == ("leaf-1-044", "leaf-1-044", "leaf-1-045")
    assert at["note-1-045-1"] == "leaf-1-045"
    assert at["fig-1-046-001"] == at["plate-I"] == "leaf-1-046"


def test_a_running_head_is_where_the_print_has_one():
    page = _made()
    heads = page.xpath("//div[contains(@class,'head-') and not(ancestor::*[contains(@class,"
                       "'plate')])]")
    assert [h.text_content() for h in heads] == ["I. Of names", "OF THE SPIRITS.", "17"]


def test_an_annotation_is_whole_at_the_back_and_marked_once():
    page = _made()
    marks = page.xpath("//*[@class='mark']/a")
    assert [(m.get("href"), m.text_content()) for m in marks] == [
        ("#notice.souls", "◆ Notice: Souls")]
    assert marks[0].xpath("ancestor::div[contains(@class,'leaf')]/@id") == ["leaf-1-044"]
    assert "At length." in page.get_element_by_id("notice.souls").text_content()


def test_a_mark_names_the_page_once_it_is_known():
    doc = _doc(' ana="#supplement.war"')
    assert book.first_back(doc) == "notice.souls"
    page = _made(doc, pages={"notice.souls": 9, "supplement.war": 11})
    assert page.xpath("//*[@class='mark']/a")[0].text_content() == "◆ Supplement: War, p. 20"


def test_a_misprint_is_listed_at_the_back_by_page():
    page = _made()
    row, = page.get_element_by_id("misprints").xpath(".//li")
    assert " ".join(row.text_content().split()) == "p. 17: spririts, for spirits"
    assert row.xpath(".//a/@href") == ["#leaf-1-045"]


def test_the_back_pages_are_numbered_on_from_the_last():
    said = etree.tostring(_made(), encoding="unicode", method="html")
    assert 'symbols: "18" "19" "20"' in said


def test_who_made_it_stands_in_front_and_in_what_face():
    page = _made()
    colophon = page.get_element_by_id("colophon").text_content()
    assert "Brill" in colophon and "Charis" not in colophon
    assert "Waldemar Bogoras" in page.get_element_by_id("title").text_content()


def test_the_document_given_is_left_as_it_was():
    doc = _doc()
    before = etree.tostring(doc)
    _made(doc)
    assert etree.tostring(doc) == before


def test_the_labels_are_the_prints_own_numbers():
    assert book.labels(_doc()) == [
        ("title", "Title page"), ("colophon", "Colophon"), ("leaf-1-001", "1-001"),
        ("leaf-1-044", "16"), ("leaf-1-045", "17"), ("leaf-1-046", "Plate I"),
        ("leaf-1-047", "1-047"), ("leaf-1-048", "1-048"), ("notice.souls", "18")]


def test_every_page_with_a_label_or_a_bookmark_is_asked_for():
    asked = set(_made().xpath("//nav[@class='wanted']/a/@href"))
    assert {f"#{i}" for i, _ in book.labels(_doc())} <= asked
    assert {f"#{i}" for _, _, i in book.contents(_doc())} <= asked


def test_the_contents_are_the_books_and_then_the_back():
    rows = book.contents(_doc())
    assert rows[:4] == [(1, "Title page", "title"), (1, "Colophon", "colophon"),
                        (1, "I. Of names", "chI"), (2, "Of the people", "chI.1")]
    assert (1, "Notices and supplements", "notice.souls") in rows
    assert (2, "Persons", "entities-person") in rows
    assert rows[-1] == (1, "Misprints", "misprints")
