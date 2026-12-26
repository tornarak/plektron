"""Serving a file off disk so the second request for it is free.

**`FileResponse` does not do conditional responses.** It sets `ETag` and `Last-Modified`,
but the check against `If-None-Match` lives in `StaticFiles` and nowhere else, so a bare
`FileResponse` re-sends the whole body on every reload. Serve files with `send_file`.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, Response

# Echoed back on a 304: a client may drop a validator it is not re-told, and without
# `cache-control` it may trust a freshness lifetime nobody set.
_KEEP = ("etag", "last-modified", "cache-control")


def send_file(request: Request, path: Path, media_type: str = "image/png",
              missing: str = "") -> Response:
    """One file, or a bodiless 304 where the client's `If-None-Match` names it. A missing
    file is a 404 saying `missing`."""
    p = Path(path)
    try:
        stat = p.stat()
    except OSError:
        raise HTTPException(404, missing or f"no file at {p}") from None

    resp = FileResponse(p, media_type=media_type, stat_result=stat)
    etag = resp.headers.get("etag")
    inm = request.headers.get("if-none-match")
    if etag and inm and etag in [t.strip().removeprefix("W/")
                                 for t in inm.split(",")]:
        return Response(status_code=304, headers={
            k: v for k, v in resp.headers.items() if k in _KEEP})
    return resp
