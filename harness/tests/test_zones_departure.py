"""How far a human's ruling went beyond the prediction it started from.

A held-out page that is the model's own segmentation with the edges pulled straight
measures how well the model agrees with itself.
"""
from __future__ import annotations

from pathlib import Path

from harness import zones as zn

ALTO = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Tags><OtherTag ID="BT1" LABEL="{label}"/></Tags>
  <Layout><Page WIDTH="2824" HEIGHT="3897"><PrintSpace>
    <TextBlock ID="b1" HPOS="700" VPOS="{y0}" WIDTH="1778" HEIGHT="{h}"
               TAGREFS="BT1">
      <Shape><Polygon POINTS="700 {y0} 2478 {y0} 2478 {y1} 700 {y1}"/></Shape>
    </TextBlock>
  </PrintSpace></Page></Layout>
</alto>
"""


def write_page(root: Path, ref: str, store: str, *, y0=600, y1=900,
               label="MainZone-P") -> None:
    d = root / store
    d.mkdir(parents=True, exist_ok=True)
    (d / f"chukchi-{ref}.xml").write_text(
        ALTO.format(label=label, y0=y0, y1=y1, h=y1 - y0), encoding="utf-8")


def mark(root: Path, ref: str, split: str) -> None:
    d = root / zn.ZONEDIR
    d.mkdir(parents=True, exist_ok=True)
    # Derived, as `zones._lst_path` derives it.
    with (d / f"_{split}.lst").open("a", encoding="utf-8") as fh:
        fh.write(f"chukchi-{ref}.png\n")


# ------------------------------------------------------------- the five kinds

def test_a_ratified_prediction_is_the_weakest_claim(tmp_path):
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    write_page(tmp_path, "1-048", zn.MZDIR)
    row = zn.departures(["1-048"], tmp_path)[0]
    assert row["kind"] == "identical"
    assert row["shift_px"] == 0
    assert row["independent"] is False


def test_a_nudge_is_not_a_judgement(tmp_path):
    write_page(tmp_path, "1-048", zn.ZONEDIR, y0=600 + zn.NUDGE_PX - 5)
    write_page(tmp_path, "1-048", zn.MZDIR)
    row = zn.departures(["1-048"], tmp_path)[0]
    assert row["kind"] == "geometry only"
    assert row["independent"] is False


def test_a_real_boundary_correction_is(tmp_path):
    write_page(tmp_path, "1-048", zn.ZONEDIR, y0=600 + zn.NUDGE_PX + 5)
    write_page(tmp_path, "1-048", zn.MZDIR)
    assert zn.departures(["1-048"], tmp_path)[0]["independent"] is True


def test_a_structural_difference_reports_no_distance(tmp_path):
    """There are no edges to pair, and `page_departure` returns a sentinel, 10**9."""
    write_page(tmp_path, "1-048", zn.ZONEDIR, label="RunningTitleZone")
    write_page(tmp_path, "1-048", zn.MZDIR, label="MainZone-P")
    row = zn.departures(["1-048"], tmp_path)[0]
    assert row["kind"] == "a label differs"
    assert row["shift_px"] is None
    assert row["independent"] is True


def test_no_prediction_is_the_strongest_and_must_be_reachable(tmp_path):
    """A report over the pages both stores hold could never emit it."""
    write_page(tmp_path, "1-359", zn.ZONEDIR)
    row = zn.departures(["1-359"], tmp_path)[0]
    assert row["kind"] == "no prediction"
    assert row["independent"] is True


# ------------------------------------------------- the kind that would bury it

def test_a_plate_is_off_the_scale_not_at_the_end_of_it(tmp_path):
    """A leaf ruled not a text page has no correct segmentation. Its empty file against
    an absent prediction would read as `no prediction`, the strongest claim, and hide
    pages like `1-359`. Kept as a row, so that the denominator does not shrink in
    silence."""
    (tmp_path / zn.ZONEDIR).mkdir(parents=True)
    (tmp_path / zn.ZONEDIR / "chukchi-1-001.xml").write_text(
        ALTO.format(label="MainZone-P", y0=0, y1=0, h=0)
            .replace("<TextBlock", "<!--").replace("</TextBlock>", "-->"),
        encoding="utf-8")
    mark(tmp_path, "1-001", "plate")
    write_page(tmp_path, "1-359", zn.ZONEDIR)

    rows = {r["ref"]: r for r in zn.departures(["1-001", "1-359"], tmp_path)}
    assert rows["1-001"]["kind"] == "not a text page"
    assert rows["1-001"]["split"] == "plate", "the ruling still travels with the row"
    assert rows["1-001"]["independent"] is False
    assert rows["1-359"]["kind"] == "no prediction"


# --------------------------------------------------------------- the roll-up

def test_the_composition_is_what_belongs_beside_a_recall_figure(tmp_path):
    for i, (y0, split) in enumerate(
            ((600, "eval"), (600, "eval"), (600 + zn.NUDGE_PX + 5, "eval")), 1):
        ref = f"1-{i:03d}"
        write_page(tmp_path, ref, zn.ZONEDIR, y0=y0)
        write_page(tmp_path, ref, zn.MZDIR)
        mark(tmp_path, ref, split)

    comp = zn.departure_composition(
        zn.departures(["1-001", "1-002", "1-003"], tmp_path))
    assert len(comp) == 1
    row = comp[0]
    assert row["split"] == "eval" and row["pages"] == 3
    assert row["identical"] == 2 and row["geometry_only"] == 1
    assert row["independent"] == 1
    assert row["nudge_px"] == zn.NUDGE_PX


def test_every_kind_gets_a_column_even_at_zero(tmp_path):
    write_page(tmp_path, "1-048", zn.ZONEDIR)
    write_page(tmp_path, "1-048", zn.MZDIR)
    row = zn.departure_composition(zn.departures(["1-048"], tmp_path))[0]
    for _kind, field in zn.DEPARTURE_KINDS:
        assert field in row
