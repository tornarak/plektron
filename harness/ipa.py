"""Imputed IPA, from a keyed Bogoras form.

NOTHING HERE IS EVIDENCE. This is a rule table applied to a form a human already keyed
and ratified; it settles no glyph and proposes none. The danger is a pronunciation that
looks authoritative because it is spelled in IPA. So every display of this output is
labelled imputed, and when a character falls through **there is no IPA at all**: passed
along, an unknown glyph would look like one that was handled. The table takes no language,
so a 1900 *Materials* form in Cyrillic falls through letter by letter. `docs/edition.md`
has the argument.

THREE GRADES OF ROW:

  MYTH  Bogoras's own account of his notation, in the front matter to *Chukchee
        Mythology* (1910): vowel and consonant grids on folio 3, a gloss per sort on
        folio 4.
  KEY   the printed key at Part 1, p. 10, binding apparatus here (`keying_spec.md` §2.4).
  READ  p. 10 again, of a sort it only describes: this edition's symbol for the description
        (the editor, 2026-12-30: the gaps are filled). `ë`, `ḷ` and `ṛ`.

**The two keys are not the same notation**: Mythology's is a reduced one, without p. 10's
`g x x˙ š c j ë ḷ ṛ` and its spirant series. `MYTH` means Bogoras described this sort, not
that the volume this edition sets attests it.

A HEDGED ROW IS STILL A ROW. Where a source offers two values the first is emitted and
the second carried in `alt`, reported as `hedged`; never choose per row by which value
looks better.

`MODERN` below sets each sort beside the modern phonology. **It is a second witness about
value, a tertiary one, and has no standing over the printed key about glyph identity.**
The emitted IPA stays Bogoras's; a contrast he heard that modern phonemics does not list
is not thereby his error.

**Length is kept.** Bogoras says a, e, i, u are "always long" and each is emitted with
`ː`, where modern descriptions give Chukchi no phonemic length. The editor's ruling is
that this table renders *what Bogoras said his letters sound like*.

**Stress is dropped.** U+02CA follows the stressed vowel and IPA's ˈ precedes the stressed
*syllable*, so placing it needs syllabification, which would be a guess.

**A straight apostrophe is not resolved.** U+0027 has no licensed position inside a Tier-1
form (`keying_spec.md` §2.1, §3), so a form carrying one is a keying error awaiting
repair, not a sound.

**`š` has no row.** The p. 10 key has it "like German *z*", [t͡s], and the one word that has
it, `Poša`, is Russian *пошёл*, with *sh*. `SIGNS` gives the alphabet page the key's value;
no word is said by it.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

MYTH = "myth"
KEY = "key"
READ = "read"

#: U+02CA, postposed to the stressed vowel. Dropped -- see the module docstring.
STRESS = "ˊ"
#: U+0021, "increased articulation stress" (`keying_spec.md` §2.1). Rare, and
#: it modifies delivery rather than naming a segment. Dropped, not flagged.
EMPHATIC = "!"
#: U+0304 macron / U+0306 breve: extra length and extra shortness.
LONG = "̄"
SHORT = "̆"
#: IPA's own extra-short is the combining breve, so that half is a straight
#: carry-over. Length is `ː`, appended -- the plain vowels are already long, so
#: a macron over one gives `ːː`, which is what extra-long means.
IPA_LONG = "ː"

#: U+0068, and **aspiration on what precedes rather than a segment of its own**
#: (editor's ruling). Mythology glosses it "as in English (used after č, t, l)", and
#: modern Chukchi has no /h/. Word-initially there is nothing to attach to, and the `h`
#: row in the table gives p. 10's plain "as in English" instead.
ASPIRATE = "h"
IPA_ASPIRATED = "ʰ"

#: No licensed reading inside a Tier-1 form (`keying_spec.md` §2.1): it lands in
#: `unresolved` and is never dropped or mapped.
UNDECIDED = {"'"}

# Ordered by length at load, longest match wins. Sequences are NFD, which is
# what the corpus is: `č` is c + U+030C, `g̣` is g + U+0323, `ä` is a + U+0308.
# Each row is (NFD sequence, IPA, grade, alternative-or-empty).
RULES: list[tuple[str, str, str, str]] = [
    # -- vowels ------------------------------------------------------------
    # The plain vowels are long but for `o`, which is no oversight.
    ("a", "aː", MYTH, ""),
    ("e", "eː", MYTH, ""),
    ("i", "iː", MYTH, ""),
    ("u", "uː", MYTH, ""),
    ("o", "ɔ", MYTH, ""),
    ("ä", "əː", MYTH, ""),          # ä, the long obscure vowel
    ("ê", "ɛː", MYTH, ""),          # ê
    ("ɵ", "o̝ː", MYTH, ""),          # ɵ, "between o and u, long"
    ("ŭ", "ʉ", MYTH, ""),          # ŭ, before the generic breve
    # **The obscure series is one vowel, not three.** The key glosses these jointly as
    # "obscure vowels (short)" and offers nothing to tell them apart. `ɪ` is not its own
    # IPA value.
    #
    # The short sorts, here and at `ŭ` above, are emitted with no breve. Both sources
    # distinguish "short", which these are, from "very short", which is what a breve
    # written over a vowel means.
    ("ᴀ", "ə", MYTH, ""),           # ᴀ
    ("ᴇ", "ə", MYTH, ""),           # ᴇ
    ("ɪ", "ə", MYTH, ""),           # ɪ
    # -- diphthongs --------------------------------------------------------
    # These beat the single vowels by length, so `au` is a diphthong and `aˊu`, stress
    # intervening, is two vowels, as in the print.
    ("ai", "ai̯", MYTH, ""),
    ("ei", "ei̯", MYTH, ""),
    # `ɔi̯`, not `oi̯`: the gloss is "like *oi* in *choice*", and the `o` row is ɔ.
    ("oi", "ɔi̯", MYTH, ""),
    ("au", "au̯", MYTH, ""),
    # One thing spelled two ways. Mythology: "a diphtong with an accent on *i*. It always
    # has a laryngeal intonation, ᵉiᵋ", so both rows emit the glottal, and the prominence
    # is on the closing element (`keying_spec.md` §2.5): `e̯i`, not `ei̯`.
    ("ᵉiᵋ", "e̯iˀ", MYTH, ""),  # ᵉiᵋ, before the bare ᵉi
    ("ᵉi", "e̯iˀ", MYTH, ""),             # ᵉi, the rising diphthong
    # -- consonants --------------------------------------------------------
    ("ᵋ", "ʔ", MYTH, ""),                 # ᵋ laryngeal
    # No `ɡ` alternative for "velar *g*": Chukchi has /ɣ/ and no native voiced stops, and
    # ɡ is plain `g`'s value below. Nor uvular: Mythology's grid puts `g̣ h q` on one
    # "Velar" row, but that row lumps velar with uvular and is no place claim.
    ("g̣", "ɣ", MYTH, ""),
    ("q", "q", MYTH, ""),
    ("k", "k", MYTH, ""),
    # "like *g* in *good*" (p. 10). Absent from Mythology.
    ("g", "ɡ", KEY, ""),
    # Word-initial only: everywhere else `impute` takes `h` as aspiration (`ASPIRATE`).
    ("h", "h", KEY, ""),
    ("ñ", "ŋ", MYTH, ""),                # ñ
    # the palatalization series, seven members (`keying_spec.md` §2.5). Six
    # are the mythology table's; `x˙` is the seventh and takes the same rule.
    ("d˙", "dʲ", MYTH, ""),
    ("t˙", "tʲ", MYTH, ""),
    ("s˙", "sʲ", MYTH, ""),
    ("n˙", "nʲ", MYTH, ""),
    # The key's gloss is *ich*, which is ç; xʲ is what the series rule gives, and leads.
    ("x˙", "xʲ", KEY, "ç"),
    ("č˙", "t͡ɕ", MYTH, ""),   # č˙, before č
    ("ǰ˙", "d͡ʑ", MYTH, ""),   # ǰ˙, before ǰ
    ("č", "t͡ʃ", MYTH, ""),         # č
    ("ǰ", "d͡ʒ", MYTH, ""),         # ǰ
    ("d", "d", MYTH, ""),
    ("t", "t", MYTH, ""),
    ("s", "s", MYTH, ""),
    ("n", "n", MYTH, ""),
    ("ř", "r̪", MYTH, ""),               # ř, dental, before r
    ("r", "r", MYTH, ""),
    ("b", "b", MYTH, ""),
    ("p", "p", MYTH, ""),
    ("m", "m", MYTH, ""),
    ("v", "β", MYTH, ""),
    ("l", "l", MYTH, ""),
    # **Lateral fricatives, not palatal laterals.** Modern Chukchi's one lateral is /ɬ/;
    # Bogoras's gloss is "posterior palatal *l*, surd and exploded, the tip of the tongue
    # touching the alveoli of the upper jaw, and the back of the tongue pressed against
    # the hard palate", which is that fricative with a palatal component. So `ɬʲ` leads
    # and plain `ɬ` is the alternative. `ʟ̣` is "like ʟ, but sonant": its voiced
    # counterpart.
    ("ʟ̣", "ɮʲ", MYTH, "l"),    # ʟ̣, before ʟ
    ("ʟ", "ɬʲ", MYTH, "ɬ"),   # ʟ
    ("w", "w", MYTH, ""),
    ("y", "j", MYTH, ""),
    # the p. 10 key's unmarked ASCII sorts, invisible to every glyph detector
    ("c", "ʃ", KEY, ""),                       # English *sh*
    ("j", "ʒ", KEY, ""),                       # French *jour*
    ("x", "x", KEY, ""),                            # *Bach*
    ("-", "-", KEY, ""),                            # the connector hyphen
    # -- described and no more ----------------------------------------------
    ("ë", "e", READ, ""),        # "like *a* in *make*", the vowel without its glide
    # "The tip of the tongue touching the palate a little above the alveoli of the upper jaw,
    # the back of the tongue free": a plain *l*, set back. Its words are Koryak, which has one.
    ("ḷ", "l̠", READ, ""),
    # "Velar", which is his word for uvular (`q` is "velar *k*"). Its words are Siberian
    # Yupik, where the sound is a uvular fricative (`kɪyaˊṛnaṛak`, now spelled with *gh*).
    ("ṛ", "ʁ", READ, ""),
]

#: What the alphabet page says of a sign no word is said by: a sort left without a row, a
#: mark, and the series with "a spirant added", an aspirated release.
SIGNS: dict[str, str] = {
    "š": "t͡s", "!": "◌͈", "'": ".",
    "b'": "bʰ", "p'": "pʰ", "d'": "dʰ", "g'": "ɡʰ", "k'": "kʰ",
}

#: Bogoras's sort -> `(modern phoneme, note)`, where the phoneme is `""` when
#: current descriptions have no counterpart for it.
#:
#: **A separate table, never a column of `RULES`**: `impute` emits Bogoras's own account
#: of his notation, and the two disagree systematically, over length, the palatalization
#: series and every voiced obstruent. Every row of `RULES` has an entry here.
#:
#: What Bogoras tells apart and Chukchi does not is given the one phoneme. Where the
#: descriptions say nothing, the letters of the words that both he and the dictionary of 1957
#: print decide (186 pairs, 2026-12-30). The empties are findings, not gaps (`NOT_TODAY`).
MODERN: dict[str, tuple[str, str]] = {
    # -- vowels. Modern: /i u e₁ e₂ o a ə/, dominant/recessive harmony.
    "a": ("a", ""),
    "e": ("e", "modern distinguishes a recessive e₁ from a dominant e₂; "
               "the notation does not"),
    "i": ("i", ""),
    "u": ("u", ""),
    "o": ("o", ""),
    "ä": ("ə", "the long member of the obscure series"),
    "ê": ("e", "which of the two modern e's is unsettled"),
    "ɵ": ("o", "о in all five words the dictionary of 1957 has too"),
    "ŭ": ("ə", "ы in both words the dictionary of 1957 has too"),
    "ë": ("e", ""),
    "ᴀ": ("ə", ""),
    "ᴇ": ("ə", ""),
    "ɪ": ("ə", ""),
    # -- diphthongs
    "ai": ("aj", "a vowel and /j/, not a unit"),
    "ei": ("ej", "a vowel and /j/, not a unit"),
    "oi": ("oj", "a vowel and /j/, not a unit"),
    "au": ("au", "two vowels, not a unit"),
    "ᵉi": ("", "not listed as a unit; the laryngeal is /ʔ/"),
    "ᵉiᵋ": ("", "not listed as a unit; the laryngeal is /ʔ/"),
    # -- consonants
    "ᵋ": ("ʔ", ""),
    "g̣": ("ɣ", ""),
    "q": ("q", ""),
    "k": ("k", ""),
    "g": ("ɣ", "no native voiced stops: г in both words the dictionary of 1957 has too"),
    "h": ("ɣ", "no /h/: г in all 26 places of the words the dictionary of 1957 has too"),
    "ñ": ("ŋ", ""),
    "d˙": ("", "no palatalization series in modern descriptions"),
    "t˙": ("t", "no palatalization series in modern descriptions"),
    "s˙": ("s", "no palatalization series in modern descriptions"),
    "n˙": ("n", "no palatalization series in modern descriptions"),
    "x˙": ("ɣ", "no palatalization series in modern descriptions"),
    "č˙": ("t͡ʃ", "no palatalization series in modern descriptions"),
    "ǰ˙": ("", "no palatalization series in modern descriptions"),
    "č": ("t͡ʃ", ""),
    "ǰ": ("", "no voiced affricate; loanwords only"),
    "d": ("", "no native voiced stops; loanwords only"),
    "t": ("t", ""),
    "s": ("s", ""),
    "n": ("n", ""),
    "ř": ("ɻ", "one of three rhotics the modern inventory has as one phoneme"),
    "r": ("ɻ", "\"mostly heard as an alveolar trill [r] between vowels\", "
               "which is where most of the corpus's forms put it"),
    "b": ("", "no native voiced stops; loanwords only"),
    "p": ("p", ""),
    "m": ("m", ""),
    "v": ("β", ""),
    "w": ("β", "the same phoneme as v"),
    "l": ("ɬ", "the one modern lateral, voiceless: л in all 83 places of the words the "
               "dictionary of 1957 has too"),
    "ḷ": ("", "in Koryak words alone"),
    "ʟ": ("ɬ", "the one modern lateral; Bogoras's four collapse here"),
    "ʟ̣": ("ɬ", "the voiced counterpart, not a phoneme of its own"),
    "y": ("j", ""),
    "c": ("", "no /ʃ/; what Bogoras heard here is unsettled"),
    "j": ("", "no /ʒ/; loanwords only"),
    "ṛ": ("", "in Eskimo words alone"),
    "x": ("ɣ", "an allophone of /ɣ/ after voiceless stops, not a phoneme -- "
              "which is what \"German Bach\" was describing"),
    "-": ("", "orthographic"),
}


#: The edition's words over the table and under it, in the joined book.
HOW_TO_READ = ("Square brackets give the sound he describes, in the International Phonetic "
               "Alphabet; slashes give the sound of Chukchi today that answers to it.")
#: The key leaves the stress mark out, the commonest in the book.
UNSAID = ("The key does not name the mark ˊ, which follows a stressed vowel: [ˈ] in the "
          "International Phonetic Alphabet, before the syllable. An extra long vowel is [aːː] "
          "there, and an extra short one [ă].")

#: In a word or two, why a sort is no sound of Chukchi today: every sort `MODERN` gives none.
NOT_TODAY: dict[str, str] = {
    **dict.fromkeys(("b", "d", "ǰ", "j"), "borrowed words only"),
    **dict.fromkeys(("d˙", "ǰ˙", "c", "!", "'", "b'", "p'", "d'", "g'", "k'"), "none"),
    "ᵉi": "a vowel and /ʔ/", "ᵉiᵋ": "a vowel and /ʔ/",
    "ḷ": "a Koryak sound", "ṛ": "an Eskimo sound", "š": "one borrowed word",
}


# NFD the table's own sequences before matching: some (`ä`, `č`, `ñ`) may be composed in
# this source file, and the corpus never is.
_BY_LEN = sorted(
    ((unicodedata.normalize("NFD", seq), unicodedata.normalize("NFD", out),
      grade, alt) for seq, out, grade, alt in RULES),
    key=lambda r: -len(r[0]))
_DROPPED = {STRESS, EMPHATIC}


@dataclass(frozen=True)
class Imputed:
    """One keyed form's imputed pronunciation.

    `complete` is False when anything fell through, and `ipa` is then empty; `unresolved`
    names what no rule reaches.
    """

    form: str
    ipa: str
    complete: bool
    unresolved: tuple[str, ...] = ()
    hedged: tuple[str, ...] = ()
    grades: frozenset[str] = field(default_factory=frozenset)


def impute(form: str) -> Imputed:
    """A keyed Bogoras form to imputed IPA.

    Case is folded first: an initial capital is orthography.
    """
    src = form
    w = unicodedata.normalize("NFD", form).lower()
    ipa: list[str] = []
    unresolved: list[str] = []
    hedged: list[str] = []
    grades: set[str] = set()
    complete = True
    i = 0

    while i < len(w):
        c = w[i]

        if c in _DROPPED:
            i += 1
            continue

        # The length marks apply to what was just emitted.
        if c == LONG:
            ipa.append(IPA_LONG)
            i += 1
            continue
        if c == SHORT:
            # `ĭ` is a short i, so the length the table gave the vowel comes off.
            if ipa and ipa[-1].endswith(IPA_LONG):
                ipa[-1] = ipa[-1][:-1]
            ipa.append(SHORT)
            i += 1
            continue

        # See `ASPIRATE`. With nothing before it the table's `h` row answers.
        if c == ASPIRATE and ipa:
            ipa.append(IPA_ASPIRATED)
            i += 1
            continue

        if c in UNDECIDED:
            unresolved.append(c)
            complete = False
            i += 1
            continue

        for seq, out, grade, alt in _BY_LEN:
            if w.startswith(seq, i):
                ipa.append(out)
                grades.add(grade)
                if alt:
                    hedged.append(seq)
                i += len(seq)
                break
        else:
            # Another script, or a sort left without a row. Named, and never carried into
            # the IPA (see the module docstring).
            if c.isspace():
                ipa.append(c)
            else:
                unresolved.append(c)
                complete = False
            i += 1

    return Imputed(
        form=src,
        ipa="".join(ipa) if complete else "",
        complete=complete,
        unresolved=tuple(dict.fromkeys(unresolved)),
        hedged=tuple(dict.fromkeys(hedged)),
        grades=frozenset(grades),
    )


def rows(forms: list[str]) -> list[dict]:
    """One report row per form, in the order given.

    Uniform keys: a row that dropped its empty columns would collapse the TOON table into
    the nested rendering.
    """
    out = []
    for f in forms:
        r = impute(f)
        out.append({
            "form": r.form,
            "ipa": r.ipa,
            "state": "complete" if r.complete else "partial",
            "unresolved": " ".join(r.unresolved),
            "hedged": " ".join(r.hedged),
            "grades": " ".join(sorted(r.grades)),
        })
    return out
