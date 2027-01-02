"""The screen the editor rules on (`harness ruling edit`): what the agents doubt and what
the text leaves open, one question after another, each with the places that decide it.

The questions are `harness/cards.py`'s and a save is `answers.answer`'s. The markup is
`templates/ruling/`, the keys `static/js/ruling.js`; it looks and works as the reading
screen does (`web/review.py`), whose frame it uses.
"""
from __future__ import annotations

import io
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import review as rv
from ..cards import DOUBT, LISTS, Sitting
from ..entities import load
from ..refs import ref_of_line
from . import Editor, base_of, register, screen, templates
from .errors import fetched

#: How many questions are drawn at a time.
SOME = 15
router = APIRouter()
_STARTING, _GATHERING = Lock(), Lock()


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _session(request: Request) -> dict:
    return request.app.state.sessions.get("ruling")


def _sitting(request: Request) -> Sitting:
    s = _session(request)
    with _STARTING:
        if "sitting" not in s:
            s["sitting"] = Sitting(_root(request), s.get("refs") or [],
                                   tuple(s.get("kinds") or LISTS))
    return s["sitting"]


@router.get("/questions")
def questions(request: Request):
    s, got = _session(request), _sitting(request)
    return templates.TemplateResponse(request, "ruling/questions.html", {
        **rv.entry_context(_root(request), s.get("font"), s.get("font_size"), None),
        "base": base_of(request, "ruling"), "static": "/static", "lists": {k: LISTS[k] for k in got.kinds},
        "refs": got.refs, "entries": sorted((i, r["canonical"]) for i, r in load(
            _root(request)).items()) if "no_entry" in got.kinds or DOUBT in got.kinds else [],
        "reading": screen(request, "review")})


@router.get("/counts")
def counts(request: Request, known: str = ""):
    """How many questions each list has. Held until there is more to say than `known`."""
    return _sitting(request).counts(known)


@router.get("/cards/{kind}")
def cards(request: Request, kind: str, start: int = 0):
    """The next questions of one list, to set into it."""
    got = _sitting(request)
    if kind not in got.kinds:
        raise HTTPException(404, f"no list {kind!r}")
    return templates.TemplateResponse(request, "ruling/cards.html", {
        "cards": got.cards(kind, start, SOME), "base": base_of(request, "ruling"), "reading": screen(request, "review")})


@router.get("/forms")
def forms(request: Request, form: str = "", other: str = "", ref: str = "", line: int = -1):
    """Where the words a question is about stand in the book off the line it is on, gathered
    once for as long as the screen is open."""
    from .. import search
    s = _session(request)
    with _GATHERING:
        if "passages" not in s:
            s["passages"] = search.passages(_root(request))
    return templates.TemplateResponse(request, "review/forms.html", {
        "forms": search.standing(s["passages"], [form, other], (ref, line)),
        "base": screen(request, "review"), "show": False, "first": 5, "most": 30})


@router.get("/picture")
def picture(request: Request, name: str):
    """A picture of the book or the edition, at a size to look at."""
    from ..epub.package import jpeg
    from ..picture_names import image_value
    from ..picture_text import Hung
    from ..rounds import LOOK
    try:
        path = Hung(_root(request)).about(image_value(name))["look"]
        return Response(jpeg(path, side=LOOK), media_type="image/jpeg")
    except (ValueError, OSError, AttributeError):          # no picture, or a file that is none
        raise HTTPException(404, f"no picture {name}") from None


@router.get("/strip/{first}/{last}")
def strip(request: Request, first: str, last: str):
    """The scan from one line to another."""
    from ..lines import strip as cut
    from ..readings import text_source
    root, ref = _root(request), ref_of_line(first)
    path = text_source(ref, root)[0] if ref and ref == ref_of_line(last) else None
    img = cut(path, ref, root, first, last) if path and path.exists() else None
    if img is None:
        raise HTTPException(404, f"no lines {first} to {last}")
    out = io.BytesIO()
    img.save(out, "png")
    return Response(out.getvalue(), media_type="image/png")


class Answer(BaseModel):
    #: The row by name, never the question on the screen: another tab may hold another.
    table: str
    row: str
    #: What its columns are to say; nothing, where it is right as it stands.
    set: dict[str, str] = Field(default_factory=dict)


class Save(BaseModel):
    kind: str
    #: What the question is about, by which it leaves its list.
    table: str
    row: str
    answers: list[Answer] = Field(default_factory=list)
    #: Take away what is doubted of these, and rule nothing.
    dismiss: list[Answer] = Field(default_factory=list)


@router.post("/save")
@fetched
def save(request: Request, body: Save):
    """Each answer by itself, so a meaning that is refused does not lose the language given
    with it: `took` says which went in, `refused` why the others did not."""
    from ..answers import answer, dismiss, doubted
    from ..entity_batch import by_hand
    from ..names import expand
    from ..rulings_db import one_save
    root = _root(request)
    took, refused = [], []
    with one_save(root):
        for i, a in enumerate(body.answers):
            try:
                got = by_hand(root, expand(a.row, root).text, a.set) if a.table == "entry" else \
                    answer(root, a.table, [a.row], a.set, commit=True, typed=True)["errors"]
            except ValueError as e:
                got = [str(e)]
            if got:
                refused += [e.removeprefix(f"{a.table} {a.row}: ") for e in got]
            else:
                took.append(i)
        for a in body.dismiss:
            refused += dismiss(root, a.table, [a.row], commit=True)["errors"]
        # A name given its entry is answered, whatever was doubted of its needing one.
        if not refused and any(a.table == "entry" for a in body.answers) and any(
                (q["table"], q["row"]) == (body.table, body.row) for q in doubted(root)):
            refused += dismiss(root, body.table, [body.row], commit=True)["errors"]
    s = _sitting(request)
    if not refused:
        s.answered(body.kind, body.table, body.row)
        for a in body.answers:
            print(f"{a.table} {a.row}: " + (", ".join(f"{k} {v}" for k, v in a.set.items())
                                            or "right"))
    return {"took": took, "refused": refused, "open": s.open(body.kind)}


register(Editor(name="ruling", port=8735, home="/questions", router=router))
