"""The English translation layer: units keyed by their source, the gate, the render.

What is pinned is the failure the design exists against. English made from text
since corrected must stop showing (it is keyed by the source's digest, not by its
place); a native form must reach the English exactly as printed; the rank is
`#llm` and nothing higher; and a text that keeps no translation renders exactly as
it did.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from harness import tei_html, translation
from harness.tests.test_lexicon_tokens import nfd

FORM = nfd("тэткэ́јуӈ")

PAGE = nfd(f"""<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>
  <text xml:lang="ru"><body>
      <pb n="5"/>
      <!-- unresolved zone: a question for the reviewer -->
      <p>Что за диво, что за диво!
твою сердечную жизнь<ref type="note" n="1" resp="#mz">¹</ref>.</p>
      <p><label type="notes">Примѣчанія къ № 1.</label></p>
      <note type="commentary" n="2" place="end"><label>2 (къ строкѣ 2).</label> <foreign index="1">{FORM}</foreign> «жизненная сила».</note>
      <p><foreign index="2">Ӄааlва̀т-е́wђан</foreign>.</p>
      <note n="1" place="bottom">Извѣстія Академіи.</note>
  </body></text></TEI>
""")


def text(tmp_path: Path, page: str = PAGE) -> Path:
    """A text with one generated page, and the reader's native list for it."""
    p = tmp_path / "mz" / "tei" / "chukchi-1-061.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(page, encoding="utf-8")
    r = tmp_path / "review" / "1-061"
    r.mkdir(parents=True, exist_ok=True)
    (r / "proposal.json").write_text(json.dumps({"lines": {
        "3": {"text": "", "native": f"{FORM} " + nfd("Ӄааlва̀т-е́wђан")}}}),
        encoding="utf-8")
    return p


def store(tmp_path: Path, units: list[dict], **over) -> Path:
    doc = {"ref": "1-061", "resp": "#llm",
           "producer": {"agent": "translator", "model": "claude-opus-5-5",
                        "date": "2026-12-01"},
           "units": units} | over
    p = tmp_path / "edition" / "translations" / "chukchi-1-061.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(unicodedata.normalize("NFD", json.dumps(doc, ensure_ascii=False)),
                 encoding="utf-8")
    return p


def english(units: list[dict]) -> list[dict]:
    """A plausible English for every unit, its native forms copied in."""
    return [{"src": u["src"], "kind": u["kind"],
             "en": "English. " + " ".join(u["native"])} for u in units]


def test_a_unit_is_a_block_with_prose_in_it(tmp_path):
    """The heading label and the all-native line are not units; the note's opener
    is not part of its source; the generator's comment is not prose."""
    text(tmp_path)
    got = translation.units(tmp_path, "1-061")
    assert [u["kind"] for u in got] == ["p", "commentary", "footnote"]
    assert got[0]["text"] == nfd("Что за диво, что за диво!\nтвою сердечную жизнь¹.")
    assert "unresolved" not in got[0]["text"]
    assert not got[1]["text"].startswith("2 (")
    assert got[1]["native"] == [FORM]


def test_the_gate_passes_english_that_keeps_its_native_forms(tmp_path):
    text(tmp_path)
    store(tmp_path, english(translation.units(tmp_path, "1-061")))
    row = translation.check(tmp_path, "1-061")
    assert row["errors"] == [] and row["translated"] == 3 and row["missing"] == 0


def test_a_respelled_native_form_fails_the_gate(tmp_path):
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[1]["en"] = "tetkeyung, the life force."
    store(tmp_path, units)
    assert any("not in the English verbatim" in e
               for e in translation.check(tmp_path, "1-061")["errors"])


def test_an_english_ending_on_a_form_is_still_the_form(tmp_path):
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[1]["en"] = f"{FORM}’s strength."
    store(tmp_path, units)
    assert translation.check(tmp_path, "1-061")["errors"] == []


def test_a_stem_the_page_does_not_print_fails_the_gate(tmp_path):
    """The pilot cut `Роровальгин` out of the printed `Роровальгинѣ`: a form no
    page prints, written by a model. A Cyrillic word in the English must be a
    word of the source, or the stem a printed `’` marks off."""
    text(tmp_path, PAGE.replace(nfd("сердечную жизнь"), nfd("Роровальгинѣ жизнь")))
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = nfd("The tale of Роровальгин.")
    store(tmp_path, units)
    errors = translation.check(tmp_path, "1-061")["errors"]
    assert any("not printed in the source" in e for e in errors)
    units[0]["en"] = nfd("The tale of Роровальгинѣ.")
    store(tmp_path, units)
    assert translation.check(tmp_path, "1-061")["errors"] == []


def test_no_rank_above_llm_may_be_claimed(tmp_path):
    text(tmp_path)
    store(tmp_path, english(translation.units(tmp_path, "1-061")), resp="#ed")
    assert any("resp is '#ed'" in e for e in translation.check(tmp_path, "1-061")["errors"])


def test_a_precomposed_file_fails_the_gate(tmp_path):
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] += " (Чукотскій)"           # `й` composes under NFC; `э́` does not
    p = store(tmp_path, units)
    p.write_text(unicodedata.normalize("NFC", p.read_text(encoding="utf-8")),
                 encoding="utf-8")
    assert any("not NFD" in e for e in translation.check(tmp_path, "1-061")["errors"])


def test_a_corrected_source_orphans_its_english(tmp_path):
    """The design working: the English for the old words stops matching."""
    text(tmp_path)
    store(tmp_path, english(translation.units(tmp_path, "1-061")))
    text(tmp_path, PAGE.replace(nfd("сердечную"), nfd("сердечнную")))
    row = translation.check(tmp_path, "1-061")
    assert row["stale"] == 1 and row["missing"] == 1 and row["errors"] == []


def test_the_render_sets_english_first_and_the_source_behind_it(tmp_path):
    page = text(tmp_path)
    store(tmp_path, english(translation.units(tmp_path, "1-061")))
    doc = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))
    html = doc["html"]
    # The page's first paragraph keeps its `opens-` class on both halves.
    assert re.search(r'<div class="tr"><p class="opens-\w+ en" lang="en">English\.', html)
    assert re.search(r'<p class="opens-\w+ src" lang="ru">', html)
    assert html.index('lang="en">English.') < html.index(nfd("Что за диво"))
    # The note at the foot carries its English too.
    assert 'class="tr"' in doc["notes"][0]["html"]


def test_untranslated_source_is_never_hidden(tmp_path):
    page = text(tmp_path)
    store(tmp_path, [])
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))["html"]
    assert 'class="untranslated"' in html
    assert 'class="src' not in html.split('notes-head')[1].split('commentary')[1]


def test_the_render_counts_what_it_set_in_english(tmp_path):
    """The count is what puts the translation's notice on a view: a page or a
    run carries it wherever it shows English, and only there."""
    page = text(tmp_path)
    store(tmp_path, [])
    assert tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))[
        "translated"] == 0
    units = translation.units(tmp_path, "1-061")
    store(tmp_path, english(units))
    assert tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))[
        "translated"] == len(units)


def test_a_text_with_no_store_renders_as_before(tmp_path):
    page = text(tmp_path)
    assert translation.lookup(tmp_path, "1-061") is None
    html = tei_html.render(page)["html"]
    assert "untranslated" not in html and 'class="tr"' not in html
    assert translation.disclaimer_models(tmp_path) is None


def test_the_disclaimer_names_the_models_the_store_records(tmp_path):
    text(tmp_path)
    store(tmp_path, [])
    assert translation.disclaimer_models(tmp_path) == ["Claude Opus 5.5"]
    assert translation.model_name("claude-sonnet-5-5") == "Claude Sonnet 5.5"


def test_the_commentary_label_is_set_from_its_numbers(tmp_path):
    """`2 (къ строкѣ 2).` → `2 (line 2).`: the numbers, nothing read off the words."""
    page = text(tmp_path)
    html = tei_html.render(page)["html"]
    assert '<span class="c-n" lang="en">2 (line 2).</span>' in html
    assert '<span lang="en">Notes to No. 1</span>' in html
