"""Mechanical detectors (CLAUDE.md, 'Transcription Detection').

Union: inventory-glyph match ∪ word-medial [AEIL] ∪ dot-above-g ∪
apostrophe-adjacency ∪ English-lexicon miss, plus quote/bracket balance.
All heuristic triage, and a floor: unmarked ASCII inventory members (c, s, j, x)
are invisible here.

A detector must not fire on ordinary English: that buries the real hits and, where a
hit suppresses a later check, masks them.
"""
from __future__ import annotations

import os
import re
import unicodedata
from collections.abc import Callable, Iterable
from functools import cache
from pathlib import Path

from lxml import etree

from . import keying
from .keying import Rules
from .layout import stem_for
from .parallel import ptrack
from .russian import lemma
from .state import NOTE_MARK, note_n

# **The tables this module reads are data**: a text's `keying.Rules`, composed from its
# workspace's `config/keying.json` and its own (`keying.py`). Why each is shaped as it is:
#
# `inventory`: the marked glyphs (keying spec §2), NFD bases + combiners + atomics.
# U+0121 must stay out: it decomposes to g+U+0307 and every line is NFD before the set is
# consulted, so it could never match. DOT_ABOVE_G tests the sequence.
#
# `tier1_traps`: what a trap glyph *displaces* inside a Tier-1 form, so a check can
# reconstruct the form that was meant and look it up. Without it a form keyed with U+2019
# carries no inventory member, and its page reads as plain English to every arm of
# `reading check --pool` (`3-024`, `3-199`). `test_lookalike_scope.py` holds it to
# `validate.LOOKALIKE_GREPS`. U+02E2 is absent because it traps U+1D4B *or* U+1D49 and a
# reconstruction needs one target. U+0027 is in because §2.1/§3 allow no straight
# apostrophe in a Tier-1 span; U+2013 because a numeric range is a compound joiner, not a
# §2.11 dash; U+0131 because §2.3 licenses only ɪ.
#
# `mark_license` (other modules' `MARK_LICENSE`; keying spec §2.6): a **closed allow-list
# per mark**. The mark may sit on these bases and nowhere else, and a base is added only
# on attestation the editor has stamped, never on symmetry. **Not triage**: a violation is
# a sequence the notation does not contain, so it is an error and can block a write. Only
# marks the spec rules on have a row; never invent one by analogy from the corpus.
#   Breve on j is refused: `1-073` prints ǰ three times, and one misread as a breve
#   survived review.
#   Cyrillic и is licensed for the breve because й decomposes to и + U+0306 under NFD. It
#   is an entry rather than a "Latin bases only" test, which would skip unforeseen bases
#   silently.
#   U+0308 must have **no** row. The licence is a hard gate (`corpus normalize`, `tei
#   validate`, `reading accept`), and ö/ü/ï are ordinary in the European names the book
#   prints. keying_spec.md at `Nordenskiöld`: "Gate: none."
#
# `orthographic_bases`: the bases on which a mark is ordinary European or Russian spelling
# rather than notation. `proposal_check._notation_codepoints` reads it so that `resolved`
# need not account for й in a Russian title or ü in a German one. **An exclusion list**: a
# mark on a base not named here still counts, so a novel one is a loud question. The breve
# on и/И, never u/i, which are sorts (ŭ §2.2, ĭ §2.6); the diaeresis on o O u U i I, never
# a/e, which are sorts (§2.3; `Geëk Land`, `1-048`, is Tier-1). `keying._check` refuses an
# orthographic base the mark is not licensed on, so the breve's are in both tables.


def unlicensed_marks(text: str, rules: Rules) -> list[dict]:
    """Every combining mark sitting on a base its licence does not cover.

    A mark in initial position has no base and is reported too.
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


#: The vowels a pause mark stands between, `apostrophe_hiatus`: each by its letter, whatever
#: mark it carries.
_HIATUS = frozenset("aeiouᴀᴇɪɵᴏᴜ")


def hiatus(text: str, i: int) -> bool:
    """Does `text[i]` (NFD) stand between two vowels, or alone as the sign itself?"""
    j = i - 1
    while j >= 0 and unicodedata.combining(text[j]):
        j -= 1
    before, after = text[j:j + 1] if j >= 0 else "", text[i + 1:i + 2]
    return (before.lower() in _HIATUS and after.lower() in _HIATUS if before.strip() and after.strip()
            else not before.strip() and not after.strip())


def apostrophe_licensing(text: str, rules: Rules | None = None) -> list[dict]:
    """Every U+0027 in `text`, each reported as 'unlicensed' with its context.

    A book whose key gives the mark to a pause between two vowels switches
    `apostrophe_hiatus` on, and there it is licensed, and nowhere else: before or after a
    consonant it is a mistyped stress in that book too.

    No position inside a Tier-1 span licenses it, the p. 10 key's spirant environment
    (after b/p/d/t/g/k) included: those marks have never been seen in the corpus, and a
    raised comma-shaped mark there is stress U+02CA (keying_spec.md §2.1, §3).
    """
    nfd = unicodedata.normalize("NFD", text)
    return [{"kind": "unlicensed", "context": nfd[max(0, i - 10):i + 10]}
            for i, ch in enumerate(nfd) if ch == "'"
            and not (rules and rules.on("apostrophe_hiatus") and hiatus(nfd, i))]


# No SMART_QUOTES detector: English prose reproduces the print's curly quotes (keying
# spec §1), so one would fire on correct text. U+2019 inside a Tier-1 span is caught
# where the language is known, by `validate.LOOKALIKE_GREPS` over the TEI.
#
# `rules.medial_caps`: an ASCII capital A/E/I/L inside a token, where a small-cap ᴀ/ᴇ/ɪ/ʟ
# was meant (keying spec §5.4). A token's first character is excluded. A Tier-1-exclusive
# character, the stress mark included, counts as word-internal and as a lowercase
# neighbour (`ˊLo`, `2-034`). The neighbour must never be waived or be an uppercase ASCII
# letter, or every all-caps English word fires, the running title first.
#
# `rules.hyphen_medial_caps`: **inside a Tier-1 token a hyphen is not a word boundary**, so
# a compound's second element is medial (`Hɪtoˊ-Lap`, 2-040 l5). Applied only to a token
# that carries an inventory glyph, or it fires on `Baffin-Land`. One false positive is
# accepted, `Êˊnnɪčhɪ-Latuˊᵋwg̣ê` (1-071), whose second element is a proper name:
# `proposal_check._notation_codepoints` counts these positions, so its `resolved` must name
# U+004C.

#: A **trap**: the inventory glyph is g+U+0323 (dot *below*) and this is its lookalike, so
#: a hit reports a keying error, not a non-English token (`NON_ENGLISH_HITS`).
DOT_ABOVE_G = re.compile(r"\u0121|g\u0307")
TOKEN = re.compile(r"[^\s]+")


def medial_cap_positions(text: str, rules: Rules) -> list[int]:
    """Offsets of every word-medial ASCII A/E/I/L in `text`, hyphen rule included.

    `marks.is_medial`'s position routing and `proposal_check`'s codepoint accounting must
    agree with `detect_all`'s flag; `test_proposal_marks.py` pins the first of them to it.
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

# (mark, base letter, suffix continuations straight after that base) where the corpus
# (`harness reading counts marks`) sets the base marked so consistently that a bare reading is
# presumptively suspect (keying_spec.md §5.1). `g` + U+0323 before `-ɪ`/`-ɪn`/`-ɪt`, a
# noun-forming suffix family, is the only class measured strongly enough.
SUFFIX_MARK_DROPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("\u0323", "g", ("\u026a", "\u026an", "\u026at")),
)
# Punctuation stripped from a token's *edges*: the one shared cut, never repeated
# downstream. `str.strip` takes a set and stops at the first member it does not know, so
# one missing character keeps everything behind it.
#
# **U+0027 must stay out.** Inside a Tier-1 form it is a mistyped stress mark
# (keying_spec.md §2.1, §3), and stripping it off an edge would hide that error from every
# report. `lexicon_miss` splits on `'` itself.
#
# In: the curly quotes, which the print sets round native forms too (`2-045`, `3-119`);
# the superscripts, since a footnote marker is typography (`Keliˊlhu.¹`); and the Russian
# print's `«…»`, `„…“` and `‚…‘`.
EDGE_PUNCT = "\"()[]{}.,;:!?—\u2013-*\u2020\u2021\u00A7\u00B6“”‘’„‚«»¹²³⁴⁵⁶⁷⁸⁹"

#: An English possessive, straight or curly, which `EDGE_PUNCT` cannot reach (`Orion’s`
#: ends in `s`). English prose reproduces the print's curly one (`keying_spec.md` §1).
_POSSESSIVE = re.compile(r"['\u2019]s$")

#: What may stand between a full stop and the next word: `…said so.” Nevertheless`.
_CLOSERS = "\"')]}\u00bb”’"

#: What ends a sentence. Not `:` or `;`: English does not capitalize after either, so a
#: capital there is evidence of a name.
_SENTENCE_END = ".!?"

#: What opens a quotation: the *Materials*' «…» and „…“, and English “…“.
_OPENERS = "\u00ab\u201e\u201c"


def whole(form: str, flags: int = 0) -> re.Pattern:
    """The form standing by itself in the text. A note's mark after it is no part of it,
    though `\\w` has `⁴` for a letter."""
    return re.compile(rf"(?<!\w){re.escape(form)}(?![^\W{''.join(SUPERSCRIPT_DIGITS)}])", flags)


def opens_sentence(text: str, at: int) -> bool:
    """Is the token at offset `at` the first word of its sentence?

    `text` is the joined text: a line break is not a sentence break. Start of text
    counts. After an abbreviation (`Lieut. Smith`) this wrongly says yes, so never use it
    as the only condition.
    """
    i = at - 1
    while i >= 0 and text[i].isspace():
        i -= 1
    # Direct speech starts on a capital wherever it stands (`говоритъ: «Напрасно!»`,
    # `said, “Never”`).
    if i >= 0 and text[i] in _OPENERS:
        return True
    while i >= 0 and (text[i].isspace() or text[i] in _CLOSERS):
        i -= 1
    return i < 0 or text[i] in _SENTENCE_END

# A hyphen as the **last character of a printed line** breaks a word: `Chuk-` / `chee`. A
# letter must precede it, so a rule, a dash and a numeric range are not joined. The run
# after the letter is needed because the corpus is NFD and `\w` matches neither a
# combining mark (`reˊkkeñ-`) nor U+02D9, a spacing modifier (`viˊn˙-`, `3-038`).
_BREAK_HYPHEN = re.compile(r"[^\W\d_][̀-ͯ˙]*-$")
#: A range of numbers cut at its own hyphen, `2,000-` / `3,000`: a digit opens the next line.
_BREAK_RANGE = re.compile(r"\d-$")
#: The two sides of a hyphen the compositor moved to the continuation's head:
#: a line ending on a letter, and a next line opening `-` then a letter.
_ENDS_LETTER = re.compile(r"[^\W\d_][̀-ͯ˙]*$")
_LEADS_HYPHEN = re.compile(r"-[^\W\d_]")


def joined_words(recs: list[dict], lead: bool = False,
                 joins: frozenset[str] = frozenset()
                 ) -> tuple[list[str], list[list[int]]]:
    """Rejoin words the compositor broke across a line end. Same length in, out.

    A line ending in letter + hyphen takes the first token of the next non-empty line,
    and that line loses it; every other token keeps its line. Returns the joined texts
    and, beside each, the character offsets in it that hold **a hyphen this function put
    there**, the compositor's cut. No later pass can recover that (`Chuk-chee` and
    `so-called` have one shape), and `resolve_break_hyphens` spends it.

    `recs` are `lines.page_lines` records, of which only `text` and `zone` are read. They
    must be in **reading order**, which ALTO document order is not (harness/README.md).
    The output is positional to them.

    - **The hyphen is kept, never dropped**: a compound's own hyphen at a line end looks
      the same, and inside a native form U+002D is a licensed character.
    - **No language test**: a Tier-1 word breaks like any other, and no dictionary would
      notice its halves.
    - **No geometric guard on the continuation**: a figure runaround or a narrow measure
      looks like a column. A page whose lines are out of order is fixed in `gt/zones/`,
      not here.
    - **The continuation must be in the same zone**, by its label: a body word's
      continuation is never a footnote (`1-075`). The stem is then left broken, for the
      page seam to settle.

    **`joins` is the editor's `join` rulings** (`rulings.hyphen_joins`): a word
    broken with no hyphen at all, `ђоон` / `каlе́` (1-370). Where a line's last token and
    the next line's first make a ruled word, closed or across a hyphen, they are joined
    as the row spells it, with no cut recorded: the hyphen is the word's.

    **`lead` is the text's `hyphen_leads`** (`layout.hyphen_leads`): its printer sets a
    compound broken at its own hyphen with the hyphen opening the next line, `тен` /
    `-ко́јӈын` (the *Materials*). A line ending on a letter then takes a next line's
    `-`-opened first token, and no cut is recorded, so nothing downstream may close it.
    Off by default, because The Chukchee sets a cited suffix there (`the word` / `-ret`,
    `3-005`).

    Runs from the last line back, so a word broken twice resolves in one pass, as one
    token carrying two offsets.
    """
    out = [(r.get("text") or "") for r in recs]
    cuts: list[list[int]] = [[] for _ in out]
    for i in range(len(out) - 2, -1, -1):
        stem = out[i].rstrip()
        broken = bool(_BREAK_HYPHEN.search(stem))
        ranged = bool(_BREAK_RANGE.search(stem))
        if not (broken or ranged) and not ((lead or joins) and _ENDS_LETTER.search(stem)):
            continue
        nxt = next((k for k in range(i + 1, len(out)) if out[k].strip()), None)
        if nxt is None:
            continue
        # A caller with no zones has None on both sides and still joins.
        if recs[i].get("zone") != recs[nxt].get("zone"):
            continue
        parts = out[nxt].split(None, 1)
        if not broken:
            glue = ""
            if ranged:
                if not parts[0][0].isdigit():
                    continue
            elif not (lead and _LEADS_HYPHEN.match(parts[0])):
                # A ruled join: only the row's spelling may supply a hyphen.
                last = stem.split()[-1]
                glue = next((g for g in ("", "-")
                             if _fold(last + g + parts[0]) in joins), None)
                if glue is None:
                    continue
            stem += glue
            head = len(stem)
            rest = len(out[nxt]) - (len(parts[1]) if len(parts) > 1 else 0)
            cuts[i] = cuts[i] + [c + head for c in cuts[nxt] if c < len(parts[0])]
            cuts[nxt] = [c - rest for c in cuts[nxt] if c >= rest]
            out[i] = stem + parts[0]
            out[nxt] = parts[1] if len(parts) > 1 else ""
            continue
        # The continuation's cuts shift by the length that precedes them; the donor
        # line's remaining cuts move back by the head it lost.
        head = len(stem)
        rest = len(out[nxt]) - (len(parts[1]) if len(parts) > 1 else 0)
        # Under `lead` a hyphen at both ends is one hyphen printed twice (`1-379`
        # «Чело-» / «-вѣкъ»): the repeat is dropped.
        rep = 1 if lead and _LEADS_HYPHEN.match(parts[0]) else 0
        cuts[i] = (cuts[i] + [head - 1]
                   + [c + head - rep for c in cuts[nxt] if rep <= c < len(parts[0])])
        parts[0] = parts[0][rep:]
        cuts[nxt] = [c - rest for c in cuts[nxt] if c >= rest]
        out[i] = stem + parts[0]
        out[nxt] = parts[1] if len(parts) > 1 else ""
    return out, [sorted(c) for c in cuts]


def _fold(tok: str) -> str:
    """A token as the attestation index keys it: NFD, edge-stripped, lowercased."""
    return unicodedata.normalize("NFD", tok).strip(EDGE_PUNCT).lower()


def _attested(idx: dict, form: str, ref: str) -> int:
    """Occurrences of `form` mid-line, or 0 if `ref` is the only page setting it."""
    n, refs = idx.get(form, (0, frozenset()))
    return 0 if not n or refs <= {ref} else n


#: The verdicts that close the hyphen: the generator counts by them.
CLOSED = frozenset({"joined", "lexicon", "dictionary", "ruled-closed"})


def _closed_parts(flat: str, rel: list[int]) -> list[str]:
    """What each cut closed, within whatever compound holds it.

    `flat` has the cuts closed and `rel` says where they stood in the token. Only the
    part between the compound's own hyphens is given: `reindeer` for `rein-deer-hunts`.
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

    **Russian prose letters only** (`russian.is_prose`), so a native form never reaches
    the dictionary. `russian.lemma` is asked of the joined part alone, so what the old
    spelling hyphenates («тотъ-же») stays. **A capital inside the closed part is a
    compound's**, whatever the dictionary says: pymorphy3 knows «восточносибирский», and
    «Восточно-Сибирскимъ» (1-021) is two names.
    """
    from .russian import is_prose
    parts = [p.strip(EDGE_PUNCT) for p in _closed_parts(flat, rel)]
    return bool(parts) and all(is_prose(p) and p[1:] == p[1:].lower() and lemma(p)[1]
                               for p in parts)


def resolve_break_hyphens(text: str, cuts: list[int], ref: str, idx: dict,
                          words: set[str] | frozenset[str] = frozenset(),
                          *, rules: Rules, ruled: dict[str, bool] | None = None
                          ) -> tuple[str, list[dict]]:
    """Drop the compositor's hyphens the corpus itself can account for.

    `text` and `cuts` are one `joined_words` line; `idx` is `text.Book.census`.
    Returns the text to set and one verdict per cut token: `token`, `resolved`,
    `verdict`, and the two counts that decided it.

    In order (reasons in `docs/decisions.md`, "The hyphen the corpus could account for"):

    - **`ruled`, the editor's answer** (`rulings.hyphens`, `rulings/hyphen`):
      `{folded token: close?}`, giving `ruled-closed` or `ruled-kept`. It reaches a
      Tier-1 token, since the next step refuses a rule's say, not a human's. Every caller
      must pass it, so one word is decided one way wherever it breaks.
    - **A token bearing an inventory glyph is refused** (`tier1`): U+002D is a licensed
      character there (keying_spec.md §1), and no frequency table may edit one.
    - The spelling ground truth sets mid-line on another page wins, closed or hyphenated.
      Where it sets both the hyphen stays (`open`) and the generator asks.
    - **`words`, the English lexicon, and then the Russian dictionary decide only where
      the corpus sets neither.** The closed form must be a word, so `Reindeer-Koryak`
      stays open.

    `kept` changes nothing, and is reported to tell "the corpus says this hyphen is real"
    from "nobody looked".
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
            # Ahead of the Tier-1 refusal: `Karaˊtko-vaˊɪrg̣ɪn` (2-117) is ruled.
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


# Detectors that already establish a token is not English, so a lexicon miss adds only
# bulk. Never the typographic flags (`word_medial_caps`), which say nothing about the
# language, nor `dot_above_g`, a hit on which means the keying is wrong.
NON_ENGLISH_HITS = {"inventory_glyph", "apostrophe_adjacency"}

_WORDS: dict[tuple, set[str]] = {}


def _base_lexicon(root: Path = Path(".")) -> set[str]:
    """The system dictionary alone: English, and nothing anyone has ruled on."""
    words: set[str] = set()
    for cand in (Path("/usr/share/dict/american-english"),
                 Path("/usr/share/dict/words"),
                 root / "config" / "english_lexicon.txt"):
        if cand.exists():
            words = {w.strip().lower()
                     for w in cand.read_text(encoding="utf-8").splitlines()}
            break
    return words


def _ruled_english(root: Path) -> set[str]:
    """The words ruled to be the book's own everywhere (`rulings/as_printed`), as
    `lexicon_miss` takes a word apart."""
    from .rulings import meant
    return _components(meant(root))


def entity_forms(root: Path = Path("."), store: dict | None = None) -> set[str]:
    """Every component of every entity canonical and alias form, lowercased.

    Split as `lexicon_miss` splits: `Sredne-Kolymsk` reaches `_unknown_word` as two
    components.

    **Status is not consulted**, unlike `auto_forms`: this writes nothing and only
    removes a triage flag from a report. A native alias (`Veᵋñ`) lands here too and is
    inert, since `_unknown_word` reports only on ASCII components.
    """
    from .entities import load

    return _components(
        form for rec in (store if store is not None else load(root)).values()
        for form in (rec["canonical"], *(t["form"] for t in rec["aliases"])))


def _components(forms: Iterable[str]) -> set[str]:
    return {part.lower() for form in forms
            for part in re.split(r"[\s\-'’]+", form) if part}


_WRITTEN: dict[tuple, set[str]] = {}


def written_names(root: Path = Path(".")) -> set[str]:
    """`entity_forms` over the store as it is written, its keys left unread: what the
    book's text may be built with, since a key is read against that text."""
    from .entities import written
    key = (str(root.resolve()), _entities_stamp(root))
    if key not in _WRITTEN:
        _WRITTEN[key] = _components(written(root))
    return _WRITTEN[key]


def _entities_stamp(root: Path) -> tuple:
    """Cheap identity for the entity store, for the cache keys of the word lists.

    `edition/entities/` changes inside a running process: `edition_ui._guarded` writes it
    on a browser click. Stat, not contents, because this runs once per page of a corpus
    sweep.
    """
    from .entities import ent_dir

    d = ent_dir(root)
    if not d.is_dir():
        return ()
    return tuple(sorted(
        (c.name, f.name, st.st_mtime_ns, st.st_size)
        for c in os.scandir(d) if c.is_dir()
        for f in os.scandir(c) if f.name.endswith(".md") and (st := f.stat())))


def _lexicon(root: Path = Path("."), store: dict | None = None) -> set[str]:
    """System dictionary, the words ruled the book's own, and the entity store's names.

    `rulings/as_printed`, for the whole book, holds what an English dictionary cannot be
    expected to carry: Latin binomials, British spellings, Bogoras's coinages. A proper
    noun belongs in the entity store, never in both.

    **An entity's name may suppress `lexicon_miss` and nothing else**: no one read it over
    as a spelling. A Tier-1 form here is inert, since `lexicon_miss` tests only ASCII
    components of length > 3.
    """
    ruled = _ruled_english(root)
    key = (str(root.resolve()), _entities_stamp(root), frozenset(ruled))
    if key not in _WORDS:
        _WORDS[key] = _base_lexicon(root) | ruled | entity_forms(root, store)
    return _WORDS[key]


def lexicon_miss(tok: str, lex: set[str], admit_foreign: bool = False,
                 rules: Rules | None = None) -> bool:
    """Is `tok` a word no English lexicon knows?

    Edge punctuation is stripped and the core split on internal hyphens and apostrophes.
    A miss needs a component no lexicon holds **and** a concatenation none holds either:
    `joined_words` keeps the hyphen of a word broken at a line end, so `Chuk-chee`
    arrives as two unknown components.

    **`admit_foreign=True` is `suggest_lexicon --common`'s and nothing else's.** The
    detector stays ASCII-only, since an English dictionary cannot judge `Œstrus`; the
    entity worklist asks whether it is a word, and Latin binomials are where this book
    keeps its ligatures (`Coregonidæ`, 1-188). It admits any word carrying no inventory
    mark (`_unmarked_word`), Russian included, because the stores it feeds hold Russian.
    Admitting every non-ASCII word would flood it with the corpus's own romanizations
    (`Pehiˊttin`).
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

    Defined by what it refuses, not by a script it admits. `Nordenskiöld` is refused too,
    its diaeresis being an inventory glyph: such a token is already the transcription
    detector's to raise.
    """
    return not any(c in rules.inventory
                   for c in unicodedata.normalize("NFD", p))


def _unknown_word(p: str, lex: set[str], admit_foreign: bool = False,
                  rules: Rules | None = None) -> bool:
    """One component against the lexicon. A component of three characters or fewer, or not
    alphabetic, is never a miss; nor is a non-ASCII one, unless `admit_foreign`
    (`lexicon_miss` says who may pass it), which widens only that.
    """
    if not (len(p) > 3 and p.isalpha() and p.lower() not in lex):
        return False
    if p.isascii() or not admit_foreign:
        return p.isascii()
    if rules is None:
        raise TypeError("admit_foreign asks what the inventory is: pass the text's rules")
    return _unmarked_word(p, rules)


# U+2019 in the position an English possessive puts it: before a final `s`, or
# before a hyphen inside a compound (`Raven’s-Beak`). `EDGE_PUNCT` has already cut a
# trailing one (`farmers’`).
_GENITIVE = re.compile("’s?(?=$|[-‐])")


def english_genitive(tok: str, lex: set[str]) -> bool:
    """Is every U+2019 in this token an English possessive on a word English knows?

    `apostrophe_adjacency` flags U+2019 as a mis-keyed stress mark (U+02CA), and this
    clears the print's correct possessives (`docs/decisions.md`).

    **Position alone is not enough**: `keˊlet` mis-keyed as `ke’let` has the same shape.
    The stem must be positively known, `p.lower() in lex`, never `not _unknown_word(p)`,
    which passes anything under four characters. No lexicon, no suppression; and a
    possessive on a name no dictionary carries (`Orion’s`) stays flagged.
    """
    if not lex or "’" not in tok:
        return False
    if len(_GENITIVE.findall(tok)) != tok.count("’"):
        return False
    parts = [p for p in tok.split("’", 1)[0].split("-") if p]
    return bool(parts) and all(
        p.isascii() and p.isalpha() and p.lower() in lex for p in parts)


def apostrophe_flags(text: str, rules: Rules) -> list[dict]:
    """Every straight U+0027 in `text`. Always a defect, in an English token too, since
    English prose reproduces the print's curly apostrophe (keying_spec.md §1).

    'english': the token carries no inventory glyph, and should have been curly.
    'unlicensed': it carries one, and the mark is a mistyped stress U+02CA
    (`apostrophe_licensing`).
    'prose': the text's rules switch `apostrophe_unlicensed` off, because its book prints
    `’` between a native stem and a Russian ending (the 1900 *Materials*). Every straight
    one is a slip for that, and no stress mark is claimed.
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
        if not (wrong := apostrophe_licensing(tok, rules)):
            continue
        if not any(c in rules.inventory for c in tok):
            out.append({"token": tok, "kind": "english"})
            continue
        for hit in wrong:
            out.append({"token": tok, **hit})
    return out


def _suffix_mark_drop(core: str) -> str | None:
    """The marked form a `SUFFIX_MARK_DROPS` entry expects where `core` (NFD, edges
    stripped) ends in the bare one, else `None`.

    A marked instance has the combining mark straight before the continuation, so it
    never matches.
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

    Report-only: a hit names a dot-prone shape (keying_spec.md §5.1), not an error. The
    raster decides.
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


# Footnote markers: raised digits, keyed as the Unicode superscript, never the ASCII
# digit. An ASCII one is the right number, so no other check touches it: only counting
# finds it.
SUPERSCRIPT_DIGITS = {"¹": 1, "²": 2, "³": 3,
                      "⁴": 4, "⁵": 5, "⁶": 6,
                      "⁷": 7, "⁸": 8, "⁹": 9}
# A line opening with a bare digit then a space: a footnote whose marker was keyed ASCII,
# or a wrapped body line beginning with a numeral (`1-053`, "2 houses)."). Report-only.
# Numbered lists do not match: the book sets them as digit + period. Nor does a song's
# number in *The Eskimo of Siberia*, `1 (a).`, `2 (a-c) Sung by …`.
ASCII_FOOTNOTE_OPENER = re.compile(r"^([1-9])\s+(?!\([a-z](?:(?:, |-)[a-z])*\))(?=\S)")
# The 1900 *Materials*' note opener: a full-size digit and paren, `1) В. Г. …`,
# against a raised reference `¹)` in the text. Only a text whose rules turn on
# `footnote_paren_opener` counts it as a marker.
PAREN_FOOTNOTE_OPENER = re.compile(r"^([1-9])\)\s")
# A figure citation's sub-part locant: `(Fig. 17, f¹)`, a raised numeral that looks like a
# footnote marker and anchors nothing, so it would read as an unpaired one. It must be a
# **lone letter** with the superscript **and** a close-paren after it: `Ciˊṛluk⁶),` and
# `Nelson ¹)` are real markers. Not keyed on `Fig.`, which a line break can cut off
# (`155, a¹),`).
FIGURE_LOCANT = re.compile(r"(?<![^\s(])[a-z]([¹²³⁴⁵⁶⁷⁸⁹])\)")


def footnote_report(texts: list[str], paren_opener: bool = False) -> dict:
    """Page-level footnote-marker consistency. Counting, never judgement.

    A marker is printed twice, at its reference and opening its note, and numbering
    restarts on every page. So the values present should run 1..N without `gaps`, and
    each should occur at least twice (`singletons`). A note split over a page seam breaks
    both legitimately, so the caller asks for an explanation; it does not refuse.

    `ascii_openers`: a page that keyed one marker as a superscript and another as a plain
    digit (`2-034`: reference `dances.¹`, opener `1 See Chapter XIV.`). A bare-digit line
    counts only after a superscript earlier on the page, or a wrapped body line fires
    (`1-053`, "2 houses)."). Never keyed on position: some pages are half footnotes.
    **A page that keys every marker as ASCII passes clean**, as a freshly recognized one
    does.

    `figure_locants`: raised numerals that anchor nothing (`FIGURE_LOCANT`), dropped
    before the counting and returned so that the exclusion is visible. Counted, they fail
    the pairing however correctly they are keyed, and a reader keys `a¹` as `a1` to pass.

    `paren_opener` is for a text whose notes open with a full-size `1)` under a
    raised `¹)` reference (`PAREN_FOOTNOTE_OPENER`). Such a line counts as marker
    1, again only after a superscript earlier on the page, since the book also sets
    numbered lists as `1) …`.

    `texts` must be in **reading order**.
    """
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
        for m in NOTE_MARK.finditer(text):
            n = int(note_n(m[0]))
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

    Two lists because they are two record shapes, `{type, index, token}` and
    `{type, paragraph, detail}`: interleaved, the tabular encoder could not collapse them
    (emit.py).

    **`index` is the line's ALTO identity, never a position**: apparatus zones and figdesc
    lines are dropped from this text, so on `1-151` position 6 is ALTO index 4, and `reading
    zoom --only 6` would reach another line. `indices` is positional to `lines`; omitted,
    or of the wrong length, it leaves `index` null.

    `lex` overrides the dictionary, for `suggest_lexicon`, which detects without the entity
    store's names to report what they took off the list.

    A form ruled the print's own for the whole book (`rulings.meant`) is not flagged at all.
    """
    from .rulings import meant
    if indices is not None and len(indices) != len(lines):
        indices = None
    flags: list[dict] = []
    balance: list[dict] = []
    if lex is None:
        lex = _lexicon(root)
    rules, odd = keying.rules(root), meant(root)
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
            # The published token is cut, so it compares equal to the same form in
            # `tier1_terms`.
            tok = m.group().strip(EDGE_PUNCT)
            if not tok or tok in odd:
                continue
            hits = []  # union semantics: a token may carry several types
            if any(c in rules.inventory for c in tok) or prose_outliers(tok, rules):
                hits.append("inventory_glyph")
            seen = set(tok) & rules.lookalikes
            # An English possessive clears U+2019 only where it is the sole lookalike.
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
            if (rules.on("apostrophe_unlicensed") and apostrophe_licensing(tok, rules)
                    and "inventory_glyph" in hits):
                hits.append("apostrophe_unlicensed")
            for h in hits:
                flags.append({"type": h, "index": idx, "token": tok})
            if lex and not (set(hits) & NON_ENGLISH_HITS) and lexicon_miss(tok, lex):
                flags.append({"type": "lexicon_miss", "index": idx, "token": tok})
    balance += _balance(para, para_no)
    return {"tokens": flags, "balance": balance}


# How many of the common cut's rows to print back: its least frequent words, which say
# whether N was chosen well.
_BOUNDARY = 20


def suggest_lexicon(root: Path = Path("."), common: int | None = None,
                    tick: Callable | None = None, refs: list[str] | None = None) -> dict:
    """Frequency-ranked `lexicon_miss` tokens across every hand-keyed page.

    Says what is frequent, not what is English nor which store a name belongs in.
    Detection runs against `_base_lexicon`, so a token only the entity store accounts for
    comes back under `suppressed`: a filter here names what it takes and never drops it.

    **Checked pages only** (`text.Book.passages`). Every recognizer error is a
    `lexicon_miss`, so a machine's store would invite its misreadings into the committed
    file that suppresses this detector.

    **`common=N`** drops the dictionary and the words ruled the book's own, which hide every name
    spelled like a word (`Wolf`, `Bering`), and reports everything the corpus prints less
    its N commonest forms and less what the entity store holds: a worklist, not a
    finding. Its rules:

    - The cut lands on a frequency boundary: every form as frequent as the Nth goes.
    - Ranking is over reportable tokens only (`the` and `of` never are).
    - The cut folds case; the rows do not, since `Frost` may be a person.
    - A possessive is folded into its name.
    - A row moves to `sentence_heads` only if it occurs **more than once**, **every**
      occurrence opens a sentence, **and** the dictionary carries it. Any one of these
      alone loses a name silently.
    """
    rules = keying.rules(root)
    from .paths import all_refs
    from .text import book

    base, full = _base_lexicon(root) | _ruled_english(root), _lexicon(root)
    counts: dict[str, int] = {}
    folded: dict[str, int] = {}
    spelt: dict[str, dict[str, int]] = {}
    dictionary: set[str] = set()
    where: dict[str, str] = {}
    initial: dict[str, int] = {}
    text = book(root)
    checked = {*_restored_refs(root), *all_refs(root, "gt/fig")}
    for ref in ptrack(sorted(checked if refs is None else checked & set(refs)), tick):
        # Whole words, corrected, captions in, running heads out.
        draft = "\n".join(text.passages(ref))
        if common is None:
            for f in detect_all(draft.split("\n"), root, lex=base)["tokens"]:
                if f["type"] != "lexicon_miss":
                    continue
                tok = f["token"]
                counts[tok] = counts.get(tok, 0) + 1
                where.setdefault(tok, ref)
            continue
        for m in TOKEN.finditer(draft):
            # **The possessive fold must never move into `detect_all`'s tokenizer**: a
            # trailing `'s` cut there would hide a mis-keyed U+0027 from every flag.
            tok = _POSSESSIVE.sub("", m.group().strip(EDGE_PUNCT))
            # An empty lexicon leaves only the shape floor, `admit_foreign` widening it.
            if not lexicon_miss(tok, frozenset(), admit_foreign=True, rules=rules):
                continue
            # A Russian word is counted under its lemma, so its cases rank as one row.
            # Any other token is its own key.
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
    # Asking for more than the corpus has forms cuts all of them and reports nothing.
    floor = ranked[min(common, len(ranked)) - 1][1] if ranked and common > 0 else 0
    cut = {w for w, c in ranked if c >= floor} if common > 0 else set()
    # A row is named by its commonest spelling: a key is no word the book prints.
    def spelled(r):
        forms = sorted(spelt[r["token"]].items(), key=lambda kv: (-kv[1], kv[0]))
        return {**r, "token": forms[0][0], "key": r["token"],
                "spellings": " ".join(f for f, _ in forms),
                "initial": initial.get(r["token"], 0)}
    kept = [spelled(r) for r in rows if r["token"].lower() not in cut]
    boundary = [{"form": w, "count": c} for w, c in ranked if w in cut]
    # All three conditions, never fewer. `base` is a word list, not a test for ordinary
    # English: it carries `allen`, `ross`, `peters`.
    heads = {r["token"] for r in kept
             if r["count"] > 1 and r["initial"] == r["count"]
             and r["token"].lower() in base}
    rest = [r for r in kept if r["token"] not in heads]

    # The store accounts for a word by any spelling («Колыма» for «Колымы»), or by key:
    # «Павлуцкій» for a row whose spellings are «Павлуцкаго», «Павлуцкому».
    ent_keys = {lemma(f)[0].lower() for f in ents}

    # A common word of the Russian dictionary. A capital the sentence heads do not account
    # for keeps the row on the list: a name can be spelled like a word («Сухарномъ», the
    # place; «сухарный», of rusks).
    def vocabulary(r):
        caps = sum(c for f, c in spelt[r["key"]].items() if f[:1].isupper())
        return r["key"] in dictionary and caps <= r["initial"]

    def accounted(r):
        return r["key"].lower() in ent_keys or any(
            not lexicon_miss(f, ents, admit_foreign=True, rules=rules)
            for f in r["spellings"].split())
    # `forms` are case-folded and `spellings` are not, so there can be more spellings.
    return {"scope": [{"asked": common, "cut": len(cut), "floor": floor,
                       "forms": len(ranked), "spellings": len(rest),
                       "sentence_heads": len(heads),
                       "means": "every token the corpus prints, less the "
                                "commonest and less the entity store; `forms` "
                                "folds case for the cut, `spellings` do not"}],
            "boundary": boundary[-_BOUNDARY:],
            # `accounted` must use the floor the rows were gathered under
            # (`admit_foreign=True`), or every ligature-bearing row lands in
            # `suppressed` though the store has never seen it.
            "tokens": [r for r in rest if not accounted(r) and not vocabulary(r)],
            "suppressed": [r for r in rest if accounted(r)],
            "known": [r for r in rest if not accounted(r) and vocabulary(r)],
            "sentence_heads": [r for r in kept if r["token"] in heads]}


# Marks that attach after a base letter, for `mark_base_frequency`: the combining ones and
# U+02D9 (the postposed palatalization mark, §2.1), which does not compose under NFD.
_MARKS_AFTER = {"̣", "̌", "̃", "̂", "̈", "̆",
                "̄", "˙"}


def _restored_refs(root: Path = Path(".")) -> list[str]:
    """Refs whose `gt/ocr/` ALTO actually holds text — empty export shells excluded.

    **Never `mz/ocr/`**: `keying_spec.md` §5.1 cites every frequency table this feeds
    (`reading counts`).
    """
    from .paths import all_refs

    out = []
    for ref in all_refs(root, "gt/ocr"):
        p = root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
        if not p.exists():
            continue
        # A file that will not parse must be raised, never skipped as an empty shell.
        # `ValueError`, because `cli.main` does not net lxml's `XMLSyntaxError`, a
        # `SyntaxError`.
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
    """(ref, token) for every native token in ground truth (`native_corpus_context`).

    Never an OCR draft: the stock recognizer reads 0% of the inventory
    (`docs/pipeline.md`). A floor, not a census: a native token carrying no mark at all
    (a bare `c`, `s`, `j`, `x`, `h`) is not in it.
    """
    return [(ref, tok) for ref, _, tok in native_corpus_lines(root, tick)]


def tier2(token: str, rules: Rules) -> bool:
    """Is this token in a script its text never transcribes as Tier-1?

    `tier2_scripts` in the text's keying rules, because it is a fact about a notation:
    *The Chukchee* sets its Russian as Tier-2 prose, and the 1900 *Materials* prints its
    Chukchi in the same script and has no entry.

    **Every arm that selects Tier-1 tokens must apply it** (`native_corpus`,
    `context.tier1_terms`). `й` is `и` + U+0306, an inventory member, so without it
    `Чукотскій` (1-031) counts as native, and no Cyrillic string there is evidence about
    Bogoras's notation.
    """
    return rules.tier2(token)


def prose_outliers(token: str, rules: Rules) -> list[tuple[int, str]]:
    """(offset, char) of every letter or mark in `token` that its script's prose
    alphabet does not hold — the notation of a book that prints its native forms
    in the prose script, or an OCR slip into another script.

    Empty unless the text's rules declare a `prose_alphabet` for a script the token
    is written in; *The Chukchee* declares none. **An exclusion list**, as
    `orthographic_bases` is: a glyph nobody listed is counted, so its forms reach review
    before its identity is ruled. A mark is discounted only on a base
    `orthographic_bases` names for it (`й` under NFD).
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


def bears_inventory(token: str, rules: Rules) -> bool:
    """Does this token carry an inventory glyph *as notation*?

    Never bare `c in rules.inventory`: U+0306 (й under NFD) and U+0308 (ö, ü, ï) are
    ordinary European spelling too, and that test reads `Nordenskiöld` and `Maïn` as
    Chukchi. `orthographic_bases` is the discount; `ä`, `ë`, `ŭ`, `ĭ` and any mark on a
    base it does not name still count.

    **Both halves of `reading check --pool` must apply this**, the prior
    (`native_corpus_context`) and the batch, or they compare two populations selected by
    different rules.
    """
    return bool(inventory_glyphs(token, rules))


def inventory_glyphs(text: str, rules: Rules) -> list[str]:
    """Every inventory character in `text` that is there *as notation*, in order.

    **The one selection rule every arm that asks "is this Tier-1?" must share**:
    `native_corpus_context` (the prior), `marks.page_tokens` (the batch),
    `review.tier1_glyphs` (which line wants the reviewer most) and `context.tier1_terms`
    (which token the generator wraps as a handle).

    `detect_all` does not use it: a detector may fire on ordinary German, which costs a
    glance, while asserting Tier-1 here mints a handle or moves a published prior.
    """
    nfd = unicodedata.normalize("NFD", text)
    hits = {i: c for i, c in enumerate(nfd)
            if c in rules.inventory
            and not (i and nfd[i - 1] in rules.orthographic_bases.get(c, ""))}
    # Native forms printed in the prose script: the letters its alphabet lacks count too.
    if rules.prose_alphabet:
        for m in TOKEN.finditer(nfd):
            for j, c in prose_outliers(m.group(), rules):
                hits[m.start() + j] = c
    return [hits[i] for i in sorted(hits)]


def native_corpus_lines(root: Path = Path("."), tick: Callable | None = None
                        ) -> list[tuple[str, str, str]]:
    """(ref, line index, token) — `native_corpus` with the line each token sat on.

    **The index is `page_lines`'**, which `proposal.json` and `decision.json` are keyed by.
    Never document order and never a counter (harness/README.md, "Three invariants from
    that work").
    """
    return [(r["ref"], r["line"], r["token"])
            for r in native_corpus_context(root, tick)]


#: The native words of the text, kept because gathering them reads every page.
NATIVE = "mz/native.json"


def native_corpus_context(root: Path = Path("."),
                          tick: Callable | None = None) -> list[dict]:
    """Every native token a human answers for, **with the line it was printed on**
    (`_native_rows`), built or kept: every lookup of a word asks for them."""
    return _native_kept(root, tick)["checked"]


def _native_kept(root: Path, tick: Callable | None = None) -> dict:
    """`{checked, read}`: `native_corpus_context`'s rows, and `unconfirmed_context`'s for
    each page that is in the text on a model's word. Besides the text they are read off
    those pages' readings and the editor's answers on them."""
    from .kept import gathered
    from .paths import all_refs, proposal_path
    from .readings import LLM_STORE
    from .review import decisions_path
    from .text import _digest, glance
    root = Path(root).resolve()
    models = all_refs(root, LLM_STORE)
    beside = [*(proposal_path(r, root) for r in {*all_refs(root, "gt/ocr"), *models}),
              *(decisions_path(r, root) for r in models)]
    seen = []
    for p in beside:
        try:
            st = p.stat()
        except FileNotFoundError:
            continue
        seen.append((p.parent.name, p.name, st.st_size, st.st_mtime_ns))
    return gathered(root, NATIVE, glance(root), "harness.detectors",
                    "the native words of the text, with their lines",
                    lambda: {"checked": _native_rows(root, tick), "read": _read_rows(root)},
                    also=_digest(sorted(seen)))


def _native_rows(root: Path, tick: Callable | None = None) -> list[dict]:
    """Every native token a human answers for, **with the line it was printed on**: a page
    of `gt/ocr/`, or one answered line of a page a model read (`readings.checked`).

    Read off the book's one text (`text.Book`): a form broken across a line or a page is
    whole, and cites the line it starts on.

    Fields: `ref`, `line` (the `page_lines` index, or `fig:` and a caption's zone),
    `token`, `text`.

    **A token is its stem** (`marks.stem`): where the text marks off a prose ending
    (the *Materials*' `Ајӈан̀ва́т’омъ`), the native form is what precedes it.

    **A line's `native` list selects too** (`native_listed`): the
    1900 notation leaves many forms unmarked (`терк-арм` is all Russian letters). The
    glyphs are still a human's, since a line listing a native form never stands and
    reached `gt/ocr/` through a decision; that it is native is the reader's claim, which
    the editor saw as the NATIVE badge.
    """
    from .marks import stemmer
    from .paths import all_refs
    from .readings import LLM_STORE, checked
    from .text import book

    out = []
    rules = keying.rules(root)
    cut = stemmer(root)
    listed = native_listed(root, cut)
    text = book(root)

    @cache
    def judged(word: str) -> tuple[str, bool, bool]:
        """`(stem, could it be native, does it say so)`, from the spelling alone."""
        tok = cut(word)
        may = bool(tok) and not tier2(tok, rules)
        return tok, may, may and bears_inventory(tok, rules)

    # The one walk every native-corpus function shares: each forwards its `tick` here.
    restored = set(_restored_refs(root))
    answered = {r: got for r in all_refs(root, LLM_STORE)
                if r not in restored and (got := checked(r, root))}
    for ref in ptrack(sorted({*restored, *answered, *all_refs(root, "gt/fig")}), tick):
        # Captions count like any line, plates' included.
        for zone, cap in text.captions(ref).items():
            if cap["rank"] != "#gt":
                continue
            for w in cap["words"]:
                tok, _, marked = judged(w["text"].strip(EDGE_PUNCT))
                if marked:
                    out.append({"ref": ref, "line": f"fig:{zone}",
                                "token": tok, "text": cap["text"]})
        if ref not in restored and ref not in answered:
            continue
        there = text.next(ref)
        lists = {None: _listed_by_id(text, ref, listed)}
        if there:
            lists[there] = _listed_by_id(text, there, listed)
        for index, words in text.by_line(ref):
            if ref in answered and index not in answered[ref]:
                continue
            line = " ".join(w["text"] for w in words)
            for w in words:
                tok, may, marked = judged(w["text"].strip(EDGE_PUNCT))
                if marked or (may and any(lists.values())
                              and _is_listed(tok, w, lists, cut)):
                    out.append({"ref": ref, "line": str(index),
                                "token": tok, "text": line})
    return out


def unconfirmed_context(root: Path = Path("."), batch: bool = False) -> list[dict]:
    """`native_corpus_context`'s rows for every page read and not confirmed: the page's
    unconfirmed text where it has one, else its reading as it stands in `review/`. A line the
    editor has answered for is confirmed, and left to the other.

    **Never a page of the batch being read** (`dispatch.QUEUE`) unless `batch`: two readers
    of one pass who make up the same word are no witness to each other. In a reading, a word
    a line end breaks is left out, neither half being one."""
    from .dispatch import batch_refs
    from .marks import stemmer
    from .paths import page_refs_under
    from .review import load_proposal, proposal_path
    rules, cut, kept = keying.rules(root), stemmer(root), _native_kept(root)["read"]
    skip = {*_restored_refs(root), *(() if batch else batch_refs(root))}
    out = []
    for ref in sorted({*kept, *page_refs_under(root)} - skip):
        if ref in kept:
            out += kept[ref]
            continue
        read = load_proposal(ref, root) if proposal_path(ref, root).exists() else {}
        lines, broken = [], False
        for i, v in sorted(read.items()):
            words = unicodedata.normalize("NFD", v.get("text") or "").split()
            whole = words[broken:]
            broken = bool(words) and words[-1].endswith("-")
            lines.append((i, whole[:-1] if broken else whole))
        out += _native_in(ref, lines, read, rules, cut)
    return out


def _read_rows(root: Path) -> dict[str, list[dict]]:
    """`unconfirmed_context`'s rows for each page of the text nobody has checked."""
    from .marks import stemmer
    from .readings import checked
    from .review import load_proposal, proposal_path
    from .text import book
    rules, cut, text = keying.rules(root), stemmer(root), book(root)
    out = {}
    for ref in sorted({*text.refs} - {*_restored_refs(root)}):
        done = checked(ref, root) or ()
        read = load_proposal(ref, root) if proposal_path(ref, root).exists() else {}
        out[ref] = _native_in(ref, [(i, [w["text"] for w in ws])
                                    for i, ws in text.by_line(ref) if i not in done],
                              read, rules, cut)
    return out


def _native_in(ref: str, lines: list[tuple[int, list[str]]], read: dict, rules: Rules,
               cut: Callable[[str], str]) -> list[dict]:
    """The native words of these lines: those that say so, and those the reading lists."""
    listed = {i: {cut(unicodedata.normalize("NFD", f).strip(EDGE_PUNCT))
                  for f in (v.get("native") or "").split()} for i, v in read.items()}
    out = []
    for i, words in lines:
        for w in words:
            tok = cut(w.strip(EDGE_PUNCT))
            if tok and not tier2(tok, rules) and (
                    bears_inventory(tok, rules) or tok in listed.get(i, ())):
                out.append({"ref": ref, "line": str(i), "token": tok,
                            "text": " ".join(words)})
    return out


def _listed_by_id(text, ref: str, listed: dict) -> dict[str, set]:
    """`native_listed`'s forms for one page, by line `@ID`."""
    ids = {r["index"]: r["line_id"] for r in text.lines(ref)}
    return {ids[i]: forms for i, forms in listed.get(ref, {}).items() if i in ids}


def _is_listed(tok: str, word: dict, lists: dict, cut: Callable[[str], str]) -> bool:
    """Did the reader list this word as native: whole, on a line it stands on, or as
    its two halves, each on its own line (`Ай-` / `гынто`, 1-116)?"""
    at = [(lists.get(p[3] if len(p) > 3 else None, {}).get(p[0], ()), p[2])
          for p in word["at"]]
    return any(tok in forms for forms, _ in at) or (
        len(at) > 1 and all(cut(chars.strip(EDGE_PUNCT)) in forms for forms, chars in at))


def native_listed(root: Path = Path("."),
                  cut: Callable[[str], str] | None = None) -> dict[str, dict[int, set]]:
    """`{ref: {line index: {stem, …}}}`: the forms each restored page's reading
    listed in `native`, stemmed.

    A *selection* over ratified text, never a spelling: a listed form the restored line
    does not contain selects nothing, and `native_unmatched` says so.
    """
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

    The editor corrected the form, or the reader listed one the text never set. Without
    this it would read as absent from the corpus.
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

    A reference set for a new reading: a near-miss of one of these (one mark off, one base
    letter swapped) is a candidate misspelling, not a new word. A floor that grows with
    ground truth (`native_corpus`), so recompute it.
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

    A prior for a dropped mark, U+0323 under `g` above all (keying_spec.md §5). From
    ground truth so far, not a population estimate.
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


# Categories dropped by `_strip_marks`: Mn is the NFD combining series, Lm/Sk the modifier
# marks that do not combine (U+02CA stress, U+1D4B laryngeal, U+02D9 palatalization,
# U+1D49 onglide). Small caps (ᴀ ᴇ ɪ ʟ) and ɵ are Ll and survive; so does U+0027, a keying
# error inside a form (§2.1) that must stay visible.
_MARK_CATEGORIES = {"Mn", "Lm", "Sk"}


def _strip_marks(tok: str) -> str:
    """`tok`, NFD-normalized, with diacritic/modifier marks removed."""
    tok = unicodedata.normalize("NFD", tok)
    return "".join(c for c in tok if unicodedata.category(c) not in _MARK_CATEGORIES)


def suffix_frequency(root: Path = Path("."),
                     tick: Callable | None = None) -> list[dict]:
    """Weighted suffix frequency (length 2-8) over mark-stripped native forms.

    The evidence for keying_spec.md §5.1's suffix families (`-g̣ɪn`, `-ɪrg̣ɪn`), in which a
    plain `-gin` is presumptively wrong. Marks are stripped so that a stress mark near the
    boundary does not split one suffix into several. From ground truth so far.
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

    `_strip_marks`, so that a mark is not counted as a letter; then the corpus's 12 most
    frequent suffixes, longest match first and one per word, so that the count is of
    stems. From ground truth so far.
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
