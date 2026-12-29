"""What a page prints beside its lines, and what it leaves out (`harness/pdf/prints.py`)."""
from __future__ import annotations

from itertools import pairwise

import pytest
from lxml import etree

from harness.ns import TEI_NS
from harness.pdf import prints, sheet
from harness.pdf.place import place
from harness.pdf.shape import of
from harness.pdf.stream import Text

SHAPE = of({"page": [574, 835], "narrow": 1200, "heads": ["В. Г. БОГОРАЗЪ,", "МАТЕРІАЛЫ."]})


def _rec(text, y, x=600, right=2090, zone="MainZone-P", index=0):
    return {"text": text, "hpos": x, "width": right - x, "vpos": y - 40, "height": 50,
            "zone": zone, "index": index, "baseline": f"{x} {y} {right} {y}"}


def _recs(*some):
    return [r | {"index": i} for i, r in enumerate(some)]


def _text(body: str) -> Text:
    return Text(etree.fromstring(
        f'<TEI xmlns="{TEI_NS}"><text><body><div><pb n="2" xml:id="leaf-1-058"/>{body}'
        "</div></body></text></TEI>"))


def _ready(text, *some):
    return prints.ready(_recs(*some), text, "1-058")


def _place(recs):
    return place("1-058", recs, 300, lambda w, s: 1490 * .24 * s / 11, SHAPE)


@pytest.mark.parametrize("words, x, right, at", [
    ("5 мѣщаютъ. По приходѣ", 550, 2090, "left"), ("мѣщаютъ. По приходѣ 5", 600, 2150, "right")])
def test_a_number_in_the_margin_stands_there_and_not_in_its_line(words, x, right, at):
    text = _text('<p>Что за диво, <lb n="5"/>мѣщаютъ. По приходѣ домой</p>')
    recs = _ready(text, _rec("Что за диво,", 400), _rec(words, 460, x, right), _rec("домой", 520))
    leaf = _place(recs)
    assert {ln.text for ln in leaf.lines} == {"Что за диво,", "мѣщаютъ. По приходѣ", "домой", "5"}
    line, = [ln for ln in leaf.lines if ln.text.startswith("мѣщ")]
    number, = [ln for ln in leaf.lines if ln.text == "5"]
    assert (line.x, line.x + line.width) == pytest.approx((leaf.left, leaf.right), abs=3)
    assert number.y == line.y and number.size < line.size
    assert number.x < leaf.left - 5 if at == "left" else number.x > leaf.right + 3


@pytest.mark.parametrize("margin", ["", '<lb n="5"/>'])
def test_a_number_the_text_has_in_its_words_is_the_lines_own(margin):
    text = _text(f"<p>5 оленей и 20 {margin}</p>")
    assert [r["text"] for r in _ready(text, _rec("5 оленей и 20", 400))] == ["5 оленей и 20"]


def test_a_number_far_from_its_column_leaves_the_line_in_it():
    text = _text('<p>one two <lb n="5"/>three four five</p>')
    recs = _ready(text, _rec("one", 400, x=1380), _rec("two", 460, x=1380),
                  _rec("5 three", 520, x=600), _rec("four", 580, x=1380), _rec("five", 640, x=1380))
    assert [(r["text"], r["hpos"]) for r in recs if r["text"] in ("5", "three")] == [
        ("three", 1380), ("5", 600)]


def test_lines_left_out_are_said_in_the_webs_words_and_the_rest_moves_up():
    text = _text('<gap reason="not transcribed" unit="line" quantity="3"/><p>Russian one two</p>')
    recs = _ready(text, _rec("", 400, zone="DiscardZone"), _rec("", 460, zone="DiscardZone"),
                  _rec("", 520, zone="DiscardZone"), _rec("Russian one", 640), _rec("two", 700))
    said = [(r["text"], float(r["baseline"].split()[1])) for r in recs]
    assert said == [("[3 printed lines not transcribed here]", 400), ("Russian one", 490),
                    ("two", 550)]


def test_one_line_left_out_is_one_line_and_a_column_a_column():
    text = _text('<gap reason="not transcribed" unit="line" quantity="1"/>'
                 '<gap reason="not transcribed" unit="column" quantity="1"/><p>Russian</p>')
    recs = _ready(text, _rec("", 400, zone="DiscardZone"), _rec("Russian", 520))
    assert [r["text"] for r in recs] == ["[1 printed line not transcribed here]",
                                         "[a printed column not transcribed here]", "Russian"]


def test_a_stray_empty_line_is_no_omission():
    text = _text('<gap reason="not transcribed" unit="line" quantity="2"/><p>Russian</p>')
    recs = _ready(text, _rec("", 400, zone="DiscardZone"), _rec("", 460, zone="DiscardZone"),
                  _rec("Russian", 580), _rec("", 2400, zone="DiscardZone"))
    assert [r["text"] for r in recs] == ["[2 printed lines not transcribed here]", "Russian"]


def test_a_column_left_out_is_said_beside_the_other():
    text = _text('<p>Notes over both.</p><gap reason="not transcribed" unit="column" '
                 'quantity="1"/><p>Russian one two</p>')
    recs = _ready(text, _rec("Notes over both.", 400), _rec("Russian one", 520, x=1380),
                  _rec("two", 580, x=1380))
    gap, = [r for r in recs if r["text"].startswith("[a printed column")]
    assert (gap["hpos"], gap["baseline"].split()[1]) == (600, "520.0")
    assert [r["text"] for r in recs if r is not gap] == ["Notes over both.", "Russian one", "two"]


def test_an_omission_the_scan_has_no_place_for_is_refused():
    text = _text('<gap reason="not transcribed" unit="line" quantity="2"/><p>Russian</p>')
    with pytest.raises(ValueError, match="1-058.*not transcribed"):
        prints.ready([_rec("Russian", 580)], text, "1-058")


def test_a_note_opens_as_the_page_prints_it():
    text = _text('<p>Words.</p><note place="bottom" n="1" corresp="#leaf-1-058">Boas.</note>')
    assert "".join(c.ch for c in text.line("1-058", "1) Boas.")) == "1) Boas."


@pytest.mark.parametrize("folio, said", [
    ("2", ["2", "В. Г. БОГОРАЗЪ,", "I,1."]), ("65", ["I,1.", "МАТЕРІАЛЫ.", "65"])])
def test_a_book_may_have_running_heads_of_its_own(folio, said):
    heads = [_rec("2 Г. БОГОРАЗЪ, I,1.", 300, zone="RunningTitleZone")]
    assert prints.section(heads) == "I,1."
    over = sheet.over(sheet.Head("", "", prints.section(heads), folio), SHAPE)
    assert [o["words"] for o in over] == said
    assert [o["at"] for o in over] == ["left", "middle", "right"]


def test_what_the_text_says_is_a_note_is_in_the_smaller_type_however_far_apart_it_stands():
    text = _text(
        '<p>Что за диво!</p><p rend="attribution">Записано отъ чукчи.</p>'
        '<p><label type="notes">Примѣчанія къ № 1.</label></p><p>Приведенныя здѣсь.</p>'
        '<ab type="commentary"><note type="commentary" n="1"><label>1 (стр. 4).</label> умкы'
        "</note></ab></div><div><p>Что же, если</p>")
    recs = _ready(text, *(_rec(words, 400 + 70 * i) for i, words in enumerate((
        "Что за диво!", "Записано отъ чукчи.", "Примѣчанія къ № 1.", "Приведенныя здѣсь.",
        "1 (стр. 4). умкы", "Что же, если"))))
    assert [ln.kind for ln in _place(recs).lines] == ["body", *["table"] * 4, "body"]
    assert not any(c.label for c in text.line("1-058", "Примѣчанія къ № 1."))


def test_each_heading_is_found_at_its_first_printed_line():
    text = _text(
        "<head>1.</head><head>Ка́а</head><head>Заговоръ о дѣланіи. Бычачій заговоръ.</head>"
        '<p>Что за диво! <lb n="1"/>Что</p><p><label type="notes">Примѣчанія къ № 1.</label></p>'
        "</div><div><head>2.</head><head>Ка́а</head><head>Нѣтъ</head>")
    recs = _ready(text, *(_rec(words, 400 + 70 * i) for i, words in enumerate((
        "1.", "Ка́а", "Заговоръ о дѣланіи.", "Бычачій заговоръ.", "Что за диво!", "1 Что",
        "Примѣчанія къ № 1.", "2.", "Ка́а"))))
    lines = _place(recs).lines
    at = {i: ln.y for i, ln in enumerate(sorted(
        (ln for ln in lines if ln.kind != "number"), key=lambda ln: ln.y))}
    assert prints.levels(text, "1-058", lines) == [at[0], at[1], at[2], at[6], at[7], at[8], None]


def test_what_is_left_out_stands_where_its_first_line_did_and_not_a_speck_over_it():
    """1-075: at the end of the block's first line, the width of a letter."""
    text = _text('<gap reason="not transcribed" unit="line" quantity="2"/><p>Russian</p>')
    recs = _ready(text, _rec("", 380, 1900, 1920, zone="DiscardZone"),
                  _rec("", 400, 700, 2090, zone="DiscardZone"),
                  _rec("", 460, 600, 2090, zone="DiscardZone"), _rec("Russian", 580))
    assert (recs[0]["hpos"], recs[0]["width"], recs[0]["baseline"].split()[1]) == (700, 1390, "400.0")


def _said(recs):
    return [(r["text"], r["hpos"], r["hpos"] + r["width"]) for r in recs]


def test_a_line_the_scans_reader_took_for_two_is_one():
    """1-294 and 1-398: the second begins under the end of the first, or half a line up."""
    recs = _layer(_rec("all of a line", 400), _rec("«На", 440, 1990, 2090),
                  _rec("«Куда?» —", 466, 600, 1960), _rec("море.» all of another", 526))
    assert _said(recs) == [("all of a line", 600, 2090), ("«Куда?» — «На", 600, 2090),
                           ("море.» all of another", 600, 2090)]
    assert float(recs[1]["baseline"].split()[1]) == 443
    recs = _layer(_rec("all of a line", 400), _rec("оленямъ твоимъ", 460, 600, 1290),
                  _rec("!» сказалъ", 461, 1180, 2090), _rec("all", 520))
    assert recs[1]["text"] == "оленямъ твоимъ!» сказалъ"


def _layer(*some):
    """As a PDF's text layer has them: the bottom of each box for a baseline."""
    return prints.mended(_recs(*(r | {"vpos": r["vpos"] - 10} for r in some)))


def test_two_columns_stay_two():
    some = [_rec(w, y, x, x + 720) for y in (400, 460, 520) for w, x in (("one", 600), ("two", 1370))]
    assert len(_layer(*some)) == 6


def test_a_sliver_that_repeats_the_line_it_is_in_is_not_set():
    """1-049: `с]сія`, inside a line that has it."""
    recs = _layer(_rec("Надеется [Рос]сія Что", 400), _rec("с]сія", 398, 1100, 1140),
                  _rec("Что Вы", 460))
    assert [r["text"] for r in recs] == ["Надеется [Рос]сія Что", "Что Вы"]


def test_a_number_keeps_clear_of_its_line():
    text = _text('<p>люди <lb n="10"/>сироткѣ: «Дитя!»</p>')
    recs = _ready(text, _rec("люди", 400), _rec("10 сироткѣ: «Дитя!»", 460, 574, 2090))
    number, = [r for r in recs if r["text"] == "10"]
    assert number["hpos"] <= 600 - 10 - 2 * 18


def test_each_of_two_columns_left_out_is_said_beside_its_own():
    """1-204: the end of one oath, and the next under it; and a speck in the margin."""
    gap = '<gap reason="not transcribed" unit="column" quantity="1"/>'
    text = _text(f"{gap}<p>one two</p>{gap}<p>three four</p>")
    recs = _ready(text, _rec("148", 300, zone="RunningTitleZone"),
                  _rec("one", 400, 1380), _rec("two", 460, 1380),
                  _rec("three", 1000, 1380), _rec("four", 1060, 1380),
                  _rec("", 800, 700, 720, zone="DiscardZone"))
    assert [(r["hpos"], float(r["baseline"].split()[1])) for r in recs if r["text"][0] == "["] == [
        (600, 400), (600, 1000)]
    assert [float(r["baseline"].split()[1]) for r in recs if r["text"][0] != "["] == [
        300, 400, 460, 1000, 1060]


def test_a_text_layers_lines_stand_on_one_pitch():
    """Its baselines are the bottoms of its boxes, and a box may be half as tall again."""
    tall = [50, 52, 50, 74, 68, 50, 50]
    recs = [{"text": "w" * 60, "hpos": 640, "width": 1490, "vpos": 460 + 62 * i - h, "height": h,
             "baseline": f"640 {460 + 62 * i} 2130 {460 + 62 * i}", "zone": "MainZone-P", "index": i}
            for i, h in enumerate(tall)]
    recs[3]["vpos"] -= 10
    recs[3]["baseline"] = "640 636 2130 636"
    said = [ln.y for ln in place("1-294", prints.mended(recs), 300, lambda w, s: 340 * s / 11).lines]
    steps = [b - a for a, b in pairwise(said)]
    assert max(steps) - min(steps) < .5


def test_lines_drawn_on_their_letters_are_as_they_were():
    recs = [{"text": "a", "hpos": 0, "width": 9, "vpos": 60 * i, "height": 50,
             "baseline": f"0 {60 * i + 35} 9 {60 * i + 35}"} for i in range(4)]
    assert prints.mended(recs) == recs


def test_a_line_in_three_pieces_is_one_and_the_line_over_it_stays_where_it_was():
    """1-229: `разговаривалъ».`, a dash, and the rest, whose box is taller."""
    recs = _layer(_rec("all of a line", 400), _rec("another", 462), _rec("разговаривалъ».", 526, 600, 910),
                  _rec("—", 504, 936, 976), _rec("«Что говоритъ?»", 518, 1003, 2090),
                  _rec("a third", 586), _rec("a fourth", 648))
    assert [r["text"] for r in recs] == ["all of a line", "another", "разговаривалъ». — «Что говоритъ?»",
                                         "a third", "a fourth"]
    assert abs(float(recs[1]["baseline"].split()[1]) - 442) < 5


def test_a_column_left_out_that_was_longer_is_said_beside_its_own_too():
    """1-204: nine lines of the Chukchi stand under the end of the Russian."""
    text = _text('<gap reason="not transcribed" unit="column" quantity="1"/><p>one two</p>')
    recs = _ready(text, _rec("148", 300, zone="RunningTitleZone"), _rec("one", 400, 1380),
                  _rec("two", 460, 1380), _rec("", 520, 600, 1310), _rec("", 580, 600, 1310))
    assert [(r["hpos"], float(r["baseline"].split()[1])) for r in recs[1:]] == [
        (600, 400), (1380, 400), (1380, 460)]


def test_a_box_wider_than_its_column_is_cut_to_it():
    """1-100: a line's box reaches the edges of the leaf."""
    recs = _layer(*(_rec("a line of it", 400 + 62 * i) for i in range(3)),
                  _rec("all the people", 586, -3, 2300), _rec("5 with a number", 648, 550, 2090),
                  _rec("·", 710, -6, 16))
    assert _said(recs)[3:] == [("all the people", 600, 2090), ("5 with a number", 550, 2090),
                               ("·", -6, 16)]


def test_a_full_line_beside_a_narrow_column_keeps_its_width():
    """1-203: the end of a two-column text, and full lines after it."""
    recs = _layer(*(_rec("half a line", 400 + 62 * i, 1084, 1833) for i in range(5)),
                  *(_rec("a full line", 800 + 62 * i, 340, 1834) for i in range(3)))
    assert _said(recs)[5:] == [("a full line", 340, 1834)] * 3


def test_the_pieces_of_a_number_down_the_margin_are_one():
    """1-048: `№ 37.` lies in three boxes, each in the one before."""
    note = "MarginTextZone-Notes"
    recs = _layer(_rec("№", 400, 530, 645, note), _rec("37", 400, 548, 592, note),
                  _rec(".", 417, 576, 592, note), _rec("a man who has a bow", 400, 645, 1445, note),
                  _rec("under it", 455, 680, 1445, note))
    assert _said(recs) == [("№ 37.", 530, 645), ("a man who has a bow", 645, 1445),
                           ("under it", 680, 1445)]


def test_a_line_that_ends_in_a_dash_reaches_the_margin():
    """1-181 and 1-253: the box stops before the dash."""
    recs = _layer(*(_rec("a full line", 400 + 62 * i) for i in range(3)),
                  _rec("“What?” —", 586, 600, 2010), _rec("the end of it.", 648, 600, 2010),
                  _rec("said —", 710, 600, 1200))
    assert [r[2] for r in _said(recs)[3:]] == [2090, 2010, 1200]


def test_a_column_and_lines_left_out_of_one_page_are_each_said_in_its_place():
    """1-205: the end of an oath in two columns, and under its notes another text."""
    text = _text('<gap reason="not transcribed" unit="column" quantity="1"/><p>the oath</p>'
                 '<p>Notes over both.</p><gap reason="not transcribed" unit="line" quantity="2"/>'
                 "<p>Russian</p>")
    recs = _ready(text, _rec("the oath", 420, 1380), _rec("Notes over both.", 700),
                  _rec("", 800, zone="DiscardZone"), _rec("", 860, zone="DiscardZone"),
                  _rec("Russian", 1000))
    assert [(r["text"], r["hpos"], float(r["baseline"].split()[1])) for r in recs] == [
        ("[a printed column not transcribed here]", 600, 420), ("the oath", 1380, 420),
        ("Notes over both.", 600, 700), ("[2 printed lines not transcribed here]", 600, 800),
        ("Russian", 600, 890)]


def test_a_line_the_mending_loses_is_told_and_a_repeated_sliver_is_not():
    recs = _recs(_rec("Надеется [Рос]сія Что", 400), _rec("с]сія", 398), _rec("Вы", 460))
    whole, sliver, last = recs
    assert prints.lost(recs, [whole, last]) == ""
    assert prints.lost(recs, [whole]) == "Вы"
