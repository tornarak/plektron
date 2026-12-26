"""`proposal set` without a LINE writes many lines in one call.

A reader has a cap on turns, and a vocabulary page can want forty corrections. It
passes `--values` because its guard refuses `<` and `|`; stdin is for a human.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest

from harness.proposal_check import set_fields


def _proposal(tmp_path: Path, lines: dict) -> Path:
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps({"lines": lines}, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return p


def _lines(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))["lines"]


def test_many_lines_land_in_one_write(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}, "2": {"text": "b"},
                             "3": {"text": "c"}})
    r = set_fields(p, {"1": "one", "3": "three"}, "text")
    assert r["set"] == 2
    assert _lines(p) == {"1": {"text": "one"}, "2": {"text": "b"},
                         "3": {"text": "three"}}


def test_it_says_which_lines_actually_changed(tmp_path):
    """A reader usually re-sends the whole page, most of it already right."""
    p = _proposal(tmp_path, {"1": {"text": "one"}, "2": {"text": "b"}})
    r = set_fields(p, {"1": "one", "2": "two"}, "text")
    assert r["changed"] == "2"
    assert r["unchanged"] == "1"


def test_a_new_line_index_is_created_like_the_single_form(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}})
    set_fields(p, {"7": "seven"}, "text")
    assert _lines(p)["7"] == {"text": "seven"}


def test_every_value_is_normalized_on_the_way_in(tmp_path):
    """To NFD, as the file's own text is."""
    p = _proposal(tmp_path, {"1": {"text": ""}, "2": {"text": ""}})
    set_fields(p, {"1": unicodedata.normalize("NFC", "ê"),
                   "2": unicodedata.normalize("NFC", "ñ")}, "text")
    got = _lines(p)
    assert got["1"]["text"] == "ê"
    assert got["2"]["text"] == "ñ"


def test_other_fields_on_a_touched_line_survive(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a", "note": "speck", "class": "artifact"}})
    set_fields(p, {"1": "b"}, "text")
    assert _lines(p)["1"] == {"text": "b", "note": "speck", "class": "artifact"}


def test_the_file_keeps_its_own_indentation(tmp_path):
    """`--path` reaches `decision.json` too, which review writes at indent 1."""
    p = tmp_path / "decision.json"
    p.write_text(json.dumps({"lines": {"1": {"text": "a"}}}, indent=1) + "\n",
                 encoding="utf-8")
    set_fields(p, {"1": "b"}, "text")
    body = p.read_text(encoding="utf-8")
    assert body.splitlines()[1].startswith(' "')
    assert body.endswith("\n")


# --- the CLI's own refusals ------------------------------------------------

def _run(tmp_path, argv: list[str], stdin: str = ""):
    import io
    import sys

    from harness.cli import build_parser

    p = _proposal(tmp_path, {"1": {"text": "a"}})
    old = sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        return build_parser().main(
            ["proposal", "set", "1-048", "--path", str(p), *argv],
            standalone_mode=False)
    finally:
        sys.stdin = old


def test_value_without_a_line_is_refused(tmp_path):
    with pytest.raises(ValueError, match="needs a LINE"):
        _run(tmp_path, ["--value", "x"])


@pytest.mark.parametrize("payload,match", [
    ("not json", "not JSON"),
    ('["a"]', "non-empty"),
    ("{}", "non-empty"),
    ('{"x": "a"}', "every key is a line index"),
    ('{"1": 2}', "every key is a line index"),
])
def test_a_malformed_payload_is_refused_rather_than_guessed(tmp_path, payload, match):
    with pytest.raises(ValueError, match=match):
        _run(tmp_path, ["--values", payload])


def test_neither_a_line_nor_values_nor_stdin_is_a_usage_error(tmp_path):
    with pytest.raises(ValueError, match="no LINE and no values"):
        _run(tmp_path, [])


# --- durability -------------------------------------------------------------
#
# `VERBS.md`'s Conventions let these editors write without `--commit` because a
# proposal is "kept with a `.prev` and a journal".


def test_a_save_keeps_one_prev_and_a_second_destroys_it(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}, "2": {"text": "b"}})
    first = p.read_text(encoding="utf-8")
    assert not p.with_name("proposal.json.prev").exists(), (
        "nothing to back up before the first write")

    set_fields(p, {"1": "one"}, "text")
    assert p.with_name("proposal.json.prev").read_text(encoding="utf-8") == first

    after_one = p.read_text(encoding="utf-8")
    set_fields(p, {"2": "two"}, "text")
    assert p.with_name("proposal.json.prev").read_text(encoding="utf-8") == after_one


def test_every_save_journals_both_sides_of_what_moved(tmp_path):
    """`save_decisions` can replay its journal from the proposal. This one guards the
    proposal, so a save needs its `from` to be undone."""
    p = _proposal(tmp_path, {"1": {"text": "a"}, "2": {"text": "b"}})
    set_fields(p, {"1": "one"}, "text")
    set_fields(p, {"2": "two"}, "text")

    recs = [json.loads(ln) for ln in
            p.with_name("proposal.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["edits"] for r in recs] == [
        [{"line": "1", "from": "a", "to": "one"}],
        [{"line": "2", "from": "b", "to": "two"}]]
    assert all(r["saved_at"] and r["by"] and r["field"] == "text" for r in recs)


def test_an_unchanged_line_is_not_journalled_as_an_edit(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}, "2": {"text": "b"}})
    set_fields(p, {"1": "a", "2": "two"}, "text")

    rec = json.loads(p.with_name("proposal.jsonl").read_text(encoding="utf-8"))
    assert rec["edits"] == [{"line": "2", "from": "b", "to": "two"}]


def test_a_refusal_leaves_no_prev_and_no_journal_line(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}})
    before = p.read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        set_fields(p, {"1": "{no-such-handle}"}, "text")

    assert p.read_text(encoding="utf-8") == before
    assert not p.with_name("proposal.json.prev").exists()
    assert not p.with_name("proposal.jsonl").exists()


def test_the_write_is_atomic_leaving_no_temp_behind(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}})
    set_fields(p, {"1": "one"}, "text")
    assert not list(tmp_path.glob("*.tmp"))


def test_an_empty_value_removes_a_field_but_never_the_text(tmp_path):
    """An empty `text` is a blank line, which is a reading."""
    from harness.proposal_check import set_field
    p = _proposal(tmp_path, {"1": {"text": "a", "class": "draft", "note": "n"},
                             "2": {"text": "b", "class": "print", "note": "m"}})
    r = set_fields(p, {"1": "", "2": ""}, "class")
    assert r["changed"] == "1,2"
    set_field(p, "1", "note", "")
    set_field(p, "2", "text", "")
    assert _lines(p) == {"1": {"text": "a"}, "2": {"text": "", "note": "m"}}
    # Removing what is already absent changes nothing, and says so.
    assert set_fields(p, {"1": ""}, "note")["unchanged"] == "1"


def test_a_class_outside_the_vocabulary_is_still_refused(tmp_path):
    p = _proposal(tmp_path, {"1": {"text": "a"}})
    with pytest.raises(ValueError, match="not a note class"):
        set_fields(p, {"1": "drafty"}, "class")
