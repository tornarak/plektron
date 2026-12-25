"""The languages the edition can name, in one table.

**This module exists to delete a duplication, not to add a layer.** The Tier-1
codes were stated twice — as a bare set in `validate.TIER1`, and again as
a code-to-name map in `edition_ui.LANG_NAMES` — and the alias column wanted to
state them a third time alongside the handful of European languages the book
cites in. Three hand-maintained copies of one closed set is the shape this
project is organised against, so the set lives here and everything else derives.

It also has to live *low*: `validate` imports `entities`, so `entities` cannot
import `validate`, and the alias vocabulary has to be reachable from both.
**It imports nothing from this package**, which is what makes that possible,
and it is a declared leaf (`test_leaf_modules`) so that `layout` may check a
manifest's `lang` against the table without joining a cycle.

**Codes are BCP-47 shortest.** `ru`, not `rus`; `la`, not `lat`; `ckt`, because
no two-letter code exists for Chukchi. The reason is not tidiness — this is the
string `tei generate` writes into `xml:lang` on a page, and the string
`edition/authorities.json` already carries in its own `lang` field. A vocabulary
that disagreed with either would be a fourth spelling of the same fact.

**`tier1` is the firewall's question, not a linguistic one.** It marks the
languages the book renders in the same ambiguous Americanist notation, so that a
glyph inside one carries the inventory and the ASCII policy. Where the source
does not distinguish members of a family, neither does this: `ypk` and `ipk` are
a family and a macrolanguage code on purpose.

**A language is listed here when something in the corpus already names it** — a
`people:` entry, a `langarea:` shape in `edition/geo/`, or an authority's `lang`.
Adding one is a line, but it is a line a human writes with the evidence in view,
because `entity check` refuses an alias whose language is not in this table and
a table padded with plausible codes would refuse nothing.
"""
from __future__ import annotations

import re

#: code → (the name a reader wants, is it Tier-1)
#:
#: The Tier-1 names carry the book's own term where it differs, because the
#: lexicon index is read by someone holding the book: "Yupik" alone would not
#: tell them these are the pages printed "Eskimo".
LANGS: dict[str, tuple[str, bool]] = {
    # Tier-1: the closed set the firewall covers.
    "ckt": ("Chukchi", True),
    "kpy": ("Koryak", True),
    "ypk": ("Yupik (the book's “Eskimo”)", True),
    "xcv": ("Chuvan", True),
    "eve": ("Lamut (Even)", True),
    "ipk": ("Inupiat", True),
    "itl": ("Itelmen (the book's “Kamchadal”)", True),
    # Southern (Kolyma) Yukaghir, which is the variety `edition/geo/` draws for the
    # people: `people:yukaghir` takes its extent from `langarea:sout2750`, and
    # Asher 2007 has no Tundra polygon at all (`geo list`'s `yukaghir-tundra`
    # row). **The code is the Southern one and that is a claim, not a default** —
    # if a keyed form turns out to be Tundra Yukaghir it belongs under `ykg`, and
    # nothing here would catch the difference, the two being separate languages
    # with one English name between them in this book.
    "yux": ("Southern Yukaghir", True),
    # Kerek, which the book names as a language of its own ("Its Kerek name is"),
    # spoken by the group `people:kerek` files between the Chukchee and the Koryak.
    # Tier-1: the book sets its forms in the same notation. Not `kpy` — a reader
    # once ruled two Kerek forms Koryak for want of this line.
    "krk": ("Kerek", True),
    # The neighbouring languages the book names peoples by. Each is witnessed by
    # an entry under `edition/entities/people/` or a shape in `edition/geo/`, or both.
    "ale": ("Aleut", False),
    "evn": ("Evenki (the book's “Tungus”)", False),
    "niv": ("Nivkh (the book's “Gilyak”)", False),
    "sah": ("Sakha (Yakut)", False),
    # The languages the book itself is written and cited in.
    # `edition/authorities.json` attests ru, en, de and sv; `la` is the binomials.
    "de": ("German", False),
    "en": ("English", False),
    "la": ("Latin", False),
    "ru": ("Russian", False),
    "sv": ("Swedish", False),
    # BCP-47's two special codes, which are answers rather than languages. `und`:
    # the contexts were read and the book does not settle which language a form
    # is in. `mul`: it is in several, and the language rulings say which. Tier-1,
    # because the form is still in the book's notation and the firewall's
    # question is the notation's, not the language's.
    "und": ("undetermined", True),
    "mul": ("several languages", True),
}

#: Every code an alias may declare. Blank is not in here and is not meant to be
#: — an alias with no language is unstated, which is a different claim from one
#: whose language is not in the vocabulary.
ALIAS_LANGS = frozenset(LANGS)

#: The Tier-1 subset, which is what `xml:lang` on a `<foreign>` may hold and what
#: the lexicon is keyed over. Derived, so a code cannot be Tier-1 in one file and
#: not in another.
TIER1 = frozenset(c for c, (_, t) in LANGS.items() if t)

#: **A native form in authored prose is a markdown link whose target is its
#: language**: `[lɪˊê-oraˊwêʟ̣at](#lang-ckt)`. Explicit rather than detected,
#: because the inventory fires on German and French as readily as on Chukchi
#: (`Müller`, `rôle`), and a link the author did not write is a claim nobody
#: made. The text is the form, which is the lexicon's identity; the target says
#: what the author asserts it is a word of. One pattern for the renderer and the
#: two store gates, so the three cannot disagree about what counts as one.
LANG_LINK = re.compile(r"\[([^\]\n]+)\]\(#lang-([A-Za-z]+(?:-[A-Za-z]+)?)\)")


# --- a tag is a language and, sometimes, a script ---------------------------
#
# **A tag may carry a script subtag, and the language is what the firewall asks
# about.** The second text prints its Chukchi in Cyrillic, in a notation of its
# own, and `ckt-Cyrl` is how BCP-47 says so. Bare membership — `tag in TIER1` —
# answers *no* for it, and that answer is the dangerous one: every rule that
# gates a Tier-1 span would fall silent over exactly the forms it exists for,
# with no error anywhere, `@resp` unrequired and the lookalike greps skipped. So
# no caller tests the set directly; they ask `is_tier1`, which reads the base,
# and `test_leaf_modules` refuses a bare membership test outside this file.

def base(tag: str | None) -> str:
    """The language of a tag: `ckt-Cyrl` → `ckt`; `` and `None` → ``."""
    return (tag or "").split("-", 1)[0]


def script(tag: str | None) -> str | None:
    """The script subtag, if the tag names one: `ckt-Cyrl` → `Cyrl`, `ckt` → `None`.

    BCP-47 sets it second and spells it four letters, title-cased; anything else
    in that position (a region, a private-use `x-…`) is not a script.
    """
    parts = (tag or "").split("-")
    if len(parts) > 1 and len(parts[1]) == 4 and parts[1].isalpha():
        return parts[1].title()
    return None


def is_tier1(tag: str | None) -> bool:
    """Is a span in this tag one the firewall covers — whatever script it is in."""
    return base(tag) in TIER1


def is_known(tag: str | None) -> bool:
    """Is this a language the edition can name, with any subtags it carries."""
    return base(tag) in LANGS

#: Reader-facing names, all of them.
NAMES = {c: n for c, (n, _) in LANGS.items()}

#: The lexicon index's branches, in the declared order rather than alphabetically
#: — they are a fixed vocabulary a reader learns, not a list to sort.
TIER1_NAMES = {c: n for c, (n, t) in LANGS.items() if t}


def name(code: str) -> str:
    """A code as a reader should see it, falling back to the code itself.

    Never raises: this is display, and a card that 500s because a store holds a
    code the table forgot is worse than one that shows the code. A script subtag
    is named after the language, so `ckt-Cyrl` reads "Chukchi (Cyrillic)".
    """
    if code in NAMES:
        return NAMES[code]
    sc = script(code)
    if base(code) in NAMES and sc:
        return f"{NAMES[base(code)]} ({SCRIPT_NAMES.get(sc, sc)})"
    return NAMES.get(code, code)


#: The scripts a tag here may name, as a reader sees them. Only what a text uses.
SCRIPT_NAMES = {"Cyrl": "Cyrillic", "Latn": "Latin"}
