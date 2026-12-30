"""What each picture shows, said for a reader who cannot see it (`harness/picture_text.py`):
the table `picture_text`, what it refuses, and which row answers for a picture."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from harness import pages, pictures, rulings
from harness import picture_text as P
from harness import rulings_db as db
from harness.tests.test_entities import entry
from harness.tests.test_pictures import _ledger, _row
from harness.tests.test_rulings_db import A, add, made, one, run

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")

SLEDGE = "fig:chukchi-1-044/001"
WOLF = "commons:Wolf.jpg"


def said(picture: str, alt: str, longer: str = "", note: str = "") -> str:
    return f"| picture | alt | longer | note |\n| {picture} | {alt} | {longer} | {note} |"


@pytest.fixture
def book(tmp_path: Path) -> Path:
    return made(tmp_path)


@pytest.fixture
def boxed(monkeypatch):
    """Every figure named `001` is on its page, and no other."""
    monkeypatch.setattr(pictures, "_figure", lambda _root, _ref, key: key == "001" or None)


def another(book: Path) -> Path:
    root = book.parent / "two"
    root.mkdir()
    (root / "project.json").write_text('{"stem": "materials", "native_langs": ["ckt"]}')
    return root


def test_a_row_is_found_by_its_picture(book, boxed):
    assert add(book, said(SLEDGE, "A sledge.")) == 0
    assert P.said(book)[SLEDGE] == P.Said("A sledge.", "", "#llm")
    assert P.figure(book, "1-044", "001") == SLEDGE


def test_the_longer_text_is_the_full_one():
    assert P.Said("A tree.", "A tree of five.", "#llm").full == "A tree of five."
    assert P.Said("A tree.", "", "#llm").full == "A tree."


def test_the_editors_yes_raises_the_rank(book, boxed):
    assert add(book, said(SLEDGE, "A sledge.")) == 0
    assert run(book, "answer", "picture_text", SLEDGE, "--commit") == 0
    assert P.said(book)[SLEDGE].rank == "#gt"
    assert add(book, said(WOLF, "A wolf."), by="ed") == 0
    assert P.said(book)[WOLF].rank == "#ed"


def test_this_books_row_comes_before_anothers(book):
    other = another(book)
    assert add(book, said(WOLF, "A wolf, lying down.")) == 0
    assert P.said(other)[WOLF].alt == "A wolf, lying down."
    assert add(other, said(WOLF, "A grey wolf.")) == 0
    assert P.said(other)[WOLF].alt == "A grey wolf."
    assert P.said(book)[WOLF].alt == "A wolf, lying down."


def test_a_commons_title_is_one_name_however_it_is_spelled(book):
    assert add(book, said("commons:canis lupus.jpg", "A wolf.")) == 0
    assert one(book, "picture_text")["picture"] == "commons:Canis_lupus.jpg"


def test_a_file_with_an_accent_in_its_name_can_be_read_over_and_ratified(book):
    """`\u00e4` is a native vowel in a word, and a letter of the title in a file's name."""
    name = "commons:Panoraaman\u00e4k\u00f6ala_(s\u00e4\u00e4t\u00f6).jpg"
    assert add(book, said(name, "A church.")) == 0
    assert run(book, "answer", "picture_text", name, "--commit") == 0
    assert one(book, "picture_text")["review"] == "ed"


@pytest.mark.parametrize("letter, count, goes", [("\u00e9", 140, True), ("e", 141, False)])
def test_alt_stops_at_140(book, letter, count, goes):
    """Counted in letters as a reader counts them, though an accent is stored apart."""
    rep = db.write(book, {"picture_text": [
        {"picture": WOLF, "alt": letter * count, "longer": "", "note": ""}]}, A)
    assert rep["committed"] is goes
    assert goes or "alt is 141 letters" in rep["errors"][0]


@pytest.mark.parametrize("row, why", [
    (said(WOLF, ""), "alt is required"),
    (said(WOLF, "A wolf lying down.", "A wolf."), "longer"),
    (said("fig:nowhere", "A sledge."), "fig:<book>-PP-NNN"),
    (said("none", "A sledge."), "names no picture"),
    (said("fig:chukchi-1-044/009", "A sledge."), "no picture is boxed"),
    (said("file:edition/images/gone.jpg", "A man."), "no such file"),
])
def test_a_bad_row_is_refused(book, boxed, capsys, row, why):
    assert add(book, row) == 1
    assert why in capsys.readouterr().out
    assert db.read(book, "picture_text") == []


def test_a_native_word_is_written_as_its_key(book, boxed):
    assert add(book, said(SLEDGE, "The {ke'let}, drawn as a man.")) == 0
    assert one(book, "picture_text")["alt"] == "The keˊlet, drawn as a man."
    assert add(book, said(WOLF, "A {no'thing}.")) == 1


def test_a_new_row_leaves_every_page_up_to_date(book):
    """No page file is built from one, so none is out of date for it."""
    before = pages._as_ruled(book)
    assert add(book, said(WOLF, "A wolf.")) == 0
    assert pages._as_ruled(book) == before


def test_a_database_older_than_the_table_reads_and_gets_it_with_its_first_row(book):
    with db._alone(book) as d:
        db._sql(d, "drop table picture_text; call dolt_commit('-Am', 'an older database');")
    assert P.said(book) == {} and rulings.languages(book) == {}
    assert add(book, said(WOLF, "A wolf.")) == 0
    assert P.said(book)[WOLF].alt == "A wolf."


def test_a_picture_no_longer_shown_is_reported(book):
    """An entry takes another picture, and what was said of the first says nothing now."""
    entry(book, "taxon:wolf", extra="- image: commons:Wolf.jpg\n")
    _ledger(book, files={"Wolf.jpg": _row(), "Bear.jpg": _row()})
    assert add(book, said(WOLF, "A wolf."), said("commons:Bear.jpg", "A bear.")) == 0
    got = [r for r in rulings.dead(book, ["1-021"])["dead"] if r["kind"] == "picture_text"]
    assert [(r["key"], r["cost"]) for r in got] == [("commons:Bear.jpg", "report")]


def test_a_picture_wikidata_picks_is_named(book):
    entry(book, "taxon:wolf", extra="- link: wikidata:Q18498\n")
    _ledger(book, p18={"Q18498": "Wolf.jpg"}, files={"Wolf.jpg": _row()})
    assert P.shown(book) == {WOLF: ["taxon:wolf"]}
