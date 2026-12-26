"""A generated page's text as the page prints it.

**Imports nothing from this package**, so the renderer and the gate can share
it: `tei_html` reaches the CLI through `edition_ui`, and `validate` is imported
by the CLI, so neither can import the other.
"""
from __future__ import annotations

from lxml import etree


def printed(el) -> str:
    """An element's text as the page prints it: an erratum's `<corr>` left out,
    its `<sic>` kept. The generator matched the print, so a link over a corrected
    misprint is checked against the print («мысу Вежнева»), and never against
    print and correction run together («мысу ВежневаДежнева»)."""
    out = [el.text or ""]
    for kid in el:
        if isinstance(kid.tag, str) and etree.QName(kid).localname != "corr":
            out.append(printed(kid))
        out.append(kid.tail or "")
    return "".join(out)
