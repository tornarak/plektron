"""Binding, announcing, and joining a server that is already up.

Two entry points. `serve()` is what a verb calls when it is the one starting the
process; `handoff()` is what it calls *first*, to find out whether it needs to.
"""
from __future__ import annotations

import json
import socket
import sys
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from . import Sessions, load_editors

HOST = "127.0.0.1"


def bind(port: int) -> socket.socket:
    """One listening socket on loopback.

    **Loopback only**: these serve unpublished editorial work.

    `SO_REUSEADDR` so a restart inside the TIME_WAIT window is not refused; *never*
    `SO_REUSEPORT`, which would let two servers silently share a port and answer
    alternate requests from different stores.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST, port))
    s.listen(128)
    s.set_inheritable(True)
    return s


def url_for(editor: str, path: str = "", port: int | None = None,
            root: Path = Path(".")) -> str:
    """An editor's address for a book. `port` overrides the registered default, and must be
    passed wherever `--port` moved the bind."""
    from .shelf import address
    ed = load_editors()[editor]
    return f"http://{HOST}:{port or ed.port}{address(editor, root)}{path or ed.home}"


def front_url(port: int) -> str:
    """The page that lists every book (`Shelf._front`)."""
    return f"http://{HOST}:{port}/"


def handoff(editor: str, session: dict, open_at: str = "",
            port: int | None = None, root: Path | None = None,
            stay: bool = False) -> str | None:
    """Give a running server this invocation's work; return the URL, or None. `stay` keeps it
    up whatever Done is pressed.

    None is the caller's signal to start the process itself. A port held by something
    that does not answer as ours returns None too, and the bind then fails with a real
    error.

    **A server that will not have this text exits 2 here**, naming both roots, since a
    failed bind would only complain about the port.
    """
    ed = load_editors().get(editor)
    if ed is None:
        return None
    # The port actually asked for, not the registered default.
    at = port or ed.port
    body = json.dumps({"session": session, "open_at": open_at,
                       "root": str(Path(root).resolve()) if root else "", "stay": stay}
                      ).encode("utf-8")
    req = urllib.request.Request(
        f"http://{HOST}:{at}/session/{editor}", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            got = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 409:
            try:
                detail = json.load(e).get("detail", "")
            except ValueError:
                detail = ""
            print(f"a server for another text holds port {at}: {detail}. "
                  "Stop it (Done on its page, or ctrl-c) and run this again",
                  file=sys.stderr)
            raise SystemExit(2) from None
        return None
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if not got.get("ok"):
        return None
    return f"http://{HOST}:{at}{got.get('open') or ''}"


def serve(editor: str, root: Path = Path("."), sessions: Sessions | None = None,
          banner: list[str] | None = None, open_browser: bool = True,
          open_at: str = "", ports: dict[str, int] | None = None,
          stay: bool = False, front: bool = False) -> None:
    """Bind every registered editor's port and serve them all from one process. `front` opens
    the page that lists every book, and not the editor on `root`.

    **`banner` is printed line-buffered**: these are usually backgrounded with stdout
    redirected to a file, where Python block-buffers, and the URL would sit in the buffer
    until the process exits.
    """
    from .shelf import Shelf
    sessions = sessions or Sessions(root=Path(root))
    app = Shelf(root, sessions, editor=editor)
    app.sit(editor, app.first, stay)

    # From the registry, so a port we do not serve is never grabbed.
    want = {name: (ports or {}).get(name, ed.port)
            for name, ed in load_editors().items()}
    socks = []
    try:
        for name, port in sorted(want.items(), key=lambda kv: kv[1]):
            try:
                socks.append(bind(port))
            except OSError as e:
                for s in socks:
                    s.close()
                raise OSError(f"port {port} ({name}) is in use — another sitting "
                              f"may already be running: {e}") from None

        try:
            sys.stdout.reconfigure(line_buffering=True)
        except (AttributeError, ValueError):  # not a real stream (captured in tests)
            pass
        app.ports.update(want)
        here = (front_url(want[editor]) if front
                else url_for(editor, open_at, port=want.get(editor), root=root))
        for line in banner or [f"{editor}: {here}"]:
            print(line)

        config = uvicorn.Config(app, log_level="warning", access_log=False,
                                lifespan="on")
        server = uvicorn.Server(config)
        # `POST /stop` reaches for this to set `should_exit`.
        app.server = server

        if open_browser:
            webbrowser.open(here)
        try:
            server.run(sockets=socks)
        except KeyboardInterrupt:
            print("\nstopped")
        else:
            print("done — the last sitting was ended from its page")
    finally:
        for s in socks:
            s.close()
