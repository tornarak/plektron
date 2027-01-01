"""`gt/zones/`: the page segmentation, its store and its checks.

A zone here is a **fixed-width band of the text column**: two clicks give its top and
bottom, and its left and right edges come from `config/zones.json` and the page's
measured column, never from the pointer. The book sets one measure, ~1794 px across all
three parts (see the config's `_provenance`), so a page's zones are a vertical partition
of one column, and a hand-drawn width would be an error the trainer learns.

This holds for zones only. A figure is a freely placed rectangle and lives in its own
store, `gt/fig/` (`harness/figures.py`); the two tracks share an editor and no geometry.

Every band saved here carries an **`mz_` id prefix** (`ID_PREFIX`), since nothing else in
an ALTO says which scheme drew it.

**Side (verso/recto) is not stored**, so validation never asks which side a page was
keyed as, only whether each zone's x-extent is one the page's column offers.

Beside the pages, all tracked:

    gt/zones/_train.lst        the training split, one filename per line
    gt/zones/_eval.lst         the held-out split; one filename per line
    gt/zones/_plate.lst        }  what a leaf is where it is not a text page,
    gt/zones/_blank.lst        }  one list per kind (`LEAF_KINDS`). A page in one
    gt/zones/_cover.lst        }  of these is in neither of the two above, and
    gt/zones/_map.lst          }  `is_exempt` is the question every caller asks
    gt/zones/_apparatus.lst    }  rather than naming a list
    gt/zones/_rule_exempt.json {ref: [rule-id, ...]} — order rules ruled on
    gt/zones/_ink_exempt.json  {ref: [{y0,y1,note}]} — bands of ink ruled not type,
                               each with the reason it was ruled so

`_journal.jsonl` and the `.prev`/`.tmp` pairs are recovery data and ignored. So is
`_ink_cache.json`, which is derived: the uncovered-ink verdict per page, written by
whatever last ran the check, stamped with the mtimes it was true for.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import time
from collections.abc import Callable
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, cast

from lxml import etree

from . import corrections as _corr
from . import farms, provenance, train
from . import zones_config as zc
from .layout import (
    page_files,
    px,
    recorded,
    ref_of,
    refuse_another_texts,
    shared,
    shared_rel,
    stem,
    stem_for,
    workspace_root,
)

if TYPE_CHECKING:
    from kraken.lib.vgsl import TorchVGSLModel
from .atomic import tmp_for, write_atomic
from .figures import page_alto, read_blocks, to_rect
from .look import once
from .ns import ALTO_NS
from .parallel import gpu_workers, pmap, ptrack
from .paths import scan_for  # re-exported; this module's callers name it here
from .refs import norm_ref, parse_ref

ZONEDIR = "gt/zones"
# Aliased from `farms.py`, which is the one declaration of every derived path.
SCANS = farms.SCANS

# The machine store: what the trained segmenter emitted, raw, with free polygons and
# kraken's own ids. Derived and gitignored, regenerable from `models/` and
# `scans/w-figs-blotted/`. There is no view over the pair: every reader names one.
MZDIR = "mz/zones"

# Marks a block drawn in this tool against a configured column. A block without it came
# from elsewhere and its width means something different.
#
# **Despite the name it has nothing to do with `mz/zones/`**: a machine's block has
# kraken's own id, or a `dp_` or `rule_` one, and never this.
ID_PREFIX = "mz_"

XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
SCHEMA_LOCATION = (f"{ALTO_NS} "
                   "http://www.loc.gov/standards/alto/v4/alto-4-2.xsd")

TRAIN_LST = "_train.lst"
EVAL_LST = "_eval.lst"

#: **What a leaf is, where it is not a text page.** A human has looked at it and ruled it
#: out of the transcription tracks, and out of train and eval alike: with no text column
#: it is neither an example of the layout nor a test of it. That is not "keyed and holds
#: nothing", nor "not reached yet".
#:
#: `gt/zones/`'s lists are written by a human's act alone; `llm/zones/`'s by agents, on two
#: witnesses (`leaves.accept`). No rule may derive one from figure boxes or from a
#: neighbouring page.
#:
#: Closed: an unknown value is refused.
LEAF_KINDS = ("plate", "blank", "cover", "map", "apparatus")

#: The splits a *text* page can be in.
TEXT_SPLITS = ("train", "eval")

#: One namespace: a page is `train` or `eval` when it is prose, and one of `LEAF_KINDS`
#: when it is not.
SPLITS = (*TEXT_SPLITS, *LEAF_KINDS)

#: Beside them in `gt/zones/`: the leaves the editor says are text.
TEXT_LST = "_text.lst"
#: Where the leaves out of the text on agents' word are listed, a list a kind as in `gt/`.
AGENTS = "llm/zones"

# Two kinds sharing an initial would leave one unreachable from the editor's keyboard.
assert len({k[0] for k in LEAF_KINDS}) == len(LEAF_KINDS), \
    "leaf kinds must have distinct initials; the editor keys off them"

# Which order rules a human has accepted on a page; not whether it is a text page.
RULE_EXEMPT_JSON = "_rule_exempt.json"

# Per-region exemptions from the ink check alone, each carrying a human reason: "this
# mark is not type". Scoped to a band, never the page, or the next dropped zone on the
# page would be hidden, and no other check can see one.
INK_EXEMPT_JSON = "_ink_exempt.json"
#: Measured indents a human has judged not to be paragraph openings. Not in
#: `_ink_exempt.json`, where "ruled" would then mean two things.
PARA_EXEMPT_JSON = "_para_exempt.json"
INK_CACHE_JSON = "_ink_cache.json"      # derived; ignored, like the journal
JOURNAL = "_journal.jsonl"

# What a page saved with no explicit mark becomes. Holding a page out has to be a
# deliberate act, or the held-out set drifts with keying order.
DEFAULT_SPLIT = "train"


def zone_dir(root: Path = Path("."), store: str = ZONEDIR) -> Path:
    """The directory a zone file lives in — `gt/zones/` unless told otherwise.

    Sidecar readers call it bare: a split, a rule exemption and an ink ruling are
    statements about a *page* and live only beside the human store. Pass a store only
    to read page geometry.
    """
    return root / store


def alto_for(ref: str, root: Path = Path("."), store: str = ZONEDIR) -> Path:
    return zone_dir(root, store) / f"{stem_for(ref, root)}.xml"




def raster_size(ref: str, root: Path = Path(".")) -> tuple[int, int]:
    """The page's pixel dimensions, read from the raster's header without decoding it."""
    from PIL import Image
    p = scan_for(ref, root)
    if not p.exists():
        raise FileNotFoundError(f"no raster for {norm_ref(ref)} at {p}")
    with Image.open(p) as im:
        return im.size


def load_itinerary(path: str | Path, root: Path = Path(".")) -> list[str]:
    """A work-list of refs, from an `.lst` file or a directory of page files.

    A list file has `chukchi-1-019.xml` per line (bare refs and paths also read); a
    directory means every page file in it.

    **An unparseable line is an error, never a skip**, as in `lines.parse_selection`: a
    dropped entry would be a page reported as covered and never visited.
    """
    p = Path(path)
    if not p.exists():
        p = root / path
    if not p.exists():
        raise ValueError(f"no itinerary at {path}")

    if p.is_dir():
        names = sorted(q.name for q in page_files(p, ".xml", root))
    else:
        names = [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines()
                 if ln.strip() and not ln.startswith("#")]

    out: list[str] = []
    for i, name in enumerate(names, start=1):
        stem = ref_of(Path(name).stem, root)
        try:
            ref = norm_ref(stem)
        except ValueError as e:
            raise ValueError(f"{p}:{i}: {name!r} is not a page ref — {e}") from e
        if ref not in out:
            out.append(ref)
    out.sort(key=parse_ref)

    missing = [r for r in out if not scan_for(r, root).exists()]
    if missing:
        raise ValueError(
            f"{p}: no raster for {', '.join(missing[:6])}"
            + (f" and {len(missing) - 6} more" if len(missing) > 6 else ""))
    return out


def zone_refs(root: Path = Path("."), store: str = ZONEDIR) -> list[str]:
    """Every ref with a zone file in this store, in (part, scan index) order.

    Deduped by **real path**, not by name, which is the README's unconditional rule.
    A census of files only: it omits every ruled leaf (see `settled_refs`).
    """
    out = []
    seen: set[Path] = set()
    for p in page_files(zone_dir(root, store), ".xml", root):
        try:
            # `exists()` follows the link, so a dangling entry is skipped; `resolve()`
            # is non-strict and would return the missing path. The OSError guard is for
            # symlink loops.
            if not p.exists():
                continue
            real = p.resolve()
        except OSError:
            continue
        if real in seen:
            continue
        seen.add(real)
        try:
            out.append(ref_of(p.stem, root))
        except ValueError:
            continue
    return sorted(set(out), key=parse_ref)


def read_zones(ref: str, root: Path = Path("."),
               with_points: bool = False, store: str = ZONEDIR) -> list[dict]:
    """This page's zones in reading order — `{label, x0, y0, x1, y1, id}`.

    Sorted by top edge, since document order is not guaranteed to be reading order.

    Empty for a page never keyed and equally for a file with no blocks in it;
    `has_zones` tells them apart.
    """
    out = []
    for b in read_blocks(alto_for(ref, root, store), with_points=with_points):
        out.append(to_rect(b, with_points))
    return sorted(out, key=lambda z: (z["y0"], z["x0"]))


def has_zones(ref: str, root: Path = Path("."), store: str = ZONEDIR) -> bool:
    """Whether this store holds a zone file for this page — zones in it or not.

    Ask it only where the file itself is the subject: an overwrite guard, a store
    census, "is there a prediction" against `MZDIR`. **It is never the answer to "has a
    human been through this page"**: a ruled leaf holds no zone file at all, its split
    mark being the record. That question is `keyed`.
    """
    return alto_for(ref, root, store).exists()


def settled_refs(root: Path = Path("."), store: str = ZONEDIR,
                 splits: dict[str, str] | None = None) -> list[str]:
    """Every page a human has been through: keyed zones, or a ruled leaf.

    Use this for a sweep or a page list; `zone_refs` is the file census and drops every
    ruled leaf, which holds no file. A machine store has no leaf rulings, so there the
    two agree.

    `splits` is an `own_splits` the caller already holds; loading re-reads every list.
    """
    refs = set(zone_refs(root, store))
    if store == ZONEDIR:
        splits = own_splits(root) if splits is None else splits
        refs |= {r for r, v in splits.items() if v in LEAF_KINDS}
    return sorted(refs, key=parse_ref)


def keyed(ref: str, root: Path = Path("."),
          splits: dict[str, str] | None = None) -> bool:
    """Has a human been through this page — by keying zones, or by ruling the leaf.

    Either takes the page off the worklist, so every caller that means "is there anything
    left to do here" asks this: the editor's `keyed` flag, its progress count, the
    itinerary's resume.

    **Never satisfied by a machine**: `has_zones(store=MZDIR)` here would let one
    `zones predict` sweep mark the whole corpus done.
    """
    splits = own_splits(root) if splits is None else splits
    return has_zones(ref, root) or is_exempt(ref, root, splits)


# ------------------------------------------------------------ column anchoring

def _content_rows(mask, width: int, cfg: dict) -> tuple[int, int] | None:
    """First and last row of real ink on the page, or None if there is none.

    `CONTENT_MIN_RUN` consecutive inked rows are required at each end, so a speck of dirt
    cannot stretch the band. The per-row threshold is a share of the page *width*, not of
    the densest row, which one black photograph would raise above every line of type.
    """
    import numpy as np
    row = mask.sum(axis=1)
    inked = row > max(3, int(width * cfg["view"]["content_ink_fraction"]))
    if not inked.any():
        return None
    run = CONTENT_MIN_RUN
    # A row qualifies as an end of the band only if it starts (or finishes) `run`
    # consecutive inked rows.
    ok = np.convolve(inked.astype(int), np.ones(run, dtype=int), "valid") == run
    hits = np.flatnonzero(ok)
    if not len(hits):
        return int(np.flatnonzero(inked)[0]), int(np.flatnonzero(inked)[-1])
    return int(hits[0]), int(hits[-1] + run - 1)


# Fewer consecutive inked rows than this at the top or bottom of a page is dirt. The
# shortest confirmed line of type is `3-005`'s centred `AFFINITY.`, 23 px of ink.
CONTENT_MIN_RUN = 4


def _column_runs(col, n_rows: int, a: dict) -> list[tuple[int, int]]:
    """Contiguous runs of inked columns in the profile, small gaps bridged.

    **Runs, not outermost columns**, because density cannot tell a text column from a
    mark in the margin: the stroke in `1-033`'s left margin is denser than any column of
    type on the page. Width can: the text block is one wide run, and a margin mark a
    narrow one with white paper beside it.

    `max_run_gap_px` bridges the white space inside a measure but not the margin.
    """
    import numpy as np
    inked = col > max(3, n_rows * a["ink_row_share"])
    idx = np.flatnonzero(inked)
    if not len(idx):
        return []
    gap = int(a["max_run_gap_px"])
    runs, start, prev = [], int(idx[0]), int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i - prev > gap:
            runs.append((start, prev))
            start = i
        prev = i
    runs.append((start, prev))
    return runs


def measure_frame(ref: str, root: Path = Path("."),
                  cfg: dict | None = None, mask=None) -> dict:
    """Where this page's text column sits, and how far down the leaf it runs.

    Both come off one raster read, which is the expensive part.

    `content` is a page-coordinate band with `view.content_pad_px` of air either side,
    clamped to the leaf. It is for the editor's **view** only: nothing validates against
    it.

    The measure's width is a property of the book and barely moves (1774-1797 px across
    20 line-precise pages). Where it *sits* is scan registration and moves by hundreds of
    pixels within a part, and up to 170 px between pages of the same parity, so neither a
    per-part constant nor verso/recto can place it: it is anchored per page off the ink.

    Method: column-wise ink over the middle band of the page (running head and footer
    excluded, a centred head being narrower than the measure), the runs of inked columns,
    then the left edge corrected by the calibrated pad, which is the systematic gap
    between an ink edge and a line box's edge.

    **Ink as wide as the measure places the column; any other width only bounds it.** A
    photograph running past the measure (`1-137`) or too little type to fill it (`1-248`)
    leaves the left and right edges naming different columns. The window then carries
    `x0_range`, the span between the two, and `_position_error` accepts a zone anywhere
    in it. `x0` stays the left edge's answer.

    With too little ink to measure (`1-330`) it falls back to the part's `fallback_x0`
    and reports `measured: false`, so the editor can say so.
    """
    from .lines import ink_mask
    cfg = cfg or zc.load_config(root)
    ref = norm_ref(ref)
    spec = zc.part_spec(cfg, ref)
    a = cfg["columns"]["anchor"]
    measure = zc.window_width(spec)
    pad = int(cfg["view"]["content_pad_px"])

    # `mask` is a page the caller has already decoded, the decode being the cost here.
    # Not to be named `ink`, which is a boolean on `validate_page`, nor `ink_mask`,
    # which would shadow the function.
    mask = ink_mask(mask if mask is not None else scan_for(ref, root))
    h, w = mask.shape

    rows = _content_rows(mask, w, cfg)
    content = ({"y0": max(0, rows[0] - pad), "y1": min(h, rows[1] + pad)}
               if rows else {"y0": 0, "y1": h})

    over = zc.override_windows(cfg, ref)
    if over is not None:
        return {"ref": ref, "columns": over, "measured": False,
                "source": "override", "content": content}

    band = mask[int(h * a["band_top"]):int(h * a["band_bottom"]), :]
    col = band.sum(axis=0)
    runs = _column_runs(col, band.shape[0], a)
    # Specks out by absolute width, then the SPAN of what survives, not the widest
    # single run: a sparse page fragments (`1-022` yields nine runs, none half the
    # measure wide, whose span is the measure).
    keep = [r for r in runs if r[1] - r[0] >= a["min_run_px"]]
    wide = keep if keep and (keep[-1][1] - keep[0][0]) >= measure * a["min_run_share"] \
        else []

    if wide:
        x0 = int(wide[0][0]) - int(a["ink_pad_left"])
        # The width is the invariant, so it comes from the config; the page's ink only
        # places it.
        x0 = max(0, min(x0, w - measure))
        right = int(wide[-1][1]) + int(a["ink_pad_right"]) - measure
        right = max(0, min(right, w - measure))
        win = {"x0": x0, "x1": x0 + measure}
        if abs(right - x0) > cfg["width_tolerance_px"]:
            win["x0_range"] = [min(x0, right), max(x0, right)]
        return {"ref": ref, "columns": [win],
                "measured": True, "source": "ink", "content": content,
                "detected": {"x0": int(wide[0][0]), "x1": int(wide[-1][1])},
                "runs_rejected": len(runs) - len(wide)}

    x0 = int(spec["fallback_x0"])
    return {"ref": ref, "columns": [{"x0": x0, "x1": x0 + measure}],
            "measured": False, "source": "fallback", "content": content}


def measure_columns(ref: str, root: Path = Path("."),
                    cfg: dict | None = None, mask=None) -> dict:
    """Back-compatible name for the horizontal half of `measure_frame`."""
    return measure_frame(ref, root, cfg, mask)


def page_windows(ref: str, root: Path = Path("."),
                 cfg: dict | None = None, mask=None) -> list[dict]:
    """Just the windows, for callers that do not care how they were arrived at."""
    return measure_frame(ref, root, cfg, mask)["columns"]


# ---------------------------------------------------------------- split marking

def _lst_path(root: Path, split: str) -> Path:
    """The list a split's members are named in. Derived from the name, so a kind added to
    `SPLITS` has its list by construction."""
    if split not in SPLITS:
        raise KeyError(f"{split!r} is not one of {', '.join(SPLITS)}")
    return zone_dir(root) / f"_{split}.lst"


def _read_lst(p: Path) -> list[str]:
    if not p.exists():
        return []
    return [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines()
            if ln.strip()]


def list_files(root: Path = Path(".")) -> list[Path]:
    """The lists that say which leaves are out of the text: the editor's and the agents'."""
    return ([_lst_path(root, k) for k in SPLITS] + [zone_dir(root) / TEXT_LST]
            + [_agents_lst(root, k) for k in LEAF_KINDS])


def own_splits(root: Path = Path(".")) -> dict[str, str]:
    """`{ref: split}` over the editor's lists — a text-page split, or what the leaf is.

    **What writes a store, trains, gates, or says a human has been here asks this**, never
    `load_splits`: a list rewritten off the two together would take an agent's word in as
    the editor's.

    A ref in more than one file resolves to the **most exclusionary** of them: any
    leaf kind over `eval` over `train`, so a contradiction never trains on a plate.
    `validate_corpus` reports the duplicate.

    **The leaf kinds do not rank against each other.** Of two on one page, whichever
    `SPLITS` names first is returned, which is no adjudication.
    """
    rank = {"train": 0, "eval": 1, **dict.fromkeys(LEAF_KINDS, 2)}
    out: dict[str, str] = {}
    for split in SPLITS:
        for name in _read_lst(_lst_path(root, split)):
            try:
                ref = ref_of(Path(name).stem, root)
            except ValueError:
                continue
            if ref not in out or rank[split] > rank[out[ref]]:
                out[ref] = split
    return out


def _agents_lst(root: Path, kind: str) -> Path:
    return Path(root) / AGENTS / f"_{kind}.lst"


def text_ruled(root: Path = Path(".")) -> set[str]:
    """The leaves the editor has said are text, whatever an agent calls them."""
    return {ref_of(Path(n).stem, root) for n in _read_lst(zone_dir(root) / TEXT_LST)}


def _write_lst(p: Path, refs, root: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, "".join(f"{stem_for(r, root)}.xml\n"
                            for r in sorted(refs, key=parse_ref)))


def rule_text(refs: list[str], root: Path = Path(".")) -> None:
    """The editor's word that these leaves are text: out of the leaf lists, a text split
    kept."""
    refs = {norm_ref(r) for r in refs}
    for kind in LEAF_KINDS:
        p = _lst_path(root, kind)
        held = {ref_of(Path(n).stem, root) for n in _read_lst(p)}
        if held & refs:
            _write_lst(p, held - refs, root)
    _write_lst(zone_dir(root) / TEXT_LST, text_ruled(root) | refs, root)


def _untext(refs, root: Path) -> None:
    held = text_ruled(root)
    if held & set(refs):
        _write_lst(zone_dir(root) / TEXT_LST, held - set(refs), root)


def agents_kinds(root: Path = Path("."), own: dict | None = None) -> dict[str, str]:
    """`{ref: kind}` for each leaf out of the text on agents' word alone (`leaves.accept`):
    the editor has said nothing of it."""
    own = own_splits(root) if own is None else own
    text = text_ruled(root)
    return {ref: kind for kind in LEAF_KINDS for n in _read_lst(_agents_lst(root, kind))
            if (ref := ref_of(Path(n).stem, root)) not in own and ref not in text}


def set_agents_kinds(mapping: dict[str, str], root: Path = Path(".")) -> None:
    """Record what agents settled each leaf is, `""` for text. **It deletes nothing**: a
    zone file a leaf already has stays, and is not read while the leaf is out."""
    mapping = {norm_ref(r): k for r, k in mapping.items()}
    if bad := set(mapping.values()) - {"", *LEAF_KINDS}:
        raise ValueError(f"a leaf kind is one of {', '.join(LEAF_KINDS)}, not {bad}")
    for kind in LEAF_KINDS:
        p = _agents_lst(root, kind)
        held = {ref_of(Path(n).stem, root) for n in _read_lst(p)}
        now = (held - set(mapping)) | {r for r, k in mapping.items() if k == kind}
        if now != held:
            _write_lst(p, now, root)


def load_splits(root: Path = Path(".")) -> dict[str, str]:
    """`own_splits`, and under it each leaf that is out of the text on agents' word
    (`agents_kinds`): what builds, rasters or reads the book asks this."""
    def read() -> dict[str, str]:
        own = own_splits(root)
        return agents_kinds(root, own) | own
    return dict(once(("splits", root), read))


def is_exempt(ref: str, root: Path = Path("."),
              splits: dict[str, str] | None = None) -> bool:
    """Is this leaf out of the transcription tracks, on the editor's word or agents'?

    **Every caller asks this; none spells the test itself.** A caller that looked for a
    filename in a list would fail open: rename the list and the test silently returns
    `False`, and a pass starts dispatching agents at plates.

    `splits` is a `load_splits` the caller already holds.
    """
    marked = (splits if splits is not None else load_splits(root)).get(
        norm_ref(ref))
    return marked in LEAF_KINDS


def set_split(ref: str, split: str, root: Path = Path(".")) -> dict:
    """Put this page in exactly one of the lists.

    Removes from **every** list in `SPLITS` before adding, so a page can never be in two,
    which would make the eval set meaningless while both files look plausible.
    """
    if split not in SPLITS:
        raise ValueError(f"split must be one of {', '.join(SPLITS)}, not {split!r}")
    ref = norm_ref(ref)
    name = f"{stem_for(ref, root)}.xml"
    zone_dir(root).mkdir(parents=True, exist_ok=True)
    for which in SPLITS:
        p = _lst_path(root, which)
        entries = [e for e in _read_lst(p) if e != name]
        if which == split:
            entries.append(name)
        entries = sorted(set(entries),
                         key=lambda e: parse_ref(ref_of(Path(e).stem, root)))
        write_atomic(p, "".join(e + "\n" for e in entries))
    if split in LEAF_KINDS:
        _untext([ref], root)
    return {"ref": ref, "split": split}


NUDGE_PX = 20


def page_departure(ref: str, root: Path) -> tuple[str, int]:
    """How far this page's gt departs from the prediction it may have come from.

    Returns a kind and the largest edge move in pixels, `10**9` where the shapes do
    not correspond at all. The kinds, weakest claim first:

        identical           the prediction ratified with nothing changed
        geometry only       same zones, same labels, edges moved
        a label differs     a human retyped something
        zone count differs  a human added, removed or split a zone
        no prediction       nothing to have copied

    That the two files differ says nothing by itself: a 5 px nudge is still the model's
    own segmentation. `NUDGE_PX` is where a boundary correction starts.

    Answered from the stores and not from git, whose answer expires when a file is
    touched and does not exist for a new volume.
    """
    if not has_zones(ref, root, MZDIR):
        return ("no prediction", 10**9)
    # `store` by keyword: `read_zones`'s third positional is `with_points`, and a store
    # passed there reads *gt both times* and reports every page identical.
    def key(store):
        return [(z["label"], z["y0"], z["y1"])
                for z in read_zones(ref, root, store=store)]
    g, m = key(ZONEDIR), key(MZDIR)
    if len(g) != len(m):
        return ("zone count differs", 10**9)
    if [z[0] for z in g] != [z[0] for z in m]:
        return ("a label differs", 10**9)
    shift = max((max(abs(a[1] - b[1]), abs(a[2] - b[2]))
                 for a, b in zip(g, m, strict=True)), default=0)
    return ("identical" if shift == 0 else "geometry only", shift)


def _independent(ref: str, root: Path, nudge_px: int | None = None) -> bool:
    """Whether a human's ruling on this page went beyond straightening the edges.

    What `remark_eval` selects on. A page whose every boundary moved `nudge_px` or less is
    **not** independent: it is the model's own output, and a held-out set of those
    measures how well the model agrees with itself.
    """
    nudge_px = px(root, NUDGE_PX) if nudge_px is None else nudge_px
    kind, shift = page_departure(ref, root)
    return kind != "identical" and shift > nudge_px


# The kinds `page_departure` returns and the field each takes in a composition row. The
# order is the strength scale, weakest claim about the human first.
DEPARTURE_KINDS = (
    ("identical", "identical"),
    ("geometry only", "geometry_only"),
    ("a label differs", "label_differs"),
    ("zone count differs", "zone_count_differs"),
    ("no prediction", "no_prediction"),
    # Off the scale, not at its end: a leaf has no correct segmentation to have departed
    # from, and would otherwise read as `no prediction`, the strongest claim here. Kept
    # as a row, so the denominator does not shrink silently.
    ("not a text page", "not_a_text_page"),
)


def departures(refs: list[str], root: Path = Path("."),
               nudge_px: int | None = None,
               tick: Callable | None = None) -> list[dict]:
    """Per page: how far the human ruling went beyond the prediction it started from.

    `shift_px` is null where `page_departure` returned its sentinel, there being no
    per-edge correspondence to measure.

    **`train diff zones` prints two thresholds that are not the same number.** `zone_diff`'s
    `edge` fires above `min_zone_h_px` (30) and asks whether this is a different
    segmentation; `NUDGE_PX` (20) asks whether the human went beyond straightening
    edges. So a page can report no differences and still count independent (`1-052`, at
    22 px). Moving `NUDGE_PX` moves what `remark_eval` selects.
    """
    nudge_px = px(root, NUDGE_PX) if nudge_px is None else nudge_px
    splits = own_splits(root)
    out = []
    for ref in ptrack(refs, tick):
        ref = norm_ref(ref)
        split = splits.get(ref, "")
        kind, shift = ("not a text page", 10**9) if split in LEAF_KINDS \
            else page_departure(ref, root)
        out.append({
            "ref": ref,
            "split": split,
            "kind": kind,
            "shift_px": shift if kind in ("identical", "geometry only") else None,
            # A leaf is not independent evidence, though its sentinel shift would carry
            # it past the threshold.
            "independent": (kind not in ("identical", "not a text page")
                            and shift > nudge_px),
        })
    return out


def departure_composition(rows: list[dict],
                          nudge_px: int = NUDGE_PX) -> list[dict]:
    """`departures` rolled up per split: what a split is *made of*, to be read beside any
    recall figure over it (see `_independent`)."""
    by_split: dict[str, list[dict]] = {}
    for r in rows:
        by_split.setdefault(r["split"] or "(unsplit)", []).append(r)
    out = []
    for split in sorted(by_split):
        rs = by_split[split]
        counts = {field: sum(1 for r in rs if r["kind"] == kind)
                  for kind, field in DEPARTURE_KINDS}
        out.append({"split": split, "pages": len(rs), **counts,
                    "independent": sum(1 for r in rs if r["independent"]),
                    "nudge_px": nudge_px})
    return out


def _spread(items: list, k: int) -> list:
    """`k` items spread evenly through the sequence. The first `k` would be a contiguous
    run of the book: one chapter, one layout."""
    if k <= 0 or not items:
        return []
    if k >= len(items):
        return list(items)
    return [items[i * len(items) // k] for i in range(k)]


def set_splits(mapping: dict[str, str], root: Path = Path(".")) -> dict:
    """Assign many pages at once, rewriting each list exactly once.

    Use this and not a loop over `set_split`, which rewrites every list per call and
    leaves a valid-looking intermediate state after each page. Pages not named keep
    whatever they had.
    """
    for split in mapping.values():
        if split not in SPLITS:
            raise ValueError(f"split must be one of {', '.join(SPLITS)}, not {split!r}")
    current = own_splits(root)
    current.update({norm_ref(r): s for r, s in mapping.items()})
    zone_dir(root).mkdir(parents=True, exist_ok=True)
    counts = {}
    for split in SPLITS:
        refs = sorted((r for r, s in current.items() if s == split), key=parse_ref)
        counts[split] = len(refs)
        write_atomic(_lst_path(root, split),
                     "".join(f"{stem_for(r, root)}.xml\n" for r in refs))
    _untext([norm_ref(r) for r, s in mapping.items() if s in LEAF_KINDS], root)
    return counts


def mark(refs: list[str], split: str, root: Path = Path("."),
         commit: bool = False) -> list[dict]:
    """Put each named page in `split`: a text-page split or a leaf kind.

    The editor's ruling, for a caller that has looked at many leaves at once (a contact
    sheet). A leaf kind goes through `clear_leaf`, so it is the editor's act exactly: the
    zone files dropped with `.prev`, the journal written. A text split goes through
    `set_splits`.

    Nothing here refuses a move, since each ref is named; `was` in every row lets a
    preview show which marks would change.
    """
    if split not in SPLITS:
        raise ValueError(f"split must be one of {', '.join(SPLITS)}, not {split!r}")
    refs = [norm_ref(r) for r in refs]
    before = own_splits(root)
    rows = [{"ref": r, "was": before.get(r, ""), "now": split,
             "dropped": len(read_zones(r, root)) if split in LEAF_KINDS
                        and alto_for(r, root).exists() else 0}
            for r in refs]
    if commit:
        if split in LEAF_KINDS:
            for r in refs:
                clear_leaf(r, root, split=split)
        else:
            set_splits(dict.fromkeys(refs, split), root)
    return rows


def remark_eval(root: Path = Path("."), fraction: float = 0.20,
                commit: bool = False, tick: Callable | None = None) -> dict:
    """Move a fraction of `train` into `eval`, per part, independent pages first.

    **Additive: nothing already in `eval` or ruled a leaf is touched**, each of those
    marks being a human's judgement.

    - **Stratified by part**, proportionally to each part's own `train` count: the parts
      were keyed in very different ways, and a score on one says nothing about another.
    - **Independent pages first** (`_independent`). Where a part has too few, the quota is
      filled from the rest, and the report says how many of each went in, which the
      resulting eval figure has to be read against.
    - **Spread** (`_spread`) within each of those two groups.

    Reports without writing unless `commit`.
    """
    splits = own_splits(root)
    train = sorted((r for r, s in splits.items() if s == "train"), key=parse_ref)
    target = round(fraction * len(train))

    by_part: dict[str, list[str]] = {}
    for ref in train:
        by_part.setdefault(ref.split("-")[0], []).append(ref)

    # Largest-remainder, so the per-part quotas sum to the target exactly.
    exact = {p: target * len(rs) / len(train) for p, rs in by_part.items()}
    quota = {p: int(v) for p, v in exact.items()}
    for p in sorted(exact, key=lambda p: -(exact[p] - quota[p]))[:target - sum(quota.values())]:
        quota[p] += 1

    # `_independent` reads both stores per ref and is the whole cost here.
    independent = {r for r in ptrack(train, tick) if _independent(r, root)}

    picked, rows = [], []
    for part in sorted(by_part):
        indep = [r for r in by_part[part] if r in independent]
        rest = [r for r in by_part[part] if r not in independent]
        take = _spread(indep, quota[part])
        fill = _spread(rest, quota[part] - len(take))
        picked += take + fill
        rows.append({"part": part, "train": len(by_part[part]),
                     "quota": quota[part], "independent": len(take),
                     "filled": len(fill), "pool_independent": len(indep)})

    if commit:
        for ref in picked:
            set_split(ref, "eval", root)

    after = own_splits(root)
    return {"committed": commit, "fraction": fraction,
            "moved": len(picked),
            "eval_before": sum(1 for s in splits.values() if s == "eval"),
            "eval_after": sum(1 for s in after.values() if s == "eval")
                          if commit else
                          sum(1 for s in splits.values() if s == "eval") + len(picked),
            "parts": rows,
            "refs": " ".join(sorted(picked, key=parse_ref))}


# ------------------------------------------------------------------ exemptions

def load_exempt(root: Path = Path(".")) -> dict[str, list[str]]:
    data = _corr.read_rulings(zone_dir(root) / RULE_EXEMPT_JSON)
    return {k: list(v) for k, v in data.items() if not k.startswith("_")}


def set_exempt(ref: str, rules: list[str], root: Path = Path(".")) -> dict:
    """Record which order rules a human has ruled on for this page.

    A tracked sidecar, not an attribute in the ALTO, because an eScriptorium round trip
    silently drops anything the schema does not know.
    """
    ref = norm_ref(ref)
    data = load_exempt(root)
    if rules:
        data[ref] = sorted(set(rules))
    else:
        data.pop(ref, None)
    p = zone_dir(root) / RULE_EXEMPT_JSON
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {"_about": ("Order rules a human has looked at and accepted, per page. A "
                      "listed rule still reports — it is flagged `exempted`, never "
                      "hidden. Keyed PP-NNN.")}
    doc.update({k: data[k] for k in sorted(data, key=parse_ref)})
    write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return {"ref": ref, "exempt": data.get(ref, [])}


def load_ink_exempt(root: Path = Path(".")) -> dict[str, list[dict]]:
    """Zone-level rulings: ink the zoning legitimately does not cover.

    The line layer's are `corrections.load_ink_exempt`, over its own file and answering
    its own question.
    """
    return _corr.load_exemptions(zone_dir(root))


def ink_stamp(ref: str, root: Path = Path(".")) -> list[int]:
    """The mtimes a cached ink verdict is valid for: this page's zones, the exemption
    ledger and the page's figure boxes, the three files that can change the answer.

    `mtime_ns`, not `mtime`: an integer compares exactly through JSON, and two saves a few
    milliseconds apart have to be distinguishable.
    """
    from .figures import page_alto
    out = []
    for p in (alto_for(ref, root), zone_dir(root) / INK_EXEMPT_JSON, page_alto(ref, root)):
        try:
            out.append(p.stat().st_mtime_ns)
        except OSError:
            out.append(0)
    return out


def load_ink_cache(root: Path = Path(".")) -> dict[str, dict]:
    p = zone_dir(root) / INK_CACHE_JSON
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return {k: v for k, v in data.items() if not k.startswith("_")}


def cached_ink(ref: str, root: Path = Path("."),
               cache: dict | None = None) -> dict | None:
    """This page's stored verdict, or None if it was never asked or has gone stale.

    Never the stale record: it would be drawn in the same column as a live one, and
    unknown is a state the page list can show.

    `cache` is a `load_ink_cache` the caller already holds, for asking about many pages.
    The stamp is compared against the files' live mtimes either way, so a page saved
    since the cache was read still yields None.
    """
    ref = norm_ref(ref)
    hit = (load_ink_cache(root) if cache is None else cache).get(ref)
    if hit and hit.get("stamp") == ink_stamp(ref, root):
        return hit
    return None


def _ink_verdict(ref: str, report: dict, root: Path) -> dict:
    """One `validate_page(ink=True)` result reduced to its cache record.

    Four states: `ink`, `ruled`, `clean`, `skip`. `ruled` must stay apart from `clean`:
    every band excused by a human is not the same as none found.
    """
    if not report.get("ink_checked"):
        # Not keyed, or ruled not a text page. "clean" would be a claim.
        rec: dict[str, object] = {
            "state": "skip", "bands": 0, "ruled": 0, "marks": 0, "stale": 0,
            "note": ""}
    else:
        # A `mark` is measured not to be type (`validate_page`): counted, never
        # live, and kept apart from `ruled`, which is a human's call.
        marks = [b for b in report["uncovered"] if b.get("mark")]
        live = [b for b in report["uncovered"]
                if not b.get("exempted") and not b.get("mark")]
        ruled = [b for b in report["uncovered"] if b.get("exempted")]
        stale = [w for w in report["warnings"]
                 if w["rule"] == "stale-ink-exemption"]
        rec = {"state": "ink" if live else ("ruled" if ruled else "clean"),
               "bands": len(live), "ruled": len(ruled), "marks": len(marks),
               "stale": len(stale),
               "note": "; ".join(
                   [f"y={b['vpos']}..{b['vpos'] + b['height']}" for b in live]
                   + [f"y={b['vpos']}..{b['vpos'] + b['height']} ruled: {b['note']}"
                      for b in ruled]
                   + [f"y={b['vpos']}..{b['vpos'] + b['height']} mark: {b['mark']}"
                      for b in marks] + [w["detail"] for w in stale])}
    rec["stamp"] = ink_stamp(ref, root)
    return rec


def _write_ink_cache(data: dict[str, dict], root: Path) -> None:
    """The whole cache, sorted by ref, written through a temp and renamed.

    The temp comes from `tmp_for`, one per process: the editor saves while a sweep runs,
    and two writers sharing one temp would interleave their bytes.
    """
    p = zone_dir(root) / INK_CACHE_JSON
    p.parent.mkdir(parents=True, exist_ok=True)
    doc = {"_about": ("Derived and disposable: the uncovered-ink verdict for each "
                      "page, cached because it is the one check that reads the "
                      "raster. `stamp` is the mtimes of the page's ALTO, of "
                      "_ink_exempt.json and of its figure boxes; an entry whose stamp no longer matches is "
                      "unknown, not stale-but-usable. Delete this file freely — "
                      "keying refills it.")}
    doc.update({k: data[k] for k in sorted(data, key=parse_ref)})
    tmp = tmp_for(p)
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    tmp.replace(p)


def record_ink(ref: str, report: dict, root: Path = Path(".")) -> dict:
    """Reduce one `validate_page(ink=True)` result to a verdict, and store it.

    The ink pass reads the raster, too slow for the page list to run on render, so the
    list reads what opening and saving a page already computed. This is for the editor's
    single pages; a sweep uses `record_ink_many`.
    """
    ref = norm_ref(ref)
    rec = _ink_verdict(ref, report, root)
    data = load_ink_cache(root)
    data[ref] = rec
    _write_ink_cache(data, root)
    return dict(rec, ref=ref)


def record_ink_many(items, root: Path = Path(".")) -> list[dict]:
    """Verdicts for many pages, `items` being `[(ref, report)]`: read once, written once.

    `record_ink` rewrites the **whole** file, so calling it per page is quadratic, and
    calling it from several workers drops every verdict but the last.
    """
    data = load_ink_cache(root)
    out = []
    for ref, report in items:
        ref = norm_ref(ref)
        rec = _ink_verdict(ref, report, root)
        data[ref] = rec
        out.append(dict(rec, ref=ref))
    _write_ink_cache(data, root)
    return out


ZONE_EXEMPT_ABOUT = (
    "Bands of ink the **zoning** legitimately does not cover — smudges, gutter "
    "blobs, offset from the facing page. Each carries the reason it was ruled "
    "so, and each is scoped to its own band: exempting a whole page's ink check "
    "would hide the next dropped zone on it. A matched band still reports, "
    "flagged `exempted` and carrying its note. This is the *zone* layer; ink "
    "inside a zone that no line covers is `lines gaps`'s question and lives in "
    "gt/lines/_ink_exempt.json. Keyed PP-NNN.")


def set_ink_exempt(ref: str, regions: list[dict],
                   root: Path = Path(".")) -> dict:
    """Record bands of ink on this page that a human has ruled the zoning need
    not cover.

    **A reason is required**, which `corrections.clean_regions` enforces for both layers.
    Scoped to a band, never to the page: the next dropped zone on the leaf must still
    report.

    **This settles the zone-level question only.** Whether a line was dropped in the band
    is a different claim, ruled in `corrections.set_ink_exempt`'s own file.
    """
    ref = norm_ref(ref)
    clean = _corr.clean_regions(ref, regions)
    data = load_ink_exempt(root)
    if clean:
        data[ref] = clean
    else:
        data.pop(ref, None)
    _corr.write_exemptions(zone_dir(root), data, ZONE_EXEMPT_ABOUT)
    return {"ref": ref, "ink_exempt": data.get(ref, [])}


# Shared with the line layer, so the two cannot disagree about which band a region covers.
_ink_excuse = _corr.ink_excuse


# ---------------------------------------------------------------- ALTO writing

def _id_ordinal(block_id: str) -> int:
    """The trailing integer of a block id, or 0 where there is none.

    For `build_alto`'s minter, which must not reuse an ordinal a caller supplied. An
    eScriptorium id (`eSc_textblock_ca04178c`) reads 0 and constrains nothing.
    """
    tail = (block_id or "").rsplit("_", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def build_alto(ref: str, zones: list[dict], size: tuple[int, int],
               id_prefix: str = ID_PREFIX,
               root: Path = Path(".")) -> etree._ElementTree:
    """One page's zones as an eScriptorium-shaped ALTO 4.2 tree.

    In the export dialect, so the file goes straight into `ketos segtrain` or back into
    eScriptorium without a converter.

    **No `TextLine` anywhere**, as in `gt/fig/`: a line would be a second claim about the
    page that nothing here verified.

    `PrintSpace` is the whole page and carries no information. Coordinates are in raster
    space, so the ALTO→raster scale is 1.0 *for files written here*; readers still go
    through `figures._scale_for`, since a file may not have been.
    """
    w, h = size
    nsmap = {None: ALTO_NS, "xsi": XSI_NS}
    alto = etree.Element(f"{{{ALTO_NS}}}alto", nsmap=nsmap)
    alto.set(f"{{{XSI_NS}}}schemaLocation", SCHEMA_LOCATION)

    desc = etree.SubElement(alto, f"{{{ALTO_NS}}}Description")
    etree.SubElement(desc, f"{{{ALTO_NS}}}MeasurementUnit").text = "pixel"
    src = etree.SubElement(desc, f"{{{ALTO_NS}}}sourceImageInformation")
    etree.SubElement(src, f"{{{ALTO_NS}}}fileName").text = f"{stem_for(ref, root)}.png"

    ordered = sorted(zones, key=lambda z: (z["y0"], z["x0"]))
    # Only the labels this page uses are declared, so the tag list cannot drift from the
    # page's contents.
    tags = etree.SubElement(alto, f"{{{ALTO_NS}}}Tags")
    tag_id: dict[str, str] = {}
    for z in ordered:
        if z["label"] in tag_id:
            continue
        tid = f"BT{len(tag_id) + 1}"
        tag_id[z["label"]] = tid
        etree.SubElement(tags, f"{{{ALTO_NS}}}OtherTag", {
            "ID": tid, "LABEL": z["label"],
            "DESCRIPTION": f"block type {z['label']}"})

    layout = etree.SubElement(alto, f"{{{ALTO_NS}}}Layout")
    page = etree.SubElement(layout, f"{{{ALTO_NS}}}Page", {
        "WIDTH": str(w), "HEIGHT": str(h), "PHYSICAL_IMG_NR": "0",
        "ID": "eSc_dummypage_"})
    ps = etree.SubElement(page, f"{{{ALTO_NS}}}PrintSpace", {
        "HPOS": "0", "VPOS": "0", "WIDTH": str(w), "HEIGHT": str(h)})

    # A block that arrives carrying an `id` keeps it; only the rest are minted, and
    # they are minted *past* the highest ordinal present rather than by position.
    #
    # The zone store never supplies one, nothing pointing at a zone id. The figure store
    # must: caption text is keyed by the last field of the block id
    # (`figures.zone_suffix`), so minting by position would let a figure drawn above
    # another re-point every caption below it at the wrong picture, and no check would
    # see it.
    nxt = max((_id_ordinal(z["id"]) for z in ordered if z.get("id")), default=0) + 1
    for z in ordered:
        x0, y0 = int(round(z["x0"])), int(round(z["y0"]))
        x1, y1 = int(round(z["x1"])), int(round(z["y1"]))
        if z.get("id"):
            block_id = z["id"]
        else:
            block_id = f"{id_prefix}{ref}_{nxt:03d}"
            nxt += 1
        blk = etree.SubElement(ps, f"{{{ALTO_NS}}}TextBlock", {
            "HPOS": str(x0), "VPOS": str(y0),
            "WIDTH": str(x1 - x0), "HEIGHT": str(y1 - y0),
            "ID": block_id, "TAGREFS": tag_id[z["label"]]})
        shape = etree.SubElement(blk, f"{{{ALTO_NS}}}Shape")
        etree.SubElement(shape, f"{{{ALTO_NS}}}Polygon", {
            "POINTS": f"{x0} {y0} {x1} {y0} {x1} {y1} {x0} {y1}"})
    return etree.ElementTree(alto)


def save_zones(ref: str, zones: list[dict], root: Path = Path("."),
               split: str | None = None, exempt: list[str] | None = None,
               stamp: str | None = None) -> dict:
    """Write one page's zones, atomically, and record the save.

    Durable as `review.save_decisions` is: copy to `.prev`, write `.tmp`, `replace()`, then
    append to the journal. Two saves in a row destroy `.prev`; nothing destroys the
    journal.

    `zones` carry resolved coordinates; nothing here knows what a side is.

    **An empty text page is refused.** The sweep and the page list would count it as
    keyed while it recorded no judgement. No layout rule can be configured to allow it.

    **A leaf kind writes no file at all**: it hands off to `clear_leaf`, which removes the
    page's zone files and leaves the mark as the whole record. That is also the repair for
    a page keyed *before* it was ruled.
    """
    ref = norm_ref(ref)
    effective = split or own_splits(root).get(ref) or DEFAULT_SPLIT
    if not zones and effective not in LEAF_KINDS:
        raise ValueError(
            f"{ref} has no zones and is marked {effective!r} — an empty text page "
            "is indistinguishable from one nobody has reached, so it would be "
            "counted as keyed while recording nothing. Three ways out, and they say "
            "different things: **say what the leaf is** if it is not a text page "
            f"({', '.join(LEAF_KINDS)}); key it if it is a text page; or **delete "
            f"it** — `harness zones delete {ref} --commit`, or `X` in the editor — "
            "if it should not be in the store at all. That third one is reachable "
            "from here: a page keyed and then emptied has no other way to be "
            "withdrawn.")
    if effective in LEAF_KINDS:
        return clear_leaf(ref, root, effective, exempt=exempt, stamp=stamp)
    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    size = raster_size(ref, root)
    tree = build_alto(ref, zones, size, root=root)

    p = alto_for(ref, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
    tmp = tmp_for(p)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8",
               standalone=None, pretty_print=True)
    tmp.replace(p)

    if exempt is not None:
        set_exempt(ref, exempt, root)
    marked = own_splits(root).get(ref)
    if split is not None:
        set_split(ref, split, root)
    elif marked is None:
        set_split(ref, DEFAULT_SPLIT, root)

    counts: dict[str, int] = {}
    for z in zones:
        counts[z["label"]] = counts.get(z["label"], 0) + 1
    with (zone_dir(root) / JOURNAL).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "ref": ref, "zones": len(zones),
                             "labels": counts,
                             "split": split or marked or DEFAULT_SPLIT},
                            ensure_ascii=False) + "\n")
    return {"ref": ref, "path": str(p), "zones": len(zones),
            "split": split or marked or DEFAULT_SPLIT,
            "labels": " ".join(f"{k}:{v}" for k, v in sorted(counts.items()))}


def clear_leaf(ref: str, root: Path = Path("."), split: str = "",
               exempt: list[str] | None = None,
               stamp: str | None = None) -> dict:
    """Rule a leaf out of the text tracks: keep the mark, drop its zone files.

    **`exempt => no zones`.** A leaf has no text column, so there is nothing for a zone to
    be, and the leaf kind in the split lists is the whole record. A plate's running title
    is deliberately not zoned: the folio propagates through the seam ledger
    (`harness/state.py`).

    Not `delete_zones`, which withdraws the page from the store, mark and all.

    The `mz/zones/` prediction goes too: a segmenter asked about a leaf does not decline,
    it finds a column anyway, paragraphs on blank paper included.

    `.prev` for each file and a journal row, since this deletes tracked work.
    """
    ref = norm_ref(ref)
    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    split = split or own_splits(root).get(ref) or ""
    # `save_zones`' key set, so a caller need not know which of the two ran. `zones` is
    # what the page holds *now*, zero, which the editor writes into its store selector;
    # `dropped` is what was taken away. The client keys its redraw off `cleared`.
    out = {"ref": ref, "path": str(alto_for(ref, root)), "zones": 0,
           "split": split, "labels": "", "dropped": 0, "cleared": ""}
    gone = []
    # `llm/zones/` with them: bands published before a human ruled the leaf.
    for store in (ZONEDIR, MZDIR, "llm/zones"):
        p = alto_for(ref, root, store)
        if not p.exists():
            continue
        if store == ZONEDIR:
            out["dropped"] = len(read_zones(ref, root, store=store))
        p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
        p.unlink()
        gone.append(store)
    out["cleared"] = " ".join(gone)

    if exempt is not None:
        set_exempt(ref, exempt, root)
    if split:
        set_split(ref, split, root)
    with (zone_dir(root) / JOURNAL).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "ref": ref, "zones": 0,
                             "labels": {}, "split": split,
                             "dropped": out["dropped"],
                             "cleared": out["cleared"]},
                            ensure_ascii=False) + "\n")
    return out


def delete_zones(ref: str, root: Path = Path("."), commit: bool = False,
                 stamp: str | None = None) -> dict:
    """Un-key a page: remove its file and every mark that referred to it.

    For a page keyed in error, which `save_zones` cannot express, as it refuses an empty
    text page. The marks go too, or `_train.lst` would name a file that does not exist;
    **but a page held out stays held out** (`kept`), as one is that nobody has keyed yet, or
    keyed again it would come back as a page to train on.

    `.prev` keeps the file one deep, the journal records the act, and `commit` is
    required.
    """
    ref = norm_ref(ref)
    p = alto_for(ref, root)
    splits = own_splits(root)
    rules = load_exempt(root).get(ref, [])
    ink_ex = load_ink_exempt(root).get(ref, [])
    zones = read_zones(ref, root) if p.exists() else []

    out = {"ref": ref, "path": str(p), "exists": p.exists(),
           "zones": len(zones), "split": splits.get(ref) or "",
           "kept": "eval" if splits.get(ref) == "eval" else "",
           "rule_exemptions": " ".join(rules),
           "ink_exemptions": len(ink_ex), "committed": commit}
    if not p.exists():
        out["note"] = "nothing to delete"
        return out
    if not commit:
        out["note"] = "preview only — pass --commit to delete"
        return out

    p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
    p.unlink()
    # Out of every other list. `set_split` has no "unset", so they are rewritten without it.
    for which in SPLITS:
        if which == out["kept"]:
            continue
        q = _lst_path(root, which)
        entries = [e for e in _read_lst(q) if e != f"{stem_for(ref, root)}.xml"]
        write_atomic(q, "".join(e + "\n" for e in entries))
    if rules:
        set_exempt(ref, [], root)
    if ink_ex:
        set_ink_exempt(ref, [], root)

    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with (zone_dir(root) / JOURNAL).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"deleted_at": stamp, "ref": ref,
                             "zones": len(zones),
                             "split": splits.get(ref) or ""},
                            ensure_ascii=False) + "\n")
    return out


# ---------------------------------------------------------------- validation

def _is_rectangle(points: str, x0: int, y0: int, x1: int, y1: int) -> bool:
    """Whether a `POINTS` string is the axis-aligned rectangle its bbox claims.

    Everything this tool writes is one; the check is for a file hand-edited or
    round-tripped through eScriptorium, where a zone can be dragged into any shape and the
    fixed-measure claim stops holding.
    """
    try:
        vals = [float(v) for v in points.split()]
    except ValueError:
        return False
    if len(vals) != 8:
        return False
    corners = {(round(vals[i]), round(vals[i + 1])) for i in range(0, 8, 2)}
    return corners == {(x0, y0), (x1, y0), (x1, y1), (x0, y1)}


def _overlap(a: dict, b: dict) -> int:
    """Overlapping area's shorter side, or 0 if the two do not overlap at all.

    **Both axes, never just the vertical**: a two-column page puts two zones at the same
    height on purpose (`3-005`'s gazetteer).
    """
    dx = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    dy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    return 0 if dx <= 0 or dy <= 0 else min(dx, dy)


def _width_error(z: dict, measure: int, tol: float) -> str | None:
    """Whether this zone is the book's measure wide. The cheap half of the check.

    The **width** is knowable from the config alone, so every sweep tests it; the
    **position** varies per page and needs the raster, so `_position_error` waits for
    `--ink`.
    """
    w = z["x1"] - z["x0"]
    off = abs(w - measure)
    if off <= tol:
        return None
    return (f"is {w} px wide against the part's {measure} px measure "
            f"({off} px out, tolerance {tol:.0f})")


def _position_error(z: dict, windows: list[dict], tol: float) -> str | None:
    """Whether this zone sits on the page's own measured column, or, where the ink only
    bounds the column (`x0_range`), on any column it allows."""
    if not windows:
        return "no column could be measured or configured for this page"

    def off(w: dict) -> float:
        lo, hi = w.get("x0_range", (w["x0"], w["x0"]))
        width = w["x1"] - w["x0"]
        at = min(max(z["x0"], lo), hi)
        return max(abs(z["x0"] - at), abs(z["x1"] - (at + width)))

    offs = [off(w) for w in windows]
    best_off = min(offs)
    best = windows[offs.index(best_off)]
    if best_off <= tol:
        return None
    return (f"x {z['x0']}..{z['x1']} is {best_off:.0f} px off the column measured "
            f"on this page ({best['x0']}..{best['x1']}); tolerance is {tol:.0f}")


def uncovered_ink(ref: str, zones: list[dict], root: Path = Path("."),
                  cfg: dict | None = None,
                  windows: list[dict] | None = None, mask=None) -> list[dict]:
    """Bands of ink inside the text column that no zone and no figure accounts for.

    The only check that consults the page and not just the file: nothing in an ALTO can
    show that the segmenter dropped a zone. Measured as `lines.line_gaps` measures a
    dropped line, with the same `ink_bands`, the same thresholds and the same measured
    window. Keep the window the same in both, or a band one side reports never reaches
    the editor that could rule on it.

    Figure zones are masked, or every illustrated page reports its own artwork.

    **Bounded by the page's column**, so it finds dropped *body* material only, not a
    folio or a head set outside the measure.
    """
    import numpy as np

    from .figures import page_zones as fig_zones
    from .lines import COLUMN_GAP, COVER_PAD, MIN_BAND_H, ink_bands, ink_mask

    cfg = cfg or zc.load_config(root)
    ref = norm_ref(ref)
    mask = ink_mask(mask if mask is not None else scan_for(ref, root))
    h = mask.shape[0]
    windows = windows or page_windows(ref, root, cfg, mask)

    covered = np.zeros(h, dtype=bool)
    pad = px(root, COVER_PAD)
    for box in list(zones) + [{"y0": z["vpos"], "y1": z["vpos"] + z["height"]}
                              for z in fig_zones(ref, root)]:
        covered[max(0, int(box["y0"]) - pad):min(h, int(box["y1"]) + pad)] = True

    x0 = min(int(win["x0"]) for win in windows)
    x1 = max(int(win["x1"]) for win in windows)
    return _merge_bands(ink_bands(mask, x0, x1, covered, min_h=px(root, MIN_BAND_H),
                                  gap=px(root, COLUMN_GAP)))


def _merge_bands(bands: list[dict]) -> list[dict]:
    """Collapse runs of ink separated by less than a line's height into one finding.

    `ink_bands` measures *lines*; here the unit is a **zone**, and one missing paragraph
    would report once per line.

    The threshold is the median band height, so it scales with the type: inter-line gaps
    run ~10 px against ~32 px of ink. A lone dropped heading between two covered zones
    stays its own finding.
    """
    if not bands:
        return []
    heights = sorted(b["height"] for b in bands)
    gap = heights[len(heights) // 2]
    out = [dict(bands[0], bands=1)]
    for b in bands[1:]:
        last = out[-1]
        end = last["vpos"] + last["height"]
        if b["vpos"] - end <= gap:
            right = max(last["hpos"] + last["width"], b["hpos"] + b["width"])
            last["hpos"] = min(last["hpos"], b["hpos"])
            last["width"] = right - last["hpos"]
            last["height"] = b["vpos"] + b["height"] - last["vpos"]
            last["bands"] += 1
        else:
            out.append(dict(b, bands=1))
    return out


def zone_list_errors(zones: list[dict], cfg: dict, measure: int,
                     over: list[dict] | None, windows: list[dict] | None,
                     page_h: int | None) -> list[dict]:
    """The errors a list of zones can carry whatever store it came from.

    Called by `validate_page` on a store's file and by `zones_review` on a list no store
    holds, the rule's bands with an agent's edits applied, so both gates are one rule.
    `over` is the page's override windows, which waive the width check; `windows`
    the measured or overridden columns, `None` to skip the position check; `page_h`
    the raster's height, `None` to skip the off-page check.
    """
    labels = set(zc.types_by_label(cfg))
    tol = cfg["width_tolerance_px"]
    min_h = cfg["min_zone_h_px"]
    max_ov = cfg["max_overlap_px"]
    errors: list[dict] = []

    def err(rule: str, detail: str):
        errors.append({"rule": rule, "detail": detail})

    for z in zones:
        where = f"{z['label']} at y={z['y0']}"
        if z["label"] not in labels:
            err("unknown-label",
                f"{z['label']!r} at y={z['y0']} is not a type declared in the config")
        if z["y1"] - z["y0"] < min_h:
            err("min-height",
                f"{where} is {z['y1'] - z['y0']} px tall, minimum is {min_h}")
        if z["x1"] <= z["x0"] or z["y1"] <= z["y0"]:
            err("degenerate", f"{where} has a non-positive extent")
        if over is None:
            msg = _width_error(z, measure, tol)
            if msg:
                err("column-width", f"{where} {msg}")
        if windows is not None:
            msg = _position_error(z, windows, tol)
            if msg:
                err("column-position", f"{where}: {msg}")
        if z.get("points") and not _is_rectangle(z["points"], z["x0"], z["y0"],
                                                 z["x1"], z["y1"]):
            err("not-a-rectangle",
                f"{where} has a polygon that is not its bounding box — the "
                "fixed-measure claim does not hold for this zone")

    for i, a in enumerate(zones):
        for b in zones[i + 1:]:
            ov = _overlap(a, b)
            if ov > max_ov:
                err("overlap",
                    f"{a['label']} at y={a['y0']} and {b['label']} at y={b['y0']} "
                    f"overlap by {ov} px, maximum is {max_ov}")

    if page_h is not None:
        for z in zones:
            if z["y1"] > page_h:
                err("off-page",
                    f"{z['label']} at y={z['y0']} ends at {z['y1']}, past the "
                    f"page's {page_h} px")
    return errors


def validate_page(ref: str, root: Path = Path("."), cfg: dict | None = None,
                  ink: bool = True, store: str = ZONEDIR,
                  splits: dict[str, str] | None = None) -> dict:
    """Check one page's zones. Errors are mechanical; warnings are judgement.

    An **error** cannot be true of a page keyed in this tool: an undeclared label, a zone
    thinner than a mis-click, two zones overlapping, a width that is not the measure. A
    **warning** says the page does not look like most pages, and is never a verdict; every
    ordering assumption is one, configurable in `config/zones.json` and exemptible per
    page. Only errors set the exit code.

    `ink` reads the raster, the slow part. The corpus sweep leaves it off by default and
    says so in its report; the editor turns it on.

    `store` chooses whose geometry is checked. Over `gt/zones/` the findings are defects;
    over `mz/zones/` they measure a model, whose raw polygons fail the width check by
    construction. The report is the same either way, and the caller decides whether to
    gate on it.

    The sidecars are read from `gt/` whichever store is checked: a ruling is a human's
    statement about the paper. An ink exemption here settles only that the zoning need not
    cover that ink, never that no line was dropped in it; `harness/corrections.py` holds
    the line layer.

    `splits` is an `own_splits` the caller already holds. A sweep should pass it, the load
    being a large pure-Python cost per page.
    """
    cfg = cfg or zc.load_config(root)
    splits = own_splits(root) if splits is None else splits
    ref = norm_ref(ref)
    zones = read_zones(ref, root, with_points=True, store=store)

    errors: list[dict] = []

    def err(rule: str, detail: str):
        errors.append({"rule": rule, "detail": detail})

    # `save_zones` refuses to write this, but a page can arrive in the state by hand, and
    # everything downstream counts it as keyed.
    if has_zones(ref, root, store) and not zones \
            and not is_exempt(ref, root, splits):
        err("empty-page",
            "keyed with no zones and marked a text page — indistinguishable from a "
            "page nobody has reached, while counting as done. Say what the leaf is "
            f"({', '.join(LEAF_KINDS)}) if it is not a text page; key it if it is; "
            "or delete it (`harness zones delete REF --commit`) if it does not belong in the store."
            # That remedy is the human store's. In a machine store it is a finding about
            # the model.
            if store == ZONEDIR else
            "the model returned no region for a page still ruled a text page")

    # **`exempt => no zones`** (`clear_leaf`), and the *file* is what is checked, in either
    # store. This catches a leaf ruled by hand in a `.lst`, or predicted after its ruling.
    if has_zones(ref, root, store) and is_exempt(ref, root, splits):
        err("exempt-holds-zones",
            f"ruled {splits.get(ref)} — not a text page — while {store}/ still "
            f"holds a zone file ({len(zones)} zone(s)). A leaf has no column for a "
            "zone to sit in, so the ruling is the record and the file is a second, "
            "weaker spelling of it. Re-save the ruling in the editor, which clears "
            "both stores, or key it as a text page if the ruling is wrong.")

    measure = zc.window_width(zc.part_spec(cfg, ref))
    over = zc.override_windows(cfg, ref)
    # The measured column needs the raster, so it is only consulted when the ink pass is
    # running anyway; an override is free and always applies. One decode serves both the
    # anchor and the ink bands, being most of the cost.
    page_ink = None
    if ink and zones:
        from .lines import ink_mask
        page_ink = ink_mask(scan_for(ref, root))
    windows = over if over is not None else (
        page_windows(ref, root, cfg, page_ink) if page_ink is not None else None)

    page_h = None
    if zones:
        try:
            _, page_h = raster_size(ref, root)
        except FileNotFoundError:
            pass
    errors.extend(zone_list_errors(zones, cfg, measure, over, windows, page_h))
    if zones and page_h is None:
        err("no-raster", f"no scan for {ref}; geometry cannot be checked")

    split = splits.get(ref)
    # The layout warnings describe how a *text* page is arranged, so a ruled leaf raises
    # none; the mechanical errors above still stand. `keyed` is True though it holds no
    # file: the ruling settles it.
    if split in LEAF_KINDS:
        return {"ref": ref, "keyed": True, "zones": len(zones),
                "split": split, "ink_checked": False,
                "errors": errors, "warnings": [], "uncovered": []}

    exempt = load_exempt(root).get(ref, [])
    warnings = zc.order_warnings(cfg, zones, exempt)

    # `order_warnings` ignores a rule id it does not implement, so a typo disables that
    # rule silently; this makes it visible.
    implemented = {"title-first", "rank-monotone", "max-per-page"}
    for r in cfg.get("order_rules") or []:
        if r.get("id") not in implemented:
            warnings.append({"rule": "unknown-rule",
                             "detail": f"config declares rule {r.get('id')!r}, "
                                       "which nothing implements — it is doing nothing",
                             "exempted": False})

    fired = {w["rule"] for w in warnings}
    for rid in exempt:
        if rid not in fired:
            warnings.append({"rule": "stale-exemption",
                             "detail": f"{rid!r} is exempted for this page but no "
                                       "longer fires — the exemption can go",
                             "exempted": False})

    bands = []
    if ink and zones:
        bands = uncovered_ink(ref, zones, root, cfg, windows, page_ink)
        regions = load_ink_exempt(root).get(ref, [])
        # A text zoned by rule off its text layer can tell a printed line from a
        # blot, a divider or the leaf's edge (`zones_rule.mark_reason`). Such a
        # band stays in `uncovered`, carrying `mark`, and raises no warning — and
        # is never folded into `exempted`, which is a human's ruling.
        if "text_rule" in cfg:
            from .zones_rule import mark_reason
        for b in bands:
            excuse = _ink_excuse(b, regions)
            b["exempted"] = bool(excuse)
            b["note"] = excuse["note"] if excuse else ""
            b["mark"] = ("" if excuse or "text_rule" not in cfg
                         else mark_reason(b, page_ink, cfg))
            if b["mark"]:
                continue
            rows = (f"{b['bands']} rows of ink" if b.get("bands", 1) > 1
                    else f"{b['height']} px of ink")
            warnings.append({
                "rule": "uncovered-ink",
                "detail": f"{rows} spanning y={b['vpos']}..{b['vpos'] + b['height']} "
                          f"(x {b['hpos']}..{b['hpos'] + b['width']}) that no zone "
                          "and no figure accounts for"
                          + (f" — ruled not type: {excuse['note']}" if excuse else ""),
                # An excused band still reports, as an exempted order rule does, or a
                # wrong exemption could not be seen.
                "exempted": bool(excuse) or "uncovered-ink" in exempt})
        for r in regions:
            if not any(_ink_excuse(b, [r]) for b in bands):
                warnings.append({
                    "rule": "stale-ink-exemption",
                    "detail": f"y={r['y0']}..{r['y1']} ({r['note']!r}) matches no "
                              "band any more — the exemption can go",
                    "exempted": False})

    return {"ref": ref, "keyed": has_zones(ref, root, store), "zones": len(zones),
            "split": split, "ink_checked": bool(ink and zones),
            "errors": errors, "warnings": warnings, "uncovered": bands}


def validate_corpus(root: Path = Path("."), cfg: dict | None = None,
                    ink: bool = False, refs: list[str] | None = None,
                    store: str = ZONEDIR, jobs: int | None = None,
                    tick=None) -> tuple[dict, list[dict]]:
    """A summary, and one flat record per settled page.

    Uniform keys and joined strings, because TOON collapses a record list to a header and
    rows only when the keys match. A page's findings in full are `harness zones check
    PP-NNN`'s.

    `refs` scopes it to a work-list, on which an unkeyed page is **a row with no zones**,
    never omitted, or a half-done selection would read as complete.
    """
    cfg = cfg or zc.load_config(root)
    rows, n_err, n_warn = [], 0, 0
    labels: dict[str, int] = {}
    seen: dict[str, int] = {}
    for s in SPLITS:
        for name in _read_lst(_lst_path(root, s)):
            seen[name] = seen.get(name, 0) + 1
    dup = sorted(n for n, c in seen.items() if c > 1)
    # The ink verdicts are kept for the editor's page list, collected here and written once
    # (`record_ink_many`). **Only for the human store**: the cache is keyed by ref alone,
    # so a machine sweep's verdict would stand in for one about ground truth.
    #
    # Pages are measured in the pool; the counters, the census and the cache write stay in
    # one thread and in ref order, so the report is identical whatever `jobs` says.
    splits = own_splits(root)

    def _measure(ref: str):
        return (ref,
                validate_page(ref, root, cfg, ink=ink, store=store, splits=splits),
                read_zones(ref, root, store=store))

    verdicts: list[tuple[str, dict]] = []
    # `settled_refs`, not `zone_refs`, which drops every ruled leaf.
    todo = list(refs if refs is not None else settled_refs(root, store))
    for ref, r, zs in pmap(_measure, todo, jobs, tick):
        if ink and store == ZONEDIR:
            verdicts.append((ref, r))
        n_err += len(r["errors"])
        n_warn += len(r["warnings"])
        for z in zs:
            labels[z["label"]] = labels.get(z["label"], 0) + 1
        rows.append({
            "ref": ref, "split": r["split"] or "", "zones": r["zones"],
            "errors": len(r["errors"]), "warnings": len(r["warnings"]),
            "detail": "; ".join(e["rule"] for e in r["errors"])
                      or "; ".join(sorted({w["rule"] for w in r["warnings"]}))
                      or "",
        })
    if verdicts:
        record_ink_many(verdicts, root)
    # Counted off the rows, not the split files, so a scoped sweep reports its own scope.
    summary = {"pages": len(rows),
               "keyed": sum(1 for r in rows if r["split"]),
               "todo": sum(1 for r in rows if not r["split"]),
               "train": sum(1 for r in rows if r["split"] == "train"),
               "eval": sum(1 for r in rows if r["split"] == "eval"),
               # `exempt` is the total over the leaf kinds, each counted beside it.
               "exempt": sum(1 for r in rows if r["split"] in LEAF_KINDS),
               **{k: sum(1 for r in rows if r["split"] == k) for k in LEAF_KINDS},
               "zones": sum(r["zones"] for r in rows),
               "errors": n_err, "warnings": n_warn,
               "ink_checked": ink,
               # The class distribution, read before every training run: a class with no
               # instances cannot be in a class map.
               "labels": " ".join(f"{k}:{v}" for k, v in
                                  sorted(labels.items(), key=lambda kv: -kv[1])),
               "in_both_lists": " ".join(dup)}
    return summary, rows


# ------------------------------------------------------- the blotted corpus

BLOTDIR = farms.FIGS_BLOT


def blot_dir(root: Path = Path(".")) -> Path:
    return root / BLOTDIR


def blot_one(ref: str, root: Path = Path(".")) -> dict:
    """This page's training raster: figures painted white, or a link if it has none.

    A page with no figure ALTO is linked, not copied; the link dangles in a fresh clone,
    as every derived tree's does.
    """
    from .lines import write_fig_blot
    ref = norm_ref(ref)
    src = scan_for(ref, root)
    if not src.exists():
        return {"ref": ref, "path": "", "action": "no-raster", "painted": 0}
    out = blot_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    if not page_alto(ref, root).exists():
        link = out / f"{stem_for(ref, root)}.png"
        farms.relink(link, src)
        return {"ref": ref, "path": str(link), "action": "linked", "painted": 0}
    rep = write_fig_blot(ref, out, root)
    return {"ref": ref, "path": rep["path"], "action": "painted",
            "painted": rep["painted"]}


def blot_all(root: Path = Path("."), jobs: int | None = None, tick=None) -> dict:
    """Rebuild the whole blotted corpus.

    **Unconditional because it is cheap, not because freshness is unknowable.** An mtime
    test against both inputs, `scans/` and `gt/fig/`, would catch a figure ALTO corrected
    after the blot; against the scan alone it would be blind. What no mtime test can see
    is a **deleted** figure ALTO, whose page should go back to being a link: absence has
    no timestamp, which is why `views check` verifies this farm by membership.

    **Skip policy here is undecided**: it waits on a dependency graph in which every
    derived artifact names its inputs. Until then everything is repainted, named refs
    included.

    Links run first and in one thread, being too cheap for a pool; only the pages to
    paint go to `pmap`.
    """
    from .paths import all_scans
    refs = all_scans(root)
    has_fig = {r: page_alto(r, root).exists() for r in refs}
    links = [r for r in refs if not has_fig[r]]
    rasters = [r for r in refs if has_fig[r]]

    results = [blot_one(r, root) for r in links]
    results += pmap(lambda r: blot_one(r, root), rasters, jobs, tick)

    painted = sum(1 for r in results if r["action"] == "painted")
    linked = sum(1 for r in results if r["action"] == "linked")
    missing = sum(1 for r in results if r["action"] not in ("painted", "linked"))
    return {"dir": str(blot_dir(root)), "painted": painted, "linked": linked,
            "no_raster": missing, "total": painted + linked}


# ------------------------------------------------------------- the predictor

# Models this project trains are tracked, each with a manifest beside it (`install_model`),
# apart from the downloaded, gitignored weights in `models/`.
MODELDIR = train.ZONES.modeldir
DEFAULT_MODEL = train.ZONES.default_model


def mz_dir(root: Path = Path(".")) -> Path:
    return root / MZDIR


def manifest_path(model_path: str | Path, root: Path = Path(".")) -> Path:
    """`<model>.json` — the handful of facts about a model that are *not* lists.

    A corpus digest, the score at install time, what it was fine-tuned from, the merges in
    force. The split is in `<model>.train.lst`/`.eval.lst`, and the class set is in the
    weights. Every path is **relative to the repo root**, since this file is tracked.
    """
    p = Path(model_path)
    if not p.is_absolute():
        p = shared(root, p)
    return p.with_suffix(".json")


def load_manifest(model_path: str | Path, root: Path = Path(".")) -> dict | None:
    p = manifest_path(model_path, root)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def corpus_digest(root: Path = Path("."), store: str = ZONEDIR) -> str:
    """A digest of the keyed store, so a manifest can notice the ground truth moved.

    Refs, labels and vertical extents, not file bytes, which can change on a save when the
    zones did not. It lets `score` say that a model trained on a corpus since changed.
    """
    import hashlib
    h = hashlib.sha256()
    for ref in zone_refs(root, store):
        h.update(ref.encode())
        for z in read_zones(ref, root, store=store):
            h.update(f"{z['label']}:{z['y0']}:{z['y1']}".encode())
    return h.hexdigest()[:16]


def _model_sha256(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_segmenter(model_path: str | Path = DEFAULT_MODEL,
                   root: Path = Path(".")) -> tuple[TorchVGSLModel, str]:
    """The trained region model, plus the sha256 that will travel in every file.

    Loaded through `kraken.models.loaders.load_models`, the only path that works in
    7.0.3. `TorchVGSLModel.load_model` is **CoreML-only** and fails a safetensors file
    inside protobuf with `Wire format was corrupt`, which reads as a damaged model; its
    deprecation warning names `kraken.registry.load_model`, which **does not exist in
    7.0.3**.

    **`hyper_params` is set here because `ketos segtrain` does not write it and
    `blla.segment` reads it unguarded** (`kraken/blla.py:94`), so every model this project
    trains would raise `KeyError: 'hyper_params'` on its first inference. Empty restores
    kraken's default, `padding = (0, 0)`.
    """
    from kraken.models.loaders import load_models
    p = Path(model_path)
    if not p.is_absolute():
        p = shared(root, p)
    if not p.exists():
        raise FileNotFoundError(
            f"no segmentation model at {p} — train one with `harness zones "
            f"assemble` and the ketos command it reports, then put the result at "
            f"{DEFAULT_MODEL}")
    models = load_models(p)
    if not models:
        raise ValueError(f"{p} holds no model")
    # `cast`: `load_models` is declared to return `BaseModel` while `blla.segment` demands
    # `TorchVGSLModel`, which is what it is at runtime.
    net = cast("TorchVGSLModel", models[0])
    net.user_metadata.setdefault("hyper_params", {})
    return net, _model_sha256(p)


# Marks a band decoded by the segmental DP, as `ID_PREFIX` marks one a human drew.
DP_ID_PREFIX = "dp_"


def _segmental_decode(rows, min_len: int, gap_min: int = 1):
    """The best chain of labelled bands down a page, by exact dynamic programming.

    `rows` is `(n_rows, n_classes)` of independent per-row class probabilities. What
    comes back is `[(start, end, class_index_or_None)]` covering `0..n_rows`, `None`
    meaning whitespace.

    A page of this corpus is a *vertical partition*, a short chain of bands (2 overlaps in
    the whole keyed corpus), which `blla.vec_regions`'s thresholded blobs do not know. So
    the constraints are built in:

    - one label per row, so overlapping bands are unrepresentable;
    - a minimum duration, so a sliver cannot be emitted;
    - adjacent runs of one label are one band.

    **The order rules are *not* built in.** The book breaks its own conventions, and a
    decoder that could not emit such a page would silently normalise what `validate_page`
    warns about. **The decoder may enforce what `validate_page` calls an error and must
    not enforce what it calls a warning.**

    Cost is the negative log likelihood of "exactly one class active on this row",
    `-log p_c - Σ log(1 - p_c')`, so two classes both confident on one row is penalised.

    `O(n_rows · n_classes)`: the best predecessor of row `j` is a minimum over a *prefix*,
    carried forward with prefix sums.
    """
    import numpy as np
    p = np.clip(np.asarray(rows, dtype=np.float64), 1e-6, 1 - 1e-6)
    n, k = p.shape
    log_off = np.log1p(-p)                       # log(1 - p), per row per class
    all_off = log_off.sum(axis=1)                # every class silent: whitespace
    # -(log p_c + Σ_{c'≠c} log(1-p_c')) for each class, plus the whitespace state.
    per_class = -(np.log(p) + (all_off[:, None] - log_off))
    cost = np.concatenate([per_class, -all_off[:, None]], axis=1)   # last = gap

    pre = np.zeros((n + 1, k + 1))
    np.cumsum(cost, axis=0, out=pre[1:])
    mins = [(int(gap_min) if s == k else int(min_len)) for s in range(k + 1)]

    INF = float("inf")
    best = np.full(n + 1, INF)
    best[0] = 0.0
    back = [None] * (n + 1)
    run_min = [INF] * (k + 1)
    run_arg = [-1] * (k + 1)
    for j in range(1, n + 1):
        for s in range(k + 1):
            i = j - mins[s]
            if i >= 0 and best[i] < INF:
                v = best[i] - pre[i, s]
                if v < run_min[s]:
                    run_min[s], run_arg[s] = v, i
            if run_arg[s] < 0:
                continue
            tot = run_min[s] + pre[j, s]
            if tot < best[j]:
                best[j] = tot
                back[j] = (run_arg[s], s)

    out, j = [], n
    while j > 0 and back[j] is not None:
        i, s = back[j]
        out.append((i, j, None if s == k else s))
        j = i
    out.reverse()
    # Adjacent runs of one label are one band, so the DP needs no rule against splitting.
    merged = []
    for seg in out:
        if merged and merged[-1][2] == seg[2] and merged[-1][1] == seg[0]:
            merged[-1] = (merged[-1][0], seg[1], seg[2])
        else:
            merged.append(seg)
    return merged


def _dp_zones(ref: str, root: Path, cfg: dict, net, page,
              device: str = "cuda:0") -> list[dict]:
    """This page's bands, decoded from the heatmap. Both scoring and `predict_dp` run
    this, so what is measured is what is written."""
    import numpy as np
    from kraken.blla import compute_segmentation_map
    rets = compute_segmentation_map(page, None, net, device)
    hm = rets["heatmap"]
    sx, sy = rets["scale"]
    labels = sorted(rets["cls_map"]["regions"], key=rets["cls_map"]["regions"].get)
    idxs = [rets["cls_map"]["regions"][lab] for lab in labels]

    windows = page_windows(ref, root, cfg)
    if len(windows) > 1:
        # A two-column page is two chains; collapsing x across both would give one
        # confident, wrong partition.
        raise ValueError(
            f"{ref} resolves to {len(windows)} columns; the segmental decode models "
            "a page as one vertical chain and would average across the gutter")
    w = windows[0]
    x0 = max(0, int(w["x0"] / sx))
    x1 = min(hm.shape[2], max(x0 + 1, int(w["x1"] / sx)))
    rows = np.stack([hm[i, :, x0:x1].mean(axis=1) for i in idxs], axis=1)

    segs = _segmental_decode(rows, max(1, int(round(cfg["min_zone_h_px"] / sy))))
    return [{"label": labels[s], "x0": w["x0"], "x1": w["x1"],
             "y0": int(round(i * sy)), "y1": int(round(j * sy))}
            for i, j, s in segs if s is not None]


def predict_dp(ref: str, root: Path = Path("."), net=None, sha: str = "",
               model_path: str | Path = DEFAULT_MODEL, device: str = "auto",
               cfg: dict | None = None) -> dict:
    """Predict one page by decoding the heatmap as a chain of bands.

    Same network, same weights, same blotted input as `predict`; only the decode
    differs. The heatmap is reduced to per-row class scores across the page's measured
    text column and handed to `_segmental_decode`, which returns a partition. So the x is
    the **page's column**, and the output has no overlaps and nothing under the minimum
    height.

    Written into `mz/zones/` with `decoder` in the provenance and a `dp_` id prefix, so
    the file says which decode produced it.
    """
    from PIL import Image

    cfg = cfg or zc.load_config(root)
    ref = norm_ref(ref)
    blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
    if not blot.exists():
        raise FileNotFoundError(
            f"no blotted raster for {ref} at {blot} — run `harness views build w-figs-blotted` "
            "first. Predicting off the plain scan would ask the model a different "
            "question than the one it was trained on.")
    if net is None:
        net, sha = load_segmenter(model_path, root)
    elif not sha:
        raise ValueError(
            "predict_dp(net=...) needs the model's sha256 too — a prediction whose "
            "provenance field is empty cannot be told from one that was checked")
    if device == "auto":
        import torch
        device = "cuda:0" if torch.cuda.is_available() else "cpu"

    with Image.open(blot) as src:
        page = src.convert("RGB")
    size = page.size
    zones = _dp_zones(ref, root, cfg, net, page, device)
    # The paragraph split is part of the decode: two abutting `MainZone-P` rectangles
    # rasterize to one training target, so no model can emit the boundary between them,
    # and 42% of the boundaries in `gt/zones/` are of that kind.
    from .lines import ink_mask
    ink = ink_mask(page)
    before = len(zones)
    zones = split_at_paragraphs(zones, ref, root, cfg, ink)
    split_added = len(zones) - before

    producer = provenance.Producer(
        step="harness zones predict --decode dp",
        label="region segmentation",
        kind="model", version=provenance.kraken_version(),
        model=recorded(root, model_path), sha256=sha, device=device,
        inputs={"decoder": "segmental-dp + paragraph-split",
                "paragraph_cuts": split_added,
                "raster": f"{BLOTDIR}/{stem_for(ref, root)}.png"})
    tree = build_alto(ref, zones, size, id_prefix=DP_ID_PREFIX, root=root)
    # On the blob path kraken writes this; here the writer is ours.
    desc = tree.getroot().find(f"{{{ALTO_NS}}}Description")
    desc.append(provenance.alto_processing(producer))

    out = mz_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    dest = alto_for(ref, root, MZDIR)
    tmp = tmp_for(dest)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", pretty_print=True)
    tmp.replace(dest)
    return {"ref": ref, "path": str(dest), "zones": len(zones),
            "labels": " ".join(sorted({z["label"] for z in zones}))}


def predict(ref: str, root: Path = Path("."), net=None, sha: str = "",
            model_path: str | Path = DEFAULT_MODEL, device: str = "auto") -> dict:
    """Run the segmenter over one page and write raw ALTO into `mz/zones/`.

    **The input is the blotted raster, and a page with no blot is refused**: the model was
    trained with figures painted white, and `assemble` refuses the same substitution.

    **What is written is what the model emitted**: free polygons, kraken's own ids and
    ALTO dialect. Snapping to a configured band happens in the editor, on the way into
    `gt/zones/`.

    **Provenance travels in the file**: the `Processing` block names this harness, the
    model's path and its sha256.
    """
    # The refusal comes before the imports, which pull in torch (~1.9 s).
    ref = norm_ref(ref)
    blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
    if not blot.exists():
        raise FileNotFoundError(
            f"no blotted raster for {ref} at {blot} — run `harness views build w-figs-blotted` "
            "first. Predicting off the plain scan would ask the model a different "
            "question than the one it was trained on.")

    from kraken import blla, serialization
    from PIL import Image

    if net is None:
        net, sha = load_segmenter(model_path, root)
    elif not sha:
        # A caller reusing a loaded model carries its hash along, or the file would say
        # `sha256: ""`, which reads as recorded.
        raise ValueError(
            "predict(net=...) needs the model's sha256 too — a prediction whose "
            "provenance field is empty cannot be told from one that was checked")
    if device == "auto":
        import torch
        device = "cuda:0" if torch.cuda.is_available() else "cpu"

    with Image.open(blot) as src:
        # `convert` is a copy, so it outlives the `with`.
        page = src.convert("RGB")
    size = page.size
    seg = blla.segment(page, model=net, device=device)
    # The gt store's own name for the raster (`build_alto`), not the blotted path kraken
    # would record.
    seg.imagename = f"{stem_for(ref, root)}.png"
    # Both decoders name themselves in `step`, or a store re-predicted with the other one
    # reads as a change in the pages. The rule is `Producer.step`'s.
    producer = provenance.Producer(
        step="harness zones predict --decode raw",
        label="region segmentation",
        kind="model", version=provenance.kraken_version(),
        model=recorded(root, model_path), sha256=sha, device=device,
        inputs={"raster": f"{BLOTDIR}/{stem_for(ref, root)}.png"})
    xml = serialization.serialize(
        seg, image_size=size, template="alto",
        processing_steps=[provenance.kraken_step(
            producer, ident="harness-zones-predict")])

    out = mz_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    dest = alto_for(ref, root, MZDIR)
    tmp = tmp_for(dest)
    tmp.write_text(xml, encoding="utf-8")
    tmp.replace(dest)
    regions = {k: len(v) for k, v in (seg.regions or {}).items() if v}
    return {"ref": ref, "path": str(dest),
            "zones": sum(regions.values()),
            "labels": " ".join(sorted(regions))}


def predict_skip(ref: str, root: Path = Path("."), force: bool = False,
                 splits: dict | None = None, single: bool = False) -> str:
    """Why this page should not be predicted, or `""` to go ahead.

    The one copy of the rule, for the CLI sweep and the editor's bulk button both.

    **A ruled leaf is refused, `force` or not**: a prediction there manufactures zones for
    a page with no right answer. `single` is the override, "I mean this page even though
    it is a plate", given by naming a ref on the command line or pressing the key on the
    page itself; `force` means "replace what is there".

    **An existing prediction is kept unless `force`**, since its recorded sha256 is the
    only thing in the store saying *which* model spoke.
    """
    if not single and is_exempt(ref, root, splits):
        return "ruled not a text page"
    if not force and has_zones(ref, root, MZDIR):
        return "already predicted"
    if not (blot_dir(root) / f"{stem_for(ref, root)}.png").exists():
        return "no blotted raster"
    return ""


def predict_all(root: Path = Path("."), refs: list[str] | None = None,
                model_path: str | Path = DEFAULT_MODEL,
                device: str = "auto", decode: str = "raw",
                force: bool = False, named: bool = False, tick=None) -> dict:
    """Predict over a work-list, or over every page that has a blotted raster.

    What is skipped and why is `predict_skip`'s, so an interrupted sweep resumes when run
    again. The model is loaded once for the whole run.

    `named` is `predict_skip`'s `single`: a ref a human typed means that page even where
    it is a ruled leaf. A corpus sweep must leave it off.
    """
    import time
    net, sha = load_segmenter(model_path, root)
    splits = load_splits(root)
    if refs is None:
        from .paths import all_scans
        refs = all_scans(root)

    started = time.monotonic()
    done, no_blot, exempted, already, failures = 0, [], 0, 0, []
    zones = 0
    # `ptrack` counts every ref, skips included: the denominator is the work-list named.
    from .parallel import failed, ptrack
    for ref in ptrack(refs, tick):
        why = predict_skip(ref, root, force, splits, single=named)
        if why == "ruled not a text page":
            exempted += 1
            continue
        if why == "already predicted":
            already += 1
            continue
        if why:
            no_blot.append(ref)
            continue
        fn = predict_dp if decode == "dp" else predict
        try:
            r = fn(ref, root, net=net, sha=sha, model_path=model_path, device=device)
        except Exception as e:                                   # noqa: BLE001
            failures.append(failed(ref, e))      # a row, as `recognize.predict_all`'s
            continue
        zones += r["zones"]
        done += 1
    return {"dir": str(mz_dir(root)), "decoder": decode,
            "predicted": done, "failed": len(failures), "zones": zones,
            "exempt_skipped": exempted,
            "already_predicted": already,
            "skipped_no_blot": " ".join(no_blot),
            "model": str(model_path), "sha256": sha,
            "elapsed_s": round(time.monotonic() - started, 1),
            "failures": failures}


# ------------------------------------------------------------- paragraph edges

def _para_ink(ref: str, root: Path = Path(".")):
    """The raster this check reads: **figure-blotted**, falling back to the scan.

    A row counts as inked if any pixel in it is dark, so beside wrapped text a figure
    would weld every line it touches into one run, whose leftmost ink is never an indent.
    The segmenter reads the same raster.
    """
    from .lines import ink_mask
    blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
    return ink_mask(blot if blot.exists() else scan_for(ref, root))


def _figure_rects(ref: str, root: Path = Path(".")) -> list[tuple[int, int, int, int]]:
    """`(x0, x1, y0, y1)` for every figure zone on the page, from `gt/fig/`.

    Both axes, because text wrapped beside an illustration is a real column with its own
    margin (`1-143`) and can be judged; only the figure's own strip cannot. Blotting
    paints the declared box white, but **the declared box is not the whole
    illustration**: a rule or plate edge routinely survives just outside it and reads as
    a 400 px indent.

    **`[]` means "no figures on this page", so nothing is caught here**: an unparseable
    `gt/fig/` file must raise, or that leftover ink comes back as false indents with no
    error. A *missing* file is already `[]` from `figures.read_blocks`.
    """
    from .figures import page_zones as fig_zones
    return [(z["hpos"], z["hpos"] + z["width"],
             z["vpos"], z["vpos"] + z["height"]) for z in fig_zones(ref, root)]


def _ink_lines(mask, y0: int, y1: int, x0: int, x1: int,
               min_h: int, min_w: int,
               figs: list[tuple[int, int, int, int]] | None = None,
               ) -> list[list]:
    """Lines of type inside a band: `[y0, y1, left, right, strip]`, reading order.

    Row-runs of ink, bounded to the text column, with two floors: `min_h` drops a run too
    short to be a line, `min_w` one too *narrow* (a speck in the margin).

    **A row counts as inked if any pixel in it is dark**, so one dark pixel in the
    interline gap welds two lines into one run, which reports the leftmost ink of both and
    reads an indented opening as flush. Do not add a minimum of ink per row to break the
    welds: it also drops a paragraph's short last line, and took false positives from 25 to
    785 (`.claude/skills/train-zones/`).

    `left`/`right` are offsets from `x0`, **not yet indents**: `_page_margins` supplies the
    margin to subtract, which must be the page's and not this band's.
    """
    import numpy as np
    sub = mask[y0:y1, x0:x1]
    rows = sub.any(axis=1)
    runs, s = [], None
    for i, v in enumerate(rows):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if i - s >= min_h:
                runs.append((s, i))
            s = None
    if s is not None and len(rows) - s >= min_h:
        runs.append((s, len(rows)))
    out = []
    for a, b in runs:
        ay, by = y0 + a, y0 + b
        # Where a run shares rows with a figure, measure only the wider strip of column
        # *outside* it: the figure's leftover ink is not looked at, and the wrapped text
        # is measured against its own strip's margin.
        lo, hi = 0, x1 - x0
        over = [f for f in (figs or []) if ay < f[3] and by > f[2]]
        if over:
            fl, fr = min(f[0] for f in over), max(f[1] for f in over)
            left_w = max(0, min(fl, x1) - x0)
            right_w = max(0, x1 - max(fr, x0))
            if left_w >= right_w:
                lo, hi = 0, left_w
            else:
                lo, hi = max(fr, x0) - x0, x1 - x0
        if hi - lo < min_w:
            continue           # nothing left to read: genuinely unjudgeable
        # **The run's bounds are the union of its rows', not a statistic over them**, though
        # a fleck in the gutter then takes the line's left edge. Ascender and descender
        # rows carry ink only from the first such letter, often hundreds of px in, so the
        # rows disagree far more than the 40 px being looked for. Measured false positives:
        # mean 8375, median 4532, bucketed mode 259, union 25. `_page_margins`' percentile
        # is what dilutes the fleck.
        cols = np.where(sub[a:b, lo:hi].any(axis=0))[0]
        if len(cols) and cols[-1] - cols[0] >= min_w:
            out.append([ay, by, lo + int(cols[0]), lo + int(cols[-1]), (lo, hi)])

    return out


def _page_margins(lines: list[list], min_w: int, pct: int = 25) -> dict[int, int]:
    """The left margin each column of the **page** sets — `{strip_lo: margin}`.

    **A low percentile (`pct`) of the strip's left edges, not their minimum**, which one
    speck of dirt would set: on `1-160` a fleck in the gutter made every clean line read as
    indented. The line carrying the fleck then measures a *negative* indent, a miss and
    not a false break.

    **The population is every line in the strip.** A rolling window down the page
    measured no better, and restricting it to full-width lines worse: a paragraph's last
    line is short and flush left, one of the best witnesses to a margin.

    **Indents are measured against the page's margin**, not the figure's box, whose gutter
    would read as an indent on every wrapped line (`1-146`), and not the zone's own lines,
    where a paragraph's opening would measure 0 against itself (recall 95.3% to 88.4%).

    Strips within `min_w` of each other are one column: a figure and its caption are zones
    of slightly different widths (`1-146`), and splitting on the exact edge leaves groups
    too small to carry a margin.
    """
    edges = sorted({ln[4][0] for ln in lines})
    cluster: dict[int, int] = {}
    cid = 0
    for i, e in enumerate(edges):
        if i and e - edges[i - 1] > min_w:
            cid += 1
        cluster[e] = cid
    by_strip: dict[int, list[list]] = {}
    for ln in lines:
        by_strip.setdefault(cluster[ln[4][0]], []).append(ln)
    stat: dict[int, int] = {}
    for k, rows in by_strip.items():
        lefts = sorted(ln[2] for ln in rows)
        stat[k] = lefts[len(lefts) * pct // 100]
    return {e: stat[cluster[e]] for e in edges}


def _page_lines(zones: list[dict], mask, figs, min_h: int, min_w: int,
                margin_pct: int = 25
                ) -> dict[int, list[tuple[int, int, int, int]]]:
    """Every zone's lines, with indents normalised against the whole page.

    The margin is the page's, so every zone's lines are found before any is measured.
    Callers pass the config's `margin_pct`, so the audit reports the numbers the decoder
    acts on.
    """
    raw = {i: _ink_lines(mask, z["y0"], z["y1"], z["x0"], z["x1"],
                         min_h, min_w, figs)
           for i, z in enumerate(zones)}
    margins = _page_margins([ln for v in raw.values() for ln in v], min_w,
                            margin_pct)
    return {i: [(ay, by, left - margins[lo], right - margins[lo])
                for ay, by, left, right, (lo, _hi) in v]
            for i, v in raw.items()}


def load_para_exempt(root: Path = Path(".")) -> dict[str, list[dict]]:
    """Rulings: measured indents a human has judged not to be paragraph openings.

    Shaped as `_ink_exempt.json`: keyed by ref, scoped to a band of the page, the note
    required. **A ruled start still reports, flagged.**
    """
    return _corr.load_exemptions(zone_dir(root), PARA_EXEMPT_JSON)


def paragraph_starts(ref: str, root: Path = Path("."), cfg: dict | None = None,
                     zones: list[dict] | None = None, mask=None,
                     store: str = ZONEDIR,
                     exempt: dict[str, list[dict]] | None = None) -> list[dict]:
    """Lines that open a paragraph *inside* a body zone — places it should be two.

    Two consumers. As a **check** it finds keying slips, several paragraphs saved as one
    zone. As a **decoder step** it splits a predicted band, which the segmenter cannot do
    (`split_at_paragraphs`).

    **It is never a producer of structure**: `tei generate` must not cut a keyed band on
    it, which would put a measurement over a human's assertion with nothing in the file
    to show it.

    A zone's own first line is never reported: that boundary already exists. Only
    labels listed in the config's `paragraph_split.labels` are examined, since an
    indent means something else inside a footnote or a running title.

    `index` is the line's ordinal **within the zone, 1-based**, and `zone` is 1-based in
    reading order. A start inside a band of `_para_exempt.json` is still returned, carrying
    `exempt` and the ruling's `note`.
    """
    cfg = cfg or zc.load_config(root)
    spec = cfg.get("paragraph_split") or {}
    indent = int(spec.get("indent_px", 40))
    labels = set(spec.get("labels") or [])
    min_h = int(spec.get("min_line_h_px", 6))
    min_w = int(spec.get("min_line_w_px", 50))
    margin_pct = int(spec.get("margin_pct", 25))
    min_zone_h = int(cfg.get("min_zone_h_px", 30))
    if not labels:
        return []

    ref = norm_ref(ref)
    if zones is None:
        zones = read_zones(ref, root, store=store)
    if mask is None:
        mask = _para_ink(ref, root)

    figs = _figure_rects(ref, root)
    ruled = (load_para_exempt(root) if exempt is None else exempt).get(ref, ())
    by_zone = _page_lines(zones, mask, figs, min_h, min_w, margin_pct)
    out = []
    for zi, z in enumerate(zones, start=1):
        if z["label"] not in labels:
            continue
        rows = by_zone[zi - 1]
        for li, (ly0, _ly1, left, right) in enumerate(rows, start=1):
            if li == 1:
                continue                     # the zone's own head, already a boundary
            # So is a line still at the zone's head: on `1-075` the band opens on 6 px of
            # descender from the paragraph above, which counts as line 1.
            # `min_zone_h_px` is the tolerance, as in the audit's boundary matching.
            if ly0 - z["y0"] <= min_zone_h:
                continue
            if left >= indent:
                hit = next((r for r in ruled
                            if r["y0"] <= ly0 <= r["y1"]), None)
                out.append({"ref": ref, "zone": zi, "label": z["label"],
                            "index": li, "y": ly0,
                            "indent": left, "width": right - left,
                            "exempt": hit is not None,
                            "note": hit["note"] if hit else ""})
    return out


#: Bands that carry the prose flow, so the first of them decides how a page opens.
#: A running title, a quire mark and the foot apparatus do not.
FLOW_LABELS = ("MainZone-P", "MainZone-Continued", "MainZone-Quote", "MainZone-Other")
#: What each keyed label asserts about the page's opening — the other witness,
#: the one `generate` writes as `zone-opens:`. `Other` asserts nothing.
LABEL_OPENS = {"MainZone-P": "indented", "MainZone-Continued": "flush to the measure",
               "MainZone-Quote": "indented"}


#: In px: a leading ink cluster this narrow, standing this far clear of the next, is dirt
#: and not type. Measured on `1-226`, `1-309`, `2-128`, `2-160`: specks 1-3 px wide,
#: 73-120 px left of the text, where the widest word space runs to ~60 px and the
#: narrowest letter stem is wider than 4.
SPECK_MAX_W, SPECK_MIN_GAP = 4, 70


def _speck_lead(row) -> int:
    """How far the row's leftmost ink moves once leading specks are dropped."""
    import numpy as np
    c = np.flatnonzero(row.any(axis=0))
    if not c.size:
        return 0
    start = i = 0
    while True:
        j = i
        while j + 1 < c.size and c[j + 1] - c[j] == 1:
            j += 1                                   # one contiguous cluster: c[i]..c[j]
        if j + 1 >= c.size or c[j] - c[i] + 1 > SPECK_MAX_W \
                or c[j + 1] - c[j] < SPECK_MIN_GAP:
            return int(c[i] - c[start])
        i = j + 1


def page_opens(ref: str, root: Path = Path("."), cfg: dict | None = None,
               store: str = ZONEDIR) -> dict | None:
    """How the page's first prose line sits, measured off the raster.

    The seam's positive witness: a paragraph opening indented is a new one, one running
    flush carries over. `opens` is one of `indented`, `flush to the measure`, `no
    witness`. **It reads ink and is independent of the zone label**; `label_says` is
    reported beside it for comparison, and neither may be derived from the other.

    The band is the first flow band in reading order. Where that is a `MainZone-Other`,
    a heading, a table or verse, it is the next band labeled as running on (1-067 of the
    *Materials* names the tale's teller above it), and with none the answer is `no witness`.

    The line is the band's first *real* row. `_ink_lines`' floors pass a sliver of
    descender from the paragraph above (`1-075`, 6 px), so a leading row under half
    the page's median line height is skipped. A first row over 1.5× the median is a weld
    of two lines (`_ink_lines`), which can read an indent as flush, and is returned with
    `welded` set. A quotation is set narrower than the measure, so its first line is
    judged against the band's own lines instead of the page margin.

    Returns None for a page with no zones or no raster.
    """
    import statistics

    cfg = cfg or zc.load_config(root)
    spec = cfg.get("paragraph_split") or {}
    indent = int(spec.get("indent_px", 40))
    min_h = int(spec.get("min_line_h_px", 6))
    min_w = int(spec.get("min_line_w_px", 50))
    margin_pct = int(spec.get("margin_pct", 25))
    ref = norm_ref(ref)
    zones = read_zones(ref, root, store=store)
    if not zones:
        return None
    try:
        mask = _para_ink(ref, root)
    except FileNotFoundError:
        return None
    by_zone = _page_lines(zones, mask, _figure_rects(ref, root), min_h, min_w,
                          margin_pct)
    heights = [b - a for v in by_zone.values() for a, b, _l, _r in v]
    med = statistics.median(heights) if heights else 0
    row = {"ref": ref, "opens": "no witness", "label": "", "label_says": None,
           "indent": None, "y": None, "welded": False}
    for zi, z in enumerate(zones):
        if z["label"] not in FLOW_LABELS or row["label"] and z["label"] == "MainZone-Other":
            continue
        rows = [r for r in by_zone[zi] if r[1] - r[0] >= med / 2]
        if not rows:
            continue
        if row["label"] and z["label"] != "MainZone-Continued":
            return row
        row["label"] = z["label"]
        row["label_says"] = LABEL_OPENS.get(z["label"])
        if z["label"] == "MainZone-Other":
            continue
        y0, y1, left, _right = rows[0]
        left += _speck_lead(mask[y0:y1, z["x0"]:z["x1"]])
        if z["label"] == "MainZone-Quote" and len(rows) > 1:
            left -= statistics.median(r[2] for r in rows[1:])
        row |= {"indent": int(left), "y": int(y0), "welded": (y1 - y0) > 1.5 * med,
                "opens": "indented" if left >= indent else "flush to the measure"}
        return row
    return row


#: The tracked receipt `zones opens --commit` writes and `tei generate` reads.
OPENS_RECEIPT = "opens.json"


def opens_receipt_path(root: Path = Path(".")) -> Path:
    return Path(root) / "data" / OPENS_RECEIPT


def zones_digest(ref: str, root: Path = Path(".")) -> str:
    """What a measurement of this page's openings was taken against."""
    from .readings import zone_source
    return hashlib.sha256(alto_for(ref, root, zone_source(ref, root)[0])
                          .read_bytes()).hexdigest()[:16]


def load_opens(root: Path = Path(".")) -> dict:
    """The receipt, or an empty one. Keyed `pages[ref]`."""
    p = opens_receipt_path(root)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def write_opens(rows: list[dict], root: Path, cfg: dict, replace: bool) -> Path:
    """Record each page's measured opening, with a digest of the zones it was measured
    against, into `data/opens.json`.

    A tracked receipt, because the generator reads no raster: a fresh clone has no
    `scans/` and must build the same TEI. A re-keyed page fails the digest, and the
    generator then writes no witness, never a stale one. The method's parameters are
    recorded too.

    `replace` rewrites the page table (an `--all` run); otherwise the named pages
    are merged into the receipt that exists.
    """
    path = opens_receipt_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Agents take their pages in at the same time, and each adds to the one file.
    with _one_at_a_time(path.parent):
        return _write_opens(path, rows, root, cfg, replace)


@contextlib.contextmanager
def _one_at_a_time(folder: Path):
    import fcntl
    fd = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def measure_opens(ref: str, root: Path = Path("."), cfg: dict | None = None) -> None:
    """Measure one page's opening and record it, as the page is saved or taken in. A page
    with no raster to measure keeps none, and `validate` says so."""
    from .readings import zone_source
    cfg = cfg or zc.load_config(root)
    if row := page_opens(ref, root, cfg, store=zone_source(ref, root)[0]):
        write_opens([row], root, cfg, replace=False)


def _write_opens(path: Path, rows: list[dict], root: Path, cfg: dict, replace: bool) -> Path:
    spec = cfg.get("paragraph_split") or {}
    pages = {} if replace else dict(load_opens(root).get("pages", {}))
    for r in rows:
        pages[r["ref"]] = {"opens": r["opens"], "indent": r["indent"],
                           "welded": r["welded"], "zones": zones_digest(r["ref"], root)}
    doc = {
        "what": "How each page's first prose line sits, measured off the raster by "
                "`harness zones opens`; the seam's ink witness, read by `tei generate`.",
        "producer": {"step": "harness zones opens", "kind": "rule",
                     "indent_px": int(spec.get("indent_px", 40)),
                     "speck_max_w": SPECK_MAX_W, "speck_min_gap": SPECK_MIN_GAP},
        "pages": {k: pages[k] for k in sorted(pages, key=parse_ref)},
    }
    write_atomic(path, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return path


def split_at_paragraphs(zones: list[dict], ref: str, root: Path = Path("."),
                        cfg: dict | None = None, mask=None) -> list[dict]:
    """Cut each body zone at the paragraph openings inside it.

    The decoder half of `paragraph_starts`. Two abutting `MainZone-P` rectangles rasterize
    to one training target, so no segmenter can emit the boundary itself. Splits are made
    at the *top of the opening line*, as the editor draws them.
    """
    cfg = cfg or zc.load_config(root)
    spec = cfg.get("paragraph_split") or {}
    min_h = int(cfg.get("min_zone_h_px", 30))
    direction = spec.get("consolidate", "down")

    marks: dict[int, list[int]] = {}
    for s in paragraph_starts(ref, root, cfg, zones=zones, mask=mask):
        if s["exempt"]:
            continue          # ruled not a paragraph opening; do not cut on it
        marks.setdefault(s["zone"], []).append(s["y"])
    if not marks:
        return zones
    out = []
    for zi, z in enumerate(zones, start=1):
        cuts = sorted(marks.get(zi, []))
        if not cuts:
            out.append(z)
            continue
        edges = [z["y0"], *cuts, z["y1"]]
        segs = [[a, b, z["label"]] for a, b in pairwise(edges) if b > a]
        for a, b, _lab in _consolidate(segs, min_h, direction):
            # Every piece inherits the zone's label, so `paragraph_open` is what says
            # which pieces begin at a *measured cut*. Tested on `a`, not on an index,
            # because `_consolidate` may fold a sliver away.
            out.append({**z, "y0": a, "y1": b, "paragraph_open": a > z["y0"]})
    return out


def _consolidate(segs: list[list], min_h: int,
                 direction: str = "down") -> list[list]:
    """Fold fragments under `min_h` into a neighbour **of the same label**.

    A cut is made at the top of the opening *line*, so what sat above it, usually
    whitespace or a speck, is left as its own band and would be a `min-height` error when
    saved.

    **Same label, always**: merging a sliver into a neighbour of another label would
    silently retype a strip of the page.

    `direction` decides where a fragment goes when both neighbours match: `down` is into
    the paragraph below. Where one side matches, that side is used; where **neither**
    does, the fragment is left standing for `validate_page` to report.

    Iterates to a fixed point, since folding one fragment can leave another short.
    """
    segs = [list(s) for s in segs]
    while len(segs) > 1:
        for i, s in enumerate(segs):
            if s[1] - s[0] >= min_h:
                continue
            order = ((i + 1, i - 1) if direction == "down" else (i - 1, i + 1))
            merged = False
            for j in order:
                if 0 <= j < len(segs) and j != i and segs[j][2] == s[2]:
                    segs[j][0] = min(segs[j][0], s[0])
                    segs[j][1] = max(segs[j][1], s[1])
                    segs.pop(i)
                    merged = True
                    break
            if merged:
                break
        else:
            break
    return segs


def _line_health(heights: list[int]) -> dict:
    """Whether line detection is separating lines or merging them.

    A line of type here is ~45 px; runs near double that are two lines welded by one dark
    pixel (`_ink_lines`), the one way the detector is wrong without looking wrong.
    """
    if not heights:
        return {"line_h_median": 0, "lines_merged_suspected": 0}
    v = sorted(heights)
    med = v[len(v) // 2]
    return {"line_h_median": med,
            "line_h_p90": v[int(0.9 * len(v))],
            "line_h_max": v[-1],
            "lines_merged_suspected": sum(1 for h in v if h >= 1.6 * med),
            "lines_total": len(v)}


def page_zones_table(ref: str, root: Path = Path("."),
                     store: str = ZONEDIR) -> list[dict]:
    """One page's zones, flat. `zone` is 1-based and matches the editor's own numbering and
    the audit's `zone` column."""
    return [{"zone": i, "label": z["label"],
             "y0": z["y0"], "y1": z["y1"], "h": z["y1"] - z["y0"],
             "x0": z["x0"], "x1": z["x1"]}
            for i, z in enumerate(read_zones(ref, root, store=store), start=1)]


def zone_diff(ref: str, root: Path = Path("."),
              cfg: dict | None = None) -> list[dict]:
    """What differs between `gt/zones/` and `mz/zones/` for one page.

    Paired by greatest vertical overlap, as in `score`. Four kinds:

    - `only_in_gt`  a zone the machine store has nothing over: a missed region
    - `only_in_mz`  a zone with no counterpart keyed: an invented one
    - `label`       paired, but named differently
    - `edge`        paired and named alike, but a boundary moved by more than
                    `min_zone_h_px` — the same region, cut in a different place

    `edge` is tolerant because a cut lands on the opening line's ink while an editor
    clicks in the whitespace above it.
    """
    cfg = cfg or zc.load_config(root)
    tol = int(cfg.get("min_zone_h_px", 30))
    ref = norm_ref(ref)
    gt = read_zones(ref, root, store=ZONEDIR)
    mz = read_zones(ref, root, store=MZDIR)

    def best(z, pool):
        b, ov = None, 0
        for p in pool:
            v = _y_overlap(z, p)
            if v > ov:
                b, ov = p, v
        return b

    rows, paired = [], set()
    for i, g in enumerate(gt, start=1):
        m = best(g, mz)
        if m is None:
            rows.append({"ref": ref, "kind": "only_in_gt", "zone": i,
                         "gt": f"{g['label']} {g['y0']}..{g['y1']}", "mz": "",
                         "delta": ""})
            continue
        paired.add(id(m))
        if m["label"] != g["label"]:
            rows.append({"ref": ref, "kind": "label", "zone": i,
                         "gt": f"{g['label']} {g['y0']}..{g['y1']}",
                         "mz": f"{m['label']} {m['y0']}..{m['y1']}", "delta": ""})
        elif abs(m["y0"] - g["y0"]) > tol or abs(m["y1"] - g["y1"]) > tol:
            rows.append({"ref": ref, "kind": "edge", "zone": i,
                         "gt": f"{g['label']} {g['y0']}..{g['y1']}",
                         "mz": f"{m['label']} {m['y0']}..{m['y1']}",
                         "delta": f"{m['y0'] - g['y0']:+d}/{m['y1'] - g['y1']:+d}"})
    for m in mz:
        if id(m) not in paired and best(m, gt) is None:
            rows.append({"ref": ref, "kind": "only_in_mz", "zone": 0, "gt": "",
                         "mz": f"{m['label']} {m['y0']}..{m['y1']}", "delta": ""})
    return rows


def page_zone_lines(ref: str, root: Path = Path("."), cfg: dict | None = None,
                    store: str = ZONEDIR) -> list[dict]:
    """Every zone's lines of type, as a flat table — the page as the checks see it.

    `zone`/`line` are 1-based; `indent` is measured against the margin the page's
    body establishes, so a paragraph opening stands out against a body line's 2-10.
    `h` shows the two ways line detection fails: ~6 px is a speck that passed the floor,
    ~100 px is two lines welded together.
    """
    cfg = cfg or zc.load_config(root)
    spec = cfg.get("paragraph_split") or {}
    min_h = int(spec.get("min_line_h_px", 6))
    min_w = int(spec.get("min_line_w_px", 50))
    ref = norm_ref(ref)
    zones = read_zones(ref, root, store=store)
    if not zones:
        return []
    ink = _para_ink(ref, root)
    by_zone = _page_lines(zones, ink, _figure_rects(ref, root), min_h, min_w,
                          int(spec.get("margin_pct", 25)))
    out = []
    for zi, z in enumerate(zones):
        for li, (a, b, left, right) in enumerate(by_zone[zi], start=1):
            out.append({"zone": zi + 1, "label": z["label"],
                        "line": li, "y": a, "h": b - a,
                        "indent": left, "width": right - left})
    return out


def _same_label_runs(zones: list[dict]) -> list[list[dict]]:
    """Consecutive same-label zones that abut, grouped.

    This is the page **as a segmenter can give it** (`split_at_paragraphs`), and so the
    input to `paragraph_audit`: recovering a boundary the input already contains would
    measure nothing.
    """
    runs: list[list[dict]] = []
    for z in zones:
        if (runs and runs[-1][-1]["label"] == z["label"]
                and z["y0"] - runs[-1][-1]["y1"] <= 2):
            runs[-1].append(z)
        else:
            runs.append([z])
    return runs


def paragraph_audit(root: Path = Path("."), cfg: dict | None = None,
                    refs: list[str] | None = None, store: str = ZONEDIR,
                    jobs: int | None = None,
                    tick=None) -> tuple[dict, list[dict]]:
    """How well the indent rule finds paragraph boundaries, and where it does not.

    Both directions in one pass, with different denominators, never to be quoted as one
    number:

    - **`false_negative`**: `gt/zones/` asserts a boundary the rule does not produce.
      Trustworthy, an editor having asserted it.
    - **`false_positive`**: the rule produces a boundary gt does not have. A worklist and
      not a precision figure, because **gt cannot arbitrate**: most of the first found
      were keying slips.

    **What is compared is the page the rule would produce, not where it fires**, since
    consolidation folds many cuts straight back.

    Each same-label run is merged before the rule sees it (`_same_label_runs`). Boundaries
    match within `min_zone_h_px`, as in `zone_diff`.

    Report only, exit 0. Reads a raster per page.
    """
    cfg = cfg or zc.load_config(root)
    spec = cfg.get("paragraph_split") or {}
    labels = set(spec.get("labels") or [])
    min_h = int(spec.get("min_line_h_px", 6))
    min_w = int(spec.get("min_line_w_px", 50))
    margin_pct = int(spec.get("margin_pct", 25))
    splits = own_splits(root)

    rows: list[dict] = []
    pages = asserted = recovered = internal = fired = 0
    line_heights: list[int] = []                 # for `_line_health`
    # Runs in the pool, so it returns its own tallies and must not touch the enclosing
    # counters; the fold below is single-threaded and in ref order.
    def _one(ref: str) -> dict | None:
        if is_exempt(ref, root, splits):
            return None
        zones = read_zones(ref, root, store=store)
        if not zones:
            return None
        try:
            mask = _para_ink(ref, root)
        except FileNotFoundError:
            return None
        figs = _figure_rects(ref, root)
        tol = int(cfg.get("min_zone_h_px", 30))
        by_zone = _page_lines(zones, mask, figs, min_h, min_w, margin_pct)
        acc: dict = {
            "heights": [ln[1] - ln[0] for v in by_zone.values() for ln in v],
            "internal": 0, "fired": 0, "asserted": 0, "recovered": 0, "rows": []}

        zi = 0
        for run in _same_label_runs(zones):
            first = zi + 1
            zi += len(run)
            if run[0]["label"] not in labels:
                continue
            merged = {**run[0], "y1": run[-1]["y1"]}
            want = [z["y0"] for z in run[1:]]           # what the editor keyed

            starts = paragraph_starts(ref, root, cfg, zones=[merged], mask=mask)
            mlines = _page_lines([merged], mask, figs, min_h, min_w, margin_pct)[0]
            acc["internal"] += max(0, len(mlines) - 1)
            got_zones = split_at_paragraphs([merged], ref, root, cfg, mask)
            got = [z["y0"] for z in got_zones[1:]]      # what survives consolidation
            acc["fired"] += len(got)
            detail = {s["y"]: s for s in starts}

            used = set()
            for w in want:
                acc["asserted"] += 1
                hit = next((g for g in got
                            if g not in used and abs(g - w) <= tol), None)
                if hit is not None:
                    used.add(hit)
                    acc["recovered"] += 1
                else:
                    # The **detected line** at that boundary, not the fired `starts`,
                    # which cannot tell "no line there" from "a line just under the
                    # threshold" (`1-056`: indent 36 against a 40 floor).
                    ln = next((c for c in mlines if abs(c[0] - w) <= tol), None)
                    acc["rows"].append(
                        {"kind": "false_negative", "ref": ref, "zone": first,
                         "label": run[0]["label"],
                         "index": want.index(w) + 2, "y": w,
                         "indent": ln[2] if ln else -1,
                         "width": (ln[3] - ln[2]) if ln else -1,
                         "h": (ln[1] - ln[0]) if ln else -1,
                         "exempt": False, "note": ""})
            for g in got:
                if g in used:
                    continue
                d = detail.get(g, {})
                acc["rows"].append(
                    {"kind": "false_positive", "ref": ref, "zone": first,
                     "label": run[0]["label"],
                     "index": d.get("index", -1), "y": g,
                     "indent": d.get("indent", -1),
                     "width": d.get("width", -1),
                     "h": d.get("h", -1),
                     "exempt": bool(d.get("exempt")),
                     "note": d.get("note", "")})
            # A ruled start never reaches `got`, the decoder skipping it, so it is added
            # here: still in the table, and out of the headline count.
            for s in starts:
                if not s["exempt"] or any(abs(s["y"] - w) <= tol for w in want):
                    continue
                acc["rows"].append(
                    {"kind": "ruled", "ref": ref, "zone": first,
                     "label": run[0]["label"],
                     "index": s["index"], "y": s["y"],
                     "indent": s["indent"], "width": s["width"], "h": -1,
                     "exempt": True, "note": s["note"]})
        return acc

    todo = list(refs if refs is not None else zone_refs(root, store))
    for acc in pmap(_one, todo, jobs, tick):
        if acc is None:            # exempt, unkeyed, or no raster — not a page read
            continue
        pages += 1
        line_heights.extend(acc["heights"])
        internal += acc["internal"]
        fired += acc["fired"]
        asserted += acc["asserted"]
        recovered += acc["recovered"]
        rows.extend(acc["rows"])

    fn = [r for r in rows if r["kind"] == "false_negative"]
    return ({"pages_read": pages,
             "asserted_boundaries": asserted,
             "recovered": recovered,
             "recall_pct": round(100 * recovered / asserted, 1) if asserted else 0.0,
             "false_negatives": len(fn),
             # Three ways to miss, with different remedies: no line detected there
             # (welded or dropped), a line near the margin, a line just under the
             # threshold. **`h`, not the sign of `indent`, says whether a line was
             # found**: a real line can sit left of the margin (`1-160` reads -36).
             "fn_no_line_detected": sum(1 for r in fn if r["h"] < 0),
             "fn_flush_left": sum(1 for r in fn if r["h"] >= 0 and r["indent"] < 10),
             "fn_slight_indent": sum(1 for r in fn if r["h"] >= 0 and r["indent"] >= 10),
             "boundaries_produced": fired,
             "false_positives": sum(1 for r in rows
                                    if r["kind"] == "false_positive"),
             "ruled": sum(1 for r in rows if r["kind"] == "ruled"),
             "pages_changed": len({r["ref"] for r in rows
                                   if r["kind"] == "false_positive"}),
             **_line_health(line_heights),
             "note": ("measured on the page the rule *produces*, after "
                      "consolidation — not on where it fires, which counted cuts "
                      "that fold straight back and so overstated the damage. Each "
                      "same-label run is merged first, because that is the page a "
                      "segmenter can give. Boundaries match within min_zone_h_px. "
                      "`false_positive` is still a worklist rather than a rate: gt "
                      "cannot arbitrate, being what the rule corrects. `ruled` is "
                      "what a human has already answered, in "
                      "gt/zones/_para_exempt.json — still listed, with its note, "
                      "and out of the worklist")},
            rows)


# ---------------------------------------------------------------- the scoring

def model_split_path(model_path: str | Path, split: str,
                     root: Path = Path(".")) -> Path:
    p = Path(model_path)
    if not p.is_absolute():
        p = shared(root, p)
    return p.with_suffix(f".{split}.lst")


def model_splits(model_path: str | Path,
                 root: Path = Path(".")) -> dict[str, str] | None:
    """The split **this model** trained on, from the lists copied beside it.

    Verbatim copies of the `train.lst`/`eval.lst` the run consumed. They travel with the
    model because the work directory's lists are the *next* run's input, rewritten by
    every `assemble`: scoring by those silently judges one model by another's split.

    None where the model carries no lists.
    """
    refuse_another_texts(manifest_path(model_path, root), root, "score")
    out: dict[str, str] = {}
    for split in ("train", "eval"):
        p = model_split_path(model_path, split, root)
        if not p.exists():
            continue
        for name in _read_lst(p):
            try:
                out[ref_of(Path(name).stem, root)] = split
            except ValueError:
                continue
    return out or None


def _frozen_splits(root: Path = Path(".")) -> dict[str, str] | None:
    """The split the training run actually consumed, from `train/zones-seg/data/*.lst`.

    **Not `own_splits`**: the live lists move, a page keyed after the run defaulting into
    `train`. None when the frozen lists are missing, and the caller must then refuse, not
    substitute.
    """
    work = root / DATADIR
    out: dict[str, str] = {}
    for split in ("train", "eval"):
        p = work / f"{split}.lst"
        if not p.exists():
            return None
        for name in _read_lst(p):
            try:
                out[ref_of(Path(name).stem, root)] = split
            except ValueError:
                continue
    return out or None


def _y_overlap(a: dict, b: dict) -> int:
    return max(0, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))


# kraken raises this once per process, about the pinned model and not any page:
# `models/blla.mlmodel` predates its new polygon extractor. Defined here because
# `recognize`, which also filters it, may import this module and not the reverse.
POLYGON_WARNING = "Enforcing use of the new polygon extractor"

PRED_CACHE = "_pred_cache"


def pred_cache_key(model_sha: str, decode: str, cfg: dict | None = None) -> str:
    """The cache key: the weights, the decoder, and whatever else the decoder reads.

    The key must name every input. `raw` reads nothing but the net; `dp` decodes against
    the zone config's numbers, so an edit to `config/zones.json` must change its key.
    """
    if decode != "dp":
        return f"{model_sha[:16]}-{decode}"
    body = json.dumps(cfg or {}, sort_keys=True, ensure_ascii=False)
    return (f"{model_sha[:16]}-dp-"
            f"{hashlib.sha256(body.encode('utf-8')).hexdigest()[:8]}")


def pred_cache_dir(key: str, root: Path = Path(".")) -> Path:
    """Where a checkpoint's in-memory predictions are kept between processes.

    Under `mz/zones/`, the store for what a model emitted, but in a subdirectory keyed by
    the checkpoint's sha256: a *candidate* model's output must not be mistaken for the
    installed one's, and nothing that reads the store looks in there.

    Not under `train/zones-seg/`, whose base may hold only `data/` and `model/` (tested).
    """
    return zone_dir(root, MZDIR) / PRED_CACHE / key


def _cached_pred(path: Path, blot: Path) -> list | None:
    """This page's zones from the cache, or None if nothing usable is there.

    A stale entry is unknown, never usable, as in `cached_ink`. Stamped with the *blot's*
    mtime and size, the blot being what `predicted_zones` reads.
    """
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
        st = blot.stat()
        if rec["mtime_ns"] == st.st_mtime_ns and rec["size"] == st.st_size:
            return rec["zones"]
    except (OSError, ValueError, KeyError):
        pass
    return None


def _segment_page(blot: Path, net, device: str, decode: str, ref: str,
                  root: Path, cfg: dict) -> list:
    """One page's zones. The unit both the serial loop and the pool run."""
    from kraken import blla
    from PIL import Image

    with Image.open(blot) as s:
        page = s.convert("RGB")
    if decode == "dp":
        return _dp_zones(ref, root, cfg, net, page, device)
    seg = blla.segment(page, model=net, device=device)
    return [
        {"label": label,
         "x0": min(p[0] for p in g.boundary), "x1": max(p[0] for p in g.boundary),
         "y0": min(p[1] for p in g.boundary), "y1": max(p[1] for p in g.boundary)}
        for label, group in (seg.regions or {}).items() for g in group]


_WORKER: dict = {}


def _seg_worker_init(root: Path, model_path, device: str, decode: str,
                     cfg: dict, log_dir=None) -> None:
    """Load this worker's segmenter once, with its stderr already closed off.

    **The capture comes before the load**, as in `recognize._worker_init`: kraken and
    torch both write warnings while a model comes up.
    """
    import warnings

    from .parallel import capture_stderr

    if log_dir is not None:
        capture_stderr(log_dir)
    # By message, never by category, so the capture file is empty in the ordinary case and
    # a non-empty one is worth reading.
    warnings.filterwarnings("ignore", message=POLYGON_WARNING)

    net, _ = load_segmenter(model_path, root)
    _WORKER.update(net=net, device=device, decode=decode, root=root, cfg=cfg)


def _seg_worker(item: tuple[str, str]) -> list:
    ref, blot = item
    w = _WORKER
    return _segment_page(Path(blot), w["net"], w["device"], w["decode"],
                         ref, w["root"], w["cfg"])


def _segment_pool(todo, n, root, model_path, device, decode, cfg, tick=None,
                  done_before=0, total=0, on_done=None):
    """`todo` across `n` processes, each loading the segmenter once.

    Processes and not threads, as in `recognize._predict_pool`: the sweep is a brief
    forward pass and then single-core Python (`.claude/rules/zones.md`). **`spawn`, not
    fork**: a forked child inherits a CUDA context it cannot use.

    Results come back in `todo` order. `tick` continues the caller's count, which already
    includes the cache hits.

    **`on_done` fires per completion, not at the end**, so a killed run keeps the pages it
    finished.
    """
    import multiprocessing as mp
    import tempfile
    from concurrent.futures import ProcessPoolExecutor, as_completed

    from .parallel import worker_output

    out: list = [None] * len(todo)
    log_dir = Path(tempfile.mkdtemp(prefix="harness-segment-"))
    with ProcessPoolExecutor(
            max_workers=n, mp_context=mp.get_context("spawn"),
            initializer=_seg_worker_init,
            initargs=(root, model_path, device, decode, cfg, log_dir)) as ex:
        futures = {ex.submit(_seg_worker, (r, str(b))): i
                   for i, (r, b) in enumerate(todo)}
        for k, fut in enumerate(as_completed(futures), 1):
            i = futures[fut]
            out[i] = fut.result()
            if on_done:
                on_done(todo[i][0], todo[i][1], out[i])
            if tick:
                tick(todo[i][0], done_before + k, total or len(todo))
    return out, worker_output(log_dir)


def predicted_zones(refs: list[str], root: Path = Path("."),
                    cfg: dict | None = None,
                    model_path: str | Path | None = None,
                    decode: str = "dp", device: str = "auto",
                    tick=None, cache: bool = True,
                    stats: dict | None = None,
                    jobs: int | None = None) -> dict[str, list]:
    """`{ref: [zone]}` — the predictions to score, from a store or from a model.

    With `model_path`, pages are segmented **without writing to the store**, so a model can
    be measured before it is trusted and an editing session is not disturbed. Without it,
    `mz/zones/` is read. Timings are in `.claude/rules/zones.md`.

    The model branch is cached, keyed on the checkpoint's sha256 (`pred_cache_key`),
    because installing runs this sweep twice over one checkpoint: the preview, then
    `--commit`. `cache=False` is for tests and has no flag: the key is content-addressed,
    so no command reaches a stale hit. `stats`, when given, is filled with the hits
    (`cached`), the `workers`, and any worker stderr.

    `jobs` runs the misses across processes; 1 keeps the in-process loop. The two must
    produce identical reports, which is tested.
    """
    if model_path is None:
        return {r: read_zones(r, root, store=MZDIR) for r in refs}

    cfg = cfg or zc.load_config(root)
    # **The sha off the file, not out of a loaded model.** This process must hold no CUDA
    # context when a pool runs: one more than the workers' does not fit on an 8 GB card,
    # and the run stalls. The model is loaded only where this process segments.
    src = Path(model_path)
    if not src.is_absolute():
        src = shared(root, src)
    if not src.exists():
        raise FileNotFoundError(f"no segmentation model at {src}")
    sha = _model_sha256(src)
    if device == "auto":
        import torch
        device = "cuda:0" if torch.cuda.is_available() else "cpu"

    # Each decoder has its own key: they give different zones from the same weights.
    cdir = (pred_cache_dir(pred_cache_key(sha, decode, cfg), root)
            if (cache and sha) else None)
    hits = 0

    out: dict[str, list] = {}
    todo: list[tuple[str, Path]] = []
    reported = 0

    def _report(item) -> None:
        nonlocal reported
        reported += 1
        if tick:
            tick(item, reported, len(refs))

    def _store(ref: str, blot: Path) -> None:
        if cdir is None:
            return
        st = blot.stat()
        cdir.mkdir(parents=True, exist_ok=True)
        # Written per page, so an interrupted sweep keeps the pages it finished.
        (cdir / f"{stem_for(ref, root)}.json").write_text(
            json.dumps({"mtime_ns": st.st_mtime_ns, "size": st.st_size,
                        "zones": out[ref]}), encoding="utf-8")

    # The cache is read and written in the parent, never in a worker. A page with no blot
    # still counts toward the bar, whose total is the work-list named.
    for ref in refs:
        blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
        if not blot.exists():
            out[ref] = []
            _report(ref)
            continue
        if cdir is not None:
            got = _cached_pred(cdir / f"{stem_for(ref, root)}.json", blot)
            if got is not None:
                out[ref], hits = got, hits + 1
                _report(ref)
                continue
        todo.append((ref, blot))

    n = gpu_workers(jobs, len(todo)) if todo else 1
    if n > 1:
        # The workers load their own segmenters and this process none.
        def _landed(ref, blot, zones):
            out[ref] = zones
            _store(ref, blot)

        _rows, worker = _segment_pool(todo, n, root, model_path, device, decode,
                                      cfg, tick, reported, len(refs),
                                      on_done=_landed)
        reported += len(todo)
        if stats is not None and worker.get("stderr_lines"):
            stats.update(worker)
    elif todo:
        # Loaded only here, so a fully cached run never touches the GPU.
        net, _ = load_segmenter(model_path, root)
        for ref, blot in todo:
            out[ref] = _segment_page(blot, net, device, decode, ref, root, cfg)
            _store(ref, blot)
            _report(ref)

    if stats is not None:
        stats["cached"] = hits
        stats["workers"] = n
    return out


def score(root: Path = Path("."), cfg: dict | None = None,
          model_path: str | Path | None = None, decode: str = "dp",
          device: str = "auto", tick=None, jobs: int | None = None,
          unreviewed: bool = False) -> dict:
    """Compare predictions, `model_path`'s or `mz/zones/`, against `gt/zones/`, and with
    `unreviewed` against `llm/zones/` for the pages no human has saved.

    Zones are a vertical partition, so a prediction is matched to the ground truth it
    **overlaps most in y**, which separates a region misnamed from a region missed.

    - The split is the one the run consumed: the lists beside the model, else the
      **frozen** ones in `train/zones-seg/data/`. With neither, this refuses and does not
      use the live lists, which move as pages are keyed.
    - The result is **per split and never blended**: the model trained on the `train`
      pages, so agreement there is the editor's own judgement read back.

    `confusion` shows a model that finds the regions and misnames them consistently, which
    is a mapping fault and not a weak model.
    """
    # The model's own split first. The work directory's lists are rewritten by every
    # `assemble`; a checkpoint not yet installed has no others, so the report says which
    # were used.
    frozen = model_splits(model_path, root) if model_path else None
    split_src = "manifest"
    if frozen is None:
        frozen = _frozen_splits(root)
        split_src = f"{DATADIR}/*.lst"
    if frozen is None:
        raise FileNotFoundError(
            f"no split for this model: neither a manifest beside it nor "
            f"{DATADIR}/train.lst. One of them has to say what the run trained on, "
            "or the score is blended with the training set and reads better than "
            "it is.")

    man = load_manifest(model_path, root) if model_path else None
    moved = bool(man and man.get("corpus_digest")
                 and man["corpus_digest"] != _digest_of(root, bool(man.get("unreviewed"))))

    gt_refs = set(zone_refs(root, ZONEDIR))
    agents = set(zone_refs(root, AGENTS)) - gt_refs if unreviewed else set()
    gt_refs |= agents
    mz_refs = set(zone_refs(root, MZDIR))
    # **A ruled leaf is not scored.** It has no correct segmentation, so every region drawn
    # there would count as spurious and pull the precision down.
    splits_now = own_splits(root)
    # A model can be asked about every keyed page; a store only about the pages it holds.
    candidates = gt_refs if model_path is not None else (gt_refs & mz_refs)
    skipped_exempt = sorted(r for r in candidates
                            if is_exempt(r, root, splits_now))
    both = sorted(candidates - set(skipped_exempt), key=parse_ref)

    cfg = cfg or zc.load_config(root)
    pred_stats: dict = {}
    preds = predicted_zones(both, root, cfg, model_path, decode, device, tick,
                            stats=pred_stats, jobs=jobs)

    confusion: dict[tuple[str, str], int] = {}
    for ref in both:
        truth = _truth(ref, root)
        pred = preds[ref]
        for t in truth:
            best, best_ov = None, 0
            for p in pred:
                ov = _y_overlap(t, p)
                if ov > best_ov:
                    best, best_ov = p, ov
            got = best["label"] if best is not None else ""
            confusion[(t["label"], got)] = confusion.get((t["label"], got), 0) + 1

    # Two rows per split: what the model emitted, and what survives the store's own minimum
    # height. The filtered figure alone would flatter the model; the raw one alone would
    # describe output nobody is shown.
    min_h = int(cfg["min_zone_h_px"])
    rows = []
    for k in ("trained-on", "eval", "unseen"):
        refs_k = [r for r in both
                  if {"train": "trained-on", "eval": "eval"}.get(
                      frozen.get(r), "unseen") == k]
        for tag, floor in (("as emitted", 0), (f">={min_h}px", min_h)):
            rows.append({
                "split": k, "counting": tag,
                "pages": len(refs_k),
                **_recall_precision(refs_k, root, floor, preds)})

    conf = [{"truth": t, "predicted": p or "(unmatched)", "n": n}
            for (t, p), n in sorted(confusion.items(), key=lambda kv: -kv[1])]
    return {"pages_compared": len(both),
            "unreviewed": len(agents & set(both)),
            "predictions_cached": pred_stats.get("cached", 0),
            # The exact set scored, for the independence report printed beside this. The
            # CLI pops it before printing.
            "scored_refs": both,
            # Named, so a smaller scored set does not look like pages never predicted.
            "exempt_skipped": " ".join(skipped_exempt),
            "note": ("matched by greatest y-overlap; never blended across splits — "
                     "the model trained on the `trained-on` rows, so agreement "
                     "there is this editor's own judgement read back. Pages ruled "
                     "exempt are excluded: a plate has no correct segmentation, so "
                     "every region drawn on one is spurious and nothing can offset it"),
            "model": str(model_path) if model_path else "mz/zones/",
            "decoder": decode if model_path else "(as stored)",
            "split_from": split_src,
            "corpus_moved_since_training": moved,
            "splits": rows, "confusion": conf,
            "permutation": _permutation_test(both, frozen, root, preds)}


def _truth(ref: str, root: Path) -> list[dict]:
    """What a prediction is scored against: the human's zones, else the agents'."""
    store = ZONEDIR if alto_for(ref, root).exists() else AGENTS
    return read_zones(ref, root, store=store)


def _digest_of(root: Path, unreviewed: bool) -> str:
    """The digest of what a run trained on: `gt/zones/`, and `llm/zones/` where it took that."""
    own = corpus_digest(root)
    return f"{own}+{corpus_digest(root, AGENTS)}" if unreviewed else own


def _recall_precision(refs: list[str], root: Path = Path("."),
                      floor: int = 0, preds: dict | None = None) -> dict:
    """Agreement in both directions, over predictions at least `floor` px tall.

    - `recall`: human zones with a correctly-labelled prediction over them;
    - `precision`: predicted zones whose best human match agrees, which is what falls when
      the model over-segments;
    - `missed` / `spurious`: zones on either side that nothing overlaps, as counts;
    - `edge_px`: the median of |Δtop| and |Δbottom| over correctly-labelled pairs.

    A zone is "matched" if anything overlaps it at all: generous about matching and strict
    about the label, so recall and precision measure *naming*, and `edge_px` geometry.
    """
    gt_n = pred_n = hit = pred_hit = 0
    missed = spurious = 0
    edges: list[int] = []
    for ref in refs:
        truth = _truth(ref, root)
        src = preds[ref] if preds is not None else read_zones(ref, root, store=MZDIR)
        pred = [p for p in src if p["y1"] - p["y0"] >= floor]
        gt_n += len(truth)
        pred_n += len(pred)
        for t in truth:
            best, ov = None, 0
            for p in pred:
                o = _y_overlap(t, p)
                if o > ov:
                    best, ov = p, o
            if best is None:
                missed += 1
            elif best["label"] == t["label"]:
                hit += 1
                edges.append(abs(best["y0"] - t["y0"]))
                edges.append(abs(best["y1"] - t["y1"]))
        for p in pred:
            best, ov = None, 0
            for t in truth:
                o = _y_overlap(t, p)
                if o > ov:
                    best, ov = t, o
            if best is None:
                spurious += 1
            elif best["label"] == p["label"]:
                pred_hit += 1
    med = sorted(edges)[len(edges) // 2] if edges else None
    return {"gt_zones": gt_n, "pred_zones": pred_n,
            "recall": round(100 * hit / gt_n, 1) if gt_n else 0.0,
            "precision": round(100 * pred_hit / pred_n, 1) if pred_n else 0.0,
            "missed": missed, "spurious": spurious,
            "edge_px": med}


def _permutation_test(refs: list[str], frozen: dict[str, str],
                      root: Path = Path("."), preds: dict | None = None) -> dict:
    """Is the disagreement a **consistent relabelling** or a weak model?

    A permutation means the geometry was learned and only the names on the output channels
    are wrong, which `remap_model` repairs; diffuse error means the model is no good.

    Derived on the **training** pages and tested on the **held-out** ones, or it would
    agree with itself by construction. `holds_out` is the number to read.

    `bijective` is separate: a map sending two truth labels to one predicted label is no
    relabelling but two classes the model cannot tell apart.
    """
    votes: dict[str, dict[str, int]] = {}
    held: list[tuple[str, str]] = []
    for ref in refs:
        split = frozen.get(ref)
        truth = _truth(ref, root)
        pred = preds[ref] if preds is not None else read_zones(ref, root, store=MZDIR)
        for t in truth:
            best, best_ov = None, 0
            for p in pred:
                ov = _y_overlap(t, p)
                if ov > best_ov:
                    best, best_ov = p, ov
            if best is None:
                continue
            if split == "train":
                votes.setdefault(t["label"], {})
                votes[t["label"]][best["label"]] = \
                    votes[t["label"]].get(best["label"], 0) + 1
            elif split == "eval":
                held.append((t["label"], best["label"]))

    # truth -> the label the model most often emits for it, learned on train only.
    perm = {t: max(c.items(), key=lambda kv: kv[1])[0] for t, c in votes.items()}
    targets = list(perm.values())
    bijective = len(set(targets)) == len(targets)

    agree = sum(1 for t, p in held if perm.get(t) == p)
    return {
        "derived_on": "trained-on pages only",
        "bijective": bijective,
        # On a *correct* model the map is the identity, which is bijective and holds out
        # too, so `bijective` alone cannot mean "the labels are shuffled".
        "is_identity": all(t == p for t, p in perm.items()),
        "holds_out": (round(100 * agree / len(held), 1) if held else 0.0),
        "held_out_zones": len(held),
        "map": " ".join(f"{t}->{p}" for t, p in sorted(perm.items())),
    }


def install_model(checkpoint: str | Path, root: Path = Path("."),
                  name: str = "zones-seg", cfg: dict | None = None,
                  commit: bool = False, device: str = "auto", tick=None,
                  jobs: int | None = None, decode: str = "dp",
                  unreviewed: bool = False) -> dict:
    """Score a checkpoint, refuse it if its class map is permuted, and install it.

    1. score it in memory against `gt/zones/`;
    2. **refuse a permuted class map** (`remap_model`), which must never reach `models/`
       unnoticed;
    3. under `commit`, copy the weights and the split lists and write the manifest
       (`manifest_path`).
    """
    import shutil
    cfg = cfg or zc.load_config(root)
    src = Path(checkpoint)
    if not src.is_absolute():
        src = root / src
    if not src.exists():
        raise FileNotFoundError(f"no checkpoint at {checkpoint}")

    # A preview pays for the full sweep too: the refusal below and the manifest both need
    # the score. `decode` is passed and not left to a default, so the manifest's numbers
    # are the ones `harness train score zones` shows.
    rep = score(root, cfg, model_path=checkpoint, device=device, tick=tick,
                jobs=jobs, decode=decode, unreviewed=unreviewed)
    perm = rep["permutation"]
    if perm["bijective"] and not perm["is_identity"] and perm["holds_out"] >= 90:
        raise ValueError(
            "refusing to install: the class map is permuted — a 1-1 relabelling "
            f"derived on the training pages predicts {perm['holds_out']}% of "
            "held-out zones, which means the geometry was learned and the names on "
            "the output channels are wrong. Run `harness train remap CHECKPOINT "
            "--commit` first. See the train-zones skill, 'Diagnosing a "
            "permuted class map'.")

    dest_dir = shared(root, MODELDIR)
    refuse_another_texts(dest_dir / f"{name}.json", root)
    rel = f"{MODELDIR}/{name}.safetensors"
    # Beside the manifest that was asked about, never by a lookup of its own: the file is
    # not there yet, and `shared` would answer with the workspace's.
    dest = dest_dir / f"{name}.safetensors"
    kept = {f"{r['split']}/{r['counting']}":
            {"pages": r["pages"], "recall": r["recall"],
             "precision": r["precision"]}
            for r in rep["splits"] if r["pages"]}

    # The split is copied, not re-encoded — see `model_splits`.
    lists = {s: root / DATADIR / f"{s}.lst" for s in ("train", "eval")}
    missing = [s for s, p in lists.items() if not p.exists()]
    if missing:
        raise FileNotFoundError(
            f"no {', '.join(missing)}.lst in {DATADIR} — the split this checkpoint "
            "trained on has to be copied beside it, or nothing can tell later which "
            "pages it saw. Run `harness train assemble zones` before training, and install before "
            "assembling again.")

    man = {
        "name": name,
        "model": rel,                       # relative, always: this file is tracked
        "installed_from": Path(checkpoint).as_posix(),
        "sha256": _model_sha256(src),
        "train_merges": zc.train_merges(cfg),
        "text": stem(root),
        "corpus_digest": _digest_of(root, unreviewed),
        "unreviewed": unreviewed,
        "kraken": _kraken_version(),
        # Which decoder the score below was taken with: the two differ by ~30 points of
        # precision on the same weights.
        "decode": decode,
        "score": kept,
    }
    counts = {s: len(_read_lst(p)) for s, p in lists.items()}
    out = {"model": rel,
           "train_pages": counts["train"], "eval_pages": counts["eval"],
           "score": " ".join(f"{k} r{v['recall']}/p{v['precision']}"
                             for k, v in kept.items()),
           "corpus_digest": man["corpus_digest"],
           "committed": commit}
    if not commit:
        out["note"] = "preview only — pass --commit to install"
        return out

    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dest)
    for s, p in lists.items():
        shutil.copy(p, model_split_path(dest, s, root))
    manifest_path(dest, root).write_text(
        json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out["wrote"] = (f"{rel}, {name}.json, {name}.train.lst, {name}.eval.lst")
    return out


def _kraken_version() -> str:
    try:
        from importlib.metadata import version
        return version("kraken")
    except Exception:
        return "unknown"


MIN_HOLDOUT = 80.0


def remap_model(root: Path = Path("."), model_path: str | Path = DEFAULT_MODEL,
                commit: bool = False, cfg: dict | None = None,
                unreviewed: bool = False, device: str = "auto", tick=None,
                jobs: int | None = None) -> dict:
    """Put the learned names back on the model's output channels.

    A run can store a `class_mapping` that does not match what the channels learned, in
    two ways. Both `ketos segtrain --resize` branches assign new class indices by iterating
    a **set difference** (`kraken/train/blla.py:531` and `:574`), and Python randomises
    string hashing per process. And **without `--resize`** the targets are numbered in the
    order the training pages first show each class (`BaselineSet.add`), before the base
    model's numbering is laid over the dataset's and stored: the log's "Training Class
    Summary" has the numbers the channels learned. The symptom is agreement far below chance on the training data (0.2%
    where guessing among seven classes gives ~14%), and `score`'s `permutation` measures
    it. The repair is a rename and not a retrain, which could come out permuted again.

    **The direction**: `score`'s map reads truth → what the model calls it. A region truly
    of class `T` surfaces on the channel named `perm[T]`, so the corrected mapping is
    `new[T] = old[perm[T]]`.

    Refuses unless the permutation is bijective, holds out at `MIN_HOLDOUT` or above, and
    covers every class the model declares: renaming two classes the model cannot separate
    would bury a real defect. `commit` is required to write, and the original is kept
    beside it as `.bak`.

    A checkpoint named by `model_path` is measured itself, in memory. Only the default
    model is measured by `mz/zones/`, which are its own predictions; they say nothing of
    another.
    """
    from kraken.models.loaders import load_models
    from kraken.models.writers import write_safetensors

    named = None if Path(model_path) == Path(DEFAULT_MODEL) else model_path
    rep = score(root, cfg, model_path=named, device=device, tick=tick, jobs=jobs,
                unreviewed=unreviewed)
    perm_rep = rep["permutation"]
    perm = dict(p.split("->") for p in perm_rep["map"].split() if "->" in p)

    # Checked **before the model is opened**, so thin evidence is the reason given.
    problems = []
    if perm_rep["is_identity"]:
        problems.append("the map is the identity — the model's labels already agree "
                        "with the ground truth, so there is nothing to rename")
    if not perm_rep["bijective"]:
        problems.append("the map is not 1-1 — two classes the model cannot separate "
                        "is not a relabelling")
    if perm_rep["holds_out"] < MIN_HOLDOUT:
        problems.append(f"it predicts only {perm_rep['holds_out']}% of held-out "
                        f"zones, under the {MIN_HOLDOUT}% this requires")
    if problems:
        raise ValueError("refusing to rewrite the class mapping: "
                         + "; ".join(problems))

    p = Path(model_path)
    if not p.is_absolute():
        p = shared(root, p)
    models = load_models(p)
    old = dict(models[0].user_metadata["class_mapping"]["regions"])

    missing = sorted(set(old) - set(perm))
    if missing:
        raise ValueError(
            "refusing to rewrite the class mapping: no evidence for "
            + ", ".join(missing) + " — absent from the ground truth compared, so "
            "nothing says what those channels learned")

    new = {t: old[perm[t]] for t in perm}
    if sorted(new.values()) != sorted(old.values()):
        raise ValueError("the rewritten mapping does not cover the same channels — "
                         "refusing rather than writing a model that indexes a "
                         "heatmap it does not have")

    changed = [{"channel": c,
                "was": next(k for k, v in old.items() if v == c),
                "now": next(k for k, v in new.items() if v == c)}
               for c in sorted(old.values())]
    out = {"model": str(p), "holds_out": perm_rep["holds_out"],
           "channels": changed, "committed": commit}
    if not commit:
        out["note"] = "preview only — pass --commit to write"
        return out

    import shutil
    bak = p.with_suffix(p.suffix + ".bak")
    if not bak.exists():
        shutil.copy(p, bak)
    models[0].user_metadata["class_mapping"]["regions"] = new
    p.unlink()
    write_safetensors(models, p)
    out["backup"] = str(bak)
    out["sha256"] = _model_sha256(p)
    return out


# --------------------------------------------------------- segtrain assembly

# Pure scratch, which `assemble` may clobber: an installed model carries its own split
# beside it (`model_splits`).
#
# Two halves, and nothing in the base: `data/` is what `assemble` lays out and `ketos`
# reads, a raster link and an ALTO per page and the two `.lst` files; `model/` is where the
# run writes its per-epoch checkpoints. Apart, so a glob over the training set cannot pick
# up a checkpoint.
WORKDIR = train.ZONES.workdir
DATADIR = train.ZONES.datadir
RUNDIR = train.ZONES.rundir


def _write_merged(src: Path, dest: Path, merges: dict[str, str]) -> bool:
    """Copy a zone ALTO into the training set with `train_merges` applied — **if the
    fold touches this page at all.**

    Rewrites `OtherTag/@LABEL` only. Two tags that collide after folding are left as two
    tags carrying the same label, which kraken's merged-class support expects
    (`BaselineSet.merged_classes`).

    Returns whether anything was folded, which is also **whether anything was written**.
    The caller links the page when nothing was: an identical copy could silently fall
    behind the store.
    """
    tree = etree.parse(str(src))
    hit = False
    for tag in tree.iter(f"{{{ALTO_NS}}}OtherTag"):
        label = tag.get("LABEL")
        if label in merges:
            tag.set("LABEL", merges[label])
            hit = True
    if hit:
        tree.write(str(dest), xml_declaration=True, encoding="UTF-8")
    return hit


#: The share of the pages only agents have zoned that is held out, drawn by the page's name:
#: the marks are a human's, and stand in `gt/`.
HELD_OUT = 0.2


def _agents_split(root: Path, splits: dict[str, str]) -> dict[str, str]:
    """`{ref: split}` over the pages of text whose zones are agents' alone."""
    from .readings import draw
    known = set(zone_refs(root))
    return {r: "eval" if draw(r, "zones held out", root) < HELD_OUT else "train"
            for r in zone_refs(root, AGENTS)
            if r not in known and splits.get(r) not in LEAF_KINDS and not is_exempt(r, root)}


def _lent(name: str, share: float, root: Path) -> tuple[Path, list[str], dict[str, str]]:
    """`(book, refs, folds)`: this share of the pages another book of the workspace trains
    on, the same ones on every run. None of its held-out pages, whatever the share."""
    from .readings import draw
    book = (workspace_root(root) or Path(root)) / name
    if book.resolve() == Path(root).resolve() or not (book / "project.json").is_file():
        raise ValueError(f"no book {name!r} beside this one")
    splits = own_splits(book)
    try:
        merges = zc.train_merges(zc.load_config(book))
    except (FileNotFoundError, ValueError):
        merges = {}
    return book, [r for r in zone_refs(book) if splits.get(r, DEFAULT_SPLIT) == "train"
                  and draw(r, "zones lent", book) < share], merges


def assemble(root: Path = Path("."), scratch: bool = False,
             tick: Callable | None = None, also: dict[str, float] | None = None,
             unreviewed: bool = False) -> dict:
    """Lay out `train/zones-seg/` for `ketos segtrain`, and report the invocation.

    `also` is a share of other books' training pages, by the book's folder, for a book with
    too few of its own. **Only this book's pages are held out**: the model is for it.
    `unreviewed` takes in this book's pages that agents zoned and no human has saved.

    ketos resolves a page's image through the ALTO's own
    `sourceImageInformation/fileName`, relative to the XML, so the zone file and its
    **blotted** raster sit in one directory under the name the ALTO carries. Both are
    symlinked, except the ALTO of a page `train_merges` folds, which is a copy.

    **A page whose blot is missing is left out and reported**, never trained off the plain
    scan: that would teach the figure-shaped body zone the blot exists to prevent.

    The `ketos segtrain` command is *reported, not run*. Its form is verified against
    kraken 7.0.3, where:

    - **`-s` means two things**: the seed on the group, the VGSL spec on `segtrain`.
      Without the seed the run is not repeatable.
    - **`-d/--device` and `--workers` are group-level too**, and go before the subcommand.
    - There is no region-only flag; it follows from the data, `gt/zones/` carrying no
      `TextLine`.
    - It fine-tunes with `-i`, there being too few pages to learn a convolutional stack
      from nothing; `--resize new` sets the output layer to exactly the training data's
      classes (`_base_and_resize`).
    - **`--resize`'s `--help` lists values the code rejects.** `kraken/train/blla.py`
      implements only `fail`, `union` and `new`; `both` and `add` die with an unreadable
      `AttributeError` after the data has loaded.

    The run writes to `train/zones-seg/model/`, never `models/`, which `install_model`
    fills.
    """
    import os
    splits = own_splits(root)
    # A corpus with no config declares no folds; `merged` in the report says so.
    try:
        merges = zc.train_merges(zc.load_config(root))
    except (FileNotFoundError, ValueError):
        merges = {}
    work = root / DATADIR
    work.mkdir(parents=True, exist_ok=True)
    # Made here because kraken creates the output directory it is given but not its
    # parents, and the reported command has to run as printed.
    (root / RUNDIR).mkdir(parents=True, exist_ok=True)
    counts = {"train": 0, "eval": 0}
    missing: list[str] = []
    listed: dict[str, list[str]] = {"train": [], "eval": []}
    merged_pages = 0

    # Counted from the marks, not in the loop below: a ruled leaf holds no zone file, so
    # the loop never meets it.
    exempted = sum(1 for v in splits.values() if v in LEAF_KINDS)

    def lay(name: str, alto: Path, blot: Path, folds: dict[str, str]) -> bool:
        """One page's two files into the work directory; whether its ALTO is a folded copy."""
        folded = False
        for target, link in ((alto, work / f"{name}.xml"), (blot, work / f"{name}.png")):
            if link.is_symlink() or link.exists():
                link.unlink()
            if folds and target is alto and _write_merged(target, link, folds):
                folded = True
            else:
                link.symlink_to(os.path.relpath(target.resolve(), work.resolve()))
        return folded

    agents = _agents_split(root, splits) if unreviewed else {}
    stores = {**dict.fromkeys(zone_refs(root), ZONEDIR), **dict.fromkeys(agents, AGENTS)}
    refs = sorted(stores, key=parse_ref)
    for ref in ptrack(refs, tick):
        split = agents.get(ref) or splits.get(ref, DEFAULT_SPLIT)
        # A page holding both a ruling and a file (`zones check`'s `exempt-holds-zones`)
        # must not reach a training list.
        if split in LEAF_KINDS:
            continue
        alto = alto_for(ref, root, stores[ref])
        blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
        if not blot.exists():
            missing.append(ref)
            continue
        # The ALTO is a copy **only on a page the fold changes**. Unlinked first: writing
        # through a symlink would edit the ground truth.
        merged_pages += lay(stem_for(ref, root), alto, blot, merges)
        # The work-dir path, **unresolved and relative to the root**. `.resolve()` would
        # follow the symlink back to `gt/zones/`, and kraken would look for the raster
        # beside the real ALTO and never read the blot. Relative, because these lists are
        # copied beside the installed model and the command assumes the root as cwd.
        listed[split].append(f"{DATADIR}/{stem_for(ref, root)}.xml")
        counts[split] += 1

    lent, theirs = [], set()
    for name, share in (also or {}).items():
        book, pages, folds = _lent(name, share, root)
        held = 0
        for ref in pages:
            page, blot = stem_for(ref, book), blot_dir(book) / f"{stem_for(ref, book)}.png"
            if not blot.exists():
                missing.append(page)
                continue
            merged_pages += lay(page, alto_for(ref, book), blot, folds)
            listed["train"].append(f"{DATADIR}/{page}.xml")
            theirs |= {folds.get(z["label"], z["label"]) for z in read_zones(ref, book)}
            held += 1
        counts["train"] += held
        lent.append(f"{name} {held}")

    for split in ("train", "eval"):
        (work / f"{split}.lst").write_text(
            "".join(p + "\n" for p in sorted(listed[split])), encoding="utf-8")

    classes = sorted({merges.get(z["label"], z["label"])
                      for ref in refs
                      if splits.get(ref, DEFAULT_SPLIT) not in LEAF_KINDS
                      for z in read_zones(ref, root, store=stores[ref])} | theirs)
    _dev, _wrk = _runtime_flags()
    if scratch:
        # No `-i`, so `ketos segtrain` builds the network from its default VGSL spec with
        # random weights. No output layer is resized, so the class map cannot come out
        # permuted.
        base, resize, why = "", "", (
            "from scratch: no base model, kraken's default segmentation spec, "
            "random init. Nothing is renumbered because nothing is being reused")
    else:
        base, resize, why = _base_and_resize(root, classes)
    return {"dir": str(work),
            "train": counts["train"], "eval": counts["eval"],
            "also": " ".join(lent),
            "unreviewed": len(agents),
            "exempt_skipped": exempted,
            "missing_blot": " ".join(missing),
            "merged": " ".join(f"{k}->{v}" for k, v in sorted(merges.items())),
            "merged_pages": merged_pages,
            "classes": " ".join(classes),
            "base": base or "(none — from scratch)",
            "resize": resize or "(none needed)",
            "resize_why": why,
            "note": ("region-only — gt/zones/ carries no TextLine, so there is no "
                     "baseline head to train. Flags verified against `ketos --help` "
                     "for kraken 7.0.3: -s is group-level here and means --spec on "
                     "segtrain, and -d/--workers are group-level too. Those two are "
                     "read off this machine so the command runs as printed — it "
                     "once did not, and trained on one worker. Re-verify after any "
                     "kraken upgrade."),
            "command": SEGTRAIN_CMD.format(
                work=DATADIR, out=f"{RUNDIR}/{train.next_run(train.ZONES, root)}",
                device=_dev, workers=_wrk,
                load=("" if not base else
                      f" -i {shared_rel(root, base)}" + (f" --resize {resize}" if resize else "")))}


def _base_and_resize(root: Path, classes: list[str]) -> tuple[str, str, str]:
    """What to fine-tune from, whether `--resize` is needed at all, and why.

    **`--resize` is omitted when the class sets already match**: any run that renumbers
    classes may emit a permuted model (`remap_model`), and one that renumbers nothing
    cannot. This project's installed model is preferred over stock blla.
    """
    installed = shared(root, DEFAULT_MODEL)
    if installed.exists():
        # The class set is read from the weights; the manifest holds no copy of it.
        try:
            net, _ = load_segmenter(DEFAULT_MODEL, root)
            have = set(net.user_metadata["class_mapping"]["regions"])
        except Exception:
            return ("models/blla.mlmodel", "new",
                    "an installed model is present but unreadable; falling back to "
                    "stock blla")
        if have == set(classes):
            return (DEFAULT_MODEL, "",
                    "the installed model already has exactly these classes, so "
                    "nothing is renumbered and the permutation lottery is off")
        return (DEFAULT_MODEL, "new",
                "the installed model's classes differ ("
                + ", ".join(sorted(have ^ set(classes)))
                + ") so the output layer is refitted — run `harness train score zones` afterwards, "
                  "since renumbering can permute the class map")
    return ("models/blla.mlmodel", "new",
            "no installed model yet; blla is the stock layout net and its single "
            "`text` region class is replaced by these")



# The invocation `assemble` reports. Paths are relative to the root it was given, which is
# the cwd the command assumes.
SEGTRAIN_CMD = (
    "uv run ketos -s 42 -d {device} --workers {workers} segtrain"
    " -f alto{load}"
    " -t {work}/train.lst -e {work}/eval.lst"
    " -o {out} --augment -q early -N 200 --min-epochs 15 --lag 15"
)


# Cached because `torch.cuda.is_available()` initializes CUDA and costs ~1 s.
@lru_cache(maxsize=1)
def _runtime_flags() -> tuple[str, int]:
    """The device and worker count for the reported command, read off this machine.

    So the command runs as printed: kraken's default is a **single** data-loading worker,
    the difference between an evening and a week here. CPU only when torch finds no GPU.
    """
    device = "cpu"
    try:
        import torch
        if torch.cuda.is_available():
            device = "cuda:0"
    except Exception:
        pass
    # The main process and one core to spare. `cpu_count` can return None.
    return device, max(1, (os.cpu_count() or 4) - 2)
