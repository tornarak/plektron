"""The ASGI shell: behaviours a page that renders does not show.

These run against a `TestClient`. The two invariants about a socket, the loopback bind
and refusing a held port, are tested against `bind()` directly.
"""
from __future__ import annotations

import socket

import pytest
from fastapi import APIRouter
from starlette.testclient import TestClient

# `shell` here, though nothing names it: first imported under a test's throwaway registry it
# would keep that one for good.
from harness.web import (  # noqa: F401
    Editor,
    Sessions,
    create_app,
    errors,
    load_editors,
    serve,
    shell,
)

BANG = "the specific thing that broke"


@pytest.fixture
def editor(monkeypatch):
    """A registered editor with one navigated route and one fetched route.

    `EDITORS` is module state, so a throwaway registry replaces it. The real one is
    filled first: the editor modules register on first import into whatever `EDITORS`
    names then, and under the patch that would leave the real one empty for the session.
    """
    load_editors()
    router = APIRouter()

    @router.get("/")
    def home():
        return {"home": True}

    @router.get("/boom")
    def boom():
        raise RuntimeError(BANG)

    @router.get("/row")
    @errors.fetched
    def row():
        raise RuntimeError(BANG)

    ed = Editor(name="probe", port=8799, home="/", router=router)
    monkeypatch.setattr("harness.web.EDITORS", {"probe": ed}, raising=False)
    monkeypatch.setattr("harness.web.shell.EDITORS", {"probe": ed}, raising=False)
    monkeypatch.setattr("harness.web.serve.EDITORS", {"probe": ed}, raising=False)
    return ed


@pytest.fixture
def client(editor, tmp_path):
    # Off, so the exception handler runs and we see the response a browser would get.
    return TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="probe"),
                      raise_server_exceptions=False)


def test_a_navigated_failure_renders_its_traceback(client):
    """The server runs backgrounded, so nobody sees a failure that only reaches stderr."""
    r = client.get("/probe/boom")
    assert r.status_code == 500
    assert "text/html" in r.headers["content-type"]
    assert BANG in r.text
    assert "RuntimeError" in r.text


def test_a_fetched_failure_answers_json(client):
    """On an HTML body `fetch(...).json()` raises, and the page would show the parse error
    instead of what broke."""
    r = client.get("/probe/row")
    assert r.status_code == 500
    assert r.headers["content-type"].startswith("application/json")
    assert r.json() == {"error": BANG}


def test_the_mark_travels_with_the_endpoint_not_the_path(editor, tmp_path):
    """So re-pathing a route does not change its error shape."""
    row = next(r.endpoint for r in editor.router.routes if r.path == "/row")
    editor.router.add_api_route("/moved", row)
    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="probe"),
                   raise_server_exceptions=False)
    assert c.get("/probe/moved").json() == {"error": BANG}


def test_nothing_unrouted_answers(client):
    assert client.get("/nope").status_code == 404
    assert client.get("/probe/nope").status_code == 404


def test_a_bare_port_lands_on_the_editor_that_owns_it(client, editor):
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (307, 308)
    assert r.headers["location"] == "/probe/"


def test_a_bare_root_still_lands_under_a_port_override(client, editor):
    """`serve()` records the ports it bound. The editor the process was started for is the
    fallback under a test client, which has no meaningful port."""
    client.app.state.ports = {"probe": 9999}
    assert client.get("/", follow_redirects=False).headers["location"] == "/probe/"
    client.app.state.ports = {}
    client.app.state.editor = "probe"
    assert client.get("/", follow_redirects=False).headers["location"] == "/probe/"


def test_stop_answers_before_it_stops(client):
    """`should_exit` is a flag uvicorn notices on its next pass, not a blocking
    shutdown."""

    class FakeServer:
        should_exit = False

    client.app.state.server = FakeServer()
    r = client.post("/stop")
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert client.app.state.server.should_exit is True


def test_a_session_can_be_handed_to_a_running_server(client):
    """One process owns every editor's port, so a second invocation joins it here."""
    r = client.post("/session/probe", json={"session": {"itinerary": ["1-042"]}})
    assert r.status_code == 200
    assert r.json()["open"] == "/probe/"
    assert client.app.state.sessions.get("probe") == {"itinerary": ["1-042"]}


def test_an_unknown_editor_is_named_not_guessed(client):
    r = client.post("/session/zones", json={"session": {}})
    assert r.status_code == 404
    assert "probe" in r.json()["detail"]


def test_a_malformed_session_is_rejected_at_the_boundary(client):
    r = client.post("/session/probe", json={"session": "not a mapping"})
    assert r.status_code == 422
    assert any("session" in str(d.get("loc", "")) for d in r.json()["detail"])


def test_the_registry_is_populated_before_anything_reads_it():
    """`EDITORS` is empty until the editor modules are imported, and `handoff` reads an
    empty one as "nothing is listening", so every invocation would start its own
    server."""
    from harness.web import load_editors

    assert "zones" in load_editors()
    assert serve.url_for("zones").startswith("http://127.0.0.1:")


def test_a_port_override_reaches_the_url_that_is_printed():
    assert ":8790/" in serve.url_for("zones", "/?ref=1-048", port=8790)


def test_the_socket_binds_loopback_only():
    """These serve unpublished editorial work."""
    s = serve.bind(0)
    try:
        assert s.getsockname()[0] == "127.0.0.1"
    finally:
        s.close()


def test_a_held_port_is_refused_rather_than_shared():
    """Not `SO_REUSEPORT`: two servers sharing a port would answer alternate requests from
    different stores."""
    first = serve.bind(0)
    port = first.getsockname()[1]
    try:
        with pytest.raises(OSError):
            serve.bind(port)
    finally:
        first.close()


def test_handoff_reports_nothing_listening_rather_than_raising(editor):
    """None means "start the process yourself": a closed port is the normal case for the
    first invocation."""
    free = socket.socket()
    free.bind(("127.0.0.1", 0))
    port = free.getsockname()[1]
    free.close()
    object.__setattr__(editor, "port", port)
    assert serve.handoff("probe", {"itinerary": []}) is None


def test_static_files_are_served_with_a_validator(client):
    r = client.get("/static/css/editor.css")
    assert r.status_code == 200
    assert "--bg" in r.text
    etag = r.headers.get("etag")
    assert etag, "no validator — the asset would be re-sent on every navigation"
    again = client.get("/static/css/editor.css", headers={"If-None-Match": etag})
    assert again.status_code == 304


# --- each port answers for one editor -----------------------------------------
#
# Otherwise a stale tab or a mistyped path could write through a tool nobody had opened.
# One app mounts every router, to share the Sessions, the store cache and the handoff, so
# the isolation is per request, off the socket it arrived on.


def _two_editors(monkeypatch):
    """Two registered editors; `load_editors()` first, as in the `editor` fixture."""
    load_editors()
    a = APIRouter()

    @a.get("/save")
    def a_save():
        return {"wrote": "alpha"}

    b = APIRouter()

    @b.get("/save")
    def b_save():
        return {"wrote": "beta"}

    eds = {"alpha": Editor(name="alpha", port=8801, home="/", router=a),
           "beta": Editor(name="beta", port=8802, home="/", router=b)}
    monkeypatch.setattr("harness.web.EDITORS", eds, raising=False)
    monkeypatch.setattr("harness.web.shell.EDITORS", eds, raising=False)
    return eds


def test_a_port_serves_only_its_own_editor(tmp_path, monkeypatch):
    """`base_url` puts the address in `scope["server"]`, where uvicorn puts the receiving
    socket, so this tests the port and not the `state.editor` fallback."""
    _two_editors(monkeypatch)
    app = create_app(tmp_path, Sessions(root=tmp_path), editor="alpha")
    app.state.ports = {"alpha": 8801, "beta": 8802}

    on_alpha = TestClient(app, base_url="http://127.0.0.1:8801")
    on_beta = TestClient(app, base_url="http://127.0.0.1:8802")

    assert on_alpha.get("/alpha/save").json() == {"wrote": "alpha"}
    assert on_beta.get("/beta/save").json() == {"wrote": "beta"}

    bad = on_alpha.get("/beta/save")
    assert bad.status_code == 404
    assert "beta is served on port 8802" in bad.json()["error"]
    assert on_beta.get("/alpha/save").status_code == 404


def test_the_port_wins_over_the_editor_the_process_was_started_for(tmp_path,
                                                                   monkeypatch):
    """One process serves every editor, so `state.editor` is only the fallback for a
    request with no port."""
    _two_editors(monkeypatch)
    app = create_app(tmp_path, Sessions(root=tmp_path), editor="alpha")
    app.state.ports = {"alpha": 8801, "beta": 8802}
    on_beta = TestClient(app, base_url="http://127.0.0.1:8802")
    assert on_beta.get("/beta/save").json() == {"wrote": "beta"}


def test_a_moved_port_moves_the_ownership_with_it(tmp_path, monkeypatch):
    """`state.ports` records what `--port` bound, not the registered default."""
    _two_editors(monkeypatch)
    app = create_app(tmp_path, Sessions(root=tmp_path), editor="alpha")
    app.state.ports = {"alpha": 9901, "beta": 8802}
    moved = TestClient(app, base_url="http://127.0.0.1:9901")
    assert moved.get("/alpha/save").json() == {"wrote": "alpha"}
    assert moved.get("/beta/save").status_code == 404


def test_the_shared_routes_answer_whatever_the_port(tmp_path, monkeypatch):
    """`/static` and the shell's own routes belong to the process. Refusing `/session`
    would leave a second invocation unable to join."""
    _two_editors(monkeypatch)
    app = create_app(tmp_path, Sessions(root=tmp_path), editor="alpha")
    app.state.ports = {"alpha": 8801, "beta": 8802}
    c = TestClient(app)

    r = c.post("/session/beta", json={"session": {"q": 1}, "open_at": ""})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert app.state.sessions.get("beta") == {"q": 1}
    assert c.get("/static/css/editor.css").status_code == 200
    assert c.post("/stop").status_code == 200


def test_every_response_is_revalidated(client):
    """Page URLs name a ref and never a text, so with no `Cache-Control` a browser would
    show one text's cached scans under another's refs. A 304 must say it too, or the
    copy it revalidates loses the header."""
    r = client.get("/static/css/editor.css")
    assert r.headers["cache-control"] == "no-cache"
    again = client.get("/static/css/editor.css",
                       headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
    assert again.headers["cache-control"] == "no-cache"


def test_a_session_for_another_root_is_refused(tmp_path, monkeypatch):
    """A `zones edit --root` for one text that joined a server for another would save into
    the wrong `gt/`. The refusal names the root the server does serve."""
    _two_editors(monkeypatch)
    mine, other = tmp_path / "a", tmp_path / "b"
    mine.mkdir()
    other.mkdir()
    app = create_app(mine, Sessions(root=mine), editor="alpha")
    app.state.ports = {"alpha": 8801, "beta": 8802}
    c = TestClient(app)

    r = c.post("/session/beta", json={"session": {"q": 1}, "root": str(other)})
    assert r.status_code == 409
    assert str(mine.resolve()) in r.json()["detail"]
    assert app.state.sessions.get("beta") == {}
    same = c.post("/session/beta", json={"session": {"q": 2}, "root": str(mine)})
    assert same.status_code == 200
    assert app.state.sessions.get("beta") == {"q": 2}


def test_a_page_of_another_book_saves_nothing(tmp_path, editor):
    """A tab outlives its server, and the next one on its port may be another book's, with
    the same page numbers."""
    @editor.router.post("/save")
    @errors.fetched
    def save():
        return {"saved": True}

    app = create_app(tmp_path / "a", editor="probe")
    other = create_app(tmp_path / "b", editor="probe")
    c = TestClient(app)
    assert c.post("/probe/save", headers={"X-Book": app.state.book}).json() == {"saved": True}
    got = c.post("/probe/save", headers={"X-Book": other.state.book})
    assert got.status_code == 409 and "another book" in got.json()["error"]


def test_an_app_that_can_name_no_editor_lets_everything_through(tmp_path,
                                                                monkeypatch):
    """With no port and no editor there is no real socket to isolate, only a test's app."""
    _two_editors(monkeypatch)
    app = create_app(tmp_path, Sessions(root=tmp_path))   # editor defaults
    c = TestClient(app)
    assert c.get("/alpha/save").status_code == 200
    assert c.get("/beta/save").status_code == 200


def test_an_unrouted_path_still_404s_normally(tmp_path, monkeypatch):
    """The middleware must not turn "no such route" into "wrong port"."""
    _two_editors(monkeypatch)
    app = create_app(tmp_path, Sessions(root=tmp_path), editor="alpha")
    c = TestClient(app)
    r = c.get("/nope")
    assert r.status_code == 404 and "served on port" not in r.text


@pytest.mark.parametrize("editor, port, path", [
    ("review", 8731, "/page/1-101"), ("review", 8731, "/questions"),
    ("ruling", 8735, "/questions"), ("english", 8736, "/blocks")])
def test_a_screen_that_joins_a_server_opens_its_own_page(tmp_path, monkeypatch, editor, port,
                                                         path):
    """The address printed and opened is the one the running server answered with."""
    import types
    import webbrowser

    from harness.cli._common import sit_down
    web = TestClient(create_app(tmp_path))

    def handoff(editor, session, open_at="", port=None, root=None):
        return f"http://127.0.0.1:{port_}" + web.post(f"/session/{editor}", json={
            "session": session, "open_at": open_at, "root": ""}).json()["open"]
    port_, opened = port, []
    monkeypatch.setattr(serve, "handoff", handoff)
    monkeypatch.setattr(webbrowser, "open", opened.append)
    a = types.SimpleNamespace(root=tmp_path, port=None)
    assert sit_down(editor, a, {"queue": ["1-101"]}, path, "1-101") == 0
    assert opened == [f"http://127.0.0.1:{port}/{editor}{path}"]
