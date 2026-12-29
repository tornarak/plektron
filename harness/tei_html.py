"""The edition's TEI, rendered as the reader's page.

A main column of text, and beside it a stack of cards a click fills: the entity a link
names, the lexicon form, the map, the scan. Nothing here writes anything.

The audit view (the default: unratified spans and rule-applied links marked, editorial
comments as flags) and **reader view** are the same HTML with a class on the root, so
neither can show something the other lacks.

**Crops are computed, never cut** (`crop_style`), so nothing on disk has to be kept in
step with the ALTO.

This module decides nothing. Every judgement it renders is a store's, joined into the
file by `tei generate`; where the file says a thing is unresolved, this says so too.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from html import escape
from html import unescape as html_unescape
from pathlib import Path
from types import MappingProxyType

from lxml import etree

from . import addresses, figrefs
from .edition_ui import BASE
from .langs import LANGS, is_tier1
from .langs import base as langs_base
from .langs import name as lang_name
from .layout import DEFAULT_LANG, native_langs, page_files, ref_of, stem_for
from .ns import TEI_NS, XML_ID, XML_LANG
from .refs import norm_ref, ref_in
from .seam import OPENS_MEANS, part_bearer
from .state import NOTE_MARKERS
from .tei_text import reads

#: A raised note marker → the note's number, for the English, whose markers are
#: plain characters a translator copied rather than `<ref>`s a rule marked.
NOTE_DIGITS = {m: str(i) for i, m in enumerate(NOTE_MARKERS)}

_TAGS = re.compile(r"<[^>]+>")
#: A block with no native form in it (`_native_forms`).
_NO_FORMS: Mapping[str, str] = MappingProxyType({})


def _lang_attr(lang: str) -> str:
    """` lang="ckt"`, or nothing at all where no language is known: `lang=""` would claim
    that the element has none."""
    return f' lang="{escape(lang)}"' if lang else ""


#: Elements that may sit between a milestone and the block whose head it names, without
#: being that block: a figure stands where it fitted on the leaf, a `<pb/>` at its edge.
_FLOATS = ("figure", "pb")


def _block_after(el):
    """The first sibling after `el` that could carry the printed head, floats
    (`_FLOATS`) stepped over."""
    for nxt in el.itersiblings():
        # Comments and processing instructions have a callable `tag`.
        if not isinstance(nxt.tag, str):
            continue
        if etree.QName(nxt).localname in _FLOATS:
            continue
        return nxt
    return None


def _head_link(frag: str) -> str:
    """The `#` a reader copies a heading's address from. A run-in head's link stands
    *before* its anchor span, which keeps the span the paragraph's immediate
    predecessor for `.milestone + p`."""
    return (f'<a class="head-link" href="#{escape(frag)}" '
            f'aria-label="Link to this section">#</a>')


def _leads_a_block(el) -> bool:
    """Does the block after this milestone open with the printed head?

    **Evidence, not level**: a `<label>` at the front of the next block is the generator
    saying it found the head there. Never infer run-in from the ToC depth, which would
    set twice a chapter head the compositor ran into its first paragraph. Depth governs
    only how each level sets.

    "Next" steps over floats: on `1-242` Fig. 103 stands between the milestone and
    `<p><label>KETTLE.</label> — …`.

    **Several milestones can stand before one block, and the labels answer from the
    last one up.** `3-148` prints `WARS. Seventeenth Century Wars. — Soon after …`, two
    milestones and two labels, both run-in. Before `SEAL-HUNTING.` stand three
    milestones and one label, and only the last is run-in.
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
    <ref type="note">`, because the marker needs somewhere to stand. These are block
    heads with a note (`3-146`, `2-226`), not heads run into a paragraph.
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

    A note's back link targets `#ref-N`, the id `el_ref` puts on the first marker of
    note N. In a translated block that is the source's, which the toggle hides, so where
    the English sets the same marker the id moves to it. A marker the English lacks
    keeps its id where it is.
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


def _is_tier1(el, native: frozenset[str]) -> bool:
    """Does this span hold a form the lexicon keys?

    A judged span says so by its `xml:lang` (`langs.is_tier1`). An unjudged one is the generator's
    handle, a lang-less element carrying `@index`, which `tier1_terms` put there off
    adjudicated ground truth. Its glyphs are as settled as a ruled span's, and the
    lexicon does not key on language.

    The discriminator is `@index`, never "has no language": the detector fires on a
    German diaeresis (`Döring`) exactly as on a Chukchee form.
    """
    lang = el.get(XML_LANG)
    if lang is not None:
        return is_tier1(lang, native)
    return el.get("index") is not None


#: Blocks that are not the prose flow, and so do not decide how the page opens: the page
#: break, a figure (the paragraph under it may carry over from the page before), and a
#: `<gap>`, the untranscribed stream of a parallel text. What continues there is the
#: translation under it, which is the stream `generate`'s `zone-opens` describes.
_NOT_FLOW = {"pb", "figure", "gap"}


def first_flow(body):
    """The first element of `<body>` that is part of the prose flow, or None. A heading
    counts, since a head *is* a break; a figure does not (`_NOT_FLOW`)."""
    for el in body:
        if isinstance(el.tag, str) and etree.QName(el).localname not in _NOT_FLOW:
            return el
    return None


def page_opens(body) -> str:
    """`fresh`, `continued` or `unwitnessed` — does a paragraph *begin* on this page?

    Three witnesses, the first that speaks answering:

    1. `@part`/`@prev` on the page's first flow element, which the generator writes
       from the agreed witnesses or a ruling. `F`/`M`/`@prev` means the element began
       earlier; `I` means it begins here. **Absence is not `I`**: a closed gap and an
       unwritten seam both leave the attribute off, so absence falls through.
    2. `<!-- opens: … -->`, the first line's indent as `zones opens` measured it off
       the raster.
    3. `<!-- zone-opens: … -->`, off the keyed zone label: `MainZone-Continued` or not.

    `ruling answer page_join` rules a disagreement; deciding one is not a renderer's business. Where
    none speaks, `unwitnessed`, which the stylesheet sets flush, because most pages
    continue and an indent claims a break the print may not have.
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
    # `no witness`, a leaf opening on a heading, is absent from `OPENS_MEANS` on purpose
    # and falls through.
    if (v := OPENS_MEANS.get(seen.get("reader", ""))) is not None:
        return v
    if (v := seen.get("zones")) in ("fresh", "continued"):
        return v
    return "unwitnessed"


def strip_tags(html: str) -> str:
    """The text of a rendered fragment, for building a key out of it: a Tier-1 span can
    carry `<unclear>` inside."""
    return " ".join(_TAGS.sub("", html).split())



#: What each rank means to a reader. The two a human settled are quiet; the two in
#: `UNSETTLED` are marked, so that unfinished work looks unfinished.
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
    `(None, "absent")` where no page has been generated."""
    page = page_path(ref, root)
    if page.exists():
        return page, "edition"
    return None, "absent"


def readable(root: Path = Path(".")) -> list[str]:
    """Every page of the edition, in scan order: what is in `tei/`."""
    return _sorted_refs(_refs_in(root / "tei", root))


def exempt(root: Path = Path(".")) -> list[str]:
    """Pages a human ruled not a text page, in scan order.

    `dispatch.py` refuses them for every reading track, so none will ever have a `tei/`
    page, and the edition must list them itself or silently lose every plate, foldout
    and piece of front matter.

    **The ruling and the kind are the zone track's** (`zones.LEAF_KINDS`), written by a
    human in `zones edit`. Never derive the kind here from other stores (figure boxes,
    `edition/runs.json`, `edition/page-img/`). `leaf_kind` reports which.
    """
    from .zones import LEAF_KINDS, load_splits

    return _sorted_refs(
        r for r, split in load_splits(root).items() if split in LEAF_KINDS
    )


def leaf_kind(ref: str, root: Path = Path(".")) -> str:
    """What a human ruled this leaf, or `""` for a page still in the tracks, which is
    not a kind: an unmarked page is not a leaf at all."""
    from .zones import LEAF_KINDS, load_splits

    marked = load_splits(root).get(norm_ref(ref), "")
    return marked if marked in LEAF_KINDS else ""


def crop_style(
    box: tuple[int, int, int, int], size: tuple[int, int], pad: int = 12
) -> dict:
    """The CSS placing one box of a page raster inside a clipping frame.

    **Every number is a ratio.** A fixed pixel width would cut off the right-hand end in
    any narrower panel. Percentages resolve against the frame, whose own `aspect-ratio`
    keeps the two axes in the source's proportion at any size.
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
    `<seg corresp>`s that point at it, in the order the page sets them. A gloss may come
    in two pieces, on two printed lines (`3-135`), both pointing at the one word.

    None where the lines are not wholly segs: columns would drop the text outside one,
    so the `<lg>` renders as plain lines and loses only the alignment."""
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

    `und` and `mul` are not languages and are said as what they are. A name the table
    glosses (`Evenki (the book's “Tungus”)`) keeps its gloss after the phrase."""
    if langs_base(tag) == "und":
        return "language undetermined"
    if langs_base(tag) == "mul":
        return "text in several languages"
    full = lang_name(tag)
    head, sep, rest = full.partition(" (")
    return f"{head}-language text" + (f" ({rest}" if sep else "")


def _proposed_band(el) -> str | None:
    """The band a model set this block in, or None for a block nobody proposed.

    Two stores put `#llm` on a block. A structure patch (`ruling patch`) stamps it, with
    `@source`, on every top-level element it lays out, and the patch's path is the key
    they share. A `rulings/band` row stamps the one element it writes (for a
    heading, the `<label>` inside the `<p>`). Its key is `""`, which `blocks` never
    joins to the block before it, so two rulings in a row stay two."""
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
        what = "a model ruled what kind of block this is (rulings/band)"
    return (f'<div class="proposed-band" title="proposed — {escape(what)}; '
            f'not yet checked">' + "\n".join(x for x in html if x) + "</div>")


class Renderer:
    """One page's TEI to HTML. `notes` and `refs` come out alongside the markup: the note
    bodies for the foot of the page, and the entity ids it may be asked for cards of."""

    def __init__(
        self, ref: str, tabindex_offset: int = 2, titles: dict[str, dict] | None = None,
        base: str = BASE,
    ):
        self.ref = ref
        #: Where the reading view is mounted, which every link in the body names: the
        #: browser tools share one server, so a bare `/entity/…` would miss it.
        self.base = base
        self.tabindex = tabindex_offset
        #: `{source digest: English}` for a text that keeps a translation store
        #: (`translation.lookup`), None for one that keeps none. `render` sets it,
        #: and the caller's cache names the file among its inputs, as for `titles`.
        self.translations: dict[str, str] | None = None
        #: `{source digest: the editor's notes on that block}` (`editorial.of_page`), each
        #: taken out as the block it is on is set.
        self.block_notes: dict[str, list] = {}
        #: Blocks rendered with their English, for the view's notice.
        self.translated_n = 0
        #: `form -> counterpart.reading` (plus `href`), what the English sets beside
        #: a Chukchi form: its spelling in the other text, `#mz`. None shows none.
        self.counterparts = None
        #: The book's native languages (`layout.native_langs`). With no book given, all
        #: but English.
        self.native = frozenset(LANGS) - {DEFAULT_LANG}
        #: Forms whose counterpart this page has set already: once a page.
        self.cp_shown: set[str] = set()
        #: The encyclopedia, for an inline note's `[[class:slug]]` links, set as an
        #: entry's description sets them (`edition_ui.inline_html`). None: unlinked.
        self.entity_store = None
        #: `{form: one line}` out of `rulings/dictionary` (`rulings.gloss_line`), shown on
        #: a form's or a phrase's hover. The caller's cache names the table.
        self.glosses: dict[str, str] = {}
        #: The numbers of the commentary notes that have taken their id, since the last
        #: milestone or «Примѣчанія» heading.
        self.commented: set[str] = set()
        #: `{reference: the note it means}`, this page's rows of `rulings/reference_here`.
        self.means: dict[str, str] = {}
        #: Inside an erratum's printed reading, whose references are not the text's.
        self.in_sic = False
        #: Notes `_english_noted` took out of the paragraph it is setting, for
        #: `_notes_after` to set below it.
        self.held_notes: list[str] = []
        #: The block being set in English: its source's entity links
        #: (`translation.mentions`) that no marker of the English has taken yet.
        self.unit_mentions: list[dict] = []
        #: The text's `marks.stem`, which a lexicon link is keyed by; the identity
        #: where `render` was given no root to read the text's config from.
        self.stem = lambda t: t
        #: The form without its Russian case, for the English (`translation.plain`).
        self.plain = lambda t: ""
        #: The forms the lexicon has a card for (`stores.lexicon_addresses`); a
        #: Tier-1 span outside it renders unlinked. None links every span.
        self.known: set[str] | None = None
        #: `{toc id: {number, title}}`, what a `<milestone n>` is displayed as.
        #: Passed in, never read here, so the caller's cache can name `edition/toc.json`
        #: among its inputs and not serve a stale heading.
        self.titles = titles or {}
        #: Whether a comment renders as a flag. `render` sets it.
        self.flags = True
        self.notes: list[dict] = []
        #: The page's errata, lettered, for the foot after the book's own notes.
        self.errata: list[dict] = []
        #: `{seg @xml:id: its partner's}` for each pair a `<listTranspose>` reorders
        #: (`rulings/line_swap`), the segments by id, and the ids the print
        #: sets first, which carry the lettered note. `render` fills them.
        self.transposed: dict[str, str] = {}
        self.transposed_segs: dict[str, object] = {}
        self.printed_first: set[str] = set()
        #: Note numbers already referenced on this page, so the first
        #: reference to each can carry the id the foot links back to.
        self.noterefs: set[str] = set()
        self.refs: list[str] = []
        self.forms: list[str] = []
        #: `{n, i}` per `<figure>`, in document order: the handles the route needs to
        #: hang the right pictures on the right block. Some figures print no number.
        self.figures: list[dict] = []
        #: True while rendering the body of an element that carries a `@ref`.
        #: An anchor inside an anchor is not markup HTML has, so the entity link
        #: is the one that survives and a Tier-1 handle inside it renders flat.
        self.in_ref = False
        #: True while rendering a heading's words. **A heading carries no link**
        #: (the editor's ruling, 2026-12-18). The TEI keeps its `<rs>` and `<foreign>`,
        #: and the mention is still counted in `refs` and `forms`; only the anchor is
        #: withheld here.
        self.in_head = False
        #: `{kind, number, plate}` per marked cross-reference in the prose, in
        #: document order. **Handles, not answers**: where each one points is
        #: `web/edition.figref_rows`'s, for `el_figure`'s reason. Read off the page's
        #: own `<ref>` marks by `el_ref`, never scanned out of the served text, where
        #: nobody could review the link.
        self.figrefs: list[dict] = []
        #: True while rendering a `<figDesc>`. A caption reading `Fig. 101.
        #: Reindeer-Harness` is the figure's own name, not a pointer at it.
        self.in_figdesc = False
        #: How the page opens, and the element that opens it — set by `render`
        #: from the page's own witnesses. `page_first` is identity-compared, so a
        #: paragraph nested in a `<quote>` can never be mistaken for the one that
        #: opens the leaf.
        self.opens = "unwitnessed"
        self.page_first = None
        #: The block's plain text so far, which `figrefs` looks back through for the
        #: authority that owns a cited plate. Kept here because the name is often in
        #: an element of its own: `<bibl>Sauer</bibl>, Plate XIV`.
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
        """A text node, escaped, and accumulated in `seen`.

        Never look for cross-references here: `tei generate` marks them in the page,
        where `tei validate` can check them, and `el_ref` renders the mark.
        """
        self.seen += s
        return escape(s)

    def el_ref(self, el) -> str:
        """A marked cross-reference, as a handle the route points somewhere.

        **The handle says what the page marked and nothing more**: the kind, the
        number, and the plate that scopes it, off the attributes `figrefs.mark` wrote.
        Which picture that is depends on `gt/fig/`, which `stores.render`'s cache does
        not name, so resolving here could serve a link to a box since moved.
        `web/edition.figref_rows` joins it, as it does a `<figure>`.

        `before` is the prose in front, for the route's authority guard: `Sauer, Plate
        XIV` is Sauer's, and this book has a Plate XIV too. `tei generate` already
        refuses to *mark* such a one.

        A reference inside an entity link renders flat (`_referring`), and so does one
        whose attributes do not spell a reference, on which `validate` errors.
        """
        # Taken before the body is rendered: `inline` feeds the numeral into `seen`.
        before = self.seen[-160:]
        body = self.inline(el)
        # A note reference resolves on this page, to `#note-N`, and never through
        # `figrefs`. The body is the marker as printed, so nothing is drawn that the
        # page does not print.
        if el.get("type") == "note" and not self.in_ref and not self.in_figdesc:
            n = el.get("n") or ""
            # A note may be referenced more than once (`1-147`): the first reference
            # carries the id the foot links back to.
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
        if handle is None or self.in_ref or self.in_figdesc or self.in_sic:
            return body
        # A page reference is an address, not a join, so it links from here. `/folio/{n}`
        # answers with a refusal page for a folio no leaf witnesses, so no store has to
        # be consulted.
        if handle["kind"] == "page":
            return (
                f'<a class="pageref" target="_blank" href="{self.base}/folio/'
                f'{escape(handle["number"])}">{body}</a>'
            )
        # A chapter the same way: `/chapter/{roman}` looks the id up in
        # `edition/toc.json`, so the store's key scheme is not written into the page.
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
                means = self.means.get(figrefs.label(handle))
                href += f"#{means or 'c-' + handle['number']}"
            return f'<a class="textref" href="{escape(href)}">{body}</a>'
        i = len(self.figrefs)
        self.figrefs.append(dict(handle, before=before))
        return f'<a class="figref" data-fr="{i}" tabindex="0">{body}</a>'

    def comment(self, node) -> str:
        """An editorial comment, as a flag that opens: an unanswered question must not
        leave an unfinished page looking finished. Reader view hides them.

        **A static site does not get them at all** (`flags`): they are questions to
        whoever works on the page, and hiding one with a stylesheet would publish it.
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

        **`data-key` is the bare form**, the lexicon's identity. The language rides as
        `lang=` where known and changes nothing about which card opens, so a word
        reached ruled and unruled is one card.

        **The `href` is `addresses.lexicon(form)`**, a function of the form alone, so it
        can be written into a render cached on this page's bytes. The handle key cannot:
        `config/handle.json` spells it.
        """
        lang = el.get(XML_LANG) or ""
        if not _is_tier1(el, self.native) or not body.strip():
            return (
                f'<span class="tier1{cls}"{_lang_attr(lang)} '
                f'title="{escape(why)}"{extra}>{body}</span>'
            )
        # The stem, as the lexicon keys it (`marks.stem`): the 1900 *Materials* print a
        # Russian case ending after `’` (`А́йван’а`), and the card is the form before it.
        key = self.stem(unicodedata.normalize("NFD", strip_tags(body)))
        if g := (self.glosses.get(key)
                 or self.glosses.get(unicodedata.normalize("NFD", strip_tags(body)))):
            why = f"{why} — {g}"
        if self.known is not None and key not in self.known:
            # No link to a card that does not exist: the detector also fires on such as
            # `Kjelmann’у`, a Swedish name with a Russian ending (`1-273`).
            return (f'<span class="tier1{cls}"{_lang_attr(lang)} '
                    f'title="{escape(why)}"{extra}>{body}</span>')
        self.forms.append(key)
        if self.in_head:
            # A heading's words link nowhere (`in_head`): no `data-key` either,
            # which is what the preview script hooks.
            return (f'<span class="tier1{cls}"{_lang_attr(lang)} '
                    f'title="{escape(why)}"{extra}>{body}</span>')
        # Inside an entity reference the enclosing `<a>` is the link, so this is a span,
        # still styled, counted and previewable by its `data-key`.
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

        **A language ruling is not marked as awaiting a check**, at any rank: the editor
        does not ratify them one by one (`docs/decisions.md`, "A model's language ruling
        stands"). The rank stays in `@resp`.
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
        table spells it, a misprint corrected, single-spaced, whatever line breaks the page set in it.
        Unframed at any rank, as a word's language is (`el_foreign`): the table's
        rows are not ratified one by one."""
        key = " ".join(unicodedata.normalize("NFD", reads(el)).split())
        why = f"a phrase — {g}" if (g := self.glosses.get(key)) else "a phrase"
        return (f'<span class="phrase" data-key="{escape(key)}" title="{escape(why)}">'
                f'{self.inline(el)}</span>')

    def el_term(self, el) -> str:
        ident = el.get(XML_ID) or ""
        cls, why = _rank_marks(el)
        body = self.inline(el)
        extra = f' id="{escape(ident)}"' if ident else ""
        if _is_tier1(el, self.native):
            return self._tier1(el, body, cls, why, extra)
        return f'<span class="term{cls}"{extra} title="{escape(why)}">{body}</span>'

    def el_gloss(self, el) -> str:
        target = (el.get("target") or "").lstrip("#")
        return (
            f'<span class="gloss" data-target="{escape(target)}">'
            f"{self.inline(el)}</span>"
        )

    def el_name(self, el) -> str:
        """A name: the entity it refers to, which is the more specific claim, or failing
        that its lexicon entry (`1-359` is a page of toponyms with no entity)."""
        if el.get("ref") or not _is_tier1(el, self.native):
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
        # **The entity link wins over the lexicon link.** A Tier-1 handle inside an
        # `<rs>` is the normal case, and HTML has no anchor inside an anchor: the parser
        # closes the outer one, which would drop the entity link.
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
        # A link, not a button: the JS intercepts it to fill the stack, and
        # middle-click still opens its URL.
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
        """A face the print sets, which is not emphasis: `<i>`, never `<em>`. Small
        capitals and letterspacing (`docs/rendition.md`'s `sc` and `sp`) take a class.
        `<hi>` with no `@rend` is set italic, the book's commonest."""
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
        rulings/line_swap`), set in the reading order: each segment of a pair renders
        its partner's content. The one the print sets first carries a lettered note, an
        erratum's, giving the print's order. Any other segment is its content."""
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
        """An erratum (`rulings/misprint`): the correction in the text, at its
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
        self.in_sic = True
        self.errata.append({"n": n, "i": 0,
                            "html": f'Printed: <span class="sic">{self.inline(sic)}'
                                    "</span>"})
        self.in_sic = False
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
        """A note is a body at the foot: collected, with no markup in the flow. Its
        marker is a `<ref type="note">` back in the sentence, which `el_ref` draws."""
        if el.get("type") == "commentary":
            return self.commentary(el)
        # A note with no `@n` is foot-text running over from the page before (`3-045`):
        # never number it, or it reads as a note of its own.
        i = len(self.notes) + 1
        self.notes.append({"n": el.get("n") or "", "i": i,
                           "html": self._noted(el, self.translated(el, self.inline(el)))})
        return ""

    def el_figure(self, el) -> str:
        """A figure becomes a real block with its caption, and no geometry.

        **Never emit coordinates here.** `gt/fig/` is deliberately not among the stores
        `stores.render`'s cache key names, so a corrected box would go on serving its
        old placement. The route joins the pictures in, against a key that has it.

        `data-n` is the printed number and is the handle: no page has two figures with
        the same one. `data-i` is document order, for the figures whose caption prints no
        number, which the generator emits as a bare `<figure/>`.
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
        return self._noted(el, self._paragraph(el), True)

    def _noted(self, el, html: str, block: bool = False) -> str:
        """A block's `html` with the editor's notes on it below, where its English has not
        taken them already (`_with_notes`)."""
        if not self.block_notes:
            return html
        self._english_noted(self._with_notes(el, ""))
        return html + self._notes_after(block)

    def _with_notes(self, el, en: str) -> str:
        """`en` with the editor's notes on this block laid in (`editorial.lay`)."""
        if not self.block_notes:
            return en
        from .editorial import lay
        from .translation import key
        return lay(en, self.block_notes.pop(key(el), []))

    def _paragraph(self, el) -> str:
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
            # Where and from whom the text was taken down, set after the translation
            # (`generate`); a run moves it on to where the text ends. **A ruled one stays
            # where the print sets it** (`rulings/band`, its `@resp` naming the
            # ruling), and so does one the rule found at its text's end (`in-place`).
            cls = ("attribution as-printed" if el.get("resp") else
                   "attribution in-place" if "in-place" in rend else "attribution")
            return (f'<div class="{cls}">'
                    f'{self.translated(el, self.inline(el), block=True)}</div>')
        only = _only_label(el)
        if only is not None and only.get("type") == "notes":
            # The commentary's heading (`Примѣчанія къ № 1.`). Its English is the
            # number the print gives, in a fixed frame: no reading of the words.
            self.commented.clear()
            nums = re.findall(r"\d+", "".join(only.itertext()))
            en = f"Notes to No. {nums[0]}" if len(nums) == 1 else ""
            src = (f'<span class="src"{_lang_attr(_text_lang(el))}>'
                   f'{self.head_inline(only)}</span>')
            return (f'<h3 class="notes-head"><span lang="en">{escape(en)}</span>{src}</h3>'
                    if en else f'<h3 class="notes-head">{self.head_inline(only)}</h3>')
        if only is not None and only.get("type") == "heading":
            # A heading `rulings/band` ruled, outside the ToC (the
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
        # The page's first paragraph alone carries what `page_opens` read; any other is a
        # break by construction.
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
            said = "".join(label.itertext())
            nums = re.findall(r"\d+", said)
            # A text of several tales letters each one's notes: `b) 1 (стр. 6).`
            part = m[0] if (m := re.match(r"\w\) ", said)) else ""
            en = (f"{part}{nums[0]} (line {nums[1]})." if len(nums) == 2
                  else f"{part}{nums[0]}." if len(nums) == 1 else "")
            printed = self.inline(label)
            head = (f'<span class="c-n" lang="en">{escape(en)}</span>'
                    f'<span class="c-n src"{lang}>{printed}</span> ' if en
                    else f'<span class="c-n"{lang}>{printed}</span> ')
        body = self.inline(el, skip=label)
        # A note the page turn carried over opens the page, so it carries the page's
        # `opens-` class, by which the chapter view joins it to its first half. It has no
        # label and takes no id: the note's id is its first half's.
        cls = (f" opens-{self.opens}" if self.page_first is not None
               and el.getparent() is self.page_first else "")
        # A second tale's note 1 takes none either: `#c-1` is the first's.
        n = el.get("n") or ""
        ident = ""
        if label is not None and n not in self.commented:
            self.commented.add(n)
            ident = f' id="c-{escape(n)}"'
        return (f'<div class="commentary{cls}"{ident}>'
                f'{head}{self._noted(el, self.translated(el, body))}</div>')

    def patch_unit(self, el, html: str) -> str:
        """A structure patch's cell, item, head or verse line, with its English
        where the text keeps one (`translation.PATCH_UNITS`). One that holds
        another is a container and sets its parts' English, not its own."""
        from .translation import holds_unit
        return html if holds_unit(el) else self._noted(el, self.translated(el, html))

    def ruled_head(self, el, label) -> str:
        """A ruled heading's or title's inside: its English, with the printed words as
        `.src` behind the reader's toggle. A text that keeps no translations, or a head
        with none (all native form, or English since outdated), sets the print as it
        stands."""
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
        en = self._with_notes(el, en)
        forms = self._native_forms(el)
        self._take_mentions(el)
        english, html = _visible_backrefs(self._english_noted(en, forms), html)
        errata, html = _errata_beside(html)
        english += errata + self._notes_after(False)
        return (f'<span lang="en">{english}</span>'
                f'<span class="src"{_lang_attr(_text_lang(el))}>{html}</span>')

    def _take_mentions(self, el) -> None:
        """Set this block's source mentions for `_english_links` to carry across."""
        from .translation import mentions
        self.unit_mentions = mentions(el)

    def translated(self, el, html: str, block: bool = False, cls: str = "") -> str:
        """`html` (the source, rendered) with its English, where the text keeps one.

        `self.translations` is None for a text with no translation store, and then this
        is the identity. Otherwise the English is found by the digest of the block's
        letters as printed (`translation.key`), so English made from text since
        corrected does not match, and the source shows instead, marked untranslated.
        The source of a translated block is `.src`, behind the reader's toggle; that of
        an untranslated one is never hidden.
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
        # What the editor's own view opens the block by (`static/js/entry.js`).
        here = f' data-en="{self.ref}/{key(el)}"' if src and self.flags else ""
        if not en:
            if not src or not _prose_outside_foreign(el):
                # Nothing to translate: a bare number line, a title that is all
                # native form. `translation.units` skips the same blocks.
                return wrap("p", "", "", html) if block else html
            return wrap(tag, "untranslated", lang + here, html)
        outer = "div" if block else "span"
        self.translated_n += 1
        en = self._with_notes(el, en)
        # A blank line in a block's English is a paragraph of the English's own
        # (`translation.PARA`). The first keeps the indent the page's witnesses gave the
        # printed block; the source behind the toggle stays the one printed block.
        paras = en.split(translation.PARA) if block else [en]
        if translation._kind(el) == "p":
            # A lone line break in prose is the print's line end, copied, and is set as a
            # space. Verse keeps them, and so does a footnote, where Bogoras prints a
            # document line for line (1-048).
            paras = [re.sub(r"[ \t]*\n[ \t]*", " ", p) for p in paras]
        forms = self._native_forms(el)
        self._take_mentions(el)
        errata, html = _errata_beside(html)
        last = len(paras) - 1
        english = "".join(
            (wrap(tag, "en", ' lang="en"', words) if i == 0 else
             f'<p class="en" lang="en">{words}</p>') + self._notes_after(block)
            for i, p in enumerate(paras)
            for words in [self._english_noted(p, forms) + (errata if i == last else "")])
        english, html = _visible_backrefs(english, html)
        return (f'<{outer} class="tr"{here}>' + english
                + wrap(tag, "src", lang, html) + f"</{outer}>")

    def _native_forms(self, el) -> dict[str, str]:
        """`form -> language tag`, the native forms of block `el` as its English carries
        them (the stem before `’`, which the translation gate holds the English to),
        longest first. A nested note is a unit of its own and is left to it."""
        out: dict[str, str] = {}
        for f in el.iter(f"{{{TEI_NS}}}foreign"):
            if not is_tier1(f.get(XML_LANG), self.native):
                continue
            a, nested = f.getparent(), False
            while a is not None and a is not el:
                nested = nested or etree.QName(a).localname == "note"
                a = a.getparent()
            if nested:
                continue
            s = self.stem(unicodedata.normalize("NFD", "".join(f.itertext())).strip())
            for form in (s, self.plain(s)):
                if form:
                    out.setdefault(form, f.get(XML_LANG))
        return dict(sorted(out.items(), key=lambda x: -len(x[0])))

    def _counterpart(self, form: str, lang: str) -> str:
        """What is set after `form`'s first occurrence on the page: its spelling in
        the other text, marked by what it is. Empty where there is none to show."""
        if form in self.cp_shown:
            return ""
        self.cp_shown.add(form)
        r = self.counterparts(form, lang)
        if not r:
            return ""
        sp, n = escape(r["spelling"]), r.get("pages", 0)
        pages = f"{n} page{'' if n == 1 else 's'}"
        if r["status"] == "confirmed":
            label, title = sp, (f"The Chukchee prints this word as {r['spelling']} "
                                f"({pages}). Linked by the editor.")
        elif r["status"] == "linked":
            label, title = sp, (f"The Chukchee prints this word as {r['spelling']} "
                                f"({pages}). Linked by a model, checked by no one.")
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

    def _english_noted(self, en: str, forms: Mapping[str, str] = _NO_FORMS) -> str:
        """The English without its notes, which are held for the end of the
        paragraph (`_notes_after`): a translator's `⟦Tr. …⟧`, the editor's
        `⟦Ed. …⟧`, and a model's draft of one, `⟦Ed? …⟧` (`translation.INLINE_NOTE`).
        **Set after the paragraph, not where they stand** (the editor's ruling,
        2026-12-24). Where a note stands decides which paragraph it follows. The words
        around a note are `_english`'s; a note's own are an entity description's
        (`_note_words`)."""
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
        `[text](url)` and the rest of that closed set. **Its links are explicit, never
        the alias rule's**: `translation check` refuses a `[[…]]` the store does not
        hold."""
        from .edition_ui import inline_html
        from .entities import WIKILINK
        self.refs += WIKILINK.findall(words)
        return inline_html(words, self.entity_store or {}, self.base)

    def _english_plain(self, seg: str, forms: Mapping[str, str]) -> str:
        """A stretch of English with no entity link in it, escaped, each native
        form followed by its counterpart (`_counterpart`) where the page sets one."""
        text = escape(seg)
        if forms:
            # A form is a whole token: not inside a longer word, and an English
            # possessive after it stays on it ("Ку́ркыl’s ⟨Kuˊrkɪl⟩").
            alt = "|".join(re.escape(escape(f)) for f in forms)
            pat = re.compile(rf"(?<![\w\u0300-\u036f])({alt})(?![\w\u0300-\u036f])((?:’|')s\b)?")

            def native(m: re.Match) -> str:
                form = html_unescape(m.group(1))
                lang = forms[form]
                return (self._english_form(form, lang) + (m.group(2) or "")
                        + (self._counterpart(form, lang) if self.counterparts else ""))
            text = pat.sub(native, text)
        return text

    def _english_form(self, form: str, lang: str) -> str:
        """A native form the English keeps verbatim, set as the source sets it:
        a link to its lexicon card where it has one (`_tier1`'s `a.lex`), else the
        form's span. Not counted in `self.forms`: the source's occurrence is the one the
        lexicon counts."""
        title, tag = escape(_lang_title(lang)), escape(lang)
        key = self.stem(unicodedata.normalize("NFD", form))
        if self.known is not None and key in self.known and not self.in_head:
            return (f'<a class="tier1 lex" lang="{tag}" '
                    f'href="{self.base}/{addresses.lexicon(key)}" '
                    f'data-key="{escape(key)}" title="{title}">{escape(form)}</a>')
        return f'<span class="tier1" lang="{tag}" title="{title}">{escape(form)}</span>'

    def _english_links(self, en: str) -> tuple[str, list[tuple[int, int, dict]]]:
        """The English with its entity markers reduced to their words, and
        `(start, end, mention)` for each, in order.

        **The link is the source's, carried across** (the editor, 2026-12-24): a
        marker `{{таньгинскій|the Taˊn˙ñɪn lad}}` names one of the block's
        mentions by its printed words (`translation.MARK`), and the English words it
        wraps take that `<rs>`'s identity and rank. The English is never matched against
        the alias store. A marker naming no mention still left renders as its words."""
        from .translation import MARK
        out, spans, pos = [], [], 0
        for m in MARK.finditer(en):
            out.append(en[pos:m.start()])
            start = sum(len(s) for s in out)
            words = m.group(2)
            out.append(words)
            printed = unicodedata.normalize("NFD", " ".join(m.group(1).split()))
            hit = next((x for x in self.unit_mentions if x["printed"] == printed), None)
            if hit is not None:
                spans.append((start, start + len(words), hit))
                self.unit_mentions.remove(hit)
            pos = m.end()
        out.append(en[pos:])
        return "".join(out), spans

    def _english(self, en: str, forms: Mapping[str, str] = _NO_FORMS) -> str:
        """The English, escaped, with each raised note marker linked to its note,
        as the source's own markers are (`el_ref`), each entity link the source
        carries set over the words its marker wraps (`_english_links`), and each
        native form followed by its counterpart."""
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
            # A native form that is also a name keeps its counterpart, set
            # after the link rather than inside it: no anchor inside an anchor.
            if seg in forms and self.counterparts:
                parts.append(self._counterpart(seg, forms[seg]))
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

        The 1900 *Materials* sets each Section I text in Chukchi above its Russian, and
        the Chukchi is not read (the editor, 2026-11-16).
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
        # (`rulings/band`'s `paraphrase`), set off as the print sets it but
        # marked, so it is never taken for the source's own.
        if el.get("type") == "indirect":
            return f'<blockquote class="indirect">{self.blocks(el)}</blockquote>'
        return f"<blockquote>{self.blocks(el)}</blockquote>"

    def el_head(self, el) -> str:
        return f"<h3>{self.patch_unit(el, self.head_inline(el))}</h3>"

    def el_milestone(self, el) -> str:
        self.commented.clear()          # another text, whose notes are numbered from 1
        # A milestone is a boundary and carries no text: the words are in
        # `edition/toc.json` under the id `@n` names.
        #
        # **The number is the book's own.** Only chapters print one; never compose one
        # (`VI.2`) for a section, which a reader would cite. Number and title are
        # separate spans, and the punctuation between them is the stylesheet's.
        n = el.get("n") or ""
        unit = el.get("unit") or ""
        if (self.titles.get(n) or {}).get("title_en"):
            # A ToC that carries English heads its section in English, even where the page
            # prints a head: the printed line renders after it as the source (`el_p`),
            # behind the reader's toggle.
            return self.milestone_heading(el)
        if _leads_a_block(el):
            # The page prints this head itself (the generator's `<label>`), so this is
            # only an anchor. A block heading too would set the same heading twice.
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
            # The id, unstyled, when the ToC has no such entry: visibly not a heading.
            # Never build a plausible one out of a slug.
            return (f'<h2 class="milestone {escape(unit)}"{id_attr}>{link}'
                    f'{escape(n)}{marks}</h2>')
        num = (
            f'<span class="milestone-n">{escape(label["number"])}</span>'
            if label.get("number")
            else ""
        )
        supplied = re.fullmatch(r"\[.+\]", (label.get("title") or "").strip())
        if num and el.get("type") == "number" and not supplied:
            # Placed on the printed number line, its title not joining (the *Materials*'
            # «Разсказъ.» against the page's «Разсказъ (буквально: правдивая вѣсть).»):
            # the page's own lines carry the title, so the head is the number alone.
            # **Except a title the ToC supplies in brackets** (No. 100's «[Пять
            # братьевъ]»), since the page prints none.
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
        The parent tells them apart: in a `<list>` it is the term half of an entry, and
        in running prose the run-in head the ToC join marked."""
        parent = el.getparent()
        if parent is not None and etree.QName(parent).localname == "list":
            return f'<li class="label">{self.inline(el)}</li>'
        cls = "runin runin-title" if _set_in_title_case(el) else "runin"
        return f'<span class="{cls}">{self.head_inline(el)}</span>'

    def el_table(self, el) -> str:
        """A table, and **its `<head>` as the caption** (`1-359`'s tables have no other
        title). HTML wants `<caption>` as the table's first child, so it leads.

        **Never filter a child out**: the schema also allows a `<trailer>` here, and a
        filter would lose its text silently. Whatever is neither head nor row is set
        after the table, where HTML admits it.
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
        # The `role="label"` rows before the first row of data lead as `<thead>`. One
        # further down (a table restarting its columns) stays in place; its cells are
        # `<th>` either way (`el_row`).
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
                f'{self._noted(el, self.translated(el, self.inline(el), block=True), True)}</div>')

    def el_dateline(self, el) -> str:
        return (f'<div class="dateline">'
                f'{self._noted(el, self.translated(el, self.inline(el), block=True), True)}</div>')

    def el_row(self, el) -> str:
        """A row; **a `role="label"` row is the table's column headings**, so each of
        its cells is a `<th>`: the structure-patcher contract marks the row, never the
        cell."""
        heads = el.get("role") == "label"
        cells = "".join(
            self.el_cell(c, heads)
            for c in el
            if isinstance(c.tag, str) and etree.QName(c).localname == "cell"
        )
        return f"<tr>{cells}</tr>"

    def el_cell(self, el, heads: bool = False) -> str:
        # TEI's `@cols`/`@rows` are HTML's `colspan`/`rowspan`. Dropped, a cell the print
        # runs across the measure (`1-359`) would silently misalign its row.
        heads = heads or el.get("role") == "label"
        tag = "th" if heads else "td"
        span = "".join(
            f' {html_attr}="{escape(v)}"'
            for tei_attr, html_attr in (("cols", "colspan"), ("rows", "rowspan"))
            if (v := el.get(tei_attr)) and v.isdigit()
        )
        # A term the print sets in under the one above it (`3-004`'s kinship terms): the
        # column's hierarchy, which the patch marks.
        indent = ' class="indent"' if "indent" in (el.get("rend") or "").split() else ""
        return f"<{tag}{span}{indent}>{self.patch_unit(el, self.inline(el))}</{tag}>"

    def el_pb(self, el) -> str:
        """Nothing in the text. The folio is reported in `render`'s `folio`, and the
        page navigation prints it beside the scan ref."""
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
            # A block is where a citation's reach ends (`seen`).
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
    """A plate's caption (`generate.captions_marked`) to HTML, as a page's own is, with
    its errata's notes after it: a plate has no foot for them to stand at."""
    from .marks import stem
    r = Renderer(ref, base=base)
    r.known, r.glosses, r.in_figdesc = known, glosses or {}, True
    r.stem = lambda t: stem(t, root)
    r.native = native_langs(root)
    html = r.inline(etree.fromstring(f'<figDesc xmlns="{TEI_NS}">{tei}</figDesc>'))
    return html + "".join(f'<br><small id="note-{e["n"]}"><sup>{e["n"]}</sup> {e["html"]}'
                          "</small>" for e in r.errata)


def render(path: Path, titles: dict[str, dict] | None = None,
           base: str = BASE, flags: bool = True,
           translations: dict[str, str] | None = None,
           text_root: Path | None = None,
           known: set[str] | None = None,
           counterparts=None, entity_store=None,
           glosses: dict[str, str] | None = None,
           notes: dict[str, list] | None = None) -> dict:
    """One page of `tei/` → `{html, notes, refs, figures, folio, ok}`.

    `flags=False` leaves out the comments `Renderer.comment` shows, which is what
    a static site asks for.

    A page that will not parse returns `ok: False` and says why, rather than raising: one
    bad file should cost that page and not the server.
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
    r.block_notes = dict(notes or {})
    r.translated_n = 0
    r.counterparts = counterparts
    r.entity_store = entity_store
    r.known = known
    r.glosses = glosses or {}
    if text_root is not None:
        from .marks import stem
        from .rulings import references_here
        from .translation import plain
        r.stem = lambda t: stem(t, text_root)
        r.plain = lambda t: plain(t, text_root)
        r.native = native_langs(text_root)
        r.means = {label: means for (page, label), means
                   in references_here(text_root).items() if page == ref}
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
        # But for the lines the editor has answered for (`generate._line_marks`).
        "checked_lines": sum(lb.get("resp") == "#ed" for lb in body.iter("{*}lb")),
        # Its layout is: a model set what is a paragraph, a heading, a note.
        "unreviewed_zones": body.getparent().get("resp") == "#llm",
        # A picture's place or its caption is.
        "unreviewed_figures": any(f.get("resp") == "#llm"
                                  for f in body.iter("{*}figure")),
    }
