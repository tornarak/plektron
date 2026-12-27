"""`restore` from `mz/ocr/`, the source for a page nobody has keyed.

A page with no ground truth is built from a prediction and an adjudication: the machine's
geometry is adopted, its text reaches `gt/` only through a decision.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness.cli import main
from harness.review import restore, save_decisions

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _mz_page(root: Path, ref: str = "1-060", texts=("machine one", "machine two")):
    """An `ocr predict`-shaped page: geometry, labels, one String per line."""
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
    """A reading of the raster, never the machine's text: the span diff compares the two.

    `save_decisions` needs one, since it records whether the human changed each line.
    """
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
    _mz_page(tmp_path)
    _proposal(tmp_path, ["human one", "human two"])
    # Deliberately not what the machine read.
    save_decisions("1-060", {0: {"text": "human one"}, 1: {"text": "human two"}},
                   tmp_path)
    return tmp_path


def test_a_page_with_no_ground_truth_can_be_built_from_a_prediction(page):
    rep = restore("1-060", page, "mz/ocr", commit=True)
    assert rep["mode"] == "restoration"
    target = page / "gt" / "ocr" / "chukchi-1-060.xml"
    assert target.exists(), "restore must create the ground-truth file"
    assert rep["lines"] == 2 and not rep["geometry_drift"] and not rep["text_mismatch"]


def test_the_machine_text_does_not_reach_the_ground_truth(page):
    """Text arrives only through `decision.json`."""
    from harness.lines import page_lines
    restore("1-060", page, "mz/ocr", commit=True)
    got = [r["text"] for r in page_lines(page / "gt" / "ocr" / "chukchi-1-060.xml")]
    assert got == ["human one", "human two"]
    assert "machine one" not in got


def test_the_machine_geometry_does_survive(page):
    """A page nobody has segmented has no other lines to write text into."""
    from harness.lines import page_lines
    restore("1-060", page, "mz/ocr", commit=True)
    src = page_lines(page / "mz" / "ocr" / "chukchi-1-060.xml")
    out = page_lines(page / "gt" / "ocr" / "chukchi-1-060.xml")
    # `strict`, so a restore that changed the line count fails here.
    for a, b in zip(src, out, strict=True):
        assert (a["line_id"], a["vpos"], a["baseline"]) == \
               (b["line_id"], b["vpos"], b["baseline"])


def test_the_preview_writes_nothing(page):
    rep = restore("1-060", page, "mz/ocr")
    assert rep["commit"] is False
    assert not (page / "gt" / "ocr" / "chukchi-1-060.xml").exists()


def test_a_partial_adjudication_is_still_refused(tmp_path):
    """A line with no decision would be an invisible hole in the ground truth."""
    _mz_page(tmp_path)
    _proposal(tmp_path, ["human one", "human two"])
    save_decisions("1-060", {0: {"text": "human one"}}, tmp_path)
    with pytest.raises(ValueError, match="have no decision"):
        restore("1-060", tmp_path, "mz/ocr", commit=True)


def test_restoring_twice_needs_force(page):
    """The second write replaces human work."""
    restore("1-060", page, "mz/ocr", commit=True)
    with pytest.raises(ValueError, match="already holds"):
        restore("1-060", page, "mz/ocr", commit=True)
    rep = restore("1-060", page, "mz/ocr", force=True, commit=True)
    assert rep["mode"] == "restoration", "source is still mz/, so still not a revision"


def test_mz_satisfies_the_span_diffs_second_witness_rule(page, capsys):
    """`reading witness` refuses a source that resolves to the ground truth the proposal
    produced."""
    restore("1-060", page, "mz/ocr", commit=True)
    diff = ["reading", "witness", "1-060", "--root", str(page), "--store"]
    assert main([*diff, "gt"]) == 1
    assert "independent witness" in capsys.readouterr().err
    assert main([*diff, "mz"]) == 0


def test_a_revision_is_named_not_discovered(page):
    """`mode` follows the store the caller named."""
    assert restore("1-060", page, "mz/ocr", commit=True)["mode"] == "restoration"
    rep = restore("1-060", page, "gt/ocr", force=True, commit=False)
    assert rep["mode"] == "revision"


def test_a_decision_with_no_line_is_refused(page):
    """A decision keyed past the page's last index would otherwise be lost without a
    report."""
    save_decisions("1-060", {0: {"text": "human one"}, 1: {"text": "human two"},
                             7: {"text": "text with no box"}}, page)
    with pytest.raises(ValueError, match=r"decisions \[7\] name no line"):
        restore("1-060", page, "mz/ocr", commit=True)
    assert not (page / "gt" / "ocr" / "chukchi-1-060.xml").exists()


def test_the_restore_report_has_one_key_set_either_way(page):
    """A record list whose keys vary degrades TOON to its verbose nested form."""
    assert (set(restore("1-060", page, "mz/ocr", commit=False))
            == set(restore("1-060", page, "mz/ocr", commit=True)))
