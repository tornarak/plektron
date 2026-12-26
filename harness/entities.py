"""The entity store — the encyclopedia, one markdown file per entity.

**An identity is `class:slug`, always.** `person:jochelson` and
`source:jochelson` are two entities: the man and the book he wrote are cited on
the same page by the same string, and an identity scheme that cannot hold them
apart would resolve one to the other silently. The class is not decoration on
the slug; it is half the name.

It lives twice, and that is deliberate. On disk the class is the directory
(`edition/entities/person/jochelson.md`), because a colon in a filename is a
portability trap; inside the file it is the first half of the `#` heading. The
ground-truth loss happened because a file's role lived *only* in its directory
name, so nothing could tell an export shell from a hand-keyed page once the
directory was gone. Here the file says what it is, `check` compares the two, and
a moved file is an error rather than a reclassification.

**What the store is for.** It is the referent of every `@ref` in the corpus,
and the source of the alias vocabulary that the generator applies by rule. It
is human-authored: a model may propose an entry in its report and the
coordinator runs `entity new`, but nothing mints one unreviewed — the same
remit that keeps a model from originating a glyph.

**The aliases are the mechanical half, and their firewall is structural.** An
alias table says "this form, in this book, means this entity", which is a
judgement a human makes once with the corpus in view. Applying it is a rule.
The bar for applying it *without* asking is deliberately high and mechanical,
not disciplinary — see `auto_forms`: a form two entities claim is ambiguous by
construction, whatever either file says about it, and no amount of care by the
author of one of them can make it unambiguous.

**An alias carries the language it is a name in**, from `langs.ALIAS_LANGS`.
Seven entries used to write `lang:ckt` and `lang:rus` into the *note* column,
where the fact was real, unreadable and uncheckable — an entity's Russian and
Chukchi names are exactly what a reader of an ethnography wants and exactly what
no free-text column can be asked for. It is optional, because requiring it would
make an editorial pass out of a schema change; blank means **unstated**, which
`check` counts as a worklist and never gates on. A code outside the vocabulary
*is* an error: that is a typo, not a gap.

The column deliberately buys nothing mechanical yet. In particular it does
**not** narrow `detectors.entity_forms` — an alias suppresses `lexicon_miss`
whatever language it is in, exactly as before — so the one case no mechanical
test separates, an unmarked romanized native form, is still suppressed and still
open. The field records the fact; nothing infers from it.

**There is no `since:`.** The store carried one — the page whose reading
prompted the entry — required on the argument that an apparatus store which
cannot be traced back to a page is unauditable. That argument was right and its
answer is now better: the card derives *every* page the entity is mentioned on,
from the corpus, on every load. **A `since:` is satisfied by typing a plausible
ref; an empty mentions list is not**, so the field was the weaker witness of the
two, and requiring it kept out entries the book plainly contains whose attesting
page happens to be among the 558 not yet transcribed. `entity occurrences --all`
is where an unwitnessed entry shows up now, as a row reading 0 and 0.

**This store is also the corpus's proper-noun dictionary**, and the direction of
that is worth being exact about. `config/lexicon_extra.txt` suppresses
`lexicon_miss` and nothing else because it *structurally cannot* reach anything
else; the entity store can, so `detectors.entity_forms` reads only the one thing
out of it that a spellcheck can use — the components of every canonical and
alias form — and `lexicon_miss` tests only ASCII components of length > 3, so
a native alias in an alias table is inert there by construction. The proper
nouns that used to be listed in both files now live here alone, one entry each,
each naming the page that first attested it.

**One matcher, three callers.** `harness tei generate` links what clears the
bar, `harness tei context` shows the reviewer every hit including the ones that
did not, and `harness tei validate` re-derives each `#mz` link on every run.
Three implementations of one rule would be three witnesses that are one, and
they would drift in the direction that hides the drift.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from . import langs, pictures, russian
from .chapters import slugify
from .geo import index as geo_index
from .langs import ALIAS_LANGS, is_known
from .layout import STEM_RE, citation_errors, shared, stem, workspace_stems
from .lookup import case_variants
from .parallel import ptrack

ENTDIR = "edition/entities"

#: What a gloss holds until somebody writes one. A state of the file, and no
#: reader is told about it: a card with this gloss prints no gloss at all.
UNWRITTEN = "(unwritten)"

#: Words about the tooling, in prose a reader is shown: a path, a verb, a field.
#: Deliberately narrow, since a worklist that cries wolf is one nobody reads, and
#: so a floor: it cannot see a sentence about the project in plain English.
APPARATUS_WORDS = re.compile(
    r"\b(?:gt|mz|tei|config)/|\bedition/|\bharness\b|\.json\b|\bcollator\b"
    r"|\b(?:this|the) store\b|\bauto: "
    r"|`(?:entity|geo|tei|lexicon|corpus) [a-z]"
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
#: The vocabulary is its own, deliberately, rather than reusing `NAME_TYPES`
#: verbatim: a class is written into every `@ref` in the corpus, so it wants
#: `person:`, not `anthroponym:`. The mapping is what holds the two together, and
#: `tei validate` uses it to refuse a `<name type="toponym" ref="event:…">`.
#:
#: The four with no name-type are the reason `<rs>` exists here. `NAME_TYPES` is
#: scoped to what a reader of a page can see and record — it excludes `taxon`
#: outright ("the binomials are Latin in English prose and out of scope") and has
#: no member for an institution or a work. Those are exactly the entities
#: an alias table can find reliably, and linking them says "this string refers to
#: that entity", not "the page marked a proper noun here".
#:
#: **`sky:` is stars, constellations and the Milky Way**, and it has no
#: name-type on purpose. Bogoras names some fourteen of them, each with a
#: Chukchee name beside the classical one, and narrates several as persons — the
#: Sun is a man, and `being:` would be the obvious home if the class did not
#: then assert `mythonym` on every `<name @ref>` pointing at it. It would be
#: wrong wherever the page means the star: "Orion" in a sentence about when to
#: expect the frost is an asterism and nothing else, and only the sentence says
#: which. So the class says where the thing is and declines to say what a page
#: meant by it, which is what `<rs>` is for and what the four None classes have
#: in common. Not a `GEO_CLASS`: a `within:` chain is about the earth, and the
#: atlas draws nothing here.
#:
#: **There is no `language:`.** There was, and it earned nothing: nine of its ten
#: entries claimed the very polygon their `people:` counterpart already claimed,
#: nine of ten glosses were unwritten, and nothing in the code path that matters
#: consulted it — `langs.py` is the language table that binds `xml:lang` and the
#: lexicon index, and it names its witnesses as a `people:` entry, a `langarea:`
#: shape or an authority's `lang`. What it did do was make "Chukchee" ambiguous
#: by construction, which cost 423 candidate comments, a third of the pages'
#: whole comment worklist, over a distinction this book does not draw: every language in
#: it is its people's. The lexicon is the language's encyclopedia here.
#:
#: **Four geographical classes, not two, and the cut is by what a map draws.**
#: `place:` used to hold a village and a peninsula alike and `water:` a river and
#: an ocean, which made the class useless for the two things a class is for: an
#: atlas that shows a settlement, a land region, a drainage and a body of open
#: water in one hue is a field of overlapping outlines, and a `within:` chain
#: that cannot tell a point from a region cannot say that a town inside a bay is
#: an error. So: `place:` a terrestrial **point**, `land:` a terrestrial
#: **region**, `river:` a watercourse and the basin it drains, `water:` a body of
#: standing or open water. `geo`'s four shape kinds — `region`, `watershed`,
#: `marine`, and a bare `geo:` point — are what each one is drawn from, so the
#: class and the shape are one fact stated once.
#:
#: **`land:` and `river:` carry the same `@type` as the class they split from**,
#: which is not a convenience: a page's `<name type="toponym">` records that a
#: reader saw a place-name, and whether that name denotes a point or a region is
#: the store's business and never the page's. That equality is exactly what
#: licenses `entity rename` to move an entry between them (`cli/_entity.py`)
#: while it still refuses `place:` → `water:`, which would contradict the page.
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
#: chain is *about*. Named here rather than inferred from `ENTITY_CLASSES`'
#: values, which are onomastic categories and split `place`/`land` from
#: `water`/`river` on a distinction — toponym against hydronym — that has
#: nothing to do with whether a thing can contain another.
GEO_CLASSES = ("place", "land", "water", "river")


def link_tags(owner: str, over_name: bool = False, resp: str = "#mz") -> tuple[str, str]:
    """The open and close tag a rule link takes — the entity's class decides.

    **The one place the tag is chosen**, because two writers emit rule links —
    `generate._entity_spans`, and `relink`, whose rewrite `missing` reports —
    and a page that disagrees with the generator about its own markup is the
    drift `#mz` exists to make impossible.

    **A geographic link is a `<name>` carrying its type; every other link is a
    bare `<rs>`.** The cut is not confidence in the alias but what the element
    *asserts*. `<rs>` says only "this string refers to that entity", which is all
    a rule can say about *the Expedition* or *Reindeer Chukchee*: those are
    common-noun aliases, and a `<name>` around a common noun invents an entity
    the book does not have. The four `GEO_CLASSES`' aliases are named things by
    construction — a settlement, a range, a bay, a river — so the stronger
    assertion holds for exactly them, and `validate` refuses `#mz` on a `<name>`
    anywhere else.

    **The type is derived, never read off the page.** A human ratified the entry
    under its class, `ENTITY_CLASSES` maps that class to its onomastic category,
    and a rule links only a form *one* entity claims — so nothing here chooses
    between `river:anadyr` and `water:anadyr-bay`; the alias table did. That is
    the whole of what the rank licenses: re-derived from the store on every run,
    failing rather than going stale.

    **`over_name` is the enclosure of a span the page already marked `<name>`,
    and it takes `<rs>` whatever the class.** Not to dodge a nesting the schema
    permits, but because the inner element is the page's own witness that a
    proper noun stands here — read by a human, at `#llm` or above. A `#mz`
    `<name>` wrapped round it would state that same thing a second time from the
    store, and the two could then differ: one span, two categories, and no way
    to tell which was read. Enclosing a `<foreign>` or a `<term>` asserts no such
    thing, so those take the typed `<name>` like bare prose.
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

#: The alias column's three values → how widely a rule may apply the form.
#:
#: **`once` is what most of the store's ethnonyms want and neither of the other
#: two gives them.** `Chukchee` is not doubtful — it means one people wherever
#: the book sets it — but it is set some five thousand times, and a link on
#: every instance is a page the reader cannot see the prose through. Marking it
#: `no` to keep the text readable made the store say the opposite of what its
#: author meant, and cost 423 candidate comments, a third of the pages' whole
#: comment worklist, asking a reader to re-decide a question nobody had.
#:
#: The reader's convention answers it: link the **first occurrence on the page**
#: and leave the rest bare. That is mechanical, so it stays `#mz` and
#: re-derives; the page is the unit because the page is what a reader has in
#: front of them, and because it is the unit `generate` already works in.
#:
#: **Once per *form*, not per entity**, which is worth stating because the name
#: reads the other way. The alias table is keyed on forms and `once` is a
#: property of a row, so a page setting both `Chukchee` and `Chukchee tribe`
#: links each. Measured: 204 pages take one link, four take two, and one takes
#: seven — `1-031`, where Bogoras enumerates the people's names in five
#: languages and every one of them is exactly the form a reader would follow.
#: Per entity would also make a row's meaning depend on its neighbours, a `once`
#: form then competing with some other row's `yes`.
#:
#: `auto` stays the boolean "a rule may link this at all" — true for `yes` and
#: `once` alike — and the scope is a second key, because eight call sites test
#: `claim["auto"]` for truthiness and a tri-valued string would make `"no"`
#: true in all eight at once, silently.
AUTO_VALUES = {"yes": "all", "once": "first", "no": ""}

#: `proposed` is what `entity new` writes and what a browser audit clears.
#: Only a human moves an entry to `ratified`, and only a ratified entry may be
#: linked by rule — a machine link resting on an unaudited entry would be the
#: pass promoting its own proposal, one artifact removed.
STATUSES = ("proposed", "ratified")

#: The section an entity's alias table lives under. Named as a constant because
#: the parser refuses the *old* spelling by name, and the two must not drift.
ALIASES = "aliases"
#: One text's alias table, `## aliases: STEM`: its rows link on that text's pages
#: only, and only once its own `- status:` line says `ratified`.
_TEXT_TABLE = re.compile(rf"^{ALIASES}:\s+(\S+)$")

# The entity record's closed key set, in two halves, on `lines.LINE_FIELDS`' and
# `proposal_check.ISSUE_FIELDS`' arrangement: a tuple naming the keys, and a
# **runtime** test that a record's keys equal it (`test_record_shapes.py`).
#
# **The split is the point, and it is a real distinction rather than tidiness.**
# `parse` reads one file's text and knows nothing about where that file sits;
# `load` walks the store and adds the three facts only the walk can supply. So a
# `parse` result genuinely has no `path`, and code holding one must not reach for
# it — `cli/_entity.py` binds a bare `parse` result at two sites, and today
# neither subscripts `path`. That is luck rather than design, and the split is
# what turns it into something a checker can state.
PARSE_FIELDS = (
    "id", "class", "slug", "canonical", "status", "alias_texts",
    "within", "part_of", "geo", "frame", "links",
    "authority", "image", "image_source", "image_caption", "aliases", "gloss",
)

#: What `load` adds on top: where the file was found, which is not in the file,
#: and `lead`, the pattern a surname's link may widen over (`name_lead`), which
#: needs the text's bibliography and title list as well as the file.
LOAD_FIELDS = ("dir_class", "stem", "path", "lead")

ENTITY_FIELDS = PARSE_FIELDS + LOAD_FIELDS

#: One row of an entity's alias table. Its own closed set, because the rows are
#: emitted as a TOON table by `entity show` and carry the same raggedness hazard
#: one level down: `lang` is `""` where unstated, never absent. `word` is the
#: card a row comes from: `""` on a row the entry's own file holds, and the
#: card's slug on one `load` lends it from a card file's forms (`card_claims`).
#: `status` is that card's, which such a claim stands at; `""` on the entry's own
#: rows, which stand at the entry's.
ALIAS_FIELDS = ("form", "lang", "auto", "scope", "note", "word", "status", "text")


class AliasRow(TypedDict):
    """One row of the alias table. `lang: ""` means unstated, and that is a
    claim the store makes on purpose — 439 of 711 rows are the book's own
    English, where saying so adds nothing."""
    form: str
    lang: str
    auto: bool
    scope: str
    note: str
    word: str
    status: str


class ParsedEntity(TypedDict):
    """One entity file's own content, as `parse` returns it.

    Everything here comes from the text. `frame` is `tuple | None` because an
    entity may declare no reference frame; `geo`, `links` and `aliases` are
    lists, which is why an entity record is **not** TOON-flat and `entity show`
    renders it as a document rather than a row — the opposite trade from
    `lines.LineRec`, and made deliberately.
    """
    id: str
    class_: str          # spelled `class` in the record; see ENTITY_FIELDS
    slug: str
    canonical: str
    status: str
    ratified: tuple[str, ...]
    within: str
    part_of: str
    geo: list
    frame: tuple | None
    links: list
    authority: str
    image: str           # "", "none", "commons:<file key>" or "file:<path>"
    image_source: str    # a `file:` picture's origin, its record's URL
    image_caption: str   # and its credit, as the card prints it
    aliases: list[AliasRow]
    gloss: str

#: How one entry names another, in a gloss or an alias note. Brackets rather
#: than a bare `class:slug`, so a reference is distinguishable from prose that
#: merely mentions the shape of one, and so `check` can refuse a dangling target.
WIKILINK = re.compile(r"\[\[([a-z]+:[a-z0-9][a-z0-9-]*)\]\]")

_HDR = re.compile(r"^#\s+([a-z]+):([a-z0-9][a-z0-9-]*)\s+—\s+(.+?)\s*$", re.M)
#: `[a-z-]`, not `[a-z]`: `part-of:` is the first field with a hyphen in its
#: name, and under the old pattern its line simply did not match — so the field
#: was **silently discarded**, the record carried an empty value, and every gate
#: passed. A store whose parser drops what it does not recognise is the shape
#: this repository has already been hurt by once.
_FIELD = re.compile(r"^-\s+([a-z][a-z-]*):\s*(.*?)\s*$", re.M)

#: Every key `parse` reads. Held as a set so an unrecognised one can be refused
#: rather than ignored — the second half of the fix above, and the half that
#: makes the first unnecessary next time. A typo'd `- withn:` used to parse
#: cleanly into nothing.
KNOWN_FIELDS = frozenset({
    "status", "within", "part-of", "geo", "frame", "link", "authority", "image",
    "image-source", "image-caption",
})

#: Fields this store used to have. **Tolerated and inert**, never an error: a
#: `since:` left in a file carries nothing and renders nowhere, and refusing it
#: would turn removing a field into a migration of every record that ever had
#: one. Named here rather than passed over silently, so the difference between
#: "we dropped this" and "you typed it wrong" is written down.
#:
#: `area:` named a shape while `geo:` held a point, and the two answered one
#: question — which is why `parse` used to refuse a record carrying both. It is
#: a `geo:` member now. Inert rather than refused for the reason above, and the
#: reason has teeth here: 66 records carried one, `tools/migrate_geo_field.py`
#: rewrote every one, and a copy of this store from before that run should read
#: as out of date rather than as broken.
RETIRED_FIELDS = frozenset({"since", "area"})
_SECTION = re.compile(r"^##\s+(\S+(?::\s+\S+)?)\s*$", re.M)
_ROW = re.compile(r"^\|(.*)\|\s*$", re.M)
#: An alias boundary. `\w` alone is not enough on NFD text: a combining mark is
#: not a word character to Python, so `\bJesup\b` would happily match the first
#: five characters of a Tier-1 form whose sixth is a combining diaeresis.
#: Spelled with `chr()` rather than as literal characters: a combining mark
#: written next to a `w` in this file's own source composes with it under the
#: NFD/NFC round trip an editor may apply, and `[\ẁ-ͯ]` is a silently invalid
#: range rather than a syntax error at import.
_MARKS = "\\w" + chr(0x300) + "-" + chr(0x36F)

#: The footnote sort, which `\w` matches and which is **not part of the word in
#: front of it**. `keying_spec.md` §2.10 settles this corpus-wide: a marker is
#: always the Unicode superscript and a superscript digit is never anything else,
#: so no reading is being made here — the spec already made it.
#:
#: **The failure it fixes was silent in both directions.** `Ciˊṛluk⁶` on 1-051
#: put the alias in front of a marker, `\w` matched the marker, the right
#: boundary failed, and `match` returned no hit — so the generator neither linked
#: the form nor raised it as a candidate, and nothing anywhere said a name had
#: been passed over. Measured over the keyed corpus: 69 lines set a word against
#: a marker, and about twenty of those words are entity forms — `Nelson` six
#: times, `Nordenskiöld` and `Schrenck` twice each, `Kiˊhi`, `Karbaschan`,
#: `Shoudon`, `Хатырка`. A footnote is what an author hangs on the names that
#: needed a source, which is why this lands on exactly the wrong words.
#:
#: Right side only. A marker sits after its reference, and at the opener it is
#: followed by a space (§2.10), so nothing is gained by widening the left
#: boundary and a lookbehind holding a lookbehind is worth avoiding.
_SUP = "²³¹⁰⁴⁵⁶⁷⁸⁹"
_BEFORE = f"(?<![{_MARKS}])"
_AFTER = f"(?!(?![{_SUP}])[{_MARKS}])"


class Malformed(ValueError):
    """A file the parser will not guess at. The message names the file and the line.

    **`ValueError` so `cli.main` catches it.** That handler nets
    `(ValueError, FileNotFoundError, KeyError, OSError)` and no project class, so
    a plain `Exception` here reached the user as a traceback from every consumer
    of this store but `entity check` — `load` parses every record and does not
    catch, and `validate`, `generate`, `context`, `detectors` and the reading
    view all call it. One malformed file gave a clean `ERROR:` line from one verb
    and a stack trace from five. `zones_config.ConfigError` and
    `marks.MarksConfigError` already sit inside that net for the same reason.
    """


def ent_dir(root: Path = Path(".")) -> Path:
    return shared(root, ENTDIR)


def split_id(ent_id: str) -> tuple[str, str]:
    """`"person:bogoras"` → `("person", "bogoras")`. Raises on anything else.

    Every caller that accepts an identity from outside — a CLI argument, a
    `@ref`, a `within:` field — goes through here, so "what is a well-formed
    identity" has one answer and the error message is the same wherever it is
    wrong.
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

    **Split, never stripped of `|` first.** It used to strip every pipe at both
    ends, which ate any empty cell there: `| | ckt | yes | |` came back as two
    cells, its missing form invisible to the check that refuses one."""
    return [c.strip() for c in line.split("|")]


def _geo_member(raw: str, at: str = "") -> dict:
    """One `- geo:` line → a typed member. Raises `Malformed` on anything else.

    Three forms, told apart by the line's own spelling and by nothing else:

        - geo: 64.4051 -172.2409          a point
        - geo: langarea:chuk1273          a shape in `edition/geo/`
        - geo: place:naukan               another entity, extent transcluded

    **The disjointness of shape kinds from `ENTITY_CLASSES` is what makes this
    decidable**, and that invariant is older than this field: a shape kind is
    `langarea:` and never any live entity class, held apart on purpose so that
    an entity file carrying two ids two lines from each other cannot be misread. It used
    to be enforced negatively — an `area:` naming an entity class was refused
    outright, because it *looked* like a reference — and here the same fact is
    read positively: it *is* one. `geo bounds` has told the two apart by prefix
    alone since it was written, with no flag and no wrong guess available to it,
    and this is the same rule doing the same work one store lower down.

    Typed here rather than left as a string because `parse` is the one place
    that raises `Malformed`. A member whose floats are re-parsed at each of
    forty call sites is a member whose error message depends on who read it.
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


#: The three readings of `geo:`, each as a list. **Accessors and not record
#: keys**: a key restating a field is an invisible field, which is the rule
#: `property_rows` exists to keep, so the record holds the members once and
#: every caller asks for the reading it wants.
#:
#: They live here rather than in `geo.py` because classification needs
#: `ENTITY_CLASSES`, and because `entities` imports `geo` at module top while
#: `geo` imports `entities` lazily inside functions — a classifier over there
#: would invert that. `geo.py` re-exports all four, as it re-exports `children`,
#: for the reason written there: the atlas is the heaviest caller and should not
#: have to import the encyclopedia to read a field.
def geo_points(rec: dict) -> list[tuple[float, float]]:
    """Every point member, as `(lat, lon)` — the spelling `geo:` always had."""
    return [(m["lat"], m["lon"]) for m in rec["geo"] if m["kind"] == "point"]


def geo_shapes(rec: dict) -> list[str]:
    """Every shape member, as a `edition/geo/` id."""
    return [m["id"] for m in rec["geo"] if m["kind"] == "shape"]


def geo_refs(rec: dict) -> list[str]:
    """Every entity member, as an identity. What `extent_of` transcludes."""
    return [m["id"] for m in rec["geo"] if m["kind"] == "entity"]


def spell_geo(rec: dict) -> list[str]:
    """The members back as authored, one string per line the file holds.

    For anything that reports the field rather than resolving it — the CLI's
    "was" column, a migration's diff — so that no caller has to know how a point
    is spelled in order to print one.
    """
    return [f"{m['lat']} {m['lon']}" if m["kind"] == "point" else m["id"]
            for m in rec["geo"]]


def for_text(rec: dict, root: Path) -> dict:
    """`rec` as this text sees it: the workspace's rows and this text's own.

    **The identity is the workspace's; a form's licence is a text's.** `status`
    passes through untouched, since whether `river:kolyma` is the Kolyma does not
    depend on which book is open. The alias rows are filtered: `## aliases`
    (every text) and `## aliases: STEM` for this text, whose rows stand at that
    table's own status, and never above the entity's. Another text's table is
    not here at all, so a new text starts with no licensed form but the shared
    ones, and the generator asks a human about the rest instead of linking them.
    """
    own = stem(root)
    table = rec["alias_texts"].get(own, "proposed")
    here = "ratified" if rec["status"] == "ratified" and table == "ratified" else "proposed"
    return {**rec, "aliases": [
        {**t, "status": here} if t["text"] else t
        for t in rec["aliases"] if t["text"] in ("", own)]}


def ratify_text(text: str, root: Path) -> str:
    """An entry's file ratified from this text: the entity's own `- status:` and
    this text's alias table's. Unchanged if both were ratified already, or the
    file holds no status line to change.

    One act, because what a reader at this text affirms is the card as this text
    shows it: the identity, and the forms this text's pages link by.

    **Keyed off the lines the parser reads**, `annotations.set_status`'s rule and
    for its reason: `_FIELD` accepts `- status:proposed`, and fields are read only
    from the head, so a pattern over the whole file could rewrite a line of the
    gloss and report a ratification that did not happen. The table's status is
    the first line of its own section, and nowhere else.
    """
    first = _SECTION.search(text)
    for f in _FIELD.finditer(text[:first.start()] if first else text):
        if f[1] != "status":
            continue
        if f[2] == "proposed":
            text = f"{text[:f.start()]}- status: ratified{text[f.end(2):]}"
        break
    own = stem(root)
    marks = list(_SECTION.finditer(text))
    for i, m in enumerate(marks):
        t = _TEXT_TABLE.match(m.group(1))
        if t is None or t[1] != own:
            continue
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        st = _FIELD.search(text, m.end(), end)
        if st is not None and st[1] == "status" and st[2] == "proposed":
            text = f"{text[:st.start()]}- status: ratified{text[st.end(2):]}"
        break
    return text


def parse(text: str, where: str = "") -> dict:
    """One entity file's text → its record. Raises `Malformed` on anything unclear.

    NFD on read, as `figures.readings` does and for the same reason: the file is
    hand-maintained, it can drift between edits, and an alias's normal form must
    not depend on which session keyed it. An alias that fails to match because
    the store holds a precomposed `ö` and the page holds a decomposed one is a
    silent miss, which is the failure class this project is organised against.
    """
    text = unicodedata.normalize("NFD", text)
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

    status, *texts = (one("status") or "").split() or [None]
    if status not in STATUSES:
        raise Malformed(f"{at}status {status!r} — one of {', '.join(STATUSES)}")
    # **An entity is ratified once, for the workspace; its aliases per text.** The
    # identity is one fact whichever book names it. What a form means is a fact
    # about a book, so the text a ratification was made against lives on the
    # alias table it ratified (`## aliases: STEM`), and not here.
    if texts:
        raise Malformed(
            f"{at}status: `ratified` or `proposed`, with no text. An entity is "
            f"ratified for the workspace; the texts are the alias tables' — "
            f"`## aliases: {texts[0]}`, with its own `- status:` line")
    within = one("within")
    if within:
        split_id(within)          # raises with the same message as everywhere else

    # `part-of:` is **where `within:` is not**, and the split is the whole point
    # of having two fields. `within:` says where a thing *is* and is what the
    # atlas walks; this says what it *belongs to* and is read by nobody drawing
    # a map. One field carried both until the Naukans made the conflation
    # visible: they are a Yupik people who lived in one village, so `within:
    # people:yupik` inherited the entire Central-plus-Pacific Yupik language
    # area for a single settlement, and moving them to `within: place:naukan`
    # bought the extent by dropping the fact that they are Yupik at all.
    # Neither answer was wrong about its own half, which is the tell that the
    # question was two questions.
    #
    # Same shape as the `geo:`/`area:` rule one section down, inverted: there,
    # two fields said one thing and the second could only drift; here, one field
    # said two things and no reader could tell which it meant.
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
    seen = set()
    # `## aliases` is every text's; `## aliases: STEM` is one text's, ratified for
    # it by its own `- status:` line. A form stands in one table of a card: a row
    # two texts share belongs in `## aliases`, and a copy of it in each text's
    # table would be the same claim twice, free to drift.
    alias_texts: dict[str, str] = {}
    tables = [("", sections.get(ALIASES, ""))]
    for name, body in sections.items():
        t = _TEXT_TABLE.match(name)
        if t is None:
            continue
        own = t[1]
        if not STEM_RE.match(own):
            raise Malformed(f"{at}`## {name}`: {own!r} is not a text stem")
        st = _FIELD.match(body.lstrip("\n"))
        if st is None or st[1] != "status" or st[2] not in STATUSES:
            raise Malformed(f"{at}`## {name}` opens with `- status: proposed` or "
                            f"`- status: ratified`: the text's ratification of "
                            f"these rows")
        alias_texts[own] = st[2]
        tables.append((own, body))
    for text_stem, body in tables:
        for row in _ROW.finditer(body):
            cells = _cells(row.group(1))
            if set("".join(cells)) <= set("-: "):
                continue              # the header rule
            # **A row with no form is refused, whatever else it holds.** `entity
            # new` once wrote `| | | no | |` so the table had a body, and this
            # skipped it as too short to be a row — 36 of them stood in the store,
            # each one claiming nothing, and a scrape that counted rows counted
            # them. A header-only table is a table; a formless row is a defect.
            if not " ".join(cells[0].split()):
                raise Malformed(f"{at}an alias row with an empty form — a row says "
                                f"what form names this entry; delete it")
            if len(cells) < 3 or cells[0].lower() == "form":
                continue              # the header row's own labels
            form = " ".join(cells[0].split())
            if form in seen:
                raise Malformed(f"{at}alias {form!r} listed twice in one file — a row two "
                                f"texts share is one row, in `## {ALIASES}`")
            seen.add(form)
            # Blank is unstated, which is a claim the store is allowed to make. A
            # code that is not in the vocabulary is a typo, and the message names
            # what is on offer rather than leaving the author to find the table.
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
                    f"{at}alias {form!r}: `auto` is `yes`, `once` or `no` (got "
                    f"{auto!r}). It is the author's declaration that the form is "
                    f"safe out of context, so there is no default for it")
            aliases.append({"form": form, "lang": lang, "auto": auto != "no",
                            "scope": AUTO_VALUES[auto],
                            "note": cells[3] if len(cells) > 3 else "",
                            "word": "", "status": "", "text": text_stem})

    # **One location field, repeatable, and the field is the union of its
    # members.** It held exactly one point until it absorbed `area:`, and the
    # two had been one question with two spellings for as long as both existed —
    # which is why `parse` used to carry a rule refusing a record that answered
    # it twice. A field that needs a rule against contradicting itself is a
    # field that should not have been two.
    #
    # Deliberately **not** put through `one()`: several members is the ordinary
    # case now, not a defect.
    geo = [_geo_member(raw, at) for raw in fields.get("geo", [])]

    # **A frame is not an extent.** It says where the map should *look*, which is
    # a different question from where the entity *is*, and the default answer is
    # wrong at both ends of the store. A container with no shape takes the union
    # of everything beneath it: `place:russian-far-east` reached 103°E and 41.7°N
    # on the strength of the Lena and the Amur, two rivers named ten times
    # between them — a quarter of the northern hemisphere, curving round the
    # pole, with Alaska in shot. A *shape* frames on its parent, which is what
    # makes it mean something; but `place:chukchi-peninsula` is dense with
    # villages and Chukotka's box packs them into a corner.
    #
    # So it overrides whichever frame would have been derived, and nothing else:
    # `extent_of` is untouched, so an entity that contains this one still sizes
    # itself on the real geometry, and `member_shapes` still draws everything
    # beneath. Where to look, not what is there.
    #
    # West south east north, the order `index.json`'s `window` is written in and
    # the order `geo.extent_of` returns — a frame is a box, and `geo:`'s
    # latitude-first order is for a point. East may exceed 180: the atlas's frame
    # is continuous across the antimeridian and the Chukchi Peninsula sits at 190.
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

    # **The rule against a record answering "where is it" twice is gone**, and
    # it is gone because the question now has one field. It read: `geo:` and
    # `area:` are mutually exclusive and the shape wins, since `extent_of` would
    # read the shape and never look at a point beside it, so the point was
    # unreachable by construction and could only be a second, weaker statement
    # of the same fact that nothing kept in step.
    #
    # Every word of that was true of *two* fields. With one, a point beside a
    # shape is not a contradiction to adjudicate but two members of a union, and
    # `extent_of` reads both. What the old rule was protecting — that a record
    # says where one thing is, once — is now protected by there being one field
    # to say it in.
    image = one("image")
    if image:
        try:
            image = pictures.image_value(image)
        except ValueError as e:
            raise Malformed(f"{at}{e}") from None
    return {
        "id": f"{cls}:{slug}",
        "class": cls,
        "slug": slug,
        "canonical": canonical,
        "status": status,
        "alias_texts": alias_texts,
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


def load(root: Path = Path(".")) -> dict[str, dict]:
    """The whole store, keyed by identity. Absence is `{}`, not an exception.

    Each record carries `dir_class` — the directory it was found in — so `check`
    can compare it against the class the file claims. Everything else reads
    `class`, which is the file's own word.
    """
    out: dict[str, dict] = {}
    d = ent_dir(root)
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*/*.md")):
        if p.parent.name == DISAMBIG:
            continue            # a card's authored account, not an entry (`cards`)
        rec = for_text(parse(p.read_text(encoding="utf-8"), where=str(p)), root)
        rec["dir_class"] = p.parent.name
        rec["stem"] = p.stem
        rec["path"] = str(p)
        out[rec["id"]] = rec
    card_claims(out, cards(root))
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

    **A word's forms are written once, on its card, and only there.** A card file
    names the word's spellings and the entries it can mean, so each member claims
    each spelling. The rows are derived, made fresh on every load and never
    written back to an entry's file. Every caller of `alias_index`, `match` and
    the language lookup reads a member's claim exactly as it would read an alias
    row, with nothing to thread through.

    **The claim stands at the card's status**, not the member's: the account
    and its member list are what the editor read and ratified, and that is the
    audit a link to "one of these" rests on. A member not ratified for a text
    still appears on the card that text links to, as it did when the claims were
    per spelling. A member the store does not hold claims nothing here; `check`
    names it."""
    for card in authored.values():
        slug = card["id"].split(":", 1)[1]
        for ident in card["members"]:
            rec = store.get(ident)
            if rec is None:
                continue
            rec["aliases"] = [*rec["aliases"], *(
                {"form": f["form"], "lang": f["lang"], "auto": False, "scope": "",
                 "note": "", "word": slug, "status": card["status"], "text": ""}
                for f in card["forms"])]


def tree_parent(rec: dict) -> str:
    """Where this entity hangs: `within:` if it has one, else `part-of:`.

    **One function because three callers must agree exactly** — `children`,
    `geo.extent_of` and the card's *inherited* row — and a tree that disagreed
    with the extent would draw a node in one place and frame it on another.

    The fallback is scoped to `people:` and that scope is the whole of its
    honesty. A subgroup of an ethnicity lives inside that ethnicity's area by
    what the word means, so its parent's box is a true bound on it even where
    nobody has drawn the child; the Reindeer and Maritime Chukchi, the Kavraˊlɪt
    and the Chuvans have no shape and no village and would otherwise be absent
    from an atlas largely about them. Nothing else inherits: a `source:` that is
    `part-of:` a larger work is not *somewhere* because of it, and letting that
    edge into the tree would put a bibliography on the map.
    """
    if rec["within"]:
        return rec["within"]
    return rec["part_of"] if rec["class"] == "people" else ""


def kin_parent(rec: dict, store: dict) -> str:
    """The parent of this entity **within its own class** — `part-of:` first.

    The encyclopedia's counterpart to `tree_parent`, and the two must stay
    separate: **there are two hierarchies and collapsing them is what the
    `part-of:` split was for.** The atlas asks where a thing *is*, so it takes
    `within:` first; a class listing asks what a thing *belongs to*, so it takes
    `part-of:` first. `people:naukans` is `within: place:naukan` and `part-of:
    people:yupik` — under the atlas's edge it hangs from a village, which is
    right on a map and leaves `people:yupik` childless on a page about peoples.

    Returns nothing where neither parent is in the same class, which is what
    makes such an entry a top-level row of its own class rather than one the
    page silently drops.
    """
    for cand in (rec["part_of"], rec["within"]):
        if cand and store.get(cand, {}).get("class") == rec["class"]:
            return cand
    return ""


def kin_children(store: dict) -> dict[str, list[str]]:
    """`kin_parent` inverted — parent id to the ids directly under it.

    The encyclopedia's counterpart to `children`, and one function for the same
    reason: the class index and an entry's own card draw the same tree, and two
    inversions of the same edge would eventually draw two different ones. Every
    edge here is within a class, since `kin_parent` returns nothing across one.
    """
    kids: dict[str, list[str]] = {}
    for rec in store.values():
        up = kin_parent(rec, store)
        if up:
            kids.setdefault(up, []).append(rec["id"])
    for v in kids.values():
        v.sort()
    return kids


def children(store: dict) -> dict[str, list[str]]:
    """The tree inverted — parent id to the ids directly under it.

    **`within:` is containment in general, and the atlas is one reader of it.**
    This lived in `geo.py` while the tree was the geography's alone, which made
    a caller wanting `people:chuvans` under `people:yukaghir` import the
    geography to get it. It reads no coordinate and no shape — only the field —
    so it belongs beside the field. `geo.children` re-exports it, since the
    atlas is still the heaviest caller and its own reasoning is written there.

    Edges come from `tree_parent`, so a people with no geography of its own
    still hangs from its ethnicity. `within:` alone would have dropped exactly
    the four subgroups the split moved to `part-of:` — off the tree entirely,
    and out of `geo verify`'s worklist with them, which scopes to what the atlas
    can draw. A field split that made four records *less* visible would have
    been a bad trade.
    """
    kids: dict[str, list[str]] = {}
    for rec in store.values():
        up = tree_parent(rec)
        if up:
            kids.setdefault(up, []).append(rec["id"])
    for v in kids.values():
        v.sort()
    return kids


def relatives(ent_id: str, store: dict) -> list[str]:
    """Every ancestor and every descendant, at any depth.

    **Not the same set as what a map draws**, and that is the point of it
    existing. `geo.member_shapes` stops at the nearest descendant *with* a
    shape, so Chukotka is skipped on the Russian Far East's map and the Chukchi
    Peninsula below it never appears at all — yet both are one click from where
    a reader is standing, and both are what the pane exists to make cheap to
    reach.

    Cycle-safe by the same `seen` discipline as `geo.extent_of`: `check` gates
    acyclicity, but this runs inside a page render, where a hang is worse than a
    wrong answer.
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
    """Every entity above this one, **nearest first** and never itself.

    `relatives` returns the same nodes sorted by id, mixed in with the
    descendants, which answers "what is one click away" and not "what contains
    this". The order is the whole of the difference: a map framed on the first
    ancestor that will hold its subjects has to walk outward, and a tree that
    ends at a common ancestor has to know which of two candidates is nearer.

    Cycle-safe by the same `seen` discipline as the rest of this module.
    """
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

    Strictly: a selection is never its own frame. Selecting the Kolyma and one
    of its tributaries frames on what holds the Kolyma, not on the Kolyma — the
    same argument the single-subject map has always made, that a shape shown
    alone says what it looks like and a shape shown inside its container says
    where it is.

    Nearest-first over the *first* ident's chain, which is what makes "the first
    common ancestor" a well-defined node rather than a set. An empty selection
    has no container and gets no chain; two selections in unrelated trees get
    none either, and the caller falls back to the box that holds them both.
    """
    idents = list(idents)
    if not idents:
        return []
    chains = [set(ancestors(i, store)) for i in idents]
    return [a for a in ancestors(idents[0], store)
            if all(a in c for c in chains[1:])]


def roots(store: dict) -> list[str]:
    """Every entity with no parent, in id order.

    The tops of the forest, whatever their class. `/atlas` takes this and then
    narrows to the *located* ones, because a map of an unplaceable thing is a
    blank; the encyclopedia takes it whole, because an entry with no coordinate
    still has somewhere it belongs.
    """
    return sorted(i for i, r in store.items() if not r["within"])


def alias_index(store: dict[str, dict]) -> dict[str, list[dict]]:
    """`{form: [{id, lang, auto, scope, status}, …]}` — every claim on every form.

    A form appears once whoever claims it, so a collision is visible here and
    nowhere else: no single entity file can see that another one claims its
    alias.
    """
    idx: dict[str, list[dict]] = {}
    for rec in store.values():
        for t in rec["aliases"]:
            idx.setdefault(t["form"], []).append(
                {"id": rec["id"], "lang": t["lang"], "auto": t["auto"],
                 "scope": t["scope"], "status": t.get("status") or rec["status"],
                 "word": t.get("word", ""), "lead": rec.get("lead", "")})
    return idx


def alias_langs(idx: dict[str, list[dict]]) -> dict[str, str]:
    """`{form: lang}` for every form whose claims all name one language and all
    stand ratified — the language a rule may write on a Tier-1 form, at `#mz`.

    The alias table already says what language a name is in (`docs/edition.md`,
    "An alias says what language it is a name in"), so for a form the store
    claims this is a lookup, not a reading. **Every claim has to agree and carry
    a language**: `Aiˊwan` claimed by a Yupik people and a Chukchee one under two
    languages is a question, and so is a claim with the column blank, which says
    nobody stated one. Ratified for the same reason `auto_forms` wants it — a rule
    writing into committed TEI on the strength of an entry nobody has accepted
    would be a proposal wearing a rule's rank.
    """
    out: dict[str, str] = {}
    for form, claims in idx.items():
        langs = {c["lang"] or "" for c in claims}
        if len(langs) == 1 and "" not in langs \
                and all(c["status"] == "ratified" for c in claims):
            out[form] = next(iter(langs))
    return out


def auto_forms(idx: dict[str, list[dict]]) -> dict[str, str]:
    """The forms a rule may link without asking → the identity each resolves to.

    Three conditions, all mechanical, all checkable from the store alone:

    - **exactly one entity claims the form.** Two claims make it ambiguous *by
      construction* — "Eskimo" is `people:eskimo`, `people:inupiat` and
      `people:yupik`, and only the sentence around it decides which.
      Neither author can fix that from their own file, which is why the rule
      reads the whole store and not the entry.
    - **that claim is not `auto: no`.** The author's declaration that the form
      means this entity wherever it appears. Bare "Jesup" does not qualify even
      though one entity claims it, because the man it is named after is in the
      book too. `yes` and `once` both qualify: they differ in how many of a
      page's occurrences get the link, which is `rule_links`' business and not
      this function's — the identity a form resolves to is the same either way.
    - **the entity is ratified.** A machine link resting on a proposed entry
      would let the store's unaudited half into committed TEI.

    Everything failing any of the three is still surfaced — as a candidate
    comment in the generated page and a row in `tei context` — because a
    suggestion a reader disposes of is the point of the whole arrangement. What
    is refused is the *silent* link.
    """
    out = {}
    for form, claims in idx.items():
        if len(claims) != 1:
            continue
        c = claims[0]
        if c["auto"] and c["status"] == "ratified":
            out[form] = c["id"]
    return out


#: The two states a card's account can be in: an editor's words, or a draft.
CARD_STATUSES = ("proposed", "ratified")
_CARD_FIELD = re.compile(r"^-\s+([a-z]+):\s*(.*?)\s*$", re.M)


#: A card file's sections: the word's spellings, and the editor's account of it.
CARD_SECTIONS = ("forms", "gloss")


def parse_card(text: str, where: str = "") -> dict:
    """A disambiguation card file → `{id, status, title, members, forms, gloss}`.

    **The card is the word, stated once** (the editor, 2026-12-24). It holds
    the word's spellings (`## forms`, a `| form | lang |` table: a plural, a
    stress set elsewhere, a Russian noun's cases, the word in another notation),
    the entries the word can mean (`- members:`, the usual sense first), and
    `## gloss`, the account. Each member claims each form (`card_claims`), so
    an entry's own file never repeats them, and an entry's page links back to
    the card by reading the card files. A form only one entry ever names stays
    on that entry's alias table (`Lɪˊê-taˊn˙ñɪt` is the Koryak alone)."""
    text = unicodedata.normalize("NFD", text)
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
    unknown = set(fields) - {"status", "members", "title"}
    if unknown:
        raise Malformed(f"{at}{', '.join(sorted(unknown))}: a card holds `status:`, "
                        f"`title:` and `members:` and nothing else")
    if fields.get("status") not in CARD_STATUSES:
        raise Malformed(f"{at}status {fields.get('status')!r} — one of "
                        f"{', '.join(CARD_STATUSES)}")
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
    return {"id": ident, "status": fields["status"], "title": title,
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


def ratify_card_text(text: str) -> str:
    """A card file with its account ratified; unchanged if it was not `proposed`.

    **One status for the card, not one per text**, unlike an entry's: the account
    is a statement about the word, which no text's ratification licenses a rule
    over, so there is nothing a per-text status would gate. Keyed off the head's
    field, as `ratify_text` is, so a line of the account is never the one changed."""
    first = _SECTION.search(text)
    for f in _CARD_FIELD.finditer(text[:first.start()] if first else text):
        if f[1] == "status":
            if f[2] != "proposed":
                return text
            return f"{text[:f.start(2)]}ratified{text[f.end(2):]}"
    return text


def cards(root: Path = Path(".")) -> dict[str, dict]:
    """Every authored card, `{id: card}`, from `edition/entities/disambig/`."""
    d = ent_dir(root) / DISAMBIG
    out: dict[str, dict] = {}
    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        card = parse_card(p.read_text(encoding="utf-8"), where=str(p))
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

    **Keyed on the form's address, so every case of it is one identity.** `Raven`
    and `raven` meet on the case ladder at the `Raven` a sentence opens with, and
    are one collision there (`check`'s census says so); `chapters.slugify`
    lowercases, so both spell the same slug and land on one card.

    **Unless a card file says which word it is** (`parse_card`, carried on each
    claim it lends as `word`): then the card is the word's, `disambig:tannit` for
    `taˊn˙ñɪt`, `taˊn˙ñɪtan` and the Russian cases of `таньги` alike.
    """
    word = next((c["word"] for c in claims if c.get("word")), "")
    return f"{DISAMBIG}:{word or slugify(form)}"


def disambiguations(idx: dict[str, list[dict]]) -> dict[str, dict]:
    """Every contested form as a referent: `{id: {id, forms, ids, ratified}}`.

    **A form two entities claim is ambiguous by construction, and one link is
    still true of it**: "one of these". `auto_forms` refuses a link to any single
    claimant, because only the sentence decides which; a link to the set of them
    asserts nothing the sentence has to decide, so a rule may write it and
    re-derive it like any other `#mz` link, and nobody owes it a correction.

    **Derived on every read.** The members are exactly the entities claiming the
    form, so a card listing them can no more drift from the claims than
    `auto_forms` can; where a card file names a word's forms and members, its
    claims are among them (`card_claims`). Its limit is the same one: a sense the
    store has not minted is a sense the card does not list — bare *Anadyr* was
    claimed by the river alone while the book also uses it for a district, a bay
    and a fortress. That is curation's to fix, one form at a time, against the
    concordance.

    Grouped by casefold, since the case ladder makes every case of a form meet
    (see `disambig_id`). `ratified` is whether every claim is: a link resting
    on a claim nobody audited is the store's unread half reaching a page, which
    `auto_forms` refuses for one claimant and this refuses for several. A card's
    claim stands at the card's status, which is the audit of its member list.
    """
    groups: dict[str, tuple[set[str], dict[str, str], list[dict]]] = {}
    for form, claims in idx.items():
        forms, ids, all_claims = groups.setdefault(form.casefold(), (set(), {}, []))
        forms.add(form)
        all_claims.extend(claims)
        for c in claims:
            ids.setdefault(c["id"], c["status"])
    by_id: dict[str, tuple[set[str], dict[str, str], int, bool]] = {}
    for forms, ids, claims in groups.values():
        if len(ids) < 2:
            continue
        ident = disambig_id(min(forms), claims)
        declared = any(c.get("word") for c in claims)
        # Two contested spellings that differ beyond case but share an address
        # (`Kiˊhi` and `Kihi` would) land on one card. That card is still true of
        # each; `clash` makes it visible, so `check` can say it is a choice. The
        # choice is made in a card file: the forms it lists are one word and
        # share their card by the editor's say, which the slug rule could not.
        f0, i0, n, d0 = by_id.get(ident, (set(), {}, 0, True))
        by_id[ident] = (f0 | forms, i0 | ids, n + 1, d0 and declared)
    return {ident: {"id": ident, "forms": sorted(forms), "ids": sorted(ids),
                    "ratified": all(s == "ratified" for s in ids.values()),
                    "clash": n > 1 and not declared}
            for ident, (forms, ids, n, declared) in sorted(by_id.items())}


def is_russian(claims: list[dict]) -> bool:
    """True when every claim on a form names it Russian: the form declines.

    **Every claim, not any.** A spelling one card calls Russian and another calls
    a native form is two words, and only the Russian one has a case system; the
    form then reaches by the ladder alone, which is the narrower net.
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
    """One pattern over every alias form, the longest that fits winning.

    That is what makes "Jesup North Pacific Expedition" win over the "Jesup" that
    is inside it: Python takes the first branch that matches, not the longest.

    **A prefix tree, not one branch a form.** Flat, every position on a page tried
    each of some thousands of spellings in turn, a third of `tei generate`;
    grouped, a beginning several forms share is tried once.

    The forms handed here are `_matcher`'s **variant** spellings, not the store's
    rows: one path per case the ladder reaches.

    Whitespace in a form matches any run of whitespace, so a title broken across
    two printed lines still matches. The generated page keeps the printed line
    breaks, so without this the longest and most reliable aliases — the multi-word
    ones — would be exactly the ones that failed at a line end.

    **A hyphen may stand between any two characters**, because
    `joined_words` keeps the compositor's line-break hyphen: `Maritime Chuk-`
    / `chee` rejoins as `Maritime Chuk-chee`, and whether that hyphen belongs to
    the word is not decidable from the ALTO, so nothing removes it. Without the
    tolerance the store cannot see 39 occurrences across the corpus at 13
    entities — a form that is present and invisible, which is the silent miss this
    project is organised against. What it buys is a *question*: `match` marks such
    a hit `hyphenated` — unless the position accounts for it, which
    `_explained_by_break` is the single definition of.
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

    **`variants` is the case ladder, applied to the store instead of to a
    handle.** A row spelled `sables` is reached by `Sables` at the head of a
    sentence and by `SABLES` in a heading, because case is position and not
    spelling (`lookup.spellings`), and a store that had to carry a row per
    position would be recording the compositor's line breaks as vocabulary. The
    ladder is `lookup.case_variants`, one definition for both consumers.

    **The store's own spelling does not evict the rows raised into it**, it only
    goes first. A row spelled `Raven` and another entity's `raven` both reach the
    `Raven` that opens a sentence, and there is nothing at that position to choose
    between them: sentence-initial case is the compositor's and carries no
    information about which word was meant, so preferring the exact row would be
    adjudicating precisely where the evidence runs out. Both claims ride, `match`
    reports two claimants — this store's word for ambiguous — and the hit arrives
    as a candidate a reader disposes of. Mid-sentence the question never arises,
    because only one of the two spellings is there.

    Ordering the exact form first is for the *other* collision: one entity
    reaching a spelling through two of its own rows. That is one claimant, and the
    row spelled at the page's case is the one whose `auto` and `scope` hold.

    **A memo on a pure function of its own argument, not a cache over a store.**
    The key *is* the whole input — the sorted form tuple — so this cannot answer
    from a stale store the way a `root`-keyed cache could; `harness/README.md`'s
    rule that a cache is a property of a server is about store reads and does not
    reach here. `alias_index` builds a fresh dict per call, so a caller that
    re-reads the store gets a new tuple and a new entry.

    Measured on the live store, 654 forms: **34ms cold, 2.0ms warm**, and the
    warm cost is *entirely* rebuilding the alternation string — `re.compile` then
    hits its own internal cache, which is why this looked cheap when timed in a
    loop and was not. `relink` calls `match` once per frame and once per segment,
    hundreds of times a page, so that 2.0ms was ~0.6s per page of rebuilding a
    string in order to look it up. Keying costs 0.1ms.

    `maxsize=4` rather than 1 because a process legitimately holds more than one
    index at a time — the full one and a leave-one-out — and a single slot would
    thrash between them, which is the shape that turns a memo into a slowdown.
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
    # it by declension.** «Таньги» heading a sentence is reached by the row
    # «таньги» raised and by «таньга» declined; both are one card's, so it is one
    # claimant either way, but `form` is what `once` counts a page's spellings
    # by, and reporting «таньга» there made the capital and the lower-case
    # occurrence two spellings, linked twice, where `tei validate` (which folds
    # case) sees one.
    for v, fs in variants.items():
        if len(fs) > 1 and fs[0] != v:
            fs.sort(key=lambda g: g.casefold() != v.casefold())
    dehyphenated: dict[str, list[str]] = {}
    for v, fs in variants.items():
        dehyphenated.setdefault(v.replace("-", ""), fs)
    return _pattern(tuple(variants)), variants, dehyphenated


def _explained_by_break(text: str, start: int, raw: str, form: str) -> bool:
    """True when every hyphen the page has and the store's form lacks ends a line.

    The compositor's line-break hyphen and the word's own are the same character,
    and for a long time that was taken to settle the matter. It does not, because
    they are not in the same *place*: `joined_words` rejoins the two halves
    and the hyphen it kept is, by construction, the last thing before the measure
    ran out. A hyphen anywhere else in the line is the word's own. The position is
    the witness, and the ALTO had it all along.

    The case this still refuses is the one that is genuinely undecidable — a word
    that carries its own hyphen *and* broke there, `Sredne-` / `Kolymsk`. It never
    reaches here: the join puts the word back together as the store spells it, so
    `match` finds the exact form and never consults `dehyphenated` at all.

    **The evidence is the caller's to preserve.** This reads `text` as the
    generator joins a block — printed line breaks intact. A caller that has
    flattened them hands over no witness and gets `False`, which is the
    conservative answer and the one every hit got before this test existed.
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

    Built from the entry and nothing else, so the link can only grow over what the
    entry already says the man is called: `W. H. Dall` against William Healey
    Dall, `L. Schrenck` against Leopold von Schrenck. A printed initial the entry
    does not have (`D. J. Melikoff` against D. I. Melikoff) stops the widening
    there — the entry is what to correct, and a rule matching it anyway would be
    deciding the two are one man."""
    given = [t for t in full.split()[:-1] if t not in known_titles]
    parts = []
    for g in given:
        bare = g.rstrip(".")
        alts = {re.escape(bare + "."), re.escape(bare)} if len(bare) == 1 else \
            {re.escape(bare), re.escape(bare[0] + ".")}
        # **I and J are one initial.** A Russian И romanizes as either, and the
        # book prints both for one man: `D. I.` and `D. J. Melikoff` on one topic,
        # `Mr. I. Kelly` and `Mr. J. Kelly` in one passage. Initials only — a
        # given name spelled out is matched as the entry spells it.
        if bare[0] in "IJ":
            alts |= {"I\\.", "J\\."}
        parts.append(f"(?:(?:{'|'.join(sorted(alts))})[ \\t]+)?")
    title = ("(?:(?:" + "|".join(re.escape(t).replace(r"\ ", r"[ \t]+")
                                 for t in known_titles) + r")[ \t]+)?"
             if known_titles else "")
    if not parts and not title:
        return ""
    return r"(?<![\w.’'])" + title + "".join(parts) + r"\Z"


def _widen(text: str, start: int, floor: int, leads: list[str]) -> int:
    """Where a surname's link starts once the names before it are taken in.

    The same line only, and never back over `floor` — the end of the hit before —
    so a widened link never meets another. The longest lead any claimant allows
    wins: on a contested surname the card's link takes in a given name any member
    bears."""
    line = text.rfind("\n", 0, start) + 1
    lo = max(line, floor)
    best = start
    for lead in leads:
        m = re.search(lead, text[lo:start])
        if m and m.start() < m.end():
            best = min(best, lo + m.start())
    return best


def match(text: str, idx: dict[str, list[dict]]) -> list[dict]:
    """Every alias hit in `text`, non-overlapping, longest-first.

    Returns `{start, end, text, form, ids, auto, hyphenated, status}` per hit,
    where `form` is the alias as the store spells it and `text` is what the page
    spells — the two differ wherever a line break fell inside the match. `ids` is
    every entity claiming the form, so a caller can tell an unambiguous hit from a
    contested one without going back to the index.

    **`hyphenated` says the page spells the form with a hyphen the store does
    not have and nothing accounts for** — the extra hyphen sits mid-line, where
    the compositor's measure does not explain it. Such a hit is never `auto`:
    deciding that a hyphen is the printer's and not the word's is a reading, and
    `Rein-deer` being obvious does not make it mechanical. It arrives as a
    candidate and the reader settles it.

    **`broken` is the same spelling difference with the position accounting for
    it**, and it is not a question. It was one for as long as this pass held that
    "nothing can tell that hyphen from the word's own" — measured over the 325
    generated pages, that put 54 candidates in front of readers (`Rus-sians`,
    `Kam-chatka`, `Penin-sula`, `Es-kimo`) and **not one of them sat anywhere but
    a line end**. The claim was not that the evidence was weak; it was that there
    was none, and there was. `_explained_by_break` holds the rule, once, because
    six call sites read this field and agreeing with each other is not the same
    as being right.

    **Not case-insensitive: cased, up the ladder.** A row is reached by its own
    case and by every case above it and by no case below — `lookup.case_variants`
    holds the rule and `_matcher` applies it. A blanket fold would let a short
    alias fire on an ordinary word; refusing case altogether, which this pass did
    for a long time, made every sentence-initial occurrence *present and
    invisible*, and the store paid for it in rows like `Brown bears` that record
    where a sentence happened to start rather than anything about the entity.
    """
    text = unicodedata.normalize("NFD", text)
    # All three tables are pure functions of the form set and were rebuilt on
    # every call; `_matcher` memoises them on it. `dehyphenated` is only consulted
    # when the spelling reaches no variant, so an alias that legitimately carries
    # a hyphen (`Sredne-Kolymsk`) still resolves as itself, not through this.
    pat, variants, dehyphenated = _matcher(
        tuple(sorted(idx)), tuple(sorted(f for f, cs in idx.items() if is_russian(cs))))
    if pat is None:
        return []
    out = []
    for m in pat.finditer(text):
        got = " ".join(m.group(0).split())
        forms, hyphenated, broken = variants.get(got), False, False
        if forms is None:
            forms = dehyphenated.get(got.replace("-", ""), [])
            # Case never changes a form's length, so any variant positions the
            # hyphens the same way and the first is as good a witness as any.
            broken = _explained_by_break(text, m.start(), m.group(0),
                                         forms[0] if forms else "")
            hyphenated = not broken
        # One entity may reach a spelling by more than one row — its own case, and
        # a lower row of its own raised into it. That is one claimant and not two,
        # and the row the store spells at this very case is the one whose licence
        # holds. Two *entities* here is the real thing and stays two.
        claims, claimed = [], set()
        for f in forms:
            for c in idx.get(f, []):
                if c["id"] not in claimed:
                    claimed.add(c["id"])
                    claims.append(c)
        if not claims:
            continue
        form = forms[0]
        contested = len(claims) > 1
        start = m.start()
        # **A surname's link takes in the names printed before it** (`name_lead`),
        # so `W. H. Dall` and `Mr. Alexander Axelrod` link whole. `core` keeps the
        # alias's own extent, which is what an occurrence ruling is keyed by.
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
            "status": claims[0]["status"] if not contested else "",
            # The disambiguation a rule may link a contested hit to — on the
            # same two conditions as any rule link: the spelling is the store's
            # (no unexplained hyphen), and every claim behind it is audited.
            "disambig": (disambig_id(form, claims) if contested and not hyphenated
                         and all(c["status"] == "ratified" for c in claims)
                         else ""),
        })
    return out


def link_owner(hit: dict, autos: dict[str, str]) -> str | None:
    """The identity a rule may link this hit to, before `once` is counted.

    The alias table's single licensed claimant, else the disambiguation of a
    contested form, else nothing. **Two answers and no third**: a printed
    citation (`citations.py`) can also resolve a contested surname, and the
    callers that apply it ask it *first*, since `Wrangell, p. 338` names the
    book and a card offering the man as well would be the weaker statement.
    """
    if hit["hyphenated"]:
        return None
    # A contested hit is never the single claimant's, even where that claimant
    # holds a licence of its own: `Raven` opening a sentence reaches `raven` and
    # `Raven` both, and `autos["Raven"]` alone would pick one of them silently.
    if len(hit["ids"]) > 1:
        return hit["disambig"] or None
    return autos.get(hit["form"])


def rule_links(hits: list[dict], autos: dict[str, str],
               seen: set[str] | None = None) -> list[dict]:
    """The hits a rule may actually link, `scope: first` reduced to the first one.

    **One predicate, four callers, and that is the whole reason it exists.**
    `generate` places these links, `validate` re-derives the ones a page has,
    `relink` writes the ones an entry ratified after generation adds, and
    `relink.missing` reports them. Three of the four had no notion of position
    before `once`; each computing "is this the first occurrence" for itself
    would let them disagree, and a disagreement between the placer and the
    re-deriver surfaces as a stale-stamp error on a page nobody edited.

    `hits` must be in document order — `match` returns them that way — and
    `seen` is the forms already linked earlier *on this page*. `generate` marks
    up one block at a time and passes a set it owns for the length of the page;
    a caller holding the whole body at once can leave it out.

    **`seen` is keyed on the store's form, not the page's spelling**, so
    `Chukchee` and a line-broken `Chuk-chee` are one form for the count — and
    since the break no longer withholds the link, a `scope: first` form printed
    first as `Chuk-chee` spends its one link there, which is where the reader
    meets the name. A hit whose hyphen the position does *not* explain is never
    `auto`, so it neither takes the link nor consumes it.

    **A disambiguation link is always `once`, and counted per spelling** (the
    editor, 2026-12-24): `Eskimo` stands on a page dozens of times and a card on
    each would bury the prose, but each of a word's forms is a name a reader
    meets in its own right — 1-031's `taˊn˙ñɪtan (pl. taˊn˙ñɪt)` links both.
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


#: How much prose to keep either side of a mention. The same window `/search`
#: shows for a query hit, because a reader sizing up "does this entry earn its
#: keep" is doing the same thing they do with a search result — reading enough
#: to tell whether the sentence is about the entity or merely contains its name.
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

    **Offsets into one are offsets into the other**, which is the point. A hit is
    sought in the first, where a link already written cannot be counted again, and
    its window of prose is cut from the second. Cutting it from the first read "The
    name of the is derived from", with the native form the sentence is about gone.
    """
    sought, shown = [], []
    for text, linked in _pieces(el):
        text = unicodedata.normalize("NFD", text)
        shown.append(text)
        sought.append(re.sub(r"\S", _LINKED, text) if linked else text)
    return "".join(sought), "".join(shown)


def _by_line(text: str) -> str:
    """Runs of space collapsed within each line, the line breaks kept."""
    return "\n".join(" ".join(ln.split()) for ln in text.splitlines())


def occurrences(ids, refs, store: dict, root: Path = Path("."),
                tick: Callable | None = None) -> dict:
    """Where these entities appear across `refs`: `{id: {linked, unlinked}}`.

    **The corpus is the caller's and not this function's opinion.** `entity
    occurrences` passes `tei_html.readable`, every page in `tei/`; the reading
    view passes the page list it is actually serving. Neither inherits the
    other's scope, and a mentions list that named pages the view would 404 was
    the trap this shape exists to avoid.

    A row's `rank` comes from `tei_html.page_source`, which hands it back with
    the path rather than leaving it to be read off the directory — the property
    the symlink farm destroyed. `tei/` is not a second witness against the
    page: it is `generate.page_blocks`' output written down, so a mention and
    the page's own `<rs>` are one derivation, and reading it costs a second
    where re-sweeping the ALTO costs twenty.

    **Linked and unlinked are counted apart**, and the unlinked pass runs over
    the body with the already-referring subtrees elided. Matching the whole body
    counted every link twice and inverted what the column is for: an unlinked
    hit means work outstanding, and a page where every instance was linked
    reported the same number as a page where none was.
    """
    from lxml import etree

    from .ids import TEI_NS
    from .tei_html import page_source

    ids = list(ids)
    idx = alias_index(store)
    # Only the named entities' forms, so a sweep over one entity does not pay
    # for the whole store's alias alternation.
    wanted = {f: c for f, c in idx.items() if any(x["id"] in set(ids) for x in c)}
    out: dict[str, dict] = {i: {"linked": [], "unlinked": []} for i in ids}

    for ref in ptrack(refs, tick):
        path, rank = page_source(ref, root)
        if path is None:
            continue
        try:
            doc = etree.parse(str(path)).getroot()
        except (OSError, etree.XMLSyntaxError):
            continue
        for el in doc.iter():
            r = el.get("ref")
            if r in out:
                out[r]["linked"].append({
                    "id": r, "ref": ref, "rank": rank,
                    "element": etree.QName(el).localname,
                    "resp": el.get("resp") or "",
                    "text": " ".join("".join(el.itertext()).split())})
        body = doc.find(f".//{{{TEI_NS}}}body")
        if body is None:
            continue
        # **The line breaks are evidence and survive to `match`**, which reads
        # them to tell a compositor's break hyphen from the word's own. Flattening
        # the page first is what made this caller answer `hyphenated` where the
        # generator answered `broken` on the same words — the two rules agreeing
        # on a page nobody could see was wrong. Only runs *within* a line collapse
        # here; the windows are flattened at the row, for display.
        sought, shown = map(_by_line, _unlinked_text(body))
        for h in match(sought, wanted):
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


def check(root: Path = Path("."), tick: Callable | None = None) -> dict:
    """The store gate. Errors are defects; rows are what a reader should see.

    What it cannot check is whether an entry is *true* — that is what `status`
    and a human are for. What it does check is that every identity resolves,
    every class is known, the file agrees with its directory, and no form is
    auto-linked by two entities at once.
    """
    errors: list[str] = []
    store: dict[str, dict] = {}
    d = ent_dir(root)
    if d.is_dir():
        for p in ptrack(sorted(d.glob("*/*.md")), tick):
            if p.parent.name == DISAMBIG:
                continue        # checked below, against the cards the claims derive
            try:
                rec = for_text(parse(p.read_text(encoding="utf-8"), where=str(p)),
                               root)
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
            store[rec["id"]] = rec
        # Stray files outside a class directory are silently invisible to
        # `glob("*/*.md")`, so name them rather than let one sit unread.
        for p in sorted(d.glob("*.md")):
            errors.append(f"{p}: sits outside a class directory. An entity lives "
                          f"at edition/entities/<class>/<slug>.md")

    # The shape store, read once. `area:` resolving is the same kind of claim
    # as `within:` resolving — a named thing either exists or it does not — and
    # `edition/geo/` is tracked, so it is always there to check against. Anything
    # *geometric* is `harness geo verify`'s and reports rather than gates.
    shapes = geo_index(root).get("shapes", {})
    for rec in store.values():
        w = rec["within"]
        if w and w not in store:
            errors.append(f"{rec['path']}: `within: {w}` resolves to nothing")
        p = rec["part_of"]
        if p and p not in store:
            errors.append(f"{rec['path']}: `part-of: {p}` resolves to nothing")
        # **A thing is not part of itself**, and this is the one-step case of the
        # cycle check below — worth its own message because it is the mistake a
        # copied file makes, and "cycle: people:x → people:x" reads as a puzzle.
        if p and p == rec["id"]:
            errors.append(f"{rec['path']}: `part-of: {p}` names its own entry")
        # Across classes it is almost always a `within:` in the wrong field: a
        # people is not part of a river. Not refused outright — a `source:` being
        # part of a larger work is legitimate and crosses nothing — but a
        # geographical parent is the specific confusion this split exists to end,
        # so it is named.
        if p and p in store and store[p]["class"] in GEO_CLASSES \
                and rec["class"] not in GEO_CLASSES:
            errors.append(
                f"{rec['path']}: `part-of: {p}` points at a place. `part-of:` is "
                f"what a thing belongs to; where it *is* goes in `within:`")
        # **`within:` is geography's and nothing else's.** It answers "what
        # terrestrial thing contains this one", which `geo.NESTING` can check
        # and the atlas walks; on anything else it was the encyclopedia's
        # hierarchy wearing the atlas's field, and the store's three instances
        # were exactly that — two peoples filed inside a village to borrow its
        # extent, and a tale filed inside the collection that prints it. The
        # first is a `geo:` member now and the second is what `part-of:` is for.
        #
        # It also cost the thing it was borrowed for: a people hanging from a
        # village hung there in the atlas tree too, so its extent never rolled
        # up to its ethnicity and the Yupik map excluded two Yupik peoples.
        if w and w in store and (rec["class"] not in GEO_CLASSES
                                 or store[w]["class"] not in GEO_CLASSES):
            errors.append(
                f"{rec['path']}: `within: {w}` — `within:` is containment among "
                f"the four geographical classes ({', '.join(GEO_CLASSES)}), and "
                f"one end of this is not one. What a thing belongs to is "
                f"`part-of:`; whose extent it takes is a `geo:` member")
        # Per member, so the message names the one that failed: "langarea:a,
        # marine:b resolves to nothing" sends a reader to check the one that
        # was fine. Written for a composite `area:` and now simply the ordinary
        # case, since a record may name as many members as it likes.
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
        # `[[class:slug]]` in a gloss or an alias note is a reference, and a
        # reference to nothing is the failure this whole store exists to stop —
        # it renders as a link and goes nowhere. Checked here rather than at
        # render time because a reader should never be the one to find it.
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
                if not langs.is_tier1(code):
                    errors.append(
                        f"{rec['path']}: `[{form}](#lang-{code})` — `{code}` is "
                        f"not a Tier-1 language, and the lexicon holds no other")
        # A bare ref means nothing once a workspace has two texts. Only a store the
        # workspace holds has that problem; a text's own may say what it likes.
        if ent_dir(root) != Path(root) / ENTDIR:
            for prose in (rec["gloss"], *(t["note"] for t in rec["aliases"])):
                errors += [f"{rec['path']}: {e}" for e in citation_errors(prose, root)]
    stems = workspace_stems(root)
    errors += [f"{r['path']}: `## aliases: {s}` names a text no project here declares"
               for r in store.values() for s in r["alias_texts"] if s not in stems]
    errors += [f"two texts here declare the stem `{s}`, so `{s}-PP-NNN` names no one page"
               for s in sorted({s for s in stems if stems.count(s) > 1})]
    # Acyclic, so a containment chain terminates. A cycle would hang the
    # geography sprint's tree walk rather than fail it, which is the worse
    # outcome of the two. **Three edge kinds, walked separately** — `extent_of`
    # follows all of them, so a cycle in any hangs the same walk, and keeping
    # them apart is what lets the message name the field a reader has to go and
    # edit.
    #
    # A depth-first walk with a path stack rather than the linear chase this
    # was, because `geo:` is a *many*-valued edge: a record naming three
    # entities has three chains out of it and a `cur = store[cur][field]` can
    # only follow one.
    #
    # **The cycle that crosses two fields is deliberately not gated.** `A geo:
    # B` with `B within: A` is invisible to all three passes and stays that way:
    # `extent_of`'s path guard makes it terminate rather than hang, and an error
    # reading "cycle across two fields" names no single line for anybody to go
    # and fix. A message a reader cannot act on is worse than a shape that
    # resolves to a smaller box.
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

    # **A card file is the word, stated once** (`parse_card`): its forms are
    # lent to its members as `load` lends them, and a form is written in one
    # place. So a card form on an entry's own alias table is the same claim
    # twice, a form on two cards is two words with one spelling, and a casefold
    # variant on a non-member's table is a sense the card leaves out.
    try:
        authored = cards(root)
    except Malformed as e:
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
    card_claims(store, authored)

    idx = alias_index(store)
    # **Censused over the case ladder, because that is what `match` will do.**
    # `raven` and `Raven` on two entities are not two forms that happen to look
    # alike: they meet at the `Raven` a sentence opens with, where the capital is
    # the compositor's and settles nothing. A census keyed on the store's own
    # spellings reports such a store coherent right up to the page it is not, and
    # the error below — two entities cannot both own a form unconditionally — is
    # exactly as true one rung up. `rows` names the spellings that met, so a
    # collision at a variant nobody typed can still be traced to the two files.
    #
    # **Once, at the lowest rung where the claimants meet.** One collision is one
    # row however many cases it can be spelled in: `Murdoch` and `MURDOCH` are the
    # same two entities disagreeing about the same word, and `Eagle` and `EAGLE`
    # likewise. Grouping on (the rows that met, the entities that claim them) and
    # keeping the lowest variant of each group says it once — 34 existing
    # collisions re-listed as their own uppercase would bury the few new ones.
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
                           "rows": " ".join(rows) if rows != [form] else ""})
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

    # Two contested spellings sharing one card's address is a card that lists
    # both sets of claimants under one heading: true of each, and still worth a
    # human's yes, since it was the slug rule's doing and nobody's choice.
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

    # **A worklist, never a gate.** An alias whose language nobody has stated is
    # not a defect — most of the store's forms are the book's own English and
    # saying so adds nothing — but "every foreign name is in the table, tagged"
    # is the standing editorial job, and a number nobody prints is a job nobody
    # does. Counted here, reported by `entity check`, gating nothing: measurement
    # never gates, and a gate here would be answered by deleting the alias.
    untagged = sum(1 for r in store.values() for t in r["aliases"] if not t["lang"])
    mentions = apparatus_mentions(store)

    # The picture ledger, against the store it serves. Its errors are this
    # store's: an `image:` line is a field of an entry, and a ledger row nothing
    # can attribute is a defect on a card.
    ledger = pictures.load(root)
    pic_errors, pic_rows = pictures.audit(store, ledger)
    # A `file:` picture is the repository's, under the workspace beside the store.
    pic_errors += [f"{r['path']}: `image: {r['image']}` — no such file"
                   for r in store.values() if pictures.is_file(r["image"])
                   and not shared(root, r["image"][len(pictures.FILE_PREFIX):]).is_file()]
    errors += pic_errors

    auto = auto_forms(idx)
    return {
        "entities": len(store),
        "proposed": sum(1 for r in store.values() if r["status"] == "proposed"),
        "aliases": len(idx),
        "auto_aliases": len(auto),
        "aliases_untagged": untagged,
        "apparatus_mentions": mentions,
        "pictures": sum(1 for r in store.values()
                        if pictures.resolve(r, ledger)),
        "collisions": collisions,
        "picture_rows": pic_rows,
        "errors": errors,
        "ok": not errors,
    }
