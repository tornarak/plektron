"""A text beside its translation in two columns (`harness/columns.py`)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from harness import columns, layout
from harness.columns import LEFT, RIGHT

PAGE = "1-001"
#: The printed line, and each column's edge.
X, L, R = 500, 100, 520


def _rec(i: int, x: int, y: int, text: str = "word", w: int = 360) -> dict:
    return {"index": i, "line_id": f"l{i}", "hpos": x, "vpos": y, "width": w, "height": 30,
            "text": text}


@pytest.fixture
def root(tmp_path):
    """A page 1000 by 1500 at 300 dpi: a line from 100 to 700, a title, a line from 1000 to 1300."""
    img = Image.new("L", (1000, 1500), 255)
    d = ImageDraw.Draw(img)
    d.rectangle([X - 1, 100, X + 1, 700], fill=0)
    d.rectangle([X - 1, 1000, X + 1, 1300], fill=0)
    d.rectangle([450, 850, 458, 890], fill=0)           # a letter of the title
    (tmp_path / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "native_langs": ["ckt"], "two_columns": [PAGE]}))
    (tmp_path / "scans").mkdir()
    for ref in (PAGE, "1-002"):
        img.save(tmp_path / "scans" / f"chukchi-{ref}.png")
    return tmp_path


def _page() -> list[dict]:
    """Down the page as the machine has it, the two columns by turns."""
    rows = [(L, 110), (R, 110), (L, 160), (R, 160), (L + 50, 210), (L, 260), (R + 50, 260), (R, 310),
            (L, 310), (300, 855), (L + 50, 1010), (R + 50, 1010), (L, 1060)]
    return [_rec(i, x, y) for i, (x, y) in enumerate(rows)]


def test_the_printed_line_is_found_and_a_title_ends_it(root):
    a, b = columns.stretches(PAGE, root)
    assert abs(a.top - 100) < 25 and abs(a.foot - 700) < 25 and abs(a.x(400) - X) < 2
    assert abs(b.top - 1000) < 25 and abs(b.foot - 1300) < 25


@pytest.mark.parametrize("words, held", [
    ([(100, 470), (520, 880)], True),           # two columns still
    ([(100, 496), (504, 880)], False),          # "Told by …", a word's space where the line was
    ([(100, 470)], False)])
def test_a_row_the_printed_line_stops_short_of_is_in_the_columns(root, words, held):
    scan = root / "scans" / f"chukchi-{PAGE}.png"
    with Image.open(scan) as img:
        d = ImageDraw.Draw(img)
        for a, b in words:
            d.rectangle([a, 722, b, 750], fill=0)
        img.save(scan)
    assert (columns.stretches(PAGE, root)[0].foot >= 750) is held


def test_a_note_under_its_own_line_is_not_in_the_columns(root):
    scan = root / "scans" / f"chukchi-{PAGE}.png"
    with Image.open(scan) as img:
        d = ImageDraw.Draw(img)
        d.rectangle([100, 712, 880, 714], fill=0)
        for a, b in ((100, 470), (520, 880)):
            d.rectangle([a, 725, b, 750], fill=0)
        img.save(scan)
    assert columns.stretches(PAGE, root)[0].foot < 712


def test_a_row_the_printed_line_begins_short_of_is_in_the_columns(root):
    scan = root / "scans" / f"chukchi-{PAGE}.png"
    with Image.open(scan) as img:
        d = ImageDraw.Draw(img)
        for a, b in ((100, 470), (520, 880)):
            d.rectangle([a, 955, b, 980], fill=0)
        img.save(scan)
    assert columns.stretches(PAGE, root)[1].top <= 955


@pytest.mark.parametrize("high, held", [(52, True), (40, False)])
def test_a_broken_piece_at_the_lines_end_is_the_line_and_a_letter_is_not(root, high, held):
    scan = root / "scans" / f"chukchi-{PAGE}.png"
    with Image.open(scan) as img:
        ImageDraw.Draw(img).rectangle([X - 1, 712, X + 1, 712 + high], fill=0)
        img.save(scan)
    assert (columns.stretches(PAGE, root)[0].foot >= 712 + high) is held


def test_a_page_the_manifest_does_not_name_has_no_columns(root):
    assert columns.stretches("1-002", root) == ()
    assert columns.order(recs := _page(), "1-002", root) is recs


def test_each_paragraph_is_read_before_the_one_that_opens_beside_it(root):
    """The second pair opens a row apart, as the foot of a page often does."""
    at = columns.places(_page(), PAGE, root)
    assert [(at[f"l{i}"].side, at[f"l{i}"].pair) for i in (0, 1, 4, 6)] == [
        (LEFT, 0), (RIGHT, 0), (LEFT, 1), (RIGHT, 1)]
    assert "l9" not in at and at["l10"].stretch == 1
    assert [r["index"] for r in columns.order(_page(), PAGE, root)] == [
        0, 2, 1, 3, 4, 5, 8, 6, 7, 9, 10, 12, 11]


def test_the_printed_line_is_followed_to_both_its_ends(root):
    boxes = columns.printed_line(PAGE, root)
    a, _ = columns.stretches(PAGE, root)
    assert all(x < X < x + w for x, _, w, _ in boxes)
    assert min(y for _, y, _, _ in boxes) == a.top
    assert columns.printed_line("1-002", root) == []


def test_openings_are_paired_in_order_and_one_with_no_fellow_is_left_over():
    assert columns.openings([100, 500, 900], [100, 530, 900], 30) == [(0, 0), (1, 1), (2, 2)]
    assert columns.openings([100, 500, 900], [100, 900], 30) == [(0, 0), (2, 1)]
    assert columns.openings([100], [400], 30) == []
    assert columns.openings([], [400], 30) == []


def test_a_page_opens_as_both_its_columns_do(root):
    recs = _page()
    assert columns.opens(recs, PAGE, root) == "continued"
    recs[1]["hpos"] += 50
    assert columns.opens(recs, PAGE, root) == ""
    recs[0]["hpos"] += 50
    assert columns.opens(recs, PAGE, root) == "fresh"


def test_a_line_run_over_the_printed_one_is_cut_there_and_a_title_is_not(root):
    from kraken.containers import BaselineLine

    def line(x0, x1, y):
        return BaselineLine(id="", baseline=[(x0, y + 25), (x1, y + 25)],
                            boundary=[(x0, y), (x1, y), (x1, y + 30), (x0, y + 30), (x0, y)])
    scan = root / "scans" / f"chukchi-{PAGE}.png"
    with Image.open(scan) as img:
        d = ImageDraw.Draw(img)
        d.rectangle([100, 115, 470, 135], fill=0)
        d.rectangle([570, 115, 880, 135], fill=0)       # the right column opens a paragraph
        img.save(scan)
    found = [line(100, 880, 110), line(100, 490, 160), line(300, 700, 855)]
    a, b, *rest = columns.cut(found, PAGE, root)
    assert abs(min(p[0] for p in b.boundary) - 570) < 10
    assert rest == found[1:]
    assert max(p[0] for p in a.boundary) < X < min(p[0] for p in b.boundary)
    assert a.baseline[0] == (100, 135) and a.baseline[-1][0] < X < b.baseline[0][0]
    assert columns.cut(found, "1-002", root) == found


def _book(root, monkeypatch, recs, rows):
    monkeypatch.setattr("harness.text.book", lambda _root: SimpleNamespace(
        lines=lambda ref: recs, rows=lambda ref: ([(None, rows)], [])))


def test_the_draft_is_a_row_to_a_pair_and_a_paragraph_alone_stays_in_its_cell(root, monkeypatch):
    recs = columns.order([_rec(0, L, 110), _rec(1, R, 110), _rec(2, L + 50, 160), _rec(3, R + 50, 160),
                          _rec(6, L, 210), _rec(7, R, 210), _rec(4, L + 50, 460), _rec(5, L, 510),
                          _rec(8, L, 560), _rec(9, R, 560), _rec(10, R, 610)], PAGE, root)
    for n, r in enumerate(recs):
        r["index"] = n
    _book(root, monkeypatch, recs, [(r["index"], r["line_id"]) for r in recs])
    assert columns.structure(root, PAGE, recs[0]["line_id"], recs[-1]["line_id"]) == (
        '<table type="columns">\n'
        "    <row><cell>l0</cell><cell>l1</cell></row>\n"
        "    <row><cell><p>l2 l6</p><p>l4 l5 l8</p></cell><cell>l3 l7 l9 l10</cell></row>\n"
        "  </table>")


def test_a_band_that_takes_in_the_title_is_not_drafted(root, monkeypatch):
    recs = columns.order(_page(), PAGE, root)
    for n, r in enumerate(recs):
        r["index"] = n
    _book(root, monkeypatch, recs, [(r["index"], "x") for r in recs])
    assert columns.structure(root, PAGE, "l0", "l11") == ""
    assert columns.structure(root, PAGE, "l10", "l11").startswith('<table type="columns">')


def test_a_broken_word_goes_on_in_its_own_column():
    from harness.text import Book, _tokens
    book = Book.__new__(Book)
    book.lead, book.joins = False, {}

    def row(line, text, side):
        return [w | {"side": side} for w in _tokens(line, text)]
    got = book._joined([row("a", "the car-", LEFT), row("b", "cass mu-", LEFT),
                        row("c", "Eˊn-", RIGHT), row("d", "men qol", RIGHT)])
    assert [w["text"] for w in got] == ["the", "car-cass", "mu-", "Eˊn-men", "qol"]


def test_a_page_turn_may_break_a_word_in_each_column():
    from harness.text import Book, _tokens
    book = Book.__new__(Book)
    book.lead, book.joins, book.attribution = False, {}, None

    def words(line, text, side, **more):
        return [w | {"side": side} | more for w in _tokens(line, text)]
    foot = words("a", "one car-", LEFT) + words("b", "qol eˊn-", RIGHT)
    head = words("c", "cass is", LEFT, goes_on=True) + words("d", "men im", RIGHT, goes_on=True)
    pages = {"1-001": foot, "1-002": head}
    book.next, book.gap = lambda ref: "1-002", lambda ref: "continued"
    book.cut = lambda ref: {"blocks": [{"kind": "other", "label": "MainZone-Other",
                                        "words": pages[ref]}]}
    assert [(a["text"], b["text"]) for a, b in book._turn("1-001")] == [
        ("car-", "cass"), ("eˊn-", "men")]
    for w in head[:2]:
        del w["goes_on"]                        # the left column opens a paragraph
    assert [a["text"] for a, _ in book._turn("1-001")] == ["eˊn-"]


def test_the_table_is_shown_as_two_columns():
    from lxml import etree

    from harness.tei_html import Renderer
    table = etree.fromstring('<table xmlns="http://www.tei-c.org/ns/1.0" type="columns"><row/></table>')
    r = Renderer.__new__(Renderer)
    r.element = lambda el: "<tr></tr>"
    assert r.el_table(table) == '<table class="text columns"><tr></tr></table>'


@pytest.mark.parametrize("said", [True, "1-001", ["66"], [66]])
def test_a_manifest_names_the_pages(root, said):
    (root / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "native_langs": ["ckt"], "two_columns": said}))
    layout._project.cache_clear()
    with pytest.raises(layout.ProjectError, match="two_columns"):
        layout.two_columns(root, PAGE)
