"""Block rulings: what a `MainZone-Other` band is, answered in `rulings/blocks.md`.

A ruling is keyed by the band's first and last line `@ID`, carries the `seen`
hash of what it was ruled on, and names who proposed it. The generator writes
the ruled shape at the ruling's rank — `#llm` proposed, `#gt` ratified — and
`validate` re-derives a `#gt` block from the store. A re-cut band finds no
ruling and asks again; a band whose text moved still applies and is listed.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.tests.test_generate import LINE_H, lines_at, stores

QUOTE = "“There lived a man with two wives.”"
BLOCKS = [("MainZone-P", lines_at(["The tale runs thus."])),
          ("MainZone-Other", lines_at([QUOTE, "So it was told."], 200 + LINE_H))]
HEADER = "| ref | first | last | kind | status | by | seen | note |"


def _asked(tmp_path: Path) -> dict:
    stores(tmp_path, "1-021", BLOCKS)
    (got,) = rulings.block_pending(tmp_path, ["1-021"])
    return got


def _rule(tmp_path: Path, *rows: str) -> None:
    d = tmp_path / rulings.DIR
    d.mkdir(parents=True, exist_ok=True)
    (d / rulings.BLOCKS).write_text(HEADER + "\n|---|---|---|---|---|---|---|---|\n"
                                    + "\n".join(rows) + "\n", encoding="utf-8")


def _row(a: dict, kind: str = "quote", status: str = "proposed",
         by: str = "model:block-reader", seen: str | None = None) -> str:
    return (f"| {a['ref']} | {a['first']} | {a['last']} | {kind} | {status} | {by} "
            f"| {seen or a['seen']} | |")


def test_an_unruled_band_is_on_the_worklist_with_its_anchor(tmp_path):
    a = _asked(tmp_path)
    assert a["lines"] == 2 and a["first"] != a["last"]
    assert QUOTE in a["text"] and len(a["seen"]) == 10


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
    _rule(tmp_path, _row(a, kind, status))
    doc, rep = gen.build("1-021", tmp_path)
    assert shape in doc and "unresolved zone" not in doc
    assert rep["blocks_ruled"] == 1 and rep["unresolved"] == 0
    assert rulings.block_pending(tmp_path, ["1-021"]) == []


def test_a_recut_band_finds_no_ruling_and_asks_again(tmp_path):
    a = _asked(tmp_path)
    _rule(tmp_path, _row(a | {"last": a["first"]}))
    doc, _ = gen.build("1-021", tmp_path)
    assert "unresolved zone" in doc
    r = rulings.dead(tmp_path, ["1-021"])
    assert [(d["kind"], d["cost"]) for d in r["dead"]] == [("block", "report")]
    assert r["ok"]


def test_a_band_whose_text_moved_still_applies_and_is_listed(tmp_path):
    """Moved is the juncture to look again, not a verdict: a typo fixed inside a
    quotation leaves it a quotation."""
    a = _asked(tmp_path)
    _rule(tmp_path, _row(a, seen="0000000000"))
    doc, _ = gen.build("1-021", tmp_path)
    assert '<quote resp="#llm">' in doc
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["dead"] == []
    assert [m["seen"] for m in r["moved"]] == [f"0000000000 -> {a['seen']}"]


@pytest.mark.parametrize("row,why", [
    ("| 1-021 | a | b | verse | proposed | model:x | 0123456789 | |", "kind"),
    ("| 1-021 | a | b | quote | maybe | model:x | 0123456789 | |", "status"),
    ("| 1-021 | a | b | quote | proposed | claude | 0123456789 | |", "by"),
    ("| 1-021 | a | b | quote | proposed | ed | 0123456789 | |", "human's act"),
    ("| 21 | a | b | quote | proposed | model:x | 0123456789 | |", "not a page ref"),
    ("| 1-021 | a | b | quote | proposed | model:x | | |", "required"),
])
def test_a_malformed_block_row_raises(tmp_path, row, why):
    _rule(tmp_path, row)
    with pytest.raises(rulings.Malformed, match=why):
        rulings.blocks(tmp_path)


def test_a_band_ruled_twice_raises(tmp_path):
    row = "| 1-021 | a | b | quote | proposed | model:x | 0123456789 | |"
    _rule(tmp_path, row, row.replace("quote", "p"))
    with pytest.raises(rulings.Malformed, match="twice"):
        rulings.blocks(tmp_path)


@pytest.mark.parametrize("held", ["as-printed", "in-place"])
def test_an_attribution_already_in_its_place_does_not_travel(held):
    """The *Materials*' rule-held attribution travels to where its text ends; a
    ruled one (`Told by …`, printed right after its incantation) does not, nor
    one the rule found at its text's end already."""
    from harness.web.edition import _place_attributions
    html = (f'<div class="attribution {held}">Told by A.</div><p>(a) Text.</p>'
            '<div class="attribution">Recorded from B.</div><p>More.</p>')
    assert _place_attributions(html) == (
        f'<div class="attribution {held}">Told by A.</div><p>(a) Text.</p>'
        '<p>More.</p><div class="attribution">Recorded from B.</div>')


def test_a_heading_links_nothing_but_still_counts_its_mention(tmp_path):
    """The editor's ruling: no entity or lexicon link inside a heading. The TEI
    keeps the `<rs>` and the render still lists the ref; only the anchor goes."""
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
    _rule(tmp_path, _row(a, status="ratified"))
    doc, _ = gen.build("1-021", tmp_path)
    assert not _block_errors(tmp_path, doc)
    _rule(tmp_path, _row(a, status="proposed"))
    assert _block_errors(tmp_path, doc)


def test_a_ratified_quote_does_not_back_an_adopted_paraphrase(tmp_path):
    """The kinds are counted apart: a verbatim quote the store ratified is no
    licence for a `#gt` indirect one on the same page."""
    a = _asked(tmp_path)
    _rule(tmp_path, _row(a, "quote", "ratified"))
    doc, _ = gen.build("1-021", tmp_path)
    assert not _block_errors(tmp_path, doc)
    forged = doc.replace('<quote resp="#gt">', '<quote type="indirect" resp="#gt">')
    assert _block_errors(tmp_path, forged)


def test_a_proposed_block_needs_no_store_and_a_rule_rank_is_refused(tmp_path):
    a = _asked(tmp_path)
    _rule(tmp_path, _row(a))
    doc, _ = gen.build("1-021", tmp_path)
    assert not _block_errors(tmp_path, doc)
    assert _block_errors(tmp_path, doc.replace('resp="#llm">', 'resp="#mz">'))


# --- an element across a page: the same kind on both pages, the seam continues --

OPENS_ON_OTHER = [("MainZone-Other", lines_at(["went home at last.”"])),
                  ("MainZone-P", lines_at(["Then follows a raid."], 200 + LINE_H))]


def _opening(tmp_path: Path) -> dict:
    stores(tmp_path, "1-020", [("MainZone-P", lines_at(["The tale runs thus."]))])
    stores(tmp_path, "1-021", OPENS_ON_OTHER)
    (got,) = rulings.block_pending(tmp_path, ["1-021"])
    return got


@pytest.mark.parametrize("kind", ["quote", "paraphrase", "p", "attribution"])
def test_a_page_opening_on_a_ruled_flow_band_has_no_label_witness(tmp_path, kind):
    """`3-055`: the label of the paragraph *below* the band says nothing about the
    gap, and read there it settled a quotation's continuation as `fresh` with
    nothing asking. Ruled as flow, the band may be a continuation, so the gap
    waits for `rulings/seams.md` (the editor, 2026-12-24)."""
    a = _opening(tmp_path)
    assert gen.seam_verdict("1-021", tmp_path) == ("fresh", "label")
    _rule(tmp_path, _row(a, kind))
    assert gen.seam_verdict("1-021", tmp_path) == ("", "unsettled")


def test_a_page_opening_on_a_heading_still_opens_fresh(tmp_path):
    a = _opening(tmp_path)
    _rule(tmp_path, _row(a, "heading"))
    assert gen.seam_verdict("1-021", tmp_path) == ("fresh", "label")
