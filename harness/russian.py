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

import re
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



# ------------------------------------------- the other direction: a word's lemma

#: The letters a Russian prose word is made of, NFD: the plain alphabet, the
#: pre-reform і ѣ ѳ ѵ, and the two marks й and ё decompose into. A token holding
#: anything else, a stress accent or a native letter, is not Russian prose to
#: this module, which is how the *Materials* spell a native name.
_PROSE = frozenset("абвгдежзийклмнопрстуфхцчшщъыьэюяіѣѳѵ") | {"\u0306", "\u0308"}

#: Every ending the declension table holds, longest first: an unknown word's key.
_ENDINGS = tuple(sorted({_nfd(e) for t in (_HARD, _SOFT, _YOT, _A, _YA, _O, _E, _ADJ)
                         for e in t}, key=len, reverse=True))

#: pymorphy3's tags for a proper noun: a first name, surname, patronymic, place,
#: organisation, trade name.
_PROPER = frozenset({"Name", "Surn", "Patr", "Geox", "Orgn", "Trad"})


def is_prose(token: str) -> bool:
    """True when `token` is spelt in Russian prose letters alone (NFD)."""
    return bool(token) and set(_nfd(token).lower()) <= _PROSE


def modern(word: str) -> str:
    """A pre-reform spelling in the 1918 orthography, lower case, NFC: what a
    modern Russian dictionary can look up. The map is the reform's own: ѣ → е,
    і → и, ѳ → ф, ѵ → и; the hard sign goes at a word's end; the adjective's
    «-аго/-яго» is «-ого/-его», its plural «-ыя/-ія» «-ые/-ие» where the spelling is not a known word as it stands; a prefix ending in
    з takes с before a voiceless consonant («разсказъ» → «рассказ»)."""
    w = unicodedata.normalize("NFC", _nfd(word).lower())
    w = w.translate(str.maketrans({"ѣ": "е", "і": "и", "ѳ": "ф", "ѵ": "и"}))
    w = re.sub(r"ъ$", "", w)
    w = re.sub(r"([^\W\d_]{2,})аго$", r"\1ого", w)
    w = re.sub(r"([^\W\d_]{2,})яго$", r"\1его", w)
    # **The plural adjective's ending, and only where the word is not already
    # one**: «Россія», «исторія», «линія» are nouns whose modern spelling keeps
    # -ия, and rewriting them made «россие», which no dictionary holds. So the
    # rewrite is taken only when the spelling as it stands is unknown, which is
    # what «русския» is and «россия» is not.
    for old, new in (("ыя", "ые"), ("ия", "ие")):
        if re.search(rf"[^\W\d_]{{2,}}{old}$", w) and not _morph().word_is_known(w):
            w = w[:-len(old)] + new
    return re.sub(r"^(бе|во|и|ра|ро|че)з(?=[кпстфхцчшщ])", r"\1с", w)


@lru_cache(maxsize=1)
def _morph():
    import pymorphy3
    return pymorphy3.MorphAnalyzer()


@lru_cache(maxsize=65536)
def lemma(token: str) -> tuple[str, bool, bool]:
    """`(key, known, proper)` for a printed Russian word: its dictionary form, in
    the modern spelling; whether the dictionary holds the word; whether its best
    reading is a proper noun.

    **For a count, not a link.** «бѣжали», «бѣжалъ», «бѣжать» are one key, and so
    is a name's every case, so a frequency table counts each word once. A word the
    dictionary does not hold still gets pymorphy3's guessed lemma, which is how a
    native name declined in Russian («Пенелькута», «Пенелькутомъ») is one row. A
    link still goes through `variants`, the forward rule from a reviewed base form.

    **Case is kept in the key**: a capitalized spelling's key is capitalized, so a
    place («Сухарномъ») is never counted under the adjective («сухарный») it
    happens to share a lemma with. A token that is not Russian prose, a native
    form or English, is its own key, unknown and not proper.
    """
    t = _nfd(token)
    if "-" in t and is_prose(t.replace("-", "")):
        joined = t.replace("-", "")
        # **A hyphen the dictionary can explain.** Joined, a known word is a
        # line-break hyphen left inside it («при-шелъ», «чело-вѣкъ»): the word's
        # own lemma. Apart, known words are the particles the old spelling
        # hyphenated where the new writes them separately («тотъ-же»,
        # «что-нибудь»): vocabulary, under the token itself.
        if _morph().word_is_known(modern(joined)):
            return lemma(joined)
        parts = [modern(x) for x in t.split("-") if x]
        if parts and all(_morph().word_is_known(x) for x in parts):
            return t.lower(), True, False
    if not is_prose(t):
        return t, False, False
    w = modern(t)
    p = _morph().parse(w)[0]
    known = _morph().word_is_known(w)
    # **An unknown word is cut, not guessed.** Its readings are the analyser's
    # guesses, and they vary with the ending: «Пенелькута» is guessed a feminine
    # nominative, «Пенелькутомъ» a masculine instrumental, «Пенелькутъ» the
    # lemma «пенельчь». So it loses the longest ending of the declension table
    # instead, which every case of a name declined in Russian agrees on.
    if known:
        key = p.normal_form
    else:
        low = t.lower()
        cut = next((e for e in _ENDINGS if low.endswith(e) and len(low) - len(e) >= _MIN_STEM), "")
        key = low[:len(low) - len(cut)]
    if t[:1].isupper():
        key = key[:1].upper() + key[1:]
    return key, known, bool(_PROPER & set(p.tag.grammemes))
