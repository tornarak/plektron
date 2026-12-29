"""The spellings an entry has from the dictionary (`harness/entity_variants.py`)."""
from __future__ import annotations

import shutil

import pytest

from harness import entities as E
from harness import rulings_db as db
from harness.tests.test_entities import entry
from harness.tests.test_rulings_db import A, add, made, nfd

MAIN, OTHER, MANY = nfd("Taˊn˙ñɪn"), nfd("Tan˙ñɪn"), nfd("Taˊn˙ñɪt")


@pytest.fixture
def one(tmp_path):
    """A book whose dictionary files two spellings under one word."""
    root = made(tmp_path)
    say(root, {"form": MAIN}, {"form": OTHER, "word": MAIN},
        {"form": MANY, "word": MAIN, "tags": "plural", "gloss": "foreigners"})
    return root


@pytest.fixture
def two(one):
    other = one.parent / "two"
    shutil.copytree(one, other)
    (other / "project.json").write_text('{"stem": "second", "native_langs": ["ckt"]}')
    return other


def say(root, *rows, by="ed"):
    db.write(root, {"language": [{"form": r["form"], "lang": "ckt"} for r in rows]}, by)
    db.write(root, {"dictionary": list(rows)}, by)


def forms(root, ident="people:koryak"):
    return {t["form"]: t for t in E.load(root)[ident]["aliases"]}


def test_an_entry_has_every_spelling_of_the_name_it_lists(one):
    entry(one, "people:koryak", aliases=[(MAIN, True, "ckt")])
    got = forms(one)
    assert set(got) == {MAIN, OTHER, MANY}
    assert (got[OTHER]["of"], got[OTHER]["lang"], got[OTHER]["auto"]) == (MAIN, "ckt", True)
    assert not got[MAIN]["of"]
    assert E.auto_forms(E.alias_index(E.load(one)))[MANY] == "people:koryak"


def test_a_spelling_is_as_settled_as_its_row_and_as_the_name(one):
    say(one, {"form": nfd("taˊn˙ñɪtan"), "word": MAIN}, by=A)
    entry(one, "people:koryak", aliases=[(MAIN, "no", "ckt")])
    got = forms(one)
    assert (got[OTHER]["review"], got[nfd("taˊn˙ñɪtan")]["review"]) == ("ed", "mz")
    assert not got[OTHER]["auto"]


def test_a_spelling_with_a_sense_of_its_own_is_not_only_the_name(one):
    say(one, {"form": nfd("taˊn˙ñɪn"), "word": MAIN, "gloss": "an enemy"})
    entry(one, "people:koryak", aliases=[(MAIN, True, "ckt")])
    assert nfd("taˊn˙ñɪn") not in forms(one)


def test_what_the_entry_lists_itself_stands(one):
    entry(one, "people:koryak", aliases=[(MAIN, True, "ckt"), (OTHER, "no", "ckt")])
    got = forms(one)
    assert not got[OTHER]["auto"] and not got[OTHER]["of"]


def test_a_cards_word_has_its_spellings_too(one):
    entry(one, "people:koryak")
    entry(one, "people:russians")
    p = one / "edition/entities/disambig/tannin.md"
    p.parent.mkdir()
    p.write_text("# disambig:tannin\n\n- by: ed\n- review: ed\n- members: people:koryak people:russians\n\n"
                 f"## forms\n\n| form | lang |\n|---|---|\n| {MAIN} | ckt |\n", encoding="utf-8")
    cards = E.disambiguations(E.alias_index(E.load(one)))
    assert set(cards) == {"disambig:tannin"}
    assert set(cards["disambig:tannin"]["forms"]) == {MAIN, OTHER, MANY}


def test_an_unread_spelling_of_a_cards_word_links_to_the_card_as_a_models(one):
    """The card is the editor's, that this is a spelling of its word is not yet: `#llm`,
    and the card's own spellings are no less approved for it."""
    many = nfd("taˊn˙ñɪtan")
    say(one, {"form": many, "word": MAIN}, by=A)
    for i in ("people:koryak", "people:russians"):
        entry(one, i, aliases=[(MAIN, "no", "ckt")])
    idx = E.alias_index(E.load(one))
    ours, main = E.match(many, idx) + E.match(MAIN, idx)
    assert ours["disambig"] == main["disambig"] != ""
    assert (E.rank_of([ours]), E.rank_of([main])) == ("#llm", "#mz")
    (card,) = E.disambiguations(idx).values()
    assert card["approved"] and not card["clash"] and many in card["forms"]


def test_a_word_the_other_book_has_reaches_that_words_entry(one, two):
    theirs, plural = nfd("та́н̀ӈын"), nfd("та́н̀ӈыт")
    say(two, {"form": theirs, "same_as": f"chukchi:{MAIN}", "gloss": "врагъ"},
        {"form": plural, "word": theirs, "tags": "plural"})
    for root in (one, two):
        entry(root, "people:koryak")
        p = root / "edition/entities/people/koryak.md"
        p.write_text(p.read_text(encoding="utf-8").replace(
            "## gloss", "## aliases: chukchi\n\n| form | lang | auto | note |\n|---|---|---|---|\n"
            f"| {MAIN} | ckt | yes | |\n\n## gloss"), encoding="utf-8")
    assert set(forms(two)) == {theirs, plural}
    assert set(forms(one)) == {MAIN, OTHER, MANY}


def test_a_persons_name_in_the_other_book_may_be_anothers(one, two):
    theirs = nfd("та́н̀ӈын")
    say(two, {"form": theirs, "same_as": f"chukchi:{MAIN}"})
    entry(two, "person:tannin", aliases=[(MAIN, True, "ckt")])
    assert theirs not in forms(two, "person:tannin")


def test_a_spelling_of_an_entrys_name_needs_no_language_ruled(one):
    """It is the name's, once the editor has approved it: the entry says it."""
    entry(one, "place:uelen", aliases=[(nfd("Uweˊlen"), True, "ckt")])
    table = ("| form | word |\n| Uwe'len | |\n| ke'let | Uwe'len |")
    assert add(one, table) == 1
    assert add(one, table, by="ed") == 0
    assert forms(one, "place:uelen")[nfd("keˊlet")]["lang"] == "ckt"


def test_a_spelling_the_entrys_own_already_reaches_is_not_lent(one):
    """A name reaches its capitalized form, at its own approval: an unread row for that
    takes nothing from it."""
    low, high = nfd("keˊlet"), nfd("Keˊlet")
    say(one, {"form": low}, {"form": high, "word": low}, by=A)
    entry(one, "people:koryak", aliases=[(low, True, "ckt")])
    assert high not in forms(one)
    (hit,) = E.match(high, E.alias_index(E.load(one)))
    assert hit["approved"]


NAME, SPELT = nfd("Uweˊlen"), nfd("keˊlet")


@pytest.fixture
def filed(one):
    """Two words the book prints, one filed under the other."""
    say(one, {"form": NAME}, {"form": SPELT, "word": NAME})
    return one


def test_a_spelling_the_dictionary_files_under_a_listed_name_is_refused(filed):
    """It would be said twice, and the two could differ."""
    entry(filed, "people:koryak", aliases=[("{Uwe'len}", True, "ckt"), ("{ke'let}", True, "ckt")])
    (e,) = E.check(filed)["errors"]
    assert SPELT in e and NAME in e and "dictionary" in e


def test_a_spelling_whose_name_the_entry_does_not_list_is_its_own(filed):
    entry(filed, "people:koryak", aliases=[("{ke'let}", True, "ckt")])
    assert not E.check(filed)["errors"]


def test_a_card_lists_a_spelling_once_too(filed):
    entry(filed, "people:koryak")
    entry(filed, "people:russians")
    p = filed / "edition/entities/disambig/uwelen.md"
    p.parent.mkdir()
    p.write_text("# disambig:uwelen\n\n- by: ed\n- review: ed\n"
                 "- members: people:koryak people:russians\n\n## forms\n\n| form | lang |\n"
                 "|---|---|\n| {Uwe'len} | ckt |\n| {ke'let} | ckt |\n\n"
                 "## gloss\n\nx\n", encoding="utf-8")
    (e,) = E.check(filed)["errors"]
    assert SPELT in e and "uwelen.md" in e


def test_entity_alias_sends_such_a_spelling_to_the_dictionary(filed, capsys):
    from harness.cli import main
    p = entry(filed, "people:koryak", aliases=[("{Uwe'len}", True, "ckt")])
    before = p.read_text()
    assert main(["entity", "alias", "people:koryak", "{ke'let}", "--lang", "ckt", "--by", "ed",
                 "--commit", "--root", str(filed)]) == 2
    assert "dictionary" in capsys.readouterr().err
    assert p.read_text() == before
