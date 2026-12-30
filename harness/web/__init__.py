"""The web layer: one process, one app a book (`shelf`), one socket per editor.

The browser tools live here: the reading view (`edition serve`) and the editors
(`leaf edit`, `zones edit`, `reading edit`, `ruling edit`).

**Endpoints are declared `def`, not `async def`.** Every handler body blocks (lxml, PIL, a
torch forward pass). Starlette runs a *sync* endpoint in a worker thread; the same work in
an `async def` stalls the event loop for every editor at once.

**One process, several ports, and each port answers for one editor only.** They share
the templates, a store cache and a `Sessions`, and a second invocation can hand its work
to the process already running. A request for another editor's prefix is refused
(`_install_port_scope`), so a stale tab cannot write through a tool nobody opened.
`/static` and the shell's `/`, `/session/{editor}` and `/stop` belong to the process and
answer on every port.

`EDITORS` is the registry, and `serve()` binds exactly the ports of the editors in it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import blake2b
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .. import addresses, page_names
from . import errors

HERE = Path(__file__).parent
STATIC = HERE / "static"
TEMPLATES = HERE / "templates"


class _PageNames:
    """`pn[ref]` in a template: what a leaf is called to a reader (`page_names.Name`), looked
    up only where a template asks. A macro another template imports sees no context, so its
    rows carry their own `name`."""

    def __init__(self, state: Any):
        self.state = state
        self.names: Any = None

    def __getitem__(self, ref: str) -> Any:
        if self.names is None:
            from . import stores
            self.names = stores.page_names_of(Path(self.state.root))
        return self.names[ref]

    def span(self, refs: list[str]) -> str:
        return page_names.span([self[r] for r in refs])


# `autoescape` is on by default for `.html`.
templates = Jinja2Templates(directory=str(TEMPLATES), context_processors=[
    lambda request: {"pn": _PageNames(request.app.state)}])
# **A template names a thing by its identity and asks for its address**:
# `{{ base }}/{{ addr.entity(id) }}`, never `{{ base }}/entity/{{ id }}`.
# `harness/addresses.py` is the one writer of addresses.
templates.env.globals["addr"] = addresses


@dataclass(frozen=True)
class Editor:
    """One tool: its port, where its bare `/` should land, and its routes."""

    name: str
    port: int
    home: str
    router: Any = None


# Filled by `register`:
#   8731 review · 8732 zones · 8733 leaf · 8734 edition · 8735 ruling ·
#   8736 english
EDITORS: dict[str, Editor] = {}


def register(editor: Editor) -> Editor:
    EDITORS[editor.name] = editor
    return editor


def load_editors() -> dict[str, Editor]:
    """Import the editor modules, which is what fills `EDITORS`.

    **Everything that reads the registry has to call this first.** An empty registry does
    not fail: `handoff` would answer "nothing is listening", and no invocation would ever
    join a running server.

    Imported here rather than at module scope because each editor module imports this one.
    """
    from . import edition, leaf, review, ruling, translation, zones  # noqa: F401 — registration

    return EDITORS


#: Paths that belong to the process and so answer on every port. `handoff` posts
#: `/session/{editor}` to the *target* editor's port, whichever editor started the process.
SHARED_PREFIXES = ("/static", "/session", "/stop")


def port_editor(app, port: int | None) -> str | None:
    """Which editor owns the port a request arrived on, or None.

    `shell.home` and the port middleware both ask here, so a port cannot home to one tool
    and serve another.

    `app.state.ports` first, because it holds what was actually bound: `--port` moves an
    editor's socket. The registry is the fallback for an app nobody called `serve()` on.
    """
    if port is not None:
        bound = getattr(app.state, "ports", None) or {}
        for name, at in bound.items():
            if at == port and name in EDITORS:
                return name
        for ed in EDITORS.values():
            if ed.port == port:
                return ed.name
    return None


@dataclass
class Sessions:
    """Per-invocation state, the part that is not a store.

    `zones edit` is started with an itinerary, `reading edit` with a queue:
    one slot per editor, which a second invocation can replace.
    """

    root: Path = field(default_factory=lambda: Path("."))
    by_editor: dict[str, dict] = field(default_factory=dict)

    def get(self, name: str) -> dict:
        return self.by_editor.get(name, {})

    def set(self, name: str, session: dict) -> None:
        self.by_editor[name] = session


def create_app(root: Path = Path("."), sessions: Sessions | None = None,
               editor: str = "harness", base: str | None = None) -> FastAPI:
    """The whole app for one book. `editor` only names the tool on the error page; `base` is
    where the reading view is mounted, `/edition` unless `shelf.Shelf` gives the book's own
    address."""
    app = FastAPI(
        title="plektron",
        # No docs endpoints: this is a loopback editorial tool, not an API.
        docs_url=None, redoc_url=None, openapi_url=None,
    )
    app.state.root = Path(root)
    app.state.book = book_id(root)  # what a page's saves say they are of
    app.state.sessions = sessions or Sessions(root=Path(root))
    app.state.server = None  # a lone app's; `shelf.Shelf` has the process's own
    # Which editor this process was started for, and which ports it actually
    # bound. `GET /` needs both to send a bare root to the right front door.
    app.state.editor = editor
    app.state.ports = {}
    if base is not None:
        app.state.base = base

    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

    load_editors()
    from .shell import router as shell_router

    app.include_router(shell_router)
    for ed in EDITORS.values():
        if ed.router is not None:
            app.include_router(ed.router, prefix=base if base is not None
                               and ed.name == "edition" else f"/{ed.name}")

    _install_port_scope(app)
    _install_same_book(app)
    _install_revalidate(app)
    _install_one_look(app)
    errors.install(app, editor)
    return app


def base_of(request: Any, editor: str) -> str:
    """Where an editor's own paths start for the book asked of: `/jesup/bogoras-chukchee/zones`,
    or `/zones` in a lone app. The book's address is the request's `root_path` (`shelf`)."""
    return f"{request.scope.get('root_path', '')}/{editor}"


def screen(request: Any, editor: str) -> str:
    """Another editor's whole address for the same book, on its own port."""
    from .shelf import address
    state = request.app.state
    at = (getattr(state, "ports", None) or {}).get(editor, EDITORS[editor].port)
    on = address(editor, state.root) if hasattr(state, "shelf") else f"/{editor}"
    return f"http://127.0.0.1:{at}{on}"


def book_id(root: Path) -> str:
    return blake2b(str(Path(root).resolve()).encode(), digest_size=6).hexdigest()


def _install_same_book(app: FastAPI) -> None:
    """Refuse a save from a page of another book.

    A tab outlives its server, and two books run on one port one after the other have pages
    of the same number. A page carries its book on `<html>` and its saves send it as
    `X-Book`; a request with none is no page's.
    """
    @app.middleware("http")
    async def _same_book(request, call_next):
        said = request.headers.get("x-book")
        if said and said != app.state.book:
            return JSONResponse(
                {"error": f"this page is of another book than the one served here now "
                          f"({app.state.root}); nothing was saved. Close it"},
                status_code=409)
        return await call_next(request)


def _install_revalidate(app: FastAPI) -> None:
    """`Cache-Control: no-cache` on every response that does not set its own.

    **A URL here names a page, never the text it belongs to.** `/zones/page/
    1-003.png` is one URL whichever root the process serves. Without `Cache-Control` a
    browser may serve its copy without asking, and so show one text's scans under another
    text's refs. `no-cache` keeps the copy but checks it every time; `files.send_file`
    answers an unchanged file with a bodiless 304.
    """
    @app.middleware("http")
    async def _revalidate(request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("cache-control", "no-cache")
        return resp


def _install_one_look(app: FastAPI) -> None:
    """A request that only reads asks once whether a store has changed (`look.look`), and a
    book's text (`names.one_look`): a page asks for the encyclopedia dozens of times. Any
    other request may write, and no look keeps anything across it."""
    from ..look import look, saving
    from ..names import one_look

    @app.middleware("http")
    async def _one_look(request, call_next):
        if request.method not in ("GET", "HEAD"):
            with saving():
                return await call_next(request)
        with look(), one_look():
            return await call_next(request)


def _install_port_scope(app: FastAPI) -> None:
    """Refuse a request for an editor that does not own the port it arrived on.

    Per request, where the receiving socket is known, since one app mounts every router.

    **Falls open when neither the port nor `state.editor` names an editor**: a `TestClient`
    has no meaningful port, and the isolation only matters once real sockets are bound.
    """
    @app.middleware("http")
    async def _scope(request, call_next):
        path = request.url.path
        if not path.startswith("/") or path == "/" \
                or any(path == p or path.startswith(p + "/")
                       for p in SHARED_PREFIXES):
            return await call_next(request)

        first = path.split("/", 2)[1]
        if first not in EDITORS:
            return await call_next(request)      # unrouted; let 404 handle it

        port = (request.scope.get("server") or (None, None))[1]
        owner = port_editor(app, port) or getattr(app.state, "editor", "")
        if owner not in EDITORS or owner == first:
            return await call_next(request)

        ed = EDITORS[first]
        at = (getattr(app.state, "ports", None) or {}).get(first, ed.port)
        return JSONResponse(
            {"error": f"{first} is served on port {at}, not {port}. Every editor "
                      f"answers on its own port only — this one is {owner}'s."},
            status_code=404)
