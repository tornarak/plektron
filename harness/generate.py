"""A first-draft TEI page, built by rule from `gt/zones/` and `gt/ocr/`.

**The collation pass used to author structure a store already held.** A collator
read the raster and a plaintext draft and decided, by eye, where paragraphs began
— on pages whose `gt/zones/` records exactly that, keyed by a human, as
`MainZone-P` (a paragraph opens here) against `MainZone-Continued` (it does not).
Re-deriving an adjudicated fact is the shape this project exists to avoid: the
second derivation can disagree with the first, nothing downstream can tell which
is right, and the disagreement is invisible because both look like prose.

So the rules run first and the model reviews what they wrote. What changes is not
how much a reader does but *what kind* of thing it does — every judgement left
here needs a page in front of it, and none of them is a fact already written down.

**What this can honestly produce, and what it must not.** The store knows where
paragraphs begin, which lines are apparatus, which block is the footnote
apparatus, which is a quotation, and what folio the page prints. It does not know
a heading from a table from a caption — all three land in `MainZone-Other`, whose
`rank: null` says as much — nor what language a form is in, nor where a figure is
discussed. Every one of those leaves a comment naming itself, and the review
contract is the list of comments to clear.

**The line runs between what the printer marked and what a reader must decide**,
and the footnotes are where it moved. Splitting the apparatus at its superscripts
and anchoring each note at the same character in the body are *character
identity* — the compositor set both marks and the recognizer read both — so they
belong on this side of the line, and 241 of the corpus's 250 notes place that way.
The 9 that do not are the cases where the evidence is short: a marker that reads
nowhere in the prose, or reads in two places. Those stay at the foot saying which,
which is what a rule that will not guess looks like when it declines.

**Figures arrive placed, and the placement is final.** The box's position is real
evidence and puts the figure on the right part of the right page; the anchor the
edition wants — where the prose says "(Fig. 87, a)" — is a *link*, written by
`figrefs` at generation and resolved when the page is served. Those are two
different facts and both are now recorded, so the pass no longer asks a reader to
trade one for the other. Note that `context._figures_on_page` withholds geometry
from the *model* deliberately — placing a figure is not the collator's competence
— and this reads it anyway. Not an inconsistency: a rule cannot be talked into
anything by what it sees, so it may use what a model may not.

**The page it writes is the edition's, into `tei/`, and nobody edits it**
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"). It
once wrote a baseline into `mz/tei/` for a collator to copy and edit, and every
upstream change then left that copy behind; every judgement a page needs is a
store's now, joined here on every run.

**The paragraphs are the keyed zones, and this reads no raster at all.**
`zones.paragraph_starts` measures first-line indents off the scan and used to *cut*
a keyed band it read as holding two paragraphs — a measurement adding structure
over a human's assertion, in a file that recorded no difference between the two,
and `1-160` is what that was worth: one speck of dirt in the gutter, 20 paragraphs
the keying never had. Reporting them here instead of cutting failed the same test
one level up. **Every finding that check makes is answered by editing `gt/zones/`**,
so it is a gate on the zone store and lives there, with its rulings in
`gt/zones/_para_exempt.json`; leaving it here gave a ruling nowhere to live and
made the generated page depend on a derived, untracked raster, so a fresh clone
built *different TEI* from identical stores. What is left is the property that was
wanted: a pure function of the tracked stores.

**The seam witness is transcribed, never derived.** `<!-- opens: … -->` is the
first line's indent as `zones opens` measured it off the raster and wrote it to
`data/opens.json`; seeding it from the zone label instead would leave `tei seam`
comparing a value with itself — the one-witness collapse, in the one place the
project has already paid for it twice. The generator also writes
`<!-- zone-opens: … -->`, the *other* witness, off the keyed label. It used to
write no `opens:` at all and leave a collator to read the indent by eye on every
page; a measurement that agreed with the keying on every page that has a
witness took that over (`docs/decisions.md`).
"""
from __future__ import annotations

import bisect
import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from . import apparatus, citations, figrefs, keying, layout, provenance, rulings
from .context import _running_title, tier1_terms
from .detectors import (
    EDGE_PUNCT,
    CLOSED as CLOSED_HYPHENS,
    _fold,
    _lexicon,
    joined_words,
    midline_forms,
    resolve_break_hyphens,
)
from .entities import alias_index, auto_forms, load
from .langs import is_tier1
from .layout import hyphen_leads, stem_for
from .lines import page_lines
from .ns import TEI_NS, XML_ID
from .patch import Refused, splice
from .refs import APPARATUS_ZONES, DISCARD_ZONES, norm_ref
from .seam import PART_OF_BITS
from .state import (
    MILESTONE_UNITS,
    NOTE_MARKERS,
    heads_on,
    load_toc,
    printed_head,
    toc_starts,
    toc_title_resp,
)
from .zones import load_opens, read_zones
from .zones_config import generate_rules

#: Bumped when the emitted shape changes in a way that makes an older file a
#: different artifact rather than an older copy of the same one. It rides in the
#: page's `<appInfo>` producer record.
VERSION = 7

#: **The edition itself.** No page is authored (`docs/decisions.md`, "The TEI is
#: a join, and collation is not a pass"), so the generated page is the page, and
#: it lives where a reader's page lives. Derived and untracked: it is rebuilt on
#: every run, and `tei/corpus-header.xml` beside it is the one tracked file.
GENDIR = "tei"


@dataclass(frozen=True)
class Stores:
    """The stores `build` reads that are the same on every page of a run.

    **The loop's invariants, hoisted — not a cache.** `tei validate` states the
    distinction in full and this is the same act: a cache is a property of a
    server, and these processes read the stores once and exit. What makes it
    worth a type rather than five keyword arguments is that they are seven things
    with one lifetime, and a caller that hoisted four of them and forgot the
    fifth would get a correct answer at a cost it thought it had paid.

    Measured before it was written, because "obviously the loop reloads too
    much" is exactly the reasoning that produces a wrong optimisation: over 40
    pages of a full `tei generate`, `entities.load` was **68% of the run** — 30
    ms and 482 files, once per page, 19,280 `parse` calls in all — with
    `figures.readings` re-reading the caption store beside it. None of the seven
    can change during a sweep: `build` writes only `tei/`'s pages, which none of
    them reads.

    `build` still constructs its own when given none, so a single-page call is
    unchanged and no caller is obliged to know this exists.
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
    #: `figures.readings` — every ratified caption, keyed `<ref>|<zone-suffix>`.
    readings: dict
    #: `detectors.midline_forms` — the spelling ground truth sets away from a
    #: line end, which is what decides a compositor's hyphen. A corpus walk, so
    #: much the most expensive of the seven; `midline_forms` memoises on the root
    #: as well, so a caller that forgot this still pays it only once.
    midline: dict


def stores(root: Path = Path(".")) -> Stores:
    """Read the seven page-invariant stores once, for a caller sweeping pages."""
    from .detectors import midline_forms
    from .figures import readings

    store = load(root)
    ents = alias_index(store)
    return Stores(store=store, ents=ents, autos=auto_forms(ents),
                  cited=apparatus.authority_names(root),
                  sigla=apparatus.sigla(root), readings=readings(root),
                  midline=midline_forms(root))

#: Zone labels that become body prose, and what each becomes. A label absent from
#: here is not prose and is handled by name below; a label absent from *both* is a
#: vocabulary change the generator has not been told about, and it says so rather
#: than guessing which side it belongs on.
PROSE = {"MainZone-P": "p", "MainZone-Continued": "p", "MainZone-Quote": "quote"}
NOTES_ZONE = "MarginTextZone-Notes"
OTHER_ZONE = "MainZone-Other"


#: `@n` is the digit, not the raised glyph. Three reasons and they agree: the
#: collator contract has always specified an integer, `.noteref` raises and shrinks
#: whatever `@n` holds so a superscript character there is superscripted twice, and
#: the number is what a reader cites. Written out rather than reached through
#: `unicodedata.normalize("NFKC", …)`, which would do it — and which CLAUDE.md
#: forbids outright, because the same call destroys two inventory glyphs.
NOTE_N = {m: str(i) for i, m in enumerate(NOTE_MARKERS)}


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

    **The marker is the printer's, not a guess.** Every note in this book opens
    with its own superscript — 148 of the corpus's 152 note blocks demonstrably
    so — which makes the cut mechanical and auditable: the character is either at
    the head of the line or it is not.

    A block that opens without one becomes a note with **no `@n`** rather than
    being folded into the note after it, because a marker nobody read is a
    question and folding would answer it.

    **Four blocks used to arrive that way and the recognizer was not to blame.**
    `1-075`, `1-091`, `1-203` and `1-243` each end their last body line on a
    broken word — `…the Kolyma west-` — and `join_broken_words` took the first
    token of the next non-empty line, which was the footnote below. The body got
    `Kolyma west-¹` and the note lost the marker off its head, so this function
    was handed a markerless block and said so. Two texts corrupted by one join,
    and the comment it produced sent a reader to look for a recognizer error that
    was not there. The join now refuses to cross a zone.

    **A line head is not the only place the printer starts a note**, and reading
    it as one lost three of them silently. Where two notes are short the
    compositor sets them on one line — `2-018` prints `¹ Regarding deceased
    people … see Chapter XVII. ² See p. 42.`, and `2-038` runs three that way.
    The cut ran at line heads only, so the second and third notes' words stayed
    inside the first note's element and the notes themselves never existed.

    **What made it worth fixing over the other note faults is that nothing said
    so.** The body's `²` was left plain, because `_mark_notes` only anchors a
    marker a note was made for; the page then held notes 1 and 3, with no
    dangling reference and no comment. `validate` compares the marks against the
    notes and both sides were missing note 2 identically — a comparison whose two
    witnesses were one witness. A page that has lost a footnote read exactly like
    a page that never printed one.

    **The interior cut carries a second witness the head cut does not need.** A
    marker at a line head is unambiguous; a superscript mid-line can be a
    figure's locant (`Fig. 155, d²`) or a numeral in the note's own prose. So an
    interior marker opens a note only when it follows whitespace or a note's closing
    punctuation, is followed by whitespace, *and* its digit is exactly one more than
    the note currently open. The sequence is the printer's own, and it is what a
    locant can never satisfy: `d²` follows a letter, and a `²` that does not follow
    note 1 is not a note opening. `1-098` is why punctuation counts: its keyed line
    is `… II, p. 204.² Bogoras … p. 352.³ Ibid., p. 342.`, with no space to find.
    """
    out: list[tuple[str, list[tuple[int, str]]]] = []
    for idx, text in rows:
        head = text.lstrip()
        if head and head[0] in NOTE_MARKERS:
            out.append((head[0], []))
        elif paren and (m := _PAREN_OPENER.match(head)):
            # Kept as the raised marker it answers, so the prose's `¹` is found
            # by the same search a raised opener uses.
            out.append((NOTE_MARKERS[int(m.group(1))], []))
        elif not out:
            out.append(("", []))
        pos = 0
        while (cut := _run_on_note(text, pos, out[-1][0])) is not None:
            out[-1][1].append((idx, text[pos:cut].rstrip()))
            out.append((text[cut], []))
            pos = cut
        out[-1][1].append((idx, text[pos:]))
    return out


#: A note marker the printer set inside a line rather than at its head. After space
#: or a closing mark and before space, which is what a figure's locant never has.
_RUN_ON = re.compile(rf"(?<=[\s.,;:)”])([{NOTE_MARKERS}])(?=\s)")


def _run_on_note(text: str, pos: int, open_marker: str) -> int | None:
    """Where the next note starts inside this line, or None.

    `open_marker` is the note the line is currently in. Without one there is no
    sequence to be next in and nothing is cut — a markerless block is already a
    question, and answering it by finding a `²` in its text would be the guess
    this whole function refuses.
    """
    if not open_marker:
        return None
    want = int(NOTE_N[open_marker]) + 1
    if want >= len(NOTE_MARKERS):
        return None
    for m in _RUN_ON.finditer(text, pos):
        if m.group(1) == NOTE_MARKERS[want]:
            return m.start()
    return None


def _figures_with_geometry(ref: str, root: Path,
                           all_readings: dict | None = None) -> list[dict]:
    """The page's figures — number, caption, and where the box sits — top first.

    **`_figures_on_page` deliberately drops geometry and this deliberately keeps
    it**, and the two are not in tension. That function builds the *model's*
    payload, where geometry is withheld on purpose: placing a figure is not the
    collator's competence, and handing it coordinates invites it to place one by
    eye instead of finding the sentence that says "(Fig. 87, a)". This is a rule
    reading a store a human keyed, which is the other half of the same design —
    the generator may use what the model may not, because a rule cannot be
    persuaded by what it sees.

    Deduped on the caption exactly as `_figures_on_page` dedupes, so the two
    pictures sharing fig. 253's caption are one figure here too. The survivor is
    the topmost, `paired` having sorted by position already.

    **That fold is `figures.figure_boxes`' now, and this keeps only the three
    fields the emitter uses.** It was written out here as well, and two copies of
    one rule is the shape this project treats as a defect: nothing held them
    together, so a change to either would have been invisible until a page came
    out wrong. What stays here is the projection, because the geometry that
    function also returns is exactly what a *placement* rule may read and the
    model may not — the asymmetry above, unchanged.
    """
    from .figures import crop_keys, figure_boxes, unnumbered
    none = {k for u in unnumbered(root) if norm_ref(u.get("ref", "")) == ref
            for k in u.get("keys") or []}
    return [{"n": f["n"], "caption": f["caption"], "y": f["y"],
             "unnumbered": bool(none & set(crop_keys(f)))}
            for f in figure_boxes(ref, root, all_readings)]


def _mark_notes(body: list[str], rows: list[tuple[int, str]], rendered,
                paren: bool = False
                ) -> tuple[int, int, list[tuple[str, str, int | None]]]:
    """Mark each printed footnote marker in the prose, and render the notes.

    Returns `(marked, refs, notes)` — how many distinct notes were referenced at
    least once, how many references were marked in all, and the notes themselves
    as `(n attribute, rendered text, first line's index)` in printed order, for
    the caller to emit at the foot. The index is what a ruling on a markerless
    note is keyed by (`rulings.note_runovers`), through the line's ALTO `@ID`.

    **Nothing moves.** The note stays where the printer set it and the marker
    stays where the printer set *that*; what the rule adds is a `<ref>` over the
    marker, which is the same act as marking a cross-reference and carries the
    same `#mz`. This used to splice the `<note>` into the prose at its marker and
    delete the marker in the process, and three things followed from that one
    decision:

    - **A note could be referenced only once.** `1-147` and `1-226` print one
      note against two markers, and a spliced note has to pick one; the pass
      reported them as ambiguous — "which one anchors it is a reading" — when the
      reading is that both do.
    - **The body lost a character the ground-truth pass had adjudicated.** The
      superscript is inventory (`keying_spec.md` §2.10) and it was replaced by an
      element standing in for it, so the page's text and the page's markup said
      the same thing in two ways and only one of them was the print's.
    - **And downstream had to undo it.** `validate._figref_flat` put the marker
      back before re-scanning a block, character for character, so the string it
      read matched the string the rule had read. That reinsertion goes with this.

    A marker outside a figure's locant run is a reference, which is what §2.10
    settles corpus-wide; `_marker_sites` holds the exclusion. A note whose head
    carries no marker is emitted with no `@n` and a comment, as before — that is
    a question about the page and not about anchoring.
    """
    parts = _split_notes(rows, paren)
    notes: list[tuple[str, str, int | None]] = []
    edits: dict[int, list[tuple[int, int, str]]] = {}
    marked = refs = 0
    for marker, note_rows in parts:
        text = rendered(note_rows)
        # The marker comes off the *note's* head, where `@n` records it and the
        # renderer draws it from — it would otherwise be set twice at the foot.
        # It stays in the body, which is the one place the print puts it as part
        # of a sentence. Stripped from the rendered string rather than the row,
        # because the Tier-1 spans are offsets into the row's own text.
        if marker and text.startswith(marker):
            text = text[len(marker):].lstrip()
        elif marker and paren and (m := _PAREN_OPENER.match(text)) \
                and NOTE_MARKERS[int(m.group(1))] == marker:
            text = text[m.end():].lstrip()
        head = note_rows[0][0] if note_rows else None
        if not marker:
            notes.append(("", text, head))
            continue
        n = NOTE_N[marker]
        notes.append((n, text, head))
        sites = _marker_sites(body, marker)
        if sites:
            marked += 1
            refs += len(sites)
        for i, at in sites:
            edits.setdefault(i, []).append(
                (at - len(marker), at,
                 f'<ref type="note" n="{n}" resp="#mz">{marker}</ref>'))
    # Back to front within each block, so an earlier edit cannot move a later
    # one's offsets — the same discipline the splice needed, for the same reason.
    for i, per_block in edits.items():
        for start, end, element in sorted(per_block, reverse=True):
            body[i] = body[i][:start] + element + body[i][end:]
    # **Numbered notes are emitted in numeric order, not the order they were read
    # off the page.** The printer's own numbering is the witness to the sequence,
    # and it is exact where geometry is inference: `1-191` is scanned askew and
    # sets two notes side by side on one line, `2-049` sets two consecutive notes
    # 28 px apart, and on both the reading-order rules put a later note first — on
    # `2-049` by a 2 px difference in left edge. Nothing about a note's position
    # can be more reliable than the number the printer set on it.
    #
    # A note whose head carries no marker cannot be placed this way and is not
    # given a position it has not got: those keep their read order, after the
    # numbered ones, and each already carries the comment that asks about it.
    notes.sort(key=lambda t: int(t[0]) if t[0] else float("inf"))
    return marked, refs, notes


def _marker_sites(body: list[str], marker: str) -> list[tuple[int, int]]:
    """Where this marker occurs in the prose already emitted: `(block, offset)`,
    the offset being just past the character.

    Comments are skipped, and that is not tidiness — the generator's own comments
    quote page text, so a marker inside one would count as an anchor and the note
    would be spliced into a comment, where it is both invisible and unparseable.

    Figures are skipped for a different reason. A `<figDesc>` is caption text
    transcluded from `gt/fig/`, a store this file does not author; a note
    anchoring inside one would splice this page's apparatus into another store's
    text. **No caption in the corpus carries a superscript today**, so the guard
    catches nothing — it is here because the caption is hand-adjudicated and the
    failure would be silent, not because anything has gone wrong.
    """
    out = []
    for i, block in enumerate(body):
        head = block.lstrip()
        if head.startswith("<!--") or head.startswith("<figure"):
            continue
        skip = _locant_spans(block)
        at = block.find(marker)
        while at != -1:
            if not any(a <= at < b for a, b in skip):
                out.append((i, at + len(marker)))
            at = block.find(marker, at + 1)
    return out


#: A figure reference as this file has just written it. Matched on the emitted
#: markup rather than on the plain text because that is where `_marker_sites`
#: looks: the body strings already carry their `<ref>`s, and a plain-text offset
#: would have moved under every element inserted before it.
_FIG_REF = re.compile(r'<ref type="figure"[^>]*>\d+</ref>')


def _locant_spans(block: str) -> list[tuple[int, int]]:
    """Where this block's figure **sub-part locants** sit: `(start, end)` pairs.

    **A raised numeral after a figure number is not a footnote marker.**
    `1-285` prints `(Fig. 155, d², e¹)`, `(Fig. 155, d³)` and `(Fig. 155, a²,
    c²)`, and every one of those superscripts was counted as a reference to a
    note — four places reading `²` on a page setting one real marker, three
    reading `¹` where there is one, and the pass reported all three notes as
    ambiguous and anchored none of them.

    `keying_spec.md` §2.10 already excludes a locant, and bounds it textually:
    "a lone letter carries the superscript and a close-paren follows". That is
    true of `e¹` and false of `d²` in the same parenthesis, so the rule caught
    the last member of a run and missed every earlier one. Here the bound is
    structural — the run is whatever `figrefs.LOCANTS` consumes after a figure
    reference, which is the same pattern that decided where the reference ended —
    so a comma-separated list is no harder than a single letter.

    Nothing is guessed at. A superscript outside a locant run is a marker, which
    is what §2.10 settles corpus-wide, and this only says where the runs are.
    """
    spans = []
    for m in _FIG_REF.finditer(block):
        tail = figrefs.LOCANTS.match(block, m.end())
        if tail is not None and tail.end() > m.end():
            spans.append((m.end(), tail.end()))
    return spans


def gen_path(ref: str, root: Path = Path(".")) -> Path:
    return gen_dir(root) / f"{stem_for(ref, root)}.xml"


def _inputs(ref: str, root: Path) -> tuple[Path, Path]:
    ref = norm_ref(ref)
    return (root / "gt" / "ocr" / f"{stem_for(ref, root)}.xml",
            root / "gt" / "zones" / f"{stem_for(ref, root)}.xml")


def _digest(ref: str, root: Path) -> str:
    """A digest of the generator's inputs: both page stores, raising if either
    is gone, then this page's measured opening and the editor's rulings.

    **Coarse on purpose.** It marks when a page should be looked at again, not
    which answer on it moved: a ruling file changing marks every page, and that
    is the juncture `drifted` reports, not a verdict that any of them is wrong.
    The rulings joined it with the measured opening because a change to either
    changes a page as surely as an edit to `gt/ocr/` does, and an input the
    digest leaves out is a change `tei diff` would attribute to review.

    **What it names, by scope.** This page's own entry wherever a store is keyed
    by page — its line corrections, its figure boxes and captions, its
    opening, the figure-number entries naming it — so an edit to
    another page does not move this one. The book-wide tables whole: the ToC the
    headings join, the authorities the citation guard reads, the keying rules,
    the editor's rulings. **The entity store is left out on purpose** (the
    rulings proposal in `docs/open-questions.md`): a curation would mark every
    reviewed page at once. Freshness does not rest on this list — `generate`
    compares the built bytes — so what is out here costs `drifted` only.
    """
    from .corrections import lines_path
    from .figures import fig_dir, number_patches, unnumbered

    ref = norm_ref(ref)
    h = hashlib.sha256()
    for p in _inputs(ref, root):
        h.update(p.read_bytes())

    def part(name: str, data: bytes | None) -> None:
        h.update(f"\0{name}\0".encode())
        h.update(b"\0absent" if data is None else data)

    def file(p: Path) -> None:
        part(str(p.relative_to(root)) if p.is_relative_to(root) else p.name,
             p.read_bytes() if p.exists() else None)

    def page_json(name: str, value) -> None:
        part(name, json.dumps(value, sort_keys=True, ensure_ascii=False).encode())

    stem = stem_for(ref, root)
    page_json("opens", load_opens(root).get("pages", {}).get(ref))
    page_json("blocks", sorted([*k, *vars(v).values()]
                               for k, v in rulings.blocks(root).items() if k[0] == ref))
    # The gap before this page and the one after it: both write @part here.
    nxt = text_neighbour(ref, root, 1)
    seams = rulings.seams(root)
    page_json("seams", [seams.get(r) for r in (ref, nxt)])
    page_json("errata", sorted([*k, *vars(v).values()]
                               for k, v in rulings.errata(root).items() if k[0] == ref))
    page_json("transpositions", sorted([*k, *vars(v).values()]
                                       for k, v in rulings.transpositions(root).items()
                                       if k[0] == ref))
    for r, first, _last in sorted(rulings.patches(root)):
        if r == ref:
            file(rulings.patch_dir(root) / f"{first}.xml")
    page_json("figure_numbers",
              [e for e in number_patches(root) + unnumbered(root)
               if e.get("ref") and norm_ref(e["ref"]) == ref])
    file(lines_path(ref, root))
    from .corrections import untranscribed
    page_json("untranscribed", untranscribed(ref, root))
    file(fig_dir(root) / f"{stem}.xml")
    ws = layout.workspace_root(root)
    for p in (root / "edition" / "toc.json", root / "edition" / "authorities.json",
              root / keying.CONFIG, *([ws / keying.CONFIG] if ws else []),
              root / rulings.DIR / rulings.HYPHENS, root / rulings.DIR / rulings.NOTES,
              rulings.lang_dir(root) / rulings.LANG_FORMS,
              rulings.lang_dir(root) / rulings.LANG_OVERRIDES):
        file(p)
    return h.hexdigest()[:16]


def _opens_comment(ref: str, root: Path) -> str:
    """`<!-- opens: … -->`, the seam's ink witness, from `data/opens.json`.

    **Measured, not read, and not derived from the label.** `zones opens` takes
    the first prose line's indent off the raster and writes it down with the
    `gt/zones` digest it measured against; this transcribes it, so the generator
    stays a pure function of tracked files. Where the page was re-keyed since, or
    never measured, no witness is written, and `validate`'s refusal of a page
    without one is what asks for the re-measure — a stale witness would sit
    beside the label as a second opinion it no longer is.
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


def _zone_opens(ref: str, root: Path) -> str:
    """`continued` or `fresh` off the keyed label of the page's first prose band
    that sets a line, or `""` where it has none. The `zone-opens:` witness, for a
    page other than the one being built.

    **A page opening on an Other band ruled as flow has no label witness.** The
    convention for an element crossing a page (the editor, 2026-12-24): the same
    Other kind on both pages, and the seam ruled `continues` — the kind stated on
    each page, never inferred from the neighbour. A quotation, a paragraph, a
    table or verse at the head of a page may be that continuation, and the label
    of the prose band *below* it says nothing about the gap, so reading it there
    called 3-055's quotation `fresh` and nothing asked. The band is ruled when a
    `rulings/blocks.md` row or a patch starts on its first line; a heading or a
    title, or an Other band nothing rules yet, is passed over as before."""
    ocr, _ = _inputs(ref, root)
    recs = page_lines(ocr, root, ref=ref)
    bands = _bands(ref, root)
    buckets = _assign(recs, bands)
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
            # opened by the heading, and the label below answers as before.
            flow_starts = (
                {f for (r, f, _), v in rulings.blocks(root).items()
                 if r == ref and v.kind not in _OPENING_KINDS}
                | {f for (r, f, _) in rulings.patches(root) if r == ref})
            first = set_lines[0].get("line_id") or f"#{set_lines[0]['index']}"
            if first in flow_starts:
                return ""
        head = False
    return ""


def text_neighbour(ref: str, root: Path, step: int) -> str | None:
    """The nearest page before (`step=-1`) or after (`step=1`) `ref` in its part
    that the generator can build, stepping over leaves ruled not a text page — a
    paragraph runs past a plate. `None` where a text page without its inputs, or
    the part's edge, comes first: nothing joins across a page nobody has read."""
    from .refs import parse_ref
    from .zones import is_exempt
    part, idx = parse_ref(ref)
    while True:
        idx += step
        if idx < 1:
            return None
        nxt = f"{part}-{idx:03d}"
        # The exemption ruling first, and never `scans/`: the rasters are derived
        # and absent from a clone, and the page must build the same without them.
        if is_exempt(nxt, root):
            continue
        ocr, zones = _inputs(nxt, root)
        return nxt if ocr.exists() and zones.exists() else None


#: A `rulings/seams.md` ruling → the verdict the generator marks by.
SEAM_VERDICTS = {"continues": "continued", "resumes": "resumed", "fresh": "fresh"}
#: The verdicts under which an element runs across the gap.
RUNS_ON = ("continued", "resumed")


def seam_verdict(ref: str, root: Path,
                 ruled: dict | None = None) -> tuple[str, str]:
    """`(verdict, basis)` for the gap *before* `ref`: does a paragraph or quotation
    run across it? `verdict` is `continued`, `resumed`, `fresh`, or `""`
    (unsettled). `resumed` — an element runs across and its unit does not, a list
    going on at a new item — is a ruling's alone: no witness reads a container.

    **Two witnesses, and a ruling where they do not settle it.** The measured
    first-line indent (`data/opens.json`, `zones opens`) and the keyed zone label
    are independent — ink against a human's keying — and where both say the same
    the gap is that (`witnesses`). With no measurable indent (a page opening on a
    heading) the label alone may say `fresh`, which is what an unwritten seam
    means anyway (`label`); it may not alone say `continued`, which writes markup
    on two pages. Anything else is `unsettled` until `rulings/seams.md` rules it
    (`ruled`), and `tei gaps` lists it. `seam.OPENS_MEANS` reads the indent.
    """
    from .seam import OPENS_MEANS
    from .zones import zones_digest
    ruled = rulings.seams(root) if ruled is None else ruled
    if ref in ruled:
        return SEAM_VERDICTS[ruled[ref][0]], "ruled"
    rec = load_opens(root).get("pages", {}).get(ref)
    ink = (OPENS_MEANS.get(rec["opens"])
           if rec and rec.get("zones") == zones_digest(ref, root) else None)
    label = _zone_opens(ref, root)
    if ink and ink == label:
        return ink, "witnesses"
    if ink is None and label == "fresh":
        return "fresh", "label"
    return "", "unsettled"


#: The flow elements a seam marks, and what a page's edge may hold beside them.
#: A commentary note's `<ab>` is one: the note runs across a page as prose does.
_FLOW = re.compile(r"^\s*<(?:p|quote|ab|list|table)(?=[\s>])")


def _in_commentary(folio: str | None, toc: list[dict]) -> bool:
    """Is printed folio `folio` inside an item's commentary, by the Contents?

    **The book's own apparatus says where its notes are.** An item's entry prints
    the folio its notes begin on (`notes`), and they run until the next item
    begins: every page after the notes' first and up to that next item's first
    is commentary throughout, until the item's heading. The notes' own first page
    is not counted, since what runs onto it is the item's text."""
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


def _continued_note(ref: str, root: Path, back: int = 3) -> str | None:
    """The number of the commentary note running onto `ref`: the last opener the
    pages before it print, read off their `gt/ocr/` lines in reading order. It
    looks `back` text pages at most, for a note that fills a page of its own;
    `None` where none prints one, or the text has no commentary rule."""
    rule = generate_rules(root)["commentary"]
    if not rule:
        return None
    at = ref
    for _ in range(back):
        at = text_neighbour(at, root, -1)
        if at is None:
            return None
        recs = page_lines(_inputs(at, root)[0], root, ref=at)
        for r in reversed(recs):
            if m := re.match(rule["opener"], r.get("text") or ""):
                return m["n"]
    return None


def _commentary_tail(body: list[str], before: str, folio: str | None,
                     toc: list[dict], n: Callable[[], str | None]) -> list[str]:
    """The page's first block, where it is a commentary note's tail, set as one.

    **A note is recognised by its opener** (`21 (стр. 81).`), and the part of a
    note the page turn carried over has none, so it was set as a body `<p>` and
    could join nothing: `1-083`'s note 11 ends «э́јђыс̧ӄӓ» and `1-084` opened with
    `<p part="F">-рэ́мкын, …`. Where the page opens continued and the Contents put
    its folio inside a commentary (`_in_commentary`), the block that continues is
    a note's, and is set as the opener's notes are. Its number is the note's,
    printed with the opener on the page before (`_continued_note`); where no page
    prints one, the block stays a paragraph, since a note with no number is a
    question nobody can answer from this page."""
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
    Same kind on both sides is the convention (`rulings/blocks.md`); a link that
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
        version=str(VERSION), inputs={"digest": _digest(ref, root)})


class Unready(ValueError):
    """A page the generator will not guess at. Carries the verb that fixes it.

    `ValueError` for `entities.Malformed`'s reason. Note this is **not**
    `dispatch.Unready` — two classes of one name, so a caller who imports the
    wrong one and wraps the other catches nothing. Both are in the net now,
    which makes the collision cosmetic rather than load-bearing; it is still a
    trap worth knowing about.
    """


def _require(ref: str, root: Path) -> None:
    ocr, zones = _inputs(ref, root)
    if not ocr.exists():
        raise Unready(
            f"{ref}: no gt/ocr/ — generation reads adjudicated text only. "
            f"Restore the page first (/rebuild-groundtruth)")
    if not zones.exists():
        raise Unready(
            f"{ref}: no gt/zones/ — the paragraph boundaries are the human zone "
            f"labels, and a prediction is not one. Key the page in `harness zones edit`")


def _bands(ref: str, root: Path) -> list[dict]:
    """The page's zones as a human keyed them, uncut.

    **The paragraphs are the keyed zones and this module reads no raster.** They
    used to be cut further by `split_at_paragraphs`, which measures first-line
    indents off the scan — a good rule, 96.8% against this store, running in the
    one place it is not needed. `_require` refuses a page without `gt/zones/`, so
    the boundary the measurement exists to recover is never missing here: a human
    drew it, and the store's 561 abutting pairs are what that looks like. What the
    measurement added instead were boundaries the human did not key, on its own
    authority, into a file that records no difference between the two — one speck
    of dirt in `1-160`'s gutter was worth 20 of them.

    Reporting them here instead of cutting was the next wrong answer, and it failed
    the same test one level up. **Every finding the check makes is answered by
    editing `gt/zones/`** — the three real ones it found were fixed there, not in
    any TEI — so it is a gate on the zone store, `harness zones paragraphs` runs
    it, and `gt/zones/_para_exempt.json` records the rulings. Leaving it here left
    a ruling nowhere to live, so the same questions returned on every regeneration;
    and it made the generated page depend on a derived, untracked raster, so a
    fresh clone produced *different TEI* from identical stores.

    What is left is the property that was wanted all along: this module is a pure
    function of the tracked stores.
    """
    return read_zones(ref, root)


def _assign(recs: list[dict], bands: list[dict]) -> list[list[dict]]:
    """Bucket lines into bands by the top edge, plus a final bucket for the rest.

    Geometry rather than the ALTO's own `TAGREFS`, because the bands may have been
    cut since `ocr predict` wrote those blocks — a split band exists only in this
    call, so a line could not be carrying its label.

    **The line's vertical centre, not its top edge**, and the difference is a whole
    line every time. A paragraph cut is made at the top of the opening line's *ink*
    (`split_at_paragraphs`), while an ALTO `TextLine` polygon starts above its ink —
    it has to, or it would clip the ascenders. So the opening line's `vpos` sits a
    few pixels *above* the cut drawn for it and every paragraph took one line too
    many from the one below, which read as plausible prose and was off by one on all
    five of `1-021`'s paragraphs. The centre is inside the line's own ink by
    construction and nowhere near either edge, so it cannot land on the wrong side
    of a boundary drawn between lines.

    **`y` alone, and testing `x` too is a bug rather than a tightening.** These
    zones are a *vertical partition of a measured column* — fixed-width bands, by
    construction (`docs/segmentation.md`) — so the band's `x` range carries no
    membership information, and a line whose `hpos` sits a few pixels outside it is
    still that band's line. Requiring both dropped 15 of `1-021`'s lines into the
    outside-zone bucket on the first run: alternating lines of ordinary paragraphs,
    which read as an artwork problem and were an arithmetic one.

    The last bucket is lines inside no band, and they are **kept**. A line outside
    every zone is visible junk and a dropped line is invisible; that asymmetry is
    the same one `ocr predict` settles the same way.
    """
    buckets: list[list[dict]] = [[] for _ in bands] + [[]]
    for r in recs:
        mid = r["vpos"] + r.get("height", 0) // 2
        for i, b in enumerate(bands):
            if b["y0"] <= mid < b["y1"]:
                buckets[i].append(r)
                break
        else:
            buckets[-1].append(r)
    return buckets


def _tier1_spans(rows: list[tuple[int, str]], by_line: dict[int, list[dict]],
                 offsets: list[int], lang_of=None) -> list[tuple[int, int, str, str]]:
    """Ratified Tier-1 tokens, as spans over the block's joined text.

    The wrap is `<foreign index="N">Uweˊlen</foreign>` — **the ratified text in
    place**, carrying no `xml:lang`, because which language a form is in is a
    judgement and this is a rule. `tier1_terms` is a floor over inventory marks
    with no language awareness, so it catches an ordinary German surname carrying
    a combining diaeresis exactly as it catches a Chukchee form; `Döring` on
    `1-022` is the standing case. A generator that named a language would be
    inferring one from the shape of a word, which is the firewall's failure mode
    one category over from glyphs.

    So the wrap says only "a ratified token sits here", and the gate refuses a
    lang-less `<foreign>` — which turns every one into a question the reviewer has
    to answer: name the language, or unwrap it because it was never a foreign form.

    **The handle used to be empty**, and that was right when the collation pass
    authored the whole file from a plaintext draft: a model that never typed the
    glyphs could not corrupt them, and `tei expand` filled them in from `gt/ocr/`
    afterwards. That argument died when the generator started writing the file.
    A rule copies these characters exactly as it copies every other character on
    the page, so putting them in costs nothing in fidelity — while leaving them
    out cost the reviewer a lookup from `index="7"` to `tier1_terms[7]` *before it
    could judge the language*, which is a judgement about a word it cannot see.
    `1-032` is what that costs when `tei context` is unavailable: fourteen
    numbered blanks, and a collator that went to the raster to find out what they
    said.

    `@index` stays, and is what `tei expand` verifies the text against before
    stamping `#gt`. Located per line and then translated to block offsets, rather
    than searched for in the joined block: `tier1_terms` reports which line it
    found a token on, and a token occurring on two lines would otherwise resolve
    to the first both times.

    **A ruled language nests, one claim per element.** Where `lang_of` answers —
    an override, the language table, or an entity alias's language — the span is
    `<foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Uweˊlen</seg></foreign>`:
    the outer `@resp` is the language's rank and holds no text of its own, the
    inner `<seg>` holds the adjudicated glyphs at `#gt`, so neither rank is made
    to speak for the other. Only an unruled form keeps a handle (`index`), the
    question no store has answered yet. That is the shape `<rs resp="#mz">`
    already has over a `<foreign>`, and for the same reason. A form ruled not
    foreign (`none`) gets no wrap at all.
    """
    spans = []
    for (index, text), base in zip(rows, offsets, strict=True):
        pos = 0
        for t in by_line.get(index, []):
            i = text.find(t["text"], pos)
            if i < 0:
                # The token was found on this line by `tier1_terms` and is not in
                # the joined text — a broken word rejoined onto its neighbour.
                # Skipping is right: `detector_flags` still carries it, so the
                # reviewer is told to read the page rather than handed a handle
                # pointing at half a word.
                continue
            pos = i + len(t["text"])
            ruled = lang_of(t["text"], index) if lang_of else None
            if ruled is None:
                tags = (f'<foreign index="{t["index"]}">', "</foreign>")
            elif ruled[0] == rulings.NOT_FOREIGN:
                continue
            elif not is_tier1(ruled[0]):
                # German, Russian, Latin: no Tier-1 glyphs to stamp, so no inner
                # element and no handle — `tei expand` resolves only under a
                # Tier-1 language, and an `@index` left behind is not TEI.
                tags = (f'<foreign xml:lang="{ruled[0]}" resp="{ruled[1]}">',
                        "</foreign>")
            else:
                # **Expanded here, not by a later pass.** The text is
                # `tier1_terms`' — the adjudicated glyphs out of `gt/ocr/`, which
                # is all `tei expand` ever checked it against — so the glyphs
                # are `#gt` as written (`validate.ADOPTED`, spelled out: that
                # module imports this one), and `validate` re-derives the claim
                # from `gt/ocr/` on every run. No page is authored any more
                # (`docs/decisions.md`, "The TEI is a join"), so there is no
                # collated copy for an expand step to stamp.
                tags = (f'<foreign xml:lang="{ruled[0]}" resp="{ruled[1]}">'
                        '<seg resp="#gt">', "</seg></foreign>")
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
                  phrases: dict[str, tuple[str, str]], seen: set[str] | None = None
                  ) -> list[tuple[int, int, str, str]]:
    """A `forms.md` phrase row, wherever the block prints its words in order:
    `<phr resp>` round them, the words' own `<foreign>` spans nested inside, so
    the phrase's claim and each word's are separate elements. **No `xml:lang`**:
    the words carry their languages, and the phrase claims only that they are
    one unit, at its row's rank. `seen` collects the rows that matched."""
    if matcher is None:
        return []
    spans = []
    for m in matcher.finditer(full):
        form = " ".join(m.group().split())
        lang_status = phrases.get(form)
        if lang_status is None:
            continue
        if seen is not None:
            seen.add(form)
        spans.append((m.start(), m.end(),
                      f'<phr resp="{rulings.LANG_RANK[lang_status[1]]}">', "</phr>"))
    return spans


def block_anchor(ref: str, rows: list[tuple[int, str]], by_index: dict[int, dict]
                 ) -> tuple[tuple[str, str, str], str]:
    """A band's `rulings/blocks.md` key — `(ref, first line @ID, last line @ID)` —
    and its `rulings.band_seen`, over the lines the band sets.

    **One function for the generator and the worklist**, so the anchor a ruling
    is written against is the anchor it is looked up by. `rows` are the band's
    set lines (captions and empties already out); the text hashed is the line's
    own, before the hyphen join, since the join reads other pages."""
    recs = [by_index[i] for i, _ in rows]
    ids = [r.get("line_id") or f"#{r['index']}" for r in recs]
    seen = rulings.band_seen([(i, r.get("text") or "")
                              for i, r in zip(ids, recs, strict=True)])
    return (ref, ids[0], ids[-1]), seen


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
                   consulted: rulings.Consulted | None = None):
    """`(form, line index) → (lang, rank) | None`: override, then the language
    table, then an entity alias's language (`#mz`), else unjudged.

    An override is keyed by the line's ALTO `@ID`, which `gt/ocr/` never
    renumbers, so it outlives every edit but one to the line it judged.
    """
    from .entities import alias_langs
    page = stem_for(ref, root)
    line_id = {r["index"]: r.get("line_id") for r in recs}
    over = rulings.language_overrides(root)
    forms = rulings.languages(root)
    aliases = alias_langs(ents)

    def lang_of(form: str, index: int) -> tuple[str, str] | None:
        form = unicodedata.normalize("NFD", form)
        key = (page, line_id.get(index), form)
        hit = over.get(key) or forms.get(form)
        if consulted is not None:
            if key in over:
                consulted.overrides.add(key)
            if form in forms:
                consulted.forms.add(form)
        if hit is not None:
            return rulings.tei_lang(hit[0]), rulings.LANG_RANK[hit[1]]
        if form in aliases:
            return aliases[form], "#mz"
        return None
    return lang_of


def _cited_owner(h: dict, full: str, sigla: list[dict], store: dict) -> str | None:
    """The work an ambiguous name means where the page *cites* it, or None.

    **The printed citation form is the second witness the alias table has not
    got.** `Wrangell` is claimed by `person:wrangell` and `source:wrangell-1840`,
    so `auto_forms` withholds a link and the generator asks — correctly, since
    the name alone does not say which. A page locator attached to it does:
    `Wrangell, p. 338` is the book, `in conversation with Wrangell` is the man,
    and `citations.cited` refuses the second.

    **It chooses among the store's own claims and never adds one.** The work has
    to be an entity that already claims this form — every siglum in `Authorities
    Quoted` is claimed by its `source:` entry, so this costs nothing and keeps
    the alias table the gate on what a string may name. Two human-keyed tables
    have to agree before anything is written: the printed sigla, and the
    `authority:` on the entry.
    """
    key = citations.cited(h["form"], full[h["end"]:h["end"] + 80], sigla)
    if not key:
        return None
    work = citations.work_of(key, store)
    return work if work and work in h["ids"] else None


def _entity_spans(full: str, taken: list[tuple], ents: dict, autos: dict,
                  sigla: list[dict], store: dict, once: set[str],
                  ruled=None, verdicts: dict | None = None
                  ) -> tuple[list[tuple], list[tuple], list[dict]]:
    """Trigger hits over the block: the ones a rule may link, and the ones it may not.

    Returns `(tier1, links, candidates)` — the Tier-1 spans back, because a hit
    that coincides with one is expressed by rewriting that span rather than by
    adding a second one beside it.

    **Matched over the joined block, not per line**, because the printed line
    breaks fall inside the most reliable aliases — `1-021` sets "the Jesup North
    / Pacific Expedition" across two lines — and a matcher that stopped at a line
    end would miss exactly the multi-word forms that are unambiguous enough to
    link.

    **A hit that merely overlaps a Tier-1 handle is dropped; one that exactly
    coincides with it is wrapped.** The rule this used to state — that a rule
    linking a Tier-1 form "would be resolving an identity for a string whose
    glyphs it is forbidden even to name" — holds for *reaching inside* a handle
    and not for *enclosing* one:

        <name type="toponym" ref="place:uelen" resp="#mz"
          ><foreign index="7">Uweˊlen</foreign></name>

    Each `@resp` is a claim about its own element. The outer says which entity
    this string names, which is the alias table's judgement applied by rule;
    the inner says a ratified token sits here, and still carries no `xml:lang`,
    so the collator's question is untouched and `tei expand` still stamps `#gt`
    on the element that holds the glyphs. `validate`'s rule that `#mz` is
    confined to entity reference "and never carries a glyph" is honoured
    literally: the element carrying `#mz` has no text of its own.

    **An alias that wholly contains a handle encloses it**, on the same argument
    one further step. `water:kolyuchin-bay` carries `Kuluˊči Bay`, which reaches
    over the handle `Kuluˊči` and two ASCII characters more:

        <name type="hydronym" ref="water:kolyuchin-bay" resp="#mz"
          ><foreign index="2">Kuluˊči</foreign> Bay</name>

    Containment is decidable without an opinion — the handle's *both* ends are
    inside the alias — which is what a partial overlap is not, and it is the
    shape every double-duty toponym in this book takes: a bay, a cape or an
    island named off a village, in English, around the village's own form. The
    extra text is required to be ASCII, so the `#mz` element still carries no
    glyph a rule would be originating; the inner `<foreign>` is untouched and
    keeps its own rank.

    **A partial overlap is still refused, and now says so.** Nothing may pick
    where the form ends. It used to be dropped in silence, which cost the page
    the shorter alias's link too — `match` is non-overlapping, so the longer
    hit had already taken the span — leaving neither a link nor a question.

    **`once` spends its link on the page's first occurrence, and every later one
    goes bare *and silent*.** `once` is a set the caller owns for the length of
    the page — this function marks up one block at a time and the convention is
    per page, not per paragraph — and which hits it admits is
    `entities.rule_links`' decision rather than this function's, so that the
    placer here and the re-deriver in `validate` cannot drift apart. A spent hit
    is skipped whole: not linked, and not recorded as a candidate either, since
    a comment on the fourth `Chukchee` of a page is precisely the interruption
    `once` exists to remove. It is skipped before the straddle test too, so a
    later occurrence that also straddles a handle asks nothing — the question
    was already put where the link is.

    **A hit no rule may link asks `ruled` first** (`rulings.occurrences`, looked
    up by the line it starts on): `none` leaves it bare and silent, an entry links
    it at the ruling's rank. A form inside a longer native name takes `none` and
    nothing else. Its extent is the question no rule can answer, and a ruling
    naming an entry there is refused, the hit left asking. `verdicts` collects
    each ruling's key: `None` applied, else why not.
    """
    from .entities import link_owner, link_tags, match, rule_links

    by_bounds = {(s[0], s[1]): i for i, s in enumerate(taken)}
    tier1 = list(taken)
    links, candidates = [], []
    # A name widened over a native form's span (`entities.match`) falls back to the
    # surname: the handle is the form's, and a link may not take half of it.
    hits = [h if h.get("core", (h["start"],))[0] == h["start"]
            or not any(s[0] < h["core"][0] and h["start"] < s[1] for s in taken)
            else dict(h, start=h["core"][0], text=full[h["core"][0]:h["end"]])
            for h in match(full, ents)]
    # **A citation resolves a contested surname before the card does**, and is
    # left out of `rule_links` so it does not spend the card's one link: `Boas,
    # p. 569` is the book, and the bare `Boas` two lines on still gets the card.
    cited = {}
    for h in hits:
        if len(h["ids"]) > 1 and not h["hyphenated"]:
            work = _cited_owner(h, full, sigla, store)
            if work:
                cited[(h["start"], h["end"])] = work
    allowed = {(h["start"], h["end"]) for h in rule_links(
        [h for h in hits if (h["start"], h["end"]) not in cited], autos, once)}
    for h in hits:
        at = by_bounds.get((h["start"], h["end"]))
        owner = cited.get((h["start"], h["end"])) or link_owner(h, autos)
        if (owner is not None and (h["start"], h["end"]) not in cited
                and (h["scope"] == "first" or len(h["ids"]) > 1)
                and (h["start"], h["end"]) not in allowed):
            continue
        if owner is None and not h["hyphenated"]:
            owner = _cited_owner(h, full, sigla, store)
        resp, rule = "#mz", None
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
                # Asked here even where a rule owns the form: a straddle is the
                # one hit a rule's owner cannot link, so it is a candidate either way.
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


def _figref_spans(full: str, names: set[str]) -> list[tuple]:
    """The block's cross-references, marked where a rule may mark them.

    **This is the same class of act as an entity link and is recorded the same
    way.** A rule reads a printed string, applies a table a human keyed, and
    stamps `#mz` on what it wrote; `validate` re-derives every one of them from
    the page's own text on every run, so a mark whose text was edited afterwards
    fails rather than going stale. It used to happen in the renderer instead,
    where the collator could not see it and nothing checked it — the whole reason
    for moving it here.

    **Another author's plate is not marked at all.** Bogoras cites Nelson,
    Murdoch and Sauer by plate number in his footnotes, in the words he uses for
    his own, and `Sauer, Plate XIV` collides with this book's Plate XIV outright.
    Refusing is the safe direction and it belongs here rather than downstream: a
    mark the edition is bound to decline is a question put to the collator that
    the store had already answered.

    `before` is the block up to the reference, which is where the citing name
    stands — `Murdoch, Eskimo Bows, Plate X, Fig. 27` is one footnote, and the
    guard reads 160 characters back.
    """
    out = []
    for span in figrefs.scan(full):
        if figrefs.foreign_citation(full[:span["start"]], names):
            continue
        out.append((span["start"], span["end"],
                    f'<ref{figrefs.mark(span)} resp="#mz">', "</ref>"))
    return out


def _emit(full: str, spans: list, indent: str) -> str:
    """The block's text with its spans marked, printed line breaks preserved.

    **The printed line breaks are kept**, as the hand-collated pages keep them.
    They cost nothing — TEI collapses whitespace in prose — and they are what lets
    a reviewer read the file against the raster a line at a time, which is the
    comparison the whole pass is built on. A span that straddles one keeps it: the
    break is inside the element, where it belongs.

    **Containment nests; anything else is still first-one-wins.** A span wholly
    inside another is rendered inside it, because that is the one relation where
    both can hold at once — an entity reference around a Tier-1 handle. A partial
    overlap stays undecidable and the earlier span keeps the text.
    """
    def wrap(s: str) -> str:
        return escape(s).replace("\n", f"\n{indent}")

    # Outermost first where two spans start together, so the container is the one
    # that claims the text and the contained one renders inside it. A zero-width
    # span (`<lb n>`, a margin line number) goes before everything at its offset:
    # it covers no text, so it contains nothing, and set after a span opening at
    # the same place it would fall inside that span's range and be dropped.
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


def _errata_spans(rows: list[tuple[int, str]], offsets: list[int],
                  by_index: dict[int, dict], page_errata: dict, others: list
                  ) -> tuple[list, set, dict]:
    """The `<choice>` each `rulings/errata.md` row sets over its printed string:
    `(spans, applied keys, {key: why refused})`.

    **The print stays, in `<sic>`, and keeps every span the rule set inside it**
    — a link, a figure reference. The correction is the row's, at its rank.
    Refused where the string touches a Tier-1 form, which is never emended;
    where it stands twice on its line, which the row cannot tell apart; or
    where a span the rule set crosses its edge: `_emit` would then drop one of
    the two, and either loss is silent."""
    spans, applied, refused = [], set(), {}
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
            # **A Tier-1 form is never emended** (the corpus header): it is keyed
            # mark by mark off the page, and a correction beside it would be a
            # glyph identity the print does not carry. Any touch refuses the row.
            tier1 = [o for o in others if o[0] < end and o[1] > s
                     and o[2].startswith("<foreign")]
            if tier1:
                refused[key] = (f"{printed!r} touches the Tier-1 form "
                                f"{text[max(0, tier1[0][0] - at):tier1[0][1] - at]!r}"
                                ", which "
                                "is never emended")
                continue
            cross = [o for o in others if o[0] < end and o[1] > s and o[0] != o[1]
                     and not (s <= o[0] and o[1] <= end)
                     and not (o[0] <= s and end <= o[1])]
            if cross:
                refused[key] = (f"{printed!r} cuts across "
                                f"{cross[0][2].split()[0].lstrip('<')} markup "
                                "the rule set")
                continue
            applied.add(key)
            spans.append((s, end, "<choice><sic>",
                          f'</sic><corr resp="{e.rank}">{escape(e.corrected)}'
                          f"</corr></choice>"))
    return spans, applied, refused

def _transpose_spans(ref: str, rows: list[tuple[int, str]], offsets: list[int],
                     by_index: dict[int, dict], page_rulings: dict, others: list
                     ) -> tuple[list, str, set, dict]:
    """The `<seg>` round each line of a `rulings/transpositions.md` row, and the
    `<listTranspose>` that says the text reads the second first:
    `(spans, metadata, applied keys, {key: why refused})`.

    **The print's order stays**: the two lines are set where the page sets them,
    and the reading order is a statement beside them, TEI's `<transpose>` (an
    ordered list of pointers), at the row's rank. Refused where the two are not
    consecutive lines of this block, which is the only thing a swap of two lines
    can mean, or where a span the rule set crosses a line's edge, which a
    segment would cut."""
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

#: **A page comment names what answers it, never an edit.** Nobody edits a
#: generated page, so "link it" or "write @n" is an instruction nobody can
#: follow; each comment says which store or verb settles the question, and where
#: none exists yet, that it waits on one.
def _occurrence(line: str) -> str:
    """Where the answer to an entity candidate goes: a row keyed by its line."""
    return (f"What this occurrence means is a row of rulings/occurrences.md "
            f"against line {line}: the entry it names, or `none`")


def comment_safe(text: str) -> str:
    """`text` as an XML comment may hold it: no `--`, which XML forbids there.

    A comment that quotes the page can meet one — `1-379` breaks `Чело-` at a
    line end and opens the next line `-вѣкъ`, so the joined token reads
    `Чело--вѣкъ` — and one such comment made the whole page unparseable. A WORD
    JOINER (U+2060) goes between the two hyphens: invisible, so the quote still
    reads as printed, and not a hyphen, so the comment is legal.
    """
    while "--" in text:
        text = text.replace("--", "-⁠-")
    return text


def _commentary_check(rows: list[tuple[int, str]], folio: str | None,
                      toc: list[dict]) -> list[str]:
    """A comment where the commentary's heading and the ToC disagree on its folio.

    Two printed witnesses, nothing inferred: the heading names its item
    (`Примѣчанія къ № 7.`), and the Contents print the folio that item's notes
    begin on (`toc.json` `notes`). They agree, or the page says so. Silent where
    either is missing, since then there is nothing to compare.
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

    **Two witnesses, both the print's.** The 1900 *Materials* numbers the lines
    of its texts in fives, in the margin beside the line (`5 мѣщаютъ…`), and the
    text layer read the number into the line. A number alone could be prose (`10
    сына принесла`, a count of sons, would be fluent nonsense to lift out), so it
    is taken only where the line's box also **overhangs the column** by the
    book's measured `text_rule.number_pad` on the side the number stands: 60–104
    px on the left, ~120 on the right, against ~15 px of ordinary wander. The
    column is `zones_rule.row_column`'s, the median left edge of the page's full
    lines, measured here and never copied.

    **The overhang is the witness, not the count.** The numbers mostly run in
    fives, but not only: 1-152 sets `12`, 1-082 `128`, 1-136 `18` and 1-184 `7`
    beside a text's last lines, each 100 px out in the margin like the fives. Over
    the *Materials* the overhang lifts those four and nothing else the fives did not
    (2026-12-25).

    **A number keyed as a line of its own**, outside the column the same way,
    numbers the text line its box overlaps most, and leaves the prose: 1-177's `15`,
    which the print sets raised between two lines. Where no line overlaps it, or
    that line has a number already, it stays where it is.

    Only a text whose zones were derived by that rule carries `text_rule`, so a
    book without one — *The Chukchee* — gets nothing from this.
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
    lone = []
    for r in body:
        text = r.get("text") or ""
        toks = text.split()
        left, right = int(r["hpos"]), int(r["hpos"]) + int(r["width"])
        if len(toks) == 1 and toks[0].isdigit() and (right <= x0 or left >= x0 + measure):
            lone.append(r)      # wholly outside the column
        elif len(toks) < 2:
            continue
        elif toks[0].isdigit() and left <= x0 - pad:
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
                store: dict | None = None,
                consulted: rulings.Consulted | None = None
                ) -> tuple[list[tuple[dict | None, list[tuple[int, str]]]],
                           list[dict]]:
    """The page's text in the blocks the rules read it as, and its hyphen verdicts.

    One entry per band, in order, each `(band, [(line index, joined text), …])`;
    the last entry's band is None and holds the lines inside no zone. Captions
    and empty lines are dropped, and each line's text is the *joined* one, so a
    word broken across two lines is whole on the first of them.

    **This is the only arm that closes the compositor's hyphen**, and it is the
    only one that should: it is the arm that produces prose. The flag arms and
    the handle arm read `join_broken_words` and keep the cut, because for them it
    is the evidence — `lexicon_miss` answers `Chuk-chee` by *testing* the
    concatenation rather than writing it. Here the text is what a reader meets,
    and `Chuk-chee` in the middle of a sentence is a defect of the setting that
    the corpus itself can account for. `detectors.resolve_break_hyphens` has the
    rule; the verdicts come back so `build` can ask about the 13% it cannot
    settle, and each carries `line`.

    **A block is the unit an alias is matched over**, which is why this is one
    function and not two. The generator marks up a block at a time, so an alias
    straddling a printed line break inside one — "the Jesup North / Pacific
    Expedition" on `1-021` — is found and linked; `tei context` reports the same
    hits to the reviewer, and if it derived its own text differently the table
    and the file would disagree about which questions are still open. They would
    disagree quietly, and in the direction that makes the file look finished.
    """
    ocr, _ = _inputs(ref, root)
    recs = page_lines(ocr, root, ref=ref)
    # Out of the text before the join, or `по-` at one line end takes the next
    # line's margin `5` as the rest of its word (`1-058`).
    margins = margin_numbers(recs, root, ref)
    recs = [r | {"text": margins[r["index"]][1]} if r["index"] in margins else r
            for r in recs]
    joins = rulings.hyphen_joins(root)
    joined, cuts = joined_words(recs, lead=hyphen_leads(root), joins=joins)
    if consulted is not None and joins:
        # A `join` ruling applied where the joined line holds its word more
        # often than the printed line does: 1-370 sets it whole on that line too.
        for r, t in zip(recs, joined, strict=True):
            had = Counter(_fold(w) for w in (r.get("text") or "").split())
            now = Counter(_fold(w) for w in t.split())
            consulted.hyphens.update(k for k in joins if now[k] > had[k])
    idx = (shared.midline if shared is not None else midline_forms(root))
    words = _lexicon(root, shared.store if shared is not None else store)
    verdicts: list[dict] = []
    text_of = {}
    rules = keying.rules(root)
    ruled = rulings.hyphens(root)
    for r, t, c in zip(recs, joined, cuts, strict=True):
        t, vs = resolve_break_hyphens(t, c, ref, idx, words, rules=rules, ruled=ruled)
        text_of[r["index"]] = t
        verdicts.extend(v | {"line": r["index"]} for v in vs)
        if consulted is not None:
            # Before the caption filter below: a ruling a caption line reached
            # applied, though this page's prose does not set that line.
            consulted.hyphens.update(_fold(v["token"]) for v in vs
                                     if v["verdict"].startswith("ruled-"))
    bands = _bands(ref, root)
    buckets = _assign(recs, bands)

    def rows_of(bucket: list[dict], empties: bool = False) -> list[tuple[int, str]]:
        out = []
        for r in bucket:
            if r.get("in_figdesc"):
                continue          # the project holds a human reading in gt/fig/
            text = text_of.get(r["index"], r.get("text") or "")
            if not text.strip() and not empties:
                continue
            out.append((r["index"], text))
        return out

    # A DiscardZone's lines are empty by design and are what its <gap> counts.
    out: list[tuple[dict | None, list[tuple[int, str]]]] = [
        (b, rows_of(k, b["label"] in DISCARD_ZONES))
        for b, k in zip(bands, buckets[:-1], strict=True)]
    out.append((None, rows_of(buckets[-1])))
    # **A verdict about a line this page does not set is not a question.** The
    # caption lines go out with `in_figdesc` — the project holds a human reading
    # of those in `gt/fig/` and the figure track asks its own hyphen question
    # there (`read-captions` has the 31 of them) — so a comment here would send a
    # reader to look for a word the file does not contain.
    kept = {ln for _, rows in out for ln, _ in rows}
    return out, [v for v in verdicts if v["line"] in kept]


def build(ref: str, root: Path = Path("."),
          shared: Stores | None = None,
          consulted: rulings.Consulted | None = None) -> tuple[str, dict]:
    """The page's generated TEI, and a report of what the rules could and could not do.

    `shared` is a `Stores` a caller sweeping pages built once; without one this
    reads all seven itself, so a single-page call is exactly what it was.
    `consulted`, where given, collects every ruling key the rules reached —
    `rulings.dead`'s witness of which rulings still apply.
    """
    ref = norm_ref(ref)
    _require(ref, root)
    ocr, _ = _inputs(ref, root)

    # Hoisted above `page_blocks` rather than beside its five siblings below,
    # because the join now reads one of them: the seventh store decides which of
    # this page's line-end hyphens the corpus can account for.
    sh = shared if shared is not None else stores(root)

    recs = page_lines(ocr, root, ref=ref)
    running = _running_title(recs, ref, root)
    margins = margin_numbers(recs, root, ref)
    blocks, hyphens = page_blocks(ref, root, sh, consulted=consulted)
    bands = [b for b, _ in blocks[:-1]]
    buckets = [rows for _, rows in blocks]

    by_line: dict[int, list[dict]] = {}
    # `keys=False`: the generator buckets by `line` and writes `index`; the
    # `key` column is the collator prompt's and costs a corpus walk to build.
    for t in tier1_terms(ref, root, keys=False):
        by_line.setdefault(t["line"], []).append(t)

    # The printed resolution table among them: `(name, volume, short title)` →
    # work, which is what the List of Authorities Quoted *is*, beside the names
    # the figure guard reads out of the same store. All seven were loaded here per
    # page until a sweep's profile put `entities.load` alone at 68% of the run.
    store, ents, autos = sh.store, sh.ents, sh.autos
    cited, sigla = sh.cited, sh.sigla
    lang_of = _lang_resolver(ref, root, recs, ents, consulted)
    phrase_rows = rulings.phrases(root)
    phrases_at = phrase_matcher(phrase_rows)
    by_index = {r["index"]: r for r in recs}
    block_rulings = rulings.blocks(root)
    patch_rulings = rulings.patches(root)
    page_errata = {k: v for k, v in rulings.errata(root).items() if k[0] == ref}
    page_transpositions = {k: v for k, v in rulings.transpositions(root).items()
                           if k[0] == ref}
    page_occurrences = {k: v for k, v in rulings.occurrences(root).items()
                        if k[0] == ref}
    pending: list[dict] = []          # candidates, to be commented after the block
    # **The hyphens the corpus could not account for, and the lines already set.**
    # A verdict is commented after the block its line sits in, which is where a
    # reader will be looking; `rendered` is the only thing that knows a line has
    # been placed, so it records that and `flush_candidates` spends it. Whatever
    # no block claimed goes at the foot rather than being dropped — a question
    # nobody is shown is the same as no question.
    hyph_open = [v for v in hyphens if v["verdict"] == "open"]
    placed: set[int] = set()
    # **Which `once` forms this page has already spent its link on.** Page-scoped
    # because the convention is, and mutable across `rendered` calls because a
    # block is not the unit. That makes placement order-dependent, which is safe
    # only because `rendered` is called in reading order: the band loop walks the
    # page top to bottom, and the footnotes go through `_mark_notes` afterwards,
    # which is where the print puts them too.
    once: set[str] = set()

    def rendered(rows: list[tuple[int, str]], indent: str = "",
                 heads: list | None = None) -> str:
        """One block of lines, marked up whole. Records its candidates in `pending`.

        `heads` are the `<label>` spans the ToC join found at the front of this
        block. They go in with the rest rather than being wrapped around the
        finished string, so `_emit`'s containment rule holds: an entity link or a
        Tier-1 handle inside a run-in head renders inside the label instead of
        overlapping it and losing to first-one-wins.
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
        spans = _tier1_spans(rows, by_line, offsets, lang_of)

        def ruled(h: dict):
            # The line the hit starts on, by the block's own offsets — the alias's
            # own extent (`core`), which a row is keyed by, and not the names a
            # surname's link widened over.
            start = h.get("core", (h["start"],))[0]
            i = bisect.bisect_right(offsets, start) - 1
            line = by_index[rows[i][0]].get("line_id") or f"#{rows[i][0]}"
            key = (ref, line, rulings.occurrence_form(full[start:h["end"]]))
            o = page_occurrences.get(key)
            return (key, o) if o is not None else None

        verdicts: dict = {}
        spans, links, cands = _entity_spans(full, spans, ents, autos,
                                            sigla, store, once, ruled, verdicts)
        for c in cands:
            i = bisect.bisect_right(offsets, c["start"]) - 1
            c["line"] = by_index[rows[i][0]].get("line_id") or f"#{rows[i][0]}"
        rep["occurrences_ruled"] += sum(1 for v in verdicts.values() if v is None)
        if consulted is not None:
            consulted.occurrences |= {k for k, v in verdicts.items() if v is None}
            consulted.occurrences_refused.update(
                {k: v for k, v in verdicts.items() if v is not None})
        pending.extend(cands)
        # The margin's line number, at the head of the line it numbers.
        lbs = [(at, at, f'<lb n="{margins[ln][0]}"/>')
               for (ln, _), at in zip(rows, offsets, strict=True) if ln in margins]
        # After the links: a phrase partly overlapping a link yields to it,
        # and one holding a link or a word holds it inside (`_emit`).
        phr = _phrase_spans(full, phrases_at, phrase_rows,
                            consulted.forms if consulted is not None else None)
        rest = (heads or []) + spans + links + phr + _figref_spans(full, cited)
        # First in the list, so a correction over exactly a Tier-1 form or a
        # link contains it rather than sitting inside it (`_emit` keeps list
        # order among spans of one extent).
        fixes, done, refused = _errata_spans(rows, offsets, by_index,
                                             page_errata, rest)
        rep["errata"] += len(done)
        if consulted is not None:
            consulted.errata |= done
            consulted.errata_refused.update(refused)
        segs, meta, set_, unset = _transpose_spans(ref, rows, offsets, by_index,
                                                   page_transpositions,
                                                   lbs + fixes + rest)
        rep["transpositions"] += len(set_)
        if consulted is not None:
            consulted.transpositions |= set_
            consulted.transpositions_refused.update(unset)
        # The `<seg>`s first: a line is the widest thing on it, so everything the
        # rule set on the line nests inside its segment.
        return _emit(full, segs + lbs + fixes + rest, indent) + meta

    body: list[str] = []
    # Every key present from the start, `figures` and `notes_anchored` included:
    # they are filled conditionally below, and a page with no notes would
    # otherwise return a row one key short — which collapses the whole sweep's
    # table to the nested form (`skipped`, same argument).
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
    # Counted off the verdicts and not off the comments below, because the two
    # answer different questions and only one of them is about this page: a
    # closed hyphen leaves no mark in the file at all, which is the point of
    # closing it, and a page reporting `0/0` has to be readable as "no word broke
    # here" rather than as "the rule did not run".
    for v in hyphens:
        if v["verdict"] in CLOSED_HYPHENS:
            rep["hyphens_closed"] += 1
        elif v["verdict"] == "open":
            rep["hyphens_open"] += 1

    def flush_candidates() -> None:
        """One comment per distinct unlinked alias, after the block it sits in.

        Every one is a question, in the same shape as every other question the
        generator leaves: the rules found something they are not allowed to
        resolve, and say so where a reader will meet it. Ambiguity is the usual
        reason — "Chukchee" is the people, the language and half a place-name —
        and the entry that is right is the one the sentence decides.
        """
        seen = set()
        for h in pending:
            # Keyed on the page's spelling itself, not on the flag that used to
            # stand in for it: a break-hyphenated hit is now ordinary, so two
            # spellings of one ambiguous form reach the same branch and the flag
            # no longer tells them apart. The comment quotes what the page sets,
            # so a reader searching for it has to find it. **Per line**, since an
            # occurrence ruling is keyed by the line: two on one line are one
            # row, two lines apart are two, and each comment names its own.
            key = (h["form"], " ".join(h["text"].split()),
                   h.get("straddles", False), tuple(h["ids"]), h.get("line"))
            if key in seen:
                continue
            seen.add(key)
            rep["candidates"] += 1
            # The two reasons a hit is a candidate are different questions, so
            # they are different sentences. Ambiguous: several entities claim the
            # form and only the sentence decides. Uncontested but not automatic:
            # one entity claims it, and its author declared the form unsafe out
            # of context — the book uses it for other things too.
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
            elif h["auto"] and h["status"] != "ratified":
                # `auto_forms` withholds a link for three reasons and the reader
                # can act on only one of them at a time. Saying `auto: no` when
                # the author wrote `auto: yes` sends them to edit a field that
                # is already right.
                say = (f'{escape(h["ids"][0])}, whose entry is still '
                       f'`{escape(h["status"])}` — a rule may not link an '
                       f'unaudited entry. `harness entity ratify '
                       f'{escape(h["ids"][0])}` links it here and everywhere '
                       f'else')
            else:
                say = (f'{escape(h["ids"][0])}, but the store marks this form '
                       f'`auto: no` — it means other things elsewhere in the '
                       f'book. {_occurrence(h.get("line", ""))}')
            # Always the page's spelling. It equals the store's form wherever the
            # two do not differ, so the conditional only ever chose the store's
            # word for the one case that now reaches other branches too.
            shown = " ".join(h["text"].split())
            body.append(f'      <!-- entity candidate: {escape(shown)!r} '
                        f'— {say} -->')
        pending.clear()
        flush_hyphens(lambda v: v["line"] in placed)

    def flush_hyphens(take) -> None:
        """One comment per line-end hyphen the corpus could not account for.

        The two silences are different and are said differently. *Both* spellings
        attested is a page the reader has to settle — `spring-time` 6 mid-line
        against `springtime` 6, and no arithmetic breaks that tie. *Neither*
        attested is a form the book sets once, here, and the counts are the
        honest report of why the rule declined rather than a hedge.

        Both name their counts, because the alternative is a comment that says
        "ambiguous" and leaves the reader to redo the measurement to find out how
        ambiguous. A verdict of `kept` gets no comment: the rule wrote nothing,
        the hyphen the reader meets is the one the compositor set, and the corpus
        agrees with it.
        """
        for v in [h for h in hyph_open if take(h)]:
            # The edge punctuation the token was cut with is stripped for the
            # quote, because it is not part of the question and a comment reading
            # `'“nose-plumage]).'` asks the reader to find the word inside it.
            # The *counts* were taken off the stripped form too — `_fold` is what
            # the index is keyed by — so the comment quotes what was measured.
            v = v | {"token": v["token"].strip(EDGE_PUNCT),
                     "resolved": v["resolved"].strip(EDGE_PUNCT)}
            if v["joined"] and v["hyphenated"]:
                say = (f'the corpus sets both away from a line end — '
                       f'{v["hyphenated"]}× {escape(v["token"])!r} against '
                       f'{v["joined"]}× {escape(v["resolved"])!r} — so nothing '
                       f'mechanical decides this one. Rule the word close or '
                       f'keep in rulings/hyphens.md')
            else:
                say = (f'the corpus sets neither {escape(v["token"])!r} nor '
                       f'{escape(v["resolved"])!r} away from a line end, so no '
                       f'page witnesses the spelling. Rule the word close or '
                       f'keep in rulings/hyphens.md')
            body.append(f'      <!-- line-end hyphen, line {v["line"]}: '
                        f'{comment_safe(say)} -->')
        hyph_open[:] = [h for h in hyph_open if not take(h)]

    folio = (running or {}).get("folio")
    rep["folio"] = folio
    rep["folio_from"] = (running or {}).get("folio_from") or ""
    # **A page with no folio zone prints no folio, and that is not a question.**
    # `gt/zones/` and `gt/ocr/` are human-checked, so a page keyed with nothing
    # where a folio stands is the record that nothing stands there (`1-359`, the
    # map's Explanatory Note, which the count runs past: 276 → 277). Only a folio
    # zone whose text does not parse asks: `2S` for `28` is a keying slip, and
    # nothing here repairs one.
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

    # **The ToC is book-internal apparatus, so it binds** (CLAUDE.md, Firewall),
    # and the printed folio joins it to this page: the ToC prints which folio each
    # heading opens on, the running title prints which folio this is, and where a
    # block then opens with that heading's own title, three printed witnesses
    # agree and no judgement was made. Nothing here reads the raster and nothing
    # infers — a heading the ToC does not put on this folio is not looked for, and
    # a folio the page does not print stops the join outright.
    #
    # **The folio scopes the question, and that is the whole reason this is a rule
    # and not a search.** Matching a heading against the *whole* ToC leaves three
    # titles the book prints twice (`Names`, `Anui Fair`, `Taboos`) with nothing
    # mechanical to choose between them; scoped to the folio, each has exactly one
    # candidate and the ambiguity does not arise. Over the generated corpus the
    # scoped join confirms 124 of the 126 entries the ToC opens on a generated
    # page, with no ambiguous case at all.
    #
    # It is *not* the ToC window's `starts_here` mark, which is keyed to a
    # predicted folio and wrong often enough never to decide a heading.
    # That mark is keyed to a **predicted** folio and may never be the reason a
    # milestone is or is not emitted; this is the folio the page itself prints,
    # and it is still not the evidence a heading exists — the heading printed on
    # the page is, every time. The folio only says which title to look for.
    #
    # `folio` is the string the running title printed, and `page_start` is an
    # integer, so the join needs the cast. A folio that will not cast is not a
    # folio — the roman front matter is deliberately outside the arabic index
    # (`edition/toc.json`'s own caveat), and `_FOLIO_RE` refusing a recognizer's `2S`
    # for `28` must go on refusing here rather than joining on a repair.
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

    def milestones(rows: list[tuple[int, str]]) -> tuple[list[str], str, list]:
        """The milestones this block's printed heads open, and it consumes them.

        Returns the milestone lines, what the block has left after its heads, and
        a `<label>` span per head for `rendered` to mark it in place. Empty
        remainder means the block is a heading and nothing else, which is the one
        case where `MainZone-Other`'s catch-all resolves without a reader.

        **Lines are joined with the line break kept**, because the break is one of
        the marks a head can be set off by — `1-096` sets `IV. — REINDEER-BREEDING.`
        alone on its line above the section head that follows it, and a space there
        runs the two together. Not passed through `join_broken_words`, which wants
        line records rather than texts: the cost is a head the compositor broke
        across a line end, which fails to match and becomes the refusal comment
        below. That is the direction to err in — the alternative is a rule that
        repairs a word and then reads a heading out of its own repair.
        """
        text = "\n".join(t for _, t in rows)
        out, marks = [], []
        hits, rest = heads_on(text, [missing[i] for i in list(missing)])
        for e, _head, start, stop in hits:
            # **The printed head, marked where it stands.** `<label>` says only
            # "this is the heading `@n` names, printed run-in" — the structural
            # fact the join already established, at the boundary `printed_head`
            # already found. No `@rend`: the book sets these in small caps and
            # italics and this has not read the page, so naming a typeface here
            # would be asserting the print off the ToC's level. How each level
            # sets is the stylesheet's, keyed on the milestone beside it.
            marks.append((start, stop, "<label>", "</label>"))
            del missing[e["id"]]
            rep["milestones"] += 1
            # Emitted without a comment beside it, like every other `#mz` mark on
            # the page. A comment is what a rule leaves where it could not decide,
            # and this one decided — on three printed witnesses, re-derived by
            # `validate` on every run. Asking a reader to confirm 124 of them
            # would spend the review budget the refusals below are for.
            out.append(f'      <milestone unit="{MILESTONE_UNITS[e["level"]]}" '
                       f'n="{escape(e["id"])}" resp="#mz"/>')
        return out, rest, marks

    # The *other* witness, off the keyed label; `opens:` above is the ink's, from
    # `data/opens.json`, and the two are never derived one from the other.
    # `buckets[:-1]` pairs with `bands` exactly — the last bucket is the lines
    # inside no band — so this is `strict=True` against the real invariant rather
    # than a waiver that would also accept the two drifting apart.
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

        **Placed at a paragraph boundary and never inside one**, which is the
        whole of the compromise here. The box's position is real evidence and it
        puts the figure on the right part of the right page; but a picture the
        text wraps around sits *inside* a paragraph, and splitting the prose at
        it would undo exactly what `MainZone-Continued` records.

        **So a figure the prose ran past goes at the top of that paragraph, not
        after it** — `at` is where the paragraph began, and the lines are spliced
        in there rather than appended. Both ends are a boundary and neither is
        the true anchor, so the question is which is the better draft, and the
        top wins for two reasons. A picture the text wraps around begins level
        with the paragraph's first lines and ends inside it, so the top is the
        nearer edge to where the page actually has it. And a reader meets the
        figure before the prose that discusses it rather than after, which is the
        order the book itself uses whenever the reference is forward-looking.

        **The placement stands, and used to be commented as a draft to move.**
        Every figure carried `<!-- … not where it belongs: anchor it where the
        prose first refers to it -->`, from a pass that placed figures nowhere in
        particular and had no other anchor to offer. It has one now: `figrefs`
        marks every printed "Fig. 87" as `<ref type="figure">` and the edition
        resolves it, so the reference is a link and the figure's position is
        typographic. Against that, moving it cost the one positional fact
        anybody has — and the prose that first names a figure is routinely on
        another page, so the instruction could not be followed where it was
        cited most confidently. 197 comments, one question, and the question was
        already answered elsewhere.
        """
        nonlocal fig_at
        out: list[str] = []
        while fig_at < len(figs) and (before is None or figs[fig_at]["y"] < before):
            f = figs[fig_at]
            fig_at += 1
            n = f["n"]
            if not n and not f["unnumbered"]:
                # A question about the store rather than the page, and every case
                # the corpus had is answered in `edition/figure_numbers.json`: a
                # patch numbers a picture the caption could not (`1-037`'s map,
                # the stray boxes of 117 and 292), and `unnumbered` says the book
                # numbers one nowhere (`3-006`'s and `3-007`'s kinship charts). A
                # new instance is answered there too, so it asks for a report line.
                out.append(
                    '      <!-- figure with no number: no number parsed from this '
                    'caption in gt/fig/. Number it in edition/figure_numbers.json, '
                    'or mark it unnumbered there if the book numbers it nowhere -->')
            attr = f' n="{escape(n)}"' if n else ""
            if f["caption"]:
                out.append(f'      <figure{attr}>\n'
                           f'        <figDesc>{escape(f["caption"])}</figDesc>\n'
                           f'      </figure>')
            else:
                # `3-006` and `3-007`: artwork the book captions nowhere. An empty
                # <figDesc> would assert a caption exists and read as one lost.
                out.append(f'      <figure{attr}/>')
        if not out:
            return
        if at is None:
            body.extend(out)
        else:
            body[at:at] = out

    def close_paragraph() -> None:
        """Emit whatever prose bands have accumulated as one `<p>`.

        **`MainZone-Continued` means "no paragraph opens here", and a `<p>` per
        band said the opposite.** The label is the human's assertion that these
        lines continue what came before, so a run of `P, Continued, Continued` is
        one paragraph and used to leave three, each break landing mid-sentence. The
        zone store held the right answer the whole time and the generator was
        throwing it away, which is the exact shape this module exists to avoid.

        Worth 15 paragraphs over the corpus, no more: 213 of the 228 `Continued`
        bands are the first body band on their page and still open a `<p>` here,
        having nothing above them to join. That is the common case and it is not
        what this fixes.

        Rendering the run whole rather than concatenating rendered bands also puts
        an alias that straddles a band boundary inside one call to `rendered`,
        so it is found and linked like any other — the same reason the block is
        marked up whole rather than line by line.
        """
        if not para:
            return
        rep["paragraphs"] += 1
        # The remainder is ignored here: a prose band with a run-in head has prose
        # left after it by definition, and it is still a `<p>`.
        marks, _rest, heads = milestones(para)
        body.extend(marks)
        # Where this paragraph starts, so a figure it ran past can be spliced in
        # above it. Taken before the `<p>` is appended and before
        # `flush_candidates`, whose comments belong *after* the prose they are
        # about and must not be pushed below the figure. Taken *after* the
        # milestones, so a figure lands under the heading it opens rather than
        # above it.
        top = len(body)
        opener = commentary and re.match(commentary["opener"], para[0][1])
        if opener:
            # **A note of the book's own commentary, set as prose.** The opener
            # (`21 (стр. 81).`) is the printer's, and it is what makes this a
            # note and not a paragraph: its number, and the line of the item it
            # comments on, which `<label>` keeps where the print sets it.
            rep["commentary"] += 1
            label = [(0, opener.end(), "<label>", "</label>")]
            # **In an `<ab>`, because a note alone is no block.** TEI's `<body>`
            # needs a paragraph-level element and `<note>` only ever stands
            # beside one, so a page holding nothing but commentary (`1-062`,
            # eleven of them) was not conformant. `ab` is the plain block and
            # may hold a note; the note, its rank and its translation unit are
            # what they were (`translation.blocks` reaches inside).
            body.append(f'      <ab type="commentary"><note type="commentary" '
                        f'n="{opener["n"]}" place="end">'
                        f'{rendered(para, heads=label)}</note></ab>')
        else:
            body.append(f'      <p>{rendered(para, heads=heads)}</p>')
        flush_candidates()
        para.clear()
        # **Against the paragraph's own bottom, not against the band that
        # happened to close it.** `at_y` is the top of whatever came *next*, and
        # for the last paragraph on a page nothing comes next — it is closed
        # after the loop with `at_y` still holding its own first band's y0. A
        # figure inside it then failed this test, fell through to the final
        # `emit_figures(None)`, and was appended at the very foot of the page:
        # `1-157` sets fig. 36 at y 1602 inside a band running 1393–3249 and put
        # it after the paragraph that wraps it. Tracking the bottom fixes the
        # last paragraph and changes nothing for the others, a paragraph's own
        # end being at or above the next one's start.
        emit_figures(para_y1, at=top)

    #: `{printed number: index in body}` of each block that is a number and nothing
    #: else (`17.`): a numbered text's opening line, where its title did not join.
    number_lines: dict[str, int] = {}
    pairs = list(zip(bands, buckets[:-1], strict=True))
    absorbed: set[int] = set()

    def heading_run(i: int, rows: list[tuple[int, str]]) -> list[tuple[int, str]]:
        """This `MainZone-Other` band's rows, or a run of them that is one heading.

        **A title the compositor set over two lines can arrive as two bands**,
        each short and centred, and then neither alone is the ToC's title: the
        1900 *Materials* sets item 1's `Заговоръ о дѣланіи дикихъ оленей
        домашними.` over `Бычачій заговоръ.` (`1-058`). So where this band does
        not resolve on its own, the `MainZone-Other` bands directly after it are
        added one at a time, and the run is taken only if the ToC's title then
        accounts for **all** of it. Nothing partial is taken: a run that still
        leaves text over is left as the separate bands it was keyed as.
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
    #: What each band that set text resolved to, in reading order: its label for
    #: a prose band, and for `MainZone-Other` the answer the generator found —
    #: the ruled kind, `heading` by the ToC, `patch`, or `unresolved`. The page's
    #: two ends are `tei gaps --edges`' census (`Consulted.edges`): a seam whose
    #: side opens or closes on an Other band is one neither witness can see.
    flow: list[str] = []

    def flush_held() -> None:
        """Close the paragraph, then set any held attribution after it."""
        close_paragraph()
        body.extend(held)
        held.clear()

    #: Columns a human ruled deliberately not transcribed (`ocr omit`), each set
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
            # The printer's text; its folio is in <pb> above. Deliberately does
            # not close an open paragraph: a running title is *around* the prose,
            # not in it, and a page whose head sits between two body bands must
            # not have its paragraph broken by it.
            continue
        if due := [g for g in omitted if g["y0"] < band["y1"] and band["y0"] < g["y1"]]:
            # **A column printed beside the keyed one, and not read** (`1-203`'s
            # Chukchi oath beside its Russian): said where its band begins, as a
            # `DiscardZone` says a whole band. A continued paragraph stays open,
            # so the gap stands before it; any other band starts afresh.
            if label != "MainZone-Continued":
                flush_held()
            body.extend('      <gap reason="not transcribed" unit="column" '
                        'quantity="1"/>' for _ in due)
            omitted = [g for g in omitted if g not in due]
        rows = bucket
        after_discard, last_label = last_label in DISCARD_ZONES, label
        if label in DISCARD_ZONES:
            # **Printed, and deliberately not transcribed** (the 1900
            # *Materials*' Chukchi stream): a <gap> saying so, so a reader of
            # the page knows text stands there. It closes the paragraph, and it
            # is no prose band, so the stream the page continues — the `zone-opens`
            # comment's question — is the one below it.
            flush_held()
            body.append(f'      <gap reason="not transcribed" unit="line" '
                        f'quantity="{len(rows)}"/>')
            flow.append(label)
            continue
        if (label == OTHER_ZONE and attribution and rows
                and re.match(attribution, rows[0][1])):
            close_paragraph()
            if after_discard:
                # **The attribution of a parallel text, set after its translation.**
                # The book prints «Записано отъ …» at the foot of the Chukchi
                # stream, above the rule, so in reading order it would fall before
                # the Russian it belongs to has ended. Held, and set after the
                # Russian below it on this page (`flush_held`); a run carries it
                # further, to where the text ends (`web/edition._chapter_body`).
                # Marked so either can find it.
                held.append(f'      <p rend="attribution">{rendered(rows)}</p>')
            else:
                # **Anywhere else it is already where its text ends** (a Russian
                # text's close, `1-395`), and is set where the print sets it:
                # `in-place` says so, and nothing moves it.
                flush_held()
                body.append(f'      <p rend="attribution in-place">{rendered(rows)}</p>')
            flow.append("attribution")
            flush_candidates()
            continue
        if not rows:
            continue
        if label == NOTES_ZONE:
            notes += rows
            continue
        if label in PROSE:
            flow.append(label)
            tag = PROSE[label]
            if tag == "quote":
                close_paragraph()
                rep["quotes"] += 1
                block = rendered(rows, "        ")
                body.append(f'      <quote>\n        <p>{block}'
                            f'</p>\n      </quote>')
            else:
                # **The keyed label, and nothing else, opens a paragraph.** A
                # measured indent used to be able to open one too, by having cut
                # this band in `_bands` — a rule adding structure on top of a
                # human's, which is the thing this module exists not to do. That
                # measurement is a gate on `gt/zones/` now and runs there.
                if label == "MainZone-P":
                    close_paragraph()
                para.extend(rows)
                # The foot of the prose accumulated so far, which is what a
                # figure inside this paragraph has to be measured against.
                para_y1 = band["y1"]
            continue
        flush_held()            # a heading, a number line: the translation ended
        if label == OTHER_ZONE and commentary and re.match(
                commentary["heading"], "\n".join(t for _, t in rows).strip()):
            # The commentary's own heading (`Примѣчанія къ № 1.`), by the book's
            # printed pattern, which resolves the catch-all. A `<label>` in a
            # `<p>`, the run-in shape already used beside a milestone: a page
            # file is div-less, and TEI has no `<head>` for the middle of a body.
            body.append(f'      <p><label type="notes">{rendered(rows)}</label></p>')
            flow.append("notes-heading")
            body.extend(_commentary_check(rows, folio, load_toc(root)))
            flush_candidates()
            continue
        if label == OTHER_ZONE:
            rows = heading_run(i, rows)
            marks, rest, heads = milestones(rows)
            if marks and not rest.strip() and not keep_heads:
                # **The catch-all's question, answered by the ToC rather than by a
                # reader.** `MainZone-Other` holds a heading, a table, verse or a
                # caption and its `rank: null` says the store declines to tell them
                # apart — so the generator normally declines too. Here it does not
                # have to: the ToC opens these headings on the folio this page
                # prints, this block prints their titles and nothing else, and
                # "which of the four is it" has a printed answer. 14 blocks over
                # the corpus, each of which used to be a reader's decision about a
                # question three stores had already settled.
                #
                # **The block goes, and the milestone is the whole of what is
                # left.** A page file is div-less, so TEI has no heading element to
                # put mid-body and `<milestone>` is its answer for a heading in a
                # text with no divisions keyed: the boundary is marked, the title
                # lives in the ToC the `@n` points at, and putting the words on the
                # page is the renderer's job. Carrying the text here as well would
                # be a second copy of a string `edition/toc.json` already holds, in
                # the one artifact that must not hold facts twice — and the
                # printed line is not lost either way, `gt/ocr/` being where the
                # page's own words live.
                body.extend(marks)
                flow.append("heading")
                continue
            if marks and not rest.strip(NOTE_MARKERS + " \t\n"):
                # (Also where a whole heading block lands under `keep_heads`: the
                # ToC's title is a model's reading there, so the keyed line stays
                # and the milestone names the boundary beside it.)
                # **A heading carrying a footnote marker keeps its words.** `3-146`
                # prints `… WITH THE RUSSIANS.¹`, and the note is about the whole
                # chapter. Dropping the block as above would drop the marker with
                # it, and the marker is the only site `_mark_notes` can anchor the
                # note on — so the head stays as `<label>`, which is the run-in
                # shape `tei_html` already sets off its milestone, and the marker
                # stays beside it in the print's own position. The block is still
                # resolved: a heading and its note reference, and nothing else.
                body.extend(marks)
                body.append(f'      <p>{rendered(rows, heads=heads)}</p>')
                flow.append("heading")
                continue
            key, seen = block_anchor(ref, rows, by_index)
            ruled = block_rulings.get(key)
            if ruled is not None:
                # **The catch-all's question, answered in `rulings/blocks.md`.**
                # The band's two end lines are the anchor, so a re-cut band
                # finds nothing here and asks again. The element carries the
                # ruling's rank; `validate` re-derives a `#gt` one from the store.
                if consulted is not None:
                    consulted.blocks[key] = seen
                rep["blocks_ruled"] += 1
                flow.append(ruled.kind)
                body.extend(marks)
                # A heading ruling is itself the `<label>`, so a ToC run-in head
                # at its front is not wrapped a second time inside it.
                body.append(_ruled_block(ruled, rendered(
                    rows, "        " if ruled.kind in ("quote", "paraphrase") else "",
                    heads=None if ruled.kind in ("heading", "title") else heads)))
                flush_candidates()
                continue
            if not marks and (m := _NUMBER_LINE.match(
                    "\n".join(t for _, t in rows))):
                # Where this page's number line stands, in case its title does
                # not join (`number_openers` below decides after the walk).
                number_lines.setdefault(m.group(1), len(body))
            # Rendered once: `rendered` records the lines it sets and the
            # candidates it finds, so the splice and the fallback share it.
            inner = rendered(rows, heads=heads)
            if consulted is not None:
                consulted.bands[key] = (inner, seen)
            refusal = ""
            if (patch := patch_rulings.get(key)) is not None:
                # **The band's structure, from `tei/patches/`**, with the
                # generator's own text laid into it (`patch.splice`). A splice
                # that would change a word, or cut a link in two, is refused and
                # the band asks again, saying why.
                try:
                    spliced = splice(patch, inner)
                except Refused as e:
                    refusal = str(e)
                    rep["patches_refused"] += 1
                    if consulted is not None:
                        consulted.refused[key] = refusal
                else:
                    if consulted is not None:
                        consulted.patches[key] = seen
                    rep["patches"] += 1
                    flow.append("patch")
                    body.extend(marks)
                    body.append(spliced)
                    flush_candidates()
                    continue
            rep["unresolved"] += 1
            flow.append("unresolved")
            if consulted is not None:
                consulted.asked.append({
                    "ref": ref, "first": key[1], "last": key[2], "seen": seen,
                    "lines": len(rows), "milestone": bool(marks),
                    "text": " / ".join(t for _, t in rows)})
            body.append('      <!-- unresolved zone (MainZone-Other): a heading, a '
                        'table, verse, or a caption — the store does not '
                        'distinguish them. A paragraph, quotation or heading is '
                        'a rulings/blocks.md row (`harness tei blocks`); a table, '
                        'list, verse or dialogue a structure patch (`harness tei '
                        'patch`). A milestone above it means the ToC recognized a '
                        'head at its front, and not that the whole block is one -->')
            if refusal:
                body.append(f'      <!-- patch refused, {comment_safe(refusal)} '
                            f'(tei/patches/{key[1]}.xml): `harness tei patch '
                            f'{ref}` with its by flag drafts it again to revise -->')
            body.extend(marks)
            body.append(f'      <p>{inner}</p>')
        else:
            unknown.add(label)
            flow.append(label)
            body.append(f'      <!-- unknown zone label {label!r}: the generator '
                        f'has no rule for it, so its lines are here as prose. '
                        f'Relabel the band in `harness zones edit`, or give the '
                        f'generator a rule for the label -->')
            body.append(f'      <p>{rendered(rows)}</p>')
        flush_candidates()

    flush_held()
    emit_figures(None)          # anything below the last band of prose

    # **A numbered text opens on its number, where its title did not join.** The
    # 1900 *Materials* sets each text's number on a line of its own (`4.`) above
    # its Chukchi title, and the ToC prints both the number and the folio it opens
    # on. A block that is that number and nothing else, on that folio, is the
    # text's opening by two printed witnesses — and it is the better place for
    # the milestone anyway, being where the text begins rather than its Russian
    # title below the Chukchi. Only for an entry the title join left unfound, so a
    # page that joined is untouched. Inserted back to front, so an earlier index
    # is not moved by a later insertion.
    for e, at in sorted(((e, number_lines[str(e.get("number"))])
                         for e in list(missing.values())
                         if str(e.get("number") or "") in number_lines),
                        key=lambda p: -p[1]):
        # `type="number"` records how it was placed: the page's own lines carry
        # the title the ToC's did not match, so the view heads it with the
        # number alone (`tei_html.milestone_heading`).
        body.insert(at, f'      <milestone unit="{MILESTONE_UNITS[e["level"]]}" '
                        f'n="{escape(e["id"])}" type="number" resp="#mz"/>')
        del missing[e["id"]]
        rep["milestones"] += 1

    # **What the join expected and did not find**, one comment each, at the foot
    # where a reader meets them after the page rather than inside it. Every one is
    # a real question about this page: the ToC prints this heading as opening on
    # this folio and no block here begins with its title, so either the head is
    # set in a way the rule cannot see (broken across a line end, or its zone
    # merged into the prose), or it straddles the page boundary, or the ToC's
    # folio is off by one — and only the page decides which.
    for e in missing.values():
        rep["milestones_missing"] += 1
        # **Where the head is, when it is on the page but not in a block.** Two of
        # the three refusals over the corpus are this: `1-096` reads `IV. —
        # REINDEER-BREEDING.` into `gt/ocr/` on a line no band covers, so it
        # reaches neither a paragraph nor this join. That is a finding about
        # `gt/zones/` and is answered by editing it, so the comment says so rather
        # than leaving a reader to discover that the text they can see on the page
        # is not in any block — and the rule still does not link it, because a
        # line in no zone has no place in the body for the milestone to stand.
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
        # Not the same finding as "the ToC has no such entry", and reporting it as
        # one would be the fluent-nonsense failure in miniature: nothing said which
        # headings open here, because nothing knew what folio this is. A page with
        # no folio zone at all is not this case: the ToC names headings by folio,
        # so a page that prints none opens none.
        body.append('      <!-- ToC join did not run: this page prints no arabic '
                    'folio, so nothing said which headings open on it. A folio '
                    'misread is a gt/ocr/ correction -->')

    if notes:
        # **Split at the printed marker, and the marker is marked where it
        # stands.** The zone is one band for the whole page, so the oldest shape
        # was every note in a single unanchored `<note>` — one marker at the foot
        # carrying three notes' text. The shape after that spliced each note into
        # the prose at its marker and deleted the marker; this marks the marker
        # and moves nothing.
        #
        # Both halves are mechanical and neither is a reading. A note begins
        # where the printer set its superscript; a reference is where the same
        # character stands in the prose, excluding a figure's locant run. The
        # compositor put every one of those marks there and the recognizer read
        # them, so what is left for a reviewer is whether the rule read them the
        # same way — which the text still says, because the characters are all
        # still in it.
        #
        # **A marker printed twice is two references to one note**, which is what
        # `1-147` and `1-226` do and what the splice could not express: it had to
        # choose, so it refused and called the page ambiguous instead.
        marked, refs, made = _mark_notes(
            body, notes, rendered,
            paren=keying.rules(root).on("footnote_paren_opener"))
        rep["notes"] = len(made)
        rep["notes_anchored"] = marked
        rep["noterefs"] = refs
        line_ids = {r["index"]: r.get("line_id") for r in recs}
        runovers = rulings.note_runovers(root)
        for n, text, head in made:
            if not n and (ref, line_ids.get(head)) in runovers:
                # Ruled foot-text running over from the previous page
                # (`rulings/notes.md`): the question is answered, so not asked.
                rep["notes_ruled"] += 1
                if consulted is not None:
                    consulted.notes.add((ref, line_ids[head]))
            elif not n:
                body.append(
                    '      <!-- note (no marker): no marker at the head of this '
                    'note. Either the recognizer dropped it, which is a gt/ocr/ '
                    'correction, or this is foot-text running over from the '
                    'previous page — which the book does once or twice, and '
                    'which rulings/notes.md rules by its first line, '
                    f'{line_ids.get(head) or "#" + str(head)} -->')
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

    # Whatever no block claimed — a line the apparatus path set, or one dropped
    # between the two. `lambda _: True` rather than a second condition, because
    # the only thing left to say about these is that they are left.
    flush_hyphens(lambda _: True)

    rep["unknown_labels"] = ",".join(sorted(unknown))
    # **The seam, by rule.** Each gap's verdict is the two witnesses' where they
    # agree, a ruling where they do not (`seam_verdict`), and it lands on both
    # sides of the gap: this page's first flow element if a paragraph runs in,
    # its last if one runs out to the next text page.
    seam_rulings = rulings.seams(root)
    before = after = ""
    if text_neighbour(ref, root, -1) is not None:
        before, basis = seam_verdict(ref, root, seam_rulings)
        if consulted is not None:
            consulted.gaps[ref] = (before, basis)
    if consulted is not None:
        consulted.edges[ref] = (flow[0], flow[-1]) if flow else ("", "")
    if (nxt := text_neighbour(ref, root, 1)) is not None:
        after, _ = seam_verdict(nxt, root, seam_rulings)
    body = _commentary_tail(body, before, folio, load_toc(root),
                            lambda: _continued_note(ref, root))
    body = _mark_seams(body, before, after, ref, nxt or "")
    rep["seam_before"], rep["seam_after"] = before, after
    # Counted off the emitted markup rather than tallied as it is built: what the
    # file actually carries is the thing a reviewer meets, and a counter kept
    # alongside can disagree with it.
    doc_body = "\n".join(body)
    # A judged form's handle is on its inner `<seg>`; an unjudged one's on the
    # `<foreign>` itself. Both are handles `tei expand` resolves.
    rep["handles"] = doc_body.count("<foreign index=") + doc_body.count("<seg index=")
    rep["langs_ruled"] = doc_body.count("<foreign xml:lang=")
    # Two things now carry `#mz` and they are two different acts, so they are
    # counted apart: `links` is the entity store applied to a name, `figrefs` the
    # printed cross-references marked. Counting the rank alone would have folded
    # them into one number that answers neither question.
    rep["links"] = doc_body.count('<rs ref=')
    rep["figrefs"] = doc_body.count("<ref type=")

    src = f"see corpus teiHeader; page {folio}" if folio is not None \
        else "see corpus teiHeader; folio not parsed"
    # **The stamp is an element, not a comment.** It was
    # `<!-- generated: harness tei generate v5 inputs=… -->`, which no XPath
    # reaches, no schema constrains and `tei validate` could not see — so the one
    # store whose provenance mattered most to a reader was the one store that
    # recorded it where only a text search would find it. TEI has `<appInfo>`.
    from lxml import etree

    appinfo = etree.tostring(
        provenance.tei_appinfo(_producer(ref, root)), encoding="unicode",
    ).replace(f' xmlns="{TEI_NS}"', "")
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
        f'  <text xml:lang="{escape(layout.lang(root))}">\n    <body>\n'
        + "\n".join(body)
        + '\n    </body>\n  </text>\n</TEI>\n')
    # **A page that does not parse is never written.** `1-379` did, over one
    # comment quoting `Чело--вѣкъ`, and the first reader to fail on it was a
    # downstream sweep, far from the cause. Refused here, it names its page.
    try:
        tree = etree.fromstring(doc.encode("utf-8"))
    except etree.XMLSyntaxError as e:
        raise ValueError(f"{ref}: the generated page is not well-formed XML ({e})") from e
    return _mint_ids(doc, tree, ref), rep


def _mint_ids(doc: str, tree, ref: str) -> str:
    """The page with each patch's `<seg>` ids made the page's own.

    A structure patch names its segs locally (`patch.splice` prefixes each with
    the patch's file, `mz_3-135_l11.w4`), because the page's id is a position
    among every `<seg>` on it (`ids`), and the Tier-1 glyph holders the generator
    wrote around the band count too. Only the page knows that position, so it is
    minted here, on the finished tree, and written back into the string, the
    pointers with it. The patch-local names are unique strings by construction,
    so replacing them cannot touch anything else.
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
             shared: Stores | None = None) -> dict:
    """Build one page, and write it where the bytes moved. Reports `written`.

    **Not gated on `--commit`.** The conventions reserve that for the authored
    stores, and this writes a derived one: same inputs, same bytes, and
    regenerating costs a second.

    **The page is its own freshness witness.** It is built in memory every time
    and written only where it differs from the file on disk, so a page cannot sit
    behind a ruling, a curated entity, or a fix to the rules: whatever moved the
    output is seen, including what `_digest` does not name. Nothing guards a page
    against regeneration, because nothing in it is anybody's work but the stores'.
    """
    ref = norm_ref(ref)
    out = gen_path(ref, root)
    doc, rep = build(ref, root, shared)
    if out.exists() and out.read_text(encoding="utf-8") == doc:
        return {**rep, "written": False, "why": "unchanged"}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return {**rep, "written": True, "why": ""}


def skipped(ref: str, why: str = "") -> dict:
    """A row for a page nothing was written for, carrying the **whole** key set.

    `emit`'s tabular collapse degrades the entire table to the verbose nested form
    the moment one record's keys differ from its neighbours', so a short row for a
    skip would cost every other page in the sweep its shape. The empties are honest
    here besides: nothing was measured, and a blank is what "not measured" looks
    like beside a page where it was.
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
