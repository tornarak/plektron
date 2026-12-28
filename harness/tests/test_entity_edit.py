"""An entry changed by hand: the form on its card, another identity, and taking one out."""
from __future__ import annotations

import shutil

import pytest

from harness import entities as E
from harness import entity_edit as X
from harness import rulings_db as db
from harness.entity_file import EntryFile
from harness.generate import gen_path, generate
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, nfd, stores
from harness.tests.test_rulings_db import batch, made, run

REF = "1-021"


@pytest.fixture
def book(tmp_path):
    entry(tmp_path, "land:chukotka", canonical="Chukotka")
    entry(tmp_path, "place:markova", canonical="Markova", aliases=[("Markova", True)],
          gloss="A village.")
    p = E.path_for("place:markova", tmp_path)
    p.write_text(p.read_text().replace("- by: unrecorded\n- review: ed",
                                       "- by: model:a\n- review: mz\n- link: wikidata:Q1"))
    stores(tmp_path, REF, [("MainZone-P", lines_at(
        [nfd("They reached Markova in spring,"), nfd("and Anadyrsk after that.")]))])
    generate(REF, tmp_path)
    return tmp_path


def page(root) -> str:
    return gen_path(REF, root).read_text(encoding="utf-8")


def saved(root, ident="place:markova", **said) -> dict:
    was = X.fields(ident, root)
    return X.save(ident, {**was, **said}, root)


def test_what_is_saved_untouched_is_approved_and_keeps_who_wrote_it(book):
    p = E.path_for("place:markova", book)
    p.write_text(EntryFile.read(p.read_text()).text())       # its cells' spacing apart
    was = p.read_text()
    assert saved(book)["id"] == "place:markova"
    assert p.read_text() == was.replace("- review: mz", "- review: ed")
    assert 'resp="#mz"' in page(book)


def test_what_is_changed_is_the_editors(book):
    old, = X.fields("place:markova", book)["spellings"]
    got = saved(book, name="Markovo", inside="land:chukotka", position="64.68 170.41",
                description="A village on the Anadyr.\n\nSee [[land:chukotka]].",
                spellings=[old, {"form": "Anadyrsk", "lang": "", "auto": "yes", "note": ""}])
    assert got["pages"] == [REF]
    rec = E.load(book)["place:markova"]
    assert (rec["canonical"], rec["within"], rec["by"], rec["review"]) == (
        "Markovo", "land:chukotka", "ed", "ed")
    assert rec["gloss"].endswith("See [[land:chukotka]].") and rec["geo"]
    assert [(t["form"], t["by"]) for t in rec["aliases"]] == [
        ("Markova", "model:a"), ("Anadyrsk", "ed")]
    assert "wikidata:Q1" in E.path_for("place:markova", book).read_text()
    assert "Anadyrsk</name>" in page(book)


def test_a_spelling_taken_off_unlinks_its_pages(book):
    assert saved(book, spellings=[])["pages"] == [REF]
    assert "<name" not in page(book)


def test_a_spelling_changed_in_place_is_one_row(book):
    old, = X.fields("place:markova", book)["spellings"]
    saved(book, spellings=[{**old, "auto": "no", "note": "also a man"}])
    t, = E.load(book)["place:markova"]["aliases"]
    assert (t["auto"], t["note"], t["by"]) == (False, "also a man", "ed")


@pytest.mark.parametrize("said, why", [
    ({"inside": "land:nowhere"}, "resolves to nothing"),
    ({"slug": "Bad Slug"}, "slug"),
    ({"slug": "", "cls": "land"}, ""),
    ({"cls": "land", "slug": "chukotka"}, "an entry already"),
    ({"description": "See [[place:nowhere]]."}, "place:nowhere"),
])
def test_what_would_not_check_is_refused_and_nothing_changes(book, said, why):
    was = {p: p.read_text() for p in book.rglob("*.md")}
    got = saved(book, **said)
    assert got["error"] and why in got["error"] and str(book) not in got["error"]
    assert {p: p.read_text() for p in book.rglob("*.md")} == was


def test_an_entry_moves_to_another_class_with_all_that_names_it(book):
    entry(book, "place:other", gloss="Near [[place:markova]].")
    got = saved(book, cls="water", slug="markova-lake")
    assert got == {"id": "water:markova-lake", "pages": [REF]}
    store = E.load(book)
    assert "place:markova" not in store
    assert store["place:other"]["gloss"] == "Near [[water:markova-lake]]."
    assert 'type="hydronym"' in page(book) and "place:markova" not in page(book)


def test_where_a_thing_is_follows_its_class(book):
    saved(book, inside="land:chukotka")
    entry(book, "people:markovtsy")
    assert "error" not in saved(book, cls="people", inside="people:markovtsy")
    rec = E.load(book)["people:markova"]
    assert (rec["within"], rec["part_of"]) == (None, "people:markovtsy") or (
        rec["within"], rec["part_of"]) == ("", "people:markovtsy")


def test_a_word_cards_members_follow_a_rename(book):
    entry(book, "river:markova", canonical="Markova River")
    p = E.ent_dir(book) / "disambig/markova.md"
    p.parent.mkdir()
    p.write_text("# disambig:markova\n\n- by: ed\n- review: ed\n- members: place:markova "
                 "river:markova\n\n## forms\n\n| form | lang |\n|---|---|\n| Markovka | |\n\n"
                 "## gloss\n\nTwo things.\n")
    assert "error" not in saved(book, slug="markovo")
    assert "- members: place:markovo river:markova\n" in p.read_text()


def test_what_something_points_to_is_not_taken_out(book):
    entry(book, "place:other", extra="- within: land:chukotka\n")
    assert "place:other (`within`)" in X.delete("land:chukotka", book)["error"]
    assert "land:chukotka" in E.load(book)
    assert X.delete("place:markova", book) == {"id": "", "pages": [REF]}
    assert "place:markova" not in E.load(book) and "<name" not in page(book)


@pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
def test_the_rulings_follow_a_rename_and_hold_a_delete(tmp_path):
    root = made(tmp_path)
    entry(tmp_path, "place:uwelen", canonical="Uwelen")
    line = db.read(root, "entity_link") or "mz_1-021_l1_1"
    f = batch(root, "| line | form | entity | note |\n"
                    f"| {line} | {{Uwe'len}} | place:uwelen | |")
    assert run(root, "add", f, "--by", "model:a", "--commit") == 0
    assert "a ruling on" in X.delete("place:uwelen", root)["error"]
    assert "error" not in saved(root, "place:uwelen", slug="uelen")
    r, = db.read(root, "entity_link")
    assert (r["entity"], r["by"], r["review"]) == ("place:uelen", "model:a", "mz")
