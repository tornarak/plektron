"""The screen the English is done on by hand (`harness translation edit`): block after block,
each with its strip of the scan, its source and its English, saved as the editor's.

What is open is `english_rounds.of_page`'s and a save is `english.put`'s, as `hand`. The markup
is `templates/translation/`, the keys `static/js/translation.js`; its frame is the reading
screen's (`web/review.py`).
"""
from __future__ import annotations

import io
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import english, english_rounds, english_words, translation
from .. import review as rv
from ..refs import norm_ref
from . import Editor, base_of, register, screen, templates
from .errors import fetched

SOME = 12
#: What asks something of the editor, before what only waits to be read.
ASKS = ("missing", "changed", "name", "doubt", "source", "yours")
KINDS = (*ASKS, "unread", "unedited")
CALLED = {"missing": "no English", "changed": "source corrected since", "name": "names to mark",
          "doubt": "doubts", "source": "source looks wrong", "yours": "you had worded",
          "unread": "edited, not read over", "unedited": "not edited"}
router = APIRouter()
_LISTING = Lock()


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _session(request: Request) -> dict:
    """What the screen was opened with, and its lists: kept too where `edition serve` runs it
    and nobody sat down to it, since every opening lists afresh (`blocks`)."""
    return request.app.state.sessions.by_editor.setdefault("english", {})


def _refs(request: Request, asked: str) -> tuple[str, ...]:
    """The pages a request is about: those named in it, else those the screen was opened on."""
    named = asked.split() or (_session(request).get("refs") or [])
    try:
        return tuple(norm_ref(r) for r in named)
    except ValueError as e:
        raise HTTPException(404, str(e)) from None


def _rows(request: Request, refs: tuple[str, ...]) -> list[dict]:
    """`[{at, kinds}]`, listed once an opening (`blocks`), so that what is saved does not move
    the rest: named pages whole and in order, else every block with something open, a question
    before what waits to be read."""
    s, root = _session(request), _root(request)
    with _LISTING:
        lists = s.setdefault("lists", {})
        if refs not in lists:
            out: list[dict] = []
            for ref in refs or english_rounds.pages(root):
                kinds: dict[str, list[str]] = {}
                if refs:
                    kinds = {english.handle(ref, n): [] for n in range(
                        1, len(translation.units(root, ref)) + 1)}
                open_ = english_rounds.of_page(root, ref)
                for k in KINDS:
                    for at in dict.fromkeys(r["at"] for r in open_[k]):
                        kinds.setdefault(at, []).append(k)
                out += [{"at": at, "kinds": kinds[at]} for at in sorted(
                    kinds, key=lambda at: int(at.rpartition(".")[2]))]
            if not refs:
                out.sort(key=lambda r: not set(r["kinds"]) & set(ASKS))
            lists[refs] = out
        return lists[refs]


@router.get("/blocks")
def blocks(request: Request, refs: str = ""):
    s, named = _session(request), _refs(request, refs)
    with _LISTING:
        s.get("lists", {}).pop(named, None)
    return templates.TemplateResponse(request, "translation/blocks.html", {
        **rv.entry_context(_root(request), s.get("font"), s.get("font_size"), None),
        "base": base_of(request, "english"), "static": "/static", "refs": named, "kinds": CALLED,
        "show": (s.get("kinds") or [""])[0] if not refs else ""})


@router.get("/counts")
def counts(request: Request, refs: str = ""):
    rows = _rows(request, _refs(request, refs))
    return {"all": len(rows), "kinds": {k: sum(k in r["kinds"] for r in rows) for k in KINDS}}


@router.get("/cards")
def cards(request: Request, refs: str = "", kind: str = "", start: int = 0):
    """The next blocks of the list, as their pages stand now."""
    root = _root(request)
    rows = [r for r in _rows(request, _refs(request, refs)) if not kind or kind in r["kinds"]]
    known = english_words.rows(root)
    return templates.TemplateResponse(request, "translation/cards.html", {
        "cards": [_card(root, r["at"], known) for r in rows[start:start + SOME]],
        "base": base_of(request, "english"), "reading": screen(request, "review")})


def _card(root: Path, at: str, known: dict) -> dict:
    from .. import editorial
    from ..marks import stem
    ref, u = english.of_handle(root, at)
    stored = translation.load(root, ref).get("units") or []
    got = next((x for x in stored if x["src"] == u["src"]), None)
    was = None if got else english.before(stored, translation.units(root, ref), u["src"])
    en = (got or was or {"en": ""})["en"]
    # As the English wants them: the source's own case ending is not copied.
    cut = [stem(f, root) for f in u["native"] if not translation.in_plain_letters(f, root)]
    return {"at": at, "ref": ref, "src": u["src"], "kind": u["kind"], "source": u["text"],
            "native": [f if f in en else translation.plain(f, root) or f for f in cut],
            "mentions": u["mentions"], "got": got,
            "en": en, "before": was,
            "words": english_words.of_text(root, [u["text"]], known),
            "notes": editorial.of_page(root, ref).get(u["src"], [])}


@router.get("/strip/{at}")
def strip(request: Request, at: str):
    """The scan of the lines a block is printed on."""
    from ..lines import strip as cut
    from ..readings import text_source
    root = _root(request)
    try:
        ref, u = english.of_handle(root, at)
    except ValueError as e:
        raise HTTPException(404, str(e)) from None
    path = text_source(ref, root)[0]
    ends = english.lines_of(root, ref, u) if path.exists() else None
    img = cut(path, ref, root, *ends) if ends else None
    if img is None:
        raise HTTPException(404, f"{at}: its lines are not on the page")
    out = io.BytesIO()
    img.save(out, "png")
    return Response(out.getvalue(), media_type="image/png")


class Save(BaseModel):
    ref: str
    #: The block by its source, never its number: the page may have changed under the screen.
    src: str
    #: Its English, or nothing where it is right as it stands.
    en: str | None = None
    #: What was noted of it for whoever comes after is dealt with.
    settled: bool = False


@router.post("/save")
@fetched
def save(request: Request, body: Save):
    root = _root(request)
    got = english.put(root, body.ref, [english.Change(
        body.src, body.en, keep_note=not body.settled)], "ed", "hand", commit=True)
    now = next((u for u in translation.load(root, body.ref).get("units") or []
                if u["src"] == body.src), None)
    if got["filed"]:
        print(f"{body.ref} {body.src}: " + ("saved" if body.en is not None else "read over"))
    return {"errors": got["errors"].get(body.src, []), "en": now and now["en"]}


class Note(BaseModel):
    ref: str
    src: str
    #: The English it follows; the block's end, where blank.
    after: str = ""
    text: str


@router.post("/note")
@fetched
def note(request: Request, body: Note):
    """The editor's own note, a row of the rulings and no part of the English."""
    from .. import editorial
    try:
        editorial.add(_root(request), body.ref, body.src, body.after, body.text, "ed", True)
    except ValueError as e:
        return {"errors": [str(e)]}
    return {"errors": []}


register(Editor(name="english", port=8736, home="/blocks", router=router))
