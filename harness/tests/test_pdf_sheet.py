"""What stands on a leaf of the PDF (`harness/pdf/sheet.py`)."""
from __future__ import annotations

import pytest
from lxml import etree

from harness.ns import TEI_NS
from harness.pdf import sheet
from harness.pdf.place import place
from harness.pdf.shape import Shape
from harness.pdf.sheet import Head, Mark, Shown, said
from harness.pdf.stream import Text


def _text(inner: str, ref: str = "2-033") -> Text:
    return Text(etree.fromstring(
        f'<TEI xmlns="{TEI_NS}"><text><body><div><pb xml:id="leaf-{ref}"/>{inner}</div></body>'
        '</text></TEI>'))


def _recs(*words, zone="MainZone-P"):
    out = []
    for i, w in enumerate(words):
        w, x, right, z = (w, 366, 2146, zone) if isinstance(w, str) else w
        y = 600 + 60 * i
        out.append({"text": w, "hpos": x, "width": right - x, "zone": z, "index": i,
                    "baseline": f"{x} {y} {right} {y}"})
    return out


def _leaf(inner, recs, ref="2-033", head=None, shown=(), marks=()) -> dict:
    leaf = place(ref, recs, 518, lambda words, size: 427.2 * size / 15.05)
    return sheet.leaf(leaf, _text(inner, ref), head, list(shown), list(marks))


def _links(runs) -> list[tuple[str, str, str]]:
    return [(cls, to, "".join(w for w, _ in parts)) for to, cls, parts in runs if to]


def _faced(runs, face: str) -> list[str]:
    return [w for _, _, parts in runs for w, f in parts if f == face]


def test_a_linked_word_is_one_link_and_says_what_it_leads_to():
    line, = _leaf('the <rs ref="people:reindeer-koryak">Reindeer Koryak</rs>, '
                  '<foreign corresp="#word-x">ñaˊw</foreign><ref type="note" target="#n1">¹'
                  '</ref> <ref target="#leaf-1-088">62</ref>',
                  _recs("the Reindeer Koryak, ñaˊw¹ 62"))["lines"]
    assert _links(line["runs"]) == [
        ("people", "#people.reindeer-koryak", "Reindeer Koryak"),
        ("word", "#word-x", "ñaˊw"), ("noteref", "#n1", "¹"), ("xref", "#leaf-1-088", "62")]


def test_a_line_stands_on_its_baseline():
    line, = _leaf("Text.", _recs("Text."))["lines"]
    assert line["y"] == pytest.approx(92 + (600 - 518) * .2508, abs=.01)


def test_a_run_in_heading_is_in_small_capitals():
    line, = _leaf("<p><label>STAGES OF DEVELOPMENT.</label> — The</p>",
                  _recs("STAGES OF DEVELOPMENT. — The"))["lines"]
    assert said(line["runs"]).casefold() == "stages of development. — the"
    assert _faced(line["runs"], "sc") == ["tages of", "evelopment."]


def test_a_run_in_heading_in_title_case_is_italic():
    line, = _leaf("<p><label>System of Winds.</label> — The</p>",
                  _recs("System of Winds. — The"))["lines"]
    assert _faced(line["runs"], "it") == ["System of Winds."]


def test_a_centred_heading_is_in_small_capitals():
    line = _leaf("<p>Birth.</p>", _recs(("BIRTH.", 1180, 1330, "MainZone-Other"),
                                        ("BIRTH.", 366, 2146, "MainZone-P")))["lines"][0]
    assert said(line["runs"]) == "Birth." and line["how"] == "centre"


def test_a_figures_letters_are_italic():
    line, = _leaf("(Fig. 32, a, d-h) and Fig. 33, and",
                  _recs("(Fig. 32, a, d-h) and Fig. 33, and"))["lines"]
    assert _faced(line["runs"], "it") == ["a", "d", "h"]


def test_a_sentences_end_is_wider_than_a_space():
    line, = _leaf("He came. Then Mr. Boas left.", _recs("He came. Then Mr. Boas left."))["lines"]
    assert _faced(line["runs"], "gap") == [""]
    assert said(line["runs"]) == "He came. Then Mr. Boas left."


HEAD = Head("BOGORAS, THE CHUKCHEE.", "XII. Religious Ideas", "Spirits", "306")


@pytest.mark.parametrize("folio, over", [
    ("306", ["306", "BOGORAS, THE CHUKCHEE.", "XII. Religious Ideas"]),
    ("307", ["XII. Religious Ideas", "SPIRITS.", "307"])])
def test_an_even_and_an_odd_running_head(folio, over):
    page = _leaf("x", _recs("x"), head=Head(HEAD.title, HEAD.chapter, "Spirits", folio))
    assert [h["words"] for h in page["over"]] == over


def test_a_chapters_first_page_has_its_number_at_the_foot():
    page = _leaf("x", _recs("x", ("[277]", 1220, 1290, "QuireMarksZone")))
    assert page["over"] == []
    foot = page["lines"][-1]
    assert (said(foot["runs"]), foot["how"]) == ("[277]", "centre")


def test_a_caption_is_set_with_its_links():
    cap, = _leaf('<figure><figDesc>Fig. 206. A <foreign corresp="#word-k">Keˊlᴇ</foreign>.'
                 '</figDesc></figure>x', _recs("x"),
                 shown=[Shown((400, 900, 1000, 60), words=["Fig. 206. A Keˊlᴇ."])])["shown"]
    assert [said(r) for r in cap["caption"]] == ["Fig. 206. A Keˊlᴇ."]
    assert _links(cap["caption"][0]) == [("word", "#word-k", "Keˊlᴇ")]


def test_a_captions_lines_are_the_prints():
    cap, = _leaf('<figure><figDesc>Fig. 3. Cake of Brick-Tea. Length, 24 cm.</figDesc></figure>x',
                 _recs("x"), shown=[Shown((400, 900, 1000, 96),
                                          words=["Fig. 3. Cake of Brick-", "Tea. Length, 24 cm."])]
                 )["shown"]
    assert [said(r) for r in cap["caption"]] == ["Fig. 3. Cake of Brick-", "Tea. Length, 24 cm."]


def test_a_caption_of_several_lines_keeps_off_the_text_beside_it():
    text = "<figure><figDesc>Fig. 3. Brick-Tea.</figDesc></figure>x"
    several, one = (_leaf(text, _recs("x"), shown=[Shown((400, 900, 1000, 96), words=words)])
                    ["shown"][0] for words in (["Fig. 3. Brick-", "Tea."], ["Fig. 3. Brick-Tea."]))
    assert several["w"] == 240 < one["w"]


def test_a_caption_nobody_read_whole_is_cut_from_the_scan():
    cap, = _leaf("x", _recs("x"), shown=[Shown((400, 900, 1000, 60), "cap.png",
                                               ["Fig. 2 (??/????", "A)."])])["shown"]
    assert "caption" not in cap
    assert (cap["picture"], cap["alt"]) == ("cap.png", "Fig. 2 (??/???? A).")


def test_a_picture_keeps_its_shape():
    one, = _leaf("x", _recs("x"), shown=[Shown((400, 900, 1000, 500), "a.png")])["shown"]
    assert (one["w"], one["h"]) == (240, 120)


def test_a_picture_printed_sideways_stays_so():
    img, cap = _leaf('<figure><figDesc>Fig. 1. Fair.</figDesc></figure>x', _recs("x"),
                     shown=[Shown((400, 900, 500, 1000), "a.png", turn=90),
                            Shown((950, 900, 60, 1000), words=["Fig. 1. Fair."], turn=90)]
                     )["shown"]
    assert (img["w"], img["h"], img["turn"]) == (240, 120, -90)
    assert (cap["h"], cap["turn"]) == (14.4, -90)


def test_two_cells_on_one_line_stand_in_their_columns():
    page = _leaf("<table><row><cell>Yeˊtɪlɪn,</cell><cell>The One Coming.</cell></row>"
                 "<row><cell>Atčɪˊɪrgɪn,</cell><cell>The Hidden One.</cell></row></table>",
                 _recs(("Yeˊtɪlɪn,", 480, 700, "MainZone-Other"),
                       ("The One Coming.", 1100, 1400, "MainZone-Other"),
                       ("Atčɪˊɪrgɪn, The Hidden One.", 480, 1400, "MainZone-Other")))
    at = {said(ln["runs"]): ln["x"] for ln in page["lines"]}
    assert at["The Hidden One."] == at["The One Coming."]
    assert at["Atčɪˊɪrgɪn,"] == at["Yeˊtɪlɪn,"]


def test_a_part_of_a_line_stands_to_the_right_of_the_part_before_it():
    """Two pairs of columns side by side: the second pair's own second is the nearest."""
    row = "<row><cell>{}</cell><cell>{}</cell></row>"
    page = _leaf("<table>" + row.format("Yeˊtɪlɪn,", "The One Coming.")
                 + row.format("Raˊhtɪlɪn,", "The One at Home.") + "</table><table>"
                 + row.format("Atčɪˊɪrgɪn,", "The Hidden One.")
                 + row.format("Omrɪlqoˊt,", "The One Standing.") + "</table>",
                 _recs(("Yeˊtɪlɪn,", 480, 700, "MainZone-Other"),
                       ("The One Coming.", 700, 1000, "MainZone-Other"),
                       ("Raˊhtɪlɪn,", 480, 700, "MainZone-Other"),
                       ("The One at Home.", 700, 1000, "MainZone-Other"),
                       ("Atčɪˊɪrgɪn, The Hidden One.", 1200, 1770, "MainZone-Other"),
                       ("Omrɪlqoˊt,", 1200, 1400, "MainZone-Other"),
                       ("The One Standing.", 1450, 1800, "MainZone-Other")))
    at = {said(ln["runs"]): ln["x"] for ln in page["lines"]}
    assert at["The Hidden One."] == at["The One Standing."] > at["Atčɪˊɪrgɪn,"]


def test_a_cells_edge_is_inside_its_line_and_past_the_cell_before_it():
    """A heading over two columns stands over neither, and a long first cell runs past the
    edge of the second."""
    row = "<row><cell>{}</cell><cell>{}</cell><cell>{}</cell></row>"
    page = _leaf("<table><row><cell/><cell>Low.</cell><cell>High.</cell></row>"
                 + row.format("Spring", "13.06", "(8.49)")
                 + row.format("A very long name of a season indeed", "10.37", "") + "</table>",
                 _recs(("Low.", 1000, 1090, "MainZone-Other"),
                       ("High.", 1700, 1800, "MainZone-Other"),
                       ("Spring 13.06 (8.49)", 480, 1500, "MainZone-Other"),
                       ("A very long name of a season indeed 10.37", 480, 1150,
                        "MainZone-Other")))
    assert [said(ln["runs"]) for ln in page["lines"]] == [
        "Low.", "High.", "Spring", "13.06", "(8.49)",
        "A very long name of a season indeed\u200310.37"]


def test_what_dots_lead_to_ends_where_its_line_does():
    """The scan's line takes in the dots, which are not in its text."""
    row = "<row><cell>{}</cell><cell>{}</cell></row>"
    page = _leaf("<table>" + row.format("1 gray fox", "2 red foxes.")
                 + row.format("1 lynx", "3 red foxes.") + "</table>",
                 _recs(("1 gray fox", 480, 700, "MainZone-Other"),
                       ("2 red foxes.", 760, 2000, "MainZone-Other"),
                       ("1 lynx 3 red foxes.", 480, 2000, "MainZone-Other")))
    assert [(said(ln["runs"]), ln["how"], ln["x"] + ln["w"]) for ln in page["lines"]
            if "red" in said(ln["runs"])] == [
        ("2 red foxes.", "right", pytest.approx(488.4)),
        ("3 red foxes.", "right", pytest.approx(488.4))]


def _ends(page) -> dict:
    return {said(ln["runs"]): (ln["how"], round(ln["x"]), round(ln["x"] + ln["w"]))
            for ln in page["lines"]}


def test_a_cell_in_the_middle_ends_where_its_column_does_on_another_row():
    """p. 714: two pairs of columns, and the row above is one line of the scan."""
    row = "<row><cell>{}</cell><cell>{}</cell><cell>{}</cell><cell>{}</cell></row>"
    page = _leaf("<table>" + row.format("Asses", "001", "Corn", "002")
                 + row.format("Camels", "003", "Tanneries", "004") + "</table>",
                 _recs(("Asses 001 Corn 002", 480, 2230, "MainZone-Other"),
                       ("Camels 003", 480, 1300, "MainZone-Other"),
                       ("Tanneries 004", 1400, 2230, "MainZone-Other")))
    at = _ends(page)
    assert at["001"][0] == at["003"][0] == "right" and at["001"][2] == at["003"][2]
    assert at["Corn"][1] == at["Tanneries"][1]
    assert at["002"][2] == at["004"][2]


def test_a_cell_of_no_known_place_goes_with_the_one_after_it():
    """p. 24: a heading over two columns shows where neither begins."""
    page = _leaf('<table><row><cell/><cell cols="2">Nishne.</cell></row>'
                 "<row><cell>Winter</cell><cell>32 C.</cell><cell>(27 F.)</cell></row></table>",
                 _recs(("Nishne.", 1300, 1500, "MainZone-Other"),
                       ("Winter 32 C. (27 F.)", 480, 1700, "MainZone-Other")))
    at = _ends(page)
    assert at["32 C.\u2003(27 F.)"][0] == "right" and "Winter" in at


def test_a_short_cell_in_a_box_a_little_wide_is_not_led_to():
    """p. 515: "Vaˊlᴇ," begins the second pair of columns."""
    page = _leaf("<table><row><cell>Spear,</cell><cell>Vale,</cell></row></table>",
                 _recs(("Spear,", 480, 620, "MainZone-Other"),
                       ("Vale,", 1400, 1560, "MainZone-Other")))
    assert _ends(page)["Vale,"][0] != "right"


def test_a_cell_does_not_touch_the_one_before_it():
    """p. 515: a name as long as its column is wide."""
    row = "<row><cell>{}</cell><cell>{}</cell></row>"
    page = _leaf("<table>" + row.format("Stone,", "Spear.")
                 + row.format("Wukwuqaiqa,", "Little Stone.") + "</table>",
                 _recs(("Stone,", 480, 600, "MainZone-Other"),
                       ("Spear.", 710, 830, "MainZone-Other"),
                       ("Wukwuqaiqa, Little Stone.", 480, 990, "MainZone-Other")))
    at = _ends(page)
    assert at["Little Stone."][0] == "right"


def test_a_last_cell_ends_where_its_line_does_whatever_stands_over_it():
    """p. 703: the heading of the column begins well before its figures."""
    row = "<row><cell>{}</cell><cell>{}</cell></row>"
    page = _leaf("<table>" + row.format("", "Chukchee Equivalent.")
                 + row.format("1 parkee", "1 red fox.") + "</table>",
                 _recs(("Chukchee Equivalent.", 1600, 2040, "MainZone-Other"),
                       ("1 parkee 1 red fox.", 480, 1867, "MainZone-Other")))
    at = _ends(page)
    assert at["1 red fox."][0] == "right" and at["1 red fox."][2] < at["Chukchee Equivalent."][2]


def test_the_rule_over_the_notes_is_under_the_last_picture():
    page = _leaf('<p>Scissors</p><p>Teit</p>',
                 _recs("Scissors", ("Teit", 480, 700, "MarginTextZone"))[:1]
                 + [_recs("x", ("Teit", 480, 700, "MarginTextZone"))[1] | {
                     "baseline": "480 1500 700 1500"}],
                 shown=[Shown((400, 900, 1000, 500), picture="p.png")])
    picture, = page["shown"]
    assert picture["y"] + picture["h"] < page["rule"] < page["lines"][1]["y"]


def test_a_picture_printed_over_the_running_head_keeps_its_place():
    """Fig. 33: the head is on the picture already."""
    head = Head("BOGORAS, THE CHUKCHEE.", "VI. Hunting", "Seal-Hunting", "117")
    page = _leaf("Scissors", _recs("Scissors"), head=head,
                 shown=[Shown((700, 500, 1100, 800), picture="p.png")])
    assert [o["words"] for o in page["over"] if o["words"]] == ["VI. Hunting", "117"]


def test_marks_stand_in_the_outer_margin():
    marks = [Mark("Notice: Animism", "notice.animism"), Mark("Supplement: Names", "supplement.x")]
    odd = _leaf("x", _recs("x"), marks=marks, head=Head("B", "C", "", "307"))["marks"]
    even = _leaf("x", _recs("x"), marks=marks, head=Head("B", "C", "", "306"))["marks"]
    assert odd["said"] == [["Notice: Animism", "#notice.animism"],
                           ["Supplement: Names", "#supplement.x"]]
    assert odd["x"] > 490 and even["x"] < 60


def test_a_plate_has_its_number_and_the_books_name():
    page = sheet.plate(
        _text("<figure><figDesc>Fig. 1. Fair.</figDesc></figure>", "1-081"), "1-081",
        [Shown((300, 400, 2000, 1300), "a.png"),
         Shown((300, 1750, 2000, 60), words=["Fig. 1. Fair."])],
        ("Jesup North Pacific Expedition, Vol. VII.", "Plate II.", "The Chukchee."))
    assert [h["words"] for h in page["over"]] == [
        "Jesup North Pacific Expedition, Vol. VII.", "Plate II.", "The Chukchee."]
    img, cap = page["shown"]
    assert img["picture"] == "a.png" and said(cap["caption"][0]) == "Fig. 1. Fair."
    assert img["x"] >= 76 and img["x"] + img["w"] <= 536


def _materials(inner, *words, zone="MainZone-P"):
    text, recs = _text(inner), _recs(*words, zone=zone)
    shape = Shape(face="Charis SIL", upright=True)
    leaf = place("2-033", recs, 518, lambda w, size: len(w) * size / 2, shape)
    return [ln["runs"] for ln in sheet.leaf(leaf, text, None, [], [])["lines"]]


def test_a_title_over_a_text_stands_upright_where_the_book_sets_it_so():
    assert _faced(_materials("<p><label>A tale.</label></p>", "A tale.")[0], "it") == []


def test_a_reference_to_a_line_is_in_italics_where_the_book_has_it_so():
    runs = _materials("<p>5 (стр. 16). Слово</p>", "5 (стр. 16). Слово")[0]
    assert _faced(runs, "it") == ["(стр. 16)."]


def test_a_run_of_words_in_capitals_is_in_small_ones():
    """1-048: the reader keyed the print's small capitals as large."""
    runs = _materials("<p>Сеи ЕЯ ИМПЕРАТОРСКАГО указъ XVII ВѢКА А Я ЧЕСТВА</p>",
                      "Сеи ЕЯ ИМПЕРАТОРСКАГО указъ XVII ВѢКА А Я ЧЕСТВА")[0]
    assert _faced(runs, "sc") == ["я", "мператорскаго", "ества"]


def test_a_picture_says_what_it_shows():
    one, = _leaf("x", _recs("x"), shown=[Shown((400, 900, 1000, 500), "a.png", alt="A sledge.")]
                 )["shown"]
    assert one["alt"] == "A sledge."


def test_a_leafs_picture_has_its_description_else_its_caption(tmp_path, monkeypatch):
    from harness.pdf import make
    from harness.tests.test_generate import ruled
    fig = {"caption": "Fig. 2. Boats.", "caption_zone": "", "zone_ids": ["fig_x_001", "fig_x_002"],
           "key": "001"}
    crop = tmp_path / "a.png"
    crop.write_bytes(b"")
    for name, got in (("turns", {}), ("page_zones", [
            {"id": z, "hpos": 0, "vpos": 0, "width": 9, "height": 9} for z in fig["zone_ids"]]),
                      ("readings_for", {}), ("figure_boxes", [fig]), ("crop_source", (crop, ""))):
        monkeypatch.setattr(make.figures, name, lambda *_, got=got: got)
    monkeypatch.setattr(make.readings, "fig_source", lambda *_: (crop, ""))
    ruled(tmp_path, "picture_text", "fig:chukchi-1-086/001 | A tree. | A tree of five names.")

    class Pool:
        submit = staticmethod(lambda *_: None)
    assert [s.alt for s, _ in make._shown("1-086", tmp_path, tmp_path, Pool)] == [
        "A tree of five names.", "Fig. 2. Boats."]
