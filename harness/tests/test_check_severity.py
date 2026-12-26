"""`proposal check` gates on defects; advisories report without gating.

A gate must be satisfiable by the actor it gates. A defect the reader can put right;
an advisory is a measurement ("this shape is rare, go look"), and a rare but correct
form cannot be made common. `--strict` gates on both.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.proposal_check import ADVISORY, DEFECT, ISSUE_FIELDS, check, fix, issue

# A line whose only finding is the bare dot-prone suffix `-gɪn`; `resolved` names both
# notation codepoints, so its two arms stay silent. The suffix table keys on ɪ U+026A:
# with an ASCII i this fixture produces nothing.
ADVISORY_ONLY = {"1": {"text": "Yeˊrgɪn", "resolved": "U+02CA U+026A"}}


def _proposal(tmp_path: Path, ref: str, lines: dict) -> Path:
    d = tmp_path / "review" / ref
    d.mkdir(parents=True)
    p = d / "proposal.json"
    p.write_text(json.dumps({"lines": lines}), encoding="utf-8")
    return p


def test_severity_is_a_field_on_every_record():
    """One record shape, or TOON prints the nested form and not a table."""
    assert "severity" in ISSUE_FIELDS
    assert set(issue(1, "x")) == set(ISSUE_FIELDS)


def test_the_default_severity_gates():
    """So a new detector that names no severity fails loudly."""
    assert issue(1, "x")["severity"] == DEFECT


def test_a_mistyped_mark_is_a_defect(tmp_path):
    """`resolved` names a codepoint the text does not contain."""
    p = _proposal(tmp_path, "1-048",
                  {"1": {"text": "qoraˊɣ", "resolved": "U+0323"}})
    found = check(p)
    assert found, "the fixture stopped producing a mismatch"
    assert all(f["severity"] == DEFECT for f in found), found


def test_a_bare_dot_prone_suffix_is_an_advisory(tmp_path):
    """The shape is legitimately bare on some pages (keying spec §5.1)."""
    p = _proposal(tmp_path, "1-048", ADVISORY_ONLY)
    sev = {f["severity"] for f in check(p) if "bare suffix" in f["issue"]}
    assert sev == {ADVISORY}, check(p)


@pytest.mark.parametrize("strict,expected", [(False, 0), (True, 1)])
def test_advisories_alone_do_not_gate_unless_strict(tmp_path, capsys, strict,
                                                    expected):
    from harness.tests.test_multi_ref import _run  # the shared CLI harness

    _proposal(tmp_path, "1-048", ADVISORY_ONLY)
    args = ["proposal", "check", "1-048", "--root", str(tmp_path)]
    if strict:
        args.append("--strict")
    code, out, _err = _run(capsys, *args)
    assert code == expected, out
    # Not gating must never mean not reporting.
    assert "bare suffix" in out
    assert "advisory" in out


# --- a line the store does not have ---------------------------------------

def _alto(tmp_path, ref="1-048", indices=(0, 1)):
    """An `ocr/` directory holding exactly the named line indices."""
    d = tmp_path / "ocr"
    d.mkdir(parents=True, exist_ok=True)
    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="50" VPOS="{100 + i * 60}" WIDTH="500" '
        f'HEIGHT="40"><String CONTENT="x{i}" HPOS="50" VPOS="{100 + i * 60}" '
        f'WIDTH="500" HEIGHT="40"/></TextLine>' for i in indices)
    (d / f"chukchi-{ref}.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
        '<Page ID="p1" WIDTH="1200" HEIGHT="800"><PrintSpace HPOS="0" VPOS="0" '
        f'WIDTH="1200" HEIGHT="800"><TextBlock ID="b1">{lines}'
        "</TextBlock></PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return tmp_path


def _keyed(tmp_path, keys, ref="1-048"):
    """A proposal that keys exactly `keys`, whatever the store holds."""
    p = tmp_path / "review" / ref / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(
        {"lines": {k: {"text": f"line {k}"} for k in keys}}), encoding="utf-8")
    return p


def test_a_line_index_the_store_lacks_is_not_this_checks_finding(tmp_path):
    """The remedy is a box drawn in `ocr edit`, which is not the reader's to do.
    `restore` refuses the orphan key (`test_mz_to_gt.py`)."""
    root = _alto(tmp_path, indices=(0, 1))
    path = _keyed(tmp_path, ["0", "1", "7"])
    assert [r for r in check(path, "1-048", root) if "not in the store" in r["issue"]] == []


def test_a_non_empty_segmenter_missed_block_is_a_defect(tmp_path):
    """A proposal may not propose a line into existence, and nothing restores this
    field, so a reading recorded in it would be lost."""
    p = tmp_path / "review" / "1-048" / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "lines": {"0": {"text": "line 0"}},
        "segmenter_missed": {"0": {"note": "folio at hpos 2157, no box"}},
    }), encoding="utf-8")
    rows = [r for r in check(p) if "illegal" in r["issue"]]
    assert len(rows) == 1
    assert rows[0]["severity"] == DEFECT


def test_an_empty_segmenter_missed_block_is_inert_and_fix_strips_it(tmp_path):
    """Some proposals in `review/` hold the key empty."""
    p = tmp_path / "review" / "1-048" / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "lines": {"0": {"text": "line 0"}}, "segmenter_missed": {},
    }), encoding="utf-8")
    assert [r for r in check(p) if "illegal" in r["issue"]] == []
    fix(p)
    assert "segmenter_missed" not in json.loads(p.read_text(encoding="utf-8"))


def test_every_index_present_reports_nothing(tmp_path):
    root = _alto(tmp_path, indices=(0, 1))
    path = _keyed(tmp_path, ["0", "1"])
    assert not [r for r in check(path, "1-048", root)
                if "not in the store" in r["issue"]]


def test_a_page_with_no_alto_is_skipped_not_condemned(tmp_path):
    path = _keyed(tmp_path, ["0", "1"])
    (tmp_path / "ocr").mkdir(parents=True, exist_ok=True)
    assert not [r for r in check(path, "1-048", tmp_path)
                if "not in the store" in r["issue"]]


def test_without_a_ref_the_check_is_not_attempted(tmp_path):
    root = _alto(tmp_path, indices=(0,))
    path = _keyed(tmp_path, ["0", "9"])
    assert not [r for r in check(path, None, root)
                if "not in the store" in r["issue"]]
