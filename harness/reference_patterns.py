"""The patterns a book's references are found by: rows of `rulings/reference_pattern`.

What a book prints before a number (`Fig.`, `№`), what joins a run of them, how it cites
another's work: each is a regular expression in the rulings database, a row a `kind` and
`name`. This module says which rows there are and what each must be (`NAMES`); `figrefs`
and `citations` run them, and hold no pattern of any book's.

**A kind has all its rows or none** (`incomplete`). A book with none of a kind prints no
such reference. One with some would lose references without a word, and `tei validate`
would agree, since it reads the same rows.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from functools import cached_property, lru_cache

#: Each kind's rows, and how many groups the pattern captures: where there is one, it is
#: the part that is marked or read.
#:
#: Every kind of reference but a note of a text has
#: - `opens`: what a reference starts with, up to its first number.
#: - `number`: one number of the run, captured. Without what a figure's may carry after it,
#:   which is `locants`.
#: - `joins`: what stands between two numbers of one run.
NAMES: dict[str, dict[str, int]] = {
    #: `locants`: the sub-letters after a figure's number (`155, d², e¹`), consumed and never
    #: linked; it must match nothing at all too. `attached`: the whole of what may stand
    #: between a plate and a figure number that is that plate's.
    "figure": {"opens": 0, "number": 1, "joins": 0, "locants": 0, "attached": 0},
    #: `continues`: a plate run that goes on past a figure, tried before `joins`.
    "plate": {"opens": 0, "number": 1, "joins": 0, "continues": 0},
    #: `within`, which a book may do without (`OPTIONAL`): the part named before it, whose
    #: number is captured, ending where `opens` begins (`Part I, ` of `Part I, Chapter V`).
    "chapter": {"opens": 0, "number": 1, "joins": 0, "within": 1},
    #: `opens` holds the cue (`See p.`): a bare page number may be any book's.
    "page": {"opens": 0, "number": 1, "joins": 0},
    #: `issue`, `heading`: what, ending where the sign begins, says it is no reference.
    #: `alone`: a sign that is none for having its line to itself, captured.
    "text": {"opens": 0, "number": 1, "joins": 0, "issue": 0, "heading": 0, "alone": 1},
    #: A note of one text, after that text's number: the note's own number captured.
    "commentary": {"opens": 1},
    #: Another author's work, by the name in front. `locator`: a place in a work, which makes
    #: the name before it a citation. `gap`: what may stand between the two. `volume`: what a
    #: volume's number may have before it. `run`: a title or volume between them, up to three.
    #: `furniture`: the whole of what may stand between a name and a figure or plate that is
    #: that author's. `ibid`: what stands for the work last cited.
    "cited": {"locator": 0, "gap": 0, "volume": 0, "run": 0, "furniture": 0, "ibid": 0},
}


#: Rows a kind is whole without.
OPTIONAL = {("chapter", "within")}


def why_not(kind: str, name: str, pattern: str) -> str:
    """What is wrong with one row, or `""`."""
    if kind not in NAMES:
        return f"kind {kind!r}: one of {', '.join(NAMES)}"
    if name not in NAMES[kind]:
        return f"{kind} has no {name!r}: {', '.join(NAMES[kind])}"
    if not pattern:
        return "the pattern is required"
    try:
        got = re.compile(pattern).groups
    except re.error as e:
        return f"pattern {pattern!r}: {e}"
    if got != NAMES[kind][name]:
        return (f"pattern {pattern!r} captures {got} group(s), and this one must capture "
                f"{NAMES[kind][name]}: write `(?:…)` for the rest")
    return ""


def incomplete(names: Iterable[tuple[str, str]]) -> str:
    """The kinds that have some of their rows and not all, or `""`."""
    have = set(names)
    out = []
    for kind, rows in NAMES.items():
        lacks = [n for n in rows if (kind, n) not in have | OPTIONAL]
        if lacks and any((kind, n) in have for n in rows):
            out.append(f"{kind} has no {', '.join(lacks)}")
    if ("commentary", "opens") in have and ("text", "opens") not in have:
        out.append("commentary has no text to be a note of")
    return "; ".join(out)


class Patterns:
    """One book's, compiled. `at(kind, name)` is a row's, or None where the book has no such
    kind."""

    def __init__(self, rows: Iterable[tuple[str, str, str]]):
        self._text = {(k, n): p for k, n, p in rows}
        self._at = {k: re.compile(p) for k, p in self._text.items()}

    def at(self, kind: str, name: str) -> re.Pattern | None:
        return self._at.get((kind, name))

    def __contains__(self, kind: str) -> bool:
        return any(k == kind for k, _ in self._text)

    def _part(self, name: str) -> str:
        return f"(?:{self._text['cited', name]})"

    @cached_property
    def figure_number(self) -> re.Pattern:
        """A figure's number and its sub-letters."""
        return re.compile(f"{self._text['figure', 'number']}(?:{self._text['figure', 'locants']})")

    @cached_property
    def ibid(self) -> re.Pattern:
        """`Ibid.`, with only furniture between it and the end."""
        return re.compile(rf"{self._part('ibid')}{self._part('furniture')}\Z")

    @cached_property
    def citation(self) -> re.Pattern:
        """What follows a name that is cited: a locator, any title or volume before it."""
        return re.compile(f"{self._part('gap')}{self._part('run')}{{0,3}}{self._part('locator')}")

    def siglum(self, volume: str | None, short_title: str | None) -> re.Pattern:
        """What follows a name cited for the one work with this volume and short title."""
        gap = self._part("gap")
        out = gap
        if volume:
            out += rf"{self._part('volume')}{re.escape(volume)}\b{gap}"
        if short_title:
            out += rf"{re.escape(short_title)}\b{gap}"
        return re.compile(out + self._part("locator"))


@lru_cache(maxsize=16)
def compiled(rows: tuple[tuple[str, str, str], ...]) -> Patterns:
    """The same rows once: they are asked for on every page."""
    return Patterns(rows)
