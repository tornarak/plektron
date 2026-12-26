"""Seams by rule: the generator writes `@part`, from witnesses or a ruling.

A gap's verdict is the two independent witnesses' where they agree — the first
line's measured indent and the zone label — and `rulings/seams.md`'s where they
do not (`generate.seam_verdict`). The generator marks both sides: the first
flow element of the page after the gap, the last of the page before it,
stepping over a footnote or a figure at the page's foot and over a plate
between the two pages.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.tests.test_generate import lines_at, stores

PROSE = [("MainZone-P", lines_at(["The herd went on"]))]
RUNS_IN = [("MainZone-Continued", lines_at(["over the tundra."]))]


def _rule(tmp_path: Path, *rows: str) -> None:
    d = tmp_path / rulings.DIR
    d.mkdir(parents=True, exist_ok=True)
    (d / rulings.SEAMS).write_text(
        "| ref | ruling | by | note |\n|---|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8")


def _two(tmp_path: Path) -> None:
    stores(tmp_path, "1-021", PROSE)
    stores(tmp_path, "1-022", RUNS_IN)


# --- the verdict -----------------------------------------------------------------

def test_one_witness_saying_continued_leaves_the_gap_unsettled(tmp_path):
    """The label alone may not write markup on two pages: no indent was
    measured here, so the gap waits for a ruling (`tei gaps` lists it)."""
    _two(tmp_path)
    assert gen.seam_verdict("1-022", tmp_path) == ("", "unsettled")


def test_one_witness_saying_fresh_is_what_an_unwritten_seam_means(tmp_path):
    stores(tmp_path, "1-021", PROSE)
    stores(tmp_path, "1-022", PROSE)
    assert gen.seam_verdict("1-022", tmp_path) == ("fresh", "label")


def test_two_witnesses_that_agree_settle_it(tmp_path, monkeypatch):
    _two(tmp_path)
    digest = __import__("harness.zones", fromlist=["zones_digest"]).zones_digest(
        "1-022", tmp_path)
    monkeypatch.setattr("harness.zones.load_opens", lambda root: {"pages": {
        "1-022": {"opens": "flush to the measure", "zones": digest}}})
    assert gen.seam_verdict("1-022", tmp_path) == ("continued", "witnesses")


def test_a_ruling_settles_what_the_witnesses_do_not(tmp_path):
    _two(tmp_path)
    _rule(tmp_path, "| 1-022 | continues | ed | the sentence runs on |")
    assert gen.seam_verdict("1-022", tmp_path) == ("continued", "ruled")


# --- the marks -------------------------------------------------------------------

def test_a_ruled_gap_marks_both_sides(tmp_path):
    _two(tmp_path)
    _rule(tmp_path, "| 1-022 | continues | ed | the sentence runs on |")
    before, rep_a = gen.build("1-021", tmp_path)
    after, rep_b = gen.build("1-022", tmp_path)
    assert '<p part="I">The herd went on' in before
    assert '<p part="F">over the tundra.' in after
    assert (rep_a["seam_after"], rep_b["seam_before"]) == ("continued", "continued")


def test_an_unsettled_gap_writes_nothing(tmp_path):
    _two(tmp_path)
    before, _ = gen.build("1-021", tmp_path)
    after, _ = gen.build("1-022", tmp_path)
    assert "part=" not in before and "part=" not in after


@pytest.mark.parametrize("body,before,after,want", [
    (["  <pb/>", "  <p>a</p>", "  <p>b</p>", '  <note n="1">x</note>'],
     "continued", "continued", ['  <p part="F">a</p>', '  <p part="I">b</p>']),
    (["  <pb/>", "  <!-- c -->", "  <p>only</p>", "  <figure/>"],
     "continued", "continued", ['  <p part="M">only</p>']),
    (["  <pb/>", "  <list>l</list>", "  <p>b</p>"],
     "continued", "", ["  <list>l</list>"]),          # not fragmentable: left
    # `@part` is undefined on `<quote>`: the paragraph inside carries it.
    (["  <pb/>", '  <quote resp="#llm">\n    <p>q</p>\n  </quote>'],
     "continued", "continued", ['  <quote resp="#llm">\n    <p part="M">q</p>\n  </quote>']),
    (["  <pb/>", "  <quote>\n    <p>a</p>\n    <p>b</p>\n  </quote>", "  <p>c</p>"],
     "continued", "", ['  <quote>\n    <p part="F">a</p>\n    <p>b</p>\n  </quote>']),
])
def test_the_edges_are_the_flow_and_not_the_foot(body, before, after, want):
    got = gen._mark_seams(body, before, after)
    assert [x for x in got if x in want] == want


LIST = '      <list type="numbered" resp="#llm" source="patches/x.xml">\n' \
       '    <item>14. a</item>\n    <item>15. b</item>\n  </list>'
TABLE = '      <table resp="#llm" source="patches/y.xml">\n' \
        '    <row><cell>a</cell></row>\n    <row><cell>b</cell></row>\n  </table>'
QUOTE = '      <quote resp="#llm">\n        <p>“a</p>\n        <p>b</p>\n      </quote>'


def test_a_ruled_resume_is_its_own_verdict(tmp_path):
    _two(tmp_path)
    _rule(tmp_path, "| 1-022 | resumes | ed | the list goes on at item 15 |")
    assert gen.seam_verdict("1-022", tmp_path) == ("resumed", "ruled")


@pytest.mark.parametrize("verdict,unit_linked", [("continued", True),
                                                 ("resumed", False)])
@pytest.mark.parametrize("block,kind,unit", [(LIST, "list", "item"),
                                             (TABLE, "table", "row")])
def test_a_container_running_out_is_linked_forward(verdict, unit_linked, block,
                                                   kind, unit):
    """`1-100` → `1-101`: `@next` at the first of its kind on the next page, the
    container under both verdicts, its last unit under `continued` alone."""
    (got,) = [b for b in gen._mark_seams(["  <pb/>", block], "", verdict,
                                         "1-100", "1-101") if kind in b]
    assert f'<{kind} ' in got and f'next="#{kind}-1-101-1"' in got
    assert (f'next="#{unit}-1-101-1"' in got) == unit_linked
    assert got.count("next=") == (2 if unit_linked else 1)
    assert "xml:id" not in got and "part=" not in got


@pytest.mark.parametrize("verdict,unit_id", [("continued", True), ("resumed", False)])
def test_a_container_running_in_carries_the_id_it_is_linked_by(verdict, unit_id):
    (got,) = [b for b in gen._mark_seams([LIST, "  <p>after</p>"], verdict, "",
                                         "1-101", "1-102") if "list" in b]
    assert 'xml:id="list-1-101-1"' in got
    assert ('xml:id="item-1-101-1"' in got) == unit_id
    assert "next=" not in got


def test_a_quotation_is_linked_and_its_paragraph_parted_only_if_it_continues():
    """`3-054` → `3-055` mid-sentence; `3-115` → `3-116` at a new paragraph."""
    (out_c,) = gen._mark_seams([QUOTE], "", "continued", "3-054", "3-055")
    assert 'next="#quote-3-055-1"' in out_c and out_c.count('part="I"') == 1
    assert out_c.index('part="I"') > out_c.index("<p>“a</p>")
    (in_c,) = gen._mark_seams([QUOTE], "continued", "", "3-055", "3-056")
    assert 'xml:id="quote-3-055-1"' in in_c and '<p part="F">“a</p>' in in_c
    (in_r,) = gen._mark_seams([QUOTE], "resumed", "", "3-116", "3-117")
    assert 'xml:id="quote-3-116-1"' in in_r and "part=" not in in_r


def test_a_resumed_paragraph_is_not_parted():
    """A paragraph has no unit to resume: `resumed` at a `<p>` writes nothing,
    which is what `fresh` writes there too."""
    assert gen._mark_seams(["  <p>a</p>"], "resumed", "resumed", "1-021",
                           "1-022") == ["  <p>a</p>"]


def test_a_patch_block_marks_its_first_and_last_elements(tmp_path):
    """A structure patch may set a `<p>` beside its table: the gap before is the
    paragraph's, the gap after the table's."""
    block = ('      <p resp="#llm" source="patches/z.xml">head</p>\n'
             + TABLE.lstrip())
    (got,) = gen._mark_seams([block], "continued", "resumed", "3-004", "3-005")
    assert '<p resp="#llm" source="patches/z.xml" part="F">' in got
    assert 'next="#table-3-005-1"' in got and 'next="#row-' not in got


def test_a_plate_between_the_pages_is_stepped_over(tmp_path):
    from harness.zones import set_split
    stores(tmp_path, "1-021", PROSE)
    stores(tmp_path, "1-023", RUNS_IN)
    set_split("1-022", "plate", tmp_path)
    assert gen.text_neighbour("1-023", tmp_path, -1) == "1-021"
    assert gen.text_neighbour("1-021", tmp_path, 1) == "1-023"


def test_a_text_page_nobody_has_read_stops_the_join(tmp_path):
    stores(tmp_path, "1-023", RUNS_IN)
    assert gen.text_neighbour("1-023", tmp_path, -1) is None


# --- the store -------------------------------------------------------------------

def test_tei_seam_writes_a_ruling_and_refuses_one_without_a_reason(tmp_path):
    rep = rulings.set_seam(tmp_path, "1-022", "continues", "runs on", commit=True)
    assert rep["committed"] and rulings.seams(tmp_path)["1-022"][0] == "continues"
    rulings.set_seam(tmp_path, "1-022", "fresh", "a new paragraph", commit=True)
    assert rulings.seams(tmp_path) == {"1-022": ("fresh", "ed", "a new paragraph")}
    with pytest.raises(rulings.Malformed, match="says why"):
        rulings.set_seam(tmp_path, "1-023", "fresh", "  ")


def test_a_report_only_ruling_writes_nothing(tmp_path):
    rulings.set_seam(tmp_path, "1-022", "continues", "runs on")
    assert not (tmp_path / rulings.DIR / rulings.SEAMS).exists()


def test_a_ruling_with_no_page_to_join_is_dead(tmp_path):
    stores(tmp_path, "1-021", PROSE)
    _rule(tmp_path, "| 1-021 | continues | ed | nothing before it |")
    r = rulings.dead(tmp_path, ["1-021"])
    assert [(d["kind"], d["key"]) for d in r["dead"]] == [("seam", "1-021")]
