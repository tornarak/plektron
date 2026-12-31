"""The Chukchi dictionaries of 1937 and 1957 as a second witness to a book's native words.

**A witness against a misreading, never a source** (`counterpart`'s rule, and the firewall's).
Where a dictionary has the word with another consonant, that says where to look on the scan.
What the scan shows is what the text says, and agreement raises no rank: Bogoras heard and
spelled in 1900 as he did.

A word is compared on two things that do not lean on each other:

- its **letters**, each book's put into one plain alphabet by `config/dictionaries.json`. The
  consonants decide. Any vowel matches any other, and an ending may differ in its last letter;
- its **meaning**, the Russian this book prints for it beside the Russian of the dictionary, by
  the stems they share. Neither having the other's stem says nothing: «песецъ» may stand
  beside "Arctic fox" in any words.

`docs/multitext.md`, "The dictionaries", has what was measured. The table is not in git, so a
clone has none, and says so.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

CONFIG = Path("config/dictionaries.json")
BOOKS = {"1937": "1937", "1957": "Moll 1957"}
#: Consonants a word needs to be compared at all: two are in half the words of the language.
LEAST = 3


class NoDictionaries(ValueError):
    """This book names no dictionaries, or their table is not on this machine."""


class Entry(NamedTuple):
    book: str           # `1937` or `1957`
    form: str           # as it prints the word
    russian: str
    english: str        # a model's, of the Russian


class Table(NamedTuple):
    config: dict
    entries: dict[str, tuple[Entry, ...]]       # by the word's `frame`


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def letters(form: str, table: dict[str, str]) -> str | None:
    """`form` in the plain alphabet, or None where it holds a letter `table` does not name."""
    form, out, i = _nfd(form).casefold(), [], 0
    by = _longest_first(tuple(table.items()))
    while i < len(form):
        if hit := next(((k, v) for k, v in by if form.startswith(k, i)), None):
            out.append(hit[1])
            i += len(hit[0])
        elif unicodedata.combining(form[i]) or not form[i].isalpha():
            i += 1
        else:
            return None
    return "".join(out)


@lru_cache(maxsize=8)
def _longest_first(items: tuple[tuple[str, str], ...]) -> list[tuple[str, str]]:
    return sorted(((_nfd(k), v) for k, v in items), key=lambda x: -len(x[0]))


def frame(plain: str, vowels: str) -> str:
    """A word's consonants with a dot for each vowel: `қenur` and `qynur` are one."""
    return "".join("·" if c in vowels else c for c in plain)


def load(root: Path) -> Table:
    from .dispatch import repo_root
    p = Path(root) / CONFIG
    if not p.exists():
        raise NoDictionaries(f"this book names no dictionaries ({CONFIG})")
    config = json.loads(p.read_text(encoding="utf-8"))
    at = repo_root() / config["table"]
    files = sorted(at.glob("*.md"))
    if not files:
        raise NoDictionaries(f"the dictionaries' table is not on this machine: {at} is not in "
                             "git (plektron-nby)")
    return _read(str(p.resolve()), str(at),
                 max(f.stat().st_mtime_ns for f in (p, *files)))


@lru_cache(maxsize=4)
def _read(config_path: str, at: str, _changed: int) -> Table:
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    found: dict[str, list[Entry]] = defaultdict(list)
    for p in sorted(Path(at).glob("*.md")):
        head: list[str] = []
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            if not head:
                head = cells
                continue
            row = dict(zip(head, cells, strict=False))
            for book, column in BOOKS.items():
                for form in _printed(row.get(column, "")):
                    plain = letters(form, config[book])
                    if plain:
                        found[frame(plain, config["vowels"])].append(Entry(
                            book, form, row.get("Russian", ""), row.get("English", "")))
    return Table(config, {k: tuple(dict.fromkeys(v)) for k, v in found.items()})


def _printed(cell: str) -> list[str]:
    """The single words a cell says its book prints. `*` is a spelling made by rule, which no
    book prints, and is left out."""
    out = []
    for part in cell.split(" / "):
        part = re.sub(r"\([^)]*\)|[=≈!?]", " ", part).strip()
        if part and not part.startswith("*") and " " not in part:
            out.append(part)
    return out


#: Russian words that tell of the dictionary, or stand in any gloss.
_ANY = frozenset("""букв книж также отпр множ един прил сущ глаг нареч союз межд который какой
когда если быть есть кого кому него свой один чего чему либо того этот местн русск особый
название вообще""".split())


def stems(russian: str) -> set[str]:
    """The words of a Russian gloss without their endings, old spelling and new alike."""
    s = _nfd(russian).casefold().replace("\u0301", "")
    s = re.sub("и\u0306", "й", re.sub("е\u0308", "е", s))
    s = s.translate(str.maketrans({"ѣ": "е", "і": "и", "ѳ": "ф", "ѵ": "и"}))
    words = (w.removesuffix("ъ") for w in re.findall("[а-я]{4,}", s))
    return {w[:5] if len(w) > 5 else w[:4] for w in words if w not in _ANY}


class Witness(NamedTuple):
    status: str                     # `same`, `differs` or `none`
    sense: bool                     # whether the meanings share a word
    entries: tuple[Entry, ...]      # what the dictionaries print
    ours: str = ""                  # the letter this book has, where it differs
    theirs: str = ""                # and the one they have, in this book's alphabet


def witness(form: str, root: Path, russian: str = "") -> Witness:
    """What the dictionaries say of a word. `differs` is one consonant and no more, never the
    last letter, which is an ending's: with the meaning shared, or where the two letters are
    a tail apart in the print (`confused`)."""
    table = load(root)
    config, said = table.config, stems(russian)
    plain = letters(form.split("’")[0], config["here"])
    word = frame(plain, config["vowels"]) if plain else ""
    if sum(c != "·" for c in word) < LEAST:
        return Witness("none", False, ())

    def told(entries: tuple[Entry, ...]) -> tuple[Entry, ...]:
        return tuple(e for e in entries if said & stems(e.russian))
    if exact := table.entries.get(word):
        return Witness("same", bool(told(exact)), told(exact) or exact)
    consonants = sorted({*config["here"].values()} - {*config["vowels"], ""})
    pairs = {frozenset(p) for p in config["confused"]}
    near: list[Witness] = []
    for i, c in enumerate(word[:-1]):
        if c == "·":
            continue
        for other in consonants:
            entries = table.entries.get(word[:i] + other + word[i + 1:]) if other != c else None
            if entries and (told(entries) or frozenset((c, other)) in pairs):
                near.append(Witness("differs", bool(told(entries)), told(entries) or entries,
                                    _letter(c, config), _letter(other, config)))
    return max(near, key=lambda w: (w.sense, len({e.book for e in w.entries})),
               default=Witness("none", False, ()))


def _letter(plain: str, config: dict) -> str:
    """The letter of this book that stands for one of the plain alphabet."""
    return next(k for k, v in config["here"].items() if v == plain)


def differing(root: Path) -> list[tuple[str, Witness]]:
    """Every single word of the book the dictionaries have with another consonant, but for one
    already ruled to be printed so (`rulings/as_printed`)."""
    from .rulings import dictionary, headword, languages, stored
    lang = load(root).config["lang"]
    rows = dictionary(root)
    settled = {r["form"] for r in stored(root, "as_printed")}
    out = []
    for form, (langs, _status) in sorted(languages(root).items()):
        if lang not in langs.split() or " " in form or form in settled or form[:1] == "-":
            continue
        said = " ".join(rows[f].gloss for f in {form, headword(rows, form)} if f in rows)
        w = witness(form, root, said)
        if w.status == "differs":
            out.append((form, w))
    return out
