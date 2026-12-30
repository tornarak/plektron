"""Seams by rule: the generator writes `@part`, from witnesses or a ruling.

A gap's verdict is the two witnesses' where they agree (the first line's measured
indent and the zone label) and `rulings/page_join`'s where they do not. Both sides are
marked, stepping over a footnote or figure at the foot and a plate between the pages.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.tests.test_generate import entry, lines_at, ruled, stores

PROSE = [("MainZone-P", lines_at(["The herd went on"]))]
RUNS_IN = [("MainZone-Continued", lines_at(["over the tundra."]))]


def _rule(tmp_path: Path, page: str, ruling: str) -> None:
    ruled(tmp_path, "page_join", f"{page} | {ruling} | ", by="ed", note="the page shows it")


def _two(tmp_path: Path) -> None:
    stores(tmp_path, "1-021", PROSE)
    stores(tmp_path, "1-022", RUNS_IN)


# --- the verdict -----------------------------------------------------------------

def test_one_witness_saying_continued_leaves_the_gap_unsettled(tmp_path):
    """No indent was measured here, and the label alone may not mark two pages."""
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
    _rule(tmp_path, "1-022", "continues")
    assert gen.seam_verdict("1-022", tmp_path) == ("continued", "ruled")


# --- the marks -------------------------------------------------------------------

def test_a_ruled_gap_marks_both_sides(tmp_path):
    _two(tmp_path)
    _rule(tmp_path, "1-022", "continues")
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
    _rule(tmp_path, "1-022", "resumes")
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
    """A paragraph has no unit to resume, so nothing is written."""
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

def test_a_models_page_turn_says_why_and_the_editors_need_not(tmp_path):
    with pytest.raises(rulings.Malformed, match="says why"):
        ruled(tmp_path, "page_join", "1-022 | continues | ")
    ruled(tmp_path, "page_join", "1-022 | continues | ", by="ed")


def test_a_ruling_with_no_page_to_join_is_dead(tmp_path):
    stores(tmp_path, "1-021", PROSE)
    _rule(tmp_path, "1-021", "continues")
    r = rulings.dead(tmp_path, ["1-021"])
    assert [(d["kind"], d["key"]) for d in r["dead"]] == [("page_join", "1-021")]


# --- a name cut by the turn -------------------------------------------------------

def _cut_name(tmp_path: Path, auto="once") -> tuple[str, str]:
    """`white / fox` over the turn, where `fox` alone is another entry's."""
    entry(tmp_path, "taxon:vulpes", canonical="Vulpes", aliases=[("fox", True)])
    entry(tmp_path, "taxon:vulpes-lagopus", canonical="Vulpes lagopus",
          aliases=[("white fox", auto)])
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["They call it (“white"]))])
    stores(tmp_path, "1-022", [("MainZone-Continued", lines_at(
        ["fox”), and the white fox is", "a fox."]))])
    return gen.build("1-021", tmp_path)[0], gen.build("1-022", tmp_path)[0]


def test_a_name_cut_by_the_turn_links_both_halves_to_the_whole_names_entry(tmp_path):
    _rule(tmp_path, "1-022", "continues")
    before, after = _cut_name(tmp_path)
    assert '(“<rs ref="taxon:vulpes-lagopus" resp="#mz">white</rs></p>' in before
    assert '<rs ref="taxon:vulpes-lagopus" resp="#mz">fox</rs>”), and the white fox is' in after
    assert 'a <rs ref="taxon:vulpes" resp="#mz">fox</rs>.' in after


def test_a_word_cut_with_the_name_stands_whole_at_the_foot(tmp_path):
    _rule(tmp_path, "1-022", "continues")
    entry(tmp_path, "people:chukchi", canonical="Chukchi", aliases=[("Chukchee", "once")])
    entry(tmp_path, "people:reindeer-chukchi", canonical="Reindeer Chukchi",
          aliases=[("Reindeer Chukchee", "once")])
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["at least, among the Rein-"]))])
    stores(tmp_path, "1-022", [("MainZone-Continued", lines_at(["deer Chukchee, in all"]))])
    ref = 'ref="people:reindeer-chukchi" resp="#mz"'
    assert f"<rs {ref}>Reindeer</rs></p>" in gen.build("1-021", tmp_path)[0]
    assert f"<rs {ref}>Chukchee</rs>, in all" in gen.build("1-022", tmp_path)[0]


def test_a_name_is_not_joined_over_a_gap_nothing_runs_across(tmp_path):
    _rule(tmp_path, "1-022", "fresh")
    before, after = _cut_name(tmp_path)
    assert "<rs" not in before
    assert '<rs ref="taxon:vulpes" resp="#mz">fox</rs>”)' in after


def test_a_ruling_on_the_half_outranks_the_name_over_the_turn(tmp_path):
    from harness.lines import page_lines
    _rule(tmp_path, "1-022", "continues")
    _cut_name(tmp_path)
    line = page_lines(tmp_path / "gt/ocr/chukchi-1-022.xml", tmp_path, "1-022")[0]["line_id"]
    ruled(tmp_path, "entity_link", f"{line} | fox | taxon:vulpes", by="ed")
    _, after = _cut_name(tmp_path)
    assert '<rs ref="taxon:vulpes" resp="#gt">fox</rs>”)' in after


@pytest.mark.parametrize("n,ref", [(0, "1-021"), (1, "1-022")])
def test_the_gate_re_derives_a_half_and_refuses_it_once_the_gap_is_fresh(tmp_path, n, ref):
    from harness.validate import validate
    _rule(tmp_path, "1-022", "continues")
    doc = _cut_name(tmp_path)[n]
    out = tmp_path / "tei" / f"chukchi-{ref}.xml"
    out.parent.mkdir(parents=True, exist_ok=True)

    def errors(text: str) -> list[str]:
        out.write_text(text, encoding="utf-8")
        return [e for e in validate(out, {
            "page_ref": ref, "root": str(tmp_path), "figures_on_page": [],
            "ocr_lines": [], "toc_window": []}).errors if "ref=" in e]
    assert not errors(doc)
    _rule(tmp_path, "1-022", "fresh")
    assert errors(doc)
