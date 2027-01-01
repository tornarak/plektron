"""Deal a batch of pages out to readers, one each, without naming one in a prompt.

**Two texts.** `queue` prints the prompt every reader of a batch gets, byte for byte the
same. `claim` prints the page block: the ref, and what the survey found about it. The
reader runs `claim` itself, because **anything that differs between siblings must arrive
from a tool call**: a prompt cache is shared only where turn 1 is identical, so one
varying ref costs every reader the whole prefix.

**No template is here.** Each pass's stand between markers in its own `dispatch.md`; this
module only substitutes and refuses. A template copied into Python would be a second
normative text that drifts from the first, so never assemble a prompt by hand either.

**The refusals fire at `queue` time**, while the fix is still a command. The one that
matters most is `gt/ocr/`: on a page already there every ALTO verb hands the reader the
keyed human text, and its proposal is not an independent reading.

**A reader that dies holding a claim leaves it standing**: no silent retry. `reconcile`
names the ref, and re-queueing it is a decision somebody makes.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .layout import dpi as text_dpi
from .layout import repo_root, stem_for
from .lines import ZOOM
from .marks import HandleTableError, MarksConfigError
from .refs import norm_ref

DOC = Path(".claude/skills/rebuild-groundtruth/dispatch.md")
# A reading pass's `dispatch.md` names its agent on a line of its own.
READER = re.compile(r"^<!-- reader: (\S+) -->$", re.MULTILINE)
# The page block, rendered by `claim` — everything true of one page in particular.
BEGIN, END = "<!-- prompt:begin -->", "<!-- prompt:end -->"
# The prompt itself, printed by `queue` and sent to every reader unedited.
CLAIM_BEGIN, CLAIM_END = "<!-- claim:begin -->", "<!-- claim:end -->"

# The batch, and the claims already taken off it. Beside the page directories, so walk
# `review/` through `paths.page_dirs`.
QUEUE = Path("review/_queue.txt")
CLAIMS = Path("review/_claims")

# Whole sentences, because the cases say opposite things about what a `gaps` band means:
# told the wrong one, a reader takes artwork for a dropped line or the reverse.
FIGURES_PRESENT = (
    "{figs}/{stem}.xml exists, so the figures are masked out of the "
    "detector and a band it reports is meaningful rather than artwork. **You "
    "will see them on the page image as grey blocks reading BLOTTED FIGURE / DO "
    "NOT TRANSCRIBE**, and the vertical jump between the line indices either "
    "side of one is that figure, not a dropped line: it is settled in the figure "
    "track and is nobody's to key. Do not spend an image on it.")
FIGURES_NONE_READ = (
    "No figure is recorded for this page. A model read the leaf and nobody has "
    "checked it, so nothing is being masked: a band it reports is most likely a "
    "dropped line, and could be a picture the model missed. Say which you see.")
FIGURES_ABSENT = (
    "gt/fig/{stem}.xml does NOT exist, which in this store means a human "
    "went through the page and found no figure on it — absence of the file is "
    "how the figure track records that. So nothing is being masked and **every "
    "band it reports is a genuine dropped-line candidate**, not something to "
    "discount as a photograph.")


class Unready(ValueError):
    """The page is not a dispatch candidate, and the message says what to do.

    `ValueError`, because `cli.main` catches four concrete types and no project class.
    """


def template(root: Path = Path("."), markers: tuple[str, str] = (BEGIN, END),
             doc_path: Path = DOC) -> str:
    """One delimited block from a track's `dispatch.md`, dedented, markers stripped.

    **A marker counts only on a line of its own.** The doc explains its own delimiters, so
    a substring search would find that sentence before the template.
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
    """What the leaf was ruled, for a refusal that names it."""
    from .zones import load_splits
    return load_splits(root).get(norm_ref(ref), "not a text page")


def survey(ref: str, root: Path = Path(".")) -> dict:
    """What the four stores hold for this page — the check `dispatch.md` describes."""
    from .figures import page_alto
    from .lines import alto_for_lines, page_lines, zoom_capacity
    from .readings import zone_source
    from .zones import is_exempt
    ref = norm_ref(ref)
    out = {
        "ref": ref,
        # The zones the page will be built from (`readings.zone_source`).
        "zones": (root / zone_source(ref, root)[0]
                  / f"{stem_for(ref, root)}.xml").exists(),
        # A human ruled this "not a text page", which is not "keyed and holds nothing".
        # **Through `is_exempt`, never by reading the list here**: that would fail open,
        # sending readers at plates if the file were ever renamed.
        "exempt": is_exempt(ref, root),
        "figures": page_alto(ref, root).exists(),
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
        # The zoom geometry, given before the first image: `reading zoom` prints it too, but by
        # then the reader has already chosen a line, a magnification and a span. Measured
        # off this page's own lines.
        out["zoom"] = zoom_capacity([r["width"] for r in recs],
                                    [r["height"] for r in recs], dpi=text_dpi(root))
    return out


def _zoom_lines(s: dict) -> str:
    """What a crop of the page shows, as sentences (`survey`'s `zoom`)."""
    # Sentences, not `reading zoom`'s table: the reader needs the consequence, not figures to
    # do arithmetic on.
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
    # interpolates, so a handle reaches the reader as `{ke'let}`, the thing it would type.
    #
    # **A reference aid may not refuse a dispatch**, so a failure is caught and rendered,
    # and rendered *differently* from an empty answer: "no keyable form nearby" is a claim
    # about the book, "this could not be computed" is not.
    from .lookup import nearby as _nearby
    try:
        rows = _nearby(r, root)
        lines, seen = [], set()
        for w in rows:
            if w["ambiguous"]:
                # Both spellings on one line: two rows would look like two words.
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
                             f"({w['count']} on {w['pages']} pp"
                             + (", none confirmed" if not w["confirmed"] else "") + ")")
        near = "\n".join(lines) or \
            "  - (none: no page in the preceding span holds a native form)"
    except (MarksConfigError, HandleTableError, OSError) as e:
        near = f"  - (unavailable, so infer nothing from its silence: {e})"
    return near


def _refuse_unreadable(s: dict, r: str, root: Path) -> None:
    """`Unready` for a page no reader can be sent at, naming the remedy. The same for
    every reading pass, since a reading needs the same stores whoever makes it."""
    if not s["zones"]:
        raise Unready(
            f"{r}: no {stem_for(r, root)}.xml in gt/zones/ or llm/zones/ — not a zoned text page, so a "
            "reader could not tell its folio, notes and running title from the body. "
            "No zones, no dispatch.")
    if s["exempt"]:
        raise Unready(
            f"{r}: ruled `{_kind(r, root)}` in gt/zones/ — a human looked at this "
            "leaf and recorded that it is not a text page. There is nothing to "
            "read, and the ruling is a statement rather than an absence, so this "
            "is a refusal and not a warning.")
    if s["gt"]:
        raise Unready(
            f"{r}: gt/ocr/{stem_for(r, root)}.xml already exists, so this is a *revision*, "
            "not a restoration. A revision is read against the keyed human text, "
            "so its proposal stops being an independent witness. Substitute a page "
            "with zones and no gt, and say in the report that you did and why.")
    if not s["mz"]:
        raise Unready(
            f"{r}: nothing in mz/ocr/ — an agent sent at it has no line indices to "
            f"key against and will stall or invent a numbering. "
            f"Run `uv run harness lines predict {r}` first, in the parent: it wants the "
            "GPU, and several agents racing for it is slower than one loop. A text read "
            f"off its PDF's own text layer wants `lines import {r}` instead.")
    # **A file is not a prediction.** `lines predict` writes the ALTO whether or not the
    # segmenter found a baseline (`2-100`). Counted through `page_lines`, so lines a human
    # adopted in `gt/lines/` count.
    if not s["lines"]:
        raise Unready(
            f"{r}: mz/ocr/{stem_for(r, root)}.xml holds no lines — the segmenter found no "
            "baseline on this page, so a reader has nothing to key against. "
            f"Re-predicting gives the same answer; give each its box with `uv run "
            f"harness lines add {r}`, then queue it.")


def _drafted(ref: str, root: Path) -> dict[int, str]:
    """`{line index: what the machine read}`, by the numbers a reader keys against."""
    from .lines import alto_for_lines, page_lines
    return {x["index"]: x["text"] or "" for x in
            page_lines(alto_for_lines(ref, root, "mz/ocr"), root)}


def build(ref: str, root: Path = Path("."), note: str | None = None) -> dict:
    """The page block for one page, or `Unready` naming the command that fixes it.

    The block is the template of the text's own pass, which takes from what is known here
    the fields it names."""
    s = survey(ref, root)
    r = s["ref"]
    _refuse_unreadable(s, r, root)
    from .paths import leaf_path
    from .readings import fig_source
    absent = FIGURES_NONE_READ if leaf_path(r, root).exists() else FIGURES_ABSENT
    figs = (FIGURES_PRESENT if s["figures"] else absent).format(
        stem=stem_for(r, root), figs=fig_source(r, root)[0])
    zoom = _zoom_lines(s)
    near = _nearby_lines(r, root)
    from .brief import places_text
    look = places_text(_drafted(r, root), root)
    body = template(repo_root(), doc_path=reading_track(root).doc)
    text = body.format(
        ref=r, stem=stem_for(r, root), lines=s["lines"], zones=s["blocks"], zoom=zoom, nearby=near, places=look,
        figures=figs, note=f" {note.strip()}" if note else "")
    left = sorted(set(re.findall(r"\{(\w+)\}", body)))
    return {**s, "page_block": text, "placeholders": " ".join(left)}


# ---------------------------------------------------------------------------
# The zoning track: an agent reviews the machine's zones and writes a verdict,
# `review/PP-NNN/zones.json`, against them (`harness/zones_review.py`). A page keyed in
# `gt/zones/` is a human's and is refused, as is one already reviewed against these bytes.

ZONE_DOC = Path(".claude/skills/review-zones/dispatch.md")
ZONE_QUEUE = Path("review/_zones_queue.txt")
ZONE_CLAIMS = Path("review/_zones_claims")
ZONE_AGENT = Path(".claude/agents/zones-reviewer.md")


def zoning_conventions(root: Path = Path(".")) -> str:
    """What the types' descriptions leave open for this text: the workspace's
    `config/zoning.md`, then the text's own. In the batch's prompt rather than the
    agent's body, so one contract serves every text and the prefix is still identical
    across a batch."""
    from .layout import workspace_root
    own = Path(root) / "config" / "zoning.md"
    ws = workspace_root(root)
    tiers = [ws / "config" / "zoning.md"] if ws is not None else []
    return "\n\n".join(p.read_text(encoding="utf-8").strip()
                       for p in (*tiers, own) if p.exists()) or "None recorded."


def zoning_prompt(root: Path = Path(".")) -> str:
    """The one prompt every reviewer of a batch gets, for the text at `root`."""
    return (template(repo_root(), (CLAIM_BEGIN, CLAIM_END), ZONE_DOC)
            .replace("{root}", str(Path(root).resolve()))
            .replace("{conventions}", zoning_conventions(root)))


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
            "page, and the machine's file under it is nobody's to review any more.")
    try:
        base = zr.baseline(r, root)
    except zr.Missing as e:
        raise Unready(str(e)) from None
    from .zones_rule import STEP
    if base["flags"] is None and base["producer"] == STEP:
        raise Unready(
            f"{r}: {base['file']} predates the review flags (rule version "
            f"{base['version'] or 'unrecorded'}). `harness zones propose {r} "
            "--commit --force` rewrites it.")
    if zr.fresh(r, root):
        raise Unready(
            f"{r}: review/{r}/zones.json already holds a verdict against this "
            "file. Delete it to review the page again.")
    queue = queue_path(root, ZONING)
    from .zone_questions import block
    asked = block(Path(root), queue.stat().st_mtime if queue.exists() else 0)
    text = template(repo_root(), doc_path=ZONE_DOC).format(
        ref=r, flags=base["flags"] or "none", bands=len(base["bands"]),
        unbanded=len(base["unbanded"]), root=Path(root).resolve(), note=f" {note.strip()}" if note else "")
    return {"ref": r, "flags": base["flags"] or "", "bands": len(base["bands"]),
            "page_block": text + asked}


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

    `keying_spec.md` binds the human keying track too, so it cannot move into an agent
    definition; and a `Read` of it by each reader would fall after the turn that varies,
    where no cache is shared (~5k tokens a page). So it is copied into the system prompt,
    mechanically: `queue` rewrites each marked block from its source, and
    `test_transclusion.py` fails if the two disagree.

    Returns the sources that changed: the agent file is tracked, so a changed block is a
    commit somebody makes. `commit=False` computes the same answer and writes nothing
    (`reading sync`).
    """
    p = root / agent
    if not p.exists():
        # Reported, not raised: `reading sync` runs over every track, and one missing file
        # must not lose the whole report. `queue` turns it into a refusal.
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

    `queue` re-syncs only its own track's agent, so that no unrelated tracked file changes.

    **Tracks only, never a skill.** Transclusion buys an identical, cacheable prompt prefix
    across parallel agents; a skill is read once, by a model that can open
    `keying_spec.md` itself.
    """
    return [sync_transcludes(root, t.agent, commit)
            for t in (*reading_tracks().values(), ZONING, LEAVES)]


@dataclass(frozen=True)
class Track:
    """One dispatched pass: where its queue lives, and what it deals out.

    The queue, the `O_CREAT|O_EXCL` claim and `reconcile` are the same for every track;
    never a second copy of the locking.

    `deliverable` is the file `reconcile` looks for, whose absence means the agent did not
    come back: a proposal for reading, a verdict for zoning.
    """
    name: str
    doc: Path
    agent: Path
    queue: Path
    claims: Path
    build: Callable[[str, Path, str | None], dict]
    deliverable: Callable[[str, Path], Path]
    # `reconcile`'s two words. A documented surface, so not derived from `name`.
    done: str
    missing: str
    #: The batch's prompt, where it is more than the track's template.
    prompt: Callable[[Path], str] | None = None


def _proposal(ref: str, root: Path) -> Path:
    from .paths import proposal_path
    return proposal_path(ref, root)


LEAF_DOC = Path(".claude/skills/read-leaves/dispatch.md")
LEAF_AGENT = Path(".claude/agents/leaf-reader.md")


def leaf_prompt(root: Path = Path(".")) -> str:
    return (template(repo_root(), (CLAIM_BEGIN, CLAIM_END), LEAF_DOC)
            .replace("{root}", str(Path(root).resolve())))


def leaf_build(ref: str, root: Path = Path("."), note: str | None = None) -> dict:
    """The page block for one leaf, its grid drawn; or `Unready` naming the remedy."""
    from . import leaves
    from .figures import saved
    from .paths import scan_for
    r = norm_ref(ref)
    if saved(r, root):
        raise Unready(f"{r}: the editor has been through its pictures.")
    if not scan_for(r, root).exists():
        raise Unready(f"{r}: no raster in scans/. `harness scans extract` cuts them.")
    sha = leaves.boxes_sha(r, root)
    if (leaves.load(r, root) or {}).get("boxes_sha256") == sha:
        raise Unready(f"{r}: review/{r}/leaf.json already holds a verdict against these "
                      "boxes. Delete it to read the leaf again.")
    text = template(repo_root(), doc_path=LEAF_DOC).format(
        ref=r, root=Path(root).resolve(), boxes=len(leaves.machine_boxes(r, root)),
        sha=sha, note=f" {note.strip()}" if note else "")
    return {"ref": r, "page_block": text}


def _leaf(ref: str, root: Path) -> Path:
    from .paths import leaf_path
    return leaf_path(ref, root)


def _reading(doc: Path, agent: Path) -> Track:
    return Track("reading", doc, agent, QUEUE, CLAIMS, build, _proposal,
                 done="keyed", missing="CLAIMED, no proposal")


READING = _reading(DOC, AGENT)
# `claim` writes nothing, so the verdict's presence means the agent came back.
# Whether what it came back with is sound is `zones check`'s question.
ZONING = Track("zoning", ZONE_DOC, ZONE_AGENT, ZONE_QUEUE, ZONE_CLAIMS,
               zoning_build, _verdict, done="reviewed", missing="CLAIMED, no verdict",
               prompt=zoning_prompt)
LEAVES = Track("leaves", LEAF_DOC, LEAF_AGENT, Path("review/_leaf_queue.txt"),
               Path("review/_leaf_claims"), leaf_build, _leaf, done="read",
               missing="CLAIMED, no verdict", prompt=leaf_prompt)


def reading_tracks(base: Path | None = None) -> dict[str, Track]:
    """`{reader: its track}`, off the `<!-- reader: NAME -->` line of each pass's own
    `dispatch.md`, so a new book's reader is an agent and a skill and no code."""
    base = base or repo_root()
    out: dict[str, Track] = {}
    for p in sorted((base / ".claude/skills").glob("*/dispatch.md")):
        for name in READER.findall(p.read_text(encoding="utf-8")):
            if name in out:
                raise Unready(f"two passes name the reader {name}: {out[name].doc} and "
                              f"{p.relative_to(base)}")
            out[name] = _reading(p.relative_to(base), Path(f".claude/agents/{name}.md"))
    return out


def reading_track(root: Path = Path(".")) -> Track:
    """The reading pass the text at `root` dispatches: its manifest's `reader`.

    One queue path serves both, because a queue lives under its text's own
    `review/`; what the text decides is the contract and the page block."""
    from .layout import reader
    name, tracks = reader(root), reading_tracks()
    if name not in tracks:
        raise Unready(f"the manifest's `reader` is {name}, and no pass names it: a "
                      f"`<!-- reader: {name} -->` line in its skill's dispatch.md does. "
                      f"Named so far: {', '.join(tracks)}")
    return tracks[name]


def queue_path(root: Path = Path("."), track: Track = READING) -> Path:
    return root / track.queue


def batch_refs(root: Path = Path("."), track: Track = READING) -> frozenset[str]:
    """The pages of the batch last queued."""
    p = queue_path(root, track)
    if not p.exists():
        return frozenset()
    return frozenset(norm_ref(ln.split("\t")[0]) for ln in
                     p.read_text(encoding="utf-8").splitlines() if ln.strip())


def claims_dir(root: Path = Path("."), track: Track = READING) -> Path:
    return root / track.claims


def queue_refs(refs: list[str], root: Path = Path("."),
               note: str | None = None, track: Track = READING) -> dict:
    """Validate a batch, write it to the queue, and return the one fixed prompt.

    Every page is checked before any is queued, its block rendered and thrown away, so a
    page whose survey raises fails here and not in front of a reader. A ref named twice is
    refused: two readers would overwrite each other's file. The refs go on the queue in
    the order they were named.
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
    if track.name == READING.name:
        from .letters import unready
        if why := unready(root):
            raise Unready(why)
    for r in ordered:
        track.build(r, root, note)
    q, c = queue_path(root, track), claims_dir(root, track)
    q.parent.mkdir(parents=True, exist_ok=True)
    # **The claims are cleared with the queue, never separately**: an old claim would
    # silently withhold its page from the new batch.
    if c.exists():
        for f in c.iterdir():
            f.unlink()
    body = "".join(f"{r}\t{note.strip()}\n" if note else f"{r}\n" for r in ordered)
    q.write_text(body, encoding="utf-8")
    # Last, so a batch refused above does not also rewrite a tracked file.
    synced = sync_transcludes(repo_root(), track.agent)
    if not synced["exists"]:
        raise Unready(
            f"{track.agent} does not exist, and it is the {track.name} pass's whole "
            "contract — the agent body is the system prompt, so a batch dispatched "
            "without it sends agents at pages with no rules and nothing would say "
            "so until the output came back wrong.")
    return {"queued": ordered,
            "prompt": (track.prompt(root) if track.prompt else
                       template(repo_root(), (CLAIM_BEGIN, CLAIM_END), track.doc)
                       .replace("{root}", str(Path(root).resolve()))),
            "resynced": synced["updated"]}


def claim_one(root: Path = Path("."),
              track: Track = READING) -> tuple[str, str] | None:
    """Take the next unclaimed ref off the queue, atomically, or None.

    `take` is the whole mechanism: an `if not exists: write` would leave a window between
    the check and the take.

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
        if take(c / ref):
            return ref, note.strip()
    return None


def take(marker: Path) -> bool:
    """Create the marker that says a thing is taken; False where somebody else has.

    `O_CREAT|O_EXCL`: the file system decides which of several at once made it."""
    try:
        fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return False
    # Stamped for diagnosis only: nothing reads it to decide anything.
    os.write(fd, f"{datetime.now().astimezone().isoformat()}\n".encode())
    os.close(fd)
    return True


def _project_line(root: Path) -> str:
    """Which text a claimed page is in, as an **absolute** path.

    An agent's shell starts in its dispatcher's working directory, not at the repo root, so
    a relative `--root` may resolve one level too deep."""
    at = Path(root).resolve()
    return (f"Project: `{at}`. Add `--root {at}` to every `harness` command below, "
            "and read every store path as relative to it.\n\n")


def claim(root: Path = Path("."), track: Track = READING) -> dict | None:
    """`claim_one`, then the page block for whatever it took. None if the queue is out.

    **The claim is released if the block cannot be built**, which happens when a store
    changes between queueing and claiming. The marker is on disk before `build` runs, so
    otherwise no agent would have the page and no later `claim` would offer it.
    `BaseException`, so a Ctrl-C leaves no stale lock either.
    """
    taken = claim_one(root, track)
    if taken is None:
        return None
    ref, note = taken
    try:
        return deal(ref, root, track, note)
    except BaseException:
        (claims_dir(root, track) / ref).unlink(missing_ok=True)
        raise


def deal(ref: str, root: Path, track: Track, note: str = "") -> dict:
    """What the agent who has this page is told of it, however they came to have it."""
    # Its answers are about to hang on the lines' numbers.
    if track.name == READING.name:
        from .fixes import freeze
        freeze(ref, root)
    block = track.build(ref, root, note or None)
    block["page_block"] = _project_line(root) + block["page_block"]
    return block


def queued(root: Path, track: Track) -> dict[str, str]:
    """The pages of the batch last queued that nobody has taken, in order, each with its note."""
    q, c = queue_path(root, track), claims_dir(root, track)
    rows = (ln.partition("\t") for ln in
            (q.read_text(encoding="utf-8").splitlines() if q.exists() else ()) if ln.strip())
    return {norm_ref(r.strip()): note.strip() for r, _, note in rows
            if not (c / r.strip()).exists()}


def reconcile(refs: list[str], root: Path = Path("."),
              track: Track = READING) -> list[dict]:
    """Each ref as done / claimed-and-empty-handed / unclaimed.

    Three states, because "no deliverable" has two causes: nobody took the page, or somebody
    took it and did not come back. Only the second is worth chasing.
    """
    c = claims_dir(root, track)
    out = []
    for ref in refs:
        r = norm_ref(ref)
        marker = c / r
        when = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
        if track.deliverable(r, root).exists():
            state = track.done
        elif marker.exists():
            state = track.missing
        else:
            state = "unclaimed"
        out.append({"ref": r, "state": state, "claimed_at": when})
    return out
