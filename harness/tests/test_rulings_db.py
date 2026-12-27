"""The rulings database (`harness/rulings_db.py`): what goes in, what is refused, and that
the files in git and the database hold the same rows."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from harness import rulings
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
    """A workspace of one book, `chukchi`, with its database made."""
    (tmp_path / "workspace.json").write_text("{}")
    root = tmp_path / "one"
    root.mkdir()
    (root / "project.json").write_text('{"stem": "chukchi"}')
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
    assert run(book, "files", "--write", "--commit") == 0
    p = book / "rulings" / "dictionary.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        nfd("| keˊlet |  |"), nfd("| keˊlet | Keˊlet |")), encoding="utf-8")
    assert run(book, "files", "--load", "--commit") == 1
    assert "itself a spelling" in capsys.readouterr().out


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
    """An agent's rows count at once."""
    from harness.rulings import gloss_pending, language_pending
    asked = lambda f: [r["form"] for r in f(book, ["1-021"])]
    assert nfd("Uweˊlen") in asked(language_pending)
    assert add(book, UWELEN) == 0
    assert nfd("Uweˊlen") not in asked(language_pending)
    waiting = []
    assert gloss_pending(book, ["1-021"], waiting=waiting) == []
    assert waiting == [nfd("Uweˊlen")]                     # nobody has read its language over
    assert run(book, "review", "language", "Uwe'len", "--by", "model:c", "--commit") == 0
    assert asked(gloss_pending) == [nfd("Uweˊlen")]


def test_a_word_the_encyclopedia_gives_a_language_may_be_given_a_meaning(book, capsys):
    from harness.tests.test_entities import entry
    means = "| form | word | gloss | description | note |\n| Uwe'len | | | a village | |"
    assert add(book, means) == 1
    assert "no language" in capsys.readouterr().out
    entry(book, "place:uelen", aliases=[("Uweˊlen", "yes", "ckt")])
    assert add(book, means) == 0
    assert rows(book, "dictionary")[nfd("Uweˊlen")]["description"] == "a village"


def test_a_rounds_nets_are_cast_over_its_own_rows(book, capsys):
    (book / "edition").mkdir(exist_ok=True)
    assert run(book, "round", "r1", "--what", "a trial", "--commit") == 0
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--round", "r1", "--commit") == 0
    capsys.readouterr()
    assert run(book, "round", "r1", "--audit") == 0
    out = capsys.readouterr().out
    assert "rare_sorts" in out and "shared_quotes" in out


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
    assert run(two, "files", "--write", "--commit") == 0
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
    assert add(two, row) == 0 and run(two, "files", "--write", "--commit") == 0
    assert moved() == []
    alto = next((two / "gt" / "ocr").glob("*1-021.xml"))
    alto.write_text(alto.read_text().replace("in the spring", "in the autumn"))
    book.cache_clear() if hasattr(book, "cache_clear") else None
    assert moved() == ["line_swap"]
    assert add(two, row, by="model:b") == 0 and moved() == ["line_swap"]   # no new answer
    assert run(two, "change", batch(two, row), "--by", "model:b", "--commit") == 0
    assert run(two, "files", "--write", "--commit") == 0 and moved() == []


def test_the_editors_single_rulings_write_their_file(two):
    """`tei erratum`, `transpose` and `seam`: the row, ratified, and its file at once."""
    tei = lambda *argv: main(["tei", *argv, "--root", str(two)])
    say = ["erratum", "1-020", "--printed", "teh", "--line", "mz_1-020_l1_1", "--corrected"]
    assert tei(*say, "the") == 0
    assert not (two / "rulings" / "misprint.md").exists()              # only shown
    assert tei(*say, "the", "--commit") == 0
    assert tei(*say, "ten", "--commit") == 0                           # ruled again
    (e,) = rulings.errata(two).values()
    assert (e.corrected, e.rank, e.by) == ("ten", "#gt", "ed")
    assert tei("seam", "1-021", "--fresh", "--note", "a new sentence", "--commit") == 0
    assert rulings.seams(two) == {"1-021": ("fresh", "ed", "a new sentence")}
    pair = ["--first", "mz_1-021_l1_1", "--second", "mz_1-021_l1_2"]
    assert tei("transpose", "1-021", *pair, "--commit") == 0
    assert list(rulings.transpositions(two)) == [("1-021", *pair[1::2])]


def test_a_single_ruling_stops_at_a_file_edited_by_hand(two, capsys):
    seam = ["tei", "seam", "1-021", "--fresh", "--note", "x", "--commit", "--root", str(two)]
    assert main(seam) == 0
    p = two / "rulings" / "page_join.md"
    p.write_text(p.read_text().replace("| fresh |", "| continues |"))
    assert main(seam) == 1
    assert "not as the database last wrote it" in capsys.readouterr().out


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
    assert run(two, "ratify", table, name, "--commit") == 0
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
    assert run(book, "ratify", "language", "Uwe'len", "--commit") == 0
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


def test_the_files_hold_every_row_and_load_back(book, capsys):
    # Its place is looked for in the text, which is built with the rulings.
    here = "| line | form | note |\n| mz_1-021_l1_1 | Uwe'len | as he has it |"
    assert add(book, SPIRITS, UWELEN, MEANS, here) == 0
    assert run(book, "files") == 0                         # each write writes its files
    text = (book / "rulings" / "language.md").read_text(encoding="utf-8")
    assert nfd("| Uweˊlen | ckt | model:a | mz |") in text
    before = {t: db.read(book, t) for t in db.TABLES}
    shutil.rmtree(db.home(book) / ".dolt")                 # a clone: the files alone
    assert run(book, "create", "--commit") == 0            # filled as it is made
    assert {t: db.read(book, t) for t in db.TABLES} == before
    assert run(book, "files") == 0


def test_every_write_brings_its_own_files_level(book):
    level = lambda: run(book, "files") == 0
    text = lambda t: (book / "rulings" / f"{t}.md").read_text(encoding="utf-8")
    assert run(book, "round", "r1", "--what", "a trial", "--commit") == 0 and level()
    assert "| r1 | a trial |" in (db.home(book) / "round.md").read_text(encoding="utf-8")
    assert add(book, SPIRITS, UWELEN, MEANS) == 0 and level()
    assert "| spirits |" in text("dictionary")
    assert run(book, "change", batch(book, UWELEN.replace("ckt", "ypk")), "--by", A,
               "--commit") == 0 and level()
    assert nfd("| Uweˊlen | ypk |") in text("language")
    assert run(book, "ratify", "language", "Uwe'len", "--commit") == 0 and level()
    assert "| model:a | ed |" in text("language")
    assert run(book, "withdraw", "dictionary", "Ke'let", "ke'let", "--by", A,
               "--commit") == 0 and level()
    assert "| form |" not in text("dictionary")            # its last rows are gone


def test_nothing_is_put_in_a_file_without_commit_or_by_a_refused_batch(book):
    assert run(book, "add", batch(book, UWELEN), "--by", A) == 0
    assert add(book, SPIRITS, UWELEN.replace("ckt", "chukchee")) == 1
    assert not (book / "rulings" / "language.md").exists()


def test_a_write_cut_off_before_its_file_is_made_good_by_the_next(book, monkeypatch):
    """The database first, then the file: so a file is behind, never taken for an edit."""
    def cut(*_a, **_k):
        raise OSError("killed")
    with monkeypatch.context() as m:
        m.setattr(db, "write_atomic", cut)
        with pytest.raises(OSError):
            db.write(book, {"language": [{"form": "x", "lang": "ckt", "note": ""}]}, A)
    assert [f["state"] for f in db.differences(book)[0]] == ["behind"]
    assert add(book, UWELEN) == 0
    assert run(book, "files") == 0


def test_making_the_tables_a_database_lacks_loads_their_files_and_no_edit(book):
    assert add(book, UWELEN, SPIRITS, MEANS) == 0
    with db._alone(book) as d:
        db._sql(d, "drop table dictionary; delete from `written` where file like "
                   "'%dictionary.md'; call dolt_commit('-Am', 'an older database');")
    p = book / "rulings" / "language.md"
    p.write_text(p.read_text(encoding="utf-8").replace("ckt", "ypk"), encoding="utf-8")
    assert run(book, "create", "--commit") == 0
    assert len(db.read(book, "dictionary")) == 2
    assert {r["lang"] for r in db.read(book, "language")} == {"ckt"}


def test_a_database_that_cannot_be_filled_says_so(book, capsys):
    assert add(book, UWELEN) == 0
    p = book / "rulings" / "language.md"
    p.write_text(p.read_text(encoding="utf-8").replace("| mz |", "| certain |"),
                 encoding="utf-8")
    shutil.rmtree(db.home(book) / ".dolt")
    capsys.readouterr()
    assert run(book, "create", "--commit") == 1
    assert "certain" in capsys.readouterr().out


def test_a_hand_edit_stops_every_write_until_someone_chooses(book, capsys):
    assert add(book, UWELEN) == 0
    assert run(book, "files", "--write", "--commit") == 0
    p = book / "rulings" / "language.md"
    p.write_text(p.read_text(encoding="utf-8").replace("ckt", "ypk"), encoding="utf-8")
    capsys.readouterr()
    assert add(book, SPIRITS) == 1
    assert "language.md" in capsys.readouterr().out
    assert run(book, "files", "--write", "--commit") == 1
    assert run(book, "files") == 1
    said = capsys.readouterr().out
    assert "Uwe'len" in said and "ypk" in said and "ckt" in said
    assert run(book, "files", "--load", "--commit") == 0
    assert rows(book, "language")[nfd("Uweˊlen")]["lang"] == "ypk"
    assert add(book, SPIRITS) == 0


def test_prose_at_the_head_of_a_file_is_kept_and_is_no_edit(book):
    assert add(book, UWELEN) == 0
    assert run(book, "files", "--write", "--commit") == 0
    p = book / "rulings" / "language.md"
    p.write_text("# Mine\n\nA word.\n\n" + p.read_text(encoding="utf-8").split("\n\n", 2)[-1],
                 encoding="utf-8")
    assert add(book, SPIRITS) == 0
    assert run(book, "files", "--write", "--commit") == 0
    assert p.read_text(encoding="utf-8").startswith("# Mine\n\nA word.\n\n| form |")


def test_a_bad_row_in_a_file_is_not_loaded(book, capsys):
    assert add(book, UWELEN) == 0
    assert run(book, "files", "--write", "--commit") == 0
    p = book / "rulings" / "language.md"
    p.write_text(p.read_text(encoding="utf-8").replace("| mz |", "| certain |"),
                 encoding="utf-8")
    assert run(book, "files", "--load", "--commit") == 1
    assert "certain" in capsys.readouterr().out
    assert rows(book, "language")[nfd("Uweˊlen")]["review"] == "mz"


def test_a_round_is_listed_until_it_is_checked(book, capsys):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--round", "r1", "--commit") == 2
    for _ in range(2):                                     # opened again, no news
        assert run(book, "round", "r1", "--what", "forms of 1-021", "--commit") == 0
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--round", "r1", "--commit") == 0
    assert add(book, SPIRITS) == 0
    capsys.readouterr()
    assert main(["ruling", "list", "language", "--round", "r1", "--json", "--root", str(book)]) == 0
    assert [r["row"] for r in json.loads(capsys.readouterr().out)] == ["Uwe'len"]
    assert main(["ruling", "round", "--json", "--root", str(book)]) == 0
    r, = json.loads(capsys.readouterr().out)
    assert (r["id"], r["rows"], r["unread"]) == ("r1", 1, 1)
    assert run(book, "review", "--round", "r1", "--by", "model:c", "--commit") == 0
    got = rows(book, "language")
    assert (got[nfd("Uweˊlen")]["review"], got[nfd("keˊlet")]["review"]) == ("model:c", "mz")
    assert run(book, "round", "r1", "--faults", "none", "--commit") == 0
    r, = db.rounds(book)
    assert (r["rows"], r["unread"], r["faults"]) == (1, 0, "none")


def test_another_book_has_its_own_answer_and_is_shown_the_first(book, capsys):
    two = book.parent / "two"
    shutil.copytree(book, two)
    (two / "project.json").write_text('{"stem": "koryak"}')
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
    (top / ".gitignore").write_text(".dolt/\n")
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


def test_no_database_is_said_plainly(tmp_path, capsys):
    (tmp_path / "project.json").write_text('{"stem": "chukchi"}')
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
    assert run(book, "ratify", "as_printed", f"mz_1-020_l1_2/{odd}", "--commit") == 0
    assert one(book, "as_printed")["review"] == "ed"
    assert run(book, "files", "--write", "--commit") == 0
    assert [d["kind"] for d in rulings.dead(book, ["1-020"])["dead"]] == []
    stores(book, "1-020", [("MainZone-P", lines_at(["They are", "called kin; each"]))])
    assert [d["kind"] for d in rulings.dead(book, ["1-020"])["dead"]] == ["as_printed"]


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

def tamper(root: Path, table: str, a: str, b: str) -> None:
    p = root / "rulings" / f"{table}.md"
    p.write_text(p.read_text(encoding="utf-8").replace(a, b), encoding="utf-8")


def elsewhere(root: Path, form: str) -> None:
    """A row put in by another process, as an agent's is."""
    code = ("import sys; from harness import rulings_db as db; from pathlib import Path;"
            "db.write(Path(sys.argv[1]), {'language': [dict(form=sys.argv[2], lang='ckt',"
            " note='')]}, 'model:b')")
    subprocess.run([sys.executable, "-c", code, str(root), form], check=True,
                   cwd=Path(__file__).resolve().parents[2])


def test_a_ruling_is_read_from_the_database_and_never_from_a_file_edited_since(book, capsys):
    assert add(book, UWELEN) == 0
    tamper(book, "language", "ckt", "ypk")
    assert rulings.languages(book) == {nfd("Uweˊlen"): ("ckt", "proposed")}
    capsys.readouterr()
    assert main(["tei", "generate", "1-021", "--root", str(book)]) == 0
    said = capsys.readouterr().out
    assert "language.md" in said and "edited" in said
    assert 'xml:lang="ckt"' in (book / "tei" / "chukchi-1-021.xml").read_text(encoding="utf-8")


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


def test_a_database_short_of_a_table_or_of_a_file_says_what_to_run(book):
    assert add(book, UWELEN) == 0
    shutil.copy(book / "rulings" / "language.md", book / "rulings" / "hyphen.md")
    with pytest.raises(db.DbError, match="hyphen.md.*ruling create"):
        rulings.languages(book)
    (book / "rulings" / "hyphen.md").unlink()
    assert rulings.languages(book)
    with db._alone(book) as d:
        db._sql(d, "drop table hyphen;")
    with pytest.raises(db.DbError, match="ruling create"):
        rulings.languages(book)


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
    read = lambda *names, by="model:c": run(book, "review", "language", *names, "--by", by,
                                            "--commit")
    assert add(book, UWELEN, SPIRITS) == 0
    assert read("Uwe'len", "ke'let") == 0
    assert (now(), now("keˊlet"), now("Keˊlet")) == ("model:c", "model:c", "mz")
    assert run(book, "ratify", "language", "Uwe'len", "--commit") == 0
    assert read("Uwe'len") == 0 and now() == "ed"           # never lowered
    ypk = batch(book, SPIRITS.replace("ckt", "ypk"))
    assert run(book, "change", ypk, "--by", "model:c", "--commit") == 0
    assert now("keˊlet") == "mz"
    assert read("Uwe'len", by="ed") == 2                    # the editor's yes is `ratify`
    assert "ratify" in capsys.readouterr().err
    assert read("no'body") == 1


def test_reading_over_leaves_the_page_as_it_was(book):
    page = book / "tei" / "chukchi-1-021.xml"
    build = lambda: main(["tei", "generate", "1-021", "--root", str(book)]) or page.read_bytes()
    assert add(book, UWELEN) == 0
    was = build()
    assert b'resp="#llm"' in was
    assert run(book, "review", "language", "Uwe'len", "--by", "model:c", "--commit") == 0
    assert build() == was
    assert run(book, "ratify", "language", "Uwe'len", "--commit") == 0
    assert build() != was


def test_a_build_says_how_many_rulings_nobody_has_read(book, capsys):
    assert add(book, UWELEN, SPIRITS) == 0
    assert main(["tei", "generate", "1-021", "--root", str(book)]) == 0
    assert "3 rulings" in capsys.readouterr().err


def as_it_was(book: Path) -> None:
    """The database as it stood before `review`: `status` in its place."""
    with db._alone(book) as d:
        for t in db.TABLES:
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
    assert run(book, "files") == 0
    assert [(e["did"], e["review"]) for e in db.log(book, "language", "old")] == [
        ("added", "proposed"), ("modified", "model:claude-opus-5-5")]
    assert run(book, "create", "--commit") == 0             # and once is enough
    assert len(db.log(book, "language", "old")) == 2


def test_a_file_from_an_older_commit_still_loads(book):
    assert add(book, UWELEN) == 0
    tamper(book, "language", "| review |", "| status |")
    tamper(book, "language", "| mz |", "| ratified |")
    assert run(book, "files", "--load", "--commit") == 0
    assert rows(book, "language")[nfd("Uweˊlen")]["review"] == "ed"
    assert run(book, "files") == 0
    assert "| review |" in (book / "rulings" / "language.md").read_text(encoding="utf-8")


def test_a_loaded_row_whose_place_is_gone_goes_in_and_is_named(book, capsys):
    odd = "| line | form | lang | note |\n| mz_1-021_l1_1 | Uwe'len | ckt | \"They came to\" |"
    assert add(book, UWELEN, odd) == 0
    tamper(book, "language_here", "mz_1-021_l1_1", "mz_1-021_l9_9")
    capsys.readouterr()
    assert run(book, "files", "--load", "--commit") == 0
    assert "has no line mz_1-021_l9_9" in capsys.readouterr().out
    assert db.read(book, "language_here")[0]["line"] == "mz_1-021_l9_9"
