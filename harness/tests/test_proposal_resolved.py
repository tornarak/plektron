"""`resolved` may name more than combining marks; the gate must not punish that.

The two directions of the comparison are not symmetric. `_notation_codepoints` is what a
`resolved` field is obliged to name; a reader may also spell out anything else that is in
the text. Naming a codepoint the text does not hold is still a defect.

The forms are `2-042`'s.
"""

import json
import unicodedata

import pytest

from harness.proposal_check import check, fix

TIER1 = "sometimes called Čiñeiˊ-ñew. They live on the sea-bottom"
RESOLVED = ("Čiñeiˊ-ñew = C+U+030C COMBINING CARON, i, n+U+0303 COMBINING TILDE, "
            "e, i, U+02CA MODIFIER LETTER ACUTE ACCENT, hyphen U+002D, "
            "n+U+0303 COMBINING TILDE, e, w")


def write(tmp_path, lines):
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps({"lines": lines}), encoding="utf-8")
    return p


def issues(tmp_path, lines):
    return [i for i in check(write(tmp_path, lines))
            if "resolved" in i["issue"]]


def test_a_hyphen_spelled_out_in_resolved_is_not_a_mismatch(tmp_path):
    assert issues(tmp_path, {"26": {"text": TIER1, "resolved": RESOLVED}}) == []


def test_a_superscript_spelled_out_in_resolved_is_not_a_mismatch(tmp_path):
    """Unicode category No rather than Mn (§2.10)."""
    assert issues(tmp_path, {"30": {
        "text": "called Peruˊten³ (“one",
        "resolved": "Peruˊten = P, e, r, u, U+02CA; ³ = U+00B3 SUPERSCRIPT THREE",
    }}) == []


def test_resolved_naming_a_character_absent_from_the_text_still_fails(tmp_path):
    """Such a `resolved` could argue an adjudicator into undoing correct work."""
    found = issues(tmp_path, {"7": {
        "text": "Kereˊtkun is sometimes",
        "resolved": "Kereˊtkun = K, e, r, e, U+02CA, t, k, u, n, U+0323 DOT BELOW",
    }})
    assert len(found) == 1
    assert "U+0323" in found[0]["detail"]


def test_notation_in_the_text_that_resolved_omits_still_fails(tmp_path):
    found = issues(tmp_path, {"7": {
        "text": "keˊlet and g̣iˊrgol",
        "resolved": "keˊlet = k, e, U+02CA, l, e, t",
    }})
    assert len(found) == 1
    assert "in text not resolved" in found[0]["detail"]


@pytest.mark.parametrize("field", ["resolved", "text"])
def test_fix_does_not_pair_a_spelled_out_ascii_against_a_real_dangling_mark(
        tmp_path, field):
    """`fix()` swaps when exactly one item dangles on each side, so a documented hyphen
    counted as dangling would be paired with a genuine dangling mark."""
    # The dot below on `x` is the genuine one: `resolved` does not name it.
    lines = {"26": {"text": f"{TIER1}, x\u0323", "resolved": RESOLVED}}
    assert len(issues(tmp_path, lines)) == 1
    p = write(tmp_path, lines)
    before = json.loads(p.read_text(encoding="utf-8"))["lines"]["26"][field]
    fix(p)
    after = json.loads(p.read_text(encoding="utf-8"))["lines"]["26"][field]
    assert after == before


# --- a precomposed codepoint named in `resolved` ----------------------------

PRECOMPOSED = unicodedata.normalize("NFD", "êlh-aˊᵋttᴀm")
NAMES_EA = ("ê = U+00EA LATIN SMALL LETTER E WITH CIRCUMFLEX, l, h, hyphen, "
            "a, U+02CA MODIFIER LETTER ACUTE ACCENT, U+1D4B MODIFIER LETTER "
            "SMALL OPEN E, t, t, U+1D00 LATIN LETTER SMALL CAPITAL A, m")


def test_naming_a_precomposed_letter_is_not_a_mismatch(tmp_path):
    """U+00EA is how a reader refers to "ê", and the corpus stores it decomposed.
    Compared literally, one item would dangle on each side, which `fix()` would swap."""
    assert issues(tmp_path, {"38": {"text": PRECOMPOSED,
                                    "resolved": NAMES_EA}}) == []


def test_fix_does_not_graft_a_precomposed_letter_onto_its_own_base(tmp_path):
    """`1-039` line 38. Swapping the named U+00EA into the combining mark's slot would put
    it after the base `e` it should have merged with."""
    p = write(tmp_path, {"38": {"text": PRECOMPOSED, "resolved": NAMES_EA}})
    assert fix(p)["changed"] == []
    after = json.loads(p.read_text(encoding="utf-8"))["lines"]["38"]["text"]
    assert after == PRECOMPOSED
    assert "ê" in after and "eê" not in after


def test_fix_writes_nfd_even_when_the_text_was_precomposed(tmp_path):
    text = unicodedata.normalize("NFC", "n\u0303") + "ex\u0323"
    p = write(tmp_path, {"7": {"text": text,
                               "resolved": "n+U+0303 COMBINING TILDE, e, "
                                           "x+U+0325 COMBINING RING BELOW"}})
    fix(p)
    after = json.loads(p.read_text(encoding="utf-8"))["lines"]["7"]["text"]
    assert after == "n\u0303ex\u0325"


def test_a_word_all_in_capitals_owes_no_account_of_its_letters():
    """`SNĒNĒˊÎQ` was refused for its plain E and I, and its reader timed out over it."""
    from conftest import jesup_rules

    from harness.proposal_check import _notation_codepoints as owed
    rules = jesup_rules()
    assert {chr(c) for c in owed("NAˊUS", rules)} == {"ˊ"}
    assert not {ord("E"), ord("I")} & set(owed("SNĒNĒˊÎQ", rules))
    assert ord("E") in owed("SNĒNĒˊÎQ ŭwEˊlen", rules)
    assert ord("A") in owed("KAˊ", rules)               # too short to say
