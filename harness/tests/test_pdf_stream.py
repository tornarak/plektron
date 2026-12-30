"""Each printed line, found in the joined TEI (`harness/pdf/stream.py`)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from lxml import etree

from harness import lines
from harness.ns import TEI_NS
from harness.pdf.stream import Text, Unmatched

REPO = Path(__file__).resolve().parents[2]
RECORDS = """<standOff><list><item xml:id="taxon.pusa-hispida"><name>Pusa hispida</name>
<name type="form" xml:lang="la">Phoca hispida</name><name type="form">ringed seal</name>
</item></list></standOff>"""


def _book(body: str) -> Text:
    return Text(etree.fromstring(
        f'<TEI xmlns="{TEI_NS}">{RECORDS}<text><front/><body>{body}</body></text></TEI>'))


def _leaf(inner: str) -> Text:
    return _book(f'<div type="chapter"><pb xml:id="leaf-1-044"/><p>{inner}</p></div>')


def _classes(chars) -> list[str]:
    return [c.cls for c in chars]


def test_a_line_comes_back_character_for_character():
    line = _leaf('of the <rs ref="people:reindeer-koryak">Reindeer\nKoryak</rs>.').line(
        "1-044", "of the Reindeer Koryak.")
    assert "".join(c.ch for c in line) == "of the Reindeer Koryak."
    assert _classes(line) == [""] * 7 + ["people"] * 15 + [""]
    assert line[8].href == "#people.reindeer-koryak"


def test_a_word_broken_at_the_line_end_keeps_its_link_on_both_lines():
    t = _leaf('the <rs ref="people:kamchadal">Kamchadal</rs>, which')
    a, b = t.line("1-044", "the Kam-"), t.line("1-044", "chadal, which")
    assert _classes(a) == [""] * 4 + ["people"] * 4
    assert _classes(b)[:7] == ["people"] * 6 + [""]


def test_an_editors_note_inside_a_line_is_no_part_of_it():
    t = _leaf('ab<note type="editorial"><q>ab</q> A slip of the press.</note> Son-in-law.')
    assert "".join(c.ch for c in t.line("1-044", "ab Son-in-law.")) == "ab Son-in-law."


def test_a_line_said_twice_takes_its_own_place():
    t = _leaf('See p. 9. <rs ref="people:koryak">Koryak</rs>. See p. 9. Koryak.')
    assert t.line("1-044", "See p. 9. Koryak.")[-2].cls == "people"
    assert t.line("1-044", "See p. 9. Koryak.")[-2].cls == ""


def test_a_line_printed_above_the_one_it_follows_is_found():
    t = _leaf("one two three four")
    t.line("1-044", "three four")
    assert t.line("1-044", "one two")


def test_a_note_run_over_is_found_on_the_page_it_runs_to():
    t = _book('<div><pb xml:id="leaf-1-044"/><p>Text.</p><pb xml:id="leaf-1-045"/><p>More.</p>'
              '<note place="bottom" n="1" corresp="#leaf-1-044">Of the '
              '<rs ref="people:koryak">Koryak</rs>.</note></div>')
    assert t.line("1-044", "¹ Of the")
    assert t.line("1-045", "Koryak.")[0].cls == "people"


def test_a_word_split_over_a_page_turn_is_found_on_both():
    t = _book('<div><p><pb xml:id="leaf-1-043"/>He was <rs ref="people:koryak">splitting</rs>'
              '<pb xml:id="leaf-1-044"/> marrow-bones.</p></div>')
    assert t.line("1-043", "He was split-")[-2].cls == "people"
    assert _classes(t.line("1-044", "ting marrow-bones."))[:5] == ["people"] * 4 + [""]


def test_a_notes_number_is_kept_and_links_nowhere():
    t = _book('<div><pb xml:id="leaf-1-044"/><p>Text.</p>'
              '<note place="bottom" n="1" corresp="#leaf-1-044">Compare p. 20.</note>'
              '<note place="bottom" n="2" corresp="#leaf-1-044">See p. 9.</note></div>')
    line = t.line("1-044", "¹ Compare p. 20.   ² See p. 9.")
    assert line[0].ch == "¹" and set(_classes(line)) == {""}


def test_a_footnotes_mark_and_a_reference_are_links():
    t = _leaf('him.<ref type="note" target="#note-1">¹</ref> See '
              '<ref type="page" target="#leaf-1-088">62</ref>')
    line = t.line("1-044", "him.¹ See 62")
    assert (line[4].cls, line[4].href) == ("noteref", "#note-1")
    assert (line[-1].cls, line[-1].href) == ("xref", "#leaf-1-088")


def test_the_entity_wins_over_the_word_inside_it():
    t = _leaf('<rs ref="person:ele"><foreign corresp="#word-ele">Eleˊ</foreign></rs> and '
              '<foreign corresp="#word-x">ñaˊw</foreign>')
    line = t.line("1-044", "Eleˊ and ñaˊw")
    assert (line[0].cls, line[-1].cls, line[-1].href) == ("person", "word", "#word-x")


def test_a_chapter_heading_in_capitals_is_found_and_links_nowhere():
    t = _book('<div type="chapter"><pb xml:id="leaf-1-044"/>'
              '<head type="supplied">XII. Religious Ideas</head><p>Text.</p></div>')
    assert set(_classes(t.line("1-044", "XII. — RELIGIOUS IDEAS."))) == {""}


def test_a_space_between_two_links_of_a_cell_is_in_the_cell():
    line = _leaf('<table><row><cell>Iqa.</cell><cell>(<rs ref="taxon:pisces">fish</rs> of '
                 '<rs ref="taxon:gadus">Gadus</rs>)</cell></row></table>').line(
        "1-044", "Iqa. (fish of Gadus)")
    assert line[5].cell and [c.cell for c in line[5:]] == [line[5].cell] * 15


def test_a_section_heading_in_capitals_is_found_and_links_nowhere():
    t = _book('<div><pb xml:id="leaf-1-044"/><head>The <rs ref="people:koryak">Koryak</rs>'
              ' War</head></div>')
    assert set(_classes(t.line("1-044", "THE KORYAK WAR"))) == {""}


def test_a_misprint_is_as_printed():
    t = _leaf("“<choice><sic>снохачн</sic><corr>снохачи</corr></choice>! hands off”")
    assert t.line("1-044", "“снохачн! hands off”")


def test_a_leaf_that_turns_inside_a_corrected_word_still_turns():
    t = _leaf('Kolyma <choice><sic>westward</sic><corr>east<pb xml:id="leaf-1-045"/>ward</corr>'
              '</choice> along the coast')
    assert t.line("1-044", "Kolyma west-") and t.line("1-045", "ward along the coast")


def test_a_species_is_italic_only_by_its_latin_name():
    t = _leaf('<rs ref="taxon:pusa-hispida">Phoca hispida</rs>, <rs ref="taxon:pusa-hispida">'
              'ringed seal</rs>, <rs ref="taxon:pusa-hispida">Pusa hispida</rs>')
    line = t.line("1-044", "Phoca hispida, ringed seal, Pusa hispida")
    assert [line[i].italic for i in (0, 5, 15, 30)] == [True, True, False, True]


def test_a_line_that_is_not_there_is_refused_by_leaf_and_words():
    with pytest.raises(Unmatched, match="1-044.*not in the book"):
        _leaf("He came.").line("1-044", "not in the book")


def test_a_caption_is_apart_from_the_text_and_keeps_its_links():
    t = _leaf('<figure><figDesc>Fig. 1. A <foreign corresp="#word-kele">Keˊlᴇ</foreign>.'
              '</figDesc></figure>Fig. 1. A Keˊlᴇ.')
    assert t.line("1-044", "Fig. 1. A Keˊlᴇ.")[-2].cls == ""
    assert t.caption("1-044", "Fig. 1. A Keˊlᴇ.")[-2].cls == "word"


def test_a_captions_line_said_twice_takes_its_own_place():
    t = _leaf('<figure><figDesc>a, Knife; b, <foreign corresp="#word-x">x</foreign>. a, Knife; '
              'b, x.</figDesc></figure>')
    assert [t.caption("1-044", "a, Knife; b, x.")[-2].cls for _ in "ab"] == ["word", ""]


def test_every_printed_line_is_in_the_book():
    root = REPO / "jesup/bogoras-chukchee"
    if not (root / "tei/book.xml").exists():
        pytest.skip("the joined book is not generated here")
    text, lost, n = Text(etree.parse(root / "tei/book.xml").getroot()), [], 0
    for path in sorted((root / "gt/ocr").glob("*.xml")):
        ref = path.stem[-5:]
        for rec in lines.page_lines(path, root, ref):
            if (rec["zone"] or "").startswith(("RunningTitle", "QuireMarks")) or not rec["text"] \
                    or re.fullmatch(r"\[\d+\]", rec["text"]):
                continue
            n += 1
            try:
                assert "".join(c.ch for c in text.line(ref, rec["text"])) == rec["text"]
            except Unmatched as e:
                lost.append(str(e))
    assert n > 25000 and lost == []
