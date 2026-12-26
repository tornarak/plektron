"""The image-call ledger: it must record what happened, and never abort the pass it
measures."""
from __future__ import annotations

import json
from pathlib import Path

from harness import calls


def test_a_reaimed_crop_shows_as_the_same_line_twice(tmp_path):
    """`repeats` counts lines opened again: here one, over two distinct lines."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="3,4@2")
    calls.log_call("3-004", "zoom", root=tmp_path, only="4")
    s = calls.call_summary("3-004", root=tmp_path)
    assert s["repeats"] == 1
    assert s["lines_opened"] == 2
    assert s["calls"] == 2


def test_the_scale_suffix_is_not_part_of_the_line_identity(tmp_path):
    """`4@2` and `4@4` are one line at two magnifications."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="4@2")
    calls.log_call("3-004", "zoom", root=tmp_path, only="4@4")
    s = calls.call_summary("3-004", root=tmp_path)
    assert s["lines_opened"] == 1
    assert s["repeats"] == 1


def test_whitespace_in_the_spec_does_not_mint_a_second_line(tmp_path):
    """`only` is typed by hand."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="3, 4")
    calls.log_call("3-004", "zoom", root=tmp_path, only="4")
    assert calls.call_summary("3-004", root=tmp_path)["repeats"] == 1


def test_a_call_that_named_no_line_still_counts_as_a_call(tmp_path):
    """A whole-page composite is an image call that opened no particular line."""
    calls.log_call("3-004", "page", root=tmp_path)
    calls.log_call("3-004", "page", root=tmp_path)
    s = calls.call_summary("3-004", root=tmp_path)
    assert s["calls"] == 2
    assert s["lines_opened"] == 0
    assert s["repeats"] == 0


def test_an_empty_page_summarises_rather_than_failing(tmp_path):
    """`ocr calls` runs over pages nobody has opened; the ref comes back normalised."""
    s = calls.call_summary("3-4", root=tmp_path)
    assert s == {"ref": "3-004", "calls": 0, "zooms": 0, "at_4x": 0,
                 "lines_opened": 0, "repeats": 0, "no_reason": 0}


def test_only_zooms_are_asked_for_a_reason(tmp_path):
    calls.log_call("3-004", "page", root=tmp_path)
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", zoom=4)
    calls.log_call("3-004", "zoom", root=tmp_path, only="5", zoom=4,
                   reason="digit shapes")
    s = calls.call_summary("3-004", root=tmp_path)
    assert s["zooms"] == 2
    assert s["at_4x"] == 2
    assert s["no_reason"] == 1


def test_the_series_keeps_the_order_it_was_written_in(tmp_path):
    for line in ("3", "7", "3"):
        calls.log_call("3-004", "zoom", root=tmp_path, only=line)
    assert [c["only"] for c in calls.read_calls("3-004", root=tmp_path)] == \
        ["3", "7", "3"]


def test_the_ledger_is_append_only_across_calls(tmp_path):
    calls.log_call("3-004", "zoom", root=tmp_path, only="1")
    calls.log_call("3-004", "zoom", root=tmp_path, only="2")
    text = calls.calls_path("3-004", tmp_path).read_text(encoding="utf-8")
    assert text.count("\n") == 2


def test_a_half_written_line_costs_that_line_and_nothing_else(tmp_path):
    calls.log_call("3-004", "zoom", root=tmp_path, only="1")
    p = calls.calls_path("3-004", tmp_path)
    with p.open("a", encoding="utf-8") as fh:
        fh.write('{"action": "zoom", "only": "2\n')
    calls.log_call("3-004", "zoom", root=tmp_path, only="3")
    got = calls.read_calls("3-004", root=tmp_path)
    assert [c["only"] for c in got] == ["1", "3"]
    assert calls.call_summary("3-004", root=tmp_path)["lines_opened"] == 2


def test_an_unterminated_tail_costs_one_record_not_two(tmp_path):
    """A pass killed mid-append leaves a last line with no newline, so the writer starts
    a fresh one. Readers do run out of turns."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="1")
    p = calls.calls_path("3-004", tmp_path)
    with p.open("a", encoding="utf-8") as fh:
        fh.write('{"action": "zoom", "only": "2')  # crash: no newline
    calls.log_call("3-004", "zoom", root=tmp_path, only="3")
    got = calls.read_calls("3-004", root=tmp_path)
    assert [c["only"] for c in got] == ["1", "3"], "the torn line ate a good one"
    assert calls.call_summary("3-004", root=tmp_path)["calls"] == 2


def test_blank_lines_are_not_records(tmp_path):
    p = calls.calls_path("3-004", tmp_path)
    p.parent.mkdir(parents=True)
    p.write_text('\n{"action": "page"}\n\n', encoding="utf-8")
    assert calls.read_calls("3-004", root=tmp_path) == [{"action": "page"}]


def test_an_unwritable_ledger_does_not_stop_the_page(tmp_path):
    """The directory the ledger needs is already a file, so `mkdir` raises."""
    (tmp_path / "review").write_text("not a directory", encoding="utf-8")
    calls.log_call("3-004", "zoom", root=tmp_path, only="3")  # must not raise
    assert calls.read_calls("3-004", root=tmp_path) == []


def test_a_missing_action_key_does_not_crash_the_summary(tmp_path):
    """The record still counts as a call and contributes its `only`; it is not a zoom."""
    p = calls.calls_path("3-004", tmp_path)
    p.parent.mkdir(parents=True)
    p.write_text('{"only": "3"}\n', encoding="utf-8")
    assert calls.read_calls("3-004", root=tmp_path) == [{"only": "3"}]
    s = calls.call_summary("3-004", root=tmp_path)
    assert s["calls"] == 1 and s["zooms"] == 0 and s["lines_opened"] == 1


def test_a_non_serialisable_detail_does_not_abort_the_pass(tmp_path):
    """`json.dumps` raises `TypeError` on a value it cannot encode, not `OSError`."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", span=object())
    assert calls.read_calls("3-004", root=tmp_path), "the record was lost"


def test_a_non_serialisable_detail_is_rendered_rather_than_refused(tmp_path):
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", span=Path("/tmp/x"))
    rec = calls.read_calls("3-004", root=tmp_path)[0]
    assert "/tmp/x" in rec["span"]


def test_a_zero_valued_detail_is_kept(tmp_path):
    """`0 == False` in Python, so `v not in (None, "", False)` would drop a zero."""
    calls.log_call("3-004", "page", root=tmp_path, images=0, zoom=0)
    assert calls.read_calls("3-004", root=tmp_path)[0] == \
        {"action": "page", "images": 0, "zoom": 0}


def test_the_unset_optionals_are_still_dropped(tmp_path):
    calls.log_call("3-004", "page", root=tmp_path, images=0, only=None, note="")
    assert calls.read_calls("3-004", root=tmp_path)[0] == \
        {"action": "page", "images": 0}


def test_a_nonzero_detail_of_the_same_kind_survives(tmp_path):
    calls.log_call("3-004", "page", root=tmp_path, images=1, zoom=4)
    assert calls.read_calls("3-004", root=tmp_path)[0] == \
        {"action": "page", "images": 1, "zoom": 4}


def test_a_zoom_recorded_as_zero_is_countable_afterwards(tmp_path):
    """Zoomed at 0 is not the same record as naming no scale."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", zoom=0)
    assert calls.read_calls("3-004", root=tmp_path)[0]["zoom"] == 0


def test_a_reason_is_kept_even_though_the_filter_would_not_see_it(tmp_path):
    """`reason` is added after the filter runs, with its own check for an empty one."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", reason="")
    calls.log_call("3-004", "zoom", root=tmp_path, only="4", reason="0")
    a, b = calls.read_calls("3-004", root=tmp_path)
    assert "reason" not in a
    assert b["reason"] == "0"


def test_the_ledger_lands_under_the_page_it_measures(tmp_path):
    """And under the canonical ref, however the caller spelled it."""
    calls.log_call("3-4", "page", root=tmp_path)
    p = tmp_path / "review" / "3-004" / "calls.jsonl"
    assert p.exists()
    assert calls.calls_path("3-004", tmp_path) == p


def test_a_unicode_reason_is_not_escaped(tmp_path):
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", reason="ᵋ vs ˙")
    line = calls.calls_path("3-004", tmp_path).read_text(encoding="utf-8")
    assert "ᵋ vs ˙" in line
    assert calls.read_calls("3-004", root=tmp_path)[0]["reason"] == "ᵋ vs ˙"


def test_one_record_per_line(tmp_path):
    """No record may contain a raw newline of its own."""
    calls.log_call("3-004", "zoom", root=tmp_path, only="3", reason="a\nb")
    lines = calls.calls_path("3-004", tmp_path).read_text(
        encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["reason"] == "a\nb"
