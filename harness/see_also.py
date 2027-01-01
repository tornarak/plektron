"""Where else a paragraph's matter is told: a line below it that leads there.

    * See *The Chukchee*, Chapter XXI, section “Eskimo Wars”, p. 656 ↗

A ruling on a block of any book (`rulings_db`, `see_also`), to a place in a book of the
workspace, its own among them. **The row says where, and the page says it in words**: the
chapter, the section and the page number are read off that book as the line is drawn, so none
can go stale. Anything more to be said is an editor's note (`editorial`).

**A place is a section or a page**: `chukchi:chXXI.8`, the book by its stem and the entry by
its id in that book's Contents; or `chukchi-3-120`, a scan. Laid in as a note is, after the
paragraph its words are in (`editorial.lay`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from . import chapters, folios, layout
from .editorial import Note
from .refs import norm_ref

#: The ruling table.
TABLE = "see_also"
#: A section of a book.
_SECTION = re.compile(r"([a-z][a-z0-9-]*):([A-Za-z0-9.]+)")


class Place(NamedTuple):
    book: Path
    #: The Contents entry, or "" for a page.
    section: str
    #: The scan, or "" for a section.
    ref: str


@dataclass(frozen=True)
class See(Note):
    """One line. `text` is the place, as the row names it."""

    @property
    def marker(self) -> str:
        return f"⟦{'See' if self.status == 'ratified' else 'See?'} {self.text}⟧"


def load(root: Path, ref: str) -> list[See]:
    """One page's lines, in the order the table holds them."""
    from .rulings import status_of, stored
    ref = norm_ref(ref)
    return [See(r["src"], r["after"], status_of(r), r["by"], r["goes_to"])
            for r in stored(root, TABLE) if r["page"] == ref]


def place(root: Path, said: str) -> Place:
    """The place a row names. ValueError, and why, for one no book here has."""
    books = {layout.stem(t): t for t in layout.workspace_texts(root)} | {
        layout.stem(root): Path(root)}
    if m := layout.CITED_REF_RE.fullmatch(said):
        stem, section, ref = m[1], "", norm_ref(m[2])
    elif m := _SECTION.fullmatch(said):
        stem, section, ref = m[1], m[2], ""
    else:
        raise ValueError(f"{said!r} is no place: a section is `chukchi:chXXI.8`, a page "
                         "`chukchi-3-120`")
    if (book := books.get(stem)) is None:
        raise ValueError(f"{said!r}: no book {stem!r} here, of {', '.join(sorted(books))}")
    if section and section not in entries(book):
        raise ValueError(f"{said!r}: the Contents of {stem} have no {section}")
    if ref and ref not in readable_refs(book):
        raise ValueError(f"{said!r}: {stem} has no scan {ref}")
    return Place(book, section, ref)


def entries(book: Path) -> dict[str, dict]:
    """A book's Contents, by id."""
    from .state import load_toc
    return {e["id"]: e for e in load_toc(book) if e.get("id")}


def readable_refs(book: Path) -> set[str]:
    """The leaves of a book that it has text for."""
    from .tei_html import readable
    return set(readable(book))


def words(toc: list[dict], level: int, section: str, folio: int | str | None) -> list[str]:
    """What a place is called, widest first: `["Chapter XXI", "section “Slaves”"]`. The page's
    number is the caller's to add. `level` is where the book's chapters stand
    (`chapters.level`); a book of numbered texts has those."""
    from .state import toc_containing
    by, up = {e["id"]: e for e in toc if e.get("id")}, chapters.parents(toc)
    at = section or next(reversed(toc_containing(toc, folio)), "")
    line = []
    while at:
        line.append(by[at])
        at = up.get(at, "")
    whole = next((e for e in line if (e.get("level") or 0) == level), None)
    out = []
    if whole is not None:
        e = chapters.shown(whole)
        called = e.get("title_en") or e.get("title") or ""
        number = whole.get("number") or ""
        part = (f"Part {folios.roman(whole['counted_in']).upper()}, "
                if whole.get("counted_in") else "")
        out.append((f"No. {number}, “{called}”" if number else f"“{called}”")
                   if level > chapters.LEVEL else f"{part}Chapter {number}" if number else f"“{called}”")
    if section and by[section] is not whole:
        e = chapters.shown(by[section])
        # A title the print sets in quotation marks has them once.
        title = e.get("title_en") or e.get("title") or ""
        out.append(f"section “{title.removeprefix('“').removesuffix('”')}”")
    return out


def add(root: Path, ref: str, after: str, goes_to: str, by: str, commit: bool = False) -> dict:
    """Put one line in the database, below the one block of the page that has the words."""
    from . import rulings_db as db
    from .editorial import find
    from .rulings import status_of
    ref = norm_ref(ref)
    row = {"page": ref, "src": find(root, ref, after), "after": after, "goes_to": goes_to}
    db.name_forms(root, TABLE, row)
    if why := db.misplaced(root, TABLE, row):
        raise ValueError(why)
    got = db.rule(root, TABLE, row, by=by, commit=commit, put=False)
    return {"ref": ref, "src": row["src"], "after": row["after"], "goes_to": goes_to,
            "status": status_of(got), "commit": commit}


def lost(root: Path, refs: list[str]) -> list[dict]:
    """Every line whose block or words are gone, which shows still at its block's end where
    there is one, and every line that leads nowhere, which is an error: it shows nothing."""
    from .editorial import blocks
    from .rulings import stored
    from .translation import end_of
    here, out, texts = set(refs), [], {}
    for r in stored(root, TABLE):
        def say(cost: str, why: str, r=r) -> None:
            out.append({"kind": TABLE, "cost": cost, "why": why,
                        "key": " ".join((r["page"], r["src"], r["goes_to"]))})
        if r["page"] in here:
            if r["page"] not in texts:
                texts[r["page"]] = blocks(root, r["page"])
            said = texts[r["page"]].get(r["src"])
            if said is None:
                say("report", "the page has no such paragraph now")
            elif r["after"] and all(end_of(t, r["after"]) < 0 for t in said):
                say("report", "the paragraph does not have the words it follows")
        try:
            place(root, r["goes_to"])
        except ValueError as e:
            say("error", str(e))
    return out
