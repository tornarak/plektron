"""The rulings screen (`harness.cards`, `ruling edit`): each question comes with the places that
decide it, and an answer is the editor's row and no question's but its own."""
from __future__ import annotations

import html
import json
import shutil

import pytest
from starlette.testclient import TestClient

from harness import cards as C
from harness import rulings_db as db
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
    assert [b["col"] for b in q["boxes"]] == ["lang", "word", "gloss", "description"]


def test_a_languages_buttons_are_boxes_to_tick(book):
    """A word may be of several languages; "none" and "undetermined" stand alone."""
    here = {"table": "language_here", "row": "", "said": [], "stands": {
        "line": "mz_1-021_l1", "form": nfd("Uweˊlen"), "lang": "ckt", "by": A, "review": "mz"}}
    for q in (sitting(book, "word").cards("word", 0, 1)[0],
              C.card(C.Book(book), "word", here)):
        fills = {f["value"]: f["alone"] for f in q["fills"]}
        assert not fills["ckt"] and not fills["ypk"] and fills["none"] and fills["und"]
    c, _ = screen(book)
    drawn = c.get("/ruling/cards/word").text
    assert 'role=checkbox aria-checked=false data-fill="ckt"' in drawn
    assert 'data-fill="none" data-alone' in drawn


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
