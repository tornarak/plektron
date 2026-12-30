"""What each picture shows, for a reader who cannot see it: the rows of
`rulings/picture_text`, by the name every picture goes by (`picture_names`).

One row serves the whole workspace, since an entry's picture is on the pages of every book:
this book's own is taken first, then any other's.
"""
from __future__ import annotations

import re
from html import unescape
from pathlib import Path
from typing import NamedTuple

from .picture_names import ALT as ALT  # noqa: PLC0414


class Said(NamedTuple):
    alt: str                        # at most `ALT` letters
    longer: str                     # blank but where a picture says more than `alt` holds
    rank: str

    @property
    def full(self) -> str:
        return self.longer or self.alt


def figure(root: Path, ref: str, key: str) -> str:
    """The name of one of this book's own pictures."""
    from .layout import stem
    return f"fig:{stem(root)}-{ref}/{key}"


def said(root: Path) -> dict[str, Said]:
    """Every description there is, by its picture."""
    from .layout import stem
    from .rulings_db import everywhere
    own = stem(root)
    rows = sorted(everywhere(root, "picture_text"), key=lambda r: r["book"] == own)
    return {r["picture"]: Said(r["alt"], r["longer"], _rank(r)) for r in rows}


def _rank(r: dict) -> str:
    from .rulings import LANG_RANK, status_of
    return "#ed" if r["by"] == "ed" else LANG_RANK[status_of(r)]


def shown(root: Path) -> dict[str, list[str]]:
    """The pictures the workspace shows beside its books' own figures, each with the entries,
    annotations, chapters and covers it stands on."""
    from . import pictures
    return Hung(root).stands(pictures.elsewhere(root))


class Hung:
    """The pictures the edition hangs, and what there is to go by in saying what any picture
    shows. The entries and the ledger are read once, for as many pictures as are asked about."""

    def __init__(self, root: Path):
        from . import entities, pictures
        self.root, self.store, self.ledger = root, entities.load(root), pictures.load(root)
        self._on: dict[str, list[str]] | None = None

    def stands(self, others: list[dict]) -> dict[str, list[str]]:
        """Each picture of an entry's, and of the `others`, with what it stands on."""
        from . import pictures
        out: dict[str, list[str]] = {}
        for rec in [*self.store.values(), *others]:
            if pic := pictures.resolve(rec, self.ledger):
                out.setdefault(pic["image"], []).append(rec["id"])
        return out

    def about(self, picture: str, caption: str | None = None) -> dict:
        """`{ref, caption, entry, gloss, look}`. A book's own figure has its page and its
        caption, which may be given; one the edition hangs, the names of what it stands on and
        how their glosses open; `look` is its file, or None."""
        from . import pictures
        kind, what = pictures.split(picture)
        out = {"ref": "", "caption": "", "entry": "", "gloss": "", "look": None}
        if (at := pictures._in_a_book(picture, self.root)) and at[1]:
            _, book, ref, key = at
            if kind == "fig" and caption is None:
                caption = (pictures._figure(book, ref, key) or {}).get("caption", "")
            out |= {"ref": ref, "caption": caption or ""}
        if kind != "fig":
            if self._on is None:
                self._on = self.stands(pictures.elsewhere(self.root))
            ids = self._on.get(picture, [])
            recs = [self.store[i] for i in ids if i in self.store]
            out["entry"] = "; ".join(sorted(
                self.store[i]["canonical"] if i in self.store else i for i in ids))
            out["gloss"] = " / ".join(dict.fromkeys(filter(None, map(self._opens, recs))))
        path = pictures.source_path(picture, self.root)
        if kind == "commons" and (row := self.ledger["files"].get(what)):
            path = pictures.kept(row, self.root)
        return out | {"look": path if path and path.is_file() else None}

    def _opens(self, rec: dict) -> str:
        """How an entry's gloss opens, as plain words."""
        from .edition_ui import inline_html
        said = inline_html(" ".join(rec["gloss"].strip().split("\n\n")[0].split()), self.store)
        return unescape(re.sub(r"<[^>]+>", "", said))


def undescribed(root: Path, refs: list[str], whole: bool) -> list[dict]:
    """The pictures nobody has said anything of: the figures of these pages, in their order,
    and with the `whole` book what the edition hangs, each `{row, picture}` and `Hung.about`
    it."""
    from . import pictures
    from .figures import fig_refs, figure_boxes, zone_suffix
    from .refs import parse_ref
    have, hung = said(root), Hung(root)
    out: dict[str, str | None] = {}
    for ref in sorted({*refs} & {*fig_refs(root)}, key=parse_ref):
        out |= {figure(root, ref, zone_suffix(z)): f["caption"] for f in figure_boxes(ref, root)
                for z in f["zone_ids"]}
    # A figure an entry shows is asked of the book it is in, and what another book hangs of that.
    on = hung.stands(pictures.hung(root)) if whole else {}
    out |= dict.fromkeys(sorted(p for p in on if not p.startswith("fig:")))
    return [{"row": p, "picture": p, **hung.about(p, c)} for p, c in out.items()
            if p not in have]


def unreached(root: Path) -> list[dict]:
    """This book's rows whose picture is gone, or is Commons' and nowhere shown any more:
    `{picture, why}`."""
    from .pictures import missing
    from .rulings import stored
    on, out = None, []
    for r in stored(root, "picture_text"):
        why = missing(r["picture"], root)
        if not why and r["picture"].startswith("commons:"):
            on = shown(root) if on is None else on
            why = "" if r["picture"] in on else "nothing shows this picture any more"
        if why:
            out.append({"picture": r["picture"], "why": why})
    return out
