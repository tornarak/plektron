"""Short notes set where they apply (the editor, 2026-12-23: locality over the foot): a
translator's, in its own file, and the editor's, a ruling on a block of any book."""
from __future__ import annotations

import re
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


def _drawn(tmp_path) -> str:
    page = tmp_path / "tei" / "chukchi-1-061.xml"
    return tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"),
                           notes=editorial.of_page(tmp_path, "1-061"))["html"]


@needs_dolt
def test_an_editors_note_is_laid_after_its_phrase_and_survives_the_english(tmp_path):
    units = _english_with(tmp_path, "What a marvel, your heart's life.")
    src = units[0]["src"]
    db.create(tmp_path)
    editorial.add(tmp_path, "1-061", src, "What a marvel", "the year turns in autumn",
                  "ed", commit=True)
    editorial.add(tmp_path, "1-061", src, "", "a model's reading", "model:x",
                  commit=True)
    laid = editorial.lay(units[0]["en"], editorial.of_page(tmp_path, "1-061")[src])
    assert laid == ("What a marvel ⟦Ed. ‹What a marvel› the year turns in autumn⟧, "
                    "your heart's life. ⟦Ed? a model's reading⟧")
    assert editorial.lost(tmp_path, ["1-061"]) == []
    # The English revised so the phrase is gone: the note stays, at the end, and
    # `ruling check` says where to look.
    units[0]["en"] = "Such a wonder, your heart's life."
    store(tmp_path, units)
    assert editorial.lay(units[0]["en"], editorial.of_page(tmp_path, "1-061")[src]).endswith(
        "⟦Ed? a model's reading⟧ ⟦Ed. ‹What a marvel› the year turns in autumn⟧")
    (gone,) = editorial.lost(tmp_path, ["1-061"])
    assert gone["key"] == f"1-061 {src} What a marvel" and gone["cost"] == "report"
    assert "words it follows" in gone["why"]
    assert "ed_unplaced" not in translation.check(tmp_path, "1-061")


@needs_dolt
def test_a_note_hangs_on_the_books_own_words_where_nothing_is_translated(tmp_path):
    """Any book takes one: *The Chukchee* keeps no English to hang it on."""
    text(tmp_path)
    db.create(tmp_path)
    for after, says in (("жизненная сила", "of the commentary"), ("Извѣстія", "of the foot"),
                        ("за диво", "of a paragraph")):
        got = editorial.add(tmp_path, "1-061", "", after, says, "ed", commit=True)
        assert got["src"]
    page = tmp_path / "tei" / "chukchi-1-061.xml"
    r = tei_html.render(page, notes=editorial.of_page(tmp_path, "1-061"))
    html = r["html"]
    para, rest = html.split("твою сердечную", 1)[1].split("</p>", 1)
    assert "inote" not in para and rest.startswith('<div class="inotes">')
    assert "“за диво”</span> of a paragraph" in rest
    assert html.count("of the commentary") == 1 and "of the foot" not in html
    assert "of the foot" in r["notes"][0]["html"]
    assert editorial.lost(tmp_path, ["1-061"]) == []


@needs_dolt
def test_a_note_on_the_print_of_a_translated_block_is_placed(tmp_path):
    _english_with(tmp_path, "What a marvel.")
    db.create(tmp_path)
    editorial.add(tmp_path, "1-061", "", "сердечную жизнь", "his soul", "ed", commit=True)
    assert "“сердечную жизнь”</span> his soul" in _drawn(tmp_path)
    assert editorial.lost(tmp_path, ["1-061"]) == []


@needs_dolt
def test_a_note_whose_block_is_gone_or_whose_link_is_dead_is_listed(tmp_path):
    p = text(tmp_path)
    db.create(tmp_path)
    editorial.add(tmp_path, "1-061", "", "за диво", "as [[people:koryak]] say", "ed",
                  commit=True)
    (link,) = editorial.lost(tmp_path, ["1-061"])
    assert link["cost"] == "error" and "people:koryak" in link["why"]
    p.write_text(p.read_text(encoding="utf-8").replace("Что за диво", "Что за чудо"),
                 encoding="utf-8")
    assert any("paragraph" in x["why"] for x in editorial.lost(tmp_path, ["1-061"]))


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
    with pytest.raises(ValueError, match="does not have"):
        editorial.add(tmp_path, "1-061", units[0]["src"], "elsewhere", "x", "ed")
    with pytest.raises(ValueError, match="no block"):
        editorial.add(tmp_path, "1-061", "", "elsewhere", "x", "ed")
    with pytest.raises(ValueError, match="say more of them"):
        editorial.add(tmp_path, "1-061", "", "а", "x", "ed")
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
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = nfd("What a marvel ⟦Tr. Rus. «диво».⟧ your heart's life.")
    store(tmp_path, units)
    db.create(tmp_path)
    editorial.add(tmp_path, "1-061", units[0]["src"], "your heart's life",
                  "autumn", "ed", commit=True)
    html = _drawn(tmp_path)
    assert '<span class="inote tn"' in html and '<span class="inote-who">Tr.</span>' in html
    assert ('<span class="inote-lemma">“your heart&#x27;s life”</span> autumn</span>'
            in html)
    assert "⟦" not in html and "⟧" not in html
    # After the paragraph, never inside it: the English reads unbroken.
    para, rest = html.split('lang="en">', 1)[1].split("</p>", 1)
    assert "inote" not in para and rest.lstrip().startswith('<div class="inotes">')


def test_a_note_follows_a_paragraph_the_page_turn_cut(monkeypatch):
    """Below the whole of it, never between its halves nor above it."""
    from harness.web import edition as view
    note = '<div class="inotes"><p>{}</p></div>'

    def leaf(ref, html):
        return {"kind": "text", "ref": ref, "folio": "", "href": "", "doc": {"ok": True, "html": html}}
    monkeypatch.setattr(view, "_chapter_macro", lambda: type("M", (), {
        "leafmark": staticmethod(lambda leaf: "<a class='leaf'></a>")}))
    got = view._chapter_body([
        leaf("1-001", "<p>He went</p>" + note.format("first")),
        leaf("1-002", '<p class="opens-continued">home.</p>' + note.format("second") + "<p>Next.</p>")])
    said = re.sub(r"<[^>]+>", " ", got).split()
    assert said == ["He", "went", "home.", "first", "second", "Next."]
