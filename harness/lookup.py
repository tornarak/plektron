"""Find a native form the book has, and name it without retyping its glyphs.

**The lookup** searches the Tier-1 forms of every page read, returning each with its pages
and the lines it was printed on, and how many of those sightings are **confirmed**: on a page
in `gt/ocr/`. A book read by models alone would else teach its readers nothing. An
unconfirmed spelling never contests a confirmed one. **Never `mz/`**, whose garbled forms
would be copied verbatim, and never the batch being read. What is not a reader's lookup
(`index`'s default) sees confirmed pages alone.

**The handle** is how a reader names one without keying it: `{Kulu'c^i}` in a proposal,
expanded by `reading set` on write. `text` then holds the real form and `as_typed` the
line as the reader wrote it, so the review UI shows a corpus match and never an
independent reading: a reader that copies a corpus spelling is not a second witness to it.

**A word the book sets more than one way yields no handle at all**: `Čeˊwɪn` (1-042) and
`Čeˊwin` (1-052) are one word in two settings, and answering with one would erase the
other. An exemption in `rulings/as_printed` does not restore the handle: it rules
that the ambiguity is real.

**The floor**, `--min-pages`, counts pages *per bucket*, over all its forms together. It
may withhold a handle from a form the corpus barely attests; it may never hide a conflict,
as a per-form floor would. Pages and not occurrences, since occurrences on one page are
one adjudication event. It defaults to 1, so a hapax gets a key (editor ruling): the rare
forms are where a slip in retyping is least likely to be caught, and `search` prints the
count and the pages beside each key.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Collection
from pathlib import Path

from .detectors import native_corpus_context, native_unmatched, unconfirmed_context
from .marks import (
    fold,
    form_from_key,
    handle_key,
    handle_table,
    load_config,
    reduction,
)

# A handle is a key in braces. The character class is the union of every key
# table's output alphabet — ASCII alphanumerics, what the tables pass through
# (U+002D, and The Chukchee's U+0021), `_`, and `marks.MARK_TOKENS` — so a brace
# holding anything else was never a handle and is reported as the stray brace it is.
HANDLE = re.compile(r"\{([A-Za-z0-9!\-_'.:~)=^*+%]+)\}")

# `{?key}`: a word the reader spells itself, in the same alphabet. The table decodes it and
# the corpus is not asked, so it is never a claim that the corpus supplied the form.
SPELLED = re.compile(r"\{\?([A-Za-z0-9!\-_'.:~)=^*+%]+)\}")


def norm_form(form: str) -> str:
    """A form as its card is keyed: NFD, inner whitespace collapsed."""
    return unicodedata.normalize("NFD", " ".join(form.split()))


def index(root: Path = Path("."),
          exclude: str | Collection[str] | None = None,
          tick: Callable | None = None, over: str = "confirmed") -> dict:
    """Every attested form, bucketed, keyed, and carrying the lines it occurs on.

    `over` is which pages: `confirmed`; `read`, those and every page read by a model but the
    batch being read; `all`, that batch too. Each form counts its `confirmed` sightings.

    `exclude` drops those refs' own rows: leave-one-out, for a caller checking a page
    against the corpus. A checked page's ground truth *is* the adjudicated
    descendant of its own proposal, so a page in the index would corroborate itself.
    **The whole batch is the unit**: two pages read in one pass that introduce the same
    form (`Yaˊyaq`, `3-129` and `3-130`) do not corroborate each other.

    Returns `{"buckets": {bucket: {...}}, "by_key": {key: bucket}, "unkeyable":
    {form: {...}}}`. `unkeyable` is named and never silently dropped: a caller that
    reports "not found" without saying so has converted a gap into a corpus-wide
    negative. It carries the same record a bucket's form does, with a `key` of `None`,
    so that `attested` can union the two.
    """
    drop = ({exclude} if isinstance(exclude, str)
            else frozenset(exclude or ()))
    contrasts = load_config(root)["contrasts"]
    table = handle_table(root)
    buckets: dict[str, dict] = {}
    unkeyable: dict[str, dict] = {}
    rows = [(r, 1) for r in native_corpus_context(root, tick)]
    if over != "confirmed":
        rows += [(r, 0) for r in unconfirmed_context(root, batch=over == "all")]
    for r, sure in rows:
        if r["ref"] in drop:
            continue
        tok = r["token"]
        try:
            key = handle_key(tok, table)
        except ValueError as e:
            u = unkeyable.setdefault(tok, {
                "form": tok, "key": None, "count": 0, "confirmed": 0, "refs": set(),
                "lines": [], "why": str(e)})
            u["count"] += 1
            u["confirmed"] += sure
            u["refs"].add(r["ref"])
            u["lines"].append({"ref": r["ref"], "line": r["line"],
                               "text": r["text"], "confirmed": bool(sure)})
            continue
        b = buckets.setdefault(fold(tok, contrasts),
                               {"forms": {}, "refs": set(), "count": 0})
        f = b["forms"].setdefault(key, {"form": tok, "key": key, "count": 0,
                                        "confirmed": 0, "refs": set(), "lines": []})
        f["count"] += 1
        f["confirmed"] += sure
        f["refs"].add(r["ref"])
        f["lines"].append({"ref": r["ref"], "line": r["line"], "text": r["text"],
                           "confirmed": bool(sure)})
        b["refs"].add(r["ref"])
        b["count"] += 1
    by_key = {k: bk for bk, b in buckets.items() for k in b["forms"]}
    return {"buckets": buckets, "by_key": by_key, "unkeyable": unkeyable}


def attested(idx: dict) -> list[dict]:
    """Every Tier-1 form `gt/ocr/` attests, keyable or not: the lexicon's
    population, out of an `index()`.

    A caller that read the buckets alone would miss the unkeyable ones: `□ña`, whose
    first character is a reader's mark for an unread glyph, and `Kereˊtkun’s`, a stem
    taking an English possessive in U+2019.
    """
    return [f for b in idx["buckets"].values() for f in b["forms"].values()] \
        + list(idx["unkeyable"].values())


def spellings(bucket: dict) -> set[str]:
    """A bucket's distinct spellings, **case aside** — what "the book sets this word
    more than one way" counts, and the one definition `resolve` and `search` share.

    Case is position, not spelling: `keˊlet` in the body, `Keˊlet` opening a sentence and
    `KEˊLET` as a run-in heading are one word, and `_resolve_cased` lets a handle name any
    of them. The ambiguity refusal is for the book disagreeing about *marks* (`vaˊɪrgɪt`
    beside `vaˊɪrg̣ɪt`), which no tool may settle.

    Where any sighting is confirmed, only the confirmed spellings are counted: a reader's slip
    must not make a settled word look contested.
    """
    forms = bucket["forms"].values()
    return {f["form"].casefold() for f in [f for f in forms if f["confirmed"]] or forms}


def _outranked(f: dict, bucket: dict) -> str:
    """Why an unconfirmed spelling gets no key where the word has a confirmed one, or `""`."""
    known = spellings(bucket)
    if f["confirmed"] or f["form"].casefold() in known:
        return ""
    return "only unconfirmed pages spell it so; the confirmed spelling is " + ", ".join(sorted(
        g["form"] for g in bucket["forms"].values() if g["confirmed"]))


def resolve(key: str, root: Path = Path("."), min_pages: int = 1,
            idx: dict | None = None) -> tuple[str | None, str]:
    """A key to its ratified form, or `(None, why)`.

    Refuses an unknown key (a typo or an unattested form), an ambiguous one (the book
    disagrees with itself) and one below the floor.
    """
    idx = idx if idx is not None else index(root, over="read")
    bucket = idx["by_key"].get(key)
    if bucket is None:
        return None, f"no form read so far has the key {key!r}"
    b = idx["buckets"][bucket]
    if key in b["forms"] and (why := _outranked(b["forms"][key], b)):
        return None, f"{key!r}: {why}"
    # Case variants are one spelling, and the key picks among them.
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
    # An exact key names its own case. The fallback is reached only with an `idx` that
    # `index` did not build.
    if key in b["forms"]:
        return b["forms"][key]["form"], ""
    return next(iter(b["forms"].values()))["form"], ""


# The three cases a form is set in, in the order a handle may climb (`spellings`).
_CASES = ("lowercase", "capitalized", "uppercase")


def _cased(s: str) -> list[str]:
    """The characters of `s` that *have* a case. Not an `isalpha` filter: `ˊ` U+02CA
    passes it and has none."""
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
    U+026A maps to a letter the keying spec does not contain, `ǰ` becomes two characters,
    and `ᴇ` and `ᴀ` map to themselves and would silently ignore the request. Nothing here
    can know what the compositor set for a small-cap `ɪ` in an all-caps heading.

    Characters with no case, combining marks among them, are passed through untouched.

    **An injective key table widens what may be raised** (`table`, the *Materials*'): its
    loader proved that each letter it holds and that letter's capital are one glyph in
    two cases.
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

    The ladder `_resolve_cased` climbs, for a store's alias, which must reach the page
    that sets it above what the store spells. One rule for both: **an attestation enables
    its own case and every case above it, and never descends.**

    A shape the ladder cannot name gets only itself, and must not be guessed into one:
    `Brown Bear` at 1-184 is the river Keiˊñu-weˊem and not the animal. A variant
    `_raise_case` refuses is dropped.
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
    only itself. **The ladder climbs and never descends**: lowering `Kuluˊči` would edit a
    ratified proper name by a keystroke nobody reviewed.

    An exact attestation is always preferred to a derived one.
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


def _stray_mark(form: str) -> str:
    """The first mark of `form` with nothing to sit on, or `""`: a combining mark takes a
    letter, the stress and the palatal dot a letter or each other. No form of either book
    sets one otherwise (2026-12-26)."""
    on = ""                                     # the kind of what stands before
    for c in form:
        kind = ("mark" if unicodedata.category(c)[0] == "M" else
                "raised" if c in "\u02ca\u02d9" else "letter" if c.isalpha() else "")
        if (kind == "mark" and on not in ("mark", "letter")) or (kind == "raised" and not on):
            return c
        on = kind
    return ""


def spell(text: str, root: Path = Path(".")) -> tuple[str, list[str]]:
    """Every `{?key}` in `text` made the form it spells, and why any could not be."""
    refusals: list[str] = []

    def sub(m: re.Match) -> str:
        try:
            form = form_from_key(m.group(1), handle_table(root))
        except ValueError as e:
            refusals.append(f"{m.group(0)} spells nothing: {e}")
            return m.group(0)
        if mark := _stray_mark(form):
            refusals.append(f"{m.group(0)} spells nothing: {unicodedata.name(mark)} has no "
                            "letter under it, and a mark goes after its letter")
            return m.group(0)
        return form
    return SPELLED.sub(sub, text), refusals


def expand(text: str, root: Path = Path("."), min_pages: int = 1,
           idx: dict | None = None) -> tuple[str, list[str]]:
    """Substitute every handle in a line, `{key}` and `{?key}`, or refuse the whole line.

    Returns `(expanded, refusals)`. **Where `refusals` is non-empty the caller must not
    write the line**: a partly expanded one records neither what was read nor what was
    meant. A stray `{` that is not a handle is its own refusal, since the corpus keys no
    brace: the one 1-359 prints is recorded in a note.
    """
    if idx is None and HANDLE.search(text):         # a walk of the whole corpus
        idx = index(root, over="read")
    text, refusals = spell(text, root)

    def sub(m: re.Match) -> str:
        form, why = _resolve_cased(m.group(1), root, min_pages, idx)
        if form is None:
            refusals.append(why)
            return m.group(0)
        return form

    out = HANDLE.sub(sub, text)
    # Only when nothing else refused: an unresolved handle keeps its braces.
    if not refusals and ("{" in out or "}" in out):
        refusals.append(
            "a brace survives in the line and is not a handle this can read — "
            "no page keys a brace, so it is either a mistyped handle or a "
            "character that belongs in a note rather than in the reading")
    return out, refusals


def bare(s: str) -> str:
    """`s` reduced to bare ASCII alphanumerics, casefolded.

    **Applied to the query as well as to the haystack**, so `telqa'p`, `telqap`, `Telqäˊp`
    and its key `Telqa:'p` all meet at `telqap`. ASCII only, because `isalnum()` keeps `ˊ`
    U+02CA. **NFD first**: a query typed at a terminal arrives NFC, where the ASCII test
    would throw `ä` away whole.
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
    from .marks import stem
    idx = idx if idx is not None else index(root)
    form = stem(unicodedata.normalize("NFD", form), root)
    forms = _ratified_forms(idx)
    table = handle_table(root)
    near = []
    if table.reduces:
        want = reduction(form, table)
        near = sorted(({"form": f["form"], "key": f["key"], "pages": len(f["refs"]),
                        "confirmed": f["confirmed"], "refs": sorted(f["refs"])}
                       for f in forms.values()
                       if f["form"] != form and reduction(f["form"], table) == want),
                      key=lambda n: (-n["pages"], n["form"]))
    # `near` is reported beside an exact match too, for a caller that discounts its own
    # page's attestation (the review page).
    if form in forms:
        f = forms[form]
        return {"status": "seen", "form": form, "key": f["key"],
                "pages": len(f["refs"]), "refs": sorted(f["refs"]), "near": near}
    return {"status": "near" if near else "new", "form": form, "key": None,
            "pages": 0, "refs": [], "near": near}


def close_to(form: str, root: Path, idx: dict) -> list[dict]:
    """The ratified forms a new `form` is nearly: the same letters under other marks, or,
    where the key table declares confusion classes, the same reduction.

    Empty for a form the corpus holds, in any case: a word the book sets two ways is in it
    twice. The letters are the *key's*, where a small cap is its letter; in the form
    itself `ɪ` is no ASCII and would drop out."""
    table = handle_table(root)

    def letters(f: str, key: str | None) -> str:
        return reduction(f, table) if table.reduces else bare(key or f)
    if "_letters" not in idx:
        kept: dict[str, list[dict]] = {}
        for f in _ratified_forms(idx).values():
            kept.setdefault(letters(f["form"], f["key"]), []).append(f)
        idx["_letters"] = kept
    form = unicodedata.normalize("NFD", form)
    try:
        key = handle_key(form, table)
    except ValueError:
        key = None
    want = letters(form, key)
    got = idx["_letters"].get(want, []) if len(want) >= 4 else []
    if any(f["form"].casefold() == form.casefold() for f in got):
        return []
    return sorted(got, key=lambda f: (-len(f["refs"]), f["form"]))


#: The fewest letters a word is asked about at: a shorter one is a letter from many.
NEAR_LETTERS = 4


def near_forms(form: str, root: Path, idx: dict) -> list[dict]:
    """The forms the book has that a new one is a letter or a mark away from, or that have
    its letters under other marks (`close_to`), the commonest first. Empty for a form the
    book has, in any case.

    Of the forms found on one page alone, 1 in 12 of *The Chukchee*'s and 1 in 6 of the
    *Materials*' is so near another (2026-12-27): 100 words in 718 pages, 219 in 451."""
    form = unicodedata.normalize("NFD", form).casefold()
    if sum(c.isalpha() for c in form) < NEAR_LETTERS:
        return []
    if "_less" not in idx:
        less: dict[str, list[dict]] = {}
        for f in _ratified_forms(idx).values():
            for s in _one_less(f["form"].casefold()):
                less.setdefault(s, []).append(f)
        idx["_less"] = less
    got: dict[str, dict] = {}
    for s in _one_less(form):
        for f in idx["_less"].get(s, ()):
            known = f["form"].casefold()
            if known == form:
                return []
            if _one_away(form, known):
                got[f["form"]] = f
    got |= {f["form"]: f for f in close_to(form, root, idx)}
    return sorted(got.values(), key=lambda f: (-len(f["refs"]), f["form"]))


def _one_less(s: str) -> set[str]:
    """`s`, and `s` without each of its characters: two words one change apart share one."""
    return {s, *(s[:i] + s[i + 1:] for i in range(len(s)))}


def _one_away(a: str, b: str) -> bool:
    """Is one character added, dropped or changed all that parts them?"""
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b, strict=True)) == 1
    short, long = sorted((a, b), key=len)
    return len(long) - len(short) == 1 and short in _one_less(long)


def compound_parts(form: str) -> list[str]:
    """A hyphened form's elements, as the compositor hyphened it: the pieces of
    two letters or more. Bogoras's hyphen marks a compound whose parts are
    words of their own; an unhyphened form is never split, since that would be
    a morphological analysis and no rule's to make (editor ruling)."""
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
    from .marks import stem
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

    A reader can only look up what it thinks to look up; this offers what the
    neighbourhood was keyed as before the reading.

    **An error-checking aid, never an input to composition.** A form here says what the
    pages before this one were *adjudicated* to hold, and does not license reading this
    page's ink to match. Hence:

      * **A word the book sets more than one way is shown as both, adjacent, with an empty
        `key` on every row**: a reader must see that it is contested, and this must not be
        what settles it.
      * **The handle is the offer, so leaning on it is recorded** in `as_typed`. A form
        pasted from a prompt without one would pass for an independent reading.
      * The preceding `span` scan indices of the same part, and nothing after. A global
        list is `reading counts native`.

    The window is arithmetic on the ref, so a clone with no `scans/` still renders a
    prompt.
    """
    from .refs import norm_ref, parse_ref

    part, num = parse_ref(norm_ref(ref))
    window = {f"{part}-{n:03d}" for n in range(max(1, num - span), num)}
    if not window:
        return []

    idx = index(root, over="read")
    groups = []
    for bucket, b in idx["buckets"].items():
        # On the fold, never on key equality, which would let a reader name one side by
        # spelling it exactly (`test_the_precise_key_is_refused_too`).
        ambiguous = len(spellings(b)) > 1
        rows = []
        for key, f in sorted(b["forms"].items()):
            here = [ln for ln in f["lines"] if ln["ref"] in window]
            if not here or _outranked(f, b):
                continue
            rows.append({"key": "" if ambiguous else key, "form": f["form"],
                         "count": len(here),
                         "confirmed": sum(ln["confirmed"] for ln in here),
                         "pages": len({ln["ref"] for ln in here}),
                         "refs": " ".join(sorted({ln["ref"] for ln in here})),
                         "bucket": bucket, "ambiguous": ambiguous})
        if not rows or len({r["refs"] for r in rows}) < 1 or \
                len(b["refs"]) < min_pages:
            continue
        rows.sort(key=lambda r: (-r["count"], r["form"]))
        groups.append(rows)

    # **Capped by bucket, never by row**, which could cut a contested word in half and
    # show one spelling as though it stood alone.
    groups.sort(key=lambda g: (-sum(r["count"] for r in g),
                               -max(r["pages"] for r in g), g[0]["form"]))
    return [r for g in groups[:most] for r in g]


def _terms(queries: list[str], table) -> list[tuple[str, str]]:
    """Each query as `(casefolded, bare)`, plus its key form where it has one.

    `bare` alone does not reduce the two sides alike: it drops a small cap whole
    (`Taˊn˙ñɪn` to `tannn`), while the key spells it `i_`, whose `i` survives (`tannin`).
    So the query's `handle_key` is searched too. A glyph with no marker makes that raise,
    and the raw query stands alone.

    **A reduction that dropped a letter is no reduction of the query**: a Cyrillic one
    keeps only its Latin letters (`Кэ́lє` to `l`) and would match every form with a tall
    `l`. So `bare` is empty unless only marks and modifier letters fell out.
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
            slip = _outranked(f, b)
            usable = not ambiguous and pages >= min_pages and not slip
            seen.add(bucket)
            rows.append({
                "key": key if usable else "",
                "form": f["form"],
                "count": f["count"],
                "confirmed": f["confirmed"],
                "pages": pages,
                "refs": " ".join(sorted(f["refs"])),
                "ambiguous": ambiguous,
                "near": near is not None,
                "why": (slip if slip else
                        "the book sets this word more than one way" if ambiguous
                        else f"attested on {pages} page(s), below the floor "
                             f"of {min_pages}" if not usable
                        else "a near spelling of the query, not the query: it "
                             "differs by a hook, an accent or a lookalike. Look at "
                             "the scan before you type its key" if near is not None
                        else ""),
            })
    return found


#: What `reading lookup --for PP-NNN` asked and was told, one record per call, beside
#: `counterparts.jsonl`: it makes a reader's "the lookup found nothing" checkable.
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

    Matched as a substring of the key, the bucket, the form and the key's bare-ASCII
    reduction, so `kulu`, `kuluci`, `Kulu'c^i` and the form as printed all reach `Kuluˊči`
    (`_terms`).

    `split` names a hyphenated query's elements when the whole missed and they were
    searched instead, so a widened search says it widened.
    """
    idx = idx if idx is not None else index(root, tick=tick, over="read")
    table = handle_table(root)
    # **Each query runs the whole cascade on its own** (whole, then its elements, then a
    # near spelling) and the rows are merged: run once per call, one query's exact hit
    # would suppress every other query's near pass.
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
    # **The elements of a compound, but only once the whole has missed**: `Aˊtal-Taˊn˙ñɪn`
    # may be held only as its parts. Unconditionally, every match for each element would
    # bury the compound's own row.
    if not _scan(idx, terms, rows, seen, min_pages):
        # `compound_parts` counts letters; `bare` would read a Cyrillic element as empty.
        split = [p for q in queries for p in compound_parts(q) if p != q]
        if split:
            _scan(idx, _terms(split, table), rows, seen, min_pages)
    # **A near spelling, last of all**, for a query taken from a copy that misread the
    # letters (`Нардынен` for `Ӈа́рђынен`). Only once both passes above found nothing, and
    # every row it finds says it is near.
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
        "split": " ".join(split),
        "min_pages": min_pages,
        "forms_indexed": sum(len(b["forms"]) for b in idx["buckets"].values()),
        # **Stated on every run, because an empty result is not a corpus-wide negative**:
        # the selection requires an inventory glyph, or the page's reader to have listed
        # the form in `native` (`detectors.native_corpus_context`).
        "floor": ("forms carrying no inventory glyph are indexed only where a "
                  "restored page's reading listed them as native; an empty result "
                  "is not evidence the corpus lacks the word"),
        # Distinct forms, not occurrences.
        "unkeyable": len(idx["unkeyable"]),
        # Listed native forms no restored line spells: the editor corrected them,
        # or the reader listed a form the text never set. Selected nothing.
        "native_unmatched": len(native_unmatched(root)),
        "matches": rows,
        "context": lines,
    }
