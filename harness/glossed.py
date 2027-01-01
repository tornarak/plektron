"""A text set with its translation in small type under each word: which gloss is whose.

The page's lines give a row of gloss as one line, its words a space apart, so the text alone no
longer says what stands under what. The scan does: a gloss belongs to the native word it is
printed under. A gloss may run on into a second small row, and a long one stands out past its
word on either side, so **each piece goes to the word it is nearest to, and this is evidence for
whoever rules the word, never a ruling**.

Only for a book, or the pages of one, whose manifest says `interlinear` (`layout.interlinear`).
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from itertools import pairwise, product
from pathlib import Path
from statistics import median

from .layout import interlinear, stem_for

#: Of a line's words, the share the page's reader called native in what is surely a native
#: row, by which the size of the page's type is known.
NATIVE_SHARE = 0.6
#: A row is native whose letters are at least this share of that size. In *The Eskimo of
#: Siberia* a native row stands at 44 to 46 dots and a gloss at 30 to 33, two short ones
#: apart, at 36 and 39 (2026-12-31, 471 rows). The words alone do not tell: a song may be
#: half in English, and a gloss may be a native name.
SIZE = 0.92
#: Ink lower than this part of a page's width is a stop, a dot or a speck.
DOT = 300
#: How far under a native row, in heights of that row, its gloss may still open.
REACH = 2.5
#: What dealing a row of gloss out costs. One for a gloss that stands `OFF` letters off the
#: middle of its word or outside it; `CLOSE` for a cut between two words no more than a space
#: apart; `PASSED` for a native word with a word of the row right under it that gets none.
OFF, CLOSE, PASSED = 2.5, 0.7, 0.5
#: A number that is no gloss: a song's, or one in the margin.
_NUMBER = re.compile(r"\d+(?: \(\w\))?[.,]?")
_LETTER = re.compile(r"[^\W\d_]")


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def under(root: Path, line: str, form: str) -> str:
    """What is printed under this word on this line, its rows run together: blank where the
    book has no such rows, the line is no native one, or nothing stands there."""
    if not interlinear(root) or line.startswith("fig:"):
        return ""
    from .refs import ref_of_line
    # A hyphen a row's end left in a word may since have been ruled no part of it.
    want = _bare(form).replace("-", "")
    return "; ".join(dict.fromkeys(g for w, g in _whole(root, ref_of_line(line)).get(line, ())
                                   if g and _bare(w).replace("-", "") == want))


def _whole(root: Path, ref: str) -> dict[str, list[tuple[str, str]]]:
    """`_page`, a word broken at a row's end whole on the row it starts on, with what stands
    under both its halves."""
    page = _page(str(Path(root).resolve()), ref)
    out = {k: list(v) for k, v in page.items()}
    for a, b in pairwise(out):
        if out[a] and out[b] and re.search(r"\w[ˊʻ]?-$", out[a][-1][0]):
            (w, g), (rest, more) = out[a][-1], page[b][0]
            out[a][-1] = w + rest, _run([x for x in (g, more) if x])
            out[b] = out[b][1:]
    return out


def printed(root: Path, refs: list[str]) -> tuple[str, ...]:
    """Every gloss of these pages, run together over its rows, which no row prints whole; a
    word a row's end broke, with its hyphen and without."""
    if not interlinear(root):
        return ()
    said = [g for ref in refs for page in (_page(str(Path(root).resolve()), ref),
                                           _whole(root, ref))
            for words in page.values() for _, g in words if g]
    # Which of its hyphens a row's end left is not told (`har-poon-line`): any may go.
    return tuple(dict.fromkeys("".join(x) for g in said for x in product(*(
        (part, "") if part == "-" else (part,)
        for part in re.split(r"(?<=\w)(-)(?=\w)", g)))))


def _bare(w: str) -> str:
    from .detectors import EDGE_PUNCT
    return _nfd(w).translate(_RAISED).strip(EDGE_PUNCT + "()[]—").casefold()


_RAISED = str.maketrans("", "", "¹²³⁴⁵⁶⁷⁸⁹⁰")


def native_rows(root: Path, ref: str) -> frozenset[str]:
    """The `@ID`s of the page's native rows, where it has any that are glossed."""
    return frozenset(r["line_id"] for r, over in _rows(Path(root), ref) if over is None)


def _rows(root: Path, ref: str) -> list[tuple[dict, str | None]]:
    """The rows of the page's glossed blocks, top to bottom: `(line, None)` for a native row,
    and for a row of gloss the `@ID` of the native row it stands under. A block with no gloss
    in it has no rows here."""
    from .lines import page_lines
    from .readings import text_source
    if not interlinear(root, ref):
        return []
    path = text_source(ref, root)[0]
    if not path.exists():
        return []
    block = _blocks(ref, root)
    recs = sorted((r for r in page_lines(path, root, ref=ref) if (r["text"] or "").strip()
                   and r["zone"] == "MainZone-Other"), key=lambda r: r["vpos"])
    native = _native(ref, root, recs)
    out: list[tuple[dict, str | None, int | None]] = []
    row: dict | None = None
    for r in recs:
        here, foot = block(r), r["vpos"] + r["height"]
        if r["line_id"] in native:
            row = {"id": r["line_id"], "block": here, "foot": foot, "height": r["height"]}
            out.append((r, None, here))
        elif row and row["block"] == here and not _NUMBER.fullmatch(r["text"].strip()) \
                and r["vpos"] - row["foot"] < REACH * row["height"] - r["height"]:
            out.append((r, row["id"], here))
            row["foot"] = foot
        elif not (row and _NUMBER.fullmatch(r["text"].strip())):     # one beside the row
            row = None
    glossed = {b for _, over, b in out if over}
    return [(r, over) for r, over, b in out if b in glossed]


def _scan(root: Path, ref: str) -> Path:
    return root / "scans" / f"{stem_for(ref, root)}.png"


def _seen(root: Path, ref: str) -> tuple[int, ...]:
    """The state of what a page is read from here, so that a line corrected is read again."""
    from .paths import review_dir
    from .readings import text_source, zone_source
    files = (text_source(ref, root)[0], root / zone_source(ref, root)[0] / f"{stem_for(ref, root)}.xml", _scan(root, ref),
             review_dir(ref, root) / "proposal.json")
    return tuple(f.stat().st_mtime_ns if f.exists() else 0 for f in files)


def _placed(root_: str, ref: str) -> dict[str, list[tuple[float, float, str]]]:
    """`{line id: its words and the columns each stands on}` for the rows of `_rows`."""
    return _places_of(root_, ref, _seen(Path(root_), ref))


@lru_cache(maxsize=64)
def _places_of(root_: str, ref: str, _now: tuple) -> dict[str, list[tuple[float, float, str]]]:
    from PIL import Image
    root = Path(root_)
    scan, rows = _scan(root, ref), _rows(root, ref)
    if not rows or not scan.exists():
        return {}
    with Image.open(scan) as img:
        img = img.convert("L")
        return {r["line_id"]: _places(img, r) for r, _ in rows}


def _page(root_: str, ref: str) -> dict[str, list[tuple[str, str]]]:
    """`{line id: [(word, what is printed under it)]}` for the page's native rows."""
    return _paged(root_, ref, _seen(Path(root_), ref))


@lru_cache(maxsize=64)
def _paged(root_: str, ref: str, _now: tuple) -> dict[str, list[tuple[str, str]]]:
    at = _placed(root_, ref)
    said: dict[str, dict[int, list[str]]] = {}
    for r, over in _rows(Path(root_), ref) if at else ():
        if over is None:
            said[r["line_id"]] = {}
            continue
        under: dict[int, list[str]] = {}
        for i, (*_, t) in zip(_dealt(at[r["line_id"]], at[over]), at[r["line_id"]], strict=True):
            if i is not None and _LETTER.search(t):
                under.setdefault(i, []).append(t)
        for i, words in under.items():
            said[over].setdefault(i, []).append(" ".join(words))
    return {k: [(w, _run(v.get(i, ()))) for i, (*_, w) in enumerate(at[k])]
            for k, v in said.items()}


def structure(root: Path, ref: str, first: str, last: str) -> str:
    """The block from `first` to `last` as a structure patch sets it (`ruling patch`): a line
    to a printed row, a `<seg>` to a word, each piece of gloss pointing at the word it stands
    under. Blank for a block that is not glossed.

    A native word broken at a row's end stands whole where it starts, as the text has it, and
    what is under its second half points at it too."""
    from xml.sax.saxutils import escape

    from .text import book
    root = Path(root).resolve()
    at, over = _placed(str(root), ref), {r["line_id"]: o for r, o in _rows(root, ref)}
    ids = {r["index"]: r["line_id"] for r in book(root).lines(ref)}
    rows = [(ids[i], text.split()) for _, lines in book(root).rows(ref)[0] for i, text in lines]
    names = [line for line, _ in rows]
    if first not in names or last not in names:
        return ""
    rows = [r for r in rows[names.index(first):names.index(last) + 1] if r[1]]
    if not any(over.get(line) for line, _ in rows):
        return ""
    # Which word of the text each word of the print is: the first of a row may be the end of
    # one that began on the native row above.
    word: dict[tuple[str, int], str] = {}
    n, end = 0, None
    for line, text in rows:
        if over.get(line):
            continue
        gone = len(at[line]) - len(text) if line in at else 0
        for i in range(gone + len(text)):
            if i >= gone:
                n += 1
                end = f"w{n}"
            if end:
                word[line, i] = end
    out, used = [], set()
    for line, text in rows:
        if not (o := over.get(line)):
            gone = len(at[line]) - len(text) if line in at else 0
            out.append([(None, word[line, i + gone], t) for i, t in enumerate(text)])
            continue
        parts: list[list] = []
        for i, t in zip(_dealt(at[line], at[o]), text, strict=True):
            to = word.get((o, i)) if i is not None else None
            if parts and parts[-1][0] == to:
                parts[-1][1].append(t)
            else:
                parts.append([to, [t]])
            used.add(to)
        out.append([(to, None, " ".join(ts)) for to, ts in parts])

    def seg(to: str | None, name: str | None, t: str) -> str:
        mark = f' corresp="#{to}"' if to else f' xml:id="{name}"' if name in used else ""
        return f"<seg{mark}>{escape(t)}</seg>"
    return ('<lg type="interlinear">\n' + "\n".join(
        "    <l>" + " ".join(seg(*x) for x in row) + "</l>" for row in out) + "\n  </lg>")


def _dealt(pieces: list[tuple], words: list[tuple]) -> list[int | None]:
    """For each piece of a row of gloss, which word of the native row it stands under. The
    printer set each gloss in the middle under its word and in the order of the words. So of
    all ways to cut the row into phrases, this is the one whose phrases stand nearest the
    middles of their words and least outside them, and which cuts at wide gaps before narrow
    ones. A number or a dash of the native row is no word to be under."""
    on = [i for i, w in enumerate(words) if _LETTER.search(w[2])]
    said = [k for k, p in enumerate(pieces) if _LETTER.search(p[2])]
    if not on or not said:
        return [None] * len(pieces)
    from .strips import _letters
    letter = max(1.0, median((b - a) / max(1, _letters(t)) for a, b, t in (
        pieces[k] for k in said)))
    close = [0.0] + [CLOSE * min(1.0, max(0.0, 2 - (pieces[k][0] - pieces[j][1]) / letter))
                     for j, k in pairwise(said)]
    off = OFF * letter
    # best[j][e]: the first `e` pieces dealt out among the first `j` words.
    best = [[0.0] + [float("inf")] * len(said)]
    came: list[list[int]] = [[0] * (len(said) + 1)]
    for i in on:
        left, right = words[i][:2]
        mid = (left + right) / 2
        out = [0.0]                     # how far the pieces so far stand outside this word
        for k in said:
            a, b, _ = pieces[k]
            out.append(out[-1] + (max(0, left - b, a - right) / off) ** 2)
        here = any(min(b, right) - max(a, left) > (b - a) / 2 for a, b, _ in (
            pieces[k] for k in said))
        row, back = [c + PASSED * here for c in best[-1]], list(range(len(said) + 1))
        for end in range(1, len(said) + 1):
            for at in range(end):
                by = ((pieces[said[at]][0] + pieces[said[end - 1]][1]) / 2 - mid) / off
                if (c := best[-1][at] + by * by + out[end] - out[at] + close[at]) < row[end]:
                    row[end], back[end] = c, at
        best.append(row)
        came.append(back)
    under: dict[int, int] = {}
    end = len(said)
    for j in range(len(on), 0, -1):
        for k in range(came[j][end], end):
            under[said[k]] = on[j - 1]
        end = came[j][end]
    after = None
    for k in range(len(pieces) - 1, -1, -1):        # a dash goes with what follows it
        after = under.setdefault(k, after if after is not None else on[-1])
    return [under[k] for k in range(len(pieces))]


def _run(rows) -> str:
    """The rows of one gloss as one: a word broken at a row's end is whole again."""
    return " ".join(rows).replace("- ", "-")


def _places(img, rec: dict) -> list[tuple[float, float, str]]:
    """Each word of the line and the columns it stands on: off the ink, else by its share of
    the line's letters."""
    x, y, w, h = (rec[k] for k in ("hpos", "vpos", "width", "height"))
    said = rec["text"].split()
    if got := _fitted(img.crop((x, y, x + w, y + h)), said, img.width // DOT):
        return [(x + a, x + b, t) for (a, b), t in zip(got, said, strict=True)]
    text, out, at = " ".join(said), [], 0
    for t in said:
        out.append((x + w * at / len(text), x + w * (at + len(t)) / len(text), t))
        at += len(t) + 1
    return out


def _fitted(img, words: list[str], least: int = 0) -> list[tuple[int, int]] | None:
    """The columns each word stands on: of all ways to part the ink into so many words, the
    one where each is as wide as its letters ask and the gaps between are wide. The widest
    gaps alone (`strips.words_at`) leave one line in eight open, where a stop stands off its
    word as far as the next word does (57 of 471 rows, 2026-12-31; on the rest they agree).
    Ink under `least` dots high is a speck or a stop, and ink that ends in the upper half a
    mark or a tail of the row above: neither says where a word is. A dash is low and wide."""
    import numpy as np
    from scipy import ndimage

    from .strips import _letters
    labels, _ = ndimage.label(np.asarray(img.convert("L")) < 128, structure=np.ones((3, 3)))
    inked = np.zeros(img.width, bool)
    for down, across in ndimage.find_objects(labels):
        if down.stop > img.height / 2 and (
                down.stop - down.start >= least or across.stop - across.start >= 3 * least):
            inked[across] = True
    xs, n = np.flatnonzero(inked), len(words)
    gaps = np.diff(xs) if len(xs) else xs
    cuts = np.flatnonzero(gaps > 2)
    if len(cuts) < n - 1 or not len(xs):
        return None
    widest = np.sort(gaps[cuts])[::-1][:n - 1]
    sizes = [max(1, _letters(w)) for w in words]
    letter = max(1.0, float(xs[-1] - xs[0] + 1 - widest.sum()) / sum(sizes))
    # A space is no wider than a letter, however far apart a second row's few words stand.
    space = min(letter, float(np.median(widest))) if n > 1 else 1.0
    starts, stops = np.r_[xs[0], xs[cuts + 1]], np.r_[xs[cuts], xs[-1]] + 1
    narrow = np.r_[0.0, (np.maximum(0, space - gaps[cuts]) / (0.3 * space)) ** 2]
    m = len(starts)
    cost, came = np.full((n + 1, m + 1), np.inf), np.zeros((n + 1, m + 1), int)
    cost[0, 0] = 0
    for i, size in enumerate(sizes, 1):
        for end in range(i, m - (n - i) + 1):
            at = np.arange(i - 1, end)
            wide = (stops[end - 1] - starts[at]) / letter
            c = cost[i - 1, at] + (wide - size) ** 2 / size + narrow[at]
            k = int(np.argmin(c))
            cost[i, end], came[i, end] = c[k], at[k]
    out, end = [], m
    for i in range(n, 0, -1):
        at = int(came[i, end])
        out.append((int(starts[at]), int(stops[end - 1])))
        end = at
    return out[::-1]


def _blocks(ref: str, root: Path):
    """Which zone of the page a line lies in: who sang a song is told in small type too, in a
    zone of its own below it."""
    from .lines import line_band
    from .readings import zone_source
    from .zones import read_zones
    zones = read_zones(ref, root, store=zone_source(ref, root)[0])
    return lambda rec: line_band(rec, zones)


def _native(ref: str, root: Path, recs: list[dict]) -> set[str]:
    """The `@ID`s of the native rows among these: those in type of the size that the rows of
    mostly native words are in. Without the scan, those rows alone."""
    from .detectors import EDGE_PUNCT
    from .review import load_proposal
    try:
        read = load_proposal(ref, root)
    except ValueError:
        read = {}

    def says(rec: dict) -> bool:
        named = {_bare(w) for w in (read.get(rec["index"], {}).get("native") or "").split()}
        words = [w for w in rec["text"].split()
                 if _LETTER.search(w) and w.strip(EDGE_PUNCT)]
        hit = sum(_bare(w) in named or any(c in _nfd(w) for c in "ˊʻɪᴜ") for w in words)
        return bool(words) and hit >= NATIVE_SHARE * len(words)
    recs = [r for r in recs if _LETTER.search(_NUMBER.sub("", r["text"]))]    # not `475`
    sure = {r["line_id"] for r in recs if says(r)}
    scan = _scan(root, ref)
    if not sure or not scan.exists():
        return sure
    size = _sizes(str(scan), scan.stat().st_mtime_ns, tuple(
        (r["line_id"], r["hpos"], r["vpos"], r["width"], r["height"]) for r in recs))
    whole = median(size[i] for i in sure)
    return {i for i, n in size.items() if n >= SIZE * whole} if whole else sure


@lru_cache(maxsize=64)
def _sizes(scan: str, _now: int, boxes: tuple[tuple, ...]) -> dict[str, int]:
    """`{line id: how high its small letters stand}`, in dots: over a third of a line's
    letters rise no higher, whichever they are."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    out = {}
    with Image.open(scan) as img:
        img = img.convert("L")
        least = img.width // DOT            # below it, a dot, a stress mark, a speck
        for i, x, y, w, h in boxes:
            ink = np.asarray(img.crop((x, y, x + w, y + h))) < 128
            tall = sorted(b.stop - b.start for b, _ in ndimage.find_objects(
                ndimage.label(ink, structure=np.ones((3, 3)))[0]) if b.stop - b.start > least)
            out[i] = tall[int(len(tall) * 0.35)] if tall else 0
    return out
