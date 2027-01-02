"""Cached reads of the stores the reading view goes through.

**The cache lives here, not in the stores**, which the CLI also calls: only a long-lived
server gains by it, and the modules underneath stay plain.

Everything here is keyed on contents, never on a timestamp (`cache.py`), and a key must
name every file that can change the answer (`test_stores_keys.py`).
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Collection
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
    folios,
    geo,
    lookup,
    page_names,
    picture_text,
    pictures,
    tei_html,
)
from .. import edition_ui as ui
from ..edition_ui import BASE
from ..kept import gathered
from ..layout import (
    PROJECT_JSON,
    image,
    page_files,
    shared,
    site_base,
    stem,
    stem_for,
    workspace_texts,
)
from ..ns import TEI_NS
from ..refs import norm_ref
from ..state import load_toc
from ..validate import CORPUS_HEADER
from . import mapshots as _maps
from .cache import MAXSIZE, digest, file_digest, listing, stamp


@listing
def _entity_files(root: Path) -> list[Path]:
    # The card files under `disambig/` are among these: their forms are lent to
    # their members as the store loads (`entities.card_claims`).
    return sorted(shared(root, entities.ENTDIR).glob("*/*.md"))


@listing
@listing
def _annotation_files(root: Path) -> list[Path]:
    return sorted((Path(root) / "edition" / "annotations").glob("*/*.md"))


@listing
def _translation_files(root: Path) -> list[Path]:
    return sorted((Path(root) / "edition" / "translations").glob("*.json"))


@listing
def _gt_ocr_files(root: Path) -> list[Path]:
    return sorted(page_files(Path(root) / "gt" / "ocr", ".xml", root))


@listing
def _tei_files(root: Path) -> list[Path]:
    return sorted(page_files(Path(root) / "tei", ".xml", root))


@listing
def _readable_files(root: Path) -> list[Path]:
    """`tei/`'s pages: `readable`'s set."""
    return _tei_files(root)


@listing
def _fig_files(root: Path) -> list[Path]:
    return sorted(p for store in ("gt/fig", "llm/fig")
                  for p in page_files(Path(root) / store, ".xml", root))


@listing
def _geo_files(root: Path) -> list[Path]:
    return sorted(geo.geodir(root).rglob("*.json"))


_watched = listing(chapters.watched)


@lru_cache(maxsize=16)
def _named(root: str, store: str, paths: tuple[Path, ...], _files: bytes, _texts: tuple
           ) -> bytes:
    from .. import names
    return names.naming(paths, Path(root), store).encode()


def _keyed(root: Path, store: str, paths: list[Path]) -> bytes:
    """The key of a store edited by hand: its files, and what the keys in them name now,
    which a correction to a book's page changes."""
    from .. import names
    from ..layout import workspace_texts
    files = stamp(paths)
    return files + _named(str(root), store, tuple(paths), files,
                          tuple(map(names.glance, workspace_texts(root))))


def _entity_key(root: Path) -> bytes:
    from .. import rulings_db
    said = b"" if not rulings_db.exists(root) else b"".join(
        _ruled(book, "dictionary", "language") for book in workspace_texts(root))
    return _keyed(root, entities.ENTDIR, _entity_files(root)) + said


@lru_cache(maxsize=MAXSIZE)
def _work(root: str, _key: bytes) -> dict:
    p = Path(root) / "tei" / "corpus-header.xml"
    if not p.exists():
        return {"title": Path(root).resolve().name, "short": Path(root).resolve().name,
                "author": "", "date": "",
                "scans": [], "sources": [], "licences": [], "subtitle": "", "author_parts": [],
                "origin": "", "licence_urls": [], "publishers": [], "places": [],
                "series": [], "parts": {}}
    doc = etree.parse(str(p))
    tei = f"{{{TEI_NS}}}"
    title = doc.findtext(f".//{tei}titleStmt/{tei}title[@type='main']")
    # Each name part is its own element and the header's indentation is not
    # spacing, so the parts are joined rather than the text taken whole.
    authors = doc.findall(f".//{tei}titleStmt/{tei}author/{tei}persName")
    date = doc.findtext(f".//{tei}sourceDesc//{tei}imprint/{tei}date")
    imprint = f".//{tei}sourceDesc/{tei}biblStruct/{tei}monogr/{tei}imprint"

    def text(el) -> str:
        return "" if el is None else " ".join("".join(el.itertext()).split())

    def attr(el, path: str, name: str) -> str:
        # `is None`, not truthiness: an lxml element with no children is falsy.
        found = el.find(path)
        return "" if found is None else found.get(name, "")

    # The address the edition is published at.
    ptr = doc.find(f".//{tei}publicationStmt/{tei}ptr")
    # For the bar and the tab, which a long title crowds.
    short = doc.findtext(f".//{tei}titleStmt/{tei}title[@type='short']")
    return {"title": title or Path(root).resolve().name,
            "short": short or title or Path(root).resolve().name,
            "subtitle": text(doc.find(f".//{tei}titleStmt/{tei}title[@type='sub']")),
            "author": ", ".join(" ".join("".join(el.itertext()).strip() for el in a)
                                for a in authors),
            # Split, because a citation tag wants "Surname, Forename".
            "author_parts": [{el.tag.removeprefix(tei): text(el) for el in a} for a in authors],
            "date": (date or "").strip(),
            "origin": (ptr.get("target") or "").rstrip("/") if ptr is not None else "",
            "licence_urls": [el.get("target") for el in doc.iterfind(
                f".//{tei}availability/{tei}licence") if el.get("target")],
            "publishers": [text(el) for el in doc.iterfind(f"{imprint}/{tei}publisher")],
            "places": [text(el) for el in doc.iterfind(f"{imprint}/{tei}pubPlace")],
            "series": [{"title": text(s.find(f"{tei}title")),
                        "volume": attr(s, f"{tei}biblScope[@unit='volume']", "n"),
                        "part": attr(s, f"{tei}biblScope[@unit='part']", "n")}
                       for s in doc.iterfind(f".//{tei}sourceDesc/{tei}biblStruct/{tei}series")
                       if s.find(f"{tei}title") is not None],
            # Keyed by part number. The date is only a `@when`, since the volume's range
            # is not a part's date, and never one at `#llm`: a citation tag states it
            # as fact.
            "parts": {b.get("n"): {"title": text(b.find(f"{tei}title")),
                                   "date": "" if attr(b, f"{tei}date", "resp") == "#llm"
                                   else attr(b, f"{tei}date", "when")}
                      for b in doc.iterfind(f".//{tei}listBibl[@type='parts']/{tei}bibl")
                      if b.get("n")},
            # What this edition grants sits in a `<licence>`; a `<bibl>` in a paragraph of
            # `<availability>` itself is what the edition took from someone else: of type
            # `scans`, what the book was read from. A paragraph with none only leads in.
            "scans": [_header_html(el) for el in doc.iterfind(f".//{tei}availability/{tei}p")
                      if el.find(f"{tei}bibl[@type='scans']") is not None],
            "sources": [_header_html(el) for el in doc.iterfind(f".//{tei}availability/{tei}p")
                        if el.find(f"{tei}bibl") is not None
                        and el.find(f"{tei}bibl[@type='scans']") is None],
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
    return _translators(str(root), stamp(_translation_files(root)))


def work(root: Path) -> dict:
    """What the book is called, from its own header; the folder's name where a text has
    no header yet."""
    return _work(str(root), stamp([Path(root) / "tei" / "corpus-header.xml"]))


@lru_cache(maxsize=MAXSIZE)
def _load(root: str, _key: bytes) -> dict:
    return entities.load(Path(root))


def load(root: Path) -> dict:
    """The encyclopedia."""
    return _load(str(root), _entity_key(root))


@lru_cache(maxsize=MAXSIZE)
def _annotations(root: str, _key: bytes) -> dict:
    from .. import annotations as ann
    return ann.load(Path(root))


def annotations(root: Path) -> dict:
    """The editor's notices and supplements."""
    from ..annotations import ANNDIR
    return _annotations(str(root), _keyed(root, ANNDIR, _annotation_files(root)))


@listing
def _ledger_files(root: Path) -> list[Path]:
    return [shared(root, pictures.LEDGER)]


@lru_cache(maxsize=MAXSIZE)
def _pictures(root: str, _key: bytes) -> dict:
    return pictures.load(Path(root))


def picture_ledger(root: Path) -> dict:
    """The picture ledger."""
    return _pictures(str(root), stamp(_ledger_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _check(root: str, _key: bytes) -> dict:
    return entities.check(Path(root))


def check(root: Path) -> dict:
    """`entity check`'s report. Keyed on the picture ledger and the geo index too, since
    the check reads both."""
    return _check(str(root), _entity_key(root) + stamp(
        _ledger_files(root) + [_index_path(Path(root))]))


@lru_cache(maxsize=MAXSIZE)
def _readable(root: str, _key: bytes) -> list[str]:
    return tei_html.readable(Path(root))


def readable(root: Path) -> list[str]:
    """Every page in `tei/` (`tei_html.readable`)."""
    return _readable(str(root), stamp(_readable_files(root)))


@listing
def _split_files(root: Path) -> list[Path]:
    """Every list a leaf ruling can be written in, derived from the vocabulary so that a
    new kind cannot be missing from the key."""
    from ..zones import list_files
    return list_files(Path(root))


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
    """`{ref: kind}` for every leaf out of the tracks. Keyed as `exempt`."""
    return _leaf_kinds(str(root), stamp(_split_files(root)))


@listing
def _runs_files(root: Path) -> list[Path]:
    """`runs.json`, every store a declared run names as its source, and all that a
    chapter's span is derived from: the ToC and every page."""
    p = Path(root) / apparatus.RUNS_JSON
    out = [p]
    for r in apparatus.load_runs(Path(root)):
        if r.get("source"):
            out.append(Path(root) / r["source"])
    return out + _watched(Path(root))


@lru_cache(maxsize=MAXSIZE)
def _runs(root: str, _key: bytes) -> list[dict]:
    return apparatus.runs(Path(root))


def runs(root: Path) -> list[dict]:
    """Every run the edition serves."""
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
    """A run's backing store, normalised. Keyed on the file it names."""
    src = run.get("source")
    return _run_store(str(root), run.get("id") or "",
                      stamp([Path(root) / src] if src else []))


def _on_disk(root: Path, name: str, what: str, key: bytes, made: Callable[[], dict],
             of_text: bool = True) -> dict:
    """`made()`, gathered from the whole book, kept in `mz/` under the key its cache here has,
    so that the first page after a start does not wait for it. JSON: a dict's keys come back
    strings. `of_text` is off for what no word of the book has a part in, which then holds
    whatever its text does."""
    if not (root / "mz").is_dir():         # a tree that keeps nothing derived
        return made()
    from ..names import glance
    return gathered(root, f"mz/{name}.json", glance(root) if of_text else "no text",
                    f"harness.{name}", what, made, also=key.hex())


@lru_cache(maxsize=MAXSIZE)
def _folio_index(root: str, key: bytes) -> dict:
    r = Path(root)
    return {folios.key(f): ws for f, ws in _on_disk(
        r, "folios", "the page numbers and the leaves that have them", key,
        lambda: apparatus.folio_index(r)).items()}


def folio_index(root: Path) -> dict:
    """The folio witnesses, keyed on every witness's store."""
    return _folio_index(str(root), stamp(
        _tei_files(root) + _gt_ocr_files(root) + _runs_files(root) + folios.files(root)))


@lru_cache(maxsize=MAXSIZE)
def _served_folios(root: str, _key: bytes) -> dict:
    r = Path(root)
    shown = set(readable(r)) | set(exempt(r))
    among = runs(r)

    def served(ref: str) -> bool:
        return ref in shown or apparatus.run_for(ref, r, among=among) is not None

    return {f: kept for f, ws in folio_index(r).items()
            if (kept := [w for w in ws if served(w["ref"])])}


def served_folios(root: Path) -> dict:
    """`folio_index` less every witness on a leaf this view would refuse.

    A run serves every leaf it holds, one with no page as a gap that says why; a leaf
    outside every run 404s unless it is generated or ruled exempt. So the view links and
    resolves folios through this and **never through the index**.
    """
    return _served_folios(str(root), stamp(
        _readable_files(root) + _gt_ocr_files(root) + _runs_files(root)
        + _split_files(root) + folios.files(root)))


@lru_cache(maxsize=MAXSIZE)
def _page_names(root: str, key: bytes, _seen: str) -> page_names.Names:
    r = Path(root)

    def made() -> page_names.Names:
        shown = {*readable(r), *exempt(r), *(norm_ref(x) for run in runs(r) for x in run["refs"])}
        return page_names.names(r, folio_index(r), runs(r), served=shown.__contains__)
    return page_names.Names({ref: page_names.Name(*n) for ref, n in _on_disk(
        r, "page_names", "what each leaf is called", key, made).items()})


def page_names_of(root: Path) -> page_names.Names:
    """What each leaf is called to a reader, and where it is shown. Every page asks, so the
    text's own stores are told by `text.glance` and not read: digesting each page's lines
    was 50 ms a request."""
    from ..names import glance
    return _page_names(str(root), stamp(_runs_files(root)), glance(root))


def citer(root: Path, base: str, bare: Callable[[str], bool] | None = None) -> page_names.Citer:
    """Page numbers for the scans authored prose cites, as the reader of this book is told
    them. `bare` says where `1-044` alone means a page of it: in its own notes."""
    root = Path(root)

    def book(name: str) -> page_names.Book | None:
        t = root if name == stem(root) else next(
            (t for t in workspace_texts(root) if stem(t) == name), None)
        if t is None:
            return None
        at = base if name == stem(root) else site_base(t)
        return page_names.Book(work(t)["short"], page_names_of(t),
                               lambda _, n: at + n.url if n.url else "")
    return page_names.Citer(stem(root), book, bare)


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
    where `apparatus.locate` would send a ToC link, resolved ahead of time for the
    contents panel. A path under the reading view's mount: the caller prefixes that."""
    return _heading_urls(str(root), stamp(_runs_files(root)))


def folio_by_ref(root: Path) -> dict[str, int]:
    """The folio index inverted — `{ref: folio}` — for a list of refs, where
    `apparatus.folio_of` would walk the index once per row.

    A ref witnessed at two folios keeps the first, `folio_index` putting the strongest
    witness first; the disagreement is `apparatus.locate`'s to report.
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
def _by_plate(root: str, rid: str, key: bytes) -> dict:
    run = next((r for r in apparatus.load_runs(Path(root)) if r.get("id") == rid), None)
    doc = apparatus.store_for(run or {}, Path(root))
    return _on_disk(Path(root), "plates", "the leaf each plate is on", key + rid.encode(),
                    lambda: figures.by_plate([e for e in doc["entries"]
                                              if e.get("kind") == "plate"], Path(root)))


def by_plate(root: Path, run: dict) -> dict:
    """Roman plate number -> the leaf it is on and the pictures on it. Keyed on
    both sides of the join, since either moving changes the answer."""
    src = run.get("source")
    return _by_plate(str(root), run.get("id") or "", stamp(
        ([Path(root) / src] if src else [])
        + _fig_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _by_number(root: str, key: bytes) -> dict:
    return _on_disk(Path(root), "figures", "the boxes each figure number names", key,
                    lambda: figures.by_number(Path(root)))


def by_number(root: Path) -> dict:
    """Printed figure number -> the zones carrying it. The List of Illustrations
    links through this."""
    return _by_number(str(root), stamp(_fig_files(root) + _split_files(root))
                      + _ruled(root, "figure_number"))


@lru_cache(maxsize=MAXSIZE)
def _figure_boxes(root: str, ref: str, _key: bytes) -> tuple:
    return tuple(figures.figure_boxes(ref, Path(root)))


def figure_boxes(ref: str, root: Path) -> tuple:
    """One leaf's figures, with the numbers their captions print. Keyed on that
    leaf's own `gt/fig/` file, so a re-boxed plate moves only its own pages."""
    return _figure_boxes(str(root), ref, stamp(
        [figures.alto_for(ref, Path(root), s) for s in ("gt/fig", "llm/fig")])
        + _ruled(root, "figure_number"))


@lru_cache(maxsize=MAXSIZE)
def _captions_on(root: str, ref: str, _key: bytes) -> tuple:
    from ..text import book
    return tuple(c["text"] for c in book(Path(root)).captions(ref).values())


@lru_cache(maxsize=4096)
def _png_size(path: str, _mtime: int) -> tuple[int, int] | None:
    with open(path, "rb") as f:
        head = f.read(24)
    return (int.from_bytes(head[16:20]), int.from_bytes(head[20:24])) \
        if head[:4] == b"\x89PNG" else None


def crop(ref: str, zone: str, root: Path, base: str, fig: dict) -> dict:
    """One cut-out picture of `fig`: its address, what it shows for a reader who cannot see it,
    or its caption where nobody has said, and the size a page keeps for it. Without one the
    page grows as each arrives, and a link into it no longer stands where it led."""
    key = figures.zone_suffix(zone)
    path = figures.crop_source(ref, key, Path(root))[0]
    try:
        size = _png_size(str(path), path.stat().st_mtime_ns)
    except OSError:                             # not cut yet: the route says so
        size = None
    said = picture_text.said(root).get(picture_text.figure(root, ref, key))
    name = f"Figure {fig['n']}" if fig.get("n") else "Figure"
    return {"url": f"{base}/fig/{ref}/{key}.png", "size": size,
            "alt": said.full if said else fig.get("caption") or name}


def captions_html(ref: str, root: Path, base: str) -> dict[str, str]:
    """`{zone suffix: its caption}` on a leaf with no page, its native forms linked."""
    from ..generate import captions_marked
    return {z: tei_html.caption(t, ref, Path(root), base, _known(Path(root)),
                                glosses(Path(root)))
            for z, t in captions_marked(ref, Path(root), store=load(root)).items()}


def captions_on(ref: str, root: Path) -> tuple:
    """Every caption one leaf prints, paired to nothing. `figure_boxes` folds
    captions onto pictures by geometry and drops one the geometry pairs to no
    picture; a reference wants the caption that prints its number whether or not
    the pairing kept it. Keyed on the same file, for the same reason."""
    return _captions_on(str(root), ref, stamp(
        [figures.alto_for(ref, Path(root), s) for s in ("gt/fig", "llm/fig")])
        + _ruled(root, "figure_number"))


def loi_run(root: Path) -> dict:
    """The List of Illustrations run, which is what locates the plates. Found by `kind`
    (`apparatus.KINDS`), since the id is one book's own word."""
    return next((r for r in apparatus.load_runs(root) if r.get("kind") == "loi"), {})


@lru_cache(maxsize=MAXSIZE)
def _authority_names(root: str, _key: bytes) -> frozenset:
    return apparatus.authority_names(Path(root))


def authority_names(root: Path) -> frozenset:
    """The names Bogoras cites other people's work under, from `Authorities Quoted`. A
    cross-reference is only this book's if no authority stands in front of it."""
    run = next((r for r in apparatus.load_runs(root)
                if r.get("kind") == "authorities"), {})
    src = run.get("source")
    return _authority_names(str(root),
                            stamp([Path(root) / src] if src else []))


@lru_cache(maxsize=MAXSIZE)
def _printed_numbers(root: str, run_id: str, _key: bytes) -> tuple:
    from .. import targets
    return targets.printed_numbers(
        run_store(Path(root), loi_run(Path(root)))["entries"])


def printed_numbers(root: Path) -> tuple[frozenset, frozenset]:
    """`(plates, figures)` — every picture number the book's own printed List of
    Illustrations carries.

    It lets `outside_the_book` refuse a reference on its number alone. **Not `by_number`
    and not `by_plate`**: those say whether anyone has boxed the picture yet, and taking
    the range off the boxes would make every unkeyed figure foreign.
    """
    run = loi_run(root)
    src = run.get("source")
    return _printed_numbers(str(root), run.get("id") or "",
                            stamp([Path(root) / src] if src else []))


@lru_cache(maxsize=2)
def _joined(root: str, _key: bytes):
    """The joined book, which both downloads are made of. **Neither may change it.**"""
    from .. import tei_book
    return tei_book.build(Path(root))


def _joined_key(root: Path) -> bytes:
    """Everything `tei_book.build` reads, as it stands now."""
    from ..annotations import ANNDIR
    return b"".join([
        _entity_key(root), _meanings_key(root), _native_key(root),
        _keyed(root, ANNDIR, _annotation_files(root)),
        _ruled(root, "figure_number", "reference_here", "editorial_note"),
        *(_ruled(t, "picture_text") for t in workspace_texts(root)),
        stamp(_translation_files(root)),
        stamp([Path(root) / CORPUS_HEADER, *_runs_files(root),
               # Another book's too: an entry may show one of its figures.
               *(p for t in workspace_texts(root) for p in _fig_files(t)),
               *_split_files(root), *_ledger_files(root), *_geo_files(root)])])


@lru_cache(maxsize=4)
def _tei_book(root: str, key: bytes) -> bytes:
    from .. import tei_book
    book = _joined(root, key)
    if why := tei_book.errors(book, Path(root)):
        raise ValueError(f"the joined book is not conformant TEI: {why[0]}")
    return tei_book.serialize(book).encode()


def tei_book(root: Path) -> bytes:
    """The whole book as one TEI file (`harness/tei_book.py`), made when first asked for
    and again when a store it is made of has moved."""
    return _tei_book(str(root), _joined_key(root))


@listing
def _picture_files(root: Path) -> list[Path]:
    """Every picture an EPUB may hold but the maps: the crops, the editor's own over them,
    each file a cover, an entry or an annotation names, and the copies of Commons'."""
    at = [Path(root) / figures.CROPDIR, Path(root) / figures.FIG_IMG,
          shared(root, pictures.KEPT)]
    named = [*load(root).values(), *annotations(root).values(), image(root) or {}]
    return sorted({p for d in at for p in d.glob("*")}
                  | {p for r in named if (v := r.get("image"))
                     and (p := pictures.source_path(v, root))})


@lru_cache(maxsize=4)
def _epub(root: str, text: str, key: bytes, _pictures: bytes, _when: str) -> bytes | str:
    """The file, or why it is refused, which is as slow to find out. A tool that is not
    installed is raised, and so looked for again."""
    from ..epub.make import Unequipped, make
    try:
        return make(Path(root), book=_joined(root, key), text=text)[0]
    except Unequipped:
        raise
    except ValueError as e:
        return str(e)


def epub(root: Path, text: str = "") -> bytes:
    """The text's EPUB (`harness/epub/make.py`), in the languages `text` names, as `tei_book` is: made when first asked
    for, and again when the book, a picture, the cover or the last commit has moved. A
    ValueError with the reason where it is refused."""
    from ..epub.make import modified
    got = _epub(str(root), text, _joined_key(root), stamp(
        [Path(root) / PROJECT_JSON, *_picture_files(root),
         *_maps.CODE]), modified(root))
    if isinstance(got, str):
        raise ValueError(got)
    return got


def targets(root: Path):
    """The text's resolver (`targets.Targets`), off this module's caches."""
    from .. import targets as T
    from ..rulings import reference_patterns, references_here
    loi = loi_run(root)
    plates, figs = printed_numbers(root)
    return T.Targets(
        names=authority_names(root), pats=reference_patterns(root),
        by_plate=by_plate(root, loi), by_number=by_number(root),
        numbered=figures.plate_numbers(root), here=references_here(root),
        plates=plates, figures=figs,
        plate_captions=T.plate_captions(run_store(root, loi)["entries"]) if loi else {},
        figures_on=lambda leaf: figure_boxes(leaf, root),
        captions_on=lambda leaf: captions_on(leaf, root),
        toc=lambda: load_toc(root), level=chapters.level(root),
        folios=lambda: folio_index(root))


def text_leaves(root: Path) -> list[str]:
    """Every leaf of text this sitting can show, one per scan, in scan order.

    **What a sweep over the text walks**: search, an entity's mentions, a census.
    `in_reading_order` is the wrong list for any of those, since it keeps only the
    first leaf of a run and so skips the inside of every chapter.
    """
    return readable(root)


def in_reading_order(root: Path) -> list[str]:
    """The listing prev/next walks, in scan order — prose and plates alike.

    **Not a list of pages**: a run is one entry here, however many leaves it holds.
    A sweep over the text wants `text_leaves`.

    The exempt pages are in it, so that prev/next can cross a plate.

    **A run stands in the list as its first ref and its other leaves are dropped**: they
    redirect to the page the run is on. `run_for` says whether a member stands for several
    scans.
    """
    refs = set(tei_html._sorted_refs([*text_leaves(root), *exempt(root)]))
    every = runs(root)
    # A run's head stands for it whenever *any* of its leaves can be shown, or a chapter
    # whose opening leaf has no page yet would leave the listing. A head is never
    # interior: a leaf two chapters share is one's last leaf and the other's head.
    heads = {norm_ref(run["refs"][0]) for run in every if run.get("refs")
             and any(norm_ref(r) in refs for r in run["refs"])}
    interior = {norm_ref(r) for run in every
                for r in (run.get("refs") or [])[1:]} - heads
    return tei_html._sorted_refs([r for r in refs | heads if r not in interior])


@lru_cache(maxsize=MAXSIZE)
def _native(root: str, _key: bytes) -> dict:
    from ..marks import MarksConfigError
    try:
        return lookup.index(Path(root))
    except MarksConfigError:
        # A root with no `config/marks.json` has no fold table and so no buckets, which
        # must not be a 500 on a page that would otherwise render.
        return {"buckets": {}, "by_key": {}, "unkeyable": {}}


def native(root: Path) -> dict:
    """Every Tier-1 form attested in `gt/ocr/`, bucketed and keyed.

    The forms the lexicon counts, with the pages and printed lines they occur on, out of
    a store a human has been through. A whole-corpus parse. Keyed on the fold table, which
    draws the buckets, and the key table (`config/handle.json`, the text's or its
    workspace's), which spells the keys.
    """
    return _native(str(root), _native_key(root))


def _native_key(root: Path) -> bytes:
    """`gt/ocr/`, and every file that decides what a token's form is or whether
    it is native at all: the marks config, the key table, and the two language
    tables (`marks.prose_cut` reads `compound`, `not_native` `language`)."""
    from ..layout import shared
    from ..marks import CONFIG, HANDLE
    return stamp(_gt_ocr_files(root) + [Path(root) / CONFIG, shared(Path(root), HANDLE)]
                 ) + _ruled(root, "compound", "language")


def not_native(root: Path) -> frozenset[str]:
    """The forms a language ruling says are not native: ruled `none`, or only
    languages outside Tier-1 (`bâton`, `Hälfte`, `s˙uda`). A glyph selected them from
    `gt/ocr/`, which is no verdict, and the lexicon holds no card for them. A page that
    sets one as Tier-1 all the same (a `language_here` row) brings it back, through
    `attestations`."""
    return _not_native(str(root), _native_key(root))


@lru_cache(maxsize=MAXSIZE)
def _not_native(root: str, _key: bytes) -> frozenset[str]:
    from ..rulings import not_native as read
    return read(Path(root))


def _ruled(root: Path, *tables: str) -> bytes:
    """The part of a key that says what this book's rulings of `tables` are now."""
    from .. import rulings_db
    return b"".join(rulings_db.digest(Path(root), t) for t in tables)


def _dictionary_roots(root: Path) -> list[Path]:
    """The books a meaning is looked for in: this one, then the workspace's others."""
    from ..layout import PROJECT_JSON, workspace_root
    ws = workspace_root(root)
    others = sorted(p.parent for p in ws.glob(f"*/{PROJECT_JSON}")
                    if p.parent.resolve() != Path(root).resolve()) if ws else []
    return [Path(root), *others]


def _meanings_key(root: Path) -> bytes:
    return b"".join(_ruled(r, "dictionary") for r in _dictionary_roots(root))


def languages(root: Path) -> dict[str, str]:
    """The language codes each form is ruled to be of (`rulings.languages_of`)."""
    return _languages(str(root), _ruled(root, "language") + _ruled(root, "language_here"))


@lru_cache(maxsize=4)
def _languages(root: str, _key: bytes) -> dict[str, str]:
    from ..rulings import languages_of
    return languages_of(Path(root))


def dictionary(root: Path) -> dict:
    """What each form means (`rulings.dictionary`)."""
    return _dictionary(str(root), _meanings_key(root))


@lru_cache(maxsize=MAXSIZE)
def _dictionary(root: str, _key: bytes) -> dict:
    from ..rulings import dictionary as read
    return read(Path(root))


def elsewhere(root: Path, form: str) -> list[dict]:
    """The same word in the workspace's other books: `{title, form, href, means}`, `href`
    blank where that book has no card for it."""
    from ..layout import site_base, stem
    from ..rulings import _said, book_title, in_short
    mine, out = dictionary(root).get(form), []
    if mine and mine.there:
        out.append((next(r for r in _dictionary_roots(root)[1:] if stem(r) == mine.there.book),
                    mine.there.form, mine.there.means))
    for r in _dictionary_roots(root)[1:]:
        out += [(r, f, _said(m._replace(there=None)) or in_short(m))
                for f, m in dictionary(r).items()
                if m.there and (m.there.book, m.there.form) == (stem(root), form)]
    return [{"title": book_title(r), "form": f, "means": means,
             "href": f"{site_base(r)}/{addresses.lexicon(f)}" if f in _known(r) else ""}
            for r, f, means in out]


def glosses(root: Path) -> dict[str, str]:
    """`{form: one line}` for every form the dictionary says anything of, a spelling with
    no cells of its own by its word's (`rulings.meaning`): what a page's link shows on
    hover."""
    return _glosses(str(root), _meanings_key(root))


@lru_cache(maxsize=MAXSIZE)
def _glosses(root: str, _key: bytes) -> dict[str, str]:
    from ..rulings import gloss_line, meaning
    rows = dictionary(Path(root))
    return {f: gloss_line(rows, m) for f in rows if (m := meaning(rows, f))}


class AddressCollision(ValueError):
    """Two forms share a lexicon address's hash. Never resolved by picking one."""


@lru_cache(maxsize=MAXSIZE)
def _lexicon_addresses(root: str, _key: bytes, _mkey: bytes, _tkey: bytes) -> dict[str, str]:
    r = Path(root)
    forms = (({lookup.norm_form(f["form"]) for f in lookup.attested(native(r))}
              - not_native(r))
             | set(attestations(r)) | set(phrases(r))
             | {f for f, m in dictionary(r).items() if m.remark})
    if clash := addresses.collisions(forms):
        raise AddressCollision(
            "two forms share a lexicon address: "
            + "; ".join(f"{h}: {', '.join(fs)}" for h, fs in sorted(clash.items())))
    return {addresses.form_hash(f): f for f in forms}


def lexicon_addresses(root: Path) -> dict[str, str]:
    """`{hash: form}` over the lexicon's whole population — every form `gt/ocr/`
    attests, every one a page in `tei/` sets, every phrase the dictionary explains
    (`phrases`), and every one with a longer note. It is what a card's address is looked up in (`addresses.lexicon_hash`),
    so every form the reading view links has a card. Refuses to build if two
    forms share a hash: the route must never open one card for another's
    address."""
    return _lexicon_addresses(str(root), _native_key(root),
                              _meanings_key(root), stamp(_tei_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _spellings(root: str, _key: bytes) -> bytes:
    store = load(Path(root))
    return digest(repr((sorted(store), sorted(entities.alias_index(store).items()))).encode())


@lru_cache(maxsize=MAXSIZE)
def _occurrences(root: str, key: bytes, spelt: bytes) -> dict:
    r = Path(root)
    return _on_disk(r, "mentions", "where each entry is named", key + spelt + b"+names", lambda:
                    entities.occurrences([*sorted(load(r)), *contested(r)],
                                         tei_html.readable(r), load(r), r))


def occurrences(root: Path) -> dict:
    """Every entity's mentions across the readable corpus, in one sweep for the whole
    store: a sweep per entity would make any listing quadratic.

    The route narrows it per request to pages the view serves. Keyed on the pages and on
    the alias table the sweep matches with, not the entries' files: the card opens after
    every save, and most change no spelling.
    """
    return _occurrences(str(root), stamp(_readable_files(root)),
                        _spellings(str(root), _entity_key(root)))


@lru_cache(maxsize=MAXSIZE)
def _attestations(root: str, _key: bytes) -> tuple[dict, frozenset[str], dict[str, list[str]]]:
    """`{form: [(ref, lang), …]}` over every page in `tei/`, in one sweep: a sweep per
    form would make an index quadratic. With it, the forms that are only ever a misprint
    the page corrects, and `{phrase: [ref, …]}` for what a page sets as a `<phr>`
    and every run of words where it can set none (`unmarked_phrases`)."""
    from lxml import etree

    from ..langs import is_tier1
    from ..layout import native_langs
    from ..tei_text import reads, unmarked_phrases
    from ..validate import XML_LANG
    native = native_langs(Path(root))

    out: dict[str, list[tuple[str, str]]] = {}
    stands: set[str] = set()
    phrased: dict[str, dict[str, None]] = {}
    for ref in tei_html.readable(Path(root)):
        try:
            doc = etree.parse(str(tei_html.page_path(ref, Path(root)))).getroot()
        except (OSError, etree.XMLSyntaxError):
            continue
        seen = set()
        for el in doc.iter():
            if not isinstance(el.tag, str):
                continue
            if (etree.QName(el).localname == "phr"
                    and next(el.iterancestors("{*}sic"), None) is None):
                phrased.setdefault(lookup.norm_form(reads(el)), {})[ref] = None
            for run, _words in unmarked_phrases(el):
                phrased.setdefault(lookup.norm_form(run), {})[ref] = None
            lang = el.get(XML_LANG)
            if not is_tier1(lang, native):
                continue
            text = lookup.norm_form("".join(el.itertext()))
            if text not in stands and next(el.iterancestors("{*}sic"), None) is None:
                stands.add(text)
            if (text, lang) in seen or not text:
                continue
            seen.add((text, lang))
            out.setdefault(text, []).append((ref, lang))
    return out, frozenset(out.keys() - stands), {f: [*on] for f, on in phrased.items()}


def attestations(root: Path) -> dict:
    return _attestations(str(root), stamp(_tei_files(root)))[0]


def misprints(root: Path) -> frozenset[str]:
    """The forms every page that has them corrects."""
    return _attestations(str(root), stamp(_tei_files(root)))[1]


def phrases(root: Path) -> dict[str, list[str]]:
    """`{phrase: [ref, …]}`: the phrases with a card, each a page sets, as a `<phr>` or
    where it can set none, and the dictionary has a row for. Apart from `attestations`, whose forms are the book's words."""
    rows = dictionary(root)
    return {f: on for f, on in _attestations(str(root), stamp(_tei_files(root)))[2].items()
            if f in rows}


def phrase_lines(root: Path) -> dict[str, list[dict]]:
    """`{phrase: [{ref, text}, …]}`: the printed lines each of `phrases` is on, as `native`
    gives a word's, off lines a human has checked. One broken over two has both, ` / ` between."""
    return _phrase_lines(str(root), _native_key(root) + _meanings_key(root)
                         + stamp(_tei_files(root)))


@lru_cache(maxsize=MAXSIZE)
def _phrase_lines(root: str, _key: bytes) -> dict[str, list[dict]]:
    from ..generate import phrase_matcher
    from .omnibar import _passages
    out: dict[str, list[dict]] = {}
    matcher = phrase_matcher(dict.fromkeys(phrases(Path(root)), ("", "")))
    for p in _passages(Path(root)) if matcher else ():
        lines, n, at = [], 0, 0
        for ref, _line, rank, count in p["at"]:
            if said := " ".join(p["words"][n:n + count]):
                lines.append((at, at + len(said), ref, rank, said))
                at += len(said) + 1
            n += count
        for m in matcher.finditer(" ".join(p["words"])):
            on = [ln for ln in lines if ln[0] < m.end() and m.start() < ln[1]]
            if all(rank == "gt" for _, _, _, rank, _ in on):
                out.setdefault(lookup.norm_form(m.group()), []).append(
                    {"ref": on[0][2], "text": " / ".join(ln[4] for ln in on)})
    return out


#: The expensive one: `search` renders every page in `tei/` for every query. `render`
#: builds the key.
#:
#: **The figure geometry must not be in what it returns**, since the key names no figure
#: store: a corrected `gt/fig/` would serve stale placement. `tei_html` emits a `<figure>`
#: with only what the page says, and the route joins the pictures in off `fig_layout`.
@lru_cache(maxsize=MAXSIZE)
def _render(path: str, _page: bytes, _toc: bytes, root: str, base: str,
            flags: bool) -> dict:
    return tei_html.render(Path(path), toc_titles(Path(root)), base, flags,
                           _translations(Path(root), Path(path)), Path(root),
                           _known(Path(root)), _counterparts(Path(root)),
                           load(Path(root)), glosses(Path(root)),
                           _notes(Path(root), Path(path)), entry_lines(Path(root)))


@lru_cache(maxsize=MAXSIZE)
def _cards(root: str, _key: bytes) -> dict:
    return entities.cards(Path(root))


def cards(root: Path) -> dict:
    """The disambiguation cards' authored accounts (`entities.cards`). Their files
    sit in the entity store's tree, so its key covers them."""
    return _cards(str(root), _entity_key(root))


@lru_cache(maxsize=MAXSIZE)
def _contested(root: str, _key: bytes) -> dict[str, dict]:
    return entities.disambiguations(entities.alias_index(load(Path(root))))


def contested(root: Path) -> dict[str, dict]:
    """Every name more than one entry has, `entities.disambiguations`."""
    return _contested(str(root), _entity_key(root))


@lru_cache(maxsize=MAXSIZE)
def _entry_lines(root: str, _key: bytes) -> dict[str, str]:
    from . import meta
    store = load(Path(root))
    out = {i: meta.entity_line(rec, store) for i, rec in store.items()}
    for i, d in contested(Path(root)).items():
        names = [store[m]["canonical"] for m in d["ids"]]
        out[i] = f"One of {len(names)}: " + "; ".join(names)
    return out


def entry_lines(root: Path) -> dict[str, str]:
    """`{id: what it is, in a line}` for every entry and every contested name: what a link
    to it says when it is pointed at."""
    return _entry_lines(str(root), _entity_key(root))


def _counterparts(root: Path):
    """`(form, lang) -> reading` for a text whose English sets a native form's
    counterpart (`counterpart.reading`), or None for one that has no table. A form in
    another language than the table's has none."""
    from .. import counterpart
    if counterpart.table(root) is None or not (root / "edition" / "translations").is_dir():
        return None
    return _counterparts_once(str(root), counterpart.table(root).path.stat().st_mtime_ns,
                              _meanings_key(root))



def linked(root: Path, book: str, printed: Collection[str] = ()
           ) -> tuple[dict[str, str], dict[str, str]]:
    """Which word of `book` each form here is, as the dictionary's `same_as` has it: those
    whose row the editor has approved, and the rest. A spelling is linked as its word is,
    with its own first letter, large or small, where `printed`, the book's forms, has that."""
    out: tuple[dict[str, str], dict[str, str]] = {}, {}
    rows = dictionary(root)
    for f, m in rows.items():
        head = m if m.there or m.tags else rows.get(m.word)
        if head is None or not head.there or head.there.book != book:
            continue
        there = head.there.form
        if head is not m:
            first = there[:1].upper() if f[:1].isupper() else there[:1].lower()
            there = first + there[1:] if first + there[1:] in printed else there
        out[not (m.approved and head.approved)][f] = there
    return out


@lru_cache(maxsize=4)
def _counterparts_once(root: str, _table: int, _links: bytes):
    """**The other text's index once per process**, as `_known_once` and for its reason:
    keying every render on *The Chukchee*'s `gt/ocr/` cost 0.06 s a page. So a running
    server sets a counterpart from that text as it stood at start; a site build is a fresh
    process and exact. The table itself is in the page's key."""
    from .. import addresses, counterpart, langs, layout
    r = Path(root)
    t = counterpart.table(r)
    oidx = counterpart.other_index(r, t)
    other = t.other_root(r)
    links, said = linked(r, layout.stem(other), oidx["forms"])
    cards = _known(other)
    base = layout.site_base(other)

    @cache
    def reading(form: str, lang: str) -> dict | None:
        if langs.base(lang) != t.lang:
            return None
        out = counterpart.reading(form, r, t, oidx, links, said)
        if out and out["status"] != "imputed" and out["spelling"] in cards:
            out = {**out, "href": f"{base}/{addresses.lexicon(out['spelling'])}"}
        return out
    return reading


def _known(root: Path) -> frozenset[str]:
    return _known_once(str(root))


@lru_cache(maxsize=MAXSIZE)
def _known_once(root: str) -> frozenset[str]:
    """The forms the lexicon has a card for, which a page may link — **once per
    process, and deliberately not in the page's key**, where `lexicon_addresses`' key
    would cost 0.08 s a render. So a running server links a form that gains a card only
    after a restart, and until then shows it unlinked. A site build is a fresh process,
    so it is exact."""
    return frozenset(lexicon_addresses(Path(root)).values())


def _translations(root: Path, path: Path) -> dict[str, str] | None:
    """The page's English by source digest, or None for a text that keeps none."""
    from .. import translation
    from ..refs import ref_in
    return translation.lookup(root, ref_in(path.stem))


def _notes(root: Path, path: Path) -> dict:
    """What stands below the page's blocks: the editor's notes (`editorial.of_page`), then the
    lines that lead elsewhere (`see_also`)."""
    from .. import editorial, see_also
    from ..refs import ref_in
    out = editorial.of_page(root, ref_in(path.stem))
    for line in see_also.load(root, ref_in(path.stem)):
        out.setdefault(line.src, []).append(line)
    return out


def render(path: Path, root: Path = Path("."), base: str = BASE,
           flags: bool = True) -> dict:
    """One page's HTML, memoised on the page and on every other file that decides its
    bytes: the ToC (a `<milestone>` carries an id, and its words come from
    `edition/toc.json`), the page's translation and editor's notes, the counterpart
    table, the entities, and `rulings/dictionary`. `base` is in
    the key too, since every link names the mount.

    **Never the figure geometry**, which the route joins (see `_render`).
    """
    from .. import counterpart, translation
    from ..refs import ref_in

    key = stamp([Path(root) / "edition" / "toc.json",
                 translation.path_for(Path(root), ref_in(Path(path).stem)),
                 Path(root) / counterpart.CONFIG]
                ) + _entity_key(Path(root)) + _meanings_key(Path(root)) + _ruled(root, "editorial_note", "see_also", "reference_here")
    page = file_digest(Path(path))
    if page is None:
        # A missing file is never cached: the answer would outlive the build that makes
        # the page.
        return _cited(tei_html.render(Path(path), toc_titles(Path(root)), base, flags,
                                      _translations(Path(root), Path(path)), Path(root),
                                      _known(Path(root)), _counterparts(Path(root)),
                                      load(Path(root)), glosses(Path(root)),
                                      _notes(Path(root), Path(path)), entry_lines(Path(root))),
                      root, base)
    return _cited(_render(str(path), page, key, str(root), base, flags), root, base)


#: The editor's short notes under a block, and after a cell's or a heading's words.
_NOTES = re.compile(r'<div class="inotes">.*?</div>|<span class="inotes">.*?</span></span>', re.S)


_SEE = re.compile(r'(<span class="inote see[^>]*?) data-see="([^"]+)"></span>')


def _cited(doc: dict, root: Path, base: str) -> dict:
    """The page with each scan code in the editor's short notes put in words, a link to it
    (`citer`), and each line that leads elsewhere (`see_line`) written. Done after the cache:
    what another book's page is called is no part of its key."""
    def put(html: str) -> str:
        if "inote" not in html:
            return html
        html = _SEE.sub(lambda m: f"{m[1]}>{see_line(root, base, m[2])}</span>", html)
        return _NOTES.sub(lambda m: cite(m[0]), html)
    if not doc.get("ok"):
        return doc
    cite = citer(root, base)
    return {**doc, "html": put(doc["html"]),
            "notes": [{**n, "html": put(n["html"])} for n in doc.get("notes") or []]}


def see_line(root: Path, base: str, goes_to: str) -> str:
    """`* See <a>The Chukchee, Chapter XXI, section “Eskimo Wars”, p. 656 ↗</a>`, or "" for a
    place no book has now, which `ruling check` lists as an error."""
    from .. import chapters, see_also
    from ..state import load_toc
    try:
        at = see_also.place(root, goes_to)
    except ValueError:
        return ""
    own, names = at.book.resolve() == Path(root).resolve(), page_names_of(at.book)
    under = base if own else site_base(at.book)
    toc = load_toc(at.book)
    entry = next((e for e in toc if at.section and e.get("id") == at.section), {})
    if at.ref:
        page, url = names[at.ref].said, names[at.ref].url
    else:
        page = f"p. {entry['page_start']}" if entry.get("page_start") else ""
        url = heading_urls(at.book).get(at.section, "")
    folio = folio_by_ref(at.book).get(at.ref) if at.ref else None
    said = [*([] if own else [f"<em>{escape(work(at.book)['short'])}</em>"]),
            *map(escape, see_also.words(toc, chapters.level(at.book), at.section, folio)),
            *([escape(page)] if page else [])]
    text = ", ".join(said) + ("" if own else " ↗")
    far = "" if own else ' target="_blank"'
    return "* See " + (f'<a class="pageref"{far} href="{escape(under + url)}">{text}</a>'
                       if url else text)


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

    The number is the one the book prints, on chapter heads only; it is never composed.
    """
    return _toc_titles(str(root), stamp([Path(root) / "edition" / "toc.json"]))


@lru_cache(maxsize=MAXSIZE)
def _fragments(root: str, _key: bytes) -> dict[str, str]:
    return chapters.fragments(load_toc(Path(root)))[0]


def fragments(root: Path) -> dict[str, str]:
    """`{toc id: fragment}` — the id each heading carries, and every link to one
    goes through. The collisions are `apparatus runs`'s to report."""
    return _fragments(str(root), stamp([Path(root) / "edition" / "toc.json"]))


@lru_cache(maxsize=MAXSIZE)
def _fig_layout(ref: str, root: str, _key: bytes) -> dict:
    return figures.layout(ref, Path(root))


def fig_layout(ref: str, root: Path) -> dict:
    """One page's figures and where they sat in the measure.

    Keyed on the page's figure file, whose captions decide which boxes belong to which
    figure, and its zone file, which the column is read from, each in `gt/` and `llm/`.
    `stamp` folds a missing file in as absent.
    """
    root = Path(root)
    return _fig_layout(ref, str(root), stamp([
        root / store / f"{stem_for(ref, root)}.xml"
        for store in ("gt/fig", "llm/fig", "gt/zones", "llm/zones")
    ]))


@lru_cache(maxsize=MAXSIZE)
def _atlas(root: str, _key: bytes) -> dict:
    return ui.atlas_data(Path(root), load(Path(root)))


def atlas(root: Path) -> dict:
    """What the browser composes a map from. Keyed on the entities and on every
    file under `edition/geo/`, because an entity's extent is read off the
    bounds of whatever shapes it and its descendants name."""
    root = Path(root)
    return _atlas(str(root), _entity_key(root) + stamp(_geo_files(root)))


def _map_key(root: Path) -> bytes:
    """What the maps are drawn from, and not the entries' files: a card opens after every
    save, and most move nothing on a map."""
    return digest(json.dumps(atlas(root), sort_keys=True).encode()) + stamp(
        _geo_files(root) + list(_maps.CODE))


@lru_cache(maxsize=MAXSIZE)
def _map_svgs(root: str, key: bytes) -> dict[str, str]:
    r = Path(root)
    return _on_disk(r, "maps", "each entry's map", key,
                    lambda: _maps.compose(r, atlas(r)), of_text=False)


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
    """One GeoJSON shape. Keyed on the index and that one file: `geo.shape` resolves the
    identity through `index()` before reading."""
    root = Path(root)
    row = geo.index(root)["shapes"].get(ident) or {}
    files = [geo.geodir(root) / row["file"]] if row.get("file") else []
    return _shape(ident, str(root), stamp([_index_path(root), *files]))


def _index_path(root: Path) -> Path:
    return geo.geodir(root) / "index.json"
