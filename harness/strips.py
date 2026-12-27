"""One word cut out of its line, to be looked at again.

`write_pairs` sets a doubtful word over the known one it is nearly, each off its own page, at
one scale. `write_blind` cuts the words a reader kept, for a second reader who is told
nothing (`reading blind`). What that reader reads stays on the line (`second`, by place).

**Where a word stands on its line is estimated from the text**, a letter's share of the
line, since a box is a line's: the cut is as wide as the sheet, so the word is in it.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from .lines import (
    ZOOM_CLIENT_W,
    ZOOM_MAX,
    line_crops,
    zoom_window,
)
from .paths import blind_dir, proposal_path, zoom_dir
from .proposal_check import _value, _write_json, key_order
from .refs import norm_ref

#: A word at the ceiling: the question is a letter or a mark. A long one takes 2x whole.
STEPS = (ZOOM_MAX, 2)


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def printed(text: str, form: str) -> tuple[int, str]:
    """Where the word starts on the line, and what of it stands there: all of it, or its
    first letters where the line breaks it off. `(-1, form)` where the line has neither."""
    text, form = _nfd(text), _nfd(form)
    at = text.casefold().find(form.casefold())
    if at >= 0:
        return at, form
    last = text.split()[-1].rstrip("-") if text.endswith("-") else ""
    if last and form.casefold().startswith(last.casefold()):
        return text.rindex(last), last
    return -1, form


def span(text: str, form: str) -> tuple[int, int]:
    """The share of the line, in percent, that the word takes up."""
    def width(s: str) -> int:
        return sum(1 for c in s if not unicodedata.combining(c))
    text = _nfd(text)
    at, form = printed(text, form)
    full = max(1, width(text))
    lo = width(text[:max(0, at)])
    return 100 * lo // full, min(100, -(-100 * (lo + width(form)) // full))


def place(line: str, text: str, form: str) -> str:
    """`12@40`: the line and the word's middle, as `reading zoom` names a place."""
    lo, hi = span(text, form)
    return f"{line}@{(lo + hi) // 2}"


def _store(ref: str, root: Path) -> str:
    """The lines the page is boxed by: its text's, else the machine's."""
    from .readings import text_source
    p = text_source(ref, root)[0]
    return str(p.parent.relative_to(root)) if p.exists() else "mz/ocr"


def _middle(img, at: tuple[int, int], window: int) -> tuple[int, int]:
    """The columns to show of a line: `window` round the word, edges drawn in to white so
    that no letter is shown cut. A word wider than that is shown whole."""
    import numpy as np
    full = img.width
    lo, hi = full * at[0] // 100, full * at[1] // 100
    # A letter's share of the line is a guess: a fifth of a strip either side covers it.
    window = min(full, max(window, hi - lo + window // 5))
    a = min(max(0, (lo + hi - window) // 2), full - window)
    b = a + window
    white = ~(np.asarray(img.convert("L")) < 128).any(axis=0)
    near = window // 10
    if a > 0 and white[a:a + near].any():
        a += int(np.argmax(white[a:a + near]))
    if b < full and white[b - near:b].any():
        b -= int(np.argmax(white[b - near:b][::-1]))
    return a, b


def _cut(groups: list[list[tuple[str, str, str, str, str]]], root: Path) -> list[tuple]:
    """`(label, image, box)` for each `(label, ref, line, text, form)`. A group is looked at
    together, so it is at one scale: the largest at which its longest word fits."""
    from PIL import Image
    pages: dict[str, dict[str, tuple]] = {}
    out = []
    for cuts in groups:
        got = []
        for label, ref, line, text, form in cuts:
            if ref not in pages:
                boxes: list = []
                pages[ref] = {str(rec["index"]): (img, boxes[-1]) for rec, img in
                              line_crops(ref, root, _store(ref, root), drawn=boxes)}
            if line in pages[ref]:
                got.append((label, ref, *pages[ref][line], span(text, form)))
        need = max((img.width * (hi - lo) / 100 for *_, img, _, (lo, hi) in got), default=0)
        zoom = next((z for z in STEPS if need * 1.2 <= zoom_window(z, ZOOM_CLIENT_W)),
                    STEPS[-1])
        for label, ref, img, (n, x0, y0, _x1, y1), at in got:
            a, b = _middle(img, at, zoom_window(zoom, ZOOM_CLIENT_W))
            crop = img.crop((a, 0, b, img.height))
            out.append((label, crop.resize((crop.width * zoom, crop.height * zoom),
                                           Image.Resampling.NEAREST),
                        [ref, n, x0 + a, y0, x0 + b, y1, zoom]))
    return out


def _sheet(cut: list, out_dir: Path, prefix: str, step: str, footer) -> list[Path]:
    from .figures import _sheet_producer, compose_sheets
    if not cut:
        return []
    name = hashlib.sha256(repr([(c[0], c[2]) for c in cut]).encode()).hexdigest()[:8]
    sheets, _ = compose_sheets(
        [(label, img) for label, img, _ in cut], out_dir, per_sheet=len(cut),
        sheet_w=ZOOM_CLIENT_W, max_h=1600, footer=footer,
        name_for=lambda labels: f"{prefix}-{name}",
        producer=_sheet_producer(step, "one word a strip, magnified", {}))
    return sheets


def write_pairs(ref: str, root: Path, asked: list[dict]) -> tuple[list[Path], dict]:
    """The words `reading check` asks about, a new one over the known ones it is close to:
    the sheets, and what the image log keeps. A strip is labelled with this page's line, or the other's page."""
    groups = []
    for q in asked:
        group = [(q["line"], ref, q["line"], q["text"], q["form"])]
        near = {f["form"].casefold(): f for f in reversed(q.get("near", []))}    # one a spelling
        for f in list(reversed(near.values()))[:2]:
            seen = [x for x in f["lines"] if not x["line"].startswith("fig:")]
            if seen:
                x = min(seen, key=lambda x: (not x["confirmed"], x["ref"]))
                group.append((x["ref"], x["ref"], x["line"], x["text"], f["form"]))
        groups.append(group)
    cut = _cut(groups, root)
    sheets = _sheet(cut, zoom_dir(ref, root), "pairs", "harness reading check", None)
    return sheets, {"images": len(sheets), "boxes": [box for *_, box in cut],
                    "labels": [label for label, *_ in cut]}


def write_given(ref: str, root: Path, boxes: list, labels: list[str] | None, out_dir: Path,
                footer) -> list[Path]:
    """The strips of an earlier call, off the `boxes` and `labels` its log kept; with no
    labels kept, each has its line, or the other page it is from."""
    from PIL import Image

    from .lines import given_crops
    labels, cut = labels or [str(b[1]) if b[0] == ref else b[0] for b in boxes], []
    for label, (page, n, x0, y0, x1, y1, zoom) in zip(labels, boxes, strict=True):
        (_, crop), = given_crops(page, root, "scans", [[n, x0, y0, x1, y1]])
        cut.append((label, crop.resize(
            (crop.width * zoom, crop.height * zoom), Image.Resampling.NEAREST),
            [page, n, x0, y0, x1, y1, zoom]))
    return _sheet(cut, out_dir, "words", "harness reading calls", footer)


def _same(form: str, read: str, root: Path) -> bool:
    """Did the second reader read this word? Case aside, and a prose ending with it."""
    from .detectors import EDGE_PUNCT
    from .marks import stemmer
    from .proposal_check import TERMINAL_PUNCTUATION
    form, read = _nfd(form).casefold(), _nfd(read).casefold()
    if " " in form or form[-1:] in TERMINAL_PUNCTUATION:    # the mark is what was asked
        return form in read
    cut = stemmer(root)
    words = {w.strip(EDGE_PUNCT) for w in read.split()}
    return form.strip(EDGE_PUNCT) in words | {cut(w) for w in words}


def kept(ref: str, root: Path) -> list[dict]:
    """Every word the page's reader is not sure of (`doubt`) or says is meant as printed
    (`as_printed`), with what they said of it as `why`, where it stands, and what a second
    reader made of it: `agrees` is None until one has looked."""
    if not proposal_path(ref, root).exists():
        return []
    out = []
    for i, rec in sorted(json.loads(proposal_path(ref, root).read_text(
            encoding="utf-8")).get("lines", {}).items(), key=key_order):
        text = rec.get("text") or ""
        for form, why in {**(rec.get("as_printed") or {}), **(rec.get("doubt") or {})}.items():
            at = place(i, text, form)
            second = (rec.get("second") or {}).get(at.split("@")[1])
            out.append({"ref": norm_ref(ref), "line": i, "place": at, "form": form, "why": why,
                        "second": second["read"] if second else "",
                        "agrees": _same(printed(text, form)[1], second["read"], root)
                        if second else None})
    return out


def record(ref: str, root: Path, at: str, read: str, by: str) -> None:
    """Keep what a second reader read at a place, beside the line and apart from it."""
    if at not in {w["place"] for w in kept(ref, root)}:
        raise ValueError(f"{norm_ref(ref)} {at}: no word there is waiting for a second reader")
    if re.search(r"\{(?!\?)", read):
        raise ValueError("write what the picture shows: a `{key}` is a word the book has, "
                         "and this reading may not lean on one. `{?key}` spells one out")
    line, where = at.split("@")
    read, _ = _value(read, "text", root)
    path = proposal_path(ref, root)
    src = path.read_text(encoding="utf-8")
    data = json.loads(src)
    rec = data["lines"][line]
    before = dict(rec.get("second") or {})
    rec["second"] = {**before, where: {"read": read, "by": by}}
    _write_json(path, data, src, {"by": "reading blind", "field": "second", "edits": [
        {"line": line, "from": before or None, "to": rec["second"]}]})


def prompt(ref: str, root: Path, words: list[dict], sheets: list[Path]) -> str:
    """All a second reader is told: the pictures, the places on them, the characters the book
    is set in and the command to answer with. Never a word anyone has read there."""
    from .marks import handle_table
    letters = " ".join(f"{'◌' * bool(unicodedata.combining(c))}{c}={t}"
                       for c, t in handle_table(root).tokens.items())
    return "\n".join([
        f"Page {norm_ref(ref)}, root {root}. Look at: " + ", ".join(map(str, sheets)),
        "Places: " + " ".join(w["place"] for w in words),
        f"Letters and marks this book uses, each with its key spelling: {letters}",
        f"Answer each place: uv run harness reading blind {norm_ref(ref)} PLACE "
        f"--value 'WHAT YOU READ' --by model:NAME --root {root}"])


def write_blind(ref: str, root: Path, words: list[dict]) -> tuple[list[Path], dict]:
    """The strips a second reader is shown, labelled by place alone, the glyph key under
    them. Lines are cut by the text the first reader wrote, which the picture does not say."""
    from . import glyph_key
    lines = json.loads(proposal_path(ref, root).read_text(encoding="utf-8"))["lines"]
    cut = _cut([[(w["place"], ref, w["line"], lines[w["line"]]["text"], w["form"])]
                for w in words], root)
    sheets = _sheet(cut, blind_dir(ref, root), "strips", "harness reading blind",
                    glyph_key.footer(root, 2, ZOOM_CLIENT_W, None))
    return sheets, {"images": len(sheets), "boxes": [box for *_, box in cut],
                    "labels": [label for label, *_ in cut]}
