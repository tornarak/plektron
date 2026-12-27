"""Routes for the adjudication queue, `harness reading review`.

The judgement is `harness/review.py`'s: what a span is, what a decision means, and the
guard that a save names the page it belongs to. The markup is
`templates/review/page.html`.
"""
from __future__ import annotations

import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import review as rv
from ..lines import raster_path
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


def _store(request: Request) -> str:
    """The store this session was opened on, which `run_review` always sets. Never
    defaulted: `""` would build a path into the repo root and blame the page."""
    store = _session(request).get("store")
    if not store:
        raise HTTPException(500, "no store in this session — a review session is "
                                 "opened on gt/ocr or mz/ocr by `harness reading review`")
    return store


def _queue(request: Request) -> list[str]:
    return list(_session(request).get("queue") or [])


def _state(request: Request) -> list[dict]:
    """**Adjudicated-ness is read off the disk, never held in memory.**

    A page is done when its `decision.json` exists. A set of finished refs in this
    process is state a reload, a second tab or a back button can contradict, and the
    result would be one page's adjudicated text written into another's file.
    """
    root = _root(request)
    return [{"ref": r, "done": rv.adjudicated(r, root)} for r in _queue(request)]


def _in_queue(request: Request, ref: str) -> str:
    """The normalized ref, or 404 for one this session was not asked for, whose Done
    button would belong to another session."""
    try:
        r = norm_ref(ref)
    except ValueError:
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref") from None
    if r not in _queue(request):
        raise HTTPException(404, f"{r} is not in this review session "
                                 f"({', '.join(_queue(request))})")
    return r


def _render(request: Request, ref: str):
    s = _session(request)
    ctx = rv.page_context(ref, _root(request), _store(request),
                          queue=_state(request),
                          scan_href=f"{BASE}/scan/{ref}",
                          crop_base=f"{BASE}/crop/{ref}",
                          font=s.get("font"), font_size=s.get("font_size"),
                          box_lines=s.get("box_lines"))
    return templates.TemplateResponse(request, "review/page.html",
                                      {**ctx, "base": BASE, "static": "/static"})


@router.get("/")
def index(request: Request):
    """The first page still wanting a decision, else the first page, so a session
    opened over finished work still shows something."""
    state = _state(request)
    if not state:
        raise HTTPException(404, "no review session — start one with "
                                 "`harness reading review PP-NNN`")
    cur = next((q["ref"] for q in state if not q["done"]), state[0]["ref"])
    return _render(request, cur)


@router.get("/p/{ref}")
def page(request: Request, ref: str):
    return _render(request, _in_queue(request, ref))


def _issues(request: Request) -> list[dict]:
    return list(_session(request).get("issues") or [])


@router.get("/issues")
def issues(request: Request):
    """The distributed page: every listed line, across pages, in one document.

    Guarded rather than forbidden — `review.issues_context`'s header says which
    guards and what they are for.
    """
    items = _issues(request)
    if not items:
        raise HTTPException(404, "no issue list in this session — start one with "
                                 "`harness reading review --issues -`")
    s = _session(request)
    ctx = rv.issues_context(items, _root(request), _store(request),
                            crop_base=f"{BASE}/crop",
                            font=s.get("font"), font_size=s.get("font_size"),
                            box_lines=s.get("box_lines"))
    return templates.TemplateResponse(request, "review/issues.html",
                                      {**ctx, "base": BASE, "static": "/static"})


@router.get("/scan/{ref}")
def scan(request: Request, ref: str):
    r = _in_queue(request, ref)
    return send_file(request, raster_path(r, _root(request)),
                     missing=f"no raster for {r} — scans/ is derived; render it "
                             "with harness scans extract over pdfs/")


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


class Save(BaseModel):
    """The page says which ref it is, and the server writes where it is told.

    `ref` is required, never defaulted to "the current page", for `_state`'s reason:
    a stale tab would write its text into another page's `decision.json`.
    """

    ref: str
    lines: dict = Field(default_factory=dict)
    #: "I mean to clear this page's adjudication." Never sent by the page: it lets a
    #: caller that means it override the store's refusal of an empty payload.
    withdraw: bool = False


class Done(BaseModel):
    ref: str = ""


@router.post("/save")
@fetched
def save(request: Request, body: Save):
    cur = _in_queue(request, body.ref)
    res = rv.save_decisions(cur, body.lines, _root(request),
                            stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                            withdraw=body.withdraw)
    edited = ",".join(map(str, res["edited_lines"])) or "none"
    changed = (f" · changed this save: {','.join(map(str, res['changed_lines']))}"
               if res["changed_lines"] else "")
    print(f"saved {res['path']}: {res['edited']}/{res['lines']} edited "
          f"(lines {edited}){changed}")
    return res


class Edit(BaseModel):
    ref: str
    index: int
    text: str
    #: The text the server sent for this field. See `review.patch_decisions`.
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
    # The caption page posts here too: `review-issues.js` serves both documents and
    # hardcodes this path, so the route dispatches on what the session is reviewing.
    if not _issues(request) and _session(request).get("verdict"):
        return _captions_save(request, body)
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
    try:
        res = rv.patch_decisions([e.model_dump() for e in body.edits],
                                 _root(request),
                                 stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    for r in res:
        changed = ",".join(map(str, r["changed_lines"])) or "none"
        print(f"patched {r['path']}: {r['edited']}/{r['lines']} edited "
              f"(changed this save: {changed})")
    return {"saved": res}


@router.post("/done")
@fetched
def done(request: Request, body: Done):
    """The page has finished with *one* ref; the server stops if none is left, by the
    disk's account.

    The next page is the first still wanting a decision in the caller's order, never
    `cur` itself, so a page reached out of order skips nothing before it.
    """
    queue = _queue(request)
    try:
        cur = norm_ref(body.ref) if body.ref else (queue[0] if queue else "")
    except ValueError:
        cur = queue[0] if queue else ""
    state = {q["ref"]: q["done"] for q in _state(request)}
    nxt = next((r for r in queue if r != cur and not state.get(r)), None)
    if nxt:
        print(f"{cur} adjudicated -> next {nxt}")
        return {"next": nxt}
    # Last one. Stop: a server left bound to a page since restored is how a later save
    # lands on stale text.
    server = request.app.state.server
    if server is not None:
        server.should_exit = True
    return {"next": None}


#: The caption pass rides `/issues`' template, script and save protocol: a caption's
#: key is a ref and a zero-padded integer, which is the key space those speak. Only the
#: block builder and the store are its own.
@router.get("/captions")
def captions_page(request: Request):
    from .. import captions as C

    s = _session(request)
    ctx = C.review_context(_root(request), verdict=s.get("verdict") or "differ",
                           crop_base=f"{BASE}/capcrop",
                           font=s.get("font"), font_size=s.get("font_size"),
                           box_lines=s.get("box_lines"))
    if not ctx["blocks"]:
        raise HTTPException(404, "nothing to adjudicate — `harness fig witness` "
                                 "reports no caption the two readings disagree on")
    return templates.TemplateResponse(request, "review/issues.html",
                                      {**ctx, "base": BASE, "static": "/static"})


@router.get("/capcrop/{key}.png")
def capcrop(request: Request, key: str):
    """One caption's strip, cut on demand and never written to disk."""
    import io

    from ..figures import caption_strips

    ref, _, _suffix = key.partition("|")
    for k, strip, _ in caption_strips(ref, _root(request), pad=0.15):
        if k != key:
            continue
        strip = strip.resize((strip.width * 2, strip.height * 2))
        buf = io.BytesIO()
        strip.save(buf, format="PNG")
        return Response(buf.getvalue(), media_type="image/png")
    raise HTTPException(404, f"{key} names no caption block")


def _captions_save(request: Request, body: PatchBody):
    """The issue page's contract, against the caption store.

    Completeness is checked against the membership recomputed here (every caption the
    two readings disagree on), not a session list, since a ruling may have removed a
    row since the page was built.
    """
    from .. import captions as C

    root = _root(request)
    s = _session(request)
    listed = {b["field"] for b in
              C.review_context(root, verdict=s.get("verdict") or "differ")["blocks"]}
    got = {f"{norm_ref(e.ref)}:{e.index}" for e in body.edits}
    if got != listed:
        short = sorted(listed - got)
        extra = sorted(got - listed)
        raise HTTPException(400, "a caption list saves whole or not at all — "
                                 + (f"missing {', '.join(short)}. " if short else "")
                                 + (f"not listed: {', '.join(extra)}. " if extra else "")
                                 + "Nothing was written.")
    unruled = sorted(f"{norm_ref(e.ref)}:{e.index}"
                     for e in body.edits if not e.note.strip())
    if unruled:
        raise HTTPException(400, f"no ruling on {', '.join(unruled)} — every "
                                 f"caption here is one where two readings "
                                 f"disagree, so letting one stand is a decision "
                                 f"and needs saying. Nothing was written.")
    empty = sorted(f"{norm_ref(e.ref)}:{e.index}"
                   for e in body.edits if not e.text.strip())
    if empty:
        raise HTTPException(400, f"the reading is empty on {', '.join(empty)}. "
                                 f"Nothing was written.")
    saved = C.load_decisions(root)
    merged = {k: dict(v) for k, v in saved.items()}
    for e in body.edits:
        key = C.key_for(e.ref, e.index)
        rec = merged.setdefault(key, {})
        rec["text"], rec["note"] = e.text, e.note
    try:
        res = C.save_decisions(merged, root,
                               stamp=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    print(f"saved {res['path']}: {res['edited']}/{res['blocks']} edited "
          f"(changed this save: {','.join(res['changed_blocks']) or 'none'})")
    return {"saved": [res]}


register(Editor(name="review", port=8731, home="/", router=router))
