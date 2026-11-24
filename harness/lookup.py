"""Find a ratified native form, and name it without retyping its glyphs.

Two halves of one mechanism, and the second is why the first is safe to have.

**The lookup** searches the Tier-1 forms a human has adjudicated in `gt/ocr/`,
returning each with its pages and the lines it was printed on, so a form's sense is
readable from where it occurs — `Kuluˊči` alone is a string, "south of Kuluˊči Bay"
is a place.

**The handle** is how a reader names one without keying it: `{Kulu'c^i}` in a
proposal, expanded by `proposal set` on write. `text` then holds the real form and
`as_typed` holds the line as the reader wrote it, so the review UI can show the
adjudicator a claim about a corpus match rather than a reading — which is the whole
point, because `CLAUDE.md` says a comparison whose witnesses may be one witness must
say so. A reader that quietly copies a corpus spelling stops being an independent
witness and the adjudicator's confirmation becomes a confirmation of the corpus.

**Why the ambiguity refusal is not a nicety.** `config/marks_exempt.json` records that
the book sets `Čeˊwɪn` (1-042) and `Čeˊwin` (1-052) — one word, two settings — and
that 1-042's reader flagged the disagreement instead of harmonizing to the older
page's ground truth. A lookup that answers with one spelling is a machine for
erasing that. So a bucket holding more than one form yields no handle at all, and an
**exemption does not restore it**: ruling that the book sets a word two ways is a
statement that the ambiguity is real, which is the strongest possible reason to
refuse to pick a side.

**The floor.** `--min-pages` counts pages *per bucket*, over all its forms together.
Per-form would be worse than useless: `Čeˊwɪn` and `Čeˊwin` have one page each, so a
per-form floor at the default deletes the corpus's only genuine ambiguity from the
lookup instead of refusing it. A floor may withhold a handle from a form the corpus
barely attests; it may never hide a conflict.

**It defaults to 1 — hapaxes get a key** (editor ruling). Most of this vocabulary is
rare: `reˊkkeñ` is set three times on `2-022` and nowhere else, `Ceˊčin` once, and a
floor of 2 withheld a key from both, so a reader retyped by hand exactly the forms
where a slip is least likely to be caught. Counting *occurrences* instead was
considered and refused: three occurrences on one page are one adjudication event, so
it would have loosened the floor without buying the independence the floor was for.
Allowing hapaxes outright is the same loosening, honestly labelled.

What makes it safe is that thinness stays **visible** rather than being laundered:
every form here was adjudicated by a human at the raster, `search` prints the count
and the pages beside each key, and `_expanded` writes `as_typed` so the review UI
badges a handled form as a corpus match. The adjudicator sees that the reader leaned
on the corpus and on how much of it. **The ambiguity refusal is untouched** — that
is the guard that matters, and it never had anything to do with the floor.

**`gt/ocr/` only.** The lookup's entire authority is that a human adjudicated these
marks at the raster. A list built from `mz/` would be garbled forms offered to be
copied verbatim — the failure this exists to prevent, inverted.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Collection
from pathlib import Path

from .detectors import native_corpus_context, native_unmatched
from .layout import prose_stands
from .marks import fold, handle_key, handle_table, load_config

# A handle is a key in braces. The character class is the union of every key
# table's output alphabet — ASCII alphanumerics, what the tables pass through
# (U+002D, and The Chukchee's U+0021), `_`, and `marks.MARK_TOKENS` — so a brace
# holding anything else was never a handle and is reported as the stray brace it is.
HANDLE = re.compile(r"\{([A-Za-z0-9!\-_'.:~)=^*+]+)\}")


def index(root: Path = Path("."),
          exclude: str | Collection[str] | None = None,
          tick: Callable | None = None) -> dict:
    """Every attested form, bucketed, keyed, and carrying the lines it occurs on.

    `exclude` drops those refs' own rows — leave-one-out, for a caller checking a
    page against the corpus. After `restore` a page's ground truth *is* the
    adjudicated descendant of its own proposal, so an index containing the page
    under test lets it be told to use a handle for a key it alone created. Same
    failure `marks.py` names and excludes for, unconditionally.

    **It takes refs, plural, and the whole batch is the unit.** A form two
    siblings introduce is not corroborated by their agreeing: they were read in
    one pass by readers forbidden to see each other, and after `restore` both
    sit in `gt/ocr/` looking like independent attestation. `Yaˊyaq` arrived that
    way on `3-129` and `3-130`, so excluding only the page under test still left
    its own batch standing as its prior. `marks`' wording was plural — "minus the
    refs under test" — before this was.

    Returns `{"buckets": {bucket: {...}}, "by_key": {key: bucket}, "unkeyable":
    {form: {...}}}`. `unkeyable` is named and never silently dropped: a token whose
    key cannot be built is one this instrument cannot offer, and a caller that
    reports "not found" without saying so has converted a gap into a corpus-wide
    negative.

    **`unkeyable` carries the same record a bucket's form does** — count, refs,
    lines, and a `key` of `None` — because a caller that wants every attested
    form rather than every *addressable* one has to be able to union the two
    without going back to the corpus. The reading view is that caller: pre-1918
    Russian is full of `й`, which is и + U+0306 under NFD and so trips the
    inventory detector, and every one of those words was invisible to the
    lexicon while this was a list of bare occurrences.
    """
    drop = ({exclude} if isinstance(exclude, str)
            else frozenset(exclude or ()))
    contrasts = load_config(root)["contrasts"]
    table = handle_table(root)
    buckets: dict[str, dict] = {}
    unkeyable: dict[str, dict] = {}
    for r in native_corpus_context(root, tick):
        if r["ref"] in drop:
            continue
        tok = r["token"]
        try:
            key = handle_key(tok, table)
        except ValueError as e:
            u = unkeyable.setdefault(tok, {
                "form": tok, "key": None, "count": 0, "refs": set(),
                "lines": [], "why": str(e)})
            u["count"] += 1
            u["refs"].add(r["ref"])
            u["lines"].append({"ref": r["ref"], "line": r["line"],
                               "text": r["text"]})
            continue
        b = buckets.setdefault(fold(tok, contrasts),
                               {"forms": {}, "refs": set(), "count": 0})
        f = b["forms"].setdefault(key, {"form": tok, "key": key, "count": 0,
                                        "refs": set(), "lines": []})
        f["count"] += 1
        f["refs"].add(r["ref"])
        f["lines"].append({"ref": r["ref"], "line": r["line"], "text": r["text"]})
        b["refs"].add(r["ref"])
        b["count"] += 1
    by_key = {k: bk for bk, b in buckets.items() for k in b["forms"]}
    return {"buckets": buckets, "by_key": by_key, "unkeyable": unkeyable}


def attested(idx: dict) -> list[dict]:
    """Every Tier-1 form `gt/ocr/` attests, keyable or not: the lexicon's
    population, out of an `index()`.

    **The union is the point.** `index` buckets only what `handle_key` can spell
    and files the rest under `unkeyable` — right for an instrument whose product
    *is* the key, wrong for a lexicon, whose question is what the corpus
    contains. Three forms are in that position: `□ña`, whose first character is a
    reader's mark for an unread glyph, and `Kereˊt-kun’s` / `Kereˊtkun’s`, a
    Tier-1 stem taking an English possessive in U+2019. All three are real forms,
    and every one was invisible to a caller that read the buckets alone.
    """
    return [f for b in idx["buckets"].values() for f in b["forms"].values()] \
        + list(idx["unkeyable"].values())


def spellings(bucket: dict) -> set[str]:
    """A bucket's distinct spellings, **case aside** — what "the book sets this word
    more than one way" counts, and the one definition `resolve` and `search` share.

    Case is position, not spelling: `keˊlet` in the body, `Keˊlet` opening a
    sentence and `KEˊLET` as a run-in heading are one word set three ways, and the
    case ladder in `_resolve_cased` lets a handle name any of them. What the
    ambiguity refusal is for is the book disagreeing about *marks* — `vaˊɪrgɪt`
    beside `vaˊɪrg̣ɪt`, `Čeˊwɪn` beside `Čeˊwin` — which no tool may settle.

    The two callers computed this separately and drifted the moment the corpus first
    held three cases of one word: `resolve` was taught the difference and `search`
    was not, so `lexicon lookup Ke'let` reported all three variants `ambiguous` and
    offered no key at all, for a word `expand` would happily have resolved.
    """
    return {f["form"].casefold() for f in bucket["forms"].values()}


def resolve(key: str, root: Path = Path("."), min_pages: int = 1,
            idx: dict | None = None) -> tuple[str | None, str]:
    """A key to its ratified form, or `(None, why)`.

    Every refusal is a refusal to guess, and each says which one it is so the caller
    can act: an unknown key is a typo or an unattested form, an ambiguous one is the
    book disagreeing with itself, a thin one is a form the corpus barely attests.
    """
    idx = idx if idx is not None else index(root)
    bucket = idx["by_key"].get(key)
    if bucket is None:
        return None, f"no ratified form has the key {key!r}"
    b = idx["buckets"][bucket]
    # **Case variants are one spelling, and the key picks among them** — see
    # `spellings`. Restoring `2-017` and `2-018` put `keˊlet`, `Keˊlet` and `KEˊLET`
    # in `gt/ocr/` at once, and counting forms rather than spellings stopped every
    # `{ke'let}` handle in the chapter resolving: the refusal firing hardest on the
    # word that needs it most. The message still lists every form, since a reader
    # meeting a real conflict needs to see the marks that differ.
    if len(spellings(b)) > 1:
        spelt = ", ".join(sorted(f["form"] for f in b["forms"].values()))
        return None, (f"{key!r} names one of {len(b['forms'])} spellings the corpus "
                      f"holds for this word ({spelt}) — the book sets it more than "
                      "one way and nothing here may pick for you. Read the raster "
                      "and key what it shows")
    if len(b["refs"]) < min_pages:
        return None, (f"{key!r} is attested on {len(b['refs'])} page(s), below the "
                      f"floor of {min_pages} — one page is a neighbour, not a "
                      "convention. Read the raster")
    # One word, possibly several cases of it: an exact key names its own case.
    # `by_key` is built from these keys, so the fallback is only ever reached by a
    # caller holding a bucket this index did not build.
    if key in b["forms"]:
        return b["forms"][key]["form"], ""
    return next(iter(b["forms"].values()))["form"], ""


# The three cases a form is set in, in the order a handle may climb: `keˊlet`
# lowercase in the body, `Keˊlet` capitalized at the head of a sentence, `KEˊLET` in
# caps as a run-in heading. All three occur, often on facing pages, and all three are
# the same word — which is why they share a bucket and why `resolve` no longer counts
# them as competing spellings.
_CASES = ("lowercase", "capitalized", "uppercase")


def _cased(s: str) -> list[str]:
    """The characters of `s` that *have* a case. `ˊ` U+02CA is a modifier letter and
    passes `isalpha`, so an `isalpha` filter would decide `keˊlet` is not lowercase."""
    return [c for c in s if c.islower() or c.isupper()]


def _case_rank(s: str) -> int | None:
    """Which of `_CASES` `s` is set in, or None for a shape the ladder cannot name
    (`McX`, a form with no cased character at all)."""
    cs = _cased(s)
    if not cs:
        return None
    if all(c.islower() for c in cs):
        return 0
    if cs[0].isupper() and all(c.islower() for c in cs[1:]):
        return 1
    if all(c.isupper() for c in cs):
        return 2
    return None


def _raise_case(form: str, rank: int, table=None) -> tuple[str | None, str]:
    """`form` re-cased to `rank`, or `(None, why)`.

    **Only ASCII letters are raised, and a form containing anything else refuses
    rather than approximating.** `str.upper()` is not safe over this inventory: `ɪ`
    U+026A maps to `Ɪ` U+0197, a letter the keying spec does not contain at all; `ǰ`
    becomes two characters; `ᴇ` and `ᴀ` map to themselves and would silently ignore
    the request, handing back a form that is not what the handle asked for. Since
    nothing here can know what the compositor set for a small-cap `ɪ` inside an
    all-caps heading, the honest answer is to refuse and let a reader look.

    Characters with no case are passed through untouched, so a combining mark keeps
    its base: `g̣enɪˊmlinet` capitalizes to `G̣enɪˊmlinet` with its dot below intact.

    **An injective key table widens what may be raised** (`table`, the *Materials*'):
    its loader proved every letter it holds and that letter's capital key to one
    token in two cases, so for those letters the capital *is* the same glyph in
    another case, by a check rather than by `str.upper()`'s say-so.
    """
    paired = (frozenset(c for c in table.tokens if c.upper() in table.tokens
                        and len(c.upper()) == 1)
              if table is not None and table.injective else frozenset())
    if rank == 0:
        return form, ""
    out, raised = [], False
    for c in form:
        if not (c.islower() or c.isupper()):
            out.append(c)
            continue
        if rank == 1 and raised:
            out.append(c)
            continue
        if not ("a" <= c <= "z" or "A" <= c <= "Z" or c in paired):
            return None, (f"{c!r} is not an ASCII letter, and raising its case would "
                          "change the glyph rather than the case")
        out.append(c.upper())
        raised = True
    return "".join(out), ""


def case_variants(form: str) -> list[str]:
    """`form` and every case above it on the ladder, the exact spelling first.

    The same ladder `_resolve_cased` climbs, turned around for the other consumer.
    There a reader's handle asks for a case above what the corpus attests; here a
    store's alias has to reach the page that sets it above what the store spells.
    Both are one rule — **an attestation enables its own case and every case above
    it, and never descends** — and they share its definition rather than agreeing
    by hand, which is how `resolve` and `search` drifted before `spellings`.

    A shape the ladder cannot name gets only itself. That is not a gap to close:
    `taxon:ursus-arctos` records that `Brown Bear` at 1-184 is the river
    Keiˊñu-weˊem and not the animal, and `Brown Bear` ranks `None` precisely
    because it is neither the capitalization of `brown bear` nor anything else the
    ladder has a name for. A rule that cannot rank a shape must not guess it into
    one.

    A variant `_raise_case` refuses is dropped for that function's reason — the
    capital of a Tier-1 letter is a different glyph, not a different case, and
    nothing here knows what the compositor set.
    """
    rank = _case_rank(form)
    if rank is None:
        return [form]
    out = [form]
    for want in range(rank + 1, len(_CASES)):
        raised, _ = _raise_case(form, want)
        if raised is not None and raised not in out:
            out.append(raised)
    return out


def _resolve_cased(key: str, root: Path, min_pages: int,
                   idx: dict) -> tuple[str | None, str]:
    """`resolve`, over the case ladder: an attestation enables its own case and every
    case above it.

    A form attested lowercase can be written `{ke'let}`, `{Ke'let}` or `{KE'LET}`; one
    attested only capitalized enables the last two; one attested only in caps enables
    only itself. **The ladder climbs and never descends** — the corpus capitalizes a
    proper name for a reason, and a handle that quietly lowered `Kuluˊči` would edit a
    ratified identity by a keystroke nobody reviewed. Descending is refused with the
    ratified key named, so a reader who meant it can key the form by hand and say why.

    Without this a reader either retypes the whole form — losing what the handle is
    for — or hands the adjudicator a line to re-case: `2-018` L21 was the latter, and
    the only purely mechanical miss in that batch's correction profile.

    An exact attestation is always preferred to a derived one, so a form the corpus
    holds in the requested case is returned as the corpus holds it, untransformed.
    """
    form, why = resolve(key, root, min_pages, idx)
    if form is not None:
        return form, ""
    want = _case_rank(key)
    if want is None:
        return None, why
    # The bucket is reachable by any case of the key, since all three share one.
    low = key.lower()
    for variant in (low, low[:1].upper() + low[1:], key.upper()):
        if variant in idx["by_key"]:
            src_form, src_why = resolve(variant, root, min_pages, idx)
            if src_form is None:
                return None, src_why          # ambiguous or too thin: say so, once
            have = _case_rank(variant)
            if have is None or have > want:
                return None, (
                    f"{key!r} asks for the {_CASES[want]} of a form the corpus "
                    f"attests {_CASES[have] if have is not None else 'otherwise'} "
                    f"({src_form!r}) — a handle may raise a form's case but never "
                    "lower it. If the page really sets it lower, key it by hand and "
                    "say so in a note")
            out, bad = _raise_case(src_form, want, handle_table(root))
            if out is None:
                return None, (f"{key!r} asks for the {_CASES[want]} of {src_form!r}, "
                              f"and {bad}. Key the form by hand")
            return out, ""
    return None, why


def expand(text: str, root: Path = Path("."), min_pages: int = 1,
           idx: dict | None = None) -> tuple[str, list[str]]:
    """Substitute every handle in a line, or refuse the whole line.

    **Nothing half-expands.** `tei expand` leaves an unresolved handle exactly as it
    is rather than dropping it, so the fault stays where a reader will meet it; the
    same rule one stage earlier means a line with one bad handle is not written at
    all, since a partly-expanded line is a record of neither what was read nor what
    was meant.

    Returns `(expanded, refusals)`. A non-empty `refusals` means nothing was
    written. A stray `{` that is not a handle is its own refusal: the corpus keys
    no brace — 1-359 prints one joining two Russian names and its reader recorded
    it in a note, which is the treatment — so a brace in `text` is either a handle
    this cannot resolve or a character that does not belong there.
    """
    idx = idx if idx is not None else index(root)
    refusals: list[str] = []

    def sub(m: re.Match) -> str:
        form, why = _resolve_cased(m.group(1), root, min_pages, idx)
        if form is None:
            refusals.append(why)
            return m.group(0)
        return form

    out = HANDLE.sub(sub, text)
    # Only when nothing else refused: an unresolved handle is left in place by
    # design, so its brace would otherwise raise a second complaint restating the
    # first, and a refusal that says two things says neither clearly.
    if not refusals and ("{" in out or "}" in out):
        refusals.append(
            "a brace survives in the line and is not a handle this can read — "
            "no page keys a brace, so it is either a mistyped handle or a "
            "character that belongs in a note rather than in the reading")
    return out, refusals


def bare(s: str) -> str:
    """`s` reduced to bare ASCII alphanumerics, casefolded.

    **Applied to the query as well as to the haystack**, which is the whole point:
    a reduction on one side only is not a fuzzy match, it is a match against a
    spelling the caller has to guess. `Telqäˊp` has the key `Telqa:'p`, and a reader
    looking for it typed `telqa'p` — reasonable, and it found nothing, because the
    apostrophe it kept is one the key spells elsewhere and the `ä` it dropped is one
    the key spells `a:`. Reduced on both sides, `telqa'p`, `telqap`, `Telqäˊp` and
    `Telqa:'p` all land on `telqap` and all reach the form.

    ASCII-only is what makes the reduction agree across the two alphabets. A
    combining mark is not alphanumeric and falls out on its own, but `ˊ` U+02CA and
    `ɪ` U+026A are modifier letters and letters — `isalnum()` keeps both — so a
    reduction without the ASCII test would leave the stress mark in `telqaˊp` and
    never meet the key's `telqap`.

    **NFD first, and the form is named** (`keying_spec.md` §1). The corpus is NFD, so
    its `ä` is already `a` + U+0308 and reduces to `a`; a query typed at a terminal
    arrives NFC, where `ä` is one non-ASCII character that the ASCII test throws away
    whole — `Telqäˊp` reduced to `telqp` and matched nothing. Decomposing first is
    what lets a reader type the form exactly as the book prints it.
    """
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if c.isalnum() and c.isascii()).casefold()


def _ratified_forms(idx: dict) -> dict[str, dict]:
    """`{form: record}` over every bucket, the exact ratified spellings."""
    return {f["form"]: f for b in idx["buckets"].values() for f in b["forms"].values()}


def standing_of(form: str, root: Path = Path("."), idx: dict | None = None) -> dict:
    """Whether a native form is one the corpus has ratified, and if not, what it
    nearly is: `{status, form, pages, near: [{form, key, pages}]}`.

    `status` is **seen** (this exact spelling is ratified), **near** (it is not, but
    a ratified form differs from it only within the text's confusion classes and
    accents, `marks.reduction`), or **new**. A text whose key table declares no
    `reduce` (*The Chukchee*) never reports near; that check is the *Materials*'.

    The form is stemmed first (`marks.stem`), so `Ајӈан̀ва́т’омъ` asks about
    `Ајӈан̀ва́т`. It answers about the corpus and decides nothing: a near miss is a
    place to look on the scan, and the reading may be right where the corpus is.
    """
    from .marks import reduction, stem
    idx = idx if idx is not None else index(root)
    form = stem(unicodedata.normalize("NFD", form), root)
    forms = _ratified_forms(idx)
    table = handle_table(root)
    near = []
    if table.reduces:
        want = reduction(form, table)
        near = sorted(({"form": f["form"], "key": f["key"], "pages": len(f["refs"]),
                        "refs": sorted(f["refs"])}
                       for f in forms.values()
                       if f["form"] != form and reduction(f["form"], table) == want),
                      key=lambda n: (-n["pages"], n["form"]))
    # `near` is reported beside an exact match too: a caller discounting its own
    # page's attestation (the review page) needs the other spellings to fall back on.
    if form in forms:
        f = forms[form]
        return {"status": "seen", "form": form, "key": f["key"],
                "pages": len(f["refs"]), "refs": sorted(f["refs"]), "near": near}
    return {"status": "near" if near else "new", "form": form, "key": None,
            "pages": 0, "refs": [], "near": near}


def compound_parts(form: str) -> list[str]:
    """A hyphened form's elements, as the compositor hyphened it: the pieces of
    two letters or more. Bogoras's hyphen marks a compound whose parts are
    words of their own; an unhyphened form is never split, since that would be
    a morphological analysis (incorporation, vowel harmony) and no rule's to
    make (the editor, 2026-11-17)."""
    return [p for p in form.split("-") if sum(ch.isalpha() for ch in p) >= 2]


def parts_standing(form: str, root: Path, idx: dict, exclude: str = "") -> list[dict] | None:
    """Each part of a hyphened `form` against the ratified forms and the parts of
    ratified compounds: `[{part, spellings: [{form, pages, exact}]}]`, or `None`
    when the form is not a compound or some part has no ratified spelling.

    A part is matched through the near-miss reduction, so a spelling that differs
    within the confusion classes counts and is named with `exact: false` — a place
    to look on the scan, as `near` is for a whole form. `exclude` drops one page's
    attestation (the page under review). It answers about the corpus and decides
    nothing: two ratified parts do not ratify their compound."""
    from .marks import reduction, stem
    table = handle_table(root)
    form = stem(unicodedata.normalize("NFD", form), root)
    parts = compound_parts(form)
    if len(parts) < 2:
        return None
    by_red = _element_index(idx, table)
    out = []
    for p in parts:
        sp = by_red.get(reduction(p, table), {})
        rows = sorted(({"form": s, "pages": len(refs - {exclude}), "exact": s == p}
                       for s, refs in sp.items() if refs - {exclude}),
                      key=lambda r: (not r["exact"], -r["pages"], r["form"]))
        if not rows:
            return None
        out.append({"part": p, "spellings": rows})
    return out


def _element_index(idx: dict, table) -> dict[str, dict[str, set]]:
    """`{reduction: {spelling: refs}}` over every ratified form and every part of a
    ratified compound. Memoized on `idx` itself, which the review server caches
    (`web.stores.native`) and never mutates otherwise."""
    from .marks import reduction
    if "_elements" in idx:
        return idx["_elements"]
    out: dict[str, dict[str, set]] = {}
    for f in _ratified_forms(idx).values():
        pieces = compound_parts(f["form"])
        for piece in [f["form"], *(pieces if len(pieces) >= 2 else [])]:
            out.setdefault(reduction(piece, table), {}).setdefault(
                piece, set()).update(f["refs"])
    idx["_elements"] = out
    return out


NEARBY_SPAN = 12
NEARBY_MOST = 15


def nearby(ref: str, root: Path = Path("."), span: int = NEARBY_SPAN,
           most: int = NEARBY_MOST, min_pages: int = 1) -> list[dict]:
    """The forms most often keyed on the pages just before `ref`, with their handles.

    A reader can only look up what it thinks to look up. `2-082` queried the
    `kaˊmak` compounds on its page, never thought to query the word it got wrong,
    and keyed a sort two ways from its neighbour — while `2-087`, ten pages after
    the adjudication that ratified them, reached for `{e'un}` and `{mi'lhi_li_n}`
    and got them right, because it happened to try. This closes that gap from the
    other side: what the neighbourhood has recently been keyed as, offered before
    the reading rather than waited on.

    **It is an error-checking aid, not an input to composition.** The wording is
    `state.foreign_terms_nearby`'s and the rule is the same one: a form here says
    what the pages around this one were *adjudicated* to hold, and it emphatically
    does not license reading this page's ink to match. Tier-1 content is what this
    page sets.

    Three properties keep it on the right side of that line, and none is incidental:

      * **A word the book sets more than one way is shown as both, with no key.**
        `resolve` refuses a side of a live ambiguity and so does this, but refusing
        to *pick* is not a reason to conceal: a reader who cannot see that a word is
        contested will read its page as though it were settled, and `2-076` prints
        `g̣ɪˊrg̣ɪr` beside `g̣iˊrg̣itti` on adjacent lines. The pair is the
        information. `key` is empty on every row of such a bucket, so the block still
        cannot be what settles one, and the two spellings are kept adjacent because
        half of an ambiguity is worse than none of it.
      * **The handle is the offer, so leaning on it is recorded.** A reader that
        writes `{e'un}` gets `as_typed` on the line and the review UI badges it a
        corpus match rather than a reading. A form pasted from a prompt with no
        handle would be indistinguishable from an independent witness, which is the
        collapse `lookup`'s whole design is arranged against.
      * **The preceding `span` scan indices of the same part**, and nothing after.
        Not a corpus-wide frequency table: the point is what this stretch of the
        book has been talking about, and a global list is `lexicon native`.

    The window is arithmetic on the ref rather than a walk of `all_scans`, so this
    reads no derived tree and a clone with no `scans/` still renders a prompt. A
    gap in the range — a plate, a foldout — simply contributes nothing, which is
    what it holds.

    Nothing about how a form is built, segmented or related to any other form is
    computed or implied. These are strings the store holds and counts of them.
    """
    from .refs import norm_ref, parse_ref

    part, num = parse_ref(norm_ref(ref))
    window = {f"{part}-{n:03d}" for n in range(max(1, num - span), num)}
    if not window:
        return []

    idx = index(root)
    groups = []
    for bucket, b in idx["buckets"].items():
        # The refusal is on the fold, as everywhere else: marking distinguishes, so
        # resting it on key equality would let a reader name one side by spelling it
        # exactly. See `spellings` and `test_the_precise_key_is_refused_too`.
        ambiguous = len(spellings(b)) > 1
        rows = []
        for key, f in sorted(b["forms"].items()):
            here = [ln for ln in f["lines"] if ln["ref"] in window]
            if not here:
                continue
            rows.append({"key": "" if ambiguous else key, "form": f["form"],
                         "count": len(here),
                         "pages": len({ln["ref"] for ln in here}),
                         "refs": " ".join(sorted({ln["ref"] for ln in here})),
                         "bucket": bucket, "ambiguous": ambiguous})
        if not rows or len({r["refs"] for r in rows}) < 1 or \
                len(b["refs"]) < min_pages:
            continue
        rows.sort(key=lambda r: (-r["count"], r["form"]))
        groups.append(rows)

    # **Capped by bucket, never by row.** Truncating a list of forms could cut a
    # contested word in half and show the reader one spelling as though it stood
    # alone — which is the one thing this must not do.
    groups.sort(key=lambda g: (-sum(r["count"] for r in g),
                               -max(r["pages"] for r in g), g[0]["form"]))
    return [r for g in groups[:most] for r in g]


def _terms(queries: list[str], table) -> list[tuple[str, str]]:
    """Each query as `(casefolded, bare)`, plus its key form where it has one.

    **`bare` alone does not reduce the two sides alike, and the gap is the corpus's
    commonest glyph.** A small cap is one non-ASCII character, so `bare` drops it
    whole — `Taˊn˙ñɪn` reduces to `tannn` — while the key spells the same letter
    `i_`, whose ASCII `i` survives, giving `tannin`. The printed form therefore
    matched nothing, and the miss read exactly like a word the corpus lacks. The
    same holds for `ᴇ ᴀ ʟ ɵ` and for `ᵋ`/`ᵉ`, whose key is `e^`.

    `handle_key` is the conversion and already exists; it is applied here so a
    reader may type what the book prints. It raises on a glyph with no marker
    rather than dropping it, and that is left to fall through to the raw query:
    an uncatalogued character is a finding for `keying_spec.md` §2.16, not a
    reason for the search to fail.

    **A reduction that dropped a letter is no reduction of the query.** `bare` keeps
    ASCII only, so a Cyrillic query reduces to its Latin letters — `Кэ́lє` to `l` —
    and that matched every form in the *Materials* with a tall `l`. A form's `bare`
    is kept only where what fell out was marks and modifier letters (`ˊ`); otherwise
    the term carries none, and the key form, which spells every letter, does the
    reducing.
    """
    out = []
    for q in queries:
        forms = [q]
        if not q.isascii():
            try:
                forms.append(handle_key(q, table))
            except ValueError:
                pass
        out += [(f.casefold(), bare(f) if _loses_no_letter(f) else "") for f in forms]
    return out


def _loses_no_letter(s: str) -> bool:
    """True if `bare` drops nothing from `s` but marks, modifiers and punctuation."""
    return all(c.isascii() or not c.isalpha() or unicodedata.category(c) == "Lm"
               for c in unicodedata.normalize("NFD", s))


def _scan(idx: dict, terms: list[tuple[str, str]], rows: list, seen: set,
          min_pages: int, near: list[str] | None = None, table=None) -> bool:
    """Append every form any term reaches. True if this pass found anything.

    `near` is the last pass's: the queries as `marks.reduction` reduces them,
    matched as a substring of each form reduced alike. A row it finds says so.
    """
    from .marks import dropped_reductions, reduction
    found = False
    for bucket, b in sorted(idx["buckets"].items()):
        ambiguous = len(spellings(b)) > 1
        pages = len(b["refs"])
        for key, f in sorted(b["forms"].items()):
            if near is not None:
                # The form as reduced, and as a layer that dropped some of the
                # text's droppable letters reads it (`Кэє` for `Кэ́lє`, 1-380;
                # `Lýмны` for `Lѵ́мӈыl`). A substring of the first at four letters
                # or more; the whole of one of the second, since a dropped letter
                # shortens the query.
                red = reduction(f["form"], table)
                dro = dropped_reductions(f["form"], table)
                if not any((len(q) >= 4 and q in red) or q in dro for q in near):
                    continue
            else:
                reduced = bare(key)
                hay = (key.casefold(), bucket.casefold(), f["form"].casefold(), reduced)
                if not (any(q in h for q, _ in terms for h in hay)
                        or any(qb and qb in reduced for _, qb in terms)):
                    continue
            found = True
            usable = not ambiguous and pages >= min_pages
            seen.add(bucket)
            rows.append({
                "key": key if usable else "",
                "form": f["form"],
                "count": f["count"],
                "pages": pages,
                "refs": " ".join(sorted(f["refs"])),
                "ambiguous": ambiguous,
                "near": near is not None,
                "why": ("the book sets this word more than one way" if ambiguous
                        else f"attested on {pages} page(s), below the floor "
                             f"of {min_pages}" if not usable
                        else "a near spelling of the query, not the query: it "
                             "differs by a hook, an accent or a lookalike. Look at "
                             "the scan before you type its key" if near is not None
                        else ""),
            })
    return found


#: What `lexicon lookup --for PP-NNN` asked and was told, one record per call,
#: beside `counterparts.jsonl`. A reader's "the lookup found nothing" was
#: unverifiable until this existed (1-225, 1-252, 1-426, 2026-11-16).
ASKED = "lookups.jsonl"


def record_lookup(ref: str, root: Path, queries: list[str], result: dict) -> Path:
    """Append one lookup call to review/`ref`/lookups.jsonl: the queries, and each
    form reached with its key (null where the lookup withholds one), whether it
    was near, and why a key was withheld."""
    import json
    import time

    from .paths import review_dir
    p = review_dir(ref, root) / ASKED
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "queries": queries,
           "split": result.get("split", ""),
           "reached": [{"form": m.get("form"), "key": m.get("key"),
                        "near": bool(m.get("near")), "why": m.get("why", "")}
                       for m in result.get("matches", [])]}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return p


def search(queries: list[str], root: Path = Path("."), min_pages: int = 1,
           context: int = 2, idx: dict | None = None,
           tick: Callable | None = None) -> dict:
    """Forms matching any query, with what a reader needs to judge them.

    Matched against the key, the bucket, the form and the key's bare-ASCII
    reduction, so `kulu`, `kuluci` and `Kulu'c^i` all reach `Kuluˊči`. Substring,
    not prefix: the interesting query is often a stem in the middle of a compound.
    A non-ASCII query is also matched as its key (`_terms`), so a reader may type
    the form as the book prints it — `bare` alone does not reduce the two sides
    alike, and small caps are where it parts.

    **Two silent wrong negatives are what this exists to stop**, both of which cost
    real readings: the printed form matching nothing, and a hyphenated compound the
    corpus holds only as its elements. `split` names the elements when the whole
    missed and the answer came from them, so a widened search says it widened.

    `idx` lets a caller that already walked the corpus hand its index over —
    `proposal_check` resolves several candidates per page and would otherwise pay
    for a walk apiece. Same contract as `expand`'s.
    """
    idx = idx if idx is not None else index(root, tick=tick)
    table = handle_table(root)
    # **Each query runs the whole cascade on its own** — whole, then its elements,
    # then a near spelling — and the rows are merged. The cascade used to run once
    # per call, so one query's exact hit suppressed every other query's near pass:
    # a reader batching a page's forms, as the verb asks, got `Јӓку́ннін` and lost
    # `Ӈа́рђынен` for `На́рђынен` beside it (1-386, 2026-11-16).
    rows, seen, split, keys = [], set(), [], set()

    def merge(r: dict, why: str = "") -> None:
        seen.update(r["seen"])
        for row in r["rows"]:
            if (row.get("key"), row.get("form")) not in keys:
                keys.add((row.get("key"), row.get("form")))
                rows.append({**row, "near": True, "why": why} if why else row)

    for q in queries:
        r = _search_one(q, idx, table, min_pages)
        split += [p for p in r["split"] if p not in split]
        merge(r)
        # **A word the compositor broke across a line end** reaches a reader
        # rejoined with the break's hyphen in it (`А́й-ђынто`, 1-322 l11–12),
        # where the corpus sets it mid-line without one (`А́јђынто`). So a hyphened
        # query is also asked without its hyphens, and what that finds is near: a
        # real compound hyphen (`терк-арм`) looks the same, and the scan decides.
        if "-" in q.strip("-") and (bare_q := q.replace("-", "")):
            merge(_search_one(bare_q, idx, table, min_pages),
                  why="the query with its hyphen dropped: a word broken across a "
                      "line end, or a compound — the scan decides")
    lines = [ln for bucket in sorted(seen)
             for f in idx["buckets"][bucket]["forms"].values()
             for ln in f["lines"][:context]]
    return _result(queries, split, min_pages, idx, rows, lines, root)


def _search_one(q: str, idx: dict, table, min_pages: int) -> dict:
    """One query's cascade: `{rows, seen, split}` (`search` merges them)."""
    queries = [q]
    rows, seen = [], set()
    terms = _terms(queries, table)
    split = []
    # **The elements of a compound, but only once the whole has missed.** The corpus
    # indexes tokens, so a hyphenated form it holds only as its parts returns nothing
    # while every part is ratified — `Aˊtal-Taˊn˙ñɪn` misses and `Taˊn˙ñɪn` does not,
    # which is how `3-125` hand-keyed a form attested ten times on six pages. Kept as
    # a fallback rather than folded into the first pass: querying a compound should
    # answer about the compound where the corpus has one, and widening unconditionally
    # would bury that row under every match for each element.
    if not _scan(idx, terms, rows, seen, min_pages):
        # Letters counted as letters, not through `bare`, which keeps ASCII only
        # and so read every Cyrillic element as empty: the *Materials* never got
        # this pass (`Куча-ӈэ́ўт` missed with `ӈэ́ўт` ratified, 2026-11-16).
        split = [p for q in queries for p in compound_parts(q) if p != q]
        if split:
            _scan(idx, _terms(split, table), rows, seen, min_pages)
    # **A near spelling, last of all.** The copies misread exactly the letters a
    # reader looks a form up for — `Нардынен` for `Ӈа́рђынен`, `Кэлє` for `Кэ́lє` —
    # and a substring match then misses a form the corpus ratified, so the reader
    # keys by hand what it could have typed as a key. Only once both passes above
    # found nothing, through the near-miss check's own reduction (marks dropped,
    # the text's confusion classes folded), and every row it finds says it is near.
    if not rows:
        from .marks import reduction
        near = [r for q in (list(queries) + split)
                if len(r := reduction(q, table)) >= 3]
        if near:
            _scan(idx, terms, rows, seen, min_pages, near=near, table=table)
    return {"rows": rows, "seen": seen, "split": split}


def _result(queries: list[str], split: list[str], min_pages: int, idx: dict,
            rows: list[dict], lines: list[dict], root: Path) -> dict:
    return {
        "queries": " ".join(queries),
        # Empty unless the whole query missed and its elements answered. A reader
        # that sees this got a different question answered than the one it asked.
        "split": " ".join(split),
        "min_pages": min_pages,
        "forms_indexed": sum(len(b["forms"]) for b in idx["buckets"].values()),
        # **Stated on every run, because an empty result is not a corpus-wide
        # negative.** The selection requires an inventory glyph, so a native token
        # carrying no mark at all — a bare `c`, `s`, `j`, `x`, `h` — is invisible
        # here by construction. "Not found" means not found *by this instrument*.
        # Under `prose_stands` the reading pass's `native` list selects too
        # (`detectors.native_corpus_context`), so the floor is lower and says so.
        "floor": ("forms carrying no inventory glyph are indexed only where a "
                  "restored page's reading listed them as native; an empty result "
                  "is not evidence the corpus lacks the word"
                  if prose_stands(root) else
                  "forms carrying no inventory glyph are invisible to this index; "
                  "an empty result is not evidence the corpus lacks the word"),
        # Distinct forms, not occurrences: the number is read as "how much of
        # the corpus this instrument cannot offer", and a form set twenty times
        # is one word missing from the index rather than twenty.
        "unkeyable": len(idx["unkeyable"]),
        # Listed native forms no restored line spells: the editor corrected them,
        # or the reader listed a form the text never set. Selected nothing.
        "native_unmatched": len(native_unmatched(root)),
        "matches": rows,
        "context": lines,
    }
