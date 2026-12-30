"""Every book of the workspace on one server (`harness/web/shelf.py`). **What matters most is
where a save goes**: both books here have a page 1-021 with the same words on it."""
from __future__ import annotations

import json
import re
import shutil

import pytest
from starlette.testclient import TestClient

from harness import issues as I
from harness import layout
from harness.generate import generate
from harness.layout import site_base
from harness.tests.test_issues import book  # noqa: F401
from harness.web import Sessions, book_id, serve
from harness.web.shelf import Shelf

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
FETCH = {"X-Requested-With": "fetch"}


@pytest.fixture
def two(book):  # noqa: F811
    """The book, and another that prints the same page."""
    other = book.parent / "two"
    shutil.copytree(book, other)
    said = json.loads((book / "project.json").read_text())
    (other / "project.json").write_text(json.dumps(said | {"stem": "second"}))
    for p in [*other.rglob("chukchi-1-021*")]:
        p.rename(p.with_name(p.name.replace("chukchi", "second")))
    return book, other


def at(shelf: Shelf, port: int = 8734) -> TestClient:
    return TestClient(shelf, base_url=f"http://127.0.0.1:{port}", raise_server_exceptions=False)


@pytest.fixture
def shelf(two):
    return Shelf(two[0], Sessions(root=two[0]), editor="edition")


SLIP = {"on": "words", "target": "1-021", "refs": ["1-021"], "quote": "teh", "says": "a slip",
        "reads": "the", "kind": "misprint"}


def test_a_save_goes_to_the_book_its_address_names(two, shelf):
    one, other = two
    c = at(shelf)
    r = c.post(site_base(other) + "/issue/file", json=SLIP,
               headers=FETCH | {"X-Book": book_id(other)})
    assert r.status_code == 200, r.text
    assert (len(I.listed(one)), len(I.listed(other))) == (0, 1)
    r = c.post(site_base(one) + "/issue/file", json=SLIP | {"says": "here"},
               headers=FETCH | {"X-Book": book_id(one)})
    assert r.status_code == 200, r.text
    assert [[x["says"] for x in I.listed(b)] for b in two] == [["here"], ["a slip"]]


@pytest.mark.parametrize("path", ["{one}/issue/file", "/edition/issue/file"])
def test_a_page_of_the_other_book_saves_nothing_at_this_ones_address(two, shelf, path):
    """The second address is an old tab's, which reaches the book the server started on."""
    one, other = two
    r = at(shelf).post(path.format(one=site_base(one)), json=SLIP,
                       headers=FETCH | {"X-Book": book_id(other)})
    assert r.status_code == 409 and "another book" in r.json()["error"]
    assert not I.listed(one) and not I.listed(other)


def test_an_old_tab_of_the_first_book_still_saves(two, shelf):
    one, other = two
    r = at(shelf).post("/edition/issue/file", json=SLIP, headers=FETCH | {"X-Book": book_id(one)})
    assert r.status_code == 200 and (len(I.listed(one)), len(I.listed(other))) == (1, 0)


def test_each_page_names_its_own_book_and_no_other_address(two, shelf):
    c = at(shelf)
    for b in two:
        base = site_base(b)
        for path in ("/", "/page/1-021", "/entities", "/entity/place/uwelen", "/lexicon", "/atlas",
                     "/issues", "/search?q=spirits", "/partial/issue-form",
                     "/partial/entity/place/uwelen", "/entity-form/place:uwelen"):
            r = c.get(base + path)
            assert r.status_code == 200, (path, r.text[:300])
            assert "/edition/" not in r.text.replace("/js/edition", ""), path
            assert book_id(b) in r.text or "<html" not in r.text
            theirs = {m for m in re.findall(r"""(?:href|src)=["'](/[^"'?#]*)""", r.text)
                      if m != "/" and not m.startswith((base, "/static/"))}
            assert not theirs, (path, theirs)


def test_an_old_address_leads_to_the_book_the_server_was_started_on(two, shelf):
    c, base = at(shelf), site_base(two[0])
    for old, new in (("/edition/page/1-021?x=a%20b", "/page/1-021?x=a%20b"), ("/edition", "/")):
        r = c.get(old, follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (307, base + new)


def test_an_editors_port_does_not_serve_the_edition(two, shelf):
    r = at(shelf, 8732).get(site_base(two[1]) + "/")
    assert r.status_code == 404 and "edition is served on port 8734" in r.json()["error"]


def test_a_second_invocation_joins_for_any_book_of_the_workspace(two, shelf, tmp_path):
    c = at(shelf)
    def join(root, editor="edition", open_at=""):
        return c.post(f"/session/{editor}", json={"root": str(root), "open_at": open_at})
    assert join(two[1]).json()["open"] == site_base(two[1]) + "/"
    assert join(two[1], open_at="/issues?x=1").json()["open"] == site_base(two[1]) + "/issues?x=1"
    assert join(two[0]).json()["open"] == site_base(two[0]) + "/"
    stranger = tmp_path / "elsewhere" / "book"
    stranger.mkdir(parents=True)
    assert join(stranger).status_code == 409
    # The editors have the first book alone.
    assert join(two[0], "zones").json()["open"].startswith("/zones/")
    assert join(two[1], "zones").status_code == 409


def test_a_book_the_editors_do_not_serve_links_to_no_editor(two, shelf):
    c = at(shelf)
    assert '"edits": true' in c.get(site_base(two[0]) + "/page/1-021").text
    assert '"edits": false' in c.get(site_base(two[1]) + "/page/1-021").text
    assert c.get(site_base(two[1]) + "/edit-english/1-021/x", follow_redirects=False
                 ).status_code == 404


def test_a_book_added_while_the_server_runs_is_served(two, shelf):
    c = at(shelf)
    late = two[0].parent / "three"
    assert c.get(site_base(late) + "/").status_code == 404
    shutil.copytree(two[1], late)
    (late / "project.json").write_text((late / "project.json").read_text().replace("second", "third"))
    for p in [*late.rglob("second-1-021*")]:
        p.rename(p.with_name(p.name.replace("second", "third")))
    assert c.get(site_base(late) + "/page/1-021").status_code == 200


def test_the_address_printed_is_the_books(two):
    assert serve.url_for("edition", root=two[1]) == (
        f"http://127.0.0.1:8734{site_base(two[1])}/")
    assert serve.url_for("zones", "/page/1-021", root=two[0]) == (
        "http://127.0.0.1:8732/zones/page/1-021")


def test_every_link_from_one_book_to_the_other_leads_somewhere(two, shelf):
    """The public build asks for none of them: it crawls one book at a time."""
    from harness.tests.test_rulings_db import THERE, add
    one, other = two
    ckt = "| form | lang | note |\n| Uwe'len | ckt | \"They came to {Uwe'len} in the spring\" |"
    assert add(one, ckt, THERE + "| Uwe'len | | | | | a village | |") == 0
    assert add(other, ckt, THERE + "| Uwe'len | | | chukchi:Uwe'len | | | |") == 0
    for b in two:
        generate("1-021", b)
    c, asked = at(shelf), 0
    for here, there in (two, two[::-1]):
        base, theirs = site_base(here), site_base(there)
        for path in ("/lexicon", "/entity/place/uwelen", "/page/1-021"):
            text = c.get(base + path).text
            for to in {base + path, *re.findall(rf"""href=["']({base}/lexicon/[^"'#]+)""", text)}:
                for link in re.findall(rf"""(?:href|src)=["']({theirs}[^"']*)""", c.get(to).text):
                    asked += 1
                    assert c.get(link).status_code == 200, (to, link)
    assert asked, "the two books here link to nothing in each other"


def test_the_front_page_has_every_book_and_says_which_is_not_public(two, shelf):
    one, other = two
    said = json.loads((one / "project.json").read_text())
    (one / "project.json").write_text(json.dumps(said | {"publish": "edition"}))
    layout._project.cache_clear()
    c = at(shelf)
    text = c.get("/").text
    shown = {b: text[text.index(f'href="{site_base(b)}/"'):][:900].partition("</li>")[0] for b in two}
    assert "not on the public site" in shown[other] and "not on the public" not in shown[one]
    assert "<h1>" in text
    for to in re.findall(r"""(?:href|src)=["'](/[^"']+)""", text):
        assert c.get(to).status_code == 200, to


def test_a_page_leads_to_the_front_page_and_the_bar_to_the_other_books(two, shelf):
    c = at(shelf)
    for b in two:
        text = c.get(site_base(b) + "/").text
        assert "<a href='/'>all editions</a>" in text and "data-books='/books.json'" in text
    rows = c.get("/books.json").json()
    assert [r[3] for r in rows] == [site_base(b) + "/" for b in two]
    assert all(r[0] == "book" for r in rows)


def test_a_books_own_list_does_not_name_the_others(two, shelf):
    """The public site's list is that file, and must not change with a sibling."""
    rows = at(shelf).get(site_base(two[0]) + "/places.json").json()
    assert not [r for r in rows if r[0] == "book"]
