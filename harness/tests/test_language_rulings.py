"""Language rulings: a form's language from the store, nested apart from its glyphs.

`rulings/language` rules a form, `rulings/language_here` one occurrence of it; an entity
alias's language is the fallback. In the page's
`<foreign xml:lang resp><seg resp="#gt">…</seg></foreign>` the outer rank is the
language's and the inner the glyphs'; `validate` re-derives both. What goes into the
tables is `test_rulings_db.py`'s.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import write_captions

from harness import generate as gen
from harness import rulings, tei_html
from harness.layout import stem_for
from harness.lines import page_lines
from harness.tests.test_entities import entry
from harness.tests.test_figure_pairing import _fig_alto
from harness.tests.test_generate import lines_at, measured, ruled, stores
from harness.tests.test_lexicon_tokens import nfd

FORM = nfd("Uweˊlen")
BLOCKS = [("MainZone-P", lines_at([nfd("They came to Uweˊlen in the spring.")]))]


def _page(tmp_path: Path) -> str:
    stores(tmp_path, "1-021", BLOCKS)
    doc, _ = gen.build("1-021", tmp_path)
    return doc


def _claim(doc: str) -> tuple[str, str] | None:
    m = re.search(r'<foreign xml:lang="([^"]+)" resp="([^"]+)"><seg resp="#gt">'
                  + re.escape(FORM) + r"</seg></foreign>", doc)
    return (m.group(1), m.group(2)) if m else None


def test_an_unruled_form_stays_the_question_it_was(tmp_path):
    doc = _page(tmp_path)
    assert _claim(doc) is None
    assert re.search(r'<foreign index="\d+">' + re.escape(FORM), doc)


def test_an_alias_language_is_written_by_rule(tmp_path):
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert _claim(_page(tmp_path)) == ("ckt", "#mz")


def test_an_unratified_alias_writes_nothing(tmp_path):
    entry(tmp_path, "place:uelen", review="mz", aliases=[("Uweˊlen", "yes", "ckt")])
    assert _claim(_page(tmp_path)) is None


def test_a_proposed_ruling_is_llm_and_a_ratified_one_gt(tmp_path):
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    assert _claim(_page(tmp_path)) == ("ckt", "#llm")
    ruled(tmp_path, "language", "Uweˊlen | ckt", by="ed")
    assert _claim(_page(tmp_path)) == ("ckt", "#gt")


def test_the_table_outranks_the_alias_and_an_override_outranks_both(tmp_path):
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    ruled(tmp_path, "language", "Uweˊlen | kpy")
    assert _claim(_page(tmp_path)) == ("kpy", "#llm")
    ruled(tmp_path, "language_here", "mz_1-021_l1_1 | Uweˊlen | ypk", by="ed")
    assert _claim(_page(tmp_path)) == ("ypk", "#gt")


def test_an_override_selects_a_token_with_no_notation_mark(tmp_path):
    """1-147's dog calls `Toy` and `Q!x!` carry no mark, so the glyph test misses them.
    An override is one occurrence and may name an unmarked token on its line."""
    assert '<foreign xml:lang="mul"' not in _page(tmp_path)
    ruled(tmp_path, "language_here", "mz_1-021_l1_1 | came | mul", by="ed")
    assert ('<foreign xml:lang="mul" resp="#gt"><seg resp="#gt">came</seg>'
            '</foreign> to') in _page(tmp_path)


def test_an_override_on_another_line_applies_to_nothing(tmp_path):
    ruled(tmp_path, "language_here", "mz_1-021_l9_9 | Uweˊlen | ypk", by="ed")
    assert _claim(_page(tmp_path)) is None


def test_a_form_ruled_not_foreign_is_set_as_text(tmp_path):
    ruled(tmp_path, "language", "Uweˊlen | none")
    doc = _page(tmp_path)
    assert "<foreign" not in doc and FORM in doc


@pytest.mark.parametrize("row", [
    "Uweˊlen | xx",          # not a langs.py code
    "Uweˊlen | ckt mul",     # `mul` stands alone, translingual
    "Uweˊlen | ckt und",     # `und` stands alone
    "Uweˊlen | ckt none",    # so does `none`
    "Uweˊlen | ckt ckt",     # a code twice
])
def test_a_malformed_language_row_raises(tmp_path, row):
    with pytest.raises(rulings.Malformed):
        ruled(tmp_path, "language", row)


def test_a_form_of_no_known_status_raises(tmp_path):
    with pytest.raises(rulings.Malformed, match="maybe"):
        ruled(tmp_path, "language", "Uweˊlen | ckt", status="maybe")


# --- validate re-derives the language's rank ---------------------------------


def _errors(tmp_path: Path, doc: str) -> list[str]:
    from harness.validate import validate
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors


def _lang_errors(errs: list[str]) -> list[str]:
    return [e for e in errs if "for its language" in e or "took from the entity" in e]


def test_a_rule_language_the_store_still_backs_passes(tmp_path):
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert not _lang_errors(_errors(tmp_path, _page(tmp_path)))


def test_a_rule_language_the_store_no_longer_backs_fails(tmp_path):
    p = entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    doc = _page(tmp_path)
    p.unlink()
    assert _lang_errors(_errors(tmp_path, doc))


def test_a_gt_language_whose_ruling_was_withdrawn_fails(tmp_path):
    ruled(tmp_path, "language", "Uweˊlen | ckt", by="ed")
    doc = _page(tmp_path)
    assert not _lang_errors(_errors(tmp_path, doc))
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    assert _lang_errors(_errors(tmp_path, doc))


def test_the_generator_writes_the_glyphs_at_gt_and_the_gate_rederives_them(tmp_path):
    """`validate` re-derives the glyphs from `gt/ocr/`, so a page whose glyphs were
    edited after generation fails."""
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    doc = _page(tmp_path)
    assert (f'<foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">{FORM}</seg>'
            f"</foreign>") in doc
    assert "index=" not in doc
    assert not [e for e in _errors(tmp_path, doc) if "seg" in e or "#gt" in e]
    forged = doc.replace(FORM, nfd("Uweˊlɪn"))
    assert [e for e in _errors(tmp_path, forged) if "#gt" in e]


# --- phrases: a row of several words -------------------------------------------

PHRASE_BLOCKS = [("MainZone-P", lines_at([nfd("He keeps the Qoˊrên"),
                                          nfd("vaˊɪrg̣ɪn, the Reindeer Being; not Qoˊrên alone.")]))]


def _phrase_page(tmp_path: Path, by: str = "model:a") -> str:
    ruled(tmp_path, "language", "Qoˊrên vaˊɪrg̣ɪn | ckt", "Qoˊrên | ckt", by=by)
    stores(tmp_path, "1-021", PHRASE_BLOCKS)
    doc, _ = gen.build("1-021", tmp_path)
    return doc


def test_a_phrase_row_is_set_round_its_words_across_a_line(tmp_path):
    """The words keep their own spans inside, and a word of it standing alone is not
    the phrase."""
    doc = _phrase_page(tmp_path)
    m = re.search(r'<phr resp="#llm">(.*?)</phr>', doc, re.S)
    assert m and " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split()) \
        == nfd("Qoˊrên vaˊɪrg̣ɪn")
    assert '<foreign xml:lang="ckt" resp="#llm">' in m.group(1)
    assert doc.count("<phr ") == 1
    assert rulings.phrases(tmp_path) == {nfd("Qoˊrên vaˊɪrg̣ɪn"): ("ckt", "proposed")}
    assert not [e for e in _errors(tmp_path, doc) if "phr" in e]


def test_a_phrase_is_found_by_its_words_as_corrected(tmp_path):
    """The row says how the phrase should read, as every row does; the print stays inside."""
    stores(tmp_path, "1-021", PHRASE_BLOCKS)
    alto = tmp_path / "gt" / "ocr" / f"{stem_for('1-021', tmp_path)}.xml"
    second = page_lines(alto, tmp_path, ref="1-021")[1]["line_id"]
    ruled(tmp_path, "misprint", f"{second} | vaˊɪrg̣ɪn | vaˊɪrg̣ɪt", by="ed")
    ruled(tmp_path, "language", "Qoˊrên vaˊɪrg̣ɪt | ckt", "Qoˊrên | ckt", "vaˊɪrg̣ɪt | ckt",
          "vaˊɪrg̣ɪn | ckt", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    m, = re.findall(r'<phr resp="#gt">(.*?)</phr>', doc, re.S)
    assert m.endswith("</choice>") and nfd("vaˊɪrg̣ɪn") in m and nfd("vaˊɪrg̣ɪt") in m
    assert nfd("Being; not") in doc
    assert not [e for e in _errors(tmp_path, doc) if "phr" in e]
    assert nfd("Qoˊrên vaˊɪrg̣ɪt") not in json.dumps(
        rulings.dead(tmp_path, ["1-021"]), ensure_ascii=False)
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    shown = tei_html.render(page, text_root=tmp_path)["html"]
    assert f'data-key="{nfd("Qoˊrên vaˊɪrg̣ɪt")}"' in shown


def test_a_phrase_in_a_caption_is_not_set_and_its_row_is_live(tmp_path):
    """TEI takes no `<phr>` in a `<figDesc>`."""
    from harness.generate import captions_marked
    _page(tmp_path)
    _fig_alto(tmp_path, "1-049", [("mz_1-049_002", "GraphicZone-FigDesc", 100, 620, 500, 40)])
    write_captions(tmp_path, {"1-049|002": nfd("Fig. 1. The Qoˊrên\nvaˊɪrg̣ɪn, carved.")})
    ruled(tmp_path, "language", "Qoˊrên vaˊɪrg̣ɪn | ckt")
    said, = captions_marked("1-049", tmp_path).values()
    assert "<foreign" in said and "<phr" not in said
    assert nfd("Qoˊrên vaˊɪrg̣ɪn") not in json.dumps(
        rulings.dead(tmp_path, ["1-021"]), ensure_ascii=False)


def test_a_gt_phrase_the_table_no_longer_ratifies_fails(tmp_path):
    doc = _phrase_page(tmp_path, "ed")
    assert '<phr resp="#gt">' in doc and not [e for e in _errors(tmp_path, doc)
                                              if "phr" in e]
    ruled(tmp_path, "language", "Qoˊrên vaˊɪrg̣ɪn | ckt")
    assert [e for e in _errors(tmp_path, doc) if "<phr>" in e]


def test_a_phrase_spaced_twice_is_refused(tmp_path):
    with pytest.raises(rulings.Malformed, match="one space"):
        ruled(tmp_path, "language", "Qoˊrên  vaˊɪrg̣ɪn | ckt")


# --- the pass: pending, and a reader's batch merged ---------------------------


def pending(root) -> list[dict]:
    return rulings.words_pending(root, ["1-021"])


def test_pending_lists_an_unruled_form_with_its_line(tmp_path):
    stores(tmp_path, "1-021", BLOCKS)
    got, = pending(tmp_path)
    assert (got["form"], got["lang"]) == (FORM, "")
    occ, = got["occurrences"]
    assert occ["page"] == "chukchi-1-021" and occ["line"] == "mz_1-021_l1_1"
    assert "came to" in occ["text"]


def test_pending_asks_about_a_corrected_misprint_as_the_word_it_should_be(tmp_path):
    stores(tmp_path, "1-021", BLOCKS)
    ruled(tmp_path, "misprint", "mz_1-021_l1_1 | Uweˊlen | Uweˊlɪn", by="ed")
    assert [w["form"] for w in pending(tmp_path)] == [nfd("Uweˊlɪn")]


def test_pending_asks_about_a_corrected_word_and_not_what_is_beside_it(tmp_path):
    """A mark the correction adds, and a Russian ending after its ’, are no part of the word."""
    stores(tmp_path, "1-021", BLOCKS)
    (tmp_path / "config" / "marks.json").write_text(json.dumps(
        {"contrasts": [], "_none": "a test's", "rare_max_pct": 1.0,
         "min_types": 1, "stem_boundary": "’"}))
    keying = tmp_path / "config" / "keying.json"
    keying.write_text(json.dumps(
        json.loads(keying.read_text()) | {"prose_alphabet": {"Cyrl": "а"}}))
    ruled(tmp_path, "misprint", "mz_1-021_l1_1 | Uweˊlen | «Uweˊlɪn’а", by="ed")
    assert [w["form"] for w in pending(tmp_path)] == [nfd("Uweˊlɪn")]


def test_pending_skips_a_form_an_alias_gives_a_language(tmp_path):
    """The entry says what it is."""
    stores(tmp_path, "1-021", BLOCKS)
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert pending(tmp_path) == []


def test_pending_lists_what_the_dictionary_says_nothing_of(tmp_path):
    stores(tmp_path, "1-021", BLOCKS)
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    got, = pending(tmp_path)
    assert (got["form"], got["lang"], got["gloss"]) == (FORM, "ckt", "")
    assert "came to" in got["occurrences"][0]["text"]
    ruled(tmp_path, "dictionary", "Uweˊlen | | | a village")
    assert pending(tmp_path) == []


@pytest.mark.parametrize("said, asked", [
    ({"language": "ckt"}, False), ({"language": "kpy"}, True),
    ({"meaning": "the village"}, False), ({"meaning": "a camp"}, True),
    ({"breakdown": "uwe village"}, True)])
def test_pending_lists_a_word_a_page_says_more_of_than_its_rows(tmp_path, said, asked):
    """Later on the book gives `XY` again, with what its parts are."""
    stores(tmp_path, "1-021", BLOCKS)
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    ruled(tmp_path, "dictionary", "Uweˊlen | | | the village")
    p = tmp_path / "review/1-021/proposal.json"
    p.parent.mkdir(parents=True)
    first = min(r["index"] for r in page_lines(
        tmp_path / "gt/ocr/chukchi-1-021.xml", tmp_path) if FORM in r["text"])
    p.write_text(json.dumps({"ref": "1-021", "lines": {str(first): {
        "text": "x", **{f: {FORM: v} for f, v in said.items()}}}}), encoding="utf-8")
    got = pending(tmp_path)
    assert bool(got) is asked
    if asked:
        assert got[0]["description"] == "the village"
        assert got[0]["occurrences"][0]["said"] == said


def test_a_form_ruled_only_at_its_place_is_asked_its_meaning_there(tmp_path):
    stores(tmp_path, "1-021", BLOCKS)
    ruled(tmp_path, "language", "Uweˊlen | none")
    ruled(tmp_path, "language_here", "mz_1-021_l1_1 | came | ckt", by="ed")
    assert [(f["form"], f["lang"]) for f in pending(tmp_path)] == [("came", "ckt")]


def test_an_unglossed_phrase_is_listed_on_the_line_it_opens(tmp_path):
    """A phrase is no handle, so its words are found in order, across the line too."""
    stores(tmp_path, "1-021", PHRASE_BLOCKS)
    ruled(tmp_path, "language", "Qoˊrên vaˊɪrg̣ɪn | ckt", "Qoˊrên | ckt", "vaˊɪrg̣ɪn | ckt")
    ruled(tmp_path, "dictionary", "Qoˊrên | | x |", "vaˊɪrg̣ɪn | | y |")
    got, = pending(tmp_path)
    assert got["form"] == nfd("Qoˊrên vaˊɪrg̣ɪn")
    assert len(got["occurrences"]) == 1
    assert "He keeps the" in got["occurrences"][0]["text"]


VARIANT = nfd("Uweˊlɪn")
TWO_SPELLINGS = [("MainZone-P", lines_at([nfd("They came to Uweˊlen in the spring."),
                                          nfd("Some say Uweˊlɪn instead.")]))]


def test_a_spelling_is_asked_about_as_its_word_and_means_what_it_does(tmp_path):
    """Both spellings' lines under the word, once, each saying which it is."""
    stores(tmp_path, "1-021", TWO_SPELLINGS)
    ruled(tmp_path, "language", "Uweˊlen | ckt", "Uweˊlɪn | ckt")
    ruled(tmp_path, "dictionary", "Uweˊlen | | |", "Uweˊlɪn | Uweˊlen | |")
    got, = pending(tmp_path)
    assert got["form"] == FORM
    assert sorted(got["spellings"]) == sorted([FORM, VARIANT])
    assert {o["spelling"] for o in got["occurrences"]} == {FORM, VARIANT}
    ruled(tmp_path, "dictionary", "Uweˊlen | | in the spring |", "Uweˊlɪn | Uweˊlen | |")
    rows = rulings.dictionary(tmp_path)
    assert rulings.meaning(rows, VARIANT).form == FORM
    assert pending(tmp_path) == []


def test_only_native_forms_are_asked_their_meaning(tmp_path):
    """A form ruled `none` or a language outside the notation is a word the
    detector caught, not one the book glosses."""
    stores(tmp_path, "1-021", BLOCKS)
    for lang in ("none", "de"):
        ruled(tmp_path, "language", f"Uweˊlen | {lang}")
        assert pending(tmp_path) == []


def test_a_form_is_shown_beside_the_words_it_is_spelt_like(tmp_path):
    """By letters, marks and case dropped; a spelling stands for its word."""
    ruled(tmp_path, "dictionary", "Teˊpqän | | | spits of sand", "teˊpqan | Teˊpqän | |",
          "keˊlet | | spirits |")
    got = rulings.alike(tmp_path, [nfd("Teˊpän"), nfd("Uweˊlen")])
    assert {f: [w["form"] for w in ws] for f, ws in got.items()} == {
        nfd("Teˊpän"): [nfd("Teˊpqän")]}


def test_a_compounds_hyphen_kept_at_the_line_end_is_the_books(tmp_path):
    """Neither a spaced nor a closed join spells `entrance-room`."""
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(
        [nfd("The entrance-"), nfd("room (tɪˊʟɪ-ran) is cold.")]))])
    book = rulings._book_text(tmp_path)
    assert not rulings.unprinted("entrance-room", book)
    assert rulings.unprinted("entrance-hall", book)


# --- several languages, and undetermined --------------------------------------


def test_several_languages_are_mul_on_the_page(tmp_path):
    """TEI's `xml:lang` holds one tag; the store says which languages."""
    ruled(tmp_path, "language", "Uweˊlen | ckt  kpy")
    assert rulings.languages(tmp_path)[FORM] == ("ckt kpy", "proposed")
    assert _claim(_page(tmp_path)) == ("mul", "#llm")


def test_undetermined_is_an_answer_on_the_page(tmp_path):
    """`und` says the book does not settle it; `<foreign index>`, that nobody looked."""
    ruled(tmp_path, "language", "Uweˊlen | und")
    assert _claim(_page(tmp_path)) == ("und", "#llm")


def test_translingual_is_mul_written_in_the_row(tmp_path):
    """A form no one language owns, as the dog-driving calls of 1-147, is `mul` in the
    row itself."""
    ruled(tmp_path, "language", "Uweˊlen | mul", by="ed")
    assert rulings.languages(tmp_path)[FORM] == ("mul", "ratified")
    doc = _page(tmp_path)
    assert _claim(doc) == ("mul", "#gt")
    assert not _lang_errors(_errors(tmp_path, doc))


def test_a_ratified_mul_is_backed_by_its_codes(tmp_path):
    ruled(tmp_path, "language", "Uweˊlen | ckt kpy", by="ed")
    doc = _page(tmp_path)
    assert _claim(doc) == ("mul", "#gt")
    assert not _lang_errors(_errors(tmp_path, doc))


# --- a note must quote the book -----------------------------------------------


BOOK = (rulings._norm("They came to Uweˊlen in the spring. (Eskimo, Iqaˊluwhak) and the word."),
        rulings._norm("They came to Uweˊlen in the spring. (Eskimo, Iqaˊluwhak) and the word."))


@pytest.mark.parametrize("note,form,ok", [
    ('"They came to Uweˊlen"', "Uweˊlen", True),
    ('"they came to uweˊlen"', "Uweˊlen", True),            # case is not a misquote
    ('"came to … the spring"', "Uweˊlen", True),            # an ellipsis elides
    ('"(Eskimo, Iqaˊluwhak)"', "Iqaˊluwhak", True),          # two words, holding the form
    ('"Eskimo, Iqaˊluwhak"', "Uweˊlen", False),              # two words, not the form
    ("Chukchee term in a Chukchee chapter", "Uweˊlen", False),  # quotes nothing
    ('"the Koryak call it"', "Uweˊlen", False),              # not the book's words
    ('"came to … the autumn"', "Uweˊlen", False),           # every piece must be
])
def test_a_note_must_quote_what_the_book_prints(note, form, ok):
    assert rulings.unquoted(nfd(note), nfd(form), BOOK) is (not ok)


def test_a_quote_many_rows_share_is_the_coordinators_to_see():
    rows = [{"form": f, "note": nfd('"They came to Uweˊlen"')} for f in "BDFGH"]
    assert rulings.shared_quotes(rows) == [
        {"quote": rulings._norm("They came to Uweˊlen"), "rows": 5}]
    assert rulings.shared_quotes(rows[:3]) == []


def test_a_quote_across_a_line_break_keeps_pendings_marker():
    """`pending` joins lines with ` / `; a quote that copies it is the book's."""
    assert rulings.unquoted(nfd('"They came to / Uweˊlen in the spring"'),
                            nfd("Uweˊlen"), BOOK) is False


def test_a_non_tier1_language_is_a_plain_foreign(tmp_path):
    """German or Russian has no Tier-1 glyphs to rank, so no inner `<seg>`."""
    ruled(tmp_path, "language", "Uweˊlen | de")
    doc = _page(tmp_path)
    assert f'<foreign xml:lang="de" resp="#llm">{FORM}</foreign>' in doc
    assert "<seg" not in doc


# --- the coordinator's nets ------------------------------------------------------


def test_the_key_sorts_leave_out_the_spirant_series(tmp_path):
    import json
    p = tmp_path / "edition" / "alphabet.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"sorts": [{"sort": s} for s in ("x", "g", "b'")]}),
                 encoding="utf-8")
    assert rulings.key_sorts(tmp_path) == ["x", "g"]


@pytest.mark.parametrize("form,hits", [
    ("Kīˊxmi", ["x"]),
    ("g̣ɪˊrg̣ɪr", []),                   # g̣ is not g: a combining mark follows
    ("naˊrgɪn-mñêˊɪrg̣ɪn", ["g"]),       # one plain g beside the dotted ones
])
def test_a_sort_matches_only_without_a_mark_after_it(form, hits):
    assert rulings.sorts_in(nfd(form), ["x", "g"]) == hits


def test_the_census_counts_forms_by_ruled_language():
    """A form in several languages counts on each side; `und` and `none` on neither."""
    forms = {nfd("Kīˊxmi"): {"ypk"}, nfd("naˊrgɪn"): {"ckt"},
             nfd("gaˊx"): {"ckt", "kpy"}, nfd("xaˊx"): {"und"}}
    assert rulings.sort_census(forms, ["x", "g"]) == {
        "x": {"ckt": 1, "other": 2}, "g": {"ckt": 2, "other": 1}}


def test_the_peoples_net_names_every_language_but_the_chukchee(tmp_path):
    pat = rulings._peoples()
    assert pat.search("among the Koryak") and pat.search("the Chuvantzy say")
    assert pat.search("the book's Kamchadal") and not pat.search("the Chukchee say")
    stores(tmp_path, "1-021", [("MainZone-P", lines_at([nfd("The Koryak say Uweˊlen.")]))])
    (tmp_path / "edition").mkdir(exist_ok=True)
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    got = rulings.audit(tmp_path, [{"form": FORM, "lang": "ckt", "note": ""}])
    assert got["beside_another_people"] == [{"form": FORM, "names": "Koryak", "contexts": 1}]


# ------------------------------------------------------------ what still applies

def _dead(tmp_path: Path) -> dict:
    r = rulings.dead(tmp_path, ["1-021"])
    return {(d["kind"], d["key"]): d["cost"] for d in r["dead"]} | {"ok": r["ok"]}


def test_a_ruling_the_generator_reached_is_live(tmp_path):
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(
        [nfd("They came to Uweˊlen to-"), "day in the spring."]))])
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    ruled(tmp_path, "language_here", "mz_1-021_l1_1 | Uweˊlen | ypk", by="ed")
    ruled(tmp_path, "hyphen", "to-day | keep")
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["dead"] == [] and r["ok"]
    assert r["summary"]["language_here"] == "1/1 live"


def test_a_full_build_lists_the_dead_rulings_and_a_partial_one_does_not(tmp_path, capsys):
    """Every page was just built, so the build knows. One page is no evidence about a word
    on another, nor is a run with a page it could not build. The exit stays the build's."""
    from harness.cli import main
    stores(tmp_path, "1-021", BLOCKS)
    measured(tmp_path, "1-021")
    ruled(tmp_path, "language", "Uweˊlen | ckt", "Qoˊla | ckt")
    ruled(tmp_path, "language_here", "mz_1-021_l1_9 | Uweˊlen | ypk", by="ed")
    root = ["--root", str(tmp_path)]
    assert main(["tei", "generate", "--all", *root]) == 0
    said = nfd(capsys.readouterr().out)
    assert "# dead" in said and nfd("Qoˊla") in said and "mz_1-021_l1_9" in said
    assert main(["tei", "generate", "1-021", *root]) == 0
    assert "# dead" not in capsys.readouterr().out
    stores(tmp_path, "1-022", BLOCKS)
    next((tmp_path / "gt" / "zones").glob("*1-022.xml")).unlink()
    assert main(["tei", "generate", "--all", *root]) == 1
    got = capsys.readouterr()
    assert "# dead" not in got.out and "rulings not checked" in got.err


def test_a_dead_row_is_listed_and_only_a_dead_place_gates(tmp_path):
    """A dead form, hyphen or note row asks its question again; one on a place falls
    through to the form's row, the answer it was written to correct."""
    stores(tmp_path, "1-021", BLOCKS)
    ruled(tmp_path, "language", "Uweˊlen | ckt", "Qoˊla | ckt")
    ruled(tmp_path, "hyphen", "light-gray | keep")
    ruled(tmp_path, "note_runover", "mz_1-021_l1_1 | ")
    assert _dead(tmp_path) == {("language", nfd("Qoˊla")): "report",
                               ("hyphen", "light-gray"): "report",
                               ("note_runover", "1-021 mz_1-021_l1_1"): "report", "ok": True}
    ruled(tmp_path, "language_here", "mz_1-021_l1_9 | Uweˊlen | ypk", by="ed")
    got = _dead(tmp_path)
    assert got[("language_here", nfd("mz_1-021_l1_9 Uweˊlen"))] == "error"
    assert got["ok"] is False
