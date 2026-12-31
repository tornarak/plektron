"""The command that makes a text's PDF (`harness/pdf/make.py`)."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from harness import layout
from harness.epub.make import Unequipped
from harness.ns import ALTO_NS, TEI_NS
from harness.pdf import make, press
from harness.tests.test_tei_book import small  # noqa: F401
from harness.tests.test_tei_english import russian  # noqa: F401

PACKAGE = Path(make.__file__).parent
REF = "1-021"


def _alto(*lines: str) -> str:
    said = "".join(
        f'<TextLine ID="l{i}" HPOS="370" VPOS="{600 + 60 * i}" WIDTH="1780" HEIGHT="50" '
        f'BASELINE="370 {640 + 60 * i} 2150 {640 + 60 * i}"><String CONTENT="{w}"/></TextLine>'
        for i, w in enumerate(lines))
    return (f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2550" HEIGHT="3525"><PrintSpace>'
            f'<TextBlock ID="b1">{said}</TextBlock></PrintSpace></Page></Layout></alto>')


def _page(root: Path, printed: str, tei: str) -> None:
    (root / "gt/ocr" / f"chukchi-{REF}.xml").write_text(_alto(printed), encoding="utf-8")
    (root / "tei" / f"chukchi-{REF}.xml").write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc/></teiHeader><text xml:lang="en"><body>'
        f'<pb n="1"/><p>{tei}</p></body></text></TEI>', encoding="utf-8")


@pytest.fixture
def offered(small: Path) -> Path:  # noqa: F811
    p = small / "project.json"
    p.write_text(json.dumps((json.loads(p.read_text()) if p.exists() else {"stem": "chukchi"})
                            | {"pdf": True}))
    layout._project.cache_clear()
    _page(small, "He came.", "He came.")
    return small


@pytest.fixture
def equipped():
    pytest.importorskip("typst")
    try:
        press.font()
    except Unequipped:
        pytest.skip("no Brill here")


@pytest.fixture(autouse=True)
def zoned(monkeypatch):
    """The page's one line in a paragraph, with no zone file to say so."""
    from harness import lines
    was = lines.page_lines
    monkeypatch.setattr(lines, "page_lines", lambda *a, **kw: [
        r | {"zone": "MainZone-P"} for r in was(*a, **kw)])


def _cli(root: Path, *more: str) -> int:
    from harness.cli import main
    return main(["edition", "pdf", "--root", str(root), *more])


def test_the_command_writes_the_file(offered, equipped, tmp_path_factory, capsys):
    assert _cli(offered) == 0, capsys.readouterr().err
    with pymupdf.open(offered / "tei" / "chukchi.pdf") as doc:
        assert doc[0].get_text().strip()
        page, = doc.get_page_numbers("1")
        assert "He came." in " ".join(doc[page].get_text().split())
    out = tmp_path_factory.mktemp("out") / "a.pdf"
    assert _cli(offered, "--out", str(out)) == 0 and out.exists()


def test_a_text_that_does_not_offer_one_is_refused(small, capsys):  # noqa: F811
    assert _cli(small) == 1
    said = capsys.readouterr().err
    assert "project.json" in said and "`pdf`" in said
    assert not (small / "tei" / "chukchi.pdf").exists()


def test_a_line_not_in_the_book_stops_it_and_nothing_is_written(offered, equipped, capsys):
    _page(offered, "He came.", "He went.")
    assert _cli(offered) == 1
    said = capsys.readouterr().err
    assert REF in said and "He came." in said
    assert not (offered / "tei" / "chukchi.pdf").exists()


def test_a_page_that_reads_back_wrong_stops_it(offered, equipped, monkeypatch, capsys):
    monkeypatch.setattr(press, "faults", lambda *a: ["1-021: 'He came.' does not read back"])
    assert _cli(offered) == 1
    assert "does not read back" in capsys.readouterr().err
    assert not (offered / "tei" / "chukchi.pdf").exists()


def test_text_over_text_stops_it(offered, equipped, monkeypatch, capsys):
    monkeypatch.setattr(press, "overlaid", lambda _: ["page 3 of the file: 'a' lies over 'b'"])
    assert _cli(offered) == 1
    assert "text over text" in capsys.readouterr().err
    assert not list((offered / "tei").glob("*.pdf"))


def test_a_book_typst_cannot_set_stops_it(offered, equipped, monkeypatch, capsys):
    def cannot(*a):
        raise ValueError("Typst cannot set the book: label `<person.x>` does not exist")
    monkeypatch.setattr(press, "typeset", cannot)
    assert _cli(offered) == 1
    assert "person.x" in capsys.readouterr().err
    assert not (offered / "tei" / "chukchi.pdf").exists()


def test_without_the_font_nothing_is_written(offered, monkeypatch, capsys):
    def none(face=None):
        raise Unequipped(press.NO_FONT)
    monkeypatch.setattr(press, "font", none)
    assert _cli(offered) == 1
    assert "Brill" in capsys.readouterr().err


def test_without_typst_it_says_so_before_it_joins_the_book(offered, monkeypatch, capsys):
    import sys
    monkeypatch.setitem(sys.modules, "typst", None)
    monkeypatch.setattr(press, "font", lambda face=None: Path("Brill-Roman.ttf"))
    monkeypatch.setattr(make.tei_book, "build", lambda *a: pytest.fail("joined the book"))
    assert _cli(offered) == 1
    assert "uv sync" in capsys.readouterr().err


def test_the_site_offers_no_pdf(offered):
    from harness.tests.test_edition_runs import _app
    site = _app(offered)
    assert ".pdf" not in site.get("/edition/").text
    assert site.get("/edition/chukchi.pdf").status_code == 404


def test_a_manifest_says_yes_or_nothing(offered):
    p = offered / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"pdf": "yes"}))
    layout._project.cache_clear()
    with pytest.raises(layout.ProjectError, match="`pdf`"):
        layout.pdf(offered)


def test_a_caption_with_an_unread_number_is_cut_from_the_page(tmp_path):
    raster = tmp_path / "page.png"
    Image.new("L", (100, 100), 200).save(raster)
    out = make.cut(raster, (10, 20, 30, 40), 0, tmp_path / "cap.png")
    with Image.open(out) as im:
        assert im.size == (30, 40)
    with Image.open(make.cut(raster, (10, 20, 30, 40), 90, tmp_path / "b.png")) as im:
        assert im.size == (40, 30)


def test_a_photograph_has_the_dots_its_place_shows_and_a_drawing_is_itself(tmp_path):
    """The scans hold a photograph at 150 dots to the inch, and a drawing at 300."""
    photo, drawing = tmp_path / "a.png", tmp_path / "b.png"
    Image.linear_gradient("L").resize((800, 400)).save(photo)
    Image.new("1", (90, 60)).save(drawing)
    with Image.open(make.light(photo, tmp_path / "out", 800, 400)) as im:
        assert (im.format, im.mode, im.size) == ("JPEG", "L", (400, 200))
    with Image.open(make.light(photo, tmp_path / "out", 4000, 2000)) as im:
        assert im.size == (800, 400)
    kept = make.light(drawing, tmp_path / "out", 90, 60)
    assert kept.read_bytes() == drawing.read_bytes()


def test_the_setting_modules_import_no_store():
    """What a page says comes from the joined TEI and what it is given, never a store."""
    allowed = {"epub", "ns", "targets", "web", "stream", "place", "sheet", "lists", "book",
               "own", "press", "shape", "prints", "facing", ""}
    for name in ("stream", "place", "sheet", "lists", "own", "book", "shape", "prints",
                 "facing"):
        tree = ast.parse((PACKAGE / f"{name}.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = (node.module or "").removeprefix("harness").strip(".")
                if node.level or (node.module or "").startswith("harness"):
                    names = [mod.split(".")[0]] if mod else [a.name for a in node.names]
                    assert set(names) <= allowed - {"web"}, (name, names)


def test_a_translated_book_is_set_in_its_own_words_with_its_english_opposite(
        russian, equipped, monkeypatch):  # noqa: F811
    p = russian / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"pdf": True}))
    layout._project.cache_clear()

    class Got(Exception):
        pass

    def document(doc, *_, english, **__):
        raise Got(doc, english)
    monkeypatch.setattr(make.setting, "document", document)
    with pytest.raises(Got) as e:
        make.make(russian)
    text = lambda doc: " ".join("".join(doc.find(f"{{{TEI_NS}}}text").itertext()).split())
    ours, english = map(text, e.value.args)
    assert "Жилъ" in ours and "He was old." not in ours
    assert "He was old." in english and "Жилъ" not in english


def test_a_leaf_with_the_editors_copy_is_shown_by_it(tmp_path, monkeypatch):
    """The folded map, mended, in place of its scan and at the scan's size."""
    from PIL import Image

    from harness import edition_ui
    scan, mended = tmp_path / "scan.png", tmp_path / "mended.png"
    Image.new("RGB", (300, 200), "blue").save(scan)
    Image.new("RGB", (600, 400), "red").save(mended)
    monkeypatch.setattr(make, "raster_path", lambda ref, root: scan)
    monkeypatch.setattr(edition_ui, "leaf_source", lambda ref, root: (
        (mended, "ed") if ref == "1-361" else (None, "scan")))
    seen = {}
    for ref in ("1-361", "1-007"):
        with Image.open(tmp_path / make._scan(ref, tmp_path, tmp_path)) as im:
            r, _, b = im.convert("RGB").getpixel((5, 5))
            seen[ref] = ("red" if r > b else "blue", im.width <= 300)
    assert seen == {"1-361": ("red", True), "1-007": ("blue", True)}
