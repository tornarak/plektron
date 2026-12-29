"""A leaf's lines, straightened off the scan (`harness/pdf/place.py`)."""
from __future__ import annotations

import statistics
from itertools import pairwise

import pytest

from harness.pdf.place import _baseline, head_line, place
from harness.pdf.shape import Shape


def _rec(text, x, right, y, zone="MainZone-P", index=0):
    return {"text": text, "hpos": x, "width": right - x, "zone": zone, "index": index,
            "baseline": f"{x} {y} {right} {y}"}


def _natural(ratio):
    """A font whose words fill a full 1780 px line at `ratio` pt."""
    return lambda words, size: 1780 * .24 * size / ratio


def _place(recs, top=518, measure=None):
    return place("2-033", [r | {"index": i} for i, r in enumerate(recs)], top,
                 measure or _natural(15.05))


def _page(n=10, y0=640):
    return [_rec("w" * 60, 366 + i % 7, 2146 - i % 5, y0 + i * 60) for i in range(n)]


def test_a_skewed_page_comes_out_straight():
    wobble = [0, 3, -4, 2, 4, -3, 1, -2, 4, 0]
    recs = [_rec("w" * 60, 366 + i % 7, 2146 + i % 7, 640 + i * 60 + w)
            for i, w in enumerate(wobble)]
    leaf = _place(recs)
    assert len({line.x for line in leaf.lines}) == len({line.width for line in leaf.lines}) == 1
    steps = [b.y - a.y for a, b in pairwise(leaf.lines)]
    assert max(steps) - min(steps) < .01
    assert statistics.mean(steps) == pytest.approx(60 * .2508, abs=.1)


def test_a_gap_between_paragraphs_is_kept():
    recs = _page(4) + _page(4, y0=1000)
    ys = [line.y for line in _place(recs).lines]
    assert ys[4] - ys[3] == pytest.approx(180 * .2508, abs=.5)


def test_an_indent_is_not_the_margin():
    recs = [_rec("w" * 50, 479, 2146, 580), *_page()]
    leaf = _place(recs)
    assert leaf.lines[0].x - leaf.lines[1].x == pytest.approx(110 * .24, abs=1)


def test_text_beside_a_picture_keeps_its_own_edges():
    recs = _page() + [_rec("w" * 9, x, x + 300, 1400 + 60 * i)
                      for i in range(3) for x in (637, 1200, 1843)]
    assert len({line.x for line in _place(recs).lines[10:]}) == 3


def test_columns_of_a_table_share_a_row():
    recs = _page() + [_rec("Yeˊtɪlɪn,", 480, 700, 1400, "MainZone-Other"),
                      _rec("The One Coming.", 1100, 1500, 1406, "MainZone-Other")]
    a, b = _place(recs).lines[-2:]
    assert a.y == b.y and a.kind == "table"


def test_a_line_somebody_added_stands_level_with_its_row():
    """Its baseline is the bottom of its box, which hangs below the letters."""
    recs = [_rec("1. grey", 585, 1200, 2541, "MainZone-Other") | {"vpos": 2511, "height": 48},
            _rec("9. white", 1545, 2352, 2561, "MainZone-Other") | {"vpos": 2511, "height": 50}]
    one, nine = _place(recs).lines
    assert one.y == nine.y


def test_a_short_cell_is_not_spread_out():
    recs = [_rec("Toy, to-oy.", 1900, 2130, 640 + 48 * i, "MainZone-Other") for i in range(4)]
    assert not any(ln.full for ln in _place(
        recs, measure=lambda words, size: size * .36 * len(words)).lines)


def test_a_paragraph_printed_small_is_set_small():
    """p. 321: a paragraph in the quotations' type, in no zone of its own."""
    small = [_rec("n" * 78, 458, 2230, 1240), _rec("n" * 79, 458, 2230, 1287),
             _rec("n" * 15, 458, 810, 1334)]
    leaf = _place(_page() + small + [_rec("w" * 60, 366, 2146, 1430)],
                  measure=lambda words, size: 1780 * .24 * size / 14.7 * len(words) / 60)
    assert [ln.size for ln in leaf.lines[-5:]] == [13.6, 11, 11, 11, 13.6]


def test_a_full_line_as_far_from_its_neighbours_as_the_text_is_not_small():
    """A heading in small capitals at a paragraph's start takes more letters to the line."""
    leaf = _place(_page() + [_rec("n" * 78, 458, 2230, 1250), _rec("w" * 60, 366, 2146, 1310)],
                  measure=lambda words, size: 1780 * .24 * size / 14.7 * len(words) / 60)
    assert {ln.size for ln in leaf.lines[-3:]} == {13.6}


def test_the_column_stands_in_the_middle_of_the_page():
    leaf = _place(_page())
    assert (leaf.left + leaf.right) / 2 == pytest.approx(306)
    assert leaf.x((366 + 2146) / 2) == pytest.approx(306, abs=1)


def test_a_page_of_narrow_text_finds_its_column_by_the_running_head():
    recs = [_rec("117", 2045, 2116, 630, "RunningTitleZone"),
            *[_rec("w" * 20, 370, 1154, 700 + 60 * i) for i in range(5)]]
    leaf = _place(recs, top=630)
    assert len(leaf.lines) == 5
    assert leaf.right - leaf.left == pytest.approx((2116 - 370) * .24)


def test_a_page_set_small_is_set_small():
    leaf = _place(_page(), measure=_natural(11.66))
    assert leaf.lines[0].size == pytest.approx(11.66 * .93, abs=.05)
    assert _place(_page()).lines[0].size == 13.6


def test_a_kind_has_its_size():
    recs = _page() + [_rec("x", 480, 700, 1400, "MainZone-Other"),
                      _rec("¹ See p. 9.", 480, 900, 1600, "MarginTextZone-Notes")]
    assert [line.size for line in _place(recs).lines[-2:]] == [11, 9.5]


def test_a_short_last_line_is_not_spaced_out():
    recs = [*_page(), _rec("the end.", 367, 900, 1240)]
    assert [line.full for line in _place(recs).lines] == [True] * 10 + [False]


def test_a_heading_is_told_from_the_text():
    recs = [_rec("XII. — RELIGIOUS IDEAS.", 900, 1610, 640, "MainZone-Other"),
            _rec("BIRTH.", 1180, 1330, 740, "MainZone-Other"), *_page(y0=840),
            _rec("[277]", 1220, 1290, 1500, "QuireMarksZone"),
            _rec("19—JESUP NORTH PACIFIC EXPED., VOL. VII.", 367, 900, 1500, "QuireMarksZone")]
    kinds = [line.kind for line in _place(recs).lines]
    assert kinds == ["chapter", "heading", *["body"] * 10, "folio"]


def test_the_rule_stands_between_the_text_and_the_notes():
    recs = _page() + [_rec("¹ See p. 9.", 480, 900, 1400, "MarginTextZone-Notes")]
    leaf = _place(recs)
    last, note = leaf.lines[-2].y, leaf.lines[-1].y
    assert leaf.rule == pytest.approx(last + .45 * (note - last))
    assert _place(_page()).rule is None


def test_a_page_with_no_running_head_stands_where_its_part_does():
    pages = {f"2-00{i}": [_rec("9", 367, 400, y, "RunningTitleZone")]
             for i, y in enumerate((510, 518, 530), 1)}
    pages |= {"2-004": _page(), "1-044": [_rec("9", 367, 400, 640, "RunningTitleZone")]}
    tops = head_line(pages)
    assert (tops["2-001"], tops["2-004"], tops["1-044"]) == (510, 518, 640)


def test_a_book_with_no_running_heads_starts_where_its_lines_do():
    assert head_line({"1-044": _page(y0=640), "1-045": _page(y0=700)}) == \
        {"1-044": 580, "1-045": 640}


def test_the_running_head_is_at_its_height():
    leaf = _place(_page(), top=640)
    assert leaf.y(640) == 92 and leaf.lines[0].y == pytest.approx(92, abs=.5)


def test_a_baseline_at_the_foot_of_its_box_is_not_the_letters():
    high = _rec("КОЛАЕВИЧУ, Его", 1084, 1834, 2072) | {"vpos": 2016, "height": 58}
    true = _rec("обѣщаюсь", 1084, 1834, 1864) | {"vpos": 1832, "height": 52}
    assert round(_baseline(high)) == 2051 and _baseline(true) == 1864


def test_a_column_that_ends_where_the_next_begins_is_not_filled_out():
    """1-048: each line of a ticket in two columns has its column's width."""
    note = "MarginTextZone-Notes"
    leaf = _place([*_page(3), *(_rec(w, x, end, 1200 + 55 * i, note) for i in range(4)
                                for w, x, end in (("on the left", 700, 1445), ("on the right", 1445, 2100)))])
    assert {ln.full for ln in leaf.lines if ln.text == "on the left"} == {False}


def test_the_rule_over_the_notes_keeps_clear_of_their_accents():
    """1-279: the first note stands close under the text."""
    note = _rec("note", 700, 2146, 0, "MarginTextZone-Notes")
    recs = [*_page(3, 600), note]
    last = max(float(r["baseline"].split()[1]) for r in recs[:3])
    y = last + 52
    recs[-1] = note | {"baseline": f"700 {y} 2146 {y}", "vpos": y - 40, "height": 50}
    leaf = place("2-033", [r | {"index": i} for i, r in enumerate(recs)], 518, _natural(15.05),
                 shape=Shape(clear=9))
    below = next(ln.y for ln in leaf.lines if ln.kind == "note")
    assert below - leaf.rule >= 9
