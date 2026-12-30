"""Pages behind their stores: what one lacks (`behind`), and the rebuilding of those an
entry reaches (`refresh_pages`).

`tei generate` writes what the stores held *when it ran*, so an entry ratified afterwards
leaves plain text on every page built before. **Both functions ask the builder.** A second
reading of which names a page links disagreed with the first about names cut by a line
end, and called pages it had just been built out of date.

A page is rebuilt and never edited in place (`docs/decisions.md`, "The TEI is a join"): an
edit is overwritten by the next run, and a link alone would leave the generator's own
question (`<!-- entity candidate: … -->`) standing beside it.
"""
from __future__ import annotations

import dataclasses
from collections import Counter
from pathlib import Path

from lxml import etree

from . import generate as gen


def _links(root_el) -> Counter[tuple[str, str]]:
    """Every entity link of a page, `(words, ref)`, and how often it stands there."""
    return Counter((" ".join("".join(el.itertext()).split()), ref)
                   for el in root_el.iter() if isinstance(el.tag, str)
                   and etree.QName(el).localname in ("rs", "name")
                   and (ref := el.get("ref")))


def behind(ref: str, root: Path, shared: gen.Stores) -> list[tuple[str, str, int]] | None:
    """The links the builder now makes that the page on disk lacks, `(words, ref, how
    many)`: an empty list where it differs some other way, and None where it does not
    differ, or cannot be built to compare.

    **It says how old a page is, never whether it is right**: the page and what it is held
    to are one builder's work.
    """
    try:
        now, _ = gen.build(ref, root, shared)
    except gen.Unready:
        return None
    held = gen.gen_path(ref, root).read_text(encoding="utf-8")
    if held == now:
        return None
    lacks = (_links(etree.fromstring(now.encode("utf-8")))
             - _links(etree.fromstring(held.encode("utf-8"))))
    return [(words, to, n) for (words, to), n in lacks.items()]


#: What no page is built of, in an entry or a spelling of one: its card alone shows it.
UNSEEN = frozenset({"gloss", "within", "part_of", "geo", "frame", "links", "image",
                    "image_source", "image_caption", "by", "note"})


def _seen(rec: dict) -> dict:
    out = {k: v for k, v in rec.items() if k not in UNSEEN}
    return out | {"aliases": [_seen(t) for t in out["aliases"]]} if "aliases" in out else out


def rebuild(root: Path, ids: set[str], before: dict, after: dict) -> list[str]:
    """Rebuild the pages an entry's change reaches: this book's that have a name of `ids`, as
    it was or as it is, and any book's that link one; no page, where the change is one none is
    built of (`UNSEEN`). Returns those that changed or could not be rebuilt, another book's
    with its stem."""
    from .entities import naming
    from .entity_edit import linking
    from .layout import stem
    from .tei_html import readable

    if all(i in before and i in after and _seen(before[i]) == _seen(after[i]) for i in ids):
        return []
    root = Path(root)
    pages = readable(root)
    want = dict.fromkeys((root, ref) for store in (before, after)
                         for ref in naming(ids, pages, store, root))
    here = root.resolve()
    want |= dict.fromkeys((root if x["book"].resolve() == here else x["book"], x["ref"])
                          for i in ids for x in linking(i, root))
    shared: dict[Path, gen.Stores] = {}
    out = []
    for book, ref in want:
        try:
            if book not in shared:
                shared[book] = gen.stores(book)
            changed = gen.generate(ref, book, shared[book])["written"]
        except gen.Unready:
            changed = True
        if changed:
            out.append(ref if book == root else f"{stem(book)}-{ref}")
    return sorted(out)


def refresh_pages(root, store: dict, ids, write: bool = True) -> list[str]:
    """Rebuild the pages whose text has a name of `ids`, and return those that changed,
    with any that could not be rebuilt. `write=False` changes nothing and returns the
    same, `store` being what the entries would be.

    Found by the text and not by what is unlinked: a name one entry held becomes a card
    listing two when a second claims it.
    """
    from .entities import alias_index, auto_forms, naming
    from .tei_html import readable

    root = Path(root)
    refs = naming(ids, readable(root), store, root)
    if not refs:
        return []
    ents = alias_index(store)
    shared = dataclasses.replace(gen.stores(root), store=store, ents=ents, autos=auto_forms(ents))
    out = []
    for ref in refs:
        try:
            changed = (gen.generate(ref, root, shared)["written"] if write else
                       gen.build(ref, root, shared)[0]
                       != gen.gen_path(ref, root).read_text(encoding="utf-8"))
        except gen.Unready:
            # Ratifying an entry does not fail because a derived page cannot be rebuilt.
            changed = True
        if changed:
            out.append(ref)
    return out
