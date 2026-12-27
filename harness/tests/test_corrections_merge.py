"""A page's lines are the store's plus `gt/lines/`'s, and `page_lines` decides it.

`index` is identity and is never reassigned: a correction takes a number after the ALTO's
last, so a `proposal.json` or `decision.json` already keyed against the page still names
the same lines. `y_rank` gives the correction its place on the page.

The ref must be passed where the path cannot supply it. `restore` verifies its write by
comparing `page_lines(src)` with `page_lines(tmp)`, and `chukchi-PP-NNN.xml.tmp` parses
as no ref.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from harness import corrections as corr
from harness.lines import page_lines

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
ZONE_LABEL = "RunningTitleZone"


def _ocr_alto(root: Path, ref: str, n: int, page_w: int, page_h: int) -> Path:
    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="100" VPOS="{1000 + i * 100}" WIDTH="800" '
        f'HEIGHT="60"><String CONTENT="line {i}" HPOS="100" '
        f'VPOS="{1000 + i * 100}" WIDTH="800" HEIGHT="60"/></TextLine>'
        for i in range(n))
    p = root / "gt" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        f'<Page WIDTH="{page_w}" HEIGHT="{page_h}"><PrintSpace HPOS="0" VPOS="0" '
        f'WIDTH="{page_w}" HEIGHT="{page_h}"><TextBlock ID="b1">{lines}'
        "</TextBlock></PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return p


def _zones(root: Path, ref: str, y0: int, y1: int) -> None:
    d = root / "gt" / "zones"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><alto xmlns="{ALTO_NS}"><Layout>'
        f'<Page WIDTH="1200" HEIGHT="1600"><PrintSpace HPOS="0" VPOS="0" '
        f'WIDTH="1200" HEIGHT="1600">'
        f'<TextBlock ID="z1" TAGREFS="BT1" HPOS="80" VPOS="{y0}" WIDTH="1040" '
        f'HEIGHT="{y1 - y0}"/></PrintSpace></Page></Layout>'
        f'<Tags><OtherTag ID="BT1" TYPE="type" LABEL="{ZONE_LABEL}"/></Tags>'
        "</alto>", encoding="utf-8")


@pytest.fixture
def page(tmp_path: Path):
    """Four ALTO lines, a 1200x1600 raster, and one correction near the top."""
    (tmp_path / "scans").mkdir()
    Image.new("RGB", (1200, 1600), "white").save(
        tmp_path / "scans" / "chukchi-1-048.png")
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)
    alto = _ocr_alto(tmp_path, "1-048", 4, 1200, 1600)
    return tmp_path, alto


@pytest.fixture
def corrected(page):
    tmp_path, alto = page
    # Above every ALTO line: first in reading order, last in index.
    corr.save_lines("1-048", [{"x0": 900, "y0": 300, "x1": 990, "y1": 340}],
                    tmp_path)
    return tmp_path, alto


def test_without_a_fragment_nothing_changes(page):
    tmp_path, alto = page
    recs = page_lines(alto, tmp_path)
    assert len(recs) == 4
    assert {r["src"] for r in recs} == {"alto"}


def test_src_is_on_every_record_even_with_no_corrections(page):
    tmp_path, alto = page
    assert all("src" in r for r in page_lines(alto, tmp_path))


def test_a_correction_takes_an_index_after_the_altos_last(corrected):
    tmp_path, alto = corrected
    recs = page_lines(alto, tmp_path)
    assert len(recs) == 5
    added = [r for r in recs if r["src"] == "corr"]
    assert len(added) == 1
    assert added[0]["index"] == 4
    assert added[0]["line_id"] == "corr_1-048-300"


def test_several_corrections_take_consecutive_indices(page):
    """`restore` joins on `range(len(recs))`, so it refuses a page whose indices have
    holes."""
    tmp_path, alto = page
    corr.save_lines("1-048", [{"x0": 900, "y0": 300, "x1": 990, "y1": 340},
                              {"x0": 100, "y0": 320, "x1": 500, "y1": 360},
                              {"x0": 100, "y0": 1450, "x1": 900, "y1": 1500}],
                    tmp_path)
    recs = page_lines(alto, tmp_path)
    assert sorted(r["index"] for r in recs) == list(range(len(recs)))
    assert sorted(r["index"] for r in recs if r["src"] == "corr") == [4, 5, 6]


def test_no_existing_identity_moves(corrected):
    tmp_path, alto = corrected
    before = {r["line_id"]: r["index"]
              for r in page_lines(alto, tmp_path) if r["src"] == "alto"}
    assert before == {"l0": 0, "l1": 1, "l2": 2, "l3": 3}


def test_reading_order_places_it_while_the_index_does_not(corrected):
    tmp_path, alto = corrected
    recs = page_lines(alto, tmp_path)
    added = next(r for r in recs if r["src"] == "corr")
    assert added["y_rank"] == 0, "a line above every other did not read first"
    assert added["index"] == 4
    assert recs[0]["line_id"] == "corr_1-048-300"


def test_the_zone_comes_from_containment(corrected):
    """The fragment stores no label, which would go stale when the page was re-zoned. A
    recovered folio needs its `RunningTitleZone` for `reading context` to know it."""
    tmp_path, alto = corrected
    _zones(tmp_path, "1-048", 280, 360)
    added = next(r for r in page_lines(alto, tmp_path) if r["src"] == "corr")
    assert added["zone"] == ZONE_LABEL


def test_a_correction_stranded_by_rezoning_resolves_to_no_zone(corrected):
    """`reading gaps` reports a line in no zone."""
    tmp_path, alto = corrected
    _zones(tmp_path, "1-048", 1200, 1400)
    added = next(r for r in page_lines(alto, tmp_path) if r["src"] == "corr")
    assert added["zone"] == ""


def test_geometry_is_scaled_into_the_altos_space(page):
    """The fragment is raster-space and the ALTO need not be."""
    tmp_path, _ = page
    half = _ocr_alto(tmp_path, "1-048", 4, 600, 800)   # raster is 1200x1600
    corr.save_lines("1-048", [{"x0": 900, "y0": 300, "x1": 990, "y1": 340}],
                    tmp_path)
    added = next(r for r in page_lines(half, tmp_path) if r["src"] == "corr")
    assert (added["hpos"], added["vpos"]) == (450, 150)
    assert (added["width"], added["height"]) == (45, 20)


def test_an_underivable_path_folds_nothing_but_still_stamps_src(corrected):
    tmp_path, alto = corrected
    tmp_copy = alto.with_suffix(".xml.tmp")
    tmp_copy.write_bytes(alto.read_bytes())

    recs = page_lines(tmp_copy, tmp_path)
    assert len(recs) == 4, "a path that names no ref folded corrections anyway"
    assert {r["src"] for r in recs} == {"alto"}


def test_an_explicit_ref_folds_where_the_path_cannot(corrected):
    """Without `ref`, restore's two `page_lines` calls would differ by the corrections and
    its length guard would report lost lines."""
    tmp_path, alto = corrected
    tmp_copy = alto.with_suffix(".xml.tmp")
    tmp_copy.write_bytes(alto.read_bytes())

    a = page_lines(alto, tmp_path, ref="1-048")
    b = page_lines(tmp_copy, tmp_path, ref="1-048")
    assert len(a) == len(b) == 5
    assert [r["line_id"] for r in a] == [r["line_id"] for r in b]
    assert [r["index"] for r in a] == [r["index"] for r in b]
