"""Block rulings: what a `MainZone-Other` band is, answered in `rulings/band`.

A ruling is keyed by the band's first and last line `@ID`, carries the `seen`
hash of what it was ruled on, and names who proposed it. The generator writes
the ruled shape at the ruling's rank — `#llm` proposed, `#gt` ratified — and
`validate` re-derives a `#gt` block from the store. A re-cut band finds no
ruling and asks again; a band whose text moved still applies and is listed.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.tests.test_generate import LINE_H, lines_at, ruled, stores

QUOTE = "“There lived a man with two wives.”"
BLOCKS = [("MainZone-P", lines_at(["The tale runs thus."])),
          ("MainZone-Other", lines_at([QUOTE, "So it was told."], 200 + LINE_H))]


def _asked(tmp_path: Path) -> dict:
    stores(tmp_path, "1-021", BLOCKS)
    (got,), _ = rulings.bands_pending(tmp_path, ["1-021"])
    return got


def _rule(tmp_path: Path, a: dict, kind: str = "quote", status: str = "",
          by: str = "model:block-reader", seen: str | None = None) -> None:
    ruled(tmp_path, "band", f"{a['first']} | {a['last']} | {kind} | "
          f"{a['seen'] if seen is None else seen}", by=by, status=status)


def test_an_unruled_band_is_on_the_worklist_with_its_anchor(tmp_path):
    a = _asked(tmp_path)
    assert a["lines"] == 2 and a["first"] != a["last"]
    assert QUOTE in a["text"] and len(a["seen"]) == 10


@pytest.mark.parametrize("step, small", [(33, "yes"), (LINE_H, "no")])
def test_a_band_in_small_type_is_told_by_how_close_its_lines_stand(tmp_path, step, small):
    """The type an extract is set in, which otherwise only the scan shows."""
    top = 200 + 12 * LINE_H
    band = [(QUOTE, top), ("So it was told.", top + step), ("Long ago.", top + 2 * step)]
    stores(tmp_path, "1-021", [
        ("MainZone-P", lines_at([f"The tale runs thus {n}." for n in range(12)])),
        ("MainZone-Other", band)])
    alto = tmp_path / "gt/ocr/chukchi-1-021.xml"
    alto.write_text(re.sub(r'VPOS="(\d+)"(?=[^>]*>\s*<String)', lambda m: (
        f'{m[0]} BASELINE="100 {int(m[1]) + 30} 900 {int(m[1]) + 30}"'),
        alto.read_text(encoding="utf-8")), encoding="utf-8")
    (got,), notes = rulings.bands_pending(tmp_path, ["1-021"])
    assert got["small"] == small and notes == []


def test_a_band_of_one_line_has_no_step_to_measure(tmp_path):
    stores(tmp_path, "1-021", [("MainZone-Other", lines_at([QUOTE]))])
    (got,), _ = rulings.bands_pending(tmp_path, ["1-021"])
    assert got["small"] == ""


def test_a_note_with_no_marker_is_listed_until_it_is_ruled(tmp_path):
    stores(tmp_path, "1-021", [
        ("MainZone-P", lines_at(["Body text.¹"])),
        ("MarginTextZone-Notes", lines_at(["ran on from before.", "¹ A real one."], 245))])
    _, notes = rulings.bands_pending(tmp_path, ["1-021"])
    assert notes == [{"ref": "1-021", "line": "mz_1-021_l2_1", "text": "ran on from before."}]
    ruled(tmp_path, "note_runover", "mz_1-021_l2_1 | ")
    assert rulings.bands_pending(tmp_path, ["1-021"])[1] == []


@pytest.mark.parametrize("kind,status,shape", [
    ("quote", "proposed", '<quote resp="#llm">'),
    ("quote", "ratified", '<quote resp="#gt">'),
    ("paraphrase", "proposed", '<quote type="indirect" resp="#llm">'),
    ("p", "proposed", '<p resp="#llm">'),
    ("heading", "ratified", '<label type="heading" resp="#gt">'),
    ("title", "proposed", '<label type="title" resp="#llm">'),
    ("attribution", "proposed", '<p rend="attribution" resp="#llm">'),
])
def test_a_ruled_band_takes_its_shape_at_its_rank(tmp_path, kind, status, shape):
    a = _asked(tmp_path)
    _rule(tmp_path, a, kind, status)
    doc, rep = gen.build("1-021", tmp_path)
    assert shape in doc and "unresolved zone" not in doc
    assert rep["blocks_ruled"] == 1 and rep["unresolved"] == 0
    assert rulings.bands_pending(tmp_path, ["1-021"])[0] == []


def test_a_recut_band_finds_no_ruling_and_asks_again(tmp_path):
    a = _asked(tmp_path)
    _rule(tmp_path, a | {"last": a["first"]})
    doc, _ = gen.build("1-021", tmp_path)
    assert "unresolved zone" in doc
    r = rulings.dead(tmp_path, ["1-021"])
    assert [(d["kind"], d["cost"]) for d in r["dead"]] == [("band", "report")]
    assert r["ok"]


def test_a_band_whose_text_moved_still_applies_and_is_listed(tmp_path):
    """A typo fixed inside a quotation leaves it a quotation."""
    a = _asked(tmp_path)
    _rule(tmp_path, a, seen="0000000000")
    doc, _ = gen.build("1-021", tmp_path)
    assert '<quote resp="#llm">' in doc
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["dead"] == []
    assert [m["seen"] for m in r["moved"]] == [f"0000000000 -> {a['seen']}"]


BAND = {"first": "mz_1-021_l1", "last": "mz_1-021_l2", "seen": "0123456789"}


@pytest.mark.parametrize("cells,why", [
    ({"kind": "verse"}, "kind"),
    ({"status": "maybe"}, "review"),
    ({"by": "claude"}, "by"),
    ({"by": "ed", "status": "proposed"}, "human's act"),
    ({"a": BAND | {"first": "l1"}}, "its page"),
    ({"seen": ""}, "required"),
])
def test_a_malformed_band_row_raises(tmp_path, cells, why):
    with pytest.raises(rulings.Malformed, match=why):
        _rule(tmp_path, **{"a": BAND, **cells})


@pytest.mark.parametrize("held", ["as-printed", "in-place"])
def test_an_attribution_already_in_its_place_does_not_travel(held):
    """The *Materials*' rule-held attribution travels to where its text ends. A ruled
    one (`Told by …`) is printed in its place already."""
    from harness.web.edition import _place_attributions
    html = (f'<div class="attribution {held}">Told by A.</div><p>(a) Text.</p>'
            '<div class="attribution">Recorded from B.</div><p>More.</p>')
    assert _place_attributions(html) == (
        f'<div class="attribution {held}">Told by A.</div><p>(a) Text.</p>'
        '<p>More.</p><div class="attribution">Recorded from B.</div>')


def test_a_heading_links_nothing_but_still_counts_its_mention(tmp_path):
    """The editor's ruling. The TEI keeps the `<rs>`; only the anchor goes."""
    from harness.tei_html import render
    p = tmp_path / "chukchi-1-021.xml"
    p.write_text(
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
        '<pb n="1"/><p><label type="title" resp="#llm">THE '
        '<rs ref="people:chukchi" resp="#mz">CHUKCHEE</rs>.</label></p>'
        '<p>The <rs ref="people:chukchi" resp="#mz">Chukchee</rs> live.</p>'
        "</body></text></TEI>", encoding="utf-8")
    r = render(p, flags=False)
    head, prose = r["html"].split("</h2>")
    assert 'class="book-title"' in head and "<a " not in head
    assert '<a class="rs ent' in prose
    assert r["refs"] == ["people:chukchi"]


@pytest.mark.parametrize("rend,html", [
    (None, "<i>Gulo gulo</i>"),
    ("italic", "<i>Gulo gulo</i>"),
    ("bold", "<b>Gulo gulo</b>"),
    ("smallcaps", '<span class="sc">Gulo gulo</span>'),
    ("sp", '<span class="spaced">Gulo gulo</span>'),
    ("italic smallcaps", '<i><span class="sc">Gulo gulo</span></i>'),
])
def test_a_face_is_not_emphasis(tmp_path, rend, html):
    """`<hi>` names the print's face; `<em>` is HTML's stress, kept for `<emph>`."""
    from harness.tei_html import render
    p = tmp_path / "chukchi-1-021.xml"
    attr = f' rend="{rend}"' if rend else ""
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
                 f'<pb n="1"/><p>The <hi{attr}>Gulo gulo</hi> lives.</p>'
                 "</body></text></TEI>", encoding="utf-8")
    assert html in render(p, flags=False)["html"]


# --- validate re-derives a #gt block ------------------------------------------

def _block_errors(tmp_path: Path, doc: str) -> list[str]:
    from harness.validate import validate
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    return [e for e in errs if "block" in e or "no rule decides" in e]


def test_a_gt_block_the_store_ratifies_passes_and_fails_once_withdrawn(tmp_path):
    a = _asked(tmp_path)
    _rule(tmp_path, a, status="ratified")
    doc, _ = gen.build("1-021", tmp_path)
    assert not _block_errors(tmp_path, doc)
    _rule(tmp_path, a, status="proposed")
    assert _block_errors(tmp_path, doc)


def test_a_ratified_quote_does_not_back_an_adopted_paraphrase(tmp_path):
    a = _asked(tmp_path)
    _rule(tmp_path, a, "quote", "ratified")
    doc, _ = gen.build("1-021", tmp_path)
    assert not _block_errors(tmp_path, doc)
    forged = doc.replace('<quote resp="#gt">', '<quote type="indirect" resp="#gt">')
    assert _block_errors(tmp_path, forged)


def test_a_proposed_block_needs_no_store_and_a_rule_rank_is_refused(tmp_path):
    a = _asked(tmp_path)
    _rule(tmp_path, a)
    doc, _ = gen.build("1-021", tmp_path)
    assert not _block_errors(tmp_path, doc)
    assert _block_errors(tmp_path, doc.replace('resp="#llm">', 'resp="#mz">'))


# --- an element across a page: the same kind on both pages, the seam continues --

OPENS_ON_OTHER = [("MainZone-Other", lines_at(["went home at last.”"])),
                  ("MainZone-P", lines_at(["Then follows a raid."], 200 + LINE_H))]


def _opening(tmp_path: Path) -> dict:
    stores(tmp_path, "1-020", [("MainZone-P", lines_at(["The tale runs thus."]))])
    stores(tmp_path, "1-021", OPENS_ON_OTHER)
    (got,), _ = rulings.bands_pending(tmp_path, ["1-021"])
    return got


@pytest.mark.parametrize("kind", ["quote", "paraphrase", "p", "attribution"])
def test_a_page_opening_on_a_ruled_flow_band_has_no_label_witness(tmp_path, kind):
    """The label of the paragraph below the band says nothing about the gap. Ruled as
    flow, the band may be a continuation, so the gap waits for `rulings/page_join`.
    `3-055` is such a page."""
    a = _opening(tmp_path)
    assert gen.seam_verdict("1-021", tmp_path) == ("fresh", "label")
    _rule(tmp_path, a, kind)
    assert gen.seam_verdict("1-021", tmp_path) == ("", "unsettled")


def test_a_page_opening_on_a_heading_still_opens_fresh(tmp_path):
    a = _opening(tmp_path)
    _rule(tmp_path, a, "heading")
    assert gen.seam_verdict("1-021", tmp_path) == ("fresh", "label")
