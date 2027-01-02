"""Every book of the workspace on one server (`harness/web/shelf.py`). **What matters most is
where a save goes**: both books here have a page 1-021 with the same words on it."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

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


def _called(root: Path, was: str, now: str) -> None:
    """A copied book under a name of its own: its files, and what they say of each other."""
    for p in [p for p in root.rglob("*") if p.is_file() and p.suffix in (".xml", ".txt", ".lst")]:
        p.write_text(p.read_text(encoding="utf-8").replace(f"{was}-1-021", f"{now}-1-021"),
                     encoding="utf-8")
    for p in [*root.rglob(f"{was}-1-021*")]:
        p.rename(p.with_name(p.name.replace(was, now)))


@pytest.fixture
def two(book):  # noqa: F811
    """The book, and another that prints the same page."""
    other = book.parent / "two"
    shutil.copytree(book, other)
    said = json.loads((book / "project.json").read_text())
    (other / "project.json").write_text(json.dumps(said | {"stem": "second"}))
    _called(other, "chukchi", "second")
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
    r = at(shelf, 8732).get(site_base(two[1]) + "/ruling/questions")
    assert r.status_code == 404 and "ruling is served on port 8735" in r.json()["error"]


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
    assert join(two[1], "zones", "/?ref=1-021").json()["open"] == (
        site_base(two[1]) + "/zones/?ref=1-021")


def test_a_book_added_while_the_server_runs_is_served(two, shelf):
    c = at(shelf)
    late = two[0].parent / "three"
    assert c.get(site_base(late) + "/").status_code == 404
    shutil.copytree(two[1], late)
    (late / "project.json").write_text((late / "project.json").read_text().replace("second", "third"))
    _called(late, "second", "third")
    assert c.get(site_base(late) + "/page/1-021").status_code == 200


def test_the_address_printed_is_the_books(two):
    assert serve.url_for("edition", root=two[1]) == (
        f"http://127.0.0.1:8734{site_base(two[1])}/")
    assert serve.url_for("zones", "/page/1-021", root=two[0]) == (
        f"http://127.0.0.1:8732{site_base(two[0])}/zones/page/1-021")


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
    shown = {b: text[text.index(f'href="{site_base(b)}/"'):][:2500].partition("</li>")[0] for b in two}
    assert "not on the public site" in shown[other] and "not on the public" not in shown[one]
    assert "<h1>" in text
    ws = site_base(one).split("/")[1]
    for at_ws in (f"/{ws}", f"/{ws}/"):
        assert c.get(at_ws, follow_redirects=False).headers["location"] == f"/#{ws}"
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


# --- the editors ----------------------------------------------------------------------------

#: An editor's port, its front page, a save of the page both books have, and what that calls.
EDITS = {
    "zones": (8732, "/?ref=1-021", "/save", {
        "ref": "1-021", "split": "train", "exempt": [], "nudge": 0, "ink_exempt": [],
        "zones": [{"label": "MainZone-P", "y0": 600, "y1": 900, "column": 0, "x0": 307,
                   "x1": 2085}]}, "harness.zones_ui.save_payload"),
    "leaf": (8733, "/", "/kind", {"refs": ["1-021"], "kind": "text"},
             "harness.leaves.answer_kind"),
    "review": (8731, "/page/1-021", "/save", {"ref": "1-021", "edits": []}, "harness.hand.save"),
    "ruling": (8735, "/questions", "/save", {
        "kind": "word", "table": "language", "row": "ke'let",
        "answers": [{"table": "language", "row": "ke'let"}]}, "harness.answers.answer"),
    "english": (8736, "/blocks", "/save", {"ref": "1-021", "src": "x", "en": "y"},
                "harness.english.put"),
}


@pytest.fixture
def scanned(two):
    from harness.tests.test_issue_page import _page
    for b in two:
        _page(b, "1-021")
    _called(two[1], "chukchi", "second")
    return two


@pytest.mark.parametrize("name", EDITS)
def test_an_editor_has_both_books_and_saves_into_the_one_addressed(scanned, monkeypatch, name):
    port, page, save, body, calls = EDITS[name]
    shelf = Shelf(scanned[0], Sessions(root=scanned[0]), editor="edition")
    c, wrote = at(shelf, port), []

    def spy(*a, **k):
        wrote.extend(x.resolve() for x in (*a, *k.values()) if isinstance(x, Path))
        raise ValueError("far enough")
    monkeypatch.setattr(calls, spy)
    for b in scanned:
        base = f"{site_base(b)}/{name}"
        got = c.get(base + page)
        assert got.status_code == 200, got.text[:400]
        assert book_id(b) in got.text and base in got.text
        # Nothing on it leads to the same page of the other book.
        assert not re.search(rf"""["'(](?!{site_base(b)})[^"'(\s]*/{name}/""", got.text)
        c.post(base + save, json=body, headers=FETCH | {"X-Book": book_id(b)})
    assert wrote == [b.resolve() for b in scanned]
    other = c.post(f"{site_base(scanned[0])}/{name}{save}", json=body,
                   headers=FETCH | {"X-Book": book_id(scanned[1])})
    assert other.status_code == 409 and len(wrote) == 2


def test_a_zone_save_changes_the_book_addressed_and_no_other(scanned):
    one, other = scanned

    def held() -> list[dict[str, bytes]]:
        return [{str(p.relative_to(b)): p.read_bytes() for p in (b / "gt").rglob("*") if p.is_file()}
                for b in scanned]
    was = held()
    shelf = Shelf(one, Sessions(root=one), editor="zones")
    r = at(shelf, 8732).post(site_base(other) + "/zones/save", json=EDITS["zones"][3],
                             headers=FETCH | {"X-Book": book_id(other)})
    assert r.status_code == 200, r.text
    now = held()
    assert now[0] == was[0] and now[1] != was[1]


def test_an_editors_old_address_leads_to_the_first_book(two, shelf):
    r = at(shelf, 8732).get("/zones/?ref=1-021", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, site_base(two[0]) + "/zones/?ref=1-021")


def test_each_book_has_its_own_list_of_work(two, shelf):
    c = at(shelf)
    for b, ref in zip(two, ("1-021", "1-022"), strict=True):
        c.post("/session/leaf", json={"root": str(b), "session": {"queue": [ref]}})
    assert [shelf.app(b.resolve()).state.sessions.get("leaf") for b in two] == [
        {"queue": ["1-021"]}, {"queue": ["1-022"]}]


def test_a_link_into_an_editor_is_to_the_same_book(two, shelf):
    shelf.ports.update(english=9736, review=9731)
    c = at(shelf)
    for b in two:
        r = c.get(site_base(b) + "/edit-english/1-021/x", follow_redirects=False)
        assert r.headers["location"] == (
            f"http://127.0.0.1:9736{site_base(b)}/english/blocks?refs=1-021#x")
        assert f"http://127.0.0.1:9731{site_base(b)}/review" in at(shelf, 8735).get(
            site_base(b) + "/ruling/questions").text


class _Server:
    should_exit = False


def _done(shelf, editor_port: int, root) -> bool:
    r = at(shelf, editor_port).post("/stop", headers={"X-Book": book_id(root)})
    assert r.status_code == 200
    return shelf.server.should_exit


def test_done_ends_a_sitting_and_the_last_one_the_server(two):
    one, other = two
    shelf = Shelf(one, Sessions(root=one), editor="zones")
    shelf.server = _Server()
    shelf.sit("zones", one)
    at(shelf, 8732).post("/session/zones", json={"root": str(other), "session": {}})
    at(shelf, 8731).post("/session/review", json={"root": str(one), "session": {}})
    assert not _done(shelf, 8732, one)
    assert not _done(shelf, 8732, one)          # said twice, it ends nobody else's
    assert not _done(shelf, 8731, one)
    assert _done(shelf, 8732, other)


@pytest.mark.parametrize("joined", [True, False])
def test_done_leaves_a_server_the_edition_was_opened_on(two, joined):
    one, _ = two
    shelf = Shelf(one, Sessions(root=one), editor="zones")
    shelf.server = _Server()
    if joined:
        at(shelf, 8734).post("/session/edition", json={"root": str(one), "stay": True})
    else:
        shelf.stays = True
    shelf.sit("zones", one)
    assert not _done(shelf, 8732, one)


def test_done_on_the_issues_ends_that_sitting(two):
    one, _ = two
    shelf = Shelf(one, Sessions(root=one), editor="edition")
    shelf.server = _Server()
    shelf.sit("edition", one)
    assert _done(shelf, 8734, one)


@pytest.mark.parametrize("running", [False, True])
def test_the_edition_opens_with_no_book_named(two, monkeypatch, running):
    """In a book, at that book; outside one, at the page that lists them all. So too when it
    joins a server."""
    import webbrowser

    from harness.cli import main
    one, other = two
    (one.parent / "workspace.json").write_text(json.dumps({"text": "second"}))
    (one.parent / "project.json").unlink()       # the suite's own, which makes it a book
    served, opened = [], []
    monkeypatch.setattr(serve, "serve", lambda editor, root, *_, **kw: served.append(
        (root.resolve(), kw["front"], kw["banner"][0].split(": ")[1])))
    monkeypatch.setattr(serve, "handoff", lambda *_, root, port, **__: (
        f"http://127.0.0.1:{port}{site_base(root)}/" if running else None))
    monkeypatch.setattr(webbrowser, "open", opened.append)
    book_at, front = f"http://127.0.0.1:8734{site_base(one)}/", "http://127.0.0.1:8734/"
    for where, argv in ((one, []), (one.parent, []), (one.parent, ["--root", str(one)])):
        monkeypatch.chdir(where)
        assert main(["edition", "serve", *argv]) == 0
    if running:
        assert (opened, served) == ([book_at, front, book_at], [])
    else:
        assert served == [(one.resolve(), False, book_at), (other.resolve(), True, front),
                          (one.resolve(), False, book_at)]


def test_a_root_that_is_no_book_is_refused_and_not_guessed_at(two, monkeypatch, capsys):
    from harness.cli import main
    monkeypatch.chdir(two[0].parent)
    assert main(["edition", "serve", "--root", "nowhere"]) == 2
    assert "nowhere" in capsys.readouterr().err
