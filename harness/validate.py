"""The gate on a generated page: every checkable promise the generator and the
stores it joins make, checked on the page itself.

ERRORS block (fix the store or the rule, and regenerate); WARNINGS are for human review;
WORKLIST is the Tier-1 lookalike census plus the page's provenance state, by design not a
failure (keying spec §4).

The firewall here is a **provenance** check and not a text-agreement one. Every Tier-1
span declares its rank in `@resp`, a model's ruling only ever renders `#llm`, and
`--ratified` switches the expectation for a page a human has been through. No rule here
may demand that Tier-1 text agree with an upstream file (`docs/decisions.md`, "What the
firewall is not").
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from . import apparatus, citations, figrefs, keying
from .detectors import unlicensed_marks
from .entities import (
    DISAMBIG,
    ENTDIR,
    ENTITY_CLASSES,
    GEO_CLASSES,
    alias_index,
    auto_forms,
    disambig_id,
    disambiguations,
    ent_dir,
    load,
    match,
    split_id,
)
from .generate import NOTE_MARKERS
from .langs import LANGS, base, is_tier1
from .layout import DEFAULT_LANG, native_langs, unlisted_langs
from .ns import TEI_NS, XML_ID, XML_LANG
from .readings import GT_RANK, checked, text_source, zone_source
from .reference_patterns import Patterns
from .rulings import reference_patterns, references_here
from .state import load_toc, toc_starts
from .tei_text import printed as _printed

XML_ID_ATTR = "{http://www.w3.org/XML/1998/namespace}id"
# Provenance ranks, declared as respStmt/@xml:id once in the corpus teiHeader and never in
# a page file. `check_corpus_header` holds this dict and that file together. Rank answers
# *who read this*, not whether the image decided it, which is <unclear>: a confident
# reading is still only proposed.
RESP_RANKS = {
    "#ed": "a human's own act — keyed, confirmed against the page, or promoted",
    "#gt": "machine-read, human-ratified — transcluded from adjudicated ground truth",
    "#llm": "a model's work — proposed, awaiting ratification",
    "#mz": "mechanical — a rule over a store a human keyed, re-derived here",
}
PROPOSED = "#llm"
RATIFIED = "#ed"
# The adopted rank. `tei generate` copied the span's glyphs whole out of `gt/ocr/`, where
# a human adjudicated every mark at the raster. No model chose those characters, so `#llm`
# would be false; no human read this TEI, so `#ed` would be too.
#
# **Never taken on trust.** Every `#gt` span is checked for membership in the page's
# `context.tier1_terms`. Whole tokens, never substrings, or a dropped final mark would pass
# (`Qeˊñ` is a substring of `Qeˊñu`). Correct the ground truth and the span fails rather
# than going stale.
ADOPTED = "#gt"
# The rule-applied rank: for a link, a human declared in `edition/entities/` that this form
# means this entity, and a rule applied that here. As with `#gt`, the responsible act
# happened one artifact upstream.
#
# **Never taken on trust either.** Every `#mz` link is re-derived on every run from the
# store as it stands: the entity exists and is ratified, the alias is there, still licenses
# a rule, is claimed by no one else, and matches the element's text.
#
# **What it may say is bounded by what a store can be asked.** A rule may say what a string
# refers to (`<rs @ref>`), what a printed cross-reference scans as (`<ref>`), which ToC
# heading opens on the folio this page prints (`<milestone>`), and the language every
# ratified claim on a form gives it (`_lang_claim_rank`). It may never say what a form's
# glyphs are, and may write a `<name>` only for a class that guarantees one
# (`_rule_entities`).
RULED = "#mz"
# Why a <supplied> stands where it does. Closed, and extended only here.
#   context   the frame the surrounding prose supplies and the entries do not repeat
#             (a gloss list's shared "of a reindeer", written once as its <head>)
#   ellipsis  a word the sentence itself omits and the reader restores from it
SUPPLIED_REASONS = {"context", "ellipsis"}
# What kind of gloss the *book* prints. Unmarked is the ordinary sense gloss; the other
# two are cued in the print itself, so this is evidence and not judgement.
#
#   literal  the rendering Bogoras introduces with the word "literally". A term may carry
#            this *and* a sense gloss: 1-039 sets `Pnauˊkulɪt (“file-mongers,” from
#            pnauˊkun, “file” [literally, “whetting-stone”])`.
#   etymon   the form a word derives from, cued with "from", with whatever translation the
#            print runs into it: the instances are too varied to split the two.
#
# Never provenance: a gloss nobody printed is `<supplied>` inside the gloss.
GLOSS_TYPES = {"literal", "etymon"}
# What a <name> may be, where the page says. Closed, extended only here and only on
# attestation. Type only what is evidenced: an untyped <name> is a designed outcome.
#
# **Scoped to Tier-1 names, plus `anthroponym` and `event` at every tier.** That a
# Chukchee form names a village is a fact only a reader of the page can record; an English
# ethnonym or a Latin binomial is a string match over finished TEI, not worth thousands of
# hand judgements. Hence no `taxon`. Persons and events are not string-matchable:
# `Steller` bare in a footnote is a man, a work or a jay, and that "Jesup North Pacific
# Expedition" is one name, not a man's inside a title, is a judgement of extent.
#
# One element with @type rather than <persName>/<placeName>/<geogName>, so that "a name,
# and I do not know which kind" is expressible, and typing it later only adds an attribute.
#   zoonym    an individual animal's name. A herding people names its reindeer (1-101).
#   mythonym  a mythological or supernatural being. Broader than `theonym`: the book names
#             beings that are not gods.
#   event     a named historical event or undertaking. "The Cossack wars" is one; "the wars
#             with the Cossacks" is prose about the same thing.
#
# Two rules this table cannot enforce:
#
# **A generic noun is not a name.** `keˊlᴇ` (plural `keˊlet`) and `reˊkkeñ` are *kinds* of
# evil spirit and belong in `<term>`, however capitalized and otherworldly. A wrong
# `@type` is a mislabel, but a `<name>` around a common noun invents a whole entity that is
# not there.
#
# **A type comes from the page, never from the form.** Forms that look alike differ in
# class, and nothing in the shape of a word says which. `tier1_spans` flags keying risk and
# carries no class information.
NAME_TYPES = {"anthroponym", "ethnonym", "toponym", "hydronym",
              "zoonym", "mythonym", "event"}
# `@ref` is the one spelling of identity: a `class:slug` naming a record in
# `edition/entities/`, checked on every run. `@key` and `@nymRef` stay refused, or "is this
# name linked" would have three places to look. `@key` is besides TEI's *unresolved*
# identifier, a bare string with no scheme.
NAME_IDENTITY_ATTRS = ("key", "nymRef")
# A <bibl> marks a citation's extent and never *which* work it names. Resolving that needs
# the whole corpus in view: the printed list is open ("For other authorities see references
# in the text"), so a citation outside `edition/authorities.json` is expected.
BIBL_IDENTITY_ATTRS = ("corresp", "ref", "key", "sameAs")
# What a <measure> may be. Required, unlike a <name>'s type: which regime of value it
# belongs to is the only reason to mark one. Things merely being counted are not measures
# (1-090's 2,837 reindeer in Alaskan herds).
#
# The test is what the counted thing is *doing*, not whether a price is named. The 1837
# Anui tally ("580 red foxes, 80 gray foxes, …") is `barter`, not an inventory: the fair
# reckoned in peltries (1-079, "the value of other peltries was expressed in red-fox
# units"), and 1-078 calls the tally a trade value.
#
# The three are the chapter's own, and `currency` is not the superset: 1-093, "The Chukchee
# trade is carried on exclusively in barter. Money is quite unknown."
#
#   currency  money proper: rubles, kopeks, dollars, cents. The traders' unit.
#   barter    a commodity doing money's job: a bundle of tobacco, a piece of brick-tea, a
#             slab of whalebone, a red fox.
#   weight    the pud, the Russian pound, the sack: the denominator of many of the
#             chapter's prices.
MEASURE_TYPES = {"currency", "barter", "weight"}
# The normalizing attributes, refused: a per-page pass minting units produces as many
# vocabularies as there are pages. `unit="pud"` asserts a regularization the page did not
# make, and `quantity` cannot hold what it prints ("$2.50 to $3.50", "20-30 slabs").
MEASURE_IDENTITY_ATTRS = ("unit", "quantity", "commodity")
# How the page opens, as `zones opens` measured it on the raster and `tei generate`
# transcribed it from `data/opens.json`. Closed, and required on every page.
#
# **This is a witness, not a verdict.** `@part` is the verdict. A paragraph opening
# indented is a new one, one running flush to the measure continues another, and that
# indent exists only on the image, so a reader of finished TEI cannot recover it. Measured
# and not read by eye: `docs/decisions.md`, "The seam's ink witness is measured, not read".
OPENS_PREFIX = "opens:"
OPENS = {
    # A new paragraph begins here; the gap behind is a clean break.
    "indented",
    # An element carries across the gap: the ordinary case, at ~70%.
    "flush to the measure",
    # A heading, a plate, a page whose first line is not prose: there is no measure to
    # judge against. A real answer, so it is said and not left to the comment's absence.
    "no witness",
}
# No legitimate use in English at all, so an error wherever it appears. The four curly
# quotes must stay out: English prose reproduces the print (keying spec §1).
FORBIDDEN_PROSE = set("\u00B4\u02BC\u02BB\u2010\u2013")
# The Tier-1 traps (keying spec §3) are the text's: `rules.lookalike_greps` by codepoint,
# `rules.lookalike_seq_greps` by sequence. U+0121 can only be the second, g+U+0307, since
# the text is NFD-normalized first; the canonical glyph is g+U+0323, dot *below*.
NOTE_CONT_COMMENT = "footnote continuation, no marker on this page"


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    worklist: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors

    def render(self) -> str:
        out = [f"RESULT: {'PASS' if self.ok else 'FAIL'}"]
        for label, items in (("ERROR", self.errors), ("WARN", self.warnings)):
            out += [f"{label}: {i}" for i in items]
        if self.worklist:
            out.append(f"WORKLIST ({len(self.worklist)} items — Tier-1 lookalike "
                       "census and provenance state, not defects):")
            out += [f"  {i}" for i in self.worklist]
        # key=value, not a Python repr: this is read at a terminal and grepped.
        out.append("METRICS: " + " ".join(f"{k}={v}" for k, v in self.metrics.items()))
        return "\n".join(out)


CORPUS_HEADER = Path("tei") / "corpus-header.xml"


def check_corpus_header(root: Path, schema: bool = False) -> Report:
    """Gate the corpus teiHeader, the one place the provenance ranks are declared.

    The header is what a `@resp` resolves to once a page is assembled, and `RESP_RANKS` is
    what every page is validated against. Per-page validation does not check that `@resp`
    resolves, so this holds the two together: exactly the ranks Python knows about,
    declared as `respStmt/@xml:id`. The entity classes and their `<prefixDef>`s likewise.
    """
    r = Report()
    path = root / CORPUS_HEADER
    if not path.exists():
        r.errors.append(
            f"no corpus teiHeader at {CORPUS_HEADER} — every @resp in the corpus "
            "is a pointer with nothing to resolve against, and no assembly step "
            "can run")
        return r
    try:
        doc = etree.parse(str(path))
    except etree.XMLSyntaxError as e:
        # lxml enforces xml:id uniqueness during parsing, so a duplicated rank (two ranks
        # answering to one @resp) arrives here and never reaches the checks below.
        if "already defined" in str(e):
            r.errors.append(
                f"{CORPUS_HEADER} declares the same xml:id twice — @resp would be "
                f"ambiguous, and the ranks are what it points at: {e}")
        else:
            r.errors.append(f"{CORPUS_HEADER} is not well-formed XML: {e}")
        return r

    q = lambda t: f"{{{TEI_NS}}}{t}"
    root_el = doc.getroot()
    if etree.QName(root_el).localname != "teiHeader":
        r.errors.append(
            f"{CORPUS_HEADER} root is <{etree.QName(root_el).localname}>, not "
            "<teiHeader> — it is a fragment spliced in by assembly, like a page file")

    declared = [s.get(XML_ID) for s in root_el.iter(q("respStmt"))]
    if any(d is None for d in declared):
        r.errors.append(
            "a <respStmt> carries no xml:id — a rank nothing can point at")
        declared = [d for d in declared if d is not None]

    want = {k.lstrip("#") for k in RESP_RANKS}
    have = set(declared)
    for missing in sorted(want - have):
        r.errors.append(
            f"rank '#{missing}' is in RESP_RANKS but no <respStmt xml:id=\"{missing}\"> "
            f"declares it — pages may emit it and it would resolve to nothing")
    for extra in sorted(have - want):
        r.errors.append(
            f"<respStmt xml:id=\"{extra}\"> declares a rank RESP_RANKS does not "
            f"know — validate would reject resp='#{extra}' on every page that used it")

    # An @ref is `class:slug`, and the class is a TEI private URI prefix that has to be
    # declared here or the reference resolves to nothing once a page is assembled.
    prefixes = {p.get("ident") for p in root_el.iter(q("prefixDef"))}
    prefixes.discard(None)
    for missing in sorted(set(ENTITY_CLASSES) - prefixes):
        r.errors.append(
            f"entity class {missing!r} has no <prefixDef ident=\"{missing}\"> — "
            f"a @ref of the form '{missing}:…' would resolve to nothing")
    for extra in sorted(prefixes - set(ENTITY_CLASSES)):
        r.errors.append(
            f"<prefixDef ident=\"{extra}\"> declares a class ENTITY_CLASSES does "
            f"not know — nothing can author an entity under it")

    # And where each prefix resolves *to*. `@replacementPattern` turns every `class:slug`
    # into a file and is a *path*, so it goes stale if the store moves. Checked against
    # `entities.ENTDIR`, where the store's location is stated once.
    for p in root_el.iter(q("prefixDef")):
        ident = p.get("ident")
        if ident not in ENTITY_CLASSES:
            continue                      # already reported as an unknown class
        want_pat = f"{ENTDIR}/{ident}/$1.md"
        got = p.get("replacementPattern")
        # The pattern is relative to whichever of text and workspace holds the store.
        if ent_dir(root).is_dir() and not ent_dir(root).parent.joinpath(
                got.split("/")[1] if got and "/" in got else "").is_dir():
            r.errors.append(f"<prefixDef ident=\"{ident}\"> names {got!r}, which "
                            f"neither the text nor its workspace holds")
        if got != want_pat:
            r.errors.append(
                f"<prefixDef ident=\"{ident}\"> resolves to {got!r}, but the "
                f"store is {ENTDIR!r}, so it should be {want_pat!r} — every "
                f"'{ident}:…' reference in the corpus resolves through this")

    for name in ("titleStmt", "publicationStmt", "sourceDesc"):
        if root_el.find(f".//{q(name)}") is None:
            r.errors.append(
                f"no <{name}> — page fragments defer to it by name "
                "(\"see corpus teiHeader\") and would resolve to nothing")

    # The licence is an editorial decision, so saying it is undecided is no error. A
    # *settled* status with no <licence> under it is: it reads as finished and names no
    # terms.
    avail = root_el.find(f".//{q('availability')}")
    if avail is not None:
        status = avail.get("status")
        if status in (None, "unknown"):
            r.worklist.append(
                "publicationStmt/availability is unsettled — the source is public "
                "domain but this edition's licence has not been chosen")
        elif avail.find(q("licence")) is None:
            r.errors.append(
                f"availability claims status={status!r} but grants no <licence> — "
                "a settled status with no terms under it reads as decided and says "
                "nothing")

    if schema:
        from .schema import check_header
        # `check_header` wraps the bare <teiHeader> in memory, never on disk: the
        # document it heads is `tei_book`'s.
        r.errors += check_header(root_el, root)

    r.metrics = {"ranks": len(have), "path": str(CORPUS_HEADER)}
    return r


def _check_ids(r: Report, root, ctx: dict | None) -> None:
    """The id scheme, and the pointers and authored text that go with it.

    An id is a pure function of the element's kind, the page's ref and the element's
    position among same-kind elements, so what every id *must* be is recomputed and
    compared. An id needs a referrer, on this page or a neighbour. Also checks a `<gloss>`'s
    kind and that `<supplied>` says who wrote it and why.
    """
    from . import ids as idmod
    from .seam import next_ref, prev_ref, tei_path

    ref = (ctx or {}).get("page_ref")
    croot = Path((ctx or {}).get("root", "."))
    present = idmod.ids_in(root)
    canonical = idmod.canonical_map(root, ref) if ref else {}
    want = dict(canonical)
    referenced = idmod.referenced_ids(root)

    for ident, el in present.items():
        name = etree.QName(el).localname
        parsed = idmod.parse_id(ident)
        if parsed is None:
            r.errors.append(
                f'xml:id="{ident}" on <{name}> is not of the scheme '
                f"{{kind}}-{{PP-NNN}}-{{ordinal}}, kinds {list(idmod.KINDS)}")
            continue
        if ref and parsed["ref"] != ref:
            # `prev_tail` hands over the previous page's markup with its ids in it, so a
            # foreign id can be copied in.
            r.errors.append(
                f'xml:id="{ident}" embeds ref {parsed["ref"]}, but this is {ref} '
                "— an id names the page it lives on")
        elif ref and want.get(el) != ident:
            r.errors.append(
                f'xml:id="{ident}" on <{name}> should be "{want.get(el)}" — the '
                "ordinal is the element's position among same-kind elements in "
                "document order, not a counter of the ids minted")
        if ident not in referenced and not _referenced_by_neighbour(
                ident, ref, croot, tei_path, prev_ref, next_ref, idmod):
            r.errors.append(
                f'xml:id="{ident}" on <{name}> has no referrer — nothing in this '
                "page or either neighbour points at it. Ids are minted where "
                "something needs to name them, never in advance")

    for p in idmod.pointers_in(root, idmod.IN_FILE_POINTERS):
        if p["id"] not in present:
            r.errors.append(
                f'@{p["attr"]}="#{p["id"]}" on '
                f'<{etree.QName(p["el"]).localname}> resolves to nothing in this page')

    # `@type` on <gloss> says what *kind* of gloss the book prints, never its provenance: a
    # gloss nobody printed is `<supplied>` inside the gloss, which the rule below makes
    # carry @resp and @reason.
    for gl in root.iter(f"{{{TEI_NS}}}gloss"):
        kind, resp = gl.get("type"), gl.get("resp")
        if kind is not None and kind not in GLOSS_TYPES:
            r.errors.append(
                f"<gloss type={kind!r}> is not a declared kind "
                f"({', '.join(sorted(GLOSS_TYPES))}); an unmarked <gloss> is the "
                "ordinary sense gloss")
        if resp is not None:
            r.errors.append(
                f"<gloss resp={resp!r}> — a gloss reproducing the print is "
                "transcription and carries no rank; wrap authored text in "
                "<supplied> instead, which states who wrote it and why")

    # `<supplied>` is editorial text standing in the reading text: unmarked, it is
    # indistinguishable from transcription. Any declared rank is allowed, `#ed` included,
    # since the `#llm`-only rule guards glyph identities and supplied English holds none.
    for sup in root.iter(f"{{{TEI_NS}}}supplied"):
        span = " ".join("".join(sup.itertext()).split())[:40]
        resp, why = sup.get("resp"), sup.get("reason")
        if resp is None:
            r.errors.append(
                f"<supplied> {span!r} without @resp — text standing in the reading "
                "text that is not on the page was authored by someone")
        elif resp not in RESP_RANKS:
            r.errors.append(
                f"<supplied> resp={resp!r} is not a declared rank "
                f"({', '.join(sorted(RESP_RANKS))})")
        if why is None:
            r.errors.append(
                f"<supplied> {span!r} without @reason — why it was supplied is the "
                f"record; declared values are {', '.join(sorted(SUPPLIED_REASONS))}")
        elif why not in SUPPLIED_REASONS:
            r.errors.append(
                f"<supplied reason={why!r}> is not a declared reason "
                f"({', '.join(sorted(SUPPLIED_REASONS))})")

    if not ref:
        return
    for p in idmod.pointers_in(root, idmod.CROSS_FILE_POINTERS):
        parsed = idmod.parse_id(p["id"])
        expect = prev_ref(ref) if p["attr"] == "prev" else next_ref(ref)
        if parsed is None:
            r.errors.append(f'@{p["attr"]}="#{p["id"]}" is not a scheme id')
            continue
        # `prev_ref` is None on the first scan of a part.
        if expect is None:
            r.errors.append(
                f'@{p["attr"]}="#{p["id"]}" cannot resolve — {ref} is the first '
                "scan of its part and has no predecessor")
            continue
        if parsed["ref"] != expect:
            r.errors.append(
                f'@{p["attr"]}="#{p["id"]}" names page {parsed["ref"]}, but '
                f'@{p["attr"]} from {ref} must name {expect}')
            continue
        npath = tei_path(expect, croot)
        if not Path(npath).exists():
            # The neighbour has not been generated: unresolvable, not wrong.
            r.warnings.append(
                f'@{p["attr"]}="#{p["id"]}" cannot be resolved — {expect} has not '
                "been generated")
            continue
        target = idmod.ids_in(etree.parse(str(npath)).getroot())
        if p["id"] not in target:
            r.errors.append(
                f'@{p["attr"]}="#{p["id"]}" matches no xml:id in {expect}')


def _referenced_by_neighbour(ident, ref, croot, tei_path, prev_ref, next_ref,
                             idmod) -> bool:
    """Is this id named by `@prev`/`@next` on either adjacent page?

    Read both, never just one, or a live id is reported as unreferenced.
    """
    if not ref:
        return False
    for cand in (prev_ref(ref), next_ref(ref)):
        if not cand:
            continue
        p = Path(tei_path(cand, croot))
        if not p.exists():
            continue
        if ident in idmod.referenced_ids(etree.parse(str(p)).getroot(),
                                         idmod.CROSS_FILE_POINTERS):
            return True
    return False


def _lang_of(el, default="en") -> str:
    while el is not None:
        v = el.get(XML_LANG)
        if v:
            return v
        el = el.getparent()
    return default


def _native(ctx) -> frozenset[str]:
    """The native languages of the page's book (`layout.native_langs`). With no book given,
    all but English."""
    if not (ctx and ctx.get("root")):
        return frozenset(LANGS) - {DEFAULT_LANG}
    return native_langs(Path(ctx["root"]))


def _opening_witness(body, q, r) -> None:
    """The `opens:` comment: present, leading, and one of the three.

    It must be the node right after `<pb>`; the generator may put another comment after it
    (no folio parsed).
    """
    # The walk starts at `<pb>`: a comment before it would otherwise pass, since "pb is the
    # first element" does not see comments.
    nodes = list(body)
    after = []
    for i, node in enumerate(nodes):
        if isinstance(node.tag, str) and node.tag == q("pb"):
            after = nodes[i + 1:]
            break
    lead = None
    for node in after:
        if node.tag is etree.Comment:
            lead = (node.text or "").strip()
        break
    if lead is None or not lead.startswith(OPENS_PREFIX):
        r.errors.append(
            "no <!-- opens: … --> immediately after <pb>. It records the one seam "
            "witness that exists only on the raster — whether the first line is "
            "indented or runs flush to the measure — and the coordinator writing "
            f"@part cannot recover it from the text. One of: "
            f"{', '.join(sorted(OPENS))}")
        return
    # The value, then optionally the generator's parenthetical saying where it came from.
    value = lead[len(OPENS_PREFIX):].split("(")[0].strip()
    if value not in OPENS:
        r.errors.append(
            f"<!-- opens: {value} --> is not one of the three "
            f"({', '.join(sorted(OPENS))}). The set is closed because a coordinator "
            "batches rulings on page turns off these, and a free-text "
            "witness has to be read one page at a time — which is the thing "
            "dispatching the pass was meant to stop.")


#: What a cross-reference is re-derived *within*. The generator marks one block of prose at
#: a time, so the check must cut the page the same way. A nested block is left to its own
#: turn.
FIGREF_BLOCKS = ("p", "quote", "note", "head", "item", "label", "cell",
                 "trailer", "l")

#: A block whose text is **not** scanned, and which still stops the walk: a caption reading
#: `Fig. 101. Reindeer-Harness` is the picture's own name and not a pointer at it.
FIGREF_OPAQUE = ("figDesc",)
#: What is not in the block's text as printed, and as corrected (`rulings/misprint`).
PRINTED, CORRECTED = FIGREF_OPAQUE + ("corr",), FIGREF_OPAQUE + ("sic",)


def _figref_flat(el, opaque: tuple[str, ...] = PRINTED
                 ) -> tuple[str, list[tuple[int, int, object]]]:
    """One block's own text, and where each `<ref>` in it starts and ends. `opaque` says
    whether that is the text as printed or as corrected.

    It must be the string the generator scanned: this block's text and its inline
    elements', the printed line breaks and note markers kept, without any nested block's.
    """
    out: list[str] = []
    marks: list[tuple[int, int, object]] = []
    at = 0

    def walk(node, top: bool) -> None:
        nonlocal at
        if not top and etree.QName(node).localname in (
                FIGREF_BLOCKS + opaque):
            return
        start = at
        if node.text:
            out.append(node.text)
            at += len(node.text)
        for kid in node:
            if isinstance(kid.tag, str):
                walk(kid, False)
            if kid.tail:
                out.append(kid.tail)
                at += len(kid.tail)
        if not top and etree.QName(node).localname == "ref":
            marks.append((start, at, node))

    walk(el, True)
    return "".join(out), marks


def _text_after(el, limit: int = 80) -> str:
    """The prose that follows an element, across whatever markup comes next.

    The element's tail plus its following siblings' text: a citation's locator is often on
    the far side of an element boundary (`Nelson, Plate LXXVI, Fig. 1`).
    """
    out = [el.tail or ""]
    for sib in el.itersiblings():
        if isinstance(sib.tag, str):
            out.append("".join(sib.itertext()))
        out.append(sib.tail or "")
        if sum(len(s) for s in out) >= limit:
            break
    return "".join(out)[:limit]


def _cites(el, form: str, ref: str, sigla: list[dict], store: dict,
           idx: dict, pats: Patterns) -> bool:
    """Does the page cite this name here, as the work this link names?

    All three must agree: the entity store claims the form for this entry, `Authorities
    Quoted` resolves the printed siglum to one work, and that work's `source:` entry is
    this one. The same call the generator made, over the same text.
    """
    if not any(c["id"] == ref for c in idx.get(form, [])):
        return False
    key = citations.cited(form, _text_after(el), sigla, pats)
    return bool(key) and citations.work_of(key, store) == ref


#: How a worklist line spells each kind of cross-reference, as the page prints it.
_FURNITURE = {"figure": "Fig. ", "plate": "Plate ", "page": "p. ",
              "chapter": "Chapter ", "text": "№ ", "commentary": "прим. "}


def _figrefs(root, r: Report, ctx: dict | None) -> tuple[int, int]:
    """Every `<ref>` mark re-derived from the page's own text, both directions.

    A `#mz` cross-reference is a rule reading printed text (the numerals after `Fig.`, the
    plate that scopes them, whether an authority in front says the plate is somebody
    else's), so it is re-derived on every run as an entity link is. What it guards against
    is a *working* link to the wrong picture: the book restarts figure numbering at 1 on
    every plate.

    Returns `(marked, unmarked)`. **A printed reference with no mark is a worklist line and
    not an error**: the page is out of date with the rule, not wrong.
    """
    text_root = Path(ctx["root"]) if ctx and ctx.get("root") else Path(".")
    cited = apparatus.authority_names(text_root)
    pats = reference_patterns(text_root)
    from .refs import norm_ref
    page = (ctx or {}).get("page_ref") or ""
    ruled = {label for (ref, label), means in references_here(text_root).items()
             if means == "none" and page and ref == norm_ref(page)}
    marked = unmarked = 0
    # **The elements, never their `id()`s.** An lxml element is a proxy made on demand: once
    # freed, its address may be reused, so an id set would pass or fail on heap state.
    # Holding the proxy keeps it the node's one proxy.
    seen = set()
    for block in root.iter():
        if not isinstance(block.tag, str):
            continue
        if etree.QName(block).localname not in FIGREF_BLOCKS:
            continue
        flat, marks = _figref_flat(block)

        def wanted(flat: str, spans: list[dict]) -> dict[tuple[int, int], dict]:
            return {(s["start"], s["end"]): s
                    for s in figrefs.left_out(spans, ruled.__contains__)
                    if not figrefs.foreign_citation(flat[:s["start"]], cited, pats)}

        printed_here = figrefs.scan(flat, pats)
        want = wanted(flat, printed_here)
        # The same, for a correction's own references: they stand in the text as corrected.
        if next(block.iter(f"{{{TEI_NS}}}corr"), None) is not None:
            fixed, every = _figref_flat(block, CORRECTED)
            mended = [(-1 - a, -1 - b, el) for a, b, el in every
                      if any(True for _ in el.iterancestors(f"{{{TEI_NS}}}corr"))]
            derived = wanted(fixed, figrefs.scan(fixed, pats))
            # Keyed apart from the print's own places, which they would collide with.
            want |= {(a, b): derived[-1 - a, -1 - b] for a, b, _ in mended
                     if (-1 - a, -1 - b) in derived}
            marks = marks + mended
        seen.update(el for _, _, el in marks)
        # **A footnote reference is re-derived here too, by its own rule**: it is a `#mz`
        # `<ref>`, but no cross-reference, so `figrefs.unmark` refuses it. The mark must
        # wrap exactly the marker `@n` names (`keying_spec.md` §2.10), and must not fall
        # inside a figure's locant run, computed as the generator computes it.
        locants = [at for s in printed_here if s["kind"] == "figure"
                   and (at := figrefs.locant_run(flat, s["end"], pats))]
        for start, end, el in marks:
            if el.get("type") == "note":
                n, span = el.get("n"), "".join(el.itertext())
                want_char = (NOTE_MARKERS[int(n)]
                             if n and n.isdigit() and int(n) < len(NOTE_MARKERS)
                             else None)
                if span != want_char:
                    r.errors.append(
                        f"<ref type='note' n={n!r}> wraps {span!r}, which is not "
                        f"the marker that number is printed as. The mark stands "
                        f"over the printed superscript and nothing else")
                elif any(a <= start < b for a, b in locants):
                    r.errors.append(
                        f"<ref type='note' n={n!r}> marks a superscript inside a "
                        f"figure's sub-part locants — `(Fig. 155, d², e¹)` names "
                        f"details of one picture and anchors no note")
                continue
            marked += 1
            resp = el.get("resp")
            handle = figrefs.unmark(el.get("type"), el.get("n"), el.get("cRef"))
            span = " ".join("".join(el.itertext()).split())
            if handle is None:
                r.errors.append(
                    f"<ref type={el.get('type')!r} n={el.get('n')!r} "
                    f"cRef={el.get('cRef')!r}> {span[:24]!r} is not a "
                    f"cross-reference this corpus can read. @type is one of "
                    f"{', '.join(figrefs.KINDS)}, @n is the number the page "
                    f"prints, and @cRef — only on a figure — is the plate that "
                    f"scopes it, spelt `Plate XXI`")
                continue
            if resp is not None and resp not in RESP_RANKS:
                r.errors.append(f"<ref n={el.get('n')!r}> carries resp={resp!r}, "
                                f"which is not a declared rank")
            # Taken off the expected set whatever the rank: a `#llm` mark marks a printed
            # reference as well as a rule's does. Only `#mz` is re-derivable.
            hit = want.pop((start, end), None)
            if resp != RULED:
                continue
            if hit is None:
                r.errors.append(
                    f'<ref n={el.get("n")!r} resp="{RULED}"> {span[:24]!r} no '
                    f"longer derives: the page's text no longer prints a "
                    f"cross-reference here. Re-run `harness tei generate` for "
                    f'this page, or judge the span yourself and set '
                    f'resp="{PROPOSED}"')
            elif (hit["kind"], hit["number"], hit["plate"], hit.get("text", "")) != (
                    handle["kind"], handle["number"], handle["plate"],
                    handle.get("text", "")):
                says = f"{hit['kind']} {hit['number']}"
                if hit["plate"]:
                    says += f", on Plate {hit['plate']}"
                if hit.get("text"):
                    says += f", of № {hit['text']}"
                r.errors.append(
                    f'<ref n={el.get("n")!r} resp="{RULED}"> — the page prints '
                    f"{says} here. A rule-applied mark that disagrees with the "
                    f"rule is the stale stamp {RULED} exists to prevent")
        # The other direction: what the page prints and no mark covers.
        unmarked += len(want)
        for s in sorted(want.values(), key=lambda s: s["start"]):
            printed = _FURNITURE.get(s["kind"], "") + s["number"]
            if s["plate"]:
                printed += f" (Plate {s['plate']})"
            if s.get("text"):
                printed += f" (№ {s['text']})"
            r.worklist.append(
                f"{printed} is printed here and carries no <ref> mark: the page was "
                f"generated before the rule found it — `harness tei generate`")

    # An unchecked `#mz` looks like a checked one, so a `<ref>` outside every scanned block
    # (inside a `<figDesc>`, or loose in the body) is an error, not a silent pass.
    for el in root.iter(f"{{{TEI_NS}}}ref"):
        if el in seen:
            continue
        marked += 1
        r.errors.append(
            f"<ref n={el.get('n')!r}> stands outside every block this gate "
            f"scans, so nothing re-derives it. A cross-reference belongs in the "
            f"prose that prints it; a caption names its own picture and carries "
            f"none")
    return marked, unmarked


# ---------------------------------------------------------------- the rules
#
# One function per `── rule: name ──` banner in `validate`. **Argument order is `(root, q,
# ctx, r)`**, inputs before the report they append to; the helpers above (`_check_ids`,
# `_opening_witness`, `_figrefs`) differ.
#
# A rule that produces a counter **returns it**: `r.metrics` is assigned whole at the end
# of `validate`, so a count a rule kept to itself would vanish.


#: A roman folio, as the front matter prints it (keying spec §2.12).
ROMAN_FOLIO = re.compile(r"[IVXLCDM]+|[ivxlcdm]+")


def _rule_line_and_division(root, q, ctx, r: Report) -> None:
    """Neither element belongs in a page file. ALTO holds the line record, and a
    page is div-less because a chapter spans a hundred of them —
    `docs/edition.md` carries the reasoning."""
    # `<lb n>` is not a line record but the print's own apparatus: the 1900 *Materials*
    # numbers its texts' lines in the margin (`generate.margin_numbers`).
    # `<lb resp>` says whose the text is from there on: a line the editor has answered for
    # on a page nobody has checked whole (`generate._line_marks`).
    for lb in root.iter(q("lb")):
        n = lb.get("n")
        if not (n.isdigit() if n is not None else lb.get("resp")):
            r.errors.append("<lb/> present — ALTO holds the line record; only the "
                            "margin's printed line number, <lb n>, or a line the editor "
                            "answered for, <lb resp>, belongs here")
            break
    marked = [lb for lb in root.iter(q("lb")) if lb.get("resp") == RATIFIED]
    if ctx is not None and marked:
        mine = checked(ctx["page_ref"], Path(ctx["root"])) or ()
        if len(marked) > len(mine):
            r.errors.append(f"PROVENANCE: {len(marked)} line(s) say resp="
                            f"{RATIFIED!r}, and the editor has answered for {len(mine)} "
                            "line(s) of this page. Regenerate the page")
    if root.find(f".//{q('div')}") is not None:
        r.errors.append("<div> present — page files are div-less")


def _rule_notes(root, q, ctx, r: Report) -> None:
    """Marker and note: at the foot, numbered, or explained by a continuation.

    A note's place is the foot. The marker stays in the prose where the printer set it,
    wrapped in a `<ref type="note">`, and one printed twice is two references (`1-147`,
    `1-226`); a space the print sets before it is kept (`1-100`).
    """
    comments_text = " ".join(c.text or "" for c in root.iter(etree.Comment))
    for note in root.iter(q("note")):
        # A footnote is at the foot. The *Materials*' commentary («Примѣчанія»)
        # is set after its text, and is `type="commentary" place="end"`.
        want = "end" if note.get("type") == "commentary" else "bottom"
        if note.get("place") != want:
            r.errors.append(f"a <note> lacks place='{want}'")
        # Silent on a note that is a direct child of <body>.
        if (note.get("n") is None and NOTE_CONT_COMMENT not in comments_text
                and etree.QName(note.getparent()).localname != "body"):
            r.errors.append("<note> without n= but no continuation comment present")
        if note.get("n") is not None and not note.get("n").isdigit():
            r.warnings.append(f"<note n='{note.get('n')}'>: non-integer marker "
                              "(book uses integers) — confirm against image")


def _rule_unexpanded_handle(root, q, ctx, r: Report) -> None:
    """An `index=` on an element carrying a Tier-1 `xml:lang`: a shape `tei
    generate` does not write, since a ruled form's glyphs sit in a
    `<seg resp="#gt">` and only an unruled `<foreign>` keeps a handle.

    Silent where the element carries no Tier-1 `xml:lang`: that is the ordinary unruled
    handle, which `foreign-lang` already reports.
    """
    for el in root.iter():
        if (isinstance(el.tag, str) and el.get("index") is not None
                and is_tier1(_lang_of(el, ""), _native(ctx))):
            r.errors.append(
                f"<{etree.QName(el).localname} index='{el.get('index')}'> was "
                "never expanded — the generator writes the form into every "
                "handle; `harness tei generate` rebuilds the page")


def _rule_foreign_lang(root, q, ctx, r: Report) -> None:
    """A `<foreign>` with no `@xml:lang` is an unruled form, and an error.

    `harness tei generate` writes one per unruled `tier1_terms` hit precisely so
    `rulings/language` has to answer each: a language, and the generator sets the form's
    glyphs at `#gt`; or `none`, and it unwraps. `none` is a real answer, because the
    detector fires on inventory marks and cannot tell a Chukchee form from a German
    surname (`Döring` on `1-022`).
    """
    if ctx and ctx.get("root"):
        said = {v for el in root.iter() if isinstance(el.tag, str) and (v := el.get(XML_LANG))}
        r.errors += [f"xml:lang='{v}' is in neither `native_langs` nor `prose_langs` of the "
                     "book's project.json: a wrong ruling, or a language to add there"
                     for v in unlisted_langs(said, Path(ctx["root"]))]
    for el in root.iter(q("foreign")):
        if el.get(XML_LANG):
            continue
        span = " ".join("".join(el.itertext()).split())[:40]
        held = f"index={el.get('index')!r}" if el.get("index") else repr(span)
        r.errors.append(
            f"<foreign {held}> carries no xml:lang — language unjudged. Rule one in "
            "`rulings/language`, or `none`: an inventory mark is not by itself "
            "a foreign form, and a name in an ordinary European orthography is "
            "not one at all")


def _rule_entities(root, q, ctx, r: Report, store=None):
    """Proper nouns, and the entity references over them. The page marks *category*;
    identity resolves here, against `edition/entities/`.

    Returns `(store, names, untyped, refs, ruled)`: the store too, because
    `relink-missing` needs the same one.
    """
    # The caller may supply `store`, unlike `tier1_terms`, which must be re-read from
    # `gt/ocr/`: the store is the reference identity resolves against, nothing the page
    # holds, so sharing the read merges no two witnesses.
    store = load(Path(ctx["root"]) if ctx and ctx.get("root") else Path(".")) \
        if store is None else store
    idx = alias_index(store)
    autos = auto_forms(idx)
    dis = disambiguations(idx)
    # The printed resolution table, for the names the alias table cannot resolve
    # alone: `Nelson` is a man and a book, and a locator after it says which.
    text_root = Path(ctx["root"]) if ctx and ctx.get("root") else Path(".")
    sigla, pats = apparatus.sigla(text_root), reference_patterns(text_root)
    names = untyped = refs = ruled = 0
    # This page's occurrence rulings, as `(form, entry, rank)`: what a link the
    # generator wrote at `#llm` or `#gt` re-derives from. None where the caller
    # names no page, which leaves those links checked for resolution only.
    occurrence_rows = None
    if ctx and ctx.get("page_ref"):
        from .refs import norm_ref
        from .rulings import occurrence_form, occurrences
        page = norm_ref(ctx["page_ref"])
        occurrence_rows = {(f, o.entity, o.rank) for (rf, _, f), o in occurrences(
            Path(ctx.get("root") or ".")).items() if rf == page}
    # The `once` forms this page has already spent its rule-link on. This checks the *count*
    # (two `#mz` links on one form), not that the link sits on the first occurrence.
    spent: dict[str, str] = {}
    for el in root.iter(q("name"), q("rs")):
        local = etree.QName(el).localname
        kind = el.get("type")
        if local == "name":
            names += 1
            if kind is None:
                untyped += 1
            elif kind not in NAME_TYPES:
                r.errors.append(
                    f"<name type={kind!r}> is not a declared type "
                    f"({', '.join(sorted(NAME_TYPES))})")
            for attr in NAME_IDENTITY_ATTRS:
                if el.get(attr) is not None:
                    r.errors.append(
                        f"<name @{attr}> spells identity a way this corpus does "
                        f"not — @ref is the one spelling, and it holds a "
                        f"`class:slug` pointing into edition/entities/")
        span = " ".join(_printed(el).split())
        ref = el.get("ref")
        if local == "rs" and not ref:
            r.errors.append(
                f"<rs> {span[:40]!r} carries no @ref. `rs` is this corpus's "
                "entity reference and nothing else — it says which entity a "
                "string names, so one with no referent marks nothing. Give it a "
                "@ref or unwrap it")
            continue
        if ref is None:
            continue
        refs += 1
        if ref.startswith(f"{DISAMBIG}:"):
            ruled += _disambig_ref(el, local, ref, span, dis, idx, spent, r)
            continue
        rec = store.get(ref)
        if rec is None:
            try:
                split_id(ref)
                why = "no such entity in edition/entities/"
            except ValueError as e:
                why = str(e).split(": ", 1)[-1]
            r.errors.append(
                f"<{local} ref={ref!r}> resolves to nothing — {why}. Either the "
                f"entry has not been written (`harness entity new {ref}`) or the "
                f"reference is wrong")
            continue
        # A type from the page and a class from the store are two witnesses to one fact, so
        # they are compared. An *untyped* <name ref> is fine, and the class must not fill
        # it in: only a reader of the page can say what kind of name it marked.
        if local == "name" and kind is not None:
            want = ENTITY_CLASSES[rec["class"]]
            if want != kind:
                says = repr(want) if want else "(none — it is never a <name>)"
                r.errors.append(
                    f"<name type={kind!r} ref={ref!r}> — {ref} is class "
                    f"{rec['class']!r}, whose name-type is {says}. One of the "
                    f"two is about the wrong entity")
        # **A rule may mark a proper noun only where the class guarantees one.**
        # A `<name>` asserts that the page marked a proper noun. The geographic classes'
        # aliases are named things by construction; elsewhere an alias can be a common noun
        # (`people:` carries *the Reindeer people*, `event:` *the Expedition*), so a rule's
        # link stays `<rs>`, which asserts reference and nothing else.
        if local == "name" and el.get("resp") == RULED \
                and rec["class"] not in GEO_CLASSES:
            r.errors.append(
                f"<name ref={ref!r} resp=\"{RULED}\"> — {rec['class']!r} is not a "
                f"geographic class, so no rule may promote this link to a "
                f"<name>. An alias outside {'/'.join(GEO_CLASSES)} can be a "
                f"common noun, and a <name> around one invents an entity the "
                f"book does not have. Use <rs>, or judge the span yourself and "
                f"set resp=\"{PROPOSED}\"")
        if local == "rs" and kind is not None:
            r.errors.append(
                f"<rs type={kind!r} ref={ref!r}> — an rs carries no @type here. "
                f"The class is the ref's prefix, so a second copy of it can only "
                f"disagree with the first")
        if rec["status"] != "ratified":
            r.worklist.append(
                f"<{local} ref={ref!r}> points at a proposed entry — resolvable, "
                f"but nobody has audited it. `harness entity ratify {ref}` after "
                f"reading it against the pages it claims")
        resp = el.get("resp")
        if resp is not None and resp not in RESP_RANKS:
            r.errors.append(f"<{local} ref={ref!r}> carries resp={resp!r}, which "
                            f"is not a declared rank")
        elif resp in (PROPOSED, ADOPTED) and occurrence_rows is not None:
            # **A link at a ruling's rank asserts `rulings/entity_link`** and is
            # re-derived from it: some row on this page must rule this form to this entry
            # at this rank.
            if (occurrence_form(span), ref, resp) not in occurrence_rows:
                r.errors.append(
                    f"<{local} ref={ref!r} resp=\"{resp}\"> {span!r} does not "
                    f"re-derive: no row of rulings/entity_link for this page "
                    f"rules this form to this entry at this rank. Re-run `harness "
                    f"tei generate`")
        elif resp == RULED:
            ruled += 1
            # Re-derived from the store as it stands: see `RULED`.
            form = " ".join(span.split())
            if form not in idx:
                # **The page's case, back to the store's spelling, by the generator's own
                # rule.** `entities.match` reaches a row by its case and every case above
                # (`lookup.case_variants`): `CHUKCHEE` in a heading, `Small-pox` opening a
                # sentence. Only a single hit spanning the whole text resolves.
                whole = [h for h in match(form, idx)
                         if h["start"] == 0 and h["end"] == len(form)]
                if len(whole) == 1:
                    form = whole[0]["form"]
            owner = autos.get(form)
            if owner is not None and idx[form][0]["scope"] == "first":
                # A second `#mz` link on a `once` form derives from nothing.
                if form in spent:
                    owner = None
                else:
                    spent[form] = owner
            if owner is None and _cites(el, form, ref, sigla, store, idx, pats):
                # The printed citation form is the other way a rule may resolve a name,
                # and is re-derived just the same.
                owner = ref
            if owner is None:
                claims = idx.get(form, [])
                if not claims:
                    why = (f"the store has no alias {form!r} — it was removed, "
                           f"or the text was edited after the link was made")
                elif len(claims) > 1:
                    why = (f"{form!r} is now claimed by "
                           f"{' and '.join(sorted(c['id'] for c in claims))}, so "
                           f"it is ambiguous and no rule may resolve it to one "
                           f"of them — the rule's link is now "
                           f"{disambig_id(form, claims)}")
                elif not claims[0]["auto"]:
                    why = f"{form!r} is `auto: no` — it needs a reader, not a rule"
                elif claims[0]["scope"] == "first" and form in spent:
                    why = (f"{form!r} is `auto: once` and this page already "
                           f"links it to {spent[form]}. The convention is one "
                           f"link per page, on the first occurrence; the rest "
                           f"stay bare")
                else:
                    why = (f"{claims[0]['id']} is {store[claims[0]['id']]['status']}"
                           f", and a rule may only apply a ratified entry")
                r.errors.append(
                    f"<{local} ref={ref!r} resp=\"{RULED}\"> no longer derives: {why}. "
                    f"Re-run `harness tei generate` for this page, or judge the "
                    f"span yourself and set resp=\"{PROPOSED}\"")
            elif owner != ref:
                r.errors.append(
                    f"<{local} ref={ref!r} resp=\"{RULED}\"> — the store now resolves "
                    f"{form!r} to {owner}. A rule-applied link that disagrees "
                    f"with the rule is the stale stamp {RULED} exists to prevent")

    return store, names, untyped, refs, ruled


def _matched_disambig(span: str, idx: dict) -> dict | None:
    """The contested hit `entities.match` makes of the whole span, as the
    generator reads it, or None. **A contested spelling may be no row's**: a
    Russian row reaches its every case (`russian.variants`), so «Якутскомъ» is
    contested between the town's «Якутскъ» and the adjective «Якутскій» though
    neither card spells it, and `entities.disambiguations`, which groups the
    rows' own spellings, does not list it."""
    from .entities import match
    text = unicodedata.normalize("NFD", span)
    hits = [h for h in match(text, idx)
            if h["start"] == 0 and h["end"] == len(text) and h.get("disambig")]
    return hits[0] if hits else None


def _disambig_ref(el, local: str, ref: str, span: str, dis: dict, idx: dict,
                  spent: dict[str, str], r: Report) -> int:
    """Check one `disambig:` reference; 1 if it is a rule's (`#mz`), else 0.

    **It resolves against the claims, not a file**, since a disambiguation is
    derived (`entities.disambiguations`): `disambig:eskimo` exists exactly while two
    entities claim *Eskimo*, and a reference to it must fail once only one does.

    **A rule's link is re-derived on the same terms as any other `#mz` link**:
    the span is still one of the contested spellings, every claimant is still
    ratified, and the page links this card once. One at `#llm` is a reading (a
    reader declining to choose is a reading too); then only resolution is
    checked.
    """
    held = dis.get(ref)
    hit = _matched_disambig(span, idx) if held is None or " ".join(span.split()).casefold() \
        not in {f.casefold() for f in held["forms"]} else None
    if hit is not None and hit["disambig"] == ref:
        # `match` sets `disambig` only where every claim is ratified, so the
        # hit is its own witness of the claimants' status.
        held = {"ids": hit["ids"], "forms": [" ".join(span.split())]}
        idx = {**idx, held["forms"][0]: [{"id": i, "status": "ratified"}
                                         for i in hit["ids"]]}
    if held is None:
        r.errors.append(
            f"<{local} ref={ref!r}> resolves to nothing — no two entities claim "
            f"that form any more, so there is nothing to disambiguate. Link the "
            f"one entity the store now resolves it to, or re-run `harness tei "
            f"generate` for this page")
        return 0
    if local == "name":
        r.errors.append(
            f"<name ref={ref!r}> — a disambiguation is 'one of "
            f"{', '.join(held['ids'])}', never a proper noun of one category. "
            f"Use <rs>")
    resp = el.get("resp")
    if resp is not None and resp not in RESP_RANKS:
        r.errors.append(f"<{local} ref={ref!r}> carries resp={resp!r}, which "
                        f"is not a declared rank")
        return 0
    if resp != RULED:
        return 0
    form = " ".join(span.split())
    why = ""
    if form.casefold() not in {f.casefold() for f in held["forms"]}:
        why = (f"{form!r} is not one of the contested spellings "
               f"({', '.join(held['forms'])}) — the text was edited after the "
               f"link was made")
    elif not all(c["status"] == "ratified" for f in held["forms"]
                 if f.casefold() == form.casefold() for c in idx.get(f, [])):
        # **The claims of the spelling the page prints**, as the generator reads
        # them (`entities.match`), not every claimant the card lists: a card
        # can join spellings whose claims differ, as a card file's form does a
        # member's own alias in another case (`Raven`, `raven`). A card file's
        # claims stand at the card's status (`entities.card_claims`).
        claimants = sorted({c["id"] for f in held["forms"]
                            if f.casefold() == form.casefold() for c in idx.get(f, [])})
        why = (f"not every claimant of {form!r} is ratified "
               f"({', '.join(claimants)}), and a rule may only apply audited "
               f"entries")
    elif f"{ref}\t{form.casefold()}" in spent:
        # Once a page **per spelling** (`entities.rule_links`): the plural
        # beside its singular takes a link of its own.
        why = (f"this page already links {form!r} to {ref}; a disambiguation is "
               f"linked once a page per spelling, on its first occurrence")
    else:
        spent[f"{ref}\t{form.casefold()}"] = ref
    if why:
        r.errors.append(
            f"<{local} ref={ref!r} resp=\"{RULED}\"> no longer derives: {why}. "
            f"Re-run `harness tei generate` for this page, or judge the span "
            f"yourself and set resp=\"{PROPOSED}\"")
    return 1


def _glyph_child(el):
    """The `<seg>` holding a language claim's glyphs, or None for a span that
    holds its own text — the shape a ruled language is generated in
    (`generate._tier1_spans`): no text of its own, one `<seg>` child."""
    kids = [c for c in el if isinstance(c.tag, str)]
    if (len(kids) == 1 and etree.QName(kids[0]).localname == "seg"
            and not (el.text or "").strip() and not (kids[0].tail or "").strip()):
        return kids[0]
    return None


def _lang_claim_rank(el, name, span, resp, ctx, r: Report, ratified: bool) -> None:
    """The rank of a **language** claim, which holds no glyph of its own.

    `#llm` is a proposal and `#ed` a human's act, as anywhere. `#mz` and `#gt`
    assert a store and are **re-derived from it here**, so a claim the store no
    longer backs fails rather than standing: `#mz`, that every claim on the form
    in the entity store is ratified and names this language
    (`entities.alias_langs`); `#gt`, that the language table rules it so,
    ratified — for this form, or for this form on this page
    (`rulings.languages`, `rulings.languages_here`). The line of a ruling on one place
    is not checkable from the page, which carries no line ids, so the page is.

    A misprint's language is its correction's (`generate._lang_resolver`), so a claim on a
    whole `<sic>` is looked up as the `<corr>` beside it.
    """
    lang = el.get(XML_LANG)
    if resp is None:
        r.errors.append(f"PROVENANCE: <{name} xml:lang='{lang}'> {span!r} carries no "
                        f"@resp — say whose the language is; use resp='{PROPOSED}'")
        return
    if resp not in RESP_RANKS:
        r.errors.append(f"PROVENANCE: <{name}> resp={resp!r} is not a declared rank "
                        f"({', '.join(sorted(RESP_RANKS))})")
        return
    if resp in (PROPOSED, RATIFIED):
        if ratified and resp == PROPOSED:
            r.worklist.append(f"unratified language: <{name} xml:lang='{lang}'> "
                              f"{span!r} still at {PROPOSED}")
        return
    if ctx is None or not ctx.get("root"):
        r.errors.append(f"PROVENANCE: <{name}> {span!r} claims resp={resp!r} for its "
                        "language, which only the stores can back, and this run has "
                        "no root to read them from")
        return
    from . import rulings
    from .entities import alias_langs
    from .refs import ref_of_line
    root_p = Path(ctx["root"])
    form = unicodedata.normalize("NFD", "".join(el.itertext())).strip()
    sic = next((a for a in el.iterancestors() if etree.QName(a).localname == "sic"), None)
    if sic is not None and "".join(sic.itertext()).strip() == "".join(el.itertext()).strip():
        for corr in sic.itersiblings():
            if isinstance(corr.tag, str) and etree.QName(corr).localname == "corr":
                form = unicodedata.normalize("NFD", "".join(corr.itertext())).strip()
    if resp == RULED:
        if alias_langs(alias_index(load(root_p))).get(form) != lang:
            r.errors.append(
                f"PROVENANCE: <{name} xml:lang='{lang}'> {span!r} claims {RULED}, a "
                "language a rule took from the entity store, but no ratified alias "
                "set gives this form that language alone. Regenerate the page")
        return

    def says(v) -> bool:
        # A ruling of several codes is `mul` on the page (`rulings.tei_lang`).
        return v is not None and v[1] == "ratified" and rulings.tei_lang(v[0]) == lang

    backed = says(rulings.languages(root_p).get(form)) or any(
        f == form and ref_of_line(line) == ctx["page_ref"] and says(v)
        for (line, f), v in rulings.languages_here(root_p).items())
    if not backed:
        r.errors.append(
            f"PROVENANCE: <{name} xml:lang='{lang}'> {span!r} claims {resp!r} for its "
            "language, but rulings/language and rulings/language_here hold no ratified ruling of "
            "this form in this language. Regenerate the page")


def _rule_provenance(root, q, ctx, r: Report, ratified: bool = False) -> None:
    """THE check: provenance rank, not agreement with an upstream file.

    Every Tier-1 element declares who read it. A generated page may claim only `#llm`, or
    a `#gt` that re-derives; `#ed` is a human's act. A missing rank is as much an error as
    an over-claim: an unmarked span is indistinguishable from a ratified one to anything
    that does not check.

    **Never a verbatim-substring test against an upstream file** (`docs/decisions.md`,
    "What the firewall is not"). And no check that `@resp` resolves to a `<respStmt>` in
    this file: the ranks are declared once, in the corpus teiHeader, and a page is a
    fragment that defers to it.
    """
    # The page's ratified tokens, read from the store and not the context payload. The
    # generator set the `#gt` glyphs from this same `tier1_terms`, so on a fresh page this
    # is one witness; what it catches is a page older than the `gt/ocr/` under it.
    adopted: set[str] = set()
    rank = GT_RANK
    if ctx is not None:
        # **An unreviewed page says so on its body, and only such a page does**: its prose
        # carries no rank of its own, so unmarked it reads as text a human checked.
        rank = text_source(ctx["page_ref"], Path(ctx["root"]))[1]
        body = root.find(f".//{{{TEI_NS}}}body")
        said = body.get("resp") if body is not None else None
        want = None if rank == GT_RANK else rank
        if body is not None and said != want:
            r.errors.append(
                f"PROVENANCE: <body> says resp={said!r}, and this page's text "
                f"stands at {rank!r}, so it should say {want!r}. Regenerate the page")
        # And its zones on `<text>`, for the same reason and in both directions.
        zones = zone_source(ctx["page_ref"], Path(ctx["root"]))[1]
        text = root.find(f".//{{{TEI_NS}}}text")
        said = text.get("resp") if text is not None else None
        want = None if zones == GT_RANK else zones
        if text is not None and said != want:
            r.errors.append(
                f"PROVENANCE: <text> says resp={said!r}, and this page's zones "
                f"stand at {zones!r}, so it should say {want!r}. Regenerate the page")
        # And each figure, whose box or caption may be a model's on a page that is not.
        from .figures import figure_boxes
        want = sorted(f["resp"] for f in figure_boxes(ctx["page_ref"], Path(ctx["root"])))
        said = sorted(f.get("resp") or GT_RANK
                      for f in root.iter(f"{{{TEI_NS}}}figure"))
        if len(said) == len(want) and said != want:
            r.errors.append(
                f"PROVENANCE: the page's figures say {said}, and their boxes and "
                f"captions stand at {want}. Regenerate the page")
    mine = checked(ctx["page_ref"], Path(ctx["root"])) if ctx is not None else None
    if ctx is not None and (rank == GT_RANK or mine):
        from .context import tier1_terms
        # `keys=False`: only `text` is read, and the `key` column costs a walk of every
        # keyed page.
        # On a page nobody has checked whole, only the lines the editor answered for.
        adopted = {t["text"] for t in tier1_terms(ctx["page_ref"],
                                                  Path(ctx["root"]), keys=False)
                   if mine is None or t["line"] in mine}
    for el in root.iter():
        if not isinstance(el.tag, str) or not is_tier1(el.get(XML_LANG), _native(ctx)):
            continue
        name = etree.QName(el).localname
        span = " ".join("".join(el.itertext()).split())[:40]
        resp = el.get("resp")
        if (corr := el.getparent()) is not None and corr.tag == f"{{{TEI_NS}}}corr" and resp:
            # A corrected native word: only its language is claimed here. Its letters are
            # the erratum's, which `_rule_errata` re-derives, and only the editor's.
            _lang_claim_rank(el, name, span, resp, ctx, r, ratified)
            if corr.get("resp") != ADOPTED:
                r.errors.append(f"PROVENANCE: <corr> {span!r} corrects a native word at "
                                f"{corr.get('resp')!r}; only the editor may")
            continue
        if (glyphs := _glyph_child(el)) is not None:
            # The nested shape: the language and its rank here, the glyphs and
            # theirs on the inner `<seg>`. Each is checked as what it claims.
            _lang_claim_rank(el, name, span, resp, ctx, r, ratified)
            el, name, resp = glyphs, "seg", glyphs.get("resp")
            if resp is None and el.get("index") is not None:
                continue              # `_rule_unexpanded_handle` names this one
        if resp is None:
            r.errors.append(
                f"PROVENANCE: <{name} xml:lang='{el.get(XML_LANG)}'> {span!r} carries "
                f"no @resp — every Tier-1 span states who read it; use resp='{PROPOSED}'")
        elif resp not in RESP_RANKS:
            r.errors.append(
                f"PROVENANCE: <{name}> resp={resp!r} is not a declared rank "
                f"({', '.join(sorted(RESP_RANKS))})")
        elif resp == RULED:
            # Refused in *both* modes: left to fall through, a ratified page would report
            # this firewall breach as pending work. A rule link *enclosing* a handle is
            # untouched: it holds no glyphs, and the element inside keeps its own rank.
            r.errors.append(
                f"PROVENANCE: <{name}> {span!r} claims resp={RULED!r}, which says "
                f"a rule applied it. No rule may originate a Tier-1 reading — "
                f"{RULED} goes on a link, a milestone or a language, and never on "
                f"a glyph")
        elif resp == ADOPTED:
            # Checked, not accepted (`ADOPTED`).
            text = unicodedata.normalize("NFD", "".join(el.itertext())).strip()
            if text not in adopted:
                r.errors.append(
                    f"PROVENANCE: <{name}> {span!r} claims resp={ADOPTED!r} but "
                    "is not a token in this page's ground truth" +
                    ("" if adopted else
                     " — gt/ocr/ does not hold this page, so nothing on it can "
                     "be adopted") +
                    ". The rank is verified against gt/ocr/ on every run, so it "
                    "also fails once the ground truth is corrected under it")
        elif not ratified and resp != PROPOSED:
            r.errors.append(
                f"PROVENANCE: <{name}> {span!r} claims resp={resp!r} "
                f"({RESP_RANKS[resp]}) — a page may carry only {PROPOSED!r} or, "
                f"re-derived from gt/ocr/, {ADOPTED!r}; rank rises by a human "
                "act, never by a pass asserting it")
        elif ratified and resp != RATIFIED:
            r.worklist.append(
                f"unratified: <{name}> {span!r} still at resp={resp!r} "
                f"({RESP_RANKS[resp]}) — needs a reading against the page")


def _rule_lang_and_glyphs(root, q, ctx, r: Report) -> tuple[int, int]:
    """Declared language codes, and codepoint hygiene **by scope**.

    Inside a Tier-1 span the lookalike greps fire, as worklist: a character resembling a
    notation mark is a question a human answers. Outside one, English prose reproduces the
    print *including* curly quotes, so the same character is correct. **The two tables
    must not be merged** (`test_lookalike_scope.py`).

    A **mark licence** violation is not scoped, and is an error: an impossible mark/base
    sequence is wrong in any language, with no reading for a human to choose between.

    **Returns `(tier1_spans, tier1_adopted)`**: this rule counts them, not `provenance`.
    """
    tier1_spans = 0
    tier1_adopted = 0
    rules = keying.rules(Path(ctx["root"]) if ctx and ctx.get("root") else Path("."))
    odd: Counter[str] = Counter()           # spellings ruled to be the print's own
    everywhere: frozenset[str] = frozenset()        # and those so in the whole book
    if ctx and ctx.get("root") and ctx.get("page_ref"):
        from .refs import norm_ref, ref_of_line
        from .rulings import as_printed, meant
        page = norm_ref(ctx["page_ref"])
        everywhere = meant(Path(ctx["root"]))
        odd.update(form for line, form in as_printed(Path(ctx["root"]))
                   if ref_of_line(line) == page)
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        lang = _lang_of(el)
        own_text = (el.text or "") + "".join(ch.tail or "" for ch in el)
        own_text = unicodedata.normalize("NFD", own_text)
        if is_tier1(lang, _native(ctx)):
            if is_tier1(el.get(XML_LANG), _native(ctx)):
                tier1_spans += 1
                # The glyphs' rank: the inner `<seg>`'s on a nested span, where
                # the outer `@resp` is the language's.
                held = _glyph_child(el)
                tier1_adopted += 1 if (held if held is not None else el).get(
                    "resp") == ADOPTED else 0
            as_ruled = odd[own_text.strip()] > 0
            odd[own_text.strip()] -= as_ruled
            as_ruled |= own_text.strip() in everywhere
            for ch_ in own_text if not as_ruled else "":
                if ch_ in rules.lookalike_greps:
                    r.worklist.append(
                        f"[{lang}] <{etree.QName(el).localname}> "
                        f"{rules.lookalike_greps[ch_]} in {own_text.strip()[:40]!r}")
            for seq, msg in rules.lookalike_seq_greps.items():
                if seq in own_text:
                    r.worklist.append(
                        f"[{lang}] <{etree.QName(el).localname}> "
                        f"{msg} in {own_text.strip()[:40]!r}")
        # Not scoped to Tier-1, unlike the greps above.
        for h in unlicensed_marks(own_text, rules):
            r.errors.append(
                f"MARK LICENCE: {h['mark']} on {h['base']} — licensed only on "
                f"{h['licensed_on']} (keying spec 2.6) in {h['context']!r}")
        if not is_tier1(lang, _native(ctx)):
            bad = sorted({c for c in own_text if c in FORBIDDEN_PROSE})
            if bad:
                r.errors.append(
                    f"non-ASCII quote/apostrophe {[f'U+{ord(c):04X}' for c in bad]} "
                    f"in {lang!r} prose: {own_text.strip()[:60]!r}")
        v = el.get(XML_LANG)
        # Measured without a script subtag (`ckt-Cyrl`).
        if v and not is_tier1(v, _native(ctx)) and len(base(v)) not in (2, 3):
            r.warnings.append(f"suspicious xml:lang '{v}'")
    return tier1_spans, tier1_adopted


def _rule_tier1_unglossed(root, q, ctx, r: Report) -> int:
    """A Tier-1 span neither glossed nor identified, so a reader can do nothing with it.

    A warning and not an error: the book genuinely leaves forms bare, and no model may
    write a gloss the page does not carry.

    **Glossed is decided by `xml:id` membership.** An id exists only where something points
    at it, so a span with no id has no incoming gloss, and must not be guessed one by
    containment (`ids.page_glossary`).

    **Identified is a `<name>` carrying an approved `@type`, or an `@ref`.** A bare
    `<name>` is not enough here: "a name of some kind" places a native word nowhere. `@ref`
    counts because a rule's link is an `<rs>`, which carries no `@type`.

    **A re-mention does not fire**: `1-101` glosses `qeˊñu` in one item and uses it inside
    another's gloss. Compared case-sensitively, since that two settings are one word is not
    this gate's judgement to make.

    Returns the count of unglossed spans.
    """
    from .ids import glossed_ids

    def _span(el) -> str:
        return unicodedata.normalize(
            "NFD", " ".join("".join(el.itertext()).split()))

    glossed = glossed_ids(root)
    by_id = {i: el for el in root.iter()
             if isinstance(el.tag, str) and (i := el.get(XML_ID_ATTR))}
    glossed_text = {_span(by_id[i]) for i in glossed if i in by_id}
    tier1_unglossed = 0
    for el in root.iter():
        if not isinstance(el.tag, str) or not is_tier1(el.get(XML_LANG), _native(ctx)):
            continue
        parent = el.getparent()
        if (el.get(XML_ID_ATTR) in glossed
                or any(isinstance(d.tag, str)
                       and etree.QName(d).localname == "name"
                       and d.get("type") in NAME_TYPES
                       for d in el.iter())
                or el.get("ref")
                or (parent is not None and parent.get("ref"))):
            continue
        span = _span(el)
        if span in glossed_text:
            continue
        tier1_unglossed += 1
        r.warnings.append(
            f"<{etree.QName(el).localname} xml:lang={el.get(XML_LANG)!r}> "
            f"{span[:40]!r} is "
            "neither glossed nor identified — no <gloss target> points at it, "
            "no <name> with a declared @type covers it, and no entity @ref "
            "stands over it, so a reader meeting it has nowhere to go. Link "
            "the printed gloss, type the name, or leave it if the page really "
            "says nothing about the word")
    return tier1_unglossed


def _rule_provenance_summary(tier1_spans: int, tier1_adopted: int,
                             ratified: bool, r: Report) -> None:
    """The page's provenance state in a line, so a PASS never reads as "these forms are
    settled".

    Split by rank: a proposal needs a human reading against the page, and a `#gt` span must
    not be listed as needing one, that reading having happened upstream. The counters are
    `lang-and-glyphs`'.
    """
    proposed = tier1_spans - tier1_adopted
    if proposed and not ratified:
        r.worklist.append(
            f"{proposed} Tier-1 span(s) at {PROPOSED} — proposals, not adopted "
            "glyph identities; each needs a human reading against the page before "
            "anything downstream may treat it as settled")
    if tier1_adopted:
        r.worklist.append(
            f"{tier1_adopted} Tier-1 span(s) at {ADOPTED} — transcluded from "
            "gt/ocr/ and re-checked against it on this run, so the glyphs want no "
            "reading here; what is unratified about them is which token the pass "
            "chose, not what it says")


def _rule_relink_missing(tei_path, store, r: Report) -> None:
    """The rule links this page lacks, where `entities` re-derives those it *has*.

    A worklist line, not an error: the page is not wrong, it is out of date with a store
    that moved under it. Reads the file's *text* rather than the parsed tree, and takes the
    `store` the `entities` rule loaded.
    """
    from .relink import missing

    unlinked = missing(tei_path.read_text(encoding="utf-8"), store)
    if unlinked:
        forms = sorted({f"{u['form']} → {u.get('id') or u['why']}"
                        for u in unlinked})
        r.worklist.append(
            f"{len(unlinked)} form(s) a ratified entry now claims sit unlinked "
            f"here: {'; '.join(forms[:6])}"
            f"{' …' if len(forms) > 6 else ''}. The page was generated before the "
            f"store said so; `harness entity ratify` applies them")


def _rule_measures(root, q, ctx, r: Report) -> tuple[int, int]:
    """Value, and the relations between the ways of stating it.

    `<measureGrp>` is read as *these measures bear on one priced thing*, never as *these
    are equal*: 1-094 prices a bundle of tobacco seven ways in one sentence (30 kopeks in
    southern Russia, 60 in Yakutsk, 3 black fawn-skins at the Anui fair), pointedly not
    equal to each other. As "equal" the subject would have to sit in seven groups at once,
    which no tree expresses.

    Returns `(measures, groups)`.
    """
    measures = groups = 0
    for el in root.iter(q("measure"), q("measureGrp")):
        local = etree.QName(el).localname
        if local == "measure":
            measures += 1
            kind = el.get("type")
            if kind is None:
                span = " ".join("".join(el.itertext()).split())[:40]
                r.errors.append(
                    f"<measure> {span!r} carries no @type — which regime "
                    f"of value it belongs to is the whole reason to mark it "
                    f"({', '.join(sorted(MEASURE_TYPES))})")
            elif kind not in MEASURE_TYPES:
                r.errors.append(
                    f"<measure type={kind!r}> is not a declared type "
                    f"({', '.join(sorted(MEASURE_TYPES))})")
        else:
            groups += 1
            if el.find(f".//{q('measure')}") is None:
                r.errors.append(
                    "<measureGrp> holds no <measure> — the element records that "
                    "some measure is a valuation of the thing this span names, so "
                    "one with none in it records nothing")
        for attr in MEASURE_IDENTITY_ATTRS:
            if el.get(attr) is not None:
                r.errors.append(
                    f"<{local} @{attr}> normalizes the value, which this pass does "
                    "not do — the page's own words are the record, and a per-page "
                    "pass minting units produces one vocabulary per page")
    return measures, groups


def _rule_bibl_extent(root, q, ctx, r: Report) -> int:
    """A citation's extent, and nothing about which work it names. Returns the count."""
    bibls = 0
    for el in root.iter(q("bibl")):
        bibls += 1
        for attr in BIBL_IDENTITY_ATTRS:
            if el.get(attr) is not None:
                r.errors.append(
                    f"<bibl @{attr}> names which work is cited, which no page "
                    "records — `find authority` answers it when the page is read, "
                    "and its answer is not written down")
    return bibls


def _block_claims(root, q) -> list[tuple[str, str, object]]:
    """`(kind, resp, element)` for every block a `rulings/band` ruling could
    have written: `<p @resp>` (an attribution by its `@rend`), `<quote @resp>`
    (a paraphrase by `type="indirect"`), `<label type="heading">` or
    `type="title"`. A `<p>` inside a ruled quote is the quote's, and carries no
    rank of its own."""
    out = []
    for el in root.iter(q("p"), q("quote"), q("label")):
        if _patched(el):
            continue                # a patch's, ranked by `_rule_patches`
        name = etree.QName(el).localname
        if name == "label" and el.get("type") in ("heading", "title"):
            out.append((el.get("type"), el.get("resp"), el))
        elif name == "quote" and el.get("resp") is not None:
            kind = "paraphrase" if el.get("type") == "indirect" else "quote"
            out.append((kind, el.get("resp"), el))
        elif name == "p" and el.get("resp") is not None:
            kind = "attribution" if el.get("rend") == "attribution" else "p"
            out.append((kind, el.get("resp"), el))
    return out


def _rule_block_kinds(root, q, ctx, r: Report, ratified: bool) -> None:
    """A ruled block's rank, which names the ruling that wrote it.

    `#llm` is a model's proposal and `#ed` a human's act, as anywhere. **`#gt`
    asserts `rulings/band` and is re-derived from it**: the page must hold no
    more `#gt` blocks of a kind than the store has ratified rulings of that kind
    for this page. A page carries no line ids, so the ruling's band cannot be
    checked from here and the page is — the same scope `_lang_claim_rank` checks
    an override at. `#mz` is refused outright: no rule decides what a
    `MainZone-Other` band is, which is why the rulings exist. A heading label
    with no `@resp` is refused too, being a ruled shape that names no ruling.
    """
    claims = _block_claims(root, q)
    if not claims:
        return
    gt: dict[str, int] = {}
    for kind, resp, el in claims:
        span = " ".join("".join(el.itertext()).split())[:40]
        if resp is None:
            r.errors.append(f"PROVENANCE: <label type='{kind}'> {span!r} carries no "
                            f"@resp — a ruled block names its rank; use "
                            f"resp='{PROPOSED}'")
        elif resp not in RESP_RANKS:
            r.errors.append(f"PROVENANCE: ruled {kind} {span!r}: resp={resp!r} is not "
                            f"a declared rank ({', '.join(sorted(RESP_RANKS))})")
        elif resp == RULED:
            r.errors.append(f"PROVENANCE: ruled {kind} {span!r} claims {RULED}, and no "
                            "rule decides what a MainZone-Other band is — a ruling "
                            f"in rulings/band is {PROPOSED} or {ADOPTED}")
        elif resp == ADOPTED:
            gt[kind] = gt.get(kind, 0) + 1
        elif ratified and resp == PROPOSED:
            r.worklist.append(f"unratified block: {kind} {span!r} still at {PROPOSED}")
    if not gt:
        return
    if ctx is None or not ctx.get("root"):
        r.errors.append(f"PROVENANCE: {sum(gt.values())} block(s) claim {ADOPTED}, "
                        "which only rulings/band can back, and this run has no "
                        "root to read it from")
        return
    from .refs import norm_ref
    from .rulings import blocks
    page = norm_ref(ctx["page_ref"])
    backed: dict[str, int] = {}
    for (ref, _first, _last), b in blocks(Path(ctx["root"])).items():
        if ref == page and b.status == "ratified":
            backed[b.kind] = backed.get(b.kind, 0) + 1
    for kind, n in sorted(gt.items()):
        if n > backed.get(kind, 0):
            r.errors.append(f"PROVENANCE: {n} {kind} block(s) claim {ADOPTED}, and "
                            f"rulings/band ratifies {backed.get(kind, 0)} for "
                            f"{page} — a {ADOPTED} block does not re-derive")


#: The `@source` prefix of an element a structure patch set (`patch.splice`).
PATCH_SOURCE = "patches/"
#: Elements only a structure patch writes: the generator sets none of them.
PATCH_ONLY = ("table", "row", "cell", "list", "item", "lg", "l", "sp", "speaker",
              "closer", "signed", "dateline")


def _patched(el) -> bool:
    """Whether `el` is, or is inside, an element a structure patch set."""
    while el is not None:
        if (el.get("source") or "").startswith(PATCH_SOURCE):
            return True
        el = el.getparent()
    return False


def _rule_patches(root, q, ctx, r: Report, ratified: bool) -> None:
    """Structure, and the patch that backs it.

    **A table, a list, verse or a speech is a patch's or nothing's.** The
    generator writes none of them, so one that no patch set was written by hand,
    in a page nobody edits. **An element a patch set names its file** in
    `@source`, and its rank re-derives from that file's `status`: `#llm`
    proposed, `#gt` ratified, for this page. `#mz` would be a rule, and no rule
    reads a table off a scan.
    """
    only = {q(n) for n in PATCH_ONLY}
    for el in root.iter(*only):
        if el.getparent() is not None and el.getparent().tag in only:
            continue                # the outermost says it for its rows and cells
        if not _patched(el):
            name = etree.QName(el).localname
            span = " ".join("".join(el.itertext()).split())[:40]
            r.errors.append(f"PROVENANCE: <{name}> {span!r} is structure no patch "
                            "set — tei/patches/ holds a band's structure; the page "
                            "is generated and edited by nobody")
    tops = [el for el in root.iter()
            if isinstance(el.tag, str)
            and (el.get("source") or "").startswith(PATCH_SOURCE)]
    if not tops:
        return
    known = None
    if ctx is not None and ctx.get("root"):
        from .rulings import patches
        known = {p.source: (ref, p) for (ref, _f, _l), p in
                 patches(Path(ctx["root"])).items()}
    page = None
    if ctx is not None and ctx.get("page_ref"):
        from .refs import norm_ref
        page = norm_ref(ctx["page_ref"])
    for el in tops:
        name, src, resp = etree.QName(el).localname, el.get("source"), el.get("resp")
        span = " ".join("".join(el.itertext()).split())[:40]
        if resp not in (PROPOSED, ADOPTED):
            r.errors.append(f"PROVENANCE: <{name} source={src!r}> {span!r}: "
                            f"resp={resp!r} — a patch's element is {PROPOSED} or "
                            f"{ADOPTED}, from the patch's status")
            continue
        if ratified and resp == PROPOSED:
            r.worklist.append(f"unratified patch: <{name}> {span!r} still at {PROPOSED}")
        if known is None:
            if resp == ADOPTED:
                r.errors.append(f"PROVENANCE: <{name}> {span!r} claims {ADOPTED}, "
                                "which only tei/patches/ can back, and this run has "
                                "no root to read it from")
            continue
        if src not in known:
            r.errors.append(f"PROVENANCE: <{name}> {span!r} names {src!r}, which is "
                            "no patch in tei/patches/")
            continue
        ref, patch = known[src]
        if page is not None and ref != page:
            r.errors.append(f"PROVENANCE: <{name}> {span!r} names {src!r}, a patch "
                            f"for {ref}, not {page}")
        elif resp != patch.rank:
            r.errors.append(f"PROVENANCE: <{name}> {span!r} claims {resp}, and "
                            f"{src} is {patch.status} — a patch's rank does not "
                            "re-derive")


def _rule_phrases(root, q, ctx, r: Report, ratified: bool) -> None:
    """A `<phr>` is a phrase row of `rulings/language`, and its rank re-derives from the
    row: `#llm` proposed, `#gt` ratified. The text is the row's form, the page's
    line breaks inside it folded to the row's single spaces."""
    rows = None
    found = list(root.iter(q("phr")))
    if found and ctx is not None and ctx.get("root"):
        from .rulings import phrases
        rows = phrases(Path(ctx["root"]))
    for el in found:
        # The print, not the print and an erratum's correction run together: the
        # generator matched the row on the printed words (`_printed`).
        text = " ".join(unicodedata.normalize("NFD", _printed(el)).split())
        resp = el.get("resp")
        if resp not in (PROPOSED, ADOPTED):
            r.errors.append(f"PROVENANCE: <phr> {text!r}: resp={resp!r} — a phrase is "
                            f"{PROPOSED} or {ADOPTED}, from its row's status in "
                            "rulings/language")
            continue
        if ratified and resp == PROPOSED:
            r.worklist.append(f"unratified phrase: {text!r} still at {PROPOSED}")
        if resp != ADOPTED:
            continue
        if rows is None:
            r.errors.append(f"PROVENANCE: <phr> {text!r} claims {ADOPTED}, which only "
                            "rulings/language can back, and this run has no "
                            "root to read it from")
        elif (rows.get(text) or ("", ""))[1] != "ratified":
            r.errors.append(f"PROVENANCE: <phr> {text!r} claims {ADOPTED}, but "
                            "rulings/language holds no ratified phrase of these words. "
                            "Regenerate the page")


def _rule_errata(root, q, ctx, r: Report, ratified: bool) -> None:
    """A correction of the source, and the row that makes it.

    **Only `rulings/misprint` corrects the print**, and it never deletes it: a
    `<choice>` holds the printed `<sic>` and the `<corr>`, whose rank re-derives
    from the row — `#llm` proposed, `#gt` ratified, counted per corrected text
    for this page. A `<corr>` with no row, or alone, is a correction nobody can
    trace back to a ruling."""
    corrs = list(root.iter(q("corr")))
    for el in root.iter(q("choice")):
        kids = [etree.QName(k).localname for k in el if isinstance(k.tag, str)]
        if sorted(kids) != ["corr", "sic"]:
            r.errors.append(f"ERRATA: <choice> holds {kids} — an erratum is one <sic> "
                            "and one <corr>")
    if not corrs:
        return
    rows: dict[tuple[str, str], int] = {}
    known = ctx is not None and ctx.get("root") and ctx.get("page_ref")
    if known:
        from .refs import norm_ref
        from .rulings import errata
        page = norm_ref(ctx["page_ref"])
        for (ref, _line, _printed), e in errata(Path(ctx["root"])).items():
            if ref == page:
                k = (e.rank, e.corrected)
                rows[k] = rows.get(k, 0) + 1
    seen: dict[tuple[str, str], int] = {}
    for el in corrs:
        text = "".join(el.itertext())
        resp = el.get("resp")
        parent = el.getparent()
        if parent is None or parent.tag != q("choice"):
            r.errors.append(f"ERRATA: <corr> {text!r} outside a <choice>: the "
                            "printed reading it replaces is gone")
            continue
        if resp not in (PROPOSED, ADOPTED):
            r.errors.append(f"PROVENANCE: <corr> {text!r}: resp={resp!r} — a "
                            f"correction is {PROPOSED} or {ADOPTED}, from its row's "
                            "status in rulings/misprint")
            continue
        if ratified and resp == PROPOSED:
            r.worklist.append(f"unratified erratum: {text!r} still at {PROPOSED}")
        if not known:
            if resp == ADOPTED:
                r.errors.append(f"PROVENANCE: <corr> {text!r} claims {ADOPTED}, which "
                                "only rulings/misprint can back, and this run has "
                                "no root to read it from")
            continue
        k = (resp, text)
        seen[k] = seen.get(k, 0) + 1
    for (resp, text), n in sorted(seen.items()):
        if n > rows.get((resp, text), 0):
            r.errors.append(f"PROVENANCE: {n} <corr> {text!r} at {resp}, and "
                            f"rulings/misprint has {rows.get((resp, text), 0)} such "
                            "row(s) for this page — a correction does not re-derive")


def _rule_transpositions(root, q, ctx, r: Report, ratified: bool) -> None:
    """Two lines the print sets the wrong way round, and the row that says so.

    **Only `rulings/line_swap` reorders the print**, and it never moves
    it: the lines stay where the page sets them, each in a `<seg
    type="transposed">`, and a `<transpose>` names the two in reading order. Its
    `<listTranspose>`'s rank re-derives from the row, counted per page. A
    reordered segment no `<transpose>` names, or a `<transpose>` pointing past
    its two segments, is an order nobody can trace back to a ruling."""
    segs = {el.get(XML_ID): el for el in root.iter(q("seg"))
            if el.get("type") == "transposed"}
    named: dict[str, int] = {}
    seen: dict[str, int] = {}
    for lt in root.iter(q("listTranspose")):
        resp = lt.get("resp")
        ranked = resp in (PROPOSED, ADOPTED)
        if not ranked:
            r.errors.append(f"PROVENANCE: <listTranspose> resp={resp!r} — a reading "
                            f"order is {PROPOSED} or {ADOPTED}, from its row's status "
                            "in rulings/line_swap")
        for tr in lt.iter(q("transpose")):
            targets = [(ptr.get("target") or "").lstrip("#") for ptr in tr.iter(q("ptr"))]
            if len(targets) != 2 or not all(t in segs for t in targets):
                r.errors.append(f"TRANSPOSE: <transpose> points at {targets} — two "
                                "<seg type=\"transposed\"> of this page")
                continue
            for t in targets:
                named[t] = named.get(t, 0) + 1
            if not ranked:
                continue
            seen[resp] = seen.get(resp, 0) + 1
            if ratified and resp == PROPOSED:
                r.worklist.append(f"unratified transposition: {targets} still at "
                                  f"{PROPOSED}")
    for xid in segs:
        if named.get(xid) != 1:
            r.errors.append(f"TRANSPOSE: <seg type=\"transposed\"> {xid!r} is named "
                            f"by {named.get(xid, 0)} <transpose>s — one")
    if not seen:
        return
    known = ctx is not None and ctx.get("root") and ctx.get("page_ref")
    if not known:
        if ADOPTED in seen:
            r.errors.append(f"PROVENANCE: a <listTranspose> claims {ADOPTED}, which "
                            "only rulings/line_swap can back, and this run "
                            "has no root to read it from")
        return
    from .refs import norm_ref
    from .rulings import transpositions
    page = norm_ref(ctx["page_ref"])
    rows: dict[str, int] = {}
    for (ref, _a, _b), t in transpositions(Path(ctx["root"])).items():
        if ref == page:
            rows[t.rank] = rows.get(t.rank, 0) + 1
    for resp, n in sorted(seen.items()):
        if n > rows.get(resp, 0):
            r.errors.append(f"PROVENANCE: {n} transposition(s) at {resp}, and "
                            f"rulings/line_swap has {rows.get(resp, 0)} such "
                            "row(s) for this page — a reading order does not re-derive")


def _rule_milestones(root, q, ctx, r: Report) -> None:
    """An id must exist in the ToC. Falling outside the supplied window is only a warning:
    the window is keyed to a predicted folio, and the prediction may be what is wrong.

    **A `#mz` milestone is re-derived here**: `edition/toc.json` must open this id at the
    folio this page prints. The generator's text match is not re-run, because a structure
    patch may set the block the head sits in, and the page would still be correct.
    """
    window_ids, all_toc_ids = set(), set()
    starts_here: set[str] = set()
    if ctx:
        window_ids = {e["id"] for e in ctx.get("toc_window", [])}
        toc = load_toc(Path(ctx.get("root", ".")))
        all_toc_ids = {e["id"] for e in toc if e.get("id")}
        pb = root.find(f".//{q('pb')}")
        printed = pb.get("n") if pb is not None else None
        starts_here = {e["id"] for e in
                       toc_starts(toc, int(printed) if (printed or "").isdigit()
                                  else None)}
    for ms in root.iter(q("milestone")):
        extra = set(ms.keys()) - {"unit", "n", "resp", "type"}
        if extra:
            r.errors.append(f"<milestone> carries extra attributes {extra}")
        if ms.get("type") not in (None, "number"):
            # `number`: placed on the printed number line, its title not joining
            # (`generate.number_openers`); the only placement a page records.
            r.errors.append(f"<milestone type='{ms.get('type')}'>: the one type is "
                            "`number`")
        if ms.get("resp") is not None and ms.get("resp") != RULED:
            r.errors.append(
                f"<milestone resp='{ms.get('resp')}'>: a milestone is either a "
                f"rule's join against edition/toc.json ({RULED}) or a reading with "
                "no @resp at all — no other rank has anything to assert about a "
                "structural boundary")
        if ms.get("unit") not in {"chapter", "section", "subsection", "subsubsection"}:
            r.errors.append(f"<milestone unit='{ms.get('unit')}'> not in the level map")
        if ctx and ms.get("resp") == RULED and ms.get("n") not in starts_here:
            r.errors.append(
                f"<milestone n='{ms.get('n')}' resp='{RULED}'> does not re-derive: "
                "edition/toc.json does not open it at the folio this page prints. "
                f"Either it belongs on another page, or the <pb n> moved under it, "
                f"or a human placed it — in which case drop the @resp, since {RULED} "
                "claims a join no rule would make")
        if all_toc_ids and ms.get("n") not in all_toc_ids:
            r.errors.append(f"<milestone n='{ms.get('n')}'> matches no ToC id")
        # Only where a folio was predicted: otherwise "outside the window" says little.
        elif window_ids and ctx.get("expected_folio") is not None \
                and ms.get("n") not in window_ids:
            r.warnings.append(
                f"<milestone n='{ms.get('n')}'> is a real ToC id but falls outside "
                "the supplied window — either the folio prediction is off or this "
                "milestone belongs elsewhere; resolve before commit")


def _rule_seam_shape(root, q, ctx, r: Report) -> None:
    """Forbidden structure at a page seam.

    Only the *shape* is checked: `@part` holds a legal I/M/F and stands only at the first
    or last element of the page's flow, since nothing in the middle can span either gap.
    @prev/@next are the same fact for a container outside `att.fragmentable` (a `<quote>`,
    `<list>` or `<table>`, and an `<item>` or `<row>` inside one) and stand at the same
    edges; that the pointer resolves is `_check_ids`'.
    """
    from .seam import flow_elements, part_bearer, unit_bearer
    # The edges of the *flow*: a page's notes and figures stand after its last
    # paragraph, and the paragraph is what runs across the gap — inside a
    # `<quote>`, its first or last `<p>`, `@part` being undefined on `<quote>`;
    # inside a `<list>` or `<table>`, its first or last item or row, linked.
    spanning = flow_elements(root)
    # **The elements themselves, never `id()`** (`_figrefs`, on lxml's proxies).
    edge = spanning[:1] + spanning[-1:]
    if spanning:
        edge += [b for b in (part_bearer(spanning[0], "first"),
                             part_bearer(spanning[-1], "last"),
                             unit_bearer(spanning[0], "first"),
                             unit_bearer(spanning[-1], "last")) if b is not None]

    def at_edge(el) -> bool:
        return any(el is e for e in edge)
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        name = etree.QName(el).localname
        if el.get("part") is not None:
            if el.get("part") not in ("I", "M", "F"):
                r.errors.append(
                    f"@part={el.get('part')!r} on <{name}> — TEI allows I, M or F")
            elif not at_edge(el):
                r.errors.append(
                    f"@part on <{name}>, which is neither the first nor the last "
                    "top-level element of <body> — nothing in the middle of a "
                    "page spans either gap")
        for att in ("prev", "next"):
            if el.get(att) is not None and not at_edge(el):
                r.errors.append(
                    f"@{att} on <{name}>, which is neither the first nor the last "
                    "top-level element of <body> — only those touch a gap")
            if el.get(att) is not None and el.get("part") is not None:
                r.errors.append(
                    f"<{name}> carries both @part and @{att} — one gap, two "
                    "spellings; a fragmentable element is parted, a linkable one "
                    "is linked, never both")
    _check_ids(r, root, ctx)


def _rule_folio(body, q, ctx, r: Report) -> None:
    """`<pb>` is the first element, and @n the printed folio. An absent @n asserts that the
    page prints none (plate, blank, part title), which tells the seam ledger not to
    advance the printed count, so it is surfaced as a warning.
    """
    kids = [c for c in body if isinstance(c.tag, str)]
    if not kids or kids[0].tag != q("pb"):
        r.errors.append("<pb> is not the first element in <body>")
    else:
        n = kids[0].get("n")
        if n is None:
            r.warnings.append("<pb/> without @n — asserts this page carries no "
                              "printed folio; confirm against the image")
        elif not (n.isdigit() or ROMAN_FOLIO.fullmatch(n)):
            # Roman front matter is a folio too, plain ASCII (keying spec §2.12).
            r.errors.append(f"<pb n='{n}'> is not a printed folio, arabic or roman")
        elif ctx and ctx.get("expected_folio") is not None \
                and int(n) != ctx["expected_folio"]:
            basis = ctx.get("folio_basis", {})
            r.warnings.append(
                f"printed folio {n} != expected {ctx['expected_folio']} "
                f"(predicted from {basis.get('basis_ref')} = "
                f"{basis.get('basis_folio')}) — mismatch comment required "
                "(harness: folio wins, the prediction is only a prediction)")

    _opening_witness(body, q, r)


def _rule_figures(root, q, ctx, r: Report) -> None:
    """`<figure n>` against the numbers this page's own captions print."""
    if ctx is None:
        return
    # The page's own captions are the witness, since only the book's numbering can show a
    # figure anchored on the wrong page. **Not a second witness to the generator**:
    # `figures_on_page` and its `<figure n>` both come from `figures.figure_boxes`.
    printed = {f["n"] for f in ctx.get("figures_on_page", []) if f["n"]}
    # Artwork `rulings/figure_number` rules numbered nowhere (`3-006`'s
    # kinship chart): an answer, not a parse that failed, so it stands bare.
    none_ruled = 0
    if ctx.get("root") and ctx.get("page_ref"):
        from .figures import unnumbered
        from .refs import norm_ref
        page = norm_ref(ctx["page_ref"])
        none_ruled = sum(1 for u in unnumbered(Path(ctx["root"]))
                         if u.get("ref") and norm_ref(u["ref"]) == page)
    for fig in root.iter(q("figure")):
        n = fig.get("n")
        if n is None and none_ruled:
            none_ruled -= 1
        elif n is None:
            r.errors.append("<figure> without n= — anchor it at the figure "
                            "number the caption prints")
        elif n not in printed:
            r.errors.append(
                f"<figure n='{n}'> — no caption on this page prints that "
                f"number (this page sets {sorted(printed) or 'none'})")
        if fig.get("facs") is not None:
            # Geometry is the build's join, through `gt/fig/`, and the
            # generator writes no `@facs` on a figure.
            r.errors.append(
                f"<figure facs='{fig.get('facs')}'> — figures are anchored "
                "by the printed number; the build resolves the zones")


def _rule_tier1_facs(root, q, ctx, r: Report) -> None:
    """Tier-1 @facs (optional): if a span cites an OCR line, the line must be real. An
    error, since a dangling citation is worse than none."""
    if ctx is None:
        return
    line_ids = {str(ln["index"]) for ln in ctx.get("ocr_lines", [])}
    for el in root.iter():
        if not isinstance(el.tag, str) or not is_tier1(el.get(XML_LANG), _native(ctx)):
            continue
        facs = el.get("facs")
        if facs is None:
            continue
        name = etree.QName(el).localname
        for tok in facs.split():
            lid = tok.lstrip("#")
            if lid not in line_ids:
                r.errors.append(f"<{name} facs='#{lid}'> matches no "
                                "supplied OCR line")


def validate(tei_path: Path, ctx: dict | None = None,
             ratified: bool = False, schema: bool = False,
             store: dict | None = None) -> Report:
    """Gate one page's TEI. `ratified` switches which provenance rank is expected.

    `store` is an `entities.load` a caller already holds, so a corpus run does not parse
    the store twice a page (`_rule_entities` says why sharing it is sound).

    `schema` adds the **conformance** check against the committed `data/tei_all.rng`
    (`schema.py`). Off here and on at the CLI, because a page that fails it costs ~12 s
    once per process and the tests call this function hundreds of times. Neither check
    subsumes the other.

    By default a Tier-1 span may claim only `#llm`, or a `#gt` re-derived from `gt/ocr/`;
    anything higher is the promotion the firewall forbids. With `ratified` the page has
    been through a human, so `#ed` is expected and a remaining `#llm` is a worklist line.
    Keep the two modes: one rule accepting both ranks could not tell them apart.

    **The rules, in the order they run.** Each is marked in the body with a
    `── rule: name ──` banner, and `test_validate_rules.py` holds this list and
    those banners to each other.

        folio               <pb> first, @n against the predicted folio
        seam-shape          @part/@prev/@next legal and only at the edges
        line-and-division   no bare <lb>, no <div>: ALTO holds lines, pages are div-less
        milestones          heading ids exist in the ToC; #mz ones re-derived
        block-kinds         a ruled block's rank; #gt re-derived from rulings/band
        patches             structure only where a patch set it; its rank re-derived
        errata              a <choice> is sic and corr; corr's rank re-derived
        phrases             a <phr> is a phrase row; its rank re-derived
        transpositions      a reordered <seg> pair named once; its rank re-derived
        notes             marker/note pairing, and the printed marker's shape
        figures             <figure n> against the page's own printed numbers
        tier1-facs          a cited OCR line must be one the page supplies
        unexpanded-handle   an index= on a Tier-1 span, which the generator never writes
        foreign-lang        <foreign> with no @xml:lang asserts nothing
        provenance          THE check: rank, never agreement with an upstream file
        lang-and-glyphs     declared codes, and codepoint hygiene by scope
        provenance-summary  one line for the page's state, so PASS is never bare
        tier1-unglossed     a Tier-1 span a reader can do nothing with
        entities            proper nouns and the @ref over them; loads the store
        relink-missing      the same check from the other side; reuses that store
        figrefs             cross-references marked, and printed ones that are not
        bibl-extent         a citation's extent, never which work it names
        measures            value, and the relations between ways of stating it
        metrics             the counters, assigned whole
        schema              conformance, and **last**: see the comment there

    **Three couplings** fix the order: `provenance-summary` consumes the
    `tier1_spans`/`tier1_adopted` counters that **`lang-and-glyphs`** sets (not
    `provenance`), `relink-missing` reuses the store `entities` loaded, and `metrics`
    gathers counters from the whole length of the body.
    """
    r = Report()
    try:
        tree = etree.parse(str(tei_path))
    except (etree.XMLSyntaxError, OSError) as e:
        r.errors.append(f"not well-formed / unreadable: {e}")
        return r
    root = tree.getroot()
    q = lambda t: f"{{{TEI_NS}}}{t}"
    body = root.find(f".//{q('body')}")
    if body is None:
        r.errors.append("no <body>")
        return r

    # ── rule: folio ──────────────────────────────────────────────────────────
    _rule_folio(body, q, ctx, r)

    # ── rule: seam-shape ─────────────────────────────────────────────────────
    _rule_seam_shape(root, q, ctx, r)

    # ── rule: line-and-division ──────────────────────────────────────────────
    _rule_line_and_division(root, q, ctx, r)

    # ── rule: milestones ─────────────────────────────────────────────────────
    _rule_milestones(root, q, ctx, r)

    # ── rule: block-kinds ────────────────────────────────────────────────────
    _rule_block_kinds(root, q, ctx, r, ratified)

    # ── rule: patches ────────────────────────────────────────────────────────
    _rule_patches(root, q, ctx, r, ratified)

    # ── rule: errata ─────────────────────────────────────────────────────────
    _rule_errata(root, q, ctx, r, ratified)

    # ── rule: phrases ────────────────────────────────────────────────────────
    _rule_phrases(root, q, ctx, r, ratified)

    # ── rule: transpositions ─────────────────────────────────────────────────
    _rule_transpositions(root, q, ctx, r, ratified)

    # ── rule: notes ──────────────────────────────────────────────────────────
    _rule_notes(root, q, ctx, r)

    # ── rule: figures ────────────────────────────────────────────────────────
    _rule_figures(root, q, ctx, r)

    # ── rule: tier1-facs ─────────────────────────────────────────────────────
    _rule_tier1_facs(root, q, ctx, r)

    # ── rule: unexpanded-handle ──────────────────────────────────────────────
    _rule_unexpanded_handle(root, q, ctx, r)

    # ── rule: foreign-lang ───────────────────────────────────────────────────
    _rule_foreign_lang(root, q, ctx, r)

    # ── rule: provenance ─────────────────────────────────────────────────────
    _rule_provenance(root, q, ctx, r, ratified)

    # ── rule: lang-and-glyphs ────────────────────────────────────────────────
    # Sets the two Tier-1 counters `provenance-summary` and `metrics` read.
    tier1_spans, tier1_adopted = _rule_lang_and_glyphs(root, q, ctx, r)

    # ── rule: provenance-summary ─────────────────────────────────────────────
    _rule_provenance_summary(tier1_spans, tier1_adopted, ratified, r)

    # ── rule: tier1-unglossed ────────────────────────────────────────────────
    tier1_unglossed = _rule_tier1_unglossed(root, q, ctx, r)

    # ── rule: entities ───────────────────────────────────────────────────────
    store, names, untyped, refs, ruled = _rule_entities(root, q, ctx, r, store)

    # ── rule: relink-missing ─────────────────────────────────────────────────
    _rule_relink_missing(tei_path, store, r)

    # ── rule: figrefs ────────────────────────────────────────────────────────
    figrefs_marked, figrefs_missing = _figrefs(root, r, ctx)

    # ── rule: bibl-extent ────────────────────────────────────────────────────
    bibls = _rule_bibl_extent(root, q, ctx, r)

    # ── rule: measures ───────────────────────────────────────────────────────
    measures, groups = _rule_measures(root, q, ctx, r)

    # ── rule: metrics ────────────────────────────────────────────────────────
    # *Assigned*, not updated, so it must run after every rule that produces a counter.
    r.metrics = {
        "tier1_spans": tier1_spans,
        # A subset of the above: how much of it carries glyphs copied from `gt/ocr/`.
        "tier1_adopted": tier1_adopted,
        "unclear": len(root.findall(f".//{q('unclear')}")),
        "comments": sum(1 for _ in root.iter(etree.Comment)),
        "notes": sum(1 for _ in root.iter(q("note"))),
        # Never on the worklist: an untyped name is the designed outcome (`NAME_TYPES`), so
        # the line would be permanent noise.
        "names": names,
        "names_untyped": untyped,
        "tier1_unglossed": tier1_unglossed,
        # Entity references, and how many of them a rule wrote. The second is not a quality
        # measure: it does not say the sentence supports the link. Where the two are equal
        # nobody has judged any entity on the page.
        "entity_refs": refs,
        "ruled_links": ruled,
        # Cross-references marked, and printed ones carrying no mark. The second
        # is not a defect count: it is a page generated before the rule changed.
        "figrefs": figrefs_marked,
        "figrefs_unmarked": figrefs_missing,
        "bibls": bibls,
        "measures": measures,
        "measure_groups": groups,
        "worklist": len(r.worklist),
    }
    # ── rule: schema ─────────────────────────────────────────────────────────
    # **Must stay last**: met among the edition's own rules, "not conformant TEI" would be
    # taken for one of them.
    if schema:
        from .schema import check
        r.errors += check(tree, Path(ctx["root"]) if ctx else Path("."))
    return r
