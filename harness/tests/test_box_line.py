"""`reading box`: one gt/ocr/ line's box moved onto its ink, its identity kept."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import A4_300, write_scan, write_zones

from harness.corrections import box_line

REF = "1-172"
#: The number's ink, 60 px below where the segmenter boxed it (`1-172`'s `25.`).
INK = ((1200, 2460, 1330, 2540),)


def _page(tmp_path: Path) -> Path:
    write_scan(tmp_path, REF, ink=INK)
    write_zones(tmp_path, REF, [("MainZone-P", 200, 2300),
                                ("MainZone-Other", 2380, 2600),
                                ("MainZone-P", 2600, 3500)])
    w, h = A4_300
    p = tmp_path / "gt" / "ocr" / f"chukchi-{REF}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
        f'<Page WIDTH="{w}" HEIGHT="{h}"><PrintSpace><TextBlock ID="b">'
        '<TextLine ID="l23" HPOS="1190" VPOS="2400" WIDTH="135" HEIGHT="100" '
        'BASELINE="1190 2499 1325 2499"><Shape><Polygon POINTS="1190 2400 1325 2400 '
        '1325 2500 1190 2500"/></Shape><String CONTENT="25." HPOS="1190" '
        'VPOS="2400" WIDTH="135" HEIGHT="100"/></TextLine>'
        '</TextBlock></PrintSpace></Page></Layout></alto>', encoding="utf-8")
    dec = tmp_path / "review" / REF / "decision.json"
    dec.parent.mkdir(parents=True, exist_ok=True)
    dec.write_text(json.dumps({"ref": REF, "lines": {
        "0": {"text": "25.", "edited": False}}}, indent=1), encoding="utf-8")
    return p


def test_a_dry_run_reports_and_writes_nothing(tmp_path):
    p = _page(tmp_path)
    before = p.read_bytes()
    rep = box_line(REF, 0, {"y0": 2445, "y1": 2550, "x1": 1340}, "below its digits",
                   tmp_path)
    assert rep["now"] == {"x0": 1190, "x1": 1340, "y0": 2445, "y1": 2550}
    assert rep["zone"] == "MainZone-Other" and p.read_bytes() == before


def test_a_committed_box_moves_every_coordinate_and_keeps_the_identity(tmp_path):
    p = _page(tmp_path)
    box_line(REF, 0, {"y0": 2445, "y1": 2550, "x1": 1340}, "below its digits",
             tmp_path, commit=True)
    xml = p.read_text(encoding="utf-8")
    assert ('ID="l23" HPOS="1190" VPOS="2445" WIDTH="150" HEIGHT="105" '
            'BASELINE="1190 2499 1340 2499"') in xml
    assert 'POINTS="1190 2445 1340 2445 1340 2550 1190 2550"' in xml
    assert 'CONTENT="25." HPOS="1190" VPOS="2445" WIDTH="150" HEIGHT="105"' in xml
    dec = json.loads((tmp_path / "review" / REF / "decision.json").read_text())
    assert dec["lines"]["0"]["note"] == "below its digits"


def test_an_edge_on_ink_is_refused(tmp_path):
    _page(tmp_path)
    with pytest.raises(ValueError, match="cuts a letter"):
        box_line(REF, 0, {"y1": 2520}, "x", tmp_path)      # through the digits
    with pytest.raises(ValueError, match="cuts a letter"):
        box_line(REF, 0, {"y0": 2445, "y1": 2550, "x1": 1300}, "x", tmp_path)


def test_a_box_whose_centre_changes_zone_is_refused(tmp_path):
    _page(tmp_path)
    with pytest.raises(ValueError, match="moves from MainZone-Other to MainZone-P"):
        box_line(REF, 0, {"y0": 2560, "y1": 2700}, "x", tmp_path)


def test_a_box_needs_a_note(tmp_path):
    _page(tmp_path)
    with pytest.raises(ValueError, match="needs a note"):
        box_line(REF, 0, {"y1": 2550}, " ", tmp_path)
