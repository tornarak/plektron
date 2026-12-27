"""The English translation layer: units keyed by their source, the gate, the render.

English is keyed by its source's digest, so it stops showing when the source is
corrected; a native form must reach it exactly as printed; its rank is `#llm`.
"""
from __future__ import annotations

import json
import re
import subprocess
import unicodedata
from pathlib import Path

import pytest

from harness import layout, tei_html, translation
from harness.tests.test_lexicon_tokens import nfd

FORM = nfd("тэткэ́јуӈ")
REPO = Path(__file__).resolve().parents[2]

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
    p = tmp_path / "tei" / "chukchi-1-061.xml"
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


def test_a_form_ruled_the_texts_own_language_is_translated_not_copied(tmp_path):
    """`ёкнуло`'s diaeresis fires the detector, but the language store rules it
    Russian, so the gate does not demand it verbatim."""
    word = nfd("ёкнуло")
    text(tmp_path, PAGE.replace(nfd("сердечную"),
                                f'<foreign xml:lang="ru" resp="#llm">{word}</foreign>'))
    (tmp_path / "project.json").write_text('{"stem": "chukchi", "lang": "ru", "prose_langs": ["ru", "la"], "native_langs": ["ckt", "kpy"]}',
                                           encoding="utf-8")
    units = translation.units(tmp_path, "1-061")
    assert word not in units[0]["native"]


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
    """A Cyrillic word in the English must be a word of the source, or the stem a
    printed `’` marks off."""
    text(tmp_path, PAGE.replace(nfd("сердечную жизнь"), nfd("Роровальгинѣ жизнь")))
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = nfd("The tale of Роровальгин.")
    store(tmp_path, units)
    errors = translation.check(tmp_path, "1-061")["errors"]
    assert any("not printed in the source" in e for e in errors)
    units[0]["en"] = nfd("The tale of Роровальгинѣ.")
    store(tmp_path, units)
    assert translation.check(tmp_path, "1-061")["errors"] == []


def test_a_plain_russian_word_left_in_the_english_is_named_not_failed(tmp_path):
    """Only the editor can say whether Bogoras discusses the word or a translator
    left it."""
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = nfd("What a wonder (диво)! Your heart’s life.")
    store(tmp_path, units)
    row = translation.check(tmp_path, "1-061")
    assert row["errors"] == [] and row["russian"] == len(row["russian_words"])
    assert {"src": units[0]["src"], "word": nfd("диво")} in row["russian_words"]
    # Native by the reader's list: this tree has no keying tables to mark it.
    assert FORM not in {w["word"] for w in row["russian_words"]}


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
    """The count decides whether a view carries the translation's notice."""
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


def test_a_paragraphed_block_renders_as_paragraphs_behind_one_source(tmp_path):
    """The first keeps the printed block's indent class; the source stays one block."""
    page = text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = "What a wonder!\n\nYour heart’s life.¹"
    store(tmp_path, units)
    assert translation.check(tmp_path, "1-061")["errors"] == []
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))["html"]
    block = html.split('<div class="tr">')[1].split("</div>")[0]
    assert re.match(r'<p class="opens-\w+ en" lang="en">What a wonder!</p>'
                    r'<p class="en" lang="en">Your heart’s life\.<a ', block)
    assert block.count('class="opens-') == 2 and block.count("src") == 1
    assert "<br>" not in block


def test_a_printed_line_end_in_prose_english_sets_nothing(tmp_path):
    """In prose a copied line end is a space in the view. A footnote keeps its own,
    since a document can be printed line for line (1-048)."""
    page = text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = "What a wonder, what\na wonder!\n\nYour heart’s\nlife."
    units[2]["en"] = "News of the\nAcademy."
    store(tmp_path, units)
    doc = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))
    assert "What a wonder, what a wonder!</p>" in doc["html"]
    assert "Your heart’s life." in doc["html"]
    assert "News of the<br>Academy." in doc["notes"][0]["html"]


def test_a_paragraphed_block_the_page_turn_cut_is_joined_across_it():
    """In the chapter view the last English paragraph of one leaf and the first of the
    next become one, with the leaf mark inside; the one source comes after."""
    from lxml import html as LH

    from harness.web import edition

    into = LH.fragment_fromstring(
        '<div class="tr"><p class="en">One.</p><p class="en">Then she said: “However,</p>'
        '<p class="src">… «Однако</p></div>')
    frm = LH.fragment_fromstring(
        '<div class="tr"><p class="opens-continued en">they have gone.”</p>'
        '<p class="en">Next day.</p><p class="opens-continued src">ушли.»</p></div>')
    assert edition._halves(frm)[0].get("class") == "opens-continued en"
    edition._join_translated(into, frm, '<span class="leaf-at">[2]</span>')
    ps = [(p.get("class"), p.text_content()) for p in into]
    assert ps == [("en", "One."),
                  ("en", "Then she said: “However,[2] they have gone.”"),
                  ("en", "Next day."),
                  ("src", "… «Однако[2] ушли.»")]


def test_a_paragraph_break_must_end_a_sentence(tmp_path):
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = "What a wonder, what\n\na wonder!"
    store(tmp_path, units)
    assert any("does not end a sentence" in e
               for e in translation.check(tmp_path, "1-061")["errors"])
    for en in ("What a wonder!\n\n\nYes.", "What a wonder!\n\n Yes.", "\n\nWhat."):
        units[0]["en"] = en
        store(tmp_path, units)
        assert any("exactly one blank line" in e
                   for e in translation.check(tmp_path, "1-061")["errors"]), en


def test_only_a_block_of_prose_is_paragraphed(tmp_path):
    """A commentary note is set inline."""
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[1]["en"] = f"{FORM} “life force.”\n\nSo it is."
    store(tmp_path, units)
    assert any("paragraph break in a commentary" in e
               for e in translation.check(tmp_path, "1-061")["errors"])


def test_breaks_only_admits_whitespace_and_nothing_else(tmp_path):
    """The gate on a pass that only sets paragraphs."""
    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = "What a wonder! Your heart’s life."
    before = {u["src"]: u["en"] for u in units}

    def errors(new_units):
        store(tmp_path, new_units)
        return translation.check(tmp_path, "1-061", before=before, rev="HEAD")["errors"]

    para = [dict(u) for u in units]
    para[0]["en"] = "What a wonder!\n\nYour heart’s life."
    assert errors(para) == []
    para[0]["en"] = "What a wonder!\n\nYour heart’s whole life."
    assert any("more than whitespace" in e for e in errors(para))
    assert any("and gone" in e for e in errors(units[1:]))
    assert any("adds no unit" in e
               for e in errors(units + [{"src": "0" * 16, "kind": "p", "en": "New."}]))


def test_the_english_at_a_commit_is_read_from_git(tmp_path):
    import subprocess

    text(tmp_path)
    units = english(translation.units(tmp_path, "1-061"))
    store(tmp_path, units)
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "edition"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "x"], check=True)
    got = translation.at_revision(tmp_path, "1-061", "HEAD")
    assert got == {u["src"]: unicodedata.normalize("NFD", u["en"]) for u in units}
    assert translation.at_revision(tmp_path, "1-062", "HEAD") == {}


def test_the_commentary_label_is_set_from_its_numbers(tmp_path):
    page = text(tmp_path)
    html = tei_html.render(page)["html"]
    assert '<span class="c-n" lang="en">2 (line 2).</span>' in html
    assert '<span lang="en">Notes to No. 1</span>' in html


HEAD = nfd("Разсказъ (буквально: правдивая вѣсть).")


def test_ruling_a_band_a_heading_keeps_its_english(tmp_path):
    """A `rulings/band` heading keeps the digest it had as a paragraph. A bare
    `<label>`, the head the ToC joined, is not source."""
    text(tmp_path, PAGE.replace("<pb n=\"5\"/>", f"<pb n=\"5\"/><p>{HEAD}</p>"))
    store(tmp_path, english(translation.units(tmp_path, "1-061")))
    for kind in ("heading", "title"):
        text(tmp_path, PAGE.replace(
            "<pb n=\"5\"/>", f"<pb n=\"5\"/><p><label type=\"{kind}\">{HEAD}</label></p>"))
        row = translation.check(tmp_path, "1-061")
        assert row["stale"] == row["missing"] == 0 and row["errors"] == []
    text(tmp_path, PAGE.replace("<pb n=\"5\"/>", f"<pb n=\"5\"/><p><label>{HEAD}</label></p>"))
    assert translation.check(tmp_path, "1-061")["stale"] == 1


def test_a_ruled_heading_sets_its_english_with_the_print_behind_it(tmp_path):
    page = text(tmp_path, PAGE.replace(
        "<pb n=\"5\"/>", f"<pb n=\"5\"/><p><label type=\"heading\">{HEAD}</label></p>"))
    src = translation.digest(HEAD)
    store(tmp_path, [{"src": src, "kind": "p", "en": "A story (literally: truthful tidings)."}])
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))["html"]
    assert ('<h3 class="block-head"><span lang="en">A story (literally: truthful '
            'tidings).</span><span class="src" lang="ru">') in html
    store(tmp_path, [])
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))["html"]
    assert '<h3 class="block-head"><span class="untranslated" lang="ru">' in html
    # A text with no store sets the print alone.
    html = tei_html.render(page)["html"]
    assert f'<h3 class="block-head">{HEAD}</h3>' in html


def test_a_notes_way_back_lands_on_the_marker_the_reader_sees(tmp_path):
    """The foot links back to `#ref-1`. The id is on the English marker alone, the
    source's being hidden behind the toggle."""
    page = text(tmp_path)
    units = translation.units(tmp_path, "1-061")
    en = [{"src": u["src"], "kind": u["kind"],
           "en": "What a marvel, your heart's life¹." if u["kind"] == "p"
           else "English. " + " ".join(u["native"])} for u in units]
    store(tmp_path, en)
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))["html"]
    assert html.count('id="ref-1"') == 1
    en_part = html.split('class="src')[0]
    assert '<a class="noteref" id="ref-1" href="#note-1"' in en_part


def test_a_table_cell_is_a_unit_of_its_own(tmp_path):
    """As `1-202`'s column heads. A cell that is all native form is no unit, and a list
    item holding a nested list is its parts."""
    page = text(tmp_path, PAGE.replace("<pb n=\"5\"/>", (
        '<pb n="5"/><table resp="#llm" source="patches/x.xml"><row role="label">'
        f'<cell><foreign xml:lang="ckt">{FORM}</foreign>.</cell>'
        f'<cell>{nfd("Въ женскомъ произношеніи.")}</cell></row></table>'
        '<list resp="#llm" source="patches/y.xml"><item>Одно<list><item>'
        f'{nfd("Другое слово.")}</item></list></item></list>')))
    units = translation.units(tmp_path, "1-061")
    cells = [u for u in units if u["kind"] in translation.PATCH_UNITS]
    assert [(u["kind"], u["text"]) for u in cells] == [
        ("cell", nfd("Въ женскомъ произношеніи.")), ("item", nfd("Другое слово."))]
    store(tmp_path, [{"src": cells[0]["src"], "kind": "cell",
                      "en": "In women's pronunciation."}])
    html = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))["html"]
    assert '<th><span class="tr"><span class="en" lang="en">In women' in html
    assert '<span class="src" lang="ru">' + nfd("Въ женскомъ") in html


def test_the_english_sets_a_chukchi_forms_counterpart_once_a_page(tmp_path):
    """The counterpart is the form's spelling in the other text: plain where that text
    prints it, `cf.` where it prints only a near form, `*` where it is imputed."""
    page = text(tmp_path, PAGE.replace(
        nfd("Что за диво"), nfd(f'<foreign xml:lang="ckt">{FORM}</foreign> диво')))
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = f"{FORM}’s wonder! {FORM} again."
    store(tmp_path, units)
    readings = {"exact": {"status": "exact", "spelling": "tetkeˊyuñ", "pages": 3,
                          "href": "/x/lexicon/tetkeyun"},
                "near": {"status": "near", "spelling": "tetkeˊyuñ", "pages": 1},
                "imputed": {"status": "imputed", "spelling": "tetkeˊyuñ",
                            "hedged": ["э"]}}
    for status, label in (("exact", "tetkeˊyuñ"), ("near", "cf. tetkeˊyuñ"),
                          ("imputed", "*tetkeˊyuñ")):
        doc = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"),
                              counterparts=lambda f, lang, s=status:
                              readings[s] if (f, lang) == (FORM, "ckt") else None)
        en = doc["html"].split('lang="en">', 1)[1].split("</p>", 1)[0]
        assert en.count('class="cp ') == 1, status          # the first occurrence only
        assert f"{FORM}</span>’s <span class=\"cp cp-{status}\"" in en  # after the possessive
        assert f"⟨{label}⟩" in re.sub(r"<a [^>]*>|</a>", "", en)
    assert "Imputed:" in en and "Read more than one way: э" in en


def test_a_native_form_in_the_english_is_set_as_the_source_sets_it(tmp_path):
    """The form's own span, and a link to its card where the lexicon holds one."""
    page = text(tmp_path, PAGE.replace(
        nfd("Что за диво"), nfd(f'<foreign xml:lang="ckt">{FORM}</foreign> диво')))
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = f"{FORM}’s wonder!"
    store(tmp_path, units)
    lookup = translation.lookup(tmp_path, "1-061")
    en = tei_html.render(page, translations=lookup)["html"].split('lang="en">', 1)[1]
    assert f'<span class="tier1" lang="ckt" title="Chukchi-language text">{FORM}</span>’s' in en
    en = tei_html.render(page, translations=lookup,
                         known=frozenset({FORM}))["html"].split('lang="en">', 1)[1]
    assert re.search(rf'<a class="tier1 lex" lang="ckt" href="[^"]*" data-key="{FORM}"', en)


@pytest.mark.parametrize("lang", ["kpy", "sah", "mul"])
def test_a_native_form_of_any_language_is_set_in_the_english(tmp_path, lang):
    page = text(tmp_path, PAGE.replace(
        nfd("Что за диво"), nfd(f'<foreign xml:lang="{lang}">{FORM}</foreign> диво')))
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = f"{FORM}’s wonder!"
    store(tmp_path, units)
    en = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"),
                         known=frozenset({FORM}))["html"]
    en = en.split('lang="en">', 1)[1].split("</p>", 1)[0]
    assert re.search(rf'<a class="tier1 lex" lang="{lang}" href="[^"]*" data-key="{FORM}"', en)


#: A block whose source carries two entity links, the second a native form.
LINKED = PAGE.replace(
    nfd("Что за диво"),
    nfd('<rs ref="disambig:tannit" resp="#mz">Таньги</rs> пришли, '
        f'<rs ref="being:tetkeyun" resp="#mz"><foreign xml:lang="ckt">{FORM}</foreign></rs> диво'))


def test_a_unit_lists_the_entity_links_its_source_carries(tmp_path):
    text(tmp_path, LINKED)
    u = translation.units(tmp_path, "1-061")[0]
    assert u["mentions"] == [nfd("Таньги"), FORM]


def test_every_mention_is_marked_once_in_the_sources_order(tmp_path):
    text(tmp_path, LINKED)
    units = english(translation.units(tmp_path, "1-061"))
    tan = nfd("Таньги")

    def errors(en: str) -> list[str]:
        units[0]["en"] = nfd(en)
        store(tmp_path, units)
        return translation.check(tmp_path, "1-061")["errors"]

    assert errors(f"The {{{{{tan}|Tangi}}}} came; {{{{{FORM}|{FORM}}}}} wondered.") == []
    assert any("is not marked" in e for e in errors(f"The Tangi came; {{{{{FORM}|{FORM}}}}}."))
    assert any("is not marked" in e
               for e in errors(f"{{{{{FORM}|{FORM}}}}} and the {{{{{tan}|Tangi}}}}."))
    assert any("marks no mention" in e
               for e in errors(f"{{{{{tan}|Tangi}}}} {{{{Айванъ|Aivan}}}} {{{{{FORM}|{FORM}}}}}."))
    assert any("no entity marker" in e
               for e in errors(f"{{{{{tan}|Tangi}}}} {{{{{FORM}|{FORM}}}}} }}}}."))
    # The native form is found in the marked English's words, not its markup.
    assert not any("native form" in e
                   for e in errors(f"{{{{{tan}|Tangi}}}} {{{{{FORM}|{FORM}}}}}."))


def test_the_english_carries_the_sources_links_and_finds_none_of_its_own(tmp_path):
    """A marked word takes the source span's identity and rank; an unmarked name is not
    linked; a counterpart is set after the link, never inside it."""
    page = text(tmp_path, LINKED)
    units = english(translation.units(tmp_path, "1-061"))
    tan = nfd("Таньги")
    units[0]["en"] = nfd(f"The {{{{{tan}|Tangi}}}} came. The Tangi again. "
                         f"{{{{{FORM}|{FORM}}}}} wept.")
    store(tmp_path, units)
    doc = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"),
                          counterparts=lambda f, _lang: ({"status": "exact", "spelling": "tet",
                                                   "pages": 1} if f == FORM else None))
    en = doc["html"].split('lang="en">', 1)[1].split("</p>", 1)[0]
    assert re.search(r'class="rs ent rank unsettled"[^>]*data-ref="disambig:tannit"[^>]*>'
                     r'Tangi</a> came\. The Tangi again\.', en)
    assert en.count("disambig:tannit") == 1
    assert "{{" not in en and nfd("Таньги") not in en
    assert re.search(rf'data-ref="being:tetkeyun"[^>]*>{FORM}</a> <span class="cp ', en)
    assert {"disambig:tannit", "being:tetkeyun"} <= set(doc["refs"])


def test_a_marker_whose_mention_is_gone_renders_as_its_words(tmp_path):
    page = text(tmp_path, LINKED)
    units = english(translation.units(tmp_path, "1-061"))
    units[0]["en"] = nfd("The {{Айванъ|Aivan}} came.")
    store(tmp_path, units)
    doc = tei_html.render(page, translations=translation.lookup(tmp_path, "1-061"))
    en = doc["html"].split('lang="en">', 1)[1].split("</p>", 1)[0]
    assert en.startswith("The Aivan came.") and "<a" not in en.split("came.")[0]


def test_marks_only_admits_markers_and_nothing_else(tmp_path):
    text(tmp_path, LINKED)
    units = english(translation.units(tmp_path, "1-061"))
    tan = nfd("Таньги")
    before = {u["src"]: nfd(f"The Tangi came; {FORM} wept.") for u in units[:1]}
    units = units[:1]
    units[0]["en"] = nfd(f"The {{{{{tan}|Tangi}}}} came; {{{{{FORM}|{FORM}}}}} wept.")
    store(tmp_path, units)
    assert not any("differs" in e for e in translation.check(
        tmp_path, "1-061", before=before, rev="X", marks_only=True)["errors"])
    units[0]["en"] = nfd(f"The {{{{{tan}|Tangi}}}} arrived; {{{{{FORM}|{FORM}}}}} wept.")
    store(tmp_path, units)
    assert any("differs" in e for e in translation.check(
        tmp_path, "1-061", before=before, rev="X", marks_only=True)["errors"])
    # --breaks-only reads markers as words, so a marking pass fails it.
    units[0]["en"] = nfd(f"The {{{{{tan}|Tangi}}}} came; {{{{{FORM}|{FORM}}}}} wept.")
    store(tmp_path, units)
    assert any("differs" in e for e in translation.check(
        tmp_path, "1-061", before=before, rev="X")["errors"])


def test_a_translation_that_is_not_json_is_a_state_of_the_census_not_a_crash(tmp_path):
    """As an interrupted write leaves it."""
    from harness import pipeline
    text(tmp_path)
    p = store(tmp_path, english(translation.units(tmp_path, "1-061")))
    p.write_text(p.read_text(encoding="utf-8")[:40], encoding="utf-8")
    assert pipeline.english("1-061", tmp_path) == ("unreadable", 0, 0)


def test_a_settled_hyphen_leaves_the_english_up_and_a_changed_letter_does_not():
    assert translation.digest("слово подроб-ному") == translation.digest("слово подробному")
    assert translation.digest("слово подробному") != translation.digest("слово подробнаму")


def test_an_erratum_leaves_the_english_up_and_shows_the_print_beside_it(tmp_path):
    """The text reads the correction; the print is in the lettered note, whose marker
    stands on the English."""
    p = text(tmp_path)
    store(tmp_path, english(translation.units(tmp_path, "1-061")))
    before = translation.units(tmp_path, "1-061")[0]
    text(tmp_path, PAGE.replace("диво!", '<choice><sic>диво</sic><corr resp="#ed">чудо'
                                "</corr></choice>!"))
    unit = translation.units(tmp_path, "1-061")[0]
    assert unit["src"] == before["src"]
    assert "чудо!" in unit["text"] and "дивочудо" not in unit["text"]
    doc = tei_html.render(p, translations=translation.lookup(tmp_path, "1-061"))
    en = re.search(r'<p class="[^"]*\ben\b[^"]*" lang="en">.*?</p>', doc["html"]).group()
    assert 'href="#note-a"' in en and doc["html"].count('id="ref-a"') == 1


def test_a_form_ruled_not_native_need_not_reach_the_english(tmp_path):
    from harness.tests.test_generate import ruled
    text(tmp_path)
    assert translation.units(tmp_path, "1-061")[1]["native"] == [FORM]
    ruled(tmp_path, "language", f"{FORM} | none", by="ed")
    assert translation.units(tmp_path, "1-061")[1]["native"] == []


# ------------------------------------------------------------ a draft, in keys

def _draft(tmp_path, units: list[dict], **over) -> Path:
    doc = {"ref": "1-061", "resp": "#llm",
           "producer": {"agent": "translator", "model": "m", "date": "2026-12-26"},
           "units": units} | over
    p = tmp_path / "review" / "1-061" / "translation.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return p


@pytest.fixture
def workspace(tmp_path):
    """A page of the *Materials*' notation, beside a book printing `Taˊn˙ñɪn`."""
    from harness.tests.test_names import small
    root, other = tmp_path / "jesup" / "one", tmp_path / "jesup" / "two"
    for r in (root, other):
        r.mkdir(parents=True)
        (r / "config").mkdir()
        conf = "bogoras-materials" if r == root else "bogoras-chukchi"
        for name in ("handle.json", "keying.json", "marks.json"):
            if (src := REPO / "jesup" / conf / "config" / name).exists():
                (r / "config" / name).write_text(src.read_text())
        rec = json.loads((REPO / "jesup" / conf / "project.json").read_text())
        (r / "project.json").write_text(json.dumps(rec | {"stem": "chukchi"}))
    (tmp_path / "jesup" / "config").mkdir()
    (tmp_path / "jesup" / "workspace.json").write_text(
        (REPO / "jesup" / "workspace.json").read_text())
    for p in (REPO / "jesup" / "config").glob("*.json"):
        (tmp_path / "jesup" / "config" / p.name).write_text(p.read_text())
    small(root, f"Слово {FORM} и Таньги.")
    small(other, "Taˊn˙ñɪn came.")
    for p in list(other.rglob("chukchi-*")):
        p.rename(p.with_name(p.name.replace("chukchi-", "chukchee-")))
    manifest = other / "project.json"
    manifest.write_text(manifest.read_text().replace('"stem": "chukchi"',
                                                     '"stem": "chukchee"'))
    layout._project.cache_clear()            # one process reads a manifest once
    text(root)
    return root


def _keyed_units(root) -> list[dict]:
    from harness.names import key_of
    k = "{" + key_of(FORM, root) + "}"
    units = [{"src": u["src"], "kind": u["kind"], "en": "English."}
             for u in translation.units(root, "1-061")]
    units[1]["en"] = f"{k} — of the {{chukchee:Ta'n*n~i_n}} lad."
    return units


def test_a_draft_in_keys_is_installed_as_the_forms(workspace):
    draft = _draft(workspace, _keyed_units(workspace))
    rep = translation.put(workspace, "1-061")
    assert rep["errors"] == [] and not rep["committed"]
    assert draft.exists() and not translation.path_for(workspace, "1-061").exists()
    rep = translation.put(workspace, "1-061", commit=True)
    assert rep["committed"] and rep["units"] == 3 and rep["named"] == 2
    assert not draft.exists()
    assert translation.load(workspace, "1-061")["units"][1]["en"] == nfd(
        f"{FORM} — of the Taˊn˙ñɪn lad.")
    assert translation.check(workspace, "1-061")["errors"] == []


def test_a_draft_that_types_a_form_is_refused_with_its_key(workspace):
    units = _keyed_units(workspace)
    units[1]["en"] = f"{FORM} — vital force."
    draft = _draft(workspace, units)
    rep = translation.put(workspace, "1-061", commit=True)
    assert "write {" in rep["errors"][0] and units[1]["src"] in rep["errors"][0]
    assert not rep["committed"] and draft.exists()
    assert not translation.path_for(workspace, "1-061").exists()


def test_a_correction_may_start_from_the_stored_english(workspace):
    _draft(workspace, _keyed_units(workspace))
    assert translation.put(workspace, "1-061", commit=True)["committed"]
    doc = translation.load(workspace, "1-061")
    doc["units"][1]["en"] += " More."
    _draft(workspace, doc["units"])
    assert translation.put(workspace, "1-061", commit=True)["errors"] == []


def test_a_draft_the_gate_refuses_is_not_installed(workspace):
    units = _keyed_units(workspace)
    units[1]["en"] = "Vital force."
    _draft(workspace, units)
    rep = translation.put(workspace, "1-061", commit=True)
    assert any("verbatim" in e for e in rep["errors"]) and not rep["committed"]
    assert not translation.path_for(workspace, "1-061").exists()


def test_a_marker_takes_the_printed_words_by_key(workspace):
    from harness.names import key_of
    page = workspace / "tei" / "chukchi-1-061.xml"
    page.write_text(page.read_text().replace(
        f'<foreign index="1">{FORM}</foreign>',
        f'<rs ref="place:x" resp="#mz"><foreign index="1">{FORM}</foreign></rs>'))
    k = "{" + key_of(FORM, workspace) + "}"
    units = _keyed_units(workspace)
    units[1]["en"] = f"{{{{{k}|{k}}}}} — force."
    _draft(workspace, units)
    assert translation.put(workspace, "1-061", commit=True)["errors"] == []
    assert translation.load(workspace, "1-061")["units"][1]["en"] == nfd(
        f"{{{{{FORM}|{FORM}}}}} — force.")


def test_put_from_the_command_line(workspace, capsys):
    from harness.cli import main
    argv = ["translation", "put", "1-061", "--root", str(workspace)]
    assert main(argv) == 2                       # no draft
    _draft(workspace, _keyed_units(workspace))
    assert main(argv) == 0
    p = workspace / "review" / "1-061" / "translation.json"
    p.write_text(p.read_text()[:50])
    assert main([*argv, "--commit"]) == 1
    assert "not JSON" in capsys.readouterr().out


def test_a_draft_that_leaves_out_a_stored_unit_is_refused(workspace):
    """Installed, it would replace the file and the rest of the page's English with it."""
    units = _keyed_units(workspace)
    _draft(workspace, units)
    assert translation.put(workspace, "1-061", commit=True)["committed"]
    before = translation.path_for(workspace, "1-061").read_text()
    _draft(workspace, units[:1])
    rep = translation.put(workspace, "1-061", commit=True)
    assert not rep["committed"] and units[1]["src"] in " ".join(rep["errors"])
    assert translation.path_for(workspace, "1-061").read_text() == before
    assert translation.draft_path(workspace, "1-061").exists()


def test_a_note_in_another_shape_is_refused(workspace):
    """Read by nothing, and so checked by nothing."""
    for note in ("see Zoˊñɪk", {"class": "doubt"}, ["x"]):
        units = _keyed_units(workspace)
        units[0]["note"] = note
        _draft(workspace, units)
        rep = translation.put(workspace, "1-061", commit=True)
        assert not rep["committed"] and any("note" in e for e in rep["errors"])


def test_a_pass_that_only_paragraphs_is_judged_before_it_is_installed(workspace, capsys):
    from harness.cli import main
    git = ["git", "-C", str(workspace), "-c", "user.name=t", "-c", "user.email=t@t"]
    _draft(workspace, _keyed_units(workspace))
    assert translation.put(workspace, "1-061", commit=True)["committed"]
    p = translation.path_for(workspace, "1-061")
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", str(p)], check=True)
    subprocess.run([*git, "commit", "-qm", "x"], check=True)
    stored = p.read_text()
    argv = ["translation", "put", "1-061", "--commit", "--root", str(workspace)]
    for flag in ("--breaks-only", "--marks-only"):
        doc = json.loads(stored)
        doc["units"][1]["en"] += " More."
        _draft(workspace, doc["units"])
        assert main([*argv, flag, "HEAD"]) == 1
        assert "more than whitespace" in capsys.readouterr().out
        assert p.read_text() == stored and translation.draft_path(workspace, "1-061").exists()
        _draft(workspace, json.loads(stored)["units"])
        assert main([*argv, flag, "HEAD"]) == 0
    assert main([*argv, "--breaks-only", "HEAD", "--marks-only", "HEAD"]) == 2
