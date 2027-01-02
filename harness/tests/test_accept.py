"""`accept` lays a reading into `llm/ocr/`: the machine's lines and boxes, the reader's text,
and nothing where a line has no reading or a reading no line."""
from __future__ import annotations

from pathlib import Path

import pytest

from harness.accept import accept
from harness.cli import main
from harness.lines import page_lines

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _mz_page(root: Path, ref: str = "1-060", texts=("machine one", "machine two")):
    """A `lines predict`-shaped page: geometry, labels, one String per line."""
    p = root / "mz" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = "".join(
        f'<TextLine ID="mz_{ref}_l{i}" HPOS="100" VPOS="{200 + i * 60}" '
        f'WIDTH="1700" HEIGHT="50" BASELINE="100 {245 + i * 60} 1800 {245 + i * 60}">'
        f'<Shape><Polygon POINTS="100 {200 + i * 60} 1800 {250 + i * 60}"/></Shape>'
        f'<String CONTENT="{t}" HPOS="100" VPOS="{200 + i * 60}" '
        f'WIDTH="1700" HEIGHT="50"/></TextLine>'
        for i, t in enumerate(texts, 1))
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897"><PrintSpace>'
        f'<TextBlock ID="mz_{ref}_r1" TAGREFS="T1">{lines}</TextBlock>'
        "</PrintSpace></Page></Layout>"
        '<Tags><OtherTag ID="T1" TYPE="type" LABEL="MainZone-P"/></Tags></alto>',
        encoding="utf-8")
    return p


def _proposal(root: Path, texts, ref: str = "1-060"):
    """A reading of the raster, never the machine's text: the span diff compares the two."""
    import json
    p = root / "review" / ref / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "ref": ref,
        "status": "PROPOSAL — not ground truth.",
        "lines": {str(i): {"text": t} for i, t in enumerate(texts)},
    }), encoding="utf-8")
    return p


@pytest.fixture
def page(tmp_path):
    from conftest import write_scan, write_zone_config
    _mz_page(tmp_path)
    _proposal(tmp_path, ["human one", "human two"])
    write_scan(tmp_path, "1-060")
    write_zone_config(tmp_path)
    return tmp_path


def _text(p: Path) -> list[str]:
    return [r["text"] for r in page_lines(p)]


def test_the_machines_boxes_carry_the_readers_text(page):
    accept("1-060", page, commit=True)
    src, got = (page_lines(page / d / "chukchi-1-060.xml") for d in ("mz/ocr", "llm/ocr"))
    assert [r["text"] for r in got] == ["human one", "human two"]
    for a, b in zip(src, got, strict=True):
        assert (a["line_id"], a["vpos"], a["baseline"]) == \
               (b["line_id"], b["vpos"], b["baseline"])


def test_the_report_alone_writes_nothing(page):
    rep = accept("1-060", page)
    assert rep == {"ref": "1-060", "lines": 2, "read": [0, 1], "answered": [],
                   "written": False}
    assert not (page / "llm/ocr/chukchi-1-060.xml").exists()
    assert accept("1-060", page, commit=True) == {**rep, "written": True}


@pytest.mark.parametrize("texts, says", [
    (["human one"], "lines have no reading"),
    (["human one", "human two", "no box"], r"readings \[2\] name no line"),
    (["human one", "h\u0306uman two"], "unlicensed"),
])
def test_a_page_with_a_hole_a_stray_or_a_mark_out_of_place_is_refused(page, texts, says):
    _proposal(page, texts)
    with pytest.raises(ValueError, match=says):
        accept("1-060", page, commit=True)
    assert not (page / "llm/ocr/chukchi-1-060.xml").exists()


def test_a_line_in_a_discard_zone_is_empty_and_may_hold_no_text(page):
    """The zone is the record of why the edition does not transcribe it."""
    from conftest import write_zones
    write_zones(page, "1-060", [("DiscardZone", 250, 315), ("MainZone-P", 316, 400)])
    with pytest.raises(ValueError, match="DiscardZone"):
        accept("1-060", page)
    p = page / "review/1-060/proposal.json"
    p.write_text(p.read_text().replace("human one", ""))
    accept("1-060", page, commit=True)
    assert _text(page / "llm/ocr/chukchi-1-060.xml") == ["", "human two"]


def test_a_reading_is_set_against_the_draft_and_never_against_itself(page, capsys):
    """`reading witness` refuses a source that is the page the reading became."""
    gt = page / "gt/ocr/chukchi-1-060.xml"
    gt.parent.mkdir(parents=True)
    gt.write_bytes((page / "mz/ocr/chukchi-1-060.xml").read_bytes())
    diff = ["reading", "witness", "1-060", "--root", str(page), "--store"]
    assert main([*diff, "gt"]) == 1
    assert "independent witness" in capsys.readouterr().err
    assert main([*diff, "mz"]) == 0


def test_a_proposal_with_a_line_left_out_does_not_pass_its_check(page):
    from harness.proposal_check import check
    _proposal(page, ["human one"])
    p = page / "review/1-060/proposal.json"
    assert "1 of 2 lines are not in the file" in [i["issue"] for i in check(p, "1-060", page)]
    _proposal(page, ["human one", "human two"])
    assert not any("not in the file" in i["issue"] for i in check(p, "1-060", page))
