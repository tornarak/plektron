"""The lifecycle census: `harness corpus state`, and `page_state` in the context.

`stage` is the furthest rung a page reached; `skipped` names the rungs missing below.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness.pipeline import (
    EXEMPT_STAGE,
    STAGES,
    page_state,
    survey,
    tally,
)


def touch(root: Path, rel: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x", encoding="utf-8")
    return p


def scanned(root: Path, ref: str = "1-151") -> None:
    touch(root, f"scans/chukchi-{ref}.png")


# --------------------------------------------------------------- the ladder

def test_a_page_nothing_holds_is_absent_not_blank(tmp_path):
    row = page_state("1-151", tmp_path)
    assert row["stage"] == "absent"
    assert row["scan"] is False


def test_the_stage_is_the_furthest_rung_reached(tmp_path):
    scanned(tmp_path)
    assert page_state("1-151", tmp_path)["stage"] == "scanned"
    touch(tmp_path, "mz/zones/chukchi-1-151.xml")
    assert page_state("1-151", tmp_path)["stage"] == "zoned-mz"
    touch(tmp_path, "gt/zones/chukchi-1-151.xml")
    assert page_state("1-151", tmp_path)["stage"] == "zoned-gt"
    touch(tmp_path, "mz/ocr/chukchi-1-151.xml")
    assert page_state("1-151", tmp_path)["stage"] == "ocr-mz"
    touch(tmp_path, "review/1-151/proposal.json")
    assert page_state("1-151", tmp_path)["stage"] == "proposed"
    touch(tmp_path, "review/1-151/decision.json")
    assert page_state("1-151", tmp_path)["stage"] == "decided"
    touch(tmp_path, "gt/ocr/chukchi-1-151.xml")
    assert page_state("1-151", tmp_path)["stage"] == "ocr-gt"
    touch(tmp_path, "tei/chukchi-1-151.xml")
    assert page_state("1-151", tmp_path)["stage"] == "generated"


def test_a_full_run_skips_nothing(tmp_path):
    scanned(tmp_path)
    for rel in ("mz/zones/chukchi-1-151.xml", "gt/zones/chukchi-1-151.xml",
                "mz/ocr/chukchi-1-151.xml", "review/1-151/proposal.json",
                "review/1-151/decision.json", "gt/ocr/chukchi-1-151.xml",
                "tei/chukchi-1-151.xml"):
        touch(tmp_path, rel)
    assert page_state("1-151", tmp_path)["skipped"] == ""



# ------------------------------------------------- the rungs that were missed

def test_a_page_that_took_a_retired_route_says_so(tmp_path):
    """`2-030` was keyed in eScriptorium, with no prediction and no proposal."""
    scanned(tmp_path, "2-030")
    touch(tmp_path, "gt/zones/chukchi-2-030.xml")
    touch(tmp_path, "gt/ocr/chukchi-2-030.xml")
    row = page_state("2-030", tmp_path)
    assert row["stage"] == "ocr-gt"
    assert row["skipped"] == "zoned-mz,ocr-mz,proposed,decided"


def test_only_rungs_below_the_one_reached_count_as_skipped(tmp_path):
    scanned(tmp_path)
    touch(tmp_path, "mz/zones/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert row["stage"] == "zoned-mz"
    assert row["skipped"] == ""


# ----------------------------------------------------------- exempt, and zones

def test_a_ruled_leaf_has_been_through_the_zoning(tmp_path):
    """A leaf kind is a human ruling, and the column names the kind."""
    scanned(tmp_path, "1-001")
    (tmp_path / "gt" / "zones").mkdir(parents=True)
    (tmp_path / "gt" / "zones" / "_cover.lst").write_text(
        "chukchi-1-001.png\n", encoding="utf-8")
    row = page_state("1-001", tmp_path)
    assert row["zones"] == "cover"
    # Not `zoned-gt`: the leaf is finished, not waiting for OCR.
    assert row["stage"] == EXEMPT_STAGE
    # Nor did it skip `zoned-mz`: `zones predict` is not how a plate gets ruled one.
    assert row["skipped"] == ""


def test_a_ruled_leaf_skips_nothing_though_seven_rungs_are_unreached(tmp_path):
    """They do not apply to it."""
    scanned(tmp_path, "1-001")
    (tmp_path / "gt" / "zones").mkdir(parents=True)
    (tmp_path / "gt" / "zones" / "_plate.lst").write_text(
        "chukchi-1-001.png\n", encoding="utf-8")
    row = page_state("1-001", tmp_path)
    assert row["stage"] == EXEMPT_STAGE and row["skipped"] == ""


def test_the_terminus_is_not_a_rung_on_the_ladder(tmp_path):
    """In `STAGES` it would read as skipped on every text page."""
    assert EXEMPT_STAGE not in STAGES
    scanned(tmp_path, "1-151")
    touch(tmp_path, "gt/zones/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    # Human zoning with no prediction behind it, as on `1-359`, is a real skip.
    assert row["skipped"] == "zoned-mz"
    assert EXEMPT_STAGE not in row["skipped"]


def test_the_ocr_column_reports_gt_over_mz(tmp_path):
    """Both rungs still count."""
    scanned(tmp_path)
    touch(tmp_path, "mz/ocr/chukchi-1-151.xml")
    touch(tmp_path, "gt/ocr/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert row["ocr"] == "gt"
    assert "ocr-mz" not in row["skipped"]


# ----------------------------------------------------------------- the tally

def test_every_rung_is_listed_even_at_zero(tmp_path):
    scanned(tmp_path)
    rows = tally(survey(["1-151"], tmp_path))
    assert [r["stage"] for r in rows] == \
        ["absent", *STAGES, EXEMPT_STAGE, "(any skipped rung)", "next: leaf queue"]
    assert {r["stage"]: r["pages"] for r in rows}["scanned"] == 1


def test_the_survey_reads_the_split_lists_once(tmp_path, monkeypatch):
    from harness import zones
    scanned(tmp_path, "1-001")
    scanned(tmp_path, "1-002")
    reads, real = [], zones.load_splits
    monkeypatch.setattr(zones, "load_splits", lambda *a: reads.append(1) or real(*a))
    assert [r["ref"] for r in survey(["1-002", "1-001"], tmp_path)] == \
        ["1-002", "1-001"]
    assert len(reads) == 1


# ----------------------------------------------------- the context of a page

def test_the_context_refuses_a_page_with_no_ground_truth(tmp_path):
    """A machine's reading does not stand in for it."""
    from harness.context import build_context

    scanned(tmp_path)
    alto = ('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
            '<Page><PrintSpace><TextBlock ID="b1"><TextLine ID="l1">'
            '<String CONTENT="ordinary prose"/></TextLine></TextBlock>'
            "</PrintSpace></Page></Layout></alto>")
    for rel in ("gt/ocr/chukchi-1-151.xml", "mz/ocr/chukchi-1-151.xml"):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(alto, encoding="utf-8")

    ctx = build_context("1-151", tmp_path)
    assert ctx["generated"].endswith("tei/chukchi-1-151.xml")
    (tmp_path / "gt" / "ocr" / "chukchi-1-151.xml").unlink()
    with pytest.raises(FileNotFoundError, match="no ground truth yet"):
        build_context("1-151", tmp_path)


# --------------------------------------------------------------- the English

@pytest.mark.parametrize("counts, state", [
    ({"units": 3, "translated": 3, "missing": 0, "stale": 0}, "done"),
    ({"units": 3, "translated": 1, "missing": 2, "stale": 0}, "partial"),
    ({"units": 3, "translated": 0, "missing": 3, "stale": 0}, "none"),
    ({"units": 3, "translated": 2, "missing": 1, "stale": 1}, "stale"),
    ({"units": 0, "translated": 0, "missing": 0, "stale": 0}, ""),
])
def test_a_generated_pages_english_is_a_word_off_the_ladder(tmp_path, monkeypatch,
                                                           counts, state):
    """The page's units against its English. Stale outranks the rest."""
    from harness import translation
    monkeypatch.setattr(translation, "progress", lambda root, ref: counts)
    (tmp_path / translation.DIR).mkdir(parents=True)
    scanned(tmp_path)
    touch(tmp_path, "tei/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert (row["english"], row["en_missing"], row["en_stale"]) == (
        state, counts["missing"], counts["stale"])
    rows = tally([row])
    assert any(r["stage"] == "english done" for r in rows) == bool(state)


def test_a_text_that_keeps_no_english_has_no_column_to_fill(tmp_path):
    scanned(tmp_path)
    touch(tmp_path, "tei/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert (row["english"], row["en_missing"], row["en_stale"]) == ("", 0, 0)
    assert not any(r["stage"].startswith("english") for r in tally([row]))


# --------------------------------------------------- what the page waits on

def _rule(root: Path, *names: str) -> None:
    import json

    from harness.layout import _project
    (root / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "parts": [{"n": 1, "pdf": "a"}]}
        | {n: {"ruling": "in words", "sample": 0.1, "max_error": 0.1} for n in names}),
        encoding="utf-8")
    _project.cache_clear()


def _leaf(root: Path, kind: str = "text", pictures=()) -> None:
    import json
    touch(root, "review/1-151/leaf.json").write_text(
        json.dumps({"kind": kind, "pictures": list(pictures)}), encoding="utf-8")


def _walk(root: Path, *made: str) -> list[str]:
    said = [page_state("1-151", root)["next"]]
    for rel in made:
        touch(root, rel)
        said.append(page_state("1-151", root)["next"])
    return said


def test_next_walks_a_text_a_human_checks(tmp_path):
    _rule(tmp_path)
    scanned(tmp_path)
    assert page_state("1-151", tmp_path)["next"] == "leaf queue"
    _leaf(tmp_path, pictures=[{"keep": "P1"}])
    both = _walk(tmp_path, "mz/ocr/chukchi-1-151.xml", "mz/zones/chukchi-1-151.xml")
    assert both == ["ocr predict", "zones predict", "zones queue"]
    assert page_state("1-151", tmp_path)["skipped"] == ""     # nobody has reviewed it yet
    assert _walk(tmp_path, "review/1-151/zones.json", "gt/zones/chukchi-1-151.xml",
                 "review/1-151/proposal.json", "review/1-151/decision.json",
                 "gt/ocr/chukchi-1-151.xml", "tei/chukchi-1-151.xml") == [
        "zones queue", "zones edit (editor)",
        "reading queue", "reading review (editor)", "reading restore", "tei generate", ""]


def test_next_walks_a_text_that_publishes_and_nothing_reads_as_skipped(tmp_path):
    _rule(tmp_path, "figures_publish", "zones_publish", "readings_publish")
    scanned(tmp_path)
    _leaf(tmp_path, pictures=[{"keep": "P1"}])
    assert _walk(tmp_path, "llm/fig/chukchi-1-151.xml", "mz/ocr/chukchi-1-151.xml",
                 "mz/zones/chukchi-1-151.xml", "review/1-151/zones.json",
                 "llm/zones/chukchi-1-151.xml", "review/1-151/proposal.json",
                 "llm/ocr/chukchi-1-151.xml", "tei/chukchi-1-151.xml") == [
        "leaf publish", "ocr predict", "zones predict", "zones queue", "zones publish",
        "reading queue", "reading publish", "tei generate", ""]
    row = page_state("1-151", tmp_path)
    assert (row["fig"], row["zones"], row["ocr"]) == ("llm", "llm", "llm")
    assert (row["stage"], row["skipped"]) == ("generated", "")


def test_a_models_kind_waits_on_the_editor(tmp_path):
    _rule(tmp_path, "figures_publish")
    scanned(tmp_path)
    _leaf(tmp_path, kind="blank")
    row = page_state("1-151", tmp_path)
    assert row["next"] == "leaf mark (editor)"
    assert {"stage": "next: leaf mark (editor)", "pages": 1} in tally([row])


def test_unreviewed_work_without_its_ruling_is_not_reported_as_standing(tmp_path):
    _rule(tmp_path)
    scanned(tmp_path)
    touch(tmp_path, "llm/ocr/chukchi-1-151.xml")
    touch(tmp_path, "llm/zones/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert (row["zones"], row["ocr"]) == ("", "")
