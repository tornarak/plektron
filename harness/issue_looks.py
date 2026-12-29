"""What an issue is about, cut from the scan: the line its words are printed on with those words
marked, or its picture with what stands round it. The reading view shows one with each issue
(`web/issues.py`), and `sheet` lays several out on one image, each under its number and over what
it says and should say, for a coordinator to look at before asking the editor (`issue edit`).

**Nothing is drawn on the print.** The mark is a bar under the strip, where a comma or a dot that
is in question can be seen past it. A correction has the text under the print, word under word,
and under that the text as it would be, with only what differs coloured.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

from . import issues as I

#: How much of the line is shown, in pixels of the scan, and how many times enlarged.
WINDOW, ZOOM = 640, 2
#: Round a picture, so that what its box leaves out is seen; round a caption.
MARGIN, CLOSE = 140, 24
RED = (200, 0, 0)
BAR = 12


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def cut(root: Path, x: dict):
    """The issue's own piece of the scan, or None where it is on none: an entry, a whole page,
    a block of English, or words the page no longer says."""
    from .lines import raster_path
    root = Path(root)
    if x["on"] == "figure":
        ref, _, key = x["target"].partition("/")
        return _boxed(root, ref, key, MARGIN, True)
    if x["on"] != "words" or not raster_path(x["ref"], root).exists():
        return None
    if (got := I.asked(root, x)) is None:
        return None
    at, form = got
    now = _put_right(x) if _corrects(x) else None
    if isinstance(at.index, str):
        pic = _boxed(root, at.ref, at.index.removeprefix("fig:"), CLOSE, False)
        return pic if pic is None or now is None else _stacked(
            [pic, _rows(_paired(x["quote"], x["reads"]), None, pic.width)])
    if x["kind"] == "layout":
        return _lines(root, at.ref, at.index)
    return _words(root, at.ref, at.index, form, now)


def _boxed(root: Path, ref: str, key: str, margin: int, outline: bool):
    from PIL import Image, ImageDraw

    from .figures import page_zones, zone_suffix
    from .lines import raster_path
    box = next((z for z in page_zones(ref, root) if zone_suffix(z["id"]) == key), None)
    path = raster_path(ref, root)
    if box is None or not path.exists():
        return None
    img = Image.open(path).convert("RGB")
    x0, y0, wide, high = (round(box[k]) for k in ("hpos", "vpos", "width", "height"))
    x1, y1 = x0 + wide, y0 + high
    if outline:
        ImageDraw.Draw(img).rectangle((x0 - 5, y0 - 5, x1 + 5, y1 + 5), outline=RED, width=5)
    return img.crop((max(0, x0 - margin), max(0, y0 - margin),
                     min(img.width, x1 + margin), min(img.height, y1 + margin)))


def _crops(root: Path, ref: str) -> dict[int, tuple]:
    """`{index: (the line's crop, its box on the page)}`."""
    from .lines import line_crops
    from .strips import store_of
    boxes: list = []
    return {int(rec["index"]): (img, boxes[-1][1:]) for rec, img in
            line_crops(ref, root, store_of(ref, root), drawn=boxes)}


def _lines(root: Path, ref: str, line: int):
    """The line with the two above it and the one below, as wide as they are: whether it is set
    in, and whether the one before ends short. None from over a picture."""
    from PIL import Image

    from .lines import raster_path
    at = {n: b for n, (_, b) in _crops(root, ref).items()}
    if line not in at:
        return None
    boxes = [at[line]]
    for way in ((line - 1, line - 2), (line + 1,)):
        last = at[line]
        for n in way:
            if n not in at or abs(at[n][1] - last[1]) > 2 * (last[3] - last[1]):
                break
            last = at[n]
            boxes.append(last)
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return Image.open(raster_path(ref, root)).convert("RGB").crop(
        (min(x0), min(y0), max(x1), max(y1)))


def _corrects(x: dict) -> bool:
    """Whether it says what printed words should read, and not where they lead or belong."""
    return x["on"] == "words" and bool(x["reads"]) and x["kind"] in I.PRINTED


def _put_right(x: dict) -> str:
    """What the words in question would become."""
    _, head, tail = I.in_question(x)
    now = _nfd(x["reads"]).split()
    return " ".join(now[len(head.split()):len(now) - len(tail.split())])


def _words(root: Path, ref: str, line: int, form: str, now: str | None):
    """The words on their line, and what of them the next line has under it; under each the
    line's text, and as it would be with `now` in their place."""
    from .doubts import page_line
    crops, strips, left = _crops(root, ref), [], _nfd(form).split()
    new = left if now is None else now.split()
    for n in (line, line + 1):
        if not left or n not in crops:
            break
        text = _nfd(page_line(ref, n, root).get("text") or "")
        here = next((k for k in range(len(left), 0, -1) if " ".join(left[:k]) in text), 0)
        # Words come one for one but on the last line, which has whatever is left.
        some = new if here == len(left) else new[:here]
        strips.append(_marked(crops[n][0], text, " ".join(left[:here or 1]), bool(here),
                              " ".join(some) if now is not None and here else None))
        left, new = (left[here:], new[len(some):]) if here else ([], [])
    return _stacked(strips) if strips else None


def _stacked(strips: list):
    from PIL import Image
    out = Image.new("RGB", (max(s.width for s in strips), sum(s.height for s in strips)), "white")
    y = 0
    for s in strips:
        out.paste(s, (0, y))
        y += s.height
    return out


def _marked(img, text: str, form: str, sure: bool, now: str | None):
    from PIL import Image, ImageDraw

    from .strips import middle, span, word_at, words_at
    places = words_at(img, text) or _by_width(img, text)
    a, b = middle(img, text, form, min(WINDOW, img.width))
    at = word_at(img, text, form) if sure else None
    if at is None and sure and places:
        n = len(text[:text.index(form) + 1].split()) - 1
        at = places[n][0], places[n + len(form.split()) - 1][1]
    lo, hi = at or (img.width * p // 100 for p in span(text, form))
    strip = img.crop((a, 0, b, img.height)).convert("RGB")
    strip = strip.resize((strip.width * ZOOM, strip.height * ZOOM), Image.Resampling.NEAREST)
    out = Image.new("RGB", (strip.width, strip.height + 2 * BAR), "white")
    out.paste(strip, (0, 0))
    if sure:
        ImageDraw.Draw(out).rectangle(((lo - a) * ZOOM, strip.height, (hi - a) * ZOOM,
                                       strip.height + BAR), fill=RED)
    if now is None:
        return out
    words, first = text.split(), len(text[:text.index(form) + 1].split()) - 1
    many = len(form.split())
    whole = " ".join(words[first:first + many])         # with the stops that are not in question
    pairs = [(w, w) for w in words]
    pairs[first:first + many] = _paired(whole, whole.replace(form, now, 1))
    if not places:
        return _stacked([out, _rows(pairs[max(0, first - 2):first + many + 3], None, out.width)])
    ends = [*places[:first], *_shared(places[first:first + many], len(pairs) - len(words) + many),
            *places[first + many:]]
    shown = [(p, ((x0 - a) * ZOOM, (x1 - a) * ZOOM)) for p, (x0, x1) in
             zip(pairs, ends, strict=True) if x0 >= a and x1 <= b]
    return _stacked([out, _rows([p for p, _ in shown], [e for _, e in shown], out.width)])


def _by_width(img, text: str) -> list[tuple[int, int]] | None:
    """`strips.words_at` where the widest gaps are not all between words, a stop being set off or
    a space close: the cuts that leave each word nearest the width its letters have in type."""
    import numpy as np
    from PIL import Image, ImageDraw

    from .strips import inked
    words, xs = text.split(), inked(img)
    if len(words) < 2 or len(xs) < len(words):
        return None
    pen, font = ImageDraw.Draw(Image.new("RGB", (1, 1))), _font(40)
    want = np.array([pen.textlength(w, font=font) for w in words])
    want *= (xs[-1] - xs[0]) / (want.sum() + .35 * 40 * (len(words) - 1))
    gaps = np.diff(xs)
    at = np.flatnonzero(gaps >= 5)
    starts, ends = [int(xs[0]), *map(int, xs[at + 1])], [*map(int, xs[at] + 1), int(xs[-1]) + 1]
    n = len(starts)
    if n < len(words):
        return None
    # best[j]: the least misfit of the words so far, the last of them ending with run j.
    best, back = np.full(n, np.inf), []
    for k, w in enumerate(want):
        cost = np.array([[((ends[j] - starts[i]) / w - 1) ** 2 if j >= i else np.inf
                          for j in range(n)] for i in range(n)])
        # A word begins where the one before it ended; a wide gap there is the likelier space.
        if k:
            before = np.array([np.inf, *(best[:-1] - .02 * np.minimum(gaps[at], 20))])
        else:
            before = np.array([0.0, *[np.inf] * (n - 1)])
        whole = before[:, None] + cost
        back.append(whole.argmin(axis=0))
        best = whole.min(axis=0)
    if not np.isfinite(best[-1]):
        return None
    out, j = [], n - 1
    for step in reversed(back):
        i = int(step[j])
        out.append((starts[i], ends[j]))
        j = i - 1
    return out[::-1]


def _paired(was: str, now: str) -> list[tuple[str, str]]:
    """The words of both, one beside the other, or both whole where they are not as many."""
    a, b = was.split(), now.split()
    return list(zip(a, b, strict=True)) if len(a) == len(b) else [(was, now)]


def _shared(places: list, many: int) -> list:
    """The columns of some words, as one where they are set as one."""
    return places if many == len(places) else [(places[0][0], places[-1][1])]


# --- the text under the print, and what would change --------------------------------------

GONE, NEW = (255, 140, 140), (120, 225, 120)


def _letters(s: str) -> list[str]:
    """A word's letters, each with the marks on it."""
    out: list[str] = []
    for c in _nfd(s):
        if out and unicodedata.combining(c):
            out[-1] += c
        else:
            out.append(c)
    return out


def _rows(pairs: list[tuple[str, str]], places: list[tuple[int, int]] | None, width: int):
    """Two rows: the text as it is and as it would be, each word where the print has it, what
    goes coloured in the one and what comes in the other. Without places, the rows line up with
    each other alone."""
    import difflib

    from PIL import Image, ImageDraw
    pen = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    size, gap = 44, 22
    if places:
        # As wide as the print, so that a word fits the room it has there.
        wide = sum(b - a for a, b in places)
        size = round(size * wide / max(1, sum(pen.textlength(_nfd(w), font=_font(size))
                                              for w, _ in pairs)))
        size = min(96, max(24, size))
    font = _font(size)
    need = [max(pen.textlength(_nfd(w), font=font) for w in p) for p in pairs]
    if not places:
        if (full := sum(need) + gap * len(need)) > width:
            size = max(18, int(size * width / full))
            font = _font(size)
            need = [max(pen.textlength(_nfd(w), font=font) for w in p) for p in pairs]
        places, x = [], 0.0
        for n in need:
            places.append((int(x), int(x + n)))
            x += n + gap
    tall = round(size * 1.5)
    out = Image.new("RGB", (width, 2 * tall + 8), "white")
    pen = ImageDraw.Draw(out)
    starts = [x for x, _ in places[1:]] + [width]
    for (was, now), (x, _), end in zip(pairs, places, starts, strict=True):
        a, b = _letters(was), _letters(now)
        wide = max(pen.textlength("".join(w), font=_font(size)) for w in (a, b))
        # What is longer in the text than in the print is set smaller, not over its neighbour.
        font = _font(max(16, int(size * min(1, (end - x - 6) / max(1, wide)))))
        steps = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        for row, letters, colour, side in ((0, a, GONE, 1), (1, b, NEW, 3)):
            y = row * tall
            for step in steps:
                i, j = step[side], step[side + 1]
                if step[0] != "equal" and j > i:
                    ends = [x + pen.textlength("".join(letters[:k]), font=font) for k in (i, j)]
                    pen.rectangle((ends[0] - 1, y + 2, ends[1] + 1, y + tall - 2), fill=colour)
            pen.text((x, y + round(size * 1.1)), "".join(letters), fill="black", font=font,
                     anchor="ls")
    return out


# --- several on one image ------------------------------------------------------------------

#: A cell's width, and a sheet's most height: past it a viewer shrinks the print.
CELL, TALL = 940, 2400
FONTS = ("/usr/share/fonts/truetype/charis/CharisSIL-Regular.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def _font(size: int):
    from PIL import ImageFont
    for path in FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _wrapped(draw, text: str, font, width: int) -> list[str]:
    out = [""]
    for w in text.split():
        more = f"{out[-1]} {w}".strip()
        if out[-1] and draw.textlength(more, font=font) > width:
            out.append(w)
        else:
            out[-1] = more
    return out


#: What a cell is headed with where the kind says whose the fault is, and in which colour.
WHOSE = {"misreading": ("misreading: our text is wrong", (0, 70, 160)),
         "misprint": ("misprint: the book is wrong", (150, 60, 0))}


def _cell(root: Path, x: dict, reads: str):
    """One issue: its number, page and kind, its piece of the scan, what it says and would say."""
    from PIL import Image, ImageDraw
    big, small, inner = _font(30), _font(26), CELL - 32
    pen = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    pic = cut(root, {**x, "reads": reads})
    if pic is not None and pic.width > inner:
        pic = pic.resize((inner, max(1, round(pic.height * inner / pic.width))),
                         Image.Resampling.LANCZOS)
    if pic is not None and pic.height > inner:
        pic = pic.resize((max(1, round(pic.width * inner / pic.height)), inner),
                         Image.Resampling.LANCZOS)
    said = [] if pic is not None and _corrects({**x, "reads": reads}) else (
        [("has", x["quote"])] if x["quote"] else []) + (
        [("would read", reads)] if reads else [("", x["says"])])
    rows = [(line if n or not label else f"{label}:  {line}")
            for label, text in said for n, line in
            enumerate(_wrapped(pen, _nfd(text), small, inner - 150))]
    height = 52 + (pic.height if pic else 0) + 36 * len(rows) + 24
    out = Image.new("RGB", (CELL, height), "white")
    pen = ImageDraw.Draw(out)
    pen.text((16, 6), f"#{x['id']}   {x['ref'] or x['target']}", fill="black", font=big)
    called, colour = WHOSE.get(x["kind"], (x["kind"], (70, 70, 70)))
    pen.text((CELL - 16 - pen.textlength(called, font=big), 6), called, fill=colour, font=big)
    y = 52
    if pic:
        out.paste(pic, (16, y))
        y += pic.height
    for line in rows:
        pen.text((16, y), line, fill="black", font=small)
        y += 36
    pen.rectangle((0, 0, CELL - 1, height - 1), outline=(90, 90, 90))
    return out


def asked(root: Path, said: str) -> tuple[int, str, str]:
    """`ID`, `ID:KIND`, `ID=TEXT` or `ID:KIND=TEXT`: an issue, and its kind and what it should
    read where whoever asks says otherwise than was filed."""
    what, _, reads = said.partition("=")
    id_, _, kind = what.partition(":")
    if not id_.isdigit() or (kind and kind not in I.KINDS):
        raise I.IssueError(f"{said!r}: an issue's number, `ID:KIND`, `ID=TEXT` or "
                           f"`ID:KIND=TEXT`, the kind one of {', '.join(I.KINDS)}")
    I.get(root, int(id_))
    return int(id_), kind, I._line(reads)


def sheet(root: Path, asked: list[tuple[int, str, str]], out_dir: Path,
          tick=None) -> list[Path]:
    """The issues, `(number, its kind or "", what it should read or "")`, two in a row in the
    order given, on as many images as they need. What is not said is as it was filed."""
    import hashlib

    from PIL import Image

    from . import provenance
    from .figures import RASTER_VERSION
    rows, sheets = [], []
    cells = []
    for n, (id_, kind, reads) in enumerate(asked, 1):
        x = I.get(root, id_)
        x = {**x, "kind": kind or x["kind"]}
        cells.append((id_, _cell(root, x, I._line(reads) or x["reads"])))
        if tick:
            tick(f"#{id_}", n, len(asked))
    for i in range(0, len(cells), 2):
        pair = cells[i:i + 2]
        tall = max(c.height for _, c in pair)
        if rows and sum(h for _, h in rows) + tall > TALL:
            sheets.append(rows)
            rows = []
        rows.append((pair, tall))
    out_dir.mkdir(parents=True, exist_ok=True)
    name = hashlib.sha256(repr([str(root), asked]).encode()).hexdigest()[:8]
    out = []
    for k, some in enumerate(filter(None, [*sheets, rows]), 1):
        img = Image.new("RGB", (2 * CELL + 30, sum(h + 10 for _, h in some) + 10), "white")
        y = 10
        for pair, tall in some:
            for col, (_, c) in enumerate(pair):
                img.paste(c, (10 + col * (CELL + 10), y))
            y += tall + 10
        ids = [id_ for pair, _ in some for id_, _ in pair]
        path = out_dir / f"issues-{name}-{k}.png"
        img.save(path, pnginfo=provenance.png_meta(provenance.Producer(
            step="harness issue look", label="issues with their lines of the scan", kind="rule",
            version=str(RASTER_VERSION), inputs={"first": str(ids[0]), "last": str(ids[-1])})))
        out.append(path)
    return out


def looks_dir(root: Path) -> Path:
    """Where sheets go: images alone, under the rule that ignores every page's."""
    return Path(root) / "review" / "issues" / "sheets"

