"""`linefit`: a line's outline drawn from its ink where its box is a text layer's."""
from __future__ import annotations

import numpy as np

from harness.linefit import astray, fit

SMALL = 20


def set_line(ink, text: str, x: int, foot: int) -> int:
    """`text` set as blocks of ink standing on `foot`; where it ends. `^` is an accent over
    the letter before it, `y` a letter with a tail."""
    for c in text:
        if c == " ":
            x += 14
            continue
        if c == "^":
            ink[foot - 38:foot - 28, x - 14:x - 6] = True
            continue
        top, down, wide = {".": (5, 0, 5), ",": (5, 9, 5), "—": (12, -8, 40),
                           "y": (SMALL, 9, 14)}.get(c, (SMALL, 0, 14))
        ink[foot - top:foot + down, x:x + wide] = True
        x += wide + 4
    return x - 4


def page():
    return np.zeros((400, 700), bool)


def inside(line, x: int, y: int) -> bool:
    steps = len(line.points) // 4
    return any(line.points[2 * k][0] <= x <= line.points[2 * k + 1][0]
               and line.points[2 * k][1] <= y <= line.points[-1 - 2 * k][1]
               for k in range(steps))


def test_a_box_that_stops_short_is_carried_on_to_the_last_mark():
    for text in ("aaaa aaa aa.", "aaaa aaa aa —"):
        ink = page()
        end = set_line(ink, text, 50, 200)
        line, = fit(ink, [(50, 170, end - 20, 210)])
        assert end <= line.box[2] <= end + 4, text


def test_an_accent_above_the_box_is_in_and_the_line_aboves_tail_is_not():
    ink = page()
    set_line(ink, "aaaaay aaaa,", 50, 148)         # the Materials' own leading
    end = set_line(ink, "aaa^aaa aaaa", 50, 200)
    line = fit(ink, [(50, 118, end, 156), (50, 178, end, 206)])[1]
    accent = 50 + 3 * 18 - 4 - 10
    assert inside(line, accent, 165)
    comma = np.flatnonzero(ink[155])[-1]            # the tail of the comma above
    assert not inside(line, comma, 155)


def test_a_box_half_a_line_high_still_finds_its_figure():
    ink = page()
    ink[180:215, 100:122] = True
    line, = fit(ink, [(98, 160, 124, 198)])
    assert line.box[3] >= 215 and line.baseline[0][1] == 215


def test_what_stands_off_in_the_margin_is_not_taken():
    ink = page()
    set_line(ink, "aa", 20, 200)
    end = set_line(ink, "aaaa aaa", 100, 200)
    set_line(ink, "aa", end + 60, 200)
    line, = fit(ink, [(100, 170, end, 210)])
    assert 90 <= line.box[0] and line.box[2] <= end + 4


def test_a_box_with_no_ink_or_across_two_lines_has_no_outline():
    ink = page()
    end = set_line(ink, "aaaa aaaa", 50, 160)
    set_line(ink, "aaaa aaaa", 50, 200)
    assert fit(ink, [(50, 300, end, 340), (50, 145, end, 195)]) == [None, None]


def test_a_line_of_its_own_words_is_near_and_of_anothers_is_astray():
    ink = page()
    text = "aa aaaaa aaa a aaaa"
    end = set_line(ink, text, 50, 200)
    line, = fit(ink, [(50, 170, end, 210)])
    assert astray(ink, line, text) < .5
    assert astray(ink, line, "aaaaaa a aa aaaa aa") > astray(ink, line, text) + .5
    assert astray(ink, line, "aaaaa aaaa") is None


def test_a_second_box_on_one_lines_ink_gets_no_outline():
    ink = page()
    end = set_line(ink, "aaaa aaaa", 50, 200)
    first, second = fit(ink, [(50, 176, end, 206), (50, 190, 82, 206)])
    assert first is not None and second is None
