"""`restore` lays each `gt/lines/` correction into `gt/ocr/`, at its place.

The page is written whole in the order it is read: a correction becomes a line of the
file under its `corr_` id, and leaves the fragment. The review files are keyed to the
order the page was reviewed in, so each key moves with its line.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from lxml import etree
from PIL import Image

from harness import corrections as corr
from harness.review import restore

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
BOX = {"x0": 900, "y0": 300, "x1": 990, "y1": 340}


def _decisions(root: Path, ref: str, texts: dict[int, str]) -> None:
    """Decisions, and the proposal they were adjudicated from; `restore` reads both."""
    p = root / "review" / ref
    p.mkdir(parents=True, exist_ok=True)
    (p / "decision.json").write_text(json.dumps(
        {"lines": {str(k): {"text": v} for k, v in texts.items()}}),
        encoding="utf-8")
    (p / "proposal.json").write_text(json.dumps(
        {"lines": {str(k): {"text": v} for k, v in texts.items()}}),
        encoding="utf-8")


@pytest.fixture
def page(tmp_path: Path):
    """Two ground-truth lines, one correction, and a decision for all three."""
    (tmp_path / "scans").mkdir()
    Image.new("RGB", (1200, 1600), "white").save(
        tmp_path / "scans" / "chukchi-1-048.png")
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)

    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="100" VPOS="{1000 + i * 100}" WIDTH="800" '
        f'HEIGHT="60"><String CONTENT="" HPOS="100" VPOS="{1000 + i * 100}" '
        f'WIDTH="800" HEIGHT="60"/></TextLine>' for i in range(2))
    alto = tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"
    alto.parent.mkdir(parents=True)
    alto.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        f'<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        f'WIDTH="1200" HEIGHT="1600"><TextBlock ID="b1">{lines}'
        "</TextBlock></PrintSpace></Page></Layout></alto>", encoding="utf-8")

    corr.save_lines("1-048", [BOX], tmp_path)
    return tmp_path, alto


def _restore(root, **kw):
    return restore("1-048", root, "gt/ocr", **kw)


def test_a_page_with_a_correction_restores_at_all(page):
    """`restore` verifies its write against a `.xml.tmp`, whose name parses as no ref.
    Without an explicit `ref` the corrections would be folded into one side only, and
    this raises "the write lost or gained lines"."""
    tmp_path, _ = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second", 2: "17"})
    rep = _restore(tmp_path, commit=True)
    assert rep["lines"] == 3
    assert rep["corrections"] == 1
    assert rep["geometry_drift"] == []
    assert rep["text_mismatch"] == []


def test_the_correction_becomes_a_line_of_the_file_where_it_is_read(page):
    """The box is at y 300, above both ALTO lines, so it is read first."""
    tmp_path, alto = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second", 2: "17"})
    _restore(tmp_path, commit=True)
    root = etree.parse(str(alto)).getroot()
    assert [tl.get("ID") for tl in root.iter("{*}TextLine")] == [
        "corr_1-048-300", "l0", "l1"]
    assert [s.get("CONTENT") for s in root.iter("{*}String")] == ["17", "first", "second"]


def test_the_fragment_gives_the_line_up(page):
    tmp_path, alto = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second", 2: "17"})
    _restore(tmp_path, commit=True)
    assert corr.load_lines("1-048", tmp_path) == []
    from harness.lines import page_lines
    assert [r["text"] for r in page_lines(alto, tmp_path, ref="1-048")] == [
        "17", "first", "second"]


def test_the_review_keys_move_with_their_lines(page):
    """Reviewed with the correction at index 2, after the ALTO's lines; written
    first, so its key is 0 and the others move down one."""
    tmp_path, _ = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second", 2: "17"})
    rep = _restore(tmp_path, commit=True)
    for name in ("decision", "proposal"):
        doc = json.loads((tmp_path / "review" / "1-048" / f"{name}.json").read_text())
        assert {k: v["text"] for k, v in doc["lines"].items()} == {
            "0": "17", "1": "first", "2": "second"}
    assert rep["rekeyed"] == 6
    again = _restore(tmp_path, commit=True, force=True)
    assert again["rekeyed"] == 0 and again["text_mismatch"] == []


def test_a_correction_without_a_decision_is_a_partial_restore(page):
    tmp_path, _ = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second"})
    with pytest.raises(ValueError, match="no decision"):
        _restore(tmp_path, commit=True)


def test_the_preview_writes_neither_store(page):
    tmp_path, alto = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second", 2: "17"})
    before_alto = alto.read_bytes()
    before_frag = corr.lines_path("1-048", tmp_path).read_bytes()

    rep = _restore(tmp_path, commit=False)
    assert rep["commit"] is False
    assert alto.read_bytes() == before_alto
    assert corr.lines_path("1-048", tmp_path).read_bytes() == before_frag


def test_text_already_restored_needs_force(page):
    tmp_path, _ = page
    _decisions(tmp_path, "1-048", {0: "", 1: "", 2: "17"})
    _restore(tmp_path, commit=True)
    with pytest.raises(ValueError, match="already holds"):
        _restore(tmp_path, commit=True)
    _restore(tmp_path, commit=True, force=True)


def test_the_report_has_one_key_set_either_way(page):
    tmp_path, _ = page
    _decisions(tmp_path, "1-048", {0: "first", 1: "second", 2: "17"})
    preview = _restore(tmp_path, commit=False)
    committed = _restore(tmp_path, commit=True)
    assert set(preview) == set(committed)
    assert "corrections" in preview


def test_a_discarded_line_is_keyed_empty_without_a_decision(page):
    """A DiscardZone line is not transcribed; the zone is the record of why."""
    tmp_path, alto = page
    from conftest import write_zones
    write_zones(tmp_path, "1-048", [("DiscardZone", 980, 1070),
                                    ("MainZone-P", 1080, 1170)])
    _decisions(tmp_path, "1-048", {1: "second", 2: "17"})
    _restore(tmp_path, commit=True)
    got = [s.get("CONTENT")
           for s in etree.parse(str(alto)).getroot().iter("{*}String")]
    assert got == ["17", "", "second"]


def test_a_discarded_line_is_no_human_edit(page):
    """The edits table records what the adjudicator changed, and nobody read this line."""
    tmp_path, _ = page
    from conftest import write_zones
    write_zones(tmp_path, "1-048", [("DiscardZone", 980, 1070)])
    _decisions(tmp_path, "1-048", {1: "second", 2: "17"})
    rep = _restore(tmp_path, commit=False)
    assert rep["edited_by_human"] == 0


def test_text_on_a_discarded_line_is_refused(page):
    tmp_path, _ = page
    from conftest import write_zones
    write_zones(tmp_path, "1-048", [("DiscardZone", 980, 1070)])
    _decisions(tmp_path, "1-048", {0: "Ъна́нкен", 1: "second", 2: "17"})
    with pytest.raises(ValueError, match="DiscardZone"):
        _restore(tmp_path, commit=True)
