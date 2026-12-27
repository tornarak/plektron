"""Language rulings: a form's language from the store, nested apart from its glyphs.

`rulings/languages/` rules a form (`forms.md`) or one occurrence of it
(`overrides.md`); an entity alias's language is the fallback. In the page's
`<foreign xml:lang resp><seg resp="#gt">…</seg></foreign>` the outer rank is the
language's and the inner the glyphs'; `validate` re-derives both.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.names import keyed
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd

FORM = nfd("Uweˊlen")
BLOCKS = [("MainZone-P", lines_at([nfd("They came to Uweˊlen in the spring.")]))]


def _table(tmp_path: Path, name: str, header: str, rows: list[str]) -> None:
    d = tmp_path / rulings.LANG_DIR
    d.mkdir(parents=True, exist_ok=True)
    cols = header.count("|") - 1
    (d / name).write_text(header + "\n|" + "---|" * cols + "\n"
                          + "\n".join(nfd(r) for r in rows) + "\n", encoding="utf-8")


FORMS = "| form | lang | by | note |"
OVER = "| page | line | form | lang | by | note |"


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
    entry(tmp_path, "place:uelen", status="proposed", aliases=[("Uweˊlen", "yes", "ckt")])
    assert _claim(_page(tmp_path)) is None


def test_a_proposed_ruling_is_llm_and_a_ratified_one_gt(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | llm | |"])
    assert _claim(_page(tmp_path)) == ("ckt", "#llm")
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | ed | |"])
    assert _claim(_page(tmp_path)) == ("ckt", "#gt")


def test_the_table_outranks_the_alias_and_an_override_outranks_both(tmp_path):
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | kpy | llm | |"])
    assert _claim(_page(tmp_path)) == ("kpy", "#llm")
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_1 | Uweˊlen | ypk | ed | |"])
    assert _claim(_page(tmp_path)) == ("ypk", "#gt")


def test_an_override_selects_a_token_with_no_notation_mark(tmp_path):
    """1-147's dog calls `Toy` and `Q!x!` carry no mark, so the glyph test misses them.
    An override is one occurrence and may name an unmarked token on its line."""
    assert '<foreign xml:lang="mul"' not in _page(tmp_path)
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_1 | came | mul | ed | |"])
    assert ('<foreign xml:lang="mul" resp="#gt"><seg resp="#gt">came</seg>'
            '</foreign> to') in _page(tmp_path)


def test_another_texts_override_is_not_this_texts_dead_row(tmp_path):
    """The overrides table is the workspace's, with book-qualified pages; a text's
    `tei rulings` judges its own rows only."""
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-materials-1-370 | l1_1 | Uweˊlen | ckt | ed | |"])
    _page(tmp_path)
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["summary"]["override"] == "0/0 live" and r["ok"]


def test_an_override_on_another_line_applies_to_nothing(tmp_path):
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l9_9 | Uweˊlen | ypk | ed | |"])
    assert _claim(_page(tmp_path)) is None


def test_a_form_ruled_not_foreign_is_set_as_text(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | none | llm | |"])
    doc = _page(tmp_path)
    assert "<foreign" not in doc and FORM in doc


@pytest.mark.parametrize("row", [
    "| Uweˊlen | xx | llm | |",          # not a langs.py code
    "| Uweˊlen | ckt | maybe | |",             # not whose: llm or ed
    "| Uweˊlen | ckt | llm |",            # a cell short
    "| Uweˊlen | ckt mul | llm | |",      # `mul` stands alone, translingual
    "| Uweˊlen | ckt und | llm | |",      # `und` stands alone
    "| Uweˊlen | ckt none | llm | |",     # so does `none`
    "| Uweˊlen | ckt ckt | llm | |",      # a code twice
])
def test_a_malformed_language_row_raises(tmp_path, row):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, [row])
    with pytest.raises(rulings.Malformed):
        rulings.languages(tmp_path)


def test_a_form_ruled_twice_raises(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS,
           ["| Uweˊlen | ckt | llm | |", "| Uweˊlen | kpy | llm | |"])
    with pytest.raises(rulings.Malformed, match="ruled twice"):
        rulings.languages(tmp_path)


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
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | ed | |"])
    doc = _page(tmp_path)
    assert not _lang_errors(_errors(tmp_path, doc))
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | llm | |"])
    assert _lang_errors(_errors(tmp_path, doc))


def test_the_generator_writes_the_glyphs_at_gt_and_the_gate_rederives_them(tmp_path):
    """`validate` re-derives the glyphs from `gt/ocr/`, so a page whose glyphs were
    edited after generation fails."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | llm | |"])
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


def _phrase_page(tmp_path: Path, status: str = "llm") -> str:
    _table(tmp_path, rulings.LANG_FORMS, FORMS,
           [f"| Qoˊrên vaˊɪrg̣ɪn | ckt | {status} | |", "| Qoˊrên | ckt | llm | |"])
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


def test_a_gt_phrase_the_table_no_longer_ratifies_fails(tmp_path):
    doc = _phrase_page(tmp_path, "ed")
    assert '<phr resp="#gt">' in doc and not [e for e in _errors(tmp_path, doc)
                                              if "phr" in e]
    _table(tmp_path, rulings.LANG_FORMS, FORMS,
           ["| Qoˊrên vaˊɪrg̣ɪn | ckt | llm | |"])
    assert [e for e in _errors(tmp_path, doc) if "<phr>" in e]


def test_a_phrase_spaced_twice_is_refused(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Qoˊrên  vaˊɪrg̣ɪn | ckt | llm | |"])
    with pytest.raises(rulings.Malformed, match="one space"):
        rulings.languages(tmp_path)


# --- the pass: pending, and a reader's batch merged ---------------------------


def _batch(tmp_path: Path, forms: list[str], overrides: list[str] = (),
           head: str = FORMS) -> Path:
    """A reader's file: rows given here as printed, and written as a reader writes them,
    each form by its key."""
    p = tmp_path / "batch-01.md"
    cols = head.count("|") - 1
    forms = [keyed(r, tmp_path) for r in forms]
    overrides = [keyed(r, tmp_path) for r in overrides]
    text = head + "\n|" + "---|" * cols + "\n" + "\n".join(nfd(r) for r in forms) + "\n"
    if overrides:
        text += "\n" + OVER + "\n|---|---|---|---|---|---|\n" + \
            "\n".join(nfd(r) for r in overrides) + "\n"
    p.write_text(text, encoding="utf-8")
    return p


def test_pending_lists_an_unruled_form_with_its_line(tmp_path):
    stores(tmp_path, "1-021", BLOCKS)
    got = rulings.language_pending(tmp_path, ["1-021"])
    assert [f["form"] for f in got] == [FORM]
    occ = got[0]["occurrences"][0]
    assert occ["page"] == "chukchi-1-021" and occ["line"] == "l1_1"
    assert "came to" in occ["text"]


def test_pending_skips_a_ruled_form_and_an_alias_language(tmp_path):
    stores(tmp_path, "1-021", BLOCKS)
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | llm | |"])
    assert rulings.language_pending(tmp_path, ["1-021"]) == []
    (tmp_path / rulings.LANG_DIR / rulings.LANG_FORMS).unlink()
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert rulings.language_pending(tmp_path, ["1-021"]) == []


#: A note the stubbed book text below backs.
QUOTED = '"They came to Uweˊlen"'


@pytest.fixture
def book(tmp_path, monkeypatch):
    """The book a batch names its forms in, on one line; and what a note must quote,
    stubbed to a few words of it."""
    stores(tmp_path, "1-021", [("MainZone-P", lines_at([nfd(
        "They came to Uweˊlen in the spring. (Eskimo, Iqaˊluwhak) Keˊlet Uweˊlɪn")]))])
    monkeypatch.setattr(rulings, "_book_text", lambda root: BOOK)


GLOSSED_OVER = "| page | line | form | lang | by | gloss | gloss-note | note |"


def test_an_override_may_gloss_a_form_no_form_row_may_name(tmp_path, book):
    """`Ho` is a dog-driving call on 1-147 and English everywhere else, so only its
    occurrences are ruled. A batch's six-column override joins the store's eight."""
    _table(tmp_path, rulings.LANG_OVERRIDES, GLOSSED_OVER,
           ["| chukchi-1-147 | l20 | Ho | mul | ed | Go ahead! | interjection |  |"])
    assert rulings.language_overrides(tmp_path) == {
        ("chukchi-1-147", "l20", "Ho"): ("mul", "ratified")}
    g = rulings.override_glosses(tmp_path)["Ho"]
    assert (g.gloss, g.gloss_note) == ("Go ahead!", "interjection")
    b = _batch(tmp_path, [], [f"| chukchi-1-021 | l1_1 | Keˊlet | ckt | llm | {QUOTED} |"])
    assert rulings.merge_language_batches(tmp_path, [b], commit=True)["errors"] == []
    assert len(rulings.language_overrides(tmp_path)) == 2


def test_a_batch_merges_at_proposed(tmp_path, book):
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | llm | {QUOTED} |"],
               [f"| chukchi-1-021 | l1_1 | Keˊlet | ckt | llm | {QUOTED} |"])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert (rep["forms"], rep["overrides"], rep["errors"]) == (1, 1, [])
    assert rulings.languages(tmp_path) == {FORM: ("ckt", "proposed")}
    assert len(rulings.language_overrides(tmp_path)) == 1


@pytest.mark.parametrize("row,why", [
    (f"| Uweˊlen | ckt | ed | {QUOTED} |", "only the editor writes"),
    (f"| Uweˊlen | xx | llm | {QUOTED} |", "langs.py code"),
    ("| Uweˊlen | ckt | llm | a Chukchee village |", "quotes nothing"),
])
def test_a_bad_batch_is_refused_whole(tmp_path, book, row, why):
    b = _batch(tmp_path, [f"| Keˊlet | ckt | llm | {QUOTED} |", row])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any(why in e for e in rep["errors"]) and not rep["committed"]
    assert rulings.languages(tmp_path) == {}


def test_a_store_holding_only_its_prose_takes_a_header_and_full_rows(tmp_path, book):
    """`forms.md` and `overrides.md` with a prose head and no table."""
    d = rulings.lang_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    for name in (rulings.LANG_FORMS, rulings.LANG_OVERRIDES):
        (d / name).write_text("# Languages\n\nProse, and no table yet.\n", encoding="utf-8")
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | llm | {QUOTED} |"],
               [f"| chukchi-1-021 | l1_1 | Keˊlet | ckt | llm | {QUOTED} |"])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert rep["errors"] == [] and rep["committed"]
    assert rulings.languages(tmp_path) == {FORM: ("ckt", "proposed")}
    assert len(rulings.language_overrides(tmp_path)) == 1
    assert "Prose, and no table yet." in (d / rulings.LANG_FORMS).read_text(encoding="utf-8")


def test_a_form_already_ruled_is_refused(tmp_path, book):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | llm | |"])
    b = _batch(tmp_path, [f"| Uweˊlen | kpy | llm | {QUOTED} |"])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("already ruled" in e for e in rep["errors"])
    assert rulings.languages(tmp_path) == {FORM: ("ckt", "proposed")}


# --- the gloss column ---------------------------------------------------------

GLOSSED = "| form | lang | by | gloss | note |"


def test_the_gloss_column_is_optional_and_its_header_says_so(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, GLOSSED,
           [f"| Uweˊlen | ckt | llm | in the spring | {QUOTED} |"])
    assert rulings.languages(tmp_path) == {FORM: ("ckt", "proposed")}


def test_a_forms_header_of_neither_shape_is_refused(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, "| form | lang | by | note | gloss |",
           [f"| Uweˊlen | ckt | llm | {QUOTED} | in the spring |"])
    with pytest.raises(rulings.Malformed, match="header"):
        rulings.languages(tmp_path)


def test_a_batch_gloss_lands_in_the_column(tmp_path, book):
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | llm | in the spring | {QUOTED} |"],
               head=GLOSSED)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert rep["errors"] == [] and rep["committed"]
    text = (tmp_path / rulings.LANG_DIR / rulings.LANG_FORMS).read_text(encoding="utf-8")
    assert nfd(f"| Uweˊlen | ckt | llm |  | in the spring |  | {QUOTED} |") in text


def test_a_gloss_the_book_does_not_print_is_refused(tmp_path, book):
    """The column holds the page's words; the reader's own go in the note."""
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | llm | a coastal village | {QUOTED} |"],
               head=GLOSSED)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("not the book's words" in e for e in rep["errors"])
    assert not rep["committed"] and rulings.languages(tmp_path) == {}


FULL = "| form | lang | by | gloss | gloss-note | note |"
GLOSS_BATCH = "| form | gloss | gloss-note | note |"


def _store(tmp_path, status="llm", note=QUOTED + "; in a list of villages"):
    _table(tmp_path, rulings.LANG_FORMS, FULL,
           [f"| Uweˊlen | ckt | {status} |  |  | {note} |"])


def _row(tmp_path):
    return rulings.form_rows(tmp_path)[FORM]


def test_a_gloss_batch_fills_a_ruled_row_and_leaves_its_language(tmp_path, book):
    _store(tmp_path)
    b = _batch(tmp_path, [f"| Uweˊlen | in the spring | a village on the coast | {QUOTED} |"],
               head=GLOSS_BATCH)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert rep["errors"] == [] and rep["glossed"] == 1
    r = _row(tmp_path)
    assert (r.lang, r.status) == ("ckt", "proposed")
    assert (r.gloss, r.gloss_note, r.note) == (
        "in the spring", "a village on the coast", nfd(QUOTED))
    assert rulings.glossed(r)


def test_gloss_pieces_the_page_gives_apart_are_each_checked(tmp_path, book):
    """As in `iron file … “metal whetting-stone”`, where the page sets the form
    between the two."""
    assert not rulings.unprinted(nfd("They came … in the spring"), BOOK)
    assert rulings.unprinted(nfd("They came … in the autumn"), BOOK)
    # The worklist's line marker is not the book's.
    assert rulings.unprinted(nfd("They came / to Uweˊlen"), BOOK)


def test_a_blank_gloss_batch_cell_keeps_the_stored_one(tmp_path, book):
    _store(tmp_path)
    b = _batch(tmp_path, ["| Uweˊlen |  | a village on the coast |  |"], head=GLOSS_BATCH)
    assert rulings.merge_language_batches(tmp_path, [b], commit=True)["errors"] == []
    r = _row(tmp_path)
    assert r.gloss == "" and r.note == nfd(QUOTED + "; in a list of villages")


@pytest.mark.parametrize("cells,why", [
    ("| Keˊlet | in the spring |  |  |", "not ruled"),
    ("| Uweˊlen |  |  |  |", "says nothing"),
    ("| Uweˊlen | a coastal village |  |  |", "not the book's words"),
    ("| Uweˊlen |  | a village | in a list of villages |", "drops a quote"),
])
def test_a_bad_gloss_row_is_refused_whole(tmp_path, book, cells, why):
    _store(tmp_path)
    b = _batch(tmp_path, [cells], head=GLOSS_BATCH)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any(why in e for e in rep["errors"]) and not rep["committed"]
    assert not rulings.glossed(_row(tmp_path))


def test_a_ratified_rows_note_is_not_rewritten(tmp_path, book):
    """Its gloss may be filled: a gloss is `#llm` whatever the row says."""
    _store(tmp_path, status="ed")
    b = _batch(tmp_path, [f"| Uweˊlen |  | a village | {QUOTED} |"], head=GLOSS_BATCH)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("so is its note" in e for e in rep["errors"])
    b = _batch(tmp_path, ["| Uweˊlen |  | a village |  |"], head=GLOSS_BATCH)
    assert rulings.merge_language_batches(tmp_path, [b], commit=True)["errors"] == []
    assert _row(tmp_path).gloss_note == "a village"


def test_gloss_pending_lists_a_ruled_unglossed_form_until_it_is_glossed(tmp_path, book):
    stores(tmp_path, "1-021", BLOCKS)
    _store(tmp_path)
    got = rulings.gloss_pending(tmp_path, ["1-021"])
    assert [f["form"] for f in got] == [FORM] and got[0]["lang"] == "ckt"
    assert "came to" in got[0]["occurrences"][0]["text"]
    b = _batch(tmp_path, ["| Uweˊlen |  | a village |  |"], head=GLOSS_BATCH)
    rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert rulings.gloss_pending(tmp_path, ["1-021"]) == []


def test_gloss_pending_lists_an_unglossed_phrase_on_the_line_it_opens(tmp_path, book):
    """A phrase is no handle, so its words are found in order, across the line too."""
    stores(tmp_path, "1-021", PHRASE_BLOCKS)
    _table(tmp_path, rulings.LANG_FORMS,
           "| form | lang | by | word | gloss | gloss-note | note |",
           ["| Qoˊrên vaˊɪrg̣ɪn | ckt | llm |  |  |  |  |",
            "| Qoˊrên | ckt | llm |  | x |  |  |"])
    got = rulings.gloss_pending(tmp_path, ["1-021"])
    assert [w["form"] for w in got] == [nfd("Qoˊrên vaˊɪrg̣ɪn")]
    assert len(got[0]["occurrences"]) == 1
    assert "He keeps the" in got[0]["occurrences"][0]["text"]
    b = _batch(tmp_path, ["| Qoˊrên vaˊɪrg̣ɪn |  | the Reindeer Being |  |"],
               head=GLOSS_BATCH)
    assert rulings.merge_language_batches(tmp_path, [b], commit=True)["errors"] == []
    assert rulings.gloss_pending(tmp_path, ["1-021"]) == []


WORDED = "| form | lang | by | word | gloss | gloss-note | note |"
WORD_BATCH = "| form | word | gloss | gloss-note | note |"
VARIANT = nfd("Uweˊlɪn")
TWO_SPELLINGS = [("MainZone-P", lines_at([nfd("They came to Uweˊlen in the spring."),
                                          nfd("Some say Uweˊlɪn instead.")]))]


def _two(tmp_path, variant_word="", head_gloss=""):
    _table(tmp_path, rulings.LANG_FORMS, WORDED, [
        f"| Uweˊlen | ckt | llm |  | {head_gloss} |  | {QUOTED} |",
        f"| Uweˊlɪn | ckt | llm | {variant_word} |  |  | {QUOTED} |"])


def test_a_variant_is_asked_about_as_its_word(tmp_path):
    """Both spellings' lines under the headword, once, each saying which it is."""
    stores(tmp_path, "1-021", TWO_SPELLINGS)
    _two(tmp_path, variant_word="Uweˊlen")
    got = rulings.gloss_pending(tmp_path, ["1-021"])
    assert [w["form"] for w in got] == [FORM]
    assert sorted(w for w in got[0]["spellings"]) == sorted([FORM, VARIANT])
    assert {o["spelling"] for o in got[0]["occurrences"]} == {FORM, VARIANT}


def test_a_variant_is_glossed_by_its_words_gloss(tmp_path):
    stores(tmp_path, "1-021", TWO_SPELLINGS)
    _two(tmp_path, variant_word="Uweˊlen", head_gloss="in the spring")
    rows = rulings.form_rows(tmp_path)
    assert rulings.glossed(rows[VARIANT], rows) and not rulings.glossed(rows[VARIANT])
    assert rulings.gloss_pending(tmp_path, ["1-021"]) == []


def test_a_gloss_batch_names_a_spellings_word(tmp_path, book):
    _two(tmp_path)
    b = _batch(tmp_path, ["| Uweˊlɪn | Uweˊlen |  |  |  |"], head=WORD_BATCH)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert rep["errors"] == [] and rulings.form_rows(tmp_path)[VARIANT].word == FORM


@pytest.mark.parametrize("cells,why", [
    ("| Uweˊlɪn | Uweˊlɪn |  |  |  |", "is itself"),
    ("| Uweˊlɪn | Keˊlet |  |  |  |", "no row of"),
])
def test_a_word_must_be_a_headword_the_table_holds(tmp_path, book, cells, why):
    _two(tmp_path)
    b = _batch(tmp_path, [cells], head=WORD_BATCH)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any(why in e for e in rep["errors"]) and not rep["committed"]


def test_words_do_not_chain(tmp_path, book):
    """A spelling is one step from its headword."""
    _two(tmp_path, variant_word="Uweˊlen")
    b = _batch(tmp_path, ["| Uweˊlen | Uweˊlɪn |  |  |  |"], head=WORD_BATCH)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("itself a spelling" in e or "is the word of" in e for e in rep["errors"])


def test_gloss_pending_asks_only_about_native_forms(tmp_path):
    """A form ruled `none` or a language outside the notation is a word the
    detector caught, not one the book glosses."""
    stores(tmp_path, "1-021", BLOCKS)
    _store(tmp_path)
    assert [f["form"] for f in rulings.gloss_pending(tmp_path, ["1-021"])] == [FORM]
    for lang in ("none", "de"):
        _table(tmp_path, rulings.LANG_FORMS, FULL,
               [f"| Uweˊlen | {lang} | llm |  |  | {QUOTED} |"])
        assert rulings.gloss_pending(tmp_path, ["1-021"]) == []


def test_a_compounds_hyphen_kept_at_the_line_end_is_the_books(tmp_path):
    """Neither a spaced nor a closed join spells `entrance-room`."""
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(
        [nfd("The entrance-"), nfd("room (tɪˊʟɪ-ran) is cold.")]))])
    book = rulings._book_text(tmp_path)
    assert not rulings.unprinted("entrance-room", book)
    assert rulings.unprinted("entrance-hall", book)


def test_a_gloss_has_nowhere_to_go_in_a_store_without_the_column(tmp_path, book):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Keˊlet | ckt | llm | |"])
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | llm | in the spring | {QUOTED} |"],
               head=GLOSSED)
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("lacks a column" in e for e in rep["errors"]) and not rep["committed"]
    assert FORM not in rulings.languages(tmp_path)


# --- several languages, and undetermined --------------------------------------


def test_several_languages_are_mul_on_the_page(tmp_path):
    """TEI's `xml:lang` holds one tag; the store says which languages."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt  kpy | llm | |"])
    assert rulings.languages(tmp_path)[FORM] == ("ckt kpy", "proposed")
    assert _claim(_page(tmp_path)) == ("mul", "#llm")


def test_undetermined_is_an_answer_on_the_page(tmp_path):
    """`und` says the book does not settle it; `<foreign index>`, that nobody looked."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | und | llm | |"])
    assert _claim(_page(tmp_path)) == ("und", "#llm")


def test_translingual_is_mul_written_in_the_row(tmp_path):
    """A form no one language owns, as the dog-driving calls of 1-147, is `mul` in the
    row itself."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | mul | ed | |"])
    assert rulings.languages(tmp_path)[FORM] == ("mul", "ratified")
    doc = _page(tmp_path)
    assert _claim(doc) == ("mul", "#gt")
    assert not _lang_errors(_errors(tmp_path, doc))


def test_a_ratified_mul_is_backed_by_its_codes(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt kpy | ed | |"])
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


@pytest.mark.parametrize("row, why", [
    ("| Uweˊlen | ckt | llm | {} |", "write {Uwe'len}"),
    ("| Uwe'lon | ckt | llm | {} |", "no word"),
    ("| Uwe'len | ckt | llm | {} said of Uweˊlen |", "write {Uwe'len}")])
def test_a_batch_that_types_a_form_is_refused_with_its_key(tmp_path, book, row, why):
    b = _batch(tmp_path, ["| Keˊlet | ckt | llm | " + QUOTED + " |"])
    b.write_text(b.read_text() + nfd(row.format(keyed(QUOTED, tmp_path))) + "\n")
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any(why in e for e in rep["errors"]) and not rep["committed"]
    assert rulings.languages(tmp_path) == {}


def test_an_override_names_a_form_on_its_own_line(tmp_path, book):
    stores(tmp_path, "1-022", [("MainZone-P", lines_at(["Nobody was there."]))])
    b = _batch(tmp_path, [], [f"| chukchi-1-022 | l1_1 | Keˊlet | ckt | llm | {QUOTED} |"])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("not on 1-022 l1_1" in e for e in rep["errors"]) and not rep["committed"]


def test_the_nets_read_the_same_forms_the_merge_does(tmp_path, book):
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | llm | {QUOTED} |"])
    assert [f for f, _, _ in rulings._batch_lang_rows(tmp_path, b)] == [FORM]


@pytest.mark.parametrize("name", ["bogoras-chukchi", "bogoras-materials"])
def test_every_stored_row_comes_through_a_batch_byte_for_byte(tmp_path, name):
    """The rows the store holds, written as a reader now writes them."""
    from harness import names
    root = Path(__file__).resolve().parents[2] / "jesup" / name
    known = names._vocabulary(root)
    rows = [r for r in rulings.form_rows(root).values()
            if names.key_of(r.form, root) in known]
    assert len(rows) > 500
    head = "| " + " | ".join(rulings._FULL) + " |"
    want = [rulings._form_line(r, rulings._FULL) for r in rows]
    p = tmp_path / "batch-01.md"
    p.write_text("\n".join([head, "|" + "---|" * len(rulings._FULL),
                            *(keyed(w, root) for w in want)]) + "\n")
    tables, errors = rulings._named_tables(root, p)
    got = [ln for t in tables for ln in t.splitlines()[2:]]
    lost = len(want) - len(got)
    assert len(set(got) - set(want)) == 0
    assert lost <= len(want) // 20, (lost, len(want), errors[:8])


def test_shared_quotes_are_the_coordinators_not_the_merges(tmp_path, monkeypatch):
    """Left out of the merge's report, where readers take a shared quote for a fault
    and cut it from rows it decides."""
    monkeypatch.setattr(rulings, "_book_text", lambda root: BOOK)
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(
        [nfd("They came to Uweˊlen Baˊ Daˊ Faˊ Gaˊ Haˊ")]))])
    rows = [f'| {c}aˊ | ckt | llm | "They came to Uweˊlen" |' for c in "BDFGH"]
    b = _batch(tmp_path, rows)
    rep = rulings.merge_language_batches(tmp_path, [b])
    assert rep["errors"] == [] and "shared_quotes" not in rep
    assert rulings.shared_quotes(tmp_path, [b]) == [
        {"quote": rulings._norm("They came to Uweˊlen"), "rows": 5}]


def test_a_quote_across_a_line_break_keeps_pendings_marker():
    """`pending` joins lines with ` / `; a quote that copies it is the book's."""
    assert rulings.unquoted(nfd('"They came to / Uweˊlen in the spring"'),
                            nfd("Uweˊlen"), BOOK) is False


def test_a_non_tier1_language_is_a_plain_foreign(tmp_path):
    """German or Russian has no Tier-1 glyphs to rank, so no inner `<seg>`."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | de | llm | |"])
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


def test_the_peoples_net_names_every_language_but_the_chukchee():
    pat = rulings._peoples()
    assert pat.search("among the Koryak") and pat.search("the Chuvantzy say")
    assert pat.search("the book's Kamchadal") and not pat.search("the Chukchee say")


# ------------------------------------------------------------ what still applies

def _rulings_file(tmp_path: Path, name: str, header: str, rows: list[str]) -> None:
    d = tmp_path / rulings.DIR
    d.mkdir(parents=True, exist_ok=True)
    cols = header.count("|") - 1
    (d / name).write_text(header + "\n|" + "---|" * cols + "\n" + "\n".join(rows) + "\n",
                          encoding="utf-8")


def _dead(tmp_path: Path) -> dict:
    r = rulings.dead(tmp_path, ["1-021"])
    return {(d["kind"], d["key"]): d["cost"] for d in r["dead"]} | {"ok": r["ok"]}


def test_a_ruling_the_generator_reached_is_live(tmp_path):
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(
        [nfd("They came to Uweˊlen to-"), "day in the spring."]))])
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | llm | |"])
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_1 | Uweˊlen | ypk | ed | |"])
    _rulings_file(tmp_path, rulings.HYPHENS, "| token | ruling | note |",
                  ["| to-day | keep | |"])
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["dead"] == [] and r["ok"]
    assert r["summary"]["override"] == "1/1 live"


def test_a_dead_row_is_listed_and_only_a_dead_override_gates(tmp_path):
    """A dead form, hyphen or note row asks its question again; a dead override falls
    through to the form table, the answer it was written to correct."""
    stores(tmp_path, "1-021", BLOCKS)
    _table(tmp_path, rulings.LANG_FORMS, FORMS,
           ["| Uweˊlen | ckt | llm | |", "| Qoˊla | ckt | llm | |"])
    _rulings_file(tmp_path, rulings.HYPHENS, "| token | ruling | note |",
                  ["| light-gray | keep | |"])
    _rulings_file(tmp_path, rulings.NOTES, "| ref | line | ruling | note |",
                  ["| 1-021 | l1_1 | continues | |"])
    assert _dead(tmp_path) == {("form", nfd("Qoˊla")): "report",
                               ("hyphen", "light-gray"): "report",
                               ("note", "1-021 l1_1"): "report", "ok": True}
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_9 | Uweˊlen | ypk | ed | |"])
    got = _dead(tmp_path)
    assert got[("override", nfd("chukchi-1-021 l1_9 Uweˊlen"))] == "error"
    assert got["ok"] is False
