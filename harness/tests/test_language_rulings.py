"""Language rulings: a form's language from the store, nested apart from its glyphs.

`rulings/languages/` rules a form (`forms.md`) or one occurrence of it
(`overrides.md`); an entity alias's language is the rule's fallback. The page
carries `<foreign xml:lang resp><seg resp="#gt">…</seg></foreign>` — the
language's rank on the outer element, the glyphs' on the inner — and `validate`
re-derives both from their stores.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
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


FORMS = "| form | lang | status | note |"
OVER = "| page | line | form | lang | status | note |"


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
    """The alias table already says the name is Chukchi; nested, at `#mz`."""
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert _claim(_page(tmp_path)) == ("ckt", "#mz")


def test_an_unratified_alias_writes_nothing(tmp_path):
    entry(tmp_path, "place:uelen", status="proposed", aliases=[("Uweˊlen", "yes", "ckt")])
    assert _claim(_page(tmp_path)) is None


def test_a_proposed_ruling_is_llm_and_a_ratified_one_gt(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | proposed | |"])
    assert _claim(_page(tmp_path)) == ("ckt", "#llm")
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | ratified | |"])
    assert _claim(_page(tmp_path)) == ("ckt", "#gt")


def test_the_table_outranks_the_alias_and_an_override_outranks_both(tmp_path):
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | kpy | proposed | |"])
    assert _claim(_page(tmp_path)) == ("kpy", "#llm")
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_1 | Uweˊlen | ypk | ratified | |"])
    assert _claim(_page(tmp_path)) == ("ypk", "#gt")


def test_an_override_selects_a_token_with_no_notation_mark(tmp_path):
    """The glyph test is a floor: 1-147's dog calls `Toy` and `Q!x!` carry no
    mark, and `came` here is English everywhere else. An override is one
    occurrence, so it may say which unmarked token is native on its line."""
    assert '<foreign xml:lang="mul"' not in _page(tmp_path)
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_1 | came | mul | ratified | |"])
    assert ('<foreign xml:lang="mul" resp="#gt"><seg resp="#gt">came</seg>'
            '</foreign> to') in _page(tmp_path)


def test_another_texts_override_is_not_this_texts_dead_row(tmp_path):
    """The overrides table is the workspace's and each page is book-qualified;
    a text's `tei rulings` judges its own rows only. The Materials' fox's cry
    (`chukchi-materials-1-370`) read as dead from *The Chukchee* and failed it."""
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-materials-1-370 | l1_1 | Uweˊlen | ckt | ratified | |"])
    _page(tmp_path)
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["summary"]["override"] == "0/0 live" and r["ok"]


def test_an_override_on_another_line_applies_to_nothing(tmp_path):
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l9_9 | Uweˊlen | ypk | ratified | |"])
    assert _claim(_page(tmp_path)) is None


def test_a_form_ruled_not_foreign_is_set_as_text(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | none | proposed | |"])
    doc = _page(tmp_path)
    assert "<foreign" not in doc and FORM in doc


@pytest.mark.parametrize("row", [
    "| Uweˊlen | xx | proposed | |",          # not a langs.py code
    "| Uweˊlen | ckt | maybe | |",             # not a status
    "| Uweˊlen | ckt | proposed |",            # a cell short
    "| Uweˊlen | ckt mul | proposed | |",      # `mul` stands alone, translingual
    "| Uweˊlen | ckt und | proposed | |",      # `und` stands alone
    "| Uweˊlen | ckt none | proposed | |",     # so does `none`
    "| Uweˊlen | ckt ckt | proposed | |",      # a code twice
])
def test_a_malformed_language_row_raises(tmp_path, row):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, [row])
    with pytest.raises(rulings.Malformed):
        rulings.languages(tmp_path)


def test_a_form_ruled_twice_raises(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS,
           ["| Uweˊlen | ckt | proposed | |", "| Uweˊlen | kpy | proposed | |"])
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
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | ratified | |"])
    doc = _page(tmp_path)
    assert not _lang_errors(_errors(tmp_path, doc))
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | proposed | |"])
    assert _lang_errors(_errors(tmp_path, doc))


def test_the_generator_writes_the_glyphs_at_gt_and_the_gate_rederives_them(tmp_path):
    """No collated copy is left for `tei expand` to stamp: the generator writes
    the adjudicated glyphs at `#gt` itself, the language keeps its own rank, and
    `validate` re-derives the glyphs from `gt/ocr/` — so a page whose glyphs
    were edited after generation fails."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | proposed | |"])
    doc = _page(tmp_path)
    assert (f'<foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">{FORM}</seg>'
            f"</foreign>") in doc
    assert "index=" not in doc
    assert not [e for e in _errors(tmp_path, doc) if "seg" in e or "#gt" in e]
    forged = doc.replace(FORM, nfd("Uweˊlɪn"))
    assert [e for e in _errors(tmp_path, forged) if "#gt" in e]


# --- the pass: pending, and a reader's batch merged ---------------------------


def _batch(tmp_path: Path, forms: list[str], overrides: list[str] = ()) -> Path:
    p = tmp_path / "batch-01.md"
    text = FORMS + "\n|---|---|---|---|\n" + "\n".join(nfd(r) for r in forms) + "\n"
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
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | proposed | |"])
    assert rulings.language_pending(tmp_path, ["1-021"]) == []
    (tmp_path / rulings.LANG_DIR / rulings.LANG_FORMS).unlink()
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert rulings.language_pending(tmp_path, ["1-021"]) == []


#: A note the stubbed book text below backs.
QUOTED = '"They came to Uweˊlen"'


@pytest.fixture
def book(monkeypatch):
    """The book a note must quote, stubbed: a tmp root has no `gt/ocr/`."""
    monkeypatch.setattr(rulings, "_book_text", lambda root: BOOK)


def test_a_batch_merges_at_proposed(tmp_path, book):
    b = _batch(tmp_path, [f"| Uweˊlen | ckt | proposed | {QUOTED} |"],
               [f"| chukchi-1-021 | l1_1 | Keˊlet | ckt | proposed | {QUOTED} |"])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert (rep["forms"], rep["overrides"], rep["errors"]) == (1, 1, [])
    assert rulings.languages(tmp_path) == {FORM: ("ckt", "proposed")}
    assert len(rulings.language_overrides(tmp_path)) == 1


@pytest.mark.parametrize("row,why", [
    (f"| Uweˊlen | ckt | ratified | {QUOTED} |", "only a human ratifies"),
    (f"| Uweˊlen | xx | proposed | {QUOTED} |", "langs.py code"),
    ("| Uweˊlen | ckt | proposed | a Chukchee village |", "quotes nothing"),
])
def test_a_bad_batch_is_refused_whole(tmp_path, book, row, why):
    b = _batch(tmp_path, [f"| Keˊlet | ckt | proposed | {QUOTED} |", row])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any(why in e for e in rep["errors"]) and not rep["committed"]
    assert rulings.languages(tmp_path) == {}


def test_a_form_already_ruled_is_refused(tmp_path, book):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | proposed | |"])
    b = _batch(tmp_path, [f"| Uweˊlen | kpy | proposed | {QUOTED} |"])
    rep = rulings.merge_language_batches(tmp_path, [b], commit=True)
    assert any("already ruled" in e for e in rep["errors"])
    assert rulings.languages(tmp_path) == {FORM: ("ckt", "proposed")}


# --- several languages, and undetermined --------------------------------------


def test_several_languages_are_mul_on_the_page(tmp_path):
    """TEI's `xml:lang` holds one tag; the store says which languages."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt  kpy | proposed | |"])
    assert rulings.languages(tmp_path)[FORM] == ("ckt kpy", "proposed")
    assert _claim(_page(tmp_path)) == ("mul", "#llm")


def test_undetermined_is_an_answer_on_the_page(tmp_path):
    """`und` — read, and the book does not settle it — is not the unjudged
    `<foreign index>`, which says nobody has looked."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | und | proposed | |"])
    assert _claim(_page(tmp_path)) == ("und", "#llm")


def test_translingual_is_mul_written_in_the_row(tmp_path):
    """A form no one language owns, as the dog-driving calls of 1-147 are (the
    editor, 2026-12-23), is `mul` in the row itself, standing alone."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | mul | ratified | |"])
    assert rulings.languages(tmp_path)[FORM] == ("mul", "ratified")
    doc = _page(tmp_path)
    assert _claim(doc) == ("mul", "#gt")
    assert not _lang_errors(_errors(tmp_path, doc))


def test_a_ratified_mul_is_backed_by_its_codes(tmp_path):
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt kpy | ratified | |"])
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


def test_shared_quotes_are_the_coordinators_not_the_merges(tmp_path, monkeypatch):
    """Counted on request, outside the merge's report: readers who saw it there
    took it for a fault and cut a list's heading out of the rows it decided."""
    monkeypatch.setattr(rulings, "_book_text", lambda root: BOOK)
    rows = [f'| F{i}ˊa | ckt | proposed | "They came to Uweˊlen" |' for i in range(5)]
    b = _batch(tmp_path, rows)
    rep = rulings.merge_language_batches(tmp_path, [b])
    assert rep["errors"] == [] and "shared_quotes" not in rep
    assert rulings.shared_quotes([b]) == [
        {"quote": rulings._norm("They came to Uweˊlen"), "rows": 5}]


def test_a_quote_across_a_line_break_keeps_pendings_marker():
    """`pending` joins lines with ` / `; a quote that copies it is the book's."""
    assert rulings.unquoted(nfd('"They came to / Uweˊlen in the spring"'),
                            nfd("Uweˊlen"), BOOK) is False


def test_a_non_tier1_language_is_a_plain_foreign(tmp_path):
    """German or Russian has no Tier-1 glyphs to stamp: no inner `<seg>`, and no
    `@index` that `tei expand` would never resolve."""
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | de | proposed | |"])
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
    """A form in several languages counts on each side; `und` and `none` on
    neither, having no language to count for."""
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
    _table(tmp_path, rulings.LANG_FORMS, FORMS, ["| Uweˊlen | ckt | proposed | |"])
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_1 | Uweˊlen | ypk | ratified | |"])
    _rulings_file(tmp_path, rulings.HYPHENS, "| token | ruling | note |",
                  ["| to-day | keep | |"])
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["dead"] == [] and r["ok"]
    assert r["summary"]["override"] == "1/1 live"


def test_a_dead_row_is_listed_and_only_a_dead_override_gates(tmp_path):
    """A dead form, hyphen or note row asks again on its own; a dead override
    falls through to the form table — the answer it was written to correct."""
    stores(tmp_path, "1-021", BLOCKS)
    _table(tmp_path, rulings.LANG_FORMS, FORMS,
           ["| Uweˊlen | ckt | proposed | |", "| Qoˊla | ckt | proposed | |"])
    _rulings_file(tmp_path, rulings.HYPHENS, "| token | ruling | note |",
                  ["| light-gray | keep | |"])
    _rulings_file(tmp_path, rulings.NOTES, "| ref | line | ruling | note |",
                  ["| 1-021 | l1_1 | continues | |"])
    assert _dead(tmp_path) == {("form", nfd("Qoˊla")): "report",
                               ("hyphen", "light-gray"): "report",
                               ("note", "1-021 l1_1"): "report", "ok": True}
    _table(tmp_path, rulings.LANG_OVERRIDES, OVER,
           ["| chukchi-1-021 | l1_9 | Uweˊlen | ypk | ratified | |"])
    got = _dead(tmp_path)
    assert got[("override", nfd("chukchi-1-021 l1_9 Uweˊlen"))] == "error"
    assert got["ok"] is False
