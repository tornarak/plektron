"""Errata: the source's own misprints, corrected in `rulings/misprint.md`.

A row is keyed by the page, the line's ALTO `@ID` and the printed string, which must
stand once on that line. The page keeps the print in `<sic>` and the correction beside
it in `<corr>` at the row's rank, which `validate` re-derives.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import generate as gen
from harness import rulings
from harness.layout import stem_for
from harness.lines import page_lines
from harness.patch import plain, splice
from harness.tests.test_generate import lines_at, ruled, stores

TEXT = ["The herdsmen carry teh lamp with them,", "and teh fire is kept alive."]
BLOCKS = [("MainZone-P", lines_at(TEXT))]


def _page(tmp_path: Path, blocks=BLOCKS) -> list[str]:
    """The page's line ids, in reading order."""
    stores(tmp_path, "1-021", blocks)
    alto = tmp_path / "gt" / "ocr" / f"{stem_for('1-021', tmp_path)}.xml"
    return [r["line_id"] for r in page_lines(alto, tmp_path, ref="1-021")]


def _rule(tmp_path: Path, line: str, printed="teh lamp", corrected="the lamp", status="",
          by="model:x") -> None:
    ruled(tmp_path, "misprint", f"{line} | {printed} | {corrected}", by=by, status=status)


def test_a_misprint_keeps_its_print_beside_the_correction(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, ids[0])
    doc, rep = gen.build("1-021", tmp_path)
    assert ('<choice><sic>teh lamp</sic><corr resp="#llm">the lamp</corr></choice>'
            in doc)
    assert "and teh fire" in doc            # not ruled
    assert rep["errata"] == 1
    assert not rulings.dead(tmp_path, ["1-021"])["dead"]


def test_a_ratified_correction_is_gt(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, ids[0], status="ratified", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert '<corr resp="#gt">the lamp</corr>' in doc


def test_a_string_twice_on_its_line_is_refused_and_dead(tmp_path):
    ids = _page(tmp_path, [("MainZone-P", lines_at(["teh one and teh other."]))])
    _rule(tmp_path, ids[0], printed="teh", corrected="the")
    doc, _ = gen.build("1-021", tmp_path)
    assert "<choice>" not in doc
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert (d["kind"], d["cost"]) == ("misprint", "error") and "2 times" in d["why"]


def test_a_row_whose_line_no_longer_prints_it_is_an_error(tmp_path):
    """The misprint would read as printed, and nothing would ask about it again."""
    ids = _page(tmp_path)
    _rule(tmp_path, ids[1])           # line 2 prints `teh fire`, not `teh lamp`
    r = rulings.dead(tmp_path, ["1-021"])
    assert [d["kind"] for d in r["dead"]] == ["misprint"] and not r["ok"]


@pytest.mark.parametrize("cells,why", [
    ({"corrected": "teh lamp"}, "the correction is the printed text"),
    ({"by": "ed", "status": "proposed"}, "a human's act"),
    ({"status": "maybe"}, "review"),
    ({"corrected": ""}, "required"),
])
def test_a_malformed_row_raises(tmp_path, cells, why):
    _rule(tmp_path, "mz_1-021_l1_1", **cells)
    with pytest.raises(rulings.Malformed, match=why):
        rulings.errata(tmp_path)


# --- a patch is written against the print --------------------------------------

def test_a_patch_splices_around_a_correction():
    """The guard counts the print, so a patch need not know an erratum exists."""
    inner = ('A <choice><sic>teh lamp</sic><corr resp="#llm">the lamp</corr></choice>'
             ' B')
    assert plain(inner) == "A teh lamp B"
    from lxml import etree
    top = etree.fromstring(f'<patch xmlns="{rulings.TEI_NS}"><list><item>A teh lamp'
                           "</item><item>B</item></list></patch>")
    out = splice(rulings.Patch("proposed", "model:x", "s", "", tuple(top), "patches/p"),
                 inner)
    assert "<item>A <choice><sic>teh lamp</sic>" in out and "<item>B</item>" in out


# --- validate ---------------------------------------------------------------------

def _errors(tmp_path: Path, doc: str) -> list[str]:
    from harness.validate import validate
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    return [e for e in errs if "corr" in e or "ERRATA" in e]


def test_a_corrections_rank_re_derives_from_its_row(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, ids[0])
    doc, _ = gen.build("1-021", tmp_path)
    assert not _errors(tmp_path, doc)
    forged = doc.replace('<corr resp="#llm">', '<corr resp="#gt">')
    assert any("does not re-derive" in e for e in _errors(tmp_path, forged))
    loose = doc.replace("<sic>teh lamp</sic>", "")
    assert any("one <sic> and one <corr>" in e for e in _errors(tmp_path, loose))


# --- the reading view -----------------------------------------------------------------

def test_the_reader_sees_the_correction_and_a_lettered_note(tmp_path):
    from harness.tei_html import render
    ids = _page(tmp_path)
    _rule(tmp_path, ids[0])
    doc, _ = gen.build("1-021", tmp_path)
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc, encoding="utf-8")
    got = render(p, flags=False)
    assert "the lamp</span><sup class=\"erratum-ref\">" in got["html"]
    assert "teh lamp" not in got["html"]
    (note,) = got["notes"]
    assert note["n"] == "a" and 'Printed: <span class="sic">teh lamp</span>' in note["html"]


def test_an_erratum_touching_a_tier1_form_is_refused(tmp_path):
    """The corpus header: a Tier-1 form is never corrected, normalized or emended."""
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the word Uweˊlen is old."]))])
    _rule(tmp_path, ids[0], printed="Uweˊlen is", corrected="Uweˊlin is")
    doc, rep = gen.build("1-021", tmp_path)
    assert "<foreign" in doc, "the fixture must carry a Tier-1 form"
    assert "<choice>" not in doc and rep["errata"] == 0
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert (d["kind"], d["cost"]) == ("misprint", "error")
    assert "never emended" in d["why"]


def test_a_word_broken_across_a_line_is_ruled_on_the_line_it_starts_on(tmp_path):
    """The generator sets such a word whole on its first line («спу-» / «скающемся»,
    1-031), and the verb reads the lines as the edition sets them."""
    import json

    from click.testing import CliRunner

    from harness.cli import build_parser
    ids = _page(tmp_path, [("MainZone-P", lines_at(["The herdsmen car-",
                                                     "rying teh lamp with them."]))])
    r = CliRunner().invoke(build_parser(), ["tei", "erratum", "1-021", "--printed",
                                            "rying", "--root", str(tmp_path), "--json"])
    assert r.exit_code == 0, r.output
    assert [row["line"] for row in json.loads(r.output)] == [ids[0]]
    r = CliRunner().invoke(build_parser(), ["tei", "erratum", "1-021", "--printed",
                                            "rying", "--line", ids[1], "--corrected",
                                            "x", "--root", str(tmp_path)])
    assert r.exit_code == 2
