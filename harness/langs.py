"""The languages the edition can name, in one table.

The closed set lives here once, and everything else derives from it. **This module imports
nothing from this package** and is a declared leaf (`test_leaf_modules`): `validate`,
`entities` and `layout` all read it, and must not form a cycle.

**Codes are BCP-47 shortest**: `ru`, not `rus`; `ckt`, because no two-letter code exists
for Chukchi. `tei generate` writes this string into `xml:lang`, and
`edition/authorities.json` carries it in its `lang` field.

**Which of them a book transcribes is the book's to say, not this table's.** Its manifest
lists its native languages (`native_langs`), which are Tier-1 there: rendered in the book's
own ambiguous notation, so that the inventory and the ASCII policy hold. It lists those it
is written and cited in too (`prose_langs`), and a code on neither list is refused. Where a source does not distinguish members of a family, neither
does this: `ypk` is a family's code and `ipk` a macrolanguage's on purpose.

**A language is listed here only when something in the corpus already names it**: a
`people:` entry, a `langarea:` shape in `edition/geo/`, or an authority's `lang`. A human
adds one with the evidence in view, because `entity check` refuses an alias whose language
is not here, and a table padded with plausible codes would refuse nothing.
"""
from __future__ import annotations

import re

#: code → the name a reader wants, with the book's own term where it differs, for a reader
#: holding the book.
LANGS: dict[str, str] = {
    "ckt": "Chukchi",
    "kpy": "Koryak",
    "ypk": "Yupik (the book's “Eskimo”)",
    # The words a shaman's spirits use, "the so-called language of the to'rnaraks" (*The Eskimo
    # of Siberia*, 1-031): a vocabulary inside Yupik and no language of its own, so it is a
    # private-use tag on Yupik's (the editor, 2026-12-31).
    "ypk-x-spirit": "Yupik, the spirits' words",
    "xcv": "Chuvan",
    "eve": "Lamut (Even)",
    "ipk": "Inupiat",
    "itl": "Itelmen (the book's “Kamchadal”)",
    # Southern (Kolyma) Yukaghir, the variety `edition/geo/` draws for the people
    # (`langarea:sout2750`). **That is a claim, not a default**: a form that turns out to
    # be Tundra Yukaghir belongs under `ykg`, and nothing here would catch it, the book
    # having one name for the two languages.
    "yux": "Southern Yukaghir",
    # Three words "in the Nishne-Kolymsk dialect of the Yukaghir" (*The Koryak*, 2-026).
    "ykg": "Tundra Yukaghir",
    # Named by the book as a language of its own ("Its Kerek name is"). Not `kpy`.
    "krk": "Kerek",
    # The neighbouring languages the book names peoples by.
    "ale": "Aleut",
    # One word, cited for comparison: "cf. Labrador igdlo" (*The Eskimo of Siberia*, 1-047).
    "ike": "Eastern Canadian Inuktitut (the book's “Labrador”)",
    "evn": "Evenki (the book's “Tungus”)",
    "niv": "Nivkh (the book's “Gilyak”)",
    "sah": "Sakha (Yakut)",
    # The coast and plateau of British Columbia, as the Jesup volumes' first gives their words
    # (the editor, 2027-01-01). A language of Volume I not here has given no word yet.
    "blc": "Nuxalk (the book's “Bella Coola”)",
    "thp": "Nlaka’pamux (the book's “Thompson”)",
    "lil": "St’át’imcets (the book's “Lillooet”)",
    "hai": "Haida",
    "tsi": "Tsimshian",
    # Their neighbours, by a few words or names each (the editor, 2027-01-01); Tlingit is below.
    "kwk": "Kwak’wala (the book's “Kwakiutl”)",
    "oka": "Okanagan (the book's “Okanagon”)",
    "shs": "Secwepemctsín (the book's “Shuswap”)",
    "hur": "Halkomelem (the book's “Indians of the Fraser Delta”)",
    "str": "Straits Salish (the book's “Lkuˊñgᴇn”)",
    # Peoples *The Koryak* compares, each by a word or a name or two (the editor, 2027-01-01).
    # `syd` is a family's code: the book says "the Samoyed" and no more.
    "ain": "Ainu",
    "alt": "Altai",
    "bua": "Buryat",
    "clc": "Chilcotin",
    "mn": "Mongolian",
    "syd": "Samoyedic (the book's “Samoyed”)",
    "tli": "Tlingit",
    "txc": "Tsetsaut",
    # What the books are written and cited in: `edition/authorities.json` attests all but
    # `la`, the binomials.
    "da": "Danish",
    "de": "German",
    "en": "English",
    "fr": "French",
    "la": "Latin",
    "ru": "Russian",
    "sv": "Swedish",
    # BCP-47's two special codes, which are answers rather than languages. `und`: the
    # contexts were read and the book does not settle which language a form is in. `mul`:
    # on a page, it is in several, and the language rulings say which (`word_cards.tongues`);
    # in a ruling, and so on a card, it is used across the region and is no one language's.
    # Tier-1 in every book, because
    # the form is still in its notation.
    "und": "undetermined",
    "mul": "multiple languages",
}

#: The two answers that are no language, so on no book's lists. Always Tier-1.
NOT_LANGUAGES = frozenset({"und", "mul"})

#: Every code an alias may declare. Never blank: an alias with no language is unstated,
#: which is a different claim.
ALIAS_LANGS = frozenset(LANGS)

#: **A native form in authored prose is a markdown link whose target is its language**:
#: `[lɪˊê-oraˊwêʟ̣at](#lang-ckt)`. Written, never detected, because the inventory fires on
#: German and French too (`Müller`, `rôle`). The text is the form, the lexicon's identity.
#: One pattern for the renderer and the two store gates.
LANG_LINK = re.compile(r"\[([^\]\n]+)\]\(#lang-([A-Za-z]+(?:-[A-Za-z]+)*)\)")


# --- a tag is a language and, sometimes, a script ---------------------------
#
# **No caller may test a tag for membership; ask `is_tier1` or `is_known`, which read the
# base.** A tag may name a script (`ckt-Cyrl`), and bare membership answers *no* for it:
# every rule that gates a Tier-1 span would fall silent over exactly the forms it is for.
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


def is_tier1(tag: str | None, native: frozenset[str]) -> bool:
    """Is a span in this tag one the firewall covers, whatever script it is in, in a book
    whose native languages are `native` (`layout.native_langs`)?"""
    return base(tag) in native or base(tag) in NOT_LANGUAGES


def is_known(tag: str | None) -> bool:
    """Is this a language the edition can name, with any subtags it carries."""
    return base(tag) in LANGS


def name(code: str) -> str:
    """A code as a reader should see it, falling back to the code itself.

    Never raises: this is display. A script subtag is named after the language, so
    `ckt-Cyrl` reads "Chukchi (Cyrillic)".
    """
    if code in LANGS:
        return LANGS[code]
    sc = script(code)
    if base(code) in LANGS and sc:
        return f"{LANGS[base(code)]} ({SCRIPT_NAMES.get(sc, sc)})"
    return LANGS.get(code, code)


#: The scripts a tag here may name, as a reader sees them. Only what a text uses.
SCRIPT_NAMES = {"Cyrl": "Cyrillic", "Latn": "Latin"}
