"""Every address the edition writes for a thing whose identity is not already one.

**An identity is not an address.** `person:bogoras` is what the stores, `@ref`,
`[[…]]` and `attaches:` hold, and it does not change. What changes is the path a
reader, a static host and an epub see: `entity/person/bogoras`. The colon is legal
in a URL and fatal almost everywhere else an address ends up — NTFS reserves it,
EPUB 3.3 OCF forbids it in a file name, and a relative `href="person:x"` is read
as the URI scheme `person` (RFC 3986 §4.2). A native form is worse: `Kuluˊči` is
a file name of combining marks and modifier letters that percent-encodes to twice
its length, and the 23 handle keys that differ only in case cannot share a disk
that folds case.

**So every address here is in `SAFE`, lowercase ASCII, and this module is the one
place that makes one.** Python and the templates call it; the scripts and the
crawler read the result off the page and never assemble one from an id. Four
spellings of one URL — raw, `encodeURI`, `encodeURIComponent`, `quote` — were what
that cost before, reconciled after the fact.

**A lexicon address is the form's hash, with a stem to read.** `lexicon(form)` is
`<stem>-<hash8>`: the first eight hex digits of SHA-256 over the NFD form, and a
legible reduction of it in front. The hash finds the form; the stem only has to
be the one this function computes. Both are functions of the form alone, which is
the property that matters: `stores.render` caches a page on its TEI bytes, and an
address computed from the form inside them can never go stale, where one computed
from `config/handle.json` — the handle key, or a stem drawn from it — would.

**The stem table is frozen.** `_STEM_LETTERS` maps the five letters of the
notation with no decomposition; everything else that is not ASCII is dropped.
Changing it renames every address it touches, so it is a table and not a rule
derived from the keying config, which can change for reasons of its own.

Imports nothing from this package: it is a leaf (`test_leaf_modules`), so any
module may ask it for an address without joining an import cycle.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable

#: Every path the edition writes, without its base. Lowercase, so no two can fold
#: together on a case-insensitive disk; no `%`, so nothing needs encoding twice.
SAFE = re.compile(r"[a-z0-9._/-]*")

#: Russian, romanized as the Library of Congress does with its diacritics left
#: off, plus the four letters the 1918 reform removed. The 1900 *Materials* is
#: titled in pre-reform Russian, so its headings' addresses read
#: `18-skazka` and not `18-сказка`. `й` and `ё` need no row: NFD splits off the
#: breve and the diaeresis, and the marks are dropped. Frozen with the rest.
_CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ж": "zh", "з": "z",
    "и": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
    "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "iu",
    "я": "ia", "і": "i", "ѣ": "e", "ѳ": "f", "ѵ": "i",
}
#: The notation's letters that NFD leaves whole and that are not ASCII. Measured
#: over every attested form: these five, plus modifier letters and marks the stem
#: drops, and the Russian above in either case. Frozen — see the module docstring.
_STEM_LETTERS = str.maketrans(
    {"ɪ": "i", "ᴇ": "e", "ʟ": "l", "ᴀ": "a", "ɵ": "o"}
    | _CYRILLIC | {k.upper(): v.capitalize() for k, v in _CYRILLIC.items()})
#: Combining marks, modifier letters (`ˊ ᵋ ᵉ`) and modifier symbols (`˙`): the
#: notation's diacritics, which a stem drops rather than spells.
_DROPPED = {"Mn", "Lm", "Sk"}
#: Hex digits of the hash. Eight keeps a collision anywhere among 1,564 forms near
#: 0.03%, which is the bar because the lexicon route looks a form up by hash alone.
HASH_DIGITS = 8


def is_safe(path: str) -> bool:
    return SAFE.fullmatch(path) is not None


def _split(ident: str) -> tuple[str, str]:
    cls, sep, slug = ident.partition(":")
    if not (sep and cls and slug):
        raise ValueError(f"{ident!r} is not a class:slug identity")
    return cls, slug


def entity(ident: str) -> str:
    """`person:bogoras` → `entity/person/bogoras`, the directory layout the store
    already uses for the file."""
    cls, slug = _split(ident)
    return f"entity/{cls}/{slug}"


def entity_class(cls: str) -> str:
    return f"entity/{cls}"


def annotation(ident: str) -> str:
    cls, slug = _split(ident)
    return f"annotation/{cls}/{slug}"


def annotation_class(cls: str) -> str:
    return f"annotation/{cls}"


def annotation_fragment(ident: str) -> str:
    """The id an annotation's block carries on a page: `ann-notice-animism`. A
    colon in an id is legal HTML and an invalid XML NCName, which an epub is."""
    cls, slug = _split(ident)
    return f"ann-{cls}-{slug}"


def shape(row: dict) -> str:
    """A shape's address is its file in `edition/geo/`, which the index already
    records (`watershed/anadyr.json`). Nothing to derive, so nothing to drift."""
    return f"geo/shape/{row['file']}"


def map_preview(ident: str) -> str:
    cls, slug = _split(ident)
    return f"map/{cls}/{slug}.png"


def cover(toc_id: str, width: int) -> str:
    """A chapter's link-preview picture: `cover/chxii-1200.jpg`. Toc ids keep the
    roman's capitals (`chXII`), which a folding disk would merge with nothing but
    which this alphabet has no room for; the route folds them back."""
    return f"cover/{toc_id.lower()}-{width}.jpg"


def chapter_ref(roman: str) -> str:
    """`See Chapter XII.` → `chapter/xii`. The route forwards a number to its named
    chapter; the printed case is not part of the address."""
    return f"chapter/{roman.lower()}"


def form_hash(form: str) -> str:
    nfd = unicodedata.normalize("NFD", form)
    return hashlib.sha256(nfd.encode("utf-8")).hexdigest()[:HASH_DIGITS]


def ascii_letters(text: str) -> str:
    """`text` read in ASCII: NFD, the notation's five letters with no decomposition
    and the Russian alphabet mapped, marks and modifier letters dropped. Case is
    kept and anything else outside ASCII passes through, for the caller to
    discard.

    **The one reading of the notation into an address**, shared by a lexicon
    stem and a heading's slug (`chapters.slugify`), so `Taˊn˙ñɪn` is `tannin`
    wherever it is read."""
    nfd = unicodedata.normalize("NFD", text).translate(_STEM_LETTERS)
    return "".join(c for c in nfd if unicodedata.category(c) not in _DROPPED)


def stem(form: str) -> str:
    """The legible part of a lexicon address: `yɪrkaˊᵋ-laˊul` → `yirka-laul`. Empty
    where nothing of the form survives (`□□`, two unread glyphs), and then the
    address is the hash alone."""
    kept = ascii_letters(form).lower()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]", "", kept)).strip("-")


def lexicon_name(form: str) -> str:
    """`<stem>-<hash8>`, or the hash alone: the card's last segment, and the name of
    an editor's note file."""
    s = stem(form)
    return f"{s}-{form_hash(form)}" if s else form_hash(form)


def lexicon(form: str) -> str:
    return f"lexicon/{lexicon_name(form)}"


def speech(form: str) -> str:
    """The form's imputed pronunciation, under its own card: speech is only ever
    offered there, so it needs no address space of its own."""
    return f"{lexicon(form)}/speech.wav"


def lexicon_hash(name: str) -> str | None:
    """The hash an address's last segment ends in, or None for one that cannot be
    a lexicon name. The route looks the form up by this, then requires the whole
    name to be `lexicon_name(form)`."""
    h = name.rsplit("-", 1)[-1]
    return h if re.fullmatch(rf"[0-9a-f]{{{HASH_DIGITS}}}", h) else None


def partial(path: str, base: str) -> str:
    """A card's fragment: its address with `/partial` after the base. The scripts
    apply the same rule to a link's `href` (`edition.js`), and the crawler restates
    it as it restates every rule a script owns (`build._derived`)."""
    if not path.startswith(base + "/"):
        raise ValueError(f"{path!r} is not under {base!r}")
    return f"{base}/partial{path[len(base):]}"


def collisions(forms: Iterable[str]) -> dict[str, list[str]]:
    """`{hash: forms}` for every hash more than one distinct form shares. Empty is
    the only acceptable answer; a caller refuses, never picks."""
    seen: dict[str, set[str]] = {}
    for f in forms:
        nfd = unicodedata.normalize("NFD", f)
        seen.setdefault(form_hash(nfd), set()).add(nfd)
    return {h: sorted(fs) for h, fs in seen.items() if len(fs) > 1}
