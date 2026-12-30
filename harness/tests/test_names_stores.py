"""Files edited by hand hold a native word by its key, and are read as the word."""
from __future__ import annotations

import json

import pytest

from harness import annotations, detectors, entities, layout, names, text
from harness.tests.conftest import write_png, write_project
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, ruled, stores
from harness.tests.test_names import REF, nfd, small

STORE = "edition/entities"
LINES = ("They came to Uweˊlen, where keˊlet and keˊlɪt", "met the reinder.")


@pytest.fixture
def root(tmp_path):
    small(tmp_path, *LINES)
    return tmp_path


@pytest.fixture
def two(tmp_path):
    """A workspace of two books, each with a word the other lacks."""
    for stem, line in (("one", "They came to Uweˊlen."), ("two", "They met the keˊlet.")):
        book = write_project(tmp_path / "ws" / stem, stem)
        write_png(book / "scans" / f"{stem}-{REF}.png")
        stores(book, REF, [("MainZone-P", lines_at([nfd(line)]))])
        for p in book.glob("gt/*/chukchi-*"):
            p.rename(p.with_name(p.name.replace("chukchi", stem, 1)))
    (tmp_path / "ws/workspace.json").write_text(json.dumps({"text": "one"}))
    (tmp_path / "ws" / STORE).mkdir(parents=True)
    return tmp_path / "ws"


def test_a_store_is_read_as_the_words_its_keys_name(root):
    entry(root, "place:uelen", canonical="{Uwe'len}", gloss="Of {ke'let ke'li_t}, {=Łódź}.",
          aliases=[("{Uwe'len}", True)])
    rec = entities.load(root)["place:uelen"]
    assert (rec["canonical"], rec["aliases"][0]["form"]) == (nfd("Uweˊlen"),) * 2
    assert rec["gloss"] == nfd("Of keˊlet keˊlɪt, Łódź.")


@pytest.mark.parametrize("said, why", [
    ("{Uwe'lon}", "{Uwe'lon} names no word"), ("{Uwe'len", "a brace that holds no name"),
    ("{}", "")])
def test_a_store_with_a_bad_key_is_not_loaded(root, said, why):
    p = entry(root, "place:uelen", gloss=f"One.\nOf {said}.")
    line = p.read_text().split("\n").index(f"Of {said}.") + 1
    with pytest.raises(ValueError) as e:
        entities.load(root)
    assert f"{p}:{line}: " in str(e.value) and why in str(e.value)


def test_every_bad_key_of_a_file_is_named_at_once(root):
    with pytest.raises(names.Unnamed) as e:
        names.read("{Uwe'lon}\nfine {Uwe'len}\n{ke'lot}", root, STORE, "f.md")
    assert "f.md:1: " in str(e.value) and "f.md:3: " in str(e.value)
    assert "f.md:2: " not in str(e.value)


def test_a_marker_is_no_key(root):
    said = "a {{keˊlet|spirit}} and {ke'let}"
    assert names.read(said, root, STORE) == nfd("a {{keˊlet|spirit}} and keˊlet")


def test_what_is_stored_reads_back_and_is_stored_once(root):
    said = nfd("Of Uweˊlen’s keˊlet-folk, Łódź and Reindeer; “keˊlɪt”.")
    kept = names.stored(said, root, STORE)
    assert kept == nfd("Of {Uwe'len}’s {ke'let}-folk, {=Łódź} and Reindeer; “{ke'li_t}”.")
    assert names.read(kept, root, STORE) == said
    assert names.stored(kept, root, STORE) == kept
    assert names.loose(kept, root, STORE) == []


def test_a_mark_from_elsewhere_that_looks_like_a_books_word_is_listed(root):
    (row,) = names.doubtful("x\n{=Uwélen} and {=Łódź}", root, STORE, "f.md")
    assert row["at"] == "f.md:2" and row["like"].endswith(":Uwe'len}")


def test_a_shared_stores_key_is_the_declared_books_whichever_is_built(two):
    said = "{Uwe'len} and {two:ke'let}"
    for r in (two / "one", two / "two"):
        assert layout.store_text(r, STORE) == two / "one"
        assert names.read(said, r, STORE) == nfd("Uweˊlen and keˊlet")
        assert names.stored(nfd("Uweˊlen and keˊlet"), r, STORE) == said
        with pytest.raises(names.Unnamed):
            names.read("{ke'let}", r, STORE)


def test_a_store_a_text_holds_is_that_texts(two):
    (two / "two/edition/annotations").mkdir(parents=True)
    assert layout.store_text(two / "two", "edition/annotations") == two / "two"
    assert names.read("{ke'let}", two / "two", "edition/annotations") == nfd("keˊlet")


def test_two_books_and_none_declared_is_an_error(two):
    (two / "workspace.json").write_text("{}")
    with pytest.raises(layout.ProjectError, match="`text` names the text"):
        layout.store_text(two / "one", STORE)


# --------------------------------------------------------------- the loop, and the caches

def test_the_text_is_built_without_reading_a_key(root, monkeypatch):
    """A key is read against the text, so the text may not wait for one."""
    entry(root, "place:uelen", canonical="{Uwe'len} Reinder", aliases=[("Kolymsk", False)])

    def no(*a, **k):
        raise AssertionError("the text read a key")
    for mod, fn in ((entities, "load"), (entities, "cards"), (entities, "parse"),
                    (annotations, "load"), (names, "read"),
                    (names, "_vocabulary"), (detectors, "_lexicon")):
        monkeypatch.setattr(mod, fn, no)
    b = text.book(root)
    for ref in b.refs:
        b.page(ref)
    assert detectors.written_names(root) == {"kolymsk", "reinder"} <= b.words


def test_a_key_follows_the_page_it_is_read_on(root):
    """A word corrected on its page is no longer there under its old key."""
    entry(root, "place:uelen", gloss="Of {ke'let}.")
    assert entities.load(root)["place:uelen"]["gloss"] == nfd("Of keˊlet.")
    small(root, "They came to Uweˊlen, where keˊlat stood.", "They met the reinder.")
    with pytest.raises(names.Unnamed, match="ke'let"):
        entities.load(root)


def test_a_plain_name_added_to_an_entry_reaches_the_text(root):
    before = text._stamp(root)
    p = entry(root, "place:x", canonical="{Uwe'len}")
    keyed = text._stamp(root)
    p.write_text(p.read_text().replace("{Uwe'len}", "{ke'let}"))
    assert text._stamp(root) == keyed == before
    p.write_text(p.read_text().replace("{ke'let}", "Kolymsk"))
    assert text._stamp(root) != keyed and "kolymsk" in text.book(root).words


def test_the_words_are_gathered_once_for_every_process(root, monkeypatch):
    entry(root, "place:uelen", canonical="{Uwe'len}")
    entities.load(root)
    names._KEPT.clear()
    monkeypatch.setattr(names, "_gathered", lambda r: pytest.fail("gathered again"))
    assert entities.load(root)["place:uelen"]["canonical"] == nfd("Uweˊlen")


def test_a_correction_reaches_the_words_a_server_has_already_gathered(root):
    """The words are listed once a book, which is kept when only a correction is made."""
    line = text.book(root).lines(REF)[0]["line_id"]
    assert names.every(root, "They came") == {"They came"}
    ruled(root, "misprint", f"{line} | came | go", by="ed")
    assert names.every(root, "They go") == {"They go"} and not names.every(root, "They came")


def test_a_name_added_to_an_entry_cuts_no_page_into_words_again(root, monkeypatch):
    """It may close a hyphen, and never says where a word ends: the editor waited ten seconds
    for the whole of two books at each new spelling."""
    text.book(root).page(REF)
    cut, whole = [], text.Book._cut
    monkeypatch.setattr(text.Book, "_cut", lambda self, ref: cut.append(ref) or whole(self, ref))
    entry(root, "place:kolymsk", canonical="Kolymsk")
    b = text.book(root)
    assert b.page(REF) and "kolymsk" in b.words and cut == []
