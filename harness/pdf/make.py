"""A text's PDF, made and checked. The one module here that knows the text's folder: it joins
the book, reads the printed lines and finds the pictures, and refuses a file that does not
read back as the book.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from collections.abc import Callable
from concurrent.futures import Executor, Future, ThreadPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path

import pymupdf

from .. import figures, layout, lines, picture_text, readings, tei_book, tei_english, translation
from ..epub import package, xhtml
from ..epub.make import address, modified, pictures
from ..lines import raster_path
from ..ns import TEI_NS, XML_ID
from ..state import load_toc
from ..web import stores
from . import book as setting
from . import own, press, prints, shape
from .lists import Row
from .sheet import Shown

#: A photograph's dots to the inch, which is what the scans hold of one, and its JPEG quality.
DPI, QUALITY = 150, 80
#: The scans' own.
_SCANNED = 300
#: What stands in a caption for a museum number nobody has read.
UNREAD = "??"


def cut(raster: Path, box: tuple[float, float, float, float], turn: int, out: Path) -> Path:
    """A box of a page's scan as a file, stood upright as a picture's is
    (`figures.write_crops`)."""
    from PIL import Image
    upright = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
               270: Image.Transpose.ROTATE_90}
    x, y, w, h = box
    with Image.open(raster) as im:
        part = im.crop((round(x), round(y), round(x + w), round(y + h)))
    (part.transpose(upright[turn]) if turn in upright else part).save(out)
    return out


def light(path: Path, out: Path, across: float, down: float) -> Path:
    """A picture as the PDF carries it: a drawing as it is, and a photograph as a JPEG with no
    more in it than its place on the page shows. `across` and `down` are that place, in the
    scan's dots."""
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    with Image.open(path) as im:
        if im.mode == "1":
            return Path(shutil.copyfile(path, out / f"{path.stem}.png"))
        im = im.convert("L" if im.mode == "L" else "RGB")
        most = DPI / _SCANNED
        im.thumbnail((max(1, round(across * most)), max(1, round(down * most))),
                     Image.Resampling.LANCZOS)
        im.save(done := out / f"{path.stem}.jpg", "JPEG", quality=QUALITY, optimize=True)
    return done


def _shown(ref: str, root: Path, tmp: Path, pool: Executor) -> list[tuple[Shown, Future | None]]:
    """A leaf's pictures, and its captions, and the picture's file while it is being made."""
    turns = figures.turns(ref, root, readings.fig_source(ref, root)[0])
    boxes = {z["id"]: (z["hpos"], z["vpos"], z["width"], z["height"])
             for z in figures.page_zones(ref, root)}
    captions = figures.readings_for(ref, root)
    described = picture_text.said(root)
    out = []
    for fig in figures.figure_boxes(ref, root):
        for zone in fig["zone_ids"]:
            key = figures.zone_suffix(zone)
            path = figures.crop_source(ref, key, root)[0]
            if not path.is_file():
                raise ValueError(f"no picture for {ref}/{key}: {path} is not there "
                                 "(`views build fig-crops`)")
            turn = turns.get(zone) or 0
            across, down = boxes[zone][2:][::-1 if turn in (90, 270) else 1]
            said = described.get(picture_text.figure(root, ref, key))
            out.append((Shown(boxes[zone], turn=turn, alt=said.full if said else fig["caption"]),
                        pool.submit(light, path, tmp / "crops", across, down)))
        # As printed: `figure_boxes` gives a caption with its misprints put right.
        caption = captions.get(figures.zone_suffix(fig["caption_zone"]), {})
        said = caption.get("lines")
        if said and (box := boxes.get(fig["caption_zone"])):
            turn = (turns.get(fig["zone_ids"][0]) or 0) if box[3] > box[2] else 0
            picture = None
            # A number the models read is set as the print has it, one figure over four.
            if caption.get("numbers") or any(UNREAD in line for line in said):
                picture = pool.submit(cut, raster_path(ref, root), box, turn,
                                      tmp / f"caption-{ref}-{fig['key']}.png")
            out.append((Shown(box, words=said, turn=turn), picture))
    return out


def _entry_pictures(root: Path, tmp: Path) -> own.Picture:
    """The file of what a `<graphic>` in the edition's own pages names, at the size an entry's
    picture has in the EPUB, and how large that is."""
    find = pictures(root)

    def picture(url: str) -> tuple[str, int, int]:
        from PIL import Image
        path = tmp / Path(xhtml.picture_name(url)).name
        if not path.is_file():
            got = find(url)
            if got is None or (isinstance(got, Path) and not got.is_file()):
                raise ValueError(f"no picture file for {url}")
            path.write_bytes(package.jpeg(got, side=package.ENTRY_SIDE))
        with Image.open(path) as im:
            return path.name, *im.size
    return picture


def make(root: Path, tick: Callable | None = None,
         book: tei_book.Book | None = None) -> tuple[bytes, dict, list[dict], list]:
    """`(the PDF, what is in it, what the join left unsettled, the lines drawn together)`. A
    ValueError with the reason where it is refused. A translated book is set in its own words,
    with its English on the page opposite."""
    root = Path(root)
    if not layout.pdf(root):
        raise ValueError("this text offers no PDF: its project.json does not say `pdf`")
    own_shape, dpi = shape.of(layout.pdf(root)), layout.dpi(root)
    press.compiler()
    advance = cache(pymupdf.Font(fontfile=str(press.font(own_shape.face))).glyph_advance)
    book = book or tei_book.build(root, tick)
    if why := tei_book.errors(book, root):
        raise ValueError(f"the joined book is not conformant TEI: {why[0]}")
    ours, english = book.doc, None
    if translation.has_store(root):
        ours, english = (tei_english.one(book.doc, k) for k in (layout.lang(root), "en"))
    leaves = [pb.get(XML_ID).removeprefix("leaf-") for pb in ours.iter(f"{{{TEI_NS}}}pb")]
    texts = set(readings.text_refs(root))
    found = {ref: shape.at_300(lines.page_lines(
                readings.text_source(ref, root)[0], root, ref), dpi)
             for ref in leaves if ref in texts}
    recs = {ref: prints.mended(some) for ref, some in found.items()}
    if gone := [f"{ref} ({less})" for ref in found if (less := prints.lost(found[ref], recs[ref]))]:
        raise ValueError(f"mending the lines lost some of their letters: {', '.join(gone[:20])}")
    figs = set(figures.page_refs(root))
    rows = {r["id"]: _row(r) for r in load_toc(root) if r.get("id") and r.get("ref")}
    for doc in (ours, english):
        _numbered(doc, root)
        _said_in_full(doc)
    with tempfile.TemporaryDirectory(prefix="pdf-") as folder:
        tmp = Path(folder)
        with ThreadPoolExecutor() as pool:
            cutting = {ref: _shown(ref, root, tmp, pool) for ref in leaves if ref in figs}
            shown = {ref: [replace(s, picture=str(f.result().relative_to(tmp))) if f else s
                           for s, f in some] for ref, some in cutting.items()}
        said = setting.document(
            ours, recs, shown, address=address(root), modified=modified(root),
            picture=_entry_pictures(root, tmp), scans=lambda ref: str(_scan(ref, root, tmp)),
            measure=lambda words, size: size * sum(advance(ord(c)) for c in words),
            shape=own_shape, english=english, rows=rows, beside=_beside(root))
        made = press.typeset(said, tmp)
    with pymupdf.open(stream=made.pdf) as doc:
        n = len(doc)
    if made.full:
        raise ValueError("the English does not fit its page: " + ", ".join(
            f"{ref} by {over}" for ref, over in made.full[:20]))
    if faults := press.faults(made.pdf, setting.held(ours, said, recs, shown, made.pages, n, rows)):
        raise ValueError(f"the PDF does not read back as the book, in {len(faults)} places:\n"
                         + "\n".join(faults[:20]))
    if over := press.overlaid(made.pdf):
        raise ValueError(f"the PDF has text over text, in {len(over)} places:\n"
                         + "\n".join(over[:20]))
    data = press.numbered(made.pdf, made.pages, setting.labels(ours, english),
                          facing=english is not None)
    return data, {"megabytes": round(len(data) / 1e6, 1), "pages": n,
                  "drawn_together": len(made.tight)}, book.problems, made.tight


def _row(row: dict) -> Row:
    """A line of the Contents: its page as the print gives it, a text's parts each with its
    own, and its notes' in brackets."""
    last, notes = row.get("page_end"), row.get("notes")
    more = (f"–{last}" if last else "") + (f" ({notes})" if notes else "")
    parts = ". ".join(f"{p['n']}: {p['page']}" for p in row.get("parts") or ())
    page, printed = (parts or f"{start}{more}" for start in (
        row["page_start"], row.get("page_printed") or row["page_start"]))
    return Row(row["ref"], printed, page, row.get("remark") or "", row.get("remark_en") or "")


def _numbered(doc, root: Path) -> None:
    """Gives the Contents' leaves the numbers it prints on them, where the TEI has none."""
    path = root / "edition/toc.json"
    said = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    source = said.get("source", {}) if isinstance(said, dict) else {}
    folios = dict(zip(source.get("refs", ()), source.get("printed_folios", ()), strict=False))
    for pb in doc.iter(f"{{{TEI_NS}}}pb") if doc is not None else ():
        folio = folios.get((pb.get(XML_ID) or "").removeprefix("leaf-"))
        if folio and not pb.get("n"):
            pb.set("n", str(folio))


def _said_in_full(doc) -> None:
    """Gives each picture its longer text for its `alt`, which is all the EPUB's pages take:
    they are held to the length Kindle allows, and the PDF is not."""
    desc = f"{{{TEI_NS}}}desc"
    for graphic in doc.iter(f"{{{TEI_NS}}}graphic") if doc is not None else ():
        said = {k.get("type"): k for k in graphic.iterchildren(desc)}
        if {"alt", "longer"} <= said.keys():
            said["alt"].text = said["longer"].text


def _beside(root: Path) -> Callable[[str, str], str]:
    """What the web edition sets after a native word: its spelling in the book it is named
    beside, `cf.` where the two differ, and `*` where a rule made it."""
    reading = stores._counterparts(root)
    marks = {"near": "cf. ", "imputed": "*"}

    def said(form: str, lang: str) -> str:
        got = reading(form, lang) if reading else None
        return marks.get(got["status"], "") + got["spelling"] if got else ""
    return said


def _scan(ref: str, root: Path, tmp: Path) -> Path:
    """A leaf's whole scan, or the editor's copy of it, at the scan's size."""
    from PIL import Image

    from ..edition_ui import leaf_source
    path = raster_path(ref, root)
    with Image.open(path) as im:
        size = im.size
    return light(leaf_source(ref, root)[0] or path, tmp / "scans", *size).relative_to(tmp)
