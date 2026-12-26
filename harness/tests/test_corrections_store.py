"""`gt/lines/`: a human's geometry over ink the segmenter left unboxed.

The editor draws boxes and never keys, so a new `String` is empty. Text comes from an
adjudicated decision, and the store carries it forward by id.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from harness import corrections as corr


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A page with a raster, which is all `save_lines` needs to measure."""
    from PIL import Image
    (tmp_path / "scans").mkdir()
    Image.new("RGB", (600, 800), "white").save(
        tmp_path / "scans" / "chukchi-1-048.png")
    (tmp_path / "config").mkdir(exist_ok=True)
    from conftest import write_zone_config
    write_zone_config(tmp_path)
    return tmp_path


BOX = {"x0": 50, "y0": 400, "x1": 550, "y1": 430}


def test_no_file_means_no_human_has_drawn_here(root):
    assert corr.load_lines("1-048", root) == []
    assert not corr.lines_path("1-048", root).exists()


def test_a_saved_box_round_trips_in_raster_coordinates(root):
    corr.save_lines("1-048", [BOX], root)
    got = corr.load_lines("1-048", root)
    assert len(got) == 1
    assert (got[0]["x0"], got[0]["y0"], got[0]["x1"], got[0]["y1"]) == (
        50, 400, 550, 430)
    assert (got[0]["page_w"], got[0]["page_h"]) == (600, 800)


def test_the_page_is_the_rasters_own_size(root):
    """Measured, not taken from the client: the fold into the page's ALTO scales by it."""
    corr.save_lines("1-048", [BOX], root)
    page = etree.parse(str(corr.lines_path("1-048", root))).find(".//{*}Page")
    assert (page.get("WIDTH"), page.get("HEIGHT")) == ("600", "800")


def test_the_string_is_empty_by_construction(root):
    corr.save_lines("1-048", [dict(BOX)], root)
    strings = list(etree.parse(str(corr.lines_path("1-048", root)))
                   .iter("{*}String"))
    assert len(strings) == 1
    assert strings[0].get("CONTENT") == ""


def test_the_id_carries_its_provenance_and_where_it_was_found(root):
    corr.save_lines("1-048", [BOX], root)
    assert corr.load_lines("1-048", root)[0]["id"] == "corr_1-048-400"


def test_a_line_has_exactly_one_string(root):
    """`restore` refuses a TextLine with any other count."""
    corr.save_lines("1-048", [BOX], root)
    for tl in etree.parse(str(corr.lines_path("1-048", root))).iter("{*}TextLine"):
        assert len(tl.findall("{*}String")) == 1


def test_stored_text_survives_a_geometry_edit(root):
    corr.save_lines("1-048", [BOX], root)
    p = corr.lines_path("1-048", root)
    tree = etree.parse(str(p))
    next(tree.iter("{*}String")).set("CONTENT", "17")
    tree.write(str(p), xml_declaration=True, encoding="UTF-8")

    moved = dict(BOX, id="corr_1-048-400", y0=402, y1=432)
    corr.save_lines("1-048", [moved], root)

    got = corr.load_lines("1-048", root)
    assert got[0]["text"] == "17", "an adjudicated reading was dropped by a nudge"
    assert got[0]["y0"] == 402
    assert got[0]["id"] == "corr_1-048-400", "the id moved with the box"


def test_a_new_box_never_inherits_a_neighbours_text(root):
    """Text is carried by id, never by position: two boxes can trade places."""
    corr.save_lines("1-048", [BOX], root)
    p = corr.lines_path("1-048", root)
    tree = etree.parse(str(p))
    next(tree.iter("{*}String")).set("CONTENT", "17")
    tree.write(str(p), xml_declaration=True, encoding="UTF-8")

    corr.save_lines("1-048", [{"x0": 50, "y0": 600, "x1": 550, "y1": 630}], root)
    got = corr.load_lines("1-048", root)
    assert len(got) == 1
    assert got[0]["text"] == ""


def test_a_stated_withdrawal_removes_the_file(root):
    """The file's existence is the record, so one holding nothing would claim a human
    drew something."""
    corr.save_lines("1-048", [BOX], root)
    res = corr.save_lines("1-048", [], root, withdraw=True)
    assert res["removed"] is True
    assert not corr.lines_path("1-048", root).exists()
    assert corr.load_lines("1-048", root) == []


def test_an_unstated_empty_save_is_refused(root):
    """An absent key, a malformed payload and a probe all arrive here as an empty list."""
    corr.save_lines("1-048", [BOX], root)
    with pytest.raises(ValueError, match="refusing to delete 1 correction"):
        corr.save_lines("1-048", [], root)
    assert corr.lines_path("1-048", root).exists()
    assert len(corr.load_lines("1-048", root)) == 1


def test_a_withdrawal_is_recoverable_for_one_save(root):
    corr.save_lines("1-048", [BOX], root)
    corr.save_lines("1-048", [], root, withdraw=True)
    prev = corr.lines_path("1-048", root).with_suffix(".xml.prev")
    assert prev.exists()
    assert b"corr_1-048-400" in prev.read_bytes()


def test_saving_over_nothing_is_not_a_removal(root):
    """Nor is it refused, with or without the flag: there is nothing to destroy."""
    assert corr.save_lines("1-048", [], root)["removed"] is False
    assert corr.save_lines("1-048", [], root, withdraw=True)["removed"] is False


def test_the_writer_names_no_store(root):
    """So no caller can put a human's geometry into a machine store. Asserted as an
    absence, because a parameter that names no destination is allowed."""
    import inspect
    params = set(inspect.signature(corr.save_lines).parameters)
    assert params >= {"ref", "boxes", "root"}
    assert not [p for p in params if "store" in p or "dir" in p]


def test_a_negative_covered_by_is_refused(tmp_path):
    """`covered_by` is a line index."""
    from harness.corrections import clean_regions

    with pytest.raises(ValueError, match="covered_by"):
        clean_regions("1-048", [{"y0": 10, "y1": 40, "note": "x",
                                 "covered_by": -1}])


def test_a_ruling_without_covered_by_stores_no_such_key(tmp_path):
    """A `covered_by: null` would read as a covered ruling whose line is unknown."""
    from harness.corrections import clean_regions

    out = clean_regions("1-048", [{"y0": 10, "y1": 40, "note": "printed rule"}])
    assert "covered_by" not in out[0]
