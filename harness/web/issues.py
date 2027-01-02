"""The issues, on the reading view: the panel beside a page, the whole book's list, and what
the form and its buttons post (`static/js/issues.js`). Mounted with the edition's routes, and
answering nothing in a static build. The judgement is `harness/issues.py`'s."""
from __future__ import annotations

import io
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from markupsafe import Markup, escape
from pydantic import BaseModel

from .. import addresses, apparatus, issue_looks, undo
from .. import issues as I
from ..names import one_look
from ..refs import norm_ref
from ..rulings import Malformed
from ..rulings_db import DbError, books
from . import stores, templates
from .errors import fetched

router = APIRouter()

#: What each state is called on the screen.
STATES = {I.OPEN: "open", I.YOURS: "waiting for you", I.FIXED: "fixed",
          I.DISMISSED: "dismissed"}
SHOW = {"": "still open", **STATES, "any": "all"}


def _root(request: Request) -> Path:
    if getattr(request.app.state, "static", False):
        raise HTTPException(404)
    return request.app.state.root


def _base(request: Request) -> str:
    from .edition import _base
    return _base(request)


def _href(root: Path, base: str, x: dict) -> str:
    """Where an issue is seen: its page, at it, or the card it is on."""
    if x["on"] == "entry":
        return f"{base}/{addresses.entity(x['target'])}"
    if x["on"] == "annotation":
        return f"{base}/{addresses.annotation(x['target'])}"
    if x["on"] == "word":
        return f"{base}/{addresses.lexicon(x['target'])}"
    from .edition import _shared_parts, run_with
    # On a page several runs share, the one that shows its words.
    run = (run_with(_shared_parts(x["ref"], root), f"{x['before']} {x['quote']} {x['after']}")
           or stores.run_for(root, x["ref"]))
    return f"{base}{apparatus.run_url(run) if run else '/page/' + x['ref']}#issue-{x['id']}"


def _shown(root: Path, base: str, rows: list[dict]) -> list[dict]:
    from .edition import _lightbox
    if not rows:
        return []
    called = stores.page_names_of(root)
    cite = stores.citer(root, base, lambda _: True)

    def said(text: str) -> Markup:
        """What somebody wrote, the scans it names as their pages."""
        return Markup(cite(str(escape(text or ""))))
    return [{**x, "href": _href(root, base, x), "called": STATES[x["state"]],
             "live": x["state"] in (I.OPEN, I.YOURS), "warns": I.warns(root, x),
             # A yes to it writes something: it may be ticked with others.
             "whole": x["state"] in (I.OPEN, I.YOURS) and x["kind"] in I.FIXES
             and bool(x["reads"]),
             "page": base + called[x["ref"]].url if x["ref"] else "",
             "name": called[x["ref"]], "says": said(x["says"]), "why": said(x["why"]),
             "notes": [{**n, "text": said(n["text"])} for n in x["notes"]],
             "leaf": _lightbox(x["ref"], root, base) if x["ref"] else None,
             "scan": f"{base}/issue/scan/{x['id']}.png?" + urlencode(
                 {"kind": x["kind"], "reads": x["reads"]}),
             # Whoever accepts one may say it is of another kind, where its place allows.
             "kinds": [k for k in I.FIXES if (k == "english") == (x["on"] == "english")]
             if x["on"] in ("words", "english") else
             ["language"] if x["on"] == "word" else ["join"] if x["on"] == "page" else []}
            for x in rows]


def _put(root: Path, said: list[str]) -> list[dict]:
    """The issues somebody puts before the editor, in their order and as they put them."""
    out = []
    for one in said:
        id_, kind, reads = issue_looks.asked(root, one)
        x = I.get(root, id_)
        out.append({**x, "kind": kind or x["kind"], "reads": reads or x["reads"], "again": False})
    return out


@router.get("/issues")
def book(request: Request, state: str = "", kind: str = "", by: str = "",
         ask: Annotated[list[str] | None, Query()] = None):
    """Every issue of the book, narrowed as asked; or with `ask`, those alone, ticked."""
    from .edition import _ctx
    root, base = _root(request), _base(request)
    if ask:
        try:
            rows = _put(root, ask)
        except I.IssueError as e:
            raise HTTPException(404, str(e)) from None
        return templates.TemplateResponse(request, "edition/issues.html", _ctx(
            request, here=f"{len(rows)} issue(s)", rows=_shown(root, base, rows), put=True))
    if state not in SHOW or (kind and kind not in I.KINDS):
        raise HTTPException(404, "no such list")
    states = {"": (I.OPEN, I.YOURS), "any": ()}.get(state, (state,))
    rows = I.listed(root, None, states, kind, by)
    who = sorted({x["by"] for x in I.load(root)} - {"ed"})
    return templates.TemplateResponse(request, "edition/issues.html", _ctx(
        request, here=f"{len(rows)} issue(s)", rows=_shown(root, base, rows), show=SHOW,
        kinds=I.KINDS, who=who, asked={"state": state, "kind": kind, "by": by}))


@router.get("/partial/issues")
def panel(request: Request, refs: str = "", target: str = ""):
    """What is open on the pages in view, or on one card."""
    root = _root(request)
    rows = I.listed(root, target=target) if target else [
        x for x in I.listed(root, set(refs.split(","))) if x["ref"]]
    return templates.TemplateResponse(request, "edition/_issues.html", {
        "rows": _shown(root, _base(request), rows), "base": _base(request)})


@router.get("/issue/scan/{id_}.png")
def scan(request: Request, id_: int, kind: str = "", reads: str = ""):
    """The line of the scan an issue's words are on, or the picture it is of; with the text
    under it, as `reads` or what was filed would have it."""
    root = _root(request)
    try:
        x = I.get(root, id_)
        img = issue_looks.cut(root, {**x, "kind": kind or x["kind"],
                                     "reads": I._line(reads) or x["reads"]})
    except I.IssueError as e:
        raise HTTPException(404, str(e)) from None
    if img is None:
        raise HTTPException(404, f"#{id_} is on no place of a scan")
    out = io.BytesIO()
    img.save(out, "png")
    return Response(out.getvalue(), media_type="image/png")


@router.get("/partial/around/{ref}")
def around(request: Request, ref: str):
    """The text an issue's words are in: its page and what runs onto it and off it."""
    from .edition import around as laid
    root = _root(request)
    if (ref := norm_ref(ref)) not in stores.text_leaves(root):
        raise HTTPException(404, f"{ref} has no page in the edition")
    return HTMLResponse(laid(ref, root, _base(request)))


@router.get("/partial/issue-form")
def form(request: Request):
    _root(request)
    return templates.TemplateResponse(request, "edition/_issue_form.html", {"kinds": I.KINDS})


class File(BaseModel):
    """What the form sends. `refs` are the pages in view: words of a note at a chapter's foot
    say of themselves only that they are on one of them."""
    on: str
    target: str
    refs: list[str] = []
    quote: str = ""
    before: str = ""
    after: str = ""
    says: str = ""
    reads: str = ""
    kind: str = "unsure"


class Say(BaseModel):
    id: int
    text: str


class Settle(BaseModel):
    id: int
    state: str
    why: str = ""


class One(BaseModel):
    id: int
    kind: str = ""
    reads: str = ""


class AcceptEach(BaseModel):
    asked: list[One]


class Accept(BaseModel):
    id: int
    reads: str = ""
    kind: str = ""
    spelling: bool = False
    here: bool = False


_WRITING = Lock()


@contextmanager
def _as_found(request: Request):
    """The book as this process first found it, for whatever looks up its words while several
    issues are accepted: each one accepted changes the text, and reading the book again for
    every name of the encyclopedia is most of ten seconds. The page itself is built from the
    text as it is."""
    state = request.app.state
    if not hasattr(state, "issues_looked"):
        state.issues_looked = {}
    # One at a time: several cards may be answered while the first is still being written.
    with _WRITING, one_look(state.issues_looked):
        yield


def _refused(e: Exception) -> HTTPException:
    return HTTPException(409, str(e))


#: What a store words for whoever asked; anything else is a fault, and shown as one.
WORDED = (I.IssueError, Malformed, DbError, ValueError)


@router.post("/issue/file")
@fetched
def file(request: Request, body: File):
    root = _root(request)
    said = body.model_dump(exclude={"refs", "on", "target", "says"})
    try:
        target = body.target
        if body.on == "words":
            found = (r for r in dict.fromkeys([target, *body.refs])
                     if I.find(root, r, body.quote, body.before, body.after))
            target = next(found, target)
        with _WRITING:                          # no save comes into the middle of an accept
            got = I.file(root, body.on, target, body.says, "ed", **said)
    except WORDED as e:
        raise _refused(e) from None
    print(f"issue #{got['id']} filed: {got['ref'] or got['target']}")
    return {"id": got["id"]}


@router.post("/issue/reply")
@fetched
def reply(request: Request, body: Say):
    root = _root(request)
    try:
        with _WRITING:
            return {"id": I.reply(root, body.id, body.text, "ed")["id"]}
    except WORDED as e:
        raise _refused(e) from None


@router.post("/issue/settle")
@fetched
def settle(request: Request, body: Settle):
    root = _root(request)
    try:
        with _WRITING:
            got = I.settle(root, body.id, body.state, "ed", body.why)
    except WORDED as e:
        raise _refused(e) from None
    print(f"issue #{body.id}: {got['state']}")
    return {"id": got["id"], "state": got["state"]}


class Gone(BaseModel):
    id: int
    #: The one reply that goes, by its number; the issue and all of them where unsaid.
    note: int | None = None


@router.get("/issue/leaves")
def leaves(request: Request, id: int, note: int | None = None):
    """What deleting it does not take away, for the form that asks."""
    root = _root(request)
    try:
        return {"said": I.leaves(root, I.get(root, id), note)}
    except WORDED as e:
        raise _refused(e) from None


@router.post("/issue/delete")
@fetched
def delete(request: Request, body: Gone):
    root = _root(request)
    try:
        with _WRITING:
            I.remove(root, body.id, body.note)
    except WORDED as e:
        raise _refused(e) from None
    print(f"issue #{body.id}" + ("" if body.note is None else f": reply {body.note}") + " deleted")
    return {"id": body.id}


class Undo(BaseModel):
    #: The save that was shown: another that came since is not taken back unseen.
    commit: str


@router.get("/partial/undo")
def last_save(request: Request):
    """The last save, whichever book's, and what taking it back does."""
    root = _root(request)
    x, at = undo.last(root), books(root)
    return templates.TemplateResponse(request, "edition/_undo.html", {
        "x": x, "called": ", ".join(stores.work(at[b])["short"] for b in x.book.split(", ") if b),
        "pages": [stores.page_names_of(book)[ref].said for book, ref in x.pages]})


@router.post("/undo")
@fetched
def take_back(request: Request, body: Undo):
    try:
        with _WRITING:                          # never between the two halves of an accept
            got = undo.undo(_root(request), body.commit)
    except (undo.UndoError, *WORDED) as e:
        raise _refused(e) from None
    print(f"undone: {got['what']}, {len(got['pages'])} page(s) built")
    return got


@router.post("/issue/accept")
@fetched
def accept(request: Request, body: Accept):
    root = _root(request)
    try:
        with _as_found(request):
            got = I.accept(root, body.id, "ed", body.reads, body.kind, spelling=body.spelling,
                           here=body.here)
    except I.NoSpelling as e:
        return {"id": body.id, "asks": str(e), "name": e.name}      # nothing written: the form asks
    except WORDED as e:
        raise _refused(e) from None
    x = got["issue"]
    print(f"issue #{body.id}: {x['state']}, {len(got['pages'])} page(s) built")
    return {"id": x["id"], "state": x["state"], "pages": got["pages"],
            "said": "" if x["state"] == I.FIXED else x["notes"][-1]["text"]}


@router.post("/issue/accept-each")
@fetched
def accept_each(request: Request, body: AcceptEach):
    """Those ticked, each as it stood on the screen; one refused holds up no other."""
    root = _root(request)
    if len({x.id for x in body.asked}) != len(body.asked):
        raise HTTPException(409, "the same issue twice")
    try:
        with _as_found(request):
            got = I.accept_each(root, [(x.id, x.kind, x.reads) for x in body.asked], "ed")
    except WORDED as e:
        raise _refused(e) from None
    said = [{"id": g["issue"]["id"], "state": g["issue"]["state"],
             "said": g["refused"] or ("" if g["issue"]["state"] == I.FIXED
                                      else g["issue"]["notes"][-1]["text"])} for g in got]
    print(f"{sum(x['state'] == I.FIXED for x in said)} issue(s) accepted together")
    return {"done": said}
