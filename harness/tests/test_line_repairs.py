"""`lines add` and `lines omit`: a printed line given a box, and ink said to need none.

A box in no zone is refused: ink that no region covers is a defect in the zoning, so the
refusal names `zones edit`.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from harness import corrections as corr
from harness import fixes
from harness.lines import alto_for_lines, page_lines

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
IN_ZONE = {"x0": 300, "y0": 620, "x1": 420, "y1": 660}
OUT_OF_ZONE = {"x0": 300, "y0": 1400, "x1": 420, "y1": 1440}


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "scans").mkdir()
    Image.new("RGB", (1200, 1600), "white").save(
        tmp_path / "scans" / "chukchi-1-048.png")
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)
    alto = tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"
    alto.parent.mkdir(parents=True)
    alto.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        '<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        'WIDTH="1200" HEIGHT="1600"><TextBlock ID="b1">'
        '<TextLine ID="l0" HPOS="100" VPOS="900" WIDTH="800" HEIGHT="60">'
        '<String CONTENT="x" HPOS="100" VPOS="900" WIDTH="800" HEIGHT="60"/>'
        "</TextLine></TextBlock></PrintSpace></Page></Layout></alto>",
        encoding="utf-8")
    return tmp_path


def zones(root: Path) -> None:
    d = root / "gt" / "zones"
    d.mkdir(parents=True, exist_ok=True)
    (d / "chukchi-1-048.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        '<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        'WIDTH="1200" HEIGHT="1600">'
        '<TextBlock ID="z1" TAGREFS="BT1" HPOS="80" VPOS="600" WIDTH="1040" '
        'HEIGHT="400"/></PrintSpace></Page></Layout>'
        '<Tags><OtherTag ID="BT1" TYPE="type" LABEL="MainZone-P"/></Tags>'
        "</alto>", encoding="utf-8")


def boxes(root):
    return [tuple(r["box"]) for r in fixes.load("1-048", root)]


def test_a_page_with_no_zoning_is_refused(root):
    with pytest.raises(ValueError, match="zones edit"):
        corr.add_line("1-048", IN_ZONE, root, commit=True)
    assert not fixes.fixes_path("1-048", root).exists()


def test_a_box_in_no_zone_is_refused_and_names_the_zone_editor(root):
    zones(root)
    with pytest.raises(ValueError, match="no zone.*zones edit"):
        corr.add_line("1-048", OUT_OF_ZONE, root, commit=True)
    assert boxes(root) == []


def test_a_box_over_a_line_that_is_there_is_refused(root):
    zones(root)
    with pytest.raises(ValueError, match="line 0"):
        corr.add_line("1-048", {"x0": 200, "y0": 910, "x1": 400, "y1": 950}, root, commit=True)


def test_nothing_is_written_without_commit(root):
    zones(root)
    assert corr.add_line("1-048", IN_ZONE, root)["commit"] is False
    assert boxes(root) == []


def test_an_added_line_joins_the_page_empty_and_keeps_its_neighbours(root):
    zones(root)
    corr.add_line("1-048", IN_ZONE, root, commit=True)
    second = {"x0": 300, "y0": 700, "x1": 420, "y1": 740}
    corr.add_line("1-048", second, root, commit=True)
    assert boxes(root) == [(300, 620, 420, 660), (300, 700, 420, 740)]
    recs = page_lines(alto_for_lines("1-048", root, "gt/ocr"), root, ref="1-048")
    assert [r["text"] for r in recs if r["src"] == "corr"] == ["", ""]


def test_an_added_line_can_be_taken_back_until_it_is_keyed(root):
    zones(root)
    corr.add_line("1-048", IN_ZONE, root, commit=True)
    corr.add_line("1-048", IN_ZONE, root, commit=True, withdraw=True)
    assert boxes(root) == []
    corr.add_line("1-048", IN_ZONE, root, commit=True)
    from harness.doubts import answer
    answer("1-048", 1, root, text="keyed", commit=True)
    with pytest.raises(ValueError, match="no added line"):
        corr.add_line("1-048", IN_ZONE, root, commit=True, withdraw=True)


def test_withdrawing_a_line_nobody_added_is_refused(root):
    zones(root)
    with pytest.raises(ValueError, match="no added line"):
        corr.add_line("1-048", IN_ZONE, root, commit=True, withdraw=True)


@pytest.mark.parametrize("kind, line, held", [
    ("ink", None, {}),
    ("keyed", 0, {"covered_by": 0}),
    ("column", None, {"untranscribed": True}),
])
def test_each_reason_is_recorded_as_its_own(root, kind, line, held):
    corr.omit_ink("1-048", OUT_OF_ZONE, kind, "why", root, commit=True, line=line)
    [r] = corr.load_ink_exempt(root)["1-048"]
    assert r == {**OUT_OF_ZONE, "note": "why", **held}


def test_keyed_names_a_line_the_page_has(root):
    with pytest.raises(ValueError, match="--in"):
        corr.omit_ink("1-048", OUT_OF_ZONE, "keyed", "why", root, commit=True)
    with pytest.raises(ValueError, match="no line 9"):
        corr.omit_ink("1-048", OUT_OF_ZONE, "keyed", "why", root, commit=True, line=9)
    with pytest.raises(ValueError, match="--in"):
        corr.omit_ink("1-048", OUT_OF_ZONE, "ink", "why", root, commit=True, line=0)


def test_a_reason_can_be_withdrawn_and_its_neighbour_stays(root):
    other = {"x0": 1, "x1": 5, "y0": 10, "y1": 20}
    corr.omit_ink("1-048", OUT_OF_ZONE, "ink", "smudge", root, commit=True)
    corr.omit_ink("1-048", other, "ink", "rule", root, commit=True)
    corr.omit_ink("1-048", OUT_OF_ZONE, "ink", "a mistake", root, commit=True, withdraw=True)
    assert [r["note"] for r in corr.load_ink_exempt(root)["1-048"]] == ["rule"]
    with pytest.raises(ValueError, match="no such ruling"):
        corr.omit_ink("1-048", OUT_OF_ZONE, "ink", "x", root, commit=True, withdraw=True)
