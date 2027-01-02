"""The edition's TEI page, built by rule from `gt/zones/`, `gt/ocr/` and the
ruling stores.

**The page is the edition's, and nobody edits it** (`docs/decisions.md`, "The TEI is a
join, and collation is not a pass"). Every judgement a page needs is a store's, joined
here on every run.

**Structure a store already holds is never re-derived.** `gt/zones/` records where
paragraphs begin: `MainZone-P` opens one, `MainZone-Continued` does not.

**What no store answers is asked, not guessed.** The zones do not tell a heading from a
table from a caption (all are `MainZone-Other`), nor what language a form is in. Where
no ruling or patch answers, the page carries a comment naming the question, and the
comments are the worklist.

**Footnotes are split and referenced by character identity**: the printer set the same
superscript on the note and in the prose.

**A figure stands where its box sits**, and that placement is final. Where the prose
says "(Fig. 87, a)" is a *link*, written by `figrefs` and resolved when the page is
served. This reads the box geometry `context._figures_on_page` withholds from a model's
payload.

**A pure function of the tracked stores: no raster is read**, so a clone without
`scans/` builds the same page. The measured check on the keyed paragraphs
(`zones.paragraph_starts`) is a gate on `gt/zones/`, whose rulings are in
`gt/zones/_para_exempt.json`; it never cuts a band here.

**The seam witness is transcribed, never derived.** `<!-- opens: … -->` is the first
line's indent as `zones opens` measured it off the raster into `data/opens.json`;
`<!-- zone-opens: … -->` is the other witness, off the keyed label. Seeding one from the
other would leave `seam_verdict` comparing a value with itself.
"""
from __future__ import annotations

import bisect
import re
import unicodedata
from collections.abc import Callable, Iterable, Set
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from . import apparatus, citations, figrefs, keying, layout, provenance, rulings
from .context import _running_title, tier1_terms
from .detectors import (
    CLOSED as CLOSED_HYPHENS,
)
from .detectors import (
    EDGE_PUNCT,
)
from .entities import alias_index, auto_forms, link_owner, link_tags, load, match, rank_of
from .langs import is_tier1
from .layout import stem_for
from .lines import page_lines
from .ns import TEI_NS, XML_ID
from .patch import Refused, splice
from .readings import GT_RANK, built, checked, text_source, zone_source
from .reference_patterns import Patterns
from .refs import APPARATUS_ZONES, DISCARD_ZONES, norm_ref
from .seam import PART_OF_BITS
from .state import (
    MILESTONE_UNITS,
    NOTE_MARK,
    NOTE_MARKERS,
    heads_on,
    load_toc,
    note_mark,
    note_n,
    printed_head,
    toc_starts,
    toc_title_resp,
)
from .zones import load_opens, read_zones
from .zones_config import generate_rules

if TYPE_CHECKING:
    from .text import Book

#: Bumped when the emitted shape changes in a way that makes an older file a
#: different artifact rather than an older copy of the same one. It rides in the
#: page's `<appInfo>` producer record.
VERSION = 7

#: The edition's pages. Derived and untracked, except `tei/corpus-header.xml` and
#: `tei/patches/`.
GENDIR = "tei"


@dataclass(frozen=True)
class Stores:
    """The stores `build` reads that are the same on every page of a run.

    Read once per sweep, since reloading them per page was most of its cost;
    `test_sweep_reads_once.py` counts the reads. None can change during a sweep:
    `build` writes only `tei/`'s pages, which none of them reads. `build` constructs
    its own when given none.
    """

    #: `entities.load` — the whole entity store, by identity.
    store: dict
    #: `alias_index` over `store`: every alias form to the entities claiming it.
    ents: dict
    #: `auto_forms` over `ents`: the forms an auto-link licence covers.
    autos: dict
    #: `apparatus.authority_names` — the names `_figref_spans` will not swallow.
    cited: frozenset[str]
    #: `apparatus.sigla` — the printed (name, volume, short title) table.
    sigla: list[dict]
    #: `rulings.reference_patterns`: how the book prints a reference.
    references: Patterns
    #: `figures.readings` — every ratified caption, keyed `<ref>|<zone-suffix>`.
    readings: dict
    #: `text.book` — the book's one text, which every page's words come from. A
    #: corpus walk, and the most expensive of them.
    text: Book
    #: `zones.load_splits` — which leaves are ruled out of the text.
    splits: dict[str, str]
    #: The language rows of several words (`rulings.phrases`), and their pattern.
    #: The rest of that table, the seams and the run-overs are `text`'s.
    phrases: dict[str, tuple[str, str]]
    phrases_at: re.Pattern | None
    blocks: dict[tuple[str, str, str], rulings.BlockRuling]
    patches: dict[tuple[str, str, str], rulings.Patch]
    errata: dict[tuple[str, str, str], rulings.Erratum]
    transpositions: dict[tuple[str, str, str], rulings.Transposition]
    occurrences: dict[tuple[str, str, str], rulings.Occurrence]
    #: `rulings.references_here` — what one page's odd reference means.
    references_here: dict[tuple[str, str], str]


def stores(root: Path = Path(".")) -> Stores:
    """Read the page-invariant stores once, for a caller sweeping pages."""
    from .figures import readings
    from .text import book
    from .zones import load_splits

    store = load(root)
    ents = alias_index(store)
    text = book(root)
    phrases = {f: v for f, v in text.languages.items() if rulings.is_phrase(f)}
    return Stores(store=store, ents=ents, autos=auto_forms(ents),
                  cited=apparatus.authority_names(root),
                  sigla=apparatus.sigla(root),
                  references=rulings.reference_patterns(root), readings=readings(root),
                  text=text, splits=load_splits(root),
                  phrases=phrases, phrases_at=phrase_matcher(phrases),
                  blocks=rulings.blocks(root), patches=rulings.patches(root),
                  errata=rulings.errata(root),
                  transpositions=rulings.transpositions(root),
                  occurrences=rulings.occurrences(root),
                  references_here=rulings.references_here(root))

#: Zone labels that become body prose, and what each becomes. Any other label is
#: handled by name in `build`, which reports one it has no rule for.
PROSE = {"MainZone-P": "p", "MainZone-Continued": "p", "MainZone-Quote": "quote"}
NOTES_ZONE = "MarginTextZone-Notes"
OTHER_ZONE = "MainZone-Other"


#: `@n` is the digit, not the raised glyph: `validate` warns on a non-integer marker,
#: and `.noteref` raises whatever `@n` holds. Never reached through NFKC, which destroys
#: two inventory glyphs.


def gen_dir(root: Path = Path(".")) -> Path:
    return root / GENDIR


#: A note opened by a full-size digit and paren, `1) Извѣстія…` — the 1900
#: *Materials*' shape, where the reference in the prose is `языка¹)`. Read only
#: where the text's keying rules turn `footnote_paren_opener` on (the editor's
#: ruling, `config/keying.json`), never inferred from a page.
_PAREN_OPENER = re.compile(r"(\d)\)\s")


def _split_notes(rows: list[tuple[int, str]], paren: bool = False) \
        -> list[tuple[str, list[tuple[int, str]]]]:
    """`MarginTextZone-Notes` cut into the individual notes the printer set.

    A note opens at its superscript. A block that opens without one becomes a note with
    **no `@n`**, never folded into the note after it: a marker nobody read is a question.

    **Short notes can share a line** (`2-018` prints `¹ Regarding deceased people … see
    Chapter XVII. ² See p. 42.`), so a marker inside a line opens a note too. A miss here
    is silent: `validate` compares marks with notes, and both would lack the same one.
    Since a superscript mid-line can also be a figure's locant (`Fig. 155, d²`) or a
    numeral, an interior marker counts only when it follows whitespace or closing
    punctuation, is followed by whitespace, *and* is exactly one more than the note
    open. Punctuation counts for `1-098`: `… II, p. 204.² Bogoras … p. 352.³ Ibid.`
    """
    out: list[tuple[str, list[tuple[int, str]]]] = []
    for idx, text in rows:
        head = text.lstrip()
        if m := NOTE_MARK.match(head):
            out.append((m[0], []))
        elif paren and (m := _PAREN_OPENER.match(head)):
            # Kept as the raised marker it answers, so the prose's `¹` is found
            # by the same search a raised opener uses.
            out.append((note_mark(m.group(1)), []))
        elif not out:
            out.append(("", []))
        pos = 0
        while (cut := _run_on_note(text, pos, out[-1][0])) is not None:
            out[-1][1].append((idx, text[pos:cut].rstrip()))
            out.append((NOTE_MARK.match(text, cut)[0], []))
            pos = cut
        out[-1][1].append((idx, text[pos:]))
    return out


#: A note marker the printer set inside a line rather than at its head. After space
#: or a closing mark and before space, which is what a figure's locant never has.
_RUN_ON = re.compile(rf"(?<=[\s.,;:)”])([{NOTE_MARKERS}]+)(?=\s)")


def _run_on_note(text: str, pos: int, open_marker: str) -> int | None:
    """Where the next note starts inside this line, or None.

    `open_marker` is the note the line is currently in. Without one there is no sequence
    to be next in, and nothing is cut.
    """
    if not open_marker:
        return None
    want = note_mark(int(note_n(open_marker)) + 1)
    for m in _RUN_ON.finditer(text, pos):
        if m.group(1) == want:
            return m.start()
    return None


def _figures_with_geometry(ref: str, root: Path,
                           all_readings: dict | None = None) -> list[dict]:
    """The page's figures — number, caption, and where the box sits — top first.

    `context._figures_on_page` drops geometry, since it builds a model's payload and
    coordinates invite placing a figure by eye; a rule may use them.

    Both project `figures.figure_boxes`, so they dedupe alike (the two pictures sharing
    fig. 253's caption are one figure, the topmost), and `validate`'s figure check, which
    reads `_figures_on_page`, and the `<figure n>` written here are one witness, not two.
    """
    from .figures import crop_keys, figure_boxes, unnumbered, zone_suffix
    none = {k for u in unnumbered(root) if norm_ref(u.get("ref", "")) == ref
            for k in u.get("keys") or []}
    return [{"n": f["n"], "caption": f["printed"], "y": y,
             "zone": f"fig:{zone_suffix(f['caption_zone'])}" if f["caption_zone"] else "",
             "unnumbered": bool(none & set(crop_keys(f))), "resp": f["resp"],
             "numbers": f["numbers"]}
            for f, y in _abreast(figure_boxes(ref, root, all_readings))]


def _abreast(figs: list[dict]) -> list[tuple[dict, int]]:
    """Each figure with the height it is set in at: its own, but pictures that stand beside
    one another take each other's heights in the order of the book's numbers. Which of two
    abreast has its top a hair higher says nothing (`1-114`'s figs. 7 and 8)."""
    rows: list[list[dict]] = []
    foot = 0
    for f in figs:
        if f["box"] and rows and f["y"] < foot:
            rows[-1].append(f)
        else:
            rows.append([f])
        foot = max(foot, f["box"][3] if f["box"] else 0)
    out = []
    for row in rows:
        order = sorted(row, key=lambda f: int(f["n"])) \
            if all((f["n"] or "").isdecimal() for f in row) else row
        out += zip(order, [f["y"] for f in row], strict=True)
    return out


def _laid(key: tuple[str, str, str], seen: str, inner: str,
          patches: dict[tuple[str, str, str], rulings.Patch],
          consulted: rulings.Consulted | None, rep: dict | None = None,
          flat: bool = False) -> tuple[str, str]:
    """`(the text in its patch's structure, why it was refused)`, both empty where no patch
    is anchored there."""
    if (patch := patches.get(key)) is None:
        return "", ""
    rep = rep if rep is not None else {"patches": 0, "patches_refused": 0}
    try:
        laid = splice(patch, inner, flat=flat, follow=True)
    except Refused as e:
        rep["patches_refused"] += 1
        if consulted is not None:
            consulted.refused[key] = str(e)
        return "", str(e)
    rep["patches"] += 1
    if consulted is not None:
        consulted.patches[key] = seen
    return laid, ""


def _refused_comment(refusal: str, first: str, ref: str) -> str:
    return (f'      <!-- patch refused, {comment_safe(refusal)} '
            f'(tei/patches/{first}.xml): `harness ruling patch '
            f'{ref}` with its by flag drafts it again to revise -->')


def _caption(f: dict, by_line: dict, native: frozenset[str], lang_of,
             phrases: dict[str, tuple[str, str]], phrases_at: re.Pattern | None,
             errata: dict, ref: str, consulted: rulings.Consulted | None,
             patches: dict[tuple[str, str, str], rulings.Patch],
             rep: dict | None = None) -> str:
    """One caption's text with its native forms and its misprints marked, as the prose
    marks them. A phrase is counted as met and not marked: TEI takes no `<phr>` in a
    `<figDesc>`."""
    rows = [(f["zone"], f["caption"])]
    spans = _tier1_spans(rows, by_line, [0], native, lang_of, f["resp"])
    from .figures import CATALOGUE_NUMBER
    spans += [(m.start(), m.end(), '<num resp="#llm">', "</num>")
              for k, m in enumerate(CATALOGUE_NUMBER.finditer(f["caption"]))
              if k in f["numbers"]]
    line = f"fig:{ref}/{f['zone'].removeprefix('fig:')}"
    fixes, done, refused = _errata_spans(rows, [0], {f["zone"]: {"line_id": line}},
                                         errata, spans, lang_of)
    if consulted is not None:
        _phrase_spans(f["caption"], phrases_at, phrases, consulted.forms,
                      _corrected(fixes, done, errata))
        consulted.errata.update(done)
        consulted.errata_refused.update(refused)
    said = _emit(f["caption"], fixes + spans, "")
    box = f"fig_{ref}_{f['zone'].removeprefix('fig:')}"
    seen = rulings.band_seen([(box, f["caption"])])
    if consulted is not None:
        consulted.small[(ref, box, box)] = (said, seen)
    return _laid((ref, box, box), seen, said, patches, consulted, rep, flat=True)[0] or said


def captions_marked(ref: str, root: Path = Path("."),
                    consulted: rulings.Consulted | None = None,
                    store: dict | None = None) -> dict[str, str]:
    """`{zone suffix: its caption as TEI}` for a leaf with no page of its own, a plate.
    `store` is an `entities.load` the caller already holds."""
    from .text import book
    by_line: dict = {}
    for t in tier1_terms(ref, root, keys=False):
        by_line.setdefault(t["line"], []).append(t)
    errata = {k: v for k, v in rulings.errata(root).items() if k[0] == ref}
    lang_of = _lang_resolver(ref, root, [], alias_index(load(root) if store is None else store),
                             consulted, errata=errata)
    phrases, patches = rulings.phrases(root), rulings.patches(root)
    return {z: _caption({"zone": f"fig:{z}", "caption": c["printed"], "resp": c["rank"],
                         "numbers": c["numbers"]},
                        by_line, layout.native_langs(root), lang_of,
                        phrases, phrase_matcher(phrases), errata, ref, consulted, patches)
            for z, c in book(root).captions(ref).items()}


_LINE_OPENS = re.compile(r"<lb\b[^>]*/>")


def _mark_notes(body: list[str], rows: list[tuple[int, str]], rendered,
                pats: Patterns, paren: bool = False
                ) -> tuple[int, int, list[tuple[str, str, list[tuple[int, str]]]]]:
    """Mark each printed footnote marker in the prose, and render the notes.

    Returns `(marked, refs, notes)` — how many distinct notes were referenced at
    least once, how many references were marked in all, and the notes themselves
    as `(n attribute, rendered text, its lines)` in printed order, for the caller to
    emit at the foot. The first line is what a ruling on a markerless note is keyed by
    (`rulings.note_runovers`), and the first and last what a patch is.

    **Nothing moves.** The note stays at the foot and the marker in the prose, with a
    `<ref resp="#mz">` over it. The note is never spliced in at its marker: `1-147` and
    `1-226` print one note against two markers, and the superscript is an adjudicated
    character (`keying_spec.md` §2.10) the body must keep.

    A marker outside a figure's locant run is a reference (§2.10); `_marker_sites` holds
    the exclusion. A note whose head carries no marker has no `@n`.
    """
    parts = _split_notes(rows, paren)
    notes: list[tuple[str, str, list[tuple[int, str]]]] = []
    edits: dict[int, list[tuple[int, int, str]]] = {}
    marked = refs = 0
    for marker, note_rows in parts:
        text = rendered(note_rows)
        # The marker comes off the *note's* head, where the renderer draws it from `@n`.
        # Stripped from the rendered string and not the row, because the Tier-1 spans
        # are offsets into the row's own text. A line the editor answered for opens with its
        # `<lb/>` (`_line_marks`), which stays.
        lead = m[0] if (m := _LINE_OPENS.match(text)) else ""
        text = text[len(lead):]
        if marker and text.startswith(marker):
            text = text[len(marker):].lstrip()
        elif marker and paren and (m := _PAREN_OPENER.match(text)) \
                and note_mark(m.group(1)) == marker:
            text = text[m.end():].lstrip()
        text = lead + text
        if not marker:
            notes.append(("", text, note_rows))
            continue
        n = note_n(marker)
        notes.append((n, text, note_rows))
        # Two notes of one number (*The Koryak* 2-305, the printer's): the mark is the first's.
        sites = [] if any(x[0] == n for x in notes[:-1]) else _marker_sites(body, marker, pats)
        if sites:
            marked += 1
            refs += len(sites)
        for i, at in sites:
            edits.setdefault(i, []).append(
                (at - len(marker), at,
                 f'<ref type="note" n="{n}" resp="#mz">{marker}</ref>'))
    # Back to front within each block, so no edit moves another's offsets.
    for i, per_block in edits.items():
        for start, end, element in sorted(per_block, reverse=True):
            body[i] = body[i][:start] + element + body[i][end:]
    # In the printer's numeric order, not the order read off the page: on a skewed page
    # or with notes side by side (`1-191`, `2-049`) geometry puts a later note first.
    # A note with no marker keeps its read order, after the numbered ones.
    notes.sort(key=lambda t: int(t[0]) if t[0] else float("inf"))
    return marked, refs, notes


def _marker_sites(body: list[str], marker: str, pats: Patterns) -> list[tuple[int, int]]:
    """Where this marker occurs in the prose already emitted: `(block, offset)`,
    the offset being just past the mark.

    Comments are skipped because the generator's own quote page text. Figures are skipped
    because a `<figDesc>` is another store's text (`gt/fig/`), which this page's
    apparatus may not mark.
    """
    out = []
    for i, block in enumerate(body):
        head = block.lstrip()
        if head.startswith("<!--") or head.startswith("<figure"):
            continue
        skip = _locant_spans(block, pats)
        # A mark whole: the `¹` of `¹⁰` is not note 1.
        out += [(i, m.end()) for m in NOTE_MARK.finditer(block)
                if m[0] == marker and not any(a <= m.start() < b for a, b in skip)]
    return out


#: A figure reference as this file writes it: `_marker_sites` works on the emitted
#: markup, not on plain text.
_FIG_REF = re.compile(r'<ref type="figure"[^>]*>\d+</ref>')


def _locant_spans(block: str, pats: Patterns) -> list[tuple[int, int]]:
    """Where this block's figure **sub-part locants** sit: `(start, end)` pairs.

    **A raised numeral after a figure number is not a footnote marker**: `1-285` prints
    `(Fig. 155, d², e¹)`. The run is whatever the book's `locants` row consumes after a figure
    reference, not §2.10's textual bound (a close-paren follows), which holds for `e¹`
    there and not for `d²`.
    """
    return [at for m in _FIG_REF.finditer(block)
            if (at := figrefs.locant_run(block, m.end(), pats))]


def gen_path(ref: str, root: Path = Path(".")) -> Path:
    return gen_dir(root) / f"{stem_for(ref, root)}.xml"


def _inputs(ref: str, root: Path) -> tuple[Path, Path]:
    ref = norm_ref(ref)
    return (text_source(ref, root)[0],
            root / zone_source(ref, root)[0] / f"{stem_for(ref, root)}.xml")


def _opens_comment(ref: str, root: Path) -> str:
    """`<!-- opens: … -->`, the seam's ink witness, from `data/opens.json`.

    Transcribed, never derived from the label. The record carries the `gt/zones` digest
    it was measured against; where the page was re-keyed since, or never measured, no
    witness is written, and `validate` refuses the page until it is.
    """
    from .zones import zones_digest
    rec = load_opens(root).get("pages", {}).get(norm_ref(ref))
    if rec is None:
        # No `--commit` in the wording: a double hyphen ends an XML comment.
        return ('      <!-- generator: no measured opening for this page in '
                'data/opens.json; measure it with `harness zones opens` and commit '
                'the receipt -->')
    if rec.get("zones") != zones_digest(ref, root):
        return ('      <!-- generator: data/opens.json measured this page against '
                'a gt/zones/ it no longer has; measure it again with `harness zones '
                'opens` and commit the receipt -->')
    return f'      <!-- opens: {rec["opens"]} (measured off the raster: data/opens.json) -->'


#: The block kinds that open an element of their own wherever they stand, so a
#: page opening on one may still take the label witness from the band below.
_OPENING_KINDS = frozenset({"heading", "title"})


def flow_starts(blocks: dict, patches: dict) -> frozenset[tuple[str, str]]:
    """`(ref, first line)` of every Other band ruled as flow (`_zone_opens`)."""
    return frozenset({(r, f) for (r, f, _), v in blocks.items()
                      if v.kind not in _OPENING_KINDS}
                     | {(r, f) for (r, f, _) in patches})


def _zone_opens(ref: str, root: Path, text: Book | None = None) -> str:
    """`continued` or `fresh` off the keyed label of the page's first prose band
    that sets a line, or `""` where it has none. The `zone-opens:` witness, for a
    page other than the one being built.

    **A page opening on an Other band ruled as flow has no label witness.** An element
    crossing a page is the same Other kind on both pages with the seam ruled `continues`
    (the editor, 2026-12-24), the kind stated on each page and never inferred from the
    neighbour. Such a band may be that continuation, and the label of the prose band
    *below* it says nothing about the gap (3-055's quotation). The band is ruled when a
    `rulings/band` row or a patch starts on its first line; a heading, a title, or
    an Other band nothing rules yet is passed over."""
    from .text import book
    text = text or book(root)
    bands = text.bands(ref)
    buckets = _assign(text.lines(ref), bands)
    head = True
    for b, k in zip(bands, buckets[:-1], strict=True):
        set_lines = [r for r in k if (r.get("text") or "").strip()
                     and not r.get("in_figdesc")]
        if not set_lines or b["label"] in APPARATUS_ZONES:
            continue
        if b["label"] in PROSE:
            return "continued" if b["label"] == "MainZone-Continued" else "fresh"
        if head and b["label"] == OTHER_ZONE:
            # Only the band the page opens on: a quotation below a heading is
            # opened by the heading.
            first = set_lines[0].get("line_id") or f"#{set_lines[0]['index']}"
            if (ref, first) in text.flow:
                return ""
        head = False
    return ""


def text_neighbour(ref: str, root: Path, step: int,
                   splits: dict[str, str] | None = None) -> str | None:
    """The nearest page before (`step=-1`) or after (`step=1`) `ref` in its part
    that the generator can build, stepping over leaves ruled not a text page — a
    paragraph runs past a plate. `None` where a text page without its inputs, or
    the part's edge, comes first: nothing joins across a page nobody has read."""
    from .refs import parse_ref
    from .zones import is_exempt, load_splits
    splits = load_splits(root) if splits is None else splits
    part, idx = parse_ref(ref)
    while True:
        idx += step
        if idx < 1:
            return None
        nxt = f"{part}-{idx:03d}"
        # The exemption ruling first, and never `scans/`: the rasters are derived
        # and absent from a clone, and the page must build the same without them.
        if is_exempt(nxt, root, splits):
            continue
        ocr, zones = _inputs(nxt, root)
        return nxt if ocr.exists() and zones.exists() else None


#: A `rulings/page_join` ruling → the verdict the generator marks by.
SEAM_VERDICTS = {"continues": "continued", "resumes": "resumed", "fresh": "fresh"}
#: The verdicts under which an element runs across the gap.
RUNS_ON = ("continued", "resumed")


def seam_verdict(ref: str, root: Path, text: Book | None = None) -> tuple[str, str]:
    """`(verdict, basis)` for the gap *before* `ref`: does a paragraph or quotation
    run across it? `verdict` is `continued`, `resumed`, `fresh`, or `""`
    (unsettled). `resumed` — an element runs across and its unit does not, a list
    going on at a new item — is a ruling's alone: no witness reads a container.

    **Two witnesses, and a ruling where they do not settle it.** The measured
    first-line indent (`data/opens.json`, `zones opens`) and the keyed zone label
    are independent, and where both say the same the gap is that (`witnesses`; `one
    witness` where a model set the label). With no measurable indent (a page opening on
    a heading) the label alone may say `fresh`, which is what an unwritten seam means
    anyway (`label`); it may not alone say `continued`, which writes markup on two
    pages. On a page that sets a text beside its translation the two are its two columns, each
    of which opens in the middle of a paragraph or does not (`two columns`). Anything else is
    `unsettled` until `rulings/page_join` rules it
    (`ruled`), and `ruling open --kind page_join` lists it. `seam.OPENS_MEANS` reads the
    indent.
    """
    from .columns import opens as columns_open
    from .layout import two_columns
    from .seam import OPENS_MEANS
    from .text import book
    from .zones import zones_digest
    text = text or book(root)
    if ref in text.seams:
        return SEAM_VERDICTS[text.seams[ref][0]], "ruled"
    if two_columns(root, ref) and (got := columns_open(text.lines(ref), ref, root)):
        return got, "two columns"
    rec = text.opens.get(ref)
    ink = (OPENS_MEANS.get(rec["opens"])
           if rec and rec.get("zones") == zones_digest(ref, root) else None)
    label = _zone_opens(ref, root, text)
    if ink and ink == label:
        # A model's label was judged off the same indent, so on unreviewed zones the
        # two are one witness and the basis says so.
        return ink, ("witnesses" if zone_source(ref, root)[1] == GT_RANK
                     else "one witness")
    if ink is None and label == "fresh":
        return "fresh", "label"
    return "", "unsettled"


#: The flow elements a seam marks, and what a page's edge may hold beside them.
#: A commentary note's `<ab>` is one: the note runs across a page as prose does.
_FLOW = re.compile(r"^\s*<(?:p|quote|ab|list|table)(?=[\s>])")


def _in_commentary(folio: str | None, toc: list[dict]) -> bool:
    """Is printed folio `folio` inside an item's commentary, by the Contents?

    An item's entry prints the folio its notes begin on (`notes`), and they run until
    the next item begins, on whose first page they may still run. The notes' own first
    page is not counted, since what runs onto it is the item's text."""
    if not (folio and str(folio).isdigit()):
        return False
    f = int(folio)
    items = sorted((e for e in toc if e.get("level") == 2
                    and isinstance(e.get("page_start"), int)),
                   key=lambda e: e["page_start"])
    for e in items:
        n = e.get("notes")
        if not isinstance(n, int) or f <= n:
            continue
        nxt = next((x["page_start"] for x in items if x["page_start"] > n), None)
        if nxt is None or f <= nxt:
            return True
    return False


_PLAIN_P = re.compile(r"^(\s*)<p>(.*)</p>\s*$", re.S)


def _continued_note(ref: str, root: Path, text: Book, back: int = 3,
                    splits: dict[str, str] | None = None) -> str | None:
    """The number of the commentary note running onto `ref`: the one the page before
    ends in. Only its last block runs over, so a note printed above a heading, or above
    a comment with no number of its own (`1-200`, `1-203`), is not it.

    It looks `back` text pages at most, for a note that fills a page of its own; `None`
    where the text that runs over is no numbered note's, or the text has no commentary
    rule."""
    rule = generate_rules(root)["commentary"]
    if not rule:
        return None
    at = ref
    for _ in range(back):
        at = text_neighbour(at, root, -1, splits)
        if at is None:
            return None
        flow = [b for b in text.page(at)["blocks"] if b["kind"] in ("prose", "other")]
        if not flow:
            return None
        if m := re.match(rule["opener"], " ".join(w["text"] for w in flow[-1]["words"])):
            return m["n"]
        if len(flow) > 1 or not flow[0]["label"].endswith("-Continued"):
            return None
    return None


def _commentary_tail(body: list[str], before: str, folio: str | None,
                     toc: list[dict], n: Callable[[], str | None]) -> list[str]:
    """The page's first block, where it is a commentary note's tail, set as one.

    A note is recognised by its opener (`21 (стр. 81).`), and the part a page turn
    carried over has none (`1-084`, from `1-083`'s note 11). Where the page opens
    continued and the Contents put its folio inside a commentary (`_in_commentary`), the
    block that continues is a note's if the page before ends in one, which prints its
    number (`_continued_note`); else it stays a paragraph. The Contents alone do not say:
    texts 47 and 48 share pages with the notes around them."""
    if before != "continued" or not _in_commentary(folio, toc):
        return body
    for i, line in enumerate(body):
        if _FURNITURE.match(line):
            continue
        m = _PLAIN_P.match(line)
        if m and (num := n()) is not None:
            body = list(body)
            body[i] = (f'{m[1]}<ab type="commentary"><note type="commentary" '
                       f'n="{num}" place="end">{m[2]}</note></ab>')
        return body
    return body


_FURNITURE = re.compile(r"^\s*(?:<(?:pb|milestone|figure|note|gap)\b|<!--)")


def _mark_seams(body: list[str], before: str, after: str, ref: str = "",
                nxt: str = "") -> list[str]:
    """The seam on the page's first and last flow element, from the verdicts on
    the gaps either side.

    **A paragraph is parted**: `@part` `F` began earlier, `I` runs past, `M` both,
    under `continued` only — a paragraph cannot resume.

    **A container is linked** — a `<quote>`, `<list>` or `<table>`, none of them in
    `att.fragmentable` — under `continued` and `resumed` both: `@next` on the
    half that runs out, pointing at the next page's first of its kind, and that
    half's `xml:id`. Both are ordinal 1 by construction, the element being its
    page's first flow element; `validate` recomputes the id and resolves the
    pointer. Only the forward link: `@prev` would need the previous page's
    count of the kind, which this page's build does not have. **Its unit runs on
    under `continued` alone** (`seam.UNITS`): a quotation's paragraph parted as
    above, a list's item or a table's row linked the same way as its container.
    Same kind on both sides is the convention (`rulings/band`); a link that
    meets another kind resolves to nothing, and `validate` says so."""
    def edge(order) -> int | None:
        for i in order:
            if _FURNITURE.match(body[i]):
                continue
            return i if _FLOW.match(body[i]) else None
        return None
    first = edge(range(len(body))) if before in RUNS_ON else None
    last = edge(range(len(body) - 1, -1, -1)) if after in RUNS_ON else None
    out = list(body)
    for i in {i for i in (first, last) if i is not None}:
        if _LINKED_HEAD.match(out[i]) or 'source="patches/' in out[i].split(">", 1)[0]:
            out[i] = _link_block(out[i], before if i == first else "",
                                 after if i == last else "", ref, nxt)
            continue
        opens = before == "continued" and i == first
        closes = after == "continued" and i == last
        if not (opens or closes):
            continue
        # A paragraph, or a commentary note's `<ab>`: `<note>` is not in
        # `att.fragmentable`, and the `<ab>` is the block that runs across.
        m = (re.match(r"^\s*<ab(?=[\s>])", out[i])
             or re.search(r"<p(?=[\s>])", out[i]))
        if m is None:
            continue
        at = m.end()
        out[i] = f'{out[i][:at]} part="{PART_OF_BITS[(opens, closes)]}"{out[i][at:]}'
    return out


#: A block whose seam is a link: a container outside `att.fragmentable`.
_LINKED_HEAD = re.compile(r"^\s*<(?:quote|list|table)(?=[\s>])")


def _link_block(block: str, opens: str, closes: str, ref: str, nxt: str) -> str:
    """One edge block, its seam written (`_mark_seams`). `opens` and `closes` are
    the verdicts on the gap before and after where this block touches it, else
    `""`. A patch's block may hold several top-level elements, so the first
    touches the gap before and the last the gap after."""
    from lxml import etree

    from .seam import UNITS, unit_bearer
    w = etree.fromstring(f"<w>{block}</w>")
    kids = [k for k in w if isinstance(k.tag, str)]
    if not kids:
        return block

    def mark(el, before: str, after: str) -> None:
        name = etree.QName(el).localname
        if name in ("p", "ab"):
            if part := PART_OF_BITS[(before == "continued", after == "continued")]:
                el.set("part", part)
            return
        if name not in UNITS:
            return
        if before in RUNS_ON and ref:
            el.set(XML_ID, f"{name}-{ref}-1")
        if after in RUNS_ON and nxt:
            el.set("next", f"#{name}-{nxt}-1")
        head, tail = unit_bearer(el, "first"), unit_bearer(el, "last")
        if name == "quote":
            # Its paragraph is parted, as a paragraph is anywhere.
            for u in {id(x): x for x in (head, tail) if x is not None}.values():
                mark(u, before if u is head else "", after if u is tail else "")
            return
        unit = UNITS[name]
        if before == "continued" and head is not None and ref:
            head.set(XML_ID, f"{unit}-{ref}-1")
        if after == "continued" and tail is not None and nxt:
            tail.set("next", f"#{unit}-{nxt}-1")

    if kids[0] is kids[-1]:
        mark(kids[0], opens, closes)
    else:
        mark(kids[0], opens, "")
        mark(kids[-1], "", closes)
    return (w.text or "") + "".join(etree.tostring(k, encoding="unicode", with_tail=True)
                                    for k in w)


def _producer(ref: str, root: Path) -> provenance.Producer:
    """What `tei generate` records about itself in the page it writes."""
    return provenance.Producer(
        step="harness tei generate", label="rule-built page", kind="rule",
        version=str(VERSION))


class Unready(ValueError):
    """A page the generator will not guess at. Carries the verb that fixes it.

    `ValueError` for `entities.Malformed`'s reason. **Not** `dispatch.Unready`, a
    different class of the same name.
    """


def _require(ref: str, root: Path) -> None:
    ocr, zones = _inputs(ref, root)
    if not ocr.exists():
        raise Unready(
            f"{ref}: no gt/ocr/ and no llm/ocr/: the page has no text yet. Read it "
            f"(`harness reading queue`) and accept the reading (`harness reading accept "
            f"{ref}`)")
    if not zones.exists():
        raise Unready(
            f"{ref}: no gt/zones/ — the paragraph boundaries are the human zone "
            f"labels, and a prediction is not one. Key the page in `harness zones edit`, "
            f"or `harness zones accept` an agent's review of it")


def _bands(ref: str, root: Path) -> list[dict]:
    """The page's zones as keyed, never cut further by `split_at_paragraphs`: that would
    add boundaries nobody keyed, off a raster (one speck of dirt in `1-160`'s gutter gave
    20). The measured check is `harness zones paragraphs`, answered in `gt/zones/`."""
    return read_zones(ref, root, store=zone_source(ref, root)[0])


def _assign(recs: list[dict], bands: list[dict]) -> list[list[dict]]:
    """Bucket lines into bands by vertical centre, plus a final bucket for the rest.

    Geometry and not the ALTO's `TAGREFS`: the bands may have been re-cut since `ocr
    predict` wrote those.

    **The line's vertical centre, not its top edge.** A cut is made at the top of the
    opening line's *ink*, and an ALTO polygon starts a few pixels above its ink, so by
    the top edge every paragraph's first line falls to the band above.

    **`y` alone; testing `x` too is a bug.** The zones are a vertical partition of a
    measured column (`docs/segmentation.md`), so a line a few pixels outside the band's
    `x` range is still that band's.

    The last bucket is lines inside no band, and they are **kept**: a stray line is
    visible and a dropped one is not.
    """
    buckets: list[list[dict]] = [[] for _ in bands] + [[]]
    for r in recs:
        mid = (r["vpos"] or 0) + (r.get("height") or 0) // 2
        for i, b in enumerate(bands):
            if b["y0"] <= mid < b["y1"]:
                buckets[i].append(r)
                break
        else:
            buckets[-1].append(r)
    return buckets


def _tier1_spans(rows: list[tuple[int, str]], by_line: dict[int, list[dict]],
                 offsets: list[int], native: frozenset[str], lang_of=None,
                 rank: str = GT_RANK,
                 checked: frozenset[int] = frozenset()) -> list[tuple[int, int, str, str]]:
    """Ratified Tier-1 tokens, as spans over the block's joined text.

    An unruled form is `<foreign index="N">Uweˊlen</foreign>`: the ratified text in
    place, with **no `xml:lang`**, because a language is a judgement and a rule may not
    infer one from a word's shape. `tier1_terms` is a floor over inventory marks and
    catches a German surname with a diaeresis (`Döring`, `1-022`) as it does a Chukchee
    form. The gate refuses a lang-less `<foreign>`, so each is a question a row in
    `rulings/language` answers: a language, or `none`.

    `@index` is the form's `tier1_terms` row, and marks the question open to the reading
    view and `validate`. Tokens are located on the line `tier1_terms` names and then
    translated to block offsets: searched for in the joined block, a token on two lines
    would resolve to the first both times.

    **A ruled language nests, one claim per element.** Where `lang_of` answers, the span
    is `<foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Uweˊlen</seg></foreign>`: the
    outer `@resp` is the language's rank, the inner the glyphs'. A form ruled `none` gets
    no wrap at all.

    `native` is the book's native languages (`layout.native_langs`): a form ruled any other
    holds no Tier-1 glyphs.

    `rank` is the glyphs', from the store the page's text came out of
    (`readings.text_source`): `#llm` on a page nobody has reviewed, but for the lines in
    `checked`, which the editor has answered for.
    """
    spans = []
    for (index, text), base in zip(rows, offsets, strict=True):
        pos = 0
        for t in by_line.get(index, []):
            i = text.find(t["text"], pos)
            if i < 0:
                # A broken word rejoined onto its neighbour, so not on this line of the
                # joined text. Skipped, not half-wrapped; `detector_flags` still has it.
                continue
            pos = i + len(t["text"])
            ruled = lang_of(t["text"], index) if lang_of else None
            if ruled is None:
                tags = (f'<foreign index="{t["index"]}">', "</foreign>")
            elif ruled[0] == rulings.NOT_FOREIGN:
                continue
            elif not is_tier1(ruled[0], native):
                # German, Russian, Latin: no Tier-1 glyphs to stamp, so no inner
                # element and no handle — an `@index` left behind is not TEI.
                tags = (f'<foreign xml:lang="{ruled[0]}" resp="{ruled[1]}">',
                        "</foreign>")
            else:
                # `validate` re-derives the glyphs' claim from their store on every run.
                # Its `ADOPTED` is not imported here: that module imports this one.
                tags = (f'<foreign xml:lang="{ruled[0]}" resp="{ruled[1]}">'
                        f'<seg resp="{GT_RANK if index in checked else rank}">',
                        "</seg></foreign>")
            spans.append((base + i, base + i + len(t["text"]), *tags))
    return spans


#: What may not stand either side of a phrase: a letter, a digit, a combining
#: mark, the dot-above or a hyphen, any of which would put the match inside a
#: longer word.
_WORD_EDGE = r"\w\u0300-\u036f\u02d9-"


def phrase_matcher(phrases: dict[str, tuple[str, str]]) -> re.Pattern | None:
    """One pattern over every phrase row, longest first, so a phrase inside a
    longer one is not matched at its head. Its words may stand on two lines."""
    if not phrases:
        return None
    alts = (r"\s+".join(map(re.escape, f.split()))
            for f in sorted(phrases, key=len, reverse=True))
    return re.compile(f"(?<![{_WORD_EDGE}])(?:{'|'.join(alts)})(?![{_WORD_EDGE}])")


def _phrase_spans(full: str, matcher: re.Pattern | None,
                  phrases: dict[str, tuple[str, str]], seen: set[str] | None = None,
                  fixed: Iterable[tuple[int, int, str]] = ()
                  ) -> list[tuple[int, int, str, str]]:
    """A `rulings/language` phrase row, wherever the block has its words in order:
    `<phr resp>` round them, the words' own `<foreign>` spans nested inside. **No
    `xml:lang`**: the phrase claims only that the words are one unit, at its row's rank.
    `seen` collects the rows that matched. `fixed` is the block's misprints,
    `(start, end, corrected)`: the words are matched as corrected, and the span is the
    print's."""
    if matcher is None:
        return []
    spans, full, back = [], *_with_fixes(full, fixed)
    for m in matcher.finditer(full):
        form = " ".join(m.group().split())
        lang_status = phrases.get(form)
        if lang_status is None:
            continue
        if seen is not None:
            seen.add(form)
        spans.append((back(m.start()), back(m.end(), end=True),
                      f'<phr resp="{rulings.LANG_RANK[lang_status[1]]}">', "</phr>"))
    return spans


def _corrected(fixes: list, done: list, errata: dict, cuts: dict | None = None
               ) -> list[tuple[int, int, str]]:
    """`_errata_spans`' answer as `_phrase_spans` takes it."""
    return [(s, e, _cut(errata[k].corrected, (cuts or {}).get(k)))
            for (s, e, *_), k in zip(fixes, done, strict=True)]


def _cut(said: str, cut: tuple[int, int] | None) -> str:
    """`said` without so many letters at its head and its foot."""
    head, foot = cut or (0, 0)
    return said[head:len(said) - foot]


def _names_across(full: str, ents: dict, taken: list[tuple],
                  misprints: list[tuple[int, int, rulings.Erratum, tuple]]
                  ) -> tuple[list[dict], dict[tuple, tuple[int, int]]]:
    """The names a correction is a part of, `Milky [may > Way]`: `(the hits, {the erratum's
    key: what its `<choice>` leaves out at either end})`. They are matched in the text as
    corrected, and stand where the print does.

    One wholly inside a correction is `_errata_spans`' to link. **A link goes round a whole
    correction or not at all**: what a row has beside the name, `may.¹` for `Way.¹`, is left
    out of both where the two sides have it alike, and where they differ there is no link.
    A model's correction that touches a native form (`taken`) is refused, and corrects no name."""
    made = sorted((a, b, e.corrected, key) for a, b, e, key in misprints
                  if e.status == "ratified" or not any(s[0] < b and a < s[1] for s in taken))
    if not made:
        return [], {}
    fixed, back = _with_fixes(full, ((a, b, said) for a, b, said, _ in made))
    runs, moved = [], 0
    for a, b, said, key in made:
        runs.append((a + moved, a + moved + len(said), full[a:b], said, key))
        moved += len(said) - (b - a)
    hits, cuts = [], {}
    for h in match(fixed, ents):
        core = h.get("core", (h["start"], h["end"]))
        over = [r for r in runs if r[0] < h["end"] and h["start"] < r[1]]
        if not over or any(start <= h["start"] and h["end"] <= stop
                           for start, stop, *_ in over):
            continue
        mine = {}
        for start, stop, was, said, key in over:
            head, foot = max(0, h["start"] - start), max(0, stop - h["end"])
            # What is cut off is on both sides, and leaves something of each.
            if was[:head] != said[:head] or was[len(was) - foot:] != said[len(said) - foot:] \
                    or head + foot >= min(len(was), len(said)):
                break
            mine[key] = (head, foot)
        else:
            def at(i: int, end: bool = False, over=over, mine=mine) -> int:
                for start, stop, _was, _said, key in over:
                    if start < i < stop:
                        head, foot = mine[key]
                        return back(i, end=True) - foot if end else back(i) + head
                return back(i, end=end)
            cuts |= {k: c for k, c in mine.items() if c != (0, 0)}
            hits.append({**h, "start": at(h["start"]), "end": at(h["end"], end=True),
                         "core": (at(core[0]), at(core[1], end=True)),
                         "said": fixed[core[0]:h["end"]]})
    return hits, cuts


def _with_fixes(full: str, fixed: Iterable[tuple[int, int, str]]
                ) -> tuple[str, Callable[..., int]]:
    """`full` with each misprint corrected, and where a place in that stands in `full`: one
    inside a correction is the edge of what was printed there."""
    parts, runs, at = [], [], 0                 # runs: (start there, start here, end here)
    size = 0
    for a, b, said in sorted(fixed):
        if a < at:
            continue
        parts += [full[at:a], said]
        size += a - at
        runs.append((size, size + len(said), a, b))
        size += len(said)
        at = b

    def back(i: int, end: bool = False) -> int:
        moved = 0
        for start, stop, a, b in runs:
            if i <= start:
                break
            if i < stop:
                return b if end else a
            moved = b - stop
        return i + moved
    return "".join([*parts, full[at:]]), back


def block_anchor(ref: str, rows: list[tuple[int, str]], by_index: dict[int, dict]
                 ) -> tuple[tuple[str, str, str], str]:
    """A band's `rulings/band` key — `(ref, first line @ID, last line @ID)` —
    and its `rulings.band_seen`, over the lines the band sets.

    The generator and the worklist both use this, so a ruling is looked up by the anchor
    it was written against. `rows` are the band's set lines (captions and empties already
    out); the text hashed is the line's own, before the hyphen join, since the join reads
    other pages."""
    recs = [by_index[i] for i, _ in rows]
    ids = [r.get("line_id") or f"#{r['index']}" for r in recs]
    seen = rulings.band_seen([(i, r.get("text") or "")
                              for i, r in zip(ids, recs, strict=True)])
    return (ref, ids[0], ids[-1]), seen


def _quoted_paragraphs(rows: list[tuple[int, str]], by_index: dict[int, dict]
                       ) -> list[list[tuple[int, str]]]:
    """A quotation's lines by paragraph. Its band is one, so nobody keyed a break inside it,
    and the print shows each twice: the opening mark again at the head of a line, and the
    line set in. Both are asked for: a speech may open at a line's head, and a speck moves a
    line's edge."""
    def x(i: int) -> int | None:
        return by_index[rows[i][0]].get("hpos") if 0 <= i < len(rows) else None

    out = [rows[:1]]
    for i, row in enumerate(rows[1:], 1):
        here, beside = x(i), [v for v in (x(i - 1), x(i + 1)) if v is not None]
        tall = by_index[row[0]].get("height") or 0
        if (row[1].startswith("“") and here is not None and beside and tall
                and all(here - v >= tall for v in beside)):
            out.append([])
        out[-1].append(row)
    return out


def _ruled_block(ruled: rulings.BlockRuling, inner: str) -> str:
    """The element a block ruling writes, carrying the ruling's rank. A heading
    outside the ToC is a `<label>` in a `<p>`, the commentary heading's shape: a
    page file is div-less, and TEI has no `<head>` for the middle of a body."""
    resp = ruled.rank
    if ruled.kind in ("quote", "paraphrase"):
        typed = ' type="indirect"' if ruled.kind == "paraphrase" else ""
        return (f'      <quote{typed} resp="{resp}">\n        <p>{inner}</p>\n'
                f'      </quote>')
    if ruled.kind in ("heading", "title"):
        return f'      <p><label type="{ruled.kind}" resp="{resp}">{inner}</label></p>'
    if ruled.kind == "attribution":
        return f'      <p rend="attribution" resp="{resp}">{inner}</p>'
    return f'      <p resp="{resp}">{inner}</p>'


def _lang_resolver(ref: str, root: Path, recs: list[dict], ents: dict,
                   consulted: rulings.Consulted | None = None,
                   text: Book | None = None, errata: dict | None = None):
    """`(form, line index) → (lang, rank) | None`: the ruling here, then the form's own
    table, then an entity alias's language (`#mz`), else unjudged.

    **A misprint is asked about as its correction** (`errata`, the page's): it is no word,
    so it has that one's language, and a row of its own is dead. Only where the correction
    has none is its own row read: `Nекрасовъ`, a Latin N in a Russian surname, looks native
    and its correction does not.

    A ruling on one place is keyed by the line's ALTO `@ID`, which `gt/ocr/` never
    renumbers, so it outlives every edit but one to the line it judged.
    """
    from .entities import alias_langs
    line_id = {r["index"]: r.get("line_id") for r in recs}
    from .text import book
    text = text or book(root)
    here, forms = text.languages_here, text.languages
    aliases = alias_langs(ents)

    def ruled(form: str, at: str | None) -> tuple[str, str] | None:
        hit = here.get((at, form)) or forms.get(form)
        if consulted is not None:
            if (at, form) in here:
                consulted.here.add((at, form))
            if form in forms:
                consulted.forms.add(form)
        if hit is not None:
            return rulings.tei_lang(hit[0]), rulings.LANG_RANK[hit[1]]
        if form in aliases:
            return aliases[form], "#mz"
        return None

    def lang_of(form: str, index: int) -> tuple[str, str] | None:
        form = unicodedata.normalize("NFD", form)
        # A caption is its own line id (`fig:` and its zone), and its misprint's names
        # the leaf too.
        at = index if isinstance(index, str) else line_id.get(index)
        row = f"fig:{ref}/{index.removeprefix('fig:')}" if isinstance(index, str) else at
        # The row is of the word, or of the word with what the sentence hangs on it.
        e = next((e for (page, line, printed), e in (errata or {}).items()
                  if (page, line) == (ref, row) and (
                      rulings.corrects_native(e, printed, form)
                      or rulings.joins_native(e, printed) and form in printed.split())), None)
        if e is not None:
            said = ruled(unicodedata.normalize("NFD", e.word), at)
            if said is not None:
                return said
        return ruled(form, at)
    return lang_of


def _cited_owner(h: dict, full: str, sigla: list[dict], store: dict,
                 pats: Patterns) -> str | None:
    """The work an ambiguous name means where the page *cites* it, or None.

    `Wrangell` is claimed by `person:wrangell` and `source:wrangell-1840`, and the name
    alone does not say which. A page locator does: `Wrangell, p. 338` is the book.

    **It chooses among the store's own claims and never adds one**: the work must be an
    entity that already claims this form, and two human-keyed tables must agree, the
    printed sigla and the `authority:` on the entry.
    """
    key = citations.cited(h["form"], full[h["end"]:h["end"] + 80], sigla, pats)
    if not key:
        return None
    work = citations.work_of(key, store)
    return work if work and work in h["ids"] else None


@dataclass(frozen=True)
class TurnedName:
    """A name begun at the foot of one page and ended at the head of the next."""
    foot: str
    head: str
    form: str
    owner: str
    rank: str
    once: bool


#: How many words either side of a page turn a name may be looked for in.
_TURN_WORDS = 8


def turned_name(ref: str, text: Book, ents: dict, autos: dict) -> TurnedName | None:
    """The name a rule links that runs from `ref` onto the next page, where the paragraph
    does. A word the turn cuts belongs to the foot, as the page sets it. Not a contested
    name: its card is linked where the name stands whole."""
    nxt = text.next(ref)
    if nxt is None or text.gap(nxt) != "continued":
        return None
    ends, opens = text.ends(ref)[1], text.ends(nxt)[0]
    if not ends or not opens:
        return None
    foot = " ".join(w["text"] for w in ends["words"][-_TURN_WORDS:])
    head = " ".join(w["text"] for w in opens["words"][:_TURN_WORDS])
    for h in match(f"{foot} {head}", ents):
        if h["start"] < len(foot) < h["end"] and len(h["ids"]) == 1 \
                and (owner := link_owner(h, autos)):
            return TurnedName(foot[h["start"]:], head[:h["end"] - len(foot) - 1], h["form"],
                              owner, rank_of([h]), h["scope"] == "first")
    return None


def _half_spans(full: str, foot: TurnedName | None, head: TurnedName | None
                ) -> list[tuple[int, int, TurnedName, bool]]:
    """`(start, end, the name, whether this is its second half)` in a block that ends the
    page (`foot`) or begins it (`head`)."""
    def printed(half: str) -> str:
        return r"\s+".join(re.escape(w) for w in half.split())
    out = []
    if head and (m := re.match(printed(head.head), full)):
        out.append((m.start(), m.end(), head, True))
    if foot and (m := re.search(printed(foot.foot) + "$", full)):
        out.append((m.start(), m.end(), foot, False))
    return out


def _entity_spans(full: str, taken: list[tuple], ents: dict, autos: dict,
                  sigla: list[dict], store: dict, pats: Patterns, once: set[str],
                  ruled=None, verdicts: dict | None = None,
                  misprints: list[tuple[int, int, rulings.Erratum, tuple]] | None = None,
                  headings: list[tuple[int, int]] | None = None,
                  halves: list[tuple[int, int, TurnedName, bool]] | None = None,
                  cuts: dict[tuple, tuple[int, int]] | None = None
                  ) -> tuple[list[tuple], list[tuple], list[dict]]:
    """Trigger hits over the block: the ones a rule may link, and the ones it may not.

    Returns `(tier1, links, candidates)`: the Tier-1 spans back, because a hit that
    coincides with one rewrites that span rather than adding a second beside it.

    **Matched over the joined block, not per line**: `1-021` sets "the Jesup North /
    Pacific Expedition" across two lines.

    **A hit that exactly coincides with a Tier-1 handle, or wholly contains one,
    encloses it**; `water:kolyuchin-bay` carries `Kuluˊči Bay`:

        <name type="hydronym" ref="water:kolyuchin-bay" resp="#mz"
          ><foreign index="2">Kuluˊči</foreign> Bay</name>

    Each `@resp` is a claim about its own element: the outer says which entity the
    string names, the inner keeps its own rank and its open language question. Text
    beyond the handle must be ASCII, because an `#mz` element never carries a glyph of
    its own (`validate`).

    **A partial overlap is refused, and becomes a candidate**: nothing may pick where the
    form ends.

    **`once` spends its link on the page's first occurrence, and every later one goes
    bare *and silent***, before the straddle test too. The caller owns the set for the
    length of the page. Which hits it admits is `entities.rule_links`' decision, so that
    this and the re-deriver in `validate` cannot drift apart.

    **Every hit asks `ruled` first** (`rulings.occurrences`, looked
    up by the line it starts on), whatever a rule would link it to: `none` leaves it bare and silent, an entry links
    it at the ruling's rank. A form inside a longer native name takes `none` and
    nothing else. Its extent is the question no rule can answer, and a ruling
    naming an entry there is refused, the hit left asking. `verdicts` collects
    each ruling's key: `None` applied, else why not.

    **A name wholly inside a misprint's print is no link** (`misprints`, each with its
    correction and its key): the reader is shown the correction, and that is what links
    (`_errata_spans`). One that a correction is part of is matched as corrected
    (`_names_across`), and outranks what the print alone would match there; `cuts` is told
    which corrections must be set narrower for it.

    **No rule links a name in a heading** (`headings`, their extents), and it does not spend
    a `once` name's link, which is the first mention's in the text. A ruling still does.

    **Half a name cut by a page turn links where the whole name does** (`halves`,
    `turned_name`), and what the half alone would match is not asked about. A ruling on
    the half's own line outranks it.
    """
    from .entities import rule_links

    by_bounds = {(s[0], s[1]): i for i, s in enumerate(taken)}
    tier1 = list(taken)
    links, candidates = [], []
    # A name widened over a native form's span (`entities.match`) falls back to the
    # surname: the handle is the form's, and a link may not take half of it.
    hits = [h if h.get("core", (h["start"],))[0] == h["start"]
            or not any(s[0] < h["core"][0] and h["start"] < s[1] for s in taken)
            else dict(h, start=h["core"][0], text=full[h["core"][0]:h["end"]])
            for h in match(full, ents)
            if not any(a <= h["start"] and h["end"] <= b for a, b, *_ in misprints or ())]
    across, narrower = _names_across(full, ents, taken, misprints or [])
    if across:
        hits = sorted([*across, *(h for h in hits if not any(
            h["start"] < x["end"] and x["start"] < h["end"] for x in across))],
            key=lambda h: h["start"])
        if cuts is not None:
            cuts.update(narrower)
    for a, b, name, second in halves or ():
        under = [h for h in hits if h["start"] < b and a < h["end"]]
        if any(s[0] < b and a < s[1] for s in taken) or any(
                h["start"] < a or b < h["end"] or (ruled is not None and ruled(h) is not None)
                for h in under):
            continue
        hits = [h for h in hits if h not in under]
        links.append((a, b, *link_tags(name.owner, resp=name.rank)))
        if second and name.once:
            once.add(name.form)
    # A citation resolves a contested surname before the card does, and is left out of
    # `rule_links` so it does not spend the card's one link: `Boas, p. 569` is the book,
    # and the bare `Boas` two lines on still gets the card.
    cited = {}
    # A ruling on the line is of this one place, and outranks the rule for the form.
    settled = {(h["start"], h["end"]) for h in hits
               if ruled is not None and ruled(h) is not None}
    hits = [h for h in hits if (h["start"], h["end"]) in settled or not any(
        a <= h["start"] and h["end"] <= b for a, b in headings or ())]
    for h in hits:
        if len(h["ids"]) > 1 and not h["hyphenated"] and (h["start"], h["end"]) not in settled:
            work = _cited_owner(h, full, sigla, store, pats)
            if work:
                cited[(h["start"], h["end"])] = work
    allowed = {(h["start"], h["end"]) for h in rule_links(
        [h for h in hits if (h["start"], h["end"]) not in {*cited, *settled}], autos, once)}
    for h in hits:
        here = (h["start"], h["end"])
        at = by_bounds.get(here)
        owner = None if here in settled else cited.get(here) or link_owner(h, autos)
        if (owner is not None and here not in cited
                and (h["scope"] == "first" or len(h["ids"]) > 1) and here not in allowed):
            continue
        if owner is None and not h["hyphenated"] and here not in settled:
            owner = _cited_owner(h, full, sigla, store, pats)
        resp, rule = rank_of([h]), None
        if owner is None and ruled is not None and (rule := ruled(h)) is not None:
            key, o = rule
            if o.entity == "none":
                if verdicts is not None:
                    verdicts[key] = None
                continue
            owner, resp = o.entity, o.rank
            # **An occurrence ruling covers the form it names**, the surname, and
            # not the names `entities.match` widened it over: the row is keyed by
            # that form, and `validate` re-derives the span against the row.
            core = h.get("core", (h["start"], h["end"]))
            h = dict(h, start=core[0], text=full[core[0]:h["end"]])
        over = [s for s in taken if h["start"] < s[1] and s[0] < h["end"]]
        if at is None and over:
            held = all(h["start"] <= s[0] and s[1] <= h["end"] for s in over)
            rest = full[h["start"]:h["end"]]
            for s in sorted(over, reverse=True):
                rest = rest[:s[0] - h["start"]] + rest[s[1] - h["start"]:]
            if not (held and rest.isascii()):
                # Asked even where a rule owns the form: a straddle cannot be linked.
                if rule is None and ruled is not None:
                    rule = ruled(h)
                if rule is not None and verdicts is not None:
                    if rule[1].entity == "none":
                        verdicts[rule[0]] = None
                        continue
                    verdicts[rule[0]] = ("the form stands inside a longer native "
                                         "name, which no ruling may link part of: "
                                         "rule it `none`, or give the name an alias")
                candidates.append(dict(h, straddles=True))
                continue
            if owner:
                if rule is not None and verdicts is not None:
                    verdicts[rule[0]] = None
                links.append((h["start"], h["end"], *link_tags(owner, resp=resp)))
                continue
        if not owner:
            # A Russian spelling is reached in small letters too, for the adjectives made of
            # names. A word that means other things is no name in those («носъ», a nose).
            if h["auto"] or h["hyphenated"] or not (
                    h["form"][:1].isupper() and h["text"][:1].islower()):
                candidates.append(h)
            continue
        if rule is not None and verdicts is not None:
            verdicts[rule[0]] = None
        if at is None:
            links.append((h["start"], h["end"], *link_tags(owner, resp=resp)))
            continue
        start, end, open_, close = tier1[at]
        outer, shut = link_tags(owner, over_name=open_.startswith("<name"), resp=resp)
        tier1[at] = (start, end, f"{outer}{open_}", f"{close}{shut}")
    return tier1, links, candidates


def _names_in(text: str, start: int, end: int, ents: dict, autos: dict,
              once: set[str], ruled: Callable[[dict], tuple | None] = lambda _: None,
              verdicts: dict | None = None) -> list[tuple]:
    """The links on the names standing whole between two places of a text, read in all of it,
    so part of a longer name is not the shorter one. A ruling on the line outranks the rule
    here as it does in the print (`_entity_spans`)."""
    from .entities import rule_links
    here, out = [], []
    for h in match(text, ents):
        if not (start <= h["start"] and h["end"] <= end):
            continue
        at = h.get("core", (h["start"],))[0]
        if (rule := ruled(dict(h, said=text[at:h["end"]]))) is None:
            here.append(h)
            continue
        key, o = rule
        if verdicts is not None:
            verdicts[key] = None
        if o.entity != "none":
            out.append((at, h["end"], *link_tags(o.entity, resp=o.rank)))
    return out + [(h["start"], h["end"], *link_tags(link_owner(h, autos), resp=rank_of([h])))
                  for h in rule_links(here, autos, once)]


def _asks(hit: dict) -> str:
    """Why a rule may not say which entry a candidate names, or `""` where it only waits for
    the entry to be approved."""
    if hit.get("straddles"):
        return "inside a longer name"
    if hit["hyphenated"]:
        return "printed with a hyphen"
    if len(hit["ids"]) > 1:
        return "several entries have it"
    return "" if hit["auto"] else "it means other things too"


def _figref_spans(full: str, names: Set[str], pats: Patterns,
                  read: Callable[[str], str] = lambda _: "") -> list[tuple]:
    """The block's cross-references, marked where a rule may mark them. `read` is told
    each one (`figrefs.label`) and gives what `rulings/reference_here` says it means.

    Stamped `#mz`; `validate` re-derives every one from the page's own text.

    **Another author's plate is not marked at all.** Bogoras cites Nelson, Murdoch and
    Sauer by plate number in the words he uses for his own, and `Sauer, Plate XIV`
    collides with this book's Plate XIV. The citing name stands in the text before the
    reference.
    """
    out = []
    ours = [s for s in figrefs.scan(full, pats)
            if not figrefs.foreign_citation(full[:s["start"]], names, pats)]
    for span in figrefs.left_out(ours, lambda label: read(label) == "none"):
        out.append((span["start"], span["end"],
                    f'<ref{figrefs.mark(span)} resp="#mz">', "</ref>"))
    return out


def _emit(full: str, spans: list, indent: str) -> str:
    """The block's text with its spans marked, printed line breaks preserved.

    The breaks let anyone read the file against the raster line by line; TEI collapses
    whitespace in prose. A span that straddles one keeps it inside the element.

    **Containment nests; anything else is first-one-wins**: in a partial overlap the
    earlier span keeps the text and the other is dropped.
    """
    def wrap(s: str) -> str:
        return escape(s).replace("\n", f"\n{indent}")

    # Outermost first where two spans start together, so the container claims the text.
    # A zero-width span (`<lb n>`, a margin line number) goes before everything at its
    # offset: set after a span opening there it would be dropped.
    ordered = sorted(spans, key=lambda s: (s[0], s[1] != s[0], -(s[1] - s[0])))

    def render(items: list, lo: int, hi: int) -> str:
        out, pos, i = [], lo, 0
        while i < len(items):
            span = items[i]
            start, end, open_ = span[0], span[1], span[2]
            if start < pos:                   # overlapping; first one wins
                i += 1
                continue
            out.append(wrap(full[pos:start]))
            held, j = [], i + 1
            while j < len(items) and items[j][0] < end:
                if items[j][1] <= end:
                    held.append(items[j])
                j += 1
            if len(span) > 3:                 # a wrapper: text goes inside it
                out.append(open_ + render(held, start, end) + span[3])
            else:                             # an empty handle: text goes away
                out.append(open_)
            pos, i = end, j
        out.append(wrap(full[pos:hi]))
        return "".join(out)

    return render(ordered, 0, len(full))


def _line_marks(lines: list[int], offsets: list[int], margins: dict, checked: frozenset[int],
                rank: str) -> list[tuple[int, int, str]]:
    """The `<lb/>` at the head of a line: with `@n`, the number the margin prints there;
    with `@resp`, whose the text is from here on. A page nobody has checked is the model's
    on its `<body>`, so each line the editor has answered for is marked `#ed`, and the next
    that is not, as the page's again. **A point, not a wrapper**: a link or a phrase may
    run over the end of the line."""
    out, now = [], rank
    for ln, at in zip(lines, offsets, strict=True):
        mine = ln in checked
        whose = "#ed" if mine else rank
        n = f' n="{margins[ln][0]}"' if ln in margins else ""
        resp = f' resp="{whose}"' if mine or whose != now else ""
        now = whose
        if n or resp:
            out.append((at, at, f"<lb{n}{resp}/>"))
    return out


def _errata_spans(rows: list[tuple[int, str]], offsets: list[int],
                  by_index: dict[int, dict], page_errata: dict, others: list,
                  lang_of, references=lambda _: [], names=lambda *_: [],
                  cuts: dict | None = None
                  ) -> tuple[list, list, dict]:
    """The `<choice>` each `rulings/misprint` row sets over its printed string:
    `(spans, the key each applies, {key: why refused})`.

    **The print stays, in `<sic>`, and keeps every span the rule set inside it**, but for
    a name's link, which is the correction's (`_entity_spans`). The
    correction is the row's, at its rank, and a cross-reference or a name it sets right is
    marked in it too (`references`, `names`, asked of the block as corrected): a link
    follows the correction.
    Refused where the string touches a Tier-1
    form, unless the editor corrects that one word whole (`rulings.corrects_native`), puts one together that the print sets
    with a space in it (`rulings.joins_native`), or leaves
    each such word as printed and sets right what is beside it (`rulings.keeps_native`); where
    it does not stand exactly once on its line; or where a span the rule set crosses its
    edge, since `_emit` would silently drop one.

    A corrected native word is marked with its language and no `<seg>`: that is the claim
    that `gt/ocr/` holds these glyphs, and it holds the print's."""
    spans, applied, refused = [], [], {}
    full = "\n".join(t for _, t in rows)
    for (idx, text), at in zip(rows, offsets, strict=True):
        line = by_index[idx].get("line_id")
        for key, e in page_errata.items():
            if key[1] != line:
                continue
            printed = key[2]
            if text.count(printed) != 1:
                refused[key] = (f"{printed!r} stands {text.count(printed)} times on "
                                f"the line")
                continue
            s = at + text.index(printed)
            end = s + len(printed)
            said = e.corrected
            if cut := (cuts or {}).get(key):        # a name's link stops inside it
                s, end, said = s + cut[0], end - cut[1], _cut(said, cut)
            tier1 = [o for o in others if o[0] < end and o[1] > s
                     and o[2].startswith("<foreign")]
            inside = [full[o[0]:o[1]] for o in tier1 if s <= o[0] and o[1] <= end]
            kept = rulings.keeps_native(e, inside) if len(inside) == len(tier1) else None
            joined = len(inside) == len(tier1) and rulings.joins_native(e, printed)
            if tier1 and kept is None and not joined and not (
                    len(tier1) == 1 and tier1[0][0] == s and tier1[0][1] <= end
                    and rulings.corrects_native(e, printed, full[s:tier1[0][1]])):
                refused[key] = (f"{printed!r} touches the Tier-1 form "
                                f"{text[max(0, tier1[0][0] - at):tier1[0][1] - at]!r}"
                                ", which only the editor may correct, one whole "
                                "word for another")
                continue
            cross = [o for o in others if o[0] < end and o[1] > s and o[0] != o[1]
                     and not (s <= o[0] and o[1] <= end)
                     and not (o[0] <= s and end <= o[1])]
            if cross:
                refused[key] = (f"{printed!r} cuts across "
                                f"{cross[0][2].split()[0].lstrip('<')} markup "
                                "the rule set")
                continue
            applied.append(key)
            to = s + len(said)
            whole = full[:s] + said + full[end:]
            # A name's link goes round the word it is, and the correction may stand in one.
            marks = [] if any(o[0] <= s and end <= o[1] and o[:2] != (s, end)
                              and "ref=" in o[2] for o in others) else names(whole, s, to)
            if kept is not None:
                for form, n in zip(inside, kept, strict=True):
                    lang = lang_of(form, idx)
                    marks.append((s + n, s + n + len(form), "<foreign>" if lang is None else
                                  f'<foreign xml:lang="{lang[0]}" resp="{lang[1]}">',
                                  "</foreign>"))
            elif tier1 and (lang := lang_of(e.word, idx)) is None:
                # An unruled word, asked about as any other is (`_tier1_spans`).
                marks.append((s, s + len(e.word), "<foreign>", "</foreign>"))
            elif tier1 and lang[0] != rulings.NOT_FOREIGN:
                marks.append((s, s + len(e.word), f'<foreign xml:lang="{lang[0]}" '
                              f'resp="{lang[1]}">', "</foreign>"))
            corr = _emit(said, [(a - s, b - s, *tags)
                                       for a, b, *tags in [*marks, *references(whole)]
                                       if s <= a and b <= to], "")
            spans.append((s, end, "<choice><sic>",
                          f'</sic><corr resp="{e.rank}">{corr}</corr></choice>'))
    return spans, applied, refused

def _transpose_spans(ref: str, rows: list[tuple[int, str]], offsets: list[int],
                     by_index: dict[int, dict], page_rulings: dict, others: list
                     ) -> tuple[list, str, set, dict]:
    """The `<seg>` round each line of a `rulings/line_swap` row, and the
    `<listTranspose>` that says the text reads the second first:
    `(spans, metadata, applied keys, {key: why refused})`.

    **The print's order stays**; the reading order is a statement beside it, TEI's
    `<transpose>` (an ordered list of pointers), at the row's rank. Refused where the two
    are not consecutive lines of this block, or where a span the rule set crosses a
    line's edge."""
    spans, meta, applied, refused = [], [], set(), {}
    lines = [by_index[idx].get("line_id") for idx, _ in rows]
    for n, (key, t) in enumerate(sorted(page_rulings.items()), start=1):
        _, first, second = key
        if first not in lines and second not in lines:
            continue
        if first not in lines or second not in lines:
            refused[key] = "the two lines are in different blocks"
            continue
        i, j = lines.index(first), lines.index(second)
        if j != i + 1:
            refused[key] = (f"{second} is not the line after {first}: a "
                            "transposition swaps two consecutive lines")
            continue
        ids, edges = [], []
        for k, which in ((i, "a"), (j, "b")):
            s, end = offsets[k], offsets[k] + len(rows[k][1])
            edges.append((s, end))
            ids.append(f"transpose-{ref}-{n}{which}")
        cross = [o for o in others for s, end in edges
                 if o[0] < end and o[1] > s and o[0] != o[1]
                 and not (s <= o[0] and o[1] <= end)]
        if cross:
            refused[key] = (f"{cross[0][2].split()[0].lstrip('<')} markup crosses a "
                            "line's edge")
            continue
        applied.add(key)
        for (s, end), xid in zip(edges, ids, strict=True):
            spans.append((s, end, f'<seg type="transposed" xml:id="{xid}">', "</seg>"))
        meta.append(f'<listTranspose resp="{t.rank}"><transpose>'
                    f'<ptr target="#{ids[1]}"/><ptr target="#{ids[0]}"/>'
                    "</transpose></listTranspose>")
    return spans, "".join(meta), applied, refused


#: A block that is a number and its full stop and nothing else (`17.`), or
#: those and a note marker on the number, closed or not (`1-444`'s `145.¹)`).
_NUMBER_LINE = re.compile(r"\s*(\d{1,3})\.\s*(?:[⁰¹²³⁴⁵⁶⁷⁸⁹]+\)?)?\s*$")

#: **A page comment names the store or verb that answers it, never an edit to the
#: page**, since nobody edits one.
def _occurrence(line: str) -> str:
    """Where the answer to an entity candidate goes: a row keyed by its line."""
    return (f"What this occurrence means is a row of rulings/entity_link "
            f"against line {line}: the entry it names, or `none`")


def comment_safe(text: str) -> str:
    """`text` as an XML comment may hold it: no `--`, which XML forbids there.

    A quoted token can hold one (`1-379` breaks `Чело-` / `-вѣкъ`). A WORD JOINER
    (U+2060) goes between the hyphens: invisible, and legal.
    """
    while "--" in text:
        text = text.replace("--", "-⁠-")
    return text


def _commentary_check(rows: list[tuple[int, str]], folio: str | None,
                      toc: list[dict]) -> list[str]:
    """A comment where the commentary's heading and the ToC disagree on its folio.

    The heading names its item (`Примѣчанія къ № 7.`), and the Contents print the folio
    that item's notes begin on (`toc.json` `notes`). Silent where either is missing.
    """
    nums = re.findall(r"\d+", " ".join(t for _, t in rows))
    if len(nums) != 1 or folio is None or not folio.isdigit():
        return []
    entry = next((e for e in toc if str(e.get("number")) == nums[0]
                  and e.get("notes") is not None), None)
    if entry is None or entry["notes"] == int(folio):
        return []
    return [f'      <!-- commentary heading for № {nums[0]} on folio {folio}, '
            f'but edition/toc.json prints its notes at folio {entry["notes"]}. '
            f'One of the two is misread: correct gt/ocr/ or edition/toc.json -->']


def margin_numbers(recs: list[dict], root: Path, ref: str) -> dict[int, tuple[str, str]]:
    """The printed line numbers set in the margin: `{line index: (n, text without it)}`.

    The 1900 *Materials* numbers the lines of its texts in the margin (`5 мѣщаютъ…`),
    and the text layer read the number into the line. A number alone could be prose (`10
    сына принесла`, a count of sons), so it is taken only where the line's box also
    **overhangs the column** by the book's measured `text_rule.number_pad` on the side
    the number stands: 60–104 px on the left, ~120 on the right, against ~15 px of
    ordinary wander. The column is `zones_rule.row_column`'s.

    **The overhang is the witness, never the count of five**: 1-152 sets `12` and 1-184
    `7` beside a text's last lines.

    **A number keyed as a line of its own**, wholly outside the column, numbers the text
    line its box overlaps most and leaves the prose (1-177's `15`). Where no line
    overlaps it, or that line has a number already, it stays where it is.

    A book whose zones config has no `text_rule` (*The Chukchee*) gets nothing.
    """
    from . import zones_config as zc
    from .zones_rule import row_column

    try:
        cfg = zc.raw_config(root)
    except zc.ConfigError:
        return {}
    rule = cfg.get("text_rule")
    if not rule:
        return {}
    measure = int(zc.part_spec(cfg, ref)["measure"])
    x0 = row_column([r for r in recs if r.get("hpos") is not None], measure,
                    float(cfg["width_tolerance_px"]))
    if x0 is None:
        return {}
    pad = rule["number_pad"]
    out: dict[int, tuple[str, str]] = {}
    body = [r for r in recs if (r.get("zone") or "").startswith("MainZone")
            and r.get("hpos") is not None]
    # Where the page is askew, the edge of the lines above and below is the nearer witness.
    beside = {b["index"]: min(int(a["hpos"]), int(c["hpos"]))
              for a, b, c in zip(body, body[1:], body[2:], strict=False)}
    lone = []
    for r in body:
        text = r.get("text") or ""
        toks = text.split()
        left, right = int(r["hpos"]), int(r["hpos"]) + int(r["width"])
        if len(toks) == 1 and toks[0].isdigit() and (right <= x0 or left >= x0 + measure):
            lone.append(r)      # wholly outside the column
        elif len(toks) < 2:
            continue
        elif toks[0].isdigit() and left <= max(x0, beside.get(r["index"], x0)) - pad:
            out[r["index"]] = (toks[0], text.lstrip()[len(toks[0]):].lstrip())
        elif toks[-1].isdigit() and right >= x0 + measure + pad:
            out[r["index"]] = (toks[-1], text.rstrip()[:-len(toks[-1])].rstrip())

    def overlap(a: dict, b: dict) -> int:
        top = max(int(a["vpos"]), int(b["vpos"]))
        return min(int(a["vpos"]) + int(a["height"]), int(b["vpos"]) + int(b["height"])) - top

    for n in lone:
        best = max((r for r in body if r is not n and len((r.get("text") or "").split()) > 1),
                   key=lambda r: overlap(n, r), default=None)
        if best is None or overlap(n, best) <= 0 or best["index"] in out:
            continue
        out[best["index"]] = (n["text"].strip(), best.get("text") or "")
        out[n["index"]] = (n["text"].strip(), "")
    return out


def page_blocks(ref: str, root: Path = Path("."), shared: Stores | None = None,
                consulted: rulings.Consulted | None = None
                ) -> tuple[list[tuple[dict | None, list[tuple[int, str]]]],
                           list[dict]]:
    """The page's text in the blocks the rules read it as, and its hyphen verdicts.

    One entry per band, in order, each `(band, [(line index, text), …])`; the last
    entry's band is None and holds the lines inside no zone. **The words are the
    book's one text** (`text.Book.rows`, `docs/text.md`): a word broken across two
    lines, or across the page turn, is whole on the line it starts on, and nothing
    here joins one. Each verdict carries `line`; `build` asks about the open ones.

    A block is the unit an alias is matched over, here and in `reading context`.
    """
    from .text import book
    text = shared.text if shared is not None else book(root)
    rows, verdicts = text.rows(ref)
    if consulted is not None:
        consulted.hyphens |= text.reached(ref)
    return rows, verdicts


def build(ref: str, root: Path = Path("."),
          shared: Stores | None = None,
          consulted: rulings.Consulted | None = None) -> tuple[str, dict]:
    """The page's generated TEI, and a report of what the rules could and could not do.

    `shared` is a `Stores` a caller sweeping pages built once; without one this reads
    them itself. `consulted`, where given, collects every ruling key the rules reached:
    `rulings.dead`'s witness of which rulings still apply.
    """
    ref = norm_ref(ref)
    _require(ref, root)
    ocr, text_rank = text_source(ref, root)
    native = layout.native_langs(root)

    mine = checked(ref, root) or frozenset()
    sh = shared if shared is not None else stores(root)

    recs = page_lines(ocr, root, ref=ref)
    running = _running_title(recs, ref, root)
    margins = margin_numbers(recs, root, ref)
    blocks, hyphens = page_blocks(ref, root, sh, consulted=consulted)
    bands = [b for b, _ in blocks[:-1]]
    buckets = [rows for _, rows in blocks]

    base = {r["index"]: r["baseline"] for r in recs if r.get("baseline")}
    by_line: dict[int, list[dict]] = {}
    # `keys=False`: the generator buckets by `line` and writes `index`; the
    # `key` column is `reading context`'s and costs a corpus walk to build.
    for t in tier1_terms(ref, root, keys=False, text=sh.text):
        by_line.setdefault(t["line"], []).append(t)

    store, ents, autos = sh.store, sh.ents, sh.autos
    cited, sigla, pats = sh.cited, sh.sigla, sh.references
    phrase_rows, phrases_at = sh.phrases, sh.phrases_at
    by_index = {r["index"]: r for r in recs}
    block_rulings, patch_rulings = sh.blocks, sh.patches
    page_errata = {k: v for k, v in sh.errata.items() if k[0] == ref}
    lang_of = _lang_resolver(ref, root, recs, ents, consulted, sh.text, page_errata)
    page_transpositions = {k: v for k, v in sh.transpositions.items() if k[0] == ref}
    page_occurrences = {k: v for k, v in sh.occurrences.items() if k[0] == ref}
    # The name each page turn cuts, and the line its half here stands on the edge of.
    onto = turned_name(ref, sh.text, ents, autos)
    back = sh.text.before(ref)
    from_ = turned_name(back, sh.text, ents, autos) if back else None
    first, last = sh.text.ends(ref) if onto or from_ else (None, None)
    head_line = first["words"][0]["at"][0][0] if from_ and first else None
    foot_line = last["words"][-1]["at"][0][0] if onto and last else None
    pending: list[dict] = []          # candidates, to be commented after the block
    # The hyphens the corpus could not account for, and the lines already set: a verdict
    # is commented after the block its line sits in, and at the foot where no block
    # claimed it.
    hyph_open = [v for v in hyphens if v["verdict"] == "open"]
    placed: set[int] = set()
    # The `once` forms this page has already spent its link on. **`rendered` must be
    # called in reading order**, footnotes last, or the link lands on a later occurrence.
    once: set[str] = set()

    def rendered(rows: list[tuple[int, str]], indent: str = "",
                 heads: list | None = None, heading: bool = False) -> str:
        """One block of lines, marked up whole. Records its candidates in `pending`.

        `heads` are the `<label>` spans the ToC join found at the front of this block.
        They go in with the rest, so a link or a Tier-1 handle inside a run-in head
        nests inside the label (`_emit`). `heading` where the whole block is one.
        """
        if not rows:
            return ""
        placed.update(ln for ln, _ in rows)
        texts = [t for _, t in rows]
        offsets, at = [], 0
        for t in texts:
            offsets.append(at)
            at += len(t) + 1                  # +1 for the joining newline
        full = "\n".join(texts)
        spans = _tier1_spans(rows, by_line, offsets, native, lang_of, text_rank,
                             mine)

        def ruled(h: dict):
            # A row is keyed by the alias's own extent (`core`), not by the names a
            # surname's link widened over.
            start = h.get("core", (h["start"],))[0]
            i = bisect.bisect_right(offsets, start) - 1
            line = by_index[rows[i][0]].get("line_id") or f"#{rows[i][0]}"
            form = h.get("said") or full[start:h["end"]]     # a name put right, by that
            for key in ((ref, line, rulings.nth_form(form, full[offsets[i]:start])),
                        (ref, line, rulings.occurrence_form(form))):
                if (o := page_occurrences.get(key)) is not None:
                    return key, o
            return None

        misprints = [(at + text.index(k[2]), at + text.index(k[2]) + len(k[2]), e, k)
                     for (ln, text), at in zip(rows, offsets, strict=True)
                     for k, e in page_errata.items()
                     if by_index[ln].get("line_id") == k[1] and text.count(k[2]) == 1]
        cuts: dict[tuple, tuple[int, int]] = {}
        def at_line(n: int) -> str:
            return by_index[rows[n][0]].get("line_id") or ""

        verdicts: dict = {}
        headings = [(0, len(full))] if heading else [(s, e) for s, e, *_ in heads or ()]
        spans, links, cands = _entity_spans(full, spans, ents, autos,
                                            sigla, store, pats, once, ruled, verdicts,
                                            misprints, headings, _half_spans(
                                                full,
                                                onto if at_line(-1) == foot_line else None,
                                                from_ if at_line(0) == head_line else None),
                                            cuts)
        for c in cands:
            i = bisect.bisect_right(offsets, c["start"]) - 1
            c["line"] = by_index[rows[i][0]].get("line_id") or f"#{rows[i][0]}"
            if consulted is not None and (why := _asks(c)):
                start = c.get("core", (c["start"],))[0]
                i = bisect.bisect_right(offsets, start) - 1
                consulted.names.append({
                    "ref": ref, "line": by_index[rows[i][0]].get("line_id") or "",
                    "form": rulings.occurrence_form(full[start:c["end"]]),
                    "entries": " ".join(c["ids"]), "why": why})
        rep["occurrences_ruled"] += sum(1 for v in verdicts.values() if v is None)
        if consulted is not None:
            consulted.occurrences |= {k for k, v in verdicts.items() if v is None}
            consulted.occurrences_refused.update(
                {k: v for k, v in verdicts.items() if v is not None})
        pending.extend(cands)
        # The margin's line number, at the head of the line it numbers.
        lbs = _line_marks([ln for ln, _ in rows], offsets, margins, mine, text_rank)
        def read(label: str) -> str:
            if consulted is not None:
                consulted.references.add((ref, label))
            return sh.references_here.get((ref, label), "")

        def references(text: str) -> list[tuple]:
            return _figref_spans(text, cited, pats, read)

        rest = (heads or []) + spans + links + references(full)
        # First in the list, so a correction over exactly a link contains it (`_emit`
        # keeps list order among spans of one extent).
        corrected: dict = {}
        fixes, done, refused = _errata_spans(
            rows, offsets, by_index, page_errata, rest, lang_of, references,
            lambda text, s, to: [] if any(a <= s < b for a, b in headings)
            else _names_in(text, s, to, ents, autos, once, ruled, corrected), cuts)
        rep["errata"] += len(done)
        rep["occurrences_ruled"] += len(corrected)
        if consulted is not None:
            consulted.occurrences |= set(corrected)
        if consulted is not None:
            consulted.errata.update(done)
            consulted.errata_refused.update(refused)
        # After the links: a phrase partly overlapping a link yields to it, and one holding
        # a link, a word or a correction holds it inside (`_emit`).
        rest += _phrase_spans(full, phrases_at, phrase_rows,
                              consulted.forms if consulted is not None else None,
                              _corrected(fixes, done, page_errata, cuts))
        segs, meta, set_, unset = _transpose_spans(ref, rows, offsets, by_index,
                                                   page_transpositions,
                                                   lbs + fixes + rest)
        rep["transpositions"] += len(set_)
        if consulted is not None:
            consulted.transpositions |= set_
            consulted.transpositions_refused.update(unset)
        # The `<seg>`s first, so everything on the line nests inside its segment.
        return _emit(full, segs + lbs + fixes + rest, indent) + meta

    def quoted(rows: list[tuple[int, str]], heads: list | None = None) -> str:
        """A quotation, its paragraphs parted; the caller writes the outer `<p>`."""
        parts = _quoted_paragraphs(rows, by_index)
        return "</p>\n        <p>".join(
            rendered(p, "        ", heads=None if n else heads) for n, p in enumerate(parts))

    body: list[str] = []
    # Every key present from the start: a row one key short would collapse the whole
    # sweep's table to the nested form. `skipped` must carry the same keys.
    rep = {"ref": ref, "folio": None, "folio_from": "",
           "paragraphs": 0, "quotes": 0, "notes": 0, "unresolved": 0,
           "handles": 0, "links": 0, "figrefs": 0, "candidates": 0,
           "outside_zones": 0, "unknown_labels": "",
           "figures": 0, "notes_anchored": 0, "noterefs": 0,
           "milestones": 0, "milestones_missing": 0, "commentary": 0,
           "hyphens_closed": 0, "hyphens_open": 0, "notes_ruled": 0, "langs_ruled": 0,
           "blocks_ruled": 0, "patches": 0, "patches_refused": 0, "errata": 0,
           "transpositions": 0, "occurrences_ruled": 0,
           "seam_before": "", "seam_after": ""}
    # Counted off the verdicts, since a closed hyphen leaves no mark in the file.
    for v in hyphens:
        if v["verdict"] in CLOSED_HYPHENS:
            rep["hyphens_closed"] += 1
        elif v["verdict"] == "open":
            rep["hyphens_open"] += 1

    def flush_candidates() -> None:
        """One comment per distinct unlinked alias, after the block it sits in."""
        seen = set()
        for h in pending:
            # By the page's spelling, which the comment quotes, and **per line**, since
            # an occurrence ruling is keyed by the line.
            key = (h["form"], " ".join(h["text"].split()),
                   h.get("straddles", False), tuple(h["ids"]), h.get("line"))
            if key in seen:
                continue
            seen.add(key)
            rep["candidates"] += 1
            # Each reason a hit is a candidate is a different question.
            if h["hyphenated"]:
                say = (f'{escape(h["ids"][0] if len(h["ids"]) == 1 else " or ".join(h["ids"]))}'
                       f', spelt with a hyphen the store does not have, and '
                       f'**not at a line end** — the compositor\'s measure does '
                       f'not account for it, which is why this is a question and '
                       f'a line-broken spelling is not. Either the page really '
                       f'sets the hyphen, and the store wants an alias with it, '
                       f'or the lines are out of reading order and the join '
                       f'never saw the break, which `harness zones edit` '
                       f'corrects')
            elif h.get("straddles"):
                say = (f'{escape(h["ids"][0] if len(h["ids"]) == 1 else " or ".join(h["ids"]))}'
                       f', but the form straddles a Tier-1 handle without '
                       f'matching it — no rule may say where the name ends. '
                       f'{_occurrence(h.get("line", ""))}')
            elif len(h["ids"]) > 1:
                say = (f'ambiguous — {escape(" or ".join(h["ids"]))}, and only '
                       f'this sentence says which. {_occurrence(h.get("line", ""))}')
            else:
                say = (f'{escape(h["ids"][0])}, but the store marks this form '
                       f'`auto: no` — it means other things elsewhere in the '
                       f'book. {_occurrence(h.get("line", ""))}')
            # Always the page's spelling, never the store's.
            shown = " ".join(h["text"].split())
            body.append(f'      <!-- entity candidate: {escape(shown)!r} '
                        f'— {say} -->')
        pending.clear()
        flush_hyphens(lambda v: v["line"] in placed)

    def flush_hyphens(take) -> None:
        """One comment per line-end hyphen the corpus could not account for.

        *Both* spellings attested and *neither* attested are different questions, said
        differently. A verdict of `kept` gets no comment: the corpus agrees with the
        hyphen the compositor set.
        """
        for v in [h for h in hyph_open if take(h)]:
            # Quoted without edge punctuation, which is how the counts were taken.
            v = v | {"token": v["token"].strip(EDGE_PUNCT),
                     "resolved": v["resolved"].strip(EDGE_PUNCT)}
            if v["joined"] and v["hyphenated"]:
                say = (f'the corpus sets both away from a line end — '
                       f'{v["hyphenated"]}× {escape(v["token"])!r} against '
                       f'{v["joined"]}× {escape(v["resolved"])!r} — so nothing '
                       f'mechanical decides this one. Rule the word close or '
                       f'keep in rulings/hyphen')
            else:
                say = (f'the corpus sets neither {escape(v["token"])!r} nor '
                       f'{escape(v["resolved"])!r} away from a line end, so no '
                       f'page witnesses the spelling. Rule the word close or '
                       f'keep in rulings/hyphen')
            body.append(f'      <!-- line-end hyphen, line {v["line"]}: '
                        f'{comment_safe(say)} -->')
        hyph_open[:] = [h for h in hyph_open if not take(h)]

    folio = (running or {}).get("folio")
    rep["folio"] = folio
    rep["folio_from"] = (running or {}).get("folio_from") or ""
    # A page keyed with no folio zone prints no folio, and that is not a question
    # (`1-359`). Only a folio zone whose text does not parse asks: `2S` for `28` is a
    # keying slip, and nothing here repairs one.
    unread = running is not None
    if folio is None:
        body.append('      <pb/>')
        body.append(_opens_comment(ref, root))
        if unread:
            body.append('      <!-- generator: no folio parsed from any of '
                        'RunningTitleZone, QuireMarksZone, NumberingZone, which '
                        'hold text on this page. A folio misread there is a '
                        'gt/ocr/ correction -->')
    else:
        body.append(f'      <pb n="{escape(str(folio))}"/>')
        body.append(_opens_comment(ref, root))

    # **The ToC is book-internal apparatus, so it binds** (CLAUDE.md, Firewall). Three
    # printed witnesses must agree: the ToC's folio for a heading, the folio this page
    # prints, and a block opening with that heading's title. The folio only says which
    # title to look for, which is what tells apart the titles the book prints twice
    # (`Names`, `Anui Fair`, `Taboos`); the heading printed on the page is the evidence.
    #
    # Never the ToC window's `starts_here` mark, which is keyed to a **predicted** folio.
    # A folio that is not arabic digits stops the join: the roman front matter is outside
    # the index, and a misread `2S` is not repaired.
    printed = int(folio) if (folio or "").isdigit() else None
    expected = toc_starts(load_toc(root), printed)
    # **Whose words a heading is set in.** A ToC the editor ratified may stand in
    # for the printed head, which is why a heading-only block is dropped below.
    # One whose titles are a model's reading may not (`toc_title_resp`): there the
    # keyed line stays, as `<label>`, and the reader sees the `#gt` glyphs.
    keep_heads = toc_title_resp(root) not in (None, "#ed")
    commentary = generate_rules(root)["commentary"]
    attribution = generate_rules(root)["attribution"]
    missing = {e["id"]: e for e in expected}
    joined: dict[str, dict] = {}        # a title-joined milestone line: its entry

    def milestones(rows: list[tuple[int, str]]) -> tuple[list[str], str, list]:
        """The milestones this block's printed heads open, and it consumes them.

        Returns the milestone lines, what the block has left after its heads, and
        a `<label>` span per head for `rendered` to mark it in place. An empty
        remainder means the block is a heading and nothing else.

        Lines are joined with the line break kept, because the break is one of the marks
        a head can be set off by (`1-096`). A head that fails to match becomes the
        "expected milestone" comment below; nothing here repairs one to match it.
        """
        text = "\n".join(t for _, t in rows)
        out, marks = [], []
        hits, rest = heads_on(text, [missing[i] for i in list(missing)])
        for e, _head, start, stop in hits:
            # The printed head, marked where it stands. No `@rend`: nothing here has
            # read the typeface, and how each level sets is the stylesheet's.
            marks.append((start, stop, "<label>", "</label>"))
            del missing[e["id"]]
            rep["milestones"] += 1
            # `validate` re-derives it on every run.
            out.append(f'      <milestone unit="{MILESTONE_UNITS[e["level"]]}" '
                       f'n="{escape(e["id"])}" resp="#mz"/>')
            joined[out[-1]] = e
        return out, rest, marks

    # The *other* witness, off the keyed label; `opens:` above is the ink's, and neither
    # is ever derived from the other. The last bucket is the lines inside no band.
    first = next((b["label"] for b, k in zip(bands, buckets[:-1], strict=True)
                  if k and b["label"] in PROSE), "")
    if first:
        body.append(f'      <!-- zone-opens: '
                    f'{"continued" if first == "MainZone-Continued" else "fresh"} '
                    f'(from the zone label; the opens: witness above is the '
                    f'raster\'s) -->')
    notes: list[str] = []
    unknown: set[str] = set()

    #: Lines of the paragraph currently open across one or more bands.
    para: list[tuple[int, str]] = []

    figs = _figures_with_geometry(ref, root, sh.readings)
    rep["figures"] = len(figs)
    fig_at = 0
    at_y = 0
    #: The foot of the paragraph being accumulated. `at_y` is the top of the
    #: band in hand, which is the next paragraph's start and not this one's end.
    para_y1 = 0

    def emit_figures(before: int | None, at: int | None = None) -> None:
        """Emit the figures whose boxes sit above `before`, or all of them.

        **Placed at a paragraph boundary and never inside one**: splitting the prose at a
        picture it wraps around would undo what `MainZone-Continued` records. Such a
        figure goes at the *top* of its paragraph (`at`, where the paragraph began),
        which is the nearer edge to where the page has it.

        The position is typographic and final; where the prose names the figure is a
        link (`figrefs`), often from another page.
        """
        nonlocal fig_at
        out: list[str] = []
        while fig_at < len(figs) and (before is None or figs[fig_at]["y"] < before):
            f = figs[fig_at]
            fig_at += 1
            n = f["n"]
            if not n and not f["unnumbered"]:
                # Answered in `rulings/figure_number`: a patch numbers a picture
                # its caption does not (`1-037`'s map), and `unnumbered` says the book
                # numbers it nowhere (`3-006`'s and `3-007`'s kinship charts).
                out.append(
                    '      <!-- figure with no number: no number parsed from this '
                    'caption in gt/fig/. Number it in rulings/figure_number (`ruling add`), '
                    'or mark it unnumbered there if the book numbers it nowhere -->')
            attr = f' n="{escape(n)}"' if n else ""
            if f["resp"] != GT_RANK:
                attr += f' resp="{f["resp"]}"'
            if f["caption"]:
                said = _caption(f, by_line, native, lang_of, phrase_rows, phrases_at,
                                page_errata, ref, consulted, patch_rulings, rep)
                rep["errata"] += said.count("<choice>")
                out.append(f'      <figure{attr}>\n'
                           f'        <figDesc>{said}</figDesc>\n'
                           f'      </figure>')
            else:
                # Artwork the book captions nowhere (`3-006`). An empty <figDesc> would
                # read as a caption lost.
                out.append(f'      <figure{attr}/>')
        if not out:
            return
        if at is None:
            body.extend(out)
        else:
            body[at:at] = out

    def close_paragraph() -> None:
        """Emit whatever prose bands have accumulated as one `<p>`.

        `MainZone-Continued` means "no paragraph opens here", so a run of `P, Continued,
        Continued` is one paragraph. It is rendered whole, so an alias straddling a band
        boundary is found.
        """
        if not para:
            return
        rep["paragraphs"] += 1
        # The remainder is ignored here: a prose band with a run-in head has prose
        # left after it by definition, and it is still a `<p>`.
        marks, _rest, heads = milestones(para)
        body.extend(marks)
        # Where a figure this paragraph ran past is spliced in: above the `<p>`, and
        # below the milestones, so it lands under the heading.
        top = len(body)
        opener = commentary and re.match(commentary["opener"], para[0][1])
        if opener:
            # A note of the book's own commentary, set as prose. The printed opener
            # (`21 (стр. 81).`) makes it a note, and `<label>` keeps it in place.
            rep["commentary"] += 1
            label = [(0, opener.end(), "<label>", "</label>")]
            # In an `<ab>`, because TEI's `<body>` needs a paragraph-level element and a
            # page can hold nothing but commentary (`1-062`). `translation.blocks`
            # reaches inside.
            body.append(f'      <ab type="commentary"><note type="commentary" '
                        f'n="{opener["n"]}" place="end">'
                        f'{rendered(para, heads=label)}</note></ab>')
        else:
            body.append(f'      <p>{rendered(para, heads=heads)}</p>')
        flush_candidates()
        para.clear()
        # Against the paragraph's own bottom, never `at_y`: after a page's last paragraph
        # that is still its own top, and a figure inside it (`1-157`'s fig. 36) would
        # fall to the foot of the page.
        emit_figures(para_y1, at=top)

    #: `{printed number: index in body}` of each block that is a number and nothing
    #: else (`17.`): a numbered text's opening line, where its title did not join.
    number_lines: dict[str, int] = {}
    numbers: dict[str, tuple] = {}      # the same line, by the band it is
    pairs = list(zip(bands, buckets[:-1], strict=True))
    absorbed: set[int] = set()

    def heading_run(i: int, rows: list[tuple[int, str]]) -> list[tuple[int, str]]:
        """This `MainZone-Other` band's rows, or a run of them that is one heading.

        A title set over two lines can arrive as two bands, neither of them the ToC's
        title alone (the *Materials*' `1-058`). Where this band does not resolve on its
        own, up to three `MainZone-Other` bands directly after it are added one at a
        time, and the run is taken only if the ToC's title accounts for **all** of it.
        """
        def whole(run: list[tuple[int, str]]) -> bool:
            hits, rest = heads_on("\n".join(t for _, t in run), list(missing.values()))
            return bool(hits) and not rest.strip()

        if not missing or whole(rows):
            return rows
        run = list(rows)
        for j in range(i + 1, min(i + 4, len(pairs))):
            nxt, more = pairs[j]
            if nxt["label"] != OTHER_ZONE or not more:
                break
            run += more
            if whole(run):
                absorbed.update(range(i + 1, j + 1))
                return run
        return rows

    #: Attribution lines waiting for the end of the translation they follow.
    held: list[str] = []
    #: The last body band's label, apparatus aside: an attribution moves only when
    #: it closes the untranscribed stream.
    last_label: str | None = None

    def flush_held() -> None:
        """Close the paragraph, then set any held attribution after it."""
        close_paragraph()
        body.extend(held)
        held.clear()

    #: Columns a human ruled deliberately not transcribed (`lines omit`), each set
    #: as a <gap> at the first band it stands in.
    from .corrections import untranscribed
    omitted = untranscribed(ref, root)

    for i, (band, bucket) in enumerate(pairs):
        if i in absorbed:
            continue
        label = band["label"]
        at_y = band["y0"]
        if not para:
            emit_figures(at_y)
        if label in APPARATUS_ZONES:
            # Its folio is in <pb> above. Must not close an open paragraph: a running
            # title can sit between two body bands of one.
            continue
        if due := [g for g in omitted if g["y0"] < band["y1"] and band["y0"] < g["y1"]]:
            # A column printed beside the keyed one, and not read (`1-203`'s Chukchi
            # oath beside its Russian). A continued paragraph stays open, so the gap
            # stands before it; any other band starts afresh.
            if label != "MainZone-Continued":
                flush_held()
            body.extend('      <gap reason="not transcribed" unit="column" '
                        'quantity="1"/>' for _ in due)
            omitted = [g for g in omitted if g not in due]
        rows = bucket
        after_discard, last_label = last_label in DISCARD_ZONES, label
        if label in DISCARD_ZONES:
            # Printed, and deliberately not transcribed (the 1900 *Materials*' Chukchi
            # stream): a <gap> says text stands there. It is no prose band, so
            # `zone-opens` answers for the stream below it.
            flush_held()
            body.append(f'      <gap reason="not transcribed" unit="line" '
                        f'quantity="{len(rows)}"/>')
            continue
        if (label == OTHER_ZONE and attribution and rows
                and re.match(attribution, rows[0][1])):
            close_paragraph()
            if after_discard:
                # The attribution of a parallel text. The book prints «Записано отъ …» at
                # the foot of the Chukchi stream, before the Russian it belongs to has
                # ended, so it is held and set after the Russian on this page
                # (`flush_held`); a run carries it on to where the text ends
                # (`web/edition._chapter_body`), finding it by `@rend`.
                held.append(f'      <p rend="attribution">{rendered(rows)}</p>')
            else:
                # Anywhere else it is already where its text ends (`1-395`), and
                # `in-place` keeps it there.
                flush_held()
                body.append(f'      <p rend="attribution in-place">{rendered(rows)}</p>')
            flush_candidates()
            continue
        if not rows:
            continue
        if label == NOTES_ZONE:
            notes += rows
            continue
        if label in PROSE:
            tag = PROSE[label]
            if tag == "quote":
                close_paragraph()
                rep["quotes"] += 1
                body.append(f'      <quote>\n        <p>{quoted(rows)}'
                            f'</p>\n      </quote>')
            else:
                # The keyed label, and nothing else, opens a paragraph.
                if label == "MainZone-P":
                    close_paragraph()
                para.extend(rows)
                # The last line's own foot: a band reaches lower, into what stands
                # close under it (`2-038`'s fig. 219).
                feet = [int(y) for i, _ in rows if i in base for y in base[i].split()[1::2]]
                para_y1 = max(feet, default=band["y1"])
            continue
        flush_held()            # a heading, a number line: the translation ended
        if label == OTHER_ZONE and commentary and re.match(
                commentary["heading"], "\n".join(t for _, t in rows).strip()):
            # The commentary's own heading (`Примѣчанія къ № 1.`), by the book's printed
            # pattern. A `<label>` in a `<p>` for `_ruled_block`'s reason.
            body.append(f'      <p><label type="notes">{rendered(rows, heading=True)}</label></p>')
            body.extend(_commentary_check(rows, folio, load_toc(root)))
            flush_candidates()
            continue
        if label == OTHER_ZONE:
            rows = heading_run(i, rows)
            marks, rest, heads = milestones(rows)
            if marks and not rest.strip() and not keep_heads:
                # The block prints the ToC's titles and nothing else, so it is a heading.
                # **The block goes, and only the milestone is left**: the title lives in
                # `edition/toc.json`, where `@n` points, and the renderer sets it. The
                # printed line stays in `gt/ocr/`.
                body.extend(marks)
                continue
            if marks and not rest.strip(NOTE_MARKERS + " \t\n"):
                # **A heading carrying a footnote marker keeps its words** (`3-146`:
                # `… WITH THE RUSSIANS.¹`): the marker is the only site `_mark_notes`
                # can anchor the note on. So does any heading block under `keep_heads`.
                body.extend(marks)
                body.append(f'      <p>{rendered(rows, heads=heads)}</p>')
                continue
            key, seen = block_anchor(ref, rows, by_index)
            ruled = block_rulings.get(key)
            if ruled is not None:
                # Answered in `rulings/band`. The band's two end lines are the
                # anchor, so a re-cut band finds nothing here and asks again.
                if consulted is not None:
                    consulted.blocks[key] = seen
                rep["blocks_ruled"] += 1
                body.extend(marks)
                # A heading ruling is itself the `<label>`, so a ToC run-in head
                # at its front is not wrapped a second time inside it.
                body.append(_ruled_block(ruled, quoted(rows, heads)
                    if ruled.kind in ("quote", "paraphrase") else rendered(
                        rows, heading=True) if ruled.kind in ("heading", "title")
                    else rendered(rows, heads=heads)))
                flush_candidates()
                continue
            if not marks and (m := _NUMBER_LINE.match(
                    "\n".join(t for _, t in rows))):
                # Where this page's number line stands, in case its title does
                # not join (`number_openers` below decides after the walk).
                number_lines.setdefault(m.group(1), len(body))
                numbers.setdefault(m.group(1), key)
            # Rendered once: `rendered` records the lines it sets and the
            # candidates it finds, so the splice and the fallback share it.
            inner = rendered(rows, heads=heads)
            if consulted is not None:
                consulted.bands[key] = (inner, seen)
            # The band's structure, from `tei/patches/`, with the generator's own text laid
            # into it. A refused splice leaves the band asking, with why.
            laid, refusal = _laid(key, seen, inner, patch_rulings, consulted, rep)
            if laid:
                body.extend(marks)
                body.append(laid)
                flush_candidates()
                continue
            rep["unresolved"] += 1
            if consulted is not None:
                consulted.asked.append({
                    "ref": ref, "first": key[1], "last": key[2], "seen": seen,
                    "lines": len(rows), "milestone": bool(marks),
                    "text": " / ".join(t for _, t in rows)})
            body.append('      <!-- unresolved zone (MainZone-Other): a heading, a '
                        'table, verse, or a caption — the store does not '
                        'distinguish them. A paragraph, quotation or heading is '
                        'a rulings/band row (`harness ruling open`); a table, '
                        'list, verse or dialogue a structure patch (`harness ruling '
                        'patch`). A milestone above it means the ToC recognized a '
                        'head at its front, and not that the whole block is one -->')
            if refusal:
                body.append(_refused_comment(refusal, key[1], ref))
            body.extend(marks)
            body.append(f'      <p>{inner}</p>')
        else:
            unknown.add(label)
            body.append(f'      <!-- unknown zone label {label!r}: the generator '
                        f'has no rule for it, so its lines are here as prose. '
                        f'Relabel the band in `harness zones edit`, or give the '
                        f'generator a rule for the label -->')
            body.append(f'      <p>{rendered(rows)}</p>')
        flush_candidates()

    flush_held()
    emit_figures(None)          # anything below the last band of prose

    # **A numbered text opens on its number, where its title did not join.** The 1900
    # *Materials* sets each text's number on a line of its own (`4.`), and the ToC prints
    # the number and its folio, so a block that is that number alone, on that folio, is
    # the text's opening. Inserted back to front, so no insertion moves an earlier index.
    #
    # **A title that joined below its own number line opens there too.** From No. 29 the
    # book sets `30.`, the Chukchi title and text, the attribution, and only then the
    # Russian title the ToC matched (1-185 to 1-198); a milestone at the title would leave
    # all of those to the text before. The slot it leaves is emptied, not deleted, so
    # every index keeps its meaning.
    # Either way the Contents say what the line is, and nobody is asked: the comment over it
    # is emptied.
    for n in {str(e.get("number") or "") for e in [*joined.values(), *missing.values()]
              } & {*number_lines}:
        if (body[number_lines[n]] or "").lstrip().startswith("<!-- unresolved zone"):
            body[number_lines[n]] = ""
            rep["unresolved"] -= 1
            if consulted is not None:
                consulted.asked[:] = [a for a in consulted.asked
                                      if (a["ref"], a["first"], a["last"]) != numbers[n]]
    moved = []
    for mline, e in joined.items():
        at = number_lines.get(str(e.get("number") or ""))
        if at is not None and mline in body and at < (j := body.index(mline)):
            body[j] = None
            moved.append((mline, at))
    for mline, at in sorted([*moved, *(
            (f'      <milestone unit="{MILESTONE_UNITS[e["level"]]}" '
             f'n="{escape(e["id"])}" type="number" resp="#mz"/>', number_lines[n])
            for e in missing.values() if (n := str(e.get("number") or "")) in number_lines)],
            key=lambda p: -p[1]):
        body.insert(at, mline)
    body[:] = [b for b in body if b]
    # `type="number"` records how a number-placed one was placed: the page's own
    # lines carry the title the ToC's did not match, so the view heads it with the
    # number alone (`tei_html.milestone_heading`).
    for e in [e for e in missing.values() if str(e.get("number") or "") in number_lines]:
        del missing[e["id"]]
        rep["milestones"] += 1

    # What the join expected and did not find, one comment each, at the foot. The head may
    # be broken across a line end, merged into the prose's zone, or over the page
    # boundary, or the ToC's folio may be off by one; only the page decides.
    for e in missing.values():
        rep["milestones_missing"] += 1
        # A head on a line no band covers is a finding about `gt/zones/`, and the comment
        # says so. It is not joined: a line in no zone has no place for a milestone.
        stray = any(printed_head(t, e) for _, t in buckets[-1])
        why = ("its line is on this page but inside no keyed zone, so it reached "
               "no block — `harness zones edit` is the fix, and this comment goes "
               "away on the next generate"
               if stray else
               "no block here begins with that title")
        body.append(
            f'      <!-- expected milestone for {escape(e["id"])} '
            f'({escape(e["title"])}) not found on this page: edition/toc.json opens '
            f'it at folio {printed}, which is the folio this page prints, and '
            f'{why}. If the head is printed here, it is answered upstream: '
            f'`harness zones edit` so it opens its own band, a gt/ocr/ correction '
            f'if its title is misread, or edition/toc.json if the folio is -->')
    if printed is None and unread:
        # Not the same finding as "the ToC opens nothing here". A page with no folio zone
        # at all is not this case: the ToC names headings by folio, so it opens none.
        body.append('      <!-- ToC join did not run: this page prints no arabic '
                    'folio, so nothing said which headings open on it. A folio '
                    'misread is a gt/ocr/ correction -->')

    if notes:
        # The zone is one band for the whole page; `_mark_notes` splits it.
        marked, refs, made = _mark_notes(
            body, notes, rendered, pats,
            paren=keying.rules(root).on("footnote_paren_opener"))
        rep["notes"] = len(made)
        rep["notes_anchored"] = marked
        rep["noterefs"] = refs
        line_ids = {r["index"]: r.get("line_id") for r in recs}
        runovers = sh.text.runovers
        for n, text, note_rows in made:
            head = note_rows[0][0] if note_rows else None
            if not n and (ref, line_ids.get(head)) in runovers:
                # Ruled foot-text running over from the previous page.
                rep["notes_ruled"] += 1
                if consulted is not None:
                    consulted.notes.add((ref, line_ids[head]))
            elif not n:
                opening = next((r["text"] for r in recs if r["index"] == head), "")
                # One that opens with a star has a mark, if none this module can place
                # (the *Materials*' `1-015`): it is no note running over.
                if consulted is not None and not opening.lstrip().startswith("*"):
                    consulted.unmarked.append(
                        {"ref": ref, "line": line_ids.get(head) or "",
                         "text": opening})
                body.append(
                    '      <!-- note (no marker): no marker at the head of this '
                    'note. Either the recognizer dropped it, which is a gt/ocr/ '
                    'correction, or this is foot-text running over from the '
                    'previous page — which the book does once or twice, and '
                    'which rulings/note_runover rules by its first line, '
                    f'{line_ids.get(head) or "#" + str(head)} -->')
            if note_rows:
                key, seen = block_anchor(ref, note_rows, by_index)
                if consulted is not None:
                    consulted.small[key] = (text, seen)
                laid, refusal = _laid(key, seen, text, patch_rulings, consulted, rep)
                if refusal:
                    body.append(_refused_comment(refusal, key[1], ref))
                text = f"\n{laid}\n      " if laid else text
            body.append(f'      <note{f' n="{n}"' if n else ""} '
                        f'place="bottom">{text}</note>')
        flush_candidates()

    if buckets[-1]:
        rep["outside_zones"] = len(buckets[-1])
        rows = buckets[-1]
        if rows:
            body.append(f'      <!-- {len(buckets[-1])} line(s) inside no zone. '
                        f'Usually artwork the segmenter raised a baseline on; '
                        f'occasionally a missing zone. `harness zones edit` '
                        f'places or discards them -->')
            body.append(f'      <p>{rendered(rows)}</p>')
            flush_candidates()

    # Whatever no block claimed.
    flush_hyphens(lambda _: True)

    rep["unknown_labels"] = ",".join(sorted(unknown))
    # Each gap's verdict lands on both sides of it: this page's first flow element, and
    # its last.
    before = after = ""
    if text_neighbour(ref, root, -1, sh.splits) is not None:
        before, basis = seam_verdict(ref, root, sh.text)
        if consulted is not None:
            consulted.gaps[ref] = (before, basis)
    if (nxt := text_neighbour(ref, root, 1, sh.splits)) is not None:
        after, _ = seam_verdict(nxt, root, sh.text)
    body = _commentary_tail(body, before, folio, load_toc(root),
                            lambda: _continued_note(ref, root, sh.text, splits=sh.splits))
    body = _mark_seams(body, before, after, ref, nxt or "")
    rep["seam_before"], rep["seam_after"] = before, after
    # Counted off the emitted markup, which a tally kept alongside can disagree with.
    doc_body = "\n".join(body)
    # An unruled form's handle is on the `<foreign>` itself; a ruled form has none.
    rep["handles"] = doc_body.count("<foreign index=")
    rep["langs_ruled"] = doc_body.count("<foreign xml:lang=")
    rep["links"] = doc_body.count('<rs ref=')
    rep["figrefs"] = doc_body.count("<ref type=")

    src = f"see corpus teiHeader; page {folio}" if folio is not None \
        else "see corpus teiHeader; folio not parsed"
    # The producer stamp is an element and not a comment, so XPath, the schema and `tei
    # validate` all reach it.
    from lxml import etree

    appinfo = etree.tostring(
        provenance.tei_appinfo(_producer(ref, root)), encoding="unicode",
    ).replace(f' xmlns="{TEI_NS}"', "")
    # **An unreviewed page says so on its body**, since only a Tier-1 span has a `@resp` of
    # its own; `validate` holds it to the store, in both directions. Unreviewed zones say
    # so on `<text>`: how the body is divided is their claim.
    zone_rank = zone_source(ref, root)[1]
    zone_resp = "" if zone_rank == GT_RANK else f' resp="{zone_rank}"'
    body_tag = "<body>" if text_rank == GT_RANK else f'<body resp="{text_rank}">'
    doc = (
        '<TEI xmlns="http://www.tei-c.org/ns/1.0">\n'
        '  <teiHeader>\n    <fileDesc>\n      <titleStmt>\n'
        '        <title>see corpus teiHeader</title>\n'
        '      </titleStmt>\n      <publicationStmt>\n'
        '        <p>see corpus teiHeader</p>\n'
        '      </publicationStmt>\n      <sourceDesc>\n'
        f'        <p>{escape(src)}</p>\n'
        '      </sourceDesc>\n    </fileDesc>\n'
        f'    <encodingDesc>\n      {appinfo}\n    </encodingDesc>\n'
        '  </teiHeader>\n'
        # The prose's language, from the manifest: a reader of the page, and the
        # view setting `lang`, should not have to know which book it came from.
        f'  <text xml:lang="{escape(layout.lang(root))}"{zone_resp}>\n    {body_tag}\n'
        + "\n".join(body)
        + '\n    </body>\n  </text>\n</TEI>\n')
    # A page that does not parse is never written.
    try:
        tree = etree.fromstring(doc.encode("utf-8"))
    except etree.XMLSyntaxError as e:
        raise ValueError(f"{ref}: the generated page is not well-formed XML ({e})") from e
    return _mint_ids(doc, tree, ref), rep


def _mint_ids(doc: str, tree, ref: str) -> str:
    """The page with each patch's `<seg>` ids made the page's own.

    A structure patch names its segs locally (`patch.splice` prefixes each with the
    patch's file, `mz_3-135_l11.w4`), because the page's id is a position among every
    `<seg>` on it (`ids`), the generator's own Tier-1 ones included. So it is minted on
    the finished tree and written back into the string, pointers with it; the
    patch-local names are unique, so replacing them touches nothing else.
    """
    from . import ids as idmod

    canon = idmod.canonical_map(tree, ref)
    moves = {el.get(XML_ID): canon[el] for el in tree.iter(f"{{{TEI_NS}}}seg")
             if el.get(XML_ID) and el.get(XML_ID) != canon[el]}
    for old, new in moves.items():
        doc = doc.replace(f'xml:id="{old}"', f'xml:id="{new}"')
        doc = re.sub(rf'#{re.escape(old)}(?=[\s"])', f"#{new}", doc)
    return doc


def generate(ref: str, root: Path = Path("."),
             shared: Stores | None = None, consulted=None) -> dict:
    """Build one page, and write it where the bytes moved. Reports `written`.

    Not gated on `--commit`, since the store is derived. Always rebuilt in memory and
    compared with the file, so a page cannot sit behind a ruling, an entity or a fix to
    the rules.
    """
    ref = norm_ref(ref)
    out = gen_path(ref, root)
    doc, rep = build(ref, root, shared, consulted=consulted)
    if out.exists() and out.read_text(encoding="utf-8") == doc:
        # Its text was saved again and says the same: the page has now been compared
        # with it, so it is dated as such, or `corpus state` asks for it forever. Only
        # then, because the site rebuilds on a page's date.
        if built(ref, root) == "stale":
            out.touch()
        return {**rep, "written": False, "why": "unchanged"}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return {**rep, "written": True, "why": ""}


def skipped(ref: str, why: str = "") -> dict:
    """A row for a page nothing was written for, carrying the **whole** key set.

    One record with different keys degrades `emit`'s entire table to the nested form, so
    this must match `build`'s `rep`.
    """
    return {"ref": norm_ref(ref), "folio": None, "folio_from": "",
            "paragraphs": 0, "quotes": 0, "notes": 0, "unresolved": 0,
            "handles": 0, "links": 0, "figrefs": 0, "candidates": 0,
            "outside_zones": 0, "unknown_labels": "",
            "figures": 0, "notes_anchored": 0, "noterefs": 0,
            "milestones": 0, "milestones_missing": 0, "commentary": 0,
            "hyphens_closed": 0, "hyphens_open": 0, "notes_ruled": 0, "langs_ruled": 0,
            "blocks_ruled": 0, "patches": 0, "patches_refused": 0, "errata": 0,
           "transpositions": 0, "occurrences_ruled": 0,
            "seam_before": "", "seam_after": "",
            "written": False, "why": why}
