"""A generated page's text as the page prints it.

**Imports nothing from this package**, so `tei_html` and `validate`, neither of which can
import the other, can share it.
"""
from __future__ import annotations

from collections.abc import Iterator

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


#: What ends a run of words where no character does.
_PARTS = frozenset({"l", "item", "cell", "row", "p"})


def unmarked_phrases(el) -> Iterator[tuple[str, list]]:
    """`(the words, their <foreign>s)` for every two words or more with nothing but space
    between them, in a caption or an interlinear gloss: where a phrase has no `<phr>`, since
    TEI takes none in a `<figDesc>` and a gloss sets each word apart. Nothing of any other
    element. **Every run, whatever it says**: whether one is a phrase is the dictionary's."""
    name = etree.QName(el).localname if isinstance(el.tag, str) else ""
    if name != "figDesc" and (name != "lg" or el.get("type") != "interlinear"):
        return
    runs: list[list] = [[]]

    def text(s: str | None) -> None:
        if s and s.strip():
            runs.append([])

    def walk(at) -> None:
        here = etree.QName(at).localname
        if here == "sic":
            return
        if here == "foreign":
            runs[-1].append(at)
            return
        text(at.text)
        for kid in at:
            if isinstance(kid.tag, str):
                walk(kid)
            text(kid.tail)
        if here in _PARTS:
            runs.append([])

    walk(el)
    for run in runs:
        for i in range(len(run)):
            for j in range(i + 2, len(run) + 1):
                yield " ".join(" ".join(map(reads, run[i:j])).split()), run[i:j]
