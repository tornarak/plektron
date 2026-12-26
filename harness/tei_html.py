"""The edition's TEI, rendered as the reader's page.

**The first thing in this project that is for a reader rather than an editor**,
and the shape follows from that: a main column of text, and beside it a stack of
cards a click fills — the entity the link names, the lexicon form, the map, the
scan the line was read from. Nothing here writes anything.

Two audiences in one page, resolved by a toggle rather than by two renderers.
The apparatus is visible by default — an unratified span is marked, a
rule-applied link is marked, an editorial comment is a flag you can open —
because the people reading this now are auditing it. **Reader view** hides all of
it and leaves the text. Both are the same HTML with a class on the root, so the
audit view can never drift into showing something the reading view does not have.

**Crops are computed, never cut.** A figure or a line is the whole page raster,
scaled and offset inside a clipping box, in percentages — `crop_style` below.
The browser fetches one image per page however many crops the stack holds, and
nothing on disk has to be kept in step with the ALTO.

What this module does *not* do is decide anything. Every judgement it renders is
a store's, joined into the file by `tei generate`; where the file says a thing is
unresolved, this says so too rather than presenting a tidy page.
"""

from __future__ import annotations

import re
import unicodedata
from html import escape
from html import unescape as html_unescape
from pathlib import Path

from lxml import etree

from . import addresses, figrefs
from .edition_ui import BASE
from .langs import base as langs_base
from .langs import is_tier1
from .langs import name as lang_name
from .layout import page_files, ref_of, stem_for
from .ns import TEI_NS, XML_ID, XML_LANG
from .refs import norm_ref, ref_in
from .seam import OPENS_MEANS, part_bearer
from .state import NOTE_MARKERS
from .tei_text import printed
from .validate import TIER1

#: A raised note marker → the note's number, for the English, whose markers are
#: plain characters a translator copied rather than `<ref>`s a rule marked.
NOTE_DIGITS = {m: str(i) for i, m in enumerate(NOTE_MARKERS)}

#: The languages a lexicon key may name. `validate.TIER1` and nothing else — the
#: forms this edition keys character by character are the ones worth an entry,
#: and a `lang:form` key over English would be a link to a dictionary. Asked of
#: a tag through `langs.is_tier1`, so `ckt-Cyrl` is Chukchi here as everywhere.
LEXICON_LANGS = TIER1

_TAGS = re.compile(r"<[^>]+>")


def _lang_attr(lang: str) -> str:
    """` lang="ckt"`, or nothing at all where no language is known.

    An empty `lang=""` is not "no language" to a screen reader or a font stack —
    it is a claim that the element has no language, which is a different and
    wrong thing to say about a Chukchi word nobody has judged yet.
    """
    return f' lang="{escape(lang)}"' if lang else ""


#: Elements that may sit between a milestone and the block whose head it names,
#: without being that block. A figure is a **float**: the compositor set it where
#: it fitted on the leaf, which is routinely between a section boundary and the
#: paragraph that section opens with. `<pb/>` is the same case at a leaf edge.
_FLOATS = ("figure", "pb")


def _block_after(el):
    """The first sibling after `el` that could carry the printed head.

    Floats are stepped over rather than treated as the answer. Reading
    `getnext()` alone made an intervening figure mean "the page printed no head",
    which is a statement about typesetting read off an accident of placement.
    """
    for nxt in el.itersiblings():
        # Comments and processing instructions have a callable `tag`; the
        # generator writes several per page, including right after a milestone.
        if not isinstance(nxt.tag, str):
            continue
        if etree.QName(nxt).localname in _FLOATS:
            continue
        return nxt
    return None


def _head_link(frag: str) -> str:
    """The `#` a reader copies a heading's address from. Hung in the left margin
    of the column by the stylesheet, so it sits in the indent and moves no text.
    A run-in head's link stands *before* its anchor span, which keeps the span
    the paragraph's immediate predecessor for `.milestone + p`."""
    return (f'<a class="head-link" href="#{escape(frag)}" '
            f'aria-label="Link to this section">#</a>')


def _leads_a_block(el) -> bool:
    """Does the block after this milestone open with the printed head?

    **Evidence, not level.** The obvious rule is "levels 3 and 4 are run-in", which
    is how this book sets them — but it would be the ToC deciding what the page
    did, and a chapter head the compositor ran into its first paragraph would then
    be set twice. What actually decides is whether the head is *there*: a `<label>`
    at the front of the next block is the generator saying it found one, and its
    absence is the generator saying the block held nothing but the heading. Depth
    still governs how each level sets; it does not govern whether the words exist.

    **"Next" means the next block, not the next sibling** (`_block_after`), and
    `1-242` is why. There the milestone is followed by Fig. 103 and only then by
    `<p><label>KETTLE.</label> — The old women still have a vivid recollection …`,
    so the figure was read as the answer, the page was judged to print no head,
    and KETTLE was set twice — once as an `<h2>` off the ToC and once as the
    compositor's own run-in label. The evidence rule was right; it was being asked
    of the wrong element.

    **Several milestones can stand before one block, and the labels answer from the
    last one up.** `3-148` prints `WARS. Seventeenth Century Wars. — Soon after …`:
    a section and its first subsection, two milestones and two labels. `2-129` does
    the same. Asking only whether a label follows made the second milestone the
    answer for the first, which set WARS as a centred head above its own run-in.
    The reverse also occurs: `chVI.1` stands between the chapter's milestone and
    `SEAL-HUNTING.`, one label for three milestones, and only the last is run-in.
    """
    later, nxt = 0, None
    for sib in el.itersiblings():
        if not isinstance(sib.tag, str):
            continue
        name = etree.QName(sib).localname
        if name in _FLOATS:
            continue
        if name == "milestone":
            later += 1
            continue
        nxt = sib
        break
    if nxt is None:
        return False
    if etree.QName(nxt).localname == "quote":
        nxt = next(iter(nxt), None)  # <quote><p><label>
    return nxt is not None and _front_labels(nxt) > later


def _front_labels(block) -> int:
    """How many `<label>`s open this block, with nothing but space between them."""
    if (block.text or "").strip():
        return 0
    n = 0
    for kid in block:
        if not isinstance(kid.tag, str):
            continue
        if etree.QName(kid).localname != "label":
            break
        n += 1
        if (kid.tail or "").strip():
            break
    return n


def _head_only(block):
    """The milestone a paragraph of nothing but its printed head belongs to, or None.

    `generate` keeps a head that carries a footnote marker as `<p><label>…</label>
    <ref type="note">`, because the marker needs somewhere to stand. `3-146` and
    `2-226` print these on a line of their own: they are block heads with a note,
    not heads run into a paragraph, and a paragraph holding only a run-in label is
    what `3-146`'s chapter title read as.
    """
    kids = [k for k in block if isinstance(k.tag, str)]
    if _front_labels(block) != 1 or len(kids) < 2:
        return None
    for kid in kids[1:]:
        if (etree.QName(kid).localname != "ref" or kid.get("type") != "note"
                or (kid.tail or "").strip()):
            return None
    if (kids[0].tail or "").strip():
        return None
    for prev in block.itersiblings(preceding=True):
        if isinstance(prev.tag, str):
            return prev if etree.QName(prev).localname == "milestone" else None
    return None


def _visible_backrefs(english: str, source: str) -> tuple[str, str]:
    """Each foot's way back onto the marker a reader can see.

    A note's back link targets `#ref-N`, the id `el_ref` puts on the first marker
    of note N. In a translated block that marker is the source's, behind the
    toggle and `display:none`, so "back" scrolled to nothing in the English view.
    Where the English sets the same note's marker, the id moves to it: one id, on
    the marker that is shown either way. A marker the English lacks keeps its id
    where it is.
    """
    for n in re.findall(r'<a class="noteref" id="ref-([^"]*)" ', source):
        plain = f'<a class="noteref" href="#note-{n}" '
        if plain in english:
            english = english.replace(plain, f'<a class="noteref" id="ref-{n}" '
                                             f'href="#note-{n}" ', 1)
            source = source.replace(f'<a class="noteref" id="ref-{n}" ',
                                    '<a class="noteref" ', 1)
    return english, source


_ERRATUM_REF = re.compile(r'<sup class="erratum-ref"(?: id="ref-([^"]+)")?>'
                          r'(?:<a class="noteref" id="ref-([^"]+)"[^>]*>)?[^<]*(?:</a>)?</sup>')


def _errata_beside(source: str) -> tuple[str, str]:
    """`(the markers of the errata in this block's source, the source without their
    ids)`. The English reads the correction already; its reader is shown what the print
    has too, at the end of the paragraph, since no rule says which English word it is."""
    marks = []

    def bare(m: re.Match) -> str:
        n = m.group(1) or m.group(2)
        marks.append(f'<sup class="erratum-ref"><a class="noteref" id="ref-{n}" '
                     f'href="#note-{n}" data-note="{n}" role="doc-noteref">{n}</a></sup>')
        return m.group().replace(f' id="ref-{n}"', "")

    source = _ERRATUM_REF.sub(bare, source)
    return "".join(marks), source


def _number_line(block) -> bool:
    """Is `block` a number and its full stop, and at most a note marker on it
    (`17.`, `145.¹)`)? `generate._NUMBER_LINE`'s test, read off the page."""
    kids = [k for k in block if isinstance(k.tag, str)]
    if not re.fullmatch(r"\s*\d{1,3}\.\s*", block.text or "") or len(kids) > 1:
        return False
    return all(etree.QName(k).localname == "ref" and k.get("type") == "note"
               and re.fullmatch(r"\)?\s*", k.tail or "") for k in kids)


def _only_label(block):
    """The `<label>` a block holds and nothing else beside it, or None."""
    kids = [k for k in block if isinstance(k.tag, str)]
    if (len(kids) != 1 or etree.QName(kids[0]).localname != "label"
            or (block.text or "").strip() or (kids[0].tail or "").strip()):
        return None
    return kids[0]


def _prose_outside_foreign(el) -> bool:
    """Is there a letter in `el` outside its `<foreign>` spans, notes and labels?
    The render's cheap reading of `translation.units`' test, which also reads the
    reader's native lists: here an unlisted all-native line still says
    "untranslated", which is the safe side."""
    parts: list[str] = []

    def walk(e) -> None:
        if e.text:
            parts.append(e.text)
        for k in e:
            if not isinstance(k.tag, str):
                pass
            elif etree.QName(k).localname == "label":
                # A ruled heading's words are its own (`translation._is_source`).
                if k.get("type") in ("heading", "title"):
                    walk(k)
            elif etree.QName(k).localname not in ("foreign", "note"):
                walk(k)
            if k.tail:
                parts.append(k.tail)

    walk(el)
    return any(c.isalpha() for c in "".join(parts))


def _text_lang(el) -> str:
    """The language `el` is in, by `xml:lang` on it or an ancestor; "" if none."""
    while el is not None:
        if v := el.get(XML_LANG):
            return v
        el = el.getparent()
    return ""


def _set_in_title_case(label) -> bool:
    """Does a run-in head carry lowercase of its own, outside any transcribed form?

    The book sets a major head in small capitals, which the recognizer reads as
    capitals, and a minor one in italic title case, which it reads as title case.
    So the case in `gt/ocr/` says which the compositor used. The ToC level does not:
    `Seventeenth Century Wars.` is a subsection and italic, and so are its siblings.
    """
    def own(el):
        if (el.text or "").strip():
            yield el.text
        for kid in el:
            if isinstance(kid.tag, str) and etree.QName(kid).localname != "foreign":
                yield from own(kid)
            if kid.tail:
                yield kid.tail
    return any(c.islower() for chunk in own(label) for c in chunk)


def _is_tier1(el) -> bool:
    """Does this span hold a form the lexicon keys?

    **Two ways to be one, and the second is why an unruled form links.** A
    judged span says so: `xml:lang` in `TIER1`. An *unjudged* one is the
    generator's handle — a lang-less element carrying `@index`, which
    `tier1_terms` put there off adjudicated ground truth. The glyphs in it are
    as settled as a ruled span's; the only thing missing is the language, and
    the lexicon does not key on language.

    So the discriminator is `@index` and not "has no language". `<foreign
    xml:lang="de">Döring</foreign>` is a foreign span this edition does not key,
    and a rule that linked every lang-less `<foreign>` would eventually link
    that too — the detector fires on a combining diaeresis exactly as on a
    Chukchee form, which is the standing case the generator's own docstring
    names.
    """
    lang = el.get(XML_LANG)
    if lang is not None:
        return is_tier1(lang)
    return el.get("index") is not None


#: Blocks that are not the prose flow, and so do not decide how the page opens. A
#: figure at the head of a leaf sits above a paragraph that may still be carrying
#: over from the page before; the `<pb>` is the page itself.
#: Not the prose flow: the page break, a figure, and a `<gap>` — the untranscribed
#: stream of a parallel text, set above its translation on every leaf. Whether
#: the page continues a paragraph is a question about the translation under it,
#: which is the stream `generate`'s `zone-opens` already describes.
_NOT_FLOW = {"pb", "figure", "gap"}


def first_flow(body):
    """The first element of `<body>` that is part of the prose flow, or None.

    A heading counts and a figure does not, which is the distinction the question
    "does this page open a paragraph" turns on: a head *is* a break, and a plate
    at the top of a leaf says nothing about the paragraph running underneath it.
    """
    for el in body:
        if isinstance(el.tag, str) and etree.QName(el).localname not in _NOT_FLOW:
            return el
    return None


def page_opens(body) -> str:
    """`fresh`, `continued` or `unwitnessed` — does a paragraph *begin* on this page?

    **The store says, and until this the rendering guessed.** Three witnesses can
    answer, and they are ranked by how much human judgement is behind them:

    1. `@part`/`@prev` on the page's first flow element, which the generator writes
       from the agreed witnesses or a ruling. `F`/`M`/`@prev` means the element began
       earlier; `I` means it begins here. **Absence is not `I`** — the generator
       drops the attribute for a closed gap exactly as an unwritten seam leaves it
       absent, so the two are indistinguishable here and absence falls through to
       the witness that can tell them apart rather than asserting a break.
    2. `<!-- opens: … -->`, the first line's indent as `zones opens` measured it
       off the raster — the witness read off the ink itself.
    3. `<!-- zone-opens: … -->`, off the keyed zone label — `MainZone-Continued`
       or not. Human-rank: a segmentation act.

    Where they disagree the adjudicated one wins, and `tei seam` is what reports
    the disagreement; deciding it is not a renderer's business. Where none of them
    speaks, `unwitnessed` — which the stylesheet sets flush, because 305 of the
    399 generated pages said `continued` and an indent claims a break the print
    may not have.
    """
    if (el := first_flow(body)) is not None:
        # A quotation's seam is on its first `<p>` (`seam.part_bearer`).
        part = (part_bearer(el, "first") if el is not None else None)
        part = (part.get("part") if part is not None else None) or ""
        if el.get("prev") or part in ("F", "M"):
            return "continued"
        if part == "I":
            return "fresh"
    seen = {}
    for c in body.iter(etree.Comment):
        t = " ".join((c.text or "").split())
        for key, mark in (("zone-opens:", "zones"), ("opens:", "reader")):
            if t.startswith(key) and mark not in seen:
                seen[mark] = t[len(key) :].split("(")[0].strip()
                break
    # `seam.OPENS_MEANS`, not a second copy of it: `no witness` — a leaf opening
    # on a heading — is absent from it there and falls through here for the same
    # reason, being a third answer rather than a missing one.
    if (v := OPENS_MEANS.get(seen.get("reader", ""))) is not None:
        return v
    if (v := seen.get("zones")) in ("fresh", "continued"):
        return v
    return "unwitnessed"


def strip_tags(html: str) -> str:
    """The text of a rendered fragment, for building a key out of it.

    A Tier-1 span can carry `<unclear>` inside it, so the key has to come from
    the text and not from the markup around it.
    """
    return " ".join(_TAGS.sub("", html).split())



#: What each rank means to a reader, and how visible it should be. The three that
#: mean "a human settled this" are quiet; the two that do not are marked, because
#: the whole point of showing provenance is that unfinished work looks unfinished.
RANK_NOTE = {
    "#ed": ("checked", "a person confirmed this against the page"),
    "#gt": ("checked", "a person transcribed this from the scan"),
    "#llm": ("proposed", "a model read this off the page; not yet checked"),
    "#mz": (
        "by rule",
        "applied by rule from a list a person checked — the edition's list of "
        "names, or the printed table of contents",
    ),
}
UNSETTLED = ("#llm", "#mz")
#: The rank a model's ruling enters a store at, and the one the view marks hardest:
#: `#mz` was made by a rule from a checked list, `#llm` by a model nobody checked.
PROPOSED = "#llm"


def page_path(ref: str, root: Path = Path(".")) -> Path:
    return root / "tei" / f"{stem_for(ref, root)}.xml"


def _sorted_refs(refs) -> list[str]:
    return sorted(set(refs), key=lambda r: tuple(int(x) for x in r.split("-")))


def _refs_in(d: Path, root: Path) -> list[str]:
    if not d.is_dir():
        return []
    return [ref_of(p.stem, root) for p in page_files(d, ".xml", root)]


def page_source(ref: str, root: Path = Path(".")) -> tuple[Path | None, str]:
    """Which file renders this page, and what it is: `(path, "edition")`, or
    `(None, "absent")` where no page has been generated.

    **The rank travels with the answer.** Every page is the join of the stores,
    and what is unsettled inside it is marked span by span, on `@resp`.
    """
    page = page_path(ref, root)
    if page.exists():
        return page, "edition"
    return None, "absent"


def readable(root: Path = Path(".")) -> list[str]:
    """Every page of the edition, in scan order: what is in `tei/`."""
    return _sorted_refs(_refs_in(root / "tei", root))


def exempt(root: Path = Path(".")) -> list[str]:
    """Pages a human ruled not a text page, in scan order.

    These reach the reader as themselves rather than as prose. `dispatch.py`
    refuses them for every reading track — the ruling
    is a statement, not an absence — so no amount of transcription will ever
    produce a `tei/` page for one, and leaving them out of the edition would drop
    every plate, foldout and piece of front matter out of the book silently.

    **The ruling is the zone track's and so is the kind** — `zones.LEAF_KINDS`,
    written by a human in `zones edit` at the raster. This reports membership;
    `leaf_kind` reports which. Nothing here derives the kind, and that boundary is
    the point: the edition used to sort these pages with four discriminators
    borrowed from other stores — figure boxes for a plate, `edition/runs.json` for
    the apparatus, `edition/page-img/` for a hand-worked leaf — under which a blank
    verso and the volume's folding map were the same page.
    """
    from .zones import LEAF_KINDS, load_splits

    return _sorted_refs(
        r for r, split in load_splits(root).items() if split in LEAF_KINDS
    )


def leaf_kind(ref: str, root: Path = Path(".")) -> str:
    """What a human ruled this leaf, or `""` for a page still in the tracks.

    A separate reader from `exempt` because the two are asked at different moments
    — the listing wants the set, a page wants its own kind — and because a caller
    holding `""` must not be able to mistake it for a kind. There is no
    `unclassified`: an unmarked page is not a leaf at all.
    """
    from .zones import LEAF_KINDS, load_splits

    marked = load_splits(root).get(norm_ref(ref), "")
    return marked if marked in LEAF_KINDS else ""


def crop_style(
    box: tuple[int, int, int, int], size: tuple[int, int], pad: int = 12
) -> dict:
    """The CSS placing one box of a page raster inside a clipping frame.

    **Every number is a ratio**, which is the whole design. A crop scaled to a
    fixed pixel width keeps that width inside a panel that is almost never that
    wide, so the right-hand end of every crop is cut off and how much you can see
    depends on the browser window. Percentages resolve against the frame, and
    because the frame carries the crop's own `aspect-ratio` the two axes stay in
    the source's proportion at any size.

    Learned from the Moll dictionary's reader, which had the pixel version first.
    """
    iw, ih = size
    x0 = max(0, box[0] - pad)
    y0 = max(0, box[1] - pad)
    x1 = min(iw, box[2] + pad)
    y1 = min(ih, box[3] + pad)
    cw, ch = max(1, x1 - x0), max(1, y1 - y0)
    return {
        "outer": f"aspect-ratio:{cw}/{ch}",
        "inner": (
            f"width:{iw / cw * 100:.4f}%;"
            f"left:{-x0 / cw * 100:.4f}%;"
            f"top:{-y0 / ch * 100:.4f}%"
        ),
    }


def _rank_marks(el) -> tuple[str, str]:
    """The class and the tooltip a `@resp` earns, or empty strings for none."""
    resp = el.get("resp")
    if resp not in RANK_NOTE:
        return "", ""
    short, why = RANK_NOTE[resp]
    cls = (" rank" + (" unsettled" if resp in UNSETTLED else "")
           + (" proposed" if resp == PROPOSED else ""))
    return cls, f"{short} — {why}"


def _interlinear(lg) -> list[tuple[object, list]] | None:
    """An interlinear `<lg>`'s columns: each source `<seg xml:id>` with the
    `<seg corresp>`s that point at it, in the order the page sets them. A gloss
    may come in two pieces, on two printed lines (`3-135`'s `(from) mother, woman-
    / grandparent`), and both point at the one word.

    None where the lines are not wholly segs: text outside a seg has no column to
    stand in, and laying the rest out as columns would drop it, so the `<lg>`
    renders as plain lines instead and loses only the alignment."""
    sources: list = []
    glosses: dict[str, list] = {}
    for line in lg:
        if not isinstance(line.tag, str):
            continue
        if etree.QName(line).localname != "l" or (line.text or "").strip():
            return None
        for seg in line:
            if not isinstance(seg.tag, str):
                continue
            if etree.QName(seg).localname != "seg" or (seg.tail or "").strip():
                return None
            if seg.get(XML_ID):
                sources.append(seg)
            for tok in (seg.get("corresp") or "").split():
                glosses.setdefault(tok.lstrip("#"), []).append(seg)
    known = {s.get(XML_ID) for s in sources}
    if not sources or set(glosses) - known:
        return None
    return [(s, glosses.get(s.get(XML_ID), [])) for s in sources]


def _lang_title(tag: str) -> str:
    """What a language span is, for its tooltip: `Chukchi-language text`.

    The two BCP-47 answers are not languages and are said as what they are. A
    name the table glosses (`Evenki (the book's “Tungus”)`) keeps its gloss after
    the phrase rather than inside it."""
    if langs_base(tag) == "und":
        return "language undetermined"
    if langs_base(tag) == "mul":
        return "text in several languages"
    full = lang_name(tag)
    head, sep, rest = full.partition(" (")
    return f"{head}-language text" + (f" ({rest}" if sep else "")


def _proposed_band(el) -> str | None:
    """The band a model set this block in, or None for a block nobody proposed.

    Two stores put `#llm` on a block. A structure patch (`tei patch`) stamps it,
    with `@source`, on every top-level element it lays out, so one table and its
    caption paragraphs are one band and share the patch's path as a key. A
    `rulings/blocks.md` row stamps it on the one element it writes: the `<quote>`
    or `<p>`, or, for a heading, the `<label>` inside the `<p>`. That block is a
    band of its own, and its key is `""`, which `blocks` never joins to the block
    before it, so two rulings in a row stay two."""
    if el.get("resp") != PROPOSED:
        only = _only_label(el) if etree.QName(el).localname == "p" else None
        if only is None or only.get("resp") != PROPOSED:
            return None
        return ""
    source = el.get("source") or ""
    return source if source.startswith("patches/") else ""


def _band_wrap(key: str, html: list[str]) -> str:
    """One proposed band's blocks, in the frame that says a model set them."""
    if key.startswith("patches/"):
        what = f"a model set this band's structure (tei/{key})"
    else:
        what = "a model ruled what kind of block this is (rulings/blocks.md)"
    return (f'<div class="proposed-band" title="proposed — {escape(what)}; '
            f'not yet checked">' + "\n".join(x for x in html if x) + "</div>")


class Renderer:
    """One page's TEI to HTML. Stateful only in what it collects for the stack.

    `notes` and `refs` come out alongside the markup: the note bodies so the foot
    of the page can print them where the print did, and the entity ids so the
    page knows which cards it may be asked for without re-parsing itself.
    """

    def __init__(
        self, ref: str, tabindex_offset: int = 2, titles: dict[str, dict] | None = None,
        base: str = BASE,
    ):
        self.ref = ref
        #: Where the reading view is mounted, which every link in the body names.
        #: The four browser tools share one server, so a bare `/entity/…` would
        #: resolve against whichever of them owned the root.
        self.base = base
        self.tabindex = tabindex_offset
        #: `{source digest: English}` for a text that keeps a translation store
        #: (`translation.lookup`), None for one that keeps none. `render` sets it,
        #: and the caller's cache names the file among its inputs, as for `titles`.
        self.translations: dict[str, str] | None = None
        #: Blocks rendered with their English, for the view's notice.
        self.translated_n = 0
        #: `form -> counterpart.reading` (plus `href`), what the English sets beside
        #: a Chukchi form: its spelling in the other text, `#mz`. None shows none.
        self.counterparts = None
        #: Forms whose counterpart this page has set already: once a page.
        self.cp_shown: set[str] = set()
        #: The encyclopedia, for an inline note's `[[class:slug]]` links, set as an
        #: entry's description sets them (`edition_ui.inline_html`). None: unlinked.
        self.entity_store = None
        #: `{form: one line}` out of `forms.md` (`rulings.gloss_line`), shown on
        #: a form's or a phrase's hover. The caller's cache names the table.
        self.glosses: dict[str, str] = {}
        #: Notes `_english_noted` took out of the paragraph it is setting, for
        #: `_notes_after` to set below it.
        self.held_notes: list[str] = []
        #: The block being set in English: its source's entity links
        #: (`translation.mentions`), and how many of them its markers have taken,
        #: which is how `_english_links` carries each one across in order.
        self.unit_mentions: list[dict] = []
        self.mention_at = 0
        #: The text's `marks.stem`, which a lexicon link is keyed by; the identity
        #: where `render` was given no root to read the text's config from.
        self.stem = lambda t: t
        #: The forms the lexicon has a card for (`stores.lexicon_addresses`); a
        #: Tier-1 span outside it renders unlinked. None links every span.
        self.known: set[str] | None = None
        #: `{toc id: {number, title}}`, what a `<milestone n>` is displayed as.
        #: Passed in rather than read here so the caller's cache can name
        #: `edition/toc.json` among its inputs — a title that changed under a memoised
        #: render would otherwise serve a stale heading with nothing to signal it,
        #: which is `stores.render`'s standing rule about the figure geometry.
        self.titles = titles or {}
        #: Whether a comment renders as a flag. `render` sets it.
        self.flags = True
        self.notes: list[dict] = []
        #: The page's errata, lettered, for the foot after the book's own notes.
        self.errata: list[dict] = []
        #: `{seg @xml:id: its partner's}` for each pair a `<listTranspose>` reorders
        #: (`rulings/transpositions.md`), the segments by id, and the ids the print
        #: sets first, which carry the lettered note. `render` fills them.
        self.transposed: dict[str, str] = {}
        self.transposed_segs: dict[str, object] = {}
        self.printed_first: set[str] = set()
        #: Note numbers already referenced on this page, so the first
        #: reference to each can carry the id the foot links back to.
        self.noterefs: set[str] = set()
        self.refs: list[str] = []
        self.forms: list[str] = []
        #: `{n, i}` per `<figure>`, in document order — the handles the route
        #: needs to hang the right pictures on the right block. Was a list of
        #: bare numbers, which could not name the ten figures that print none.
        self.figures: list[dict] = []
        #: True while rendering the body of an element that carries a `@ref`.
        #: An anchor inside an anchor is not markup HTML has, so the entity link
        #: is the one that survives and a Tier-1 handle inside it renders flat.
        self.in_ref = False
        #: True while rendering a heading's words. **A heading carries no link**
        #: (the editor's ruling, 2026-12-18): a title broken up by entity and
        #: lexicon anchors reads as a list of things to click. The TEI keeps its
        #: `<rs>` and `<foreign>` — the mention is real, and is still counted in
        #: `refs` and `forms` — and only the anchor is withheld here.
        self.in_head = False
        #: `{kind, number, plate}` per marked cross-reference in the prose, in
        #: document order. **Handles, not answers** — where each one points is
        #: `web/edition.figref_rows`'s, for `el_figure`'s reason. Read off the
        #: page's own `<ref>` marks by `el_ref`, never scanned out of the served
        #: text: a link nobody could review is the thing that arrangement fixed.
        self.figrefs: list[dict] = []
        #: True while rendering a `<figDesc>`. A caption reading `Fig. 101.
        #: Reindeer-Harness` is the figure's own name, not a pointer at it, and
        #: linking a picture to itself is noise on every illustrated page.
        self.in_figdesc = False
        #: How the page opens, and the element that opens it — set by `render`
        #: from the page's own witnesses. `page_first` is identity-compared, so a
        #: paragraph nested in a `<quote>` can never be mistaken for the one that
        #: opens the leaf.
        self.opens = "unwitnessed"
        self.page_first = None
        #: The block's plain text so far, which is what `figrefs` looks back
        #: through for the authority that owns a cited plate. Kept here rather
        #: than passed down because the name and the reference are often in
        #: different elements — `<bibl>Sauer</bibl>, Plate XIV`.
        self.seen = ""

    # -- inline ------------------------------------------------------------

    def inline(self, el, skip=None) -> str:
        """An element's children, marked up. Recursive; text nodes are escaped.
        `skip` is one child to leave out, its tail kept (a note's `<label>`)."""
        out = []
        if el.text:
            out.append(self.text(el.text))
        for kid in el:
            if not isinstance(kid.tag, str):
                if kid.tag is etree.Comment:
                    out.append(self.comment(kid))
                if kid.tail:
                    out.append(self.text(kid.tail))
                continue
            if kid is not skip:
                out.append(self.element(kid))
            if kid.tail:
                out.append(self.text(kid.tail))
        return "".join(out)

    def head_inline(self, el, skip=None) -> str:
        """`inline`, for a heading's words: every entity and lexicon span in it is
        set as plain text (`in_head`)."""
        inside, self.in_head = self.in_head, True
        try:
            return self.inline(el, skip)
        finally:
            self.in_head = inside

    def text(self, s: str) -> str:
        """A text node, escaped, and accumulated for what looks back through it.

        **The cross-references are not found here any more.** They are marked in
        the page by `tei generate` and rendered by `el_ref`, which is what makes
        one auditable: found here they would exist only in served HTML, where
        `tei validate` has nothing to say about them. `self.seen` is still kept,
        because the authority guard downstream reads the prose in front of a
        reference and the name is often in an element of its own —
        `<bibl>Sauer</bibl>, Plate XIV`.
        """
        self.seen += s
        return escape(s)

    def el_ref(self, el) -> str:
        """A marked cross-reference, as a handle the route points somewhere.

        **The handle says what the page marked and nothing more** — the kind, the
        number, and the plate that scopes it, read straight off the attributes
        `figrefs.mark` wrote. Which picture that is depends on `gt/fig/`, which
        `stores.render`'s cache does not name, so resolving here would go on
        serving a link to a box somebody has since moved. Same division as
        `<figure>`: the renderer emits the handle and `web/edition.figref_rows`
        joins it, where both keys are in hand.

        **`before` rides along, and that is what keeps this store-free.** Some of
        these plates are other people's — `Sauer, Plate XIV` is Sauer's, and this
        book has a Plate XIV too. `tei generate` already refuses to *mark* one,
        so a marked page carries none, and the route makes the same call with the
        store in hand.

        A reference inside an entity link renders flat: an anchor inside an
        anchor is not markup HTML has, and `_referring`'s note applies unchanged.
        So does one whose attributes do not spell a reference — `validate` errors
        on that, and a page showing it as text is the honest rendering of a mark
        nothing can read.
        """
        # Taken before the body is rendered: `inline` feeds the numeral itself
        # into `seen`, and the guard reads what stands *in front of* a reference.
        before = self.seen[-160:]
        body = self.inline(el)
        # **A note reference is this book's own and resolves on this page.** It
        # goes to `#note-N` and never through `figrefs`, whose handle is a join
        # over `gt/fig/`; there is nothing to join here, the number the printer
        # set being the whole of the address. The marker itself is the body — the
        # character the compositor put in the sentence — so nothing is drawn that
        # the page does not print.
        if el.get("type") == "note" and not self.in_ref and not self.in_figdesc:
            n = el.get("n") or ""
            # **The first reference carries the id the foot links back to.** A
            # note may be referenced more than once — `1-147` prints one against
            # two markers — so "the" reference does not exist; the first is where
            # the reader met it, and every later one still links forward.
            first = n not in self.noterefs
            self.noterefs.add(n)
            back = f' id="ref-{escape(n)}"' if first else ""
            return (
                f'<a class="noteref"{back} href="#note-{escape(n)}" '
                # The role last: `web/edition._NOTEREF` matches the attributes
                # before it, in this order.
                f'data-note="{escape(n)}" role="doc-noteref">{body}</a>'
            )
        handle = figrefs.unmark(el.get("type"), el.get("n"), el.get("cRef"))
        if handle is None or self.in_ref or self.in_figdesc:
            return body
        # **A page reference is an address, not a join, so it links from here.**
        # `/folio/{n}` is the route every other folio link in the edition already
        # goes through, and it answers for itself: a folio no leaf witnesses gets
        # the route's refusal page, which says so, rather than a link this
        # renderer had to consult a store to decide not to draw. That is what
        # keeps the division `el_ref` opens with intact — nothing here is
        # invalidated by a box moving, because no box is involved.
        if handle["kind"] == "page":
            return (
                f'<a class="pageref" target="_blank" href="{self.base}/folio/'
                f'{escape(handle["number"])}">{body}</a>'
            )
        # A chapter, the same way and for the same reason — `/chapter/{roman}`
        # looks the id up in `edition/toc.json` and locates its opening folio, so
        # nothing about the store's key scheme is written into the page.
        if handle["kind"] == "chapter":
            # Lowercased (`addresses.chapter_ref`): the roman as printed is not
            # part of the address, and `XII` beside the named chapter's `xii` is
            # two files a folding disk would merge.
            href = f"{self.base}/{addresses.chapter_ref(handle['number'])}"
            return f'<a class="chapref" target="_blank" href="{escape(href)}">{body}</a>'
        # A numbered text, and a note of one, the chapter's way: `/text/{n}`
        # looks the number up in `edition/toc.json` and goes to its run. The
        # note is the run's own anchor (`commentary`'s `c-N`), carried through
        # a redirect that names none.
        if handle["kind"] in ("text", "commentary"):
            n = handle.get("text") or handle["number"]
            href = f"{self.base}/text/{n}"
            if handle["kind"] == "commentary":
                href += f"#c-{handle['number']}"
            return f'<a class="textref" href="{escape(href)}">{body}</a>'
        i = len(self.figrefs)
        self.figrefs.append(dict(handle, before=before))
        return f'<a class="figref" data-fr="{i}" tabindex="0">{body}</a>'

    def comment(self, node) -> str:
        """An editorial comment, as a flag that opens rather than as invisible text.

        The generator's unanswered question is *in* the file, until a ruling
        answers it, and is the honest state of the page; hiding it in the
        rendering would make an unfinished page look finished, which is the one
        thing this edition is organised against. Reader view hides them; the
        audit view does not.

        **A static site does not get them at all.** They are questions to whoever
        works on the page, in that work's vocabulary, and hiding one with a
        stylesheet would still publish it.
        """
        text = " ".join((node.text or "").split())
        if not text or not self.flags:
            return ""
        kind = (
            "question"
            if text.startswith(
                ("unresolved", "entity candidate", "entity wanted", "generator:")
            )
            else "editorial"
        )
        return (
            f'<span class="flag {kind}" tabindex="0" '
            f'title="{escape(text)}">?</span>'
        )

    def element(self, el) -> str:
        name = etree.QName(el).localname
        fn = getattr(self, f"el_{name}", None)
        if fn is not None:
            return fn(el)
        return self.inline(el)  # unknown element: keep its text, drop it

    # -- inline elements ---------------------------------------------------

    def _tier1(
        self,
        el,
        body: str,
        cls: str,
        why: str,
        extra: str = "",
        base: str = "tier1 lex",
    ) -> str:
        """A Tier-1 span as a link into the lexicon, or a plain span if it is not one.

        **`data-key` is the bare form**, because that is the lexicon's identity:
        an entry carries no language, since a form only becomes `ckt` when a
        ruling says so. The language rides as `lang=` where one is known and
        changes nothing about which card opens — so the same word reached ruled
        and unruled is one card.

        **The `href` is `addresses.lexicon(form)`**, a function of the form alone,
        which is what lets it be written into a render cached on this page's bytes.
        The handle key could never be: it is spelled by `config/handle.json`.
        """
        lang = el.get(XML_LANG) or ""
        if not _is_tier1(el) or not body.strip():
            return (
                f'<span class="tier1{cls}"{_lang_attr(lang)} '
                f'title="{escape(why)}"{extra}>{body}</span>'
            )
        # **The stem, as the lexicon keys it** (`marks.stem`): the 1900 *Materials*
        # print a Russian case ending after `’` (`А́йван’а`), and a card exists for
        # the form before it, so linking the whole token sent 51 links to nothing.
        key = self.stem(unicodedata.normalize("NFD", strip_tags(body)))
        if g := (self.glosses.get(key)
                 or self.glosses.get(unicodedata.normalize("NFD", strip_tags(body)))):
            why = f"{why} — {g}"
        if self.known is not None and key not in self.known:
            # **No link to a card that does not exist.** A page can wrap a
            # token the lexicon holds no card for — the generator's detector
            # fired on `Kjelmann’у`, a Swedish name with a Russian ending
            # (`1-273`) — and the link would open nothing.
            return (f'<span class="tier1{cls}"{_lang_attr(lang)} '
                    f'title="{escape(why)}"{extra}>{body}</span>')
        self.forms.append(key)
        if self.in_head:
            # A heading's words link nowhere (`in_head`): no `data-key` either,
            # which is what the preview script hooks.
            return (f'<span class="tier1{cls}"{_lang_attr(lang)} '
                    f'title="{escape(why)}"{extra}>{body}</span>')
        # Inside an entity reference the enclosing `<a>` is the link, so this is
        # a span. `data-key` stays on it: the form is still what it is, and the
        # index of forms above is what `lexicon` counts, so neither the styling
        # nor the census changes — only which of two nested anchors survives.
        if self.in_ref:
            return (
                f'<span class="tier1{cls}"{_lang_attr(lang)} '
                f'data-key="{escape(key)}" title="{escape(why)}"{extra}>'
                f"{body}</span>"
            )
        return (
            f'<a class="{base}{cls}"{_lang_attr(lang)} '
            f'href="{self.base}/{addresses.lexicon(key)}" '
            f'data-key="{escape(key)}" title="{escape(why)}"{extra}>'
            f"{body}</a>"
        )

    def el_foreign(self, el) -> str:
        """A form in another language, titled with that language and unframed.

        **A language ruling is not marked as awaiting a check**, at any rank: the
        editor does not ratify them one by one (`docs/decisions.md`, "A model's
        language ruling stands"), so a frame on each of 2,500 forms would say a
        review is coming that is not. The rank stays in `@resp`; the title says
        what the span claims, as a reference work does: "Chukchi-language text".
        """
        lang = el.get(XML_LANG) or ""
        cls, why = _rank_marks(el)
        if lang:
            cls, why = (" rank" if cls else ""), _lang_title(lang)
        # An empty handle. The generator writes its glyphs into every one
        # (`generate._tier1_spans`), so if one is here, say so rather than
        # rendering nothing.
        body = self.inline(el)
        if not body.strip():
            return (
                '<span class="flag question" title="an unfilled handle — '
                'the generator wrote no form into it">◌</span>'
            )
        return self._tier1(el, body, cls, why)

    def el_phr(self, el) -> str:
        """A phrase the language table rules as one (`rulings.phrases`): its
        words keep their own spans inside, and `data-key` is the phrase as the
        table spells it, single-spaced, whatever line breaks the page set in it.
        Unframed at any rank, as a word's language is (`el_foreign`): the table's
        rows are not ratified one by one."""
        key = " ".join(unicodedata.normalize("NFD", printed(el)).split())
        why = f"a phrase — {g}" if (g := self.glosses.get(key)) else "a phrase"
        return (f'<span class="phrase" data-key="{escape(key)}" title="{escape(why)}">'
                f'{self.inline(el)}</span>')

    def el_term(self, el) -> str:
        ident = el.get(XML_ID) or ""
        cls, why = _rank_marks(el)
        body = self.inline(el)
        extra = f' id="{escape(ident)}"' if ident else ""
        if _is_tier1(el):
            return self._tier1(el, body, cls, why, extra)
        return f'<span class="term{cls}"{extra} title="{escape(why)}">{body}</span>'

    def el_gloss(self, el) -> str:
        target = (el.get("target") or "").lstrip("#")
        return (
            f'<span class="gloss" data-target="{escape(target)}">'
            f"{self.inline(el)}</span>"
        )

    def el_name(self, el) -> str:
        """A name: the entity it refers to, or — failing that — its lexicon entry.

        **A Tier-1 `<name>` used to reach neither.** `el_term` and `el_foreign`
        both route a Tier-1 span through `_tier1`, and this one went straight to
        `_referring`, which renders a plain `<span>` when there is no `@ref`. So
        a native toponym the store has no entry for was the one kind of Tier-1
        span on a page that linked nowhere at all, and 1-359 is a page of them.

        The order is the same one the nested-anchor fix settled: an entity
        reference is the more specific claim and wins where there is one, and
        the lexicon is what a form falls back to. Both are a link; what changes
        is where it goes.
        """
        if el.get("ref") or not _is_tier1(el):
            return self._referring(el, "name", el.get("type") or "")
        cls, why = _rank_marks(el)
        typ = el.get("type") or ""
        return self._tier1(
            el,
            self.inline(el),
            cls,
            why,
            extra=f' data-type="{escape(typ)}"',
            base="name tier1 lex",
        )

    def el_rs(self, el) -> str:
        return self._referring(el, "rs", "")

    def _referring(self, el, kind: str, typ: str) -> str:
        ref = el.get("ref") or ""
        cls, why = _rank_marks(el)
        # **The entity link wins over the lexicon link, and it has to.** A
        # Tier-1 handle inside an `<rs>` is the normal case — `tei generate`
        # encloses the handle rather than reaching into it — and both renderers
        # were emitting an `<a>`, which is an anchor inside an anchor. HTML has
        # no such thing: the parser closes the outer one, so the entity link was
        # discarded by the browser and every linked native toponym read as a
        # lexicon entry. The inner span keeps its class and `data-key`, so the
        # form is still styled as Tier-1 and still previewable, and the card it
        # opens lists its own aliases as lexicon links.
        inside, self.in_ref = self.in_ref, bool(ref)
        try:
            body = self.inline(el)
        finally:
            self.in_ref = inside
        try:
            href = f"{self.base}/{addresses.entity(ref)}" if ref else ""
        except ValueError:
            # A `@ref` that is not `class:slug` names nothing, and `tei validate`
            # says so; the page still renders, with the words and no link.
            href = ""
        if not href:
            return f'<span class="{kind}" data-type="{escape(typ)}">{body}</span>'
        if self.in_head:
            # Counted, not linked (`in_head`): the mention stays in `refs`.
            self.refs.append(ref)
            return f'<span class="{kind}" data-type="{escape(typ)}">{body}</span>'
        self.tabindex += 1
        tabindex = self.tabindex
        self.refs.append(ref)
        # A link, not a button: it has a URL that works on its own, and the JS
        # intercepts it to fill the stack instead of navigating. Middle-click and
        # "open in new tab" keep working, which is what a reader expects of
        # something that looks like a link.
        return (
            f'<a class="{kind} ent{cls}" tabindex="{tabindex}" href="{escape(href)}" '
            f'data-ref="{escape(ref)}" data-type="{escape(typ)}" '
            f'title="{escape(why or ref)}">{body}</a>'
        )

    def el_unclear(self, el) -> str:
        return (
            f'<span class="unclear" title="the letterform did not decide">'
            f"{self.inline(el)}</span>"
        )

    def el_supplied(self, el) -> str:
        why = el.get("reason") or ""
        return (
            f'<span class="supplied" title="supplied — {escape(why)}">'
            f"{self.inline(el)}</span>"
        )

    def el_measure(self, el) -> str:
        return (
            f'<span class="measure" data-type="{escape(el.get("type") or "")}">'
            f"{self.inline(el)}</span>"
        )

    def el_measureGrp(self, el) -> str:
        return f'<span class="measure-grp">{self.inline(el)}</span>'

    def el_bibl(self, el) -> str:
        return f'<span class="bibl">{self.inline(el)}</span>'

    def el_emph(self, el) -> str:
        return f"<em>{self.inline(el)}</em>"

    def el_hi(self, el) -> str:
        """A face the print sets, which is not emphasis: `<em>` says stress, and
        this book's italics are binomials, titles and foreign words — HTML's `<i>`.
        Italic and bold take their elements; small capitals and letterspacing
        (`docs/rendition.md`'s `sc` and `sp`) have none, and take a class. `<hi>`
        with no `@rend` names a face without saying which, and is set italic, the
        book's commonest."""
        body = self.inline(el)
        rend = set((el.get("rend") or "italic").split())
        classes = [cls for faces, cls in (({"smallcaps", "sc"}, "sc"),
                                          ({"spaced", "sp"}, "spaced"))
                   if rend & faces]
        if classes:
            body = f'<span class="{" ".join(classes)}">{body}</span>'
        if rend & {"bold", "b"}:
            body = f"<b>{body}</b>"
        if rend & {"italic", "i"}:
            body = f"<i>{body}</i>"
        return body

    def el_seg(self, el) -> str:
        """A line the print sets transposed with the next (`rulings/
        transpositions.md`), set in the reading order: each segment of a pair
        renders its partner's content, so the two read as the `<transpose>` orders
        them. The one the print sets first carries a lettered note, an erratum's,
        giving the print's order. Any other segment is its content."""
        xid = el.get(XML_ID)
        partner = self.transposed.get(xid or "")
        if el.get("type") != "transposed" or partner is None:
            return self.inline(el)
        other = self.transposed_segs[partner]
        html = self.inline(other)
        if xid not in self.printed_first:
            return html
        i = len(self.errata)
        n = "abcdefghijklmnopqrstuvwxyz"[i] if i < 26 else f"e{i + 1}"

        def opening(seg) -> str:
            words = "".join(seg.itertext()).split()
            return escape(" ".join(words[:3]))
        self.errata.append({"n": n, "i": 0,
                            "html": "The print sets these two lines the other way "
                                    f'round: <span class="sic">{opening(el)} …</span> '
                                    f'above <span class="sic">{opening(other)} …</span>'})
        return html + self._erratum_marker(n)

    def el_listTranspose(self, el) -> str:
        """The reading order `el_seg` sets; nothing of its own on the page."""
        return ""

    def el_choice(self, el) -> str:
        """An erratum (`rulings/errata.md`): the correction in the text, at its
        rank, and a lettered note at the foot giving what the page prints.

        **Letters, not numbers**: the book numbers its own notes from 1 on every
        page, and an editor's note must never be read as one of Bogoras's. The
        marker keeps `class="noteref"`, which `web/edition._NOTEREF` scopes per
        leaf in a chapter, and the `<sup>` around it carries the difference.
        """
        part = {etree.QName(k).localname: k for k in el if isinstance(k.tag, str)}
        sic, corr = part.get("sic"), part.get("corr")
        if sic is None or corr is None:
            return self.inline(el)
        i = len(self.errata)
        n = "abcdefghijklmnopqrstuvwxyz"[i] if i < 26 else f"e{i + 1}"
        self.errata.append({"n": n, "i": 0,
                            "html": f'Printed: <span class="sic">{self.inline(sic)}'
                                    "</span>"})
        cls, why = _rank_marks(corr)
        tip = f' title="{escape(why)}"' if why else ""
        return (f'<span class="corr{cls}"{tip}>{self.inline(corr)}</span>'
                + self._erratum_marker(n))

    def _erratum_marker(self, n: str) -> str:
        """An erratum's lettered marker. **Flat inside a link** — `Bogoras,
        Chuckchee Materials` is one entity link around its correction (2-216),
        and an anchor inside an anchor is not markup HTML has. The `<sup>` keeps
        the id, so the foot's backlink still lands on it."""
        if self.in_ref:
            return f'<sup class="erratum-ref" id="ref-{n}">{n}</sup>'
        return (f'<sup class="erratum-ref"><a class="noteref" id="ref-{n}" '
                f'href="#note-{n}" data-note="{n}" role="doc-noteref">{n}</a></sup>')

    def el_note(self, el) -> str:
        """A note is a body at the foot, and contributes nothing where it stands.

        The print set them at the foot and the page now encodes them there, so
        this collects the text and emits no markup in the flow: the marker is a
        `<ref type="note">` back in the sentence, and `el_ref` draws it.

        **It used to emit the marker from here**, because the generator spliced
        each note into the prose at the character it anchored to. Left as it was,
        the superscripts would now all render *at the foot*, in a row, in front
        of their own note bodies — the one arrangement that is wrong in both
        places at once.
        """
        if el.get("type") == "commentary":
            return self.commentary(el)
        # **A note with no `@n` is foot-text running over from the page before**, and
        # the print gives it no number. Counting one up put a `1` on `3-045`'s
        # overrun beside the page's real notes, so it read as a note of its own.
        i = len(self.notes) + 1
        self.notes.append({"n": el.get("n") or "", "i": i,
                           "html": self.translated(el, self.inline(el))})
        return ""

    def el_figure(self, el) -> str:
        """A figure becomes a real block with its caption, and no geometry.

        **The caption used to be dropped outright** — this method never called
        `inline`, so the `<figDesc>` the generator had gone to `gt/fig/`
        for reached the reader as nothing at all, behind a `[fig. N]` chip.

        **No coordinates are emitted here, and that is a cache argument as much
        as a store one.** `stores.render`'s key names every store this HTML is
        built from — the page, and `edition/toc.json` for a milestone's title — and
        `gt/fig/` is deliberately not among them; geometry baked into this HTML
        would leave a corrected box serving the old placement out of a cache with
        nothing to signal it. So the page carries only what the TEI says, the route joins
        the pictures in against a key that includes `gt/fig/`, and the two facts
        stay keyed to the stores they came from.

        `data-n` is the printed number and is the handle: over the whole store no
        page has two figures with the same one. `data-i` is document order and
        exists for the ten figures whose caption prints no number — the generator
        emits those as a bare `<figure/>` with no attribute at all, so without it
        they would have no handle whatever. Neither is a claim about geometry.
        """
        n = el.get("n") or ""
        i = len(self.figures)
        self.figures.append({"n": n, "i": i})
        desc = el.find(f"{{{TEI_NS}}}figDesc")
        outside, self.in_figdesc = self.in_figdesc, True
        try:
            cap = (
                "" if desc is None else f"<figcaption>{self.inline(desc)}</figcaption>"
            )
        finally:
            self.in_figdesc = outside
        return (
            f'<figure class="figure" data-figure="{escape(n)}" data-i="{i}">'
            f"{cap}</figure>"
        )

    # -- block elements ----------------------------------------------------

    def el_p(self, el) -> str:
        # **The one paragraph on the page whose indent is not the default.** It
        # carries what `page_opens` read out of the store, and the stylesheet
        # decides what an indent looks like — so a page that opens a paragraph is
        # set as the compositor set it, and one that carries over stays flush.
        # Any other paragraph is a break by construction and needs no mark.
        milestone = _head_only(el)
        if milestone is not None:
            marks = "".join(self.element(k) for k in el if isinstance(k.tag, str)
                            and etree.QName(k).localname == "ref")
            return self.milestone_heading(milestone, marks, anchored=True)
        if self.translations is not None and _number_line(el):
            # A numbered text's number on its own line (`1.`): its English heading
            # prints the number already, so the line is set as the source behind
            # the toggle, as the printed head line under that heading is. A note
            # marker on the number (`1-444`'s `145.¹)`) stays, linked.
            return f'<p class="src printed-head"{_lang_attr(_text_lang(el))}>{self.inline(el).strip()}</p>'
        rend = (el.get("rend") or "").split()
        if "attribution" in rend:
            # Where and from whom the text was taken down, set after the
            # translation (`generate`); a run moves it on to where the text ends.
            # **A ruled one stays where the print sets it** (`rulings/blocks.md`,
            # its `@resp` naming the ruling): *The Chukchee* prints `Told by …`
            # right after the incantation it attributes, so the band is already
            # where the text ends and nothing there wants moving. Nor does one
            # the rule found already at its text's end (`in-place`).
            cls = ("attribution as-printed" if el.get("resp") else
                   "attribution in-place" if "in-place" in rend else "attribution")
            return (f'<div class="{cls}">'
                    f'{self.translated(el, self.inline(el), block=True)}</div>')
        only = _only_label(el)
        if only is not None and only.get("type") == "notes":
            # The commentary's heading (`Примѣчанія къ № 1.`). Its English is the
            # number the print gives, in a fixed frame: no reading of the words.
            nums = re.findall(r"\d+", "".join(only.itertext()))
            en = f"Notes to No. {nums[0]}" if len(nums) == 1 else ""
            src = (f'<span class="src"{_lang_attr(_text_lang(el))}>'
                   f'{self.head_inline(only)}</span>')
            return (f'<h3 class="notes-head"><span lang="en">{escape(en)}</span>{src}</h3>'
                    if en else f'<h3 class="notes-head">{self.head_inline(only)}</h3>')
        if only is not None and only.get("type") == "heading":
            # A heading `rulings/blocks.md` ruled, outside the ToC (the
            # incantations' numbered heads): set as one, with no title supplied.
            return f'<h3 class="block-head">{self.ruled_head(el, only)}</h3>'
        if only is not None and only.get("type") == "title":
            # The work's own title where its text begins (`1-021`), ruled.
            return f'<h2 class="book-title">{self.ruled_head(el, only)}</h2>'
        if only is not None and self._printed_head(el):
            # The printed head a bilingual milestone stands for: the keyed line,
            # set as the source under the English heading above it.
            return (f'<p class="src printed-head"{_lang_attr(_text_lang(el))}>'
                    f'{self.head_inline(only)}</p>')
        cls = f"opens-{self.opens}" if el is self.page_first else ""
        if self.translations is not None:
            return self.translated(el, self.inline(el), block=True, cls=cls)
        if cls:
            return f'<p class="{cls}">{self.inline(el)}</p>'
        return f"<p>{self.inline(el)}</p>"

    def commentary(self, el) -> str:
        """A note of the book's own commentary, in the flow where the book sets it.

        Not a footnote: the 1900 *Materials* prints its «Примѣчанія» as a run of
        paragraphs after each text, each opening `21 (стр. 81).` — note 21, on line
        81. The opener is `<label>`. Its English is built from **its numbers
        alone** (`21 (line 81)`), so nothing about the words is read into it; the
        printed opener is kept beside it as the source.
        """
        label = next((k for k in el if isinstance(k.tag, str)
                      and etree.QName(k).localname == "label"), None)
        lang = _lang_attr(_text_lang(el))
        head = ""
        if label is not None:
            nums = re.findall(r"\d+", "".join(label.itertext()))
            en = (f"{nums[0]} (line {nums[1]})." if len(nums) == 2
                  else f"{nums[0]}." if len(nums) == 1 else "")
            printed = self.inline(label)
            head = (f'<span class="c-n" lang="en">{escape(en)}</span>'
                    f'<span class="c-n src"{lang}>{printed}</span> ' if en
                    else f'<span class="c-n"{lang}>{printed}</span> ')
        body = self.inline(el, skip=label)
        # **A note the page turn carried over** opens the page, so it carries the
        # page's `opens-` class as a first paragraph does, and the chapter view
        # joins it to its first half. It has no label of its own, and takes no
        # id: the note's id is its first half's, which the joined note keeps.
        cls = (f" opens-{self.opens}" if self.page_first is not None
               and el.getparent() is self.page_first else "")
        ident = f' id="c-{escape(el.get("n") or "")}"' if label is not None else ""
        return (f'<div class="commentary{cls}"{ident}>'
                f'{head}{self.translated(el, body)}</div>')

    def patch_unit(self, el, html: str) -> str:
        """A structure patch's cell, item, head or verse line, with its English
        where the text keeps one (`translation.PATCH_UNITS`). One that holds
        another is a container and sets its parts' English, not its own."""
        if self.translations is None:
            return html
        from .translation import holds_unit
        return html if holds_unit(el) else self.translated(el, html)

    def ruled_head(self, el, label) -> str:
        """A ruled heading's or title's inside: its English, with the printed
        words as `.src` behind the reader's toggle, the commentary heading's
        shape. A text that keeps no translations, or a head with none (a line
        that is all native form, or English since outdated), sets the print as it
        stands, so *The Chukchee* renders exactly as it did."""
        html = self.head_inline(label)
        if self.translations is None:
            return html
        from .translation import key, source_text

        src = source_text(el)
        en = self.translations.get(key(el)) if src else None
        if not en:
            return (f'<span class="untranslated"{_lang_attr(_text_lang(el))}>{html}</span>'
                    if src and _prose_outside_foreign(el) else html)
        self.translated_n += 1
        forms = self._chukchi_forms(el)
        self._take_mentions(el)
        english, html = _visible_backrefs(self._english_noted(en, forms), html)
        errata, html = _errata_beside(html)
        english += errata + self._notes_after(False)
        return (f'<span lang="en">{english}</span>'
                f'<span class="src"{_lang_attr(_text_lang(el))}>{html}</span>')

    def _take_mentions(self, el) -> None:
        """Set this block's source mentions for `_english_links` to carry across."""
        from .translation import mentions
        self.unit_mentions, self.mention_at = mentions(el), 0

    def translated(self, el, html: str, block: bool = False, cls: str = "") -> str:
        """`html` (the source, rendered) with its English, where the text keeps one.

        `self.translations` is None for a text with no translation store, and then
        this is the identity: *The Chukchee* renders exactly as it did. Otherwise
        the block's English is found by the digest of its letters as printed
        (`translation.key`), so English made from text since corrected no
        longer matches and the source shows instead, marked untranslated. The
        source of a translated block is `.src`, behind the reader's toggle; the
        source of an untranslated one is never hidden.
        """
        def wrap(tag: str, classes: str, attrs: str, inner: str) -> str:
            c = " ".join(x for x in (cls if tag == "p" else "", classes) if x)
            return f'<{tag}{f' class="{c}"' if c else ""}{attrs}>{inner}</{tag}>'

        tag = "p" if block else "span"
        if self.translations is None:
            return wrap("p", "", "", html) if block else html
        from . import translation
        from .translation import key, source_text

        src = source_text(el)
        en = self.translations.get(key(el)) if src else None
        lang = _lang_attr(_text_lang(el))
        if not en:
            if not src or not _prose_outside_foreign(el):
                # Nothing to translate: a bare number line, a title that is all
                # native form. `translation.units` skips the same blocks.
                return wrap("p", "", "", html) if block else html
            return wrap(tag, "untranslated", lang, html)
        outer = "div" if block else "span"
        self.translated_n += 1
        # **A blank line in a block's English is a paragraph of the English's own**
        # (`translation.PARA`), set as a paragraph after the first. The first keeps
        # the indent the page's witnesses gave the printed block; the rest are
        # ordinary breaks. The source behind the toggle stays the one printed block.
        paras = en.split(translation.PARA) if block else [en]
        if translation._kind(el) == "p":
            # **A lone line break in prose is the print's line end, copied**, and
            # sets nothing: the source's own render as spaces, so the English's do
            # too. Verse keeps them, and so does a footnote, where Bogoras prints a
            # document line for line (1-048).
            paras = [re.sub(r"[ \t]*\n[ \t]*", " ", p) for p in paras]
        forms = self._chukchi_forms(el)
        self._take_mentions(el)
        errata, html = _errata_beside(html)
        last = len(paras) - 1
        english = "".join(
            (wrap(tag, "en", ' lang="en"', words) if i == 0 else
             f'<p class="en" lang="en">{words}</p>') + self._notes_after(block)
            for i, p in enumerate(paras)
            for words in [self._english_noted(p, forms) + (errata if i == last else "")])
        english, html = _visible_backrefs(english, html)
        return (f'<{outer} class="tr">' + english
                + wrap(tag, "src", lang, html) + f"</{outer}>")

    def _chukchi_forms(self, el) -> list[str]:
        """The Chukchi forms of block `el` as its English carries them (the stem
        before `’`, which the translation gate holds the English to), longest
        first. A nested note is a unit of its own and is left to it."""
        out = []
        for f in el.iter(f"{{{TEI_NS}}}foreign"):
            if f.get(XML_LANG) != "ckt":
                continue
            a, nested = f.getparent(), False
            while a is not None and a is not el:
                nested = nested or etree.QName(a).localname == "note"
                a = a.getparent()
            if nested:
                continue
            s = self.stem(unicodedata.normalize("NFD", "".join(f.itertext())).strip())
            if s:
                out.append(s)
        return sorted(dict.fromkeys(out), key=len, reverse=True)

    def _counterpart(self, form: str) -> str:
        """What is set after `form`'s first occurrence on the page: its spelling in
        the other text, marked by what it is. Empty where there is none to show."""
        if form in self.cp_shown:
            return ""
        self.cp_shown.add(form)
        r = self.counterparts(form)
        if not r:
            return ""
        sp, n = escape(r["spelling"]), r.get("pages", 0)
        pages = f"{n} page{'' if n == 1 else 's'}"
        if r["status"] == "confirmed":
            label, title = sp, (f"The Chukchee prints this word as {r['spelling']} "
                                f"({pages}). Linked by the editor.")
        elif r["status"] == "exact":
            label, title = sp, (f"The Chukchee prints this word as {r['spelling']} "
                                f"({pages}). Matched by rule, not yet confirmed.")
        elif r["status"] == "near":
            label, title = f"cf. {sp}", (
                f"Uncertain: the nearest form The Chukchee prints is "
                f"{r['spelling']} ({pages}), and the two differ, or one is only part "
                "of the other. Matched by rule, not confirmed.")
        else:
            hedged = (f" Read more than one way: {', '.join(r['hedged'])}; the first "
                      "reading was taken." if r.get("hedged") else "")
            label, title = f"*{sp}", (
                f"Imputed: {r['spelling']} is this form spelled in The Chukchee's "
                f"notation by rule. The Chukchee does not print it, and Bogoras never "
                f"wrote it so.{hedged}")
        inner = (f'<a href="{escape(r["href"])}">{label}</a>' if r.get("href") else label)
        return (f' <span class="cp cp-{r["status"]}" lang="ckt-Latn" '
                f'title="{escape(title)}">⟨{inner}⟩</span>')

    def _english_noted(self, en: str, forms: list[str] = ()) -> str:
        """The English without its notes, which are held for the end of the
        paragraph (`_notes_after`): a translator's `⟦Tr. …⟧`, the editor's
        `⟦Ed. …⟧`, and a model's draft of one, `⟦Ed? …⟧`
        (`translation.INLINE_NOTE`). **Set after the paragraph, not where they
        stand** (the editor, 2026-12-24): inline, they broke the reading. Where a
        note stands still decides which paragraph it follows, and an editor's
        note quotes the phrase it is about. The words around a note are
        `_english`'s; a note's own are an entity description's (`_note_words`)."""
        from .translation import INLINE_NOTE
        out, pos = [], 0
        for m in INLINE_NOTE.finditer(en):
            out.append(self._english(en[pos:m.start()], forms).rstrip())
            kind, lemma, words = m.group(1), m.group(2), m.group(3)
            cls, who, title = {
                "Tr.": ("tn", "Tr.", "The translator's note — a model's, as the "
                                     "English is"),
                "Ed.": ("ed", "Ed.", "The editor's note"),
                "Ed?": ("ed proposed", "Ed.", "An editor's note a model drafted, "
                                              "not yet the editor's"),
            }[kind]
            quoted = (f'<span class="inote-lemma">“{escape(lemma)}”</span> '
                      if lemma else "")
            self.held_notes.append(
                f'<span class="inote {cls}" title="{escape(title)}">'
                f'<span class="inote-who">{who}</span> {quoted}'
                f'{self._note_words(words)}</span>')
            pos = m.end()
        out.append(self._english(en[pos:], forms))
        return "".join(out)

    def _notes_after(self, block: bool = True) -> str:
        """The notes `_english_noted` held for this paragraph, set after it, and
        cleared. A block's go below it; an inline piece's (a cell, a head) after
        it on the line."""
        if not self.held_notes:
            return ""
        notes, self.held_notes = self.held_notes, []
        if block:
            return '<div class="inotes">' + "".join(
                f"<p>{n}</p>" for n in notes) + "</div>"
        return '<span class="inotes">' + " ".join(notes) + "</span>"

    def _note_words(self, words: str) -> str:
        """An inline note's words, set as an entity's description is
        (`edition_ui.inline_html`): escaped, then `[[class:slug]]`, `*em*`,
        `[text](url)` and the rest of that closed set. **Its links are explicit,
        never the alias rule's**: a note names its referent, which is easier to
        check, less brittle and louder when wrong, and `translation check` refuses
        a `[[…]]` the store does not hold."""
        from .edition_ui import inline_html
        from .entities import WIKILINK
        self.refs += WIKILINK.findall(words)
        return inline_html(words, self.entity_store or {}, self.base)

    def _english_plain(self, seg: str, forms: list[str]) -> str:
        """A stretch of English with no entity link in it, escaped, each Chukchi
        form followed by its counterpart (`_counterpart`) where the page sets one."""
        text = escape(seg)
        if forms:
            # A form is a whole token: not inside a longer word, and an English
            # possessive after it stays on it ("Ку́ркыl’s ⟨Kuˊrkɪl⟩").
            alt = "|".join(re.escape(escape(f)) for f in forms)
            pat = re.compile(rf"(?<![\w\u0300-\u036f])({alt})(?![\w\u0300-\u036f])((?:’|')s\b)?")
            text = pat.sub(lambda m: self._english_form(html_unescape(m.group(1)))
                           + (m.group(2) or "")
                           + (self._counterpart(html_unescape(m.group(1)))
                              if self.counterparts else ""), text)
        return text

    def _english_form(self, form: str) -> str:
        """A Chukchi form the English keeps verbatim, set as the source sets it:
        a link to its lexicon card where it has one (`_tier1`'s `a.lex`), else the
        form's span. The English copy was plain text, so the same word was crimson
        in the Russian and unmarked an inch away in the English. Not counted in
        `self.forms`: the source's occurrence is the one the lexicon counts."""
        title = escape(_lang_title("ckt"))
        key = self.stem(unicodedata.normalize("NFD", form))
        if self.known is not None and key in self.known and not self.in_head:
            return (f'<a class="tier1 lex" lang="ckt" '
                    f'href="{self.base}/{addresses.lexicon(key)}" '
                    f'data-key="{escape(key)}" title="{title}">{escape(form)}</a>')
        return f'<span class="tier1" lang="ckt" title="{title}">{escape(form)}</span>'

    def _english_links(self, en: str) -> tuple[str, list[tuple[int, int, dict]]]:
        """The English with its entity markers reduced to their words, and
        `(start, end, mention)` for each, in order.

        **The link is the source's, carried across** (the editor, 2026-12-24): a
        marker `{{таньгинскій|the Taˊn˙ñɪn lad}}` names one of the block's
        mentions by its printed words (`translation.MARK`), and the English words
        it wraps take that `<rs>`'s identity and rank as the source holds them
        now. The English is never matched against the alias store: a link that
        had to be found twice, once in each language, could be found once only.
        A marker naming no mention still left renders as its words."""
        from .translation import MARK
        out, spans, pos = [], [], 0
        for m in MARK.finditer(en):
            out.append(en[pos:m.start()])
            start = sum(len(s) for s in out)
            words = m.group(2)
            out.append(words)
            printed = unicodedata.normalize("NFD", " ".join(m.group(1).split()))
            left = self.unit_mentions[self.mention_at:]
            hit = next((i for i, x in enumerate(left) if x["printed"] == printed), None)
            if hit is not None:
                spans.append((start, start + len(words), left[hit]))
                self.mention_at += hit + 1
            pos = m.end()
        out.append(en[pos:])
        return "".join(out), spans

    def _english(self, en: str, forms: list[str] = ()) -> str:
        """The English, escaped, with each raised note marker linked to its note,
        as the source's own markers are (`el_ref`), each entity link the source
        carries set over the words its marker wraps (`_english_links`), and each
        Chukchi form followed by its counterpart."""
        en, links = self._english_links(unicodedata.normalize("NFD", en))
        parts, pos = [], 0
        for start, end, mention in links:
            parts.append(self._english_plain(en[pos:start], forms))
            seg, ref = en[start:end], mention["ref"]
            cls, why = _rank_marks(mention)
            self.tabindex += 1
            self.refs.append(ref)
            parts.append(
                f'<a class="rs ent{cls}" tabindex="{self.tabindex}" '
                f'href="{escape(f"{self.base}/{addresses.entity(ref)}")}" '
                f'data-ref="{escape(ref)}" data-type="" '
                f'title="{escape(why)}">{escape(seg)}</a>')
            # A Chukchi form that is also a name keeps its counterpart, set
            # after the link rather than inside it: no anchor inside an anchor.
            if seg in forms and self.counterparts:
                parts.append(self._counterpart(seg))
            pos = end
        parts.append(self._english_plain(en[pos:], forms))
        text = "".join(parts)
        out = []
        for ch in text.replace("\n", "<br>"):
            n = NOTE_DIGITS.get(ch)
            out.append(f'<a class="noteref" href="#note-{n}" data-note="{n}" '
                       f'role="doc-noteref">{ch}</a>' if n else ch)
        return "".join(out)

    def _printed_head(self, p) -> bool:
        """Is `p` the keyed head line of a milestone that heads in English?"""
        for prev in p.itersiblings(preceding=True):
            if not isinstance(prev.tag, str):
                continue
            if etree.QName(prev).localname != "milestone":
                return False
            if (self.titles.get(prev.get("n") or "") or {}).get("title_en"):
                return True
        return False

    def el_gap(self, el) -> str:
        """Printed matter this edition does not transcribe, said so where it stands.

        The 1900 *Materials* sets each Section I text in Chukchi above its
        Russian, and the Chukchi is not read (the editor, 2026-11-16). A page
        that showed only the Russian would read as though nothing stood there.
        """
        # Neutral on purpose: `<gap>` records how much and why, not what language
        # stands there, and a renderer naming one would be asserting it.
        n = el.get("quantity") or ""
        what = el.get("reason") or "omitted"
        unit = "column" if el.get("unit") == "column" else "line"
        lines = (("a printed column" if unit == "column" and n == "1"
                  else f"{n} printed {unit}{'' if n == '1' else 's'}") if n
                 else "printed text")
        return (f'<p class="gap"><span class="gap-what">{escape(lines.capitalize())} '
                f'{escape(what)} here</span> — <a href="#" data-scan="{escape(self.ref)}">'
                f'see the scan</a></p>')

    def el_ab(self, el) -> str:
        """A plain block. The *Materials*' commentary note stands in one
        (`generate`), and renders as the note it holds."""
        if any(isinstance(k.tag, str) for k in el):
            return self.blocks(el)
        return f"<p>{self.inline(el)}</p>"

    def el_quote(self, el) -> str:
        # `type="indirect"`: another author's matter in Bogoras's words
        # (`rulings/blocks.md`'s `paraphrase`), set off as the print sets it but
        # marked, so it is never taken for the source's own.
        if el.get("type") == "indirect":
            return f'<blockquote class="indirect">{self.blocks(el)}</blockquote>'
        return f"<blockquote>{self.blocks(el)}</blockquote>"

    def el_head(self, el) -> str:
        return f"<h3>{self.patch_unit(el, self.head_inline(el))}</h3>"

    def el_milestone(self, el) -> str:
        # A milestone is a boundary, not a container — TEI's answer to a heading
        # in a text with no divisions keyed. It carries no text by design: the
        # words are in `edition/toc.json` under the id `@n` names, and putting them
        # on the page is this module's job rather than the page file's. A page
        # that repeated the title would be a second copy of it, free to drift.
        #
        # The id is the fallback and not the label. `chVII.13` on a reading page
        # is visibly not a heading, which is the right way for a milestone whose
        # entry has gone missing to fail — a plausible-looking heading built from
        # a slug would not be.
        # **The number is the book's own and the rest is not invented.** 23 of the
        # ToC's 316 entries carry a printed `number` and they are exactly the
        # chapters; the 290 sections and subsections print none. Composing one for
        # them — `VI.2` for the second subsection of chapter VI — would be a
        # numeral this book never sets, arriving in the one place a reader would
        # cite. So a chapter is numbered and a section is not, which is what the
        # page does.
        #
        # Number and title are separate spans, and the punctuation between them is
        # the stylesheet's. The print sets `XI. — GAMES.`; whether the reading view
        # reproduces that or sets the numeral apart is typography, and typography
        # made of `::after` can change without touching what the page asserts.
        n = el.get("n") or ""
        unit = el.get("unit") or ""
        if (self.titles.get(n) or {}).get("title_en"):
            # **A ToC that carries English heads its section in English**, and the
            # page's own printed line — which `generate` keeps when the ToC's
            # title is a model's reading — renders after it as the source
            # (`el_p`), behind the reader's toggle. So the heading is set here
            # even where the page prints one.
            return self.milestone_heading(el)
        if _leads_a_block(el):
            # **The page already prints this one, so nothing is printed here.**
            # The book sets its deeper heads run-in — `SEAL-HUNTING. — The
            # Maritime Chukchee support themselves …` — and the generator marks
            # that head as `<label>` where it stands. Emitting a block heading too
            # would set the same heading twice, once from the page and once from
            # the ToC. So this is an anchor: the boundary is still in the document
            # and still linkable, and the words stay the ones the compositor set.
            frag = self._fragment(n)
            # A head the page prints on a line of its own with a note marker is
            # set as an `<h2>` by `el_p`, which carries the link itself.
            nxt = _block_after(el)
            link = ("" if nxt is not None and _head_only(nxt) is el
                    else _head_link(frag))
            return (self._legacy(n, frag) + link
                    + f'<span class="milestone anchor {escape(unit)}" id="{escape(frag)}"></span>')
        return self.milestone_heading(el)

    def _fragment(self, n: str) -> str:
        """The id a heading carries: its readable fragment where the ToC gives one
        (`chapters.fragments`), else the toc id, which is also how a collision
        the gate reports degrades."""
        return (self.titles.get(n) or {}).get("fragment") or n

    @staticmethod
    def _legacy(n: str, frag: str) -> str:
        """**The toc id, kept as an empty anchor before the heading.** `#chXII.3`
        links already out in the world land here without a script, and the chapter
        split (`_split_at`) and the contents tracker in `edition.js` still find the
        heading by the id they always read. Nothing where the two are one id."""
        if not n or frag == n:
            return ""
        return f'<span class="milestone legacy" id="{escape(n)}"></span>'

    def milestone_heading(self, el, marks: str = "", anchored: bool = False) -> str:
        """The block head a milestone names, off the ToC. `marks` is a footnote
        marker the print sets on it; `anchored` says the milestone already emitted
        the id, which is the case when the head is `_head_only`'s paragraph."""
        n = el.get("n") or ""
        unit = el.get("unit") or ""
        frag = self._fragment(n)
        id_attr = "" if anchored else f' id="{escape(frag)}"'
        legacy = "" if anchored else self._legacy(n, frag)
        link = _head_link(frag)
        label = self.titles.get(n) or {}
        if not label:
            # The id, unstyled, when the ToC has no such entry. Visibly not a
            # heading — which is how a milestone whose entry went missing should
            # fail, a plausible one built out of a slug being the failure this
            # project is arranged against.
            return (f'<h2 class="milestone {escape(unit)}"{id_attr}>{link}'
                    f'{escape(n)}{marks}</h2>')
        num = (
            f'<span class="milestone-n">{escape(label["number"])}</span>'
            if label.get("number")
            else ""
        )
        supplied = re.fullmatch(r"\[.+\]", (label.get("title") or "").strip())
        if num and el.get("type") == "number" and not supplied:
            # **Placed on the printed number line, its title not joining** (the
            # *Materials*' «Разсказъ.» against the page's «Разсказъ (буквально:
            # правдивая вѣсть).»): the page's own lines carry the title, with
            # their own English, so the head is the number alone, as printed.
            # Setting the ToC's title too put two titles over one text. **Except a
            # title the ToC supplies in brackets** (No. 100's «[Пять братьевъ]»):
            # the page prints none, so it repeats nothing and is the only one.
            return (f'{legacy}<h2 class="milestone {escape(unit)} number-only"'
                    f'{id_attr}>{link}{num}{marks}</h2>')
        # The English where the ToC carries it, marked as English: it is the
        # edition's translation (`#llm`), and the printed title is the source.
        title, lang = ((label["title_en"], ' lang="en"') if label.get("title_en")
                       else (label["title"], ""))
        return (
            f'{legacy}<h2 class="milestone {escape(unit)}"{id_attr}>{link}{num}'
            f'<span class="milestone-t"{lang}>{escape(title)}{marks}</span></h2>'
        )

    def el_list(self, el) -> str:
        kind = el.get("type") or ""
        items = "".join(
            self.element(k)
            for k in el
            if isinstance(k.tag, str)
            and etree.QName(k).localname in ("item", "head", "label")
        )
        tag = "ol" if any(k.get("n") for k in el) else "ul"
        return f'<{tag} class="list-{escape(kind)}">{items}</{tag}>'

    def el_item(self, el) -> str:
        n = el.get("n")
        val = f' value="{escape(n)}"' if n and n.isdigit() else ""
        return f"<li{val}>{self.patch_unit(el, self.inline(el))}</li>"

    def el_label(self, el) -> str:
        """A gloss list's term, or a heading the compositor ran into its paragraph.

        Two things share the element because TEI's `<label>` is both, and the
        parent tells them apart: in a `<list>` it is the term half of an entry and
        renders as one, and in running prose it is the run-in head the ToC join
        marked, which sets as the milestone beside it says. Branching on the
        parent rather than adding a `@type` keeps the page free of a distinction
        the tree already makes.
        """
        parent = el.getparent()
        if parent is not None and etree.QName(parent).localname == "list":
            return f'<li class="label">{self.inline(el)}</li>'
        cls = "runin runin-title" if _set_in_title_case(el) else "runin"
        return f'<span class="{cls}">{self.head_inline(el)}</span>'

    def el_table(self, el) -> str:
        """A table, and **its `<head>` as the caption**.

        The head used to be dropped: this filtered its children to `row` and
        nothing else, so a `<head>` on a table validated, sat in the file, and
        rendered as nothing. `el_list` had always kept its own. 1-359 is where
        it showed — seven tables whose only titles are their heads, so the page
        rendered as seven untitled grids and the markup said otherwise with no
        error anywhere between them.

        `<caption>` rather than a heading above the table, because that is what
        HTML has for exactly this and it stays attached when the table scrolls.
        It must be the table's first child, which is why the head is emitted
        ahead of the rows rather than in document order.

        **Nothing is filtered out.** The schema ends `<table>` with
        `model.divBottom`, so a `<trailer>` is legal there and would have gone
        the same way the head did. `element()` already promises that an element
        it does not know keeps its text; a filter here defeated that promise
        before the fallback could run, which is what made the loss silent. So
        every child is rendered — head as the caption, rows inside the table,
        and anything else after it, since HTML admits no other element between
        `<table>` and `<tr>`.
        """
        head, rows, after = [], [], []
        for k in el:
            if not isinstance(k.tag, str):
                continue
            name = etree.QName(k).localname
            if name == "head":
                head.append(f"<caption>{self.inline(k)}</caption>")
            elif name == "row":
                rows.append((k.get("role") == "label", self.element(k)))
            else:
                after.append(self.element(k))
        # **The column headings the patch marked lead as `<thead>`**: the rows
        # a structure patch sets `role="label"` before the first row of data.
        # A label row further down (a table restarting its columns) stays in
        # place; its cells are `<th>` either way (`el_row`).
        n = next((i for i, (label, _) in enumerate(rows) if not label), len(rows))
        thead = "".join(h for _, h in rows[:n])
        body = "".join(h for _, h in rows[n:])
        grid = (f"<thead>{thead}</thead><tbody>{body}</tbody>" if thead else body)
        return (f'<table class="text">{''.join(head)}{grid}</table>'
                f"{''.join(after)}")

    def el_sp(self, el) -> str:
        """A speech in a dialogue (a structure patch's): the speaker run in, as
        the print sets the name at the head of the line."""
        who = "".join(self.element(k) for k in el if isinstance(k.tag, str)
                      and etree.QName(k).localname == "speaker")
        said = "".join(self.inline(k) for k in el if isinstance(k.tag, str)
                       and etree.QName(k).localname != "speaker")
        return f'<p class="sp">{who} {said}</p>'

    def el_speaker(self, el) -> str:
        return f'<span class="speaker">{self.inline(el)}</span>'

    def el_lg(self, el) -> str:
        """Verse, a line to a line, as the print breaks it; an interlinear text
        (`@type="interlinear"`) a column to a source word, its glosses under it."""
        if el.get("type") == "interlinear" and (cols := _interlinear(el)) is not None:
            out = []
            for src, glosses in cols:
                under = "".join(f'<span class="il-gloss">{self.inline(g)}</span>'
                                for g in glosses)
                out.append(f'<span class="il-col"><span class="il-src">'
                           f'{self.inline(src)}</span>{under}</span>')
            return f'<div class="lg interlinear">{"".join(out)}</div>'
        lines = "".join(self.element(k) for k in el if isinstance(k.tag, str))
        return f'<div class="lg">{lines}</div>'

    def el_l(self, el) -> str:
        return f'<span class="l">{self.patch_unit(el, self.inline(el))}</span>'

    def el_trailer(self, el) -> str:
        return f'<p class="trailer">{self.inline(el)}</p>'

    def el_closer(self, el) -> str:
        """What a preface closes with (a structure patch's: `1-016`, Salemann's
        name and the month): each part a block of its own, with its English."""
        return ('<div class="closer">'
                + "".join(self.element(k) for k in el if isinstance(k.tag, str))
                + "</div>")

    def el_signed(self, el) -> str:
        return (f'<div class="signed">'
                f'{self.translated(el, self.inline(el), block=True)}</div>')

    def el_dateline(self, el) -> str:
        return (f'<div class="dateline">'
                f'{self.translated(el, self.inline(el), block=True)}</div>')

    def el_row(self, el) -> str:
        """A row; **a `role="label"` row is the table's column headings**, as
        the structure-patcher contract writes them, so each of its cells is a
        `<th>`. It used to be read off the cell alone, which the patches never
        mark, and every heading row rendered as data."""
        heads = el.get("role") == "label"
        cells = "".join(
            self.el_cell(c, heads)
            for c in el
            if isinstance(c.tag, str) and etree.QName(c).localname == "cell"
        )
        return f"<tr>{cells}</tr>"

    def el_cell(self, el, heads: bool = False) -> str:
        # TEI spells the spans `@cols`/`@rows`; HTML spells them `colspan`/
        # `rowspan`. Dropped, a cell the print runs across the measure — 1-359's
        # "Cape Alutorsky, Cape Anannon", which has no Russian equivalent —
        # renders in the first column and silently misaligns the row.
        heads = heads or el.get("role") == "label"
        tag = "th" if heads else "td"
        span = "".join(
            f' {html_attr}="{escape(v)}"'
            for tei_attr, html_attr in (("cols", "colspan"), ("rows", "rowspan"))
            if (v := el.get(tei_attr)) and v.isdigit()
        )
        # A term the print sets in under the one above it (`3-004`'s kinship
        # terms): the patch says so with `@rend="indent"`, and the stylesheet
        # draws it. Dropped, the hierarchy the column shows was lost.
        indent = ' class="indent"' if "indent" in (el.get("rend") or "").split() else ""
        return f"<{tag}{span}{indent}>{self.patch_unit(el, self.inline(el))}</{tag}>"

    def el_pb(self, el) -> str:
        """Nothing in the text. The folio is reported in `render`'s `folio` and
        the page navigation prints it beside the scan ref.

        **It used to be a `float:right` span in the margin, and a float in the
        running text is what it could not go on being.** A figure floated to the
        head of a page tucked in beside it and shouldered it out of the corner,
        and the fix is not to make the two floats negotiate: a folio is not part
        of the prose, it identifies the page, and the place a reader looks for
        page identity is the navigation that already carries the scan ref. One
        row now says which page this is, in both of the numbering systems that
        name it, and `CLAUDE.md`'s rule that neither is derivable from the other
        is exactly why it wants both at once.
        """
        return ""

    def blocks(self, parent) -> str:
        """The blocks of `parent`, each **band a model set framed as proposed**
        (`_proposed_band`): a patch's elements in one frame, a block ruling's in
        one each. A comment inside a band stays inside it, so a flag between two
        rows of one table does not cut the table's frame in two."""
        out: list[str] = []
        band: list[str] = []
        held: str | None = None

        def close() -> None:
            nonlocal band, held
            if held is not None:
                out.append(_band_wrap(held, band))
            band, held = [], None

        for kid in parent:
            if not isinstance(kid.tag, str):
                if kid.tag is etree.Comment:
                    (band if held is not None else out).append(self.comment(kid))
                continue
            key = _proposed_band(kid)
            if key != held or not key:
                close()
            # A block is where a citation's reach ends: the authority that owns
            # a plate is named in the same sentence as the plate, never in the
            # paragraph above it.
            self.seen = ""
            if key is None:
                out.append(self.element(kid))
            else:
                band.append(self.element(kid))
                held = key
        close()
        return "\n".join(x for x in out if x)


def caption(tei: str, ref: str, root: Path, base: str = BASE,
            known: set[str] | None = None, glosses: dict[str, str] | None = None) -> str:
    """A plate's caption (`generate.captions_marked`) to HTML, as a page's own is."""
    from .marks import stem
    r = Renderer(ref, base=base)
    r.known, r.glosses, r.in_figdesc = known, glosses or {}, True
    r.stem = lambda t: stem(t, root)
    return r.inline(etree.fromstring(f'<figDesc xmlns="{TEI_NS}">{tei}</figDesc>'))


def render(path: Path, titles: dict[str, dict] | None = None,
           base: str = BASE, flags: bool = True,
           translations: dict[str, str] | None = None,
           text_root: Path | None = None,
           known: set[str] | None = None,
           counterparts=None, entity_store=None,
           glosses: dict[str, str] | None = None) -> dict:
    """One page of `tei/` → `{html, notes, refs, figures, folio, ok}`.

    `flags=False` leaves out the comments `Renderer.comment` shows, which is what
    a static site asks for.

    A page that will not parse returns `ok: False` and says why, rather than
    raising: the reader is a view over a store that is still being written, and
    one bad file should cost that page and not the server.
    """
    try:
        root = etree.parse(str(path)).getroot()
    except (OSError, etree.XMLSyntaxError) as e:
        return {
            "ok": False,
            "why": str(e),
            "html": "",
            "notes": [],
            "refs": [],
            "forms": [],
            "figures": [],
            "figrefs": [],
            "folio": None,
        }
    body = root.find(f".//{{{TEI_NS}}}body")
    if body is None:
        return {
            "ok": False,
            "why": "no <body>",
            "html": "",
            "notes": [],
            "refs": [],
            "forms": [],
            "figures": [],
            "figrefs": [],
            "folio": None,
        }
    ref = ref_in(path.stem)
    r = Renderer(ref, titles=titles, base=base)
    r.flags = flags
    r.translations = translations
    r.translated_n = 0
    r.counterparts = counterparts
    r.entity_store = entity_store
    r.known = known
    r.glosses = glosses or {}
    if text_root is not None:
        from .marks import stem
        r.stem = lambda t: stem(t, text_root)
    for tr in body.iter(f"{{{TEI_NS}}}transpose"):
        order = [(ptr.get("target") or "").lstrip("#")
                 for ptr in tr.iter(f"{{{TEI_NS}}}ptr")]
        if len(order) == 2 and all(order):
            read_first, printed_first = order
            r.transposed.update({read_first: printed_first, printed_first: read_first})
            r.printed_first.add(printed_first)
    r.transposed_segs = {seg.get(XML_ID): seg for seg in body.iter(f"{{{TEI_NS}}}seg")
                         if seg.get(XML_ID) in r.transposed}
    r.opens = page_opens(body)
    r.page_first = first_flow(body)
    html = r.blocks(body)
    pb = body.find(f".//{{{TEI_NS}}}pb")
    return {
        "ok": True,
        "why": "",
        "html": html,
        # The book's notes, then the editor's errata, lettered, after them.
        "notes": r.notes + [{**e, "i": len(r.notes) + k}
                            for k, e in enumerate(r.errata, 1)],
        "refs": sorted(set(r.refs)),
        "forms": sorted(set(r.forms)),
        "figures": r.figures,
        "figrefs": r.figrefs,
        "folio": (pb.get("n") if pb is not None else None),
        # Blocks set with their English: what puts the translation's notice
        # on a view, which carries it exactly where it shows a translation.
        "translated": r.translated_n,
        # The page's text is a model's reading nobody has reviewed (`readings`).
        "unreviewed": body.get("resp") == "#llm",
        # Its layout is: a model set what is a paragraph, a heading, a note.
        "unreviewed_zones": body.getparent().get("resp") == "#llm",
        # A picture's place or its caption is.
        "unreviewed_figures": any(f.get("resp") == "#llm"
                                  for f in body.iter("{*}figure")),
    }
