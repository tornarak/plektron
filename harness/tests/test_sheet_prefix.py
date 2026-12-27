"""A sheet is named for what is on it, so overlapping calls agree instead of clash.

`reading zoom` and `reading sheets` write into one directory per page. With numbered sheets, a
second call would silently replace the images the first call's index describes. So
different content never shares a name, and identical content always does.
"""


import pytest

from harness.figures import compose_sheets
from harness.lines import (
    compact_runs,
    parse_selection,
    parse_spans,
    sheet_namer,
)


def names_for(base, chunks, **kw):
    """The names `compose_sheets` would give these chunks, without drawing anything."""
    namer, used, out = sheet_namer(base, **kw), {}, []
    for labels in chunks:
        stem = namer(labels)
        k = used.get(stem, 0)
        used[stem] = k + 1
        out.append(stem if k == 0 else f"{stem}-{chr(ord('b') + k - 1)}")
    return out


def test_compact_runs_is_canonical_over_the_set():
    assert compact_runs([11, 12, 13, 15]) == "11-13_15"
    assert compact_runs([15, 13, 11, 12]) == "11-13_15"
    assert compact_runs([13, 11, 12, 11]) == "11-13"


def test_the_same_lines_get_the_same_name_whatever_else_was_asked_for():
    a = names_for("zoom2", [["11.0", "11.1", "12.0"], ["12.1", "13.0"]])
    b = names_for("zoom2", [["11.0", "11.1", "12.0"], ["12.1", "13.0"], ["44.0"]])
    assert a == b[:2]
    assert b[2] == "zoom2-44"


def test_different_contents_never_share_a_name():
    chunks = [["11.0", "12.0"], ["13.0"], ["26.0", "27.0", "28.0"],
              ["32.0"], ["42.0", "43.0"], ["44.0"]]
    names = names_for("zoom2", chunks)
    assert len(set(names)) == len(names)
    assert names[0] == "zoom2-11-12" and names[2] == "zoom2-26-28"


def test_a_spec_typed_two_ways_is_one_request():
    assert parse_selection("11,12,13") == parse_selection("11-13")


@pytest.mark.parametrize("base", ["zoom2", "zoom4", "lines"])
def test_pixel_changing_flags_are_in_the_name(base):
    """`--smooth` changes what the image shows, not which lines."""
    variants = {names_for(base, [["11.0"]], smooth=s)[0] for s in (False, True)}
    assert len(variants) == 2


def test_zoom_level_separates_names():
    assert names_for("zoom2", [["11.0"]]) != names_for("zoom4", [["11.0"]])


def test_a_line_split_across_sheets_is_disambiguated_in_order():
    """A line's strips can straddle a sheet boundary, the one way two sheets in a call can
    hold the same line set. Packing is deterministic, so the suffix is stable."""
    chunks = [["12.0", "12.1"], ["12.2", "12.3"]]
    assert names_for("zoom4", chunks) == ["zoom4-12", "zoom4-12-b"]
    assert names_for("zoom4", chunks) == names_for("zoom4", chunks)


def test_a_wide_sheet_degrades_to_a_digest_of_the_same_canonical_form():
    """A full-page contact sheet can hold too many lines to spell out."""
    wide = [str(i) for i in range(1, 60, 2)]
    name = names_for("lines", [wide])[0]
    assert name.startswith("lines-n") and len(name) < 24
    assert name == names_for("lines", [list(reversed(wide))])[0]
    assert name != names_for("lines", [wide[:-1]])[0]


def test_spans_parse_and_default_to_the_whole_line():
    assert parse_spans("7,20,22-23") == {7: [(0, 100)], 20: [(0, 100)],
                                         22: [(0, 100)], 23: [(0, 100)]}
    assert parse_spans("42-43@0-25") == {42: [(0, 25)], 43: [(0, 25)]}
    assert parse_spans("12,15@50-85") == {12: [(0, 100)], 15: [(50, 85)]}
    assert parse_selection("42-43@0-25") == {42, 43}


@pytest.mark.parametrize("spec", [
    "12@", "12@50-", "12@-50",                   # not a LO-HI pair nor a point
    "12@85-50", "12@50-50", "12@-5-50", "12@0-101",  # not an ordered percentage
    "20-11", "", "12@a-b",
])
def test_a_span_that_is_not_a_span_is_refused(spec):
    """A token quietly dropped would be a region reported as examined and never
    rendered."""
    with pytest.raises(ValueError):
        parse_spans(spec)


def test_a_point_is_a_span_the_renderer_centres():
    """`@P` parses to a zero-width span, which the widening of a narrow range centres on.
    A reader cannot see a word's extent, so one number is easier to give than two."""
    assert parse_spans("23@60") == {23: [(60, 60)]}
    assert parse_spans("11@70,13@40") == {11: [(70, 70)], 13: [(40, 40)]}
    with pytest.raises(ValueError, match="0 <= P <= 100"):
        parse_spans("23@101")


def test_one_line_can_be_asked_for_in_several_places():
    """Two places on a line are two pictures, not a union: readers type `1@0,1@100` to ask
    which end the folio is at."""
    assert parse_spans("12@0-25,12@50-75") == {12: [(0, 25), (50, 75)]}
    assert parse_spans("1@0,1@100") == {1: [(0, 0), (100, 100)]}
    # Asking twice for the same crop is one crop.
    assert parse_spans("12@0-25,12@0-25") == {12: [(0, 25)]}
    # A whole-line request absorbs the places on that line.
    assert parse_spans("12,12@50") == {12: [(0, 100)]}
    assert parse_spans("12@50,12") == {12: [(0, 100)]}


def test_two_spans_of_one_line_are_two_pictures_and_two_names():
    a = names_for("zoom2", [["12.0:0-25"]])[0]
    b = names_for("zoom2", [["12.0:50-75"]])[0]
    whole = names_for("zoom2", [["12.0"]])[0]
    assert len({a, b, whole}) == 3
    assert a == "zoom2-12p0-25"


def bars(spans, width=400, height=20):
    """A synthetic line: black bars at `spans`, white between them."""
    from PIL import Image, ImageDraw
    im = Image.new("L", (width, height), 255)
    d = ImageDraw.Draw(im)
    for a, b in spans:
        d.rectangle([a, 0, b, height], fill=0)
    return im


def test_snap_extends_an_edge_that_lands_mid_glyph_out_to_white():
    from harness.lines import _snap_to_white
    im = bars([(100, 180), (220, 300)])          # two words, gap at 180..220
    assert _snap_to_white(im, 140, 260, budget=60) == (99, 302)


def test_snap_leaves_an_edge_already_on_white_alone():
    from harness.lines import _snap_to_white
    im = bars([(100, 180), (220, 300)])
    assert _snap_to_white(im, 200, 210, budget=60) == (200, 210)


def test_snap_gives_up_inside_a_long_unbroken_word():
    """Bounded per side: a span with no gap to find must not creep to the measure."""
    from harness.lines import _snap_to_white
    im = bars([(0, 400)])
    assert _snap_to_white(im, 150, 250, budget=20) == (150, 250)


def test_snap_never_returns_an_empty_or_inverted_range():
    from harness.lines import _snap_to_white
    im = bars([(0, 400)])
    lo, hi = _snap_to_white(im, 399, 400, budget=0)
    assert lo < hi


def test_compose_sheets_uses_the_namer(tmp_path):
    """`names_for` above imitates the composer; this runs the real one."""
    from PIL import Image
    items = [(str(i), Image.new("L", (200, 60), 255)) for i in (11, 12, 30)]
    _, index = compose_sheets(items, tmp_path, per_sheet=2, sheet_w=400,
                              name_for=sheet_namer("zoom2"))
    assert [e["sheet"] for e in index] == ["zoom2-11-12.png", "zoom2-30.png"]


def test_numbering_still_available_for_callers_that_want_it(tmp_path):
    """`figures`' own caption sheets have one writer per directory and no selection."""
    from PIL import Image
    items = [(str(i), Image.new("L", (200, 60), 255)) for i in range(3)]
    _, index = compose_sheets(items, tmp_path, per_sheet=2, sheet_w=400,
                              prefix="sheet")
    assert [e["sheet"] for e in index] == ["sheet-001.png", "sheet-002.png"]


# --- the magnification ceiling ---------------------------------------------

def test_zoom_above_the_ceiling_is_refused_by_the_parser():
    """At 300 dpi a character stands ~30 px, so past 4x a magnifier shows the resampler's
    opinion and not the paper's. Exit 2, because it is a usage error."""
    from click.testing import CliRunner

    from harness.cli import build_parser

    r = CliRunner().invoke(build_parser(),
                           ["reading", "zoom", "1-038", "16",
                            "--reason", "x", "--zoom", "6"])
    assert r.exit_code == 2
    assert "'6' is not one of" in r.output


def test_a_zoom_needs_a_stated_reason():
    """The reasons make a reader's sequence of zooms legible in `agents transcript`."""
    from click.testing import CliRunner

    from harness.cli import build_parser

    r = CliRunner().invoke(build_parser(),
                           ["reading", "zoom", "1-038", "16"])
    assert r.exit_code == 2
    assert "--reason" in r.output


def test_capacity_counts_the_padded_strip_and_the_snapped_crop():
    """A point takes two strips, not one, because `_snap_to_white` extends each edge.
    Heights and `covers_pct` count the padding `line_crops` adds, not the bare ALTO box.
    The numbers were measured on a render of `1-043` (1770 px median measure).
    """
    from harness.lines import PAD_BOTTOM, PAD_TOP, PAD_X, ZOOM_SHEET_H, zoom_capacity

    widths, heights = [1770] * 9, [61] * 9
    at = {c["zoom"]: c for c in zoom_capacity(widths, heights)}
    assert (at[2]["full_strips"], at[4]["full_strips"]) == (3, 7)
    assert (at[2]["point_strips"], at[4]["point_strips"]) == (2, 2)
    assert (at[2]["points_per_sheet"], at[4]["points_per_sheet"]) == (4, 2)
    assert (at[2]["covers_pct"], at[4]["covers_pct"]) == (36, 18)
    assert at[2]["measure_px"] == 1770 + 2 * PAD_X
    # Without the padding the sheet would claim to hold more points than it does.
    bare = ZOOM_SHEET_H // (61 * 2) // at[2]["point_strips"]
    assert bare > at[2]["points_per_sheet"]
    assert PAD_TOP + PAD_BOTTOM == 28


def test_a_wrapping_span_fills_its_last_strip():
    """It costs nothing: the sheet is `client_w` wide whatever the strip holds."""
    from harness.lines import ZOOM_OVERLAP, fill_last_strip, zoom_window

    w = zoom_window(2)
    step = max(1, w - ZOOM_OVERLAP)
    full = 1770
    # Two strips, the second whole. A span has to clear step+overlap to wrap at all.
    b = fill_last_strip(0, step + ZOOM_OVERLAP + 30, full, w)
    assert b == step + w
    assert -(-max(1, b - ZOOM_OVERLAP) // step) == 2, "still two strips, not three"
    # Under that threshold it is one strip, padded to a whole window.
    assert fill_last_strip(0, step + 10, full, w) == w
    # It never runs past the line, and never moves the left edge the caller named.
    assert fill_last_strip(full - 20, full, full, w) == full
    # A span already whole is untouched.
    assert fill_last_strip(0, w, full, w) == w


def test_the_ceiling_itself_is_allowed():
    """4x is what the pass doc sends a reader to for one named doubt."""
    from harness.cli import build_parser
    from harness.lines import ZOOM, ZOOM_MAX, ZOOM_STEPS

    assert ZOOM < ZOOM_MAX == 4
    assert ZOOM_STEPS == (ZOOM, ZOOM_MAX)
    zoom = build_parser().commands["reading"].commands["zoom"]
    kind = next(p.type for p in zoom.params if "--zoom" in getattr(p, "opts", []))
    assert list(kind.choices) == [2, 4]
