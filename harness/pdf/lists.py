"""The lists the book prints, set in type: its Contents, its List of Illustrations, its
Authorities Quoted and its alphabet.

**A leaf of the print is a page here, and that is all that is held to.** Its number and what
is on it are the print's; the edition's links are added, and the type is as large as the
leaf has room for (`book.typ`).

**Imports no store**: it is given the document, which has the leaves' marks in the lists.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from ..epub.xhtml import name_of
from ..ns import TEI_NS, XML_ID, XML_LANG
from .sheet import Head, Runs, over, run
from .sheet import said as words_of

_T = f"{{{TEI_NS}}}"
KINDS = ("contents", "illustrations", "authorities", "alphabet")
#: Names in capitals, which the print sets small. Not a volume's number.
_CAPITALS = re.compile(r"\b(?![IVXLC]+\b)([A-Z][\u0300-\u036f]*)((?:[A-Z][\u0300-\u036f]*)+)(?!\w)")
#: An author's name, or the title where the entry has none: up to the first stop that ends
#: neither an initial nor an abbreviation.
_NAME = re.compile(r".*?(?:(?:[^\W\d_][\u0300-\u036f]*){3,}(?<!Vol)|\d{4}|\))\.(?= |$)")
_NUMBERED = re.compile(r"([IVXLC]+\.) (.+)", re.DOTALL)


@dataclass
class Listed:
    """A leaf of a list: what is on it, and the words it must read back as."""
    page: dict
    words: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Row:
    """A line of a printed Contents: the leaf it is on, the page it gives, the page its text is
    on where that is another, and the remark under it, in the book's language and in English."""
    ref: str
    page: str
    right: str = ""
    remark: str = ""
    remark_en: str = ""


#: One entry: its kind, its cells as `[class, runs]`, and how far down the Contents it is.
def _row(kind: str, *cells: tuple[str, Runs], deep: int | None = None) -> dict:
    return {"row": kind, "deep": deep, "cells": [list(c) for c in cells]}


def _words(s: str) -> str:
    return " ".join(s.split())


def _plain(el) -> str:
    """An element's words as the page prints them, a misprint's correction left out."""
    return _words("".join(el.xpath(".//text()[not(ancestor::*[local-name()='corr'])]")))


def _entry(target: str, number: str, title: str, page: str, deep: int) -> dict:
    return _row("" if deep else "top", ("n", [run(number)]), ("t", [run(title, target, "xref")]),
                ("p", [run(page, target, "xref")]), deep=deep)


def _contents(lst, said, depth: int = 0) -> Iterator:
    """The Contents' entries in order, and the leaves' marks between them."""
    for k in lst:
        if name_of(k) != "item":
            yield k
            continue
        ref, sub = k.find(_T + "ref"), k.find(_T + "list")
        target = ref.get("target") or "" if ref is not None else ""
        title = _plain(ref) if ref is not None else _words(k.text or "")
        numbered = _NUMBERED.match(title) if depth == 0 else None
        page = said.n.get(said.starts.get(target[1:], ""), "")
        number, name = numbered.groups() if numbered else ("", title)
        yield _entry(target, number, name, page, depth)
        if sub is not None:
            yield from _contents(sub, said, depth + 1)


def _picture(item) -> dict:
    """`Fig. 1. Sledge, p. 12`: the number, the title and the page, each where it leads."""
    label, *rest = item
    numbers: Runs = []
    for r in label.iterfind(_T + "ref"):
        numbers += [run(", ")] if numbers else []
        numbers.append(run(_plain(r), r.get("target") or "", "xref"))
    page = rest.pop() if rest and name_of(rest[-1]) == "ref" else None
    title = [run(label.tail or "")]
    for k in rest:
        title += [run("".join(k.itertext()), k.get("corresp") or "", "word"), run(k.tail or "")]
    if page is not None:
        title[-1] = run(re.sub(r",(?: opp\.)? p\. $", "", words_of(title[-1:])))
    return _row("pic", ("n", [*numbers, run(".")]), ("t", _trimmed(title)),
                ("p", [run(_plain(page), page.get("target") or "", "xref")]
                 if page is not None else []))


def _trimmed(runs: Runs) -> Runs:
    """With its white space single, and none at either end."""
    out, last = [], " "
    for to, cls, ((words, face),) in runs:
        words = re.sub(r"\s+", " ", words)
        words = words[1:] if last == " " and words[:1] == " " else words
        if words:
            out.append(run(words, to, cls, face))
            last = words[-1]
    if out:
        out[-1][2][0][0] = out[-1][2][0][0].rstrip()
    return out


def _small(words: str, to: str = "", cls: str = "") -> list:
    """Words as one run, with the names in capitals set small."""
    parts, at = [], 0
    for m in _CAPITALS.finditer(words):
        parts += [[words[at:m.end(1)], ""], [m[2].lower(), "sc"]]
        at = m.end()
    return [to, cls, [p for p in [*parts, [words[at:], ""]] if p[0]]]


def _work(item) -> Iterator[tuple[dict, str]]:
    """A work in each language the page gives it in, and its words."""
    to = item.get("corresp") or ""
    for i, bibl in enumerate(item.iterfind(_T + "bibl")):
        said = _plain(bibl)
        name = _NAME.match(said) if to and not i else None
        at = name.end() if name else 0
        runs = [_small(said[:at], to, "source")] if at else []
        yield {"work": True, "lang": bibl.get(XML_LANG) or "",
               "runs": [*runs, _small(said[at:])]}, said


def _pieces(div, said) -> Iterator:
    """A division's leaf marks, rows and paragraphs, in order."""
    kind = div.get("type")
    for k in div:
        name = name_of(k)
        if name == "head":
            continue
        if name in ("p", "ab"):
            yield {"runs": [run(_plain(k))]}, _plain(k)
        elif name == "table":
            for row in k:
                if name_of(row) == "row":
                    cells = [_plain(c) for c in row]
                    yield _row("labels" if row.get("role") == "label" else "sort", *(
                        ("n" if not i else "t" if i == len(cells) - 1 else "v", [run(c)])
                        for i, c in enumerate(cells)))
                else:
                    yield row
        elif name == "list" and kind == "contents":
            yield from _contents(k, said)
        elif name == "list":
            for item in k:
                if name_of(item) != "item":
                    yield item
                elif kind == "illustrations":
                    yield _picture(item)
                else:
                    yield from _work(item)
        else:
            yield k


def leaves(doc, said, book: str, rows: dict[str, Row] | None = None,
           english: bool = False) -> dict[str, Listed]:
    """Each leaf the printed lists stand on. `said` is the book's `_Leaves`, and `book` its
    name as its running heads have it. `rows` is the leaf each division's row is printed on
    and the page it gives, for a Contents whose leaves' marks the TEI has after it, not in it:
    as the print has them, or put right for the `english`."""
    out: dict[str, Listed] = {}
    front = doc.find(f"{_T}text/{_T}front")
    for div in front if front is not None else ():
        if div.get("type") not in KINDS:
            continue
        held: list[tuple[str, list]] = []
        kind = div.get("type")
        for piece in _pieces(div, said):
            if rows and kind == "contents" and div.find(f".//{_T}pb") is None:
                to = piece["cells"][1][1][0][0]
                row = rows[to.removeprefix("#")]
                page = english and row.right or row.page
                piece["cells"][2][1] = [run(page, to, "xref")]
                piece["wide"] = "auto" if ":" in page else "notes"
                if not held or row.ref != held[-1][0]:
                    held.append((row.ref, []))
                if remark := row.remark_en if english else row.remark:
                    held[-1][1].append((piece, None))
                    piece = _entry("", "", remark, "", piece["deep"] + 1) | {"bare": True}
            if isinstance(piece, (dict, tuple)):
                if held:
                    held[-1][1].append(piece if isinstance(piece, tuple) else (piece, None))
            elif name_of(piece) == "pb":
                held.append(((piece.get(XML_ID) or "").removeprefix("leaf-"), []))
        title = _plain(div.find(_T + "head"))
        # The alphabet stands on a page numbered with the text's, under the book's own name.
        titled = kind != "alphabet"
        for i, (ref, some) in enumerate(held):
            page = {"kind": "list", "list": kind, "title": "", "foot": "", "over": [],
                    "body": [row for row, _ in some]}
            if kind == "illustrations":
                # The figures in two columns, and after them the plates, across the page.
                page["plates"] = [r for r in page["body"] if not _figure(r)]
                page["body"] = [r for r in page["body"] if _figure(r)]
            folio = said.n.get(ref, "")
            if titled and not i:
                page |= {"title": f"{title.upper()}.", "foot": f"[{folio}]" if folio else ""}
            else:
                page["over"] = over(Head(f"{title.upper()}." if titled else book, "" if titled
                                         else title, title if titled else book, folio.upper()))
            out[ref] = Listed(page, [w for row, words in some for w in (
                [words] if words is not None else [words_of(r) for _, r in row["cells"]]) if w])
    return out


def _figure(row: dict) -> bool:
    return words_of(row["cells"][0][1])[:1].isdigit()
