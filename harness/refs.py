"""What a page ref *is*, and the small readings that need nothing else.

**Imports nothing from this package**, like `ns.py`, `atomic.py` and `mets.py`. A leaf
cannot join an import cycle, so every module may take these names at module scope rather
than through a function body.

PAGE REFS. A page is identified by its **PP-NNN** ref (part, and scan index within that
part) and by nothing else. NNN is *not* a printed folio and neither is derivable from the
other, so nothing here tries. A bare integer is not a page identifier anywhere in this
harness; a folio comes from `state.py`, which knows it only because a transcribed page
recorded one.

Only a reading that needs nothing but its argument lives here. Anything that must *find*
a page belongs to `paths.py`; anything that assembles a page's context, to `context.py`.
"""
from __future__ import annotations

import re
from functools import lru_cache

REF_RE = re.compile(r"^(\d+)-(\d+)$")

#: The ref a page file's own name ends in, whatever text it belongs to.
FILE_REF_RE = re.compile(r"(?:^|-)(\d+-\d+)$")

#: The ref inside a line's `@ID` (`mz_1-048_l12`).
LINE_REF_RE = re.compile(r"(?<!\d)\d-\d{3}(?!\d)")

#: Which of the copies of a name one line prints is meant: `Cape Alutorsky#1` (`1-359`).
NTH = re.compile(r"#[1-9]\d*$")

# **Where a folio may be printed, in the order it is looked for**, most trusted first:
#
#   RunningTitleZone  the ordinary page: the folio bare beside the head.
#   QuireMarksZone    a chapter opening: no running title, the number at the **foot** and
#                     **in brackets** (`1-151` prints `[115]`, `<pb n="115"/>`).
#   NumberingZone     the older vocabulary's own zone for the folio, still in `gt/ocr/`,
#                     which `tei generate` reads. At the head on `1-048`, at the foot on
#                     `1-151`, so it names no place on the page.
FOLIO_ZONES = ("RunningTitleZone", "QuireMarksZone", "NumberingZone")

# Zones whose text the printer set rather than the author. `tei generate` keeps them out
# of the body and `build_context` out of `detector_flags`; the comment at that exclusion
# says why there and not where the page is recognized.
APPARATUS_ZONES = frozenset(FOLIO_ZONES)

# Zones whose lines this edition deliberately does not transcribe (the 1900
# *Materials*' Chukchi stream): out of the reading pass, empty in `gt/ocr/`, a
# `<gap>` in the TEI. Declared only by a text that has one (`extra_types`).
DISCARD_ZONE = "DiscardZone"
DISCARD_ZONES = frozenset({DISCARD_ZONE})


def parse_ref(ref: str) -> tuple[int, int]:
    """'1-048' | '1-48' -> (1, 48). Anything else is an error.

    A file name is not a ref: `layout.ref_of` reads one, knowing whose it is.

    Lenient about zero-padding, since a ref is typed by hand; strict about shape, since a
    bare integer must never silently become a page.
    """
    m = REF_RE.match(str(ref).strip())
    if not m:
        raise ValueError(
            f"{ref!r} is not a page ref — expected PP-NNN (part, scan index "
            "within that part), e.g. '1-048'. Bare page numbers are not page "
            "identifiers: the printed folio is not derivable from the scan index.")
    return int(m.group(1)), int(m.group(2))


def ref_of_line(line: str) -> str:
    """The page a line's `@ID` says it is on, or `""`."""
    m = LINE_REF_RE.search(line)
    return m.group() if m else ""


@lru_cache(maxsize=4096)
def norm_ref(ref: str) -> str:
    """Canonical ref spelling, matching the filenames: part bare, index to 3."""
    part, idx = parse_ref(ref)
    return f"{part}-{idx:03d}"


def ref_in(name: str) -> str:
    """The page a file in hand names: `chukchi-1-048` -> `1-048`.

    For a file a caller already holds, which can only name its own page. Anything
    typed, or read off a list, goes through `layout.ref_of`, which refuses another
    text's stem.
    """
    m = FILE_REF_RE.search(str(name).strip())
    if not m:
        raise ValueError(f"{name!r} ends in no PP-NNN ref")
    return norm_ref(m.group(1))


CONTEXT_RE = re.compile(r"^(?:(\d+)|(?:(?:-(\d+))?(?:\+(\d+))?))$")


def parse_context(spec: str) -> tuple[int, int]:
    """`'5' | '+5' | '-5' | '-5+3'` -> (behind, ahead). Counts are inclusive.

    A bare count means that many **each way**. Signed and unsigned do not mix: `5+3` is
    refused, since nothing says which way the bare number binds.
    """
    s = str(spec).strip()
    m = CONTEXT_RE.match(s)
    if not m or not s:
        raise ValueError(
            f"--context {spec!r}: expected N (each way), +N (ahead), -N (behind) "
            "or -N+M. Counts are inclusive and a sign binds only its own side.")
    both, behind, ahead = m.groups()
    if both is not None:
        return int(both), int(both)
    return int(behind or 0), int(ahead or 0)


# A folio is a number standing **alone** on its line, optionally in brackets.
# Arabic for the body, roman for the front matter (part 1's is printed xii-xvii).
#
# **Strict about everything else**: no other punctuation, no digits embedded in words,
# nothing repaired. A recognizer's `2S` for `28` must fail this and leave the line for a
# human, rather than yield a plausible page number with no error signal.
#
# The brackets are captured, not just tolerated: whether a bracketed folio is the
# printer's or supplied is a judgement about the book, which `bracketed` carries forward.
_FOLIO_RE = re.compile(r"^(\[)?(\d{1,4}|[ivxlcdm]{1,7}|[IVXLCDM]{1,7})(?(1)\])$")


def _folio_in(lines: list[dict], edge: bool = False) -> tuple[str, bool] | None:
    """First line that is nothing but a page number. `(folio, bracketed)`.

    **`edge` is a book that sets the number on the head line itself**: the 1900
    *Materials* prints `2 Г. БОГОРАЗЪ, I,1.` on a verso and `I,26. МАТЕРІАЛЫ …
    ФОЛЬКЛОРА. 121` on a recto. There the folio is the first or the last
    whitespace-separated token, and it must satisfy `_FOLIO_RE` on its own, so
    `I,1.`, the section and item mark, never does. **A line with a number at both edges
    answers nothing**: which one is the folio would be a guess. A line that is the number
    alone still answers first.
    """
    for r in lines:
        text = (r["text"] or "").strip()
        m = _FOLIO_RE.match(text)
        if m:
            return m.group(2), bool(m.group(1))
    if not edge:
        return None
    for r in lines:
        toks = (r["text"] or "").split()
        if len(toks) < 2:
            continue
        ends = [m for m in (_FOLIO_RE.match(toks[0]), _FOLIO_RE.match(toks[-1])) if m]
        if len(ends) == 1:
            return ends[0].group(2), bool(ends[0].group(1))
    return None


def _window_folio(expected: int | None, running: dict | None) -> tuple[int | None, str]:
    """Which folio centres `toc_window`, and which witness supplied it.

    `expected_folio` is a prediction from the preceding page in `tei/`, null where that
    page has none; the window would then be empty and match no heading (`1-075`, with two
    chapter openings). So the page's own running title stands in.

    **`expected_folio` itself must not be filled from this.** It is the *prediction*:
    writing the page's own folio into it would leave the disagreement check comparing a
    value with itself.

    `running["folio"]` is transcribed text: null where the number did not read cleanly,
    and not always an integer. Both witnesses absent is `"none"`, which separates "no
    folio to be near" from "nothing near this folio".
    """
    if expected is not None:
        return expected, "expected_folio"
    try:
        return int(str((running or {}).get("folio")).strip()), "running_title"
    except (TypeError, ValueError):
        return None, "none"


_FIG_N = re.compile(r"^\s*Figs?\.\s*(\d+)")


def figure_number(caption: str) -> str | None:
    """The figure number a caption prints, or None.

    Anchored at the start: `1-207` opens `Fig. 87, a (??/????), b …`, and the catalogue
    numbers and dimensions that follow are not figure numbers. A caption that does not
    open this way has no number, which is a real state.
    """
    m = _FIG_N.match(caption or "")
    return m.group(1) if m else None
