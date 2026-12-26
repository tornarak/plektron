"""The glyph key: the face's confusable letters, cut from ratified lines.

**Why a picture and not a rule.** A reader telling `ӄ` from `ђ` from `к`, or `ł`
from `т`, had only prose for the face — "a ҕ-like shape", "a stroke that runs
into the hook" — and prose is matched against ink by imagination. Counted over
the 258 restored pages of the 1900 *Materials* (2026-11-24), 97% of native forms
carry a letter of a confusable set, and about half the editor's corrections of
one day's batch were intact ink misread against a description. The key puts the
face's own print of each such letter under every zoom sheet, so the question
"which of these is it" is asked with the answers in view.

**Book-internal evidence, not a corpus pattern.** Every cell is cut from a line
of `gt/ocr/`, which a human ratified against the scan, and every cell carries
`ruled`, the editor's approval of that crop as an example of that letter. A cell
without `ruled` is a draft: `ocr key` shows it, marked, for the editor to judge,
and `ocr zoom` never attaches it. The loader checks that the letter is on the
ratified line; it cannot check that the crop holds *that* occurrence of it, and
only the editor's look at the rendered key does.

The file is a text's (`config/glyph_key.json`), composed whole through
`layout.shared`, and a text without one gets no key.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from lxml import etree

from .layout import dpi

KEY = "config/glyph_key.json"
#: Where `ocr key` renders: beside the pages, as `_queue.txt` and `_claims/` are,
#: and not ref-shaped, so `paths.page_dirs` never takes it for one.
KEY_DIR = "review/_key"
GT_STORE = "gt/ocr"

#: Glyph labels need the notation's letters (ӄ ђ ѵ ł ð), which DejaVu Sans Mono
#: lacks; DejaVu Sans has them all.
LABEL_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
CELL_GAP = 22      # px between cells of one set
SET_GAP = 44       # px between sets, with a rule
CELL_HEAD = 66     # px above a cell: set tag, glyph, source
BASELINE_SHARE = 0.35


class GlyphKeyError(ValueError):
    """A glyph key that cannot be read or trusted."""


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def path(root: Path) -> Path:
    from .layout import shared
    return shared(root, KEY)


def load(root: Path) -> dict | None:
    """`{"sets": [{"id", "label", "cells": [...]}], "default": [ids]}`, or None.

    None when the text has no key. Structure only: the geometry is checked where
    it is resolved, in `cell_image`, since that needs the page.

    **`default` is the sets a 2x sheet carries unasked**, and it is the editor's
    list rather than "every set" because a whole key does not fit under a sheet:
    each cell is a line's height at the sheet's scale, so thirty of them are three
    rows and half the sheet. One row is the budget; the rest are a `--key` away.
    """
    p = path(root)
    if not p.exists():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise GlyphKeyError(f"{p}: not JSON: {e}") from None
    sets, ids = [], set()
    for k, s in enumerate(doc.get("sets") or []):
        sid = s.get("id")
        if not (isinstance(sid, str) and sid and sid.isascii() and "," not in sid):
            raise GlyphKeyError(f"{p}: sets[{k}]: an id is a short ASCII name "
                                "without a comma, since `ocr zoom --key` lists them")
        if sid in ids:
            raise GlyphKeyError(f"{p}: set id {sid!r} twice")
        ids.add(sid)
        cells = []
        for j, c in enumerate(s.get("cells") or []):
            where = f"{p}: {sid}[{j}]"
            g, x = c.get("glyph"), c.get("x")
            if not (isinstance(g, str) and g):
                raise GlyphKeyError(f"{where}: no glyph")
            if not (isinstance(c.get("ref"), str) and isinstance(c.get("line"), int)):
                raise GlyphKeyError(f"{where}: a cell names its ref and its line index")
            if not (isinstance(x, list) and len(x) == 2
                    and all(isinstance(v, int) for v in x) and x[0] < x[1]):
                raise GlyphKeyError(f"{where}: x is [x0, x1] in ALTO coordinates, x0 < x1")
            ruled = c.get("ruled")
            if ruled is not None and not (isinstance(ruled, str) and ruled):
                raise GlyphKeyError(f"{where}: ruled names who approved it and when")
            cells.append({**c, "glyph": _nfd(g), "note": _nfd(c.get("note") or ""),
                          "set": sid})
        if not cells:
            raise GlyphKeyError(f"{p}: set {sid!r} has no cells")
        sets.append({"id": sid, "label": _nfd(s.get("label") or sid), "cells": cells})
    if not sets:
        raise GlyphKeyError(f"{p}: no sets")
    default = doc.get("default")
    if not (isinstance(default, list) and all(d in ids for d in default)):
        raise GlyphKeyError(f"{p}: default lists the set ids a 2x sheet carries, "
                            f"from {sorted(ids)}")
    return {"sets": sets, "default": default}


def choose(key: dict, wanted: list[str] | None) -> list[dict]:
    """`wanted` ids in the key's own order (None: every set); each must exist."""
    sets = key["sets"]
    if wanted is None:
        return sets
    known = {s["id"] for s in sets}
    bad = [w for w in wanted if w not in known]
    if bad:
        raise GlyphKeyError(f"no key set {', '.join(map(repr, bad))}: the key's sets "
                            f"are {', '.join(s['id'] for s in sets)}")
    return [s for s in sets if s["id"] in wanted]


def _page(ref: str, root: Path, cache: dict):
    """(records by index, raster, sx, sy) for one gt page, opened once per call."""
    if ref not in cache:
        from PIL import Image

        from .lines import _scale_for, alto_for_lines, page_lines, raster_path
        try:
            alto = alto_for_lines(ref, root, GT_STORE)
        except (FileNotFoundError, OSError, ValueError) as e:
            raise GlyphKeyError(f"key cell on {ref}: {e}") from None
        if not alto.exists():
            raise GlyphKeyError(f"key cell on {ref}: the page is not in {GT_STORE}/, "
                                "and only a ratified line is a key")
        page = etree.parse(str(alto)).find(".//{*}Page")
        img = Image.open(raster_path(ref, root))
        sx, sy = _scale_for(page, img.size)
        recs = {r["index"]: r for r in page_lines(alto, root, ref=ref)}
        cache[ref] = (recs, img, sx, sy)
    return cache[ref]


def cell_image(c: dict, root: Path, cache: dict | None = None):
    """One cell at 1x: `(crop, foot)`, the line's padded height `x` wide.

    `foot` is the line's baseline inside the crop (`_baseline`), which is
    what cells from different lines are aligned on, so an x-height letter sits
    where a tall one's foot does.
    """
    from .lines import line_box
    cache = {} if cache is None else cache
    recs, img, sx, sy = _page(c["ref"], root, cache)
    where = f"key cell {c['glyph']!r} ({c['ref']} l{c['line']})"
    rec = recs.get(c["line"])
    if rec is None:
        raise GlyphKeyError(f"{where}: no such line in {GT_STORE}/")
    if c["glyph"] not in _nfd(rec.get("text") or ""):
        raise GlyphKeyError(f"{where}: the ratified line does not contain the glyph "
                            f"— it reads {rec.get('text')!r}")
    box = line_box(rec, sx, sy, img.size, dpi(root))
    if box is None:
        raise GlyphKeyError(f"{where}: the line has no usable geometry")
    x0, x1 = round(c["x"][0] * sx), round(c["x"][1] * sx)
    if x0 < box[0] or x1 > box[2]:
        raise GlyphKeyError(f"{where}: x {c['x']} runs outside the line's box")
    return img.crop((x0, box[1], x1, box[3])).convert("L"), _baseline(img.crop(box))


def _baseline(line) -> int:
    """The row under a line's x-height, measured off the whole line's ink.

    The last row whose ink is at least `BASELINE_SHARE` of the densest row's:
    the foot serifs of a line of type are the densest band there is, and the
    hooks and descenders under them are sparse, so the drop is sharp. Measured
    on the whole line rather than the cell, since one glyph's profile is that
    glyph's. The ALTO cannot answer this: a text-layer box's bottom is the
    font's, not the print's, and on two lines of one page it lands 15 px apart
    against the same type.
    """
    import numpy as np
    ink = (np.asarray(line.convert("L")) < 128).sum(axis=1)
    if not ink.any():
        return line.height
    rows = np.nonzero(ink >= BASELINE_SHARE * ink.max())[0]
    return int(rows[-1]) + 1


def _ink_rows(im) -> tuple[int, int] | None:
    from PIL import ImageOps
    bb = ImageOps.invert(im).point(lambda v: 255 if v > 127 else 0).getbbox()
    return (bb[1], bb[3]) if bb else None


def strip(root: Path, zoom: int, width: int, sets: list[dict], *,
          drafts: bool = False, note: str | None = None):
    """The key as one image `width` wide, cells flowing across sets in rows.

    Each row is cut to the ink its cells hold, measured from the line-box foot
    they are aligned on, so the white a line box carries above its accents and
    below its hooks costs nothing. The first cell of a set carries its id.

    `drafts` is `ocr key`'s: cells without `ruled` shown and marked. A sheet's
    footer never carries one, which is the firewall: with `drafts` off an
    unruled cell is dropped. None when nothing is left to draw.
    """
    from PIL import Image, ImageDraw, ImageFont

    from .figures import FONT_PATH, GUTTER
    try:
        big = ImageFont.truetype(LABEL_FONT, 28)
        small = ImageFont.truetype(FONT_PATH, 14)
    except OSError:
        big = small = ImageFont.load_default()
    cache: dict = {}
    left, avail = 10, width - 20
    rows, row, used = [], [], 0
    for s in sets:
        first = True
        for c in s["cells"]:
            if not (drafts or c.get("ruled")):
                continue
            im, foot = cell_image(c, root, cache)
            src = f"{c['ref']} l{c['line']}" + (f" · {c['note']}" if c["note"] else "")
            # The draft mark rides on the tag line, so a draft is as wide as the
            # ruled cell it would become and `ocr key` shows the real packing.
            tag = " ".join(t for t in (f"set {s['id']}" if first else "",
                                       "" if c.get("ruled") else "DRAFT") if t)
            w = max(im.width * zoom, round(small.getlength(src)),
                    round(small.getlength(tag)), round(big.getlength(c["glyph"])))
            gap = SET_GAP if first and row else CELL_GAP
            if row and used + gap + w > avail:
                rows.append(row)
                row, used, gap = [], 0, 0
            row.append({"c": c, "im": im, "foot": foot, "w": w, "gap": gap,
                        "src": src, "tag": tag})
            used += gap + w
            first = False
    if row:
        rows.append(row)
    if not rows:
        return None
    # A row's band: from the highest ink above any cell's foot to the lowest below.
    bands = []
    for r in rows:
        ups, downs = [0], [0]
        for e in r:
            ink = _ink_rows(e["im"])
            if ink:
                ups.append(e["foot"] - ink[0])
                downs.append(ink[1] - e["foot"])
        bands.append((max(ups) + 2, max(downs) + 2))
    title_h = 26
    heights = [CELL_HEAD + (u + d) * zoom for u, d in bands]
    sheet = Image.new("L", (width, title_h + sum(h + GUTTER for h in heights)), 255)
    draw = ImageDraw.Draw(sheet)
    draw.line([(0, 1), (width, 1)], fill=0, width=3)
    draw.text((left, 6), note or f"KEY at {zoom}x — the face's own print, cut from "
              "ratified lines. Other sets: `ocr zoom --key ID` (`ocr key` lists them)",
              fill=0, font=small)
    y = title_h
    for r, (up, down), h in zip(rows, bands, heights, strict=True):
        x = left
        for e in r:
            x += e["gap"]
            if e["gap"] == SET_GAP:
                draw.line([(x - SET_GAP // 2, y), (x - SET_GAP // 2, y + h)],
                          fill=170, width=1)
            draw.text((x, y), e["tag"], fill=0, font=small)
            draw.text((x, y + 14), e["c"]["glyph"], fill=0, font=big)
            draw.text((x, y + 48), e["src"], fill=0 if e["c"].get("ruled") else 110,
                      font=small)
            im, foot = e["im"], e["foot"]
            band = Image.new("L", (im.width, up + down), 255)
            band.paste(im, (0, up - foot))
            sheet.paste(band.resize((band.width * zoom, band.height * zoom),
                                    Image.Resampling.NEAREST), (x, y + CELL_HEAD))
            x += e["w"]
        y += h + GUTTER
    return sheet


def footer(root: Path, zoom: int, width: int, wanted: list[str] | None):
    """What `ocr zoom` attaches under each sheet: the ruled cells of `wanted` sets.

    `wanted=None` is the key's `default`. None when the text has no key or
    nothing ruled.
    """
    key = load(root)
    if key is None:
        return None
    return strip(root, zoom, width, choose(key, key["default"] if wanted is None
                                           else wanted))


def ruler(ref: str, line: int, root: Path, zoom: int, width: int):
    """One ratified line with ticks in ALTO coordinates, to read a cell's `x` off.

    Ticks every 10 units, numbered every 50, in a band above the ink. Wraps into rows of
    `width` so the scale is `zoom` as delivered, like a zoom sheet.
    """
    from PIL import Image, ImageDraw, ImageFont

    from .figures import FONT_PATH, GUTTER
    from .lines import line_box
    cache: dict = {}
    recs, img, sx, sy = _page(ref, root, cache)
    rec = recs.get(line)
    if rec is None:
        raise GlyphKeyError(f"{ref} l{line}: no such line in {GT_STORE}/")
    box = line_box(rec, sx, sy, img.size, dpi(root))
    if box is None:
        raise GlyphKeyError(f"{ref} l{line}: the line has no usable geometry")
    crop = img.crop(box).convert("L")
    crop = crop.resize((crop.width * zoom, crop.height * zoom), Image.Resampling.NEAREST)
    try:
        font = ImageFont.truetype(FONT_PATH, 16)
    except OSError:
        font = ImageFont.load_default()
    scale_h = 30
    per = width - 20
    pieces = [crop.crop((x, 0, min(crop.width, x + per), crop.height))
              for x in range(0, crop.width, per)]
    out = Image.new("L", (width, sum(p.height + scale_h + GUTTER for p in pieces)), 255)
    draw = ImageDraw.Draw(out)
    y = 0
    for k, p in enumerate(pieces):
        out.paste(p, (10, y + scale_h))
        left = k * per                       # display px into the line crop
        first = int((box[0] + left / zoom) / sx) // 10 * 10
        for u in range(first, int((box[0] + (left + p.width) / zoom) / sx) + 1, 10):
            dx = round((u * sx - box[0]) * zoom) - left
            if 0 <= dx <= p.width:
                tall = u % 50 == 0
                # In the band above the ink only: a tick drawn across the line
                # would be a stroke the print does not have.
                draw.line([(10 + dx, y + scale_h - (12 if tall else 5)),
                           (10 + dx, y + scale_h - 1)], fill=0, width=1)
                if tall:
                    draw.text((12 + dx, y), str(u), fill=0, font=font)
        y += p.height + scale_h + GUTTER
    return out, rec
