"""Inline notes in the English: the translator's, in its own file, and the
editor's, in a store of its own, each set where it applies (the editor,
2026-12-23: locality over the foot)."""
from __future__ import annotations

import shutil

import pytest

from harness import editorial, tei_html, translation
from harness import rulings_db as db
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_translation import FORM, english, store, text

needs_dolt = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")


def _english_with(tmp_path, en: str) -> list[dict]:
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = en
    store(tmp_path, units)
    return units


def test_a_translators_note_is_held_to_what_the_page_prints(tmp_path):
    """A note quotes the Russian and cites forms as printed; it never supplies one."""
    _english_with(tmp_path, nfd("What a marvel ⟦Tr. Rus. «диво», a wonder.⟧ "
                                "your heart's life."))
    assert translation.check(tmp_path, "1-061")["errors"] == []
    _english_with(tmp_path, nfd("What a marvel ⟦Tr. as in «чудо».⟧"))
    assert any("does not print" in e for e in translation.check(tmp_path, "1-061")["errors"])
    _english_with(tmp_path, "What a marvel ⟦Tr. cf. Taˊn˙ñɪn.⟧")
    assert any("neither this page nor The Chukchee" in e
               for e in translation.check(tmp_path, "1-061")["errors"])


def test_a_stray_bracket_or_a_broken_note_fails(tmp_path):
    _english_with(tmp_path, "What a marvel ⟦Tr. half")
    assert any("outside a translator's note" in e
               for e in translation.check(tmp_path, "1-061")["errors"])


def test_a_native_form_in_a_note_does_not_stand_for_the_english(tmp_path):
    """The native-form check reads the English without its notes: a form only in a
    note has not reached the translation."""
    page_units = _english_with(tmp_path, f"English. ⟦Tr. {FORM}⟧")
    commentary = next(u for u in page_units if u["kind"] == "commentary")
    commentary["en"] = f"2 (line 2). ⟦Tr. {FORM}⟧ “life-force”."
    store(tmp_path, page_units)
    errs = translation.check(tmp_path, "1-061")["errors"]
    assert any(FORM in e and "not in the English verbatim" in e for e in errs)


@needs_dolt
def test_an_editors_note_is_laid_after_its_phrase_and_survives_the_english(tmp_path):
    units = _english_with(tmp_path, "What a marvel, your heart's life.")
    src = units[0]["src"]
    db.create(tmp_path)
    editorial.add(tmp_path, "1-061", src, "What a marvel", "the year turns in autumn",
                  "ed", commit=True)
    editorial.add(tmp_path, "1-061", src, "", "a model's reading", "model:x",
                  commit=True)
    noted = translation.lookup_noted(tmp_path, "1-061")[src]
    assert noted == ("What a marvel ⟦Ed. ‹What a marvel› the year turns in autumn⟧, "
                     "your heart's life. ⟦Ed? a model's reading⟧")
    # The English revised so the phrase is gone: the note stays, at the end, and
    # the gate says where to look.
    units[0]["en"] = "Such a wonder, your heart's life."
    store(tmp_path, units)
    assert translation.lookup_noted(tmp_path, "1-061")[src].endswith(
        "⟦Ed? a model's reading⟧ ⟦Ed. ‹What a marvel› the year turns in autumn⟧")
    row = translation.check(tmp_path, "1-061")
    assert row["ed_unplaced"] == [{"src": src, "after": "What a marvel"}]
    assert row["errors"] == []


def test_a_notes_phrase_is_read_through_entity_markers_and_never_splits_one():
    """The phrase is the reader's words; a marker is markup, so a phrase crossing
    or ending inside one is found, and the note lands after the whole marker."""
    en = "The {{Таньги|Taˊn˙ñɪn lad}} came home."
    note = editorial.Note(src="x", after="The Taˊn˙ñɪn", status="ratified", by="ed",
                          text="a people")
    laid = editorial.lay(en, [note])
    assert laid == "The {{Таньги|Taˊn˙ñɪn lad}} ⟦Ed. ‹The Taˊn˙ñɪn› a people⟧ came home."
    assert translation.end_of(en, "lad came") == en.index(" home") + 0 \
        and translation.end_of(en, "nowhere") == -1


def test_a_note_needs_a_phrase_the_english_holds_and_a_voice(tmp_path):
    units = _english_with(tmp_path, "What a marvel.")
    with pytest.raises(ValueError, match="is not in that unit"):
        editorial.add(tmp_path, "1-061", units[0]["src"], "elsewhere", "x", "ed")
    with pytest.raises(ValueError, match="by 'claude'"):
        editorial.add(tmp_path, "1-061", units[0]["src"], "", "x", "claude")


def test_a_notes_links_are_explicit_and_checked(tmp_path):
    """A note names its referent as an entity's description does, `[[class:slug]]`,
    drawn by the same code; the alias rule does not run inside a note; and a link
    the store does not hold fails the gate rather than reaching a reader."""
    page = text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = "What a marvel ⟦Tr. as among the [[people:koryak]], *so* it goes.⟧"
    store(tmp_path, units)
    rec = {"people:koryak": {"canonical": "Koryak"}}
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"),
                           entity_store=rec)["html"]
    assert '<a class="ent" data-ref="people:koryak"' in html
    assert 'title="people:koryak">Koryak</a>' in html
    assert "<em>so</em>" in html
    errs = translation.check(tmp_path, "1-061")["errors"]
    assert any("[[people:koryak]] resolves to nothing" in e for e in errs)


@needs_dolt
def test_the_view_sets_each_note_in_its_voice(tmp_path):
    page = text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = nfd("What a marvel ⟦Tr. Rus. «диво».⟧ your heart's life.")
    store(tmp_path, units)
    db.create(tmp_path)
    editorial.add(tmp_path, "1-061", units[0]["src"], "your heart's life",
                  "autumn", "ed", commit=True)
    html = tei_html.render(page, translations=translation.lookup_noted(
        tmp_path, "1-061"))["html"]
    assert '<span class="inote tn"' in html and '<span class="inote-who">Tr.</span>' in html
    assert ('<span class="inote-lemma">“your heart&#x27;s life”</span> autumn</span>'
            in html)
    assert "⟦" not in html and "⟧" not in html
    # After the paragraph, never inside it: the English reads unbroken.
    para, rest = html.split('lang="en">', 1)[1].split("</p>", 1)
    assert "inote" not in para and rest.lstrip().startswith('<div class="inotes">')
