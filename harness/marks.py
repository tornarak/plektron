"""Is this batch's character distribution plausible — before a human opens it.

`harness proposal marks`, the per-page issues of `proposal check`, `lexicon conflicts`,
and the ASCII key table a native form is addressed by.

**Four arms, not equally strong:**

`rare`: deterministic. A form whose confusable the corpus almost never sets (bare `g`,
2.8% of Tier-1 `g`). Which contrasts qualify is derived from the prior at run time.

`conflict`: deterministic. One word keyed two ways, in the batch or against the store.

`ratio`: points and never decides, because the marks are lexical, not independent draws.
On `2-036`, 6 Tier-1 records are 3 types, `Pehiˊttin` four of them. So it counts
**types**, and reports a rank against the observed per-page range, never a p-value.

`traps`: the only arm that does not select Tier-1 tokens first. A form keyed with a glyph
outside the inventory (`Ke’rek` for `Keˊrek`) is never selected, so the other three report
a page of nothing, as they would for plain English. This one runs over every token, folds
`detectors.TIER1_TRAPS`, and asks whether the store already holds the result.

**Why it takes several refs.** Most pages carry a handful of Tier-1 types (median 3), too
few for a verdict, so the refs of a batch are pooled. One job adrift is that reader on
that page; *every* job leaning the same way points at the prompt or the keying spec.

**Everything here is measurement and exits 0.** An outlier is a page to re-read, never a
page to correct by ratio.

**The prior is leave-one-out, unconditionally.** After `restore`, a page's ground truth
*is* the adjudicated descendant of its own proposal, so a prior holding the page under
test would compare a proposal against its own output.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable, Collection
from dataclasses import dataclass
from dataclasses import field as dc_field
from functools import lru_cache
from pathlib import Path

from . import keying
from .detectors import (
    EDGE_PUNCT,
    TOKEN,
    bears_inventory,
    native_corpus,
    native_corpus_lines,
    tier2,
)
from .keying import Rules
from .refs import norm_ref

CONFIG = "config/marks.json"


class MarksConfigError(ValueError):
    """A malformed config, raised at load: a contrast silently dropped would report
    nothing, as a clean batch does."""


def config_path(root: Path = Path(".")) -> Path:
    return root / CONFIG


def load_config(root: Path = Path(".")) -> dict:
    """Read and check `config/marks.json`.

    It declares *what to compare and how hard*, never the priors, which come from
    `gt/ocr/` at run time. `expected` must be NFD because the corpus is
    (`keying_spec.md` §1): a precomposed entry would silently match nothing.
    """
    p = config_path(root)
    if not p.exists():
        raise MarksConfigError(f"no marks config at {p} — expected {CONFIG}")
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise MarksConfigError(f"{p}: {e}") from e

    contrasts = cfg.get("contrasts")
    # **Empty only when the file says why**, in `_none`: a notation nobody has measured a
    # contrast for yet. A silently empty list would read as a clean batch.
    none = cfg.get("_none")
    if not isinstance(contrasts, list) or not (
            contrasts or (isinstance(none, str) and none.strip())):
        raise MarksConfigError(f"{p}: 'contrasts' must be a non-empty list, or "
                               "empty with `_none` saying why")
    seen = set()
    for c in contrasts:
        for field in ("name", "expected", "confusable", "position"):
            if not c.get(field):
                raise MarksConfigError(f"{p}: a contrast is missing '{field}': {c!r}")
        if c["name"] in seen:
            raise MarksConfigError(f"{p}: duplicate contrast name {c['name']!r}")
        seen.add(c["name"])
        if c["position"] not in ("any", "initial"):
            raise MarksConfigError(
                f"{p}: position of {c['name']!r} must be 'any' or 'initial', "
                f"not {c['position']!r}")
        if unicodedata.normalize("NFD", c["expected"]) != c["expected"]:
            raise MarksConfigError(
                f"{p}: expected of {c['name']!r} is not NFD — the corpus is "
                "(keying_spec §1), so a precomposed entry would match nothing")
        if len(c["confusable"]) != 1:
            raise MarksConfigError(
                f"{p}: confusable of {c['name']!r} must be one character")
        for field in ("ending", "prefix"):
            v = c.get(field)
            if v is not None and not (isinstance(v, list) and v and all(
                    isinstance(s, str) and s and unicodedata.normalize("NFD", s) == s
                    for s in v)):
                raise MarksConfigError(
                    f"{p}: {field} of {c['name']!r} is a non-empty list of NFD "
                    "strings, or absent")
        if c.get("prefix") is not None and c.get("ending") is None:
            raise MarksConfigError(
                f"{p}: prefix of {c['name']!r} scopes an ending, so it needs one")
    for field, kind in (("rare_max_pct", float), ("min_types", int)):
        v = cfg.get(field)
        if not isinstance(v, kind) or isinstance(v, bool) or v <= 0:
            raise MarksConfigError(f"{p}: '{field}' must be a positive {kind.__name__}")
    sb = cfg.get("stem_boundary")
    if sb is not None and not (isinstance(sb, str) and len(sb) == 1):
        raise MarksConfigError(f"{p}: 'stem_boundary' is one character, or absent")
    return cfg


def stem(token: str, root: Path = Path(".")) -> str:
    """`token` without the prose ending its text's `stem_boundary` marks off.

    The 1900 *Materials* print `’` between a native stem and its Russian case ending
    (`Ајӈан̀ва́т’омъ`, `Ајӈан̀ва́т’а`). The stem is what is native, and what the lexicon
    keys.

    **Only a prose ending is cut**: everything after the boundary must be letters of the
    text's prose alphabet, or the token stays whole. Every reader of a native form must
    go through this or `stemmer`: the corpus walk, a proposal's `native` list, the
    near-miss check and the review statuses.
    """
    return stemmer(root)(token)


#: An English possessive in the print's own apostrophe, U+2019 then `s`, at a
#: token's end. Never Tier-1 notation (keying spec §3), so never part of a form.
_CURLY_POSSESSIVE = re.compile("\u2019s$")


def prose_cut(root: Path = Path(".")) -> Callable[[str], str]:
    """A token without the English the print attached to it, in every text: the curly `’s`
    of `Kereˊtkun’s`, and the half of `keˊlᴇ-husband` that a row of
    `rulings/languages/compounds.md` names as not native.

    **One cut for every reader of a native form**: `tier1_terms` draws the page's spans
    with it and `stemmer` gives it to the corpus walk the lexicon is built from, and the
    two must agree."""
    from .rulings import compounds

    native = compounds(root)

    def cut(token: str) -> str:
        return native.get(token, None) or _CURLY_POSSESSIVE.sub("", token)
    return cut


def stemmer(root: Path = Path(".")) -> Callable[[str], str]:
    """`stem`, with the text's boundary and prose alphabet read once, for a caller
    stemming every token of a corpus. `prose_cut` first, in every text."""
    pc = prose_cut(root)
    try:
        sb = load_config(root).get("stem_boundary")
    except MarksConfigError:
        sb = None
    if not sb:
        return pc
    letters = frozenset().union(*keying.rules(root).prose_alphabet.values())

    def cut(token: str) -> str:
        token = pc(token)
        if sb not in token:
            return token
        head, _, tail = token.rpartition(sb)
        base = "".join(c for c in tail if not unicodedata.category(c).startswith("M"))
        return head if head and base and all(c in letters for c in base) else token
    return cut


EXEMPT = "config/marks_exempt.json"


def exempt_path(root: Path = Path(".")) -> Path:
    return root / EXEMPT


def load_exemptions(root: Path = Path(".")) -> list[dict]:
    """Folds a human has ruled the book's own inconsistency, scoped to pages.

    The book does set some words two ways: `2-030`'s `neˊlyiᵋ`/`neˊlyɪᵋ`, both read
    against the raster and both faithful.

    **Scoped to a fold *and* the refs it was ruled on**, never a fold alone, which would
    silence the same word mis-keyed on a page nobody has examined. **`note` is required**:
    without one a ruling cannot be told from a silenced complaint. An absent file is no
    exemptions.
    """
    p = exempt_path(root)
    if not p.exists():
        return []
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise MarksConfigError(f"{p}: {e}") from e
    if not isinstance(doc, list):
        raise MarksConfigError(f"{p}: must be a list of "
                               "{fold, refs, note} entries")
    out = []
    for e in doc:
        if not isinstance(e, dict):
            raise MarksConfigError(f"{p}: entry is not an object: {e!r}")
        for field in ("fold", "refs", "note"):
            if not e.get(field):
                raise MarksConfigError(
                    f"{p}: an entry is missing '{field}': {e!r}"
                    + ("  — the reason is the record, and an entry without one "
                       "cannot be told from a silenced complaint"
                       if field == "note" else ""))
        if not isinstance(e["refs"], list):
            raise MarksConfigError(f"{p}: 'refs' must be a list: {e!r}")
        out.append({"fold": _nfd(e["fold"]),
                    "refs": {norm_ref(r) for r in e["refs"]},
                    "note": e["note"]})
    return out


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def is_medial(token: str, i: int, rules: Rules) -> bool:
    """Is position `i` word-medial: preceded by a letter, a mark, or a Tier-1 token's hyphen?

    `detectors.MEDIAL_CAPS`'s predicate for any glyph; `test_proposal_marks.py` holds the
    two in step.

    **Position decides whether a case is contentious at all.** Word-medially an ASCII cap
    is almost never right (2 against 509 small caps), and MEDIAL_CAPS says so.
    Word-initially both are ordinary (`Alaˊyon`, `ɪnp-luˊwleñ-yiˊᵋlhɪn`), and frequency is
    the only evidence.

    **A hyphen inside a Tier-1 token is word-internal**, so the `L` of `Hɪtoˊ-Lap`
    (2-040) is medial. In English a hyphen joins two words (`Baffin-Land`), and only an
    inventory glyph in the token tells the two apart: see `detectors.HYPHEN_MEDIAL_CAPS`.
    """
    if i <= 0:
        return False
    prev = token[i - 1]
    if prev.isalpha() or unicodedata.combining(prev) != 0:
        return True
    return prev == "-" and any(c in rules.inventory for c in token)


def _find(token: str, needle: str, position: str, rules: Rules,
          c: dict | None = None) -> list[int]:
    """Indices where `needle` occurs, filtered by the contrast's position scope,
    and by its `ending` (and `prefix`) where it declares one."""
    out, start = [], 0
    while (i := token.find(needle, start)) != -1:
        if (position == "any" or not is_medial(token, i, rules)) and (
                c is None or _in_ending(token, i + len(needle), c)):
            out.append(i)
        start = i + 1
    return out


#: What ends a word for an `ending`: the token's end, a compound's hyphen, the
#: stem boundary before a Russian case ending (`Ајӈан̀ва́т’а`).
_WORD_END = "-’"


def _bare(s: str) -> str:
    return "".join(ch for ch in s if not unicodedata.combining(ch)).casefold()


def _in_ending(token: str, j: int, c: dict) -> bool:
    """Is the letter just before `j` in the scope of `c`'s `ending`: followed by one of
    its strings and then the word's end, and where `c` has a `prefix`, in a word opening
    with one? A contrast with no `ending` is unscoped. Marks are dropped on both sides:
    `-ӄӓј` and `-ӄај` are one ending where the question is the letter before it (`ђ`/`ӄ`,
    the 1900 *Materials*)."""
    endings = c.get("ending")
    if not endings:
        return True
    rest = token[j:]
    cut = min((rest.find(ch) for ch in _WORD_END if ch in rest), default=len(rest))
    if _bare(rest[:cut]) not in {_bare(e) for e in endings}:
        return False
    prefixes = c.get("prefix")
    if not prefixes:
        return True
    head = token[:j]
    start = max(head.rfind(ch) for ch in _WORD_END) + 1
    return any(_bare(head[start:]).startswith(_bare(p)) for p in prefixes)


def sites(token: str, c: dict, rules: Rules) -> tuple[list[int], list[int]]:
    """(expected sites, *bare* confusable sites) for one contrast in one token.

    A confusable site is bare only when it is not the head of an expected match. `g̣` is
    `g` + U+0323, so a naive count would find a bare `g` in every dotted one, pull the
    share toward 50%, and silently switch the `rare` arm off for that contrast.
    """
    exp = _find(token, c["expected"], c["position"], rules, c)
    covered = set(exp) if c["expected"].startswith(c["confusable"]) else set()
    conf = [i for i in _find(token, c["confusable"], c["position"], rules, c)
            if i not in covered]
    return exp, conf


def fold(token: str, contrasts: list[dict]) -> str:
    """Collapse every contrast axis, then casefold — the `conflict` bucket key.

    Two spellings of one word land in one bucket; they are *a conflict* only if the
    casefolded spellings inside it differ:

        neˊlyiᵋ / neˊlyɪᵋ    -> bucket neˊlyiᵋ; casefolds differ  -> conflict
        äˊmmê  / Äˊmmê      -> bucket äˊmmê;  casefolds equal    -> suppressed
        Iᵋplɪˊlɪ / ɪᵋplɪˊlɪ  -> bucket iᵋpliˊli; casefolds differ -> conflict

    Casefolding is safe because U+026A has no case mapping: it hides a difference of
    capitals and never `I`/`ɪ` (`Iᵋplɪˊlɪ`, 1-101).

    Longest `expected` first, so `g` + U+0323 is collapsed as a unit before any
    single-character axis can strand its combining mark.
    """
    t = token
    # An ending-scoped contrast is about one position, and a global collapse
    # would bucket two words that differ anywhere in that letter.
    for c in sorted((c for c in contrasts if not c.get("ending")),
                    key=lambda c: -len(c["expected"])):
        t = t.replace(c["expected"], c["confusable"])
    return t.casefold()


#: The key table, a text's or else its workspace's, read whole (`layout.shared`).
HANDLE = "config/handle.json"

#: An injective table's grammar (`docs/multitext.md`, the key table). A letter token
#: is an ASCII letter, or one followed by `_` and at most one digit; a mark token is
#: one of these characters. The two sets and the passthrough are disjoint, which is
#: what makes a key parse one way only.
MARK_TOKENS = "'.:~)=^*+"
_LETTER_TOKEN = re.compile(r"[A-Za-z](?:_[0-9]?)?")


@dataclass(frozen=True)
class HandleTable:
    """How a text's native forms are addressed in ASCII: `{codepoint: token}`.

    `passthrough` is the characters that stand for themselves: `"ascii"` for every ASCII
    character, which no injective table may claim, else an explicit string (*The
    Chukchee*'s ASCII letters, hyphen and `!`; the *Materials*' hyphen and digits, so a
    Latin `l` and a Cyrillic `л` never share a key). `inverse` is filled only for an
    injective table, derived from `tokens`.
    """

    tokens: dict[str, str]
    passthrough: str
    injective: bool
    path: str = ""
    inverse: dict[str, str] = dc_field(default_factory=dict)
    #: `{letter: its class's representative}`, casefolded, for the near-miss
    #: reduction (`reduction`). Empty for a table that declares no `reduce`.
    classes: dict[str, str] = dc_field(default_factory=dict)
    reduces: bool = False
    #: Letters a layer has been seen to drop outright, casefolded (`reduce`'s
    #: `dropped`). A confusion class cannot merge a letter that is not there, so
    #: `dropped_reductions` takes these out of a ratified form instead.
    dropped: frozenset[str] = frozenset()

    def passes(self, ch: str) -> bool:
        return ch.isascii() if self.passthrough == "ascii" else ch in self.passthrough


class HandleTableError(ValueError):
    """A key table that cannot be read, or claims an injectivity it lacks."""


def _check_injective(tokens: dict[str, str], passthrough: str, where: str,
                     own_inventory: frozenset[str]) -> dict[str, str]:
    """The checks an injective table must pass; returns the inverse.

    Each entry is one token of the grammar, no two codepoints share a token, a case pair
    keys to one token in the two cases, and every letter of the text's own inventory has
    a token. Together these make `handle_key` one-to-one and `form_from_key` its inverse.

    **The passthrough may hold only what no token could be confused with.** An ASCII
    letter may stand for itself only when no token is that bare letter; a digit only when
    no token ends in a bare `_`, or `ɪ` then `1` would read as `i_1`.

    A combining mark takes a mark token; anything else may take either, since `ˊ` U+02CA
    and `ᵋ` U+1D4B are both modifier letters, one a stress mark and one a vowel.
    """
    if passthrough == "ascii":
        raise HandleTableError(f"{where}: an injective table cannot pass every ASCII "
                               "character through: a marker would then share its "
                               "key with the character it is spelled with")
    bare = {tok for tok in tokens.values() if len(tok) == 1 and tok.isalpha()}
    trailing = any(tok.endswith("_") for tok in tokens.values())
    bad = [c for c in passthrough
           if c == "_" or c in MARK_TOKENS or not c.isascii()
           or (c.isalpha() and c in bare) or (c.isdigit() and trailing)]
    if bad:
        raise HandleTableError(f"{where}: passthrough holds {bad}, which the token "
                               "grammar uses or cannot spell")
    inverse: dict[str, str] = {}
    for ch, tok in tokens.items():
        is_mark_tok = len(tok) == 1 and tok in MARK_TOKENS
        combining = unicodedata.category(ch).startswith("M")
        ok = is_mark_tok if combining \
            else (is_mark_tok or bool(_LETTER_TOKEN.fullmatch(tok)))
        if not ok:
            kind = "a mark token" if combining else "a letter or mark token"
            raise HandleTableError(f"{where}: U+{ord(ch):04X} keys to {tok!r}, which "
                                   f"is not {kind} of the grammar")
        if tok in inverse:
            raise HandleTableError(
                f"{where}: U+{ord(inverse[tok]):04X} and U+{ord(ch):04X} both key to "
                f"{tok!r}; an injective table names each codepoint once")
        inverse[tok] = ch
    for ch, tok in tokens.items():
        for other in {ch.upper(), ch.lower()} - {ch}:
            if len(other) != 1 or other not in tokens:
                continue
            want = tok[0].upper() + tok[1:] if other == ch.upper() \
                else tok[0].lower() + tok[1:]
            if tokens[other] != want:
                raise HandleTableError(
                    f"{where}: {ch!r} keys to {tok!r} but its case pair {other!r} to "
                    f"{tokens[other]!r}; a case pair differs in the token's case alone")
    missing = sorted(c for c in own_inventory if c not in tokens)
    if missing:
        raise HandleTableError(f"{where}: the text's inventory holds "
                               f"{[f'U+{ord(c):04X}' for c in missing]} with no token")
    return inverse


def handle_table(root: Path = Path(".")) -> HandleTable:
    """The key table for the text at `root`. Cached per file state."""
    from .layout import shared
    p = shared(Path(root), HANDLE)
    if not p.exists():
        raise HandleTableError(f"no {HANDLE} at {root} or its workspace: a form is "
                               "addressed by a declared table, never a default")
    own = _own_inventory(Path(root).resolve())
    return _handle_table(str(p), p.stat().st_mtime_ns, own)


def _own_inventory(root: Path) -> frozenset[str]:
    """The inventory members this text's own keying layer adds, not its workspace's."""
    rules = keying.rules(root)
    return frozenset(p[1] for p, tier in rules.origin.items()
                     if p[0] == "inventory" and tier.startswith("text"))


@lru_cache(maxsize=16)
def _handle_table(path: str, _mtime: int, own_inventory: frozenset[str]) -> HandleTable:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise HandleTableError(f"{path}: not JSON: {e}") from None
    tokens = doc.get("tokens")
    if not isinstance(tokens, dict) or not tokens:
        raise HandleTableError(f"{path}: no `tokens`")
    for ch, tok in tokens.items():
        if len(ch) != 1 or not (isinstance(tok, str) and tok and tok.isascii()):
            raise HandleTableError(f"{path}: tokens[{ch!r}] = {tok!r}; a token maps one "
                                   "codepoint to a non-empty ASCII string")
    passthrough = doc.get("passthrough")
    if not isinstance(passthrough, str):
        raise HandleTableError(f"{path}: `passthrough` is \"ascii\" or the characters "
                               "that stand for themselves")
    injective = doc.get("injective")
    if not isinstance(injective, bool):
        raise HandleTableError(f"{path}: `injective` must be stated, true or false")
    inverse = (_check_injective(tokens, passthrough, path, own_inventory)
               if injective else {})
    classes = _reduce_classes(doc.get("reduce"), path)
    return HandleTable(tokens=dict(tokens), passthrough=passthrough,
                       injective=injective, path=path, inverse=inverse,
                       classes=classes, reduces=doc.get("reduce") is not None,
                       dropped=_dropped(doc.get("reduce"), path))


def _dropped(spec, path: str) -> frozenset[str]:
    """`reduce.dropped`: `[{letters, why}]`, each letter one a layer omits."""
    groups = spec.get("dropped") if isinstance(spec, dict) else None
    if groups is None:
        return frozenset()
    if not isinstance(groups, list):
        raise HandleTableError(f"{path}: `reduce.dropped` is a list")
    out: set[str] = set()
    for g in groups:
        letters = g.get("letters") if isinstance(g, dict) else None
        if not (isinstance(letters, str) and letters and str(g.get("why", "")).strip()):
            raise HandleTableError(f"{path}: a dropped entry is `letters` and a "
                                   "`why`, its attestation")
        out.update(unicodedata.normalize("NFD", c).casefold() for c in letters)
    return frozenset(out)


def _reduce_classes(spec, path: str) -> dict[str, str]:
    """The confusion classes, closed transitively: `{letter: representative}`.

    Each class names letters a reader or a layer has been seen to confuse, with its
    attestation. Two classes sharing a letter are one class.

    A member is one codepoint after NFD, or a letter with one mark that is a letter of
    its own (`й`, `и` + breve, confused with `ј`): `reduction` drops marks, so otherwise
    `й` would reduce to `и`, which nobody confuses with `ј`.
    """
    if spec is None:
        return {}
    groups = spec.get("classes") if isinstance(spec, dict) else None
    if not isinstance(groups, list) or not groups:
        raise HandleTableError(f"{path}: `reduce` holds `classes`, a non-empty list")
    parent: dict[str, str] = {}

    def find(c: str) -> str:
        while parent.setdefault(c, c) != c:
            c = parent[c]
        return c
    for g in groups:
        letters = g.get("letters") if isinstance(g, dict) else None
        if not (isinstance(letters, str) and len(letters) >= 2
                and str(g.get("why", "")).strip()):
            raise HandleTableError(f"{path}: a reduce class is `letters` (two or "
                                   "more) and a `why`, its attestation")
        norm: list[str] = []
        for c in unicodedata.normalize("NFD", letters).casefold():
            if _is_mark(c) and norm and len(norm[-1]) == 1 and not _is_mark(norm[-1]):
                norm[-1] += c
            else:
                norm.append(c)
        if any(_is_mark(c[0]) or len(c) > 2 for c in norm) or len(norm) < 2:
            raise HandleTableError(f"{path}: reduce class {letters!r} holds a letter "
                                   "that is not one codepoint, or one letter and "
                                   "one mark, after NFD")
        for c in norm[1:]:
            parent[find(c)] = find(norm[0])
    return {c: min(d for d in parent if find(d) == find(c)) for c in parent}


def _is_mark(c: str) -> bool:
    return unicodedata.category(c).startswith("M")


def reduction(form: str, table: HandleTable) -> str:
    """`form` as the near-miss check compares it: casefolded, every combining mark
    dropped, every letter mapped to its confusion class.

    **Independent of the key's spelling**, whose letters follow sound and say nothing
    about what a reader confuses (`с`, `ш` and `щ` share a key letter). Accents are
    dropped because losing one is the commonest slip. A class member that is a letter and
    a mark (`й`) is matched before its mark is dropped.
    """
    out = []
    s = unicodedata.normalize("NFD", form).casefold()
    for i, c in enumerate(s):
        if _is_mark(c):
            continue
        j, rep = i + 1, None
        while j < len(s) and _is_mark(s[j]):
            if (rep := table.classes.get(c + s[j])) is not None:
                break
            j += 1
        out.append(rep if rep is not None else table.classes.get(c, c))
    return "".join(out)


#: The most droppable letters a form may hold and still have every subset of them tried
#: (at most 15). Past it, each one alone and all at once. A guard against 2^n, not measured.
DROPPED_SUBSETS_MAX = 4


def dropped_reductions(form: str, table: HandleTable) -> set[str]:
    """`reduction(form)` with `table.dropped` letters taken out first: what a layer that
    lost some of them reads, reduced. Empty for a form holding none. For the *ratified*
    side only: a letter the query does have is never removed from it.

    **Each subset, not only all at once**, because a layer drops the letter in one place
    and keeps it in another: `Lýмны` for `Lѵ́мӈыl`, the final tall l gone and the initial
    capital kept."""
    from itertools import combinations
    nfd = unicodedata.normalize("NFD", form)
    at = [i for i, c in enumerate(nfd) if c.casefold() in table.dropped] \
        if table.dropped else []
    if not at:
        return set()
    if len(at) <= DROPPED_SUBSETS_MAX:
        cuts = [set(s) for n in range(1, len(at) + 1) for s in combinations(at, n)]
    else:
        cuts = [{i} for i in at] + [set(at)]
    return {reduction("".join(c for i, c in enumerate(nfd) if i not in cut), table)
            for cut in cuts}


def form_from_key(key: str, table: HandleTable) -> str:
    """The form an injective table's key spells: `handle_key`'s exact inverse.

    **For validation, never for expanding a reader's handle**: `lookup.expand` resolves a
    key only against ratified forms, and decoding one here would pass unratified glyphs
    off as the corpus's. Refuses a token the table does not hold, a `_` after no letter,
    and any table that is not injective.
    """
    if not table.injective:
        raise HandleTableError(f"{table.path}: not injective, so a key has no single "
                               "form to decode to")
    out, i = [], 0
    while i < len(key):
        c = key[i]
        if "a" <= c.lower() <= "z":
            if key[i + 1:i + 2] == "_":
                tok = key[i:i + 3] if key[i + 2:i + 3].isdigit() else key[i:i + 2]
            elif c not in table.inverse and table.passes(c):
                out.append(c)
                i += 1
                continue
            else:
                tok = c
        elif c in MARK_TOKENS:
            tok = c
        elif table.passes(c):
            out.append(c)
            i += 1
            continue
        else:
            raise ValueError(f"{key!r}: {c!r} at {i} is no token of {table.path}")
        if tok not in table.inverse:
            raise ValueError(f"{key!r}: {tok!r} names no character in {table.path}")
        out.append(table.inverse[tok])
        i += len(tok)
    return "".join(out)


def handle_key(token: str, table: HandleTable) -> str:
    """The typed handle for one form: the passthrough as itself, the rest marked.

    **A plain-ASCII key would teach the reader the wrong glyph**: `kavralit` asserts an
    `i` that is not there. Every non-ASCII character therefore leaves a visible marker,
    and the key cannot be read back as a spelling.

        Kuluˊči            -> kulu'c^i
        Kavraˊlɪt          -> kavra'li_t
        Notaˊs˙qa-vaˊɪrg̣ɪn -> nota's*qa-va'i_rg.i_n

    **This is not `fold` and must not be**: `Čeˊwɪn` and `Čeˊwin` are one bucket there and
    two keys here. The ambiguity refusal lives on the bucket, so a precise key into a
    contested one is refused all the same, and a reader cannot settle a live conflict by
    spelling one side exactly.

    U+002D passes through, since the book distinguishes forms by it. U+0027 does not: in a
    key `'` *is* the stress marker, so a form carrying one (a trap, `keying_spec.md` §3) is
    unkeyable rather than keyed as the stressed form it imitates. Case passes through too:
    lowercasing would collide `Aiˊwan` with `aiˊwan`, and case is legible at any zoom.

    Raises on a character the table does not reach: a silent pass-through would let a new
    inventory glyph produce keys that read as spellings.
    """
    out = []
    for ch in unicodedata.normalize("NFD", token):
        if ch in table.tokens:
            out.append(table.tokens[ch])
        elif table.passes(ch):
            out.append(ch)
        else:
            raise ValueError(
                f"no handle marker for U+{ord(ch):04X} in {token!r} — add it to "
                f"{table.path or HANDLE} beside the inventory member it belongs to")
    return "".join(out)


def trap_hits(path: Path, known: dict[str, list[str]], rules: Rules) -> list[dict]:
    """Tokens keyed with a trap glyph that become a known native form once folded.

    Runs over *every* token, not the native ones: see `traps` in the module docstring.

    `known` is `{casefolded native form: [refs]}`, built once per run by the caller.
    Casefolded on both sides, since a word may open a sentence on one page and not on
    another. `candidate` is the token's own folding, in its own case.
    """
    doc = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for idx, rec in sorted(doc.get("lines", {}).items(), key=lambda kv: int(kv[0])):
        text = _nfd(rec.get("text", ""))
        for m in TOKEN.finditer(text):
            tok = m.group().strip(EDGE_PUNCT)
            if not tok or not any(c in rules.tier1_traps for c in tok):
                continue
            folded = _nfd("".join(rules.tier1_traps.get(c, c) for c in tok))
            if folded == tok:
                continue
            refs = known.get(folded.casefold())
            if refs:
                out.append({"line": idx, "token": tok, "candidate": folded,
                            "seen": len(refs), "refs": " ".join(sorted(set(refs))[:4])})
    return out


def page_tokens(path: Path, rules: Rules) -> list[tuple[str, str]]:
    """(line index, NFD token) for the Tier-1 tokens in a proposal or decision.

    Selection must stay `detectors.native_corpus`'s, or the batch and the prior are two
    populations and a share between them means nothing.

    It inherits that function's floor: a native token carrying no mark is invisible, so
    **a reading degraded all the way to ASCII contributes zero tokens and the arms that
    select go silent on it**. That is why `marks` reports a `pages` row per ref whether or
    not it found anything.
    """
    doc = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for idx, rec in sorted(doc.get("lines", {}).items(), key=lambda kv: int(kv[0])):
        text = _nfd(rec.get("text", ""))
        for m in TOKEN.finditer(text):
            tok = m.group().strip(EDGE_PUNCT)
            # The prior's own selection, `tier2` (Cyrillic) excluded there too: see
            # `detectors.bears_inventory`.
            if tok and not tier2(tok, rules) and bears_inventory(tok, rules):
                out.append((idx, tok))
    return out


def _axis_counts(tokens, contrast, rules: Rules) -> tuple[int, int]:
    """(expected occurrences, confusable occurrences) under the position scope."""
    exp = conf = 0
    for tok in tokens:
        e, f = sites(tok, contrast, rules)
        exp += len(e)
        conf += len(f)
    return exp, conf


#: Emitted in every report. Its counts are written by hand: re-measure when they drift.
PRIOR_NOTE = ("gt/ocr/ minus the refs under test — 476 pages, median 3 Tier-1 "
              "types. The earliest pages were selected for density and the "
              "densest are still in it (range 1 to 56), so it leans dense at the "
              "top; it is no longer a prior about dense pages only")


def _conflicts(batch: dict, prior: dict, contrasts: list[dict]) -> list[dict]:
    """One word, two spellings — across the batch and the store together.

    **Scoped to folds the batch touches**: at least one variant must come from the refs
    under test. The store's own inconsistencies are `gt_conflicts`'.

    `in_batch` is `true` when the batch alone carries both spellings, `false` when the
    second witness is adjudicated ground truth.
    """
    # (fold -> form -> ref -> line indices)
    buckets: dict[str, dict[str, dict[str, list[str]]]] = {}
    for ref, toks in batch.items():
        for idx, tok in toks:
            (buckets.setdefault(fold(tok, contrasts), {})
                    .setdefault(tok, {}).setdefault(ref, []).append(idx))
    store: dict[str, dict[str, set[str]]] = {}
    for ref, toks in prior.items():
        for tok in toks:
            store.setdefault(fold(tok, contrasts), {}).setdefault(tok, set()).add(ref)

    out = []
    for key, forms in sorted(buckets.items()):
        store_forms = store.get(key, {})
        # Compared casefolded: see `fold`'s docstring for the worked cases.
        spellings = {t.casefold() for t in forms} | {t.casefold() for t in store_forms}
        if len(spellings) < 2:
            continue
        nfc = lambda s: unicodedata.normalize("NFC", s)  # noqa: E731
        rows = []
        for form, refs in sorted(forms.items()):
            for ref, idxs in sorted(refs.items()):
                rows.append({"form": nfc(form), "source": "batch", "ref": ref,
                             "lines": ",".join(sorted(idxs, key=int)),
                             "count": len(idxs)})
        for form, refs in sorted(store_forms.items()):
            for ref in sorted(refs):
                # `native_corpus` yields no line indices, so the cell stays empty;
                # `harness ocr lines REF` is where that side is looked up.
                rows.append({"form": nfc(form), "source": "store", "ref": ref,
                             "lines": "", "count": 0})
        for r in rows:
            out.append({"fold": nfc(key), **r,
                        "in_batch": len({t.casefold() for t in forms}) > 1})
    return out


def _apply_exemptions(rows: list[dict], exemptions: list[dict]) -> list[dict]:
    """Mark the ruled rows with their note; never drop them, or a wrong ruling would be
    invisible."""
    for r in rows:
        for e in exemptions:
            if _nfd(r["fold"]) == e["fold"] and r["ref"] in e["refs"]:
                r["exempt"], r["note"] = True, e["note"]
                break
        else:
            r["exempt"], r["note"] = False, ""
    return rows


def _stale_exemptions(rows: list[dict], exemptions: list[dict],
                      under_test: set[str]) -> list[dict]:
    """Entries that matched nothing on a page this run actually looked at.

    Scoped to `under_test`: only a ref that *was* read and does not carry the conflict
    says the ruling has outlived what it ruled on.
    """
    hit = {(_nfd(r["fold"]), r["ref"]) for r in rows}
    out = []
    for e in exemptions:
        live = e["refs"] & under_test
        if live and not any((e["fold"], r) in hit for r in live):
            out.append({"fold": unicodedata.normalize("NFC", e["fold"]),
                        "refs": " ".join(sorted(live)), "note": e["note"]})
    return out


def _rare(batch: dict, prior_tokens: list[str], contrasts: list[dict],
          rare_max: float, rules: Rules) -> list[dict]:
    """Occurrences of a form whose confusable the corpus almost never sets.

    **Which contrasts this arm can reach is derived, never declared**: those whose
    confusable sits at or under `rare_max` percent of its axis. Bare `g` at 2.8%
    qualifies; plain `i` at ~40% never can, and is left to `ratio` and `conflict`.

    One row per `(ref, form)` carrying a count, because a keyer repeats a slip along a
    page: four rows would read as four independent signals.

    `corpus_pct` is *occurrence*-level, unlike `ratio`'s type-level `prior_pct`. Never
    quote it in `keying_spec.md` §5, which cites the verb and not a number.
    """
    out = []
    for c in contrasts:
        exp_n, conf_n = _axis_counts(prior_tokens, c, rules)
        axis_n = exp_n + conf_n
        if not axis_n:
            continue
        conf_pct = round(100 * conf_n / axis_n, 1)
        if conf_pct > rare_max:
            continue
        for ref, toks in batch.items():
            forms: dict[str, list[str]] = {}
            for line, tok in toks:
                if sites(tok, c, rules)[1]:
                    forms.setdefault(tok, []).append(line)
            for tok, lines in sorted(forms.items()):
                out.append({
                    "ref": ref, "form": unicodedata.normalize("NFC", tok),
                    "count": len(lines), "lines": " ".join(lines),
                    "position": c["position"], "corpus_pct": conf_pct,
                    "corpus_n": axis_n, "spec": c.get("spec", ""),
                    "expected": c["expected"], "confusable": c["confusable"],
                    "ending": " ".join(c.get("ending") or ())})
    return out


def _ratio_rows(c: dict, batch: dict, prior: dict, min_types: int,
                rules: Rules) -> list[dict]:
    """Expected-form share, in **types**, against the leave-one-out prior.

    Types and ranks, for the reason in the module docstring. A type counts once toward
    each side it contains, so `miluteˊmkɪn` is one type on each side of the axis.

    `outside` is a **rank** against the band, never a p-value. It reads `?` where no
    verdict was computed; blank means inside the band.

    **`ALL` is the refs the caller passed, pooled**, emitted only when there is more than
    one. Read the per-ref rows against `ALL`, and `ALL` against `prior_pct`: one job
    adrift is that reader on that page, while `ALL` parting from the prior points at the
    prompt or the keying spec.

    The band is the **per-page** spread over ground-truth pages clearing `min_types`. A
    pooled share varies less than a page's, so `ALL` falling outside it is a strong
    signal. `band_n` says how many pages it was drawn from, which may be few.

    `prior_pct` is the whole prior pooled, by the same type-level rule as `expected_pct`.
    """
    def share(tokens) -> tuple[int, int]:
        types = set(tokens)
        exp = sum(1 for t in types if sites(t, c, rules)[0])
        conf = sum(1 for t in types if sites(t, c, rules)[1])
        return exp, conf

    def pct(tokens) -> tuple[float, int]:
        e, f = share(tokens)
        n = e + f
        return (round(100 * e / n, 1) if n else 0.0), n

    prior_pct, _ = pct([t for toks in prior.values() for t in toks])
    band = []
    for toks in prior.values():
        p, n = pct(toks)
        if n >= min_types:
            band.append(p)
    lo = round(min(band), 1) if band else 0.0
    hi = round(max(band), 1) if band else 0.0

    scopes = [(ref, [t for _, t in toks]) for ref, toks in batch.items()]
    if len(batch) > 1:
        scopes.append(("ALL", [t for toks in batch.values() for _, t in toks]))

    rows = []
    for scope, tokens in scopes:
        p, n = pct(tokens)
        if scope != "ALL" and n < min_types and len(batch) > 1:
            continue
        outside = "?" if (n < min_types or len(band) < 2) else (
            "low" if p < lo else "high" if p > hi else "")
        rows.append({"scope": scope, "contrast": c["name"],
                     "position": c["position"], "types": n,
                     "expected_pct": p, "prior_pct": prior_pct,
                     "gt_min_pct": lo, "gt_max_pct": hi,
                     "band_n": len(band), "outside": outside})
    return rows


def _source_path(ref: str, root: Path, decisions: bool) -> Path:
    from .paths import decisions_path, proposal_path

    return decisions_path(ref, root) if decisions else proposal_path(ref, root)


def marks(refs: list[str], root: Path = Path("."), decisions: bool = False,
          min_types: int | None = None, rare_max: float | None = None,
          tick: Callable | None = None) -> dict:
    """Character-distribution check over a batch of proposals. Never gates.

    `decisions=True` reads `decision.json` instead, the last state before `restore`
    writes. See the module docstring for the four arms and the leave-one-out prior.
    """
    cfg = load_config(root)
    contrasts = cfg["contrasts"]
    rare_max = cfg["rare_max_pct"] if rare_max is None else rare_max
    min_types = cfg["min_types"] if min_types is None else min_types
    rules = keying.rules(root)

    refs = [norm_ref(r) for r in refs]
    under_test = set(refs)

    batch: dict[str, list[tuple[str, str]]] = {}
    pages = []
    for ref in refs:
        p = _source_path(ref, root, decisions)
        if not p.exists():
            raise FileNotFoundError(
                f"no {'decision' if decisions else 'proposal'} for {ref} at {p}")
        toks = page_tokens(p, rules)
        batch[ref] = toks
        pages.append({"ref": ref, "source": str(p.relative_to(root))
                      if p.is_relative_to(root) else str(p),
                      "tokens": len(toks), "types": len({t for _, t in toks})})

    # Leave-one-out, unconditionally: see the module docstring. The corpus is walked once,
    # for the `prior` and for the `known` table below.
    corpus = native_corpus(root, tick)
    prior: dict[str, list[str]] = {}
    for ref, tok in corpus:
        if ref not in under_test:
            prior.setdefault(ref, []).append(_nfd(tok))
    prior_tokens = [t for toks in prior.values() for t in toks]

    rare = _rare(batch, prior_tokens, contrasts, rare_max, rules)
    ratio = [r for c in contrasts for r in _ratio_rows(c, batch, prior, min_types, rules)]

    # **Not leave-one-out**, unlike the other arms: this one asks whether the word is held
    # already, so a sibling page in the same batch is a good witness.
    known: dict[str, list[str]] = {}
    for ref, tok in corpus:
        known.setdefault(_nfd(tok).casefold(), []).append(ref)
    for ref in refs:
        for tok in {t for _, t in batch[ref]}:
            known.setdefault(tok.casefold(), []).append(ref)
    traps = [{"ref": ref, **hit}
             for ref in refs
             for hit in trap_hits(_source_path(ref, root, decisions), known, rules)]

    # No exemptions on this side: a proposal is a **record of what a reader wrote**, so a
    # conflict here is the measurement. Exemptions belong to `lexicon conflicts`, over
    # ground truth, where a fold can be the book's own inconsistency.
    return {"refs": " ".join(refs),
            "source": "decisions" if decisions else "proposals",
            "prior_pages": len(prior), "prior_note": PRIOR_NOTE,
            "pages": pages, "rare": rare, "traps": traps,
            "conflict": _conflicts(batch, prior, contrasts), "ratio": ratio}


def gt_conflicts(root: Path = Path("."),
                 tick: Callable | None = None) -> dict:
    """One word spelled two ways in **ground truth** — the corpus-wide arm.

    A conflict in a proposal records a **reader's** disagreement; one in `gt/ocr/` is a
    claim about the **corpus**, either a keying slip to repair or the book setting one
    word two ways. Only the second can be ruled on, in `config/marks_exempt.json`.

    Over `gt/ocr/` alone, never a machine-read page, whose spellings nobody keyed. Exempt
    rows are **kept and flagged**, never dropped; `stale_exemptions` lists the entries
    whose conflict does not occur.
    """
    contrasts = load_config(root)["contrasts"]
    exemptions = load_exemptions(root)

    buckets: dict[str, dict[str, dict[str, list[str]]]] = {}
    read = set()
    for ref, idx, tok in native_corpus_lines(root, tick):
        read.add(ref)
        tok = _nfd(tok)
        (buckets.setdefault(fold(tok, contrasts), {})
                .setdefault(tok, {}).setdefault(ref, []).append(idx))

    rows = []
    for key, forms in sorted(buckets.items()):
        # Casefolded: see `fold`.
        if len({t.casefold() for t in forms}) < 2:
            continue
        for form, refs in sorted(forms.items()):
            for ref, idxs in sorted(refs.items()):
                rows.append({"fold": unicodedata.normalize("NFC", key),
                             "form": unicodedata.normalize("NFC", form),
                             "ref": ref, "lines": ",".join(sorted(idxs, key=int)),
                             "count": len(idxs)})
    rows = _apply_exemptions(rows, exemptions)
    return {"store": "gt/ocr", "pages_read": len(read),
            "pages_with_a_conflict": len({r["ref"] for r in rows}),
            "folds": len({r["fold"] for r in rows}),
            "exempt_rows": sum(1 for r in rows if r["exempt"]),
            "conflict": rows,
            # Scoped to the pages read, not to the pages with a conflict, on which a stale
            # entry could never be seen.
            "stale_exemptions": _stale_exemptions(rows, exemptions, read)}


def page_issues(path: Path, ref: str, root: Path = Path("."),
                cohort: Collection[str] | None = None,
                corpus: list[tuple[str, str]] | None = None) -> list[dict]:
    """The two deterministic arms over one file, as `proposal_check` issue records.

    Only `rare` and `conflict`, which state something about a form and need no sample.
    Never `ratio`: one page is a poor sample, and that arm cannot decide.

    One issue per form: `line` is the first line it appears on and the detail names the
    rest. Empty when the config is absent or malformed, so `proposal check` still runs
    the checks that do not need it.

    **`cohort` is the leave-one-out set, and must be the whole batch**: after `restore`
    every sibling is in `gt/ocr/`, so a form two readers of one pass introduced
    (`Yaˊyaq`, 3-129 and 3-130) would come back as this page's prior. Defaults to
    `{ref}`, right for a single page.

    `corpus` lets a caller walk `gt/ocr/` once for a whole run.
    """
    try:
        cfg = load_config(root)
    except MarksConfigError:
        return []
    ref = norm_ref(ref)
    rules = keying.rules(root)
    batch = {ref: page_tokens(path, rules)}
    drop = frozenset(cohort) if cohort else {ref}
    prior: dict[str, list[str]] = {}
    for r, tok in (native_corpus(root) if corpus is None else corpus):
        if r not in drop:     # leave-one-out, as everywhere here
            prior.setdefault(r, []).append(_nfd(tok))
    prior_tokens = [t for toks in prior.values() for t in toks]

    # Built through `proposal_check.issue`, so every record carries the same keys
    # (`ISSUE_FIELDS`).
    from .proposal_check import ADVISORY, issue

    # Advisories, not defects: the reader can satisfy neither. A rare form cannot be made
    # common, and a conflict's second witness is a page the firewall forbids it to open.
    # See `proposal_check`'s DEFECT/ADVISORY note.
    out = []
    for hit in _rare(batch, prior_tokens, cfg["contrasts"], cfg["rare_max_pct"], rules):
        lines = hit["lines"].split()
        where = f" (and lines {' '.join(lines[1:])})" if len(lines) > 1 else ""
        where_in = f" before -{hit['ending']}" if hit["ending"] else ""
        cite = f" (keying_spec §{hit['spec']})" if hit["spec"] else ""
        ask = ("check for a dropped mark"
               if hit["expected"].startswith(hit["confusable"])
               else f"read the letter at the scan: {hit['expected']!r} is the prior")
        out.append(issue(
            lines[0] if lines else "-",
            f"rare form: {hit['form']!r} sets {hit['confusable']!r}{where_in}, "
            f"which the corpus sets in only {hit['corpus_pct']}% of "
            f"{hit['corpus_n']}{cite} — {ask}",
            token=hit["form"],
            detail=f"{hit['count']} occurrence(s) on this page{where}",
            severity=ADVISORY))
    # One issue per *fold*, though `_conflicts` emits a row per (fold, form, ref). No
    # exemptions here either, for the reason `marks` states.
    folds: dict[str, list[dict]] = {}
    for hit in _conflicts(batch, prior, cfg["contrasts"]):
        folds.setdefault(hit["fold"], []).append(hit)
    for rows in folds.values():
        here = [r for r in rows if r["source"] == "batch" and r["ref"] == ref]
        other = [r for r in rows if r not in here]
        lines = sorted({i for r in here for i in r["lines"].split(",") if i}, key=int)
        against = " ".join(sorted({r["form"] for r in other})) or "(this page only)"
        out.append(issue(
            lines[0] if lines else "-",
            "one word, two spellings" + (
                "" if rows[0]["in_batch"] else " — the other is adjudicated ground truth"),
            token=" ".join(sorted({r["form"] for r in here})),
            detail=f"against {against} on "
                   f"{' '.join(sorted({r['ref'] for r in other})) or ref}"
                   + (f" (lines {','.join(lines)})" if len(lines) > 1 else ""),
            severity=ADVISORY))
    return out
