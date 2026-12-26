"""Citations of other people's work, and which work each one names.

**It decides the bare surname the man and the book share**, which the alias table cannot:
`person:wrangell` and `source:wrangell-1840` both claim `Wrangell`, so no alias rule may
link it. A page locator after a name is what a citation is: `Wrangell, p. 338` is the
book; `in conversation with Wrangell` (1-036) is the man, and is refused here. A whole
printed siglum (`Boas, Central Eskimo`) is an alias of its `source:` entry
(`entity sigla`) and needs nothing from this module. See `docs/edition.md`.

**It never introduces a claim, only chooses among the store's own.** The caller requires
the work it resolves to be one of the entities already claiming the form, so the alias
table stays the gate on "this string may name this entity".

**Two human-keyed tables and no third witness.** `authorities.sigla` maps `(name, volume,
short title)` to a work, and each `source:` entry names its work with `authority:`. Where
either lookup does not come back with exactly one answer, the citation stays unlinked and
the generator's question stands.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

#: What says "a place inside a work", and so that the name in front of it is cited
#: rather than mentioned. A plate number is arabic in some of the cited books and roman
#: in others.
_LOCATOR = r"(?:pp?\.\s*\d|Plates?\s+[IVXLC0-9]|Figs?\.\s*\d)"

#: What may stand between the name and the locator without being part of either:
#: citation punctuation, a possessive (`Boas’s Central Eskimo, p. 569`), and `op. cit.`.
#: **A full stop must not be added**: `Nelson. Fig. 22, b, shows a sled` ends one
#: sentence and begins another, and the figure it then names is this book's own.
_GAP = r"(?:[\s,;()]|’s|'s|op\.\s*cit\.)*"

#: A title or volume standing between the name and the locator, where the work is
#: already decided: roman or `Vol. IV`, a `Part 2`, or a capitalised run. `Boas and
#: Kroeber; for instance, compare Fig. 199` fails on the lower-case `and`, and
#: `Bogoras, Chukchee Material Life. Plate XII` on the full stop.
_RUN = r"(?:(?:Vol\.\s*)?[IVXLC]+\b|Part\s+\d+|[A-Z][^.;()]{2,48}?)[\s,]*"

_BARE = re.compile(_GAP + f"(?:{_RUN})" + "{0,3}" + _LOCATOR)


def _fits(after: str, row: dict) -> bool:
    """Does this row's own discriminator stand between the name and the locator?

    The volume and the short title come from the store, not from a pattern: the question
    is "does the page print *this* work's siglum", never "what might this text be".
    """
    pat = _GAP
    if row.get("volume"):
        pat += rf"(?:Vol\.\s*)?{re.escape(row['volume'])}\b{_GAP}"
    if row.get("short_title"):
        pat += rf"{re.escape(row['short_title'])}\b{_GAP}"
    return re.match(pat + _LOCATOR, after) is not None


def cited(name: str, after: str, rows: Iterable[dict]) -> str:
    """The `authorities.json` key this printed siglum names, or `""`.

    `after` is the text that follows the name, and it is the whole of the evidence.

    Where the siglum names one work, any citation-shaped run may stand between: an
    unlisted short title cannot change an answer already decided. Where it names several,
    exactly one of them must print its own discriminator; `Hough, Armor` matches the
    siglum of none of Hough's works, so it comes back empty.
    """
    rows = list(rows)
    cand = [r for r in rows if r.get("name") == name]
    # **A full name cites by its surname**, which is what the sigla hold (`Franz Boas,
    # Central Eskimo, p. 582`). Only where the whole name is no siglum, so a siglum that
    # is itself two words still answers for itself.
    if not cand and " " in name:
        cand = [r for r in rows if r.get("name") == name.split()[-1]]
    keys = {r["key"] for r in cand}
    if not keys:
        return ""
    if len(keys) == 1:
        return keys.pop() if _BARE.match(after) else ""
    fits = {r["key"] for r in cand if _fits(after, r)}
    return fits.pop() if len(fits) == 1 else ""


def work_of(key: str, store: dict) -> str:
    """The single ratified `source:` entry that *is* that work, or `""`.

    Two entries claiming one authority resolve to nothing, rather than to whichever came
    first. `entity new --authority` writes the field.
    """
    hits = [eid for eid, rec in store.items()
            if rec.get("authority") == key and rec.get("status") == "ratified"]
    return hits[0] if len(hits) == 1 else ""
