"""What a native word's card says of it, off the dictionary's rows.

**One reading, two callers**: the site's card (`web/edition`) and the joined book's
lexicon (`tei_book.lexicon_div`). It reads no store: the rows and the forms that have a
card are the caller's.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Set
from functools import lru_cache

from .rulings import SEVERAL, Meaning, described, headword, in_quotes, in_short, meaning


def reading(rows: dict[str, Meaning], form: str, carded: Set[str]) -> dict:
    """What the dictionary says the form means: the gloss and description (`reading`, its
    word's where its own row has neither), the word it is a spelling of, or with `tags` the
    plural or the like of, and what that word means (`word_means`); its other spellings that
    have a card, and the word's tagged forms (`forms`). All `#llm`. `remark` is the form's own
    longer note, `{text, approved}`, or None."""
    m, head = meaning(rows, form), headword(rows, form)
    tags = rows[form].tags if form in rows else ""
    of = meaning(rows, head) if tags and head != form else None
    own = rows.get(form)
    return {
        "remark": {"text": own.remark, "approved": own.approved} if own and own.remark else None,
        "reading": {"gloss": in_quotes(m.gloss), "note": described(m.description)}
                    if m and (m.gloss or m.description) else None,
        "word": head if head != form and (tags or head in carded) else "",
        "word_carded": head in carded, "tags": tags,
        "word_means": in_short(of) if of else "",
        "spellings": sorted(f for f in rows if f != form and (tags or f != head) and f in carded
                            and headword(rows, f) == head and rows[f].tags == tags
                            and (head != form or rows[f].word)),
        "forms": sorted((rows[f].tags, f) for f in rows if not tags and f in carded
                        and rows[f].word == head and rows[f].tags),
    }


@lru_cache(maxsize=4)
def _finder(carded: frozenset[str]) -> re.Pattern | None:
    """Any of the forms standing whole, the longest first. After a hyphen it is part of a
    longer word; before one it is whole where English follows (`keˊlᴇ-woman`). **A form with
    nothing in it but plain letters is not looked for**, being perhaps an English word."""
    forms = sorted((f for f in carded if not f.isascii()), key=lambda f: (-len(f), f))
    letter = r"[\w\u0300-\u036f˙]"
    return re.compile(
        rf"(?<!{letter})(?<!-)(?:{'|'.join(map(re.escape, forms))})"
        rf"(?!{letter}|-(?![A-Za-z]{{3,}}(?!{letter})))") if forms else None


def parts(words: str, form: str, carded: Set[str]) -> list[tuple[str, str]]:
    """What is said of `form`, in pieces: `(the text, the form whose card it leads to, or
    "")`. A native word a meaning names leads to its own card, by the spelling alone."""
    find, out, at = _finder(frozenset(carded)), [], 0
    for m in find.finditer(words) if find else ():
        if m[0] != form:
            out += [(words[at:m.start()], ""), (m[0], m[0])]
            at = m.end()
    return [p for p in [*out, (words[at:], "")] if p[0]]


def words_of(phrase: str, carded: Set[str]) -> list[tuple[str, str]]:
    """A phrase's words, each once: `(the word, the form whose card it leads to, or "")`.
    Every word of it is native, so one in plain letters leads to its card too."""
    from .detectors import EDGE_PUNCT
    words = dict.fromkeys(w.strip(EDGE_PUNCT) for w in phrase.split())
    return [(w, w if w in carded else "") for w in words if w]


def tongues(said: Iterable[str], ruled: str) -> list[str]:
    """The languages a form is of. **A page's tag holds one code**, so it says `mul` for a
    word of several, and the ruling (`ruled`, its codes) says which. `mul` is left only for
    a word the ruling gives to no one language."""
    codes = ruled.split()
    out = {c for la in said for c in (codes if la == SEVERAL and len(codes) > 1 else [la])}
    return [*(c for c in codes if c in out), *sorted(out - set(codes))]
