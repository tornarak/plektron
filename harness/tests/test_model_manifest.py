"""What `.claude/skills/train-zones/SKILL.md` says of the installed model, against the
manifest `train install zones --commit` writes from the run itself.

A retrain judged against stale figures could look like an improvement and be worse
than the installed weights.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
WORKSPACE = PROJECT.parent
SKILL = REPO / ".claude" / "skills" / "train-zones" / "SKILL.md"
MANIFEST = WORKSPACE / "models" / "zones-seg" / "zones-seg.json"

#: The block of the skill about the installed model; the rest of the file quotes
#: figures of hypothetical runs and worked examples.
SECTION = re.compile(r"The installed model trained on(.+?)\n\n\*\*", re.S)


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _claimed() -> str:
    m = SECTION.search(SKILL.read_text(encoding="utf-8"))
    assert m, ("the installed-model paragraph in SKILL.md no longer starts "
               "'The installed model trained on' — this gate is stale, which is "
               "the failure it exists to prevent")
    return m.group(1)


@pytest.mark.skipif(not MANIFEST.exists(),
                    reason="no installed model in this tree")
def test_the_page_counts_match_the_manifest():
    """`trained on N` / `held out M` against `score.*.pages`."""
    scores = _manifest()["score"]
    trained = {v["pages"] for k, v in scores.items() if k.startswith("trained-on")}
    held = {v["pages"] for k, v in scores.items() if k.startswith("eval")}
    claimed = {int(n) for n in re.findall(r"\*\*(\d+)\*\*", _claimed())}
    assert trained <= claimed, f"SKILL.md does not state trained-on {trained}"
    assert held <= claimed, f"SKILL.md does not state held-out {held}"


@pytest.mark.skipif(not MANIFEST.exists(),
                    reason="no installed model in this tree")
def test_every_percentage_stated_is_one_the_manifest_records():
    """Not the reverse: the manifest may hold figures the prose does not quote."""
    real = {v[k] for v in _manifest()["score"].values()
            for k in ("recall", "precision")}
    stated = {float(x) for x in re.findall(r"(\d+\.\d+)%?", _claimed())}
    stray = stated - real
    assert not stray, (
        f"SKILL.md states {sorted(stray)}, which the manifest does not record. "
        f"It has {sorted(real)}. A retrain judged against a figure no run "
        f"produced can look like an improvement while being worse.")


@pytest.mark.skipif(not MANIFEST.exists(),
                    reason="no installed model in this tree")
def test_the_scrape_actually_found_numbers():
    """A reworded paragraph could leave the percentage test an empty set to pass."""
    claimed = _claimed()
    assert re.findall(r"\d+\.\d+", claimed), "no percentages found in the section"
    assert re.findall(r"\*\*\d+\*\*", claimed), "no page counts found in the section"


def test_the_manifest_is_shaped_the_way_this_gate_reads_it():
    """`train install zones --commit` writes this; if its shape moves, so must this."""
    if not MANIFEST.exists():
        pytest.skip("no installed model in this tree")
    scores = _manifest()["score"]
    assert scores, "manifest carries no score block"
    for key, v in scores.items():
        assert {"pages", "recall", "precision"} <= set(v), key
