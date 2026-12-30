#!/usr/bin/env python3
"""Fetch each entity's picture — which Commons file, and what the card owes it —
into `edition/entity-images.json`.

**The picture is Wikidata's P18 for the item the entry already names**, never a search or
a match: the identification is the human's `link: wikidata:Q…`. So the pick is a rule's,
`#mz`, and the card says "via Wikidata". An editor who disagrees writes
`image: commons:<file>` in the entry, which this fetches the same way, or `image: none`,
which it skips.

**Several P18 claims are resolved by rank and then by order.** A preferred claim beats a
normal one and a deprecated one is never taken; among equals the first wins and the row
reads `of N`, which is no judgement and is the row a human should open.

**The licence is checked before a row is written** (`pictures.LICENCE`): public domain,
CC0, CC BY, CC BY-SA, copyrighted free use. A file outside that is reported and left off,
and its P18 with it, so the card shows nothing it cannot attribute.

**A failed lookup keeps the row it had**, marked `!`: nothing is dropped that was not
positively answered.

The card hotlinks the thumbnail, so a change on Commons is served before this knows.
Re-running reports it: `~` is a file, sha1 or licence that moved. The bytes are fetched for
the EPUB alone, by `--keep`, into a folder git ignores (`pictures.KEPT`).

Wikidata and Commons are live, so this is a `tools/` script and not a harness verb. Run it
in the project environment: `uv run python tools/entity_images.py`.

    tools/entity_images.py               report: what would change, and why
    tools/entity_images.py --commit      write the ledger
    tools/entity_images.py --only taxon:ursus   of these entries alone
    tools/entity_images.py --keep        fetch the EPUB's copies of what the ledger names
"""
from __future__ import annotations

import argparse
import datetime
import sys
import time
import unicodedata
from pathlib import Path

from lxml import html as lhtml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import pictures  # noqa: E402
from harness.atomic import write_atomic  # noqa: E402
from harness.entities import load  # noqa: E402
from harness.layout import shared  # noqa: E402
from harness.picture_names import file_key  # noqa: E402
from tools.gazetteer import _get, entities  # noqa: E402

COMMONS = "https://commons.wikimedia.org/w/api.php"

#: The thumbnail width asked for, in px. **Keep to one of Wikimedia's standard steps**,
#: which its thumbnailer serves from cache. The card displays it smaller.
WIDTH = 330

_META = "LicenseShortName|LicenseUrl|Artist|AttributionRequired"


def choose(claims: list[tuple[str, str]]) -> tuple[str, int]:
    """(file, how many it was chosen among). Preferred, else normal; never
    deprecated; first among equals."""
    live = [(r, f) for r, f in claims if r != "deprecated"]
    pool = [f for r, f in live if r == "preferred"] or [f for _, f in live]
    return (pool[0] if pool else ""), len(pool)


def text_of(fragment: str) -> str:
    """Commons' HTML credit as one line of text. Empty in, empty out."""
    if not fragment.strip():
        return ""
    el = lhtml.fragment_fromstring(fragment, create_parent="div")
    return " ".join(el.text_content().split())


def row_of(ii: dict, today: str) -> dict:
    """One `imageinfo` result → a ledger row, in `pictures.FILE_FIELDS` order."""
    em = ii.get("extmetadata") or {}

    def meta(k: str) -> str:
        return str((em.get(k) or {}).get("value", ""))

    return {
        "page": ii["descriptionurl"],
        "thumb": ii.get("thumburl") or ii["url"],
        "width": ii.get("thumbwidth") or ii["width"],
        "height": ii.get("thumbheight") or ii["height"],
        "sha1": ii["sha1"],
        "licence": text_of(meta("LicenseShortName")),
        "licence_url": meta("LicenseUrl"),
        "artist": text_of(meta("Artist")),
        "attribution_required": meta("AttributionRequired") == "true",
        "retrieved": today,
    }


def imageinfo(keys: list[str], today: str, get=_get) -> dict[str, dict]:
    """Ledger key → `{"row": …}`, `{"missing": True}` or `{"failed": why}`.

    Fifty titles a call, the API's limit. Titles go out NFC, which is what MediaWiki
    stores; the answer is mapped back through the API's own `normalized` and `redirects`
    lists, so a title the server folded differently from `file_key` still finds its row.
    """
    out: dict[str, dict] = {}
    for i in range(0, len(keys), 50):
        chunk = keys[i:i + 50]
        asked = {"File:" + unicodedata.normalize("NFC", k): k for k in chunk}
        try:
            r = get({"action": "query", "prop": "imageinfo", "redirects": 1,
                     "titles": "|".join(asked),
                     "iiprop": "url|sha1|size|extmetadata",
                     "iiurlwidth": WIDTH, "iiextmetadatafilter": _META},
                    api=COMMONS)
        except Exception as e:                            # noqa: BLE001
            print(f"  ! imageinfo {chunk[0]}…: {e}", file=sys.stderr)
            out.update({k: {"failed": str(e)} for k in chunk})
            continue
        q = r.get("query") or {}
        hop = {m["from"]: m["to"]
               for m in (q.get("normalized") or []) + (q.get("redirects") or [])}
        pages = {p["title"]: p for p in (q.get("pages") or {}).values()}
        for title, k in asked.items():
            seen = set()
            while title in hop and title not in seen:
                seen.add(title)
                title = hop[title]
            p = pages.get(title)
            if p is None or "missing" in p or not p.get("imageinfo"):
                out[k] = {"missing": True}
            else:
                out[k] = {"row": row_of(p["imageinfo"][0], today)}
    return out


def sweep(store: dict, prior: dict, items: dict, info: dict,
          others: list[dict] | None = None) -> tuple[dict, list[dict]]:
    """The new ledger, and one report row per entry it touches, and per picture of
    `others` (`pictures.elsewhere`) on Commons. No network.

    `items` is `gazetteer.entities` over the QIDs; `info` is `imageinfo` over the files.
    """
    p18: dict[str, str] = {}
    chosen: dict[str, str] = {}      # the pick, before any refusal drops it
    notes: dict[str, str] = {}
    failed: set[str] = set()
    for rec in store.values():
        q = pictures.qid(rec)
        if rec["class"] not in pictures.IMAGE_CLASSES or rec["image"] or not q:
            continue
        got = items.get(q)
        if got is None:
            notes[q] = "item not found"
        elif "failed" in got:
            failed.add(q)
            if q in prior["p18"]:
                p18[q] = prior["p18"][q]
        else:
            f, n = choose(got["p18"])
            if f:
                p18[q] = chosen[q] = file_key(f)
                if n > 1:
                    notes[q] = f"of {n}"
            else:
                notes[q] = "no P18"

    files: dict[str, dict] = {}
    refused: dict[str, str] = {}
    for k, got in info.items():
        if "failed" in got:
            failed.add(k)
            if k in prior["files"]:
                files[k] = prior["files"][k]
        elif "missing" in got:
            refused[k] = "not on Commons"
        elif not pictures.licence_ok(got["row"]["licence"]):
            refused[k] = f"licence {got['row']['licence']!r} refused"
        else:
            row, was = got["row"], prior["files"].get(k)
            # `retrieved` moves only with the row, so an unchanged Commons is an
            # unchanged file.
            if was and {**was, "retrieved": ""} == {**row, "retrieved": ""}:
                row = was
            files[k] = row
    # A P18 kept through a failed item lookup was never asked of Commons, so
    # its file row comes through with it.
    for q in failed & set(p18):
        f = p18[q]
        if f not in info and f in prior["files"]:
            files[f] = prior["files"][f]
    # A P18 whose file was refused goes too: a QID pointing at no row is an
    # `entity check` error.
    p18 = {q: f for q, f in p18.items() if f in files}
    new = {"p18": p18, "files": files}

    rows = []
    for rec in [*sorted(store.values(), key=lambda r: r["id"]), *(others or [])]:
        if rec.get("class", pictures.IMAGE_CLASSES[0]) not in pictures.IMAGE_CLASSES \
                or rec["image"] == "none":
            continue
        if pictures.split(rec["image"])[0] not in ("", "commons"):
            continue                  # served from here: nothing to fetch
        q = pictures.qid(rec)
        if not (q or rec["image"]):
            continue
        override = rec["image"][8:]
        key = override or chosen.get(q) or p18.get(q, "")
        a, b = pictures.resolve(rec, prior), pictures.resolve(rec, new)
        if (q in failed and not override) or key in failed:
            mark = "!"
        elif not a and b:
            mark = "+"
        elif a and not b:
            mark = "-"
        elif a and b and any(a[k] != b[k] for k in ("file", "sha1", "licence")):
            mark = "~"
        elif b:
            mark = "="
        else:
            mark = " "
        note = refused.get(key) or ("" if override else notes.get(q, ""))
        rows.append({"mark": mark, "id": rec["id"], "file": key,
                     "licence": (b or {}).get("licence", ""), "note": note,
                     "wikipedia": any(ln.startswith("wikipedia:")
                                      for ln in rec.get("links", ()))})
    return new, rows


def merged(new: dict, prior: dict, some: list[dict], store: dict, others: list[dict]) -> dict:
    """The ledger after a run over `some` entries of the store: their rows are `new`'s and
    every other is as it was, but for a file nothing shows any more."""
    asked = {pictures.qid(r) for r in some}
    p18 = {**{q: f for q, f in prior["p18"].items() if q not in asked}, **new["p18"]}
    shown = {*p18.values(), *(r["image"][8:] for r in [*store.values(), *others]
                              if r["image"].startswith("commons:"))}
    files = {**prior["files"], **new["files"]}
    return {"p18": p18, "files": {f: row for f, row in files.items() if f in shown}}


def _fetch(url: str):
    """One picture, paced, under a client name that says nothing of whose it is."""
    import requests
    time.sleep(1)
    return requests.get(url, headers={"User-Agent": "entity-images/1.0"}, timeout=60)


def keep(root: Path, get=_fetch) -> tuple[int, list[str]]:
    """Fetch the copy of every Commons picture an entry shows that is not here yet
    (`pictures.kept`): `(how many, what failed and why)`. **Told to wait, it waits as long
    as it is told; told again, it stops**, and the next run goes on from there."""
    ledger = pictures.load(root)
    want = {p["file"]: p for r in [*load(root).values(), *pictures.elsewhere(root)]
            if (p := pictures.resolve(r, ledger)) and not p.get("local")}
    got, failed = 0, []
    for f, row in sorted(want.items()):
        path = pictures.kept(row, root)
        if path.exists():
            continue
        try:
            url = pictures.full_url(f, pictures.KEPT_WIDTH)
            r = get(url)
            if r.status_code == 429:
                after = r.headers.get("Retry-After", "")
                time.sleep(int(after) if after.isdigit() else 60)
                r = get(url)
            if r.status_code == 429:
                failed.append(f"{f}: still told to wait; run this again later for the rest")
                break
            r.raise_for_status()
        except OSError as e:              # every `requests` error is one
            failed.append(f"{f}: {e}")
            continue
        kind = r.headers.get("Content-Type", "")
        if not kind.startswith("image/"):
            failed.append(f"{f}: {kind or 'no type'}, not a picture")
            continue
        write_atomic(path, r.content)
        got += 1
    return got, failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--commit", action="store_true",
                    help="write edition/entity-images.json")
    ap.add_argument("--keep", action="store_true",
                    help="fetch the copies an EPUB is made with, and nothing else")
    ap.add_argument("--only", action="append", metavar="ENTRY", default=[],
                    help="ask about this entry, and leave the rest of the ledger as it is; "
                         "repeatable")
    a = ap.parse_args(argv)
    if a.keep:
        got, failed = keep(a.root)
        print(f"{got} fetched into {shared(a.root, pictures.KEPT)}, {len(failed)} failed",
              *failed, sep="\n")
        return 1 if failed else 0

    whole = store = load(a.root)
    if gone := [i for i in a.only if i not in whole]:
        ap.error(f"no such entry: {', '.join(gone)}")
    prior = pictures.load(a.root)
    today = datetime.date.today().isoformat()
    everywhere = others = pictures.elsewhere(a.root)
    if a.only:
        store, others = {i: whole[i] for i in a.only}, []
    qids = sorted({pictures.qid(r) for r in store.values()
                   if r["class"] in pictures.IMAGE_CLASSES
                   and not r["image"] and pictures.qid(r)})
    print(f"  {len(qids)} items on Wikidata …", file=sys.stderr)
    items = entities(qids)
    keys = {file_key(choose(v["p18"])[0])
            for v in items.values() if "failed" not in v and choose(v["p18"])[0]}
    keys |= {r["image"][8:] for r in store.values()
             if r["image"].startswith("commons:")
             and r["class"] in pictures.IMAGE_CLASSES}
    keys |= {r["image"][8:] for r in others if r["image"].startswith("commons:")}
    print(f"  {len(keys)} files on Commons …", file=sys.stderr)
    info = imageinfo(sorted(keys), today)
    new, rows = sweep(store, prior, items, info, others)
    if a.only:
        new = merged(new, prior, list(store.values()), whole, everywhere)

    for r in rows:
        if r["mark"] == " " and not r["note"]:
            continue
        print(f"{r['mark']} {r['id']:<40} {r['file'][:60]:<60} "
              f"{r['licence']:<14} {r['note']}")
    tally = {m: sum(1 for r in rows if r["mark"] == m) for m in "+~-=!"}
    no_p18_wp = sum(1 for r in rows if r["note"] == "no P18" and r["wikipedia"])
    print(f"\n{len(new['files'])} pictures · " + " ".join(
        f"{m}{n}" for m, n in tally.items() if n)
        + f" · no P18 but a Wikipedia article: {no_p18_wp}")
    if tally["!"]:
        print(f"{tally['!']} lookup(s) FAILED — their prior rows are kept, "
              f"nothing was dropped on their account", file=sys.stderr)
    if a.commit:
        path = shared(a.root, pictures.LEDGER)
        write_atomic(path, pictures.dump(new))
        print(f"wrote {path}")
    else:
        print("report only; --commit writes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
