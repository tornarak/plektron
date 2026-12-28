"""Line identity and line crops — the addressable unit for span-level review.

**Order is presentation; `index` is identity.** `page_lines` returns lines in reading
order, while `index` is what `proposal.json` and `decision.json` are keyed by and
`accept` joins on. Anything that renumbers silently mis-maps every adjudicated page.

Three rules keep the join:

  * Empty lines are **kept**, with `text` `""`: dropping one renumbers everything after.
  * Every value is a scalar. The TOON encoder collapses a list of records to a header
    plus rows only while they are flat and share one key set; a single nested dict
    de-tabularizes the whole table. So geometry is `hpos`/`vpos`/`width`/`height`, and
    `baseline`/`points` stay ALTO's space-separated strings.
  * Every record carries **every** key, `None` where it does not apply, for the same
    reason.
"""
from __future__ import annotations

import statistics
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict

from lxml import etree

from . import provenance
from .corrections import CORR_ID_PREFIX
from .figures import RASTER_VERSION, _bbox, _scale_for
from .layout import DEFAULT_DPI, at_dpi, px, stem_for
from .layout import dpi as text_dpi
from .refs import norm_ref, ref_in

if TYPE_CHECKING:
    import numpy as np

# The line record's closed key set; `test_line_record.py` holds a finished record to it.
# The record is assembled in several places: `_alto_records` and `_fold_corrections`,
# then `page_lines` (`zone`, `src`), `mark_figure_overlap` and the ordering (`y_rank`).
LINE_FIELDS = (
    "index", "line_id", "block_id", "zone", "text",
    "hpos", "vpos", "width", "height", "baseline", "points",
    "src",
    "in_figdesc", "in_graphic", "figdesc_straddle",
    "y_rank",
)


class LineRec(TypedDict):
    """One ALTO line as the harness passes it around.

    Every key is required. The geometry may be `None`: ALTO omits `HPOS` on a line the
    segmenter gave no box, so arithmetic on it needs a guard.
    """
    index: int
    line_id: str
    block_id: str | None
    zone: str
    text: str
    hpos: int | None
    vpos: int | None
    width: int | None
    height: int | None
    baseline: str | None
    points: str | None
    src: str
    in_figdesc: str | None
    in_graphic: str | None
    figdesc_straddle: str | None
    y_rank: int

# Padding around a line crop, in raster pixels at 300 dpi.
#
# Do not tighten the vertical pad to stop a neighbouring line bleeding in. The box can
# exclude a U+0323 under a `g` descender (`1-074` line 11, `Ñerg̣eˊrɪk`), and a clipped
# diacritic is invisible, where a clipped neighbour is plainly partial. Bottom exceeds
# top because a below-mark sits further outside the box than an above-mark.
#
# `PAD_X` is wide enough to show the whole of a folio its box cut in half (`1-051`: a
# 21 px box on a ~70 px number). Nothing is beside a line to bleed in, and 56 adds no
# strip to a full measure at 2x or 4x.
PAD_X = 56
PAD_TOP = 10
PAD_BOTTOM = 18

# **`--zoom N` means N display pixels per source pixel, as delivered.**
#
#   window = (ZOOM_CLIENT_W - margins) / zoom    source px per strip
#   sheet  = ZOOM_CLIENT_W exactly, padded       so nothing is fitted on arrival
#
# A client shows about `ZOOM_CLIENT_W` px per image whatever it is sent, so a wider sheet
# would be scaled down on arrival and the stated zoom would be false, by an amount that
# depends on how long the selected lines are.
#
# 2× is the default: it resolves the breve on `1-073`'s `j̆` and the dot under its `g̣`,
# and leaves a list line in one strip. Consecutive strips overlap so that no glyph is
# only ever seen cut. Sheet height is capped against the client's shorter axis.
ZOOM = 2
# Enforced, not advised. A character is ~30 px on a 300 dpi bitonal scan, so past 4x a
# magnifier returns interpolation: a fact about the resampler, not the paper.
ZOOM_MAX = 4
# Two steps, not a range: 1x and 3x answer no question that one of these does not answer
# better, and readers given them hesitated there.
ZOOM_STEPS = (2, 4)
ZOOM_CLIENT_W = 1450
ZOOM_OVERLAP = 60
ZOOM_SHEET_H = 1600


def zoom_window(zoom: int, client_w: int = ZOOM_CLIENT_W) -> int:
    """Source px per strip such that `zoom`× of it fills the client width exactly."""
    from .figures import LABEL_W
    return max(40, (client_w - LABEL_W - 20) // max(1, zoom))

def fill_last_strip(a: int, b: int, full: int, window: int,
                    overlap: int = ZOOM_OVERLAP) -> int:
    """Extend `b` so the span's final strip is a whole window, bounded by `full`.

    `zoom_sheets` widens a span narrower than one window; this fills the tail of a wider
    one. The sheet is padded to `client_w` whatever the strip holds, so the extra text is
    free and saves a second call for the word the boundary cut.

    Only rightward, and only to `full`: extending left would move the region the caller
    named, and past the line is paper that is not this line's.
    """
    step = max(1, window - overlap)
    n = max(1, -(-max(1, b - a - overlap) // step))
    return min(full, a + step * (n - 1) + window)


def zoom_capacity(widths: list[int], heights: list[int] | None = None,
                  overlap: int = ZOOM_OVERLAP,
                  client_w: int = ZOOM_CLIENT_W,
                  sheet_h: int = ZOOM_SHEET_H,
                  footer_h: dict[int, int] | None = None,
                  dpi: int = DEFAULT_DPI) -> list[dict]:
    """What each step costs on *this* page, in strips and in sheets per line.

    `footer_h` is the height each step's sheet gives to the glyph key, which
    comes out of `sheet_h` before a strip is packed, so it comes out here too.

    The measure is the page's own median line width in source pixels: centred headings
    and full-measure prose wrap differently at one scale.

    `full_strips` is what a whole line costs at that step; `point_strips` is what `@P`
    costs. **That is not 1:** `_snap_to_white` extends each edge to whitespace by up to a
    quarter-window, so a point runs to about 1.5 windows and two strips. It must be
    derived as the renderer derives it.
    """
    # The *padded* crop: `line_crops` adds PAD_X either side, and a caller's percentages
    # are shares of what was rendered, not of the ALTO box.
    measure = (int(sorted(widths)[len(widths) // 2]) + 2 * at_dpi(PAD_X, dpi)
               if widths else 0)
    hs = sorted(heights or [])
    line_h = int(hs[len(hs) // 2]) if hs else 0
    out = []
    for z in ZOOM_STEPS:
        window = zoom_window(z, client_w)
        step = max(1, window - overlap)
        full = max(1, -(-max(1, measure - overlap) // step)) if measure else 0
        widened = window + 2 * (window // 4)  # what _snap_to_white can add
        point = max(1, -(-max(1, widened - overlap) // step))
        # The share of a line one point request comes back with, in the unit `@LO-HI`
        # is written in.
        covers = min(100, round(window * 100 / measure)) if measure else 0
        # The padded height again: the bare box overstates capacity threefold.
        strip_h = (line_h + at_dpi(PAD_TOP, dpi) + at_dpi(PAD_BOTTOM, dpi)) * z
        room = max(0, sheet_h - (footer_h or {}).get(z, 0))
        per_sheet = (room // strip_h) // point if line_h and strip_h else 0
        out.append({"zoom": z, "measure_px": measure, "window_px": window,
                    "full_strips": full, "point_strips": point,
                    "covers_pct": covers, "points_per_sheet": per_sheet})
    return out


# No reader in this module has a default store, and none may gain one: it would hand a
# caller a rank it did not ask for. The CLI supplies `mz/ocr`, where the reading pass
# works; readers of the loop's output name `gt/ocr`.


def raster_path(ref: str, root: Path = Path("."), scans: str = "scans") -> Path:
    """One page's raster, or `FileNotFoundError`: from `farms.require` when the whole tree
    was never built, naming the page when only the page is missing."""
    from . import farms
    farms.require(root, scans)
    p = root / scans / f"{stem_for(ref, root)}.png"
    if not p.exists():
        raise FileNotFoundError(f"no raster for {norm_ref(ref)} at {p}")
    return p


def alto_for_lines(ref: str, root: Path, store: str) -> Path:
    """Path to one page's ALTO in the store being read.

    `figures.alto_for` is not this: it is hardwired to `gt/fig/`. Raises only when `store`
    is a registered derived tree that was never built (`farms.require`); the file itself
    may not exist.
    """
    from . import farms
    farms.require(root, store)
    return root / store / f"{stem_for(ref, root)}.xml"


def _line_text(tl) -> str:
    """`String/@CONTENT` joined, NFD. `""` for a line the segmenter left empty.

    `¬` becomes `-`: it is CATMuS's mis-recognition of the printed line-final hyphen, and
    never a character of this corpus.
    """
    parts = [s.get("CONTENT") or "" for s in tl.iter("{*}String")]
    text = " ".join(p for p in parts if p).replace("¬", "-")
    return unicodedata.normalize("NFD", text)


def _baseline_y(r: dict) -> float | None:
    """Where a line's type actually sits: the mean `y` of its ALTO `BASELINE`.

    **Not the polygon**: an oversized box (`1-191`'s note 3, 132 px around ~50 px of type)
    moves its edges and centre but not its baseline. A record with no baseline falls back
    to the box's bottom edge, and is `None` with neither.
    """
    bl = r.get("baseline")
    if bl:
        ys = [float(t) for i, t in enumerate(bl.split()) if i % 2]
        if ys:
            return sum(ys) / len(ys)
    return None if r.get("vpos") is None else r["vpos"] + (r.get("height") or 0)


def _x_disjoint(a: dict, b: dict) -> bool:
    """Do two lines occupy separate horizontal extents? Touching does not overlap.

    A record missing an extent is treated as overlapping everything, so it never joins a
    row: missing geometry licenses no reorder.
    """
    for r in (a, b):
        if r.get("hpos") is None or not r.get("width"):
            return False
    return (min(a["hpos"] + a["width"], b["hpos"] + b["width"])
            - max(a["hpos"], b["hpos"])) <= 0


def _line_pitch(ordered: list[dict]) -> float:
    """The page's printed line pitch, measured from pairs that cannot share a row.

    Lines that overlap horizontally are on different printed lines, so the median gap
    between consecutive such pairs is a line pitch and never a within-row wobble. A median
    over *all* gaps would collapse to that wobble on a two-column table, which is mostly
    within-row pairs.

    Falls back to the median polygon height on a page with no such pair.
    """
    # A line with no vertical position contributes no gap.
    pairs = ((_baseline_y(a), _baseline_y(b))
             for a, b in zip(ordered, ordered[1:], strict=False)
             if not _x_disjoint(a, b))
    gaps = sorted(yb - ya for ya, yb in pairs if ya is not None and yb is not None)
    if gaps:
        return gaps[len(gaps) // 2]
    heights = sorted(r["height"] for r in ordered if r.get("height"))
    return heights[len(heights) // 2] if heights else 0


def reading_order(recs: list[dict]) -> list[dict]:
    """Order line records the way a human reads them: banded rows, left to right.

    A plain `sort(key=(vpos, hpos))` is wrong: baselines wobble a few pixels across a row,
    so on `3-005`'s kinship table it puts a gloss before its headword. Instead **a row is
    a set of lines horizontally disjoint and vertically level**, ordered by `hpos`:

      * **Disjoint.** Lines that overlap in `x` are one above the other, and no vertical
        measurement may put them in a row however close they land. So within a column the
        output is always the printed order.
      * **Level**, within half the page's line pitch (`_line_pitch`) of the band's *first*
        baseline, never the previous line's, so a skewed scan cannot accumulate drift.

    A vertical test alone reorders prose: `2-049`'s two footnotes, 28 px apart, came out
    2 before 1 on a 2 px difference in left edge. **Where the two conflict the table
    loses**: a misaligned table shows against the scan and is corrected in `gt/ocr/` (`reading
    move`), while rearranged prose carries no signal.

    Records with no geometry sort last, in index order.
    """
    out = _banded(recs)
    for rank, r in enumerate(out):
        r["y_rank"] = rank
    return out


def _banded(recs: list[dict]) -> list[dict]:
    """`reading_order`'s banding, without the ranks: the order alone."""
    placed = [r for r in recs if r.get("vpos") is not None]
    unplaced = [r for r in recs if r.get("vpos") is None]
    ordered = sorted(placed, key=_baseline_y)
    tol = _line_pitch(ordered) / 2

    out: list[dict] = []
    band: list[dict] = []
    for r in ordered:
        # A line with no vertical position cannot be shown to start a new band, so it
        # does not close the open one.
        y, y0 = _baseline_y(r), _baseline_y(band[0]) if band else None
        started_new_band = (y is not None and y0 is not None and y - y0 > tol)
        if band and (started_new_band
                     or not all(_x_disjoint(r, b) for b in band)):
            out += sorted(band, key=lambda r: (r["hpos"] if r["hpos"] is not None else 0))
            band = []
        band.append(r)
    out += sorted(band, key=lambda r: (r["hpos"] if r["hpos"] is not None else 0))
    out += sorted(unplaced, key=lambda r: r["index"])
    return out


def is_gt_alto(path: Path) -> bool:
    """Whether `path` is a `gt/ocr/` page (or the temp sibling a write makes
    beside one), whose line order is the file's (`line_order`)."""
    return path.parent.name == "ocr" and path.parent.parent.name == "gt"


def _gt_tree(ref: str, root: Path):
    """The page's `gt/ocr/` tree, or `None` for a page without ground truth."""
    p = Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
    return etree.parse(str(p)) if p.exists() else None


def _ranked(recs: list[dict]) -> list[dict]:
    for rank, r in enumerate(recs):
        r["y_rank"] = rank
    return recs


def stored_order(recs: list[dict]) -> list[dict]:
    """A `gt/` page's order: its lines as the file sets them, never re-sorted.

    A `gt/lines/` correction not yet laid into the file (`src: "corr"`) has no
    place in it, so it takes the one geometry gives: straight after the file line
    `reading_order` puts before it. That is staging, not a store: `reading answer`
    lays it into the file, where it stays.
    """
    staged = [r for r in recs if r["src"] == "corr"]
    if not staged:
        return list(recs)
    after: dict[str | None, list[dict]] = {}
    prev = None
    for r in _banded(recs):
        if r["src"] == "corr":
            after.setdefault(prev, []).append(r)
        else:
            prev = r["line_id"]
    out = list(after.get(None, []))
    for r in recs:
        if r["src"] != "corr":
            out += [r, *after.get(r["line_id"], [])]
    return out


def renumber(recs: list[dict], gt, ref: str, root: Path) -> list[dict]:
    """Give a machine read of a checked page the checked page's indices, by `@ID`.

    `index` keys the page's `decision.json` and `proposal.json`, and on a page with
    ground truth those are keyed to `gt/ocr/`'s order. So an `mz/` read of it —
    `reading witness`'s default witness — numbers each line by its place
    there, and a line the checked page lacks (a caption since moved to `gt/fig/`)
    after every line it holds, where no key names it.
    """
    from . import corrections as corr
    ids = [tl.get("ID") for tl in gt.iter("{*}TextLine")]
    held = set(ids)
    ids += [r["id"] for r in corr.load_lines(ref, root) if r["id"] not in held]
    at = {i: n for n, i in enumerate(ids)}
    extra = len(ids)
    for r in sorted(recs, key=lambda r: r["index"]):
        if r["line_id"] in at:
            r["index"] = at[r["line_id"]]
        else:
            r["index"] = extra
            extra += 1
    return recs


def _alto_records(tree) -> list[dict]:
    """One record per `TextLine`, in file order, `index` its place there."""
    out = []
    for i, tl in enumerate(tree.iter("{*}TextLine")):
        bb = _bbox(tl) or {}
        blk = tl.getparent()
        poly = tl.find("{*}Shape/{*}Polygon")
        out.append({
            "index": i,
            "line_id": tl.get("ID") or f"line-{i}",
            "block_id": (blk.get("ID") if blk is not None else None),
            "zone": "",
            "text": _line_text(tl),
            "hpos": bb.get("HPOS"),
            "vpos": bb.get("VPOS"),
            "width": bb.get("WIDTH"),
            "height": bb.get("HEIGHT"),
            "baseline": tl.get("BASELINE"),
            "points": (poly.get("POINTS") if poly is not None else None),
            "src": "alto",
        })
    return out


# A line this much inside a `GraphicZone-FigDesc` is that caption, not body text.
# Fraction of the *line's* area, so a caption line inside a large zone still scores
# ~1.0 and a body line merely adjacent to one scores ~0.
FIGDESC_INSIDE = 0.85
# Below this, an overlap is zone-edge noise rather than contact: `2-030`'s line 29
# clips its GraphicZone by 0.08 and is wholly a caption line, nothing straddling.
FIGDESC_TOUCH = 0.05


def _overlap_fraction(rec: dict, z: dict) -> float:
    """Share of a line's box lying inside a zone.

    Both axes, always: a y-only test calls `1-151`'s whole left-hand text column "inside"
    the figure beside it.
    """
    if rec.get("hpos") is None or rec.get("vpos") is None:
        return 0.0
    area = (rec.get("width") or 0) * (rec.get("height") or 0)
    if not area:
        return 0.0
    ox = max(0, min(rec["hpos"] + rec["width"], z["hpos"] + z["width"])
             - max(rec["hpos"], z["hpos"]))
    oy = max(0, min(rec["vpos"] + rec["height"], z["vpos"] + z["height"])
             - max(rec["vpos"], z["vpos"]))
    return ox * oy / area


def mark_figure_overlap(recs: list[dict], ref: str, root: Path = Path(".")) -> list[dict]:
    """Tag each line with the figure zone it falls in, if any. Mutates and returns.

      * `in_figdesc` — a **caption**, ≥`FIGDESC_INSIDE` inside a `GraphicZone-FigDesc`.
        The caption's own reading is in `gt/fig/`, so the line is a redundant witness.
      * `in_graphic` — inside a plain `GraphicZone`. **Flagged, never suppressed:**
        `3-006`'s `CONSANGUINITY.` sits wholly inside an oversized zone and is a genuine
        section heading.
      * `figdesc_straddle` — a partial overlap with a caption zone: one `TextLine` running
        from a wrapped caption into body text. Reported for a human, never split here.

    Every record gets all three keys, `None` when they do not apply (see the module
    docstring).
    """
    from .figures import page_zones as _zones
    zs = _zones(ref, root)
    figdesc = [z for z in zs if "FigDesc" in (z["label"] or "")]
    graphic = [z for z in zs if "Graphic" in (z["label"] or "") and z not in figdesc]
    for rec in recs:
        rec["in_figdesc"] = None
        rec["in_graphic"] = None
        rec["figdesc_straddle"] = None
        for z in figdesc:
            f = _overlap_fraction(rec, z)
            if f >= FIGDESC_INSIDE:
                rec["in_figdesc"] = z["id"]
                break
            if f > FIGDESC_TOUCH:
                rec["figdesc_straddle"] = z["id"]
        if rec["in_figdesc"] is None:
            for z in graphic:
                if _overlap_fraction(rec, z) >= FIGDESC_INSIDE:
                    rec["in_graphic"] = z["id"]
                    break
    return recs


def _zones_for(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's zones (`readings.zone_source`), in raster coordinates, `[]` if none.

    Imported inside the function because `zones` imports this module.
    """
    from .readings import zone_source
    from .zones import read_zones
    return read_zones(ref, root, store=zone_source(ref, root)[0])


def _fold_corrections(out: list[dict], root: Path | None, ref: str | None,
                      page, zones: list[dict] | None = None) -> list[dict]:
    """Append this page's `gt/lines/` corrections to the ALTO's own records.

    `corrections.py` owns the *store*; this owns what a page's lines are. `zones` is the
    page's bands if the caller has already read them.

    **Indices are assigned after the ALTO's maximum, never interleaved**, so an existing
    `proposal.json` or `decision.json` still names the lines it named. Ordering puts the
    correction in its place on the page without touching identity.

    The fragment is in **raster** coordinates and the ALTO may not be, so the scale is
    taken per axis from the fragment's own declared page size.
    """
    from . import corrections as corr
    if ref is None or page is None:
        return out
    # A correction already laid into the ALTO is a line of the
    # file now: the fragment is staging, and an id in both is the file's.
    held = {o["line_id"] for o in out}
    recs = [r for r in corr.load_lines(ref, root or Path(".")) if r["id"] not in held]
    if not recs:
        return out

    page_zones = zones if zones is not None else _zones_for(ref, root or Path("."))
    aw, ah = float(page.get("WIDTH") or 0), float(page.get("HEIGHT") or 0)
    # Taken once, since `out` grows in the loop: `accept` refuses a hole in the indices.
    base = len(out)
    for j, r in enumerate(recs):
        rw, rh = r["page_w"] or aw, r["page_h"] or ah
        sx, sy = (rw / aw if aw else 1.0), (rh / ah if ah else 1.0)
        # Containment is asked in raster space, where both the fragment and the
        # zones live; the geometry is scaled into the ALTO's space afterwards.
        band = {"vpos": r["y0"], "height": r["y1"] - r["y0"]}
        x, y = round(r["x0"] / sx), round(r["y0"] / sy)
        w, h = round((r["x1"] - r["x0"]) / sx), round(band["height"] / sy)
        out.append({
            "index": base + j,
            "line_id": r["id"],
            "block_id": f"{r['id']}_block",
            "zone": _line_zone(band, page_zones),
            "text": r["text"],
            "hpos": x, "vpos": y, "width": w, "height": h,
            "baseline": f"{x} {y + h} {x + w} {y + h}",
            "points": f"{x} {y} {x + w} {y} {x + w} {y + h} {x} {y + h}",
        })
    return out


def page_lines(alto_path: Path, root: Path | None = None,
               ref: str | None = None) -> list[dict]:
    """One flat record per line, **reading order**, empties included.

    **A `gt/ocr/` page is read in file order and never re-sorted**: a human has checked it,
    and its order is stored as its text is (`line_order`). An `mz/` page is ordered by
    geometry (`reading_order`), which is a guess.

    `index` is the line's place in the file. An `mz/` read of a page that has ground truth
    takes the `gt/` page's indices by `@ID` (`renumber`), so the review files mean the same
    line whichever store is read; without one it keeps its segmenter's order, and its
    indices then appear out of sequence in reading order.

    **A page's lines are the store's plus `gt/lines/`'s**, and only this decides so. A
    correction is a box a human drew over ink the segmenter left unboxed; until `accept` or
    `reading answer` lays it into the page it is appended after the last index with `src: "corr"`.

    **`ref` and `root` are derived from the path when not given, and the derivation can
    fail quietly**: no figure marks, no zones, no corrections. `accept` compares a page
    against its `.xml.tmp`, whose stem parses as no ref, so pass `ref` on both sides of
    such a comparison or on neither. A `gt/ocr` or `mz/ocr` path derives `<root>/gt` or
    `<root>/mz` as the root, so pass `root` too.

    `line_id` is the ALTO `@ID`, or `line-<n>` where the file omits it.

    `zone` is **derived by containment in the zone store's bands** (`_line_zone`), and
    never read off the ALTO, where a stored copy would go stale on the first re-cut. `""`
    where the page has no zones or the line sits in none.
    """
    tree = etree.parse(str(alto_path))
    out = _alto_records(tree)

    at = root if root is not None else alto_path.parent.parent
    gt = None
    try:
        found = norm_ref(ref) if ref else ref_in(alto_path.stem)
        mark_figure_overlap(out, found, at)
    except ValueError:
        found = None
        for rec in out:
            rec["in_figdesc"] = rec["in_graphic"] = rec["figdesc_straddle"] = None
    if found:
        zones = _zones_for(found, at)
        for rec in out:
            rec["zone"] = _line_zone(rec, zones)
        page = tree.getroot().find(".//{*}Page")
        before = len(out)
        # The machine's page of a checked one lacks the lines a human drew, which
        # laid into `gt/ocr/` since: they are added here as corrections.
        gt = None if is_gt_alto(alto_path) else _gt_tree(found, at)
        if gt is not None:
            held = {r["line_id"] for r in out}
            for r in _alto_records(gt):
                if r["line_id"] not in held and r["line_id"].startswith(CORR_ID_PREFIX):
                    r["zone"] = _line_zone(r, zones)
                    out.append(r)
        _fold_corrections(out, at, found, page, zones)
        for rec in out[before:]:
            rec["src"] = "corr"
            rec["in_figdesc"] = rec["in_graphic"] = rec["figdesc_straddle"] = None
    if is_gt_alto(alto_path):
        return _ranked(stored_order(out))
    out = reading_order(out)
    if found and gt is not None:
        renumber(out, gt, found, at)
    return out


def _line_zone(rec: dict, zones: list[dict]) -> str:
    """The label of the band holding this line's vertical centre, or `""`.

    **y alone; testing x too is a bug**: the zones are fixed-width bands partitioning a
    column vertically, so x says nothing about membership (`generate._assign`). The centre,
    not the top edge: a polygon starts above its ink, so a paragraph's first line can begin
    a few pixels above the cut drawn for it. On abutting bands the first match wins.

    Not `_band_zone`, which is `line_gaps`' rule for *ink*: a marginal mark shares its rows
    with a body zone, and only a two-axis overlap keeps it out.

    Coordinates are compared unscaled: zones and OCR ALTO are both in raster space.
    """
    i = line_band(rec, zones)
    return zones[i]["label"] if i is not None else ""


def line_band(rec: dict, zones: list[dict]) -> int | None:
    """`_line_zone`'s rule, answering with the band's position in `zones`.

    The zone review pass names bands by number, since two bands may share a label.
    """
    v, h = rec.get("vpos"), rec.get("height")
    if v is None or h is None:
        return None
    mid = float(v) + float(h) / 2
    for i, z in enumerate(zones):
        if z["y0"] <= mid <= z["y1"]:
            return i
    return None


def _poly_bounds(points: str) -> tuple[int, int, int, int] | None:
    """Bounding box of a `Shape/Polygon`, as (x0, y0, x1, y1).

    Preferred over `HPOS/VPOS/WIDTH/HEIGHT` when present: kraken's rectangle is not always
    the polygon's bounds, and a wrong one crops a diacritic off the top.
    """
    toks = points.split()
    xs, ys = [], []
    for i, t in enumerate(toks):
        try:
            v = float(t)
        except ValueError:
            return None
        (xs if i % 2 == 0 else ys).append(v)
    if not xs or not ys:
        return None
    return round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))


def printspace_x(page) -> tuple[int, int] | None:
    """(left, right) of the `PrintSpace` in ALTO coordinates. None if absent."""
    ps = page.find("{*}PrintSpace") if page is not None else None
    bb = _bbox(ps) if ps is not None else None
    if not bb or bb.get("HPOS") is None or bb.get("WIDTH") is None:
        return None
    return bb["HPOS"], bb["HPOS"] + bb["WIDTH"]


def line_box(rec: dict, sx: float, sy: float, size: tuple[int, int],
             dpi: int = DEFAULT_DPI) -> tuple | None:
    """Crop box in raster space for one `page_lines` record, padded and clamped.

    **A line polygon can exclude printed text that belongs to the line**, mostly at its
    sides: `1-074` prints the list numbers `5.` and `9.` outside their boxes. `PAD_X` is
    sized to cover that. Widening to the `PrintSpace` instead would make every `@P` a
    percentage of the page rather than of the line.
    """
    src = _poly_bounds(rec["points"]) if rec.get("points") else None
    if src is None:
        if rec.get("hpos") is None or rec.get("width") is None:
            return None
        src = (rec["hpos"], rec["vpos"],
               rec["hpos"] + rec["width"], rec["vpos"] + rec["height"])
    x0, y0, x1, y1 = src
    side = at_dpi(PAD_X, dpi)
    box = (max(0, round(x0 * sx) - side),
           max(0, round(y0 * sy) - at_dpi(PAD_TOP, dpi)),
           min(size[0], round(x1 * sx) + side),
           min(size[1], round(y1 * sy) + at_dpi(PAD_BOTTOM, dpi)))
    return box if box[2] > box[0] and box[3] > box[1] else None


def line_crops(ref: str, root: Path, store: str,
               scans: str = "scans", drawn: list | None = None):
    """Yield `(record, PIL.Image)` per line on one page, cropped from the raster.

    `drawn` takes one `[index, x0, y0, x1, y1]` per crop as it is yielded: its rectangle on
    the raster, which the image log keeps (`calls.log_call`).

    Scaled by `_scale_for`, never assuming the two spaces agree (docs/rasters.md): a
    mis-scaled crop looks like a recognition error. Never rotated: a caption may be set
    vertically, a text line is not.
    """
    from PIL import Image
    ref = norm_ref(ref)
    alto = alto_for_lines(ref, root, store)
    page = etree.parse(str(alto)).find(".//{*}Page")
    img = Image.open(raster_path(ref, root, scans))
    sx, sy = _scale_for(page, img.size)
    annexed = annexed_bands(ref, root)

    for rec in page_lines(alto, root, ref=ref):
        box = line_box(rec, sx, sy, img.size, text_dpi(root))
        if box is None:
            continue
        if int(rec["index"]) in annexed:
            box = _annexed_box(box, annexed[int(rec["index"])], page, sx, sy,
                               img.size)
        if drawn is not None:
            drawn.append([int(rec["index"]), *map(int, box)])
        yield rec, img.crop(box)


def given_crops(ref: str, root: Path, scans: str, boxes: list, drawn: list | None = None):
    """`line_crops` off rectangles in hand, `[index, x0, y0, x1, y1]`, whatever lines the
    page has now."""
    from PIL import Image
    img = Image.open(raster_path(norm_ref(ref), root, scans))
    for n, *box in boxes:
        if drawn is not None:
            drawn.append([n, *box])
        yield {"index": n}, img.crop(tuple(box))


def strip(alto: Path, ref: str, root: Path, first: str, last: str):
    """The page cut from the top of one line to the foot of another, both by `@ID`, as wide
    as the lines between them; None where either is not on it."""
    from PIL import Image
    page = etree.parse(str(alto)).find(".//{*}Page")
    recs = page_lines(alto, root, ref=ref)
    ids = [r.get("line_id") for r in recs]
    if first not in ids or last not in ids:
        return None
    img = Image.open(raster_path(ref, root))
    sx, sy = _scale_for(page, img.size)
    boxes = [b for r in recs[ids.index(first):ids.index(last) + 1]
             if (b := line_box(r, sx, sy, img.size, text_dpi(root)))]
    if not boxes:
        return None
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return img.crop((min(x0), min(y0), max(x1), max(y1)))


def zone_brackets(ref: str, root: Path, store: str) -> list[dict]:
    """The store's zones numbered as `zones bands` numbers them, each with its key."""
    from .zones import MZDIR, ZONEDIR, read_zones
    from .zones_config import load_config, types_by_label
    keys = {k: t.get("key", "?") for k, t in types_by_label(load_config(root)).items()}
    zs = read_zones(ref, root, store=MZDIR if store == "mz" else ZONEDIR)
    return [{"band": i, "key": keys.get(z["label"], "?"), "y0": z["y0"], "y1": z["y1"]}
            for i, z in enumerate(zs, 1)]


def _annexed_box(box: tuple, rulings: list[dict], page, sx: float, sy: float,
                 size: tuple[int, int]) -> tuple:
    """A line's crop widened to hold the ink a human ruled it covers.

    A `covered_by` ruling says the line's box does not hold all its ink (`1-363`'s footnote
    1: 683 px of a 2,980 px line). It records only a vertical span, so the crop widens to
    the print space across that span.
    """
    ps = printspace_x(page)
    x0, x1 = (round(ps[0] * sx), round(ps[1] * sx)) if ps else (0, size[0])
    y0 = min([box[1]] + [round(r["y0"] * sy) for r in rulings])
    y1 = max([box[3]] + [round(r["y1"] * sy) for r in rulings])
    return (max(0, min(box[0], x0)), max(0, y0),
            min(size[0], max(box[2], x1)), min(size[1], y1))


# A band of ink shorter than this is a rule, a speck or a stray descender, not a
# dropped line of type.
#
# Px at 300 dpi of *ink height*, not of a `TextLine` box. The smallest confirmed dropped
# line, `3-005`'s small-caps `AFFINITY.`, is 23 px of ink; the footnote rules this must
# not report are 1-4. A floor of 30 would miss a real line.
MIN_BAND_H = 20
# A row counts as inked when this share of the ink group's width is dark. Low, because a
# line of type is mostly white space between letters.
ROW_INK_FRACTION = 0.005
# Px around an existing `TextLine`'s box treated as already covered. Ascenders and
# descenders overshoot the box, and without the slack every page reports its own lines.
COVER_PAD = 6


def ink_mask(src) -> np.ndarray:
    """The page as a boolean array, True where the paper is dark.

    Takes a path, an open PIL image, or a mask, which it returns unchanged. The PNG decode
    is most of what an ink check costs, so decode once and pass the mask around.
    """
    import numpy as np
    if isinstance(src, np.ndarray):
        return src
    from PIL import Image
    if hasattr(src, "convert"):
        return np.asarray(src.convert("L")) < 128
    with Image.open(src) as im:
        return np.asarray(im.convert("L")) < 128


# How far apart, in px at 300 dpi, two columns of ink can sit and still be one thing.
# Inter-word spaces run ~25, so a text line holds together; `1-037`'s running title ends
# 514 short of its folio, so apparatus separates from text.
COLUMN_GAP = 80


def _runs(mask, gap: int = 0) -> list[tuple[int, int]]:
    """`(start, end)` of each True run in a 1-D mask, bridging gaps of `<= gap`."""
    import numpy as np
    m = np.asarray(mask, dtype=bool)
    if gap:
        idx = np.flatnonzero(m)
        if not len(idx):
            return []
        holes = np.diff(idx)
        for a, d in zip(idx[:-1], holes, strict=True):
            if 1 < d <= gap:
                m[a:a + d] = True
    edges = np.flatnonzero(np.diff(np.concatenate(
        ([0], m.view(np.int8), [0]))))
    return [(int(s), int(e)) for s, e in zip(edges[::2], edges[1::2], strict=True)]


def ink_bands(ink, x0: int, x1: int, covered,
              min_h: int = MIN_BAND_H,
              fraction: float = ROW_INK_FRACTION,
              gap: int = COLUMN_GAP) -> list[dict]:
    """Contiguous bands of ink in the `x0..x1` window that `covered` does not mask.

    Shared by `line_gaps` and `zones.validate_page`, so one threshold has one
    implementation. The defaults are 300-dpi sizes: a caller holding a text passes `min_h`
    and `gap` through `layout.px`.

    `ink` is an `ink_mask` array. `covered` is **either** one entry per image row, true
    where the whole row is accounted for, **or** a full `(h, w)` mask of what the boxes
    cover. Returns `{vpos, height, hpos, width}` in **raster** coordinates, the extent of
    each band's own ink.

    **The two shapes ask different questions.** A row mask finds only text dropped
    *vertically*: a folio beside a running title (`1-037`) or a list number in the margin
    (`1-074`) shares rows with a covered line and is invisible to it.

    **`fraction` is a share of the thing measured, not of the window.** The ink is grouped
    into **columns** first (`COLUMN_GAP`) and each group measured against its own width: a
    bar set at 0.5% of the whole column cuts through the thin middle strokes of a two-digit
    folio 43 px wide, and leaves runs under `MIN_BAND_H`. Pass one window over everything,
    since separate margin strips split a band that straddles the column edge.

    Counts **every other column**: the threshold was calibrated on that sampled count, and
    the 23 px headings on `1-048` and `3-005` sit close to it.
    """
    import numpy as np
    ink = ink_mask(ink)
    h, w = ink.shape
    x0, x1 = max(0, x0), min(w, x1)
    if x1 - x0 <= 0:
        return []
    cov = np.asarray(covered, dtype=bool)
    cov = cov[:h, None] if cov.ndim == 1 else cov[:h, x0:x1]
    band = ink[:, x0:x1] & ~cov

    out = []
    # Row runs on *any* leftover ink; the bar is applied inside the group, never here.
    for r0, r1 in _runs(band.any(axis=1)):
        if r1 - r0 < min_h:
            continue
        sub = band[r0:r1]
        for c0, c1 in _runs(sub.any(axis=0), gap=gap):
            region = sub[:, c0:c1]
            threshold = max(1, int((c1 - c0) * fraction))
            rows = (region[:, ::2].sum(axis=1) * 2 >= threshold)
            for s, e in _runs(rows):
                if e - s < min_h:
                    continue
                nz = np.flatnonzero(region[s:e].any(axis=0))
                if not len(nz):
                    continue
                out.append({"vpos": int(r0 + s), "height": int(e - s),
                            "hpos": x0 + c0 + int(nz[0]),
                            "width": int(nz[-1] - nz[0]) + 1})
    return sorted(out, key=lambda b: (b["vpos"], b["hpos"]))


def annexed_bands(ref: str, root: Path = Path(".")) -> dict[int, list[dict]]:
    """Per line index, the ruled bands a human has said that line's box is short of.

    A `covered_by` ruling is an instruction to look wider at that line, so it must reach
    whoever reads the line and not only `lines gaps`: `1-073`'s line 1 has an 11 px box
    holding `5` where the page prints `51`.
    """
    ref = norm_ref(ref)
    from . import corrections as corr
    out: dict[int, list[dict]] = {}
    for r in corr.load_ink_exempt(root).get(ref, []):
        if r.get("covered_by") is None:
            continue
        out.setdefault(int(r["covered_by"]), []).append(r)
    return out


def covered_faults(ref: str, root: Path, store: str) -> list[dict]:
    """`covered_by` rulings whose named line does not bear them out.

    - **`no_line`** — line N is not in the store.
    - **`empty_line`** — N is there and its `text` is empty, so the reading really is
      missing and the exemption hides it.

    It does not say that N's text is *right*: a line holding `5` where the page prints
    `51` (`1-073`) passes. A `not_type` ruling cannot be checked at all; only the paper is
    a witness to it.
    """
    ref = norm_ref(ref)
    from . import corrections as corr
    regions = [r for r in corr.load_ink_exempt(root).get(ref, [])
               if r.get("covered_by") is not None]
    if not regions:
        return []
    alto = alto_for_lines(ref, root, store)
    if not alto.exists():
        return []          # absent is not wrong
    by_index = {int(r["index"]): r for r in page_lines(alto, root)}
    out = []
    for r in regions:
        idx = int(r["covered_by"])
        line = by_index.get(idx)
        if line is None:
            fault, detail = "no_line", f"store holds {len(by_index)} lines"
        elif not (line.get("text") or "").strip():
            fault, detail = "empty_line", "the named line keys nothing"
        else:
            continue
        out.append({"ref": ref, "y0": r["y0"], "y1": r["y1"],
                    "covered_by": idx, "fault": fault,
                    "note": r.get("note", ""), "detail": detail})
    return out


def line_gaps(ref: str, root: Path, store: str,
              scans: str = "scans") -> list[dict]:
    """Bands of ink on the page that no `TextLine` covers — dropped lines.

    The segmenter drops whole printed lines (docs/decisions.md, "Dropped lines"), and no
    check of the text can see it: the text that is there is correct.

    Measured, never inferred, and report-only. It has false positives by design (running
    heads, folios, figure labels): a band is a place to look, not a verdict.

    **A band a human already ruled carries that ruling**, so no model re-adjudicates it,
    and is **flagged, never suppressed**: dropping it would hide a wrong ruling, and the
    next dropped line there with it.
    """
    from PIL import Image
    ref = norm_ref(ref)
    alto = alto_for_lines(ref, root, store)
    page = etree.parse(str(alto)).find(".//{*}Page")
    img = Image.open(raster_path(ref, root, scans)).convert("L")
    w, h = img.size
    sx, sy = _scale_for(page, img.size)

    # `root` and `ref` both, or the corrections are not found and a line somebody drew
    # reports as missing (see `page_lines`).
    recs = page_lines(alto, root, ref=ref)
    # The measured column, which `zones.uncovered_ink` also bounds itself by, so the two
    # detectors look at one strip of paper. Never the extent of the segmenter's own boxes:
    # that is circular for a detector of boxes the segmenter failed to make. `img` is
    # handed over to save a second decode.
    from .zones import page_windows as _page_windows
    _wins = _page_windows(ref, root, mask=img)
    col0, col1 = min(int(v["x0"]) for v in _wins), max(int(v["x1"]) for v in _wins)
    col0, col1 = max(0, col0), min(w, col1)

    # The search covers the whole PrintSpace, since marginal apparatus is outside the
    # column by definition; `where` below says which side a band is on.
    ps = printspace_x(page)
    p0, p1 = ((max(0, int(ps[0] * sx)), min(w, int(ps[1] * sx))) if ps
              else (0, w))
    p0, p1 = min(p0, col0), max(p1, col1)

    import numpy as np
    # **Boxes, exactly as `lines blot` paints them**, never whole rows: `1-037`'s folio sits
    # in the running title's rows and outside its box, so a row mask would hide it.
    covered = np.zeros((h, w), dtype=bool)
    pad = px(root, COVER_PAD)

    def _cover(box_x, box_y, box_w, box_h):
        top = max(0, int(box_y * sy) - pad)
        bot = min(h, int((box_y + box_h) * sy) + pad)
        left = max(0, int(box_x * sx) - pad)
        right = min(w, int((box_x + box_w) * sx) + pad)
        covered[top:bot, left:right] = True

    for r in recs:
        if r.get("vpos") is None or r.get("height") is None:
            continue
        if r.get("hpos") is None or r.get("width") is None:
            # No horizontal extent, so the line accounts for its whole row band:
            # under-reporting is the safe direction when geometry is missing.
            top = max(0, int(r["vpos"] * sy) - pad)
            bot = min(h, int((r["vpos"] + r["height"]) * sy) + pad)
            covered[top:bot, :] = True
            continue
        _cover(r["hpos"], r["vpos"], r["width"], r["height"])

    # Figures are ink with no TextLine by construction. A page with no figure ALTO has no
    # figure.
    from .figures import page_zones as _zones
    for z in _zones(ref, root):
        _cover(z["hpos"], z["vpos"], z["width"], z["height"])

    bands = ink_bands(ink_mask(img), p0, p1, covered,
                      min_h=px(root, MIN_BAND_H), gap=px(root, COLUMN_GAP))
    for b in bands:
        # A label, never a filter: `margin` is a folio, a list number or a catchword
        # rather than a dropped body line.
        b["where"] = ("margin" if b["hpos"] + b["width"] <= col0
                      or b["hpos"] >= col1 else "column")

    # The zone decides who may rule the band, below. On a page with no zones every band
    # reads out-of-zone; measurement never gates.
    page_zones = _zones_for(ref, root)
    for b in bands:
        b["zone"] = _band_zone(b, page_zones)

    # **Two layers, and authority runs downstream only.** The line layer settles any band,
    # in a zone or not; the zone layer settles only a band outside every zone, since what
    # the *zoning* need not cover must not answer whether a line was dropped. The line
    # layer may not be held to in-zone bands either: `1-034`'s two sit beside a zone, where
    # `zones check --ink`, which masks by row, never offers them.
    from . import corrections as corr
    from .zones import load_ink_exempt as _zone_exempt
    by_layer = {"lines": corr.load_ink_exempt(root).get(ref, []),
                "zones": _zone_exempt(root).get(ref, [])}
    # `reason` says how it was ruled: `covered` (type, keyed by the line `covered_by`
    # names), `untranscribed`, or `not_type`.
    for b in bands:
        excuse, layer = corr.ink_excuse(b, by_layer["lines"]), "lines"
        if excuse is None and not b["zone"]:
            excuse, layer = corr.ink_excuse(b, by_layer["zones"]), "zones"
        b["exempted"] = bool(excuse)
        b["note"] = excuse["note"] if excuse else ""
        b["layer"] = layer if excuse else ""
        covered = excuse.get("covered_by") if excuse else None
        b["reason"] = ("covered" if covered is not None
                       else "untranscribed" if excuse and excuse.get("untranscribed")
                       else "not_type" if excuse else "")
        b["covered_by"] = covered if covered is not None else ""
    return bands


# What tells a band of print from dirt, for `missing_print`: at least this share of the
# page's own median line height and this wide, or wide enough that a flat one is still a
# line whose neighbours' boxes took its top and foot; and off the leaf's edge. Measured
# 2026-12-26 by leaving out every sixth line of the checked pages: 99.6% of 5,005 lines
# seen on *The Chukchee* and 98.9% of 2,624 on the *Materials*, most of what was missed
# there a signature letter (`В.`).
PRINT_HEIGHT = 0.4          # of the median line's height
PRINT_WIDTH = 30            # px at 300 dpi
PRINT_WIDE = 150            # px at 300 dpi, whatever the height
PRINT_EDGE = 36             # px at 300 dpi


def missing_print(ref: str, root: Path, store: str) -> list[dict]:
    """The bands of `line_gaps` that look like print and that nobody has ruled on.

    The judgement a run nobody is watching needs: a line missing from the machine's text
    is missing from the reading made of it too, so the two agree. A page with no line at
    all has every band of its print here."""
    from PIL import Image

    # A page with no scan raises here: with nothing to look at, `[]` would say that
    # nothing is missing.
    with Image.open(raster_path(ref, root)) as img:
        h = img.height
    tall = [r["height"] for r in page_lines(alto_for_lines(ref, root, store), root, ref=ref)
            if r.get("height") and (r["text"] or "").strip()]
    least = PRINT_HEIGHT * statistics.median(tall) if tall else 0
    edge = px(root, PRINT_EDGE)
    return [b for b in line_gaps(ref, root, store)
            if not b["exempted"] and b["where"] == "column"
            and b["vpos"] > edge and b["vpos"] + b["height"] < h - edge
            and (b["width"] >= px(root, PRINT_WIDE)
                 or (b["height"] >= least and b["width"] >= px(root, PRINT_WIDTH)))]


# A band more than half inside a zone is in it. Below that the ink is mostly outside every
# region, which is the zoning's question.
ZONE_INSIDE = 0.5


def _band_zone(band: dict, zones: list[dict]) -> str:
    """The label of the zone this band is in, or `""` for none.

    Largest overlap wins, and it must clear `ZONE_INSIDE`. Both axes: a y-only test hands
    every marginal mark to the body zone sharing its rows.
    """
    best, share = "", 0.0
    for z in zones:
        box = {"hpos": z["x0"], "vpos": z["y0"],
               "width": z["x1"] - z["x0"], "height": z["y1"] - z["y0"]}
        f = _overlap_fraction(band, box)
        if f > share:
            best, share = z["label"], f
    return best if share >= ZONE_INSIDE else ""


def _raster_producer(step: str, label: str, src: Path, inputs: dict,
                     sha: str | None = None) -> provenance.Producer:
    """What a derived raster records about the act that painted or cut it.

    These are the images a `#gt` ratification is performed against, so they say what they
    were made from. Callers name the **store** in `inputs`: a blotted page looks the same
    whether its lines were keyed or predicted.

    `kind` is `rule`: a deterministic paint or cut. So no `sha256` field, which is the
    *model's* hash by `Producer`'s rule; the master's digest travels in `inputs`.

    `sha` is the master's digest where a caller already holds it, so that one page's crops
    do not each hash the raster.
    """
    return provenance.Producer(
        step=step, label=label, kind="rule", version=str(RASTER_VERSION),
        inputs={"source": src.name,
                "source_sha256": provenance.digest(src) if sha is None else sha,
                **inputs})


def write_blot(ref: str, out_dir: Path, root: Path,
               store: str, scans: str = "scans",
               exemptions: bool = True) -> dict:
    """The page with every line box and every figure zone painted out.

    A check on `line_gaps` that measures nothing: what remains is uncovered by
    construction, so no threshold can hide it. For a human to look at; the leftovers are
    not scored, since speckle and printed rules survive on a finished page.

    Boxes are painted, not polygons, which would leave a fringe of stray pixels around
    every line.

    **`exemptions` is on by default**, so that a finished page reads as blank. With it a
    wrong ruling hides ink here too, which is what `--no-exemptions` is for. Both layers
    are painted, **full width**: a ruling is a `y` band with no `x` extent, and
    `corrections.ink_excuse` matches it that way.
    """
    from PIL import Image, ImageDraw

    from .figures import page_zones as _zones
    ref = norm_ref(ref)
    alto = alto_for_lines(ref, root, store)
    page = etree.parse(str(alto)).find(".//{*}Page")
    img = Image.open(raster_path(ref, root, scans)).convert("RGB")
    sx, sy = _scale_for(page, img.size)
    d = ImageDraw.Draw(img)

    n_lines = n_zones = n_exempt = 0
    for rec in page_lines(alto, root):
        if rec.get("hpos") is None or rec.get("vpos") is None:
            continue
        d.rectangle([rec["hpos"] * sx, rec["vpos"] * sy,
                     (rec["hpos"] + rec["width"]) * sx,
                     (rec["vpos"] + rec["height"]) * sy], fill=(255, 214, 214))
        n_lines += 1
    for z in _zones(ref, root):
        d.rectangle([z["hpos"] * sx, z["vpos"] * sy,
                     (z["hpos"] + z["width"]) * sx,
                     (z["vpos"] + z["height"]) * sy], fill=(214, 229, 255))
        n_zones += 1
    if exemptions:
        from . import corrections as corr
        from .zones import load_ink_exempt as _zone_exempt
        w = img.size[0]
        for regions in (corr.load_ink_exempt(root).get(ref, []),
                        _zone_exempt(root).get(ref, [])):
            for r in regions:
                # Rulings are recorded in raster coordinates, like the bands they
                # answer — no `sy` here, unlike the ALTO geometry above.
                d.rectangle([0, r["y0"], w, r["y1"]], fill=(255, 232, 189))
                n_exempt += 1

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{stem_for(ref, root)}.png"
    img.save(path, pnginfo=provenance.png_meta(_raster_producer(
        "harness lines blot" + ("" if exemptions else " --no-exemptions"),
        "line, zone and ruling coverage painted out",
        raster_path(ref, root, scans),
        {"ref": ref, "store": store, "lines": n_lines, "zones": n_zones,
         "exempt": n_exempt, "exemptions": str(exemptions).lower()})))
    return {"ref": ref, "path": str(path), "lines_blotted": n_lines,
            "zones_blotted": n_zones, "exempt_blotted": n_exempt}


#: The share of an embedded image outside every figure box, over which it is the leaf
#: itself and not a picture on it.
WHOLE_LEAF_SHARE = 0.25
#: Where such a leaf's greys are cut to two values. At 128 the hairlines break; at 180 the
#: type has the weight of the masters', and the paper is 227 or lighter on all eight.
INK_SPLIT = 180


def write_fig_blot(ref: str, out_dir: Path, root: Path = Path("."),
                   scans: str = "scans") -> dict:
    """The page with its figures painted out in white — the segmenter's training input.

    White, unlike `write_blot`: the model must see blank paper, not coloured boxes that
    exist nowhere at inference. Figures go because a paragraph wrapping an illustration is
    still one full-measure zone, and the ink would teach otherwise.

    **The declared box is painted and not a pixel more**: `1-283` sets body text hard
    against an inset figure, and a pad would erase it.

    **The photograph rects of `data/pdf_images.json` are painted alongside the human
    boxes.** A rect is the photograph's exact extent, so no rim of halftone survives at a
    box's edge, and what is left is the bitonal master's two values, so the page converts
    to mode `1` and colour depth cannot tell the model which pages have a figure. The human
    boxes remain authoritative: line work and captions have no rect.

    Returns `painted: 0` for a page with nothing to paint; the caller links those instead
    of copying (`zones.blot_all`).
    """
    from PIL import Image, ImageDraw

    from .figures import UNACCOUNTED_PAD, _outside, pdf_images_for
    from .figures import page_zones as _zones
    ref = norm_ref(ref)
    src = root / scans / f"{stem_for(ref, root)}.png"
    zs = _zones(ref, root)
    img = Image.open(src)
    rects = []
    entry = pdf_images_for(ref, root)
    if entry.get("images") and img.mode != "RGB":
        # Rects are in the master's space. A raster of some other size is left to the
        # human boxes alone.
        m = entry.get("master") or {}
        if img.size == (m.get("w"), m.get("h")):
            rects = [im["rect"] for im in entry["images"]]
    # **A rect the boxes do not account for is not a picture's extent.** Eight text leaves
    # of *The Chukchee* (`1-191`) are one embedded image, type and all, and painting that
    # rect would erase the page. The share outside is 0.42 or more on those eight and 0.17
    # or less on every other rect.
    held = [(z["hpos"], z["vpos"], z["hpos"] + z["width"], z["vpos"] + z["height"])
            for z in zs]
    whole = [r for r in rects
             if _outside(r, held, px(root, UNACCOUNTED_PAD)) > WHOLE_LEAF_SHARE]
    rects = [r for r in rects if r not in whole]
    if zs or rects:
        alto = _figure_alto_page(ref, root)
        sx, sy = _scale_for(alto, img.size) if alto is not None else (1.0, 1.0)
        white = 255 if img.mode in ("L", "1") else (255,) * len(img.getbands())
        d = ImageDraw.Draw(img)
        for z in zs:
            d.rectangle([z["hpos"] * sx, z["vpos"] * sy,
                         (z["hpos"] + z["width"]) * sx,
                         (z["vpos"] + z["height"]) * sy], fill=white)
        for r in rects:
            d.rectangle([r[0], r[1], r[2], r[3]], fill=white)
        # What is left of such a leaf is grey type on grey paper, where every other
        # raster in the tree is two values.
        if whole and img.mode == "L":
            img = img.point(lambda v: 255 if v >= INK_SPLIT else 0)
        # Only the master's two values are left, so this is lossless.
        if img.mode == "L" and len(img.getcolors(maxcolors=4) or [0] * 5) <= 2:
            img = img.convert("1")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{stem_for(ref, root)}.png"
    img.save(path, pnginfo=provenance.png_meta(_raster_producer(
        "harness views build w-figs-blotted", "figure boxes and photograph rects painted white",
        src, {"ref": ref, "boxes": len(zs), "rects": len(rects),
              "manifest": "data/pdf_images.json"})))
    img.close()
    return {"ref": ref, "path": str(path), "painted": len(zs) + len(rects)}


def _figure_alto_page(ref: str, root: Path):
    """The `Page` element of this ref's figure ALTO, or None if it has none."""
    from .figures import page_alto as _fig_alto
    p = _fig_alto(ref, root)
    if not p.exists():
        return None
    return etree.parse(str(p)).find(".//{*}Page")


def figure_boxes(ref: str, root: Path, size: tuple[int, int]) -> list[tuple]:
    """This page's `gt/fig/` zones as `(x0, y0, x1, y1)` in raster space.

    Empty for a page with no figure ALTO, which means the page has no figure.
    """
    from .figures import page_zones as _zones
    zs = _zones(ref, root)
    if not zs:
        return []
    alto = _figure_alto_page(ref, root)
    sx, sy = _scale_for(alto, size) if alto is not None else (1.0, 1.0)
    return [(z["hpos"] * sx, z["vpos"] * sy,
             (z["hpos"] + z["width"]) * sx, (z["vpos"] + z["height"]) * sy)
            for z in zs]


# **The whole page, with each line's `index` drawn beside it.** The reading pass's
# first image and, on an English-only page, its only one.
#
# A model sees an image as 28x28 patches (`ceil(w/28) * ceil(h/28)` visual tokens), and
# anything over the per-image ceiling (2576 px long edge, 4784 tokens) is downscaled. So a
# 2550x3525 page arrives at about 0.64x and **cannot be made sharper by sending more
# pixels**. The ladder is this image, then `reading sheets --only` for the lines it leaves in
# doubt, then `reading zoom --only` for the marks those leave in doubt.
#
# The label sits just left of the type, not out at the canvas edge: the gutter is only
# headroom for a line that starts near x=0. The font is serif, since at 0.64x a sans `1`
# is a bare stroke, and is sized for the delivered image, not this one.
NUMBER_GUTTER = 110
NUMBER_FONT = 36
NUMBER_PAD = 26
NUMBER_FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"

# The placard a masked figure carries: mid-grey with near-white lettering, so it is taken
# neither for blank paper nor for artwork. Sized to the box at render time; a box too small
# for the floor keeps the grey alone.
FIG_FILL, FIG_INK = 140, 246
FIG_TITLE, FIG_SUB = "BLOTTED FIGURE", "DO NOT TRANSCRIBE"
FIG_TITLE_MIN, FIG_TITLE_MAX = 16, 220
FIG_SUB_RATIO = 0.55

# The right-hand gutter `--zones` adds: two bracket columns and a `12 c` label.
ZONE_GUTTER = 230


def _numbered_producer(ref: str, root: Path, store: str, scans: str,
                       lines: int, bands: int,
                       dropped: int, zone_store: str = "") -> provenance.Producer:
    """`write_numbered_page`'s producer, built at either of its two exits.

    The early exit is a page whose ALTO has no drawable line. `--zones` is in the step,
    since it changes what the image shows.
    """
    step = "harness lines numbered" + (f" --zones {zone_store}" if zone_store else "")
    inputs = {"ref": ref, "store": store, "lines": lines, "bands": bands,
              "in_figures": dropped}
    if zone_store:
        inputs["zones"] = zone_store
    return _raster_producer(
        step, "line indices drawn in a gutter, figures voided", raster_path(ref, root, scans),
        inputs)


def write_numbered_page(ref: str, out_path: Path, root: Path,
                        store: str, scans: str = "scans",
                        gutter: int = NUMBER_GUTTER,
                        font_size: int = NUMBER_FONT,
                        zones: list[dict] | None = None,
                        zone_store: str = "",
                        drawn: list | None = None, given: list | None = None) -> dict:
    """The page raster with every line's ALTO `index` drawn in a left gutter.

    The label is the `page_lines` **index**, which `reading sheets`, `reading zoom --only`,
    `proposal.json` and `accept` all join on, never a position in reading order. So the
    numbers may legitimately not be consecutive down the page (docs/segmentation.md).

    **The page is banded**, a horizontal rule between neighbours and the number inside its
    own band, so a label's extent says which line it belongs to.

    Where two lines share a band (a two-column setting: `1-101`, `3-005`) each gets its
    own label, and a divider goes **where the columns part on the paper**.

    `given` is an earlier call's `drawn`, numbered in place of the lines the page has now.
    """
    from PIL import Image, ImageDraw, ImageFont
    ref = norm_ref(ref)
    alto = alto_for_lines(ref, root, store)
    page = etree.parse(str(alto)).find(".//{*}Page")
    src = Image.open(raster_path(ref, root, scans)).convert("L")
    sx, sy = _scale_for(page, src.size)

    right = ZONE_GUTTER if zones else 0
    canvas = Image.new("L", (src.width + gutter + right, src.height), 255)
    canvas.paste(src, (gutter, 0))
    page_right = gutter + src.width
    size = src.size
    src.close()
    draw = ImageDraw.Draw(canvas)

    # Figures are painted out: the segmenter raises baselines in their artwork that a reader
    # would have to ignore. The declared box and not a pixel more, since body text sits
    # hard against an inset figure on `1-283`. A placard says what was there, since a blank
    # void reads as missing text.
    fonts: dict[int, object] = {}

    def at(size: int):
        if size not in fonts:
            try:
                fonts[size] = ImageFont.truetype(NUMBER_FONT_PATH, size)
            except OSError:
                fonts[size] = ImageFont.load_default()
        return fonts[size]

    figs = [(x0 + gutter, y0, x1 + gutter, y1)
            for x0, y0, x1, y1 in figure_boxes(ref, root, size)]
    for box in figs:
        draw.rectangle(box, fill=FIG_FILL)
        # `figure_boxes` scales into raster space and returns floats; `range`
        # below needs integers.
        bw, bh = int(box[2] - box[0]), int(box[3] - box[1])
        # Largest type that fits both lines inside the box. It must never overflow onto
        # the body text beside an inset figure.
        for ts in range(min(FIG_TITLE_MAX, bh // 3), FIG_TITLE_MIN - 1, -4):
            ss = max(FIG_TITLE_MIN, int(ts * FIG_SUB_RATIO))
            tf, sf = at(ts), at(ss)
            tw = draw.textlength(FIG_TITLE, font=tf)
            sw = draw.textlength(FIG_SUB, font=sf)
            gap = ts // 5
            if max(tw, sw) > bw - 24 or ts + gap + ss > bh - 16:
                continue
            y = (box[1] + box[3]) / 2 - (ts + gap + ss) / 2
            draw.text((box[0] + (bw - tw) / 2, y), FIG_TITLE, fill=FIG_INK,
                      font=tf)
            draw.text((box[0] + (bw - sw) / 2, y + ts + gap), FIG_SUB,
                      fill=FIG_INK, font=sf)
            break

    # The zones go in a gutter of their own, on the right. Each band is a bracket over its
    # extent, labelled with its number and its type's editor key; consecutive brackets
    # alternate between two x positions, so abutting bands read as two. Zones are in
    # raster space, so no scale applies.
    for k, z in enumerate(zones or []):
        bx = page_right + (24 if k % 2 == 0 else 52)
        y0, y1 = z["y0"] + 3, z["y1"] - 3
        draw.line([(bx, y0), (bx, y1)], fill=0, width=5)
        draw.line([(bx - 14, y0), (bx, y0)], fill=0, width=5)
        draw.line([(bx - 14, y1), (bx, y1)], fill=0, width=5)
        label = f"{z['band']} {z['key']}"
        zs = int(font_size * 1.5)
        f = at(zs)
        draw.text((page_right + 74, (z["y0"] + z["y1"]) / 2 - zs * 0.68),
                  label, fill=0, font=f)

    rows, dropped = [], 0
    if given is not None:
        sx = sy = 1.0
    for rec in page_lines(alto, root) if given is None else (
            {"index": n, "hpos": x0, "vpos": y0, "width": x1 - x0, "height": y1 - y0}
            for n, x0, y0, x1, y1 in given):
        if rec.get("vpos") is None or rec.get("height") is None:
            continue
        top, h = rec["vpos"] * sy, rec["height"] * sy
        x0 = (rec["hpos"] or 0) * sx if rec.get("hpos") is not None else 0.0
        x1 = x0 + (rec["width"] or 0) * sx if rec.get("width") is not None else x0
        x0, x1 = gutter + x0, gutter + x1
        # A line whose centre is inside a figure box was erased, so it gets no number
        # here. The centre, not any overlap: a line that merely abuts a figure keeps
        # its number.
        if any(a <= (x0 + x1) / 2 <= c and b <= top + h / 2 <= d
               for a, b, c, d in figs):
            dropped += 1
            continue
        rows.append((top, top + h, x0, x1, rec["index"]))
        if drawn is not None:
            drawn.append([int(rec["index"]), round(x0 - gutter), round(top),
                          round(x1 - gutter), round(top + h)])
    rows.sort(key=lambda r: (r[0] + r[1], r[2]))
    if not rows:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path, pnginfo=provenance.png_meta(_numbered_producer(
            ref, root, store, scans, 0, 0, dropped, zone_store)))
        return {"ref": ref, "path": str(out_path), "lines": 0, "bands": 0,
                "in_figures": dropped, "size": f"{canvas.width}x{canvas.height}"}

    # Two lines share a band only when set side by side. The test is a *share* of the line's
    # height, not any overlap: consecutive lines of prose overlap by a few px, since box
    # bounds follow ascenders and descenders.
    BAND_OVERLAP = 0.6
    bands: list[list[tuple]] = []
    for row in rows:
        if bands:
            top = min(r[0] for r in bands[-1])
            bottom = max(r[1] for r in bands[-1])
            share = min(bottom, row[1]) - max(top, row[0])
            if share >= BAND_OVERLAP * min(bottom - top, row[1] - row[0]):
                bands[-1].append(row)
                continue
        bands.append([row])

    # The drawn bands partition the page's height, each boundary the midpoint between
    # neighbouring line centres, so no label sits between two lines.
    mids = [(min(r[0] for r in b) + max(r[1] for r in b)) / 2 for b in bands]
    edges = [0.0]
    edges += [(mids[i] + mids[i + 1]) / 2 for i in range(len(mids) - 1)]
    edges.append(float(canvas.height))

    # The number column sits just left of the body's own left edge: the mean left edge of
    # the lines, less those far from the median (centred headings, indents). The cut is
    # the median absolute deviation, floored for a page whose lines all start at one x.
    lefts = sorted(r[2] for r in rows)
    med = lefts[len(lefts) // 2]
    devs = sorted(abs(x - med) for x in lefts)
    mad = devs[len(devs) // 2]
    kept = [x for x in lefts if abs(x - med) <= max(40.0, 3 * mad)]
    anchor = sum(kept) / len(kept)

    n = 0
    for i, band in enumerate(bands):
        top, bottom = edges[i], edges[i + 1]
        cols = sorted(band, key=lambda r: r[2])
        # A band's first number joins the measured column; the second and later sit
        # against their own line.
        for k, (r_top, r_bottom, x0, _, index) in enumerate(cols):
            label, sz = str(index), font_size
            if k == 0:
                # Never right of this line's own start, or the number prints over its
                # first letter.
                left, at_x = 0.0, min(anchor, x0)
            else:
                left, at_x = cols[k - 1][3], x0
            avail = at_x - left - NUMBER_PAD
            while sz > 14 and draw.textlength(label, font=at(sz)) > avail:
                sz -= 4
            f = at(sz)
            w = draw.textlength(label, font=f)
            draw.text((max(2.0, at_x - NUMBER_PAD - w),
                       (r_top + r_bottom) / 2 - sz * 0.68), label, fill=0, font=f)
            n += 1
        # The rule crosses the whole page, so the band encloses its line. Light and thin,
        # so that a descender it clips stays legible.
        if i:
            draw.line([(0, top), (page_right, top)], fill=185, width=2)
        # The divider's extent is the lines' own, not the band's: the first and last bands
        # run to the canvas edges.
        d_top = min(r[0] for r in cols) - NUMBER_PAD
        d_bottom = max(r[1] for r in cols) + NUMBER_PAD
        for k in range(1, len(cols)):
            xd = (cols[k - 1][3] + cols[k][2]) / 2
            draw.line([(xd, d_top), (xd, d_bottom)], fill=170, width=2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, pnginfo=provenance.png_meta(_numbered_producer(
        ref, root, store, scans, n, len(bands), dropped, zone_store)))
    return {"ref": ref, "path": str(out_path), "lines": n, "bands": len(bands),
            "in_figures": dropped, "size": f"{canvas.width}x{canvas.height}"}


# **Sized so a full sheet is never resampled on delivery** (the 4784-token ceiling above):
# a full-measure sheet is ~1900 px wide, 68 patches, so the height budget is
# `4784 / 68 = 70` patches, 1960 px.
LINE_SHEET_H = 1960


def write_line_sheets(ref: str, out_dir: Path, root: Path,
                      store: str, scans: str = "scans",
                      per_sheet: int = 8,
                      sheet_h: int | None = LINE_SHEET_H,
                      only: set[int] | None = None,
                      drawn: list | None = None, given: list | None = None) -> list[dict]:
    """Compose the page's line crops into labelled contact sheets, in `out_dir` itself.

    `out_dir` is the destination itself (`paths.sheets_dir(ref)`), as in `write_line_zoom`
    and `write_line_crops`. The label in the margin is the `page_lines` index.

    **Nothing is downscaled.** The sheet is sized to the widest crop on the page, not to
    `figures.SHEET_W`, which would resample every full-measure line where the question is
    whether a dot sits below a `g`.

    `sheet_h` packs by total height; `per_sheet` is an upper bound on the count.

    `only` restricts the sheets to named line indices. One that is not on the page raises,
    as in `write_line_zoom`: a dropped selection is a line reported as looked at that was
    never rendered. `given` is an earlier call's `drawn`, shown in place of `only`.
    """
    from .figures import LABEL_W, _sheet_producer, compose_sheets
    items, seen, boxes = [], [], []
    if given is not None:
        only = None
    for rec, crop in (line_crops(ref, root, store, scans, boxes) if given is None else
                      given_crops(ref, root, scans, given, boxes)):
        if only is not None and rec["index"] not in only:
            continue
        if drawn is not None:
            drawn.append(boxes[-1])
        seen.append(rec["index"])
        items.append((str(rec["index"]), crop))
    if only:
        for missing in sorted(set(only) - set(seen)):
            raise ValueError(f"{norm_ref(ref)}: line {missing} is not on the page "
                             "(or has no usable geometry)")
    if not items:
        return []
    width = max(im.width for _, im in items) + LABEL_W + 20
    sheets, index = compose_sheets(items, out_dir,
                                  per_sheet=per_sheet,
                                  name_for=sheet_namer("lines"),
                                  sheet_w=width, max_h=sheet_h,
                                  producer=_sheet_producer(
                                      "harness reading sheets",
                                      "line crops tiled for reading",
                                      {"ref": norm_ref(ref), "store": store,
                                       "scans": scans}))
    # `lines` is a joined string, not a list: see the module docstring on scalars.
    return [{"sheet": str(out_dir / e["sheet"]),
             "lines": " ".join(e["items"])} for e in index]


def compact_runs(xs) -> str:
    """`{11,12,13,15}` -> `"11-13_15"`. Canonical over the set, not its spelling."""
    xs, parts, i = sorted(set(xs)), [], 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
            j += 1
        parts.append(str(xs[i]) if i == j else f"{xs[i]}-{xs[j]}")
        i = j + 1
    return "_".join(parts)


def sheet_namer(base: str, smooth: bool = False, limit: int = 44):
    """A `compose_sheets` namer: each sheet named for the lines it actually holds.

    **Two renderings that differ must not write the same filename, and two that agree
    must.** Sequential numbering breaks both: a second `--only` selection replaces the
    first's images while the first call's returned index still describes them.

    The base carries the zoom level and `smooth`. Finer overrides (`--window`,
    `--overlap`, `--client-w`, `--height`) are not encoded, so they do reuse names.
    """
    head = base + ("s" if smooth else "")

    def name(labels) -> str:
        # A contact-sheet label is the bare index; a zoom label is `index.strip`,
        # optionally `:LO-HI` for a partial line. Two spans of one line are two pictures.
        whole, spanned = set(), {}
        for lab in labels:
            head_, _, span = str(lab).partition(":")
            i = int(head_.split(".")[0])
            if span:
                spanned.setdefault((i, span), None)
            else:
                whole.add(i)
        parts = [compact_runs(whole)] if whole else []
        parts += [f"{i}p{span}" for i, span in spanned]
        slug = "_".join(p for p in parts if p)
        if len(slug) > limit:
            import hashlib
            slug = "n" + hashlib.sha256(slug.encode()).hexdigest()[:8]
        return f"{head}-{slug}"

    return name


FULL_SPAN = (0, 100)


def _snap_to_white(crop, a: int, b: int, budget: int) -> tuple[int, int]:
    """Widen `[a, b)` outward to the nearest blank pixel column, within `budget`.

    Each side is bounded independently; where no gap lies within `budget`, the edge stays
    where the caller put it.
    """
    import numpy as np
    ink = (np.asarray(crop.convert("L")) < 128).any(axis=0)
    n = len(ink)
    a, b = max(0, min(a, n)), max(0, min(b, n))

    lo = a
    for i in range(a, max(0, a - budget) - 1, -1):
        if i == 0 or not ink[i]:
            lo = i
            break
    hi = b
    for i in range(b, min(n, b + budget) + 1):
        if i == n or not ink[i - 1]:
            hi = i
            break
    return lo, max(lo + 1, hi)


def _crop_to_span(img, asked: tuple[int, int], window: int, overlap: int):
    """One line image narrowed to one requested place. Returns `(crop, lo, hi, a)`,
    `a` the px of the line image it starts at.

    A percentage is a share of *this line's* crop, not of the measure.

    A span narrower than one strip is widened to fill it: the sheet is padded to the
    client width regardless, so the extra text is free.

    The returned `lo`/`hi` are the span **rendered**, not the one asked for: two requests
    that widen onto the same region are one picture and must share a filename.
    """
    lo, hi = asked
    if (lo, hi) == FULL_SPAN:
        return img, lo, hi, 0
    full = img.width
    a = int(full * lo / 100)
    b = max(a + 1, int(full * hi / 100))
    if b - a < window:
        mid = (a + b) // 2
        a, b = mid - window // 2, mid - window // 2 + window
        # At an edge, slide rather than shrink.
        if a < 0:
            a, b = 0, min(full, window)
        elif b > full:
            a, b = max(0, full - window), full
    a, b = max(0, a), min(full, b)
    # Then out to white, so no glyph is cut. `zoom_capacity` counts on this budget.
    a, b = _snap_to_white(img, a, b, budget=window // 4)
    b = fill_last_strip(a, b, full, window, overlap)
    return (img.crop((a, 0, b, img.height)),
            round(max(0, a) * 100 / full), round(min(full, b) * 100 / full), a)


def parse_spans(spec: str) -> dict[int, list[tuple[int, int]]]:
    """`"7,20@0-25,22-26"` -> `{7: [(0,100)], 20: [(0,25)], 22..26: [(0,100)]}`.

    `@LO-HI` is a range in percent of the line's width, and `@P` a point, which is
    returned as `(P, P)`.

    Raises on a token it cannot parse: a dropped one is a line reported as read that was
    never rendered.

    One line may carry several places (`1@0,1@100`); they render as several crops and are
    never merged into their hull. Duplicates collapse.
    """
    out: dict[int, list[tuple[int, int]]] = {}
    for tok in spec.replace(" ", "").split(","):
        if not tok:
            continue
        body, at, span = tok.partition("@")
        lo, hi = FULL_SPAN
        if at:
            a, dash, b = span.partition("-")
            if not dash and not b:
                # A point: `_crop_to_span` centres one window on it.
                lo = hi = int(a)
                if not 0 <= lo <= 100:
                    raise ValueError(f"point {span!r} must satisfy 0 <= P <= 100")
            elif not dash or not b:
                raise ValueError(f"span {span!r} needs LO-HI percentages or a "
                                 f"single point, e.g. {body}@0-25 or {body}@60")
            else:
                lo, hi = int(a), int(b)
                if not 0 <= lo < hi <= 100:
                    raise ValueError(f"span {span!r} must satisfy 0 <= LO < HI <= 100")
        if "-" in body.lstrip("-"):
            x, y = body.split("-", 1)
            first, last = int(x), int(y)
            if last < first:
                raise ValueError(f"range {body!r} runs backwards")
            idxs = range(first, last + 1)
        else:
            idxs = [int(body)]
        for i in idxs:
            at_line = out.setdefault(i, [])
            if (lo, hi) not in at_line:
                at_line.append((lo, hi))
    if not out:
        raise ValueError("empty line selection")
    # A whole-line request absorbs the places on that line.
    return {i: ([FULL_SPAN] if FULL_SPAN in s else s) for i, s in out.items()}


def parse_selection(spec: str) -> set[int]:
    """`"7,20,22-26"` -> `{7, 20, 22, 23, 24, 25, 26}`. Raises on anything else.

    The line set of `parse_spans`, for callers that render whole lines.
    """
    return set(parse_spans(spec))


def write_line_zoom(ref: str, out_dir: Path,
                    only: set[int] | dict[int, tuple[int, int]] | None = None,
                    zoom: int = ZOOM, window: int | None = None,
                    overlap: int = ZOOM_OVERLAP, sheet_h: int = ZOOM_SHEET_H,
                    client_w: int = ZOOM_CLIENT_W, *,
                    root: Path, store: str,
                    scans: str = "scans",
                    smooth: bool = False, footer=None,
                    drawn: list | None = None, given: list | None = None) -> list[dict]:
    """Magnified lines, sliced into overlapping strips and packed into few sheets.

    `footer` is hung under every sheet within `sheet_h` — the glyph key, which
    the caller renders at this `zoom` (`glyph_key.footer`). `drawn` takes one
    `[index, x0, y0, x1, y1]` per place, its rectangle on the raster; `given` is such a list
    from an earlier call, shown in place of `only`.

    Strips from every selected line share the sheets, packed to `sheet_h`: a reader pays
    per image, so select every line in **one** call.

    `only` is a set of whole lines, or `parse_spans`' places per line. An index that is
    not on the page raises.

    **Nearest-neighbour, not Lanczos.** The scan is bitonal, so interpolation makes a grey
    the page does not contain, which looks like a mark faintly there. `smooth` is for
    comparing letterforms only, never for whether a mark is present.
    """
    from PIL import Image

    from .figures import _sheet_producer, compose_sheets
    window = window or zoom_window(zoom, client_w)
    step = max(1, window - overlap)
    resample = (Image.Resampling.LANCZOS if smooth
                else Image.Resampling.NEAREST)
    if given is not None:
        only = None
    spans = only if isinstance(only, dict) else None
    strips, seen, boxes = [], [], []
    for rec, line_img in (line_crops(ref, root, store, scans, boxes) if given is None else
                          given_crops(ref, root, scans, given, boxes)):
        if only is not None and rec["index"] not in only:
            continue
        seen.append(rec["index"])
        places = spans.get(rec["index"], [FULL_SPAN]) if spans else [FULL_SPAN]
        for asked in places:
            crop, lo, hi, at = _crop_to_span(line_img, asked, window, overlap)
            if drawn is not None:
                n, x0, y0, _, y1 = boxes[-1]
                drawn.append([n, x0 + at, y0, x0 + at + crop.width, y1])
            for k, x in enumerate(range(0, max(1, crop.width - overlap), step)):
                s = crop.crop((x, 0, min(crop.width, x + window), crop.height))
                # The label is line index and strip position within that line. The span
                # rides after a colon: `compose_sheets` draws only what precedes one,
                # and `sheet_namer` puts the rest in the filename.
                tag = "" if (lo, hi) == FULL_SPAN else f":{lo}-{hi}"
                strips.append((f"{rec['index']}.{k}{tag}",
                               s.resize((s.width * zoom, s.height * zoom), resample)))
    if only:
        for missing in sorted(set(only) - set(seen)):
            raise ValueError(f"{norm_ref(ref)}: line {missing} is not on the page "
                             "(or has no usable geometry)")
    if not strips:
        return []
    # `client_w`, not the widest strip: see the note at `ZOOM`.
    sheets, index = compose_sheets(strips, out_dir, per_sheet=len(strips),
                                  sheet_w=client_w, max_h=sheet_h, footer=footer,
                                  name_for=sheet_namer(f"zoom{zoom}", smooth),
                                  producer=_sheet_producer(
                                      "harness reading zoom",
                                      "line crops magnified in strips",
                                      {"ref": norm_ref(ref), "store": store,
                                       "scans": scans, "zoom": zoom,
                                       "smooth": str(smooth).lower()}))
    return [{"sheet": str(out_dir / e["sheet"]), "zoom": zoom,
             "strips": " ".join(e["items"])} for e in index]


def write_line_crops(ref: str, out_dir: Path, root: Path,
                     store: str, scans: str = "scans") -> list[dict]:
    """Crop every line to `out_dir/<y_rank>-<index>-<line_id>.png`. Returns the records.

    Filenames lead with the zero-padded **reading position**, so a directory listing is in
    reading order; `index` follows, since every other artefact is keyed by it.

    **A crop newer than all its inputs is left alone**: re-saving gives it a new mtime and
    `ETag`, and the review page's images would never cache.
    """
    ref = norm_ref(ref)
    out_dir.mkdir(parents=True, exist_ok=True)
    raster = raster_path(ref, root, scans)
    # The line rulings are an input too: a `covered_by` ruling widens its line's crop
    # (`_annexed_box`) without changing its name.
    from . import corrections as corr
    rulings = corr.lines_dir(root) / corr.INK_EXEMPT_JSON
    src = max((p.stat().st_mtime for p in
               (alto_for_lines(ref, root, store), raster, rulings)
               if p.exists()), default=0.0)
    sha = provenance.digest(raster) if raster.exists() else ""
    out = []
    for rec, crop in line_crops(ref, root, store, scans):
        path = out_dir / f"{rec['y_rank']:03d}-{rec['index']:03d}-{rec['line_id']}.png"
        if not (path.exists() and path.stat().st_mtime >= src):
            crop.save(path, pnginfo=provenance.png_meta(_raster_producer(
                "harness lines crops", "one line's box cut from the page", raster,
                {"ref": ref, "store": store, "index": rec["index"],
                 "y_rank": rec["y_rank"], "line_id": rec["line_id"]}, sha=sha)))
        out.append({**rec, "crop": str(path)})
    return out
