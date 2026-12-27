"""The review of a reading: the span diff between two witnesses, the browser page's
data, the decisions a human saves, and `restore`, which writes them into `gt/ocr/`.

**The tool decides nothing.** It does not rank the witnesses, mark a substitution class
safe or suppress a difference, and never extends a decision to an instance the human did
not accept. Grouping spans by class (`group_spans`) is presentation.

A span is shown with a **codepoint breakdown** (`codepoints`), the only form that cannot
silently lose a mark: a terminal that dropped U+0323 is how `1-074`'s `Am-g̣roˊkĭ` was
mis-keyed.

CATMuS is a witness to line geometry and to English, and to nothing else: it reads no
inventory glyph. A non-ASCII span has exactly one witness, the image.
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

# `corrections` is aliased above: this module's own `corrections` is another subject.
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

    Everything outside ASCII, where the prose is ASCII. In a text with a prose alphabet
    (the 1900 *Materials*' Russian), what is outside that alphabet: a letter it does not
    hold, a mark not on one of its `orthographic_bases` (the breve of й is not shown;
    that of ў is), and a Latin letter outside a Roman numeral (the tall l, w).
    Punctuation and digits are not shown there.
    """
    text = unicodedata.normalize("NFD", text)
    if not rules.prose_alphabet:
        return [c for c in text if ord(c) > 127]
    from .keying import ROMAN, WORD
    letters = frozenset().union(*rules.prose_alphabet.values())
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
    """`g̣ro` -> `g, U+0323 COMBINING DOT BELOW, r, o`. Printable ASCII is itself."""
    out = []
    for ch in s:
        if ch == " ":
            out.append("SPACE")
        elif ord(ch) < 128 and ch.isprintable():
            out.append(ch)
        else:
            # The full Unicode name: "COMBINING" is the word that says the mark
            # attaches to the character before it.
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

    Flags a line as *probably* carrying transcribed notation.

    **This is a floor and must be labelled as one wherever it is shown.** Four
    inventory members are unmarked ASCII (`c` for English *sh*, plain `s`, `j`, `x`), so
    an unflagged line is "nothing detected", never "no notation present".

    Through `detectors.inventory_glyphs`, never a bare test of `INVENTORY_CHARS`: under
    NFD `й` is `и` + U+0306 and `ü` is `u` + U+0308, so Russian or German would be
    flagged (`3-149`'s `служилый`).
    """
    return "".join(dict.fromkeys(inventory_glyphs(text, rules)))


def _read(p: Path) -> dict:
    """A review file's object, or a `ValueError` that names the damaged file."""
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{p} is damaged: {e}") from e
    if not isinstance(doc, dict) or not isinstance(doc.get("lines", {}), dict):
        raise ValueError(f"{p} is damaged: it does not hold lines by index")
    return doc


def load_proposal(ref: str, root: Path = Path(".")) -> dict[int, dict]:
    """`review/<ref>/proposal.json` -> `{index: record}`.

    A proposal, never ground truth: no glyph identity in it is adopted.
    """
    p = proposal_path(ref, root)
    if not p.exists():
        # An ordinary state, not a broken install, so say what is missing and who
        # writes it.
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

    `instances` is a space-joined `index:at` string, which keeps the TOON table flat and
    rejoins against `page_spans`.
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

    The layout is a text's, since the notation is. A text's file replaces its
    workspace's **whole**, never key by key.

    Every glyph is made NFD at load, so the screen agrees with what a save writes. A
    bound glyph missing from the palette is refused: the button is what makes a glyph
    reachable without knowing its key.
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

    **An empty `lines` over an existing adjudication is refused** unless `withdraw` says
    it is meant: a dropped key or a mistyped ref looks the same, and the journal would
    record the truncation without what it took.

    **Every line's full text is stored, not just the edited ones.** Were an unedited line
    only a flag, its content would come from the proposal, and revising that model output
    would silently change ground truth.

    `edited` is computed here against the proposal, never taken from the client: it is
    the eval's primary signal. Text is made NFD here, since a browser submits whatever
    form the keyboard produced (keying spec section 1).

    Written temp-then-rename. `.prev` keeps one save back, and the **append-only journal**
    `decision.jsonl` keeps the edited lines of every save.

    `partial` marks the file as a doubt pass's (`is_partial`), and only
    `patch_decisions` passes it. Every other save writes the page whole and so clears it.

    `changed` is returned for the page to show. Firefox restores textarea values *by
    position* after a crash, which can put one page's text in another's fields (`1-151`'s
    into `1-073`'s); many changed lines after one keystroke is the only sign of it.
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
        # The adjudicator's own note, stored only when it says something: the key's
        # existence is what marks a line as remarked on. The proposal's `note` is the
        # reader's, and stays in its own file so the two are never confused.
        note = _nfd("" if isinstance(v, str) else (v.get("note") or "")).strip()
        if note:
            out[str(idx)]["note"] = note
    changed = sorted(int(k) for k, v in out.items()
                     if int(k) in before and before[int(k)]["text"] != v["text"])
    doc = {"ref": ref,
           # Relative regardless of `root`: an absolute path names a machine.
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

    # Appended after the write succeeds, and only the edited lines: they are what a
    # recovery needs, and a snapshot per autosave would grow without bound.
    with p.with_suffix(".jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "changed": changed,
                             "edited": {k: v["text"] for k, v in out.items()
                                        if v["edited"]}},
                            ensure_ascii=False) + "\n")
    edited_lines = sorted(int(k) for k, v in out.items() if v["edited"])
    return {"path": str(p), "lines": len(out),
            "edited": len(edited_lines), "edited_lines": edited_lines,
            "changed": len(changed), "changed_lines": changed}


# Characters. At this length or more on either side a change is a rewrite, not a slip,
# and is reported by size: its content would be a row nothing else ever matches.
_CORRECTION_MAX_RUN = 12


def _describe(old: str, new: str) -> str:
    if len(old) >= _CORRECTION_MAX_RUN or len(new) >= _CORRECTION_MAX_RUN:
        return f"<{len(old)}ch> -> <{len(new)}ch>"
    return f"{old!r} -> {new!r}"


def corrections(root: Path = Path("."), refs: list[str] | None = None,
                since: str | None = None, tick: Callable | None = None) -> dict:
    """Character-level proposal->decision corrections, aggregated across pages.

    Diffed over **NFD** text, so a dropped combining mark is one recurring row and not a
    replacement of its host word.

    An unscoped aggregate is not the live error profile: pages keyed before a rule
    existed carry errors that rule has since made impossible (straight apostrophes,
    `detectors.apostrophe_flags`). `since` filters on `decision.json`'s `saved_at`.

    **An undercount by construction.** A repair to `proposal.json` before adjudication
    leaves no diff, so this measures what reached the adjudicator, never what the reader
    first wrote.
    """
    want = {norm_ref(r) for r in refs} if refs else None
    # `5m`/`2h`/`1d` or a date. It must be resolved: the comparison below is
    # lexicographic, and a raw duration would sort after every stamp and silently
    # exclude every page.
    since = since_stamp(since, tz=None) if since is not None else None
    counts: dict[str, int] = {}
    pages: dict[str, set[str]] = {}
    stamps: dict[str, list[str]] = {}
    by_page: list[dict] = []
    skipped_unstamped: list[str] = []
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
            # An unstamped page is excluded *and named*, or it would read as a page
            # with nothing to report.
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
                        # Space-joined: a list-valued cell breaks the TOON table
                        # (`emit.py`).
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
    always wins, so the editor can overrule any of them in `reading review`.

    **Derived, never stored**: nothing may write a model's line into `decision.json`,
    which is a human's.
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
        # A line with no `text` key is one a reader noted without keying (a discarded
        # line, 1-063 l12): nothing of it stands.
        if "text" not in v or not prose_only(v["text"], rules):
            continue
        out[i] = {k: v[k] for k in ("text", "note", "class") if k in v}
    return out


def adjudicated(ref: str, root: Path = Path(".")) -> bool:
    """Whether the review queue is finished with this page — read off the disk.

    **A decision newer than its proposal**, or, under `prose_stands`, a page whose
    every line stands (`standing`), which by design has no `decision.json`.

    A proposal revised after its decision (a doubt added to a reviewed line) is not
    finished. The test is the two files' mtimes, which a checkout can disturb; the cost
    is a page offered again, never a write.

    A **partial** decision (`is_partial`) is not finished either: the page-at-a-time
    go-over is still owed.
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
    decision yet, and cleared by the page's own whole save. **Stored, not derived**: a page whose every
    queued line happened to be a doubt is still a page nobody has looked at whole.
    """
    p = decisions_path(ref, root)
    return p.exists() and bool(_read(p).get("partial"))


def decision_drift(ref: str, root: Path = Path(".")) -> list[dict]:
    """Every decision that does not say what its `gt/ocr/` line says, `[]` if none.

    **The two are one reading in two files**, since `restore` writes `gt/ocr/` from
    `decision.json`: a line corrected in `gt/ocr/` alone is silently undone by the next
    restore (`docs/decisions.md`, "A checked page's order is its file's"), and a decision
    saved and never restored is missing from `gt/ocr/`. This cannot say which file is
    the later act, so it reports both texts.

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
    """Write `gt/ocr/`'s text into each decision that `decision_drift` finds differs,
    keeping what the decision read in its note: `reading check --text --commit`. Right only where
    `gt/ocr/` is the later act; a decision saved and not yet restored wants `reading
    restore`, so never run this for the caller. A `no line` row is reported and left.
    Returns the drift rows, `synced` on each."""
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

    The rule for `--all` and the multi-ref loop. `restore` refuses a target that holds
    text unless forced, which over a whole store would refuse everything, so the sweep
    asks instead whether the decision is newer than the ground truth it produced. If it
    is, the adjudication is the human's latest act, and the sweep passes `force` to
    `restore` on its behalf.

    `force` here ignores that mtime test.

    Never compared with the *proposal*'s mtime where there is a decision: re-authoring a
    reading does not license a write.
    """
    dec = decisions_path(ref, root)
    if is_partial(ref, root):
        return "only the doubt pass is saved; the page review is still owed"
    # Under `prose_stands` a page whose every line stands needs no decision.json, and
    # its proposal's mtime is what the sweep compares against.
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
    whose box mirrors the `TextLine`'s, so this sets `@CONTENT` and lays the lines out
    in reading order; no box moves.

    The returned `mode` says which act ran:

      * `restoration`: `store` is `mz/ocr/`, and `gt/ocr/` is filled in from the
        prediction's skeleton.
      * `revision`: `store` is `gt/ocr/`, and a finished page is written over itself.
        `force` is required besides. Reading the file it writes is safe here: the tree is
        parsed whole, the write goes to a `.tmp` sibling, and the verification re-reads
        `src` before the replace.

    Without `commit` every check still runs and the full report comes back, `edits`
    included, but no store changes.

    Refuses rather than guesses when:

      * the target already holds text, without `force`.
      * the decision is a doubt pass's alone (`is_partial`): the page was never
        looked at whole, whatever its lines happen to cover.
      * any line lacks a decision: ground truth with invisible holes is worse than none.
        Under a text's `prose_stands` ruling a plain prose line needs none (`standing`),
        and `stood` names each line that went in on the model's reading.
      * a decision names no line of the page, or a DiscardZone line carries text.
      * no human has ruled on any of the page and its scan shows print no line holds
        (`lines.missing_print`), or there is no scan to look at.
      * a line does not have exactly one `String`.
      * any adjudicated line carries a mark on a base its licence does not cover
        (`detectors.MARK_LICENSE`, keying spec §2.6), which a human pass can miss:
        `1-073` prints the same ǰ three times and review corrected two.

    **`reading` is `reading accept`: the same write without a human**, into `llm/ocr/`
    (`accept`). The proposal supplies every line, what a human did rule is laid over
    it, and `stood` names the rest. The mechanical refusals above still hold. It touches
    no review file and no `gt/lines/` fragment, and refuses a page `gt/ocr/` holds.
    """
    ref = norm_ref(ref)
    if reading and (root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml").exists():
        raise ValueError(f"{ref}: gt/ocr/ holds this page, so it is built from "
                         "checked text and has no reading to accept")
    if not reading and is_partial(ref, root):
        raise ValueError(
            f"{ref}: decision.json holds only the doubt pass's lines — the page "
            f"has not been reviewed whole. Go over it first: "
            f"`harness reading review {ref}`.")
    dec = load_decisions(ref, root)
    decided = bool(dec)
    # Prose that stands fills only what the human left undecided: their record is laid
    # over it, never under.
    stands = ({i: {"text": v["text"]} for i, v in load_proposal(ref, root).items()
               if "text" in v} if reading else standing(ref, root))
    stood = {i: v for i, v in stands.items() if i not in dec}
    dec = {**stood, **dec}
    if not dec:
        raise ValueError(f"no decisions for {ref}: adjudicate it first "
                         f"(harness reading review {ref})")

    src = alto_for_lines(ref, root, store)
    tree = etree.parse(str(src))

    # A line a human drew in `reading add` lives in `gt/lines/` until a restore lays it into
    # `gt/ocr/`; `page_lines` folds it in after the ALTO's last index, and it needs a
    # decision like any other. `ref` is passed explicitly here and in the verification
    # below, since `tmp`'s stem parses as no ref and would fold no corrections.
    recs = page_lines(src, root, ref=ref)

    # A line in a DiscardZone is keyed empty and asked for no reading: the edition does
    # not transcribe it (the 1900 *Materials*' Chukchi stream), and the zone records why.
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
    # A decision on an index the page does not have would otherwise be dropped in silence:
    # the write below goes by the page's lines.
    orphans = sorted(i for i in dec if i not in held)
    if orphans:
        raise ValueError(
            f"{ref}: decisions {orphans[:12]} name no line — the page holds "
            f"{len(recs)} (indices {min(held, default=0)}–{max(held, default=0)}, "
            "corrections included). "
            "A reading with no box to land in is not a reading; if it is printed "
            "matter the segmenter missed, give the band a box with `harness reading add` "
            "and adjudicate it, otherwise drop the key")

    # Where the page goes in on a model's reading alone, nobody has looked for a line the
    # segmenter missed, and the machine's text and the reading lack it together.
    if reading or not decided:
        if lost := missing_print(ref, root, store):
            at = ", ".join(f"y {b['vpos']} ({b['width']}x{b['height']} px)" for b in lost[:6])
            raise ValueError(
                f"{ref}: print no line holds, at {at}{', …' if len(lost) > 6 else ''}. A "
                f"line may be missing from the text: give it a box with `harness reading "
                f"add {ref}`, or say what the mark is with `reading omit`")

    rules = keying.rules(root)
    bad = [f"line {i}: {h['mark']} on {h['base']} (licensed on "
           f"{h['licensed_on']}) in {h['context']!r}"
           for i in sorted(dec) for h in unlicensed_marks(dec[i]["text"], rules)]
    if bad:
        raise ValueError(
            f"{ref}: {len(bad)} unlicensed mark(s) in the adjudicated text; "
            "refusing to write. These are sequences the notation does not contain "
            "(keying spec 2.6), not readings to weigh, so re-key them in "
            f"harness reading review {ref}:\n  " + "\n  ".join(bad))

    target = (root / (LLM_STORE if reading else GT_STORE)
              / f"{stem_for(ref, root)}.xml")
    mode = ("reading" if reading else
            "revision" if src == target else "restoration")
    if target.exists() and not force and not reading:
        existing = sum(len(s.get("CONTENT") or "")
                       for s in etree.parse(str(target)).getroot().iter("{*}String"))
        # The fragment counts too: a corrected line's text may live there and nowhere
        # else.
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
    # folds from `gt/lines/` becomes a line of the file and leaves the fragment on
    # commit. Joined by `@ID`, never by position. A `reading` keeps the source's own line
    # order, so an index names one line in the proposal, the queue and the page alike.
    laid = sorted(recs, key=lambda r: r["index"]) if reading else recs
    lay_out(tree, laid, {r["line_id"]: _nfd(dec[r["index"]]["text"]) for r in recs})
    order = [r["line_id"] for r in recs]

    # Always written to a scratch path and verified from there: `commit` gates only what
    # follows, so a dry run and a write share one code path.
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = tmp_for(target)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", standalone=None)

    # Verify against the source rather than trusting the write: geometry identical,
    # text exactly what was adjudicated.
    a = page_lines(src, root, ref=ref)
    b = page_lines(tmp, root, ref=ref)
    # Length first, and `strict` below: a bare `zip` stops at the shorter side and would
    # pass a write that dropped a line.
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
    prop = load_proposal(ref, root)

    # Computed against the proposal, never read off the decision's `edited` flag: a
    # decision revised through `reading set --old --path` changes `text` and leaves the
    # flag as it was.
    def _changed(i, v) -> bool:
        if i in discarded:
            return False         # keyed empty by the zone, not by anyone's hand
        if i not in prop:
            return True          # arrived from somewhere the proposal has no line for
        return _nfd(prop[i]["text"]) != _nfd(v["text"])

    edits = [{"line": i, "proposal": prop[i]["text"] if i in prop else "(gone from proposal)",
             "decision": v["text"]}
            for i, v in sorted(dec.items()) if _changed(i, v)]
    # Its own table, not part of `edits`: the commonest note is on a line whose text
    # nobody changed (`2-036`'s speck, ruled "ink smudge").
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
              "rekeyed": 0, "commit": commit, "written": False}
    if not commit:
        tmp.unlink()
        return report
    if drift or wrong:
        tmp.unlink()
        raise ValueError(f"{ref}: the written page does not read back as adjudicated "
                         f"(geometry or order at {drift[:6]}, text at {wrong[:6]}); "
                         "nothing was committed")
    # An accepted page that already says this is left alone: a new date on it would mark
    # the page built from it out of date.
    if reading and target.exists() and target.read_bytes() == tmp.read_bytes():
        tmp.unlink()
        return report
    tmp.replace(target)
    report["written"] = True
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


def as_typed_html(rec: dict) -> tuple[str, str]:
    """A line as its reader wrote it, and that with each `{key}` marked; two empty strings
    where the corpus supplied nothing. A `{?key}` is the reader's own word."""
    typed = rec.get("as_typed") or ""
    if not HANDLE.search(typed):
        return "", ""
    return typed, HANDLE.sub(lambda m: f"<b>{_esc(m.group(0))}</b>", _esc(typed))


def _edit_jump_inner(idxs: list[int]) -> str:
    """The 'Edited lines' jump-list body, for the initial server render. `save()`'s
    JS (`review.js`'s `rebuildEditJump`) writes the same markup after each save; the two
    are held in step by
    `test_review_session.test_the_edit_jump_markup_is_the_same_on_both_sides`.
    """
    if not idxs:
        return "<b>Edited lines:</b> none yet"
    return "<b>Edited lines:</b> " + " ".join(f"<a href='#l{i}'>{i}</a>" for i in idxs)


# Brill, because the Memoirs are set in the face it was drawn from, so crop and entry
# compare as one design; it carries the entire inventory. DejaVu Serif is the first
# fallback, and the better face where a dot is the question: its `g` leaves U+0323 room
# under the bowl, which Brill crowds.
#
# Locally installed faces only, never a webfont: a remote font that does not load is
# silently replaced by one that may lack a glyph.
DEFAULT_FONT = "Brill"
_FALLBACK = "'DejaVu Serif', 'Charis SIL', 'Noto Sans', sans-serif"

# Pixels, set by use: Brill runs small for its em.
DEFAULT_FONT_SIZE = 24
DEFAULT_BOX_LINES = 1


def font_stack(font: str | None = None) -> str:
    """The CSS stack: the chosen face, then the standing fallbacks, so a name that is not
    installed never falls through to the browser's default serif."""
    name = (font or DEFAULT_FONT).strip()
    # Confined to what a CSS family name can hold, because the result goes into a
    # `<style>` block marked safe: escaping there would turn the quotes into `&#39;` and
    # the browser would silently ignore the declaration.
    name = re.sub(r"[^\w \-'\"]", "", name).strip()
    if not name:
        return _FALLBACK
    quoted = name if name.startswith(("'", '"')) else f"'{name}'"
    # A face already in the fallbacks is promoted, not repeated.
    rest = [f for f in _FALLBACK.split(", ") if f.strip("'\"") != quoted.strip("'\"")]
    return ", ".join([quoted, *rest])


def kbd_context(root: Path) -> dict:
    """The insertion palette and the key bindings, shared by every page that offers
    them: `{"palette": [...], "kbd_keys": {key: glyph}}`, from the text's `keyboard`."""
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
        # `glyphs`, never `keys`: Jinja resolves `grp.keys` to the dict *method*.
        palette.append({"label": label, "glyphs": keys})
    return {"palette": palette, "kbd_keys": kb["keys"]}


def _native_status(ref: str, prop: dict, root: Path) -> dict[int, list[dict]]:
    """Each listed native form's standing against the ratified corpus, per line:
    `{line: [{form, status, pages, near, parts}]}`. `status` is `seen`, `near` or
    `new` (`lookup.standing_of`), or `parts` for a hyphened compound new whole
    whose every part is ratified elsewhere (`lookup.parts_standing`).

    **Never this page's own say-so.** A restored page's forms are in the index, so a form
    is *new* unless some other page sets it, and a near miss counts only another page's
    spelling.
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

    **Seen is not evidence.** Readers may see the counterpart before keying on condition
    that it is recorded: a reading that agrees with a counterpart its reader saw agrees
    by construction, and must not be shown as a check that passed.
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
    """What the machine reading under each line is, as the page labels it: read off the
    file's own provenance, never assumed. The *Materials*' `mz/ocr/` is the source PDF's
    text layer (`ocr import`), not CATMuS."""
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

    `queue` is the session's pages, `[{"ref", "done"}, …]` in the order asked for, or
    `None` for a one-page session. It only adds a nav strip and changes what the Done
    button says.

    One ref per document, never merged: a field that belongs to another page than the
    reviewer thinks is how one page's text gets keyed into another's.

    **The unit is the line, not the span**: the expensive act is re-orienting to a
    different line, not reading one already open.

    **Every line is listed**, including the ones CATMuS agrees with: agreement about
    ASCII is weak evidence and it has no vote on a glyph, so agreement only sets emphasis.

    `crop_base` is where the page finds its crops: a URL when served, the relative path
    to `review/<ref>/crops/` when written by `--html`.
    """
    from PIL import Image

    from .lines import write_line_crops
    ref = norm_ref(ref)
    crops = crops or crops_dir(ref, root)
    # A DiscardZone line is not transcribed: not shown, never posted, and keyed
    # empty by `restore`.
    recs = {r["index"]: r for r in write_line_crops(ref, crops, root, store)
            if r.get("zone") not in DISCARD_ZONES}
    # Reading order. `index` is the identity the client submits and `save_decisions`
    # stores under, but its order can be the segmenter's, with a running head
    # mid-sequence and a folio last.
    order = sorted(recs, key=lambda i: recs[i]["y_rank"])
    prop = load_proposal(ref, root)
    saved = load_decisions(ref, root)
    spans = page_spans(ref, root, store)
    summ = summary(spans, len(recs))

    # Over the text on screen, saved edits included, not the proposal alone.
    rules = keying.rules(root)
    t1 = {idx: tier1_glyphs(_nfd((saved.get(idx) or prop[idx])["text"]), rules)
          for idx in order if idx in prop}
    t1 = {k: v for k, v in t1.items() if v}

    # **Under `prose_stands` the editor's queue is what does not stand**, and the rest is
    # shown but never posted: a save writes what the page sends into `decision.json`, so
    # a prose line sent with it would claim a ruling nobody made. `t1` then says why each
    # queued line is queued, and the tier-1 walk walks exactly these. `standing` is `{}`
    # for a text without the ruling.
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

    # The default is the on-disk relative path, for the `--html` file; the server passes a
    # route, since a browser will not follow file:// from an http origin.
    if scan_href is None:
        scan_href = os.path.relpath(raster_path(ref, root),
                                    html_path(ref, root).parent)

    edited_now = [idx for idx in order if idx in prop and idx in saved
                  and _nfd(saved[idx]["text"]) != _nfd(prop[idx]["text"])]

    differing = {s["index"] for s in spans}
    lines = []
    for idx in order:
        rec = recs[idx]
        # A line with no proposal entry (one recovered by `reading add` has geometry before
        # it has a reading) is rendered empty and says so, never skipped.
        mine = prop.get(idx) or {"text": ""}
        proposed = _nfd(mine["text"])
        # Saved work wins on reload, so a session can be resumed.
        full = _nfd(saved[idx]["text"]) if idx in saved else proposed
        agree = idx not in differing
        glyphs = t1.get(idx, "")
        stood = idx in stands and idx not in saved
        # An unclassed note still counts as noted; the class only picks its badge.
        nclass = (mine.get("class") or "note") if mine.get("note") else ""
        if nclass not in NOTE_CLASSES:
            nclass = "note" if nclass else ""
        # A line whose glyphs came out of ratified ground truth rather than off this
        # raster always shows it: that is not left to the reader.
        typed, typed_html = as_typed_html(mine)
        path = Path(rec["crop"])
        w, ht = Image.open(path).size
        # Full column width (px), never upscaled past 1:1: a magnified bitonal crop
        # invents smoothness.
        scale = min(1.0, 1040 / w)
        lines.append({
            "idx": idx,
            "cls": ("ln" + (" agree" if agree else "") + (" t1" if glyphs else "")
                    + (" noted" if nclass or typed else "")
                    + (" stands" if stood else "")),
            "stands": stood, "native": mine.get("native", ""),
            "native_status": native_status.get(idx, []),
            "line_id": rec["line_id"], "glyphs": glyphs, "typed": typed,
            "typed_html": typed_html,
            "has_proposal": idx in prop,
            # A line the merge added from `gt/lines/`.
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
# The one place `page_context`'s one-page-per-document rule is broken. The ref in the
# payload does not catch a browser refilling fields by position after a crash, since the
# labels never moved, so this page carries two guards a single-ref page does not need:
#
#   * **all-or-nothing.** Every listed line must arrive carrying a note. What a flagged
#     line owes is a verdict, not a change to its text.
#   * **prior-text.** Each field carries the text the server sent for it, and a save whose
#     prior no longer matches the store is refused.
#
# And it patches only: a ref with no `decision.json` is refused, because merging a few
# lines over a proposal would ratify every *unlisted* line as accepted unread.
#
# **Except under `prose_stands`, where it runs first.** There a decision holds only the
# lines a human ruled on, so a file of just the listed lines claims nothing about the
# rest. It is written `partial` (`is_partial`), which keeps the page in the page-at-a-time
# queue and `restore` off it until that go-over posts it whole. The *Materials*' order is
# the editor's: the doubts across a batch first, then each page whole.
# ---------------------------------------------------------------------------

ISSUE = re.compile(r"^(?P<ref>\d+-\d+)\s*:\s*(?P<index>\d+)\s+(?P<issue>\S.*)$")


def parse_issues(text: str) -> list[dict]:
    """`PP-NNN:LINE  what is wrong with it`, one per line.

    Blank lines and `#` comments are skipped. The issue text is **required**. A duplicate
    `ref:line` is refused: two boxes would write to one place and the second would
    silently win.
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
    the proposal otherwise. The prior-text guard is taken against this value."""
    if idx in saved:
        return _nfd(saved[idx]["text"])
    return _nfd(prop[idx]["text"]) if idx in prop else ""


def issues_context(items: list[dict], root: Path,
                   store: str, crop_base: str = "crops",
                   font: str | None = None, font_size: int | None = None,
                   box_lines: int | None = None) -> dict:
    """One document: every listed line, each with a context line either side.

    The context lines are read-only, and are **neighbours in reading order**, not in index
    order.

    A listed line the store has no record of is returned in `missing`, never rendered as
    an empty box; the CLI reports it before the socket is bound.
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
        typed, typed_html = as_typed_html(mine)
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
            "typed_html": typed_html,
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
    because only the caller knows what was listed. The rules here:

    * a ref with no `decision.json` becomes a `partial` one holding the listed lines
      alone, the rest staying the model's; refused where `gt/ocr/` holds the page, whose
      unlisted lines somebody checked, unless the text carries `prose_stands`;
    * a line whose `prior` no longer matches the store, or with no note, is refused;
    * the write goes through `save_decisions` with the decision's **whole** line set, or
      `restore` would refuse the page for its missing lines.

    Nothing is written until every ref has passed.
    """
    by_ref: dict[str, list[dict]] = {}
    for e in edits:
        by_ref.setdefault(norm_ref(e["ref"]), []).append(e)

    from .layout import prose_stands
    from .line_order import gt_alto
    stands_on = bool(prose_stands(root))

    planned = []
    for ref, group in by_ref.items():
        saved = load_decisions(ref, root)
        has_file = decisions_path(ref, root).exists()
        if not has_file and gt_alto(ref, root).exists() and not stands_on:
            raise ValueError(
                f"{ref} is in gt/ocr/ and has no decision.json, so a save of the listed "
                f"lines alone would leave a finished page half decided. Adjudicate the "
                f"page first: `harness reading review {ref}`.")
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
            # The adjudicator's note replaces the old one: it answers the current flag.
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

    In `parse_issues`' shape. The issue is the line's native forms, since the reader's
    note, which says what is in doubt, already heads the block.
    """
    items = []
    for ref in refs:
        for idx, v in sorted(load_proposal(ref, root).items()):
            if v.get("class") == "doubt":
                items.append({"ref": norm_ref(ref), "index": idx,
                              "issue": "doubt" + (f": {v['native']}"
                                                  if v.get("native") else "")})
    return items
