"""The line-correction editor: `harness ocr edit`.

For the lines a segmenter dropped *inside* a page's zones. A human says *there is a line
here*, and gives it a box, or *that ink is not a line* (a printed rule, a smudge).

**It draws and never keys.** A recovered line's text is adjudicated in `ocr review` like
any other's and written by `restore`: no reading may originate here.

**A box in no zone is refused**: ink no region covers is a defect in the *zoning*, to be
fixed in `zones edit`. That also keeps the two ink checks disjoint
(`harness/corrections.py`).

The page, its routes and its script are `harness/web/lines.py` and its templates. The
refusal lives here, in `save_payload`, so that it does not depend on a request.
"""
from __future__ import annotations

from pathlib import Path

from . import corrections as corr
from . import zones as zn
from .lines import alto_for_lines, line_gaps, page_lines
from .refs import norm_ref

PORT = 8733

# Where the blotted view is rendered for the toggle, under `scans/`. Never
# `scans/w-blotted/`: the corpus sweep paints that one *without* exemptions, so that it
# answers independently of anybody's rulings.
BLOT_CACHE = "w-blotted-edit"


def page_state(ref: str, root: Path, store: str) -> dict:
    """Everything the page needs, resolved server-side.

    The client must re-derive nothing (which store answers, which layer settles a band):
    it is handed raster-space geometry for every layer and draws it.
    """
    ref = norm_ref(ref)
    w, h = zn.raster_size(ref, root)
    alto = alto_for_lines(ref, root, store)

    lines, corrected = [], []
    if alto.exists():
        # Raster space, so every layer on the page shares one coordinate system.
        from lxml import etree
        page = etree.parse(str(alto)).find(".//{*}Page")
        aw = float(page.get("WIDTH") or w) if page is not None else w
        ah = float(page.get("HEIGHT") or h) if page is not None else h
        sx, sy = (w / aw if aw else 1.0), (h / ah if ah else 1.0)
        for r in page_lines(alto, root, ref=ref):
            if r.get("hpos") is None or r.get("vpos") is None:
                continue
            # `text` is for the covered-by pick: a line is chosen by clicking it, and
            # only its text confirms the right one was clicked.
            box = {"x0": round(r["hpos"] * sx), "y0": round(r["vpos"] * sy),
                   "x1": round((r["hpos"] + r["width"]) * sx),
                   "y1": round((r["vpos"] + r["height"]) * sy),
                   "index": r["index"], "zone": r["zone"],
                   "text": r.get("text") or "",
                   # Only to join on below, then popped.
                   "line_id": r.get("line_id")}
            (corrected if r["src"] == "corr" else lines).append(box)

    # The fragment is the authority on a correction's geometry — `page_lines`
    # scales into the ALTO's space and back would lose a pixel either way.
    #
    # **Joined on the id, never on position**: the two sequences are ordered differently.
    # `_fold_corrections` carries the fragment's own `id` through as `line_id`.
    stored = {c["id"]: c for c in corr.load_lines(ref, root)}
    for box in corrected:
        rec = stored.get(box.pop("line_id", None))
        if rec is None:
            continue
        box.update({k: rec[k] for k in ("id", "x0", "y0", "x1", "y1", "text")})
    for box in lines:
        box.pop("line_id", None)

    zones = zn.read_zones(ref, root)
    bands = line_gaps(ref, root, store) if alto.exists() else []
    return {
        "ref": ref, "w": w, "h": h,
        "has_zones": zn.has_zones(ref, root),
        "lines": lines,
        "corr": corrected,
        "zones": [{"label": z["label"], "x0": z["x0"], "y0": z["y0"],
                   "x1": z["x1"], "y1": z["y1"]} for z in zones],
        "bands": bands,
        # This editor writes only the line layer; the zone layer is for the human to see.
        "line_exempt": corr.load_ink_exempt(root).get(ref, []),
        "zone_exempt": zn.load_ink_exempt(root).get(ref, []),
    }


def page_row(ref: str, root: Path, store: str) -> dict:
    """One page's counts for the list. Reads the raster (~0.2 s), so the list fetches it
    per row.
    """
    ref = norm_ref(ref)
    alto = alto_for_lines(ref, root, store)
    bands = line_gaps(ref, root, store) if alto.exists() else []
    return {"ref": ref, "live": sum(1 for b in bands if not b["exempted"]),
            "ruled": sum(1 for b in bands if b["exempted"]),
            "corrections": len(corr.load_lines(ref, root))}


def _zone_of(box: dict, zones: list[dict]) -> str:
    from .lines import _band_zone
    return _band_zone({"hpos": box["x0"], "vpos": box["y0"],
                       "width": box["x1"] - box["x0"],
                       "height": box["y1"] - box["y0"]}, zones)


def save_payload(payload: dict, root: Path, store: str) -> dict:
    """Write one page's corrections and its line-level rulings.

    **Refuses a box in no zone before writing anything** (module docstring).
    """
    ref = norm_ref(payload.get("ref") or "")
    boxes = payload.get("lines") or []
    if not zn.has_zones(ref, root):
        raise ValueError(
            f"{ref} has no zoning. Line correction comes after it: this editor "
            "finds lines dropped *inside* declared regions, and with no regions "
            f"there is nothing to be inside. Key it in `harness zones edit {ref}`")

    zones = zn.read_zones(ref, root)
    stray = [b for b in boxes if not _zone_of(b, zones)]
    if stray:
        where = ", ".join(f"y={b['y0']}-{b['y1']}" for b in stray[:6])
        raise ValueError(
            f"{ref}: {len(stray)} box(es) lie in no zone ({where}). That is a "
            "defect in the zoning, not a line this editor can adopt — ink no "
            "region covers means the segmentation missed a region, and recording "
            "a line inside no region would leave the region missing. Draw the "
            f"zone in `harness zones edit {ref}` first, or rule the band not type "
            "if it is not printing.")

    # Both files are checked before either is written: `clean_regions` refuses a ruling
    # with no reason, and `load_ink_exempt` a store it cannot read.
    if "ink_exempt" in payload:
        corr.clean_regions(ref, payload["ink_exempt"] or [])
        corr.load_ink_exempt(root)
    res = corr.save_lines(ref, boxes, root,
                          withdraw=bool(payload.get("withdraw")))
    # **`in`, never `.get(...) or []`**: a client that did not mention `ink_exempt` has not
    # cleared it, and `set_ink_exempt` deletes the page's rulings with no `.prev` and no
    # journal. The route's `exclude_unset=True` is the other half.
    if "ink_exempt" in payload:
        corr.set_ink_exempt(ref, payload["ink_exempt"] or [], root)
    # Re-measured after the write, through the store the page was opened against.
    bands = line_gaps(ref, root, store)
    return {**res,
            "live_bands": [b for b in bands if not b["exempted"]],
            "bands": len(bands)}


# What each bound action is called on the page. The config says only which key.
ACTION_NAMES = {
    "rule_band": "rule a band not type",
    "cover_band": "rule a band covered by a line",
    "withdraw_ruling": "withdraw a ruling",
    "delete": "delete selected",
    "zoom_in": "zoom in",
    "zoom_out": "zoom out",
    "zoom_fit": "fit the page",
    "frame_band": "frame the next band",
    "blot": "blotted view",
    "save": "save",
    "list": "the walk, measured",
    "prev_page": "previous page",
    "next_page": "next page",
    "cancel": "deselect",
}
