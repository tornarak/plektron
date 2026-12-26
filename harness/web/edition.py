"""Routes for the reading view, `harness edition serve`.

The judgement stays in `harness/edition_ui.py`: what a gloss's little markup
means, what an imputed pronunciation is allowed to claim, which fields of a
record must reach the page, and the two guarded writes. What moved here is the
routing and the shape of each response, and what moved to the templates beside
this file is every piece of markup that used to be an f-string.

**The escaping is the reason this was worth doing.** Jinja autoescapes, so a
value reaches the page as text unless something says otherwise — where before it
was escaped if whoever wrote that line remembered. `entity_card` escaped
`canonical`; `entity_index` interpolated the same field raw two functions later.
What is marked `| safe` is a renderer's output that escapes its own inputs —
`tei_html`'s page HTML and the gloss markup built by `edition_ui.gloss_html`
among them. The map is no longer one: `geomap.js` composes it in the page.
"""

from __future__ import annotations

import json
import re
from html import escape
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
    figrefs,
    geo,
    intertext,
    ipa,
    keying,
    langs,
    layout,
    lexicon,
    lookup,
    pictures,
    rulings,
    speech,
    tei_html,
)

# `annots`, not `annotations`: `from __future__ import annotations` above already
# binds that name at module scope, and the shadowing would be silent until
# something called a method on the feature object.
from .. import annotations as annots
from .. import edition_ui as ui
from .. import figures as F
from .. import informants as informants_store
from ..detectors import _fold, resolve_break_hyphens
from ..entities import (
    DISAMBIG,
    ENTITY_CLASSES,
    UNWRITTEN,
    alias_index,
    card_members,
    disambiguations,
    split_id,
)
from ..refs import parse_ref
from ..state import MILESTONE_UNITS, load_toc, toc_containing
from . import Editor, mapshots, register, stores, templates
from . import meta as M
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
    """Whether this app is rendering a static build. A page then leaves out what
    only a live server answers — search, and the editor's writes — rather than
    offering a control that would 404 on the host."""
    return bool(getattr(request.app.state, "static", False))


def _partial(request: Request) -> bool:
    """Whether the card was asked for bare, as the stack and a preview want it.

    **A path, not a query.** `/partial/entity/…` is a document of its own, and a
    static host serves a file by its path and ignores the query — so a fragment
    told apart only by `?partial=1` could not be written beside its page at all.
    A prefix rather than a suffix because every card's own segment is `:path`
    and would swallow a trailing `/partial`. Read off the route that matched, so
    one handler serves both spellings and the two cannot drift. FastAPI puts
    the router's own route there, unprefixed; the mount is stripped in case a
    version hands over the included copy instead.
    """
    path = request.scope["route"].path
    return path.removeprefix(_base(request)).startswith("/partial/")


def _listing(request: Request) -> list[str]:
    """The collapsed listing prev/next walks, a run standing as its first leaf. A
    sweep over the text wants `_leaves`, or it misses the inside of every chapter."""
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


def _lightbox(ref: str, kind: str, root: Path, base: str) -> dict:
    """What a link needs to open this leaf in the lightbox, as `exempt.html` shows
    it: the editor's leaf where there is one, as its two layers where they are
    built, else the scan. `url` is the leaf's page, for a reader with no script."""
    master, layers = _leaf_urls(ref, root, base)
    full = master or f"{base}/page/{ref}.png"
    return {"url": f"{base}/page/{ref}", "full": full,
            "src": layers["lines"] if layers else full,
            "under": layers["colour"] if layers else "",
            "caption": f"{kind}, scan {ref}"}


def _ctx(request: Request, **kw) -> dict:
    """The keys `edition/base.html` needs on every page.

    `state` carries the mount prefix because the scripts are cached static files
    served from one place and cannot hold it themselves. A route's own `state`
    is merged over it, so no route has to restate the prefixes.
    """
    base, assets = _base(request), _assets(request)
    root = _root(request)
    work = stores.work(root)
    # `meta` is a route's say about its own head, `meta.head`'s keywords; a route
    # that says nothing is described as the work. Prev/next/up come from the
    # neighbours the page row already shows, so the two cannot disagree.
    m = dict(kw.pop("meta", None) or {})
    m.setdefault("title", work["title"])
    nav = {"up": f"{base}/"}
    for rel in ("prev", "next"):
        if kw.get(rel):
            nav[rel] = f"{base}/page/{kw[rel]}"
    m.setdefault("links", nav)
    out = {"base": base, "assets": assets, "here": "", "static": _static(request),
           "lang": layout.lang(root),
           "meta": M.head(root, work, request.url.path, base, **m),
           # The header links two runs by id; a tree that declares neither
           # should not carry two dead links on every page.
           "run_ids": {r.get("id") for r in stores.runs(_root(request))},
           # The book's own map, for the bar: the first leaf a human ruled one.
           "map_leaf": next((_lightbox(r, "map", _root(request), base)
                             for r in tei_html._sorted_refs(
               [r for r, k in stores.leaf_kinds(_root(request)).items() if k == "map"])), None),
           "work": work,
           # The tellers' page, on a text whose items name them.
           "has_tellers": (Path(root) / informants_store.PATH).exists(),
           # The translation's authors, for the disclaimer; None where none.
           "translators": stores.translators(root),
           # The landing page above this text, on a site that has one.
           "home": getattr(request.app.state, "home", None),
           **kw}
    out["state"] = {"base": base, "assets": assets, "static": _static(request),
                    **(kw.get("state") or {})}
    return out


# ------------------------------------------------------------------ the text


def _run_level(tree: list[dict], root: Path) -> list[dict]:
    """The outline's divisions at the level a text's runs are cut at.

    *The Chukchee*'s runs are its chapters, the ToC's top level, and the tree is
    returned as it is. The 1900 *Materials* runs its numbered texts, one level
    down: there a Section is a heading over its texts and no destination, and
    listed as a division it carried every text again beneath it, after each had
    its own row (the editor, 2026-12-01). So a division above the run level
    stands as a heading alone (`heading_only`), and its sections follow it as
    divisions of their own, each placed or listed unlocated by the same rule.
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

    **Two orders, one list.** The scan order is the binding's and is what
    prev/next walk; the Contents' order is the book's and is what a reader
    recognises. They agree wherever a division can be *placed* — and a division
    is placed only by a witness:

        a run that declares it     `toc_id` on a chapter run is the milestone that
                                   opens it; on a declared run it is the editor's
                                   own word in `edition/runs.json`
        a milestone                where no run does, the one leaf the text opens
                                   the heading on
        the folio index            where neither, the leaf that prints the entry's
                                   `page_start`, and only if this view serves it

    A division nothing places is **listed where the Contents puts it** — just
    before the next division that is placed — and marked as unlocated, so the
    outline stays whole without the list claiming a leaf for it. The nearest
    chapter would be a guess that looks exactly like knowledge.

    One row per listing entry, each saying what it is:

        part    a change of part, off the ref alone
        run     a run's head leaf, carrying the division(s) it is and their
                sections; or an apparatus run with no entry of its own
        leaf    a leaf a human ruled not text — plate, map, or a blank or cover
                with a division on it
        covers  the covers in a row with no division on any of them
        page    pages served alone, with any division the folio index opens here
        toc     a division nothing places

    **A blank with no division has no row.** It is still in the listing, so
    prev/next walk it and the build reaches it; a reader looking for where to go
    has no use for it.

    **A page with no division of its own joins the division before it**, by
    `chapters.py`'s arithmetic and under its rule: the leaf must be the next one
    after that row's last, and the next Contents entry must be placed or absent,
    because an unplaced one might open on this very leaf and nothing is derived
    past a gap.

    A chapter says how much of its text can be shown, as a count, where a leaf
    of it has no generated page yet (no ground truth): a cover or the Contents
    is not text, so it is never counted.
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
    folios = stores.folio_by_ref(root)
    tree = _run_level(_toc_tree(load_toc(root), root, served, base), root)
    by_toc = {r["toc_id"]: r for r in every if r.get("toc_id") and r.get("refs")}

    def _stands_for(ref: str) -> str:
        """The listing entry a leaf is under: its run's head, else itself."""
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
        # A heading the text opens exactly once is placed on that leaf even
        # where no run derives from it — the milestone is the same witness a
        # chapter run rests on, and `heading_urls` already links the row there.
        # Then the folio index, strongest witness first as it orders them. The
        # first witness this listing carries wins, and none means unplaced.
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

    # **A division the listing dropped is still in the Contents.** A chapter
    # with no generated page has no leaf to stand for it and
    # `in_reading_order` leaves it out, rightly — prev/next should not walk a
    # reader into twenty leaves of nothing. The outline is a different question:
    # the book has that chapter, and its row says how much of it is here, which
    # for that chapter is none. Its run still renders, every leaf a gap that
    # says why, so the row has somewhere to send a reader.
    walk = tei_html._sorted_refs([*refs, *at.values()])
    rows: list[dict] = []
    part = None
    k = 0           # the next top-level division not yet emitted, in ToC order
    # A part heading divides volumes; a text bound in one (the 1900 *Materials*)
    # has nothing to divide, and "Part 1" over the whole book says nothing.
    several = len({parse_ref(r)[0] for r in walk}) > 1
    for ref in walk:
        p = parse_ref(ref)[0]
        if p != part and several:
            rows.append({"kind": "part", "n": p})
            part = p
        here = placed_at.get(ref, [])
        if here:
            # The unplaced divisions the Contents puts before the last one that
            # lands here go out first, so the outline keeps the book's order —
            # including one between two divisions that share this leaf.
            last = tree.index(here[-1])
            while k <= last:
                node = tree[k]
                k += 1
                if node.get("id") not in at:
                    rows.append({"kind": "toc", "nodes": [node]})
        run = heads_of.get(ref)
        own = [n for n in here if n.get("id") in by_toc]
        if run is not None and len(own) > 1:
            # **Several texts open on one leaf** (`157—161`, the fables on 1-458):
            # each has a run of its own, so each is a row of its own and links to
            # its own run. Set as one row they read as one line, run together,
            # and every title linked to whichever run the leaf mapped to.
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
            kind, url = kinds[ref], f"{base}/page/{ref}"
            if kind == "blank" and not here:
                continue
            thumb = f"{base}/thumb/{ref}.jpg" if kind in ui.THUMBS else ""
            shown = _lightbox(ref, kind, root, base) if thumb else None
            if kind == "cover" and not here:
                # **A division's title page comes after its heading.** A Section
                # of the 1900 *Materials* is a heading over its texts, emitted
                # just before the first one's row — after the title leaf before
                # it, which was then listed under the previous Section's last text
                # (`Отдѣлъ II.`, 1-213). So the headings due at the next text leaf
                # go out first. Front matter claims none: the book's title leaves
                # are the book's, not its Introduction's.
                nxt = next((r for r in walk[walk.index(ref) + 1:]
                            if kinds.get(r) not in ("cover", "blank")), None)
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
            leaf = {"ref": ref, "url": f"{base}/page/{ref}", "folio": folios.get(ref)}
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
    declared = layout.image(root)
    cover = ({"src": cover_url(root, _base(request), COVER_WIDTHS[0]),
              "full": cover_url(root, _base(request), COVER_WIDTHS[-1]),
              "caption": declared["caption"]} if declared else None)
    return templates.TemplateResponse(
        request,
        "edition/index.html",
        _ctx(request, refs=refs, here=here,
             rows=_outline(request), cover=cover,
             meta={"title": work["title"], "kind": "book", "description": desc,
                   "image": preview(root)}),
    )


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
    """A cover or the map, small, for the index: the editor's leaf where there is
    one, else the scan, as the leaf's own page chooses. An SVG master has no raster
    to shrink, so its scan stands in."""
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
#: width a link preview (Open Graph) prefers. One picture, declared once.
COVER_WIDTHS = (640, 1200)


#: A chapter's own picture, keyed by ToC id, in the shape of `layout.image`: an
#: editor's choice per chapter, so declared, and a chapter without one takes the
#: text's.
CHAPTER_IMAGES = "chapter_images.json"


def chapter_images(root: Path) -> dict[str, dict]:
    p = Path(root) / "edition" / CHAPTER_IMAGES
    return json.loads(p.read_text(encoding="utf-8"))["images"] if p.exists() else {}


def _declared(root: Path, toc_id: str = "") -> dict | None:
    """The text's image, or with `toc_id` that chapter's own — and only its own:
    the fallback to the text's is the caller's (`preview`), so a URL for a
    chapter's picture never serves a different one."""
    return chapter_images(root).get(toc_id) if toc_id else layout.image(root)


def cover_source(root: Path, toc_id: str = "") -> Path | None:
    """The file behind a declared image, the editor's crop over the machine's, or
    None where none is declared. Nothing infers one."""
    declared = _declared(root, toc_id)
    if not declared:
        return None
    if "file" in declared:
        # A picture from outside the book, kept in the text's tree.
        return Path(root) / declared["file"]
    if "leaf" in declared:
        # The leaf's own raster, as `scans extract` cut it.
        from ..lines import raster_path
        return raster_path(declared["leaf"], root)
    ref, key = declared["fig"].split("/")
    return F.crop_source(ref, key, root)[0]


def cover_url(root: Path, base: str, width: int, toc_id: str = "") -> str | None:
    if not _declared(root, toc_id):
        return None
    return (f"{base}/{addresses.cover(toc_id, width)}" if toc_id
            else f"{base}/cover-{width}.jpg")


def preview(root: Path, toc_id: str = "") -> dict | None:
    """A view's link-preview picture for `meta.head`: the chapter's, else the text's."""
    for tid in ((toc_id, "") if toc_id else ("",)):
        if declared := _declared(root, tid):
            return {"src": cover_url(root, "", COVER_WIDTHS[-1], tid),
                    "alt": declared["caption"]}
    return None


def _cover(root: Path, width: int, toc_id: str = "") -> Response:
    if width not in COVER_WIDTHS:
        raise HTTPException(404, f"no cover at width {width}: {COVER_WIDTHS}")
    declared = _declared(root, toc_id)
    if declared is None:
        raise HTTPException(404, f"no image declared for {toc_id}"
                                 f" in edition/{CHAPTER_IMAGES}" if toc_id else
                                 f"{root.name} declares no `image` in its project.json")
    try:
        data = ui.leaf_thumb(cover_source(root, toc_id), width, declared.get("turn", 0))
    except OSError:
        raise HTTPException(404, f"no crop for {declared.get('fig') or declared.get('leaf') or declared.get('file')} — "
                                 "`harness fig crops --all` builds them") from None
    return Response(data, media_type="image/jpeg")


@router.get("/cover-{width}.jpg")
def cover(request: Request, width: int):
    return _cover(_root(request), width)


@router.get("/cover/{name}.jpg")
def chapter_cover(request: Request, name: str):
    """At `addresses.cover`'s address, whose toc id is lowercased. Folded back
    through the ids that declare a picture (`chapter_images`), refusing two that
    fold together rather than picking one."""
    lowered, _, width = name.rpartition("-")
    if not lowered or not width.isdigit():
        raise HTTPException(404, f"{name!r} is not TOC-ID-WIDTH")
    root = _root(request)
    ids = [t for t in chapter_images(root) if t.lower() == lowered]
    if len(ids) > 1:
        raise HTTPException(500, f"toc ids {ids} fold to one cover address")
    if not ids:
        raise HTTPException(404, f"no image declared for a toc id folding to {lowered!r}"
                                 f" in edition/{CHAPTER_IMAGES}")
    return _cover(root, int(width), ids[0])


#: The widths an entity's own file is served at: the card's, and the lightbox's.
ENTITY_IMAGE_WIDTHS = (330, 1920)


def _picture(root: Path, rec: dict, base: str = ui.BASE) -> dict | None:
    """`pictures.resolve`, with a repository file's two URLs filled in: the card
    serves it (`entity_image`), where a Commons picture is hotlinked."""
    pic = pictures.resolve(rec, stores.picture_ledger(root))
    if pic and pic.get("local"):
        at = f"{base}/{addresses.entity(rec['id'])}/image"
        pic = {**pic, "thumb": f"{at}-{ENTITY_IMAGE_WIDTHS[0]}.jpg",
               "full": f"{at}-{ENTITY_IMAGE_WIDTHS[-1]}.jpg"}
    return pic


@router.get("/entity/{cls}/{slug}/image-{width}.jpg")
def entity_image(request: Request, cls: str, slug: str, width: int):
    """An entry's own picture, a file the repository keeps (`image: file:`),
    scaled as a leaf's thumbnail is. Only an entry's declared file is reachable
    here: the path comes from the entry, never from the request."""
    root = _root(request)
    rec = stores.load(root).get(f"{cls}:{slug}")
    if width not in ENTITY_IMAGE_WIDTHS or rec is None \
            or not pictures.is_file(rec["image"]):
        raise HTTPException(404, f"{cls}:{slug} keeps no picture of its own at {width}")
    path = layout.shared(root, rec["image"][len(pictures.FILE_PREFIX):])
    try:
        data = ui.leaf_thumb(path, width)
    except OSError:
        raise HTTPException(404, f"{path} — the entry names a file that is not "
                                 "there; `entity check` says so") from None
    return Response(data, media_type="image/jpeg")


def _entity_preview(root: Path, rec: dict | None) -> dict | None:
    """An entity card's picture: its map, where the atlas draws it — the card the
    atlas pane opens onto — else its own picture, else none. Never the text's."""
    if rec is None:
        return None
    if got := map_preview(root, rec["id"]):
        return got
    pic = _picture(root, rec, "")
    return {"src": pic["full"], "alt": rec["canonical"]} if pic else None


def map_preview(root: Path, ident: str) -> dict | None:
    """An entity's map as its link-preview picture, where the atlas draws one. None
    as well where Node is missing: no picture states nothing false, and the
    route below refuses, so a build that links one reports it."""
    try:
        drawn = ident in stores.map_svgs(root)
    except mapshots.Unavailable:
        return None
    return {"src": f"/{addresses.map_preview(ident)}",
            "alt": f"{stores.load(root)[ident]['canonical']}, on the map"} if drawn else None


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

    A separate tree from `/page/{ref}.png` because these are different artefacts
    for different jobs: this is the picture inline in the prose and the thing an
    epub will embed, where the page raster behind the scan card shows a figure
    where it sits. `missing=` names the verb rather than the path, as the raster
    route does — a derived tree that has not been built is a command away, and
    saying which command is the whole difference between a 404 and a fix.

    **Resolved through `figures.crop_source`, so a human's touched-up version in
    `edition/fig-img/` wins over the machine crop** — one resolver, shared with every
    other consumer, rather than a second opinion about which file is current.
    """
    if not ui.REF_OK.match(ref) or not key.isalnum():
        raise HTTPException(404, f"{ref!r}/{key!r} is not a figure crop")
    path, _rank = F.crop_source(ref, key, _root(request))
    return send_file(
        request, path,
        missing=f"no crop for {ref}|{key} — scans/fig-crops/ is derived; "
                "build it with `harness fig crops --all`",
    )


def _figures(ref: str, root, doc: dict, base: str = ui.BASE) -> list[dict]:
    """Which pictures hang on which `<figure>`, one row per figure the page has.

    **This is the join the renderer refuses to do**, and it is here because here
    is where both keys are in hand — the page, which `stores.render` is cached on,
    and the three figure stores, which `stores.fig_layout` is cached on. A `<figure>` in the HTML says only what the page says; the boxes arrive
    beside it and are re-derived whenever their stores move.

    A row carries the built crops out of `scans/fig-crops/` plus the float side
    and width the box implies, and `_hang_pictures` renders it into the page.
    Several crops per figure is the ordinary case, not an edge one — the store
    spells `1-276`'s fig. 140 in two boxes, and they stack under its one caption.

    **A figure opens in the lightbox, not in the stack**, so nothing here builds
    a `crop_style` for one. The stack is for what a reader has to fetch and then
    read beside the text; a picture is already on the page and the only thing
    wanted from it is size.
    """
    lay = stores.fig_layout(ref, root)
    rows = F.resolve_figures(doc.get("figures") or [], lay["figures"])
    figs = []
    for r in rows:
        f = r["figure"]
        if f is None:
            figs.append({"i": r["i"], "n": r["n"], "why": r["why"], "crops": []})
            continue
        # **One width per crop, taken from that crop's own box.** `side` is the
        # figure's — it floats as one block — but the pictures inside it keep their
        # own sizes. Handing the group's `width_frac` to every crop is what drew
        # `2-085`'s 304 px part at 1202 px; see `figures.layout`.
        parts = {p["zone_id"]: p for p in f.get("parts") or []}
        figs.append({
            "i": r["i"], "n": r["n"], "why": "",
            "crops": [{"url": f"{base}/fig/{ref}/{F.zone_suffix(z)}.png",
                       "width": (parts.get(z) or f).get("width_frac", 1.0)}
                      for z in f["zone_ids"]],
            "side": f.get("side", "full"),
            "width": f.get("width_frac", 1.0),
        })
    return figs


#: What became of one cross-reference, in the order a reader meets the states:
#: it points at a picture, or one of the three things that stopped it.
FIGREF_STATES = ("link", "another author's", "outside the book's numbers",
                 "a store declined")


def figref_census(root, refs: list[str], tick=None) -> dict:
    """Every cross-reference on the named pages, and what became of it.

    **It goes through `figref_rows`, which is the point.** The join it censuses
    is the one the reading view serves, over three stores and two guards, and a
    census that re-implemented it would be a second answer to the same question —
    free to disagree with the page and to go on disagreeing unnoticed, which is
    what a census is supposed to prevent. So this walks pages and shapes rows;
    every judgement in it is the view's own.

    It was written after a hand sweep found seven references linking to this
    book's pictures under Nelson's, Hough's and Teit's numbers. That sweep was
    five throwaway scripts, none of which agreed on what to count, and the defect
    had been servable for as long as the marks existed because nothing counted
    them at all. `docs/decisions.md`.

    Reports; never gates. A refused reference is the guard working, and the one
    number here that could look like a defect — `a store declined` — is the
    figure track's worklist rather than an error.
    """
    from .. import tei_html
    from ..parallel import ptrack

    # Serial rather than pooled, and ticked all the same: the work per page is a
    # cached render plus a join, so a pool would buy little, and a corpus sweep
    # is 800 pages of it and would otherwise sit silent.
    rows, pages = [], 0
    for ref in ptrack(refs, tick):
        path, rank = tei_html.page_source(ref, root)
        if path is None:
            continue
        doc = stores.render(path, root)
        # `figref_rows` is positional to the page's handles and empty where it
        # prints none, so it is the whole of what this needs — the handles are
        # not read here at all, which is what keeps the two from drifting apart.
        here = figref_rows(doc, root)
        if not here:
            continue
        pages += 1
        for r in here:
            rows.append({
                "ref": ref,
                "rank": rank,
                "prints": r["label"],
                "state": ("link" if r["pairs"] else
                          "another author's" if r["why"].endswith(
                              "not this book's") else
                          "outside the book's numbers" if r["why"].startswith(
                              "this book prints no") else
                          "a store declined"),
                # The handle, not a URL: it is what `openFigure` is given and what
                # `fig crops` writes, so a row can be chased into either store.
                "points_at": " ".join(r["pairs"]),
                "why": r["why"],
            })
    return {"rows": rows, "pages": pages,
            "counts": [{"state": s,
                        "marks": sum(1 for r in rows if r["state"] == s)}
                       for s in FIGREF_STATES]}


def figref_rows(doc: dict, root, base: str = ui.BASE) -> list[dict]:
    """Where each cross-reference in the prose points — the join the renderer
    refuses to do, for `_figure_state`'s reason and in its manner.

    One row per handle, positional to `doc["figrefs"]`, carrying what the anchor
    is built from: `pairs` (`ref/key`, the id a card is built from), `url` (a real
    crop, so the anchor is a working link before any script and middle-clicks),
    the label the card is titled with, the `caption` it reads under, and `why`
    where nothing resolved.

    **An unresolved reference is left as text, and says so on hover.** 58 of the
    corpus's 659 refuse — a plate whose figure `gt/fig/` has not boxed, a bare
    `Fig. 1` no text page carries — and each names the store that declined. The
    alternative is linking to the nearest candidate, which on a page of
    near-identical harnesses and lamps is invisible when wrong.

    **Another author's plate is not a link at all.** Bogoras cites Nelson,
    Schrenck, Murdoch and Sauer by plate number in his footnotes, in the same
    words he uses for his own, and `Sauer, Plate XIV` collides with this book's
    Plate XIV outright. `tei generate` refuses to *mark* one, so a page reaches
    here carrying none; the guard keeps that from resting on the generator alone,
    since pointing one at this book's leaf is the failure it exists to prevent.
    """
    handles = doc.get("figrefs") or []
    if not handles:
        return []
    names = stores.authority_names(root)
    loi = stores.loi_run(root)
    by_plate = stores.by_plate(root, loi)
    by_number = stores.by_number(root)
    # **A plate's caption is the printed list's, and a figure's is the one under
    # the picture.** `resolve` reads the second off `gt/fig/` and leaves the first
    # empty on purpose: a plate is several pictures under several captions and
    # none of them is the plate's own, which only the List of Illustrations sets.
    # So the same caption reaches the card whichever end a reader clicked from —
    # the list, or the sentence that sent them to it — and a card pinned from one
    # is the card pinned from the other, `openFigure`'s id being the pictures.
    plate_captions = {str(e.get("number")): e.get("caption") or ""
                      for e in stores.run_store(root, loi)["entries"]
                      if e.get("kind") == "plate"} if loi else {}
    plates, figs = stores.printed_numbers(root)
    out = []
    for h in handles:
        # **Computed before the guards, so every row carries it.** A refused row
        # used to have an empty label, which the page could afford — its anchor
        # shows the printed numeral and its reason, not a label — and a census
        # cannot: `figrefs` has to be able to print what the page prints beside
        # what became of it, and a blank there would name no reference at all.
        label = (f"Plate {h['number']}" if h["kind"] == "plate" else
                 f"Plate {h['plate']}, Fig. {h['number']}" if h["plate"] else
                 f"Fig. {h['number']}")
        who = figrefs.foreign_citation(h.get("before") or "", names)
        if who:
            # **The reason names what the reader is looking at.** This said
            # "plate" whatever the reference was, which was tolerable while the
            # guard mostly caught plates and is not now that it catches a run of
            # figures — `Teit's plate` under a sentence printing `Fig. 128` sends
            # the reader looking for a plate that is not there. `Ibid.` stands
            # where a name would and cannot take a possessive.
            what = "plate" if h["kind"] == "plate" else "figure"
            out.append({"pairs": [], "url": "", "label": label, "caption": "",
                        "why": ("the work last cited, not this book's"
                                if who == "Ibid." else
                                f"{who}'s {what}, not this book's")})
            continue
        # **The second witness, and it is asked even where the first said
        # nothing.** `foreign_citation` reads the prose in front of the numeral
        # and can only refuse what its furniture has been taught; this asks
        # whether the book prints such a picture at all, which no sentence can
        # confuse. Both must pass before a reference is treated as this book's.
        off = figrefs.outside_the_book(h, plates, figs)
        if off:
            out.append({"pairs": [], "url": "", "label": label, "caption": "",
                        "why": off})
            continue
        r = figrefs.resolve(h, by_number, by_plate,
                            lambda leaf: stores.figure_boxes(leaf, root),
                            lambda leaf: stores.captions_on(leaf, root))
        caption = r["caption"] or (plate_captions.get(h["number"], "")
                                   if h["kind"] == "plate" else "")
        first = r["pairs"][0].split("/") if r["pairs"] else None
        out.append({
            "pairs": r["pairs"],
            "url": f"{base}/fig/{first[0]}/{first[1]}.png" if first else "",
            "label": label,
            "caption": caption,
            "why": r["why"],
        })
    return out


#: What each leaf kind tells the reader they are looking at. One sentence, and it
#: says only what the ruling says — the store holds "a human ruled this a blank",
#: never a measurement of the paper, so the wording is about the ruling and not
#: about the leaf. A kind with no entry falls back to the bare "not a text page",
#: which is what every one of these pages said before there were kinds.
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
    return [{
        "n": f["n"],
        "caption": f["caption"],
        "crops": [f"{base}/fig/{ref}/{F.zone_suffix(z)}.png"
                  for z in f["zone_ids"]],
    } for f in F.in_printed_order(figs)]


def _exempt_page(request: Request, ref: str, root):
    """A page a human ruled not a text page, shown as what it actually is.

    **The kind is read, never inferred** — `zones.LEAF_KINDS`, written by a human
    in `zones edit` at the raster. This picked between two shapes on whether the
    figure store had boxes here, which was the only fact available and is a fact
    about a *different store*: under it a blank verso and the volume's folding map
    were one case, because neither had boxes, and the page could say no more than
    "a human ruled scan 1-361 out of the transcription tracks".

    What the kind may decide is presentation. It does not decide the *pictures*:
    `gt/fig/` still says which crops exist and `in_printed_order` still sorts them,
    so a plate with no boxes drawn yet shows its leaf rather than an empty frame.
    The kind chooses how the leaf is framed and what the page tells the reader it
    is looking at; it never manufactures content the stores do not hold.
    """
    kind = tei_html.leaf_kind(ref, root)
    plates = _plates(ref, root, _base(request))
    leaf_url, layer_urls = _leaf_urls(ref, root, _base(request))

    refs = _listing(request)
    i = refs.index(ref) if ref in refs else -1
    # No folio: an exempt page has no TEI and so no `<pb>` that recorded one, and
    # these are the pages that print none anyway.
    here = ref
    return templates.TemplateResponse(
        request,
        "edition/exempt.html",
        _ctx(
            request,
            ref=ref,
            kind=kind,
            kind_note=LEAF_NOTES.get(kind, ""),
            meta={"title": f"{ref} — {stores.work(root)['title']}",
                  "description": LEAF_NOTES.get(kind, "")},
            plates=plates,
            here=here,
            # An exempt leaf has no `<pb>` and prints no folio of its own, so the
            # panel is asked what the index says about the leaf and nothing else.
            # Usually that is nothing, and the Contents renders unmarked.
            toc_panel=_toc_panel(root, [stores.folio_by_ref(root).get(ref)],
                                 base=_base(request)),
            editor_leaf=ui.leaf_source(ref, root)[1] == "ed",
            leaf_url=leaf_url, leaf_layers=layer_urls,
            state={"ref": ref},
            prev=refs[i - 1] if i > 0 else "",
            next=refs[i + 1] if 0 <= i < len(refs) - 1 else "",
        ),
    )


def _neighbours(request: Request, ref: str) -> tuple[str, str]:
    """Prev and next in the collapsed listing. A run stands in it as its first
    leaf, so this is also what a run page's own neighbours are computed from."""
    refs = _listing(request)
    i = refs.index(ref) if ref in refs else -1
    return (refs[i - 1] if i > 0 else "",
            refs[i + 1] if 0 <= i < len(refs) - 1 else "")


def _run_leaves(run: dict, root: Path, base: str = ui.BASE) -> list[dict]:
    """`(leaves, tail)` — one record per leaf of the run, then the entries the
    store records as printed on a leaf the run does not cover.

    Each record carries its anchors, its folio if anything witnesses one, and its
    entries decorated for display.

    **Every leaf gets a record, including one the store says nothing about.** The
    anchor is what a redirect lands on, and a leaf with no anchor is a redirect
    into an empty fragment — the reader arrives at the top of a long list with no
    sign of why.
    """
    index = stores.folio_index(root)
    served = stores.served_folios(root)
    kind = run.get("kind")
    # One pass over the encyclopedia for the whole run rather than one per entry.
    # The link is the record's own `authority` field and never a match on the
    # printed name: 52 sigla over 34 names, so a name match would be a guess.
    by_authority = {rec["authority"]: ident
                    for ident, rec in (stores.load(root) or {}).items()
                    if rec.get("authority")}
    store = stores.run_store(root, run)
    # Where each plate actually is. Derived — a plate carries no number on its
    # own leaf — so it is computed once for the run and handed down, never
    # recomputed per entry in a template.
    by_plate = (stores.by_plate(root, run) if kind == "loi" else {})
    headings = stores.heading_urls(root) if kind == "toc" else {}
    entries_by_ref: dict[str, list] = {}
    for e in store["entries"]:
        if e.get("ref"):
            entries_by_ref.setdefault(ui.norm_ref(e["ref"]), []).append(e)

    # **The printed folio for display comes from the store, the indexable one
    # from the index, and they are not the same field.** The front matter is
    # numbered in roman — the Contents runs v-xi, the List of Illustrations
    # xii-xvii — which is what the leaf carries and what a reader recognises,
    # and which is *not* a key into a folio index the ToC's own `page_start`
    # values are arabic. `source.printed_folios` is positional against
    # `source.refs`, so it is read by position and only where the two agree in
    # length; a mismatch means the store has been edited on one side and the
    # right answer is to fall back rather than to pair them off anyway.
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

    # **The tail is what the printed list's own closing note points at.** An open
    # list defers — folio 9 ends Authorities Quoted with "For other authorities
    # see references in the text" — and the store may hold a work printed
    # somewhere the run does not cover. Those entries have a `ref`, so they are
    # not the `jochelson1905` case (no printed block at all, `ref: null`, and
    # nothing to render); they are printed, just not on a leaf of this list.
    #
    # They are kept OUT of `leaves` deliberately. `leaves` is the run's span —
    # it drives the scan viewer and the page's own "over N leaves (A–B)" line —
    # and folding a folio-680 entry into it would make the run claim a leaf the
    # printed list does not contain. The template renders the tail under its own
    # heading for the same reason: appended silently, the page would assert that
    # folios 3–9 hold 77 works, undoing the distinction `source.count` keeps.
    tail = [_leaf(ref) for ref in sorted(entries_by_ref) if ref not in refs]
    return [_leaf(ref) for ref in refs], tail


def _run_items(leaves: list[dict]) -> list[dict]:
    """The run's leaves flattened into one stream of list items.

    **The printed list is one list and is rendered as one**, rather than as one
    list per scan: a `<ul>` closed and reopened at every leaf boundary breaks the
    numbering, the indentation and the reader's eye at seven arbitrary places
    that are facts about the binding rather than about the list. So a leaf break
    becomes a *mark inside* the flow — `first` on the item it opens, and its own
    item where the leaf carries no entry at all, since the anchor must exist
    either way for the redirect to land on.
    """
    items = []
    for leaf in leaves:
        if not leaf["entries"]:
            items.append({"leaf": leaf, "entry": None})
            continue
        for i, entry in enumerate(leaf["entries"]):
            items.append({"leaf": leaf if i == 0 else None, "entry": entry})
    return items


def _folio_url(folio, index: dict, base: str = ui.BASE) -> str:
    """A link to a folio, but only where something witnesses it. A dead link to
    the refusal page would train a reader to stop following them."""
    f = apparatus._as_folio(folio)
    return f"{base}/folio/{f}" if f is not None and f in index else ""


def _decorate(entry: dict, kind: str, root: Path, index: dict,
              by_authority: dict, by_plate: dict,
              headings: dict | None = None, base: str = ui.BASE) -> dict:
    """One apparatus entry, plus the links the other stores can supply for it.

    Every link here is a store answering a question the printed list poses, and
    each is omitted rather than guessed where the store cannot answer.
    `headings` is `stores.heading_urls`, fetched once by a caller decorating a
    whole list: its key reads every page, and a list is 316 entries.
    """
    e = dict(entry)
    # **A plate's number is not its folio and must not be drawn as one.** The
    # printed list heads that column "Opp. page": a plate is an inserted leaf
    # carrying no folio of its own, and the number is the page it faces. This
    # flattened `opposite_folio` into `folio`, so a plate's row showed a bare
    # number in the same column as a figure's own folio and linked it to the
    # facing page as though the plate were on it.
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
        # **The heading's own anchor, appended to the folio link.** `tei_html`
        # gives every `<milestone>` its fragment (`stores.fragments`) as its
        # `@id`, so the row needs only its entry — it already knows which folio
        # opens it. A fragment survives the `/folio/{n}` redirect, the target
        # carrying none of its own.
        #
        # Level 0 is skipped because it is skipped everywhere: front matter never
        # produces a milestone, so there would be no such anchor to land on, and a
        # link that cannot resolve is worse than a link to the top of the page.
        # A heading whose page is not generated yet degrades the same way — to
        # the head of the page, which is where the folio link went anyway.
        if e["folio_url"] and e.get("id") and (e.get("level") or 0) in MILESTONE_UNITS:
            e["folio_url"] += f"#{stores.fragments(root).get(e['id']) or e['id']}"
        # **The heading itself, where the text opens it**, ahead of the folio.
        # The folio index places about a third of the book, so a chapter whose
        # opening folio nothing witnesses had no link at all — and a witnessed
        # one went through `/folio/{n}`, whose own `#folio-N` replaced this
        # fragment on the redirect. The milestone is the heading, so the link
        # lands on it inside whatever run holds it.
        if headings is None:
            headings = stores.heading_urls(root)
        heading = headings.get(e.get("id") or "")
        e["folio_url"] = base + heading if heading else e["folio_url"]
    elif kind == "loi":
        # **One link per printed number, not per entry.** Two entries name
        # several figures at once ("Figs. 214, 215, 216"), and each numeral is a
        # different picture; a single link for the entry would have to pick one.
        #
        # A number resolving to exactly one zone links; anything else prints
        # plain — **and the plate leaves come out of the pool first**, exactly as
        # `figrefs.resolve` takes them out for a reference in prose. Plate figures
        # restart at 1 on every plate, so 31 pictures print `Fig. 1`; none of them
        # is a text figure, and none of them is listed here, because this list
        # enumerates the text series and the plates as wholes. The plate scopes
        # its own numbers, so leaving them in the pool made 1-4 collide with a
        # series they are not in and the first four entries dead.
        #
        # Which leaves are plates is `by_plate`'s answer and not a guess; a plate
        # that fails to locate stays in the pool and its numbers go back to
        # printing plain, which is the safe direction. Measured: all 302 of the
        # LoI's numbers now resolve — the three the rules cannot reach are
        # hand-keyed in `edition/figure_numbers.json`, which `by_number` applies.
        # `pair` is comma-joined because **a figure is not a box**: 16 of them
        # are drawn in two, lettered a and b under one caption, and naming only
        # `key` drew the first and dropped the rest. `figures.crop_keys` is the
        # rule, and `openFigure` splits on the comma exactly as it does for a
        # plate's several pictures.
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
        # `pair` is `ref/key`, which is what a stack card's id is built from so
        # that a pinned figure survives a reload without the id carrying a
        # label. Only the numbers that resolved: a picture under a caption is a
        # stronger claim than a link, and the wrong one is the kind of confident
        # wrongness a bare number at least admits to.
        e["pairs"] = [n["pair"] for n in e["nums"] if n["pair"]]
        e["thumbs"] = [n["url"] for n in e["nums"] if n["url"]]
        # A plate has no figure number to resolve through, so it comes the other
        # way: `by_plate` matched its printed caption to a keyed one and named
        # the leaf. Same payload as a figure's, so the template links both the
        # same way and the card is built the same way.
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

    Level 0 nests as level 1: front matter emits no milestone and so is absent
    from `MILESTONE_UNITS`, but it is a top-level division of the printed list all
    the same, and at its own depth it would swallow every chapter after it.

    Rows come through `_decorate` like every other apparatus row, so the link rule
    is written once: to the heading where the text opens it, else to the folio
    where the folio index places `page_start`, and where neither does, the title
    is not a link either.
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

    Two things are decided here, and they are not the same thing:

      * `here` and `hits` are the *marks* — the entries this view is at, and the
        counts an entity's mentions put on them.
      * `open` is what a `<details>` does about them, which is: open along the way
        to every mark, and closed everywhere else. The whole outline is served —
        collapsed, so it is a locator and not a wall — and what stands open is the
        path to where you are.

    Unrolling the *whole* division you are in is `_toc_panel`'s, one level up,
    because only the caller knows which node is that division.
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
    """Open every `<details>` under here. What "the division you are in" means:
    its sections, their subsections, and the siblings of the one you are at — a
    chapter opened to the single row that matched shows you the row you already
    had and hides the rest of the chapter, which is the opposite of a locator."""
    for n in nodes:
        n["open"] = True
        _unroll(n["children"])


def _toc_panel(root: Path, folios: list,
               hits: dict[int, int] | None = None, absent: str = "",
               base: str = ui.BASE, division: str = "", *,
               total: int = 0, unit: str = "") -> dict:
    """The printed Contents as a locator: the whole outline, and what is marked.

    `folios` are the printed folios this view *is* — one for a page, several for
    a run. They arrive as whatever store the caller read them from, which for a
    page is the raw `<pb n>`, so `_as_folio` is what says which of them are
    arabic folios this index can speak about; the front matter's romans drop out
    here rather than at every call site. `hits` is `{folio: mentions}` for an
    entity's page, and each count is added to every entry containing that folio,
    so a division's number is the sum of everything beneath it without anything
    having to roll it up.

    **Two kinds of mark, because a folio can be two places at once.** The
    containing chain is where the page *is*; the entries whose `page_start` is
    this folio are the heads the page actually *prints*, and a page can print
    several — 1-249 sets both "Animal Food" and "Methods of Cooking". The chain
    keeps one entry per level by construction, so it names the last of them and
    the reader is told they are in one section of two. Both sets are marked.

    **Marks nothing where nothing witnesses the folio.** `toc_containing` refuses
    an unknown folio, and most of the book has one; a panel that guessed the
    nearest chapter would be indistinguishable, on screen, from one that knew.

    **`division` is a view that *is* one entry** — a chapter — and then that
    entry and what holds it are the whole mark. Its folios span every section in
    it, so marking by folio lit every subheading at once, which says "you are in
    all of these" about a page you are reading one part of. Where in it you are
    is the scroll's question, and `edition.js` answers it off the headings.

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
    # **Where an entry is talked about, it is only those rows.** The question is not
    # "where am I", so a row with no count answers nothing, and a passing name's panel
    # was twenty-five chapter titles around the one that holds it. The printed order
    # and the folios stay, and so does the path down to each count. With no count at
    # all there is nothing to thin, and the outline stands as the locator it is.
    if tally:
        tree = _sparse(tree)
    # **The division you are in is unrolled whole.** Only where the page has a
    # position, and not for an entity's mentions: those are spread over twenty
    # chapters, and unrolling all of them would serve the outline open, which is
    # the wall this panel is folded to avoid.
    for node in tree:
        if node["open"] and here:
            _unroll(node["children"])
    # **Above the run level every division stands open**, mentions aside. A
    # *Materials* Section is a heading over its numbered texts with no leaf of its
    # own, so shut it was a row that went nowhere, and outside a text the panel
    # was four dead lines (the editor, 2026-12-01). Its 168 rows are the locator.
    if not tally and chapters.level(root) > chapters.LEVEL:
        for node in tree:
            if node["children"]:
                node["open"] = True
                _unroll(node["children"])

    marked = bool(here or tally)
    # **The empty answer is said out loud, and the caller says it.** A panel
    # nobody asked to place anything reports nothing rather than failing to
    # answer a question that was not put — and what was asked differs by view:
    # a leaf has a position, an entry has mentions, a form has attestations, and
    # one sentence covering all three would name none of them. `absent` is the
    # caller's, for the `hits` case; the leaf's is the same wherever it is asked.
    note = ""
    if not marked and hits is not None:
        note = absent
    elif not marked and folios:
        note = "Nothing places this leaf in the printed Contents."
    # **What a thinned panel left out, said.** A row gone reads as "not in this
    # chapter", so a mention that could not be placed has to be counted somewhere.
    elif tally and total > placed:
        left = total - placed
        note = (f"{left} {unit}{'' if left == 1 else 's'} of {total} not placed in "
                "the printed Contents.")
    return {"tree": tree, "marked": marked, "note": note}


def _by_folio(counts: dict[str, int], root: Path) -> dict[int, int]:
    """Page refs tallied onto the folios the index places them at.

    A ref the index cannot place drops out, which is the rule the marks follow
    everywhere else: the panel speaks about witnessed folios and refuses the
    rest. `stores.folio_by_ref` inverts the index once, because
    `apparatus.folio_of` walks the whole of it per ref and these lists run to
    hundreds.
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
    """One printed list, served whole.

    Six scans of List of Illustrations are one document, and paging through them
    a leaf at a time is reading the binding rather than the book. Every leaf keeps
    its anchor and its own raster link, so the physical page is never lost — what
    goes is the pretence that it is six documents.
    """
    root = _root(request)
    run = next((r for r in stores.runs(root) if r.get("id") == run_id), None)
    if run is None:
        raise HTTPException(404, f"no run {run_id!r} in edition/runs.json "
                                 "or among the chapters the text opens")
    if run.get("kind") == chapters.KIND:
        # **A chapter's address is its name** (`apparatus.run_url`), and this
        # was its address before it had one. Nothing links here and nothing is
        # kept for an old address, so it is not a second spelling of the page.
        raise HTTPException(404, f"{run_id!r} is a chapter, at "
                                 f"{apparatus.run_url(run)}")
    head = ui.norm_ref((run.get("refs") or [""])[0])
    prev, next_ = _neighbours(request, head)
    leaves, tail = _run_leaves(run, root, _base(request))
    # The alphabet run is the one whose page is not a list. Its store holds
    # grids as well as entries, and the chart joins them to `ipa.RULES`,
    # `ipa.MODERN` and the corpus's own attestation counts — four witnesses
    # that have never been in one room. `stores.alphabet` caches the join.
    return templates.TemplateResponse(
        request,
        "edition/run.html",
        _ctx(request, run=run, leaves=leaves, items=_run_items(leaves),
             tail_items=_run_items(tail),
             chart=stores.alphabet_chart(root) if run.get("kind") == "alphabet" else None,
             here=run["title"],
             meta={"title": f"{run['title']} — {stores.work(root)['title']}",
                   "description": f"The printed {run['title'].lower()} of "
                                  f"{stores.work(root)['title']}, over "
                                  f"{len(run.get('refs') or [])} leaves, as one document."},
             # Every leaf of the run, since a run is one document over several
             # leaves and the reader is at all of them at once.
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

    **The view decides, not the page renderer.** A chapter is several page files
    rendered one at a time and joined, so `el_milestone` cannot know whether its
    heading is the first the reader's document holds; the joined body can. The
    stylesheet styles `.milestone` at either level alike, so nothing moves."""
    out, n = _MILESTONE_H2.subn(r"<h1\1>\2</h1>", html, count=1)
    return out, bool(n)


#: A footnote marker as `tei_html` writes it: `<a class="noteref" id="ref-1"
#: href="#note-1" …>` on a note's first reference, without the id on any later one.
_NOTEREF = re.compile(r'<a class="noteref"(?: id="ref-([^"]*)")? href="#note-([^"]*)"')

#: A commentary note's id in the part of a shared leaf that belongs to the run
#: before or after. **Dropped, so `#c-12` means this text's note 12**: the 1900
#: *Materials* numbers each text's notes from 1, and a run of text 3 that opens on
#: the leaf where text 2's notes end held text 2's `c-12` first, so a reference
#: to "№ 3, прим. 12" landed on the other text's note. The neighbour's own run
#: carries the id.
_NEIGHBOURS_NOTE = re.compile(r' id="c-\d+"')

#: An erratum's marker set flat inside a link (`tei_html._erratum_marker`): no
#: anchor, but the id the foot's backlink lands on, scoped the same way.
_FLAT_REF = re.compile(r'<sup class="erratum-ref" id="ref-([^"]*)">')


def _scope_notes(html: str, ref: str) -> str:
    """Give one leaf's footnote ids the leaf's ref, so twenty leaves can share a
    document. Every page numbers its notes from 1, and a chapter page holding two
    `note-1`s sends every marker to the first. Rewritten on the markup the
    renderer emitted rather than by teaching `tei_html` about chapters: the page
    is the TEI's unit, and the chapter is this route's. `chapter.html` writes the
    foot's ids to match."""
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


def _chapter_leaves(request: Request, run: dict, root: Path) -> list[dict]:
    """One record per leaf of a chapter, in binding order.

    `kind` is one of three, and each is what the stores say and nothing more:

        text     the leaf's TEI, rendered as `/page/{ref}` renders it
        exempt   a leaf a human ruled not text — a plate, a blank — with its
                 pictures, since the binding put it here
        gap      a leaf the edition holds no readable text for in this sitting.
                 Said in place, with the scan a click away: a chapter that
                 refused to render over one missing leaf would hide a hundred
                 good ones, and one that closed the gap silently would read as
                 continuous text that is not.

    On a leaf the chapter shares with a neighbour, `other` is the part that
    belongs to the neighbour, kept to be greyed and linked rather than cut: the
    reader sees where the page they are on came from or goes to.
    """
    base = _base(request)
    refs = [ui.norm_ref(r) for r in run["refs"]]
    # The ToC's neighbours and not the next run along: a chapter left underived is
    # still what stands next to this one, and its text is not this chapter's.
    served = {r["id"] for r in stores.runs(root) if r.get("kind") == chapters.KIND}
    before, after = chapters.neighbours(root, run["id"])
    prev_ch = before if run.get("head_shared") else None
    next_ch = after if run.get("tail_shared") else None
    index = stores.folio_index(root)
    exempt = set(stores.exempt(root))
    out = []
    for k, ref in enumerate(refs):
        rec = {"ref": ref, "anchor": apparatus.anchor("leaf", ref),
               "scan": f"{base}/page/{ref}.png", "page_url": f"{base}/page/{ref}",
               "rank": ""}
        path, rank = tei_html.page_source(ref, root)
        if path is not None:
            leaf = _leaf_doc(path, ref, root, place=False, base=base,
                             flags=not _static(request))
            doc = dict(leaf["doc"])
            doc["html"] = _scope_notes(doc["html"], ref)
            # A note's own body too: an erratum inside a footnote sets its marker
            # there, and the foot's backlink names the leaf-scoped id.
            doc["notes"] = [{**n, "html": _scope_notes(n["html"], ref)}
                            for n in doc.get("notes") or []]
            rec.update(kind="text", rank=rank, **{**leaf, "doc": doc})
            folio = apparatus._as_folio(doc.get("folio")) or apparatus.folio_of(ref, index)
            rec["before"] = rec["after"] = rec["other_url"] = rec["other_title"] = ""
            if k == 0 and prev_ch is not None:
                cut = _split_at(doc["html"], run["toc_id"])
                if cut:
                    rec["before"], doc["html"] = cut
                    rec["before"] = _NEIGHBOURS_NOTE.sub("", rec["before"])
                    rec["other_url"] = (f"{base}{prev_ch['url']}#{rec['anchor']}"
                                        if prev_ch["id"] in served else "")
                    rec["other_title"] = prev_ch.get("title_en") or prev_ch["title"]
            if k == len(refs) - 1 and next_ch is not None:
                cut = _split_at(doc["html"], next_ch["id"])
                if cut:
                    doc["html"], rec["after"] = cut
                    rec["after"] = _NEIGHBOURS_NOTE.sub("", rec["after"])
                    rec["other_url"] = (f"{base}{next_ch['url']}#{next_ch['heading']}"
                                        if next_ch["id"] in served else "")
                    rec["other_title"] = next_ch.get("title_en") or next_ch["title"]
        elif path is None and ref in exempt:
            rec.update(kind="exempt", leaf_kind=tei_html.leaf_kind(ref, root),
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
#: break cut: a figure, an editorial flag, an annotation. Anything else there — a
#: heading, a quotation, a table — is a break of its own, and nothing is joined.
_FLOAT_TAGS = {"figure", "aside"}


def _is_float(el) -> bool:
    # A `<gap>` (`p.gap`) floats too: a parallel text sets its untranscribed
    # stream above the translation on every leaf, and in a run that stream is
    # what stands between the two halves of the translation's paragraph — so the
    # gaps gather above it and the translation reads through (the 1900 *Materials*).
    cls = (el.get("class") or "").split()
    return (el.tag in _FLOAT_TAGS
            or (el.tag == "span" and "flag" in cls)
            or (el.tag == "p" and "gap" in cls))


def _blocks(html: str) -> list:
    """A rendered leaf's top-level elements. Its leading whitespace goes; a page
    never opens on bare text, `tei_html` wrapping everything it emits."""
    root = LH.fragment_fromstring(html or "<div></div>", create_parent="div")
    return list(root)


#: The end of a leaf's last paragraph when its last word is cut, and the start of
#: the next leaf's first, as plain text: the stem with its hyphen, and the rest.
_CUT_END = re.compile(r"(\S+)-\s*$")
_CUT_START = re.compile(r"\S+")


#: The verdicts of `resolve_break_hyphens` that keep the hyphen as the word's own:
#: the corpus sets it so, the editor ruled it so, or the word is in the notation.
_KEPT = ("kept", "ruled-kept", "tier1")


def _turn_word(open_p, first, ref: str, idx: dict, words=frozenset(), *, rules,
               ruled: dict | None = None) -> str:
    """Close or keep a word the page turn cut, by the line-end rule; the verdict
    if done (a closing one, `open`, or one of `_KEPT`), else `""`.

    **The same rule as a line end inside a page** (`resolve_break_hyphens`): the
    joined word is offered to the corpus as it stands and with the cut closed, and
    the spelling ground truth sets mid-line elsewhere wins — `consider-|able`
    closes, `birth-|water` keeps its hyphen, and a word with both or neither keeps
    it too, as the generator does before asking. A word bearing the notation is
    refused outright, for the firewall's reason. Either way the word is set whole
    and the page mark goes after it, so the mark never splits a word.

    Only where both halves are plain text — the stem the tail of the paragraph's
    last node, the rest the head of the next paragraph's text. A half inside an
    element (an entity link) is left as it was, hyphen and space and all: moving
    text across element boundaries to close a word is a restructuring no rule here
    has the standing to do.
    """
    holder = open_p[-1] if len(open_p) else open_p
    left = (holder.tail if len(open_p) else holder.text) or ""
    lm, rm = _CUT_END.search(left), _CUT_START.match(first.text or "")
    if lm is None or rm is None:
        return ""
    stem, rest = lm.group(1), rm.group()
    whole, verdicts = resolve_break_hyphens(f"{stem}-{rest}", [len(stem)], ref, idx, words,
                                            rules=rules, ruled=ruled)
    if not verdicts:
        return ""
    new = left[:lm.start()] + whole
    if len(open_p):
        holder.tail = new
    else:
        holder.text = new
    first.text = first.text[rm.end():]
    return verdicts[0]["verdict"]


_TURN_LAST = re.compile(r"(\S+)\s*$")


def _turn_join(open_p, first, joins: frozenset[str]) -> bool:
    """A word the turn cut with no hyphen printed, which `rulings/hyphens.md`
    rules `join` (`rulings.hyphen_joins`): set whole as the row spells it, its
    hyphen supplied where the row has one, and the mark after it. Only where both
    halves are plain text, as `_turn_word`'s; True if it joined."""
    holder = open_p[-1] if len(open_p) else open_p
    left = (holder.tail if len(open_p) else holder.text) or ""
    lm, rm = _TURN_LAST.search(left), _CUT_START.match(first.text or "")
    if lm is None or rm is None:
        return False
    glue = next((g for g in ("", "-") if _fold(lm.group(1) + g + rm.group()) in joins),
                None)
    if glue is None:
        return False
    new = left[:lm.end(1)] + glue + rm.group()
    if len(open_p):
        holder.tail = new
    else:
        holder.text = new
    first.text = first.text[rm.end():]
    return True


#: The English halves of a word the turn cut: `In-` / `deed`, and the second half
#: opening with a hyphen of its own where the translator set one (`neigh-` / `-bour`).
_EN_CUT_END = re.compile(r"([^\W\d_][̀-ͯ]*)-\s*$")
_EN_CUT_START = re.compile(r"-?([^\W\d_][\ẁ-ͯ’']*)")


def _turn_english(a, b, close: bool) -> bool:
    """Set the English word the turn cut whole, as its source's word was set: the
    translator's hyphen dropped where the Russian closes (`Дѣй-` / `ствительно`,
    "In-" / "deed" → "Indeed"), kept where the Russian keeps its own (`оленевода-`
    / `волка`, "reindeer-breeder-wolf"). The English is the model's, so its hyphen
    says only that the print broke here; the source's verdict says what kind of
    hyphen it was. Plain text only, as `_turn_word`'s halves are."""
    holder = a[-1] if len(a) else a
    left = (holder.tail if len(a) else holder.text) or ""
    lm, rm = _EN_CUT_END.search(left), _EN_CUT_START.match(b.text or "")
    if lm is None or rm is None:
        return False
    new = left[:lm.start()] + lm.group(1) + ("" if close else "-") + rm.group(1)
    if len(a):
        holder.tail = new
    else:
        holder.text = new
    b.text = b.text[rm.end():]
    return True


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


#: A half that ends on a letter, and one that opens on a hyphen then a letter.
_ENDS_LETTER = re.compile(r"[^\W\d_][̀-ͯ]*$")
_OPENS_HYPHEN = re.compile(r"-[^\W\d_]")


def _leads_over(a, b) -> bool:
    """Does the turn fall where the printer set a compound's hyphen at the head of
    the continuation (`layout.hyphen_leads`: 1-083 «э́јђыс̧ӄӓ» / 1-084
    «-рэ́мкын»)? Then the halves meet with no space. Read off the halves' text,
    so a half inside a tagged form is seen too; nothing is moved or closed."""
    return bool(_ENDS_LETTER.search(a.text_content().rstrip())
                and _OPENS_HYPHEN.match(b.text_content().lstrip()))


def _join_translated(into, frm, mark: str, ref: str = "", idx: dict | None = None,
                     words=frozenset(), rules=None, ruled: dict | None = None,
                     leads: bool = False, joins: frozenset[str] = frozenset()) -> None:
    """Join translated block `frm`, the next leaf's continuation, onto `into`.

    The English that the turn cut is the last English paragraph of `into` and the
    first of `frm`, and they become one, with the leaf's mark where the page
    turned. The source joins the same way, half to half. Whatever English
    paragraphs `frm` carries after its first follow inside `into`, before the
    source, so the block keeps English first and the source behind it.

    **A word the turn cut is decided once, on the source, and the English
    follows it.** The Russian halves go to the line-end rule as the untranslated
    path's do (`_turn_word`), and the word is set whole before the mark; the
    English is set whole the same way (`_turn_english`), its translator's hyphen
    kept only where the Russian kept its own (`_KEPT`) and dropped otherwise. With
    no lexicon to ask, both stay as printed, hyphen and all, with no space."""
    (o_en, o_src), (f_en, f_src) = _tr_parts(into), _tr_parts(frm)
    verdict = (_turn_word(o_src, f_src, ref, idx, words, rules=rules, ruled=ruled)
               if idx is not None else "")
    # The English keeps its hyphen only where the Russian affirmatively kept its
    # own (`оленевода-волка`) or the form is the notation's, copied verbatim. An
    # open verdict is the Russian asking (`жертвопри-ношеніяхъ`, both spellings
    # or neither attested), and says nothing about the English word, "sacrifices".
    english = verdict and _turn_english(o_en[-1], f_en[0], verdict not in _KEPT)
    for a, b, whole in ((o_en[-1], f_en[0], english), (o_src, f_src, verdict)):
        marked = LH.fragment_fromstring(mark)
        cut = (whole or a.text_content().rstrip().endswith("-")
               or (leads and _leads_over(a, b))
               or (a is o_src and joins and _turn_join(a, b, joins)))
        marked.tail = ("" if cut else " ") + (b.text or "")
        a.append(marked)
        for child in list(b):
            a.append(child)
    for p in f_en[1:]:
        o_src.addprevious(p)


def _chapter_body(leaves: list[dict], idx: dict | None = None, words=frozenset(),
                  rules=None, ruled: dict | None = None, leads: bool = False,
                  joins: frozenset[str] = frozenset()) -> str:
    """The chapter's text as one HTML string, with the leaf breaks closed.

    **A paragraph the leaf break cut is one paragraph again.** Whether the next
    leaf continues it is what that leaf already says — `tei_html.page_opens`,
    off `@part` where the seam is written, else the measured `opens:`, else
    the keyed zone label — and is carried as `opens-continued` on its first
    paragraph. That is the whole test; nothing here judges a sentence end.

    **Where the two halves are joined, the page mark goes inside the paragraph**,
    exactly where the leaf turned, and the stylesheet draws it in the margin:
    Project Gutenberg's convention, and the reason the body is built here rather
    than looped over in the template.

    **What stood between the halves moves to the top of the joined paragraph** —
    a figure, a flag, a plate on a leaf of its own. That is `tei generate`'s rule
    for a figure the prose runs past, for its reasons, applied one level up. A
    gap leaf never joins: nothing says what its text would have done.
    """
    m = _chapter_macro()
    items: list = []          # lxml elements, or strings for macro output
    #: The previous text leaf's last paragraph, while it may still be continued:
    #: only floats and plates have been appended since.
    open_p = None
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
            items.append(str(m.other(leaf["before"], leaf, "before")))
        blocks = _blocks(leaf["doc"]["html"])
        lead = 0
        while lead < len(blocks) and _is_float(blocks[lead]):
            lead += 1
        first = blocks[lead] if lead < len(blocks) else None
        continues = (open_p is not None and first is not None
                     and _halves(first) is not None
                     and len(_halves(first)) == len(_halves(open_p))
                     and "opens-continued" in " ".join(
                         (e.get("class") or "") for e in (_halves(first)[0], first)).split()
                     # A note joins a note, a paragraph a paragraph.
                     and ("commentary" in (first.get("class") or "").split())
                     == ("commentary" in (open_p.get("class") or "").split()))
        if continues and first.tag != "p":
            # **A translated paragraph is joined half to half**: the English to
            # the English and the source to the source, each with the leaf's
            # mark where the page turned (`_join_translated`).
            at = items.index(open_p)
            between = items[at + 1:]
            del items[at:]
            items.extend(between)
            items.extend(blocks[:lead])
            _join_translated(open_p, first, mark, leaf["ref"], idx, words, rules, ruled,
                             leads=leads, joins=joins)
            items.append(open_p)
            rest = blocks[lead + 1:]
        elif continues:
            # The floats at the head of this leaf join everything else that came
            # between, above the paragraph: out of `items` and back in after it.
            at = items.index(open_p)
            between = items[at + 1:]
            del items[at:]
            items.extend(between)
            items.extend(blocks[:lead])
            # A word the turn cut is set whole first, so the mark lands after it
            # rather than between its halves; otherwise the turn is a space.
            cut = (idx is not None and _turn_word(open_p, first, leaf["ref"], idx, words,
                                                  rules=rules, ruled=ruled)
                   or (leads and _leads_over(open_p, first))
                   or (joins and _turn_join(open_p, first, joins)))
            marked = LH.fragment_fromstring(mark)
            marked.tail = ("" if cut else " ") + (first.text or "")
            open_p.append(marked)
            for child in list(first):
                open_p.append(child)
            items.append(open_p)
            rest = blocks[lead + 1:]
        else:
            items.append(mark)
            rest = blocks
        items.extend(rest)
        last = next((i for i in range(len(items) - 1, -1, -1)
                     if not (not isinstance(items[i], str) and _is_float(items[i]))),
                    None)
        open_p = (items[last] if last is not None and not isinstance(items[last], str)
                  and _halves(items[last]) is not None else None)
        if leaf.get("after"):
            items.append(str(m.other(leaf["after"], leaf, "after")))
            open_p = None
    return _place_attributions(
        "".join(i if isinstance(i, str) else LH.tostring(i, encoding="unicode")
                for i in items))


def _place_attributions(html: str) -> str:
    """Each attribution set where its text ends, across the leaves of a run.

    `tei generate` sets a parallel text's «Записано отъ …» after the translation
    on the leaf it is printed on, which is all one leaf can do. Where the
    translation runs on to the next leaf, the run is the first place that holds
    its end, so here it moves on: to just before the next heading — the
    commentary's, the next text's milestone, or the preview of the next text the
    run's last leaf shares — or to the run's end. Nothing
    else moves, and a body holding no attribution is returned untouched.
    """
    if 'class="attribution"' not in html:
        return html
    parts = LH.fragments_fromstring(html)
    lead = parts.pop(0) if parts and isinstance(parts[0], str) else ""
    out, pending = [], []

    def heading(el) -> bool:
        # The next text's preview too (`other-chapter after`): its milestone is
        # inside it, and an attribution carried past it read as that text's.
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

    A notice attached to a ToC section attaches to every leaf in it, so twenty
    leaves of one section hand over the same block twenty times; the chapter
    shows it once, where the first leaf carrying it put it in the order."""
    seen, out = set(), []
    for blocks in per_leaf:
        for b in blocks:
            if b["id"] not in seen:
                seen.add(b["id"])
                out.append(b)
    return out


def _pooled_notes(leaves: list[dict]) -> list[dict]:
    """The chapter's footnotes, one group per leaf that has any, in binding order.

    **Grouped and not renumbered.** The marker in the text is the printed
    superscript itself — inventory the ground-truth pass adjudicated — and the
    book numbers its notes from 1 on every page. A running number would either
    rewrite that glyph or have the text say ¹ while the list says 14. So the
    group carries the page the reader cites, the printed folio where one is
    known and the scan ref where not, and the note keeps the number it was
    printed with; the leaf-scoped ids (`_scope_notes`) keep two note 1s apart.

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
    alone, with the leaf break kept as a mark in the margin. The listing and the
    neighbours treat it as the leaf it opens on, as they do every run."""
    leaves = _chapter_leaves(request, run, root)
    head = leaves[0]["ref"]
    # **A run's declared picture heads it** (`chapter_images.json`): the one that
    # stands for it in a link preview, shown as its hero too (the editor,
    # 2026-12-01). For the 1900 *Materials*, which prints none, it is an AMNH
    # photograph set with the tale it fits; for *The Chukchee*, a figure the
    # chapter also prints where the binding put it.
    tid = run.get("toc_id") or ""
    own = chapter_images(root).get(tid) if tid else None
    picture = ({"src": cover_url(root, _base(request), COVER_WIDTHS[0], tid),
                "full": cover_url(root, _base(request), COVER_WIDTHS[-1], tid),
                "caption": own["caption"]} if own else None)
    prev, next_ = _neighbours(request, head)
    gaps = sum(1 for leaf in leaves if leaf["kind"] == "gap")
    text = [leaf for leaf in leaves if leaf["kind"] == "text" and leaf["doc"].get("ok")]
    entry = next((e for e in load_toc(root) if e.get("id") == run.get("toc_id")), {})
    # Pooled first, so a block every leaf of a section carries is placed once.
    body, notices, supplements = _place_annotations(
        _chapter_body(leaves, stores.midline(root), stores.english(root),
                      keying.rules(root), rulings.hyphens(root),
                      leads=layout.hyphen_leads(root),
                      joins=rulings.hyphen_joins(root)),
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
                   # The text leaves', in binding order: a plate between them
                   # prints no folio and is no end of the chapter's span.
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
    """The cached runs and heading index `apparatus.locate` would otherwise derive
    per call — and a refusal places every row of its `nearest` list. The folio
    index is the served one, so a folio resolves, and a refusal suggests, only
    where this view will show something."""
    root = _root(request)
    return {"index": stores.served_folios(root),
            "among": stores.runs(root), "heads": stores.heads(root),
            "frags": stores.fragments(root)}


def _resolved(request: Request, out: dict) -> RedirectResponse | None:
    """The locator's place as a redirect. Its `url` is a path under the mount,
    which is this app's to supply."""
    url = out.get("url")
    if not url:
        return None
    return RedirectResponse(_base(request) + url
                            + (f"#{out['anchor']}" if out["anchor"] else ""),
                            status_code=302)


def _refusal(request: Request, out: dict, asked: str):
    """What a locator that could not resolve says, as a page.

    **This is the ordinary answer, not an error**, and it has to read like one:
    280 of the book's 732 folios have a witness today, so a reader following a
    ToC link will land here more often than not. It names what is nearby and
    never interpolates — a redirect is a resolution, and a guessed one would be
    indistinguishable from a witnessed one at the URL.
    """
    return templates.TemplateResponse(
        request, "edition/folio.html",
        _ctx(request, asked=asked, here=asked,
             # A refusal is the ordinary answer, but not a page to be found by.
             meta={"title": f"{asked} — {stores.work(_root(request))['title']}",
                   "noindex": True},
             nearest=out.get("nearest") or [],
             candidates=out.get("candidates") or [],
             why=out.get("why", "")),
        status_code=404 if not out.get("candidates") else 300)


@router.get("/folio/{n}")
def folio(request: Request, n: int):
    """A printed folio, resolved to wherever the corpus says it is."""
    root = _root(request)
    out = apparatus.locate(root, folio=n, **_located(request))
    return _resolved(request, out) or _refusal(request, out, f"folio {n}")


@router.get("/chapter/{roman}")
def chapter_by_number(request: Request, roman: str):
    """A chapter by its number alone, `/chapter/xii` or `/chapter/XII` as the
    prose prints it in `See Chapter XII.` Always a redirect: see `chapter`."""
    return chapter(request, roman, "")


@router.get("/chapter/{roman}/{title}")
def chapter(request: Request, roman: str, title: str):
    """A chapter: served at `/chapter/xii/religious-ideas`, and found by its
    roman under any other spelling.

    **The roman is what is read**, matched against the ToC's `chapter` without
    regard to case. It is the segment that does not move: the title is
    `toc.json`'s, which is amended, so a link made before a title was corrected
    still names its chapter.

      * The path is the chapter's `chapters.slug` and the text settles its span:
        the chapter, rendered.
      * Any other spelling — the number alone, a roman in capitals, a title from
        before an amendment — goes through `locate`, as the bare roman always
        did. It answers with the canonical path, or with the leaf the head
        stands on for a chapter whose span is underived, or refuses.

    **This cannot loop.** A path reaches `locate` only when it is not a served
    chapter's slug, and `locate` names a slug only for a served chapter.

    **The id is looked up, never built.** `chXII` is `edition/toc.json`'s own
    spelling and concatenating `ch` with the roman would be this route asserting
    the store's key scheme from outside it; the entry whose `chapter` is this
    roman *and* whose level is the chapter level is what the store says. A roman
    the ToC does not hold refuses here rather than at scan time, which is the
    answer `figrefs.resolve` already gives for a plate with no leaf: the
    reference is a fact about the printed page, and where it points is a fact
    about a store that can be incomplete.
    """
    root = _root(request)
    # **A served run's own slug is served first.** A text whose runs are a deeper
    # ToC level (`chapters.level`: the 1900 *Materials*' numbered texts) shares
    # one roman across many runs, so the roman alone cannot find the entry; the
    # slug the run itself carries can, and it is the address every link uses.
    if title:
        run = next((r for r in stores.runs(root) if r.get("kind") == chapters.KIND
                    and r.get("slug") == f"{roman}/{title}"), None)
        if run is not None:
            return _chapter_page(request, run, root)
    entry = next((e for e in load_toc(root)
                  if (e.get("chapter") or "").lower() == roman.lower()
                  and e.get("level") == chapters.LEVEL and e.get("id")), None)
    if entry is None:
        return _refusal(request, {"nearest": []}, f"Chapter {roman}")
    run = next((r for r in stores.runs(root)
                if r.get("kind") == chapters.KIND and r.get("toc_id") == entry["id"]),
               None)
    if run is not None and title and f"{roman}/{title}" == run["slug"]:
        return _chapter_page(request, run, root)
    out = apparatus.locate(root, toc_id=entry["id"], **_located(request))
    return _resolved(request, out) or _refusal(request, out, f"Chapter {roman}")


@router.get("/toc/{toc_id}")
def toc_entry(request: Request, toc_id: str):
    """A heading, by its `edition/toc.json` id, through its opening folio.

    The precursor property, and the reason the locator was built before the
    renderers: this resolves *today* wherever a witness places the chapter's
    first folio, and it will keep resolving unchanged the day that chapter
    becomes a run with a page of its own.
    """
    root = _root(request)
    out = apparatus.locate(root, toc_id=toc_id, **_located(request))
    return _resolved(request, out) or _refusal(request, out, f"heading {toc_id}")


@router.get("/text/{n}")
def text_by_number(request: Request, n: str):
    """A numbered text by the number the prose prints, `№ 134` → `/text/134`.

    **The number is looked up, never built into an id**, for the chapter's
    reason: the entry at the run level whose `number` is this one is what
    `edition/toc.json` says, and `n134` is that store's spelling, not this
    route's. To the text's run with **no fragment of its own**, so the one the
    reader arrived with — a commentary note's `#c-N` — survives the redirect,
    here and in the static build's stub. A text with no run goes through
    `locate`, and lands on its heading.
    """
    root = _root(request)
    entry = next((e for e in load_toc(root)
                  if e.get("number") == n and e.get("id")
                  and e.get("level") == chapters.level(root)), None)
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

    **The extension is part of the address**, for `/partial/`'s reason: a static
    host types a file by its name, so an image served at an extensionless path
    could not be written to disk and served as one. It also keeps the master and
    the directory holding its layers apart, `leaf/1-361.png` beside `leaf/1-361/`.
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

    A route of its own rather than an override on `/page/{ref}.png`, so the raw
    scan stays reachable at its own address: this is a made artefact and the
    scan is the evidence, and a reader must be able to get at both. The address
    carries the master's own extension (`_leaf_urls`); any other refuses and
    names the right one.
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
    """One half of an editor's leaf, split for delivery.

    The master is 21 MB and the pair is under two, so this is what the page
    actually loads; `/leaf/{ref}.{ext}` above stays the authored file's own
    address, reachable and unchanged. Both are the same artefact and the split
    is `tools/build_leaf_layers.py`'s. Addressed with the layer file's own
    extension, as the master is.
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
    root = _root(request)
    if not ui.REF_OK.match(ref):
        raise HTTPException(404, f"{ref!r} is not a PP-NNN ref")
    # A leaf inside a run is served by its run, at its own anchor — every leaf,
    # the first included, so a run has one canonical URL rather than a head that
    # renders and interior leaves that bounce.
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
            # For whoever is running the server, never in a static build: a
            # reader is not told the tooling.
            + ("" if _static(request) else
               f" `harness tei generate {ref}` builds it, once it has ground "
               "truth and zones."))
    leaf = _leaf_doc(path, ref, root, base=_base(request),
                     flags=not _static(request))
    doc = dict(leaf["doc"])
    has_h1 = False
    if doc.get("ok"):
        doc["html"], has_h1 = _view_h1(doc["html"])
    refs = _listing(request)
    i = refs.index(ref) if ref in refs else -1
    # `PP-NNN (folio)`, both systems at once, because neither is derivable from
    # the other (CLAUDE.md, Page refs). No folio prints none rather than a dash:
    # plates and front matter genuinely print none, and this is not the place to
    # make that look like missing data.
    here = ref + (f" ({doc['folio']})" if doc.get("folio") else "")
    state = {"ref": ref}
    return templates.TemplateResponse(
        request,
        "edition/page.html",
        _ctx(
            request,
            ref=ref,
            doc=doc,
            has_h1=has_h1,
            here=here,
            state=state,
            rank=rank,
            meta={"title": f"{ref} — {stores.work(root)['title']}", "kind": "article",
                  "image": preview(root),
                  "description": M.first_paragraph(doc.get("html") or ""),
                  "cite": {"title": f"{stores.work(root)['title']}, "
                                    + (f"p. {doc['folio']}" if doc.get("folio")
                                       else f"scan {ref}"),
                           "refs": [ref], "folios": [doc.get("folio")]}},
            pane=True,
            notices=leaf["notices"],
            supplements=leaf["supplements"],
            placed=leaf["placed"],
            store_has_toc=leaf["store_has_toc"],
            toc_panel=_toc_panel(root, [doc.get("folio")], base=_base(request)),
            prev=refs[i - 1] if i > 0 else "",
            next=refs[i + 1] if 0 <= i < len(refs) - 1 else "",
        ),
    )


def _leaf_doc(path: Path, ref: str, root: Path, place: bool = True,
              base: str = ui.BASE, flags: bool = True) -> dict:
    """One text leaf, rendered and joined: what `/page/{ref}` shows, and what a
    chapter shows for each of its text leaves — one function, so the two cannot
    drift into showing one page two ways.

    Returns `{doc, notices, supplements, placed, store_has_toc}`. `place=False`
    leaves every block in `notices` and `supplements` rather than splicing a
    section's into it: a chapter pools them and places them in its own body.
    """
    doc = stores.render(path, root, base, flags=flags)
    # **A page cited in another text of the workspace links there** (`intertext`):
    # after the memoised render, since where that text places a folio is its
    # stores' to say and none of this page's.
    if cited := intertext.sources(root):
        def cite(html: str) -> str:
            return intertext.link_citations(html, root, cited)[0]
        doc = {**doc, "html": cite(doc["html"]),
               "notes": [{**n, "html": cite(n["html"])} for n in doc.get("notes") or []]}
    doc = _hang_pictures(doc, _figures(ref, root, doc, base),
                         figref_rows(doc, root, base))
    # **The folio is resolved here and handed down**, never looked up inside
    # `annotations.for_page`. Placing a leaf in a section runs `ref → folio →
    # toc ids` and the middle step can refuse; if the chain lived in the
    # resolver, an empty list would mean both "nothing attaches here" and "we
    # cannot say whether anything does". Only this frame holds the folio, so
    # only this frame can tell the template which happened.
    # `doc["folio"]` is the raw `<pb n>`, so it is a string and may be a roman
    # numeral from the front matter. `_as_folio` is what says which of those are
    # arabic folios this index can speak about — the same coercion `_toc_panel`
    # makes, and the same refusal: a roman folio is not unplaced by accident, it
    # is a leaf the arabic index has nothing to say about.
    folio = apparatus._as_folio(doc.get("folio"))
    ann_store = stores.annotations(root)
    # **Two witnesses to what a leaf holds, and the page is the better one.**
    # The headings it marks are sections it holds outright, folio or none. The
    # printed Contents says what is open where the page *begins* — the fold over
    # every entry but those, since a heading the page marks opens below its top.
    # The fold over all of them answered only for the folio's last heading: a
    # section opening and closing on the leaf, or the one the leaf begins in,
    # reached no annotation at all.
    toc = load_toc(root)
    marked = set(ui.section_marks(doc["html"], stores.fragments(root),
                                  {e["id"]: 1 for e in toc if e.get("id")}))
    opened = toc_containing([e for e in toc if e.get("id") not in marked], folio)
    anns = annots.for_page(ann_store, ref, opened + sorted(marked))
    store = stores.load(root)
    notices = ui.annotation_blocks(anns["top"], store, base)
    supplements = ui.annotation_blocks(anns["bottom"], store, base)
    if place:
        html, notices, supplements = _place_annotations(
            doc["html"], notices, supplements, root, opened=opened)
        if html != doc["html"]:
            doc = {**doc, "html": html}
    return {"doc": doc, "notices": notices, "supplements": supplements,
            "placed": folio is not None,
            "store_has_toc": annots.has_toc_attachments(ann_store)}


# -------------------------------------------------------------- the entities


#: How many pages a card's mention list names. A card is for sizing an entry up,
#: not for reading the corpus through; `entity occurrences` is the whole list.
MENTIONS = 8

#: How many hits in the text a search lists.
SEARCH_HITS = 200


def _mentions(ident: str, refs: list[str], root: Path) -> dict:
    """One entity's mentions, out of the cached whole-store sweep, **by page**.

    **One row per page and not per occurrence.** "Where does this appear" is a
    page question, and the per-occurrence list answered it badly: `place:markovo`
    is linked four times on 1-045 alone, so the first eight rows were four pages
    with the same word in them and the reader learned nothing a count would not
    have told them in a quarter of the space.

    **Filtered to `refs`, which is the page list the view is serving**, so a row
    never names a page that 404s; the sweep is over everything and the
    narrowing happens here.

    The snippet prefers an *unlinked* hit, which carries the prose either side —
    a linked one's text is the form itself, and a row saying "Markova: Markova"
    is a row that has said nothing. `swept` is on the card because a bare zero
    cannot be told from "never mentioned", and today it usually means one of two
    other things: the page was never generated, or the alias was added after
    the last `tei generate`.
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
    rows = sorted(pages.values(), key=lambda r: r["ref"])
    # **`by_ref` is every page, and `rows` is the eight the card shows.** The
    # contents panel marks chapters, and a chapter is not reached by the first
    # eight pages of an entity that appears on forty — truncating before the fold
    # would leave whole chapters unmarked and look, on screen, exactly like an
    # entity that is not mentioned in them.
    return {"rows": rows[:MENTIONS], "pages": len(rows),
            "by_ref": {r["ref"]: r["linked"] + r["unlinked"] for r in rows},
            "total": sum(r["linked"] + r["unlinked"] for r in rows),
            "swept": len(refs)}


def _text_link_html(row: str, root: Path) -> str:
    """A `text:` row on a card (`intertext`): the cited text in its own edition —
    its index, or the run of the entry named — or, where this workspace cannot
    place it, the row as written, which is the store's own word for it."""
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
    # **A Tier-1 alias links to its lexicon card.** In the page text the entity
    # link wins, since an anchor inside an anchor is not markup — so the card is
    # where the form's own entry has to be reachable, and this row is the place:
    # it is the one spot that says "this entity is called that, in Chukchi".
    #
    # **Only where the lexicon holds the form.** A Tier-1 alias the corpus never
    # attests — `Vanker`, which carries no inventory glyph, or `kavraˊlɪn` where
    # the page sets `Kavraˊlɪn` — has no card, and a link to nothing reads as a
    # card that exists. The row still says the language; it just links nowhere.
    held = stores.lexicon_addresses(root)

    def lex(t: dict) -> str:
        if not langs.is_tier1(t["lang"]):
            return ""
        form = lexicon.norm_form(t["form"])
        return form if held.get(addresses.form_hash(form)) == form else ""

    aliases = [
        {**t, "note_html": ui.inline_html(t["note"], store, base, layout.stem(root)),
         "lang_name": langs.name(t["lang"]) if t["lang"] else "",
         "lex": lex(t)}
        for t in rec["aliases"]
    ]
    # **The way back to a word's card**, derived from the card files: the card
    # names its members, so the entry's own file never has to name the card.
    words = [{"id": i, "title": c["title"] or c["forms"][0]["form"]}
             for i, c in sorted(stores.cards(root).items())
             if ident in c["members"]]
    return {
        "rec": {**rec, "aliases": aliases},
        "ident": ident,
        "base": base,
        "gloss": ("" if rec["gloss"] == UNWRITTEN else
                  ui.gloss_html(rec["gloss"], store, base, layout.stem(root))),
        "links": [_text_link_html(ln, root) if ln.startswith(f"{intertext.KIND}:")
                  else ui.link_html(ln, assets) for ln in rec["links"]],
        "image": _picture(root, rec, base),
        "contested": [{"id": c, "canonical": store[c]["canonical"]} for c in contested],
        "words": words,
        "located": bool(geo.located(ident, store, root)),
        "props": ui.property_rows(rec, store, root),
        # Where the entry sits in its own class. Not the atlas's tree — a located
        # entry has that in the map pane beside it, and the two hierarchies are
        # kept apart on purpose (`entities.kin_parent`).
        "kin_nodes": ui.kin_tree(ident, store),
        "trails": ui.entity_trails(ident, store, root, base),
        "mentions": _mentions(ident, refs, root),
        # No folio is in play here, so there is no refusal to state: an entity
        # attachment names the entry outright.
        **_ann_ctx(annots.for_entity(stores.annotations(root), ident), store, base),
    }


def _ann_ctx(anns: dict, store: dict, base: str = ui.BASE) -> dict:
    return {"notices": ui.annotation_blocks(anns["top"], store, base),
            "supplements": ui.annotation_blocks(anns["bottom"], store, base)}


@router.get("/entity/{cls}/{slug}")
@router.get("/partial/entity/{cls}/{slug}")
def entity(request: Request, cls: str, slug: str):
    """The entry, and — on a page of its own — its map beside it. Addressed as
    `addresses.entity` writes it: the identity's colon is a directory.

    **The `/partial/` fragment deliberately carries no map.** It is what the
    stack injects and what a hover preview floats, and both of those are read *while*
    the pane is showing the geography already; a second copy of it inside the
    card would answer a question nothing was asking and cost a map render per
    hover. The pane is the one place a map is.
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
    if ctx.get("located"):
        ctx["map_subject"] = ident
    # Where the entry is mentioned, said in the book's own divisions rather than
    # as a page list: a reader sizing an entry up wants to know it is a chapter's
    # subject and a passing name in two others, and forty refs sorted by scan
    # number do not say that.
    #
    # `None` and not an empty dict where the store holds no such entry: the panel
    # reports a failure to place what it was *asked* to place, and an id nothing
    # answers to was never asked about. That page has its own refusal to make.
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
                # Only where there were pages to place, on `_mentions`' own
                # reasoning: a bare zero cannot be told from "never mentioned",
                # and an entry the corpus does not mention has not failed to be
                # placed in the Contents. The card's mention rows say that
                # already, with `swept` beside them.
                absent=("No mention of this entry is placed in the printed "
                        "Contents."
                        if rec is not None and ctx["mentions"]["by_ref"]
                        else "")),
            **ctx,
        ),
    )


def _disambig_card(request: Request, ident: str, root: Path):
    """A contested form's card: the entries claiming it, each with its gloss's
    opening paragraph — enough to choose by, which is all this card is for.

    **No mentions, no map, no Contents tab.** Each member's own card has those,
    one click on, and are where they mean something: a page list of every
    *Anadyr* would be the river's, the district's and the bay's run together.
    """
    base = _base(request)
    store = stores.load(root)
    held = disambiguations(alias_index(store)).get(ident)
    # **The editor's account of the word, and the senses in its order** where a
    # card file gives them (`entities.parse_card`): the primary sense first, not
    # whatever the alphabet puts there — "Americans" first for *taˊn˙ñɪt*, which
    # named the Koryak and the rest by extension, read as the word's meaning.
    card = stores.cards(root).get(ident)
    lore = ("" if not card or card["gloss"] == UNWRITTEN else
            ui.gloss_html(card["gloss"], store, base, layout.stem(root)))
    members = []
    for i in card_members(card, held["ids"]) if held else []:
        rec = store[i]
        first = rec["gloss"].strip().split("\n\n")[0]
        members.append({
            "id": i, "canonical": rec["canonical"], "cls": rec["class"],
            "gloss": ("" if rec["gloss"] == UNWRITTEN else
                      ui.gloss_html(first, store, base, layout.stem(root)))})
    title = (card and card["title"]) or (held["forms"][0] if held else ident)
    ctx = {"held": held, "ident": ident, "title": title, "members": members,
           "lore": lore, "lore_status": card["status"] if card else "",
           "ranked": bool(card),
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
    """Each section's notice at the top of the narrowest section of it this view
    shows, and its supplement at that section's foot — `ui.place_annotations`,
    over this text's ToC.

    A page-attached block, and a section one whose section has no top or foot
    here, are handed back for the template to set above and below the text: the
    reader arrived at the page rather than at a point inside it.

    `chapter` limits the boundaries to one chapter's entries. A chapter shows its
    neighbours' shared leaves in part, and a section of the next chapter is not
    a place in this one.

    Returns new HTML and never writes into `doc`: `stores.render` is
    `lru_cache`d, so splicing into the record it handed out would serve one
    page's notices on every later render of it.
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

    **The join stays out of `stores.render`'s cache and reaches the reader
    anyway.** `tei_html` emits a `<figure>` carrying only what the page says and
    an inert `<a class="figref">`, for the cache reason `el_figure` sets out; this
    runs per request, off `_figures` and `figref_rows`, whose own keys name the
    stores that can move a box. What changes is where the markup is assembled:
    it used to be `edition.js`, off a `STATE.figs`/`STATE.figrefs` payload, so a
    reader with no script got an adjudicated caption over a blank space and a
    cross-reference that was a dotted underline and nothing else.

    A figure the join has no row for is left as the renderer wrote it, which is
    `edition.js`'s old `if (!el) continue` read from the other end: the records
    are positional to the renderer's handles, and a mismatch means one of the two
    is stale, never that some other figure's picture will do.

    Returns a **copy** of `doc`. `stores.render` is `lru_cache`d, and writing the
    spliced HTML back into the record it handed out is exactly how the stale
    placement this whole arrangement exists to prevent would get cached after all.
    """
    m = _fig_macro()
    by_i = {f["i"]: f for f in figs}

    def splice(html: str) -> str:
        html = ui.hang_figures(
            html, lambda i, n: str(m.head(by_i[i], n, i)) if i in by_i else "")
        return ui.link_figrefs(
            html, lambda i, body: str(m.ref(refs[i], body)) if i < len(refs) else "")

    # **The notes are the page's other stream of rendered HTML, and they carry
    # references.** `el_note` holds a footnote's words aside for the template to
    # set at the foot, so a `(Plate XXXVI, Fig. 2)` inside one never appears in
    # `doc["html"]` — `1-132` prints two and neither is in the body. The script
    # this replaced queried the whole document and so reached them without ever
    # having to know that; a splice over one string does not, and 36 references
    # corpus-wide were left inert until this ran over both. The handle index runs
    # across body and notes together, which is what lets one `refs` serve both.
    out = {**doc, "html": splice(doc["html"]),
           "notes": [{**n, "html": splice(n["html"])} for n in doc["notes"]]}
    return doc if out["html"] == doc["html"] and out["notes"] == doc["notes"] else out


def _fig_macro():
    """The figure macros, reached as a module for `_ann_macro`'s reason."""
    return templates.env.get_template("edition/_figure.html").module


def _ann_macro():
    """The block macro, reached as a module so one renderer serves both places.

    The template is the only definition of what an annotation looks like; a
    second copy built as a Python string here would drift from it the first time
    either changed.
    """
    return templates.env.get_template("edition/_annotations.html").module


#: A class's heading, as the index and its class page print it.
_ANN_TITLES = {"notice": "Notices", "supplement": "Supplements"}


#: The ledger's `people`, as a reader of the English needs it.
_PEOPLE_EN = {"чукча": "Chukchee", "чукчанка": "Chukchee woman"}


@router.get("/informants")
def informants_page(request: Request):
    """Who told each text: the informant ledger (`edition/informants.json`) as
    a page of the apparatus, one section per teller. The tellers are the
    ledger's and not the encyclopedia's: what the book records of them is a
    line closing a text, and the ledger is that line's store.

    A text with no ledger, a monograph, has no such page.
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

    A `toc:` target is the one that can refuse: `apparatus.locate` answers from
    the folio index, and a section whose opening folio nothing witnesses has no
    leaf to send a reader to. **Said as a sentence rather than rendered as dead
    text** — the same ruling the contents panel makes.
    """
    store = stores.load(root)
    toc = {e["id"]: e for e in load_toc(root)}
    rows = []
    for t in rec["attaches"]:
        if t["kind"] == "page":
            rows.append({"label": t["value"], "why": "page",
                         "url": f"{base}/page/{t['value']}"})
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
            # **The heading's own address**, `/chapter/viii/food#intoxicants`, as
            # `_resolved` redirects a ToC link to — never the bare leaf it opens
            # on, which drops the reader at the top of a page above the heading.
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

    **Served whatever its status**, unlike the blocks it puts on a page. A
    `proposed` annotation attaches to nothing, and this is where a reviewer reads
    it before ratifying — a store whose unratified entries were unreachable would
    have no review step at all.
    """
    root = _root(request)
    ident = f"{cls}:{slug}"
    try:
        annots.split_id(ident)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    rec = stores.annotations(root).get(ident)
    if rec is not None:
        # The raw parse record has no `video`; `annotation_blocks` is what adds
        # it, and this page does not go through that. Same call, one place.
        rec = rec | {"links": [r | {"embed": ui.youtube_embed(r["url"])}
                               for r in rec["links"]]}
    store = stores.load(root)
    base = _base(request)
    ctx = {"rec": rec, "ident": ident, "base": base,
           "summary_html": ui.gloss_html(
               annots.expand_links(rec["summary"], rec["links"]), store, base)
           if rec else "",
           "full_html": ui.annotation_full_html(rec, store, base) if rec else "",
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
    """Every attested Tier-1 form, grouped by the language its pages set.

    **Grouped by language, unassigned included.** A form's language is a row in
    `rulings/languages/`, which `tei generate` joins into every page; a form no
    row rules sits in the last branch. Showing it that way makes the index
    double as the language worklist, where a tree over only the assigned forms
    would hide its size.

    Every one of the Tier-1 codes appears whether or not it holds anything, for
    the reason the class tree shows its empty classes: a vocabulary that lists
    only its populated half quietly misrepresents its own size.
    """
    root = _root(request)
    forms = _forms(root)
    groups = [{"lang": lang,
               # The empty branch is labelled rather than left blank: it is the
               # language worklist and by far the largest, and a heading with
               # no text would read as a rendering fault.
               "name": langs.TIER1_NAMES.get(lang) or "unassigned",
               "rows": [r for r in forms if r["lang"] == lang]}
              for lang in [*langs.TIER1_NAMES, ""]]
    written = sum(1 for r in forms if r["note"])
    return templates.TemplateResponse(
        request,
        "edition/lexicon.html",
        _ctx(request, groups=groups, pane=True, side_fixed=True,
             here=f"{len(forms)} forms · {written} with an editor's note",
             meta={"title": f"Lexicon — {stores.work(root)['title']}",
                   "description": f"Every native form printed in "
                                  f"{stores.work(root)['title']}: {len(forms)} forms, "
                                  f"{written} with an editor's note."}),
    )


def _forms(root: Path) -> list[dict]:
    """The lexicon's population: every form `gt/ocr/` attests, in one list.

    Assembled from three stores and owned by none of them — the forms and their
    counts from adjudicated ground truth, the language and attesting pages from
    `tei/` where a `rulings/languages/` row rules one, the note from
    `edition/lexicon/` where an editor has written one. A form with no entry is
    not missing from this list; it is a form nobody has written about, which is
    most of them.
    """
    attested = stores.attestations(root)
    store = stores.lexicon_store(root)
    prose = stores.not_native(root)
    out = []
    for f in _attested_forms(stores.native(root)):
        form = lexicon.norm_form(f["form"])
        if form in prose and form not in attested:
            continue                  # ruled prose, German, Russian: not native
        langs = sorted({lang for _ref, lang in attested.get(form, [])})
        rec = store.get(form)
        out.append({
            "form": form,
            "key": f["key"] or "",
            "count": f["count"],
            # Blank rather than a guess where no row rules the form, and the
            # *first* of several rather than a silent pick
            # where the pages set one string as two languages — the row says
            # `langs` too, so the grouping never hides the disagreement.
            "lang": langs[0] if len(langs) == 1 else "",
            "langs": langs,
            "note": bool(rec and rec["note"]),
            "status": rec["status"] if rec else "",
        })
    # By the key where there is one, by the form where there is not — and the
    # keyless sort last within their letter rather than first, so a group of
    # them cannot look like the head of the list.
    out.sort(key=lambda r: ((r["key"] or r["form"]).lower(), not r["key"],
                            r["form"]))
    return out


def _attested_forms(native: dict) -> list[dict]:
    """Every Tier-1 form `gt/ocr/` attests, addressable or not (`lookup.attested`).

    A form with no key is reachable by its exact spelling and by nothing else.
    That is a real limitation of the address, not of the entry, and the index
    says so in the row rather than leaving the column blank.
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

    **Found by the hash, then the whole name checked.** `addresses.lexicon_hash`
    reads the hash off the end, the index (`stores.lexicon_addresses`) maps it to
    a form, and the address must then be exactly that form's
    `addresses.lexicon_name` — so a wrong stem is a 404 rather than a second
    spelling of one card. Nothing else is an address: not the form, not its handle
    key, not `lang:form`. The key is a typing handle (`lexicon lookup`).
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
    """What `forms.md` says the form means, for its card: the gloss and gloss-note
    (`reading`, its word's where its own row has none), the word it is a
    spelling of, and the word's other spellings that have a card. All `#llm`."""
    from ..rulings import glossing_row
    rows = stores.form_table(root)
    r = rows.get(form)
    if r is None:
        g = stores.override_glosses(root).get(form)
        return {"reading": {"gloss": g.gloss, "note": g.gloss_note} if g else None,
                "word": "", "spellings": []}
    g = glossing_row(rows, form)
    head = r.word or form
    carded = set(stores.lexicon_addresses(root).values())
    return {
        "reading": {"gloss": g.gloss, "note": g.gloss_note} if g else None,
        "word": r.word if r.word in carded else "",
        "spellings": sorted(f for f, x in rows.items()
                            if f != form and f in carded
                            and (x.word == head or f == head) and f != r.word),
    }


@router.get("/lexicon/{name}")
@router.get("/partial/lexicon/{name}")
def lexicon_card(request: Request, name: str):
    """One form's card, at `addresses.lexicon(form)`: `lexicon/kuluci-<hash8>`."""
    root = _root(request)
    native = stores.native(root)
    store = stores.lexicon_store(root)
    form = _form_at(request, name)

    rec = store.get(form)
    attested = stores.attestations(root).get(form, [])
    # Named `assigned`, not `langs`: this function imports the `langs` module,
    # and a local of that name shadows it three lines later — the same shadow
    # that once hid the `lexicon` module from this file.
    assigned = sorted({la for _r, la in attested})
    ctx: dict = {
        "form": form,
        "base": _base(request),
        "lang": assigned[0] if len(assigned) == 1 else "",
        "langs": [{"code": la, "name": langs.name(la)} for la in assigned],
        "pages": sorted({r for r, _la in attested}),
        "lines": _printed_lines(native, form),
        "ipa": _ipa_ctx(form) if form else None,
        "rec": rec,
        "note": (ui.gloss_html(rec["note"], stores.load(root), _base(request))
                 if rec else ""),
        "seen_by": sorted(f for f, r in store.items() if r["see"] == form),
        "names": _named(root, form, _base(request)),
        **_reading(root, form),
    }
    if _partial(request):
        return templates.TemplateResponse(request, "edition/_lexicon.html", ctx)
    # **Where the form shows up, by division** — the same mark an entity's
    # mentions make, and it needs no more warrant here than there: the lexicon's
    # identity *is* the form, so no alias table stands between the word and the
    # pages. There is nothing to be wrong about, and the numbers move only when a
    # page they were read off is corrected.
    #
    # **Out of `gt/ocr/`, and `tei/` only in addition.** `tei/` is generated from
    # `gt/ocr/`, so the keyed corpus is the witness, each form carrying the refs
    # a human keyed it on. The union rather than a choice, because both answer
    # the same question.
    #
    # **A count of pages, not of occurrences.** `f["count"]` is per corpus and
    # `refs` is the set of leaves, so a folio contributes 1 and a division's
    # number is how many attested pages lie under it. That is what these stores
    # know: which pages carry the form. `f["count"]` would say how often, over a
    # corpus, which is not a fact about any division.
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
                 # Only where there were pages to place. A form the corpus does
                 # not attest has not failed to be placed in the Contents — it is
                 # simply not there, which the card's own rows already say, and
                 # blaming the Contents for it would name the wrong cause.
                 absent=("No attestation of this form is placed in the printed "
                         "Contents." if refs else "")),
             **ctx),
    )


def _named(root, form: str, base: str) -> list[dict]:
    """The entries the encyclopedia says this form names, as `{id, title, url}`.

    A page links `Kavraˊlɪn` to the Kavralit and its card said nothing of it: the
    word and the thing it names were two cards with no road between them. The
    claim is the alias table's, read by `entities.match` over the form alone, so
    the case ladder that reaches `Kavraˊlɪn` from the row `kavraˊlɪn` on a page
    reaches it here too. A contested form lists every claimant, the card's own
    "one of these"; nothing is chosen among them.
    """
    from ..entities import alias_index, match
    store = stores.load(root)
    hits = [h for h in match(form, alias_index(store))
            if h["start"] == 0 and h["end"] == len(form)]
    ids = hits[0]["ids"] if hits else []
    return [{"id": i, "title": (store.get(i) or {}).get("canonical") or i,
             "url": f"{base}/{addresses.entity(i)}"} for i in ids]


def _native_form(native: dict, form: str) -> dict | None:
    """This form's record in `gt/ocr/`, by its normalised spelling. `None` where
    the keyed corpus does not attest it."""
    return next((f for f in _attested_forms(native)
                 if lexicon.norm_form(f["form"]) == form), None)


def _printed_lines(native: dict, form: str) -> list[dict]:
    """The lines `gt/ocr/` printed this form on, at most a handful.

    `lexicon lookup`'s reasoning, and the reason a card is worth reading before
    anybody has written a word about the form: `Kuluˊči` alone is a string,
    "south of Kuluˊči Bay" is a place.
    """
    rec = _native_form(native, form)
    return rec["lines"][:8] if rec else []


def _ipa_ctx(form: str) -> dict | None:
    """The imputed pronunciation as data, so the template can escape it.

    `speakable` is decided here because it depends on whether espeak-ng has
    phonemes for the string, which is a question about the host rather than
    about the form.
    """
    r = ipa.impute(form)
    # A partial imputation has no `ipa` (`ipa.Imputed`), but still has
    # something to say: which characters no rule reaches.
    if not r.ipa and not r.unresolved:
        return None
    phonemes, _dropped = speech.to_espeak(r.ipa) if r.ipa else ("", [])
    return {
        "value": r.ipa,
        "speakable": bool(phonemes),
        # Under the form's own card (`addresses.speech`), never a URL built from
        # the IPA: speech is only ever offered here, and a sound named by its
        # phonemes was a file name of combining marks.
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


@router.get("/atlas")
def atlas(request: Request):
    root = _root(request)
    store = stores.load(root)
    kids = geo.children(store)
    roots = sorted(
        r["id"]
        for r in store.values()
        if not entities.tree_parent(r) and geo.located(r["id"], store, root)
    )

    def node(ident: str) -> dict:
        rec = store[ident]
        return {
            "id": ident,
            "canonical": rec["canonical"],
            # **The class on every node, not only on the root it hangs under.**
            # The tree nests across classes — a river inside a land region, a
            # village inside a river's basin — so the heading says what the root
            # is and nothing said what any of the hundred names below it were.
            # Read against `mark`, which is a different question: `cls` is what
            # the thing *is*, `mark` is how the atlas knows where it is.
            "cls": rec["class"],
            # Four, since `geo:` absorbed `area:`: a node whose only members are
            # other entities is located by transclusion, and reading it as
            # "framed" would say the atlas computed a box from what lies beneath
            # when in fact somebody wrote down where to look.
            "mark": ("shape" if geo.geo_shapes(rec)
                     else "point" if geo.geo_points(rec)
                     else "transcluded" if geo.geo_refs(rec)
                     else "framed"),
            "children": [
                node(k) for k in kids.get(ident, []) if geo.located(k, store, root)
            ],
        }

    # **Grouped by class, because two different relations were sharing one
    # level.** `place` and `water` nest — a tributary inside its trunk, a
    # village inside its basin — and that containment forest is what the atlas
    # was built to walk. A people nests in neither: it has an extent and no
    # parent, so once every ethnicity carried its sprachraum they all landed
    # flat at the top, beside the one `place` root and above the rivers. Worse,
    # a `language:` class then held a second entry per people drawing the very
    # same polygon, which reads as a duplicate when the two sit adjacent with
    # nothing saying why. That class is retired; the flattening it made obvious
    # was never its fault and is still here.
    #
    # So the class is the heading and the containment tree lives under it. The
    # encyclopedia index does the same thing for the same reason; what differs
    # is that this one is still scoped to located subtrees.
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


@router.get("/entity/{cls}")
def entity_class_index(request: Request, cls: str):
    """One class of the encyclopedia: the same tree, that class alone. It is what
    a reader trims `entity/person/bogoras` to, so it is a page and not a 404."""
    if cls not in ENTITY_CLASSES:
        raise HTTPException(404, f"no entity class {cls!r}")
    # `entity/disambig/` is the list of cards: no class files under it, but it is
    # what a reader trims a card's address to, as for any class.
    return _encyclopedia(request, cls)


def _encyclopedia(request: Request, only: str | None = None):
    """The encyclopedia, grouped by class and then by containment.

    **`within:` is containment in general, not the geography's.** This page used
    to stop at two levels on the ground that nothing made a people a child of a
    people — which was already false when it was written: `people:maritime-chukchi`
    and `people:reindeer-chukchi` sit under `people:chukchi`, and the fact was
    visible only on the atlas, which will not draw a people. So a class's entries
    nest under their parent where the parent is in the same class.

    **Same class only, and that is the honest cut.** `water:anadyr` is inside
    `place:chukotka`, so following the field across classes would file half the
    rivers under *place* and leave the *water* branch a list of orphans. A child
    whose parent is elsewhere sits at its own class's top level and its card
    names the parent, which is where a cross-class chain is legible.

    **Classes in `ENTITY_CLASSES` order, and every class whether or not it holds
    anything.** The order is authored (person, people, place, water, … ) and says
    something alphabetical order would not; and four of the eleven are empty
    today, so a list of only the populated ones would quietly show half the
    vocabulary. That is the silence the atlas's `absent` rows exist to break.

    Proposed-first is preserved from the flat listing, now within each level:
    nothing links an unaudited entry by rule, so it is what wants reading first.
    """
    root = _root(request)
    store = stores.load(root)
    rep = stores.check(root)
    # **`kin_parent`, not the atlas's edge**: this page asks what a thing
    # belongs to, so `part-of:` leads. `people:naukans` is `within: place:naukan`
    # and `part-of: people:yupik`; under the atlas's edge it hangs from a
    # village, which is correct on a map and leaves `people:yupik` showing no
    # subgroups at all on a page about peoples.
    kids = entities.kin_children(store)

    def rank(ident: str) -> tuple:
        return (store[ident]["status"] != "proposed", ident)

    def node(ident: str, cls: str) -> dict:
        return {"rec": store[ident],
                "kids": [node(k, cls) for k in sorted(kids.get(ident, []), key=rank)
                         if store[k]["class"] == cls]}

    groups = []
    for cls in ENTITY_CLASSES if only is None else (only,):
        if cls == DISAMBIG:
            continue   # derived from the others' claims; no entry to list
        here = [r["id"] for r in store.values() if r["class"] == cls]
        # A parent in another class does not nest, so it is a top-level row of
        # its own class rather than one this page silently drops.
        tops = [i for i in here if not entities.kin_parent(store[i], store)]
        groups.append({"cls": cls, "count": len(here),
                       "nodes": [node(i, cls) for i in sorted(tops, key=rank)]})
    # **The disambiguations, listed.** Derived from the claims, so they have no
    # entry and no class tree; but a card can carry the editor's account of its
    # word (`entities.parse_card`), and one nobody could browse was one nobody
    # could see wanted an account. A row a card: its title, its forms, its
    # members in reading order, and whether it has an account yet.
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
                "account": card["status"] if card and card["gloss"] != UNWRITTEN
                           else ""})
        disambigs.sort(key=lambda r: r["title"].casefold())
    title = stores.work(root)["title"]
    if only is None:
        here = f"{rep['entities']} entries · {rep['proposed']} awaiting review"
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
        # Whatever this sitting can read, it can find: a page reachable at its own
        # URL and invisible to search is a worse lie than an unread page in the
        # results, and each hit carries its rank.
        for ref in _leaves(request):
            if len(hits) > SEARCH_HITS:
                break
            path, rank = tei_html.page_source(ref, root)
            if path is None:
                continue
            doc = stores.render(path, root)
            if not doc["ok"]:
                continue
            # Tags stripped from already-escaped HTML, so what comes out carries
            # `&amp;` where the page had `&`. It is unescaped once here rather
            # than re-emitted as markup, which is what the old version did.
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
    # One past the cap is how a cut list is told from one that happens to fill it,
    # and the header says so: a list that stops silently reads as all there is.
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
    """A form's imputed pronunciation, spoken, at `addresses.speech(form)`. The
    form is found as its card's is (`_form_at`), so a sound exists only for a
    form the lexicon holds, and its IPA is the one the card shows.

    `.wav` on the address for `_leaf_urls`' reason: it is what lets a static
    build write the sound to disk and a host serve it as one."""
    r = ipa.impute(_form_at(request, name))
    if not r.ipa:
        raise HTTPException(404, f"no pronunciation is imputed for {name!r}")
    try:
        wav = speech.wav_for(r.ipa)
    except speech.Unspeakable as e:
        return Response(str(e), status_code=400, media_type="text/plain")
    return Response(wav, media_type="audio/wav")


class Ratify(BaseModel):
    id: str


class NewEntity(BaseModel):
    """The fields `edition_ui._new` reads. `aliases` was absent once and that is
    not cosmetic: Pydantic drops what it does not declare, so an entry created
    without it went in carrying the placeholder alias row — a record that exists,
    looks complete and asserts nothing."""

    id: str = ""
    canonical: str = ""
    aliases: list[str] = []
    gloss: str = ""
    form: str = ""


@router.post("/ratify")
@fetched
def ratify(request: Request, body: Ratify):
    """`fetched`, like every other editor's writes. `_ratify` *returns*
    `{"error": …}` for a domain refusal, which worked unmarked; what did not is
    anything that **raises** inside it — a `relink` failure, an `OSError`, a
    `Malformed` from the reload — which came back as an HTML traceback that
    `ratify.js` then tried to parse."""
    return ui._ratify(body.id, _root(request))


@router.post("/entity/new")
@fetched
def new_entity(request: Request, body: NewEntity):
    return ui._new(body.model_dump(), _root(request))


@router.get("/static/{name}")
def site_mark(request: Request, name: str):
    """The site marks the old `/static/` route served. Kept as a redirect rather
    than dropped: `edition/entities/` records and any bookmark still name the old path,
    and a 404 here would show as a missing icon nobody would trace."""
    return RedirectResponse(f"{_assets(request)}/site/{name}", status_code=308)


register(Editor(name="edition", port=ui.PORT, home="/", router=router))
