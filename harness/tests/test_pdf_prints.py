"""What a page prints beside its lines, and what it leaves out (`harness/pdf/prints.py`)."""
from __future__ import annotations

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
