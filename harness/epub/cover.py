"""An EPUB's cover: the picture that stands for the text, toned in two colours and drawn out
at its upper edge into the ground its title is set on (`cover.typ`).

Paper and ink are the reading view's. **Which is the ground is the picture's to say**: a pale
sky runs up into paper, a dark tent into ink.

It is set in C059, a Century, whose licence is beside it in `cover-fonts/`; the book's text
is in Charis. The EPUB holds the picture of the cover and not the typeface.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

PAPER, INK = "#eee8d5", "#16140f"
#: The share of the picture its upper edge fades over: a sky is paper already, and what
#: stands against it stays whole.
FADES = {PAPER: .1, INK: .34}
#: The page in points (`cover.typ`), and its pixels to one: 1600 by 2560, what a shop asks for.
WIDE, HIGH, SCALE = 700, 1120, 16 / 7
#: The most of the page's height the picture may stand to.
MOST = .56
#: Of a drawing, the shares of its sheet's own tone at which it is all ink, and all paper.
LINES = (.3, .78)
_HERE = Path(__file__).parent


def _toned(source: Path, crop: list[int] | None, drawing: bool = False):
    """The picture in ink on paper, as wide as the cover, and the ground that goes with it. Of a
    `drawing` the lines alone: the grain of the sheet it was printed on is cleared."""
    from PIL import Image, ImageOps, ImageStat
    with Image.open(source) as im:
        if "A" in im.getbands() or "transparency" in im.info:
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
        im = im.convert("L")
        if crop:
            left, top, right, foot = crop
            if not (0 <= left < right <= im.width and 0 <= top < foot <= im.height):
                raise ValueError(f"`cover`'s crop {crop} is not inside the picture, "
                                 f"{im.width} by {im.height}")
            im = im.crop((left, top, right, foot))
        most = round(im.width * HIGH * MOST / WIDE)
        if im.height > most:                        # its foot goes, and its sky stays
            im = im.crop((0, 0, im.width, most))
        if drawing:
            sheet = ImageStat.Stat(im).median[0]
            dark, pale = (round(sheet * k) for k in LINES)
            im = im.point(lambda v: min(255, max(0, (v - dark) * 255 // max(1, pale - dark))))
        else:
            im = ImageOps.autocontrast(im, cutoff=.5)
        sky = ImageStat.Stat(im.crop((0, 0, im.width, max(1, im.height // 5)))).mean[0]
        im = im.resize((round(WIDE * SCALE), round(im.height * WIDE * SCALE / im.width)),
                       Image.Resampling.LANCZOS)
        return ImageOps.colorize(im, INK, PAPER), PAPER if sky > 127 else INK


def draw(typst, book: dict, source: Path, crop: list[int] | None = None,
         drawing: bool = False) -> bytes:
    """The cover as a JPEG. `book` is what the header says of it (`package.about`), and
    `crop` the part of the picture shown, `[left, top, right, foot]` in its pixels. A line
    `drawing` has no edge to fade: it stands on the cover's own paper."""
    from PIL import Image
    picture, ground = _toned(source, crop, drawing)
    # A name is composed for the setting alone: a typeface sets a letter it has better than
    # one it puts together.
    # And a word of a letter or two (по, и, въ) stays with the next.
    said = lambda s: unicodedata.normalize("NFC", s)
    name = lambda s: re.sub(r"\b(\w{1,2}) ", "\\1\u00a0", said(s))
    # A title for each language the file is in: its title page may give the printed one too.
    page = {"names": [[name(n), lang] for n, lang in zip(book["names"], book["langs"],
                                                         strict=False)],
            # Several authors stand a line each.
            "author": said(book["author"]).replace(", ", "\n"), "sub": said(book["sub"]),
            # A volume may go by its series and number.
            "series": "" if book["series"] in book["names"] else said(book["series"]), "ground": ground,
            "ink": INK if ground == PAPER else PAPER, "tall": picture.height / SCALE,
            "fade": 0 if drawing else FADES[ground]}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copyfile(_HERE / "cover.typ", folder / "cover.typ")
        (folder / "cover.json").write_text(json.dumps(page, ensure_ascii=False),
                                           encoding="utf-8")
        picture.save(folder / "picture.png")
        try:
            png, said_of_it = typst.Compiler(
                folder / "cover.typ", root=folder, font_paths=[_HERE / "cover-fonts"],
                ignore_system_fonts=True,
            ).compile_with_warnings(format="png", ppi=72 * SCALE)
        except typst.TypstError as e:
            raise ValueError(f"Typst cannot set the cover: {e}") from None
    if said_of_it:            # a typeface that is not there is a warning, and another is used
        raise ValueError(f"Typst cannot set the cover: {said_of_it[0].message}")
    buf = io.BytesIO()
    with Image.open(io.BytesIO(png)) as im:
        im.convert("RGB").save(buf, "JPEG", quality=88, optimize=True)
    return buf.getvalue()
