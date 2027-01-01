"""Does each cache key name every store that can change the answer? The stamp itself
is `test_web_cache.py`'s.

Each test takes the files a function's docstring in `web/stores.py` names and changes
every one in turn; the answer must move each time. The memoised inner call is replaced
by a probe whose value is a digest of those files, so only the key can hide a change.
Where that cannot be done the real reader is used, and the test says so.

`in_reading_order`, `run_for` and `loi_run` have no key of their own.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from harness.web import stores
from harness.web.cache import stamp

TEI_NS = "http://www.tei-c.org/ns/1.0"


# ----------------------------------------------------------------- the harness


def write(p: Path, text: str) -> Path:
    """Write, holding the mtime where the file already had one, so a key resting on a
    timestamp cannot pass by luck."""
    p.parent.mkdir(parents=True, exist_ok=True)
    before = p.stat().st_mtime_ns if p.exists() else None
    p.write_text(text, encoding="utf-8")
    if before is not None:
        os.utime(p, ns=(before, before))
    return p


class Probe:
    """A stand-in reader that answers with a digest of `files()`: a callable, because
    many keys are globs and an added file must reach the answer too."""

    def __init__(self, files, wrap=lambda d: {"probe": d}) -> None:
        self.files = files
        self.wrap = wrap
        self.calls = 0

    def __call__(self, *a, **k):
        self.calls += 1
        return self.wrap(stamp(self.files()).hex())


def pins(read, *mutations) -> None:
    """Each named mutation must reach `read()`."""
    seen = read()
    for name, mutate in mutations:
        mutate()
        now = read()
        assert now != seen, f"{name} is not in the key"
        seen = now


def tei(root: Path, ref: str, body: str, store: str = "tei") -> Path:
    p = Path(root, *store.split("/")) / f"chukchi-{ref}.xml"
    return write(p, f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc><titleStmt>'
                    f"<title>t</title></titleStmt><publicationStmt><p>p</p>"
                    f"</publicationStmt><sourceDesc><p>s</p></sourceDesc>"
                    f"</fileDesc></teiHeader><text><body>{body}</body></text>"
                    "</TEI>")


def runs_json(root: Path, runs: list[dict]) -> Path:
    return write(root / "edition" / "runs.json", json.dumps(runs))


# ------------------------------------------------------------- the encyclopedia


def test_load_is_keyed_on_every_entity_file(tmp_path, monkeypatch):
    files = lambda: sorted((tmp_path / "edition" / "entities").glob("*/*.md"))  # noqa: E731
    probe = Probe(files)
    monkeypatch.setattr("harness.entities.load", probe)
    write(tmp_path / "edition" / "entities" / "place" / "markova.md", "# Markova\n")

    pins(lambda: stores.load(tmp_path),
         ("an edit to an entity",
          lambda: write(tmp_path / "edition" / "entities" / "place" / "markova.md", "# M\n")),
         ("a new entity",
          lambda: write(tmp_path / "edition" / "entities" / "person" / "bogoras.md", "# B\n")),
         ("a new class directory",
          lambda: write(tmp_path / "edition" / "entities" / "event" / "fair.md", "# F\n")),
         ("a deleted entity",
          lambda: (tmp_path / "edition" / "entities" / "person" / "bogoras.md").unlink()))
    assert probe.calls == 5


def test_check_is_keyed_on_the_same_store_as_load(tmp_path, monkeypatch):
    """`_guarded` writes the store and re-checks it inside one request."""
    files = lambda: sorted((tmp_path / "edition" / "entities").glob("*/*.md"))  # noqa: E731
    monkeypatch.setattr("harness.entities.check", Probe(files))
    write(tmp_path / "edition" / "entities" / "place" / "markova.md", "# Markova\n")

    pins(lambda: stores.check(tmp_path),
         ("an edit to an entity",
          lambda: write(tmp_path / "edition" / "entities" / "place" / "markova.md", "# M\n")),
         ("a new entity",
          lambda: write(tmp_path / "edition" / "entities" / "place" / "anadyr.md", "# A\n")))


def test_check_notices_the_geo_census(tmp_path, monkeypatch):
    """An `area:` resolves against `edition/geo/index.json`."""
    census = tmp_path / "edition" / "geo" / "index.json"
    monkeypatch.setattr("harness.entities.check", Probe(lambda: [census]))
    write(census, "{}")

    pins(lambda: stores.check(tmp_path),
         ("edition/geo/index.json", lambda: write(census, '{"shapes": {}}')))


# ------------------------------------------------------------------ page lists


def test_readable_is_keyed_on_the_tei_store(tmp_path, monkeypatch):
    files = lambda: sorted((tmp_path / "tei").glob("chukchi-*.xml"))  # noqa: E731
    monkeypatch.setattr("harness.tei_html.readable", Probe(files, lambda d: [d]))
    tei(tmp_path, "1-021", "<p>one</p>")

    pins(lambda: stores.readable(tmp_path),
         ("an edit to a page",
          lambda: tei(tmp_path, "1-021", "<p>two</p>")),
         ("a newly generated page",
          lambda: tei(tmp_path, "1-022", "<p>three</p>")))




# --------------------------------------------------------------- leaf rulings


def test_exempt_is_keyed_on_every_leaf_kind_not_a_subset(tmp_path, monkeypatch):
    from harness.zones import LEAF_KINDS, zone_dir

    lists = [zone_dir(tmp_path) / f"_{k}.lst" for k in LEAF_KINDS]
    monkeypatch.setattr("harness.tei_html.exempt",
                        Probe(lambda: lists, lambda d: [d]))

    pins(lambda: stores.exempt(tmp_path),
         *[(f"a ruling written to _{k}.lst",
            (lambda p=p, k=k: write(p, f"chukchi-1-0{len(k):02}\n")))
           for k, p in zip(LEAF_KINDS, lists, strict=True)])


def test_leaf_kinds_shares_the_split_key(tmp_path, monkeypatch):
    from harness.zones import LEAF_KINDS, zone_dir

    lists = [zone_dir(tmp_path) / f"_{k}.lst" for k in LEAF_KINDS]
    monkeypatch.setattr("harness.zones.load_splits",
                        Probe(lambda: lists, lambda d: {d: "plate"}))

    pins(lambda: stores.leaf_kinds(tmp_path),
         *[(f"a ruling written to _{k}.lst", (lambda p=p: write(p, "chukchi-1-030\n")))
           for k, p in zip(LEAF_KINDS, lists, strict=True)])


# ----------------------------------------------------------------- the runs


def test_runs_is_keyed_on_the_declaration_and_on_what_it_declares(
        tmp_path, monkeypatch):
    """A run names its own source file, so the key follows the declaration."""
    runs_json(tmp_path, [{"id": "loi", "kind": "loi", "source": "edition/loi.json",
                          "refs": ["1-014"]}])
    write(tmp_path / "edition" / "loi.json", json.dumps({"figures": [], "plates": []}))

    def files():
        out = [tmp_path / "edition" / "runs.json"]
        for r in json.loads((tmp_path / "edition" / "runs.json").read_text()):
            if r.get("source"):
                out.append(tmp_path / r["source"])
        return out

    monkeypatch.setattr("harness.apparatus.runs", Probe(files, lambda d: [{"id": d}]))

    pins(lambda: stores.runs(tmp_path),
         ("an edit to the store a run names",
          lambda: write(tmp_path / "edition" / "loi.json",
                        json.dumps({"figures": [{"n": "1"}], "plates": []}))),
         ("an edit to runs.json",
          lambda: runs_json(tmp_path, [{"id": "loi", "kind": "loi",
                                        "source": "edition/loi.json",
                                        "refs": ["1-014", "1-015"]}])),
         ("a run re-pointed at another store",
          lambda: (write(tmp_path / "edition" / "toc.json", json.dumps([])),
                   runs_json(tmp_path, [{"id": "loi", "kind": "loi",
                                         "source": "edition/toc.json",
                                         "refs": ["1-014", "1-015"]}]))))


def test_run_store_is_keyed_on_the_file_it_names_and_no_other(
        tmp_path, monkeypatch):
    """A wider key would re-parse every run whenever any of them changed."""
    run = {"id": "loi", "kind": "loi", "source": "edition/loi.json", "refs": ["1-014"]}
    runs_json(tmp_path, [run])
    loi = write(tmp_path / "edition" / "loi.json",
                json.dumps({"figures": [], "plates": []}))
    other = write(tmp_path / "edition" / "authorities.json", json.dumps([]))
    monkeypatch.setattr("harness.apparatus.store_for", Probe(lambda: [loi]))

    pins(lambda: stores.run_store(tmp_path, run),
         ("an edit to the store the run names",
          lambda: write(loi, json.dumps({"figures": [{"n": "1"}], "plates": []}))))

    before = stores.run_store(tmp_path, run)
    write(other, json.dumps([{"name": "Nordenskiold"}]))
    assert stores.run_store(tmp_path, run) == before, "the key is not narrow"


def test_authority_names_is_keyed_on_the_authorities_store(tmp_path, monkeypatch):
    src = "edition/authorities.json"
    runs_json(tmp_path, [{"id": "auth", "kind": "authorities", "source": src,
                          "refs": ["1-012"]}])
    p = write(tmp_path / src, json.dumps({"authorities": []}))
    monkeypatch.setattr("harness.apparatus.authority_names",
                        Probe(lambda: [p], lambda d: frozenset({d})))

    pins(lambda: stores.authority_names(tmp_path),
         ("a work added to Authorities Quoted",
          lambda: write(p, json.dumps({"authorities": [{"name": "Nordenskiold"}]}))))


# ------------------------------------------------------------- the join stores


def test_folio_index_is_keyed_on_all_three_witnesses(tmp_path, monkeypatch):
    """The TEI, the keyed ALTO, and the apparatus runs."""
    runs_json(tmp_path, [{"id": "loi", "kind": "loi", "source": "edition/loi.json",
                          "refs": ["1-014"]}])
    write(tmp_path / "edition" / "loi.json", json.dumps({"figures": [], "plates": []}))

    def files():
        return (sorted((tmp_path / "tei").glob("chukchi-*.xml"))
                + sorted((tmp_path / "gt" / "ocr").glob("chukchi-*.xml"))
                + [tmp_path / "edition" / "runs.json", tmp_path / "edition" / "loi.json"])

    monkeypatch.setattr("harness.apparatus.folio_index", Probe(files))

    pins(lambda: stores.folio_index(tmp_path),
         ("a newly collated page", lambda: tei(tmp_path, "1-021", "<pb n='1'/>")),
         ("a newly keyed ALTO page",
          lambda: write(tmp_path / "gt" / "ocr" / "chukchi-1-021.xml", "<alto/>")),
         ("an edit to the apparatus store a run names",
          lambda: write(tmp_path / "edition" / "loi.json",
                        json.dumps({"figures": [{"folio": 17}], "plates": []}))),
         ("an edit to runs.json",
          lambda: runs_json(tmp_path, [{"id": "loi", "kind": "loi",
                                        "source": "edition/loi.json",
                                        "refs": ["1-014", "1-015"]}])))


def test_alphabet_chart_is_keyed_on_the_store_and_on_the_keyed_corpus(
        tmp_path, monkeypatch):
    """The chart's attestation counts come from `gt/ocr/`."""
    from harness.alphabet import STORE

    def files():
        return ([tmp_path / STORE]
                + sorted((tmp_path / "gt" / "ocr").glob("chukchi-*.xml")))

    monkeypatch.setattr("harness.alphabet.chart", Probe(files))
    write(tmp_path / STORE, json.dumps({"sorts": []}))

    pins(lambda: stores.alphabet_chart(tmp_path),
         ("an edit to the alphabet store",
          lambda: write(tmp_path / STORE, json.dumps({"sorts": [{"id": "e"}]}))),
         ("a newly keyed ALTO page",
          lambda: write(tmp_path / "gt" / "ocr" / "chukchi-1-021.xml", "<alto/>")))


def test_by_plate_is_keyed_on_both_sides_of_the_join(tmp_path, monkeypatch):
    """The plate number is the List of Illustrations'; its leaf is `gt/fig/`'s."""
    run = {"id": "loi", "kind": "loi", "source": "edition/loi.json", "refs": ["1-014"]}
    runs_json(tmp_path, [run])
    loi = write(tmp_path / "edition" / "loi.json",
                json.dumps({"figures": [], "plates": [{"n": "I"}]}))

    def files():
        return [loi] + sorted((tmp_path / "gt" / "fig").glob("chukchi-*.xml"))

    monkeypatch.setattr("harness.figures.by_plate", Probe(files))

    pins(lambda: stores.by_plate(tmp_path, run),
         ("an edit to the List of Illustrations",
          lambda: write(loi, json.dumps({"figures": [],
                                         "plates": [{"n": "II"}]}))),
         ("a newly boxed figure leaf",
          lambda: write(tmp_path / "gt" / "fig" / "chukchi-1-030.xml", "<alto/>")))


def test_by_number_is_keyed_on_the_figure_store(tmp_path, monkeypatch):
    files = lambda: sorted(  # noqa: E731
        (tmp_path / "gt" / "fig").glob("chukchi-*.xml"))
    monkeypatch.setattr("harness.figures.by_number", Probe(files))
    write(tmp_path / "gt" / "fig" / "chukchi-1-030.xml", "<alto/>")

    pins(lambda: stores.by_number(tmp_path),
         ("a re-boxed figure",
          lambda: write(tmp_path / "gt" / "fig" / "chukchi-1-030.xml", "<alto />")),
         ("a newly boxed leaf",
          lambda: write(tmp_path / "gt" / "fig" / "chukchi-1-031.xml", "<alto/>")))


def test_figure_boxes_is_keyed_on_that_leafs_own_file(tmp_path, monkeypatch):
    """A key over the whole store would evict the book on every edit."""
    mine = tmp_path / "gt" / "fig" / "chukchi-1-030.xml"
    write(mine, "<alto/>")
    monkeypatch.setattr("harness.figures.figure_boxes",
                        Probe(lambda: [mine], lambda d: [d]))

    pins(lambda: stores.figure_boxes("1-030", tmp_path),
         ("a re-boxed leaf", lambda: write(mine, "<alto />")))

    before = stores.figure_boxes("1-030", tmp_path)
    write(tmp_path / "gt" / "fig" / "chukchi-1-031.xml", "<alto/>")
    assert stores.figure_boxes("1-030", tmp_path) == before, "the key is not narrow"


def test_fig_layout_is_keyed_on_both_files(tmp_path, monkeypatch):
    """Geometry and zones. The captions, which decide which boxes belong to which
    figure, are in the first: a caption sits on its FigDesc block."""
    files = [tmp_path / "gt" / "fig" / "chukchi-1-030.xml",
             tmp_path / "gt" / "zones" / "chukchi-1-030.xml"]
    monkeypatch.setattr("harness.figures.layout", Probe(lambda: files))

    pins(lambda: stores.fig_layout("1-030", tmp_path),
         ("gt/fig/", lambda: write(files[0], "<alto/>")),
         ("gt/zones/", lambda: write(files[1], "<alto/>")),
         ("an edited caption, which is an edit to gt/fig/",
          lambda: write(files[0], "<alto><!-- Fig. 87 --></alto>")))


def test_fig_layout_reads_a_page_with_no_figures_as_an_empty(tmp_path, monkeypatch):
    """`stamp` takes a missing file as absent, and its arrival still moves the
    answer."""
    files = [tmp_path / "gt" / "fig" / "chukchi-1-030.xml",
             tmp_path / "gt" / "zones" / "chukchi-1-030.xml"]
    monkeypatch.setattr("harness.figures.layout", Probe(lambda: files))

    pins(lambda: stores.fig_layout("1-030", tmp_path),
         ("a figure boxed for the first time", lambda: write(files[0], "<alto/>")))


# ----------------------------------------------------------------- the geo store


def _geo(root: Path, shapes: list[dict]) -> Path:
    return write(root / "edition" / "geo" / "index.json",
                 json.dumps({"window": [], "shapes": shapes}))


def test_shape_is_keyed_on_the_index_and_on_the_file(tmp_path, monkeypatch):
    """`geo.shape` finds the file through `index()`."""
    _geo(tmp_path, [{"id": "anadyr", "file": "anadyr.json"}])
    f = write(tmp_path / "edition" / "geo" / "anadyr.json",
              json.dumps({"features": []}))
    monkeypatch.setattr("harness.geo.shape",
                        Probe(lambda: [tmp_path / "edition" / "geo" / "index.json", f]))

    pins(lambda: stores.shape("anadyr", tmp_path),
         ("a rebuilt shape file",
          lambda: write(f, json.dumps({"features": [{"type": "Feature"}]}))),
         ("an edit to the index",
          lambda: _geo(tmp_path, [{"id": "anadyr", "file": "anadyr.json",
                                   "name": "Anadyr"}])))


def test_a_rebuilt_shape_file_reaches_the_map(tmp_path):
    """The real reader, which has a cache of its own on the index but not the file."""
    _geo(tmp_path, [{"id": "anadyr", "file": "anadyr.json"}])
    f = tmp_path / "edition" / "geo" / "anadyr.json"
    write(f, json.dumps({"features": [{"id": 1}]}))
    assert stores.shape("anadyr", tmp_path)["features"] == [{"id": 1}]
    write(f, json.dumps({"features": [{"id": 2}]}))
    assert stores.shape("anadyr", tmp_path)["features"] == [{"id": 2}]


@pytest.mark.xfail(strict=True, reason="geo.index still keys on st_mtime")
def test_an_index_repointed_at_another_file_reaches_the_map(tmp_path):
    """`stores.shape`'s key is complete and the answer still stale: `geo.shape`
    resolves the row through `geo.index`, memoised on `st_mtime`, and a rewrite can
    leave that unchanged (`write` pins it here). The fix belongs in `geo.index`."""
    _geo(tmp_path, [{"id": "anadyr", "file": "one.json"}])
    g = tmp_path / "edition" / "geo"
    write(g / "one.json", json.dumps({"features": [{"id": 1}]}))
    write(g / "two.json", json.dumps({"features": [{"id": 2}]}))
    assert stores.shape("anadyr", tmp_path)["features"] == [{"id": 1}]

    _geo(tmp_path, [{"id": "anadyr", "file": "two.json"}])
    assert stores.shape("anadyr", tmp_path)["features"] == [{"id": 2}]


def test_shape_survives_an_identity_the_index_does_not_hold(tmp_path, monkeypatch):
    """A missing id is an ordinary answer, not a KeyError."""
    _geo(tmp_path, [])
    monkeypatch.setattr("harness.geo.shape",
                        Probe(lambda: [tmp_path / "edition" / "geo" / "index.json"]))
    assert stores.shape("nowhere", tmp_path)["probe"]


# -------------------------------------------------------------------- the sweeps


def test_occurrences_is_keyed_on_the_pages_and_on_the_alias_table(
        tmp_path, monkeypatch):
    """A name added to an entity makes pages match with no page changed."""
    def pages():
        return sorted((tmp_path / "tei").glob("chukchi-*.xml"))

    def files():
        return pages() + sorted((tmp_path / "edition" / "entities").glob("*/*.md"))

    from test_entities import entry

    monkeypatch.setattr("harness.entities.occurrences", Probe(files))
    # Real records: `_occurrences` still calls the real `entities.load`.
    markova = entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    tei(tmp_path, "1-021", "<p>Markova</p>")

    pins(lambda: stores.occurrences(tmp_path),
         ("a newly generated page", lambda: tei(tmp_path, "1-022", "<p>x</p>")),
         ("an alias added to an entity",
          lambda: entry(tmp_path, "place:markova",
                        aliases=[("Markova", True), ("Markovo", True)])),
         ("a new entity", lambda: entry(tmp_path, "place:anadyr")))
    assert markova.exists()


def test_attestations_is_keyed_on_the_collated_store(tmp_path):
    """The real reader: `_attestations` has no inner call to replace."""
    import unicodedata

    form = unicodedata.normalize("NFD", "mêˊmêl")
    tei(tmp_path, "1-021", f'<p><foreign xml:lang="ckt">{form}</foreign></p>')
    assert stores.attestations(tmp_path)[form] == [("1-021", "ckt")]

    tei(tmp_path, "1-022", f'<p><foreign xml:lang="ckt">{form}</foreign></p>')
    assert stores.attestations(tmp_path)[form] == [("1-021", "ckt"),
                                                   ("1-022", "ckt")]

    tei(tmp_path, "1-022", '<p><foreign xml:lang="ckt">other</foreign></p>')
    assert stores.attestations(tmp_path)[form] == [("1-021", "ckt")]


def test_phrases_are_keyed_on_the_pages_and_the_dictionary(tmp_path):
    from harness.tests.test_generate import ruled

    tei(tmp_path, "1-021", "<p><phr>a b</phr> <sic><phr>a d</phr></sic> <phr>a c</phr></p>")
    assert stores.phrases(tmp_path) == {}
    ruled(tmp_path, "dictionary", "a b | | one |", "a d | | two |")
    assert stores.phrases(tmp_path) == {"a b": ["1-021"]}
    tei(tmp_path, "1-022", "<p><phr>a\nb</phr> <phr>a b</phr></p>")
    assert stores.phrases(tmp_path) == {"a b": ["1-021", "1-022"]}


def test_a_phrase_of_a_caption_has_a_card(tmp_path):
    from harness.tests.test_generate import ruled

    f = '<foreign xml:lang="ckt">{}</foreign>'.format
    ruled(tmp_path, "dictionary", "a b | | one |")
    tei(tmp_path, "1-021", f"<figure><figDesc>{f('a')} {f('b')} {f('c')}</figDesc></figure>")
    tei(tmp_path, "1-022", f"<figure><figDesc>{f('a')}, {f('b')}</figDesc></figure>")
    assert stores.phrases(tmp_path) == {"a b": ["1-021"]}


# ------------------------------------------------------------------ the renderer


def test_render_is_keyed_on_the_page_and_on_the_toc(tmp_path, monkeypatch):
    """A `<milestone>` carries an id and no words; its heading is the ToC's."""
    toc = write(tmp_path / "edition" / "toc.json",
                json.dumps([{"id": "chVII", "title": "Reindeer Breeding"}]))
    p = tei(tmp_path, "1-021", '<milestone unit="section" n="chVII"/>')
    monkeypatch.setattr("harness.tei_html.render", Probe(lambda: [p, toc]))

    pins(lambda: stores.render(p, tmp_path),
         ("an edit to the page", lambda: tei(tmp_path, "1-021",
                                             '<milestone unit="section" n="chVI"/>')),
         ("a corrected heading in edition/toc.json",
          lambda: write(toc, json.dumps([{"id": "chVII",
                                          "title": "Reindeer-Breeding"}]))))


def test_a_missing_page_is_not_cached(tmp_path, monkeypatch):
    """A cached absence would outlive the `tei generate` that fixes it."""
    write(tmp_path / "edition" / "toc.json", json.dumps([]))
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    probe = Probe(lambda: [p])
    monkeypatch.setattr("harness.tei_html.render", probe)

    stores.render(p, tmp_path)
    stores.render(p, tmp_path)
    assert probe.calls == 2, "the absence was cached"


def test_toc_titles_is_keyed_on_the_toc(tmp_path, monkeypatch):
    toc = write(tmp_path / "edition" / "toc.json", json.dumps([{"id": "chVII"}]))
    monkeypatch.setattr(stores, "load_toc",
                        Probe(lambda: [toc],
                              lambda d: [{"id": d, "number": "", "title": ""}]))

    pins(lambda: stores.toc_titles(tmp_path),
         ("an edit to edition/toc.json",
          lambda: write(toc, json.dumps([{"id": "chVII", "number": "VII"}]))))


# --------------------------------------------------------------- the native index


def test_native_is_keyed_on_the_keyed_corpus(tmp_path, monkeypatch):
    files = lambda: sorted(  # noqa: E731
        (tmp_path / "gt" / "ocr").glob("chukchi-*.xml"))
    monkeypatch.setattr("harness.lookup.index", Probe(files))
    write(tmp_path / "gt" / "ocr" / "chukchi-1-021.xml", "<alto/>")

    pins(lambda: stores.native(tmp_path),
         ("a corrected ALTO page",
          lambda: write(tmp_path / "gt" / "ocr" / "chukchi-1-021.xml", "<alto />")),
         ("a newly keyed page",
          lambda: write(tmp_path / "gt" / "ocr" / "chukchi-1-022.xml", "<alto/>")))


def test_the_native_memo_is_the_no_exclude_index_only(tmp_path, monkeypatch):
    """The key holds no `exclude`. A leave-one-out routed through it would get the
    whole index, and a page would be corroborated by its own reading. If
    `stores.native` gains the parameter, the key must too."""
    import inspect

    seen = []

    def spy(root, exclude=None):
        seen.append(exclude)
        return {"buckets": {}, "by_key": {}, "unkeyable": {}}

    monkeypatch.setattr("harness.lookup.index", spy)
    write(tmp_path / "gt" / "ocr" / "chukchi-1-021.xml", "<alto/>")
    stores.native(tmp_path)

    assert seen == [None], "stores.native passed an exclude the key does not hold"
    assert "exclude" not in inspect.signature(stores.native).parameters


def test_native_notices_the_fold_table(tmp_path, monkeypatch):
    """`lookup.index` folds on the contrasts in `config/marks.json`."""
    from harness.marks import CONFIG

    def files():
        return ([tmp_path / CONFIG]
                + sorted((tmp_path / "gt" / "ocr").glob("chukchi-*.xml")))

    monkeypatch.setattr("harness.lookup.index", Probe(files))
    write(tmp_path / "gt" / "ocr" / "chukchi-1-021.xml", "<alto/>")
    write(tmp_path / CONFIG, json.dumps({"contrasts": []}))

    pins(lambda: stores.native(tmp_path),
         ("config/marks.json",
          lambda: write(tmp_path / CONFIG,
                        json.dumps({"contrasts": ["˙"]}))))


def test_the_indexes_the_first_page_asks_outlive_the_process(tmp_path, monkeypatch):
    """Each is gathered from the whole book, and a server just started waited for them all.
    What is on disk is as good as the files it was gathered from, like what is in memory."""
    from harness import kept
    write(tmp_path / "project.json", json.dumps({"stem": "chukchi", "parts": []}))
    (tmp_path / "mz").mkdir()
    folios, plates, numbers = [], [], []
    monkeypatch.setattr("harness.apparatus.folio_index", lambda root: folios.append(1) or {
        28: [{"ref": "1-044", "witness": "tei"}], "vi": [{"ref": "1-006", "witness": "tei"}]})
    monkeypatch.setattr("harness.figures.by_plate", lambda rows, root: plates.append(1) or {
        "IX": {"ref": "1-203", "keys": ["001"]}})
    monkeypatch.setattr("harness.figures.by_number", lambda root: numbers.append(1) or {
        "87": [{"ref": "1-207", "key": "001", "keys": ["001"]}]})
    made = [folios, plates, numbers]

    def asked():
        for f in (stores._folio_index, stores._by_plate, stores._by_number):
            f.cache_clear()
        kept._HERE.clear()                              # as a process just started
        return (stores.folio_index(tmp_path), stores.by_plate(tmp_path, {}),
                stores.by_number(tmp_path))
    first = asked()
    assert list(first[0]) == [28, "vi"]
    assert asked() == first and made == [[1], [1], [1]]
    write(tmp_path / "gt" / "fig" / "chukchi-1-207.xml", "<alto/>")
    write(tmp_path / "gt" / "ocr" / "chukchi-1-044.xml", "<alto/>")
    assert asked() == first and made == [[1, 1], [1, 1], [1, 1]]


def test_mentions_are_looked_for_again_when_a_spelling_changes_and_not_a_description(
        tmp_path, monkeypatch):
    """An entry's card opens after each save, and every page was read again for it."""
    from harness import entities as E
    from harness import kept
    from harness.tests.test_entities import entry
    tei(tmp_path, "1-021", "<p>They reached Markova and Anadyrsk.</p>")
    entry(tmp_path, "place:markova", canonical="Markova", aliases=[("Markova", True)])
    swept, real = [], E.occurrences
    monkeypatch.setattr(E, "occurrences", lambda *a, **k: swept.append(1) or real(*a, **k))

    def found():
        return [r["match"] for r in stores.occurrences(tmp_path)["place:markova"]["unlinked"]]
    assert found() == ["Markova"]
    entry(tmp_path, "place:markova", canonical="Markova", aliases=[("Markova", True)],
          gloss="A village.")
    assert found() == ["Markova"] and len(swept) == 1
    # A process just started has them from the disk, and only while the pages are the same.
    (tmp_path / "mz").mkdir()
    for n, text in ((2, "Markova and Anadyrsk"), (2, "Markova and Anadyrsk"), (3, "Anadyrsk by Markova")):
        tei(tmp_path, "1-021", f"<p>They reached {text}.</p>")
        stores._occurrences.cache_clear()
        kept._HERE.clear()
        assert found() == ["Markova"] and len(swept) == n
    entry(tmp_path, "place:markova", canonical="Markova", aliases=[("Anadyrsk", True)])
    assert found() == ["Anadyrsk"]
    entry(tmp_path, "place:other", canonical="Other")
    assert "place:other" in stores.occurrences(tmp_path)


def test_the_maps_are_drawn_again_only_when_something_on_one_has_moved(tmp_path, monkeypatch):
    """A card asks whether its entry has a map, and all 189 were drawn to say so: at each
    start, and after each save."""
    from harness import kept
    from harness.tests.test_entities import entry
    _geo(tmp_path, [])
    (tmp_path / "mz").mkdir()
    drawn = []
    monkeypatch.setattr(stores._maps, "compose",
                        lambda root, atlas: drawn.append(1) or {"place:markova": "<svg/>"})

    def asked(**said):
        entry(tmp_path, "place:markova", **{"canonical": "Markova"} | said)
        stores._map_svgs.cache_clear()
        kept._HERE.clear()                              # as a process just started
        return stores.map_svgs(tmp_path)
    assert asked() == asked() == asked(gloss="A village.") == {"place:markova": "<svg/>"}
    assert len(drawn) == 1
    asked(canonical="Markovo")
    assert len(drawn) == 2
