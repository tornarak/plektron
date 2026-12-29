"""A finished page as plain text for somebody who proofreads it: what a reader sees, with each
link's entry, each misprint's print and each native word's key written out.

    [Chukchee](people:chukchi)     a link, and where it leads
    the ⟦print: teh⟧               a misprint, corrected, and what is printed
    {ke'let}                       a native word, by its key

Read off `tei/`, which is what the edition is built from. Nothing is written.
"""
from __future__ import annotations

import re
from pathlib import Path

from lxml import etree

from .names import keyed
from .ns import TEI_NS

#: How a block of a kind begins. A block is whatever holds no other: a kind not here is one
#: too, or its text would be missing and nobody told.
_BEGINS = {"quote": "> ", "head": "### ", "item": "- ", "l": "    ", "row": "| "}
_INLINE = {"rs", "foreign", "seg", "name", "ref", "phr", "choice", "sic", "corr", "hi", "cell",
           "lb", "pb", "milestone", "label"}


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
        if any(_name(k) not in _INLINE for k in kid if _name(k)) and not any(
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


def blocks(ref: str, root: Path) -> list[str]:
    """The page, a line a block. One that a page turn cuts says so."""
    at = body(ref, root)
    out = []
    for el, line in _blocks(at) if at is not None else ():
        part = el.get("part")
        out.append(keyed(("(goes on from the page before) " if part in ("F", "M") else "") + line
                         + (" (goes on over the page)" if part in ("I", "M") else ""), root))
    return out


def folio(ref: str, root: Path) -> str:
    at = body(ref, root)
    pb = at.find(f".//{{{TEI_NS}}}pb") if at is not None else None
    return (pb.get("n") or "") if pb is not None else ""
