"""The one writer of addresses: every output is safe, a stem reads, and no two
attested forms share a hash."""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from harness import addresses as A
from harness import lookup

TEXT = Path(__file__).resolve().parent.parent.parent / "jesup" / "bogoras-chukchee"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


@pytest.mark.parametrize("form,stem", [
    ("Kuluˊči", "kuluci"),
    ("keˊlet", "kelet"),
    ("KEˊLET", "kelet"),
    ("yɪrkaˊᵋ-laˊul-vaˊɪrg̣ɪn", "yirka-laul-vairgin"),
    ("ᴇnnaˊn-yɪˊnlɪt", "ennan-yinlit"),
    ("ɵˊmñɪ", "omni"),
    ("Kereˊtkun’s", "keretkuns"),
    ("□ña", "na"),
    ("Чукотскій", "chukotskii"),                 # pre-reform Russian, romanized
    ("дѣланіи", "delanii"),                       # ѣ and і read
    ("заговоръ", "zagovor"),                      # the hard sign dropped
    ("melђy-taӈӄыт", "melgy-tanqyt"),             # the 1900 notation's own letters
    ("Ђа́јмыч", "gaimych"),
    ("mᴜk", "muk"),
    ("□□", ""),                                   # nothing to read
])
def test_a_stem_is_the_form_read_in_ascii(form, stem):
    assert A.stem(nfd(form)) == stem


def test_case_variants_share_a_stem_and_not_an_address():
    """`keˊlet`, `Keˊlet` and `KEˊLET` are three forms of this corpus. A stem that
    could tell them apart would need case, which a folding disk loses; the hash is
    what keeps them three."""
    forms = [nfd(f) for f in ("keˊlet", "Keˊlet", "KEˊLET")]
    assert len({A.stem(f) for f in forms}) == 1
    assert len({A.lexicon(f) for f in forms}) == 3


def test_an_address_is_a_function_of_the_form_alone():
    """Composed and decomposed spellings are one form, so one address: the hash is
    over NFD whatever arrives."""
    assert A.lexicon("Kuluˊči") == A.lexicon(nfd("Kuluˊči"))
    assert A.form_hash("Kuluˊči") == A.form_hash(nfd("Kuluˊči"))


def test_a_form_with_no_stem_is_addressed_by_its_hash():
    name = A.lexicon_name("□□")
    assert name == A.form_hash("□□") and A.lexicon_hash(name) == name


def test_the_hash_is_read_back_off_a_name():
    name = A.lexicon_name(nfd("Kuluˊči"))
    assert A.lexicon_hash(name) == A.form_hash(nfd("Kuluˊči"))
    assert A.lexicon_hash("kuluci") is None
    assert A.lexicon_hash("kuluci-XYZ") is None


@pytest.mark.parametrize("path", [
    A.entity("person:bogoras"), A.entity_class("person"),
    A.annotation("notice:animism"), A.annotation_class("notice"),
    A.annotation_fragment("notice:animism"),
    A.shape({"file": "watershed/anadyr.json"}),
    A.map_preview("place:uelen"), A.chapter_ref("XII"), A.cover("chXII"),
    A.lexicon(nfd("yɪrkaˊᵋ-laˊul-vaˊɪrg̣ɪn")), A.speech(nfd("Kuluˊči")),
    A.lexicon("Чукотскій"),
])
def test_every_address_is_safe(path):
    assert A.is_safe(path), path


def test_an_identity_becomes_a_directory_and_never_keeps_its_colon():
    assert A.entity("person:bogoras") == "entity/person/bogoras"
    assert A.annotation_fragment("notice:animism") == "ann-notice-animism"
    with pytest.raises(ValueError):
        A.entity("bogoras")


def test_a_partial_is_the_address_under_partial():
    assert (A.partial("/b/entity/person/bogoras", "/b")
            == "/b/partial/entity/person/bogoras")
    with pytest.raises(ValueError):
        A.partial("/elsewhere/entity/person/x", "/b")


def test_a_collision_is_reported_and_never_resolved(monkeypatch):
    monkeypatch.setattr(A, "form_hash", lambda f: "00000000")
    assert A.collisions(["a", "b", "a"]) == {"00000000": ["a", "b"]}


def test_no_two_attested_forms_share_a_hash():
    """Measured, not assumed: the lexicon route looks a form up by its hash alone,
    so a shared hash anywhere in the population would open the wrong card."""
    forms = [f["form"] for f in lookup.attested(lookup.index(TEXT))]
    assert len(forms) > 1000
    assert A.collisions(forms) == {}
    assert all(A.is_safe(A.lexicon(f)) for f in forms)


@pytest.mark.parametrize("book", ["bogoras-chukchee", "bogoras-materials", "bogoras-eskimo"])
def test_no_ruled_phrase_shares_a_hash_with_a_form(book):
    """A phrase has a card among the forms', at an address made the same way."""
    from harness.rulings import dictionary, is_phrase
    rows = dictionary(TEXT.parent / book)
    assert A.collisions(rows) == {}
    assert all(A.is_safe(A.lexicon(f)) for f in rows if is_phrase(f))
