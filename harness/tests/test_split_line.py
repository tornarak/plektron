"""`lines split`: one gt/ocr/ line the segmenter ran across a gutter, parted in two."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import A4_300, write_scan

from harness.corrections import split_line
from harness.fixes import load
from harness.lines import page_lines

REF = "1-100"
TEXT = "1. Teñ-uweˊlᴇ (“quite black”). 9. Čêˊčhên (“under-leg grayish”"
#: The two entries' ink: left 585–1200, right 1560–2350, a bare gutter between.
INK = ((585, 2511, 1200, 2561), (1560, 2511, 2350, 2561))


def _page(tmp_path: Path) -> Path:
    import unicodedata
    write_scan(tmp_path, REF, ink=INK)
    w, h = A4_300
    p = tmp_path / "gt" / "ocr" / f"chukchi-{REF}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    text = unicodedata.normalize("NFD", TEXT)
    p.write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
        f'<Page WIDTH="{w}" HEIGHT="{h}"><PrintSpace><TextBlock ID="b">'
        '<TextLine ID="l0" HPOS="585" VPOS="2400" WIDTH="1767" HEIGHT="50" '
        'BASELINE="585 2440 2352 2440"><String CONTENT="above"/></TextLine>'
        '<TextLine ID="l1" HPOS="585" VPOS="2511" WIDTH="1767" HEIGHT="50" '
        'BASELINE="585 2541 2352 2541"><Shape><Polygon POINTS="585 2511 2352 2511 '
        f'2352 2561 585 2561"/></Shape><String CONTENT="{text}"/></TextLine>'
        '</TextBlock></PrintSpace></Page></Layout></alto>', encoding="utf-8")
    dec = tmp_path / "review" / REF / "decision.json"
    dec.parent.mkdir(parents=True, exist_ok=True)
    dec.write_text(json.dumps({"ref": REF, "lines": {
        "0": {"text": "above", "edited": False},
        "1": {"text": text, "edited": False}}}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return p


def test_a_dry_run_reports_the_halves_and_writes_nothing(tmp_path):
    p = _page(tmp_path)
    before = p.read_bytes()
    rep = split_line(REF, 1, 1380, "9. Č", tmp_path)       # a typed, precomposed Č
    assert rep["left"].endswith("black”).") and rep["right"].startswith("9. ")
    assert p.read_bytes() == before and load(REF, tmp_path) == []


def test_a_cut_through_ink_is_refused_and_says_where_the_paper_is_bare(tmp_path):
    _page(tmp_path)
    with pytest.raises(ValueError, match=r"nearest places .* 1205–1555"):
        split_line(REF, 1, 900, "9. Č", tmp_path)


#: A table's cells either side of a printed rule, each nearer to it than a cut's clear strip.
CELLS = ((585, 2511, 1200, 2561), (1211, 2511, 2350, 2561))


def _mask(tmp_path, *ink):
    from harness.lines import ink_mask
    return ink_mask(write_scan(tmp_path, REF, ink=(*CELLS, *ink)))


def test_a_printed_column_rule_may_be_cut_at(tmp_path):
    from harness.corrections import cut_fault, cuts
    box = (585, 2511, 2352, 2561)
    mask = _mask(tmp_path, (1205, 2300, 1207, 2800))
    assert cuts(mask, box, tmp_path) == [(1205, 1206)]
    assert not cut_fault(mask, box, 1205, tmp_path)
    assert "nearest places it may be cut are x 1205–1206" in cut_fault(mask, box, 900, tmp_path)


def test_a_stroke_no_taller_than_its_line_is_a_letter(tmp_path):
    from harness.corrections import cut_fault
    mask = _mask(tmp_path, (1205, 2511, 1207, 2561))
    assert "cut nowhere" in cut_fault(mask, (585, 2511, 2352, 2561), 1205, tmp_path)


@pytest.mark.parametrize("before", ["X", "1. ", "“"])
def test_the_text_cut_must_occur_once_and_not_at_the_start(tmp_path, before):
    _page(tmp_path)
    with pytest.raises(ValueError, match="exactly once"):
        split_line(REF, 1, 1380, before, tmp_path)


def test_a_committed_split_keeps_the_left_identity_and_adds_the_right(tmp_path):
    p = _page(tmp_path)
    split_line(REF, 1, 1380, "9. Č", tmp_path, commit=True)
    recs = page_lines(p, tmp_path, ref=REF)
    assert [r["line_id"] for r in recs] == ["l0", "l1", "corr_1-100-2511-1380"]
    left, right = recs[1], recs[2]
    assert left["index"] == 1 and left["width"] == 1380 - 585
    assert left["text"].endswith("black”).")
    assert right["index"] == 2 and right["text"][:3] == "9. "
    assert right["hpos"] == 1380 and load(REF, tmp_path) == []
    dec = json.loads((tmp_path / "review" / REF / "decision.json").read_text())
    assert dec["lines"]["1"]["text"].endswith("black”).")
    note = dec["lines"]["1"]["note"]
    assert note.endswith("split at x 1380: the right column's text is corr_1-100-2511-1380")
    assert dec["lines"]["2"]["text"] == right["text"]


def test_a_split_keeps_the_note_the_line_already_had(tmp_path):
    _page(tmp_path)
    p = tmp_path / "review" / REF / "decision.json"
    data = json.loads(p.read_text())
    data["lines"]["1"]["note"] = "the editor's own remark"
    p.write_text(json.dumps(data))
    split_line(REF, 1, 1380, "9. Č", tmp_path, commit=True)
    note = json.loads(p.read_text())["lines"]["1"]["note"]
    assert note.startswith("the editor's own remark; split at x 1380")


def test_nothing_is_retyped(tmp_path):
    """The two halves are the line, divided: every character kept, in order."""
    import unicodedata
    _page(tmp_path)
    rep = split_line(REF, 1, 1380, "9. Č", tmp_path)
    whole = unicodedata.normalize("NFD", TEXT)
    assert rep["left"] + " " + rep["right"] == whole
