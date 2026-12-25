"""A Russian name in any of its cases: the de-inflector the alias matcher uses.

The 1900 *Materials* write their Russian in the pre-reform spelling and decline
every name in it. «Колыма» [the Kolyma] stands on the page as «Колымы», «Колымѣ»
and «Колымой»; «чукча» [a Chukchee] as «чукчи», «чукчей» and «чукчами». A store
that had to carry each of those as a row would hold a dozen near-identical rows
per name, recording the grammar of a sentence rather than anything about the
entity. So an alias row in `ru` holds the base form once, and `variants` names the
spellings it reaches.

**The rule is forward, from the base form, and closed.** The base form's ending
says its declension (`_CLASSES`, longest ending first). Its stem then takes every
ending of that declension, singular and plural, from a fixed table of the
pre-reform endings. Matching every token against the stems instead would take one
guess per word on the page; this takes one per row, and the guesses are a list
anyone can read. The table over-generates. «Колымъ» is no word, and that is harmless,
because a spelling no page prints is never matched. What the table cannot do is
reach a form the endings do not explain:

- the fleeting vowel, «чукочъ» [of the Chukchee] beside «чукча»;
- a stem that changes, «люди» [people] beside «человѣкъ».

Such a form is its own row on the card.

**Case is a word's position, so every case is reached.** The base form's own
spelling, all lower case, the first letter capital and all capitals. This is wider
than `lookup.case_variants`'s ladder, which never descends, because Russian sets an
ethnonym and an adjective from a name in lower case («чукчи», «колымскій») where the
same word heads a sentence in capitals. `lookup._raise_case` refuses Cyrillic
because a native form in the *Materials*' Cyrillic-based transcription may hold a
letter whose capital is another glyph. A `ru` row is Russian prose, outside Tier-1,
where `str.upper()` is the case and nothing else.

**A stem of fewer than three letters is not inflected.** A short stem with every
ending is a net for ordinary words, and no name in the store is that short.

**The last word of a phrase is inflected, and every word before it too.** An
adjective agrees with its noun («Анюйская крѣпость» [the Anyui fort], «въ Анюйской
крѣпости»). Every combination is generated rather than the agreeing ones, which
over-generates for the reason above. Inside a hyphenated compound only the part
after the last hyphen declines: «Нижне-Колымскъ», «Нижне-Колымска».
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


# The noun endings: singular, then plural. Nominative and genitive plural are both
# here, so a base form in either number reaches the other. `ы` and `и` both stand
# after `а`, since which one follows depends on the stem's last letter
# («Колымы», «чукчи») and a table that knew the rule would be a second
# definition of the spelling to get wrong.
_HARD = ("ъ", "а", "у", "омъ", "ѣ", "ы", "и", "овъ", "ей", "амъ", "ами", "ахъ")
_SOFT = ("ь", "я", "ю", "емъ", "ѣ", "и", "ью", "ей", "ямъ", "ями", "яхъ")
_YOT = ("й", "я", "ю", "емъ", "ѣ", "и", "евъ", "ямъ", "ями", "яхъ")
_A = ("а", "ы", "и", "ѣ", "у", "ой", "ою", "ъ", "ей", "амъ", "ами", "ахъ")
_YA = ("я", "и", "ѣ", "ю", "ей", "ею", "ь", "ямъ", "ями", "яхъ")
_O = ("о", "а", "у", "омъ", "ѣ", "ъ", "амъ", "ами", "ахъ")
_E = ("е", "я", "ю", "емъ", "ѣ", "ей", "ямъ", "ями", "яхъ")
# The adjective endings, every gender, number and case, pre-reform: `-аго` for
# the genitive singular, `-ія`/`-ыя` for the feminine and neuter plural.
_ADJ = ("ій", "ый", "ой", "ая", "яя", "ое", "ее", "ія", "ыя", "іе", "ые",
        "аго", "яго", "ому", "ему", "омъ", "емъ", "ую", "юю", "ымъ", "имъ", "ою", "ей",
        "ыми", "ими", "ыхъ", "ихъ")

# Base-form ending → the endings its stem takes. Read longest first, so «-ій»
# is an adjective before «-й» is a noun.
_CLASSES: tuple[tuple[str, tuple[str, ...]], ...] = tuple(sorted(
    [*((e, _ADJ) for e in ("ій", "ый", "ой", "ая", "яя", "ое", "ее")),
     ("ъ", _HARD), ("ь", _SOFT), ("й", _YOT), ("а", _A), ("я", _YA),
     ("о", _O), ("е", _E)],
    key=lambda c: -len(c[0])))

_CLASSES_NFD = tuple((_nfd(e), tuple(_nfd(x) for x in ends)) for e, ends in _CLASSES)
_MIN_STEM = 3
_CONSONANTS = frozenset("бвгджзклмнпрстфхцчшщ")
# A phrase whose every word declines multiplies its endings: three adjectives and
# a noun would be tens of thousands of alternatives in one pattern. Past this the
# last word alone declines, which is the noun a phrase's case is carried by.
_MAX_PRODUCT = 2000


def _word(w: str) -> list[str]:
    """One word's spellings in its declension, the word itself first."""
    head, sep, tail = w.rpartition("-")
    if sep:
        return [head + sep + v for v in _word(tail)]
    for end, ends in _CLASSES_NFD:
        if w.endswith(end) and len(w) - len(end) >= _MIN_STEM:
            stem = w[:-len(end)]
            return [w, *(stem + e for e in ends if stem + e != w)]
    if len(w) >= _MIN_STEM and w[-1:].lower() in _CONSONANTS:
        # A base form keyed without its hard sign, «Омолон»: the hard declension,
        # and the spelling with the sign too, which is the one the print has.
        return [w, *(w + e for e in _nfd_hard())]
    return [w]


@lru_cache(maxsize=1)
def _nfd_hard() -> tuple[str, ...]:
    return tuple(_nfd(e) for e in _HARD)


def _cases(s: str) -> list[str]:
    out = [s, s[:1].lower() + s[1:], s.lower(), s[:1].upper() + s[1:].lower(), s.upper()]
    return list(dict.fromkeys(out))


@lru_cache(maxsize=4096)
def variants(form: str) -> tuple[str, ...]:
    """Every spelling a `ru` base form reaches, NFD, the form itself first.

    The product over the phrase's words, each word in its declension, and each
    spelling in every case.
    """
    form = _nfd(form)
    words = form.split(" ")
    each = [_word(w) for w in words]
    size = 1
    for e in each:
        size *= len(e)
    if size > _MAX_PRODUCT:
        each = [[w] for w in words[:-1]] + [each[-1]]
    spellings = [""]
    for i, vs in enumerate(each):
        spellings = [s + (" " if i else "") + v for s in spellings for v in vs]
    out: dict[str, None] = {form: None}
    for s in spellings:
        for c in _cases(s):
            out[_nfd(c)] = None
    return tuple(out)
