"""The reading verb over the ALTO stores' text: `lines text`."""

from __future__ import annotations

import json

from click.testing import CliRunner

from harness.cli import build_parser, main

# Printed on both 1-042 and 1-043, which are committed ground truth.
FORM = "Kuluˊči"


def run(*argv):
    r = CliRunner().invoke(build_parser(), list(argv))
    assert r.exit_code == 0, r.output
    return r.output


def test_text_is_plain_lines_and_one_page_carries_no_heading():
    out = run("lines", "text", "1-042", "--store", "gt")
    lines = out.splitlines()
    assert not any(line.startswith("# ") for line in lines)
    assert "BOGORAS, THE CHUKCHEE." in lines
    assert all(line.strip() for line in lines), "empties should be dropped"


def test_several_pages_each_carry_their_ref():
    out = run("lines", "text", "1-042", "1-043", "--store", "gt")
    assert [ln for ln in out.splitlines() if ln.startswith("# ")] == ["# 1-042",
                                                                     "# 1-043"]


def test_the_dump_and_the_line_table_are_the_same_reading():
    """`lines text` is `lines list` with the geometry taken off."""
    dumped = run("lines", "text", "1-042", "--store", "gt").splitlines()
    table = json.loads(run("lines", "list", "1-042", "--store", "gt", "--json"))
    kept = [rec["text"] for rec in table if rec["text"].strip()]
    assert dumped == kept


def test_naming_no_page_is_an_error_rather_than_a_sweep(capsys):
    assert main(["lines", "text"]) == 2
    assert "--all" in capsys.readouterr().err
