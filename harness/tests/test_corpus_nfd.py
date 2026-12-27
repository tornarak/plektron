"""The corpus is NFD, and every mark on a base is licensed.

Run over the tree, because a breach has no other symptom: names pasted from sources
arrive NFC, and `entities.parse` normalizes on read.

Only the arms with nothing to adjudicate are gated here. Three are not, on purpose:

  - `lookalikes`: whether an ASCII apostrophe in a keyed page is wrong depends on whether
    it stands in a Tier-1 form or in prose;
  - `footnote_markers`: each needs a reading against the raster;
  - `spacing_offenders`: auto-fixable, but a space between an editor's elision and the
    book's own semicolon (1-190) took reading the sentence to settle.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from harness.normalize import scan, scoped_files

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"


@pytest.fixture(scope="module")
def report() -> dict:
    """One walk for every assertion: it reads the whole corpus."""
    return scan(PROJECT)


def test_the_scan_actually_reached_the_corpus(report):
    """The corpus assertions below are vacuously true over an empty walk."""
    assert report["files"] > 0, "the corpus glob matched nothing"
    scoped = {os.path.relpath(p, PROJECT) for p in scoped_files(PROJECT)}
    assert any(s.startswith("../edition/entities/") for s in scoped), \
        "edition/entities/ is out of scope — the store where the last drift appeared"
    assert any(s.startswith("gt/ocr/") for s in scoped), \
        "gt/ocr/ is out of scope — the store the NFD rule is chiefly about"
    assert "rulings/language.md" in scoped and "rulings/hyphen.md" in scoped, \
        "the ruling stores are out of scope — the language table held four precomposed rows " \
        "while this sweep reported clean"


def test_a_ruling_store_is_held_to_nfd_alone(tmp_path):
    """A ruling names the marks it rules on: an erratum quoting a straight apostrophe or a
    lookalike is evidence, not a defect."""
    from harness.normalize import convert
    (tmp_path / "project.json").write_text('{"stem": "chukchi"}', encoding="utf-8")
    p = tmp_path / "rulings" / "misprint.md"
    p.parent.mkdir(parents=True)
    p.write_text("| 1-001 | l1 | it's  done | ê |\n", encoding="utf-8")
    rep = scan(tmp_path)
    assert [o["path"] for o in rep["nfd_offenders"]] == ["rulings/misprint.md"]
    assert not [w for w in rep["lookalikes"] if w["path"] == "rulings/misprint.md"]
    assert not [s for s in rep["spacing_offenders"] if s["path"] == "rulings/misprint.md"]
    convert(tmp_path)
    assert p.read_text(encoding="utf-8") == "| 1-001 | l1 | it's  done | e\u0302 |\n", (
        "NFD applied, the double space and the straight apostrophe kept")


def test_the_corpus_is_nfd(report):
    """`keying_spec.md` §1. Never NFKC, which destroys two inventory glyphs."""
    bad = report["nfd_offenders"]
    assert not bad, (
        f"{len(bad)} file(s) hold precomposed characters: "
        + "; ".join(f"{o['path']} ({o['chars']})" for o in bad[:8])
        + ". Fix with `harness corpus normalize --all --commit`, which folds "
        "these mechanically — a representation change, never an identity one."
    )


def test_every_mark_is_licensed(report):
    """`keying_spec.md` §2.6. This is the arm that would catch an invented glyph."""
    bad = report["unlicensed_marks"]
    assert not bad, (
        f"{len(bad)} unlicensed mark/base pair(s): {bad[:8]}. Unlike NFD drift "
        "this is not mechanically fixable — the reading is wrong, or §2.6 needs "
        "the pair added by a human who checked the raster."
    )


def test_a_texts_alias_table_is_judged_by_that_texts_licence():
    """A shared card takes the workspace's rules, but its `## aliases: STEM`
    holds forms that text prints: the Materials' ў (у + breve) is licensed by
    their table and by no table The Chukchee reads."""
    import unicodedata

    from harness import keying
    from harness.detectors import unlicensed_marks
    from harness.normalize import _with_table_rules
    form = unicodedata.normalize("NFD", "| Ја́нөт-lа́ўт | ckt | yes | |")
    shared = keying.rules_for(PROJECT / "../edition/entities/sky/arcturus.md", PROJECT)
    lines = ["## aliases", form, "## aliases: chukchi-materials", form]
    got = [bool(unlicensed_marks(line, r))
           for line, r in _with_table_rules(lines, shared, PROJECT)]
    assert got == [False, True, False, False]
