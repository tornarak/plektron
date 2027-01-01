"""Page-runs: spans of scans the edition serves as one document, and the locator
that resolves a ref, a folio or a ToC id into a place inside one.

Six scans of List of Illustrations are one printed list, so the unit the reading view
serves is the **run**. `edition/runs.json` declares the apparatus runs, and
`chapters.derive` computes the chapters; nothing downstream may care which kind it got.
Every anchor is built by `anchor`, and every redirect route in `web/edition.py` goes
through `locate`, never resolving its own key.

**Nothing here interpolates.** A guessed redirect is indistinguishable from a witnessed
one at the URL, so a folio no witness records refuses and names its neighbours.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import authorities, figrefs, folios, look, targets
from .layout import page_files, ref_of, stem
from .paths import all_scans
from .refs import norm_ref, parse_ref
from .state import _tei_facts, load_toc

RUNS_JSON = "edition/runs.json"

#: The closed vocabulary of renderers, and what each kind's store looks like. A run
#: naming a kind that is not here is a gate failure, never a silent fall back to the bare
#: leaf.
#:
#: **`folio_of_leaf` has to be declared and cannot be guessed**: does an entry's `folio`
#: describe the leaf its `ref` names? An `authorities.json` entry was printed on `1-023`,
#: which is folio 3. An `loi.json` entry's `folio` is where the figure appears, while its
#: `ref` is the list's own leaf (`1-014`), so reading it as a folio witness would send
#: folios to the List of Illustrations.
KINDS = {
    "toc": {"entries": ("entries",), "folio_of_leaf": False},
    "loi": {"entries": ("figures", "plates"), "folio_of_leaf": False},
    "authorities": {"entries": ("authorities",), "folio_of_leaf": True},
    # Every sort is printed on the one leaf the key occupies, and is the only witness for
    # folio 10.
    "alphabet": {"entries": ("sorts",), "folio_of_leaf": True},
}

#: Anchor kinds. `leaf` is emitted for every ref in a run whether or not the store
#: holds an entry printed on it, because a redirect must always land somewhere.
ANCHOR_KINDS = ("leaf", "folio", "toc")

#: Folio witnesses, strongest first; the rank is the index. The redirect follows the
#: strongest, and `apparatus runs` reports a weaker one that contradicts it.
WITNESSES = ("tei", "apparatus", "leaf", "running-title")


def anchor(kind: str, key) -> str:
    """The fragment id for one anchor. `("leaf", "1-015") -> "leaf-1-015"`.

    One function because the template that emits the id and the locator that builds the
    URL pointing at it must agree exactly. A leaf's ref is normalised first.
    """
    if kind not in ANCHOR_KINDS:
        raise ValueError(f"{kind!r} is not an anchor kind: {ANCHOR_KINDS}")
    if kind == "leaf":
        key = norm_ref(key)
    return f"{kind}-{key}"


# ------------------------------------------------------------------- the runs


def load_runs(root: Path = Path(".")) -> list[dict]:
    """The declared runs, or none.

    A missing `edition/runs.json` is an empty list and not an error: a book may declare no
    runs. `apparatus runs` is where a malformed one is caught.
    """
    p = Path(root) / RUNS_JSON
    if not p.exists():
        return []
    doc = json.loads(p.read_text(encoding="utf-8"))
    return doc if isinstance(doc, list) else doc.get("runs", [])


def runs(root: Path = Path(".")) -> list[dict]:
    """Every run the edition can serve, declared and derived.

    The declared runs first, then the chapters `chapters.derive` computes from the
    milestones. Deriving reads every page the edition could render, so a caller that only
    wants a store-backed run asks `load_runs` instead.
    """
    from . import chapters
    return load_runs(root) + chapters.runs(root)


def run_for(ref: str, root: Path = Path("."),
            among: list[dict] | None = None) -> dict | None:
    """The run this scan is served in, if any.

    **A leaf several runs share is served by the first of them** (the editor, 2026-12-31).
    `runs` has the declared ones before the chapters, so a leaf the editor gave a page of its
    own is served there, and the chapters in the book's order.
    """
    return next(iter(runs_on(ref, root, among)), None)


def runs_on(ref: str, root: Path = Path("."),
            among: list[dict] | None = None) -> list[dict]:
    """Every run with this scan in it, first to last. `among` is a run list a caller already
    holds."""
    ref = norm_ref(ref)
    return [r for r in (runs(root) if among is None else among)
            if ref in [norm_ref(x) for x in r.get("refs") or []]]


def run_title(run: dict) -> str:
    """What a run is called to a reader: in English where the edition has it."""
    return run.get("title_en") or (
        "Contents" if run.get("kind") == "toc" else run.get("title") or "")


def store_for(run: dict, root: Path = Path(".")) -> dict:
    """A run's backing store, normalised to `{"source": …, "entries": [...]}`.

    `KINDS` says which keys each file keeps its entries under. Entries come out in the
    file's own order, `figures` before `plates` as the book prints them. A run with no
    source, or a missing file, has none.
    """
    src = run.get("source")
    if not src:
        return {"source": {}, "entries": []}
    p = Path(root) / src
    if not p.exists():
        return {"source": {}, "entries": []}
    doc = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(doc, list):          # `toc.json`'s bare-list shape
        return {"source": {}, "entries": list(doc)}
    entries: list[dict] = []
    for key in (KINDS.get(run.get("kind")) or {}).get("entries", ()):
        entries.extend(doc.get(key) or [])
    return {"source": doc.get("source") or {}, "entries": entries}


def _authorities(root: Path) -> list[dict]:
    """The works `Authorities Quoted` records, or none.

    **Through the run and not `authorities.load`**, which raises on a missing file: a page
    generated where no bibliography exists carries no citation links rather than failing
    to build.
    """
    run = next((r for r in load_runs(root) if r.get("kind") == "authorities"), {})
    return store_for(run, root)["entries"] if run else []


def bibliography(root: Path = Path(".")) -> list[dict]:
    """Every work the text's bibliography records, the ones its printed list leaves out
    among them. Empty where the text keeps none."""
    return _authorities(Path(root))


def sigla(root: Path = Path(".")) -> list[dict]:
    """The printed resolution table: `(name, volume, short title)` → work.

    What the List of Authorities Quoted *is*, and the table `citations.cited` resolves a
    footnote against. A siglum printed across several volumes is a row per volume.

    Not `authority_names`, which also holds the names cited without a printed siglum.
    """
    return authorities.sigla(_authorities(root))


def authority_names(root: Path = Path(".")) -> frozenset[str]:
    """The names Bogoras cites other people's work under.

    A cross-reference is only this book's if no authority stands in front of it. `tei
    generate`, which refuses to mark another author's plate, `tei validate`, which
    re-derives that refusal, and the resolver must all get the same answer, so all read
    it here. `web/stores.authority_names` caches it.
    """
    return frozenset(figrefs.authority_names(_authorities(root)))


def entries_for(ref: str, root: Path = Path(".")) -> list[dict]:
    """The apparatus entries recorded as printed on this scan.

    **No fallback.** A store that records no per-entry `ref` renders nothing, never the
    whole list on one of its leaves; `apparatus runs` reports it.
    """
    ref = norm_ref(ref)
    run = run_for(ref, root, among=load_runs(root))
    if run is None:
        return []
    return [e for e in store_for(run, root)["entries"]
            if e.get("ref") and norm_ref(e["ref"]) == ref]


# ------------------------------------------------------------- the folio index


def _as_folio(v) -> int | None:
    """A folio as an integer, or None. A roman one is None: the index is keyed by the
    arabic folio the ToC's `page_start` uses, and a roman leaf is reached by its ref."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    s = str(v).strip()
    return int(s) if s.isdigit() else None


def folio_index(root: Path = Path(".")) -> dict[folios.Key, list[dict]]:
    """`{folio: [{"ref", "witness"}, …]}`, strongest witness first. A folio is a whole number,
    or a roman numeral in small letters (`folios.key`), which two parts of a book's front
    matter may each have (`collides`).

    Re-derived on every call from four witnesses and never persisted, which is what makes
    the lower ranks admissible.

      1. `tei`            the generated `<pb n>`. `tei generate` takes it from
                          `context._running_title`, so it and witness 4 are one
                          witness, not two.
      2. `apparatus`      a store's own `ref`/`folio` pair, or its `printed_folios`,
                          read off the scan by a human while keying the store.
      3. `leaf`           the number recorded for a leaf that is not text (`folios.py`).
      4. `running-title`  `context._running_title` over `gt/ocr/`, which lifts the
                          folio out of the head line or the quire marks.

    Witness 4 costs one ALTO parse per keyed page, unless the text has been built; a server
    keeps the index (`web/stores.py`).
    """
    from .context import _running_title
    from .paths import all_refs
    from .text import book

    out: dict[folios.Key, list[dict]] = {}
    seen: set[tuple[folios.Key, str]] = set()

    def add(folio, ref, witness):
        f = folios.key(folio)
        if f is None:
            return
        ref = norm_ref(ref)
        if (f, ref) in seen:
            return
        seen.add((f, ref))
        out.setdefault(f, []).append({"ref": ref, "witness": witness})

    # The page's own `<pb n>`, read per file: this index must work on a clone without
    # `scans/`.
    for p in sorted(page_files(Path(root) / "tei", ".xml", root)):
        facts = _tei_facts(p)
        if facts is not None:
            add(facts.get("n"), ref_of(p.stem, root), "tei")

    for run in load_runs(root):
        if not run.get("source"):
            continue
        store = store_for(run, root)
        for ref, n in printed_folios(store["source"]).items():
            add(n, ref, "apparatus")
        if (KINDS.get(run.get("kind")) or {}).get("folio_of_leaf"):
            for e in store["entries"]:
                if e.get("ref"):
                    add(e.get("folio"), e["ref"], "apparatus")

    for ref, said in folios.recorded(root).items():
        add(said.n, ref, "leaf")

    refs = all_refs(root, "gt/ocr")
    lines = book(root).lines if refs else None
    for ref in refs:
        try:
            rt = _running_title(lines(ref), ref, Path(root))
        except Exception:
            # A page whose ALTO will not parse is `ocr check`'s finding, and has no
            # witness here.
            continue
        if rt:
            add(rt.get("folio"), ref, "running-title")

    for f in out:
        out[f].sort(key=lambda w: WITNESSES.index(w["witness"]))
    return out


# ---------------------------------------------------------------- the locator


def printed_folios(source: dict) -> dict[str, str]:
    """`{ref: the number its store has for it}`, for a list whose leaves are not text. Only
    where there is one a leaf, a leaf that prints none having ""."""
    refs, said = source.get("refs") or [], source.get("printed_folios") or []
    return {norm_ref(r): n for r, n in zip(refs, said, strict=True)
            if n} if len(refs) == len(said) else {}


def collides(folio: folios.Key, top: list[dict], root: Path, among: list[dict]) -> bool:
    """Do these leaves, of one rank, claim one number wrongly? A roman one may stand in each
    of two parts of the front matter: the 1900 *Materials* number the Contents and the
    Introduction apart."""
    if len(top) < 2 or isinstance(folio, int):
        return len(top) > 1
    return len({(run_for(w["ref"], root, among=among) or {}).get("id") for w in top}) < len(top)


def _page_url(ref: str) -> str:
    """**A path under the reading view's mount, not a URL**: where that is
    mounted is the web layer's to say, and the caller prefixes it."""
    return f"/page/{norm_ref(ref)}"


def run_url(run: dict) -> str:
    """Where a run is served, under the reading view's mount. A chapter carries
    its readable name (`chapters.slug`, set by `chapters.derive` and by nothing
    else), and a declared run is addressed by its id. **The one place a run's
    URL is built**, so a link and the route it points at cannot disagree."""
    if run.get("slug"):
        return f"/chapter/{run['slug']}"
    return f"/run/{run['id']}"


def _place(ref: str, root: Path, witness: str = "",
           among: list[dict] | None = None) -> dict:
    """Where a scan is served, and under what anchor: inside its run if it has
    one, else as its own page."""
    ref = norm_ref(ref)
    run = run_for(ref, root, among=among)
    if run is None:
        return {"url": _page_url(ref), "anchor": "", "ref": ref, "run": "",
                "witness": witness}
    return {"url": run_url(run), "anchor": anchor("leaf", ref),
            "ref": ref, "run": run["id"], "witness": witness}


def _toc(root: Path) -> dict[str, dict]:
    """The Contents' entries by id. Every heading of a page's contents panel asks."""
    return look.once(("toc", root), lambda: {e.get("id"): e for e in load_toc(root)})


def _heading(toc_id: str, entry: dict, root: Path, among: list[dict],
             heads: dict, frags: dict[str, str]) -> dict | None:
    """Where the milestone for this heading stands, or None if not exactly once.

    The anchor is the heading's own fragment (`chapters.fragments`), which
    `tei_html.el_milestone` emits. On a leaf several runs share, the run is the one this
    heading is in: no other shows it.
    """
    frag = frags.get(toc_id) or toc_id
    occ = heads.get(toc_id) or []
    if len(occ) != 1:
        return None
    ref = occ[0]["ref"]
    holding = runs_on(ref, root, among)
    by_id = _toc(root)
    # **The run this heading opens, first**, then the one sharing its chapter. Where every
    # text is a run of its own (the 1900 *Materials*), two runs on one leaf share a
    # chapter, and the chapter test alone would take the wrong one (1-395).
    own = (next((r for r in holding if r.get("toc_id") == toc_id), None)
           or next((r for r in holding
                    if (by_id.get(r.get("toc_id")) or {}).get("chapter")
                    == entry.get("chapter")), None))
    run = own or (holding[0] if holding else None)
    if run is None:
        return {"url": _page_url(ref), "anchor": frag, "ref": ref, "run": "",
                "witness": "tei"}
    return {"url": run_url(run), "anchor": frag, "ref": ref,
            "run": run["id"], "witness": "tei"}


def locate(root: Path = Path("."), *, ref: str | None = None,
           folio: folios.Key | None = None, toc_id: str | None = None,
           index: dict | None = None, span: int = 8,
           among: list[dict] | None = None, heads: dict | None = None,
           frags: dict[str, str] | None = None) -> dict:
    """Resolve one key to one place, or refuse and say what is nearby.

    Exactly one key. Every `url` is a path under the reading view's mount:

        {"url", "anchor", "ref", "run", "witness"}   resolved
        {"candidates": [ … ]}                        two same-rank witnesses
        {"nearest": [ … ]}                           nothing witnesses this key

    `index` is the folio index, `among` the runs, `heads` the milestone index
    (`chapters.milestones`) and `frags` the heading fragments (`chapters.fragments`),
    each built here unless the caller has it cached. `span` bounds, in folios, how far
    the `nearest` list reaches.
    """
    given = [k for k, v in (("ref", ref), ("folio", folio), ("toc_id", toc_id))
             if v is not None]
    if len(given) != 1:
        raise ValueError("locate takes exactly one of ref=, folio=, toc_id="
                         f" — got {given or 'none'}")
    root = Path(root)
    among = runs(root) if among is None else among

    if ref is not None:
        return _place(ref, root, among=among)

    if toc_id is not None:
        entry = _toc(root).get(toc_id)
        if entry is None:
            return {"nearest": [], "why": f"no ToC entry has id {toc_id!r}"}
        # **The milestone first**: it is the heading itself, not the top of its leaf. The
        # folio is the fallback for a heading no page has opened yet.
        from . import chapters
        if heads is None:
            heads = chapters.milestones(root)
        if frags is None:
            frags = chapters.fragments(load_toc(root))[0]
        placed = _heading(toc_id, entry, root, among, heads, frags)
        if placed is not None:
            return placed
        start = _as_folio(entry.get("page_start"))
        if start is None:
            return {"nearest": [],
                    "why": f"ToC entry {toc_id!r} records no page_start"}
        folio = start

    idx = folio_index(root) if index is None else index
    top = targets.at_folio(idx, folio)
    if not top:
        near = sorted(
            ({"folio": f, **_place(ws[0]["ref"], root, ws[0]["witness"], among)}
             for f, ws in idx.items() if isinstance(f, int) is isinstance(folio, int)
             and abs(folios.value(f) - folios.value(folio)) <= span),
            key=lambda r: (abs(folios.value(r["folio"]) - folios.value(folio)),
                           folios.value(r["folio"])))
        return {"nearest": near, "folio": folio}

    if len(top) > 1:
        return {"candidates": [_place(w["ref"], root, w["witness"], among)
                               for w in top],
                "folio": folio}
    place = _place(top[0]["ref"], root, top[0]["witness"], among)
    if place["run"]:
        place["anchor"] = anchor("folio", folio)
    return place


# -------------------------------------------------------------------- the gate


def check(root: Path = Path(".")) -> dict:
    """`apparatus runs`' report: one row per run, plus every gate failure.

    The per-leaf entry counts and the folio disagreements are measurement and never gate.
    What fails is a declaration that cannot be true: a run over a page the pipeline still
    owns, a span that contradicts its own store, a kind with no renderer.
    """
    from .zones import LEAF_KINDS, load_splits

    root = Path(root)
    # The declaration only: every rule in this loop is about a store a run
    # renders, and a chapter has none. Chapters are checked after it.
    declared = load_runs(root)
    errors: list[dict] = []
    warnings: list[dict] = []
    rows: list[dict] = []
    leaf_rows: list[dict] = []
    idx = folio_index(root)
    toc = load_toc(root)
    toc_ids = {e["id"] for e in toc if e.get("id")}
    for e in toc:
        for field in ("title_en", "remark_en"):
            if "'" in (e.get(field) or ""):
                errors.append({"run": "", "rule": "straight-apostrophe",
                               "detail": f"{e.get('id')} {field}: {e[field]}",
                               "why": "English on a page takes ’, as print does"})
    # Which run each Contents entry is, declared or derived. Two runs for one entry fail:
    # the listing could put its sections under only one of them.
    toc_claimed: dict[str, str] = {}

    try:
        scans = set(all_scans(root))
    except Exception:
        scans = set()          # a clone with no `scans/`; ref existence unchecked
    splits = load_splits(root)
    exempt = {r for r, s in splits.items() if s in LEAF_KINDS}
    # The leaves whose content this repository holds parsed. A run is a span of
    # these and of nothing else.
    apparatus_leaves = {r for r, s in splits.items() if s == "apparatus"}

    claimed: dict[str, str] = {}
    for run in declared:
        rid = run.get("id") or "?"
        refs = [norm_ref(r) for r in run.get("refs") or []]
        kind = run.get("kind")

        if not refs:
            errors.append({"run": rid, "rule": "empty-run",
                           "detail": "names no leaves, so it has no page to serve"})
        if kind not in KINDS:
            errors.append({"run": rid, "rule": "unknown-kind",
                           "detail": f"{kind!r} is not one of {sorted(KINDS)}"})
        # **`toc_id` is the editor saying which Contents entry this run is**, and the only
        # way a declared run is matched to one, never by its title. So the id must exist,
        # and must be claimed once.
        if tid := run.get("toc_id"):
            if tid not in toc_ids:
                errors.append({"run": rid, "rule": "unknown-toc-id",
                               "detail": f"{tid!r} is not an entry id in "
                                         "edition/toc.json"})
            elif tid in toc_claimed:
                errors.append({"run": rid, "rule": "duplicate-toc-id",
                               "detail": f"{tid!r} is also {toc_claimed[tid]}'s"})
            toc_claimed.setdefault(tid, rid)
        for r in refs:
            if scans and r not in scans:
                errors.append({"run": rid, "rule": "no-such-scan", "detail": r})
            # **`apparatus`, not merely exempt.** A run renders a store held parsed; a
            # plate in one would render as a list of entries it does not have.
            if r not in apparatus_leaves:
                errors.append({
                    "run": rid, "rule": "not-apparatus", "detail": r,
                    "why": f"a run's leaves must be ruled `apparatus`; {r} is "
                           + (f"ruled `{splits[r]}`" if r in splits
                              else "still the pipeline's")})
            if r in claimed and claimed[r] != rid:
                errors.append({"run": rid, "rule": "overlapping-runs",
                               "detail": f"{r} is also in {claimed[r]}"})
            claimed[r] = rid

        parts = {parse_ref(r)[0] for r in refs}
        idxs = sorted(parse_ref(r)[1] for r in refs)
        if len(parts) > 1 or (idxs and idxs != list(range(idxs[0], idxs[-1] + 1))):
            errors.append({"run": rid, "rule": "discontiguous",
                           "detail": " ".join(refs)})

        store = store_for(run, root)
        src_refs = [norm_ref(r) for r in (store["source"].get("refs") or [])]
        if src_refs and src_refs != refs:
            errors.append({
                "run": rid, "rule": "span-disagreement",
                "detail": f"runs.json {' '.join(refs)} vs "
                          f"{run.get('source')} source.refs {' '.join(src_refs)}"})

        entry_refs = {norm_ref(e["ref"]) for e in store["entries"] if e.get("ref")}
        if not entry_refs and store["entries"]:
            errors.append({
                "run": rid, "rule": "no-entry-provenance",
                "detail": f"{run.get('source')} records no per-entry `ref`, so "
                          "nothing can be attributed to a leaf"})
        # **The run demands full presence; the store may hold more.** Every leaf the run
        # names must be witnessed, or it renders as an empty apparatus page. Never gate
        # the converse: a work may be printed anywhere in the book (the bibliography in
        # the footnote on `3-146`/`3-147`) and keeps its `ref`; `entries_for` returns []
        # where no run covers the leaf.
        elif set(refs) - entry_refs:
            errors.append({
                "run": rid, "rule": "unwitnessed-leaf",
                "detail": "run names leaves the store records no entry for: "
                          + " ".join(sorted(set(refs) - entry_refs))})

        # How many plates `figures.by_plate` locates: a measurement, reported and not
        # gated.
        located = ""
        plates = [e for e in store["entries"] if e.get("kind") == "plate"]
        if plates:
            from .figures import by_plate
            located = f"{len(by_plate(plates, root))}/{len(plates)}"

        rows.append({"run": rid, "kind": kind, "title": run.get("title") or "",
                     "span": f"{refs[0]} — {refs[-1]}" if refs else "",
                     "leaves": len(refs), "entries": len(store["entries"]),
                     "plates_located": located})
        for r in refs:
            leaf_rows.append({
                "run": rid, "ref": r,
                "folio": folio_of(r, idx) or "",
                "entries": sum(1 for e in store["entries"]
                               if e.get("ref") and norm_ref(e["ref"]) == r)})

    if gone := folios.missing(idx):
        warnings.append({
            "run": "", "rule": "folio-missing",
            "detail": f"no leaf answers to {folios.spans(gone)}: a page not read yet, or a "
                      "leaf that is not text, whose number `leaf answer PP-NNN --folio` "
                      "records"})
    among = runs(root)
    for f, ws in sorted(idx.items(), key=lambda kv: folios.order(kv[0])):
        top = targets.at_folio(idx, f)
        if len({w["ref"] for w in top}) > 1 and not collides(f, top, root, among):
            continue
        if len(top) > 1:
            errors.append({
                "run": "", "rule": "folio-collision",
                "detail": f"folio {folios.shown(f)}: {', '.join(w['ref'] for w in top)} "
                          f"all claim it as {ws[0]['witness']}"})
        elif len({w["ref"] for w in ws}) > 1:
            warnings.append({
                "run": "", "rule": "folio-disagreement",
                "detail": f"folio {folios.shown(f)}: "
                          + ", ".join(f"{w['ref']} ({w['witness']})" for w in ws)})

    # **The other direction.** `apparatus` says this leaf's content is held parsed, and the
    # run names *which* store. Without one the leaf would quietly render as a bare scan.
    for r in sorted(apparatus_leaves - claimed.keys(), key=parse_ref):
        errors.append({
            "run": "", "rule": "apparatus-not-in-run", "detail": r,
            "why": "ruled `apparatus`, so its content is supposed to be held "
                   "parsed, but no run in edition/runs.json names it and nothing "
                   "says which store that would be"})

    # **The chapters, derived.** What can be wrong is that the text does not settle one, an
    # opener missing or found twice, which leaves that chapter and the one before it
    # served a leaf at a time. And a chapter may take neither a leaf nor an id a declared
    # run holds: one URL would answer for two documents.
    from . import chapters
    derived, problems = chapters.derive(root)
    for p in problems:
        errors.append({"run": p["chapter"], "rule": f"chapter-{p['rule']}",
                       "detail": p["detail"]})
    ids = {r.get("id") for r in declared}
    for run in derived:
        rid = run["id"]
        if rid in ids:
            errors.append({"run": rid, "rule": "duplicate-run-id",
                           "detail": f"a declared run is also called {rid!r}"})
        for r in run["refs"]:
            if r in claimed:
                errors.append({"run": rid, "rule": "overlapping-runs",
                               "detail": f"{r} is also in {claimed[r]}"})
        # A run in no list of the Contents names no entry, and two may.
        if run["toc_id"] and run["toc_id"] in toc_claimed:
            errors.append({"run": rid, "rule": "duplicate-toc-id",
                           "detail": f"{run['toc_id']!r} is also "
                                     f"{toc_claimed[run['toc_id']]}'s"})
        toc_claimed.setdefault(run["toc_id"], rid)
        rows.append({"run": rid, "kind": run["kind"], "title": run["title"],
                     "span": f"{run['refs'][0]} — {run['refs'][-1]}",
                     "leaves": len(run["refs"]), "entries": 0,
                     "plates_located": ""})

    # **Every heading one address.** Where two would share a fragment, `chapters.fragments`
    # leaves both on their toc id, which still works, and reports it here.
    for c in chapters.fragments(load_toc(root))[1]:
        errors.append({"run": c["toc_id"], "rule": "fragment-collision",
                       "detail": c["detail"]})

    # Every leaf kind counted. Measurement, never a gate.
    census = {k: sum(1 for s in splits.values() if s == k) for k in LEAF_KINDS}

    editor, leaf_errs = _check_leaves(root, exempt)
    for r in leaf_rows:
        r["editor"] = (editor.get(r["ref"]) or {}).get("file", "")
    return {"runs": rows, "leaves": leaf_rows,
            "editor_leaves": [{"ref": k, **v} for k, v in sorted(editor.items())],
            "leaf_kinds": [{"kind": k, "leaves": n} for k, n in census.items()],
            "errors": errors + leaf_errs, "warnings": warnings,
            "folios": len(idx)}


#: How far an editor's leaf may differ from its scan, as a share of the aspect ratio. More
#: is a crop or a stretch, which makes it a different leaf rather than a better one.
ASPECT_TOL = 0.005


def folio_of(ref: str, index: dict) -> folios.Key | None:
    """The folio this leaf is recorded at, by whatever names it. None where
    nothing does, which for the front matter is most leaves."""
    ref = norm_ref(ref)
    for folio, ws in index.items():
        if any(w["ref"] == ref for w in ws):
            return folio
    return None


def _check_leaves(root: Path, exempt: set[str]) -> tuple[dict, list]:
    """Every file in `edition/page-img/`, and what is wrong with it.

    The scale is only reported. What fails is a file that will never be used (named for no
    page, or for one that is not exempt, so `leaf_source` ignores it) or one that is not
    the same leaf.
    """
    from .edition_ui import LEAF_EXTS, PAGE_IMG, scan_for

    rows, errors = {}, []
    d = Path(root) / PAGE_IMG
    for p in sorted(d.glob(f"{stem(root)}-*")) if d.is_dir() else []:
        if p.suffix not in LEAF_EXTS:
            continue
        try:
            ref = ref_of(p.stem, root)
        except ValueError:
            errors.append({
                "run": "", "rule": "leaf-not-a-page", "detail": p.name,
                "why": "`leaf_source` looks a leaf up by its page's own name, so "
                       "this file is never served"})
            continue
        row = {"file": p.name, "scale": "", "aspect": ""}
        if ref not in exempt:
            errors.append({
                "run": "", "rule": "leaf-not-exempt", "detail": p.name,
                "why": "`leaf_source` serves an editor's leaf only for a page a "
                       "human ruled out of the transcription tracks, so this "
                       "file is ignored rather than quietly honoured. Any leaf "
                       "kind qualifies — what licenses a hand-worked leaf is "
                       "that the page left the tracks, not which sort it is"})
        row.update(_leaf_shape(p, scan_for(ref, Path(root))))
        if row["aspect"] and abs(float(row["aspect"]) - 1.0) > ASPECT_TOL:
            errors.append({
                "run": "", "rule": "leaf-reshaped", "detail": p.name,
                "why": f"aspect {row['aspect']} against the scan's — a crop or a "
                       "stretch is a different leaf, not an enhancement"})
        rows[ref] = row
    return rows, errors


def _leaf_shape(leaf: Path, scan: Path) -> dict:
    """`scale` and `aspect` against the scan, where both are rasters on disk.

    A vector leaf has no pixel size and says `vector`. `""` means unmeasured, never
    measured-and-fine.
    """
    if leaf.suffix == ".svg":
        return {"scale": "vector", "aspect": ""}
    try:
        from PIL import Image

        with Image.open(leaf) as a, Image.open(scan) as b:
            return {"scale": f"{a.size[0] / b.size[0]:.3f}",
                    "aspect": f"{(a.size[0] / a.size[1]) / (b.size[0] / b.size[1]):.4f}"}
    except Exception:
        return {"scale": "", "aspect": ""}
