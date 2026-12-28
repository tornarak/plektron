"""`validate()`'s docstring lists its rules, its body opens each with `r.at(name)`, and
the two agree.
"""
from __future__ import annotations

import re
from pathlib import Path

from harness.validate import FIXES

SRC = (Path(__file__).resolve().parent.parent / "validate.py").read_text("utf-8")

MARK = re.compile(r'^    r\.at\("([a-z0-9-]+)"\)$', re.M)
#: A rule's row in the docstring's list.
LISTED = re.compile(r"^        ([a-z0-9-]+) {2,}\S", re.M)


def marks() -> list[str]:
    return MARK.findall(SRC)


def listed() -> list[str]:
    head = SRC.split("**The rules, in the order they run.**", 1)[1]
    return LISTED.findall(head.split("**Two couplings**", 1)[0])


def test_the_marks_and_the_docstring_agree():
    assert marks() == listed(), (
        f"marks {marks()}\nlisted   {listed()}\n"
        "The `r.at(…)` marks in the body and the list in validate()'s "
        "docstring have diverged. They are one fact written twice on purpose, "
        "so that a rule cannot be added, renamed or removed silently."
    )


def test_every_rule_is_named_once():
    assert len(set(marks())) == len(marks()), "a rule name is used twice"
    assert marks(), "no rule marks found — the pattern has stopped matching"


def test_schema_runs_last():
    """Among the edition's own rules, "not conformant TEI" would be taken for one."""
    assert marks()[-1] == "schema"


def test_metrics_runs_after_every_rule_that_feeds_it():
    """`r.metrics` is assigned whole, from locals set across the body."""
    names = marks()
    assert names[-2] == "metrics", "metrics must sit immediately before schema"
    assert "r.metrics = {" in SRC


def test_every_fix_is_for_a_rule_there_is():
    """A renamed rule would leave its fix behind and send its findings to a rebuild."""
    assert set(FIXES) <= set(marks())
