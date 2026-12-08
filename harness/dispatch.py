"""Deal a batch of pages out to readers, one each, without naming one in a prompt.

**Two texts, and the split between them is the whole design.** `queue` prints the
prompt every reader gets, and it is the same 70-odd characters for every reader of
this book — no ref, no substitution, fixed across batches so next month's readers
share a cached prefix with tonight's. `claim` prints the page block: the ref, and
what the survey found about it. The reader runs `claim` itself, so what varies
between siblings arrives from a tool result rather than from the words they were
sent.

**Why, measured on the sibling pass over Moll.** Three readers dispatched with
`moll-043`/`044`/`045` in their prompts all opened COLD, at the same total to the
token — the totals matching because three refs of the same byte length cost the
same. A batch whose prompts were byte-identical shared. So the first user turn is
folded into the cached block, and **identity of turn 1 is what caches, not its
position or its size**: a per-page prompt costs every reader the entire shared
prefix, however small the varying part is. The consequence is general — anything
that differs between siblings must arrive from a tool call.

**Neither template is here.** Both live between markers in
`.claude/skills/rebuild-groundtruth/dispatch.md`, which owns the pass's reasoning;
this module only substitutes and refuses. A template copied into Python is a second
normative text that drifts from the first, and the drift is invisible because both
look authoritative. The prompt was assembled by hand twice in one session, and the
second time five clauses reached the agent that existed nowhere in the doc — the doc
then described a prompt nobody sent. Same fault as writing a glyph into a note
instead of citing its codepoint.

**The refusals are the survey made mechanical**, and they fire at `queue` time —
while the fix is still a command, rather than in front of an agent with no way to
act on it. `dispatch.md` tells a coordinator to check four stores before sending
anyone, and the one that matters is `gt/ocr/`: a page already in the ground-truth
store is not a restoration candidate, because every ALTO verb the agent runs then
hands it the keyed human text and its proposal stops being an independent reading.
A named range contains such a page sooner or later — `2-031`–`2-035` contained
`2-034` — and eyeballing four directories is exactly the check a tired coordinator
skips.

**A claim is never released.** A reader that dies holding one leaves its page unread
and its claim standing, which is the honest state rather than a silent retry:
`reconcile` names the ref and re-queueing it is a decision somebody makes.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .generate import GENDIR
from .layout import repo_root, stem_for
from .lines import ZOOM
from .marks import HandleTableError, MarksConfigError
from .refs import norm_ref

DOC = Path(".claude/skills/rebuild-groundtruth/dispatch.md")
# The page block, rendered by `claim` — everything true of one page in particular.
BEGIN, END = "<!-- prompt:begin -->", "<!-- prompt:end -->"
# The prompt itself, printed by `queue` and sent to every reader unedited.
CLAIM_BEGIN, CLAIM_END = "<!-- claim:begin -->", "<!-- claim:end -->"

# The batch, and the claims already taken off it. Both live beside the page
# directories they deal out, which is why `paths.page_dirs` exists: `review/` is now
# a tree with a child that is not a page.
QUEUE = Path("review/_queue.txt")
CLAIMS = Path("review/_claims")

# The figure clause is a whole sentence rather than a word, because the two cases
# say opposite things about what a `gaps` band means and an agent told the wrong one
# will either read artwork as a dropped line or discount a real one as artwork.
FIGURES_PRESENT = (
    "gt/fig/{stem}.xml exists, so the figures are masked out of the "
    "detector and a band it reports is meaningful rather than artwork. **You "
    "will see them on the page image as grey blocks reading BLOTTED FIGURE / DO "
    "NOT TRANSCRIBE**, and the vertical jump between the line indices either "
    "side of one is that figure, not a dropped line: it is already adjudicated "
    "in the figure track and is nobody's to key. Do not spend an image on it.")
FIGURES_ABSENT = (
    "gt/fig/{stem}.xml does NOT exist, which in this store means a human "
    "went through the page and found no figure on it — absence of the file is "
    "how the figure track records that. So nothing is being masked and **every "
    "band it reports is a genuine dropped-line candidate**, not something to "
    "discount as a photograph.")


class Unready(ValueError):
    """The page is not a dispatch candidate, and the message says what to do.

    `ValueError` for `entities.Malformed`'s reason — `cli.main` nets four
    concrete types and no project class. This one escaped `agents sync`, which
    has no handler at all, and both `claim` verbs.
    """


def template(root: Path = Path("."), markers: tuple[str, str] = (BEGIN, END),
             doc_path: Path = DOC) -> str:
    """One delimited block from a track's `dispatch.md`, dedented, markers stripped.

    **A marker counts only on a line of its own.** The doc explains its own
    delimiters, so a substring search finds the sentence describing a template
    before the template — which, the first time a second marker pair was added,
    printed that paragraph to a coordinator as though it were instructions.
    """
    begin, end = markers
    doc = root / doc_path
    if not doc.exists():
        raise Unready(f"{doc_path} is missing; it is the prompt's only source")
    lines = doc.read_text(encoding="utf-8").splitlines()
    try:
        i = lines.index(begin)
        j = lines.index(end, i)
    except ValueError:
        raise Unready(
            f"{doc_path} has no {begin} / {end} pair on lines of their own; the "
            "template is delimited by them and cannot be located by heading "
            "alone") from None
    body = "\n".join(lines[i + 1:j])
    return "\n".join(ln[4:] if ln.startswith("    ") else ln
                     for ln in body.strip("\n").splitlines()).strip("\n")


def _kind(ref: str, root: Path) -> str:
    """What the leaf was ruled, for a refusal that names it.

    The refusal used to say "marked exempt", which told a reader the page was out
    of the tracks and nothing about why — so the remedy ("substitute another page")
    read the same for a plate, a blank verso and a leaf ruled by mistake. Naming
    the kind costs one read of the lists at the moment a dispatch is already being
    refused, which is not a hot path.
    """
    from .zones import load_splits
    return load_splits(root).get(norm_ref(ref), "not a text page")


def survey(ref: str, root: Path = Path(".")) -> dict:
    """What the four stores hold for this page — the check `dispatch.md` describes."""
    from .lines import alto_for_lines, page_lines, zoom_capacity
    from .zones import is_exempt
    ref = norm_ref(ref)
    out = {
        "ref": ref,
        "zones": (root / "gt/zones" / f"{stem_for(ref, root)}.xml").exists(),
        # A human ruled this "not a text page" — a plate, map, foldout or blank.
        # Distinct from "keyed and holds nothing", which is the distinction the
        # zone store exists to keep, and the reason a dispatch can trust it.
        #
        # **Through `is_exempt`, never by reading the list.** This tested for the
        # page's filename inside `_exempt.lst` and so failed *open*: rename the
        # file and the refusal below silently stops refusing, which sends readers
        # at plates with nothing raising. See `zones.is_exempt`.
        "exempt": is_exempt(ref, root),
        "figures": (root / "gt/fig" / f"{stem_for(ref, root)}.xml").exists(),
        "gt": (root / "gt/ocr" / f"{stem_for(ref, root)}.xml").exists(),
        "mz": (root / "mz/ocr" / f"{stem_for(ref, root)}.xml").exists(),
        "lines": 0,
        "blocks": 0,
    }
    if out["mz"]:
        alto = alto_for_lines(ref, root, "mz/ocr")
        recs = page_lines(alto, root)
        out["lines"] = len(recs)
        out["blocks"] = len({r["block_id"] for r in recs if r.get("block_id")})
        # **The zoom geometry belongs here, before the first image, not on the
        # call that renders one.** `ocr zoom` has printed this table since the
        # step was restricted, and printing it there is too late: by the time a
        # reader sees what a crop covers it has already chosen a line, a
        # magnification and a span, and the numbers arrive as a comment on a
        # decision rather than an input to one. Three readers in the 1-045..047
        # batch read the table on every call and went on re-aiming — one walked a
        # word across three 4x crops, having escalated before asking whether the
        # word would fit in a strip at that step.
        #
        # Measured off this page's own lines, so it is this page's arithmetic and
        # not a rule of thumb: a reader that knows a 4x crop shows a fifth of a
        # line knows, before it starts, that a whole word wants 2x.
        out["zoom"] = zoom_capacity([r["width"] for r in recs],
                                    [r["height"] for r in recs])
    return out


def _zoom_lines(s: dict) -> str:
    """What a crop of the page shows, as sentences (`survey`'s `zoom`)."""
    # Rendered as sentences, not as the table `ocr zoom` prints. The reader is
    # being handed this before it has a doubt to spend it on, so what it has to
    # carry is the consequence — "a whole line is N strips" — rather than a row of
    # figures it would have to do arithmetic on later, at the moment it is least
    # inclined to.
    return "\n".join(
        f"  - at {c['zoom']}x one crop shows ~{c['covers_pct']}% of a line "
        f"however you aim it, {c['points_per_sheet']} fit one sheet, and a whole "
        f"line is {c['full_strips']} strips — "
        + ("so a whole word fits; this is the step to look at."
           if c["zoom"] == ZOOM else
           "so a long word does NOT fit and comes back in pieces. One mark only.")
        for c in s.get("zoom") or [])


def _nearby_lines(r: str, root: Path) -> str:
    """The forms keyed on the pages before `r`, as handle lines for a prompt."""
    # Braces in the *substituted* value are safe: `format` does not rescan what it
    # interpolates, so a handle renders as `{ke'let}` and reaches the reader as the
    # thing it would actually type.
    #
    # **A reference aid may not refuse a dispatch.** Every other refusal in this
    # function is a statement that the page is not readable yet and names the command
    # that fixes it; "the lexicon could not be consulted" is neither. So the two ways
    # of having nothing to show are caught and rendered — and rendered *differently*,
    # because "the neighbourhood holds no keyable form" and "this could not be
    # computed" are different claims and only one of them is about the book.
    from .lookup import nearby as _nearby
    try:
        rows = _nearby(r, root)
        lines, seen = [], set()
        for w in rows:
            if w["ambiguous"]:
                # Both spellings on one line, so the pair reads as one finding: two
                # rows would look like two words, which is the misreading the whole
                # decision to show a contested form is meant to prevent.
                if w["bucket"] in seen:
                    continue
                seen.add(w["bucket"])
                both = [x for x in rows if x["bucket"] == w["bucket"]]
                lines.append(
                    "  - " + " / ".join(f"{x['form']} ({x['count']})" for x in both)
                    + " — set more than one way nearby, so NO handle and nothing"
                      " here settles it. Key what your page sets.")
            else:
                lines.append(f"  - {{{w['key']}}} -> {w['form']}  "
                             f"({w['count']} on {w['pages']} pp)")
        near = "\n".join(lines) or \
            "  - (none: no page in the preceding span holds a native form)"
    except (MarksConfigError, HandleTableError, OSError) as e:
        near = f"  - (unavailable, so infer nothing from its silence: {e})"
    return near


def _refuse_unreadable(s: dict, r: str, root: Path,
                       remedy: str | None = None) -> None:
    """`Unready` for a page no reader can be sent at, naming the remedy:
    shared by both reading tracks, since a reading needs the same stores
    whichever pass makes it. `remedy` replaces the no-`mz/ocr/` advice for a
    text whose `mz/ocr/` is not a prediction."""
    if not s["zones"]:
        raise Unready(
            f"{r}: no gt/zones/{stem_for(r, root)}.xml — not a keyed text page, so there "
            "is nothing for `ocr predict` to have segmented. No zones, no dispatch.")
    if s["exempt"]:
        raise Unready(
            f"{r}: ruled `{_kind(r, root)}` in gt/zones/ — a human looked at this "
            "leaf and recorded that it is not a text page. There is nothing to "
            "read, and the ruling is a statement rather than an absence, so this "
            "is a refusal and not a warning.")
    if s["gt"]:
        raise Unready(
            f"{r}: gt/ocr/{stem_for(r, root)}.xml already exists, so this is a *revision*, "
            "not a restoration. A reader sent at it reads the keyed human text "
            "through every ALTO verb, and its proposal stops being an independent "
            "witness. Substitute a page with zones and no gt, and say in the "
            "report that you did and why.")
    if not s["mz"]:
        raise Unready(
            f"{r}: nothing in mz/ocr/ — an agent sent at it has no line indices to "
            f"key against and will stall or invent a numbering. "
            + (remedy or f"Run `uv run harness ocr predict {r}` first, in the "
               "parent: it wants the GPU, and several agents racing for it is "
               "slower than one loop."))
    # **A file is not a prediction.** `ocr predict` writes the ALTO whether or not
    # the segmenter found a baseline, so a page it failed on passes the test above
    # holding zones and no lines — `2-100` did, and its reader claimed it, found
    # an empty index and stopped, which is the right act paid for by an agent.
    # Counted through `page_lines`, so lines a human adopted in `gt/lines/` count.
    if not s["lines"]:
        raise Unready(
            f"{r}: mz/ocr/{stem_for(r, root)}.xml holds no lines — the segmenter found no "
            "baseline on this page, so a reader has nothing to key against. "
            f"Re-predicting gives the same answer; draw them in `uv run harness "
            f"ocr edit {r}`, which is a human's act, then queue it.")


def build(ref: str, root: Path = Path("."), note: str | None = None) -> dict:
    """The prompt for one page, or `Unready` naming the command that fixes it.

    Refuses rather than warns, and each refusal names its remedy. A prompt is a
    thing somebody is about to spend an agent on; "probably fine" is not a state it
    should be possible to dispatch from.
    """
    s = survey(ref, root)
    r = s["ref"]
    _refuse_unreadable(s, r, root)
    figs = (FIGURES_PRESENT if s["figures"] else FIGURES_ABSENT).format(stem=stem_for(r, root))
    zoom = _zoom_lines(s)
    near = _nearby_lines(r, root)
    text = template(repo_root()).format(
        ref=r, lines=s["lines"], zones=s["blocks"], zoom=zoom, nearby=near,
        figures=figs, note=f" {note.strip()}" if note else "")
    left = sorted(set(re.findall(r"\{(\w+)\}", template(repo_root()))))
    return {**s, "page_block": text, "placeholders": " ".join(left)}


# ---------------------------------------------------------------------------
# The 1900 *Materials*' reading track: the same queue and claim, the same
# refusals, a different contract. Its `mz/ocr/` is the master copy's text layer
# (`ocr import`), not a prediction, and its reader sets that copy beside a second
# one (`ocr witness`), so the page block says what both copies hold and not what
# a segmenter found.

MATERIALS_DOC = Path(".claude/skills/read-materials-page/dispatch.md")
MATERIALS_AGENT = Path(".claude/agents/materials-reader.md")


def materials_build(ref: str, root: Path = Path("."), note: str | None = None) -> dict:
    """The page block for a *Materials* reader, or `Unready` naming the remedy."""
    s = survey(ref, root)
    r = s["ref"]
    _refuse_unreadable(s, r, root, remedy=(
        f"Run `uv run harness ocr import {r}` first: the master copy's text layer "
        "is this text's `mz/ocr/`."))
    text = template(repo_root(), doc_path=MATERIALS_DOC).format(
        ref=r, stem=stem_for(r, root), lines=s["lines"], zoom=_zoom_lines(s),
        nearby=_nearby_lines(r, root), note=f" {note.strip()}" if note else "")
    return {**s, "page_block": text}


# ---------------------------------------------------------------------------
# The collation track. Same queue, same claim, a different pass at the other end.
#
# **What is not shared is the refusal set, and that is the whole of the design.**
# Reading refuses a page that already has ground truth because a reader sent at one
# stops being an independent witness; collation refuses a page that already has TEI
# for a plainer reason — it would overwrite committed work. The two passes also
# disagree about the *seam*: reading has no cross-page state at all, and collation
# has one fact that legitimately crosses, which is why an uncollated predecessor is
# pointedly NOT a refusal here. It used to be an implicit one, because the pass ran
# serially and `tei seam` refuses without a predecessor; moving the seam to the
# coordinator is what lets a batch be dispatched in any order.

COLLATE_DOC = Path(".claude/skills/transcribe-page/dispatch.md")
COLLATE_QUEUE = Path("tei/_queue.txt")
COLLATE_CLAIMS = Path("tei/_claims")
COLLATE_AGENT = Path(".claude/agents/collator.md")


def collate_survey(ref: str, root: Path = Path(".")) -> dict:
    """What the stores hold for a page about to be collated.

    Presence only, like `pipeline.page_state` and for the same reason: this runs over
    a whole batch before any of it is dispatched, and reading files to decide whether
    to dispatch is how a queue call comes to cost what a page does.
    """
    from .zones import is_exempt
    ref = norm_ref(ref)
    stem = stem_for(ref, root)
    return {
        "ref": ref,
        # `survey`'s rule, and for its reason: asked of the split, never of the
        # list's contents, so a renamed list cannot turn the refusal below off.
        "exempt": is_exempt(ref, root),
        # **`gt/` by name, never the view.** This used to read `ocr/` and take
        # either store, on the reasoning that a machine draft is workable and
        # ground truth merely better. That was true while collation could run ahead
        # of the reading loop, and it is what the whole `catmus_draft` tautology
        # hazard existed to defend against — a draft whose rank the pass could not
        # see. The pass now reviews a generated page built from adjudicated text, so
        # the ambiguity has nothing left to protect and the gate deletes it instead.
        "gt": (root / "gt/ocr" / f"{stem}.xml").exists(),
        "zones": (root / "gt/zones" / f"{stem}.xml").exists(),
        # The generated baseline the collator reviews. `queue` builds it for any
        # page lacking one, so this is a state to repair rather than a refusal.
        "baseline": (root / GENDIR / f"{stem}.xml").exists(),
        "tei": (root / "tei" / f"{stem}.xml").exists(),
    }


def collate_build(ref: str, root: Path = Path("."), note: str | None = None) -> dict:
    """The page block for one collation, or `Unready` naming the remedy."""
    s = collate_survey(ref, root)
    r = s["ref"]
    if s["exempt"]:
        raise Unready(
            f"{r}: ruled `{_kind(r, root)}` in gt/zones/ — a human looked at this "
            "leaf and recorded that it is not a text page. There is no prose to "
            "collate, and the ruling is a statement rather than an absence.")
    if s["tei"]:
        raise Unready(
            f"{r}: tei/{stem_for(r, root)}.xml already exists. Collating it again overwrites "
            "committed work, and the pass's own self-check — re-read your output "
            "once against the image — would read the *previous* run's file as though "
            "it were this one's. Revising a collated page is a decision somebody "
            "makes, not something a batch does on its way past.")
    if not s["gt"]:
        raise Unready(
            f"{r}: nothing at gt/ocr/{stem_for(r, root)}.xml. **Collation runs after the "
            "reading loop, not beside it** — the pass reviews a page built from "
            "adjudicated text, and a machine draft would put a reviewer in front of "
            "prose at ~91% and an inventory at 0% with nothing on the page saying "
            f"so. Restore it first: `/rebuild-groundtruth {r}`.")
    if not s["zones"]:
        raise Unready(
            f"{r}: nothing at gt/zones/{stem_for(r, root)}.xml. The paragraph boundaries "
            "*are* the keyed zone labels, and a prediction is not a human's "
            f"assertion. Key the page: `uv run harness zones edit {r}`.")
    text = template(repo_root(), (BEGIN, END), COLLATE_DOC).format(
        ref=r,
        note=f" {note.strip()}" if note else "")
    left = sorted(set(re.findall(r"\{(\w+)\}",
                                 template(repo_root(), (BEGIN, END), COLLATE_DOC))))
    return {**s, "page_block": text, "placeholders": " ".join(left)}


def collate_prepare(ref: str, root: Path = Path(".")) -> None:
    """Build the baseline for a page that has none, at queue time.

    Generation is deterministic, reads no model and wants no GPU, so requiring the
    coordinator to run it as a separate step would only create a way to forget it —
    and a batch queued without baselines fails one page at a time, in front of
    agents that cannot fix it. Existing baselines are left exactly as they are:
    `generate` refuses to replace one without `--force`, which is what protects a
    review already in progress.
    """
    from .generate import Unready as GenUnready
    from .generate import generate
    try:
        generate(ref, root)
    except GenUnready:
        # The survey refuses this page in a moment, with the verb that fixes it.
        # Raising here would report the same fault in the generator's words instead
        # of the dispatcher's, and one of the two has to be the one that speaks.
        pass


def collate_open(ref: str, root: Path = Path(".")) -> dict:
    """Put the working copy at `tei/`, so the collator opens a file rather than making one.

    **The copy is the harness's and not the agent's.** A collator's Bash surface is
    an allowlist with no `cp` in it, deliberately — a copy it could perform is a
    copy it could perform in the wrong direction, back over the baseline that is the
    other half of `tei diff`. Doing it here also means the review starts from the
    generated bytes exactly, which is what makes that diff a record of judgement
    rather than of transcription.

    Never overwrites: `collate_build` has already refused a page whose `tei/` file
    exists, so arriving here with one present would mean the two disagreed.
    """
    from .generate import gen_path
    src, dst = gen_path(ref, root), _tei_page(ref, root)
    if not src.exists() or dst.exists():
        return {"working_file": ""}
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    return {"working_file": str(dst)}


def collate_untouched(ref: str, root: Path = Path(".")) -> bool:
    """Whether the page is still byte-identical to the baseline `claim` copied.

    The deliverable existing stopped meaning the agent came back the moment `claim`
    began creating it. Byte equality is the honest test and a cheap one: a collator
    that read the page and changed nothing is not a case the corpus has — every page
    arrives with at least a lang-less wrap, an unresolved zone, or a missing
    `opens:` to clear.
    """
    from .generate import gen_path
    src, dst = gen_path(ref, root), _tei_page(ref, root)
    return (src.exists() and dst.exists()
            and src.read_bytes() == dst.read_bytes())


# ---------------------------------------------------------------------------
# The zoning track: an agent reviews the rule's zones (`zones propose`) and writes
# a verdict, `review/PP-NNN/zones.json`, against them (`harness/zones_review.py`).
#
# **Its refusals are about rank.** A page keyed in `gt/zones/` is a human's, and an
# agent's opinion of the rule's file there would be a review of a file nobody will
# open again; a fresh verdict is a page already reviewed against these bytes.

ZONE_DOC = Path(".claude/skills/review-zones/dispatch.md")
ZONE_QUEUE = Path("review/_zones_queue.txt")
ZONE_CLAIMS = Path("review/_zones_claims")
ZONE_AGENT = Path(".claude/agents/zones-reviewer.md")


def zoning_build(ref: str, root: Path = Path("."), note: str | None = None) -> dict:
    """The page block for one zone review, or `Unready` naming the remedy."""
    from . import zones as zmod
    from . import zones_review as zr
    r = norm_ref(ref)
    if zmod.is_exempt(r, root):
        raise Unready(
            f"{r}: ruled `{_kind(r, root)}` in gt/zones/ — not a text page, so it "
            "holds no zones in either store and there is nothing to review.")
    if zmod.has_zones(r, root, zmod.ZONEDIR):
        raise Unready(
            f"{r}: gt/zones/{stem_for(r, root)}.xml exists — a human has keyed this "
            "page, and the rule's file under it is nobody's to review any more.")
    try:
        base = zr.baseline(r, root)
    except zr.Missing as e:
        raise Unready(str(e)) from None
    if base["flags"] is None:
        raise Unready(
            f"{r}: {base['file']} predates the review flags (rule version "
            f"{base['version'] or 'unrecorded'}). `harness zones propose {r} "
            "--commit --force` rewrites it.")
    if zr.fresh(r, root):
        raise Unready(
            f"{r}: review/{r}/zones.json already holds a verdict against this "
            "file. Delete it to review the page again.")
    text = template(repo_root(), doc_path=ZONE_DOC).format(
        ref=r, flags=base["flags"] or "none", bands=len(base["bands"]),
        unbanded=len(base["unbanded"]), note=f" {note.strip()}" if note else "")
    return {"ref": r, "flags": base["flags"], "bands": len(base["bands"]),
            "page_block": text}


def _verdict(ref: str, root: Path) -> Path:
    from .paths import verdict_path
    return verdict_path(ref, root)


AGENT = Path(".claude/agents/groundtruth-reader.md")
TRANSCLUDE = re.compile(
    r"^<!-- transclude: (?P<src>\S+) -->$.*?^<!-- /transclude -->$",
    re.MULTILINE | re.DOTALL)


def sync_transcludes(root: Path = Path("."), agent: Path = AGENT,
                     commit: bool = True) -> dict:
    """Refill the agent's transcluded blocks from the files they name.

    **The reader's whole contract has to be in its system prompt, and
    `keying_spec.md` has to stay one file.** Those pull opposite ways. The spec
    binds the collation pass and the human keying track as well, so it cannot
    move into an agent definition; but a `Read` of it costs ~5k tokens per
    reader per page, behind the turn that varies, where nothing can share it.

    So it is copied in, and the copy is mechanical: this rewrites each marked
    block from its source on every `queue`, and `test_transclusion.py` fails if
    the checked-in file and its source disagree. Two copies with a gate between
    them is what this repo already does for `VERBS.md` and the CLI tree — what it
    forbids is two copies with a *comment* between them.

    Returns the sources that changed, so `queue` can say so: the agent file is
    tracked, and a changed block is a commit somebody makes.

    `commit=False` computes the same answer and writes nothing, which is what
    `agents sync` reports on. `queue` keeps the write, because a batch dispatched
    from a stale contract is the failure the gate exists to prevent and there is
    nobody to ask at that point.
    """
    p = root / agent
    if not p.exists():
        # **Reported, not raised, and the flag is why.** A track whose agent file is
        # absent has no contract at all, which is worse than a stale one — but this
        # runs over every track from `agents sync`, where a checkout part-way through
        # adding a pass is an ordinary state and an exception would make the whole
        # report unavailable. `queue` is where it becomes a refusal, because that is
        # the call about to spend agents on it.
        return {"agent": str(agent), "updated": [], "exists": False}
    text = p.read_text(encoding="utf-8")
    updated = []

    def swap(m: re.Match) -> str:
        src = m.group("src")
        f = root / src
        if not f.exists():
            raise Unready(
                f"{agent} transcludes {src}, which does not exist. The block is "
                "a copy under a gate, so a missing source is a contract with a "
                "hole in it rather than a stale copy to leave alone.")
        body = f.read_text(encoding="utf-8").strip("\n")
        if body != m.group(0).split("\n", 1)[1].rsplit("\n", 1)[0].strip("\n"):
            updated.append(src)
        return (f"<!-- transclude: {src} -->\n{body}\n<!-- /transclude -->")

    new = TRANSCLUDE.sub(swap, text)
    if new != text and commit:
        p.write_text(new, encoding="utf-8")
    return {"agent": str(agent), "updated": updated, "exists": True}


def sync_all(root: Path = Path("."), commit: bool = True) -> list[dict]:
    """Every dispatched pass's agent, in track order.

    `queue` re-syncs only its own track's agent — a batch is dispatched from one
    contract and rewriting the other one on its way past would put an unrelated
    tracked file in the commit. `agents sync` is the report over both, which is the
    form the question actually takes: *is any contract stale*, not *is this one*.

    **Tracks only, and a skill is deliberately not one.** Transclusion buys a
    byte-identical prompt prefix across a swarm of parallel agents, which is what
    makes turn 1 cacheable — the reason stated at the top of this module. A skill is
    read once, in one session, by a model that can open a file: it is instructed to
    read `keying_spec.md` and there is nothing to keep in step. Copying the
    machinery there would inline 400 lines into a document nobody caches, and buy a
    staleness check for a copy that need not exist.
    """
    return [sync_transcludes(root, t.agent, commit) for t in TRACKS.values()]


@dataclass(frozen=True)
class Track:
    """One dispatched pass: where its queue lives, and what it deals out.

    The queue, the `O_CREAT|O_EXCL` claim and `reconcile` are the same machinery for
    reading and for collating — what differs is four paths, the per-page block, and
    what counts as having come back with something. Holding those in a value rather
    than in module constants is what let the second pass exist without a second copy
    of the locking, which is the part it would be worst to have two of.

    `deliverable` is the file `reconcile` looks for. It is the pass's whole output
    contract in one path: a proposal for reading, a page file for collation, and in
    both cases the thing whose absence means the agent did not come back.
    """
    name: str
    doc: Path
    agent: Path
    queue: Path
    claims: Path
    build: Callable[[str, Path, str | None], dict]
    deliverable: Callable[[str, Path], Path]
    # `reconcile`'s two words, per track rather than derived, because they are read
    # by a human against a report they already know the shape of. Deriving them from
    # `name` would have renamed the reading pass's states as a side effect of the
    # collation pass existing, which is a gratuitous break of a documented surface.
    done: str
    missing: str
    # **Three optional hooks, and only collation uses any of them.** Reading deals
    # out a raster, which needs no preparing; collation deals out a *file*, which
    # has to exist and has to be put where the agent may write it.
    #
    #   on_queue   per ref, before the survey: build what the batch needs.
    #   on_claim   after the page block is rendered: put the working copy in place.
    #              Here rather than in the agent because the collator has no `cp`
    #              and must not have one — its Bash surface is an allowlist, and a
    #              copy it performed itself would be a copy it could perform in the
    #              wrong direction.
    #   untouched  reconcile's fourth state. Once `claim` writes the deliverable,
    #              its mere existence stops meaning the agent came back — a
    #              collator that died would leave an unedited copy that reads as a
    #              finished page, which is precisely the silence `reconcile` exists
    #              to break.
    on_queue: Callable[[str, Path], None] | None = None
    on_claim: Callable[[str, Path], dict] | None = None
    untouched: Callable[[str, Path], bool] | None = None
    unedited: str = "CLAIMED, unedited"


def _proposal(ref: str, root: Path) -> Path:
    from .paths import proposal_path
    return proposal_path(ref, root)


def _tei_page(ref: str, root: Path) -> Path:
    from .seam import tei_path
    return tei_path(ref, root)


READING = Track("reading", DOC, AGENT, QUEUE, CLAIMS, build, _proposal,
                done="keyed", missing="CLAIMED, no proposal")
COLLATION = Track("collation", COLLATE_DOC, COLLATE_AGENT, COLLATE_QUEUE,
                  COLLATE_CLAIMS, collate_build, _tei_page,
                  done="collated", missing="CLAIMED, no TEI",
                  on_queue=collate_prepare, on_claim=collate_open,
                  untouched=collate_untouched)
# No hooks: `claim` writes nothing, so the verdict's presence means the agent came
# back. Whether what it came back with is sound is `zones verdict`'s question.
ZONING = Track("zoning", ZONE_DOC, ZONE_AGENT, ZONE_QUEUE, ZONE_CLAIMS,
               zoning_build, _verdict, done="reviewed", missing="CLAIMED, no verdict")
MATERIALS_READING = Track("materials-reading", MATERIALS_DOC, MATERIALS_AGENT, QUEUE,
                          CLAIMS, materials_build, _proposal,
                          done="keyed", missing="CLAIMED, no proposal")
TRACKS = {t.name: t for t in (READING, COLLATION, ZONING, MATERIALS_READING)}
#: The reading track for each reader a text may name (`layout.READERS`).
READING_TRACKS = {"groundtruth-reader": READING, "materials-reader": MATERIALS_READING}


def reading_track(root: Path = Path(".")) -> Track:
    """The reading pass the text at `root` dispatches: its manifest's `reader`.

    One queue path serves both, because a queue lives under its text's own
    `review/`; what the text decides is the contract and the page block."""
    from .layout import reader
    return READING_TRACKS[reader(root)]


def queue_path(root: Path = Path("."), track: Track = READING) -> Path:
    return root / track.queue


def claims_dir(root: Path = Path("."), track: Track = READING) -> Path:
    return root / track.claims


def queue_refs(refs: list[str], root: Path = Path("."),
               note: str | None = None, track: Track = READING) -> dict:
    """Validate a batch, write it to the queue, and return the one fixed prompt.

    Every page is checked before any is queued, and the page block is rendered and
    thrown away — a page whose survey raises fails here, where the fix is a command,
    rather than in front of a reader that cannot act on it.

    **A ref named twice is one page and two readers**, which is not a valid batch:
    they overwrite each other's proposal and the run comes back a page short with
    nothing able to say which page went missing. The refs go on the queue in the
    order they were named.
    """
    seen, ordered = set(), []
    for ref in refs:
        r = norm_ref(ref)
        if r in seen:
            raise Unready(
                f"{r} is named twice. A ref appears once per batch: two agents "
                "on one page overwrite each other, and the batch is a page short "
                "with nothing able to say which one.")
        seen.add(r)
        ordered.append(r)
    for r in ordered:
        if track.on_queue:
            track.on_queue(r, root)
        track.build(r, root, note)
    q, c = queue_path(root, track), claims_dir(root, track)
    q.parent.mkdir(parents=True, exist_ok=True)
    # **The claims are cleared with the queue, never separately.** A claim standing
    # against a new batch would silently withhold a page from it — the reader that
    # would have taken it moves on to the next ref, and the batch comes back short
    # for a reason that is a file from last week.
    if c.exists():
        for f in c.iterdir():
            f.unlink()
    body = "".join(f"{r}\t{note.strip()}\n" if note else f"{r}\n" for r in ordered)
    q.write_text(body, encoding="utf-8")
    # Last, so a batch that was going to be refused does not also rewrite a
    # tracked file on its way out.
    synced = sync_transcludes(repo_root(), track.agent)
    if not synced["exists"]:
        raise Unready(
            f"{track.agent} does not exist, and it is the {track.name} pass's whole "
            "contract — the agent body is the system prompt, so a batch dispatched "
            "without it sends agents at pages with no rules and nothing would say "
            "so until the output came back wrong.")
    return {"queued": ordered,
            "prompt": template(repo_root(), (CLAIM_BEGIN, CLAIM_END), track.doc),
            "resynced": synced["updated"]}


def claim_one(root: Path = Path("."),
              track: Track = READING) -> tuple[str, str] | None:
    """Take the next unclaimed ref off the queue, atomically, or None.

    **`O_CREAT|O_EXCL` is the whole mechanism.** The file system decides which of
    several readers created the marker first, so two agents racing for one ref
    cannot both win — there is no window between the check and the take that an
    `if not exists: write` would leave open. Readers are dispatched simultaneously
    and by design cannot see each other, so a lock resting on politeness rests on
    nothing.

    The queue file is never rewritten; a claim is a marker beside it. Returns
    `(ref, note)`, the note being whatever the batch was queued with.
    """
    q, c = queue_path(root, track), claims_dir(root, track)
    if not q.exists():
        return None
    c.mkdir(parents=True, exist_ok=True)
    for line in q.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ref, _, note = line.partition("\t")
        ref = ref.strip()
        try:
            fd = os.open(c / ref, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            continue
        # Stamped for diagnosis only — nothing reads it to decide anything. A batch
        # of twenty that comes back one page short is a question about *which*
        # reader stalled, and a bare marker cannot answer it.
        os.write(fd, f"{datetime.now().astimezone().isoformat()}\n".encode())
        os.close(fd)
        return ref, note.strip()
    return None


def _project_line(root: Path) -> str:
    """Which text a claimed page is in, as an **absolute** path.

    An agent's shell starts in its dispatcher's working directory, not at the
    repo root: a batch of 25 sent from inside `jesup/bogoras-materials` found the
    relative `--root jesup/bogoras-materials` resolving one level too deep, and
    every reader spent its first calls finding that only the absolute path
    worked. The absolute path holds from wherever the shell starts."""
    at = Path(root).resolve()
    return (f"Project: `{at}`. Add `--root {at}` to every `harness` command below, "
            "and read every store path as relative to it.\n\n")


def claim(root: Path = Path("."), track: Track = READING) -> dict | None:
    """`claim_one`, then the page block for whatever it took. None if the queue is out.

    **The claim is released if the block cannot be built.** The marker is on disk
    before `build` runs — that ordering is what makes the take atomic — so a
    `build` that refuses left the ref locked *and* undeliverable: no agent got
    the page and no later `claim` would offer it again, which reads from the
    outside as a batch that came back one page short with nothing to say why.

    `queue_refs` pre-checks what `build` refuses, so reaching this needs the
    store to change between queueing and claiming. That is a live sequence, not
    a theoretical one: a batch sits in the queue while somebody keeps working.

    `BaseException`, so a Ctrl-C between the two leaves no stale lock either.
    """
    taken = claim_one(root, track)
    if taken is None:
        return None
    ref, note = taken
    try:
        block = track.build(ref, root, note or None)
        block["page_block"] = _project_line(root) + block["page_block"]
        return {**block, **(track.on_claim(ref, root) if track.on_claim else {})}
    except BaseException:
        (claims_dir(root, track) / ref).unlink(missing_ok=True)
        raise


def reconcile(refs: list[str], root: Path = Path("."),
              track: Track = READING) -> list[dict]:
    """Each ref as done / claimed-and-empty-handed / unclaimed.

    **Three states rather than two**, because "no deliverable" has two very different
    causes at scale and they want different answers: nobody took the page (the queue
    outran the agents, or they were never sent), or somebody took it and did not come
    back (died, or ran out of turns). Only the second is worth chasing.

    The verb names the deliverable rather than the state, so the row reads the same
    for either pass while still saying what is missing.
    """
    c = claims_dir(root, track)
    out = []
    for ref in refs:
        r = norm_ref(ref)
        marker = c / r
        when = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
        if track.untouched and track.untouched(r, root):
            # Checked *before* `done`, because the deliverable exists in this state
            # too — `claim` put it there. A page that reads as collated and holds
            # nothing but the generator's own bytes is the failure this ordering
            # catches, and the one a presence check alone would report as success.
            state = track.unedited
        elif track.deliverable(r, root).exists():
            state = track.done
        elif marker.exists():
            state = track.missing
        else:
            state = "unclaimed"
        out.append({"ref": r, "state": state, "claimed_at": when})
    return out
