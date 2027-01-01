"""What the omnibar goes through (`static/js/omnibar.js`): the places of a book, and its words.

`places` is `[kind, what it is called, what says which one, where it is, what it is found by]` a
row; `words` the text, a passage each, with the page every part of it is on. Each is one file,
built once, kept in `mz/`, and built again when a store it is made of has changed; the browser
keeps its copy too, so a page fetches nothing for them.

**Found by plain letters**: `addresses.ascii_letters` reads the notation and the Russian, so
`tannin` finds *Taˊn˙ñɪn*, and a title is found by either of its languages.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import unicodedata
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

from fastapi import Request, Response

from .. import addresses, apparatus, chapters, folios, informants, layout, search
from ..entities import alias_index, disambiguations
from ..kept import gathered
from ..names import glance
from ..refs import parse_ref
from ..rulings import in_short, meaning
from ..state import load_toc
from ..translation import INLINE_NOTE, MARK
from . import stores

#: The number a caption opens with, which the row says already.
_NUMBERED = re.compile(r"^Figs?\. [\d\w, -]*(?:\([^)]*\))?[.,]\s*")
#: How much of a caption or a meaning a row says.
SAID = 90


def found_by(said: str, *texts: str) -> str:
    """What a row is looked for in beside its own name, a line each: every text in plain
    letters, and one in another alphabet as it is written too. The bar has the name."""
    out: dict[str, None] = {}
    texts = said, *texts
    for t in texts:
        t = " ".join(unicodedata.normalize("NFD", t or "").lower().split())
        plain = " ".join(addresses.ascii_letters(t).split())
        out[plain] = None
        if any("\u0400" <= c <= "\u04ff" for c in t):
            out["".join(c for c in t if not unicodedata.combining(c))] = None
    out.pop(said.lower(), None)
    return "\n".join(k for k in out if k)


def _cut(text: str) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= SAID else text[:SAID].rsplit(" ", 1)[0] + "…"


def _title(e: dict) -> str:
    return e.get("title_en") or e.get("title") or ""


def _passages(root: Path) -> list[dict]:
    return search.passages(root) if _keeps(root) else search._gathered(root)


def opens(root: Path) -> dict[str, str]:
    """`{ref: how the leaf begins}`: its first words, after `…` where they go on from the page
    before; of a leaf of pictures the first caption; of a translated page the English."""
    top: dict[str, tuple[tuple[bool, int], str]] = {}
    for p in _passages(root):
        n = 0
        for i, (ref, line, _rank, count) in enumerate(p["at"]):
            # A caption's line is its picture's box, and says less than the text does.
            at = (False, line) if isinstance(line, int) else (True, i)
            if ref not in top or at < top[ref][0]:
                here = sum(c for r, _, _, c in p["at"][i:] if r == ref)
                said = " ".join(p["words"][n:n + min(here, SAID)])
                top[ref] = at, ("…" if i and at[0] is False else "") + said
            n += count
    out = {ref: _cut(said) for ref, (_, said) in top.items()}
    for doc in _translated(root):
        prose = [u for u in doc["units"] if u.get("en")]
        first = next((u for u in prose if u.get("kind") not in ("footnote", "commentary")),
                     prose[0] if prose else None)
        if first:
            out[doc["ref"]] = _cut(_english(first["en"]))
    return out


def _translated(root: Path) -> list[dict]:
    """The pages that have English, as the store has them."""
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in stores._translation_files(root)]
    return [d for d in docs if d.get("ref") and d.get("units")]


def places(root: Path) -> list[list[str]]:
    """Every place in the book a reader may ask for by name or number."""
    names, runs = stores.page_names_of(root), stores.runs(root)
    rows: list[list[str]] = []

    def row(kind: str, said: str, note: str, url: str, *by: str) -> None:
        if url:
            rows.append([kind, said, note, url, found_by(said, *by)])

    # The pages, by number; a plate by its own; and every one by its scan, which is all that
    # tells one cover or blank from another.
    held = {ref: run for run in reversed(runs) for ref in run["refs"]}
    begins = opens(root)
    also = lambda ref, said: " · ".join(s for s in (said, begins.get(ref, "")) if s)
    for ref, n in names.items():
        run = held.get(ref)
        if n.n:
            row("page", n.said, also(ref, _title(run) if run else ""), n.url, n.n, ref)
        elif n.said.startswith("Plate "):
            plate, _, facing = n.said.partition(", ")
            row("plate", plate, also(ref, facing), n.url, plate.removeprefix("Plate "), ref)
        elif not run or n.said != _title(run):      # the map, which is a page of the book below
            row("leaf", n.said, begins.get(ref, ""), n.url, ref)

    # The Contents: what is read as one page, what holds several, and the sections of one.
    at, level = stores.heading_urls(root), chapters.level(root)
    opened = {r["toc_id"]: r for r in runs if r.get("toc_id")}
    under: dict[int, str] = {}
    for e in load_toc(root):
        # The front matter stands beside the chapters and holds none of them.
        e, deep = chapters.shown(e), max(e.get("level") or 0, 1)
        n = str(e.get("number") or "")
        said = f"{n}. {_title(e)}" if n else _title(e)
        if not e.get("id"):
            continue
        kind = ("part" if not e.get("level") or deep < level else "section" if deep > level
                else "chapter" if level == 1 else "text")
        note = next((under[d] for d in sorted(under, reverse=True) if d < deep), "")
        if not note and e.get("counted_in"):        # two chapters have its number
            note = chapters.part_said(root, e["counted_in"])
        run = opened.get(e["id"])
        # A chapter is asked for in either numbering, and the alphabet as the bar calls it.
        number = folios.key(n)
        row(kind, said, note, apparatus.run_url(run) if run else at.get(e["id"], ""), n,
            str(folios.value(number)) if number else "", _title(e), e.get("title") or "",
            "Key" if run and run.get("kind") == "alphabet" else "")
        under = {d: s for d, s in under.items() if d < deep} | {deep: said}

    # The figures that have a number of their own: on a plate they start again at 1.
    for n, hits in stores.by_number(root).items():
        hits = [h for h in hits if not names[h["ref"]].said.startswith("Plate ")]
        if len(hits) == 1:
            ref = hits[0]["ref"]
            caption = next((_NUMBERED.sub("", f["caption"]) for f in stores.figure_boxes(ref, root)
                            if f["key"] == hits[0]["key"]), "")
            row("figure", f"Fig. {n}", f"{names[ref].said} · {_cut(caption)}", names[ref].url,
                str(n), caption)

    for r in runs:                      # the lists and the texts nothing in the Contents opens
        if not r.get("toc_id"):
            row("page of the book", "Contents" if r.get("kind") == "toc" else _title(r), "",
                apparatus.run_url(r), r.get("title") or "",
                *(ref for ref in r["refs"] if not names[ref].n and names[ref].said == _title(r)))
    fixed = [("Encyclopedia", "/entities"), ("Lexicon", "/lexicon"), ("Atlas", "/atlas"),
             ("Notices and supplements", "/annotations")]
    if (Path(root) / informants.PATH).exists():
        fixed.append(("Tellers", "/informants"))
    for said, url in fixed:
        row("page of the edition", said, "", url)
    for ident, note in stores.annotations(root).items():
        row(note["class"], note["title"], "", f"/{addresses.annotation(ident)}")

    store, stem = stores.load(root), layout.stem(root)
    for ident, rec in store.items():
        row(rec["class"], rec["canonical"], "", f"/{addresses.entity(ident)}",
            *(a["form"] for a in rec["aliases"] if a["text"] in ("", stem)))
    # A card goes by its one name and is found by every spelling, as an entry is.
    named = stores.cards(root)
    for ident, card in disambiguations(alias_index(store)).items():
        row("ambiguous term", (named.get(ident) or {}).get("title") or card["forms"][0],
            ", ".join(store[i]["canonical"] for i in card["ids"]),
            f"/{addresses.entity(ident)}", *card["forms"])

    from .edition import _forms
    means = stores.dictionary(root)
    for f in _forms(root):
        m = meaning(means, f["form"])
        row("word", f["form"], _cut(in_short(m)) if m else "",
            f"/{addresses.lexicon(f['form'])}")
    return rows


def words(root: Path) -> dict[str, list]:
    """The book's text as a reader has it, corrected, for the bar to search: `pages`, `[what it
    is called, where it is]` each, and `text`, `[a passage, [at, page, at, page …]]`, a paragraph
    whole across a page turn, a note or a caption. Of a translated book the English too.

    On a leaf several runs share, a passage is at the run that shows it, and such a leaf is in
    `pages` once for each."""
    from .edition import _shared_parts, run_with
    root = Path(root)
    named = stores.page_names_of(root)
    pages = {(ref, ""): i for i, ref in enumerate(r for r, n in named.items() if n.url)}
    urls = [[named[r].said, named[r].url] for r, _ in pages]
    parts = lru_cache(maxsize=None)(lambda ref: _shared_parts(ref, root))

    def page(ref: str, said: str) -> int:
        """Where in `pages` these words of a leaf are; -1 for a leaf that is not shown."""
        first = pages.get((ref, ""), -1)
        run = run_with(parts(ref), said) if first >= 0 else None
        if run is None or run is parts(ref)[0][0]:
            return first
        if (ref, run["id"]) not in pages:
            pages[ref, run["id"]] = len(urls)
            name = named[ref]
            urls.append([name.said, f"{apparatus.run_url(run)}#{name.url.partition('#')[2]}"])
        return pages[ref, run["id"]]

    found: list[tuple[str, str, list[int]]] = []
    for p in _passages(root):
        text, at, on = "", [], ""
        n = 0
        on_leaf: dict[str, list[str]] = {}
        for ref, _line, _rank, count in p["at"]:
            on_leaf.setdefault(ref, []).extend(p["words"][n:n + count])
            n += count
        n = 0
        for ref, _line, _rank, count in p["at"]:
            if ref != on:
                at += [len(text), page(ref, " ".join(on_leaf[ref]))]
                on = ref
            text += "".join(w + " " for w in p["words"][n:n + count])
            n += count
        if -1 not in at[1::2]:
            found.append((p["at"][0][0], text.rstrip(), at))
    for doc in _translated(root):
        ref = doc["ref"]
        if (ref, "") in pages:
            found += [(ref, said, [0, page(ref, said)]) for u in doc["units"]
                      if (said := _english(u.get("en") or ""))]
    found.sort(key=lambda f: parse_ref(f[0]))
    return {"pages": urls,
            "text": [[text, at] for _, text, at in found]}


def _english(en: str) -> str:
    """A block's English without the marks no reader sees (`english_text`)."""
    en = MARK.sub(r"\2", INLINE_NOTE.sub("", unicodedata.normalize("NFD", en)))
    return " ".join(en.split())


# --------------------------------------------------------------------- one file, sent

class Packed(NamedTuple):
    tag: str
    raw: bytes
    small: bytes


#: This code as it was started with, not as the file now is: a server left running while it is
#: changed would keep what the old makes under the new one's name.
_CODE = hashlib.blake2b(Path(__file__).read_bytes(), digest_size=8).digest()


def _keeps(root: Path) -> bool:
    """Has this tree a place for what is derived? One is not made for it: a new folder in a
    text is a change to it, and its site would be built again."""
    return (root / "mz").is_dir()


def _key(root: Path) -> str:
    """The stores the files are made of beyond what `text.glance` tells, and this code, which
    `kept` does not watch."""
    files = [*stores._runs_files(root), *stores._annotation_files(root),
             *stores._translation_files(root)]
    return (_CODE + stores.stamp(files) + stores._entity_key(root)
            + stores._meanings_key(root)).hex()


@lru_cache(maxsize=8)
def _packed(root: str, name: str, seen: str, key: str) -> Packed:
    made = FILES[name]
    of: Any = gathered(Path(root), f"mz/{name}.json", seen, "harness.web.omnibar",
                       f"the omnibar's {name}", lambda: made(Path(root)), also=key) \
        if _keeps(Path(root)) else made(Path(root))
    raw = json.dumps(of, ensure_ascii=False, separators=(",", ":")).encode()
    return Packed(hashlib.blake2b(raw, digest_size=12).hexdigest(), raw,
                  gzip.compress(raw, 6, mtime=0))


#: The files the bar fetches, by the name each is served and kept under.
FILES: dict[str, Callable[[Path], Any]] = {"places": places, "words": words}


def send(request: Request, root: Path, name: str) -> Response:
    """The file, or a 304 where the browser's copy is this one."""
    root = Path(root).resolve()
    p = _packed(str(root), name, glance(root), _key(root))
    head = {"etag": f'"{p.tag}"', "cache-control": "no-cache", "vary": "accept-encoding"}
    if f'"{p.tag}"' in request.headers.get("if-none-match", "").replace("W/", ""):
        return Response(status_code=304, headers=head)
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(p.small, media_type="application/json",
                        headers=head | {"content-encoding": "gzip"})
    return Response(p.raw, media_type="application/json", headers=head)
