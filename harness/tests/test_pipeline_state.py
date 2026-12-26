"""The lifecycle census — `harness corpus state`, and `page_state` in the context.

Each store's own verb reported its own presence honestly and was blind to the
rest, so "which pages are ready to collate" and "which are half-way through the
reading loop" had no command behind them. This joins them on one ladder.

The tests that matter here are about `skipped`, not about `stage`. `stage` is a
summary and a summary that can hide the anomaly it summarises is this project's
standing failure shape — `2-030` reached `gt/ocr/` by a route the pipeline no
longer offers, and for a long time nothing could see that.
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
    """`absent` is a stage rather than an omission, which is why `--all`
    enumerates `scans/` and not any store: a page no store holds is the most
    interesting row this verb has."""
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
    """`2-030`, reduced: ground truth reached through eScriptorium before the
    review loop existed, so it holds `gt/ocr/` with no prediction and no
    proposal behind it. The summary alone would read `ocr-gt` and say nothing."""
    scanned(tmp_path, "2-030")
    touch(tmp_path, "gt/zones/chukchi-2-030.xml")
    touch(tmp_path, "gt/ocr/chukchi-2-030.xml")
    row = page_state("2-030", tmp_path)
    assert row["stage"] == "ocr-gt"
    assert row["skipped"] == "zoned-mz,ocr-mz,proposed,decided"


def test_only_rungs_below_the_one_reached_count_as_skipped(tmp_path):
    """Everything above the furthest rung is *not yet done*, which is the
    ordinary state of every page in the corpus and not a finding."""
    scanned(tmp_path)
    touch(tmp_path, "mz/zones/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert row["stage"] == "zoned-mz"
    assert row["skipped"] == ""


# ----------------------------------------------------------- exempt, and zones

def test_a_ruled_leaf_has_been_through_the_zoning(tmp_path):
    """A leaf kind is a human ruling that this is not a text page, which satisfies
    the rung — the rung asks whether a human has been through it, and "this is a
    plate" is a judgement rather than the absence of one. It is also why the
    column carries **the kind** rather than falling back to `mz` or to blank: a
    worklist that said `exempt` 115 times could only be crossed off by opening
    every page."""
    scanned(tmp_path, "1-001")
    (tmp_path / "gt" / "zones").mkdir(parents=True)
    (tmp_path / "gt" / "zones" / "_cover.lst").write_text(
        "chukchi-1-001.png\n", encoding="utf-8")
    row = page_state("1-001", tmp_path)
    assert row["zones"] == "cover"
    # **`zoned-exempt`, not `zoned-gt`.** The leaf is finished, not waiting for
    # OCR, and reporting it on the ladder put 115 of them in the column a reader
    # scans for work still pending.
    assert row["stage"] == EXEMPT_STAGE
    # And `zoned-mz` is not a rung it skipped: `zones predict` is not how a plate
    # gets ruled a plate. Counting it put 83 plates in the report and hid the one
    # page (`1-359`) that really did reach human zoning with no prediction.
    assert row["skipped"] == ""


def test_a_ruled_leaf_skips_nothing_though_seven_rungs_are_unreached(tmp_path):
    """The rungs above a terminus are steps that **do not apply**, not steps the
    page failed to take. Reported as skips, a finished plate would read as damaged
    — and `skipped` is the column this census exists to make trustworthy."""
    scanned(tmp_path, "1-001")
    (tmp_path / "gt" / "zones").mkdir(parents=True)
    (tmp_path / "gt" / "zones" / "_plate.lst").write_text(
        "chukchi-1-001.png\n", encoding="utf-8")
    row = page_state("1-001", tmp_path)
    assert row["stage"] == EXEMPT_STAGE and row["skipped"] == ""


def test_the_terminus_is_not_a_rung_on_the_ladder(tmp_path):
    """It is kept out of `STAGES` deliberately. `skipped` is "every rung below the
    furthest reached that is absent", so a rung no *text* page can satisfy would
    read as a skip on all 717 of them — the same defect one column over."""
    assert EXEMPT_STAGE not in STAGES
    scanned(tmp_path, "1-151")
    touch(tmp_path, "gt/zones/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    # This page *does* skip `zoned-mz` — human zoning with no prediction behind
    # it, the `1-359` case the column exists to surface. What it must never skip
    # is the terminus, which is not a step a text page was ever going to take.
    assert row["skipped"] == "zoned-mz"
    assert EXEMPT_STAGE not in row["skipped"]


def test_the_ocr_column_reports_gt_over_mz(tmp_path):
    """Same precedence the `ocr/` view resolves by — but both rungs still count,
    since the ladder is about what has happened and not about what is read."""
    scanned(tmp_path)
    touch(tmp_path, "mz/ocr/chukchi-1-151.xml")
    touch(tmp_path, "gt/ocr/chukchi-1-151.xml")
    row = page_state("1-151", tmp_path)
    assert row["ocr"] == "gt"
    assert "ocr-mz" not in row["skipped"]


# ----------------------------------------------------------------- the tally

def test_every_rung_is_listed_even_at_zero(tmp_path):
    """A rung nothing has reached and one everything has passed are different
    facts, and omitting the row makes them look the same."""
    scanned(tmp_path)
    rows = tally(survey(["1-151"], tmp_path))
    assert [r["stage"] for r in rows] == \
        ["absent", *STAGES, EXEMPT_STAGE, "(any skipped rung)", "next: leaf queue"]
    assert {r["stage"]: r["pages"] for r in rows}["scanned"] == 1


def test_the_survey_reads_the_split_lists_once(tmp_path):
    """`survey` exists for this: `page_state` alone would reload the three lists
    per page, and the census walks 832 of them."""
    scanned(tmp_path, "1-001")
    scanned(tmp_path, "1-002")
    assert [r["ref"] for r in survey(["1-002", "1-001"], tmp_path)] == \
        ["1-002", "1-001"]


# ------------------------------------------------- the same row in the payload

def test_the_context_no_longer_carries_the_page_state(tmp_path):
    """It existed so a collation pass was never left inferring the rank of its own
    input — the draft looked the same whether a human had adjudicated every line or
    CATMuS had read it once, and `ocr: "gt"` versus `"mz"` was the whole difference
    between naming a handle and keying a form.

    `tei queue` now refuses a page without `gt/ocr/`, so the field could only ever
    report one value. A constant in a prompt is worse than nothing: every sibling
    pays for it on every page to be told what the gate already guarantees, and a
    reader who finds it there reasonably assumes it could have said something else.
    What replaced it is `generated` — the path of the page under review."""
    from harness.context import build_context

    scanned(tmp_path)
    alto = ('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
            '<Page><PrintSpace><TextBlock ID="b1"><TextLine ID="l1">'
            '<String CONTENT="ordinary prose"/></TextLine></TextBlock>'
            "</PrintSpace></Page></Layout></alto>")
    # `gt/ocr/` by name: `build_context` refuses a page with none, since collation
    # runs after the reading loop, and it used to read the `ocr/` view instead.
    for rel in ("gt/ocr/chukchi-1-151.xml", "mz/ocr/chukchi-1-151.xml"):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(alto, encoding="utf-8")

    ctx = build_context("1-151", tmp_path)
    assert "page_state" not in ctx and "catmus_draft" not in ctx
    assert ctx["generated"].endswith("tei/chukchi-1-151.xml")
    # `page_state` itself is untouched and still answers for `corpus state`; what
    # changed is only that the collation payload stops carrying a copy of it.
    assert page_state("1-151", tmp_path)["ocr"] == "gt"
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
    """A text that keeps translations has a second track after `generated`: the
    page's units against its English. Stale outranks the rest, since a changed
    source is work on a page that looked finished."""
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
        "ocr queue", "ocr review (editor)", "ocr restore", "tei generate", ""]


def test_next_walks_a_text_that_publishes_and_nothing_reads_as_skipped(tmp_path):
    _rule(tmp_path, "figures_publish", "zones_publish", "readings_publish")
    scanned(tmp_path)
    _leaf(tmp_path, pictures=[{"keep": "P1"}])
    assert _walk(tmp_path, "llm/fig/chukchi-1-151.xml", "mz/ocr/chukchi-1-151.xml",
                 "mz/zones/chukchi-1-151.xml", "review/1-151/zones.json",
                 "llm/zones/chukchi-1-151.xml", "review/1-151/proposal.json",
                 "llm/ocr/chukchi-1-151.xml", "tei/chukchi-1-151.xml") == [
        "leaf publish", "ocr predict", "zones predict", "zones queue", "zones publish",
        "ocr queue", "ocr publish", "tei generate", ""]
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
