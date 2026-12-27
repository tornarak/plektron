"""Publishing unreviewed: what may, at what rank, and what stops it.

The claim held here is the ruling's (2026-12-26): a model's reading may reach the
edition, always marked, and never as ground truth. So the tests are the ways that
could quietly stop being true — a `#gt` on a page nobody read, a mark missing from
the page, a line in `gt/ocr/`, a sample somebody can redraw, a `pass` from too few.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_scan, write_zone_config, write_zones
from lxml import etree
from test_mz_to_gt import _mz_page

from harness import readings as R
from harness.generate import build
from harness.layout import ProjectError, _project, project
from harness.review import parse_issues, patch_decisions, restore, save_decisions
from harness.validate import Report, _rule_provenance

REF = "1-060"
TEXT = ["the camp of Uweˊlen was", "a plain line of prose", "a doubtful line"]


def _rule(root: Path, sample=0.5, max_error=0.01, **kw) -> None:
    p = root / "project.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["readings_publish"] = {"ruling": "the editor's, in words",
                               "sample": sample, "max_error": max_error, **kw}
    p.write_text(json.dumps(rec), encoding="utf-8")


def _page(root: Path, ref: str = REF, texts=TEXT, flag: int | None = 2) -> None:
    _mz_page(root, ref, texts=tuple(f"machine {i}" for i in range(len(texts))))
    write_zones(root, ref, [("MainZone-P", 150, 250 + 60 * len(texts))])
    write_scan(root, ref)               # blank: publishing looks for print no line holds
    write_zone_config(root)
    lines = {str(i): {"text": t} for i, t in enumerate(texts)}
    if flag is not None:
        lines[str(flag)] |= {"note": "smudged", "class": "doubt"}
    p = root / "review" / ref / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ref": ref, "lines": lines}), encoding="utf-8")


def _publish(root: Path, ref: str = REF) -> dict:
    return restore(ref, root, "mz/ocr", commit=True, reading=True)


def test_a_published_page_is_llm_throughout_and_gt_ocr_never_sees_it(tmp_path):
    _rule(tmp_path)
    _page(tmp_path)
    rep = _publish(tmp_path)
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


def test_without_the_ruling_a_reading_in_the_store_builds_nothing(tmp_path):
    _rule(tmp_path)
    _page(tmp_path)
    _publish(tmp_path)
    p = tmp_path / "project.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    del rec["readings_publish"]
    p.write_text(json.dumps(rec), encoding="utf-8")
    _project.cache_clear()            # one process reads a manifest once
    assert R.text_refs(tmp_path) == []
    with pytest.raises(ValueError, match="no gt/ocr/"):
        build(REF, tmp_path)


def test_ground_truth_supersedes_the_reading_and_refuses_another(tmp_path):
    _rule(tmp_path)
    _page(tmp_path)
    _publish(tmp_path)
    save_decisions(REF, {i: {"text": t} for i, t in enumerate(TEXT)}, tmp_path)
    restore(REF, tmp_path, "mz/ocr", commit=True)
    assert R.text_source(REF, tmp_path)[1] == R.GT_RANK
    assert not (tmp_path / R.LLM_STORE / "chukchi-1-060.xml").exists()
    assert "<body>" in build(REF, tmp_path)[0]
    with pytest.raises(ValueError, match="gt/ocr/ holds this page"):
        _publish(tmp_path)


@pytest.mark.parametrize("have,want", [('<body resp="#llm">', "<body>"),
                                       ("<body>", '<body resp="#llm">')])
def test_validate_holds_the_mark_to_the_store_in_both_directions(tmp_path, have, want):
    _rule(tmp_path)
    _page(tmp_path)
    _publish(tmp_path)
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
    """The queue's save is partial: it rules the listed line and claims no other."""
    _rule(tmp_path)
    _page(tmp_path)
    items = R.queue([REF], tmp_path)
    listed = "\n".join(f"{i['ref']}:{i['index']}  {i['issue']}" for i in items)
    assert {i["index"] for i in parse_issues(listed)} >= {0, 2}
    patch_decisions([{"ref": REF, "index": 2, "prior": TEXT[2],
                      "text": "a settled line", "note": "read"}], tmp_path)
    assert 2 not in {i["index"] for i in R.queue([REF], tmp_path)}
    assert 2 not in _publish(tmp_path)["stood"]
    tei, _ = build(REF, tmp_path)
    assert "a settled line" in tei and '<body resp="#llm">' in tei
    with pytest.raises(ValueError, match="has not been reviewed whole"):
        restore(REF, tmp_path, "mz/ocr")


def test_triage_sorts_every_line_and_the_draw_does_not_move(tmp_path):
    _rule(tmp_path, sample=0.25)
    _page(tmp_path, texts=[f"plain line {i}" for i in range(400)], flag=7)
    got = R.triage(REF, tmp_path)
    assert got == R.triage(REF, tmp_path)
    assert got[7] == "flagged"
    n = sum(c == "sample" for c in got.values())
    assert 70 < n < 130
    _rule(tmp_path, sample=0.5)       # a larger sample keeps every line of a smaller
    more = R.triage(REF, tmp_path)
    assert all(more[i] == "sample" for i, c in got.items() if c == "sample")


def test_triage_puts_tier1_before_the_draw(tmp_path):
    _rule(tmp_path)
    _page(tmp_path)
    assert R.triage(REF, tmp_path)[0] == "tier1"


@pytest.mark.parametrize("wrong,ruled,state", [
    (0, 0, "undecided"), (0, 40, "undecided"), (0, 400, "pass"),
    (1, 40, "undecided"), (20, 200, "stop"),
])
def test_the_stop_needs_evidence_and_so_does_the_pass(tmp_path, wrong, ruled, state):
    _rule(tmp_path, sample=0.999999, max_error=0.01)
    _page(tmp_path, texts=[f"plain line {i}" for i in range(max(ruled, 1))], flag=None)
    if ruled:
        patch_decisions([{"ref": REF, "index": i, "prior": f"plain line {i}",
                          "text": "changed" if i < wrong else f"plain line {i}",
                          "note": "looked"} for i in range(ruled)], tmp_path)
    est = R.estimate(tmp_path)
    assert (est["state"], est["ruled"], est["wrong"]) == (state, ruled, wrong)


@pytest.mark.parametrize("bad", [
    "yes", {"ruling": "r"}, {"ruling": " ", "sample": .1, "max_error": .1},
    {"ruling": "r", "sample": 0, "max_error": .1},
    {"ruling": "r", "sample": .1, "max_error": True},
])
def test_a_ruling_missing_its_numbers_is_refused(tmp_path, bad):
    p = tmp_path / "project.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["readings_publish"] = bad
    p.write_text(json.dumps(rec), encoding="utf-8")
    with pytest.raises(ProjectError, match="readings_publish"):
        project(tmp_path)


def test_the_unattended_run_reports_a_bad_page_and_lays_the_rest(tmp_path):
    from harness.cli import main
    _rule(tmp_path)
    _page(tmp_path)
    _page(tmp_path, ref="1-061")
    p = tmp_path / "review/1-061/proposal.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    del doc["lines"]["1"]
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert main(["reading", "publish", "--all", "--commit", "--root", str(tmp_path)]) == 1
    assert R.text_refs(tmp_path) == [REF]
