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
from dataclasses import dataclass, field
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


def font(face: str = "Brill") -> Path:
    """The upright's file: one of the EPUB's own, or Brill's on this machine."""
    ours = Path(__file__).parents[1] / "epub" / "fonts" / f"{face.replace(' ', '')}-Regular.ttf"
    if ours.is_file():
        return ours
    if face != "Brill":
        raise ValueError(f"no typeface here is {face}")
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
    #: The English pages too long for their page at the least size, and by how much; and those
    #: set smaller than the rest.
    full: list = field(default_factory=list)
    small: list = field(default_factory=list)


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
    """The typeface for what the book's has no letter for, where the edition's own pages have
    any: a photographer's Japanese name. **A printed page has none but what `spare` names.**"""
    name = book.get("face", "Brill")
    face, given = pymupdf.Font(fontfile=str(font(name))), set(book.get("spare", ""))
    for leaf in book["leaves"]:
        if none := sorted(set(_lacking(leaf, face)) - given):
            raise ValueError(f"{leaf['ref']}: the {name} typeface has no letter for {_named(none)}")
    if not (none := _lacking([book["front"], book["back"], *given], face)):
        return None
    wanted = " ".join(f"{ord(c):x}" for c in none)
    ran = subprocess.run(["fc-match", "-s", "-f", "%{family[0]}|%{file}\n",
                          f"serif:charset={wanted}"], capture_output=True, text=True, check=False)
    for family, _, path in (ln.partition("|") for ln in ran.stdout.splitlines()):
        # Not a file of several faces, which Typst may know by another of their names.
        if Path(path).suffix not in (".ttf", ".otf"):
            continue
        try:
            other = pymupdf.Font(fontfile=path)
        except pymupdf.mupdf.FzErrorBase:
            continue
        if not _lacking(none, other):
            return family, Path(path)
    raise ValueError(f"no typeface here has a letter for {_named(none)}")


def typeset(book: dict, folder: Path) -> Set:
    """The book as a PDF. `folder` holds the pictures its pages name, and is written to."""
    typst = compiler()
    spare = _spare(book)
    face = book.get("face", "Brill")
    faces = [face, *([spare[0]] if spare else [])]
    page = folder / "book.typ"
    shutil.copyfile(Path(__file__).with_name("book.typ"), page)
    (folder / "book.json").write_text(json.dumps(book | {"faces": faces}, ensure_ascii=False), encoding="utf-8")
    press = typst.Compiler(page, root=folder,
                           font_paths=[font(face).parent, *([spare[1].parent] if spare else [])],
                           ignore_system_fonts=True)
    made = datetime.fromisoformat(book["about"]["modified"])
    try:
        pdf = press.compile(format="pdf", timestamp=int(made.timestamp()))
    except typst.TypstError as e:
        raise ValueError(f"Typst cannot set the book: {e}") from None
    told = {what: json.loads(press.query(f"<{what}>", field="value")) 
            for what in ("at", "tight", "full", "small")}
    return Set(read_once(pdf), {ident: at - 1 for ident, at in told["at"]}, told["tight"],
               told["full"], told["small"])


#: A piece of text as Typst writes it: whether it says what it reads as, and what it shows.
_PIECE = re.compile(rb"BT(?:/Span<</ActualText<FEFF([0-9A-F]*)>>>BDC)? ?0 Tr/(\w+)(.*?)ET", re.DOTALL)
_STRING = re.compile(rb"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f]*>", re.DOTALL)
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
_SAYS = re.compile(r"<([0-9A-Fa-f]{4})> <([0-9A-Fa-f]*)>")


def _bytes(string: bytes) -> bytes:
    if string[:1] == b"<":
        return bytes.fromhex(string[1:-1].decode())
    return re.sub(rb"\\([0-7]{1,3}|.)", lambda m: bytes([int(m[1], 8)]) if m[1].isdigit()
                  else _ESCAPES.get(m[1], m[1]), string[1:-1], flags=re.DOTALL)


def _glyphs(shown: bytes) -> list[int]:
    got = b"".join(_bytes(s) for s in _STRING.findall(shown))
    return [got[i] * 256 + got[i + 1] for i in range(0, len(got) - 1, 2)]


def _face(doc, xref: int) -> tuple[set[int], dict[int, str]]:
    """Of a font in the file, the glyphs that have a width, and what each reads as."""
    under = int(re.search(r"(\d+) 0 R", doc.xref_get_key(xref, "DescendantFonts")[1])[1])
    kind, widths = doc.xref_get_key(under, "W")
    if kind == "xref":
        widths = doc.xref_object(int(widths.split()[0]))
    wide: set[int] = set()
    for m in re.finditer(r"(\d+)\s*\[([^\]]*)\]|(\d+)\s+(\d+)\s+([\d.]+)", widths):
        if m[1]:
            wide |= {int(m[1]) + i for i, w in enumerate(m[2].split()) if float(w)}
        elif float(m[5]):
            wide |= set(range(int(m[3]), int(m[4]) + 1))
    says = doc.xref_stream(int(doc.xref_get_key(xref, "ToUnicode")[1].split()[0])).decode("latin1")
    return wide, {int(g, 16): bytes.fromhex(u).decode("utf-16-be") for g, u in _SAYS.findall(says)}


def read_once(pdf: bytes) -> bytes:
    """The PDF with each accented letter read once. Typst gives a letter made of several
    glyphs its whole text, and a mark that stands higher than the font sets it is a piece of
    its own with that text again: such a piece is made to say nothing."""
    faces: dict[int, tuple[set[int], dict[int, str]]] = {}
    with pymupdf.open(stream=pdf) as doc:
        for page in doc:
            named = {f[4]: f[0] for f in page.get_fonts() if f[2] == "Type0"}

            def quiet(m: re.Match, named=named) -> bytes:
                if (xref := named.get(m[2].decode())) is None:
                    return m[0]
                if xref not in faces:
                    faces[xref] = _face(doc, xref)
                wide, says = faces[xref]
                glyphs = _glyphs(m[3])
                said = (bytes.fromhex(m[1].decode()).decode("utf-16-be") if m[1] is not None
                        else "".join(says.get(g, "") for g in glyphs))
                if not glyphs or wide & set(glyphs) or not said or unicodedata.combining(said[0]):
                    return m[0]
                return (b"BT/Span<</ActualText<FEFF>>>BDC 0 Tr/" + m[2] + m[3]
                        + (b"" if m[1] is not None else b" EMC\n") + b"ET")
            for xref in page.get_contents():
                was = doc.xref_stream(xref)
                if (now := _PIECE.sub(quiet, was)) != was:
                    doc.update_stream(xref, now)
        return doc.tobytes(use_objstms=1, deflate=True)


def fonts(pdf: bytes) -> set[str]:
    with pymupdf.open(stream=pdf) as doc:
        return {f[3] for page in doc for f in page.get_fonts()}


#: A letter's marks given twice: MuPDF does it where the font met the mark on another letter
#: first, and Poppler does not. No text has the same mark twice running.
_TWICE = re.compile(r"([\u0300-\u036f]+)\1")


def _bare(words: str) -> str:
    said = "".join(c for c in unicodedata.normalize("NFD", words).casefold() if c not in GAPS)
    return _TWICE.sub(r"\1", said)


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


def numbered(pdf: bytes, pages: dict[str, int], labels: list[tuple[str, str]],
             facing: bool = False) -> bytes:
    """The PDF with its pages called what the print calls them, which Typst can say of a
    number and not of `Plate II`. `labels` is `(what starts there, its name)`.
    A book `facing` its English opens two pages at a time, the first by itself."""
    rules = []
    for ident, name in sorted(labels, key=lambda r: pages[r[0]]):
        rule = {"startpage": pages[ident], "prefix": "", "style": "D", "firstpagenum": 1}
        rules.append(rule | ({"firstpagenum": int(name)} if name.isdigit()
                             else {"prefix": name, "style": ""}))
    with pymupdf.open(stream=pdf) as doc:
        doc.set_page_labels(rules)
        if facing:
            doc.set_pagelayout("TwoPageRight")
        return doc.tobytes(use_objstms=1, deflate=True)
