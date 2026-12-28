"""The segmentation editor's state and writes: one local page, two clicks a zone.

**A zone's left and right edges are the page's measured column; the pointer supplies only
a top and a bottom.** So the editor cannot express a zone of the wrong width, and the
fixed measure the training set rests on holds by construction. Chain mode makes the
bottom of one zone the top of the next.

A session is a sweep: the arrow keys walk `all_scans` or an itinerary, and the ref in the
URL is only where it started.

- **Navigation saves only if something changed.** An empty zone file is a *claim*
  ("looked at, holds nothing"), so only an explicit save may make one.
- **The column is measured per page, not configured per part.** The measure is stable
  across the book (~1780 px) but its position drifts up to 236 px inside a single part.
  The manual ±4 px nudge is UI state and reaches no file.
- **Order rules warn in the browser and again on the server.** The server's
  `zones.validate_page` is the one that counts, and its result replaces the client's on
  every save. `harness/tests/test_zones_order.py` holds the two transcriptions together.
"""
from __future__ import annotations

from pathlib import Path

from . import figures as fg
from . import zones as zn
from . import zones_config as zc
from .paths import all_scans
from .readings import LLM_FIGS
from .refs import norm_ref, parse_ref

PORT = 8732


def _resolve_column(z: dict, windows: list[dict], tol: float) -> int | None:
    """Which of the page's columns a stored zone sits in, if any.

    So that a reopened page's zones follow a column nudge. A zone matching nothing keeps
    its stored x and is reported `column: null`, never snapped somewhere plausible:
    `validate_page` raises against it, and guessing here would lose the finding.
    """
    if not windows:
        return None
    offs = [max(abs(z["x0"] - w["x0"]), abs(z["x1"] - w["x1"])) for w in windows]
    best_off = min(offs)
    return offs.index(best_off) if best_off <= tol else None


def _snap_column(z: dict, windows: list[dict]) -> int:
    """Which configured column a *predicted* region is offering itself as.

    The widest horizontal overlap, else the first column. Not `_resolve_column`: a
    prediction's x is no claim about the column, so there is no finding to lose, and
    every region has to land in some column for a human to rule on it.
    """
    best, best_ov = 0, -1
    for i, w in enumerate(windows):
        ov = min(z["x1"], w["x1"]) - max(z["x0"], w["x0"])
        if ov > best_ov:
            best, best_ov = i, ov
    return best


# `paras` is not a store: it is `gt/zones/` with the paragraph rule applied, computed on
# open. Never write it into `mz/`: a proposal derived from ground truth is not machine
# output, and `--diff` would report its regions as the model's inventions.
STORES = ("gt", "mz", "llm", "paras")

# The selector's tooltips.
STORE_HELP = {
    "gt": "gt/zones/ — what a human has been through. A save always lands here",
    "mz": "mz/zones/ — what the segmenter or the rule emitted, shown as an unsaved "
          "proposal",
    "llm": "mz with the review agent's edits applied (review/PP-NNN/zones.json) — "
           "an #llm proposal, unratified, computed live and stored nowhere",
    "paras": "gt with the paragraph rule applied — a proposal, computed live and "
             "stored nowhere",
}

# What each real name resolves to.
STORE_DIR = {"gt": zn.ZONEDIR, "mz": zn.MZDIR}


def effective_store(ref: str, root: Path, store: str) -> str:
    """The selected name, or `""` when that selection has nothing for this page, which
    is a state to draw and not an error."""
    if store == "paras":
        return "paras" if zn.has_zones(ref, root, zn.ZONEDIR) else ""
    if store == "llm":
        # A verdict against a file since rewritten shows nothing: its band numbers
        # name bands that no longer exist. `page_state` reports it as stale.
        from . import zones_review as zr
        return "llm" if zr.fresh(ref, root) else ""
    return store if zn.has_zones(ref, root, STORE_DIR[store]) else ""


def _machine_proposal(ref: str, root: Path, windows: list[dict],
                      labels: set[str],
                      min_h: int = 0) -> tuple[list[dict], list[str], int]:
    """`mz/zones/`'s regions as unsaved bands, plus the labels that were dropped.

    A *proposal*: y from each predicted polygon's bounding box, x from the page's
    column. Nothing here writes; the human's save goes to `gt/zones/`.

    A label the config does not declare is **dropped and returned**, never mapped to
    something plausible, which would hide a model trained against a different class map.

    Regions shorter than `min_zone_h_px`, which `validate_page` errors on, are dropped
    and counted. Over half the model's raw output falls under it; on the held-out pages
    dropping them cost no recall and removed every spurious region. They stay in
    `mz/zones/`, which holds what the model emitted.
    """
    out, dropped, short = [], [], 0
    for z in zn.read_zones(ref, root, store=zn.MZDIR):
        if z["y1"] - z["y0"] < min_h:
            short += 1
            continue
        if z["label"] not in labels:
            dropped.append(z["label"])
            continue
        col = _snap_column(z, windows)
        out.append({"label": z["label"], "y0": z["y0"], "y1": z["y1"],
                    "column": col,
                    "x0": windows[col]["x0"], "x1": windows[col]["x1"]})
    return sorted(out, key=lambda z: z["y0"]), sorted(set(dropped)), short


def _uncovered(ref: str, root: Path, cfg: dict) -> list[dict]:
    """The page's uncovered-ink bands, recording the verdict so that the page list
    (`list_context`) need not read the raster again."""
    r = zn.validate_page(ref, root, cfg, ink=True)
    zn.record_ink(ref, r, root)
    return r["uncovered"]


def _fig_photos(ref: str, root: Path) -> list[dict]:
    """The source's photograph rects for this page, in the editor's coordinates.

    Each carries `covered`, the gate's own verdict. An empty list means either no
    photographs or a page whose stored coordinates are in neither known space, which
    `fig_ink` refuses to guess between.
    """
    ink = fg.fig_ink(ref, root)
    if not ink["space"]:
        return []
    entry = fg.pdf_images_for(ref, root)
    pw, ph = fg._page_box(fg.alto_for(ref, root))
    rects, _ = fg._rects_in(entry, pw, ph)
    uncovered = {tuple(r) for r in ink["uncovered"]}
    return [{"x0": r[0], "y0": r[1], "x1": r[2], "y1": r[3],
             "covered": tuple(r) not in uncovered} for r in rects]


def _fig_state(ref: str, root: Path, cfg: dict) -> dict:
    """The figure track's half of one page's state.

    `gt/fig/` wins wherever it exists; `llm/fig/`, then `mz/fig/`, shows only where it
    does not, and as a **proposal**. A machine box must never reach `gt/fig/` unexamined:
    `views build w-figs-blotted` would paint it white into the rasters the *zone* segmenter trains on.

    Rectangles pass through untouched in both directions. No snap, no column.

    `fig_photos` is the source PDF's own image placements, sent for every page, so the
    track can draw a photograph the keying has not accounted for.
    """
    gt = fg.zones(ref, root)
    proposal = ""
    if not gt and ref not in fg.none_refs(root):
        for store in (LLM_FIGS, fg.MZFIGDIR):
            if fg.alto_for(ref, root, store).exists():
                gt, proposal = fg.zones(ref, root, store), store.split("/")[0]
                break
    # Each picture carries its recorded turn (`None` where nobody has said) and, apart
    # from it, what its caption suggests. Only a keystroke moves the suggestion into
    # `turn`, the only field a save sends.
    turned = {} if proposal else fg.turns(ref, root)
    hint = {} if proposal else fg.suggest_turns(ref, root)
    figs = [fg.to_rect(b) | {"turn": turned.get(b["id"]),
                             "turn_hint": hint.get(b["id"])}
            for b in gt]
    exempt = fg.load_rule_exempt(root).get(ref, {})
    return {
        "figs": figs,
        "fig_proposal": proposal,
        # A proposal's ids are the machine's and mean nothing to the caption store, so a
        # save drops them and `save_figs` mints real ones.
        "fig_ids": "" if proposal else "gt",
        "fig_exempt": exempt,
        "fig_warnings": zc.fig_warnings(cfg, gt, exempt),
        "fig_photos": _fig_photos(ref, root),
        "fig_present": {
            "gt": len(fg.zones(ref, root)) or None,
            "mz": (len(fg.zones(ref, root, fg.MZFIGDIR))
                   if fg.alto_for(ref, root, fg.MZFIGDIR).exists() else None),
        },
        "fig_readings": sorted(fg.readings_for(ref, root)),
    }


#: The proposal stores: a pin on one of them never covers a human's work.
PROPOSALS = ("mz", "llm")


def opening_store(ref: str, root: Path, llm_usable: bool) -> str:
    """The highest-provenance store the page holds: `gt`, else a usable `llm`
    verdict, else `mz`. The editor's opening choice, and where a pin lands when
    the store it names has nothing for this page."""
    if zn.has_zones(ref, root, zn.ZONEDIR):
        return "gt"
    return "llm" if llm_usable else "mz"


def page_state(ref: str, root: Path, cfg: dict, nudge: int = 0,
               itinerary: list[str] | None = None,
               store: str | None = None, pin: str | None = None) -> dict:
    """Everything the editor needs for one page, resolved server-side.

    `nudge` carries a manual column correction across navigation, for the rare page
    whose anchor cannot be read; it is UI state and reaches no file.

    `store` is **a choice made on this page and is shown as asked**, including on a page
    that has nothing in it. `None` with no pin is `opening_store`'s choice, reported
    under the real store's name with `pinned: False`.

    **`pin` is a store carried from the page before, and it yields** (the editor,
    2026-11-15). A carried pin on a proposal store (`mz`, `llm`) never covers a keyed
    page, which opens on `gt`; a pin naming a store this page has nothing in falls back
    to `opening_store`. Either way the pin keeps travelling, so the next unkeyed page
    shows it again.

    Whatever is selected, **a save writes `gt/zones/`**, and a proposal opens clean, so
    the only route from a prediction to ground truth is a human editing or explicitly
    saving it.
    """
    ref = norm_ref(ref)
    # The itinerary replaces scan order as the sequence the arrow keys walk. A page off
    # the list, reached by URL, still opens and saves but has no neighbours.
    scans = itinerary or all_scans(root)
    try:
        i = scans.index(ref)
    except ValueError:
        i = -1
    m = zn.measure_frame(ref, root, cfg)
    windows = [{"x0": w["x0"] + nudge, "x1": w["x1"] + nudge} for w in m["columns"]]
    tol = cfg["width_tolerance_px"]
    if pin is not None and pin not in STORES:
        raise ValueError(f"pin must be one of {', '.join(STORES)}, not {pin!r}")
    # The store that travels on: one chosen here, else the one carried in.
    carried = store if store is not None else pin
    pinned = carried is not None
    # The review agent's verdict, where the page has one.
    from . import zones_review as zr
    llm = zr.applied(ref, root, cfg) if zr.verdict_path(ref, root).exists() else None
    llm_usable = bool(llm and llm["zones"] is not None)
    if store is None and pin is not None:
        keyed_gt = zn.has_zones(ref, root, zn.ZONEDIR)
        if (pin in PROPOSALS and keyed_gt) or not effective_store(ref, root, pin):
            store = opening_store(ref, root, llm_usable)
        else:
            store = pin
    if store is None:
        store = opening_store(ref, root, llm_usable)
    if store not in STORES:
        raise ValueError(f"store must be one of {', '.join(STORES)}, not {store!r}")
    # `keyed` and not the file test: a ruled leaf is settled without holding a zone file.
    # The splits are loaded once and handed down, since `keyed` reads every `.lst` file
    # when not given them and the `done` count below asks it per page.
    _splits = zn.own_splits(root)
    keyed = zn.keyed(ref, root, _splits)
    shown = effective_store(ref, root, store)

    zones, dropped, short = [], [], 0
    if shown == "gt":
        for z in zn.read_zones(ref, root):
            zones.append({"label": z["label"], "y0": z["y0"], "y1": z["y1"],
                          "column": _resolve_column(z, windows, tol),
                          "x0": z["x0"], "x1": z["x1"]})
    elif shown == "mz":
        zones, dropped, short = _machine_proposal(
            ref, root, windows, set(zc.types_by_label(cfg)),
            int(cfg["min_zone_h_px"]))
    elif shown == "llm":
        # A verdict that fails its gate is shown as nothing, never half-applied;
        # `llm_errors` says why. Snapped like the machine proposal it edits.
        for z in (llm or {}).get("zones") or []:
            col = _snap_column(z, windows)
            zones.append({"label": z["label"], "y0": z["y0"], "y1": z["y1"],
                          "column": col, "x0": windows[col]["x0"],
                          "x1": windows[col]["x1"], "why": z.get("why", [])})
        if not zones:
            shown = ""
    elif shown == "paras":
        # gt with the paragraph rule applied, computed here and stored nowhere.
        for z in zn.split_at_paragraphs(zn.read_zones(ref, root), ref, root, cfg):
            zones.append({"label": z["label"], "y0": z["y0"], "y1": z["y1"],
                          "column": _resolve_column(z, windows, tol),
                          "x0": z["x0"], "x1": z["x1"]})
    w, h = zn.raster_size(ref, root)
    from . import zones_hand
    lines = zones_hand.line_state(ref, root, shown, cfg)
    return {
        "ref": ref,
        "page": {"w": w, "h": h},
        "columns": windows,
        # The vertical crop. A view concern only: nothing validates against it.
        "content": m["content"],
        "anchor": {"measured": m["measured"], "source": m["source"], "nudge": nudge},
        "zones": zones,
        # Each line's top and bottom, which the split key cuts between, and the line track.
        "lines": [[r["y0"], r["y1"]] for r in lines["rows"]],
        "line_state": lines,
        "keyed": keyed,
        # Which store was asked for, which one answered, and what each holds. The HUD
        # draws all three: an unmarked proposal would look like work already done.
        "store": store,
        "shown": shown,
        # Whether the caller named the store or the editor chose it. The client carries
        # only a *pinned* store across navigation.
        "pinned": pinned,
        # The store that travels to the next page, which a yielding pin keeps
        # even where this page showed another: `""` where nothing is pinned.
        "pin": carried or "",
        # **`has_zones`, not `keyed`**: this says what each store *holds*, so `None`
        # means "no file", and a ruled leaf is settled while holding nothing.
        "present": {
            "gt": (len(zn.read_zones(ref, root))
                   if zn.has_zones(ref, root) else None),
            "mz": (len(zn.read_zones(ref, root, store=zn.MZDIR))
                   if zn.has_zones(ref, root, zn.MZDIR) else None),
        },
        # How many zones the paragraph rule would make of this page. `—` where `gt` has
        # no file: `0` would say the rule ran and found nothing.
        "paras_zones": (len(zn.split_at_paragraphs(
            zn.read_zones(ref, root), ref, root, cfg))
            if zn.has_zones(ref, root) else "—"),
        "proposal": shown if shown in ("mz", "llm") else "",
        # The review agent's ops with their reasons and its notes, whichever store is
        # shown. `llm_count` is `None` where no verdict applies.
        "llm_count": (len(llm["zones"]) if llm and llm["zones"] is not None
                      else None),
        "llm_edits": llm["edits"] if llm else [],
        "llm_notes": llm["notes"] if llm else [],
        "llm_stale": bool(llm and llm["stale"]),
        "llm_errors": [e for e in (llm["errors"] if llm else [])
                       if e["rule"] != "stale"],
        "proposal_dropped": dropped,
        "proposal_short": short,
        "split": _splits.get(ref, zn.DEFAULT_SPLIT),
        "exempt": zn.load_exempt(root).get(ref, []),
        # Ink no zone accounts for. Skipped on a page with no zones, where every mark
        # on the leaf is uncovered.
        "uncovered": _uncovered(ref, root, cfg) if zones else [],
        "ink_exempt": zn.load_ink_exempt(root).get(ref, []),
        # The figure track: every field is its own, and `figs` never mixes into `zones`.
        **_fig_state(ref, root, cfg),
        "prev": scans[i - 1] if i > 0 else None,
        "next": scans[i + 1] if 0 <= i < len(scans) - 1 else None,
        "index": i + 1, "total": len(scans),
        "on_list": i >= 0,
        # How much of the work-list is settled, whatever order it was walked in.
        "done": sum(1 for r in scans if zn.keyed(r, root, _splits)),
    }


def save_payload(payload: dict, root: Path, cfg: dict) -> dict:
    """Turn the editor's y-pairs into stored zones, resolving x from the page's column.

    **The client never supplies an x for a zone it drew.** It sends a column index and
    the nudge, and the geometry is re-measured here, so a hand-sized zone cannot be
    saved. The exception is a zone whose stored x matched no column when the page was
    opened (`column: null`), passed through untouched so that reopening a page cannot
    silently rewrite geometry it did not understand.
    """
    ref = norm_ref(payload["ref"])
    nudge = int(payload.get("nudge") or 0)
    wins = [{"x0": w["x0"] + nudge, "x1": w["x1"] + nudge}
            for w in zn.page_windows(ref, root, cfg)]
    out = []
    for z in payload.get("zones") or []:
        y0, y1 = sorted((int(round(z["y0"])), int(round(z["y1"]))))
        if z.get("column") is None and z.get("x0") is not None:
            x0, x1 = int(z["x0"]), int(z["x1"])
        else:
            w = wins[min(int(z.get("column") or 0), len(wins) - 1)]
            x0, x1 = int(w["x0"]), int(w["x1"])
        out.append({"label": z["label"], "x0": x0, "y0": y0, "x1": x1, "y1": y1})

    # **`in`, not `.get(...) or []`, for both exemption layers**: an absent key must not
    # read as "cleared". `set_exempt` and `set_ink_exempt` pop the page's entry and
    # rewrite their JSON with no `.prev` and no journal.
    exempt = (payload["exempt"] or []) if "exempt" in payload else None
    from . import zones_hand
    theirs = zones_hand.finish(ref, root, payload.get("shown", ""), cfg)
    res = zn.save_zones(ref, out, root, split=payload.get("split"),
                        exempt=exempt)
    if "ink_exempt" in payload:
        zn.set_ink_exempt(ref, payload["ink_exempt"] or [], root)
    check = zn.validate_page(ref, root, cfg, ink=True)
    zn.record_ink(ref, check, root)
    res["errors"] = check["errors"]
    res["warnings"] = check["warnings"]
    res["uncovered"] = check["uncovered"]
    # Derived from `gt`, so a save moves it. Must match `page_state`'s, `—` included.
    res["paras_zones"] = (len(zn.split_at_paragraphs(
        zn.read_zones(ref, root), ref, root, cfg))
        if zn.has_zones(ref, root) else "—")
    zones_hand.take(ref, root, theirs)
    res["line_state"] = zones_hand.line_state(ref, root, "gt", cfg)
    res.update(_save_figs(payload, ref, root, cfg))
    zn.measure_opens(ref, root, cfg)
    return res


def _save_figs(payload: dict, ref: str, root: Path, cfg: dict) -> dict:
    """The figure half of a save, and it is **opt-in by the payload's shape**.

    No `figs` key means the figure store is not touched, not even to rewrite the same
    file: `views build w-figs-blotted` paints the rasters the zone segmenter trains on from `gt/fig/`, and
    a new mtime there would make its blot look stale.

    **The client's rectangles are taken as given**, bounded to the page and otherwise
    unaltered, unlike a zone's: a zone's width is a property of the book, a picture's
    edges are what the person looking at it says they are.
    """
    if "figs" not in payload:
        return {}
    w, h = zn.raster_size(ref, root)
    blocks = []
    for f in payload.get("figs") or []:
        x0, x1 = sorted((int(round(f["x0"])), int(round(f["x1"]))))
        y0, y1 = sorted((int(round(f["y0"])), int(round(f["y1"]))))
        b = {"label": f["label"],
             "x0": max(0, x0), "y0": max(0, y0),
             "x1": min(w, x1), "y1": min(h, y1)}
        # An id survives only when it came from `gt/fig/`. A machine proposal's key
        # nothing, and saved would look like caption keys with no reading behind them.
        if f.get("id") and payload.get("fig_ids") == "gt":
            b["id"] = f["id"]
        # Sent whole, `None` included: the editor holds every box's turn, so `None` is a
        # box nobody has ruled, not one whose ruling should be carried over from disk.
        # A caption has no turn.
        if f["label"] == fg.GRAPHIC and "turn" in f:
            b["turn"] = f["turn"]
        blocks.append(b)

    # None where the key was absent, so `save_figs` leaves the rule exemptions
    # standing rather than clearing them — `set_rule_exempt` pops and rewrites
    # with no backup, like the two above.
    rules = (payload["fig_exempt"] or {}) if "fig_exempt" in payload else None
    if not blocks:
        return {"fig_error": (
            "no figure boxes left on this page. Absence of the file is how this "
            "store records 'no figures here', so an empty one would say the "
            f"opposite — say it has none: harness leaf answer {ref} --no-pictures "
            "--commit")}
    from .leaves import drawn, redraw
    was = drawn(ref, root)
    res = fg.save_figs(ref, blocks, root, rules=rules)
    stale = redraw(ref, root, was)
    check = fg.validate_fig_page(ref, root, cfg)
    return {
        "figs_saved": res["blocks"],
        "fig_errors": check["errors"],
        "fig_warnings": check["warnings"],
        # Caption boxes with no reading behind them. Not an error: the geometry is drawn
        # before the text is keyed.
        "readings_missing": [
            f"{ref}|{fg.zone_suffix(b['id'])}"
            for b in fg.zones(ref, root)
            if b["label"] == fg.FIGDESC
            and fg.zone_suffix(b["id"]) not in {
                r["zone_suffix"] for r in fg.readings_for(ref, root).values()}],
        # The stores holding lines or zones read off the raster as it was painted before.
        "read_off_old": stale,
    }


# ------------------------------------------------------------------ the page




def page_context(ref: str, root: Path, cfg: dict, nudge: int = 0,
                 itinerary: list[str] | None = None,
                 itinerary_name: str = "", store: str | None = None,
                 base: str = "/zones", pin: str | None = None) -> dict:
    """Everything the editor page needs, as data.

    The markup is `harness/web/templates/zones/page.html` and the behaviour is
    `static/js/zones.js`.
    """
    st = page_state(ref, root, cfg, nudge, itinerary, store, pin)
    st["itinerary"] = itinerary_name
    acts = {k: v for k, v in (cfg.get("actions") or {}).items()
            if not k.startswith("_")}
    pretty = {"cycle_store": "show gt / mz / paras",
              "cycle_store_back": "…and back",
              "segment_page": "run the segmenter on this page (asks)",
              "delete_page": "un-key this page (types the ref)",
              "cancel": "cancel / break chain", "undo": "undo last zone",
              "delete": "delete zone under cursor",
              "merge_down": "absorb the zone below (keeps this label)",
              "split_zone": "split the zone at the line under the cursor",
              "toggle_lines": "switch to the line track (and back)",
              "line_before": "read the selected line before this one",
              "line_after": "read the selected line after this one",
              "answer": "make this zone yours, the page still an agent's",
              "sel_up": "select the zone above", "sel_down": "select the zone below",
              "anchor_left": "nudge column left 4 px",
              "anchor_right": "nudge column right 4 px",
              "anchor_reset": "reset to measured anchor",
              "cycle_column": "cycle column", "toggle_split": "train / eval",
              "leaf_kind": "say what this leaf is (not a text page)",
              "toggle_chain": "chain mode",
              "rule_exempt": "exempt the order warning",
              "ink_exempt": "rule ink under cursor not type",
              "page_list": "the whole list and its statuses",
              "save": "save", "done": "save and stop server",
              "prev_page": "previous page", "next_page": "next page",
              "nudge_back": "resize: edge up 2 px",
              "nudge_forward": "resize: edge down 2 px",
              "zoom_in": "zoom in", "zoom_out": "zoom out",
              "toggle_track": "switch to the figure track (and back)",
              "caption_beside": "put the armed caption beside, not below",
              "turn_figure": "turn the picture a quarter clockwise, to stand it upright"}
    # One keyboard, so the figure track's actions are listed with the rest. `load_config`
    # refuses any key bound in two of the three namespaces, and `test_zones_ui.py`
    # requires every action here to have a `case` in the JS and a `<kbd>` in the page.
    acts.update({k: v for k, v in
                 ((cfg.get("figures") or {}).get("actions") or {}).items()
                 if not k.startswith("_")})

    types = [{
        "label": t["label"], "key": t["key"],
        "name": t.get("name", t["label"]), "color": t.get("color", "#999"),
        "oneclick": (f"fixed {t['default_height']} px, one click"
                     + (f", chain resumes {t['gap_after']} px below"
                        if t.get("gap_after") else "")
                     if t.get("default_height") else ""),
        "ends": t.get("chain_after") is False,
    } for t in cfg["types"]]
    figs_cfg = cfg.get("figures") or {}
    fig_types = [{"label": t["label"], "key": t["key"],
                  "name": t.get("name", t["label"]),
                  "color": t.get("color", "#999")}
                 for t in (figs_cfg.get("types") or [])]

    sel = st.get("store", "gt")
    stores = []
    for name in STORES:
        if name == "paras":
            n = str(st.get("paras_zones", "\u2014"))
        elif name == "llm":
            c = st.get("llm_count")
            n = ("stale" if st.get("llm_stale") else
                 "\u2014" if c is None else str(c))
        else:
            c = (st.get("present") or {}).get(name)
            n = "\u2014" if c is None else str(c)
        stores.append({"name": name, "count": n, "on": name == sel,
                       "pinned": name == st.get("pin"),
                       "help": STORE_HELP[name]})

    st["base"] = base
    from .zones_hand import asks
    return {"st": st, "asks": asks(ref, root, cfg), "cfg": cfg, "types": types, "fig_types": fig_types,
            "stores": stores, "itinerary_name": itinerary_name,
            "actions": [{"label": pretty.get(k, k), "key": v}
                        for k, v in acts.items()],
            # **The vocabulary travels; the client never holds a copy**, or a kind
            # added to `zones.LEAF_KINDS` would be unreachable from the editor.
            "text_splits": list(zn.TEXT_SPLITS),
            "leaf_kinds": [{"kind": k, "key": k[0]} for k in zn.LEAF_KINDS],
            "base": base}


def ink_state(ref: str, root: Path, cfg: dict, recheck: bool = False) -> dict:
    """One page's uncovered-ink verdict, from the cache or by reading the raster.

    This is the one check that opens the page image (~0.27 s against ~1 ms for the
    rest). The editor records it for every page it opens or saves, so only a page
    changed since then costs a read.
    """
    if not recheck:
        hit = zn.cached_ink(ref, root)
        if hit is not None:
            return dict(hit, ref=norm_ref(ref))
    return zn.record_ink(ref, zn.validate_page(ref, root, cfg, ink=True), root)


def _ink_cell(ink: dict) -> str:
    """The verdict in one cell. `?` is not a failure: the page's zones changed since
    anything last read its raster, and the check button reads it."""
    s = ink["state"]
    if s == "ink":
        n = ink.get("bands", 0)
        txt = f"{n} band" + ("" if n == 1 else "s")
    elif s == "ruled":
        txt = f"{ink.get('ruled', 0)} ruled"
    else:
        txt = {"clean": "—", "skip": "·", "unknown": "?"}.get(s, s)
    return txt + (" · stale" if ink.get("stale") else "")



def list_context(root: Path, cfg: dict, itinerary: list[str] | None = None,
                 itinerary_name: str = "", current: str = "",
                 scope: str = "stores", base: str = "/zones") -> dict:
    """Every page in the work-list with its status, as one table.

    Never reads a raster (`ink=False`), which would take most of a minute: the ink
    column is **read from the cache**, and a page whose verdict is not on hand reads `?`
    until the check button is pressed. Never draw a stale verdict as a live one: this is
    the only check that can see a zone nobody drew.

    `scope="all"` widens the universe from "pages either store holds" to **every scan in
    the corpus**, which a whole-book segmentation run needs.
    """
    by_label = zc.types_by_label(cfg)
    # Read once for the whole list and handed to everything below: per row it would
    # re-read every `.lst` file (`test_zones_list_hoisting.py`).
    _splits = zn.own_splits(root)
    # An itinerary overrides the scope. Unscoped, the universe is **both stores**: a page
    # with a prediction and no ground truth is the work this list exists to queue.
    if itinerary is not None:
        refs = itinerary
    elif scope == "all":
        refs = all_scans(root)
    else:
        # `settled_refs` on the human side: a ruled leaf holds no zone file, and must
        # still be on the list.
        refs = sorted(set(zn.settled_refs(root, splits=_splits))
                      | set(zn.zone_refs(root, zn.MZDIR)), key=parse_ref)
    # The ink cache is read once too; its staleness check still runs per ref against live
    # mtimes.
    splits = _splits
    ink_cache = zn.load_ink_cache(root)
    rows = []
    n_keyed = n_err = n_warn = 0
    for ref in refs:
        r = zn.validate_page(ref, root, cfg, ink=False, splits=splits)
        keyed = r["keyed"]
        n_keyed += bool(keyed)
        n_err += len(r["errors"])
        n_warn += len(r["warnings"])
        if not keyed:
            # Two kinds of "to do": a page with a prediction waiting to be ruled on, and
            # a page nobody and nothing has touched.
            state = "proposed" if zn.has_zones(ref, root, zn.MZDIR) else "todo"
        elif r["errors"]:
            state = "err"
        elif r["warnings"]:
            state = "warn"
        else:
            state = "ok"
        detail = "; ".join(sorted({e["rule"] for e in r["errors"]})) \
            or "; ".join(sorted({w["rule"] for w in r["warnings"]})) or ""
        labels = [z["label"] for z in zn.read_zones(ref, root)]
        # An unkeyed page and one ruled not-a-text-page are never queued for an ink check.
        if state in ("todo", "proposed") or r["split"] in zn.LEAF_KINDS:
            ink = {"state": "skip"}
        else:
            ink = zn.cached_ink(ref, root, ink_cache) or {"state": "unknown"}
        # Counted for a keyed page too: `proposed` names only pages with *no* ground truth.
        n_mz = (len(zn.read_zones(ref, root, store=zn.MZDIR))
                if zn.has_zones(ref, root, zn.MZDIR) else None)
        rows.append((ref, state, r["split"] or "", r["zones"], n_mz,
                     detail, labels, ink))

    n_ink = sum(1 for r in rows if r[7]["state"] == "ink")
    n_unknown = sum(1 for r in rows if r[7]["state"] == "unknown")
    n_mz_rows = sum(1 for r in rows if r[4] is not None)
    n_prop = sum(1 for r in rows if r[1] == "proposed")

    scope_link = None
    if itinerary is None:
        other = "stores" if scope == "all" else "all"
        scope_link = {
            "href": f"{base}/list?scope={other}"
                    + (f"&ref={current}" if current else ""),
            "title": ("back to the pages either store holds" if scope == "all"
                      else "every scan in the corpus, including pages neither "
                           "store has heard of — what a whole-book segmentation "
                           "run needs"),
            "label": ("just the stores" if scope == "all"
                      else f"all {len(all_scans(root))} scans"),
        }

    out = []
    for ref, state, split, nz, n_mz, detail, labels, ink in rows:
        out.append({
            "ref": ref, "state": state, "split": split, "here": ref == current,
            "ink_state": ink["state"], "ink_note": ink.get("note", ""),
            "ink_cell": _ink_cell(ink), "has_mz": n_mz is not None,
            "label_set": " ".join(sorted(set(labels))),
            # A settled page holding nothing prints `0` (a plate a human ruled on); blank
            # is a page nobody has reached.
            "gt_cell": "" if state in ("todo", "proposed") else str(nz),
            "mz_cell": "" if n_mz is None else str(n_mz),
            "strip": [{"color": by_label.get(lab, {}).get("color", "#999"),
                       "name": by_label.get(lab, {}).get("name", lab)}
                      for lab in labels],
            "detail": detail,
        })
    return {
        "rows": out, "types": [{"label": t["label"],
                                "name": t.get("name", t["label"]),
                                "color": t.get("color", "#999")}
                               for t in cfg["types"]],
        "title": (itinerary_name or ("every scan" if scope == "all" else
                  "gt/zones + mz/zones" if n_mz_rows else "gt/zones")),
        "itinerary_name": itinerary_name, "scope_link": scope_link,
        "n_keyed": n_keyed, "n_err": n_err, "n_warn": n_warn, "n_prop": n_prop,
        "n_ink": n_ink, "n_unknown": n_unknown, "n_mz_rows": n_mz_rows,
        "back": f"{base}/?ref={current}" if current else f"{base}/",
        "base": base,
    }


# ---------------------------------------------------------------- the server
