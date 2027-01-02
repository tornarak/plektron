"""Self-consistency gate for a reading proposal, not a firewall tool.

A proposal's author spells out codepoints in `resolved` for any line carrying notation,
because a mistyped combining mark (ring below for dot below, diaeresis for caron) looks
right at a glance. This checks the text against that field.

This is **not** `detectors.MARK_LICENSE` and must not grow into it. That table, closed by
editor attestation, says whether a glyph is possible; this module asks only whether the
text matches the codepoints its own author named. Nothing here rules on what the *page*
prints: `fix` only moves a line toward what its `resolved` already claims, and only when
that claim is unambiguous. Anything else is reported, never guessed at.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from collections.abc import Collection
from pathlib import Path

from . import keying
from .atomic import tmp_for
from .codepoints import spot_check
from .detectors import (
    EDGE_PUNCT,
    TOKEN,
    apostrophe_flags,
    footnote_report,
    medial_cap_positions,
    suffix_mark_flags,
)

HEX_RE = re.compile(r"U\+([0-9A-Fa-f]{4,6})")
# Notation is the text's `rules.inventory` itself, never a Unicode category: the small caps
# ᴀᴇɪ and ᵋ are ordinary letters (Ll/Lm). Dotless ı is absent from the inventory but
# occurs in §2.6's ĭ (dotless i + breve), so it is added here.
DOTLESS_I = "ı"

# The one issue-record shape; `issue` is its only constructor. One key set for every
# detector (`marks.page_issues` included), since ragged keys degrade the TOON table
# `emit` prints. Anything that is not a token goes in `detail`, as text and never a list.
ISSUE_FIELDS = ("line", "issue", "severity", "token", "context", "detail")

# The two severities. The rule that separates them: **a gate must be satisfiable by the
# actor it gates.**
#
# DEFECT: something *is* wrong and the reader can put it right.
#
# ADVISORY: measurement ("this shape is rare, go look"). It can only be answered: no field
# records "checked, genuinely bare", and a cross-page conflict's second witness is a page
# the reader may not open. It prints in the same table and does not gate, except under
# `--strict`.
DEFECT = "defect"
ADVISORY = "advisory"

# What a reader's `note` is *about*: a closed set, which the review UI colours apart.
#
#   doubt     the reader could not close it at the 4x ceiling. The only class
#             that asks the adjudicator for a ruling.
#   semantic  the letterforms are settled and the sense is not: nothing about
#             the characters looks wrong, so only the note shows it.
#   print     a letter or a word the compositor set wrong, keyed verbatim per
#             keying_spec §2.14. Letters and words only: a stray mark of
#             punctuation is a blot, and blots are `artifact`. Zooming shows
#             that a mark is there, never that it is type.
#   draft     the *recognizer* read a character wrong and a settled rule says
#             what it is: italic `b` as `6`, a marker as `!` or `?`, `ɪ` as
#             `r`. About `mz/ocr`, never `print`, which would claim an error in
#             the book. The reader cites the rule.
#   layout    a band, gap, dropped line or covered zone: geometry, not glyphs.
#   artifact  an ink speck ruled not-type. A ruling already made.
#
# A note with no class is valid and renders neutral: a reader unsure which class applies
# must not be pushed toward silence.
NOTE_CLASSES = ("doubt", "semantic", "print", "draft", "layout", "artifact")

# What `added_ends` questions at the end of a line. Never a closing
# bracket or quote: those routinely span a line break, and disagreeing with the draft
# about one is ordinary work.
TERMINAL_PUNCTUATION = ",.;:"


def issue(line, text: str, token: str = "", context: str = "",
          detail: str = "", severity: str = DEFECT) -> dict:
    """One issue record, every field present. See `ISSUE_FIELDS`.

    `severity` defaults to `DEFECT` so that a detector added without thinking about it
    gates, and someone notices.
    """
    return {"line": str(line), "issue": text, "severity": severity,
            "token": token, "context": context, "detail": detail}


def _cps(codepoints) -> str:
    """A codepoint set as `U+02CA U+026A`, sorted — `detail` text, not a list."""
    return " ".join(sorted(f"U+{c:04X}" for c in codepoints))


#: What a plain capital inside a word is most often a slip for.
SMALL_CAP = {"A": "ᴀ", "E": "ᴇ", "I": "ɪ", "L": "ʟ"}


def _notation_codepoints(text: str, rules: keying.Rules) -> list[int]:
    """Codepoints a `resolved` field is expected to name.

    Any combining mark at all (Unicode category Mn), not only the inventory's: a mark
    foreign to it (ring below for dot below) is the error this module exists to catch.

    **Not counted**: a mark on one of `detectors.ORTHOGRAPHIC_BASES`' bases, which is
    ordinary spelling: U+0306 on и is Cyrillic й under NFD, U+0308 on o/u/i is ö/ü/ï in a
    name. `resolved` accounts for marks a reader *settled*; asking for an account of й
    would get an invented one, indistinguishable from a real one.

    The table is an exclusion list, so a mark on any base it does not name still counts:
    `ŭ`/`ĭ` (§2.2/§2.6), `ä`/`ë` (§2.3; `Geëk Land` on `1-048`), and any novel one. Why
    the test is a set of bases and not of scripts is at `MARK_LICENSE`.

    A word-medial ASCII A/E/I/L (`detectors.MEDIAL_CAPS`) counts too. A plain 'A' typed
    for ᴀ is invisible to the checks above, so on a line with another slip (`1-100` line
    37) `fix()` would see a false 1-for-1 and swap the wrong pair. **Not in a word all in
    capitals**, `SNĒNĒˊÎQ`, where it is the letter it looks like.
    """
    nfd = unicodedata.normalize("NFD", text)
    notation = rules.inventory | {DOTLESS_I}
    codepoints = [ord(ch) for i, ch in enumerate(nfd)
                 if (ch in notation or unicodedata.category(ch) == "Mn")
                 and not (i and nfd[i - 1] in rules.orthographic_bases.get(ch, ""))]
    return codepoints + [ord(c) for c in _asked_capitals(nfd, rules)]


def _asked_capitals(nfd: str, rules: keying.Rules) -> list[str]:
    """The capitals inside a word that may be small ones keyed wrong."""
    words = [(m.start(), m.end()) for m in TOKEN.finditer(nfd)
             if any(unicodedata.category(c) == "Ll" for c in m.group())
             or sum(c.isupper() for c in m.group()) < 3]
    return [nfd[i] for i in medial_cap_positions(nfd, rules)
            if any(a <= i < b for a, b in words)]


def _stated_codepoints(resolved: str) -> set[int]:
    """Codepoints a `resolved` field names, **decomposed to the corpus's own form**.

    A reader naming `U+00EA` means "ê", as the spec's tables do, but NFD `text` never
    holds that codepoint. Compared literally it leaves one dangling item on each side,
    which `fix()` would take for a clean swap (`1-039` line 38: `e` + `ê` = `eêlh-`).
    """
    out: set[int] = set()
    for h in HEX_RE.findall(resolved):
        for ch in unicodedata.normalize("NFD", chr(int(h, 16))):
            out.add(ord(ch))
    return out


def _stated_but_absent(stated: set[int], text: str) -> set[int]:
    """Codepoints `resolved` names that the text does not contain at all.

    **The two directions of this comparison are not symmetric.** `_notation_codepoints` is
    what a `resolved` field is *obliged* to name. A reader may name more (`2-042`: the
    hyphen of `Čiñeiˊ-ñew`, the superscript of `Peruˊten³`), so this direction compares
    against every character of the text. It catches a `resolved` describing a keying
    decision the text does not exhibit, which would argue an adjudicator into undoing
    correct work.
    """
    return stated - {ord(ch) for ch in unicodedata.normalize("NFD", text)}


def _keyed_by_hand(rec: dict, text: str, root: Path) -> str:
    """The part of a reading the reader's own eyes produced.

    A line with no `as_typed` is all its own; otherwise it is `as_typed` with the
    handles cut out. A `{?key}` is the reader's own word, spelled another way.
    """
    from .lookup import HANDLE, spell

    typed = rec.get("as_typed", "")
    return spell(HANDLE.sub("", typed), root)[0] if typed else text


def _handle_issues(idx: str, rec: dict, text: str, root: Path,
                   lex=None) -> list[dict]:
    """The provenance record and the reading must agree, or neither is evidence.

    Pass `lex`: without it `expand` walks the whole corpus for every line carrying
    `as_typed`.

    **Never report every hand-typed form the lookup could have supplied.** That would fire
    on ordinary correct reading on nearly every Tier-1 line, and would press the reader to
    stop looking at the raster. `_named_key_issues` is the narrow arm: it fires only where
    the proposal named the key itself.
    """
    from .lookup import HANDLE, SPELLED, expand

    out = []
    typed = rec.get("as_typed", "")
    if typed and not (HANDLE.search(typed) or SPELLED.search(typed)):
        out.append(issue(idx, "as_typed carries no handle",
                         detail="the field keeps the keys a line was written "
                                "with; with none in it, it records nothing"))
    elif typed:
        corpus = lex() if callable(lex) and HANDLE.search(typed) else lex
        want, refusals = expand(typed, root,
                                idx=None if callable(corpus) else corpus)
        if refusals:
            out.append(issue(idx, "as_typed no longer resolves",
                             detail="; ".join(refusals)))
        elif unicodedata.normalize("NFD", want) != unicodedata.normalize("NFD",
                                                                         text):
            out.append(issue(idx, "as_typed does not expand to text",
                             detail=f"expands to {want!r}, line holds {text!r} — "
                                    "one of them was edited without the other, so "
                                    "neither is a record of what happened"))
    if "{" in text or "}" in text:
        out.append(issue(idx, "brace in the reading",
                         detail="no page keys a brace; this is a handle that was "
                                "never expanded, or a character belonging in a "
                                "note rather than in the text"))
    return out


def _bare(token: str) -> str:
    return unicodedata.normalize("NFD", token).strip(EDGE_PUNCT).casefold()


def _kept(lines: dict) -> set[str]:
    """The words the page's reader says are meant as printed, on any line of it."""
    return {_bare(f) for rec in lines.values()
            if isinstance(p := rec.get("as_printed"), dict) for f in p}


def new_forms(lines: dict, root: Path, lex) -> list[dict]:
    """The page's words that are a letter or a mark away from one the book has
    (`lookup.near_forms`), each once: `{line, text, form, near}`.

    Asked of a word with a character of the inventory, one `{?key}` spells and one on a
    `native` list. A word broken at a line's end is asked about whole, on its first line.
    One kept with `as_printed` anywhere on the page has its answer and is left out.
    """
    from .detectors import TOKEN, bears_inventory, tier2
    from .lookup import SPELLED, near_forms, spell
    from .marks import HandleTableError, MarksConfigError, handle_table, stemmer
    if lex is None:
        return []
    try:
        rules = keying.rules(root)
        handle_table(root)
    except HandleTableError:
        return []                       # a text with no key table has nothing to be near
    cut = stemmer(root)
    kept = _kept(lines)
    found: dict[str, tuple[str, str]] = {}
    tail = ""                           # what the line before left for this one
    for idx, rec in sorted(lines.items(), key=key_order):
        text = unicodedata.normalize("NFD", rec.get("text") or "")
        after = unicodedata.normalize("NFD", (lines.get(
            str(int(idx) + 1)) or {}).get("text") or "") if idx.isdigit() else ""
        words = [m.group() for m in TOKEN.finditer(text)]
        if tail and words:
            words = words[1:]
        tail = after.split()[0] if words and text.endswith("-") and after.split() else ""
        if tail:
            words[-1] = words[-1].rstrip("-") + tail
        listed = {f.strip(EDGE_PUNCT) for f in
                  unicodedata.normalize("NFD", rec.get("native") or "").split()}
        asked = [spell(m.group(0), root)[0]
                 for m in SPELLED.finditer(rec.get("as_typed") or "")]
        for w in words:
            w = w.strip(EDGE_PUNCT)
            if w in listed or cut(w) in listed or (
                    not tier2(w, rules) and bears_inventory(w, rules)):
                asked.append(cut(w))
        for w in asked:
            if _bare(w) not in kept:
                found.setdefault(w.casefold(), (idx, text, w))
    if not found:
        return []
    try:
        corpus = lex() if callable(lex) else lex
    except MarksConfigError:
        return []
    return [{"line": idx, "text": text, "form": w, "near": near}
            for idx, text, w in found.values() if (near := near_forms(w, root, corpus))]


def _new_form_issues(asked: list[dict], odd: Collection[str], severity: str) -> list[dict]:
    """What `new_forms` asks, as issues. The answer is the reader's: the line corrected, or
    the word kept with `as_printed`."""
    out = []
    for q in asked:
        if q["form"] in odd:
            continue
        seen = "; ".join((f"{{{n['key']}}} " if n["key"] else "")
                         + f"{n['form']} ({len(n['refs'])} p."
                         + ("" if n["confirmed"] else ", unconfirmed") + ")"
                         for n in q["near"][:4])
        out.append(issue(q["line"], "close to a word the book has", token=q["form"],
                         detail=f"{seen} — look at both; correct the line, or keep the "
                                "word with `as_printed`, saying what the scan shows",
                         severity=severity))
    return out


#: A swap of letters made this often between the draft and one page is the draft's habit
#: (it reads the *Materials*' final hard sign as a soft one 5 to 28 times a page).
DRAFT_HABIT = 3


def _letters(word: str) -> str:
    """The word bare of marks, and of whatever stands at either end that is no letter."""
    bare = "".join(c for c in unicodedata.normalize("NFD", word)
                   if not unicodedata.combining(c))
    at = [i for i, c in enumerate(bare) if c.isalpha()]
    return bare[at[0]:at[-1] + 1] if at else ""


def _swap(was: str, now: str) -> tuple[str, str] | None:
    """The one or two letters in a row two words part at: `io`, `oi` for vioces, voices."""
    a = 0
    while a < min(len(was), len(now)) and was[a] == now[a]:
        a += 1
    b = 0
    while b < min(len(was), len(now)) - a and was[-1 - b] == now[-1 - b]:
        b += 1
    x, y = was[a:len(was) - b], now[a:len(now) - b]
    return (x, y) if (x or y) and max(len(x), len(y)) <= 2 else None


def changed_words(lines: dict, ref: str, root: Path) -> list[dict]:
    """The page's ordinary words that part from the draft's by a letter or two:
    `{line, text, form, draft}`, each once.

    A misprint put right in silence looks like this, and so does one invented; nothing
    else shows either, both being good words. Asked of words of four letters or more, native
    ones left out (`new_forms` asks about those), and of no swap the draft makes all over
    the page. One kept with `as_printed` has been looked at.
    """
    from collections import Counter
    from difflib import SequenceMatcher

    from .detectors import TOKEN, bears_inventory, tier2
    if not (draft := _draft(ref, root)):
        return []
    rules, kept = keying.rules(root), _kept(lines)
    seen: list[tuple[tuple[str, str], dict]] = []
    for idx, rec in sorted(lines.items(), key=key_order):
        text = unicodedata.normalize("NFD", rec.get("text") or "")
        listed = {_letters(f) for f in (rec.get("native") or "").split()}
        was = [w for m in TOKEN.finditer(draft.get(idx, "")) if (w := _letters(m.group()))]
        now = [(w, m.group().strip(EDGE_PUNCT)) for m in TOKEN.finditer(text)
               if (w := _letters(m.group()))]
        for op, a, b, c, d in SequenceMatcher(None, was, [w for w, _ in now],
                                              autojunk=False).get_opcodes():
            if op != "replace" or b - a != d - c:
                continue
            for x, (y, form) in zip(was[a:b], now[c:d], strict=True):
                if (len(y) < 4 or not y.isalpha() or y in listed or _bare(form) in kept
                        or (bears_inventory(form, rules) and not tier2(form, rules))
                        or not (swap := _swap(x.casefold(), y.casefold()))):
                    continue
                seen.append((swap, {"line": idx, "text": text, "form": form, "draft": x}))
    often = Counter(swap for swap, _ in seen)
    out: dict[str, dict] = {}
    for swap, q in seen:
        if often[swap] < DRAFT_HABIT:
            out.setdefault(q["form"].casefold(), q)
    return list(out.values())


def _changed_word_issues(asked: list[dict]) -> list[dict]:
    return [issue(q["line"], "an ordinary word the draft reads otherwise", token=q["form"],
                  detail=f"the draft has {q['draft']}: read the word on the pairs image a "
                         "letter at a time, and key what is printed, whichever it is",
                  severity=ADVISORY) for q in asked]


def _spelled_issues(idx: str, rec: dict, root: Path, lex) -> list[dict]:
    """A word spelled with `{?key}` that the book already has: `{key}` would say so."""
    from .lookup import SPELLED, _resolve_cased, spell
    from .marks import MarksConfigError
    spelled = {spell(m.group(0), root)[0]: m.group(1)
               for m in SPELLED.finditer(rec.get("as_typed") or "")}
    if lex is None or not spelled:
        return []
    try:
        corpus = lex() if callable(lex) else lex
    except MarksConfigError:
        return []
    return [issue(idx, "spelled as new, and the book already has it", token=w,
                  detail=f"write {{{key}}}", severity=ADVISORY)
            for w, key in spelled.items()
            if _resolve_cased(key, root, 1, corpus)[0] == w]


#: A token in a `note` shaped like a lexicon key — bare ASCII carrying at least
#: one of the key alphabet's marks, so ordinary English prose in a note does not
#: match and `Cf. lexicon key taka'lhi_n` does.
_NOTE_KEY = re.compile(r"[A-Za-z][A-Za-z0-9'\-_^.~:)=*+!]*['_^.~:*+]"
                       r"[A-Za-z0-9'\-_^.~:)=*+!]*")

#: The key alphabet's *distinctive* marks: small-cap `_`, caron `^`, circumflex
#: `+`, tilde `~`, diaeresis `:`, and the two dots `.` and `*` where a letter
#: follows (a sentence's full stop and a footnote's asterisk have none). Not the
#: apostrophe, which English prose uses too (`don't`).
_KEY_MARK = re.compile(r"[A-Za-z][A-Za-z0-9'\-)=]*(?:[_^~:+]|[.*][A-Za-z])")

#: On a word boundary: `key` as a substring matches `keyed`, which readers write
#: constantly.
_KEY_WORD = re.compile(r"\b(?:keys?|lexicon|lookup)\b", re.I)


def could_name_key(note: str) -> bool:
    """Whether a `note` could be naming a lexicon key, cheaply.

    The precondition on building the index, which walks the whole corpus. True for a word
    readers use for one, a brace, or a token carrying one of the key alphabet's distinctive
    marks, which catches a key that no word announces.
    """
    note = note or ""
    return ("{" in note or bool(_KEY_WORD.search(note))
            or bool(_KEY_MARK.search(note)))


def _native_issues(idx, rec: dict, text: str, root: Path) -> list[dict]:
    """A form on the line's `native` list, the reading pass's own field, that the text does
    not contain: it was mistyped in one of the two places, and the editor's queue and the
    lexicon read the list. Whether it is spelled as the book spells it is `new_forms`'."""
    forms = unicodedata.normalize("NFD", rec.get("native") or "").split()
    if not forms:
        return []
    from .detectors import TOKEN
    from .marks import stemmer
    cut = stemmer(root)
    # A reader may list a form as its stem (`э́рмэчын` for `э́рмэчын’омъ`): the stem
    # is what is native, so the text's tokens count stemmed as well as whole.
    whole = {m.group().strip(EDGE_PUNCT)
             for m in TOKEN.finditer(unicodedata.normalize("NFD", text))}
    tokens = whole | {cut(t) for t in whole}
    out = []
    for f in forms:
        if f.strip(EDGE_PUNCT) not in tokens:
            out.append(issue(idx, "native form not in the line's text", token=f,
                             detail="`native` lists it, `text` does not set it",
                             severity=ADVISORY))
    return out


def _lexicon_loader(root: Path, exclude: Collection[str]):
    """A zero-argument callable that builds the lexicon index once, on first call.

    `index` walks the whole corpus, and most pages have no token to resolve.
    """
    cache: dict = {}

    def load() -> dict:
        if "idx" not in cache:
            from .lookup import index

            cache["idx"] = (index(root, exclude=exclude, over="read") if exclude
                            else index(root, over="all"))
        return cache["idx"]

    return load


def _one_key_for(token: str, root: Path, text: str,
                 lex: dict | None = None) -> tuple[str, str] | None:
    """`(key, form)` where `token` reaches exactly one usable key the line holds.

    For a note that names the **query** rather than the key: `search` reduces both sides,
    so `Cepa't` reaches `C^e^pa't` where `expand` refuses. `None` on anything but a single
    usable row: picking among several would make this arm settle a spelling.
    """
    from .lookup import bare, search

    # `search` is a substring test over a bare reduction, so a short token is a wildcard:
    # `_NOTE_KEY` finds `n.` inside `takaˊlhɪn.`, and `n` sits in `takalhin`.
    if len(bare(token)) < 4:
        return None
    rows = [r for r in search([token], root, idx=lex)["matches"]
            if r["key"] and r["form"] in text]
    if len(rows) != 1:
        return None
    return rows[0]["key"], rows[0]["form"]


def _named_key_issues(idx: str, rec: dict, text: str, root: Path,
                      lex: dict | None = None) -> list[dict]:
    """A `note` naming a key the line then types by hand.

    It fires only where **the proposal itself names the key** (`3-094`: `Cf. lexicon key
    taka'lhi_n` beside a hand-typed `takaˊlhɪn`): the note cites corroboration the line did
    not take. See `_handle_issues` for why nothing wider is reported.

    **A key the line disagrees with must never be reported.** A reader who names the
    ratified `Eiñewg̣i` and keys the `Eiñeˊwg̣i` it sees (`3-085`) is doing what the contract
    asks. So the test is whether the key's expansion appears in the line, not whether a key
    was mentioned.

    A note may name the query rather than the key (`3-142`: `Cepa't` for `C^e^pa't`);
    `_one_key_for` resolves that, on a single hit only.

    **The index must be leave-one-out, and without one this arm does not run.** A
    finished page's own reading is in the text, so an index containing it hands the
    page a key it alone created: one witness posing as two. `lex is None` means the caller
    had no ref to exclude.
    """
    from .lookup import HANDLE, expand

    note = rec.get("note", "") or ""
    if lex is None or not note:
        return []
    if not could_name_key(note):
        return []
    used = set(HANDLE.findall(rec.get("as_typed", "") or ""))
    named = [t for t in list(HANDLE.findall(note)) + _NOTE_KEY.findall(note)
             if t not in used]
    if not named:
        return []
    # Built here and not before: the index walks the whole corpus.
    lex = lex() if callable(lex) else lex
    out, seen = [], set()
    for cand in named:
        # A key may end in `.` (a form ending in g̣ keys as `...g.`), so the token as
        # written is tried first and a sentence's trailing stop stripped only after.
        variants = (cand, cand[:-1]) if cand.endswith(".") else (cand,)
        if any(v in used or v in seen for v in variants):
            seen.update(variants)
            continue
        seen.update(variants)
        # **Every variant as a key before any of them as a query**: interleaved,
        # `taka'lhi_n.` would be reported as a query reaching `taka'lhi_n`, when the
        # stripped variant is the key itself.
        hit = None
        for tok in variants:
            form, refusals = expand("{" + tok + "}", root, idx=lex)
            if not refusals and form in text:
                hit = (tok, tok, form)
                break
        if hit is None:
            for tok in variants:
                if found := _one_key_for(tok, root, text, lex):
                    hit = (tok, *found)
                    break
        if hit is None:
            continue
        # Both named when they differ, so the proposal is not misquoted.
        wrote, key, form = hit
        named = (f"the key {key!r}" if wrote == key
                 else f"{wrote!r}, which reaches the key {key!r},")
        out.append(issue(
            idx, f"note names {named} and the line types it by hand",
            token=form,
            detail="the corpus supplies these characters and the reading agrees "
                   "with them, so the handle was available and was not used — a "
                   "hand-retyped form must be re-read for a dropped mark, a keyed "
                   "one was ratified elsewhere. Where the page disagrees with the "
                   "corpus, key what you see: this fires only because the line "
                   "already holds exactly what the key expands to",
            severity=ADVISORY))
    return out


def _read_order(ref: str | None, root: Path) -> list[int] | None:
    """The page's lines as its boxes are read, which their numbers need not follow."""
    from .lines import alto_for_lines, page_lines
    from .readings import text_source
    if ref is None:
        return None
    path = text_source(ref, root)[0]
    try:
        path = path if path.exists() else alto_for_lines(ref, root, "mz/ocr")
    except FileNotFoundError:
        return None
    return [r["index"] for r in page_lines(path, root, ref=ref)] if path.exists() else None


def _said(value, field: str, root: Path | None):
    """What a judgement field stores for a value given on the command line: the pairs it
    spells, a key in one written out; or the one line or word it names (`judgements`)."""
    from . import judgements
    if field in judgements.SINGLES:
        return unicodedata.normalize("NFD", str(value))
    pairs = value if isinstance(value, dict) else judgements.parse(value)
    return {_form(k, root): _form(v, root) for k, v in pairs.items()}


def _form(value: str, root: Path | None) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{value!r} is not text")
    return unicodedata.normalize("NFD", _expanded(value, "native", root)[0])


def _expanded(value: str, field: str, root: Path | None) -> tuple[str, str | None]:
    """`(expanded, as typed)` for a reading holding `{key}` or `{?key}`, else
    `(value, None)`. Raises `ValueError` where one does not resolve.

    **Expand on write, never when the review server serves the line**: expanded at serve
    time, every handled line would differ from its proposal and count as a human edit in
    `save_decisions` and `reading corrections`.

    `as_typed` is the provenance record. A reader copying a corpus spelling has collapsed
    two witnesses into one, and this field says so; the review UI's badge is **derived from
    its `{key}`s, never asserted** by the reader.

    `text` and `native` are expanded. A note may mention a handle without meaning it.
    """
    if field not in ("text", "native") or "{" not in value:
        return value, None
    from .lookup import expand

    out, refusals = expand(value, root if root is not None else Path("."))
    if refusals:
        raise ValueError("; ".join(refusals) + ". Nothing was written: a "
                         "half-expanded line records neither what was read nor "
                         "what was meant")
    return out, value


def _validated(field: str, value: str) -> str:
    """`value`, or a refusal naming what the field accepts.

    Only `class` has a closed vocabulary. It is checked at the write because everything
    downstream reads an unknown class as a missing one.
    """
    if field == "class" and value and value not in NOTE_CLASSES:
        raise ValueError(
            f"{value!r} is not a note class — expected one of "
            f"{', '.join(NOTE_CLASSES)}")
    return value


def set_field(path: Path, line: str, field: str, value: str,
              root: Path | None = None) -> dict:
    """Set one line's field, NFD-normalizing on write.

    Use this and not a text editor: a typed `ñ` is U+00F1 where the file holds
    `n`+U+0303, and exact string matching sees two different things.
    """
    _src = path.read_text(encoding="utf-8")
    data = json.loads(_src)
    rec = data.setdefault("lines", {}).setdefault(line, {})
    text, typed = _value(value, field, root)
    before = rec.get(field)
    _put(rec, field, text)
    _set_as_typed(rec, field, typed)
    _write_json(path, data, _src,
                {"by": "reading set", "field": field,
                 "edits": [{"line": line, "from": before, "to": rec.get(field)}]})
    return {"path": str(path), "line": line, "field": field,
            "expanded": typed or ""}


def _value(value, field: str, root: Path | None):
    """`(what the field stores, as typed)` for a value given to `reading set`."""
    from . import judgements
    if field in judgements.FIELDS:
        return _said(value, field, root), None
    if not isinstance(value, str):
        raise ValueError(f"{value!r}: `{field}` takes text")
    text, typed = _expanded(_validated(field, value), field, root)
    return unicodedata.normalize("NFD", text), typed


def _put(rec: dict, field: str, value) -> None:
    """Write a line's field; **an empty value removes any field but `text`.**

    An empty `text` is a reading (the line is blank), so it is kept. An empty `class`,
    `note`, `native` or `resolved` asserts nothing: writing `""` withdraws it."""
    if value or field == "text":
        rec[field] = value
    else:
        rec.pop(field, None)


def _set_as_typed(rec: dict, field: str, typed: str | None) -> None:
    """Record the handles, or **clear the record** when there are none left.

    A handled line later keyed by hand has withdrawn the corpus claim, and a stale
    `as_typed` would leave the review UI badging it as a corpus match.
    """
    if field != "text":
        return
    if typed is None:
        rec.pop("as_typed", None)
    else:
        rec["as_typed"] = unicodedata.normalize("NFD", typed)


def set_fields(path: Path, values: dict, field: str,
               root: Path | None = None) -> dict:
    """Set one field on many lines, in one write. NFD on the way in, as `set_field`.

    A reader agent has a turn cap, and a single-line write costs it two turns. A page whose
    every line needs Tier-1 keying (`1-101`, a list of native names) cannot be finished
    within the cap one line at a time.

    Reports which lines changed and which already held what was asked for.
    """
    _src = path.read_text(encoding="utf-8")
    data = json.loads(_src)
    lines = data.setdefault("lines", {})
    changed, same, expanded = [], [], []
    # **Every line is resolved before any line is written**: one refused handle aborts
    # the call, since a partial write cannot be told from a finished one.
    resolved = {}
    for line, value in values.items():
        try:
            resolved[str(line)] = _value(value, field, root)
        except ValueError as e:
            raise ValueError(f"line {line}: {e}") from e
    edits = []
    for line in sorted(values, key=lambda k: (len(k), k)):
        rec = lines.setdefault(str(line), {})
        new, typed = resolved[str(line)]
        before = rec.get(field)
        after = new if new or field == "text" else None
        (same if before == after else changed).append(str(line))
        if before != after:
            edits.append({"line": str(line), "from": before, "to": after})
        _put(rec, field, new)
        _set_as_typed(rec, field, typed)
        if typed is not None:
            expanded.append(str(line))
    # The journal gets only the lines that changed.
    _write_json(path, data, _src,
                {"by": "reading set (bulk)", "field": field, "edits": edits})
    return {"path": str(path), "field": field, "set": len(values),
            "changed": ",".join(changed), "unchanged": ",".join(same),
            "expanded": ",".join(expanded)}


def shift_lines(path: Path, first: int, last: int, into: int, by: int,
                known: set[str] | None = None,
                decision: Path | None = None) -> dict:
    """Move a run of lines' entries one box, whole, when the boxes sit a line off.

    **The shape it repairs.** A text layer can set a block of rows a whole line off its
    print (`1-432`, `1-342`): one box of the run lies on blank paper or a rule, and one
    printed line has no box until `lines add` gives it one, which appends it after
    the page's last index. `by=1` is a run set a line high: each entry moves down a box,
    the last into the drawn one, and the first is left empty. `by=-1` is a run set a line
    low: each moves up, the first into the drawn one, the last left empty.

    **Whole entries, not fields.** `class`, `note`, `native`, `resolved` and `as_typed`
    travel with their text, which `reading set` cannot do: a text written there is a new
    reading and drops `as_typed`. The vacated box gets an empty `text` and nothing else;
    saying what it is (an `artifact`, and why) is the caller's, with `reading set`.

    `decision`, when it exists, moves by the same map: left in place, an adjudication would
    be restored onto the neighbouring line. Every check runs before either file is written.
    """
    if by not in (1, -1):
        raise ValueError(f"--by is 1 (the run sits a line high) or -1 (a line "
                         f"low), not {by}")
    if not first < last:
        raise ValueError(f"the run {first}..{last} must name at least two lines, "
                         "first before last")
    if first <= into <= last:
        raise ValueError(f"{into} is inside the run {first}..{last}: the drawn box "
                         "takes the text that leaves the run, so it lies outside it")
    run = [str(i) for i in range(first, last + 1)]
    if known is not None:
        missing = [k for k in [*run, str(into)] if k not in known]
        if missing:
            raise ValueError(f"no line {', '.join(missing)} on the page — give the "
                             "missing line its box with `lines add` first; its index is the "
                             "one it is given there")
    # The map, old index -> new. The end that leaves the run goes into the drawn
    # box; the other end is vacated.
    if by == 1:
        moves = {run[i]: run[i + 1] for i in range(len(run) - 1)} | {run[-1]: str(into)}
        vacated = run[0]
    else:
        moves = {run[i]: run[i - 1] for i in range(1, len(run))} | {run[0]: str(into)}
        vacated = run[-1]

    def remap(lines: dict, what: str) -> dict:
        held = lines.get(str(into))
        if held and (held.get("text") if isinstance(held, dict) else held):
            raise ValueError(f"{what} line {into} already holds text; the drawn box "
                             "must be empty before a text moves into it")
        out = {k: v for k, v in lines.items() if k not in moves}
        out.pop(str(into), None)
        for old, new in moves.items():
            if old in lines:
                out[new] = lines[old]
        return out

    _src = path.read_text(encoding="utf-8")
    data = json.loads(_src)
    lines = data.setdefault("lines", {})
    new_lines = remap(lines, "proposal")
    new_lines[vacated] = {"text": ""}
    dec_src = dec = None
    if decision is not None and decision.exists():
        dec_src = decision.read_text(encoding="utf-8")
        dec = json.loads(dec_src)
        dec["lines"] = remap(dec.get("lines", {}), "decision")

    def ordered(d: dict) -> dict:
        return dict(sorted(d.items(), key=lambda kv: (len(kv[0]), kv[0])))

    data["lines"] = ordered(new_lines)
    act = {"by": "reading shift", "first": first, "last": last, "into": into,
           "by_lines": by, "moves": moves, "vacated": vacated}
    _write_json(path, data, _src, act)
    moved_decisions = []
    if dec is not None:
        moved_decisions = [old for old in moves
                           if old in json.loads(dec_src).get("lines", {})]
        dec["lines"] = ordered(dec["lines"])
        _write_json(decision, dec, dec_src, act)
    return {"path": str(path), "moved": len(moves),
            "map": ", ".join(f"{o}->{n}" for o, n in moves.items()),
            "vacated": vacated, "decisions_moved": ",".join(moved_decisions)}


def _write_json(path: Path, data: dict, original: str, act: dict,
                stamp: str | None = None) -> None:
    """Serialize back in the indentation the file already used, durably.

    `--path` lets these editors target `decision.json`, which `review.save_decisions`
    writes at `indent=1`; imposing `indent=2` there would bury a correction in a
    whole-file diff. A file with no indented line to measure gets `indent=2`.

    Copy to `.prev`, write a pid-named temp, `replace()`, then append to an append-only
    journal. The `.prev` and the journal are what let these editors write without
    `--commit` (VERBS.md, Conventions). All are gitignored recovery data, not a store.

    **The journal records both sides of each edit**, unlike `save_decisions`', which
    replays forward from the proposal: the file guarded here is the base itself, so `from`
    is what makes a save reversible.

    `act` is the caller's account of the edit (verb, line, field). `stamp` is injectable
    for tests.
    """
    indent = 2
    for ln in original.splitlines()[1:]:
        stripped = ln.lstrip(" ")
        if stripped and stripped != ln:
            indent = len(ln) - len(stripped)
            break
    trailing = "\n" if original.endswith("\n") else ""
    text = json.dumps(data, ensure_ascii=False, indent=indent) + trailing

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        # From the file and not from `original`, so `.prev` is what was on disk.
        path.with_name(path.name + ".prev").write_bytes(path.read_bytes())
    tmp = tmp_for(path)
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)

    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with path.with_name(path.stem + ".jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, **act}, ensure_ascii=False) + "\n")


def _parse_which(which: str, count: int) -> list[int]:
    """0-based occurrence indices `which` selects, out of `count` found.

    "all" (every occurrence), "first", "last", a bare 1-based index ("3"),
    or a 1-based inclusive range ("2:4"). An out-of-range index is returned as
    asked; the caller refuses it.
    """
    if which == "all":
        return list(range(count))
    if which == "first":
        return [0] if count else []
    if which == "last":
        return [count - 1] if count else []
    if ":" in which:
        lo, hi = which.split(":", 1)
        return list(range(int(lo) - 1, int(hi)))
    return [int(which) - 1]


def _typed_after(typed: str, text: str, spans: list[tuple[int, int]], put: str,
                 root: Path | None) -> str | None:
    """`as_typed` once each span of `text` has been replaced by `put`: `""` where no key is
    left in it, `None` where it did not make `text` to begin with.

    A keyed word an edit reaches into is no longer what its key says, so what is left of it
    is written out; every other word keeps its key."""
    from .lookup import HANDLE, SPELLED

    pieces: list[tuple[str, str]] = []           # (as written, as it stands in the text)
    at = 0
    for m in sorted([*HANDLE.finditer(typed), *SPELLED.finditer(typed)],
                    key=lambda m: m.start()):
        pieces += [(c, c) for c in typed[at:m.start()]]
        form, _ = _expanded(m.group(0), "text", root)
        pieces.append((m.group(0), unicodedata.normalize("NFD", form)))
        at = m.end()
    pieces += [(c, c) for c in typed[at:]]
    if "".join(p[1] for p in pieces) != text:
        return None
    out, at = [], 0
    for wrote, stands in pieces:
        end = at + len(stands)
        if not any(a < end and at < b for a, b in spans):
            out.append(wrote)
        else:
            for i, c in enumerate(stands, at):
                if any(a == i for a, _ in spans):
                    out.append(put)
                if not any(a <= i < b for a, b in spans):
                    out.append(c)
        at = end
    wrote = "".join(out)
    return wrote if HANDLE.search(wrote) or SPELLED.search(wrote) else ""


def replace_in_field(path: Path, line: str, field: str, old: str, new: str,
                     which: str = "all", root: Path | None = None) -> dict:
    """Replace occurrence(s) of `old` with `new` in one line's field.

    For one wrong character in an otherwise correct line, where retyping the whole field
    with `set_field` risks a second slip.

    `which` selects among matches of `old`, left to right: see `_parse_which`. Matching and
    the write-back both happen in NFD, as in `set_field`. Raises ValueError if `old`
    doesn't occur, or `which` names an occurrence that doesn't exist: it never silently
    replaces fewer than asked.

    `new` may hold keys, as a value for `set_field` may, and a line's `as_typed` takes the
    same edit (`_typed_after`).
    """
    _src = path.read_text(encoding="utf-8")
    data = json.loads(_src)
    rec = data.get("lines", {}).get(line)
    if rec is None:
        raise KeyError(f"no line {line!r} in {path}")
    if not isinstance(rec.get(field, ""), str):
        raise ValueError(f"`{field}` holds pairs, not text: write it again with --value")
    text = unicodedata.normalize("NFD", rec.get(field, ""))
    old_n = unicodedata.normalize("NFD", old)
    new_n = unicodedata.normalize("NFD", new)
    if not old_n:
        raise ValueError("--old must not be empty")
    positions = []
    start = 0
    while True:
        i = text.find(old_n, start)
        if i == -1:
            break
        positions.append(i)
        start = i + len(old_n)
    if not positions:
        raise ValueError(f"{old!r} does not occur in line {line} field {field!r}")
    selected = _parse_which(which, len(positions))
    bad = [i for i in selected if i < 0 or i >= len(positions)]
    if bad:
        raise ValueError(f"{which!r} out of range: only {len(positions)} "
                         f"occurrence(s) of {old!r} found")

    out, typed = _expanded(new_n, field, root)
    spans = [(positions[i], positions[i] + len(old_n)) for i in selected]
    if field == "text" and (typed or "as_typed" in rec):
        wrote = _typed_after(rec.get("as_typed", text), text, spans, new_n, root)
        if wrote is not None:
            _set_as_typed(rec, field, wrote or None)
    new_text = text
    for a, b in sorted(spans, reverse=True):
        new_text = new_text[:a] + out + new_text[b:]
    before = rec[field]
    rec[field] = unicodedata.normalize("NFD", new_text)
    _write_json(path, data, _src,
                {"by": "reading set --old", "field": field, "which": which,
                 "edits": [{"line": line, "from": before, "to": rec[field]}]})
    return {"path": str(path), "line": line, "field": field, "old": old,
            "new": new, "which": which, "occurrences": len(positions),
            "replaced": len(selected)}


def line_codepoints(path: Path, line: str | None = None,
                    field: str = "text") -> list[dict]:
    """Non-ASCII characters in a line's field, named, and any ASCII letter inside
    a word of another script (`codepoints.spot_check`): a typed-mark spot check.

    Not a substitute for `check()`/`resolved`: this names what is in the text (e.g.
    "U+0131 LATIN SMALL LETTER DOTLESS I" where U+026A ɪ was intended) and does not know
    what was *meant*.

    `line` omitted means every line on the page, each row carrying its own `line`.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    lines = data.get("lines", {})
    if line is not None:
        rec = lines.get(line)
        if rec is None:
            raise KeyError(f"no line {line!r} in {path}")
        return [{"line": line, **r} for r in spot_check(_as_text(rec.get(field, "")))]
    return [{"line": k, **r} for k, rec in lines.items()
            for r in spot_check(_as_text(rec.get(field, "")))]


def _as_text(value) -> str:
    """A field as one string: the pairs a judgement holds, in order."""
    return " ".join(f"{k} {v}" for k, v in value.items()) if isinstance(value, dict) else value


def check(path: Path, ref: str | None = None, root: Path = Path("."),
          cohort: Collection[str] | None = None, lex=None,
          corpus: list[tuple[str, str]] | None = None, lex_all=None) -> list[dict]:
    """Every issue record for one proposal: its text against its `resolved`, and the
    detectors that need no `resolved`.

    A straight apostrophe is flagged unconditionally, on any token: it is never a genuine
    reading, only a possessive that should be curly or a mistyped stress mark.
    `detectors.suffix_mark_flags` (keying_spec §5.1) is unconditional too.

    Given a `ref`, also runs the two deterministic arms of `marks.page_issues`: a form
    whose confusable the corpus almost never sets, and one word spelled two ways. Without
    one they are skipped, since leave-one-out needs to know which page to leave out.

    **Overlap with `suffix_mark_flags` is wanted, not deduplicated.** A bare `-gɪn` draws
    both that flag and a rare-form issue; they are independent witnesses to one defect.
    """
    rules = keying.rules(root)
    apostrophe_issues = {
        "english": "straight apostrophe on an English token (§1: the book "
                   "sets curly ’ in English prose too — same rule as the "
                   "quote pair; not Tier-1, so no licensing exception applies)",
        "unlicensed": "apostrophe inside a Tier-1 form (§2.1: no licensed "
                      "position — a mistyped stress mark U+02CA)",
        "prose": "straight apostrophe where the book prints curly ’ (the "
                 "text's keying rules: the apostrophe is printed, not a "
                 "mistyped stress)",
    }
    data = json.loads(path.read_text(encoding="utf-8"))
    from .judgements import unpacked
    unpacked(data.get("lines", {}))
    out = []
    # A word the reader looked at and kept is not asked about again on this page.
    kept = _kept(data.get("lines", {}))
    out += _segmenter_missed_issues(data)
    out += _footnote_issues(data, rules.on("footnote_paren_opener"))
    if ref is not None:
        from .marks import page_issues

        out += _running_head_issues(data, ref, root)
        out += [i for i in page_issues(path, ref, root, cohort, corpus)
                if _bare(i["token"]) not in kept]
    # Leave-one-out or nothing: see `_named_key_issues`. `cohort` is every ref in this
    # run, so a form two siblings introduced cannot come back as either one's prior. A
    # caller checking several refs should build the loader once and pass it; the walk is
    # the whole corpus.
    if lex is None and ref is not None:
        lex = _lexicon_loader(root, cohort or {ref})
    # **Two indexes, and they are not interchangeable.** `_named_key_issues` asks what an
    # *independent* witness would have offered, so its index excludes the cohort.
    # `_handle_issues` asks whether a used handle still resolves, and must see everything:
    # a handle whose key comes from a sibling is legitimate.
    if lex_all is None:
        lex_all = _lexicon_loader(root, ())
    from .judgements import issues as judgement_issues
    from .rulings import meant
    odd = meant(root, ref or "")
    out += judgement_issues(data.get("lines", {}), root, _read_order(ref, root))
    # A page being read has to answer; one already confirmed is only told.
    from .line_order import gt_alto
    reading = ref is not None and not gt_alto(ref, root).exists()
    out += _new_form_issues(new_forms(data.get("lines", {}), root, lex), odd,
                            DEFECT if reading else ADVISORY)
    if ref is not None:
        out += _added_end_issues(added_ends(data.get("lines", {}), ref, root),
                                 DEFECT if reading else ADVISORY)
    if reading:
        out += _unread_issues(data.get("lines", {}), ref, root)
        out += _changed_word_issues(changed_words(data.get("lines", {}), ref, root))
    for idx, rec in sorted(data.get("lines", {}).items(), key=key_order):
        # A line with no `text` key is not a blank line, which is keyed `""`: some other
        # field was set on it and it was never keyed (a note on a line, `1-063` l12).
        if "text" not in rec:
            out.append(issue(idx, "line has no text field",
                             detail="key it (an empty box is \"\") or remove the entry"))
        text = rec.get("text", "")
        resolved = rec.get("resolved", "")
        nclass, note = rec.get("class", ""), rec.get("note", "")
        if nclass and nclass not in NOTE_CLASSES:
            out.append(issue(idx, f"unknown note class {nclass!r}",
                             detail="one of " + ", ".join(NOTE_CLASSES)))
        if reading and nclass == "doubt":
            out.append(issue(idx, "a doubt names no word", token=note[:40],
                             detail="`reading set --field doubt 'the word => what else it may "
                                    "be'`, so that a second reader can be shown it"))
        if nclass and not note:
            out.append(issue(idx, "note class with no note",
                             detail=f"class {nclass!r} asserts nothing"))
        # Advisory though satisfiable: gating would press a reader to drop an observation
        # that fits no class, and a noted line is undimmed in review without one.
        if note and not nclass:
            out.append(issue(idx, "note with no class (which of "
                             + "/".join(NOTE_CLASSES) + " is it?)",
                             severity=ADVISORY))
        for m in keying.WORD.finditer(text):
            if left := rules.unfolded_latin(m.group()):
                out.append(issue(idx, "word mixes Cyrillic with unfolded Latin",
                                 token=m.group(),
                                 detail=f"{left!r}: a Latin letter the word fold "
                                        "has no Cyrillic pair for leaves the whole "
                                        "word unfolded; key what the scan shows"))
        out += _handle_issues(idx, rec, text, root, lex_all)
        out += _named_key_issues(idx, rec, text, root, lex)
        out += _native_issues(idx, rec, text, root)
        out += _spelled_issues(idx, rec, root, lex)
        for hit in apostrophe_flags(text, rules):
            if hit["token"].strip(EDGE_PUNCT) in odd:
                continue
            out.append(issue(idx, apostrophe_issues[hit["kind"]],
                             token=hit["token"],
                             context=hit.get("context", hit["token"])))
        for hit in suffix_mark_flags(text, rules):
            if hit["token"].strip(EDGE_PUNCT) in odd or _bare(hit["token"]) in kept:
                continue
            out.append(issue(idx, f"bare suffix, expected "
                             f"{hit['expected']!r} (§5.1: strong corpus-wide "
                             "bare-vs-marked skew for this shape) — check for a "
                             "dropped mark", token=hit["token"],
                             severity=ADVISORY))
        # **Scoped to what the reader keyed.** `resolved` documents marks settled at the
        # raster; a handle's glyphs came whole from the corpus, and demanding an account
        # of them would get an invented one.
        present = set(_notation_codepoints(_keyed_by_hand(rec, text, root), rules))
        if not present:
            continue
        stated = _stated_codepoints(resolved)
        if not stated and not resolved:
            out.append(issue(idx, "notation with no resolved field",
                             detail=f"in text: {_cps(present)}"))
            continue
        extra_in_text = present - stated
        extra_in_resolved = _stated_but_absent(stated, text)
        if extra_in_text or extra_in_resolved:
            sides = []
            if extra_in_text:
                sides.append(f"in text not resolved: {_cps(extra_in_text)}")
                sides += [f"a plain capital {chr(c)} stands inside a word: key the small one, "
                          f"`{SMALL_CAP[chr(c)]}`, if that is printed, or write "
                          f"`{chr(c)} = U+{c:04X}`" for c in sorted(extra_in_text)
                          if chr(c) in SMALL_CAP]
            if extra_in_resolved:
                sides.append(f"in resolved not text: {_cps(extra_in_resolved)}")
            out.append(issue(idx, "resolved/text mismatch",
                             detail="; ".join(sides)))
    return out


def _segmenter_missed_issues(data: dict) -> list[dict]:
    """`segmenter_missed` carrying anything at all. A defect, unconditionally.

    **The field is illegal.** The line store is the source of truth for what lines exist:
    `mz/ocr/` with its fixes (`fixes`). Nothing downstream of it, a
    proposal included, may propose a line into existence. A reader who finds text with no
    box keys nothing and says so in its report; `harness lines add` gives
    it a box, and the page is read again.

    An **empty** block is inert and does not fire; `fix` strips it.
    """
    block = data.get("segmenter_missed")
    if not block:
        return []
    return [issue("-", "`segmenter_missed` is illegal — the line store is the "
                       "upstream source of truth and a proposal may not propose "
                       "a line into existence. Printed matter with no box is "
                       "upstream human action: report it to the human, key "
                       "nothing, and let it be given a box with `harness lines add` "
                       "before the page is read against it.",
                  detail=f"block holds {len(block)}")]


#: How alike two texts of one line are, at least, however much of it was corrected.
SAME_LINE = 0.6


def _draft(ref: str, root: Path) -> dict[str, str]:
    """`mz/ocr/`'s lines by index, by name and never `gt/ocr/`: a finished page's text was
    written from its own reading, and a check would compare a reading with itself."""
    from .lines import alto_for_lines, page_lines
    from .recognize import MZDIR
    alto = alto_for_lines(ref, root, MZDIR)
    if not alto.exists():
        return {}
    return {str(r["index"]): (r.get("text") or "").rstrip()
            for r in page_lines(alto, root, ref=ref)}


def _unread_issues(lines: dict, ref: str, root: Path) -> list[dict]:
    """The page's lines the proposal leaves out, as one defect: `reading accept` refuses them.
    Seven agents wrote only what they had changed, and were told the page was clean."""
    from .lines import alto_for_lines, page_lines
    from .recognize import MZDIR
    from .refs import DISCARD_ZONES
    if not lines or not (alto := alto_for_lines(ref, root, MZDIR)).exists():
        return []
    recs = page_lines(alto, root, ref=ref)
    gone = [str(r["index"]) for r in recs
            if r.get("zone") not in DISCARD_ZONES and str(r["index"]) not in lines]
    return [issue(gone[0], f"{len(gone)} of {len(recs)} lines are not in the file",
                  detail=f"lines {', '.join(gone[:12])}{', …' if len(gone) > 12 else ''}: every "
                         "line goes in, changed or not")] if gone else []


def added_ends(lines: dict, ref: str, root: Path) -> list[dict]:
    """Lines ending in punctuation the machine's draft does not end in: `{line, text,
    form, draft}`, `form` the last word with its mark.

    **The commonest fabrication this pass produces**: a line-final comma that is neither on
    the page nor in `mz/ocr`. The recognizer is a competent witness to ASCII punctuation, so
    a disagreement is worth one look at `@100`; a comma it dropped may still be restored.

    **Only the ends are compared.** This once asked only where the rest of the line matched
    the draft, and let any note answer it: 99 commas went into finished pages so, found
    2026-12-27. The answer is `as_printed`, naming the word with its mark.
    """
    draft, out = _draft(ref, root), []
    for idx, rec in sorted(lines.items(), key=key_order):
        text = unicodedata.normalize("NFD", (rec or {}).get("text") or "").rstrip()
        # An empty draft line is a recognizer that returned nothing: no witness.
        if not text or text[-1] not in TERMINAL_PUNCTUATION or not (was := draft.get(idx)):
            continue
        if was[-1] in TERMINAL_PUNCTUATION:
            continue
        said = rec.get("as_printed")
        if isinstance(said, dict) and any(
                k[-1:] == text[-1] and text.endswith(unicodedata.normalize("NFD", k))
                for k in said):
            continue
        out.append({"line": idx, "text": text, "form": text.split()[-1], "draft": was})
    return out


def _added_end_issues(asked: list[dict], severity: str) -> list[dict]:
    return [issue(q["line"], f"line ends {q['text'][-1]!r}, the draft does not",
                  token=q["text"][-1], context=q["text"][-40:],
                  detail="the commonest invention of all, on no page and in no draft: look at "
                         "the pairs image or `@100`; take it out, or keep "
                         f"{q['form']!r} with `as_printed`, saying what the scan shows",
                  severity=severity) for q in asked]


def gt_commas(ref: str, root: Path) -> list[dict]:
    """A finished page's lines ending in a comma its draft lacks: `{ref, line, text, draft}`.

    Each is held against the draft line most like it, since a finished page's lines may
    have been put in another order, and only where that is nearly as long: a draft that lost
    the end of a line says nothing about its comma (1-299 l15). Commas alone: both books' stood at none once the 99 of
    `added_ends` went, while a printed full stop is one the draft drops some 30 times.
    """
    from difflib import SequenceMatcher

    from .line_order import gt_alto
    from .lines import page_lines
    draft = [t for t in _draft(ref, root).values() if t]
    if not draft or not (alto := gt_alto(ref, root)).exists():
        return []
    out = []
    for r in page_lines(alto, root, ref=ref):
        text = (r.get("text") or "").rstrip()
        if not text.endswith(","):
            continue
        alike = {t: SequenceMatcher(None, text, t, autojunk=False).ratio() for t in draft}
        was = max(alike, key=alike.__getitem__)
        if (alike[was] >= SAME_LINE and was[-1] not in TERMINAL_PUNCTUATION
                and len(was) >= 0.8 * len(text)):
            out.append({"ref": ref, "line": r["index"], "text": text, "draft": was})
    return out


def key_order(kv):
    """Sort key for a readings file's `(key, record)` items, whichever space the keys are in.

    Line indices sort numerically; the keys of *The Chukchee*'s caption rulings
    (`review/captions/`: ref, then zone suffix, both zero-padded) lexically.
    """
    return (0, int(kv[0]), "") if kv[0].isdigit() else (1, 0, kv[0])


#: A running head's numbered reference keyed with a space after its comma (`II, 134`
#: where the head sets `II,134.`) or with its number read as a roman numeral (`II, III.`
#: for `II,111.`, `1-345`).
SPACED_HEAD_REF = re.compile(r"\b[IVX]+,(?: \d| ?[IVX]+\.)")


def _running_head_issues(data: dict, ref: str, root: Path) -> list[dict]:
    """A running head's `II,134.` keyed with a space after the comma.

    The reader keys the head from the text-layer copies, which space the comma (`reading zoom`
    refuses every line in a folio zone). All 29 heads of the 1900 *Materials* keyed spaced
    print tight on the scan (counted 2026-12-08), so it is a defect; the head is legible on
    `lines numbered`.

    Only lines whose zone, derived by containment, is a folio zone are asked:
    a comma after a roman numeral is ordinary in running text.
    """
    from .lines import alto_for_lines, page_lines
    from .recognize import MZDIR
    from .refs import FOLIO_ZONES
    alto = alto_for_lines(ref, root, MZDIR)
    if not alto.exists():
        return []
    zone = {str(r["index"]): r.get("zone") for r in page_lines(alto, root, ref=ref)}
    out = []
    for k, rec in data.get("lines", {}).items():
        if zone.get(str(k)) not in FOLIO_ZONES:
            continue
        text = (rec or {}).get("text") or ""
        if m := SPACED_HEAD_REF.search(text):
            # Name only the fault that fired: the roman to fix is the *page* number after
            # the comma, never the section's before it.
            roman = not m.group(0).rstrip(".").split(",")[1].strip().isdigit()
            out.append(issue(k, "spaced reference in a running head",
                             token=m.group(0), context=text,
                             detail=("the page number after the comma is set in "
                                     "digits (II,134.): this is a digit run read "
                                     "as a roman numeral; the section's roman "
                                     "before the comma stays")
                                    if roman else
                                    ("the head sets the reference tight "
                                     "(II,134.): close up the space after the "
                                     "comma; the section's roman before it stays")))
    return out


def _footnote_issues(data: dict, paren_opener: bool = False) -> list[dict]:
    """`detectors.footnote_report` turned into proposal-check's issue records.

    The contract the editor set: markers pass **unexplained** so long as they form a
    continuous run from 1 and each occurs at least twice; a page that fails either wants a
    written reason. Both can fail with nothing miskeyed (a note's reference and text
    straddling a page seam), so `accept` does not refuse on this.

    The reason goes in the proposal's page-level `footnotes` key. It is appended to
    `detail` behind `explained:` rather than deleting the issue, so it still reaches the
    adjudicator.
    """
    recs = [rec for _, rec in sorted(data.get("lines", {}).items(), key=key_order)]
    texts = [rec.get("text", "") for rec in recs]
    rep = footnote_report(texts, paren_opener)
    # "2 rubles" at the head of a wrapped line: the reader has looked, and says it is a figure.
    rep["ascii_openers"] = [op for op in rep["ascii_openers"] if not any(
        texts[op["line"]].startswith(k) for k in recs[op["line"]].get("as_printed") or {})]
    problems = []
    if rep["gaps"]:
        problems.append(f"marker run has gaps: missing {rep['gaps']} from 1..{max(rep['counts'])}")
    if rep["singletons"]:
        problems.append(f"marker(s) {rep['singletons']} occur once; each is printed "
                        "twice (body reference + note opener)")
    # A broken pairing can be the print's, so the reader discharges it by saying why. A
    # bare ASCII opener is the keying's, unless the line's `as_printed` keeps it as a figure.
    pairing_only = not rep["ascii_openers"]
    for op in rep["ascii_openers"]:
        problems.append(f"line {op['line']} opens with bare ASCII {op['digit']!r} — "
                        f"footnote markers are keyed as the superscript digit, never "
                        f"the plain one: {op['text']!r}; a figure of the text's own is kept "
                        "with `as_printed` on its line")
    # The locants the pairing arms ignore. A locant is unpaired by nature, so this must not
    # gate: a reader would pass it by mis-keying `a¹` as `a1` (`1-137`). It is reported
    # because a genuine marker of the same shape would otherwise drop out in silence.
    out = [issue(lo["line"], "figure locant, not a footnote", severity=ADVISORY,
                 token=f"{lo['digit']}", context=lo["text"],
                 detail="a raised numeral labelling a figure sub-part anchors no "
                        "note; excluded from the marker count. Key it as printed.")
           for lo in rep["figure_locants"]]
    if not problems:
        return out
    explained = (data.get("footnotes") or {}).get("note") if \
        isinstance(data.get("footnotes"), dict) else data.get("footnotes")
    detail = "; ".join(problems)
    if explained:
        detail += f" — explained: {explained}"
    # **Explained, it is an advisory**: the reason is all a reader can do about a marker the
    # print itself left unpaired (`1-297`: a body reference ² against its note's ¹).
    return out + [issue("-", "footnote markers", detail=detail,
                        severity=ADVISORY if explained and pairing_only else DEFECT)]


def fix(path: Path, root: Path | None = None) -> dict:
    """Correct a single wrong mark, expand handles, and drop an empty `segmenter_missed`.

    A mark is swapped only where exactly one notation codepoint in `text` has no match in
    `resolved` **and** exactly one codepoint named in `resolved` has no match in `text`.
    Anything less clean is left for `check` to report, never guessed at.

    A medial ASCII A/E/I/L counts in that accounting (`_notation_codepoints`) but is never
    replaced: whether 'A' was meant as ᴀ or is a genuine capital is a reading judgement,
    where ring below for dot below is a slip.
    """
    from . import judgements
    _src = path.read_text(encoding="utf-8")
    data = json.loads(_src)
    changed, edits = [], []
    # With no root given, the text is the nearest ancestor holding a manifest —
    # whose rules judge the proposal. None found is `keying.rules`' refusal.
    text_root = root
    if text_root is None:
        here = Path(path).resolve()
        text_root = next((d for d in here.parents if (d / "project.json").exists()),
                         here.parent)
    rules = keying.rules(text_root)
    if "segmenter_missed" in data and not data["segmenter_missed"]:
        # A non-empty block is never stripped here: `check` reports it, and dropping it
        # would delete the finding along with the field.
        del data["segmenter_missed"]
        changed.append({"line": "-", "replaced": "segmenter_missed", "with": ""})
    for idx, f, said in judgements.unpacked(data.get("lines", {})):
        edits.append({"line": idx, "from": said, "to": data["lines"][idx][f]})
        changed.append({"line": idx, "replaced": said,
                        "with": json.dumps(data["lines"][idx][f], ensure_ascii=False)})
    # Handles are expanded here as well as in `set_field`, because readers write the whole
    # `proposal.json` at once and a `{key}` typed there would reach the store as a brace.
    # Before the codepoint swap below, which must not compare a handle to a codepoint list.
    for idx, rec in data.get("lines", {}).items():
        text, typed = _expanded(rec.get("text", ""), "text", root)
        if typed is not None:
            before = rec.get("text", "")
            rec["text"] = unicodedata.normalize("NFD", text)
            _set_as_typed(rec, "text", typed)
            edits.append({"line": idx, "from": before, "to": rec["text"]})
            changed.append({"line": idx, "replaced": typed, "with": rec["text"]})
        native, typed = _expanded(rec.get("native") or "", "native", root)
        if typed is not None:
            rec["native"] = unicodedata.normalize("NFD", native)
            edits.append({"line": idx, "from": typed, "to": rec["native"]})
            changed.append({"line": idx, "replaced": typed, "with": rec["native"]})
        for f in judgements.PAIRS:
            if not isinstance(pairs := rec.get(f), dict) or "{" not in "".join(
                    f"{k}{v}" for k, v in pairs.items()):
                continue
            rec[f] = _said(pairs, f, root)
            edits.append({"line": idx, "field": f, "from": pairs, "to": rec[f]})
            changed.append({"line": idx, "replaced": " ".join(pairs), "with": " ".join(rec[f])})

    for idx, rec in data.get("lines", {}).items():
        text = rec.get("text", "")
        resolved = rec.get("resolved", "")
        if not resolved:
            continue
        present = set(_notation_codepoints(text, rules))
        stated = _stated_codepoints(resolved)
        extra_in_text = present - stated
        extra_in_resolved = _stated_but_absent(stated, text)
        if len(extra_in_text) != 1 or len(extra_in_resolved) != 1:
            continue
        wrong = chr(next(iter(extra_in_text)))
        if wrong in "AEIL":
            continue  # medial ASCII cap: flagged by check(), never auto-swapped
        right = chr(next(iter(extra_in_resolved)))
        nfd = unicodedata.normalize("NFD", text)
        if nfd.count(wrong) != 1:
            continue  # ambiguous position; do not guess which one
        # NFD on the way out, whatever `resolved` spelled.
        new_text = unicodedata.normalize("NFD", nfd.replace(wrong, right))
        edits.append({"line": idx, "from": text, "to": new_text})
        rec["text"] = new_text
        changed.append({"line": idx,
                        "replaced": f"U+{ord(wrong):04X}", "with": f"U+{ord(right):04X}"})
    if changed:
        _write_json(path, data, _src,
                    {"by": "reading set --fix", "field": "text", "edits": edits})
    return {"path": str(path), "changed": changed}
