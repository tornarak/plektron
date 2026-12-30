"""The routes that belong to the process and to no editor: stop, session handoff, port
homing."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from . import EDITORS, port_editor

router = APIRouter()


class Session(BaseModel):
    """What one invocation of an editor verb knows that the stores do not.

    `session` is deliberately an open `dict`: its shape is the editor's own, and this file
    knows about none of them.
    """

    session: dict = Field(default_factory=dict)
    open_at: str = ""
    root: str = ""
    #: `edition serve`, which no Done ends.
    stay: bool = False


@router.post("/session/{editor}")
def set_session(editor: str, body: Session, request: Request) -> dict:
    """Hand a running server the work a second invocation was started for.

    One process owns every editor's port, so a second invocation joins it here rather than
    fail on a held port.
    """
    if editor not in EDITORS:
        raise HTTPException(404, f"no editor {editor!r} — have "
                                 f"{', '.join(sorted(EDITORS)) or '(none)'}")
    # **A session for a text not served here is refused, never adopted**: joined, an editor
    # for one text would walk the other's pages and save into the wrong `gt/`, and nothing on
    # the page would say so. Every book of the workspace is, each at its own address.
    from .shelf import address
    app, shelf = request.app, getattr(request.app.state, "shelf", None)
    mine = Path(app.state.root).resolve()
    asked = Path(body.root).resolve() if body.root else mine
    if asked != mine:
        if shelf is None or shelf.root(asked) is None:
            raise HTTPException(409, f"this server serves {mine}, not {asked}")
        app = shelf.app(asked)
    app.state.sessions.set(editor, body.session)
    if shelf is not None:
        shelf.sit(editor, asked, body.stay)
    ed = EDITORS[editor]
    # `open_at` is editor-relative, as it is in `url_for`; the prefix is added here.
    prefix = address(editor, asked) if shelf else f"/{ed.name}"
    return {"ok": True, "editor": editor, "port": ed.port,
            "open": f"{prefix}{body.open_at or ed.home}"}


@router.post("/stop")
def stop(request: Request) -> dict:
    """Done, on the page of whichever editor owns the port it was pressed on."""
    port = (request.scope.get("server") or (None, None))[1]
    end_sitting(request, port_editor(request.app, port) or request.app.state.editor)
    return {"ok": True}


def end_sitting(request: Request, editor: str) -> None:
    """End this book's sitting in this editor, and with the last of them the server
    (`Shelf.done`); a lone app has one. uvicorn's loop notices `should_exit` on its next
    pass, so the response goes out first."""
    state = request.app.state
    if hasattr(state, "shelf"):
        state.shelf.done(editor, state.root)
    elif state.server is not None:
        state.server.should_exit = True


@router.get("/")
def home(request: Request) -> RedirectResponse:
    """Send a bare `/` to whichever editor owns the port it arrived on (`port_editor`).
    ASGI records the receiving socket in `scope["server"]`."""
    port = (request.scope.get("server") or (None, None))[1]
    owner = port_editor(request.app, port)
    if owner is not None:
        return RedirectResponse(f"/{owner}{EDITORS[owner].home}")

    # Nothing matched the port (a test client has none): the editor this process was
    # started for.
    started_for = getattr(request.app.state, "editor", "")
    if started_for in EDITORS:
        return RedirectResponse(f"/{started_for}{EDITORS[started_for].home}")
    if len(EDITORS) == 1:
        ed = next(iter(EDITORS.values()))
        return RedirectResponse(f"/{ed.name}{ed.home}")
    raise HTTPException(404, f"port {port} belongs to no editor — try one of "
                             + ", ".join(f"/{n}" for n in sorted(EDITORS)))
