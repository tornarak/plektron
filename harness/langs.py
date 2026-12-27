"""The languages the edition can name, in one table.

The closed set lives here once, and everything else derives from it. **This module imports
nothing from this package** and is a declared leaf (`test_leaf_modules`): `validate`,
`entities` and `layout` all read it, and must not form a cycle.

**Codes are BCP-47 shortest**: `ru`, not `rus`; `ckt`, because no two-letter code exists
for Chukchi. `tei generate` writes this string into `xml:lang`, and
`edition/authorities.json` carries it in its `lang` field.

**`tier1` is the firewall's question, not a linguistic one**: the languages a book renders
in its own ambiguous notation, so that the inventory and the ASCII policy hold. That is
every language but those the books are written and cited in, which are set in their own
spelling. So the flag is one for every text, and a volume on another people changes nothing.
Where the source does not distinguish members of a family, neither does this: `ypk` is a
family's code and `ipk` a macrolanguage's on purpose.

**A language is listed here only when something in the corpus already names it**: a
`people:` entry, a `langarea:` shape in `edition/geo/`, or an authority's `lang`. A human
adds one with the evidence in view, because `entity check` refuses an alias whose language
is not here, and a table padded with plausible codes would refuse nothing.
"""
from __future__ import annotations

import re

#: code → (the name a reader wants, is it Tier-1)
#:
#: The names carry the book's own term where it differs, for a reader holding the book.
LANGS: dict[str, tuple[str, bool]] = {
    # Tier-1: the closed set the firewall covers.
    "ckt": ("Chukchi", True),
    "kpy": ("Koryak", True),
    "ypk": ("Yupik (the book's “Eskimo”)", True),
    "xcv": ("Chuvan", True),
    "eve": ("Lamut (Even)", True),
    "ipk": ("Inupiat", True),
    "itl": ("Itelmen (the book's “Kamchadal”)", True),
    # Southern (Kolyma) Yukaghir, the variety `edition/geo/` draws for the people
    # (`langarea:sout2750`). **That is a claim, not a default**: a form that turns out to
    # be Tundra Yukaghir belongs under `ykg`, and nothing here would catch it, the book
    # having one name for the two languages.
    "yux": ("Southern Yukaghir", True),
    # Named by the book as a language of its own ("Its Kerek name is"). Not `kpy`.
    "krk": ("Kerek", True),
    # The neighbouring languages the book names peoples by.
    "ale": ("Aleut", True),
    "evn": ("Evenki (the book's “Tungus”)", True),
    "niv": ("Nivkh (the book's “Gilyak”)", True),
    "sah": ("Sakha (Yakut)", True),
    # The languages of print: what the books are written and cited in. The only ones not
    # Tier-1.
    # `edition/authorities.json` attests ru, en, de and sv; `la` is the binomials.
    "de": ("German", False),
    "en": ("English", False),
    "la": ("Latin", False),
    "ru": ("Russian", False),
    "sv": ("Swedish", False),
    # BCP-47's two special codes, which are answers rather than languages. `und`: the
    # contexts were read and the book does not settle which language a form is in. `mul`:
    # it is in several, and the language rulings say which. Tier-1, because the form is
    # still in the book's notation.
    "und": ("undetermined", True),
    "mul": ("several languages", True),
}

#: Every code an alias may declare. Never blank: an alias with no language is unstated,
#: which is a different claim.
ALIAS_LANGS = frozenset(LANGS)

#: The Tier-1 subset: what `xml:lang` on a `<foreign>` may hold and what the lexicon is
#: keyed over.
TIER1 = frozenset(c for c, (_, t) in LANGS.items() if t)

#: **A native form in authored prose is a markdown link whose target is its language**:
#: `[lɪˊê-oraˊwêʟ̣at](#lang-ckt)`. Written, never detected, because the inventory fires on
#: German and French too (`Müller`, `rôle`). The text is the form, the lexicon's identity.
#: One pattern for the renderer and the two store gates.
LANG_LINK = re.compile(r"\[([^\]\n]+)\]\(#lang-([A-Za-z]+(?:-[A-Za-z]+)?)\)")


# --- a tag is a language and, sometimes, a script ---------------------------
#
# **No caller may test `tag in TIER1`; ask `is_tier1`, which reads the base.** The 1900
# *Materials*' Chukchi is `ckt-Cyrl`, and bare membership answers *no* for it: every rule
# that gates a Tier-1 span would fall silent over exactly the forms it exists for.
# `test_leaf_modules` refuses a bare membership test outside this file.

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

#: The lexicon index's branches, in the declared order rather than alphabetically.
TIER1_NAMES = {c: n for c, (n, t) in LANGS.items() if t}


def name(code: str) -> str:
    """A code as a reader should see it, falling back to the code itself.

    Never raises: this is display. A script subtag is named after the language, so
    `ckt-Cyrl` reads "Chukchi (Cyrillic)".
    """
    if code in NAMES:
        return NAMES[code]
    sc = script(code)
    if base(code) in NAMES and sc:
        return f"{NAMES[base(code)]} ({SCRIPT_NAMES.get(sc, sc)})"
    return NAMES.get(code, code)


#: The scripts a tag here may name, as a reader sees them. Only what a text uses.
SCRIPT_NAMES = {"Cyrl": "Cyrillic", "Latn": "Latin"}
