"""Mark–base licensing (keying_spec.md §2.6), and which tokens count as Tier-1.

A licence answers "impossible", not "worth a look", and `restore` refuses on it. It
runs over every character in the corpus, Russian too, where NFD makes `й` into `и` +
U+0306.
"""
import unicodedata

import pytest
from conftest import jesup_rules

from harness.detectors import unlicensed_marks

R = jesup_rules()

BREVE = "̆"


def nfd(s):
    return unicodedata.normalize("NFD", s)


@pytest.mark.parametrize("base", ["u", "i"])
def test_breve_licensed_on_the_latin_bases(base):
    assert unlicensed_marks(base + BREVE, R) == []


@pytest.mark.parametrize("base", ["и", "И"])
def test_breve_licensed_on_cyrillic_short_i(base):
    assert unlicensed_marks(base + BREVE, R) == []


def test_real_russian_word_is_clean_under_nfd():
    assert unlicensed_marks(nfd("Императорскій"), R) == []


@pytest.mark.parametrize("base", ["ɪ", "ᴀ", "ᴇ", "ä", "a", "e"])
def test_breve_unlicensed_on_the_obscure_vowel_series_and_others(base):
    """§2.6: the breve sits on `u`/`i`, never on `ᴀ ᴇ ɪ ä`.

    `i` loses its dot under a mark, so a printed `ĭ` (`1-074`) and a hypothetical `ɪ̆`
    look the same, and only the licence separates them.
    """
    hits = unlicensed_marks(base + BREVE, R)
    assert len(hits) == 1
    assert "U+0306" in hits[0]["mark"]


def test_mark_in_initial_position_has_no_base():
    hits = unlicensed_marks(BREVE + "u", R)
    assert len(hits) == 1
    assert "initial position" in hits[0]["base"]


def test_hit_carries_what_a_human_needs_to_adjudicate():
    (hit,) = unlicensed_marks("x" + BREVE, R)
    assert set(hit) == {"mark", "base", "licensed_on", "context"}
    assert "u" in hit["licensed_on"] and "i" in hit["licensed_on"]


def test_licence_is_a_closed_allow_list_per_mark():
    """The spec licenses by attestation only."""
    for mark, allowed in R.mark_license.items():
        assert isinstance(allowed, frozenset) and allowed


def test_input_need_not_be_pre_normalized():
    """Precomposed `ĭ` (U+012D) decomposes to a licensed pair."""
    assert unlicensed_marks("ĭ", R) == []


# ------------------------------------------- selecting Tier-1 tokens


@pytest.mark.parametrize("token", [
    "Nordenskiöld", "Müller", "Lütke", "für", "Völker", "Maïn", "Über",
])
def test_a_european_name_is_not_a_native_token(token):
    """U+0308 is an inventory member and also ordinary German and Swedish."""
    from harness.detectors import bears_inventory
    assert not bears_inventory(nfd(token), R)


@pytest.mark.parametrize("token", ["Черкасскій", "Чукотскій", "Край", "Ушканій"])
def test_pre_reform_russian_is_not_a_native_token(token):
    from harness.detectors import bears_inventory
    assert not bears_inventory(nfd(token), R)


@pytest.mark.parametrize("token", ["vaˊɪrg̣ɪt", "ačaiˊkᴇlat", "kŭmɪˊñɪn",
                                   "Geëk", "vaˊlwɪjŋ-ä"])
def test_the_inventory_itself_still_selects(token):
    """The exception is per base, not per mark: `ä`/`ë` (§2.3) and `ŭ`/`ĭ` (§2.2,
    §2.6) are inventory sorts."""
    from harness.detectors import bears_inventory
    assert bears_inventory(nfd(token), R)


def test_a_mark_on_an_unnamed_base_still_selects():
    """The orthographic bases are an exclusion list, so an unruled base is flagged."""
    from harness.detectors import bears_inventory
    assert bears_inventory(nfd("ÿ"), R)


def test_both_halves_of_the_comparison_select_the_same_way():
    """`reading check --pool` compares a batch with a prior, so both must select tokens by
    one rule."""
    import inspect

    from harness import detectors, marks
    prior = inspect.getsource(detectors.native_corpus_context)
    batch = inspect.getsource(marks.page_tokens)
    for src in (prior, batch):
        assert "bears_inventory(tok, rules)" in src
        assert "tier2(tok, rules)" in src


# ------------------------------------ the arm that looks outside the inventory


def _proposal(tmp_path, lines):
    import json
    p = tmp_path / "review" / "9-001" / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(
        {"lines": {str(i): {"text": t} for i, t in enumerate(lines)}}),
        encoding="utf-8")
    return p


def test_a_tier1_name_keyed_with_a_curly_apostrophe_is_found(tmp_path):
    """U+2019 is not an inventory member, so the other checks never select the token.
    Fold the trap, and ask whether the store holds the result."""
    from harness.marks import trap_hits
    p = _proposal(tmp_path, ["the Ke’rek people", "plain English here"])
    hits = trap_hits(p, {nfd("Keˊrek").casefold(): ["1-039", "2-025"]}, R)
    assert len(hits) == 1
    assert hits[0]["token"] == nfd("Ke’rek")
    assert hits[0]["candidate"] == nfd("Keˊrek")
    assert hits[0]["seen"] == 2


def test_an_english_apostrophe_is_not_a_hit(tmp_path):
    """The fold alone would flag every possessive."""
    from harness.marks import trap_hits
    p = _proposal(tmp_path, ["the chief’s tent", "don’t"])
    assert trap_hits(p, {nfd("Keˊrek").casefold(): ["1-039"]}, R) == []


def test_a_correctly_keyed_form_is_not_a_hit(tmp_path):
    from harness.marks import trap_hits
    p = _proposal(tmp_path, [nfd("the Keˊrek people")])
    assert trap_hits(p, {nfd("Keˊrek").casefold(): ["1-039"]}, R) == []


def test_the_match_is_case_insensitive(tmp_path):
    from harness.marks import trap_hits
    p = _proposal(tmp_path, ["said ke’rek to him"])
    assert len(trap_hits(p, {nfd("Keˊrek").casefold(): ["1-039"]}, R)) == 1


def test_an_unknown_folded_form_is_not_invented(tmp_path):
    from harness.marks import trap_hits
    p = _proposal(tmp_path, ["the Qa’wak person"])
    assert trap_hits(p, {nfd("Keˊrek").casefold(): ["1-039"]}, R) == []
