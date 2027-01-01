"""`harness zones heads`: the running head known by its words."""
from __future__ import annotations

from harness.zones_heads import HEAD, head_row, place

HEADS = ["TEIT, THE THOMPSON INDIANS OF BRITISH COLUMBIA.", "INTRODUCTION."]


def line(text, y, x=1000, w=3000, h=100):
    return {"text": text, "hpos": x, "vpos": y, "width": w, "height": h}


def band(label, y0, y1):
    return {"label": label, "x0": 900, "x1": 4400, "y0": y0, "y1": y1}


TITLE = line("TEIT, THE THOMPSON INDIANS 0F BRITISH C0LUMBIA.", 800, x=1800, w=2000)
BODY = [line("men. They found it warm work", 1000 + 130 * i) for i in range(4)]


def tops(zones):
    return [(z["label"], z["y0"], z["y1"]) for z in zones]


def test_a_head_called_a_heading_and_one_cut_in_two_are_one_head():
    lines = [line("274", 805, x=1000, w=150), TITLE, *BODY]
    for top in ([band("MainZone-Other", 790, 920)],
                [band(HEAD, 780, 850), band("MainZone-Other", 850, 920)]):
        got = place([*top, band("MainZone-P", 980, 1600)], lines, HEADS)
        assert tops(got) == [(HEAD, top[0]["y0"], 920), ("MainZone-P", 980, 1600)]


def test_a_slice_of_the_white_under_the_head_is_the_heads():
    """1-030: three bands over one head, the last of them over no line."""
    got = place([band(HEAD, 780, 850), band("MainZone-Other", 850, 900), band(HEAD, 900, 960),
                 band("MainZone-P", 980, 1600)], [TITLE, *BODY], HEADS)
    assert tops(got) == [(HEAD, 780, 960), ("MainZone-P", 980, 1600)]


def test_a_slice_mostly_over_the_head_is_the_heads_too():
    """1-028: less than half of the first band is over the line."""
    got = place([band(HEAD, 745, 810), band("MainZone-Other", 810, 890), band(HEAD, 890, 950),
                 band("MainZone-P", 980, 1600)], [TITLE, *BODY], HEADS)
    assert tops(got) == [(HEAD, 745, 950), ("MainZone-P", 980, 1600)]


def test_a_page_that_is_all_picture_has_its_head():
    """4-084: no band at all, so the column is the page's own."""
    assert place([], [TITLE], HEADS) is None
    got = place([], [TITLE], HEADS, {"x0": 900, "x1": 4400})
    assert tops(got) == [(HEAD, 800, 900)] and got[0]["x0"] == 900


def test_a_head_that_is_right_is_left_alone():
    assert place([band(HEAD, 780, 930), band("MainZone-P", 980, 1600)],
                 [TITLE, *BODY], HEADS) is None


def test_a_band_that_runs_into_the_head_stops_at_it():
    got = place([band("MainZone-Continued", 850, 1600)], [TITLE, *BODY], HEADS)
    assert tops(got) == [(HEAD, 800, 900), ("MainZone-Continued", 900, 1600)]


def test_a_short_head_wants_its_number():
    """`INTRODUCTION.` over its first page is a heading, and over the next a running head."""
    assert head_row([line("INTRODUCTION.", 800), *BODY], HEADS) is None
    assert head_row([line("4 INTRODUCTION.", 800), *BODY], HEADS)[:2] == (800, 900)


def test_a_chapters_title_in_the_words_of_its_running_head_is_a_title():
    """1-021: the title is set larger and has no page number beside it; its own figures are none."""
    heads = ["OPERATIONS OF THE EXPEDITION IN 1897."]
    said = "OPERATIONS OF THE EXPEDITION IN 1897."
    assert head_row([line(said, 800, h=153), *BODY], heads) is None
    assert head_row([line(said, 800), *BODY], heads)[:2] == (800, 900)
    assert head_row([line("8 " + said, 800, h=140), *BODY], heads)[:2] == (800, 940)


def test_words_lower_on_the_page_are_no_head():
    assert head_row([*BODY, line(TITLE["text"], 3000)], HEADS) is None
