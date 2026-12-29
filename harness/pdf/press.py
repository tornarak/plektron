"""The book set by Typst (`book.typ`), numbered as Brill numbered it, and read back.

**Reading it back is the gate.** A font or a typesetter that drops a dot under a letter says
nothing of it, and here that is another sound.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pymupdf

from ..epub.make import Unequipped
from .stream import GAPS

NO_FONT = ("the Brill typeface is not installed, and the PDF is set in nothing else: get it "
           "from brill.com/brill-typeface, which gives it for use where nothing is sold")
def compiler():
    """Typst, which is a Python package here."""
    try:
        import typst
    except ImportError:
        raise Unequipped("Typst, which sets the PDF, is not installed: `uv sync`") from None
    return typst


def font() -> Path:
    """Brill Roman's file on this machine."""
    paths = []
    for style in ("Italic", "Roman"):
        ran = subprocess.run(["fc-match", "-f", "%{family}|%{file}", f"Brill:style={style}"],
                             capture_output=True, text=True, check=False)
        family, _, path = ran.stdout.partition("|")
        if ran.returncode or family.split(",")[0] != "Brill":
            raise Unequipped(NO_FONT)
        paths.append(Path(path))
    return paths[-1]


@dataclass(frozen=True)
class Set:
    pdf: bytes
    #: Where each leaf, and each of the edition's own pages, starts, counted from nought.
    pages: dict[str, int]
    #: The lines drawn together: `[leaf, by how many ems, its words]`.
    tight: list


def _strings(x) -> Iterator[str]:
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict | list):
        for v in x.values() if isinstance(x, dict) else x:
            yield from _strings(v)


def _lacking(x, face: pymupdf.Font) -> list[str]:
    """The characters of some of the book a typeface has no letter for."""
    used = {c for s in _strings(x) for c in s}
    return sorted(c for c in used if not c.isspace() and not face.has_glyph(ord(c)))


def _named(chars: list[str]) -> str:
    return ", ".join(f"{c} (U+{ord(c):04X})" for c in chars[:9])


def _spare(book: dict) -> tuple[str, Path] | None:
    """The typeface for what Brill has no letter for, where the edition's own pages have any:
    a photographer's Japanese name. **A printed page is set in Brill or not at all.**"""
    brill = pymupdf.Font(fontfile=str(font()))
    for leaf in book["leaves"]:
        if none := _lacking(leaf, brill):
            raise ValueError(f"{leaf['ref']}: the Brill typeface has no letter for {_named(none)}")
    if not (none := _lacking([book["front"], book["back"]], brill)):
        return None
    wanted = " ".join(f"{ord(c):x}" for c in none)
    ran = subprocess.run(["fc-match", "-s", "-f", "%{family[0]}|%{file}\n",
                          f"serif:charset={wanted}"], capture_output=True, text=True, check=False)
    for family, _, path in (ln.partition("|") for ln in ran.stdout.splitlines()):
        # Not a file of several faces, which Typst may know by another of their names.
        if Path(path).suffix not in (".ttf", ".otf"):
            continue
        try:
            face = pymupdf.Font(fontfile=path)
        except pymupdf.mupdf.FzErrorBase:
            continue
        if not _lacking(none, face):
            return family, Path(path)
    raise ValueError(f"no typeface here has a letter for {_named(none)}")


def typeset(book: dict, folder: Path) -> Set:
    """The book as a PDF. `folder` holds the pictures its pages name, and is written to."""
    typst = compiler()
    spare = _spare(book)
    faces = ["Brill", *([spare[0]] if spare else [])]
    page = folder / "book.typ"
    shutil.copyfile(Path(__file__).with_name("book.typ"), page)
    (folder / "book.json").write_text(json.dumps(book | {"faces": faces}, ensure_ascii=False), encoding="utf-8")
    press = typst.Compiler(page, root=folder,
                           font_paths=[font().parent, *([spare[1].parent] if spare else [])],
                           ignore_system_fonts=True)
    made = datetime.fromisoformat(book["about"]["modified"])
    try:
        pdf = press.compile(format="pdf", timestamp=int(made.timestamp()))
    except typst.TypstError as e:
        raise ValueError(f"Typst cannot set the book: {e}") from None
    told = {what: json.loads(press.query(f"<{what}>", field="value")) for what in ("at", "tight")}
    return Set(pdf, {ident: at - 1 for ident, at in told["at"]}, told["tight"])


def fonts(pdf: bytes) -> set[str]:
    with pymupdf.open(stream=pdf) as doc:
        return {f[3] for page in doc for f in page.get_fonts()}


def _bare(words: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", words).casefold() if c not in GAPS)


@dataclass(frozen=True)
class Held:
    """What must read back off the pages from `first` up to `last`, a leaf's or one of the
    edition's own. `over` is what stands over each of them, with its number."""
    name: str
    first: int
    last: int
    words: list[str]
    over: str = ""


def faults(pdf: bytes, held: list[Held]) -> list[str]:
    """Each line or paragraph that cannot be read back off its pages. Case is not held to:
    small capitals are set from small letters."""
    out = []
    with pymupdf.open(stream=pdf) as doc:
        for h in held:
            over = re.compile(rf"\s*{re.escape(h.over.upper())}\.\s+\d+\s" if h.over else "")
            said = _bare("".join(over.sub("", doc[at].get_text(flags=0), count=1)
                                 for at in range(h.first, h.last)))
            out += [f"{h.name}: {words!r} does not read back" for words in h.words
                    if _bare(words) not in said]
    return out


def overlaid(pdf: bytes) -> list[str]:
    """Each two pieces of text that lie over one another, which reading back cannot tell."""
    out = []
    with pymupdf.open(stream=pdf) as doc:
        for page in doc:
            spans = sorted(
                (s["origin"][1], s["bbox"][0], s["bbox"][2], s["size"], s["text"].strip())
                for block in page.get_text("dict", flags=0)["blocks"]
                for line in block.get("lines", []) if abs(line["dir"][0] - 1) < .001
                for s in line["spans"] if len(s["text"].strip()) > 1)
            for i, (y, left, right, size, words) in enumerate(spans):
                for low, x0, x1, other, under in spans[i + 1:]:
                    if low - y > .8 * min(size, other):
                        break
                    if min(right, x1) - max(left, x0) > 2:
                        out.append(f"page {page.number + 1} of the file: {under!r} lies over "
                                   f"{words!r}")
    return out


def numbered(pdf: bytes, pages: dict[str, int], labels: list[tuple[str, str]]) -> bytes:
    """The PDF with its pages called what the print calls them, which Typst can say of a
    number and not of `Plate II`. `labels` is `(what starts there, its name)`."""
    rules = []
    for ident, name in sorted(labels, key=lambda r: pages[r[0]]):
        rule = {"startpage": pages[ident], "prefix": "", "style": "D", "firstpagenum": 1}
        rules.append(rule | ({"firstpagenum": int(name)} if name.isdigit()
                             else {"prefix": name, "style": ""}))
    with pymupdf.open(stream=pdf) as doc:
        doc.set_page_labels(rules)
        return doc.tobytes(use_objstms=1, deflate=True)
