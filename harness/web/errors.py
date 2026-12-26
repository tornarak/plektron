"""What a failed request looks like, and why it has two shapes.

**A failed request renders its own traceback.** This is a loopback tool with one user,
started in the background, so its stderr is a file nobody is looking at.

**A route the page *fetches* gets `{"error": …}` instead**: the client parses the body as
JSON, and an HTML traceback would raise inside the `fetch` and lose the reason. Both arms
return 500, so the wrong one regresses silently.

The mark sits on the endpoint function, not on its path, so a renamed route keeps its
error shape.
"""
from __future__ import annotations

import html as _html
import sys
import traceback

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse

_MARK = "__web_fetched__"


def fetched[F](fn: F) -> F:
    """Mark an endpoint as one the page `fetch`es rather than navigates to.

    **Every write endpoint needs this**: the clients `fetch` their saves and parse the
    error body as JSON, so an unmarked one turns every refusal a store words ("no zoning")
    into a JSON parse error in the browser.
    """
    setattr(fn, _MARK, True)
    return fn


def is_fetched(request: Request) -> bool:
    return bool(getattr(request.scope.get("endpoint"), _MARK, False))


def error_html(title: str, path: str, tb: str) -> str:
    """The page a failed request renders, traceback included."""
    return (
        f"<!doctype html><meta charset=utf-8><title>{_html.escape(title)}: error</title>"
        "<style>body{font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;"
        "max-width:60rem;margin:3rem auto;padding:0 1.5rem;color:#333}"
        "h1{font-size:1.1rem;color:#a3121a}"
        "pre{background:#fbf7f7;border:1px solid #e6cdcd;border-left:3px solid #a3121a;"
        "padding:.8rem 1rem;overflow-x:auto;font-size:12px;line-height:1.45}"
        "p{color:#555}code{background:#f2f2f2;padding:.1rem .3rem;border-radius:2px}"
        "</style>"
        f"<h1>{_html.escape(title)} failed on <code>{_html.escape(path)}</code></h1>"
        "<p>This request raised. Nothing was written — the server is still up, so a "
        "reload after fixing the cause will work. The same traceback is on the "
        "server's stderr.</p>"
        f"<pre>{_html.escape(tb)}</pre>")


def install(app, editor: str = "harness") -> None:
    """Register the handler. `editor` names the tool in the page's title."""

    async def on_error(request: Request, exc: Exception):
        tb = "".join(traceback.format_exception(exc))
        # To stderr as well, for whoever comes back to a server left running.
        print(f"500 {request.url.path}\n{tb}", file=sys.stderr)
        if is_fetched(request):
            return JSONResponse({"error": str(exc)}, status_code=500)
        return HTMLResponse(error_html(editor, request.url.path, tb), status_code=500)

    # Against `Exception`, not a status code, to catch what the endpoint itself raised.
    app.add_exception_handler(Exception, on_error)
