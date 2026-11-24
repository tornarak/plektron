"""The glyph key: editor-ruled crops of the face's confusable letters.

What is tested is mostly the **firewall**: a cell reaches a zoom sheet only once
it carries `ruled`, and the loader refuses a cell its ratified line does not bear
out. Then the geometry a reader leans on — the key fits the sheet's width and
its height comes out of the sheet's budget rather than on top of it, so the
capacity line `ocr zoom` prints stays true.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_scan

from harness import glyph_key as G
from harness.cli import main as cli_main
from harness.figures import compose_sheets
from harness.lines import ZOOM_SHEET_H, write_line_zoom, zoom_capacity

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
REF = "1-150"
#: Line i's box: x 700..2100, y 600+i*100 .. +60. Type inked as an x-height band
#: (dense) with a thin descender under it (sparse), so the baseline is the band's
#: foot whatever the box says.
LINES = {0: "ӄаӈ кын", 1: "тыł lо́"}


def _ink(i: int):
    y = 600 + i * 100
    body = tuple((x, y + 20, x + 30, y + 50) for x in range(720, 2080, 50))
    hook = ((1000, y + 50, 1004, y + 70),)
    return body + hook


def _page(root: Path, store: str = "gt/ocr") -> None:
    write_scan(root, REF, ink=_ink(0) + _ink(1))
    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="700" VPOS="{600 + i * 100}" WIDTH="1400" '
        f'HEIGHT="60"><String CONTENT="{t}" HPOS="700" VPOS="{600 + i * 100}" '
        'WIDTH="1400" HEIGHT="60"/></TextLine>'
        for i, t in LINES.items())
    p = root / store / f"chukchi-{REF}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        '<PrintSpace HPOS="400" VPOS="400" WIDTH="2000" HEIGHT="3000">'
        f'<TextBlock ID="b1">{lines}</TextBlock></PrintSpace></Page></Layout></alto>',
        encoding="utf-8")


def _key(root: Path, cells: list[dict] | None = None, **doc) -> Path:
    cells = cells if cells is not None else [
        {"glyph": "ӄ", "ref": REF, "line": 0, "x": [720, 760], "ruled": "the editor"},
        {"glyph": "к", "ref": REF, "line": 0, "x": [900, 940]},
    ]
    body = {"default": ["q"], "sets": [{"id": "q", "label": "ӄ к", "cells": cells}],
            **doc}
    p = root / G.KEY
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return p


def test_a_text_without_a_key_has_none(tmp_path):
    assert G.load(tmp_path) is None
    assert G.footer(tmp_path, 2, 1450, None) is None


@pytest.mark.parametrize("change, says", [
    ({"sets": [{"id": "q", "cells": [{"glyph": "ӄ", "ref": REF, "line": 0,
                                       "x": [9, 1]}]}]}, "x0 < x1"),
    ({"sets": [{"id": "q", "cells": [{"glyph": "ӄ", "ref": REF, "line": 0,
                                       "x": [1, 9]}]},
               {"id": "q", "cells": [{"glyph": "к", "ref": REF, "line": 0,
                                       "x": [1, 9]}]}]}, "twice"),
    ({"default": ["nope"]}, "default"),
])
def test_the_loader_refuses_a_malformed_key(tmp_path, change, says):
    _key(tmp_path, **change)
    with pytest.raises(G.GlyphKeyError, match=says):
        G.load(tmp_path)


@pytest.mark.parametrize("cell, says", [
    ({"glyph": "ђ", "ref": REF, "line": 0, "x": [720, 760]}, "does not contain"),
    ({"glyph": "ӄ", "ref": REF, "line": 7, "x": [720, 760]}, "no such line"),
    ({"glyph": "ӄ", "ref": REF, "line": 0, "x": [100, 160]}, "outside the line"),
])
def test_a_cell_the_ratified_line_does_not_bear_out_is_refused(tmp_path, cell, says):
    """The witness is the line in gt/ocr/: the letter must be on it, and the crop
    inside it. It cannot say the crop holds *that* occurrence — the editor's look
    at `ocr key` does."""
    _page(tmp_path)
    _key(tmp_path, [{**cell, "ruled": "the editor"}])
    with pytest.raises(G.GlyphKeyError, match=says):
        G.footer(tmp_path, 2, 1450, None)


def test_only_a_ratified_page_is_a_key(tmp_path):
    _page(tmp_path, store="mz/ocr")
    _key(tmp_path)
    with pytest.raises(G.GlyphKeyError, match="not in gt/ocr"):
        G.footer(tmp_path, 2, 1450, None)


def test_a_draft_reaches_no_sheet_but_ocr_key_shows_it(tmp_path):
    _page(tmp_path)
    _key(tmp_path, [{"glyph": "к", "ref": REF, "line": 0, "x": [900, 940]}])
    assert G.footer(tmp_path, 2, 1450, None) is None
    key = G.load(tmp_path)
    shown = G.strip(tmp_path, 2, 1450, G.choose(key, None), drafts=True)
    assert shown is not None and shown.width == 1450


def test_the_baseline_is_the_foot_of_the_dense_band_not_of_the_hook(tmp_path):
    """Box bottom is y=660 and the hook runs to 670: the baseline is under the
    band's last row, 650 (the fixture's rectangles are inclusive), measured off
    the ink."""
    _page(tmp_path)
    _key(tmp_path)
    c = G.load(tmp_path)["sets"][0]["cells"][0]
    _, foot = G.cell_image(c, tmp_path)
    top = 600 - 10                      # VPOS - PAD_TOP
    assert foot == 651 - top


def test_the_footer_is_one_sheet_wide_and_paid_from_the_height_budget(tmp_path):
    _page(tmp_path)
    _key(tmp_path)
    foot = G.footer(tmp_path, 2, 1450, None)
    assert foot is not None and foot.width == 1450
    out = tmp_path / "zoom"
    rows = write_line_zoom(REF, out, only=None, zoom=2, root=tmp_path,
                           store="gt/ocr", footer=foot, sheet_h=ZOOM_SHEET_H)
    from PIL import Image
    for r in rows:
        with Image.open(r["sheet"]) as im:
            assert im.height <= ZOOM_SHEET_H
            # The key is the sheet's last band: its rule spans the full width.
            assert im.getpixel((5, im.height - foot.height + 1)) == 0


def test_compose_sheets_packs_fewer_strips_when_a_footer_takes_room(tmp_path):
    from PIL import Image
    strips = [(f"{i}.0", Image.new("L", (1000, 300), 255)) for i in range(4)]
    _, bare = compose_sheets(strips, tmp_path / "a", per_sheet=9, sheet_w=1450,
                             max_h=1300)
    _, keyed = compose_sheets(strips, tmp_path / "b", per_sheet=9, sheet_w=1450,
                              max_h=1300, footer=Image.new("L", (1450, 400), 255))
    assert len(bare) == 1 and len(keyed) == 2


def test_capacity_subtracts_the_key(tmp_path):
    widths, heights = [1400] * 10, [60] * 10
    bare = {r["zoom"]: r["points_per_sheet"] for r in zoom_capacity(widths, heights)}
    keyed = {r["zoom"]: r["points_per_sheet"]
             for r in zoom_capacity(widths, heights, footer_h={2: 700})}
    assert keyed[2] < bare[2] and keyed[4] == bare[4]


def test_ocr_key_and_the_zoom_footer_through_the_cli(tmp_path, capsys):
    _page(tmp_path)
    _page(tmp_path, store="mz/ocr")
    _key(tmp_path)
    assert cli_main(["ocr", "key", "--root", str(tmp_path), "--json"]) == 0
    assert (tmp_path / G.KEY_DIR / "key2.png").exists()
    assert cli_main(["ocr", "key", "--root", str(tmp_path), "--ruler", REF, "0",
                     "--json"]) == 0
    assert (tmp_path / G.KEY_DIR / f"ruler-{REF}-l0.png").exists()
    assert cli_main(["ocr", "key", "--root", str(tmp_path), "--set", "zz"]) == 2
    # 4x carries no key unless a set is named, and says which sets there are.
    capsys.readouterr()
    assert cli_main(["ocr", "zoom", REF, "0@10", "--root", str(tmp_path),
                     "--zoom", "4", "--reason", "t", "--json"]) == 0
    assert "--key q" in capsys.readouterr().err
    assert cli_main(["ocr", "zoom", REF, "0@10", "--root", str(tmp_path),
                     "--zoom", "4", "--key", "q", "--reason", "t", "--json"]) == 0
    assert "No key on this sheet" not in capsys.readouterr().err
