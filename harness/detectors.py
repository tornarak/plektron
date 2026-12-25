"""Mechanical detectors (charter, 'Transcription Detection').

Union: inventory-glyph match ∪ word-medial [AEIL] ∪ dot-above-g ∪
apostrophe-adjacency ∪ English-lexicon miss, plus quote/bracket balance.
All heuristic triage — the numerator is a floor by construction; unmarked
ASCII inventory members (c, s, j, x) are invisible here and always will be.

One member of that union is not like the others. `dot_above_g` is a **trap**
detector: the inventory glyph is g+U+0323 (dot *below*), and g+U+0307 is its
lookalike, so a hit reports a keying error rather than a non-English token. It
therefore does not earn the lexicon suppression the others do — see
NON_ENGLISH_HITS.

`detect_all` returns those as **two** lists, `tokens` and `balance`, because
they are two record shapes — `{type, index, token}` and
`{type, paragraph, detail}`. Interleaved they would be a ragged table, which
the tabular encoder cannot collapse; see emit.py.

`index` is the ALTO line identity, not a position in the draft — see
`detect_all` for why the position it replaced was worse than no number.

The floor is a floor, but it is not an excuse for noise above it. A detector
that fires on ordinary English is worse than one that stays quiet, because it
buries the real hits and — where a hit suppresses a later check — masks them
outright. Hence the word-boundary guard on MEDIAL_CAPS, the edge-only
punctuation stripping in `lexicon_miss`, and the whitelist.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from lxml import etree

from . import keying
from .keying import Rules
from .layout import hyphen_leads, stem_for
from .parallel import ptrack
from .russian import lemma

# **The tables this module reads are data, not constants**: a text's `keying.Rules`,
# composed from its workspace's `config/keying.json` and its own (`keying.py`). The
# notes below say why each table is shaped as it is; the keys they name are
# `rules.inventory`, `rules.lookalikes`, `rules.tier1_traps`, `rules.mark_license`
# and `rules.orthographic_bases`.
#
# Marked inventory glyphs (keying spec §2), NFD bases + combiners + atomics: `inventory`.
# U+0121 is deliberately absent, and the absence is the fix rather than an oversight.
# It decomposes canonically to g+U+0307, and `detect_all` NFD-normalizes every line
# *before* consulting this set, so a single-codepoint member could never match; it sat
# here reporting coverage it did not have. DOT_ABOVE_G tests the sequence instead,
# which is where that trap belongs anyway, since U+0121 is not an apostrophe
# lookalike and flagging it here would duplicate the hit under a misleading name.
# The triage set itself is `lookalikes`.

# What a trap glyph *displaces*, inside a Tier-1 form. `LOOKALIKES` says a character
# is suspicious; this says what was meant, which is what lets a check reconstruct the
# form the reader intended and look it up in the store. That turns a wrong glyph from
# something that hides a page into something that identifies it.
#
# **The failure this exists for.** A Tier-1 form keyed with U+2019 carries no
# inventory member, so `bears_inventory` is false, so the page reports `tokens: 0,
# types: 0` and every arm of `proposal marks` goes quiet \u2014 indistinguishable from a
# page of plain English. `3-024` keyed `Ta\u2019lo` eight times that way and `3-199` keyed
# `Ke\u2019rek` twice, two hundred pages and one documented post-mortem apart. Neither was
# findable by any instrument; both were caught by someone reading the reader's prose.
#
# Held against `validate.LOOKALIKE_GREPS` by `test_lookalike_scope.py`. That table
# states the same pairs as prose ("U+2019 traps U+02CA") and is the Tier-1-scoped
# worklist; this one is machine-readable so a fold can use it. Two copies with a gate
# between them, which is this repo's idiom for VERBS.md and the CLI tree alike; what
# it forbids is two copies with a comment between them.
#
# U+02E2 is deliberately absent: it traps U+1D4B *or* U+1D49, and a reconstruction
# needs one target. A two-way trap stays a worklist line. The table is `tier1_traps`:
# U+2019 is the one that has actually cost pages twice; U+0027 because \u00A72.1/\u00A73 allow
# no straight apostrophe in a Tier-1 span, ever; U+2013 because a numeric range is a
# compound joiner, not a \u00A72.11 dash; U+0131 because \u00A72.3 licenses only \u026A.

# Mark\u2013base licensing (keying spec \u00A72.6), as a **closed allow-list per mark**: the
# mark may sit on these bases and nowhere else. Closed rather than a deny-list because
# the spec says so outright — the breve is productive as a length mark, so further
# bases may be licensed, but "only on attestation the editor has stamped, never on
# symmetry". A deny-list would silently admit every base nobody had thought of.
#
# Unlike everything else in this module this is **not triage**. A detector answers
# "worth a look"; this answers "impossible", so it is reported as an error and not a
# flag, and it is the one check here that can block a write. The distinction matters
# because an unlicensed mark has no reading to adjudicate: `\u026A` + breve is not a hard
# case between two glyphs, it is a sequence the notation does not contain.
#
# Only marks the spec actually rules on appear. The others (U+0302, U+0303, U+030C,
# U+0323, U+0308, U+0304) have no licensing table yet, and inventing one by analogy
# from the corpus is precisely what \u00A72.6's last paragraph forbids.
#
# `j` is why this exists as code. `1-073` prints \u01F0 three times in `Ne\u01F0-`, `\u00D1e\u02CArg\u0323e\u01F0-`
# and `Qu\u02CAule\u01F0-`; a reading pass took the mark for a breve, and review corrected two
# of the three and missed the third — one page, one form, three occurrences, and the
# inconsistency survived a human pass because nothing compared them. Breve-on-j is now
# unrepresentable rather than merely wrong.
#
# Cyrillic \u0438 is licensed for the breve, and it is not a \u00A72.6 widening. \u0439 is a letter
# of the Russian alphabet whose *canonical* decomposition is \u0438 + U+0306, so NFD turns
# every Russian word carrying one into a base+mark sequence that asserts nothing an
# editor read off a letterform \u2014 the licensing question \u00A72.6 asks does not arise.
# (\u0451 = \u0435 + U+0308 is the same case and needs no entry, since U+0308 has no table.)
#
# It is an entry in the allow-list rather than a script test in `unlicensed_marks`,
# and that was a deliberate call against the tidier-looking alternative. "Consult the
# table only for Latin bases" states the scope more honestly but decides it by
# inference, and the corner cases are unbounded \u2014 marks after digits, punctuation and
# spacing bases, Greek, mixed-script transliteration \u2014 each one a silent skip rather
# than a loud error. An explicit set has exactly the members it has. The comment can
# carry the nuance; the code should stay dumb.
#
# `edition/authorities.json` \u2014 73 bibliography entries, most printed twice, once in
# pre-1918 Russian \u2014 is what exposed this: 72 errors, no readings. Collation will hit
# it far harder once Russian body text starts arriving.
# The bases on which a mark is ordinary European or Russian orthography rather than
# notation an editor read off a letterform. `proposal_check._notation_codepoints`
# reads it to decide what a `resolved` field must account for: that field is an
# account of a mark the reader *settled at the raster*, so asking for one about \u0439 in
# a Russian title or \u00FC in a German one demands an invented account, indistinguishable
# from a real one. `MARK_LICENSE` reads the breve row for the opposite purpose. One
# source, so the two cannot drift apart about which bases those are.
#
# **An exclusion list, not a licensed-base list, and that is the whole point.** A
# diaeresis on a base named nowhere here is still counted, so a novel one is a loud
# question rather than a silent skip \u2014 the same call `MARK_LICENSE` makes below
# against a "consult the table only for Latin bases" script test.
#
# Measured off `gt/ocr`, not assumed. Diaeresis: \u00E4 162, \u00C4 8, \u00EB 1 are Tier-1 (\u00A72.3,
# and the alphabet key on `1-030` sets no other base); \u00F6 34, \u00FC 6, \u00DC 1 are
# Nordenski\u00F6ld, M\u00FCller and L\u00FCtke, and \u00EF 2 is `Ma\u00EFn` on `1-175`, hiatus in a Russian
# river name. The one \u00EB is `Ge\u00EBk Land` on `1-048`, beside `Ve\u1D4B\u00F1` on the same line \u2014
# Tier-1, which is why `e` is absent here and `a` with it. The table is
# `orthographic_bases`: the breve on \u0438/\u0418 (\u0439/\u0419), never u/i, which are sorts (\u016D \u00A72.2,
# \u012D \u00A72.6); the diaeresis on o O u U i I, never a/e, which are sorts (\u00A72.3).
#
# The licence is `mark_license`, and its breve row holds the orthographic bases too
# \u2014 `keying._check` refuses an orthographic base the mark is not licensed on.
# U+0308 deliberately has **no** `MARK_LICENSE` row, and adding one would be a
# defect rather than the next tidy step. `MARK_LICENSE` is a hard gate \u2014 `corpus
# normalize` exits 1, `tei validate` raises, `ocr restore` refuses to write \u2014 and
# the diaeresis's non-Tier-1 bases are ordinary Latin vowels that European names
# use freely, so a row would fail on all 43 attested \u00F6/\u00FC/\u00DC/\u00EF. keying_spec.md says
# the opposite in as many words at `Nordenski\u00F6ld`: "Gate: none." The breve can be
# gated only because its non-Tier-1 bases are a closed foreign-script pair.


# The licensed marks as one character class, so *finding* them is a C-level scan
# rather than a dict lookup per character.
#
# This runs over every character of every scoped file on a corpus `normalize`, and
# the table has **one** entry — so it was making 5.7 M `dict.get` calls to locate
# occurrences of a single codepoint, and accounted for 57% of the gate's runtime.
# Derived from the table rather than written out beside it, so adding a mark cannot
# leave the two disagreeing: `rules.licensed_marks`.


def unlicensed_marks(text: str, rules: Rules) -> list[dict]:
    """Every combining mark sitting on a base its licence does not cover.

    Assumes NFD, so a base is simply the character before the mark. A mark in
    initial position has no base at all and is reported the same way — it cannot be
    licensed by anything, and it is a real corruption rather than a keying choice.
    """
    text = unicodedata.normalize("NFD", text)
    out = []
    for m in rules.licensed_marks.finditer(text):
        i = m.start()
        ch = m.group()
        allowed = rules.mark_license[ch]
        base = text[i - 1] if i else ""
        if base in allowed:
            continue
        out.append({
            "mark": f"U+{ord(ch):04X} {unicodedata.name(ch, 'UNNAMED')}",
            "base": (f"{base!r} (U+{ord(base):04X})" if base else "(nothing — "
                     "mark in initial position)"),
            "licensed_on": " ".join(sorted(allowed)),
            "context": text[max(0, i - 12):i + 8],
        })
    return out


# keying_spec.md §2.1 and §3: U+0027 has no use inside a Tier-1 span — the p. 10
# key's spirant and pause marks have never been seen in the corpus, and a raised
# comma-shaped mark there is stress U+02CA. So every straight apostrophe in a
# Tier-1 token is an error, whatever sits beside it. An earlier version passed
# one silently after b/p/d/t/g/k (the key's spirant environment) and
# downgraded V_V to advisory; both were licences for a mark nobody has ever
# read, and `3-004` alone put the mistyped-for-stress error on 30+ lines.


def apostrophe_licensing(text: str) -> list[dict]:
    """Every U+0027 in `text`, each reported as 'unlicensed' with its context.

    One kind only, kept as a dict for the callers that key on it: there is no
    position inside a Tier-1 span where the codepoint is licensed (§2.1).
    """
    nfd = unicodedata.normalize("NFD", text)
    return [{"kind": "unlicensed", "context": nfd[max(0, i - 10):i + 10]}
            for i, ch in enumerate(nfd) if ch == "'"]
# There is deliberately no SMART_QUOTES detector. Curly quotes are what the book
# prints, and under the Tier-1-scoped ASCII policy (keying spec section 1) English
# prose reproduces them, so a flag here fires on correct text: the noise this
# module's docstring warns about. The rule that survives is narrow, that inside a
# Tier-1 span U+2019 traps U+0027, and it can only be enforced where the language is
# known. The draft plaintext carries no markup, so it lives in
# validate.LOOKALIKE_GREPS against the TEI instead.
# Word-*medial*: an ASCII capital A/E/I/L inside a token, where a small-cap
# ᴀ/ᴇ/ɪ/ʟ was meant (keying spec §5.4). The first character of a token is
# excluded, or every capitalised English word beginning A/E/I/L ("English",
# "Iron", "Later") fires — noise, and, because a hit used to suppress the
# lexicon check, a mask over real signal.
#
# **A Tier-1-exclusive character counts as word-internal and as a lowercase
# neighbour**, and that is what the two branches below are for. `2-034`'s `Lo`,
# in a stressed hyphenated compound and corrected to small-cap ʟ by review, sits
# immediately after a stress mark: not a letter, so a plain `(?<=[a-z])` missed
# it. The stress mark is not a word boundary — it is part of the word, and it
# occurs nowhere but inside a Tier-1 form, so it stands in for a lowercase letter
# exactly.
#
# **This replaces a rule that had widened to `(?<!^)(?<!\s)[AEIL]`**, which
# caught the `ˊLo` case by dropping the neighbour requirement altogether and so
# fired on **every all-caps English word in the corpus** — `BOGORAS, THE
# CHUKCHEE.` is the running title of ~694 pages, and every one of them reported
# two hits. That is precisely the failure this module's own docstring names:
# a detector firing on ordinary English buries the real hits. An all-caps token
# cannot fire here again, because neither branch admits an uppercase ASCII
# neighbour on the deciding side — and no Tier-1 form in the restored corpus is
# fully uppercase, so nothing is given up. Compiled per rule set as
# `rules.medial_caps`, its Tier-1 class being the text's inventory.
# **Inside a Tier-1 token a hyphen is not a word boundary**, and the branches
# above cannot say so: both want the capital preceded by a letter or a Tier-1
# glyph, and a hyphen is neither. `H\u026ato\u02ca-Lap` (2-040 l5, 2-058 l9) therefore
# kept a full-height medial capital through a reading pass *and* an
# adjudication \u2014 nothing fired. Worse, the element-initial position routed it
# to `marks`' `smallcap-l`, whose prior reads 7 ASCII `L` against 0 `\u029f` and so
# actively endorses the capital. A compound's second element is medial: the
# hyphen joins morphemes of one lexical item, not two English words.
#
# **Gated on the token already carrying an inventory glyph**, exactly as the
# apostrophe checks in `detect_all` are, because ungated it is the noise this
# module exists to refuse. Measured over restored ground truth: 14 tokens
# corpus-wide set `-[AEIL]`, and 13 are English compounds \u2014 `Baffin-Land`,
# `Chukchee-Eskimo`, `Large-Anui`, `Amur-Lande` \u2014 which the gate excludes
# whole. The one Tier-1 form among the 14, `\u00ca\u02cann\u026a\u010dh\u026a-Latu\u02ca\u1d4bwg\u0323\u00ea` (1-071), is a
# false positive and is accepted as one: its second element is itself a proper
# name, so no rule separates it from `-Lap`.
#
# **That acceptance is not free, and the cost is a gate rather than an
# advisory.** `proposal_check._present_codepoints` counts these positions, so
# an ASCII capital inside a Tier-1 token that `resolved` does not name is a
# `resolved/text mismatch` defect \u2014 which is precisely how the real case bites
# (2-040 l5 and 2-058 l9 both fail it now, where they passed clean at the
# time), and equally what a reader keying `-Latu\u02ca\u1d4bwg\u0323\u00ea` will have to answer by
# naming U+004C. One page in the corpus pays that; two got through without it.
# `rules.hyphen_medial_caps`.
DOT_ABOVE_G = re.compile(r"\u0121|g\u0307")
TOKEN = re.compile(r"[^\s]+")


def medial_cap_positions(text: str, rules: Rules) -> list[int]:
    """Offsets of every word-medial ASCII A/E/I/L in `text`, hyphen rule included.

    **The one definition**, because the rule is asserted in three places that
    must not drift: `detect_all`'s reader-facing flag, `marks.is_medial`'s
    position routing, and `proposal_check`'s codepoint accounting.
    `test_proposal_marks.py` pins the first two together; this is what keeps
    the pinning honest rather than a coincidence. Tokenizes because the
    Tier-1 gate on the hyphen branch is a property of the token, not the line.
    """
    out: list[int] = []
    if not rules.on("word_medial_caps"):
        return out
    for m in TOKEN.finditer(text):
        tok, base = m.group(), m.start()
        out += [base + h.start() for h in rules.medial_caps.finditer(tok)]
        if any(c in rules.inventory for c in tok):
            out += [base + h.start() for h in rules.hyphen_medial_caps.finditer(tok)]
    return sorted(set(out))
# keying_spec.md section 5.1: base letter + combining mark pairs known,
# corpus-wide (`harness lexicon marks`), to have a strong bare-vs-marked
# skew inside a specific suffix family -- a bare reading there is
# presumptively suspect before the raster is even consulted. A table rather
# than one regex per class, so a newly measured skew is a data row to add,
# not new code.
#
# Each entry: (mark codepoint, base letter, suffix continuations that base
# must be immediately followed by). `g` + U+0323 (dot below) before
# `-\u026a`/`-\u026an`/`-\u026at` is the only class measured strongly enough to encode so
# far -- dropped dot-below under g is the single most repeated miss in this
# project's keying history, and specifically recurs in this noun-forming
# suffix family, not merely a kinship-vocabulary pattern (`va'\u026arg\u0323\u026an`,
# "spirit", takes the same one). It covers `-g\u026a`/`-g\u026an`/`-g\u026at`, `-rg\u026an`,
# `-\u026arg\u026an`, `-mg\u026an`, ... uniformly, since the check is on `g` itself and
# what precedes it is not consulted. `3-005` is the page that showed a bare
# `g` in this exact position accepted at face value more than once in one
# session, after which this table replaced a single hardcoded regex.
SUFFIX_MARK_DROPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("\u0323", "g", ("\u026a", "\u026an", "\u026at")),
)
# Punctuation stripped from a token's *edges* before lexicon lookup. Internal
# hyphens and apostrophes are load-bearing in English too ("sea-mammals",
# "don't"), so they survive to the split below instead of being deleted.
#
# **U+0027 is deliberately absent, and the absence is the rule rather than an
# oversight.** Inside a Tier-1 form the straight apostrophe is a mistyped stress
# mark (keying_spec.md §2.1, §3) — the one error `apostrophe_flags` exists to
# catch — and it survives in `INVENTORY_CHARS` so that it is seen. Stripping it
# off a token's edge would hide that error from every report at once, and would
# misreport a form whose last character is the slip. Nothing is lost on the English side by
# keeping it: `lexicon_miss` splits its core on `'` regardless, so `dogs'` and
# `'tis` reduce to the components they always did.
#
# The curly quotes are the other half of the same cut. The print wraps glosses,
# quoted speech and -- on `2-045`, `3-119`, `3-135` -- native forms in them, so
# a whitespace tokenizer hands the quote back stuck to the token. A form inside
# a gloss quote is not a different word, so they are stripped here, in the one
# shared cut, rather than in a second strip downstream -- which is where they
# used to sit, applied after `suggest_native_forms` had already published the
# quoted form.
#
# **The superscripts are here because a footnote marker is typography, not part of
# the word.** `str.strip` takes a character *set* and stops at the first member it
# does not know, so without them `Keliˊlhu.¹` kept both — the digit blocked the
# period behind it — and entered every native frequency table as a form distinct
# from the `Keliˊlhu` that seven other lines spell. 14 such tokens across the
# store, each splitting a real form's count.
#
# **The guillemets and the low-9 quote are the Russian print's quotes**, the 1900
# *Materials*' `«…»` and `„…“`, and the single `‚…‘` it sets for a quotation
# inside `«…»` (1-258, 1-328, 1-383), here for the curly quotes' reason:
# that book's machine-read native candidates carried 340 `«` and 154 `»` stuck
# to an edge, each making its token unkeyable for `lexicon lookup`. *The Chukchee* sets none but
# one `„` in English (`3-158`), so its native tokens are unchanged.
EDGE_PUNCT = "\"()[]{}.,;:!?—\u2013-*\u2020\u2021\u00A7\u00B6“”‘’„‚«»¹²³⁴⁵⁶⁷⁸⁹"

#: An English possessive, straight or curly. `EDGE_PUNCT` cannot reach it: the
#: token ends in `s`, so the strip stops before the apostrophe and `Orion’s`
#: counts as a form distinct from the `Orion` five lines up. A name the book
#: mostly sets possessively then ranks twice and reads as two candidates — the
#: same defect the superscripts caused above, one construction over.
#:
#: **The curly one is the corpus's** and not a stray: `keying_spec.md` §1 scopes
#: the ASCII apostrophe policy to Tier-1, and English prose reproduces the print.
_POSSESSIVE = re.compile(r"['\u2019]s$")

#: What may stand between a full stop and the next word — a closing quote or
#: bracket. Scanned past, so `…said so.” Nevertheless` reads as a sentence head.
_CLOSERS = "\"')]}\u00bb”’"

#: What ends a sentence. `:` and `;` are deliberately absent — English does not
#: capitalize after either, so a capital following one is evidence of a name
#: rather than of a sentence head.
_SENTENCE_END = ".!?"

#: What opens a quotation: the *Materials*' «…» and „…“, and English “…“.
_OPENERS = "\u00ab\u201e\u201c"


def opens_sentence(text: str, at: int) -> bool:
    """Is the token at offset `at` the first word of its sentence?

    **A line break is not a sentence break**, which is why this walks the joined
    draft rather than testing an offset against a line. The ALTO holds one
    printed line per record and a sentence runs across as many as the compositor
    needed; asking "is this the first token of its line" would call every line's
    opening word a sentence head, which is most of the page.

    Start of text counts. An abbreviation does not — `Lieut. Smith` reads as a
    sentence head here, and nothing in the string says otherwise, which is why
    the caller uses this as one of two conditions and never on its own.
    """
    i = at - 1
    while i >= 0 and text[i].isspace():
        i -= 1
    # **An opening quotation mark opens a sentence of its own**: direct speech
    # starts on a capital wherever it stands in the frame (`говоритъ: «Напрасно!»`,
    # `said, “Never”`), and read as mid-sentence, every reply in a tale's dialogue
    # ranked as a capital no position explains.
    if i >= 0 and text[i] in _OPENERS:
        return True
    while i >= 0 and (text[i].isspace() or text[i] in _CLOSERS):
        i -= 1
    return i < 0 or text[i] in _SENTENCE_END

# A hyphen that is the **last character of a printed line** is the compositor's
# word break, not a hyphen in the word. The ALTO stores one line per printed
# line, so `Chuk-` / `chee` reaches the tokenizer as two tokens and both are
# reported as words no dictionary knows. A letter must precede it, so a rule, a
# dash used as punctuation and a numeric range are not joined.
#
# A word-*internal* hyphen is never touched. It is load-bearing in Americanist
# notation, and the collation licence to join a broken word is restricted to
# European languages -- the hyphenated compounds of `3-004`/`3-005` and
# `2-045`'s quoted spirit-compound are correct as they stand.
#
# The combining run between the letter and the hyphen is not decoration. The
# corpus is NFD, so a native word ending in a marked letter ends in base + mark
# + hyphen, and Python's `\w` does not match a combining mark — without it
# `reˊkkeñ-` / `spirits` stays broken, i.e. the rule would work on English and
# quietly fail on exactly the forms with no dictionary to catch them.
#
# U+02D9 rides in that run for the same reason. It is the one inventory glyph
# that is neither a letter nor a combining mark — a spacing modifier, so `\w`
# refuses it — and it follows its letter as a combining mark would: `3-038`'s
# `viˊn˙-` / `vɪtkurkɪn` stayed two forms with a hyphen between them.
_BREAK_HYPHEN = re.compile(r"[^\W\d_][̀-ͯ˙]*-$")
#: The two sides of a hyphen the compositor moved to the continuation's head:
#: a line ending on a letter, and a next line opening `-` then a letter.
_ENDS_LETTER = re.compile(r"[^\W\d_][̀-ͯ˙]*$")
_LEADS_HYPHEN = re.compile(r"-[^\W\d_]")


def join_broken_words(recs: list[dict], lead: bool = False,
                      joins: frozenset[str] = frozenset()) -> list[str]:
    """The texts of `joined_words`, which is where the reasoning lives.

    Six callers want exactly this and nothing else — the flag arms, the handle
    arm, the native-corpus walk — because for them the hyphen is the evidence
    and not a defect: `lexicon_miss` resolves `Chuk-chee` by testing the
    concatenation as a *reading* of the token, which is only possible while the
    token still says where it was cut. The one caller that must produce prose,
    `generate.page_blocks`, takes the cuts as well. `lead` and `joins` are
    `joined_words`'.
    """
    return joined_words(recs, lead=lead, joins=joins)[0]


def joined_words(recs: list[dict], lead: bool = False,
                 joins: frozenset[str] = frozenset()
                 ) -> tuple[list[str], list[list[int]]]:
    """Rejoin words the compositor broke across a line end. Same length in, out.

    **`joins` is the editor's `join` rulings** (`rulings.hyphen_joins`): a word
    broken with no hyphen at all, `ђоон` / `каlе́` (1-370), which the line cannot
    tell from two words. Where a line's last token and the next line's first make
    a ruled word, closed or across a hyphen, they are joined as the row spells
    it, with no cut recorded: the hyphen is the word's, as under `lead`.

    **`lead` is the text's `hyphen_leads`** (`layout.hyphen_leads`): its printer
    sets a compound broken at its own hyphen with the hyphen opening the next
    line, `тен` / `-ко́јӈын` (the *Materials*, 22 times on 20 pages, every one a
    native compound). Then a line ending on a letter takes a next line's
    `-`-opened first token, hyphen and all, and no cut is recorded: the hyphen is
    the word's, so nothing downstream may close it. Off by default, because
    The Chukchee sets a cited suffix there (`the word` / `-ret`, `3-005`).

    Returns the joined texts and, beside each, the character offsets in it that
    hold **a hyphen this function put there** — the compositor's cut, which is
    the one fact about it no later pass can recover by looking. `Chuk-chee` and
    `so-called` are the same string shape and a different hyphen; the offset is
    what separates them, and `resolve_break_hyphens` is what spends it.

    Takes `lines.page_lines` records and returns their texts, so the caller's
    records and this output stay positional to each other and `index` never
    moves. `text` and `zone` are read, and nothing else.

    `recs` must already be in **reading order**, the printed sequence, which is
    what `page_lines` returns. ALTO document order is *not* it (harness/README.md, "line
    output is in reading order, but `index` is an identity"), and joining along
    document order would splice the foot of one column onto the head of another.

    **Reading order is the whole answer, and the continuation is simply the next
    non-empty line.** A geometric guard sat here for a while — first "a candidate
    more than half the stem's width away in `hpos` is a different column", then a
    vertical restatement of it — and both were mistakes of the same kind, so the
    reasoning is worth keeping rather than the code. `gt/ocr/` is adjudicated
    ground truth in adjudicated order: if the line after a broken word is not its
    continuation, the *segmentation* is wrong, and no arithmetic over boxes here
    can do anything but guess at which of two wrong answers to give. Measured
    over both ALTO stores, the horizontal rule moved 22 joins away from the next
    line: **2 were the case it was written for and 20 were corruptions** — a
    figure runaround read as a column (`1-314` printed `The Chuk-their`, the
    sentence losing `their` outright), a narrow measure beside a figure
    (`1-116`, `1-240`, `2-088`), a caption line 147 px wide whose tolerance came
    out at 73 and refused everything (`1-114`), and, having no vertical bound,
    `1-222` joining `I col-` at vpos 1073 to a word at vpos 3039.

    The 2 it got right are both `1-101`, whose gloss list is mis-segmented: four
    of its lines merge the two columns into one full-measure line mid-sentence
    and the rest do not, so that page does not read linearly however this
    function behaves. **A page whose lines are out of order is fixed in
    `gt/zones/`, not here.**

    The join is positional and says nothing about language. A line ending in
    letter + hyphen takes the first whitespace-delimited token of the next
    non-empty line; that line loses it. Nothing else moves, so the record a token
    sits on is still the record the *word* started on, and every other token
    keeps its line — which is what lets `native_corpus_lines` go on citing
    `index`.

    The join is positional and says nothing about language. A line ending in
    letter + hyphen takes the first whitespace-delimited token of the next
    non-empty line; that line loses it. Nothing else moves, so the record a token
    sits on is still the record the *word* started on, and every other token
    keeps its line — which is what lets `native_corpus_lines` go on citing
    `index`.

    Deliberately no language test, and it is worth stating why rather than
    leaving it to look like an omission. Whether the hyphen is the compositor's
    is a fact about the line break — the measure ran out — and that is equally
    true of an English word and a Tier-1 one. A rule that joined only ASCII would
    leave a native form cut in half in exactly the store that has no dictionary
    to notice.

    **The hyphen is kept, not dropped, and that is the one judgement in here.**
    Dropping it is what a modern de-hyphenator does and it is what this was first
    written to do; measured over `gt/ocr/` it manufactured nine words the book
    does not contain — `reindeerowner`, `treetrunk`, `beaconlamp`,
    `Shootingstars` — because a *real* compound hyphen falling at a line end is
    indistinguishable from a break, and nothing in the ALTO can separate the two.
    Deleting it is also not neutral where it matters most: U+002D is the licensed
    Tier-1 hyphen (keying_spec.md §1), so dropping one inside a native compound
    edits an inventory character on a guess. Keeping it leaves the printed
    ambiguity intact and visible; the English arm resolves it with the dictionary
    it already owns, by testing the concatenation too (`lexicon_miss`), which is a
    reading of the token rather than an edit to it.

    **What was wrong with that was the word *nothing*.** Nothing in the ALTO can
    separate the two, and nothing had to: `gt/ocr/` sets the same word mid-line
    on other pages, where the measure does not account for a hyphen, and that is
    a witness — `seal-skin` 81 times and `seaskin` never, `sometimes` 316 times
    and `some-times` never. So the ambiguity was an evidence problem asserted as
    an ambiguity, which is this project's most-named failure and the one it is
    least good at seeing in itself; `docs/decisions.md` has the measurement.
    This function still keeps the hyphen, because its callers need the token to
    say where it was cut. `resolve_break_hyphens` spends the offsets, on the one
    arm that sets prose, and refuses a Tier-1 token before it counts anything —
    the reason above holds there unchanged and is the reason it is refused.

    **The continuation must be in the same zone, and that is not the geometric
    guard this function threw out.** That one asked whether a box was too far
    away, which is arithmetic over coordinates and can only guess; this reads the
    label a human keyed. Where the two lines sit in different zones the store is
    not silent about it — it has already said one is prose and the other is the
    apparatus — and a body word's continuation is never a footnote.

    Measured over `gt/ocr/`: **523 joins, of which 4 cross a zone, and all four
    are `MainZone-P` into `MarginTextZone-Notes`.** There is no other cross-zone
    join in the adjudicated corpus, so the rule refuses four things and nothing
    else. All four were corruptions of two texts at once. `1-075` printed
    `…mouth of the Kolyma west-` as its last body line and the join glued the
    following footnote's marker onto it — `Kolyma west-¹` — while the note it
    stole from opened `Bogoras, Chukchee Materials, p. 345.` with no marker left
    at its head. `1-091`, `1-203` and `1-243` are the same, and those four pages
    are exactly the four the generator reported as "no marker at the head of this
    note".

    The stem is left broken, which is the honest outcome: its continuation is the
    *next page's* first body line, and what crosses a page boundary is the seam's
    business and not this function's.

    Iterates from the last line back, so a word broken twice (a stem, a
    continuation itself ending in a hyphen) resolves in one pass — and the
    offsets follow the text through both splices, which is why they are absolute
    in the line rather than relative to a token. A doubly-broken word ends up one
    token carrying two of them.
    """
    out = [(r.get("text") or "") for r in recs]
    cuts: list[list[int]] = [[] for _ in out]
    for i in range(len(out) - 2, -1, -1):
        stem = out[i].rstrip()
        broken = bool(_BREAK_HYPHEN.search(stem))
        if not broken and not ((lead or joins) and _ENDS_LETTER.search(stem)):
            continue
        nxt = next((k for k in range(i + 1, len(out)) if out[k].strip()), None)
        if nxt is None:
            continue
        # **A word does not continue into another zone.** Absence of a label on
        # either side is not a barrier — a caller with no zones must still join.
        if recs[i].get("zone") != recs[nxt].get("zone"):
            continue
        parts = out[nxt].split(None, 1)
        if not broken:
            glue = ""
            if not (lead and _LEADS_HYPHEN.match(parts[0])):
                # **A ruled join**: the row's spelling says whether the word
                # takes a hyphen at the break, and nothing else may supply one.
                last = stem.split()[-1]
                glue = next((g for g in ("", "-")
                             if _fold(last + g + parts[0]) in joins), None)
                if glue is None:
                    continue
            # **The compound's own hyphen, set at the head of the continuation**
            # (`lead`): `тен` / `-ко́јӈын` is `тен-ко́јӈын`. Joined with no cut
            # recorded, since the hyphen is the word's and no pass may close it.
            stem += glue
            head = len(stem)
            rest = len(out[nxt]) - (len(parts[1]) if len(parts) > 1 else 0)
            cuts[i] = cuts[i] + [c + head for c in cuts[nxt] if c < len(parts[0])]
            cuts[nxt] = [c - rest for c in cuts[nxt] if c >= rest]
            out[i] = stem + parts[0]
            out[nxt] = parts[1] if len(parts) > 1 else ""
            continue
        # `stem` is a prefix of `out[i]`, so its hyphen's offset is its offset in
        # the joined line too, and the continuation's own cuts shift by exactly
        # the length that now precedes them. The rest of the donor line keeps
        # its cuts, moved back by the head it lost.
        head = len(stem)
        rest = len(out[nxt]) - (len(parts[1]) if len(parts) > 1 else 0)
        # **Under `lead` a hyphen at both ends is one hyphen printed twice**
        # (`1-379` «Чело-» / «-вѣкъ»): the repeat is dropped, so the cut is the
        # break's alone and the ordinary rule may close it, where it set
        # `Чело--вѣкъ`. The continuation's own cuts move back by the one dropped.
        rep = 1 if lead and _LEADS_HYPHEN.match(parts[0]) else 0
        cuts[i] = (cuts[i] + [head - 1]
                   + [c + head - rep for c in cuts[nxt] if rep <= c < len(parts[0])])
        parts[0] = parts[0][rep:]
        cuts[nxt] = [c - rest for c in cuts[nxt] if c >= rest]
        out[i] = stem + parts[0]
        out[nxt] = parts[1] if len(parts) > 1 else ""
    return out, [sorted(c) for c in cuts]


#: `midline_forms`, memoised on the root. Keyed on the root alone and not
#: stamped the way `_lexicon` stamps `edition/entities/`, because the difference is real:
#: `edition/entities/` changes *inside* a process — `edition_ui._guarded` writes it on a
#: browser click — and `gt/ocr/` does not. `ocr restore` and `ocr edit` are
#: separate invocations, and the one long-lived process that reads this,
#: `edition serve`, writes `tei/` and the entity store and never the ALTO.
_MIDLINE: dict[str, dict[str, tuple[int, frozenset[str]]]] = {}


def _fold(tok: str) -> str:
    """A token as the attestation index keys it: NFD, edge-stripped, lowercased."""
    return unicodedata.normalize("NFD", tok).strip(EDGE_PUNCT).lower()


def midline_forms(root: Path = Path("."), tick: Callable | None = None
                  ) -> dict[str, tuple[int, frozenset[str]]]:
    """Every form ground truth sets **away from a line end**, and where.

    `form → (occurrences, up to two of the refs setting it)`. The value of a
    mid-line token is that the compositor's measure does not account for its
    spelling: a hyphen there is the word's own, and its absence is the word's
    own too. That makes this corpus the second witness the line-end case has
    never had — one that knows `seal-skin` (81 mid-line) from `sometimes` (630),
    which no dictionary of modern English can do for a book of 1904.

    **A token carrying a cut of its own is not a witness and is excluded**, which
    is the whole of the care this needs. Otherwise a page that broke `Chuk-chee`
    would attest `Chuk-chee`, and the index would confirm every break in it.

    **`gt/ocr/` only.** Not a rank argument — English prose spelling is not what
    the firewall governs — but a measurement: adding `mz/ocr/`'s 717 pages moved
    not one verdict of 1350, because the recognizer's pages are the keyed pages.
    A witness that changes nothing is not worth the rank question it raises.

    Only two refs are kept per form. The one question asked of them is whether a
    form is attested on some page *other* than the one being resolved — the
    same-file hazard, in the shape it takes here — and two answers that.
    """
    from .lines import page_lines

    key = str(root.resolve())
    if key in _MIDLINE:
        return _MIDLINE[key]
    idx: dict[str, tuple[int, frozenset[str]]] = {}
    for ref in ptrack(_restored_refs(root), tick):
        p = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        texts, cuts = joined_words(page_lines(p, root, ref=ref))
        for text, cut in zip(texts, cuts, strict=True):
            for m in re.finditer(r"\S+", text):
                if any(m.start() <= c < m.end() for c in cut):
                    continue
                form = _fold(m.group())
                if not form:
                    continue
                n, refs = idx.get(form, (0, frozenset()))
                idx[form] = (n + 1, refs if len(refs) > 1 else refs | {ref})
    _MIDLINE[key] = idx
    return idx


def _attested(idx: dict, form: str, ref: str) -> int:
    """Occurrences of `form` mid-line, or 0 if `ref` is the only page setting it."""
    n, refs = idx.get(form, (0, frozenset()))
    return 0 if not n or refs <= {ref} else n


#: The verdicts that close the hyphen: the generator counts by them.
CLOSED = frozenset({"joined", "lexicon", "dictionary", "ruled-closed"})


def _closed_parts(flat: str, rel: list[int]) -> list[str]:
    """What each cut closed, within whatever compound holds it.

    `flat` has the cuts closed and `rel` says where they stood in the token. The
    compound's own hyphens stay out of the question: `rein-deer-hunts` closes to the
    word `reindeer`, and `reindeer-hunts` being in no dictionary is no objection.
    """
    out = []
    for i, cut in enumerate(rel):
        at = cut - i                     # the offset in `flat`, earlier cuts gone
        start = flat.rfind("-", 0, at) + 1
        stop = flat.find("-", at)
        out.append(flat[start:stop if stop >= 0 else len(flat)])
    return out


def _closes_a_word(flat: str, rel: list[int], words) -> bool:
    """Is what each cut closed a word of the English lexicon `words`?"""
    return bool(words) and all(_fold(p) in words for p in _closed_parts(flat, rel))


def _closes_a_russian_word(flat: str, rel: list[int]) -> bool:
    """Is what each cut closed a word the Russian dictionary holds?

    **Russian prose letters only** (`russian.is_prose`): a native form carries a
    stress mark or a native letter and never reaches the dictionary. A part the
    old spelling hyphenates («тотъ-же») is two known words and no joined one, so
    the hyphen stays: `russian.lemma` is asked of the joined part alone. **A
    capital inside the closed part is a compound's**, whatever the dictionary
    says: «Восточно-Сибирскимъ» (1-021) is two names, and pymorphy3 knows
    «восточносибирский» lower-cased.
    """
    from .russian import is_prose, lemma
    parts = _closed_parts(flat, rel)
    return bool(parts) and all(is_prose(p) and p[1:] == p[1:].lower() and lemma(p)[1]
                               for p in parts)


def resolve_break_hyphens(text: str, cuts: list[int], ref: str, idx: dict,
                          words: set[str] | frozenset[str] = frozenset(),
                          *, rules: Rules, ruled: dict[str, bool] | None = None
                          ) -> tuple[str, list[dict]]:
    """Drop the compositor's hyphens the corpus itself can account for.

    `text` and `cuts` are one `joined_words` line; `idx` is `midline_forms`.
    Returns the text to set and one verdict per cut token: `token`, `resolved`,
    `verdict`, and the two counts that decided it.

    **`words`, the English lexicon, decides only where the corpus is silent.** Where
    the book sets neither spelling away from a line end there is no witness for its
    usage to overrule, and `com-plexion` was left in the middle of a sentence for a
    question nobody needed to answer. The closed form must be a word, so
    `Reindeer-Koryak` stays open. Against any corpus witness the lexicon has no
    say, which is what `seal-skin` needs: `docs/decisions.md`.

    **The rule is a comparison of witnesses, not a reading.** A joined token is
    offered to the corpus twice — as it stands, and with the cut closed — and the
    spelling ground truth sets mid-line, on some other page, wins. Where the
    corpus sets one and not the other there is nothing left to judge; where it
    sets both (`spring-time` 6, `springtime` 6) or neither, the hyphen stays and
    the generator asks. That is 87% decided and 13% asked, against a rule that
    asked all of it.

    **A token bearing an inventory glyph is refused outright**, before any count
    is consulted. Inside the notation U+002D is a licensed sort (keying_spec.md
    §1) and a line-end hyphen in a form is an anomaly to reproduce and comment,
    not to close; and closing one would edit an inventory character on the
    strength of a frequency table, which is what the firewall exists to forbid.
    `bears_inventory` is the test because it is the project's one definition of
    a token carrying the notation, U+0308 and the rest of the marks included.

    The `kept` verdict writes nothing — the hyphen was already there. It is
    reported because "the corpus says this hyphen is real" and "nobody looked"
    are different states, and a count is the difference.

    **`ruled` is the editor's answer where the counts have none**
    (`rulings.hyphens`, `rulings/hyphens.md`): `{folded token: close?}`, consulted
    before the Tier-1 refusal and the counts, giving `ruled-closed` or
    `ruled-kept`. The refusal is of a rule's say over the notation, not a
    human's, so a ruled native compound is the one Tier-1 token it reaches.
    Every caller passes it — the page, the caption and the page-turn join — so
    one word is decided one way wherever it breaks.
    """
    if not cuts:
        return text, []
    held = set(cuts)
    pieces, verdicts, pos = [], [], 0
    for m in re.finditer(r"\S+", text):
        rel = sorted(c - m.start() for c in held if m.start() <= c < m.end())
        if not rel:
            continue
        tok = m.group()
        flat = "".join(c for i, c in enumerate(tok) if i not in set(rel))
        if ruled and (r := ruled.get(_fold(tok))) is not None:
            # The editor's ruling, ahead of the counts: `rulings/hyphens.md`
            # answers a word the corpus could not, so it outranks a rule that
            # would otherwise ask. **Ahead of the Tier-1 refusal too**, which
            # refuses a *rule*: a frequency table may not decide a hyphen inside
            # the notation, and a human may (`Karaˊtko-vaˊɪrg̣ɪn`, 2-117, the
            # editor 2026-12-24: vaˊɪrg̣ɪn is a word, so the hyphen is its own).
            verdict, joined, hyph = ("ruled-closed" if r else "ruled-kept"), 0, 0
        elif bears_inventory(tok, rules):
            verdict, joined, hyph = "tier1", 0, 0
        else:
            joined = _attested(idx, _fold(flat), ref)
            hyph = _attested(idx, _fold(tok), ref)
            verdict = ("joined" if joined and not hyph else
                       "kept" if hyph and not joined else
                       "lexicon" if not joined and _closes_a_word(flat, rel, words)
                       else "dictionary" if not joined and not hyph
                       and _closes_a_russian_word(flat, rel)
                       else "open")
        verdicts.append({"token": tok, "resolved": flat, "verdict": verdict,
                         "joined": joined, "hyphenated": hyph})
        if verdict in CLOSED:
            pieces.append(text[pos:m.start()])
            pieces.append(flat)
            pos = m.end()
    pieces.append(text[pos:])
    return "".join(pieces), verdicts


# Detectors that already establish a token is not English. For these, a
# lexicon miss is a tautology and adds only bulk. Typographic flags
# (word_medial_caps) say nothing about the language and must not suppress it.
#
# `dot_above_g` is deliberately NOT here, though it was. It is a *trap* detector:
# the inventory glyph is g+U+0323 (dot below, an INVENTORY_CHARS member), and
# g+U+0307 is the lookalike. So a hit means the keying is wrong, not that the token
# is foreign — the opposite of what earns suppression. Leaving it in let a keying
# error silence a lexicon miss, which is exactly the mask the docstring warns of.
NON_ENGLISH_HITS = {"inventory_glyph", "apostrophe_adjacency"}

_WORDS: dict[tuple, set[str]] = {}


def _base_lexicon(root: Path = Path(".")) -> set[str]:
    """System dictionary plus `config/lexicon_extra.txt`, without the entity store.

    Named apart from `_lexicon` because `suggest_lexicon` needs both: the
    difference between the two is exactly what the entity store suppressed, and
    a suppression nobody can see is the thing this whole arrangement is supposed
    not to have.
    """
    words: set[str] = set()
    for cand in (Path("/usr/share/dict/american-english"),
                 Path("/usr/share/dict/words"),
                 root / "config" / "english_lexicon.txt"):
        if cand.exists():
            words = {w.strip().lower()
                     for w in cand.read_text(encoding="utf-8").splitlines()}
            break
    return words | load_extra_lexicon(root)


def entity_forms(root: Path = Path("."), store: dict | None = None) -> set[str]:
    """Every component of every entity canonical and alias form, lowercased.

    Split the way `lexicon_miss` splits, on whitespace *and* on the internal
    hyphen and apostrophe, because that is the shape the question is asked in:
    `Sredne-Kolymsk` reaches `_unknown_word` as two components, and an entry
    contributing only the joined string would leave both of them missing.

    **Status is not consulted.** `auto_forms` demands `ratified` because a
    machine link into committed TEI is at stake; this writes nothing and only
    removes a triage flag from a report, so the higher bar would be the reason
    cargo-culted without the stake. What makes it safe is the other half —
    re-derived from the store on every load, so deleting an entry starts the
    token missing again on the same run.
    """
    from .entities import load

    out: set[str] = set()
    for rec in (store if store is not None else load(root)).values():
        for form in [rec["canonical"], *(t["form"] for t in rec["aliases"])]:
            for part in re.split(r"[\s\-'’]+", form):
                if part:
                    out.add(part.lower())
    return out


def _entities_stamp(root: Path) -> tuple:
    """Cheap identity for the entity store, for `_lexicon`'s cache key.

    `config/lexicon_extra.txt` only ever changed between processes, so a cache
    keyed on the root alone was safe. `edition/entities/` changes *inside* one:
    `edition_ui._guarded` writes it on a browser click. Stat rather than
    contents because this is recomputed once per page of a corpus sweep and a
    content hash over the store would be ~100 reads each time; the write path
    that matters here goes through `_guarded`, which rewrites whole files.
    """
    from .entities import ent_dir

    d = ent_dir(root)
    if not d.is_dir():
        return ()
    return tuple(sorted(
        (str(p.relative_to(d)), st.st_mtime_ns, st.st_size)
        for p in d.glob("*/*.md") if (st := p.stat())))


def _lexicon(root: Path = Path("."), store: dict | None = None) -> set[str]:
    """System dictionary, the project's additions, and the entity store's names.

    `config/lexicon_extra.txt` holds what a general English dictionary cannot be
    expected to carry — Latin binomials, Bogoras's recurring coinages, the
    abbreviations his running heads repeat. Among the detectors it suppresses
    `lexicon_miss` and nothing else: the inventory, apostrophe, dot-above-g and
    smart-quote detectors never consult it. A whitelist able to blind a Tier-1
    detector would be a hole in the firewall, so it is denied the opportunity
    structurally rather than by discipline. `resolve_break_hyphens` reads it too,
    and refuses a token bearing the notation before it does.

    **The entity store is the second source, and the proper nouns moved there.**
    They used to be listed in both places — 20 of the whitelist's terms were
    already an entity's canonical or alias — which is one fact in two
    hand-maintained files, each able to go stale against the other. Now a name
    is filed once, as an entry that says which page first attested it, and this
    reads it back out.

    Stronger than either, and worth stating because it is what actually holds
    the line: `lexicon_miss` only ever tests ASCII components of length > 3, so
    a Tier-1 form in *either* source is inert here — it could not have been a
    lexicon miss in the first place. That is what lets an entity carry a native
    alias as an alias without the alias table becoming a way to blind the one
    detector that can catch an unmarked romanized form.
    """
    key = (str(root.resolve()), _entities_stamp(root))
    if key not in _WORDS:
        _WORDS[key] = _base_lexicon(root) | entity_forms(root, store)
    return _WORDS[key]


def load_extra_lexicon(root: Path = Path(".")) -> set[str]:
    """`config/lexicon_extra.txt` — one term per line, `#` comments, blanks ok."""
    p = root / "config" / "lexicon_extra.txt"
    if not p.exists():
        return set()
    out = set()
    for line in p.read_text(encoding="utf-8").splitlines():
        term = line.split("#", 1)[0].strip().lower()
        if term:
            out.add(term)
    return out


def lexicon_miss(tok: str, lex: set[str], admit_foreign: bool = False,
                 rules: Rules | None = None) -> bool:
    """Is `tok` a word no English lexicon knows?

    Edge punctuation is stripped, then the core is split on internal hyphens
    and apostrophes and each component checked separately — otherwise
    "sea-mammals," normalises to "seamammals" and misses on a compound both
    halves of which are ordinary English. A token counts as a miss if any
    component does.

    **A hyphenated token is then given its second reading**, and only a token
    that misses under both counts. `join_broken_words` rejoins a word the
    compositor broke across a line end and keeps the hyphen, because the hyphen
    it broke on and a hyphen the word owns are the same character on the page; so
    `Chuk-chee` arrives here with two components no dictionary knows and one
    concatenation it does. Testing both is how that ambiguity is read rather than
    decided — nothing edits the token, and a compound the book really owns
    (`sea-mammals`) was already answered by the component pass. Only a token that
    fails both readings is reported.

    **`admit_foreign=True` is `suggest_lexicon --common`'s and nothing else's.**
    As a *detector* this stays ASCII-only — see `_unknown_word` — but that floor
    answers two questions at once and only one is the detector's. "An English
    dictionary cannot judge this token" is true of `Œstrus` and is a reason to
    decline; "this is not a word" is false of it, and the second is what the
    entity worklist asks. The shared floor hid `Salmonidæ`, `Coregonidæ`,
    `Œstrus`, `Œdemagena` and `chamæmorus` from every worklist this report has
    produced — five taxa, because a Latin binomial is where this book keeps its
    ligatures, and `Coregonidæ` is printed once, at 1-188, naming a fish family
    nobody had read.

    **The axis is not ASCII, and getting that wrong floods the report.** Dropping
    `isascii` outright took `forms` from 9,367 to 9,860: some five hundred of
    those are Tier-1 romanizations — `Pehiˊttin`, `Uñiˊin` — which are not
    English word forms and are what the floor was really keeping out. So what
    widens is *a word carrying no inventory mark*, `_unmarked_word` below.

    Measured against one corpus with one call, both settings (the only valid
    comparison — ground truth grows under you otherwise): **+80 forms, +31
    rows, and no ASCII row moves at all.** Eight are the ligatures — `larvæ`,
    `vitæ`, `diarrhœa`, `Grønland`, `mediæval`, `spatulæ`, `tædium`,
    `vertebræ` — and the five taxa that prompted this are absent from the
    delta only because `edition/entities/` now suppresses them, which is the report
    working. The other 23 are **Russian**, and wanted: `нерпа`, `ларга`,
    `лахтакъ` are 1-151's seal glosses, standing beside the `акипка` that
    `taxon:phoca-ochotensis-macrodens` already carries as an alias, and
    `Вахня`, `быкъ`, `рыба` are the fish footnotes' Russian on 1-191/1-192.
    Cyrillic is admitted on purpose: this list feeds the entity and lexicon
    stores, both of which hold Russian, and the one thing it must not admit is
    the corpus's own romanizations.
    """
    core = tok.strip(EDGE_PUNCT)
    if not core:
        return False
    parts = [p for p in re.split(r"[-'\u2019]", core) if p]
    if not parts:
        return False
    if not any(_unknown_word(p, lex, admit_foreign, rules) for p in parts):
        return False
    return not (len(parts) > 1 and "".join(parts).lower() in lex)


def _unmarked_word(p: str, rules: Rules) -> bool:
    """A word carrying no Tier-1 mark: `Œstrus`, `Salmonidæ`, `Grønland`, `нерпа`.

    The widened shape floor, and **it is defined by what it refuses, not by a
    script it admits** — any component carrying an `INVENTORY_CHARS` member
    under NFD. That is every romanization in the corpus, and it is the whole of
    the rule: Cyrillic passes, and should, because the stores this list feeds
    hold Russian. Naming a script instead would have been a second, narrower
    claim that the refusal already covers, and it would have had to be widened
    again the first time the book set a Greek word.

    `Nordenskiöld` is refused too, its diaeresis being an inventory glyph. That
    is a known and accepted false positive of the inventory rule (CLAUDE.md: "an
    inventory mark fires on ordinary German too"), and inheriting it here is
    right rather than unfortunate: a token an inventory mark fires on is already
    the transcription detector's to raise, and this list is for what nothing
    else can see.

    NFD because the corpus is NFD and a precomposed `ö` would otherwise carry no
    combining character to find. `normalize` is cheap next to the dictionary
    lookup this stands in front of.
    """
    return not any(c in rules.inventory
                   for c in unicodedata.normalize("NFD", p))


def _unknown_word(p: str, lex: set[str], admit_foreign: bool = False,
                  rules: Rules | None = None) -> bool:
    """One component against the lexicon. Short and non-alphabetic components
    are never a miss, and by default non-ASCII ones are not either — as a
    detector this tests English and nothing else, which is also why a Tier-1
    form in `config/lexicon_extra.txt` is inert.

    That ASCII half is the only part a caller may widen, and `lexicon_miss`'s
    docstring says who may and why. Nothing else about the shape moves: still
    alphabetic, still longer than three characters, still split by the caller on
    the internal hyphen and apostrophe — so the two floors differ on exactly one
    axis and a row appearing under one and not the other is attributable to it.
    """
    if not (len(p) > 3 and p.isalpha() and p.lower() not in lex):
        return False
    if p.isascii() or not admit_foreign:
        return p.isascii()
    if rules is None:
        raise TypeError("admit_foreign asks what the inventory is: pass the text's rules")
    return _unmarked_word(p, rules)


# U+2019 in the position an English possessive puts it: before a final `s`, or
# before a hyphen inside a compound (`Raven’s-Beak`). A trailing one never
# reaches here — `EDGE_PUNCT` cuts it at the tokenizer — so `farmers’` is
# already outside this question.
_GENITIVE = re.compile("’s?(?=$|[-‐])")


def english_genitive(tok: str, lex: set[str]) -> bool:
    """Is every U+2019 in this token an English possessive on a word English knows?

    `apostrophe_adjacency` fires on U+2019 because the corpus keys the stress
    mark as U+02CA and a curly apostrophe in its place is a real and invisible
    defect. But the book also sets ordinary English possessives with a curly
    apostrophe, correctly, and after ratified Tier-1 forms stopped being flagged
    those became **every surviving hit on the ground-truth corpus** — 31 of 31,
    `wife’s` through `Krause’s`. A detector whose whole output is correct English
    buries the hits it exists for.

    **Position alone will not do it**, and the counter-example is the point:
    `keˊlet` mis-keyed as `ke’let` puts a curly apostrophe between two lowercase
    ASCII letters, which is exactly where a possessive sits. So the shape is
    necessary and not sufficient, and the stem must be **positively known** —
    `p.lower() in lex`, not `not _unknown_word(p)`, which passes anything under
    four characters and would have cleared `ke’let` and `kun’s` alike.

    Fails closed: no lexicon, no suppression. What it cannot clear is a
    possessive on a proper noun no dictionary carries (`Orion’s`), which stays
    flagged and is the honest answer — the alternative is guessing that a
    capitalised unknown before `’s` is English, and the corpus is full of
    capitalised unknowns that are not.
    """
    if not lex or "’" not in tok:
        return False
    if len(_GENITIVE.findall(tok)) != tok.count("’"):
        return False
    parts = [p for p in tok.split("’", 1)[0].split("-") if p]
    return bool(parts) and all(
        p.isascii() and p.isalpha() and p.lower() in lex for p in parts)


def apostrophe_flags(text: str, rules: Rules) -> list[dict]:
    """Every straight U+0027 in `text`, always flagged — nothing invisible.

    An earlier version of this function only fired on a token that already
    carried some other `INVENTORY_CHARS` member, on the theory that an
    apostrophe alone can't tell Tier-1 from an English contraction
    ("don't"). That reasoning smuggled in a false premise: keying_spec.md §1
    says English prose reproduces the book's curly quotes *including the
    apostrophe* ("cliff's end," "don't"), exactly the rule already enforced
    for the double-quote pair (normalize.py's `_quote_hits`,
    `STRAIGHT_QUOTE_TRAP`) — so a straight apostrophe in an English token is
    not an ambiguous case being conservatively skipped, it is a confirmed
    defect being silently missed. A corpus-wide check turned up zero
    legitimate apostrophes anywhere in restored ground truth, Tier-1 *or*
    English — every one found was either a mistyped Tier-1 stress mark or a
    straight apostrophe on an English possessive that should have been
    curly (`land's end`, `cliff's end` ×2, `man's`/`woman's name` — none of
    which the scoped version could see, since none of those tokens carried
    any other mark).

    Two kinds: 'english' — no other `INVENTORY_CHARS` member in the token,
    so nothing marks it Tier-1, and the print-reproduction rule for English
    applies. Otherwise 'unlicensed', from `apostrophe_licensing`: inside a
    Tier-1 token the codepoint has no licensed position at all (§2.1), so the
    mark is a mistyped stress U+02CA.

    A third, 'prose', where the text's rules switch `apostrophe_unlicensed` off:
    its book prints the apostrophe (the 1900 *Materials* sets `’` between a native
    stem and a Russian ending), so every straight one is a slip for that, Tier-1
    token or not, and is said so without claiming a stress mark.
    """
    out = []
    jesup = rules.on("apostrophe_unlicensed")
    for m in TOKEN.finditer(text):
        tok = m.group()
        if "'" not in tok:
            continue
        if not jesup:
            out.append({"token": tok, "kind": "prose"})
            continue
        if not any(c in rules.inventory for c in tok):
            out.append({"token": tok, "kind": "english"})
            continue
        for hit in apostrophe_licensing(tok):
            out.append({"token": tok, **hit})
    return out


def _suffix_mark_drop(core: str) -> str | None:
    """`core` (already NFD, edge-punctuation stripped) against every
    `SUFFIX_MARK_DROPS` entry. Returns the expected marked form on a hit,
    `None` otherwise.

    Checks each token ending in one of a table entry's suffix continuations,
    immediately preceded by the bare base letter (not base+mark) — under
    NFD, a genuinely marked instance has the combining mark sitting between
    base and continuation, so the character immediately before the
    continuation is the mark, not the base, and this naturally skips it
    without a separate "already marked" branch. Longest continuation wins
    per entry, so `-ɪn` is not double-reported as also matching the bare
    `-ɪ` shape.
    """
    for mark, base, continuations in SUFFIX_MARK_DROPS:
        for cont in sorted(continuations, key=len, reverse=True):
            if not core.endswith(cont):
                continue
            i = len(core) - len(cont)
            if i >= 1 and core[i - 1] == base:
                return f"{base}{mark}{cont}"
            break
    return None


def suffix_mark_flags(text: str, rules: Rules) -> list[dict]:
    """Every token matching a `SUFFIX_MARK_DROPS` entry, unmarked.

    NFD-normalized first, so the mark and its base are adjacent codepoints
    rather than a precomposed form. Report-only, like every detector in this
    module — a hit names a shape keying_spec.md §5.1 calls dot-prone
    corpus-wide, not a certain error; shape still decides, on the raster,
    not this table.
    """
    nfd = unicodedata.normalize("NFD", text)
    out = []
    if not rules.on("suffix_mark_drop"):
        return out
    for m in TOKEN.finditer(nfd):
        tok = m.group()
        expected = _suffix_mark_drop(tok.strip(EDGE_PUNCT))
        if expected:
            out.append({"token": tok, "expected": expected})
    return out


# Footnote markers. The book sets them as raised digits, and keying_spec's
# working rule (`rebuild-groundtruth`'s SKILL.md, from `2-244` line 1) is the
# actual Unicode superscript, never the plain ASCII digit. A plain digit is the
# nastiest shape of error this project has: it is the *right number*, so it
# reads as correct, and no lookalike grep, lexicon check or mark licence
# touches it. Only counting finds it.
SUPERSCRIPT_DIGITS = {"¹": 1, "²": 2, "³": 3,
                      "⁴": 4, "⁵": 5, "⁶": 6,
                      "⁷": 7, "⁸": 8, "⁹": 9}
# A line opening with a bare digit then a space: the shape of a footnote whose
# marker was keyed ASCII. Measured over the 20 restored pages: 9 lines match,
# 8 are exactly this defect and 1 is a wrapped body line that happens to begin
# with a numeral (`1-053`, "2 houses)."). Numbered lists do NOT collide — the
# book sets those as digit + PERIOD (27 in the same corpus, e.g. "2. Cacanlorgin"),
# which this deliberately does not match. Report-only, like everything here.
ASCII_FOOTNOTE_OPENER = re.compile(r"^([1-9])\s+(?=\S)")
# The 1900 *Materials*' note opener: a full-size digit and paren, `1) В. Г. …`,
# against a raised reference `¹)` in the text (the editor, 2026-11-16). Two glyphs
# on the page, so two in the keying, and only the text whose rules turn on
# `footnote_paren_opener` counts it as a marker.
PAREN_FOOTNOTE_OPENER = re.compile(r"^([1-9])\)\s")
# A figure citation's sub-part locant: `(Fig. 17, f¹)`, a raised numeral picking
# out one labelled detail of a plate. Typographically identical to a footnote
# marker and not one — it anchors nothing, so it is printed once and can only
# ever read as an unpaired marker.
#
# The shape is taken from `gt/ocr/`, which attests four and no counter-example:
# `Fig. 17, f¹)`, `Fig. 155, a¹)`, `Fig. 155, b, d¹)`, `Fig. 155, c¹)`. A **lone
# letter** carries the superscript and a close-paren follows, and both conjuncts
# are load-bearing: the same store holds `Ciˊṛluk⁶),` (a real marker, on a
# multi-letter word) and `Nelson ¹)`, `Kiˊhi ¹)`, `[albino] ¹)` (real markers
# before a paren, spaced off the word). Either half alone would swallow one of
# those.
#
# Deliberately **not** keyed on `Fig.` appearing in the line: `155, a¹),` is a
# citation wrapped across a line break, and the reader keying that line can see
# the locant but not the word that governs it.
FIGURE_LOCANT = re.compile(r"(?<![^\s(])[a-z]([¹²³⁴⁵⁶⁷⁸⁹])\)")


def footnote_report(texts: list[str], paren_opener: bool = False) -> dict:
    """Page-level footnote-marker consistency. Counting, never judgement.

    A page's footnote markers are printed twice — once at the reference in the
    body, once opening the note at the foot — and numbering restarts on every
    page (confirmed across all 20 restored pages: each begins again at 1). So
    two mechanical invariants hold with no reading required:

      * the marker values present form a continuous run 1..N, no gaps;
      * each value occurs at least twice.

    Both are *report-only* and both have legitimate exceptions at a page seam,
    where a note's reference and its text can fall on different pages — hence
    `harness proposal check`'s contract of "passes unexplained if clean,
    otherwise wants an explanation" rather than a refusal.

    `ascii_openers` catches the **half-open pairing**: a page that keyed one
    marker as a superscript and another as a plain digit. That is why a bare-digit
    line only counts once a superscript has already appeared earlier in reading
    order — the superscript is what proves this page's own convention, and against
    it a bare digit is an inconsistency rather than a guess. `2-034` is the case:
    body reference `dances.¹`, opener `1 See Chapter XIV.`

    **Without that condition the rule fires on ordinary prose.** `1-053` wraps
    "…Nordquist, / 2 houses)." onto its own line, which is a body continuation
    beginning with a numeral and no kind of footnote — and the page prints no
    footnote 2 at all. A permanent known-false hit is exactly the noise that
    buries real signal, so the condition is not a softening of the check.

    Deliberately **not** keyed on position. "Openers sit at the foot of the page"
    is false often enough to be useless here: some pages are half footnotes, and
    the scan is not consistent enough to support that kind of geometric judgement.

    Known limit, stated because it is not obvious: a page that keys *every* marker
    as ASCII has no superscript to trip the condition, no gaps and no singletons,
    and so passes clean. That was the state of `1-073` and `1-151` before repair —
    and is what a freshly recognized page looks like, since CATMuS emits plain
    digits. Catching that case needs a witness this function does not have.

    A **figure sub-part locant** (`FIGURE_LOCANT`) is dropped before any of this
    runs, and returned in `figure_locants` so the exclusion is visible. It is a
    raised numeral that anchors nothing, so it is printed once and fails the
    pairing invariant by construction — and a reader cannot satisfy a gate by
    keying it right. Two batches proved that the hard way: `1-137` keyed `a¹`
    down to a plain `a1` to get past the check and put a character in the store
    the page does not set, which is the one outcome this whole module exists to
    prevent. The pairing invariants stay a gate for everything else.

    `paren_opener` is for a text whose notes open with a full-size `1)` under a
    raised `¹)` reference (`PAREN_FOOTNOTE_OPENER`). Such a line counts as marker
    1, on the same condition as `ascii_openers`: only after a superscript earlier
    on the page, since the book also sets numbered lists as `1) …`, and a list
    item wrapped to the head of a line is not a note.

    `texts` must be in **reading order**; "earlier" is meaningless otherwise.

    Returns counts and offenders; the caller decides what is an issue.
    """
    # A figure locant is not a marker of anything countable, so it leaves before
    # the counting rather than being forgiven after it: it must not add a count,
    # must not fill a gap, and must not establish the page's superscript
    # convention for `ascii_openers` below.
    #
    # It is *returned* rather than merely dropped. An exclusion that reports
    # nothing is indistinguishable from a detector that never looked, and this
    # one takes a real superscript out of the count on the strength of a
    # neighbouring letter and a bracket — the reading that most wants a second
    # pair of eyes is exactly the one this silences.
    printed, texts = texts, [FIGURE_LOCANT.sub("", t) for t in texts]
    locants = [{"line": i, "digit": int(SUPERSCRIPT_DIGITS[m.group(1)]),
                "text": t[:60]}
               for i, t in enumerate(printed) for m in FIGURE_LOCANT.finditer(t)]

    counts: dict[int, int] = {}
    raised = False
    for text in texts:
        if paren_opener and raised and (m := PAREN_FOOTNOTE_OPENER.match(text)):
            n = int(m.group(1))
            counts[n] = counts.get(n, 0) + 1
        for ch in text:
            n = SUPERSCRIPT_DIGITS.get(ch)
            if n is not None:
                counts[n] = counts.get(n, 0) + 1
                raised = True
    gaps = sorted(set(range(1, max(counts) + 1)) - set(counts)) if counts else []
    singletons = sorted(n for n, c in counts.items() if c < 2)

    openers = []
    seen_superscript = False
    for i, t in enumerate(texts):
        if (m := ASCII_FOOTNOTE_OPENER.match(t)) and seen_superscript:
            openers.append({"line": i, "digit": int(m.group(1)),
                            "text": printed[i][:60]})
        if any(ch in SUPERSCRIPT_DIGITS for ch in t):
            seen_superscript = True
    return {"counts": {n: counts[n] for n in sorted(counts)},
            "gaps": gaps, "singletons": singletons, "ascii_openers": openers,
            "figure_locants": locants}


def detect_all(lines: list[str], root: Path = Path("."),
               indices: list[str] | None = None,
               lex: set[str] | None = None) -> dict[str, list[dict]]:
    """Token-level flags and paragraph-level balance flags, kept apart.

    Two lists rather than one because they are two different record shapes —
    `{type, index, token}` and `{type, paragraph, detail}`. Interleaved they
    would be a ragged table, which the tabular encoder cannot collapse (see
    emit.py); separated, both collapse to a header and rows.

    **A flag carries `index` — the line's ALTO identity — and no longer a `line`
    position.** It used to carry the 1-based position in `catmus_draft`, which
    was the only handle the collation pass had and which joined to nothing: the
    draft drops apparatus zones and figdesc lines, so on `1-151` its 37 entries
    sit against `ocr_lines`' 39, and draft position 6 is ALTO index 4. A pass
    told "line 6" and reaching for `harness ocr zoom --only 6` got a different
    line of the same page, silently. The skill's answer was a rule telling humans
    never to make that join, on the one number the model was given.

    `index` is what `ocr_lines`, `proposal.json`, `decision.json` and `ocr zoom
    --only` all key on, so a flag is now citable in `@facs` and resolvable
    against the raster. The position it replaced disambiguated nothing the token
    in the record did not already say.

    `indices` is positional to `lines`. Omitted — or the wrong length, which
    would misalign every flag rather than fail — `index` is `null`, never a
    guess. `suggest_lexicon` passes nothing, reading only `type` and `token`.

    `lex` overrides the dictionary. One caller passes it — `suggest_lexicon`,
    which detects against `_base_lexicon` so it can report what the entity store
    took off the list. Everything else wants the real one and omits it.
    """
    if indices is not None and len(indices) != len(lines):
        indices = None
    flags: list[dict] = []
    balance: list[dict] = []
    if lex is None:
        lex = _lexicon(root)
    rules = keying.rules(root)
    para, para_no = [], 1
    for i, line in enumerate(lines, start=1):
        idx = indices[i - 1] if indices else None
        line = unicodedata.normalize("NFD", line)
        if not line.strip():
            balance += _balance(para, para_no)
            para, para_no = [], para_no + 1
            continue
        para.append(line)
        for m in TOKEN.finditer(line):
            # The **one shared cut**, as `EDGE_PUNCT` says it is. This loop used
            # to publish the raw whitespace-delimited token and strip only where
            # a particular check needed it, so a flag came out as `"mêˊmêl),"` —
            # the printer's punctuation glommed onto a Tier-1 form in the one
            # field a reader is meant to act on. Two costs, and the second is
            # the one that mattered: `harness proposal codepoints` and a raster
            # look were being asked about characters that are not in the word,
            # and the string did not compare equal to the *same form* in
            # `tier1_terms`, which strips. That inequality is what kept the page
            # context handing a collation pass the same evidence twice.
            #
            # U+0027 survives this deliberately (see `EDGE_PUNCT`): inside a
            # form it is the mistyped-stress error the apostrophe check looks
            # for, and stripping it would hide it from every report at once.
            tok = m.group().strip(EDGE_PUNCT)
            if not tok:
                continue
            hits = []  # union semantics: a token may carry several types
            if any(c in rules.inventory for c in tok) or prose_outliers(tok, rules):
                hits.append("inventory_glyph")
            seen = set(tok) & rules.lookalikes
            # An English possessive is the one lookalike with an innocent
            # explanation the token itself can supply, and only when U+2019 is
            # the *only* lookalike present: another one in the same token means
            # the form is not ordinary English whatever the apostrophe is doing.
            if seen and not (seen == {"’"} and english_genitive(tok, lex)):
                hits.append("apostrophe_adjacency")
            # The four switches are one notation's facts (`keying.DETECTORS`); a
            # text whose book prints none of them deletes them in its rules.
            if rules.on("dot_above_g") and DOT_ABOVE_G.search(tok):
                hits.append("dot_above_g")
            if rules.on("suffix_mark_drop") and _suffix_mark_drop(tok):
                hits.append("suffix_mark_drop")
            if rules.on("word_medial_caps") and (rules.medial_caps.search(tok) or (
                    "inventory_glyph" in hits and rules.hyphen_medial_caps.search(tok))):
                hits.append("word_medial_caps")
            if (rules.on("apostrophe_unlicensed") and "'" in tok
                    and "inventory_glyph" in hits):
                hits.append("apostrophe_unlicensed")
            for h in hits:
                flags.append({"type": h, "index": idx, "token": tok})
            # Union semantics, as the module docstring says: only a detector
            # that has already established the token is not English earns the
            # right to suppress the lexicon check.
            if lex and not (set(hits) & NON_ENGLISH_HITS) and lexicon_miss(tok, lex):
                flags.append({"type": "lexicon_miss", "index": idx, "token": tok})
    balance += _balance(para, para_no)
    return {"tokens": flags, "balance": balance}


# How much of the common cut to print back. The cut itself is a thousand rows of
# `which`, `their`, `reindeer` — noise at a terminal every run — but a stoplist
# nobody can see is the defect `_lexicon`'s docstring names about whitelists, and
# the part a human actually has to judge is the *boundary*: the least frequent
# words N happened to swallow. Twenty of them says whether N was chosen well and
# costs a screenful, so the tail is printed and the head is a count.
_BOUNDARY = 20


def suggest_lexicon(root: Path = Path("."), common: int | None = None,
                    tick: Callable | None = None) -> dict:
    """Frequency-ranked `lexicon_miss` tokens across every hand-keyed page.

    Terms get approved in bulk from a real count, rather than one page at a time
    as they happen to surface. Tokens already accounted for do not appear, so
    the list shortens as it is worked through.

    Judgement about what belongs where stays with the human: this only says what
    is frequent, not what is English, and not which store a name belongs in.

    **Two lists, because there are now two sources.** Detection runs against
    `_base_lexicon` — the dictionary and `config/lexicon_extra.txt` — and each hit
    is then tested against the full lexicon, so a token the *entity store*
    accounts for comes back under `suppressed` instead of vanishing. A whitelist
    that silently absorbed names would be the same defect as a whitelist nobody
    can audit: the moved proper nouns are still visible, and so is any Tier-1
    form that reaches an alias table and turns out to be ASCII enough to
    matter.

    **`gt/ocr/` by name, not the `ocr/` view.** This used to walk the view, which
    was an alias for the ground truth and nothing else; since `ocr predict` it also
    resolves into `mz/ocr/`, and every recognizer error there is a token no
    dictionary carries — i.e. a `lexicon_miss`. Walking the view would fill this
    list with CATMuS's misreadings and invite them into a **committed, human-edited
    file** that suppresses the very detector meant to catch them. The same rule as
    `normalize`'s scope and `zones check --store mz`: a machine store is measured,
    never allowed to decide.

    **`common=N` swaps the dictionary out for the corpus's own N commonest
    words**, and asks the other question. The dictionary is a *floor* here in the
    sense CLAUDE.md means: it accounts for every token that is ordinary English,
    which includes every proper noun English happens to spell the same way as a
    word — `Wolf`, `Frost`, `Bering`, a headman called `Ten`. Those are exactly
    the entity candidates this report exists to surface and exactly the ones it
    cannot see, because a name is invisible to a detector that only asks whether
    a dictionary carries the string. So the flag drops the dictionary and
    `lexicon_extra.txt` entirely and reports **everything the corpus prints**,
    less the N most frequent forms and less what the entity store already
    accounts for. What is left is a worklist rather than a finding: most of it
    will be ordinary English, and the human is reading for the proper nouns.

    Three things about the cut, each because the alternative is a silent one:

    - **N is a request and the cut lands on a frequency boundary.** Splitting a
      tie by sort order would put one word of a pair inside the stoplist and its
      equally frequent neighbour outside, on nothing but alphabet. So every form
      as frequent as the Nth is cut, and `cut` reports how many that was.
    - **Ranking is over reportable tokens only.** `the`, `of`, `and` are three
      characters and never reach this report at all — ranking over raw tokens
      would spend most of N on words that were already invisible, and N would
      not mean what a caller thinks it means.
    - **The cut folds case, the rows do not.** `The` at a sentence head and
      `the` are one word for the purpose of a stoplist; `Frost` and `frost` are
      two different findings, one of which may be a person.

    **Two things the flag has to fold, because dropping the dictionary exposes
    them.** Both were invisible while the dictionary did the filtering, and both
    made one name read as two findings or as a hundred.

    - **A possessive is not a form.** `EDGE_PUNCT` cannot reach the apostrophe in
      `Orion’s` — the token ends in `s`, so the strip stops before it — and a
      name the book mostly sets possessively then ranks twice. `_POSSESSIVE`
      folds it, so the count and the `first_seen` are the name's own.
    - **A capital at a sentence head is the printer's, not the author's.** This
      was the largest single noise class in the report: `Nevertheless`,
      `Nowadays`, `Regarding`, `Meanwhile`, `Owing`, `Judging`. Every row now
      carries `initial`, how many of its occurrences opened a sentence, and a
      row seen **more than once**, whose occurrences are **all** initial, and
      whose form the dictionary carries, moves to `sentence_heads`.

    **The conjunction is the whole safety of it.** Each test alone is wrong in
    the direction that loses a name silently. On position alone, a toponym that
    happens never to fall mid-sentence disappears. On the dictionary alone, so
    does `Wolf`, `Frost`, `Bering` — precisely what this flag exists not to do —
    and `base` is a word list rather than a test for ordinary English anyway:
    it carries `allen`, `ross`, `parry`, `peters`. And without the repetition
    floor the other two are not evidence at all: "every occurrence opens a
    sentence" is a coin that came up heads once, and the first cut without it
    held back `Birch`, `Goose`, `Ross`, `Peters`, `Rudolf`, `Walruses`,
    `Ptarmigans` and `Hildebrand`, each seen exactly once.

    The floor costs most of the filter's reach — 152 of 169 were singletons —
    and is still right, because what survives it is what *ranks*, and because
    `initial` is on every row: a reader who wants to skim the singletons can,
    on evidence the report shows them rather than on a rule applied behind
    their back.

    **And nothing is dropped, only named.** `sentence_heads` is a list beside the
    others, on `suppressed`'s argument: a filter nobody can see is a filter
    nobody can correct.

    The report gains a `scope` row and the boundary window; `tokens` and
    `suppressed` keep their meaning, with the entity store as the only suppressor.
    """
    rules = keying.rules(root)
    from .lines import page_lines
    from .paths import all_refs
    from .refs import _draft_text

    base, full = _base_lexicon(root), _lexicon(root)
    counts: dict[str, int] = {}
    folded: dict[str, int] = {}
    spelt: dict[str, dict[str, int]] = {}
    dictionary: set[str] = set()
    where: dict[str, str] = {}
    initial: dict[str, int] = {}
    for ref in ptrack(all_refs(root, "gt/ocr"), tick):
        ocr = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        if not ocr.exists():
            continue
        # `page_lines` rather than `context._lines_from_alto`, and the join here
        # rather than inside that reader. Both are deliberate: it produces
        # `catmus_draft`, the text handed to the collation pass, which must keep
        # reproducing the page line for line — the model reads the raster beside
        # it — and it drops the geometry the column guard needs. Same reading
        # order either way, `_lines_from_alto` being a projection of this call.
        lines = [t for t in join_broken_words(page_lines(ocr, root, ref=ref))
                 if t.strip()]
        draft = _draft_text(lines)
        if common is None:
            for f in detect_all(draft.split("\n"), root, lex=base)["tokens"]:
                if f["type"] != "lexicon_miss":
                    continue
                # No second strip: `detect_all` publishes the token already cut,
                # so repeating `EDGE_PUNCT` here would be the "second strip
                # downstream" that constant's own comment records as the thing
                # to stop doing.
                tok = f["token"]
                counts[tok] = counts.get(tok, 0) + 1
                where.setdefault(tok, ref)
            continue
        for m in TOKEN.finditer(draft):
            # The one strip, here, because nothing upstream did it in this
            # branch — `detect_all` is not in the loop and there is no already
            # cut token to re-cut.
            #
            # **The possessive fold is this branch's alone and must stay here.**
            # `detect_all`'s tokenizer is thirty lines up and looks like the
            # place for it; it is not. U+0027 survives that strip deliberately
            # so the apostrophe check can see it inside a form, and folding a
            # trailing `'s` there would hide that error from every flag. The
            # question this branch asks is about English word forms, and only
            # here is that the question.
            tok = _POSSESSIVE.sub("", m.group().strip(EDGE_PUNCT))
            # The dictionary arm's shape floor, asked with an empty lexicon so
            # that only the shape is left, and **with its ASCII half dropped**:
            # an alphabetic component longer than three characters, split on the
            # internal hyphen and apostrophe exactly as `lexicon_miss` splits.
            # Reusing the function is what keeps the two arms comparable.
            #
            # **The ASCII half is the one thing this arm may not inherit, and
            # inheriting it was a defect.** In the detector it says "an English
            # dictionary cannot judge this token", which is a reason to decline;
            # here it silently said "this is not a word". A ligature is where
            # that bites, because a Latin binomial is where this book keeps its
            # ligatures — the shared floor hid `Salmonidæ`, `Coregonidæ`,
            # `Œstrus`, `Œdemagena` and `chamæmorus` from every worklist this
            # report has ever produced, and `Coregonidæ` is printed once, at
            # 1-188, where it names a fish family the store did not hold.
            # Nothing else about the floor moves, so the two arms still differ
            # on one axis and a new row can be attributed to it.
            if not lexicon_miss(tok, frozenset(), admit_foreign=True, rules=rules):
                continue
            # **One word, not one per case.** A Russian word is counted under its
            # lemma (`russian.lemma`), so the stoplist cuts «бѣжали», «бѣжалъ» and
            # «бѣжать» together and a name's every case ranks as one row: counted
            # by spelling, the cut caught each word's commonest forms and the head
            # of the list was its rarer cases. A token that is not Russian prose,
            # English or a native form, is its own key, as it was.
            key, is_known, is_proper = lemma(tok)
            if is_known and not is_proper:
                dictionary.add(key)
            counts[key] = counts.get(key, 0) + 1
            folded[key.lower()] = folded.get(key.lower(), 0) + 1
            spelt.setdefault(key, {})[tok] = spelt.setdefault(key, {}).get(tok, 0) + 1
            if opens_sentence(draft, m.start()):
                initial[key] = initial.get(key, 0) + 1
            where.setdefault(key, ref)
    rows = [{"token": t, "count": c, "first_seen": where[t]}
            for t, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    if common is None:
        return {"tokens": [r for r in rows if lexicon_miss(r["token"], full)],
                "suppressed": [r for r in rows
                               if not lexicon_miss(r["token"], full)]}
    ents = entity_forms(root)
    ranked = sorted(folded.items(), key=lambda kv: (-kv[1], kv[0]))
    # `min(common, len(ranked))`, so asking for more commonest words than the
    # corpus has forms cuts all of them and reports nothing. That is the honest
    # answer to the question as asked; reporting everything instead would read
    # as a full worklist on a corpus too small to have made a stoplist of.
    floor = ranked[min(common, len(ranked)) - 1][1] if ranked and common > 0 else 0
    cut = {w for w, c in ranked if c >= floor} if common > 0 else set()
    # A row is named by its commonest spelling and lists the others, so a key,
    # which is no word the book prints, never stands where a reader reads one.
    def spelled(r):
        forms = sorted(spelt[r["token"]].items(), key=lambda kv: (-kv[1], kv[0]))
        return {**r, "token": forms[0][0], "key": r["token"],
                "spellings": " ".join(f for f, _ in forms),
                "initial": initial.get(r["token"], 0)}
    kept = [spelled(r) for r in rows if r["token"].lower() not in cut]
    boundary = [{"form": w, "count": c} for w, c in ranked if w in cut]
    # **Both conditions, never either alone.** A form every one of whose
    # occurrences opens a sentence *and* which the dictionary carries is a
    # capital the printer put there; `Yakutsk` fails the second test however it
    # is placed, and `Frost` on any line but a sentence head fails the first.
    # Dropping on position alone would take every name that happens never to
    # appear mid-sentence, and on the dictionary alone is what this whole flag
    # exists not to do.
    #
    # **And a third condition, which the first two need: it has to have happened
    # twice.** "Every occurrence opens a sentence" is not evidence at one
    # occurrence — it is a coin that came up heads once — and the first cut
    # without this floor held back `Birch`, `Goose`, `Ross`, `Peters`,
    # `Rudolf`, `Walruses`, `Ptarmigans` and `Hildebrand`, every one of them a
    # real candidate seen exactly once. The floor costs most of the filter's
    # reach: 152 of the 169 it caught were singletons and go back on the list.
    # That is the right trade, because the ones it still catches are the ones
    # that rank — `Nevertheless` and `Nowadays` six times each — and because
    # `initial` is on every row, so a reader who wants to skim the singletons
    # can, on evidence the report shows them rather than on a rule applied
    # behind them.
    #
    # `base` is a word list and not a test for "ordinary English": it carries
    # `allen`, `ross`, `parry`, `peters`. That is another reason the drop needs
    # a signal of its own beside it.
    heads = {r["token"] for r in kept
             if r["count"] > 1 and r["initial"] == r["count"]
             and r["token"].lower() in base}
    rest = [r for r in kept if r["token"] not in heads]

    # The store accounts for a word if it accounts for any spelling of it: a card
    # holding «Колыма» accounts for the row whose commonest spelling is «Колымы».
    # And by key: a card holding the base form «Павлуцкій» accounts for the row
    # whose spellings are «Павлуцкаго», «Павлуцкому», which no card spells.
    ent_keys = {lemma(f)[0].lower() for f in ents}

    # **The Russian dictionary is the floor the English one is here**: a row
    # whose key the Russian dictionary holds as a common word, and whose every
    # spelling is lower case, is vocabulary, «ведутъ» [they lead], «палатку» [a
    # tent]. A capital keeps a row on the list whatever the dictionary says, for
    # `--common`'s own reason: a name shares its spelling with a word
    # («Сухарномъ», the place; «сухарный», of rusks). Named, not dropped.
    def vocabulary(r):
        # A capital at a sentence head is the printer's, so only capitals the
        # sentence heads do not account for keep a known word on the list.
        caps = sum(c for f, c in spelt[r["key"]].items() if f[:1].isupper())
        return r["key"] in dictionary and caps <= r["initial"]

    def accounted(r):
        return r["key"].lower() in ent_keys or any(
            not lexicon_miss(f, ents, admit_foreign=True, rules=rules)
            for f in r["spellings"].split())
    # `forms` and `spellings` count two different things and are both here
    # because either alone reads as the other: the cut ranks folded forms, the
    # rows are spellings, and 8,287 forms can keep 8,937 spellings without
    # anything being wrong. Naming one number would make that look like one.
    return {"scope": [{"asked": common, "cut": len(cut), "floor": floor,
                       "forms": len(ranked), "spellings": len(rest),
                       "sentence_heads": len(heads),
                       "means": "every token the corpus prints, less the "
                                "commonest and less the entity store; `forms` "
                                "folds case for the cut, `spellings` do not"}],
            "boundary": boundary[-_BOUNDARY:],
            # `admit_foreign=True` here too, and it is not decoration: this split
            # asks whether `edition/entities/` already accounts for a row, and under the
            # default floor every ligature-bearing row answers *no component is
            # a miss* and lands in `suppressed` — reading as "the store has it"
            # when the store has never seen it. The floor has to be the same one
            # the rows were gathered under or the two halves are asking
            # different questions of the same list.
            "tokens": [r for r in rest if not accounted(r) and not vocabulary(r)],
            "suppressed": [r for r in rest if accounted(r)],
            "known": [r for r in rest if not accounted(r) and vocabulary(r)],
            "sentence_heads": [r for r in kept if r["token"] in heads]}


# Marks that visibly attach after a base letter, for `mark_base_frequency`. Not
# `INVENTORY_CHARS`'s combining subset reused wholesale: U+02D9 (dot above, the
# palatalization postposed mark, §2.1) is grouped with the atomics there because
# it does not compose under NFD, but for "what sits after this base letter" it
# behaves exactly like a combining mark and belongs in this set too.
_MARKS_AFTER = {"̣", "̌", "̃", "̂", "̈", "̆",
                "̄", "˙"}


def _restored_refs(root: Path = Path(".")) -> list[str]:
    """Refs whose `gt/ocr/` ALTO actually holds text — shells excluded.

    `gt/ocr/` by name, at both steps. That used to be phrased as avoiding a
    double count — the view was an alias for this store and nothing else — and
    since `ocr predict` it is the stronger point: the view also resolves into
    `mz/ocr/`, and a recognizer's reading is not restored ground truth however much
    text it holds. Every frequency table this feeds (`lexicon native`, `marks`,
    `suffixes`, `digraphs`) is cited by `keying_spec.md` §5.1, so blending ranks
    here would move published numbers silently.

    Also the one filter that knows which of the 20 pilot refs are still empty
    export shells (CLAUDE.md, "The ground-truth loss").
    """
    from .paths import all_refs

    out = []
    for ref in all_refs(root, "gt/ocr"):
        p = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        if not p.exists():
            continue
        # **A file that will not parse is not a page nobody keyed.** This was
        # `except Exception: continue`, which dropped an unparseable ALTO out of
        # the keyed list with no note — leaving it indistinguishable from an
        # empty export shell, in the one function whose job is telling those
        # apart. That is the shape of the loss this docstring cites: a file's
        # real state made invisible by a classification with no bucket for it.
        #
        # `ValueError` rather than letting lxml's `XMLSyntaxError` through:
        # that subclasses `SyntaxError`, which `cli.main` does not net, so it
        # would reach a user as a traceback naming lxml instead of the page.
        try:
            tree = etree.parse(str(p))
        except (etree.XMLSyntaxError, OSError) as e:
            raise ValueError(
                f"{ref}: gt/ocr/ will not parse ({e}). Ground truth that cannot "
                f"be read is not the same as a page nobody has keyed, and every "
                f"frequency table below this counts on the difference") from e
        if any((s.get("CONTENT") or "").strip()
               for s in tree.getroot().iter("{*}String")):
            out.append(ref)
    return out


def native_corpus(root: Path = Path("."),
                  tick: Callable | None = None) -> list[tuple[str, str]]:
    """(ref, token) for every `inventory_glyph`-flagged token in restored ground truth.

    Ground truth only, never OCR draft — draft CATMuS output reads 0% of the
    inventory (the collation skill, "What CATMuS can and cannot read"), so it is not a
    witness to native spelling at all, only to line geometry and English.
    `inventory_glyph` is the exact test `detect_all` already applies, reused
    rather than re-derived so the two stay in lockstep. A floor, not a census,
    for the same reason stated at the top of this module: a native token
    carrying no mark at all (a bare `c`, `s`, `j`, `x`, `h`) is invisible to
    it by construction and never enters this corpus.
    """
    return [(ref, tok) for ref, _, tok in native_corpus_lines(root, tick)]


def tier2(token: str, rules: Rules) -> bool:
    """Is this token in a script its text never transcribes as Tier-1?

    It was `cyrillic(token)`, a fixed test for one script, and it is now
    `rules.tier2` — `tier2_scripts` in the text's keying rules — because the
    exclusion is a fact about a notation, not about Cyrillic: *The Chukchee* sets
    its Russian as Tier-2 prose, and the 1900 *Materials* prints its Chukchi in
    the same script and deletes the entry. What follows is why the exclusion
    exists where it applies.

    **Public because two arms select Tier-1 tokens and both must apply it.**
    `native_corpus` builds the frequency tables; `context.tier1_terms` builds
    the handles the generator wraps. They disagreed for a while, and the
    disagreement was visible only from the reading view: `Чукотскій` on 1-031
    got a Tier-1 handle from one and was excluded from the other, so the page
    linked a Russian word to a lexicon that correctly held no card for it.

    **`й` is `и` + U+0306, and U+0306 is an inventory member**, so pre-reform
    Russian walked straight into the native corpus on a breve the inventory means
    as a length mark. Five tokens over three pages — `Край`, `Ушканій`,
    `Черкасскій`, `Черкесскій`, `Чукотскій` — and it was invisible until `1-359`,
    a gazetteer setting a Russian column beside every native name, made the class
    large enough to notice.

    They are not a small error in the right units: Russian is Tier-2, the ASCII
    policy does not reach it and no Cyrillic string is evidence about Bogoras's
    notation at all. Every table `native_corpus` feeds is cited by `keying_spec.md`
    §5.1, so this was five wrong rows inside published numbers.
    """
    return rules.tier2(token)


def prose_outliers(token: str, rules: Rules) -> list[tuple[int, str]]:
    """(offset, char) of every letter or mark in `token` that its script's prose
    alphabet does not hold — the notation of a book that prints its native forms
    in the prose script, or an OCR slip into another script.

    Empty unless the text's rules declare a `prose_alphabet` for a script the token
    is written in, so *The Chukchee*, which declares none, is untouched. **An
    exclusion list, deliberately**, as `orthographic_bases` is: a glyph nobody
    listed is counted, so a hooked or barred letter the census never met is a
    loud question rather than a silent skip, and no letter's identity has to be
    ruled before the forms that carry it can reach review. A mark is discounted
    only on a base `orthographic_bases` names for it (`й` under NFD).
    """
    if not rules.prose_alphabet:
        return []
    nfd = unicodedata.normalize("NFD", token)
    out = []
    for script, letters in rules.prose_alphabet.items():
        if not any(keying.in_script(c, script) for c in nfd):
            continue
        for i, c in enumerate(nfd):
            cat = unicodedata.category(c)
            if cat.startswith("L") and c not in letters:
                out.append((i, c))
            elif cat == "Mn" and not (
                    i and nfd[i - 1] in rules.orthographic_bases.get(c, "")):
                out.append((i, c))
    return sorted(set(out))


_ROMAN = re.compile(r"[IVXLCDM]+")


def prose_only(text: str, rules: Rules) -> bool:
    """Is every letter on this line a letter of the text's prose alphabet?

    The test a line passes to stand on a model's reading (`layout.prose_stands`).
    **It admits, it does not select**: `prose_outliers` asks which tokens carry
    notation, and a token in no declared script — Latin inside Russian, French on
    a title page, a native form the layer read in Latin letters — escapes it. Here
    every letter must be in the alphabet, so anything else keeps the line for the
    editor. Marks count only on a base `orthographic_bases` names. The one
    allowance is a token whose letters are all capital roman numerals (`II`,
    `I,1.`), which the Russian sets in Latin capitals. False when the text declares
    no prose alphabet, so *The Chukchee* has no prose that stands.
    """
    if not rules.prose_alphabet:
        return False
    letters = frozenset().union(*rules.prose_alphabet.values())
    for tok in TOKEN.findall(unicodedata.normalize("NFD", text)):
        lets = "".join(c for c in tok if unicodedata.category(c).startswith("L"))
        if lets and _ROMAN.fullmatch(lets):
            continue
        # A capital after a small letter is no spelling of the prose: Russian
        # sets no capital mid-word, so it is an OCR slip (`коммиссіонеровЪ`) or a
        # letter of the notation misread as one (`Ӏ` for the tall l). "After" is
        # within a run of letters and their marks: a hyphen ends one, so the
        # second half of `Сѣверо-Тихоокеанской` may open with its own capital.
        prev = ""
        for c in tok:
            cat = unicodedata.category(c)
            if cat.startswith("L"):
                if prev.islower() and c.isupper():
                    return False
                prev = c
            elif cat != "Mn":
                prev = ""
        for i, c in enumerate(tok):
            cat = unicodedata.category(c)
            if cat.startswith("L") and c not in letters:
                return False
            if cat == "Mn" and not (i and tok[i - 1] in rules.orthographic_bases.get(c, "")):
                return False
    return True


def bears_inventory(token: str, rules: Rules) -> bool:
    """Does this token carry an inventory glyph *as notation*?

    `any(c in INVENTORY_CHARS for c in tok)` is the test this replaces, and it
    asks a character-level question about a fact that depends on the base. Two of
    the inventory's combining marks are also the commonest diacritics in ordinary
    European spelling — U+0306 (й under NFD) and U+0308 (ö, ü, ï) — so a bare
    membership test reads `Nordenskiöld`, `für` and `Maïn` as Chukchi. Measured
    over `gt/ocr`: **43 occurrences across 12 types**, every one a German or
    Swedish name, and they were entering the frequency tables `keying_spec.md`
    §5.1 cites. `3-146` reported 13 Tier-1 types on a page that has none.

    `ORTHOGRAPHIC_BASES` is the discount, so this and
    `proposal_check._notation_codepoints` cannot drift about which bases those
    are. What still counts: `ä` and `ë` (§2.3), `ŭ` and `ĭ` (§2.2, §2.6), and any
    mark on a base the table does not name — the table is an exclusion list so a
    novel base stays loud.

    **Both halves of `proposal marks` must apply this, and the reason is that
    they already disagreed without it.** `native_corpus_context` builds the prior
    from `gt/ocr` and `marks._proposal_tokens` builds the batch from
    `proposal.json`; only the first excluded Cyrillic, so a Russian token counted
    in the batch and not in the prior, and the comparison was between two
    populations selected by different rules. A before/after is not a measurement
    unless both sides were made the same way.
    """
    return bool(inventory_glyphs(token, rules))


def inventory_glyphs(text: str, rules: Rules) -> list[str]:
    """Every inventory character in `text` that is there *as notation*, in order.

    The primitive `bears_inventory` is the boolean of, and the one selection rule
    every arm that asks "is this Tier-1?" must share. Four of them do:
    `native_corpus_context` (the prior), `marks.page_tokens` (the batch),
    `review.tier1_glyphs` (which line the reviewer's attention is worth most on)
    and `context.tier1_terms` (which token the generator wraps as a handle).
    They were four separate `any(c in INVENTORY_CHARS …)` tests and they did not
    agree: only two excluded Cyrillic, none discounted the diaeresis, so the same
    word could be a Tier-1 handle in the reading view, a native token in one
    frequency table and absent from another.

    **Not `detect_all`'s arms, deliberately.** Transcription detection is a
    declared floor and CLAUDE.md sanctions its over-inclusiveness in as many
    words — "a hit is never a verdict — an inventory mark fires on ordinary
    German too". Firing there costs a reviewer one glance; asserting Tier-1 here
    mints a handle, moves a published prior, or tells a reviewer a line carries
    notation it does not.
    """
    nfd = unicodedata.normalize("NFD", text)
    hits = {i: c for i, c in enumerate(nfd)
            if c in rules.inventory
            and not (i and nfd[i - 1] in rules.orthographic_bases.get(c, ""))}
    # A book that prints its native forms in the prose script: the letters its
    # prose alphabet lacks are notation too (`prose_outliers`). Empty for a text
    # that declares no prose alphabet, so the order above is untouched there.
    if rules.prose_alphabet:
        for m in TOKEN.finditer(nfd):
            for j, c in prose_outliers(m.group(), rules):
                hits[m.start() + j] = c
    return [hits[i] for i in sorted(hits)]


def native_corpus_lines(root: Path = Path("."), tick: Callable | None = None
                        ) -> list[tuple[str, str, str]]:
    """(ref, line index, token) — `native_corpus` with the line each token sat on.

    `native_corpus` is this with the middle field dropped and both are
    `native_corpus_context` with fields dropped, rather than three walks over the
    store: the selection rule is the thing that has to match between every arm
    reading native forms, so it is written once.

    **The index is `page_lines`', which is the one `proposal.json` and
    `decision.json` are keyed by** and the one `harness ocr lines` prints. Not
    document order and not a counter: `context._lines_from_alto` drops empty
    lines, so its position is not the ALTO's, and joining through it is the
    documented way to mis-map an adjudicated page (harness/README.md, "Three invariants
    from that work").
    """
    return [(r["ref"], r["line"], r["token"])
            for r in native_corpus_context(root, tick)]


def native_corpus_context(root: Path = Path("."),
                          tick: Callable | None = None) -> list[dict]:
    """Every native token in ground truth, **with the line it was printed on**.

    The line is what makes a form's sense readable without opening the page:
    `Kuluˊči` alone is a string, and "south of Kuluˊči Bay" is a place. `lexicon
    lookup` is the caller that needs it, and it needs the *joined* text — the same
    string the token was matched in — so a form broken across a column foot cites
    a line that actually contains it.

    Fields: `ref`, `line` (the `page_lines` index), `token`, `text`.

    **A token is its stem** (`marks.stem`): where the text marks off a prose ending
    (the *Materials*' `Ајӈан̀ва́т’омъ`), the native form is what precedes it.

    **Under `prose_stands`, a line's `native` list selects too.** The 1900 notation
    leaves many forms unmarked (`терк-арм` is all Russian letters), so the glyph
    test alone cannot see them; the reading pass lists every native form it read,
    and a token that list names is kept. Its glyphs are a human's: a line listing a
    native form never stands, so it reached `gt/ocr/` through a decision. Its
    *native-ness* is the reader's claim, which the editor saw as the NATIVE badge.
    *The Chukchee* carries no such ruling, so its population is unchanged.
    """
    from . import rulings
    from .lines import page_lines
    from .marks import stemmer

    out = []
    rules = keying.rules(root)
    cut = stemmer(root)
    listed = native_listed(root, cut)
    # **The one walk of `gt/ocr/` the whole native-corpus family shares**, so the
    # bar goes here and every arm above it — `native_corpus`, its `_lines` form,
    # `suggest_native_forms`, `mark_base_frequency`, `lookup.index` — reports by
    # forwarding a `tick` rather than by growing a loop of its own.
    for ref in ptrack(_restored_refs(root), tick):
        p = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        recs = page_lines(p, root, ref=ref)
        # Reading order is what `page_lines` returns, which is what the join
        # requires: a word broken at the foot of the left column continues at
        # the head of the right one, not at the next ALTO sibling. The records
        # are not reordered and `index` is not renumbered, so a token still
        # cites the line it was printed on.
        texts = [unicodedata.normalize("NFD", t)
                 for t in join_broken_words(recs, lead=hyphen_leads(root),
                                   joins=rulings.hyphen_joins(root))]
        page_listed = listed.get(ref, {})
        for rec, line in zip(recs, texts, strict=True):
            named = page_listed.get(rec["index"], ())
            for m in TOKEN.finditer(line):
                tok = cut(m.group().strip(EDGE_PUNCT))
                if tok and not tier2(tok, rules) and (
                        bears_inventory(tok, rules) or tok in named):
                    out.append({"ref": ref, "line": str(rec["index"]),
                                "token": tok, "text": line})
    return out


def native_listed(root: Path = Path("."),
                  cut: Callable[[str], str] | None = None) -> dict[str, dict[int, set]]:
    """`{ref: {line index: {stem, …}}}`: the forms each restored page's reading
    listed in `native`, stemmed. Empty for a text without `prose_stands`.

    The proposal is the reader's and stays a proposal; what this contributes is a
    *selection* over ratified text, never a spelling. A listed form the restored
    line no longer contains (the editor corrected it) selects nothing, and
    `native_unmatched` says so.
    """
    from .layout import prose_stands
    if not prose_stands(root):
        return {}
    from .marks import stemmer
    from .review import load_proposal, proposal_path
    cut = cut or stemmer(root)
    out: dict[str, dict[int, set]] = {}
    for ref in _restored_refs(root):
        if not proposal_path(ref, root).exists():
            continue
        for i, v in load_proposal(ref, root).items():
            forms = {cut(unicodedata.normalize("NFD", f).strip(EDGE_PUNCT))
                     for f in (v.get("native") or "").split()}
            if forms - {""}:
                out.setdefault(ref, {})[i] = forms - {""}
    return out


def native_unmatched(root: Path = Path(".")) -> list[dict]:
    """Listed native forms that no token of their restored line spells.

    The editor corrected the form, or the reader listed one the text never set.
    Either way the list selected nothing for it, which a caller has to be able to
    say rather than let read as the form being absent from the corpus.
    """
    from .lines import page_lines
    from .marks import stemmer
    cut = stemmer(root)
    out = []
    for ref, by_line in native_listed(root, cut).items():
        p = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        recs = {r["index"]: r for r in page_lines(p, root, ref=ref)}
        for i, forms in sorted(by_line.items()):
            text = unicodedata.normalize("NFD", (recs.get(i) or {}).get("text") or "")
            have = {cut(m.group().strip(EDGE_PUNCT)) for m in TOKEN.finditer(text)}
            out += [{"ref": ref, "line": str(i), "form": f}
                    for f in sorted(forms - have)]
    return out


def suggest_native_forms(root: Path = Path("."),
                         tick: Callable | None = None) -> list[dict]:
    """Frequency-ranked native (Tier-1) word forms across restored ground truth.

    Inverted from `suggest_lexicon`: that hunts frequent tokens no English
    lexicon knows, to whitelist as real English. This hunts frequent tokens
    already confirmed non-English, so a reviewer keying a new page has a
    reference set of known-good forms to check a new reading against — a
    proposal that's a near-miss against one of these (one mark off, one base
    letter swapped) is a candidate misspelling rather than a genuinely new
    word. `1-073`'s j/breve slip and `2-040`'s dropped g̣ (keying_spec.md §5, "Error
    profile so far") are exactly the class this exists to catch on a future
    page, had the recurring word already been in this list to check against.

    Ground truth only (see `native_corpus`), so this is a floor that grows as
    more of the 20 pilot pages are restored — recompute rather than trust a
    stale run; do not treat an 11/20 snapshot as the final word on frequency.
    """
    counts: dict[str, int] = {}
    refs: dict[str, set[str]] = {}
    for ref, tok in native_corpus(root, tick):
        counts[tok] = counts.get(tok, 0) + 1
        refs.setdefault(tok, set()).add(ref)
    return [{"form": t, "count": c, "refs": " ".join(sorted(refs[t]))}
            for t, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def mark_base_frequency(root: Path = Path("."),
                        tick: Callable | None = None) -> list[dict]:
    """Bare-vs-marked frequency per base letter, across the native corpus.

    A prior for exactly the class of error that keeps recurring — dropped
    U+0323 under `g`, three times now (`1-074`, `1-100`, `2-040`; keying_spec.md §5,
    "Error profile so far"): absent a clean raster read, which form is the
    more likely one? Ground truth only, same floor caveat as `native_corpus`
    — a working prior from what has been restored so far, not a population
    estimate, and worth recomputing rather than trusting once more of the 20
    pilot pages land.
    """
    counts: dict[str, dict[str, int]] = {}
    for _, tok in native_corpus(root, tick):
        i, n = 0, len(tok)
        while i < n:
            ch = tok[i]
            if ch.isalpha() and ch not in _MARKS_AFTER:
                mark = tok[i + 1] if i + 1 < n and tok[i + 1] in _MARKS_AFTER else ""
                base = ch.lower()
                counts.setdefault(base, {})
                counts[base][mark] = counts[base].get(mark, 0) + 1
            i += 1
    out = []
    for base, marks in sorted(counts.items()):
        total = sum(marks.values())
        for mark, n in sorted(marks.items(), key=lambda kv: -kv[1]):
            out.append({"base": base, "form": base + mark, "count": n,
                        "share_pct": round(100 * n / total, 1)})
    return out


# Categories dropped by `_strip_marks`: Mn is the NFD combining series
# (circumflex, diaeresis, tilde, caron, breve, dot-below — everything that
# rides on a base letter), Lm/Sk are the standalone modifier marks that don't
# combine under NFD (U+02CA stress, U+1D4B laryngeal, U+02D9 palatalization,
# U+1D49 onglide). Small-cap letters (ᴀ ᴇ ɪ ʟ) and ɵ are category Ll — real
# base letters, not marks — and survive; so does U+0027, kept visible because
# inside a form it is a keying error (§2.1) and must not be folded away.
_MARK_CATEGORIES = {"Mn", "Lm", "Sk"}
# `_EDGE_QUOTES` stood here — a second edge strip over `suggest_native_forms`'
# output, covering the curly quotes `EDGE_PUNCT` did not. It is gone because the
# tokenizer now cuts those edges itself, so this was patching a form that had
# already been published quoted in `lexicon native`. It also stripped U+0027,
# which inside a form is a keying error that must stay visible: a form ending
# in one lost it from every suffix and digraph counted here.


def _strip_marks(tok: str) -> str:
    """`tok`, NFD-normalized, with diacritic/modifier marks removed."""
    tok = unicodedata.normalize("NFD", tok)
    return "".join(c for c in tok if unicodedata.category(c) not in _MARK_CATEGORIES)


def suffix_frequency(root: Path = Path("."),
                     tick: Callable | None = None) -> list[dict]:
    """Weighted suffix frequency (length 2-8) over mark-stripped native forms.

    Built to answer a concrete question raised reading `3-004`: `-g̣ɪn` /
    `-rg̣ɪn` / `-ɪrg̣ɪn` are common noun-forming suffixes (not just a
    kinship-vocabulary pattern — `va'ɪrg̣ɪn`, "spirit", takes the same one),
    so a Tier-1 word ending plain `-gin`/`-git` should be treated as
    presumptively wrong on the suffix's own shape, before the raster is even
    consulted (keying_spec.md §5.1). Marks are stripped first (`_strip_marks`)
    so a stress mark or circumflex sitting near the boundary doesn't split one
    real suffix into several accidental variants.

    Ground truth only (`suggest_native_forms`), so this is a floor that grows
    as more of the 20 pilot pages are restored — recompute rather than trust
    a stale run, same caveat as `suggest_native_forms` and `mark_base_frequency`.
    """
    counts: dict[str, int] = {}
    for rec in suggest_native_forms(root, tick):
        w = _strip_marks(rec["form"])
        for length in range(2, 9):
            if len(w) >= length:
                s = w[-length:]
                counts[s] = counts.get(s, 0) + rec["count"]
    return [{"suffix": s, "len": len(s), "count": c}
            for s, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def digraph_frequency(root: Path = Path("."),
                      tick: Callable | None = None) -> list[dict]:
    """Weighted digraph/trigraph frequency, marks and top suffixes stripped.

    Two strips before counting, both because a raw scan over untouched forms
    answers a different question than the one asked: `_strip_marks` so a
    diacritic or the stress mark never counts as one of the two-or-three
    letters in an n-gram (a reader doesn't read "e" + acute-stress as a
    digraph, and neither should this); stripping the corpus's own most
    frequent suffixes (the top 12 from `suffix_frequency`, longest match
    first, one strip per word) so the count reflects the *stem*, not the
    suffix family repeating itself under a new name at every rank.

    Ground truth only, same floor caveat as `suffix_frequency` — recompute
    once more of the 20 pilot pages land rather than trusting a stale run.
    """
    forms = suggest_native_forms(root, tick)
    stripped = [(_strip_marks(rec["form"]), rec["count"])
                for rec in forms]

    suf_counts: dict[str, int] = {}
    for w, c in stripped:
        for length in range(2, 9):
            if len(w) >= length:
                s = w[-length:]
                suf_counts[s] = suf_counts.get(s, 0) + c
    top = sorted(suf_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:12]
    # Longest first, so 'ɪrgɪn' consumes a matching word before 'gɪn' can.
    top_suffixes = sorted({s for s, _ in top}, key=len, reverse=True)

    def strip_suffix(w: str) -> str:
        for s in top_suffixes:
            if w.endswith(s) and len(w) > len(s):
                return w[:-len(s)]
        return w

    ngrams: dict[str, int] = {}
    for w, c in stripped:
        stem = strip_suffix(w)
        n = len(stem)
        for i in range(n - 1):
            g = stem[i:i + 2]
            ngrams[g] = ngrams.get(g, 0) + c
        for i in range(n - 2):
            g = stem[i:i + 3]
            ngrams[g] = ngrams.get(g, 0) + c
    return [{"ngram": g, "n": len(g), "count": c} for g, c in
            sorted(ngrams.items(), key=lambda kv: (len(kv[0]), -kv[1], kv[0]))]


def _balance(para_lines: list[str], para_no: int) -> list[dict]:
    if not para_lines:
        return []
    text = " ".join(para_lines)
    out = []
    if text.count('"') % 2:
        out.append({"type": "quote_balance", "paragraph": para_no,
                    "detail": "odd straight-quote count in paragraph"})
    for o, c, name in (("(", ")", "paren"), ("[", "]", "bracket")):
        if text.count(o) != text.count(c):
            out.append({"type": f"{name}_balance", "paragraph": para_no,
                        "detail": f"{text.count(o)} open vs {text.count(c)} close"})
    return out
