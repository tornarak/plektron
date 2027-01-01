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


def test_a_table_of_descriptions_goes_in_and_the_entries_keep_their_marks(book):
    from harness.cli import main
    f = book / "cuts.md"
    f.write_text("| entry | description |\n|---|---|\n"
                 "| place:markova | A town of [[land:chukotka]]. |\n| land:chukotka | |\n")
    was = E.path_for("place:markova", book).read_text()
    assert main(["entity", "describe", str(f), "--root", str(book)]) == 0
    assert E.path_for("place:markova", book).read_text() == was
    assert main(["entity", "describe", str(f), "--root", str(book), "--commit"]) == 0
    got = E.load(book)
    rec = got["place:markova"]
    assert (rec["gloss"], rec["by"], rec["review"]) == ("A town of [[land:chukotka]].",
                                                        "model:a", "mz")
    assert E.UNWRITTEN in E.path_for("land:chukotka", book).read_text()


@pytest.mark.parametrize("row, why", [
    ("| place:nowhere | A town. |", "no entry place:nowhere"),
    ("| disambig:markova | Two towns. |", "a card"),
    ("| land:chukotka | See [[place:nowhere]]. |", "place:nowhere"),
    ("| place:markova | A hamlet. |", "twice"),
])
def test_a_table_of_descriptions_goes_in_whole_or_not_at_all(book, row, why):
    f = book / "cuts.md"
    f.write_text("| entry | description |\n|---|---|\n| place:markova | A town. |\n" + row)
    rows, errors = X.describe([f], book, write=True)
    assert why in "; ".join(errors)
    assert E.load(book)["place:markova"]["gloss"] == "A village."


def test_a_name_said_to_be_in_no_book_is_held_to_it(book):
    from harness.cli import main
    # Markova is printed, and links to another entry, so it is not this one's.
    fine = [("Лена", "unprinted"), ("Markova", "unprinted")]
    entry(book, "river:lena", aliases=fine)
    assert E.misnamed_unprinted(book) == []
    entry(book, "river:lena", aliases=[*fine, ("Anadyrsk", "unprinted")])
    error, = E.misnamed_unprinted(book)
    assert "river:lena: Anadyrsk is `unprinted`" in error and f"{REF} prints it" in error
    assert main(["entity", "check", "--root", str(book)]) == 1


def test_a_spelling_on_no_page_is_listed_with_what_was_counted(book, capsys):
    from harness.cli import main
    entry(book, "place:markova", aliases=[("Markova", True), ("Markovo", "no"),
                                          ("Марково", "unprinted")])
    assert main(["entity", "occurrences", "place:markova", "--json", "--root", str(book)]) == 0
    said = capsys.readouterr().out
    assert said.count('"form": "Markovo"') == 1 and '"form": "Марково"' not in said
    assert "spellings no page has" in said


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


def test_a_save_reads_the_stores_once_however_many_pages_it_reaches(book, monkeypatch):
    """Read again for each page, an entry named all through the book took minutes to save."""
    from harness import generate as gen
    for ref in ("1-022", "1-023"):
        stores(book, ref, [("MainZone-P", lines_at([nfd("Markova again.")]))])
        generate(ref, book)
    read, real = [], gen.stores
    monkeypatch.setattr(gen, "stores", lambda root: read.append(root) or real(root))
    assert saved(book, spellings=[])["pages"] == [REF, "1-022", "1-023"]
    assert len(read) == 1


def test_a_save_that_changes_no_link_builds_no_page(book, monkeypatch):
    saved(book)                                          # approved, which a link does show
    from harness import generate as gen
    built, real = [], gen.generate
    monkeypatch.setattr(gen, "generate", lambda ref, *a, **k: built.append(ref) or real(ref, *a, **k))
    assert saved(book, description="A town.", inside="land:chukotka",
                 position="64.68 170.41")["pages"] == [] and built == []
    assert E.load(book)["place:markova"]["gloss"] == "A town."
    saved(book, name="Markovo")
    assert built == [REF]


def test_a_page_is_built_of_no_field_a_save_may_change_without_building_it(book, monkeypatch):
    from harness import generate as gen
    from harness.refresh import UNSEEN

    class Entry(dict):
        def __getitem__(self, k):
            assert k not in UNSEEN, k
            return super().__getitem__(k)

        def get(self, k, default=None):
            return self[k] if k in self else default
    real, rec = E.load, E.load(book)["place:markova"]
    assert UNSEEN <= {*rec, *rec["aliases"][0]}
    monkeypatch.setattr(gen, "load", lambda root: {
        i: Entry(r, aliases=[Entry(t) for t in r["aliases"]]) for i, r in real(root).items()})
    assert gen.build(REF, book, gen.stores(book))[0] == page(book)
