"""A generated page's text as the page prints it.

**Imports nothing from this package**, so `tei_html` and `validate`, neither of which can
import the other, can share it.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping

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
    print and correction run together («мысу ВежневаДежнева»). One the correction made
    (`generate._names_across`) is checked against that (`corrected`)."""
    return _without(el, "corr")


def corrected(el) -> str:
    """An element's text as the reader is shown it: an erratum's `<sic>` left out."""
    return _without(el, "sic")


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


def _word_of(el):
    """The one native word this is, its `<foreign>`: itself, that in the `<seg>` of a gloss,
    with or without a stop beside it, that under a misprint's correction, or that a name is.
    None where it is anything else."""
    name = etree.QName(el).localname if isinstance(el.tag, str) else ""
    if name == "foreign":
        return el
    if name == "seg" and not is_translation(el) and len(el) == 1:
        return el[0] if etree.QName(el[0]).localname == "foreign" else None
    if name in ("rs", "name") and len(el) == 1 and etree.QName(el[0]).localname == "foreign":
        return el[0] if reads(el[0]) == reads(el) else None
    if name == "choice":
        word = el.find("{*}corr/{*}foreign")
        return word if word is not None and reads(word) == reads(el).strip() else None
    return None


def _say_before(el, text: str) -> None:
    if (prev := el.getprevious()) is not None:
        prev.tail = (prev.tail or "") + text
    else:
        el.getparent().text = (el.getparent().text or "") + text


def mark_phrases(el, entries: Mapping[str, str], resp: str) -> None:
    """A `<phr>` round every two words or more among `el`'s children that stand together and
    are a phrase with an entry (`{the phrase: its id}`), pointed at it. The longest first,
    from the left. A quotation mark or a stop a gloss's `<seg>` has beside the word is left
    outside."""
    kids, i = list(el), 0
    while i < len(kids):
        run: list[tuple] = []                       # (the child, the word it is)
        for k in kids[i:]:
            word = _word_of(k)
            if word is None or (run and word is not k and (k.text or "").strip()):
                break
            run.append((k, word))
            if (k.tail or "").strip() or (word is not k and (word.tail or "").strip()):
                break
        size = 1
        for n in range(len(run), 1, -1):
            to = entries.get(" ".join(" ".join(reads(w) for _, w in run[:n]).split()))
            if not to:
                continue
            (first, opens), (last, ends) = run[0], run[n - 1]
            phrase = etree.Element(f"{{{etree.QName(el).namespace}}}phr",
                                   resp=resp, corresp=f"#{to}")
            first.addprevious(phrase)
            if opens is not first and first.text:
                _say_before(phrase, first.text)
                first.text = None
            after = ""
            if ends is not last:
                after, ends.tail = ends.tail or "", None
            phrase.tail, last.tail = after + (last.tail or ""), None
            phrase.extend([k for k, _ in run[:n]])
            size = n
            break
        i += size
