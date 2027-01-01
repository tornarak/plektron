"""`harness tei generate`: what a store holds is emitted; what no store holds is a
comment naming the question, never an answer."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import patterns_of, write_scan, write_zone_config

from harness import entities
from harness import generate as gen
from harness.detectors import joined_words
from harness.tests.test_entities import entry
from harness.tests.test_lexicon_tokens import nfd
from harness.zones import save_zones

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"

#: The real repo, for the committed schema `data/tei_all.rng`.
REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"

# The real store's pixel scale. Bands share one x range, and are taller than
# `min_zone_h_px` (30) so none is consolidated away.
X0, X1 = 307, 2085
LINE_H = 45


def band(label: str, y0: int, y1: int, i: int) -> dict:
    return {"id": f"z{i}", "label": label, "x0": X0, "y0": y0, "x1": X1, "y1": y1}


def alto(tmp_path: Path, ref: str, blocks: list[tuple[str, list[tuple[str, int]]]]):
    """Write `gt/ocr/` for the page: blocks of `(label, [(text, vpos), ...])`.

    Hand-built: nothing in the harness writes this shape from nothing. The tag ids
    differ from the labels on purpose, so reading the id for the label fails.
    """
    tags, body = [], []
    for i, (label, lines) in enumerate(blocks, start=1):
        tags.append(f'<OtherTag ID="T{i}" TYPE="type" LABEL="{label}"/>')
        tl = "".join(
            f'<TextLine ID="mz_{ref}_l{i}_{j}" HPOS="{X0}" VPOS="{v}" WIDTH="1700" '
            f'HEIGHT="{LINE_H}"><String CONTENT="{t}"/></TextLine>'
            for j, (t, v) in enumerate(lines, start=1))
        body.append(f'<TextBlock ID="b{i}" HPOS="{X0}" VPOS="{lines[0][1]}" '
                    f'WIDTH="1700" HEIGHT="{LINE_H * len(lines)}" '
                    f'TAGREFS="T{i}">{tl}</TextBlock>')
    p = tmp_path / "gt" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        f'<PrintSpace>{"".join(body)}</PrintSpace></Page></Layout>'
        f'<Tags>{"".join(tags)}</Tags></alto>', encoding="utf-8")
    return p


def stores(tmp_path: Path, ref: str, blocks, bands=None) -> None:
    """Both stores for one page, the zone config, and the raster `save_zones`
    measures: blank, so the bands that come back are the keyed ones exactly."""
    write_zone_config(tmp_path)
    write_scan(tmp_path, ref)
    alto(tmp_path, ref, blocks)
    save_zones(ref, bands if bands is not None else bands_for(blocks), tmp_path)


def page(tmp_path: Path, ref: str, blocks, bands=None):
    stores(tmp_path, ref, blocks, bands)
    return gen.build(ref, tmp_path)


def bands_for(blocks) -> list[dict]:
    """Bands whose y-ranges exactly abut the blocks written by `alto`."""
    out, y = [], 200
    for i, (label, lines) in enumerate(blocks, start=1):
        out.append(band(label, y, y + LINE_H * len(lines), i))
        y += LINE_H * len(lines)
    return out


def lines_at(texts: list[str], y0: int = 200) -> list[tuple[str, int]]:
    return [(t, y0 + i * LINE_H) for i, t in enumerate(texts)]


# --------------------------------------------------------- what the store knows

def test_the_keyed_labels_are_the_paragraph_boundaries(tmp_path):
    """`MainZone-P` opens a paragraph; `MainZone-Continued` joins the one above."""
    blocks = [("MainZone-P", lines_at(["First para line one.",
                                       "First para line two."])),
              ("MainZone-P", lines_at(["Second para opens here."], 290)),
              ("MainZone-Continued", lines_at(["and this continues it."], 335))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["paragraphs"] == 2
    assert "<p>First para line one.\nFirst para line two.</p>" in doc
    assert "<p>Second para opens here.\nand this continues it.</p>" in doc


def test_a_run_of_continued_bands_is_one_paragraph(tmp_path):
    """The shape of a paragraph with a figure set into it."""
    blocks = [("MainZone-P", lines_at(["It opens here"])),
              ("MainZone-Continued", lines_at(["and runs on"], 245)),
              ("MainZone-Continued", lines_at(["and ends here."], 290))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["paragraphs"] == 1
    assert "<p>It opens here\nand runs on\nand ends here.</p>" in doc


def test_a_page_opening_continued_is_still_one_paragraph(tmp_path):
    """It continues the page before, so there is nothing here to join and it gets a
    `<p>` of its own."""
    blocks = [("MainZone-Continued", lines_at(["continues from the page before."])),
              ("MainZone-P", lines_at(["A fresh one."], 245))]
    _, rep = page(tmp_path, "1-021", blocks)
    assert rep["paragraphs"] == 2


def test_the_page_is_a_pure_function_of_the_tracked_stores(tmp_path):
    """A fresh clone has no `scans/`, and must build the same bytes. So the
    first-line indent check, which reads the raster, gates `gt/zones/`
    (`harness zones paragraphs`) and not the page."""
    blocks = [("MainZone-P", lines_at(["Opens here.", "and runs on."])),
              ("MainZone-Continued", lines_at(["and finishes here."], 245))]
    stores(tmp_path, "1-021", blocks)
    with_raster, rep = gen.build("1-021", tmp_path)
    (tmp_path / "scans" / "chukchi-1-021.png").unlink()
    without_raster, rep2 = gen.build("1-021", tmp_path)
    assert with_raster == without_raster
    assert rep == rep2
    assert rep["paragraphs"] == 1        # the `Continued` band joins the one above


def test_the_printed_line_breaks_survive(tmp_path):
    """So a reviewer can read the file against the raster line by line."""
    blocks = [("MainZone-P", lines_at(["one", "two", "three"]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "<p>one\ntwo\nthree</p>" in doc


def test_the_apparatus_leaves_the_body_and_its_folio_becomes_the_pb(tmp_path):
    """The folio stands alone on its own line, as in the store: `1-022` holds `'2'`
    and `'2 BOGORAS, THE CHUKCHEE.'`. That lets `_FOLIO_RE` be strict."""
    blocks = [("RunningTitleZone", lines_at(["12", "12 BOGORAS, THE CHUKCHEE."])),
              ("MainZone-P", lines_at(["Body text."], 290))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["folio"] == "12" and rep["folio_from"] == "RunningTitleZone"
    assert '<pb n="12"/>' in doc
    assert "BOGORAS, THE CHUKCHEE" not in doc


def test_an_unparsed_folio_is_a_hole_not_a_guess(tmp_path):
    """`2S` for `28` is refused, never repaired."""
    blocks = [("RunningTitleZone", lines_at(["2S", "2S BOGORAS, THE CHUKCHEE."])),
              ("MainZone-P", lines_at(["Body text."], 290))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["folio"] is None
    assert "<pb/>" in doc and "no folio parsed" in doc


def test_a_page_with_no_folio_zone_prints_none_and_asks_nothing(tmp_path):
    """`1-359`, the map's Explanatory Note, has no head and no number. The zones are
    human-checked, so no folio zone is the record that no folio is printed."""
    blocks = [("MainZone-P", lines_at(["Body text with no running title."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["folio"] is None and "<pb/>" in doc
    assert "no folio parsed" not in doc and "ToC join did not run" not in doc


def test_a_note_is_split_at_its_marker_and_the_marker_is_marked_in_place(tmp_path):
    """The note stays at the foot and its marker in the sentence, inside a `<ref>`.
    `@n` is the plain digit; `.noteref` superscripts whatever it holds."""
    blocks = [("MainZone-P", lines_at(["Body text.¹"])),
              ("MarginTextZone-Notes",
               lines_at(["¹ See the authorities quoted."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 1 and rep["notes_anchored"] == 1
    assert rep["noterefs"] == 1
    assert '<p>Body text.<ref type="note" n="1" resp="#mz">¹</ref></p>' in doc
    assert '<note n="1" place="bottom">See the authorities quoted.</note>' in doc


def test_the_thin_space_before_a_marker_is_left_exactly_as_printed(tmp_path):
    """`1-100` prints `[albino] ¹)`."""
    blocks = [("MainZone-P", lines_at(["the albino ¹ was taken."])),
              ("MarginTextZone-Notes", lines_at(["¹ A note."], 245))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert ('<p>the albino <ref type="note" n="1" resp="#mz">¹</ref> '
            'was taken.</p>') in doc


def test_a_line_break_before_a_marker_is_not_eaten(tmp_path):
    blocks = [("MainZone-P", lines_at(["the albino", "¹ was taken."])),
              ("MarginTextZone-Notes", lines_at(["¹ A note.", "and more."], 290))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert 'the albino\n<ref type="note" n="1" resp="#mz">¹</ref> was taken.' in doc


def test_a_note_whose_first_line_the_editor_answered_for_shows_its_number_once():
    body = ["<p>a tale.¹</p>"]
    _, _, notes = gen._mark_notes(body, [(4, "¹ The shaman.")],
                                lambda rows: '<lb resp="#ed"/>' + rows[0][1], pats=None)
    assert [n[:2] for n in notes] == [("1", '<lb resp="#ed"/>The shaman.')]


def test_several_notes_in_one_zone_become_several_notes(tmp_path):
    """`MarginTextZone-Notes` is one zone for all of a page's notes."""
    blocks = [("MainZone-P", lines_at(["One¹ and two² here."])),
              ("MarginTextZone-Notes",
               lines_at(["¹ First note.", "² Second note, which",
                         "runs to a second line."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 2 and rep["notes_anchored"] == 2
    assert '<note n="1" place="bottom">First note.</note>' in doc
    assert ('<note n="2" place="bottom">Second note, which\n'
            'runs to a second line.</note>') in doc


def test_two_notes_the_printer_set_on_one_line_are_two_notes(tmp_path):
    """`2-018` sets two short notes on one line, `2-038` three. A missed cut is
    silent: `validate` finds the note and its reference both absent."""
    blocks = [("MainZone-P", lines_at(["One\u00b9 and two\u00b2 here."])),
              ("MarginTextZone-Notes",
               lines_at(["\u00b9 First note. \u00b2 Second note."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 2 and rep["notes_anchored"] == 2
    assert '<note n="1" place="bottom">First note.</note>' in doc
    assert '<note n="2" place="bottom">Second note.</note>' in doc


def test_notes_are_emitted_in_the_printer_s_numbering_not_the_order_read(tmp_path):
    """Reading order is geometry, and fails at the foot of a page: `1-191` is askew
    with two notes on one line, `2-049` sets two notes 28 px apart."""
    blocks = [("MainZone-P", lines_at(["One¹ and two² here."])),
              ("MarginTextZone-Notes",
               lines_at(["² Second note.", "¹ First note."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 2
    assert doc.index('<note n="1"') < doc.index('<note n="2"')


def test_a_note_with_no_marker_keeps_its_read_position_after_the_numbered_ones(tmp_path):
    """`1-191` has one."""
    blocks = [("MainZone-P", lines_at(["One¹ here."])),
              ("MarginTextZone-Notes",
               lines_at(["Jackson, II, p. 17.", "¹ First note."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert doc.index('<note n="1"') < doc.index('<note place="bottom">')


def test_an_interior_marker_opens_a_note_only_next_in_the_printer_s_sequence(tmp_path):
    """A superscript mid-line can be a figure's locant, so it cuts only when set off
    by whitespace and one more than the open note: neither `\u00b3` after note 1
    nor `d\u00b2` does."""
    blocks = [("MainZone-P", lines_at(["One\u00b9 here."])),
              ("MarginTextZone-Notes",
               lines_at(["\u00b9 See (Fig. 155, d\u00b2, e\u00b9) and \u00b3 elsewhere."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 1
    assert "\u00b3 elsewhere" in doc


def test_a_marker_that_reads_nowhere_in_the_prose_stays_at_the_foot(tmp_path):
    blocks = [("MainZone-P", lines_at(["Body text with no marker in it."])),
              ("MarginTextZone-Notes", lines_at(["¹ An orphan."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 1 and rep["notes_anchored"] == 0
    assert rep["noterefs"] == 0
    assert '<note n="1" place="bottom">An orphan.</note>' in doc
    assert "<ref type=\"note\"" not in doc


def test_a_marker_printed_twice_is_two_references_to_one_note(tmp_path):
    """As on `1-147` and `1-226`."""
    blocks = [("MainZone-P", lines_at(["First¹ and again¹ here."])),
              ("MarginTextZone-Notes", lines_at(["¹ Ambiguous."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 1 and rep["notes_anchored"] == 1
    assert rep["noterefs"] == 2
    assert doc.count('<ref type="note" n="1" resp="#mz">¹</ref>') == 2
    assert doc.count('<note n="1" place="bottom">Ambiguous.</note>') == 1
    assert "is a reading" not in doc


def test_a_note_whose_marker_did_not_read_gets_no_n(tmp_path):
    """It is kept whole, not folded into the note below it."""
    blocks = [("MainZone-P", lines_at(["Body text.¹"])),
              ("MarginTextZone-Notes",
               lines_at(["Jackson, II, p. 17.", "¹ A real one."], 245))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["notes"] == 2
    assert '<note place="bottom">Jackson, II, p. 17.</note>' in doc
    assert "the recognizer dropped it" in doc


def _ruled_runover(tmp_path: Path, line: str) -> None:
    ruled(tmp_path, "note_runover", f"{line} | ")


def test_a_note_ruled_a_runover_is_no_longer_asked_about(tmp_path):
    """`rulings/note_runover` is keyed by the note's first line."""
    blocks = [("MainZone-P", lines_at(["Body text.¹"])),
              ("MarginTextZone-Notes",
               lines_at(["Jackson, II, p. 17.", "¹ A real one."], 245))]
    stores(tmp_path, "1-021", blocks)
    _ruled_runover(tmp_path, "mz_1-021_l2_1")
    doc, rep = gen.build("1-021", tmp_path)
    assert '<note place="bottom">Jackson, II, p. 17.</note>' in doc
    assert "the recognizer dropped it" not in doc
    assert rep["notes_ruled"] == 1


def test_a_runover_ruling_on_another_line_applies_to_nothing(tmp_path):
    blocks = [("MainZone-P", lines_at(["Body text.¹"])),
              ("MarginTextZone-Notes",
               lines_at(["Jackson, II, p. 17.", "¹ A real one."], 245))]
    stores(tmp_path, "1-021", blocks)
    _ruled_runover(tmp_path, "mz_1-021_l2_2")
    doc, _ = gen.build("1-021", tmp_path)
    assert "the recognizer dropped it" in doc


def test_a_quotation_of_several_paragraphs_keeps_them():
    """`3-055`: one band, and a paragraph opens where the print sets the line in and prints
    the opening mark again. Either alone opens none."""
    from harness.generate import _quoted_paragraphs

    def cut(*lines):
        by = {i: {"hpos": x, "height": 45} for i, (x, _) in enumerate(lines)}
        got = _quoted_paragraphs([(i, t) for i, (_, t) in enumerate(lines)], by)
        return [[i for i, _ in p] for p in got]
    assert cut((411, "‘No.’"), (514, "“When the sun"), (411, "have gone.")) == [[0], [1, 2]]
    assert cut((411, "she said,"), (413, "“Let us go,”"), (411, "and went.")) == [[0, 1, 2]]
    assert cut((411, "‘No.’"), (514, "When the sun"), (411, "have gone.")) == [[0, 1, 2]]
    assert cut((411, "‘No.’"), (514, "“After that")) == [[0], [1]]


def test_a_quote_zone_becomes_a_quote(tmp_path):
    blocks = [("MainZone-Quote", lines_at(["Quoted matter."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["quotes"] == 1 and "<quote>" in doc


def test_a_caption_line_is_not_body_text(tmp_path):
    """`gt/fig/` holds every caption, read by a human."""
    blocks = [("MainZone-P", lines_at(["Body text."]))]
    stores(tmp_path, "1-021", blocks)
    # A figure zone covering the line makes `page_lines` mark it `in_figdesc`.
    fig = tmp_path / "gt" / "fig" / "chukchi-1-021.xml"
    fig.parent.mkdir(parents=True, exist_ok=True)
    fig.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        f'<PrintSpace><TextBlock ID="g1" HPOS="{X0}" VPOS="190" WIDTH="1700" '
        f'HEIGHT="80" TAGREFS="T1"/></PrintSpace></Page></Layout>'
        f'<Tags><OtherTag ID="T1" TYPE="type" LABEL="GraphicZone-FigDesc"/></Tags>'
        f'</alto>', encoding="utf-8")
    doc, _ = gen.build("1-021", tmp_path)
    assert "Body text." not in doc


# ----------------------------------------------------- what the store cannot know

def test_mainzone_other_is_a_question_and_not_an_answer(tmp_path):
    """`MainZone-Other` is the catch-all: headings, tables, verse, captions."""
    blocks = [("MainZone-Other", lines_at(["THE CHUKCHEE."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["unresolved"] == 1
    assert "unresolved zone (MainZone-Other)" in doc
    assert "<head>" not in doc and "<table>" not in doc


def test_a_ratified_form_arrives_in_place_with_no_language(tmp_path):
    """The glyphs are ratified; the language is not. `tier1_terms` detects marks, so
    it fires on a German surname with a diaeresis as on a Chukchee form."""
    blocks = [("MainZone-P", lines_at(["the form kełiˊlın here"]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["handles"] == 1
    assert '<foreign index="1">kełiˊlın</foreign>' in doc
    # The one language is the prose's, on `<text>`. It does not satisfy the
    # validator, which reads a `<foreign>`'s own attribute.
    assert doc.count("xml:lang") == 1 and '<text xml:lang="en">' in doc


def test_the_handle_is_what_the_gate_refuses(tmp_path):
    """`validate` errors on the lang-less `<foreign>` the generator writes."""
    from harness.validate import validate
    blocks = [("MainZone-P", lines_at(["the form kełiˊlın here"]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    assert any("carries no xml:lang" in e for e in errs)


def measured(root: Path, *refs: str) -> None:
    """Each page's first line measured, without which a page fails its check."""
    from harness.zones import zones_digest
    p = root / "data" / "opens.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"pages": {
        r: {"opens": "indented", "indent": 0, "welded": False, "zones": zones_digest(r, root)}
        for r in refs}}), encoding="utf-8")


def _measured(tmp_path: Path, ref: str, opens: str, digest: str | None = None) -> None:
    """A `data/opens.json` entry, as `zones opens --commit` writes one."""
    from harness.zones import zones_digest
    p = tmp_path / "data" / "opens.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"pages": {ref: {
        "opens": opens, "indent": 0, "welded": False,
        "zones": digest or zones_digest(ref, tmp_path)}}}), encoding="utf-8")


def test_an_unmeasured_page_gets_no_opens_witness(tmp_path):
    """It is never derived from the zone label: `ruling answer page_join` would compare a value
    with itself."""
    blocks = [("MainZone-Continued", lines_at(["...continuing from the last page."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "<!-- opens:" not in doc
    assert "harness zones opens" in doc
    assert "zone-opens: continued" in doc


def test_a_measured_opening_is_transcribed_after_pb(tmp_path):
    """First after `<pb>`, where `validate` looks for it."""
    blocks = [("MainZone-Continued", lines_at(["...continuing from the last page."]))]
    stores(tmp_path, "1-021", blocks)
    _measured(tmp_path, "1-021", "flush to the measure")
    doc, _ = gen.build("1-021", tmp_path)
    assert re.search(r'<pb[^>]*/>\s*<!-- opens: flush to the measure '
                     r'\(measured off the raster: data/opens.json\) -->', doc)


def test_a_measurement_of_zones_since_rekeyed_is_not_written(tmp_path):
    blocks = [("MainZone-Continued", lines_at(["...continuing from the last page."]))]
    stores(tmp_path, "1-021", blocks)
    _measured(tmp_path, "1-021", "flush to the measure", digest="0" * 16)
    doc, _ = gen.build("1-021", tmp_path)
    assert "<!-- opens:" not in doc
    assert "no longer has" in doc


def test_a_page_opening_with_a_fresh_paragraph_says_so(tmp_path):
    blocks = [("MainZone-P", lines_at(["A new paragraph opens the page."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "zone-opens: fresh" in doc


def test_a_line_in_no_zone_is_kept_and_counted(tmp_path):
    """Stray junk is visible; a dropped line is not."""
    blocks = [("MainZone-P", lines_at(["Body text."]))]
    stores(tmp_path, "1-021", blocks, bands=[band("MainZone-P", 2000, 2100, 1)])
    doc, rep = gen.build("1-021", tmp_path)
    assert rep["outside_zones"] == 1
    assert "inside no zone" in doc and "Body text." in doc


def test_an_unknown_label_is_named_rather_than_silently_prose(tmp_path):
    """`config/zones.json` can gain a label the generator has no rule for."""
    blocks = [("MainZone-Verse", lines_at(["A line of verse."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["unknown_labels"] == "MainZone-Verse"
    assert "unknown zone label 'MainZone-Verse'" in doc


def test_a_discarded_stream_is_a_gap_and_the_prose_below_continues(tmp_path):
    """The 1900 *Materials*' Chukchi stream is not transcribed; the Russian under it
    is the page's first prose."""
    blocks = [("DiscardZone", lines_at(["", ""])),
              ("MainZone-Continued", lines_at(["продолженіе перевода."], 290))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert '<gap reason="not transcribed" unit="line" quantity="2"/>' in doc
    assert "zone-opens: continued" in doc
    assert rep["unknown_labels"] == ""


# -------------------------------------------------------------- honest refusals

def test_a_page_without_ground_truth_is_refused_with_the_verb_that_fixes_it(tmp_path):
    write_scan(tmp_path, "1-021")
    save_zones("1-021", [band("MainZone-P", 200, 300, 1)], tmp_path)
    with pytest.raises(gen.Unready, match="reading accept"):
        gen.build("1-021", tmp_path)


def test_a_page_without_keyed_zones_is_refused_too(tmp_path):
    alto(tmp_path, "1-021", [("MainZone-P", lines_at(["Body."]))])
    with pytest.raises(gen.Unready, match="zones edit"):
        gen.build("1-021", tmp_path)


def test_a_missing_raster_is_not_an_error_here(tmp_path):
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["Body."]))])
    # After the stores are written, not before: `save_zones` measures the raster.
    (tmp_path / "scans" / "chukchi-1-021.png").unlink()
    doc, rep = gen.build("1-021", tmp_path)
    assert rep["paragraphs"] == 1
    assert "<p>Body.</p>" in doc


def test_a_draft_is_rewritten_exactly_when_its_output_moves(tmp_path):
    blocks = [("MainZone-P", lines_at(["Body to-", "day."]))]
    stores(tmp_path, "1-021", blocks)
    assert gen.generate("1-021", tmp_path)["written"] is True
    again = gen.generate("1-021", tmp_path)
    assert again["written"] is False and again["why"] == "unchanged"
    before = gen.gen_path("1-021", tmp_path).read_text(encoding="utf-8")
    ruled(tmp_path, "hyphen", "to-day | keep")
    moved = gen.generate("1-021", tmp_path)
    assert moved["written"] is True
    assert gen.gen_path("1-021", tmp_path).read_text(encoding="utf-8") != before


def test_a_ruling_that_moves_nothing_rewrites_nothing(tmp_path):
    """A ruling on a word the page does not print."""
    blocks = [("MainZone-P", lines_at(["Body."]))]
    stores(tmp_path, "1-021", blocks)
    gen.generate("1-021", tmp_path)
    ruled(tmp_path, "hyphen", "to-day | keep")
    assert gen.generate("1-021", tmp_path)["why"] == "unchanged"


def test_a_skipped_row_carries_the_whole_key_set(tmp_path):
    """`emit` sets a table only when every record has the same keys."""
    blocks = [("MainZone-P", lines_at(["Body."]))]
    stores(tmp_path, "1-021", blocks)
    full = gen.generate("1-021", tmp_path)
    assert set(gen.skipped("1-022").keys()) == set(full.keys())


# --- the gate speaks once per open question ----------------------------------

def _validated(tmp_path, ref="1-021", body=None):
    from harness.validate import validate
    doc, _ = page(tmp_path, ref, [
        ("MainZone-P", lines_at(body or ["the form kełiˊlın here.¹"])),
        ("MarginTextZone-Notes", lines_at(["¹ See the authorities."], 245))])
    out = tmp_path / "tei" / f"chukchi-{ref}.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return validate(out, {"page_ref": ref, "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors


def test_a_langless_handle_is_not_also_reported_as_unexpanded(tmp_path):
    """One error per handle. `tei expand` refuses a span with no language, so naming
    it as the remedy would be no help."""
    errs = _validated(tmp_path)
    assert len([e for e in errs if "carries no xml:lang" in e]) == 1
    assert not [e for e in errs if "never expanded" in e]


def test_an_anchored_note_draws_no_complaint(tmp_path):
    errs = _validated(tmp_path)
    assert not [e for e in errs if "note" in e]


def test_a_note_at_the_foot_is_not_an_error(tmp_path):
    """Not even one whose marker is printed nowhere: it lacks only a reference."""
    errs = _validated(tmp_path, body=["no marker anywhere in this line."])
    assert not [e for e in errs if "note" in e]


def test_the_missing_opens_witness_is_the_error_that_remains(tmp_path):
    """The gate is what makes somebody run `zones opens`."""
    assert [e for e in _validated(tmp_path) if "opens:" in e]


# --- the shapes the generator emits are conformant TEI -----------------------


def _conformance(tmp_path, blocks) -> list[str]:
    from lxml import etree

    from harness.schema import check
    doc, _ = page(tmp_path, "1-021", blocks)
    return check(etree.ElementTree(etree.fromstring(doc.encode())), PROJECT)


def test_an_anchored_note_is_conformant(tmp_path):
    assert _conformance(tmp_path, [
        ("MainZone-P", lines_at(["Body text.¹"])),
        ("MarginTextZone-Notes", lines_at(["¹ See the authorities."], 245))]) == []


def test_a_note_left_at_the_foot_is_conformant(tmp_path):
    """A note nothing in the prose refers to."""
    assert _conformance(tmp_path, [
        ("MainZone-P", lines_at(["No marker here."])),
        ("MarginTextZone-Notes", lines_at(["¹ An orphan."], 245))]) == []


def test_a_typed_geographic_link_is_conformant(tmp_path):
    entry(tmp_path, "river:anadyr", canonical="Anadyr",
          aliases=[("Anadyr", True)])
    assert _conformance(tmp_path, [
        ("MainZone-P", lines_at(["They went up the Anadyr."]))]) == []


def test_the_figure_shape_is_conformant_on_a_real_figure_page(tmp_path):
    """The geometry comes from `gt/fig/`, which the fixtures above do not write.

    An unexpanded `index` handle is not conformant by design: `tei expand` replaces
    it. It stands on a `<foreign>`, or on the inner `<seg>` where a language ruling
    answered. Both are excluded by name, so any other fault still fails.
    """
    from lxml import etree

    from harness.schema import check
    if not (PROJECT / "gt" / "fig" / "chukchi-1-151.xml").exists():
        pytest.skip("1-151 has no figure store in this checkout")
    doc, rep = gen.build("1-151", PROJECT)
    assert rep["figures"] == 1
    errs = [e for e in check(etree.ElementTree(etree.fromstring(doc.encode())), PROJECT)
            if "attribute index for element foreign" not in e
            and "attribute index for element seg" not in e]
    assert errs == []


def test_a_figure_heads_the_paragraph_it_is_adjacent_to(tmp_path):
    """A figure inside a paragraph goes above it: a picture the text wraps round
    begins level with the paragraph's first lines. `1-151` is an ordinary
    text-figure page."""
    if not (PROJECT / "gt" / "fig" / "chukchi-1-151.xml").exists():
        pytest.skip("1-151 has no figure store in this checkout")
    doc, rep = gen.build("1-151", PROJECT)
    assert rep["figures"] == 1

    import re
    body = doc[doc.index("<body>"):]
    # The paragraph it heads is well down the page, not the first.
    blocks = [m.group(1) for m in re.finditer(r"<(p|figure|quote|table|head)\b", body)]
    i = blocks.index("figure")
    assert blocks[i + 1:i + 2] == ["p"], (
        f"a figure heads a paragraph; got {blocks[i:i + 2]}")
    # The placement is final, so a numbered figure carries no comment.
    assert "<!--" not in body[body.index("<figure"):body.index("</figure>")]


def test_a_figure_close_under_a_paragraph_stands_below_it():
    """The band of `2-038`'s first paragraph reaches a few pixels into fig. 219, and none
    of its lines does."""
    if not (PROJECT / "gt" / "fig" / "chukchi-2-038.xml").exists():
        pytest.skip("2-038 has no figure store in this checkout")
    import re
    doc, _ = gen.build("2-038", PROJECT)
    blocks = re.findall(r"<(p|figure|quote|table|head)\b", doc[doc.index("<body>"):])
    assert blocks[:3] == ["p", "figure", "p"]


def test_pictures_abreast_stand_in_the_order_of_their_numbers():
    from harness.generate import _abreast

    def fig(n, y0, y1):
        return {"n": n, "y": y0, "box": (0, y0, 9, y1)}
    # `1-114`: 8 stands beside 7, its top a hair higher; 9 begins beside 8's foot.
    assert [(f["n"], y) for f, y in _abreast(
        [fig("8", 744, 1705), fig("7", 753, 1379), fig("9", 1530, 3140)])] == [
        ("7", 744), ("8", 753), ("9", 1530)]
    # One under the other, or one of them without a number, they stay as they are.
    for row in ([fig("8", 10, 20), fig("7", 30, 40)], [fig("8", 10, 20), fig(None, 12, 40)]):
        assert [f for f, _ in _abreast(row)] == row


def test_a_figure_inside_the_last_paragraph_still_heads_it(tmp_path):
    """The last paragraph has no next band to measure against, so the test is its own
    bottom. On `1-157` fig. 36 sits at y 1602 in a band running 1393–3249, the last
    prose on the page."""
    if not (PROJECT / "gt" / "fig" / "chukchi-1-157.xml").exists():
        pytest.skip("1-157 has no figure store in this checkout")
    import re
    doc, rep = gen.build("1-157", PROJECT)
    assert rep["figures"] == 1
    body = doc[doc.index("<body>"):]
    blocks = [m.group(1) for m in re.finditer(r"<(p|figure|quote|table|head)\b", body)]
    assert blocks[-1] != "figure", (
        "the figure is inside the last paragraph, not below it")
    i = blocks.index("figure")
    assert blocks[i + 1:i + 2] == ["p"], f"got {blocks}"


# --- which tag a rule link takes ----------------------------------------------
#
# The four geographic classes take `<name type=…>`, their aliases being names by
# construction. Elsewhere an alias can be a common noun, so a rule says `<rs>`.


def test_a_geographic_link_is_a_typed_name(tmp_path):
    entry(tmp_path, "place:markova", canonical="Markova",
          aliases=[("Markova", True)])
    doc, _ = page(tmp_path, "1-021",
                  [("MainZone-P", lines_at(["he left Markova in June"]))])
    assert ('<name type="toponym" ref="place:markova" resp="#mz">Markova</name>'
            in doc)


def test_a_hydronym_class_takes_its_own_type(tmp_path):
    """`water:` and `river:`, by `ENTITY_CLASSES`."""
    entry(tmp_path, "river:anadyr", canonical="Anadyr",
          aliases=[("Anadyr", True)])
    doc, _ = page(tmp_path, "1-021",
                  [("MainZone-P", lines_at(["up the Anadyr to the camp"]))])
    assert ('<name type="hydronym" ref="river:anadyr" resp="#mz">Anadyr</name>'
            in doc)


def test_a_non_geographic_link_stays_an_rs(tmp_path):
    """*Reindeer people* is an ethnonym alias and a common noun."""
    entry(tmp_path, "people:chukchi", canonical="Chukchee",
          aliases=[("Reindeer people", True)])
    doc, _ = page(tmp_path, "1-021",
                  [("MainZone-P", lines_at(["the Reindeer people camp here"]))])
    assert '<rs ref="people:chukchi" resp="#mz">Reindeer people</rs>' in doc
    assert "<name" not in doc


# --- a Tier-1 form that is also an entity alias -------------------------------
#
# A rule may not reach inside a handle, but may enclose one: the store that lists
# `Veᵋñ` as an alias has made the judgement, and no glyph is touched.


def test_an_alias_coinciding_with_a_handle_is_wrapped_not_dropped(tmp_path):
    """The link says nothing of the language, so the handle stays lang-less."""
    entry(tmp_path, "place:anadyr", canonical="Anadyr",
          aliases=[(nfd("Veᵋñ"), True)])
    blocks = [("MainZone-P", lines_at([nfd("they call it Veᵋñ there")]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert nfd('<name type="toponym" ref="place:anadyr" resp="#mz">'
               '<foreign index="1">Veᵋñ</foreign></name>') in doc
    assert rep["handles"] == 1
    assert doc.count("xml:lang") == 1          # `<text>`'s, the prose's own


def test_an_alias_that_contains_a_handle_encloses_it(tmp_path):
    """A bay or cape is often named in English around a village's own form; dropping
    the longer alias would link the village."""
    entry(tmp_path, "place:anadyr", canonical="Anadyr",
          aliases=[(nfd("Veᵋñ there"), True)])
    blocks = [("MainZone-P", lines_at([nfd("they call it Veᵋñ there")]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert ('<name type="toponym" ref="place:anadyr" resp="#mz">'
            f'<foreign index="1">{nfd("Veᵋñ")}</foreign> there</name>') in doc


def test_the_wrapped_link_still_re_derives_at_the_gate(tmp_path):
    """The alias table is keyed on the link's own text, here all inside the
    `<foreign>`."""
    from harness.validate import validate
    entry(tmp_path, "place:anadyr", canonical="Anadyr",
          aliases=[(nfd("Veᵋñ"), True)])
    blocks = [("MainZone-P", lines_at([nfd("they call it Veᵋñ there")]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    assert not any("no longer derives" in e or "ref=" in e for e in errs)


# --- `auto: once` -------------------------------------------------------------


def test_a_once_form_is_linked_at_its_first_occurrence_only(tmp_path):
    entry(tmp_path, "people:chukchi", canonical="Chukchi",
          aliases=[("Chukchee", "once")])
    blocks = [("MainZone-P", lines_at(["The Chukchee say so.",
                                       "A Chukchee man told me."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert doc.count('<rs ref="people:chukchi"') == 1
    assert rep["links"] == 1


def test_a_once_forms_later_occurrences_ask_nothing_either(tmp_path):
    entry(tmp_path, "people:chukchi", canonical="Chukchi",
          aliases=[("Chukchee", "once")])
    blocks = [("MainZone-P", lines_at(["The Chukchee say so.",
                                       "A Chukchee man told me."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert "entity candidate" not in doc and rep["candidates"] == 0


def test_the_once_count_is_the_page_and_not_the_block(tmp_path):
    """`rendered` marks up one block at a time; a quote after a paragraph is certain
    to be two calls."""
    entry(tmp_path, "people:chukchi", canonical="Chukchi",
          aliases=[("Chukchee", "once")])
    blocks = [("MainZone-P", lines_at(["The Chukchee say so."])),
              ("MainZone-Quote", lines_at(["The Chukchee again."],
                                          y0=200 + LINE_H))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "<quote>" in doc
    assert doc.count('<rs ref="people:chukchi"') == 1


@pytest.mark.parametrize("auto", ["once", True])
def test_a_heading_takes_no_rules_link_and_leaves_it_to_the_text(tmp_path, auto):
    entry(tmp_path, "people:chukchi", canonical="Chukchi", aliases=[("Chukchee", auto)])
    doc, _ = _joined(tmp_path, [_entry("chI.1", "Chukchee Names", 11)],
                     ["CHUKCHEE NAMES. — The Chukchee say so."])
    assert "<label>CHUKCHEE NAMES.</label>" in doc
    assert doc.count('<rs ref="people:chukchi"') == 1


def test_a_ruling_links_a_name_in_a_heading(tmp_path):
    entry(tmp_path, "people:chukchi", canonical="Chukchi", aliases=[("Chukchee", "once")])
    said = ["CHUKCHEE NAMES. — The Chukchee say so."]
    _joined(tmp_path, [_entry("chI.1", "Chukchee Names", 11)], said)
    from harness.lines import page_lines
    line = page_lines(tmp_path / "gt/ocr/chukchi-1-031.xml", tmp_path, "1-031")[-1]["line_id"]
    ruled(tmp_path, "entity_link", f"{line} | CHUKCHEE | people:chukchi", by="ed")
    doc, _ = _joined(tmp_path, [_entry("chI.1", "Chukchee Names", 11)], said)
    assert '<label><rs ref="people:chukchi" resp="#gt">CHUKCHEE</rs> NAMES.</label>' in doc


def test_a_second_rule_link_on_a_once_form_fails_the_gate(tmp_path):
    from harness.validate import validate
    entry(tmp_path, "people:chukchi", canonical="Chukchi",
          aliases=[("Chukchee", "once")])
    blocks = [("MainZone-P", lines_at(["The Chukchee say so.",
                                       "A Chukchee man told me."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    doubled = doc.replace(
        "A Chukchee man",
        'A <rs ref="people:chukchi" resp="#mz">Chukchee</rs> man')
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doubled, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    assert any("already links it" in e for e in errs)
    assert not any("never carries a glyph" in e for e in errs)


def test_a_partial_overlap_is_refused_and_leaves_the_question(tmp_path):
    """`_AFTER` forbids a following letter or combining mark but not a hyphen, so an
    alias can stop inside a hyphenated handle."""
    entry(tmp_path, "water:keinu-weem", canonical="Bear River",
          aliases=[(nfd("Keiˊñu"), True)])
    blocks = [("MainZone-P",
               lines_at([nfd("beside the Keiˊñu-weˊem they camp")]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "straddles a Tier-1 handle" in doc
    assert "<rs" not in doc


def _occurrence_rows(tmp_path, rows: list[tuple[str, str, str, str]]) -> None:
    ruled(tmp_path, "entity_link", *(f"{ln} | {f} | {e}" for _, ln, f, e in rows))


def _asked_lines(doc: str) -> list[str]:
    import re
    return re.findall(r"against line (\S+?):", doc)


def test_an_occurrence_ruling_links_the_animal_and_leaves_the_verb_bare(tmp_path):
    """*bear* is `auto: no`. A row of `rulings/entity_link` links it at the row's
    rank, or `none` leaves it bare, and neither asks again."""
    from harness import rulings
    from harness.validate import validate
    entry(tmp_path, "taxon:ursus", canonical="Ursus", aliases=[("bear", False)])
    blocks = [("MainZone-P", lines_at(["the bear came near the camp,",
                                       "and they bear the load home."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    animal, verb = _asked_lines(doc)
    _occurrence_rows(tmp_path, [("1-021", animal, "bear", "taxon:ursus"),
                                ("1-021", verb, "bear", "none")])
    doc, rep = page(tmp_path, "1-021", blocks)
    assert '<rs ref="taxon:ursus" resp="#llm">bear</rs> came' in doc
    assert "they bear the load" in doc and "entity candidate" not in doc
    assert rep["occurrences_ruled"] == 2
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    ctx = {"page_ref": "1-021", "root": str(tmp_path), "figures_on_page": [],
           "ocr_lines": [], "toc_window": []}
    assert not [e for e in validate(out, ctx).errors if "re-derive" in e]
    out.write_text(doc.replace('ref="taxon:ursus" resp="#llm"',
                               'ref="taxon:ursus" resp="#gt"'), encoding="utf-8")
    assert any("does not re-derive" in e for e in validate(out, ctx).errors)
    assert rulings.dead(tmp_path, ["1-021"])["summary"]["entity_link"] == "2/2 live"


def test_an_entry_ruled_on_a_form_inside_a_longer_name_is_refused(tmp_path):
    """`Mäˊᵋmi` inside `Mäˊᵋmi-piˊlhɪn` is another place, so `none` is the only ruling
    a straddle takes."""
    from harness import rulings
    entry(tmp_path, "water:keinu-weem", canonical="Bear River",
          aliases=[(nfd("Keiˊñu"), True)])
    blocks = [("MainZone-P",
               lines_at([nfd("beside the Keiˊñu-weˊem they camp")]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    (line,) = _asked_lines(doc)
    _occurrence_rows(tmp_path, [("1-021", line, nfd("Keiˊñu"), "water:keinu-weem")])
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "straddles a Tier-1 handle" in doc and "<rs" not in doc
    (dead,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert dead["kind"] == "entity_link" and "longer native name" in dead["why"]
    _occurrence_rows(tmp_path, [("1-021", line, nfd("Keiˊñu"), "none")])
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "entity candidate" not in doc


# ------------------------------------------------------ cross-reference marks


def test_a_printed_cross_reference_is_marked_in_the_page(tmp_path):
    """The numeral alone: `Figs. 214, 215` names two pictures."""
    blocks = [("MainZone-P", lines_at(["as shown in Fig. 87 above"]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert 'Fig. <ref type="figure" n="87" resp="#mz">87</ref> above' in doc
    assert rep["figrefs"] == 1


def test_a_plate_scoped_number_carries_the_plate_that_scopes_it(tmp_path):
    """The book restarts figure numbering at 1 on every plate."""
    blocks = [("MainZone-P", lines_at(["(see Plate XXVII, Fig. 3)"]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert '<ref type="plate" n="XXVII" resp="#mz">XXVII</ref>' in doc
    assert '<ref type="figure" n="3" cRef="Plate XXVII" resp="#mz">3</ref>' in doc
    assert rep["figrefs"] == 2


def test_another_authors_plate_is_not_marked(tmp_path):
    """`Sauer, Plate XIV` is Sauer's, and this book has a Plate XIV too."""
    (tmp_path / "edition").mkdir(exist_ok=True)
    (tmp_path / "edition" / "authorities.json").write_text(json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "sauer1802", "ref": "1-023", "folio": "3",
                         "cited_as": [{"name": "Sauer"}],
                         "printed": [{"ref": "1-023", "text": "SAUER."}]}]}),
        encoding="utf-8")
    (tmp_path / "edition" / "runs.json").write_text(json.dumps({"runs": [
        {"id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
         "refs": ["1-023"], "source": "edition/authorities.json"}]}), encoding="utf-8")
    blocks = [("MainZone-P", lines_at(["compare Sauer, Plate XIV, p. 321",
                                       "and Plate XIV of this book"], 200))]
    doc, rep = page(tmp_path, "1-021", blocks)
    # The second goes unmarked too, knowingly: the guard cannot tell it from
    # `Nelson, Plates LXXXVIII and LXXXIX`, and a reference left plain is safer than
    # a wrong link. `docs/decisions.md`.
    assert rep["figrefs"] == 0
    assert 'Sauer, Plate XIV' in doc


def test_a_sentence_break_restores_this_book_s_own_plate(tmp_path):
    """A citation ends with its sentence."""
    (tmp_path / "edition").mkdir(exist_ok=True)
    (tmp_path / "edition" / "authorities.json").write_text(json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "sauer1802", "ref": "1-023", "folio": "3",
                         "cited_as": [{"name": "Sauer"}],
                         "printed": [{"ref": "1-023", "text": "SAUER."}]}]}),
        encoding="utf-8")
    (tmp_path / "edition" / "runs.json").write_text(json.dumps({"runs": [
        {"id": "authorities", "kind": "authorities", "title": "Authorities Quoted",
         "refs": ["1-023"], "source": "edition/authorities.json"}]}), encoding="utf-8")
    blocks = [("MainZone-P", lines_at(["compare Sauer, Plate XIV, p. 321.",
                                       "The drum is drawn in Plate XIV"], 200))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert rep["figrefs"] == 1                      # the second one, not Sauer's


def test_prose_naming_no_picture_is_marked_nowhere(tmp_path):
    """`figrefs` is reported even at 0."""
    blocks = [("MainZone-P", lines_at(["The paddle is short and broad."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert "<ref" not in doc
    assert rep["figrefs"] == 0


# ------------------------------------------------------------ cited works
#
# `Nelson` is a man and a book, and both entries claim the form. The printed
# citation form decides, by the rule in `harness/citations.py`.


def _authorities(tmp_path: Path) -> None:
    """The printed resolution table, as `Authorities Quoted` holds it."""
    (tmp_path / "edition").mkdir(exist_ok=True)
    (tmp_path / "edition" / "authorities.json").write_text(json.dumps({
        "source": {"refs": ["1-023"]},
        "authorities": [{"key": "nelson1899", "ref": "1-023", "folio": "3",
                         "author": "E. W. Nelson", "year": 1899,
                         "title": "The Eskimo about Bering Strait",
                         "cited_as": [{"name": "Nelson"}],
                         "printed": [{"ref": "1-023", "text": "NELSON."}]}]}),
        encoding="utf-8")
    (tmp_path / "edition" / "runs.json").write_text(json.dumps({"runs": [
        {"id": "authorities", "kind": "authorities",
         "title": "Authorities Quoted", "refs": ["1-023"],
         "source": "edition/authorities.json"}]}), encoding="utf-8")


def _both_nelsons(tmp_path: Path) -> None:
    entry(tmp_path, "person:nelson", canonical="E. W. Nelson",
          aliases=[("Nelson", False)])
    entry(tmp_path, "source:nelson-1899", canonical="The Eskimo about Bering Strait",
          aliases=[("Nelson", False)], extra="- authority: nelson1899\n")


def test_a_cited_name_is_linked_to_the_work(tmp_path):
    """A citation is a name with a locator attached."""
    _authorities(tmp_path)
    _both_nelsons(tmp_path)
    blocks = [("MainZone-P", lines_at(["Compare Nelson, pp. 27, 28."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert '<rs ref="source:nelson-1899" resp="#mz">Nelson</rs>, pp. 27, 28.' in doc
    assert rep["links"] == 1
    assert "entity candidate" not in doc          # the question is answered


def test_the_same_name_without_a_locator_links_the_disambiguation(tmp_path):
    """Nothing mechanical says which Nelson; "one of the store's Nelsons" is true
    either way."""
    _authorities(tmp_path)
    _both_nelsons(tmp_path)
    blocks = [("MainZone-P", lines_at(["as Nelson found. The sled is short."]))]
    doc, rep = page(tmp_path, "1-021", blocks)
    assert '<rs ref="disambig:nelson" resp="#mz">Nelson</rs>' in doc
    assert "entity candidate" not in doc
    assert rep["links"] == 1


def test_a_citation_the_store_cannot_resolve_gets_the_card_not_the_work(tmp_path):
    """Without `authority:` nothing joins the printed name to an entry, even when
    only one `source:` claims it."""
    _authorities(tmp_path)
    entry(tmp_path, "person:nelson", aliases=[("Nelson", False)])
    entry(tmp_path, "source:nelson-1899", aliases=[("Nelson", False)])
    blocks = [("MainZone-P", lines_at(["Compare Nelson, pp. 27, 28."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert 'ref="source:nelson-1899"' not in doc
    assert '<rs ref="disambig:nelson" resp="#mz">Nelson</rs>' in doc


def test_a_citation_does_not_spend_the_cards_one_link(tmp_path):
    _authorities(tmp_path)
    _both_nelsons(tmp_path)
    blocks = [("MainZone-P", lines_at(
        ["Compare Nelson, pp. 27, 28. As Nelson found, the sled is short."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert '<rs ref="source:nelson-1899" resp="#mz">Nelson</rs>, pp. 27' in doc
    assert '<rs ref="disambig:nelson" resp="#mz">Nelson</rs> found' in doc


def test_a_disambiguation_is_linked_once_a_page(tmp_path):
    entry(tmp_path, "people:eskimo", aliases=[("Eskimo", True)])
    entry(tmp_path, "people:yupik", aliases=[("Eskimo", False)])
    blocks = [("MainZone-P", lines_at(["The Eskimo trade.", "An Eskimo boat."])),
              ("MainZone-P", lines_at(["Eskimo again."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert doc.count('ref="disambig:eskimo"') == 1
    assert "entity candidate" not in doc


def test_a_disambiguation_is_linked_once_a_page_per_spelling(tmp_path):
    """1-031's `taˊn˙ñɪtan (pl. taˊn˙ñɪt)`: two spellings of one card, each
    linked once (the editor, 2026-12-24). A case variant is the same spelling."""
    from test_entities import _word

    entry(tmp_path, "people:koryak")
    entry(tmp_path, "people:russians")
    _word(tmp_path, "tannit", "people:koryak people:russians",
          [("Tannitan", ""), ("Tannit", "")])
    blocks = [("MainZone-P", lines_at(
        ["call each other Tannitan (pl. Tannit), and", "TANNIT again, Tannitan."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert doc.count('ref="disambig:tannit"') == 2
    assert '<rs ref="disambig:tannit" resp="#mz">Tannitan</rs> (pl. ' \
           '<rs ref="disambig:tannit" resp="#mz">Tannit</rs>)' in doc


def _markova(tmp_path, text="the fair at Markova is large"):
    return page(tmp_path, "1-021", [("MainZone-P", lines_at([text]))])[0]


LLM = 'ref="{}" resp="#llm">Markova</'


def test_an_unapproved_entry_links_at_the_models_rank(tmp_path):
    entry(tmp_path, "place:markova", review="mz", aliases=[("Markova", True)])
    assert LLM.format("place:markova") in _markova(tmp_path)


def test_an_unapproved_spelling_of_an_approved_entry_links_at_the_models_rank(tmp_path):
    p = entry(tmp_path, "place:markovo", aliases=[("Markova", True)])
    p.write_text(p.read_text(encoding="utf-8").replace(
        "| Markova |  | yes | |", "| Markova | | yes | | model:a | mz |"), encoding="utf-8")
    assert LLM.format("place:markovo") in _markova(tmp_path)


@pytest.mark.parametrize("auto", [True, False])
def test_nothing_unapproved_changes_what_an_approved_name_does(tmp_path, auto):
    """It links as it did, or stays the question it was; `entity check` says who gives way."""
    entry(tmp_path, "place:markova", aliases=[("Markova", auto)])
    alone = _markova(tmp_path)
    assert ('ref="place:markova" resp="#mz"' in alone) == auto
    entry(tmp_path, "person:markova", review="mz", aliases=[("Markova", True)])
    assert _markova(tmp_path) == alone
    rep = entities.check(tmp_path)
    assert rep["ok"] and rep["collisions"][0]["unapproved"] == "person:markova"


def test_two_unapproved_claims_are_a_question(tmp_path):
    entry(tmp_path, "place:markova", review="mz", aliases=[("Markova", True)])
    entry(tmp_path, "person:markova", review="mz", aliases=[("Markova", True)])
    doc = _markova(tmp_path)
    assert "<rs" not in doc and "<name" not in doc
    assert "person:markova or place:markova" in doc or "place:markova or person:markova" in doc
    assert entities.check(tmp_path)["ok"]


def test_a_ruling_on_the_line_outranks_a_link_nothing_approved_makes(tmp_path):
    text = "the fair at Markova is large, and Markova is far"
    entry(tmp_path, "place:markova", review="mz", aliases=[("Markova", False)])
    line, = _asked_lines(_markova(tmp_path, text))
    entry(tmp_path, "place:markova", review="mz", aliases=[("Markova", True)])
    assert _markova(tmp_path, text).count('ref="place:markova"') == 2
    ruled(tmp_path, "entity_link", f"{line} | Markova | none")
    assert "place:markova" not in _markova(tmp_path, text)


def test_an_unapproved_work_is_linked_by_its_citation(tmp_path):
    _authorities(tmp_path)
    entry(tmp_path, "source:nelson-1899", canonical="The Eskimo", review="mz",
          aliases=[("Nelson", False)], extra="- authority: nelson1899\n")
    blocks = [("MainZone-P", lines_at(["Compare Nelson, pp. 27, 28."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert '<rs ref="source:nelson-1899" resp="#llm">Nelson</rs>' in doc


def test_the_rule_chooses_among_the_stores_claims_and_never_adds_one(tmp_path):
    """A work whose entry does not list the printed form is not linked by it."""
    _authorities(tmp_path)
    entry(tmp_path, "source:nelson-1899", canonical="The Eskimo",
          aliases=[("Bering Strait", False)], extra="- authority: nelson1899\n")
    blocks = [("MainZone-P", lines_at(["Compare Nelson, pp. 27, 28."]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert "<rs" not in doc


def test_a_broken_word_does_not_continue_into_the_footnotes():
    """`1-075`, `1-091`, `1-203` and `1-243` end their last body line on a broken
    word, and the next line is the first footnote. A join across the two zones takes
    the note's marker into the body."""
    recs = [
        {"text": "sailed from the mouth of the Kolyma west-", "zone": "MainZone-P"},
        {"text": "¹ Bogoras, Chukchee Materials, p. 345.",
         "zone": "MarginTextZone-Notes"},
    ]
    got = joined_words(recs)[0]
    assert got[0].endswith("west-"), "the stem keeps its hyphen and takes nothing"
    assert got[1].startswith("¹"), "the note keeps the marker at its head"


def test_a_broken_word_still_joins_inside_one_zone():
    """Records with no zone label join too. The hyphen stays: a compound's own hyphen
    at a line end looks the same as a break (`reindeer-owner`, `tree-trunk`)."""
    same = [{"text": "at a consider-", "zone": "MainZone-P"},
            {"text": "able distance", "zone": "MainZone-P"}]
    assert joined_words(same)[0] == ["at a consider-able", "distance"]
    bare = [{"text": "at a consider-"}, {"text": "able distance"}]
    assert joined_words(bare)[0] == ["at a consider-able", "distance"]


def test_a_figure_locant_is_not_a_footnote_marker():
    """`1-285` prints `(Fig. 155, d², e¹)`. A locant is whatever `figrefs.locant_run`
    takes after a figure reference, so every member of the list is one and not
    only the last; a superscript outside the run is a marker (`keying_spec.md`
    §2.10)."""
    ref = '<ref type="figure" n="155" resp="#mz">155</ref>'
    body = [f'      <p>They are long, thin tubes¹ (Fig. {ref}, d², '
            f'e¹), inside of which the needles sit; figured by Nelson.²</p>']
    pats = patterns_of("bogoras-chukchee")
    assert gen._marker_sites(body, "¹", pats) == [(0, body[0].index("¹") + 1)], \
        "tubes¹ is the only ¹ that is not a locant"
    assert len(gen._marker_sites(body, "²", pats)) == 1, \
        "d² is a locant however the run is punctuated; Nelson.² is the marker"


def test_a_locant_run_is_bounded_by_the_reference_that_produced_it():
    """In `Fig. 53, a, a narwhal` the run stops before `narwhal`, which fails the
    `\\b`."""
    ref = '<ref type="figure" n="53" resp="#mz">53</ref>'
    spans = gen._locant_spans(f'(Fig. {ref}, a, a narwhal) and a note¹',
                              patterns_of("bogoras-chukchee"))
    assert len(spans) == 1
    a, b = spans[0]
    assert f'(Fig. {ref}, a, a narwhal) and a note¹'[a:b] == ", a, a"


# --- the ToC join: which heading the printed folio says opens here -------------
#
# Three printed witnesses: the folio `edition/toc.json` gives a heading, the folio in
# the running title, and the heading's title at the front of a block. All three make a
# milestone; the first two alone make a question. A heading the ToC does not put on
# this folio is never looked for.


def toc(tmp_path: Path, entries: list[dict]) -> None:
    """`edition/toc.json` in the store's own bare-list shape (`load_toc`'s note)."""
    d = tmp_path / "edition"
    d.mkdir(exist_ok=True)
    (d / "toc.json").write_text(json.dumps(entries), encoding="utf-8")


def _entry(id, title, page_start, level=2, number=None) -> dict:
    return {"id": id, "title": title, "page_start": page_start,
            "level": level, "number": number, "chapter": None}


def _joined(tmp_path, entries, lines, folio="11", label="MainZone-P"):
    """One page: a running title carrying `folio`, then one block of `lines`.

    `bands_for` lays bands down contiguously, so the body's y0 follows from the lines
    above it.
    """
    toc(tmp_path, entries)
    head = [("RunningTitleZone",
             lines_at([folio, f"{folio} BOGORAS, THE CHUKCHEE."]))] if folio else []
    y0 = 200 + LINE_H * sum(len(ls) for _, ls in head)
    return page(tmp_path, "1-031", head + [(label, lines_at(lines, y0))])


def test_the_printed_folio_says_which_heading_to_look_for(tmp_path):
    doc, rep = _joined(tmp_path, [_entry("chI.1", "Names", 11)],
                       ["NAMES. — The name of the Chukchee is derived from"])
    assert rep["milestones"] == 1 and rep["milestones_missing"] == 0
    assert '<milestone unit="section" n="chI.1" resp="#mz"/>' in doc
    # The printed head stays, beside the milestone. How it is set is the
    # stylesheet's, so no `@rend`.
    assert "<label>NAMES.</label> — The name" in doc
    assert "rend=" not in doc


def test_a_title_the_book_prints_twice_is_not_ambiguous_once_the_folio_scopes_it(tmp_path):
    """The book prints `Names`, `Anui Fair` and `Taboos` twice each."""
    doc, rep = _joined(tmp_path,
                       [_entry("chI.1", "Names", 11), _entry("chXX.1", "Names", 400)],
                       ["NAMES. — The name of the Chukchee is derived from"])
    assert rep["milestones"] == 1
    assert 'n="chI.1"' in doc and "chXX.1" not in doc


def test_a_head_must_be_set_off_by_the_printers_mark(tmp_path):
    """A run-in head (`TITLE. — `) or a head on its own line. `1-359` prints this
    sentence."""
    doc, rep = _joined(tmp_path, [_entry("chI.1", "Names", 11)],
                       ["Names of native villages and other localities are"])
    assert rep["milestones"] == 0 and rep["milestones_missing"] == 1
    assert 'resp="#mz"' not in doc


def test_a_heading_mentioned_mid_paragraph_is_not_a_heading(tmp_path):
    _, rep = _joined(tmp_path, [_entry("chI.1", "Names", 11)],
                     ["The chapter that follows is NAMES. — and it discusses"])
    assert rep["milestones"] == 0 and rep["milestones_missing"] == 1


def test_the_match_is_word_sequence_equality_and_not_containment(tmp_path):
    """`toc_search` allows containment because it checks a heading a model read; here
    the match is the only witness."""
    _, rep = _joined(tmp_path, [_entry("chI.1", "Names", 11)],
                     ["NAMES AND HABITAT. — The name of the Chukchee is"])
    assert rep["milestones"] == 0 and rep["milestones_missing"] == 1


def test_the_entrys_printed_number_may_lead_its_title(tmp_path):
    doc, rep = _joined(tmp_path,
                       [_entry("chI", "Names and Habitat", 11, level=1, number="I")],
                       ["I. — NAMES AND HABITAT."], label="MainZone-Other")
    assert rep["milestones"] == 1
    assert '<milestone unit="chapter" n="chI" resp="#mz"/>' in doc


def test_a_head_carrying_a_note_marker_keeps_the_marker(tmp_path):
    """`3-146`: the note is on the whole chapter. A block that is only a heading is
    dropped; this one stays, or the note would lose the one place it anchors."""
    doc, rep = _joined(
        tmp_path,
        [_entry("chXXIII", "Contact of the Chukchee with the Russians", 11,
                level=1, number="XXIII")],
        ["XXIII. — CONTACT OF THE CHUKCHEE WITH THE RUSSIANS.¹"],
        label="MainZone-Other")
    assert rep["milestones"] == 1 and rep["unresolved"] == 0
    assert '<milestone unit="chapter" n="chXXIII" resp="#mz"/>' in doc
    assert "RUSSIANS.</label>¹" in doc


def test_a_chapter_and_its_first_section_are_two_heads_in_one_block(tmp_path):
    """`1-096` opens chapter IV so. Each match consumes its head and the walk resumes
    after it. Only the line break sets the first head off: a bare period is not a
    mark, or any sentence opening with a title would match."""
    doc, rep = _joined(
        tmp_path,
        [_entry("chIV", "Reindeer-Breeding", 11, level=1, number="IV"),
         _entry("chIV.1", "Groups of Reindeer-Breeders", 11)],
        ["IV. — REINDEER-BREEDING.",
         "GROUPS OF REINDEER-BREEDERS. — The domestication of the reindeer"])
    assert rep["milestones"] == 2 and rep["milestones_missing"] == 0
    assert doc.index('n="chIV"') < doc.index('n="chIV.1"')


def test_front_matter_never_becomes_a_milestone(tmp_path):
    """Nor a question: level 0 has no unit."""
    _, rep = _joined(tmp_path, [_entry("front.introductory", "Introductory", 11, level=0)],
                     ["INTRODUCTORY. — This volume deals with"])
    assert rep["milestones"] == 0 and rep["milestones_missing"] == 0


def test_an_expected_heading_not_printed_is_a_named_question(tmp_path):
    """The cause may be a zone merged into the prose or a ToC folio off by one, so the
    comment names both stores."""
    doc, rep = _joined(tmp_path,
                       [_entry("chVIII", "Food", 11, level=1, number="VIII")],
                       ["of the moment by young men or boys, and the"])
    assert rep["milestones_missing"] == 1
    assert "expected milestone for chVIII (Food) not found on this page" in doc
    assert "`harness zones edit`" in doc and "edition/toc.json if the folio" in doc
    assert "<milestone" not in doc                              # nothing wrote one


def test_no_printed_folio_means_the_join_did_not_run(tmp_path):
    """Which is not the same finding as "the ToC opens nothing here". Only where a
    running title is keyed: a page with no folio zone asks nothing."""
    toc(tmp_path, [_entry("chI.1", "Names", 11)])
    doc, rep = page(tmp_path, "1-031", [
        ("RunningTitleZone", lines_at(["BOGORAS, THE CHUKCHEE."])),
        ("MainZone-P", lines_at(["NAMES. — The name of the Chukchee is derived from"],
                                200 + LINE_H))])
    assert rep["folio"] is None
    assert rep["milestones"] == 0 and rep["milestones_missing"] == 0
    assert "ToC join did not run" in doc


def test_the_join_takes_the_printed_folio_and_never_a_prediction(tmp_path):
    """`expected_folio` comes through the seam ledger and inherits every error
    upstream of it."""
    doc, rep = _joined(tmp_path, [_entry("chI.1", "Names", 28)],
                       ["NAMES. — The name of the Chukchee is derived from"],
                       folio="2S")
    assert rep["milestones"] == 0 and rep["milestones_missing"] == 0
    assert "ToC join did not run" in doc


def test_a_ruled_milestone_is_re_derived_by_the_gate(tmp_path):
    from harness.validate import validate
    toc(tmp_path, [_entry("chI.1", "Names", 11)])
    doc, _ = _joined(tmp_path, [_entry("chI.1", "Names", 11)],
                     ["NAMES. — The name of the Chukchee is derived from"])
    ctx = {"page_ref": "1-031", "root": str(tmp_path), "figures_on_page": [],
           "ocr_lines": [], "toc_window": []}
    out = tmp_path / "tei" / "chukchi-1-031.xml"
    out.parent.mkdir(parents=True, exist_ok=True)

    out.write_text(doc, encoding="utf-8")
    assert not [e for e in validate(out, ctx).errors if "milestone" in e]

    out.write_text(doc.replace('<pb n="11"/>', '<pb n="12"/>'), encoding="utf-8")
    errs = [e for e in validate(out, ctx).errors if "does not re-derive" in e]
    assert len(errs) == 1 and "chI.1" in errs[0]


def test_a_human_placed_milestone_may_not_borrow_the_rules_rank(tmp_path):
    """A milestone the join would not make must carry no `@resp`."""
    from harness.validate import validate
    toc(tmp_path, [_entry("chI.1", "Names", 11), _entry("chI.2", "Habitat", 90)])
    doc, _ = _joined(tmp_path, [_entry("chI.1", "Names", 11), _entry("chI.2", "Habitat", 90)],
                     ["NAMES. — The name of the Chukchee is derived from"])
    out = tmp_path / "tei" / "chukchi-1-031.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    ctx = {"page_ref": "1-031", "root": str(tmp_path), "figures_on_page": [],
           "ocr_lines": [], "toc_window": []}

    hand = '<milestone unit="section" n="chI.2"/>'
    out.write_text(doc.replace('<pb n="11"/>', f'<pb n="11"/>{hand}'), encoding="utf-8")
    assert not [e for e in validate(out, ctx).errors if "re-derive" in e]

    borrowed = '<milestone unit="section" n="chI.2" resp="#mz"/>'
    out.write_text(doc.replace('<pb n="11"/>', f'<pb n="11"/>{borrowed}'), encoding="utf-8")
    assert [e for e in validate(out, ctx).errors if "does not re-derive" in e]


def test_a_block_that_is_only_a_heading_stops_being_a_question(tmp_path):
    """The ToC answers what the `MainZone-Other` block is, so both the comment and the
    block go. The title is not copied beside the milestone: the renderer sets it from
    the ToC by id."""
    doc, rep = _joined(tmp_path,
                       [_entry("chXI", "Games", 11, level=1, number="XI")],
                       ["XI. — GAMES."], label="MainZone-Other")
    assert rep["milestones"] == 1 and rep["unresolved"] == 0
    assert '<milestone unit="chapter" n="chXI" resp="#mz"/>' in doc
    assert "unresolved zone" not in doc
    assert "GAMES" not in doc


def test_a_block_with_more_than_its_heading_is_still_a_question(tmp_path):
    """The head says nothing about the table or verse under it."""
    doc, rep = _joined(tmp_path, [_entry("chXI", "Games", 11, level=1, number="XI")],
                       ["XI. — GAMES.", "Ball. Rope. Buckle. Top."],
                       label="MainZone-Other")
    assert rep["milestones"] == 1 and rep["unresolved"] == 1
    assert "unresolved zone" in doc and "Ball. Rope." in doc


def test_the_reading_view_titles_a_milestone_from_the_toc(tmp_path):
    """With no entry it shows the bare id, which is visibly not a heading."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-031.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>'
                 '<pb n="11"/><milestone unit="chapter" n="chXI"/>'
                 '</body></text></TEI>', encoding="utf-8")
    plain = tei_html.render(p)["html"]
    link = ('<a class="head-link" href="#chXI" '
            'aria-label="Link to this section">#</a>')
    assert f'<h2 class="milestone chapter" id="chXI">{link}chXI</h2>' in plain

    got = tei_html.render(p, {"chXI": {"number": "XI", "title": "Games"}})["html"]
    assert (f'<h2 class="milestone chapter" id="chXI">{link}'
            '<span class="milestone-n">XI</span>'
            '<span class="milestone-t">Games</span></h2>') in got


def test_the_render_cache_names_the_toc_among_its_inputs(tmp_path):
    """`stores.render` is memoised, and titles are part of what it renders."""
    from harness.web import stores
    toc(tmp_path, [_entry("chXI", "Games", 11, level=1, number="XI")])
    p = tmp_path / "tei" / "chukchi-1-031.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>'
                 '<pb n="11"/><milestone unit="chapter" n="chXI"/>'
                 '</body></text></TEI>', encoding="utf-8")
    assert ">Games</span></h2>" in stores.render(p, tmp_path)["html"]

    toc(tmp_path, [_entry("chXI", "Games and Sports", 11, level=1, number="XI")])
    assert ">Games and Sports</span></h2>" in stores.render(p, tmp_path)["html"]


def test_a_section_head_gets_no_number_because_the_book_prints_none(tmp_path):
    """Only chapters have a printed `number`; `VI.2` is a numeral the book never
    sets."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-031.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="11"/>'
                 '<milestone unit="section" n="chVI.1"/></body></text></TEI>',
                 encoding="utf-8")
    got = tei_html.render(p, {"chVI.1": {"number": "", "title": "Hunting"}})["html"]
    assert 'class="milestone section"' in got and "milestone-n" not in got
    assert '<span class="milestone-t">Hunting</span>' in got


def test_a_run_in_head_leaves_the_milestone_an_anchor(tmp_path):
    """The words are already on the page. What decides is a `<label>` at the front of
    the next block, not the level."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-151.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="115"/>'
                 '<milestone unit="subsection" n="chVI.2"/>'
                 '<p><label>SEAL-HUNTING.</label> — The Maritime Chukchee</p>'
                 '</body></text></TEI>', encoding="utf-8")
    got = tei_html.render(p, {"chVI.2": {"number": "", "title": "Seal-Hunting"}})["html"]
    assert '<span class="milestone anchor subsection" id="chVI.2"></span>' in got
    assert '<span class="runin">SEAL-HUNTING.</span>' in got
    assert "Seal-Hunting" not in got          # the ToC's casing is not set here


def test_a_figure_between_the_milestone_and_the_head_does_not_set_it_twice(tmp_path):
    """On `1-242` Fig. 103 floats between the section boundary and the paragraph that
    carries the head."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-242.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="186"/>'
                 '<milestone unit="subsection" n="chVII.16"/>'
                 '<figure n="103"><figDesc>Fig. 103, a, Clay Lamp</figDesc></figure>'
                 '<p><label>KETTLE.</label> — The old women still have</p>'
                 '</body></text></TEI>', encoding="utf-8")
    got = tei_html.render(p, {"chVII.16": {"number": "", "title": "Kettle"}})["html"]
    assert '<span class="milestone anchor subsection" id="chVII.16"></span>' in got
    assert got.count("KETTLE") == 1, "the compositor's head, set once"
    assert "Kettle" not in got, "and not a second one out of the ToC"


def test_a_comment_between_the_milestone_and_the_head_is_stepped_over_too(tmp_path):
    """A comment's `tag` in lxml is a callable, so asking its name would raise."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-242.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="186"/>'
                 '<milestone unit="subsection" n="chVII.16"/>'
                 '<!-- entity candidate: mentioned above -->'
                 '<p><label>KETTLE.</label> — The old women still have</p>'
                 '</body></text></TEI>', encoding="utf-8")
    got = tei_html.render(p, {"chVII.16": {"number": "", "title": "Kettle"}})["html"]
    assert '<span class="milestone anchor subsection" id="chVII.16"></span>' in got
    assert got.count("KETTLE") == 1


def test_a_section_whose_page_prints_no_head_still_gets_one_after_a_figure(tmp_path):
    """So the renderer steps over floats and does not search for a `<label>` anywhere
    below."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-242.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="186"/>'
                 '<milestone unit="subsection" n="chVII.16"/>'
                 '<figure n="103"><figDesc>Fig. 103, a, Clay Lamp</figDesc></figure>'
                 '<p>The old women still have a vivid recollection</p>'
                 '</body></text></TEI>', encoding="utf-8")
    got = tei_html.render(p, {"chVII.16": {"number": "", "title": "Kettle"}})["html"]
    assert '<span class="milestone-t">Kettle</span>' in got


def test_a_label_in_a_list_is_still_a_list_term(tmp_path):
    """TEI uses `<label>` for a gloss list's term and a run-in head; the parent tells
    them apart."""
    from harness import tei_html
    p = tmp_path / "tei" / "chukchi-1-031.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="11"/>'
                 '<list type="gloss"><label>qora-ñɪ</label><item>reindeer</item>'
                 '</list></body></text></TEI>', encoding="utf-8")
    got = tei_html.render(p)["html"]
    assert '<li class="label">' in got and 'class="runin"' not in got


# ------------------------------------------- the compositor's hyphen, in the TEI

def test_a_broken_word_the_corpus_accounts_for_is_set_whole(tmp_path):
    """`1-022` sets `Chukchee` away from a line end, and `1-021` breaks it."""
    stores(tmp_path, "1-022", [("MainZone-P", lines_at(["Chukchee country."]))])
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["of the Chuk-",
                                                        "chee people."]))])
    doc, rep = gen.build("1-021", tmp_path)
    # The printed line break stays; the word is whole on the line it began.
    assert "Chuk-chee" not in doc and "<p>of the Chukchee\npeople.</p>" in doc
    assert (rep["hyphens_closed"], rep["hyphens_open"]) == (1, 0)
    assert "line-end hyphen" not in doc, "nothing decided needs a comment"


def test_a_hyphen_no_page_witnesses_is_kept_and_asked_about(tmp_path):
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["a nose-",
                                                        "plumage here."]))])
    doc, rep = gen.build("1-021", tmp_path)
    assert "nose-plumage" in doc
    assert (rep["hyphens_closed"], rep["hyphens_open"]) == (0, 1)
    assert "line-end hyphen, line 0: the corpus sets neither" in doc


def test_the_page_does_not_witness_its_own_break(tmp_path):
    """The only `Chukchee` in the corpus is on the page being set."""
    stores(tmp_path, "1-021", [("MainZone-P", lines_at(["of the Chuk-",
                                                        "chee people,",
                                                        "Chukchee all."]))])
    doc, rep = gen.build("1-021", tmp_path)
    assert "Chuk-chee" in doc and rep["hyphens_open"] == 1


def test_an_english_possessive_stays_outside_the_tier1_span(tmp_path):
    """`Kereˊtkun’s voice` is the Being and an English `’s`. The curly `’`
    is never Tier-1 (keying spec §3), so it is cut off; the straight `'` is the
    notation's pause mark and stays."""
    blocks = [("MainZone-P", lines_at([nfd("Kereˊtkun’s voice, and Kereˊtkun's own")]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert nfd("Kereˊtkun</foreign>’s voice") in doc
    assert nfd(">Kereˊtkun's</foreign> own") in doc


def ruled(root, table: str, *rows: str, by: str = "model:a", status: str = "",
          note: str = "") -> None:
    """One table of a fixture's rulings, whole: each row its key and answer cells. A model's
    row, `proposed`, has been read over by a coordinator. Held to what the database would
    take, which the fixture has none of (`conftest.RULED`). A dictionary row may leave out
    its `tags`, and leaves out its `same_as` and `remark` unless it gives every cell; a link
    may leave out its `seen`."""
    from conftest import RULED

    from harness import rulings, rulings_db
    from harness.layout import stem
    cols = rulings_db.columns(table)
    status = status or ("ratified" if by == "ed" else "proposed")
    tail = [by, {"ratified": "ed", "proposed": "model:c"}.get(status, status), note]
    def cells(row: str) -> list[str]:
        out = row.split("|")
        if table == "entity_link" and len(out) == 3:
            return [*out, ""]
        if table != "dictionary":
            return out
        if len(out) == 4:
            out.insert(2, "")
        return [*out[:3], "", *out[3:], ""] if len(out) == 5 else out
    got = [dict(zip(cols, [nfd(c.strip()) for c in [*cells(r), *tail]], strict=True))
           for r in rows]
    for r in got:
        rulings.check_row(table, table, r)
    if why := rulings.clash(table, got):
        raise rulings.Malformed(f"{table}: {why}")
    d = rulings_db.home(root)
    was = RULED.get(d)
    RULED[d] = rulings_db.Copy(b"", {**(was.rows if was else {}), (table, stem(root)): got}, [])


def test_the_compounds_are_the_named_books_wherever_the_command_is_run(tmp_path, monkeypatch):
    """The word list it asks once read the rulings of the folder it was run in."""
    from harness import detectors, rulings
    page(tmp_path, "1-021", [("MainZone-P", lines_at([nfd("the keˊlᴇ-husband")]))])
    asked = []
    real = detectors._base_lexicon
    monkeypatch.setattr(detectors, "_base_lexicon", lambda root: asked.append(root) or real(root))
    monkeypatch.setattr(detectors, "_ruled_english", lambda root: pytest.fail("asks the rulings"))
    assert len(rulings.compound_candidates(tmp_path, ["1-021"])) == 1 and asked == [tmp_path]


def test_a_compound_half_in_english_is_cut_to_its_native_form(tmp_path):
    """`keˊlᴇ-husband` is one printed token and half English; a row of
    `rulings/compound` names the English half. A `none` row records a
    compound read as wholly native (`lɪˊê-ran`, "house"), and takes it off the
    candidate list."""
    from harness import rulings
    blocks = [("MainZone-P", lines_at([nfd("the keˊlᴇ-husband in the lɪˊê-ran")]))]
    doc, _ = page(tmp_path, "1-021", blocks)
    assert nfd(">keˊlᴇ-husband</foreign>") in doc
    assert [r["form"] for r in rulings.compound_candidates(tmp_path, ["1-021"])] == [
        nfd("keˊlᴇ-husband"), nfd("lɪˊê-ran")]
    ruled(tmp_path, "compound", "keˊlᴇ-husband | husband", "lɪˊê-ran | none")
    doc, _ = page(tmp_path, "1-021", blocks)
    assert nfd(">keˊlᴇ</foreign>-husband") in doc
    assert nfd(">lɪˊê-ran</foreign>") in doc
    assert not rulings.compound_candidates(tmp_path, ["1-021"])


def test_a_word_ruled_to_be_in_no_native_language_is_no_half_english_compound(tmp_path):
    """`II-ой` (*Materials*, 1-133) is a Russian ordinal."""
    from harness import rulings
    page(tmp_path, "1-021", [("MainZone-P", lines_at([nfd("the keˊlᴇ-husband")]))])
    ruled(tmp_path, "language", "keˊlᴇ-husband | ru")
    assert not rulings.compound_candidates(tmp_path, ["1-021"])


def test_the_lexicons_corpus_walk_cuts_what_the_page_cuts(tmp_path):
    """`tier1_terms` and the lexicon's walk (`marks.stemmer`) share one cut,
    `marks.prose_cut`."""
    from harness.marks import stemmer
    ruled(tmp_path, "compound", "keˊlᴇ-husband | husband")
    cut = stemmer(tmp_path)
    assert cut(nfd("Kereˊtkun’s")) == nfd("Kereˊtkun")
    assert cut(nfd("Kereˊtkun's")) == nfd("Kereˊtkun's")
    assert cut(nfd("keˊlᴇ-husband")) == nfd("keˊlᴇ")
