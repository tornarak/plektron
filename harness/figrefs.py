"""The book's cross-references to itself — figure, plate, chapter, page and text.

`scan` reads a string and reports what the *page* prints; `resolve` takes those spans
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
from collections.abc import Callable, Iterable

from .figures import zone_suffix
from .refs import figure_number

#: A printed figure reference: `Fig. 87`, `Figs. 214, 215, 216`, `Figs. 2-4`.
#: Only the head is matched here: **each numeral of the run is its own link**.
_FIG_HEAD = re.compile(r"\bFigs?\.\s*(?=\d)")

#: A printed plate reference: `Plate XIV`, `Plates XVII and XVIII`, `Plate V.`.
_PLATE_HEAD = re.compile(r"\bPlates?\.?\s+(?=[IVXLC])")

#: A chapter reference: `See Chapter XII.`, `discussed at length, in Chapter XIII.`
#: Scanned permissively, like a plate: `foreign_citation` catches `Compare Bogdanovitch,
#: Chapter V.` by the name in front. `2-004` prints the stop in `Compare Chapter. XIII.`
#:
#: Never match a chapter named by its title: `See chapter on charms.` would have to choose
#: among six ToC entries.
_CHAP_HEAD = re.compile(r"\bChapters?\.?\s+(?=[IVXLC])")

#: A page reference to **this book**: `See p. 15.`, `Compare pp. 33, 161.`,
#: `(cf. p. 30)`, `. Compare also p. 312, Footnote 4.`
#:
#: **The cue is part of the pattern, never dropped for a permissive scan.** Only about a
#: quarter of the page locators printed point at this book; the rest close a citation
#: (`Nelson, Fig. 93, p. 271`, `Ibid., p. 115`), and `p. 24` looks the same whoever's it
#: is, so `foreign_citation` judges fewer than half rightly and the rest would link into
#: the wrong book.
#:
#: So the reference must open its own clause and reach the number with nothing between: a
#: cue verb, optionally `also`, then the locator. A bare `(p. 77)` stays out (`1-066`, of
#: Maydell's book). Some of this book's own are refused too (`See Fig. 110, p. 190`),
#: which is the safe direction: a wrong mark opens a real leaf and reads correctly.
_PAGE_HEAD = re.compile(
    r"(?:^|[.;:—,]|\()\s*[¹²³⁴⁵⁶⁷⁸⁹]?\s*"
    r"(?:[Ss]ee|[Cc]ompare|[Cc]f\.)\s+(?:also\s+)?"
    r"pp?\.\s*(?=\d)")

#: One numeral in a run, and the sub-letter that may follow it. **The sub-letter
#: is consumed and never linked**: `Fig. 190, a` (or `a¹`) names a part of one picture,
#: and the store keys pictures. Several may follow one numeral: `Figs. 188, a, i; 190, b`
#: (1-334).
#:
#: `LOCANTS` is exported for the note-anchoring pass in `generate.py`: a raised numeral in
#: this tail is never a footnote marker (`d²` in `(Fig. 155, d², e¹)`), and
#: `keying_spec.md` §2.10's textual rule catches only the last locant of a run.
_LOCANTS = r"(?:\s*,?\s*[a-z][¹²³⁴⁵⁶⁷⁸⁹0-9]?\b)*"
LOCANTS = re.compile(_LOCANTS)
_NUM = re.compile(r"(\d+)" + _LOCANTS)
_ROMAN = re.compile(r"([IVXLC]+)\b")

#: What may stand between two members of one run. A `,` that is followed by
#: anything but another member ends it, which is what keeps `Fig. 74, k, p. 156`
#: from reading `156` as a third figure.
_SEP = re.compile(r"\s*(?:,|and|&|[-–—])\s*")

#: The same between two numerals of one **figure** run, plus the semicolon:
#: `(Figs. 44, a¹; 46, a¹; 46, b)` (1-171). **Never for romans**: `Plate II; I have seen`
#: would read a second plate out of a pronoun.
_FIG_SEP = re.compile(r"\s*(?:[,;]|and|&|[-–—])\s*")

#: What may stand between a plate and a figure number that belongs to it.
#: **Punctuation only.** `Plate XXVII, Fig. 3` and `Plates V (Fig. 1` are one
#: reference; the `;` of `Plate XXIII, Fig. 2; also Fig. 177` makes it two. Figure
#: numbering restarts at 1 on every plate, so a wrong scope is a different picture.
_ATTACHED = re.compile(r"^[\s,(]*$")

#: A plate run that continues past its figure: `Plates XXIII, Fig. 1; XXIV,
#: Fig. 2` (1-301). **It needs the `, Fig.` after the roman**, which a pronoun cannot
#: have (`Plate II; I have seen`). The figure run is skipped here and read by the figure
#: loop.
_PLATE_CONT = re.compile(r",\s*Figs?\.[^;)]*;\s*(?=[IVXLC]+\b\s*,\s*Figs?\.)")


#: One page in a locator's run. No locants — a folio has no sub-parts — and no
#: roman, this index being the arabic folio `apparatus.folio_index` is keyed by.
_FOLIO = re.compile(r"(\d+)")

#: A numbered text of the book: `№ 134`, `№53`, `№№ 2, 3, 11, 13, 18—20`. The
#: 1900 *Materials* cites its own texts this way, with no cue needed. The numbers run
#: 1–168 across its three Sections with none repeated (`edition/toc.json`), so the numeral
#: alone names one text; one the ToC does not hold refuses at serve time.
#: *The Chukchee* prints no `№`.
_TEXT_HEAD = re.compile(r"№№?\s*(?=\d)")

#: Between two members of one text run. `и` is the *and* of `№№ 134 и 135`.
_TEXT_SEP = re.compile(r"\s*(?:,|\bи\b|[-–—])\s*")

#: **A journal's issue is not a text**: `Извѣстія …, т. X, № 3` (1-024) is
#: volume X, number 3, and `Mémoires … Tome III, №10` (1-211) is Radloff's. The
#: volume in front of the sign is what says so, in either language.
_ISSUE = re.compile(r"(?:\bт\.|\bтомъ|\bвып\.|\bвыпускъ|\bTome|\bBd\.|\bVol\.)"
                    r"\s*[IVXLC\d]+\s*,?\s*\Z")

#: A text's number. **Three digits at most**: the book's texts stop at 168, and
#: `№8712` on 1-049 is the number of a transcribed document.
_TEXT_NUM = re.compile(r"(\d{1,3})(?!\d)")

#: **Nor is the commentary's own heading**, `Примѣчанія къ № 1.`: it names the
#: text the notes under it belong to, which is the run it stands in.
_NOTES_HEAD = re.compile(r"Примѣчані[яе]\s+къ\s*\Z")

#: **Nor is a sign with its line to itself**: `№` / `37` beside the certificate on
#: 1-048 is that document's own number, set sideways in the margin. A citation
#: stands in a sentence, so words share its line.
_ALONE = re.compile(r"(?:\A|\n)[^\S\n]*№№?[^\S\n]*\n")

#: A commentary note of one text: `№ 4, прим. 12`, `№ 1 прим. 23`. **Only after a run of
#: one**: every text numbers its notes from 1, so the text scopes it. A note the text
#: does not hold still links to the text. The `стр.` that may follow a text is never
#: marked: it is a *line* of the text in Section I (`№ 9, стр. 12`) and a folio in
#: Sections II–III (`№ 134, стр. 342`), and nothing in the string says which.
_COMMENTARY = re.compile(r",?\s*прим\.\s*(\d+)")


def scan(text: str) -> list[dict]:
    """Every reference one string prints, in order.

    Returns `{start, end, kind, number, plate}` per **linkable numeral**: `kind` is one
    of `KINDS`, `number` is what the page prints, and `plate` is the roman of the plate a
    figure number is scoped to, or `""`. A commentary note adds `text`, the number of the
    text it is scoped to. `start`/`end` bound the numeral alone, never the `Fig.` or the
    `See p.` before it.

    A page reference must prove itself here (`_PAGE_HEAD`). The others are scanned
    permissively, for `foreign_citation` to disqualify by the name in front.
    """
    out: list[dict] = []
    plates: list[tuple[int, int, str]] = []  # (start, end, roman)

    for m in _PLATE_HEAD.finditer(text):
        pos = m.end()
        while (r := _ROMAN.match(text, pos)) is not None:
            out.append({"start": r.start(1), "end": r.end(1), "kind": "plate",
                        "number": r.group(1), "plate": ""})
            plates.append((r.start(1), r.end(1), r.group(1)))
            pos = r.end()
            # The continuation first: `_SEP` takes the comma of `, Fig.` and ends the run.
            if (s := _PLATE_CONT.match(text, pos)) is None \
                    and (s := _SEP.match(text, pos)) is None:
                break
            pos = s.end()

    for m in _FIG_HEAD.finditer(text):
        # The plate this run hangs off, if any: the last one to end before the
        # run begins, with nothing but punctuation between.
        scope = ""
        for _, p_end, roman in reversed(plates):
            if p_end > m.start():
                continue
            if _ATTACHED.match(text[p_end:m.start()]):
                scope = roman
            break
        pos = m.end()
        while (n := _NUM.match(text, pos)) is not None:
            out.append({"start": n.start(1), "end": n.end(1), "kind": "figure",
                        "number": n.group(1), "plate": scope})
            pos = n.end()
            if (s := _FIG_SEP.match(text, pos)) is None:
                break
            pos = s.end()

    for m in _CHAP_HEAD.finditer(text):
        pos = m.end()
        while (r := _ROMAN.match(text, pos)) is not None:
            out.append({"start": r.start(1), "end": r.end(1), "kind": "chapter",
                        "number": r.group(1), "plate": ""})
            pos = r.end()
            if (s := _SEP.match(text, pos)) is None:
                break
            pos = s.end()

    for m in _PAGE_HEAD.finditer(text):
        pos = m.end()
        while (n := _FOLIO.match(text, pos)) is not None:
            out.append({"start": n.start(1), "end": n.end(1), "kind": "page",
                        "number": n.group(1), "plate": ""})
            pos = n.end()
            # `_SEP`, not `_FIG_SEP`: a semicolon does not continue a page run.
            if (s := _SEP.match(text, pos)) is None:
                break
            pos = s.end()

    alone = {text.index("№", m.start()) for m in _ALONE.finditer(text)}
    for m in _TEXT_HEAD.finditer(text):
        if m.start() in alone \
                or _ISSUE.search(text, max(0, m.start() - 24), m.start()) \
                or _NOTES_HEAD.search(text, max(0, m.start() - 24), m.start()):
            continue
        pos, run = m.end(), []
        while (n := _TEXT_NUM.match(text, pos)) is not None:
            out.append({"start": n.start(1), "end": n.end(1), "kind": "text",
                        "number": n.group(1), "plate": ""})
            run.append(n)
            pos = n.end()
            if (s := _TEXT_SEP.match(text, pos)) is None:
                break
            pos = s.end()
        if len(run) == 1 and (c := _COMMENTARY.match(text, run[0].end())):
            out.append({"start": c.start(1), "end": c.end(1), "kind": "commentary",
                        "number": c.group(1), "plate": "", "text": run[0].group(1)})

    out.sort(key=lambda s: s["start"])
    return out


#: The plate a scoped figure number hangs off, as the mark spells it. Matched strictly: a
#: `@cRef` this cannot parse is an error in `validate`.
_CREF = re.compile(r"^Plate ([IVXLC]+)$")

#: The text a commentary note hangs off, `№ 4`, on the plate's terms.
_TREF = re.compile(r"^№ (\d+)$")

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
    return out


def unmark(kind: str | None, n: str | None, cref: str | None) -> dict | None:
    """One marked reference read back as a scan span, or `None` if it is not one.

    The inverse of `mark`. `None` means the attributes do not spell a reference (a
    `@type` outside `KINDS`, a missing `@n`, a `@cRef` neither plate nor text), and every
    caller must treat that as an error, not as an absence.
    """
    if kind not in KINDS or not n:
        return None
    plate = text = ""
    if cref is not None:
        if (m := _CREF.match(cref)) is not None:
            plate = m.group(1)
        elif (m := _TREF.match(cref)) is not None:
            text = m.group(1)
        else:
            return None
    if plate and kind != "figure":
        return None                 # only a figure is scoped to a plate
    if bool(text) != (kind == "commentary"):
        return None                 # a note always names its text, nothing else does
    out = {"kind": kind, "number": n, "plate": plate}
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


def outside_the_book(span: dict, plates: set[str], figures: set[str]) -> str:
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


def foreign_citation(before: str, names: set[str]) -> str:
    """The authority whose plate this is, if the reference is not to this book.

    `Sauer, Plate XIV, p. 321` is Sauer's plate, and this book has a Plate XIV too: only
    the name in front tells them apart, and `names` holds those of `Authorities Quoted`.

    `before` is the whole plain text already rendered in this block, so an authority in
    its own element (`<bibl>Sauer</bibl>, Plate XIV`) is seen. Between the name and the
    reference only citation furniture may stand (`_FURNITURE`), so in `Nordenskiöld
    wintered here. Fig. 88 shows the ship` the figure is this book's.

    Returns the name, shown to a reader, or `""`. A refused reference prints plain, which
    is the safe direction.
    """
    if not names:
        return ""
    tail = before[-160:]
    # In this book `Ibid.` is never this book: `Ibid., Fig. 33, p. 117` (1-277) is
    # Nelson's.
    if _IBID.search(tail):
        return "Ibid."
    # **The leftmost qualifying name**, which opens the citation: in `Hough, Lamp, Plate
    # 15, Fig. 3` (1-241) the short title `Lamp` qualifies too. Taking the first the set
    # yields would depend on the hash seed.
    best: tuple[int, int, str] | None = None
    for name in names:
        for m in re.finditer(rf"(?:^|[^\w]){re.escape(name)}\b", tail):
            rest = tail[m.end():]
            # `Kroeber’s Fig. 52` (1-358).
            if rest[:2] in ("’s", "'s"):
                rest = rest[2:]
            if re.fullmatch(_FURNITURE, rest):
                # Ties go to the longer name (`Nelson, Eskimo` over `Nelson`).
                here = (m.start(), -len(name), name)
                if best is None or here < best:
                    best = here
    return best[2] if best else ""


#: `_FURNITURE`, below: what may stand between a citing name and the reference it governs.
#: Citation punctuation, `in`, `and`, `also`, `op. cit.`, a capitalized short title, an
#: opening bracket and a page locator (`Ibid., p. 325, Fig. 115`, 2-069).
#:
#: **A reference already governed is furniture for the next one**, since the guard is asked
#: once per numeral: `Schrenck, II, Plate XXXVI, Figs. 3, 4, 5` (1-145), `Murdoch, Eskimo
#: Bows, Plate X, Fig. 27; Plate XI, Figs. 28, 29` (1-195), an arabic plate in `Hough,
#: Lamp, Plate 15, Fig. 3` (1-241), the range in `Nelson, p. 448, Figs. 162-164` (2-071).
#:
#: **Widening this can only turn a link into plain text**, so growing it on evidence is
#: safe. What must still end a citation: any other lower-case word, and a footnote marker
#: after the name (`illustrated by Nelson.¹ Fig. 22`, 1-143, is Bogoras's own figure).

#: What may close one piece of furniture and open the next.
_GAP = r"[\s,;.\-–—]*"

#: `_LOCANTS`, less the one reading `p. 5` and `l. c.` already have below.
_FURNITURE_LOCANTS = r"(?:\s*,?\s*(?!p\.\s*\d|l\.\s*c\.)[a-z][¹²³⁴⁵⁶⁷⁸⁹0-9]?\b)*"

#: **Each piece must read one way**: a second reading per numeral doubles the work per
#: numeral when the match fails (12 numerals took 32 s). So a digit run and a capitalised
#: word are possessive, a locant steps aside for `p. 5` and `l. c.`, and `Figs. 3` and
#: `Plate XIV` have no branch of their own: a capitalised word and then a numeral.
_FURNITURE = (
    _GAP + r"(?:(?:in|and|also|op\.\s*cit\.|l\.\s*c\.|pp?\.\s*\d++" + _FURNITURE_LOCANTS + r")"
    + _GAP +
    r"|\d++" + _FURNITURE_LOCANTS + _GAP +
    r"|[A-Z][\w’']*+" + _GAP + r"|[(\[])*")

#: `Ibid.` at the head of what precedes a reference, with only furniture
#: between. `Ibid` and `Ibid.` both, since `2-004` prints it without the stop.
_IBID = re.compile(r"(?:^|[^\w])Ibid\.?" + _FURNITURE + r"\Z")


def resolve(span: dict, by_number: dict, by_plate: dict,
            figures_on: Callable, captions_on: Callable) -> dict:
    """Where one scanned reference points: `{pairs, why, caption}`.

    `pairs` is a list of `ref/key`, the handle a stack card is built from. Empty means
    nothing linked, and `why` says which store declined. `caption` is the printed caption
    of the one figure that matched, and may be `""`: a plate's always is, since its leaf
    has several, and its caller supplies the printed list's.

    - **a plate**: every picture on its leaf.
    - **a plate's figure**: the leaf from `by_plate`, then the picture on it whose own
      caption prints that number. Never count into a list: a plate missing a numbered
      caption must resolve to nothing, not to its neighbour.
    - **a text figure**: `by_number`, only where it holds exactly one *after the plate
      leaves come out*, since a number on a plate is never cited without the plate.
      `Fig. 1` resolves only through `edition/figure_numbers.json`: the map on `1-037`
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
