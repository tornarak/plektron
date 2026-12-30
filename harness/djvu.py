"""A DjVu as a PDF of the same layers, so that `scans extract` can cut it like any other.

A DjVu page is a black-and-white type layer over a background picture, as the museum's PDFs
are (`docs/rasters.md`). `convert` carries the type layer over pixel for pixel, a leaf that is
only a picture at the picture's own size, and the hidden text the digitizer's OCR left.

**A page with both type and a picture is refused**: which part of the background is a
photograph is not written in the file, and a flattened page would look like a sound one.
"""
from __future__ import annotations

import hashlib
import io
import re
import subprocess
import tempfile
from pathlib import Path
from typing import NamedTuple

KINDS = ("type", "picture", "blank")
#: A background with no pixel darker than this holds nothing.
WHITE = 250

_INFO = re.compile(r"DjVu (\d+)x(\d+), v\d+, (\d+) dpi")
_BACK = re.compile(r"^ +BG(?:44|jp|2k) .*?(\d+)x(\d+)\s*$")
_WORD = re.compile(r'\(word (\d+) (\d+) (\d+) (\d+) "((?:[^"\\]|\\.)*)"\)', re.S)
_ESCAPED = re.compile(rb'\\([0-7]{3}|.)', re.S)


class Mixed(ValueError):
    """A page that has both type and a picture."""


class Leaf(NamedTuple):
    w: int
    h: int
    dpi: int
    shrunk: int             # how many page pixels one of the background's own covers


def kind(ink: bool, background: bool) -> str:
    """What a page is, by which of its two layers holds anything."""
    if ink and background:
        raise Mixed("type and a picture on one page")
    return "type" if ink else "picture" if background else "blank"


def _tool(*argv) -> bytes:
    try:
        return subprocess.run([str(a) for a in argv], check=True, capture_output=True).stdout
    except FileNotFoundError:
        raise ValueError(f"{argv[0]} is not installed: it comes with djvulibre") from None
    except subprocess.CalledProcessError as e:
        raise ValueError(f"{argv[0]}: {e.stderr.decode(errors='replace').strip()}") from None


def leaves(src: Path) -> list[Leaf]:
    """Each page's size, resolution and how far its background is reduced."""
    out: list[Leaf] = []
    dump = _tool("djvudump", src).decode(errors="replace").splitlines()
    for line in dump:
        if m := _INFO.search(line):
            w, h, dpi = map(int, m.groups())
            out.append(Leaf(w, h, dpi, 1))
        elif out and (m := _BACK.match(line)) and out[-1].shrunk == 1:
            out[-1] = out[-1]._replace(shrunk=max(1, round(out[-1].w / int(m[1]))))
    return out


def _layer(src: Path, page: int, mode: str, tmp: Path, *more: str):
    from PIL import Image
    ext = "pbm" if mode == "mask" else "ppm"
    to = tmp / f"{page}.{ext}"
    _tool("ddjvu", f"-format={ext}", f"-mode={mode}", f"-page={page}", *more, src, to)
    with Image.open(to) as im:
        im.load()
    to.unlink()
    return im.convert("1") if mode == "mask" else im


def _said(raw: str) -> str:
    """A string as `djvused` quotes it."""
    def one(m) -> bytes:
        return bytes([int(m[1], 8)]) if len(m[1]) == 3 else m[1]
    return _ESCAPED.sub(one, raw.encode()).decode("utf-8", "replace")


def words(src: Path, page: int) -> list[tuple[int, int, int, int, str]]:
    """The page's hidden words with their boxes, y counted from the foot as DjVu does."""
    said = _tool("djvused", src, "-u", "-e", f"select {page}; print-txt").decode("utf-8", "replace")
    return [(*map(int, m.groups()[:4]), _said(m[5])) for m in _WORD.finditer(said)]


def convert(src: Path, out: Path, tick=None) -> list[dict]:
    """Write `out`, and return `{page, kind, w, h, words}` for each page.

    Every page is looked at before anything is written, so a refusal names all the pages
    it is for and leaves no file."""
    import pymupdf

    from .parallel import ptrack
    src, out = Path(src), Path(out)
    font = pymupdf.Font("cjk")          # built in, and has the letters an OCR layer holds
    doc, rows, mixed = pymupdf.open(), [], []
    with tempfile.TemporaryDirectory() as d:
        for n, leaf in enumerate(ptrack(leaves(src), tick), 1):
            type_ = _layer(src, n, "mask", Path(d))
            back = _layer(src, n, "background", Path(d), f"-subsample={leaf.shrunk}")
            try:
                what = kind(type_.getextrema()[0] == 0,
                            min(lo for lo, _ in back.getextrema()) < WHITE)
            except Mixed:
                mixed.append(str(n))
                continue
            image = back if what == "picture" else type_
            pt = 72 / leaf.dpi
            page = doc.new_page(width=leaf.w * pt, height=leaf.h * pt)
            png = io.BytesIO()
            image.save(png, "PNG")
            page.insert_image(page.rect, stream=png.getvalue(), keep_proportion=False)
            hidden = words(src, n)
            if hidden:
                tw = pymupdf.TextWriter(page.rect)
                for x0, y0, x1, _y1, text in hidden:
                    size = (x1 - x0) * pt / (font.text_length(text, 1) or 1)
                    tw.append((x0 * pt, (leaf.h - y0) * pt), text, font=font,
                              fontsize=max(size, .1))
                tw.write_text(page, render_mode=3)
            rows.append({"page": n, "kind": what, "w": image.width, "h": image.height,
                         "words": len(hidden)})
    if mixed:
        raise Mixed(f"{src.name}: type and a picture together on page {', '.join(mixed)}. "
                    "Nothing yet says which part of such a page is the photograph")
    doc.set_metadata({"subject": f"{src.name} sha256 "
                                 f"{hashlib.sha256(src.read_bytes()).hexdigest()}",
                      "producer": "harness scans import-djvu"})
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out, garbage=3, deflate=True, no_new_id=True)
    return rows
