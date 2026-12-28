"""Changes to a book's English, block by block, and what is left to do on it.

`translation` holds the blocks and the gate; this is the one writer of
`edition/translations/`. A change is judged for its own block alone, so a page with a fault
elsewhere on it still takes a correction. Each way a block changes (`ROLES`) says who did
it in the block's own record (`translation.WHO`).
"""
from __future__ import annotations

import fcntl
import os
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import translation as T
from .refs import norm_ref

#: How a block's English comes to change:
#: `translate` a block that has none; `edit` as an English text; `read` over by the
#: coordinator, who may set its words right; `hand` by the editor on the screen; `mark` its
#: names alone.
ROLES = ("translate", "edit", "read", "hand", "mark")


_RAISED = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_HANDLE = re.compile(r"(\d+-\d+)\.(\d+)")
_CONTEXT = re.compile(r"\[([^\[\]]+)\]")


@dataclass(frozen=True)
class Change:
    """What is said of one block. `en` None leaves its words; `marks` are names to mark in
    them, `(printed, English words)`; `note` None takes the note away."""
    src: str
    en: str | None = None
    marks: tuple[tuple[str, str], ...] = ()
    note: dict | None = None
    keep_note: bool = True


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


# --- naming a block ---------------------------------------------------------------------

def handle(ref: str, n: int) -> str:
    """The name a block goes by: its page, and its place among the page's blocks."""
    return f"{ref}.{n}"


def of_handle(root: Path, name: str) -> tuple[str, dict]:
    """`(ref, unit)` a handle names now."""
    m = _HANDLE.fullmatch(name.strip())
    if not m:
        raise ValueError(f"{name!r} names no block: PP-NNN.N, as `translation open` gives it")
    ref, n = norm_ref(m.group(1)), int(m.group(2))
    units = T.units(root, ref)
    if not 0 < n <= len(units):
        raise ValueError(f"{name}: the page has {len(units)} blocks to translate")
    return ref, units[n - 1]


# --- marking a name ---------------------------------------------------------------------

def mark(en: str, printed: str, words: str) -> str:
    """`en` with `{{printed|words}}` set round the words that stand for a name.

    `words` may say which ones by the words about them, `the [lad] who came`. They must
    stand in one place only, outside every other name's mark and every note."""
    printed, words = " ".join(_nfd(printed).split()), " ".join(_nfd(words).split())
    inner = _CONTEXT.search(words)
    said = words[:inner.start()] + inner.group(1) + words[inner.end():] if inner else words
    a = inner.start() if inner else 0
    b = a + len(inner.group(1) if inner else words)
    if not said:
        raise ValueError(f"«{printed}»: say which English words stand for it")
    at, taken = _plain(en)
    # A line end inside the English is a space to whoever quotes it.
    plain = "".join(" " if en[i].isspace() else en[i] for i in at)
    hits, i = [], plain.find(said)
    while i >= 0:
        span = at[i + a:i + b]
        if not any(j in taken for j in span) and span[-1] - span[0] == len(span) - 1:
            hits.append((span[0], span[-1] + 1))
        i = plain.find(said, i + 1)
    if len(hits) != 1:
        raise ValueError(
            f"«{printed}»: {said!r} stands {'nowhere' if not hits else f'in {len(hits)} places'}"
            " in the English with no mark on it" + (
                " — give the words about it, as `the [lad] who came`" if hits else ""))
    a, b = hits[0]
    if "\n" in en[a:b]:
        raise ValueError(f"«{printed}»: a mark stays on one line")
    return f"{en[:a]}{{{{{printed}|{en[a:b]}}}}}{en[b:]}"


def _plain(en: str) -> tuple[list[int], set[int]]:
    """Where each character a reader sees stands in the marked English, and which of those
    a mark or a note has already."""
    at: list[int] = []
    taken: set[int] = set()
    pos = 0
    for m in T.MARK.finditer(en):
        at += range(pos, m.start())
        at += range(m.start(2), m.end(2))
        taken |= set(range(m.start(2), m.end(2)))
        pos = m.end()
    at += range(pos, len(en))
    for m in T.INLINE_NOTE.finditer(en):
        taken |= set(range(m.start(), m.end()))
    return at, taken


def unmarked(u: dict, en: str) -> list[str]:
    """The names of a block's source its English does not mark, by their printed words."""
    left = list(u.get("mentions", []))
    for m in T.MARK.finditer(T.split_notes(en)[0]):
        p = _nfd(" ".join(m.group(1).split()))
        if p in left:
            left.remove(p)
    return left


# --- the file ---------------------------------------------------------------------------

@contextmanager
def alone(root: Path) -> Iterator[None]:
    """Nobody else writes the English until this is done: two tales can share a page."""
    d = Path(root) / T.DIR
    d.mkdir(parents=True, exist_ok=True)
    fd = os.open(d, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def before(stored: list[dict], want: list[dict], src: str) -> dict | None:
    """The English a block had before its source was corrected: a unit the page no longer
    holds, standing where this one does. None where that cannot be told."""
    have, now = [u["src"] for u in stored], [u["src"] for u in want]
    if src in have or src not in now:
        return None
    i = now.index(src)
    a = i
    while a > 0 and now[a - 1] not in have:
        a -= 1
    b = i
    while b + 1 < len(now) and now[b + 1] not in have:
        b += 1
    lo = have.index(now[a - 1]) + 1 if a else 0
    hi = have.index(now[b + 1]) if b + 1 < len(now) else len(have)
    gone = [u for u in stored[lo:hi] if u["src"] not in now]
    if len(gone) == b - a + 1:
        return gone[i - a]
    return gone[0] if len(gone) == 1 and a == b else None


def _in_order(units: dict[str, dict], stored: list[dict], want: list[dict]) -> list[dict]:
    """The page's order; a unit the page no longer holds keeps its place after the one it
    followed, which is how `before` finds it."""
    out = [units[u["src"]] for u in want if u["src"] in units]
    prev = None
    for u in stored:
        if u["src"] in units and u not in out and units[u["src"]] not in out:
            at = next((i + 1 for i, x in enumerate(out) if x["src"] == prev), 0)
            out.insert(at, units[u["src"]])
        prev = u["src"] if u["src"] in units else prev
    return out


def put(root: Path, ref: str, changes: list[Change], by: str, role: str,
        commit: bool = False) -> dict:
    """Make these changes to a page's English, each block by itself: `filed`, the blocks
    whose change stands, and `errors`, `{src: why not}` for the others.

    A form is named by its key, `{key}`; one the block has already may stand as it is."""
    from .atomic import write_atomic
    if role not in ROLES:
        raise ValueError(f"role {role!r} — one of {', '.join(ROLES)}")
    ref = norm_ref(ref)
    with alone(root):
        doc = T.load(root, ref) or {"ref": ref, "resp": T.RESP, "units": []}
        want, stored = T.units(root, ref), doc["units"]
        units = {u["src"]: u for u in stored}
        errors: dict[str, list[str]] = {}
        filed: list[str] = []
        was_wrong = _errors(root, ref, doc)
        for c in changes:
            new, why = _changed(root, ref, units, stored, want, c, by, role)
            if new and not why:
                trial = {**units, c.src: new}
                found = _errors(root, ref, {**doc, "units": list(trial.values())}).get(c.src, [])
                same = c.src in units and T.unmark(units[c.src]["en"]) == T.unmark(new["en"])
                # Where the words are as they were, only what the change itself did counts.
                why = [e for e in found if not (same and e in was_wrong.get(c.src, []))]
            if why or new is None:
                errors[c.src] = why
                continue
            units[c.src] = new
            filed.append(c.src)
        gone = [before(stored, want, s) for s in filed]
        for g in gone:
            if g:
                units.pop(g["src"], None)
        if all(u["src"] in units for u in want):          # nothing left they could be before
            here = {u["src"] for u in want}
            units = {s: u for s, u in units.items() if s in here}
        if commit and filed:
            doc["units"] = _in_order(units, stored, want)
            write_atomic(T.path_for(root, ref), T.text_of(doc))
    return {"ref": ref, "filed": filed, "errors": errors, "committed": bool(commit and filed)}


def _errors(root: Path, ref: str, doc: dict) -> dict[str, list[str]]:
    """`{src: [error]}` of the gate."""
    out: dict[str, list[str]] = {}
    if doc["units"]:
        for e in T.check(root, ref, data=doc)["errors"]:
            m = re.match(r"unit ([0-9a-f]+): (.*)", e, re.S)
            out.setdefault(m.group(1) if m else "", []).append(m.group(2) if m else e)
    return out


def _changed(root: Path, ref: str, units: dict[str, dict], stored: list[dict],
             want: list[dict], c: Change, by: str, role: str) -> tuple[dict | None, list[str]]:
    """One unit as the change leaves it, and what the change itself does wrong."""
    from .names import expand
    u = next((x for x in want if x["src"] == c.src), None)
    if u is None:
        return None, ["the page has no such block now: its source was changed"]
    old = units.get(c.src)
    if old is None and c.en is None:
        return None, ["it has no English yet"]
    mine = old is not None and old["by"] == by and not old["edited"]
    if old is not None and role == "translate" and not mine:
        return None, ["it has English already, which an English editor may change"]
    had = before(stored, want, c.src) if old is None else None
    new = dict(old) if old else {"src": c.src, "kind": u["kind"], "en": "", "by": by,
                                 "edited": "", "review": T.UNREAD}
    why: list[str] = []
    allowed = "\n".join(filter(None, ((x or {}).get(k) for x in (old, had) for k in ("en",))))
    if c.en is not None:
        # The editor types a form with its own letters.
        e = expand(_nfd(c.en).strip(), root, markers=True,
                   allowed=_nfd(c.en) if role == "hand" else allowed)
        why += e.refused
        new["en"] = e.text
    for printed, words in c.marks:
        p, w = expand(printed, root, allowed=u["text"]), expand(words, root, allowed=allowed)
        if p.refused or w.refused:
            why += [*p.refused, *w.refused]
            continue
        if " ".join(p.text.split()) not in unmarked(u, new["en"]):
            why.append(f"«{p.text}» is no name of the block that wants a mark")
            continue
        try:
            new["en"] = mark(new["en"], p.text, w.text)
        except ValueError as err:
            why.append(str(err))
    if not c.keep_note:
        new.pop("note", None)
        if c.note:
            e = expand(c.note["text"], root, allowed=u["text"] + "\n" + allowed)
            why += e.refused
            new["note"] = {"class": c.note["class"], "text": e.text}
    if why:
        return new, why
    reworded = old is not None and T.unmark(old["en"]) != T.unmark(new["en"])
    if reworded and old["edited"] == "ed" and by != "ed":
        return new, ["the editor worded this block, and no agent rewords it"]
    why += _lost(root, ref, c.src, old, new, u)
    if had and had.get("edited") == "ed" and by != "ed":
        new["was"] = had["en"]
    if role == "edit" and (old or {}).get("edited") != "ed":
        new |= {"edited": by, "review": T.UNREAD}
    elif role == "read":
        new |= {"review": by} | ({"edited": by} if reworded else {})
    elif role == "hand":
        new.pop("was", None)
        new |= {"review": "ed"} | ({"edited": "ed"} if reworded or old is None else {})
    return new, why


def _lost(root: Path, ref: str, src: str, old: dict | None, new: dict, u: dict) -> list[str]:
    """What the new English drops that a reader follows: a footnote's number, or the words
    one of the editor's notes hangs on."""
    from . import editorial
    first = old["en"] if old else u["text"]
    gone = Counter(_RAISED.findall(first)) - Counter(_RAISED.findall(new["en"]))
    why = [f"the footnote number {n} is gone from the English" for n in gone]
    if old:
        was = {n["after"] for n in editorial.check(root, ref, {src: old["en"]})["unplaced"]}
        why += [f"one of the editor's notes hangs on {n['after']!r}, which is gone from the "
                "English" for n in editorial.check(root, ref, {src: new["en"]})["unplaced"]
                if n["src"] == src and n["after"] not in was]
    return why


# --- on the scan ------------------------------------------------------------------------

def _letters(s: str) -> str:
    return "".join(c for c in _nfd(s).lower() if c.isalpha())


#: How many letters are enough to tell a place on a page by.
_TELLS = 12


def lines_of(root: Path, ref: str, unit: dict) -> tuple[str, str] | None:
    """The first and last printed line of a block, by their ids; None where the page's lines
    do not show it. Told by the letters alone: the text has a word whole that the print breaks
    over two lines, and a note without its number."""
    from .lines import page_lines
    from .readings import text_source
    rows = page_lines(text_source(ref, root)[0], root, ref=ref)
    on = [i for i, r in enumerate(rows) for _ in _letters(r["text"])]
    page, want = "".join(_letters(r["text"]) for r in rows), _letters(unit["printed"])
    if not want:
        return None
    a = page.find(want)
    b = a + len(want)
    if a < 0:
        # A letter differs somewhere: its opening and its close, or the nearest to them there are.
        some = range(0, len(want) - _TELLS + 1)
        first = next(((p, i) for i in some if (p := page.find(want[i:i + _TELLS])) >= 0), None)
        if first is None:
            return None
        a = max(0, first[0] - first[1])
        b = next((p + _TELLS for i in reversed(some)
                  if (p := page.find(want[i:i + _TELLS], first[0])) >= 0), a + _TELLS)
    return rows[on[a]]["line_id"], rows[on[min(b, len(on)) - 1]]["line_id"]
