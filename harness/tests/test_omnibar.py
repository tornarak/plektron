"""The omnibar's list of places: what is in it, what each is found by, and how it is sent."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest
from test_entities import entry

from harness import folios
from harness.tests.test_edition_runs import _app, _write
from harness.tests.test_edition_runs import book as _book
from harness.web import omnibar

book = _book


@pytest.fixture
def rows(book: Path) -> list[list[str]]:
    _write(book, "edition/toc.json", json.dumps({"entries": [
        {"id": "front.alphabet", "level": 0, "title": "Alphabet", "page_start": 10},
        {"id": "chII", "level": 1, "chapter": "II", "number": "II", "title": "Trade",
         "page_start": 53}]}))
    folios.record("1-020", "90", True, book)
    return omnibar.places(book)


def _of(rows, kind: str) -> dict[str, list[str]]:
    return {r[1]: r for r in rows if r[0] == kind}


def test_a_page_is_there_by_its_number_and_a_list_by_its_name(rows):
    page = _of(rows, "page")["p. 90"]
    assert page[3] == "/page/90" and "90" in page[4].split("\n")
    assert _of(rows, "page of the book")["List of Illustrations"][3] == "/run/illustrations"
    assert _of(rows, "page of the edition")["Lexicon"][3] == "/lexicon"


def test_every_leaf_is_there_by_its_scan(rows):
    """A cover or a blank has no other number."""
    by = {code: r for r in rows for code in r[4].split("\n") if code.startswith("1-0")}
    assert by["1-020"][1] == "p. 90"
    assert by["1-013"][0] == "leaf" and by["1-013"][3] == "/page/1-013"


def test_what_the_text_does_not_open_is_no_place(rows):
    """Chapter II is in the Contents, and no page here has its heading."""
    assert "II. Trade" not in _of(rows, "chapter")


def test_a_name_is_found_by_plain_letters_and_in_its_own_alphabet():
    assert omnibar.found_by("Taˊn˙ñɪn") == "tannin"
    assert omnibar.found_by("Tale", "Сказка") == "skazka\nсказка"
    assert omnibar.found_by("Кэ́lэ") == "kele\nкэlэ"
    assert omnibar.found_by("Velikaya", "velikaya", "") == ""       # the bar has the name


def test_a_word_of_several_meanings_goes_by_one_name(book: Path):
    """By its card's title, and is found by every spelling."""
    for slug in ("koryak", "russians"):
        entry(book, f"people:{slug}", canonical=slug.title())
    _write(book, "edition/entities/disambig/tannit.md",
           "# disambig:tannit\n\n- by: ed\n- review: ed\n- title: Tannit\n"
           "- members: people:koryak people:russians\n\n## forms\n\n| form | lang |\n|---|---|\n"
           "| Tannit | ckt |\n| Aannitan | ckt |\n| таньги | ru |\n")
    [(said, found)] = [(r[1], r[4]) for r in omnibar.places(book) if r[0] == "ambiguous term"]
    assert said == "Tannit" and {"aannitan", "таньги"} <= set(found.split("\n"))


def test_the_list_is_sent_small_and_not_twice(book: Path):
    c = _app(book)
    r = c.get("/edition/places.json", headers={"accept-encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip" and r.json()
    plain = c.get("/edition/places.json", headers={"accept-encoding": "identity"})
    assert "content-encoding" not in plain.headers and plain.json() == r.json()
    again = c.get("/edition/places.json", headers={"if-none-match": r.headers["etag"]})
    assert again.status_code == 304 and not again.content
    folios.record("1-020", "91", True, book)
    changed = c.get("/edition/places.json", headers={"if-none-match": r.headers["etag"]})
    assert changed.status_code == 200 and "p. 91" in changed.text


def test_two_makings_are_the_same_bytes(book: Path):
    a = omnibar._packed.__wrapped__(str(book), "places", "s", "k")
    b = omnibar._packed.__wrapped__(str(book), "places", "s", "k")
    assert a == b and gzip.decompress(a.small) == a.raw


def test_a_page_asks_for_nothing_of_the_bars_until_it_is_opened(book: Path):
    """It names the script and the list, and loads neither."""
    page = _app(book).get("/edition/").text
    assert "data-places='/edition/places.json'" in page and "omnibar.js'" in page
    assert "<script src=\"/static/js/omnibar.js" not in page


# --- what the bar makes of what is typed (`omnibar.js`) ----------------------------------

def _js(tmp_path: Path, said: str, **given):
    """What an expression over the bar's own functions gives."""
    import shutil
    import subprocess

    from harness.web import STATIC
    node = shutil.which("node") or shutil.which("bun")
    if node is None:
        pytest.skip("no JavaScript to run it with")
    (tmp_path / "t.mjs").write_text(
        f"import {{search, find, quoted, pointed, plain}} from {json.dumps((STATIC / 'js/omnibar.js').as_uri())};\n"
        + "".join(f"const {k} = {json.dumps(v)};\n" for k, v in given.items())
        + f"console.log(JSON.stringify({said}));")
    (tmp_path / "package.json").write_text('{"type": "module"}')
    r = subprocess.run([node, str(tmp_path / "t.mjs")], capture_output=True, text=True, timeout=30)
    assert r.stdout, r.stderr
    return json.loads(r.stdout)


ROWS = [["page", "p. 28", "I. Names", "/a", "28\n1-048"],
        ["page", "p. 128", "V. Dogs", "/b", "128\n1-169"],
        ["leaf", "blank after p. 28", "", "/l", "1-050"], ["plate", "Plate I", "facing p. 29", "/m", "i\n1-049"],
        ["figure", "Fig. 28", "p. 110 · Groin-Protector", "/c", "28"],
        ["figure", "Fig. 280", "p. 610", "/d", "280"],
        ["chapter", "XII. Religious Ideas", "", "/e", "xii\n12\nreligious ideas"],
        ["chapter", "XIII. Charms", "", "/f", "xiii\n13\ncharms"],
        ["plate", "Plate XII", "facing p. 169", "/g", "xii"],
        ["people", "Koryak", "", "/h", "tannin\ntannitan"],
        ["ambiguous term", "Taˊn˙ñɪn", "Koryak, Chuvans", "/i", "tannin"],
        ["people", "Reindeer Chukchi", "", "/j", ""],
        ["taxon", "Lichenes", "", "/k", "reindeer moss"]]


@pytest.mark.parametrize("typed,found", [
    ("28", ["p. 28", "Fig. 28"]), ("p 28", ["p. 28"]), ("p.128", ["p. 128"]),
    ("fig 28", ["Fig. 28"]), ("ch 12", ["XII. Religious Ideas"]), ("plate xii", ["Plate XII"]),
    ("xii", ["Plate XII", "XII. Religious Ideas", "XIII. Charms"]),
    ("tannin", ["Taˊn˙ñɪn", "Koryak"]), ("Taˊn", ["Taˊn˙ñɪn", "Koryak"]),
    ("reindeer", ["Reindeer Chukchi", "Lichenes"]), ("ideas rel", ["XII. Religious Ideas"]),
    ("1-04", ["p. 28", "Plate I"]), ("1-050", ["blank after p. 28"]), ("scan 1-169", ["p. 128"]),
    ("2-", []), ("blank", ["blank after p. 28"]), ("nothing here", [])])
def test_what_is_typed_finds(tmp_path: Path, typed: str, found: list[str]):
    assert _js(tmp_path, "search(ROWS, typed).map(r => r[1])", ROWS=ROWS, typed=typed) == found


BOOK = {"pages": [["p. 1", "/page/1"], ["p. 2", "/chapter/i#folio-2"]],
        "text": [["The herd’s two white foxes, seen on the ice, ran.", [0, 0, 33, 1]]]}


def test_words_in_quotation_marks_are_looked_for_in_the_text(tmp_path: Path):
    said = _js(tmp_path, "['“white fox', '\"a b\"', ' “x” ', 'white'].map(quoted)")
    assert said == ["white fox", "a b", "x", None]


def test_the_words_are_found_where_they_stand(tmp_path: Path):
    def on(words: str) -> list[str]:
        return _js(tmp_path, "find(BOOK, words).map(h => h.page[0])", BOOK=BOOK, words=words)
    assert on("WHITE  fox") == ["p. 1"] and on("herd's") == ["p. 1"]       # any apostrophe
    assert on("the ice") == ["p. 2"] and on("the") == ["p. 1", "p. 2"]
    assert on("black fox") == on("x") == []


def test_a_result_leads_to_the_whole_word_among_its_neighbours(tmp_path: Path):
    def to(words: str) -> str:
        return _js(tmp_path, "pointed(find(BOOK, words)[0])", BOOK=BOOK, words=words)
    assert to("the ice") == "/chapter/i#folio-2:~:text=on-,the%20ice,-%2C%20ran."
    assert to("white fo") == "/page/1#:~:text=herd%E2%80%99s%20two-,white%20foxes,-%2C%20seen"
    assert to("seen on") == "/page/1"           # the turn falls inside it


def test_a_translated_books_english_is_searched_without_its_marks(book: Path):
    _write(book, "edition/translations/chukchi-1-020.json", json.dumps({
        "ref": "1-020", "resp": "#llm", "units": [
            {"src": "a", "kind": "p", "en": "At the {{Анюйская|Anyui}} fair.⟦Tr. a note⟧\n\nThen."}]}))
    got = omnibar.words(book)
    (text, at), = [t for t in got["text"] if "Anyui" in t[0]]
    assert text == "At the Anyui fair. Then." and got["pages"][at[1]][1] == "/page/1-020"


def test_a_page_says_how_it_begins(tmp_path: Path, monkeypatch):
    """The text before a caption, and `…` where it goes on from the page before."""
    monkeypatch.setattr(omnibar, "_passages", lambda root: [
        {"words": "The herd ran on over the ice".split(),
         "at": [["1-001", 9, "gt", 4], ["1-002", 3, "gt", 3]]},
        {"words": "A new paragraph.".split(), "at": [["1-002", 7, "gt", 3]]},
        {"words": "Fig. 1. Sledge.".split(), "at": [["1-002", "fig:002", "gt", 3]]},
        {"words": "Fig. 2. Dog.".split(), "at": [["1-003", "fig:002", "gt", 3]]}])
    assert omnibar.opens(tmp_path) == {
        "1-001": "The herd ran on", "1-002": "…over the ice", "1-003": "Fig. 2. Dog."}


def test_a_translated_page_begins_in_english(book: Path):
    _write(book, "edition/translations/chukchi-1-020.json", json.dumps({
        "ref": "1-020", "resp": "#llm", "units": [
            {"src": "n", "kind": "footnote", "en": "A note."},
            {"src": "a", "kind": "p", "en": "At the {{Анюйская|Anyui}} fair."}]}))
    assert omnibar.opens(book)["1-020"] == "At the Anyui fair."


def test_every_card_the_bar_opens_is_on_a_published_site(book: Path, tmp_path_factory):
    """It fetches a card's fragment, which a host has only where the build wrote it."""
    from harness.tests.test_entities import entry
    from harness.web.build import build
    entry(book, "place:anadyr", canonical="Anadyr", aliases=[("Anadyr", True)])
    out = tmp_path_factory.mktemp("site") / "site"
    build(book, out)
    cards = [r[3] for r in json.loads((out / "places.json").read_text())
             if r[3].startswith(("/entity/", "/lexicon/"))]
    assert "/entity/place/anadyr" in cards
    assert [u for u in cards if not (out / "partial" / u[1:] / "index.html").is_file()] == []


# --- the trees, and the filter over them (`edition.js`) ------------------------------------

def test_the_encyclopedia_is_names_and_the_two_trees_have_the_filter(book: Path):
    from harness.tests.test_entities import entry
    entry(book, "person:boas", canonical="Franz Boas", aliases=[("Boas", True)])
    entry(book, "person:adler", canonical="Bruno Adler", review="mz")
    c = _app(book)
    page = c.get("/edition/entities").text
    assert "alias(es)" not in page and page.count("id='tree-filter'") == 1
    assert "id='tree-filter'" in c.get("/edition/atlas").text
    # By address, an entry nobody has approved in its place and saying so.
    assert page.index("Bruno Adler") < page.index("Franz Boas")
    assert "Bruno Adler</a> <span class='pill'>proposed</span>" in page


def test_the_bar_and_the_server_read_plain_letters_alike(tmp_path: Path):
    """A spelling the bar shows as another is one it could not see was the same."""
    from harness.addresses import ascii_letters
    words = ["Taˊn˙ñɪn", "keˊlᴇ", "ᴇʟuˊê", "Ñaw-yêᵋˊlhɪ", "tɵˊmg̣ɪn", "Iñupiat", "Nordenskiöld"]
    said = _js(tmp_path, "words.map(plain)", words=words)
    assert said == [ascii_letters(w).lower() for w in words]
