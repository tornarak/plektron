"""What the entries themselves lack, by kind (`entity open`).

Read off the store on every run, so what has been supplied is gone from the list. What the
*text* leaves open about a name is `questions.py`'s.
"""
from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from . import authorities, geo
from .entities import GEO_CLASSES, UNWRITTEN, alias_index, check, load
from .rulings import UNREAD


class Lack(NamedTuple):
    asks: str
    answer: str                     # the command that supplies it


KINDS = {
    "approval": Lack("the editor's yes, on an entry or on spellings added to it since",
                     "entity approve"),
    "reader": Lack("somebody to read it who did not write it", "entity approve"),
    "clash": Lack("which entry a name is, where one that claims it is unapproved",
                  "entity approve"),
    "description": Lack("what it is", "its file"),
    "position": Lack("where it is", "entity locate"),
    "printed_name": Lack("the short name the book prints for a cited work", "entity alias"),
}


def ask(root: Path) -> dict[str, list[dict]]:
    """`{kind: its rows}`, over the entries as this text sees them."""
    store = load(root)
    marks = _marks(store)
    return {
        "approval": [r for r in marks if r["review"] != "ed"],
        "reader": [r for r in marks if r["review"] == UNREAD],
        "clash": [{"form": c["form"], "approved": " ".join(sorted(
                       set(c["claimed_by"].split()) - set(c["unapproved"].split()))),
                   "unapproved": c["unapproved"]}
                  for c in check(root)["collisions"] if c["unapproved"]],
        "description": [{"id": i, "canonical": r["canonical"]} for i, r in sorted(store.items())
                        if r["gloss"].strip() in ("", UNWRITTEN)],
        "position": _unplaced(store, root),
        "printed_name": _printed_names(store, root),
    }


def _marks(store: dict) -> list[dict]:
    """A row for each entry, and one for each of its spellings whose marks are its own."""
    rows = []
    for ident, rec in sorted(store.items()):
        rows.append({"id": ident, "name": rec["canonical"], "spelling": "",
                     "by": rec["by"], "review": rec["review"]})
        rows += [{"id": ident, "name": rec["canonical"], "spelling": t["form"],
                  "by": t["by"], "review": t["review"]} for t in rec["aliases"]
                 if (t["by"], t["review"]) != (rec["by"], rec["review"])]
    return rows


def _unplaced(store: dict, root: Path) -> list[dict]:
    """What nothing puts on the map: everything in a part of the tree the atlas draws, and
    any place at all outside one."""
    rows = {r["id"]: r for r in geo.unlocated(store, root)}
    for ident, rec in store.items():
        if rec["class"] in GEO_CLASSES and not rec["geo"] and not rec["frame"]:
            rows.setdefault(ident, {"id": ident, "canonical": rec["canonical"],
                                    "within": rec["within"], "wants": "a geo:", "children": 0})
    return [rows[i] for i in sorted(rows)]


def _printed_names(store: dict, root: Path) -> list[dict]:
    """The short names the book's own bibliography gives a work, that its entry has not."""
    if not (root / "edition/authorities.json").exists():
        return []
    works = {w["key"]: w["cited_as"] for w in authorities.load(root)}
    idx = alias_index(store)
    return [{"id": ident, "canonical": rec["canonical"], "form": f,
             "also_names": " ".join(sorted({c["id"] for c in idx.get(f, ())}))}
            for ident, rec in sorted(store.items())
            for f in authorities.siglum_forms(works.get(rec["authority"]) or [])
            if f not in {t["form"] for t in rec["aliases"]}]
