"""The book's HTML printed to PDF by Chromium, numbered as Brill numbered it, and read back.

**Reading it back is the gate.** A font or a printer that drops a dot under a letter says
nothing of it, and here that is another sound.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import pymupdf

from ..epub.make import Unequipped
from ..web import mapshots
from .stream import GAPS

NO_FONT = ("the Brill typeface is not installed, and the PDF is set in nothing else: get it "
           "from brill.com/brill-typeface, which gives it for use where nothing is sold")
#: Seconds. The whole book takes about one minute.
_LIMIT = 300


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


def printed(html: str) -> tuple[bytes, list]:
    """`(the PDF, the lines drawn together)`, each `[leaf, by how many ems, its words]`."""
    try:
        browser = mapshots.tool(*mapshots.BROWSERS)
    except mapshots.Unavailable as e:
        raise Unequipped(str(e)) from None
    with tempfile.TemporaryDirectory(prefix="pdf-") as tmp:
        page, out = Path(tmp) / "book.html", Path(tmp) / "book.pdf"
        page.write_text(html, encoding="utf-8")
        # A profile of its own, as for the maps. The time allowed is the page's own clock,
        # which stands still while a font or a picture loads.
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={Path(tmp) / 'profile'}",
                        "--virtual-time-budget=60000", f"--print-to-pdf={out}", page.as_uri()],
                       capture_output=True, check=True, timeout=_LIMIT)
        if not out.is_file():
            raise ValueError("Chromium printed nothing")
        data = out.read_bytes()
    with pymupdf.open(stream=data) as doc:
        try:
            return data, json.loads(doc.metadata["title"])
        except (TypeError, ValueError):
            raise ValueError("Chromium printed the book before its lines were spaced") from None


def where(pdf: bytes, ids: list[str]) -> dict[str, int]:
    """The page each id fell on, counted from nought."""
    with pymupdf.open(stream=pdf) as doc:
        names = doc.resolve_names()
    return {i: names[i]["page"] for i in ids if i in names}


def fonts(pdf: bytes) -> set[str]:
    with pymupdf.open(stream=pdf) as doc:
        return {f[3] for page in doc for f in page.get_fonts()}


def _bare(words: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", words).casefold() if c not in GAPS)


def faults(pdf: bytes, words: list[tuple[int, str, list[str]]]) -> list[str]:
    """Each printed line that cannot be read back off its page. `words` is `(page, leaf,
    its lines)`. Case is not held to: small capitals are set from small letters."""
    out = []
    with pymupdf.open(stream=pdf) as doc:
        for at, leaf, lines in words:
            said = _bare(doc[at].get_text(flags=0))
            out += [f"{leaf}: {line!r} does not read back" for line in lines
                    if _bare(line) not in said]
    return out


def dead(pdf: bytes) -> list[str]:
    """The names links in the file point at and nothing in it bears."""
    with pymupdf.open(stream=pdf) as doc:
        return sorted({link.get("nameddest") or "" for page in doc for link in page.get_links()
                       if link["kind"] == pymupdf.LINK_NAMED and link.get("page") is None})


def finish(pdf: bytes, pages: dict[str, int], labels: list[tuple[str, str]],
           contents: list[tuple[int, str, str]], about: dict) -> bytes:
    """The PDF with its pages called what the print calls them, its bookmarks and its title.
    The links nobody can see, which were there for the ids, are taken out. `pages` is where
    each id fell; `labels` is `(id, name)` and `contents` `(level, name,
    id)`."""
    rules = []
    for ident, name in sorted(labels, key=lambda r: pages[r[0]]):
        rule = {"startpage": pages[ident], "prefix": "", "style": "D", "firstpagenum": 1}
        rules.append(rule | ({"firstpagenum": int(name)} if name.isdigit()
                             else {"prefix": name, "style": ""}))
    with pymupdf.open(stream=pdf) as doc:
        for link in doc[0].get_links():
            if link["from"].width < 1:
                doc[0].delete_link(link)
        doc.set_page_labels(rules)
        doc.set_toc([[level, name, pages[ident] + 1] for level, name, ident in contents])
        doc.set_metadata({"title": about["title"], "author": about["author"]})
        return doc.tobytes(garbage=3, deflate=True)
