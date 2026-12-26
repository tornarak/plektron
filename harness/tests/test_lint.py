"""Ruff is a gate, and its rule set is pinned because ruff's default changes between
releases. `pyproject.toml` says why each rule is on or off."""
from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent

# Ambiguous-unicode rules, named one by one: the rest of RUF is unobjectionable.
AMBIGUOUS_UNICODE = ("RUF001", "RUF002", "RUF003")


def lint_config() -> dict:
    with (REPO / "pyproject.toml").open("rb") as fh:
        return tomllib.load(fh)["tool"]["ruff"]["lint"]


def test_the_tree_is_clean():
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "harness", "tools"],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_rule_set_is_pinned_not_inherited():
    cfg = lint_config()
    assert cfg.get("select"), (
        "pyproject.toml must pin [tool.ruff.lint] select — ruff's default "
        "selection has changed between releases and reports 161 findings here")


@pytest.mark.parametrize("rule", AMBIGUOUS_UNICODE)
def test_the_ambiguous_unicode_rules_stay_off(rule):
    cfg = lint_config()
    selected = cfg.get("select", []) + cfg.get("extend-select", [])
    assert rule not in selected, (
        f"{rule} flags characters that resemble ASCII, which here means the "
        "inventory glyphs (U+02CA, U+026A, U+1D4B). 152 hits, all false. The "
        "scoped lookalike detector in normalize.py/validate.py is the real one.")
    # `RUF` as a family would enable all three by implication.
    assert "RUF" not in selected, (
        f"selecting the whole RUF family enables {rule}; pick individual rules")
