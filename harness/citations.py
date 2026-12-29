"""Citations of other people's work, and which work each one names.

**It decides the bare surname the man and the book share**, which the alias table cannot:
`person:wrangell` and `source:wrangell-1840` both claim `Wrangell`, so no alias rule may
link it. A page locator after a name is what a citation is: `Wrangell, p. 338` is the
book; `in conversation with Wrangell` (1-036) is the man, and is refused here. A whole
printed siglum (`Boas, Central Eskimo`) is an alias of its `source:` entry
(`entity open --kind printed_name`) and needs nothing from this module. See `docs/edition.md`.

**It never introduces a claim, only chooses among the store's own.** The caller requires
the work it resolves to be one of the entities already claiming the form, so the alias
table stays the gate on "this string may name this entity".

What a citation looks like is the book's own rows (`rulings/reference_pattern`, `cited`).

**Two human-keyed tables and no third witness.** `authorities.sigla` maps `(name, volume,
short title)` to a work, and each `source:` entry names its work with `authority:`. Where
either lookup does not come back with exactly one answer, the citation stays unlinked and
the generator's question stands.
"""

from __future__ import annotations

from collections.abc import Iterable

from .reference_patterns import Patterns


def cited(name: str, after: str, rows: Iterable[dict], pats: Patterns) -> str:
    """The `authorities.json` key this printed siglum names, or `""`.

    `after` is the text that follows the name, and it is the whole of the evidence.

    Where the siglum names one work, any citation-shaped run may stand between: an
    unlisted short title cannot change an answer already decided. Where it names several,
    exactly one of them must print its own discriminator, the volume and short title the store
    gives it; `Hough, Armor` matches the siglum of none of Hough's works, so it comes back empty.
    """
    rows = list(rows)
    cand = [r for r in rows if r.get("name") == name]
    # **A full name cites by its surname**, which is what the sigla hold (`Franz Boas,
    # Central Eskimo, p. 582`). Only where the whole name is no siglum, so a siglum that
    # is itself two words still answers for itself. A short title names its work too, where
    # the author stands before it in the sentence: `(Central Eskimo, p. 581)`, 3-128.
    if not cand:
        cand = [r for r in rows if r.get("short_title") == name]
    if not cand and " " in name:
        cand = [r for r in rows if r.get("name") == name.split()[-1]]
    keys = {r["key"] for r in cand}
    if not keys or "cited" not in pats:
        return ""
    if len(keys) == 1:
        return keys.pop() if pats.citation.match(after) else ""
    fits = {r["key"] for r in cand
            if pats.siglum(r.get("volume"), r.get("short_title")).match(after)}
    return fits.pop() if len(fits) == 1 else ""


def work_of(key: str, store: dict) -> str:
    """The single `source:` entry that *is* that work, or `""`: an approved one before one
    that is not.

    Two entries claiming one authority resolve to nothing, rather than to whichever came
    first. `entity new --authority` writes the field.
    """
    held = [eid for eid, rec in store.items() if rec.get("authority") == key]
    hits = [eid for eid in held if store[eid].get("review") == "ed"] or held
    return hits[0] if len(hits) == 1 else ""
