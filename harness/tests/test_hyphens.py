"""The evidence for a line-end hyphen nobody has ruled (`harness/hyphens.py`)."""
from __future__ import annotations

from collections import Counter

from harness.hyphens import parts, unsettled
from harness.tests.test_text import REF, _page


def test_each_half_is_looked_for_joined_and_hyphenated():
    words = Counter({"женоподобный": 11, "ново-надѣтой": 1, "новорожденный": 1,
                     "утильгынъ": 2, "ребенка-борца": 1})
    got = parts("жено", "отнятый", words)
    assert got["first_joined"] == "женоподобный×11" and not got["first_hyphen"]
    got = parts("«Ново", "сшитое,", words)
    assert (got["first_joined"], got["first_hyphen"]) == ("новорожденный", "ново-надѣтой")
    # The ending is the case's, not the word's: `-гыномъ` finds `-гынъ`.
    assert parts("Героль", "гыномъ.", words)["last_joined"] == "утильгынъ×2"


def test_a_half_too_short_to_say_anything_says_nothing():
    assert parts("по", "грузившагося", Counter({"пошелъ": 9}))["first_joined"] == ""


def test_the_word_itself_printed_whole_is_its_own_column():
    got = parts("nose", "tip", Counter({"nose-tip": 1, "nose-ring": 1}))
    assert (got["whole"], got["first_hyphen"]) == ("nose-tip", "nose-ring")


def test_a_break_is_no_evidence_for_itself(tmp_path):
    _page(tmp_path, ["the zorn-", "blat ran, a zornlike", "thing"])
    row, = unsettled(tmp_path, [REF])
    assert (row["ref"], row["word"], row["whole"]) == (REF, "zorn-blat", "")
    assert row["first_joined"] == "zornlike"
