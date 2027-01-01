"""The reading screen (`harness reading edit`): lines cut from the scan, each with a box for
what it reads and whatever is still asked about it. One page whole, or every open question of
the book, page by page.

What a save does is `harness/hand.py`'s. The markup is `templates/review/`, the keys
`static/js/reading.js`.
"""
from __future__ import annotations

from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import review as rv
from ..paths import crops_dir
from ..refs import norm_ref
from . import Editor, base_of, register, templates
from .errors import fetched
from .files import send_file

#: A line the coordinator wants the editor to look at (`reading edit --issues`): a question
#: like the agents' own.
LOOK = "to look at"
router = APIRouter()
_GATHERING = Lock()


def _session(request: Request) -> dict:
    return request.app.state.sessions.get("review")


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _ref(ref: str) -> str:
    try:
        return norm_ref(ref)
    except ValueError:
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref") from None


def _page(ref: str, root: Path) -> dict:
    from .. import hand
    try:
        return hand.page(ref, root)
    except ValueError as e:
        raise HTTPException(404, str(e)) from None


def _drawn(request: Request, got: dict, only: set[int] | None = None) -> list[dict]:
    return rv.line_blocks(got["ref"], got["lines"], got["store"], _root(request),
                          f"{base_of(request, 'review')}/crop", only)


def _shown(request: Request, name: str, **ctx):
    from .. import doubts, hand
    root, s = _root(request), _session(request)
    pages = hand.pages(root)
    at = ctx.get("ref")
    near = {"before": next((r for r in reversed(pages) if at and r < at), ""),
            "after": next((r for r in pages if at and r > at), "")}
    return templates.TemplateResponse(request, f"review/{name}.html", {
        **rv.entry_context(root, s.get("font"), s.get("font_size"), s.get("box_lines")),
        "base": base_of(request, "review"), "static": "/static", "pages": pages, "near": near,
        "kinds": (*doubts.ASKS, LOOK), **ctx})


def _listed(request: Request) -> dict[str, dict[int, dict]]:
    """The lines this session was handed to look at, by page."""
    out: dict[str, dict[int, dict]] = {}
    for i in _session(request).get("issues") or []:
        out.setdefault(i["ref"], {})[i["index"]] = i
    return out


@router.get("/questions")
def questions(request: Request):
    """The pages with something open and how much of each kind. Their lines are drawn as the
    screen reaches them (`page_questions`), so a long book opens at once."""
    from .. import hand
    if listed := _listed(request):
        counts = {r: {LOOK: len(v)} for r, v in listed.items()}
    else:
        counts = hand.questions(_session(request).get("queue") or [], _root(request))
    return _shown(request, "questions", counts=counts, listed=bool(listed),
                  left=[] if counts else hand.unchecked(_root(request)))


@router.get("/questions/{ref}")
def page_questions(request: Request, ref: str):
    """The lines of one page that are asked about, to set into the list."""
    r, root = _ref(ref), _root(request)
    got, look = _page(r, root), _listed(request).get(r)
    for x in got["lines"]:
        if look and x["index"] in look:
            i = look[x["index"]]
            x["asks"].insert(0, {"ask": LOOK, "form": "", "why": i["issue"], "to": "",
                                 "said": "own" if i.get("done") else ""})
    only = set(look) if look else {x["index"] for x in got["lines"]
                                   if any(not q["said"] for q in x["asks"])}
    return templates.TemplateResponse(request, "review/lines.html", {
        "blocks": _drawn(request, got, only), "base": base_of(request, "review")})


@router.get("/natives/{ref}")
def natives(request: Request, ref: str):
    """What each native word of the page is against the corpus. Asked for once the lines are
    drawn, since after a change to the text it takes the whole book to say."""
    return templates.TemplateResponse(request, "review/natives.html", {
        "blocks": rv.native_blocks(_ref(ref), _root(request))})


@router.get("/forms/{ref}/{line}")
def forms(request: Request, ref: str, line: int, form: str = "", other: str = "",
          show: bool = False):
    """Where the two spellings a question is between stand in the rest of the book. The book
    is gathered once for as long as the screen is open: every line saved changes its text,
    and what is asked here is how all its other lines spell a word."""
    from .. import search
    r, root, s = _ref(ref), _root(request), _session(request)
    with _GATHERING:
        if "passages" not in s:
            s["passages"] = search.passages(root)
    return templates.TemplateResponse(request, "review/forms.html", {
        "forms": search.standing(s["passages"], [form, other], (r, line)), "base": base_of(request, "review"),
        "show": show, "first": 5, "most": 30})


@router.get("/page/{ref}")
def whole_page(request: Request, ref: str):
    r, root = _ref(ref), _root(request)
    got = _page(r, root)
    return _shown(request, "page", ref=r, page=got, blocks=_drawn(request, got))


@router.get("/crop/{ref}/{name}")
def crop(request: Request, ref: str, name: str):
    """One line's crop, off disk. The name is matched against the directory's own
    listing, not sanitized, so nothing depends on having thought of every escape."""
    r = _ref(ref)
    d = crops_dir(r, _root(request))
    p = d / name
    if name not in {q.name for q in d.glob("*.png")}:
        raise HTTPException(404, f"no crop {name!r} for {r}")
    return send_file(request, p)


@router.get("/scan/{ref}")
def scan(request: Request, ref: str):
    from ..lines import raster_path
    r = _ref(ref)
    return send_file(request, raster_path(r, _root(request)), missing=f"no scan of {r}")


class LineSave(BaseModel):
    index: int
    #: The text the server sent for this line. See `review.line_blocks`.
    prior: str = ""
    #: What it reads; nothing, where only a misprint was answered.
    text: str | None = None
    note: str = ""
    #: `printed => corrected`, and `form => why`.
    misprint: str = ""
    meant: str = ""
    #: The printed form of a misprint to take away, and nothing else said.
    dismiss: str = ""
    #: The form of a question the editor cannot answer, and nothing else said.
    unsure: str = ""


class Save(BaseModel):
    #: Named by the line, never "the current one": a stale tab would write its text into
    #: another page.
    ref: str
    edits: list[LineSave] = Field(default_factory=list)
    finish: bool = False
    #: Finish although questions are open.
    sure: bool = False


@router.post("/save")
@fetched
def save(request: Request, body: Save):
    from .. import hand
    ref, root, s = _ref(body.ref), _root(request), _session(request)
    if body.finish and not body.sure:
        asks = [q for x in _page(ref, root)["lines"] for q in x["asks"] if not q["said"]]
        if asks:
            n = len(asks)
            return {"ask": f"{n} question{'s are' * (n > 1) or ' is'} still open on {ref}. "
                           "Finishing takes its lines as they read now, and leaves a misprint "
                           "nobody ruled on unapproved. Finish it?"}
    try:
        rep = hand.save(ref, [e.model_dump() for e in body.edits], root, finish=body.finish)
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    for i in s.get("issues") or []:
        if i["ref"] == ref and i["index"] in rep["texts"]:
            i["done"] = True
    print(f"{ref}: " + ("finished: checked text" if rep["finished"] else
                        f"line {', '.join(str(e.index) for e in body.edits)} saved"))
    return rep | {"next": hand.after(ref, s.get("queue") or [], root) if rep["finished"] else ""}


register(Editor(name="review", port=8731, home="/questions", router=router))
