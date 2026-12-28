"""How a word of the text's own prose is put into English: rows of the book's dictionary.

A word that comes back through a book («пологъ», the sleeping part of a tent) must come out
the same way each time, whoever translates the page. Its row is one of `rulings/dictionary`
like any other, its English in `description` or in the word another book has for the thing
(`same_as`). It wants no language ruled for it, since it is in the text's own, and marks and
links nothing on the page.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .layout import lang
from .names import keyed, ordinary

_WORD = re.compile(r"[^\W\d_]+(?:[-\u0300-\u036f]+[^\W\d_]+)*")


def own_word(root: Path, form: str) -> bool:
    """Could `form` be a word of the text's own prose, where that is not English: spelled in
    letters no notation has?"""
    return lang(root) != "en" and not form.isascii() and ordinary(form, root)


def head(root: Path, word: str) -> str:
    """What a word is looked up by, whatever its ending: its dictionary form where the
    prose's language has a rule for that. A stress the print marks is no letter of it."""
    if lang(root) == "ru":
        from .russian import lemma
        plain = "".join(c for c in unicodedata.normalize("NFD", word) if c not in "\u0300\u0301")
        return lemma(plain)[0].lower()
    return word.lower()


def _bare(h: str) -> str:
    """A dictionary form without its last vowel: the language's rule finds `таньг` for the
    cases of a word it does not know and leaves `таньга` as it is."""
    return h.rstrip("аяоеуюыиіьъй")


def find(root: Path, known: dict[str, dict], word: str) -> dict | None:
    """The row of `rows` a word in any ending is of."""
    h = head(root, word)
    bare = _bare(h)
    return known.get(h) or (next((r for k, r in known.items() if _bare(k) == bare), None)
                            if bare else None)


def rows(root: Path) -> dict[str, dict]:
    """`{head: row}`: every word of the text's own prose the dictionary has, with its
    English."""
    from .rulings import dictionary, languages, meaning
    prose, ruled, held = lang(root), languages(root), dictionary(root)
    out: dict[str, dict] = {}
    for form in sorted(held):
        code = ruled.get(form, ("", ""))[0]
        if code != prose if code else not own_word(root, form):
            continue
        m = meaning(held, form)
        if m is None or not (m.description or m.there):
            continue
        there = f"{{{m.there.book}:{_key(root, m.there.book, m.there.form)}}}" if m.there else ""
        out.setdefault(head(root, form), {
            "word": keyed(form, root), "as": "; ".join(filter(None, (there, m.description)))})
    return out


def _key(root: Path, book: str, form: str) -> str:
    from .names import key_of
    from .rulings_db import root_of
    return key_of(form, root_of(root, book)) or form


def of_text(root: Path, texts: list[str], known: dict[str, dict] | None = None) -> list[dict]:
    """The dictionary's rows for the words of these texts, in the order they occur."""
    known = rows(root) if known is None else known
    if not known:
        return []
    got: dict[str, dict] = {}
    for w in dict.fromkeys(w for t in texts for w in _WORD.findall(t)):
        if r := find(root, known, w):
            got.setdefault(r["word"], r)
    return list(got.values())


#: Another book's word for the thing, in place of English: `{chukchi:Ta'n*n~i_n}`.
_THERE = re.compile(r"\{([\w-]+:[^{}]+)\}")


def say(root: Path, word: str, english: str, by: str, commit: bool = False) -> dict:
    """Propose the English of a word, or give back what the dictionary has for it already.
    `english` may name another book's word for the thing by its key."""
    from . import rulings_db as db
    word = unicodedata.normalize("NFD", word.strip())
    if had := find(root, rows(root), word):
        return {**had, "state": "there already", "errors": []}
    if not own_word(root, word):
        raise ValueError(f"{word!r} is no word of the text's own prose: a native one is "
                         "`ruling add`'s")
    there = _THERE.fullmatch(english)
    row = {"form": word, "word": "", "tags": "", "same_as": db.same_word(root, there.group(1)) if there else "",
           "gloss": "", "description": "" if there else english, "remark": "", "note": ""}
    got = db.write(root, {"dictionary": [row]}, by, commit=commit)
    return {"word": word, "as": english, "state": "proposed", "errors": got["errors"]}
