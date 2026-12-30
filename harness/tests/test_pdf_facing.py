"""A translated book's English, a page for each of the print's (`harness/pdf/facing.py`)."""
from __future__ import annotations

import pytest
from lxml import etree

from harness.ns import TEI_NS
from harness.pdf import facing
from harness.pdf.own import words

BODY = """
<div type="chapter" xml:id="n1"><pb n="1" xml:id="leaf-1-001"/><head>The Bull</head>
<p xml:id="p1">He went<ref type="note" n="1" target="#note-1">¹</ref> to
<foreign xml:lang="ckt" corresp="#word-a">а́</foreign><pb n="2" xml:id="leaf-1-002"/> and came back <gap reason="not transcribed" unit="line" quantity="9"/>again.</p>
<gap reason="not transcribed" unit="line" quantity="9"/>
<ab type="commentary"><note type="commentary" n="1" place="end" xml:id="c-1"><label>1.</label>
A long note<pb n="3" xml:id="leaf-1-003"/> run over.</note></ab>
<pb n="4" xml:id="leaf-1-004"/><p>The last.</p>
<note n="1" place="bottom" xml:id="note-1" corresp="#leaf-1-001">To the river.</note></div>"""


def _doc(body=BODY):
    return etree.fromstring(
        f'<TEI xmlns="{TEI_NS}"><text xml:lang="en"><body>{body}</body>'
        '<back><div type="lexicon" xml:id="lexicon"><entry xml:id="word-a"/></div></back>'
        "</text></TEI>")


@pytest.fixture
def pages():
    return facing.pages(_doc(), known={"word-a", "note-1"})


def _all(node, key):
    out = [node[key]] if node.get(key) else []
    return out + [x for k in node["k"] if isinstance(k, dict) for x in _all(k, key)]


def test_each_page_has_the_english_of_its_own_words(pages):
    assert {ref: words(n) for ref, n in pages.items()} == {
        "1-001": ["The Bull", "He went¹ to а́", "1. To the river."],
        "1-002": ["and came back again.", "1. A long note"],
        "1-003": ["run over."], "1-004": ["The last."]}


def test_a_paragraph_the_page_turn_cut_goes_on_with_no_indent(pages):
    first, = [k for k in pages["1-002"]["k"] if "continued" in k["c"]]
    assert words(first) == ["and came back again."]
    assert not [k for k in pages["1-001"]["k"] if "continued" in k["c"]]
    assert {"commentary", "continued"} <= set(pages["1-003"]["k"][0]["c"])


def test_what_is_left_out_of_the_original_is_said_opposite_and_not_here(pages):
    assert not any("transcribed" in w for n in pages.values() for w in words(n))


def test_no_id_stands_on_both_pages_and_a_mark_leads_to_the_english_note(pages):
    ids = [i for n in pages.values() for i in _all(n, "id")]
    assert len(ids) == len(set(ids)) and all(i.startswith("en.") for i in ids)
    assert _all(pages["1-001"], "to") == ["#en.note-1", "#word-a"]


def test_the_document_is_left_as_it_was():
    doc = _doc()
    was = etree.tostring(doc)
    facing.pages(doc, known={"word-a", "note-1"})
    assert etree.tostring(doc) == was


def test_a_printed_list_is_not_set_here_but_its_leaves_are_there():
    listed = ('<div type="contents" xml:id="contents"><head>Contents</head>'
              '<pb xml:id="leaf-1-000"/><list><item>The Bull</item></list></div>')
    pages = facing.pages(_doc(listed + BODY), known={"word-a"})
    assert words(pages["1-000"]) == [] and words(pages["1-001"])[0] == "The Bull"


def test_a_heading_the_edition_supplies_is_its_title_leafs_and_not_the_tales():
    head = '<head type="supplied" resp="#mz">I. Chukchi texts</head><head>The Bull</head>'
    pages = facing.pages(_doc(BODY.replace("<head>The Bull</head>", head)), known={"word-a"})
    assert words(pages["1-001"])[0] == "The Bull"


def test_a_native_word_has_its_other_spelling_after_it_once_a_page():
    twice = '<foreign xml:lang="ckt" corresp="#word-a">а́</foreign>'
    body = f'<pb xml:id="leaf-1-001"/><p>{twice} and {twice}.</p><pb xml:id="leaf-1-002"/><p>{twice}</p>'
    pages = facing.pages(_doc(f"<div>{body}</div>"), known={"word-a"},
                         beside=lambda form, lang: {"а́": "cf. aˊ"}.get(form, "") + f" {lang}")
    assert [words(n) for n in pages.values()] == [["а́ cf. aˊ ckt and а́."], ["а́ cf. aˊ ckt"]]


def test_a_paragraph_the_join_parted_at_a_page_goes_on_there():
    gap = '<gap reason="not transcribed" unit="line" quantity="3"/>'
    note = '<note type="commentary" n="1" place="end"'
    body = (f'<pb xml:id="leaf-1-001"/><p>He gave its head</p><pb xml:id="leaf-1-002"/>{gap}'
            f'<p>a kick.</p><p>New.</p><pb xml:id="leaf-1-003"/>{gap}<p>Newer. By the</p>'
            f'<pb xml:id="leaf-1-004"/><p>Kolyma.</p><pb xml:id="leaf-1-005"/>'
            f'{note} xml:id="c-1"><label>1.</label> He left.</note><pb xml:id="leaf-1-006"/>'
            f'{note}>He came.</note>')
    pages = facing.pages(_doc(f"<div>{body}</div>"), known=set())
    assert {ref: ["continued" in k["c"] for k in n["k"] if isinstance(k, dict)]
            for ref, n in pages.items()} == {
        "1-001": [False], "1-002": [True, False], "1-003": [False], "1-004": [True],
        "1-005": [False], "1-006": [True]}


def test_a_misprint_is_put_right_in_the_english_with_no_mark():
    body = ('<pb xml:id="leaf-1-001"/><p>The <choice><sic>Chukhci</sic><corr>Chukchi '
            '<foreign corresp="#word-a">а́</foreign></corr></choice> came.</p>')
    pages = facing.pages(_doc(f"<div>{body}</div>"), known={"word-a"})
    assert words(pages["1-001"]) == ["The Chukchi а́ came."]


def test_a_misprint_in_a_footnote_is_put_right_too():
    body = ('<pb xml:id="leaf-1-001"/><p>A.</p><note place="bottom" n="1" xml:id="note-1" '
            'corresp="#leaf-1-001">So <choice><sic>teh</sic><corr>the</corr></choice> man.</note>')
    page = facing.pages(_doc(f"<div>{body}</div>"), known=set())["1-001"]
    assert words(page)[-1].endswith("So the man.") and "misprint" not in str(page)


def test_a_note_with_no_number_has_none_and_a_star_alone_is_no_paragraph():
    body = ('<pb xml:id="leaf-1-015"/><p>The “Samples” *) are his.</p><p>*</p>'
            '<note place="bottom" xml:id="note-u1" corresp="#leaf-1-015">*) Samples of it.</note>')
    page = facing.pages(_doc(f"<div>{body}</div>"), known=set())["1-015"]
    assert words(page) == ["The “Samples” *) are his.", "*) Samples of it."]


def test_a_notes_number_goes_over_the_page_with_its_words():
    """1-083: the page turns after `11 (line 40).`"""
    body = ('<pb xml:id="leaf-1-001"/><p>One.</p><ab type="commentary"><note type="commentary" n="11" '
            'place="end" xml:id="c-11"><label>11 (line 40).</label> <pb xml:id="leaf-1-002"/>Its '
            'words.</note></ab>')
    pages = facing.pages(_doc(f"<div>{body}</div>"), known=set())
    assert words(pages["1-001"]) == ["One."]
    assert words(pages["1-002"]) == ["11 (line 40). Its words."]
    assert "c-11'" in str(pages["1-002"]) and "c-11" not in str(pages["1-001"])


def test_a_footnote_that_runs_over_the_page_does_so_in_english():
    """1-048: two old papers in one note, over two pages."""
    note = ('<note place="bottom" n="1" xml:id="note-1-001-1" corresp="#leaf-1-001">The first. '
            '<anchor type="turn" corresp="#leaf-1-002"/>The <hi>second</hi>.</note>')
    pages = facing.pages(_doc(f'<div><pb xml:id="leaf-1-001"/><p>One.</p>{note}'
                              '<pb xml:id="leaf-1-002"/><p>Two.</p></div>'), known=set())
    assert words(pages["1-001"]) == ["One.", "1. The first."]
    assert words(pages["1-002"]) == ["Two.", "The second."]


def test_a_footnote_a_patch_divides_keeps_its_paragraphs_and_its_table_at_the_foot():
    """1-048: a ticket in columns, and a decree that goes on over the page."""
    note = ('<note place="bottom" n="1" xml:id="note-1-001-1" corresp="#leaf-1-001"><p>Two papers.</p>'
            '<table><head>I. Ticket.</head><row><cell>No. 37</cell><cell>The bearer.</cell></row>'
            '</table><p>II.</p><anchor type="turn" corresp="#leaf-1-002"/><p>The decree.</p></note>')
    pages = facing.pages(_doc(f'<div><pb xml:id="leaf-1-001"/><p>One.</p>{note}'
                              '<pb xml:id="leaf-1-002"/><p>Two.</p></div>'), known=set())
    assert words(pages["1-001"]) == ["One.", "1. Two papers.", "I. Ticket.", "No. 37",
                                     "The bearer.", "II."]
    assert words(pages["1-002"]) == ["Two.", "The decree."]
    for ref, n in (("1-001", 2), ("1-002", 2)):
        kids = pages[ref]["k"]
        assert len(kids) == n and ["foot" in k["c"] for k in kids] == [False, True]
        assert all(k["t"] != "p" or not any(isinstance(x, dict) and x["t"] in ("p", "div")
                                            for x in k["k"]) for k in _nodes(pages[ref]))
    assert _all(pages["1-001"], "id") == ["en.note-1-001-1"]


def _nodes(node):
    return [node] + [x for k in node["k"] if isinstance(k, dict) for x in _nodes(k)]


def test_headings_alike_are_level_where_the_english_has_one_more():
    """1-172 and 1-127: a line over two columns, or a number."""
    def page(*heads):
        return {"k": [{"t": "h1", "c": [], "k": [h]} for h in heads]}
    more = page("25.", "Ја́ј", "In both.", "Tale of the orphan.")
    facing.level(more, [("25.", 10), ("Ја́ј", 20), ("Сказка", 40)])
    assert [k.get("y") for k in more["k"]] == [10, 20, None, 40]
