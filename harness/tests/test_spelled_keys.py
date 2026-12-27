"""`{?key}`: a word spelled in the key alphabet while a page is read.

Keys are optional there: characters typed outright are taken as they are. What a reader
gets either way is a warning where a word nearly is one the book has.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pytest

import harness.lookup as L
from harness import marks
from harness.proposal_check import (
    ADVISORY,
    _keyed_by_hand,
    check,
    fix,
    replace_in_field,
    set_field,
)

REPO = Path(__file__).resolve().parents[2]
CHUKCHEE = REPO / "jesup" / "bogoras-chukchi"
MATERIALS = REPO / "jesup" / "bogoras-materials"
CLOSE = "close to a word the book has"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


@pytest.fixture
def page(tmp_path) -> Path:
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps({"lines": {"0": {"text": "as drafted"}}}))
    return p


def rec(page: Path, line: str = "0") -> dict:
    return json.loads(page.read_text(encoding="utf-8"))["lines"][line]


def said(page: Path, root: Path = CHUKCHEE) -> list[dict]:
    lex = L.index(root)
    return check(page, root=root, lex=lambda: lex, lex_all=lambda: lex)


def test_a_new_word_is_spelled_in_the_key_alphabet(page):
    set_field(page, "0", "text", "at {?Zu'n~i_k} they", CHUKCHEE)
    assert rec(page)["text"] == nfd("at Zuˊñɪk they")
    assert rec(page)["as_typed"] == "at {?Zu'n~i_k} they"


def test_the_native_list_takes_both_marks(page):
    set_field(page, "0", "native", "{Kulu'c^i} {?Zu'n~i_k}", CHUKCHEE)
    assert rec(page)["native"] == nfd("Kuluˊči Zuˊñɪk")
    assert "as_typed" not in rec(page)


def test_a_spelling_the_table_cannot_read_is_refused_and_nothing_written(page):
    with pytest.raises(ValueError, match="_"):
        set_field(page, "0", "text", "at {?Zu'n_k} they", CHUKCHEE)
    assert rec(page) == {"text": "as drafted"}


def test_a_spelled_word_needs_no_corpus(monkeypatch):
    monkeypatch.setattr(L, "index", lambda *a, **k: pytest.fail("walked the corpus"))
    assert L.expand("{?Zu'n~i_k}", CHUKCHEE) == (nfd("Zuˊñɪk"), [])


def test_a_new_word_is_the_readers_own(page):
    set_field(page, "0", "text", "{Kulu'c^i} at {?Zu'n~i_k}", CHUKCHEE)
    r = rec(page)
    assert _keyed_by_hand(r, r["text"], CHUKCHEE) == nfd(" at Zuˊñɪk")


def test_only_a_word_of_the_books_is_badged():
    from harness.review import as_typed_html
    assert as_typed_html({"as_typed": "at {?Zu'n~i_k}"}) == ("", "")
    typed, html = as_typed_html({"as_typed": "{Kulu'c^i} at {?Zu'n~i_k}"})
    assert typed and html.count("<b>") == 1


def test_a_contested_word_can_be_spelled_either_way(page):
    for key, form in (("C^e'wi_n", "Čeˊwɪn"), ("C^e'win", "Čeˊwin")):
        assert L.expand("{" + key + "}", CHUKCHEE)[1]
        set_field(page, "0", "text", "{?" + key + "}", CHUKCHEE)
        assert rec(page)["text"] == nfd(form)
        assert not [i for i in said(page) if CLOSE in i["issue"]
                    or "already has" in i["issue"]]


def test_a_new_word_the_book_already_has_is_flagged(page):
    set_field(page, "0", "text", "{?Kulu'c^i}", CHUKCHEE)
    (i,) = [i for i in said(page) if "already has" in i["issue"]]
    assert i["severity"] == ADVISORY and "{Kulu'c^i}" in i["detail"]


@pytest.mark.parametrize("written", ["{?Kavra'lit}", "Kavraˊlit"])
def test_a_new_word_close_to_a_known_one_is_flagged_however_written(page, written):
    set_field(page, "0", "text", f"the {written} came", CHUKCHEE)
    (i,) = [i for i in said(page) if CLOSE in i["issue"]]
    assert i["severity"] == ADVISORY and "{Kavra'li_t}" in i["detail"]


def test_the_materials_near_word_names_its_key(page):
    lex = L.index(MATERIALS)
    form = next(f for f in L.attested(lex) if f["key"] and "'" in f["key"]
                and len(f["key"]) > 6 and "-" not in f["key"])
    bare = form["form"].replace("\u0301", "")
    if L.standing_of(bare, MATERIALS, lex)["status"] != "near":
        pytest.skip("the unaccented form is printed too")
    set_field(page, "0", "text", bare, MATERIALS)
    set_field(page, "0", "native", bare, MATERIALS)
    (i,) = [i for i in said(page, MATERIALS) if "differs from a spelling" in i["issue"]]
    assert "{" + form["key"] + "}" in i["detail"]


def test_typed_characters_are_taken_as_they_are(page):
    set_field(page, "0", "text", "at Zuˊñɪk", CHUKCHEE)
    replace_in_field(page, "0", "text", "at", "by", root=CHUKCHEE)
    fix(page, CHUKCHEE)
    assert rec(page) == {"text": nfd("by Zuˊñɪk")}


def test_replace_takes_both_marks_and_keeps_the_record(page):
    replace_in_field(page, "0", "text", "drafted", "{?Zu'n~i_k} and {Kulu'c^i}",
                     root=CHUKCHEE)
    assert rec(page) == {"text": nfd("as Zuˊñɪk and Kuluˊči"),
                         "as_typed": "as {?Zu'n~i_k} and {Kulu'c^i}"}
    replace_in_field(page, "0", "text", "as", "by", root=CHUKCHEE)
    assert rec(page)["as_typed"] == "by {?Zu'n~i_k} and {Kulu'c^i}"
    assert not [i for i in said(page) if "as_typed" in i["issue"]]


def test_fix_twice_is_fix_once(page):
    page.write_text(json.dumps({"lines": {"0": {
        "text": "at {?Zu'n~i_k}", "native": "{?Zu'n~i_k}"}}}))
    fix(page, CHUKCHEE)
    once = page.read_text(encoding="utf-8")
    assert rec(page) == {"text": nfd("at Zuˊñɪk"), "native": nfd("Zuˊñɪk"),
                         "as_typed": "at {?Zu'n~i_k}"}
    assert fix(page, CHUKCHEE)["changed"] == []
    assert page.read_text(encoding="utf-8") == once


def test_a_caption_a_leaf_reader_reports_takes_both(tmp_path):
    from harness.leaves import caption_line
    assert caption_line("Fig. 1. {?Zu'n~i_k}, {Kulu'c^i}.", CHUKCHEE) == (
        nfd("Fig. 1. Zuˊñɪk, Kuluˊči."), [])
    assert caption_line("Fig. 1. {nosuchkeyatall}", CHUKCHEE)[1]


def test_the_materials_contract_prints_its_own_table():
    """The reader spells from this table, so a token it lacks or misstates is a wrong
    letter in a reading."""
    text = (REPO / ".claude" / "agents" / "materials-reader.md").read_text(encoding="utf-8")
    block = re.search(r"<!-- key table -->\n(.*?)<!-- /key table -->", text, re.S)
    said_ = dict(re.findall(r"`([^` ]+)` = (\S+)", block.group(1)))
    tokens = marks.handle_table(MATERIALS).tokens
    want = {tok: ch for ch, tok in tokens.items()
            if not (ch.isascii() or ch.isupper())}
    assert {k: v.replace("\u25cc", "") for k, v in said_.items()} == want


@pytest.mark.parametrize("key", ["~ake'let", "e'+wg.an", "'a", "ke-'let"])
def test_a_mark_with_no_letter_under_it_spells_nothing(key):
    out, why = L.expand("{?" + key + "}", CHUKCHEE)
    assert why and "after its letter" in why[0]


@pytest.mark.parametrize("wrote, old, new, typed, text", [
    ("at {?Zu'n~i_k} by {Kulu'c^i}", "Zuˊñɪk", "{?Zo'n~i_k}",
     "at {?Zo'n~i_k} by {Kulu'c^i}", "at Zoˊñɪk by Kuluˊči"),
    ("at {?Zu'n~i_k} by {Kulu'c^i}", "uˊñ", "oˊñ",
     "at Zoˊñɪk by {Kulu'c^i}", "at Zoˊñɪk by Kuluˊči"),
    ("at {Kulu'c^i} by", "uˊči", "uˊčɪ", None, "at Kuluˊčɪ by"),
    ("a {Kulu'c^i} a", "a", "o", "o {Kulu'c^i} o", "o Kuluˊči o"),
])
def test_an_edit_inside_a_keyed_word_reaches_the_record(page, wrote, old, new, typed, text):
    """What is retyped is the reader's own; the words around it keep their keys."""
    set_field(page, "0", "text", wrote, CHUKCHEE)
    replace_in_field(page, "0", "text", old, new, root=CHUKCHEE)
    r = rec(page)
    assert r["text"] == nfd(text)
    assert r.get("as_typed") == (nfd(typed) if typed else None)
    assert not [i for i in said(page) if "as_typed" in i["issue"]]
