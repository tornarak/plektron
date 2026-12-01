"""`proposal shift` moves a run of lines' entries one box, whole.

The text layer can set a block of rows a whole line off its print: one box of
the run lies on blank paper, and one printed line has no box until the editor
draws it in `ocr edit`, which appends it after the page's last index. Read by
witness index, every text of the run then sits beside its own box. `1-432` and
`1-342` were moved by hand, field by field through `proposal set`, which drops
`as_typed` on a new text (rightly: it is a new reading) and left five notes on
the lines their texts had left. This moves the entries themselves.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.proposal_check import shift_lines


def _write(p: Path, lines: dict, **extra) -> Path:
    p.write_text(json.dumps({**extra, "lines": lines}, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return p


def _lines(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))["lines"]


def _page(tmp_path: Path) -> Path:
    """Box 1 on blank paper, so every text sits one box above its print; the
    last printed line got box 5 when it was drawn."""
    return _write(tmp_path / "proposal.json", {
        "0": {"text": "head"},
        "1": {"text": "first", "class": "draft", "note": "on first"},
        "2": {"text": "second", "as_typed": "{sec'ond}", "native": "second"},
        "3": {"text": "third"},
        "4": {"text": "footnote"},
    }, contamination={"blind": True})


def test_a_run_set_a_line_high_moves_down_whole(tmp_path):
    p = _page(tmp_path)
    r = shift_lines(p, 1, 3, 5, 1)
    assert _lines(p) == {
        "0": {"text": "head"},
        "1": {"text": ""},
        "2": {"text": "first", "class": "draft", "note": "on first"},
        "3": {"text": "second", "as_typed": "{sec'ond}", "native": "second"},
        "4": {"text": "footnote"},
        "5": {"text": "third"},
    }
    assert r["vacated"] == "1" and r["moved"] == 3
    # The page's other keys are not the shift's.
    assert json.loads(p.read_text())["contamination"] == {"blind": True}


def test_a_run_set_a_line_low_moves_up_whole(tmp_path):
    """`1-423`: the first printed line unboxed, the run's last box on the rule."""
    p = _page(tmp_path)
    shift_lines(p, 1, 3, 5, -1)
    assert _lines(p) == {
        "0": {"text": "head"},
        "1": {"text": "second", "as_typed": "{sec'ond}", "native": "second"},
        "2": {"text": "third"},
        "3": {"text": ""},
        "4": {"text": "footnote"},
        "5": {"text": "first", "class": "draft", "note": "on first"},
    }


def test_the_decision_moves_with_its_text(tmp_path):
    """Left in place, an adjudication is restored onto the neighbouring line."""
    p = _page(tmp_path)
    d = _write(tmp_path / "decision.json",
               {"2": {"text": "second", "edited": False, "note": "fine"},
                "4": {"text": "footnote", "edited": False}}, ref="1-001")
    r = shift_lines(p, 1, 3, 5, 1, decision=d)
    assert _lines(d) == {"3": {"text": "second", "edited": False, "note": "fine"},
                         "4": {"text": "footnote", "edited": False}}
    assert r["decisions_moved"] == "2"
    assert json.loads(d.read_text())["ref"] == "1-001"


def test_it_is_journalled_and_reversible(tmp_path):
    p = _page(tmp_path)
    before = p.read_text()
    shift_lines(p, 1, 3, 5, 1)
    assert p.with_name("proposal.json.prev").read_text() == before
    act = json.loads(p.with_name("proposal.jsonl").read_text().splitlines()[-1])
    assert act["by"] == "proposal shift" and act["moves"]["3"] == "5"


@pytest.mark.parametrize("first,last,into,by,known,match", [
    (1, 3, 2, 1, None, "inside the run"),
    (3, 1, 5, 1, None, "first before last"),
    (1, 3, 5, 0, None, "--by is 1"),
    (1, 3, 6, 1, {"0", "1", "2", "3", "4", "5"}, "no line 6"),
])
def test_refusals_write_nothing(tmp_path, first, last, into, by, known, match):
    p = _page(tmp_path)
    before = p.read_text()
    with pytest.raises(ValueError, match=match):
        shift_lines(p, first, last, into, by, known)
    assert p.read_text() == before


def test_a_drawn_box_already_keyed_is_refused(tmp_path):
    p = _page(tmp_path)
    data = json.loads(p.read_text())
    data["lines"]["5"] = {"text": "already here"}
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="already holds text"):
        shift_lines(p, 1, 3, 5, 1)
