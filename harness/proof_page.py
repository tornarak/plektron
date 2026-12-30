"""A finished page as plain text for somebody who proofreads it: what a reader sees, with each
link's entry, each misprint's print and each native word's key written out.

    [Chukchee](people:chukchi)     a link, and where it leads
    the ⟦print: teh⟧               a misprint, corrected, and what is printed
    {ke'let}                       a word with a mark of the notation, by its key; and any
                                   other marked as native ({vel})
    English 1-048.3: …             the block's English, in a book whose prose is another
                                   language, under the name it goes by

Read off `tei/`, which is what the edition is built from, and `edition/translations/`.
Nothing is written.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from lxml import etree

from . import layout
from .names import key_of, keyed
from .ns import TEI_NS

#: How a block of a kind begins. A block is whatever holds no other: a kind not here is one
#: too, or its text would be missing and nobody told.
_BEGINS = {"quote": "> ", "head": "### ", "item": "- ", "l": "    ", "row": "| "}
_INLINE = {"rs", "foreign", "seg", "name", "ref", "phr", "choice", "sic", "corr", "hi", "cell",
           "lb", "pb", "milestone", "label"}
#: On a word marked as native that has no mark of the notation: its key.
_KEY = "key"
_ID = "{http://www.w3.org/XML/1998/namespace}id"
_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
#: How a line begins that is no part of the page's running text.
ASIDE = ("note ", "caption: ", "(here begins: ", "(a picture, ")


def _name(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _inline(el) -> str:
    """An element's text with what it means to a reader written out."""
    name = _name(el)
    if name == "choice":
        sic, corr = (el.find(f"{{{TEI_NS}}}{n}") for n in ("sic", "corr"))
        if sic is not None and corr is not None:
            return f"{_said(corr)} ⟦print: {_said(sic)}⟧"
    text = _said(el)
    if el.get("ref") and text.strip():
        return f"[{text}]({el.get('ref')})"
    if el.get(_KEY):
        return f"{{{el.get(_KEY)}}}"
    if name == "cell":
        return f"{text} | "
    if name == "label":
        return f"**{text}**"
    return text


def _said(el) -> str:
    return (el.text or "") + "".join(
        (_inline(kid) if isinstance(kid.tag, str) else "") + (kid.tail or "") for kid in el)


def _line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _blocks(el):
    """`(element, its line)` for every block under it, in order."""
    for kid in el:
        name = _name(kid)
        beside = [kid.text, *(k.tail for k in kid)]
        if name == "milestone" or name == "figure" and not len(kid):
            yield kid, ""
        elif any(_name(k) not in _INLINE for k in kid if _name(k)) and not any(
                t and t.strip() for t in beside):
            yield from _blocks(kid)
        elif name and (text := _line(_inline(kid) if name == "label" else _said(kid))):
            if name == "note":
                text = f"note {kid.get('n') or 'with no mark'}: {text}"
            elif name == "figDesc":
                text = f"caption: {text}"
            yield kid, _BEGINS.get(name, "") + text


def body(ref: str, root: Path):
    from .tei_html import page_source
    path, _ = page_source(ref, root)
    if path is None:
        return None
    return etree.parse(str(path)).getroot().find(f".//{{{TEI_NS}}}body")


def _titles(root: Path) -> dict[str, str]:
    """`{what a page's milestone is called: the title of what begins there}`."""
    p = root / "edition" / "toc.json"
    return {e["id"]: e["title"] for e in json.loads(p.read_text(encoding="utf-8"))["entries"]
            } if p.exists() else {}


def english(ref: str, root: Path) -> dict[str, tuple[str, str]]:
    """`{a block's key: (the name it goes by, its English with the links it has)}`; empty for
    a page nobody has translated."""
    from . import translation as T
    from .english import handle
    said = T.lookup(root, ref)
    at = body(ref, root) if said else None
    if at is None:
        return {}
    named = {T.key(el): T.mentions(el) for el in T.blocks_of(at)}

    def linked(src: str) -> str:
        left = list(named.get(src, ()))

        def link(m) -> str:
            # A mark takes the first mention of its words still left (`english_text.pieces`).
            hit = next((x for x in left if x["printed"] == " ".join(m[1].split())), None)
            if hit is None:
                return m[2]
            left.remove(hit)
            return f"[{m[2]}]({hit['ref']})"
        return " ".join(T.MARK.sub(link, said[src]).split())
    return {u["src"]: (handle(ref, n), linked(u["src"]))
            for n, u in enumerate(T.units(root, ref), 1) if u["src"] in said}


def blocks(ref: str, root: Path) -> list[str]:
    """The page, a line a block. One that a page turn cuts says so, and what has no words on
    the page is said in brackets (`ASIDE`): a section's title, a picture with no caption."""
    at = body(ref, root)
    from .translation import key
    out, titles, en = [], _titles(root), english(ref, root)
    for el in at.iter(f"{{{TEI_NS}}}foreign") if at is not None else ():
        said = _said(el)
        if el.get(_LANG) in layout.native_langs(root) and keyed(said, root) == said:
            el.set(_KEY, key_of(said.strip(), root))
    for el, line in _blocks(at) if at is not None else ():
        if not line:
            line = "(a picture, no caption)" if _name(el) == "figure" else \
                f"(here begins: {titles[el.get('n')]})" if el.get("n") in titles else ""
            out += [line] if line else []
            continue
        # A paragraph says it is a part; an item or a row is pointed at (`generate._mark_seams`).
        part = el.get("part")
        since = part in ("F", "M") or el.get(_ID) == f"{_name(el)}-{ref}-1"
        on = part in ("I", "M") or bool(el.get("next"))
        out.append(keyed(("(goes on from the page before) " if since else "") + line
                         + (" (goes on over the page)" if on else ""), root))
        if en and (got := en.get(key(el))):
            out.append(keyed(f"English {got[0]}: {got[1]}", root))
    return out


def folio(ref: str, root: Path) -> str:
    at = body(ref, root)
    pb = at.find(f".//{{{TEI_NS}}}pb") if at is not None else None
    return (pb.get("n") or "") if pb is not None else ""
