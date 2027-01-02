"""The reading view — the generated TEI, the encyclopedia, and the scan, in a browser.

The layout is two columns: the text, and beside it a **map pane** over a **stack** of
cards. Clicking an entity link or the scan button pushes a card; a pinned card stays
above the rest. The map pane holds a *selection*: an entry's map button adds it.

**It writes to `edition/entities/`, and the click is the human act**, the same one as
`harness entity approve --commit`. Every write runs `entity check` on the result and is
undone if the store would not check out.

The routes and page markup are `harness/web/edition.py` and the templates beside it.
Here is what any front end would need: the markup a gloss may use, which fields of a
record must reach a reader, the trees and trails, where annotations go, and the two
guarded writes.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path

from . import addresses, geo, layout, pictures
from .entities import (
    DISAMBIG,
    GEO_CLASSES,
    WIKILINK,
    approved,
    cards,
    check,
    kin_children,
    kin_parent,
    load,
    path_for,
    split_id,
    tree_parent,
)
from .entity_file import approve_text
from .layout import stem_for

# `scan_for` is re-exported: this module's callers name it here.
from .paths import scan_for  # noqa: F401
from .refs import norm_ref

PORT = 8734
REF_OK = re.compile(r"^\d+-\d+$")

#: Where the reading view is mounted by default. **A default, not the mount**: `edition
#: build` mounts the router under its own prefix (`web.build.site_app`). Every function
#: that writes a link takes the base as a plain string defaulting to this, never a request.
BASE = "/edition"

#: Where the static files are served from, the second prefix a page needs. Not
#: under `BASE` live: one server mounts `/static` for all four tools.
ASSETS = "/static"




#: Where an editor's own version of a whole leaf lives, and the extensions it may
#: take, **vector first**. `1-361`, part 1's foldout map, is the leaf it exists for.
#:
#: **Under `edition/`, not `gt/`**: a reworked leaf improves on what the page shows,
#: which `gt/` may never do. Tracked, and never written by a rule. See `docs/edition.md`.
PAGE_IMG = "edition/page-img"
LEAF_MEDIA = {".svg": "image/svg+xml", ".png": "image/png",
              ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
LEAF_EXTS = tuple(LEAF_MEDIA)


def leaf_source(ref: str, root: Path) -> tuple[Path | None, str]:
    """An editor's version of this leaf, or nothing: `(path, rank)`. The rank travels
    with the path, as in `figures.crop_source`.

    **Reading view only.** The segmenters, the ink checks and `views build fig-crops` resolve through
    `scan_for`, which never consults this: a retouched leaf is manufactured evidence and
    must not reach anything that measures ink.

    **Exempt leaves only**, of any kind. A file for a page the pipeline still owns is
    ignored here and reported by `apparatus runs`.
    """
    from .zones import is_exempt

    ref = norm_ref(ref)
    if not is_exempt(ref, root):
        return None, "scan"
    for ext in LEAF_EXTS:
        p = root / PAGE_IMG / f"{stem_for(ref, root)}{ext}"
        if p.exists():
            return p, "ed"
    return None, "scan"


#: Where `tools/build_leaf_layers.py` writes what it derives from a master, and what the
#: two layers are called. Derived and gitignored.
PAGE_IMG_LAYERS = "mz/page-img"
LEAF_LAYERS = {"colour": ".colour.jpg", "lines": ".lines.png"}


def leaf_layers(ref: str, root: Path) -> dict[str, Path] | None:
    """The editor's leaf split for delivery, `{"colour": …, "lines": …}`, or nothing.

    **Both or neither**: either half alone would render without error and pass for the
    map, with its names or its ethnic areas missing. The caller falls back to the master.
    """
    ref = norm_ref(ref)
    if leaf_source(ref, root)[0] is None:
        return None
    out = {name: root / PAGE_IMG_LAYERS / f"{stem_for(ref, root)}{ext}"
           for name, ext in LEAF_LAYERS.items()}
    return out if all(p.exists() for p in out.values()) else None


#: The leaf kinds the index shows as a picture, and how many pixels wide: about
#: twice what the stylesheet displays. A kind absent here has no thumbnail.
THUMBS = {"cover": 100, "map": 720}


@lru_cache(maxsize=32)
def _thumb(path: str, _mtime_ns: int, width: int) -> bytes:
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("L" if im.mode in ("1", "L") else "RGB")
        w = min(width, im.width)
        small = im.resize((w, max(1, round(im.height * w / im.width))),
                          Image.Resampling.LANCZOS)
    buf = BytesIO()
    small.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def leaf_thumb(path: Path, width: int) -> bytes:
    """A leaf or a picture downscaled. **Reading view only**, never read as evidence.
    Cached on the mtime, so a replaced file is seen."""
    return _thumb(str(path), Path(path).stat().st_mtime_ns, width)


# --------------------------------------------------------------- the page


# ------------------------------------------------------------- the entities

#: How a `link:` row renders: `(address, label, icon)`. A record holds the *identifier*
#: (`wikipedia:Chukchi_people`), never a URL; the address is here.
LINK_KINDS = {
    "wikipedia": ("https://en.wikipedia.org/wiki/{}", "Wikipedia", "wikipedia"),
    "wikipedia-ru": ("https://ru.wikipedia.org/wiki/{}", "Wikipedia (Russian)", "wikipedia"),
    "wikidata": ("https://www.wikidata.org/wiki/{}", "Wikidata", "wikidata"),
    # The provenance of a `geo:` that `tools/gazetteer.py` derived.
    "geonames": ("https://www.geonames.org/{}", "GeoNames", ""),
    "dplace": ("https://d-place.org/parameters/{}", "D-PLACE", ""),
    "url": ("{}", "", ""),
}

#: Where a `geo:` point can be opened on somebody else's map. OpenStreetMap leads because
#: the editor checked the coordinates on it; `mlat`/`mlon` drops a marker there.
#:
#: **The zoom is deliberately low.** These points are good to about ±1 km, and street
#: level would claim more; z10 shows the coast and river mouth to judge one by.
MAP_SERVICES = (
    ("OpenStreetMap",
     "https://www.openstreetmap.org/?mlat={lat:.4f}&mlon={lon:.4f}"
     "#map=10/{lat:.4f}/{lon:.4f}"),
    ("Google Maps",
     "https://www.google.com/maps/search/?api=1&query={lat:.4f},{lon:.4f}"),
)


def map_links(lat: float, lon: float) -> list[dict]:
    """`MAP_SERVICES` resolved against one coordinate, as `{name, url}` rows. Plain
    strings: the template escapes them."""
    return [{"name": name, "url": url.format(lat=lat, lon=lon)}
            for name, url in MAP_SERVICES]


_STRONG = re.compile(r"\*\*([^*\n]+)\*\*")
_EM = re.compile(r"\*([^*\n]+)\*")
_CODE = re.compile(r"`([^`\n]+)`")
#: `[text](url)`, on already-escaped input, so the URL arrives with `&` as `&amp;`. No
#: parentheses inside the target: `Anadyr_(river)` belongs in a `link:` row.
_LINK = re.compile(r"\[([^\]\n]+)\]\(([^\s()<>]+)\)")
#: A gloss may link out to `http` and `https` and to nothing else: escaping does not stop
#: a `javascript:` href.
LINK_SCHEMES = ("http://", "https://")
#: A markdown bullet: `- ` or `* ` at the start of a line.
_BULLET = re.compile(r"^[-*]\s+(.*)$")
#: A subheading, `###` or deeper. Never `#` or `##`: both authored stores slice their
#: files on `##`, so one that shallow is a section boundary and never reaches here.
_HEADING = re.compile(r"^(#{3,6})\s+(.*)$")
#: A block quotation, `> ` at the start of a line.
_QUOTE = re.compile(r"^>\s?(.*)$")


#: A YouTube address this view will hold in place. Host first, so nothing else
#: can reach the embed builder at all.
_YT_HOST = re.compile(
    r"^https?://(?:www\.|m\.)?(?:youtube(?:-nocookie)?\.com|youtu\.be)/")
#: A video id: 11 characters of the URL-safe alphabet, in any of the spellings a
#: link arrives in — `watch?v=…`, `youtu.be/…`, `embed/…`.
_YT_VIDEO = re.compile(
    r"(?:[?&]v=|youtu\.be/|/embed/)([A-Za-z0-9_-]{11})(?:[&?#]|$)")
#: A playlist id. Longer and more varied than a video's — `OLAK5uy_…` for an
#: auto-generated album, `PL…` for a hand-made list — but the same alphabet.
_YT_LIST = re.compile(r"[?&]list=([A-Za-z0-9_-]{12,64})(?:[&#]|$)")


def youtube_embed(url: str) -> str | None:
    """The `embed/` path a YouTube URL should be played at, or `None`.

    **Built from ids this function matched, never from the URL as given**, or an authored
    link could frame any page inside the edition. Both ids are of an alphabet that needs
    no escaping. Three shapes:

        j_GLEh8EYYk                     a video
        j_GLEh8EYYk?list=OLAK5uy_…      a video, in its playlist: an album's track
        videoseries?list=OLAK5uy_…      a playlist with no video named
    """
    # `_link_html` passes already-escaped text, where `[?&]list=` would match nothing and
    # the playlist would be lost without an error.
    url = url.strip().replace("&amp;", "&")
    if not _YT_HOST.match(url):
        return None
    v = _YT_VIDEO.search(url)
    lst = _YT_LIST.search(url)
    if v and lst:
        return f"{v.group(1)}?list={lst.group(1)}"
    if v:
        return v.group(1)
    if lst:
        return f"videoseries?list={lst.group(1)}"
    return None


def _lang_link(label: str, code: str, base: str = BASE) -> str:
    """`[form](#lang-ckt)` → the lexicon link `tei_html` writes for a Tier-1 span. Empty
    for a code that names no language; the caller then prints the markdown as written,
    where it can be seen and fixed. One that is not Tier-1 in the book is the two store
    gates' to refuse, since this knows no book."""
    from html import unescape

    from . import langs
    if not langs.is_known(code):
        return ""
    form = unicodedata.normalize("NFD", unescape(label))
    return (f'<a class="tier1 lex" lang="{escape(code)}" '
            f'href="{base}/{addresses.lexicon(form)}" '
            f'data-key="{escape(form)}">{label}</a>')


def _link_html(m: re.Match, base: str = BASE) -> str:
    """`[text](url)` → an anchor, or the literal text where the scheme is not allowed:
    never dropped, so the author sees it.

    A YouTube link opens in the stack as a player card. Its `href` stays the real watch
    URL, so it works without script and in a new tab.
    """
    label, href = m.group(1), m.group(2)
    if href.startswith("#lang-"):
        return _lang_link(label, href[len("#lang-"):], base) or m.group(0)
    if (emb := youtube_embed(href)):
        return (f'<a class="yt" data-embed="{emb}" href="{href}" '
                f'title="play here">{label}</a>')
    if not href.lower().startswith(LINK_SCHEMES):
        return m.group(0)
    return (f'<a class="out" href="{href}" target="_blank" '
            f'rel="noopener noreferrer">{label}</a>')


def inline_html(text: str, store: dict, base: str = BASE,
                cite: Callable[[str], str] | None = None) -> str:
    """One line of authored text: escaped, then the small markup a gloss may use.

    `[[…]]`, `[text](url)`, `**strong**`, `*em*` and `` `code` ``. No block elements: this
    is for a table cell or a caption.

    **Escaped first, then a closed set of rules**, so a store value cannot smuggle markup
    in. `**strong**` before `*em*`, or the em rule would eat the first asterisk of each
    pair. `cite` puts page numbers for the scans the prose cites (`page_names.Citer`).
    """
    out = escape(text)
    if cite is not None:
        out = cite(out)
    out = WIKILINK.sub(lambda m: _entity_link(m.group(1), store, base), out)
    out = _LINK.sub(lambda m: _link_html(m, base), out)
    out = _CODE.sub(r"<code>\1</code>", out)
    out = _STRONG.sub(r"<strong>\1</strong>", out)
    return _EM.sub(r"<em>\1</em>", out)


def _entity_link(ident: str, store: dict, base: str = BASE) -> str:
    rec = store.get(ident)
    return (
        f'<a class="ent{"" if rec else " dangling"}" data-ref="{ident}" '
        f'href="{base}/{addresses.entity(ident)}" title="{escape(ident)}">'
        f'{escape(rec["canonical"] if rec else ident)}</a>'
    )


def gloss_html(text: str, store: dict, base: str = BASE,
               cite: Callable[[str], str] | None = None) -> str:
    """An entity's gloss as HTML: paragraphs, `- ` bullets, `> ` quotations and `###`
    headings, each around `inline_html`, which escapes first.

    `[[class:slug]]` is how one entry names another; `entity check` refuses one that
    resolves to nothing. No markdown library: escaping plus a closed set of rules is what
    keeps a store value from reaching the page as markup.
    """
    out = []
    for para in re.split(r"\n\s*\n", text.strip()):
        if not para.strip():
            continue
        # A block is a list when its *first* line is a bullet, since a paragraph may
        # happen to wrap onto a dash.
        lines = para.split("\n")
        if _BULLET.match(lines[0].strip()):
            items = []
            for line in lines:
                m = _BULLET.match(line.strip())
                if m:
                    items.append(m.group(1))
                elif items:
                    # A continuation line belongs to the item above it.
                    items[-1] += " " + line.strip()
            out.append("<ul>" + "".join(
                f"<li>{inline_html(i, store, base, cite)}</li>" for i in items) + "</ul>")
        elif _QUOTE.match(lines[0].strip()):
            # Decided on the first line, as a list is. A line without the `>` continues
            # the quotation; a bare `>` separates paragraphs inside it.
            paras, cur = [], []
            for line in lines:
                q = _QUOTE.match(line.strip())
                body = (q.group(1) if q else line).strip()
                if q and not body:
                    if cur:
                        paras.append(cur)
                    cur = []
                elif body:
                    cur.append(body)
            if cur:
                paras.append(cur)
            out.append("<blockquote>" + "".join(
                f"<p>{inline_html(' '.join(p), store, base, cite)}</p>"
                for p in paras) + "</blockquote>")
        elif m := _HEADING.match(lines[0].strip()):
            # From `h5`, because the card's title is an `h4`.
            tag = "h5" if len(m.group(1)) == 3 else "h6"
            body = " ".join(x.strip() for x in lines[1:] if x.strip())
            out.append(f"<{tag}>{inline_html(m.group(2), store, base, cite)}</{tag}>")
            if body:
                out.append(f"<p>{inline_html(body, store, base, cite)}</p>")
        else:
            # **Joined into one line before the inline rules run**: their patterns exclude
            # `\n`, so a span that wrapped would not match and its asterisks would be
            # served as text.
            out.append(f"<p>{inline_html(' '.join(
                x.strip() for x in lines if x.strip()), store, base, cite)}</p>")
    return "".join(out)


def link_button(row: str, assets: str = ASSETS) -> str:
    """A `link:` row to a site with a mark of its own, as the mark on a button beside the
    entry's name; `""` for any other row, which is `link_html`'s."""
    kind, _, rest = row.partition(":")
    fmt, label, icon = LINK_KINDS.get(kind, ("", "", ""))
    if not icon:
        return ""
    return (f"<a class='btn mark' href='{escape(fmt.format(rest))}' target='_blank' "
            f"rel='noopener noreferrer' title='{escape(label)}' aria-label='{escape(label)}'>"
            f"<img src='{assets}/site/{icon}.svg' alt=''></a>")


def map_button(ident: str, base: str, assets: str = ASSETS) -> str:
    """The button that puts an entry on the map, beside its name. `map.js`
    answers `a.mapref`; the address is the entry's own, for a page without the script."""
    said = "show on the map"
    return (f"<a class='btn mark mapref' data-ref='{escape(ident)}' "
            f"href='{base}/{escape(addresses.entity(ident))}' title='{said}' "
            f"aria-label='{said}'><img src='{assets}/site/map.svg' alt=''></a>")


def link_html(row: str, assets: str = ASSETS) -> str:
    """One `link:` row as an outbound link in a new tab, with its site's mark where there
    is one. A row of unknown kind is printed as text."""
    kind, _, rest = row.partition(":")
    fmt, label, icon = LINK_KINDS.get(kind, ("", "", ""))
    if not fmt:
        return f"<div class='meta'>{escape(row)}</div>"
    href = fmt.format(rest)
    mark = (
        f"<img class='site' src='{assets}/site/{icon}.svg' alt=''>"
        if icon
        else "<span class='site'>↗</span>"
    )
    return (
        f"<div class='meta'><a class='out' href='{escape(href)}' "
        f"target='_blank' rel='noopener noreferrer'>{mark}"
        f"{escape(label or rest)}</a></div>"
    )


#: Fields the card renders somewhere other than the properties block, and the identity
#: itself. `test_edition.py` asserts that every key `entities.parse` produces is here or in
#: `PROPERTY_FIELDS`, so **no field of the store goes undisplayed**.
SHOWN_ELSEWHERE = {
    "id",
    "class",
    "slug",  # the identity, in the heading and the code
    "canonical",
    "by",
    "review",
    "texts",  # which books have a table of spellings here, for `check`
    "links",
    "image",  # the figure under the heading, `_entity.html`
    "image_source",  # a kept file's anchor and "source" link, under it
    "image_caption",  # and its figcaption
    "aliases",
    "gloss",
    "dir_class",
    "stem",
    "path",  # `load`'s bookkeeping, not the record
}


#: The fields `property_rows` renders.
PROPERTY_FIELDS = ("within", "part_of", "geo", "frame", "authority")


def property_rows(rec: dict, store: dict, root: Path) -> list[dict]:
    """Every remaining field of the record, as typed rows, with the inverses `contains`
    and `location of`.

    **An entity file has no invisible fields**: a wrong value nobody is shown is never
    noticed. **Rows carry a `kind`, not markup**; the template renders each kind and
    escapes everything.
    """
    rows: list[dict] = []

    # Two rows, never merged: `within:` is where the thing is and `part-of:` is what it
    # belongs to.
    for field, label in (("within", "within"), ("part_of", "part of")):
        if rec[field]:
            parent = store.get(rec[field])
            rows.append(
                {
                    "kind": "entity",
                    "label": label,
                    "id": rec[field],
                    "name": parent["canonical"] if parent else rec[field],
                }
            )

    kids = geo.children(store).get(rec["id"], [])
    if kids:
        rows.append(
            {
                "kind": "entities",
                "label": "contains",
                "entries": [{"id": k, "name": store[k]["canonical"]} for k in kids],
            }
        )

    # `geo:` is a union: one row per shape, in the order the file writes them.
    for sid in geo.geo_shapes(rec):
        s = geo.index(root)["shapes"].get(sid, {})
        km2 = s.get("area_km2")
        detail = " · ".join(
            x
            for x in (
                s.get("name", ""),
                f"{int(km2):,} km²" if km2 else "",
                s.get("source", ""),
                # The publisher's own admission, carried to the reader.
                "coarse delineation" if s.get("precision") == "low" else "",
            )
            if x
        )
        rows.append(
            {"kind": "area", "label": "area", "id": sid, "detail": detail}
        )

    for lat, lon in geo.geo_points(rec):
        rows.append(
            {
                "kind": "point",
                "label": "point",
                "lat": f"{lat:.4f}",
                "lon": f"{lon:.4f}",
                "maps": map_links(lat, lon),
            }
        )

    # A `geo:` member may be an entity: a people names its villages. One row for all.
    refs = geo.geo_refs(rec)
    if refs:
        rows.append(
            {
                "kind": "entities",
                "label": "located",
                "entries": [
                    {"id": m, "name": store[m]["canonical"] if m in store else m}
                    for m in refs
                ],
            }
        )

    # And its inverse, for the village's own card.
    located_here = sorted(
        r["id"] for r in store.values() if rec["id"] in geo.geo_refs(r)
    )
    if located_here:
        rows.append(
            {
                "kind": "entities",
                "label": "location of",
                "entries": [
                    {"id": r, "name": store[r]["canonical"]} for r in located_here
                ],
            }
        )

    if rec["frame"]:
        w, s, e, n = rec["frame"]
        rows.append(
            {
                "kind": "plain",
                "label": "frame",
                # Said in words too: the map is *drawn* to these numbers, so looking at
                # it cannot check them.
                "value": f"{w:g}–{e:g}°E, {s:g}–{n:g}°N — the map's view, "
                         f"not a boundary",
            }
        )

    if rec["authority"]:
        rows.extend(_authority_rows(rec["authority"], root))

    return rows


#: Every plain field of an `authorities.json` record, in reading order, and the label the
#: card gives it. `_authority_rows` handles the rest by name; `test_edition.py` checks the
#: live store, so a new field cannot arrive undisplayed.
AUTHORITY_FIELDS = (
    ("author", "author"), ("title", "title"), ("title_en", "title (English)"),
    ("container", "in"), ("in", "in"), ("place", "place"), ("year", "year"),
    ("lang", "language"), ("ref", "listed on"), ("note", "note"),
)

#: The two fields whose value is `{url, provenance}`. The rank is always shown.
AUTHORITY_SOURCED = (("doi", "DOI"), ("url", "copy"))


def _authority_rows(key: str, root: Path) -> list[dict]:
    """The bibliography record this entry *is*, whole, as rows: the no-invisible-fields
    rule reaches a transcluded store too. The parsed fields come first and the `printed`
    blocks last, every one of them, as a work may be set twice (Russian, and Bogoras's
    English)."""
    from . import authorities
    from .apparatus import _authorities

    # Not `authorities.load`: a text that prints no Authorities Quoted (the 1900
    # *Materials*) has no bibliography, and its card carries the key alone. A text that
    # does keep one raises on a key it lacks, unless another book of the workspace, whose
    # entries these are too, lists the work: then the key alone again, since what that list
    # says of it, its page above all, is not this book's.
    works = _authorities(root)
    elsewhere = bool(works) and all(w["key"] != key for w in works) and any(
        w["key"] == key for t in layout.workspace_texts(root) for w in _authorities(t))
    got = authorities.record(works, key) if works and not elsewhere else None
    rows = [{"kind": "authority", "label": "authority", "id": key,
             "title": got.get("title", "") if got else ""}]
    if not got:
        return rows
    if got.get("cited_as"):
        # First, because it is what a footnote prints (`Maydell, I`).
        rows.append({"kind": "plain", "label": "cited as",
                     "value": " · ".join(
                         authorities.siglum_forms(got["cited_as"])
                         or [authorities.siglum_name(got["cited_as"])])})
    for field, label in AUTHORITY_FIELDS:
        v = got.get(field)
        if not v:
            continue
        if field == "author" and got.get("author_printed") == "rule":
            # The list prints the name once over several works, so this attribution is
            # inferred from the layout and says so.
            v = f"{v} — carried down from the entry above, not printed again"
        if field == "year" and got.get("year_printed"):
            # Printed wins: `year` is for sorting, and flattens `1834, 1835, 1836`.
            v = f"{got['year_printed']} — as printed"
        if field == "ref" and got.get("folio"):
            v = f"p. {got['folio']}"
        # `note` is the bibliography's working notebook: `edition serve` shows it and a
        # static site does not.
        rows.append({"kind": "plain", "label": label, "value": str(v),
                     "working": field == "note"})
    for field, label in AUTHORITY_SOURCED:
        v = got.get(field)
        if not v:
            continue
        rows.append({"kind": "sourced", "label": label,
                     "value": v.get("url", ""),
                     "resp": v.get("provenance", "")})
    for b in got.get("printed", []):
        rows.append({"kind": "printed", "label": "printed",
                     "value": b.get("text", ""), "lang": b.get("lang") or "en",
                     "block": b.get("kind") or ""})
    return rows


def strip_markup(html: str) -> str:
    """Rendered page HTML back to plain text, unescaped, for the search index."""
    from html import unescape

    return unescape(re.sub("<[^>]+>", "", html))


def _basis(ent_id: str, store: dict, root: Path) -> dict:
    """What this subject's outline rests on, for the map's caption to say.

    Five kinds, not equally well founded: a shape a source drew, a point a human keyed,
    another entity's extent this one transcludes, a parent's extent inherited, and a box
    computed from what lies beneath. A new kind needs its own sentence in the caption;
    the catch-all there may claim nothing about it.
    """
    rec = store[ent_id]
    shapes = geo.geo_shapes(rec)
    if shapes:
        # The first, where a record names several; `property_rows` lists them all.
        row = geo.index(root)["shapes"].get(shapes[0], {})
        km2 = row.get("area_km2")
        return {
            "kind": "shape",
            "id": shapes[0],
            "name": row.get("name", ""),
            "km2": f"{int(km2):,}" if km2 else "",
            "source": row.get("source", ""),
            "more": len(shapes) - 1,
        }
    points = geo.geo_points(rec)
    if points:
        return {"kind": "point",
                "lat": f"{points[0][0]:.3f}", "lon": f"{points[0][1]:.3f}"}
    refs = geo.geo_refs(rec)
    if refs:
        return {"kind": "transcluded", "id": refs[0],
                "name": store[refs[0]]["canonical"] if refs[0] in store else refs[0],
                "more": len(refs) - 1}
    if rec["class"] == "people" and not geo.children(store).get(ent_id):
        # A people with no language area of its own is shown at its parent's, which bounds
        # it without claiming a boundary. The order is `geo.extent_of`'s.
        up = tree_parent(rec)
        if up:
            return {"kind": "inherited", "id": up,
                    "name": store[up]["canonical"] if up in store else up}
    return {"kind": "framed"}


def atlas_data(root: Path, store: dict | None = None) -> dict:
    """Every fact a map is composed from, per entity, and nothing composed.

    The browser composes the map from a selection (`static/js/geomap.js`). The store's
    rules are applied here and only their answers travel: the walks differ (`ancestors`
    climbs `within:` alone, `children` inverts `tree_parent`), so none may be repeated in
    JavaScript.

    `own` is what a container sizes itself on: real geometry first, a declared `frame:`
    only when there is none (`geo.member_extents`). `points` are `(lon, lat)` with the
    longitude already in the store's window.
    """
    from .entities import ancestors

    store = load(root) if store is None else store
    idx = geo.index(root)
    kids = geo.children(store)
    absent = [geo.absent_row(k, v) for k, v in sorted(idx["absent"].items())]

    def note(rec: dict) -> str:
        head = (rec["canonical"].split() or [""])[0].lower()
        for row in absent:
            hay = f'{row["what"]} {row["sought"]} {row["why"]}'.lower()
            if head and head in hay:
                return row["why"]
        return ""

    def box(b):
        return list(b) if b else None

    out = {}
    for i in sorted(store):
        rec = store[i]
        out[i] = {
            "canonical": rec["canonical"],
            "cls": rec["class"],
            "parent": tree_parent(rec),
            "ancestors": [a for a in ancestors(i, store) if a in store],
            "children": [k for k in kids.get(i, []) if k in store],
            "own": box(geo.extent_of(i, store, root) or rec["frame"]),
            "frame": box(rec["frame"]),
            "shapes": geo.geo_shapes(rec),
            "points": [[geo._shifted(lon, idx), lat]
                       for lat, lon in geo.geo_points(rec)],
            "refs": geo.geo_refs(rec),
            "members": [list(p) for p in geo.member_shapes(i, store)],
            "extents": [[e, list(b)] for e, b in geo.member_extents(i, store, root)],
            "basis": _basis(i, store, root),
            "absent": note(rec),
            # The card's address, under the base: the browser never assembles one from
            # the id (`addresses`).
            "path": addresses.entity(i),
        }
    # The coastline and the lakes, where the store has them: no record names them.
    base = [s for s in ("base:land", "base:lakes") if s in idx["shapes"]]
    # Every shape's address, so `mapdata.js` fetches what the index records rather
    # than a URL it built from the shape's id.
    files = {sid: addresses.shape(row) for sid, row in idx["shapes"].items()
             if row.get("file")}
    # `window` is the box the coastline was cut to: past it the map knows no sea.
    return {"geo_classes": list(GEO_CLASSES), "base": base, "window": idx["window"] or None,
            "entities": out, "files": files}


#: How many children a card lists before they go behind a fold.
KIN_FOLD = 12


def kin_tree(ident: str, store: dict) -> list[dict]:
    """The entry's place in its own class: what holds it, and what it holds.

    Over `kin_parent`, where `part-of:` leads; the map's tree (`geomap.js`) is over
    geography, and the two are deliberately not one (`entities.kin_parent`).

    **A spine, not a subtree**: every ancestor, each holding only the child on the path,
    then the entry, then its direct children and no deeper. What a child holds is given
    as a count. Empty for an entry with neither parent nor children.
    """
    if ident not in store:
        return []
    kids_of = kin_children(store)
    descendants: dict[str, int] = {}

    def below(i: str, seen: frozenset) -> int:
        # Cycle-safe although `check` gates acyclicity: this runs in a page render.
        if i in seen:
            return 0
        if i not in descendants:
            here = frozenset(seen | {i})
            descendants[i] = sum(1 + below(k, here) for k in kids_of.get(i, []))
        return descendants[i]

    def rank(i: str) -> tuple:
        # Unapproved first, as everywhere in the encyclopedia: it is what wants reading.
        rec = store[i]
        return (approved(rec), rec["canonical"], i)

    def node(i: str, selected: bool, children: list[dict]) -> dict:
        rec = store[i]
        return {"id": i, "canonical": rec["canonical"], "cls": rec["class"],
                "approved": approved(rec), "selected": selected,
                "below": below(i, frozenset()), "children": children,
                "folded": [], "summary": ""}

    here = sorted(kids_of.get(ident, []), key=rank)
    kids = [node(k, False, []) for k in here]
    mine = node(ident, True, kids)
    if len(kids) > KIN_FOLD:
        mine["children"], mine["folded"] = [], kids
        mine["summary"] = f"{len(kids)} in it"

    out = mine
    seen = {ident}
    up = kin_parent(store[ident], store)
    while up and up in store and up not in seen:
        seen.add(up)
        out = node(up, False, [out])
        up = kin_parent(store[up], store)
    return [out] if (out is not mine or kids) else []


def _spine(ident: str, store: dict, parent) -> list[str] | None:
    """`ident` and every node above it under `parent`, **top first**. `None` where the
    walk leaves the store or meets itself: neither index page would show it."""
    chain = [ident]
    up = parent(store[ident])
    while up:
        if up not in store or up in chain:
            return None
        chain.append(up)
        up = parent(store[up])
    return chain[::-1]


def entity_trails(ident: str, store: dict, root: Path,
                  base: str = BASE) -> list[dict]:
    """The card's breadcrumbs: one per index page that holds the entry.

    The encyclopedia files a thing by what it *belongs to* and the atlas by where it *is*:
    `people:naukans` is Yupik in one and Naukan in the other.

    **Each trail must follow its page's own rule.** The encyclopedia
    (`edition._encyclopedia`) heads a class and nests under `kin_parent`; the atlas
    (`edition.atlas`) heads the class of a root with no `tree_parent`, nests under
    `geo.children`, and keeps a node only where `geo.located` holds, so the atlas trail
    exists only where every rung is located.

    A step is `{label, href, ref}`: `ref` set makes it an entity link; the last step is
    the entry itself, with no `href`.
    """
    rec = store.get(ident)
    if rec is None:
        return []

    def steps(chain: list[str]) -> list[dict]:
        return [{"label": store[i]["canonical"], "ref": i,
                 "href": "" if i == ident else f"{base}/{addresses.entity(i)}"}
                for i in chain]

    trails = []
    kin = _spine(ident, store, lambda r: kin_parent(r, store))
    if kin is not None:
        cls = rec["class"]
        trails.append({"name": "Encyclopedia", "steps": [
            {"label": "Encyclopedia", "href": f"{base}/entities", "ref": ""},
            {"label": cls, "href": f"{base}/{addresses.entity_class(cls)}",
             "ref": ""},
            *steps(kin)]})
    atlas = _spine(ident, store, tree_parent)
    if atlas is not None and all(geo.located(i, store, root) for i in atlas):
        top = store[atlas[0]]["class"]
        trails.append({"name": "Atlas", "steps": [
            {"label": "Atlas", "href": f"{base}/atlas", "ref": ""},
            {"label": top, "href": f"{base}/atlas#{top}", "ref": ""},
            *steps(atlas)]})
    return trails


def annotation_trail(rec: dict, title: str, base: str = BASE) -> list[dict]:
    """An annotation's one breadcrumb: the index, its class, itself. `title` is the
    class's heading as the index prints it."""
    cls = rec["class"]
    return [{"name": "Annotations", "steps": [
        {"label": "Annotations", "href": f"{base}/annotations", "ref": ""},
        {"label": title, "href": f"{base}/{addresses.annotation_class(cls)}",
         "ref": ""},
        {"label": rec["title"], "href": "", "ref": ""}]}]


def _guarded(root: Path, write, report=None) -> dict:
    """Run a write, then undo and refuse it if the store fails `entity check`: every
    `@ref` in the corpus resolves against it. `write` returns its own undo.

    `report` is called only after the write survives the gate, and says what the act did
    (ratifying a form no page prints is a success that links nothing).
    """
    undo = write()
    rep = check(root)
    if not rep["ok"]:
        undo()
        return {
            "error": "refused — the store would not check out: "
            + "; ".join(rep["errors"][:3])
        }
    return {"ok": True, **(report() if report else {})}


def _ratify(ident: str, root: Path) -> dict:
    """An entry, or a card's account, approved. An account links nothing, so `pages` is
    empty and `said` tells the button so."""
    try:
        split_id(ident)
    except ValueError as e:
        return {"error": str(e)}
    is_card = ident.startswith(f"{DISAMBIG}:")
    if is_card and ident not in cards(root):
        return {"error": f"{ident} has no account written, so nothing to approve"}
    p = path_for(ident, root)
    if not p.exists():
        return {"error": f"no entry at {p}"}
    before = p.read_text(encoding="utf-8")
    after = approve_text(before, root)
    if after == before:
        return {"error": f"{ident} is approved already"}

    def write():
        p.write_text(after, encoding="utf-8")
        return lambda: p.write_text(before, encoding="utf-8")

    def report() -> dict:
        # The same second half as `harness entity approve`, so both leave the corpus in one
        # state. It runs after the gate: a store that fails touches no page.
        from .refresh import refresh_pages

        if is_card:
            return {"pages": [], "said": "account approved"}
        return {"pages": refresh_pages(root, load(root), [ident])}

    return _guarded(root, write, report=report)


#: The widths an annotation's picture is served at: the block's, and the lightbox's.
ANNOTATION_IMAGE_WIDTHS = (800, 1920)
#: The widths an entry's own picture is served at: the card's, and the lightbox's.
ENTITY_IMAGE_WIDTHS = (330, 1920)


def annotation_picture(rec: dict, root: Path, ledger: dict, base: str = BASE) -> dict | None:
    """What the `picture` macro prints for an annotation, or None."""
    if not rec.get("image"):
        return None
    return pictures.at(pictures.resolve(pictures.of(rec), ledger), root,
                       f"{base}/{addresses.annotation(rec['id'])}/image",
                       ANNOTATION_IMAGE_WIDTHS, base)


def annotation_blocks(recs: list[dict], store: dict, root: Path, ledger: dict,
                      base: str = BASE, cite: Callable[[str], str] | None = None) -> list[dict]:
    """Annotation records → what a template prints.

    **The link aliases are expanded before `gloss_html` sees the text**, so
    `[[melodiya-1974]]` arrives as an ordinary `[title](url)` and passes the same
    `LINK_SCHEMES` allowlist as any other link.
    """
    from . import annotations as ann

    out = []
    for rec in recs:
        rows = rec.get("links", [])
        body = {
            "id": rec["id"],
            "class": rec["class"],
            "placement": rec["placement"],
            "title": rec["title"],
            "status": rec["status"],
            "url": f"{base}/{addresses.annotation(rec['id'])}",
            "image": annotation_picture(rec, root, ledger, base),
            "summary_html": gloss_html(
                ann.expand_links(rec["summary"], rows), store, base, cite),
            # `embed` is None unless the row's URL is a YouTube one.
            "links": [r | {"embed": youtube_embed(r["url"])} for r in rows],
            "has_full": bool(rec.get("full", "").strip()),
            # The section ids this annotation is keyed to, for `place_annotations`.
            "toc": [t["value"] for t in rec.get("attaches", ())
                    if t["kind"] == "toc"],
        }
        out.append(body)
    return out


def annotation_full_html(rec: dict, store: dict, base: str = BASE,
                         cite: Callable[[str], str] | None = None) -> str:
    """The long text, by the same route as the summary."""
    from . import annotations as ann
    return gloss_html(ann.expand_links(rec.get("full", ""), rec.get("links", [])),
                      store, base, cite)


#: An element `tei_html.el_milestone` or `milestone_heading` emits: the legacy
#: span carrying the toc id, the empty anchor span, or the block `<h2>`. Exact to
#: its output, for `_FIGURE_OPEN`'s reason below.
_MILESTONE = re.compile(r'<(span|h2) class="milestone[^"]*" id="([^"]+)">')
#: `tei_html._head_link`'s output, exactly, for the same reason.
_HEAD_LINK = re.compile(r'<a class="head-link" href="#[^"]*" '
                        r'aria-label="Link to this section">#</a>')


def section_marks(html: str, frags: dict[str, str],
                  levels: dict[str, int]) -> dict[str, dict]:
    """`{toc id: {start, close, level}}` for every section boundary `html` marks.

    `start` is where the boundary's markup begins: the legacy span, the `head-link` or
    the anchor, whichever comes first. `close` is the end of the element carrying the
    heading's fragment, where the section's own text begins. An id no ToC entry owns is
    not a boundary.
    """
    owner = {f: tid for tid, f in frags.items()} | {tid: tid for tid in levels}
    marks: dict[str, dict] = {}
    for m in _MILESTONE.finditer(html):
        tid = owner.get(m.group(2))
        if tid not in levels:
            continue
        mark = marks.setdefault(tid, {"start": m.start(), "close": None,
                                      "level": levels[tid]})
        mark["start"] = min(mark["start"], m.start())
        if m.group(2) == (frags.get(tid) or tid):
            end = html.find(f"</{m.group(1)}>", m.end())
            if end != -1:
                mark["close"] = end + len(m.group(1)) + 3
    for tid, mark in marks.items():
        link = html.find(f'<a class="head-link" href="#{frags.get(tid) or tid}"')
        if link != -1 and (mark["close"] is None or link < mark["close"]):
            mark["start"] = min(mark["start"], link)
    return {t: m for t, m in marks.items() if m["close"] is not None}


def place_annotations(html: str, notices: list[dict], supplements: list[dict],
                      marks: dict[str, dict], levels: dict[str, int],
                      render, opened=(), keep=()) -> tuple[str, list[dict], list[dict]]:
    """Put each block in the **narrowest** section of this view it is keyed to:
    a notice at that section's top, a supplement at its foot.

    Returns `(html, notices left, supplements left)`; the caller sets what is left above
    and below the whole text. `render` turns a list of blocks into markup.

    **Narrowest is the deepest ToC level among the sections the view shows**: one whose
    boundary `marks` holds, or one in `opened`, which began before the view. Two at one
    depth go to the first in the text. Each block is placed **once**, however many
    sections it is keyed to.

    An `opened` section has no top here, so its notice stays above the text. Its foot can
    be here: the first boundary at its level or above. `keep` is the view's own division
    (a chapter shown whole), which the caller sets itself.

    A section's notice cannot sit above the whole text: the contents panel links to the
    heading, so the reader would land below it and never see it.
    """
    inserts: list[tuple[int, int, int, dict]] = []   # (at, kind, seq, block)
    carry: dict[int, tuple[int, int]] = {}   # at -> the head-link span to move past it
    left: dict[str, list[dict]] = {"top": [], "bottom": []}
    opened = set(opened)

    def foot(level: int, after: int) -> int:
        return min((m["start"] for m in marks.values()
                    if m["start"] >= after and m["level"] <= level), default=len(html))

    for kind, (side, blocks) in enumerate((("top", notices), ("bottom", supplements))):
        for seq, b in enumerate(blocks):
            here = [t for t in dict.fromkeys(b.get("toc") or ())
                    if t not in keep and t in levels and (t in marks or t in opened)]
            if not here:
                left[side].append(b)
                continue
            tid = max(here, key=lambda t: (levels[t],
                                           -(marks[t]["start"] if t in marks else -1)))
            mark = marks.get(tid)
            if side == "top":
                if mark is None:
                    left[side].append(b)
                    continue
                at = mark["close"]
                # **A run-in head's `#` follows the notice down.** The boundary there is an
                # empty anchor span and the head opens the next paragraph, so `close`
                # falls between the link and its words; left in place, the link would
                # hang beside the notice. The anchor stays above, where a contents link
                # lands.
                link = _HEAD_LINK.search(html, mark["start"], at)
                if link and html.endswith("</span>", 0, at):
                    carry[at] = link.span()
            else:
                at = foot(levels[tid], mark["close"] if mark else 0)
            inserts.append((at, kind, seq, b))
    if not inserts:
        return html, left["top"], left["bottom"]
    # Grouped by position: inserting one at a time at one cut would reverse the blocks.
    out, prev = [], 0
    inserts.sort(key=lambda i: (i[0], -i[1], i[2]))
    for at in dict.fromkeys(i[0] for i in inserts):
        ls, le = carry.get(at, (at, at))
        if ls < prev:
            ls = le = at
        out.append(html[prev:ls] + html[le:at])
        out.append(render([i[3] for i in inserts if i[0] == at]))
        out.append(html[ls:le])
        prev = at
    out.append(html[prev:])
    return "".join(out), left["top"], left["bottom"]


#: The two handles `tei_html.el_figure` and `el_figref` leave in the page for the figure
#: join. Exact rather than tolerant: if the renderer changes shape the pattern stops
#: matching and `test_figure_render.py` fails, instead of splicing into other markup.
_FIGURE_OPEN = re.compile(r'<figure class="figure" data-figure="([^"]*)" data-i="(\d+)">')
_FIGREF = re.compile(r'<a class="figref" data-fr="(\d+)" tabindex="0">(.*?)</a>',
                     re.S)


def hang_figures(html: str, head) -> str:
    """Replace each bare `<figure>` opening tag with `head(i, n)`: the document-order index
    and the printed number, both off the tag. A falsy return leaves the tag alone.

    Spliced per request and never baked into `stores.render`'s HTML: that is cached on the
    TEI bytes, and would outlive a correction to `gt/fig/`. Served rather than scripted,
    so a reader without script sees the pictures.
    """
    return _FIGURE_OPEN.sub(
        lambda m: head(int(m.group(2)), m.group(1)) or m.group(0), html)


def link_figrefs(html: str, ref) -> str:
    """Replace each inert `<a class="figref">` with `ref(i, body)`, per request for
    `hang_figures`'s reason. `body` is the renderer's inline HTML for the words the
    reference is set over, passed through untouched. It never holds another anchor, so
    matching to the first `</a>` is right.
    """
    return _FIGREF.sub(
        lambda m: ref(int(m.group(1)), m.group(2)) or m.group(0), html)
