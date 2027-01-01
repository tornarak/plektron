"""Search `edition/authorities.json` — the book's own bibliography, as a lookup.

**Nothing here decides which work a citation names** (docs/apparatus.md). A name is
ambiguous (three Krauses, four Jochelsons), so every hit is returned, never one, each
with `matched`, the field that caught it; the ranking sorts and does not filter. No hit is
a legitimate outcome too: the printed list says it is open (folio 9).

Matching is word-set containment, as in `state.toc_search`: this *checks* a citation
someone has read, and a fuzzier match manufactures confirmation. Only `printed` is a
case-folded substring test, for a string copied off the page verbatim.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .state import _norm_words

# Rank order, strongest first. `matched` names one of these.
TIERS = ("key", "siglum", "author", "title", "printed")

_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5,
          "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}

# A page locator, in the forms the book's footnotes set it. Must be removed before a bare
# integer is read as a volume, or the page number becomes the volume.
_PAGE_RE = re.compile(r"\bpp?\.\s*[\d]+(?:\s*[-–,]\s*\d+)*", re.I)

# Above this, a bare integer is a year, not a volume (`Bogoras 1902`). The book cites no
# volume higher than X.
_MAX_VOLUME = 20


def parse_citation(query: str) -> tuple[str, int | None]:
    """Split a footnote-form citation into search text and a volume.

    `Dall, I, p. 375.` gives `("Dall", 1)`. The page locator goes first, wherever it
    sits; the first token that is exactly a roman numeral or a small integer is the
    volume; the rest is search text in the order given.

    **Never split on commas alone**: the print sets both `Maydell I, p. 331.` and
    `Krasheninnikoff, II, p. 49.`, so commas and whitespace separate alike.

    The CLI must echo what this took, so that an empty result can be explained.
    """
    vol = None
    keep = []
    for tok in re.split(r"[,\s]+", _PAGE_RE.sub(" ", query)):
        s = tok.strip().rstrip(".")
        if not s:
            continue
        v = _volume(s)
        if v is not None and vol is None and v <= _MAX_VOLUME:
            vol = v
            continue
        keep.append(s)
    return " ".join(keep), vol


def load(root: Path = Path(".")) -> list[dict]:
    """The bibliography, or an error: never an empty list for a missing file, which
    would read as "no such authority"."""
    p = root / "edition/authorities.json"
    if not p.exists():
        raise FileNotFoundError(
            f"{p} — the bibliography is committed and required; "
            "a missing one means the wrong root, not an empty list"
        )
    return json.loads(p.read_text(encoding="utf-8"))["authorities"]


def _volume(v) -> int | None:
    """`II`, `ii`, `2` -> 2. None for anything unparseable, which widens the search."""
    if v is None:
        return None
    s = str(v).strip().lower().rstrip(".")
    if s.isdigit():
        return int(s)
    return _ROMAN.get(s)


def _siglum(c: dict) -> str:
    """A `cited_as` record as one readable string — `Dall, I`, `Hough, Lamp`.

    One fixed style, not any page's: the print's comma before a volume is not reliable
    (docs/apparatus.md).
    """
    bits = [c.get("name") or ""]
    if c.get("volume"):
        bits.append(str(c["volume"]))
    if c.get("short_title"):
        bits.append(str(c["short_title"]))
    return ", ".join(b for b in bits if b)


def _copy(w: dict) -> str:
    """Which located-copy fields this record carries. See docs/apparatus.md: `#llm` on
    every one of them, so this says a match was *proposed*, not ratified."""
    have = [k for k in ("doi", "url") if w.get(k)]
    return "+".join(have) if have else "-"


def _row(w: dict, matched: str | None = None, cited: str | None = None) -> dict:
    """One compact result record. The key set must be the same in every row and mode:
    TOON's tabular collapse degrades silently on a ragged list."""
    return {
        "key": w["key"],
        "matched": matched,
        "cited_as": cited if cited is not None else (
            " | ".join(_siglum(c) for c in w["cited_as"]) or None),
        "author": w.get("author"),
        "year": w.get("year"),
        "title": (w.get("title") or "")[:70] or None,
        "lang": w.get("lang"),
        "in": w.get("in"),
        "folio": w.get("folio"),
        "copy": _copy(w),
    }


def _hit(w: dict, query: str, q: set[str], volume: int | None):
    """Strongest tier `w` matches `query` at, with the siglum that caught it.

    Returns (tier, cited_as_display) or None. `volume`, when given, excludes on
    **contradiction, not on absence**: a work every one of whose sigla carries a different
    volume drops out at every tier (`Dall, I` must not return `Dall, II` one rank down).
    A work with no siglum, or whose siglum records no volume, stays in.
    """
    if query.strip().lower() == w["key"].lower():
        return "key", None

    if volume is not None and w["cited_as"] and all(
            _volume(c.get("volume")) not in (None, volume) for c in w["cited_as"]):
        return None

    for c in w["cited_as"]:
        if volume is not None and _volume(c.get("volume")) != volume:
            continue
        # The whole reassembled siglum too, so that `Hough, Lamp` matches as typed.
        if q and (q == _norm_words(c.get("name") or "")
                  or q == _norm_words(c.get("short_title") or "")
                  or q == _norm_words(_siglum(c))):
            return "siglum", _siglum(c)

    if q and q <= _norm_words(w.get("author") or ""):
        return "author", None
    for f in ("title", "title_en"):
        t = _norm_words(w.get(f) or "")
        if q and t and q <= t:
            return "title", None

    needle = unicodedata.normalize("NFD", query).casefold()
    for p in w.get("printed", []):
        if needle and needle in unicodedata.normalize("NFD", p.get("text", "")).casefold():
            return "printed", None
    return None


def search(works: list[dict], query: str, volume=None,
           unlocated: bool = False) -> list[dict]:
    """Every work matching `query`, strongest tier first. Never collapses to one.

    An empty query lists the whole store, unranked; with `unlocated`, a worklist.
    """
    vol = _volume(volume)
    q = _norm_words(query or "")
    out = []
    for w in works:
        if unlocated and _copy(w) != "-":
            continue
        if not (query or "").strip():
            out.append(_row(w))
            continue
        h = _hit(w, query, q, vol)
        if h:
            out.append(_row(w, matched=h[0], cited=h[1] if h[1] else _row(w)["cited_as"]))
    if (query or "").strip():
        out.sort(key=lambda r: (TIERS.index(r["matched"]), r["key"]))
    return out


def siglum_forms(cited_as: list[dict]) -> list[str]:
    """Every spelling of one work's printed siglum, longest first.

    A volume yields two spellings, since the book prints both `Maydell I, p. 331.` and
    `Maydell, I, pp. 627-680.`; a short title, always set with the comma, yields one. A
    siglum that is only a surname yields nothing, since it does not say which work:
    `citations.py` links it on its page number.
    """
    out: list[str] = []
    for c in cited_as:
        name, vol, title = c.get("name"), c.get("volume"), c.get("short_title")
        if not name:
            continue
        if vol:
            out += [f"{name}, {vol}", f"{name} {vol}"]
        if title:
            out.append(f"{name}, {title}")
    return sorted(dict.fromkeys(out), key=len, reverse=True)


def siglum_name(cited_as: list[dict]) -> str:
    """The printed siglum as one name — `Maydell, I, II`, `Boas, Central Eskimo`.

    As `Authorities Quoted` sets it, a two-volume work under one name
    (`[Cited, MAYDELL, I, II.]`). Empty where the list records no siglum.
    """
    if not cited_as:
        return ""
    name = cited_as[0].get("name") or ""
    parts = [c.get("volume") or c.get("short_title") or "" for c in cited_as
             if (c.get("name") or "") == name]
    return ", ".join([name, *[p for p in parts if p]])


def sigla(works: list[dict], name: str | None = None) -> list[dict]:
    """The resolution table: one row per `cited_as` entry, not per work.

    A siglum printed over several volumes has one row per volume, so the ambiguity shows.
    Not `authority_names`, which is every name Bogoras cites a work under, a printed
    siglum or none.
    """
    q = _norm_words(name or "")
    out = []
    for w in works:
        for c in w["cited_as"]:
            if q and q != _norm_words(c.get("name") or ""):
                continue
            out.append({
                "name": c.get("name"),
                "volume": c.get("volume"),
                "short_title": c.get("short_title"),
                "key": w["key"],
                "author": w.get("author"),
                "year": w.get("year"),
                "title": (w.get("title") or "")[:60] or None,
            })
    out.sort(key=lambda r: ((r["name"] or "").lower(),
                            _volume(r["volume"]) or 0,
                            r["short_title"] or ""))
    return out


def as_printed(work: dict, text: str) -> str:
    """One of `printed`'s texts with the rule the list sets for an author it has just named.
    The store says that the rule was there and leaves it out of the words."""
    rule = "——— " if work.get("author_printed") == "rule" else ""
    return re.sub(r"^(\[?)", rf"\g<1>{rule}", text)


def record(works: list[dict], key: str) -> dict:
    """One work in full, `printed` blocks included — `printed` is the record and
    the parsed fields lose to it on disagreement."""
    for w in works:
        if w["key"] == key:
            return w
    raise KeyError(f"no authority with key {key!r}; "
                   f"try `harness apparatus authority {key}` to search")
