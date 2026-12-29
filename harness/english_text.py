"""A block's English read into its pieces: what the reading view and the joined book both set.

A translation is kept as plain text with three kinds of mark in it, and a reader sees none of
them: `{{printed|words}}` round what names a thing of the encyclopedia (`translation.MARK`),
`⟦Tr. …⟧` round a note (`translation.INLINE_NOTE`), and the raised figure of a footnote's
mark. A native form stands in it as printed. `pieces` says where each is, once; each view
says what it makes of one.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

from .state import NOTE_MARKERS
from .translation import INLINE_NOTE, MARK

#: A raised note marker → the note's number: plain characters a translator copied, not
#: `<ref>`s a rule marked.
NOTE_DIGITS = {m: str(i) for i, m in enumerate(NOTE_MARKERS)}
_RAISED = re.compile("([" + "".join(NOTE_DIGITS) + "\n])")


@dataclass
class Piece:
    #: `text`, `break`, `ref`, `form`, `name`, or a note's own mark: `Tr.`, `Ed.`, `Ed?`.
    kind: str
    text: str
    #: A `ref`'s number, a `form`'s language, a `name`'s mention, the words a note is on.
    of: object = None
    #: A `form`'s English possessive, `’s`.
    after: str = ""
    #: What a `name`'s words are.
    within: list = field(default_factory=list)


def _forms(forms: Mapping[str, str]) -> re.Pattern | None:
    """A form is a whole token: not inside a longer word, and an English possessive after it
    stays on it ("Ку́ркыl’s ⟨Kuˊrkɪl⟩")."""
    if not forms:
        return None
    alt = "|".join(map(re.escape, forms))
    return re.compile(rf"(?<![\w\u0300-\u036f])({alt})(?![\w\u0300-\u036f])((?:’|')s\b)?")


def _raised(text: str) -> Iterator[Piece]:
    for part in _RAISED.split(text):
        if part in NOTE_DIGITS:
            yield Piece("ref", part, NOTE_DIGITS[part])
        elif part:
            yield Piece("break" if part == "\n" else "text", part)


def _plain(text: str, forms: Mapping[str, str], pat: re.Pattern | None) -> Iterator[Piece]:
    pos = 0
    for m in pat.finditer(text) if pat else ():
        yield from _raised(text[pos:m.start()])
        yield Piece("form", m[1], forms[m[1]], m[2] or "")
        pos = m.end()
    yield from _raised(text[pos:])


def pieces(en: str, forms: Mapping[str, str], mentions: list[dict]) -> list[Piece]:
    """The English in order. **A name is the source's, carried across** (the editor,
    2026-12-24): a mark names one of the block's `mentions` by its printed words, and takes
    it off the list; one that names none still left is its words. The English is never matched
    against the encyclopedia."""
    en, pat, out = unicodedata.normalize("NFD", en), _forms(forms), []

    def prose(text: str) -> None:
        pos = 0
        for m in MARK.finditer(text):
            printed = " ".join(m[1].split())
            hit = next((x for x in mentions if x["printed"] == printed), None)
            if hit is None:
                continue
            out.extend(_plain(MARK.sub(r"\2", text[pos:m.start()]), forms, pat))
            mentions.remove(hit)
            out.append(Piece("name", m[2], hit, within=list(_plain(m[2], forms, pat))))
            pos = m.end()
        out.extend(_plain(MARK.sub(r"\2", text[pos:]), forms, pat))

    pos = 0
    for m in INLINE_NOTE.finditer(en):
        prose(en[pos:m.start()].rstrip())
        out.append(Piece(m[1], m[3], m[2] or ""))
        pos = m.end()
    prose(en[pos:])
    return out


def label(el) -> str:
    """The English of an opener the commentary prints: **its numbers alone, in a fixed frame**
    (`21 (стр. 81).` is `21 (line 81).`, `Примѣчанія къ № 1.` is `Notes to No. 1`), so nothing
    about the words is read into it. `""` for any other label."""
    said = "".join(el.itertext())
    nums = re.findall(r"\d+", said)
    if el.get("type") == "notes":
        return f"Notes to No. {nums[0]}" if len(nums) == 1 else ""
    up = el.getparent()
    if up is None or up.get("type") != "commentary":
        return ""
    # A text of several tales letters each one's notes: `b) 1 (стр. 6).`
    part = m[0] if (m := re.match(r"\w\) ", said)) else ""
    return (f"{part}{nums[0]} (line {nums[1]})." if len(nums) == 2
            else f"{part}{nums[0]}." if len(nums) == 1 else "")
