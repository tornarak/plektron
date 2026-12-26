"""`rulings/transpositions.md`: two lines the print sets the wrong way round.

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
from harness.tests.test_generate import lines_at, stores

TEXT = ["She married the bird", "a double fur shirt; he lies back.",
        "married. The chief of the birds wears", "and so the tale goes on."]
BLOCKS = [("MainZone-P", lines_at(TEXT))]
HEADER = "| ref | first | second | status | by | note |"


def _page(tmp_path: Path, blocks=BLOCKS) -> list[str]:
    stores(tmp_path, "1-021", blocks)
    alto = tmp_path / "gt" / "ocr" / f"{stem_for('1-021', tmp_path)}.xml"
    return [r["line_id"] for r in page_lines(alto, tmp_path, ref="1-021")]


def _rule(tmp_path: Path, *rows: str) -> None:
    d = tmp_path / rulings.DIR
    d.mkdir(parents=True, exist_ok=True)
    (d / rulings.TRANSPOSITIONS).write_text(HEADER + "\n|---|---|---|---|---|---|\n"
                                            + "\n".join(rows) + "\n", encoding="utf-8")


def _row(first: str, second: str, status="ratified", by="ed") -> str:
    return f"| 1-021 | {first} | {second} | {status} | {by} | |"


def test_the_print_keeps_its_order_and_the_reading_order_stands_beside_it(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, _row(ids[1], ids[2]))
    doc, rep = gen.build("1-021", tmp_path)
    assert doc.index("a double fur shirt") < doc.index("married. The chief")
    assert doc.count('<seg type="transposed"') == 2
    assert '<listTranspose resp="#gt"><transpose>' in doc
    assert rep["transpositions"] == 1
    assert not rulings.dead(tmp_path, ["1-021"])["dead"]


def test_lines_that_are_not_consecutive_are_refused_and_dead(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, _row(ids[0], ids[2]))
    doc, _ = gen.build("1-021", tmp_path)
    assert "<listTranspose" not in doc
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert (d["kind"], d["cost"]) == ("transposition", "error")
    assert "consecutive" in d["why"]


@pytest.mark.parametrize("row,why", [
    (_row("l1", "l1"), "with itself"),
    (_row("l1", "l2", status="proposed"), "a human's act"),
    ("| 1-021 | l1 | | ratified | ed | |", "required"),
    (_row("l1", "l2") + "\n" + _row("l2", "l3"), "transposed twice"),
])
def test_a_malformed_row_raises(tmp_path, row, why):
    _rule(tmp_path, row)
    with pytest.raises(rulings.Malformed, match=why):
        rulings.transpositions(tmp_path)


def test_set_transposition_writes_the_editors_ratified_row(tmp_path):
    got = rulings.set_transposition(tmp_path, "1-021", "l2", "l3", "a swap",
                                    commit=True)
    assert got["status"] == "ratified" and got["by"] == "ed"
    (t,) = rulings.transpositions(tmp_path).values()
    assert t.rank == "#gt"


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
    _rule(tmp_path, _row(ids[1], ids[2]))
    doc, _ = gen.build("1-021", tmp_path)
    assert not _errors(tmp_path, doc)
    _rule(tmp_path)                                        # the row is gone
    assert any("does not re-derive" in e for e in _errors(tmp_path, doc))


def test_the_reader_reads_the_lines_in_order_with_a_lettered_note(tmp_path):
    from harness.tei_html import render
    ids = _page(tmp_path)
    _rule(tmp_path, _row(ids[1], ids[2]))
    doc, _ = gen.build("1-021", tmp_path)
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc, encoding="utf-8")
    got = render(p, flags=False)
    html = got["html"]
    assert html.index("married. The chief") < html.index("a double fur shirt")
    (note,) = got["notes"]
    assert note["n"] == "a" and "the other way round" in note["html"]


def test_a_pair_that_overlaps_one_ruled_is_refused_before_anything_is_written(tmp_path):
    """The table is checked as it would be written, and a preview checks it too:
    a pair sharing a line with a ruled one leaves the file as it was."""
    rulings.set_transposition(tmp_path, "1-021", "l2", "l3", commit=True)
    path = tmp_path / rulings.DIR / rulings.TRANSPOSITIONS
    before = path.read_text(encoding="utf-8")
    for commit in (False, True):
        with pytest.raises(rulings.Malformed, match="transposed twice"):
            rulings.set_transposition(tmp_path, "1-021", "l3", "l4", commit=commit)
    assert path.read_text(encoding="utf-8") == before
    assert list(rulings.transpositions(tmp_path)) == [("1-021", "l2", "l3")]


def test_an_erratum_the_table_would_refuse_is_not_written(tmp_path):
    with pytest.raises(rulings.Malformed, match="the printed text"):
        rulings.set_erratum(tmp_path, "1-021", "l2", "teh", "teh", commit=True)
    assert not (tmp_path / rulings.DIR / rulings.ERRATA).exists()
