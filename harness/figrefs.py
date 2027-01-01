"""The book's cross-references to itself — figure, plate, chapter, page and text.

`scan` reads a string and reports what the *page* prints, by the book's own patterns
(`rulings/reference_pattern`, `reference_patterns.py`); `resolve` takes those spans
plus the figure stores and says where each one points.

**The scan is written into the page; the resolution never is.** `tei generate` marks
each reference (`<ref type="figure" n="44" resp="#mz">44</ref>`, `mark` below), which
`tei validate` re-derives from the printed text. Where one *points* is a join over
`gt/fig/`, which a moved box invalidates, and `stores.render`'s cache key does not name
that store: a `ref/key` baked into its HTML would go on being served. The route splices
the resolution in per request (`web/edition._hang_pictures`).

**Nothing here is a reading**: the resolution is a lookup in stores a human keyed. Where
it does not come back with exactly one answer the reference stays plain text.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Set
from itertools import zip_longest

from .figures import zone_suffix
from .reference_patterns import Patterns
from .refs import figure_number

#: How far back a text's sign looks for what says it is no reference (`issue`, `heading`).
_BEFORE = 24


def _run(text: str, pos: int, kind: str, pats: Patterns) -> Iterator[re.Match]:
    """The numbers of one run, from where its `opens` ended."""
    number = pats.figure_number if kind == "figure" else pats.at(kind, "number")
    joins, continues = pats.at(kind, "joins"), pats.at(kind, "continues")
    while (n := number.match(text, pos)) is not None:
        yield n
        # The continuation first: `joins` takes the comma of `, Fig.` and ends the run.
        s = continues.match(text, n.end()) if continues else None
        if s is None and (s := joins.match(text, n.end())) is None:
            return
        pos = s.end()


def scan(text: str, pats: Patterns) -> list[dict]:
    """Every reference one string prints, in order, by the book's own patterns.

    Returns `{start, end, kind, number, plate}` per **linkable numeral**: `kind` is one
    of `KINDS`, `number` is what the page prints, and `plate` is the roman of the plate a
    figure number is scoped to, or `""`. A commentary note adds `text`, the number of the
    text it is scoped to, and a chapter `part`, the roman of the part named before it.
    `start`/`end` bound the numeral alone, never the `Fig.` or the
    `See p.` before it.

    A page reference must prove itself here (its `opens` holds the cue). The others are
    scanned permissively, for `foreign_citation` to disqualify by the name in front.
    """
    out: list[dict] = []

    def add(m: re.Match, kind: str, plate: str = "", **more) -> None:
        out.append({"start": m.start(1), "end": m.end(1), "kind": kind,
                    "number": m.group(1), "plate": plate, **more})

    plates: list[re.Match] = []
    for kind in ("plate", "figure", "chapter", "page"):
        if kind not in pats:
            continue
        for m in pats.at(kind, "opens").finditer(text):
            # The plate a figure run hangs off, if any: the last one to end before the run
            # begins, with nothing but what may attach them between.
            scope = ""
            if kind == "figure":
                before = next((p for p in reversed(plates) if p.end(1) <= m.start()), None)
                if before is not None and pats.at("figure", "attached").fullmatch(
                        text, before.end(1), m.start()):
                    scope = before.group(1)
            within = (pats.at(kind, "within") if kind == "chapter" else None)
            part = next((p.group(1) for p in within.finditer(text, 0, m.start())
                         if p.end() == m.start()), "") if within else ""
            for n in _run(text, m.end(), kind, pats):
                add(n, kind, scope, **({"part": part} if part else {}))
                if kind == "plate":
                    plates.append(n)

    if "text" in pats:
        alone = {m.start(1) for m in pats.at("text", "alone").finditer(text)}
        for m in pats.at("text", "opens").finditer(text):
            if m.start() in alone or any(
                    pats.at("text", name).search(text, max(0, m.start() - _BEFORE), m.start())
                    for name in ("issue", "heading")):
                continue
            run = list(_run(text, m.end(), "text", pats))
            for n in run:
                add(n, "text")
            # **Only after a run of one**: every text numbers its notes from 1, so the text
            # scopes it.
            if len(run) == 1 and "commentary" in pats and (
                    c := pats.at("commentary", "opens").match(text, run[0].end())):
                add(c, "commentary", text=run[0].group(1))

    out.sort(key=lambda s: s["start"])
    return out


def locant_run(text: str, end: int, pats: Patterns) -> tuple[int, int] | None:
    """Where the sub-letters after a figure number ending at `end` stand, or None. A raised
    numeral in them is never a footnote's marker (`d²` in `(Fig. 155, d², e¹)`), and
    `keying_spec.md` §2.10's textual rule catches only the last locant of a run."""
    locants = pats.at("figure", "locants")
    tail = locants.match(text, end) if locants else None
    return (end, tail.end()) if tail is not None and tail.end() > end else None


#: The plate a scoped figure number hangs off, as the mark spells it. Matched strictly: a
#: `@cRef` this cannot parse is an error in `validate`.
_CREF = re.compile(r"^Plate ([IVXLC]+)$")

#: The text a commentary note hangs off, `№ 4`, on the plate's terms.
_TREF = re.compile(r"^№ (\d+)$")

#: The part a chapter's number is scoped to, `Part I`, on the plate's terms.
_PREF = re.compile(r"^Part ([IVXLC]+)$")

#: What a `<ref>` may be. Only `figure` and `plate` go through `resolve`. A `page` is an
#: address, sent to `/folio/{n}`, whose refusal page answers a folio with no witness.
#: `chapter` resolves at serve time through `edition/toc.json` and the folio index.
#: `text` and `commentary` are the 1900 *Materials*' own, a numbered text and
#: one of its notes, scoped by `@cRef="№ N"`. Both resolve through the ToC at
#: serve time (`/text/{n}`).
KINDS = ("figure", "plate", "page", "chapter", "text", "commentary")


def mark(span: dict) -> str:
    """The attributes one scanned reference is written into the page with.

    `<ref type="figure" n="44" resp="#mz">44</ref>`, and for a plate-scoped
    number `<ref type="figure" n="2" cRef="Plate XXI" resp="#mz">2</ref>`, round the
    numeral alone. `@cRef` is the plate that scopes a figure number, or the text that
    scopes a note; a scope dropped here points at a different leaf. *Which picture* is
    never written: that is `resolve`'s.
    """
    out = f' type="{span["kind"]}" n="{span["number"]}"'
    if span["plate"]:
        out += f' cRef="Plate {span["plate"]}"'
    if span.get("text"):
        out += f' cRef="№ {span["text"]}"'
    if span.get("part"):
        out += f' cRef="Part {span["part"]}"'
    return out


def label(span: dict) -> str:
    """A reference said in one way whatever the print's: how a row of
    `rulings/reference_here` names it, and how a list of them does."""
    kind, n = span["kind"], span["number"]
    if kind == "figure":
        return (f"Plate {span['plate']}, " if span.get("plate") else "") + f"Fig. {n}"
    if kind == "commentary":
        return f"№ {span['text']}, note {n}"
    if span.get("part"):
        return f"Part {span['part']}, Chapter {n}"
    return {"plate": "Plate ", "page": "p. ", "chapter": "Chapter ",
            "text": "№ "}.get(kind, f"{kind} ") + n


def left_out(spans: list[dict], none: Callable[[str], bool]) -> list[dict]:
    """`spans` without the references a ruling says are none (`none`, asked by `label`).

    A row for `№ 5` is not for the `№ 5` of `№ 5, note 2`, which that names whole."""
    return [s for s, after in zip_longest(spans, spans[1:], fillvalue={})
            if (after.get("kind") == "commentary" and after["text"] == s["number"])
            or not none(label(s))]


def unmark(kind: str | None, n: str | None, cref: str | None) -> dict | None:
    """One marked reference read back as a scan span, or `None` if it is not one.

    The inverse of `mark`. `None` means the attributes do not spell a reference (a
    `@type` outside `KINDS`, a missing `@n`, a `@cRef` neither plate, text nor part), and every
    caller must treat that as an error, not as an absence.
    """
    if kind not in KINDS or not n:
        return None
    plate = text = part = ""
    if cref is not None:
        if (m := _CREF.match(cref)) is not None:
            plate = m.group(1)
        elif (m := _TREF.match(cref)) is not None:
            text = m.group(1)
        elif (m := _PREF.match(cref)) is not None:
            part = m.group(1)
        else:
            return None
    if plate and kind != "figure":
        return None                 # only a figure is scoped to a plate
    if bool(text) != (kind == "commentary"):
        return None                 # a note always names its text, nothing else does
    if part and kind != "chapter":
        return None                 # only a chapter is scoped to a part
    out = {"kind": kind, "number": n, "plate": plate}
    if part:
        out["part"] = part
    if text:
        out["text"] = text
    return out


def authority_names(authorities: Iterable[dict]) -> set[str]:
    """The citation names and short titles of the works Bogoras quotes.

    For `foreign_citation`. This module never reads the apparatus stores itself.
    """
    out: set[str] = set()
    for a in authorities:
        for c in a.get("cited_as") or ():
            for k in ("name", "short_title"):
                if c.get(k):
                    out.add(c[k])
    return out


def outside_the_book(span: dict, plates: Set[str], figures: Set[str]) -> str:
    """Why this reference cannot be to a picture in this book, on the numbers alone.

    A second witness to `foreign_citation`, which leaks where the words before a numeral
    have a shape it was not taught. Schrenck's Plate XXXVI and Boas's Fig. 525 are refused
    here because this book stops at Plate XXXV and Fig. 302.

    `plates` and `figures` are the numbers the printed List of Illustrations holds. **An
    empty set means the caller has no list**, and this then says nothing (`""`). A figure
    *on* a plate is judged by its plate alone.
    """
    if span["kind"] == "plate":
        n = span["number"]
        return "" if not plates or n in plates else \
            f"this book prints no Plate {n}"
    if span["plate"]:
        n = span["plate"]
        return "" if not plates or n in plates else \
            f"this book prints no Plate {n}"
    n = span["number"]
    return "" if not figures or n in figures else \
        f"this book prints no Fig. {n}"


def foreign_citation(before: str, names: Set[str], pats: Patterns) -> str:
    """The authority whose plate this is, if the reference is not to this book.

    `Sauer, Plate XIV, p. 321` is Sauer's plate, and this book has a Plate XIV too: only
    the name in front tells them apart, and `names` holds those of `Authorities Quoted`.

    `before` is the whole plain text already rendered in this block, so an authority in
    its own element (`<bibl>Sauer</bibl>, Plate XIV`) is seen. Between the name and the
    reference only citation furniture may stand (the `furniture` row), so in `Nordenskiöld
    wintered here. Fig. 88 shows the ship` the figure is this book's.

    Returns the name, shown to a reader, or `""`. A refused reference prints plain, which
    is the safe direction.
    """
    if not names or "cited" not in pats:
        return ""
    tail = before[-160:]
    # In this book `Ibid.` is never this book: `Ibid., Fig. 33, p. 117` (1-277) is
    # Nelson's.
    if pats.ibid.search(tail):
        return "Ibid."
    # **The leftmost qualifying name**, which opens the citation: in `Hough, Lamp, Plate
    # 15, Fig. 3` (1-241) the short title `Lamp` qualifies too. Taking the first the set
    # yields would depend on the hash seed.
    furniture = pats.at("cited", "furniture")
    best: tuple[int, int, str] | None = None
    for name in names:
        for m in re.finditer(rf"(?:^|[^\w]){re.escape(name)}\b", tail):
            if furniture.fullmatch(tail, m.end()):
                # Ties go to the longer name (`Nelson, Eskimo` over `Nelson`).
                here = (m.start(), -len(name), name)
                if best is None or here < best:
                    best = here
    return best[2] if best else ""


def resolve(span: dict, by_number: dict, by_plate: dict,
            figures_on: Callable, captions_on: Callable,
            numbered: Mapping[tuple[str, str], list[str]] | None = None) -> dict:
    """Where one scanned reference points: `{pairs, why, caption}`.

    `pairs` is a list of `ref/key`, the handle a stack card is built from. Empty means
    nothing linked, and `why` says which store declined. `caption` is the printed caption
    of the one figure that matched, and may be `""`: a plate's always is, since its leaf
    has several, and its caller supplies the printed list's.

    - **a plate**: every picture on its leaf.
    - **a plate's figure**: the leaf from `by_plate`, then the picture on it whose own
      caption prints that number. Never count into a list: a plate missing a numbered
      caption must resolve to nothing, not to its neighbour. `numbered`
      (`figures.plate_numbers`) is the editor's word on such a plate, and comes first.
    - **a text figure**: `by_number`, only where it holds exactly one *after the plate
      leaves come out*, since a number on a plate is never cited without the plate.
      `Fig. 1` resolves only through `rulings/figure_number`: the map on `1-037`
      sets its number after the title, where no caption parses it.
    """
    if span["kind"] == "plate":
        hit = by_plate.get(span["number"])
        if not hit:
            return {"pairs": [], "why": "no plate of that number is located",
                    "caption": ""}
        return {"pairs": [f"{hit['ref']}/{k}" for k in hit["keys"]], "why": "",
                "caption": ""}

    if span["plate"]:
        hit = by_plate.get(span["plate"])
        if not hit:
            return {"pairs": [], "why": f"Plate {span['plate']} is not located",
                    "caption": ""}
        if keys := (numbered or {}).get((hit["ref"], span["number"])):
            of = next((f for f in figures_on(hit["ref"]) or ()
                       if keys[0] in map(zone_suffix, f["zone_ids"])), {})
            return {"pairs": [f"{hit['ref']}/{k}" for k in keys], "why": "",
                    "caption": of.get("caption") or ""}
        found = [f for f in figures_on(hit["ref"]) or ()
                 if str(f.get("n")) == span["number"]]
        if len(found) != 1:
            return {"pairs": [],
                    "why": f"{len(found)} figures numbered {span['number']} on "
                           f"Plate {span['plate']}",
                    "caption": ""}
        # One figure may be several boxes: the parts of a lettered one, all named.
        return {"pairs": [f"{hit['ref']}/{zone_suffix(z)}"
                          for z in found[0]["zone_ids"]], "why": "",
                "caption": found[0].get("caption") or ""}

    on_plates = {h["ref"] for h in by_plate.values()}
    hits = [h for h in by_number.get(span["number"]) or []
            if h["ref"] not in on_plates]
    if len(hits) != 1:
        return {"pairs": [],
                "why": f"{len(hits)} text figures print the number "
                       f"{span['number']}",
                "caption": ""}
    # `pairs` takes every box, not the first: `1-276`'s Fig. 140 is two, a and b.
    #
    # **The caption is the one on that leaf that prints this number** (`captions_on`),
    # never the one the picture's zone was paired with: that pairing is by geometry, and on
    # `2-068` it gives Fig. 240 the caption of 239. Exactly one or none.
    printed = [c for c in captions_on(hits[0]["ref"]) or ()
               if figure_number(c) == span["number"]]
    caption = printed[0] if len(printed) == 1 else ""
    # A caption that parses no number at all (`1-037`) is taken from the zone's own
    # record. One that prints some *other* number is a neighbour's, and stays out.
    if not printed:
        own = next((f for f in figures_on(hits[0]["ref"]) or ()
                    if f.get("key") == hits[0]["key"]), None)
        if own is not None and own.get("n") is None:
            caption = own.get("caption") or ""
    return {"pairs": [f"{hits[0]['ref']}/{k}"
                      for k in hits[0].get("keys") or [hits[0]["key"]]],
            "why": "", "caption": caption}
