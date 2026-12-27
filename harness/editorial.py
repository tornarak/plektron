"""The editor's notes in a translated text: inline, in the English, where they apply.

**Not annotations** (`annotations`), which link a page to something outside it, **and not a
translator's note** (`translation.TR_NOTE`), which is the model's, inside its English. An
editor's note must outlive every revision of the English, so it is a ruling
(`rulings_db`, `editorial_note`), and is laid into the English only when the page is drawn
(`lay`).

**Placed by a phrase of the English.** A row names its unit (`src`, the digest the
translation files it under) and the English it follows (`after`). If a revision loses the
phrase the note is never dropped: it sets at the unit's end, and `check` lists it as
`unplaced`, for the editor to re-anchor.

**Ranked as the rulings are.** A ratified note renders `⟦Ed. …⟧`; a proposed one, a
model's draft, `⟦Ed? …⟧`, marked as awaiting the editor (`ruling ratify`).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .refs import norm_ref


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


def path_for(root: Path) -> Path:
    return Path(root) / "rulings" / "editorial_note.md"


def load(root: Path, ref: str) -> list[Note]:
    """One page's editor's notes, in file order. `[]` where there are none."""
    from .rulings import _stored
    ref = norm_ref(ref)
    return [Note(r["src"], r["after"], r["status"], r["by"], r["says"])
            for _, r in _stored(root, "editorial_note") if r["page"] == ref]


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
    """Put one note in the database, `ratified` for `ed` and `proposed` for a model. The
    phrase must be in the unit's English now."""
    from . import rulings_db as db
    row = {"page": norm_ref(ref), "src": src, "after": after, "says": text}
    if not db.MAKER.fullmatch(by):
        raise ValueError(f"by {by!r} — `ed`, or `model:NAME`")
    db.name_forms(root, "editorial_note", row)
    if why := db.misplaced(root, "editorial_note", row):
        raise ValueError(why)
    got = db.rule(root, "editorial_note", row, by=by, commit=commit, put=False)
    return {"ref": row["page"], "src": src, "after": row["after"], "status": got["status"],
            "commit": commit}
