"""One of the edition's own pages as a tree `book.typ` can set.

The EPUB has already said what stands on each (`harness/epub/xhtml.py`); this is that, with
the white space between its blocks gone and each picture's size on the page.
"""
from __future__ import annotations

import re
from collections.abc import Callable

from lxml import etree

#: What holds other blocks. White space in it is the file's, not the page's.
_HOLDS = {"section", "div", "ul", "ol", "figure", "blockquote", "body", "aside", "table", "tr",
          "thead", "tbody"}
_BLOCKS = _HOLDS | {"p", "h1", "h2", "h3", "h4", "li", "img", "figcaption", "td", "th", "caption"}
#: A portrait's share of the measure, as the EPUB has it.
_PORTRAIT = .6

Picture = Callable[[str], tuple[str, int, int]]


def node(el, picture: Picture, room: tuple[float, float]) -> dict:
    """`{t: its tag, c: its classes, k: what is in it}`, with an `id`, `to` where it is a
    link, and `src`, `w` and `h` where it is a picture. `picture` gives a file's name and its
    size; `room` is the most a picture may fill, in points."""
    tag = etree.QName(el).localname
    out: dict = {"t": tag, "c": (el.get("class") or "").split(), "k": []}
    if el.get("id"):
        out["id"] = el.get("id")
    if tag == "a":
        out["to"] = el.get("href") or ""
    elif tag == "img":
        across, down = room
        if "portrait" in (el.getparent().get("class") or "").split():
            across *= _PORTRAIT
        out["src"], w, h = picture(el.get("src"))
        scale = min(across / w, down / h)
        out |= {"w": round(w * scale, 2), "h": round(h * scale, 2), "alt": el.get("alt") or ""}
    kids: list = [el.text or ""]
    for k in el:
        if isinstance(k.tag, str):
            kids.append(node(k, picture, room))
        kids.append(k.tail or "")
    kids = [re.sub(r"[ \n\t\r]+", " ", k) if isinstance(k, str) else k for k in kids]
    if tag in _HOLDS or any(isinstance(k, dict) and k["t"] in _BLOCKS for k in kids):
        kids = [k for k in kids if k != " "]
    out["k"] = [k for k in kids if k != ""]
    if tag in _BLOCKS:
        _trim(out, 0)
        _trim(out, -1)
    return out


def _trim(n: dict, end: int) -> None:
    """No space at one end of a block, however deep in it the words there stand."""
    while n["k"]:
        k = n["k"][end]
        if isinstance(k, dict):
            if k["t"] not in _BLOCKS:
                _trim(k, end)
            return
        k = k.rstrip(" ") if end else k.lstrip(" ")
        if k:
            n["k"][end] = k
            return
        n["k"].pop(end)


def words(n: dict) -> list[str]:
    """The words of each paragraph, heading and item of a page."""
    if not any(isinstance(k, dict) and k["t"] in _BLOCKS for k in n["k"]):
        said = _said(n)
        return [said] if said.strip() else []
    return [w for k in n["k"] for w in (words(k) if isinstance(k, dict) else [k])]


def _said(n: dict | str) -> str:
    return n if isinstance(n, str) else "".join(map(_said, n["k"]))
