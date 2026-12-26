"""`line_gaps` masks each line's box, not its whole rows, so it finds ink beside a line:
a folio by a running title, a list number outside its line (`1-073`, `1-074`)."""

from pathlib import Path

import pytest

from harness.lines import MIN_BAND_H, line_gaps

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _page(tmp_path: Path, ref: str = "1-048", *, mark: tuple | None = None) -> Path:
    """A page whose one declared line shares its rows with an unaccounted mark.

    `mark` is `(x0, x1, y0, y1)` of extra ink to paint. The declared line covers
    x 50–550 of a 1200 px page.
    """
    from PIL import Image

    gt = tmp_path / "gt" / "ocr"
    gt.mkdir(parents=True)
    (tmp_path / "scans").mkdir()
    (tmp_path / "gt" / "fig").mkdir(parents=True)
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)

    w, h = 1200, 800
    img = Image.new("RGB", (w, h), "white")
    for y in range(100, 140):
        for x in range(50, 550):
            img.putpixel((x, y), (0, 0, 0))
    if mark:
        mx0, mx1, my0, my1 = mark
        for y in range(my0, my1):
            for x in range(mx0, mx1):
                img.putpixel((x, y), (0, 0, 0))
    img.save(tmp_path / "scans" / f"chukchi-{ref}.png")

    alto = f"""<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="{ALTO_NS}">
  <Description><sourceImageInformation><fileName>chukchi-{ref}.png</fileName>
  </sourceImageInformation></Description>
  <Layout><Page ID="p1" WIDTH="{w}" HEIGHT="{h}" PHYSICAL_IMG_NR="1">
    <PrintSpace HPOS="0" VPOS="0" WIDTH="{w}" HEIGHT="{h}">
      <TextBlock ID="b1" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="40">
        <TextLine ID="l1" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="40"
                  BASELINE="50 140 550 140">
          <String CONTENT="covered" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="40"/>
        </TextLine>
      </TextBlock>
    </PrintSpace>
  </Page></Layout>
</alto>
"""
    (gt / f"chukchi-{ref}.xml").write_text(alto, encoding="utf-8")
    return tmp_path


def test_a_line_still_masks_its_own_ink(tmp_path):
    root = _page(tmp_path)
    assert line_gaps("1-048", root, "gt/ocr") == []


def test_ink_beside_a_covered_line_is_found(tmp_path):
    """The same rows as the declared line, well outside its box."""
    root = _page(tmp_path, mark=(700, 900, 100, 140))
    bands = line_gaps("1-048", root, "gt/ocr")
    assert len(bands) == 1, f"expected the mark beside the line, got {bands}"
    b = bands[0]
    assert 690 <= b["hpos"] <= 710, b
    assert b["width"] >= 190
    # Its own extent, not that of the window it was found in.
    assert b["height"] >= MIN_BAND_H


@pytest.mark.parametrize("x0,x1", [(700, 900), (1000, 1180)])
def test_the_strip_is_measured_against_its_own_width(tmp_path, x0, x1):
    """`ROW_INK_FRACTION` is a share of the strip searched. Over one page-wide window
    the bar rises with the width, and a small mark in the margin falls below it."""
    root = _page(tmp_path, mark=(x0, x1, 100, 140))
    assert len(line_gaps("1-048", root, "gt/ocr")) == 1
