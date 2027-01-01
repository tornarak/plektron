"""A text's EPUB, made and checked. The one module here that knows the text's folder: it
joins the book, finds its pictures and its cover, and refuses a file EPUBCheck faults.

Imports what serves the site inside the functions: the site's stores import this.
"""
from __future__ import annotations

import io
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from .. import layout, tei_book, tei_english, translation
from . import back, package
from . import cover as cover_page

#: For a text in no repository: a fixed date, and never the build's.
NO_DATE = "1980-01-01T00:00:00Z"

NO_CHECKER = ("EPUBCheck is not installed, and no EPUB is written unchecked: set $EPUBCHECK "
              "to its jar, or put `epubcheck` on the path (w3.org/publishing/epubcheck); the "
              "jar needs Java")


class Unequipped(ValueError):
    """The machine lacks a tool the EPUB is made with. No store's doing, so installing the
    tool is all that changes it."""


def compiler():
    """Typst, which is a Python package here."""
    try:
        import typst
    except ImportError:
        raise Unequipped("Typst, which sets the PDF and an EPUB's cover, is not installed: "
                         "`uv sync`") from None
    return typst


def modified(root: Path) -> str:
    """The last commit's date, which is the file's. A ruling is in no commit, so one made
    since changes the file and not its date."""
    ran = subprocess.run(["git", "log", "-1", "--format=%cI"], cwd=root, check=False,
                         capture_output=True, text=True)
    if ran.returncode or not ran.stdout.strip():
        return NO_DATE
    when = datetime.fromisoformat(ran.stdout.strip()).astimezone(UTC)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def texts(root: Path) -> tuple[str, ...]:
    """The EPUBs a text has, by the languages in each: its English, its own words, and the
    two together. One that keeps no translation has the one, `""`."""
    own = layout.lang(root)
    return ("en", own, f"{own}-en") if translation.has_store(root) else ("",)


def file_name(root: Path, text: str = "") -> str:
    return f"{layout.stem(root)}{f'-{text}' if text else ''}.epub"


def cover_file(root: Path, text: str = "") -> Path | None:
    """Where a file's cover goes by itself, which a shop asks for beside the book: the
    repository's `scratch/`. None where the text is in no repository with one."""
    held = next((p / "scratch" for p in Path(root).resolve().parents
                 if (p / ".git").exists() and (p / "scratch").is_dir()), None)
    return held and held / f"{Path(file_name(root, text)).stem}-cover.jpg"


def address(root: Path) -> str:
    """Where the text is published."""
    return tei_book.origin(root) + layout.site_base(root)


def _piece(path: Path, box: str) -> bytes:
    """`X,Y,W,H` of a picture, in its pixels."""
    from PIL import Image
    x, y, w, h = map(int, box.split(","))
    buf = io.BytesIO()
    with Image.open(path) as im:
        im.crop((x, y, x + w, y + h)).save(buf, "PNG")
    return buf.getvalue()


def pictures(root: Path) -> Callable[[str], Path | bytes | None]:
    """What is behind a `<graphic>`'s address: `…/fig/REF/KEY.png`, a crop, the editor's
    over the machine's; `…/leaf/REF.png`, the editor's leaf, or with `#xywh=X,Y,W,H` that
    piece of it; `…/map/CLASS/SLUG.png`, a map, painted here;
    `…/CLASS/SLUG/image-N.jpg`, an annotation's own picture or an entry's; and Commons'
    address of a file, the copy kept of it."""
    from .. import annotations, edition_ui, entities, figures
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
        if a == "leaf":
            path = edition_ui.leaf_source(Path(b).stem, root)[0]
            box = urlsplit(url).fragment.removeprefix("xywh=")
            return _piece(path, box) if path and box else path
        if kind == "map":
            try:
                return stores.mapshots(root).get(f"{a}:{Path(b).stem}")
            except mapshots.Unavailable as e:
                raise Unequipped(str(e)) from None
        rec = own.get(f"{kind}:{a}")
        return pics.source_path(rec["image"], root) if rec else None
    return find


def cover(root: Path, book: dict) -> bytes | None:
    """The cover drawn for `book` (`package.about`) round the picture the manifest names for
    the text, cut to the manifest's `cover`; None where it names none."""
    from .. import pictures as pics
    path = pics.held(layout.image(root), root)
    if path is None:
        return None
    if not path.is_file():
        raise ValueError(f"the cover, {path}, is not there")
    return cover_page.draw(compiler(), book, path, layout.cover_crop(root),
                           layout.cover_drawing(root))


def ready(root: Path, texts_: tuple[str, ...]) -> None:
    """Refuse what can be refused before the book is joined."""
    if unknown := [t for t in texts_ if t not in texts(root)]:
        raise ValueError(f"this text has no EPUB in {unknown[0]!r}: it has "
                         f"{', '.join(filter(None, texts(root))) or 'one, in its own words'}")
    if package.checker() is None:
        raise Unequipped(NO_CHECKER)
    if layout.image(root):
        compiler()


def make(root: Path, tick: Callable | None = None,
         book: tei_book.Book | None = None,
         text: str | None = None) -> tuple[bytes, dict, list[dict]]:
    """`(the EPUB, what is in it, what the join left unsettled)`, of `book` where the caller
    has joined it already, in `text` (the first of `texts`). A ValueError with the reason
    where it is refused."""
    root = Path(root)
    text = texts(root)[0] if text is None else text
    ready(root, (text,))
    book = book or tei_book.build(root, tick)
    if why := tei_book.errors(book, root):
        raise ValueError(f"the joined book is not conformant TEI: {why[0]}")
    doc = tei_english.one(book.doc, text) if text else book.doc
    by = translation.disclaimer_models(root) if "en" in text.split("-") else None
    data = package.build(doc, pictures(root), address=address(root), modified=modified(root),
                         cover=cover(root, package.about(doc, text)), text=text, translators=by,
                         said=back.mentions(book.doc) if text else None)
    if faults := package.check(data):
        raise ValueError("EPUBCheck refuses it:\n" + "\n".join(faults[:20]) + (
            f"\nand {len(faults) - 20} more" if len(faults) > 20 else ""))
    return (data, {"megabytes": round(len(data) / 1e6, 1), "leaves": book.counts["leaves"]},
            book.problems)
