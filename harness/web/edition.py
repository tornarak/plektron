"""Routes for the reading view, `harness edition serve`.

The judgement is `harness/edition_ui.py`'s: what a gloss's little markup means, what an
imputed pronunciation is allowed to claim, which fields of a record must reach the page,
and the two guarded writes. Here are the routing and the shape of each response; the
markup is the templates'.

Jinja autoescapes. Mark `| safe` only a renderer's output that escapes its own inputs,
such as `tei_html`'s page HTML and `edition_ui.gloss_html`'s markup.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from html import escape
from itertools import groupby
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from lxml import html as LH
from pydantic import BaseModel

from .. import (
    addresses,
    apparatus,
    chapters,
    entities,
    geo,
    intertext,
    ipa,
    langs,
    layout,
    lookup,
    pictures,
    speech,
    targets,
    tei_html,
)

# `annots`, since `from __future__ import annotations` already binds that name.
from .. import annotations as annots
from .. import edition_ui as ui
from .. import figures as F
from .. import informants as informants_store
from ..entities import (
    DISAMBIG,
    ENTITY_CLASSES,
    UNWRITTEN,
    alias_index,
    card_members,
    disambiguations,
    split_id,
)
from ..folios import key as folio_key
from ..refs import norm_ref, parse_ref
from ..state import MILESTONE_UNITS, load_toc, toc_containing
from ..validate import CORPUS_HEADER
from . import Editor, iiif, issues, mapshots, omnibar, register, screen, stores, templates
from . import meta as M
from .cache import frozen
from .errors import fetched
from .files import send_file

router = APIRouter()


def _root(request: Request) -> Path:
    return Path(request.app.state.root)


def _base(request: Request) -> str:
    """Where this app mounted the reading view. The shared server never says, and
    mounts it at `ui.BASE`; `site_app` mounts it wherever a static build asks."""
    return getattr(request.app.state, "base", ui.BASE)


def _assets(request: Request) -> str:
    """Where the static files are served from, by the same rule as `_base`."""
    return getattr(request.app.state, "assets", ui.ASSETS)


def _static(request: Request) -> bool:
    """Whether this app is rendering a static build. A page then leaves out what only a
    live server answers: search, and the editor's writes."""
    return bool(getattr(request.app.state, "static", False))


def _partial(request: Request) -> bool:
    """Whether the card was asked for bare, as the stack and a preview want it.

    **A path, not a query**: a static host serves a file by its path and ignores the
    query. A prefix, not a suffix: every card's own segment is `:path` and would swallow
    a trailing `/partial`. FastAPI puts the router's own route, unprefixed, in the scope;
    the mount is stripped in case a version hands over the included copy instead.
    """
    path = request.scope["route"].path
    return path.removeprefix(_base(request)).startswith("/partial/")


def _listing(request: Request) -> list[str]:
    """The collapsed listing, a run standing as its first leaf. A sweep over the text
    wants `_leaves`, or it misses the inside of every chapter."""
    return stores.in_reading_order(_root(request))


def _leaves(request: Request) -> list[str]:
    """Every leaf of text this sitting can show."""
    return stores.text_leaves(_root(request))


def _ident(raw: str) -> str:
    try:
        split_id(raw)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return raw


def _lightbox(ref: str, root: Path, base: str) -> dict:
    """What a link needs to open this leaf in the lightbox, as `exempt.html` shows
    it: the editor's leaf where there is one, as its two layers where they are
    built, else the scan. `url` is the leaf's page, for a reader with no script."""
    master, layers = _leaf_urls(ref, root, base)
    full = master or f"{base}/page/{ref}.png"
    name = stores.page_names_of(root)[ref]
    return {"url": base + name.url, "full": full,
            "src": layers["lines"] if layers else full,
            "under": layers["colour"] if layers else "",
            "caption": name.said}


def _bars_map(root: Path, base: str) -> dict | None:
    """The bar's link to the book's map, or None. **Every page has it, so it asks nothing a
    page would not**: where the leaf is shown is its run's to say, and what it is called is
    the bar's own word."""
    ref = next(iter(tei_html._sorted_refs(
        [r for r, k in stores.leaf_kinds(root).items() if k == "map"])), None)
    if ref is None:
        return None
    master, layers = _leaf_urls(ref, root, base)
    full, run = master or f"{base}/page/{ref}.png", stores.run_for(root, ref)
    at = f"{apparatus.run_url(run)}#{apparatus.anchor('leaf', ref)}" if run else f"/page/{ref}"
    return {"url": base + at, "full": full, "src": layers["lines"] if layers else full,
            "under": layers["colour"] if layers else "", "caption": "Map"}


def _ctx(request: Request, **kw) -> dict:
    """The keys `edition/base.html` needs on every page.

    `state` carries the mount prefixes to the scripts, which are cached static files. A
    route's own `state` is merged over it.
    """
    base, assets = _base(request), _assets(request)
    root = _root(request)
    work = stores.work(root)
    # `meta` is a route's say about its own head, `meta.head`'s keywords; a route that
    # says nothing is described as the work.
    m = dict(kw.pop("meta", None) or {})
    m.setdefault("title", work["title"])
    nav = {"up": f"{base}/"}
    for rel in ("prev", "next"):
        if kw.get(rel):
            nav[rel] = base + kw[rel]["url"]
    m.setdefault("links", nav)
    out = {"base": base, "assets": assets, "here": "", "static": _static(request),
           "lang": layout.lang(root),
           "meta": M.head(root, work, m.pop("path", request.url.path), base, **m),
           # The header links two runs by id, where the tree declares them.
           "run_ids": {r.get("id") for r in stores.runs(_root(request))},
           # The book's own map, for the bar: the first leaf a human ruled one.
           "map_leaf": _bars_map(root, base),
           "work": work,
           # The tellers' page, on a text whose items name them.
           "has_tellers": (Path(root) / informants_store.PATH).exists(),
           # The translation's authors, for the disclaimer; None where none.
           "translators": stores.translators(root),
           # The landing page above this text, on a site that has one.
           "home": getattr(request.app.state, "home", None),
           # The list of the other books, for the omnibar, where a server has them (`shelf`).
           "books": getattr(request.app.state, "books", None),
           **kw}
    out["state"] = {"base": base, "assets": assets, "static": _static(request),
                    **(kw.get("state") or {})}
    return out


# ------------------------------------------------------------------ the text


def _run_level(tree: list[dict], root: Path) -> list[dict]:
    """The outline's divisions at the level a text's runs are cut at.

    *The Chukchee*'s runs are its chapters, the ToC's top level, and the tree is returned
    as it is. The 1900 *Materials* runs its numbered texts, one level down, and a Section
    there is a heading and no destination (the editor, 2026-12-01). So a division above
    the run level stands as a heading alone (`heading_only`), and its sections follow it
    as divisions of their own.
    """
    depth = chapters.level(root)
    if depth <= chapters.LEVEL:
        return tree
    out: list[dict] = []

    def walk(nodes: list[dict]) -> None:
        for n in nodes:
            if n["children"] and n["depth"] < depth:
                out.append({**n, "children": [], "heading_only": True})
                walk(n["children"])
            else:
                out.append(n)

    walk(tree)
    return out


def _outline(request: Request) -> list[dict]:
    """The listing as the book's own outline: the printed Contents, in the
    binding's order, with every leaf outside a chapter standing between them.

    The scan order (the binding's) and the Contents' order agree
    wherever a division can be *placed*, and a division is placed only by a witness:

        a run that declares it     `toc_id` on a chapter run is the milestone that
                                   opens it; on a declared run it is the editor's
                                   own word in `edition/runs.json`
        a milestone                where no run does, the one leaf the text opens
                                   the heading on
        the folio index            where neither, the leaf that prints the entry's
                                   `page_start`, and only if this view serves it

    A division nothing places is **listed where the Contents puts it**, just before the
    next division that is placed, and marked as unlocated. Never give it the nearest
    chapter's leaf: that is a guess that looks like knowledge.

    One row per listing entry, each saying what it is:

        part    a change of part, off the ref alone
        run     a run's head leaf, carrying the division(s) it is and their
                sections; or an apparatus run with no entry of its own
        leaf    a leaf a human ruled not text — plate, map, or a blank or cover
                with a division on it
        covers  the covers in a row with no division on any of them
        page    pages served alone, with any division the folio index opens here
        toc     a division nothing places

    **A blank with no division has no row**, and prev/next skip it. It answers at its own
    address, which the build writes (`build._doors`).

    **A page with no division of its own joins the division before it**, by
    `chapters.py`'s arithmetic and under its rule: the leaf must be the next one
    after that row's last, and the next Contents entry must be placed or absent,
    because an unplaced one might open on this very leaf and nothing is derived
    past a gap.

    A chapter counts how much of its text can be shown, where a leaf of it has no
    generated page yet. A leaf that is not text is never counted.
    """
    root, base = _root(request), _base(request)
    refs = _listing(request)
    listed = set(refs)
    generated = set(stores.readable(root))
    exempt = set(stores.exempt(root))
    every = stores.runs(root)
    heads_of = {ui.norm_ref(r["refs"][0]): r for r in every if r.get("refs")}
    kinds = stores.leaf_kinds(root)
    served = stores.served_folios(root)
    folios, called = stores.folio_by_ref(root), stores.page_names_of(root)
    tree = _run_level(_toc_tree(load_toc(root), root, served, base), root)
    by_toc = {r["toc_id"]: r for r in every if r.get("toc_id") and r.get("refs")}

    def _stands_for(ref: str) -> str:
        """The listing entry a leaf is under: the head of the run it opens, or of the one it
        is in, else itself."""
        if ref in heads_of:
            return ref
        run = apparatus.run_for(ref, root, among=every)
        return ui.norm_ref(run["refs"][0]) if run else ref

    opened = stores.heads(root)
    at: dict[str, str] = {}
    for node in tree:
        if not node.get("id"):
            continue
        run = by_toc.get(node["id"])
        if run is not None:
            at[node["id"]] = ui.norm_ref(run["refs"][0])
            continue
        # A heading the text opens exactly once is placed on that leaf, then the folio
        # index, strongest witness first as it orders them. The first witness this
        # listing carries wins, and none means unplaced.
        occ = opened.get(node["id"]) or []
        leaves = ([occ[0]["ref"]] if len(occ) == 1 else []) + [
            w["ref"] for w in served.get(apparatus._as_folio(node.get("page_start"))) or []]
        for leaf in leaves:
            rep = _stands_for(ui.norm_ref(leaf))
            if rep in listed:
                at[node["id"]] = rep
                break
    placed_at: dict[str, list[dict]] = {}
    for node in tree:
        if node.get("id") in at:
            placed_at.setdefault(at[node["id"]], []).append(node)

    def _transcribed(text: list[str]) -> str:
        n = sum(1 for r in text if r in generated)
        return "" if n == len(text) else f"{n} of {len(text)} transcribed"

    def _status(run: dict) -> str:
        text = [ui.norm_ref(r) for r in run["refs"]
                if ui.norm_ref(r) not in exempt]
        return _transcribed(text) if run.get("kind") == chapters.KIND and text else ""

    # `at` as well: `in_reading_order` leaves out a chapter with no generated page, and the
    # outline still lists it. Its run renders, every leaf a gap that says why.
    walk = tei_html._sorted_refs([*refs, *at.values()])
    rows: list[dict] = []
    part = None
    # The front matter is the whole book's: the first part begins with its first chapter.
    begins = next((r for r in walk if any(n.get("level") for n in placed_at.get(r, []))),
                  walk[0] if walk else "")
    k = 0           # the next top-level division not yet emitted, in ToC order
    # A text bound in one volume (the 1900 *Materials*) gets no part heading.
    several = len({parse_ref(r)[0] for r in walk}) > 1
    for ref in walk:
        p = parse_ref(ref)[0]
        if p != part and several and (part is not None or ref == begins):
            rows.append({"kind": "part", "said": chapters.part_said(root, p)})
            part = p
        here = placed_at.get(ref, [])
        if here:
            # The unplaced divisions the Contents puts before the last one that lands
            # here go out first, including one between two that share this leaf.
            last = tree.index(here[-1])
            while k <= last:
                node = tree[k]
                k += 1
                if node.get("id") not in at:
                    rows.append({"kind": "toc", "nodes": [node]})
        run = heads_of.get(ref)
        own = [n for n in here if n.get("id") in by_toc]
        if run is not None and len(own) > 1:
            # **Several texts open on one leaf** (`157—161`, the fables on 1-458): each is
            # a row of its own and links to its own run.
            rest = [n for n in here if n not in own]
            for i, n in enumerate(own):
                r = by_toc[n["id"]]
                rows.append({"kind": "run", "ref": ref, "run": r,
                             "nodes": ([*rest, n] if i == 0 else [n]),
                             "folio": folios.get(ref),
                             "url": base + apparatus.run_url(r), "status": _status(r)})
        elif run is not None:
            rows.append({"kind": "run", "ref": ref, "run": run, "nodes": here,
                         "folio": folios.get(ref),
                         "url": base + apparatus.run_url(run), "status": _status(run)})
        elif ref in kinds:
            kind, url = kinds[ref], base + called[ref].url
            # A leaf of apparatus in a run never comes here: this one is in none.
            if kind in ("blank", "apparatus") and not here:
                continue
            thumb = f"{base}/thumb/{ref}.jpg" if kind in ui.THUMBS else ""
            shown = _lightbox(ref, root, base) if thumb else None
            if kind == "cover" and not here:
                # **A division's title page comes after its heading** (`Отдѣлъ II.`,
                # 1-213), so the headings due at the next text leaf go out before the
                # cover. Front matter claims none: the book's title leaves are the
                # book's, not its Introduction's.
                nxt = next((r for r in walk[walk.index(ref) + 1:]
                            if kinds.get(r) not in ("cover", "blank", "apparatus")), None)
                due = placed_at.get(nxt or "", [])
                if due:
                    last = tree.index(due[-1])
                    while (k <= last and tree[k].get("id") not in at
                           and (tree[k].get("level") or 0) >= 1):
                        rows.append({"kind": "toc", "nodes": [tree[k]]})
                        k += 1
                if not rows or rows[-1]["kind"] != "covers":
                    rows.append({"kind": "covers", "leaves": []})
                rows[-1]["leaves"].append({"ref": ref, "url": url, "thumb": thumb,
                                           "lightbox": shown})
                continue
            rows.append({"kind": "leaf", "ref": ref, "leaf_kind": kind,
                         "folio": folios.get(ref),
                         "nodes": here, "url": url, "thumb": thumb,
                         "lightbox": shown})
        else:
            leaf = {"ref": ref, "url": base + called[ref].url, "folio": folios.get(ref)}
            # No part heading opens a one-part text's outline, so a first page can
            # find no row before it.
            prev = rows[-1] if rows else {"kind": None}
            if (not here and prev["kind"] == "page" and prev["nodes"]
                    and parse_ref(prev["leaves"][-1]["ref"])[1] + 1 == parse_ref(ref)[1]
                    and (k >= len(tree) or tree[k].get("id") in at)):
                prev["leaves"].append(leaf)
                prev["status"] = _transcribed([x["ref"] for x in prev["leaves"]])
                continue
            rows.append({"kind": "page", "leaves": [leaf], "nodes": here,
                         "url": leaf["url"], "status": ""})
    while k < len(tree):
        node = tree[k]
        k += 1
        if node.get("id") not in at:
            rows.append({"kind": "toc", "nodes": [node]})
    return rows


@router.get("/")
def index(request: Request):
    root = _root(request)
    refs = _listing(request)
    generated = stores.readable(root)
    # Pages, not `refs`, which is the listing: a chapter is one entry there.
    here = f"{len(generated)} page{'' if len(generated) == 1 else 's'}"
    work = stores.work(root)
    by = ", ".join(x for x in (work["author"], work["date"]) if x)
    desc = (f"{work['title']}{f' ({by})' if by else ''}"
            f"{f': {work['subtitle']}' if work['subtitle'] else ''}. {here}.")
    from ..epub import make, package
    text = bool(generated) and (root / CORPUS_HEADER).exists()
    cover = declared(root, _base(request))
    return templates.TemplateResponse(
        request,
        "edition/index.html",
        _ctx(request, refs=refs, here=here,
             rows=_outline(request), cover=cover,
             tei=f"{_base(request)}/{layout.stem(root)}.xml" if text else "",
             iiif=f"{_base(request)}/{iiif.NAME}" if iiif.offered(root) else "",
             # No link where the file could not be checked, and so could not be made.
             epubs=([(f"{_base(request)}/{make.file_name(root, t)}", _epub_name(t))
                     for t in make.texts(root)]
                    if text and layout.epub(root) and package.checker() else []),
             meta={"title": work["title"], "kind": "book", "description": desc,
                   "image": preview(root)}),
    )


@router.get("/{name}.xml")
def tei_book(request: Request, name: str):
    """The whole book as one TEI file, under the text's own name."""
    root = _root(request)
    if name != layout.stem(root) or not (root / CORPUS_HEADER).exists():
        raise HTTPException(404, f"no {name}.xml: this text is {layout.stem(root)}")
    try:
        body = stores.tei_book(root)
    except ValueError as e:
        raise HTTPException(500, str(e)) from None
    return Response(body, media_type="application/xml", headers={
        "Content-Disposition": f'attachment; filename="{name}.xml"'})


@router.get("/manifest.json")
def iiif_manifest(request: Request):
    """The scans as a IIIF manifest, where the text is published."""
    root = _root(request)
    if not iiif.offered(root):
        raise HTTPException(404, "no manifest: this text is not published, so it has no "
                                 "address for one to state")
    return Response(json.dumps(iiif.manifest(root), ensure_ascii=False, separators=(",", ":")),
                    media_type="application/json")


def _epub_name(text: str) -> str:
    """What a reader is told is in an EPUB: `in English`, `in Russian, with the English`."""
    own, _, beside = text.partition("-")
    return ((f" in {langs.name(own)}" if own else "")
            + (f", with the {langs.name(beside)}" if beside else ""))


@router.get("/{name}.epub")
def epub(request: Request, name: str):
    """The whole book as an EPUB, where the text offers one."""
    root = _root(request)
    from ..epub import make
    have = {make.file_name(root, t): t for t in make.texts(root)}
    if (f"{name}.epub" not in have or not layout.epub(root)
            or not (root / CORPUS_HEADER).exists()):
        raise HTTPException(404, f"no {name}.epub here")
    try:
        body = stores.epub(root, have[f"{name}.epub"])
    except ValueError as e:
        raise HTTPException(500, str(e)) from None
    return Response(body, media_type="application/epub+zip", headers={
        "Content-Disposition": f'attachment; filename="{name}.epub"'})


@router.get("/page/{ref}.png")
def raster(request: Request, ref: str):
    if not ui.REF_OK.match(ref):
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref")
    return send_file(
        request,
        ui.scan_for(ref, _root(request)),
        missing=f"no raster for {ref} — scans/ is derived and not " "in git",
    )


@router.get("/thumb/{ref}.jpg")
def thumb(request: Request, ref: str):
    """A cover or the map, small, for the index: the editor's leaf where there is one,
    else the scan. An SVG master has no raster to shrink, so its scan stands in."""
    if not ui.REF_OK.match(ref):
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref")
    root = _root(request)
    kind = stores.leaf_kinds(root).get(ref)
    if kind not in ui.THUMBS:
        raise HTTPException(404, f"{ref} is not a leaf kind the index shows small: "
                                 f"{', '.join(sorted(ui.THUMBS))}")
    master, _rank = ui.leaf_source(ref, root)
    path = master if master is not None and master.suffix != ".svg" else ui.scan_for(ref, root)
    try:
        data = ui.leaf_thumb(path, ui.THUMBS[kind])
    except OSError:
        raise HTTPException(404, f"no raster for {ref} — scans/ is derived and "
                                 "not in git") from None
    return Response(data, media_type="image/jpeg")


#: The text's declared image (`layout.image`), at the widths a page asks for: the
#: landing's card and the index head at twice what the sheet displays, and the
#: width a link preview (Open Graph) prefers.
COVER_WIDTHS = (640, 1200)


def _hung(root: Path, toc_id: str = "") -> dict | None:
    """The text's picture, or with `toc_id` that chapter's own and only its own, so a URL
    for a chapter's picture never serves a different one. Falling back is `preview`'s."""
    return pictures.chapters(root).get(toc_id) if toc_id else layout.image(root)


def declared(root: Path, base: str, toc_id: str = "") -> dict | None:
    """`_hung`'s, as the `picture` macro prints it, or None where none is declared.
    Nothing infers one."""
    if not (rec := _hung(root, toc_id)):
        return None
    return pictures.at(pictures.resolve(rec, stores.picture_ledger(root)), root,
                       f"{base}/{addresses.cover(toc_id)}", COVER_WIDTHS, base)


def preview(root: Path, toc_id: str = "") -> dict | None:
    """A view's link-preview picture for `meta.head`: the chapter's, else the text's."""
    for tid in ((toc_id, "") if toc_id else ("",)):
        if pic := declared(root, "", tid):
            return {"src": pic["full"], "alt": pic["alt"] or pic["caption"]}
    return None


def _served(root: Path, rec: dict | None, width: int, widths: tuple[int, ...],
            whose: str) -> Response:
    """The picture a record names, scaled as a leaf's thumbnail is. **The path comes from
    the record, never from the request**, so only a declared file is reachable."""
    path = pictures.source_path(rec["image"], root) if rec else None
    if width not in widths or path is None:
        raise HTTPException(404, f"{whose} has no picture served here at {width}")
    try:
        data = ui.leaf_thumb(path, width)
    except OSError:
        raise HTTPException(404, f"{path}, which {whose} names, is not there. A figure's "
                                 "crop is `harness views build fig-crops`'") from None
    return Response(data, media_type="image/jpeg")


@router.get("/cover-{width}.jpg")
def cover(request: Request, width: int):
    root = _root(request)
    return _served(root, _hung(root), width, COVER_WIDTHS, f"{root.name}'s project.json")


@router.get("/cover/{name}.jpg")
def chapter_cover(request: Request, name: str):
    """At `addresses.cover`'s address, whose toc id is lowercased. Folded back
    through the ids that declare a picture (`pictures.chapters`), refusing two that
    fold together rather than picking one."""
    lowered, _, width = name.rpartition("-")
    if not lowered or not width.isdigit():
        raise HTTPException(404, f"{name!r} is not TOC-ID-WIDTH")
    root = _root(request)
    ids = [t for t in pictures.chapters(root) if t.lower() == lowered]
    if len(ids) > 1:
        raise HTTPException(500, f"toc ids {ids} fold to one cover address")
    if not ids:
        raise HTTPException(404, f"no image declared for a toc id folding to {lowered!r}"
                                 f" in {pictures.CHAPTER_IMAGES}")
    return _served(root, _hung(root, ids[0]), int(width), COVER_WIDTHS, ids[0])


def _picture(root: Path, rec: dict, base: str = ui.BASE) -> dict | None:
    """An entry's picture as its card prints it (`pictures`)."""
    return pictures.at(pictures.resolve(rec, stores.picture_ledger(root)), root,
                       f"{base}/{addresses.entity(rec['id'])}/image",
                       ui.ENTITY_IMAGE_WIDTHS, base)


@router.get("/entity/{cls}/{slug}/image-{width}.jpg")
def entity_image(request: Request, cls: str, slug: str, width: int):
    """An entry's own picture, where it is one served from here."""
    root, ident = _root(request), f"{cls}:{slug}"
    return _served(root, stores.load(root).get(ident), width, ui.ENTITY_IMAGE_WIDTHS, ident)


@router.get("/annotation/{cls}/{slug}/image-{width}.jpg")
def annotation_image(request: Request, cls: str, slug: str, width: int):
    """An annotation's own picture. Served whatever its status, as its page is."""
    root, ident = _root(request), f"{cls}:{slug}"
    return _served(root, stores.annotations(root).get(ident), width,
                   ui.ANNOTATION_IMAGE_WIDTHS, ident)


def _entity_preview(root: Path, rec: dict | None) -> dict | None:
    """An entity card's picture: its map, where the atlas draws it — the card the
    atlas pane opens onto — else its own picture, else none. Never the text's."""
    if rec is None:
        return None
    if got := map_preview(root, rec["id"]):
        return got
    pic = _picture(root, rec, "")
    return {"src": pic["full"], "alt": pic["alt"] or rec["canonical"]} if pic else None


def map_preview(root: Path, ident: str) -> dict | None:
    """An entity's map as its link-preview picture, where the atlas draws one. None
    as well where Node is missing: no picture states nothing false, and the
    route below refuses, so a build that links one reports it."""
    try:
        drawn = ident in stores.map_svgs(root)
    except mapshots.Unavailable:
        return None
    return {"src": f"/{addresses.map_preview(ident)}",
            "alt": entities.map_text(ident, stores.load(root))} if drawn else None


@router.get("/map/{cls}/{slug}.png")
def entity_map(request: Request, cls: str, slug: str):
    """`map_preview`'s picture: the atlas pane's map of one entity (`mapshots`)."""
    ident = f"{cls}:{slug}"
    try:
        png = stores.mapshots(_root(request)).get(ident)
    except mapshots.Unavailable as e:
        raise HTTPException(503, str(e)) from None
    if png is None:
        raise HTTPException(404, f"the atlas draws nothing for {ident!r}")
    return Response(png, media_type="image/png")


@router.get("/fig/{ref}/{key}.png")
def figure_crop(request: Request, ref: str, key: str):
    """One cut-out picture. Named by the zone's own id suffix, as the store is.

    **Resolved through `figures.crop_source`, as every consumer must**, so a human's
    touched-up version in `edition/fig-img/` wins over the machine crop.
    """
    if not ui.REF_OK.match(ref) or not key.isalnum():
        raise HTTPException(404, f"{ref!r}/{key!r} is not a figure crop")
    path, _rank = F.crop_source(ref, key, _root(request))
    return send_file(
        request, path,
        missing=f"no crop for {ref}|{key} — scans/fig-crops/ is derived; "
                "build it with `harness views build fig-crops`",
    )


def _figures(ref: str, root, doc: dict, base: str = ui.BASE) -> list[dict]:
    """Which pictures hang on which `<figure>`, one row per figure the page has.

    **The renderer never does this join**: `stores.render` is cached on the page alone,
    and the three figure stores move independently of it (`stores.fig_layout`). So a
    `<figure>` in the HTML says only what the page says.

    A row carries the built crops out of `scans/fig-crops/` plus the float side and width
    the box implies, and `_hang_pictures` renders it into the page. Several crops per
    figure is ordinary: `1-276`'s fig. 140 is two boxes under one caption.
    """
    lay = stores.fig_layout(ref, root)
    rows = F.resolve_figures(doc.get("figures") or [], lay["figures"])
    figs = []
    for r in rows:
        f = r["figure"]
        if f is None:
            figs.append({"i": r["i"], "n": r["n"], "why": r["why"], "crops": []})
            continue
        # **One width per crop, taken from that crop's own box**, never the group's
        # `width_frac` (`2-085`); `side` is the figure's. See `figures.layout`.
        parts = {p["zone_id"]: p for p in f.get("parts") or []}
        figs.append({
            "i": r["i"], "n": r["n"], "why": "",
            "crops": [stores.crop(ref, z, root, base, f)
                      | {"width": (parts.get(z) or f).get("width_frac", 1.0)}
                      for z in f["zone_ids"]],
            "side": f.get("side", "full"),
            "width": f.get("width_frac", 1.0),
        })
    return figs


def figref_census(root, refs: list[str], tick=None) -> dict:
    """Every cross-reference on the named pages, and what became of it.

    Every judgement is `figref_rows`', the join the reading view serves; never
    re-implement it here, or the census could disagree with the page
    (`docs/decisions.md`).

    Reports; never gates. A refused reference is the guard working, and `a store
    declined` is the figure track's worklist.
    """
    with frozen():                         # one walk: each store file is read once
        return _figref_census(root, refs, tick)


def _figref_census(root, refs: list[str], tick) -> dict:
    from .. import tei_html
    from ..parallel import ptrack

    rows, pages = [], 0
    for ref in ptrack(refs, tick):
        path, rank = tei_html.page_source(ref, root)
        if path is None:
            continue
        doc = stores.render(path, root)
        here = figref_rows(doc, root)
        if not here:
            continue
        pages += 1
        for r in here:
            rows.append({
                "ref": ref,
                "rank": rank,
                "prints": r["label"],
                "state": r["state"],
                # The handle, not a URL: it is what `openFigure` is given and what
                # `views build fig-crops` writes, so a row can be chased into either store.
                "points_at": " ".join(r["pairs"]),
                "why": r["why"],
            })
    return {"rows": rows, "pages": pages,
            "counts": [{"state": s,
                        "marks": sum(1 for r in rows if r["state"] == s)}
                       for s in targets.STATES]}


def figref_rows(doc: dict, root, base: str = ui.BASE) -> list[dict]:
    """Where each cross-reference in the prose points, joined here and not in the
    renderer for `_figures`' reason.

    One row per handle, positional to `doc["figrefs"]`: the resolver's answer
    (`targets.Targets.picture`) and `url`, a real crop, so the anchor is a working link
    before any script and middle-clicks.

    **An unresolved reference is left as text, and says so on hover**, naming the store
    that declined. Never link to the nearest candidate: on a page of near-identical
    harnesses that is invisible when wrong.
    """
    handles = doc.get("figrefs") or []
    if not handles:
        return []
    resolver = stores.targets(root)
    out = []
    for h in handles:
        r = resolver.picture(h)
        first = r["pairs"][0].split("/") if r["pairs"] else None
        out.append(r | {
            "url": f"{base}/fig/{first[0]}/{first[1]}.png" if first else ""})
    return out


#: What each leaf kind tells the reader they are looking at: only what the ruling says,
#: never a measurement of the paper. A kind with no entry falls back to the bare "not a
#: text page".
LEAF_NOTES = {
    "plate": "a plate — a leaf given over to pictures, printed outside the "
             "text's own pagination.",
    "blank": "a blank leaf. Usually the back of a plate; the book prints "
             "nothing here.",
    "cover": "a title or wrapper leaf — the volume's own front matter, not "
             "part of the text.",
    "map": "a map, printed as a folding leaf.",
    "apparatus": "one of the book's own lists. Its content is held parsed and "
                 "is served as a run rather than as this scan.",
}


def _plates(ref: str, root, base: str = ui.BASE) -> list[dict]:
    """The pictures `gt/fig/` boxes on an exempt leaf, in printed order."""
    figs = [f for f in stores.fig_layout(ref, root)["figures"]
            if f["box"] is not None]
    marked = stores.captions_html(ref, root, base) if figs else {}
    return [{
        "n": f["n"],
        "caption": marked.get(F.zone_suffix(f["caption_zone"]), "")
                   if f["caption_zone"] else "",
        "crops": [stores.crop(ref, z, root, base, f) for z in f["zone_ids"]],
    } for f in F.in_printed_order(figs)]


def _whole(ref: str, root: Path, base: str) -> dict:
    """What `_chapter.html`'s `whole` shows a leaf by: the scan, or the editor's version."""
    url, layers = _leaf_urls(ref, root, base)
    return {"ref": ref, "name": stores.page_names_of(root)[ref],
            "scan": f"{base}/page/{ref}.png",
            "leaf_kind": tei_html.leaf_kind(ref, root),
            "editor_leaf": ui.leaf_source(ref, root)[1] == "ed",
            "leaf_url": url, "leaf_layers": layers}


def _exempt_page(request: Request, ref: str, root):
    """A page a human ruled not a text page, shown as what it actually is.

    **The kind is read, never inferred** (`zones.LEAF_KINDS`, written by a human in
    `zones edit`), least of all from whether the figure store has boxes here. It decides
    how the leaf is framed and not which *pictures* it has: `gt/fig/` says that, so a
    plate with no boxes drawn yet shows its leaf.
    """
    kind = tei_html.leaf_kind(ref, root)
    plates = _plates(ref, root, _base(request))

    prev, next_ = _neighbours(request, ref)
    said, _, at = stores.page_names_of(root)[ref][1:]
    return templates.TemplateResponse(
        request,
        "edition/exempt.html",
        _ctx(
            request,
            ref=ref,
            kind=kind,
            kind_note=LEAF_NOTES.get(kind, ""),
            meta={"title": f"{said} — {stores.work(root)['title']}",
                  "path": _base(request) + at,
                  "description": LEAF_NOTES.get(kind, "")},
            plates=plates,
            here=said,
            # The index usually says nothing about the leaf, and the Contents renders
            # unmarked.
            toc_panel=_toc_panel(root, [stores.folio_by_ref(root).get(ref)],
                                 base=_base(request)),
            whole=_whole(ref, root, _base(request)),
            state={"ref": ref},
            prev=prev,
            next=next_,
        ),
    )


def _neighbours(request: Request, ref: str = "", run: dict | None = None
                ) -> tuple[dict | None, dict | None]:
    """Where prev and next lead from a run, or from a leaf in none: `{url, said}`, or None
    at an end of the book. A run goes by its own address and title, never by a page.

    **Several runs may open on one leaf**, so the walk is over runs and not over the leaves
    they open on, and each step leaves the run it was in. A blank is no step, nor is a leaf
    of apparatus in no run, and a cover only from another.
    """
    root = _root(request)
    kinds, called = stores.leaf_kinds(root), stores.page_names_of(root)
    opening: dict[str, list[dict]] = {}
    for r in stores.runs(root):
        if r.get("refs"):
            opening.setdefault(ui.norm_ref(r["refs"][0]), []).append(r)
    skipped = {"blank", "apparatus"} | (set() if kinds.get(ref) == "cover" else {"cover"})
    here = ("run", run["id"]) if run else ("leaf", ref)
    steps: list[tuple[tuple[str, str], dict]] = []
    for at in _listing(request):
        if at in opening:
            steps += [(("run", r["id"]), {"url": apparatus.run_url(r),
                                          "said": apparatus.run_title(r)})
                      for r in opening[at]]
        elif kinds.get(at) not in skipped or at == ref:
            steps.append((("leaf", at), {"url": called[at].url, "said": called[at].said}))
    i = next((i for i, (key, _) in enumerate(steps) if key == here), None)
    if i is None:
        return None, None
    return (steps[i - 1][1] if i else None,
            steps[i + 1][1] if i + 1 < len(steps) else None)


def _run_leaves(run: dict, root: Path, base: str = ui.BASE) -> list[dict]:
    """`(leaves, tail)` — one record per leaf of the run, then the entries the
    store records as printed on a leaf the run does not cover.

    Each record carries its anchors, its folio if anything witnesses one, and its
    entries decorated for display.

    **Every leaf gets a record, including one the store says nothing about**: its anchor
    is what a redirect lands on.
    """
    index = stores.folio_index(root)
    served = stores.served_folios(root)
    kind = run.get("kind")
    # The link is the record's own `authority` field and never a match on the printed
    # name: 52 sigla over 34 names, so a name match would be a guess.
    by_authority = {rec["authority"]: ident
                    for ident, rec in (stores.load(root) or {}).items()
                    if rec.get("authority")}
    store = stores.run_store(root, run)
    # Where each plate actually is. Derived: a plate carries no number on its own leaf.
    by_plate = (stores.by_plate(root, run) if kind == "loi" else {})
    headings = stores.heading_urls(root) if kind == "toc" else {}
    entries_by_ref: dict[str, list] = {}
    for e in store["entries"]:
        if e.get("ref"):
            entries_by_ref.setdefault(ui.norm_ref(e["ref"]), []).append(e)

    # **The printed folio for display comes from the store, the indexable one from the
    # index, and they are not the same field.** The front matter is numbered in roman,
    # which is never a key into the arabic folio index. `source.printed_folios` is
    # positional against `source.refs`, so it is read only where the two agree in length.
    printed = store["source"].get("printed_folios") or []
    src_refs = store["source"].get("refs") or []
    by_ref = (dict(zip([ui.norm_ref(r) for r in src_refs], printed, strict=True))
              if len(printed) == len(src_refs) else {})

    refs = [ui.norm_ref(r) for r in run.get("refs") or []]

    def _leaf(ref: str) -> dict:
        folio = apparatus.folio_of(ref, index)
        return {
            "ref": ref,
            "anchor": apparatus.anchor("leaf", ref),
            "folio": folio,
            "printed_folio": by_ref.get(ref, ""),
            "folio_anchor": apparatus.anchor("folio", folio) if folio else "",
            "editor": ui.leaf_source(ref, root)[1] == "ed",
            "entries": [_decorate(e, kind, root, served, by_authority, by_plate,
                                  headings, base)
                        for e in entries_by_ref.get(ref, [])],
        }

    # **The tail: entries printed on a leaf outside the run.** Folio 9 ends Authorities
    # Quoted with "For other authorities see references in the text", and the store holds
    # such works. (`ref: null`, `jochelson1905`, is no printed block at all and is not
    # rendered.) Kept OUT of `leaves`, which is the run's span, and rendered under a
    # heading of its own, or the page would claim the printed list contains them.
    tail = [_leaf(ref) for ref in sorted(entries_by_ref) if ref not in refs]
    return [_leaf(ref) for ref in refs], tail


def _run_items(leaves: list[dict]) -> list[dict]:
    """The run's leaves flattened into one stream of list items.

    **The printed list is rendered as one list**, never one per scan. A leaf break is a
    *mark inside* the flow: `leaf` on the item it opens, and an item of its own where the
    leaf carries no entry, since a redirect needs the anchor either way.
    """
    items = []
    for leaf in leaves:
        if not leaf["entries"]:
            items.append({"leaf": leaf, "entry": None})
            continue
        for i, entry in enumerate(leaf["entries"]):
            items.append({"leaf": leaf if i == 0 else None, "entry": entry})
    return items


def _part_heads(rows: list[dict], root: Path, key: str) -> None:
    """Mark the first row of each part with the heading it stands under (`part_head`), where
    the rows say one by `key`."""
    part = None
    for r in rows:
        if (r or {}).get(key) not in (None, part):
            part = r[key]
            r["part_head"] = chapters.part_said(root, part)


def _folio_url(folio, index: dict, base: str = ui.BASE) -> str:
    """A link to a folio where something witnesses it, else `""`."""
    f = apparatus._as_folio(folio)
    return f"{base}/folio/{f}" if f is not None and f in index else ""


def _decorate(entry: dict, kind: str, root: Path, index: dict,
              by_authority: dict, by_plate: dict,
              headings: dict | None = None, base: str = ui.BASE) -> dict:
    """One apparatus entry, plus the links the other stores can supply for it.

    A link is omitted, never guessed, where the store cannot answer. `headings` is
    `stores.heading_urls`, fetched once by a caller decorating a whole list, since its
    cache key reads every page.
    """
    e = dict(entry)
    # **A plate's number is not its folio and must not be drawn as one**: the plate
    # carries none, and the printed list's "Opp. page" is the page it faces.
    e["opposite"] = bool(e.get("opposite_folio") and not e.get("folio"))
    if e["opposite"]:
        e["folio"] = e["opposite_folio"]
    e["folio_url"] = _folio_url(e.get("folio"), index, base)

    if kind == "toc":
        # A heading the print leaves untitled is listed by the edition's
        # bracketed pair (`chapters.shown`); its anchor and fragment stay keyed
        # by id, so no link moves.
        e = chapters.shown(e, layout.lang(root))
        e["anchor"] = apparatus.anchor("toc", e["id"]) if e.get("id") else ""
        e["folio_url"] = _folio_url(e.get("page_start"), index, base)
        # The heading's own anchor (`stores.fragments`), appended to the folio link.
        # Level 0 is skipped: front matter never produces a milestone.
        if e["folio_url"] and e.get("id") and (e.get("level") or 0) in MILESTONE_UNITS:
            e["folio_url"] += f"#{stores.fragments(root).get(e['id']) or e['id']}"
        # **The heading itself, where the text opens it**, ahead of the folio, which may
        # have no witness and whose redirect sets a fragment of its own.
        if headings is None:
            headings = stores.heading_urls(root)
        heading = headings.get(e.get("id") or "")
        e["folio_url"] = base + heading if heading else e["folio_url"]
    elif kind == "loi":
        # **One link per printed number, not per entry**: an entry can name several
        # figures ("Figs. 214, 215, 216").
        #
        # A number resolving to exactly one zone links; anything else prints plain. **The
        # plate leaves come out of the pool first**, as in `figrefs.resolve`: figures
        # restart at 1 on every plate, and this list enumerates the text series. A plate
        # `by_plate` fails to locate stays in the pool and its numbers print plain, which
        # is the safe direction. Numbers no rule reaches are hand-keyed in
        # `rulings/figure_number`, which `by_number` applies.
        #
        # `pair` is comma-joined because **a figure is not a box**: some are drawn in
        # two, lettered a and b under one caption (`figures.crop_keys`). `openFigure`
        # splits on the comma.
        idx = stores.by_number(root)
        on_plates = {h["ref"] for h in by_plate.values() if h.get("ref")}
        e["nums"] = [
            {"n": n,
             "pair": (",".join(f"{hits[0]['ref']}/{k}" for k in hits[0]["keys"])
                      if len(hits := [h for h in idx.get(str(n)) or []
                                      if h["ref"] not in on_plates]) == 1 else ""),
             "url": (f"{base}/fig/{hits[0]['ref']}/{hits[0]['keys'][0]}.png"
                     if len(hits) == 1 else "")}
            for n in (e.get("numbers") or [])]
        # Only the numbers that resolved: a wrong picture under a caption is worse than
        # a bare number.
        e["pairs"] = [n["pair"] for n in e["nums"] if n["pair"]]
        e["thumbs"] = [n["url"] for n in e["nums"] if n["url"]]
        # A plate has no figure number to resolve through: `by_plate` matched its printed
        # caption to a keyed one and named the leaf. Same payload as a figure's.
        if e.get("kind") == "plate":
            hit = by_plate.get(str(e.get("number"))) or {}
            e["pairs"] = [f"{hit['ref']}/{k}" for k in hit.get("keys", ())]
            e["thumbs"] = [f"{base}/fig/{hit['ref']}/{k}.png"
                           for k in hit.get("keys", ())]
            e["plate_ref"] = hit.get("ref", "")
    elif kind == "authorities":
        ident = by_authority.get(e.get("key"))
        e["entity_id"] = ident or ""
        e["entity"] = f"{base}/{addresses.entity(ident)}" if ident else ""
    return e


def _toc_tree(toc: list[dict], root: Path, index: dict,
              base: str = ui.BASE) -> list[dict]:
    """The printed list as the tree its levels describe, all five deep.

    Level 0 (front matter) nests as level 1: at its own depth it would swallow every
    chapter after it. The link rule is `_decorate`'s: to the heading where the text opens
    it, else to the folio where the index places `page_start`, else none.
    """
    roots: list[dict] = []
    stack: list[tuple[int, dict]] = []
    headings = stores.heading_urls(root)
    for e in toc:
        node = {**_decorate(e, "toc", root, index, {}, {}, headings, base),
                "depth": max(e.get("level") or 0, 1), "children": []}
        while stack and stack[-1][0] >= node["depth"]:
            stack.pop()
        (stack[-1][1]["children"] if stack else roots).append(node)
        stack.append((node["depth"], node))
    return roots


def _mark_tree(nodes: list[dict], here: set[str], tally: dict[str, int]) -> bool:
    """Mark the tree in place; answer whether anything under `nodes` is marked.

    `here` and `hits` are the *marks*: the entries this view is at, and the counts an
    entity's mentions put on them. `open` is what a `<details>` does about them: open
    along the way to every mark, closed everywhere else. Unrolling the *whole* division
    you are in is `_toc_panel`'s.
    """
    any_marked = False
    for n in nodes:
        below = _mark_tree(n["children"], here, tally)
        n["here"] = bool(n.get("id")) and n["id"] in here
        n["hits"] = tally.get(n.get("id"), 0)
        n["open"] = below or n["here"] or bool(n["hits"])
        any_marked = any_marked or n["open"]
    return any_marked


def _sparse(nodes: list[dict]) -> list[dict]:
    """The rows with a count, and those that hold one. `_mark_tree` has run, so `open`
    says exactly that: a count, or a mark below."""
    return [{**n, "children": _sparse(n["children"])} for n in nodes if n["open"]]


def _path_to(nodes: list[dict], ident: str) -> list[str]:
    """The ids from the top of the outline down to `ident`, or `[]`."""
    for n in nodes:
        if n.get("id") == ident:
            return [ident]
        if below := _path_to(n["children"], ident):
            return ([n["id"]] if n.get("id") else []) + below
    return []


def _unroll(nodes: list[dict]) -> None:
    """Open every `<details>` under here, the siblings of the entry you are at included."""
    for n in nodes:
        n["open"] = True
        _unroll(n["children"])


def _toc_panel(root: Path, folios: list,
               hits: dict[int, int] | None = None, absent: str = "",
               base: str = ui.BASE, division: str = "", *,
               total: int = 0, unit: str = "") -> dict:
    """The printed Contents as a locator: the whole outline, and what is marked.

    `folios` are the printed folios this view *is*, raw as the caller read them; those
    that are no arabic folio (the front matter's romans) drop out here. `hits` is
    `{folio: mentions}` for an entity's page, and each count is added to every entry
    containing that folio, so a division's number is the sum of everything beneath it.

    **Two kinds of mark.** The containing chain is where the page *is*; the entries whose
    `page_start` is this folio are the heads the page *prints*, and it can print several
    (1-249 sets both "Animal Food" and "Methods of Cooking") where the chain keeps one
    per level.

    **Marks nothing where nothing witnesses the folio.** Never guess the nearest chapter:
    on screen it would look like knowledge.

    **`division` is a view that *is* one entry**, a chapter, and then that entry and what
    holds it are the whole mark, since its folios span every section in it. Where in it
    you are, `edition.js` answers off the scroll.

    **`total` is everything `hits` was tallied from, in `unit`s**, counted before
    anything dropped out, so the panel can say how much it could not place.
    """
    toc = load_toc(root)
    tree = _toc_tree(toc, root, stores.served_folios(root), base)
    seen = [f for f in (apparatus._as_folio(f) for f in folios) if f is not None]
    if division:
        here = set(_path_to(tree, division))
    else:
        here = {tid for f in seen for tid in toc_containing(toc, f)}
        here |= {e["id"] for e in toc
                 if e.get("id") and e.get("page_start") in seen}
    tally: dict[str, int] = {}
    placed = 0
    for folio, n in (hits or {}).items():
        chain = toc_containing(toc, folio)
        placed += n if chain else 0
        for tid in chain:
            tally[tid] = tally.get(tid, 0) + n

    _mark_tree(tree, here, tally)
    opened = stores.heads(root)
    for node in tree:           # the Contents' word for its part, else where it opens
        at = opened.get(node.get("id")) or []
        if node.get("level"):
            node["in_part"] = node.get("part") or (
                parse_ref(at[0]["ref"])[0] if len(at) == 1 else None)
    several = len({n.get("in_part") for n in tree} - {None}) > 1
    # Where an entry is talked about, only the rows with a count and the path to each.
    if tally:
        tree = _sparse(tree)
    # The division you are in is unrolled whole. Not for an entity's mentions, which are
    # spread over twenty chapters.
    for node in tree:
        if node["open"] and here:
            _unroll(node["children"])
    # Above the run level every division stands open, mentions aside: a *Materials* Section
    # has no leaf of its own, so shut it is a row that goes nowhere (the editor,
    # 2026-12-01).
    if not tally and chapters.level(root) > chapters.LEVEL:
        for node in tree:
            if node["children"]:
                node["open"] = True
                _unroll(node["children"])

    if several:
        _part_heads(tree, root, "in_part")

    marked = bool(here or tally)
    # The empty answer is said out loud, in the caller's words (`absent`) for `hits`. A
    # panel asked to place nothing says nothing.
    note = ""
    if not marked and hits is not None:
        note = absent
    elif not marked and folios:
        note = "Nothing places this leaf in the printed Contents."
    # A row gone from a thinned panel reads as "not in this chapter", so a mention that
    # could not be placed is counted here.
    elif tally and total > placed:
        left = total - placed
        note = (f"{left} {unit}{'' if left == 1 else 's'} of {total} not placed in "
                "the printed Contents.")
    return {"tree": tree, "marked": marked, "note": note}


def _by_folio(counts: dict[str, int], root: Path) -> dict[int, int]:
    """Page refs tallied onto the folios the index places them at.

    A ref the index cannot place drops out. Through `stores.folio_by_ref`, since
    `apparatus.folio_of` walks the whole index per ref.
    """
    folios = stores.folio_by_ref(root)
    out: dict[int, int] = {}
    for ref, n in counts.items():
        f = folios.get(ref)
        if f is not None:
            out[f] = out.get(f, 0) + n
    return out


@router.get("/run/{run_id}")
def run_page(request: Request, run_id: str):
    """One printed list, served whole. Every leaf keeps its anchor and its own raster
    link."""
    root = _root(request)
    run = next((r for r in stores.runs(root) if r.get("id") == run_id), None)
    if run is None:
        raise HTTPException(404, f"no run {run_id!r} in edition/runs.json "
                                 "or among the chapters the text opens")
    if run.get("kind") == chapters.KIND:
        # A chapter's address is its name (`apparatus.run_url`), and it has only one.
        raise HTTPException(404, f"{run_id!r} is a chapter, at "
                                 f"{apparatus.run_url(run)}")
    head = ui.norm_ref((run.get("refs") or [""])[0])
    prev, next_ = _neighbours(request, run=run)
    leaves, tail = _run_leaves(run, root, _base(request))
    items = _run_items(leaves)
    _part_heads([i["entry"] for i in items], root, "part")
    # The alphabet run is the one whose page is not a list: its chart joins the store's
    # grids to `ipa.RULES`, `ipa.MODERN` and the corpus's own attestation counts.
    return templates.TemplateResponse(
        request,
        "edition/run.html",
        _ctx(request, run=run, leaves=leaves, items=items,
             tail_items=_run_items(tail),
             chart=stores.alphabet_chart(root) if run.get("kind") == "alphabet" else None,
             here=run["title"],
             meta={"title": f"{run['title']} — {stores.work(root)['title']}",
                   "description": f"The printed {run['title'].lower()} of "
                                  f"{stores.work(root)['title']}, over "
                                  f"{len(run.get('refs') or [])} leaves, as one document."},
             # Every leaf of the run: the reader is at all of them at once.
             toc_panel=_toc_panel(root, [leaf["folio"] for leaf in leaves],
                                  base=_base(request)),
             state={"ref": head},
             prev=prev, next=next_),
    )


#: A milestone heading as `tei_html.el_milestone` writes it.
_MILESTONE_H2 = re.compile(r'<h2( class="milestone[^"]*"[^>]*)>(.*?)</h2>', re.S)


def _view_h1(html: str) -> tuple[str, bool]:
    """`html` with its first milestone heading made the view's `<h1>`, and whether
    there was one.

    The view decides, not the page renderer: a chapter joins several page files, so
    `el_milestone` cannot know whether its heading is the first. The stylesheet styles
    `.milestone` at either level alike."""
    out, n = _MILESTONE_H2.subn(r"<h1\1>\2</h1>", html, count=1)
    return out, bool(n)


#: A footnote marker as `tei_html` writes it: `<a class="noteref" id="ref-1"
#: href="#note-1" …>` on a note's first reference, without the id on any later one.
_NOTEREF = re.compile(r'<a class="noteref"(?: id="ref-([^"]*)")? href="#note-([^"]*)"')

#: A commentary note's id in the part of a shared leaf that belongs to a neighbour with no
#: run, which is shown here. **Dropped, so `#c-12` means this text's note 12**: the 1900
#: *Materials* numbers each text's notes from 1.
_NEIGHBOURS_NOTE = re.compile(r' id="c-\d+"')

#: An erratum's marker set flat inside a link (`tei_html._erratum_marker`): no
#: anchor, but the id the foot's backlink lands on, scoped the same way.
_FLAT_REF = re.compile(r'<sup class="erratum-ref" id="ref-([^"]*)">')


def _scope_notes(html: str, ref: str) -> str:
    """Give one leaf's footnote ids the leaf's ref, since every page numbers its notes
    from 1 and a chapter holds many. `chapter.html` writes the foot's ids to match."""
    def sub(m: re.Match) -> str:
        back = f' id="ref-{ref}-{m.group(1)}"' if m.group(1) is not None else ""
        return f'<a class="noteref"{back} href="#note-{ref}-{m.group(2)}"'
    html = _FLAT_REF.sub(lambda m: f'<sup class="erratum-ref" id="ref-{ref}-{m[1]}">', html)
    return _NOTEREF.sub(sub, html)


def _split_at(html: str, anchor_id: str) -> tuple[str, str] | None:
    """`html` cut at the element carrying `id=anchor_id`, or None.

    A milestone renders at the body's top level (`el_milestone`), so cutting
    immediately before its opening tag leaves both halves balanced."""
    m = re.search(rf'<\w+[^>]*\bid="{re.escape(anchor_id)}"', html)
    return (html[:m.start()], html[m.start():]) if m else None


def _parted(html: str, ref: str, run: dict, root: Path) -> tuple[str, str, str]:
    """A leaf's text as the part of the run before, this run's own, and the part of the run
    after: whole, but on a leaf this run shares. Each run of the leaf is cut at the same
    headings, so between them they show all of it."""
    before = after = ""
    if not (run.get("head_shared") or run.get("tail_shared")):
        return before, html, after
    prior, later = chapters.neighbours(root, run["id"])
    refs = run["refs"]
    if ref == refs[0] and run.get("head_shared") and prior and (
            cut := _split_at(html, run["toc_id"])):
        before, html = cut
    if ref == refs[-1] and run.get("tail_shared") and later and (
            cut := _split_at(html, later["id"])):
        html, after = cut
    return before, html, after


def _own_notes(notes: list[dict], ref: str, before: str, own: str, after: str) -> list[dict]:
    """A shared leaf's footnotes without those whose markers are in a neighbour's part alone.
    One with a marker in neither part stays, so that none is lost; one with no number is the
    rest of the note before it, and at the top of the leaf that is the earlier run's."""
    marker = re.compile(rf'(?:#note|"ref)-{re.escape(ref)}-([^"]+)"')

    def marked(html: str) -> set[str]:
        got, new = set(), set(marker.findall(html))
        while new:                          # a note may hold an erratum's marker
            got |= new
            new = {k for n in notes if n["n"] in new for k in marker.findall(n["html"])} - got
        return got
    mine, theirs = marked(own), marked(before + after)
    out, keep = [], not before
    for n in notes:
        if n["n"]:
            keep = n["n"] in mine or n["n"] not in theirs
        if keep:
            out.append(n)
    return out


def _shared_parts(ref: str, root: Path) -> list[tuple[dict, frozenset[str]]]:
    """Each run on a leaf, with the words of it that run shows; none for a leaf one run has
    to itself."""
    on = apparatus.runs_on(ref, root, among=stores.runs(root))
    path = tei_html.page_source(ref, root)[0] if len(on) > 1 else None
    if path is None:
        return []
    doc = stores.render(path, root, flags=False)
    html, notes = _scope_notes(doc.get("html") or "", ref), [
        {**n, "html": _scope_notes(n["html"], ref)} for n in doc.get("notes") or []]
    out = []
    for run in on:
        before, own, after = _parted(html, ref, run, root)
        shown = own + "".join(n["html"] for n in _own_notes(notes, ref, before, own, after))
        # A tag may stand inside a word, and between two with no space.
        out.append((run, frozenset(w for html in (shown, shown.replace("<", " <"))
                                   for w in _words(ui.strip_markup(html)))))
    return out


def _words(text: str) -> list[str]:
    from ..issues import letters
    return [w for w in map(letters, text.split()) if w]


def run_with(parts: list[tuple[dict, frozenset[str]]], text: str) -> dict | None:
    """The run that shows this text of a shared leaf (`_shared_parts`): the one with the most
    of its words, and the first of those with as many. None for a leaf that is not shared."""
    said = set(_words(text))
    return max(parts, key=lambda p: len(said & p[1]))[0] if parts else None


def _chapter_leaves(request: Request, run: dict, root: Path) -> list[dict]:
    """One record per leaf of a chapter, in binding order.

    `kind` is one of three, and each is what the stores say and nothing more:

        text     the leaf's TEI, rendered as `/page/{ref}` renders it
        exempt   a leaf a human ruled not text — a plate, a blank — with its
                 pictures, since the binding put it here
        gap      a leaf the edition holds no readable text for. Said in place, with
                 the scan a click away, never closed silently: it would read as
                 continuous text that is not.

    **A leaf several runs share shows only this run's part**; the others show theirs. A
    neighbour with no run has nowhere else to show its part, so that one is kept here,
    greyed, as `before` or `after`.
    """
    base = _base(request)
    refs = [ui.norm_ref(r) for r in run["refs"]]
    every = stores.runs(root)
    served = {r["id"] for r in every}
    # The ToC's neighbours and not the next run along: a chapter left underived still
    # stands next to this one.
    prior, later = chapters.neighbours(root, run["id"])
    toc = load_toc(root)
    index, called = stores.folio_index(root), stores.page_names_of(root)
    exempt = set(stores.exempt(root))
    out = []
    for ref in refs:
        rec = {"ref": ref, "name": called[ref], "anchor": apparatus.anchor("leaf", ref),
               "scan": f"{base}/page/{ref}.png", "page_url": f"{base}/page/{ref}",
               "rank": ""}
        path, rank = tei_html.page_source(ref, root)
        if path is not None:
            leaf = _leaf_doc(path, ref, root, place=False, base=base,
                             flags=not _static(request),
                             not_of=_sections(toc, {r["toc_id"] for r in apparatus.runs_on(
                                 ref, root, every) if r.get("toc_id") and r["id"] != run["id"]}))
            doc = dict(leaf["doc"])
            doc["html"] = _scope_notes(doc["html"], ref)
            # A note's own body too: an erratum inside a footnote sets its marker
            # there, and the foot's backlink names the leaf-scoped id.
            doc["notes"] = [{**n, "html": _scope_notes(n["html"], ref)}
                            for n in doc.get("notes") or []]
            rec.update(kind="text", rank=rank, **{**leaf, "doc": doc})
            folio = apparatus._as_folio(doc.get("folio")) or apparatus.folio_of(ref, index)
            before, own, after = _parted(doc["html"], ref, run, root)
            shown, theirs = own, {"before": before, "after": after}
            for side, other in (("before", prior), ("after", later)):
                if theirs[side] and other and other["id"] not in served:
                    shown += theirs[side]
                    rec[side] = _NEIGHBOURS_NOTE.sub("", theirs[side])
                    rec[f"{side}_title"] = other["title_en"] or other["title"]
                    theirs[side] = ""
            if any(theirs.values()):
                doc["notes"] = _own_notes(doc["notes"], ref, theirs["before"], shown,
                                          theirs["after"])
            doc["html"] = own
        elif path is None and ref in exempt:
            rec.update(_whole(ref, root, base), kind="exempt",
                       plates=_plates(ref, root, base))
            folio = apparatus.folio_of(ref, index)
        else:
            rec.update(kind="gap", why=(
                "no transcription yet"))
            folio = apparatus.folio_of(ref, index)
        rec["folio"] = folio
        rec["folio_anchor"] = apparatus.anchor("folio", folio) if folio else ""
        out.append(rec)
    return out


def _chapter_macro():
    """The chapter's piece macros, reached as a module for `_ann_macro`'s reason."""
    return templates.env.get_template("edition/_chapter.html").module


#: Top-level blocks that may stand between the two halves of a paragraph the leaf
#: break cut: a figure, an editorial flag, an annotation, a note on its first half, which
#: goes below the whole (`_chapter_body`). Anything else there — a
#: heading, a quotation, a table — is a break of its own, and nothing is joined.
_FLOAT_TAGS = {"figure", "aside"}


def _is_float(el) -> bool:
    # A `<gap>` (`p.gap`) floats too: the 1900 *Materials* sets its untranscribed stream
    # above the translation on every leaf, between the halves of a paragraph.
    cls = (el.get("class") or "").split()
    return (el.tag in _FLOAT_TAGS
            or (el.tag == "span" and "flag" in cls)
            or (el.tag == "p" and "gap" in cls)
            or _is_note(el))


def _is_note(el) -> bool:
    """The editor's notes on a paragraph with no English, set after it (`tei_html._noted`)."""
    return el.tag == "div" and "inotes" in (el.get("class") or "").split()


def _blocks(html: str) -> list:
    """A rendered leaf's top-level elements. No bare text is lost: `tei_html` wraps
    everything it emits."""
    root = LH.fragment_fromstring(html or "<div></div>", create_parent="div")
    return list(root)


def _tr_parts(el) -> tuple[list, object] | None:
    """A translated block's English paragraphs and its one source paragraph, or
    None where `el` is not one. **The English may be several paragraphs**
    (`translation.PARA`), and the source is always the one printed block.

    **A commentary note is one too** (`tei_html.commentary`): its English and its
    source are the `span.en` and `span.src` of its `span.tr`, after the label."""
    if el.tag == "div" and "commentary" in (el.get("class") or "").split():
        tr = next((k for k in el if k.tag == "span"
                   and "tr" in (k.get("class") or "").split()), None)
        if tr is None:
            return None
        en = [k for k in tr if k.tag == "span" and "en" in (k.get("class") or "").split()]
        src = [k for k in tr if k.tag == "span" and "src" in (k.get("class") or "").split()]
        return (en, src[0]) if len(en) == 1 and len(src) == 1 else None
    if el.tag != "div" or "tr" not in (el.get("class") or "").split():
        return None
    en = [k for k in el if k.tag == "p" and "en" in (k.get("class") or "").split()]
    src = [k for k in el if k.tag == "p" and "src" in (k.get("class") or "").split()]
    return (en, src[0]) if en and len(src) == 1 else None


def _halves(el) -> list | None:
    """The paragraph(s) a leaf-break join works on: a `<p>` is one, a translated
    block (`<div class="tr">`) is its first English paragraph and its source;
    anything else is not a paragraph and never joins. The first English
    paragraph is the one that carries the leaf's `opens-` class."""
    if el.tag == "p":
        return [el]
    parts = _tr_parts(el)
    return None if parts is None else [parts[0][0], parts[1]]


def _inward(el, end: int) -> list:
    """`el` and what it holds at one end (0 its first, -1 its last), down through a
    quotation, the frame round a proposed one and the box a table scrolls in, to the
    paragraph or table a page turn can cut."""
    path = [el]
    while len(path[-1]) and (path[-1].tag == "blockquote" or {"proposed-band", "table-scroll"}
                             & set((path[-1].get("class") or "").split())):
        path.append(path[-1][end])
    return path


def _same_frames(a: list, b: list) -> bool:
    """Do two `_inward` paths go through the same frames? A quotation joins a quotation of
    its own kind."""
    def frames(path):
        return [(e.tag, e.get("class")) for e in path[:-1]]
    return frames(a) == frames(b)


def _to_box(path: list) -> list:
    """An `_inward` path as far as the list, table or quotation on it, or `[]`."""
    n = next((i for i, e in enumerate(path) if e is not None
              and e.tag in ("ul", "ol", "table", "blockquote")), None)
    return [] if n is None else path[:n + 1]


def _join_boxes(into: list, frm: list, mark: str) -> None:
    """Join the block at the end of `frm` onto the one at the end of `into` (`_to_box`
    paths), which the page turn parted between two items, rows or paragraphs. The leaf's
    mark stands before a paragraph, and in the first item or cell, where HTML admits it."""
    a, b, marked = into[-1], frm[-1], LH.fragment_fromstring(mark)
    unit = None if b.tag == "blockquote" else next(b.iter("li", "td", "th"), None)
    if unit is None:
        a.append(marked)
    else:
        marked.tail, unit.text = unit.text, None
        unit.insert(0, marked)
    for child in list(b):
        a.append(child)


def _join_frames(into: list, frm: list) -> None:
    """What follows the joined part inside each frame, innermost first; and the frame says
    whose work both halves are."""
    for a, b, done in zip(into[-2::-1], frm[-2::-1], frm[:0:-1], strict=True):
        for child in list(b):
            if child is not done:
                a.append(child)
        _say_both(a, b)


def _join_translated(into, frm, mark: str, store: dict | None = None) -> None:
    """Join translated block `frm`, the next leaf's continuation, onto `into`.

    The last English paragraph of `into` and the first of `frm` become one, with the
    leaf's mark where the page turned, and the source joins the same way. `frm`'s further
    English paragraphs follow inside `into`, before the source, and what stands below each of
    `frm`'s paragraphs (`div.inotes`: a note, a line that leads elsewhere) stays below it.

    **No word is joined here**: one the turn cut is whole on the page it starts on,
    in the page and in the English (`docs/text.md`)."""
    (o_en, o_src), (f_en, f_src) = _tr_parts(into), _tr_parts(frm)
    for a, b in ((o_en[-1], f_en[0]), (o_src, f_src)):
        _run_on(a, b, mark, store)
    for p in [k for k in f_src.getparent() if k is not f_en[0] and k is not f_src]:
        o_src.addprevious(p)


def _run_on(a, b, mark: str, store: dict | None) -> None:
    """Paragraph `b`, the next leaf's, run on into `a`, with the leaf's mark between them.

    **A name the turn parted is one link again** ("Reindeer | Chukchee", 3-133), and the mark
    follows it: the mark holds links, and one may not stand in another."""
    marked, kids = LH.fragment_fromstring(mark), list(b)
    marked.tail = " " + (b.text or "")
    if _one_name(a, b, store):
        one, two = a[-1], kids.pop(0)
        if len(one):
            one[-1].tail = (one[-1].tail or "") + " " + (two.text or "")
        else:
            one.text = (one.text or "") + " " + (two.text or "")
        one.tail, marked.tail = None, two.tail
        for child in list(two):
            one.append(child)
        # Whose work each half's link is, as it said of itself.
        one.set("class", " ".join(dict.fromkeys(f"{one.get('class')} {two.get('class')}".split())))
        _say_both(one, two)
    a.append(marked)
    for child in kids:
        a.append(child)


def _one_name(a, b, store: dict | None) -> bool:
    """Do `a` and `b` meet in the two halves of one name? Each ends or opens on a link to the
    same entry, with nothing between, and neither half is a name of that entry by itself:
    two whole names side by side stay two."""
    one, two = a[-1] if len(a) else None, b[0] if len(b) else None
    if one is None or two is None or (one.tail or "").strip() or (b.text or "").strip():
        return False
    ref = one.get("data-ref")
    rec = (store or {}).get(ref or "")
    if (rec is None or two.get("data-ref") != ref
            or any(e.tag != "a" or "ent" not in (e.get("class") or "").split()
                   for e in (one, two))):
        return False

    def plain(s: str) -> str:
        return " ".join(unicodedata.normalize("NFD", s).casefold().split())
    names = {plain(rec["canonical"]), *(plain(t["form"]) for t in rec["aliases"])}
    return not names & {plain(one.text_content()), plain(two.text_content())}


def _say_both(a, b) -> None:
    """Give `a` the tooltip of `b` too, where it says something else."""
    if (said := b.get("title")) and said not in (had := a.get("title") or ""):
        a.set("title", f"{had}\n{said}" if had else said)


def _chapter_body(leaves: list[dict], store: dict | None = None) -> str:
    """The chapter's text as one HTML string, with the leaf breaks closed.

    **A paragraph the leaf break cut is one paragraph again.** Whether the next leaf
    continues it is what that leaf already says (`tei_html.page_opens`), carried as
    `opens-continued` on its first paragraph. That is the whole test; nothing here judges
    a sentence end.

    The page mark goes inside the joined paragraph, exactly where the leaf turned. **A
    quotation the break cut is one quotation again** by the same test on the paragraph it
    opens with, and its further paragraphs follow inside it.

    **So is a list, a table or a quotation parted between two of its items, rows or
    paragraphs**, where the page it starts on says it goes on (`runs_on`, the TEI's
    `@next`).

    **What stood between the halves moves above the joined paragraph** (a figure, a flag,
    a plate on a leaf of its own), as `tei generate` does with a figure the prose runs
    past. A gap leaf never joins: nothing says what its text would have done.

    `store` is the encyclopedia, which says what a whole name is (`_one_name`).
    """
    m = _chapter_macro()
    items: list = []          # lxml elements, or strings for macro output
    #: The previous text leaf's last paragraph, or the block it ends on, while it may
    #: still be continued: only floats and plates have been appended since. `runs_on` is
    #: whether that leaf says its last block goes on.
    open_p, runs_on = None, False
    for leaf in leaves:
        mark = str(m.leafmark(leaf))
        if leaf["kind"] == "exempt":
            items.append(str(m.exempt(leaf)))
            continue
        if leaf["kind"] == "gap":
            items.append(str(m.gap(leaf)))
            open_p = None
            continue
        if not leaf["doc"].get("ok"):
            items.append(str(m.broken(leaf)))
            open_p = None
            continue
        if leaf.get("before"):
            items.append(str(m.other(leaf["before"], leaf["before_title"], "before")))
        blocks = _blocks(leaf["doc"]["html"])
        lead = 0
        while lead < len(blocks) and _is_float(blocks[lead]):
            lead += 1
        # The two paragraphs that meet at the turn, each at the end of its frames.
        frames = _inward(blocks[lead], 0) if lead < len(blocks) else [None]
        ends = _inward(open_p, -1) if open_p is not None else [None]
        first, cut = frames[-1], ends[-1]
        continues = (cut is not None and first is not None
                     and _same_frames(ends, frames)
                     and _halves(first) is not None and _halves(cut) is not None
                     and len(_halves(first)) == len(_halves(cut))
                     and "opens-continued" in " ".join(
                         (e.get("class") or "") for e in (_halves(first)[0], first)).split()
                     # A note joins a note, a paragraph a paragraph.
                     and ("commentary" in (first.get("class") or "").split())
                     == ("commentary" in (cut.get("class") or "").split()))
        # Or the two blocks that do, parted between their parts.
        box, onto = _to_box(frames), _to_box(ends)
        linked = (not continues and runs_on and bool(box) and bool(onto)
                  and _same_frames([*onto, None], [*box, None]))
        if continues and first.tag != "p":
            at = items.index(open_p)
            between = items[at + 1:]
            del items[at:]
            items.extend(between)
            items.extend(blocks[:lead])
            _join_translated(cut, first, mark, store)
            items.append(open_p)
            rest = blocks[lead + 1:]
        elif continues or linked:
            # The floats at the head of this leaf join everything else that came
            # between, above the paragraph: out of `items` and back in after it. A note on
            # its first half goes below.
            at = items.index(open_p)
            noted = [x for x in items[at + 1:] if not isinstance(x, str) and _is_note(x)]
            between = [x for x in items[at + 1:] if not any(x is n for n in noted)]
            del items[at:]
            items.extend(between)
            items.extend(blocks[:lead])
            if linked:
                _join_boxes(onto, box, mark)
            else:
                _run_on(cut, first, mark, store)
            items += [open_p, *noted]
            rest = blocks[lead + 1:]
        else:
            items.append(mark)
            rest = blocks
        if continues or linked:
            _join_frames(*((onto, box) if linked else (ends, frames)))
        items.extend(rest)
        last = next((i for i in range(len(items) - 1, -1, -1)
                     if not (not isinstance(items[i], str) and _is_float(items[i]))),
                    None)
        runs_on = bool(leaf["doc"].get("runs_on"))
        ends = (_inward(items[last], -1) if last is not None
                and not isinstance(items[last], str) else [])
        open_p = (items[last] if ends and (_halves(ends[-1]) is not None
                                           or runs_on and _to_box(ends)) else None)
        if leaf.get("after"):
            items.append(str(m.other(leaf["after"], leaf["after_title"], "after")))
            open_p = None
    said = {leaf["ref"]: leaf["name"].said for leaf in leaves if leaf.get("name")}
    return _place_attributions(
        "".join(i if isinstance(i, str) else LH.tostring(i, encoding="unicode")
                for i in _one_notice(items, said)))


def _one_notice(items: list, said: dict[str, str]) -> list:
    """The blocks, with each run of notices of untranscribed lines made one: the lines added
    up, and a link to each page's scan by its name (`said`). A tale of the 1900 *Materials*
    has one a leaf, and the paragraph joined over the turns leaves them all in a row."""
    def counted(el) -> tuple | None:
        if isinstance(el, str) or el.tag != "p" or "gap" not in (el.get("class") or "").split():
            return None
        return (el.get("data-unit"), el.get("data-why")) if (
            el.get("data-n") or "").isdigit() else None

    def notice(run: list):
        if len(run) == 1:
            return run[0]
        unit, why = counted(run[0])
        n = sum(int(p.get("data-n")) for p in run)
        scans = ", ".join(
            f'<a href="#" data-scan="{escape(ref)}">{escape(said.get(ref, ref))}</a>'
            for ref in dict.fromkeys(a.get("data-scan") for p in run
                                     for a in p.iter("a") if a.get("data-scan")))
        return (f'<p class="gap"><span class="gap-what">{n} printed {unit}s '
                f'{escape(why)} here</span> — see the scans: {scans}</p>')

    out: list = []
    #: The notices of the run so far, and the working view's flags met since the last one.
    run: list = []
    flags: list = []
    for el in [*items, None]:
        key = None if el is None else counted(el)
        if run and key == counted(run[0]):
            run.append(el)
            continue
        if run and el is not None and not isinstance(el, str) and el.tag == "span" \
                and "flag" in (el.get("class") or "").split():
            flags.append(el)            # stands after the one notice
            continue
        if run:
            out += [notice(run), *flags]
            run, flags = [], []
        if key is not None:
            run = [el]
        elif el is not None:
            out.append(el)
    return out


def around(ref: str, root: Path, base: str) -> str:
    """A leaf's text between its two neighbours', so that a paragraph either turn cut is whole,
    and its own notes: what an issue's words are shown in, without a chapter being laid out."""
    from ..generate import text_neighbour
    leaves = []
    for r in (text_neighbour(ref, root, -1), ref, text_neighbour(ref, root, 1)):
        path = tei_html.page_source(r, root)[0] if r else None
        if path is None:
            continue
        doc = stores.render(path, root, base, flags=False)
        leaves.append({"kind": "text", "ref": r, "name": stores.page_names_of(root)[r],
                       "folio": doc.get("folio"),
                       "doc": _hang_pictures(doc, _figures(r, root, doc, base), [])})
    notes = "".join(f"<li>{n['html']}</li>" for x in leaves if x["ref"] == ref
                    for n in x["doc"].get("notes") or [])
    return f"<div>{_chapter_body(leaves, stores.load(root))}<ol>{notes}</ol></div>"


def _place_attributions(html: str) -> str:
    """Each attribution set where its text ends, across the leaves of a run.

    `tei generate` sets a parallel text's «Записано отъ …» after the translation on the
    leaf it is printed on. Where the translation runs on to the next leaf, it moves here
    to just before the next heading (the commentary's, the next text's milestone, or the
    part shown here of a next text with no run), or to the run's end.
    """
    if 'class="attribution"' not in html:
        return html
    parts = LH.fragments_fromstring(html)
    lead = parts.pop(0) if parts and isinstance(parts[0], str) else ""
    out, pending = [], []

    def heading(el) -> bool:
        # The next text's part too (`other-chapter after`): its milestone is inside it.
        cls = (el.get("class") or "").split()
        return ("notes-head" in cls or "milestone" in cls
                or {"other-chapter", "after"} <= set(cls))

    for el in parts:
        cls = (el.get("class") or "").split()
        if "attribution" in cls and not {"as-printed", "in-place"} & set(cls):
            # An attribution a ruling placed (`as-printed`), or one the rule
            # found at its text's end (`in-place`), is already where the book
            # sets it; only the rule-held ones travel.
            pending.append(el)
            continue
        if pending and heading(el):
            out.extend(pending)
            pending = []
        out.append(el)
    out.extend(pending)
    return lead + "".join(LH.tostring(e, encoding="unicode") for e in out)


def _pooled(per_leaf) -> list[dict]:
    """One list of annotation blocks out of many leaves', each block once.

    A notice attached to a ToC section comes with every leaf in it; the chapter shows it
    once, where the first leaf carrying it put it in the order."""
    seen, out = set(), []
    for blocks in per_leaf:
        for b in blocks:
            if b["id"] not in seen:
                seen.add(b["id"])
                out.append(b)
    return out


def _pooled_notes(leaves: list[dict]) -> list[dict]:
    """The chapter's footnotes, one group per leaf that has any, in binding order.

    **Grouped and never renumbered.** The marker in the text is the printed superscript
    itself, and the book numbers its notes from 1 on every page. So the group carries the
    page, the note keeps its printed number, and the leaf-scoped ids (`_scope_notes`)
    keep two note 1s apart.

    **A note the page turn cut is one note again**, as `_chapter_body` does for a
    paragraph. A note with no number is the rest of the last note on the leaf
    before: `2-039`, `2-267`, `3-045` and `3-147` run one over.
    """
    groups: list[dict] = []
    for leaf in leaves:
        notes: list[dict] = []
        for note in leaf["doc"].get("notes") or []:
            before = notes or (groups[-1]["notes"] if groups else [])
            if note["n"] or not before:
                notes.append(note)
            else:
                # A copy: the leaf's doc is shared with its own page, from the cache.
                before[-1] = {**before[-1], "html": f'{before[-1]["html"]} {note["html"]}'}
        if notes:
            groups.append({"ref": leaf["ref"], "folio": leaf["folio"], "notes": notes})
    return groups


def _chapter_page(request: Request, run: dict, root: Path):
    """A chapter, served whole: its leaves in binding order, each as it renders
    alone, with the leaf break kept as a mark in the margin. The listing stands it for
    the leaf it opens on, as it does every run."""
    leaves = _chapter_leaves(request, run, root)
    head = leaves[0]["ref"]
    # A run's declared picture (`chapter_images.json`), its link preview's, heads it too
    # (the editor, 2026-12-01).
    tid = run.get("toc_id") or ""
    picture = declared(root, _base(request), tid) if tid else None
    prev, next_ = _neighbours(request, run=run)
    gaps = sum(1 for leaf in leaves if leaf["kind"] == "gap")
    text = [leaf for leaf in leaves if leaf["kind"] == "text" and leaf["doc"].get("ok")]
    entry = next((e for e in load_toc(root) if e.get("id") == run.get("toc_id")), {})
    # Pooled first, so a block every leaf of a section carries is placed once.
    body, notices, supplements = _place_annotations(
        _chapter_body(leaves, stores.load(root)),
        _pooled(leaf["notices"] for leaf in text),
        _pooled(leaf["supplements"] for leaf in text),
        root, keep={run.get("toc_id")}, chapter=entry.get("chapter"))
    body, has_h1 = _view_h1(body)
    title = f"{run['title']} — {stores.work(root)['title']}"
    return templates.TemplateResponse(
        request,
        "edition/chapter.html",
        _ctx(request, run=run, leaves=leaves, gaps=gaps,
             translated=sum(leaf["doc"].get("translated", 0) for leaf in text),
             unreviewed=sum(bool(leaf["doc"].get("unreviewed")
                                  or leaf["doc"].get("unreviewed_zones")
                                 or leaf["doc"].get("unreviewed_figures"))
                             for leaf in text),
             picture=picture,
             body=body, has_h1=has_h1, notices=notices, supplements=supplements,
             meta={"title": title, "kind": "article",
                   "image": preview(root, run.get("toc_id") or ""),
                   "description": M.first_paragraph(body),
                   # The text leaves': a plate prints no folio to end the span on.
                   "cite": {"title": run["title"], "refs": [t["ref"] for t in text],
                            "folios": [t.get("folio") for t in text]}},
             notes=_pooled_notes(text),
             placed=all(leaf["placed"] for leaf in text),
             store_has_toc=any(leaf["store_has_toc"] for leaf in text),
             here=run.get("title_en") or run["title"], pane=True,
             toc_panel=_toc_panel(root, [leaf["folio"] for leaf in leaves],
                                  base=_base(request), division=run.get("toc_id") or run["id"]),
             state={"ref": head},
             prev=prev, next=next_),
    )


def _located(request: Request) -> dict:
    """The cached stores `apparatus.locate` would otherwise derive per call. The folio
    index is the served one, so a folio resolves, and a refusal suggests, only where this
    view will show something."""
    root = _root(request)
    return {"index": stores.served_folios(root),
            "among": stores.runs(root), "heads": stores.heads(root),
            "frags": stores.fragments(root)}


def _resolved(request: Request, out: dict) -> RedirectResponse | None:
    """The locator's place as a redirect, or None. Its `url` is a path under the mount."""
    url = out.get("url")
    if not url:
        return None
    if not out["run"]:                  # a page of its own goes by its number
        url = stores.page_names_of(_root(request))[out["ref"]].url or url
    return RedirectResponse(_base(request) + url
                            + (f"#{out['anchor']}" if out["anchor"] else ""),
                            status_code=302)


def _refusal(request: Request, out: dict, asked: str):
    """What a locator that could not resolve says, as a page.

    **An ordinary answer, not an error**: many folios have no witness. It names what is
    nearby and never interpolates, since a guessed redirect would look like a witnessed
    one.
    """
    return templates.TemplateResponse(
        request, "edition/folio.html",
        _ctx(request, asked=asked, here=asked,
             meta={"title": f"{asked} — {stores.work(_root(request))['title']}",
                   "noindex": True},
             nearest=out.get("nearest") or [],
             candidates=out.get("candidates") or [],
             why=out.get("why", "")),
        status_code=404 if not out.get("candidates") else 300)


def _numbered(request: Request, n: str) -> dict:
    """Where the page of this printed number is, `28` or `VI` in either case."""
    key = folio_key(n)
    if key is None:
        raise HTTPException(404, f"{n!r} is no page number")
    return apparatus.locate(_root(request), folio=key, **_located(request))


@router.get("/folio/{n}")
def folio(request: Request, n: str):
    """A printed folio, resolved to wherever the corpus says it is."""
    out = _numbered(request, n)
    return _resolved(request, out) or _refusal(request, out, f"page {n.upper()}")


@router.get("/chapter/{roman}")
def chapter_by_number(request: Request, roman: str):
    """A chapter by its number alone, `/chapter/xii` or `/chapter/XII` as the
    prose prints it in `See Chapter XII.` Always a redirect: see `chapter`."""
    return chapter(request, roman, "")


@router.get("/chapter/{roman}/{title}")
def chapter(request: Request, roman: str, title: str):
    """A chapter: served at `/chapter/xii/religious-ideas`, and found by its
    roman under any other spelling.

    **The roman is what is read**, matched against the ToC's `chapter` without regard to
    case: the title is `toc.json`'s, which is amended, so an older link still names its
    chapter.

      * The path is a served chapter's `chapters.slug`: the chapter, rendered.
      * Any other spelling goes through `locate`, which answers with the canonical path,
        or with the leaf the head stands on for a chapter whose span is underived, or
        refuses.

    **This cannot loop.** A path reaches `locate` only when it is not a served
    chapter's slug, and `locate` names a slug only for a served chapter.

    **The id is looked up, never built**: `chXII` is `edition/toc.json`'s own spelling.
    """
    root = _root(request)
    # **A served run's own slug is served first.** A text whose runs are a deeper ToC
    # level (`chapters.level`: the 1900 *Materials*' numbered texts) shares one roman
    # across many runs, so the roman alone cannot find the entry.
    if title:
        run = next((r for r in stores.runs(root) if r.get("kind") == chapters.KIND
                    and r.get("slug") == f"{roman}/{title}"), None)
        if run is not None:
            return _chapter_page(request, run, root)
    said = f"{roman}/{title}" if roman.lower().startswith("part-") else roman
    entry = targets.addressed(load_toc(root), roman, title)
    if entry is None:
        return _refusal(request, {"nearest": []}, f"Chapter {said}")
    run = next((r for r in stores.runs(root)
                if r.get("kind") == chapters.KIND and r.get("toc_id") == entry["id"]),
               None)
    if run is not None and title and f"{roman}/{title}" == run["slug"]:
        return _chapter_page(request, run, root)
    out = apparatus.locate(root, toc_id=entry["id"], **_located(request))
    return _resolved(request, out) or _refusal(request, out, f"Chapter {said}")


@router.get("/toc/{toc_id}")
def toc_entry(request: Request, toc_id: str):
    """A heading, by its `edition/toc.json` id, wherever `locate` places it."""
    root = _root(request)
    out = apparatus.locate(root, toc_id=toc_id, **_located(request))
    return _resolved(request, out) or _refusal(request, out, f"heading {toc_id}")


@router.get("/text/{n}")
def text_by_number(request: Request, n: str):
    """A numbered text by the number the prose prints, `№ 134` → `/text/134`.

    **The number is looked up, never built into an id**, as in `chapter`. The redirect to
    the text's run carries **no fragment of its own**, so the one the reader arrived with
    (a commentary note's `#c-N`) survives it, here and in the static build's stub. A text
    with no run goes through `locate`, and lands on its heading.
    """
    root = _root(request)
    entry = targets.text_entry(load_toc(root), n, chapters.level(root))
    if entry is None:
        return _refusal(request, {"nearest": []}, f"№ {n}")
    run = next((r for r in stores.runs(root)
                if r.get("kind") == chapters.KIND and r.get("toc_id") == entry["id"]),
               None)
    if run is not None:
        return RedirectResponse(_base(request) + apparatus.run_url(run),
                                status_code=302)
    out = apparatus.locate(root, toc_id=entry["id"], **_located(request))
    return _resolved(request, out) or _refusal(request, out, f"№ {n}")


def _leaf_urls(ref: str, root: Path, base: str) -> tuple[str, dict | None]:
    """The editor's leaf and its two layers, each addressed with its file's own
    extension — or `("", None)` where there is none.

    **The extension is part of the address**: a static host types a file by its name. It
    also keeps the master and the directory of its layers apart, `leaf/1-361.png` beside
    `leaf/1-361/`.
    """
    path, _rank = ui.leaf_source(ref, root)
    if path is None:
        return "", None
    layers = ui.leaf_layers(ref, root)
    return (f"{base}/leaf/{ref}{path.suffix}",
            {name: f"{base}/leaf/{ref}/{name}{p.suffix}"
             for name, p in layers.items()} if layers else None)


@router.get("/leaf/{name}")
def leaf(request: Request, name: str):
    """An editor's own version of a whole leaf, where one exists.

    Never an override on `/page/{ref}.png`: this is a made artefact and the scan is the
    evidence, and a reader must be able to get at both. The address carries the master's
    own extension (`_leaf_urls`); any other refuses and names the right one.
    """
    ref, _, ext = name.partition(".")
    if not ui.REF_OK.match(ref):
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref")
    path, rank = ui.leaf_source(ref, _root(request))
    if path is None:
        raise HTTPException(
            404, f"no editor's leaf for {ref} in {ui.PAGE_IMG}/ — the scan is at "
                 f"{_base(request)}/page/{ref}.png")
    if f".{ext}" != path.suffix:
        raise HTTPException(
            404, f"the leaf is at {_leaf_urls(ref, _root(request), _base(request))[0]}")
    return send_file(request, path, media_type=ui.LEAF_MEDIA[path.suffix],
                     missing=f"no editor's leaf for {ref}")


@router.get("/leaf/{ref}/{name}")
def leaf_layer(request: Request, ref: str, name: str):
    """One half of an editor's leaf, split for delivery by `tools/build_leaf_layers.py`:
    what the page loads, being a tenth of the master's size. Addressed with the layer
    file's own extension.
    """
    layer, _, ext = name.partition(".")
    if not ui.REF_OK.match(ref):
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref")
    if layer not in ui.LEAF_LAYERS:
        raise HTTPException(
            404, f"{layer!r} is not a leaf layer — "
                 f"{', '.join(sorted(ui.LEAF_LAYERS))}")
    master, urls = _leaf_urls(ref, _root(request), _base(request))
    if urls is None:
        raise HTTPException(
            404, f"no built layers for {ref} — the master is at "
                 f"{master or 'nowhere'}; `uv run --script "
                 f"tools/build_leaf_layers.py {ref}` writes them")
    path = ui.leaf_layers(ref, _root(request))[layer]
    if f".{ext}" != path.suffix:
        raise HTTPException(404, f"the {layer} layer is at {urls[layer]}")
    return send_file(request, path, media_type=ui.LEAF_MEDIA[path.suffix],
                     missing=f"no {layer} layer for {ref}")


@router.get("/page/{ref}")
def page(request: Request, ref: str):
    """A leaf by its printed number, `/page/28` or `/page/vi`, or by its scan, `/page/1-048`,
    the address it had first. One in a run is shown there; another is served at both, and
    says the number is its address."""
    root = _root(request)
    if not ui.REF_OK.match(ref):
        out = _numbered(request, ref)
        if not out.get("url") or out["run"]:
            return _resolved(request, out) or _refusal(request, out, f"page {ref.upper()}")
        ref = out["ref"]
    # Every leaf of a run, the first included, is served by its run, at its own anchor.
    run = stores.run_for(root, ref)
    if run is not None:
        return RedirectResponse(
            f"{_base(request)}{apparatus.run_url(run)}#{apparatus.anchor('leaf', ref)}",
            status_code=302)
    path, rank = tei_html.page_source(ref, root)
    if path is None and ref in stores.exempt(root):
        return _exempt_page(request, ref, root)
    if path is None:
        raise HTTPException(
            404,
            f"{ref} has no page in the edition yet."
            # Never in a static build: a reader is not told the tooling.
            + ("" if _static(request) else
               f" `harness tei generate {ref}` builds it, once it has ground "
               "truth and zones."))
    leaf = _leaf_doc(path, ref, root, base=_base(request),
                     flags=not _static(request))
    doc = dict(leaf["doc"])
    has_h1 = False
    if doc.get("ok"):
        doc["html"], has_h1 = _view_h1(doc["html"])
    prev, next_ = _neighbours(request, ref)
    said, _, at = stores.page_names_of(root)[ref][1:]
    state = {"ref": ref}
    return templates.TemplateResponse(
        request,
        "edition/page.html",
        _ctx(
            request,
            ref=ref,
            doc=doc,
            has_h1=has_h1,
            here=said,
            state=state,
            rank=rank,
            meta={"title": f"{said} — {stores.work(root)['title']}", "kind": "article",
                  "path": _base(request) + at,
                  "image": preview(root),
                  "description": M.first_paragraph(doc.get("html") or ""),
                  "cite": {"title": f"{stores.work(root)['title']}, {said}",
                           "refs": [ref], "folios": [doc.get("folio")]}},
            pane=True,
            notices=leaf["notices"],
            supplements=leaf["supplements"],
            placed=leaf["placed"],
            store_has_toc=leaf["store_has_toc"],
            toc_panel=_toc_panel(root, [doc.get("folio")], base=_base(request)),
            prev=prev,
            next=next_,
        ),
    )


def _sections(toc: list[dict], ids: set[str]) -> frozenset[str]:
    """These headings of the Contents and every one under them."""
    above = chapters.parents(toc) if ids else {}

    def under(i: str | None) -> bool:
        while i is not None and i not in ids:
            i = above.get(i)
        return i is not None
    return frozenset(e["id"] for e in toc if ids and e.get("id") and under(e["id"]))


def _leaf_doc(path: Path, ref: str, root: Path, place: bool = True,
              base: str = ui.BASE, flags: bool = True,
              not_of: frozenset[str] = frozenset()) -> dict:
    """One text leaf, rendered and joined: what `/page/{ref}` shows, and what a chapter
    shows for each of its text leaves.

    Returns `{doc, notices, supplements, placed, store_has_toc}`. `place=False`
    leaves every block in `notices` and `supplements` rather than splicing a
    section's into it: a chapter pools them and places them in its own body. `not_of` are
    the sections of the other runs on the leaf, whose blocks those runs show.
    """
    doc = stores.render(path, root, base, flags=flags)
    # A page cited in another text of the workspace links there (`intertext`). After the
    # memoised render: where that text places a folio is its own stores' to say.
    if cited := intertext.sources(root):
        def cite(html: str) -> str:
            return intertext.link_citations(html, root, cited)[0]
        doc = {**doc, "html": cite(doc["html"]),
               "notes": [{**n, "html": cite(n["html"])} for n in doc.get("notes") or []]}
    doc = _hang_pictures(doc, _figures(ref, root, doc, base),
                         figref_rows(doc, root, base))
    # **The folio is resolved here and handed down**, never looked up inside
    # `annotations.for_page`, whose empty list would then mean both "nothing attaches
    # here" and "we cannot say"; `placed` below tells the template which.
    # `doc["folio"]` is the raw `<pb n>`, so it may be a roman numeral, which `_as_folio`
    # refuses.
    folio = apparatus._as_folio(doc.get("folio"))
    ann_store = stores.annotations(root)
    # **Two witnesses to what a leaf holds.** The headings it marks are sections it holds
    # outright, folio or none. The printed Contents says what is open where the page
    # *begins*: the fold over every entry but those, since a heading the page marks opens
    # below its top.
    toc = load_toc(root)
    marked = set(ui.section_marks(doc["html"], stores.fragments(root),
                                  {e["id"]: 1 for e in toc if e.get("id")}))
    opened = toc_containing([e for e in toc if e.get("id") not in marked], folio)
    anns = annots.for_page(ann_store, ref,
                           [t for t in opened + sorted(marked) if t not in not_of])
    store = stores.load(root)
    ledger = stores.picture_ledger(root)
    notices = ui.annotation_blocks(anns["top"], store, root, ledger, base,
                                   stores.citer(root, base, lambda _: True))
    supplements = ui.annotation_blocks(anns["bottom"], store, root, ledger, base,
                                       stores.citer(root, base, lambda _: True))
    if place:
        html, notices, supplements = _place_annotations(
            doc["html"], notices, supplements, root, opened=opened)
        if html != doc["html"]:
            doc = {**doc, "html": html}
    return {"doc": doc, "notices": notices, "supplements": supplements,
            "placed": folio is not None,
            "store_has_toc": annots.has_toc_attachments(ann_store)}


# -------------------------------------------------------------- the entities


#: How many pages a card's mention list names; `entity occurrences` is the whole list.
MENTIONS = 8

#: How many hits in the text a search lists.
SEARCH_HITS = 200


def _mentions(ident: str, refs: list[str], root: Path, around: bool = False) -> dict:
    """One entity's mentions, out of the cached whole-store sweep, **by page**.

    **Filtered to `refs`, the page list the view is serving**, so a row never names a
    page that 404s.

    The snippet prefers an *unlinked* hit, which carries the prose either side; a linked
    one's text is the form itself. `swept` is on the card because a bare zero cannot be
    told from "never mentioned": the page may not be generated, or the alias may be newer
    than the last `tei generate`. With `around` a linked one has its words either side too.
    """
    got = stores.occurrences(root).get(ident) or {"linked": [], "unlinked": []}
    keep = set(refs)
    pages: dict[str, dict] = {}
    for kind in ("linked", "unlinked"):
        for r in got[kind]:
            if r["ref"] not in keep:
                continue
            row = pages.setdefault(r["ref"], {
                "ref": r["ref"], "rank": r["rank"], "linked": 0, "unlinked": 0,
                "before": "", "match": "", "after": "", "text": ""})
            row[kind] += 1
            if kind == "unlinked" and not row["before"]:
                row |= {k: r[k] for k in ("before", "match", "after")}
            elif kind == "linked" and not row["text"]:
                row["text"] = r["text"]
                if around:
                    row |= {"before": r["before"], "match": r["text"], "after": r["after"]}
    rows = sorted(pages.values(), key=lambda r: r["ref"])
    # **`by_ref` is every page, and never truncated as `rows` is**: the contents panel
    # marks chapters off it, and an unmarked one reads as "not mentioned here".
    return {"rows": rows[:MENTIONS], "pages": len(rows),
            "by_ref": {r["ref"]: r["linked"] + r["unlinked"] for r in rows},
            "total": sum(r["linked"] + r["unlinked"] for r in rows),
            "swept": len(refs)}


def _perhaps(ident: str, refs: list[str], root: Path) -> list[dict]:
    """The pages not among the entry's own with a name that may mean it or another: each links the name's card
    (`disambiguations`), which has no mentions of its own. `{id, title, rows}` a name. Never
    added to the entry's count, since the page does not say which is meant."""
    held, own = stores.cards(root), _mentions(ident, refs, root)["by_ref"]
    rest = [r for r in refs if r not in own]
    out = []
    for i, d in stores.contested(root).items():
        if ident not in d["ids"]:
            continue
        got = _mentions(i, rest, root, around=True)
        if got["rows"]:
            card = held.get(i)
            out.append({"id": i, "title": (card and card["title"]) or d["forms"][0], **got})
    return out


def _text_link_html(row: str, root: Path) -> str:
    """A `text:` row on a card (`intertext`): the cited text in its own edition (its
    index, or the run of the entry named), or the row as written where this workspace
    cannot place it."""
    val = row.partition(":")[2]
    href = intertext.url(val, root)
    hit = intertext.target(val, root)
    if href is None or hit is None:
        return f"<div class='meta'>{escape(row)}</div>"
    t, tid = hit
    label = stores.work(t)["short"]
    if tid:
        entry = chapters.shown(next((e for e in load_toc(t) if e.get("id") == tid), {}),
                               layout.lang(t))
        name = entry.get("title_en") or entry.get("title") or tid
        label = f"{label}, {entry['number']}. {name}" if entry.get("number") else f"{label}, {name}"
    return (f"<div class='meta'><a class='out intertext' href='{escape(href)}' "
            f"title='read it in this edition'><span class='site'>↗</span>"
            f"{escape(label)}</a></div>")


def _lexicon_form(root: Path) -> Callable[[dict], str]:
    """Of an alias or a card's form, the lexicon headword it is, or `""`.

    **A Tier-1 alias links to its lexicon card**: in the page text the entity link wins, so
    a card's row is where the form's own entry is reachable. **Only where the lexicon holds
    the form**: an alias the corpus never attests (`Vanker`; `kavraˊlɪn` where the page sets
    `Kavraˊlɪn`) has no card."""
    held, native = stores.lexicon_addresses(root), layout.native_langs(root)

    def lex(t: dict) -> str:
        if not langs.is_tier1(t["lang"], native):
            return ""
        form = lookup.norm_form(t["form"])
        return form if held.get(addresses.form_hash(form)) == form else ""
    return lex


def _card_spellings(card: dict | None, held: dict, idx: dict, root: Path) -> list[dict]:
    """A disambiguation's spellings by language, `[{lang_name, forms: [{form, lex}]}]`: the
    card file's in its order, then whatever else the claims reach it by, one row for the
    cases of a word."""
    lex = _lexicon_form(root)
    rows = [dict(f) for f in (card or {}).get("forms", [])]
    seen = {f["form"].casefold() for f in rows}
    rest = [{"form": f, "lang": next((c["lang"] for c in idx.get(f, []) if c["lang"]), "")}
            for f in held["forms"]]
    # Of two cases the one the lexicon has stands.
    for f in sorted(rest, key=lambda f: not lex(f)):
        if f["form"].casefold() not in seen:
            seen.add(f["form"].casefold())
            rows.append(f)
    by: dict[str, list[dict]] = {}
    for f in rows:
        by.setdefault(f["lang"], []).append({"form": f["form"], "lex": lex(f)})
    return [{"lang_name": langs.name(lang) if lang else "", "forms": forms}
            for lang, forms in by.items()]


def _entity_ctx(ident: str, refs: list[str], root: Path, base: str = ui.BASE,
                assets: str = ui.ASSETS) -> dict:
    store = stores.load(root)
    rec = store.get(ident)
    if rec is None:
        return {"rec": None, "ident": ident, "base": base}
    idx = alias_index(store)
    contested = sorted(
        {
            c["id"]
            for t in rec["aliases"]
            for c in idx.get(t["form"], [])
            if c["id"] != ident
        }
    )
    lex, cite = _lexicon_form(root), stores.citer(root, base)
    aliases = [
        {**t, "note_html": ui.inline_html(t["note"], store, base, cite),
         "lang_name": langs.name(t["lang"]) if t["lang"] else "",
         "lex": lex(t)}
        for t in rec["aliases"]
    ]
    # The way back to a word's card, derived from the members the card files name.
    words = [{"id": i, "title": c["title"] or c["forms"][0]["form"]}
             for i, c in sorted(stores.cards(root).items())
             if ident in c["members"]]
    located = bool(geo.located(ident, store, root))
    return {
        "rec": {**rec, "aliases": aliases},
        "ident": ident,
        "base": base,
        "gloss": ("" if rec["gloss"] == UNWRITTEN else
                  ui.gloss_html(rec["gloss"], store, base, cite)),
        "links": [_text_link_html(ln, root) if ln.startswith(f"{intertext.KIND}:")
                  else ui.link_html(ln, assets) for ln in rec["links"]
                  if not ui.link_button(ln)],
        # The map, then Wikipedia, however the file has the links.
        "marks": ([ui.map_button(ident, base, assets)] if located else [])
                 + [b for ln in sorted(rec["links"], key=lambda ln: "wikipedia" not in ln)
                    if (b := ui.link_button(ln, assets))],
        "image": _picture(root, rec, base),
        "contested": [{"id": c, "canonical": store[c]["canonical"]} for c in contested],
        "words": words,
        "located": located,
        "props": ui.property_rows(rec, store, root),
        # Where the entry sits in its own class, never the atlas's tree
        # (`entities.kin_parent`).
        "kin_nodes": ui.kin_tree(ident, store),
        "trails": ui.entity_trails(ident, store, root, base),
        "mentions": _mentions(ident, refs, root),
        "perhaps": _perhaps(ident, refs, root),
        **_ann_ctx(annots.for_entity(stores.annotations(root), ident), store, root, base),
    }


def _ann_ctx(anns: dict, store: dict, root: Path, base: str = ui.BASE) -> dict:
    ledger = stores.picture_ledger(root)
    return {"notices": ui.annotation_blocks(anns["top"], store, root, ledger, base,
                                   stores.citer(root, base, lambda _: True)),
            "supplements": ui.annotation_blocks(anns["bottom"], store, root, ledger, base,
                                       stores.citer(root, base, lambda _: True))}


@router.get("/entity/{cls}/{slug}")
@router.get("/partial/entity/{cls}/{slug}")
def entity(request: Request, cls: str, slug: str):
    """The entry, with its own map in it. Addressed as `addresses.entity` writes it: the
    identity's colon is a directory.
    """
    root = _root(request)
    ident = _ident(f"{cls}:{slug}")
    if cls == DISAMBIG:
        return _disambig_card(request, ident, root)
    ctx = _entity_ctx(ident, _leaves(request), root, _base(request),
                      _assets(request)) | {"static": _static(request)}
    if _partial(request):
        return templates.TemplateResponse(request, "edition/_entity.html", ctx)
    rec = ctx.get("rec")
    # Where the entry is mentioned, in the book's own divisions. `None` and not an empty
    # dict where the store holds no such entry: the panel reports a failure to place what
    # it was *asked* to place, and that page makes its own refusal.
    by_folio = (None if rec is None
                else _by_folio(ctx["mentions"]["by_ref"], root))
    return templates.TemplateResponse(
        request,
        "edition/card.html",
        _ctx(
            request,
            partial="edition/_entity.html",
            card_title=rec["canonical"] if rec else ident,
            meta={"title": f"{rec['canonical'] if rec else ident} — "
                           f"{stores.work(root)['title']}",
                  "description": M.entity_description(rec, stores.load(root)),
                  "entity": rec,
                  "image": _entity_preview(root, rec)},
            side_fixed=True,
            pane=True,
            toc_panel=_toc_panel(
                root, [], by_folio, base=_base(request),
                total=sum(ctx["mentions"]["by_ref"].values()) if rec else 0,
                unit="mention",
                # Only where there were pages to place: an entry the corpus does not
                # mention has not failed to be placed.
                absent=("No mention of this entry is placed in the printed "
                        "Contents."
                        if rec is not None and ctx["mentions"]["by_ref"]
                        else "")),
            **ctx,
        ),
    )


def _disambig_card(request: Request, ident: str, root: Path):
    """A contested form's card: the entries claiming it, each with its gloss's opening
    paragraph, and the word's spellings. Never mentions, a map or a Contents tab, which are each member's own.
    """
    base = _base(request)
    store = stores.load(root)
    idx = alias_index(store)
    held = disambiguations(idx).get(ident)
    cite = stores.citer(root, base)
    # The editor's account of the word, and the senses in its order, primary first, where
    # a card file gives them (`entities.parse_card`).
    card = stores.cards(root).get(ident)
    lore = ("" if not card or card["gloss"] == UNWRITTEN else
            ui.gloss_html(card["gloss"], store, base, cite))
    members = []
    for i in card_members(card, held["ids"]) if held else []:
        rec = store[i]
        first = rec["gloss"].strip().split("\n\n")[0]
        members.append({
            "id": i, "canonical": rec["canonical"], "cls": rec["class"],
            "gloss": ("" if rec["gloss"] == UNWRITTEN else
                      ui.gloss_html(first, store, base, cite))})
    title = (card and card["title"]) or (held["forms"][0] if held else ident)
    ctx = {"held": held, "ident": ident, "title": title, "members": members,
           "lore": lore, "drafted": bool(card) and not entities.approved(card),
           "ranked": bool(card),
           "spellings": _card_spellings(card, held, idx, root) if held else [],
           "base": base, "static": _static(request)}
    if _partial(request):
        return templates.TemplateResponse(request, "edition/_disambig.html", ctx)
    return templates.TemplateResponse(
        request, "edition/card.html",
        _ctx(request, partial="edition/_disambig.html", card_title=title,
             meta={"title": f"{title} — {stores.work(root)['title']}"},
             **ctx))


def _place_annotations(html: str, notices: list[dict], supplements: list[dict],
                       root: Path, opened=(), keep=(), chapter: str | None = None
                       ) -> tuple[str, list[dict], list[dict]]:
    """Each section's notice at the top of the narrowest section of it this view shows,
    and its supplement at that section's foot (`ui.place_annotations`).

    A page-attached block, and a section one whose section has no top or foot here, are
    handed back for the template to set above and below the text.

    `chapter` limits the boundaries to one chapter's entries, since a chapter shows its
    neighbours' shared leaves in part.

    Returns new HTML; never write into the record `stores.render` handed out, which is
    cached.
    """
    if not notices and not supplements:
        return html, notices, supplements
    toc = [e for e in load_toc(root) if e.get("id")
           and (chapter is None or e.get("chapter") == chapter)]
    # Level 0 is front matter and nests as a chapter does, the outline's own fold.
    levels = {e["id"]: max(e.get("level") or 0, 1) for e in toc}
    marks = ui.section_marks(html, stores.fragments(root), levels)
    return ui.place_annotations(html, notices, supplements, marks, levels,
                                lambda bs: str(_ann_macro().blocks(bs)),
                                opened=opened, keep=keep)


def _hang_pictures(doc: dict, figs: list[dict], refs: list[dict]) -> dict:
    """Put the figure join into the served HTML: the pictures, and the links.

    **The join stays out of `stores.render`'s cache**, for the reason `el_figure` sets
    out, and runs per request, off `_figures` and `figref_rows`. It is markup and not a
    script's work, so a reader with no script gets the pictures too.

    A figure the join has no row for is left as the renderer wrote it: the records are
    positional to the renderer's handles, and a mismatch means one of the two is stale,
    never that some other figure's picture will do.

    Returns a **copy** of `doc`: written back into the cached record, the placement would
    go stale there.
    """
    m = _fig_macro()
    by_i = {f["i"]: f for f in figs}

    def splice(html: str) -> str:
        html = ui.hang_figures(
            html, lambda i, n: str(m.head(by_i[i], n, i)) if i in by_i else "")
        return ui.link_figrefs(
            html, lambda i, body: str(m.ref(refs[i], body)) if i < len(refs) else "")

    # **The notes carry references too**, and are not in `doc["html"]`: `el_note` holds
    # them aside for the template (`1-132` prints two). The handle index runs across body
    # and notes together, so one `refs` serves both.
    out = {**doc, "html": splice(doc["html"]),
           "notes": [{**n, "html": splice(n["html"])} for n in doc["notes"]]}
    return doc if out["html"] == doc["html"] and out["notes"] == doc["notes"] else out


def _fig_macro():
    """The figure macros, reached as a module for `_ann_macro`'s reason."""
    return templates.env.get_template("edition/_figure.html").module


def _ann_macro():
    """The block macro, reached as a module, so the template stays the only definition
    of what an annotation looks like."""
    return templates.env.get_template("edition/_annotations.html").module


#: A class's heading, as the index and its class page print it.
_ANN_TITLES = {"notice": "Notices", "supplement": "Supplements"}


#: The ledger's `people`, as a reader of the English needs it.
_PEOPLE_EN = {"чукча": "Chukchee", "чукчанка": "Chukchee woman"}


@router.get("/informants")
def informants_page(request: Request):
    """Who told each text: the informant ledger (`edition/informants.json`), one section
    per teller. The tellers are the ledger's and not the encyclopedia's. 404 for a text
    with no ledger.
    """
    root = _root(request)
    doc = informants_store.load(root)
    if doc is None:
        raise HTTPException(404, "this text records no tellers")
    base = _base(request)
    toc = {e["id"]: e for e in load_toc(root) if e.get("id")}
    store = stores.load(root)

    def item(r: dict) -> dict:
        e = toc.get(r.get("item"), {})
        w = r.get("where") or {}
        ent = store.get(w.get("entity") or "")
        return {"number": e.get("number", ""), "title": e.get("title_en") or e.get("title", ""),
                "url": f"{base}/toc/{r['item']}" if r.get("item") in toc else "",
                "ref": r.get("ref", ""), "printed": r.get("printed", ""),
                "place": (ent or {}).get("canonical") or w.get("place") or "",
                "place_url": (f"{base}/entity/{w['entity'].replace(':', '/', 1)}"
                              if ent else ""),
                "when": " ".join(str(x) for x in (r.get("season"), r.get("year")) if x)}

    by: dict[str, list[dict]] = {}
    for r in doc.get("records", []):
        by.setdefault(r.get("narrator"), []).append(item(r))
    tellers = [{"id": n["id"], "name": n.get("name", ""),
                "people": _PEOPLE_EN.get(n.get("people", ""), n.get("people", "")),
                "jesup": (n.get("jesup") or {}).get("form", ""),
                "texts": by.get(n["id"], [])}
               for n in doc.get("narrators", [])]
    tellers.sort(key=lambda t: (-len(t["texts"]), t["id"]))
    told = {r.get("item") for r in doc.get("records", [])}
    un = doc.get("unattributed") or {}
    unattributed = [{"number": toc.get(i, {}).get("number", ""),
                     "title": toc.get(i, {}).get("title_en") or toc.get(i, {}).get("title", ""),
                     "url": f"{base}/toc/{i}"}
                    for i in (un.get("items") or []) if i not in told]
    title = "Tellers"
    return templates.TemplateResponse(
        request, "edition/informants.html",
        _ctx(request, tellers=tellers, unattributed=unattributed,
             sections=un.get("sections") or [], card_title=title,
             meta={"title": f"{title} — {stores.work(root)['title']}",
                   "description": "Who each text was taken down from, where and when, "
                                  "as the line closing it prints it."}))


@router.get("/annotations")
def annotations_index(request: Request):
    """Every annotation, so the store is reachable without knowing a slug."""
    return _annotations_page(request)


@router.get("/annotation")
def annotation_root(request: Request):
    """What `annotation/notice` is trimmed to."""
    return RedirectResponse(_base(request) + "/annotations", status_code=302)


@router.get("/annotation/{cls}")
def annotation_class_index(request: Request, cls: str):
    """One class of annotation: what a reader trims a notice's address to."""
    if cls not in annots.ANNOTATION_CLASSES:
        raise HTTPException(404, f"no annotation class {cls!r}")
    return _annotations_page(request, cls)


def _annotations_page(request: Request, only: str | None = None):
    root = _root(request)
    store = stores.annotations(root)
    base = _base(request)
    groups = [{"cls": cls, "title": _ANN_TITLES[cls],
               "rows": [{"id": k, "title": v["title"], "status": v["status"],
                         "attaches": len(v["attaches"]),
                         "url": f"{base}/{addresses.annotation(k)}"}
                        for k, v in sorted(store.items()) if v["class"] == cls]}
              for cls in annots.ANNOTATION_CLASSES if only in (None, cls)]
    title = _ANN_TITLES[only] if only else "Notices and supplements"
    return templates.TemplateResponse(
        request, "edition/annotations.html",
        _ctx(request, groups=groups, one_class=only is not None, card_title=title,
             meta={"title": f"{title} — {stores.work(root)['title']}",
                   "description": "The editor's own notes over the book: a notice "
                                  "above what it attaches to, a supplement below."}))


def _attached_rows(rec: dict, root: Path, located: dict,
                   base: str = ui.BASE) -> list[dict]:
    """What this annotation is attached to, each as a link where one resolves.

    A `toc:` target is the one that can refuse, where nothing places the section; `why`
    then says so.
    """
    store = stores.load(root)
    toc = {e["id"]: e for e in load_toc(root)}
    rows = []
    for t in rec["attaches"]:
        if t["kind"] == "page":
            leaf = stores.page_names_of(root)[t["value"]]
            rows.append({"label": leaf.said, "why": "page", "url": base + leaf.url})
        elif t["kind"] == "entity":
            ent = store.get(t["value"])
            rows.append({"label": ent["canonical"] if ent else t["value"],
                         "why": t["value"],
                         "url": f"{base}/{addresses.entity(t['value'])}"})
        else:
            entry = toc.get(t["value"])
            label = entry["title"] if entry else t["value"]
            try:
                where = apparatus.locate(root, toc_id=t["value"], **located)
            except Exception:
                where = None
            # The heading's own address (`/chapter/viii/food#intoxicants`), never the bare
            # leaf it opens on.
            where = where or {}
            url = where.get("url")
            rows.append({
                "label": f"{label} ({t['value']})",
                "url": (f"{base}{url}" + (f"#{where['anchor']}" if where.get("anchor")
                                          else "")) if url else "",
                "why": "" if url else
                       "no leaf is witnessed at this section's opening folio",
            })
    return rows


@router.get("/annotation/{cls}/{slug}")
@router.get("/partial/annotation/{cls}/{slug}")
def annotation_card(request: Request, cls: str, slug: str):
    """One annotation's own page, at `addresses.annotation`'s address.

    **Served whatever its status**, unlike the blocks it puts on a page: a `proposed`
    annotation attaches to nothing, and this is where a reviewer reads it.
    """
    root = _root(request)
    ident = f"{cls}:{slug}"
    try:
        annots.split_id(ident)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    rec = stores.annotations(root).get(ident)
    if rec is not None:
        # The raw parse record has no `embed`; `annotation_blocks` adds it, and this page
        # does not go through that.
        rec = rec | {"links": [r | {"embed": ui.youtube_embed(r["url"])}
                               for r in rec["links"]]}
    store = stores.load(root)
    base = _base(request)
    cite = stores.citer(root, base, lambda _: True)
    ctx = {"rec": rec, "ident": ident, "base": base,
           "summary_html": ui.gloss_html(
               annots.expand_links(rec["summary"], rec["links"]), store, base, cite)
           if rec else "",
           "full_html": ui.annotation_full_html(rec, store, base, cite) if rec else "",
           "image": ui.annotation_picture(
               rec, root, stores.picture_ledger(root), base) if rec else None,
           "attached": _attached_rows(rec, root, _located(request), base)
           if rec else [],
           "trails": ui.annotation_trail(rec, _ANN_TITLES[rec["class"]], base)
           if rec else []}
    if _partial(request):
        return templates.TemplateResponse(request, "edition/_annotation.html", ctx)
    return templates.TemplateResponse(
        request, "edition/card.html",
        _ctx(request, partial="edition/_annotation.html",
             card_title=rec["title"] if rec else ident,
             meta={"title": f"{rec['title'] if rec else ident} — "
                            f"{stores.work(root)['title']}",
                   "description": M.plain(ctx["summary_html"])},
             **ctx))


@router.get("/lexicon")
def lexicon_index(request: Request):
    """The words of the book, grouped by the language its pages set, a glossary (`_glossary`)."""
    root = _root(request)
    forms = _forms(root)
    groups = _glossary(root, forms)
    words = sum(g["count"] for g in groups)
    return templates.TemplateResponse(
        request,
        "edition/lexicon.html",
        _ctx(request, groups=groups, pane=True, side_fixed=True,
             here=f"{words} words · {len(forms)} forms",
             meta={"title": f"Lexicon — {stores.work(root)['title']}",
                   "description": f"The native words printed in "
                                  f"{stores.work(root)['title']}, and what they mean: "
                                  f"{words} words in {len(forms)} forms."}),
    )


#: A branch this long is divided by letter.
_BY_LETTER = 60


def _glossary(root: Path, forms: list[dict]) -> list[dict]:
    """`[{name, count, letters: [{letter, words}]}]`, a language each, the empty ones left out,
    with the words of several in a branch of their own, each saying which (`tongues`).
    A word is `{form, means, within, others, …}`: `others` its other spellings, its plural and
    the like, as the dictionary files them, which have no row of their own; `within` the phrase
    it is only ever part of, in pieces, `(the text, the phrase whose card it leads to, or "")`;
    `names` the entries it names, where nothing says what it means. In
    the order of its plain letters.

    One nobody has said the language of is in the last branch, the language worklist."""
    from ..entities import matcher
    from ..rulings import SEVERAL, in_short, meaning
    from ..word_cards import parts
    phrases = frozenset(stores.phrases(root))
    made = matcher(alias_index(stores.load(root)))
    rows, native = stores.dictionary(root), layout.native_langs(root)
    here = {f["form"]: f for f in forms}
    cases: dict[str, list[str]] = {}
    for form in sorted(here.keys() | rows.keys(), reverse=True):    # the small letters first
        cases.setdefault(form.casefold(), []).append(form)

    def filed(form: str) -> tuple[str, str]:
        """The word a form goes under, and what it is of it. Of two that differ in a capital
        one goes under the other where they are said to mean the same, or only one is said
        to mean anything."""
        row = rows.get(form)
        twin = next((t for t in cases[form.casefold()] if t in rows and (
            row is None or (t in here and rows[t][1:5] == row[1:5]))), form)
        row = rows.get(twin)
        word = row.word if row and row.word else twin
        # A spelling of a word no page here has is a word of its own.
        return (word, row.tags if row else "") if word in here else (form, "")
    heads: dict[str, list[dict]] = {}
    for f in forms:
        head, tags = filed(f["form"])
        others = heads.setdefault(head, [])
        if head != f["form"]:
            others.append(f | {"tags": tags})
    of: dict[str, list[dict]] = {}
    for form, others in heads.items():
        f, said = here[form], meaning(rows, form)
        means = in_short(said) if said else ""
        within = said.description.removeprefix("a word of ") if said and not means else ""
        lang = SEVERAL if len(f["langs"]) > 1 else "".join(f["langs"])
        of.setdefault(lang, []).append(f | {
            "means": means,
            # A compound (`Ра́ўчһа-ӈа́wӄај`) is a word with a row here, and led to as one.
            "within": ([(within, within)] if within in phrases or within in here
                       else parts(within, form, phrases)),
            "tongues": [langs.LANGS[c].split(" (")[0] for c in f["langs"]
                        if len(f["langs"]) > 1],
            "names": [] if means or within else _named(root, form, "", made), "plain": addresses.sort_key(form),
            "others": [{"tags": t, "forms": list(of_it)} for t, of_it in groupby(
                sorted(others, key=lambda o: (o["tags"], addresses.sort_key(o["form"]))),
                key=lambda o: o["tags"])]})
    out = []
    for lang in [*(c for c in langs.LANGS if langs.is_tier1(c, native)), ""]:
        if not (words := sorted(of.get(lang, []), key=lambda w: (w["plain"], w["form"]))):
            continue
        letters = [{"letter": "", "words": words}] if len(words) < _BY_LETTER else [
            {"letter": k, "words": list(ws)}
            for k, ws in groupby(words, key=lambda w: w["plain"][:1].upper() or "–")]
        out.append({"name": langs.LANGS.get(lang) or "unassigned", "count": len(words),
                    "letters": letters})
    return out


def _forms(root: Path) -> list[dict]:
    """The lexicon's population, in one list: every form `gt/ocr/` attests, and every one a
    page sets as native that no glyph gave away (`inuk`), but for a misprint the page corrects.

    `langs` is every language the form is of, by the pages and the rulings
    (`word_cards.tongues`), and empty where nobody has said.
    """
    from ..word_cards import tongues
    attested = stores.attestations(root)
    rows = stores.dictionary(root)
    prose = stores.not_native(root)
    ruled = stores.languages(root)
    found = {lookup.norm_form(f["form"]): f for f in _attested_forms(stores.native(root))}
    out = []
    for form in [*found, *sorted(attested.keys() - found.keys() - stores.misprints(root))]:
        said = {lang for _ref, lang in attested.get(form, [])}
        # A line's words are cut at their hyphens, and a suffix is printed with one: `-lqäl`.
        if not said and (form in prose or f"-{form}" in attested):
            continue
        f = found.get(form) or {"key": "", "count": len(attested[form])}
        row = rows.get(form)
        noted = bool(row and row.remark)
        out.append({
            "form": form,
            "key": f["key"] or "",
            "count": f["count"],
            "langs": tongues(said or ruled.get(form, "").split(), ruled.get(form, "")),
            "note": noted,
            "proposed": noted and not row.approved,
        })
    # By the key where there is one, else by the form; at a tie the keyless sort last.
    out.sort(key=lambda r: ((r["key"] or r["form"]).lower(), not r["key"],
                            r["form"]))
    return out


def _attested_forms(native: dict) -> list[dict]:
    """Every Tier-1 form `gt/ocr/` attests, addressable or not (`lookup.attested`).

    `reading lookup` reaches a form with no key only by its exact spelling, and the index
    says so in the row.
    """
    return lookup.attested(native)


@router.get("/partial/alphabet")
def alphabet_fragment(request: Request):
    """The Key, bare, for the modal the bar opens. By the run's kind, which is the
    vocabulary every book shares, and a book with no such run has none to show."""
    root = _root(request)
    run = next((r for r in stores.runs(root) if r.get("kind") == "alphabet"), None)
    if run is None:
        raise HTTPException(404, "no alphabet run in edition/runs.json")
    return templates.TemplateResponse(
        request, "edition/_alphabet_modal.html",
        _ctx(request, run=run, chart=stores.alphabet_chart(root)))


def _form_at(request: Request, name: str) -> str:
    """The form a lexicon address names, or a 404.

    **Found by the hash, then the whole name checked**, so a wrong stem is a 404 and not a
    second spelling of one card. Nothing else is an address: not the form, not its handle
    key (a typing aid for `reading lookup`), not `lang:form`.
    """
    h = addresses.lexicon_hash(name)
    try:
        form = stores.lexicon_addresses(_root(request)).get(h) if h else None
    except stores.AddressCollision as e:
        raise HTTPException(500, str(e)) from None
    if form is None or addresses.lexicon_name(form) != name:
        raise HTTPException(404, f"no form in the lexicon is at {name!r}")
    return form


def _reading(root: Path, form: str) -> dict:
    """What the dictionary says the form means, for its card (`word_cards.reading`), and the
    same word in the workspace's other books, whichever of the two names the other
    (`elsewhere`)."""
    from ..word_cards import parts, reading
    carded = frozenset(stores.lexicon_addresses(root).values())
    said = reading(stores.dictionary(root), form, carded)
    if said["reading"]:
        said["reading"] = {k: parts(v, form, carded) for k, v in said["reading"].items()}
    return {**said, "elsewhere": stores.elsewhere(root, form)}


@router.get("/lexicon/{name}")
@router.get("/partial/lexicon/{name}")
def lexicon_card(request: Request, name: str):
    """One form's card, at `addresses.lexicon(form)`: `lexicon/kuluci-<hash8>`."""
    from ..word_cards import tongues, words_of
    root = _root(request)
    native = stores.native(root)
    form = _form_at(request, name)

    said = _reading(root, form)
    attested = stores.attestations(root).get(form, [])
    phrases = stores.phrases(root)
    on = {r for r, _la in attested} | set(phrases.get(form, ()))
    ruled = stores.languages(root).get(form, "")
    # Named `assigned`, not `langs`, which is the module used below. A `<phr>` names no
    # language, so a phrase's is its ruling's.
    assigned = tongues({la for _r, la in attested} or (ruled.split() if form in phrases else ()),
                       ruled)
    # The phrases it is a word of, but one its reading already leads to.
    led = {to for pieces in (said["reading"] or {}).values() for _, to in pieces}
    ctx: dict = {
        "form": form,
        "base": _base(request),
        "lang": assigned[0] if len(assigned) == 1 else "",
        "langs": [{"code": la, "name": langs.name(la)} for la in assigned],
        "pages": sorted(on),
        "lines": (stores.phrase_lines(root).get(form, [])[:8] if form in phrases
                  else _printed_lines(native, form)),
        "words": (words_of(form, set(stores.lexicon_addresses(root).values()))
                  if form in phrases else []),
        "phrases": [p for p in phrases if p != form and p not in led
                    and (form, form) in words_of(p, {form})],
        "ipa": _ipa_ctx(form) if form else None,
        "note": (ui.gloss_html(said["remark"]["text"], stores.load(root), _base(request),
                               stores.citer(root, _base(request), on.__contains__))
                 if said["remark"] else ""),
        "names": _named(root, form, _base(request)),
        **said,
    }
    if _partial(request):
        return templates.TemplateResponse(request, "edition/_lexicon.html", ctx)
    # Where the form shows up, by division: the pages `gt/ocr/` keys it on, with those
    # `tei/` tags. **A count of pages, not of occurrences**: `f["count"]` is per corpus,
    # which is not a fact about any division.
    rec = _native_form(native, form)
    refs = set(ctx["pages"]) | set(rec["refs"] if rec else ())
    by_folio = _by_folio(dict.fromkeys(refs, 1), root)
    return templates.TemplateResponse(
        request,
        "edition/card.html",
        _ctx(request, partial="edition/_lexicon.html", card_title=form,
             meta={"title": f"{form} — {stores.work(root)['title']}",
                   "description": f"The form {form} as printed in "
                                  f"{stores.work(root)['title']}: on {len(refs)} "
                                  f"page{'' if len(refs) == 1 else 's'}."},
             toc_panel=_toc_panel(
                 root, [], by_folio, base=_base(request),
                 total=len(refs), unit="page",
                 # Only where there were pages to place, as on an entity's card.
                 absent=("No attestation of this form is placed in the printed "
                         "Contents." if refs else "")),
             **ctx),
    )


def _named(root, form: str, base: str, made=None) -> list[dict]:
    """The entry the encyclopedia says this form names, as `[{id, title, cls, url}]`, or [].

    The claim is the alias table's, read by `entities.match` over the form alone, so the
    case ladder that reaches `Kavraˊlɪn` from the row `kavraˊlɪn` on a page reaches it
    here too. A form several claim leads where it does on a page, to their disambiguation;
    all of them are given only where there is none. `made` is `entities.matcher`'s, for a
    caller with many forms.
    """
    from ..entities import match
    store = stores.load(root)
    index = alias_index(store)
    hit = next((h for h in match(form, index, made)
                if h["start"] == 0 and h["end"] == len(form)), None)
    if hit is None:
        return []
    if len(hit["ids"]) > 1 and (ident := hit["disambig"]):
        card, held = stores.cards(root).get(ident), disambiguations(index).get(ident)
        title = (card and card["title"]) or (held["forms"][0] if held else form)
        return [{"id": ident, "title": title, "cls": "disambiguation",
                 "url": f"{base}/{addresses.entity(ident)}"}]
    return [{"id": i, "title": store[i]["canonical"], "cls": store[i]["class"],
             "url": f"{base}/{addresses.entity(i)}"} for i in hit["ids"]]


def _native_form(native: dict, form: str) -> dict | None:
    """This form's record in `gt/ocr/`, by its normalised spelling. `None` where
    the keyed corpus does not attest it."""
    return next((f for f in _attested_forms(native)
                 if lookup.norm_form(f["form"]) == form), None)


def _printed_lines(native: dict, form: str) -> list[dict]:
    """The lines `gt/ocr/` printed this form on, at most eight."""
    rec = _native_form(native, form)
    return rec["lines"][:8] if rec else []


def _ipa_ctx(form: str) -> dict | None:
    """The imputed pronunciation as data, so the template can escape it.

    `speakable` is whether espeak-ng has phonemes for the string."""
    r = ipa.impute(form)
    # A partial imputation has no `ipa` (`ipa.Imputed`), but still has
    # something to say: which characters no rule reaches.
    if not r.ipa and not r.unresolved:
        return None
    phonemes, _dropped = speech.to_espeak(r.ipa) if r.ipa else ("", [])
    return {
        "value": r.ipa,
        "speakable": bool(phonemes),
        # Under the form's own card (`addresses.speech`), never a URL built from the
        # IPA, which would be a file name of combining marks.
        "audio": addresses.speech(form),
        "complete": r.complete,
        "unresolved": list(r.unresolved),
        "hedged": list(r.hedged),
    }


# ------------------------------------------------------------------- the map


@router.get("/geo/atlas.json")
def atlas_json(request: Request):
    """The store's facts about every entity, for the browser to compose maps
    from (`edition_ui.atlas_data`). Serialised with sorted keys, so two builds
    of one tree write the same bytes."""
    body = json.dumps(stores.atlas(_root(request)), sort_keys=True,
                      ensure_ascii=False, separators=(",", ":"))
    return Response(body, media_type="application/json")


@router.get("/geo/shape/{file:path}")
def geo_shape(request: Request, file: str):
    """One shape out of `edition/geo/`, at `addresses.shape`'s address: the file
    the index records for it, served only if the index records it. A path the
    index does not name is a 404 and never a read of whatever sits there."""
    root = _root(request)
    row = next((r for r in geo.index(root)["shapes"].values()
                if r.get("file") == file), None)
    if row is None:
        raise HTTPException(404, f"no shape at {file!r} in {geo.GEODIR}/index.json")
    return send_file(request, geo.geodir(root) / row["file"],
                     media_type="application/json")


#: How the atlas can draw an entry, in a reader's words, and what that means.
MARKS = {
    "shape": ("outline", "drawn with its own outline"),
    "point": ("point", "a point: no source draws an outline for it"),
    "transcluded": ("by its parts", "drawn with the outlines of other entries it covers"),
    "framed": ("no outline", "the map shows the area of the places in it"),
}


@router.get("/atlas")
def atlas(request: Request):
    root = _root(request)
    store = stores.load(root)
    kids = geo.children(store)
    roots = [r["id"] for r in sorted(store.values(), key=entities.title_order)
             if not entities.tree_parent(r) and geo.located(r["id"], store, root)]

    def node(ident: str) -> dict:
        rec = store[ident]
        return {
            "id": ident,
            "canonical": rec["canonical"],
            # What the thing *is*, on every node, since the tree nests across classes (a
            # river inside a land region).
            "cls": rec["class"],
            # How the atlas knows where it is. `transcluded`: somebody wrote down other
            # entities as its extent. `framed`: a box computed from what lies beneath.
            "mark": MARKS["shape" if geo.geo_shapes(rec)
                          else "point" if geo.geo_points(rec)
                          else "transcluded" if geo.geo_refs(rec)
                          else "framed"],
            "children": [
                node(k) for k in kids.get(ident, []) if geo.located(k, store, root)
            ],
        }

    # The class is the heading and the containment tree lives under it: `place` and
    # `water` nest, while a people has an extent and no parent, and would stand flat
    # beside the `place` root. Scoped to located subtrees, unlike the encyclopedia index.
    groups = [{"cls": cls,
               "tree": [node(r) for r in roots if store[r]["class"] == cls]}
              for cls in ENTITY_CLASSES]
    return templates.TemplateResponse(
        request,
        "edition/atlas.html",
        _ctx(
            request,
            groups=[g for g in groups if g["tree"]],
            pane=True,
            side_fixed=True,
            gaps=[v for _k, v in sorted(geo.index(root)["absent"].items())],
            here=f"{len(roots)} root(s) · {len(store)} entities",
            meta={"title": f"Atlas — {stores.work(root)['title']}",
                  "description": f"The places, peoples and waters named in "
                                 f"{stores.work(root)['title']}, on a map."},
        ),
    )


# ---------------------------------------------------------------- the rest


@router.get("/entities")
def entity_index(request: Request):
    return _encyclopedia(request)


@router.get("/entity")
def entity_root(request: Request):
    """What `entity/person` is trimmed to."""
    return RedirectResponse(_base(request) + "/entities", status_code=302)


@router.get("/entity/{cls}")
def entity_class_index(request: Request, cls: str):
    """One class of the encyclopedia: what a reader trims `entity/person/bogoras` to.
    `entity/disambig/` is the list of cards."""
    if cls not in ENTITY_CLASSES:
        raise HTTPException(404, f"no entity class {cls!r}")
    return _encyclopedia(request, cls)


def _encyclopedia(request: Request, only: str | None = None):
    """The encyclopedia, grouped by class and then by containment.

    An entry nests under its parent **where the parent is in the same class**.
    `water:anadyr` is inside `place:chukotka`, and following that edge would file half the
    rivers under *place*; such an entry sits at its own class's top level, and its card
    names the parent.

    Classes stand in `ENTITY_CLASSES`' authored order, every class whether or not it
    holds anything, and entries by their addresses, a person by surname.
    """
    root = _root(request)
    store = stores.load(root)
    rep = stores.check(root)
    # **`kin_parent`, not the atlas's edge**: this page asks what a thing belongs to, so
    # `part-of:` leads. `people:naukans` is `within: place:naukan` and `part-of:
    # people:yupik`, and belongs under the second here.
    kids = entities.kin_children(store)

    def node(ident: str, cls: str) -> dict:
        return {"rec": store[ident],
                "kids": [node(k, cls) for k in kids.get(ident, [])
                         if store[k]["class"] == cls]}

    groups = []
    for cls in ENTITY_CLASSES if only is None else (only,):
        if cls == DISAMBIG:
            continue   # derived from the others' claims; no entry to list
        here = [r["id"] for r in sorted(store.values(), key=entities.title_order)
                if r["class"] == cls]
        tops = [i for i in here if not entities.kin_parent(store[i], store)]
        groups.append({"cls": cls, "count": len(here),
                       "nodes": [node(i, cls) for i in tops]})
    # The disambiguations, derived from the claims, a row a card: its title, its forms,
    # its members in reading order, and whether it has the editor's account of its word
    # yet (`entities.parse_card`).
    disambigs = []
    if only in (None, DISAMBIG):
        authored = stores.cards(root)
        for ident, d in disambiguations(alias_index(store)).items():
            card = authored.get(ident)
            disambigs.append({
                "id": ident, "title": (card and card["title"]) or d["forms"][0],
                "forms": d["forms"],
                "members": [{"id": i, "canonical": store[i]["canonical"]}
                            for i in card_members(card, d["ids"]) if i in store],
                "account": "" if not card or card["gloss"] == UNWRITTEN else
                           "approved" if entities.approved(card) else "proposed"})
        disambigs.sort(key=lambda r: addresses.sort_key(r["title"]))
    title = stores.work(root)["title"]
    if only is None:
        here = f"{rep['entities']} entries · {rep['unapproved']} awaiting review"
        meta = {"title": f"Encyclopedia — {title}",
                "description": f"The people, places, beings and things named in "
                               f"{title}: {rep['entities']} entries."}
    elif only == DISAMBIG:
        told = sum(1 for r in disambigs if r["account"])
        here = f"disambiguations · {len(disambigs)} cards · {told} with an account"
        meta = {"title": f"Disambiguations — Encyclopedia — {title}",
                "description": f"The names {title} uses for more than one entry: "
                               f"{len(disambigs)} cards."}
    else:
        n = groups[0]["count"]
        here = f"{only} · {n} entries"
        meta = {"title": f"{only} — Encyclopedia — {title}",
                "description": f"The {only} entries of the encyclopedia of "
                               f"{title}: {n} entries."}
    return templates.TemplateResponse(
        request,
        "edition/entities.html",
        _ctx(
            request,
            groups=groups,
            disambigs=disambigs,
            disambig_only=only == DISAMBIG,
            one_class=only is not None,
            page_title=meta["title"],
            pane=True,
            side_fixed=True,
            problems=rep["errors"],
            here=here,
            meta=meta,
        ),
    )


@router.get("/places.json")
def places(request: Request):
    """Every place the omnibar goes to, a row each (`omnibar.places`)."""
    return omnibar.send(request, _root(request), "places")


@router.get("/words.json")
def words(request: Request):
    """The text, for the omnibar to search (`omnibar.words`)."""
    return omnibar.send(request, _root(request), "words")


@router.get("/search")
def search(request: Request, q: str = ""):
    root = _root(request)
    hits, ents = [], []
    if q:
        store = stores.load(root)
        for ident, rec in sorted(store.items()):
            hay = [rec["canonical"], ident, rec["gloss"]] + [
                t["form"] for t in rec["aliases"]
            ]
            if any(q.lower() in h.lower() for h in hay):
                ents.append(rec)
        # Whatever this sitting can read, it can find; each hit carries its rank.
        for ref in _leaves(request):
            if len(hits) > SEARCH_HITS:
                break
            path, rank = tei_html.page_source(ref, root)
            if path is None:
                continue
            doc = stores.render(path, root)
            if not doc["ok"]:
                continue
            # The HTML is already escaped, so `strip_markup` also unescapes it, once.
            text = ui.strip_markup(doc["html"])
            for m in re.finditer(re.escape(q), text, re.I):
                a, b = max(0, m.start() - 60), m.end() + 60
                hits.append(
                    {
                        "ref": ref,
                        "rank": rank,
                        "before": text[a : m.start()],
                        "match": m.group(),
                        "after": text[m.end() : b],
                    }
                )
    # One past the cap is how a cut list is told from one that happens to fill it.
    cut = "the first " if len(hits) > SEARCH_HITS else ""
    hits = hits[:SEARCH_HITS]
    return templates.TemplateResponse(
        request,
        "edition/search.html",
        _ctx(
            request,
            q=q,
            hits=hits,
            ents=ents,
            meta={"title": f"{q} — search", "noindex": True},
            here=f"{cut}{len(hits)} in the text, {len(ents)} in the encyclopedia",
        ),
    )


@router.get("/lexicon/{name}/speech.wav")
def lexicon_speech(request: Request, name: str):
    """A form's imputed pronunciation, spoken, at `addresses.speech(form)`, only for a
    form the lexicon holds (`_form_at`). `.wav` on the address for `_leaf_urls`' reason."""
    r = ipa.impute(_form_at(request, name))
    if not r.ipa:
        raise HTTPException(404, f"no pronunciation is imputed for {name!r}")
    try:
        wav = speech.wav_for(r.ipa)
    except speech.Unspeakable as e:
        return Response(str(e), status_code=400, media_type="text/plain")
    return Response(wav, media_type="audio/wav")


@router.get("/edit-english/{ref}/{src}")
def edit_english(request: Request, ref: str, src: str):
    """A block's English on the editor's screen, which this process serves on another port."""
    return RedirectResponse(f"{screen(request, 'english')}/blocks?refs={norm_ref(ref)}#{src}")


class Ratify(BaseModel):
    id: str


class Spelling(BaseModel):
    #: The spelling as it stood in the form, by which its row is found; none for a new one.
    was: str = ""
    form: str = ""
    lang: str = ""
    auto: str = "no"
    note: str = ""
    shared: bool = False


class EntrySave(BaseModel):
    """An entry's form (`entity_edit.fields`), and which entry it was opened on."""
    id: str
    cls: str
    slug: str
    name: str = ""
    inside: str = ""
    position: str = ""
    description: str = ""
    spellings: list[Spelling] = []


@router.post("/ratify")
@fetched
def ratify(request: Request, body: Ratify):
    """`_ratify` *returns* `{"error": …}` for a domain refusal; `fetched` is for what
    **raises** inside it, which `entry.js` could not parse as an HTML traceback."""
    return ui._ratify(body.id, _root(request))


@router.get("/entity-form/{ident}")
def entity_form(request: Request, ident: str):
    """The form that takes the place of an entry's card."""
    from .. import entity_edit as X
    from ..entities import pointing
    root = _root(request)
    if (got := X.fields(ident, root)) is None:
        raise HTTPException(404, f"no entry {ident}")
    store = stores.load(root)
    return templates.TemplateResponse(request, "edition/_entity_form.html", {
        "f": got, "classes": [c for c in ENTITY_CLASSES if c != "disambig"], "review": store[ident]["review"],
        "points": pointing(ident, root),
        "names": sorted((i, r["canonical"]) for i, r in store.items())})


@router.post("/entity/save")
@fetched
def entity_save(request: Request, body: EntrySave):
    from ..entity_edit import save
    said = body.model_dump()
    got = save(said.pop("id"), said, _root(request))
    return got | ({"href": f"{_base(request)}/{addresses.entity(got['id'])}"}
                  if got.get("id") else {})


@router.post("/entity/delete")
@fetched
def entity_delete(request: Request, body: Ratify):
    from ..entity_edit import delete
    return delete(body.id, _root(request))


@router.get("/static/{name}")
def site_mark(request: Request, name: str):
    """A redirect for the site marks, which `edition/entities/` records and bookmarks may
    name at this path."""
    return RedirectResponse(f"{_assets(request)}/site/{name}", status_code=308)


router.include_router(issues.router)
register(Editor(name="edition", port=ui.PORT, home="/", router=router))
