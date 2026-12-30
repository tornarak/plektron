"""`tei generate` on a book set the 1900 *Materials*' way.

A text declares its own conventions in `config/zones.json` `generate`,
`config/keying.json` and `toc.json`'s `source.resp`: where a folio is printed, what a
note opens with, whose words a ToC title is.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import chukchi_zone_config, write_zone_config

from harness import generate as gen
from harness.context import _running_title
from harness.refs import _folio_in
from harness.state import toc_containing, toc_search, toc_window
from harness.tests.test_generate import LINE_H, _entry, lines_at, toc
from harness.tests.test_lexicon_tokens import nfd

MATERIALS = Path(__file__).resolve().parents[2] / "jesup" / "bogoras-materials"


def _materials_generate() -> dict:
    """The *Materials*' own `generate` block, read from its config."""
    cfg = json.loads((MATERIALS / "config" / "zones.json").read_text(encoding="utf-8"))
    return cfg["generate"]


def materials(tmp_path: Path, paren: bool = True) -> None:
    """Make `tmp_path` a text set the *Materials*' way: its `generate` block, and
    the `footnote_paren_opener` detector its keying rules turn on."""
    cfg = chukchi_zone_config()
    cfg["generate"] = _materials_generate()
    write_zone_config(tmp_path, cfg)
    if paren:
        p = tmp_path / "config" / "keying.json"
        rules = json.loads(p.read_text(encoding="utf-8"))
        rules["detectors"]["footnote_paren_opener"] = "the Materials' note opener"
        p.write_text(json.dumps(rules), encoding="utf-8")


def _page(tmp_path, blocks, paren=True):
    """`page`, with the *Materials*' config laid over the one `stores` writes."""
    from harness.tests.test_generate import stores
    stores(tmp_path, "1-058", blocks)
    materials(tmp_path, paren)
    return gen.build("1-058", tmp_path)


def _blocks(*spec):
    """`(label, [text, …])` pairs, laid down one under another, in NFD (this file's
    literals are not)."""
    out, y = [], 200
    for label, texts in spec:
        out.append((label, lines_at([nfd(t) for t in texts], y)))
        y += LINE_H * len(texts)
    return out


# --- the folio ---------------------------------------------------------------

def test_an_edge_folio_is_read_off_the_head_line():
    rows = lambda t: [{"text": t}]
    assert _folio_in(rows("2 Г. БОГОРАЗЪ, I,1."), edge=True) == ("2", False)
    assert _folio_in(rows("I,26. МАТЕРІАЛЫ ПО ИЗУЧЕНІЮ ЧУКОТСКАГО ЯЗЫКА И ФОЛЬКЛОРА. 121"),
                     edge=True) == ("121", False)
    assert _folio_in(rows("X В. Г. БОГОРАЗЪ,"), edge=True) == ("X", False)


def test_the_section_mark_is_never_a_folio():
    """`I,1.` carries a comma, so it is not a bare numeral."""
    assert _folio_in([{"text": "Г. БОГОРАЗЪ, I,1."}], edge=True) is None


def test_a_number_at_both_edges_answers_nothing():
    assert _folio_in([{"text": "12 Г. БОГОРАЗЪ, 13"}], edge=True) is None


def test_the_edge_rule_is_the_text_s_to_turn_on():
    """*The Chukchee* reads a folio only off a line that is nothing but one."""
    assert _folio_in([{"text": "2 BOGORAS, THE CHUKCHEE."}]) is None
    assert _folio_in([{"text": "2"}]) == ("2", False)


def test_a_signature_is_not_a_folio_where_the_text_says_so(tmp_path):
    """`1-177` prints the signature `16` at its foot and the folio `121` in its head."""
    recs = [{"zone": "QuireMarksZone", "text": "16"}]
    write_zone_config(tmp_path)
    assert _running_title(recs, "1-177", tmp_path)["folio"] == "16"
    materials(tmp_path)
    assert _running_title(recs, "1-177", tmp_path)["folio"] is None
    head = [{"zone": "RunningTitleZone",
             "text": "I,26. МАТЕРІАЛЫ ПО ИЗУЧЕНІЮ ЧУКОТСКАГО ЯЗЫКА И ФОЛЬКЛОРА. 121"}]
    got = _running_title(head + recs, "1-177", tmp_path)
    assert got["folio"] == "121" and got["folio_from"] == "RunningTitleZone"


# --- a roman page_start ------------------------------------------------------

def test_a_roman_page_start_stays_out_of_folio_arithmetic():
    """The Введеніе opens at `"I"`, a string among integers."""
    entries = [{"id": "front.introduction", "level": 0, "title": "Введеніе",
                "page_start": "I"},
               {"id": "n1", "level": 2, "title": "Заговоръ.", "page_start": 2}]
    assert toc_containing(entries, 5) == ["n1"]
    window = toc_window(entries, 2, ["front.introduction"])
    assert [e["id"] for e in window] == ["n1", "front.introduction"]
    assert window[1]["page_start"] == "I" and window[1]["distance"] is None
    assert toc_search(entries, "Введеніе", folio=5)[0]["distance"] is None


# --- the ToC join --------------------------------------------------------------

def _item1(tmp_path, resp):
    entries = [_entry("n1", nfd("Заговоръ о дѣланіи дикихъ оленей домашними. "
                                "Бычачій заговоръ."), 2, number="1")]
    toc(tmp_path, entries)
    if resp:
        (tmp_path / "edition" / "toc.json").write_text(json.dumps(
            {"source": {"resp": {"title": resp}}, "entries": entries}),
            encoding="utf-8")
    return _page(tmp_path, _blocks(
        ("RunningTitleZone", ["2 Г. БОГОРАЗЪ, I,1."]),
        ("MainZone-Other", ["Заговоръ о дѣланіи дикихъ оленей домашними."]),
        ("MainZone-Other", ["Бычачій заговоръ."]),
        ("MainZone-P", ["Что за диво, что за диво!"])))


def test_a_cyrillic_title_set_over_two_bands_opens_its_item(tmp_path):
    """Item 1's title is two short centred lines, keyed as two bands; only the run of
    both is the ToC's title."""
    doc, rep = _item1(tmp_path, "#llm")
    assert rep["folio"] == "2"
    assert rep["milestones"] == 1 and rep["milestones_missing"] == 0
    assert '<milestone unit="section" n="n1" resp="#mz"/>' in doc


def test_a_heading_stays_when_the_toc_title_is_a_model_s_reading(tmp_path):
    """The ToC's title is `#llm`, so the keyed line is what the reader sees."""
    doc, _ = _item1(tmp_path, "#llm")
    assert nfd("<p><label>Заговоръ о дѣланіи дикихъ оленей домашними.\n"
            "Бычачій заговоръ.</label></p>") in doc


def test_a_heading_goes_when_the_editor_s_toc_stands_for_it(tmp_path):
    """*The Chukchee*'s ToC declares no rank: the editor's apparatus, which the
    milestone renders from, so the block is not set twice."""
    doc, rep = _item1(tmp_path, None)
    assert rep["milestones"] == 1
    assert "Бычачій заговоръ." not in doc.split("<body>")[1]


def test_a_stress_mark_still_separates_words_in_a_latin_title(tmp_path):
    """The word pattern is widened to Cyrillic only: `[^\\W_]` would make the modifier
    letter `ˊ` part of a word, and `Pehiˊttin` would miss the ToC's `Pehi'ttin`."""
    from harness.tests.test_generate import _joined
    doc, rep = _joined(tmp_path, [_entry("s", "Sacrifice to Pehi'ttin", 11)],
                       ["Sacrifice to Pehiˊttin. — I mentioned the sacrifice"])
    assert rep["milestones"] == 1


# --- notes -----------------------------------------------------------------------

def _footnoted(tmp_path, paren):
    return _page(tmp_path, _blocks(
        ("RunningTitleZone", ["4 Г. БОГОРАЗЪ, I,1."]),
        ("MainZone-P", ["о строѣ языка¹). Далѣе."]),
        ("MarginTextZone-Notes", ["1) Извѣстія Императорской Академіи Наукъ."])),
        paren=paren)


def test_a_paren_opener_is_a_note_where_the_rules_say_so(tmp_path):
    doc, rep = _footnoted(tmp_path, paren=True)
    assert rep["notes"] == 1 and rep["noterefs"] == 1
    assert '<ref type="note" n="1" resp="#mz">¹</ref>)' in doc
    assert nfd('<note n="1" place="bottom">Извѣстія Императорской') in doc


def test_without_the_ruling_a_paren_opener_is_a_question(tmp_path):
    doc, rep = _footnoted(tmp_path, paren=False)
    assert rep["noterefs"] == 0
    assert "note (no marker)" in doc


def test_the_commentary_is_notes_by_the_book_s_own_pattern(tmp_path):
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["5 Г. БОГОРАЗЪ, I,1."]),
        ("MainZone-Other", ["Примѣчанія къ № 1."]),
        ("MainZone-P", ["1 (къ общему содержанію). Во время течки."]),
        ("MainZone-P", ["3 (стр. 4). Выниманіе слѣда играетъ"]),
        ("MainZone-Continued", ["видную роль."]),
        ("MainZone-P", ["Обыкновенный абзацъ."])))
    assert rep["commentary"] == 2 and rep["unresolved"] == 0
    assert nfd('<p><label type="notes">Примѣчанія къ № 1.</label></p>') in doc
    assert nfd('<note type="commentary" n="1" place="end"><label>1 (къ общему '
            'содержанію).</label> Во время течки.</note>') in doc
    assert nfd('<note type="commentary" n="3" place="end"><label>3 (стр. 4).</label> '
            'Выниманіе слѣда играетъ\nвидную роль.</note>') in doc
    assert nfd("<p>Обыкновенный абзацъ.</p>") in doc


def test_a_commentary_heading_off_its_toc_folio_says_so(tmp_path):
    toc(tmp_path, [{"id": "n1", "level": 2, "number": "1", "title": "Заговоръ.",
                    "page_start": 2, "notes": 5}])
    doc, _ = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["6 Г. БОГОРАЗЪ, I,1."]),
        ("MainZone-Other", ["Примѣчанія къ № 1."])))
    assert "prints its notes at folio 5" in doc


# --- margin line numbers -------------------------------------------------------------

def test_a_margin_number_needs_the_overhang_as_well_as_the_number(tmp_path):
    """`10 сына принесла` reads the same whether the `10` is the margin's or the
    prose's; only the box standing out of the column says which."""
    cfg = chukchi_zone_config()
    cfg["text_rule"] = {"number_pad": 40}
    write_zone_config(tmp_path, cfg)
    from harness import zones_config as zc
    measure = int(zc.part_spec(cfg, "1-058")["measure"])
    x0 = 300

    def rec(i, text, hpos, width=measure):
        return {"index": i, "zone": "MainZone-P", "text": text, "hpos": hpos,
                "width": width, "vpos": 100 * i, "height": 40}

    recs = [rec(0, "full line one here", x0), rec(1, "full line two here", x0),
            rec(2, "5 мѣщаютъ. По приходѣ", x0 - 74, measure + 74),
            rec(3, "10 сына принесла", x0)]
    got = gen.margin_numbers(recs, tmp_path, "1-058")
    assert got == {2: ("5", "мѣщаютъ. По приходѣ")}


def _margin_page(tmp_path):
    cfg = chukchi_zone_config()
    cfg["text_rule"] = {"number_pad": 40}
    write_zone_config(tmp_path, cfg)
    from harness import zones_config as zc
    measure = int(zc.part_spec(cfg, "1-058")["measure"])

    def rec(i, text, hpos=300, width=measure, vpos=None, height=40):
        return {"index": i, "zone": "MainZone-P", "text": text, "hpos": hpos,
                "width": width, "vpos": 100 * i if vpos is None else vpos,
                "height": height}
    return rec, 300, measure


def test_a_margin_number_off_the_fives_is_taken_on_its_overhang(tmp_path):
    """1-152 sets `12` in the margin beside a text's last lines."""
    rec, x0, measure = _margin_page(tmp_path)
    recs = [rec(0, "full line one here"), rec(1, "full line two here"),
            rec(2, "12 ваго народа спутникъ", x0 - 100, measure + 100)]
    assert gen.margin_numbers(recs, tmp_path, "1-152") == {
        2: ("12", "ваго народа спутникъ")}


def test_a_page_set_askew_is_measured_beside_the_number(tmp_path):
    """1-192: the lower half of the column stands 55 px right of the upper, whose edge a
    number in the lower half's margin does not overhang."""
    rec, x0, measure = _margin_page(tmp_path)
    recs = [*(rec(i, "full line here", x0) for i in range(4)),
            rec(4, "full line here", x0 + 55), rec(5, "5 опухоль трижды", x0 - 10, measure + 65),
            rec(6, "много спустя", x0 + 55), rec(7, "10 сына принесла", x0 + 55)]
    assert gen.margin_numbers(recs, tmp_path, "1-192") == {5: ("5", "опухоль трижды")}


def test_a_number_keyed_as_its_own_line_numbers_the_line_it_overlaps(tmp_path):
    """1-177's `15`, raised between two lines in the right margin: the line its box
    overlaps more takes the number, and the number leaves the prose."""
    rec, x0, measure = _margin_page(tmp_path)
    recs = [rec(0, "full line one here"), rec(1, "боки пришли первыми", vpos=100),
            rec(2, "15", x0 + measure + 30, 90, vpos=125, height=30),
            rec(3, "конечно, первая пришла", vpos=150)]
    assert gen.margin_numbers(recs, tmp_path, "1-177") == {
        1: ("15", "боки пришли первыми"), 2: ("15", "")}
    # Inside the column it is prose's, and stays.
    recs[2] = rec(2, "15", x0 + 200, 90, vpos=125, height=30)
    assert gen.margin_numbers(recs, tmp_path, "1-177") == {}


def test_a_book_without_the_text_rule_has_no_margin_numbers(tmp_path):
    write_zone_config(tmp_path)
    recs = [{"index": 0, "zone": "MainZone-P", "text": "5 lines", "hpos": 0,
             "width": 10, "vpos": 0, "height": 1}]
    assert gen.margin_numbers(recs, tmp_path, "1-021") == {}


# --- where a text opens, and its attribution ------------------------------------------

def test_a_text_opens_on_its_number_line_where_its_title_does_not_join(tmp_path):
    """The ToC opens No. 4 on folio 19 as `Разсказъ.`; the page prints `Разсказъ
    (буквально: правдивая вѣсть).`, which the title join refuses. The number line `4.`
    places it."""
    toc(tmp_path, [_entry("n4", nfd("Разсказъ."), 19, number="4")])
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["I,4. МАТЕРІАЛЫ. 19"]),
        ("MainZone-Other", ["4."]),
        ("DiscardZone", [""]),
        ("MainZone-Other", ["Разсказъ (буквально: правдивая вѣсть)."]),
        ("MainZone-P", ["Одинъ шаманъ."])))
    assert rep["milestones"] == 1 and rep["milestones_missing"] == 0
    assert doc.index('n="n4"') < doc.index("<p>4.</p>") < doc.index("<gap")
    # What the number is, the Contents say; the title below it is asked about.
    assert rep["unresolved"] == doc.count("unresolved zone") == 1
    # How it was placed is recorded, since it decides what heads the text.
    assert '<milestone unit="section" n="n4" type="number" resp="#mz"/>' in doc


def test_a_number_the_contents_do_not_have_there_is_asked_about(tmp_path):
    toc(tmp_path, [_entry("n4", nfd("Разсказъ."), 19, number="4")])
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["I,4. МАТЕРІАЛЫ. 19"]),
        ("MainZone-Other", ["7."]),
        ("MainZone-P", ["Одинъ шаманъ."])))
    assert rep["unresolved"] == doc.count("unresolved zone") == 1


def test_a_title_joined_below_its_number_line_opens_at_the_number(tmp_path):
    """1-187 sets `32.`, the Chukchi title, text and attribution, and only then
    «Сказка.», the ToC's title. With the milestone at the number, the attribution is
    No. 32's and not the text's before it."""
    toc(tmp_path, [_entry("n4", nfd("Сказка."), 19, number="4")])
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["I,4. МАТЕРІАЛЫ. 19"]),
        ("MainZone-Other", ["4."]),
        ("DiscardZone", [""]),
        ("MainZone-Other", ["Сказка."]),
        ("MainZone-P", ["Одинъ шаманъ."])))
    assert rep["milestones"] == 1 and rep["milestones_missing"] == 0
    assert doc.index('n="n4"') < doc.index("<p>4.</p>") < doc.index("<gap")
    assert '<milestone unit="section" n="n4" resp="#mz"/>' in doc


def test_a_number_placed_head_is_the_number_and_the_page_carries_the_title(tmp_path):
    """Where the ToC's «Разсказъ.» ("Story.") did not join, the head is the number
    alone, or the text would have two titles. A title that joined keeps its head."""
    from harness import tei_html
    p = tmp_path / "chukchi-1-075.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>'
                 '<text xml:lang="ru"><body><pb n="19"/>'
                 '<milestone unit="section" n="n4" type="number" resp="#mz"/>'
                 '<p>4.</p><milestone unit="section" n="n5" resp="#mz"/>'
                 '</body></text></TEI>', encoding="utf-8")
    titles = {"n4": {"number": "4", "title": nfd("Разсказъ."), "title_en": "Story."},
              "n5": {"number": "5", "title": nfd("Сказка."), "title_en": "Tale."}}
    html = tei_html.render(p, titles)["html"]
    assert "Story." not in html
    assert re.search(r'class="milestone section number-only"[^>]*>.*?'
                     r'<span class="milestone-n">4</span></h2>', html)
    assert '<span class="milestone-t" lang="en">Tale.</span>' in html


def test_a_title_the_toc_supplies_in_brackets_still_heads_its_text(tmp_path):
    """No. 100 prints no title, and the ToC supplies «[Пять братьевъ]»."""
    from harness import tei_html
    p = tmp_path / "chukchi-1-327.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>'
                 '<text xml:lang="ru"><body><pb n="275"/>'
                 '<milestone unit="section" n="n100" type="number" resp="#mz"/>'
                 '<p>100.</p></body></text></TEI>', encoding="utf-8")
    titles = {"n100": {"number": "100", "title": nfd("[Пять братьевъ]"),
                       "title_en": "[Five brothers]"}}
    html = tei_html.render(p, titles)["html"]
    assert '<span class="milestone-t" lang="en">[Five brothers]</span>' in html
    assert "number-only" not in html


def test_a_number_line_with_a_note_marker_still_opens_its_text():
    """`1-444` prints `145.¹)`."""
    assert gen._NUMBER_LINE.match("145.¹)").group(1) == "145"
    assert gen._NUMBER_LINE.match("145.¹").group(1) == "145"
    assert gen._NUMBER_LINE.match("145. Разсказъ.") is None


def test_a_number_line_with_its_note_renders_as_the_printed_head(tmp_path):
    from harness import tei_html
    p = tmp_path / "chukchi-1-444.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>'
                 '<text xml:lang="ru"><body><pb n="388"/>'
                 '<p>145.<ref type="note" n="1" resp="#mz">¹</ref>)</p>'
                 '<note n="1" place="bottom">Примѣчаніе.</note></body></text></TEI>',
                 encoding="utf-8")
    html = tei_html.render(p, translations={})["html"]
    assert '<p class="src printed-head" lang="ru">145.<a class="noteref"' in html


def test_a_note_on_a_number_line_is_marked_on_its_english_heading(tmp_path):
    """The line is behind the toggle, so the heading carries the marker, and the way back."""
    from harness import tei_html
    p = tmp_path / "chukchi-1-444.xml"
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>'
                 '<text xml:lang="ru"><body><pb n="388"/>'
                 '<milestone unit="section" n="n145" type="number" resp="#mz"/>'
                 '<p>145.<ref type="note" n="1" resp="#mz">¹</ref>)</p>'
                 '<note n="1" place="bottom">Примѣчаніе.</note></body></text></TEI>',
                 encoding="utf-8")
    titles = {"n145": {"number": "145", "title": "[x]", "title_en": "[untitled]"}}
    html = tei_html.render(p, titles, translations={})["html"]
    heading = html[html.index("<h2"):html.index("</h2>")]
    assert 'id="ref-1"' in heading and 'href="#note-1"' in heading
    assert html.count('id="ref-1"') == 1


def test_a_number_line_is_not_used_where_the_title_joined(tmp_path):
    toc(tmp_path, [_entry("n4", nfd("Разсказъ."), 19, number="4")])
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["I,4. МАТЕРІАЛЫ. 19"]),
        ("MainZone-Other", ["4."]),
        ("MainZone-Other", ["Разсказъ."]),
        ("MainZone-P", ["Одинъ шаманъ."])))
    # The number and the title, adjacent, join as one head (`heading_run`).
    assert doc.count('n="n4"') == 1 and rep["milestones"] == 1


def test_an_attribution_closing_the_chukchi_is_set_after_the_translation(tmp_path):
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["4 Г. БОГОРАЗЪ, I,1."]),
        ("DiscardZone", ["", ""]),
        ("MainZone-Other", ["Записано весной 1897 г. отъ чукчи."]),
        ("MainZone-Continued", ["кладутъ. Надѣваютъ узду."]),
        ("MainZone-Other", ["Примѣчанія къ № 1."])))
    assert rep["unresolved"] == 0
    body = doc.split("<body>")[1]
    assert (body.index(nfd("кладутъ")) < body.index('rend="attribution"')
            < body.index('type="notes"'))


def test_an_attribution_after_the_translation_is_marked_where_it_is(tmp_path):
    """Section II prints no Chukchi, so its attribution already follows the text;
    `in-place` keeps the reading view from moving it."""
    doc, rep = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["158 Г. БОГОРАЗЪ, II,49."]),
        ("MainZone-P", ["Жилъ одинъ человѣкъ."]),
        ("MainZone-Other", ["Записано отъ чукчи."])))
    assert rep["unresolved"] == 0
    body = doc.split("<body>")[1]
    assert body.index(nfd("Жилъ")) < body.index('<p rend="attribution in-place">')
    assert 'rend="attribution">' not in body


def test_an_attribution_stops_before_the_next_texts_preview():
    """After the preview, No. 35's attribution would read as No. 36's."""
    from harness.web.edition import _place_attributions
    html = ('<p>End of 35.</p><div class="attribution">Recorded from A.</div>'
            '<div class="other-chapter after"><p>36.</p></div>')
    assert _place_attributions(html) == html


def test_a_number_ruled_no_reference_leaves_the_one_that_names_a_note():
    """`1-201`: `№ 5` is the fifth proverb, and `№ 5, прим. 2` below it is text 5's."""
    from harness.rulings import reference_patterns
    pats = reference_patterns(MATERIALS)
    says = nfd("Въ № 5 стадо. Относительно № 7 смотрѣть № 5, прим. 2.")
    ruled = {"№ 5": "none", "№ 7": "none"}
    got = gen._figref_spans(says, frozenset(), pats, lambda label: ruled.get(label, ""))
    assert [(says[a:b], a > 20) for a, b, *_ in got] == [("5", True), ("2", True)]


class _Pages:
    """A text's pages as `text.Book.page` gives them: `(kind, label, words)` a block."""

    def __init__(self, **pages):
        self.pages = {k.replace("_", "-")[1:]: v for k, v in pages.items()}

    def page(self, ref):
        return {"blocks": [{"kind": k, "label": z, "words": [{"text": w} for w in t.split()]}
                           for k, z, t in self.pages[ref]]}


def _runs_onto(monkeypatch, tmp_path, ref, **pages):
    materials(tmp_path)
    got = _Pages(**pages)
    order = sorted(got.pages) + [ref]
    monkeypatch.setattr(gen, "text_neighbour", lambda at, root, step, splits=None: (
        order[order.index(at) + step] if order.index(at) + step >= 0 else None))
    return gen._continued_note(ref, tmp_path, got)


def test_a_note_runs_on_only_from_the_block_the_page_before_ends_in(monkeypatch, tmp_path):
    """`1-201` goes on with a comment that prints no number, under text 44's own heading;
    note 3 above it is text 43's."""
    note = ("prose", "MainZone-P", "3 (стр. 6). Восточный вѣтеръ.")
    head = ("other", "MainZone-Other", "Примѣчанія къ № 44.")
    assert _runs_onto(monkeypatch, tmp_path, "1-201", p1_200=[note]) == "3"
    assert _runs_onto(monkeypatch, tmp_path, "1-201", p1_200=[
        note, head, ("prose", "MainZone-P", "Пословицы мало употребительны")]) is None
    # What is no part of the running text is looked past.
    assert _runs_onto(monkeypatch, tmp_path, "1-201", p1_200=[
        note, ("untranscribed", "DiscardZone", ""),
        ("note", "MarginTextZone-Notes", "1 Сноска.")]) == "3"


def test_a_note_that_fills_a_page_keeps_its_number(monkeypatch, tmp_path):
    whole = ("prose", "MainZone-Continued", "и такъ далѣе")
    assert _runs_onto(monkeypatch, tmp_path, "1-086", p1_084=[
        ("prose", "MainZone-P", "28 (стр. 90). Начало")], p1_085=[whole]) == "28"
    # A page that goes on and then opens something of its own does not hand it down.
    assert _runs_onto(monkeypatch, tmp_path, "1-086", p1_084=[
        ("prose", "MainZone-P", "28 (стр. 90). Начало")],
        p1_085=[whole, ("prose", "MainZone-P", "Новое")]) is None


# --- well-formedness ---------------------------------------------------------------

def test_a_quoted_double_hyphen_cannot_break_the_page(tmp_path):
    """`1-379` breaks `Чело-` / `-вѣкъ`; the hyphen comment quotes the join, and `--`
    is illegal inside an XML comment."""
    assert "--" not in gen.comment_safe("'Чело--вѣкъ' and a---b")
    assert gen.comment_safe("plain") == "plain"
    doc, _ = _page(tmp_path, _blocks(
        ("RunningTitleZone", ["4 Г. БОГОРАЗЪ, I,1."]),
        ("MainZone-P", ["Чело-", "-вѣкъ пришелъ."])))
    from lxml import etree
    etree.fromstring(doc.encode("utf-8"))


#: Two items as the Contents print them: item 4's notes begin on folio 26, and
#: item 5 begins on 30.
_NOTED = [{"level": 2, "number": "4", "page_start": 19, "notes": 26},
          {"level": 2, "number": "5", "page_start": 30}]


def test_the_contents_say_which_folios_are_commentary():
    """After the notes' first folio, which still opens on the item's text, and up to
    the next item's first, inclusive."""
    assert [f for f in range(24, 33) if gen._in_commentary(str(f), _NOTED)] == [
        27, 28, 29, 30]
    assert not gen._in_commentary("XII", _NOTED) and not gen._in_commentary(None, _NOTED)


def test_a_commentary_notes_tail_is_set_as_its_note():
    """`1-084` opens continued inside item 4's commentary, so its first block is the
    tail of note 11, whose number is on the page before."""
    body = ['      <pb n="28"/>', "      <!-- opens: flush -->",
            "      <p>-рэ́мкын, но а́јвар-ра́мӄын.</p>",
            '      <ab type="commentary"><note type="commentary" n="12" '
            'place="end"><label>12 (стр. 49).</label> …</note></ab>']
    got = gen._commentary_tail(body, "continued", "28", _NOTED, lambda: "11")
    assert got[2] == ('      <ab type="commentary"><note type="commentary" n="11" '
                      'place="end">-рэ́мкын, но а́јвар-ра́мӄын.</note></ab>')
    assert got[3] == body[3]
    assert gen._commentary_tail(body, "fresh", "28", _NOTED, lambda: "11") == body
    assert gen._commentary_tail(body, "continued", "25", _NOTED, lambda: "11") == body
    # No page before prints the note's number.
    assert gen._commentary_tail(body, "continued", "28", _NOTED, lambda: None) == body
    # The seam lands on the note's `<ab>`, `<note>` not being fragmentable.
    marked = gen._mark_seams(got, "continued", "")
    assert marked[2].startswith('      <ab part="F" type="commentary">')
