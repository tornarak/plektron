"""An entry's file as parts that can be changed, written back with the rest as it stood.

It holds what the file holds: a rare form is its `{key}` here, and `names.stored` makes one.
What a file *means* is `entities.parse`'s, which every change is put through before it is
written (`entities.check(would=…)`).
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .entities import (
    _FIELD,
    _HDR,
    _ROW,
    _SECTION,
    ALIAS_COLUMNS,
    ALIASES,
    DISAMBIG,
    UNWRITTEN,
    _cells,
)
from .layout import stem

#: The order fields are written in.
ORDER = ("by", "review", "within", "part-of", "geo", "area", "frame", "link", "authority",
         "image", "image-source", "image-caption")


@dataclass
class EntryFile:
    ident: str
    name: str
    fields: list[tuple[str, str]] = field(default_factory=list)
    #: `{"aliases" | "aliases: STEM": rows}`, a row its cells in `ALIAS_COLUMNS`' order.
    tables: dict[str, list[list[str]]] = field(default_factory=dict)
    gloss: str = UNWRITTEN

    @classmethod
    def read(cls, text: str) -> EntryFile:
        head, marks = _HDR.search(text), list(_SECTION.finditer(text))
        out = cls(f"{head[1]}:{head[2]}", head[3],
                  [(f[1], f[2]) for f in _FIELD.finditer(text[:marks[0].start()] if marks
                                                         else text)])
        for m, end in zip(marks, [*(m.start() for m in marks[1:]), len(text)], strict=True):
            part = text[m.end():end].strip("\n")
            if m[1] == "gloss":
                out.gloss = part
            else:
                _, _, *rows = [(_cells(r[1]) + [""] * 6)[:6] for r in _ROW.finditer(part)]
                out.tables[m[1]] = rows
        return out

    def text(self) -> str:
        fields = "".join(f"- {k}: {v}\n" for k, v in self.fields)
        return (f"# {self.ident} — {self.name}\n\n{fields}\n"
                + "".join(f"## {name}\n\n{_table(rows)}\n" for name, rows in self.tables.items())
                + f"## gloss\n\n{self.gloss.strip() or UNWRITTEN}\n")

    def get(self, key: str) -> str:
        return next((v for k, v in self.fields if k == key), "")

    def set(self, key: str, *values: str) -> None:
        """A field's lines, each value one; none takes the field out. Where it stood, or in
        its place by `ORDER`."""
        new = [(key, v) for v in values if v]
        at = next((i for i, (k, _) in enumerate(self.fields) if k == key), None)
        rest = [f for f in self.fields if f[0] != key]
        if at is None:
            at = next((i for i, (k, _) in enumerate(rest)
                       if k in ORDER and ORDER.index(k) > ORDER.index(key)), len(rest))
        self.fields = [*rest[:at], *new, *rest[at:]]

    @property
    def marks(self) -> tuple[str, str]:
        return self.get("by"), self.get("review")

    def rows(self, book: str = "") -> list[list[str]]:
        """The rows of one book's table, opened after the others where it has none; with no
        `book`, those every book reads."""
        return self.tables.setdefault(f"{ALIASES}: {book}" if book else ALIASES, [])


    def add(self, form: str, book: str, marks: tuple[str, str], lang: str = "",
            auto: str = "no", note: str = "") -> None:
        """A spelling, whose marks are said only where they are not its entry's."""
        self.rows(book).append([form, lang, auto, note,
                                *(("", "") if marks == self.marks else marks)])

    def mark(self, by: str, review: str) -> None:
        """The entry's marks alone: each spelling keeps those it had."""
        was = self.marks
        for rows in self.tables.values():
            for r in rows:
                had = r[4] or was[0], r[5] or was[1]
                r[4:] = ("", "") if had == (by, review) else had
        self.set("by", by)
        self.set("review", review)

    def read_by(self, who: str, book: str,
                mine: Callable[[str, str], bool] = lambda by, review: True) -> None:
        """The entry and each spelling a book sees read by `who`, those whose marks are
        `mine` to give. Another book's spelling that stood at the entry's marks is given them
        in its row, since what a reader affirms is what is shown here."""
        by, was = self.marks
        self.mark(by, who if mine(by, was) else was)
        for r in (r for t in (ALIASES, f"{ALIASES}: {book}") for r in self.tables.get(t, ())):
            had = (r[4] or by, r[5] or self.marks[1])
            if mine(*had):
                r[4:] = ("", "") if (had[0], who) == self.marks else (had[0], who)


def approve_text(text: str, root: Path) -> str:
    """An entry's file, or a card's, approved from this text."""
    if text.lstrip().startswith(f"# {DISAMBIG}:"):            # a card's file has no spellings to mark
        first = _SECTION.search(text)
        head = text[:first.start()] if first else text
        return re.sub(r"^(- review:) *\S+", r"\1 ed", head, count=1, flags=re.M) + text[len(head):]
    e = EntryFile.read(text)
    e.read_by("ed", stem(root))
    return e.text()


def _table(rows: list[list[str]]) -> str:
    """An alias table, its last two columns there only where a row needs them."""
    wide = 6 if any(r[4] or r[5] for r in rows) else 4
    # An empty cell is `| |`: two spaces are sentence spacing to `corpus normalize`.
    return "".join(re.sub(r"\|  (?=\|)", "| ", line) + "\n" for line in (
        f"| {' | '.join(ALIAS_COLUMNS[:wide])} |", "|" + "---|" * wide,
        *(f"| {' | '.join(r[:wide])} |" for r in rows)))
