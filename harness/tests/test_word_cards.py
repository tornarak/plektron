"""What a word's card says (`harness/word_cards.py`), for the site and for the joined book."""
from __future__ import annotations

import unicodedata

from harness.rulings import Meaning
from harness.word_cards import parts, reading, tongues


def _n(s: str) -> str:
    return unicodedata.normalize("NFD", s)


WORD, PLURAL = _n("êˊtɪn"), _n("êˊtɪnvɪt")
ROWS = {WORD: Meaning(WORD, "", "owner", ""),
        PLURAL: Meaning(PLURAL, WORD, "", "", "plural")}


def test_a_plural_says_of_what_and_what_that_means():
    got = reading(ROWS, PLURAL, set(ROWS))
    assert (got["tags"], got["word"], got["word_means"]) == ("plural", WORD, "“owner”")
    assert got["reading"] is None


def test_a_word_lists_its_plural():
    got = reading(ROWS, WORD, set(ROWS))
    assert got["reading"] == {"gloss": "“owner”", "note": ""}
    assert got["forms"] == [("plural", PLURAL)] and got["word"] == ""


def test_a_form_nobody_has_glossed_has_no_reading():
    assert reading({}, "x", {"x"})["reading"] is None


KELE, ONE = _n("keˊlᴇ"), _n("am-gɪnoˊt")
CARDED = {WORD, KELE, ONE, _n("am-gɪnoˊt neˊlyiᵋ"), "tkoI", "a"}


def _linked(words: str, form: str = "") -> list[str]:
    pieces = parts(_n(words), form, CARDED)
    assert "".join(text for text, _ in pieces) == _n(words)
    return [to for _, to in pieces if to]


def test_a_word_said_in_a_meaning_leads_to_its_own_card():
    assert parts(f"a word of {KELE}.", "", CARDED) == \
        [("a word of ", ""), (KELE, KELE), (".", "")]


def test_a_phrase_goes_before_the_words_in_it():
    assert _linked("a word of am-gɪnoˊt neˊlyiᵋ and am-gɪnoˊt") == \
        [_n("am-gɪnoˊt neˊlyiᵋ"), ONE]


def test_a_word_inside_an_english_compound_is_still_the_word():
    assert _linked("“keˊlᴇ-woman”, the keˊlᴇ’s") == [KELE, KELE]


def test_a_part_of_a_longer_native_word_is_not_the_word():
    assert _linked("keˊlᴇt and keˊlᴇ-neˊut and ñan-keˊlᴇ") == []


def test_an_english_word_is_never_taken_for_a_native_one():
    """`a` and `tkoI` have cards, and nothing in them says they are not English."""
    assert _linked("a tkoI") == []


def test_a_word_does_not_lead_to_its_own_card():
    assert _linked("as keˊlᴇ is", KELE) == []


def test_several_languages_are_said_by_name():
    assert tongues({"mul"}, "ckt kpy") == ["ckt", "kpy"]
    assert tongues({"ckt", "mul"}, "ckt ypk") == ["ckt", "ypk"]
    assert tongues({"mul"}, "mul") == tongues({"mul"}, "") == ["mul"]
    assert tongues({"ypk", "ckt"}, "") == ["ckt", "ypk"]
