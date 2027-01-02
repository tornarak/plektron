"""The issues on the reading view (`harness/web/issues.py`), and that a public build knows
nothing of them."""
from __future__ import annotations

import filecmp
import json
import shutil

import pytest

from harness import issues as I
from harness import undo
from harness.tests.test_edition_exempt import _app
from harness.tests.test_entities import entry
from harness.tests.test_issues import book, filed  # noqa: F401
from harness.web.build import build

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")


def post(root, path, **body):
    return _app(root).post("/edition" + path, json=body, headers={"X-Requested-With": "fetch"})


def test_what_the_form_files_is_in_the_panel_and_the_books_list(book):  # noqa: F811
    # The words of a foot note say only which pages are in view: the page they are on is found.
    r = post(book, "/issue/file", on="words", target="1-020", refs=["1-020", "1-021"],
             quote="teh", says="a <slip>", reads="the", kind="misprint")
    assert r.status_code == 200 and I.get(book, r.json()["id"])["ref"] == "1-021"
    c = _app(book)
    here = c.get("/edition/partial/issues", params={"refs": "1-021"}).text
    assert "a &lt;slip&gt;" in here and "data-issue='accept'" in here
    assert "class='issue " not in c.get("/edition/partial/issues", params={"refs": "1-022"}).text
    assert "a &lt;slip&gt;" in c.get("/edition/issues").text
    assert "a &lt;slip&gt;" not in c.get("/edition/issues", params={"by": "agents"}).text
    assert c.get("/edition/issues", params={"state": "odd"}).status_code == 404


def test_an_issue_shows_its_line_of_the_scan(book):  # noqa: F811
    filed(book, "teh", "a slip")
    I.file(book, "entry", "place:uwelen", "no picture", "ed")
    c = _app(book)
    assert "src='/edition/issue/scan/1.png?kind=unsure" in c.get(
        "/edition/partial/issues", params={"refs": "1-021"}).text
    assert "scan/2.png" not in c.get("/edition/issues").text
    listed = c.get("/edition/issues").text
    assert "data-lightbox='/edition/page/1-021.png'" in listed
    assert "<a href='/edition/page/1-021' target='_blank'" in listed
    # Nothing on the list may leave it: it is slow to load and holds unsent answers.
    assert "<base target='_blank'>" in listed.split("</head>")[0]
    text = c.get("/edition/partial/around/1-021")
    assert text.status_code == 200 and "went there with them" in text.text
    assert c.get("/edition/partial/around/1-022").status_code == 404
    got = c.get("/edition/issue/scan/1.png")
    assert got.status_code == 200 and got.content[:4] == b"\x89PNG"
    assert [c.get(f"/edition/issue/scan/{n}.png").status_code for n in (2, 9)] == [404, 404]


def test_issues_put_before_the_editor_are_accepted_together_as_they_stood(book):  # noqa: F811
    filed(book, "teh", "a slip")
    filed(book, "man heard", reads="none", kind="link")
    filed(book, "Uweˊlen", "not asked", kind="card")
    c = _app(book)
    page = c.get("/edition/issues", params={"ask": ["2", "1:misprint=the"]}).text
    assert page.index("id='issue-2'") < page.index("id='issue-1'") and "issue-3" not in page
    assert page.count(" checked>") == 2 and "data-reads='the'" in page
    assert c.get("/edition/issues").text.count(" checked>") == 0
    assert c.get("/edition/issues", params={"ask": "9"}).status_code == 404
    done = post(book, "/issue/accept-each", asked=[
        {"id": 2, "kind": "link", "reads": "none"},
        {"id": 1, "kind": "misprint", "reads": "the"}]).json()["done"]
    assert [x["state"] for x in done] == ["open", "fixed"] and "links nothing" in done[0]["said"]
    assert I.get(book, 1)["closed_by"] == "ed" and I.get(book, 1)["reads"] == "the"


def test_a_refusal_says_why_and_a_fix_says_which_pages(book):  # noqa: F811
    r = post(book, "/issue/file", on="words", target="1-021", quote="not there", says="x")
    assert r.status_code == 409 and "does not say" in r.text
    filed(book, "teh", reads="the", kind="misprint")
    assert post(book, "/issue/reply", id=1, text="yes").status_code == 200
    assert post(book, "/issue/settle", id=1, state="dismissed").status_code == 409
    assert post(book, "/issue/accept", id=1).json()["pages"] == ["1-021"]
    assert I.get(book, 1)["state"] == "fixed"


def test_a_link_without_its_spelling_asks_before_it_writes(book):  # noqa: F811
    filed(book, "man heard", reads="event:thaw", kind="link")
    asked = post(book, "/issue/accept", id=1).json()
    assert "changes 1 page(s): 1-021" in asked["asks"] and I.get(book, 1)["state"] == "open"
    assert post(book, "/issue/accept", id=1, spelling=True).json()["state"] == "fixed"


def test_a_build_with_issues_open_is_the_same_bytes_as_one_with_none(book, tmp_path):  # noqa: F811
    build(book, tmp_path / "none", base="/x")
    filed(book, "teh", "a slip")
    I.file(book, "entry", "place:uwelen", "no picture", "ed")
    build(book, tmp_path / "two", base="/x")
    files = [sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())
             for d in (tmp_path / "none", tmp_path / "two")]
    assert files[0] == files[1] and not [f for f in files[0] if "issue" in f]
    _, mismatch, errors = filecmp.cmpfiles(tmp_path / "none", tmp_path / "two", files[0],
                                           shallow=False)
    assert mismatch == [] and errors == []
    for f in (tmp_path / "two").rglob("*"):
        if f.is_file():
            said = f.read_bytes()
            assert b"partial/undo" not in said and b"issue/delete" not in said, f
    page = (tmp_path / "two" / "page" / "1-021" / "index.html").read_text(encoding="utf-8")
    assert "issue" not in page


# --- taken back, and taken out --------------------------------------------------------------

def shown(root, path="/partial/undo") -> str:
    r = _app(root).get("/edition" + path)
    assert r.status_code == 200
    return r.text


def test_the_last_save_is_shown_and_taken_back(book):  # noqa: F811
    filed(book, "teh", "a <slip>")
    last = undo.last(book)
    html = shown(book)
    assert f"data-commit='{last.commit}'" in html and "a &lt;slip&gt;" in html
    assert "<b>one</b>" in html and "public" not in html
    got = post(book, "/undo", commit=last.commit)
    assert got.status_code == 200 and got.json()["undone"] == last.commit
    assert I.load(book) == []


def test_what_is_not_the_last_save_any_more_is_not_taken_back(book):  # noqa: F811
    filed(book, "teh", "a slip")
    seen = undo.last(book).commit
    filed(book, "dog", "another")
    r = post(book, "/undo", commit=seen)
    assert r.status_code == 409 and "saved since" in r.text
    assert len(I.load(book)) == 2


def test_what_may_not_be_taken_back_says_why_and_offers_nothing(book):  # noqa: F811
    filed(book, "teh", "theirs", by="model:a")
    html = shown(book)
    assert "model:a" in html and "data-commit" not in html


def test_undo_is_offered_where_no_issue_is_open(book):  # noqa: F811
    assert "data-issue='undo'" in shown(book, "/issues")
    assert shown(book, "/partial/issues?refs=1-021").strip() == ""
    filed(book, "teh", "a slip")
    assert "data-issue='undo'" in shown(book, "/partial/issues?refs=1-021")


def test_the_preview_names_the_other_book_the_last_save_was_in(book):  # noqa: F811
    two = book.parent / "two"
    two.mkdir()
    (two / "project.json").write_text(json.dumps(
        {"stem": "koryak", "prose_langs": ["en"], "native_langs": ["ckt"]}))
    entry(two, "place:palana", review="ed", aliases=[("Palana", True)])
    I.file(two, "entry", "place:palana", "odd", "ed")
    assert "<b>two</b>" in shown(book)


def test_an_issue_and_a_reply_are_deleted(book):  # noqa: F811
    filed(book, "teh", "a slip")
    I.reply(book, 1, "first", "ed")
    I.reply(book, 1, "second", "ed")
    html = shown(book, "/issues")
    assert "data-issue='delete'" in html and "data-note='2'" in html
    said = _app(book).get("/edition/issue/leaves", params={"id": 1, "note": 2}).json()["said"]
    assert any("no trace" in x for x in said)
    assert post(book, "/issue/delete", id=1, note=1).status_code == 200
    assert [n["text"] for n in I.get(book, 1)["notes"]] == ["second"]
    assert post(book, "/issue/delete", id=1, note=1).status_code == 409
    assert post(book, "/issue/delete", id=1).status_code == 200 and I.load(book) == []
    assert post(book, "/issue/delete", id=1).status_code == 409
