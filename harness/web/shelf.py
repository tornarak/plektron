"""Every book of the workspace on one server, each at its public address.

`Shelf` is the ASGI app `serve()` runs. It holds one `create_app` a book, made when the book
is first asked for, and hands each request to the book its path names:
`/jesup/bogoras-chukchee/page/28`. That is the address a public site has, and the one a link
from one book to another is written to (`layout.site_base`), so such a link works here too.

**The path alone says which book a save goes to.** Two books have pages of the same number,
so no request may fall to a default: a path that names no book is one of the process's own
(`SHARED_PREFIXES`, `FRONT`) or an old address, `/edition/…` or `/zones/…`, which is answered
with a redirect to the book this server was started on. `X-Book`, which a page's saves
carry, is the second lock (`_install_same_book`).

**An editor is under the book's address, on its own port**: `/jesup/bogoras-chukchee/zones/`,
where `base_of` finds the book in the request's `root_path`. Each book has its own `Sessions`,
so two can be worked on side by side.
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
from . import EDITORS, STATIC, Sessions, book_id, create_app, port_editor

#: The reading view, which has a book's address to itself; an editor's is under it.
READING = "edition"
#: The addresses of the server's own, beside the books'.
FRONT = ("/", "/books.json", "/favicon.ico")


def address(editor: str, root: Path) -> str:
    """Where an editor's own paths start for a book."""
    return layout.site_base(root) + ("" if editor == READING else f"/{editor}")


class Shelf:
    def __init__(self, root: Path, sessions: Sessions | None = None, editor: str = READING):
        self.first = Path(root).resolve()
        self.editor = editor
        #: The ports bound and the uvicorn server, which `serve()` fills in.
        self.ports: dict[str, int] = {}
        self.server: uvicorn.Server | None = None
        #: Whether `edition serve` was run, and who has sat down to edit what (`done`).
        self.stays = False
        self._sittings: set[tuple[str, Path]] = set()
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
                app.state.home, app.state.books = "/", "/books.json"
                self._apps[root] = app
            return self._apps[root]

    def _named(self, path: str) -> tuple[str, Path] | None:
        """The book a path names, and its address."""
        parts, books = path.split("/"), self.books()
        return next(((base, books[base]) for n in (3, 2)
                     if (base := "/".join(parts[:n])) in books), None)

    def sit(self, editor: str, root: Path, stay: bool = False) -> None:
        """Somebody has sat down to an editor with a book, or with `stay` opened the
        reading view, which is no sitting and which no Done ends."""
        if stay:
            self.stays = True
        else:
            self._sittings.add((editor, Path(root).resolve()))

    def done(self, editor: str, root: Path) -> None:
        """A sitting is over. The server goes with the last one, unless `edition serve` was
        run, on this server or joining it. A tab closed without Done still counts."""
        self._sittings.discard((editor, Path(root).resolve()))
        if self.server is not None and not self._sittings and not self.stays:
            self.server.should_exit = True

    def _front(self, path: str) -> Response:
        """What belongs to no one book: the page that lists them, which is the public site's
        (`site.landing_html`), and their rows for the omnibar."""
        from .. import progress
        from . import omnibar, stores
        from .site import landing_html
        if path == "/favicon.ico":
            return FileResponse(STATIC / "site" / "favicon.ico")
        books = self.books()
        if path == "/":
            roots = list(books.values())
            counts = {r: got for r in roots if (got := progress.kept(r))}
            # Only the server a person runs: a count is minutes of every core.
            if self.server is not None:
                progress.refresh(roots)
            return HTMLResponse(landing_html(layout.repo_root(), roots, counts),
                                headers={"cache-control": "no-cache"})
        works = [(base, root, stores.work(root)) for base, root in books.items()]
        # By the name its own pages have at the top, then its title where that is another.
        return JSONResponse([["book", w["short"], " · ".join(
                                  x for x in (w["title"] if w["title"] != w["short"] else "",
                                              w["date"]) if x), f"{base}/",
                              omnibar.found_by(w["short"], w["title"], root.name)]
                             for base, root, w in works], headers={"cache-control": "no-cache"})

    async def __call__(self, scope, receive, send) -> None:
        await (await self._answer(scope))(scope, receive, send)

    async def _answer(self, scope):
        """The app or the response a request is for. **Each port answers for one editor**, so
        the port says which and the path says which book."""
        first = self.app(self.first)
        if scope["type"] != "http":
            return first
        path, port = scope["path"], (scope.get("server") or (None, None))[1]
        owner = port_editor(first, port) or self.editor
        if owner not in EDITORS:
            owner = READING
        if (named := self._named(path)) is not None:
            base, root = named
            if owner == READING:
                return self.app(root)
            asked = path[len(base):].split("/")[1:2]
            if asked != [owner]:
                return _refused(asked[0] if asked and asked[0] in EDITORS else READING, owner,
                                port, self.ports)
            # The book's address, which the editor's routes do not know they are under.
            scope["root_path"] = base
            return self.app(root)
        if path == "/stop":
            said = dict(scope["headers"]).get(b"x-book", b"").decode("latin-1")
            return self.app(next((r for r in self.books().values() if book_id(r) == said),
                                 self.first))
        if owner == READING and path.strip("/") in {b.split("/")[1] for b in self.books()}:
            return RedirectResponse(f"/#{path.strip('/')}")     # the workspace, on the front page
        if owner == READING and path in FRONT:
            return await run_in_threadpool(self._front, path)
        rest = path.removeprefix(f"/{owner}")
        if rest != path and rest[:1] in ("", "/"):
            # 307: a save from a tab older than this server is still a save, which the
            # book it now reaches takes or refuses by its `X-Book`.
            query = scope.get("query_string", b"").decode("latin-1")
            to = quote(address(owner, self.first) + (rest or "/"), safe="/%:@~!$&'()*+,;=")
            return RedirectResponse(to + (f"?{query}" if query else ""), status_code=307)
        return first


def _refused(asked: str, owner: str, port: int | None, ports: dict[str, int]) -> JSONResponse:
    at = ports.get(asked, EDITORS[asked].port)
    return JSONResponse(
        {"error": f"{asked} is served on port {at}, not {port}. Every editor answers on "
                  f"its own port only — this one is {owner}'s."}, status_code=404)
