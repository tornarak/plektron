"""A DjVu turned into a PDF of the same layers. The fixtures are real DjVus."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from harness import djvu
from harness.cli import main
from harness.layout import _project

pymupdf = pytest.importorskip("pymupdf")
if not all(map(shutil.which, ("ddjvu", "djvused", "djvudump", "djvumake", "djvuextract", "cjb2", "c44", "djvm"))):
    pytest.skip("djvulibre is not installed", allow_module_level=True)

W, H = 600, 900
WORDS = [(60, 780, 160, 820, "Uni'sak"), (200, 780, 260, 820, "séance"), (60, 700, 90, 730, '"I')]


def _run(*argv) -> None:
    subprocess.run([str(a) for a in argv], check=True, capture_output=True)


def _page(d: Path, name: str, ink: bool = False, picture: bool = False) -> Path:
    """One page of `W`x`H` at 300 dpi: a type layer, and a background a third its size."""
    mask = Image.new("1", (W, H), 1)
    if ink:
        mask.paste(0, (60, 80, 160, 120))
        mask.putpixel((301, 443), 0)
    mask.save(d / f"{name}.pbm")
    _run("cjb2", "-dpi", 300, d / f"{name}.pbm", d / f"{name}-m.djvu")
    bg = Image.new("RGB", (W // 3, H // 3), "white")
    if picture:
        bg.paste((90, 120, 60), (40, 50, 160, 250))
    bg.save(d / f"{name}.ppm")
    _run("c44", "-dpi", 100, d / f"{name}.ppm", d / f"{name}-b.djvu")
    _run("djvuextract", d / f"{name}-b.djvu", f"BG44={d / f'{name}.iw4'}")
    out = d / f"{name}.djvu"
    _run("djvumake", out, f"INFO={W},{H},300", f"Sjbz={d / f'{name}-m.djvu'}", "FGbz=#black",
         f"BG44={d / f'{name}.iw4'}")
    return out


def _djvu(d: Path, *pages: dict, words=()) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    out = d / "book.djvu"
    _run("djvm", "-c", out, *(_page(d, f"p{i}", **p) for i, p in enumerate(pages, 1)))
    if words:
        said = " ".join(f"(word {x0} {y0} {x1} {y1} {json.dumps(text, ensure_ascii=False)})"
                        for x0, y0, x1, y1, text in words)
        (d / "txt").write_text(f"(page 0 0 {W} {H} (line 60 700 260 820 {said}))", encoding="utf-8")
        _run("djvused", out, "-e", f"select 1; set-txt {d / 'txt'}", "-s")
    return out


@pytest.fixture
def book(tmp_path):
    """Type, a picture of a whole leaf, nothing."""
    return _djvu(tmp_path / "src", {"ink": True}, {"picture": True}, {}, words=WORDS)


def test_what_a_page_is():
    assert djvu.kind(True, False) == "type"
    assert djvu.kind(False, True) == "picture"
    assert djvu.kind(False, False) == "blank"


def test_type_and_a_picture_on_one_page_is_refused(tmp_path):
    with pytest.raises(djvu.Mixed):
        djvu.kind(True, True)
    both = {"ink": True, "picture": True}
    src = _djvu(tmp_path / "src", {"ink": True}, both, both)
    with pytest.raises(djvu.Mixed, match="2, 3"):
        djvu.convert(src, tmp_path / "out.pdf")
    assert not (tmp_path / "out.pdf").exists()


def test_the_type_layer_is_the_djvus_own_pixels(book, tmp_path):
    rows = djvu.convert(book, tmp_path / "out.pdf")
    assert [r["kind"] for r in rows] == ["type", "picture", "blank"]
    _run("ddjvu", "-format=pbm", "-mode=mask", "-page=1", book, tmp_path / "m.pbm")
    with pymupdf.open(tmp_path / "out.pdf") as doc:
        im, = doc[0].get_image_info(xrefs=True)
        assert (im["width"], im["height"], im["bpc"]) == (W, H, 1)
        assert im["bbox"] == pytest.approx((0, 0, W * .24, H * .24), abs=1e-3)
        px = pymupdf.Pixmap(doc, im["xref"])
        got = Image.frombytes("L", (px.width, px.height), px.samples).convert("1")
    want = Image.open(tmp_path / "m.pbm").convert("1")
    assert want.getextrema() == (0, 255)
    assert ImageChops.logical_xor(got, want).getbbox() is None


def test_a_picture_leaf_keeps_its_own_size(book, tmp_path):
    djvu.convert(book, tmp_path / "out.pdf")
    with pymupdf.open(tmp_path / "out.pdf") as doc:
        im, = doc[1].get_image_info(xrefs=True)
        assert (im["width"], im["height"]) == (W // 3, H // 3)
        assert doc[1].rect.width == pytest.approx(W * .24)


def test_the_hidden_text_is_carried(book, tmp_path):
    rows = djvu.convert(book, tmp_path / "out.pdf")
    assert [r["words"] for r in rows] == [3, 0, 0]
    with pymupdf.open(tmp_path / "out.pdf") as doc:
        got = doc[0].get_text("words", sort=False)
        assert not doc[0].get_pixmap().is_unicolor        # the type shows
        assert all(s["type"] == 3 for s in doc[0].get_texttrace())
    assert [w[4] for w in got] == [w[4] for w in WORDS]
    for g, w in zip(got, WORDS, strict=True):
        assert g[0] / .24 == pytest.approx(w[0], abs=2)
        assert g[2] / .24 == pytest.approx(w[2], abs=3)


def test_two_runs_give_one_file(book, tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    djvu.convert(book, a)
    djvu.convert(book, b)
    assert hashlib.sha256(a.read_bytes()).digest() == hashlib.sha256(b.read_bytes()).digest()
    with pymupdf.open(a) as doc:
        said = doc.metadata["subject"]
    assert "book.djvu" in said and hashlib.sha256(book.read_bytes()).hexdigest() in said


def test_it_will_not_write_over_a_pdf(book, tmp_path, capsys):
    out = tmp_path / "out.pdf"
    out.write_bytes(b"mine")
    argv = ["scans", "import-djvu", str(book), "--out", str(out), "--root", str(tmp_path)]
    assert main(argv) != 0 and out.read_bytes() == b"mine"
    assert "--force" in capsys.readouterr().err
    assert main([*argv, "--force"]) == 0 and out.read_bytes() != b"mine"


def test_the_pdf_scans_as_any_other(book, tmp_path, capsys):
    root = tmp_path / "text"
    (root / "pdfs").mkdir(parents=True)
    (root / "project.json").write_text(json.dumps(
        {"stem": "some", "parts": [{"n": 1, "pdf": "book"}], "masterless": ["1-002"]}))
    _project.cache_clear()
    argv = ["scans", "import-djvu", str(book), "--out", str(root / "pdfs/book.pdf")]
    assert main([*argv, "--root", str(root)]) == 0
    capsys.readouterr()
    assert main(["scans", "extract", "--all", "--rasters", str(tmp_path / "tree"),
                 "--root", str(root), "--json"]) == 0
    said = json.loads(capsys.readouterr().out)
    said = said.get("extract", said)
    assert (said["pages"], said["bitonal"], said["rendered"], said["refused"]) == (3, 2, 1, 0)
