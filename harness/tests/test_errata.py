"""Errata: the source's own misprints, corrected in `rulings/misprint`.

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
    with pytest.raises(rulings.Malformed, match=why):
        _rule(tmp_path, "mz_1-021_l1_1", **cells)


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
    return [e for e in errs if "corr" in e or "ERRATA" in e or "<ref" in e]


def test_a_corrections_rank_re_derives_from_its_row(tmp_path):
    ids = _page(tmp_path)
    _rule(tmp_path, ids[0])
    doc, _ = gen.build("1-021", tmp_path)
    assert not _errors(tmp_path, doc)
    forged = doc.replace('<corr resp="#llm">', '<corr resp="#gt">')
    assert any("does not re-derive" in e for e in _errors(tmp_path, forged))
    loose = doc.replace("<sic>teh lamp</sic>", "")
    assert any("one <sic> and one <corr>" in e for e in _errors(tmp_path, loose))


# --- a reference the print has wrong, and one that means something else ----------------

CITES = [("MainZone-P", lines_at(["The dwelling is drawn (Plate V, Fig. 2),",
                                  "and compare Fig. 525, in another book."]))]


def _refs(doc: str) -> list[tuple]:
    from lxml import etree
    return [(r.getparent().tag.split("}")[1], r.get("n"), r.get("cRef"))
            for r in etree.fromstring(doc.encode()).iter("{*}ref")]


def test_a_corrected_reference_is_marked_in_the_correction_too(tmp_path):
    from harness.tei_html import render
    ids = _page(tmp_path, CITES)
    _rule(tmp_path, ids[0], printed="Fig. 2", corrected="Fig. 1")
    doc, _ = gen.build("1-021", tmp_path)
    assert _refs(doc) == [("p", "V", None), ("sic", "2", "Plate V"),
                          ("corr", "1", "Plate V"), ("p", "525", None)]
    assert not _errors(tmp_path, doc)
    # One that is not what the corrected text says no longer derives.
    forged = doc.replace('n="1" cRef', 'n="7" cRef')
    assert any("disagrees with the rule" in e for e in _errors(tmp_path, forged))
    # The reader follows the correction, and the printed reading is no link.
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc, encoding="utf-8")
    got = render(p, flags=False)
    assert [h["number"] for h in got["figrefs"]] == ["V", "1", "525"]


def test_a_reference_ruled_another_works_is_not_marked(tmp_path):
    _page(tmp_path, CITES)
    ruled(tmp_path, "reference_here", "1-021 | Fig. 525 | none", note="another book's")
    doc, _ = gen.build("1-021", tmp_path)
    assert [n for _, n, _ in _refs(doc)] == ["V", "2"]
    assert not _errors(tmp_path, doc)
    assert not rulings.dead(tmp_path, ["1-021"])["dead"]


def test_a_ruling_on_a_reference_the_page_has_not_is_dead(tmp_path):
    _page(tmp_path, CITES)
    ruled(tmp_path, "reference_here", "1-021 | Fig. 9 | none", note="x")
    got = rulings.dead(tmp_path, ["1-021"])
    assert [r["key"] for r in got["dead"]] == ["1-021 Fig. 9"] and not got["ok"]


def test_what_a_reference_means_is_a_note_or_none(tmp_path):
    with pytest.raises(rulings.Malformed, match="note-PP-NNN-N"):
        ruled(tmp_path, "reference_here", "1-021 | Fig. 9 | fig-1-100", note="x")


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


def test_the_editor_may_correct_a_native_word_whole(tmp_path):
    """`Пэрру́нэр` for `Пэрру́пэр`, the compositor's `н` for `п` (*Materials*, 1-273). The
    print stays with its own marking, and the correction is a native word too, with no claim
    that the page's glyphs back it."""
    from harness.text import Book
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the bird Perruˊner is", "a Perruˊper."]))])
    _rule(tmp_path, ids[0], printed="Perruˊner", corrected="Perruˊper", by="ed")
    ruled(tmp_path, "language", "Perruˊper | ckt", "Perruˊner | ckt")
    doc, rep = gen.build("1-021", tmp_path)
    assert ('<choice><sic><foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Perruˊner</seg>'
            '</foreign></sic><corr resp="#gt"><foreign xml:lang="ckt" resp="#llm">Perruˊper'
            '</foreign></corr></choice>') in doc
    assert rep["errata"] == 1
    words = [w["text"] for _, ws in Book(tmp_path).by_line("1-021") for w in ws]
    assert words == ["the", "bird", "Perruˊper", "is", "a", "Perruˊper."]
    assert not [d for d in rulings.dead(tmp_path, ["1-021"])["dead"] if d["kind"] == "misprint"]
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    from harness.validate import validate
    ctx = {"page_ref": "1-021", "root": str(tmp_path)}
    assert not [e for e in validate(page, ctx).errors
                if "ERRATA" in e or "PROVENANCE" in e or "Perru" in e]
    page.write_text(doc.replace('<corr resp="#gt">', '<corr resp="#llm">'), encoding="utf-8")
    assert any("only the editor may" in e for e in validate(page, ctx).errors)


@pytest.mark.parametrize("by, printed, corrected", [
    ("model:x", "Uweˊlen", "Uweˊlin"),              # a model's, at whatever rank
    ("ed", "Uweˊlen is", "Uweˊlin is"),             # a word and what stands beside it
    ("ed", "weˊlen", "weˊlin"),                     # a piece of one
    ("ed", "Uweˊlen", "Uwe len"),                   # one word made two
])
def test_any_other_erratum_on_a_native_word_is_refused(tmp_path, by, printed, corrected):
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the word Uweˊlen is old."]))])
    _rule(tmp_path, ids[0], printed=printed, corrected=corrected, by=by)
    doc, rep = gen.build("1-021", tmp_path)
    assert "<choice>" not in doc and rep["errata"] == 0
    from harness.text import Book
    assert len(Book(tmp_path).page("1-021")["refused"]) == 1


def test_an_erratum_touching_a_tier1_form_is_refused(tmp_path):
    """A model's row, over a native word and the English beside it."""
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the word Uweˊlen is old."]))])
    _rule(tmp_path, ids[0], printed="Uweˊlen is", corrected="Uweˊlin is")
    doc, rep = gen.build("1-021", tmp_path)
    assert "<foreign" in doc, "the fixture must carry a Tier-1 form"
    assert "<choice>" not in doc and rep["errata"] == 0
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert (d["kind"], d["cost"]) == ("misprint", "error")
    assert "only the editor may correct" in d["why"]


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
