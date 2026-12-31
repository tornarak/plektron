"""The rulings database (`harness/rulings_db.py`): what goes in, what is refused, and that
it goes to the git remote and back whole."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unicodedata
from collections.abc import Collection
from pathlib import Path

import pytest

from harness import rulings, text
from harness import rulings_db as db
from harness.cli import main
from harness.names import key_of
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")

LINES = ["They came to Uweˊlen in the spring.",
         "The keˊlet, or spirits, went there.",
         "One Keˊlet, a spirit, stayed with a keˊlet-wife.",
         "He called Toy to the dogs."]
A = "model:a"


@pytest.fixture
def book(tmp_path: Path) -> Path:
    return made(tmp_path)


def made(tmp_path: Path) -> Path:
    """A workspace of one book, `chukchi`, with its database made."""
    (tmp_path / "workspace.json").write_text("{}")
    root = tmp_path / "one"
    root.mkdir()
    (root / "project.json").write_text('{"stem": "chukchi", "native_langs": ["ckt", "kpy", "ypk"]}')
    stores(root, "1-021", [("MainZone-P", lines_at([nfd(t) for t in LINES]))])
    assert run(root, "create", "--commit") == 0
    return root


def run(root: Path, *argv: str) -> int:
    return main(["ruling", *argv, "--root", str(root)])


def batch(root: Path, *tables: str, name: str = "b.md") -> str:
    """A batch file: each table a header and its rows, as an agent writes them."""
    out = []
    for t in tables:
        head, *rows = t.strip().splitlines()
        out.append("\n".join([head, "|" + "---|" * (head.count("|") - 1), *rows]))
    p = root / name
    p.write_text("\n\n".join(out) + "\n", encoding="utf-8")
    return str(p)


UWELEN = '''| form | lang | note |
| Uwe'len | ckt | "They came to {Uwe'len}" |'''
SPIRITS = '''| form | lang | note |
| ke'let | ckt | "or spirits, went there" |
| Ke'let | ckt | "a spirit, stayed with" |'''
MEANS = '''| form | word | gloss | description | note |
| ke'let | | spirits | the plural | |
| Ke'let | ke'let | a spirit | | |'''


def add(root: Path, *tables: str, by: str = A) -> int:
    return run(root, "add", batch(root, *tables), "--by", by, "--commit")


def right(root: Path, *names: str, by: str = "model:c") -> int:
    """A coordinator reads these language rows over and finds them right."""
    said = "| table | row | says |\n" + "\n".join(f"| language | {n} | right |" for n in names)
    return run(root, "review", "--answers", batch(root, said, name="read.md"), "--by", by,
               "--commit")


def rows(root: Path, table: str) -> dict:
    return {r["form"]: r for r in db.read(root, table)}


def test_a_batch_goes_in_proposed_with_its_forms_as_printed(book):
    assert add(book, UWELEN) == 0
    assert db.read(book, "language") == [
        {"book": "chukchi", "form": nfd("Uweˊlen"), "lang": "ckt", "by": A,
         "review": "mz", "note": nfd('"They came to Uweˊlen"')}]


def test_nothing_is_written_without_commit(book):
    assert run(book, "add", batch(book, UWELEN), "--by", A) == 0
    assert db.read(book, "language") == []


@pytest.mark.parametrize("table, why", [
    ('| form | lang | note |\n| Uweˊlen | ckt | "They came to" |', "typed"),
    ('| form | lang | note |\n| Uwe\'len | chukchee | "They came to {Uwe\'len}" |', "langs.py"),
    ('| form | lang | note |\n| Uwe\'len | niv | "They came to {Uwe\'len}" |', "native_langs"),
    ('| form | lang | note |\n| Uwe\'len | ckt | it looks Chukchee |', "quotes nothing"),
    ("| form | word | gloss | description | note |\n| Uwe'len | | | a village | |", "no language"),
    ("| form | part | note |\n| ke'let-wife | husband | |", "hyphen-joined"),
    ("| form | colour |\n| Uwe'len | red |", "no table"),
])
def test_a_bad_row_refuses_the_whole_batch(book, capsys, table, why):
    assert add(book, SPIRITS, table) == 1
    assert why in capsys.readouterr().out
    assert db.read(book, "language") == []


@pytest.mark.parametrize("row, why", [
    ("| ke'let | | the dead | | |", "not the book's words"),
    ("| ke'let | | | | |", "says nothing"),
    ("| ke'let | Ke'let | | | |", "itself a spelling"),
    ("| Ke'let | Uwe'len | | | |", "no row"),
])
def test_a_meaning_is_the_books_and_points_at_a_word(book, capsys, row, why):
    assert add(book, SPIRITS, UWELEN) == 0
    head = "| form | word | gloss | description | note |\n"
    first = head + "| ke'let | | spirits | | |"
    if row.startswith("| ke'let"):
        first = head + "| Ke'let | ke'let | a spirit | | |"
        # `Ke'let` can only be a spelling once its word has a row.
        if "Ke'let |" in row:
            assert add(book, MEANS) == 0
            capsys.readouterr()
            assert run(book, "change", batch(book, head + row), "--by", A, "--commit") == 1
            assert why in capsys.readouterr().out
            return
        assert add(book, head + row) == 1
    else:
        assert add(book, first) == 0
        capsys.readouterr()
        assert add(book, head + row) == 1
    assert why in capsys.readouterr().out


@pytest.mark.parametrize("cells,why", [
    ({"gloss": "вселенная"}, "gloss is Russian"),
    ({"gloss": "вселенная", "description": '"the universe"'}, ""),
    ({"gloss": "вселенная", "same_as": "other:x"}, ""),     # the other book says it
    ({"gloss": "вселенная", "word": "head", "tags": "plural"}, ""),
    ({"gloss": "the universe"}, "")])
def test_a_russian_gloss_has_its_english(cells, why):
    blank = dict.fromkeys((*db.columns("dictionary"),), "")
    rows = {(f,): {**blank, "form": f, "gloss": "a word"} for f in ("head",)}
    rows["x",] = {**blank, "form": "x", **cells}
    got = db._bad_words(rows, {("x",)}).get(("x",), "")
    assert why in got if why else not got


def test_a_row_is_named_as_it_is_listed_whether_or_not_a_page_prints_it_so(book):
    """`товарищъ скуки` stands in another case on every page: the row is there all the same."""
    phrase = unicodedata.normalize("NFD", "товарищъ скуки")
    got = db.write(book, {"language": [{"form": phrase, "lang": "ckt"}],
                          "dictionary": [{"form": phrase, "description": "a dull one"}]}, "model:a")
    assert not got["errors"], got
    named = db.row_name(book, "dictionary", {"form": phrase})
    r = {"form": f"{{{named}}}"}
    db.name_forms(book, "dictionary", r)
    assert r["form"] == phrase
    with pytest.raises(ValueError, match="names no word"):
        db.name_forms(book, "dictionary", {"form": "{tovaris_2q}"})


def test_a_spelling_that_repeats_its_words_gloss_is_blanked_without_a_word(book, capsys):
    head = "| form | word | gloss | description | note |\n"
    both = head + "| Ke'let | ke'let | spirits | | |\n| ke'let | | spirits | | |"
    assert add(book, SPIRITS, both) == 0
    assert "spirits" not in capsys.readouterr().out
    got = rows(book, "dictionary")
    assert (got[nfd("Keˊlet")]["gloss"], got[nfd("keˊlet")]["gloss"]) == ("", "spirits")
    assert add(book, both) == 0                            # the same answer, given again
    own = head + "| Ke'let | ke'let | spirits | a name | |"
    assert run(book, "change", batch(book, own), "--by", A, "--commit") == 0
    r = rows(book, "dictionary")[nfd("Keˊlet")]
    assert (r["gloss"], r["description"]) == ("spirits", "a name")


def test_a_word_with_no_meaning_yet_may_stand_for_its_spellings(book, capsys):
    head = "| form | word | gloss | description | note |\n"
    assert add(book, SPIRITS, head + "| ke'let | | | | |\n| Ke'let | ke'let | | | |") == 0
    capsys.readouterr()
    assert run(book, "change", batch(book, head + "| ke'let | Ke'let | | | |"), "--by", A,
               "--commit") == 1
    assert "itself a spelling" in capsys.readouterr().out


TAGGED = "| form | word | tags | gloss | description | note |\n"


def test_a_form_is_tagged_with_what_it_is_of_its_word(book, capsys):
    head = "| form | word | gloss | description | note |\n"
    assert add(book, SPIRITS, head + "| Ke'let | | a spirit | | |") == 0
    assert add(book, TAGGED + "| ke'let | Ke'let | #plural #Genitive | | | |") == 0
    r = rows(book, "dictionary")[nfd("keˊlet")]
    assert (r["word"], r["tags"], r["gloss"]) == (nfd("Keˊlet"), "genitive plural", "")
    capsys.readouterr()
    for tags, why in (("#plurel", "no tag plurel"), ("#dual #plural", "not both"),
                      ("#singular", "no tag singular")):
        assert run(book, "change", batch(book, TAGGED + f"| ke'let | Ke'let | {tags} | | | |"),
                   "--by", A, "--commit") == 1
        assert why in capsys.readouterr().out


def test_a_tag_alone_is_an_answer_and_is_not_asked_again(book):
    """A reader's "spirits" is no news of a form the table has as the plural of a spirit."""
    from harness.rulings import _news, dictionary, meaning, words_pending
    assert add(book, SPIRITS, TAGGED + "| ke'let | | plural | | | |") == 0
    assert nfd("keˊlet") not in {r["form"] for r in words_pending(book, ["1-021"])}
    held = dictionary(book)
    assert not _news({"meaning": "spirits"}, "ckt", meaning(held, nfd("keˊlet")))


def test_a_database_without_the_column_is_read_and_gets_it_with_the_first_tag(book):
    d = db.home(book)
    db._sql(d, "alter table dictionary drop column tags; call dolt_commit('-Am', 'as it was');")
    head = "| form | word | gloss | description | note |\n"
    has = lambda: "tags" in db._has(d)["dictionary"]
    assert add(book, SPIRITS, head + "| Ke'let | | a spirit | | |") == 0
    assert run(book, "change", batch(book, head + "| Ke'let | | spirit | | |"), "--by", A,
               "--commit") == 0
    assert db.review(book, "model:c", "dictionary", ["Ke'let"])["committed"]
    assert db.ratify(book, "dictionary", ["Ke'let"])["committed"]
    assert rows(book, "dictionary")[nfd("Keˊlet")]["tags"] == "" and not has()
    assert add(book, TAGGED + "| ke'let | Ke'let | plural | | | |") == 0
    assert has() and rows(book, "dictionary")[nfd("keˊlet")]["tags"] == "plural"
    assert run(book, "create", "--commit") == 0


def test_a_word_takes_a_longer_note_and_the_database_a_column_for_it(book):
    """Shown on the word's card, below what it means; its own forms go by key, and only
    the editor's yes to the row approves it."""
    from harness.rulings import dictionary, gloss_line
    d = db.home(book)
    db._sql(d, "alter table dictionary drop column remark; call dolt_commit('-Am', 'as it was');")
    assert add(book, SPIRITS, TAGGED + "| ke'let | | | spirits | | |") == 0
    said = "Said of a dog. " * 40 + "The drivers' {Uwe'len} is the same word."
    assert run(book, "change", batch(book, "| form | remark | note |\n" f"| ke'let | {said} | |"),
               "--by", A, "--commit") == 0
    m = dictionary(book)[nfd("keˊlet")]
    assert (m.gloss, m.approved) == ("spirits", False)
    assert m.remark == nfd("Said of a dog. " * 40 + "The drivers' Uweˊlen is the same word.")
    assert "dog" not in gloss_line(dictionary(book), m)
    assert db.ratify(book, "dictionary", ["ke'let"])["committed"]
    assert dictionary(book)[nfd("keˊlet")].approved


def test_the_same_answer_is_one_row_and_a_different_one_is_refused(book, capsys):
    assert add(book, UWELEN) == 0
    assert add(book, UWELEN, by="model:b") == 0
    assert rows(book, "language")[nfd("Uweˊlen")]["by"] == A
    capsys.readouterr()
    assert add(book, UWELEN.replace("ckt", "ypk"), by="model:b") == 1
    said = capsys.readouterr().out
    assert "ckt" in said and A in said and "ruling change" in said
    assert rows(book, "language")[nfd("Uweˊlen")]["lang"] == "ckt"


def test_the_same_meaning_described_in_other_words_is_the_same_answer(book, capsys):
    assert add(book, SPIRITS, MEANS) == 0
    assert add(book, MEANS.replace("the plural", "many of them"), by="model:b") == 0
    assert rows(book, "dictionary")[nfd("keˊlet")]["description"] == "the plural"
    assert add(book, MEANS.replace("| spirits |", "| or spirits |"), by="model:b") == 1
    assert "already ruled" in capsys.readouterr().out


def test_what_is_still_to_rule_is_asked_of_the_database(book):
    """An agent's rows count at once, though nobody has read them over."""
    from harness.rulings import words_pending
    lang = lambda: {r["form"]: r["lang"] for r in words_pending(book, ["1-021"])}
    assert lang()[nfd("Uweˊlen")] == ""
    assert add(book, UWELEN) == 0
    assert lang()[nfd("Uweˊlen")] == "ckt"


def test_a_word_the_encyclopedia_gives_a_language_may_be_given_a_meaning(book, capsys):
    from harness.tests.test_entities import entry
    means = "| form | word | gloss | description | note |\n| Uwe'len | | | a village | |"
    assert add(book, means) == 1
    assert "no language" in capsys.readouterr().out
    entry(book, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert add(book, means) == 0
    assert rows(book, "dictionary")[nfd("Uweˊlen")]["description"] == "a village"


def test_a_row_that_says_nothing_yet_is_filled_not_disputed(book):
    """A word has a row as soon as a spelling points at it, its meaning still to come."""
    head = "| form | word | gloss | description | note |\n"
    assert add(book, SPIRITS, head + "| ke'let | | | | |\n| Ke'let | ke'let | | | |") == 0
    assert add(book, head + "| ke'let | | spirits | | |", by="model:b") == 0
    got = rows(book, "dictionary")[nfd("keˊlet")]
    assert (got["gloss"], got["by"]) == ("spirits", "model:b")
    assert add(book, head + "| ke'let | | a spirit | | |") == 1


def test_one_place_is_ruled_by_its_line(book):
    here = ('| line | form | lang | note |\n'
            '| mz_1-021_l1_4 | Toy | mul | "He called Toy to the dogs" |')
    assert add(book, here) == 0
    r, = db.read(book, "language_here")
    assert (r["line"], r["form"], r["lang"]) == ("mz_1-021_l1_4", "Toy", "mul")
    assert add(book, "| form | word | gloss | description | note |\n"
                     "| Toy | | | a dog's name | |") == 0       # ruled there, so glossed
    assert add(book, here.replace("l1_4", "l1_1")) == 1


def test_a_compound_keeps_what_is_not_native(book):
    assert add(book, "| form | part | note |\n| ke'let-wife | wife | wife is English |") == 0
    assert db.read(book, "compound")[0]["part"] == "wife"


# --- the tables about a place, a word or a page turn -----------------------------------

@pytest.fixture
def two(book: Path) -> Path:
    """The same book with a page before its own, and a misprint on it."""
    stores(book, "1-020", [("MainZone-P", lines_at(["They drove teh herd to-",
                                                    "day, and came home."]))])
    return book


def one(root: Path, table: str) -> dict:
    (r,) = db.read(root, table)
    return r


def test_each_of_the_other_tables_takes_a_batch(two):
    """One file, a table of each kind, every key as an agent writes it."""
    (two / "edition/entities/people").mkdir(parents=True)
    entry(two, "people:spirits", aliases=[("X", False)])
    assert add(two,
               "| line | form | entity | note |\n"
               "| mz_1-021_l1_2 | ke'let | people:spirits | of {Uwe'len} |",
               "| line | printed | corrected | note |\n| mz_1-020_l1_1 | teh | the | |",
               "| first | second | note |\n| mz_1-021_l1_1 | mz_1-021_l1_2 | |",
               "| first | last | kind | seen | note |\n"
               "| mz_1-021_l1_1 | mz_1-021_l1_4 | quote | 0123456789 | |",
               "| word | ruling | note |\n| to-day | keep | |",
               "| page | ruling | note |\n| 1-021 | fresh | a new sentence |",
               "| line | note |\n| mz_1-021_l1_4 | runs on |") == 0
    got = one(two, "entity_link")
    assert (got["form"], got["entity"], got["note"], got["review"]) == (
        nfd("keˊlet"), "people:spirits", nfd("of Uweˊlen"), "mz")
    assert one(two, "misprint")["corrected"] == "the"
    assert one(two, "band")["seen"] == "0123456789"
    assert one(two, "hyphen")["ruling"] == "keep"
    for table in db.FINGERPRINTED:
        assert len(one(two, table)["seen"]) == 10, table
    assert rulings.errata(two) and rulings.transpositions(two) and rulings.blocks(two)
    assert rulings.hyphens(two) == {"to-day": False} and rulings.seams(two)["1-021"]
    assert rulings.note_runovers(two) and rulings.occurrences(two)


@pytest.mark.parametrize("table, why", [
    ("| line | form | entity | note |\n| mz_1-021_l1_2 | ke'let | people:gone | |",
     "no entry people:gone"),
    ("| line | printed | corrected | note |\n| mz_1-020_l1_2 | teh | the | |", "0 times"),
    ("| first | second | note |\n| mz_1-021_l1_1 | mz_1-021_l1_3 | |", "not the line after"),
    ("| first | second | note |\n| mz_1-021_l1_1 | mz_1-021_l1_2 | |\n"
     "| mz_1-021_l1_2 | mz_1-021_l1_3 | |", "transposed twice"),
    ("| first | last | kind | seen | note |\n"
     "| mz_1-021_l1_1 | mz_1-021_l1_4 | verse | 0123456789 | |", "kind"),
    ("| first | last | kind | note |\n| mz_1-021_l1_1 | mz_1-021_l1_4 | quote | |", "seen"),
    ("| word | ruling | note |\n| today | keep | |", "a hyphenated word"),
    ("| page | ruling | note |\n| 1-021 | fresh | |", "says why"),
    ("| line | note |\n| mz_1-021_l1_9 | |", "no line"),
])
def test_a_row_that_could_not_apply_is_refused(two, capsys, table, why):
    assert add(two, table) == 1
    assert why in capsys.readouterr().out


def test_a_words_capitals_are_no_second_word(two):
    head = "| word | ruling | note |\n"
    assert add(two, head + "| To-day | keep | |") == 0
    assert add(two, head + "| to-day | keep | |") == 0          # the same answer
    assert add(two, head + "| to-day | close | |") == 1
    assert run(two, "change", batch(two, head + "| to-day | close | |"), "--by", "ed",
               "--commit") == 0
    r = one(two, "hyphen")
    assert (r["word"], r["ruling"], r["review"]) == ("To-day", "close", "ed")


def test_a_ruling_whose_text_has_moved_is_listed_until_it_is_made_again(two):
    from harness.text import book
    row = "| first | second | note |\n| mz_1-021_l1_1 | mz_1-021_l1_2 | |"
    moved = lambda: [m["kind"] for m in rulings.dead(two, ["1-020", "1-021"])["moved"]]
    assert add(two, row) == 0
    assert moved() == []
    alto = next((two / "gt" / "ocr").glob("*1-021.xml"))
    alto.write_text(alto.read_text().replace("in the spring", "in the autumn"))
    book.cache_clear() if hasattr(book, "cache_clear") else None
    assert moved() == ["line_swap"]
    assert add(two, row, by="model:b") == 0 and moved() == ["line_swap"]   # no new answer
    assert run(two, "change", batch(two, row), "--by", "model:b", "--commit") == 0
    assert moved() == []


# --- a link, and the entries there were when it was ruled --------------------------------

KELET = "| line | form | entity | note |\n| mz_1-021_l1_2 | {ke'let} | none | |"


def asked_again(root: Path) -> list[tuple[str, str]]:
    return [(m["key"].split()[-1], m["seen"]) for m in
            rulings.dead(root, ["1-020", "1-021"])["moved"] if m["kind"] == "entity_link"]


def test_a_link_is_listed_when_an_entry_is_made_that_its_word_could_mean(two):
    """The village on 1-053, ruled `none` because it had no entry."""
    entry(two, "being:kele", aliases=[("keˊlet", False)])
    assert add(two, KELET) == 0
    assert one(two, "entity_link")["seen"] == "being:kele" and asked_again(two) == []
    entry(two, "people:others", aliases=[("Uweˊlen", True)])             # another word's
    assert asked_again(two) == []
    entry(two, "place:kelet", aliases=[("keˊlet", False)], review="mz")  # nobody's read it
    assert asked_again(two) == [(nfd("keˊlet"), "being:kele -> being:kele place:kelet")]
    assert run(two, "check") == 0                                       # it only reports
    assert add(two, KELET, by="model:b") == 0 and asked_again(two)      # no new answer
    assert run(two, "change", batch(two, KELET), "--by", "model:b", "--commit") == 0
    assert asked_again(two) == []


def test_a_link_ruled_where_no_entry_had_the_word_is_listed_too(two):
    assert add(two, KELET) == 0
    assert one(two, "entity_link")["seen"] == "none"
    entry(two, "place:kelet", aliases=[("keˊlet", False)])
    assert asked_again(two) == [(nfd("keˊlet"), "none -> place:kelet")]
    # The editor's yes to it as it stands is an answer given now.
    assert run(two, "answer", "entity_link", "mz_1-021_l1_2/ke'let", "--commit") == 0
    assert asked_again(two) == [] and one(two, "entity_link")["by"] == A


def test_an_entry_gone_renamed_or_named_by_the_link_is_no_news(two):
    entry(two, "being:kele", aliases=[("keˊlet", False)])
    entry(two, "place:kelet", aliases=[("keˊlet", False)])
    named = entry(two, "people:spirits", aliases=[("X", False)])
    assert add(two, KELET.replace("none", "people:spirits")) == 0
    named.unlink()
    entry(two, "people:spirits", aliases=[("X", False), ("keˊlet", False)])
    assert asked_again(two) == []                       # what it names has the word now
    (two / "edition/entities/place/kelet.md").unlink()
    assert asked_again(two) == []
    (two / "edition/entities/being/kele.md").unlink()
    entry(two, "being:spirit", aliases=[("keˊlet", False)])
    assert db.renamed(two, "being:kele", "being:spirit") == 0           # no link names it
    assert one(two, "entity_link")["seen"] == "being:spirit place:kelet"
    assert asked_again(two) == []


def test_a_name_that_needs_no_entry_is_dead_once_it_has_one_and_not_moved(two):
    assert add(two, "| line | form | entity | note |\n| | Toy | none | a dog |") == 0
    assert one(two, "entity_link")["seen"] == ""
    entry(two, "taxon:dog", aliases=[("Toy", True)])
    assert asked_again(two) == []
    assert [d["key"] for d in rulings.dead(two, ["1-020", "1-021"])["dead"]] == ["/Toy"]


def test_an_older_databases_links_are_given_the_entries_of_today(two):
    """Once, and nothing else of any row is touched."""
    entry(two, "being:kele", aliases=[("keˊlet", False)])
    assert add(two, KELET, "| line | form | entity | note |\n| | Toy | none | a dog |") == 0
    now, d = db.read(two, "entity_link"), db.home(two)
    older = "alter table entity_link drop column seen; call dolt_commit('-Am', 'as it was');"
    has = lambda: "seen" in db._has(d)["entity_link"]
    db._sql(d, older)
    assert [r["seen"] for r in db.read(two, "entity_link")] == ["", ""]
    assert asked_again(two) == []                       # nothing is known of then
    assert db.ratify(two, "entity_link", ["/Toy"])["committed"] and not has()
    assert run(two, "create", "--commit") == 0
    was = [{**r, "review": "ed"} if r["form"] == "Toy" else r for r in now]
    assert db.read(two, "entity_link") == was
    said = lambda: db.log(two, "entity_link", "mz_1-021_l1_2/ke'let")
    before = said()
    assert run(two, "create", "--commit") == 0 and said() == before
    db._sql(d, older)                                   # or with the first link written
    assert add(two, KELET.replace("l1_2", "l1_3")) == 0
    assert has() and [r["seen"] for r in db.read(two, "entity_link")] == [
        "", "being:kele", "being:kele"]


def test_the_editors_single_rulings_go_in_at_once(two, capsys):
    """A misprint, a page turn and a swap of lines: the row, ratified."""
    teh = lambda to, *more: run(two, "answer", "misprint", "1-020/teh", "--set",
                                f"corrected={to}", *more)
    assert teh("the") == 0
    assert not rulings.errata(two)                                     # only shown
    assert teh("the", "--commit") == 0
    assert teh("ten", "--commit") == 0                                 # ruled again
    (e,) = rulings.errata(two).values()
    assert (e.corrected, e.rank, e.by) == ("ten", "#gt", "ed")
    assert run(two, "answer", "page_join", "1-021", "--set", "ruling=fresh", "--note",
               "a new sentence", "--commit") == 0
    assert rulings.seams(two) == {"1-021": ("fresh", "ed", "a new sentence")}
    pair = ("mz_1-021_l1_1", "mz_1-021_l1_2")
    assert run(two, "answer", "line_swap", "/".join(pair), "--set", "note=", "--commit") == 0
    assert list(rulings.transpositions(two)) == [("1-021", *pair)]


@pytest.mark.parametrize("table, batch_, name", [
    ("misprint", "| line | printed | corrected | note |\n| mz_1-020_l1_1 | teh | the | |",
     "mz_1-020_l1_1/teh"),
    ("line_swap", "| first | second | note |\n| mz_1-021_l1_1 | mz_1-021_l1_2 | |",
     "mz_1-021_l1_1/mz_1-021_l1_2"),
    ("hyphen", "| word | ruling | note |\n| to-day | keep | |", "to-day"),
    ("page_join", "| page | ruling | note |\n| 1-021 | fresh | new |", "1-021"),
])
def test_a_row_of_any_table_is_named_as_it_is_listed(two, capsys, table, batch_, name):
    assert add(two, batch_) == 0
    capsys.readouterr()
    assert run(two, "list", table) == 0 and name in capsys.readouterr().out
    assert run(two, "answer", table, name, "--commit") == 0
    assert run(two, "log", table, name) == 0
    assert "ratified" in capsys.readouterr().out
    assert run(two, "withdraw", table, name, "--by", "ed", "--commit") == 0
    assert db.read(two, table) == []


def test_change_moves_a_proposed_row_and_the_first_answer_stays_in_the_log(book, capsys):
    assert add(book, UWELEN) == 0
    new = batch(book, UWELEN.replace("ckt", "ypk"))
    assert run(book, "change", new, "--by", "model:b", "--commit") == 0
    r = rows(book, "language")[nfd("Uweˊlen")]
    assert (r["lang"], r["by"], r["review"]) == ("ypk", "model:b", "mz")
    capsys.readouterr()
    assert main(["ruling", "log", "language", "Uwe'len", "--json", "--root", str(book)]) == 0
    got = json.loads(capsys.readouterr().out)
    assert [(h["lang"], h["by"]) for h in got] == [("ckt", A), ("ypk", "model:b")]


def test_change_leaves_a_column_the_table_leaves_out(book):
    assert add(book, SPIRITS, MEANS) == 0
    t = batch(book, "| form | description |\n| ke'let | many spirits |")
    assert run(book, "change", t, "--by", A, "--commit") == 0
    r = rows(book, "dictionary")[nfd("keˊlet")]
    assert (r["gloss"], r["description"]) == ("spirits", "many spirits")


def test_change_of_a_row_not_there_is_refused(book, capsys):
    assert run(book, "change", batch(book, UWELEN), "--by", A, "--commit") == 1
    assert "no such row" in capsys.readouterr().out


def test_ratifying_leaves_who_made_it_and_shuts_the_row_to_models(book, capsys):
    assert add(book, UWELEN) == 0
    assert run(book, "answer", "language", "Uwe'len", "--commit") == 0
    r = rows(book, "language")[nfd("Uweˊlen")]
    assert (r["by"], r["review"]) == (A, "ed")
    new = batch(book, UWELEN.replace("ckt", "ypk"))
    assert run(book, "change", new, "--by", A, "--commit") == 1
    assert run(book, "withdraw", "language", "Uwe'len", "--by", A, "--commit") == 1
    assert "ratified" in capsys.readouterr().out
    assert run(book, "change", new, "--by", "ed", "--commit") == 0
    r = rows(book, "language")[nfd("Uweˊlen")]
    assert (r["lang"], r["by"], r["review"]) == ("ypk", "ed", "ed")


def test_withdrawing_a_word_its_spellings_name_is_refused(book, capsys):
    assert add(book, SPIRITS, MEANS) == 0
    assert run(book, "withdraw", "dictionary", "ke'let", "--by", A, "--commit") == 1
    assert "Ke'let" in capsys.readouterr().out
    assert run(book, "withdraw", "dictionary", "Ke'let", "ke'let", "--by", A, "--commit") == 0
    assert db.read(book, "dictionary") == []


def test_only_ed_or_a_named_model_may_be_the_maker(book):
    assert run(book, "add", batch(book, UWELEN), "--by", "bob", "--commit") == 2
    assert run(book, "add", batch(book, UWELEN), "--by", "unrecorded", "--commit") == 2
    assert run(book, "add", batch(book, UWELEN), "--by", "model:", "--commit") == 2


def test_making_the_tables_a_database_lacks_leaves_the_rest(book):
    assert add(book, UWELEN) == 0
    with db._alone(book) as d:
        db._sql(d, "drop table hyphen; call dolt_commit('-Am', 'an older database');")
    with pytest.raises(db.DbError, match="ruling create"):
        rulings.languages(book)
    assert run(book, "create", "--commit") == 0
    assert db.read(book, "hyphen") == [] and len(db.read(book, "language")) == 1


def test_a_key_in_another_form_of_unicode_is_the_same_key(book):
    row = lambda f: {"language": [{"form": f, "lang": "ckt", "note": ""}]}
    assert db.write(book, row("\u00ea"), A)["new"] == 1
    assert db.write(book, row("e\u0302"), A)["same"] == 1
    assert list(rows(book, "language")) == ["e\u0302"]


# --- the copy in the git repository ------------------------------------------------------

def git(at: Path, *argv: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           *argv], cwd=at, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def shared(book: Path, tmp_path_factory) -> tuple[Path, Path]:
    """The book in a git repository with a remote, and a clone of it elsewhere."""
    top, at = book.parent, tmp_path_factory.mktemp("remote")
    git(at, "init", "-q", "--bare", "hub.git")
    (top / ".gitignore").write_text("rulings/\n")
    for argv in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"],
                 ["remote", "add", "origin", str(at / "hub.git")],
                 ["push", "-q", "origin", "HEAD"]):
        git(top, *argv)
    git(at, "clone", "-q", "hub.git", "clone")
    return book, at / "clone" / "one"


def test_a_clone_fetches_the_rulings_with_their_history(shared, capsys):
    book, clone = shared
    assert add(book, UWELEN, SPIRITS, MEANS) == 0
    assert run(book, "answer", "language", "Uwe'len", "--commit") == 0
    branch = git(book, "rev-parse", "HEAD")
    assert run(book, "push") == 0                          # only says what would go
    assert "refs/dolt" not in git(book, "ls-remote", "origin")
    assert run(book, "push", "--commit") == 0
    assert git(book, "rev-parse", "HEAD") == branch and not git(book, "status", "--short",
                                                                "--untracked-files=no")
    assert run(clone, "create", "--commit") == 0
    assert {t: db.read(clone, t) for t in db.TABLES} == {t: db.read(book, t)
                                                         for t in db.TABLES}
    assert [e["review"] for e in db.log(clone, "language", "Uwe'len")] == ["mz", "ed"]


@pytest.mark.no_rulings_stand_in
def test_a_clone_is_never_given_an_empty_database_for_a_missing_one(shared, capsys):
    """Nobody has pushed: a book built now would look like a book with no rulings."""
    _, clone = shared
    assert main(["tei", "generate", "1-021", "--root", str(clone)]) != 0
    assert run(clone, "create", "--commit") == 2
    assert "holds no rulings" in capsys.readouterr().err
    assert not db.home(clone).exists()
    assert run(clone, "create", "--empty", "--commit") == 0
    assert db.read(clone, "language") == []


def test_two_copies_take_in_each_others_rows(shared, capsys):
    book, clone = shared
    assert add(book, UWELEN) == 0
    assert run(book, "push", "--commit") == 0 and run(clone, "create", "--commit") == 0
    assert add(book, SPIRITS) == 0 and add(clone, ODD.format("Uwe'len").replace(
        "mz_1-020_l1_2", "mz_1-021_l1_1")) == 0
    assert run(clone, "push", "--commit") == 0
    capsys.readouterr()
    assert run(book, "push", "--commit") == 2              # it would lose the other's
    assert "ruling pull" in capsys.readouterr().err
    assert db.pull(book, commit=False)["changes"] == 1 and not db.read(book, "as_printed")
    assert run(book, "pull", "--commit") == 0
    assert len(db.read(book, "as_printed")) == 1 and len(db.read(book, "language")) == 3
    assert run(book, "push", "--commit") == 0


def test_two_answers_to_one_question_are_not_merged(shared, capsys):
    book, clone = shared
    assert add(book, UWELEN) == 0
    assert run(book, "push", "--commit") == 0 and run(clone, "create", "--commit") == 0
    for at, lang in ((book, "ypk"), (clone, "kpy")):
        assert run(at, "change", batch(at, UWELEN.replace("ckt", lang)), "--by", A,
                   "--commit") == 0
    assert run(clone, "push", "--commit") == 0
    assert run(book, "pull", "--commit") == 2
    assert "differently" in capsys.readouterr().err
    assert rows(book, "language")[nfd("Uweˊlen")]["lang"] == "ypk"
    assert add(book, SPIRITS) == 0                         # and it is left fit to use


def test_every_table_says_what_it_judges(book, capsys):
    assert run(book, "about") == 0
    said = capsys.readouterr().out
    assert all(t in said for t in db.TABLES) and "one ruling per form" in said


def test_another_book_has_its_own_answer_and_is_shown_the_first(book, capsys):
    two = book.parent / "two"
    shutil.copytree(book, two)
    (two / "project.json").write_text('{"stem": "koryak", "native_langs": ["ckt", "kpy"]}')
    for p in (two / "gt").rglob("chukchi-*"):
        p.rename(p.with_name(p.name.replace("chukchi", "koryak")))
    assert add(book, UWELEN) == 0
    capsys.readouterr()
    assert add(two, UWELEN.replace("ckt", "kpy")) == 0
    said = capsys.readouterr().out
    assert "elsewhere" in said and "chukchi" in said and "ckt" in said
    assert [r["lang"] for r in db.read(book, "language")] == ["ckt"]
    assert [r["lang"] for r in db.read(two, "language")] == ["kpy"]


def test_a_checkout_of_the_repository_writes_to_the_one_database(book, tmp_path_factory):
    top = book.parent
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C", str(top)]
    (top / ".gitignore").write_text("rulings/\n")
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "x"], check=True)
    other = tmp_path_factory.mktemp("wt") / "w"
    subprocess.run([*git, "worktree", "add", "-q", str(other)], check=True)
    assert add(other / "one", UWELEN) == 0
    assert len(db.read(book, "language")) == 1


def test_twelve_writers_at_once_all_get_in(book):
    """Each its own process, as agents are; half of them on the same spot."""
    here = Path(__file__).resolve().parents[2]
    code = ("import sys; from harness import rulings_db as db; from pathlib import Path;"
            "n=sys.argv[2]; r=dict(form='f'+n if int(n)%2 else 'same', lang='ckt', note='');"
            "rep=db.write(Path(sys.argv[1]), {'language':[r]}, 'model:'+n);"
            "sys.exit(len(rep['errors']))")
    ps = [subprocess.Popen([sys.executable, "-c", code, str(book), str(n)], cwd=here)
          for n in range(12)]
    assert [p.wait(60) for p in ps] == [0] * 12
    assert len(db.read(book, "language")) == 7


def test_a_quote_mark_and_a_backslash_go_in_as_they_are(book):
    note = "it's \\ a 'test'; drop table language; -- “x”"
    assert not db.write(book, {"language": [{"form": "x", "lang": "ckt", "note": note}]}, A)["errors"]
    assert db.read(book, "language")[0]["note"] == note


@pytest.mark.no_rulings_stand_in
def test_no_database_is_said_plainly(tmp_path, capsys):
    (tmp_path / "project.json").write_text('{"stem": "chukchi", "native_langs": ["ckt", "kpy", "ypk"]}')
    assert run(tmp_path, "list", "language") == 2
    assert "ruling create" in capsys.readouterr().err


def test_every_key_shown_can_be_typed_back(book):
    assert add(book, UWELEN) == 0
    form, = rows(book, "language")
    assert key_of(form, book) == "Uwe'len"


ODD = "| line | form | note |\n| mz_1-020_l1_2 | {} | a cited author's spelling |"


def test_an_odd_spelling_is_ruled_where_it_stands(book):
    """`kin-ĭ-g’un` (3-070) holds a sort no key spells, so it is typed as printed."""
    odd = nfd("kin-ĭ-g’un")
    stores(book, "1-020", [("MainZone-P", lines_at(["They are", f"called {odd}; each"]))])
    assert add(book, ODD.format("Uwe'len")) == 1
    assert add(book, ODD.format(odd)) == 0
    assert (one(book, "as_printed")["form"], one(book, "as_printed")["by"]) == (odd, A)
    assert run(book, "answer", "as_printed", f"mz_1-020_l1_2/{odd}", "--commit") == 0
    assert one(book, "as_printed")["review"] == "ed"
    assert [d["kind"] for d in rulings.dead(book, ["1-020"])["dead"]] == []
    stores(book, "1-020", [("MainZone-P", lines_at(["They are", "called kin; each"]))])
    assert [d["kind"] for d in rulings.dead(book, ["1-020"])["dead"]] == ["as_printed"]


def test_a_spelling_is_ruled_for_the_whole_book_where_the_book_prints_it(book):
    stores(book, "1-020", [("MainZone-P", lines_at(["in the centre", "of it"]))])
    table = "| line | form | note |\n|  | {} | British |"
    assert add(book, table.format("colour")) == 1
    assert add(book, table.format("cent")) == 1, "part of a word is not the word"
    assert add(book, table.format("centre")) == 0
    assert one(book, "as_printed")["line"] == ""
    assert [d["kind"] for d in rulings.dead(book, ["1-020"])["dead"]] == []
    stores(book, "1-020", [("MainZone-P", lines_at(["in the middle", "of it"]))])
    assert [d["kind"] for d in rulings.dead(book, ["1-020"])["dead"]] == ["as_printed"]


def test_a_name_is_ruled_to_need_no_entry_where_the_book_prints_it(book):
    stores(book, "1-020", [("MainZone-P", lines_at(["he met J.", "Stadukhin there"]))])
    table = "| line | form | entity | note |\n|  | {} | {} | |"
    assert add(book, table.format("J. Popov", "none")) == 1
    assert add(book, table.format("J. Stadukhin", "person:stadukhin")) == 1
    assert add(book, table.format("J. Stadukhin", "none")) == 0
    assert (one(book, "entity_link")["line"], one(book, "entity_link")["entity"]) == ("", "none")
    assert run(book, "answer", "entity_link", "/J. Stadukhin", "--commit") == 0
    assert one(book, "entity_link")["review"] == "ed"


def test_a_figure_number_needs_a_box_that_is_there(book, monkeypatch):
    from harness import figures
    monkeypatch.setattr(figures, "figure_boxes", lambda *_: [{"keys": ["001"]}])
    monkeypatch.setattr(figures, "crop_keys", lambda f: f["keys"])
    head = "| page | box | number | note |\n| 1-021 | {} | 12 | below the title |"
    assert add(book, head.format("009")) == 1
    assert add(book, head.format("001")) == 0
    assert one(book, "figure_number")["number"] == "12"


def test_an_editors_note_goes_in_with_a_batch(book, monkeypatch):
    from harness import translation
    monkeypatch.setattr(translation, "lookup", lambda *_: {"u1": "He went home."})
    head = "| page | src | after | says | note |\n| 1-021 | u1 | {} | of {{Uwe'len}} | |"
    assert add(book, head.format("by sled")) == 1
    assert add(book, head.format("went")) == 0
    assert one(book, "editorial_note")["says"] == nfd("of Uweˊlen")
    assert add(book, head.format("went").replace("of {", "in {")) == 1      # one is there


# --- everything reads the database --------------------------------------------------------

def elsewhere(root: Path, form: str) -> None:
    """A row put in by another process, as an agent's is."""
    code = ("import sys; from harness import rulings_db as db; from pathlib import Path;"
            "db.write(Path(sys.argv[1]), {'language': [dict(form=sys.argv[2], lang='ckt',"
            " note='')]}, 'model:b')")
    subprocess.run([sys.executable, "-c", code, str(root), form], check=True,
                   cwd=Path(__file__).resolve().parents[2])


def test_a_run_keeps_the_rulings_it_started_with_but_sees_its_own(book):
    assert add(book, UWELEN) == 0
    n = lambda: len(rulings.languages(book))
    with db.pinned():
        assert n() == 1
        elsewhere(book, "x")
        assert n() == 1
        assert not db.write(book, {"language": [{"form": "y", "lang": "ckt", "note": ""}]},
                            A)["errors"]
        assert n() == 3
    elsewhere(book, "z")
    assert n() == 4


def test_a_reader_inside_a_write_does_not_wait_for_itself(book):
    assert add(book, UWELEN) == 0
    with db._alone(book):
        assert len(rulings.languages(book)) == 1


def test_a_worker_takes_over_the_copy_it_is_given(book):
    assert add(book, UWELEN) == 0
    given = db.copies(book)
    elsewhere(book, "x")
    with db.pinned():
        db.adopt(given)
        assert len(rulings.languages(book)) == 1
    assert len(rulings.languages(book)) == 2


def test_a_new_ruling_reaches_whatever_an_open_server_has_cached(book):
    from harness import text, translation
    from harness.web import stores as web
    form = nfd("Uweˊlen")
    assert add(book, SPIRITS) == 0
    assert (web.dictionary(book), web.not_native(book)) == ({}, frozenset())
    was, key = text.book(book), web._native_key(book)
    assert add(book, MEANS) == 0
    assert web.dictionary(book)[nfd("keˊlet")].gloss == "spirits"
    assert web._native_key(book) == key                    # it reads no meaning
    assert add(book, UWELEN.replace("ckt", "none")) == 0
    assert web.not_native(book) == {form} == translation._not_native(book)
    assert text.book(book) is not was


def test_a_query_takes_keys_and_answers_in_keys(book, capsys):
    ask = lambda sql: main(["ruling", "query", sql, "--json", "--root", str(book)])
    assert add(book, SPIRITS, MEANS, UWELEN) == 0
    capsys.readouterr()
    assert ask("select form, word from dictionary where word = '{ke'let}'") == 0
    assert json.loads(capsys.readouterr().out) == [{"form": "Ke'let", "word": "ke'let"}]
    assert ask("select l.book, l.form from language l left join dictionary d "
               "using (book, form) where d.form is null;") == 0
    assert json.loads(capsys.readouterr().out) == [{"book": "chukchi", "form": "Uwe'len"}]


@pytest.mark.parametrize("sql", [
    "update language set lang = 'ypk'", "drop database rulings", "call dolt_gc()",
    "select 1; delete from language", "with x as (select 1) delete from language"])
def test_a_query_never_writes(book, capsys, sql):
    assert add(book, UWELEN) == 0
    before = db._token(db.home(book))
    assert run(book, "query", sql) == 2
    assert "read" in capsys.readouterr().err
    assert db._token(db.home(book)) == before and len(db.read(book, "language")) == 1


def test_a_query_that_is_no_sql_says_what_is_wrong(book, capsys):
    assert run(book, "query", "select colour from language") == 2
    assert "colour" in capsys.readouterr().err


# --- who has read a row over ---------------------------------------------------------------

def test_a_review_is_the_highest_a_row_has_had_and_a_change_undoes_it(book, capsys):
    now = lambda f="Uweˊlen": rows(book, "language")[nfd(f)]["review"]
    read = lambda *names, by="model:c": right(book, *names, by=by)
    assert add(book, UWELEN, SPIRITS) == 0
    assert read("Uwe'len", "ke'let") == 0
    assert (now(), now("keˊlet"), now("Keˊlet")) == ("model:c", "model:c", "mz")
    assert run(book, "answer", "language", "Uwe'len", "--commit") == 0
    assert read("Uwe'len") == 0 and now() == "ed"           # never lowered
    ypk = batch(book, SPIRITS.replace("ckt", "ypk"))
    assert run(book, "change", ypk, "--by", "model:c", "--commit") == 0
    assert now("keˊlet") == "mz"
    assert read("Uwe'len", by="ed") == 2                    # the editor's yes is `answer`
    assert "ruling answer" in capsys.readouterr().err
    assert read("no'body") == 1


def test_list_without_a_table_counts_the_rows_by_who_made_and_who_read_them(pair, capsys):
    def counts(*argv) -> list:
        capsys.readouterr()
        assert run(pair[0], "list", *argv, "--json") == 0
        return [tuple(r.values()) for r in json.loads(capsys.readouterr().out)]
    assert add(pair[0], UWELEN, by="ed") == 0
    assert right(pair[0], "ke'let") == 0
    assert counts() == [("language", "ed", "ed", 1), ("language", A, "model:c", 1),
                        ("language", A, "mz", 1), ("dictionary", A, "mz", 1)]
    assert counts("--review", "mz") == [("language", A, "mz", 1), ("dictionary", A, "mz", 1)]
    assert counts("--books") == [("chukchi", *r) for r in counts()] + [
        ("second", "language", A, "mz", 2)]
    assert run(pair[0], "list", "language", "--books") == 2


def test_reading_over_leaves_the_page_as_it_was(book):
    page = book / "tei" / "chukchi-1-021.xml"
    build = lambda: (main(["tei", "generate", "1-021", "--root", str(book)]),
                     page.read_bytes())[1]
    assert add(book, UWELEN) == 0
    was = build()
    assert b'resp="#llm"' in was
    assert right(book, "Uwe'len") == 0
    assert build() == was
    assert run(book, "answer", "language", "Uwe'len", "--commit") == 0
    assert build() != was


def test_a_build_says_how_many_rulings_nobody_has_read(book, capsys):
    assert add(book, UWELEN, SPIRITS) == 0
    main(["tei", "generate", "1-021", "--root", str(book)])
    assert "3 rulings" in capsys.readouterr().err


def test_the_census_says_when_the_rulings_have_moved_past_the_pages(book, capsys):
    """It names the tables, and not the pages: which those are is known by building them."""
    def census() -> str:
        assert main(["corpus", "state", "--all", "--root", str(book)]) == 0
        return capsys.readouterr().err

    def build(*refs) -> None:
        main(["tei", "generate", *(refs or ["--all"]), "--root", str(book)])
        capsys.readouterr()
    assert census() == ""                       # no page, so none is behind
    build("1-021")
    assert "no record" in census() and "tei generate --all" in census()
    build()
    assert census() == ""
    assert add(book, UWELEN) == 0
    capsys.readouterr()
    said = census()
    assert "language" in said and "misprint" not in said and "tei generate --all" in said
    build("1-021")
    assert "language" in census()               # one page is no word of the others
    build()
    assert census() == ""


def test_an_edited_patch_is_a_ruling_moved(book):
    from harness import pages
    pages.remember(book)
    assert pages.moved(book) == []
    d = book / "tei" / "patches"
    d.mkdir(parents=True)
    (d / "mz_1-021_l1.xml").write_text("<patch/>")
    assert pages.moved(book) == ["patch"]


def as_it_was(book: Path, tables: Collection[str] = tuple(db.TABLES)) -> None:
    """The database as it stood before `review`: `status` in its place."""
    with db._alone(book) as d:
        for t in tables:
            db._sql(d, f"alter table `{t}` drop constraint `{t}_review`; alter table `{t}` add "
                       "column status enum('proposed','ratified') not null default 'proposed';"
                       f"update `{t}` set status = 'ratified' where review = 'ed'; "
                       f"alter table `{t}` drop column review;")
        db._sql(d, "alter table round add column checked_by varchar(80) not null default '', "
                   "add column rows_read int, add column rows_changed int; "
                   "call dolt_commit('-Am', 'older');")
        db._sql(d, "insert into language (book, form, lang, `by`, status, note) values "
                   "('chukchi', 'old', 'ckt', 'model:z', 'proposed', ''); "
                   "call dolt_commit('-Am', 'an old row');")


def test_an_older_database_is_brought_up_to_date_with_its_history(book, capsys):
    assert add(book, UWELEN, by="ed") == 0
    as_it_was(book)
    with pytest.raises(db.DbError, match="ruling create"):
        rulings.languages(book)
    assert run(book, "create", "--commit") == 0
    assert {f: r["review"] for f, r in rows(book, "language").items()} == {
        nfd("Uweˊlen"): "ed", "old": "model:claude-opus-5-5"}
    assert [(e["did"], e["review"]) for e in db.log(book, "language", "old")] == [
        ("added", "proposed"), ("modified", "model:claude-opus-5-5")]
    assert run(book, "create", "--commit") == 0             # and once is enough
    assert len(db.log(book, "language", "old")) == 2




def test_the_log_reads_a_history_older_than_a_column_and_than_a_table(book):
    """Every row's history is read in the shape its database had then."""
    assert add(book, UWELEN, by="ed") == 0
    with db._alone(book) as d:
        for c in ("remark", "same_as", "tags"):
            db._sql(d, f"alter table dictionary drop column `{c}`;")
        db._sql(d, "drop table reference_pattern;")
    as_it_was(book, {t for t in db.TABLES if t != "reference_pattern"})
    with db._alone(book) as d:
        db._sql(d, "insert into dictionary (book, form, gloss, description, `by`, status, note) "
                   "values ('chukchi', 'old', 'a gloss', '', 'model:z', 'proposed', ''); "
                   "call dolt_commit('-Am', 'an old word');")
    assert run(book, "create", "--commit") == 0
    assert add(book, TEXTS) == 0
    assert [(e["did"], e["gloss"], e["tags"]) for e in db.log(book, "dictionary", "old")][0] == (
        "added", "a gloss", "")
    assert [e["did"] for e in db.log(book, "reference_pattern", "text/joins")] == ["added"]


def test_the_log_finds_a_row_whose_place_has_a_slash_in_it(book):
    """A caption's: `fig:` and the figure, page and number."""
    db.write(book, {"misprint": [{"line": "fig:1-021/002", "printed": "cm.)", "corrected": "cm."}]},
             A)
    assert [e["did"] for e in db.log(book, "misprint", "fig:1-021/002/cm.)")] == ["added"]


TEXTS = r'''| kind | name | pattern | note |
| text | opens | \bNos?\.\s*(?=\d) | |
| text | number | (\d+) | |
| text | joins | \s*(?:,\|and)\s* | either |
| text | issue | \bvol\.\s*\d+,\s*\Z | |
| text | heading | \bNotes to\s*\Z | |
| text | alone | (?:\A\|\n)(Nos?\.)\n | |'''


def test_a_pattern_goes_in_and_comes_out_as_written(book):
    """A `|` is written `\\|` in a batch, and is the pattern's own in the database."""
    assert add(book, TEXTS) == 0
    got = {r["name"]: r["pattern"] for r in db.read(book, "reference_pattern")}
    assert got["joins"] == r"\s*(?:,|and)\s*"
    assert got["alone"] == r"(?:\A|\n)(Nos?\.)\n"


def test_another_books_references_need_only_its_rows(book):
    """A made-up book, whose words no code knows."""
    from harness.figrefs import scan
    assert add(book, TEXTS) == 0
    pats = rulings.reference_patterns(book)
    assert [s["number"] for s in scan("see Nos. 3, 4 and 12; vol. 2, No. 7. Notes to No. 9, "
                                      "Fig. 8", pats)] == ["3", "4", "12"]


def test_a_live_pattern_survives_a_batch_file(book):
    """Every row of both books, through a file and the database and back."""
    from conftest import WORKSPACE
    for name in ("bogoras-chukchee", "bogoras-materials"):
        live = db.read(WORKSPACE / name, "reference_pattern")
        assert live
        assert add(book, "\n".join(["| kind | name | pattern | note |", *(
            f"| {r['kind']} | {r['name']} | {r['pattern'].replace('|', chr(92) + '|')} | |"
            for r in live)])) == 0
        got = {(r["kind"], r["name"]): r["pattern"] for r in db.read(book, "reference_pattern")}
        assert all(got[r["kind"], r["name"]] == r["pattern"] for r in live)


@pytest.mark.parametrize("was, now, why", [
    ("| text | issue |", "| text | isue |", "text has no 'isue'"),
    ("| text | issue |", "| texts | issue |", "kind 'texts'"),
    (r"(\d+)", r"(\d+", "unterminated"),
    (r"(\d+)", r"\d+", "captures 0 group(s)"),
    (r"| text | number | (\d+) | |" + "\n", "", "text has no number"),
])
def test_a_pattern_that_would_lose_references_is_refused(book, capsys, was, now, why):
    assert was in TEXTS
    assert add(book, TEXTS.replace(was, now)) == 1
    assert why in capsys.readouterr().out
    assert not db.read(book, "reference_pattern")


def test_one_row_of_a_kind_is_not_taken_out_alone(book, capsys):
    """The rest would find less, and `tei validate` would agree."""
    assert add(book, TEXTS) == 0
    assert run(book, "withdraw", "reference_pattern", "text/joins", "--by", A, "--commit") == 1
    assert "text has no joins" in capsys.readouterr().out
    names = [f"text/{r['name']}" for r in db.read(book, "reference_pattern")]
    assert run(book, "withdraw", "reference_pattern", *names, "--by", A, "--commit") == 0
    assert "text" not in rulings.reference_patterns(book)


@pytest.mark.parametrize("sql,made", [
    ("form = {Ta'n*n~i_t}", "form = '{Ta'n*n~i_t}'"),
    ("form = '{Ta'n*n~i_t}'", "form = '{Ta'n*n~i_t}'"),
    ("form = '{Ta''n*n~i_t}' or note like '%{a'b}%'", "form = '{Ta'n*n~i_t}' or note like '%{a'b}%'"),
    ("note = 'it''s' and form in ({a'b}, {c})", "note = 'it''s' and form in ('{a'b}', '{c}')")])
def test_a_key_in_a_query_is_a_string_however_it_is_written(sql, made):
    from harness.cli._ruling import _quoted
    assert _quoted(sql) == made


def test_a_row_is_named_in_either_unicode_form(book):
    form = nfd("Uweˊlёn")
    assert unicodedata.normalize("NFC", form) != form
    db.write(book, {"language": [{"form": form, "lang": "ckt", "note": "a village"}]}, "ed")
    assert run(book, "log", "language", unicodedata.normalize("NFC", form)) == 0
    assert run(book, "withdraw", "language", unicodedata.normalize("NFC", form),
               "--by", "ed", "--commit") == 0
    assert db.read(book, "language") == []


def test_the_editors_link_to_the_other_book_is_told_from_a_models(pair):
    from harness.web import stores as web
    _book, other = pair
    assert add(other, THERE + "| ke'let | | | chukchi:ke'let | | | |") == 0
    kele = {nfd("keˊlet"): nfd("keˊlet")}
    assert web.linked(other, "chukchi") == ({}, kele)
    assert run(other, "answer", "dictionary", "ke'let", "--commit") == 0
    assert web.linked(other, "chukchi") == (kele, {})


def test_a_spelling_is_linked_as_its_word_is(pair):
    """Its row says only which word it is of; a form that is something of its word, a plural,
    is not that word."""
    from harness.web import stores as web
    _book, other = pair
    link = {nfd("keˊlet"): nfd("keˊlet")}
    assert add(other, THERE + "| ke'let | | | chukchi:ke'let | | | |\n"
               "| Ke'let | ke'let | | | | | |") == 0
    db.write(other, {"dictionary": [{"form": nfd("keˊletti"), "word": nfd("keˊlet"),
                                     "tags": "plural"}]}, A)
    capital = nfd("Keˊlet")
    assert web.linked(other, "chukchi") == ({}, link | {capital: nfd("keˊlet")})
    # With its own first letter, where the other book prints it so.
    assert web.linked(other, "chukchi", {capital}) == ({}, link | {capital: capital})


THERE = "| form | word | tags | same_as | gloss | description | note |\n"


@pytest.fixture
def pair(book):
    """Two books that print the same page. The first says *keˊlet* are spirits."""
    other = book.parent / "two"
    shutil.copytree(book, other)
    (other / "project.json").write_text('{"stem": "second", "native_langs": ["ckt"]}')
    for p in (other / "gt").rglob("chukchi-*"):
        p.rename(p.with_name(p.name.replace("chukchi", "second")))
    assert add(book, SPIRITS, THERE + "| ke'let | | | | spirits | | |") == 0
    assert add(other, SPIRITS) == 0
    return book, other


def test_a_word_of_another_book_is_the_same_word_and_each_says_so(pair):
    from harness.rulings import dictionary, gloss_line, in_short, meaning
    from harness.web import stores as web
    book, other = pair
    assert add(other, THERE + "| ke'let | | | chukchi:ke'let | | | |") == 0
    assert rows(other, "dictionary")[nfd("keˊlet")]["same_as"] == "chukchi:" + nfd("keˊlet")
    held = dictionary(other)
    m = meaning(held, nfd("keˊlet"))
    assert (gloss_line(held, m), in_short(m)) == (nfd("keˊlet in chukchi (“spirits”)"), "“spirits”")
    assert run(other, "change", batch(other, THERE + "| ke'let | | | chukchi:ke'let | spirits, went | | |"),
               "--by", A, "--commit") == 0
    held = dictionary(other)
    assert gloss_line(held, held[nfd("keˊlet")]) == nfd("“spirits, went” — keˊlet in chukchi (“spirits”)")
    there, = web.elsewhere(other, nfd("keˊlet"))
    back, = web.elsewhere(book, nfd("keˊlet"))
    assert (there["form"], there["means"]) == (nfd("keˊlet"), "“spirits”")
    assert (back["title"], back["form"], back["means"]) == ("second", nfd("keˊlet"), "“spirits, went”")


def test_what_cannot_be_the_same_word_is_refused(pair, capsys):
    book, other = pair
    def refused(root, row: str, why: str, verb: str = "add") -> None:
        capsys.readouterr()
        assert run(root, verb, batch(root, THERE + row), "--by", A, "--commit") == 1
        assert why in capsys.readouterr().out
    refused(other, "| ke'let | | | ke'let | | | |", "named by the book")
    refused(other, "| ke'let | | | second:ke'let | | | |", "named by the book")
    refused(other, "| ke'let | | | chukchi:Ke'let | | | |", "has no row in that book")
    assert add(book, THERE + "| Ke'let | ke'let | | | | | |") == 0
    refused(other, "| ke'let | | | chukchi:Ke'let | | | |", "there a spelling of")
    assert add(other, THERE + "| ke'let | | | chukchi:ke'let | | | |") == 0
    refused(other, "| Ke'let | ke'let | | chukchi:ke'let | | | |", "a spelling is the same word")
    refused(book, "| ke'let | | | second:ke'let | spirits | | |", "is the same word as", "change")
    assert run(book, "withdraw", "dictionary", "Ke'let", "--by", A, "--commit") == 0
    capsys.readouterr()
    assert run(book, "withdraw", "dictionary", "ke'let", "--by", A, "--commit") == 1
    assert "the same word as another" in capsys.readouterr().out


def test_a_held_text_is_let_go_when_every_thread_has_left_it(book):
    """Two requests of one screen overlap: the first in is the first out."""
    assert add(book, UWELEN) == 0
    first, second = text.held(), text.held()
    first.__enter__()
    second.__enter__()
    assert len(rulings.languages(book)) == 1
    first.__exit__(None, None, None)
    elsewhere(book, "x")
    assert len(rulings.languages(book)) == 1
    second.__exit__(None, None, None)
    assert len(rulings.languages(book)) == 2


def test_a_rename_is_seen_by_the_run_that_made_it(tmp_path):
    root = made(tmp_path)
    line = text.book(root).lines("1-021")[0]["line_id"]
    assert run(root, "add", batch(root, "| line | form | entity | note |\n"
                                        f"| {line} | {{Uwe'len}} | none | |"),
               "--by", A, "--commit") == 0
    with db.pinned():
        assert [r["entity"] for r in db.read(root, "entity_link")] == ["none"]
        assert db.renamed(root, "none", "place:uelen") == 1
        assert [r["entity"] for r in db.read(root, "entity_link")] == ["place:uelen"]


def test_a_word_of_the_texts_own_prose_wants_no_language(book):
    """«пологъ», in a book that is in Russian: how it is put into English is a row like any
    other, and nothing else of it needs ruling."""
    from harness import english_words, layout
    word, a = nfd("пологъ"), "model:a"
    with pytest.raises(ValueError, match="native"):
        english_words.say(book, word, "the sleeping-room", a)
    (book / "project.json").write_text(
        '{"stem": "chukchi", "lang": "ru", "prose_langs": ["ru", "en"], '
        '"native_langs": ["ckt"]}')
    layout._project.cache_clear()
    got = english_words.say(book, word, "the sleeping-room", a, commit=True)
    assert got["errors"] == [] and one(book, "dictionary")["review"] == db.UNREAD
    assert english_words.say(book, nfd("полога"), "a tent", a, commit=True)["as"] == \
        "the sleeping-room"
