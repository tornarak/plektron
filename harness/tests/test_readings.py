"""Accepting a reading: into the text at `#llm`, and what holds a page back.

A model's reading may reach the edition, always marked, and never as ground truth. So the
tests are the ways that could quietly stop being true: a `#gt` on a page nobody read, a
mark missing from the page, a line in `gt/ocr/`, a question of the check's left open.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_scan, write_zone_config, write_zones
from lxml import etree
from test_mz_to_gt import _mz_page

from harness import readings as R
from harness.accept import accept
from harness.cli import main
from harness.generate import build
from harness.review import patch_decisions, restore, save_decisions
from harness.validate import Report, _rule_provenance

REF = "1-060"
TEXT = ["the camp of Uweˊlen was", "a plain line of prose", "a doubtful line"]


def _page(root: Path, ref: str = REF, texts=TEXT, flag: int | None = 2) -> None:
    _mz_page(root, ref, texts=tuple(f"machine {i}" for i in range(len(texts))))
    write_zones(root, ref, [("MainZone-P", 150, 250 + 60 * len(texts))])
    write_scan(root, ref)               # blank: publishing looks for print no line holds
    write_zone_config(root)
    lines = {str(i): {"text": t, **({"resolved": "Uweˊlen: U+02CA"} if "ˊ" in t else {})}
             for i, t in enumerate(texts)}
    if flag is not None:
        lines[str(flag)] |= {"doubt": {texts[flag].split()[-1]: "smudged"}}
    p = root / "review" / ref / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ref": ref, "lines": lines}), encoding="utf-8")


def _accept(root: Path, ref: str = REF) -> dict:
    return accept(ref, root, commit=True)


def test_an_accepted_page_is_llm_throughout_and_gt_ocr_never_sees_it(tmp_path):
    _page(tmp_path)
    rep = _accept(tmp_path)
    assert rep["mode"] == "reading" and rep["stood"] == [0, 1, 2]
    assert not (tmp_path / "gt/ocr").exists() or not list((tmp_path / "gt/ocr").iterdir())
    tei, _ = build(REF, tmp_path)
    assert '<body resp="#llm">' in tei and "a plain line of prose" in tei
    assert "#gt" not in tei


def test_a_ruled_form_on_an_unreviewed_page_has_llm_glyphs(tmp_path):
    from harness.generate import _tier1_spans
    by_line = {0: [{"text": "Uweˊlen", "index": 0, "line": 0}]}
    tags = _tier1_spans([(0, TEXT[0])], by_line, [0], frozenset({"ckt"}),
                        lambda form, i: ("ckt", "#llm"), R.LLM_RANK)[0][2]
    assert '<seg resp="#llm">' in tags


def test_ground_truth_supersedes_the_reading_and_refuses_another(tmp_path):
    _page(tmp_path)
    _accept(tmp_path)
    save_decisions(REF, {i: {"text": t} for i, t in enumerate(TEXT)}, tmp_path)
    restore(REF, tmp_path, "mz/ocr", commit=True)
    assert R.text_source(REF, tmp_path)[1] == R.GT_RANK
    assert not (tmp_path / R.LLM_STORE / "chukchi-1-060.xml").exists()
    assert "<body>" in build(REF, tmp_path)[0]
    with pytest.raises(ValueError, match="gt/ocr/ holds this page"):
        _accept(tmp_path)


@pytest.mark.parametrize("have,want", [('<body resp="#llm">', "<body>"),
                                       ("<body>", '<body resp="#llm">')])
def test_validate_holds_the_mark_to_the_store_in_both_directions(tmp_path, have, want):
    _page(tmp_path)
    _accept(tmp_path)
    tei, _ = build(REF, tmp_path)
    if have == '<body resp="#llm">':
        tei = tei.replace(have, want)
    else:                             # restored since, so the page's mark is stale
        save_decisions(REF, {i: {"text": t} for i, t in enumerate(TEXT)}, tmp_path)
        restore(REF, tmp_path, "mz/ocr", commit=True)
    out = tmp_path / "tei" / "chukchi-1-060.xml"
    out.parent.mkdir(exist_ok=True)
    out.write_text(tei, encoding="utf-8")
    r = Report()
    _rule_provenance(etree.fromstring(tei.encode()), None,
                     {"page_ref": REF, "root": str(tmp_path)}, r)
    assert any("<body> says" in e for e in r.errors)


def test_a_human_ruling_is_laid_over_the_reading_and_leaves_the_page_llm(tmp_path):
    """A save of listed lines is partial: it rules those and claims no other."""
    _page(tmp_path)
    patch_decisions([{"ref": REF, "index": 2, "prior": TEXT[2],
                      "text": "a settled line", "note": "read"}], tmp_path)
    assert 2 not in _accept(tmp_path)["stood"]
    tei, _ = build(REF, tmp_path)
    assert "a settled line" in tei and '<body resp="#llm">' in tei
    with pytest.raises(ValueError, match="has not been reviewed whole"):
        restore(REF, tmp_path, "mz/ocr")


def _line_text(root: Path, i: int, text: str, ref: str = REF, **fields) -> None:
    p = root / "review" / ref / "proposal.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["lines"][str(i)] = {"text": text, **fields}
    p.write_text(json.dumps(doc), encoding="utf-8")


def test_a_question_of_the_checks_left_open_holds_the_page(tmp_path):
    """The comma at a line's end the draft lacks: 99 went in by the door that never asked."""
    _page(tmp_path)
    _line_text(tmp_path, 1, "machine 1 of prose,")
    with pytest.raises(ValueError, match="line 1"):
        _accept(tmp_path)
    assert R.text_refs(tmp_path) == []
    _line_text(tmp_path, 1, "machine 1 of prose,", as_printed={"prose,": "a comma"})
    assert _accept(tmp_path)["stood"] == [0, 1, 2]


def test_accepting_a_page_again_does_not_touch_an_unchanged_file(tmp_path):
    """Or the page built from it reads as out of date."""
    _page(tmp_path)
    assert _accept(tmp_path)["written"]
    path = R.text_source(REF, tmp_path)[0]
    was = path.stat().st_mtime_ns
    assert not _accept(tmp_path)["written"] and path.stat().st_mtime_ns == was
    _line_text(tmp_path, 1, "another line of prose")
    assert _accept(tmp_path)["written"]


def test_a_sweep_reports_a_bad_page_and_lays_the_rest(tmp_path, capsys):
    _page(tmp_path)
    _page(tmp_path, ref="1-061")
    p = tmp_path / "review/1-061/proposal.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    del doc["lines"]["1"]
    p.write_text(json.dumps(doc), encoding="utf-8")
    argv = ["reading", "accept", "--all", "--root", str(tmp_path)]
    assert main(argv) == 1 and R.text_refs(tmp_path) == []      # a report writes nothing
    assert main([*argv, "--commit"]) == 1
    assert R.text_refs(tmp_path) == [REF]


def test_named_pages_are_written_together_or_not_at_all(tmp_path):
    _page(tmp_path)
    _page(tmp_path, ref="1-061")
    _line_text(tmp_path, 1, "machine 1 of prose,", ref="1-061")
    assert main(["reading", "accept", REF, "1-061", "--commit", "--root", str(tmp_path)]) == 1
    assert R.text_refs(tmp_path) == []
