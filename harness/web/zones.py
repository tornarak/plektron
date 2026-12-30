"""Routes for the page-segmentation editor, `harness zones edit`.

Routing only: the geometry, the stores and the writes are in `harness/zones_ui.py`.
"""
from __future__ import annotations

import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .. import zones as zn
from .. import zones_config as zc
from .. import zones_hand as hand
from .. import zones_ui as ui
from ..refs import norm_ref
from . import Editor, base_of, register, templates
from .errors import fetched
from .files import send_file

PORT = 8732
router = APIRouter()

# The resident segmenter, kept between calls because loading it costs ~5 s. The lock
# stops two concurrent `/predict` posts from both finding the slot empty and putting two
# copies on the GPU.
_SEGMENTER: list = [None]
_SEG_LOCK = threading.Lock()


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _session(request: Request) -> dict:
    return request.app.state.sessions.get("zones")


def _cfg(request: Request) -> dict:
    return zc.load_config(_root(request))


def _ref(raw: str) -> str:
    try:
        return norm_ref(raw)
    except ValueError:
        raise HTTPException(404, f"{raw!r} is not a PP-NNN ref") from None


@router.get("/")
def page(request: Request, ref: str = "", nudge: int = 0,
         store: str | None = None, pin: str | None = None):
    s = _session(request)
    ctx = ui.page_context(_ref(ref or s.get("start", "")), _root(request),
                          _cfg(request), nudge,
                          s.get("itinerary") or [], s.get("itinerary_name") or "",
                          store, base=base_of(request, "zones"), pin=pin)
    return templates.TemplateResponse(request, "zones/page.html", ctx)


@router.get("/list")
def worklist(request: Request, ref: str = "", scope: str = "stores"):
    s = _session(request)
    ctx = ui.list_context(_root(request), _cfg(request),
                          s.get("itinerary"), s.get("itinerary_name") or "",
                          ref, scope, base=base_of(request, "zones"))
    return templates.TemplateResponse(request, "zones/list.html", ctx)


@router.get("/ink")
@fetched
def ink(request: Request, ref: str = ""):
    """One page's uncovered-ink verdict. `fetched`, since the list parses the body as
    JSON, so a failure has to arrive as JSON."""
    return ui.ink_state(_ref(ref), _root(request), _cfg(request))


@router.get("/page/{ref}.png")
def scan(request: Request, ref: str):
    return send_file(request, zn.scan_for(_ref(ref), _root(request)),
                     missing="scans/ is derived and not in git")


class Save(BaseModel):
    """One sitting's output, named as the editor sends it.

    **Every field must match what `static/js/zones.js` posts**, by name and type. Pydantic
    drops unknown fields silently, so a misnamed one is a save that appears to work and
    discards that part of the page.

    **`figs` must default to `None`.** `save_payload` takes the *presence* of the key to
    mean the figure track was touched. Without it the figure store is not rewritten, whose
    mtimes `views build w-figs-blotted` keys its rasters off; and on a page with no figure the store
    refuses an empty list, which would block the save. `exclude_unset=True` at the call
    site is the other half.
    """

    ref: str
    zones: list[dict] = []
    split: str = ""
    exempt: list[str] = []
    nudge: int = 0
    ink_exempt: list[dict] = []
    #: The store the page was shown from: saving off `llm` takes its line edits too.
    shown: str = ""
    # --- the figure track, sent only when it was edited ----------------------
    figs: list[dict] | None = None
    fig_ids: str = ""
    # `{rule_id: the ruling}`, per `figures.load_rule_exempt`. That store also loads a
    # bare list; nothing sends one.
    fig_exempt: dict[str, str] = {}


class Line(BaseModel):
    """One line put right (`zones_hand.line_edit`); each op reads its own fields."""

    ref: str
    op: str
    key: str
    shown: str = ""
    line: int | None = None
    lines: list[int] = []
    at: int | None = None
    side: str = ""
    anchor: int | None = None
    x0: int | None = None
    y0: int | None = None
    x1: int | None = None
    y1: int | None = None
    x: int | None = None
    y: int | None = None
    note: str = ""


class Answer(BaseModel):
    ref: str
    zones: list[dict] = []
    line: int | None = None
    notes: bool = False


class Settle(BaseModel):
    name: str
    label: str = ""
    rule: str = ""
    commit: bool = False


class Predict(BaseModel):
    ref: str
    force: bool = False
    single: bool = False


class Delete(BaseModel):
    ref: str


@router.post("/save")
@fetched
def save(request: Request, body: Save):
    # `exclude_unset`, so a field the client did not send does not arrive as a default that
    # means something else (`Save`, on `figs`).
    res = ui.save_payload(body.model_dump(exclude_unset=True),
                          _root(request), _cfg(request))
    note = f" · {len(res['errors'])} error(s)" if res["errors"] else ""
    print(f"saved {res['path']}: {res['zones']} zones "
          f"[{res['labels'] or 'none'}] {res['split']}{note}")
    return res


@router.post("/line")
@fetched
def line(request: Request, body: Line):
    return hand.line_edit(_ref(body.ref), body.model_dump(exclude_unset=True),
                          _root(request), _cfg(request))


@router.post("/answer")
@fetched
def answer(request: Request, body: Answer):
    return hand.answer(_ref(body.ref), body.model_dump(), _root(request))


@router.post("/settle")
@fetched
def settle(request: Request, body: Settle):
    return hand.settle(body.model_dump(), _root(request))


@router.post("/predict")
@fetched
def predict(request: Request, body: Predict):
    """One page per call, the model resident between them; the client drives the loop so
    it can show progress."""
    root = _root(request)
    r = _ref(body.ref)
    # The rule the CLI sweep uses, so the two cannot disagree about what they leave
    # alone.
    why = zn.predict_skip(r, root, body.force, single=body.single)
    if why:
        return {"ref": r, "skipped": why}
    with _SEG_LOCK:
        if _SEGMENTER[0] is None:
            _SEGMENTER[0] = zn.load_segmenter(zn.DEFAULT_MODEL, root)
    net, sha = _SEGMENTER[0]
    res = zn.predict_dp(r, root, net=net, sha=sha,
                        model_path=zn.DEFAULT_MODEL, cfg=_cfg(request))
    print(f"segmented {res['ref']}: {res['zones']} zones -> mz/zones/")
    return res


@router.post("/delete")
@fetched
def delete(request: Request, body: Delete):
    """The only route that removes keyed work. Confirmed on the page and
    journalled here; `.prev` keeps it one deep either way."""
    res = zn.delete_zones(body.ref, _root(request), commit=True)
    print(f"deleted {res['path']}: was {res['zones']} zones "
          f"[{res['split'] or 'unmarked'}]")
    return res


@router.post("/done")
@fetched
def done(request: Request):
    from .shell import end_sitting
    end_sitting(request, "zones")
    return {}


register(Editor(name="zones", port=PORT, home="/", router=router))
