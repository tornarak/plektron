"""Routes for the leaf editor, `harness leaf edit`. What it shows and saves is
`harness/leaves_ui.py`'s."""
from __future__ import annotations

import io
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import leaves as L
from .. import leaves_ui as ui
from .. import zones_config as zc
from ..paths import all_scans, scan_for
from ..refs import norm_ref
from . import Editor, base_of, register, templates
from .errors import fetched
from .files import send_file

router = APIRouter()
#: Every kind and its key, the zone editor's letters and `t`.
KINDS = [{"kind": k, "key": k[0]} for k in L.KINDS]


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _queue(request: Request) -> list[str]:
    s = request.app.state.sessions.get("leaf")
    return list(s.get("queue") or all_scans(_root(request)))


def _ref(request: Request, raw: str) -> str:
    try:
        ref = norm_ref(raw)
    except ValueError:
        raise HTTPException(404, f"{raw!r} is not a PP-NNN ref") from None
    if ref not in _queue(request):
        raise HTTPException(404, f"{ref} is not in this session")
    return ref


@router.get("/")
def sheet(request: Request):
    return templates.TemplateResponse(request, "leaf/sheet.html", {
        "rows": ui.standing(_queue(request), _root(request)), "base": base_of(request, "leaf"),
        "kinds": KINDS})


def _asked(refs: list[str], root: Path) -> dict[str, int]:
    return {r: len(q) for r in refs if (q := L.asked(r, root))}


@router.get("/asked")
@fetched
def asked(request: Request):
    """How many questions each leaf still has, apart from the sheet, which opens at once."""
    return _asked(_queue(request), _root(request))


@router.get("/thumb/{ref}.png")
def thumb(request: Request, ref: str):
    from PIL import Image
    p = scan_for(_ref(request, ref), _root(request))
    try:
        etag = f'"{p.stat().st_mtime_ns:x}"'
    except OSError:
        raise HTTPException(404, f"no scan of {ref}") from None
    keep = {"etag": etag, "cache-control": "no-cache"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=keep)
    with Image.open(p) as im:
        im = im.convert("L" if im.mode in ("1", "L") else "RGB")
        im.thumbnail((300, 430), Image.Resampling.BOX)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png", headers=keep)


@router.get("/scan/{ref}.png")
def scan(request: Request, ref: str):
    return send_file(request, scan_for(_ref(request, ref), _root(request)),
                     missing=f"no scan of {ref}")


@router.get("/page/{ref}")
def page(request: Request, ref: str):
    ref, root = _ref(request, ref), _root(request)
    try:
        st = ui.state(ref, root)
    except OSError:
        raise HTTPException(404, f"no scan of {ref}") from None
    cfg = zc.load_config(root)
    return templates.TemplateResponse(request, "leaf/page.html", {
        "st": st | ui.after(ref, _queue(request), root) | {"base": base_of(request, "leaf")},
        "cfg": {"figures": cfg.get("figures") or {}, "actions": cfg.get("actions") or {},
                "kinds": KINDS},
        "kinds": KINDS, "types": zc.fig_types(cfg)})


class Kinds(BaseModel):
    refs: list[str]
    kind: str
    sure: bool = False


@router.post("/kind")
@fetched
def kinds(request: Request, body: Kinds):
    root, refs = _root(request), [_ref(request, r) for r in body.refs]
    if body.kind not in L.KINDS:
        raise HTTPException(400, f"{body.kind!r} is no kind of leaf")
    if not body.sure and (said := L.contradicted(refs, body.kind, root)):
        return {"ask": f"{said}. Mark {'it' if len(refs) == 1 else f'all {len(refs)}'} "
                       f"{body.kind} all the same? Nothing is marked yet."}
    lost = [r for r in L.answer_kind(refs, body.kind, root) if r["dropped"]]
    if lost and not body.sure:
        return {"ask": f"{', '.join(r['ref'] for r in lost)}: {sum(r['dropped'] for r in lost)} "
                       f"zones, and a leaf that is not text holds none. Call them {body.kind} "
                       "and clear the zones?"}
    L.answer_kind(refs, body.kind, root, commit=True)
    print(f"{body.kind}: {' '.join(refs)}")
    return {"rows": ui.standing(refs, root), "asked": _asked(refs, root)}


class Box(BaseModel):
    id: str = ""
    label: str
    x0: int
    y0: int
    x1: int
    y1: int
    lines: list[str] = Field(default_factory=list)
    turn: int | None = None


class Number(BaseModel):
    n: str
    printed: bool = True


class Dismissed(BaseModel):
    picture: bool
    box: list[int]


class Save(BaseModel):
    """Every field as `static/js/leaf.js` posts it."""
    ref: str
    mark: str
    kind: str
    whole: bool = False
    figs: list[Box] = Field(default_factory=list)
    right: list[str] = Field(default_factory=list)
    dismissed: list[Dismissed] = Field(default_factory=list)
    notes: bool = False
    fig_exempt: dict[str, str] = Field(default_factory=dict)
    folio: Number | None = None
    sure: bool = False


@router.post("/save")
@fetched
def save(request: Request, body: Save):
    _ref(request, body.ref)
    try:
        res = ui.save(body.model_dump(), _root(request))
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    if "ask" not in res:
        print(f"{res['ref']}: " + ("done" if body.whole else "saved")
              + (f"; read before with other pictures painted out: {res['stale']}"
                 if res["stale"] else ""))
    return res


register(Editor(name="leaf", port=8733, home="/", router=router))
