"""`lines.join_rows` (`config/zones.json`): a book whose rows are set with wide gaps, as a
gloss is under its words, has each printed row made one line before it is read."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from harness import zones_config as zc
from harness.recognize import box_line, join_rows, missed_words


@dataclass
class Line:
    id: str
    baseline: list
    boundary: list


def line(name: str, x0: int, y0: int, x1: int, y1: int) -> Line:
    base = y1 - 10
    return Line(name, [(x0, base), (x1, base)],
                [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])


def ids(lines):
    return [ln.id for ln in lines]


def test_the_pieces_of_a_row_are_one_line_left_to_right():
    got = join_rows([line("b", 900, 102, 1100, 142), line("a", 400, 100, 700, 140)], 350)
    assert ids(got) == ["a"]
    assert got[0].baseline == [(400, 130), (700, 130), (900, 132), (1100, 132)]
    xs, ys = zip(*got[0].boundary, strict=True)
    assert (min(xs), min(ys), max(xs), max(ys)) == (400, 100, 1100, 142)
    assert got[0].boundary[0] == got[0].boundary[-1]


def test_the_outline_between_two_pieces_is_a_thread():
    """Only the row's own type may lie inside it, not what stands above or below a gap."""
    from shapely.geometry import Point, Polygon
    got = join_rows([line("a", 400, 100, 700, 140), line("b", 900, 100, 1100, 140)], 350)
    outline = Polygon(got[0].boundary)
    assert outline.is_valid
    assert outline.contains(Point(500, 120)) and outline.contains(Point(1000, 120))
    assert not outline.contains(Point(800, 110)) and not outline.contains(Point(800, 130))


def page(*boxes):
    ink = np.zeros((400, 1400), dtype=bool)
    for a, b, c, d in boxes:
        ink[b:d, a:c] = True
    return ink


def test_a_word_in_no_line_is_found_and_joins_its_row():
    """1-048: `it`, set alone in a row of gloss, came out of the segmenter in no line."""
    its = line("its", 900, 100, 960, 150)
    ink = page((905, 112, 915, 135), (600, 114, 606, 135), (612, 114, 621, 135))
    missed = missed_words(ink, [its], 350, 1300)
    assert missed == [(592, 106, 629, 143)]
    got = join_rows([its, box_line(missed[0])], 350)
    assert len(got) == 1 and min(got[0].boundary)[0] == 592


@pytest.mark.parametrize("box, found", [((600, 114, 610, 138), 1),     # `I`
                                        ((600, 120, 612, 137), 0),     # a comma
                                        ((600, 114, 621, 135), 0),     # a blot
                                        ((100, 114, 110, 138), 0)])    # in the margin
def test_a_mark_alone_is_a_word_only_if_it_is_as_tall_as_a_letter(box, found):
    assert len(missed_words(page(box), [], 350, 1300)) == found


def test_two_rows_of_one_gloss_stay_two_lines():
    """1-047: the second row of a gloss is set 36 px under the first."""
    got = join_rows([line("a", 577, 1131, 736, 1176), line("b", 1255, 1167, 1437, 1206)], 350)
    assert ids(got) == ["a", "b"]


def test_a_number_in_the_margin_joins_no_row():
    """1-047's `475`: its box runs over the column's edge, its middle does not."""
    got = join_rows([line("475", 246, 1075, 393, 1137), line("a", 440, 1065, 2119, 1127)], 350)
    assert sorted(ids(got)) == ["475", "a"]


def test_a_line_alone_is_left_as_it_was():
    one = line("a", 400, 100, 700, 140)
    assert join_rows([one], 350) == [one]


@pytest.mark.parametrize("cfg, joins", [({}, False), ({"lines": {"join_rows": False}}, False),
                                        ({"lines": {"join_rows": True}}, True)])
def test_a_book_says_whether_its_rows_are_joined(cfg, joins):
    assert zc.joins_rows(cfg) is joins


@pytest.mark.parametrize("block", [[], {"join_row": True}, {"join_rows": "yes"}])
def test_a_malformed_lines_block_is_refused(block, tmp_path):
    with pytest.raises(zc.ConfigError, match="lines"):
        zc._check_lines(block, tmp_path / "zones.json")


def test_single_pages_can_be_named():
    """A book glossed on a few pages, with tables and notes side by side on the others."""
    from harness.zones_config import joins_rows
    cfg = {"lines": {"join_rows": ["1-085"]}}
    assert joins_rows(cfg, "1-085") and not joins_rows(cfg, "2-012")


@pytest.mark.parametrize("said", [["85"], "1-085", [True]])
def test_what_is_no_page_is_refused(said, tmp_path):
    from harness.zones_config import ConfigError, _check_lines
    with pytest.raises(ConfigError, match="join_rows"):
        _check_lines({"join_rows": said}, tmp_path)
