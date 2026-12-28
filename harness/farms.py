"""The derived trees: what they are, what builds them, and the linking they share.

Git does not carry them, and a fresh clone has none. `FARMS` names each once;
`relink`/`rebuild` are the mechanics every builder shares; `survey` is what `harness
views check` prints.

**The registry is also the scope of the absence rule.** `Path.glob()` on a missing
directory returns empty silently, so a farm that was never built would read as one with
no pages. `paths._refs_under` refuses when the missing directory is a registered farm,
and only then: a missing `scans/` says nobody has cut the rasters here, while a missing
store (`mz/ocr/`) truly holds nothing and stays a silent empty.

Nothing here imports `zones` or `recognize`, which import this: `build` looks the
builders up lazily.
"""
from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from . import train as _train
from .layout import page_files, ref_of, stem, stem_for
from .parallel import ptrack

# The one declaration of every derived path.
SCANS = "scans"
FIGS_BLOT = "scans/w-figs-blotted"
LINE_BLOT = "scans/w-blotted"
W_FIGS = "scans/w-figs"
W_OCR = "scans/w-ocr"
FIG_CROPS = "scans/fig-crops"
TRAIN_WORK = _train.ZONES.workdir
# What is registered below. The base holds no pages itself, so registering that would
# count zero entries for a training set fully laid out.
TRAIN_DATA = _train.ZONES.datadir

# A copy of `zones.LEAF_KINDS`, since `zones` imports this module. `test_farms.py`
# holds the two in step.
_LEAF_KINDS = ("plate", "blank", "cover", "map", "apparatus")


@dataclass(frozen=True)
class Farm:
    """One derived tree.

    `kind` decides what `check` may assert:

        select   a symlink farm over one tree, membership from a criterion.
                 Exactly checkable.
        raster   painted pixels. Membership is checkable; freshness is not checked.
        source   not built by `views build`.
        scratch  reported, never rebuilt here.

    `verified` says how deep the comparison went, so that `state: ok` is never read as
    more than was tested.

    `reads` is what the *builder* must open, not what its links point at. The blot
    builder reads pixels, so without `scans/` it cannot run; `w-figs`/`w-ocr` need only
    their membership stores, and without `scans/` their links dangle, which is loud
    enough.
    """

    name: str
    path: str
    kind: str
    reads: tuple[str, ...]
    builder: str
    verified: str


FARMS = (
    # `scans/` only: `blot_one` links a page with no figure ALTO instead of painting it.
    Farm("w-figs-blotted", FIGS_BLOT, "raster", (SCANS,),
         "harness views build w-figs-blotted", "membership"),
    Farm("w-figs", W_FIGS, "select", ("gt/fig",),
         "harness views build w-figs", "membership"),
    Farm("w-ocr", W_OCR, "select", ("gt/ocr",),
         "harness views build w-ocr", "membership"),
    # `gt/fig/` is a read too, unlike the blot's: it says which pages have crops to cut.
    Farm("fig-crops", FIG_CROPS, "raster", (SCANS, "gt/fig"),
         "harness views build fig-crops", "membership"),
    # Reported, never built here. `scans/` is cut from `pdfs/`, whose entries are
    # symlinks out of the repo, so a clone cannot regenerate it. `train/` is scratch that
    # `train assemble zones` clobbers by design.
    Farm("scans", SCANS, "source", (),
         "harness scans extract --all --rasters DIR && harness scans swap DIR",
         "none"),
    Farm("train", TRAIN_DATA, "scratch", (),
         "harness train assemble zones", "none"),
    # One per leaf kind (`scans/plate/`, …): links to the leaves `gt/zones/`'s split
    # lists rule that kind.
    *(Farm(k, f"{SCANS}/{k}", "select", (SCANS,),
           f"harness views build {k}", "membership")
      for k in _LEAF_KINDS),
)

BY_NAME = {f.name: f for f in FARMS}
BY_PATH = {f.path: f for f in FARMS}

#: Every registered farm, in registry order.
NAMES = tuple(f.name for f in FARMS)

#: The farms `views build` will actually rebuild, in registry order.
BUILDABLE = tuple(f.name for f in FARMS if f.kind in ("select", "raster"))

#: The token that asks for every farm. Never implied by a bare `views build`, which
#: would start a corpus-wide repaint of `scans/w-figs-blotted/` by accident.
ALL = "all"


def select(names: Iterable[str], *, buildable_only: bool = False) -> tuple[str, ...]:
    """Expand a CLI farm selection, `all` included, into registry order without
    duplicates."""
    pool = BUILDABLE if buildable_only else NAMES
    wanted = set(names)
    if ALL in wanted:
        return tuple(pool)
    return tuple(n for n in pool if n in wanted)


def farm_for(dirpath: str | Path) -> Farm | None:
    """The farm a directory *is*, or None. Matches the path exactly, never a parent.

    `scans/` and `scans/w-figs/` are both registered and are different farms.
    """
    return BY_PATH.get(str(dirpath).strip("/"))


def require(root: Path, dirpath: str | Path) -> Path:
    """The directory, or `FileNotFoundError` naming the command that builds it.

    Only ever raises for a **registered farm path**. Anything else (a store, a `--from`
    directory) is returned whether or not it exists: see the module docstring.
    """
    d = root / str(dirpath)
    if d.is_dir():
        return d
    farm = farm_for(dirpath)
    if farm is None:
        return d
    raise FileNotFoundError(
        f"no {farm.name} at {farm.path}/ — it is derived and git does not carry it. "
        f"Build it with: {farm.builder}")


# --------------------------------------------------------------- the mechanics

def relink(link: Path, target: Path) -> None:
    """Point `link` at `target` with a **relative** symlink, replacing what is there.

    Relative because an absolute link records this machine and breaks on a clone or a
    move. A target that is itself a symlink is followed: the link names the real file.
    """
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(os.path.relpath(target.resolve(), link.parent.resolve()))


def rebuild(dirpath: Path, wanted: dict[str, Path], pattern: str) -> dict:
    """Make `dirpath` hold exactly `wanted`: one relative symlink per entry.

    An entry no longer wanted is removed and counted. `pattern` scopes that prune, so a
    farm holding two kinds of file (`scans/w-ocr/` has PNGs and XMLs) is swept once per
    kind and neither sweep deletes the other's entries.
    """
    dirpath.mkdir(parents=True, exist_ok=True)
    removed = 0
    for p in dirpath.glob(pattern):
        if p.name not in wanted:
            p.unlink()
            removed += 1
    for name, target in wanted.items():
        relink(dirpath / name, target)
    return {"dir": str(dirpath), "linked": len(wanted), "removed": removed}


# ----------------------------------------------------------- the two selections

def _w_figs_wanted(root: Path) -> dict[str, Path]:
    """The pages that have a figure ALTO, raster only."""
    from .figures import page_refs
    return {f"{stem_for(ref, root)}.png": root / SCANS / f"{stem_for(ref, root)}.png"
            for ref in page_refs(root)}


def _w_ocr_wanted(root: Path) -> tuple[dict[str, Path], dict[str, Path]]:
    """The pages a human has been through, raster and ALTO, one dict per sweep.

    Membership is `gt/ocr/`, despite the name: once `lines predict` has run over the
    corpus every page has OCR, which would select nothing.
    """
    from .refs import parse_ref
    refs = []
    for p in page_files(root / "gt" / "ocr", ".xml", root):
        try:
            refs.append(ref_of(p.stem, root))
        except ValueError:      # matched the glob but is not a ref
            continue
    refs = sorted(set(refs), key=parse_ref)
    return (
        {f"{stem_for(r, root)}.png": root / SCANS / f"{stem_for(r, root)}.png" for r in refs},
        {f"{stem_for(r, root)}.xml": root / "gt" / "ocr" / f"{stem_for(r, root)}.xml" for r in refs},
    )


def build_w_figs(root: Path = Path(".")) -> dict:
    """`scans/w-figs/`: the raster of every page carrying a figure ALTO."""
    rep = rebuild(root / W_FIGS, _w_figs_wanted(root), f"{stem(root)}-*.png")
    return {"farm": "w-figs", **rep}


def build_w_ocr(root: Path = Path(".")) -> dict:
    """`scans/w-ocr/`: raster beside ALTO for every page a human has been through."""
    pngs, xmls = _w_ocr_wanted(root)
    a = rebuild(root / W_OCR, pngs, f"{stem(root)}-*.png")
    b = rebuild(root / W_OCR, xmls, f"{stem(root)}-*.xml")
    return {"farm": "w-ocr", "dir": a["dir"], "linked": a["linked"] + b["linked"],
            "removed": a["removed"] + b["removed"]}


def build(name: str, root: Path = Path("."), jobs: int | None = None,
          tick=None) -> dict:
    """Rebuild one farm by name.

    `jobs` and `tick` reach only the two raster builders; a link farm is too quick to
    need them. A farm whose `reads` are not all present is skipped with a row that says
    so.
    """
    farm = BY_NAME[name]
    missing = [d for d in farm.reads if not (root / d).is_dir()]
    if missing:
        return {"farm": name, "dir": farm.path, "linked": 0, "removed": 0,
                "skipped": f"no {missing[0]}/"}

    if name == "w-figs-blotted":
        from .zones import blot_all
        rep = blot_all(root, jobs, tick)
        return {"farm": name, "dir": rep["dir"], "linked": rep["total"],
                "removed": 0, "skipped": ""}
    if name == "fig-crops":
        from .figures import crop_all
        rep = crop_all(root=root, jobs=jobs, tick=tick)
        return {"farm": name, "dir": rep["dir"], "linked": rep["written"],
                "removed": 0, "skipped": ""}
    if name in _LEAF_KINDS:
        rep = rebuild(root / SCANS / name, _wanted_for(name, root) or {},
                      f"{stem(root)}-*.png")
        return {"farm": name, **{k: rep[k] for k in ("dir", "linked", "removed")},
                "skipped": ""}
    rep = build_w_figs(root) if name == "w-figs" else build_w_ocr(root)
    return {**rep, "skipped": ""}


# ------------------------------------------------------------------ the survey

def _wanted_for(name: str, root: Path) -> dict[str, Path] | None:
    """What this farm's directory *should* hold, or None where that is not knowable
    (`scans/`, and `train/`, which holds whatever its last assembly was asked for)."""
    if name == "w-figs-blotted":
        # Not `paths.all_scans`, which refuses when `scans/` is absent: the painted pages
        # are real files and can outlive it, and the survey must still describe them.
        return {p.name: p for p in page_files(root / SCANS, ".png", root)}
    if name == "w-figs":
        return _w_figs_wanted(root)
    if name == "w-ocr":
        pngs, xmls = _w_ocr_wanted(root)
        return {**pngs, **xmls}
    if name == "fig-crops":
        # One crop per declared `GraphicZone`. The value is the raster it is cut from.
        from .figures import crops_wanted
        return {name_: root / SCANS / f"{stem_for(ref, root)}.png"
                for name_, ref in crops_wanted(root).items()}
    if name in _LEAF_KINDS:
        from .zones import load_splits
        return {f"{stem_for(r, root)}.png": root / SCANS / f"{stem_for(r, root)}.png"
                for r, split in load_splits(root).items() if split == name}
    return None


def survey(root: Path = Path("."), tick: Callable | None = None) -> list[dict]:
    """One fixed-key record per farm — what `harness views check` prints.

    Tests directories itself, never through a guarded enumerator, since it must run
    where a farm is absent.

    `absent`: no directory. `stale`: membership disagrees with the criterion, or a link
    points nowhere. `?`: there is no criterion to compare with. `ok`: none of these. It
    does **not** mean up to date: no pixels or timestamps are read, which is what
    `verified` says.
    """
    rows = []
    for farm in ptrack(FARMS, tick):
        d = root / farm.path
        present = d.is_dir()
        wanted = _wanted_for(farm.name, root) if present else None
        entries = missing = extra = dangling = 0

        if present:
            have = {p.name for p in d.iterdir() if not p.is_dir()}
            entries = len(have)
            dangling = sum(1 for p in d.iterdir()
                           if p.is_symlink() and not p.exists())
            if wanted is not None:
                missing = len(set(wanted) - have)
                extra = len(have - set(wanted))

        if not present:
            state = "absent"
        elif wanted is None:
            state = "?"
        elif missing or extra or dangling:
            state = "stale"
        else:
            state = "ok"

        rows.append({"farm": farm.name, "kind": farm.kind, "path": farm.path,
                     "state": state, "entries": entries, "missing": missing,
                     "extra": extra, "dangling": dangling,
                     "verified": farm.verified if wanted is not None else "none",
                     "builder": farm.builder})
    return rows
