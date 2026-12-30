"""`zones.validate_page`: what is an error and what is a warning.

An error cannot be true of a page keyed in this tool, and only errors set the exit
code. Every ordering rule is a warning, because the book breaks its own conventions.

Width is checked from the config alone, over every page. Position drifts within a
part and needs the raster, so it waits for `--ink`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_scan
from lxml import etree

from harness import zones as zn
from harness import zones_config as zc

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"

# The synthetic page's ink runs here, so the anchor has something real to measure.
# Corrected by the config's calibration pads, it yields the column below.
INK0, INK1 = 739, 2489
V0 = INK0 - 17  # ink_pad_left
V1 = V0 + 1778  # part 1's measure
# A page of body lines through the anchor band, so a page is anchorable by default.
BODY = [(y, y + 32) for y in range(600, 3300, 60)]


def cfg_for(_tmp_path: Path | None = None) -> dict:
    """The shipped config, so these tests bind the numbers actually in use."""
    return zc.load_config(PROJECT)


def make_scan(
    tmp_path: Path, ref: str = "1-048", size: tuple[int, int] = (2824, 3897), ink=BODY
):
    """A page of black bars standing in for lines of type. The column is measured off
    the ink, so a blank sheet would exercise only the fallback."""
    write_scan(tmp_path, ref, size,
               ink=tuple((INK0, y0, INK1, y1) for y0, y1 in ink))


def zone(label, y0, y1, x0=V0, x1=V1):
    return {"label": label, "x0": x0, "y0": y0, "x1": x1, "y1": y1}


def covering():
    """Zones that account for every bar `make_scan` drew."""
    return [
        zone("RunningTitleZone", 400, 460),
        zone("MainZone-Continued", 560, 1500),
        zone("MainZone-P", 1500, 3340),
    ]


def rules(items):
    return sorted({i["rule"] for i in items})


# ------------------------------------------------------------- the anchor


def test_the_column_is_measured_off_the_page(tmp_path):
    """The measure is configured; the position is read from the page."""
    make_scan(tmp_path)
    m = zn.measure_columns("1-048", tmp_path, cfg_for())
    assert m["measured"] is True and m["source"] == "ink"
    assert m["columns"] == [{"x0": V0, "x1": V1}]


def test_the_same_page_shifted_anchors_to_where_it_moved(tmp_path):
    """Scan registration drifts within a part, and the anchor follows it."""
    from PIL import Image, ImageDraw

    d = tmp_path / "scans"
    d.mkdir(parents=True, exist_ok=True)
    im = Image.new("L", (2824, 3897), 255)
    dr = ImageDraw.Draw(im)
    for y0, y1 in BODY:
        dr.rectangle([INK0 + 200, y0, INK1 + 200, y1], fill=0)
    im.save(d / "chukchi-1-048.png")
    assert (
        zn.measure_columns("1-048", tmp_path, cfg_for())["columns"][0]["x0"] == V0 + 200
    )


def test_a_margin_mark_does_not_move_the_anchor(tmp_path):
    """`1-033`'s left margin carries a long stroke denser than any column of type on
    the page. Width tells them apart: the mark is a narrow run, the text a wide one."""
    from PIL import Image, ImageDraw

    d = tmp_path / "scans"
    d.mkdir(parents=True, exist_ok=True)
    im = Image.new("L", (2824, 3897), 255)
    dr = ImageDraw.Draw(im)
    for y0, y1 in BODY:
        dr.rectangle([INK0, y0, INK1, y1], fill=0)
    # A dense mark, far denser than any text column, well left of the measure.
    dr.rectangle([INK0 - 340, 700, INK0 - 330, 3200], fill=0)
    im.save(d / "chukchi-1-048.png")
    m = zn.measure_frame("1-048", tmp_path, cfg_for())
    assert m["columns"] == [{"x0": V0, "x1": V1}]
    assert m["runs_rejected"] == 1


def test_a_sparse_page_anchors_on_its_span_not_one_run(tmp_path):
    """`1-022`, a chapter opening, has no single run as wide as the measure, but its
    runs together span it."""
    from PIL import Image, ImageDraw

    d = tmp_path / "scans"
    d.mkdir(parents=True, exist_ok=True)
    im = Image.new("L", (2824, 3897), 255)
    dr = ImageDraw.Draw(im)
    # Three short, separated blocks spanning the measure.
    for x0, x1 in ((INK0, INK0 + 300), (INK0 + 700, INK0 + 1100), (INK1 - 200, INK1)):
        for y0, y1 in BODY[:12]:
            dr.rectangle([x0, y0, x1, y1], fill=0)
    im.save(d / "chukchi-1-048.png")
    m = zn.measure_frame("1-048", tmp_path, cfg_for())
    assert m["measured"] is True and m["source"] == "ink"
    assert m["columns"] == [{"x0": V0, "x1": V1}]


def test_too_little_ink_falls_back_and_says_so(tmp_path):
    """An 80 px run against a 1778 px measure, as on 1-330."""
    make_scan(tmp_path, ink=[(1500, 1540)])
    from PIL import Image, ImageDraw

    im = Image.new("L", (2824, 3897), 255)
    ImageDraw.Draw(im).rectangle([1400, 1500, 1480, 1540], fill=0)
    im.save(tmp_path / "scans" / "chukchi-1-048.png")
    cfg = cfg_for()
    m = zn.measure_columns("1-048", tmp_path, cfg)
    assert m["measured"] is False and m["source"] == "fallback"
    # Read from the config: the number may move, and this test is about the refusal.
    assert (m["columns"][0]["x0"]
            == cfg["columns"]["parts"]["1"]["fallback_x0"])


@pytest.mark.parametrize("ink0, ink1", [
    (INK0 - 70, INK1),    # 1-137: a photograph runs past the measure on the left
    (INK0 + 280, INK1 - 300),  # 1-248: short of the measure on both sides
    (INK0 + 110, INK1),   # 2-198: a figure hides the left edge
])
def test_ink_of_another_width_bounds_the_column(tmp_path, ink0, ink1):
    """The two edges name different columns, so a zone at or between them stands, and
    one outside them is still an error."""
    write_scan(tmp_path, "1-048", (2824, 3897),
               ink=tuple((ink0, y0, ink1, y1) for y0, y1 in BODY))
    windows = zn.page_windows("1-048", tmp_path, cfg_for())
    lo, hi = windows[0]["x0_range"]
    tol = cfg_for()["width_tolerance_px"]
    assert zn._position_error(zone("MainZone-P", 600, 700), windows, tol) is None
    for x0 in (lo - tol - 5, hi + tol + 5):
        z = zone("MainZone-P", 600, 700, x0=x0, x1=x0 + V1 - V0)
        assert zn._position_error(z, windows, tol) is not None


def test_ink_as_wide_as_the_measure_leaves_no_range(tmp_path):
    make_scan(tmp_path)
    assert "x0_range" not in zn.page_windows("1-048", tmp_path, cfg_for())[0]


def test_a_blank_page_falls_back_rather_than_raising(tmp_path):
    make_scan(tmp_path, ink=[])
    assert zn.measure_columns("1-048", tmp_path, cfg_for())["measured"] is False


def test_the_content_band_crops_the_blank_margins(tmp_path):
    make_scan(tmp_path)
    c = zn.measure_frame("1-048", tmp_path, cfg_for())["content"]
    pad = cfg_for()["view"]["content_pad_px"]
    assert c["y0"] == BODY[0][0] - pad
    assert c["y1"] == BODY[-1][1] + pad
    assert c["y1"] - c["y0"] < 3897


def test_the_content_band_is_clamped_to_the_leaf(tmp_path):
    make_scan(tmp_path, ink=[(0, 3896)])
    c = zn.measure_frame("1-048", tmp_path, cfg_for())["content"]
    assert c["y0"] == 0 and c["y1"] == 3897


def test_a_speck_in_the_margin_does_not_stretch_the_band(tmp_path):
    """A run of consecutive inked rows is required."""
    from PIL import Image, ImageDraw

    d = tmp_path / "scans"
    d.mkdir(parents=True, exist_ok=True)
    im = Image.new("L", (2824, 3897), 255)
    dr = ImageDraw.Draw(im)
    dr.rectangle([1400, 200, 1600, 201], fill=0)  # one-row speck, high up
    for y0, y1 in BODY:
        dr.rectangle([INK0, y0, INK1, y1], fill=0)
    im.save(d / "chukchi-1-048.png")
    c = zn.measure_frame("1-048", tmp_path, cfg_for())["content"]
    assert c["y0"] > 400


def test_a_blank_page_keeps_the_whole_leaf(tmp_path):
    make_scan(tmp_path, ink=[])
    c = zn.measure_frame("1-048", tmp_path, cfg_for())["content"]
    assert (c["y0"], c["y1"]) == (0, 3897)


def test_an_override_replaces_the_measurement_entirely(tmp_path):
    make_scan(tmp_path, "3-005", (2481, 3508))
    cfg = cfg_for()
    cfg["columns"]["overrides"]["3-005"] = {
        "columns": [{"x0": 310, "x1": 1180}, {"x0": 1240, "x1": 2109}]
    }
    m = zn.measure_columns("3-005", tmp_path, cfg)
    assert m["source"] == "override" and len(m["columns"]) == 2


# ------------------------------------------------------------- clean pages


def test_a_well_formed_page_is_clean(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for())
    assert r["errors"] == [] and r["warnings"] == []
    assert r["zones"] == 3 and r["split"] == "train"


def test_a_page_never_keyed_reports_nothing_and_says_so(tmp_path):
    make_scan(tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for())
    assert r["keyed"] is False and r["zones"] == 0
    assert r["errors"] == [] and r["warnings"] == []


def test_a_ruled_empty_leaf_is_keyed_and_clean(tmp_path):
    """A plate holds no zone file, and `keyed` still says a human has been through."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [], tmp_path, split="plate")
    assert zn.has_zones("1-048", tmp_path) is False
    r = zn.validate_page("1-048", tmp_path, cfg_for())
    assert r["keyed"] is True and r["errors"] == [] and r["warnings"] == []


def test_an_empty_text_page_cannot_be_saved(tmp_path):
    """It would count as keyed while recording nothing."""
    make_scan(tmp_path)
    with pytest.raises(ValueError, match="no zones"):
        zn.save_zones("1-048", [], tmp_path)
    assert zn.has_zones("1-048", tmp_path) is False


def test_clearing_a_kept_page_is_refused_too(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    with pytest.raises(ValueError, match="no zones"):
        zn.save_zones("1-048", [], tmp_path)
    assert len(zn.read_zones("1-048", tmp_path)) == 3


def test_saying_what_the_leaf_is_is_how_an_empty_page_is_saved(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", [], tmp_path, split="blank")
    assert zn.load_splits(tmp_path) == {"1-048": "blank"}


def test_the_refusal_names_the_kinds_it_would_accept(tmp_path):
    make_scan(tmp_path)
    with pytest.raises(ValueError, match="plate, blank, cover, map, apparatus"):
        zn.save_zones("1-048", [], tmp_path)


def test_an_empty_page_already_in_the_store_is_an_error(tmp_path):
    """The refusal guards only saves; such a file can still arrive by hand, and is
    built by hand here."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    zn.alto_for("1-048", tmp_path).write_bytes(
        etree.tostring(zn.build_alto("1-048", [], zn.raster_size("1-048", tmp_path)),
                       xml_declaration=True, encoding="UTF-8"))
    zn.set_split("1-048", "train", tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)
    assert "empty-page" in rules(r["errors"])


# ------------------------------------------------------------------- errors


def test_wrong_width_is_caught_without_reading_the_raster(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-P", 600, 900, x0=100, x1=1200)], tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)
    assert rules(r["errors"]) == ["column-width"]


def test_right_width_in_the_wrong_place_needs_the_raster(tmp_path):
    make_scan(tmp_path)
    zn.save_zones(
        "1-048", [zone("MainZone-P", 600, 900, x0=V0 + 300, x1=V1 + 300)], tmp_path
    )
    assert zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"] == []
    assert "column-position" in rules(
        zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)["errors"]
    )


def test_width_within_tolerance_is_accepted(tmp_path):
    make_scan(tmp_path)
    cfg = cfg_for()
    off = cfg["width_tolerance_px"] - 1
    zn.save_zones("1-048", [zone("MainZone-P", 600, 900, x0=V0, x1=V1 + off)], tmp_path)
    assert zn.validate_page("1-048", tmp_path, cfg, ink=False)["errors"] == []


def test_too_short_a_zone_is_an_error(tmp_path):
    """A stray double-click makes a few-pixel band."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-P", 600, 605)], tmp_path)
    assert "min-height" in rules(
        zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"]
    )


def test_overlapping_zones_are_an_error(tmp_path):
    make_scan(tmp_path)
    zn.save_zones(
        "1-048",
        [zone("MainZone-P", 600, 900), zone("MainZone-Continued", 850, 1400)],
        tmp_path,
    )
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)
    assert rules(r["errors"]) == ["overlap"]
    assert "50 px" in r["errors"][0]["detail"]


def test_shared_boundaries_are_not_an_overlap(tmp_path):
    """Chain mode makes the next zone's top exactly the last one's bottom."""
    make_scan(tmp_path)
    zn.save_zones(
        "1-048",
        [zone("MainZone-P", 600, 900), zone("MainZone-Continued", 900, 1400)],
        tmp_path,
    )
    assert zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"] == []


def test_side_by_side_columns_do_not_overlap(tmp_path):
    """Overlap is tested on both axes."""
    make_scan(tmp_path, "3-005", (2481, 3508))
    cfg = cfg_for()
    cfg["columns"]["overrides"]["3-005"] = {
        "columns": [{"x0": 310, "x1": 1180}, {"x0": 1240, "x1": 2109}]
    }
    zn.save_zones(
        "3-005",
        [
            zone("MainZone-P", 600, 3000, x0=310, x1=1180),
            zone("MainZone-P", 600, 3000, x0=1240, x1=2109),
        ],
        tmp_path,
    )
    assert zn.validate_page("3-005", tmp_path, cfg, ink=False)["errors"] == []


def test_an_override_column_is_not_measured_against_the_part_measure(tmp_path):
    make_scan(tmp_path, "3-005", (2481, 3508))
    cfg = cfg_for()
    cfg["columns"]["overrides"]["3-005"] = {
        "columns": [{"x0": 310, "x1": 1180}, {"x0": 1240, "x1": 2109}]
    }
    zn.save_zones("3-005", [zone("MainZone-P", 600, 3000, x0=310, x1=1180)], tmp_path)
    assert "column-width" not in rules(
        zn.validate_page("3-005", tmp_path, cfg, ink=False)["errors"]
    )


def test_undeclared_label_is_an_error_not_a_warning(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-Invented", 600, 900)], tmp_path)
    assert "unknown-label" in rules(
        zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"]
    )


def test_zone_running_off_the_page_is_an_error(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-P", 3000, 4200)], tmp_path)
    assert "off-page" in rules(
        zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"]
    )


def test_a_non_rectangular_polygon_is_an_error(tmp_path):
    """This tool never writes one; a hand edit or an eScriptorium round trip can."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-P", 600, 900)], tmp_path)
    p = zn.alto_for("1-048", tmp_path)
    tree = etree.parse(str(p))
    tree.find(".//{*}Polygon").set("POINTS", f"{V0} 600 {V1} 620 {V1} 900 {V0} 880")
    tree.write(str(p), xml_declaration=True, encoding="UTF-8")
    assert "not-a-rectangle" in rules(
        zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"]
    )


# ----------------------------------------------------------------- warnings


def test_an_exempt_page_is_not_judged_by_text_page_rules(tmp_path):
    make_scan(tmp_path)
    zn.save_zones(
        "1-048",
        [zone("MarginTextZone-Notes", 600, 900), zone("RunningTitleZone", 1000, 1090)],
        tmp_path,
        split="plate",
    )
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    assert r["split"] == "plate"
    assert r["warnings"] == [] and r["uncovered"] == []


def test_a_ruled_leaf_holding_zones_is_itself_the_error(tmp_path):
    """Ruling a leaf through `save_zones` clears both stores, so the finding is that
    the file exists, whatever its zones look like."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-P", 600, 900, x0=100, x1=1200)], tmp_path)
    zn.set_split("1-048", "plate", tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)
    assert "exempt-holds-zones" in rules(r["errors"])
    # And re-saving the ruling is the remedy the message names.
    zn.save_zones("1-048", [], tmp_path, split="plate")
    assert zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["errors"] == []


def test_order_violation_is_a_warning_never_an_error(tmp_path):
    make_scan(tmp_path)
    zn.save_zones(
        "1-048",
        [
            zone("RunningTitleZone", 400, 460),
            zone("MarginTextZone-Notes", 560, 900),
            zone("MainZone-P", 1000, 3340),
        ],
        tmp_path,
    )
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)
    assert r["errors"] == []
    assert "rank-monotone" in rules(r["warnings"])


def test_exempted_warning_is_flagged_not_hidden(tmp_path):
    make_scan(tmp_path)
    zn.save_zones(
        "1-048",
        [
            zone("RunningTitleZone", 400, 460),
            zone("MarginTextZone-Notes", 560, 900),
            zone("MainZone-P", 1000, 3340),
        ],
        tmp_path,
        exempt=["rank-monotone"],
    )
    got = [
        w
        for w in zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)["warnings"]
        if w["rule"] == "rank-monotone"
    ]
    assert len(got) == 1 and got[0]["exempted"] is True


def test_stale_exemption_is_reported(tmp_path):
    """The page was fixed; the exemption outliving it would hide the next one."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path, exempt=["rank-monotone"])
    assert "stale-exemption" in rules(
        zn.validate_page("1-048", tmp_path, cfg_for())["warnings"]
    )


def test_unimplemented_rule_id_in_config_is_reported(tmp_path):
    """`order_warnings` ignores a rule it does not implement; this is where a typo
    shows."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    cfg = cfg_for()
    cfg["order_rules"] = cfg["order_rules"] + [{"id": "titl-first", "severity": "warn"}]
    r = zn.validate_page("1-048", tmp_path, cfg)
    assert "unknown-rule" in rules(r["warnings"]) and r["errors"] == []


# -------------------------------------------------------------- uncovered ink


def test_ink_no_zone_covers_is_warned(tmp_path):
    """A dropped zone is invisible to every check that reads only the file."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-Continued", 560, 1500)], tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    assert "uncovered-ink" in rules(r["warnings"]) and r["uncovered"]


def test_ink_a_zone_covers_is_silent(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    assert "uncovered-ink" not in rules(r["warnings"])


def test_lines_of_one_missing_region_merge_into_one_finding(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-Continued", 560, 1500)], tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    assert len(r["uncovered"]) == 1
    assert r["uncovered"][0]["bands"] > 5
    assert "rows of ink" in r["warnings"][0]["detail"]


def test_a_lone_band_between_covered_zones_stays_its_own_finding(tmp_path):
    """The 24 px band stands for `3-005`'s centred `AFFINITY.`, a dropped line 23 px
    high."""
    make_scan(tmp_path, ink=[(600, 632), (1500, 1532), (2600, 2624), (3200, 3232)])
    zn.save_zones(
        "1-048",
        [
            zone("MainZone-P", 560, 1400),
            zone("MainZone-Continued", 1700, 2500),
            zone("MainZone-Other", 3100, 3300),
        ],
        tmp_path,
    )
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    assert len(r["uncovered"]) == 2
    assert all(b["bands"] == 1 for b in r["uncovered"])


def test_a_band_can_be_ruled_not_type_with_a_reason(tmp_path):
    """Smudges, gutter blobs and offset from the facing page are ink but not print."""
    make_scan(tmp_path, ink=BODY + [(3500, 3560)])
    zn.save_zones("1-048", [zone("MainZone-P", 560, 3340)], tmp_path)
    b = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)["uncovered"][0]
    zn.set_ink_exempt(
        "1-048",
        [{"y0": b["vpos"], "y1": b["vpos"] + b["height"], "note": "scanner smudge"}],
        tmp_path,
    )
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    w = [x for x in r["warnings"] if x["rule"] == "uncovered-ink"][0]
    assert w["exempted"] is True and "scanner smudge" in w["detail"]
    # Listed, never hidden.
    assert len(r["uncovered"]) == 1 and r["uncovered"][0]["note"] == "scanner smudge"


def test_a_ruling_without_a_reason_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no reason"):
        zn.set_ink_exempt("1-048", [{"y0": 10, "y1": 20, "note": "   "}], tmp_path)


def test_a_ruling_covers_its_own_band_and_not_the_page(tmp_path):
    """Exempting the page would hide the next dropped zone on it."""
    make_scan(tmp_path, ink=BODY + [(3480, 3520), (3600, 3640)])
    zn.save_zones("1-048", [zone("MainZone-P", 560, 3340)], tmp_path)
    zn.set_ink_exempt(
        "1-048", [{"y0": 3470, "y1": 3530, "note": "gutter blob"}], tmp_path
    )
    got = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)["uncovered"]
    assert [b["exempted"] for b in got] == [True, False]


def test_a_ruling_that_matches_nothing_is_reported(tmp_path):
    """As when the page is re-keyed or the band moves."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    zn.set_ink_exempt("1-048", [{"y0": 10, "y1": 20, "note": "gone"}], tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    assert "stale-ink-exemption" in rules(r["warnings"])


def test_rulings_round_trip_and_clear(tmp_path):
    zn.set_ink_exempt("1-048", [{"y0": 30, "y1": 10, "note": "offset"}], tmp_path)
    got = zn.load_ink_exempt(tmp_path)["1-048"][0]
    assert (got["y0"], got["y1"]) == (10, 30)  # normalized
    zn.set_ink_exempt("1-048", [], tmp_path)
    assert zn.load_ink_exempt(tmp_path) == {}


def test_ink_check_can_be_skipped(tmp_path):
    """The raster read is the slow part, so the sweep opts out."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-Continued", 560, 1500)], tmp_path)
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=False)
    assert r["ink_checked"] is False and r["uncovered"] == []


# ------------------------------------------------------------------ corpus


def test_corpus_rows_have_one_fixed_key_set(tmp_path):
    """TOON falls back to its verbose nested form when rows differ in keys."""
    for ref in ("1-048", "1-151"):
        make_scan(tmp_path, ref)
        zn.save_zones(ref, covering(), tmp_path)
    summary, rows = zn.validate_corpus(tmp_path, cfg_for())
    assert len(rows) == 2
    assert len({frozenset(r) for r in rows}) == 1
    assert all(isinstance(v, (str, int)) for r in rows for v in r.values())
    assert summary["pages"] == 2 and summary["train"] == 2 and summary["errors"] == 0


def test_corpus_reports_a_ref_in_both_lists(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    (zn.zone_dir(tmp_path) / zn.EVAL_LST).write_text("chukchi-1-048.xml\n")
    summary, _ = zn.validate_corpus(tmp_path, cfg_for())
    assert summary["in_both_lists"] == "chukchi-1-048.xml"


# --------------------------------------------------------- the ink verdict
#
# `record_ink` reduces the full finding to the states the page list draws, and caches
# it. A page whose bands are all excused reads `ruled`, not `clean`, or a wrong call in
# `_ink_exempt.json` would be invisible.


def verdict(tmp_path):
    r = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)
    return zn.record_ink("1-048", r, tmp_path)


def test_a_page_with_unaccounted_ink_reads_as_ink(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-Continued", 560, 1500)], tmp_path)
    r = verdict(tmp_path)
    assert r["state"] == "ink" and r["bands"] >= 1 and "y=" in r["note"]


def test_a_covered_page_reads_as_clean(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    r = verdict(tmp_path)
    assert r["state"] == "clean" and r["bands"] == 0


def test_a_ruled_band_reads_as_ruled_and_keeps_its_reason(tmp_path):
    make_scan(tmp_path, ink=BODY + [(3500, 3560)])
    zn.save_zones("1-048", [zone("MainZone-P", 560, 3340)], tmp_path)
    b = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)["uncovered"][0]
    zn.set_ink_exempt(
        "1-048",
        [{"y0": b["vpos"], "y1": b["vpos"] + b["height"], "note": "gutter blob"}],
        tmp_path,
    )
    r = verdict(tmp_path)
    assert r["state"] == "ruled" and r["ruled"] == 1 and r["bands"] == 0
    assert "gutter blob" in r["note"]


def test_an_unkeyed_page_is_skipped_rather_than_called_clean(tmp_path):
    make_scan(tmp_path)
    assert verdict(tmp_path)["state"] == "skip"


def test_a_page_ruled_not_a_text_page_is_skipped(tmp_path):
    """Uncovered ink on a plate is the plate."""
    make_scan(tmp_path)
    zn.save_zones("1-048", [zone("MainZone-Other", 560, 1500)], tmp_path)
    zn.set_split("1-048", "plate", tmp_path)
    assert verdict(tmp_path)["state"] == "skip"


def test_an_exemption_matching_nothing_is_reported_as_stale(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    zn.set_ink_exempt("1-048", [{"y0": 3500, "y1": 3560, "note": "smudge"}], tmp_path)
    r = verdict(tmp_path)
    assert r["stale"] == 1 and r["state"] == "clean"


# ------------------------------------------------------------- the cache


def test_a_recorded_verdict_is_read_back(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    verdict(tmp_path)
    assert zn.cached_ink("1-048", tmp_path)["state"] == "clean"


def test_a_page_never_checked_has_no_verdict(tmp_path):
    """None, which the list draws as `?`, not as clean."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    assert zn.cached_ink("1-048", tmp_path) is None


def test_rekeying_the_page_discards_the_verdict(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    verdict(tmp_path)
    zn.save_zones(
        "1-048", [zone("MainZone-Continued", 560, 1500)], tmp_path, stamp="later"
    )
    assert zn.cached_ink("1-048", tmp_path) is None


def test_ruling_a_band_discards_the_verdict_too(tmp_path):
    """`_ink_exempt.json` is written without touching the ALTO, so the verdict's stamp
    includes its mtime."""
    make_scan(tmp_path, ink=BODY + [(3500, 3560)])
    zn.save_zones("1-048", [zone("MainZone-P", 560, 3340)], tmp_path)
    verdict(tmp_path)
    b = zn.validate_page("1-048", tmp_path, cfg_for(), ink=True)["uncovered"][0]
    zn.set_ink_exempt(
        "1-048",
        [{"y0": b["vpos"], "y1": b["vpos"] + b["height"], "note": "smudge"}],
        tmp_path,
    )
    assert zn.cached_ink("1-048", tmp_path) is None


def test_the_ink_sweep_fills_the_cache(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    zn.validate_corpus(tmp_path, cfg_for(), ink=True)
    assert zn.cached_ink("1-048", tmp_path)["state"] == "clean"


def test_a_sweep_without_the_raster_records_nothing(tmp_path):
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    zn.validate_corpus(tmp_path, cfg_for(), ink=False)
    assert zn.cached_ink("1-048", tmp_path) is None


def test_batched_and_per_page_recording_write_the_same_file(tmp_path):
    """`record_ink_many`, the sweep's writer, leaves the file `record_ink` would."""
    make_scan(tmp_path)
    make_scan(tmp_path, ref="1-049")
    zn.save_zones("1-048", covering(), tmp_path)
    zn.save_zones("1-049", [zone("MainZone-Continued", 560, 1500)], tmp_path)
    reports = [(r, zn.validate_page(r, tmp_path, cfg_for(), ink=True))
               for r in ("1-048", "1-049")]
    cache = zn.zone_dir(tmp_path) / zn.INK_CACHE_JSON

    for ref, rep in reports:
        zn.record_ink(ref, rep, tmp_path)
    one_at_a_time = cache.read_text(encoding="utf-8")

    cache.unlink()
    zn.record_ink_many(reports, tmp_path)
    assert cache.read_text(encoding="utf-8") == one_at_a_time
    assert {r["ref"]: r["state"] for r in zn.record_ink_many(reports, tmp_path)} == {
        "1-048": "clean", "1-049": "ink"}


# ------------------------------------------------- exempt => no zones


def test_ruling_a_leaf_clears_both_stores(tmp_path):
    """A page keyed and then ruled a plate keeps neither its zones nor the segmenter's
    guess at them. The ruling is the record."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    mz = zn.alto_for("1-048", tmp_path, zn.MZDIR)
    mz.parent.mkdir(parents=True, exist_ok=True)
    mz.write_bytes(zn.alto_for("1-048", tmp_path).read_bytes())

    res = zn.save_zones("1-048", covering(), tmp_path, split="plate")

    assert res["cleared"] == "gt/zones mz/zones"
    assert res["dropped"] == len(covering()) and res["zones"] == 0
    assert zn.has_zones("1-048", tmp_path) is False
    assert zn.has_zones("1-048", tmp_path, zn.MZDIR) is False
    # The ruling survives, and it is what keeps the page settled.
    assert zn.load_splits(tmp_path).get("1-048") == "plate"
    assert zn.keyed("1-048", tmp_path) is True


def test_a_leaf_ruled_with_nothing_to_clear_says_so(tmp_path):
    """The ordinary case: a leaf ruled on a page nobody keyed."""
    make_scan(tmp_path)
    res = zn.save_zones("1-048", [], tmp_path, split="blank")
    assert res["cleared"] == "" and res["dropped"] == 0
    assert zn.keyed("1-048", tmp_path) is True


def test_clearing_keeps_a_prev_of_what_it_deleted(tmp_path):
    """What it deletes may not be committed yet."""
    make_scan(tmp_path)
    zn.save_zones("1-048", covering(), tmp_path)
    zn.save_zones("1-048", [], tmp_path, split="plate")
    prev = zn.alto_for("1-048", tmp_path).with_suffix(".xml.prev")
    assert prev.exists()
    assert len(list(etree.parse(str(prev)).iter("{*}TextBlock"))) == len(covering())


def test_keyed_and_has_zones_are_different_questions(tmp_path):
    """`has_zones` asks about the file; `keyed` asks whether a human has been through,
    which a ruling answers too."""
    make_scan(tmp_path)
    assert zn.keyed("1-048", tmp_path) is False
    assert zn.has_zones("1-048", tmp_path) is False

    zn.save_zones("1-048", [], tmp_path, split="plate")
    assert zn.keyed("1-048", tmp_path) is True
    assert zn.has_zones("1-048", tmp_path) is False


def test_a_ruled_leaf_is_on_the_settled_list_though_it_holds_no_file(tmp_path):
    """`zone_refs` is the store census; `settled_refs` is the worklist. A sweep or page
    list built on the census drops every plate."""
    make_scan(tmp_path)
    make_scan(tmp_path, "1-049")
    zn.save_zones("1-048", covering(), tmp_path)
    zn.save_zones("1-049", [], tmp_path, split="plate")

    assert zn.zone_refs(tmp_path) == ["1-048"]
    assert zn.settled_refs(tmp_path) == ["1-048", "1-049"]
    # The sweep reports both, the ruled leaf under its kind.
    summary, rows = zn.validate_corpus(tmp_path, cfg_for())
    assert [r["ref"] for r in rows] == ["1-048", "1-049"]
    assert [r["split"] for r in rows] == ["train", "plate"]
    assert summary["keyed"] == 2 and summary["todo"] == 0
