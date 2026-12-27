"""Where each page has got to, across every store at once.

**The ladder is the pipeline**: each rung's input is the one below it.

    scanned    harness scans extract over pdfs/ — scans/
    zoned-mz   the segmenter ran                            — mz/zones/
    zoned-gt   a human has been through the zones           — gt/zones/
    ocr-mz     baselines + CATMuS ran                       — mz/ocr/
    proposed   a reading proposal exists                    — review/PP-NNN/
    decided    the editor has answered for a line of it     — review/PP-NNN/
    ocr-gt     its text has been checked whole              — gt/ocr/
    generated  the rules built the page's TEI               — tei/

A page is generated from `llm/ocr/` once its reading is accepted, with nobody having
decided it; such a page reads `ocr: llm`, and `zones` and `fig` say `llm` likewise under
their own rulings. The human rungs an accepted reading stands in for are not skips.

**`next` is the command the page waits on**, and `(editor)` after it where only a human's
act moves the page. It is read off the files alone, so it names the step and never says
the step will pass: a verdict that fails its gate still reads `leaf publish`.

**One terminus off the side of it**, `zoned-exempt`: a leaf a human ruled a plate, blank,
cover, map or apparatus is *finished*, not pending, and climbs no further rung.

**`stage` is the furthest rung reached, so it ships beside `skipped`**, the rungs below it
that are *not* satisfied: a page with ground truth and no proposal or decision came by a
route the pipeline does not offer, which is worth knowing before trusting it. A rung a
route legitimately omits must not count as a skip, or the real ones are lost among them.

**This reports where a page is, never how well**: "is this page's zoning any good" is
`zones check`'s question and costs a raster. The columns come of paths and their
timestamps; only `next`, which consults the leaf verdict, and `english` open a page's
files.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from .layout import stem_for
from .paths import decisions_path, leaf_path, proposal_path, verdict_path
from .readings import built, fig_source, text_source, zone_source
from .refs import norm_ref

# In rung order, lowest first: `stage` and `skipped` both derive from this order.
STAGES = ("scanned", "zoned-mz", "zoned-gt", "ocr-mz",
          "proposed", "decided", "ocr-gt", "generated")

#: Where a ruled leaf stops. Never a member of `STAGES`: a rung no text page can satisfy
#: would read as skipped on every one of them. The page's `zones` column names the kind
#: the human ruled (`plate`, `blank`, …), not a flat `exempt`.
EXEMPT_STAGE = "zoned-exempt"


#: The states of a page's English, a second track after `generated` for a text that keeps
#: translations (the 1900 *Materials*). `""` where the text keeps none, or the page holds
#: nothing to translate. `unreadable` is a translation file that is not JSON: an error to
#: `translation check`, a state here, since measurement never fails.
ENGLISH = ("none", "partial", "stale", "done", "unreadable")


def english(ref: str, root: Path) -> tuple[str, int, int]:
    """`(state, missing, stale)` for the page's English (`translation.progress`):
    `stale` wherever a unit's source changed under it, else `done` with nothing
    missing, `none` with nothing translated, `partial` between. Reads the page's TEI
    and its translation file, since a unit is a digest of the text."""
    from . import translation
    if not translation.has_store(root):
        return "", 0, 0
    try:
        p = translation.progress(root, ref)
    except json.JSONDecodeError:
        return "unreadable", 0, 0
    if not p["units"] and not p["stale"]:
        return "", 0, 0
    state = ("stale" if p["stale"] else "done" if not p["missing"]
             else "none" if not p["translated"] else "partial")
    return state, p["missing"], p["stale"]


#: The steps that are the editor's, as `next` names them. No session takes one for them.
EDITORS = {s: f"{s} (editor)" for s in ("leaf mark", "zones edit")}


def _next(ref: str, root: Path, row: dict, has: dict) -> str:
    """The first step this page's files do not show done; `""` where it is finished."""
    from . import leaves
    from .layout import figures_publish, zones_publish
    if not row["scan"]:
        return "scans extract"
    if row["built"] == "current":
        return ""
    if row["zones"] in ("", "mz") and row["fig"] != "gt":
        if not leaf_path(ref, root).exists():
            return "leaf queue"
        if leaves.unsettled(ref, root):
            return EDITORS["leaf mark"]
        if (figures_publish(root) and not row["fig"]
                and (leaves.load(ref, root) or {}).get("pictures")):
            return "leaf publish"
    if not has["ocr-mz"] and row["ocr"] not in ("gt", "llm"):
        return "ocr predict"
    if row["zones"] == "":
        return "zones predict"
    if row["zones"] == "mz":
        if not verdict_path(ref, root).exists():
            return "zones queue"
        return "zones publish" if zones_publish(root) else EDITORS["zones edit"]
    if row["ocr"] in ("gt", "llm"):
        return "tei generate"
    return "reading accept" if row["proposal"] else "reading queue"


def page_state(ref: str, root: Path = Path("."),
               splits: dict[str, str] | None = None,
               agents: dict[str, str] | None = None) -> dict:
    """One page's row. `splits` and `agents` are passed in by `survey` to read the lists
    once."""
    from .zones import MZDIR as ZONES_MZ
    from .zones import ZONEDIR as ZONES_GT
    from .zones import agents_kinds, is_exempt, load_splits, scan_for
    from .zones import alto_for as zone_alto

    ref = norm_ref(ref)
    if splits is None:
        splits = load_splits(root)
    if agents is None:
        agents = agents_kinds(root)

    scan = scan_for(ref, root).exists()
    exempt = is_exempt(ref, root, splits)
    # `plate?`: out of the text on agents' word alone.
    zones = (splits[ref] + ("?" if ref in agents else "") if exempt else
             "gt" if zone_alto(ref, root, ZONES_GT).exists() else
             "llm" if zone_source(ref, root)[1] == "#llm" else
             "mz" if zone_alto(ref, root, ZONES_MZ).exists() else "")
    stem = f"{stem_for(ref, root)}.xml"
    ocr_gt = (root / "gt" / "ocr" / stem).exists()
    ocr_mz = (root / "mz" / "ocr" / stem).exists()
    ocr_llm = text_source(ref, root)[1] == "#llm"
    figs, fig_rank = fig_source(ref, root)
    row = {
        "ref": ref,
        "scan": scan,
        "zones": zones,
        # The highest rank held; the ladder below keeps both, since a page can hold a
        # prediction and a human file at once. `llm` is a page whose reading was accepted
        # (`accept`) and nobody has checked whole.
        "ocr": ("gt" if ocr_gt else "llm" if ocr_llm else
                "mz" if ocr_mz else ""),
        # The rank of its figure boxes; `""` where no picture is recorded, which a
        # leaf nobody has looked at also reads (`next` tells them apart).
        "fig": fig_rank.lstrip("#") if (root / figs / stem).exists() else "",
        "proposal": proposal_path(ref, root).exists(),
        "decision": decisions_path(ref, root).exists(),
        "tei": (root / "tei" / stem).exists(),
        # Whether that page still says what its own files say (`readings.built`): a page
        # being there does not mean it is finished.
        "built": built(ref, root),
    }
    reached = {
        "scanned": scan,
        # An exempt page needs no prediction behind it: a human looks at a plate and says
        # so.
        "zoned-mz": exempt or zone_alto(ref, root, ZONES_MZ).exists(),
        "zoned-gt": zones == "gt" or exempt,
        "ocr-mz": ocr_mz,
        "proposed": row["proposal"],
        "decided": row["decision"],
        "ocr-gt": ocr_gt,
        # Held only while the page is `current`.
        "generated": row["built"] == "current",
    }
    top = max((i for i, s in enumerate(STAGES) if reached[s]), default=-1)
    row["stage"] = STAGES[top] if top >= 0 else "absent"
    # The model's work stands where the human's rung would.
    waived = ({"zoned-gt"} if zones == "llm" else set()) | (
        {"decided", "ocr-gt"} if ocr_llm else set())
    if STAGES[top] == "ocr-mz" and zones == "mz":
        waived.add("zoned-gt")      # both machines run before anyone reviews a zone
    row["skipped"] = ",".join(s for s in STAGES[:top] if not reached[s] and s not in waived)
    row["next"] = "" if exempt else _next(ref, root, row, reached)
    # A ruled leaf leaves the ladder here, and `skipped` is cleared with it: the other
    # rungs do not apply to it.
    if exempt:
        row["stage"], row["skipped"] = EXEMPT_STAGE, ""
    row["english"], row["en_missing"], row["en_stale"] = (
        english(ref, root) if row["tei"] else ("", 0, 0))
    return row


def survey(refs: list[str], root: Path = Path("."),
           tick: Callable | None = None) -> list[dict]:
    """`page_state` over many refs, reading the split lists once."""
    from .parallel import ptrack
    from .zones import agents_kinds, load_splits
    splits, agents = load_splits(root), agents_kinds(root)
    return [page_state(r, root, splits, agents) for r in ptrack(refs, tick)]


def tally(rows: list[dict]) -> list[dict]:
    """How many pages sit at each rung, in ladder order, then what the unfinished ones
    wait on. Rungs with no pages are still listed."""
    counts = dict.fromkeys(("absent", *STAGES, EXEMPT_STAGE), 0)
    skipped = 0
    for r in rows:
        counts[r["stage"]] = counts.get(r["stage"], 0) + 1
        skipped += 1 if r["skipped"] else 0
    out = [{"stage": s, "pages": n} for s, n in counts.items()]
    out.append({"stage": "(any skipped rung)", "pages": skipped})
    # Only the steps something waits on.
    waits: dict[str, int] = {}
    for r in rows:
        if r["next"]:
            waits[r["next"]] = waits.get(r["next"], 0) + 1
    out += [{"stage": f"next: {s}", "pages": n} for s, n in sorted(waits.items())]
    # The English track, where the text keeps one: pages by state, each listed
    # whether or not any page is in it, as the rungs are.
    if any(r["english"] for r in rows):
        out += [{"stage": f"english {s}", "pages": sum(1 for r in rows
                                                       if r["english"] == s)}
                for s in ENGLISH]
    return out
