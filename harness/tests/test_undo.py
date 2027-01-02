"""The last save taken back (`harness/undo.py`): out of the history where nobody has it yet,
by a new save where it was pushed, and never somebody else's."""
from __future__ import annotations

import json
import shutil

import pytest

from harness import issues as I
from harness import rulings_db as db
from harness import undo as U
from harness.cli import main
from harness.generate import generate
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_issues import M, book, filed, page  # noqa: F401
from harness.tests.test_one_save import line_id, log
from harness.tests.test_rulings_db import git

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")


def head(root) -> str:
    return db._sql(db.home(root), "select commit_hash from dolt_log limit 1;")[0]["commit_hash"]


def back(root) -> dict:
    return U.undo(root, U.last(root).commit)


@pytest.fixture
def pushed(book, tmp_path_factory):  # noqa: F811
    """`push()` puts the rulings in a git remote of the book's own."""
    hub, top = tmp_path_factory.mktemp("remote") / "hub.git", book.parent
    git(top, "init", "-q", "--bare", str(hub))
    (top / ".gitignore").write_text("rulings/\n")
    for argv in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"],
                 ["remote", "add", "origin", str(hub)], ["push", "-q", "origin", "HEAD"]):
        git(top, *argv)
    return lambda: db.push(book)


def test_an_unpushed_save_leaves_the_history(book):  # noqa: F811
    before = head(book)
    filed(book, "teh", "a slip")
    was = U.last(book)
    assert (was.book, was.refused, was.pushed, was.pages) == ("chukchi", "", False, [])
    assert [(r["table"], r["row"], r["did"]) for r in was.rows] == [("issue", "#1", "added")]
    assert "a slip" in was.rows[0]["now"] and was.rows[0]["was"] == ""
    got = back(book)
    assert got["undone"] == was.commit and not got["pushed"]
    assert head(book) == before and I.load(book) == []


def test_undoing_an_accepted_misprint_takes_back_all_of_it(book):  # noqa: F811
    was = page(book)
    filed(book, "teh", reads="the", kind="misprint")
    I.accept(book, 1, "ed")
    assert page(book) != was
    assert back(book)["pages"] == ["1-021"]
    assert page(book) == was and I.get(book, 1)["state"] == "open"
    assert db.stored(book, "misprint") == []


def test_a_language_taken_back_builds_the_pages_that_print_the_form(book):  # noqa: F811
    was = page(book)
    filed(book, "Uweˊlen", reads="none", kind="language")
    I.accept(book, 1, "ed")
    assert db.stored(book, "language") and [r for _, r in U.last(book).pages] == ["1-021"]
    back(book)
    assert page(book) == was and db.stored(book, "language") == []


def test_a_save_since_the_preview_refuses(book):  # noqa: F811
    filed(book, "teh", "a slip")
    seen = U.last(book).commit
    I.reply(book, 1, "more", "ed")
    with pytest.raises(U.UndoError, match="saved since"):
        U.undo(book, seen)
    assert len(I.get(book, 1)["notes"]) == 1


def test_pushed_saves_are_undone_one_after_another(book, pushed):  # noqa: F811
    filed(book, "teh", "first")
    filed(book, "dog", "second")
    pushed()
    assert U.last(book).pushed
    first = back(book)
    assert first["pushed"] and [x["says"] for x in I.load(book)] == ["first"]
    assert log(book)[0] == ("ed", f"undo {first['undone']}: chukchi issue 2")
    back(book)
    assert I.load(book) == [] and db._apart(db.home(book)) == (2, 0)


def test_a_save_after_undoing_a_pushed_one_is_the_next_to_go(book, pushed):  # noqa: F811
    filed(book, "teh", "first")
    filed(book, "dog", "second")
    pushed()
    back(book)
    filed(book, "man", "third")
    back(book)
    assert [x["says"] for x in I.load(book)] == ["first"]
    back(book)
    assert I.load(book) == []


def test_somebody_elses_save_is_not_taken_back(book):  # noqa: F811
    filed(book, "teh", "mine")
    filed(book, "dog", "theirs", by=M)
    was = U.last(book)
    assert M in was.refused
    with pytest.raises(U.UndoError, match=M):
        U.undo(book, was.commit)
    assert len(I.load(book)) == 2


def test_a_fix_kept_in_a_file_is_not_taken_back(book):  # noqa: F811
    filed(book, "teh", reads="the", kind="misreading")
    I.accept(book, 1, "ed")
    was = U.last(book)
    assert "1-021" in was.refused and db.FILES not in was.what
    with pytest.raises(U.UndoError):
        U.undo(book, was.commit)
    assert I.get(book, 1)["state"] == "fixed"


def test_the_databases_own_upkeep_is_where_it_ends(book):  # noqa: F811
    was = U.last(book)
    assert was.refused and not was.rows
    with pytest.raises(U.UndoError):
        U.undo(book, was.commit)


def test_a_link_to_an_entry_since_deleted_is_not_put_back(book):  # noqa: F811
    at = {"line": line_id(book), "form": "spring", "note": ""}
    db.rule(book, "entity_link", {**at, "entity": "event:thaw"})
    db.rule(book, "entity_link", {**at, "entity": "none"})
    (book / "edition/entities/event/thaw.md").unlink()
    assert "event:thaw" in U.last(book).refused


def test_the_newest_save_may_be_another_books(book):  # noqa: F811
    two = book.parent / "two"
    two.mkdir()
    (two / "project.json").write_text(json.dumps(
        {"stem": "koryak", "prose_langs": ["en"], "native_langs": ["ckt"]}))
    stores(two, "1-005", [("MainZone-P", lines_at(["He saw teh dog."]))])
    for p in two.rglob("chukchi-*"):                # the fixture writes one book's names
        p.rename(p.with_name(p.name.replace("chukchi", "koryak")))
    entry(two, "event:thaw", review="ed", aliases=[("spring", False)])
    generate("1-005", two)
    I.file(two, "words", "1-005", "x", "ed", quote="teh", reads="the", kind="misprint")
    I.accept(two, 1, "ed")
    at = two / "tei" / "koryak-1-005.xml"
    fixed = at.read_text()
    was = U.last(book)
    assert was.book == "koryak" and [(b.name, r) for b, r in was.pages] == [("two", "1-005")]
    assert back(book)["pages"] == ["koryak-1-005"] and at.read_text() != fixed


def test_the_command_says_what_would_go_and_takes_it_back_with_commit(book, capsys):  # noqa: F811
    def run(*argv):
        return main(["ruling", "undo", *argv, "--root", str(book)])
    filed(book, "Uweˊlen", "a slip")
    at = head(book)
    capsys.readouterr()
    assert run() == 0 and head(book) == at
    said = capsys.readouterr().out
    assert "chukchi issue 1" in said and "{Uwe'len}" in said and "Uweˊlen" not in said
    assert run("--commit") == 0 and I.load(book) == []
    assert run("--commit") == 1


def test_the_command_says_that_what_was_pushed_stays_public(book, pushed, capsys):  # noqa: F811
    filed(book, "teh", "a slip")
    pushed()
    assert main(["ruling", "undo", "--root", str(book)]) == 0
    assert "stays in the public history" in capsys.readouterr().err


def test_the_time_is_the_editors_own(book, monkeypatch):  # noqa: F811
    import time
    monkeypatch.setenv("TZ", "Asia/Kamchatka")
    time.tzset()
    try:
        made = filed(book, "teh", "a slip")["made"]
        assert U.last(book).made[:16] == made[:16]
    finally:
        monkeypatch.undo()
        time.tzset()


def test_a_page_that_cannot_be_built_does_not_make_it_a_refusal(book, monkeypatch, capsys):  # noqa: F811
    """It is undone: told that it failed, one would press again and take back the next."""
    filed(book, "teh", reads="the", kind="misprint")
    I.accept(book, 1, "ed")
    at = U.last(book).commit

    def broken(*_):
        raise RuntimeError("no such zone")
    monkeypatch.setattr(I, "_build", broken)
    got = U.undo(book, at)
    assert got["undone"] == at and got["pages"] == []
    assert "1-021" in got["unbuilt"] and "no such zone" in got["unbuilt"]
    assert I.get(book, 1)["state"] == "open"
