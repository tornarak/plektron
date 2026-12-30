"""A leaf's page number, where nothing else in the book's stores has it.

A page of text says its own number (`<pb n>`), and a printed list's store says its leaves'.
A full-page picture or a part's title page has neither: it is out of the text, so nobody
reads its running title. `gt/zones/_folios.json` holds the editor's word on such a leaf and
`llm/zones/_folios.json` an agent's, `{ref: {"n": "90", "printed": true}}`. `printed` is
whether the leaf prints it: a title page counts in the numbering and says nothing.

`apparatus.folio_index` joins them to the other witnesses. **Nothing here is inferred**: a
number no leaf answers to is listed (`missing`), and someone looks.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from . import corrections as _corr
from .atomic import write_atomic
from .refs import norm_ref, parse_ref

STORE = "_folios.json"
OWN, AGENTS = "gt/zones", "llm/zones"

#: A folio as the index keys it: a whole number, or a roman numeral in small letters.
type Key = int | str

_ROMAN = re.compile(r"(?=[ivxlc])(?:x[cl]|l?x{0,3}|c{1,3})(?:ix|iv|v?i{0,3})")
_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


class Folio(NamedTuple):
    n: Key
    printed: bool
    rank: str


def key(v) -> Key | None:
    """What a page number is looked up by: `28`, `"28"`, `"VI"`, `"[vi]"`. None for anything
    that is no page number."""
    if v is None or isinstance(v, bool):
        return None
    s = str(v).strip().strip("[]").lower()
    if s.isdecimal() and s.isascii():
        return int(s) or None
    return s if _ROMAN.fullmatch(s) else None


def value(k: Key) -> int:
    """How far along its own numbering a folio stands."""
    if isinstance(k, int):
        return k
    ns = [_VALUES[c] for c in k]
    return sum(-n if n < max(ns[i:]) else n for i, n in enumerate(ns))


def roman(n: int) -> str:
    out = ""
    for v, s in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"),
                 (5, "v"), (4, "iv"), (1, "i")):
        out += s * (n // v)
        n %= v
    return out


def shown(k: Key) -> str:
    """As a reader is told it: `28`, `VI`."""
    return str(k).upper()


def order(k: Key) -> tuple[bool, int]:
    """The front matter's numbers before the book's."""
    return isinstance(k, int), value(k)


def files(root: Path) -> list[Path]:
    return [Path(root) / d / STORE for d in (OWN, AGENTS)]


def recorded(root: Path) -> dict[str, Folio]:
    """What the two stores say, the editor's before an agent's."""
    out: dict[str, Folio] = {}
    for p, rank in zip(files(root), ("#gt", "#llm"), strict=True):
        for ref, said in _corr.read_rulings(p).items():
            if ref.startswith("_") or norm_ref(ref) in out:
                continue
            k = key(said.get("n"))
            if k is None:
                raise ValueError(f"{p}: {ref}: {said.get('n')!r} is no page number")
            out[norm_ref(ref)] = Folio(k, bool(said.get("printed", True)), rank)
    return out


def record(ref: str, n: str | None, printed: bool, root: Path, store: str = OWN) -> None:
    """Write one leaf's number, or with no `n` take it out."""
    ref, p = norm_ref(ref), Path(root) / store / STORE
    held = {r: v for r, v in _corr.read_rulings(p).items() if not r.startswith("_")}
    was = dict(held)
    if n:
        k = key(n)
        if k is None:
            raise ValueError(f"{n!r} is no page number: 90, or VI")
        held[ref] = {"n": shown(k), "printed": printed}
    else:
        held.pop(ref, None)
    if held == was:
        return
    about = ("Page numbers of leaves that are not text, which nothing else records. "
             "`printed` is whether the leaf prints it. Keyed PP-NNN.")
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps({"_about": about} | {r: held[r] for r in sorted(
        held, key=parse_ref)}, ensure_ascii=False, indent=1) + "\n")


def missing(keys: Iterable[Key]) -> list[Key]:
    """The numbers no leaf answers to between the first on file and the last, in each of the
    book's two numberings."""
    out: list[Key] = []
    keys = list(keys)
    for arabic in (False, True):
        have = {value(k) for k in keys if isinstance(k, int) is arabic}
        if have:
            gap = sorted(set(range(min(have), max(have))) - have)
            out += gap if arabic else [roman(n) for n in gap]
    return out


def spans(keys: list[Key]) -> str:
    """`90, 92, 156–157`."""
    runs: list[list[Key]] = []
    for k in keys:
        if runs and type(runs[-1][-1]) is type(k) and value(k) == value(runs[-1][-1]) + 1:
            runs[-1].append(k)
        else:
            runs.append([k])
    return ", ".join(shown(r[0]) + (f"–{shown(r[-1])}" if len(r) > 1 else "") for r in runs)
