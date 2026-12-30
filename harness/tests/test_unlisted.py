"""Which entry a name means on its line, and which names no entry covers."""
from __future__ import annotations

import pytest

from harness import questions as Q
from harness import rulings
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, nfd, ruled, stores
from harness.unlisted import unlisted

REF = "1-021"


def told(root, *lines: str, ref: str = REF) -> None:
    stores(root, ref, [("MainZone-P", lines_at([nfd(t) for t in lines]))])


def names(root, refs=None) -> dict[str, dict]:
    return {r["form"]: r for r in unlisted(root, refs)}


# ------------------------------------------------ which entry it is, on this line

def test_a_name_marked_as_meaning_other_things_is_asked_about_on_its_line(tmp_path):
    entry(tmp_path, "taxon:ursus", canonical="Ursus", aliases=[("bear", False)])
    told(tmp_path, "the bear came near the camp,", "and they bear the load home.")
    got = Q.ask(tmp_path, [REF], ("which_entry",))["which_entry"]
    assert [(r["ref"], r["form"], r["entries"]) for r in got] == [(REF, "bear", "taxon:ursus")] * 2
    assert [r["row"] for r in got] == [f"{r['line']}/bear" for r in got]
    ruled(tmp_path, "entity_link", f"{got[0]['line']} | bear | taxon:ursus",
          f"{got[1]['line']} | bear | none")
    assert Q.ask(tmp_path, [REF], ("which_entry",)) == {"which_entry": []}


def test_a_word_in_small_letters_is_no_name_the_entry_writes_with_a_capital(tmp_path):
    """«Носъ» is a cape and «носъ» a nose; a Russian spelling reaches both, for an adjective
    made of a name is written small."""
    entry(tmp_path, "land:cape", canonical="Cape", aliases=[(nfd("Носъ"), False, "ru")])
    told(tmp_path, "Ушли на Носъ, далеко.", "Ударилъ его по носу, и ушелъ.")
    got = Q.ask(tmp_path, [REF], ("which_entry",))["which_entry"]
    assert [r["form"] for r in got] == [nfd("Носъ")]


def test_a_name_only_waiting_for_its_entry_to_be_approved_is_not_asked(tmp_path):
    entry(tmp_path, "place:markova", review="mz", canonical="Markova",
          aliases=[("Markova", True)])
    told(tmp_path, "the fair at Markova is large")
    assert Q.ask(tmp_path, [REF], ("which_entry",)) == {"which_entry": []}


# ------------------------------------------------------ a name no entry covers

def test_a_name_in_the_text_with_no_entry_is_asked_once_for_the_book(tmp_path):
    told(tmp_path, "He met Stadukhin at the fair.", "His men were there, Stadukhin’s.")
    told(tmp_path, "And so Stadukhin went home.", ref="1-022")
    got = names(tmp_path)
    assert set(got) == {"Stadukhin"}
    assert (got["Stadukhin"]["ref"], got["Stadukhin"]["count"]) == (REF, 3)
    assert got["Stadukhin"]["line"].startswith("mz_1-021") or REF in got["Stadukhin"]["line"]
    assert Q.ask(tmp_path, [REF], ("no_entry",))["no_entry"][0]["row"] == "/Stadukhin"


def test_an_entrys_own_spelling_is_covered(tmp_path):
    entry(tmp_path, "person:stadukhin", aliases=[("Stadukhin", True)])
    told(tmp_path, "He met Stadukhin at the fair.")
    assert not names(tmp_path)


def test_names_printed_together_are_one_name(tmp_path):
    told(tmp_path, "He met Michael Stadukhin near Thick Cape, and a cape is thick.")
    assert set(names(tmp_path)) == {"Michael Stadukhin", "Thick Cape"}


@pytest.mark.parametrize("line", [
    "They came home. Reindeer were many, and reindeer are fat.",   # a sentence's head
    "They told the Chief, and the chief went.",                    # a word the book also prints small
    "They were many (see Chapter IV, and the chapter after).",     # a reference
    "THE CHUKCHEE AND THE KORYAK.",                                # a heading's capitals
    "They cried “Never!” and said never again.",                   # speech
    "Онъ всталъ. — Отдолби, — сказалъ онъ.",                       # and Russian speech
    "Тогда Га-га-га и Обыскалъ-ли онъ.",
])
def test_a_capital_that_makes_no_name_is_not_asked(tmp_path, line):
    told(tmp_path, line)
    assert not names(tmp_path)


def test_a_latin_name_is_asked_whole(tmp_path):
    told(tmp_path, "They eat it raw. Hedysarum obscurum is dug in spring.")
    got = names(tmp_path)
    assert set(got) == {"Hedysarum obscurum"} and got["Hedysarum obscurum"]["why"] == "latin"


@pytest.mark.parametrize("line, name", [
    ("They went to St. Petersburg in spring.", "St. Petersburg"),
    ("The bay is called Baron Korff’s Bay.", "Baron Korff’s Bay"),
    ("The camp Karbaschan⁴ Small is small.", "Karbaschan"),            # a note's mark ends it
    ("They stood by Korff Bay. He saw what he saw.", "Korff Bay"),      # and a sentence
    ("¹ Even Stadukhin, who came, was even there.", "Stadukhin"),   # a note's head is one too
    ("It was seen by J. Ross there.", "J. Ross"),
    ("They met Mr. W. F. Dody there.", "Mr. W. F. Dody"),
    ("They came to a cape.¹ This Kobelev saw, and this he told.", "Kobelev"),
    ("They live at Kolymsk (“Never mind,” in the tale).²", "Kolymsk"),
])
def test_a_name_is_as_the_book_prints_it(tmp_path, line, name):
    told(tmp_path, line)
    assert set(names(tmp_path)) == {name}


@pytest.mark.parametrize("line, name", [
    ("They told it so. Priklonskiy wrote it down.", "Priklonskiy"),
    ("They eat a goose (Anser albifrons) in spring.", "Anser albifrons"),
    ("They eat a fish (O. lagocephalus) in spring.", "O. lagocephalus"),
    ("The traveller Nordenskiöld wrote it down.", "Nordenskiöld"),
])
def test_a_name_no_dictionary_has_needs_no_better_place(tmp_path, line, name):
    told(tmp_path, line)
    ruled(tmp_path, "language", "Nordenskiöld | none")
    assert set(names(tmp_path)) == {nfd(name)}


def test_the_cases_of_a_russian_name_are_one_question(tmp_path):
    told(tmp_path, "Пришелъ онъ къ Кукульпыну, и Кукульпынъ всталъ.",
         "Было это у Кукульпына.")
    got = names(tmp_path)
    assert set(got) == {"Кукульпынъ"} and got["Кукульпынъ"]["count"] == 3
    assert set(got["Кукульпынъ"]["spellings"].split(" · ")) == {"Кукульпыну", "Кукульпына"}


def test_needs_no_entry_holds_for_the_whole_book(tmp_path):
    told(tmp_path, "He met Stadukhin at the fair.")
    ruled(tmp_path, "entity_link", " | Stadukhin | none")
    assert not names(tmp_path)
    got = rulings.dead(tmp_path, [REF])
    assert got["summary"]["entity_link"] == "1/1 live" and not got["dead"]


def test_the_answer_stops_counting_once_an_entry_has_the_name(tmp_path):
    told(tmp_path, "He met Stadukhin at the fair.")
    ruled(tmp_path, "entity_link", " | Stadukhin | none")
    entry(tmp_path, "person:stadukhin", aliases=[("Stadukhin", True)])
    (dead,) = rulings.dead(tmp_path, [REF])["dead"]
    assert dead["kind"] == "entity_link" and "person:stadukhin" in dead["why"]


def test_a_whole_book_row_says_none_and_nothing_else(tmp_path):
    with pytest.raises(rulings.Malformed, match="an entry's spelling"):
        ruled(tmp_path, "entity_link", " | Stadukhin | person:stadukhin")


def test_a_word_the_dictionary_calls_a_place_is_asked(tmp_path):
    told(tmp_path, "they came to Čeˊwin and to Nuˊlu")
    ruled(tmp_path, "language", "Čeˊwin | ckt", "Nuˊlu | ckt")
    ruled(tmp_path, "dictionary",
          "Čeˊwin | | | a village of the Maritime Chukchee on the Pacific coast",
          "Nuˊlu | | | a male name")
    got = names(tmp_path)
    assert set(got) == {nfd("Čeˊwin")} and got[nfd("Čeˊwin")]["why"] == "dictionary"


def test_a_word_with_an_entrys_name_for_its_meaning_is_asked_with_the_entry(tmp_path):
    entry(tmp_path, "taxon:canis-lupus", canonical="Canis lupus", aliases=[("wolf", True)])
    told(tmp_path, "the word is Êˊᵋhɪlhɪn")
    ruled(tmp_path, "language", "Êˊᵋhɪlhɪn | ckt")
    ruled(tmp_path, "dictionary", "Êˊᵋhɪlhɪn | | wolf | ")
    (got,) = unlisted(tmp_path)
    assert got["entries"] == "taxon:canis-lupus"


def test_a_word_spelt_like_an_entry_but_for_its_marks_is_asked_with_it(tmp_path):
    entry(tmp_path, "people:kerek", canonical="Kerek", aliases=[("Kerek", True)])
    told(tmp_path, "he went to the Keˊrek, and the Kerek paid; a keˊrek of wood")
    ruled(tmp_path, "language", "Keˊrek | ckt", "keˊrek | ckt")
    ruled(tmp_path, "dictionary", "Keˊrek | | | the eastern branch of the Koryak",
          "keˊrek | | | a wooden spoon")
    (got,) = unlisted(tmp_path)
    assert (got["form"], got["count"], got["entries"]) == (nfd("Keˊrek"), 1, "people:kerek")


def test_a_spelling_an_entry_has_for_another_book_only_is_asked_with_it(tmp_path):
    entry(tmp_path, "river:kolyma", aliases=[])
    p = tmp_path / "edition/entities/river/kolyma.md"
    p.write_text(p.read_text().replace("## gloss", """## aliases: other-book

| form | lang | auto | note |
|---|---|---|---|
| Kolyma | | yes | |

## gloss"""))
    told(tmp_path, "they went to the Kolyma in spring, by a kolyma road")
    (got,) = unlisted(tmp_path)
    assert got["count"] == 1, "a place is not printed small"
    assert (got["form"], got["why"], got["entries"]) == ("Kolyma", "other book", "river:kolyma")


def test_only_the_pages_named_are_asked(tmp_path):
    told(tmp_path, "He met Stadukhin at the fair.")
    told(tmp_path, "He met Trifonov at the fair.", ref="1-022")
    assert set(names(tmp_path, ["1-022"])) == {"Trifonov"}


def test_a_name_is_in_one_script(tmp_path):
    """A table prints a place's two names side by side."""
    told(tmp_path, "They call it Shoudon Лаудонъ there.")
    assert set(names(tmp_path)) == {"Shoudon", "Лаудонъ"}


def test_a_notes_mark_does_not_hide_the_name_it_follows(tmp_path):
    told(tmp_path, "He went to Stadukhin⁴) there.")
    assert rulings.stands(tmp_path, "", "Stadukhin") and not rulings.stands(tmp_path, "", "Stadukh")
