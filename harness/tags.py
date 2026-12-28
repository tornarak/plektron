"""What a native form is of the word it is filed under: its plural, its genitive. One list
for every book, whether or not one of them has a form of the kind.

A tag is about the native form, and only where the book shows it; the case of the words a
form is translated by is none. There is no `singular`: a word is filed under its singular
wherever the book prints one. **This module imports nothing from this package.**
"""
from __future__ import annotations

#: In the order several are said: "genitive plural of".
TAGS = (
    "diminutive", "augmentative", "possessive",
    "nominative", "absolutive", "ergative", "accusative", "genitive", "partitive", "dative",
    "allative", "ablative", "locative", "instrumental", "comitative", "essive", "vocative",
    "dual", "plural",
)
#: Of a set, a form has one at most.
_ONE_OF = (("dual", "plural"),)


def tidy(said: str) -> str:
    """Tags as they are kept, `genitive plural`, however they were given (`#Plural,
    #genitive`). ValueError for one that is on no list."""
    got = {t.removeprefix("#").lower() for t in said.replace(",", " ").split()} - {""}
    if odd := sorted(got - set(TAGS)):
        raise ValueError(f"no tag {', '.join(odd)}: one of {' '.join(TAGS)}")
    for some in _ONE_OF:
        if len(both := [t for t in some if t in got]) > 1:
            raise ValueError(f"a form is not both {' and '.join(both)}")
    return " ".join(t for t in TAGS if t in got)
