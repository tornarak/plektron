"""The review of a reading: the span diff between two witnesses, the browser page's
data, and the editor's answers (`decision.json`).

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
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from . import keying
from .atomic import tmp_for
from .detectors import (
    DOT_ABOVE_G,
    bears_inventory,
    inventory_glyphs,
)
from .lines import alto_for_lines, page_lines
from .lookup import HANDLE
from .parallel import ptrack
from .paths import crops_dir, decisions_path, page_dirs, proposal_path
from .refs import norm_ref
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
                   stamp: str | None = None, withdraw: bool = False) -> dict:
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

    `changed` is returned for the page to show. Firefox restores textarea values *by
    position* after a crash, which can put one page's text in another's fields (`1-151`'s
    into `1-073`'s); many changed lines after one keystroke is the only sign of it.
    """
    ref = norm_ref(ref)
    # A page read by hand has none (`hand.save`).
    prop = load_proposal(ref, root) if proposal_path(ref, root).exists() else {}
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
        # An answer to a misprint, waiting for its page to be in the text (`hand.save`).
        for k in () if isinstance(v, str) else ("misprint", "meant"):
            if v.get(k):
                out[str(idx)][k] = _nfd(v[k])
    changed = sorted(int(k) for k, v in out.items()
                     if int(k) in before and before[int(k)]["text"] != v["text"])
    doc = {"ref": ref,
           # Relative regardless of `root`: an absolute path names a machine.
           "proposal": proposal_path(ref).as_posix(),
           "saved_at": stamp,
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


def decision_drift(ref: str, root: Path = Path(".")) -> list[dict]:
    """Every decision that does not say what its `gt/ocr/` line says, `[]` if none.

    **The two are one reading in two files**, which `reading answer` writes together. A
    line corrected in `gt/ocr/` alone, or a decision that never reached it, parts them, and
    this cannot say which file is the later act, so it reports both texts.

    `why` is `text` (the two differ) or `no line` (the key names no line of the
    page). A page with no `gt/ocr/` or no decision has nothing to compare, and a line
    the decision does not name is no drift.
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
    `gt/ocr/` is the later act; where the decision is, `reading answer` lays it in, so never
    run this for the caller. A `no line` row is reported and left.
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
    if not any(v.get("native") for v in prop.values()):
        return {}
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


def issues_context(items: list[dict], root: Path, crop_base: str = "crops",
                   font: str | None = None, font_size: int | None = None,
                   box_lines: int | None = None) -> dict:
    """One document over many pages: every listed line of the text, each with a read-only
    line either side, its **neighbour in reading order**.

    A browser refilling fields by position after a crash puts one page's text in another's
    box, and no label catches it, since the labels never moved. So each field carries the
    text it was sent (`prior`), and the save (`doubts.answer_all`) checks it and takes the
    whole list or nothing.

    A listed line the page does not have is returned in `missing`, never rendered as an
    empty box; the CLI reports it before the socket is bound.

    An item may name the `store` its line is cut from and the `text` its box holds, for a
    page that is in no text yet (`hand.page`).
    """
    from PIL import Image

    from .lines import write_line_crops
    from .readings import text_source
    blocks, missing = [], []
    cache: dict[str, tuple] = {}
    for it in items:
        ref = it["ref"]
        if ref not in cache:
            store = it.get("store") or str(text_source(ref, root)[0].parent.relative_to(root))
            recs = {r["index"]: r for r in write_line_crops(
                ref, crops_dir(ref, root), root, store)}
            prop = load_proposal(ref, root) if proposal_path(ref, root).exists() else {}
            cache[ref] = (recs, sorted(recs, key=lambda i: recs[i]["y_rank"]), prop,
                          load_decisions(ref, root), _native_status(ref, prop, root))
        recs, order, prop, saved, nstat = cache[ref]
        idx = it["index"]
        if idx not in recs:
            missing.append(f"{ref}:{idx}")
            continue
        at, rec, mine = order.index(idx), recs[idx], prop.get(idx) or {}
        text = it.get("text", rec["text"])
        path = Path(rec["crop"])
        w, ht = Image.open(path).size
        # Full column width (px), never upscaled past 1:1: a magnified bitonal crop
        # invents smoothness.
        scale = min(1.0, 1040 / w)
        near = {k: {"idx": order[n], "text": recs[order[n]]["text"]}
                if 0 <= n < len(order) else None
                for k, n in (("before", at - 1), ("after", at + 1))}
        typed, typed_html = as_typed_html(mine)
        blocks.append({
            "ref": ref, "idx": idx, "issue": it["issue"], "field": f"{ref}:{idx}", **near,
            "text": text, "prior": text,
            "crop": f"{crop_base}/{ref}/{path.name}",
            "w": round(w * scale), "h": round(ht * scale),
            "note": mine.get("note", ""), "nclass": mine.get("class", ""),
            "hnote": (saved.get(idx) or {}).get("note", ""),
            "marks": codepoints("".join(
                dict.fromkeys(notable(text, keying.rules(root))))),
            "native_status": nstat.get(idx, []),
            "typed": typed, "typed_html": typed_html,
            "extra": [(k, mine[k]) for k in ("resolved", "corrected") if mine.get(k)],
        })
    return {"blocks": blocks, "missing": missing, **kbd_context(root),
            "refs": list(dict.fromkeys(b["ref"] for b in blocks)),
            "count": len(blocks),
            "font": font or DEFAULT_FONT,
            "font_size": font_size or DEFAULT_FONT_SIZE,
            "box_lines": box_lines or DEFAULT_BOX_LINES}
