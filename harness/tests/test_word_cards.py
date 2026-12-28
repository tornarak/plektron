"""What a word's card says (`harness/word_cards.py`), for the site and for the joined book."""
from __future__ import annotations

import unicodedata

from harness.rulings import Meaning
from harness.word_cards import reading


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
