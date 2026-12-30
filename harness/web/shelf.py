"""Every book of the workspace on one server, each at its public address.

`Shelf` is the ASGI app `serve()` runs. It holds one `create_app` a book, made when the book
is first asked for, and hands each request to the book its path names:
`/jesup/bogoras-chukchi/page/28`. That is the address a public site has, and the one a link
from one book to another is written to (`layout.site_base`), so such a link works here too.

**The path alone says which book a save goes to.** Two books have pages of the same number,
so no request may fall to a default: a path that names no book is one of the process's own
(`SHARED_PREFIXES`), an editor's, or an old address of the reading view, which is answered
with a redirect to the book this server was started on. `X-Book`, which a page's saves
carry, is the second lock (`_install_same_book`).

**The editors still serve the first book alone**, at `/zones`, `/review` and the rest.
"""
from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import quote

import uvicorn
from starlette.concurrency import run_in_threadpool
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)

from .. import layout
from . import EDITORS, STATIC, Sessions, create_app, port_editor

#: The one that has every book.
READING = "edition"
#: The addresses of the server's own, beside the books'.
FRONT = ("/", "/books.json", "/favicon.ico")


def address(editor: str, root: Path) -> str:
    """Where an editor's own paths start for a book."""
    return layout.site_base(root) if editor == READING else f"/{editor}"


class Shelf:
    def __init__(self, root: Path, sessions: Sessions | None = None, editor: str = READING):
        self.first = Path(root).resolve()
        self.editor = editor
        #: The ports bound and the uvicorn server, which `serve()` fills in.
        self.ports: dict[str, int] = {}
        self.server: uvicorn.Server | None = None
        self._apps: dict[Path, Any] = {}
        self._making = Lock()
        self.app(self.first, sessions)

    def books(self) -> dict[str, Path]:
        """`{address: root}`, listed on every asking, so that a book added while the server
        runs is there."""
        return {layout.site_base(t): t.resolve() for t in layout.workspace_texts(self.first)}

    def root(self, said: str | Path) -> Path | None:
        """The book at this folder, or None for one that is not of this workspace."""
        at = Path(said).resolve()
        return at if at in self.books().values() else None

    def app(self, root: Path, sessions: Sessions | None = None):
        with self._making:
            if root not in self._apps:
                app = create_app(root, sessions, editor=self.editor, base=layout.site_base(root))
                app.state.shelf = self
                app.state.ports = self.ports
                app.state.edits = root == self.first
                app.state.home, app.state.books = "/", "/books.json"
                self._apps[root] = app
            return self._apps[root]

    def _named(self, path: str) -> Path | None:
        """The book a path names."""
        parts, books = path.split("/"), self.books()
        return next((r for n in (3, 2) if (r := books.get("/".join(parts[:n])))), None)

    def _front(self, path: str) -> Response:
        """What belongs to no one book: the page that lists them, which is the public site's
        (`site.landing_html`), and their rows for the omnibar."""
        from . import omnibar, stores
        from .site import landing_html
        if path == "/favicon.ico":
            return FileResponse(STATIC / "site" / "favicon.ico")
        books = self.books()
        if path == "/":
            return HTMLResponse(landing_html(layout.repo_root(), list(books.values())),
                                headers={"cache-control": "no-cache"})
        works = [(base, root, stores.work(root)) for base, root in books.items()]
        # By the name its own pages have at the top, then its title where that is another.
        return JSONResponse([["book", w["short"], " · ".join(
                                  x for x in (w["title"] if w["title"] != w["short"] else "",
                                              w["date"]) if x), f"{base}/",
                              omnibar.found_by(w["short"], w["title"], root.name)]
                             for base, root, w in works], headers={"cache-control": "no-cache"})

    async def __call__(self, scope, receive, send) -> None:
        first = self.app(self.first)
        if scope["type"] != "http":
            return await first(scope, receive, send)
        path = scope["path"]
        port = (scope.get("server") or (None, None))[1]
        owner = port_editor(first, port) or self.editor
        reads = owner == READING or owner not in EDITORS
        named = self._named(path)
        if named is not None:
            if not reads:
                return await _refused(owner, port, self.ports)(scope, receive, send)
            return await self.app(named)(scope, receive, send)
        at = path.removeprefix(f"/{READING}")
        if reads and path in FRONT:
            return await (await run_in_threadpool(self._front, path))(scope, receive, send)
        if reads and at != path and at[:1] in ("", "/"):
            # 307: a save from a tab older than this server is still a save, which the
            # book it now reaches takes or refuses by its `X-Book`.
            query = scope.get("query_string", b"").decode("latin-1")
            to = quote(address(READING, self.first) + (at or "/"), safe="/%:@~!$&'()*+,;=")
            return await RedirectResponse(to + (f"?{query}" if query else ""), status_code=307)(
                scope, receive, send)
        return await first(scope, receive, send)


def _refused(owner: str, port: int | None, ports: dict[str, int]) -> JSONResponse:
    at = ports.get(READING, EDITORS[READING].port)
    return JSONResponse(
        {"error": f"{READING} is served on port {at}, not {port}. Every editor answers on "
                  f"its own port only — this one is {owner}'s."}, status_code=404)
