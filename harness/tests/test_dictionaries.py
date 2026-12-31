"""The 1937 and 1957 dictionaries as a witness to the *Materials*' native words
(`harness/dictionaries.py`), against its real letters and a table of the test's own."""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest

from harness import dictionaries as D

MATERIALS = Path(__file__).resolve().parents[2] / "jesup" / "bogoras-materials"
TABLE = """# x

| 1937 | Moll 1957 | The Chukchee | English | Bogoras's English | Russian | label | kin | source |
|---|---|---|---|---|---|---|---|---|
| qənúr | к'ынур = (moll-069:9) | *q{ᴇ\\|ᴀ}nuˊr | (conj.) as if |  | (союз) словно; будто |  |  | 1937 |
| *qocatko | к'ъочатко (moll-070:1) | *x | a white bear |  | особый вид белого медведя |  |  | Moll |
| jájcol | *яйчол | *x | (n.) fox |  | (сущ.) лисица |  |  | 1937 |
| gújgun | гуйгун = (moll-020:2) | *x | (n.) fort |  | (сущ.) крепость |  |  | 1937 |
| cetlánkan / cetlánken | *x | *x | a fish |  | рыба |  |  | 1937 |
"""


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "table").mkdir()
    (tmp_path / "table" / "q.md").write_text(nfd(TABLE), encoding="utf-8")
    config = json.loads((MATERIALS / D.CONFIG).read_text(encoding="utf-8"))
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / D.CONFIG).write_text(json.dumps(config | {"table": str(tmp_path / "table")}),
                                     encoding="utf-8")
    return tmp_path


def test_the_same_word_in_three_alphabets_is_one(root):
    c = D.load(root).config
    assert (D.letters(nfd("һу́јһун"), c["here"]) == D.letters(nfd("gújgun"), c["1937"])
            == D.letters("гуйгун", c["1957"]) == "gujgun")
    assert D.letters(nfd("ӄӓну́р"), c["here"]) == "qenur"
    assert D.letters("к'ынур", c["1957"]) == "qynur"
    assert D.letters("цэпыт", c["here"]) is None        # a letter the table does not name


def test_a_word_the_dictionaries_have_is_the_same_whatever_its_vowels(root):
    w = D.witness(nfd("ӄӓну́р"), root)
    assert (w.status, w.sense) == ("same", False)
    assert [(e.book, e.form) for e in w.entries] == [("1937", nfd("qənúr")), ("1957", "к'ынур")]
    assert D.witness(nfd("һу́јһун"), root, "рубленный домъ, крѣпость, городъ").sense


def test_a_letter_a_tail_apart_is_asked_about_with_no_meaning_to_go_by(root):
    w = D.witness(nfd("ӄӓӈу́р"), root)
    assert (w.status, w.ours, w.theirs, w.sense) == ("differs", "ӈ", "н", False)


def test_any_other_consonant_only_where_the_meaning_is_shared(root):
    fox = nfd("Ја́јђоl")
    assert D.witness(fox, root).status == "none"
    w = D.witness(fox, root, "Лисица")
    assert (w.status, w.ours, w.theirs, w.sense) == ("differs", "ђ", "ч", True)


def test_an_ending_and_a_short_word_say_nothing(root):
    assert D.witness(nfd("һу́јһут"), root, "крѣпость").status == "none"
    assert D.witness(nfd("ја́а"), root).status == "none"


def test_a_spelling_made_by_rule_is_no_witness(root):
    """`*яйчол` is what the word would be in 1957's letters, which no book prints."""
    entries = D.witness(nfd("ја́јчоl"), root).entries
    assert [e.book for e in entries] == ["1937"]


def test_a_russian_word_is_known_in_the_old_spelling_and_the_new():
    assert D.stems("бѣлый медвѣдь") & D.stems("особый вид белого медведя")
    assert not D.stems("мѣсяцъ") & D.stems("медведь")


def test_a_clone_without_the_table_says_so(root):
    (root / "table" / "q.md").unlink()
    with pytest.raises(D.NoDictionaries, match="not on this machine"):
        D.witness("x", root)
    with pytest.raises(D.NoDictionaries, match="names no dictionaries"):
        D.load(root / "table")
