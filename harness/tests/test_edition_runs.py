"""Runs in the reading view: the redirect, the collapsed listing, the anchors.

A run has one URL, and every one of its leaves reaches it at its own anchor.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"


def _fig(root: Path, ref: str, caption: str) -> None:
    """One picture and its caption on a leaf, in the shape `figure_boxes` folds:
    a GraphicZone with a FigDesc after it across the page, which is how a plate's
    rotated caption pairs (`figures._gap`)."""
    from harness.tests.test_edition_exempt import _fig_alto, _readings
    _fig_alto(root, ref, [
        (f"fig_{ref}_001", "GraphicZone", 400, 600, 1800, 900),
        (f"fig_{ref}_002", "GraphicZone-FigDesc", 2250, 600, 90, 460)])
    _readings(root, {f"{ref}|002": caption})


def _only(root: Path, keep: str) -> Path:
    """The same tree with every figure ALTO but one removed."""
    for p in (root / "gt" / "fig").glob("chukchi-*.xml"):
        if p.stem != f"chukchi-{keep}":
            p.unlink()
    return root


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _exempt(root: Path, *refs: str, kind: str = "apparatus") -> None:
    """Rule these leaves, by default `apparatus`: a run's leaves must be ruled that."""
    _write(root, f"gt/zones/_{kind}.lst",
           "".join(f"chukchi-{r}.xml\n" for r in refs))


def _scan(root: Path, ref: str) -> None:
    from PIL import Image
    p = root / "scans" / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", (2824, 3897), 255).save(p)


def _app(root: Path, follow: bool = True):
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app
    return TestClient(create_app(root, Sessions(root=root), editor="edition"),
                      follow_redirects=follow)


@pytest.fixture
def book(tmp_path: Path) -> Path:
    """A three-leaf List of Illustrations whose middle leaf the store says
    nothing about, plus two exempt plates either side of it so the collapsed
    listing has neighbours to cross to."""
    _write(tmp_path, "edition/loi.json", json.dumps({
        "source": {"refs": ["1-014", "1-015", "1-016"]},
        "figures": [
            {"kind": "figure", "numbers": [1], "caption": "Sledge",
             "folio": 17, "ref": "1-014"},
            {"kind": "figure", "numbers": [2], "caption": "Harpoon",
             "folio": 60, "ref": "1-016"},
        ],
        "plates": [],
    }))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "illustrations", "kind": "loi", "title": "List of Illustrations",
        "refs": ["1-014", "1-015", "1-016"], "source": "edition/loi.json"}]}))
    _exempt(tmp_path, "1-014", "1-015", "1-016")
    _exempt(tmp_path, "1-013", "1-020", kind="plate")
    for ref in ("1-013", "1-014", "1-015", "1-016", "1-020"):
        _scan(tmp_path, ref)
    return tmp_path


# ------------------------------------------------------------- the redirect


def test_every_leaf_redirects_into_the_run(book: Path):
    """The first leaf included."""
    c = _app(book, follow=False)
    for ref in ("1-014", "1-015", "1-016"):
        r = c.get(f"/edition/page/{ref}")
        assert r.status_code == 302
        assert r.headers["location"] == \
            f"/edition/run/illustrations#leaf-{ref}"


def test_a_leaf_outside_any_run_still_renders_itself(book: Path):
    r = _app(book).get("/edition/page/1-020")
    assert r.status_code == 200
    assert "whole-scan" in r.text


def test_an_unknown_run_is_404(book: Path):
    assert _app(book).get("/edition/run/glossary").status_code == 404


# --------------------------------------------------------------- the anchors


def _anchors(text: str) -> list[str]:
    return re.findall(r"id='(leaf-[0-9-]+)'", text)


def test_every_leaf_has_an_anchor_even_with_no_entries(book: Path):
    """`1-015` has no entry in the store, but it has a redirect."""
    t = _app(book).get("/edition/run/illustrations").text
    assert _anchors(t) == ["leaf-1-014", "leaf-1-015", "leaf-1-016"]


def test_the_redirect_and_the_anchor_are_minted_together(book: Path):
    """The route in `web/edition.py` and the id in a template both come from
    `apparatus.anchor`."""
    c = _app(book, follow=False)
    frag = c.get("/edition/page/1-016").headers["location"].split("#")[1]
    assert frag in _anchors(_app(book).get("/edition/run/illustrations").text)


def test_a_leaf_mark_links_to_itself(book: Path):
    t = _app(book).get("/edition/run/illustrations").text
    for ref in ("1-014", "1-015", "1-016"):
        assert f"id='leaf-{ref}' href='#leaf-{ref}'" in t


def test_each_leaf_mark_carries_its_own_scan_and_the_bar_has_none(book: Path):
    """The href is the raster, so the link works with no script."""
    t = _app(book).get("/edition/run/illustrations").text
    for ref in ("1-014", "1-015", "1-016"):
        assert f"data-scan='{ref}'" in t and f"href='/edition/page/{ref}.png'" in t
    assert "<button data-scan" not in t


def test_the_span_is_one_list_across_its_leaves(book: Path):
    t = _app(book).get("/edition/run/illustrations").text
    assert t.count("<ul class='loi'>") == 1


def test_a_leaf_mark_shows_the_printed_folio_where_the_store_records_one(
        book: Path):
    """The front matter's roman folios are in `source.printed_folios`."""
    doc = json.loads((book / "edition" / "loi.json").read_text())
    doc["source"]["printed_folios"] = ["xii", "xiii", "xiv"]
    _write(book, "edition/loi.json", json.dumps(doc))
    t = _app(book).get("/edition/run/illustrations").text
    assert ">XII</a>" in t and ">XIV</a>" in t


def test_a_mismatched_printed_folio_list_falls_back(book: Path):
    """`printed_folios` is positional against `source.refs`, so a list of another
    length would put folios on the wrong leaves."""
    doc = json.loads((book / "edition" / "loi.json").read_text())
    doc["source"]["printed_folios"] = ["xii", "xiii"]      # 2 against 3 refs
    _write(book, "edition/loi.json", json.dumps(doc))
    t = _app(book).get("/edition/run/illustrations").text
    assert ">XII</a>" not in t
    assert "title='scan 1-014'>List of Illustrations</a>" in t


# --------------------------------------------------------------- the listing


def test_a_run_stands_in_the_listing_as_one_entry(book: Path):
    from harness.web import stores
    refs = stores.in_reading_order(book)
    assert "1-014" in refs
    assert "1-015" not in refs and "1-016" not in refs


def test_prev_and_next_cross_a_run_in_one_step(book: Path):
    t = _app(book).get("/edition/run/illustrations").text
    assert "/edition/page/1-013" in t and "/edition/page/1-020" in t


def test_the_index_names_the_run(book: Path):
    t = _app(book).get("/edition/").text
    assert "List of Illustrations" in t


# ----------------------------------------------------------------- the links


def test_a_resolvable_figure_number_links_and_an_ambiguous_one_does_not(
        tmp_path: Path):
    """A number on one zone links; a number on two is printed plain."""
    from harness.tests.test_edition_exempt import _fig_alto, _readings
    _fig_alto(tmp_path, "1-049", [
        ("fig_1-049_001", "GraphicZone", 400, 600, 1800, 900),
        ("fig_1-049_002", "GraphicZone-FigDesc", 2250, 600, 90, 460)])
    _fig_alto(tmp_path, "1-081", [
        ("fig_1-081_001", "GraphicZone", 400, 600, 1800, 900),
        ("fig_1-081_002", "GraphicZone-FigDesc", 2250, 600, 90, 460)])
    # The boxes before the readings: a caption is stored on the block it captions.
    _fig_alto(tmp_path, "1-050", [
        ("fig_1-050_001", "GraphicZone", 400, 600, 1800, 900),
        ("fig_1-050_002", "GraphicZone-FigDesc", 2250, 600, 90, 460)])
    _readings(tmp_path, {"1-049|002": "Fig. 1. Sledge.",
                         "1-081|002": "Fig. 1. Another sledge.",
                         "1-050|002": "Fig. 9. Harpoon."})
    _write(tmp_path, "edition/loi.json", json.dumps({
        "source": {"refs": ["1-014"]},
        "figures": [
            {"kind": "figure", "numbers": [1], "caption": "Sledge",
             "folio": 17, "ref": "1-014"},
            {"kind": "figure", "numbers": [9], "caption": "Harpoon",
             "folio": 18, "ref": "1-014"}],
        "plates": []}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "illustrations", "kind": "loi", "title": "List of Illustrations",
        "refs": ["1-014"], "source": "edition/loi.json"}]}))
    _exempt(tmp_path, "1-014")
    _scan(tmp_path, "1-014")

    t = _app(tmp_path).get("/edition/run/illustrations").text
    assert "/edition/fig/1-050/001.png" in t, "9 resolves to one zone"
    assert "/edition/fig/1-049/001.png" not in t, "1 is on two plates"
    assert "/edition/fig/1-081/001.png" not in t


def test_a_plates_own_numbering_does_not_collide_with_the_text_series(
        tmp_path: Path):
    """Figures restart at 1 on every plate, so located plate leaves leave the pool
    first, as in `figrefs.resolve`. Two plates and a text page all carry a `Fig. 1`
    here, and the entry links the text page."""
    for ref, cap in (("1-049", "Fig. 1. Village Uñiˊsak."),
                     ("1-051", "Fig. 1. Anui Fair."),
                     ("1-086", "Fig. 1. Bundle of Leaf-Tobacco.")):
        _fig(tmp_path, ref, cap)
    _write(tmp_path, "edition/loi.json", json.dumps({
        "source": {"refs": ["1-014"]},
        "figures": [{"kind": "figure", "numbers": [1],
                     "caption": "Bundle of Leaf-Tobacco",
                     "folio": 60, "ref": "1-014"}],
        "plates": [
            {"kind": "plate", "number": "I", "caption": "Village Uñiˊsak",
             "opposite_folio": 29, "ref": "1-014",
             "segments": ["Village Uñiˊsak"]},
            {"kind": "plate", "number": "II", "caption": "Anui Fair",
             "opposite_folio": 58, "ref": "1-014",
             "segments": ["Anui Fair"]}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "illustrations", "kind": "loi", "title": "List of Illustrations",
        "refs": ["1-014"], "source": "edition/loi.json"}]}))
    _exempt(tmp_path, "1-014")
    _scan(tmp_path, "1-014")

    t = _app(tmp_path).get("/edition/run/illustrations").text
    assert re.search(r"href='/edition/fig/1-086/001\.png'\s+"
                     r"data-fig='1-086/001'\s+data-label='Fig\. 1'", t)
    # The plates still link as plates.
    assert "data-label='Plate I'" in t and "data-label='Plate II'" in t


def test_an_unlocated_plate_leaves_its_numbers_ambiguous(tmp_path: Path):
    """Where `by_plate` declines, the leaf stays in the pool, and a number it shares
    with a text figure prints plain."""
    for ref, cap in (("1-049", "Fig. 1. Village Uñiˊsak."),
                     ("1-086", "Fig. 1. Bundle of Leaf-Tobacco.")):
        _fig(tmp_path, ref, cap)
    _write(tmp_path, "edition/loi.json", json.dumps({
        "source": {"refs": ["1-014"]},
        "figures": [{"kind": "figure", "numbers": [1],
                     "caption": "Bundle of Leaf-Tobacco",
                     "folio": 60, "ref": "1-014"}],
        # No caption of this text names it, so the plate does not locate.
        "plates": [{"kind": "plate", "number": "I", "caption": "Reindeer Herd",
                    "opposite_folio": 29, "ref": "1-014",
                    "segments": ["Reindeer Herd"]}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "illustrations", "kind": "loi", "title": "List of Illustrations",
        "refs": ["1-014"], "source": "edition/loi.json"}]}))
    _exempt(tmp_path, "1-014")
    _scan(tmp_path, "1-014")

    t = _app(tmp_path).get("/edition/run/illustrations").text
    assert "/edition/fig/1-086/001.png" not in t
    assert "/edition/fig/1-049/001.png" not in t


def test_every_plate_resolves_to_exactly_one_leaf():
    """A plate's leaf prints no folio and no plate number. What binds it is a caption
    set twice, short in the list and in full under the picture."""
    import json

    from harness import figures as F
    plates = json.loads(
        (PROJECT / "edition" / "loi.json").read_text(encoding="utf-8"))["plates"]
    located = F.by_plate(plates, PROJECT)
    assert len(located) == len(plates) == 35
    assert located["I"]["ref"] == "1-049"


def test_a_plate_resolving_to_two_leaves_resolves_to_none(tmp_path: Path):
    """A wrong picture is worse than none: taking the best-scoring page binds `1-227`
    and `1-231` to each other's plates on a shared word."""
    from harness import figures as F
    for ref in ("1-049", "1-051"):
        _fig(tmp_path, ref, "Fig. 1. Village Uñiˊsak.")
    plate = {"kind": "plate", "number": "I", "segments": ["Village Uñiˊsak"]}
    assert F.by_plate([plate], tmp_path) == {}
    assert list(F.by_plate([plate], _only(tmp_path, "1-049"))) == ["I"]


def test_the_plate_match_knows_nothing_about_this_book(tmp_path: Path):
    """The match is only that the list's segment is a substring of the caption: no
    `Fig. N.` strip, no title convention."""
    from harness import figures as F
    _fig(tmp_path, "1-049", "Abbildung 7 — Dorf Uñiˊsak, im Winter.")
    plate = {"kind": "plate", "number": "I", "segments": ["Dorf Uñiˊsak"]}
    assert F.by_plate([plate], tmp_path)["I"]["ref"] == "1-049"


def test_the_plate_match_folds_marks_for_comparison_only(tmp_path: Path):
    """The list sets Plate I's village `Nuˊnligren` where the under-figure
    caption has `Nuˊnlig̣ren`. The fold reaches no store."""
    from harness import figures as F
    _fig(tmp_path, "1-049", "Fig. 2. Village Nuˊnlig̣ren.")
    plate = {"kind": "plate", "number": "I", "segments": ["Village Nuˊnligren"]}
    assert F.by_plate([plate], tmp_path)["I"]["ref"] == "1-049"


def test_a_plate_set_in_two_boxes_links_both(tmp_path: Path):
    """Plate V is two photographs under one caption. `figure_boxes` folds them into one
    record keyed on the topmost, so the link takes the pictures' own keys."""
    from harness import figures as F
    from harness.tests.test_edition_exempt import _fig_alto, _readings
    _fig_alto(tmp_path, "1-123", [
        ("fig_1-123_001", "GraphicZone", 473, 585, 1986, 1112),
        ("fig_1-123_002", "GraphicZone", 492, 1928, 2016, 1354),
        ("fig_1-123_003", "GraphicZone-FigDesc", 1252, 3287, 534, 70)])
    _readings(tmp_path, {"1-123|003": "Chukchee driving Reindeer."})
    plate = {"kind": "plate", "number": "V",
             "segments": ["Chukchee driving Reindeer"]}
    hit = F.by_plate([plate], tmp_path)["V"]
    assert hit["ref"] == "1-123"
    assert hit["keys"] == ["001", "002"]


def _loi(root: Path, figures: list, plates: list) -> None:
    _write(root, "edition/loi.json", json.dumps({
        "source": {"refs": ["1-014"]}, "figures": figures, "plates": plates}))
    _write(root, "edition/runs.json", json.dumps({"runs": [{
        "id": "illustrations", "kind": "loi", "title": "List of Illustrations",
        "refs": ["1-014"], "source": "edition/loi.json"}]}))


def test_a_plate_referred_to_in_prose_carries_the_printed_lists_caption(
        tmp_path: Path):
    """A plate is several pictures under several captions, none of them the plate's own;
    that is set in the printed list, whose links open the same card."""
    from harness.web.edition import figref_rows
    _fig(tmp_path, "1-049", "Fig. 1. Village Uñiˊsak.")
    _loi(tmp_path, [], [{"kind": "plate", "number": "I",
                         "caption": "Village Uñiˊsak", "opposite_folio": 29,
                         "ref": "1-014", "segments": ["Village Uñiˊsak"]}])
    got = figref_rows(
        {"figrefs": [{"kind": "plate", "number": "I", "plate": "",
                      "before": ""}]}, tmp_path)
    assert got[0]["pairs"] == ["1-049/001"]
    assert got[0]["label"] == "Plate I"
    assert got[0]["caption"] == "Village Uñiˊsak"


def test_a_figure_referred_to_in_prose_carries_the_caption_under_it(
        tmp_path: Path):
    """Not the abbreviation the list carries."""
    from harness.web.edition import figref_rows
    _fig(tmp_path, "1-086", "Fig. 1. Bundle of Leaf-Tobacco.")
    _loi(tmp_path, [{"kind": "figure", "numbers": [1],
                     "caption": "Bundle of Leaf-Tobacco", "folio": 60,
                     "ref": "1-014"}], [])
    got = figref_rows(
        {"figrefs": [{"kind": "figure", "number": "1", "plate": "",
                      "before": ""}]}, tmp_path)
    assert got[0]["pairs"] == ["1-086/001"]
    assert got[0]["caption"] == "Fig. 1. Bundle of Leaf-Tobacco."


def test_another_authors_plate_carries_no_caption_either(tmp_path: Path):
    """It is not this book's picture; only `why` is filled."""
    from harness.web.edition import figref_rows
    _fig(tmp_path, "1-049", "Fig. 1. Village Uñiˊsak.")
    _loi(tmp_path, [], [{"kind": "plate", "number": "I",
                         "caption": "Village Uñiˊsak", "opposite_folio": 29,
                         "ref": "1-014", "segments": ["Village Uñiˊsak"]}])
    _write(tmp_path, "edition/authorities.json", json.dumps({
        "authorities": [{"key": "sauer", "cited_as": [{"name": "Sauer"}]}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [
        {"id": "illustrations", "kind": "loi", "title": "List of Illustrations",
         "refs": ["1-014"], "source": "edition/loi.json"},
        {"id": "authorities", "kind": "authorities", "title": "Authorities",
         "refs": ["1-018"], "source": "edition/authorities.json"}]}))
    got = figref_rows(
        {"figrefs": [{"kind": "plate", "number": "I", "plate": "",
                      "before": "Sauer, "}]}, tmp_path)
    assert got[0]["pairs"] == [] and got[0]["caption"] == ""
    assert "Sauer" in got[0]["why"]


def test_a_folio_link_is_omitted_where_nothing_witnesses_it(book: Path):
    """The number is printed plain."""
    t = _app(book).get("/edition/run/illustrations").text
    assert "/edition/folio/17" not in t
    assert re.search(r"\b17\b", re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", t, flags=re.S))


def test_a_toc_entry_is_addressable_by_its_own_id(tmp_path: Path):
    _write(tmp_path, "edition/toc.json", json.dumps({
        "source": {"refs": ["1-007"]},
        "entries": [
            {"level": 0, "title": "Introductory", "page_start": 1,
             "id": "front.introductory", "ref": "1-007"},
            {"level": 1, "number": "I", "title": "Names and Habitat",
             "page_start": 11, "id": "chI", "ref": "1-007"}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "contents", "kind": "toc", "title": "Contents",
        "refs": ["1-007"], "source": "edition/toc.json"}]}))
    _exempt(tmp_path, "1-007")
    _scan(tmp_path, "1-007")
    t = _app(tmp_path).get("/edition/run/contents").text
    assert "id='toc-chI'" in t and "id='toc-front.introductory'" in t


def test_a_page_number_the_contents_misprint_is_an_erratum(tmp_path: Path):
    """The list gives the page the heading stands on, and its foot what the print has."""
    _write(tmp_path, "edition/toc.json", json.dumps({
        "source": {"refs": ["1-007"]},
        "entries": [{"level": 1, "number": "I", "title": "Names", "page_start": 11,
                     "page_printed": 17, "id": "chI", "ref": "1-007"}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "contents", "kind": "toc", "title": "Contents",
        "refs": ["1-007"], "source": "edition/toc.json"}]}))
    _exempt(tmp_path, "1-007")
    _scan(tmp_path, "1-007")
    t = _app(tmp_path).get("/edition/run/contents").text
    assert ">11</span><sup class='erratum-ref'><a class='noteref' id='ref-a'" in t
    assert "Printed: <span class='sic'>17</span>" in t


# ------------------------------------------------------- folio and toc routes


def test_folio_resolves_through_the_apparatus_witness(tmp_path: Path):
    """`authorities.json` places folio 3 on `1-023`, with no page generated."""
    _write(tmp_path, "edition/authorities.json", json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "steller1774", "ref": "1-023", "folio": "3",
                         "printed": [{"ref": "1-023", "text": "STELLER."}]}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
        "refs": ["1-023"], "source": "edition/authorities.json"}]}))
    _exempt(tmp_path, "1-023")
    _scan(tmp_path, "1-023")
    r = _app(tmp_path, follow=False).get("/edition/folio/3")
    assert r.headers["location"] == "/edition/run/authorities#folio-3"


def test_a_folio_on_a_page_this_view_refuses_is_neither_linked_nor_followed(
        tmp_path: Path):
    """Folio 20 is witnessed on `1-040`, a leaf outside every run. Until that page is
    generated it 404s, and a build would crawl a link to it."""
    from harness.tests.test_edition import draft
    _write(tmp_path, "edition/toc.json", json.dumps({"entries": [
        {"level": 0, "title": "Introductory", "page_start": 20,
         "id": "front.introductory"}]}))
    _write(tmp_path, "edition/authorities.json", json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "steller1774", "ref": "1-040", "folio": "20",
                         "printed": [{"ref": "1-040", "text": "STELLER."}]}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
        "refs": ["1-023"], "source": "edition/authorities.json"}]}))
    _exempt(tmp_path, "1-023")
    _scan(tmp_path, "1-023")
    shut = _app(tmp_path, follow=False)
    assert "/edition/folio/20" not in shut.get("/edition/run/authorities").text
    assert shut.get("/edition/folio/20").status_code == 404

    draft(tmp_path, "1-040", "<pb n='20'/><p>generated</p>")
    open_ = _app(tmp_path, follow=False)
    assert "/edition/folio/20" in open_.get("/edition/run/authorities").text
    assert open_.get("/edition/folio/20").headers["location"] == "/edition/page/20"


def test_an_unwitnessed_folio_refuses_rather_than_guessing(book: Path):
    r = _app(book, follow=False).get("/edition/folio/700")
    assert r.status_code == 404
    assert "This book has no page 700" in r.text


def test_a_toc_id_resolves_through_its_page_start(tmp_path: Path):
    _write(tmp_path, "edition/toc.json", json.dumps(
        [{"title": "Authorities Quoted", "page_start": 3,
          "id": "front.authorities-quoted"}]))
    _write(tmp_path, "edition/authorities.json", json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "k", "ref": "1-023", "folio": "3",
                         "printed": []}]}))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
        "refs": ["1-023"], "source": "edition/authorities.json"}]}))
    _exempt(tmp_path, "1-023")
    _scan(tmp_path, "1-023")
    r = _app(tmp_path, follow=False).get("/edition/toc/front.authorities-quoted")
    assert r.headers["location"] == "/edition/run/authorities#folio-3"


# --------------------------------------------------------- the editor's leaf


def test_an_editors_leaf_is_served_only_for_an_exempt_page(tmp_path: Path):
    from harness import edition_ui as ui
    _exempt(tmp_path, "1-361")
    _write(tmp_path, "edition/page-img/chukchi-1-361.svg", "<svg/>")
    _write(tmp_path, "edition/page-img/chukchi-1-100.svg", "<svg/>")
    assert ui.leaf_source("1-361", tmp_path)[1] == "ed"
    assert ui.leaf_source("1-100", tmp_path) == (None, "scan")

    c = _app(tmp_path)
    assert c.get("/edition/leaf/1-361.svg").status_code == 200
    assert c.get("/edition/leaf/1-100.svg").status_code == 404


def test_the_editors_leaf_never_reaches_the_pipeline(tmp_path: Path):
    """`zones.scan_for` is what the segmenters, the ink checks and `views build fig-crops` go
    through, and a sharpened leaf is manufactured evidence."""
    from harness import edition_ui as ui
    from harness import zones
    _exempt(tmp_path, "1-361")
    _write(tmp_path, "edition/page-img/chukchi-1-361.png", "x")
    assert zones.scan_for("1-361", tmp_path).parent.name == "scans"
    assert ui.scan_for("1-361", tmp_path).parent.name == "scans"
    assert ui.leaf_source("1-361", tmp_path)[0].parent.name == "page-img"


def test_a_vector_leaf_wins_over_a_raster_one(tmp_path: Path):
    from harness import edition_ui as ui
    _exempt(tmp_path, "1-361")
    _write(tmp_path, "edition/page-img/chukchi-1-361.png", "x")
    _write(tmp_path, "edition/page-img/chukchi-1-361.svg", "<svg/>")
    assert ui.leaf_source("1-361", tmp_path)[0].suffix == ".svg"


# -------------------------------------------- the open list's tail


@pytest.fixture
def open_list(tmp_path: Path) -> Path:
    """Authorities Quoted over two leaves, plus one work printed on a leaf the run does
    not cover, as in `3-146`'s footnote bibliography."""
    _write(tmp_path, "edition/authorities.json", json.dumps({
        "source": {"refs": ["1-023", "1-024"], "count": 2,
                   "unprinted": ["priklonsky1896"]},
        "authorities": [
            {"key": "steller1774", "ref": "1-023", "folio": "3",
             "printed": [{"ref": "1-023", "text": "STELLER. Beschreibung…"}]},
            {"key": "dall1870", "ref": "1-024", "folio": "4",
             "printed": [{"ref": "1-024", "text": "DALL. Alaska…"}]},
            {"key": "priklonsky1896", "ref": "3-146", "folio": "680",
             "printed": [{"ref": "3-146", "text": "14. Приклонскій, В. Л. …"}]},
        ],
    }))
    _write(tmp_path, "edition/runs.json", json.dumps({"runs": [{
        "id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
        "refs": ["1-023", "1-024"], "source": "edition/authorities.json"}]}))
    _exempt(tmp_path, "1-023", "1-024")
    for ref in ("1-023", "1-024"):
        _scan(tmp_path, ref)
    return tmp_path


def test_a_work_printed_outside_the_run_reaches_the_page(open_list: Path):
    """The printed list defers to the text for such works."""
    body = _app(open_list).get("/edition/run/authorities").text
    assert "priklonsky1896" in body
    assert "Приклонскій" in body


def test_the_tail_is_marked_and_not_folded_into_the_printed_list(open_list: Path):
    """Unmarked, the page would say the printed section contains a work it does not."""
    body = _app(open_list).get("/edition/run/authorities").text
    assert "authorities-tail" in body
    assert "not printed here" in body
    assert body.index("dall1870") < body.index("authorities-tail")
    assert body.index("authorities-tail") < body.index("priklonsky1896")


def test_the_tail_does_not_join_the_runs_span(open_list: Path):
    """`leaves` drives the scan viewer and the page's "over N leaves" line."""
    from harness.web import edition as E
    run = {"id": "authorities", "kind": "authorities",
           "refs": ["1-023", "1-024"], "source": "edition/authorities.json"}
    leaves, tail = E._run_leaves(run, open_list)
    assert [leaf["ref"] for leaf in leaves] == ["1-023", "1-024"]
    assert [leaf["ref"] for leaf in tail] == ["3-146"]


def test_a_record_with_no_ref_at_all_stays_off_the_page(open_list: Path):
    """`jochelson1905` is in none of the book's lists. It exists for `apparatus authority`
    to resolve a body citation, and has no printed block to show."""
    doc = json.loads((open_list / "edition" / "authorities.json").read_text())
    doc["authorities"].append({"key": "jochelson1905", "ref": None,
                               "folio": None, "printed": []})
    _write(open_list, "edition/authorities.json", json.dumps(doc))
    assert "jochelson1905" not in _app(open_list).get(
        "/edition/run/authorities").text


def test_the_refusal_names_what_the_reader_is_looking_at(tmp_path):
    """The reason says figure or plate as the page does. `Ibid.` stands where a name
    would and takes no possessive."""
    from harness.web import stores
    from harness.web.edition import figref_rows
    root = tmp_path
    (root / "edition").mkdir(parents=True, exist_ok=True)
    (root / "edition" / "authorities.json").write_text(json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "teit1900", "ref": "1-023", "folio": "3",
                         "cited_as": [{"name": "Teit"}],
                         "printed": [{"ref": "1-023", "text": "TEIT."}]}]}),
        encoding="utf-8")
    (root / "edition" / "runs.json").write_text(json.dumps({"runs": [
        {"id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
         "refs": ["1-023"], "source": "edition/authorities.json"}]}),
        encoding="utf-8")
    stores.authority_names.cache_clear() if hasattr(
        stores.authority_names, "cache_clear") else None
    doc = {"figrefs": [
        {"kind": "figure", "number": "128", "plate": "", "before": "Compare Teit, "},
        {"kind": "plate", "number": "XIV", "plate": "", "before": "Compare Teit, "},
        {"kind": "figure", "number": "33", "plate": "", "before": "Ibid., "},
    ]}
    got = figref_rows(doc, root)
    assert got[0]["why"] == "Teit's figure, not this book's"
    assert got[1]["why"] == "Teit's plate, not this book's"
    assert got[2]["why"] == "the work last cited, not this book's"


# -- the census ---------------------------------------------------------------

def _authorities(root, name="Teit", key="teit1900"):
    (root / "edition").mkdir(parents=True, exist_ok=True)
    (root / "edition" / "authorities.json").write_text(json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": key, "ref": "1-023", "folio": "3",
                         "cited_as": [{"name": name}],
                         "printed": [{"ref": "1-023", "text": name.upper() + "."}]}]}),
        encoding="utf-8")
    (root / "edition" / "runs.json").write_text(json.dumps({"runs": [
        {"id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
         "refs": ["1-023"], "source": "edition/authorities.json"}]}),
        encoding="utf-8")


def test_a_refused_mark_still_says_what_the_page_prints(tmp_path):
    """The census shows the label beside what became of it; a blank would name no
    reference."""
    from harness.web.edition import figref_rows
    _authorities(tmp_path)
    got = figref_rows({"figrefs": [
        {"kind": "figure", "number": "128", "plate": "", "before": "Compare Teit, "},
        {"kind": "figure", "number": "3", "plate": "XXVII", "before": "Compare Teit, "},
        {"kind": "plate", "number": "XIV", "plate": "", "before": "Compare Teit, "},
    ]}, tmp_path)
    assert [r["label"] for r in got] == [
        "Fig. 128", "Plate XXVII, Fig. 3", "Plate XIV"]
    assert all(not r["pairs"] for r in got)


def test_the_census_states_are_the_four_and_nothing_else(tmp_path):
    """Callers filter on these names; `a store declined` is the figure track's
    worklist."""
    from harness.targets import STATES
    from harness.web.edition import figref_census
    assert STATES == ("link", "another author's",
                             "outside the book's numbers", "a store declined")
    rep = figref_census(tmp_path, [])
    assert [c["state"] for c in rep["counts"]] == list(STATES)
    assert rep["rows"] == [] and rep["pages"] == 0


def test_the_census_skips_a_page_with_no_marks_and_one_that_is_not_there(tmp_path):
    """`pages` counts pages that printed a reference, not pages walked."""
    from harness.web.edition import figref_census
    _authorities(tmp_path)
    rep = figref_census(tmp_path, ["1-001", "1-002"])
    assert rep["pages"] == 0 and rep["rows"] == []


def test_the_census_ticks_once_per_page_walked(tmp_path):
    """Not once per page with marks, or the bar would stall where there are none."""
    from harness.web.edition import figref_census
    _authorities(tmp_path)
    seen = []
    figref_census(tmp_path, ["1-001", "1-002", "1-003"],
                  tick=lambda item, done, total: seen.append((item, done, total)))
    assert seen == [("1-001", 1, 3), ("1-002", 2, 3), ("1-003", 3, 3)]


# ------------------------------------------------- a run that is a Contents entry


def _contents_with_front_matter(root: Path, toc_id: str = "front.introductory",
                                second: bool = False) -> None:
    _write(root, "edition/toc.json", json.dumps({
        "source": {"refs": ["1-007"]},
        "entries": [
            {"level": 0, "title": "Introductory", "page_start": 1,
             "id": "front.introductory", "ref": "1-007"}]}))
    runs = [{"id": "contents", "kind": "toc", "title": "Contents",
             "refs": ["1-007"], "source": "edition/toc.json", "toc_id": toc_id}]
    if second:
        runs.append({"id": "contents-2", "kind": "toc", "title": "Contents again",
                     "refs": ["1-008"], "source": "edition/toc.json",
                     "toc_id": toc_id})
    _write(root, "edition/runs.json", json.dumps({"runs": runs}))
    _exempt(root, "1-007", "1-008")
    _scan(root, "1-007")
    _scan(root, "1-008")


def test_a_run_that_declares_its_entry_is_one_row_in_the_outline(tmp_path: Path):
    """`toc_id` is the editor's word that this run is that Contents entry."""
    _contents_with_front_matter(tmp_path)
    body = _app(tmp_path).get("/edition/").text
    assert body.count("Introductory") == 1
    assert "not located" not in body
    row = re.search(r"<li class='ol-run'>.*?</li>", body, re.S).group(0)
    assert "Introductory" in row and "href='/edition/run/contents'" in row


def test_a_toc_id_must_name_an_entry(tmp_path: Path):
    from harness import apparatus
    _contents_with_front_matter(tmp_path, toc_id="front.nothing")
    rules = {e["rule"] for e in apparatus.check(tmp_path)["errors"]}
    assert "unknown-toc-id" in rules


def test_an_english_title_takes_no_straight_apostrophe(tmp_path: Path):
    from harness import apparatus
    for title, wrong in (("The Sun's wife", True), ("The Sun’s wife", False)):
        _write(tmp_path, "edition/toc.json", json.dumps({"entries": [
            {"id": "n1", "level": 1, "number": "1", "title": "Сказка", "title_en": title}]}))
        rules = {e["rule"] for e in apparatus.check(tmp_path)["errors"]}
        assert ("straight-apostrophe" in rules) is wrong


def test_one_entry_is_one_run(tmp_path: Path):
    from harness import apparatus
    _contents_with_front_matter(tmp_path, second=True)
    rules = {e["rule"] for e in apparatus.check(tmp_path)["errors"]}
    assert "duplicate-toc-id" in rules


def test_an_authority_with_an_entry_links_as_an_entity(tmp_path: Path):
    """`data-ref` is what opens the card in the sidebar and previews it on hover."""
    from harness.web.edition import _decorate
    e = _decorate({"key": "bogoras1904"}, "authorities", tmp_path, {},
                  {"bogoras1904": "source:bogoras1904"}, {}, base="/site")
    assert e["entity_id"] == "source:bogoras1904"
    assert e["entity"] == "/site/entity/source/bogoras1904"
    assert "class='ent' data-ref='{{ e.entity_id }}'" in (
        Path(__file__).parent.parent / "web" / "templates" / "edition"
        / "_authorities.html").read_text(encoding="utf-8")


# --- a page's address ---------------------------------------------------------------

def test_a_page_answers_at_its_number_and_at_its_scan(book: Path):
    """A leaf in no run is served at both, and says the number is its address."""
    from harness import folios
    folios.record("1-020", "90", True, book)
    c = _app(book, follow=False)
    by_number, by_scan = c.get("/edition/page/90"), c.get("/edition/page/1-020")
    assert by_number.status_code == by_scan.status_code == 200
    assert by_number.text == by_scan.text and "p. 90" in by_scan.text


def test_a_roman_page_is_found_in_either_case(book: Path):
    doc = json.loads((book / "edition" / "loi.json").read_text())
    doc["source"]["printed_folios"] = ["xii", "xiii", "xiv"]
    _write(book, "edition/loi.json", json.dumps(doc))
    c = _app(book, follow=False)
    for at in ("page/xii", "page/XII", "folio/xii"):
        assert c.get(f"/edition/{at}").headers["location"] \
            == "/edition/run/illustrations#folio-xii"


def test_what_is_no_page_number_is_not_found(book: Path):
    c = _app(book, follow=False)
    assert "no page number" in c.get("/edition/page/xiiii").text
    assert "This book has no page 700" in c.get("/edition/page/700").text
