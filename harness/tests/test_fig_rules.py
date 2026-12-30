"""What the figure track refuses, and what it merely doubts.

An error is mechanical: no configuration could sensibly permit it. A warning is a claim
about this book; it is configured, exemptable, and never gates. `captions-lte-figures`
is one: true of Bogoras, false of a book that sets two captions under one plate. Its JS
copy is checked in `test_zones_ui.py`.
"""
from __future__ import annotations

from pathlib import Path

from conftest import write_scan

from harness import figures as F
from harness import zones_config as zc

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
CFG = zc.load_config(PROJECT)

G, D = F.GRAPHIC, F.FIGDESC


def _page(root: Path, blocks: list[dict], ref: str = "1-191") -> dict:
    write_scan(root, ref, size=(2824, 3897))
    F.save_figs(ref, blocks, root)
    return F.validate_fig_page(ref, root, CFG)


def _box(label, x0, y0, x1, y1, **kw):
    return {"label": label, "x0": x0, "y0": y0, "x1": x1, "y1": y1, **kw}


# --- the count rule ----------------------------------------------------------
#
# These carry real geometry, because a stub with no size trips `tiny-picture`.

def _blk(label, n=0):
    """One well-formed block, stacked so no two ever overlap."""
    return {"id": f"fig_1-037_{n:03d}", "label": label,
            "hpos": 400, "vpos": 500 + n * 700, "width": 1600, "height": 600}


def test_a_caption_for_every_picture_is_silent():
    assert zc.fig_warnings(CFG, [_blk(G, 1), _blk(D, 2)]) == []


def test_more_pictures_than_captions_is_silent():
    """Some pictures in this book carry no caption at all."""
    assert zc.fig_warnings(CFG, [_blk(G, 1), _blk(G, 2), _blk(D, 3)]) == []


def test_more_captions_than_pictures_warns():
    out = zc.fig_warnings(CFG, [_blk(G, 1), _blk(D, 2), _blk(D, 3)])
    assert [w["rule"] for w in out] == ["captions-lte-figures"]
    assert "2 captions to 1 picture" in out[0]["detail"]


def test_an_exempted_rule_still_reports_flagged():
    """Suppressed outright, an exemption would look like a clean page."""
    out = zc.fig_warnings(CFG, [_blk(D, 1)], ["captions-lte-figures"])
    assert len(out) == 1 and out[0]["exempted"] is True


def test_a_rule_the_config_does_not_enable_does_not_fire():
    cfg = {**CFG, "figures": {**CFG["figures"], "rules": []}}
    assert zc.fig_warnings(cfg, [{"label": D}, {"label": D}]) == []


# --- the mechanical errors ---------------------------------------------------

def test_a_clean_page_gates_open(tmp_path):
    out = _page(tmp_path, [_box(G, 400, 900, 2200, 2500),
                           _box(D, 400, 2530, 2200, 2640)])
    assert out["errors"] == [] and out["warnings"] == []
    assert (out["figures"], out["captions"]) == (1, 1)


def test_a_box_off_the_raster_is_an_error(tmp_path):
    out = _page(tmp_path, [_box(G, 400, 900, 3000, 2500)])
    assert "off-raster" in [e["rule"] for e in out["errors"]]


def test_a_tiny_box_warns_rather_than_gating(tmp_path):
    """Nothing forbids a small picture, but at this size it is likely dirt."""
    out = _page(tmp_path, [_box(G, 400, 900, 414, 938)])
    assert out["errors"] == []
    assert [w["rule"] for w in out["warnings"]] == ["tiny-picture"]


def test_two_overlapping_pictures_warn_rather_than_gating(tmp_path):
    """Unlike zones, figures are freely placed: an inset sits inside its frame, and two
    pictures on a plate may graze, as on `1-189` and `1-334`."""
    out = _page(tmp_path, [_box(G, 400, 900, 2200, 2500),
                           _box(G, 500, 1000, 2100, 2400)])
    assert out["errors"] == []
    assert [w["rule"] for w in out["warnings"]] == ["picture-overlap"]


def test_a_caption_overlapping_its_picture_is_not_even_a_warning(tmp_path):
    """Several captions in this book are set within the picture's own frame."""
    out = _page(tmp_path, [_box(G, 400, 900, 2200, 2500),
                           _box(D, 500, 2300, 2100, 2450)])
    assert out["errors"] == [] and out["warnings"] == []


def test_a_non_rectangular_polygon_is_an_error(tmp_path):
    """Every reader takes the bbox, so a polygon that disagrees with it is a claim
    nothing reads."""
    write_scan(tmp_path, "1-191", size=(2824, 3897))
    F.save_figs("1-191", [_box(G, 400, 900, 2200, 2500)], tmp_path)
    p = F.alto_for("1-191", tmp_path)
    p.write_text(p.read_text().replace(
        "400 900 2200 900 2200 2500 400 2500",
        "400 900 2200 890 2200 2500 400 2490"), encoding="utf-8")
    out = F.validate_fig_page("1-191", tmp_path, CFG)
    assert [e["rule"] for e in out["errors"]] == ["not-a-rectangle"]


def test_an_exemption_naming_no_rule_is_an_error(tmp_path):
    """A typo in an exemption id would otherwise silently excuse nothing."""
    write_scan(tmp_path, "1-191", size=(2824, 3897))
    F.save_figs("1-191", [_box(G, 400, 900, 2200, 2500)], tmp_path,
                rules={"captions-lte-figure": "a typo for the real rule id"})
    out = F.validate_fig_page("1-191", tmp_path, CFG)
    assert [e["rule"] for e in out["errors"]] == ["unknown-exemption"]


def test_an_unkeyed_page_is_reported_not_errored(tmp_path):
    """Most pages have no figure ALTO."""
    write_scan(tmp_path, "1-048", size=(2824, 3897))
    out = F.validate_fig_page("1-048", tmp_path, CFG)
    assert out["keyed"] is False and out["errors"] == [] and out["blocks"] == 0
