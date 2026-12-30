"""Placing a figure in the reading view: the column, the match, and the caption.

`stores.render` is cached on the TEI's bytes alone, so no geometry goes into its
HTML: a corrected `gt/fig/` would serve stale placement. The route joins the
pictures in, and a figure it cannot resolve shows as a gap.
"""
from __future__ import annotations

from pathlib import Path

from conftest import chukchi_zone_config, write_captions

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
TEI_NS = "http://www.tei-c.org/ns/1.0"


def _fig_alto(tmp_path: Path, ref: str, blocks) -> Path:
    p = tmp_path / "gt" / "fig" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextBlock ID="{i}" TAGREFS="{"BT77" if lab.endswith("FigDesc") else "BT78"}"'
        f' HPOS="{x}.0" VPOS="{y}.0" WIDTH="{w}.0" HEIGHT="{h}.0"/>'
        for i, lab, x, y, w, h in blocks)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        f"<PrintSpace>{body}</PrintSpace></Page></Layout><Tags>"
        '<OtherTag ID="BT77" TYPE="type" LABEL="GraphicZone-FigDesc"/>'
        '<OtherTag ID="BT78" TYPE="type" LABEL="GraphicZone"/>'
        "</Tags></alto>", encoding="utf-8")
    return p


def _zones_alto(tmp_path: Path, ref: str, x0: int, x1: int) -> Path:
    """A zone ALTO whose bands all share one x-pair, as every keyed page does."""
    p = tmp_path / "gt" / "zones" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    bands = "".join(
        f'<TextBlock ID="mz_{ref}_{i:03d}" TAGREFS="BT1" HPOS="{x0}.0"'
        f' VPOS="{600 + i * 400}.0" WIDTH="{x1 - x0}.0" HEIGHT="380.0"/>'
        for i in (1, 2, 3))
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        f"<PrintSpace>{bands}</PrintSpace></Page></Layout><Tags>"
        '<OtherTag ID="BT1" TYPE="type" LABEL="MainZone-P"/>'
        "</Tags></alto>", encoding="utf-8")
    return p


def _readings(tmp_path: Path, blocks: dict[str, str]) -> None:
    write_captions(tmp_path, blocks)


def _tei(tmp_path: Path, ref: str, body: str) -> Path:
    p = tmp_path / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader/><text><body><pb/>{body}'
        "</body></text></TEI>", encoding="utf-8")
    return p


# -- the caption --------------------------------------------------------------

def test_the_caption_reaches_the_reader(tmp_path):
    from harness.tei_html import render
    p = _tei(tmp_path, "1-086",
             '<figure n="2"><figDesc>Fig. 2. Bundle of Leaf-Tobacco.</figDesc>'
             "</figure>")
    html = render(p)["html"]
    assert "<figcaption>Fig. 2. Bundle of Leaf-Tobacco.</figcaption>" in html
    assert 'data-figure="2"' in html and 'data-i="0"' in html


def test_a_captionless_figure_renders_without_an_empty_figcaption(tmp_path):
    """`3-006` is one."""
    from harness.tei_html import render
    html = render(_tei(tmp_path, "3-006", "<figure/>"))["html"]
    assert "<figure" in html and "figcaption" not in html


def test_the_rendered_html_carries_no_geometry(tmp_path):
    from harness.tei_html import render
    p = _tei(tmp_path, "1-086",
             '<figure n="2"><figDesc>Fig. 2. A thing.</figDesc></figure>')
    html = render(p)["html"]
    for leak in ("aspect-ratio", "HPOS", "left:", "top:", "width:"):
        assert leak not in html, f"{leak!r} is geometry and belongs at the route"


def test_render_reports_a_handle_per_figure(tmp_path):
    from harness.tei_html import render
    p = _tei(tmp_path, "1-207",
             '<figure n="87"><figDesc>Fig. 87.</figDesc></figure>'
             "<figure/>")
    assert render(p)["figures"] == [{"n": "87", "i": 0}, {"n": "", "i": 1}]


# -- the column ---------------------------------------------------------------

def test_the_column_comes_from_the_zones_and_opens_no_raster(tmp_path, monkeypatch):
    """A keyed page's bands share one x-pair, so no ink has to be measured."""
    import PIL.Image

    from harness.figures import layout

    def boom(*a, **k):
        raise AssertionError("layout must not open a raster")

    monkeypatch.setattr(PIL.Image, "open", boom)

    _fig_alto(tmp_path, "1-086", [
        ("fig_1-086_001", "GraphicZone", 866, 1352, 580, 1327),
        ("fig_1-086_002", "GraphicZone-FigDesc", 860, 2700, 600, 96)])
    _zones_alto(tmp_path, "1-086", 836, 2614)
    _readings(tmp_path, {"1-086|002": "Fig. 2. Bundle of Leaf-Tobacco."})

    got = layout("1-086", tmp_path)
    assert got["source"] == "zones"
    assert got["column"] == {"x0": 836, "x1": 2614, "measure": 1778}
    f = got["figures"][0]
    assert f["side"] == "left", "the box sits in the left third of the measure"
    assert 0.32 < f["width_frac"] < 0.33


def test_a_page_with_no_zones_gets_no_side(tmp_path):
    """A plate, say, has no prose to wrap."""
    from harness.figures import layout
    _fig_alto(tmp_path, "1-049", [
        ("fig_1-049_001", "GraphicZone", 400, 500, 1800, 1200)])
    _readings(tmp_path, {})

    got = layout("1-049", tmp_path)
    assert got["source"] == "none" and got["column"] is None
    assert "side" not in got["figures"][0]


def test_a_box_overrunning_the_column_is_clamped_and_flagged(tmp_path):
    """Some boxes do; a negative gutter would read as hugging the opposite side."""
    from harness.figures import layout
    _fig_alto(tmp_path, "1-999", [
        ("fig_1-999_001", "GraphicZone", 700, 900, 2000, 600)])
    _zones_alto(tmp_path, "1-999", 836, 2614)
    _readings(tmp_path, {})

    f = layout("1-999", tmp_path)["figures"][0]
    assert f["overflows"] is True
    assert f["width_frac"] <= 1.0
    assert f["side"] == "full"


def test_each_picture_of_a_group_keeps_its_own_width(tmp_path):
    """`2-085`'s fig. 253: a 304 px part beside a 1002 px one under one caption. The
    group's own `width_frac` is their union's, since the figure floats as one block."""
    from harness.figures import layout
    _fig_alto(tmp_path, "1-085", [
        ("fig_1-085_001", "GraphicZone", 500, 600, 304, 400),
        ("fig_1-085_002", "GraphicZone", 900, 600, 1002, 400),
        ("fig_1-085_003", "GraphicZone-FigDesc", 500, 1100, 1402, 80)])
    _zones_alto(tmp_path, "1-085", 400, 2178)
    _readings(tmp_path, {"1-085|003": "Fig. 253. — a, b."})

    f = layout("1-085", tmp_path)["figures"][0]
    parts = {p["zone_id"]: p["width_frac"] for p in f["parts"]}
    assert len(parts) == 2
    assert parts["fig_1-085_001"] < parts["fig_1-085_002"] < f["width_frac"]
    assert round(f["width_frac"] / parts["fig_1-085_001"], 2) > 3.0


def test_a_single_picture_figure_has_one_part_matching_the_group(tmp_path):
    from harness.figures import layout
    _fig_alto(tmp_path, "1-086", [
        ("fig_1-086_001", "GraphicZone", 836, 600, 900, 400),
        ("fig_1-086_002", "GraphicZone-FigDesc", 836, 1020, 900, 80)])
    _zones_alto(tmp_path, "1-086", 836, 2614)
    _readings(tmp_path, {"1-086|002": "Fig. 87. — A drum."})

    f = layout("1-086", tmp_path)["figures"][0]
    assert [p["width_frac"] for p in f["parts"]] == [f["width_frac"]]


# -- the match ----------------------------------------------------------------

def _fig(n, key="001"):
    return {"key": key, "n": n, "zone_ids": [f"fig_1-000_{key}"],
            "caption_zone": "", "caption": "", "box": (0, 0, 10, 10), "y": 0}


def test_a_figure_matches_on_its_printed_number(tmp_path):
    from harness.figures import resolve_figures
    got = resolve_figures([{"n": "87", "i": 0}], [_fig("86"), _fig("87", "003")])
    assert got[0]["figure"]["key"] == "003"


def test_an_unnumbered_figure_matches_by_document_order(tmp_path):
    """The generator gives a figure that prints no number no attribute."""
    from harness.figures import resolve_figures
    figs = [_fig("87", "001"), _fig(None, "002")]
    got = resolve_figures([{"n": "87", "i": 0}, {"n": "", "i": 1}], figs)
    assert got[0]["figure"]["key"] == "001"
    assert got[1]["figure"]["key"] == "002"


def test_an_unmatched_figure_resolves_to_nothing_and_says_why(tmp_path):
    """Never the next unused crop: a wrong picture under a right caption reads as
    correct."""
    from harness.figures import resolve_figures
    got = resolve_figures([{"n": "99", "i": 0}], [_fig("87")])
    assert got[0]["figure"] is None
    assert "no figure with this number" in got[0]["why"]


def test_a_duplicated_number_refuses_rather_than_breaking_the_tie(tmp_path):
    """Two figures with one number is a defect in the store."""
    from harness.figures import resolve_figures
    got = resolve_figures([{"n": "87", "i": 0}],
                          [_fig("87", "001"), _fig("87", "002")])
    assert got[0]["figure"] is None
    assert "share n=87" in got[0]["why"]


def test_every_picture_of_a_shared_caption_is_offered(tmp_path):
    """Fig. 87's parts a,b and c are two boxes under one caption."""
    from harness.figures import resolve_figures
    f = _fig("87")
    f["zone_ids"] = ["fig_1-207_001", "fig_1-207_002"]
    got = resolve_figures([{"n": "87", "i": 0}], [f])
    assert len(got[0]["figure"]["zone_ids"]) == 2


def test_two_unnumbered_figures_refuse_rather_than_pair_off_in_order(tmp_path):
    """A `<figure>` may be moved to the sentence that refers to it, so document order is
    not page order. This book never has two on a page; another might."""
    from harness.figures import resolve_figures
    figs = [_fig(None, "001"), _fig(None, "002")]
    got = resolve_figures([{"n": "", "i": 0}, {"n": "", "i": 1}], figs)
    assert [r["figure"] for r in got] == [None, None]
    assert "print no number" in got[0]["why"]


def _config(tmp_path: Path, **figures) -> None:
    """The real config with `figures` overridden. A stub would not validate, and the
    fallback swallows its `ConfigError` (a `ValueError`), so the test would pass."""
    import json
    real = chukchi_zone_config()
    real["figures"] = {**real["figures"], **figures}
    d = tmp_path / "config"
    d.mkdir(parents=True, exist_ok=True)
    (d / "zones.json").write_text(json.dumps(real), encoding="utf-8")


def test_the_float_threshold_comes_from_the_book_config(tmp_path):
    from harness.figures import layout
    _fig_alto(tmp_path, "1-086", [
        ("fig_1-086_001", "GraphicZone", 866, 1352, 580, 1327)])
    _zones_alto(tmp_path, "1-086", 836, 2614)
    _readings(tmp_path, {})

    # A third of the measure left over, so the 580 px box floats.
    _config(tmp_path, float_min_residual=0.33)
    assert layout("1-086", tmp_path)["figures"][0]["side"] == "left"

    # A book that never wraps prose round a picture sets the threshold past 1.
    _config(tmp_path, float_min_residual=1.01)
    assert layout("1-086", tmp_path)["figures"][0]["side"] == "full"

    # And one that wraps round almost anything sets it near 0.
    _config(tmp_path, float_min_residual=0.01)
    assert layout("1-086", tmp_path)["figures"][0]["side"] == "left"


# -- the served page ----------------------------------------------------------
#
# The pictures and the reference links are in the served bytes, spliced per request,
# so a reader with no script has them.

def _serve(html: str, figs=(), refs=(), notes=()) -> dict:
    from harness.web.edition import _hang_pictures
    return _hang_pictures(
        {"html": html, "notes": [{"n": str(i + 1), "i": i + 1, "html": h}
                                 for i, h in enumerate(notes)]},
        list(figs), list(refs))


def _served(html: str, figs=(), refs=()) -> str:
    return _serve(html, figs, refs)["html"]


def _fig_row(i=0, n="2", crops=(("001", 1.0),), side="full", width=1.0):
    return {"i": i, "n": n, "why": "",
            "crops": [{"url": f"/edition/fig/1-086/{k}.png", "width": w}
                      for k, w in crops],
            "side": side, "width": width}


def _rendered(n="2", i=0) -> str:
    """What `el_figure` writes, which is what the splice has to find."""
    return (f'<figure class="figure" data-figure="{n}" data-i="{i}">'
            "<figcaption>Fig. 2. A thing.</figcaption></figure>")


def test_the_picture_is_in_the_served_html(tmp_path):
    got = _served(_rendered(), [_fig_row()])
    assert 'src=\'/edition/fig/1-086/001.png\'' in got
    assert "figure-plates" in got
    assert got.index("001.png") < got.index("<figcaption>")


def test_the_float_is_served_too(tmp_path):
    got = _served(_rendered(), [_fig_row(side="left", width=0.32)])
    assert "data-float='left'" in got
    assert "data-float-basis='geometry'" in got
    assert "width:32%" in got


def test_each_picture_of_a_group_is_served_at_its_own_width(tmp_path):
    got = _served(_rendered(), [
        _fig_row(crops=(("001", 0.17), ("002", 0.56)), width=0.79)])
    assert "width:22%" in got, "0.17/0.79 of the block"
    assert "width:71%" in got, "0.56/0.79 of the block"


def test_a_thin_float_leaves_its_caption_room_and_keeps_its_picture_thin(tmp_path):
    got = _served(_rendered(), [
        _fig_row(crops=(("001", 0.1),), side="left", width=0.1)])
    assert "style='width:20%'" in got.replace('"', "'"), "the block"
    assert "style='width:50%'" in got.replace('"', "'"), "0.1/0.2 of the block"


def test_an_unresolved_figure_is_served_as_a_gap(tmp_path):
    got = _served(_rendered(), [
        {"i": 0, "n": "2", "why": "no box in gt/fig/", "crops": []}])
    assert "figure-missing" in got and "no box in gt/fig/" in got
    assert "<img" not in got


def test_a_figure_the_join_has_no_row_for_is_left_alone(tmp_path):
    """A mismatch means one of the two sides is stale."""
    assert _served(_rendered(), [_fig_row(i=7)]) == _rendered()


def test_the_handles_are_re_emitted_off_the_tag(tmp_path):
    """`data-figure` and `data-i` stay as the renderer set them, whatever the join says."""
    got = _served(_rendered(n="87", i=3), [_fig_row(i=3, n="")])
    assert 'data-figure=\'87\'' in got and 'data-i=\'3\'' in got


def test_the_cached_record_is_not_written_through(tmp_path):
    """`stores.render` is `lru_cache`d, so splicing into its record would cache the
    placement."""
    from harness.web.edition import _hang_pictures
    doc = {"html": _rendered(), "notes": [{"n": "1", "i": 1, "html": _figref()}]}
    out = _hang_pictures(doc, [_fig_row()], [
        {"pairs": ["1-207/001"], "url": "/edition/fig/1-207/001.png",
         "label": "Fig. 87", "caption": "", "why": ""}])
    assert doc["html"] == _rendered() and out["html"] != doc["html"]
    assert doc["notes"][0]["html"] == _figref()
    assert out["notes"][0]["html"] != doc["notes"][0]["html"]


def _figref(body="3") -> str:
    return _figref_at(0, body)


def _figref_at(i: int, body: str) -> str:
    """What `el_figref` writes. `i` is the page's own handle count, which runs
    across the body and the notes together."""
    return f'<a class="figref" data-fr="{i}" tabindex="0">{body}</a>'


def test_a_resolved_reference_is_a_working_link_without_a_script(tmp_path):
    got = _served(_figref(), [], [
        {"pairs": ["1-207/001"], "url": "/edition/fig/1-207/001.png",
         "label": "Fig. 87", "caption": "Fig. 87. A knife.", "why": ""}])
    assert "href='/edition/fig/1-207/001.png'" in got
    # `fig` is the List of Illustrations' own class, so one handler serves both.
    assert "class='figref fig'" in got
    assert "data-caption='Fig. 87. A knife.'" in got
    assert ">3</a>" in got, "the words the printer set are passed through"


def test_an_unresolved_reference_is_not_a_link_at_all(tmp_path):
    got = _served(_figref(), [], [
        {"pairs": [], "url": "", "label": "", "caption": "",
         "why": "Sauer's plate, not this book's"}])
    assert "figref unresolved" in got and "href=" not in got
    assert "tabindex" not in got, "not a link, so not in the tab order"
    assert "Sauer&#39;s plate, not this book&#39;s" in got


def test_a_reference_inside_a_footnote_is_linked_too(tmp_path):
    """`el_note` holds a footnote aside for the template to set at the foot, so its
    references are not in `doc["html"]`. `1-132` prints two."""
    got = _serve(_rendered(), [_fig_row()],
                 [{"pairs": [], "url": "", "label": "", "caption": "",
                   "why": "no box in gt/fig/"},
                  {"pairs": ["1-132/001"], "url": "/edition/fig/1-132/001.png",
                   "label": "Plate XXXVI, Fig. 2", "caption": "A drum.",
                   "why": ""}],
                 notes=[_figref("XXXVI") + _figref_at(1, "2")])
    note = got["notes"][0]["html"]
    assert 'class="figref"' not in note, "no handle may be left inert"
    assert "figref unresolved" in note and "no box in gt/fig/" in note
    assert "href='/edition/fig/1-132/001.png'" in note


def test_the_handle_index_runs_across_body_and_notes(tmp_path):
    """`el_figref` counts once for the page. An index per stream would link a note's
    reference to the body's picture."""
    body = _figref("87")
    got = _serve(body, [], [
        {"pairs": ["1-207/001"], "url": "/edition/fig/1-207/001.png",
         "label": "Fig. 87", "caption": "", "why": ""},
        {"pairs": ["1-132/001"], "url": "/edition/fig/1-132/001.png",
         "label": "Fig. 88", "caption": "", "why": ""},
    ], notes=[_figref_at(1, "88")])
    assert "1-207/001.png" in got["html"] and "1-132" not in got["html"]
    assert "1-132/001.png" in got["notes"][0]["html"]


def test_a_picture_keeps_its_room_before_it_arrives(tmp_path):
    """A page that grew as its pictures came moved what a link had led to."""
    from PIL import Image

    from harness.web import stores
    crops = tmp_path / "scans" / "fig-crops"
    crops.mkdir(parents=True)
    Image.new("L", (30, 20)).save(crops / "chukchi-1-086-001.png")
    got = stores.crop("1-086", "fig_1-086_001", tmp_path, "/edition", {"n": "2"})
    assert got == {"url": "/edition/fig/1-086/001.png", "size": (30, 20), "alt": "Figure 2"}
    assert stores.crop("1-086", "fig_1-086_002", tmp_path, "/edition", {"n": "2"})["size"] is None


# -- what a picture is said to show --------------------------------------------

def _alts(html: str) -> list[tuple[str, str]]:
    from lxml import html as H
    return [(i.get("alt"), i.get("data-name")) for i in H.fromstring(html).iter("img")]


def test_a_described_picture_says_so_and_another_its_caption(tmp_path):
    from harness.tests.test_generate import ruled
    from harness.web import stores
    f = {"n": "2", "caption": "Fig. 2. Boats."}
    crop = lambda key, f=f: stores.crop("1-086", f"fig_1-086_{key}", tmp_path, "/edition", f)
    assert crop("001")["alt"] == "Fig. 2. Boats."
    assert crop("001", {"n": "2", "caption": ""})["alt"] == "Figure 2"
    assert crop("001", {"n": None, "caption": ""})["alt"] == "Figure"
    ruled(tmp_path, "picture_text", 'fig:chukchi-1-086/001 | A "bow" & <arrow>. | ',
          "fig:chukchi-1-086/003 | A tree. | A tree of five names.")
    assert [crop(k)["alt"] for k in ("001", "002", "003")] == [
        'A "bow" & <arrow>.', "Fig. 2. Boats.", "A tree of five names."]
    # The row is changed: nothing is served from before it.
    ruled(tmp_path, "picture_text", "fig:chukchi-1-086/001 | A bow. | ")
    assert crop("001")["alt"] == "A bow."


def test_the_description_reaches_the_page_whole_and_the_lightbox_keeps_the_name():
    row = _fig_row()
    row["crops"][0]["alt"] = 'A "bow" & <arrow>, the man\'s.'
    assert _alts(_served(_rendered(), [row])) == [('A "bow" & <arrow>, the man\'s.', "Figure 2")]
