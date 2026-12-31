"""The alphabet key (scan 1-030) as a chart: the store, its join, and the gate.

`edition/alphabet.json` transcribes both printed accounts and Mythology's arrangement;
`alphabet.chart` joins that to `ipa.RULES`, `ipa.MODERN` and the corpus's counts. The
store and `keying_spec.md` both state every codepoint, and `check` compares them.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest

from harness import alphabet

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"


def n(x):
    """NFD, on whatever shape: the store is decomposed, and a literal here may not be."""
    if isinstance(x, str):
        return unicodedata.normalize("NFD", x)
    return type(x)(n(i) for i in x)


# ------------------------------------------------------- the real store


def test_the_store_and_the_rule_table_cover_each_other():
    rep = alphabet.check(PROJECT)
    assert rep["errors"] == []
    assert rep["sorts"] == 64


def test_the_codepoints_agree_with_keying_spec():
    """The spec owns the inventory; neither is derived from the other."""
    rep = alphabet.check(PROJECT)
    assert rep["spec_checked"] >= 18, "the spec parse found fewer sorts than it did"
    assert not [e for e in rep["errors"] if e["rule"] == "codepoint-disagreement"]


def test_the_spec_parse_reads_the_right_tables():
    """§3's table has the same shape, but its rows are forbidden lookalikes."""
    spec = alphabet.spec_codepoints(PROJECT)
    assert spec[n("ä")] == "a + U+0308"    # §2.2, whose codepoint column is NFD
    assert spec["ʟ"] == "U+029F"           # §2.3, whose column is Codepoint
    assert "´" not in spec and "·" not in spec, "§3's lookalikes leaked in"


def test_every_grid_cell_is_a_sort_the_store_lists():
    store = alphabet.load(PROJECT)
    listed = {s["sort"] for s in store["sorts"]}
    for name, grid in store["grids"].items():
        cells = {c for row in grid["rows"] for c in row["cells"] if c}
        assert cells <= listed, f"{name} grid names sorts the store does not list"


def test_the_vowel_grid_is_the_arrangement_and_not_an_alphabet():
    """Mythology's rows: ä over a as its long counterpart, and ŭ under u with the
    obscure short series. p. 10's flat list shows neither."""
    rows = alphabet.load(PROJECT)["grids"]["vowels"]["rows"]
    assert [r["cells"][2] for r in rows] == n(["ä", "a", "ᴀ"])
    assert rows[1]["cells"][4] == "u" and rows[2]["cells"][4] == n("ŭ")


def test_the_consonant_grid_records_his_place_names_not_ours():
    """His "palatal" is modern velar and his "velar" modern uvular, but `g̣` on that row
    is not evidence that it was uvular."""
    rows = {r["label"]: [c for c in r["cells"] if c]
            for r in alphabet.load(PROJECT)["grids"]["consonants"]["rows"]}
    assert set(rows["Velar"]) == n({"g̣", "h", "q"})
    assert set(rows["Palatal"]) == n({"k", "ñ"})


def test_every_sign_that_is_a_sound_has_a_value():
    """The editor, 2026-12-30. A connector is no sound."""
    chart = alphabet.chart(PROJECT)
    assert {r["sort"] for r in chart["sorts"] if not r["ipa"]} == {"-"}
    by = chart["by_sort"]
    assert [by[n(sort)]["ipa"] for sort in ("š", "k'", "!")] == ["t͡s", "kʰ", "◌͈"]


def test_every_sign_says_what_it_is_today():
    """A sound, or in a word or two why there is none: `Today —` read as not worked out."""
    for r in alphabet.chart(PROJECT)["sorts"]:
        assert r["modern"] or r["today"] or r["sort"] == "-", r["sort"]


def test_the_chart_carries_both_readings_side_by_side():
    """`ipa` is Bogoras's own account, `modern` a current description's."""
    by = alphabet.chart(PROJECT)["by_sort"]
    assert by["a"]["ipa"] == "aː" and by["a"]["modern"] == "a"
    # length: his, not modern's
    assert by["a"]["ipa"].endswith("ː") and "ː" not in by["a"]["modern"]
    # a sort with no modern counterpart says so rather than going blank
    assert by["b"]["ipa"] == "b" and not by["b"]["modern"]
    assert "loanword" in by["b"]["modern_note"] and by["b"]["today"] == "borrowed words only"


def test_a_sorts_attestation_counts_forms_and_not_occurrences():
    """Over the keyed corpus only, so a zero does not say the book never prints it."""
    chart = alphabet.chart(PROJECT)
    assert chart["attested_forms"] > 500
    assert chart["by_sort"]["g̣"]["forms"] > 50
    assert all(r["forms"] <= chart["attested_forms"] for r in chart["sorts"])


def test_anchors_are_positional_rather_than_the_sort_itself():
    """`ʟ̣` and `ʟ` would differ in a URL by an invisible character."""
    anchors = [r["anchor"] for r in alphabet.chart(PROJECT)["sorts"]]
    assert len(set(anchors)) == len(anchors)
    assert all(a.isascii() for a in anchors)


# ------------------------------------------------------------ the gate


def _store(tmp_path: Path, doc) -> Path:
    tmp_path.joinpath("edition").mkdir(parents=True, exist_ok=True)
    tmp_path.joinpath("edition", "alphabet.json").write_text(
        json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_a_stale_ipa_flag_fails(tmp_path: Path):
    """The flag decides whether the chart prints a value or a dash."""
    _store(tmp_path, {"sorts": [{"sort": "a", "codepoint": "U+0061",
                                 "ipa": False, "glosses": []}], "grids": {}})
    rules = {e["rule"] for e in alphabet.check(tmp_path)["errors"]}
    assert "ipa-flag-stale" in rules


def test_a_grid_cell_with_no_entry_fails(tmp_path: Path):
    _store(tmp_path, {
        "sorts": [{"sort": "a", "codepoint": "U+0061", "ipa": True, "glosses": []}],
        "grids": {"vowels": {"rows": [{"label": "", "cells": ["a", "ø"]}]}}})
    errs = alphabet.check(tmp_path)["errors"]
    assert any(e["rule"] == "grid-cell-unknown" for e in errs)


def test_a_codepoint_disagreement_fails(tmp_path: Path):
    (tmp_path / "keying_spec.md").write_text(
        "### 2.3 Letters\n\n| Glyph | Codepoint |\n|---|---|\n| ʟ | U+029F |\n",
        encoding="utf-8")
    _store(tmp_path, {"sorts": [{"sort": "ʟ", "codepoint": "U+FFFF",
                                 "ipa": True, "glosses": []}], "grids": {}})
    errs = alphabet.check(tmp_path)["errors"]
    assert any(e["rule"] == "codepoint-disagreement" for e in errs)


def test_a_missing_store_is_empty_rather_than_an_error(tmp_path: Path):
    assert alphabet.load(tmp_path)["sorts"] == []
    assert alphabet.chart(tmp_path)["sorts"] == []


@pytest.mark.parametrize("spelling", ["a + U+0308", "a+U+0308", "a  +  U+0308"])
def test_codepoint_spellings_compare_equal(tmp_path: Path, spelling: str):
    (tmp_path / "keying_spec.md").write_text(
        "### 2.2 Letters\n\n| Sort | Key gloss | NFD |\n|---|---|---|\n"
        "| ä | obscure vowel | a + U+0308 |\n", encoding="utf-8")
    _store(tmp_path, {"sorts": [{"sort": "ä", "codepoint": spelling,
                                 "ipa": True, "glosses": []}], "grids": {}})
    assert not [e for e in alphabet.check(tmp_path)["errors"]
                if e["rule"] == "codepoint-disagreement"]
