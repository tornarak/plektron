"""The figure-caption track: `gt/fig/` for the geometry **and** the text.

**One store.** The figure ALTOs carry `GraphicZone` blocks (the images) and
`GraphicZone-FigDesc` blocks (where a caption sits), and each FigDesc block carries the
adjudicated caption as one `String` per printed line inside one `TextLine`. `readings()`
reads them back; `save_caption_text` writes them, out of `review/captions/decision.json`
over `proposal.json`. Never keep a second copy of the text: two drift, and nothing
reports it.

`block_text` gives a caption as a list of printed lines, never joined here, because only
some of the hyphens at a line's end are the book's.

What the reader said about a caption lives in `review/captions/`, not in this store.

Zone types are read from `OtherTag/@LABEL`, never from the tag ID, which changes from
one export to the next.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import NotRequired, TypedDict

import numpy as np
from lxml import etree

from . import paths, provenance, train
from .atomic import tmp_for, write_atomic
from .corrections import read_rulings
from .layout import (
    figures_publish,
    page_files,
    px,
    ref_of,
    refuse_another_texts,
    shared,
    shared_rel,
    stem,
    stem_for,
)
from .refs import figure_number, norm_ref, parse_ref
from .scans import PDF_IMAGES, pdf_images, pdf_images_for
from .scans import rects_in as _scans_rects_in

GRAPHIC = "GraphicZone"
FIGDESC = "GraphicZone-FigDesc"

# The human's store: every box and caption in it was corrected or read by hand.
FIGDIR = "gt/fig"

# What the segmenter or `fig propose` emitted, raw: derived, ignored, and never a
# substitute for the human file. Never read the pair as one: `zones blot` would paint
# `scans/w-figs-blotted/` from machine claims and the zone segmenter would train on them.
# A proposal reaches a human through the editor or not at all.
MZFIGDIR = "mz/fig"

#: The version every **derived raster** stamps into its provenance (blots, crops, the
#: numbered page, contact sheets; here and in `lines.py`, which imports this module).
#: Bump it when what any of them draws changes, so that older files are detectable.
RASTER_VERSION = 1

#: The version `fig propose` stamps into an `mz/fig/` page's provenance. Bump it when the
#: rule that turns a manifest entry into a block changes.
PROPOSE_VERSION = 1


#: The rule id `fig check` reports an unaccounted photograph under, and the key a
#: page excuses it by in `gt/fig/_rule_exempt.json`. Declared in
#: `config/zones.json` under `figures.rules` so that `unknown-exemption`
#: catches a typo in the excuse rather than letting it read as a judgement.
UNACCOUNTED_RULE = "unaccounted-picture"

#: Its non-gating companion: how much of a photo's rect falls outside every keyed
#: picture. Reported and never gated — a rect legitimately spans the part-boxes of
#: one lettered figure, and the gutter between them belongs to no box.
OUTSIDE_RULE = "picture-outside-boxes"

#: Share of a rect's area outside the keyed boxes above which `OUTSIDE_RULE` fires.
OUTSIDE_SHARE = 0.05

#: Slack, in px, when measuring how much of a photo's rect lies outside the keyed boxes.
#: Set above the 11-18 px (p95) by which a rect overruns a human's box, so the measure
#: finds a *region* nobody keyed and not where an edge was drawn.
UNACCOUNTED_PAD = 20


def zone_suffix(block_id: str) -> str:
    """The part of a block id the caption on it is filed under: its last field, which
    reads both eScriptorium's `eSc_textblock_ca04178c` and this project's
    `fig_1-037_002`.

    The suffix is a **foreign key**, so `save_figs` must not re-mint ids by position the
    way `zones.save_zones` does, where nothing points at a zone id.
    """
    return (block_id or "").rsplit("_", 1)[-1]


def crop_keys(fig: dict) -> list[str]:
    """Every crop one figure is spelt in, as `ref/key`'s key half.

    **A figure is not a box**: some are set in several under one caption (`1-123`'s
    Plate V). `key` is the first box and the figure's identity; showing a figure from
    `key` alone drops the others.

    Falls back to `key` where a record carries no `zone_ids`.
    """
    return [zone_suffix(z) for z in fig.get("zone_ids") or []] or (
        [fig["key"]] if fig.get("key") else [])


def _labels(tree) -> dict[str, str]:
    return {t.get("ID"): t.get("LABEL", "") for t in tree.iter("{*}OtherTag")}


def _block_label(blk, labels: dict[str, str]) -> str:
    """First non-empty zone label on a block. TAGREFS is space-separated."""
    for r in (blk.get("TAGREFS") or "").split():
        if labels.get(r):
            return labels[r]
    return ""


def _bbox(el) -> dict | None:
    """HPOS/VPOS/WIDTH/HEIGHT as ints, or None if any is absent or unreadable.

    Parsed as float first: eScriptorium writes these as `"365.0"`.
    """
    vals = {}
    for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT"):
        v = el.get(k)
        if v is None:
            return None
        try:
            vals[k] = round(float(v))
        except ValueError:
            return None
    return vals


# The two rectangle shapes: origin and extent, as ALTO stores a box and `read_blocks`
# returns it, and corners, which overlap and containment compare. `to_rect` converts.
BLOCK_FIELDS = ("id", "label", "hpos", "vpos", "width", "height")
RECT_FIELDS = ("id", "label", "x0", "y0", "x1", "y1")


class Block(TypedDict):
    """A block as ALTO stores it: origin and extent.

    `points` is present only under `read_blocks`' `with_points`.
    """
    id: str
    label: str
    hpos: int
    vpos: int
    width: int
    height: int
    points: NotRequired[str | None]


class Rect(TypedDict):
    """The same box as corners, which is what every overlap test wants."""
    id: str
    label: str
    x0: int
    y0: int
    x1: int
    y1: int
    points: NotRequired[str | None]


def to_rect(b, with_points: bool = False) -> dict:
    """One `Block` as a `Rect`."""
    rec = {"id": b["id"], "label": b["label"],
           "x0": b["hpos"], "y0": b["vpos"],
           "x1": b["hpos"] + b["width"], "y1": b["vpos"] + b["height"]}
    if with_points:
        rec["points"] = b.get("points")
    return rec


def read_blocks(path: Path, with_points: bool = False) -> list[dict]:
    """Every `TextBlock` in any ALTO here: `{id, label, hpos, vpos, width, height}`.

    **The one reader of this encoding**, for any store: `zones()` below binds it to
    `gt/fig/` and `zones.py` to `gt/zones/`. Neither walks the tree itself.

    Zone type comes from `OtherTag/@LABEL` via `TAGREFS`, **never from the tag ID**:
    eScriptorium assigns those per export (`BT55`/`BT56` in one, `BT68`/`BT69` in the
    next), so code that hardcodes them fails silently.

    A missing file returns `[]`: absence is the ordinary case for both stores.

    Flat scalars, not a nested `bbox`, which would break the page context's TOON table
    (see `lines.py`'s module docstring).

    `with_points` adds the block's raw `Shape/Polygon@POINTS` string, for the validators
    that check a block really is the rectangle its bbox implies. Off by default, or it
    would surface in `harness tei context`'s figure list.
    """
    if not Path(path).exists():
        return []
    tree = etree.parse(str(path))
    labels = _labels(tree)
    out = []
    for blk in tree.iter("{*}TextBlock"):
        bb = _bbox(blk)
        if bb is None:
            continue
        rec = {"id": blk.get("ID"), "label": _block_label(blk, labels),
               "hpos": bb["HPOS"], "vpos": bb["VPOS"],
               "width": bb["WIDTH"], "height": bb["HEIGHT"]}
        if with_points:
            poly = blk.find("{*}Shape/{*}Polygon")
            rec["points"] = "" if poly is None else (poly.get("POINTS") or "")
        out.append(rec)
    return out


def zones(ref: str, root: Path = Path("."), store: str = FIGDIR,
          with_points: bool = False) -> list[dict]:
    """Every declared zone on one page of the **figure** track (`read_blocks`).

    `store` defaults to the human file, so a caller that does not ask cannot be handed a
    machine proposal.
    """
    return read_blocks(alto_for(ref, root, store), with_points=with_points)


#: The quarter turns, clockwise, that stand a picture upright.
TURNS = (0, 90, 180, 270)


def turns(ref: str, root: Path = Path("."), store: str = FIGDIR) -> dict[str, int]:
    """`{block id: turn}` for every box on a page that records one.

    **The record is ALTO's own `ROTATION`**, in degrees counterclockwise: a picture
    printed turned a quarter anticlockwise (its foot to the right, its caption beside it
    reading bottom-to-top) is `ROTATION="90"`. The clockwise turn that stands it up is
    the same number.

    **Absent and `0` are different statements.** Absent is "nobody has said"; `0` is a
    human saying the picture is upright as printed. Both crop the same.

    A value outside `TURNS` comes back as read (-1 if it is no number), never rounded to
    a quarter, and `validate_fig_page` errors on it.
    """
    p = alto_for(ref, root, store)
    if not p.exists():
        return {}
    out = {}
    for blk in etree.parse(str(p)).iter("{*}TextBlock"):
        raw = blk.get("ROTATION")
        if raw is None:
            continue
        try:
            out[blk.get("ID")] = int(float(raw))
        except ValueError:
            out[blk.get("ID")] = -1
    return out


def suggest_turns(ref: str, root: Path = Path(".")) -> dict[str, dict]:
    """`{picture id: {"turn", "why"}}`: the turn a picture's caption implies.

    **A proposal for the editor's eye and never a record.** Nothing writes it: a turn
    exists only once a human sets one, since a picture can stand upright beside a
    sideways caption.

    A caption box taller than it is wide is type set on its side, and `_gap` pairs one
    only to the picture's right, which is where "below" lands on a sheet turned a quarter
    anticlockwise. So the picture's foot is to the right and a quarter turn clockwise
    stands it up. A sideways caption on the left pairs with nothing and suggests nothing;
    the editor sets that turn by eye.
    """
    boxes = {b["id"]: b for b in zones(ref, root)}
    out = {}
    for f in paired(ref, root)["figures"]:
        c = boxes.get(f["caption_zone"])
        if c is not None and c["height"] > c["width"]:
            out[f["zone_id"]] = {"turn": 90, "why": "its caption is set on its side, "
                                 "to the right, reading bottom-to-top"}
    return out


def turn_census(refs: list[str] | None = None, root: Path = Path("."),
                tick: Callable | None = None) -> dict:
    """Every picture that records a turn or has one suggested, and how the two stand.

    `state` per picture: `open` — suggested, nobody has ruled; `ruled` — a human
    recorded a turn and nothing suggested one; `agrees` / `differs` — both, and
    whether they match. **`differs` is not a fault**: the human read the picture and
    outranks the suggestion; it is listed for a second look.

    `open_refs` is a work-list `zones edit` takes as it stands.
    """
    from .parallel import ptrack
    todo = [norm_ref(r) for r in refs] if refs else fig_refs(root)
    rows = []
    for ref in ptrack(todo, tick):
        ruled, hint = turns(ref, root), suggest_turns(ref, root)
        nums = {z: f["n"] for f in figure_boxes(ref, root) for z in f["zone_ids"]}
        for zid in sorted(set(ruled) | set(hint)):
            t, h = ruled.get(zid), hint.get(zid)
            state = ("open" if t is None else "ruled" if h is None
                     else "agrees" if t == h["turn"] else "differs")
            rows.append({"ref": ref, "zone": zone_suffix(zid),
                         "n": nums.get(zid) or "",
                         "turn": "" if t is None else t,
                         "suggested": "" if h is None else h["turn"],
                         "state": state})
    states = ("open", "ruled", "agrees", "differs")
    return {"pages": len(todo),
            **{s: sum(1 for r in rows if r["state"] == s) for s in states},
            "rows": rows,
            "open_refs": sorted({r["ref"] for r in rows if r["state"] == "open"})}


def fig_refs(root: Path = Path("."), store: str = FIGDIR) -> list[str]:
    """Every ref with a figure-track ALTO, in (part, scan index) order."""
    refs = []
    for p in page_files(root / store, ".xml", root):
        try:
            refs.append(ref_of(p.stem, root))
        except ValueError:
            continue
    return sorted(set(refs), key=parse_ref)


def alto_for(ref: str, root: Path = Path("."), store: str = FIGDIR) -> Path:
    return root / store / f"{stem_for(ref, root)}.xml"


def page_zones(ref: str, root: Path = Path(".")) -> list[dict]:
    """The boxes a page is **built** from (`readings.fig_source`): a human's, or a model's
    where the text publishes those.

    **A second name and not a new default**: what trains, scores, saves or gates the
    store says `zones`, which can only be `gt/fig/`, and only what builds or rasters a
    page says this. `page_alto` and `page_refs` are its file and its census."""
    from .readings import fig_source
    return zones(ref, root, fig_source(ref, root)[0])


def page_alto(ref: str, root: Path = Path(".")) -> Path:
    from .readings import fig_source
    return alto_for(ref, root, fig_source(ref, root)[0])


def page_refs(root: Path = Path(".")) -> list[str]:
    from .readings import LLM_FIGS
    refs = set(fig_refs(root))
    if figures_publish(root):
        refs |= set(fig_refs(root, LLM_FIGS))
    return sorted(refs, key=parse_ref)


def fig_dir(root: Path = Path("."), store: str = FIGDIR) -> Path:
    return root / store


# --- the store's own sidecars ----------------------------------------------
#
# All four live in `gt/fig/` and none may be shared with `gt/zones/`: an exemption filed
# against one store says nothing about the other, and one file for both would silence a
# check nobody ruled on.
TRAIN_LST = "_train.lst"
EVAL_LST = "_eval.lst"

# Two splits: the zone store's rulings that a leaf is not a text page (plates, maps,
# blanks) have no counterpart here, since plates are where figures *live*.
FIG_SPLITS = ("train", "eval")

RULE_EXEMPT_JSON = "_rule_exempt.json"
JOURNAL = "_journal.jsonl"
DEFAULT_SPLIT = "train"


def _lst_path(root: Path, split: str, store: str = FIGDIR) -> Path:
    return fig_dir(root, store) / {"train": TRAIN_LST, "eval": EVAL_LST}[split]


def _read_lst(p: Path) -> list[str]:
    if not p.exists():
        return []
    return [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines()
            if ln.strip()]


def load_splits(root: Path = Path("."), store: str = FIGDIR) -> dict[str, str]:
    """`{ref: "train"|"eval"}` over the two lists, `eval` winning a contradiction.

    **A listed ref need not name an existing file.** The lists carry the negatives too,
    and a negative is a ref with no `gt/fig/` ALTO. `assemble` synthesizes its empty
    region set; the store never holds one, because every reader takes an existing file as
    "this page has figures".
    """
    rank = {"train": 0, "eval": 1}
    out: dict[str, str] = {}
    for split in FIG_SPLITS:
        for name in _read_lst(_lst_path(root, split, store)):
            try:
                ref = ref_of(Path(name).stem, root)
            except ValueError:
                continue
            if ref not in out or rank[split] > rank[out[ref]]:
                out[ref] = split
    return out


def set_split(ref: str, split: str, root: Path = Path("."),
              store: str = FIGDIR) -> dict:
    """Put this page in exactly one of the two lists, removing it from both first."""
    if split not in FIG_SPLITS:
        raise ValueError(
            f"split must be one of {', '.join(FIG_SPLITS)}, not {split!r}")
    ref = norm_ref(ref)
    name = f"{stem_for(ref, root)}.xml"
    fig_dir(root, store).mkdir(parents=True, exist_ok=True)
    for which in FIG_SPLITS:
        p = _lst_path(root, which, store)
        entries = [e for e in _read_lst(p) if e != name]
        if which == split:
            entries.append(name)
        entries = sorted(set(entries),
                         key=lambda e: parse_ref(
                             ref_of(Path(e).stem, root)))
        write_atomic(p, "".join(e + "\n" for e in entries))
    return {"ref": ref, "split": split}


def load_rule_exempt(root: Path = Path("."),
                     store: str = FIGDIR) -> dict[str, dict[str, str]]:
    """`{ref: {rule_id: the ruling}}` — which warnings a page has been ruled on.

    The note is the point of the file: without it a considered ruling cannot be told from
    a keystroke.

    A legacy `[rule, ...]` list still loads, mapping to empty notes, and
    `validate_fig_page` reports an empty note as *unruled*.
    """
    data = read_rulings(fig_dir(root, store) / RULE_EXEMPT_JSON)
    out: dict[str, dict[str, str]] = {}
    for ref, v in data.items():
        if ref.startswith("_"):
            continue
        if isinstance(v, dict):
            out[ref] = {str(k): str(n or "") for k, n in v.items()}
        else:
            out[ref] = {str(r): "" for r in v}
    return out


RULE_EXEMPT_ABOUT = (
    "Figure-track warnings a human has ruled on, per page, each with the reason. "
    "An exempted rule STILL REPORTS, flagged and carrying its note — a warning "
    "that vanished when excused would leave no way to notice the excuse had "
    "outlived the page it was written for. An entry with an empty note is an "
    "exemption nobody wrote a reason for, and `fig check` says so."
)


def set_rule_exempt(ref: str, rules, root: Path = Path("."),
                    store: str = FIGDIR, require_note: bool = True) -> dict:
    """Record which warnings a human has accepted on this page, and why.

    `rules` is `{rule_id: note}`, and replaces the page's entry; empty removes it. A bare
    list has no reasons, so `require_note` refuses it unless it is empty. An exempted
    rule **still reports**, flagged, so that an excuse which has outlived its page can be
    noticed.
    """
    ref = norm_ref(ref)
    if not isinstance(rules, dict):
        rules = dict.fromkeys(rules or [], "")
    blank = sorted(r for r, note in rules.items() if not str(note).strip())
    if blank and require_note:
        raise ValueError(
            f"{ref}: no reason given for {', '.join(blank)}. An exemption without "
            "one records that somebody silenced a warning and nothing about why; "
            "see gt/fig/_rule_exempt.json's _about.")
    data = load_rule_exempt(root, store)
    if rules:
        data[ref] = {r: str(rules[r]) for r in sorted(rules)}
    else:
        data.pop(ref, None)
    p = fig_dir(root, store) / RULE_EXEMPT_JSON
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {"_about": RULE_EXEMPT_ABOUT}
    doc.update({k: data[k] for k in sorted(data, key=parse_ref)})
    write_atomic(p, json.dumps(doc, indent=2, sort_keys=False,
                               ensure_ascii=False) + "\n")
    return {"ref": ref, "rules": data.get(ref, {})}


# ---------------------------------------------------------- the segmenter
#
# The zone track's quartet, mirrored, except that **this model trains on the raw
# `scans/`**: `scans/w-figs-blotted/`, which zones-seg trains on, paints figures white.
# That is why the two are separate models.
#
# `data/` is the laid-out training set and its two `.lst` files, `model/` holds a run's
# checkpoints, and the base holds neither.
WORKDIR = train.FIG.workdir
DATADIR = train.FIG.datadir
RUNDIR = train.FIG.rundir
MODELDIR = train.FIG.modeldir
MODEL_NAME = train.FIG.model_name
DEFAULT_MODEL = train.FIG.default_model


def negative_refs(root: Path = Path(".")) -> dict[str, list[str]]:
    """Pages witnessed to have no figures, and the ones nothing can say about.

    A negative is **a keyed, non-exempt page whose ink check is clean, with no ink
    exemptions and no `gt/fig/` file**:

    - *keyed and non-exempt*: an exempt page has no zones, so the ink check never ran
      over it, and exempt pages are plates, where figures live. (An exempt plate with a
      `gt/fig/` file is an ordinary positive.)
    - *ink check clean*: the witness. Text zones account for every band of ink, so
      nothing is left for a figure to be.
    - *no ink exemptions*: a band ruled `not_type` reads clean while hiding exactly the
      ink a figure would be. Such a page is **unknown**, not negative.

    Returns `{"negative": [...], "unknown": [...]}`. The verdicts come from the derived
    `gt/zones/_ink_cache.json`, and a stale or absent entry is *unknown*: on a cold cache
    that is every page, so a caller must report the unknowns or its split would look like
    a small corpus's.
    """
    from . import zones as zn

    splits = zn.load_splits(root)
    negative, unknown = [], []
    for ref in zn.zone_refs(root):
        if zn.is_exempt(ref, root, splits) or alto_for(ref, root).exists():
            continue
        # None for a stale or absent verdict. A page with ink exemptions is `ruled`, not
        # `clean`, which is the no-exemptions clause.
        hit = zn.cached_ink(ref, root)
        (negative if hit and hit.get("state") == "clean" else unknown).append(ref)
    return {"negative": negative, "unknown": unknown}


def remark_eval(root: Path = Path("."), fraction: float = 0.20,
                commit: bool = False) -> dict:
    """Mint or extend the figure track's train/eval split.

    The universe is the positives (every page with a `gt/fig/` ALTO, exempt ones
    included) plus the witnessed negatives from `negative_refs`, whose `unknown` pages
    are neither trained on nor scored, and are reported.

    **Additive: an existing mark is never moved**, or the held-out set would drift.

    Stratified per part and spread by `zones._spread`, not taken from the front.
    """
    from .zones import _spread

    seen = load_splits(root, FIGDIR)
    neg = negative_refs(root)
    universe = sorted(set(fig_refs(root)) | set(neg["negative"]), key=parse_ref)
    fresh = [r for r in universe if r not in seen]

    by_part: dict[str, list[str]] = {}
    for r in fresh:
        by_part.setdefault(r.split("-")[0], []).append(r)
    picked: set[str] = set()
    for _part, refs in by_part.items():
        k = int(round(len(refs) * fraction))
        picked.update(_spread(refs, k))

    plan = {r: ("eval" if r in picked else "train") for r in fresh}
    out = {
        "positives": len(fig_refs(root)),
        "negatives": len(neg["negative"]),
        "unknown": len(neg["unknown"]),
        "already_marked": len(seen),
        "newly_marked": len(plan),
        "to_eval": sum(1 for v in plan.values() if v == "eval"),
        "committed": commit,
    }
    if neg["unknown"]:
        out["note"] = (
            f"{len(neg['unknown'])} pages have no usable ink verdict and are "
            "neither trained on nor scored — a page is a witnessed negative only "
            "when its ink check is clean and unexcused. Run `harness zones check "
            "--all --ink` if the cache is cold; "
            + " ".join(neg["unknown"][:8]))
    if not commit:
        out["preview"] = "nothing written — pass --commit"
        return out
    for ref, split in plan.items():
        set_split(ref, split, root)
    return out


def assemble(root: Path = Path("."), scratch: bool = False) -> dict:
    """Lay out `train/fig-seg/data/` for `ketos segtrain`, and report the command.

    ketos resolves a page's image through the ALTO's own
    `sourceImageInformation/fileName`, relative to the XML, so each page's file and
    its raster sit together under the name the ALTO already carries.

    **The raster is the raw `scans/` page, never the blot**, which paints this model's
    target white.

    **A negative page's ALTO is synthesized here and stored nowhere**: `gt/fig/` records
    "no figures" by having no file. kraken 7.0.3 accepts an ALTO with no regions as a
    page with none.
    """
    from .zones import SEGTRAIN_CMD, _runtime_flags, build_alto, raster_size

    work = root / DATADIR
    for p in sorted(work.glob("*")) if work.exists() else []:
        if p.is_file() or p.is_symlink():
            p.unlink()
    work.mkdir(parents=True, exist_ok=True)
    # See `zones.assemble`: kraken makes the output directory it is given, not its
    # parents, and the reported command has to run as printed.
    (root / RUNDIR).mkdir(parents=True, exist_ok=True)

    splits = load_splits(root, FIGDIR)
    lists: dict[str, list[str]] = {"train": [], "eval": []}
    positives = synthesized = 0
    missing: list[str] = []
    for ref, split in sorted(splits.items(), key=lambda kv: parse_ref(kv[0])):
        scan = paths.scan_for(ref, root)
        if not scan.exists():
            missing.append(ref)
            continue
        name = f"{stem_for(ref, root)}"
        img = work / f"{name}.png"
        if not img.exists():
            img.symlink_to(scan.resolve())
        xml = work / f"{name}.xml"
        src = alto_for(ref, root)
        if src.exists():
            if not xml.exists():
                xml.symlink_to(src.resolve())
            positives += 1
        else:
            build_alto(ref, [], raster_size(ref, root), id_prefix="fig_", root=root).write(
                str(xml), xml_declaration=True, encoding="UTF-8",
                standalone=None, pretty_print=True)
            synthesized += 1
        # Relative and unresolved: resolving follows the symlink back to `gt/fig/` and
        # silently trains on the store instead of the work dir.
        lists[split].append(f"{DATADIR}/{name}.xml")

    for split, names in lists.items():
        (work / f"{split}.lst").write_text(
            "".join(n + "\n" for n in names), encoding="utf-8")

    device, workers = _runtime_flags()
    base_note = ""
    if scratch:
        load, base = "", "scratch (asked for)"
    elif shared(root, DEFAULT_MODEL).exists():
        # The project's own figure model already has the right class map, so no
        # `--resize`, which permutes an output layer.
        load, base = f" -i {shared_rel(root, DEFAULT_MODEL)}", DEFAULT_MODEL
    elif shared(root, "models/blla.mlmodel").exists():
        load, base = (f" -i {shared_rel(root, 'models/blla.mlmodel')} --resize new",
                      "models/blla.mlmodel")
    else:
        # A from-scratch run nobody asked for has to be announced.
        load, base = "", "scratch (no base model found)"
        base_note = ("no models/blla.mlmodel and no installed figure model, so "
                     "the reported command trains from random init — pass "
                     "--scratch to mean that deliberately")
    out = {
        "work": str(work), "train": len(lists["train"]), "eval": len(lists["eval"]),
        "positives": positives, "negatives": synthesized,
        "base": base,
        "missing_raster": missing,
        "command": SEGTRAIN_CMD.format(
            device=device, workers=workers, load=load, work=DATADIR,
            out=f"{RUNDIR}/{train.next_run(train.FIG, root)}"),
    }
    notes = [n for n in (base_note,
                         "pages with no raster were left out of both lists"
                         if missing else "") if n]
    if notes:
        out["note"] = "; ".join(notes)
    return out


def predict(refs: list[str], root: Path = Path("."),
            model_path: str | Path | None = None, device: str = "auto",
            force: bool = False, tick=None) -> list[dict]:
    """Run the figure segmenter over pages and write raw ALTO into `mz/fig/`.

    Input is the **raw scan**, which the model was trained on, not the blot `zones
    predict` reads. **No exempt skip**: plates are exempt in the zone track and are
    where figures live.

    A page already written is skipped without `force`: its `ProcessingStep` is the only
    witness to what wrote it.
    """
    from .zones import load_segmenter

    model_path = model_path or DEFAULT_MODEL
    # kraken takes a real device, never `auto`.
    if device == "auto":
        import torch
        device = "cuda:0" if torch.cuda.is_available() else "cpu"
    from .parallel import ptrack

    net, sha = None, ""
    out = []
    # Every ref counts towards the bar, the skips included.
    for ref in ptrack(refs, tick):
        ref = norm_ref(ref)
        dest = alto_for(ref, root, MZFIGDIR)
        scan = paths.scan_for(ref, root)
        if not scan.exists():
            out.append({"ref": ref, "wrote": False, "note": "no raster"})
            continue
        if dest.exists() and not force:
            out.append({"ref": ref, "wrote": False, "note": "exists; --force"})
            continue
        if net is None:
            net, sha = load_segmenter(model_path, root)
        out.append(_predict_one(ref, root, net, device, model_path, sha, dest))
    return out


def _predict_one(ref, root, net, dev, model_path, sha, dest) -> dict:
    from kraken import blla
    from PIL import Image

    from .zones import build_alto

    with Image.open(paths.scan_for(ref, root)) as s:
        page = s.convert("RGB")
    seg = blla.segment(page, model=net, device=dev)
    blocks = [{"label": label,
               "x0": min(p[0] for p in g.boundary),
               "x1": max(p[0] for p in g.boundary),
               "y0": min(p[1] for p in g.boundary),
               "y1": max(p[1] for p in g.boundary)}
              for label, group in (seg.regions or {}).items()
              for g in group if label in (GRAPHIC, FIGDESC)]
    dest.parent.mkdir(parents=True, exist_ok=True)
    tree = build_alto(ref, blocks, page.size, id_prefix="mzfig_", root=root)
    # `kind="model"` is what tells this page from `propose_from_pdf`'s `rule`.
    desc = tree.getroot().find("{*}Description")
    desc.append(provenance.alto_processing(provenance.Producer(
        step="harness fig predict", label="figure segmentation",
        kind="model", version=provenance.kraken_version(),
        model=str(model_path), sha256=sha, device=dev,
        # The raw scan; the zone segmenter's input is the blot.
        inputs={"raster": f"scans/{stem_for(ref, root)}.png"})))
    tmp = tmp_for(dest)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8",
               standalone=None, pretty_print=True)
    tmp.replace(dest)
    return {"ref": ref, "wrote": True,
            "figures": sum(1 for b in blocks if b["label"] == GRAPHIC),
            "captions": sum(1 for b in blocks if b["label"] == FIGDESC)}


def propose_from_pdf(refs: list[str], root: Path = Path("."),
                     force: bool = False,
                     tick: Callable | None = None) -> list[dict]:
    """Write `mz/fig/` proposals from the source PDF's own image placements.

    `predict` writes the same store from the figure segmenter; this writes it from the
    scanner's MRC segmentation, which parted photograph from type when the book was
    digitised. The two are different kinds of witness, and the file's processing step is
    the only record of which one spoke, so an existing page is skipped without `force`.

    **`GraphicZone` only.** The PDF layer says nothing about captions, so a
    `GraphicZone-FigDesc` here would be a claim the source does not make.

    `zones_ui._fig_state` shows `mz/fig/` only where `gt/fig/` has no file, so on a keyed
    book these stay invisible.

    **Writes master-space coordinates**, the manifest's, and declares them in the `Page`
    box. `gt/fig/` shares that space only where `scans/` is cut from the master.
    """
    from .parallel import ptrack
    from .zones import build_alto

    manifest = pdf_images(root)
    out = []
    for ref in ptrack(refs, tick):
        ref = norm_ref(ref)
        entry = manifest.get(ref) or {}
        images = entry.get("images") or []
        if not images:
            out.append({"ref": ref, "wrote": False, "figures": 0,
                        "note": "no photographs in the manifest"})
            continue
        dest = alto_for(ref, root, MZFIGDIR)
        if dest.exists() and not force:
            out.append({"ref": ref, "wrote": False, "figures": 0,
                        "note": "exists; --force"})
            continue
        m = entry["master"]
        blocks = [{"label": GRAPHIC, "x0": im["rect"][0], "y0": im["rect"][1],
                   "x1": im["rect"][2], "y1": im["rect"][3]} for im in images]
        dest.parent.mkdir(parents=True, exist_ok=True)
        tree = build_alto(ref, blocks, (m["w"], m["h"]), id_prefix="mzfig_", root=root)
        desc = tree.getroot().find("{*}Description")
        # A rule over the manifest, not a model's guess.
        desc.append(provenance.alto_processing(provenance.Producer(
            step="harness fig propose", label="embedded-image placement",
            kind="rule", version=f"harness {PROPOSE_VERSION}",
            inputs={"manifest": PDF_IMAGES})))
        tmp = tmp_for(dest)
        tree.write(str(tmp), xml_declaration=True, encoding="UTF-8",
                   standalone=None, pretty_print=True)
        tmp.replace(dest)
        out.append({"ref": ref, "wrote": True, "figures": len(blocks),
                    "note": ""})
    return out


def _assignment(ref: str, root: Path) -> tuple:
    """Which caption belongs to which picture, and nothing else about the page.

    Not `paired`'s `index`, a top-to-bottom ordinal that rightly moves when a box grows
    upward past its neighbour (`1-167`) and says nothing about whose caption is whose.
    """
    p = paired(ref, root)
    return (tuple(sorted((f["zone_id"], f["caption_zone"]) for f in p["figures"])),
            tuple(sorted(p["unpaired_captions"])))


def extend_to_rects(ref: str, root: Path = Path("."),
                    max_growth: float | None = None,
                    commit: bool = False) -> dict:
    """Grow keyed pictures to cover the photograph the source separated out.

    **Union only, never intersection.** A box that stops inside the photograph leaves an
    antialiased rim the blot then paints around. A box *larger* than its rect is left as
    it is: rules, lettering or a plate border may lie outside the photograph, and
    contracting would uncover them.

    **Only a clean 1:1 pair is ever touched.** One photograph can span several keyed
    boxes, a figure the book letters *a, b, c* under one caption; unioning each part with
    the whole rect would make them duplicates, and dividing the rect would invent
    boundaries. Those are reported as out of scope, for a human with the editor.

    **`max_growth` is required to write, and is the caller's number**: the largest area
    increase, as a fraction, this run may apply to any one box. A box that would grow
    more is refused and counted; `growth` reports what each would gain. `None` means
    report only. (On Bogoras: p50 +0.59 %, p90 +1.74 %, max +9.81 %.)

    **The caption assignment must not move** (`_assignment`): `_gap` pairs by distance,
    so growing a picture moves it toward a caption. A page where it does is put back.
    """
    ref = norm_ref(ref)
    rep: dict = {"ref": ref, "grew": 0, "unchanged": 0, "out_of_scope": 0,
                 "over": 0, "growth": [], "wrote": False, "note": ""}
    entry = pdf_images_for(ref, root)
    if not (entry.get("images") or []):
        return rep
    path = alto_for(ref, root)
    if not path.exists():
        rep["note"] = "no figure ALTO"
        return rep
    pw, ph = _page_box(path)
    rects, space = _rects_in(entry, pw, ph)
    if not space:
        rep["note"] = f"page box {pw}x{ph} is in neither known space"
        return rep

    blocks = read_blocks(path)
    pics = [b for b in blocks if b["label"] == GRAPHIC]
    boxes = {b["id"]: [b["hpos"], b["vpos"], b["hpos"] + b["width"],
                       b["vpos"] + b["height"]] for b in pics}

    def area(b) -> int:
        return max(1, (b[2] - b[0]) * (b[3] - b[1]))

    grown: dict[str, list[int]] = {}
    for r in rects:
        hit = [i for i, box in boxes.items() if _overlaps(r, tuple(box))]
        if len(hit) != 1:
            rep["out_of_scope"] += 1
            continue
        bid = hit[0]
        if sum(1 for r2 in rects if _overlaps(r2, tuple(boxes[bid]))) != 1:
            rep["out_of_scope"] += 1
            continue
        box = boxes[bid]
        union = [min(box[0], r[0]), min(box[1], r[1]),
                 max(box[2], r[2]), max(box[3], r[3])]
        if union == box:
            rep["unchanged"] += 1
            continue
        growth = area(union) / area(box) - 1.0
        rep["growth"].append({"id": bid, "pct": round(growth * 100, 2),
                              "from": list(box), "to": union})
        if max_growth is not None and growth > max_growth:
            rep["over"] += 1
            continue
        grown[bid] = union

    rep["grew"] = len(grown)
    if not grown or not commit or max_growth is None:
        return rep

    before = _assignment(ref, root)
    out_blocks = []
    for b in blocks:
        x0, y0, x1, y1 = (grown[b["id"]] if b["id"] in grown else
                          [b["hpos"], b["vpos"], b["hpos"] + b["width"],
                           b["vpos"] + b["height"]])
        out_blocks.append({"id": b["id"], "label": b["label"],
                           "x0": x0, "y0": y0, "x1": x1, "y1": y1})
    save_figs(ref, out_blocks, root)
    after = _assignment(ref, root)
    if after != before:
        # Put it back: whose caption is whose is a claim about the book.
        save_figs(ref, [{"id": b["id"], "label": b["label"], "x0": b["hpos"],
                         "y0": b["vpos"], "x1": b["hpos"] + b["width"],
                         "y1": b["vpos"] + b["height"]} for b in blocks], root)
        rep["grew"] = 0
        rep["note"] = "refused: this would change which caption goes with which "\
                      "picture"
        return rep
    rep["wrote"] = True
    return rep


def extend_all(refs: list[str] | None = None, root: Path = Path("."),
               max_growth: float | None = None, commit: bool = False,
               tick: Callable | None = None) -> list[dict]:
    """`extend_to_rects` over a set of pages, reporting only what it touched."""
    from .parallel import ptrack

    refs = refs if refs is not None else sorted(pdf_images(root))
    out = []
    for ref in ptrack(refs, tick):
        rec = extend_to_rects(ref, root, max_growth=max_growth, commit=commit)
        if rec["grew"] or rec["out_of_scope"] or rec["over"] or rec["note"]:
            out.append(rec)
    return out


def _iou(a: dict, b: dict) -> float:
    ox = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    oy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    if ox <= 0 or oy <= 0:
        return 0.0
    inter = ox * oy
    ua = (a["x1"] - a["x0"]) * (a["y1"] - a["y0"])
    ub = (b["x1"] - b["x0"]) * (b["y1"] - b["y0"])
    return inter / (ua + ub - inter)


def score(root: Path = Path("."), model_path: str | Path | None = None,
          min_iou: float = 0.5) -> dict:
    """Compare `mz/fig/` against `gt/fig/`, per split and per class, never blended.

    **Matched by area overlap**, not by y as zones are, which would call two side-by-side
    pictures one match. Each true box in turn takes its best unused prediction at
    `min_iou` or better.

    **Pictures and captions are scored separately**, or a model that finds every picture
    and no caption would hide in one figure.

    **Negatives are their own bucket**: `spurious_on_empty` counts boxes predicted on a
    page witnessed to have none, which the per-class precision leaves out.

    Never averaged over splits: agreement on trained-on pages is the editor's own
    judgement read back. `model_path` is only named in the report; what is scored is
    whatever `mz/fig/` holds.
    """
    splits = load_splits(root, FIGDIR)
    rows: dict[str, dict] = {}
    for split in FIG_SPLITS:
        refs = [r for r, s in splits.items() if s == split]
        acc = {"pages": 0, "empty_pages": 0, "spurious_on_empty": 0}
        for label in (GRAPHIC, FIGDESC):
            acc[label] = {"truth": 0, "predicted": 0, "matched": 0}
        for ref in sorted(refs, key=parse_ref):
            pred_path = alto_for(ref, root, MZFIGDIR)
            if not pred_path.exists():
                continue
            acc["pages"] += 1
            truth = [{"label": b["label"], "x0": b["hpos"], "y0": b["vpos"],
                      "x1": b["hpos"] + b["width"], "y1": b["vpos"] + b["height"]}
                     for b in zones(ref, root)]
            pred = [{"label": b["label"], "x0": b["hpos"], "y0": b["vpos"],
                     "x1": b["hpos"] + b["width"], "y1": b["vpos"] + b["height"]}
                    for b in read_blocks(pred_path)]
            if not truth:
                acc["empty_pages"] += 1
                acc["spurious_on_empty"] += len(pred)
                continue
            for label in (GRAPHIC, FIGDESC):
                t = [b for b in truth if b["label"] == label]
                p = [b for b in pred if b["label"] == label]
                acc[label]["truth"] += len(t)
                acc[label]["predicted"] += len(p)
                used = set()
                for tb in t:
                    best, bi = 0.0, -1
                    for i, pb in enumerate(p):
                        if i in used:
                            continue
                        v = _iou(tb, pb)
                        if v > best:
                            best, bi = v, i
                    if best >= min_iou:
                        used.add(bi)
                        acc[label]["matched"] += 1
        for label in (GRAPHIC, FIGDESC):
            a = acc[label]
            a["recall"] = round(100 * a["matched"] / a["truth"], 1) if a["truth"] else None
            a["precision"] = (round(100 * a["matched"] / a["predicted"], 1)
                              if a["predicted"] else None)
        rows[split] = acc
    return {"model": str(model_path or DEFAULT_MODEL), "min_iou": min_iou,
            "splits": rows}


def install_model(checkpoint: str | Path, root: Path = Path("."),
                  name: str = MODEL_NAME, commit: bool = False,
                  device: str = "auto") -> dict:
    """Score a checkpoint, refuse a swapped class map, then install it.

    `zones.install_model`'s shape: the checks run before anything is copied, and the
    manifest is written before the weights.

    The swap test is there because `--resize new` renumbers the output layer, and a model
    whose two channels are exchanged scores plausibly on counts while being wrong about
    every box.
    """
    import shutil

    from .zones import _kraken_version, _model_sha256, corpus_digest

    src = Path(checkpoint)
    if not src.is_absolute():
        src = root / src
    if not src.exists():
        raise FileNotFoundError(f"no checkpoint at {checkpoint}")

    work = root / DATADIR
    lists = {s: work / f"{s}.lst" for s in FIG_SPLITS}
    missing = [s for s, p in lists.items() if not p.exists()]
    if missing:
        raise FileNotFoundError(
            f"{DATADIR}/{missing[0]}.lst is gone, so the split this run consumed "
            "cannot be frozen beside the model — re-run `harness train assemble fig` "
            "before installing, or the scores would belong to a split nobody kept")

    sc = score(root, src)
    swapped = _swap_check(sc)
    out = {"checkpoint": str(checkpoint), "name": name, "committed": False,
           "swapped_map": swapped, "scores": sc["splits"]}
    if swapped:
        out["note"] = ("the two classes look swapped — captions scoring as "
                       "pictures and the reverse. Not installed")
        return out
    if not commit:
        out["note"] = "preview only — pass --commit to install"
        return out

    dest_dir = shared(root, MODELDIR)
    refuse_another_texts(dest_dir / f"{name}.json", root)
    dest_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "name": name,
        "model": f"{MODELDIR}/{name}{src.suffix}",
        "installed_from": str(checkpoint),
        "sha256": _model_sha256(src),
        "text": stem(root),
        "corpus_digest": corpus_digest(root, store=FIGDIR),
        "kraken": _kraken_version(),
        "trained_on": "scans/ (raw) — the blot paints this model's target white",
        "scores": sc["splits"],
    }
    (dest_dir / f"{name}.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for s, p in lists.items():
        shutil.copy(p, dest_dir / f"{name}.{s}.lst")
    shutil.copy(src, dest_dir / f"{name}{src.suffix}")
    out["committed"] = True
    out["path"] = f"{MODELDIR}/{name}{src.suffix}"
    return out


def _swap_check(sc: dict) -> bool:
    """Do the two classes look swapped: plenty predicted on `train`, nothing matched?

    Read off `train`, where the model has seen the answer. The two-class case of `zones`'
    permutation refusal.
    """
    t = sc["splits"].get("train") or {}
    g, d = t.get(GRAPHIC) or {}, t.get(FIGDESC) or {}
    if not g.get("truth") or not d.get("truth"):
        return False
    straight = (g.get("matched", 0) + d.get("matched", 0))
    return straight == 0 and (g.get("predicted", 0) + d.get("predicted", 0)) > 0




def migrate_page(ref: str, root: Path = Path("."),
                 store: str = FIGDIR) -> dict:
    """One page reduced to bounding boxes with `fig_` ids. Computes, writes nothing.

    Returns `{ref, blocks, remap, before, after, size}`: `blocks` ready for `build_alto`,
    `remap` the old-to-new suffix map for the page's **FigDesc** blocks alone, since
    those are the ones a caption is keyed by, and `before`/`after` the sorted geometry,
    which the caller asserts equal. Every reader takes the bbox and not the polygon, so
    the reduction must change no reader's answer.
    """
    from .zones import raster_size

    ref = norm_ref(ref)
    blocks = read_blocks(alto_for(ref, root, store))
    geom = sorted((b["label"], b["hpos"], b["vpos"], b["width"], b["height"])
                  for b in blocks)

    ordered = sorted(blocks, key=lambda b: (b["vpos"], b["hpos"]))
    out, remap = [], {}
    for i, b in enumerate(ordered, start=1):
        new_id = f"fig_{ref}_{i:03d}"
        if b["label"] == FIGDESC:
            remap[zone_suffix(b["id"])] = f"{i:03d}"
        out.append({"id": new_id, "label": b["label"],
                    "x0": b["hpos"], "y0": b["vpos"],
                    "x1": b["hpos"] + b["width"],
                    "y1": b["vpos"] + b["height"]})

    return {"ref": ref, "blocks": out, "remap": remap, "before": geom,
            "after": sorted((b["label"], b["x0"], b["y0"],
                             b["x1"] - b["x0"], b["y1"] - b["y0"]) for b in out),
            "size": raster_size(ref, root)}


def migrate_store(root: Path = Path("."), commit: bool = False) -> dict:
    """Reduce every page of `gt/fig/` to boxes and re-mint its ids.

    Report by default; `--commit` writes. Refuses the whole run if any page's geometry
    would change.
    """
    from .zones import build_alto

    pages, drift, changed = [], [], 0
    for ref in fig_refs(root):
        m = migrate_page(ref, root)
        if m["before"] != m["after"]:
            drift.append(ref)
        changed += len(m["remap"])
        pages.append(m)

    out = {"pages": len(pages), "blocks": sum(len(p["blocks"]) for p in pages),
           "captions": changed, "geometry_drift": drift, "committed": False}
    if drift:
        out["note"] = ("geometry changed on these pages — the reduction must be "
                       "the bbox every reader already computes, and is not")
        return out
    if not commit:
        out["note"] = "preview only — pass --commit to write"
        return out

    for p in pages:
        tree = build_alto(p["ref"], p["blocks"], p["size"], id_prefix="fig_", root=root)
        tree.write(str(alto_for(p["ref"], root)), xml_declaration=True,
                   encoding="UTF-8", standalone=None, pretty_print=True)
    out["committed"] = True
    return out


def validate_fig_page(ref: str, root: Path = Path("."), cfg: dict | None = None,
                      store: str = FIGDIR) -> dict:
    """Check one page of the figure store: mechanical errors, configured warnings.

    An **error** is a fault no reading of the page could excuse; a **warning** is a
    domain expectation about *this book*, configurable, exemptable, and never gating
    (`zones.validate_page`'s division).

    The errors: a label this store does not declare; a box off the raster; a polygon that
    is not the rectangle its bbox claims, since every reader takes the bbox; a `ROTATION`
    that is not a quarter turn or sits on a caption; an exemption from a rule the config
    does not declare; and an unexcused photograph no picture touches (`fig_ink`).
    Everything else is a warning (`zones_config.fig_warnings`).
    """
    from . import zones_config as zc
    from .zones import _is_rectangle, raster_size

    cfg = cfg or zc.load_config(root)
    ref = norm_ref(ref)
    figs_cfg = cfg.get("figures") or {}
    declared = {t["label"] for t in zc.fig_types(cfg)}

    path = alto_for(ref, root, store)
    blocks = read_blocks(path, with_points=True)
    turned = turns(ref, root, store)
    errors: list[dict] = []

    def err(rule: str, detail: str):
        errors.append({"rule": rule, "detail": detail})

    try:
        page_w, page_h = raster_size(ref, root)
    except (FileNotFoundError, OSError):
        page_w = page_h = 0

    for b in blocks:
        x0, y0 = b["hpos"], b["vpos"]
        x1, y1 = x0 + b["width"], y0 + b["height"]
        if b["label"] not in declared:
            err("undeclared-label",
                f"{b['id']} carries {b['label']!r}, which this store does not "
                f"declare ({', '.join(sorted(declared))})")
        if page_w and (x0 < 0 or y0 < 0 or x1 > page_w or y1 > page_h):
            err("off-raster",
                f"{b['id']} spans {x0},{y0}..{x1},{y1} on a {page_w}x{page_h} page")
        if not _is_rectangle(b.get("points", ""), x0, y0, x1, y1):
            err("not-a-rectangle",
                f"{b['id']}'s polygon is not the rectangle its bbox claims — this "
                "store carries boxes, and every reader of it takes the bbox")
        t = turned.get(b["id"])
        if t is not None and (t not in TURNS or b["label"] != GRAPHIC):
            err("bad-turn",
                f"{b['id']} ({b['label']}) records ROTATION {t}; a turn is one of "
                f"{', '.join(map(str, TURNS))}, on a picture only")

    pics = [b for b in blocks if b["label"] == GRAPHIC]
    exempt = load_rule_exempt(root, store).get(ref, {})
    warnings = zc.fig_warnings(cfg, blocks, exempt)
    known = {r["id"] for r in (figs_cfg.get("rules") or [])}
    for r in exempt:
        if r not in known:
            err("unknown-exemption",
                f"{ref} exempts {r!r}, which is not a rule this config declares")
    # An exemption carrying no reason still excuses, since the human did rule, but is
    # itself reported.
    unruled = sorted(r for r, note in exempt.items() if not str(note).strip())
    for r in unruled:
        warnings.append({"rule": "unruled-exemption", "exempted": False,
                         "detail": f"{ref} exempts {r!r} with no reason recorded"})

    # The two manifest rules. Here and not in `zc.fig_warnings`, which is pure over the
    # page's own blocks, because they read `data/pdf_images.json`.
    ink = fig_ink(ref, root, store) if UNACCOUNTED_RULE in known else None
    if ink and ink["state"] in ("unaccounted", "ruled"):
        detail = (
            f"{len(ink['uncovered'])} of {ink['rects']} photograph(s) the source "
            f"separates out are overlapped by no GraphicZone: "
            + "; ".join(f"{r[0]},{r[1]}..{r[2]},{r[3]}" for r in ink["uncovered"])
            + (f" ({ink['note']})" if ink["note"] else ""))
        if ink["state"] == "unaccounted":
            err(UNACCOUNTED_RULE, detail)
        else:
            # Excused, and **still reported** (`set_rule_exempt`), as a flagged warning,
            # since the error channel has no exempted lane.
            warnings.append({"rule": UNACCOUNTED_RULE,
                             "detail": _ruled(detail, exempt, UNACCOUNTED_RULE),
                             "exempted": True})
    if ink and OUTSIDE_RULE in known:
        for o in ink["outside"]:
            base = (f"{o['share'] * 100:.1f}% of the photograph at "
                    f"{o['rect'][0]},{o['rect'][1]}..{o['rect'][2]},"
                    f"{o['rect'][3]} lies outside every keyed picture")
            warnings.append({
                "rule": OUTSIDE_RULE,
                "detail": _ruled(base, exempt, OUTSIDE_RULE),
                "exempted": OUTSIDE_RULE in exempt})

    return {
        "ref": ref, "keyed": path.exists(), "blocks": len(blocks),
        "figures": len(pics),
        "captions": sum(1 for b in blocks if b["label"] == FIGDESC),
        "split": load_splits(root, store).get(ref) or "",
        "errors": errors,
        "warnings": [w for w in warnings if not w["exempted"]],
        "exempted": [w for w in warnings if w["exempted"]],
    }


def save_figs(ref: str, blocks: list[dict], root: Path = Path("."),
              split: str | None = None, rules: list[str] | None = None,
              stamp: str | None = None, drop_text: bool = False) -> dict:
    """Write one page's figure and caption boxes, atomically, and record the save.

    `blocks` are `{label, x0, y0, x1, y1}` and optionally `id` and `turn`. The durability
    shape is `save_zones`': copy to `.prev`, write `.tmp`, `replace()`, append to an
    append-only journal.

    **An id that arrives is kept, never re-minted by position** as the zone store does. A
    block id's last field is the key its caption text is filed under, so re-minting would
    silently hand every caption below an inserted figure to the wrong picture, and
    `harness corpus figures`, which compares *sets* of suffixes, would come back clean.

    **An empty page is refused**: the store says "no figures here" by having no file, and
    every reader takes an empty ALTO as the opposite. Withdrawal is `delete_figs`, which
    the message names because a human deleting a page's last box in the editor arrives
    here.

    Raises too on a label outside the figure track, on a turn that is not a quarter or is
    on a caption, and, without `drop_text`, on losing a block that holds caption text.
    """
    from .zones import build_alto, raster_size

    ref = norm_ref(ref)
    if not blocks:
        raise ValueError(
            f"{ref} has no figure boxes, and an empty figure ALTO would mean the "
            "opposite of what it says: absence of the file is how this store "
            "records 'no figures on this page', and every reader of it — the "
            "reader dispatch survey, the blot, the dropped-line detector — takes "
            "an existing file as 'this page has figures'. If the page has none, "
            f"withdraw it: `harness fig delete {ref} --commit`.")
    for b in blocks:
        if b["label"] not in (GRAPHIC, FIGDESC):
            raise ValueError(
                f"{ref} carries {b['label']!r}, which is not a figure-track label. "
                f"This store declares {GRAPHIC} and {FIGDESC} and nothing else; a "
                "body-text zone belongs in `gt/zones/`.")
        t = b.get("turn")
        if t is not None and (t not in TURNS or b["label"] != GRAPHIC):
            raise ValueError(
                f"{ref}: a turn of {t!r} on a {b['label']} box. A turn is one of "
                f"{', '.join(map(str, TURNS))} and only a picture carries one — a "
                "caption is carried as text, which has no orientation to record.")

    p = alto_for(ref, root)

    # Mint the missing ids here and not in `build_alto`, counting up from the highest on
    # disk as well as in this batch: a number freed by this very save must not be reused,
    # or whatever is keyed by it would attach to a new picture. Across saves this is no
    # guarantee: a block deleted in one and another added in the next can share a number.
    from .zones import _id_ordinal
    on_disk = [b["id"] for b in read_blocks(p)] if p.exists() else []
    nxt = max((_id_ordinal(i) for i in
               on_disk + [b.get("id") or "" for b in blocks]), default=0) + 1
    blocks = [dict(b) for b in blocks]
    for b in sorted(blocks, key=lambda b: (b["y0"], b["x0"])):
        if not b.get("id"):
            b["id"] = f"fig_{ref}_{nxt:03d}"
            nxt += 1

    # **The caption text is read off the old file and carried across the rebuild**, by
    # block id and never by position. `build_alto` mints a whole ALTO from geometry, so
    # without this a geometry save would silently delete every ratified caption.
    held = {}
    if p.exists():
        old = etree.parse(str(p))
        old_labels = _labels(old)
        held = {blk.get("ID"): lines
                for blk in old.iter("{*}TextBlock")
                if _block_label(blk, old_labels) == FIGDESC
                and (lines := block_text(blk))}
    keeping = {b.get("id") for b in blocks}
    dropped = sorted(k for k in held if k not in keeping)
    if dropped and not drop_text:
        raise ValueError(
            f"{ref}: this save drops {len(dropped)} block(s) that hold ratified "
            f"caption text ({', '.join(dropped[:4])}). Withdrawing a picture is "
            f"`fig delete`; withdrawing a caption whose text a human ruled on is "
            f"not something a geometry save should do silently. Pass "
            f"`drop_text=True` if that is really meant.")

    # **A turn is carried the same way.** A box without a `turn` key keeps the one on disk,
    # so that a geometry-only caller cannot erase a human's ruling; `turn: None` says
    # "nobody has ruled", which is how the editor takes one back.
    on_disk_turns = turns(ref, root) if p.exists() else {}
    turn_of = {b["id"]: (b["turn"] if "turn" in b else on_disk_turns.get(b["id"]))
               for b in blocks}

    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    tree = build_alto(ref, blocks, raster_size(ref, root), id_prefix="fig_", root=root)
    labels = _labels(tree)
    for blk in tree.iter("{*}TextBlock"):
        lines = held.get(blk.get("ID"))
        if lines and _block_label(blk, labels) == FIGDESC:
            _add_text_line(blk, lines)
        t = turn_of.get(blk.get("ID"))
        if t is not None and _block_label(blk, labels) == GRAPHIC:
            blk.set("ROTATION", str(t))

    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
    tmp = tmp_for(p)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8",
               standalone=None, pretty_print=True)
    tmp.replace(p)

    if rules is not None:
        set_rule_exempt(ref, rules, root)
    marked = load_splits(root).get(ref)
    if split is not None:
        set_split(ref, split, root)
    elif marked is None:
        set_split(ref, DEFAULT_SPLIT, root)

    counts: dict[str, int] = {}
    for b in blocks:
        counts[b["label"]] = counts.get(b["label"], 0) + 1
    with (fig_dir(root) / JOURNAL).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "ref": ref,
                             "blocks": len(blocks), "labels": counts,
                             "split": split or marked or DEFAULT_SPLIT},
                            ensure_ascii=False) + "\n")
    return {"ref": ref, "path": str(p), "blocks": len(blocks),
            "figures": counts.get(GRAPHIC, 0), "captions": counts.get(FIGDESC, 0),
            "split": split or marked or DEFAULT_SPLIT}


def delete_figs(ref: str, root: Path = Path("."), commit: bool = False,
                stamp: str | None = None) -> dict:
    """Withdraw a page from the figure store: its file, its split mark, its rules.

    The only way to say "this page has no figures after all", since `save_figs` refuses an
    empty page. Writes only with `commit`, and keeps a `.prev` and a journal line as a
    save does.

    **A deleted page's captions go with it**, the text living on the blocks; the report
    counts them as `captions_orphaned`.
    """
    ref = norm_ref(ref)
    p = alto_for(ref, root)
    splits = load_splits(root)
    rules = load_rule_exempt(root).get(ref, {})
    blocks = read_blocks(p) if p.exists() else []
    caps = sum(1 for b in blocks if b["label"] == FIGDESC)

    out = {"ref": ref, "path": str(p), "exists": p.exists(),
           "blocks": len(blocks), "captions_orphaned": caps,
           "split": splits.get(ref) or "", "rule_exemptions": " ".join(rules),
           "committed": commit}
    if not p.exists():
        out["note"] = "nothing to delete"
        return out
    if not commit:
        out["note"] = "preview only — pass --commit to delete"
        return out

    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
    p.unlink()
    for which in FIG_SPLITS:
        lst = _lst_path(root, which)
        entries = [e for e in _read_lst(lst) if e != f"{stem_for(ref, root)}.xml"]
        if lst.exists():
            write_atomic(lst, "".join(e + "\n" for e in entries))
    if rules:
        set_rule_exempt(ref, [], root)
    with (fig_dir(root) / JOURNAL).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "ref": ref, "deleted": True,
                             "blocks": len(blocks),
                             "captions_orphaned": caps}, ensure_ascii=False) + "\n")
    return out


# Adjudication keywords that may open a reading's `@note`. `TERMINAL_KEYWORDS` close the
# question; the rest mark work outstanding. Longest first, so that a prefix match cannot
# shadow a longer keyword.
NOTE_KEYWORDS = (
    "CONFLICT WITH THE LIST OF ILLUSTRATIONS",
    "KEYING REQUIRED",
    "ZONE TOO SMALL",
    "ZONE MISPLACED",
    "VERBATIM",
    "MISPRINT",
)
TERMINAL_KEYWORDS = ("VERBATIM", "MISPRINT")


def _page_readings(ref: str, root: Path) -> dict[str, dict]:
    """One page's captions, off the file `readings.fig_source` names. `{}` for a page with
    none. A model's carry `resp`.
    """
    from .readings import GT_FIGS, LLM_FIGS, LLM_RANK, fig_source
    store = fig_source(ref, root)[0]
    out = _caption_text(ref, root, store)
    if store == LLM_FIGS:
        return {k: v | {"resp": LLM_RANK} for k, v in out.items()}
    # **A human who saved the boxes has not read the captions**, so one with no text
    # keeps the model's, at the model's rank, rather than losing it to the save.
    if figures_publish(root) and alto_for(ref, root, LLM_FIGS).exists():
        said = _caption_text(ref, root, LLM_FIGS)
        theirs = [(to_rect(b), said[s]) for b in zones(ref, root, LLM_FIGS)
                  if (s := zone_suffix(b["id"])) in said]
        for b in zones(ref, root, GT_FIGS):
            suffix = zone_suffix(b["id"])
            if b["label"] != FIGDESC or suffix in out:
                continue
            share, rec = max(((_iou(to_rect(b), box), rec) for box, rec in theirs),
                             key=lambda t: t[0], default=(0.0, None))
            if share > 0:
                out[suffix] = rec | {"zone_suffix": suffix, "resp": LLM_RANK}
    return out


def _caption_text(ref: str, root: Path, store: str) -> dict[str, dict]:
    """The captions one store's file holds for a page, folded to NFD (keying spec §1) so
    the form does not depend on which writer ran."""
    p = alto_for(ref, root, store)
    if not p.exists():
        return {}
    try:
        tree = etree.parse(str(p))
    except (OSError, etree.XMLSyntaxError):
        # An unreadable file is `{}` like an absent one: nothing has been read here.
        return {}
    labels = _labels(tree)
    out = {}
    for blk in tree.iter("{*}TextBlock"):
        if _block_label(blk, labels) != FIGDESC:
            continue
        lines = [unicodedata.normalize("NFD", ln) for ln in block_text(blk) if ln]
        if not lines:
            continue
        suffix = zone_suffix(blk.get("ID") or "")
        out[suffix] = {"ref": ref, "zone_suffix": suffix,
                       "lines": lines, "text": " ".join(lines)}
    return out


def readings(root: Path = Path(".")) -> dict[str, dict]:
    """Every caption a page is built from, as `{"<ref>|<zone-suffix>": record}`.

    `lines` keeps the printed line breaks (`block_text` says why); `text` joins them with
    a space and leaves the hyphens at a line's end as they stand.

    A caption's note is in `review/captions/`, not here.
    """
    out = {}
    for ref in page_refs(root):
        for suffix, rec in _page_readings(ref, root).items():
            out[f"{ref}|{suffix}"] = rec
    return out


def readings_for(ref: str, root: Path = Path("."),
                 all_readings: dict | None = None) -> dict[str, dict]:
    """The captions on one page, keyed by bare zone-id suffix.

    `all_readings` is a `readings(root)` a corpus sweep already holds. Without it this
    reads the one page's file.
    """
    ref = norm_ref(ref)
    if all_readings is None:
        return _page_readings(ref, root)
    return {r["zone_suffix"]: r for r in all_readings.values() if r["ref"] == ref}


# The manifest lives in `scans.py`, being a fact about the rasters; aliased here for this
# module's callers, like the imported `pdf_images`.
_rects_in = _scans_rects_in


def _ruled(detail: str, exempt: dict, rule: str) -> str:
    """A finding's text with the ruling that excused it, where there is one."""
    note = str((exempt or {}).get(rule, "")).strip()
    return f"{detail} — ruled: {note}" if note else detail


def _page_box(path: Path) -> tuple[int, int]:
    """An ALTO's declared page size, or `(0, 0)`.

    **The file's own statement of which coordinate space it is in**: read it, never
    assume one.
    """
    if not path.exists():
        return (0, 0)
    page = etree.parse(str(path)).find(".//{*}Page")
    try:
        return (int(float(page.get("WIDTH"))), int(float(page.get("HEIGHT"))))
    except (AttributeError, TypeError, ValueError):
        return (0, 0)


def _overlaps(a: list[int], b: tuple[int, int, int, int]) -> bool:
    """Do two boxes share any area at all?"""
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def _outside(rect: list[int], boxes: list[tuple[int, int, int, int]],
             pad: int, step: int = 4) -> float:
    """Fraction of `rect` lying outside every box in `boxes`, padded by `pad`.

    Sampled on a grid of `step` px, since the boxes overlap freely and the number is
    **reported and never gated on**.

    Each box marks the samples it covers as one slice, never point by point: a photograph
    is ~187,000 samples. `searchsorted` with `left` on the low edge and `right` on the
    high one is the closed interval `g0 <= v <= g1`; `test_fig_ink_geometry.py` holds it
    against the plain loop.
    """
    x0, y0, x1, y1 = rect
    xs = np.arange(x0, max(x0 + 1, x1), step)
    ys = np.arange(y0, max(y0 + 1, y1), step)
    tot = int(xs.size) * int(ys.size)
    if not tot:
        return 0.0
    covered = np.zeros((ys.size, xs.size), dtype=bool)
    for b in boxes:
        ix0 = np.searchsorted(xs, b[0] - pad, "left")
        ix1 = np.searchsorted(xs, b[2] + pad, "right")
        iy0 = np.searchsorted(ys, b[1] - pad, "left")
        iy1 = np.searchsorted(ys, b[3] + pad, "right")
        if ix1 > ix0 and iy1 > iy0:
            covered[iy0:iy1, ix0:ix1] = True
    return float(int((~covered).sum()) / tot)


def fig_ink(ref: str, root: Path = Path("."), store: str = FIGDIR,
            pad: int | None = None) -> dict:
    """Photographs the source separated out that the figure store never accounted
    for — the figure track's answer to `zones`' uncovered ink.

    **Accounted for means overlapped, not contained**: a rect sits 1-3 px (median) proud
    of what a human drew, and a containment rule reports 131 findings on a store that is
    complete.

    Four states, as `zones._ink_verdict`'s:

        skip          no photos on this page, or a page box in neither space
        clean         every rect overlapped by a keyed picture
        ruled         the uncovered ones are all exempted
        unaccounted   a rect no keyed picture touches

    A page carrying photos with **no figure ALTO at all is `unaccounted`, not `skip`**.

    `outside` rides alongside: the rects whose share of area beyond every keyed box
    exceeds `OUTSIDE_SHARE`. **Reported, never gated**, because neither cause is a fault
    in the keying: a rect spans the part-boxes of one lettered figure and the gutter
    between them, or the scanner put type in the photo layer. On `1-287` it put a rotated
    caption there, so the rect is no boundary and growing the box onto it would pull the
    caption into the picture.
    """
    ref = norm_ref(ref)
    entry = pdf_images_for(ref, root)
    if not (entry.get("images") or []):
        return {"ref": ref, "state": "skip", "space": "", "rects": 0,
                "uncovered": [], "ruled": 0, "outside": [], "note": "no photos"}

    path = alto_for(ref, root, store)
    blocks = read_blocks(path)
    if not path.exists():
        # No page box to read, so the rects are reported in the manifest's space.
        rects = [list(im["rect"]) for im in entry["images"]]
        return {"ref": ref, "state": "unaccounted", "space": "master",
                "rects": len(rects), "uncovered": rects, "ruled": 0,
                "outside": [], "note": "photos on a page with no figure ALTO"}

    pw, ph = _page_box(path)
    if not pw:
        return {"ref": ref, "state": "skip", "space": "", "rects": 0,
                "uncovered": [], "ruled": 0, "outside": [], "note": "no page box"}

    rects, space = _rects_in(entry, pw, ph)
    if not space:
        m = entry.get("master") or {}
        return {"ref": ref, "state": "skip", "space": "", "rects": 0,
                "uncovered": [], "ruled": 0, "outside": [],
                "note": f"page box {pw}x{ph} is neither master {m.get('w')}x"
                        f"{m.get('h')} nor its render"}

    boxes = [(b["hpos"], b["vpos"], b["hpos"] + b["width"], b["vpos"] + b["height"])
             for b in blocks if b["label"] == GRAPHIC]
    uncovered = [r for r in rects if not any(_overlaps(r, b) for b in boxes)]
    pad = px(root, UNACCOUNTED_PAD) if pad is None else pad
    outside = [{"rect": r, "share": round(_outside(r, boxes, pad), 4)}
               for r in rects]
    exempt = load_rule_exempt(root, store).get(ref, {})
    ruled = UNACCOUNTED_RULE in exempt
    state = ("clean" if not uncovered
             else "ruled" if ruled else "unaccounted")
    return {"ref": ref, "state": state, "space": space, "rects": len(rects),
            "uncovered": uncovered, "ruled": len(uncovered) if ruled else 0,
            "outside": [o for o in outside if o["share"] > OUTSIDE_SHARE],
            "note": ""}


def _gap(g: dict, c: dict) -> float | None:
    """Distance from picture `g` to caption `c`, or None if `c` cannot be its caption.

    Landscape caption: below, overlapping horizontally. Portrait caption
    (a rotated plate caption): beside, overlapping vertically. See `paired`.
    """
    if c["width"] >= c["height"]:
        if c["vpos"] < g["vpos"] or (
                min(c["hpos"] + c["width"], g["hpos"] + g["width"])
                <= max(c["hpos"], g["hpos"])):
            return None
        return c["vpos"] - (g["vpos"] + g["height"])
    # The same rule rotated: a landscape caption is set *after* its picture down the page,
    # a rotated one *after* it across the page. Without that, `1-273`'s top-right plate
    # ties at 30 px between its own caption and its left neighbour's.
    if c["hpos"] < g["hpos"] or (
            min(c["vpos"] + c["height"], g["vpos"] + g["height"])
            <= max(c["vpos"], g["vpos"])):
        return None
    # Signed separation, never a distance between origins: a caption whose box just
    # overlaps its picture's right edge (4 px on `1-227`) scores slightly *better* than one
    # merely near it.
    return max(c["hpos"] - (g["hpos"] + g["width"]),
               g["hpos"] - (c["hpos"] + c["width"]))


def paired(ref: str, root: Path = Path("."),
           all_readings: dict | None = None) -> dict:
    """One record per figure — the picture, its caption — in reading order.

    `all_readings` is passed to `readings_for`.

    **The pairing is done here, once.** It is not in the data; never re-derive it.

    **A figure is a `GraphicZone`**, and the FigDesc is its caption, so a field here. An
    empty caption means artwork the book captions nowhere (`3-006`), or a caption nobody
    has read.

    **The rule branches on the caption's own shape.** A text figure sets its caption
    *below* the picture, landscape (`1-151`'s is 610×96); a **plate sets it rotated,
    beside** the picture, reading bottom-to-top (`1-049`'s are 86×457, 92×506, 82×636).
    `width >= height` tells them apart zone by zone, so a mixed page pairs correctly.

    Overlap on the perpendicular axis is **required, not preferred**, or a two-column
    plate would pair across the gutter.

    Pairing is **one-way**: several pictures may share one caption (`1-276`'s fig. 138
    *a, b, c*), and no caption is ever split between pictures.

    Order is a top-to-bottom, left-to-right sort of the picture boxes, not the ALTO's
    document order, which is arbitrary, nor `lines.reading_order`, whose tolerance is a
    line's height.

    **`index` is a handle, not a claim about the book's own order.** A rotated plate
    numbers as the *turned* page reads (`1-227` is 2,4,1,3 upright), and `1-260` numbers
    its tall right-hand figure between two in the left column. So never check the pairing
    by expecting the printed numbers to ascend: such pages all fail and none is mispaired.

    `unpaired_captions` is a FigDesc no picture claimed. It should always be empty, and
    `reconcile` reports it; nothing here refuses.

    **`edition/figure_numbers.json` outranks the geometry.** A patch names which picture a
    printed number belongs to, and the caption printing that number is then that
    picture's (`2-068`).
    """
    ref = norm_ref(ref)
    blocks = page_zones(ref, root)
    caps = [b for b in blocks if b["label"] == FIGDESC]
    try:
        texts = readings_for(ref, root, all_readings)
    except (ValueError, OSError):
        texts = {}

    printing = {}
    for c in caps:
        reading = texts.get(zone_suffix(c["id"]))
        if reading and (n := figure_number(reading["text"])):
            printing[str(n)] = c
    patched = {key: printing[str(p["n"])] for p in number_patches(root)
               if norm_ref(p.get("ref", "")) == ref and str(p.get("n")) in printing
               for key in p.get("keys") or []}

    from .readings import GT_RANK, fig_source
    rank = fig_source(ref, root)[1]
    from .text import book
    captions = book(root).captions(ref) if texts else {}
    claimed, figures = set(), []
    graphics = sorted((b for b in blocks if b["label"] == GRAPHIC),
                      key=lambda b: (b["vpos"], b["hpos"]))
    for i, g in enumerate(graphics, 1):
        reach = [(d, c) for c in caps if (d := _gap(g, c)) is not None]
        cap = patched.get(zone_suffix(g["id"])) or min(
            reach, key=lambda dc: dc[0], default=(None, None))[1]
        if cap is not None:
            claimed.add(cap["id"])
        suffix = zone_suffix(cap["id"]) if cap is not None else ""
        reading = texts.get(suffix)
        figures.append({
            "index": i,
            "zone_id": g["id"],
            "caption_zone": cap["id"] if cap is not None else "",
            "caption": captions[suffix]["text"] if reading else "",
            # `#llm` where the box or the words are a model's.
            "resp": rank if rank != GT_RANK else (reading or {}).get("resp", GT_RANK),
        })
    return {
        "figures": figures,
        "unpaired_captions": [c["id"] for c in caps if c["id"] not in claimed],
    }


def figure_boxes(ref: str, root: Path = Path("."),
                 all_readings: dict | None = None) -> list[dict]:
    """One record per **printed** figure on a page, top first.

    `paired` returns one row per `GraphicZone`, but a figure can be set in several boxes
    (`1-276`'s fig. 138 *a, b, c*) lettered inside the one caption. This folds its rows on
    the caption, so that each record is a thing the book numbers:

        {"key": "001",                    # the topmost picture zone's suffix
         "n": "87" | None,                # a patch's, else refs.figure_number(caption)
         "zone_ids": ["fig_1-207_001",…], # every picture box under this caption
         "caption_zone": "fig_1-207_004", # full id, as `paired` gives it; "" if none
         "caption": "Fig. 87, a …",
         "box": (x0, y0, x1, y1),         # union of the pictures; caption excluded
         "y": 938}                        # None box only if every zone id is dangling

    **`box` excludes the caption and `y` does not.** `box` bounds the pictures. `y` is
    where the *figure* sits for placement, the top of whichever of its first member's
    picture and caption comes first; `tei generate` places by it.

    **Captionless artwork is never folded**: an empty caption is not evidence that two
    pictures are one figure, so each keys on its own zone id.

    `key` is the topmost picture's zone suffix, the foreign key `save_figs` preserves.
    Never the figure number: plate figures restart at 1 on every plate, some figures
    print none, and a number is a *reading* of the caption. Nor a page-local ordinal: see
    `docs/apparatus.md`.

    `all_readings` is handed down to `paired`.
    """
    ref = norm_ref(ref)
    boxes = {b["id"]: b for b in page_zones(ref, root)}
    # A patch outranks the caption's own number here as it does in `by_number`: `1-037`'s
    # map prints "Fig. 1." after its title, where no number parses.
    patch_n = {k: str(p["n"]) for p in number_patches(root)
               if norm_ref(p.get("ref", "")) == ref for k in p.get("keys") or []}
    groups: dict[str, list[dict]] = {}
    for f in paired(ref, root, all_readings)["figures"]:
        # An empty caption groups by zone id, i.e. not at all. `paired` has
        # already sorted by position, so first-seen is topmost throughout.
        groups.setdefault(f["caption"] or f"\0{f['zone_id']}", []).append(f)

    out = []
    for members in groups.values():
        pics = [boxes[m["zone_id"]] for m in members if m["zone_id"] in boxes]
        first = members[0]
        # Over the first member's own picture and caption zones, not over the union.
        tops = [boxes[z]["vpos"] for z in (first["zone_id"], first["caption_zone"])
                if z in boxes]
        rec = {
            "key": zone_suffix(first["zone_id"]),
            "n": next((patch_n[zone_suffix(m["zone_id"])] for m in members
                       if zone_suffix(m["zone_id"]) in patch_n), None)
                 or figure_number(first["caption"]),
            "zone_ids": [m["zone_id"] for m in members],
            "caption_zone": first["caption_zone"],
            "caption": first["caption"],
            "resp": first["resp"],
            "box": (min(p["hpos"] for p in pics),
                    min(p["vpos"] for p in pics),
                    max(p["hpos"] + p["width"] for p in pics),
                    max(p["vpos"] + p["height"] for p in pics)) if pics else None,
            "y": min(tops) if tops else 0,
        }
        out.append(rec)
    return sorted(out, key=lambda f: f["y"])


#: Fallback for `figures.float_min_residual` when the book's `config/zones.json` omits it:
#: the share of the measure that must stay free beside a figure for it to float.
FLOAT_MIN_RESIDUAL = 0.33


def layout(ref: str, root: Path = Path(".")) -> dict:
    """The page's figures with their placement relative to the text column.

    **The column is read, not measured**: every zone on a keyed page is drawn against the
    configured column and shares its `(x0, x1)`, so the first zone answers and the reading
    view can call this per request without opening pixels.

    `source` is `"zones"` or `"none"`, decided by whether the page has zones at all,
    **never by whether it is a plate**.

    Per figure, on top of `figure_boxes`:

        left_frac   where the union starts, as a share of the measure
        width_frac  how much of the measure the union covers, clamped to 1.0
        overflows   True if the union runs outside the column at all
        side        "left" | "right" | "full"
        parts       one entry per keyed picture, each with its own left_frac,
                    width_frac and overflows

    **`side` is the group's and the sizes are the parts'.** A figure floats as one block,
    but `write_crops` cuts one image per box, and sizing each by the union would stretch
    the narrow ones (`2-085`'s fig. 253 by x3.95).

    `side` is `full` when the residual gutter is under the book's `float_min_residual` of
    the measure, too narrow for a line of type, and otherwise the side with the smaller
    gutter, ties left.

    **This reproduces where the box sat, not that the print wrapped text around it.**
    Zones are always the full measure, so the store cannot witness a wrap, and the reading
    view must not present one as recovered.
    """
    from . import zones_config as zc
    from .readings import zone_source
    from .zones import read_zones
    ref = norm_ref(ref)
    figs = figure_boxes(ref, root)
    zs = read_zones(ref, root, store=zone_source(ref, root)[0])
    if not zs:
        return {"ref": ref, "column": None, "source": "none", "figures": figs}
    # Off the raw config: `load_config` raises `ConfigError`, a `ValueError`, for unrelated
    # defects, which would silently revert this to the default. A missing key falls back;
    # a *malformed* one raises.
    residual = FLOAT_MIN_RESIDUAL
    try:
        raw = zc.raw_config(root)
        val = (raw.get("figures") or {}).get("float_min_residual")
    except (OSError, ValueError):
        val = None
    if val is not None:
        residual = float(val)

    cx0, cx1 = zs[0]["x0"], zs[0]["x1"]
    measure = max(1, cx1 - cx0)
    boxes = {b["id"]: b for b in page_zones(ref, root)}
    turned = turns(ref, root)

    def place(x0: int, x1: int) -> dict:
        """One rectangle's share of the measure."""
        # Clamped before the gutters are taken, so a box that overruns the column
        # cannot produce a negative gutter and read as hugging the opposite side.
        lo, hi = max(x0, cx0), min(x1, cx1)
        width = max(0, hi - lo)
        return {"left_frac": round((lo - cx0) / measure, 4),
                "width_frac": round(min(1.0, width / measure), 4),
                "overflows": x0 < cx0 - 5 or x1 > cx1 + 5}

    out = []
    for f in figs:
        if f["box"] is None:
            out.append({**f, "left_frac": 0.0, "width_frac": 1.0,
                        "overflows": False, "side": "full", "parts": []})
            continue
        x0, y0, x1, y1 = f["box"]
        lo, hi = max(x0, cx0), min(x1, cx1)
        width = max(0, hi - lo)
        gl, gr = lo - cx0, cx1 - hi
        side = ("full" if (measure - width) / measure < residual
                else "left" if gl <= gr else "right")
        parts = [{"zone_id": z, **place(boxes[z]["hpos"],
                                        boxes[z]["hpos"] + boxes[z]["width"])}
                 for z in f["zone_ids"] if z in boxes]
        # **A turned picture is as wide on screen as its box is tall**, because
        # `write_crops` stood it up. `left_frac` stays the box's: the turn does not change
        # where the page put it.
        sideways = {z for z in f["zone_ids"]
                    if z in boxes and turned.get(z) in (90, 270)}
        for pt in parts:
            if pt["zone_id"] in sideways:
                pt["width_frac"] = round(
                    min(1.0, boxes[pt["zone_id"]]["height"] / measure), 4)
        if sideways:
            shown = max(pt["width_frac"] for pt in parts)
            out.append({**f, **place(x0, x1), "width_frac": shown,
                        "side": ("full" if 1 - shown < residual else side),
                        "parts": parts})
            continue
        out.append({**f, **place(x0, x1), "side": side, "parts": parts})
    return {"ref": ref, "column": {"x0": cx0, "x1": cx1, "measure": measure},
            "source": "zones", "figures": out}


def by_number(root: Path = Path(".")) -> dict[str, list[dict]]:
    """`{printed number: [{"ref", "key"}, …]}` over the whole figure store.

    What lets the List of Illustrations, which names a figure only by its printed number,
    link to the picture.

    **A list per number, never one entry.** Plate figures restart at 1 on every plate and
    collide with the text-figure series. A caller links the single-element case and prints
    plain text otherwise; never pick one of two.

    Numbers are strings, as `refs.figure_number` read them off the caption.

    **Then `edition/figure_numbers.json` overrides**, for a page the printer set his own
    way: `1-037`'s number after the title, `2-068`'s two pictures above two stacked
    captions. Widening a derivation to admit those would misfire on ordinary leaves. A
    patch **replaces** its number's derived entries, or a corrected number would be
    ambiguous.
    """
    out: dict[str, list[dict]] = {}
    for ref in page_refs(root):
        for f in figure_boxes(ref, root):
            if f.get("n"):
                out.setdefault(str(f["n"]), []).append(
                    {"ref": ref, "key": f["key"], "keys": crop_keys(f)})
    for p in number_patches(root):
        out[str(p["n"])] = [{"ref": p["ref"], "key": p["keys"][0],
                             "keys": list(p["keys"])}]
    return out


def number_patches(root: Path = Path(".")) -> list[dict]:
    """`edition/figure_numbers.json`'s entries, or none if the file is absent.

    An editor's table, not a derivation: each entry says which zones on which leaf a
    printed figure number names, and `why` records what the rule saw instead.
    """
    return _number_table(root).get("figures") or []


def unnumbered(root: Path = Path(".")) -> list[dict]:
    """`edition/figure_numbers.json`'s `unnumbered` list: artwork the book numbers
    nowhere, each entry naming its leaf and zones and saying `why`.

    That is an answer and not a parse that failed, so the generator stops asking about it
    (`3-006`'s kinship charts).
    """
    return _number_table(root).get("unnumbered") or []


def _number_table(root: Path) -> dict:
    p = Path(root) / "edition" / "figure_numbers.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def check_number_patches(root: Path = Path(".")) -> list[dict]:
    """What is wrong with the patch table, as a list of rows; empty is clean.

    **A patch must fail rather than go stale**: re-boxing its leaf may remove the zone it
    names, so the zones are checked against the store on every run.
    """
    bad = []
    for p in number_patches(root):
        n, ref, keys = str(p.get("n", "")), p.get("ref", ""), p.get("keys") or []
        if not n or not ref or not keys:
            bad.append({"n": n, "ref": ref, "rule": "n, ref and keys are required"})
            continue
        if not str(p.get("why", "")).strip():
            bad.append({"n": n, "ref": ref, "rule": "no `why`: a patch has to say "
                                                    "what the rule saw instead"})
        have = {k for f in figure_boxes(ref, root) for k in crop_keys(f)}
        missing = [k for k in keys if k not in have]
        if missing:
            bad.append({"n": n, "ref": ref,
                        "rule": f"no such picture zone: {', '.join(missing)}"})
    seen: dict[str, int] = {}
    for p in number_patches(root):
        seen[str(p.get("n", ""))] = seen.get(str(p.get("n", "")), 0) + 1
    bad += [{"n": n, "ref": "", "rule": f"{c} entries patch this number"}
            for n, c in sorted(seen.items()) if c > 1]
    for u in unnumbered(root):
        ref, keys = u.get("ref", ""), u.get("keys") or []
        if not ref or not keys or not str(u.get("why", "")).strip():
            bad.append({"n": "", "ref": ref,
                        "rule": "an unnumbered entry needs ref, keys and why"})
            continue
        have = {k for f in figure_boxes(ref, root) for k in crop_keys(f)}
        missing = [k for k in keys if k not in have]
        if missing:
            bad.append({"n": "", "ref": ref,
                        "rule": f"no such picture zone: {', '.join(missing)}"})
    return bad


def _match_key(s: str) -> str:
    """A caption reduced for matching a printed list's abbreviated version of it
    against the keyed one under the picture.

    **Combining marks come off as a matching device, not a claim about a glyph**: the List
    of Illustrations sets Plate I's village as `Nuˊnligren` where the caption has
    `Nuˊnlig̣ren`. The fold lives inside one comparison and must reach no store.

    Nothing here is one book's convention: a leading `Fig. N.` need not be stripped, since
    the list's segment is a substring of the caption either way.
    """
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def by_plate(plates: list[dict], root: Path = Path(".")) -> dict[str, dict]:
    """`{plate number: {"ref", "keys"}}` — where each plate actually is, `keys`
    being every picture zone on that leaf, in printed order.

    A plate's leaf carries no folio and no number. What joins it to the printed list is
    the caption the printer set twice, abbreviated in the list and in full under the
    picture.

    `plates` is passed in, so this module reads no apparatus store.

    **Every segment must be found, and exactly one leaf must qualify.** Anything looser
    matches `1-227` and `1-231` to each other's plates on a shared word. A plate that fits
    two leaves is left out: a picture under the wrong plate is worse than none.

    Order inside a leaf is `in_printed_order`'s.

    **Never compute the leaf from the list's "Opp. page" instead.** Its parity rule is a
    property of this volume, and against this match over the 35 plates it gets 21 right,
    8 wrong and 6 unresolved: Plate VI lands on `1-123`, which is Plate V's leaf.
    """
    from .text import held
    captions = readings(root)
    with held():
        pages = {ref: [_match_key(f["caption"])
                       for f in figure_boxes(ref, root, captions) if f["caption"]]
                 for ref in page_refs(root)}
    out: dict[str, dict] = {}
    for p in plates:
        segs = [_match_key(s) for s in (p.get("segments") or [p.get("caption", "")])]
        segs = [s for s in segs if s]
        if not segs:
            continue
        hits = [ref for ref, caps in pages.items()
                if all(any(s in c for c in caps) for s in segs)]
        if len(hits) != 1:
            continue
        ref = hits[0]
        out[str(p.get("number"))] = {
            "ref": ref,
            # **Every picture on the leaf, not every figure**: consumers take `ref/key`
            # as a handle on a *crop*, and Plate V is two under one caption.
            "keys": [k for f in in_printed_order(figure_boxes(ref, root))
                     for k in crop_keys(f)],
        }
    return out


def in_printed_order(figs: list[dict]) -> list[dict]:
    """The page's figures in the order the book numbers them, where it can be.

    `figure_boxes` sorts by position, which is wrong for showing a page's figures in
    succession: **a rotated plate numbers as the turned page reads**, and `1-049` runs 3,
    1, 2 down the sheet.

    **Only when every figure on the page prints a number**: nothing says where an
    unnumbered one goes (`1-215`), and the page then keeps its order by position.
    """
    if not all(f.get("n") for f in figs):
        return list(figs)
    try:
        return sorted(figs, key=lambda f: int(f["n"]))
    except (TypeError, ValueError):
        # Numbers that are not integers ("12a", "IV"): position, never a guessed collation.
        return list(figs)


def resolve_figures(handles: list[dict], figs: list[dict]) -> list[dict]:
    """Match each `<figure>` in a page's TEI to the figures the store holds.

    `handles` is `tei_html`'s `[{n, i}]` in document order; `figs` is `layout`'s
    list. Returns one row per handle, `figure` being the matched record or None.

    **`@n` first**, matched only when it identifies exactly one figure on the page; two
    figures sharing a number give an unresolved row naming the collision.

    **An unnumbered figure is matched only while the page has one of them.** The generator
    emits it as a bare `<figure/>`, so document order is the only handle, and with two
    this refuses.

    **Anything unresolved shows as a marked gap, never "the next unused crop"**: a wrong
    picture under a right caption is invisible.

    The reading view and `corpus figures`' gate must both use this one function.
    """
    by_n: dict[str, list[dict]] = {}
    for f in figs:
        if f["n"]:
            by_n.setdefault(f["n"], []).append(f)
    unnumbered = [f for f in figs if not f["n"]]

    ambiguous = len([h for h in handles if not h["n"]]) > 1 or len(unnumbered) > 1

    out, used = [], 0
    for h in handles:
        if h["n"]:
            hit = by_n.get(h["n"]) or []
            match = hit[0] if len(hit) == 1 else None
            why = "" if match else ("no figure with this number" if not hit
                                    else f"{len(hit)} figures share n={h['n']}")
        elif ambiguous:
            match, why = None, (
                "several figures here print no number, and once a figure has been "
                "moved to its anchor the order in the file is not the order on the "
                "page — say which picture this is")
        elif used < len(unnumbered):
            match, why = unnumbered[used], ""
            used += 1
        else:
            match, why = None, "unnumbered, and the store has no figure left"
        out.append({**h, "figure": match, "why": why})
    return out


def reconcile(root: Path = Path("."), tick: Callable | None = None) -> dict:
    """Check `gt/fig/` against itself and against the source PDF's photographs.

    Empty `missing` is the invariant: a FigDesc block carrying no caption text is a
    caption nobody has read, and `fig restore` is what fills it. The converse, a caption
    whose zone is gone, cannot arise: the text lives on the block, and `save_figs` refuses
    a save that would drop one holding text.
    """
    from .parallel import ptrack

    # The store's own gate: a published page is not in it (`leaves.check` is its).
    keyed = set(fig_refs(root))
    known = {k: v for k, v in readings(root).items()
             if v["ref"] in keyed and "resp" not in v}
    by_ref: dict[str, dict] = {}
    for r in known.values():
        by_ref.setdefault(r["ref"], {})[r["zone_suffix"]] = r
    missing, unpaired = [], []
    zones, caps = 0, 0
    for ref in ptrack(fig_refs(root), tick):
        unpaired += [f"{ref}|{zone_suffix(z)}"
                     for z in paired(ref, root, known)["unpaired_captions"]]
        tree = etree.parse(str(alto_for(ref, root)))
        labels = _labels(tree)
        ids = set()
        for blk in tree.iter("{*}TextBlock"):
            lab = _block_label(blk, labels)
            if lab == GRAPHIC:
                zones += 1
            elif lab == FIGDESC:
                caps += 1
                ids.add(zone_suffix(blk.get("ID")))
        have = set(by_ref.get(ref, {}))
        missing += [f"{ref}|{z}" for z in sorted(ids - have)]
    seen_refs = {r["ref"] for r in known.values()}
    keyed_refs = set(fig_refs(root))

    # The source PDFs' own image placements, which no person and no model wrote.
    # `unaccounted` is the gate: a photograph this store does not mention. `unkeyed` is
    # the same fault on a page with no figure ALTO at all.
    manifest = pdf_images(root)
    unaccounted, unkeyed, loose = [], [], []
    rects_total = 0
    for ref, entry in sorted(manifest.items()):
        n = len(entry.get("images") or [])
        if not n:
            continue
        rects_total += n
        if ref not in keyed_refs:
            unkeyed.append(f"{ref}({n})")
            continue
        ink = fig_ink(ref, root)
        if ink["state"] == "unaccounted":
            unaccounted += [f"{ref}|{r[0]},{r[1]}" for r in ink["uncovered"]]
        loose += [f"{ref}|{o['share']:.2f}" for o in ink["outside"]]

    # The reverse direction, counted and **never gated**: a keyed picture no photo rect
    # overlaps is line work the scanner left in the bitonal master, which is ordinary.
    # (`read_blocks` directly, because the counter `zones` shadows the function.)
    line_art = 0
    for ref in sorted(keyed_refs):
        entry = manifest.get(ref) or {}
        blocks = read_blocks(alto_for(ref, root))
        pw, ph = _page_box(alto_for(ref, root))
        rects, space = _rects_in(entry, pw, ph) if entry else ([], "")
        for b in blocks:
            if b["label"] != GRAPHIC:
                continue
            box = (b["hpos"], b["vpos"], b["hpos"] + b["width"],
                   b["vpos"] + b["height"])
            if not any(_overlaps(r, box) for r in rects):
                line_art += 1

    return {
        "pages": len(fig_refs(root)),
        "graphic_zones": zones,
        "figdesc_zones": caps,
        "readings": len(known),
        "refs_in_readings": len(seen_refs),
        "pdf_photographs": rects_total,
        "unaccounted": unaccounted,
        "unkeyed_photo_pages": unkeyed,
        "line_art_pictures": line_art,
        "loose_boxes": loose,
        "missing": missing,
        # A caption no picture claimed. Reported rather than gated: `paired`'s geometric
        # rule is the only witness against it.
        "unpaired_captions": unpaired,
    }


# ---------------------------------------------------------------------------
# Caption crops
#
# Crops are taken from the FigDesc **zone box**, never from a line segmentation, which
# drops whole printed lines (`1-146`, fig. 27) and would hide the loss.

SHEET_W = 1800    # composite sheet width
GUTTER = 14       # vertical space between strips
LABEL_W = 90      # left margin reserved for the index number

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def _scale_for(alto_page, image_size) -> tuple[float, float]:
    """Ratio between the ALTO's coordinate space and the raster's.

    (1.0, 1.0) where the two agree. Always derived, never a hardcoded 2: no page is
    exactly double (see docs/rasters.md).
    """
    aw = float(alto_page.get("WIDTH"))
    ah = float(alto_page.get("HEIGHT"))
    return image_size[0] / aw, image_size[1] / ah


CROPDIR = "scans/fig-crops"

#: Where a human's version of a picture goes. A *separate, tracked* directory: a
#: touched-up figure left in `scans/fig-crops/`, which is derived and ignored, would be
#: destroyed by the next `fig crops --force`.
#:
#: Under `edition/`, not `gt/`: `gt/` is the artifact reproduced, and an enhanced figure
#: is an improvement on what the page shows.
#:
#: Enhancement is **manual by design**. Nothing in this module may sharpen, denoise or
#: upscale: a crop is the pixels the raster has inside a box a human drew. An enhanced
#: figure is a new artefact somebody made and vouches for.
FIG_IMG = "edition/fig-img"


def crop_source(ref: str, key: str, root: Path = Path(".")) -> tuple[Path, str]:
    """Where one figure's picture comes from, and whose it is.

    Returns `(path, rank)` — `"ed"` for a human's file in `edition/fig-img/`, `"mz"`
    for the machine crop. The human file wins, and every consumer must resolve a picture
    through this.

    The path is returned whether or not it exists; the caller reports a missing
    machine crop as a build that has not run.
    """
    ref = norm_ref(ref)
    human = root / FIG_IMG / crop_name(ref, key, root)
    if human.exists():
        return human, "ed"
    return root / CROPDIR / crop_name(ref, key, root), "mz"


def crop_name(ref: str, key: str, root: Path) -> str:
    """The filename one figure's crop takes. `1-151`, `001` -> `chukchi-1-151-001.png`.

    One function because the writer, the farm's membership computation and the route that
    serves them must agree exactly.
    """
    return f"{stem_for(ref, root)}-{key}.png"


def write_crops(ref: str, out_dir: Path, root: Path = Path("."),
                scans: str = "scans", force: bool = False) -> list[dict]:
    """Crop every printed figure on one page out of its raster. Returns the records.

    **Pad 0, the declared box and not a pixel more**: body text sits hard against an
    inset figure on `1-283` (`docs/pipeline.md`).

    **One crop per declared `GraphicZone`, never a union of several.** The two boxes of
    `1-276`'s fig. 140 are stacked at different widths, and their bounding rectangle
    takes in six lines of body prose. Holding the parts together is presentation:
    `figure_boxes` groups them and the reader stacks their crops under one caption.

    **A crop newer than both its inputs is left alone** unless `force`: a re-save gives it
    a new mtime and `ETag`, and nothing served would ever cache.

    **A picture a human recorded a turn for is cut, then stood upright** (`turns`), and
    the turn is recorded in the crop's own inputs. The page raster is never turned.
    """
    from PIL import Image

    from .lines import raster_path
    # PIL's names run anticlockwise and a turn runs clockwise, so a quarter turn
    # clockwise is ROTATE_270. `transpose`, not `rotate`: exact, and lossless.
    upright = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
               270: Image.Transpose.ROTATE_90}
    ref = norm_ref(ref)
    figs = figure_boxes(ref, root)
    if not figs:
        return []

    alto = page_alto(ref, root)
    raster = raster_path(ref, root, scans)
    page = etree.parse(str(alto)).find(".//{*}Page")
    src = max((p.stat().st_mtime for p in (alto, raster) if p.exists()), default=0.0)

    boxes = {b["id"]: b for b in page_zones(ref, root)}
    turned = turns(ref, root)
    parts = [(f, boxes[z]) for f in figs for z in f["zone_ids"] if z in boxes]

    out_dir.mkdir(parents=True, exist_ok=True)
    img = None
    # `img` and `sha` are read lazily: a page whose crops are all fresh reads nothing.
    sha: str | None = None
    sx = sy = 1.0
    recs = []
    for f, z in parts:
        key = zone_suffix(z["id"])
        path = out_dir / crop_name(ref, key, root)
        # `group` lets a consumer stack a figure's crops without re-deriving the grouping.
        # `human`: a person's version exists in `edition/fig-img/` and is what readers see.
        turn = turned.get(z["id"]) or 0
        rec = {"ref": ref, "key": key, "n": f["n"], "group": f["key"],
               "name": path.name, "turn": turn,
               "human": (root / FIG_IMG / crop_name(ref, key, root)).exists()}
        if not force and path.exists() and path.stat().st_mtime >= src:
            recs.append(rec | {"written": False, "why": "fresh"})
            continue
        if img is None:
            img = Image.open(raster)
            sx, sy = _scale_for(page, img.size)
        x0, y0 = z["hpos"], z["vpos"]
        x1, y1 = x0 + z["width"], y0 + z["height"]
        box = (max(0, round(x0 * sx)), max(0, round(y0 * sy)),
               min(img.size[0], round(x1 * sx)), min(img.size[1], round(y1 * sy)))
        if box[2] <= box[0] or box[3] <= box[1]:
            # A box entirely off the raster, which `fig check` errors on: a row here, so
            # one bad page cannot stop a corpus sweep.
            recs.append(rec | {"written": False, "why": "off-raster"})
            continue
        if sha is None:
            sha = provenance.digest(raster)
        cut = img.crop(box)
        # A turn `fig check` errors on is cut as it sits.
        if turn in upright:
            cut = cut.transpose(upright[turn])
        cut.save(path, pnginfo=provenance.png_meta(provenance.Producer(
            step="harness fig crops", label="one figure's box cut from the page",
            kind="rule", version=str(RASTER_VERSION),
            inputs={"source": raster.name, "source_sha256": sha, "ref": ref,
                    "store": "gt/fig", "key": key, "group": f["key"],
                    "n": f["n"], "turn": turn})))
        recs.append(rec | {"written": True, "why": ""})
    return recs


def crop_all(refs: list[str] | None = None, root: Path = Path("."),
             out_dir: Path | None = None, scans: str = "scans",
             force: bool = False, jobs: int | None = None, tick=None) -> dict:
    """Crop the named pages, or every page the figure store holds.

    Threaded on `parallel.pmap`: the PNG decode is the whole cost and releases the GIL.
    """
    from .parallel import pmap
    dest = Path(out_dir) if out_dir is not None else root / CROPDIR
    todo = [norm_ref(r) for r in refs] if refs else page_refs(root)

    def one(ref: str) -> dict:
        try:
            recs = write_crops(ref, dest, root, scans, force)
        except FileNotFoundError as e:
            return {"ref": ref, "figures": 0, "written": 0, "fresh": 0,
                    "off_raster": 0, "human": 0, "note": str(e).split(":")[0]}
        return {
            "ref": ref,
            "figures": len(recs),
            "written": sum(1 for r in recs if r["written"]),
            "fresh": sum(1 for r in recs if r["why"] == "fresh"),
            "off_raster": sum(1 for r in recs if r["why"] == "off-raster"),
            "human": sum(1 for r in recs if r["human"]),
            "note": "",
        }

    rows = list(pmap(one, todo, jobs, tick))
    return {
        "dir": str(dest.relative_to(root)) if dest.is_relative_to(root) else str(dest),
        "pages": len(rows),
        "figures": sum(r["figures"] for r in rows),
        "written": sum(r["written"] for r in rows),
        "fresh": sum(r["fresh"] for r in rows),
        "off_raster": sum(r["off_raster"] for r in rows),
        "human": sum(r["human"] for r in rows),
        "rows": rows,
    }


def crops_wanted(root: Path = Path(".")) -> dict[str, str]:
    """`{crop filename: the ref it comes from}` over the whole figure store.

    The farm's membership, computed from the store and not from the crops on disk, so that
    `views check` can say `stale`.

    **One entry per `GraphicZone`, and it must enumerate exactly what `write_crops`
    writes**, or the farm reports drift against itself forever.
    """
    return {crop_name(ref, zone_suffix(b["id"]), root): ref
            for ref in page_refs(root)
            for b in page_zones(ref, root) if b["label"] == GRAPHIC}


#: Vertical pad on a caption strip, as a multiple of the block's own height.
#:
#: Unlike `write_crops`' pad 0: the commonest defect here is a box drawn around the wrong
#: number of printed lines, and a strip cut at the declared edge could not show the reader
#: a line the box left out.
CAP_PAD = 0.6


def caption_strips(ref: str, root: Path = Path("."), scans: str = "scans",
                   pad: float = CAP_PAD):
    """One padded, upright image per `GraphicZone-FigDesc` on a page.

    Yields `(key, image, record)` from the top down, `key` being `<ref>|<suffix>`, the key
    the store files each caption under.

    **A portrait strip is turned upright**, told by `width >= height` as in `paired`. The
    rotation is presentation and nothing about it reaches `gt/fig/`; the record carries
    `orientation`.
    """
    from PIL import Image

    from .lines import raster_path
    ref = norm_ref(ref)
    caps = [b for b in zones(ref, root) if b["label"] == FIGDESC]
    if not caps:
        return
    caps.sort(key=lambda b: (b["vpos"], b["hpos"]))

    alto, raster = alto_for(ref, root), raster_path(ref, root, scans)
    if not raster.exists():
        return
    page = etree.parse(str(alto)).find(".//{*}Page")
    img = Image.open(raster)
    sx, sy = _scale_for(page, img.size)

    for b in caps:
        x0, y0 = b["hpos"], b["vpos"]
        x1, y1 = x0 + b["width"], y0 + b["height"]
        # Padded only on the axis its lines stack along, which for a rotated caption is x.
        upright = b["width"] >= b["height"]
        grow = int(round((b["height"] if upright else b["width"]) * pad))
        if upright:
            cy0, cy1, cx0, cx1 = y0 - grow, y1 + grow, x0, x1
        else:
            cy0, cy1, cx0, cx1 = y0, y1, x0 - grow, x1 + grow
        box = (max(0, int(cx0 * sx)), max(0, int(cy0 * sy)),
               min(img.width, int(cx1 * sx)), min(img.height, int(cy1 * sy)))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        strip = img.crop(box)

        # The declared edge, drawn on the padded strip: between the two rules is what the
        # store claims, outside them is what it left out.
        from PIL import ImageDraw
        strip = strip.convert("L")
        d = ImageDraw.Draw(strip)
        if upright:
            for edge in (int(y0 * sy) - box[1], int(y1 * sy) - box[1]):
                d.line([(0, edge), (strip.width, edge)], fill=190, width=1)
        else:
            for edge in (int(x0 * sx) - box[0], int(x1 * sx) - box[0]):
                d.line([(edge, 0), (edge, strip.height)], fill=190, width=1)
            # Bottom-to-top type turned to read left-to-right. **ROTATE_270, not
            # ROTATE_90**: PIL rotates counter-clockwise, and 90 would stand it on its head
            # (checked on `1-049`).
            strip = strip.transpose(Image.Transpose.ROTATE_270)

        key = f"{ref}|{zone_suffix(b['id'])}"
        yield key, strip, {"key": key, "ref": ref,
                           "suffix": zone_suffix(b["id"]),
                           "orientation": "upright" if upright else "rotated",
                           "pad": grow, "box": [x0, y0, x1, y1]}


def write_caption_sheets(out_dir: Path, root: Path = Path("."),
                         refs: list[str] | None = None, scans: str = "scans",
                         per_sheet: int = 12, pad: float = CAP_PAD,
                         tick: Callable | None = None) -> dict:
    """Tile every caption in the corpus onto contact sheets. Returns the manifest.

    The sheet is the unit of work for this pass, not the page: most captioned pages hold
    one caption of a line or two.

    The manifest is what the reader and the review page both read back: key to sheet,
    orientation, and the pad each strip carries.
    """
    from .parallel import ptrack

    refs = [norm_ref(r) for r in (refs or fig_refs(root))]
    items, recs = [], {}
    for ref in ptrack(refs, tick):
        for key, strip, rec in caption_strips(ref, root, scans, pad):
            items.append((key, strip))
            recs[key] = rec
    if not items:
        return {"sheets": [], "captions": 0, "blocks": {}}

    sheets, index = compose_sheets(items, out_dir, per_sheet=per_sheet,
                                   prefix="captions",
                                   producer=_sheet_producer(
                                       "harness fig sheets",
                                       "caption strips tiled for reading",
                                       {"store": "gt/fig", "scans": scans,
                                        "pad": pad, "captions": len(recs),
                                        "refs": len(refs)}))
    for entry in index:
        for i, key in enumerate(entry["items"]):
            recs[key]["sheet"] = entry["sheet"]
            recs[key]["strip"] = i
    man = {"sheets": [p.name for p in sheets], "captions": len(recs),
           "per_sheet": per_sheet, "pad": pad, "blocks": recs}
    write_atomic(out_dir / "manifest.json",
                 json.dumps(man, ensure_ascii=False, indent=1))
    return man


def write_caption_zoom(key: str, out_dir: Path, root: Path = Path("."),
                       zoom: int = 2, scans: str = "scans",
                       overlap: int = 60, sheet_h: int = 1600,
                       client_w: int = 1450) -> list[dict]:
    """One caption block, magnified and sliced into strips that fill the client.

    The region is `caption_strips`' own, never hand-typed pixel bounds, and has pad 0: a
    zoom answers a question about a glyph inside the box.

    2x by default and `lines.ZOOM_MAX` the ceiling; past it magnification adds no
    evidence. Raises `ValueError` beyond that, or on a key that names no block.
    """
    from PIL import Image

    from .lines import ZOOM_MAX, sheet_namer, zoom_window

    if not 1 <= zoom <= ZOOM_MAX:
        raise ValueError(f"zoom is 1..{ZOOM_MAX}; {zoom} is past the ceiling, and "
                         "past it magnification stops adding evidence")
    ref, _, suffix = key.partition("|")
    if not suffix:
        raise ValueError(f"{key!r} is not a caption key — they are "
                         "`PP-NNN|<zone-suffix>`, as `harness fig sheets` labels "
                         "every strip and as the manifest lists them")
    strip = next((s for k, s, _ in caption_strips(ref, root, scans, pad=0.0)
                  if k == key), None)
    if strip is None:
        raise ValueError(f"{key} names no caption block on {ref}")

    window = zoom_window(zoom, client_w)
    step = max(1, window - overlap)
    resample = Image.Resampling.NEAREST
    strips = []
    for i, x in enumerate(range(0, max(1, strip.width - overlap), step)):
        s = strip.crop((x, 0, min(strip.width, x + window), strip.height))
        strips.append((f"{suffix}.{i}",
                       s.resize((s.width * zoom, s.height * zoom), resample)))

    sheets, index = compose_sheets(strips, out_dir, per_sheet=len(strips),
                                   sheet_w=client_w, max_h=sheet_h,
                                   name_for=sheet_namer(f"{ref}-zoom{zoom}"),
                                   producer=_sheet_producer(
                                       "harness fig zoom",
                                       "one caption block magnified in strips",
                                       {"store": "gt/fig", "scans": scans,
                                        "ref": ref, "key": key, "zoom": zoom}))
    return [{"sheet": str(out_dir / e["sheet"]), "key": key, "zoom": zoom,
             "strips": " ".join(e["items"])} for e in index]


def _add_text_line(blk, lines: list[str]):
    """One `TextLine` on a FigDesc block, carrying the block's own bbox verbatim.

    The bbox is copied rather than re-derived, so floats stay floats and the `TextLine`
    can never claim a region the block does not. The `String`s take no geometry, as none
    in `gt/ocr/` does.

    `save_caption_text` and `save_figs` must both write this one shape, which
    `block_text` reads.
    """
    from .zones import ALTO_NS

    tl = etree.SubElement(blk, f"{{{ALTO_NS}}}TextLine", {
        "ID": f"{blk.get('ID')}_l1",
        "HPOS": blk.get("HPOS"), "VPOS": blk.get("VPOS"),
        "WIDTH": blk.get("WIDTH"), "HEIGHT": blk.get("HEIGHT")})
    for line in lines:
        etree.SubElement(tl, f"{{{ALTO_NS}}}String", {"CONTENT": line})
    return tl


def block_text(blk) -> list[str]:
    """The printed lines a FigDesc `TextBlock` carries, or `[]`.

    One `String` per printed line inside one `TextLine`. A list, never joined: a hyphen at
    a break may be the book's compound (`Leaf-Tobacco`), which a join must keep, or a wrap
    (`attach-ing`), which it must drop. Nothing mechanical separates them, so the break
    is the evidence that the question exists.
    """
    return [s.get("CONTENT") or ""
            for tl in blk.iter("{*}TextLine")
            for s in tl.findall("{*}String")]


def save_caption_text(ref: str, root: Path = Path("."), texts: dict | None = None,
                      stamp: str | None = None) -> dict:
    """Write caption text into one page's `gt/fig/` ALTO, keeping the geometry.

    **Parses the tree and edits it; never rebuilds it**, so no id that keys this text can
    move and every coordinate stays. The `TextLine` goes under its block, after the
    `Shape`.

    `texts` maps a zone suffix to its list of printed lines. A block it does not name is
    left as it is; a suffix that names no FigDesc raises before anything is written, as
    does a page with no figure ALTO.

    Several `String`s under one `TextLine` occur only here (`_add_text_line`): no
    segmenter gave a caption's lines boxes of their own.

    Durability is `save_figs`': `.prev`, `.tmp`, `replace()`, and the journal.
    """

    ref = norm_ref(ref)
    texts = texts or {}
    p = alto_for(ref, root)
    if not p.exists():
        raise ValueError(f"{ref} has no figure ALTO — absence of the file is how "
                         f"this store says 'no figures here', and a caption "
                         f"cannot be written into a page that has none")
    tree = etree.parse(str(p))
    labels = _labels(tree)

    wrote, skipped = [], []
    for blk in tree.iter("{*}TextBlock"):
        if _block_label(blk, labels) != FIGDESC:
            continue
        suffix = zone_suffix(blk.get("ID"))
        lines = texts.get(suffix)
        if lines is None:
            skipped.append(suffix)
            continue
        for old in blk.findall("{*}TextLine"):
            blk.remove(old)
        tl = _add_text_line(blk, lines)
        # Indented as the block's existing children are, so that the next geometry save is
        # not a whitespace diff: `blk.text` indents `Shape`, whose tail closes the block.
        prev = blk.find("{*}Shape")
        if prev is not None and blk.text and not blk.text.strip():
            tl.tail, prev.tail = prev.tail, blk.text
        wrote.append(suffix)

    missing = sorted(set(texts) - set(wrote))
    if missing:
        raise ValueError(
            f"{ref}: {', '.join(missing)} name no GraphicZone-FigDesc on this "
            f"page. A block id's last field is the key this text is filed under, "
            f"and writing text for a block that is not there would put a reading "
            f"in a file with nothing to attach it to.")

    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
    tmp = tmp_for(p)
    # `lxml` ends the document without a newline; `save_figs`' `pretty_print` adds one, and
    # the two writers must not make whitespace diffs of each other's files.
    tree.write(str(tmp), encoding="UTF-8", xml_declaration=True)
    with tmp.open("ab") as fh:
        fh.write(b"\n")
    tmp.replace(p)
    with (fig_dir(root) / JOURNAL).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "ref": ref, "captions": wrote,
                             "untouched": skipped}, ensure_ascii=False) + "\n")
    return {"ref": ref, "written": len(wrote), "untouched": len(skipped),
            "blocks": wrote}


def caption_manifest(root: Path = Path(".")) -> dict:
    """The sheet manifest, or `{}` before `harness fig sheets` has run."""
    from .paths import caption_sheets_dir
    p = caption_sheets_dir(root) / "manifest.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def _chunk_sheets(items, per_sheet: int, max_h: int | None):
    """Split (label, image) pairs into sheet-sized runs, in order.

    `max_h` bounds the total height, because a viewer downscales a sheet taller than its
    display and so cancels the magnification. `per_sheet` cannot do that: strips differ in
    height. A single strip over `max_h` still gets a sheet.
    """
    run, used = [], GUTTER
    for label, im in items:
        cost = im.height + GUTTER
        if run and (len(run) >= per_sheet
                    or (max_h is not None and used + cost > max_h)):
            yield run
            run, used = [], GUTTER
        run.append((label, im))
        used += cost
    if run:
        yield run


def _sheet_producer(step: str, label: str, inputs: dict) -> provenance.Producer:
    """A contact sheet's producer, for the callers that build one.

    **No `source_sha256`**: a caption sheet tiles strips cut from many rasters, so there is
    no one master to digest. The single-raster cutters use `lines._raster_producer`, which
    carries one.
    """
    return provenance.Producer(step=step, label=label, kind="rule",
                               version=str(RASTER_VERSION), inputs=inputs)


def compose_sheets(items, out_dir: Path, per_sheet: int = 10, prefix: str = "sheet",
                   sheet_w: int = SHEET_W, max_h: int | None = None,
                   name_for=None, producer: provenance.Producer | None = None,
                   footer=None):
    """Tile (label, image) pairs into indexed composite sheets.

    Each strip gets its label (as far as the first `:`) in the left margin and a rule
    beneath it, so a reading keys back to a zone without relying on order. Strips wider
    than the sheet are scaled down; nothing is scaled up.

    `sheet_w` lets a caller rule scaling out: it costs little on a caption's ordinary
    words, but on a body line the question is whether a dot sits under a `g`, so
    `lines.write_line_sheets` sizes the sheet to the widest crop.

    `max_h` caps a sheet's height as well as its strip count; see `_chunk_sheets`.

    `footer`, an image as wide as the sheet, is pasted under the strips of every sheet and
    paid for out of `max_h`: `ocr zoom` hangs the glyph key there (`glyph_key.footer`).

    **`producer` is the caller's, because only the caller knows what was cut.** Each sheet
    takes that record with its own `n` and its first and last label, which join a sheet
    back to the lines on it.

    `name_for(labels) -> str` names each sheet after **what is on it**. Sequential
    `<prefix>-001.png` is only safe when a directory has one writer: two `--only`
    selections over one page would overwrite each other. Duplicates within a call, a line
    whose strips straddle two sheets, take a `-b`, `-c` suffix in chunk order.
    """
    from PIL import Image, ImageDraw, ImageFont
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype(FONT_PATH, 26)
    except OSError:
        font = ImageFont.load_default()

    sheets, index, used = [], [], {}
    foot_h = footer.height if footer is not None else 0
    budget = None if max_h is None else max(1, max_h - foot_h)
    for chunk in _chunk_sheets(items, per_sheet, budget):
        scaled = []
        for label, im in chunk:
            avail = sheet_w - LABEL_W - 20
            if im.width > avail:
                h = max(1, round(im.height * avail / im.width))
                im = im.resize((avail, h), Image.Resampling.LANCZOS)
            scaled.append((label, im))
        height = sum(im.height + GUTTER for _, im in scaled) + GUTTER + foot_h
        sheet = Image.new("L", (sheet_w, height), 255)
        draw = ImageDraw.Draw(sheet)
        y = GUTTER
        for label, im in scaled:
            sheet.paste(im.convert("L"), (LABEL_W, y))
            draw.text((10, y + 4), label.split(":")[0], fill=0, font=font)
            y += im.height + GUTTER
            draw.line([(0, y - GUTTER // 2), (sheet_w, y - GUTTER // 2)], fill=180, width=1)
        if footer is not None:
            sheet.paste(footer.convert("L"), (0, y))
        if name_for is None:
            stem = f"{prefix}-{len(sheets) + 1:03d}"
        else:
            stem = name_for([lab for lab, _ in chunk])
            k = used.get(stem, 0)
            used[stem] = k + 1
            if k:
                stem = f"{stem}-{chr(ord('b') + k - 1)}"
        path = out_dir / f"{stem}.png"
        labels = [lab for lab, _ in chunk]
        if producer is None:
            sheet.save(path)
        else:
            sheet.save(path, pnginfo=provenance.png_meta(replace(
                producer, inputs={**producer.inputs, "n": str(len(chunk)),
                                  "first": labels[0], "last": labels[-1]})))
        sheets.append(path)
        index.append({"sheet": path.name,
                      "items": [lab for lab, _ in chunk]})
    return sheets, index
