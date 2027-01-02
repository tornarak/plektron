"""A round of entries: what an agent is handed, what it files, and what a coordinator says."""
from __future__ import annotations

import json
import shutil
import threading

import pytest

from harness import entities as E
from harness import entity_batch as B
from harness import rounds as R
from harness import rulings_db as db
from harness.cli import main
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_ruling_rounds import answers, said
from harness.tests.test_rulings_db import batch, made, rows, run
from harness.unlisted import _blocks

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
A, C = "model:a", "model:c"
TEXT = ["In spring he met Stadukhin at the fair of Pantelikha.",
        "There was no news of Stadukhin from the sea.",
        "They say Pantelikha is a poor village.",
        "Nobody there had heard of Tolstoukhov."]
NEW = """| entry | name | within | description |
| person:stadukhin | Stadukhin | | A Cossack who went to the sea; [[place:markova]] is another matter. |"""
SPELL = """| entry | spelling | auto | note |
| person:stadukhin | Stadukhin | yes | |
| place:markova | Pantelikha | yes | |"""
NONE = """| line | form | entity | note |
| | Tolstoukhov | none | said once, of nobody in particular |"""


@pytest.fixture
def book(tmp_path):
    root = made(tmp_path)
    stores(root, "1-022", [("MainZone-P", lines_at([nfd(t) for t in TEXT]))])
    entry(tmp_path, "place:markova", canonical="Markova", aliases=[("Markova", True)],
          gloss="A village on the Anadyr.")
    return root


def test_a_round_may_ask_of_chosen_names_only(book, capsys, tmp_path):
    """Most names of a book earn no entry: a coordinator who has read the list deals out the
    rest. What an earlier round holds and nobody took is given back first."""
    queue(book)
    (names := tmp_path / "names.txt").write_text("# places\nPantelikha\n")
    ask = ("queue", "e2", "1-022", "--what", "x", "--by", A, "--names", str(names))
    assert said(capsys, book, *ask, "--agent", "entry")["out"] == []      # e1 has it
    assert run(book, "reconcile", "e1", "--withdraw", "--commit") == 0
    assert run(book, *ask) == 2                              # layout and word agents too
    assert run(book, *ask, "--agent", "entry", "--commit") == 0
    got = said(capsys, book, "claim", "e2", "entry")["out"]
    assert [q["name"] for q in got["no_entry"]] == ["Pantelikha"]
    names.write_text("Nowhere\n")
    assert run(book, "queue", "e3", *ask[2:], "--agent", "entry") == 1


def test_a_batch_an_agent_has_is_not_withdrawn(book):
    queue(book)
    assert run(book, "claim", "e1", "entry") == 0
    assert run(book, "reconcile", "e1", "--withdraw", "--commit") == 1
    assert run(book, "reconcile", "e1", "--release", "--commit") == 1
    assert run(book, "claim", "e1", "entry") == 0


def ent(root, *argv: str) -> int:
    return main(["entity", *argv, "--root", str(root)])


def queue(root, id_="e1") -> None:
    assert run(root, "queue", id_, "1-022", "--agent", "entry", "--what", "a trial", "--by", A,
               "--commit") == 0


def filed(root, *tables: str, by: str = A) -> str:
    """A round's one batch, answered with these tables."""
    queue(root)
    assert run(root, "claim", "e1", "entry") == 0
    f = batch(root, *tables, name="e1-entry-01.md")
    assert ent(root, "add", f, "--by", by, "--round", "e1", "--commit") == 0
    return f


# ------------------------------------------------------------- what an agent is handed

def test_a_name_comes_with_every_line_it_stands_on(book, capsys):
    queue(book)
    got = said(capsys, book, "claim", "e1", "entry")["out"]
    asked = {q["name"]: q for q in got["no_entry"]}
    assert set(asked) == {"Stadukhin", "Pantelikha", "Tolstoukhov"}
    assert len(asked["Stadukhin"]["lines"]) == 2 and asked["Stadukhin"]["more"] == 0
    assert all("Stadukhin" in x["text"] for x in asked["Stadukhin"]["lines"])
    assert "entity add" in got["batch"]["then"]


def test_a_line_whose_name_means_one_of_several_comes_with_them(book, tmp_path, capsys):
    entry(tmp_path, "taxon:ursus", canonical="Ursus", aliases=[("fair", False)],
          gloss="The bears.")
    queue(book)
    q, = said(capsys, book, "claim", "e1", "entry")["out"]["which_entry"]
    assert q["name"] == "fair" and "The bears." in q["may_be"][0] and "Stadukhin" in q["text"]


def test_the_word_agents_are_the_default(book, capsys):
    got = said(capsys, book, "queue", "r1", "1-022", "--what", "x", "--by", A)
    assert all("no_entry" not in b for b in got["out"])


def test_an_entry_much_like_a_name_is_offered(tmp_path):
    near = B._Near({"place:kolymsk": {"canonical": "Sredne-Kolymsk", "slug": "kolymsk",
                                      "aliases": [{"form": "Колымскъ"}]}})
    assert near.to(["Kolimsk"]) == ["place:kolymsk"] and near.to(["Yakutsk"]) == []


def test_a_work_is_like_its_authors_name_and_not_like_its_title():
    near = B._Near({"source:crantz-1820": {"canonical": "Crantz, History of Greenland",
                                           "slug": "crantz-1820", "aliases": []}})
    assert near.to(["Krantz"]) == ["source:crantz-1820"] and near.to(["Greenland"]) == []


def test_names_the_dictionary_ties_go_to_one_agent():
    row = {"spellings": "", "entries": "", "ties": [], "means": ""}
    rows_ = [{**row, "form": "Uwelen", "means": "black earth"}, {**row, "form": "Gambell"},
             {**row, "form": "Ulak", "ties": ["Uwelen"]}, {**row, "form": "Olak",
                                                         "means": "Black earth"},
             {**row, "form": "Mount Gambell"}]
    assert sorted(sorted(r["form"] for r in g) for g in B.together(rows_)) == [
        ["Gambell", "Mount Gambell"], ["Olak", "Ulak", "Uwelen"]]


def test_names_spelled_nearly_alike_go_to_one_agent():
    """Two agents at once gave Dezhnev an entry each, from *Deshneff* and *Semen Deshnev*."""
    row = {"spellings": "", "entries": "", "ties": [], "means": ""}
    got = B.together([{**row, "form": f} for f in ("Deshneff", "Pantelikha", "Semen Deshnev")])
    assert sorted(sorted(r["form"] for r in g) for g in got) == [
        ["Deshneff", "Semen Deshnev"], ["Pantelikha"]]


# ------------------------------------------------------------- what it files

def test_a_batch_goes_in_whole(book):
    filed(book, NEW, SPELL, NONE)
    store = E.load(book)
    got = store["person:stadukhin"]
    assert (got["by"], got["review"]) == (A, "mz")
    assert [(t["form"], t["auto"]) for t in got["aliases"]] == [("Stadukhin", True)]
    old = store["place:markova"]
    mark, new = old["aliases"]
    assert old["review"] == mark["review"] == "ed" and (new["by"], new["review"]) == (A, "mz")
    assert rows(book, "entity_link")["Tolstoukhov"]["entity"] == "none"
    assert R.filed(book, "e1") == {"entries": ["person:stadukhin"], "spellings": [
        ["person:stadukhin", "Stadukhin"], ["place:markova", "Pantelikha"]]}
    assert E.check(book)["errors"] == []


@pytest.mark.parametrize("tables, why", [
    ((NEW,), "no spelling"),
    ((SPELL,), "no such entry"),
    ((NEW.replace("person:stadukhin", "place:markova"),), "there already"),
    ((NEW, SPELL.replace("| Pantelikha", "| fair")), "read its lines"),
    ((NEW, SPELL.replace("Pantelikha | yes", "Pantelikhin | no")), "on no line"),
    ((NEW, SPELL.replace("| yes |", "| always |", 1)), "`yes`, `once` or `no`"),
    ((NEW.replace("[[place:markova]]", "[[place:nowhere]]"), SPELL), "place:nowhere"),
    ((NEW, SPELL, NONE.replace("none", "person:nobody")), "person:nobody"),
    ((NEW.replace("| description |", "| gloss |"), SPELL), "no column gloss"),
    ((NEW.replace("person:stadukhin", "disambig:stadukhin"),
      SPELL.replace("person:stadukhin", "disambig:stadukhin")), "the editor's to write"),
])
def test_a_batch_that_cannot_stand_files_nothing(book, capsys, tables, why):
    queue(book)
    was = {p: p.read_text() for p in E.ent_dir(book).rglob("*.md")}
    f = batch(book, *tables, NONE, name="e1-entry-01.md") if NONE not in tables else batch(
        book, *tables, name="e1-entry-01.md")
    capsys.readouterr()
    assert ent(book, "add", f, "--by", A, "--round", "e1", "--commit") == 1
    assert why in capsys.readouterr().out
    assert {p: p.read_text() for p in E.ent_dir(book).rglob("*.md")} == was
    assert db.read(book, "entity_link") == []


def test_a_spelling_the_batch_did_not_show_is_shown_and_then_taken(book, capsys):
    """The name asked about is not always the one the book uses: a try prints the lines."""
    queue(book)
    assert run(book, "claim", "e1", "entry") == 0
    f = batch(book, NEW, SPELL.replace("| Pantelikha", "| fair"), name="e1-entry-01.md")
    add = ["entity", "add", f, "--by", A, "--round", "e1", "--root", str(book), "--json"]
    capsys.readouterr()
    assert main(add) == 0
    assert "at the fair of Pantelikha" in capsys.readouterr().out
    assert main([*add, "--commit"]) == 0
    assert "fair" in [t["form"] for t in E.load(book)["place:markova"]["aliases"]]


def test_an_entry_made_meanwhile_for_a_name_much_alike_is_named(book, tmp_path, capsys):
    queue(book)
    assert run(book, "claim", "e1", "entry") == 0
    entry(tmp_path, "person:staduchin", canonical="Staduchin", aliases=[("Staduchin", True)])
    f = batch(book, NEW, SPELL, name="e1-entry-01.md")
    capsys.readouterr()
    assert ent(book, "add", f, "--by", A, "--round", "e1") == 0
    assert "person:staduchin" in capsys.readouterr().out


def test_nothing_is_written_without_being_told_to(book):
    f = batch(book, NEW, SPELL, NONE)
    assert ent(book, "add", f, "--by", A) == 0
    assert "person:stadukhin" not in E.load(book) and db.read(book, "entity_link") == []


def test_a_ruling_may_name_an_entry_of_its_own_batch(book, tmp_path):
    entry(tmp_path, "taxon:ursus", canonical="Ursus", aliases=[("fair", False)])
    line = next(b.line(b.text.index("fair")) for b in _blocks(book) if "fair" in b.text)
    f = batch(book, NEW, SPELL, f"| line | form | entity | note |\n"
                                f"| {line} | fair | person:stadukhin | |")
    assert ent(book, "add", f, "--by", A, "--commit") == 0
    r, = db.read(book, "entity_link")
    assert r["entity"] == "person:stadukhin"


def test_a_batch_whose_rulings_fail_late_leaves_the_store_as_it_was(book, monkeypatch):
    f, write = batch(book, NEW, SPELL, NONE), db.write

    def late(*a, commit=True, **k):
        return write(*a, commit=False, **k) if not commit else {"errors": ["the disk is full"]}
    monkeypatch.setattr(db, "write", late)
    was = {p: p.read_text() for p in E.ent_dir(book).rglob("*.md")}
    assert ent(book, "add", f, "--by", A, "--commit") != 0
    assert {p: p.read_text() for p in E.ent_dir(book).rglob("*.md")} == was


def test_two_agents_at_once_lose_nothing(book):
    spell = "| entry | spelling | auto | note |\n| place:markova | {} | no | |"
    fs = [batch(book, spell.format(w), name=f"{w}.md") for w in ("Pantelikha", "Stadukhin",
                                                                "Tolstoukhov")]
    ts = [threading.Thread(target=ent, args=(book, "add", f, "--by", A, "--commit")) for f in fs]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert {t["form"] for t in E.load(book)["place:markova"]["aliases"]} == {
        "Markova", "Pantelikha", "Stadukhin", "Tolstoukhov"}


def test_a_second_agent_is_told_what_the_first_filed(book, capsys):
    filed(book, NEW, SPELL)
    capsys.readouterr()
    assert ent(book, "add", batch(book, NEW, SPELL), "--by", "model:b", "--commit") == 1
    assert "there already, by model:a" in capsys.readouterr().out


# ------------------------------------------------------------- what a coordinator says

def test_an_entry_is_read_with_its_spellings_and_their_lines(book, capsys):
    filed(book, NEW, SPELL, NONE)
    got = said(capsys, book, "review", "e1", "--by", C)["out"]
    assert got["left"]["unread"] == 3
    by = {r["table"]: r for r in got["rows"]}
    assert by["entry"]["row"] == "person:stadukhin"
    assert by["entry"]["spellings"] == ["Stadukhin: yes"] and by["entry"]["lines"] == 2
    assert by["spelling"]["row"] == "place:markova/Pantelikha"
    assert "A village on the Anadyr." in by["spelling"]["of"]
    assert set(by) == {"entry", "spelling", "entity_link"}
    assert said(capsys, book, "review", "e1", "--by", A)["out"]["rows"] == []


def test_what_a_coordinator_says_is_taken_in(book):
    filed(book, NEW, SPELL, NONE)
    f = answers(book, "| entry | person:stadukhin | right |",
                "| spelling | place:markova/Pantelikha | drop |",
                "| entity_link | /Tolstoukhov | right |")
    assert run(book, "review", "e1", "--by", C, "--answers", f, "--commit") == 0
    store = E.load(book)
    got = store["person:stadukhin"]
    assert (got["by"], got["review"], got["aliases"][0]["review"]) == (A, C, C)
    assert [t["form"] for t in store["place:markova"]["aliases"]] == ["Markova"]
    assert rows(book, "entity_link")["Tolstoukhov"]["review"] == C
    assert B.unread(book) == [] and db.unread(book) == 0


def test_a_coordinator_changes_an_entry_by_writing_it_again(book):
    filed(book, NEW, SPELL)
    f = batch(book, "| entry | description |\n| person:stadukhin | A Cossack. |",
              "| entry | spelling | auto | note |\n| place:markova | Pantelikha | no | |")
    assert run(book, "review", "e1", "--by", C, "--answers", f, "--commit") == 0
    store = E.load(book)
    assert store["person:stadukhin"]["gloss"] == "A Cossack."
    assert store["person:stadukhin"]["canonical"] == "Stadukhin"
    assert store["person:stadukhin"]["review"] == C
    assert [t["auto"] for t in store["place:markova"]["aliases"]] == [True, False]


@pytest.mark.parametrize("line, why", [
    ("| entry | place:markova | drop |", "approved"),
    ("| entry | place:nowhere | right |", "no such entry"),
    ("| spelling | person:stadukhin/Pantelikha | right |", "no such spelling"),
    ("| entry | person:stadukhin | fine |", "not `right` or `drop`"),
    ("| entry | person:stadukhin | drop |", "points to it"),
])
def test_an_answer_that_cannot_stand_changes_nothing(book, tmp_path, capsys, line, why):
    filed(book, NEW, SPELL, NONE)
    entry(tmp_path, "place:other", gloss="See [[person:stadukhin]].")
    f = answers(book, line, "| entity_link | /Tolstoukhov | right |")
    capsys.readouterr()
    assert run(book, "review", "e1", "--by", C, "--answers", f, "--commit") == 1
    assert why in capsys.readouterr().out
    assert db.unread(book) == 1 and len(B.unread(book)) == 2


def test_an_entry_nothing_points_to_is_dropped_with_its_file(book):
    filed(book, NEW, SPELL)
    f = answers(book, "| entry | person:stadukhin | drop |")
    assert run(book, "review", "e1", "--by", C, "--answers", f, "--commit") == 0
    assert "person:stadukhin" not in E.load(book)


def test_the_editor_is_asked_what_an_agent_doubts(book, capsys):
    filed(book, NEW, SPELL, "| about | named | answer | note |\n| entity_link | /Tolstoukhov"
                            " | | the man, or the sloop of his name? |")
    q, = said(capsys, book, "doubts")["out"]
    assert q["row"] == "/Tolstoukhov" and json.dumps(q).count("sloop")


def test_the_words_still_unread_are_named_to_whoever_queues_entries(book, capsys):
    assert run(book, "queue", "e2", "--all", "--agent", "entry", "--what", "x", "--by", A) == 0
    assert "the word agents go first" in capsys.readouterr().err


def test_a_note_of_the_editors_holds_the_entry_it_links(book):
    from harness import rulings_db
    rulings_db.rule(book, "editorial_note", {"page": "1-022", "src": "0123456789abcdef",
                    "after": "", "says": "See [[place:markova]]."}, by="ed", commit=True, put=False)
    assert [x for x in E.pointing("place:markova", book) if "note of the editor's on 1-022" in x]


def test_a_batch_of_the_editors_says_it_wrote_entries(book):
    """Its rows are in the database and its entries are files: undone, it would be in half."""
    from harness import undo
    assert main(["entity", "add", batch(book, NEW, SPELL, NONE), "--by", "ed", "--commit",
                 "--root", str(book)]) == 0
    was = undo.last(book)
    assert "stadukhin.md" in was.refused and "markova.md" in was.refused


def test_a_batch_that_leaves_the_store_unreadable_is_put_back(book, monkeypatch):
    """It was filed, and called a failure, and sent out once more."""
    from harness.entity_batch import Batch

    def broken(self):
        raise E.Malformed("x.md: a card's heading is wrong")
    f = batch(book, NEW, SPELL)
    monkeypatch.setattr(Batch, "also", broken)
    was = {p: p.read_text() for p in E.ent_dir(book).rglob("*.md")}
    assert ent(book, "add", f, "--by", A, "--commit") != 0
    assert {p: p.read_text() for p in E.ent_dir(book).rglob("*.md")} == was
