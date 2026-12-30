"""What each picture shows, for a reader who cannot see it: the rows of
`rulings/picture_text`, by the name every picture goes by (`picture_names`).

One row serves the whole workspace, since an entry's picture is on the pages of every book:
this book's own is taken first, then any other's.
"""
from __future__ import annotations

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
    from . import entities, pictures
    ledger = pictures.load(root)
    out: dict[str, list[str]] = {}
    for rec in [*entities.load(root).values(), *pictures.elsewhere(root)]:
        if pic := pictures.resolve(rec, ledger):
            out.setdefault(pic["image"], []).append(rec["id"])
    return out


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
