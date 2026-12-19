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
    monkeypatch.setattr(gen, "load_opens", lambda root: {"pages": {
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
