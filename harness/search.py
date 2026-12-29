"""The search over the one text of a book (`text grep`), and over its lines as printed.

A passage is one string to match in: a paragraph, a note or a caption, whole across line
ends and page turns. It is `{words, at, sic}`: `at` says where the words stand, as
`[page, line, rank, how many words]` in a row, and `sic` what the print has for a word an
erratum corrected. The passages are kept in `mz/text.json` (`harness/kept.py`).

**A search that finds nothing must not be mistaken for a book that does not say it.** So
the scope is reported whatever was found, a page with no text yet is searched in the lines
it has, and plain letters that find nothing are answered with the marked spellings.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Iterator
from itertools import accumulate
from pathlib import Path

from . import layout, names
from .kept import gathered
from .names import _nfd
from .paths import all_refs
from .readings import text_source

PASSAGES = "mz/text.json"
MACHINE = "mz"
#: Characters of the passage shown each side of a hit, and of a long hit's two ends.
AROUND, END = 70, 100
_MARKS = "\u0300-\u036f\u0483-\u0487"
_BRACE = re.compile(r"(?<!\\)\{([^{}]*)\}")
_COUNT = re.compile(r"\d*,?\d*")
_CLASS = re.compile(r"(?<!\\)\[(\^?)(\]?(?:\\.|[^\]\\])*)\]")
_COMPOSED = re.compile(f"[^\\W\\d_][{_MARKS}]+")


# ------------------------------------------------------------------ what is searched

def _passage(at: list[tuple[str, int | str, str, list[str]]],
             sic: dict[str, str] | None = None) -> dict:
    return {"words": [w for *_, ws in at for w in ws],
            "at": [[ref, line, rank.lstrip("#"), len(ws)] for ref, line, rank, ws in at],
            "sic": sic or {}}


def _gathered(root: Path) -> list[dict]:
    from .text import book
    b, out = book(root), []
    for run in b.streams():
        at: list[tuple[str, int | str, str, list[str]]] = []
        sic: dict[str, str] = {}
        n = 0
        for ref, rank, block in run:
            index = {r["line_id"]: r["index"] for r in b.lines(ref)}
            line = 0
            for w in block["words"]:
                line = index[w["at"][0][0]] if w["at"] else line
                if "sic" in w:
                    sic[str(n)] = _nfd(w["sic"])
                if not at or at[-1][:2] != (ref, line):
                    at.append((ref, line, rank, []))
                at[-1][3].append(_nfd(w["text"]))
                n += 1
        out.append(_passage(at, sic))
    for ref in _captioned(root) | set(b.refs):
        for zone, c in b.captions(ref).items():
            out.append(_passage([(ref, f"fig:{zone}", c["rank"],
                                  [_nfd(w["text"]) for w in c["words"]])],
                                {str(n): _nfd(w["sic"]) for n, w in enumerate(c["words"])
                                 if "sic" in w}))
    return sorted(out, key=lambda p: p["at"][0][0])


def _captioned(root: Path) -> set[str]:
    return {*all_refs(root, "gt/fig"), *all_refs(root, "llm/fig")}


def passages(root: Path) -> list[dict]:
    """The book's text, built or kept; within `names.one_look`, as it was first found."""
    from .names import glance
    root = Path(root).resolve()
    return gathered(root, PASSAGES, glance(root), "harness.search",
                    "the book's text by passage", lambda: _gathered(root))


def _lines(root: Path, ref: str) -> tuple[list[dict], str]:
    """A page's lines and their rank: the text's own, else what the machine read."""
    from .lines import alto_for_lines, page_lines
    path, rank = text_source(ref, root)
    if not path.exists():
        path, rank = alto_for_lines(ref, root, "mz/ocr"), MACHINE
    return [r for r in page_lines(path, root, ref=ref) if (r["text"] or "").strip()], rank


def unread(root: Path) -> list[str]:
    """The pages that have lines and no text yet, whoever read them, no leaf among them."""
    from .text import book
    from .zones import is_exempt, load_splits
    splits = load_splits(root)
    have = {r for s in ("gt/ocr", "llm/ocr", "mz/ocr") for r in all_refs(root, s)}
    return [r for r in sorted(have - set(book(root).refs)) if not is_exempt(r, root, splits)]


def _as_one(root: Path, ref: str) -> dict:
    recs, rank = _lines(root, ref)
    return _passage([(ref, r["index"], rank, _nfd(r["text"]).split()) for r in recs])


def _printed(root: Path, refs: list[str]) -> Iterator[dict]:
    """The lines as they stand, a passage each; a caption's too."""
    from .figures import readings_for
    captioned = _captioned(root)
    with_lines = {r for s in ("gt/ocr", "llm/ocr", "mz/ocr") for r in all_refs(root, s)}
    for ref in refs:
        if ref in with_lines:
            recs, rank = _lines(root, ref)
            for r in recs:
                yield _passage([(ref, r["index"], rank, _nfd(r["text"]).split())])
        if ref in captioned:
            for zone, rec in sorted(readings_for(ref, root).items()):
                for t in rec["lines"]:
                    yield _passage([(ref, f"fig:{zone}", rec.get("resp", "#gt"),
                                     _nfd(t).split())])


# ----------------------------------------------------------------------- the pattern

def _classes(pattern: str) -> str:
    """The text is NFD, so inside `[…]` a letter and its mark would match apart: `[čk]`
    is made `(?:č|[k])`."""
    def one(m: re.Match) -> str:
        body = m[2]
        if not (whole := _COMPOSED.findall(body)):
            return m[0]
        rest = _COMPOSED.sub("", body)
        if m[1] or re.search(f"-[^\\W\\d_][{_MARKS}]|[^\\W\\d_][{_MARKS}]+-.", body):
            raise ValueError(f"{m[0]}: inside [^…], or at the end of a range, a letter with "
                             "a mark cannot be one letter; write it outside the brackets")
        return "(?:" + "|".join([*whole, *([f"[{rest}]"] if rest else [])]) + ")"
    return _CLASS.sub(one, pattern)


def compiled(pattern: str, root: Path, exact: bool = False) -> tuple[re.Pattern, list[str]]:
    """The pattern for one book, each `{key}` in it the forms that book has for it, and the
    keys it has none for, which match nothing."""
    lacks = []

    def one(m: re.Match) -> str:
        if _COUNT.fullmatch(m[1]):
            return m[0]
        forms = names.every(root, m[1])
        if not forms:
            lacks.append(m[0])
            return "(?!)"
        # Not where a mark follows: `n` before a tilde is the first half of another letter.
        return "(?:" + "|".join(map(re.escape, sorted(forms, key=len, reverse=True))
                                ) + f")(?![{_MARKS}])"
    said = _BRACE.sub(one, _classes(_nfd(pattern)))
    try:
        return re.compile(said, 0 if exact else re.IGNORECASE), lacks
    except re.error as e:
        raise ValueError(f"{pattern!r}: not a regular expression: {e}") from None


def spelled(pattern: str, root: Path) -> list[dict]:
    """The marked words a pattern's plain ones could have meant: the same bare letters."""
    def bare(s: str) -> str:
        return re.sub(r"[^a-z]", "", s.casefold()) if s.isascii() else ""
    words = {bare(w) for w in re.findall(r"[A-Za-z]{3,}", _BRACE.sub(" ", pattern))}
    return [{"book": layout.stem(root), "key": f"{{{k}}}", "form": f}
            for k, fs in sorted(names._vocabulary(root).items()) if bare(k) in words
            for f in sorted(fs) if not f.isascii()]


# ------------------------------------------------------------------------ the search

def _shown(text: str, a: int, b: int) -> str:
    """The hit in what stands round it, cut at words, and a long hit in its middle."""
    lo, hi = max(0, a - AROUND), min(len(text), b + AROUND)
    lo = 0 if lo == 0 else min(text.find(" ", lo) + 1, a)
    hi = len(text) if hi == len(text) else max(text.rfind(" ", 0, hi), b)
    hit = text[a:b]
    if len(hit) > 2 * END:
        hit = f"{hit[:hit.rfind(' ', 0, END)]} … {hit[hit.find(' ', len(hit) - END) + 1:]}"
    return "…" * (lo > 0) + text[lo:a] + hit + text[b:hi] + "…" * (hi < len(text))


def _hits(p: dict, rx: re.Pattern, stem: str) -> Iterator[dict]:
    text = " ".join(p["words"])
    starts: list[int] = []
    ends: list[int] = []
    for m in rx.finditer(text):
        a, b = m.span()
        if a == b:
            continue
        if not starts:
            starts = [0, *accumulate(len(w) + 1 for w in p["words"])][:-1]
            ends = list(accumulate(n for *_, n in p["at"]))
        i, j = bisect_right(starts, a) - 1, bisect_right(starts, b - 1)
        ref, line, rank, _ = p["at"][bisect_right(ends, i)]
        yield {"book": stem, "page": ref, "line": line, "rank": rank,
               "text": _shown(text, a, b),
               "printed": " ".join(p["sic"][str(k)] for k in range(i, j)
                                   if str(k) in p["sic"])}


def standing(ps: list[dict], forms: list[str], but: tuple[str, int]) -> list[dict]:
    """Where each of these spellings stands as a whole word in the passages, off the line
    `but`: `{form, hits, pages}` each, the checked pages first. A hit is `{page, line, rank,
    parts, printed, meant}`: `parts` alternates what stands round the word with the word;
    `printed` is what the print has where it was corrected to this, and `meant` what this
    was corrected to where it was the misprint. Case counts where it is all they differ by.
    """
    from .detectors import EDGE_PUNCT
    said = [_nfd(f).strip().strip(EDGE_PUNCT) for f in forms]
    cased = len({f.casefold() for f in said}) < len(set(said))
    out = []
    for f in said:
        rx = re.compile(rf"(?<![\w{_MARKS}])({re.escape(f)})(?![\w{_MARKS}])" if f else r"(?!)",
                        0 if cased else re.IGNORECASE)
        hits = []
        for p in ps:
            for h in _hits(p, rx, ""):
                hits.append({**h, "parts": rx.split(h["text"]), "meant": ""})
            for k, sic in p["sic"].items() if f else ():
                if rx.fullmatch(sic.strip(EDGE_PUNCT)):
                    hits.append(_corrected(p, int(k)))
        hits = sorted((h for h in hits if (h["page"], h["line"]) != but),
                      key=lambda h: h["rank"] != "gt")
        out.append({"form": f, "hits": hits, "pages": len({h["page"] for h in hits})})
    return out


def _corrected(p: dict, k: int) -> dict:
    """The word at `k`, which an erratum corrected, as a hit for what the print has."""
    a = sum(len(w) + 1 for w in p["words"][:k])
    word = p["words"][k]
    text = _shown(" ".join(p["words"]), a, a + len(word))
    ref, line, rank, _ = p["at"][bisect_right(list(accumulate(n for *_, n in p["at"])), k)]
    before, _, after = text.partition(word)
    return {"page": ref, "line": line, "rank": rank, "text": text, "printed": "",
            "parts": [before, word, after], "meant": word}


def grep(roots: list[Path], pattern: str, refs: list[str] | None = None,
         exact: bool = False, printed: bool = False) -> dict[str, list[dict]]:
    """`{scope, spelled, matches}` over the books, or the named pages of those that have
    them. A hit stands on the page and line its first word starts on."""
    from .text import held
    with held():
        books = [(Path(root), *compiled(pattern, Path(root), exact)) for root in roots]
        if lacks := set.intersection(*(set(x) for *_, x in books)):
            raise ValueError(f"{', '.join(sorted(lacks))} names no word of "
                             f"{' or '.join(layout.stem(r) for r, *_ in books)}")
        out: dict[str, list[dict]] = {"scope": [], "spelled": [], "matches": []}
        found: set[str] = set()
        for root, rx, missing in books:
            scope, hits, there = _one_book(root, rx, set(refs or ()), printed)
            found |= there
            if refs and not there:
                continue
            out["scope"].append(scope | {"no_such_word": " ".join(missing)})
            out["matches"] += hits
            if not hits and not missing:
                out["spelled"] += spelled(pattern, root)
        if gone := set(refs or ()) - found:
            raise ValueError(f"no text: {', '.join(sorted(gone))}. Not a page of "
                             f"{' or '.join(layout.stem(r) for r, *_ in books)}, or a leaf "
                             "ruled out of the text")
        return out


def _one_book(root: Path, rx: re.Pattern, only: set[str], printed: bool
              ) -> tuple[dict, list[dict], set[str]]:
    """`(its scope row, its hits, the pages searched)`."""
    from .text import book
    from .zones import LEAF_KINDS, load_splits
    stem, new = layout.stem(root), unread(root)
    every = {*book(root).refs, *new, *_captioned(root)}
    pages = every & only if only else every
    if printed:
        where = _printed(root, sorted(pages))
    else:
        where = [*passages(root), *(_as_one(root, r) for r in new if r in pages)]
    hits = [h for p in where if any(ref in pages for ref, *_ in p["at"])
            for h in _hits(p, rx, stem) if h["page"] in pages]
    leaves = {r for r, kind in load_splits(root).items() if kind in LEAF_KINDS}
    machine = [r for r in new if r in pages and not text_source(r, root)[0].exists()]
    return ({"book": stem, "searched": "print" if printed else "text", "pages": len(pages),
             "machine_read": len(machine),
             "not_text": 0 if only else len(leaves - every), "hits": len(hits)}, hits, pages)
