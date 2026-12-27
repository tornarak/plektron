"""What a reader judges about a line, beside the line and never in it.

The line's `text` is what the page prints, mistakes included. A judgement about it is a
field of its own in `proposal.json`, so that no check has to guess whether an odd spelling
was seen, and no later pass opens the scan again to find out:

- `misprint`   `{printed: corrected}`: the print is wrong, and what it should be;
- `as_printed` `{form: how known}`: it looks wrong and is meant;
- `doubt`      `{form: what else it may be}`: the scan was looked at and did not settle it;
- `swapped`    the next line's index, on the first of two lines printed the wrong way round;
- `broken`     a word this line and the next break with no hyphen printed, spelled whole;
- `language`, `meaning`, `breakdown`  `{form: …}`: what this page says of a native word —
  the language's code, the meaning in the page's own words, the literal breakdown.

`issues` holds each against the line; `reading check` prints what it finds.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .proposal_check import ADVISORY, issue

#: The fields that hold `{what the line prints: what is said of it}`.
PAIRS = ("misprint", "as_printed", "doubt", "language", "meaning", "breakdown")
#: Those that are about a native word.
OF_A_WORD = ("language", "meaning", "breakdown")
#: Those that name another line, or a word two lines share.
SINGLES = ("swapped", "broken")
FIELDS = (*PAIRS, *SINGLES)

_WORD = re.compile(r"\w+")


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def parse(value: str) -> dict[str, str]:
    """`printed => corrected | printed => corrected` as the pairs it stands for."""
    out = {}
    for part in value.split(" | ") if value.strip() else ():
        left, arrow, right = part.partition(" => ")
        if not arrow or not left.strip():
            raise ValueError(f"{part!r}: write each as `what the line prints => what you say "
                             "of it`, several with ` | ` between them")
        out[left.strip()] = right.strip()
    return out


def _reads(lines: dict, idx: str) -> list[str]:
    """The line's text as a word broken at its end may be read: as it stands, and whole on
    this line with its hyphen and without."""
    text = _nfd(lines[idx].get("text") or "")
    after = _nfd((lines.get(_next(idx)) or {}).get("text") or "").split(maxsplit=1)
    if not (text.endswith("-") and after):
        return [text]
    return [text, text[:-1] + after[0], text + after[0]]


def _next(idx: str) -> str:
    return str(int(idx) + 1) if idx.isdigit() else ""


def _pairs(idx: str, rec: dict, field: str, reads: list[str], said: str) -> list[dict]:
    """The pairs of one field against the line: `said` is what the right side is."""
    pairs, out = rec[field], []
    if not isinstance(pairs, dict) or not all(isinstance(v, str) for v in pairs.values()):
        return [issue(idx, f"{field} is not a set of pairs",
                      detail=f'write {{"what the line prints": "{said}"}}')]
    for left, right in pairs.items():
        form = _nfd(left)
        times = max(r.count(form) for r in reads) if form else 0
        if not right:
            out.append(issue(idx, f"{field}: say {said}", token=left))
        if field != "misprint":
            if not times:
                out.append(issue(idx, f"{field}: the line does not print this", token=left))
        elif right and _nfd(right) == form:
            out.append(issue(idx, "misprint: corrected to itself", token=left))
        elif not times and right and any(_nfd(right) in r for r in reads):
            out.append(issue(idx, "misprint: the line already says the correction", token=left,
                             detail=f"key what the page prints; {right!r} stays here"))
        elif times != 1:
            out.append(issue(idx, f"misprint: the line prints this {times} times", token=left,
                             detail="quote enough of the line to name one place"))
    return out


def issues(lines: dict, root: Path) -> list[dict]:
    """Every judgement that does not fit the line it is beside."""
    out, page = [], None
    for idx, rec in lines.items():
        held = [f for f in FIELDS if rec.get(f)]
        if not held:
            continue
        reads = _reads(lines, idx)
        said = {"misprint": "what it should be", "as_printed": "how it is known to be meant",
                "doubt": "what else it may be",
                "language": "the language's code", "meaning": "what the page says it means",
                "breakdown": "what the page says its parts are"}
        good = []
        for f in (f for f in PAIRS if f in held):
            got = _pairs(idx, rec, f, reads, said[f])
            out += got
            if not got:
                good.append(f)
        if {"misprint", "as_printed"} <= set(good):
            out += [issue(idx, "both a misprint and as printed: it is one or the other", token=t)
                    for t in rec["misprint"] if t in rec["as_printed"]]
        if "language" in good:
            from .layout import unlisted_langs
            out += [issue(idx, f"language: {code!r} is not one this book lists", token=form)
                    for form, codes in rec["language"].items()
                    for code in unlisted_langs(codes.split(), root)]
        for f in ("meaning", "breakdown"):
            if f not in good:
                continue
            if page is None:
                page = _page_words(lines)
            for form, words in rec[f].items():
                if gone := [w for w in _WORD.findall(_nfd(words).lower()) if w not in page]:
                    out.append(issue(idx, f"{f}: the page does not print {gone[0]!r}",
                                     token=form, severity=ADVISORY,
                                     detail="give it in the page's own words"))
        if "swapped" in held and str(rec["swapped"]) != _next(idx):
            out.append(issue(idx, "swapped: name the next line, on the first of the two",
                             token=str(rec["swapped"])))
        if "broken" in held:
            out += _broken(idx, rec, lines)
    return out


def _broken(idx: str, rec: dict, lines: dict) -> list[dict]:
    """Do the end of this line and the head of the next spell the word?"""
    here = _nfd(rec.get("text") or "").split()
    after = _nfd((lines.get(_next(idx)) or {}).get("text") or "").split()
    whole = _nfd(str(rec["broken"])).lower().replace("-", "")
    if here and after and whole:
        halves = "".join(_WORD.findall((here[-1] + after[0]).lower()))
        if whole in halves or "".join(_WORD.findall(whole)) in halves:
            return []
    return [issue(idx, "broken: this line's end and the next line's head do not spell it",
                  token=str(rec["broken"]))]


def _page_words(lines: dict) -> set[str]:
    """Every word the page prints, those a line end breaks whole."""
    out: set[str] = set()
    for idx, rec in lines.items():
        for text in (*_reads(lines, idx), _nfd(str(rec.get("broken") or ""))):
            out.update(_WORD.findall(text.lower()))
    return out
