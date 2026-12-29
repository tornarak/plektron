"""An image a reader was shown, drawn again from the log of the call that made it.

The images of a page go once its reading is in the text (`reading accept`), and the log
(`calls`) stays, tracked: it keeps each crop's rectangle on the raster, so the picture comes
back the same after the line boxes and the text have moved on.

A call logged before the rectangles were (`boxes`) is drawn off today's lines instead, and
says so: `exact` is False.
"""
from __future__ import annotations

from pathlib import Path

from . import glyph_key, lines, strips
from .calls import read_calls
from .paths import redrawn_dir
from .refs import norm_ref


def redraw(ref: str, root: Path, wanted: set[int] | None = None) -> list[dict]:
    """Draw the page's logged calls, those numbered in `wanted` or all of them, each into a
    directory of its own under `review/PP-NNN/redrawn/`: `{n, action, images, exact}`."""
    ref, calls = norm_ref(ref), read_calls(ref, root)
    if gone := sorted((wanted or set()) - set(range(1, len(calls) + 1))):
        raise ValueError(f"{ref}: no call {', '.join(map(str, gone))}: the log holds "
                         f"{len(calls)}")
    out = []
    for n, call in enumerate(calls, start=1):
        if wanted and n not in wanted:
            continue
        action = call.get("action", "")
        where = redrawn_dir(ref, root) / f"{n:03d}-{action}"
        where.mkdir(parents=True, exist_ok=True)
        for old in where.glob("*.png"):
            old.unlink()
        if action not in _DRAW:
            raise ValueError(f"{ref}: call {n} is `{action}`, which nothing here draws")
        _DRAW[action](ref, root, call, where)
        out.append({"ref": ref, "n": n, "action": action, "exact": "boxes" in call,
                    "images": " ".join(str(p) for p in sorted(where.glob("*.png")))})
    return out


def _store(ref: str, root: Path, call: dict) -> str:
    return call.get("store") or strips.store_of(ref, root)


def _zoom(ref: str, root: Path, call: dict, where: Path) -> None:
    zoom = call.get("zoom", lines.ZOOM)
    wide = call.get("client_w", lines.ZOOM_CLIENT_W)
    foot = glyph_key.footer(root, zoom, wide, call["key"]) if call.get("key") else None
    spec = call.get("only", "all")
    lines.write_line_zoom(
        ref, where, only=None if spec == "all" else lines.parse_spans(spec), zoom=zoom,
        window=call.get("window"), overlap=call.get("overlap", lines.ZOOM_OVERLAP),
        sheet_h=call.get("sheet_h", lines.ZOOM_SHEET_H), client_w=wide, root=root,
        store=_store(ref, root, call), smooth=call.get("smooth", False), footer=foot,
        given=call.get("boxes"))


def _sheets(ref: str, root: Path, call: dict, where: Path) -> None:
    spec = call.get("only", "all")
    lines.write_line_sheets(
        ref, where, root, _store(ref, root, call), per_sheet=call.get("per_sheet", 8),
        sheet_h=call.get("sheet_h", lines.LINE_SHEET_H),
        only=None if spec == "all" else lines.parse_selection(spec), given=call.get("boxes"))


def _numbered(ref: str, root: Path, call: dict, where: Path) -> None:
    store = call.get("zones")
    lines.write_numbered_page(
        ref, where / "numbered.png", root, _store(ref, root, call),
        gutter=call.get("gutter", lines.NUMBER_GUTTER),
        font_size=call.get("font_size", lines.NUMBER_FONT),
        zones=lines.zone_brackets(ref, root, store) if store else None,
        zone_store=store or "", given=call.get("boxes"))


def _words(ref: str, root: Path, call: dict, where: Path) -> None:
    if "boxes" not in call:
        raise ValueError(f"{ref}: a `{call['action']}` call whose log holds no boxes: which "
                         "words it showed is not recorded")
    foot = (glyph_key.footer(root, 2, lines.ZOOM_CLIENT_W, None)
            if call["action"] == "blind" else None)
    strips.write_given(ref, root, call["boxes"], call.get("labels"), where, foot)


def _crops(ref: str, root: Path, call: dict, where: Path) -> None:
    lines.write_line_crops(ref, where, root, _store(ref, root, call))


_DRAW = {"zoom": _zoom, "sheets": _sheets, "numbered": _numbered, "crops": _crops,
         "pairs": _words, "blind": _words}
