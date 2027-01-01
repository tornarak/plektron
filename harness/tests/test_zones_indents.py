"""`zones indents`: a paragraph opens where its line is set in, by the lines' boxes."""
from __future__ import annotations

from harness.zones_indents import faults


def page(*starts, label="MainZone-P"):
    """One zone of lines that begin at these places, a hundred high."""
    lines = [{"index": i, "hpos": x, "vpos": 1000 + 130 * i, "width": 3000, "height": 100,
              "text": f"line {i}"} for i, x in enumerate(starts)]
    return [{"label": label, "x0": 900, "x1": 4400, "y0": 990, "y1": 5000}], lines


def said(*a, **k):
    return [(f["line"], f["what"]) for f in faults(*page(*a, **k))]


def test_a_paragraph_set_in_at_its_first_line_and_no_other_is_right():
    assert said(1200, 1000, 1000, 1000) == []
    assert said(1000, 1000, 1000, label="MainZone-Continued") == []


def test_a_line_set_in_inside_a_zone_opens_a_paragraph_nobody_cut():
    assert said(1200, 1000, 1000, 1200, 1000, 1000) == [(3, "set in, and opens nothing")]


def test_a_paragraph_that_opens_flush_is_none():
    assert said(1000, 1000, 1000) == [(0, "a paragraph that opens flush")]


def test_what_runs_on_from_the_page_before_is_not_set_in():
    assert said(1200, 1000, 1000, label="MainZone-Continued") == [(0, "runs on, and is set in")]


def test_lines_beside_a_picture_say_nothing_of_an_indent():
    """2-212 and 2-320 of *The Koryak*: the first line is over the picture, the rest beside it."""
    assert said(1000, 1700, 1700, 1700) == []
    assert said(1200, 1000, 1000, 1700, 1700, 1700) == []


def test_a_heading_or_a_table_is_held_to_nothing():
    assert said(1000, 1200, 1000, 1200, 1000, label="MainZone-Other") == []


def cut(gap, label="MainZone-Continued", above="MainZone-P"):
    """Two zones of two lines each, this many units from the one's last line to the other's first."""
    tops = [1000, 1130, 1130 + gap, 1260 + gap]
    lines = [{"index": i, "hpos": 1200 if not i else 1000, "vpos": y, "width": 3000, "height": 100,
              "text": f"line {i}"} for i, y in enumerate(tops)]
    return [{"label": above, "x0": 900, "x1": 4400, "y0": 990, "y1": 1240},
            {"label": label, "x0": 900, "x1": 4400, "y0": 1120 + gap, "y1": 1400 + gap}], lines


def test_a_paragraph_in_two_zones_has_a_picture_between():
    """2-094 of Jesup Volume I: its second line was parted from its first."""
    what = "goes on from the zone above, no picture between"
    assert [(f["line"], f["what"]) for f in faults(*cut(130))] == [(2, what)]
    assert faults(*cut(900)) == []
    assert faults(*cut(130, above="MainZone-Other")) == []      # a song, and the tale goes on


def test_a_zone_with_no_line_in_it_is_named():
    """2-130 of the same: a printed rule."""
    zones, lines = page(1200, 1000, 1000)
    zones.append({"label": "MainZone-Other", "x0": 900, "x1": 4400, "y0": 6000, "y1": 6100})
    assert [(f["line"], f["what"]) for f in faults(zones, lines)] == [(None, "holds no line")]
