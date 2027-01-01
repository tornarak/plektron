"""What a word's card says (`harness/word_cards.py`), for the site and for the joined book."""
from __future__ import annotations

import unicodedata

import pytest

from harness.rulings import Meaning, gloss_line, in_quotes
from harness.word_cards import parts, reading, tongues, words_of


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


def test_a_phrases_words_lead_to_their_cards_even_in_plain_letters():
    """Nothing in a phrase is English, so `a` is the native word, unlike in a meaning."""
    assert words_of(f"{KELE}, a vai {KELE}!", CARDED) == [(KELE, KELE), ("a", "a"), ("vai", "")]


def test_several_languages_are_said_by_name():
    assert tongues({"mul"}, "ckt kpy") == ["ckt", "kpy"]
    assert tongues({"ckt", "mul"}, "ckt ypk") == ["ckt", "ypk"]
    assert tongues({"mul"}, "mul") == tongues({"mul"}, "") == ["mul"]
    assert tongues({"ypk", "ckt"}, "") == ["ckt", "ypk"]


@pytest.mark.parametrize("stored, shown", [
    ("a word of am-g\u026ano\u02cat ne\u02calyi\u1d4b", "in am-g\u026ano\u02cat ne\u02calyi\u1d4b"),
    ("a word of the song of the dance", "a word of the song of the dance"),
    ("a word of tale 25", "a word of tale 25"),
    ("a word of unknown meaning, said of keˊlet", "a word of unknown meaning, said of keˊlet"),
    ("a word of yep ayaaˊkᴇlên", "in yep ayaaˊkᴇlên"),
    ('"owner"; also the "master"', "\u201cowner\u201d; also the \u201cmaster\u201d"),
    ("a listener's cry, the Chukchis' own", "a listener\u2019s cry, the Chukchis\u2019 own"),
    ('a stray " is left', 'a stray " is left')])
def test_a_description_is_shown_as_a_reader_wants_it(stored, shown):
    """A word the book has in a phrase alone only leads there. The store keeps its straight
    marks, which tell the English of a Russian gloss (`rulings.in_short`)."""
    row = Meaning(WORD, "", "", _n(stored))
    assert reading({WORD: row}, WORD, {WORD})["reading"]["note"] == _n(shown)
    assert gloss_line({WORD: row}, row) == _n(shown)


@pytest.mark.parametrize("gloss, shown", [
    ("\u201celder sister-mate\u201d \u2026 Elder sister (said by female)",
     "\u201celder sister-mate\u201d; \u201cElder sister (said by female)\u201d"),
    ("\u201cvery weak,\u201d \u201cgood for nothing\u201d", "\u201cvery weak,\u201d \u201cgood for nothing\u201d"),
    ("he sat \u2026 and died", "\u201che sat \u2026 and died\u201d")])
def test_glosses_from_two_places_are_two_quotations(gloss, shown):
    assert in_quotes(gloss) == shown
