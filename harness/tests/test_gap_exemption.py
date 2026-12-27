"""A band a human ruled carries that ruling into `reading gaps`, from its own layer.

`zones check --ink` finds ink inside no zone, a defect in the zoning; `reading gaps` finds
ink inside no line, a dropped line. Each has an exemption file, and authority runs
downstream only: a line ruling settles any band, a zone ruling only a band outside every
zone. The line layer has to reach everything because the checks do not see the same ink:
`zones.uncovered_ink` masks coverage by row and `line_gaps` by box, so a band beside a
zone is visible only here (`1-034`).

A ruled band is flagged and still reported, never dropped.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.lines import line_gaps

ZONE_NS = "http://www.loc.gov/standards/alto/ns-v4#"
ALTO_NS = ZONE_NS


def _page(tmp_path: Path, ref: str = "1-048") -> Path:
    """A minimal ALTO with one line, and a raster with a black bar well below it: exactly
    one uncovered band."""
    from PIL import Image

    gt = tmp_path / "gt" / "ocr"
    gt.mkdir(parents=True)
    (tmp_path / "scans").mkdir()
    (tmp_path / "gt" / "fig").mkdir(parents=True)
    # `line_gaps` bounds its search by the column anchor, which reads the zone config.
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)

    w, h = 600, 800
    img = Image.new("RGB", (w, h), "white")
    for y in range(100, 130):            # the covered line
        for x in range(50, 550):
            img.putpixel((x, y), (0, 0, 0))
    for y in range(400, 430):            # the uncovered band
        for x in range(50, 550):
            img.putpixel((x, y), (0, 0, 0))
    img.save(tmp_path / "scans" / f"chukchi-{ref}.png")

    p = gt / f"chukchi-{ref}.xml"
    p.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="{ALTO_NS}">
  <Description><sourceImageInformation><fileName>chukchi-{ref}.png</fileName>
  </sourceImageInformation></Description>
  <Layout><Page ID="p1" WIDTH="{w}" HEIGHT="{h}" PHYSICAL_IMG_NR="1">
    <PrintSpace HPOS="0" VPOS="0" WIDTH="{w}" HEIGHT="{h}">
      <TextBlock ID="b1" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="30">
        <TextLine ID="l1" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="30"
                  BASELINE="50 130 550 130">
          <String CONTENT="covered" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="30"/>
        </TextLine>
      </TextBlock>
    </PrintSpace>
  </Page></Layout>
</alto>
""", encoding="utf-8")
    return p


def _exempt(tmp_path: Path, y0: int, y1: int, note: str = "scanner artifact",
            ref: str = "1-048", layer: str = "zones") -> None:
    """A ruling in one layer's file."""
    d = tmp_path / "gt" / ("lines" if layer == "lines" else "zones")
    d.mkdir(parents=True, exist_ok=True)
    (d / "_ink_exempt.json").write_text(
        json.dumps({ref: [{"y0": y0, "y1": y1, "note": note}]}),
        encoding="utf-8")


def _zoned(tmp_path: Path, y0: int, y1: int, label: str = "RunningTitleZone",
           ref: str = "1-048") -> None:
    """Put the fixture's band inside a declared zone. Without this the page has no zoning
    and every band reads as outside every zone."""
    d = tmp_path / "gt" / "zones"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<alto xmlns="{ZONE_NS}"><Layout>'
        f'<Page WIDTH="600" HEIGHT="800"><PrintSpace HPOS="0" VPOS="0" '
        f'WIDTH="600" HEIGHT="800">'
        f'<TextBlock ID="b1" TAGREFS="BT1" HPOS="40" VPOS="{y0}" WIDTH="520" '
        f'HEIGHT="{y1 - y0}"><Shape><Polygon POINTS="40 {y0} 560 {y0} 560 {y1} '
        f'40 {y1}"/></Shape></TextBlock>'
        f'</PrintSpace></Page></Layout>'
        f'<Tags><OtherTag ID="BT1" TYPE="type" LABEL="{label}" '
        f'DESCRIPTION="block type {label}"/></Tags></alto>',
        encoding="utf-8")


@pytest.fixture
def page(tmp_path):
    return tmp_path, _page(tmp_path)


@pytest.fixture
def in_zone(tmp_path):
    """The same page, with its uncovered band inside a declared zone."""
    alto = _page(tmp_path)
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    _zoned(tmp_path, band["vpos"] - 20, band["vpos"] + band["height"] + 20)
    return tmp_path, alto, band


def test_an_unexempted_band_reports_the_columns_unset(page):
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert band["exempted"] is False
    assert band["note"] == ""
    assert band["layer"] == ""


def test_an_unzoned_band_is_the_zone_layers_to_settle(page):
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert band["zone"] == ""
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5)

    ruled = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert ruled["exempted"] is True
    assert ruled["note"] == "scanner artifact"
    assert ruled["layer"] == "zones"


def test_an_exempted_band_still_reports(page):
    """Dropping the band would hide a wrong ruling for good."""
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5)

    after = line_gaps("1-048", tmp_path, "gt/ocr")
    assert len(after) == 1
    assert after[0]["vpos"] == band["vpos"]


def test_a_region_matching_nothing_leaves_the_band_alone(page):
    """Matching is on the band's midpoint, as in `zones check --ink`."""
    tmp_path, _ = page
    _exempt(tmp_path, 0, 40)
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert band["exempted"] is False
    assert band["note"] == ""


# --- the two layers, and the boundary between them -------------------------

def test_a_corrected_band_goes_quiet(in_zone):
    """A human drew a box over it. `line_gaps` must pass the root to `page_lines`, or the
    fold looks for `gt/lines/` in the wrong place and never sees the box."""
    from harness import corrections as corr
    tmp_path, _alto, band = in_zone
    corr.save_lines("1-048", [{"x0": band["hpos"], "y0": band["vpos"],
                               "x1": band["hpos"] + band["width"],
                               "y1": band["vpos"] + band["height"]}], tmp_path)
    assert line_gaps("1-048", tmp_path, "gt/ocr") == []


def test_a_band_inside_a_zone_names_it(in_zone):
    """The zone is also what makes a recovered folio a folio downstream."""
    tmp_path, _alto, _band = in_zone
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert band["zone"] == "RunningTitleZone"


def test_a_zone_ruling_does_not_settle_a_band_inside_a_zone(in_zone):
    """A zone ruling says what the zoning need not cover. Heard here, it could hide a
    folio dropped inside a `RunningTitleZone`."""
    tmp_path, _alto, band = in_zone
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            layer="zones")

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["zone"] == "RunningTitleZone"
    assert after["exempted"] is False, "a zone-level ruling settled a line-level band"
    assert after["layer"] == ""


def test_a_line_ruling_settles_a_band_inside_a_zone(in_zone):
    """A printed rule or a footnote separator, say."""
    tmp_path, _alto, band = in_zone
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            note="printed rule", layer="lines")

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["exempted"] is True
    assert after["note"] == "printed rule"
    assert after["layer"] == "lines"


def test_a_line_ruling_does_settle_a_band_outside_every_zone(page):
    """`zones edit` never offers a band beside a zone, so a ruling refused here could be
    made nowhere. Recognition is the last stage to account for the page's ink."""
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert band["zone"] == "", "the fixture stopped producing an out-of-zone band"
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            note="marginal blot", layer="lines")

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["zone"] == ""
    assert after["exempted"] is True
    assert after["layer"] == "lines"
    assert after["note"] == "marginal blot"


def test_a_ruled_band_is_not_offered_as_work(page):
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            note="offset from the facing page")

    bands = line_gaps("1-048", tmp_path, "gt/ocr")
    assert [b for b in bands if not b["exempted"]] == []
    assert bands[0]["note"] == "offset from the facing page"


# --- the two dispositions -------------------------------------------------
#
# Without `covered_by` a ruling says the ink is not type. With it, the ink is type and is
# keyed, in a line whose box is too small for it. Only the second names something the
# store can be asked about, and `covered_faults` asks.

def _covered(tmp_path: Path, y0: int, y1: int, line: int,
             note: str = "half of undersized folio line",
             ref: str = "1-048") -> None:
    d = tmp_path / "gt" / "lines"
    d.mkdir(parents=True, exist_ok=True)
    (d / "_ink_exempt.json").write_text(
        json.dumps({ref: [{"y0": y0, "y1": y1, "note": note,
                           "covered_by": line}]}), encoding="utf-8")


def _narrow_line(tmp_path: Path) -> None:
    """The fixture's line with a box over only its first fifth; the ink still runs
    50–550."""
    p = tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"
    p.write_text(p.read_text(encoding="utf-8").replace('WIDTH="500"', 'WIDTH="100"')
                 .replace("50 130 550 130", "50 130 150 130"), encoding="utf-8")


def test_a_line_crop_widens_over_the_ink_ruled_covered_by_it(page):
    """1-363: a box ruled short of its line would show the reviewer only the first words."""
    from harness.lines import line_crops
    tmp_path, _alto = page
    _narrow_line(tmp_path)
    [(_, bare)] = list(line_crops("1-048", tmp_path, "gt/ocr"))
    assert bare.size[0] < 300                    # the box and its pad, no more
    _covered(tmp_path, 95, 135, line=0, note="box too narrow for its line")
    [(_, wide)] = list(line_crops("1-048", tmp_path, "gt/ocr"))
    assert wide.size[0] == 600                   # the whole print space


def test_a_ruling_without_covered_by_reports_as_not_type(in_zone):
    tmp_path, _alto, band = in_zone
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            note="printed rule", layer="lines")

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["reason"] == "not_type"
    assert after["covered_by"] == ""


def test_a_covered_ruling_names_the_line_that_keys_the_ink(in_zone):
    tmp_path, _alto, band = in_zone
    _covered(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
             line=0)

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["exempted"] is True
    assert after["reason"] == "covered"
    assert after["covered_by"] == 0
    assert after["note"] == "half of undersized folio line"


def test_a_covered_ruling_naming_no_line_is_a_fault(in_zone):
    from harness.lines import covered_faults

    tmp_path, _alto, band = in_zone
    _covered(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
             line=99)

    faults = covered_faults("1-048", tmp_path, "gt/ocr")
    assert [f["fault"] for f in faults] == ["no_line"]
    assert faults[0]["covered_by"] == 99


def test_a_covered_ruling_naming_an_empty_line_is_a_fault(tmp_path):
    """The line exists and keys nothing, so the exemption hides a missing reading."""
    from harness.lines import covered_faults

    ref = "1-048"
    gt = tmp_path / "gt" / "ocr"
    gt.mkdir(parents=True)
    gt.joinpath(f"chukchi-{ref}.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        f'<Page ID="p1" WIDTH="600" HEIGHT="800"><PrintSpace HPOS="0" VPOS="0" '
        f'WIDTH="600" HEIGHT="800"><TextBlock ID="b1" HPOS="50" VPOS="100" '
        f'WIDTH="500" HEIGHT="30"><TextLine ID="l1" HPOS="50" VPOS="100" '
        f'WIDTH="500" HEIGHT="30" BASELINE="50 130 550 130">'
        f'<String CONTENT="" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="30"/>'
        f'</TextLine></TextBlock></PrintSpace></Page></Layout></alto>',
        encoding="utf-8")
    _covered(tmp_path, 400, 440, line=0, ref=ref)

    faults = covered_faults(ref, tmp_path, "gt/ocr")
    assert [f["fault"] for f in faults] == ["empty_line"]


def test_a_covered_ruling_that_checks_out_is_silent(in_zone):
    from harness.lines import covered_faults

    tmp_path, _alto, band = in_zone
    _covered(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
             line=0)
    assert covered_faults("1-048", tmp_path, "gt/ocr") == []


def test_a_not_type_ruling_is_never_checked_for_faults(in_zone):
    """Its only witness is the paper."""
    from harness.lines import covered_faults

    tmp_path, _alto, band = in_zone
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            note="scanner artifact", layer="lines")
    assert covered_faults("1-048", tmp_path, "gt/ocr") == []


def test_a_line_ruling_wins_over_a_zone_ruling_on_the_same_band(page):
    """`layer` and `note` must be those of the ruling that settled the band."""
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    y0, y1 = band["vpos"] - 5, band["vpos"] + band["height"] + 5
    _exempt(tmp_path, y0, y1, note="scanner artifact", layer="zones")
    _exempt(tmp_path, y0, y1, note="marginal blot", layer="lines")

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["layer"] == "lines"
    assert after["note"] == "marginal blot"


def test_a_zone_ruling_still_settles_an_out_of_zone_band_alone(page):
    tmp_path, _ = page
    band = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    _exempt(tmp_path, band["vpos"] - 5, band["vpos"] + band["height"] + 5,
            note="scanner artifact", layer="zones")

    after = line_gaps("1-048", tmp_path, "gt/ocr")[0]
    assert after["exempted"] is True
    assert after["layer"] == "zones"
