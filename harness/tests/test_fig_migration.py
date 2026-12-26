"""Reducing `gt/fig/` to the boxes every reader was already taking.

The eScriptorium export wrote a `Shape/Polygon` beside each block's bbox, and many
disagree with it. Every consumer reads the bbox, through `figures.read_blocks`, so the
migration may not move a number: one page that does refuses the whole run.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_scan

from harness import figures as F

# One page as the export left it: float attributes, ids with no ordinal, a caption whose
# polygon slopes six pixels across its foot, and the caption listed before the picture so
# the re-mint has to reorder them.
EXPORT = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Description><sourceImageInformation><fileName>chukchi-1-037.png</fileName>
  </sourceImageInformation></Description>
  <Tags>
    <OtherTag ID="BT77" LABEL="GraphicZone-FigDesc"/>
    <OtherTag ID="BT78" LABEL="GraphicZone"/>
  </Tags>
  <Layout><Page WIDTH="2824" HEIGHT="3897"><PrintSpace>
    <TextBlock HPOS="782.0" VPOS="2541.0" WIDTH="1044.0" HEIGHT="98.0"
               ID="eSc_textblock_ca04178c" TAGREFS="BT77">
      <Shape><Polygon POINTS="1826 2639 1826 2541 782 2541 782 2633"/></Shape>
    </TextBlock>
    <TextBlock HPOS="458.0" VPOS="938.0" WIDTH="1754.0" HEIGHT="1605.0"
               ID="eSc_textblock_4be4b120" TAGREFS="BT78">
      <Shape><Polygon POINTS="458 938 458 2543 2212 2543 2212 938"/></Shape>
    </TextBlock>
  </PrintSpace></Page></Layout>
</alto>
"""

@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_scan(tmp_path, "1-037", size=(2824, 3897))
    (tmp_path / "gt/fig").mkdir(parents=True)
    (tmp_path / "gt/fig/chukchi-1-037.xml").write_text(EXPORT, encoding="utf-8")
    return tmp_path


# --- the page ----------------------------------------------------------------

def test_the_bbox_is_what_the_reader_already_computed(root):
    m = F.migrate_page("1-037", root)
    assert m["before"] == m["after"]
    assert m["after"] == sorted([
        ("GraphicZone", 458, 938, 1754, 1605),
        ("GraphicZone-FigDesc", 782, 2541, 1044, 98),
    ])


def test_ids_are_reminted_in_geometric_order(root):
    m = F.migrate_page("1-037", root)
    assert [(b["id"], b["label"]) for b in m["blocks"]] == [
        ("fig_1-037_001", "GraphicZone"),
        ("fig_1-037_002", "GraphicZone-FigDesc"),
    ]


def test_the_remap_covers_captions_only(root):
    """Only FigDesc suffixes key a caption."""
    assert F.migrate_page("1-037", root)["remap"] == {"ca04178c": "002"}


# --- the run -----------------------------------------------------------------

def test_a_dry_run_writes_nothing(root):
    before = (root / "gt/fig/chukchi-1-037.xml").read_bytes()
    out = F.migrate_store(root)
    assert out["committed"] is False
    assert (root / "gt/fig/chukchi-1-037.xml").read_bytes() == before


def test_a_commit_rewrites_the_store(root):
    out = F.migrate_store(root, commit=True)
    assert out["committed"] is True
    assert out["captions"] == 1

    blocks = F.read_blocks(F.alto_for("1-037", root), with_points=True)
    assert [b["id"] for b in blocks] == ["fig_1-037_001", "fig_1-037_002"]
    # The polygon agrees with the bbox, as `validate_fig_page` requires.
    cap = next(b for b in blocks if b["label"] == F.FIGDESC)
    assert cap["points"] == "782 2541 1826 2541 1826 2639 782 2639"


def test_the_page_reconciles_after(root):
    """`1-037|002` is missing because the fixture has no caption text; `fig restore` is
    what fills a block. No `orphan`: a caption lives on its own block, so none can be
    without one."""
    F.migrate_store(root, commit=True)
    rec = F.reconcile(root)
    assert "orphan" not in rec
    assert rec["missing"] == ["1-037|002"]


def test_geometry_drift_refuses_the_whole_run(root):
    before = (root / "gt/fig/chukchi-1-037.xml").read_bytes()

    def drifted(ref, r=root, store=F.FIGDIR):
        m = _real(ref, r, store)
        m["after"] = [("GraphicZone", 0, 0, 1, 1)]
        return m

    _real = F.migrate_page
    F.migrate_page = drifted
    try:
        out = F.migrate_store(root)
    finally:
        F.migrate_page = _real
    assert out["geometry_drift"] == ["1-037"]
    assert out["committed"] is False
    assert (root / "gt/fig/chukchi-1-037.xml").read_bytes() == before
