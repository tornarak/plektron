"""Unreviewed text: what a page publishes on a model's reading, and what a human sees.

Under a text's `readings_publish` ruling (`layout.readings_publish`) a page need not
wait for a human. `ocr publish` lays its proposal into **`llm/ocr/`**, a store of its
own, and `tei generate` builds from there where `gt/ocr/` holds no page, at `#llm`.

**A third store and not a flag on `gt/ocr/`**, because every frequency table, training
split and attestation count names `gt/ocr/`. A reading in there would be cited as
ground truth by all of them; one in here can be cited by none.

**The human's share is `triage`**: every line the reader flagged, every line bearing
Tier-1 notation, and a random sample of the rest. Measured over *The Chukchee*'s 30,139
adjudicated lines (2026-12-26), the first two classes are 18% of lines and held 91% of
the corrections review made. The sample is what the other 82% are judged by, and
`estimate` is the stop: a text whose sample is worse than its ruling allows publishes
nothing more.
"""
from __future__ import annotations

import hashlib
import math
import unicodedata
from pathlib import Path

from . import keying
from .layout import figures_publish, readings_publish, stem_for, zones_publish
from .paths import all_refs, proposal_path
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

    **The rank comes back with the path**, so this is not the blended view the
    project deleted: no caller can hold the text without holding what it is worth.
    `gt/ocr/` wherever it holds the page; else `llm/ocr/`, under the ruling only.
    With neither, the `gt/` path, which does not exist and says so when opened.
    """
    root, name = Path(root), f"{stem_for(norm_ref(ref), root)}.xml"
    gt, llm = root / GT_STORE / name, root / LLM_STORE / name
    if not gt.exists() and readings_publish(root) and llm.exists():
        return llm, LLM_RANK
    return gt, GT_RANK


def text_refs(root: Path = Path(".")) -> list[str]:
    """Every page `text_source` finds text for, whichever store holds it."""
    refs = set(all_refs(root, GT_STORE))
    if readings_publish(root):
        refs |= set(all_refs(root, LLM_STORE))
    return sorted(refs)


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
    """`(store, rank)` of the figure boxes this page is built from: `zone_source`'s rule,
    under `figures_publish`. **A leaf in neither has no figure**, or nobody has looked;
    `leaves.unready` tells the two apart. A plate keeps its figures, so unlike zones no
    ruling on the leaf withdraws them."""
    root, name = Path(root), f"{stem_for(norm_ref(ref), root)}.xml"
    if (not (root / GT_FIGS / name).exists() and figures_publish(root)
            and (root / LLM_FIGS / name).exists()):
        return LLM_FIGS, LLM_RANK
    return GT_FIGS, GT_RANK


def built(ref: str, root: Path = Path(".")) -> str:
    """How the page in `tei/` stands to its own three files: `current`; `stale`, where
    its text, zones or figure boxes were written after it; `orphan`, where the text or
    the zones it was built from are gone; `""` where no page is built.

    Those three files only. A ruling moves pages too, any number of them, and which is
    not knowable without building: `tei generate --all` answers that, and rewrites only
    what moved."""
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
    h = hashlib.sha256(f"{stem_for(ref, root)}:{index}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def triage(ref: str, root: Path = Path(".")) -> dict[int, str]:
    """`{index: class}` for every line the page's proposal keys.

    `flagged` (the reader left a note, a class or a native form), `tier1` (bears
    inventory notation), `sample` (drawn), `plain` (published unseen). The
    detector behind `tier1` is a floor (`review.tier1_glyphs`), which is one more
    thing the sample is there to catch.
    """
    from .review import load_proposal, tier1_glyphs
    ruling = readings_publish(root)
    rate = ruling["sample"] if ruling else 0.0
    rules = keying.rules(root)
    out = {}
    for i, v in load_proposal(norm_ref(ref), root).items():
        text = v.get("text") or ""
        if v.get("note") or v.get("class") or v.get("native"):
            out[i] = "flagged"
        elif tier1_glyphs(text, rules):
            out[i] = "tier1"
        elif text.strip():
            out[i] = "sample" if draw(norm_ref(ref), i, root) < rate else "plain"
    return out


def queue(refs: list[str], root: Path = Path(".")) -> list[dict]:
    """The lines still owed a human, in `review.parse_issues`' shape."""
    from .review import load_decisions, load_proposal
    items = []
    for ref in map(norm_ref, refs):
        done, prop = load_decisions(ref, root), load_proposal(ref, root)
        for i, cls in sorted(triage(ref, root).items()):
            if cls == "plain" or i in done:
                continue
            why = cls
            if cls == "flagged" and prop[i].get("class"):
                why += f" ({prop[i]['class']})"
            items.append({"ref": ref, "index": i, "issue": why})
    return items


def _wilson(k: int, n: int) -> tuple[float, float]:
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
    within it, and `undecided` between. The third is a real answer: 40 clean lines are
    consistent with a 9% error rate, and a `pass` there would be a claim nothing
    supports."""
    lo, hi = _wilson(k, n)
    state = "stop" if lo > limit else "pass" if hi <= limit else "undecided"
    return {"state": state, "drawn": drawn, "ruled": n, "wrong": k,
            "low": round(lo, 4), "high": round(hi, 4), "max_error": limit}


def estimate(root: Path = Path("."), refs: list[str] | None = None) -> dict:
    """What the ruled-on sample says about the lines nobody reads (`judge`)."""
    from .review import load_decisions, load_proposal
    ruling = readings_publish(root)
    if not ruling:
        raise ValueError("this text carries no `readings_publish` ruling in "
                         "project.json, so nothing of it publishes unreviewed")
    if refs is None:
        from .paths import page_refs_under
        refs = [r for r in page_refs_under(root) if proposal_path(r, root).exists()]
    n = k = drawn = 0
    for ref in map(norm_ref, refs):
        dec, prop = load_decisions(ref, root), load_proposal(ref, root)
        for i, cls in triage(ref, root).items():
            if cls != "sample":
                continue
            drawn += 1
            if i in dec:
                n += 1
                k += (unicodedata.normalize("NFD", dec[i]["text"])
                      != unicodedata.normalize("NFD", prop[i]["text"]))
    return judge(k, n, drawn, ruling["max_error"])
