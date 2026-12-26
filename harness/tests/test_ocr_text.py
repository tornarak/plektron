"""The two reading verbs over the ALTO stores' text: `ocr text` and `ocr grep`."""

from __future__ import annotations

import json
import unicodedata

import pytest
from click.testing import CliRunner

from harness.cli import build_parser, main

# Printed on both 1-042 and 1-043, which are committed ground truth.
FORM = "Kuluˊči"


def run(*argv):
    r = CliRunner().invoke(build_parser(), list(argv))
    assert r.exit_code == 0, r.output
    return r.output


def payload(*argv):
    return json.loads(run(*argv, "--json"))


def test_the_scope_row_says_which_store_answered():
    """`gt` holds only the pages a human has been through; the default, `mz`, is what the
    recognizer read. An empty result means something different in each."""
    got = payload("ocr", "grep", "zzzznotthere", "1-042", "--store", "gt")
    assert got["matches"] == []
    (scope,) = got["scope"]
    assert scope["store"] == "gt/ocr"
    assert scope["pages"] == 1
    assert scope["lines"] > 0

    by_default = payload("ocr", "grep", "zzzznotthere", "1-042")
    assert by_default["scope"][0]["store"] == "mz/ocr"


def test_a_composed_pattern_finds_the_decomposed_text():
    """The corpus is NFD; a pattern typed in a terminal or pasted from a PDF may be NFC,
    and would match nothing and exit 0."""
    composed = unicodedata.normalize("NFC", FORM)
    assert composed != FORM, "fixture is not testing what it claims"
    got = payload("ocr", "grep", composed, "1-042", "1-043", "--store", "gt")
    assert got["scope"][0]["hits"] >= 2
    assert all(FORM in row["text"] for row in got["matches"])


def test_case_is_folded_unless_the_case_is_the_question():
    """One word differs by case alone between a heading, the head of a sentence and
    mid-line; `-s` asks for the exact search."""
    folded = payload("ocr", "grep", FORM.lower(), "1-042", "--store", "gt")
    assert folded["scope"][0]["hits"] > 0
    exact = payload("ocr", "grep", FORM.lower(), "1-042", "--store", "gt", "-s")
    assert exact["scope"][0]["hits"] == 0


def test_context_rows_are_marked_and_never_duplicated():
    """Two hits three lines apart, with two lines of context each, so the windows
    overlap."""
    got = payload("ocr", "grep", "reindeer", "1-042", "--store", "gt",
                  "--context", "2")
    seen = [(r["ref"], r["index"]) for r in got["matches"]]
    assert len(seen) == len(set(seen))
    hits = [r for r in got["matches"] if r["hit"]]
    assert len(hits) == got["scope"][0]["hits"]
    # The search folds case, so "Reindeer" at the head of a sentence is a hit.
    assert all("reindeer" in r["text"].lower() for r in hits)
    assert any(not r["hit"] for r in got["matches"])


def test_a_hit_inside_another_hits_window_stays_a_hit():
    got = payload("ocr", "grep", "the", "1-042", "--store", "gt", "--context", "3")
    hits = [r for r in got["matches"] if r["hit"]]
    assert len(hits) == got["scope"][0]["hits"]


def test_a_bad_pattern_is_a_usage_error(capsys):
    """Through `main` and not `CliRunner`: `main` maps a `ValueError` to exit 2."""
    assert main(["ocr", "grep", "[", "1-042"]) == 2
    assert "not a regular expression" in capsys.readouterr().err


def test_text_is_plain_lines_and_one_page_carries_no_heading():
    out = run("ocr", "text", "1-042", "--store", "gt")
    lines = out.splitlines()
    assert not any(line.startswith("# ") for line in lines)
    assert "BOGORAS, THE CHUKCHEE." in lines
    assert all(line.strip() for line in lines), "empties should be dropped"


def test_several_pages_each_carry_their_ref():
    out = run("ocr", "text", "1-042", "1-043", "--store", "gt")
    assert [ln for ln in out.splitlines() if ln.startswith("# ")] == ["# 1-042",
                                                                     "# 1-043"]


def test_the_dump_and_the_line_table_are_the_same_reading():
    """`ocr text` is `ocr lines` with the geometry taken off."""
    dumped = run("ocr", "text", "1-042", "--store", "gt").splitlines()
    table = json.loads(run("ocr", "lines", "1-042", "--store", "gt", "--json"))
    kept = [rec["text"] for rec in table if rec["text"].strip()]
    assert dumped == kept


@pytest.mark.parametrize("argv", [("ocr", "text"), ("ocr", "grep", "x")])
def test_naming_no_page_is_an_error_rather_than_a_sweep(argv, capsys):
    assert main(list(argv)) == 2
    assert "--all" in capsys.readouterr().err
