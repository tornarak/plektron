"""What a marked cross-reference points at, as an id and never an address.

**One resolver, two callers.** `tei generate` writes what the page prints (`<ref
type="figure" n="44">`) and nothing about where that is, because a picture's box moves
without the page being rebuilt. The reading view asks here when it serves a page and
makes a URL of the answer; the joined book (`tei_book`) asks here and writes the id as
`@target`. A rule about what a reference means belongs in this module, so the two cannot
part.

**An answer is an id or the reason there is none**, never the nearest candidate.

It reads no store itself: `of` builds one off the stores, and `web/stores.targets` off
the server's caches.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import addresses, figrefs, folios
from .reference_patterns import Patterns
from .refs import norm_ref, parse_ref

#: What became of a reference to a picture, in the order a reader meets the states: it
#: points at one, or one of the three things that stopped it.
STATES = ("link", "another author's", "outside the book's numbers", "a store declined")

#: The ToC level a chapter named by its roman is. `chapters.LEVEL`.
CHAPTER = 1


# The ids of the joined book. A ToC entry's own id is its division's, and a leaf's is the
# reading view's anchor (`apparatus.anchor`).

def leaf_id(ref: str) -> str:
    return f"leaf-{norm_ref(ref)}"


def note_id(ref: str, n: str) -> str:
    """A footnote: the book numbers them from 1 on every page."""
    return f"note-{norm_ref(ref)}-{n}"


def figure_id(pair: str) -> str:
    """A picture, by the `ref/key` its box has in `gt/fig/`. Never by its number: a
    plate's figures restart at 1."""
    ref, key = pair.split("/")
    return f"fig-{ref}-{key}"


def plate_id(number: str) -> str:
    return f"plate-{number}"


def commentary_id(text: str, n: str, part: str = "") -> str:
    """A note of the 1900 *Materials*' commentary, under its text's ToC id; and under
    `part`, `a` or `b`, where the text is several tales with a set of notes each."""
    return f"c-{text}-{part}-{n}" if part else f"c-{text}-{n}"


def entity_id(ident: str) -> str:
    """`place:uelen` → `place.uelen`: an XML id may not hold a colon."""
    return ident.replace(":", ".", 1)


def annotation_id(ident: str) -> str:
    """`notice:animism` → `notice.animism`, as an entity's."""
    return entity_id(ident)


def authority_id(key: str) -> str:
    """A work's entry in the printed Authorities Quoted, by the store's key for it."""
    return f"authority-{key}"


def word_id(form: str) -> str:
    """A native form's lexicon entry, by its card's own address. The prefix, since an XML
    id may not begin with a digit and a form of unread letters is its hash alone."""
    return f"word-{addresses.lexicon_name(form)}"


@dataclass(frozen=True)
class Targets:
    """One text's lookups. The fields are what `figrefs.resolve` and its two guards
    take, then the ToC, the level a text reads as runs, and the folio index. The ToC and
    the index are asked for when a reference needs them: the index reads every page."""

    names: frozenset
    pats: Patterns
    by_plate: dict
    by_number: dict
    numbered: dict
    plates: frozenset
    figures: frozenset
    plate_captions: dict
    figures_on: Callable
    captions_on: Callable
    toc: Callable[[], list]
    level: int
    folios: Callable[[], dict]
    here: dict

    def picture(self, h: dict) -> dict:
        """Where a reference to a plate or a figure points: `{pairs, label, caption,
        why, state}`. `pairs` is every box, as `ref/key`; empty, and `why` says what
        stopped it.

        **Another author's plate is not a link at all.** Bogoras cites Nelson, Schrenck,
        Murdoch and Sauer by plate number in the words he uses for his own, and `Sauer,
        Plate XIV` collides with this book's. `tei generate` refuses to *mark* one; this
        is the second guard, off `before`, the prose in front.
        """
        # Named before the guards, so a refused reference carries it too.
        out = {"pairs": [], "label": figrefs.label(h), "caption": "", "why": "", "state": ""}
        who = figrefs.foreign_citation(h.get("before") or "", self.names, self.pats)
        if who:
            # `Ibid.` stands where a name would and cannot take a possessive.
            what = "plate" if h["kind"] == "plate" else "figure"
            return out | {"state": STATES[1],
                          "why": ("the work last cited, not this book's" if who == "Ibid."
                                  else f"{who}'s {what}, not this book's")}
        # **The second witness**: whether the book prints such a picture at all, where
        # `foreign_citation` reads the prose before the numeral. Both must pass before a
        # reference is treated as this book's.
        off = figrefs.outside_the_book(h, self.plates, self.figures)
        if off:
            return out | {"state": STATES[2], "why": off}
        r = figrefs.resolve(h, self.by_number, self.by_plate,
                            self.figures_on, self.captions_on, self.numbered)
        # **A plate's caption is the printed list's, and a figure's is the one under the
        # picture**: a plate is several pictures under several captions, none its own.
        caption = r["caption"] or (self.plate_captions.get(h["number"], "")
                                   if h["kind"] == "plate" else "")
        return out | {"pairs": r["pairs"], "caption": caption, "why": r["why"],
                      "state": STATES[0] if r["pairs"] else STATES[3]}

    def folio(self, n) -> tuple[str | None, str]:
        """`(leaf, why)` for a printed page number: the leaf its strongest witness names,
        or none where nothing does or two leaves have equal claim."""
        hits = at_folio(self.folios(), int(n)) if str(n).isdigit() else []
        if len(hits) == 1:
            return hits[0]["ref"], ""
        if not hits:
            return None, f"no leaf is known to be page {n}"
        return None, (f"page {n} is claimed by "
                      + " and ".join(w["ref"] for w in hits))

    def chapter(self, roman: str, part: int | None = None) -> dict | None:
        return chapter_entry(self.toc(), roman, part)

    def text(self, n: str) -> dict | None:
        return text_entry(self.toc(), n, self.level)

    def where(self, h: dict, ref: str) -> tuple[str, str]:
        """`(id, why)` for any reference marked on page `ref`: the id of what it points
        at, or `""` and the reason. That the id exists in a given document is the
        caller's to check."""
        kind, n = h["kind"], h["number"]
        if kind == "note":
            return note_id(ref, n), ""
        means = self.here.get((ref, figrefs.label(h)))
        # A page marks no `№ 5` ruled `none`, so one it does mark is the text of a note's
        # reference (`№ 5, note 2`), which the row is not about.
        if means and (kind, means) != ("text", "none"):
            return ("", "another work's") if means == "none" else (means, "")
        if kind == "page":
            leaf, why = self.folio(n)
            return (leaf_id(leaf), "") if leaf else ("", why)
        if kind == "chapter":
            e = self.chapter(n, cited_part(h, ref))
            return (e["id"], "") if e else ("", f"the Contents has no chapter {n}")
        if kind in ("text", "commentary"):
            t = h.get("text") or n
            e = self.text(t)
            if e is None:
                return "", f"the Contents has no text numbered {t}"
            return (commentary_id(e["id"], n) if kind == "commentary" else e["id"]), ""
        got = self.picture(h)
        if not got["pairs"]:
            return "", got["why"]
        return (plate_id(n) if kind == "plate" else figure_id(got["pairs"][0])), ""


def at_folio(index: dict, n: int | str) -> list[dict]:
    """The folio index's witnesses for page `n` at the strongest rank it has there. More
    than one is two leaves with equal claim. Of a roman number, every leaf that has it: two
    parts of the front matter may each count their own."""
    hits = index.get(n) or []
    if isinstance(n, str):
        return hits
    return [w for w in hits if w["witness"] == hits[0]["witness"]]


def cited_part(h: dict, ref: str) -> int:
    """The part a chapter cited on page `ref` is in: the one the print names (`Part I,
    Chapter V`), else the page's own."""
    return folios.value(h["part"].lower()) if h.get("part") else parse_ref(norm_ref(ref))[0]


def chapter_entry(toc: list[dict], roman: str, part: int | None = None) -> dict | None:
    """The ToC entry of the chapter the prose calls by its roman, in either case.

    `part` counts only where the numbers begin again in each (`counted_in`): a chapter
    numbered through the book is found from any. With no `part`, a number two of them have
    names neither."""
    found = [e for e in toc if (e.get("chapter") or "").lower() == roman.lower()
             and e.get("level") == CHAPTER and e.get("id")
             and (part is None or e.get("counted_in") in (None, part))]
    return found[0] if len(found) == 1 else None


_PART = re.compile(r"part-([0-9]+)")


def addressed(toc: list[dict], first: str, second: str = "") -> dict | None:
    """The chapter at `/chapter/FIRST/SECOND`: `xii/religious-ideas` by its roman, and
    `part-2/xiv-history` by its part and the roman the second half opens with. The title is
    not looked at, since it may have been amended."""
    if m := _PART.fullmatch(first.lower()):
        return chapter_entry(toc, second.partition("-")[0], int(m[1]))
    return chapter_entry(toc, first)


def text_entry(toc: list[dict], n: str, level: int) -> dict | None:
    """The ToC entry of a numbered text, by the number the book prints. Looked up, never
    built into an id."""
    return next((e for e in toc if e.get("number") == n and e.get("id")
                 and e.get("level") == level), None)


def of(root: Path) -> Targets:
    """A text's resolver, straight off its stores."""
    from . import apparatus, chapters, figures
    from .rulings import reference_patterns, references_here
    from .state import load_toc
    from .text import book

    loi = next((r for r in apparatus.load_runs(root) if r.get("kind") == "loi"), {})
    entries = apparatus.store_for(loi, root)["entries"] if loi else []
    boxes: dict[str, list] = {}

    def figures_on(leaf: str) -> list:
        if leaf not in boxes:
            boxes[leaf] = figures.figure_boxes(leaf, root)
        return boxes[leaf]

    plates, figs = printed_numbers(entries)
    toc, folios = load_toc(root), apparatus.folio_index(root)
    return Targets(
        names=apparatus.authority_names(root), pats=reference_patterns(root),
        by_plate=figures.by_plate([e for e in entries if e.get("kind") == "plate"], root),
        by_number=figures.by_number(root), numbered=figures.plate_numbers(root),
        here=references_here(root), plates=plates, figures=figs,
        plate_captions=plate_captions(entries), figures_on=figures_on,
        captions_on=lambda leaf: tuple(
            c["text"] for c in book(root).captions(leaf).values()),
        toc=lambda: toc, level=chapters.level(root), folios=lambda: folios)


def printed_numbers(entries: list[dict]) -> tuple[frozenset, frozenset]:
    """`(plates, figures)`: every picture number the printed List of Illustrations
    carries, whether or not anyone has boxed the picture yet."""
    plates = frozenset(str(e["number"]) for e in entries
                       if e.get("kind") == "plate" and e.get("number"))
    figs = frozenset(str(n) for e in entries if e.get("kind") == "figure"
                     for n in e.get("numbers") or ())
    return plates, figs


def plate_captions(entries: list[dict]) -> dict[str, str]:
    """`{plate number: its caption in the printed List of Illustrations}`."""
    return {str(e.get("number")): e.get("caption") or "" for e in entries
            if e.get("kind") == "plate"}
