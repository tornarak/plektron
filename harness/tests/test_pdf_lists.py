"""The printed lists set in type (`harness/pdf/lists.py`)."""
from __future__ import annotations

import pytest
from lxml import etree

from harness.ns import TEI_NS
from harness.pdf import book, lists
from harness.pdf.sheet import said

CONTENTS = ('<div type="contents" xml:id="contents"><pb xml:id="leaf-1-007" n="v"/>'
            '<head>Contents</head><list><item><ref target="#front.in">Introductory</ref></item>'
            '<item><ref target="#chI">I. Names</ref><list><item><ref target="#chI.1">Of names'
            '</ref></item><pb xml:id="leaf-1-008" n="vi"/><item><ref target="#chI.2">Habitat'
            '</ref></item></list></item></list></div>')
PICTURES = ('<div type="illustrations" xml:id="illustrations"><pb xml:id="leaf-1-014" n="xii"/>'
            '<head>List of Illustrations</head><list><item n="1"><label>Fig. <ref '
            'target="#fig-1">1</ref>.</label> Sledge of an <foreign corresp="#word-x">êˊtɪn'
            '</foreign>, p. <ref target="#leaf-1-031">11</ref></item><item n="2 3"><label>Figs. '
            '<ref>2</ref>, <ref>3</ref>.</label> Paddle, p. <ref target="#leaf-1-032">12</ref>'
            '</item><pb xml:id="leaf-1-015" n="xiii"/><item n="I"><label>Plate <ref '
            'target="#plate-I">I</ref>.</label> Village; Street, opp. p. '
            '<ref target="#leaf-1-031">11</ref></item></list></div>')
WORKS = ('<div type="authorities" xml:id="front.works"><pb xml:id="leaf-1-023" n="3"/>'
         '<head>Authorities Quoted</head><list><item xml:id="authority-s" corresp="#source.s">'
         '<bibl type="entry" xml:lang="ru">Г. Сарычевъ. Путешествіе.</bibl><bibl '
         'type="translation" xml:lang="en">[G. SARYTCHEFF. Journey. Vol. VII. 1802.]</bibl>'
         '</item></list><p>For other authorities see the text.</p></div>')
KEY = ('<div type="alphabet" xml:id="front.key"><pb xml:id="leaf-1-030" n="10"/>'
       '<head>Alphabet</head><p>The following:</p><table><row role="label"><cell>Sign</cell>'
       '<cell>IPA</cell><cell>Today</cell><cell>The book</cell></row><row>'
       '<cell role="label">a</cell><cell resp="#mz">[aː]</cell><cell resp="#mz">/a/</cell>'
       '<cell>continental</cell></row></table><p>A rule.</p></div>')
REST = ('<div type="introduction" xml:id="front.in"><pb xml:id="leaf-1-020" n="1"/></div>'
        '</front><body><div type="chapter" xml:id="chI"><pb xml:id="leaf-1-031" n="11"/>'
        '<div xml:id="chI.1"><p>a</p></div><div xml:id="chI.2">'
        '<pb xml:id="leaf-1-032" n="12"/><p>b</p></div></div></body>')


@pytest.fixture(scope="module")
def made() -> dict:
    doc = etree.fromstring(f'<TEI xmlns="{TEI_NS}"><text><front>{CONTENTS}{PICTURES}{WORKS}{KEY}'
                           f"{REST}</text></TEI>")
    return lists.leaves(doc, book._Leaves(doc), "BOGORAS, THE CHUKCHEE.")


def _rows(made, ref) -> list[tuple[str, ...]]:
    page = made[ref].page
    return [tuple(said(runs) for _, runs in r["cells"])
            for r in [*page["body"], *page.get("plates", [])] if "cells" in r]


def _links(made, ref) -> list[str]:
    page = made[ref].page
    return [to for r in [*page["body"], *page.get("plates", [])]
            for runs in ([c for _, c in r["cells"]] if "cells" in r else [r["runs"]])
            for to, _, _ in runs if to]


def _sc(runs) -> list[str]:
    return [w for _, _, parts in runs for w, face in parts if face == "sc"]


def test_each_leaf_has_what_is_printed_on_it(made):
    assert list(made) == ["1-007", "1-008", "1-014", "1-015", "1-023", "1-030"]
    assert _rows(made, "1-007") == [("", "Introductory", "1"), ("I.", "Names", "11"),
                                    ("", "Of names", "11")]
    assert _rows(made, "1-008") == [("", "Habitat", "12")]


def test_a_page_number_and_a_title_lead_there(made):
    assert _links(made, "1-008") == ["#chI.2", "#chI.2"]
    assert _links(made, "1-014") == ["#fig-1", "#word-x", "#leaf-1-031", "#leaf-1-032"]


def test_figures_stand_in_two_columns_and_plates_in_one(made):
    assert _rows(made, "1-014") == [("1.", "Sledge of an êˊtɪn", "11"),
                                    ("2, 3.", "Paddle", "12")]
    assert _rows(made, "1-015") == [("I.", "Village; Street", "11")]
    assert made["1-014"].page["plates"] == [] and made["1-015"].page["body"] == []


def test_a_list_has_its_title_once_and_then_a_running_head(made):
    first, second = made["1-007"].page, made["1-008"].page
    assert (first["title"], first["foot"], first["over"]) == ("CONTENTS.", "[v]", [])
    assert (second["title"], [h["words"] for h in second["over"]]) == (
        "", ["VI", "CONTENTS.", ""])


def test_a_work_leads_to_its_entry_by_its_author(made):
    first, second = made["1-023"].page["body"][:2]
    assert [(to, cls, "".join(w for w, _ in parts)) for to, cls, parts in first["runs"] if to] == [
        ("#source.s", "source", "Г. Сарычевъ.")]
    # The name's capital is a full one, and a volume's number is no name.
    assert _sc(second["runs"]) == ["arytcheff"]


@pytest.mark.parametrize("work, linked", [
    ("В. Г. Богоразъ. Матеріалы по изученію.", "В. Г. Богоразъ."),
    ("O. T. MASON. The Ulu. Washington, 1892.", "O. T. MASON."),
    ("Д-ръ Киберъ. Выписка изъ письма.", "Д-ръ Киберъ."),
    ("Traps of the Indians (Report, pp. 401-473). Washington, 1902.",
     "Traps of the Indians (Report, pp. 401-473)."),
    ("The Folk-Lore of Asia (Vol. IV, 1902). [Cited, BOGORAS.]",
     "The Folk-Lore of Asia (Vol. IV, 1902).")])
def test_a_link_stops_at_the_end_of_the_name_and_not_at_an_initial(work, linked):
    item = etree.fromstring(f'<item xmlns="{TEI_NS}" corresp="#source.x"><bibl>{work}</bibl></item>')
    (row, _), = lists._work(item)
    assert said([r for r in row["runs"] if r[0]]).upper() == linked.upper()


def test_an_accented_capital_is_a_small_one_too():
    item = etree.fromstring(f'<item xmlns="{TEI_NS}"><bibl>[TH. LU\u0308TKE. Vol. II.]</bibl></item>')
    (row, words), = lists._work(item)
    assert _sc(row["runs"]) == ["h", "u\u0308tke"]
    assert said(row["runs"]).upper() == words.upper()


def test_an_entry_is_set_in_by_its_depth_at_every_depth(made):
    assert [r["deep"] for r in made["1-007"].page["body"]] == [0, 0, 1]


def test_the_alphabet_has_the_books_running_head_and_no_title(made):
    page = made["1-030"].page
    assert _rows(made, "1-030") == [("Sign", "IPA", "Today", "The book"),
                                    ("a", "[aː]", "/a/", "continental")]
    assert page["title"] == ""
    assert [h["words"] for h in page["over"]] == ["10", "BOGORAS, THE CHUKCHEE.", "Alphabet"]
    assert [said(r["runs"]) for r in page["body"] if "runs" in r] == ["The following:", "A rule."]


def test_what_a_leaf_must_read_back_as(made):
    assert made["1-008"].words == ["Habitat", "12"]
    assert made["1-030"].words == ["The following:", "Sign", "IPA", "Today", "The book",
                                   "a", "[aː]", "/a/", "continental", "A rule."]


def test_a_list_whose_leaves_follow_it_is_parted_where_the_print_parts_it():
    div = CONTENTS.replace('<pb xml:id="leaf-1-007" n="v"/>', "").replace(
        '<pb xml:id="leaf-1-008" n="vi"/>', "")
    loose = '<pb xml:id="leaf-1-007" type="apparatus"/><pb xml:id="leaf-1-008" type="apparatus"/>'
    doc = etree.fromstring(f'<TEI xmlns="{TEI_NS}"><text><front>{div}{loose}{REST}</text></TEI>')
    on = {ident: lists.Row(*row) for ident, row in {
        "front.in": ("1-007", "I–X"), "chI": ("1-007", "1–9"), "chI.1": ("1-007", "2 (5)"),
        "chI.2": ("1-008", "7")}.items()}
    made = lists.leaves(doc, book._Leaves(doc), "BOOK", on)
    assert [said(dict(r["cells"])["t"]) for r in made["1-007"].page["body"]] == [
        "Introductory", "Names", "Of names"]
    assert [said(dict(r["cells"])["p"]) for r in made["1-007"].page["body"]] == [
        "I–X", "1–9", "2 (5)"]
    assert [said(dict(r["cells"])["t"]) for r in made["1-008"].page["body"]] == ["Habitat"]
