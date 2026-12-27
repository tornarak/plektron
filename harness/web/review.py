"""Lines cut from the scan, each with a box to answer in: a list from many pages (`harness
reading doubts --browser`), or one page whole (`harness reading edit`).

What a line's answer does is `harness/doubts.py`'s and a whole page's `harness/hand.py`'s. The
markup is `templates/review/`.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import review as rv
from ..paths import crops_dir
from ..refs import norm_ref
from . import Editor, register, templates
from .errors import fetched
from .files import send_file

BASE = "/review"
router = APIRouter()


def _session(request: Request) -> dict:
    return request.app.state.sessions.get("review")


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _in_queue(request: Request, ref: str) -> str:
    """The normalized ref, or 404 for a page this session was not asked for."""
    try:
        r = norm_ref(ref)
    except ValueError:
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref") from None
    if r not in (_session(request).get("queue") or []):
        raise HTTPException(404, f"{r} is not in this session")
    return r


def _issues(request: Request) -> list[dict]:
    return list(_session(request).get("issues") or [])


@router.get("/issues")
def issues(request: Request):
    """Every listed line, across pages, in one document (`review.issues_context`)."""
    items = _issues(request)
    if not items:
        raise HTTPException(404, "no list of lines in this session — start one with "
                                 "`harness reading doubts --browser`")
    s = _session(request)
    ctx = rv.issues_context(items, _root(request),
                            crop_base=f"{BASE}/crop",
                            font=s.get("font"), font_size=s.get("font_size"),
                            box_lines=s.get("box_lines"))
    return templates.TemplateResponse(request, "review/issues.html",
                                      {**ctx, "base": BASE, "static": "/static"})


@router.get("/crop/{ref}/{name}")
def crop(request: Request, ref: str, name: str):
    """One line's crop, off disk. The name is matched against the directory's own
    listing, not sanitized, so nothing depends on having thought of every escape."""
    r = _in_queue(request, ref)
    d = crops_dir(r, _root(request))
    p = d / name
    if name not in {q.name for q in d.glob("*.png")}:
        raise HTTPException(404, f"no crop {name!r} for {r}")
    return send_file(request, p)


class Edit(BaseModel):
    ref: str
    index: int
    text: str
    #: The text the server sent for this field. See `doubts.answer_all`.
    prior: str = ""
    #: The ruling. Required on every listed line.
    note: str = ""


class PatchBody(BaseModel):
    edits: list[Edit] = Field(default_factory=list)


@router.post("/issues/save")
@fetched
def issues_save(request: Request, body: PatchBody):
    """All-or-nothing, then the store's own guards.

    Completeness is checked *here* because only the session knows what was listed.
    """
    listed = {(i["ref"], i["index"]) for i in _issues(request)}
    if not listed:
        raise HTTPException(404, "no issue list in this session")
    got = {(norm_ref(e.ref), e.index) for e in body.edits}
    if got != listed:
        short = sorted(f"{r}:{i}" for r, i in listed - got)
        extra = sorted(f"{r}:{i}" for r, i in got - listed)
        raise HTTPException(400, "an issue list saves whole or not at all — "
                                 + (f"missing {', '.join(short)}. " if short else "")
                                 + (f"not listed: {', '.join(extra)}. " if extra else "")
                                 + "Nothing was written.")
    unruled = sorted(f"{norm_ref(e.ref)}:{e.index}"
                     for e in body.edits if not e.note.strip())
    if unruled:
        raise HTTPException(400, f"no ruling on {', '.join(unruled)} — every "
                                 f"flagged line needs one, including 'fine'. "
                                 f"Nothing was written.")
    empty = sorted(f"{norm_ref(e.ref)}:{e.index}"
                   for e in body.edits if not e.text.strip())
    if empty:
        raise HTTPException(400, f"the reading is empty on {', '.join(empty)} — "
                                 f"a line's text is its content, and blanking it "
                                 f"is not something this page is for. Nothing was "
                                 f"written.")
    from ..doubts import answer_all
    try:
        res = answer_all([e.model_dump() for e in body.edits], _root(request))
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    by_ref: dict[str, int] = {}
    for r in res:
        by_ref[r["ref"]] = by_ref.get(r["ref"], 0) + (r["was"] != r["now"])
        print(f"{r['ref']} line {r['line']}: "
              + ("stands" if r["was"] == r["now"] else f"{r['was']!r} -> {r['now']!r}"))
    return {"saved": [{"ref": r, "changed": n} for r, n in by_ref.items()]}


@router.get("/page/{ref}")
def whole_page(request: Request, ref: str):
    """One page read by hand: every line beside its cut of the scan (`hand.page`)."""
    from .. import hand
    r, root, s = _in_queue(request, ref), _root(request), _session(request)
    try:
        got = hand.page(r, root)
    except ValueError as e:
        raise HTTPException(404, str(e)) from None
    ctx = rv.issues_context(
        [{"ref": r, "index": x["index"], "issue": "", "store": got["store"],
          "text": x["text"]} for x in got["lines"]], root, crop_base=f"{BASE}/crop",
        font=s.get("font"), font_size=s.get("font_size"), box_lines=s.get("box_lines"))
    mine = {x["index"]: x for x in got["lines"]}
    for b in ctx["blocks"]:
        b |= {k: mine[b["idx"]][k] for k in ("yours", "misprint")}
    return templates.TemplateResponse(request, "review/page.html", {
        **ctx, "base": BASE, "static": "/static", "ref": r, "page": got,
        "queue": s.get("queue") or []})


@router.get("/scan/{ref}")
def scan(request: Request, ref: str):
    from ..lines import raster_path
    r = _in_queue(request, ref)
    return send_file(request, raster_path(r, _root(request)), missing=f"no scan of {r}")


class HandEdit(BaseModel):
    index: int
    text: str
    prior: str = ""
    note: str = ""
    #: `printed => corrected`, or nothing.
    misprint: str = ""


class PageSave(BaseModel):
    #: Named by the page, never "the current one": a stale tab would write its text into
    #: another page.
    ref: str
    edits: list[HandEdit] = Field(default_factory=list)
    finish: bool = False


@router.post("/page/save")
@fetched
def page_save(request: Request, body: PageSave):
    from .. import hand
    ref = _in_queue(request, body.ref)
    try:
        rep = hand.save(ref, [e.model_dump() for e in body.edits], _root(request),
                        finish=body.finish)
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    print(f"{ref}: {rep['lines']} line(s) saved, {len(rep['changed'])} changed"
          + (", finished: checked text" if rep["finished"] else ""))
    return rep


register(Editor(name="review", port=8731, home="/issues", router=router))
