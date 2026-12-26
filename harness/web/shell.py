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


@router.post("/session/{editor}")
def set_session(editor: str, body: Session, request: Request) -> dict:
    """Hand a running server the work a second invocation was started for.

    One process owns every editor's port, so a second invocation joins it here rather than
    fail on a held port.
    """
    if editor not in EDITORS:
        raise HTTPException(404, f"no editor {editor!r} — have "
                                 f"{', '.join(sorted(EDITORS)) or '(none)'}")
    # **A session for another text is refused, never adopted.** One process serves one
    # root: joined, an editor for one text would walk the other's pages and save into the
    # wrong `gt/`, and nothing on the page would say so.
    mine = Path(request.app.state.root).resolve()
    if body.root and Path(body.root).resolve() != mine:
        raise HTTPException(409, f"this server serves {mine}, not "
                                 f"{Path(body.root).resolve()}")
    request.app.state.sessions.set(editor, body.session)
    ed = EDITORS[editor]
    # `open_at` is editor-relative, as it is in `url_for`; the prefix is added here.
    return {"ok": True, "editor": editor, "port": ed.port,
            "open": f"/{ed.name}{body.open_at or ed.home}"}


@router.post("/stop")
def stop(request: Request) -> dict:
    """Shut the server down from the page.

    uvicorn's loop notices `should_exit` on its next pass, so the response goes out first.
    """
    server = request.app.state.server
    if server is not None:
        server.should_exit = True
    return {"ok": True}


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
