"""Unreviewed work: which store a page is built from, and what rank that gives it.

A page's text is `gt/ocr/`'s where a human has checked it and **`llm/ocr/`**'s, at `#llm`,
where it stands on a model's reading (`accept`). Zones and figure boxes have the same pair
of stores, under the text's `zones_publish`.

**A store of its own, never a flag on `gt/ocr/`**: every frequency table, training split
and attestation count names `gt/ocr/`, and would cite a reading in there as ground truth.

`draw` and `judge` are the random sample those two rulings are held to.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

from .layout import stem_for, zones_publish
from .paths import all_refs
from .refs import norm_ref

GT_STORE = "gt/ocr"
LLM_STORE = "llm/ocr"
GT_ZONES = "gt/zones"
LLM_ZONES = "llm/zones"
GT_FIGS = "gt/fig"
LLM_FIGS = "llm/fig"
GT_RANK = "#gt"
LLM_RANK = "#llm"
#: 95%, two-sided.
_Z = 1.96


def text_source(ref: str, root: Path = Path(".")) -> tuple[Path, str]:
    """`(path, rank)` of the text this page is built from.

    **The rank comes back with the path**, so no caller holds the text without what it is
    worth. `gt/ocr/` wherever it holds the page; else `llm/ocr/`.
    With neither, the `gt/` path, which does not exist.
    """
    root, name = Path(root), f"{stem_for(norm_ref(ref), root)}.xml"
    gt, llm = root / GT_STORE / name, root / LLM_STORE / name
    if not gt.exists() and llm.exists():
        return llm, LLM_RANK
    return gt, GT_RANK


def checked(ref: str, root: Path = Path(".")) -> frozenset[int] | None:
    """The lines of the page's text the editor answers for: None for all of them, where
    `gt/ocr/` holds the page; else those ruled on one at a time (`reading answer`)."""
    if text_source(ref, root)[1] == GT_RANK:
        return None
    from .review import load_decisions
    return frozenset(load_decisions(norm_ref(ref), root))


def text_refs(root: Path = Path(".")) -> list[str]:
    """Every page `text_source` finds text for, whichever store holds it."""
    return sorted({*all_refs(root, GT_STORE), *all_refs(root, LLM_STORE)})


def zone_source(ref: str, root: Path = Path(".")) -> tuple[str, str]:
    """`(store, rank)` of the zones this page is built from: `text_source`'s rule, for
    `gt/zones/` and `llm/zones/` under `zones_publish`. A leaf a human ruled out of the
    text is in neither, whatever file is left behind it."""
    root, name = Path(root), f"{stem_for(norm_ref(ref), root)}.xml"
    if (not (root / GT_ZONES / name).exists() and zones_publish(root)
            and (root / LLM_ZONES / name).exists()):
        from .zones import is_exempt
        if not is_exempt(ref, root):
            return LLM_ZONES, LLM_RANK
    return GT_ZONES, GT_RANK


def zone_refs(root: Path = Path(".")) -> list[str]:
    """Every page `zone_source` finds zones for, whichever store holds them."""
    refs = set(all_refs(root, GT_ZONES))
    if zones_publish(root):
        refs |= {r for r in all_refs(root, LLM_ZONES)
                 if zone_source(r, root)[0] == LLM_ZONES}
    return sorted(refs)


def fig_source(ref: str, root: Path = Path(".")) -> tuple[str, str]:
    """`(store, rank)` of the figure boxes this page is built from: the
    editor's, else those of an accepted reading (`leaves.accept`). **A leaf in neither has no
    figure**, or nobody has looked; `figures.none_refs` tells the two apart. A plate keeps its figures, so unlike zones no
    ruling on the leaf withdraws them."""
    root, name = Path(root), f"{stem_for(norm_ref(ref), root)}.xml"
    if not (root / GT_FIGS / name).exists() and (root / LLM_FIGS / name).exists():
        from .figures import none_refs
        if norm_ref(ref) not in none_refs(root):
            return LLM_FIGS, LLM_RANK
    return GT_FIGS, GT_RANK


def built(ref: str, root: Path = Path(".")) -> str:
    """How the page in `tei/` stands to its own three files: `current`; `stale`, where
    its text, zones or figure boxes were written after it; `orphan`, where the text or
    the zones it was built from are gone; `""` where no page is built.

    Those three files only. A ruling moves pages too, and which is not knowable without
    building: `tei generate --all` answers that, and rewrites only what moved."""
    root, name = Path(root), f"{stem_for(norm_ref(ref), root)}.xml"
    page = root / "tei" / name
    if not page.exists():
        return ""
    text, zones = text_source(ref, root)[0], root / zone_source(ref, root)[0] / name
    if not text.exists() or not zones.exists():
        return "orphan"
    figs = root / fig_source(ref, root)[0] / name
    since = page.stat().st_mtime_ns
    return "stale" if any(p.stat().st_mtime_ns > since
                          for p in (text, zones, figs) if p.exists()) else "current"


def draw(ref: str, index: int | str, root: Path) -> float:
    """This line's place in [0, 1), fixed by its name. A hash and not a random
    draw, so the sample is the same on every run and nobody can redraw it."""
    return drawn_at(f"{stem_for(ref, root)}:{index}")


def drawn_at(name: str) -> float:
    """A name's place in [0, 1), the same on every run."""
    return int.from_bytes(hashlib.sha256(name.encode()).digest()[:8], "big") / 2**64


def wilson(k: int, n: int) -> tuple[float, float]:
    """The 95% interval on a rate of `k` in `n`; all of [0, 1] for none."""
    if not n:
        return 0.0, 1.0
    p, z2 = k / n, _Z * _Z
    mid, half = p + z2 / (2 * n), _Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    # Exact at the ends, where the subtraction leaves a rounding residue.
    lo = 0.0 if k == 0 else (mid - half) / (1 + z2 / n)
    hi = 1.0 if k == n else (mid + half) / (1 + z2 / n)
    return lo, hi


def judge(k: int, n: int, drawn: int, limit: float) -> dict:
    """`k` wrong of `n` ruled on, against the ruling's `max_error`.

    `stop` where even the interval's low end is over it, `pass` where its high end is
    within it, and `undecided` between: 40 clean lines are consistent with a 9% error
    rate, so a clean sample is not by itself a `pass`."""
    lo, hi = wilson(k, n)
    state = "stop" if lo > limit else "pass" if hi <= limit else "undecided"
    return {"state": state, "drawn": drawn, "ruled": n, "wrong": k,
            "low": round(lo, 4), "high": round(hi, 4), "max_error": limit}
