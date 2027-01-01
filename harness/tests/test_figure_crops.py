"""Grouping printed figures, and cutting them out of the raster.

A printed figure is what a caption names, so `figure_boxes` folds on the caption. A
crop is one declared `GraphicZone` and never a union of several: `1-276`'s fig. 140
is two boxes stacked at different widths, and their union takes in body prose beside
the upper one.
"""
from __future__ import annotations

from pathlib import Path

from conftest import write_captions

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _fig_alto(tmp_path: Path, ref: str, blocks) -> Path:
    """A figure-track ALTO. `blocks` is (id, label, x, y, w, h)."""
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


def _readings(tmp_path: Path, blocks: dict[str, str]) -> None:
    write_captions(tmp_path, blocks)


def _raster(tmp_path: Path, ref: str, size=(2824, 3897)):
    from PIL import Image
    p = tmp_path / "scans" / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", size, 255).save(p)
    return p


# `1-276` with its real coordinates: figs. 138 and 139 in one box each, fig. 140 in
# two.
_1_276 = [
    ("fig_1-276_001", "GraphicZone", 732, 868, 652, 724),
    ("fig_1-276_002", "GraphicZone-FigDesc", 726, 1606, 664, 148),
    ("fig_1-276_003", "GraphicZone", 726, 1784, 680, 177),
    ("fig_1-276_004", "GraphicZone-FigDesc", 730, 1985, 656, 96),
    ("fig_1-276_005", "GraphicZone", 746, 2149, 616, 300),
    ("fig_1-276_006", "GraphicZone", 726, 2510, 782, 507),
    ("fig_1-276_007", "GraphicZone-FigDesc", 722, 3060, 692, 148),
]
_1_276_CAPS = {
    "1-276|002": "Fig. 138, a, b, c. Implements for drilling Eye-Holes.",
    "1-276|004": "Fig. 139. Wooden Tongs. Length, 11.5 cm.",
    "1-276|007": "Fig. 140, a, b. Woman's Knives. 1/3 nat. size.",
}


def test_a_shared_caption_makes_one_figure_over_several_boxes(tmp_path):
    from harness.figures import figure_boxes
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)

    got = figure_boxes("1-276", tmp_path)
    assert [f["n"] for f in got] == ["138", "139", "140"], (
        "three printed figures, in page order")
    by_n = {f["n"]: f for f in got}
    assert by_n["140"]["zone_ids"] == ["fig_1-276_005", "fig_1-276_006"]
    assert by_n["138"]["zone_ids"] == ["fig_1-276_001"]


def test_a_figures_pictures_go_left_to_right_and_then_down(tmp_path):
    """`2-198`'s fig. 292: *a* stands left of *b* and a little lower, *c* under *a*."""
    from harness.figures import as_read, page_zones
    _fig_alto(tmp_path, "2-198", [
        ("b", "GraphicZone", 1164, 588, 926, 870),
        ("a", "GraphicZone", 326, 646, 838, 812),
        ("c", "GraphicZone", 340, 1516, 764, 1287)])
    assert [b["id"] for b in as_read(page_zones("2-198", tmp_path))] == ["a", "b", "c"]


def test_the_group_box_is_the_union_of_pictures_and_excludes_the_caption(tmp_path):
    """A plate's caption is set rotated beside the picture and would widen the box."""
    from harness.figures import figure_boxes
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)

    f = {x["n"]: x for x in figure_boxes("1-276", tmp_path)}["140"]
    assert f["box"] == (726, 2149, 1508, 3017)
    # The caption zone starts at y 3060.
    assert f["box"][3] < 3060


def test_a_crop_is_one_declared_box_and_never_a_union(tmp_path):
    from harness.figures import write_crops
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)
    _raster(tmp_path, "1-276")

    recs = write_crops("1-276", tmp_path / "out", tmp_path)
    assert len(recs) == 4, "four boxes on the page, four crops"
    assert [r["name"] for r in recs] == [
        "chukchi-1-276-001.png", "chukchi-1-276-003.png",
        "chukchi-1-276-005.png", "chukchi-1-276-006.png"]

    from PIL import Image
    with Image.open(tmp_path / "out" / "chukchi-1-276-005.png") as im:
        assert im.size == (616, 300), "the box as drawn, not the group's union"


def test_every_part_carries_the_figure_it_belongs_to(tmp_path):
    from harness.figures import write_crops
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)
    _raster(tmp_path, "1-276")

    by_key = {r["key"]: r for r in write_crops("1-276", tmp_path / "out", tmp_path)}
    assert by_key["005"]["n"] == by_key["006"]["n"] == "140"
    assert by_key["005"]["group"] == by_key["006"]["group"] == "005", (
        "both parts point at the group's key, which is its topmost box")


def test_a_fresh_crop_is_left_alone_but_force_recuts_it(tmp_path):
    """Re-saving would give every crop a new ETag on every build."""
    from harness.figures import write_crops
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)
    _raster(tmp_path, "1-276")
    out = tmp_path / "out"

    assert all(r["written"] for r in write_crops("1-276", out, tmp_path))
    again = write_crops("1-276", out, tmp_path)
    assert not any(r["written"] for r in again)
    assert {r["why"] for r in again} == {"fresh"}
    assert all(r["written"] for r in write_crops("1-276", out, tmp_path, force=True))


def test_a_captionless_picture_is_its_own_figure(tmp_path):
    """`3-006` and `3-007` carry artwork the book captions nowhere. An empty caption is
    not a shared one."""
    from harness.figures import figure_boxes
    _fig_alto(tmp_path, "3-006", [
        ("fig_3-006_001", "GraphicZone", 376, 2146, 1701, 1008),
        ("fig_3-006_002", "GraphicZone", 376, 400, 1701, 500)])
    _readings(tmp_path, {})

    got = figure_boxes("3-006", tmp_path)
    assert len(got) == 2, "two captionless pictures are two figures, not one"
    assert [f["n"] for f in got] == [None, None]
    assert [f["caption"] for f in got] == ["", ""]


def test_a_figures_y_is_the_top_of_its_picture(tmp_path):
    """The caption counts too, but only one below its picture is ever paired."""
    from harness.figures import figure_boxes
    _fig_alto(tmp_path, "1-999", [
        ("fig_1-999_001", "GraphicZone", 700, 2000, 600, 400),
        ("fig_1-999_002", "GraphicZone-FigDesc", 700, 2450, 600, 90)])
    _readings(tmp_path, {"1-999|002": "Fig. 7. A thing."})

    f = figure_boxes("1-999", tmp_path)[0]
    assert f["caption_zone"] == "fig_1-999_002", "paired below, as usual"
    assert f["y"] == 2000 == f["box"][1], "picture first, so the two agree"


def test_membership_matches_what_the_writer_writes(tmp_path):
    """The farm and the writer must enumerate one set."""
    from harness.figures import crops_wanted, write_crops
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)
    _raster(tmp_path, "1-276")

    written = {r["name"] for r in write_crops("1-276", tmp_path / "out", tmp_path)}
    assert set(crops_wanted(tmp_path)) == written


def test_a_box_off_the_raster_is_a_row_not_a_crash(tmp_path):
    """One bad page must not stop a corpus sweep; `leaf check` is where this gates."""
    from harness.figures import write_crops
    _fig_alto(tmp_path, "1-998", [
        ("fig_1-998_001", "GraphicZone", 9000, 9000, 600, 400)])
    _readings(tmp_path, {})
    _raster(tmp_path, "1-998")

    recs = write_crops("1-998", tmp_path / "out", tmp_path)
    assert [r["why"] for r in recs] == ["off-raster"]
    assert not any(r["written"] for r in recs)


def test_a_human_touched_up_picture_survives_a_forced_rebuild(tmp_path):
    """`scans/fig-crops/` is derived and gitignored, so a picture enhanced there is lost
    at the next `--force`. The human's version goes in the tracked `edition/fig-img/`,
    which the cropper never writes to and `crop_source` reads first."""
    from harness.figures import FIG_IMG, crop_name, crop_source, write_crops
    _fig_alto(tmp_path, "1-276", _1_276)
    _readings(tmp_path, _1_276_CAPS)
    _raster(tmp_path, "1-276")
    out = tmp_path / "out"
    write_crops("1-276", out, tmp_path)

    human = tmp_path / FIG_IMG / crop_name("1-276", "005", tmp_path)
    human.parent.mkdir(parents=True, exist_ok=True)
    human.write_bytes(b"a person's enhanced version")

    recs = write_crops("1-276", out, tmp_path, force=True)
    assert human.read_bytes() == b"a person's enhanced version", (
        "a forced rebuild must not touch the human store")
    assert [r["human"] for r in recs if r["key"] == "005"] == [True], (
        "and it must say the human version is there, or the work looks lost")

    path, rank = crop_source("1-276", "005", tmp_path)
    assert (path, rank) == (human, "ed"), "the human file is what a reader gets"
    assert crop_source("1-276", "006", tmp_path)[1] == "mz"


def test_nothing_enhances_a_crop(tmp_path):
    """A crop is the raster's own pixels. The page is a gradient, where any resample,
    sharpen or contrast pass would change one."""
    from PIL import Image

    from harness.figures import write_crops
    _fig_alto(tmp_path, "1-999", [
        ("fig_1-999_001", "GraphicZone", 100, 200, 64, 32)])
    _readings(tmp_path, {})
    src = tmp_path / "scans" / "chukchi-1-999.png"
    src.parent.mkdir(parents=True, exist_ok=True)
    page = Image.new("L", (2824, 3897))
    page.putdata([(x * 7 + y * 13) % 256
                  for y in range(3897) for x in range(2824)])
    page.save(src)

    write_crops("1-999", tmp_path / "out", tmp_path)
    with Image.open(tmp_path / "out" / "chukchi-1-999-001.png") as got:
        assert got.size == (64, 32)
        assert list(got.get_flattened_data()) == list(
            page.crop((100, 200, 164, 232)).get_flattened_data()), (
            "the crop must be the raster's pixels, unmodified")
