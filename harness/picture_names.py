"""How a picture is named, wherever one stands (`docs/edition.md`, "Pictures"): the grammar of
the `image`, `image-source` and `image-caption` fields, read off no store. What a name leads
to is `pictures`'. A leaf, so `layout` can hold a manifest's cover to it.
"""
from __future__ import annotations

import re
import unicodedata

#: What may follow each kind's prefix. A Commons title, never a URL: the store holds the
#: identifier and the card holds the address, as for `link:`.
KINDS = {
    "fig": re.compile(r"^(?P<stem>[a-z][a-z0-9-]*?)-(?P<ref>\d+-\d{3})/(?P<key>\w+)$"),
    "leaf": re.compile(r"^(?P<stem>[a-z][a-z0-9-]*?)-(?P<ref>\d+-\d{3})$"),
    "file": re.compile(r"^(?!/)(?!(?:.*/)?\.\.(?:/|$)).+$"),
    "commons": re.compile(r"^(?!File:)[^/|#<>\[\]{}]+\.[A-Za-z0-9]+$"),
}
#: The three fields, as a file spells them, and the key a parsed record has each under.
FIELDS = {"image": "image", "image-source": "image_source", "image-caption": "image_caption"}

#: The most letters a picture's alternative text runs to: Kindle's limit.
ALT = 140


def file_key(title: str) -> str:
    """A Commons title as the ledger keys it: NFD, underscores, first letter up.

    MediaWiki folds all three, so `Canis lupus.jpg` and `canis_lupus.jpg` are one file and
    must be one ledger row. NFD because `edition/*.json` is inside `corpus normalize`'s
    scope; the tool turns it back into NFC for the API.
    """
    t = unicodedata.normalize("NFD", title.strip()).replace(" ", "_")
    if t[:5].lower() == "file:":
        t = t[5:]
    return t[:1].upper() + t[1:]


def split(image: str) -> tuple[str, str]:
    """`fig:chukchi-2-181/007` as `("fig", "chukchi-2-181/007")`; `("", "")` for none."""
    kind, sep, what = image.partition(":")
    return (kind, what) if sep else ("", "")


def image_value(raw: str) -> str:
    """An `image` field's value, checked. Raises ValueError with the reason."""
    if raw == "none":
        return raw
    kind, what = split(raw)
    if kind not in KINDS or not KINDS[kind].match(what):
        raise ValueError(
            f"`image: {raw}` — `fig:<book>-PP-NNN/<key>`, `leaf:<book>-PP-NNN`, "
            f"`file:<path>` (one kept here: relative, never above the workspace), "
            f"`commons:<file title>` (no `File:`, not a URL), or an entry's `none`")
    return f"commons:{file_key(what)}" if kind == "commons" else raw


def problems(rec: dict) -> list[str]:
    """What is wrong with a parsed record's three fields together.

    **A credit is given where nothing else gives it, and nowhere else**: a kept file wants
    both, since the page can attribute only what the record says; a leaf wants a caption,
    having none; a figure's is the book's, and Commons' credit is the ledger's, so there a
    caption only adds to it."""
    image, source, caption = (rec.get(k) or "" for k in FIELDS.values())
    kind, out = split(image)[0], []
    if not kind and (source or caption):
        out.append("`image-source:` and `image-caption:` say nothing without a picture")
    if kind == "file" and not (source and caption):
        out.append(f"`image: {image}` wants `image-source:` and `image-caption:` — the "
                   f"page attributes only what the record says")
    if kind == "leaf" and not caption:
        out.append(f"`image: {image}` wants `image-caption:` — a leaf has none of its own")
    if source and kind and kind != "file":
        out.append(f"`image-source:` belongs to `image: file:…`: where `{image}` comes "
                   f"from is known")
    elif source and not re.match(r"https?://", source, re.I):
        out.append(f"`image-source: {source}` is not an http or https URL")
    return out


def record(given: dict, what: str = "") -> dict:
    """The three fields off a JSON object that spells them as an entry does (`FIELDS`),
    as a parsed record has them. `what` names it in a message. ValueError if it is no
    picture: such an object is there to name one."""
    if not isinstance(given, dict) or set(given) - set(FIELDS) \
            or not all(isinstance(v, str) for v in given.values()) \
            or given.get("image", "none") == "none":
        raise ValueError(f"{what}: a picture is `image`, with `image-source` and "
                         f"`image-caption` where it needs them; got {given!r}")
    rec = {to: given.get(k, "") for k, to in FIELDS.items()} | {"id": what}
    try:
        rec["image"] = image_value(rec["image"])
    except ValueError as e:
        raise ValueError(f"{what}: {e}") from None
    if why := problems(rec):
        raise ValueError(f"{what}: {why[0]}")
    return rec
