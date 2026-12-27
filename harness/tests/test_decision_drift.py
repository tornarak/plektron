"""A decision says what its `gt/ocr/` line says — as a gate over the tree, not a verb.

`restore` writes `gt/ocr/` from `decision.json`, and a revision restore writes it
again from the same file, so the two are one reading in two files. In November two
commits corrected 23 lines in `gt/ocr/` and none in their decisions (`cdc3af7b`,
`d7aa647a`). Every one would have been undone by the next restore of its page, and
nothing said so for seven weeks: the drift has no symptom until the restore that
reverts it, and that restore reports success. A fault with no symptom needs
something that looks, which is why this runs over the tree on every suite and
`reading check --text` is only how to see it and fix it.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.paths import page_refs_under
from harness.review import decision_drift, sync_decisions

REPO = Path(__file__).resolve().parent.parent.parent
TEXTS = [REPO / "jesup" / t for t in ("bogoras-chukchi", "bogoras-materials")]
NS = "http://www.loc.gov/standards/alto/ns-v4#"
REF = "1-048"


def _page(root: Path, gt: list[str], dec: dict[int, str]) -> None:
    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="100" VPOS="{1000 + i * 100}" WIDTH="800" '
        f'HEIGHT="60"><String CONTENT="{t}"/></TextLine>' for i, t in enumerate(gt))
    p = root / "gt" / "ocr" / f"chukchi-{REF}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'<alto xmlns="{NS}"><Layout><Page WIDTH="1200" HEIGHT="1600">'
                 f'<PrintSpace><TextBlock ID="b">{lines}</TextBlock></PrintSpace>'
                 "</Page></Layout></alto>", encoding="utf-8")
    rev = root / "review" / REF
    rev.mkdir(parents=True, exist_ok=True)
    body = {"lines": {str(k): {"text": v} for k, v in dec.items()}}
    (rev / "decision.json").write_text(json.dumps(dict(body, ref=REF)), encoding="utf-8")
    (rev / "proposal.json").write_text(json.dumps(body), encoding="utf-8")


def test_agreement_is_no_drift(tmp_path):
    _page(tmp_path, ["one", "two"], {0: "one", 1: "two"})
    assert decision_drift(REF, tmp_path) == []


def test_a_line_corrected_in_gt_alone_is_drift(tmp_path):
    _page(tmp_path, ["one", "two sets"], {0: "one", 1: "two-sets"})
    assert decision_drift(REF, tmp_path) == [{
        "ref": REF, "line": 1, "why": "text", "decision": "two-sets", "gt": "two sets"}]


def test_a_key_naming_no_line_is_drift(tmp_path):
    _page(tmp_path, ["one"], {0: "one", 1: "Fig. 240."})
    assert [r["why"] for r in decision_drift(REF, tmp_path)] == ["no line"]


def test_a_line_the_decision_does_not_name_is_no_drift(tmp_path):
    """Under `prose_stands` a decision holds only what a human ruled on."""
    _page(tmp_path, ["one", "two"], {1: "two"})
    assert decision_drift(REF, tmp_path) == []


def test_sync_takes_gts_text_and_keeps_the_old_reading_in_the_note(tmp_path):
    _page(tmp_path, ["one", "two sets"], {0: "one", 1: "two-sets"})
    assert sync_decisions(REF, tmp_path)[0]["synced"] is False      # report only
    rows = sync_decisions(REF, tmp_path, commit=True, stamp="t")
    assert rows[0]["synced"] is True and decision_drift(REF, tmp_path) == []
    line = json.loads((tmp_path / "review" / REF / "decision.json").read_text())["lines"]["1"]
    assert line["text"] == "two sets" and "'two-sets'" in line["note"]


def test_sync_leaves_a_key_naming_no_line(tmp_path):
    _page(tmp_path, ["one"], {0: "one", 1: "Fig. 240."})
    rows = sync_decisions(REF, tmp_path, commit=True, stamp="t")
    assert rows[0]["synced"] is False and len(decision_drift(REF, tmp_path)) == 1


@pytest.mark.parametrize("root", TEXTS, ids=lambda p: p.name)
def test_every_decision_in_the_tree_says_what_gt_says(root):
    refs = [r for r in page_refs_under(root)
            if (root / "review" / r / "decision.json").exists()]
    assert refs, f"{root.name}: no decisions found — the walk reached nothing"
    rows = [row for r in refs for row in decision_drift(r, root)]
    assert not rows, (
        f"{len(rows)} decision(s) differ from gt/ocr/, and the next revision "
        "restore of their page writes the decision back: "
        + "; ".join(f"{r['ref']}:{r['line']} {r['decision']!r} ≠ {r['gt']!r}"
                    for r in rows[:6])
        + ". `harness reading check --text --all` lists them. Restore the page if the "
        "decision is the later act; `--commit` if gt/ocr/ is."
    )
