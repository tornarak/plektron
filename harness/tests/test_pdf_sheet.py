"""A leaf of the book as HTML (`harness/pdf/sheet.py`)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from lxml import etree, html

from harness.ns import TEI_NS
from harness.pdf import sheet
from harness.pdf.place import place
from harness.pdf.sheet import Head, Mark, Shown
from harness.pdf.stream import Text

REPO = Path(__file__).resolve().parents[2]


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


def _leaf(inner, recs, ref="2-033", head=None, shown=(), marks=(), ids=()):
    leaf = place(ref, recs, 518, lambda words, size: 427.2 * size / 15.05)
    return html.fromstring(sheet.leaf(leaf, _text(inner, ref), head, list(shown), list(marks),
                                      list(ids)))


def _lines(page) -> list:
    return page.xpath("//div[contains(@class,'l ')]")


def test_a_linked_word_is_one_link_in_the_epubs_class():
    page = _leaf('the <rs ref="people:reindeer-koryak">Reindeer Koryak</rs>, '
                 '<foreign corresp="#word-x">ñaˊw</foreign><ref type="note" target="#n1">¹'
                 '</ref> <ref target="#leaf-1-088">62</ref>',
                 _recs("the Reindeer Koryak, ñaˊw¹ 62"))
    assert [(a.get("class"), a.get("href"), a.text_content()) for a in page.xpath("//a[@href]")] \
        == [("ent people", "#people.reindeer-koryak", "Reindeer Koryak"),
            ("word", "#word-x", "ñaˊw"), ("noteref", "#n1", "¹"), ("xref", "#leaf-1-088", "62")]


def test_a_line_stands_on_its_baseline():
    line = _lines(_leaf("Text.", _recs("Text.")))[0]
    top, size = (float(re.search(rf"{p}:([\d.]+)pt", line.get("style"))[1])
                 for p in ("top", "font-size"))
    assert top + sheet.ASCENT * size == pytest.approx(92 + (600 - 518) * .2508, abs=.01)


def test_a_run_in_heading_is_in_small_capitals():
    page = _leaf("<p><label>STAGES OF DEVELOPMENT.</label> — The</p>",
                 _recs("STAGES OF DEVELOPMENT. — The"))
    line = _lines(page)[0]
    assert line.text_content().casefold() == "stages of development. — the"
    assert [s.text_content() for s in line.xpath(".//*[contains(@class,'sc')]")] == \
        ["tages of", "evelopment."]


def test_a_run_in_heading_in_title_case_is_italic():
    page = _leaf("<p><label>System of Winds.</label> — The</p>",
                 _recs("System of Winds. — The"))
    assert page.xpath("//*[contains(@class,'it')]")[0].text_content() == "System of Winds."


def test_a_centred_heading_is_in_small_capitals():
    page = _leaf("<p>Birth.</p>", _recs(("BIRTH.", 1180, 1330, "MainZone-Other"),
                                        ("BIRTH.", 366, 2146, "MainZone-P")))
    assert _lines(page)[0].text_content() == "Birth."
    assert "centre" in _lines(page)[0].get("class")


def test_a_figures_letters_are_italic():
    page = _leaf("(Fig. 32, a, d-h) and Fig. 33, and", _recs("(Fig. 32, a, d-h) and Fig. 33, and"))
    assert [s.text_content() for s in page.xpath("//*[contains(@class,'it')]")] == ["a", "d", "h"]


def test_a_sentences_end_is_wider_than_a_space():
    page = _leaf("He came. Then Mr. Boas left.", _recs("He came. Then Mr. Boas left."))
    assert len(page.xpath("//b[@class='s']")) == 1


HEAD = Head("BOGORAS, THE CHUKCHEE.", "XII. Religious Ideas", "Spirits", "306")


def _ends(page) -> dict[str, str]:
    return {k: "".join(page.xpath(f"//*[contains(@class,'{k}')]")[0].itertext())
            for k in ("head-left", "head-middle", "head-right")}


def test_an_even_and_an_odd_running_head():
    even = _leaf("x", _recs("x"), head=HEAD)
    odd = _leaf("x", _recs("x"), head=Head(HEAD.title, HEAD.chapter, "Spirits", "307"))
    assert list(_ends(even).values()) == ["306", "BOGORAS, THE CHUKCHEE.", "XII. Religious Ideas"]
    assert list(_ends(odd).values()) == ["XII. Religious Ideas", "SPIRITS.", "307"]


def test_a_chapters_first_page_has_its_number_at_the_foot():
    page = _leaf("x", _recs("x", ("[277]", 1220, 1290, "QuireMarksZone")))
    assert not page.xpath("//*[contains(@class,'head-')]")
    foot = _lines(page)[-1]
    assert foot.text_content() == "[277]" and "folio" in foot.get("class")


def test_a_caption_is_set_with_its_links():
    page = _leaf('<figure><figDesc>Fig. 206. A <foreign corresp="#word-k">Keˊlᴇ</foreign>.'
                 '</figDesc></figure>x', _recs("x"),
                 shown=[Shown((400, 900, 1000, 60), words="Fig. 206. A Keˊlᴇ.")])
    cap = page.xpath("//div[@class='cap']")[0]
    assert cap.text_content() == "Fig. 206. A Keˊlᴇ."
    assert cap.xpath(".//a/@href") == ["#word-k"]


def test_a_caption_nobody_read_whole_is_cut_from_the_scan():
    page = _leaf("x", _recs("x"), shown=[Shown((400, 900, 1000, 60), "file:///cap.png",
                                              "Fig. 2 (??/???? A).")])
    assert not page.xpath("//div[@class='cap']")
    assert page.xpath("//img/@alt") == ["Fig. 2 (??/???? A)."]


def test_a_picture_keeps_its_shape():
    page = _leaf("x", _recs("x"), shown=[Shown((400, 900, 1000, 500), "file:///a.png")])
    style = page.xpath("//img/@style")[0]
    assert "width:240pt" in style and "height:120pt" in style


def test_a_picture_printed_sideways_stays_so():
    page = _leaf('<figure><figDesc>Fig. 1. Fair.</figDesc></figure>x', _recs("x"),
                 shown=[Shown((400, 900, 500, 1000), "file:///a.png", turn=90),
                        Shown((950, 900, 60, 1000), words="Fig. 1. Fair.", turn=90)])
    img, cap = page.xpath("//img")[0].get("style"), page.xpath("//*[@class='cap']")[0].get("style")
    assert "width:240pt" in img and "height:120pt" in img and "rotate(-90deg)" in img
    assert "rotate(-90deg)" in cap and "height:14.4pt" in cap


def test_two_cells_on_one_line_stand_in_their_columns():
    page = _leaf("<table><row><cell>Yeˊtɪlɪn,</cell><cell>The One Coming.</cell></row>"
                 "<row><cell>Atčɪˊɪrgɪn,</cell><cell>The Hidden One.</cell></row></table>",
                 _recs(("Yeˊtɪlɪn,", 480, 700, "MainZone-Other"),
                       ("The One Coming.", 1100, 1500, "MainZone-Other"),
                       ("Atčɪˊɪrgɪn, The Hidden One.", 480, 1500, "MainZone-Other")))
    said = {n.text_content(): re.search(r"left:([\d.]+)", n.get("style"))[1]
            for n in _lines(page)}
    assert said["The Hidden One."] == said["The One Coming."]
    assert said["Atčɪˊɪrgɪn,"] == said["Yeˊtɪlɪn,"]


def test_words_are_escaped():
    page = _leaf("a &lt; b &amp; c", _recs("a < b & c"))
    assert _lines(page)[0].text_content() == "a < b & c"


def test_marks_and_ids():
    page = _leaf("x", _recs("x"), ids=["chXII", "note-2-033-1"],
                 marks=[Mark("Notice: Animism", "notice.animism", 733),
                        Mark("Supplement: Names", "supplement.names", None)])
    assert page.get("id") == "leaf-2-033"
    assert {"chXII", "note-2-033-1"} <= set(page.xpath("//@id"))
    assert [(m.get("href"), m.text_content()) for m in page.xpath("//*[@class='mark']/a")] == [
        ("#notice.animism", "◆ Notice: Animism, p. 733"),
        ("#supplement.names", "◆ Supplement: Names")]


def test_a_plate_has_its_number_and_the_books_name():
    page = html.fromstring(sheet.plate(
        "1-081", _text("<figure><figDesc>Fig. 1. Fair.</figDesc></figure>", "1-081"),
        [Shown((300, 400, 2000, 1300), "file:///a.png"),
         Shown((300, 1750, 2000, 60), words="Fig. 1. Fair.")],
        ("Jesup North Pacific Expedition, Vol. VII.", "Plate II.", "The Chukchee."), []))
    said = page.text_content()
    assert "Plate II." in said and "The Chukchee." in said and "Fig. 1. Fair." in said
    assert page.get("id") == "leaf-1-081"


def test_a_scan_is_only_itself():
    page = html.fromstring(sheet.scan("1-007", "file:///p.png", ["contents"]))
    assert page.get("id") == "leaf-1-007" and page.xpath("//img/@src") == ["file:///p.png"]
    assert "contents" in page.xpath("//@id")


def test_the_colours_are_the_epubs():
    def colours(path):
        css = path.read_text(encoding="utf-8")
        return {sel.strip(): m[2] for m in re.finditer(r"([^{}]+)\{[^}]*?color: (#\w+|inherit)", css)
                for sel in re.sub(r"/\*.*?\*/", "", m[1], flags=re.S).split(",")
                if re.fullmatch(r"a(\.\w+)?", sel.strip())}
    assert colours(REPO / "harness/pdf/pdf.css") == colours(REPO / "harness/epub/epub.css") != {}
