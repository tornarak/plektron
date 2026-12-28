"""A text's EPUB, made and checked. The one module here that knows the text's folder: it
joins the book, finds its pictures and its cover, and refuses a file EPUBCheck faults.

Imports what serves the site inside the functions: the site's stores import this.
"""
from __future__ import annotations

import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from .. import layout, tei_book
from . import package

#: For a text in no repository: a fixed date, and never the build's.
NO_DATE = "1980-01-01T00:00:00Z"

NO_CHECKER = ("EPUBCheck is not installed, and no EPUB is written unchecked: set $EPUBCHECK "
              "to its jar, or put `epubcheck` on the path (w3.org/publishing/epubcheck); the "
              "jar needs Java")


class Unequipped(ValueError):
    """The machine lacks a tool the EPUB is made with. No store's doing, so installing the
    tool is all that changes it."""


def modified(root: Path) -> str:
    """The last commit's date, which is the file's. A ruling is in no commit, so one made
    since changes the file and not its date."""
    ran = subprocess.run(["git", "log", "-1", "--format=%cI"], cwd=root, check=False,
                         capture_output=True, text=True)
    if ran.returncode or not ran.stdout.strip():
        return NO_DATE
    when = datetime.fromisoformat(ran.stdout.strip()).astimezone(UTC)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def address(root: Path) -> str:
    """Where the text is published."""
    return tei_book.origin(root) + layout.site_base(root)


def pictures(root: Path) -> Callable[[str], Path | bytes | None]:
    """What is behind a `<graphic>`'s address: `…/fig/REF/KEY.png`, a crop, the editor's
    over the machine's; `…/map/CLASS/SLUG.png`, a map, painted here;
    `…/CLASS/SLUG/image-N.jpg`, an annotation's own picture or an entry's; and Commons'
    address of a file, the copy kept of it."""
    from .. import annotations, entities, figures
    from .. import pictures as pics
    from ..web import mapshots, stores
    own = annotations.load(root) | entities.load(root)
    commons = {pics.full_url(f): pics.kept(row, root)
               for f, row in pics.load(root)["files"].items()}

    def find(url: str) -> Path | bytes | None:
        if url in commons:
            if not commons[url].is_file():
                raise ValueError(f"no copy is kept of {url}: `uv run python "
                                 "tools/entity_images.py --keep` fetches them")
            return commons[url]
        *_, kind, a, b = [""] * 3 + urlsplit(url).path.split("/")
        if kind == "fig":
            return figures.crop_source(a, Path(b).stem, root)[0]
        if kind == "map":
            try:
                return stores.mapshots(root).get(f"{a}:{Path(b).stem}")
            except mapshots.Unavailable as e:
                raise Unequipped(str(e)) from None
        rec = own.get(f"{kind}:{a}")
        return (layout.shared(root, rec["image"][len(pics.FILE_PREFIX):])
                if rec and pics.is_file(rec["image"]) else None)
    return find


def cover(root: Path) -> bytes | None:
    """The picture the manifest names for the text, as its page on the site has it."""
    from ..web.edition import cover_source
    path = cover_source(root)
    if path is None:
        return None
    if not path.is_file():
        raise ValueError(f"the cover, {path}, is not there")
    return package.jpeg(path, (layout.image(root) or {}).get("turn") or 0)


def make(root: Path, tick: Callable | None = None,
         book: tei_book.Book | None = None) -> tuple[bytes, dict, list[dict]]:
    """`(the EPUB, what is in it, what the join left unsettled)`, of `book` where the caller
    has joined it already. A ValueError with the reason where it is refused."""
    root = Path(root)
    if not layout.epub(root):
        raise ValueError("this text offers no EPUB: its project.json does not say `epub`")
    if package.checker() is None:
        raise Unequipped(NO_CHECKER)
    book = book or tei_book.build(root, tick)
    if why := tei_book.errors(book, root):
        raise ValueError(f"the joined book is not conformant TEI: {why[0]}")
    data = package.build(book.doc, pictures(root), address=address(root),
                         modified=modified(root), cover=cover(root))
    if faults := package.check(data):
        raise ValueError("EPUBCheck refuses it:\n" + "\n".join(faults[:20]) + (
            f"\nand {len(faults) - 20} more" if len(faults) > 20 else ""))
    return (data, {"megabytes": round(len(data) / 1e6, 1), "leaves": book.counts["leaves"]},
            book.problems)
