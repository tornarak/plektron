"""`harness.strokes`: the dashes and stress marks a page's print has and its text does not."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import write_zone_config
from PIL import Image, ImageDraw

from harness import strokes
from harness.tests.test_marginal_ink import ALTO_NS

LINES = ["нана нана", "нана — нана", "на́на нана", "нана нана"]


@pytest.fixture
def book(tmp_path: Path, monkeypatch) -> Path:
    """Four lines of blocks for letters, 40 px high. The scan has a dash on the first two, a
    slanted mark over a letter of the last two."""
    (tmp_path / "config").mkdir(exist_ok=True)
    write_zone_config(tmp_path)
    monkeypatch.setattr(strokes, "rules", lambda root: SimpleNamespace(inventory={"\u0301"}))
    im = Image.new("1", (900, 700), 1)
    d = ImageDraw.Draw(im)
    rows = []
    for i, text in enumerate(LINES):
        y = 100 + 120 * i
        for x in (100, 140, 180, 220, 400, 440, 480, 520):
            d.rectangle((x, y, x + 26, y + 40), fill=0)
        if i < 2:
            d.rectangle((300, y + 20, 350, y + 25), fill=0)
        else:
            d.line((146, y - 6, 158, y - 22), fill=0, width=5)
        rows.append(f'<TextLine ID="l{i}" HPOS="95" VPOS="{y - 25}" WIDTH="460" HEIGHT="70">'
                    f'<String CONTENT="{text}"/></TextLine>')
    (tmp_path / "scans").mkdir()
    im.save(tmp_path / "scans" / "chukchi-1-048.png")
    at = tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"
    at.parent.mkdir(parents=True)
    at.write_text(f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="900" HEIGHT="700"><PrintSpace>'
                  f'<TextBlock ID="b">{"".join(rows)}</TextBlock></PrintSpace></Page></Layout>'
                  '</alto>', encoding="utf-8")
    return tmp_path


def found(root: Path) -> list[tuple]:
    return [(r["line"], r["mark"], r["text"], r["scan"])
            for r in strokes.missing("1-048", root)["rows"]]


def test_a_stroke_the_text_lacks_is_listed_and_one_it_has_is_not(book):
    assert found(book) == [(0, "dash", 0, 1), (3, "stress", 0, 1)]


def test_what_of_the_texts_own_strokes_was_seen_is_counted(book):
    """Without it an empty list from a scan the check cannot see would read as a clean page."""
    assert strokes.missing("1-048", book)["seen"] == {"dash": (1, 1), "stress": (1, 1)}


def test_a_book_that_prints_no_stress_over_a_letter_is_asked_of_dashes_alone(
        book, monkeypatch):
    monkeypatch.setattr(strokes, "rules", lambda root: SimpleNamespace(inventory={"ˊ"}))
    assert found(book) == [(0, "dash", 0, 1)]


def test_a_stroke_in_a_picture_is_no_dash(book, monkeypatch):
    monkeypatch.setattr(strokes, "page_zones", lambda ref, root: [
        {"hpos": 290, "vpos": 90, "width": 80, "height": 60}])
    assert found(book) == [(3, "stress", 0, 1)]


def test_a_dash_of_the_next_column_is_not_this_lines(book):
    at = book / "gt" / "ocr" / "chukchi-1-048.xml"
    s = at.read_text(encoding="utf-8")
    at.write_text(s.replace('HPOS="95" VPOS="75" WIDTH="460"', 'HPOS="95" VPOS="75" WIDTH="170"')
                  .replace('</TextBlock>', '<TextLine ID="r" HPOS="295" VPOS="75" WIDTH="260" '
                           'HEIGHT="70"><String CONTENT="— нана"/></TextLine></TextBlock>'),
                  encoding="utf-8")
    assert found(book) == [(3, "stress", 0, 1)]


@pytest.mark.parametrize("said", ["1811-12", "a-c", "70/923"])
def test_a_range_and_a_fraction_are_printed_with_a_bar_as_long(said):
    assert strokes.LIKE_A_DASH.search(f"in {said}).")
    assert not strokes.LIKE_A_DASH.search("Ear-rings, well-to-do")
