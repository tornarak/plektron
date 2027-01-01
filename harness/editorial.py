"""The editor's short notes, set where they apply: below the paragraph they are about.

A ruling on a block of any book (`rulings_db`, `editorial_note`). **Not annotations**
(`annotations`), which link a page to something outside it, **and not a translator's note**
(`translation.TR_NOTE`), which is the model's, inside its English.

**Placed by a phrase**, of the block's English or of its own text as the edition reads it.
A row names its block (`src`, `translation.key`: the digest its English is filed under) and
the words it follows (`after`). It is laid in only as the page is drawn (`lay`), so no
revision of the English drops one: where the phrase is gone it sets at the block's end, and
`lost` lists it, for the editor to place again.

**Ranked as the rulings are.** A ratified note renders `⟦Ed. …⟧`; a proposed one, a
model's draft, `⟦Ed? …⟧`, marked as awaiting the editor (`ruling answer`).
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


def load(root: Path, ref: str) -> list[Note]:
    """One page's editor's notes, in the order the table holds them. `[]` where there are none."""
    from .rulings import status_of, stored
    ref = norm_ref(ref)
    return [Note(r["src"], r["after"], status_of(r), r["by"], r["says"])
            for r in stored(root, "editorial_note") if r["page"] == ref]


def of_page(root: Path, ref: str) -> dict[str, list[Note]]:
    """`load`, by block."""
    out: dict[str, list[Note]] = {}
    for n in load(root, ref):
        out.setdefault(n.src, []).append(n)
    return out


def lay(en: str, notes: list[Note]) -> str:
    """`en` with each note set after its phrase, or at the end where the phrase is
    gone. Each after the first occurrence of its phrase in `en` itself, never in another's
    marker; those at one place in the table's order.

    **The place decides the paragraph, not the spot**: the view sets a note after the
    paragraph it falls in, so the marker carries its phrase, `‹…›`, for the view to
    quote."""
    from .translation import end_of
    at: dict[int, str] = {}
    for n in notes:
        end = end_of(en, n.after) if n.after else -1
        marker = n.marker
        if n.after:
            marker = marker.replace(" ", f" ‹{n.after}› ", 1)
        at[end] = f"{at.get(end, '')} {marker}"
    last = at.pop(-1, "")
    for end in sorted(at, reverse=True):
        en = f"{en[:end]}{at[end]}{en[end:]}"
    return f"{en.rstrip()}{last}" if last else en


def blocks(root: Path, ref: str) -> dict[str, list[str]]:
    """`{src: what a note on the block may follow}`: its English, where it has any, and its
    own text as the edition reads it."""
    from . import translation as T
    from .tei_html import page_source
    out = {src: [en] for src, en in (T.lookup(root, ref) or {}).items()}
    page, _ = page_source(ref, root)
    for el in T.blocks(page) if page else []:
        if src := T.key(el):
            out.setdefault(src, []).append(T.source_text(el))
    return out


def unplaced(notes: list[Note], english: str) -> list[str]:
    """The phrases of these notes that the English does not have."""
    from .translation import end_of
    return [n.after for n in notes if n.after and end_of(english, n.after) < 0]


def lost(root: Path, refs: list[str]) -> list[dict]:
    """Every note whose block or whose words are gone, `{kind, key, cost, why}` as `ruling
    check` lists a row. It is shown still, at its block's end where there is one. **A link to
    nothing is an error**: a reader would be shown it."""
    from .entities import WIKILINK
    from .entities import load as entities
    from .rulings import stored
    from .translation import end_of
    here, out = set(refs), []
    known = None
    texts: dict[str, dict[str, list[str]]] = {}
    for r in stored(root, "editorial_note"):
        def say(cost: str, why: str, r=r) -> None:
            out.append({"kind": "editorial_note", "cost": cost, "why": why,
                        "key": " ".join(filter(None, (r["page"], r["src"], r["after"])))})
        if r["page"] in here:
            if r["page"] not in texts:
                texts[r["page"]] = blocks(root, r["page"])
            said = texts[r["page"]].get(r["src"])
            if said is None:
                say("report", "the page has no such paragraph now")
            elif r["after"] and all(end_of(t, r["after"]) < 0 for t in said):
                say("report", "the paragraph does not have the words it follows")
        for t in WIKILINK.findall(r["says"]):
            known = entities(root) if known is None else known
            if t not in known:
                say("error", f"its [[{t}]] names no entry")
    return out


def find(root: Path, ref: str, after: str) -> str:
    """The one block of the page that has these words. ValueError where none or several do."""
    from .names import expand
    from .translation import end_of
    said = blocks(root, ref)
    e = expand(" ".join(after.split()), root, allowed="\n".join(t for ts in said.values() for t in ts))
    if e.refused:
        raise ValueError("; ".join(e.refused))
    if not e.text:
        raise ValueError("say which words the note follows")
    got = [src for src, ts in said.items() if any(end_of(t, e.text) >= 0 for t in ts)]
    if not got:
        raise ValueError(f"{ref}: no block has {e.text!r}, in the book's text or in English")
    if len(got) > 1:
        raise ValueError(f"{ref}: {len(got)} blocks have {e.text!r}; say more of them")
    return got[0]


def add(root: Path, ref: str, src: str, after: str, text: str, by: str,
        commit: bool = False) -> dict:
    """Put one note in the database, `ratified` for `ed` and `proposed` for a model. Its
    phrase must stand in the block now; with no block given, the one that has it."""
    from . import rulings_db as db
    from .rulings import status_of
    if not db.MAKER.fullmatch(by):
        raise ValueError(f"by {by!r} — `ed`, or `model:NAME`")
    ref = norm_ref(ref)
    row = {"page": ref, "src": src or find(root, ref, after), "after": after, "says": text}
    db.name_forms(root, "editorial_note", row)
    if why := db.misplaced(root, "editorial_note", row):
        raise ValueError(why)
    got = db.rule(root, "editorial_note", row, by=by, commit=commit, put=False)
    return {"ref": ref, "src": row["src"], "after": row["after"], "status": status_of(got),
            "commit": commit}
