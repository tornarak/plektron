"""What a leaf is called to a reader: `p. 28`, `p. VI (Introduction)`, `Plate IX, facing
p. 167`, `blank after p. 28`.

A scan's code (`1-048`) is how the stores and the tools name a leaf, and no reader knows it.
`names` is the one place it is turned into words, and `Citer` puts them in authored prose,
where an entry cites a page by its code (`chukchi-1-048`): the code stays in the file, exact.

**No number is worked out**: one the leaf does not print is on file as such (`folios.py`),
and the tooltip says so.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import NamedTuple

from . import apparatus, folios
from .layout import BARE_REF_RE, CITED_REF_RE, page_files, ref_of
from .refs import norm_ref, parse_ref


class Name(NamedTuple):
    n: str
    """The number, `28` or `VI`; "" where the leaf has none."""
    said: str
    scan: str
    """The tooltip: which scan it is, and whether its number is printed."""
    url: str
    """Where it is shown, under the reading view's mount; "" where it is not."""


class Names(dict[str, Name]):
    """`{ref: Name}`; a leaf the book does not have goes by its code."""

    def __missing__(self, ref: str) -> Name:
        return Name("", ref, f"scan {ref}", "")


def span(leaves: list[Name]) -> str:
    """A run of leaves, by the first and last that have a number: `pp. 11–32`."""
    on = [n for n in leaves if n.n]
    if len(on) < 2:
        return (on or leaves)[0].said
    a, b = on[0], on[-1]
    # Where a number stands in two parts of the book, the part is said once.
    part = b.said[len(f"p. {b.n}"):] or a.said[len(f"p. {a.n}"):]
    return f"pp. {a.n}–{b.n}{part}"


#: What a leaf with no number is called, before its place.
_NOUNS = {"plate": "plate", "blank": "blank", "cover": "cover", "map": "map",
          "apparatus": "leaf"}


def names(root: Path, index: dict | None = None, among: list[dict] | None = None,
          refs: list[str] | None = None, served: Callable[[str], bool] = lambda _: True
          ) -> Names:
    """`{ref: its Name}` for every leaf of the book. `index` and `among` are the folio index
    and the runs, `refs` the leaves, each built here unless the caller has it. `served` says
    which leaves a view shows: another has no address."""
    from .figures import by_plate
    from .paths import all_refs, all_scans
    from .zones import load_splits
    root = Path(root)
    index = apparatus.folio_index(root) if index is None else index
    among = apparatus.runs(root) if among is None else among
    kinds, own = load_splits(root), folios.recorded(root)
    number: dict[str, folios.Key] = {}
    for k, ws in index.items():
        for w in ws:
            number.setdefault(w["ref"], k)
    if refs is None:
        try:
            refs = all_scans(root)
        except FileNotFoundError:               # a clone: `scans/` is not in git
            refs = []
        refs = sorted({*map(norm_ref, refs), *kinds, *number, *all_refs(root, "gt/ocr"),
                       *(ref_of(p.stem, root) for p in page_files(root / "tei", ".xml", root)),
                       *(norm_ref(r) for run in among for r in run.get("refs") or [])},
                      key=parse_ref)
    held = {norm_ref(r): run for run in reversed(among) for r in run.get("refs") or []}

    def title(run: dict) -> str:
        return run.get("title_en") or (
            "Contents" if run.get("kind") == "toc" else run.get("title") or "")

    loi = next((r for r in among if r.get("kind") == "loi"), None)
    plates = [e for e in apparatus.store_for(loi, root)["entries"]
              if e.get("kind") == "plate"] if loi else []
    faces = {str(e.get("number")): e.get("opposite_folio") for e in plates}
    plate = {h["ref"]: n for n, h in by_plate(plates, root).items()} if plates else {}

    def called(ref: str, i: int) -> str:
        if (k := number.get(ref)) is not None:
            part = title(held[ref]) if len({w["ref"] for w in index[k]}) > 1 and ref in held else ""
            return f"p. {folios.shown(k)}" + (f" ({part})" if part else "")
        if n := plate.get(ref):
            return f"Plate {n}" + (f", facing p. {faces[n]}" if faces.get(n) else "")
        run, kind = held.get(ref), kinds.get(ref, "")
        if run and kind not in ("plate", "blank", "cover") and title(run):
            return title(run)
        if kind == "blank" and i and (n := plate.get(refs[i - 1])):
            return f"back of Plate {n}"
        noun = _NOUNS.get(kind, "page")
        back = next((number[r] for r in reversed(refs[:i]) if r in number), None)
        on = next((number[r] for r in refs[i:] if r in number), None)
        return (f"{noun} after p. {folios.shown(back)}" if back is not None else
                f"{noun} before p. {folios.shown(on)}" if on is not None else noun)

    out = Names()
    seen: dict[str, int] = {}
    for i, ref in enumerate(refs):
        said = called(ref, i)
        seen[said] = seen.get(said, 0) + 1
        if seen[said] > 1:
            said += f" ({seen[said]})"
        k = number.get(ref)
        off = ref in own and not own[ref].printed
        place = apparatus._place(ref, root, among=[held[ref]] if ref in held else [])
        anchor = place["anchor"] and (apparatus.anchor("folio", k) if k else place["anchor"])
        if k and not place["run"] and len({w["ref"] for w in index[k]}) == 1:
            place["url"] = f"/page/{k}"         # a page of its own, at its own number
        out[ref] = Name(folios.shown(k) if k else "", said,
                        f"scan {ref}" + ("; the page does not print its number" if off else ""),
                        place["url"] + (f"#{anchor}" if anchor else "") if served(ref) else "")
    return out


# --------------------------------------------------------------- citations in prose

#: What may stand between two pages of one book cited together, and whether it is a range.
_BETWEEN = {", ": False, " and ": False, ", and ": False, " or ": False,
            " to ": True, "–": True, "-": True}
_LEAD = re.compile(r"\b(?:pp?\.|scans?)\s+$")


class Book(NamedTuple):
    """A book a citation may name. `link` makes a leaf's address of its `(ref, Name)`; ""
    is no link."""
    title: str
    names: dict[str, Name]
    link: Callable[[str, Name], str]


class Citer:
    """Puts page numbers for the scan codes in authored prose. `own` is the stem of the book
    being read, whose pages need no title; `books` gives any book by its stem; `bare` takes
    `1-044` for a page of `own` where it says so, which only a book's own notes mean by it."""

    def __init__(self, own: str, books: Callable[[str], Book | None],
                 bare: Callable[[str], bool] | None = None):
        self.own, self.books, self.bare = own, books, bare

    def _cited(self, text: str) -> list[tuple[int, int, str, str]]:
        got = [(m.start(), m.end(), m[1], m[2]) for m in CITED_REF_RE.finditer(text)]
        if self.bare:
            # After "p." the same figures are a range of pages.
            got += [(m.start(), m.end(), self.own, m[1]) for m in BARE_REF_RE.finditer(text)
                    if self.bare(m[1]) and not _LEAD.search(text[:m.start()])]
        return sorted(got)

    def __call__(self, text: str) -> str:
        """`text`, already escaped, with each citation in words."""
        groups: list[tuple[list[tuple[int, int, str, str]], list[str]]] = []
        for c in self._cited(text):
            book = self.books(c[2])
            if book is None or norm_ref(c[3]) not in book.names:
                continue
            if groups and (last := groups[-1][0][-1])[2] == c[2] \
                    and text[last[1]:c[0]] in _BETWEEN:
                groups[-1][1].append(text[last[1]:c[0]])
                groups[-1][0].append(c)
            else:
                groups.append(([c], []))
        out, at = [], 0
        for cites, between in groups:
            lead = _LEAD.search(text, at, cites[0][0])
            out += [text[at:lead.start() if lead else cites[0][0]], self._said(cites, between)]
            at = cites[-1][1]
        return "".join([*out, text[at:]])

    def _said(self, cites: list, between: list[str]) -> str:
        stem = cites[0][2]
        book = self.books(stem)
        assert book is not None
        hits = [(norm_ref(c[3]), book.names[norm_ref(c[3])]) for c in cites]
        paged = all(n.n for _, n in hits)

        def one(ref: str, name: Name, words: str) -> str:
            href = book.link(ref, name)
            far = ' target="_blank"' if stem != self.own else ""
            return (f'<a class="pageref"{far} href="{escape(href)}" '
                    f'title="{escape(name.scan)}">{escape(words)}</a>' if href else escape(words))
        if paged and len(hits) > 1:
            said = "pp. " + one(*hits[0], hits[0][1].said[3:])
            for sep, (ref, name) in zip(between, hits[1:], strict=True):
                said += ("–" if _BETWEEN[sep] else sep) + one(ref, name, name.said[3:])
        else:
            said = one(*hits[0], hits[0][1].said)
            for sep, (ref, name) in zip(between, hits[1:], strict=True):
                said += (" to " if _BETWEEN[sep] else sep) + one(ref, name, name.said)
        return said if stem == self.own else f"<em>{escape(book.title)}</em>, {said}"
