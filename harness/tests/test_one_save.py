"""One action of the editor's is one save of the rulings (`rulings_db.one_save`), which also
names the files it wrote: what `ruling undo` goes by."""
from __future__ import annotations

import shutil

import pytest

from harness import doubts, entity_edit, hand
from harness import issues as I
from harness import rulings_db as db
from harness.tests.test_issues import LINES, M, book, filed  # noqa: F401
from harness.tests.test_lexicon_tokens import nfd

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")


def log(root) -> list[tuple[str, str]]:
    return [(r["committer"], r["message"]) for r in db._sql(
        db.home(root), "select committer, message from dolt_log;")]


def files(root) -> str:
    """The last line of the newest save's message."""
    return log(root)[0][1].splitlines()[-1]


def line_id(root) -> str:
    return db._page(root, "1-021")[0]["line_id"]


def test_accepting_a_misprint_is_one_save(book):  # noqa: F811
    filed(book, "teh", reads="the", kind="misprint")
    n = len(log(book))
    I.accept(book, 1, "ed")
    assert len(log(book)) == n + 1
    assert log(book)[0] == ("ed", "chukchi issue 1: fixed")
    assert db.stored(book, "misprint") and I.get(book, 1)["state"] == "fixed"
    assert db._sql(db.home(book), "select table_name from dolt_status;") == []


def test_a_fix_in_a_file_says_so(book):  # noqa: F811
    filed(book, "teh", reads="the", kind="misreading")
    I.accept(book, 1, "ed")
    assert files(book).startswith(db.FILES + "one/") and "1-021" in files(book)


def test_a_link_that_adds_a_spelling_names_the_entry(book):  # noqa: F811
    filed(book, "The dog", reads="event:thaw", kind="link")
    I.accept(book, 1, "ed", spelling=True)
    assert files(book).endswith("event/thaw.md")


def test_another_makers_save_in_between_is_left_alone(book, monkeypatch):  # noqa: F811
    filed(book, "teh", reads="the", kind="misprint")
    build = I._build

    def meanwhile(root, refs):
        db._sql(db.home(root), db._commit(
            ["insert into `round` (id, what, faults) values ('r', 'x', '');"], "open round r", M))
        return build(root, refs)
    monkeypatch.setattr(I, "_build", meanwhile)
    I.accept(book, 1, "ed")
    assert [w for w, _ in log(book)[:3]] == ["ed", M, "ed"]
    assert I.get(book, 1)["state"] == "fixed"


def test_a_file_is_named_though_another_makers_save_came_last(book):  # noqa: F811
    filed(book, "teh")
    with db.one_save(book) as save:
        I.reply(book, 1, "mine", "ed")
        save.wrote(book / "project.json")
        db._sql(db.home(book), db._commit(
            ["insert into `round` (id, what, faults) values ('r', 'x', '');"], "open round r", M))
    assert log(book)[0][0] == "ed" and files(book) == db.FILES + "one/project.json"
    assert log(book)[1][0] == M


def test_several_accepted_together_are_one_save(book):  # noqa: F811
    filed(book, "teh", reads="the", kind="misprint")
    filed(book, "barked", reads="barkt", kind="misprint")
    n = len(log(book))
    got = I.accept_each(book, [(1, "", ""), (2, "", "")], "ed")
    assert [g["refused"] for g in got] == ["", ""]
    assert len(log(book)) == n + 1 and len(db.stored(book, "misprint")) == 2


def test_a_word_ruled_as_printed_over_a_misprint_is_one_save(book):  # noqa: F811
    doubts.rule("1-021", 0, book, "teh => the", meant=False, commit=True)
    n = len(log(book))
    doubts.rule("1-021", 0, book, "teh => so", meant=True, commit=True)
    assert len(log(book)) == n + 1
    assert db.stored(book, "misprint") == [] and db.stored(book, "as_printed")


def test_what_was_written_before_a_failure_is_kept(book):  # noqa: F811
    filed(book, "teh")
    n = len(log(book))
    with pytest.raises(RuntimeError, match="broke"), db.one_save(book):
        I.reply(book, 1, "a", "ed")
        I.reply(book, 1, "b", "ed")
        raise RuntimeError("broke")
    assert [x["text"] for x in I.get(book, 1)["notes"]] == ["a", "b"]
    assert len(log(book)) == n + 1


def test_an_action_inside_another_is_part_of_it(book):  # noqa: F811
    filed(book, "teh")
    n = len(log(book))
    with db.one_save(book):
        with db.one_save(book):
            I.reply(book, 1, "a", "ed")
            I.reply(book, 1, "b", "ed")
        I.reply(book, 1, "c", "ed")
    assert len(log(book)) == n + 1


def test_an_entry_given_another_name_says_which_files(book):  # noqa: F811
    db.rule(book, "entity_link", {"line": line_id(book), "form": "spring",
                                  "entity": "event:thaw", "note": ""})
    said = entity_edit.fields("event:thaw", book)
    got = entity_edit.save("event:thaw", {
        "cls": "event", "slug": "spring", "name": said["name"], "inside": "", "position": "",
        "description": "", "spellings": said["spellings"]}, book)
    assert got.get("id") == "event:spring", got
    assert files(book).startswith(db.FILES) and "event/spring.md" in files(book)


def test_a_press_on_the_reading_screen_is_one_save(book):  # noqa: F811
    n = len(log(book))
    hand.save("1-021", [{"index": 0, "prior": nfd(LINES[0]), "misprint": "teh => the"},
                        {"index": 1, "prior": nfd(LINES[1]), "misprint": "barked => barkt"}],
              book)
    assert len(db.stored(book, "misprint")) == 2 and len(log(book)) == n + 1
    assert db.FILES not in log(book)[0][1]


def test_nothing_saved_is_no_save(book):  # noqa: F811
    n = len(log(book))
    with db.one_save(book) as save:
        save.wrote(book / "project.json")
    assert len(log(book)) == n
