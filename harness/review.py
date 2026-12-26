"""Span-level review queue: two witnesses, grouped by substitution class.

The eval rebuild needs 18 pages of ground truth back, and the arithmetic of the
page decides the shape of the tool. On the two surviving hand-keyed pages,
inventory glyphs are 3.3% of characters but fall in 43.8% of lines, so
line-at-a-time review means re-reading nearly half the book to fix a thirtieth of
it. Hence spans, not lines.

The second number is why spans are then *grouped*. On `1-074`, my reading and the
CATMuS output differ in 62 places — but those 62 collapse to 26 distinct
substitution classes, and the top six cover 65%. A queue keyed on the instance
asks "is this ' really ˊ?" twelve times; a queue keyed on the class asks once and
shows you the twelve crops.

**Grouping is presentation. The tool decides nothing.** It does not rank the
witnesses, does not mark a class safe, does not suppress a difference, and never
extends a decision to an instance the human did not accept. Every span reaches
the queue; grouping only changes how they are stacked on screen.

Two display mechanisms rather than one, because a capable font does not help if
the terminal is not:

  * every span is rendered with a **codepoint breakdown** — `g̣ro` reads as
    `g, U+0323 DOT BELOW, r, o`. Environment-independent, and the only form that
    cannot silently lose a mark. This is not hypothetical: a missing U+0323 in a
    terminal is exactly how `1-074`'s `Am-g̣roˊkĭ` was first mis-keyed.
  * the browser view stacks the scan crop above the same line rendered in DejaVu
    Serif, whose single-storey `g` leaves clean space under the bowl for a dot
    below. Charis SIL is the closer match to Bogoras's serif letterforms and is
    better for comparing *shapes*, but it crowds that dot against the descender,
    and confirming a mark exists is this tool's job.

CATMuS is a witness to line geometry and to English, and to nothing else. Against
the human reading of `1-151` it produced 13 non-ASCII characters where the human had
41, and not one was an inventory glyph. So a non-ASCII span has exactly one
witness — the image — and is queued unconditionally.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from lxml import etree

from . import corrections as _corr
from . import keying
from .atomic import tmp_for
from .detectors import (
    DOT_ABOVE_G,
    bears_inventory,
    inventory_glyphs,
    unlicensed_marks,
)

# Aliased: this module already exposes a `corrections` verb (proposal->decision
# character diffs), which is a different subject entirely.
from .layout import stem_for
from .line_order import lay_out, rekey
from .lines import alto_for_lines, missing_print, page_lines, raster_path
from .lookup import HANDLE
from .parallel import ptrack
from .paths import crops_dir, decisions_path, html_path, page_dirs, proposal_path
from .proposal_check import NOTE_CLASSES
from .readings import GT_STORE, LLM_STORE
from .refs import DISCARD_ZONES, norm_ref
from .usage import since_stamp

CONTEXT_CHARS = 24


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def notable(text: str, rules) -> list[str]:
    """The characters of a line worth spelling out under its entry box.

    *The Chukchee*'s prose is ASCII, so everything else on a line is notation and
    all of it is shown. A text with a prose alphabet (the 1900 *Materials*' Russian)
    would list every letter it prints that way, so there what is shown is what is
    outside that alphabet: a letter it does not hold, and a mark not on one of its
    `orthographic_bases` (the breve of an ordinary й is not shown; that of ў is),
    and a Latin letter outside a Roman numeral (the tall l, w). Printed
    punctuation and digits are not shown: «, —, № are no reading's question.
    """
    text = unicodedata.normalize("NFD", text)
    if not rules.prose_alphabet:
        return [c for c in text if ord(c) > 127]
    from .keying import ROMAN, WORD
    letters = frozenset().union(*rules.prose_alphabet.values())
    # A Latin letter in such a text is the notation's (the tall l, w) or a slip,
    # either way the editor's question; a Roman numeral is neither.
    roman = {i for m in WORD.finditer(text) if set(m.group()) <= ROMAN
             for i in range(m.start(), m.end())}
    out = []
    for i, c in enumerate(text):
        cat = unicodedata.category(c)
        if (cat[0] in "PSZN" or (cat.startswith("L") and c in letters)
                or i in roman or (ord(c) < 128 and not c.isalpha())):
            continue
        if cat == "Mn" and i and text[i - 1] in rules.orthographic_bases.get(c, ""):
            continue
        out.append(c)
    return out


def codepoints(s: str) -> str:
    """`g̣ro` -> `g, U+0323 DOT BELOW, r, o`.

    Named marks are spelled out; printable ASCII is shown as itself, because
    `U+0072 LATIN SMALL LETTER R` for every letter buries the one that matters.
    """
    out = []
    for ch in s:
        if ch == " ":
            out.append("SPACE")
        elif ord(ch) < 128 and ch.isprintable():
            out.append(ch)
        else:
            # Full Unicode name, unabbreviated. Trimming the prefix would turn
            # "COMBINING DOT BELOW" into "DOT BELOW" and lose the one word that
            # says the mark attaches to the character before it — which is the
            # whole distinction this function exists to make visible.
            out.append(f"U+{ord(ch):04X} {unicodedata.name(ch, 'UNNAMED')}")
    return ", ".join(out)


def classify(catmus: str, claude: str, rules: keying.Rules) -> str:
    """Space-separated class tags for one differing span. Flat, for TOON."""
    tags = []
    both = catmus + claude
    if any(ord(c) > 127 for c in both):
        tags.append("non_ascii")
    else:
        tags.append("ascii_only")
    if bears_inventory(claude, rules):
        tags.append("inventory")
    if any(c in rules.lookalikes for c in claude):
        tags.append("lookalike_in_proposal")
    if rules.on("dot_above_g") and DOT_ABOVE_G.search(claude):
        tags.append("dot_above_g_in_proposal")
    if not catmus:
        tags.append("insertion")
    elif not claude:
        tags.append("deletion")
    return " ".join(tags)


def tier1_glyphs(text: str, rules: keying.Rules) -> str:
    """The distinct inventory glyphs in a line, in order of first appearance.

    Used to flag a line as *probably* carrying transcribed notation, which is the
    line the reviewer's attention is worth most on: a misread English word is
    checkable against a dictionary and a second witness, a misread Chukchee form
    against neither (`keying_spec.md` section 1, and `docs/pipeline.md` on CATMuS).

    **This is a floor and must be labelled as one wherever it is shown.** Four
    inventory members are unmarked ASCII — `c` for English *sh*, plain `s`, `j`, `x`
    — so a line of pure Tier-1 in those letters produces no glyph here at all. An
    unflagged line is "nothing detected", never "no notation present", and a UI that
    lets the two read alike would turn the flag into an invitation to skip lines.

    **A mark on an orthographic base is not one of them**, which is why this goes
    through `detectors.inventory_glyphs` rather than testing `INVENTORY_CHARS`
    directly. `й` is `и` + U+0306 and `ü` is `u` + U+0308, both inventory members
    under NFD, so a line of pre-reform Russian or a German title was flagged as
    carrying notation and sent the reviewer looking for a Chukchee form that was
    never there — `3-149`'s `служилый` / `приказный` were reported exactly so.
    The floor above is about what this *misses*; this is about what it invents.
    """
    return "".join(dict.fromkeys(inventory_glyphs(text, rules)))


def _read(p: Path) -> dict:
    """A review file's object. One that cannot be read says which it is: a sweep reads
    hundreds, and the parser's own message is a line and a column."""
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{p} is damaged: {e}") from e
    if not isinstance(doc, dict) or not isinstance(doc.get("lines", {}), dict):
        raise ValueError(f"{p} is damaged: it does not hold lines by index")
    return doc


def load_proposal(ref: str, root: Path = Path(".")) -> dict[int, dict]:
    """`review/<ref>/proposal.json` -> `{index: record}`.

    A proposal, never ground truth: no glyph identity in it is adopted. The word is
    in the filename precisely so the distinction cannot be lost to a path, which is
    how 18 pages of real ground truth were lost — it used to be carried by the
    `review/proposals/` directory instead, which said the same thing.
    """
    p = proposal_path(ref, root)
    if not p.exists():
        # The ordinary state of most of the corpus, not a broken install: 812 pages
        # have a prediction and no reading. A bare FileNotFoundError names the path
        # and not the act, which is the wrong error for the commonest case in the
        # pass — so say what is missing and who writes it.
        raise ValueError(
            f"no proposal for {ref} at {p}. A proposal is *your reading of the "
            f"raster*, authored line by line — start with `harness ocr lines "
            f"{ref} --store mz` and the crops, per the rebuild-groundtruth "
            "skill. It is never seeded from the recognizer: that would collapse "
            "the two witnesses the span diff compares, and CATMuS reads 0% of the "
            "transcription inventory.")
    doc = _read(p)
    if "lines" not in doc:
        raise ValueError(f"{p} is damaged: it holds no `lines`")
    return {int(k): v for k, v in doc["lines"].items()}


def line_spans(catmus: str, claude: str, rules: keying.Rules) -> list[dict]:
    """Differing spans between two readings of one line, with local context."""
    a, b = _nfd(catmus), _nfd(claude)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        out.append({
            "catmus": a[i1:i2],
            "claude": b[j1:j2],
            "at": j1,
            "context": b[max(0, j1 - CONTEXT_CHARS):j2 + CONTEXT_CHARS],
            "classes": classify(a[i1:i2], b[j1:j2], rules),
        })
    return out


def page_spans(ref: str, root: Path, store: str) -> list[dict]:
    """Every differing span on one page, one flat record each."""
    ref = norm_ref(ref)
    rules = keying.rules(root)
    prop = load_proposal(ref, root)
    out = []
    for rec in page_lines(alto_for_lines(ref, root, store), root, ref=ref):
        mine = prop.get(rec["index"])
        if mine is None:
            continue
        for sp in line_spans(rec["text"], mine["text"], rules):
            out.append({"ref": ref, "index": rec["index"],
                        "line_id": rec["line_id"], **sp})
    return out


def group_spans(spans: list[dict]) -> list[dict]:
    """Collapse spans to substitution classes, most frequent first.

    `instances` is a compact `index:at` list rather than nested records — a nested
    list would de-tabularize the TOON table, and the caller can rejoin against
    `page_spans` on those keys when it wants the full record.
    """
    byclass: dict[tuple[str, str], list[dict]] = {}
    for sp in spans:
        byclass.setdefault((sp["catmus"], sp["claude"]), []).append(sp)
    out = []
    for (catmus, claude), items in byclass.items():
        out.append({
            "n": len(items),
            "catmus": catmus,
            "claude": claude,
            "catmus_cp": codepoints(catmus),
            "claude_cp": codepoints(claude),
            "classes": items[0]["classes"],
            "instances": " ".join(f"{i['index']}:{i['at']}" for i in items),
        })
    out.sort(key=lambda r: (-r["n"], r["claude"]))
    return out


#: The review keyboard, a text's or else its workspace's, whole (`layout.shared`).
KEYBOARD = "config/keyboard.json"


class KeyboardError(ValueError):
    """A keyboard file that cannot be read or trusted."""


def keyboard(root: Path) -> dict:
    """The text's review keyboard: `{"keys": {key: glyph}, "palette": [(label, [glyph])]}`.

    **Data, not code**: the layout is a text's, since the notation is. The Chukchee
    types small capitals off a Latin keyboard and the 1900 *Materials* types
    Cyrillic off the same keys, and a constant here would hand one book's layout
    to every other. Composed **whole**, not key by key: a text's file replaces its
    workspace's, since half of one layout over half of another is neither.

    Every glyph is NFD at load, so a precomposed literal in the file (`č`) types its
    decomposition, which is the corpus's encoding; written once here rather than
    left to the save to fix, where the screen would disagree with the file.
    A bound glyph missing from the palette is refused: the button is the guarantee
    that a glyph is reachable without knowing its key.
    """
    from .layout import shared
    p = shared(root, KEYBOARD)
    if not p.exists():
        raise KeyboardError(f"no {KEYBOARD} at {root} or its workspace: the review "
                            "page types through a declared layout, never a default")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise KeyboardError(f"{p}: not JSON: {e}") from None
    nfd = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731
    keys = {}
    for k, g in (doc.get("keys") or {}).items():
        if len(k) != 1 or not k.isascii() or not k.isprintable() or k == " ":
            raise KeyboardError(f"{p}: keys[{k!r}]: a key is one printable ASCII "
                                "character, as the browser names it")
        if not (isinstance(g, str) and g):
            raise KeyboardError(f"{p}: keys[{k!r}] types nothing")
        keys[k] = nfd(g)
    palette = []
    for grp in doc.get("palette") or []:
        glyphs = grp.get("glyphs") or []
        if not (grp.get("label") and glyphs and all(isinstance(g, str) and g for g in glyphs)):
            raise KeyboardError(f"{p}: every palette group has a label and its glyphs")
        palette.append((grp["label"], [nfd(g) for g in glyphs]))
    shown = {g for _, gs in palette for g in gs}
    hidden = sorted(k for k, g in keys.items() if g not in shown)
    if hidden:
        raise KeyboardError(f"{p}: keys {hidden} type glyphs no palette button shows")
    return {"keys": keys, "palette": palette, "path": p}


def load_decisions(ref: str, root: Path = Path(".")) -> dict[int, dict]:
    """Adjudicated lines saved so far, `{index: record}`. Empty if none."""
    p = decisions_path(ref, root)
    if not p.exists():
        return {}
    return {int(k): v for k, v in _read(p).get("lines", {}).items()}


def save_decisions(ref: str, lines: dict, root: Path = Path("."),
                   stamp: str | None = None, withdraw: bool = False,
                   partial: bool = False) -> dict:
    """Write adjudicated lines, recording for each whether it differs from the proposal.

    **An empty `lines` replaces the page's whole adjudication with nothing**, and
    `withdraw` is how that is said. This is the same guard `corrections.save_lines`
    carries and it belongs here more, not less: `.prev` is one save deep, and
    while the journal below survives anything, an empty save appends a record of
    *nothing changed* — so the journal preserves the fact of the truncation and
    none of what it took. A payload that arrives `{}` because a key was dropped,
    a ref was mistyped or a probe was careless is indistinguishable from a human
    clearing every line, which nobody has ever wanted to do.

    **Every line's full text is stored, not just the edited ones**, and the apparent
    redundancy against the proposal is the point. `restore` builds ground truth from
    this file alone and refuses on any missing line, so if an unedited line carried
    only a flag, the content of `gt/ocr/` would depend on the proposal still being
    byte-identical — and a proposal is a model's output, rewritten whenever a reading
    is revised. Then correcting a proposal would silently change what the stored
    "unedited" resolved to, which is a way to alter ground truth without touching it.
    `edited` is the derived field here; the text is the substance.

    `edited` is computed here rather than trusted from the client, because it is the
    eval's primary signal — the fraction of proposed lines a human let stand — and a
    number the thing being measured gets to report about itself is worthless.

    NFD on the way in. Browsers submit whatever normal form the keyboard produced,
    and this corpus is NFD by policy (keying spec section 1); an unnormalized save
    would reintroduce exactly the mixed-encoding drift `harness corpus normalize` exists to
    remove.

    Written temp-then-rename so an interrupted save cannot truncate the file, and the
    previous version is kept alongside. Cheap, and this repo has already lost 18 pages
    of transcription once.

    `.prev` is one deep and that is not enough on its own, so every save also appends
    to an **append-only journal**, `decision.jsonl`, recording only the lines that differ
    from the proposal. Two saves in a row destroy `.prev`; nothing destroys the
    journal. This is not hypothetical: Firefox restores textarea values across a
    crash-and-reopen and restores them *by position*, so reopening this page refilled
    `1-073`'s fields with `1-151`'s text, and one keystroke autosaved all 47 lines.
    `.prev` happened to still hold the real pass. A third save would have taken it.

    `partial` marks the file as a doubt pass's (`is_partial`), and only
    `patch_decisions` passes it. Every other save writes the page whole, and so
    clears it: the page-at-a-time review posting its lines is the go-over the
    mark was waiting for.

    `changed` is returned so the page can show it, because that incident was invisible
    at every layer that could have caught it — well-formed payload, real transcription,
    plausible counts. A save reporting 38 changed lines after one keystroke is the one
    signal that does not require knowing which page's text it is.
    """
    ref = norm_ref(ref)
    prop = load_proposal(ref, root)
    before = load_decisions(ref, root)
    if not lines and before and not withdraw:
        raise ValueError(
            f"{ref}: refusing to replace {len(before)} adjudicated line(s) with "
            f"nothing. An empty save is what a dropped key or a mistyped ref "
            f"looks like by the time it arrives here, and it is not a ruling "
            f"anybody makes — clearing a page line by line is. If it is really "
            f"meant, say so: `withdraw=True`. `.prev` holds one save, and the "
            f"journal would record the truncation without recording what it took.")
    out = {}
    for k, v in lines.items():
        idx = int(k)
        text = _nfd(v if isinstance(v, str) else v.get("text", ""))
        proposed = _nfd(prop[idx]["text"]) if idx in prop else None
        out[str(idx)] = {"text": text, "edited": proposed is not None
                         and text != proposed}
        # The adjudicator's own note, and **stored only when it says something**.
        # An empty `note` on every line would be the same noise in the file that a
        # textarea on every line is on screen, and it would make "this line was
        # remarked on" unfindable by the only means anyone has — the key existing.
        # Distinct from the proposal's `note`, which is the reader's: these two
        # live in different files precisely so a human ruling is never mistaken
        # for the model's account of what it did.
        note = _nfd("" if isinstance(v, str) else (v.get("note") or "")).strip()
        if note:
            out[str(idx)]["note"] = note
    changed = sorted(int(k) for k, v in out.items()
                     if int(k) in before and before[int(k)]["text"] != v["text"])
    doc = {"ref": ref,
           # Repo-relative regardless of `root`: the field records which reading was
           # adjudicated, and an absolute path names a machine rather than a file.
           "proposal": proposal_path(ref).as_posix(),
           "saved_at": stamp,
           **({"partial": True} if partial else {}),
           "lines": out}
    p = decisions_path(ref, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_suffix(".json.prev").write_bytes(p.read_bytes())
    tmp = tmp_for(p)
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)

    # Appended after the write succeeds, and only the edited lines: a full snapshot per
    # autosave would grow without bound over a session, and the edited set is what a
    # recovery actually needs.
    with p.with_suffix(".jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "changed": changed,
                             "edited": {k: v["text"] for k, v in out.items()
                                        if v["edited"]}},
                            ensure_ascii=False) + "\n")
    # Counts alone are what "38 lines edited" is: a symptom without a location. Both
    # line-index lists are returned alongside their counts so the terminal print and
    # the page's status line can name the lines, not just tally them.
    edited_lines = sorted(int(k) for k, v in out.items() if v["edited"])
    return {"path": str(p), "lines": len(out),
            "edited": len(edited_lines), "edited_lines": edited_lines,
            "changed": len(changed), "changed_lines": changed}


# Longer than this on either side of an opcode and the change is a rewrite rather
# than a character slip, so it is reported by size instead of by content. Without
# the cap a whole-line retype mints a row nothing else will ever match, and the
# table stops being a frequency ranking and becomes a list of one-offs — the same
# failure `zones check`'s adjacent-band merge exists to prevent, where 38 rows for
# one missing region buried the finding.
_CORRECTION_MAX_RUN = 12


def _describe(old: str, new: str) -> str:
    if len(old) >= _CORRECTION_MAX_RUN or len(new) >= _CORRECTION_MAX_RUN:
        return f"<{len(old)}ch> -> <{len(new)}ch>"
    return f"{old!r} -> {new!r}"


def corrections(root: Path = Path("."), refs: list[str] | None = None,
                since: str | None = None, tick: Callable | None = None) -> dict:
    """Character-level proposal->decision corrections, aggregated across pages.

    What the adjudicator changed is the only record of what readers actually get
    wrong, and until now it was computed per page (`restore`'s `edits`) and thrown
    away with the process. It lives here rather than in `proposal_check` because
    it reads *both* files, and only this module owns both.

    Opcodes come from `difflib` over **NFD** text, so a dropped combining mark
    ranks as an insert of the mark itself rather than as a replacement of its host
    word. That is what makes the ranking legible at all: 37 dropped dots-below
    across eight pages collapse to one row, where a word-level diff would scatter
    them over 37 rows nothing could ever match.

    **Scopable, and that is not a convenience.** The store spans this project's
    own history: pages keyed before a rule existed carry error classes that rule
    has since made impossible, so a bare aggregate reads as a live error profile
    when it is partly archaeology. The leading class is 117 straight apostrophes
    across exactly two pages, keyed before a bare apostrophe became its own
    unconditional error (`detectors.apostrophe_flags`); it cannot recur in that
    form. Scoped to 2026-07-31 the only recurring class left is `i` -> `ɪ`, four
    times on three pages. `since` filters on `decision.json`'s own `saved_at`.

    **A structural undercount, stated rather than fixed.** A coordinator repair via
    `proposal_check.set_field`/`replace_in_field` overwrites `proposal.json` in
    place, so a reader error corrected *before* adjudication leaves no
    proposal->decision diff at all — `2-033`'s four bare `g` went exactly that way
    and are invisible here. This measures what reached the adjudicator, never what
    the reader first wrote, and the earlier the loop catches a slip the less of it
    appears. That is the intended direction of travel, not a defect to repair.
    """
    want = {norm_ref(r) for r in refs} if refs else None
    # Resolved once, and it accepts `5m`/`2h`/`1d` as well as a date. Comparison
    # below is lexicographic against `saved_at`, so a duration passed raw would
    # sort *after* every stamp and silently exclude every page — an empty report
    # at exit 0, which is the shape of a right answer. `since_stamp` raises on
    # anything it cannot read rather than filtering with it.
    since = since_stamp(since, tz=None) if since is not None else None
    counts: dict[str, int] = {}
    pages: dict[str, set[str]] = {}
    stamps: dict[str, list[str]] = {}
    by_page: list[dict] = []
    skipped_unstamped: list[str] = []
    # The work-list is every review directory, so the bar counts directories
    # rather than the pages that turn out to hold both files — the denominator a
    # caller can know before the sweep starts, which is the rule `predict_all`
    # set and every other instrumented sweep here follows.
    for d in ptrack(page_dirs(root), tick):
        ref = norm_ref(d.name)
        if want is not None and ref not in want:
            continue
        p, dc = d / "proposal.json", d / "decision.json"
        if not (p.exists() and dc.exists()):
            continue
        doc = json.loads(dc.read_text(encoding="utf-8"))
        saved_at = doc.get("saved_at") or ""
        if since is not None:
            # An unstamped page is *excluded and counted*, never silently dropped:
            # dropped, it is indistinguishable from a page with nothing to report,
            # which is the blank-vs-`?` rule `_ink_cache.json` states for the zone
            # editor's page list — a missing verdict must not draw in the same
            # column as a clean one.
            if not saved_at:
                skipped_unstamped.append(ref)
                continue
            if saved_at < since:
                continue
        prop = json.loads(p.read_text(encoding="utf-8")).get("lines", {})
        dec = doc.get("lines", {})
        here: dict[str, int] = {}
        changed = 0
        for idx, rec in dec.items():
            before = _nfd((prop.get(idx) or {}).get("text", ""))
            after = _nfd(rec.get("text", ""))
            if before == after:
                continue
            changed += 1
            sm = difflib.SequenceMatcher(None, before, after, autojunk=False)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    continue
                key = _describe(before[i1:i2], after[j1:j2])
                here[key] = here.get(key, 0) + 1
        for key, n in here.items():
            counts[key] = counts.get(key, 0) + n
            pages.setdefault(key, set()).add(ref)
            if saved_at:
                stamps.setdefault(key, []).append(saved_at)
        top = max(here.items(), key=lambda kv: (kv[1], kv[0])) if here else ("", 0)
        by_page.append({"ref": ref, "saved_at": saved_at, "lines": len(dec),
                        "changed": changed, "top_change": top[0], "top_count": top[1]})
    changes = []
    for key, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        seen = sorted(stamps.get(key, []))
        changes.append({"change": key, "count": n,
                        # Space-joined, never a nested list: TOON collapses a record
                        # list to a header plus rows only while every cell is scalar
                        # (`emit.py`), and one list-valued cell degrades the whole
                        # table to the verbose form.
                        "pages": " ".join(sorted(pages[key])),
                        "first_seen": seen[0] if seen else "",
                        "last_seen": seen[-1] if seen else ""})
    return {"pages_read": len(by_page),
            "lines": sum(r["lines"] for r in by_page),
            "changed": sum(r["changed"] for r in by_page),
            "skipped_unstamped": " ".join(skipped_unstamped),
            "changes": changes, "by_page": by_page}


def standing(ref: str, root: Path = Path(".")) -> dict[int, dict]:
    """The proposal lines that reach `gt/ocr/` on the model's reading, `{index: record}`.

    Only under the text's `prose_stands` ruling (`layout.prose_stands`), and only a
    line that is plainly prose: no `native` form listed, no `doubt` note, and every
    letter in the prose alphabet (`detectors.prose_only`). A decision on the line
    always wins, so the editor can overrule any of them in `ocr review`.

    **Derived, never stored.** Which lines stood is a function of two tracked
    files, the proposal and the keying rules, re-derived on every call, so no
    record of it can go stale and nothing writes a model's line into
    `decision.json`, which is a human's.
    """
    from .detectors import prose_only
    from .layout import prose_stands
    if not prose_stands(root) or not proposal_path(ref, root).exists():
        return {}
    rules = keying.rules(root)
    out = {}
    for i, v in load_proposal(ref, root).items():
        if v.get("native") or v.get("class") == "doubt":
            continue
        # A line with no `text` key is one a reader touched without keying (a note
        # set on a discarded line, 1-063 l12): nothing of it stands, and reading
        # the key bare took the whole review index down.
        if "text" not in v or not prose_only(v["text"], rules):
            continue
        out[i] = {k: v[k] for k in ("text", "note", "class") if k in v}
    return out


def adjudicated(ref: str, root: Path = Path(".")) -> bool:
    """Whether the review queue is finished with this page — read off the disk.

    **A decision newer than its proposal**, or, under `prose_stands`, a page whose
    every line stands (`standing`), which by design has no `decision.json`: the
    page posts nothing and `restore` takes it on its reading. Testing the file
    alone left such a page forever undone, and the next-page picker kept handing
    it back (1-052, 2026-11-16).

    A proposal revised after its decision — a doubt the coordinator added to an
    already-reviewed line — is not finished: the picker skipped 1-029 with its
    new doubt unseen. The test is the two files' mtimes, which a checkout can
    disturb; the cost of that is a page offered again, never a write.

    A **partial** decision (`is_partial`) is not finished either: it holds only
    the lines a cross-page doubt pass ruled on, and the page-at-a-time go-over is
    still owed.
    """
    dec, prop = decisions_path(ref, root), proposal_path(ref, root)
    if dec.exists():
        if is_partial(ref, root):
            return False
        return not prop.exists() or dec.stat().st_mtime >= prop.stat().st_mtime
    return prop.exists() and len(standing(ref, root)) == len(load_proposal(ref, root))


def is_partial(ref: str, root: Path = Path(".")) -> bool:
    """Whether this page's `decision.json` holds only a doubt pass's lines.

    Written by `patch_decisions` when an issue list rules on a page that had no
    decision yet, which only a `prose_stands` text allows, and cleared by the
    page's own whole save. **Stored, not derived**, because it records which act
    wrote the file — a page whose every queued line happened to be a doubt is
    still a page nobody has looked at whole.
    """
    p = decisions_path(ref, root)
    return p.exists() and bool(_read(p).get("partial"))


def decision_drift(ref: str, root: Path = Path(".")) -> list[dict]:
    """Every decision that does not say what its `gt/ocr/` line says, `[]` if none.

    **The two are one reading in two files**: `restore` writes `gt/ocr/` from
    `decision.json`, and a revision restore writes it again from the same file. So
    a line corrected in `gt/ocr/` and not in its decision is undone by the next
    restore, silently — 23 were, by `cdc3af7b` and `d7aa647a`, found only when
    the order migration joined the two files line by line (`docs/decisions.md`, "A
    checked page's order is its file's"). The other direction is the same fault
    seen from the review side: a decision saved and never restored, so `gt/ocr/`
    does not hold what was adjudicated. This cannot say which file is the later
    act, so it reports both texts and leaves the remedy to whoever knows.

    `why` is `text` (the two differ) or `no line` (the key names no line of the
    page). A page with no `gt/ocr/` or no decision has nothing to compare. A
    line the decision does not name is no drift: under `prose_stands` it went in
    on the proposal's reading (`standing`).
    """
    from .line_order import gt_alto
    ref = norm_ref(ref)
    alto = gt_alto(ref, root)
    dec = load_decisions(ref, root)
    if not alto.exists() or not dec:
        return []
    text = {r["index"]: r["text"] for r in page_lines(alto, root, ref=ref)}
    out = []
    for i, v in sorted(dec.items()):
        if i not in text:
            out.append({"ref": ref, "line": i, "why": "no line",
                        "decision": v["text"], "gt": ""})
        elif _nfd(v["text"]) != text[i]:
            out.append({"ref": ref, "line": i, "why": "text",
                        "decision": v["text"], "gt": text[i]})
    return out


def sync_decisions(ref: str, root: Path = Path("."), commit: bool = False,
                   stamp: str | None = None) -> list[dict]:
    """Write `gt/ocr/`'s text into each decision that `decision_drift` finds
    differs, keeping what the decision read in its note, so nothing a human typed
    is lost — `ocr drift --commit`. Right only where `gt/ocr/` is the later act;
    a decision saved and not yet restored wants `ocr restore` instead, which is
    why this is never run for the caller. A `no line` row is reported and left:
    what it named is not knowable from here. Through `save_decisions`, so `.prev`
    and the journal record it. Returns the drift rows, `synced` on each."""
    import time
    rows = decision_drift(ref, root)
    fix = {r["line"]: r for r in rows if r["why"] == "text"}
    for r in rows:
        r["synced"] = commit and r["line"] in fix
    if not (commit and fix):
        return rows
    dec = load_decisions(ref, root)
    lines = {}
    for i, v in dec.items():
        if i in fix:
            was = f"gt/ocr/ corrected since; the decision read {v['text']!r}"
            note = "; ".join(x for x in (v.get("note", ""), was) if x)
            lines[i] = {"text": fix[i]["gt"], "note": note}
        else:
            lines[i] = {"text": v["text"], "note": v.get("note", "")}
    save_decisions(ref, lines, root,
                   stamp=stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    return rows


def restore_skip(ref: str, root: Path = Path("."), force: bool = False) -> str:
    """Why this page should not be restored in a sweep, or `""` to go ahead.

    One rule in one place, `predict_skip`'s shape and its reasoning: the callers
    are `--all` and the multi-ref loop, and a CLI that decided for itself would
    be a second copy of this, drifting from it the moment either changed.

    **The mtime test is what lets a sweep run at all.** `restore` refuses a target
    already holding text unless `force`, which is right for a named page — every
    page in `gt/ocr/` holds text now, so overwriting one is a deliberate act. Over
    a whole store that guard would refuse everything, so the sweep asks a sharper
    question instead: *is this decision newer than the ground truth it produced?*
    If it is not, the page has already been restored since it was adjudicated and
    there is nothing to write. If it is, the adjudication is the human's own
    latest act on that page and the sweep restores it — passing `force` on its
    behalf, which is the same intent the flag carries, established by the
    timestamps rather than by typing it.

    `force` here means the other thing `--all --force` means: ignore the mtime
    test and restore every page that has a decision at all.

    Deliberately **not** an `mtime >` on the *proposal*: a proposal is a reading,
    not an adjudication, and re-authoring one does not license a write.
    """
    dec = decisions_path(ref, root)
    if is_partial(ref, root):
        return "only the doubt pass is saved; the page review is still owed"
    # Under `prose_stands` the proposal is a licence for the lines that stand, so
    # a page whose every line stands needs no decision.json, and its proposal's
    # mtime is the act the sweep compares against.
    basis = dec if dec.exists() else None
    if basis is None:
        stood = standing(ref, root)
        if not stood:
            return "no decisions"
        waiting = len(load_proposal(ref, root)) - len(stood)
        if waiting:
            return f"no decisions, and {waiting} line(s) do not stand on the reading"
        basis = proposal_path(ref, root)
    if force:
        return ""
    target = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
    if target.exists() and target.stat().st_mtime >= basis.stat().st_mtime:
        return "ground truth is already newer than the decision"
    return ""


def restore(ref: str, root: Path, store: str,
            force: bool = False, commit: bool = False,
            reading: bool = False) -> dict:
    """Write adjudicated text into `gt/ocr/chukchi-<ref>.xml`, keeping the geometry.

    The ALTO in `store` is the skeleton: every line has exactly one `String`
    whose box mirrors the `TextLine`'s, so this only sets `@CONTENT`; nothing
    structural moves.

    **Two modes, and the returned `mode` field says which one ran.** They differ
    only in whether the geometry source and the write target are the same file,
    which is now a question of which store the caller named:

      * `restoration` — `store` is `mz/ocr/`, and `gt/ocr/` is being filled in
        from the prediction's skeleton. This is the ordinary case at the stage the
        verb runs: a page reaches adjudication with a machine reading and no
        ground truth, and this is the act that creates it.
      * `revision` — `store` is `gt/ocr/`: re-adjudicating a finished page reads
        its own geometry and writes its own text back. `--store gt` is how a
        caller says so, and `force` is required besides.

    Revision is *safe* rather than merely tolerated, and it is worth saying why,
    because "reads the file it writes" is normally a bug. `etree.parse` builds the
    whole tree in memory before anything is written; the write goes to a `.tmp`
    sibling; and the post-write verification below re-reads `src`, which the
    `tmp.replace(target)` has not yet touched. So the source is never observed
    half-written. The `mode` field exists because the operation is nonetheless a
    different act in the two cases — one reconstructs, the other edits in place —
    and a caller that cannot tell them apart cannot report honestly on either.

    Writes `gt/ocr/` by name, and reads the store it was given by name. It used to
    read through the `ocr/` view, under which the source could *silently* be the
    target — the mode had to be discovered by resolving symlinks. With every read
    naming its store, the mode is a fact the caller stated.

    `commit` gates the actual write, same contract as `normalize`'s `--convert`:
    every check below still runs and the full report — including `edits`, so a
    dry run answers "what would restore change" without needing a hand-rolled
    diff script — comes back either way, but without `commit` nothing on disk
    changes. Ground truth is the one thing in this repo an accidental write has
    already destroyed once (see CLAUDE.md, "The ground-truth loss"); a bare call
    defaulting to write was the wrong default for the same reason `normalize`'s
    was.

    Refuses rather than guesses, in these cases, because the whole point of this
    function is to put back something that was destroyed by a write nobody had to
    confirm:

      * the target already holds text, without `force`. Since the rebuild finished
        every page in `gt/ocr/` holds text, so this is now the guard that separates
        a deliberate `revision` from an accidental overwrite — `force` is how a
        caller says which it meant, and it is required for every revision.
      * the decision is a doubt pass's alone (`is_partial`): the page was never
        looked at whole, whatever its lines happen to cover.
      * any line lacks a decision. A partial restore yields ground truth with
        invisible holes, which is worse than no ground truth. Under a text's
        `prose_stands` ruling a plain prose line needs none (`standing`), and
        `stood` names each line that went in on the model's reading.
      * no human has ruled on any of the page and its scan shows print no line holds
        (`lines.missing_print`), or there is no scan to look at.
      * a line does not have exactly one `String`. Unexpected shape, so it stops.
      * any adjudicated line carries a mark on a base its licence does not cover
        (`detectors.MARK_LICENSE`, keying spec §2.6). This one catches what a human
        pass can miss rather than what it never saw: `1-073` prints the same ǰ three
        times, review corrected two and left the third, and the page read as done.
        A restore is the last point at which that is still cheap to fix.

    **`reading` is `ocr publish`: the same write with the human taken out of it**,
    into `llm/ocr/` (`readings`). The proposal supplies every line, what a human
    did rule is laid over it, and `stood` names the rest. Every mechanical refusal
    above still holds. It touches no review file and no `gt/lines/` fragment, and
    refuses a page `gt/ocr/` holds, which has nothing to publish.
    """
    ref = norm_ref(ref)
    if reading and (root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml").exists():
        raise ValueError(f"{ref}: gt/ocr/ holds this page, so it is built from "
                         "ground truth and has no reading to publish")
    if not reading and is_partial(ref, root):
        raise ValueError(
            f"{ref}: decision.json holds only the doubt pass's lines — the page "
            f"has not been reviewed whole. Go over it first: "
            f"`harness ocr review {ref}`.")
    dec = load_decisions(ref, root)
    decided = bool(dec)
    # Prose that stands on the reading fills what the human left undecided, and
    # nothing they decided: their record is laid over it, never under.
    stands = ({i: {"text": v["text"]} for i, v in load_proposal(ref, root).items()
               if "text" in v} if reading else standing(ref, root))
    stood = {i: v for i, v in stands.items() if i not in dec}
    dec = {**stood, **dec}
    if not dec:
        raise ValueError(f"no decisions for {ref}: adjudicate it first "
                         f"(harness ocr review {ref})")

    src = alto_for_lines(ref, root, store)
    tree = etree.parse(str(src))

    # **The merged view is the index space, so a correction is not a hole.** A
    # line a human drew in `ocr edit` lives in `gt/lines/` until a restore lays
    # it into `gt/ocr/`, is appended after the ALTO's last index by `page_lines`,
    # and is adjudicated in the browser like any other line — so it has a
    # decision, and that decision lands in the line this writes for it.
    # `ref` is passed explicitly here and on the verification below: `tmp` is
    # `chukchi-PP-NNN.xml.tmp`, whose stem parses as no ref, and a fold that
    # applied to one side and not the other would surface as this function
    # reporting that its own write had lost lines.
    recs = page_lines(src, root, ref=ref)

    # **A line in a DiscardZone is keyed empty, and the zone is the record of
    # why.** The edition does not transcribe it (the 1900 *Materials*' Chukchi
    # stream), so no reading or decision is asked for; one that carries text
    # there is refused, since ground truth would then hold a reading nobody
    # was meant to make.
    discarded = {r["index"] for r in recs if r["zone"] in DISCARD_ZONES}
    keyed = sorted(i for i in discarded if i in dec and dec[i]["text"].strip())
    if keyed:
        raise ValueError(
            f"{ref}: lines {keyed[:12]} lie in a DiscardZone, which is not "
            "transcribed, yet carry text. Either the zone is wrong — relabel it in "
            f"`harness zones edit {ref}` — or the text is, and comes out")
    dec = {**{i: {"text": ""} for i in discarded}, **dec}

    held = {r["index"] for r in recs}
    missing = sorted(i for i in held if i not in dec)
    if missing:
        raise ValueError(f"{ref}: {len(missing)} of {len(recs)} lines have no "
                         f"decision (indices {missing[:12]}…); refusing a partial "
                         "restore — ground truth with holes is worse than none")
    # **The converse, and it was unguarded.** A decision keyed to an index the
    # page does not have is text with no box: the write loop below iterates the
    # ALTO's lines and the correction join tests `id in index_of`, so such a key
    # was dropped in silence — adjudicated text that reached no store. It used to
    # be `proposal check`'s finding, at the reader, whose remedy it never was
    # ("that is upstream human action and not yours to correct"). The join is
    # here, so both halves of it refuse here.
    orphans = sorted(i for i in dec if i not in held)
    if orphans:
        raise ValueError(
            f"{ref}: decisions {orphans[:12]} name no line — the page holds "
            f"{len(recs)} (indices {min(held, default=0)}–{max(held, default=0)}, "
            "corrections included). "
            "A reading with no box to land in is not a reading; if it is printed "
            "matter the segmenter missed, give the band a box in `harness ocr edit` "
            "and adjudicate it there, otherwise drop the key")

    # **Print no line holds**, where the page goes in on a model's reading alone. A
    # person reviewing a page sees the line it lacks; here nobody has looked, and the
    # machine's text and the reading lack it together, so nothing else would say so.
    if reading or not decided:
        if lost := missing_print(ref, root, store):
            at = ", ".join(f"y {b['vpos']} ({b['width']}x{b['height']} px)" for b in lost[:6])
            raise ValueError(
                f"{ref}: print no line holds, at {at}{', …' if len(lost) > 6 else ''}. A "
                f"line may be missing from the text: in `harness ocr edit {ref}` give it a "
                "box, or rule what the mark is")

    rules = keying.rules(root)
    bad = [f"line {i}: {h['mark']} on {h['base']} (licensed on "
           f"{h['licensed_on']}) in {h['context']!r}"
           for i in sorted(dec) for h in unlicensed_marks(dec[i]["text"], rules)]
    if bad:
        raise ValueError(
            f"{ref}: {len(bad)} unlicensed mark(s) in the adjudicated text; "
            "refusing to write. These are sequences the notation does not contain "
            "(keying spec 2.6), not readings to weigh, so re-key them in "
            f"harness ocr review {ref}:\n  " + "\n  ".join(bad))

    target = (root / (LLM_STORE if reading else GT_STORE)
              / f"{stem_for(ref, root)}.xml")
    # The same file under the name it was given is `revision`; any other source is
    # a `restoration` from a separate store. A name test suffices now that no
    # symlink view can make two names one file.
    mode = ("reading" if reading else
            "revision" if src == target else "restoration")
    if target.exists() and not force and not reading:
        existing = sum(len(s.get("CONTENT") or "")
                       for s in etree.parse(str(target)).getroot().iter("{*}String"))
        # The fragment counts too: a corrected line's adjudicated text lives there
        # and nowhere else, so a guard that only looked at `gt/ocr/` would wave
        # through the overwrite of the one reading with no second copy.
        existing += sum(len(r["text"]) for r in _corr.load_lines(ref, root))
        if existing:
            raise ValueError(
                f"{target} already holds {existing} characters of text. Refusing to "
                "overwrite hand-keyed ground truth; pass force=True if that is "
                "genuinely what you want")

    for i, tl in enumerate(tree.iter("{*}TextLine")):
        strings = tl.findall("{*}String")
        if len(strings) != 1:
            raise ValueError(f"{ref} line {i} ({tl.get('ID')}) has {len(strings)} "
                             "String elements, expected exactly 1 — not guessing")

    # **The page is written in the order it is read** (`line_order`): a `gt/`
    # source is already in it, an `mz/` one is laid out in the order geometry
    # gives, which the adjudicator reviewed it in. Each correction the source
    # folds from `gt/lines/` becomes a line of the file, the text adjudicated
    # into it, and leaves the fragment on commit. Joined by `@ID`, never by
    # position: a correction's id was minted once and travels with it.
    # A reading keeps the source's own line order, so an index names one line in
    # the proposal, the queue and the page alike; its reading order is geometry's.
    laid = sorted(recs, key=lambda r: r["index"]) if reading else recs
    lay_out(tree, laid, {r["line_id"]: _nfd(dec[r["index"]]["text"]) for r in recs})
    order = [r["line_id"] for r in recs]

    # Always written to a scratch path and verified from there — `commit` only
    # gates the final `tmp.replace(target)` below, so dry-run and real-write share
    # one code path rather than a preview implementation drifting from the real one.
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = tmp_for(target)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", standalone=None)

    # Verify against the source rather than trusting the write: geometry identical,
    # text exactly what was adjudicated.
    a = page_lines(src, root, ref=ref)
    b = page_lines(tmp, root, ref=ref)
    # **Length first, and then `strict`.** Bare `zip` stops at the shorter side, so
    # a write that dropped a line would have been verified over the common prefix
    # and reported clean — a check that cannot see the one failure this repo has
    # already paid for twice, sitting inside the function whose whole job is to
    # verify the write. Ruff's B905 found it; the count guard is what gives the
    # failure a message, and `strict=True` is what makes the guard impossible to
    # drift away from.
    if len(a) != len(b):
        raise ValueError(
            f"{ref}: the written page has {len(b)} lines where the source has "
            f"{len(a)} — the write lost or gained lines and was not committed")
    # Position by position, since the order is part of what was written: the same
    # line at each, with the same box. A correction's block is its own in the
    # fragment and the page's once laid in, so it is not compared.
    geom = ("line_id", "hpos", "vpos", "width", "height", "baseline", "points")
    drift = [x["index"] for x, y in zip(a, b, strict=True)
             if any(x[k] != y[k] for k in geom)
             or (x["src"] == "alto" and x["block_id"] != y["block_id"])]
    if [y["line_id"] for y in b] != order:
        drift.append("order")
    wrong = [x["index"] for x, y in zip(a, b, strict=True)
             if y["text"] != _nfd(dec[x["index"]]["text"])]
    # `edits` names what changed, not just how many lines did — "edited_by_human: 2"
    # used to be the whole answer, and finding out *what* meant hand-rolling a
    # proposal-vs-decision diff script each time. `load_proposal` can be missing a
    # line decisions has (a line added after the proposal was authored, in theory),
    # so `.get` rather than assuming symmetry.
    prop = load_proposal(ref, root)

    # **Computed against the proposal, not read off the decision's `edited` flag.**
    # The flag is the review server's own bookkeeping, written when a box changes
    # under a human's hands; the proposal is the record the diff is *defined*
    # against. Where the two can disagree, the derived one has to win, and they can:
    # a decision revised through `proposal replace --path` — which is how a ruling
    # about a whole class of lines gets applied across pages — changes `text` and
    # leaves the flag false, so the page reported `edited_by_human: 0` while
    # carrying three corrections. `edits` is the error profile this pass exists to
    # produce, so a silent zero there is worse than a wrong glyph.
    #
    # It also fixes the other direction, which nobody had noticed: a line the
    # adjudicator retyped identically carried the flag and appeared as an edit
    # whose two sides were the same string.
    def _changed(i, v) -> bool:
        if i in discarded:
            return False         # keyed empty by the zone, not by anyone's hand
        if i not in prop:
            return True          # arrived from somewhere the proposal has no line for
        return _nfd(prop[i]["text"]) != _nfd(v["text"])

    edits = [{"line": i, "proposal": prop[i]["text"] if i in prop else "(gone from proposal)",
             "decision": v["text"]}
            for i, v in sorted(dec.items()) if _changed(i, v)]
    # Reported separately, and **not** folded into `edits`, because a note is not
    # an edit and the commonest note is on a line whose text nobody changed —
    # `2-036`'s speck was ruled "ink smudge" and left empty, so it is invisible to
    # any list keyed on `edited`. That was the whole defect: the adjudicator's
    # ruling lived in decision.json and appeared in no report about the page.
    # Its own table rather than a column on `edits` keeps one key set per table
    # (a ragged list degrades to the verbose nested form — see emit.py) and keeps
    # `edited_by_human` meaning what it has always meant.
    notes = [{"line": i, "note": v["note"]}
             for i, v in sorted(dec.items()) if v.get("note")]

    # The review files are keyed to the order the page was reviewed in, and the
    # page is now in the order it is read: each key moves with its line.
    old: list[str | None] = [None] * (max(held, default=-1) + 1)
    for r in recs:
        old[r["index"]] = r["line_id"]
    folded = [r["line_id"] for r in recs if r["src"] == "corr"]
    report = {"path": str(target), "source": str(src), "mode": mode,
              "lines": len(recs), "corrections": len(folded),
              "chars": sum(len(_nfd(v["text"])) for v in dec.values()),
              "geometry_drift": drift, "text_mismatch": wrong,
              "edited_by_human": len(edits), "edits": edits,
              "noted": len(notes), "notes": notes, "stood": sorted(stood),
              "rekeyed": 0, "commit": commit}
    if not commit:
        tmp.unlink()
        return report
    if drift or wrong:
        tmp.unlink()
        raise ValueError(f"{ref}: the written page does not read back as adjudicated "
                         f"(geometry or order at {drift[:6]}, text at {wrong[:6]}); "
                         "nothing was committed")
    tmp.replace(target)
    if reading:
        return report
    # Ground truth supersedes the published reading, whose text the proposal keeps.
    (root / LLM_STORE / target.name).unlink(missing_ok=True)
    keys = rekey(ref, root, old, order, commit=True)
    report["rekeyed"] = keys["decision"] + keys["proposal"] + keys["covered_by"]
    # The fragment last: its lines are the file's now. Any it holds that this
    # restore did not fold stay staged.
    if folded:
        rest = [{k: b[k] for k in ("id", "x0", "y0", "x1", "y1", "text")}
                for b in _corr.load_lines(ref, root) if b["id"] not in folded]
        _corr.save_lines(ref, rest, root, withdraw=not rest)
    return report


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def _edit_jump_inner(idxs: list[int]) -> str:
    """The 'Edited lines' jump-list body, for the initial server render. `save()`'s
    JS rebuilds the same markup client-side after each save, so the list stays
    current without a reload.

    Held to `review.js`'s `rebuildEditJump` by
    `test_review_session.test_the_edit_jump_markup_is_the_same_on_both_sides`.
    This used to say "keep the two in sync if this format changes" and rest on
    somebody doing so; a divergence is silent by construction, since both sides
    look right alone and the list only stops matching itself across a save.
    """
    if not idxs:
        return "<b>Edited lines:</b> none yet"
    return "<b>Edited lines:</b> " + " ".join(f"<a href='#l{i}'>{i}</a>" for i in idxs)


# **Brill first, because this is a Brill book.** The Memoirs are set in the house
# face the Brill typeface was drawn from, so a reviewer scanning the crop against
# the entry is comparing two renderings of one design rather than translating
# between two — which is the whole ergonomic question here, the crop and the box
# sitting one above the other. It carries the entire inventory, laryngeals and
# dots-below included, and is free from the publisher.
#
# DejaVu Serif stays as the fallback and keeps its old argument: its single-storey
# `g` has a short descender, so a U+0323 under the bowl stays legible where a
# tighter face crowds it. That is the one thing Brill is worse at, and it is worth
# knowing when a dot is the question — which is why the face is now a knob and not
# a constant.
#
# **No webfont, deliberately.** These are locally installed, and a CSS reference to
# a remote font can silently substitute a face that lacks a glyph, which is the
# same class of failure as a terminal showing a box: the text looks fine and is
# not what it says.
DEFAULT_FONT = "Brill"
_FALLBACK = "'DejaVu Serif', 'Charis SIL', 'Noto Sans', sans-serif"

# **24px, set by looking at it.** The entry text is what a reviewer reads for an
# hour, against a crop of type printed at 300 dpi, and Brill runs small for its em
# — so the size that was comfortable in a UI serif is not the size that is
# comfortable here. This is the value the steppers arrived at in use, not a
# default carried over from a face nobody is reading in any more.
DEFAULT_FONT_SIZE = 24
DEFAULT_BOX_LINES = 1


def font_stack(font: str | None = None) -> str:
    """The CSS stack: the chosen face, then the standing fallbacks.

    Prepended rather than replacing, so a name that is not installed degrades to a
    readable page instead of the browser's default serif — a font that silently
    did not load is exactly the failure this view cannot afford.
    """
    name = (font or DEFAULT_FONT).strip()
    # **Confined to what a CSS family name can hold**, because the result is
    # interpolated into a `<style>` block and marked safe there — it has to be,
    # since the quotes a stack needs would otherwise be escaped into `&#39;` and
    # the whole declaration silently ignored, leaving the reviewer comparing a
    # Brill crop against the browser's default serif with nothing to say so.
    # Sanitising here rather than escaping there is the narrower fix: a family
    # name has no legitimate use for `<`, `;` or a newline.
    name = re.sub(r"[^\w \-'\"]", "", name).strip()
    if not name:
        return _FALLBACK
    quoted = name if name.startswith(("'", '"')) else f"'{name}'"
    # A face already in the fallbacks is promoted, not repeated: CSS ignores the
    # duplicate, but a stack naming one family twice reads as a bug to whoever
    # next opens the page source.
    rest = [f for f in _FALLBACK.split(", ") if f.strip("'\"") != quoted.strip("'\"")]
    return ", ".join([quoted, *rest])


def kbd_context(root: Path) -> dict:
    """The insertion palette and the key bindings, shared by every page that offers
    them: `{"palette": [...], "kbd_keys": {key: glyph}}`, from the text's `keyboard`.

    Factored when the issue list became a second such page: the two pages differ
    in what they show *about* a line, and not at all in what a keyboard can put
    into one, so a second copy would have been a second inventory to keep true.
    """
    kb = keyboard(root)
    # First binding wins, so a glyph bound twice shows the key the file names first.
    binding: dict[str, str] = {}
    for k, g in kb["keys"].items():
        binding.setdefault(g, k)
    palette = []
    for label, glyphs in kb["palette"]:
        keys = []
        for g in glyphs:
            combining = len(g) == 1 and unicodedata.category(g) == "Mn"
            keys.append({
                "glyph": g, "key": binding.get(g, ""),
                "combining": combining,
                "shown": ("◌" + g) if combining else g,
                "tip": codepoints(g) + (" — attaches to the character before "
                                        "the caret" if combining else ""),
            })
        # `glyphs`, not `keys`: Jinja resolves `grp.keys` to the dict *method*
        # before it looks for the key, so the palette group would silently
        # iterate a bound method. Same trap as `row.items` in the entity card —
        # named around rather than worked around, because the next person adding
        # a group would hit it too.
        palette.append({"label": label, "glyphs": keys})
    return {"palette": palette, "kbd_keys": kb["keys"]}


def _native_status(ref: str, prop: dict, root: Path) -> dict[int, list[dict]]:
    """Each listed native form's standing against the ratified corpus, per line:
    `{line: [{form, status, pages, near, parts}]}`. `status` is `seen`, `near` or
    `new` (`lookup.standing_of`), or `parts` for a hyphened compound new whole
    whose every part is ratified elsewhere (`lookup.parts_standing`).

    **Never this page's own say-so.** Once a page is restored its forms are in the
    index, so a form ratified only here would read *seen*. It is *new* unless some
    other page sets it, and a near miss counts only another page's spelling. The
    index is the server's cached one (`web.stores.native`), so a page render does
    not walk the corpus.
    """
    from .lookup import parts_standing, standing_of
    from .marks import HandleTableError, MarksConfigError
    from .web.stores import native
    try:
        idx = native(root)
    except (HandleTableError, MarksConfigError):
        return {}
    cp = _counterparts(ref, root)
    whole = _broken_natives(prop)
    out: dict[int, list[dict]] = {}
    for i, v in prop.items():
        forms = unicodedata.normalize("NFD", v.get("native") or "").split()
        for f in forms:
            s = _standing_whole(whole[(i, f)], root, idx) if (i, f) in whole \
                else standing_of(f, root, idx)
            others = [r for r in s["refs"] if r != ref]
            near = [n for n in s["near"] if any(r != ref for r in n["refs"])]
            status = ("seen" if s["status"] == "seen" and others
                      else "near" if near else "new")
            # A compound new whole may have every part ratified elsewhere: said so,
            # with each part's ratified spelling, and never raised to *seen*.
            parts = (parts_standing(f, root, idx, exclude=ref)
                     if status == "new" else None)
            if parts:
                status = "parts"
            out.setdefault(i, []).append({
                "form": f, "status": status, "pages": len(others),
                "near": "; ".join(f"{n['form']} ({n['pages']} p.)" for n in near),
                "parts": " + ".join(
                    p["spellings"][0]["form"] + ("" if p["spellings"][0]["exact"] else " ≠")
                    for p in parts or []),
                **cp(f)})
    return out


def _broken_natives(prop: dict) -> dict[tuple, tuple[str, str]]:
    """The halves of a native form the compositor broke across a line end, each
    mapped to the pair: `{(line, half): (head, tail)}`, the head keeping its `-`.

    A half is never a ratified form on its own (`Му-` / `łу́wђі` on 1-284 l8–9),
    so it is judged as the whole. A pair is a listed form ending `-` that is its
    line's last word, and the next non-empty line's first listed form that is
    that line's first word — the reader listed both, as the contract asks."""
    def words(text: str) -> list[str]:
        return [w.strip(".,;:!?«»„“”‚‘’()[]") for w in text.split()]
    keys = sorted((k for k, v in prop.items() if (v.get("text") or "").strip()),
                  key=lambda k: int(k))
    out: dict[tuple, tuple[str, str]] = {}
    for a, b in zip(keys, keys[1:], strict=False):
        na = unicodedata.normalize("NFD", prop[a].get("native") or "").split()
        nb = unicodedata.normalize("NFD", prop[b].get("native") or "").split()
        ta = words(unicodedata.normalize("NFD", prop[a]["text"]))
        tb = words(unicodedata.normalize("NFD", prop[b]["text"]))
        if not (na and nb and ta and tb):
            continue
        head, tail = na[-1], nb[0]
        if head.endswith("-") and ta[-1] == head and tb[0] == tail:
            out[(a, head)] = out[(b, tail)] = (head, tail)
    return out


def _standing_whole(pair: tuple[str, str], root: Path, idx: dict) -> dict:
    """A rejoined broken form's standing: as ratified mid-line, without the
    compositor's hyphen, else as ratified broken, with it (`lookup.search` asks
    both). An exact answer wins over a near one."""
    from .lookup import standing_of
    head, tail = pair
    joined = standing_of(head[:-1] + tail, root, idx)
    if joined["status"] == "seen":
        return joined
    hyphened = standing_of(head + tail, root, idx)
    return hyphened if hyphened["status"] == "seen" else joined


def _counterparts(ref: str, root: Path):
    """A function from a native form to its counterpart fields for the review
    page (`counterpart.match`): `cp` is `exact`, `near` or empty, with the other
    text's form, its pages and its line, and `cp_seen` when this page's reader
    was shown that form before keying (`counterpart.shown`, the verb's own log).

    **Seen is not evidence.** The editor allowed readers the counterpart before
    keying (2026-11-16) on condition that it is recorded: a reading that agrees
    with a counterpart its reader saw agrees by construction, so the page says so
    instead of showing the agreement as a check that passed.
    """
    from . import counterpart as cpm
    try:
        t = cpm.table(root)
    except cpm.CounterpartError:
        t = None
    if t is None:
        return lambda f: {}
    try:
        oidx = cpm.other_index(root, t)
    except (OSError, ValueError):
        return lambda f: {}
    seen = cpm.shown(ref, root)

    def fields(f: str) -> dict:
        m = cpm.match(f, root, t, oidx)
        gloss = "; ".join(f"{g['element']} “{g['gloss']}”" for g in m["glosses"])
        if m["status"] == "none":
            return {"cp": "", "cp_gloss": gloss}
        top = m["matches"][0]
        return {"cp": m["status"], "cp_form": top["form"], "cp_pages": top["pages"],
                "cp_line": top["line"], "cp_part": top["part"], "cp_gloss": gloss,
                "cp_seen": any(x["form"] in seen for x in m["matches"])}
    return fields


def ocr_source(path: Path, store: str) -> str:
    """What the machine reading under each line is, as the page labels it — read
    off the file's own provenance, never assumed. The label was once the literal
    `catmus`, true of *The Chukchee*'s `ocr predict` and false of the *Materials*,
    whose `mz/ocr/` is the source PDF's text layer (`ocr import`)."""
    if store == "gt":
        return "gt"
    from .provenance import read_producers
    models = [p for p in read_producers(path) if p.kind == "model"]
    if not models:
        return "mz, producer unrecorded"
    p = models[-1]   # the reader, not the segmenter that fed it
    return (Path(p.model).stem if p.model and p.model.endswith(".mlmodel")
            else p.label)


def page_context(ref: str, root: Path,
                 store: str, crops: Path | None = None,
                 queue: list[dict] | None = None,
                 scan_href: str | None = None,
                 crop_base: str = "crops",
                 font: str | None = None, font_size: int | None = None,
                 box_lines: int | None = None) -> dict:
    """Everything one ref's review page needs, as data.

    `queue` is the session's other pages — `[{"ref", "done"}, …]` in the order the
    reviewer asked for them — and it only ever adds a nav strip and changes what
    the Done button says. A one-page session passes `None` and gets neither: a
    nav bar over a queue of one is furniture that says "there is somewhere else
    to be" when there is not. The queue is a frame around this, never a mode
    inside it.

    Everything below the strip is about one ref, because a review *is* one page
    at a time and pretending otherwise is how a reviewer keys 1-073's text into
    1-151's fields (see the session-restore guard). Pages are reached by
    navigation, never merged into one document.

    **The unit is the line, not the span.** An earlier version grouped by
    substitution class on the grounds that glyphs are 3.3% of characters, but that
    measures the wrong cost: the expensive act is re-orienting to a different line,
    not reading the characters in a line you already have open. Since 44% of lines
    need some attention, those lines get opened regardless, and once open the rest
    of the line is nearly free. Span-grouping also scattered one line's corrections
    across the queue, so their sum could not be seen.

    **Every line is listed**, including the ones CATMuS agrees with: agreement
    about ASCII is weak evidence and it has no vote on a glyph whatsoever, so
    agreement only sets emphasis.

    **`crop_base` is why the crops are no longer base64.** They are files on disk
    under `review/<ref>/crops/`, and they were inlined into a `<style>` block —
    311 KB on 1-021, re-sent uncached on every navigation — because the old
    handler had exactly one image route and no way to *address* one. Served, it
    is a URL; written by `--html`, it is the relative path from the page to the
    directory beside it, which works straight off the filesystem.
    """
    from PIL import Image

    from .lines import write_line_crops
    ref = norm_ref(ref)
    crops = crops or crops_dir(ref, root)
    # A DiscardZone line is not transcribed: not shown, never posted, and keyed
    # empty by `restore`.
    recs = {r["index"]: r for r in write_line_crops(ref, crops, root, store)
            if r.get("zone") not in DISCARD_ZONES}
    # Reading order, not index order. `recs` is keyed by `index` because that is the
    # identity the client submits and `save_decisions` stores under; but iterating
    # `sorted(recs)` would walk the *segmenter's* order, which is not reading order on
    # 18 of the 20 restored pages — a running head lands mid-sequence, a folio last.
    order = sorted(recs, key=lambda i: recs[i]["y_rank"])
    prop = load_proposal(ref, root)
    saved = load_decisions(ref, root)
    spans = page_spans(ref, root, store)
    summ = summary(spans, len(recs))

    # Computed over the text on screen — saved edits included — not over the
    # proposal alone, so a glyph the reviewer has just typed flags its line at once.
    rules = keying.rules(root)
    t1 = {idx: tier1_glyphs(_nfd((saved.get(idx) or prop[idx])["text"]), rules)
          for idx in order if idx in prop}
    t1 = {k: v for k, v in t1.items() if v}

    # **Under `prose_stands` the editor's queue is what does not stand**, and the
    # rest is shown but never posted: a save writes what the page sends into
    # `decision.json`, which is a record of human acts, so a prose line sent with
    # it would claim a ruling nobody made. Each queued line says why it is queued —
    # its native forms, its doubt, or letters outside the prose alphabet — and the
    # tier-1 walk walks exactly these. A line already decided is the editor's, and
    # shows as theirs. `standing` is `{}` for a text without the ruling.
    from .layout import prose_stands
    stands_on = prose_stands(root)
    stands = standing(ref, root)
    if stands_on:
        t1 = {}
        for idx in order:
            if idx not in prop or (idx in stands and idx not in saved):
                continue
            mine = prop[idx]
            t1[idx] = (mine.get("native")
                       or ("doubt" if mine.get("class") == "doubt" else "")
                       or ("decided" if idx in saved else "not plain prose"))
    native_status = _native_status(ref, prop, root) if stands_on else {}

    # Default is the on-disk relative path, computed rather than spelled, so the
    # `--html` file works opened straight off the filesystem; the server overrides
    # it with a route, since a browser will not follow file:// from an http origin.
    if scan_href is None:
        scan_href = os.path.relpath(raster_path(ref, root),
                                    html_path(ref, root).parent)

    edited_now = [idx for idx in order if idx in prop and idx in saved
                  and _nfd(saved[idx]["text"]) != _nfd(prop[idx]["text"])]

    differing = {s["index"] for s in spans}
    lines = []
    for idx in order:
        rec = recs[idx]
        # A line in the ALTO with no proposal entry used to be skipped in silence,
        # which is the same class of defect as a hole in ground truth: the queue
        # rendered as complete while a line was unreachable. It happens for real —
        # a line recovered in `ocr edit` has geometry before it has any reading.
        # Render it empty and say so.
        mine = prop.get(idx) or {"text": ""}
        proposed = _nfd(mine["text"])
        # Saved work wins on reload, so a session can be resumed. The proposal is
        # still what `edited` is measured against, server-side.
        full = _nfd(saved[idx]["text"]) if idx in saved else proposed
        agree = idx not in differing
        glyphs = t1.get(idx, "")
        stood = idx in stands and idx not in saved
        # An unclassed note still counts as noted — the undimming is the reader's
        # to earn by writing anything at all, and the class only decides which
        # badge it wears.
        nclass = (mine.get("class") or "note") if mine.get("note") else ""
        if nclass not in NOTE_CLASSES:
            nclass = "note" if nclass else ""
        # **Derived, never asserted.** A line whose glyphs came out of ratified
        # ground truth rather than off this raster is a claim about provenance, and
        # the reader making the claim is the last party who should get to decide
        # whether it shows.
        typed = mine.get("as_typed", "")
        path = Path(rec["crop"])
        # `.size` reads the header only, so this is a stat rather than a decode.
        w, ht = Image.open(path).size
        # Full column width. Never upscaled past 1:1 — a magnified bitonal crop
        # invents smoothness, and the reviewer should see the raster it is.
        scale = min(1.0, 1040 / w)
        lines.append({
            "idx": idx,
            "cls": ("ln" + (" agree" if agree else "") + (" t1" if glyphs else "")
                    + (" noted" if nclass or typed else "")
                    + (" stands" if stood else "")),
            "stands": stood, "native": mine.get("native", ""),
            "native_status": native_status.get(idx, []),
            "line_id": rec["line_id"], "glyphs": glyphs, "typed": typed,
            "typed_html": HANDLE.sub(lambda m: f"<b>{_esc(m.group(0))}</b>",
                                     _esc(typed)) if typed else "",
            "has_proposal": idx in prop,
            # Off `src` rather than off the id's spelling: a recovered line is one
            # the merge added from `gt/lines/`, a fact the record already carries.
            "recovered": rec.get("src") == "corr",
            "agree": agree, "edited": full != proposed,
            "crop": f"{crop_base}/{path.name}",
            "w": round(w * scale), "h": round(ht * scale),
            "full": full, "proposed": proposed,
            "marks": codepoints("".join(dict.fromkeys(notable(full, rules)))),
            "catmus": rec["text"], "note": mine.get("note", ""), "nclass": nclass,
            "extra": [(k, mine[k]) for k in ("resolved", "corrected")
                      if mine.get(k)],
            "hnote": (saved.get(idx) or {}).get("note", ""),
        })

    # Is there another page waiting after this one? Only pages *other* than this
    # one count: re-opening a page already marked done and pressing Done again
    # must not claim there is somewhere to go when this was the last of them.
    pending = [q["ref"] for q in (queue or [])
               if q["ref"] != ref and not q["done"]]
    return {
        "ref": ref, "summ": summ, "t1": t1, "lines": lines,
        "source": ocr_source(alto_for_lines(ref, root, store), store),
        "queue": queue or [], "done_n": sum(1 for q in (queue or []) if q["done"]),
        "scan_href": scan_href,
        "edit_jump": _edit_jump_inner(edited_now),
        "done_label": f"Done → next ({len(pending)} left)" if pending else "Done",
        "done_title": ("save, mark this page adjudicated, and open the next one"
                       if pending else "save if needed, then stop the server"),
        "type": {"font": font_stack(font),
                 "size": int(font_size or DEFAULT_FONT_SIZE),
                 "box_lines": max(1, int(box_lines or DEFAULT_BOX_LINES))},
        "stands_on": stands_on,
        "n_stand": sum(1 for ln in lines if ln["stands"]),
        **kbd_context(root),
    }


def summary(spans: list[dict], n_lines: int) -> dict:
    """Counts worth having before deciding whether to open the queue at all."""
    lines_with = {s["index"] for s in spans}
    return {
        "lines": n_lines,
        "lines_identical": n_lines - len(lines_with),
        "spans": len(spans),
        "classes": len({(s["catmus"], s["claude"]) for s in spans}),
        "non_ascii_spans": sum(1 for s in spans if "non_ascii" in s["classes"]),
        "inventory_spans": sum(1 for s in spans if "inventory" in s["classes"]),
        "lookalikes_in_proposal": sum(
            1 for s in spans if "lookalike_in_proposal" in s["classes"]),
    }


# ---------------------------------------------------------------------------
# Issue lists: a worklist of individual lines, across pages, on one document.
#
# **This is the one place the "one page at a time" rule is deliberately broken,
# and the guards below are the price.** `page_context` says why the rule exists:
# a field belonging to a page other than the one the reviewer thinks they are
# keying is this pass's oldest and worst failure, and the incident behind it was
# Firefox restoring textarea values *by position* after a crash. Naming the ref
# in the payload — the `Save.ref` guard — does not catch that, because a
# positional refill lands in fields whose server-rendered labels never moved.
#
# So a distributed page carries two guards a single-ref page does not need:
#
#   * **all-or-nothing, and the unit is the ruling.** Every listed line must
#     arrive carrying a note. The text is pre-filled and most lines will not need
#     it changed — "that's fine" is the commonest outcome of looking — so a page
#     that demanded a text edit per field would be asking for the wrong thing.
#     What a flagged line owes is a verdict, and a flag with no verdict is the
#     open question this mode exists to close.
#   * **prior-text.** Each field carries the text the server sent for it, and a
#     save whose prior no longer matches the store is refused. A positional
#     refill changes the priors, which is exactly the signal the incident had no
#     way to produce.
#
# And it patches only: a ref with no `decision.json` is refused, because merging
# a few edited lines over a proposal would ratify every *unlisted* line as
# accepted-unread. That is `docs/decisions.md`'s "an empty list meant delete
# everything" in a new costume — the payload says a little and the write would
# mean a lot.
#
# **Except under `prose_stands`, where it runs first.** There a decision holds
# only the lines a human ruled on and never the prose, so a file of just the
# listed lines claims nothing about the unlisted ones. It is written `partial`
# (`is_partial`), which keeps the page open in the page-at-a-time queue and
# keeps `restore` off it until that go-over posts it whole. That order is the
# *Materials*' standing procedure: the doubts across a batch first, each with
# its own question, then each page in its natural flow (the editor,
# 2026-11-21) — a doubt indexed into the middle of a page is one the reviewer
# has to carry in memory while reading everything else.
# ---------------------------------------------------------------------------

ISSUE = re.compile(r"^(?P<ref>\d+-\d+)\s*:\s*(?P<index>\d+)\s+(?P<issue>\S.*)$")


def parse_issues(text: str) -> list[dict]:
    """`PP-NNN:LINE  what is wrong with it`, one per line.

    Blank lines and `#` comments are skipped, so a list can be pasted with the
    heading a person wrote it under. The issue text is **required**: a worklist
    entry that does not say what to look at is a line number, and the reviewer
    already had those.

    Refused on a duplicate `ref:line`, because two entries for one field would
    render two boxes writing to the same place, and the second would silently win.
    """
    items: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for n, raw in enumerate(text.splitlines(), start=1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        m = ISSUE.match(s)
        if not m:
            raise ValueError(
                f"line {n}: {raw.strip()!r} is not `PP-NNN:LINE issue text` — "
                f"a ref, a colon, the line index, then what to look at")
        ref, idx = norm_ref(m["ref"]), int(m["index"])
        if (ref, idx) in seen:
            raise ValueError(f"line {n}: {ref}:{idx} is listed twice — "
                             f"one entry per line, or the second overwrites the first")
        seen.add((ref, idx))
        items.append({"ref": ref, "index": idx, "issue": m["issue"].strip()})
    if not items:
        raise ValueError("no issues in the list — expected `PP-NNN:LINE issue text`")
    return items


def _text_now(idx: int, prop: dict, saved: dict) -> str:
    """What the store holds for a line: the adjudicated text where there is one,
    the proposal otherwise. The same precedence the single-ref page uses, and the
    value the prior-text guard is taken against."""
    if idx in saved:
        return _nfd(saved[idx]["text"])
    return _nfd(prop[idx]["text"]) if idx in prop else ""


def issues_context(items: list[dict], root: Path,
                   store: str, crop_base: str = "crops",
                   font: str | None = None, font_size: int | None = None,
                   box_lines: int | None = None) -> dict:
    """One document: every listed line, each with a context line either side.

    The context lines are read-only and are there for the questions a crop cannot
    answer alone — whether a wrap took a hyphen, whether a quote opened on the
    line above. They are **neighbours in reading order**, not in index order:
    `write_line_crops` gives the segmenter's order, and on most restored pages
    that puts a running head mid-sequence.

    A listed line the store has no record of is rendered as a refusal rather than
    an empty box, and it is reported before the socket is bound — see the CLI.
    """
    from PIL import Image

    from .layout import prose_stands
    from .lines import write_line_crops
    stands_on = bool(prose_stands(root))
    blocks, missing = [], []
    cache: dict[str, tuple] = {}
    for it in items:
        ref = it["ref"]
        if ref not in cache:
            recs = {r["index"]: r
                    for r in write_line_crops(ref, crops_dir(ref, root),
                                              root, store)}
            order = sorted(recs, key=lambda i: recs[i]["y_rank"])
            prop_ = load_proposal(ref, root)
            # The page review's account of each native form (`page_context`),
            # so a flagged line says which of its words are the question and how
            # each stands against the ratified corpus.
            cache[ref] = (recs, order, prop_, load_decisions(ref, root),
                          _native_status(ref, prop_, root) if stands_on else {},
                          ocr_source(alto_for_lines(ref, root, store), store))
        recs, order, prop, saved, nstat, source = cache[ref]
        idx = it["index"]
        if idx not in recs:
            missing.append(f"{ref}:{idx}")
            continue
        at = order.index(idx)
        rec = recs[idx]
        path = Path(rec["crop"])
        w, ht = Image.open(path).size
        scale = min(1.0, 1040 / w)
        text = _text_now(idx, prop, saved)
        mine = prop.get(idx) or {}
        typed = mine.get("as_typed", "")
        blocks.append({
            "ref": ref, "idx": idx, "issue": it["issue"],
            "field": f"{ref}:{idx}",
            "before": ({"idx": order[at - 1],
                        "text": _text_now(order[at - 1], prop, saved)}
                       if at > 0 else None),
            "after": ({"idx": order[at + 1],
                       "text": _text_now(order[at + 1], prop, saved)}
                      if at + 1 < len(order) else None),
            "text": text,
            # The value the save is checked against. Rendered into the field so a
            # refill that moves text between boxes moves the *text* and not this.
            "prior": text,
            "crop": f"{crop_base}/{ref}/{path.name}",
            "w": round(w * scale), "h": round(ht * scale),
            "note": (prop.get(idx) or {}).get("note", ""),
            # The badge the single-page view has shown since notes gained classes.
            # Absent here until the caption pass needed the same head, which is
            # the ordinary way a shared template's two callers drift: the field
            # existed in the store and only one renderer asked for it.
            "nclass": (prop.get(idx) or {}).get("class", ""),
            "hnote": (saved.get(idx) or {}).get("note", ""),
            "marks": codepoints("".join(
                dict.fromkeys(notable(text, keying.rules(root))))),
            # The fields `review/_native.html` reads, named as `page_context`
            # names them.
            "native": mine.get("native", ""), "native_status": nstat.get(idx, []),
            "glyphs": (mine.get("native")
                       or ("doubt" if mine.get("class") == "doubt" else "")),
            "typed": typed,
            "typed_html": HANDLE.sub(lambda m: f"<b>{_esc(m.group(0))}</b>",
                                     _esc(typed)) if typed else "",
            "extra": [(k, mine[k]) for k in ("resolved", "corrected")
                      if mine.get(k)],
            "catmus": rec["text"], "source": source,
        })
    return {"blocks": blocks, "missing": missing, **kbd_context(root),
            "stands_on": stands_on,
            "refs": list(dict.fromkeys(b["ref"] for b in blocks)),
            "count": len(blocks),
            "font": font or DEFAULT_FONT,
            "font_size": font_size or DEFAULT_FONT_SIZE,
            "box_lines": box_lines or DEFAULT_BOX_LINES}


def patch_decisions(edits: list[dict], root: Path = Path("."),
                    stamp: str | None = None) -> list[dict]:
    """Overlay edited lines onto existing adjudications, one write per ref.

    `edits` is `[{"ref", "index", "text", "prior", "note"}, …]` and must be
    **complete** against the list the page was built from; the caller checks that,
    because only the caller knows what was listed. Everything here is the store's
    half:

    * a ref with no `decision.json` is refused — this patches adjudications, it
      does not make them — unless the text carries `prose_stands`, where the
      listed lines become a `partial` decision and nothing else is written (the
      section header says why that is honest there), or `readings_publish`,
      whose unlisted lines publish as the model's and claim nobody;
    * a line whose `prior` no longer matches the store is refused, naming both, so
      a stale tab or a positionally-refilled form fails loudly instead of writing;
    * the write goes through `save_decisions` with the ref's **whole** line set, so
      `restore`'s "refuses on any missing line" stays true and `edited` is still
      computed against the proposal rather than against what the page believed.

    Nothing is written until every ref has passed, so a bad entry on the second
    page cannot leave the first already patched.
    """
    by_ref: dict[str, list[dict]] = {}
    for e in edits:
        by_ref.setdefault(norm_ref(e["ref"]), []).append(e)

    from .layout import prose_stands, readings_publish
    first_pass_ok = bool(prose_stands(root) or readings_publish(root))

    planned = []
    for ref, group in by_ref.items():
        saved = load_decisions(ref, root)
        has_file = decisions_path(ref, root).exists()
        if not has_file and not first_pass_ok:
            raise ValueError(
                f"{ref} has no decision.json — an issue list patches an "
                f"adjudicated page and cannot make one. Saving here would write "
                f"the proposal's text for every line nobody listed, which reads "
                f"downstream as a human having accepted them. Adjudicate the page "
                f"first: `harness ocr review {ref}`.")
        # A first pass, or a second doubt pass over one: the file holds only what
        # a doubt pass ruled, so a listed line it lacks is added, not refused.
        partial = not has_file or is_partial(ref, root)
        prop = load_proposal(ref, root)
        lines = {str(i): {"text": _nfd(v["text"]),
                          **({"note": v["note"]} if v.get("note") else {})}
                 for i, v in saved.items()}
        for e in group:
            idx = int(e["index"])
            if idx not in saved and not (partial and idx in prop):
                raise ValueError(
                    f"{ref}:{idx} is not in that page's decision — "
                    f"it holds {len(saved)} line(s)")
            have = _text_now(idx, prop, saved)
            prior = _nfd(e.get("prior", ""))
            if have != prior:
                raise ValueError(
                    f"{ref}:{idx} changed under this page since it was built. "
                    f"The store holds {have!r}; the form was filled against "
                    f"{prior!r}. Nothing was written — reload the issue list and "
                    f"redo this line, rather than overwriting a save you have "
                    f"not seen.")
            note = _nfd(e.get("note", "")).strip()
            if not note:
                raise ValueError(
                    f"{ref}:{idx} arrived with no note. A flagged line owes a "
                    f"ruling — including 'looked, it is fine', which is a finding "
                    f"and not a non-answer. Nothing was written.")
            # The adjudicator's note **replaces** rather than appends: this page
            # exists to answer a specific flag, and a note that accreted every
            # pass's remark would stop being the answer to the current one.
            lines[str(idx)] = {"text": _nfd(e.get("text", "")), "note": note}
        planned.append((ref, lines, partial))

    out = []
    for ref, lines, partial in planned:
        out.append({**save_decisions(ref, lines, root, stamp=stamp,
                                     partial=partial),
                    "partial": partial})
    return out


def doubt_items(refs: list[str], root: Path = Path(".")) -> list[dict]:
    """The issue list a doubt pass serves: every `doubt` line of the named pages.

    In `parse_issues`' shape, so `issues_context` and the save guards take it as
    they take a hand-written list. The issue is the line's native forms, since the
    reader's note, which says what is in doubt, already heads the block.
    """
    items = []
    for ref in refs:
        for idx, v in sorted(load_proposal(ref, root).items()):
            if v.get("class") == "doubt":
                items.append({"ref": norm_ref(ref), "index": idx,
                              "issue": "doubt" + (f": {v['native']}"
                                                  if v.get("native") else "")})
    return items
