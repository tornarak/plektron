"""The spellings an entry has from the dictionary: it lists each native name by its main
spelling, and `rulings/dictionary` says which others, plurals and cases are of that word
(`docs/edition.md`, "An entry lists a name once"). Lent as the store is read, and never
written to an entry's file."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

from .layout import stem
from .lookup import case_variants


class _Book:
    """What one book's dictionary says of its spellings."""

    def __init__(self, root: Path, name: str):
        from .rulings_db import of_book
        self.name = name
        self.rows = of_book(root, name, "dictionary")
        self.lang = {r["form"]: r["lang"] for r in of_book(root, name, "language")
                     if r["lang"] != "none" and " " not in r["lang"]}
        self.of = defaultdict(list)
        for r in self.rows:
            # A spelling with a sense of its own is not only its word.
            if r["word"] and (r["tags"] or not (r["gloss"] or r["description"])):
                self.of[r["word"]].append(r)

    def lent(self, t: dict, r: dict, main: str = "") -> dict:
        """The dictionary's row as an alias, claiming what the alias `t` does. Approved
        where both are; `known` says whether the name itself is."""
        return {**t, "form": r["form"], "lang": self.lang.get(r["form"]) or t["lang"],
                "of": main or t["form"], "note": "", "text": self.name, "by": r["by"],
                "known": t["known"] if t["of"] else t["review"] == "ed",
                "review": r["review"] if t["review"] == "ed" else t["review"]}

    def spelt(self, rows: list[dict]) -> Iterator[dict]:
        """Every other spelling of the words these aliases name."""
        for t in rows:
            for word in case_variants(t["form"]):
                yield from (self.lent(t, r) for r in self.of.get(word, ()))


def lend(store: dict[str, dict], files: dict[str, list[dict]], root: Path) -> None:
    """Give each entry its names' other spellings, as alias rows that say what they are `of`.
    `files` holds every row an entry's file lists, whichever book's.

    **A word another book has (`same_as`) reaches that word's entry**, but no person's: a
    name is one word whoever bears it."""
    from .rulings_db import exists
    if not exists(root):
        return
    own = _Book(root, stem(root))
    for rec in store.values():
        _take(rec, own.spelt(rec["aliases"]))
    for name in sorted({r["same_as"].partition(":")[0] for r in own.rows if r["same_as"]}):
        other, there = _Book(root, name), defaultdict(list)
        for i, rec in store.items():
            if rec["class"] == "person":
                continue
            rows = [t for t in files[i] if t["text"] in ("", name)]
            rows += [t for t in rec["aliases"] if t["word"] and not t["of"]]
            for t in [*rows, *other.spelt(rows)]:
                for form in case_variants(t["form"]):
                    there[form].append((i, t))
        for r in own.rows:
            at, _, form = r["same_as"].partition(":")
            for i, t in there.get(form, ()) if at == name else ():
                got = own.lent(t, r, form)
                _take(store[i], [got, *own.spelt([got])])


def repeated(files: dict[str, list[dict]], root: Path) -> Iterator[tuple[str, str]]:
    """`(entry or card, what is wrong)` for each spelling a file lists that the dictionary
    files under a name the same file lists."""
    from .layout import workspace_texts
    from .rulings_db import exists
    for text in workspace_texts(root) if exists(root) else ():
        book = _Book(root, stem(text))
        of = {r["form"]: r["word"] for rows in book.of.values() for r in rows}
        for ident, rows in files.items():
            here = [t["form"] for t in rows if t.get("text", "") in ("", book.name)]
            reached = {v for form in here for v in case_variants(form)}
            for form in here:
                if of.get(form) in reached:
                    yield ident, (f"{form!r} is listed here, and the dictionary of {book.name} "
                                  f"files it under {of[form]!r}, which brings it in: list "
                                  f"only {of[form]!r}")


def _take(rec: dict, rows: Iterable[dict]) -> None:
    """What the entry lists itself stands, with every case it reaches, and each spelling is
    there once."""
    from .entities import form_variants
    has = {t["form"] for t in rec["aliases"]} | {
        f for t in rec["aliases"] if not t["of"]
        for f in form_variants(t["form"], t["lang"] == "ru")}
    for t in rows:
        if t["form"] not in has:
            has.add(t["form"])
            rec["aliases"] = [*rec["aliases"], t]
