"""What a finished book leaves out line after line, which a list shows and a page does not: a
name with no link, a link on part of a longer name, and a paragraph run into the one before.

Measured off what a reader has: `tei/`, or a translated block's English. Nothing is written.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from pathlib import Path
from statistics import median

from . import proof_page as P
from .parallel import ptrack

_LINK = re.compile(r"\[([^\[\]]+)\]\(([a-z]+:[^()\s]+)\)")
#: What a name's own kind is called where it follows the name: `Kolyma River`.
_KIND = ("River|Rivers|Bay|Cape|Island|Islands|Range|Sea|Lake|Mountain|Mountains|Strait|Gulf|"
         "Peninsula|District|Point|Fort|Creek|Spit")
_CAPITAL = r"[^\W\d_](?<=[A-ZÀ-ÞА-ЯЁІѢ])[\w’'\u0300-\u036f]+"
_AFTER = re.compile(rf"([ -])({_KIND}|(?<=-){_CAPITAL}|(?<= ){_CAPITAL})(?![\w])")
_BEFORE = re.compile(rf"(?:^|(?<=[^\W\d_]|,)\s)({_CAPITAL})([ -])$")
#: Capitals a sentence gives a word that is no part of the name after it.
_SENTENCE = frozenset("The A An In On At Of And But Or From To Among Between These Those This That "
                      "Some Most All Other Both While When As For By With Near Our Their His Her If "
                      "Even Also Only Not No One Two Three Many Such After Before Since".split())
#: A run-in heading, which takes no link, as `proof_page` sets it.
_RUN_IN = re.compile(r"\*\*.*?\*\*")
#: Letters either side of a name in its line.
_ROUND = 40


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def spans(line: str) -> tuple[str, list[tuple[int, int, str]]]:
    """A line of `proof_page` as `(its words, [(start, end, entry)])`."""
    out, links, pos, n = [], [], 0, 0
    for m in _LINK.finditer(line):
        out.append(line[pos:m.start()])
        n += m.start() - pos
        links.append((n, n + len(m.group(1)), m.group(2)))
        out.append(m.group(1))
        n += len(m.group(1))
        pos = m.end()
    return "".join([*out, line[pos:]]), links


def shown(ref: str, root: Path) -> list[tuple[str, str]]:
    """`[(where, line)]`: the page's text as its reader has it, headings left out, since they
    take no link. A translated block is its English, under the name it goes by (`1-048.3`)."""
    from .translation import key, kind
    at = P.body(ref, root)
    if at is None:
        return []
    english, out = P.english(ref, root), []
    for el, line in P._blocks(at):
        line = _RUN_IN.sub("", line)
        if not line.strip() or line.startswith((P._BEGINS["head"], *P.ASIDE[1:])):
            continue
        if english and key(el) in english:
            out.append(english[key(el)])
        elif not english or kind(el) != "p":
            out.append((ref, line))
    return [(where, _nfd(line)) for where, line in out]


def _stem(name: str) -> str:
    """What two forms of a name share: neither its article nor its plural, and of its capitals
    only the first, `Even` being a people and `even` none."""
    name = re.sub(r"^(?:the|an?)\s+", "", name, flags=re.I)
    name = name[:1] + name[1:].casefold()
    return name[:-1] if len(name) > 4 and name.endswith("s") and not name.endswith("ss") else name


def names(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The links that stop short and the names left bare, a row a name, the commonest first:
    `{kind, said, ids, places, linked, at}`.

    `short` is a link with a capitalized word, or the kind of thing it is, hard against it.
    `bare` is a name that is a link elsewhere in the book, or an entry's title, on a page that
    links that entry nowhere: a page links a name at its first place only. `linked` is how
    often the name is a link."""
    from .entities import load
    store = load(root)
    pages = {ref: [(w, *spans(ln)) for w, ln in shown(ref, root)] for ref in ptrack(refs, tick)}
    said: dict[str, Counter] = {}
    for lines in pages.values():
        for _w, text, links in lines:
            for a, b, i in links:
                said.setdefault(_stem(text[a:b]), Counter())[i] += 1
    for i, e in store.items():
        title = _stem(_nfd(e["canonical"]))
        if len(title) > 3 and title not in said:
            said[title] = Counter({i: 0})
    word = re.compile(r"(?<![\w’-])(?:" + "|".join(
        re.escape(s) for s in sorted(said, key=len, reverse=True) if len(s) > 2)
        + r")s?(?![\w-])", re.I) if said else None
    rows: dict[tuple, dict] = {}

    def add(kind: str, name: str, ids, where: str, text: str, a: int, b: int) -> None:
        r = rows.setdefault((kind, name.casefold()), {
            "kind": kind, "said": name, "ids": sorted(ids), "places": 0,
            "linked": sum(said.get(_stem(name), Counter()).values()), "at": []})
        r["places"] += 1
        r["at"].append((where, f"{text[max(0, a - _ROUND):a]}**{text[a:b]}**{text[b:b + _ROUND]}"))

    for lines in pages.values():
        here = {i for _w, _t, links in lines for *_ab, i in links}
        for where, text, links in lines:
            for a, b, i in links:
                after, before = _AFTER.match(text, b), _BEFORE.search(text[:a])
                if not text[a].isupper():
                    continue
                # `the Chukchi Vatel` is a people and a person, not a longer name of either.
                if after and i.startswith("people:") and after.group(1) == " ":
                    after = None
                if after and not any(x < after.end() and y > after.start() for x, y, _ in links):
                    add("short", text[a:after.end()], [i], where, text, a, after.end())
                elif before and before.group(1) not in _SENTENCE and not any(y > before.start(1) for x, y, _ in links if x < a):
                    add("short", text[before.start(1):b], [i], where, text, before.start(1), b)
            blank = list(text)
            for a, b, _i in links:
                blank[a:b] = "\0" * (b - a)
            for m in word.finditer("".join(blank)) if word else ():
                stem = _stem(m.group())
                # `Seal`, opening a sentence, is the seal; `even` is never the Even.
                ids = said.get(stem) or said.get(stem[:1].casefold() + stem[1:]) or {}
                # An entry's title the book never links says nothing where a sentence opens.
                opens = not re.search(r"[^\W\d_],?\s$", text[:m.start()])
                if ids and not {*ids} & here and (any(ids.values()) or not opens):
                    add("bare", m.group(), ids, where, text, *m.span())
    return sorted(rows.values(), key=lambda r: (r["kind"], -r["places"], r["said"]))


# --- a paragraph run on ---------------------------------------------------------------------

#: How far in a paragraph's first line may stand, in heights of the page's lines, and how far
#: apart the lines either side of it may begin.
SET_IN, EVEN = (1.4, 3), .3
_MARK = re.compile(r"^[\s\d⁰¹²³⁴⁵⁶⁷⁸⁹*().]+")


def _opens(text: str) -> str:
    """The first letters of a line or a block, its note's mark aside."""
    from .issues import letters
    return letters(_MARK.sub("", text))[:10]


def set_in(root: Path, refs: list[str], tick=None) -> list[dict]:
    """The lines indented as a paragraph's first inside a zone, where the finished page opens
    nothing: `{ref, line, zone, heights, before, text}`. By the lines' boxes and no raster, so
    it holds for notes and for a text read off a PDF's own layer. One that begins with a small
    letter is a list's turned line."""
    from .lines import _zones_for, line_band, page_lines
    from .readings import text_source
    out = []
    for ref in ptrack(refs, tick):
        path, _ = text_source(ref, root)
        at = P.body(ref, root)
        if at is None or not path.exists():
            continue
        opened = {_opens("".join(el.itertext())) for el in at.iter()
                  if isinstance(el.tag, str) and P._name(el) not in P._INLINE}
        recs = [r for r in page_lines(path, root)
                if (r["text"] or "").strip() and r["hpos"] is not None and r["height"]]
        if not recs:
            continue
        zones, tall, by = _zones_for(ref, root), median(r["height"] for r in recs), {}
        for r in recs:
            if (z := line_band(r, zones)) is not None:
                by.setdefault(z, []).append(r)
        for z, lines in by.items():
            for a, r, b in zip(lines, lines[1:], lines[2:], strict=False):
                inward = (r["hpos"] - max(a["hpos"], b["hpos"])) / tall
                if (SET_IN[0] < inward < SET_IN[1] and abs(a["hpos"] - b["hpos"]) < EVEN * tall
                        and not _opens(r["text"])[:1].islower()
                        and _opens(r["text"]) not in opened):
                    out.append({"ref": ref, "line": r["index"], "zone": zones[z]["label"],
                                "heights": round(inward, 2), "before": a["text"][-30:],
                                "text": r["text"][:60]})
    return out
