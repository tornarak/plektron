"""A picture the edition hangs on something: a book's cover, a chapter's head, an entry, an
annotation. **One way to name one, the same in all four**: three fields, `image`,
`image-source` and `image-caption`, whose `image` is

    fig:STEM-PP-NNN/KEY    a figure of a book here, as `leaf edit` boxed it
    leaf:STEM-PP-NNN       a whole leaf of one
    file:PATH              a file kept here, under the text or its workspace
    commons:TITLE          a file on Wikimedia Commons
    none                   an entry's only: no picture, whatever Wikidata has

The grammar is `picture_names`'; here `missing` says whether the thing named is there,
`resolve` what to show, `at` where it is served from, and `source_path` the file.

**A figure says for itself what it is**: its caption is the book's where the record gives
none, and its crop is already upright (`figures.turns`), so no record states a turn.

**Commons' bytes stay there.** The card hotlinks a Commons thumbnail, and an
EPUB, which cannot, is made with copies no repository holds (`kept`). The repository holds
`edition/entity-images.json`, the ledger of which file each picture is and what the reader
must be told about it: author, licence, the file's own page. It is derived but tracked,
since its source is outside the repo; `tools/entity_images.py` writes it.

**Two ranks, and the card says which.** A picture reached through the entry's own `link:
wikidata:Q…` is Wikidata's P18 for that item: `#mz` and no better, since nobody here
looked at it. An `image:` line in the entity file is an editor's choice and overrides it;
`image: none` suppresses it.

**The ledger is keyed by Wikidata and by Commons, never by entity id**, which `entity
rename` changes and a QID or a file title survives.

Imports only `layout` and leaves at the top, to stay out of any import cycle: the stores'
checks and the card all read it.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote

from . import picture_text
from .layout import PROJECT_JSON, shared, site_base, stem, workspace_texts
from .picture_names import FIELDS, KINDS, problems, record, split

LEDGER = "edition/entity-images.json"
#: The copies of Commons' files an EPUB is made with. Derived and ignored:
#: `tools/entity_images.py --keep` fetches them, and nothing else here goes out for one.
KEPT = "cache/commons"
KEPT_WIDTH = 500

#: The classes that get a picture, applied at render from the entry's current class.
#: Never `being:`: a spirit or a disease is filed under an editorial reading (`iteˊyun` at
#: *Trichinellosis*), and its item's picture would illustrate the reading, not the being.
IMAGE_CLASSES = ("taxon", "person", "people", "place", "land", "water", "river",
                 "sky")

#: The licences a picture may carry, as Commons spells `LicenseShortName`.
#: Public domain, CC0, CC BY / CC BY-SA at any version and port, and Commons'
#: "Copyrighted free use". **Narrower than Commons on purpose**: a figcaption naming the
#: author and linking the licence satisfies these, and is not known to satisfy GFDL's
#: full-text requirement or a bespoke "Attribution" template. The tool reports a refused
#: file, and the card shows none.
LICENCE = re.compile(
    r"^(?:public domain|pd(?:[- ].*)?|cc0(?: 1\.0)?|cc[- ]by(?:-sa)? \d\.\d(?: [a-z-]+)?"
    r"|copyrighted free use)$",
    re.I)

#: One file's row. Closed, so a hand-edited row missing a field is a defect
#: `entity check` names rather than a card that renders "None".
FILE_FIELDS = ("page", "thumb", "width", "height", "sha1", "licence",
               "licence_url", "artist", "attribution_required", "retrieved")

#: The width the lightbox asks for, in pixels. **Through `Special:FilePath`, never a thumb
#: URL**: a thumb wider than its source is an error, where `FilePath` serves the original.
#: A standard step, for `tools/entity_images.py`'s reason.
LIGHTBOX = 1920
_FILEPATH = "https://commons.wikimedia.org/wiki/Special:FilePath/"

#: Every chapter's own picture, keyed by ToC id, in one file of the text's.
CHAPTER_IMAGES = "edition/chapter_images.json"


def licence_ok(name: str) -> bool:
    return bool(LICENCE.match(name.strip()))


def chapters(root: Path) -> dict[str, dict]:
    """Every chapter's own picture, by ToC id."""
    p = Path(root) / CHAPTER_IMAGES
    if not p.exists():
        return {}
    return {tid: record(given, f"{CHAPTER_IMAGES} {tid}")
            for tid, given in json.loads(p.read_text(encoding="utf-8"))["images"].items()}


def of(rec: dict) -> dict:
    """An annotation's picture as a record of its own, with no class for `resolve` to read."""
    return {k: rec[k] for k in ("id", *FIELDS.values())}


def elsewhere(root: Path) -> list[dict]:
    """Every picture of the workspace that is no entry's: each text's cover, chapters and
    annotations. The ledger is shared, so what it must hold is asked of all of them."""
    return [r for t in workspace_texts(root) if (t / PROJECT_JSON).exists() for r in hung(t)]


def hung(root: Path) -> list[dict]:
    """The pictures of one text that are no entry's."""
    from . import annotations, layout
    return [*(r for r in (layout.image(root),) if r), *chapters(root).values(),
            *(of(r) for r in annotations.load(root).values() if r["image"])]


def _in_a_book(image: str, root: Path) -> tuple[str, Path | None, str, str] | None:
    """A figure or a leaf as `(book's stem, its root, ref, key)`, the root None where no text
    here is that; None for a picture that is neither."""
    kind, what = split(image)
    m = KINDS[kind].match(what) if kind in ("fig", "leaf") else None
    if m is None:
        return None
    name, ref, *key = m.groups()
    return (name, next((t for t in workspace_texts(root) if stem(t) == name), None), ref,
            key[0] if key else "")


def books(root: Path) -> set[Path]:
    """Every text a figure or a leaf shown on this one's pages is taken from."""
    from . import annotations, entities, layout
    named = [*entities.load(root).values(), *annotations.load(root).values(),
             *chapters(root).values(), layout.image(root) or {}]
    at = [_in_a_book(image, root) for image in {r.get("image", "") for r in named}]
    return {got[1].resolve() for got in at if got and got[1]}


def source_path(image: str, root: Path) -> Path | None:
    """The file behind a picture that is here, whether or not it is there now; None for
    Commons' and for a book this workspace has not got."""
    kind, what = split(image)
    if kind == "file":
        return shared(root, what)
    if (got := _in_a_book(image, root)) is None or got[1] is None:
        return None
    _name, t, ref, key = got
    if kind == "fig":
        from .figures import crop_source
        return crop_source(ref, key, t)[0]
    return t / "scans" / f"{what}.png"


def missing(image: str, root: Path) -> str:
    """Why the thing a picture names is not there, or "". A figure is looked for among the
    boxes and a leaf among the book's, never as a file: `scans/` is in no clone."""
    kind, what = split(image)
    if kind == "file":
        return "" if shared(root, what).is_file() else f"`image: {image}` — no such file"
    if (got := _in_a_book(image, root)) is None:
        return ""
    name, t, ref, key = got
    if t is None:
        return f"`image: {image}` — no text here is `{name}`"
    return "" if kind == "leaf" or _figure(t, ref, key) else (
        f"`image: {image}` — no picture is boxed as {key} on {ref}")


def _figure(root: Path, ref: str, key: str) -> dict | None:
    from .figures import paired, zone_suffix
    return next((f for f in paired(ref, root)["figures"]
                 if zone_suffix(f["zone_id"]) == key), None)


def qid(rec: dict) -> str:
    """The entry's Wikidata item, or "". The first `link: wikidata:` row."""
    for ln in rec.get("links", ()):
        kind, _, rest = ln.partition(":")
        if kind == "wikidata":
            return rest.strip()
    return ""


def load(root: Path = Path(".")) -> dict:
    """The ledger. **Absent is empty**: before the tool's first run there are no
    pictures."""
    p = shared(root, LEDGER)
    if not p.exists():
        return {"p18": {}, "files": {}}
    got = json.loads(p.read_text(encoding="utf-8"))
    return {"p18": got.get("p18", {}), "files": got.get("files", {})}


def dump(ledger: dict) -> str:
    """The ledger as written: sorted, two-space, one field per line — the shape
    `corpus normalize` reads JSON in."""
    out = {"p18": dict(sorted(ledger["p18"].items())),
           "files": {k: ledger["files"][k] for k in sorted(ledger["files"])}}
    return unicodedata.normalize(
        "NFD", json.dumps(out, ensure_ascii=False, indent=2)) + "\n"


def resolve(rec: dict, ledger: dict) -> dict | None:
    """The picture a record shows, or None.

    An editor's `image` line beats the rule, and `none` beats both. Only an entry has a
    class, and with it a Wikidata item and a list of classes that may show one.

    `local` is one served from here, which `at` finishes; Commons' is the ledger's row.
    """
    if rec["image"] == "none" or rec.get("class", IMAGE_CLASSES[0]) not in IMAGE_CLASSES:
        return None
    kind, what = split(rec["image"])
    caption = rec.get("image_caption") or ""
    if kind and kind != "commons":
        return {"file": what, "kind": kind, "image": rec["image"], "source": "editor",
                "local": True, "page": rec.get("image_source") or "", "caption": caption}
    if kind:
        f, source = what, "editor"
    else:
        f, source = ledger["p18"].get(qid(rec), ""), "wikidata:P18"
    row = ledger["files"].get(f)
    if not row:
        return None
    return {**row, "file": f, "kind": "commons", "image": f"commons:{f}", "source": source, "caption": caption,
            "full": full_url(f)}


#: A picture made of others names each file before its author.
_FILE = re.compile(r"^.*?\.(?:jpe?g|png|svg|gif|tiff?): ?", re.I)


def author(said: str) -> str:
    """Commons' author field as a credit line: the name, without what its templates and
    signatures leave round it. **Of a picture made of several, the first and "others"**: the
    page the credit links has them all. The ledger keeps the field as it came."""
    s = re.sub(r"No machine-readable author provided\. (\S+?)(?:~\w+)? assumed.*", r"\1", said)
    s = re.sub(r"(?:Anonymous|Unknown author)(?=Unknown author)", "", s)
    s = re.sub(r"https?://www\.flickr\.com/photos/([^/\s]+)/?", r"\1, Flickr", s)
    s = re.sub(r"This image was created by user (.+?) at Mushroom Observer.*",
               r"\1, Mushroom Observer", s)
    s = re.sub(r"\s*\((?:talk|loading|https?:[^)]*|Telegram:[^)]*)\)", "", s)
    s = re.sub(r"\s*\([^()]*\d{4}[^()]*\), photographe$", "", s)
    s = re.sub(r"^\W*\?\?\s*", "", s).replace("Coadt", "Coast")
    s = re.sub(r"^derivative work: ", "", s)
    whole, s = s, re.sub(r"^creator of composite, |; original authors.*", "", _FILE.sub("", s, count=1))
    s = re.split(r" \S*(?:_\S*|\.(?:jpe?g|png|svg)): | derivative work: ", s, flags=re.I)[0]
    s = re.sub(r"^user:", "", s, flags=re.I)
    if whole != s and re.search(r"\.(?:jpe?g|png|svg): |; original authors", whole, re.I):
        s += " and others"
    return s.strip().rstrip(",") or "Unknown author"


def at(pic: dict | None, root: Path, served: str, widths: tuple[int, int],
       base: str = "") -> dict | None:
    """`resolve`'s answer with its addresses and what is said of it filled in: `thumb` and
    `full`, one served here as `SERVED-WIDTH.jpg` at the two `widths`; for a figure or a
    leaf its `page`, where the book shows it, and the book's caption; and `credit`, what
    the link to `page` says; and `alt`, what it shows, blank where nobody has said. `base` is the served text's own."""
    if pic is None:
        return None
    said = picture_text.said(root).get(pic["image"])
    pic = pic | {"alt": said.full if said else ""}
    if not pic.get("local"):
        return pic | {"credit": "Wikimedia Commons", "artist": author(pic["artist"])}
    out = pic | {"thumb": f"{served}-{widths[0]}.jpg", "full": f"{served}-{widths[1]}.jpg",
                 "credit": "source"}
    if (got := _in_a_book(pic["image"], root)) is None:
        return out
    _name, t, ref, key = got
    if t is None:
        return None
    own = Path(t).resolve() == Path(root).resolve()
    if pic["kind"] == "fig" and not pic["caption"]:
        out["caption"] = (_figure(t, ref, key) or {}).get("caption", "")
    from .web.stores import work
    return out | {"page": f"{base if own else site_base(t)}/page/{ref}", "inside": True,
                  "credit": "in the book" if own else work(t)["short"]}


def full_url(f: str, width: int = LIGHTBOX) -> str:
    """Where Commons serves the file `f` at `width`, or at its own if that is less."""
    return f"{_FILEPATH}{quote(unicodedata.normalize('NFC', f))}?width={width}"


def kept(row: dict, root: Path = Path(".")) -> Path:
    """Where the copy of a ledger row's file is that an EPUB holds, which a reader opens
    with no network. By the file's sha1, so one changed on Commons is asked for again."""
    return shared(root, KEPT) / row["sha1"]


def held(rec: dict | None, root: Path) -> Path | None:
    """The file here of the picture a record shows, Commons' being the copy `kept` of it;
    None where it shows none. What a thing made to be read offline is made with."""
    pic = resolve(rec, load(root)) if rec else None
    if pic is None:
        return None
    return source_path(rec["image"], root) if pic.get("local") else kept(pic, root)


def audit(store: dict, ledger: dict, root: Path = Path("."),
          others: list[dict] | None = None) -> tuple[list[str], list[dict]]:
    """`entity check`'s half for pictures: (errors, rows to report). `others` is
    `elsewhere`'s, whose Commons files the one ledger holds too.

    **The licence gate here is one witness, not two**: the tool applied the same pattern
    before it wrote, so this catches a hand-edited row, or a pattern narrowed since.

    It cannot see Commons itself: a file overwritten after the fetch is served new under
    the old attribution until the tool re-runs.
    """
    errors: list[str] = []
    rows: list[dict] = []
    for rec in store.values():
        if rec["image"] and rec["class"] not in IMAGE_CLASSES:
            errors.append(
                f"{rec['path']}: `image: {rec['image']}` on a `{rec['class']}:` "
                f"entry. Pictures are for {', '.join(IMAGE_CLASSES)}")
        else:
            why = problems(rec) + ([m] if (m := missing(rec["image"], root)) else [])
            errors += [f"{rec['path']}: {w}" for w in why]
    named = [r for r in [*store.values(), *(others or [])]
             if split(r["image"])[0] == "commons"]
    rows += [{"id": r["id"], "file": r["image"][8:], "state": "awaiting fetch"}
             for r in named if r["image"][8:] not in ledger["files"]]
    for q, f in sorted(ledger["p18"].items()):
        if f not in ledger["files"]:
            errors.append(f"{LEDGER}: p18 {q} names {f!r}, which has no files row")
    for f, row in sorted(ledger["files"].items()):
        lacks = [k for k in FILE_FIELDS if k not in row]
        if lacks:
            errors.append(f"{LEDGER}: {f!r} lacks {', '.join(lacks)}")
        elif not licence_ok(row["licence"]):
            errors.append(
                f"{LEDGER}: {f!r} is {row['licence']!r}, outside the licences "
                f"the card can attribute (pictures.LICENCE)")
    # Orphans are reported and gate nothing: a row nothing reaches renders
    # nowhere, and the tool's next run drops it.
    linked = {qid(r) for r in store.values()
              if r["class"] in IMAGE_CLASSES and not r["image"]}
    reached = {ledger["p18"][q] for q in linked if q in ledger["p18"]} \
        | {r["image"][8:] for r in named}
    rows += [{"id": q, "file": f, "state": "orphaned p18"}
             for q, f in sorted(ledger["p18"].items()) if q not in linked]
    rows += [{"id": "", "file": f, "state": "orphaned file"}
             for f in sorted(ledger["files"]) if f not in reached]
    return errors, rows
