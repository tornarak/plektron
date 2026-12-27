"""The editor's notes in a translated text: inline, in the English, where they apply.

**Not annotations** (`annotations`), which link a page to something outside it, **and not a
translator's note** (`translation.TR_NOTE`), which is the model's, inside its English. An
editor's note must outlive every revision of the English, so it has a store of its own
and is laid into the English only when the page is drawn (`lay`).

**Placed by a phrase of the English.** A row names its unit (`src`, the digest the
translation files it under) and the English it follows (`after`). If a revision loses the
phrase the note is never dropped: it sets at the unit's end, and `check` lists it as
`unplaced`, for the editor to re-anchor.

**Ranked as the rulings are.** `status` `ratified` is the editor's own (`by` `ed`)
and renders `⟦Ed. …⟧`; `proposed` is a model's draft (`by` `model:NAME`) and
renders `⟦Ed? …⟧`, marked as awaiting the editor. Ratifying is changing the word.

    edition/editorial/<stem>-PP-NNN.md:
    | src | after | status | by | note |
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .refs import norm_ref

DIR = "edition/editorial"
STATUSES = ("proposed", "ratified")
_BY = re.compile(r"ed|model:[a-z0-9][a-z0-9.-]*")
HEADER = ("| src | after | status | by | note |\n"
          "|---|---|---|---|---|\n")


@dataclass(frozen=True)
class Note:
    src: str
    after: str
    status: str
    by: str
    text: str

    @property
    def marker(self) -> str:
        return f"⟦{'Ed.' if self.status == 'ratified' else 'Ed?'} {self.text}⟧"


def path_for(root: Path, ref: str) -> Path:
    from .layout import stem_for
    return Path(root) / DIR / f"{stem_for(norm_ref(ref), root)}.md"


def load(root: Path, ref: str) -> list[Note]:
    """One page's editor's notes, in file order. `[]` where there are none."""
    from .rulings import Malformed, _table_rows
    p = path_for(root, ref)
    if not p.exists():
        return []
    out = []
    for no, (src, after, status, by, text) in _table_rows(
            p.read_text(encoding="utf-8"), p.name, 5):
        where = f"{p.name}:{no}"
        if not (src and text):
            raise Malformed(f"{where}: src and note are required")
        if status not in STATUSES:
            raise Malformed(f"{where}: status {status!r} — one of {', '.join(STATUSES)}")
        if not _BY.fullmatch(by):
            raise Malformed(f"{where}: by {by!r} — `ed`, or `model:NAME`")
        if by == "ed" and status != "ratified":
            raise Malformed(f"{where}: a note by `ed` is the editor's own, so ratified")
        if "⟦" in text or "⟧" in text:
            raise Malformed(f"{where}: ⟦ ⟧ are the note's own frame, not its words")
        out.append(Note(src, after, status, by, text))
    return out


def lay(en: str, notes: list[Note]) -> str:
    """`en` with each note set after its phrase, or at the end where the phrase is
    gone. Laid in file order, each after the first occurrence of its phrase.

    **The place decides the paragraph, not the spot**: the view sets a note after the
    paragraph it falls in, so the marker carries its phrase, `‹…›`, for the view to
    quote."""
    from .translation import end_of
    for n in notes:
        end = end_of(en, n.after) if n.after else -1
        marker = n.marker
        if n.after:
            marker = marker.replace(" ", f" ‹{n.after}› ", 1)
        if end < 0:
            en = f"{en.rstrip()} {marker}"
        else:
            en = f"{en[:end]} {marker}{en[end:]}"
    return en


def check(root: Path, ref: str, english: dict[str, str]) -> dict:
    """The page's notes against its English: `unplaced` where the phrase is gone,
    `orphaned` where the unit itself is. Both report, never gate: the note stays until the
    editor moves it."""
    from .translation import end_of
    notes = load(root, ref)
    unplaced = [{"src": n.src, "after": n.after} for n in notes
                if n.src in english and n.after and end_of(english[n.src], n.after) < 0]
    orphaned = [{"src": n.src, "note": n.text[:60]} for n in notes
                if n.src not in english]
    return {"notes": len(notes), "unplaced": unplaced, "orphaned": orphaned}


def add(root: Path, ref: str, src: str, after: str, text: str, by: str,
        commit: bool = False) -> dict:
    """Append one note to the page's file, `ratified` for `ed` and `proposed` for
    a model. The phrase must be in the unit's English now."""
    from .atomic import write_atomic
    from .names import Unnamed, expand
    from .translation import end_of, lookup
    ref = norm_ref(ref)
    if "|" in text + after:
        raise ValueError("a note's words and its phrase may not hold `|`")
    if not _BY.fullmatch(by):
        raise ValueError(f"by {by!r} — `ed`, or `model:NAME`")
    english = lookup(root, ref) or {}
    if src not in english:
        raise ValueError(f"{ref}: no English filed under {src}")
    # Either may quote the English it stands in; any other form is `{key}`.
    said = [expand(" ".join(s.split()), root, allowed=english[src]) for s in (text, after)]
    if refused := [r for e in said for r in e.refused]:
        raise Unnamed("; ".join(refused))
    text, after = (e.text for e in said)
    if after and end_of(english[src], after) < 0:
        raise ValueError(f"{ref}: {after!r} is not in that unit's English")
    status = "ratified" if by == "ed" else "proposed"
    row = f"| {src} | {after} | {status} | {by} | {text} |\n"
    p = path_for(root, ref)
    rep = {"ref": ref, "src": src, "after": after, "status": status, "commit": commit,
           "unprinted": " ".join(u for e in said for u in e.unprinted)}
    if commit:
        p.parent.mkdir(parents=True, exist_ok=True)
        old = p.read_text(encoding="utf-8") if p.exists() else HEADER
        write_atomic(p, old + row)
    return rep
