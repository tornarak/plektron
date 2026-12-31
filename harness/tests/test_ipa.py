"""The Bogoras -> IPA rule table.

Whether a value is phonetically right is the source's claim. Pinned here: the table
reaches NFD text, a form that did not fully resolve says so, and the context rules work.
"""
from __future__ import annotations

import unicodedata

import pytest

from harness import ipa


def test_the_table_matches_the_decomposed_corpus():
    """`č` is c + U+030C in the corpus but may be composed in a source file."""
    r = ipa.impute("Kuluˊči")
    assert r.complete
    assert r.ipa == "kuːluːt͡ʃiː"


def test_a_composed_form_reaches_the_same_answer():
    """The CLI takes a form off a human's keyboard, which may be NFC."""
    nfc = unicodedata.normalize("NFC", "Kuluˊči")
    assert ipa.impute(nfc).ipa == ipa.impute("Kuluˊči").ipa


def test_case_is_folded():
    assert ipa.impute("Uweˊlen").ipa == ipa.impute("uweˊlen").ipa


def test_the_stress_mark_is_dropped_and_not_placed():
    """U+02CA follows the stressed vowel; IPA's ˈ precedes the stressed syllable, and
    placing it needs syllabification. A dropped mark is not reported as unresolved."""
    r = ipa.impute("Uweˊlen")
    assert r.complete and not r.unresolved
    assert "ˈ" not in r.ipa and ipa.STRESS not in r.ipa


def test_the_stress_mark_separates_a_diphthong_from_a_hiatus():
    """`au` is one diphthong and `aˊu` two vowels, by longest match."""
    assert ipa.impute("kau").ipa == "kau̯"
    assert ipa.impute("kaˊu").ipa == "kaːuː"


def test_a_breve_takes_the_length_off_rather_than_stacking_on_it():
    """The plain vowels are long in this notation; `ĭ` is a short i."""
    assert ipa.impute("ĭ").ipa == "i" + ipa.SHORT
    assert "ː" not in ipa.impute("ĭ").ipa


def test_a_macron_gives_the_extra_length_it_names():
    assert ipa.impute("ā").ipa == "aːː"


def test_the_dedicated_breve_sort_beats_the_generic_mark():
    """`ŭ` is its own sort with its own value, not `u` plus a length mark.

    Both sources distinguish "short", which this sort is, from "very short", which a breve
    over a vowel means, so its IPA carries no breve.
    """
    assert ipa.impute("ŭ").ipa == "ʉ"
    assert ipa.SHORT not in ipa.impute("ŭ").ipa


def test_the_obscure_series_is_one_vowel():
    """ᴀ ᴇ ɪ are glossed jointly as "obscure vowels (short)", and neither source tells
    them apart. The `ɪ` here is not the IPA one."""
    assert {ipa.impute(c).ipa for c in ("ᴀ", "ᴇ", "ɪ")} == {"ə"}


def test_the_rising_diphthong_keeps_its_laryngeal_either_way():
    """The source: "It always has a laryngeal intonation, ᵉiᵋ"."""
    assert ipa.impute("ᵉi").ipa == ipa.impute("ᵉiᵋ").ipa
    assert ipa.impute("ᵉi").ipa.endswith("ˀ")


def test_the_rising_diphthong_is_prominent_on_its_closing_element():
    """`keying_spec.md` §2.5. `ei̯`, with the *i* non-syllabic, is the other diphthong."""
    assert ipa.impute("ᵉi").ipa.startswith("e" + "̯")


def test_o_is_read_the_same_way_alone_and_in_its_diphthong():
    """The gloss is "like *oi* in *choice*"."""
    assert ipa.impute("o").ipa == "ɔ"
    assert ipa.impute("oi").ipa.startswith("ɔ")


def test_aspiration_attaches_to_what_precedes_it():
    """Mythology has `h` "used after č, t, l". Word-initially there is nothing to attach
    to, and p. 10's "as in English" answers."""
    assert ipa.impute("alha").ipa == "aːlʰaː"
    assert ipa.impute("ha").ipa == "haː"


@pytest.mark.parametrize("form,char", [
    ("Poša", "̌"),        # š: "like German z", in a word that is Russian пошёл
    ("Kereˊtkun’s", "’"),  # a curly apostrophe, which Tier-1 forbids outright
])
def test_a_sort_with_no_row_comes_back_partial_and_named(form, char):
    """What the key says of the sort is not what the one word that has it can sound like."""
    r = ipa.impute(form)
    assert not r.complete
    assert char in r.unresolved
    assert r.ipa == ""


@pytest.mark.parametrize("form", [
    "та́ньга",
    "ан̀а́ӈыlы-ва́ырђын",   # a Latin `l` the table has a row for, among Cyrillic
])
def test_a_form_in_another_notation_gets_no_ipa(form):
    """The table reads *The Chukchee*'s notation, so a 1900 *Materials* form in Cyrillic
    falls through letter by letter and must not come back as if it were IPA."""
    r = ipa.impute(form)
    assert not r.complete
    assert r.ipa == ""
    assert "н" in r.unresolved


@pytest.mark.parametrize("form,said", [
    ("toˊṛnak", "tɔʁnaːk"), ("kaˊḷak", "kaːl̠aːk"), ("Geëk", "ɡeːek")])
def test_a_sort_with_only_a_description_has_the_value_it_comes_to(form, said):
    """The editor, 2026-12-30: the gaps are filled. Such a row is graded apart."""
    r = ipa.impute(form)
    assert (r.complete, r.ipa) == (True, unicodedata.normalize("NFD", said))
    assert ipa.READ in r.grades


def test_the_undecidable_apostrophe_is_refused_rather_than_read():
    """U+0027 has no licensed position inside a Tier-1 form (`keying_spec.md` §2.1): it is
    a keying error awaiting repair, not a sound."""
    r = ipa.impute("ka'ta")
    assert not r.complete
    assert "'" in r.unresolved
    assert r.ipa == ""


def test_a_hedged_row_is_reported_as_hedged_and_still_emitted():
    """`ʟ` is ɬʲ ≈ ɬ. The first value is emitted and the row is named."""
    r = ipa.impute("ʟa")
    assert r.complete
    assert r.ipa.startswith("ɬʲ")
    assert "ʟ" in [unicodedata.normalize("NFC", h) for h in r.hedged]


def test_the_velar_g_is_no_longer_hedged_against_a_voiced_stop():
    """`g̣` is ɣ alone: modern Chukchi has no native voiced stops, and ɡ is plain `g`'s."""
    r = ipa.impute("g̣ag")
    assert r.complete and not r.hedged
    assert r.ipa == "ɣaːɡ"


def test_every_row_has_a_modern_correspondence():
    """`MODERN` sets each row against current descriptions of the language. It stays apart
    from the table because `impute` gives Bogoras's own account, and the two disagree."""
    have = {unicodedata.normalize("NFD", k) for k in ipa.MODERN}
    assert {unicodedata.normalize("NFD", s) for s, _, _, _ in ipa.RULES} == have


def test_the_grades_of_the_rows_a_form_used_are_reported():
    """`Ciˊṛluk` needs the p. 10 key for its `c` and the mythology front matter for the
    rest."""
    assert ipa.impute("čaˊuču").grades == {ipa.MYTH}
    assert ipa.KEY in ipa.impute("ciˊluk").grades


def test_rows_pad_to_a_uniform_key_set():
    """A row that dropped its empty columns would turn the whole table into TOON's nested
    form."""
    rows = ipa.rows(["Uweˊlen", "Poša"])
    assert {tuple(r) for r in rows} == {tuple(rows[0])}
