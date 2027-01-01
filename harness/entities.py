"""The entity store — the encyclopedia, one markdown file per entity.

**An identity is `class:slug`, always**, and the class is half the name:
`person:jochelson` is the man and a `source:` entry the book he wrote. The class stands
twice, as the directory and in the file's `#` heading; `check` compares the two, so a
moved file is an error rather than a reclassification. `docs/edition.md` has the design.

The store is the referent of every `@ref` in the corpus and the source of the aliases the
generator applies by rule. It is human-authored: a model may propose an entry, but
nothing mints one unreviewed.

**An alias says "this form, in this book, means this entity".** A human judges that once;
applying it is a rule, and `auto_forms` sets the bar for applying it without asking.

**An alias carries the language it is a name in**, from `langs.ALIAS_LANGS`. Blank means
**unstated**, which `check` counts and never gates on; a code outside the vocabulary is an
error. The column does **not** narrow `detectors.entity_forms`: an alias suppresses
`lexicon_miss` whatever language it is in.

An entry names no page that prompted it: the card derives every page the entity is
mentioned on, and `entity occurrences --all` shows an unwitnessed entry as 0 and 0.

**This store is also the corpus's proper-noun dictionary.** It suppresses `lexicon_miss`
and no other detector.

**One matcher** (`match`): `harness tei generate` links what clears the bar, `harness reading
context` shows every hit, and `harness tei validate` re-derives each `#mz` link on every
run. A second implementation of the rule could drift from it unseen.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable, Iterator
from functools import lru_cache
from pathlib import Path

from . import entity_variants, langs, names, picture_names, pictures, russian
from .addresses import sort_key
from .chapters import slugify
from .geo import index as geo_index
from .langs import ALIAS_LANGS, is_known
from .layout import (
    STEM_RE,
    citation_errors,
    native_langs,
    shared,
    stem,
    workspace_stems,
    workspace_texts,
)
from .lookup import case_variants
from .parallel import ptrack
from .rulings import UNREAD

ENTDIR = "edition/entities"

#: What a gloss holds until somebody writes one. A state of the file, and no
#: reader is told about it: a card with this gloss prints no gloss at all.
UNWRITTEN = "(unwritten)"

#: Words about the tooling, in prose a reader is shown: a path, a verb, a field.
#: Deliberately narrow, and so a floor: it cannot see a sentence about the project in
#: plain English.
APPARATUS_WORDS = re.compile(
    r"\b(?:gt|mz|tei|config)/|\bedition/|\bharness\b|\.json\b|\bcollator\b"
    r"|\b(?:this|the) store\b|\bauto: "
    r"|`(?:entity|geo|tei|ruling|corpus) [a-z]"
    r"|`(?:within|area|geo|frame|link|part-of|authority|auto):?")

#: How a paragraph says a decision is outstanding, which is what may keep it.
OPEN_ITEM = "**Open:"


def apparatus_mentions(store: dict) -> list[dict]:
    """Where a gloss or an alias note talks about the tooling. A worklist: an
    `**Open:` paragraph is a question for an editor in whatever words it needs,
    and is not reported."""
    rows = []
    for ident, rec in sorted(store.items()):
        for para in rec["gloss"].split("\n\n"):
            if not para.startswith(OPEN_ITEM) and (m := APPARATUS_WORDS.search(para)):
                rows.append({"id": ident, "where": "gloss", "hit": m.group(0)})
        rows += [{"id": ident, "where": t["form"], "hit": m.group(0)}
                 for t in rec["aliases"] if (m := APPARATUS_WORDS.search(t["note"]))]
    return rows

#: The classes an entity may have, mapped to the `<name @type>` each corresponds
#: to — or to None where the class has no name-type at all.
#:
#: `tei validate` uses the mapping to refuse a `<name type="toponym" ref="event:…">`.
#: `docs/edition.md`, "The classes", has the reasons.
#:
#: A class with no name-type links through `<rs>`, which says "this string refers to that
#: entity" and not "the page marked a proper noun here". `sky:` (stars, constellations,
#: the Milky Way) is one of them, and never `being:`: that would assert `mythonym` where
#: the page means the star.
#:
#: **There is no `language:`, and none is to be added**: every language in the book is its
#: people's, and a second claimant made "Chukchee" ambiguous wherever it stood.
#:
#: Four geographical classes: `place:` a terrestrial **point**, `land:` a terrestrial
#: **region**, `river:` a watercourse and the basin it drains, `water:` a body of standing
#: or open water. `land:` shares `place:`'s `@type`, and `river:` `water:`'s, since point
#: or region is the store's fact and never the page's.
ENTITY_CLASSES = {
    "person": "anthroponym",
    "people": "ethnonym",
    "place": "toponym",
    "land": "toponym",
    "water": "hydronym",
    "river": "hydronym",
    "animal": "zoonym",
    "being": "mythonym",
    "event": "event",
    "sky": None,
    "taxon": None,
    "institution": None,
    "source": None,
    "disambig": None,
}

#: The one derived class: a form two or more entities claim, as a referent of
#: its own. **Not an entry** — `disambiguations` makes one per collision on
#: every read, so it cannot drift from the claims that make it. A card file
#: under `disambig/` is a word's forms, members and account (`parse_card`), and
#: its claims are among those it derives from. The class is in `ENTITY_CLASSES`
#: so that `disambig:anadyr` parses as an identity like any other and every
#: caller of `split_id` accepts it.
DISAMBIG = "disambig"

#: The classes that name somewhere on the earth, and so the ones a `within:`
#: chain is *about*.
GEO_CLASSES = ("place", "land", "water", "river")


def link_tags(owner: str, over_name: bool = False, resp: str = "#mz") -> tuple[str, str]:
    """The open and close tag a rule link takes — the entity's class decides.

    **The one place the tag is chosen**: `generate._entity_spans` emits
    rule links, and a page must not disagree with the generator about its own markup.

    **A geographic link is a `<name>` carrying its type; every other link is a bare
    `<rs>`.** A `<name>` around a common noun (*the Expedition*) would invent an entity the
    book does not have; the `GEO_CLASSES`' aliases are always named things. `validate`
    refuses `#mz` on a `<name>` anywhere else.

    **The type is derived from the entry's class, never read off the page.**

    **`over_name` is the enclosure of a span the page already marked `<name>`, and it
    takes `<rs>` whatever the class**: the inner element is a reader's own witness, and a
    `#mz` `<name>` round it could state a different type. Enclosing a `<foreign>` or a
    `<term>` takes the typed `<name>` like bare prose. `docs/edition.md`, "A geographic
    rule link is a `<name>`".
    """
    cls = split_id(owner)[0]
    # A disambiguation falls through to `<rs>` with the rest: "one of these" is
    # never a proper noun of one category, whichever classes its members are.
    # `resp` is the rule's `#mz` but for a link an occurrence ruling made
    # (`rulings.occurrences`), which carries the ruling's rank.
    if cls in GEO_CLASSES and not over_name:
        return (f'<name type="{ENTITY_CLASSES[cls]}" ref="{owner}" resp="{resp}">',
                "</name>")
    return f'<rs ref="{owner}" resp="{resp}">', "</rs>"

#: A name no book here prints, such as a river's modern one: it is shown, never looked for in
#: a page (`alias_index`), and `entity check` fails where a book does print it.
UNPRINTED = "unprinted"

#: The alias column's four values → how widely a rule may apply the form.
#:
#: `once` links the **first occurrence on the page** and leaves the rest bare. It is for a
#: form that is not doubtful but is set thousands of times, as `Chukchee` is; `no` would
#: say the form is unsafe. **Once per *form*, not per entity**: a page setting both
#: `Chukchee` and `Chukchee tribe` links each.
#:
#: In the record `auto` is a boolean, "a rule may link this at all", true for `yes` and
#: `once` alike, and the scope is a second key: callers test `claim["auto"]` for
#: truthiness, and the string `"no"` would pass.
AUTO_VALUES = {"yes": "all", "once": "first", "no": "", UNPRINTED: UNPRINTED}

#: Who wrote an entry or a spelling, and who has read it over, in the rulings' words
#: (`rulings_db.MAKER`, `rulings.UNREAD`). `unrecorded` is what was here before anything
#: said.
_WRITERS = re.compile(r"ed|unrecorded|model:[^\s:|]+")
_READERS = re.compile(rf"ed|{UNREAD}|model:[^\s:|]+")
#: The columns of an alias row. The last two are written where they differ from the entry's.
ALIAS_COLUMNS = ("form", "lang", "auto", "note", "by", "review")

#: The section an entity's alias table lives under.
ALIASES = "aliases"
#: One text's alias table, `## aliases: STEM`: its rows link on that text's pages only.
_TEXT_TABLE = re.compile(rf"^{ALIASES}:\s+(\S+)$")

# The entity record's closed key set; `test_record_shapes.py` holds a record's keys to it.
# In two halves because a bare `parse` result has none of what `load` adds (no `path`),
# and code holding one must not reach for it.
PARSE_FIELDS = (
    "id", "class", "slug", "canonical", "by", "review", "texts",
    "within", "part_of", "geo", "frame", "links",
    "authority", "image", "image_source", "image_caption", "aliases", "gloss",
)

#: What `load` adds on top: where the file was found, which is not in the file,
#: and `lead`, the pattern a surname's link may widen over (`name_lead`), which
#: needs the text's bibliography and title list as well as the file.
LOAD_FIELDS = ("dir_class", "stem", "path", "lead")

ENTITY_FIELDS = PARSE_FIELDS + LOAD_FIELDS

#: One row of an entity's alias table. A closed set too, since `entity show` emits the
#: rows as a TOON table: `lang` is `""` where unstated, never absent. `word` is the
#: card a row comes from: `""` on a row the entry's own file holds, and the
#: card's slug on one `load` lends it from a card file's forms (`card_claims`).
#: `of` is the name a spelling the dictionary lends belongs to, and `known` whether that name
#: is approved (`entity_variants`).
#: `by` and `review` are the row's own where it has them, else its entry's or its card's.
ALIAS_FIELDS = ("form", "lang", "auto", "scope", "note", "word", "by", "review", "text",
                "of", "known")

#: How one entry names another, in a gloss or an alias note. Brackets rather
#: than a bare `class:slug`, so a reference is distinguishable from prose that
#: merely mentions the shape of one, and so `check` can refuse a dangling target.
WIKILINK = re.compile(r"\[\[([a-z]+:[a-z0-9][a-z0-9-]*)\]\]")

_HDR = re.compile(r"^#\s+([a-z]+):([a-z0-9][a-z0-9-]*)\s+—\s+(.+?)\s*$", re.M)
#: `[a-z-]`, not `[a-z]`: a field name with a hyphen (`part-of:`) that the pattern missed
#: would be discarded in silence.
_FIELD = re.compile(r"^-\s+([a-z][a-z-]*):\s*(.*?)\s*$", re.M)

#: Every key `parse` reads. Any other is refused, never ignored: a typo'd `- withn:` must
#: not parse into nothing.
KNOWN_FIELDS = frozenset({
    "by", "review", "within", "part-of", "geo", "frame", "link", "authority", "image",
    "image-source", "image-caption",
})

#: Retired fields. **Tolerated and inert**, never an error, so an old copy of the store
#: still parses: `since:` renders nowhere, and what `area:` named is a `geo:` member.
RETIRED_FIELDS = frozenset({"since", "area"})
_SECTION = re.compile(r"^##\s+(\S+(?::\s+\S+)?)\s*$", re.M)
_ROW = re.compile(r"^\|(.*)\|\s*$", re.M)
#: An alias boundary. `\w` alone is not enough on NFD text: a combining mark is not a word
#: character to Python, so `\bJesup\b` would match the start of a longer Tier-1 form.
#: Spelled with `chr()` because a literal combining mark beside the `w` would compose with
#: it if an editor normalized this file, and silently change the range.
_MARKS = "\\w" + chr(0x300) + "-" + chr(0x36F)

#: The footnote sort, which `\w` matches and which is **not part of the word in front of
#: it**: a superscript digit is always a marker (`keying_spec.md` §2.10). Without this a
#: name with a note on it (`Nelson⁶`) is no hit at all, and nothing says so. Right side
#: only: a marker opening a note is followed by a space.
_SUP = "²³¹⁰⁴⁵⁶⁷⁸⁹"
_BEFORE = f"(?<![{_MARKS}])"
_AFTER = f"(?!(?![{_SUP}])[{_MARKS}])"


class Malformed(ValueError):
    """A file the parser will not guess at. The message names the file and the line.

    **`ValueError` so `cli.main` catches it** and prints an `ERROR:` line: that handler
    nets no project class, and `load` does not catch.
    """


def ent_dir(root: Path = Path(".")) -> Path:
    return shared(root, ENTDIR)


def split_id(ent_id: str) -> tuple[str, str]:
    """`"person:bogoras"` → `("person", "bogoras")`. Raises on anything else.

    Every identity from outside (a CLI argument, a `@ref`, a `within:` field) goes
    through here.
    """
    cls, sep, slug = ent_id.partition(":")
    if not sep or not cls or not slug:
        raise ValueError(
            f"{ent_id!r}: an identity is `class:slug` — `person:bogoras`, not a "
            f"bare slug. The class is half the name, not a prefix on it")
    if cls not in ENTITY_CLASSES:
        raise ValueError(
            f"{ent_id!r}: unknown class {cls!r}. One of: "
            f"{', '.join(sorted(ENTITY_CLASSES))}")
    return cls, slug


def path_for(ent_id: str, root: Path = Path(".")) -> Path:
    cls, slug = split_id(ent_id)
    return ent_dir(root) / cls / f"{slug}.md"


def _cells(line: str) -> list[str]:
    """The cells of a row whose outer pipes `_ROW` has already taken off.

    **Split, never stripped of `|` first**: stripping eats an empty cell at either end,
    and hides a missing form from the check that refuses one."""
    return [c.strip() for c in line.split("|")]


def _geo_member(raw: str, at: str = "") -> dict:
    """One `- geo:` line → a typed member. Raises `Malformed` on anything else.

    Three forms, told apart by the line's own spelling and by nothing else:

        - geo: 64.4051 -172.2409          a point
        - geo: langarea:chuk1273          a shape in `edition/geo/`
        - geo: place:naukan               another entity, extent transcluded

    **A shape kind must never be the name of an entity class** (`ENTITY_CLASSES`): the
    prefix alone tells a shape from an entity, here and in `geo bounds`.
    """
    parts = raw.split()
    if len(parts) == 2:
        try:
            return {"kind": "point", "lat": float(parts[0]), "lon": float(parts[1])}
        except ValueError:
            raise Malformed(
                f"{at}`geo: {raw}` — two tokens, so this reads as a coordinate, "
                f"but they are not two WGS84 decimal degrees, latitude then "
                f"longitude. A shape or an entity is one token, `kind:slug`"
            ) from None
    kind, sep, name = raw.partition(":")
    if sep and kind and name and len(parts) == 1:
        if kind in ENTITY_CLASSES:
            split_id(raw)     # raises with the same message as everywhere else
            return {"kind": "entity", "id": raw}
        return {"kind": "shape", "id": raw}
    raise Malformed(
        f"{at}`geo: {raw}` — a member is one of three things: a point, as two "
        f"decimal degrees `64.4051 -172.2409`; a shape in `edition/geo/`, as "
        f"`kind:slug` (`harness geo list` names them); or another entity, as "
        f"`class:slug`, whose extent this one takes. Repeat the field for "
        f"several; the field is the union of its members")


#: The three readings of `geo:`, each as a list. **Accessors and not record keys**, so
#: the record holds the members once. Here and not in `geo.py`, which this module imports
#: and which imports it only inside functions; `geo.py` re-exports them.
def geo_points(rec: dict) -> list[tuple[float, float]]:
    """Every point member, as `(lat, lon)`."""
    return [(m["lat"], m["lon"]) for m in rec["geo"] if m["kind"] == "point"]


def geo_shapes(rec: dict) -> list[str]:
    """Every shape member, as a `edition/geo/` id."""
    return [m["id"] for m in rec["geo"] if m["kind"] == "shape"]


def geo_refs(rec: dict) -> list[str]:
    """Every entity member, as an identity. What `extent_of` transcludes."""
    return [m["id"] for m in rec["geo"] if m["kind"] == "entity"]


def spell_geo(rec: dict) -> list[str]:
    """The members back as authored, one string per line the file holds."""
    return [f"{m['lat']} {m['lon']}" if m["kind"] == "point" else m["id"]
            for m in rec["geo"]]


def approved(rec: dict) -> bool:
    """Has the editor said yes to this entry, spelling or card?"""
    return rec["review"] == "ed"


def for_text(rec: dict, root: Path) -> dict:
    """`rec` as this text sees it: the workspace's rows and this text's own."""
    own = stem(root)
    return {**rec, "aliases": [t for t in rec["aliases"] if t["text"] in ("", own)]}


def _marks(by: str, review: str, at: str) -> tuple[str, str]:
    """`by` and `review`, or why not."""
    if not _WRITERS.fullmatch(by):
        raise Malformed(f"{at}by {by!r}: who wrote it, `ed`, `model:NAME` or `unrecorded`")
    if not _READERS.fullmatch(review):
        raise Malformed(f"{at}review {review!r}: who has read it, `ed`, `model:NAME`, or "
                        f"`{UNREAD}` where nobody has")
    return by, review


def written_by(by: str) -> tuple[str, str]:
    """`by` and `review` of what `by` writes now: the editor's own needs no other reader."""
    return _marks(by, "ed" if by == "ed" else UNREAD, "")


def written(root: Path = Path(".")) -> Iterator[str]:
    """Each heading's and each table's names as the files spell them, a name in braces
    left out unless it is `{=…}`. **Reads no key**, since the book's text is built from
    this and a key is read against that text."""
    for p in sorted(ent_dir(root).glob("*/*.md")):
        text = unicodedata.normalize("NFD", p.read_text(encoding="utf-8"))
        if m := _HDR.search(text):
            yield names.plain(m.group(3))
        marks = list(_SECTION.finditer(text))
        for m, nxt in zip(marks, [*marks[1:], None], strict=True):
            if m.group(1).split(":")[0] not in (ALIASES, "forms"):
                continue
            for row in _ROW.finditer(text, m.end(), nxt.start() if nxt else len(text)):
                form = _cells(row.group(1))[0]
                if form.lower() != "form" and not set(form) <= set("-: "):
                    yield names.plain(form)


def parse(text: str, where: str = "", root: Path = Path(".")) -> dict:
    """One entity file's text → its record. Raises `Malformed` on anything unclear, and
    `names.Unnamed` on a key that names no one word.

    NFD on read: the file is hand-maintained, and a precomposed letter in an alias would
    silently miss the page's decomposed one.
    """
    text = unicodedata.normalize("NFD", names.read(text, root, ENTDIR, where))
    at = f"{where}: " if where else ""
    m = _HDR.search(text)
    if not m:
        raise Malformed(
            f"{at}no heading. The first line is `# class:slug — Canonical Name`, "
            f"and it is where the identity and the display name live")
    cls, slug, canonical = m.group(1), m.group(2), m.group(3)
    if cls not in ENTITY_CLASSES:
        raise Malformed(f"{at}unknown class {cls!r} in the heading. One of: "
                        f"{', '.join(sorted(ENTITY_CLASSES))}")

    # Fields are the lines above the first `##`; a `- foo: bar` inside the gloss
    # is prose, not a field.
    first = _SECTION.search(text)
    head = text[:first.start()] if first else text
    fields: dict[str, list[str]] = {}
    for f in _FIELD.finditer(head):
        fields.setdefault(f.group(1), []).append(f.group(2))

    unknown = sorted(set(fields) - KNOWN_FIELDS - RETIRED_FIELDS)
    if unknown:
        raise Malformed(
            f"{at}unknown field{'s' if len(unknown) > 1 else ''} "
            f"{', '.join(f'`{u}:`' for u in unknown)} — "
            f"one of {', '.join(sorted(KNOWN_FIELDS))}. A field this store does "
            f"not read is a fact nothing carries, and it used to pass quietly")

    def one(key: str) -> str:
        v = fields.get(key, [])
        if len(v) > 1:
            raise Malformed(f"{at}`{key}:` given {len(v)} times; it takes one value")
        return v[0] if v else ""

    by, review = _marks(one("by"), one("review"), at)
    within = one("within")
    if within:
        split_id(within)          # raises with the same message as everywhere else

    # `within:` says where a thing *is* and is what the atlas walks; `part-of:` says what it
    # *belongs to*. The Naukans need both kept apart: a Yupik people of one village, who
    # must not take the whole Yupik language area as their extent.
    part_of = one("part-of")
    if part_of:
        split_id(part_of)

    sections: dict[str, str] = {}
    marks = list(_SECTION.finditer(text))
    for i, s in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        sections[s.group(1)] = text[s.end():end].strip("\n")

    if "triggers" in sections and ALIASES not in sections:
        raise Malformed(
            f"{at}`## triggers` is now `## aliases`, and the table has gained a "
            f"`lang` column between `form` and `auto`: "
            f"`| form | lang | auto | note |`. Leave `lang` blank where the "
            f"language is unstated; a code goes in the column and never in the "
            f"note")

    aliases = []
    seen: dict[str, set[str]] = {}
    # `## aliases` is every text's; `## aliases: STEM` is one text's. Two texts may each list
    # a form, with a mode and marks of their own; none may see it twice.
    tables = [("", sections.get(ALIASES, ""))]
    for name, body in sections.items():
        t = _TEXT_TABLE.match(name)
        if t is None:
            continue
        own = t[1]
        if not STEM_RE.match(own):
            raise Malformed(f"{at}`## {name}`: {own!r} is not a text stem")
        tables.append((own, body))
    for text_stem, body in tables:
        for row in _ROW.finditer(body):
            cells = _cells(row.group(1))
            if set("".join(cells)) <= set("-: "):
                continue              # the header rule
            # A row with no form is refused, whatever else it holds. A header-only table
            # is fine.
            if not " ".join(cells[0].split()):
                raise Malformed(f"{at}an alias row with an empty form — a row says "
                                f"what form names this entry; delete it")
            if len(cells) < 3 or cells[0].lower() == "form":
                continue              # the header row's own labels
            form = " ".join(cells[0].split())
            if (had := seen.get(form)) and (not text_stem or had & {"", text_stem}):
                raise Malformed(f"{at}alias {form!r} listed twice for one text: once in "
                                f"`## {ALIASES}`, which every text reads, or once in its own table")
            seen.setdefault(form, set()).add(text_stem)
            # Blank is unstated, which is allowed.
            lang = cells[1].strip()
            if lang and not is_known(lang):
                raise Malformed(
                    f"{at}alias {form!r}: unknown language {lang!r}. One of: "
                    f"{', '.join(sorted(ALIAS_LANGS))} — or blank, which says the "
                    f"language is unstated. Codes are the shortest BCP-47 form, the "
                    f"same string a page carries in `xml:lang`, so it is `ru` "
                    f"and never `rus`")
            auto = cells[2].lower()
            if auto not in AUTO_VALUES:
                raise Malformed(
                    f"{at}alias {form!r}: `auto` is `yes`, `once`, `no` or `{UNPRINTED}` (got "
                    f"{auto!r}). It is the author's declaration that the form is "
                    f"safe out of context, so there is no default for it")
            own_by, own_review = (cells + [""] * 6)[4:6]
            made, read = _marks(own_by or by, own_review or review, f"{at}alias {form!r}: ")
            aliases.append({"form": form, "lang": lang, "auto": auto in ("yes", "once"),
                            "scope": AUTO_VALUES[auto],
                            "note": cells[3] if len(cells) > 3 else "",
                            "word": "", "by": made, "review": read, "text": text_stem,
                            "of": "", "known": False})

    # **One location field, repeatable: the union of its members**, so not `one()`, and a
    # point beside a shape is no contradiction.
    geo = [_geo_member(raw, at) for raw in fields.get("geo", [])]

    # **A frame is not an extent.** It says where the map should *look*, for an entity whose
    # derived frame is too wide or too tight, and overrides nothing else: `extent_of` and
    # `member_shapes` still read the real geometry.
    #
    # West south east north, the order `index.json`'s `window` and `geo.extent_of` use,
    # unlike `geo:`'s latitude-first point. East may exceed 180: the atlas's frame is
    # continuous across the antimeridian.
    frame = one("frame")
    box = None
    if frame:
        parts = frame.split()
        try:
            if len(parts) != 4:
                raise ValueError
            box = tuple(float(p) for p in parts)
        except ValueError:
            raise Malformed(
                f"{at}`frame: {frame}` — four WGS84 decimal degrees, west south "
                f"east north, space-separated. A box, so longitude comes first, "
                f"unlike `geo:`") from None
        if box[0] >= box[2] or box[1] >= box[3]:
            raise Malformed(
                f"{at}`frame: {frame}` — west must be less than east and south "
                f"less than north. East may exceed 180 in the atlas's continuous "
                f"frame; west may not wrap past it")

    image = one("image")
    if image:
        try:
            image = picture_names.image_value(image)
        except ValueError as e:
            raise Malformed(f"{at}{e}") from None
    return {
        "id": f"{cls}:{slug}",
        "class": cls,
        "slug": slug,
        "canonical": canonical,
        "by": by,
        "review": review,
        "texts": [t for t, _ in tables if t],
        "within": within,
        "part_of": part_of,
        "geo": geo,
        "frame": box,
        "links": fields.get("link", []),
        "authority": one("authority"),
        "image": image,
        "image_source": one("image-source"),
        "image_caption": one("image-caption"),
        "aliases": aliases,
        "gloss": sections.get("gloss", "").strip(),
    }


@names.one_look()
def load(root: Path = Path(".")) -> dict[str, dict]:
    """The whole store, keyed by identity. Absence is `{}`, not an exception.

    `dir_class` is the directory a record was found in, for `check` alone; everything else
    reads `class`, which is the file's own word.
    """
    out: dict[str, dict] = {}
    files: dict[str, list[dict]] = {}
    d = ent_dir(root)
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*/*.md")):
        if p.parent.name == DISAMBIG:
            continue            # a card's authored account, not an entry (`cards`)
        whole = parse(p.read_text(encoding="utf-8"), where=str(p), root=root)
        rec = for_text(whole, root)
        rec["dir_class"] = p.parent.name
        rec["stem"] = p.stem
        rec["path"] = str(p)
        out[rec["id"]], files[rec["id"]] = rec, whole["aliases"]
    card_claims(out, cards(root))
    entity_variants.lend(out, files, root)
    # The name a person or a source's author bears, as a pattern for the given
    # names and title a link on the surname may take in (`name_lead`). Read here,
    # once, because `match` is called per block and has no root to read from.
    known = titles(root)
    authors = _authors(root)
    for rec in out.values():
        rec["lead"] = (name_lead(full_name(rec, authors), known)
                       if rec["class"] in NAMED_CLASSES else "")
    return out


def _authors(root: Path) -> dict[str, str]:
    """`{authority key: author}` out of the text's `edition/authorities.json`;
    `{}` for a text that keeps none."""
    p = Path(root) / "edition" / "authorities.json"
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return {a["key"]: a.get("author") or "" for a in data.get("authorities", [])
            if a.get("key")}


def card_claims(store: dict[str, dict], authored: dict[str, dict]) -> None:
    """Lend each card file's forms to each of its members, as alias rows.

    **A word's forms are written once, on its card, and only there**; each member claims
    each spelling. The rows are made fresh on every load and never written back to an
    entry's file.

    **The claim stands at the card's approval**, not the member's: the card's member list is
    what the editor read, and a link to "one of these" rests on that. A member the store does not hold claims
    nothing here; `check` names it."""
    for card in authored.values():
        slug = card["id"].split(":", 1)[1]
        for ident in card["members"]:
            rec = store.get(ident)
            if rec is None:
                continue
            rec["aliases"] = [*rec["aliases"], *(
                {"form": f["form"], "lang": f["lang"], "auto": False, "scope": "",
                 "note": "", "word": slug, "by": card["by"],
                 "review": card["review"], "text": "", "of": "", "known": False}
                for f in card["forms"])]


def tree_parent(rec: dict) -> str:
    """Where this entity hangs: `within:` if it has one, else `part-of:`.

    **`children`, `geo.extent_of` and the card's *inherited* row must agree exactly**, so
    all ask here.

    The fallback is for `people:` alone: a subgroup lives inside its ethnicity's area, so
    the parent's box is a true bound on it even where nobody has drawn the child. Nothing
    else inherits: a `source:` that is `part-of:` a larger work is not *somewhere* because
    of it.
    """
    if rec["within"]:
        return rec["within"]
    return rec["part_of"] if rec["class"] == "people" else ""


def map_text(ident: str, store: dict) -> str:
    """What the picture of an entry's map says to a reader who cannot see it: the thing, and
    what it is in, which is what the map is framed on."""
    rec = store[ident]
    up = store.get(tree_parent(rec))
    if up is None:
        return f"{rec['canonical']}, on the map"
    same = f" ({up['class']})" if up["canonical"] == rec["canonical"] else ""
    return f"{rec['canonical']}, within {up['canonical']}{same}"


def kin_parent(rec: dict, store: dict) -> str:
    """The parent of this entity **within its own class** — `part-of:` first.

    The encyclopedia's counterpart to `tree_parent`, and the two must stay separate: the
    atlas asks where a thing *is* and takes `within:` first; a class listing asks what it
    *belongs to* and takes `part-of:` first.

    `""` where neither parent is in the same class: such an entry is a top-level row of
    its own class.
    """
    for cand in (rec["part_of"], rec["within"]):
        if cand and store.get(cand, {}).get("class") == rec["class"]:
            return cand
    return ""


def title_order(rec: dict) -> tuple[str, str]:
    """Where an entry stands in a list a reader sees: by its title's plain letters. **A person
    by surname**, which is what their identity is made of."""
    title = rec["id"].partition(":")[2] if rec["class"] == "person" else rec["canonical"]
    return sort_key(title), rec["id"]


def kin_children(store: dict) -> dict[str, list[str]]:
    """`kin_parent` inverted — parent id to the ids directly under it, always within one
    class. The class index and an entry's own card both draw this tree."""
    kids: dict[str, list[str]] = {}
    for rec in store.values():
        up = kin_parent(rec, store)
        if up:
            kids.setdefault(up, []).append(rec["id"])
    for v in kids.values():
        v.sort(key=lambda i: title_order(store[i]))
    return kids


def children(store: dict) -> dict[str, list[str]]:
    """The tree inverted — parent id to the ids directly under it.

    Edges come from `tree_parent` and not `within:` alone, so a people with no geography of
    its own still hangs from its ethnicity, and stays in `geo verify`'s worklist.
    `geo.children` re-exports this.
    """
    kids: dict[str, list[str]] = {}
    for rec in store.values():
        up = tree_parent(rec)
        if up:
            kids.setdefault(up, []).append(rec["id"])
    for v in kids.values():
        if len(v) > 1:
            v.sort(key=lambda i: title_order(store[i]))
    return kids


def relatives(ent_id: str, store: dict) -> list[str]:
    """Every ancestor and every descendant, at any depth.

    **Not the same set as what a map draws**: `geo.member_shapes` stops at the nearest
    descendant *with* a shape.

    Cycle-safe through `seen`: `check` gates acyclicity, but this runs inside a page
    render, where a hang is worse than a wrong answer.
    """
    kids = children(store)
    out, seen = [], {ent_id}

    def down(ident: str) -> None:
        for k in kids.get(ident, []):
            if k in seen:
                continue
            seen.add(k)
            out.append(k)
            down(k)

    down(ent_id)
    up = store.get(ent_id, {}).get("within") or ""
    while up and up not in seen:
        seen.add(up)
        out.append(up)
        up = store.get(up, {}).get("within") or ""
    return sorted(out)


def ancestors(ent_id: str, store: dict) -> list[str]:
    """Every entity above this one, **nearest first** and never itself. Callers rely on
    the order. Cycle-safe, as `relatives` is."""
    out: list[str] = []
    seen = {ent_id}
    up = store.get(ent_id, {}).get("within") or ""
    while up and up not in seen:
        seen.add(up)
        out.append(up)
        up = store.get(up, {}).get("within") or ""
    return out


def common_ancestors(idents, store: dict) -> list[str]:
    """What contains every one of `idents`, **strictly and nearest first**.

    Strictly: a selection is never its own frame. The Kolyma and one of its tributaries
    frame on what holds the Kolyma.

    Nearest-first over the *first* ident's chain. Empty for an empty selection and for
    unrelated trees, where the caller falls back to the box that holds them both.
    """
    idents = list(idents)
    if not idents:
        return []
    chains = [set(ancestors(i, store)) for i in idents]
    return [a for a in ancestors(idents[0], store)
            if all(a in c for c in chains[1:])]


def roots(store: dict) -> list[str]:
    """Every entity with no `within:`, in id order, whatever its class and whether or not
    it is located."""
    return sorted(i for i, r in store.items() if not r["within"])


def alias_index(store: dict[str, dict]) -> dict[str, list[dict]]:
    """`{form: [{id, lang, auto, scope, approved}, …]}` — every claim on every form.

    A form appears once whoever claims it, so this is where a collision shows. `approved`
    is both the spelling's and its entry's; a card's claims rest on the card alone. `of` is
    the name a dictionary's spelling belongs to, and `known` whether that one is approved. A
    name no book prints claims nothing.
    """
    idx: dict[str, list[dict]] = {}
    for rec in store.values():
        for t in rec["aliases"]:
            if t["scope"] == UNPRINTED:
                continue
            idx.setdefault(t["form"], []).append(
                {"id": rec["id"], "lang": t["lang"], "auto": t["auto"],
                 "scope": t["scope"],
                 "approved": approved(t) and (bool(t["word"]) or approved(rec)),
                 "word": t.get("word", ""), "lead": rec.get("lead", ""),
                 "of": t.get("of", ""), "known": t.get("known", False)})
    return idx


def could_mean(root: Path) -> Callable[[str], list[str]]:
    """What a page's spelling could mean: every entry with a name it reaches, approved or
    not, as the encyclopedia stands now, which is read once."""
    idx = alias_index(load(root))
    _, variants, dehyphenated = matcher(idx)
    return lambda form: sorted({c["id"] for f in variants.get(form) or dehyphenated.get(
        form.replace("-", ""), ()) for c in idx[f]})


def pointing(ident: str, root: Path) -> list[str]:
    """What names an entry by its id, each said in a few words: other entries, word cards,
    notes, and rulings of any book. While there is any, the entry cannot go."""
    from . import annotations
    from .rulings import stored
    out = [f"{i} (`{f}`)" for i, r in sorted(load(root).items()) if i != ident for f, held in (
        ("within", ident == r["within"]), ("part-of", ident == r["part_of"]),
        ("geo", ident in geo_refs(r)),
        ("description", ident in WIKILINK.findall(" ".join(
            [r["gloss"], *(t["note"] for t in r["aliases"])])))) if held]
    out += [f"the card {i}" for i, c in cards(root).items()
            if ident in c["members"] or ident in WIKILINK.findall(c["gloss"])]
    for book in workspace_texts(root):
        out += [f"the {n} {i}" for i, r in annotations.load(book).items()
                for n in [i.partition(":")[0]]
                if f"[[{ident}]]" in str(r) or ident in str(r["attaches"])]
        out += [f"a ruling on {r['line'] or 'the whole book'} ({stem(book)})"
                for r in stored(book, "entity_link") if r["entity"] == ident]
        out += [f"a note of the editor's on {r['page']} ({stem(book)})"
                for r in stored(book, "editorial_note") if ident in WIKILINK.findall(r["says"])]
    return out


def standing(claims: list[dict]) -> list[dict]:
    """The claims on a form a link may rest on: the approved ones, or all where none is.
    So nothing unapproved changes what an approved entry's name links to."""
    return [c for c in claims if c["approved"]] or claims


def rank_of(claims: list[dict]) -> str:
    """The rank of a link a rule makes from these claims."""
    return "#mz" if claims and claims[0]["approved"] else "#llm"


def alias_langs(idx: dict[str, list[dict]]) -> dict[str, str]:
    """`{form: lang}` for every form whose approved claims all name one language — the language a rule may write on a Tier-1 form, at `#mz`.

    A lookup, not a reading (`docs/edition.md`, "An alias says what language it is a name
    in"). **Every claim has to agree and carry a language**: two languages, or a blank
    column, leave it a question.
    """
    out: dict[str, str] = {}
    for form, claims in idx.items():
        claims = standing(claims)
        langs = {c["lang"] or "" for c in claims}
        if len(langs) == 1 and "" not in langs and claims[0]["approved"]:
            out[form] = next(iter(langs))
    return out


def auto_forms(idx: dict[str, list[dict]]) -> dict[str, str]:
    """The forms a rule may link without asking → the identity each resolves to.

    Two conditions, read from the store alone, of the claims that stand (`standing`):

    - **exactly one entity claims the form.** Two claims make it ambiguous *by
      construction*, whatever either file says: only the sentence decides which.
    - **that claim is not `auto: no`**, so its author has declared that the form means
      this entity wherever it appears. `yes` and `once` both qualify; how many
      occurrences get the link is `rule_links`' business.

    An unapproved claim links too, at `#llm` (`rank_of`). What fails is still surfaced, as a candidate comment in the
    generated page and a row in `reading context`.
    """
    out = {}
    for form, claims in idx.items():
        c, *others = standing(claims)
        if not others and c["auto"]:
            out[form] = c["id"]
    return out


_CARD_FIELD = re.compile(r"^-\s+([a-z]+):\s*(.*?)\s*$", re.M)


#: A card file's sections: the word's spellings, and the editor's account of it.
CARD_SECTIONS = ("forms", "gloss")


def parse_card(text: str, where: str = "", root: Path = Path(".")) -> dict:
    """A disambiguation card file → `{id, by, review, title, members, forms, gloss}`.

    **The card is the word, stated once.** It holds the word's spellings (`## forms`, a
    `| form | lang |` table: a plural, a stress set elsewhere, a Russian noun's cases,
    the word in another notation), the entries the word can mean (`- members:`, the
    usual sense first), and `## gloss`, the account. Each member claims each form
    (`card_claims`), so an entry's own file never repeats them. A form only one entry
    ever names stays on that entry's alias table (`Lɪˊê-taˊn˙ñɪt` is the Koryak alone)."""
    text = unicodedata.normalize("NFD", names.read(text, root, ENTDIR, where))
    at = f"{where}: " if where else ""
    m = re.match(r"\s*#\s+(\S+)\s*$", text, re.M)
    if not m or not m.group(1).startswith(f"{DISAMBIG}:"):
        raise Malformed(f"{at}a card's heading is `# {DISAMBIG}:SLUG`")
    ident = m.group(1)
    first = _SECTION.search(text)
    head = text[:first.start()] if first else text
    fields: dict[str, str] = {}
    for f in _CARD_FIELD.finditer(head):
        if f.group(1) in fields:
            raise Malformed(f"{at}`{f.group(1)}:` given twice")
        fields[f.group(1)] = f.group(2)
    unknown = set(fields) - {"by", "review", "members", "title"}
    if unknown:
        raise Malformed(f"{at}{', '.join(sorted(unknown))}: a card holds `by:`, `review:`, "
                        f"`title:` and `members:` and nothing else")
    by, review = _marks(fields.get("by", ""), fields.get("review", ""), at)
    heads = list(_SECTION.finditer(text))
    body: dict[str, str] = {}
    for i, s in enumerate(heads):
        name = s.group(1).lower()
        if name not in CARD_SECTIONS:
            raise Malformed(f"{at}`## {s.group(1)}`: a card's sections are "
                            f"{' and '.join(f'`## {n}`' for n in CARD_SECTIONS)}")
        if name in body:
            raise Malformed(f"{at}`## {name}` given twice")
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body[name] = text[s.end():end].strip()
    members = fields.get("members", "").split()
    if len(set(members)) != len(members):
        raise Malformed(f"{at}`members:` names an entry twice")
    if len(members) < 2:
        raise Malformed(f"{at}`members:` names {len(members)} entr"
                        f"{'y' if len(members) == 1 else 'ies'}: a card is a word "
                        f"two or more entries share, and a form one entry alone "
                        f"names is that entry's alias")
    forms = _card_forms(body.get("forms", ""), at)
    # `title:` heads the card: a word's own name, where its spellings sorted would
    # put "Tang" over *taˊn˙ñɪt*. It must be one of the card's forms.
    title = " ".join(fields.get("title", "").split())
    if title and title not in {f["form"] for f in forms}:
        raise Malformed(f"{at}`title: {title}` is none of the card's forms")
    return {"id": ident, "by": by, "review": review, "title": title,
            "members": members, "forms": forms,
            "gloss": body.get("gloss") or UNWRITTEN}


def _card_forms(table: str, at: str) -> list[dict]:
    """A card's `## forms` table → `[{form, lang}]`, in the file's order. The
    language is the alias column's, held to the same vocabulary: blank says
    nobody stated one, as the book's own English mostly is."""
    out: list[dict] = []
    for line in table.splitlines():
        row = _ROW.match(line.strip())
        if not row:
            if line.strip():
                raise Malformed(f"{at}`## forms` holds the table and nothing "
                                f"else: {line.strip()!r}")
            continue
        cells = _cells(row.group(1))
        if set("".join(cells)) <= set("-: "):
            continue                  # the separator row
        if cells and cells[0].lower() == "form":
            continue                  # the header row's own labels
        form = " ".join((cells[0] if cells else "").split())
        if not form:
            raise Malformed(f"{at}a forms row with an empty form")
        lang = cells[1].strip() if len(cells) > 1 else ""
        if lang and not is_known(lang):
            raise Malformed(f"{at}form {form!r}: unknown language {lang!r}. One "
                            f"of: {', '.join(sorted(ALIAS_LANGS))} — or blank")
        if form in {f["form"] for f in out}:
            raise Malformed(f"{at}form {form!r} listed twice")
        out.append({"form": form, "lang": lang})
    if not out:
        raise Malformed(f"{at}a card lists its word's forms under `## forms`, a "
                        f"`| form | lang |` table, and this one lists none")
    return out


@names.one_look()
def cards(root: Path = Path("."), would: dict[Path, str | None] | None = None
          ) -> dict[str, dict]:
    """Every authored card, `{id: card}`, from `edition/entities/disambig/`. `would` is
    `check`'s."""
    d = ent_dir(root) / DISAMBIG
    out: dict[str, dict] = {}
    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        card = parse_card((would or {}).get(p) or p.read_text(encoding="utf-8"),
                          where=str(p), root=root)
        out[card["id"]] = {**card, "path": str(p), "stem": p.stem}
    return out


def card_members(card: dict | None, ids: list[str]) -> list[str]:
    """A card's members in reading order: a card file's `members:` as it lists
    them, then any claimant it does not list, as the derivation sorts them — on
    a card with no file, all of them. (`check` refuses the second case on a card
    with a file: a casefold variant on a non-member's own alias table.)"""
    ranked = [i for i in (card or {}).get("members", []) if i in ids]
    return ranked + [i for i in ids if i not in ranked]


def disambig_id(form: str, claims: list[dict] = ()) -> str:
    """The disambiguation a contested form resolves to: `Eskimo` → `disambig:eskimo`.

    **Keyed on the form's address, so every case of it is one identity**:
    `chapters.slugify` lowercases, and `Raven` and `raven` land on one card.

    **Unless a card file says which word it is** (`parse_card`, carried on each
    claim it lends as `word`): then the card is the word's, `disambig:tannit` for
    `taˊn˙ñɪt`, `taˊn˙ñɪtan` and the Russian cases of `таньги` alike. A spelling the
    dictionary files under another is on that one's card.
    """
    word = next((c["word"] for c in claims if c.get("word")), "") or slugify(
        next((c["of"] for c in claims if c.get("of")), ""))
    return f"{DISAMBIG}:{word or slugify(form)}"


def disambiguations(idx: dict[str, list[dict]]) -> dict[str, dict]:
    """Every contested form as a referent: `{id: {id, forms, ids, approved}}`.

    **A form two entities claim is ambiguous, and one link is still true of it**: "one of
    these". That asserts nothing the sentence has to decide, so a rule may write it and
    re-derive it like any other `#mz` link.

    Derived on every read: the members are exactly the entities claiming the form, a card
    file's claims among them (`card_claims`). A sense the store has not minted is one the
    card does not list; that is curation's to fix.

    Grouped by casefold, since the case ladder makes every case of a form meet.
    Of an approved and an unapproved claim the approved one stands, so the card does not list
    the other. `approved` is whether the claims are, and only then may a rule link the form.
    """
    groups: dict[str, tuple[set[str], list[dict]]] = {}
    for form, claims in idx.items():
        forms, all_claims = groups.setdefault(form.casefold(), (set(), []))
        forms.add(form)
        all_claims.extend(claims)
    by_id: dict[str, tuple[set[str], dict[str, bool], int, bool]] = {}
    for forms, claims in groups.values():
        claims = standing(claims)
        ids = {c["id"]: c["approved"] for c in claims}
        if len(ids) < 2:
            continue
        ident = disambig_id(min(forms), claims)
        lent = all(c.get("of") for c in claims)     # of a name that is counted itself
        declared = lent or any(c.get("word") for c in claims)
        # Two contested spellings that differ beyond case but share an address
        # (`Kiˊhi` and `Kihi` would) land on one card. `clash` marks it for `check`,
        # unless a card file lists both forms: then they are one word by the editor's say.
        f0, i0, n, d0 = by_id.get(ident, (set(), {}, 0, True))
        ids = {i: i0.get(i, False) or ids.get(i, False) for i in {**i0, **ids}}
        by_id[ident] = (f0 | forms, ids, n + (not lent), d0 and declared)
    return {ident: {"id": ident, "forms": sorted(forms), "ids": sorted(ids),
                    "approved": all(ids.values()),
                    "clash": n > 1 and not declared}
            for ident, (forms, ids, n, declared) in sorted(by_id.items())}


def is_russian(claims: list[dict]) -> bool:
    """True when every claim on a form names it Russian: the form declines.

    **Every claim, not any.** A spelling that is also a native form reaches by the case
    ladder alone, which is the narrower net.
    """
    return bool(claims) and all(c.get("lang") == "ru" for c in claims)


def form_variants(form: str, ru: bool) -> list[str]:
    """The spellings a store row reaches, its own first: the one definition the
    matcher and the collision census share.

    A `ru` row reaches its every case and capitalization (`russian.variants`);
    any other row climbs the case ladder (`lookup.case_variants`), which never
    descends, and raises no letter it cannot prove has a capital.
    """
    return list(russian.variants(form)) if ru else case_variants(form)


def _pattern(forms) -> re.Pattern | None:
    """One pattern over every alias form, the longest that fits winning. Python takes the
    first branch that matches, not the longest, so the order matters.

    A prefix tree and not one branch a form, for speed: a beginning several forms share is
    tried once. The forms handed here are `_matcher`'s **variant** spellings, not the
    store's rows.

    Whitespace in a form matches any run of whitespace, so a title broken across two
    printed lines still matches.

    **A hyphen may stand between any two characters**, because `joined_words` keeps the
    compositor's line-break hyphen: `Maritime Chuk-` / `chee` rejoins as `Maritime
    Chuk-chee`. `match` marks such a hit `hyphenated` unless its position accounts for it
    (`_explained_by_break`).
    """
    tree: dict = {}
    for f in sorted(forms, key=len, reverse=True):
        at = tree
        for i, word in enumerate(f.split()):
            for j, c in enumerate(word):
                gap = "-?" if j else r"\s+" if i else ""
                at = at.setdefault(gap + re.escape(c), {})
        at[""] = {}                                      # a form may end here
    return re.compile(_BEFORE + _branches(tree) + _AFTER) if tree else None


def _branches(tree: dict) -> str:
    """The prefix tree as a pattern. A form ending where another goes on is the
    optional rest, tried last, which is what keeps the longest first."""
    out = ""
    while len(tree) == 1 and "" not in tree:            # a run with no fork in it
        (step, tree), = tree.items()
        out += step
    rest = "|".join(step + _branches(sub) for step, sub in tree.items() if step)
    if not rest:
        return out
    return f"{out}(?:{rest})" + ("?" if "" in tree else "")


@lru_cache(maxsize=4)
def _matcher(forms: tuple[str, ...], ru: tuple[str, ...] = ()) -> tuple[
        re.Pattern | None, dict[str, list[str]], dict[str, list[str]]]:
    """`match`'s three derived tables, built once per distinct form set.

    `variants` is the case ladder (`lookup.case_variants`) applied to the store: a row
    spelled `sables` is reached by `Sables` heading a sentence and `SABLES` in a heading.

    **The store's own spelling does not evict the rows raised into it**, it only goes
    first. One entity's `Raven` and another's `raven` both reach the `Raven` that opens a
    sentence, where the capital says nothing about which was meant, so `match` reports two
    claimants. The order serves one entity reaching a spelling through two of its own
    rows: the row spelled at the page's case is the one whose `auto` and `scope` hold.

    The key is the whole input, so this cannot answer from a stale store. Memoised because
    `match` is called for every block of a page. `maxsize=4` since a process may hold
    more than one index at a time, the full one and a leave-one-out.
    """
    variants: dict[str, list[str]] = {}
    ru_forms = frozenset(ru)
    for f in forms:
        for v in form_variants(f, f in ru_forms):
            variants.setdefault(v, [])
            if f not in variants[v]:
                variants[v].append(f)
    for f in forms:                       # the store's own spelling first, so a
        if len(variants[f]) > 1:          # caller reading one form reads that one
            variants[f] = [f] + [g for g in variants[f] if g != f]
    # **Then the row that is this word in another case, before a row that reaches
    # it by declension.** `once` counts a page's spellings by `form`, so «Таньги» must
    # report the row «таньги» and not «таньга», or the capital and the lower-case
    # occurrence are linked twice where `tei validate`, which folds case, sees one.
    for v, fs in variants.items():
        if len(fs) > 1 and fs[0] != v:
            fs.sort(key=lambda g: g.casefold() != v.casefold())
    dehyphenated: dict[str, list[str]] = {}
    for v, fs in variants.items():
        dehyphenated.setdefault(v.replace("-", ""), fs)
    return _pattern(tuple(variants)), variants, dehyphenated


def _explained_by_break(text: str, start: int, raw: str, form: str) -> bool:
    """True when every hyphen the page has and the store's form lacks ends a line.

    The compositor's hyphen and the word's own are one character in different places: the
    hyphen `joined_words` keeps is the last thing on its printed line, and a hyphen
    anywhere else is the word's own. A word that broke at its own hyphen (`Sredne-` /
    `Kolymsk`) never reaches here, since `match` finds the exact form.

    **The caller must keep the printed line breaks in `text`.** Flattened text gets
    `False`, the conservative answer.
    """
    if not form:
        return False
    i = j = 0
    while i < len(raw):
        if raw[i].isspace():
            while i < len(raw) and raw[i].isspace():
                i += 1
            while j < len(form) and form[j].isspace():
                j += 1
            continue
        if form[j:j + 1] == "-" and raw[i] != "-":
            j += 1                       # a hyphen the store has and the page lost
            continue
        if raw[i] == "-" and form[j:j + 1] != "-":
            k = start + i + 1
            while k < len(text) and not text[k].isspace():
                k += 1
            if k < len(text) and text[k] != "\n":
                return False
            i += 1
            continue
        i += 1
        j += 1
    return True


#: The titles a name may carry inside its link, one a line (`config/titles.txt`).
TITLES = "config/titles.txt"

#: The classes whose surname link may widen over the names printed before it.
NAMED_CLASSES = ("person", "source")


def titles(root: Path = Path(".")) -> tuple[str, ...]:
    """`config/titles.txt`, the text's else the workspace's. Absent is `()`."""
    p = shared(root, TITLES)
    if not p.exists():
        return ()
    return tuple(t for line in p.read_text(encoding="utf-8").splitlines()
                 if (t := " ".join(line.split("#", 1)[0].split())))


def full_name(rec: dict, authors: dict[str, str]) -> str:
    """The name the entry says its subject bears: a person's heading, a source's
    author in the book's bibliography. `""` for any other class, or none known."""
    if rec.get("class") == "person":
        return rec.get("canonical") or ""
    if rec.get("class") == "source":
        return authors.get(rec.get("authority") or "", "")
    return ""


def name_lead(full: str, known_titles: tuple[str, ...]) -> str:
    """A pattern for what may stand before the surname inside its link: a title,
    then any of the entry's given names or their initials, **in the entry's own
    order**, ending in the space before the surname. `""` where there is nothing.

    Built from the entry and nothing else: `W. H. Dall` against William Healey Dall. A
    printed initial the entry does not have stops the widening there, and the entry is what
    to correct; matching it anyway would be deciding the two are one man."""
    given = [t for t in full.split()[:-1] if t not in known_titles]
    parts = []
    for g in given:
        bare = g.rstrip(".")
        alts = {re.escape(bare + "."), re.escape(bare)} if len(bare) == 1 else \
            {re.escape(bare), re.escape(bare[0] + ".")}
        # **I and J are one initial**: a Russian И romanizes as either, and the book prints
        # both for one man (`D. I.` and `D. J. Melikoff`). Initials only.
        if bare[0] in "IJ":
            alts |= {"I\\.", "J\\."}
        parts.append(f"(?:(?:{'|'.join(sorted(alts))})\\s+)?")
    title = ("(?:(?:" + "|".join(re.escape(t).replace(r"\ ", r"\s+")
                                 for t in known_titles) + r")\s+)?"
             if known_titles else "")
    if not parts and not title:
        return ""
    return r"(?<![\w.’'])" + title + "".join(parts) + r"\Z"


def _widen(text: str, start: int, floor: int, leads: list[str]) -> int:
    """Where a surname's link starts once the names before it are taken in.

    Its line and the one before, and never back over `floor` — the end of the hit
    before — so a widened link never meets another. The longest lead any claimant allows
    wins: on a contested surname the card's link takes in a given name any member
    bears."""
    line = text.rfind("\n", 0, max(0, text.rfind("\n", 0, start))) + 1
    lo = max(line, floor)
    best = start
    for lead in leads:
        m = re.search(lead, text[lo:start])
        if m and m.start() < m.end():
            best = min(best, lo + m.start())
    return best


def matcher(idx: dict[str, list[dict]]) -> tuple:
    """What `match` looks for, made once by whoever has a whole book to look through."""
    return _matcher(tuple(sorted(idx)), tuple(sorted(f for f, cs in idx.items()
                                                     if is_russian(cs))))


#: What follows a name that is the first half of a longer one: `Spider-Woman` is a being of
#: the tales, not the spider (2-056).
_LONGER = re.compile(r"-[A-Z][a-z]")


def match(text: str, idx: dict[str, list[dict]], made: tuple = ()) -> list[dict]:
    """Every alias hit in `text`, non-overlapping, longest-first.

    Returns `{start, end, text, form, ids, auto, hyphenated, approved}` per hit,
    where `form` is the alias as the store spells it and `text` is what the page
    spells — the two differ wherever a line break fell inside the match. `ids` is
    every entity whose claim on the form stands (`standing`), so a caller can tell an unambiguous hit from a
    contested one without going back to the index.

    **`hyphenated`: the page has a hyphen the store's form lacks, mid-line, where the
    measure does not explain it.** Such a hit is never `auto`: calling the hyphen the
    printer's is a reading, so it arrives as a candidate.

    **`broken`: the same difference at a line end** (`_explained_by_break`), which is not a
    question and does not withhold the link.

    **Not case-insensitive: cased, up the ladder.** A row is reached by its own case and
    every case above it, never by one below (`lookup.case_variants`). A blanket fold would
    let a short alias fire on an ordinary word.
    """
    text = unicodedata.normalize("NFD", text)
    # `dehyphenated` is only consulted when the spelling reaches no variant, so an alias
    # that carries its own hyphen (`Sredne-Kolymsk`) resolves as itself.
    pat, variants, dehyphenated = made or matcher(idx)
    if pat is None:
        return []
    out = []
    for m in pat.finditer(text):
        got = " ".join(m.group(0).split())
        if got[0].isupper() and _LONGER.match(text, m.end()) and not got.isupper():
            continue
        forms, hyphenated, broken = variants.get(got), False, False
        if forms is None:
            forms = dehyphenated.get(got.replace("-", ""), [])
            # Case never changes a form's length, so any variant positions the
            # hyphens the same way and the first is as good a witness as any.
            broken = _explained_by_break(text, m.start(), m.group(0),
                                         forms[0] if forms else "")
            hyphenated = not broken
        # One entity reaching a spelling by several of its rows is one claimant, and the
        # row spelled at this very case is the one whose licence holds.
        claims, claimed = [], set()
        for f in forms:
            for c in idx.get(f, []):
                if c["id"] not in claimed:
                    claimed.add(c["id"])
                    claims.append(c)
        if not claims:
            continue
        claims = standing(claims)
        form = forms[0]
        contested = len(claims) > 1
        start = m.start()
        # A surname's link takes in the names printed before it (`name_lead`). `core`
        # keeps the alias's own extent, which is what an occurrence ruling is keyed by.
        leads = sorted({c["lead"] for c in claims if c.get("lead")})
        if leads:
            start = _widen(text, start, out[-1]["end"] if out else 0, leads)
        out.append({
            "start": start, "end": m.end(), "text": text[start:m.end()], "form": form,
            "core": (m.start(), m.end()),
            "ids": [c["id"] for c in claims],
            "auto": (not hyphenated and not contested and claims[0]["auto"]),
            "scope": claims[0]["scope"] if not contested else "",
            "hyphenated": hyphenated,
            "broken": broken,
            "approved": claims[0]["approved"],
            # The disambiguation a rule may link a contested hit to — on the
            # same two conditions as any rule link: the spelling is the store's
            # (no unexplained hyphen), and every claim behind it is approved, or is
            # for the dictionary's spelling of a name whose claims are.
            "disambig": (disambig_id(form, claims) if contested and not hyphenated
                         and (claims[0]["approved"] or claims[0].get("known")) else ""),
        })
    return out


def link_owner(hit: dict, autos: dict[str, str]) -> str | None:
    """The identity a rule may link this hit to, before `once` is counted.

    The alias table's single licensed claimant, else the disambiguation of a
    contested form, else nothing. A printed citation (`citations.py`) can also resolve a
    contested surname; callers that apply it must ask it *first*, since `Wrangell, p. 338`
    names the book.
    """
    if hit["hyphenated"]:
        return None
    # A contested hit is never one claimant's: `Raven` opening a sentence reaches `raven`
    # and `Raven` both, and `autos["Raven"]` alone would pick one silently.
    if len(hit["ids"]) > 1:
        return hit["disambig"] or None
    return autos.get(hit["form"])


def rule_links(hits: list[dict], autos: dict[str, str],
               seen: set[str] | None = None) -> list[dict]:
    """The hits a rule may actually link, `scope: first` reduced to the first one.

    **One predicate for `generate` and `validate`**: if the placer and the re-deriver
    disagreed on "first", a page nobody edited would fail as stale.

    `hits` must be in document order, as `match` returns them. `seen` is the forms already
    linked earlier *on this page*: a caller marking up one block at a time passes a set it
    keeps for the page, and one holding the whole body can leave it out.

    **`seen` is keyed on the store's form, not the page's spelling**, so `Chukchee` and a
    line-broken `Chuk-chee` are one form for the count. A `hyphenated` hit neither takes
    the link nor consumes it.

    **A disambiguation link is always `once`, and counted per spelling**: a card on every
    `Eskimo` would bury the prose, but each of a word's forms is a name a reader meets in
    its own right — 1-031's `taˊn˙ñɪtan (pl. taˊn˙ñɪt)` links both.
    Counted on the card and the store's form, casefolded, so `Eskimo` opening a
    sentence and `ESKIMO` in a heading are one spelling and spend one link.
    A hit a citation resolved is the caller's to leave out of `hits`: it links
    the work, and must not spend the card's link on the way.
    """
    seen = set() if seen is None else seen
    out = []
    for h in hits:
        owner = link_owner(h, autos)
        if owner is None:
            continue
        if len(h["ids"]) > 1:
            key = f"{owner}\t{h['form'].casefold()}"
            if key in seen:
                continue
            seen.add(key)
        elif not h["auto"]:
            continue
        elif h["scope"] == "first":
            if h["form"] in seen:
                continue
            seen.add(h["form"])
        out.append(h)
    return out


#: Characters of prose to keep either side of a mention; `/search` shows the same.
WINDOW = 60


def window(text: str, start: int, end: int) -> tuple[str, str, str]:
    """`(before, match, after)` around a span, with `WINDOW` characters either side."""
    return (text[max(0, start - WINDOW):start], text[start:end],
            text[end:end + WINDOW])


#: Stands in for each letter of a link in the text an unlinked hit is sought in. Not
#: a word character and not a space, so nothing matches it and nothing matches across
#: it: the words either side of a link are not a phrase the page sets.
_LINKED = "￼"


def _pieces(el, linked: bool = False):
    """`(text, inside a link?)` for an element's text in order, comments left out."""
    yield el.text or "", linked
    for kid in el:
        if isinstance(kid.tag, str):
            yield from _pieces(kid, linked or bool(kid.get("ref")))
        yield kid.tail or "", linked


def _unlinked_text(el) -> tuple[str, str]:
    """`(sought, shown)`: an element's text with its links blanked, and as printed.

    **Offsets into one are offsets into the other.** A hit is sought in the first, where a
    link already written cannot be counted again, and its window of prose is cut from the
    second, which still has every word.
    """
    sought, shown = [], []
    for text, linked in _pieces(el):
        text = unicodedata.normalize("NFD", text)
        shown.append(text)
        sought.append(re.sub(r"\S", _LINKED, text) if linked else text)
    return "".join(sought), "".join(shown)


def _linked(body) -> dict:
    """`{link: (the words before it, the words after)}`, a `WINDOW` of each. By
    the element and not its `id()`: lxml makes a new one for an element nothing holds."""
    from lxml import etree
    said, at = [], {}
    n = 0

    def go(el) -> None:
        nonlocal n
        start = n
        for text in (el.text, *(k for kid in el for k in (kid, kid.tail))):
            if text is None:
                continue
            if isinstance(text, str):
                said.append(unicodedata.normalize("NFD", text))
                n += len(said[-1])
            elif isinstance(text.tag, str) and etree.QName(text).localname != "sic":
                go(text)                # of a misprint the correction, not both
        if el.get("ref"):
            at[el] = start, n
    go(body)
    whole = "".join(said)
    out = {}
    for k, (start, end) in at.items():
        before, _, after = window(whole, start, end)
        # No piece of a word at either edge.
        if whole[max(0, start - WINDOW - 1):start - WINDOW].strip():
            before = before.partition(" ")[2]
        if whole[end + WINDOW:end + WINDOW + 1].strip():
            after = after.rpartition(" ")[0]
        out[k] = " ".join(before.split()), " ".join(after.split())
    return out


def _by_line(text: str) -> str:
    """Runs of space collapsed within each line, the line breaks kept."""
    return "\n".join(" ".join(ln.split()) for ln in text.splitlines())


def naming(ids, refs, store: dict, root: Path = Path(".")) -> list[str]:
    """Which of these pages have a name of `ids` in their text, linked or not. Read as
    printed and as corrected, since a link stands on either."""
    from lxml import etree

    from .tei_html import page_source

    ids = set(ids)
    wanted = {f: c for f, c in alias_index(store).items() if any(x["id"] in ids for x in c)}
    made = matcher(wanted)

    def text(el, leave: str) -> str:
        out = [el.text or ""]
        for kid in el:
            if isinstance(kid.tag, str) and etree.QName(kid).localname != leave:
                out.append(text(kid, leave))
            out.append(kid.tail or "")
        return "".join(out)

    def has(ref: str) -> bool:
        path, _rank = page_source(ref, root)
        if path is None:
            return False
        try:
            body = etree.parse(str(path)).getroot().find(".//{*}body")
        except (OSError, etree.XMLSyntaxError):
            return False
        return body is not None and any(
            match(_by_line(unicodedata.normalize("NFD", text(body, leave))), wanted, made)
            for leave in ("corr", "sic"))

    return [r for r in refs if has(r)] if wanted else []


def occurrences(ids, refs, store: dict, root: Path = Path("."),
                tick: Callable | None = None) -> dict:
    """Where these entities appear across `refs`: `{id: {linked, unlinked}}`.

    **The corpus is the caller's.** `entity occurrences` passes every page in `tei/`; the
    reading view passes the pages it is serving, so a mention never names one it would 404.

    A row's `rank` comes from `tei_html.page_source`, never read off the directory. `tei/`
    is not a second witness: a mention and the page's own `<rs>` are one derivation.

    **Linked and unlinked are counted apart**, the unlinked over a body with its links
    blanked: an unlinked hit means work outstanding, so a link must never count as one.
    """
    from lxml import etree

    from .ids import TEI_NS
    from .tei_html import page_source

    ids = list(ids)
    idx = alias_index(store)
    # Only the named entities' forms, for speed.
    wanted = {f: c for f, c in idx.items() if any(x["id"] in set(ids) for x in c)}
    made = matcher(wanted)
    out: dict[str, dict] = {i: {"linked": [], "unlinked": []} for i in ids}

    for ref in ptrack(refs, tick):
        path, rank = page_source(ref, root)
        if path is None:
            continue
        try:
            doc = etree.parse(str(path)).getroot()
        except (OSError, etree.XMLSyntaxError):
            continue
        body = doc.find(f".//{{{TEI_NS}}}body")
        around = _linked(body) if body is not None and any(
            el.get("ref") in out for el in body.iter()) else {}
        for el in doc.iter():
            r = el.get("ref")
            if r in out:
                before, after = around.get(el, ("", ""))
                out[r]["linked"].append({
                    "id": r, "ref": ref, "rank": rank,
                    "element": etree.QName(el).localname,
                    "resp": el.get("resp") or "",
                    "before": before, "text": " ".join("".join(el.itertext()).split()),
                    "after": after})
        if body is None:
            continue
        # **The line breaks must survive to `match`**, which reads them to tell a break
        # hyphen from the word's own. Only runs *within* a line collapse here; the windows
        # are flattened at the row, for display.
        sought, shown = map(_by_line, _unlinked_text(body))
        for h in match(sought, wanted, made):
            before, got, after = window(shown, h["start"], h["end"])
            for i in h["ids"]:
                if i in out:
                    out[i]["unlinked"].append({
                        "id": i, "ref": ref, "rank": rank, "form": h["form"],
                        "as_printed": " ".join(h["text"].split()),
                        "before": " ".join(before.split()),
                        "match": " ".join(got.split()),
                        "after": " ".join(after.split()),
                        "ambiguous": len(h["ids"]) > 1,
                        "hyphenated": h["hyphenated"]})
    return out


def seen(got: dict[str, dict], store: dict) -> dict[str, dict[str, str]]:
    """`{id: {form: page}}`: which of its spellings each entry of `occurrences` is printed by,
    linked or not, and the first page each is on."""
    idx = alias_index(store)
    made = matcher(idx)
    out: dict[str, dict[str, str]] = {i: {} for i in got}
    for i, rows in got.items():
        for r in rows["unlinked"]:
            out[i].setdefault(r["form"], r["ref"])
        for text, ref in {r["text"]: r["ref"] for r in reversed(rows["linked"])}.items():
            for h in match(text, idx, made):
                for f in made[1].get(h["text"], [h["form"]]):
                    if i in {c["id"] for c in idx.get(f, ())}:
                        out[i].setdefault(f, ref)
    return out


def misnamed_unprinted(root: Path, tick: Callable | None = None) -> list[str]:
    """Every name said to be in no book that a book of the workspace prints, but where it
    links to another entry."""
    from .tei_html import readable
    errors = []
    for book in workspace_texts(root):
        store = {i: {**r, "aliases": rows} for i, r in load(book).items()
                 if (rows := [{**t, "scope": ""} for t in r["aliases"]
                              if t["scope"] == UNPRINTED])}
        if store:
            got = occurrences(store, readable(book), store, book, tick)
            errors += [f"{i}: {names.keyed(f, root)} is `{UNPRINTED}`, and {stem(book)}-{ref} "
                       "prints it: make it `yes`, `once` or `no`"
                       for i, forms in seen(got, store).items() for f, ref in forms.items()]
    return errors


@names.one_look()
def check(root: Path = Path("."), tick: Callable | None = None,
          would: dict[Path, str | None] | None = None) -> dict:
    """The store gate. Errors are defects; rows are what a reader should see. `would` is the
    store as a change to these files would leave it, `None` a file gone.

    It cannot check whether an entry is *true*: that is what `review` and a human are for.
    """
    errors: list[str] = []
    doubtful: list[dict] = []
    store: dict[str, dict] = {}
    listed: dict[str, list[dict]] = {}
    native = frozenset().union(*map(native_langs, workspace_texts(root)))
    d = ent_dir(root)
    if d.is_dir():
        would = would or {}
        files = {*d.glob("*/*.md"), *would} - {p for p, text in would.items() if text is None}
        for p in ptrack(sorted(files), tick):
            text = would.get(p) or p.read_text(encoding="utf-8")
            errors += names.loose(text, root, ENTDIR, str(p))
            doubtful += names.doubtful(text, root, ENTDIR, str(p))
            if p.parent.name == DISAMBIG:
                continue        # checked below, against the cards the claims derive
            try:
                whole = parse(text, where=str(p), root=root)
                rec = for_text(whole, root)
            except (Malformed, ValueError) as e:
                errors.append(str(e))
                continue
            rec["dir_class"] = p.parent.name
            rec["stem"] = p.stem
            rec["path"] = str(p)
            if rec["class"] == DISAMBIG:
                errors.append(
                    f"{p}: `{DISAMBIG}:` is a form two or more entries claim, "
                    f"and is never an entry. A word's forms, members and account "
                    f"are a card file under `{DISAMBIG}/` (`parse_card`)")
            if rec["class"] != rec["dir_class"]:
                errors.append(
                    f"{p}: the heading says `{rec['class']}:` and the directory "
                    f"says `{rec['dir_class']}/`. A file's class is its identity, "
                    f"so moving it between directories renames the entity — if "
                    f"that is the intent, change both and re-point every @ref")
            if rec["slug"] != rec["stem"]:
                errors.append(f"{p}: the heading's slug is {rec['slug']!r}, "
                              f"the filename's is {rec['stem']!r}")
            if rec["id"] in store:
                errors.append(f"{p}: {rec['id']} is already defined at "
                              f"{store[rec['id']]['path']}")
                continue
            store[rec["id"]], listed[rec["id"]] = rec, whole["aliases"]
        # Stray files outside a class directory are silently invisible to
        # `glob("*/*.md")`, so name them rather than let one sit unread.
        for p in sorted(d.glob("*.md")):
            errors.append(f"{p}: sits outside a class directory. An entity lives "
                          f"at edition/entities/<class>/<slug>.md")

    # `edition/geo/` is tracked, so it is always there to check a shape's name against.
    # Anything *geometric* is `harness geo verify`'s, and reports rather than gates.
    shapes = geo_index(root).get("shapes", {})
    for rec in store.values():
        w = rec["within"]
        if w and w not in store:
            errors.append(f"{rec['path']}: `within: {w}` resolves to nothing")
        p = rec["part_of"]
        if p and p not in store:
            errors.append(f"{rec['path']}: `part-of: {p}` resolves to nothing")
        # The one-step cycle, with its own message: it is the mistake a copied file makes.
        if p and p == rec["id"]:
            errors.append(f"{rec['path']}: `part-of: {p}` names its own entry")
        # A geographical parent on anything else is a `within:` in the wrong field.
        if p and p in store and store[p]["class"] in GEO_CLASSES \
                and rec["class"] not in GEO_CLASSES:
            errors.append(
                f"{rec['path']}: `part-of: {p}` points at a place. `part-of:` is "
                f"what a thing belongs to; where it *is* goes in `within:`")
        # **`within:` is geography's and nothing else's.** A people filed inside a village
        # to borrow its extent would hang there in the atlas tree, and its extent would
        # not roll up to its ethnicity.
        if w and w in store and (rec["class"] not in GEO_CLASSES
                                 or store[w]["class"] not in GEO_CLASSES):
            errors.append(
                f"{rec['path']}: `within: {w}` — `within:` is containment among "
                f"the four geographical classes ({', '.join(GEO_CLASSES)}), and "
                f"one end of this is not one. What a thing belongs to is "
                f"`part-of:`; whose extent it takes is a `geo:` member")
        # Per member, so the message names the one that failed.
        for m in geo_shapes(rec):
            if m not in shapes:
                errors.append(
                    f"{rec['path']}: `geo: {m}` resolves to nothing in "
                    f"edition/geo/. `harness geo list` names every shape; if the "
                    f"source has no polygon for it, leave the member off and "
                    f"say so in the gloss rather than pointing at an "
                    f"approximation")
        for m in geo_refs(rec):
            if m == rec["id"]:
                errors.append(
                    f"{rec['path']}: `geo: {m}` names its own entry")
            elif m not in store:
                errors.append(
                    f"{rec['path']}: `geo: {m}` resolves to nothing")
        # A `[[class:slug]]` that resolves to nothing would render as a dead link.
        for target in sorted(set(WIKILINK.findall(rec["gloss"]))
                             | {m for t in rec["aliases"]
                                for m in WIKILINK.findall(t["note"])}):
            if target not in store:
                errors.append(f"{rec['path']}: [[{target}]] resolves to nothing")
        # `[form](#lang-xx)` must name a Tier-1 language, or it renders as the
        # markdown it is. Whether the form is attested is a question about one
        # text's `gt/ocr/`, and this store is shared across texts, so it is
        # `annotation check`'s to ask and not this gate's.
        for prose in (rec["gloss"], *(t["note"] for t in rec["aliases"])):
            for form, code in langs.LANG_LINK.findall(prose):
                if not langs.is_tier1(code, native):
                    errors.append(
                        f"{rec['path']}: `[{form}](#lang-{code})` — `{code}` is "
                        f"not a Tier-1 language in any text here, and the lexicon "
                        f"holds no other")
        # A bare ref means nothing once a workspace has two texts. Only a store the
        # workspace holds has that problem; a text's own may say what it likes.
        if ent_dir(root) != Path(root) / ENTDIR:
            for prose in (rec["gloss"], *(t["note"] for t in rec["aliases"])):
                errors += [f"{rec['path']}: {e}" for e in citation_errors(prose, root)]
    stems = workspace_stems(root)
    errors += [f"{r['path']}: `## aliases: {s}` names a text no project here declares"
               for r in store.values() for s in r["texts"] if s not in stems]
    errors += [f"two texts here declare the stem `{s}`, so `{s}-PP-NNN` names no one page"
               for s in sorted({s for s in stems if stems.count(s) > 1})]
    # Acyclic, so a containment chain terminates. **Three edge kinds, walked separately**, so
    # the message names the field to edit. Depth-first, because `geo:` is many-valued.
    #
    # **A cycle that crosses two fields is deliberately not gated** (`A geo: B` with `B
    # within: A`): `extent_of`'s path guard terminates on it, and an error would name no
    # single line to fix.
    def _cycles(edges, label: str) -> None:
        def walk(ident: str, path: list[str], seen: set[str]) -> None:
            for nxt in edges(store[ident]) if ident in store else ():
                if nxt not in store:
                    continue
                if nxt in path:
                    errors.append(
                        f"`{label}:` cycle: {' → '.join(path + [nxt])}")
                    continue
                if nxt in seen:
                    continue
                seen.add(nxt)
                walk(nxt, path + [nxt], seen)

        for rec in store.values():
            walk(rec["id"], [rec["id"]], set())

    _cycles(lambda r: [r["within"]] if r["within"] else [], "within")
    _cycles(lambda r: [r["part_of"]] if r["part_of"] else [], "part-of")
    _cycles(geo_refs, "geo")

    # **A card file is the word, stated once** (`parse_card`). So a card form on an entry's
    # own alias table is the same claim twice, a form on two cards is two words with one
    # spelling, and a casefold variant on a non-member's table is a sense the card leaves
    # out.
    try:
        authored = cards(root, would)
    except (Malformed, names.Unnamed) as e:
        errors.append(str(e))
        authored = {}
    own = {i: list(r["aliases"]) for i, r in store.items()}
    word_of: dict[str, str] = {}
    for ident, card in authored.items():
        where = card["path"]
        slug = ident.split(":", 1)[1]
        if card["stem"] != slug:
            errors.append(f"{where}: named {card['stem']!r}, but its heading is "
                          f"{ident!r}")
        missing = [i for i in card["members"] if i not in store]
        if missing:
            errors.append(f"{where}: `members:` names {', '.join(missing)}, "
                          f"which the store does not hold")
        for f in card["forms"]:
            if f["form"] in word_of:
                errors.append(f"{where}: {f['form']!r} is also a form of "
                              f"{word_of[f['form']]}; a spelling is one word's")
            word_of[f["form"]] = ident
    folded = {form.casefold(): ident for form, ident in word_of.items()}
    for i, rows in sorted(own.items()):
        for t in rows:
            ident = word_of.get(t["form"])
            if ident:
                errors.append(f"{store[i]['path']}: alias {t['form']!r} is a form "
                              f"of {ident}, whose card lends it to its members; "
                              f"delete the row (and name the entry in the card's "
                              f"`members:` if it is a sense the card leaves out)")
                continue
            ident = folded.get(t["form"].casefold())
            if ident and i not in authored[ident]["members"]:
                errors.append(f"{store[i]['path']}: alias {t['form']!r} meets "
                              f"{ident}'s forms on the case ladder, so the card "
                              f"lists {i}; name it in the card's `members:` or "
                              f"narrow the form")
    where = {**{i: r["path"] for i, r in store.items()},
             **{i: c["path"] for i, c in authored.items()}}
    errors += [f"{where[i]}: {why}" for i, why in entity_variants.repeated(
        {**listed, **{i: c["forms"] for i, c in authored.items()}}, root)]
    card_claims(store, authored)
    entity_variants.lend(store, listed, root)

    idx = alias_index(store)
    # **Censused over the case ladder, because that is what `match` will do**: `raven` and
    # `Raven` on two entities meet at the `Raven` a sentence opens with. `rows` names the
    # spellings that met, so a collision at a variant nobody typed can be traced to the two
    # files.
    #
    # **Once, at the lowest rung where the claimants meet**, so `MURDOCH` does not repeat
    # `Murdoch`: grouped on (the rows that met, the entities that claim them), the lowest
    # variant kept.
    by_variant: dict[str, dict[str, tuple[str, dict]]] = {}
    rung: dict[str, int] = {}
    raised_from: dict[str, set[str]] = {}
    for form, claims in idx.items():
        for step, variant in enumerate(form_variants(form, is_russian(claims))):
            met = by_variant.setdefault(variant, {})
            rung[variant] = min(rung.get(variant, step), step)
            raised_from.setdefault(variant, set()).add(form)
            for c in claims:
                # An entity holding this variant through two rows owns it if
                # either links by rule, so the rule-linked row is the one kept.
                held = met.get(c["id"])
                if held is None or (c["auto"] and not held[1]["auto"]):
                    met[c["id"]] = (form, c)
    lowest: dict[tuple, str] = {}
    for variant, met in by_variant.items():
        if len(met) < 2:
            continue
        key = (frozenset(raised_from[variant]), frozenset(met))
        held = lowest.get(key)
        if held is None or (rung[variant], variant) < (rung[held], held):
            lowest[key] = variant
    collisions = []
    for form in sorted(set(lowest.values())):
        met = by_variant[form]
        ids = sorted(met)
        autos = [i for i in ids if met[i][1]["auto"]]
        rows = sorted({met[i][0] for i in ids})
        collisions.append({"form": form, "claimed_by": " ".join(ids),
                           "auto": len(autos),
                           "unapproved": " ".join(i for i in ids if not met[i][1]["approved"]),
                           "rows": " ".join(rows) if rows != [form] else ""})
        # What is unapproved gives way, or waits as a question, and fails nothing.
        autos = [i for i in autos if met[i][1]["approved"]]
        if len(autos) > 1:
            raised = ("" if rows == [form] else
                      f" The store spells it {' and '.join(repr(r) for r in rows)}"
                      "; the case ladder brings them together here, and a row is"
                      " reached by every case above its own.")
            errors.append(
                f"alias {form!r} is rule-linked for "
                f"{' and '.join(sorted(autos))}. Two entities cannot both own a "
                f"form unconditionally — set all but one to `auto: no` (the form "
                f"links to {disambig_id(form, [m[1] for m in met.values()])} "
                f"either way), or narrow the forms "
                f"until they no longer collide. `once` collides exactly as `yes` "
                f"does: it narrows how many links a page gets, not which entity "
                f"the form means."
                + raised)

    # Two contested spellings sharing one card's address need a human's yes: it was the
    # slug rule's doing and nobody's choice.
    derived = disambiguations(idx)
    for d in derived.values():
        if d["clash"]:
            errors.append(
                f"{d['id']} is the address of more than one contested spelling "
                f"({', '.join(repr(f) for f in d['forms'])}), so one card lists "
                f"{', '.join(d['ids'])}. Rename one claimant's alias, or make "
                f"them one word: a card file under `{DISAMBIG}/` listing both "
                f"as its forms")

    # **A card's account links only what resolves.** Its forms and members
    # were held to the store above, before they were lent.
    for card in authored.values():
        where = card["path"]
        for link in WIKILINK.findall(card["gloss"]):
            if link not in store and link not in derived:
                errors.append(f"{where}: [[{link}]] resolves to nothing")

    # **A worklist, never a gate.** Most untagged forms are the book's own English, where a
    # language adds nothing, and a gate would be answered by deleting the alias.
    untagged = sum(1 for r in store.values() for t in r["aliases"] if not t["lang"])
    mentions = apparatus_mentions(store)

    # The picture ledger's errors are this store's: `image:` is a field of an entry.
    ledger = pictures.load(root)
    pic_errors, pic_rows = pictures.audit(store, ledger, root, pictures.elsewhere(root))
    errors += pic_errors

    auto = auto_forms(idx)
    return {
        "entities": len(store),
        "unapproved": sum(1 for r in store.values() if not approved(r)),
        "aliases": len(idx),
        "auto_aliases": len(auto),
        "aliases_untagged": untagged,
        "apparatus_mentions": mentions,
        "pictures": sum(1 for r in store.values()
                        if pictures.resolve(r, ledger)),
        "collisions": collisions,
        "picture_rows": pic_rows,
        "doubtful": doubtful,
        "errors": errors,
        "ok": not errors,
    }
