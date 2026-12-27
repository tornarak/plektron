"""`rulings/line_swap.md`: two lines the print sets the wrong way round.

The page keeps the print's order, each line in a `<seg type="transposed">`; a
`<listTranspose>` gives the reading order at the row's rank; the reading view
sets the lines in that order with a lettered note giving the print's.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.layout import stem_for
from harness.lines import page_lines
from harness.tests.test_generate import lines_at, ruled, stores

TEXT = ["She married the bird", "a double fur shirt; he lies back.",
        "married. The chief of the birds wears", "and so the tale goes on."]
BLOCKS = [("MainZone-P", lines_at(TEXT))]


def _page(tmp_path: Path, blocks=BLOCKS) -> list[str]:
    stores(tmp_path, "1-021", blocks)
    alto = tmp_path / "gt" / "ocr" / f"{stem_for('1-021', tmp_path)}.xml"
    return [r["line_id"] for r in page_lines(alto, tmp_path, ref="1-021")]


def _rule(tmp_path: Path, *rows: tuple[str, str], by="ed", status="") -> None:
    ruled(tmp_path, "line_swap", *(f"{a} | {b} | " for a, b in rows), by=by, status=status)


def test_the_print_keeps_its_order_and_the_reading_order_stands_beside_it(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, (ids[1], ids[2]))
    doc, rep = gen.build("1-021", tmp_path)
    assert doc.index("a double fur shirt") < doc.index("married. The chief")
    assert doc.count('<seg type="transposed"') == 2
    assert '<listTranspose resp="#gt"><transpose>' in doc
    assert rep["transpositions"] == 1
    assert not rulings.dead(tmp_path, ["1-021"])["dead"]


def test_lines_that_are_not_consecutive_are_refused_and_dead(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, (ids[0], ids[2]))
    doc, _ = gen.build("1-021", tmp_path)
    assert "<listTranspose" not in doc
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert (d["kind"], d["cost"]) == ("line_swap", "error")
    assert "consecutive" in d["why"]


L1, L2, L3, L4 = (f"mz_1-021_l1_{n}" for n in (1, 2, 3, 4))


@pytest.mark.parametrize("rows,status,why", [
    ([(L1, L1)], "", "with itself"),
    ([(L1, L2)], "proposed", "a human's act"),
    ([(L1, L2)], "maybe", "review"),
    ([(L1, L2), (L2, L3)], "", "transposed twice"),
])
def test_a_malformed_row_raises(tmp_path, rows, status, why):
    _rule(tmp_path, *rows, status=status)
    with pytest.raises(rulings.Malformed, match=why):
        rulings.transpositions(tmp_path)


def _errors(tmp_path: Path, doc: str) -> list[str]:
    from harness.validate import validate
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    return [e for e in errs if "TRANSPOSE" in e or "listTranspose" in e
            or "transposition" in e]


def test_the_reading_orders_rank_re_derives_from_its_row(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, (ids[1], ids[2]))
    doc, _ = gen.build("1-021", tmp_path)
    assert not _errors(tmp_path, doc)
    _rule(tmp_path)                                        # the row is gone
    assert any("does not re-derive" in e for e in _errors(tmp_path, doc))


def test_the_reader_reads_the_lines_in_order_with_a_lettered_note(tmp_path):
    from harness.tei_html import render
    ids = _page(tmp_path)
    _rule(tmp_path, (ids[1], ids[2]))
    doc, _ = gen.build("1-021", tmp_path)
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc, encoding="utf-8")
    got = render(p, flags=False)
    html = got["html"]
    assert html.index("married. The chief") < html.index("a double fur shirt")
    (note,) = got["notes"]
    assert note["n"] == "a" and "the other way round" in note["html"]
