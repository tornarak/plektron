"""The rulings screen (`harness.cards`, `ruling edit`): each question comes with the places that
decide it, and an answer is the editor's row and no question's but its own."""
from __future__ import annotations

import html
import json
import shutil

import pytest
from starlette.testclient import TestClient

from harness import cards as C
from harness import entities as E
from harness import rulings_db as db
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_ruling_rounds import DOUBT
from harness.tests.test_rulings_db import UWELEN, A, batch, made, rows, run
from harness.web import Sessions, create_app, load_editors

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
ASKED = {"table": "language", "row": "Uwe'len"}
AT = f"http://127.0.0.1:{load_editors()['ruling'].port}"


@pytest.fixture
def book(tmp_path):
    return made(tmp_path)


def sitting(root, *kinds: str) -> C.Sitting:
    s = C.Sitting(root, ["1-021"], kinds or tuple(C.LISTS))
    known = ""
    while not (got := s.counts(known))["done"]:
        known = got["mark"]
    assert got["failed"] == ""
    return s


def client(root) -> TestClient:
    return TestClient(create_app(root, Sessions(root=root, by_editor={"ruling": {
        "refs": ["1-021"]}}), editor="ruling"), base_url=AT,
        headers={"X-Requested-With": "fetch"})


def screen(root):
    c, known = client(root), ""
    while not (got := c.get("/ruling/counts", params={"known": known}).json())["done"]:
        known = got["mark"]
    return c, got["counts"]


def test_each_question_shows_the_places_that_decide_it(book):
    got = sitting(book).cards("word", 0, 20)
    q, = [c for c in got if c["form"] == nfd("Uweˊlen")]
    assert (q["ref"], q["row"]) == ("1-021", "Uwe'len")
    assert any(nfd("Uweˊlen") in p["parts"] for p in q["places"])
    assert [b["col"] for b in q["boxes"]] == ["lang", "word", "tags", "gloss", "description",
                                             "remark"]


def test_a_languages_buttons_are_boxes_to_tick(book):
    """A word may be of several languages; "none" and "undetermined" stand alone."""
    here = {"table": "language_here", "row": "", "said": [], "stands": {
        "line": "mz_1-021_l1", "form": nfd("Uweˊlen"), "lang": "ckt", "by": A, "review": "mz"}}
    for q in (sitting(book, "word").cards("word", 0, 1)[0],
              C.card(C.Book(book), "word", here)):
        fills = {f["value"]: f["alone"] for f in q["fills"]["lang"]}
        assert not fills["ckt"] and not fills["ypk"] and fills["none"] and fills["und"]
    c, _ = screen(book)
    drawn = c.get("/ruling/cards/word").text
    assert 'role=checkbox aria-checked=false data-col="lang" data-fill="ckt"' in drawn
    assert 'data-col="tags" data-fill="plural">#plural' in drawn
    assert 'data-fill="none" data-alone' in drawn


def test_every_meaning_the_book_prints_beside_a_word_is_found():
    from harness.evidence import called
    def of(text: str) -> dict:
        ws = text.split()
        got = called([{"words": ws, "at": [["1-001", 1, "gt", len(ws)]], "sic": {}}],
                     frozenset({"keˊlet", "yaˊnřa", "kuˊrg̣u", "lɪˊn˙yo", "Kele"}))
        return {f: [x["text"] for x in xs] for f, xs in got.items()}
    assert of("spirits called keˊlet (“spirits,” “masters”) or not") == {
        "keˊlet": ["spirits,", "masters"]}
    assert of("called “separate spirits” (yaˊnřa) or “separate voices” (keˊlet), so") == {
        "yaˊnřa": ["separate spirits"], "keˊlet": ["separate voices"]}
    assert of("is kuˊrg̣u lɪˊn˙yo (“subject to shunning”).") == {
        "kuˊrg̣u lɪˊn˙yo": ["subject to shunning"]}        # the phrase's, and neither word's
    for speech in ("said to Kele: “Go away!” and left", "says Kele, “go away! I am",
                   "came to Kele. “Go away” and left", "says Kele, — “go away!” and left"):
        assert of(speech) == {}, speech
    assert of("“Kele keˊlet?” (“You came?”) he") == {"Kele keˊlet": ["You came?"]}


def test_a_plural_is_saved_as_its_words(book):
    from harness.tests.test_rulings_db import SPIRITS, add
    assert add(book, SPIRITS, "| form | word | gloss | description | note |\n"
                              "| Ke'let | | a spirit | | |") == 0
    c = client(book)
    got = c.post("/ruling/save", json={"kind": "word", "table": "language", "row": "ke'let",
                                       "answers": [{"table": "dictionary", "row": "ke'let", "set": {
                                           "word": nfd("Keˊlet"), "tags": "#plural"}}]},
                 headers={"X-Requested-With": "fetch"}).json()
    assert got["refused"] == []
    assert rows(book, "dictionary")[nfd("keˊlet")]["tags"] == "plural"


def test_a_words_longer_note_is_shown_and_written_on_its_card(book):
    from harness.tests.test_rulings_db import SPIRITS, add
    assert add(book, SPIRITS, "| form | gloss | remark | note |\n"
                              "| Ke'let | a spirit | Said of a dog. | |") == 0
    box = lambda: next(b["value"] for b in C.card(C.Book(book), "word", {
        "table": "dictionary", "row": "Ke'let", "said": [],
        "stands": next(iter(rows(book, "dictionary").values()))})["boxes"] if b["col"] == "remark")
    assert box() == "Said of a dog."
    got = client(book).post("/ruling/save", json={
        "kind": "word", "table": "dictionary", "row": "Ke'let",
        "answers": [{"table": "dictionary", "row": "Ke'let", "set": {"remark": "Of two dogs."}}]},
        headers={"X-Requested-With": "fetch"}).json()
    assert got["refused"] == [] and box() == "Of two dogs."


def test_a_word_a_line_end_broke_is_given_as_the_text_joins_it(tmp_path):
    """What is taken off an excerpt is the book's words, not the line's: `ruling.js`."""
    from harness.evidence import Book
    from harness.tests.test_generate import lines_at, stores
    (tmp_path / "project.json").write_text('{"stem": "chukchi", "native_langs": ["ckt"]}')
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(
        ["both hind-legs in white stock-", "ings”). The other stockings are"]))])
    assert Book(tmp_path).broken("1-021") == {"stock- / ings": "stockings"}


def test_what_is_doubted_comes_first_and_is_asked_once(book):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    assert run(book, "add", batch(book, DOUBT), "--by", "model:b", "--commit") == 0
    s = sitting(book)
    q, = s.cards("doubt", 0, 20)
    assert [c["set"] for c in q["choices"][:2]] == [{}, {"lang": "ypk"}]
    assert "Uwe'len" not in [c["row"] for c in s.cards("word", 0, 20)]


def test_a_doubt_about_what_the_text_has_lost_says_so(book):
    q = C.card(C.Book(book), "doubt", {"table": "language", "row": "gone'", "stands": None,
                                       "said": []})
    assert "nothing to rule on" in q["asks"] and q["choices"] == []


def test_an_answer_is_the_editors_row_and_leaves_the_list(book):
    c, had = screen(book)
    got = c.post("/ruling/save", content=json.dumps({"kind": "word", **ASKED, "answers": [
        {"table": "language", "row": "Uwe'len", "set": {"lang": "ckt"}},
        {"table": "dictionary", "row": "Uwe'len", "set": {"description": "a village"}}]}),
        headers={"Content-Type": "application/json"}).json()
    assert got == {"took": [0, 1], "refused": [], "open": had["word"] - 1}
    r = rows(book, "language")[nfd("Uweˊlen")]
    assert (r["lang"], r["by"], r["review"]) == ("ckt", "ed", "ed")
    assert "Uwe'len" not in html.unescape(c.get("/ruling/cards/word").text)


def test_a_page_left_open_saves_into_a_server_that_has_not_asked_yet(book, monkeypatch):
    monkeypatch.setattr(C.Q, "arriving", lambda *a: iter(()))
    got = client(book).post("/ruling/save", json={"kind": "word", **ASKED, "answers": [
        {**ASKED, "set": {"lang": "ckt"}}]}).json()
    assert got == {"took": [0], "refused": [], "open": 0}


def test_a_refused_meaning_keeps_its_question_and_the_language_given_with_it(book):
    c, had = screen(book)
    got = c.post("/ruling/save", json={"kind": "word", **ASKED, "answers": [
        {"table": "language", "row": "Uwe'len", "set": {"lang": "ckt"}},
        {"table": "dictionary", "row": "Uwe'len", "set": {"gloss": "not in the book"}}]}).json()
    assert got["took"] == [0] and got["open"] == had["word"]
    assert "not the book's words" in got["refused"][0]
    assert [r["by"] for r in db.read(book, "language")] == ["ed"]


def test_a_dismissed_doubt_leaves_the_row_and_whose_it_is(book):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    assert run(book, "add", batch(book, DOUBT), "--by", "model:b", "--commit") == 0
    c, _ = screen(book)
    got = c.post("/ruling/save", json={"kind": "doubt", **ASKED, "dismiss": [
        {"table": "language", "row": "Uwe'len"}]}).json()
    assert (got["refused"], got["open"]) == ([], 0)
    assert db.read(book, "doubt") == []
    r, = db.read(book, "language")
    assert (r["lang"], r["by"], r["review"]) == ("ckt", A, "mz")


# --- names and their entries

@pytest.fixture
def named(tmp_path):
    """A book with a name its entry does not always own, and a village nobody has entered."""
    root = made(tmp_path)
    stores(root, "1-021", [("MainZone-P", lines_at([
        "In spring he met Stadukhin at the fair of Pantelikha.",
        "They say Pantelikha is a poor village."]))])
    entry(tmp_path, "place:markova")
    entry(tmp_path, "person:basil", canonical="Basil", aliases=[("Stadukhin", False)],
          gloss="**The** Cossack of [[place:markova]].")
    return root


def answered(root, kind: str, q: dict, table: str, **said) -> dict:
    c, _ = screen(root)
    return c.post("/ruling/save", json={
        "kind": kind, "table": q["table"], "row": q["row"],
        "answers": [{"table": table, "set": said, "row": q["boxes"][0]["row"]
                     if table == "entry" else q["row"]}]}).json()


def test_which_entry_a_line_means_is_answered_by_a_press(named):
    q, = sitting(named, "which_entry").cards("which_entry", 0, 9)
    assert q["form"] == "Stadukhin" and q["ref"] == "1-021"
    assert [(e["name"], e["is"]) for e in q["entries"]] == [
        ("Basil (person)", "The Cossack of markova.")]
    assert [c["set"]["entity"] for c in q["choices"]] == ["person:basil", "none"]
    assert answered(named, "which_entry", q, "entity_link",
                    entity="person:basil") == {"took": [0], "refused": [], "open": 0}
    r, = db.read(named, "entity_link")
    assert (r["form"], r["entity"], r["by"], r["review"]) == (
        "Stadukhin", "person:basil", "ed", "ed")


def test_a_name_without_an_entry_shows_every_line_and_is_given_a_new_one(named):
    q, = sitting(named, "no_entry").cards("no_entry", 0, 9)
    assert q["form"] == "Pantelikha" and len(q["places"]) == 2
    assert answered(named, "no_entry", q, "entry", entry="place:pantelikha",
                    description="A village.")["refused"] == []
    rec = E.load(named)["place:pantelikha"]
    assert (rec["canonical"], rec["gloss"], rec["by"], rec["review"]) == (
        "Pantelikha", "A village.", "ed", "ed")
    t, = rec["aliases"]
    assert (t["form"], t["auto"], t["by"]) == ("Pantelikha", True, "ed")
    assert sitting(named, "no_entry").counts("")["counts"].get("no_entry", 0) == 0


def test_a_name_joins_an_entry_that_is_there(named):
    q, = sitting(named, "no_entry").cards("no_entry", 0, 9)
    got = answered(named, "no_entry", q, "entry", entry="person:basil", name="Basil II")
    assert "there already" in got["refused"][0] and got["open"] == 1
    assert answered(named, "no_entry", q, "entry", entry="person:basil",
                    auto="no")["refused"] == []
    assert {t["form"]: t["auto"] for t in E.load(named)["person:basil"]["aliases"]} == {
        "Stadukhin": False, "Pantelikha": False}


def test_a_name_that_needs_no_entry_is_not_asked_again(named):
    q, = sitting(named, "no_entry").cards("no_entry", 0, 9)
    assert answered(named, "no_entry", q, "entity_link", entity="none")["refused"] == []
    r, = db.read(named, "entity_link")
    assert (r["line"], r["form"], r["entity"], r["by"]) == ("", "Pantelikha", "none", "ed")
    assert sitting(named, "no_entry").cards("no_entry", 0, 9) == []
    assert "place:pantelikha" not in E.load(named)


def test_the_boxes_for_an_entry_are_drawn_with_the_list_of_them(named):
    c, _ = screen(named)
    assert '<option value="person:basil">Basil' in c.get("/ruling/questions").text
    drawn = c.get("/ruling/cards/no_entry").text
    assert "<input list=entries" in drawn and 'data-col="auto" data-fill="once"' in drawn
