"""The folio the page itself states, and where it is looked for.

`expected_folio` is a prediction from the preceding transcribed page. This is the
second witness, and the two disagreeing is the signal the pair exists to raise.
"""
from __future__ import annotations

import pytest

from harness.context import _running_title
from harness.refs import FOLIO_ZONES, _folio_in, _window_folio
from harness.state import toc_window


def _line(text, zone, hpos=0, vpos=0, height=50):
    return {"text": text, "zone": zone, "hpos": hpos, "vpos": vpos,
            "height": height}


def test_the_ordinary_page_reads_its_head_line(tmp_path):
    recs = [_line("BOGORAS, THE CHUKCHEE.", "RunningTitleZone", hpos=1305),
            _line("223", "RunningTitleZone", hpos=2044),
            _line("Scissors used throughout", "MainZone-P", vpos=700)]
    rep = _running_title(recs, "1-283", tmp_path)
    assert rep["folio"] == "223"
    assert rep["folio_from"] == "RunningTitleZone"
    assert rep["bracketed"] is False
    assert rep["text"] == "BOGORAS, THE CHUKCHEE.", "the folio leaves the title"


def test_a_chapter_opening_reads_its_bracketed_quire_mark(tmp_path):
    """`1-151`: no running title, and the number at the foot in brackets."""
    recs = [_line("[115]", "QuireMarksZone", vpos=3231)]
    rep = _running_title(recs, "1-151", tmp_path)
    assert rep["folio"] == "115"
    assert rep["folio_from"] == "QuireMarksZone"
    assert rep["bracketed"] is True
    assert rep["text"] == ""


def test_the_old_vocabulary_is_read_too(tmp_path):
    """The full SegmOnto scheme splits the folio out as `NumberingZone`."""
    recs = [_line("28", "NumberingZone", hpos=726),
            _line("BOGORAS, THE CHUKCHEE.", "RunningTitleZone", hpos=1308)]
    rep = _running_title(recs, "1-048", tmp_path)
    assert rep["folio"] == "28"
    assert rep["folio_from"] == "NumberingZone"
    assert rep["text"] == "BOGORAS, THE CHUKCHEE."


def test_the_running_title_wins_over_the_other_two(tmp_path):
    recs = [_line("223", "RunningTitleZone", hpos=2044),
            _line("[9]", "QuireMarksZone", vpos=3231),
            _line("7", "NumberingZone", hpos=100)]
    rep = _running_title(recs, "1-283", tmp_path)
    assert (rep["folio"], rep["folio_from"]) == ("223", "RunningTitleZone")
    assert FOLIO_ZONES[0] == "RunningTitleZone"


def test_an_unparseable_number_yields_null_and_keeps_the_line(tmp_path):
    """A recognizer's `2S` for `28` stays in the text, where a human can read it."""
    recs = [_line("BOGORAS, THE CHUKCHEE.", "RunningTitleZone", hpos=1305),
            _line("2S", "RunningTitleZone", hpos=2044)]
    rep = _running_title(recs, "1-283", tmp_path)
    assert rep["folio"] is None and rep["folio_from"] is None
    assert "2S" in rep["text"], "an unread number is not silently dropped"


def test_a_number_inside_a_line_is_not_a_folio(tmp_path):
    """Only a line that is nothing but a number counts."""
    assert _folio_in([_line("9-JESUP NORTH PACIFIC EXPED.", "QuireMarksZone")]) is None
    assert _folio_in([_line("Fig. 151, c", "MainZone-P")]) is None


def test_roman_numerals_parse():
    """Part 1's front matter is printed xii-xvii."""
    assert _folio_in([_line("xiv", "RunningTitleZone")]) == ("xiv", False)
    assert _folio_in([_line("XIV", "RunningTitleZone")]) == ("XIV", False)


def test_a_half_open_bracket_does_not_parse():
    """`[115` is a recognizer dropping a character, not a page number."""
    assert _folio_in([_line("[115", "QuireMarksZone")]) is None
    assert _folio_in([_line("115]", "QuireMarksZone")]) is None


def test_a_page_with_none_of_the_three_zones_is_null(tmp_path):
    """As on a plate, which carries no folio anywhere."""
    assert _running_title([_line("body", "MainZone-P")], "1-167", tmp_path) is None


# --- what a @facs pointer may cite -----------------------------------------

def test_ocr_lines_omits_what_no_facs_could_point_at(tmp_path):
    """The running head, the folio and the signature line are never in the TEI body.

    Through the real reader, because the filter reads `zone`, which `page_lines`
    derives by containment against `gt/zones/`.
    """
    from conftest import write_zones

    from harness.context import _ocr_lines
    ns = "http://www.loc.gov/standards/alto/ns-v4#"
    p = tmp_path / "gt" / "ocr" / "chukchi-1-283.xml"
    p.parent.mkdir(parents=True)

    def line(i, y, text):
        return (f'<TextLine ID="l{i}" HPOS="100" VPOS="{y}" WIDTH="1700" '
                f'HEIGHT="50"><String CONTENT="{text}"/></TextLine>')

    p.write_text(
        f'<alto xmlns="{ns}"><Layout><Page WIDTH="2824" HEIGHT="3897"><PrintSpace>'
        '<TextBlock ID="text_1-283">'
        + line(1, 200, "BOGORAS, THE CHUKCHEE.") + line(2, 200, "223")
        + line(3, 600, "Scissors used throughout")
        + line(4, 3000, "9-JESUP NORTH PACIFIC EXPED.")
        + "</TextBlock></PrintSpace></Page></Layout></alto>", encoding="utf-8")
    write_zones(tmp_path, "1-283", [("RunningTitleZone", 180, 280),
                                    ("MainZone-P", 500, 2800),
                                    ("QuireMarksZone", 2950, 3100)])

    got = _ocr_lines(p, tmp_path, ref="1-283")
    assert [r["text"] for r in got] == ["Scissors used throughout"]
    # `index` is ALTO document order, not a position in this list, so dropping records
    # does not renumber the survivor.
    assert got[0]["index"] == 2
    # It is the only handle offered: `reading zoom --only` takes an index, not an ALTO
    # `@ID`.
    assert set(got[0]) == {"index", "text"}


# --- the window the folio centres ------------------------------------------

def test_the_window_falls_back_to_the_page_s_own_folio():
    """A page with nothing collated before it has no prediction, and an empty window
    leaves its headings matching no ToC entry."""
    assert _window_folio(None, {"folio": "53"}) == (53, "running_title")
    toc = [{"id": "chIII", "level": 1, "title": "Trade", "page_start": 53},
           {"id": "chIV", "level": 1, "title": "War", "page_start": 90}]
    assert toc_window(toc, None, []) == [], "the state this fixes"
    got = toc_window(toc, 53, [])
    assert [e["id"] for e in got] == ["chIII"] and got[0]["starts_here"]


def test_a_prediction_wins_where_there_is_one():
    assert _window_folio(74, {"folio": "75"}) == (74, "expected_folio")


def test_both_witnesses_absent_is_a_state_the_payload_names():
    """An empty window alone cannot say whether nothing was near the folio or there was
    no folio, so the witness says which."""
    for bad in (None, "", "5]", "liii", "1-075"):
        assert _window_folio(None, {"folio": bad}) == (None, "none"), bad
    assert _window_folio(None, None) == (None, "none"), "no running title at all"


def test_the_prediction_is_never_filled_from_the_page_itself(tmp_path):
    """`1-075` opens the trade chapter; here no page before it is built. Its own folio
    in `expected_folio` would leave `<pb>` checked against itself; the window still
    centres on it."""
    from pathlib import Path

    from harness import rulings_db
    from harness.context import build_context
    text = Path(__file__).resolve().parents[2] / "jesup" / "bogoras-chukchee"
    if not (text / "scans").exists():
        pytest.skip("no scans in this checkout")
    space = tmp_path / "jesup"
    repo = space / text.name
    repo.mkdir(parents=True)
    for src, into in ((text.parent, space), (text, repo)):
        for p in src.iterdir():
            if p.name not in (text.name, "tei", rulings_db.DIR):
                (into / p.name).symlink_to(p)
    # The one the harness reads, which a second checkout does not hold itself.
    (space / rulings_db.DIR).symlink_to(rulings_db.home(text))
    ctx = build_context("1-075", repo)
    assert ctx["expected_folio"] is None, "the prediction stays absent"
    assert ctx["toc_window_folio"] == {"folio": 53, "witness": "running_title"}
    starts = {e["id"] for e in ctx["toc_window"] if e["starts_here"]}
    assert starts == {"chIII", "chIII.1"}, (
        "III. — TRADE. and ANCIENT TRADE., the two headings 1-075 prints; with the "
        "empty window they matched nothing and became unresolved comments")
