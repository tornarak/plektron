"""One word cut out of its line, to be looked at again.

`write_pairs` sets a doubtful word over the known one it is nearly, each off its own page, at
one scale. `write_blind` cuts the words a reader kept, for a second reader who is told
nothing (`reading blind`). What that reader reads stays on the line (`second`, by place).

A box is a line's, so **where a word stands on it is found by the gaps in the print**
(`words_at`). A letter's share of the line is off by 40 to 110 px of a strip 335 wide, which
is a letter or two of the word; it serves where the gaps do not tell, on a wider strip.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

from .keying import rules
from .lines import (
    ZOOM_CLIENT_W,
    ZOOM_MAX,
    line_crops,
    zoom_window,
)
from .paths import blind_dir, proposal_path, zoom_dir
from .proposal_check import _value, _write_json, key_order
from .refs import norm_ref

#: Words an issue may ask about and still be one look at one strip.
WORDS = 3
#: Places one reader is sent to, over however many pages.
A_READER = 25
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


def _whole(text: str, form: str) -> str:
    """The word standing there with whatever it is hyphened to, as the strip shows it."""
    at, form = printed(text, form)
    text = _nfd(text)
    if at < 0 or " " in form or "-" not in (text[at - 1:at], text[at + len(form):][:1]):
        return form
    return next(w for w in re.finditer(r"\S+", text) if w.end() > at).group()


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


def store_of(ref: str, root: Path) -> str:
    """The lines the page is boxed by: its text's, else the machine's."""
    from .readings import text_source
    p = text_source(ref, root)[0]
    return str(p.parent.relative_to(root)) if p.exists() else "mz/ocr"


def _letters(s: str) -> int:
    return sum(1 for c in _nfd(s) if not unicodedata.combining(c))


def inked(img):
    """The columns with ink in the body of the line's letters: the lines above and below reach
    into the box. A speck standing off either end is not the line's."""
    import numpy as np
    ink = np.asarray(img.convert("L")) < 128
    xs = np.flatnonzero(ink[int(img.height * .25):int(img.height * .8)].any(axis=0))
    runs = np.split(xs, np.flatnonzero(np.diff(xs) > 1) + 1)
    while len(runs) > 1 and len(runs[0]) < 4:
        runs.pop(0)
    while len(runs) > 1 and len(runs[-1]) < 4:
        runs.pop()
    return np.concatenate(runs)


def words_at(img, text: str) -> list[tuple[int, int]] | None:
    """The columns each word of the line stands on: its widest gaps, one fewer than its words.
    None where a word comes out too wide or too narrow for its letters, so the gaps are not
    between words (19 lines in 20 pass, 2026-12)."""
    import numpy as np
    words = text.split()
    xs = inked(img)
    if not words or len(xs) < len(words):
        return None
    gaps = np.diff(xs)
    cuts = np.sort(np.argsort(-gaps, kind="stable")[:len(words) - 1])
    if len(cuts) and gaps[cuts].min() < 3:
        return None
    at = [(int(a), int(b) + 1) for a, b in zip([xs[0], *xs[cuts + 1]], [*xs[cuts], xs[-1]],
                                               strict=True)]
    letter = sum(b - a for a, b in at) / sum(map(_letters, words))
    if any(not .5 * letter <= (b - a) / _letters(w) <= 1.7 * letter
           for (a, b), w in zip(at, words, strict=True) if _letters(w) > 1):
        return None
    return at


def word_at(img, text: str, form: str) -> tuple[int, int] | None:
    """The columns the word itself stands on, or None where the gaps do not tell."""
    at, form = printed(text, form)
    places = words_at(img, _nfd(text)) if at >= 0 else None
    if not places:
        return None
    first = len(_nfd(text)[:at + 1].split()) - 1
    return places[first][0], places[first + len(form.split()) - 1][1]


def middle(img, text: str, form: str, window: int) -> tuple[int, int]:
    """The columns to show of a line: `window` round the word, or the word whole where it is
    wider, and no other word cut."""
    import numpy as np
    full = img.width
    at = word_at(img, text, form)
    if at:
        lo, hi = at
        a, b = min(lo, (lo + hi - window) // 2), max(hi, (lo + hi + window) // 2)
        places = words_at(img, _nfd(text))
        shown = [w for w in places if a <= w[0] and w[1] <= b]
        before = max((w[1] for w in places if w[1] <= shown[0][0]), default=0)
        after = min((w[0] for w in places if w[0] >= shown[-1][1]), default=full)
        return (before + shown[0][0]) // 2, (shown[-1][1] + after + 1) // 2
    xs = inked(img)
    start, end = (int(xs[0]), int(xs[-1])) if len(xs) else (0, full)
    lo, hi = (start + (end - start) * x // 100 for x in span(text, form))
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
    together, so it is at one scale: the largest at which its longest word fits, and the
    widest strip where one cannot be placed."""
    from PIL import Image
    pages: dict[str, dict[str, tuple]] = {}
    out = []
    for cuts in groups:
        got = []
        for label, ref, line, text, form in cuts:
            if ref not in pages:
                boxes: list = []
                pages[ref] = {str(rec["index"]): (img, boxes[-1]) for rec, img in
                              line_crops(ref, root, store_of(ref, root), drawn=boxes)}
            if line in pages[ref]:
                got.append((label, ref, *pages[ref][line], text, form))
        words = [word_at(img, text, form) for *_, img, _, text, form in got]
        need = max((w[1] - w[0] for w in words if w), default=0)
        zoom = next((z for z in STEPS if all(words) and
                     need * 1.1 <= zoom_window(z, ZOOM_CLIENT_W)), STEPS[-1])
        for label, ref, img, (n, x0, y0, _x1, y1), text, form in got:
            a, b = middle(img, text, form, zoom_window(zoom, ZOOM_CLIENT_W))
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
    """Did the second reader read this word? Case aside, a prose ending with it, and which
    of two alphabets a letter they share was typed in, which no picture shows."""
    from .detectors import EDGE_PUNCT
    from .keying import rules
    from .marks import stemmer
    from .proposal_check import TERMINAL_PUNCTUATION
    shared = {ord(k): v for rule in rules(root).script_folds.values()
              for k, v in rule["pairs"].items()}
    form, read = (_nfd(x).translate(shared).casefold() for x in (form, read))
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
    from .judgements import unpacked
    out = []
    lines = json.loads(proposal_path(ref, root).read_text(encoding="utf-8")).get("lines", {})
    unpacked(lines)
    for i, rec in sorted(lines.items(), key=key_order):
        text = rec.get("text") or ""
        for form, why in {**(rec.get("as_printed") or {}), **(rec.get("doubt") or {})}.items():
            at = place(i, text, form)
            second = (rec.get("second") or {}).get(at.split("@")[1])
            read = _stressed(second["read"]) if second else ""
            out.append({"ref": norm_ref(ref), "line": i, "place": at, "form": form, "why": why,
                        "second": read,
                        "agrees": _same(_whole(text, form), read, root) if second else None})
    return out


def raised(ref: str, root: Path) -> list[dict]:
    """Every place on a finished page where an open issue says something of how a few words are
    printed, with what a second reader read there. A caption has no line to cut, and a longer
    passage is no single look: whoever settles those opens the scan."""
    from . import issues as I
    from .doubts import page_line
    out = []
    for x in I.listed(root, {norm_ref(ref)}, (I.OPEN,)):
        if x["on"] != "words" or x["kind"] not in I.PRINTED:
            continue
        at, form = I.asked(root, x) or (None, "")
        if at is None or not isinstance(at.index, int) or len(form.split()) > WORDS:
            continue
        text = page_line(at.ref, at.index, root).get("text") or ""
        if printed(text, form)[0] < 0:
            form = form.split()[0]
        if printed(text, form)[0] >= 0:
            out.append({"id": x["id"], "ref": at.ref, "line": str(at.index),
                        "place": place(str(at.index), text, form), "form": form,
                        "text": text, "second": I.second(x)})
    return out


def _stressed(read: str) -> str:
    """A prime typed after a letter is the stress mark: no picture tells one from the other."""
    return re.sub("(?<=[^\\W\\d_])([\u0300-\u036f]*)\u2032", "\\1\u02ca", _nfd(read))


def _as_seen(read: str, root: Path) -> str:
    if re.search(r"\{(?!\?)", read):
        raise ValueError("write what the picture shows: a `{key}` is a word the book has, "
                         "and this reading may not lean on one. `{?key}` spells one out")
    kr = rules(root)            # a codepoint no file may hold is a slip of the hand, not a reading
    for slip in kr.tier1_traps.keys() & kr.lookalike_chars.keys():
        read = read.replace(slip, kr.tier1_traps[slip])
    return _value(_stressed(read), "text", root)[0]


def record(ref: str, root: Path, at: str, read: str, by: str) -> None:
    """Keep what a second reader read at a place: under each issue that asked, or beside the
    line of the proposal and apart from it."""
    from . import issues as I
    asked = [w["id"] for w in raised(ref, root) if w["place"] == at and not w["second"]]
    if not asked and at not in {w["place"] for w in kept(ref, root)}:
        raise ValueError(f"{norm_ref(ref)} {at}: no word there is waiting for a second reader")
    read = _as_seen(read, root)
    for id_ in asked:
        I.reply(root, id_, I.SECOND + read, by)
    if asked:
        return
    line, where = at.split("@")
    path = proposal_path(ref, root)
    # Read and written under one lock: an agent sends its 25 answers at once, and of two that
    # each read the file before the other wrote, the first would be lost.
    # On the blind folder, since the file itself is replaced at each write.
    blind_dir(ref, root).mkdir(parents=True, exist_ok=True)
    fd = os.open(blind_dir(ref, root), os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        src = path.read_text(encoding="utf-8")
        data = json.loads(src)
        rec = data["lines"][line]
        before = dict(rec.get("second") or {})
        rec["second"] = {**before, where: {"read": read, "by": by}}
        _write_json(path, data, src, {"by": "reading blind", "field": "second", "edits": [
            {"line": line, "from": before or None, "to": rec["second"]}]})
    finally:
        os.close(fd)


def prompt(ref: str, root: Path, words: list[dict], sheets: list[Path]) -> str:
    return prompts([(ref, words, sheets)], root)


def _names(sheets: list[Path]) -> str:
    """`strips-46f3.png, strips-46f3-b.png`, or of more `strips-46f3.png, and the same with -b -c
    before .png`."""
    first, *rest = [s.stem for s in sheets]
    if len(rest) < 2 or not all(r.startswith(first + "-") for r in rest):
        return ", ".join(s.name for s in sheets)
    return f"{first}.png, and the same with {' '.join(r.removeprefix(first) for r in rest)} before .png"


def prompts(pages: list[tuple[str, list[dict], list[Path]]], root: Path) -> str:
    """All a second reader is told: the pictures, the places on them, the characters the book
    is set in and the command to answer with. Never a word anyone has read there."""
    from .marks import handle_table
    letters = " ".join(f"{'◌' * bool(unicodedata.combining(c))}{c}={t}"
                       for c, t in handle_table(root).tokens.items())
    refs = [norm_ref(ref) for ref, *_ in pages]
    one = refs[0] if len(refs) == 1 else "REF"
    places = [" ".join(dict.fromkeys(w["place"] for w in words)) for _, words, _ in pages]
    # The folder once, and a name's shared part: a coordinator types each prompt out, and the
    # paths were most of it.
    folder = blind_dir(refs[0], root)
    if len(pages) == 1:
        asked = [f"Page {one}, root {root}. Its pictures are in {folder}/: {_names(pages[0][2])}",
                 f"Places: {places[0]}"]
    else:
        asked = [f"Root {root}. A page's pictures are in {str(folder).replace(refs[0], 'REF')}/. "
                 "Each line is a page's REF, the pictures to look at, and after the bar the places "
                 "on them:",
                 *(f"{r}: {_names(sheets)} | {at}"
                   for r, (_, _, sheets), at in zip(refs, pages, places, strict=True))]
    return "\n".join([
        *asked,
        f"Letters and marks this book uses, each with its key spelling: {letters}",
        f"Answer each place: uv run harness reading blind {one} PLACE "
        f"--value 'WHAT YOU READ' --by model:NAME --root {root}",
        "NAME is the model you are."])


def write_blind(ref: str, root: Path, words: list[dict]) -> tuple[list[Path], dict]:
    """The strips a second reader is shown, labelled by place alone, the glyph key under
    them. Lines are cut by the text the first reader wrote, which the picture does not say."""
    from . import glyph_key
    lines = {} if all("text" in w for w in words) else json.loads(
        proposal_path(ref, root).read_text(encoding="utf-8"))["lines"]
    once = {w["place"]: w for w in words}.values()
    cut = _cut([[(w["place"], ref, w["line"], w["text"] if "text" in w
                  else lines[w["line"]]["text"], w["form"])] for w in once], root)
    sheets = _sheet(cut, blind_dir(ref, root), "strips", "harness reading blind",
                    glyph_key.footer(root, 2, ZOOM_CLIENT_W, None))
    return sheets, {"images": len(sheets), "boxes": [box for *_, box in cut],
                    "labels": [label for label, *_ in cut]}
