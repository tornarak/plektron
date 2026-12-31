"""A share of the pages is read twice, by a reader the first reading is kept from, and the
lines read two ways are the editor's to settle: that is where the book's error rate is from."""
from __future__ import annotations

import json
import shutil

import pytest

from harness import rulings_db as db
from harness import twice
from harness.accept import accept, land
from harness.cli import main
from harness.doubts import answer, asked
from harness.layout import ProjectError, _project, project, stem_for
from harness.tests.conftest import write_project
from harness.tests.test_landing import LINES, REF, M, say
from harness.tests.test_lookup import nfd
from harness.tests.test_readings import _page

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")


@pytest.fixture
def root(tmp_path):
    """One accepted page of a workspace's one book, every page of which is read twice."""
    top = tmp_path / "jesup"
    book = top / "book"
    write_project(book)
    (top / "workspace.json").write_text("{}")
    _page(book, texts=LINES, flag=None)
    share(book, 1)
    db.create(book)
    say(book, 1, misprint={"plian": "plain"})
    accept(REF, book, commit=True)
    land([REF], book, M)
    return book


def share(book, x) -> None:
    p = book / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"read_twice": x}))
    _project.cache_clear()


def read_again(root, **changed) -> None:
    """A second reader's proposal in the copy: the first's words but for these lines."""
    copy = twice.copy_of(root)
    p = copy / "review" / REF / "proposal.json"
    assert not p.exists()
    doc = json.loads((root / "review" / REF / "proposal.json").read_text(encoding="utf-8"))
    for i, t in changed.items():
        doc["lines"][i[1:]]["text"] = nfd(t)
    p.write_text(json.dumps(doc), encoding="utf-8")


def test_the_book_sets_the_share_and_nobody_can_draw_again(root):
    assert twice.drawn(root) == [REF]
    share(root, 0)
    assert twice.drawn(root) == []
    share(root, 2)
    with pytest.raises(ProjectError, match="read_twice"):
        project(root)


def test_the_copy_holds_nothing_of_the_first_reading(root):
    copy = twice.lay([REF], root)
    assert (copy / "mz/ocr").is_dir() and (copy / "scans").is_dir()
    assert list((copy / "review" / REF).iterdir()) == []
    assert list((copy / "llm/ocr").iterdir()) == []
    assert db.stored(copy, "misprint") == [] and len(db.stored(root, "misprint")) == 1


def test_a_second_reading_comes_home_and_the_copy_goes(root):
    twice.lay([REF], root)
    assert [r["state"] for r in twice.take(root)] == ["being read"]
    read_again(root)
    assert [r["state"] for r in twice.take(root)] == ["read twice"]
    assert not twice.copy_of(root).exists()
    assert (root / "mz/ocr").is_dir() and any((root / "mz/ocr").iterdir())
    assert twice.differ(REF, root) == []


def test_a_first_reading_written_over_meanwhile_is_no_second(root):
    twice.lay([REF], root)
    say(root, 2, text="set above its fellow")
    with pytest.raises(ValueError, match="first reading has changed"):
        twice.take(root)


def test_a_line_read_two_ways_is_the_editors_and_gives_the_error_rate(root):
    twice.lay([REF], root)
    read_again(root, _2="set above its fellow", _3="and a ward br")
    twice.take(root)
    assert twice.differ(REF, root) == [
        {"line": 2, "first": "follow", "second": "fellow", "to": "set above its fellow"},
        {"line": 3, "first": "word", "second": "ward", "to": "and a ward br"}]
    assert [(q["line"], q["form"], q["second"]) for q in asked(REF, root)
            if q["ask"] == "read twice"] == [("2", "follow", "fellow"), ("3", "word", "ward")]
    answer(REF, 2, root, "set above its fellow", commit=True)
    answer(REF, 3, root, commit=True)                       # the first had it right
    m = twice.measure(REF, root)
    assert (m["differ"], m["open"], m["lines_wrong"], m["letters_wrong"]) == (2, 0, 1, 1)
    assert not [q for q in asked(REF, root) if q["ask"] == "read twice"]


def test_the_verb_lays_the_copy_out_then_takes_it_in(root, capsys):
    def run(*more) -> str:
        capsys.readouterr()
        assert main(["reading", "twice", "--root", str(root), *more]) == 0
        return "".join(capsys.readouterr())
    assert "to be read" in run() and not twice.copy_of(root).exists()
    assert f"--root {twice.copy_of(root)}" in run("--commit")
    assert "being read" in run() and "being read" in run("--commit")
    read_again(root)
    assert "read twice" in run("--commit") and not twice.copy_of(root).exists()


def test_the_books_of_a_workspace_are_out_at_once(root):
    other = root.parent / "other"
    write_project(other)
    copies = [twice.copy_of(r) for r in (root, other)]
    assert copies[0].parent != copies[1].parent
    twice.lay([REF], root)
    assert (copies[0].parent / "other").exists() and not copies[1].exists()


def test_the_copy_holds_no_generated_page_of_what_is_read_again(root):
    (root / "tei").mkdir(exist_ok=True)
    page, header = root / "tei" / f"{stem_for(REF, root)}.xml", root / "tei/corpus-header.xml"
    page.write_text("<TEI/>")
    header.write_text("<teiHeader/>")
    copy = twice.lay([REF], root)
    assert [p.name for p in (copy / "tei").iterdir()] == [header.name]
    assert page.exists()


def test_a_third_reading_is_set_beside_the_text_as_the_editor_left_it(root):
    assert twice.drawn(root, 3) == []                       # nobody has read it twice yet
    twice.lay([REF], root)
    read_again(root, _2="set above its fellow")
    twice.take(root)
    answer(REF, 2, root, "set above its fellow", commit=True)
    assert twice.drawn(root, 3) == [REF]
    twice.lay([REF], root, 3)
    read_again(root, _2="set above its fellow", _3="and a ward br")
    twice.take(root)
    assert twice.nth_path(REF, root, 3).exists()
    assert [d["line"] for d in twice.differ(REF, root)] == [2]      # the second is as it was
    assert twice.differ(REF, root, 3) == [
        {"line": 3, "first": "word", "second": "ward", "to": "and a ward br"}]
    assert [(q["line"], q["second"]) for q in asked(REF, root)
            if q["ask"] == "read twice"] == [("3", "ward")]
    answer(REF, 3, root, "and a ward br", commit=True)
    assert not [q for q in asked(REF, root) if q["ask"] == "read twice"]
    m = twice.measure(REF, root, 3)
    assert (m["differ"], m["open"], m["lines_wrong"]) == (0, 0, 2)


def test_what_two_later_readers_both_say_is_asked_once(root):
    for nth in (2, 3):
        twice.lay([REF], root, nth)
        read_again(root, _3="and a ward br")
        twice.take(root)
    assert len([q for q in asked(REF, root) if q["ask"] == "read twice"]) == 1


def test_the_verb_lays_out_a_third_round_only_when_asked(root, capsys):
    def run(*more) -> str:
        capsys.readouterr()
        assert main(["reading", "twice", "--root", str(root), *more]) == 0
        return "".join(capsys.readouterr())
    run("--commit")
    read_again(root)
    run("--commit")
    assert not twice.copy_of(root).exists()
    assert "to be read" in run("--third") and not twice.copy_of(root).exists()
    assert f"--root {twice.copy_of(root)}" in run("--third", "--commit")
    assert "being read" in run("--third")
    read_again(root)
    assert "read" in run("--third", "--commit")
    assert twice.nth_path(REF, root, 3).exists() and not twice.copy_of(root).exists()
