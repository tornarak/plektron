"""`validate()`'s docstring lists its rules, its body marks each with a
`── rule: name ──` banner, and the two agree.
"""
from __future__ import annotations

import re
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "validate.py").read_text("utf-8")

BANNER = re.compile(r"^    # ── rule: ([a-z0-9-]+) ─+$", re.M)
#: A rule's row in the docstring's list.
LISTED = re.compile(r"^        ([a-z0-9-]+) {2,}\S", re.M)


def banners() -> list[str]:
    return BANNER.findall(SRC)


def listed() -> list[str]:
    head = SRC.split("**The rules, in the order they run.**", 1)[1]
    return LISTED.findall(head.split("**Three couplings**", 1)[0])


def test_the_banners_and_the_docstring_agree():
    assert banners() == listed(), (
        f"banners {banners()}\nlisted   {listed()}\n"
        "The `── rule: ── ` markers in the body and the list in validate()'s "
        "docstring have diverged. They are one fact written twice on purpose, "
        "so that a rule cannot be added, renamed or removed silently."
    )


def test_every_rule_is_named_once():
    assert len(set(banners())) == len(banners()), "a rule name is used twice"
    assert banners(), "no rule banners found — the pattern has stopped matching"


def test_schema_runs_last():
    """Among the edition's own rules, "not conformant TEI" would be taken for one."""
    assert banners()[-1] == "schema"


def test_metrics_runs_after_every_rule_that_feeds_it():
    """`r.metrics` is assigned whole, from locals set across the body."""
    names = banners()
    assert names[-2] == "metrics", "metrics must sit immediately before schema"
    assert "r.metrics = {" in SRC
