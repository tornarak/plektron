"""What a native word's card says of it, off the dictionary's rows.

**One reading, two callers**: the site's card (`web/edition`) and the joined book's
lexicon (`tei_book.lexicon_div`). It reads no store: the rows and the forms that have a
card are the caller's.
"""
from __future__ import annotations

from collections.abc import Set

from .rulings import Meaning, headword, in_quotes, in_short, meaning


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
        "reading": {"gloss": in_quotes(m.gloss), "note": m.description}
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
