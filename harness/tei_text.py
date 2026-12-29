"""A generated page's text as the page prints it.

**Imports nothing from this package**, so `tei_html` and `validate`, neither of which can
import the other, can share it.
"""
from __future__ import annotations

from lxml import etree

#: A block's translation in the joined book, `<seg type="translation">`, and the `@rend` of
#: a block that wants one and has none (`tei_english`).
TRANSLATION = "translation"
UNTRANSLATED = "untranslated"


def is_translation(el) -> bool:
    return (isinstance(el.tag, str) and etree.QName(el).localname == "seg"
            and el.get("type") == TRANSLATION)


def reads(el) -> str:
    """An element's text as the edition reads it: a misprint's `<sic>` left out."""
    return _without(el, "sic")


def printed(el) -> str:
    """An element's text as the page prints it: an erratum's `<corr>` left out,
    its `<sic>` kept. The generator matched the print, so a link over a corrected
    misprint is checked against the print («мысу Вежнева»), and never against
    print and correction run together («мысу ВежневаДежнева»)."""
    return _without(el, "corr")


def _without(el, name: str) -> str:
    out = [el.text or ""]
    for kid in el:
        if isinstance(kid.tag, str) and etree.QName(kid).localname != name:
            out.append(_without(kid, name))
        out.append(kid.tail or "")
    return "".join(out)
