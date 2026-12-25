"""Cached reads of the stores the reading view goes through.

**The cache lives here, not in the stores.** `entities.load` and
`tei_html.render` are called by the CLI too, where a long-lived process is not
the situation and a cache would be a surprise — `harness entity check` reads the
store once and exits. What makes caching worth it is a *server*: the reading
view re-read and re-parsed every entity file on every request, and `search`
re-parsed every collated page per query. So the memoisation is a property of the
web layer, and the modules underneath stay plain.

Everything here is keyed on contents rather than on a timestamp; `cache.py` has
the measurement that made that the only safe choice.
"""
from __future__ import annotations

from functools import cache, lru_cache
from html import escape
from pathlib import Path

from lxml import etree

from .. import (
    addresses,
    alphabet,
    apparatus,
    chapters,
    entities,
    figures,
    geo,
    lexicon,
    lookup,
    pictures,
    tei_html,
)
from .. import edition_ui as ui
from ..edition_ui import BASE
from ..layout import page_files, shared, stem_for
from ..ns import TEI_NS
from ..refs import norm_ref
from ..state import load_toc
from . import mapshots as _maps
from .cache import MAXSIZE, file_digest, listing, stamp


@listing
def _entity_files(root: Path) -> list[Path]:
    # The card files under `disambig/` are among these: their forms are lent to
    # their members as the store loads (`entities.card_claims`).
    return sorted(shared(root, entities.ENTDIR).glob("*/*.md"))


@listing
def _lexicon_files(root: Path) -> list[Path]:
    return sorted(shared(root, lexicon.LEXDIR).glob("*.md"))


@listing
def _annotation_files(root: Path) -> list[Path]:
    return sorted((Path(root) / "edition" / "annotations").glob("*/*.md"))


@listing
def _gt_ocr_files(root: Path) -> list[Path]:
    return sorted(page_files(Path(root) / "gt" / "ocr", ".xml", root))


@listing
def _tei_files(root: Path) -> list[Path]:
    return sorted(page_files(Path(root) / "tei", ".xml", root))


@listing
def _readable_files(root: Path) -> list[Path]:
    """`tei/`'s pages: one store now, so `readable` is `collated`'s set."""
    return _tei_files(root)


@listing
def _fig_files(root: Path) -> list[Path]:
    return sorted(page_files(Path(root) / "gt" / "fig", ".xml", root))


@listing
def _geo_files(root: Path) -> list[Path]:
    return sorted(geo.geodir(root).rglob("*.json"))


_watched = listing(chapters.watched)


@lru_cache(maxsize=MAXSIZE)
def _work(root: str, _key: bytes) -> dict:
    p = Path(root) / "tei" / "corpus-header.xml"
    if not p.exists():
        return {"title": Path(root).resolve().name, "short": Path(root).resolve().name,
                "author": "", "date": "",
                "sources": [], "licences": [], "subtitle": "", "author_parts": {},
                "origin": "", "licence_urls": [], "publishers": [], "places": [],
                "series": [], "parts": {}}
    doc = etree.parse(str(p))
    tei = f"{{{TEI_NS}}}"
    title = doc.findtext(f".//{tei}titleStmt/{tei}title[@type='main']")
    # Each name part is its own element and the header's indentation is not
    # spacing, so the parts are joined rather than the text taken whole.
    author = doc.find(f".//{tei}titleStmt/{tei}author/{tei}persName")
    date = doc.findtext(f".//{tei}sourceDesc//{tei}imprint/{tei}date")
    imprint = f".//{tei}sourceDesc/{tei}biblStruct/{tei}monogr/{tei}imprint"

    def text(el) -> str:
        return "" if el is None else " ".join("".join(el.itertext()).split())

    def attr(el, path: str, name: str) -> str:
        # `is None`, not truthiness: an lxml element with no children is falsy.
        found = el.find(path)
        return "" if found is None else found.get(name, "")

    # The address the edition is published at, as its own `publicationStmt` says.
    # Read here rather than stated in code: the header is where the edition says
    # where it is, and a second copy would be a fact stated twice.
    ptr = doc.find(f".//{tei}publicationStmt/{tei}ptr")
    # **The short title, where the header gives one**, for the furniture a long
    # title crowds: the bar, the tab. The 1900 *Materials*' printed title is
    # eighty-odd characters of pre-reform Russian; *The Chukchee* cites the book
    # 85 times as "Chukchee Materials", which is the short title its header gives.
    short = doc.findtext(f".//{tei}titleStmt/{tei}title[@type='short']")
    return {"title": title or Path(root).resolve().name,
            "short": short or title or Path(root).resolve().name,
            "subtitle": text(doc.find(f".//{tei}titleStmt/{tei}title[@type='sub']")),
            "author": "" if author is None else " ".join(
                "".join(el.itertext()).strip() for el in author),
            # Split, because a citation tag wants "Surname, Forename".
            "author_parts": {} if author is None else {
                el.tag.removeprefix(tei): text(el) for el in author},
            "date": (date or "").strip(),
            "origin": (ptr.get("target") or "").rstrip("/") if ptr is not None else "",
            "licence_urls": [el.get("target") for el in doc.iterfind(
                f".//{tei}availability/{tei}licence") if el.get("target")],
            "publishers": [text(el) for el in doc.iterfind(f"{imprint}/{tei}publisher")],
            "places": [text(el) for el in doc.iterfind(f"{imprint}/{tei}pubPlace")],
            "series": [{"title": text(s.find(f"{tei}title")),
                        "volume": attr(s, f"{tei}biblScope", "n")}
                       for s in doc.iterfind(f".//{tei}sourceDesc/{tei}biblStruct/{tei}series")
                       if s.find(f"{tei}title") is not None],
            # Each part's date as the header records it, keyed by part number.
            # Only a `@when`: the volume's range is not a part's date. And none a
            # model's reading ranks `#llm`: a citation tag states it as fact, and
            # rank rises only by a human act — in the header, which this follows.
            "parts": {b.get("n"): {"title": text(b.find(f"{tei}title")),
                                   "date": "" if attr(b, f"{tei}date", "resp") == "#llm"
                                   else attr(b, f"{tei}date", "when")}
                      for b in doc.iterfind(f".//{tei}listBibl[@type='parts']/{tei}bibl")
                      if b.get("n")},
            # What this edition grants sits in a `<licence>`; a paragraph of
            # `<availability>` itself is what the edition took from someone else.
            "sources": [_header_html(el) for el in doc.iterfind(
                f".//{tei}availability/{tei}p")],
            "licences": [_header_html(el) for el in doc.iterfind(
                f".//{tei}availability/{tei}licence//{tei}p")]}


def _header_html(el) -> str:
    """One paragraph of the header as HTML: its words verbatim, its `<ref>`s links,
    its `<hi rend="bold">`s and a source's `<title>` bold, every other element only the
    text it holds, and its comments gone."""
    def walk(node) -> str:
        if not isinstance(node.tag, str):      # a comment or a PI: its tail only
            return escape(node.tail or "")
        inner = escape(node.text or "") + "".join(walk(c) for c in node)
        if node.tag == f"{{{TEI_NS}}}ref" and node.get("target"):
            inner = f'<a href="{escape(node.get("target"))}">{inner}</a>'
        elif (node.tag == f"{{{TEI_NS}}}title"
              or (node.tag == f"{{{TEI_NS}}}hi" and node.get("rend") == "bold")):
            inner = f"<strong>{inner}</strong>"
        return inner + (escape(node.tail) if node is not el and node.tail else "")
    return " ".join(walk(el).split())


@lru_cache(maxsize=MAXSIZE)
def _translators(root: str, _key: bytes) -> list[str] | None:
    from .. import translation
    return translation.disclaimer_models(Path(root))


def translators(root: Path) -> list[str] | None:
    """Who translated this text, by the store's own producer records — what the
    disclaimer names — or None where the text keeps no translation store."""
    from .. import translation
    d = Path(root) / translation.DIR
    return _translators(str(root), stamp(sorted(d.glob("*.json")) if d.is_dir() else []))


def work(root: Path) -> dict:
    """What the book is called, from its own header. The folder's name stands in where
    a text has no header yet, rather than one book's title standing in for all of them."""
    return _work(str(root), stamp([Path(root) / "tei" / "corpus-header.xml"]))


@lru_cache(maxsize=MAXSIZE)
def _load(root: str, _key: bytes) -> dict:
    return entities.load(Path(root))


def load(root: Path) -> dict:
    """The encyclopedia. Six call sites per page render, one parse per edit."""
    return _load(str(root), stamp(_entity_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _annotations(root: str, _key: bytes) -> dict:
    from .. import annotations as ann
    return ann.load(Path(root))


def annotations(root: Path) -> dict:
    """The editor's notices and supplements. Asked for on every page render."""
    return _annotations(str(root), stamp(_annotation_files(root)))


@listing
def _ledger_files(root: Path) -> list[Path]:
    return [shared(root, pictures.LEDGER)]


@lru_cache(maxsize=MAXSIZE)
def _pictures(root: str, _key: bytes) -> dict:
    return pictures.load(Path(root))


def picture_ledger(root: Path) -> dict:
    """The picture ledger. Read on every card, and a re-run of the tool must
    show without a restart."""
    return _pictures(str(root), stamp(_ledger_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _check(root: str, _key: bytes) -> dict:
    return entities.check(Path(root))


def check(root: Path) -> dict:
    """`entity check`'s report. The encyclopedia index called this immediately
    after `load`, so the store was walked and parsed twice per request. Keyed on
    the ledger and the geo census too, since the check reads both."""
    return _check(str(root), stamp(
        _entity_files(root) + _ledger_files(root) + [_index_path(Path(root))]))


@lru_cache(maxsize=MAXSIZE)
def _collated(root: str, _key: bytes) -> list[str]:
    return tei_html.collated(Path(root))


def collated(root: Path) -> list[str]:
    return _collated(str(root), stamp(_tei_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _readable(root: str, _key: bytes) -> list[str]:
    return tei_html.readable(Path(root))


def readable(root: Path) -> list[str]:
    """`collated`'s set (`tei_html.readable`): one store, so one page list."""
    return _readable(str(root), stamp(_readable_files(root)))


@listing
def _split_files(root: Path) -> list[Path]:
    """Every list a leaf ruling can be written in.

    All of them, derived from the vocabulary rather than named: a cache keyed on a
    subset would serve a stale answer for exactly the kind somebody had just added,
    and the staleness would look like the editor's save not having worked.
    """
    from ..zones import LEAF_KINDS, zone_dir
    return [zone_dir(Path(root)) / f"_{k}.lst" for k in LEAF_KINDS]


@lru_cache(maxsize=MAXSIZE)
def _exempt(root: str, _key: bytes) -> list[str]:
    return tei_html.exempt(Path(root))


def exempt(root: Path) -> list[str]:
    """The not-a-text-page rulings, keyed on the split lists that hold them."""
    return _exempt(str(root), stamp(_split_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _leaf_kinds(root: str, _key: bytes) -> dict[str, str]:
    from ..zones import LEAF_KINDS, load_splits
    return {r: s for r, s in load_splits(Path(root)).items() if s in LEAF_KINDS}


def leaf_kinds(root: Path) -> dict[str, str]:
    """`{ref: kind}` for every leaf a human ruled out of the tracks.

    The map rather than `exempt`'s list, because the listing needs to say *which*
    for each row and a second lookup per ref would re-read the lists 115 times.
    Same cache key: one set of files decides both answers.
    """
    return _leaf_kinds(str(root), stamp(_split_files(root)))


@listing
def _runs_files(root: Path) -> list[Path]:
    """`runs.json` and every store a declared run reads. A run's page changes when
    either does, and the second half is why this is a function rather than one
    path: the declaration names its source, so the key follows the declaration."""
    p = Path(root) / apparatus.RUNS_JSON
    out = [p]
    for r in apparatus.load_runs(Path(root)):
        if r.get("source"):
            out.append(Path(root) / r["source"])
    # And everything a chapter's span is derived from: the ToC and every page.
    return out + _watched(Path(root))


@lru_cache(maxsize=MAXSIZE)
def _runs(root: str, _key: bytes) -> list[dict]:
    return apparatus.runs(Path(root))


def runs(root: Path) -> list[dict]:
    """Every run the edition serves. Read on every page render, parsed once."""
    return _runs(str(root), stamp(_runs_files(root)))


def run_for(root: Path, ref: str) -> dict | None:
    return apparatus.run_for(ref, root, among=runs(root))


@lru_cache(maxsize=MAXSIZE)
def _heads(root: str, _key: bytes) -> dict:
    return chapters.milestones(Path(root))


def heads(root: Path) -> dict:
    """`{toc id: [{ref, shared}]}` — where each heading opens in the text. What
    `apparatus.locate` places a ToC link by, keyed on the pages that hold them."""
    return _heads(str(root), stamp(_watched(Path(root))))


@lru_cache(maxsize=MAXSIZE)
def _run_store(root: str, rid: str, _key: bytes) -> dict:
    run = next((r for r in apparatus.load_runs(Path(root)) if r.get("id") == rid), None)
    return apparatus.store_for(run or {}, Path(root))


def run_store(root: Path, run: dict) -> dict:
    """A run's backing store, normalised. Keyed on the file it names, so an edit
    to `loi.json` reaches the page and an edit to another store does not."""
    src = run.get("source")
    return _run_store(str(root), run.get("id") or "",
                      stamp([Path(root) / src] if src else []))


@lru_cache(maxsize=MAXSIZE)
def _folio_index(root: str, _key: bytes) -> dict:
    return apparatus.folio_index(Path(root))


def folio_index(root: Path) -> dict:
    """The folio witnesses. Its third witness is one ALTO parse per keyed page —
    measured at 0.32 s over 275 of them, which is cheap enough that this cache is
    a courtesy rather than the thing that makes the route possible. Keyed on all
    three witnesses' stores, so a newly collated page moves it."""
    return _folio_index(str(root), stamp(
        _tei_files(root) + _gt_ocr_files(root) + _runs_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _served_folios(root: str, _key: bytes) -> dict:
    r = Path(root)
    shown = set(collated(r)) | set(exempt(r))
    among = runs(r)

    def served(ref: str) -> bool:
        return ref in shown or apparatus.run_for(ref, r, among=among) is not None

    return {f: kept for f, ws in folio_index(r).items()
            if (kept := [w for w in ws if served(w["ref"])])}


def served_folios(root: Path) -> dict:
    """`folio_index` less every witness on a leaf this view would refuse.

    **A run serves every leaf it holds**, a draft one as a gap that says why, so
    only a leaf outside every run can dead-end: its page 404s unless it is
    generated or ruled exempt. A folio witnessed only there is a
    link to a refusal — and, in a build, a page the crawl must refuse — so the
    view links and resolves folios through this and never through the index.
    """
    return _served_folios(str(root), stamp(
        _readable_files(root) + _gt_ocr_files(root) + _runs_files(root)
        + _split_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _heading_urls(root: str, _key: bytes) -> dict[str, str]:
    r = Path(root)
    among, marks = runs(r), heads(r)
    out = {}
    frags = fragments(r)
    for toc_id, occ in marks.items():
        if len(occ) != 1:
            continue
        place = apparatus.locate(r, toc_id=toc_id, index={}, among=among, heads=marks,
                                 frags=frags)
        if place.get("url"):
            out[toc_id] = place["url"] + (f"#{place['anchor']}" if place["anchor"] else "")
    return out


def heading_urls(root: Path) -> dict[str, str]:
    """`{toc id: path#anchor}` for every heading the text opens exactly once —
    where `apparatus.locate` would send a ToC link, resolved ahead of time
    because the contents panel asks it of all 316 entries on every page. A path
    under the reading view's mount, as `locate` gives it; the caller prefixes
    the mount, so the cache does not have to know it."""
    return _heading_urls(str(root), stamp(_runs_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _midline(root: str, _key: bytes) -> dict:
    from ..detectors import midline_forms
    return midline_forms(Path(root))


def midline(root: Path) -> dict:
    """`detectors.midline_forms`: the spellings ground truth sets away from a line
    end, which `resolve_break_hyphens` decides a broken word against. A chapter
    asks it at every page turn that falls inside a word."""
    return _midline(str(root), stamp(_gt_ocr_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _english(root: str, _key: bytes) -> set[str]:
    from ..detectors import _lexicon
    return _lexicon(Path(root))


def english(root: Path) -> set[str]:
    """`detectors._lexicon`, which decides a broken word the corpus is silent
    on. Keyed on the one file of it that lives in the text."""
    return _english(str(root), stamp([Path(root) / "config" / "lexicon_extra.txt"]))


def folio_by_ref(root: Path) -> dict[str, int]:
    """The folio index inverted — `{ref: folio}` — built once per index.

    `apparatus.folio_of` scans the whole index for one ref, which is the right
    shape for the one lookup a page view does and the wrong one for an entity's
    mentions: those are a ref list that can run to hundreds, and asking each of
    them separately is the index walked once per row.

    The strongest witness wins, which is the order `folio_index` already puts
    them in; a ref witnessed at two folios keeps the first, since a leaf has one
    folio and the disagreement is `apparatus.locate`'s to report, not this
    dictionary's to average.
    """
    out: dict[str, int] = {}
    for folio, seen in folio_index(root).items():
        for w in seen:
            out.setdefault(w["ref"], folio)
    return out


@lru_cache(maxsize=MAXSIZE)
def _alphabet(root: str, _key: bytes) -> dict:
    return alphabet.chart(Path(root))


def alphabet_chart(root: Path) -> dict:
    """The alphabet key joined to what this edition knows about it. Keyed on
    the store and on `gt/ocr/`, since the attestation counts move with the
    keyed corpus."""
    return _alphabet(str(root), stamp(
        [Path(root) / alphabet.STORE] + _gt_ocr_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _by_plate(root: str, rid: str, _key: bytes) -> dict:
    run = next((r for r in apparatus.load_runs(Path(root)) if r.get("id") == rid), None)
    doc = apparatus.store_for(run or {}, Path(root))
    return figures.by_plate([e for e in doc["entries"]
                             if e.get("kind") == "plate"], Path(root))


def by_plate(root: Path, run: dict) -> dict:
    """Roman plate number -> the leaf it is on and the pictures on it. Keyed on
    both sides of the join, since either moving changes the answer."""
    src = run.get("source")
    return _by_plate(str(root), run.get("id") or "", stamp(
        ([Path(root) / src] if src else [])
        + _fig_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _by_number(root: str, _key: bytes) -> dict:
    return figures.by_number(Path(root))


def by_number(root: Path) -> dict:
    """Printed figure number -> the zones carrying it. The List of Illustrations
    links through this."""
    return _by_number(str(root), stamp(
        _fig_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _figure_boxes(root: str, ref: str, _key: bytes) -> tuple:
    return tuple(figures.figure_boxes(ref, Path(root)))


def figure_boxes(ref: str, root: Path) -> tuple:
    """One leaf's figures, with the numbers their captions print. Keyed on that
    leaf's own `gt/fig/` file, so a re-boxed plate moves only its own pages."""
    return _figure_boxes(str(root), ref, stamp(
        [Path(root) / "gt" / "fig" / f"{stem_for(ref, root)}.xml"]))


@lru_cache(maxsize=MAXSIZE)
def _captions_on(root: str, ref: str, _key: bytes) -> tuple:
    return tuple(figures.caption_as_set(r["text"], ref, Path(root))
                 for r in figures.readings_for(ref, Path(root)).values())


def captions_on(ref: str, root: Path) -> tuple:
    """Every caption one leaf prints, paired to nothing. `figure_boxes` folds
    captions onto pictures by geometry and drops one the geometry pairs to no
    picture; a reference wants the caption that prints its number whether or not
    the pairing kept it. Keyed on the same file, for the same reason."""
    return _captions_on(str(root), ref, stamp(
        [Path(root) / "gt" / "fig" / f"{stem_for(ref, root)}.xml"]))


def loi_run(root: Path) -> dict:
    """The List of Illustrations run, which is what locates the plates.

    Found by `kind` rather than by id, because the id is one book's word for it
    and the kind is the vocabulary every book shares — `apparatus.KINDS`.
    """
    return next((r for r in apparatus.load_runs(root) if r.get("kind") == "loi"), {})


@lru_cache(maxsize=MAXSIZE)
def _authority_names(root: str, _key: bytes) -> frozenset:
    return apparatus.authority_names(Path(root))


def authority_names(root: Path) -> frozenset:
    """The names Bogoras cites other people's work under.

    A cross-reference is only this book's if no authority stands in front of it,
    and `Authorities Quoted` is the store of exactly those names. Keyed on the
    store it comes from, so adding a work reaches the pages that cite it.
    """
    run = next((r for r in apparatus.load_runs(root)
                if r.get("kind") == "authorities"), {})
    src = run.get("source")
    return _authority_names(str(root),
                            stamp([Path(root) / src] if src else []))


@lru_cache(maxsize=MAXSIZE)
def _printed_numbers(root: str, run_id: str, _key: bytes) -> tuple:
    ents = run_store(Path(root), loi_run(Path(root)))["entries"]
    plates = frozenset(str(e["number"]) for e in ents
                       if e.get("kind") == "plate" and e.get("number"))
    figs = frozenset(str(n) for e in ents if e.get("kind") == "figure"
                     for n in e.get("numbers") or ())
    return (plates, figs)


def printed_numbers(root: Path) -> tuple[frozenset, frozenset]:
    """`(plates, figures)` — every picture number the book's own printed List of
    Illustrations carries.

    **The book saying what it contains**, which is what lets `outside_the_book`
    refuse a reference on its number alone. Here that is plates I–XXXV and
    figures 1–302, each complete with no gap. Keyed on `loi.json`, so amending
    the list reaches the pages that cite into it.

    **Not `by_number` and not `by_plate`.** Those are joins over `gt/fig/` and
    answer "has anyone boxed this picture yet", which is a fact about the keying
    and moves as the work proceeds. This answers "does the book print such a
    picture at all", which is a fact about the book. Taking the range off the
    boxes would have made every unkeyed figure foreign.
    """
    run = loi_run(root)
    src = run.get("source")
    return _printed_numbers(str(root), run.get("id") or "",
                            stamp([Path(root) / src] if src else []))


def text_leaves(root: Path) -> list[str]:
    """Every leaf of text this sitting can show, one per scan, in scan order.

    **What a sweep over the text walks**: search, an entity's mentions, a census.
    `in_reading_order` is the wrong list for any of those, since it keeps only the
    first leaf of a run and so skips the inside of every chapter.
    """
    return collated(root)


def in_reading_order(root: Path) -> list[str]:
    """The listing prev/next walks, in scan order — prose and plates alike.

    **Not a list of pages**: a run is one entry here, however many leaves it holds.
    A sweep over the text wants `text_leaves`.

    **Prev/next has to cross a plate**, or a reader walking the book falls off it
    at every illustration and has no way back on. So the exempt pages are threaded
    into the same list rather than given a listing of their own, and the ordering
    is the scan index, which is the order the binding puts them in.

    **A run stands in the list as its first ref and its other leaves are dropped.**
    Six scans of List of Illustrations are one document, and threading all six
    would make a reader press *next* six times to cross a list they have already
    read whole — every one of those leaves redirecting back to the page they are
    already on. The type stays `list[str]` and so does the `refs.index(ref)`
    arithmetic every caller does on it; what changes is that one member of the
    list can now stand for several scans, and `run_for` is how a caller asks.
    """
    refs = set(tei_html._sorted_refs([*text_leaves(root), *exempt(root)]))
    every = runs(root)
    # A run's head stands for it whenever *any* of its leaves can be shown: a
    # chapter whose opening leaf is uncollated is still a chapter with collated
    # pages in it, and dropping its interior while its head was absent would
    # take the whole chapter out of the listing. And a head is never interior,
    # because a leaf two chapters share is the second one's head and the first
    # one's last leaf at once.
    heads = {norm_ref(run["refs"][0]) for run in every if run.get("refs")
             and any(norm_ref(r) in refs for r in run["refs"])}
    interior = {norm_ref(r) for run in every
                for r in (run.get("refs") or [])[1:]} - heads
    return tei_html._sorted_refs([r for r in refs | heads if r not in interior])


@lru_cache(maxsize=MAXSIZE)
def _lexicon(root: str, _key: bytes) -> dict:
    return lexicon.load(Path(root))


def lexicon_store(root: Path) -> dict:
    """The edition lexicon — the authored half, which is one field per form."""
    return _lexicon(str(root), stamp(_lexicon_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _native(root: str, _key: bytes) -> dict:
    from ..marks import MarksConfigError
    try:
        return lookup.index(Path(root))
    except MarksConfigError:
        # A root with no `config/marks.json` has no fold table, so it has
        # no buckets — the same answer `entities.load` gives for a missing
        # store, and for the same reason: absence is emptiness, not a 500 on a
        # page that would otherwise render.
        return {"buckets": {}, "by_key": {}, "unkeyable": {}}


def native(root: Path) -> dict:
    """Every Tier-1 form attested in `gt/ocr/`, bucketed and keyed.

    **This is the lexicon's population**, and the reason the reading view does
    not wait on collation: 609 forms with the pages and printed lines they occur
    on, out of a store a human has already been through. A whole-corpus parse,
    so it is read once per change to `gt/ocr/` rather than once per card. Keyed
    on the fold table too, since the buckets are drawn by it, and on the key
    table (`config/handle.json`, the text's or its workspace's), since the keys
    are spelled by it.
    """
    return _native(str(root), _native_key(root))


def _native_key(root: Path) -> bytes:
    """`gt/ocr/`, and every file that decides what a token's form is or whether
    it is native at all: the marks config, the key table, and the two language
    tables (`marks.prose_cut` reads compounds.md, `not_native` forms.md)."""
    from ..layout import shared
    from ..marks import CONFIG, HANDLE
    from ..rulings import LANG_COMPOUNDS, LANG_FORMS, lang_dir
    lang = lang_dir(Path(root))
    return stamp(_gt_ocr_files(root) + [Path(root) / CONFIG, shared(Path(root), HANDLE),
                                        lang / LANG_COMPOUNDS, lang / LANG_FORMS])


def not_native(root: Path) -> frozenset[str]:
    """The forms a language ruling says are not native: ruled `none`, or only
    languages outside Tier-1 (`bâton`, `Hälfte`, `s˙uda`). A glyph selected them
    from `gt/ocr/`, which is a floor and no verdict; the page already sets them
    as prose or as German or Russian, and the lexicon, which is the native
    forms', holds no card for them. A page that sets one as Tier-1 all the same
    (an override) brings it back, through `attestations`."""
    return _not_native(str(root), _native_key(root))


@lru_cache(maxsize=MAXSIZE)
def _not_native(root: str, _key: bytes) -> frozenset[str]:
    from ..langs import is_tier1
    from ..rulings import NOT_FOREIGN, languages
    return frozenset(form for form, (lang, _s) in languages(Path(root)).items()
                     if lang == NOT_FOREIGN or not any(is_tier1(c) for c in lang.split()))


def _forms_path(root: Path) -> Path:
    from ..rulings import LANG_FORMS, lang_dir
    return lang_dir(Path(root)) / LANG_FORMS


def _overrides_path(root: Path) -> Path:
    from ..rulings import LANG_OVERRIDES, lang_dir
    return lang_dir(Path(root)) / LANG_OVERRIDES


def override_glosses(root: Path) -> dict:
    """The forms an `overrides.md` row glosses (`rulings.override_glosses`): the
    dog-driving calls no `forms.md` row may name."""
    return _override_glosses(str(root), stamp([_overrides_path(root)]))


@lru_cache(maxsize=MAXSIZE)
def _override_glosses(root: str, _key: bytes) -> dict:
    from ..rulings import override_glosses as og
    return og(Path(root))


def form_table(root: Path) -> dict:
    """`forms.md`'s rows by form, every column (`rulings.form_rows`), keyed on the
    one file: what a card reads for what its form means."""
    return _form_table(str(root), stamp([_forms_path(root)]))


@lru_cache(maxsize=MAXSIZE)
def _form_table(root: str, _key: bytes) -> dict:
    from ..rulings import form_rows
    return form_rows(Path(root))


def glosses(root: Path) -> dict[str, str]:
    """`{form: one line}` for every form the table glosses, a spelling with no
    cells of its own by its word's (`rulings.glossing_row`), and every form an
    override glosses that the table does not: what a page's link shows on hover."""
    return _glosses(str(root), stamp([_forms_path(root), _overrides_path(root)]))


@lru_cache(maxsize=MAXSIZE)
def _glosses(root: str, _key: bytes) -> dict[str, str]:
    from ..rulings import gloss_line, glossing_row
    rows = form_table(Path(root))
    out = {f: gloss_line(g) for f in rows if (g := glossing_row(rows, f))}
    for f, r in override_glosses(Path(root)).items():
        out.setdefault(f, gloss_line(r))
    return out


class AddressCollision(ValueError):
    """Two forms share a lexicon address's hash. Never resolved by picking one."""


@lru_cache(maxsize=MAXSIZE)
def _lexicon_addresses(root: str, _key: bytes, _lkey: bytes, _tkey: bytes) -> dict[str, str]:
    r = Path(root)
    forms = (({lexicon.norm_form(f["form"]) for f in lookup.attested(native(r))}
              - not_native(r))
             | set(attestations(r)) | set(lexicon_store(r)))
    if clash := addresses.collisions(forms):
        raise AddressCollision(
            "two forms share a lexicon address: "
            + "; ".join(f"{h}: {', '.join(fs)}" for h, fs in sorted(clash.items())))
    return {addresses.form_hash(f): f for f in forms}


def lexicon_addresses(root: Path) -> dict[str, str]:
    """`{hash: form}` over the lexicon's whole population — every form `gt/ocr/`
    attests, every one a collated page sets (which a collator may have typed and
    `gt/ocr/` never held), and every one the note store holds. It is what a
    card's address is looked up in (`addresses.lexicon_hash`), so every form the
    reading view links has a card. Refuses to build if two forms share a hash:
    the route must never open one card for another's address."""
    return _lexicon_addresses(str(root), _native_key(root),
                              stamp(_lexicon_files(root)), stamp(_tei_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _occurrences(root: str, _key: bytes, _ekey: bytes) -> dict:
    r = Path(root)
    return entities.occurrences(sorted(entities.load(r)), tei_html.readable(r),
                                entities.load(r), r)


def occurrences(root: Path) -> dict:
    """Every entity's mentions across the readable corpus, in one sweep.

    **One sweep for the whole store, not one per entity.** A card asks about a
    single entity, and answering it by parsing every page would make the index
    quadratic the moment anything listed more than one — the trap `_attestations`
    below documents, arrived at the same way.

    Widest corpus here and **narrowed per request** at the route, because the
    reading view serves only the pages that exist, and a mentions row pointing
    at a page it would 404 is worse than no row. Keying
    the cache on the mode instead would double it to answer a question a filter
    answers.

    Two stamps, because two stores can change the answer: the pages, and the
    alias table the sweep matches with.
    """
    return _occurrences(str(root), stamp(_readable_files(root)),
                        stamp(_entity_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _attestations(root: str, _key: bytes) -> dict:
    """`{form: [(ref, lang), …]}` over every collated page, in one sweep.

    Per-form it was one parse of every collated page *per form asked about*,
    which is fine for a card and quadratic for an index: 730 pages against 609
    forms is ~445,000 parses for one page view. Nearly free while `tei/` held
    one page — and that is exactly the kind of cost nothing would announce as it
    stopped being free, which is why the sweep was written before it mattered.
    """
    from lxml import etree

    from ..langs import is_tier1
    from ..validate import XML_LANG

    out: dict[str, list[tuple[str, str]]] = {}
    for ref in tei_html.collated(Path(root)):
        try:
            doc = etree.parse(str(tei_html.page_path(ref, Path(root)))).getroot()
        except (OSError, etree.XMLSyntaxError):
            continue
        seen = set()
        for el in doc.iter():
            if not isinstance(el.tag, str):
                continue
            lang = el.get(XML_LANG)
            if not is_tier1(lang):
                continue
            text = lexicon.norm_form("".join(el.itertext()))
            if (text, lang) in seen or not text:
                continue
            seen.add((text, lang))
            out.setdefault(text, []).append((ref, lang))
    return out


def attestations(root: Path) -> dict:
    return _attestations(str(root), stamp(_tei_files(root)))


#: The expensive one, and the reason the ratio in `cache.py` was measured:
#: `search` renders every collated page for every query.
#:
#: **Keyed on the TEI file's bytes and nothing else, which is why the figure
#: geometry is deliberately not in what it returns.** `tei_html` emits a
#: `<figure>` carrying only what the page says; the pictures are joined in at the
#: route, off `fig_layout` below, whose key names the three stores that can
#: change the answer. Putting a box in the rendered HTML would let a corrected
#: `gt/fig/` serve stale placement out of this cache with nothing to signal it.
@lru_cache(maxsize=MAXSIZE)
def _render(path: str, _page: bytes, _toc: bytes, root: str, base: str,
            flags: bool) -> dict:
    return tei_html.render(Path(path), toc_titles(Path(root)), base, flags,
                           _translations(Path(root), Path(path)), Path(root),
                           _known(Path(root)), _counterparts(Path(root)),
                           load(Path(root)),
                           glosses(Path(root)))


@lru_cache(maxsize=MAXSIZE)
def _cards(root: str, _key: bytes) -> dict:
    return entities.cards(Path(root))


def cards(root: Path) -> dict:
    """The disambiguation cards' authored accounts (`entities.cards`). Their files
    sit in the entity store's tree, so its key covers them."""
    return _cards(str(root), stamp(_entity_files(root)))


def _counterparts(root: Path):
    """`form -> reading` for a text whose English sets each Chukchi form's
    counterpart (`counterpart.reading`), or None for one that has no table."""
    from .. import counterpart
    if counterpart.table(root) is None or not (root / "edition" / "translations").is_dir():
        return None
    return _counterparts_once(str(root), counterpart.table(root).path.stat().st_mtime_ns,
                              stamp(_lexicon_files(root)))



@lru_cache(maxsize=4)
def _counterparts_once(root: str, _table: int, _links: bytes):
    """**The other text's index once per process**, as `_known_once` and for its
    reason: keying every render on *The Chukchee*'s `gt/ocr/` cost 0.06 s a page
    (2026-12-23). The price: a running server sets a counterpart from that text as
    it stood at start, until a restart. The table itself is in the page's key, and
    a site build is a fresh process, so it is exact."""
    from .. import addresses, counterpart, layout
    from .. import lexicon as lex
    r = Path(root)
    t = counterpart.table(r)
    oidx = counterpart.other_index(r, t)
    links = {f: rec["counterpart"] for f, rec in lex.load(r).items() if rec["counterpart"]}
    other = t.other_root(r)
    cards = _known(other)
    base = layout.site_base(other)

    @cache
    def reading(form: str) -> dict | None:
        out = counterpart.reading(form, r, t, oidx, links)
        if out and out["status"] != "imputed" and out["spelling"] in cards:
            out = {**out, "href": f"{base}/{addresses.lexicon(out['spelling'])}"}
        return out
    return reading


def _known(root: Path) -> frozenset[str]:
    return _known_once(str(root))


@lru_cache(maxsize=MAXSIZE)
def _known_once(root: str) -> frozenset[str]:
    """The forms the lexicon has a card for, which a page may link — **once per
    process, and deliberately not in the page's key.** Keyed on what
    `lexicon_addresses` is keyed on, it cost 0.08 s a render outside a request
    snapshot and took the reading-view census tests from ~10 s to ~2 min
    (2026-12-01). The price of the memo: a running server links a form that
    gains a card only after a restart, and until then shows it unlinked, never
    as a dead link. A site build is a fresh process, so it is exact."""
    return frozenset(lexicon_addresses(Path(root)).values())


def _translations(root: Path, path: Path) -> dict[str, str] | None:
    """The page's English by source digest, or None for a text that keeps none,
    with the editor's notes laid into it (`translation.lookup_noted`)."""
    from .. import translation
    from ..refs import ref_in
    return translation.lookup_noted(root, ref_in(path.stem))


def render(path: Path, root: Path = Path("."), base: str = BASE,
           flags: bool = True) -> dict:
    """One page's HTML, memoised on the page **and the ToC**.

    **Two files in the key, because two files decide these bytes.** A
    `<milestone>` carries an id and no words — TEI's answer to a heading in a
    div-less text, with the words left to whoever displays it — so the renderer
    reads the title out of `edition/toc.json`. That makes the ToC an input to the
    HTML, and an input that is not in the key is exactly how a corrected heading
    goes on being served with nothing to signal it.

    **This is not a licence to fold in the figure geometry**, which is still
    joined at the route and deliberately absent from what `tei_html` returns. The
    difference is not that the key may hold only one file; it is that the geometry
    join is per-figure over three stores and produces *placement*, where a page
    that placed a picture from a stale cache would look right and be wrong.

    `base` is in the key too: every link in the body names the mount. So is the
    page's translation file (`translation.path_for`), a third file deciding these
    bytes where a text keeps one: an English unit added or removed changes the
    page as surely as an edited heading.
    """
    from .. import counterpart, editorial, translation
    from ..refs import ref_in

    key = stamp([Path(root) / "edition" / "toc.json",
                 translation.path_for(Path(root), ref_in(Path(path).stem)),
                 editorial.path_for(Path(root), ref_in(Path(path).stem)),
                 Path(root) / counterpart.CONFIG, *_lexicon_files(Path(root)),
                 *_entity_files(Path(root)), _forms_path(Path(root)),
                 _overrides_path(Path(root))])
    page = file_digest(Path(path))
    if page is None:
        # A missing file is not cached at all — absence is the ordinary state of a
        # derived tree here, and caching it would outlive the build that fixes it.
        # `cache.by_file`'s rule, kept because this is no longer using it.
        return tei_html.render(Path(path), toc_titles(Path(root)), base, flags,
                               _translations(Path(root), Path(path)), Path(root),
                               _known(Path(root)), _counterparts(Path(root)),
                               load(Path(root)),
                               glosses(Path(root)))
    return _render(str(path), page, key, str(root), base, flags)


render.cache_clear = _render.cache_clear               # type: ignore[attr-defined]
render.cache_info = _render.cache_info                 # type: ignore[attr-defined]


@lru_cache(maxsize=MAXSIZE)
def _toc_titles(root: str, _key: bytes) -> dict[str, dict]:
    from ..layout import lang
    frags = fragments(Path(root))
    prose = lang(Path(root))
    # A heading the print leaves untitled is set by the edition's bracketed pair
    # (`chapters.shown`); the fragment is the entry's own, so no anchor moves.
    return {e["id"]: {"number": d.get("number") or "", "title": d.get("title") or "",
                      "title_en": d.get("title_en") or "",
                      "fragment": frags.get(e["id"], "")}
            for e in load_toc(Path(root)) if e.get("id")
            for d in [chapters.shown(e, prose)]}


def toc_titles(root: Path) -> dict[str, dict]:
    """`{toc id: {number, title, title_en, fragment}}` — what a `<milestone n>` is
    displayed as, and the id it carries (`chapters.fragments`). `title_en` is the
    ToC's English where it carries one (the 1900 *Materials*, at `#llm`), else "".

    The number is carried because the book prints one on every chapter head and
    on nothing else, and a heading that dropped it would be citing a chapter the
    reader cannot find. It is never composed: 23 of the store's entries have one
    and the other 293 print none.
    """
    return _toc_titles(str(root), stamp([Path(root) / "edition" / "toc.json"]))


@lru_cache(maxsize=MAXSIZE)
def _fragments(root: str, _key: bytes) -> dict[str, str]:
    return chapters.fragments(load_toc(Path(root)))[0]


def fragments(root: Path) -> dict[str, str]:
    """`{toc id: fragment}` — the id each heading carries, and every link to one
    goes through. The collisions are `edition runs`'s to report."""
    return _fragments(str(root), stamp([Path(root) / "edition" / "toc.json"]))


@lru_cache(maxsize=MAXSIZE)
def _fig_layout(ref: str, root: str, _key: bytes) -> dict:
    return figures.layout(ref, Path(root))


def fig_layout(ref: str, root: Path) -> dict:
    """One page's figures and where they sat in the measure.

    Two files can change this answer and both are in the key: the figure store —
    geometry *and* caption, the captions deciding the fold and therefore which
    boxes belong to which figure — and the zones the column is read from. It was
    three while the caption text lived in a file of its own; that file is gone and
    the third entry with it, which is the one kind of key change that is safe to
    make: an input folded into one already named. `stamp` folds a missing file in
    as absent, so a page with no figures is a cheap and correct empty rather than
    a special case.
    """
    root = Path(root)
    return _fig_layout(ref, str(root), stamp([
        root / "gt" / "fig" / f"{stem_for(ref, root)}.xml",
        root / "gt" / "zones" / f"{stem_for(ref, root)}.xml",
    ]))


@lru_cache(maxsize=MAXSIZE)
def _atlas(root: str, _key: bytes) -> dict:
    return ui.atlas_data(Path(root), load(Path(root)))


def atlas(root: Path) -> dict:
    """What the browser composes a map from. Keyed on the entities and on every
    file under `edition/geo/`, because an entity's extent is read off the
    bounds of whatever shapes it and its descendants name."""
    root = Path(root)
    return _atlas(str(root), stamp(
        _entity_files(root) + _geo_files(root)))


def _map_key(root: Path) -> bytes:
    return stamp(_entity_files(root) + _geo_files(root) + list(_maps.CODE))


@lru_cache(maxsize=MAXSIZE)
def _map_svgs(root: str, _key: bytes) -> dict[str, str]:
    return _maps.compose(Path(root), atlas(Path(root)))


def map_svgs(root: Path) -> dict[str, str]:
    """`{ident: svg}`: each entity's preview map, the entity alone in the frame of
    what holds it (`mapshots.compose`). Raises `mapshots.Unavailable` with no Node."""
    root = Path(root)
    return _map_svgs(str(root), _map_key(root))


@lru_cache(maxsize=MAXSIZE)
def _mapshots(root: str, _key: bytes) -> dict[str, bytes]:
    return _maps.paint(map_svgs(Path(root)))


def mapshots(root: Path) -> dict[str, bytes]:
    """`{ident: png}`, those maps painted for a link preview (`mapshots.paint`)."""
    root = Path(root)
    return _mapshots(str(root), _map_key(root))


@lru_cache(maxsize=MAXSIZE)
def _shape(ident: str, root: str, _key: bytes) -> dict:
    return geo.shape(ident, Path(root))


def shape(ident: str, root: Path) -> dict:
    """One GeoJSON shape. A single map asks for six or more of these out of
    a 1.2 MB store, each one re-read and re-decoded.

    Keyed on the index plus that one file: `geo.shape` resolves the identity
    through `index()` before reading, so a change to either can change the
    answer and both have to be in the key.
    """
    root = Path(root)
    row = geo.index(root)["shapes"].get(ident) or {}
    files = [geo.geodir(root) / row["file"]] if row.get("file") else []
    return _shape(ident, str(root), stamp([_index_path(root), *files]))


def _index_path(root: Path) -> Path:
    return geo.geodir(root) / "index.json"
