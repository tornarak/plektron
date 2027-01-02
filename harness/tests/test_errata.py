"""Errata: the source's own misprints, corrected in `rulings/misprint`.

A row is keyed by the page, the line's ALTO `@ID` and the printed string, which must
stand once on that line. The page keeps the print in `<sic>` and the correction beside
it in `<corr>` at the row's rank, which `validate` re-derives.
"""
from __future__ import annotations

import json
import unicodedata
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


def test_a_name_put_right_takes_its_link_in_the_correction(tmp_path):
    """The print's `Kuvár` is no spelling of an entry, `Kuvaˊr` is (1-099)."""
    from harness.tests.test_entities import entry
    from harness.validate import validate
    entry(tmp_path, "person:kuvar", aliases=[("Kuvaˊr", True)])
    entry(tmp_path, "place:tkachen", aliases=[("Čeˊčin", True)])
    entry(tmp_path, "person:gilder", aliases=[("Gilder", "once")])
    ids = _page(tmp_path, [("MainZone-P", lines_at(
        ["Thus Kuvar of the Point,", "and Hilder", "of Ceˊčin.", "Then Hilder"]))])
    ruled(tmp_path, "misprint", f"{ids[0]} | Kuvar | Kuvaˊr", f"{ids[1]} | Hilder | Gilder",
          f"{ids[2]} | Ceˊčin | Čeˊčin", f"{ids[3]} | Hilder | Gilder", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert ('<sic>Kuvar</sic><corr resp="#gt"><rs ref="person:kuvar" resp="#mz">Kuvaˊr'
            '</rs></corr>') in doc
    # Round a native word, as in the prose.
    assert ('<corr resp="#gt"><name type="toponym" ref="place:tkachen" resp="#mz"><foreign'
            in doc)
    # One linked once a page is linked at the first.
    assert doc.count('ref="person:gilder"') == 1
    assert doc.index('ref="person:gilder"') < doc.index('<corr resp="#gt">Gilder</corr>')
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    assert not [e for e in validate(page, {"page_ref": "1-021", "root": str(tmp_path)}).errors
                if "ref=" in e or "PROVENANCE" in e]


def test_a_ruling_on_the_line_outranks_the_rule_in_a_correction_too(tmp_path):
    """Opuka, who told a tale, was linked to the river (*The Koryak*, 1-328)."""
    from harness.tests.test_entities import entry
    entry(tmp_path, "river:opuka", aliases=[("Opuka", True)])
    entry(tmp_path, "place:opuka")
    ids = _page(tmp_path, [("MainZone-P", lines_at(
        ["Told by Opuka an old man,", "in Opuka an old village,", "on Opuka an old river."]))])
    ruled(tmp_path, "misprint", *(f"{i} | Opuka an | Opuka, an" for i in ids), by="ed")
    ruled(tmp_path, "entity_link", f"{ids[0]} | Opuka | none", f"{ids[1]} | Opuka | place:opuka",
          by="model:x")
    doc, _ = gen.build("1-021", tmp_path)
    told, village, river = doc.split('<corr resp="#gt">')[1:]
    assert told.startswith("Opuka, an</corr>")
    assert 'ref="place:opuka" resp="#llm">Opuka</name>, an</corr>' in village
    assert 'ref="river:opuka" resp="#mz">Opuka</name>, an</corr>' in river
    assert rulings.dead(tmp_path, ["1-021"])["summary"]["entity_link"] == "2/2 live"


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
    ruled(tmp_path, "language", "Perruˊper | ckt")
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


def test_a_native_word_is_corrected_under_the_ending_the_sentence_gives_it(tmp_path):
    """`Ӈа́рђынен’а` for `На́рђынен’а` (*Materials*, 1-384): the Russian ending is no part of
    the word, and stands as printed."""
    from harness.text import Book
    ids = _page(tmp_path, [("MainZone-P", lines_at(["near Perruˊner’s nest is"]))])
    _rule(tmp_path, ids[0], printed="Perruˊner’s", corrected="Perruˊper’s", by="ed")
    ruled(tmp_path, "language", "Perruˊper | ckt")
    doc, rep = gen.build("1-021", tmp_path)
    assert ('<choice><sic><foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Perruˊner</seg>'
            '</foreign>’s</sic><corr resp="#gt"><foreign xml:lang="ckt" resp="#llm">Perruˊper'
            '</foreign>’s</corr></choice>') in doc
    assert rep["errata"] == 1
    assert "Perruˊper’s" in [w["text"] for _, ws in Book(tmp_path).by_line("1-021") for w in ws]


@pytest.mark.parametrize("by, rank", [("model:x", "#llm"), ("ed", "#gt")])
def test_a_misprint_is_in_the_language_of_its_correction(tmp_path, by, rank):
    """It is no word, so it has no row of its own; the page's claim re-derives from the
    correction's, at that row's rank."""
    from harness.validate import validate
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the bird Perruˊner is"]))])
    _rule(tmp_path, ids[0], printed="Perruˊner", corrected="Perruˊper", by="ed")
    ruled(tmp_path, "language", "Perruˊper | ckt", by=by)
    doc, _ = gen.build("1-021", tmp_path)
    assert f'<sic><foreign xml:lang="ckt" resp="{rank}"><seg resp="#gt">Perruˊner<' in doc
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    ctx = {"page_ref": "1-021", "root": str(tmp_path)}
    assert not [e for e in validate(page, ctx).errors if "Perru" in e or "foreign" in e]


def test_a_corrected_words_prose_ending_is_not_part_of_it(tmp_path):
    """`Ајӈан̀ва́т’а` for `Ајӈан̀ва́та` (*Materials*, 1-097): the ’ marks off a Russian ending
    (here a Cyrillic а), in the correction as in any line."""
    from harness.validate import validate
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the bird Perruˊmer is"]))])
    (tmp_path / "config" / "marks.json").write_text(json.dumps(
        {"contrasts": [], "_none": "a test's", "rare_max_pct": 1.0,
         "min_types": 1, "stem_boundary": "’"}))
    keying = tmp_path / "config" / "keying.json"
    keying.write_text(json.dumps(
        json.loads(keying.read_text()) | {"prose_alphabet": {"Cyrl": "а"}}))
    _rule(tmp_path, ids[0], printed="Perruˊmer", corrected="Perruˊner’а", by="ed")
    ruled(tmp_path, "language", "Perruˊner | ckt")
    doc, _ = gen.build("1-021", tmp_path)
    assert ('<choice><sic><foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Perruˊmer</seg>'
            '</foreign></sic><corr resp="#gt"><foreign xml:lang="ckt" resp="#llm">Perruˊner'
            '</foreign>’а</corr></choice>') in doc
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    ctx = {"page_ref": "1-021", "root": str(tmp_path)}
    assert not [e for e in validate(page, ctx).errors if "Perru" in e or "foreign" in e]


def test_a_misprint_of_an_ordinary_word_keeps_its_own_ruling(tmp_path):
    """`Nекрасовъ`, a Latin N in a Russian surname (*Materials*, 1-049): only the misprint
    looks native, so only it was ever asked about, and it is ruled `none`."""
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the trader Kuvɪr is"]))])
    _rule(tmp_path, ids[0], printed="Kuvɪr", corrected="Kuvir", by="ed")
    ruled(tmp_path, "language", "Kuvɪr | none", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert '<choice><sic>Kuvɪr</sic><corr resp="#gt">Kuvir</corr></choice>' in doc
    assert not [d for d in rulings.dead(tmp_path, ["1-021"])["dead"] if d["kind"] == "language"]


def test_a_language_row_for_a_misprint_is_dead(tmp_path):
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the bird Perruˊner is"]))])
    ruled(tmp_path, "language", "Perruˊper | ckt", "Perruˊner | kpy")
    _rule(tmp_path, ids[0], printed="Perruˊner", corrected="Perruˊper", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert "kpy" not in doc
    assert "Perruˊner" in [d["key"] for d in rulings.dead(tmp_path, ["1-021"])["dead"]
                           if d["kind"] == "language"]


@pytest.mark.parametrize("line, printed, corrected, reads", [
    ("“Who? The Uweˊlen he said", "Uweˊlen", "Uweˊlen”", "Uweˊlen”"),
    ("put r for y Uweˊlen). The", "Uweˊlen)", "(Uweˊlen)", "(Uweˊlen)."),
    ("(“husband of Uweˊlen)”.", "husband of Uweˊlen)”.", "husband of Uweˊlen”).", "Uweˊlen”)."),
])
def test_the_editor_may_set_right_what_stands_beside_a_native_word(
        tmp_path, line, printed, corrected, reads):
    """A bracket or a quotation mark the press lost: the word itself is as printed, so it keeps
    its language, and no word is asked about that ends in a quotation mark."""
    from harness.text import Book
    from harness.validate import validate
    ids = _page(tmp_path, [("MainZone-P", lines_at([line]))])
    _rule(tmp_path, ids[0], printed=printed, corrected=corrected, by="ed")
    ruled(tmp_path, "language", "Uweˊlen | ckt")
    doc, rep = gen.build("1-021", tmp_path)
    assert rep["errata"] == 1 and "<foreign>" not in doc
    assert '<foreign xml:lang="ckt" resp="#llm">Uweˊlen</foreign>' in doc.split("<corr")[1]
    assert reads in [w["text"] for _, ws in Book(tmp_path).by_line("1-021") for w in ws]
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    ctx = {"page_ref": "1-021", "root": str(tmp_path)}
    assert not [e for e in validate(page, ctx).errors
                if "ERRATA" in e or "PROVENANCE" in e or "foreign" in e]


def test_a_native_word_the_print_sets_with_a_space_is_put_together(tmp_path):
    """`Eˊrmeč ɪn` for `Eˊrmečɪn` (3-134): one word, in the language of the whole one."""
    from harness.text import Book
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the tale (Eˊrmeč ɪn tɪˊmyo) is old."]))])
    _rule(tmp_path, ids[0], printed="Eˊrmeč ɪn", corrected="Eˊrmečɪn", by="ed")
    ruled(tmp_path, "language", "Eˊrmečɪn | ckt")
    doc, rep = gen.build("1-021", tmp_path)
    assert rep["errata"] == 1
    assert ('</sic><corr resp="#gt"><foreign xml:lang="ckt" resp="#llm">Eˊrmečɪn'
            '</foreign></corr></choice>') in unicodedata.normalize("NFC", doc)
    assert unicodedata.normalize("NFD", "(Eˊrmečɪn") in [w["text"] for _, ws in Book(tmp_path).by_line("1-021") for w in ws]
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    from harness.validate import validate
    assert not [e for e in validate(page, {"page_ref": "1-021", "root": str(tmp_path)}).errors
                if "ERRATA" in e or "PROVENANCE" in e or "rme" in e]


@pytest.mark.parametrize("by, printed, corrected", [
    ("model:x", "Eˊrmeč ɪn", "Eˊrmečɪn"),           # a model's, though no letter changes
    ("ed", "Eˊrmeč ɪn", "Eˊrmečin"),                # a letter changed with the space
])
def test_only_the_editor_puts_a_native_word_together_and_as_printed(
        tmp_path, by, printed, corrected):
    ids = _page(tmp_path, [("MainZone-P", lines_at(["the tale (Eˊrmeč ɪn tɪˊmyo) is old."]))])
    _rule(tmp_path, ids[0], printed=printed, corrected=corrected, by=by)
    assert gen.build("1-021", tmp_path)[1]["errata"] == 0


@pytest.mark.parametrize("by, printed, corrected", [
    ("model:x", "Uweˊlen is", "Uweˊlen, is"),       # a model's, though the word stands
    ("ed", "Uweˊlen is", "Uweˊlen-a is"),           # more letters on the word
    ("model:x", "Uweˊlen", "Uweˊlin"),              # a model's, at whatever rank
    ("ed", "Uweˊlen is", "Uweˊlin is"),             # a word and what stands beside it
    ("ed", "weˊlen", "weˊlin"),                     # a piece of one
    ("ed", "Uweˊlen", "Uwe len"),                   # one word made two
    ("ed", "Uweˊlen’s", "Uweˊlin’a"),               # its ending changed with it
    ("model:x", "Uweˊlen’s", "Uweˊlin’s"),
])
def test_any_other_erratum_on_a_native_word_is_refused(tmp_path, by, printed, corrected):
    ending = "’s" if "’s" in printed else ""
    ids = _page(tmp_path, [("MainZone-P", lines_at([f"the word Uweˊlen{ending} is old."]))])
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
    1-031), and a misprint is found on the lines as the edition sets them."""
    from harness.answers import place
    from harness.rulings_db import DbError, misprint_lines
    ids = _page(tmp_path, [("MainZone-P", lines_at(["The herdsmen car-",
                                                     "rying teh lamp with them."]))])
    assert [x["line"] for x in misprint_lines(tmp_path, "1-021", "rying")] == [ids[0]]
    assert place(tmp_path, "misprint", "1-021/rying") == f"{ids[0]}/rying"
    with pytest.raises(DbError, match="on no line"):
        place(tmp_path, "misprint", "1-021/lantern")


# --- a caption's ------------------------------------------------------------------------

def _captioned(tmp_path: Path, ref: str, text: str) -> str:
    """A leaf with one captioned picture; the caption's name as a row's `line`."""
    from conftest import write_captions

    from harness.tests.test_figure_pairing import _fig_alto
    _fig_alto(tmp_path, ref, [(f"mz_{ref}_001", "GraphicZone", 100, 100, 500, 500),
                              (f"mz_{ref}_002", "GraphicZone-FigDesc", 100, 620, 500, 40)])
    write_captions(tmp_path, {f"{ref}|002": text})
    return f"fig:{ref}/002"


def test_a_misprint_in_a_caption_is_set_beside_its_correction(tmp_path):
    """Fig. 213's `em-g̣îˊthilɪ`, a letter the alphabet does not have (*The Chukchee*,
    2-030). The caption reads corrected, keeps the print, and its row is live."""
    from harness.context import tier1_terms
    from harness.rulings_db import misplaced, misprint_lines
    from harness.search import passages
    from harness.tei_html import render
    from harness.text import Book
    from harness.validate import validate
    _page(tmp_path)
    at = _captioned(tmp_path, "1-021", "Fig. 1. Teh bird Perruˊner.")
    for printed, corrected in (("Teh", "The"), ("Perruˊner", "Perruˊper")):
        row = {"line": at, "printed": printed, "corrected": corrected}
        assert misplaced(tmp_path, "misprint", row) == ""
        assert [x["line"] for x in misprint_lines(tmp_path, "1-021", printed)] == [at]
    ruled(tmp_path, "misprint", f"{at} | Teh | The", f"{at} | Perruˊner | Perruˊper", by="ed")
    ruled(tmp_path, "language", "Perruˊper | ckt")
    cap, = Book(tmp_path).captions("1-021").values()
    assert (cap["text"], cap["printed"]) == ("Fig. 1. The bird Perruˊper.",
                                             "Fig. 1. Teh bird Perruˊner.")
    assert "Perruˊner" in [t["text"] for t in tier1_terms("1-021", tmp_path, keys=False)]
    found, = (p for p in passages(tmp_path) if "Perruˊper." in p["words"])
    assert sorted(found["sic"].values()) == ["Perruˊner.", "Teh"]
    doc, rep = gen.build("1-021", tmp_path)
    assert '<choice><sic>Teh</sic><corr resp="#gt">The</corr></choice> bird' in doc
    assert ('</foreign></sic><corr resp="#gt"><foreign xml:lang="ckt" resp="#llm">Perruˊper'
            '</foreign></corr></choice>.</figDesc>') in doc
    assert rep["errata"] == 2
    assert not [d for d in rulings.dead(tmp_path, ["1-021"])["dead"] if d["kind"] == "misprint"]
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    ctx = {"page_ref": "1-021", "root": str(tmp_path)}
    assert not [e for e in validate(page, ctx).errors
                if "ERRATA" in e or "PROVENANCE" in e or "conformant" in e]
    assert [n["n"] for n in render(page, flags=False)["notes"]] == ["a", "b"]


def test_two_models_reading_of_a_catalogue_number_is_theirs_on_the_page(tmp_path):
    """`gt/fig/` keeps the placeholder the editor keyed, and the caption editor opens that."""
    from harness import figures
    from harness.text import Book
    _page(tmp_path)
    keyed = "Fig. 1, a (??/???? b), Lasso; b (70/1111), Pipe; c (??/????), Sled."
    _captioned(tmp_path, "1-021", keyed)
    store = tmp_path / "llm" / "fig" / "_catalogue.json"
    store.parent.mkdir(parents=True)

    def read(*numbers):
        store.write_text(json.dumps({"numbers": {"fig_1-021_002": list(numbers)}}))
        return Book(tmp_path).captions("1-021")["002"]
    got = read("70/7?82", "60/9999", "??/????")
    # The editor's own number stands, and one neither reader made anything of is left.
    assert got["text"] == "Fig. 1, a (70/7?82 b), Lasso; b (70/1111), Pipe; c (??/????), Sled."
    doc, _ = gen.build("1-021", tmp_path)
    assert 'a (<num resp="#llm">70/7?82</num> b), Lasso; b (70/1111), Pipe' in doc
    assert figures._caption_text("1-021", tmp_path, "gt/fig")["002"]["text"] == keyed
    # Another count than was read is another caption.
    assert read("70/7?82")["text"] == keyed


def test_a_plates_misprint_is_said_under_its_caption(tmp_path):
    """A plate has no page, so no foot for the note to stand at."""
    from harness.web.stores import captions_html
    _page(tmp_path)
    at = _captioned(tmp_path, "1-049", "Fig. 1. Teh sled.")
    ruled(tmp_path, "misprint", f"{at} | Teh | The", by="ed")
    said, = captions_html("1-049", tmp_path, "/edition").values()
    assert "The</span>" in said and 'Printed: <span class="sic">Teh</span>' in said
    assert not [d for d in rulings.dead(tmp_path, ["1-021"])["dead"] if d["kind"] == "misprint"]


def test_a_string_twice_in_a_caption_is_refused(tmp_path):
    from harness.rulings_db import misplaced
    _page(tmp_path)
    at = _captioned(tmp_path, "1-021", "Fig. 1. Teh sled and Teh dog.")
    row = {"line": at, "printed": "Teh", "corrected": "The"}
    assert "2 times" in misplaced(tmp_path, "misprint", row)


def _linked(tmp_path, lines, printed, corrected, *aliases, lang="ckt"):
    from harness.tests.test_entities import entry
    from harness.validate import validate
    ids = _page(tmp_path, [("MainZone-P", lines_at(lines))])
    _rule(tmp_path, ids[0], printed=printed, corrected=corrected, by="ed")
    for ident, form, auto in aliases:
        entry(tmp_path, ident, aliases=[(form, auto, lang)])
    doc, _ = gen.build("1-021", tmp_path)
    page = tmp_path / "tei" / "chukchi-1-021.xml"
    page.parent.mkdir(exist_ok=True)
    page.write_text(doc, encoding="utf-8")
    ctx = {"page_ref": "1-021", "root": str(tmp_path)}
    assert not [e for e in validate(page, ctx).errors
                if any(w in e for w in ("<name", "<rs", "PROVENANCE", "ERRATA"))]
    return doc


def test_a_corrected_name_links_to_its_entry(tmp_path):
    """`Ceˊčin` for `Čeˊčin` (1-042): the reader is shown the correction, so it is a name."""
    doc = _linked(tmp_path, ["in Perruˊner they live"], "Perruˊner", "Perruˊper",
                  ("place:perruper", "Perruˊper", "yes"))
    assert ('<corr resp="#gt"><name type="toponym" ref="place:perruper" resp="#mz">'
            '<foreign xml:lang="ckt" resp="#mz">Perruˊper</foreign></name></corr>') in doc


def test_a_corrected_english_name_links_too(tmp_path):
    doc = _linked(tmp_path, ["on the Kolymna they live"], "Kolymna", "Kolyma",
                  ("river:kolyma", "Kolyma", "yes"), lang="en")
    assert ('<corr resp="#gt"><name type="hydronym" ref="river:kolyma" resp="#mz">Kolyma'
            '</name></corr>') in doc


def test_part_of_a_longer_name_put_right_is_not_the_shorter_one(tmp_path):
    """`Kolymna Bay` is not on the river."""
    doc = _linked(tmp_path, ["on Kolymna Bay they live"], "Kolymna", "Kolyma",
                  ("river:kolyma", "Kolyma", "yes"), ("water:kolyma-bay", "Kolyma Bay", "yes"),
                  lang="en")
    assert "river:kolyma" not in doc


def test_a_corrected_name_does_not_spend_a_second_link_on_a_page(tmp_path):
    doc = _linked(tmp_path, ["the Kolyma and the Kolymna"], "Kolymna", "Kolyma",
                  ("river:kolyma", "Kolyma", "once"), lang="en")
    assert doc.count("river:kolyma") == 1


def test_a_name_in_the_print_of_a_misprint_is_no_link(tmp_path):
    """`чуванцами` for `чукчами` (*Materials*, 1-041) says nothing of the Chuvantzy."""
    doc = _linked(tmp_path, ["on the Anadyr they live"], "Anadyr", "Kolyma",
                  ("river:kolyma", "Kolyma", "yes"), ("river:anadyr", "Anadyr", "yes"), lang="en")
    assert "<sic>Anadyr</sic>" in doc and doc.count("river:kolyma") == 1


def test_the_pages_one_link_is_the_corrections(tmp_path):
    """`N. Dyachkoff` for `G. Dyachkoff` (2-014): the print took it."""
    doc = _linked(tmp_path, ["and N. Kolyma"], "N. Kolyma", "G. Kolyma",
                  ("river:kolyma", "Kolyma", "once"), lang="en")
    assert "<sic>N. Kolyma</sic>" in doc and doc.count("river:kolyma") == 1


WAY = ("sky:milky-way", "Milky Way", "yes")


def test_a_name_partly_put_right_is_linked_whole(tmp_path):
    """*Milky may* for *Milky Way* (2-196): the correction is one word of the name."""
    doc = _linked(tmp_path, ["from the Milky may they came"], "may", "Way", WAY, lang="en")
    assert ('<rs ref="sky:milky-way" resp="#mz">Milky <choice><sic>may</sic>'
            '<corr resp="#gt">Way</corr></choice></rs> they') in doc


def test_what_the_correction_has_beside_the_name_stays_out_of_the_link(tmp_path):
    """The row has the sentence's stop and the note's mark, the same on both sides."""
    doc = _linked(tmp_path, ["from the Milky may.¹ Three came"], "may.¹", "Way.¹", WAY, lang="en")
    assert ('Milky <choice><sic>may</sic><corr resp="#gt">Way</corr></choice></rs>.') in doc
    assert not rulings.dead(tmp_path, ["1-021"])["dead"]


def test_a_longer_name_put_right_takes_the_link_from_the_shorter(tmp_path):
    """*Vega Expeditionens Vetenskapliga jakttagelser* (2-035), of whose first words an entry
    has a spelling too."""
    doc = _linked(tmp_path, ["in Vega Exp jakt, I, p. 3"], "jakt", "iakt",
                  ("source:vega", "Vega Exp iakt", "yes"), ("event:vega", "Vega Exp", "yes"),
                  lang="en")
    assert ('<rs ref="source:vega" resp="#mz">Vega Exp <choice><sic>jakt</sic>'
            '<corr resp="#gt">iakt</corr></choice></rs>, I') in doc
    assert "event:vega" not in doc


def test_a_name_ending_in_what_the_correction_changes_is_not_cut(tmp_path):
    """A correction past the name is no part of it: nothing is linked round half of one."""
    doc = _linked(tmp_path, ["from the Milky may hey came"], "may hey", "Way they", WAY, lang="en")
    assert "<choice><sic>may hey</sic>" in doc and "sky:milky-way" not in doc


def test_a_name_partly_put_right_spends_its_one_link(tmp_path):
    doc = _linked(tmp_path, ["the Milky may and the Milky Way"], "may", "Way",
                  ("sky:milky-way", "Milky Way", "once"), lang="en")
    assert doc.count("sky:milky-way") == 1 and 'resp="#mz">Milky <choice>' in doc


def test_a_ruling_on_a_name_partly_put_right_is_by_the_name_as_corrected(tmp_path):
    ids = _page(tmp_path, [("MainZone-P", lines_at(["from the Milky may they came"]))])
    from harness.tests.test_entities import entry
    entry(tmp_path, "sky:milky-way", aliases=[("Milky Way", "yes", "en")])
    _rule(tmp_path, ids[0], printed="may", corrected="Way", by="ed")
    ruled(tmp_path, "entity_link", f"{ids[0]} | Milky Way | none", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert "sky:milky-way" not in doc
    assert not rulings.dead(tmp_path, ["1-021"])["dead"]
