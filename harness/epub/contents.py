"""The Contents page as the website has it: the book's own list, and round it what the print
leaves out.

The printed Contents list what Bogoras divided the book into. The edition's outline
(`web/edition.py` `_outline`) says besides where each bound part begins, on which page a thing
is, and what stands in the binding that no list of the book names: the place names on the map's
note, a list of illustrations, a foreword. This puts the same into the EPUB's page, from the
joined book alone. The TEI keeps the printed list as it is.
"""
from __future__ import annotations

import re

from lxml import etree

from ..ns import TEI_NS, XML_ID, XML_LANG
from .xhtml import Part, name_of

_T = f"{{{TEI_NS}}}"
_LEAF = re.compile(r"leaf-(\d+)-\d+$")
#: What the edition adds, in the order its files come, by the kind of the first of them.
ADDED = {"notice": "Notices and supplements", "supplement": "Notices and supplements",
         "entities": "Encyclopedia", "lexicon": "Lexicon"}


def _item(title: str, target: str = "", english: bool = False):
    item = etree.Element(_T + "item")
    into = etree.SubElement(item, _T + "ref", target=target) if target else item
    into.text = title
    if english:
        item.set(XML_LANG, "en")
    return item


def _printed_pages(doc) -> dict[str, str]:
    """`{a division's id: the number of the page it begins on}`, where that page prints one:
    for what the printed Contents give no page to (an item's `n`)."""
    out, now = {}, ""
    for el in doc.find(f"{_T}text").iter(etree.Element):
        if name_of(el) == "pb":
            now = el.get("n") or ""
        elif name_of(el) == "div" and el.get(XML_ID):
            first = next(iter(el), None)
            opens = first is not None and name_of(first) == "pb"
            out[el.get(XML_ID)] = (first.get("n") or "") if opens else now
    return out


def _bound_in(part: Part) -> str:
    """The bound part of the book a file of it begins in, `1`, or `""` for one on no leaf."""
    for pb in part.el.iter(_T + "pb"):
        if m := _LEAF.match(pb.get(XML_ID) or ""):
            return m[1]
    return ""


def complete(parts: list[Part], doc) -> None:
    """Add to the Contents page among `parts` what its print leaves out. A book without one
    is left alone."""
    page = next((p for p in parts if p.kind == "contents"), None)
    top = page.el.find(_T + "list") if page is not None else None
    if top is None:
        return
    pages = _printed_pages(doc)
    for ref in list(top.iter(_T + "ref")):
        if number := ref.getparent().get("n") or pages.get((ref.get("target") or "")[1:]):
            seg = etree.Element(_T + "seg", type="page-no")
            seg.text = number
            ref.tail = " "
            ref.addnext(seg)
            ref.tail, seg.tail = " ", None

    listed = {ref.get("target"): item for item in top.iterfind(_T + "item")
              if (ref := item.find(_T + "ref")) is not None}
    own = [p for p in parts if p is not page and p.kind not in ADDED
           and p.el.get(XML_ID) in pages]
    several = len({n for p in own if (n := _bound_in(p))}) > 1
    last, bound = None, ""
    for part in own:
        target = f"#{part.el.get(XML_ID)}"
        if (item := listed.get(target)) is None:
            item = _item(part.title, target)
            if last is None:
                top.insert(0, item)
            else:
                last.addnext(item)
        if several and (now := _bound_in(part)) and now != bound:
            head = _item(f"Part {now}", english=True)
            head.set("type", "part")
            item.addprevious(head)
            bound = now
        last = item

    added: dict[str, Part] = {}
    for part in parts:
        if part.kind in ADDED:
            added.setdefault(ADDED[part.kind], part)
    if added:
        head = _item("In this edition", english=True)
        head.set("type", "part")
        top.append(head)
        for title, part in added.items():
            top.append(_item(title, part.name, english=True))
