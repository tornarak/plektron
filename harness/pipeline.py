"""Where each page has got to, across every store at once.

The answer was piecemeal and each piece was honest about its own store and blind
to the rest: `ocr pages --show-store` reports the two OCR stores, `zones check`
the two zone stores, `views check` the derived trees, and nothing at all
joined `review/`'s two authored files or `tei/` to any of it. So "which pages
are ready to generate" and "which are half-way through the reading loop" were
questions with no command behind them, answerable only by listing four
directories and intersecting them by eye.

**The ladder is the pipeline, and it is a ladder rather than a set because each
rung's input is the one below it**:

    scanned    harness scans extract over pdfs/ — scans/
    zoned-mz   the segmenter ran                            — mz/zones/
    zoned-gt   a human has been through the zones           — gt/zones/
    ocr-mz     baselines + CATMuS ran                       — mz/ocr/
    proposed   a reading proposal exists                    — review/PP-NNN/
    decided    a human adjudicated it                       — review/PP-NNN/
    ocr-gt     `restore` wrote the adjudicated text         — gt/ocr/
    generated  the rules built the page's TEI               — tei/

A text under `readings_publish` may be generated from `llm/ocr/` with nobody having
decided it; such a page reads `ocr: llm`, and `zones` and `fig` say `llm` likewise under
their own rulings. The human rungs that ruling stands in for are not skips.

**`next` is the command the page waits on**, and `(editor)` after it where only a human's
act moves the page. It is read off the files alone, so it names the step and never says
the step will pass: a verdict that fails its gate still reads `leaf publish`.

**And one terminus off the side of it**, `zoned-exempt`: a leaf a human ruled a
plate, blank, cover, map or apparatus is *finished*, not pending. It holds no
zone file — `exempt => no zones`, the ruling is the record — and it will never
climb another rung, there being no text to recognize, propose or generate. It
read as `zoned-gt` until the stage existed, which put 115 leaves in the column a
reader scans for work still to do.

**`stage` is the furthest rung reached and is therefore a summary, so it ships
beside `skipped`** — the rungs below it that are *not* satisfied. A summary that
can hide the anomaly it is summarising is this project's standing failure shape,
and here the anomaly is real and attested: `2-030` reached `gt/ocr/` through the
eScriptorium route before the review loop existed, so it is `ocr-gt` with no
proposal and no decision, and for a long time nothing could see that. A page
whose `skipped` is non-empty took a route the pipeline no longer offers, which is
worth knowing before trusting anything downstream of it.

**A rung a route legitimately omits is not a skip**, and getting that wrong costs
the column its whole value. `zoned-mz` first counted against every exempt page,
which put 83 plates in the report and left the one page that really did reach
human zoning with no prediction behind it (`1-359`) indistinguishable among them
— 84 rows saying nothing where 1 said something.

**Nothing here reads a file's contents but the English.** Every other column is
the presence of a path, which is what makes the survey affordable over 832 pages —
and is also the reason it cannot answer "is this page's zoning any good": that is
`zones check`'s question and it costs a raster. This reports where a page is,
never how well. The English column (`english`) reads the page's TEI and its
translation file, because a unit is a digest of text and no path can say it.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from .layout import stem_for
from .paths import decisions_path, leaf_path, proposal_path, verdict_path
from .readings import built, fig_source, text_source, zone_source
from .refs import norm_ref

# In rung order, lowest first. The order is the module's whole content: `stage`
# is `max` over it and `skipped` is everything below the max that is absent, so
# both derive from this tuple and cannot disagree with each other.
STAGES = ("scanned", "zoned-mz", "zoned-gt", "ocr-mz",
          "proposed", "decided", "ocr-gt", "generated")

#: **Where a ruled leaf stops, and it is a terminus rather than a rung.** A plate
#: or a blank is finished the moment somebody rules it: there is no text to
#: recognize, nothing to propose, nothing to generate, and it will never climb
#: another step. Reported as `zoned-gt` it read as a page *waiting* for OCR, which
#: put 115 leaves in the same column as work that is genuinely pending — the
#: summary hiding the distinction it exists to draw.
#:
#: Not a member of `STAGES`, deliberately, because that tuple is the ladder and
#: `skipped` is "everything below the furthest rung that is absent". A rung no
#: text page can satisfy would be a skipped rung on all 717 of them, which is the
#: same defect one column over. `tally` lists it beside the ladder instead.
EXEMPT_STAGE = "zoned-exempt"

# What `zones` reports when a human ruled the page is not a text page at all: the
# **kind they ruled** — `plate`, `blank`, `cover`, `map`, `apparatus` — and not a
# flat `exempt`. It still satisfies the rungs below, since "this is a plate" is a
# judgement and not the absence of one; what it does *not* do is sit on `zoned-gt`
# as though waiting for OCR. `EXEMPT_STAGE` is where such a page is reported.
#
# Naming the kind here is most of what `--refs` is for. A worklist that said
# `exempt` 115 times could only be crossed off by opening each page; one that says
# `blank` and `map` is a list somebody can act on, which is the whole complaint the
# split vocabulary answers.


#: **The English, off the side of the ladder as `zoned-exempt` is**: a text that
#: keeps translations (the 1900 *Materials*) has a second track after
#: `generated`, and a page's place on it is a word. `""` where the text keeps
#: none, or the page holds nothing to translate. `unreadable` is a translation
#: file that is not JSON — an interrupted write — which `translation check`
#: reports as an error; here it is a state, since measurement never fails.
ENGLISH = ("none", "partial", "stale", "done", "unreadable")


def english(ref: str, root: Path) -> tuple[str, int, int]:
    """`(state, missing, stale)` for the page's English (`translation.progress`):
    `stale` wherever a unit's source changed under it, else `done` with nothing
    missing, `none` with nothing translated, `partial` between. **The one column
    here that reads a file's contents**, the page's TEI and its English: units
    are a digest of the text, which no path can say. 1.2 s over the *Materials*."""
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
EDITORS = {s: f"{s} (editor)" for s in ("leaf mark", "zones edit", "ocr review")}


def _next(ref: str, root: Path, row: dict, has: dict) -> str:
    """The first step this page's files do not show done; `""` where it is finished."""
    from . import leaves
    from .layout import figures_publish, readings_publish, zones_publish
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
    if row["decision"]:
        return "ocr restore"
    if not row["proposal"]:
        return "ocr queue"
    return "ocr publish" if readings_publish(root) else EDITORS["ocr review"]


def page_state(ref: str, root: Path = Path("."),
               splits: dict[str, str] | None = None) -> dict:
    """One page's row. `splits` is passed in by `survey` to read the lists once."""
    from .zones import MZDIR as ZONES_MZ
    from .zones import ZONEDIR as ZONES_GT
    from .zones import alto_for as zone_alto
    from .zones import is_exempt, load_splits, scan_for

    ref = norm_ref(ref)
    if splits is None:
        splits = load_splits(root)

    scan = scan_for(ref, root).exists()
    exempt = is_exempt(ref, root, splits)
    zones = (splits[ref] if exempt else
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
        # `gt` wins the report the way the view resolves it, but both are kept in
        # the ladder below: a page can hold a prediction and a human file at once,
        # and the rung is about what has *happened*, not about what is read.
        # `llm` is a page published unreviewed (`readings`), under the ruling.
        "ocr": ("gt" if ocr_gt else "llm" if ocr_llm else
                "mz" if ocr_mz else ""),
        # The rank of its figure boxes; `""` where no picture is recorded, which a
        # leaf nobody has looked at also reads (`next` tells them apart).
        "fig": fig_rank.lstrip("#") if (root / figs / stem).exists() else "",
        "proposal": proposal_path(ref, root).exists(),
        "decision": decisions_path(ref, root).exists(),
        # One TEI store: the page is the generator's join (`docs/decisions.md`,
        # "The TEI is a join"). There were two while a reader signed pages.
        "tei": (root / "tei" / stem).exists(),
        # Whether that page still says what its own files say (`readings.built`). A
        # page being there was read as finished, though its text had since changed or
        # been taken away.
        "built": built(ref, root),
    }
    reached = {
        "scanned": scan,
        # **An exempt page satisfies this rung without a prediction behind it.**
        # `zones predict` is not part of how a plate gets ruled a plate — a human
        # looks and says so — and counting the absence as a skipped rung buried
        # the column's real content: 83 of this corpus's first 84 `zoned-mz`
        # skips were exempt pages, and the one page that actually reached human
        # zoning with no prediction behind it (`1-359`) sat invisible among them.
        # A summary rung that fires on the ordinary case is the same defect as a
        # detector that fires on ordinary English.
        "zoned-mz": exempt or zone_alto(ref, root, ZONES_MZ).exists(),
        # `exempt` and not `zones == "gt"`, because `zones` now carries the kind:
        # asking the boolean keeps this rung independent of the vocabulary, where
        # a membership test against the kind list would have to grow with it.
        "zoned-gt": zones == "gt" or exempt,
        "ocr-mz": ocr_mz,
        "proposed": row["proposal"],
        "decided": row["decision"],
        "ocr-gt": ocr_gt,
        # **The top rung**, held only while the page is `current`. A single command
        # fills it for the whole corpus, which makes a page at `ocr-gt` here a to-do
        # rather than a finding.
        "generated": row["built"] == "current",
    }
    top = max((i for i, s in enumerate(STAGES) if reached[s]), default=-1)
    row["stage"] = STAGES[top] if top >= 0 else "absent"
    # Under a ruling the model's work stands where the human's rung would.
    waived = ({"zoned-gt"} if zones == "llm" else set()) | (
        {"decided", "ocr-gt"} if ocr_llm else set())
    if STAGES[top] == "ocr-mz" and zones == "mz":
        waived.add("zoned-gt")      # both machines run before anyone reviews a zone
    row["skipped"] = ",".join(s for s in STAGES[:top] if not reached[s] and s not in waived)
    row["next"] = "" if exempt else _next(ref, root, row, reached)
    # A ruled leaf leaves the ladder here. `skipped` is cleared with it: the rungs
    # above are not steps this page failed to take, they are steps that do not
    # apply to it, and a page reported as having skipped seven of them would read
    # as damaged rather than done.
    if exempt:
        row["stage"], row["skipped"] = EXEMPT_STAGE, ""
    row["english"], row["en_missing"], row["en_stale"] = (
        english(ref, root) if row["tei"] else ("", 0, 0))
    return row


def survey(refs: list[str], root: Path = Path("."),
           tick: Callable | None = None) -> list[dict]:
    """`page_state` over many refs, reading the split lists once."""
    from .parallel import ptrack
    from .zones import load_splits
    splits = load_splits(root)
    return [page_state(r, root, splits) for r in ptrack(refs, tick)]


def tally(rows: list[dict]) -> list[dict]:
    """How many pages sit at each rung, in ladder order — a shape of the corpus.

    Rungs with no pages are still listed. A stage that reads zero because nothing
    has reached it and one that reads zero because everything has passed it are
    different facts, and omitting the row makes them look the same.
    """
    counts = dict.fromkeys(("absent", *STAGES, EXEMPT_STAGE), 0)
    skipped = 0
    for r in rows:
        counts[r["stage"]] = counts.get(r["stage"], 0) + 1
        skipped += 1 if r["skipped"] else 0
    out = [{"stage": s, "pages": n} for s, n in counts.items()]
    out.append({"stage": "(any skipped rung)", "pages": skipped})
    # What the unfinished pages wait on: only the steps something waits on, since the
    # list of all of them is the module's and not the corpus's.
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
