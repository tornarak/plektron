# The encyclopedia, the lexicon, and the reading view over them

Things that arrived together because none is much use alone: a store of entities
the corpus can point at, a card for every native word, and a browser that shows a page of
the edition with both beside it. This document owns the store's format, the rule that
decides when a machine may link a form, and the design of the view.

An entity entry is mostly authored, because who Nordenskiöld was is not derivable from
the page; a word's card is derived, its sound by rule and its pages from the text, its
meaning from the dictionary's row.

## `edition/` is a layer, not a rank

The store holds what is served to a reader, and that is the whole of its
membership test. It is **not** the set of files carrying `#ed`.

The two look identical until they diverge, and they diverge in one direction
only: an editor's ruling that never reaches a reader. `rulings/as_printed`
rules a keying ambiguity real and accounts for a coinage no dictionary carries: a human's
own act, `#ed`, and nothing a reader is shown. It does not sit here.

So the rank stays in `@resp`, where a rank belongs and where `validate`
re-derives it, and the folder is named for what the folder is for. Everything
under it is authored — `gt/`'s files reproduce the artifact and these do not,
which is the older `ed/` argument (`docs/apparatus.md`) and is unchanged by the
rename. What the rename fixes is a folder that answered a question about
provenance when the question a reader of the repo root actually asks is *where
does the edition live*.

The corollary is the useful one: **a file belongs here if removing it would
change what a reader sees.** An amended ToC entry does; a suppressed detector
finding does not.

## An identity is `class:slug`

Always, and the class is half the name: `person:jochelson` is the man,
`source:jochelson-yukaghir` the book he wrote, and the book cites him by surname alone. It is
what every `@ref` holds; `@key` and `@nymRef` are errors, so identity has one spelling, and
`tei validate` refuses a pointer to no entry.

**The slug is an opaque label, never a spelling**, and nothing may read it back as a form:
`being:kaleli-tairgin` drops the `ɪ` and `ˊ` of Kalêˊlɪ-taˊɪrg̣ɪn on purpose.

The class lives twice, as the directory on disk (`edition/entities/person/jochelson.md`) and
as the first half of the file's heading, and `entity check` compares them: **a file's role
must not live only in its directory name**. In TEI it is a private-URI prefix, one
`<prefixDef>` per class in the corpus header, which `harness tei header` holds to
`entities.ENTITY_CLASSES`.

**An identity is not an address.** The view serves `person:jochelson` at
`/edition/entity/person/jochelson`, and `/edition/entity/person` is that class's page (`/edition`
stands in this document for a book's own address, `/jesup/bogoras-chukchee`: `harness/web/shelf.py`): a colon
is unusable in a file name on NTFS and in an EPUB, and a relative `href="person:x"` is read as
a URI scheme. Every address is lowercase `[a-z0-9._/-]` and is written by
`harness/addresses.py` alone; templates call it, and scripts read it off the page or out of
`atlas.json`. `data-ref` still carries the identity, whose class colours the link.

### Renaming one

`entity rename OLD NEW --canonical NAME`, or the address in the form on an entry's card,
moves the file and re-points all that names it: the other entries, the word cards, the notes
and rulings of every book.

- **It builds the pages naming the old identity again, and edits none.**
- **`--canonical` files the old name as a spelling**, so that the book's own spelling stays in
  the proper-noun dictionary (below).
- **The class may change.** The generator writes a page's `<name @type>` from the entry, so
  the pages follow. What the entry was inside is kept as `within:` or `part-of:`, whichever
  its new class has.

**A title is the modern name first and the book's second**, where a second witness gives the
modern one: a linked article, a shape in `edition/geo/`, or the editor. `person:bogoras` keeps
the name on the book's own title page. **Lists of entries go by the title**
(`entities.title_order`), and people by surname.

### The classes

Each class corresponds to a `<name @type>`, or to none (`entities.ENTITY_CLASSES`):

    person → anthroponym    people → ethnonym     place → toponym
    land   → toponym        water  → hydronym     river → hydronym
    animal → zoonym         being  → mythonym     event → event
    sky, taxon, institution, source → (none)

`place:` is a terrestrial **point**, `land:` a **region**, `river:` a watercourse and its
**basin**, `water:` a body of standing or open **water**. They stand one to one against the
kinds of shape they are drawn from, so the atlas and the prose colour them alike, and `geo
verify` can say what is impossible: a point contains nothing, and open water holds no
settlement and no basin (`geo.NESTING`; an island in a strait is allowed).

**Which class a thing earns, its spellings' modes and its description are
`.claude/agents/entry-agent.md`'s**, whoever writes the entry. A language has no class: every
language Bogoras names is its people's, and its name is theirs.

**What a link asserts is its element** (`entities.link_tags`). `<rs>` says only that this
string refers to that entry; `<name>` says a proper noun stands here. A rule writes a `<name>`
for the four geographic classes alone, whose spellings are named things by construction;
everywhere else its link is an `<rs>`, since *the Reindeer people* or *seaweed* is a common
noun. A human may mark a `<name>` anywhere, and a link around a `<name>` the page already has
is an `<rs>`. The classes with no name-type always link through `<rs>`: `taxon:` because an
animal's kind is not an animal's name, `sky:` because only the sentence says whether *Orion*
is the stars or the person of a tale.

## The file

    # event:jesup-expedition — Jesup North Pacific Expedition

    - by: ed
    - review: ed
    - link: wikidata:Q1683389
    - geo: 66.05 -169.6
    - authority: jochelson1900

    ## aliases

    | form | lang | auto | note |
    |---|---|---|---|
    | Jesup North Pacific Expedition | en | yes | the full printed title |
    | Jesup | | no | also Morris K. Jesup the man |
    | the Expedition | en | once | set on nearly every page of part 1 |

    ## gloss

    Free markdown, authored English, CC BY.

It is read NFD: a spelling held precomposed would silently match no page. There is no field
for the page an entry came from: the card derives every page it is on, and `entity occurrences
--all` shows an entry nothing prints as a row of 0 and 0.

- **`by:` and `review:`** say who wrote it and who has read it ("Who writes what").
- **`within:` is where a thing is**, for the four geographic classes; **`part-of:` is what a
  thing belongs to**, for the rest. Each must resolve and its chain must have no loop. The
  Naukans are `part-of: people:yupik` and take their place from their village, which the
  Yupik language area would have drawn a hundred times too large. `entities.tree_parent` is
  the parent a tree shows: `within:`, else, for a `people:`, `part-of:`.
- **`geo:` is where it is on the map**, repeatable, the union of its members: a point `LAT
  LON`, a shape in `edition/geo/`, or another entry whose extent it takes ("The atlas"). A
  point on the card opens on OpenStreetMap and Google Maps (`edition_ui.MAP_SERVICES`), so
  that it can be checked.
- **`frame:` is where the map looks**, four degrees, west south east north; east may exceed
  180. It overrides the frame that would have been derived and nothing else: every member is
  drawn, and a parent still sizes itself on the real geometry (`extent_of`). An entry with
  only a frame counts as located, since the atlas can draw it.
- **`authority:`** is the entry in `edition/authorities.json` this is the work of.
- **`link:`** holds an identifier, never a URL (`wikipedia:Chukchi_people`), repeatable;
  `edition_ui.LINK_KINDS` has the addresses. `text:NAME` names a sibling text of the workspace
  as this source's edition, and `text:NAME/TOC-ID` a tale in it (`docs/multitext.md`,
  "Citations between texts").
- **`image:`** is an editor's choice of picture, named as every picture is ("Pictures"), or
  `none`. Without it an entry takes its Wikidata item's. Only the classes in
  `pictures.IMAGE_CLASSES` have one.

**A citation names its book.** The entries live in the workspace, so a page cited in a
description or a note is `chukchi-1-044`, the text's stem and then the ref; `entity check`
refuses a bare one and a stem no text declares. A reader sees `p. 24`,
linked, or *The Chukchee*, p. 24 in another book (below, "What a leaf is called").

### An alias says what language it is a name in

The column is `lang`, from `harness/langs.py`: shortest BCP-47, the string a page writes in
`xml:lang`. **Blank means unstated**, and is not an error (`entity check` counts
`aliases_untagged`); a code outside the vocabulary is. The column records the fact and nothing
infers from it, but for one thing: a row in `ru` declines ("A Russian row", below).

### An entry lists a name once

**By its main spelling, the singular where the book prints one** (the editor, 2026-12-28).
Which other spellings, plurals and cases are that word's is the dictionary's to say
(`rulings/dictionary`, `word`), and each of them links as the listed one does, at the same
`auto`. `harness/entity_variants.py` brings them in as the store is read, so the pages, the
check, the site and the EPUB have them from one place, and no entry's file names them. A card
file's forms work the same way.

- **A name with one spelling stays on its entry**, and needs no dictionary row.
- **Two names of one thing are listed both**: a village's Chukchee and its Eskimo name,
  `Kuˊurkɪl` and `Valvɪyaˊk`. So is an older form the book gives a meaning of its own.
- **A word of another book reaches the entry of the word it is** (`same_as`), except where
  that is a person: a name is one word whoever bears it, so each book's person is listed.
  Two men with like names keep their spellings on their entries for the same reason.
- A spelling with a sense of its own and no tag is not only its word, and is not brought in.
- The link is `#mz` where the entry, the name and the dictionary's row are all approved,
  `#llm` where one is not. An unapproved spelling of a card's word still links to the card.
- English and Russian spellings stay on the entry; a Russian one reaches its cases by rule.

`entity check` refuses a file listing a spelling the dictionary files under a name the same
file lists, and `entity alias` refuses to write one.

### What a description may be written in

`*em*`, `**strong**`, `` `code` ``, `- ` lists, `> ` quotations, `###` headings, `[text](url)`, and
`[[class:slug]]` for
another entry, which `entity check` refuses where it resolves to nothing. No markdown library: **escape first, then a closed set of rules**, so no value in the
store can reach the page as markup. Only `http`, `https` and `#lang-…` (a word's card) become links;
anything else shows
as it was typed. A block is a list where its first line is a bullet, and a continuation line
joins the item above it. An alias note and a caption take the inline rules and no block ones.

## When a rule may link a form, and when it must ask

`entities.auto_forms` decides, from the store alone. **What the editor approved stands before
what nobody has**: where both claim a form, the approved claim alone is asked
(`entities.standing`), and `entity check` lists the other as giving way.

1. **Exactly one entity claims the form.** Two claims make it ambiguous by construction,
   whatever either file says, which is why the rule reads the whole store and not the entry.
2. **That claim is not `auto: no`**, its author's word that the form means other things too.

The link is `#mz` where the entity and the spelling are approved, `#llm` where either is not.
A row of `rulings/entity_link` on the line is of that one place, and outranks either. That is how
a broad word (*bear*, *mushroom*) reaches the narrower entry its line means. A spelling that links
`once` moves on to its next line when the first is ruled away, so all of them on the page are ruled.

What fails the second is a question: an `<!-- entity candidate -->` comment in the page, a row
in `reading context`, and `ruling open --kind which_entry`. A `rulings/entity_link` row
answers it, naming the entry or `none`, and links at the row's rank. What fails the first
links to a card, below.

**`auto` has four values.** `yes` links every occurrence, `no` none, asking on each, and
`once` the first on a page, the rest left bare: for a name that is never in doubt and stands on
every page. Two entities both claiming a form at `yes` or `once` is `entity check`'s error.
`unprinted` is a name no book here prints, such as an island's Russian one: the card and the
EPUB say so beside it, no page is searched for it, and `entity check` fails once a book prints it.
A name and nothing more belongs here and not in the description.

**No rule links a name in a heading**, and a heading does not spend a `once` name's link: the
first mention in the text has it. A ruling on the line (`entity_link`) still links there.

**A name a page turn cuts** (`white / fox`) is matched over the turn where the paragraph runs on,
and both halves link where the whole name does (`generate.turned_name`). A ruling on a half's
own line outranks it.

### A contested form links to its disambiguation

One statement is true of a form several approved entries claim, whichever the sentence means:
*one of these*. `entities.disambiguations` makes that a referent, `disambig:eskimo`, a card of
every entry claiming the form, and the rule links it **once a page per spelling**, at `#mz`.
Two unapproved claims make no card and stay a question; an unapproved spelling of a word that
has one links to it at `#llm`. The card is derived from the claims.
**A sense the store has no entry for is one the card leaves out**, so a contested form is
curated against every line it stands on.

**Each entry it can mean lists the card's pages too**, below its own mentions and never counted
with them, as pages where the name may mean it or another (`web.edition._perhaps`).

**A word whose meanings want explaining has a card file**, `edition/entities/disambig/SLUG.md`
(`parse_card`): `- by:`, `- review:`, `- title:` (one of its forms), `- members:` (the entries
it can mean, the usual sense first), `## forms`, a `| form | lang |` table, and `## gloss`, the
account. Its forms are one word, so a plural, a stress set elsewhere and one word in two
notations share it. `entities.card_claims` lends each form to each member as the store is
read, so no entry's file names any of it.

**Written once means refused twice.** `entity check` refuses a card's form on an entry's own
table, a form on two cards, a member that is no entry, and a case variant of a card's form on
an entry the card does not list. A spelling only one entry has stays that entry's. A card's
claims stand at the card's own approval, and one nobody has approved shows its pill.

The encyclopedia lists the cards after the classes, each with whether it has an account.

### How a form is matched

`entities.match` is the one matcher: `tei generate` links with it, `reading context` reports
with it, and `tei validate` re-derives `#mz` against it. It is whole-word, NFD, longest-first,
and takes a printed line break for a space.

- **Cased, up the ladder and never down** (`lookup.case_variants`): `sables` reaches `Sables`
  and `SABLES`, `Chukchee` reaches `CHUKCHEE` and never `chukchee`. So the row holds the
  lowest case the book sets. `Brown Bear` is no rung of `brown bear`, and can be its own row.
  Where a capital opening a sentence is reached from two entries' rows, both claim it.
  `entity check`'s census of collisions climbs the same ladder, and reports each once.
- **A Russian row reaches every case of its word** (`russian.variants`): its stem with each
  ending of its declension, in every capitalization, down the ladder too, since Russian sets an
  ethnonym small. A name that is also an ordinary word («Парень», the village and "lad") is
  therefore `auto: no`. A fleeting vowel or a stem that changes is a row of its own.
- **A hyphen at a line's end is the compositor's**, and does not keep a link away
  (`entities._explained_by_break`). One the store lacks in the middle of a line is a question:
  either the page sets it, or its lines are out of order (`gt/zones/`).
- **A surname takes in the name and title printed before it**: the given names and initials
  the entry itself gives, in its order (a person's heading, a source's `author` in
  `edition/authorities.json`), then a title from `config/titles.txt`. `L. Schrenck` reaches
  Leopold von Schrenck; an initial the entry lacks is not matched. It goes back over one line
  end at most (`W. H. / Gilder`, 1-080) and never enters a native form. A ruling on the line is
  keyed by the surname alone. A full name that means one man where the surname means several is
  a spelling of its own (`W. H. Gilder`).
- **The first half of a longer name links nothing**: `Spider-Woman` (2-056) is no spider. A
  capital after the hyphen says so (`entities._LONGER`), a small letter does not.
- **A native spelling links by enclosing the form**, never by reaching into it: where the
  two coincide, or the spelling holds the whole form with plain words round it (`Kuluˊči Bay`).
  One that covers part of a form is a question.
- **A misprinted name links in its correction**, which is what a reader is shown, and nothing
  inside the print does: «чуванцами» for «чукчами» says nothing of the Chuvantzy.
  One a correction is only part of, *Milky [may > Way]* (2-196), is matched as corrected and linked
  whole, and what the row has beside it (`may.¹`) is left out of the link and the `<choice>`.

```xml
<name type="toponym" ref="place:anadyr" resp="#mz"><foreign xml:lang="ckt" resp="#mz"><seg resp="#gt">Veᵋñ</seg></foreign></name>
```

  Each `@resp` is about its own element, so no element at `#mz` has text of its own. A language
  ruling of `none` drops the `<foreign>` and leaves the link. On the page the link is the
  entry's, and the word's own card is one press away, from the spelling on the entry's card.

### A printed locator settles a man from his book

`Wrangell` is a man and a book, and two entries claim the name. **A page locator attached to a
name is what a citation is**: `Wrangell, p. 338` is the book (`harness/citations.py`). Two
hand-keyed tables have to agree, the printed names in `Authorities Quoted` and the `authority:`
of a `source:` entry, and either giving other than one answer leaves the question standing. It
chooses among the entries that claim the form and never adds one. What may stand between name
and locator is citation punctuation, a possessive, `op. cit.`, and the volume or short title
the store records; never a full stop, nor a word in lower case. A short title by itself does as
well as the name, where the author stands further back: `(Central Eskimo, p. 581)` is the book,
and `the Central Eskimo` the people.

A citation comes before the card, and does not spend the card's one link.

**The printed short name is a spelling of the work**: `Maydell, I` and `Maydell I`, a row for
each volume with the comma and without. `entity open --kind printed_name` lists those the
bibliography gives and an entry lacks. A bare surname is the work's at `auto: yes` where the
book only quotes the man, who then has no entry of his own.

## `#mz`, and why it is admissible

It says that a human approved the entry and its spelling and a rule applied it here. **It is
not taken on trust, and that is its whole licence**: every such link is re-derived on every
validation run, and fails once the entry is gone or unapproved, the spelling withdrawn, a
second entity claims the form, or the text no longer matches; a citation's, once its locator is
gone or its name no longer resolves to one work. `harness/tests/test_entity_links.py` pins each.

It is confined to what a store can be asked: a rule link's `@ref`, a printed cross-reference's
`<ref>`, a heading's `<milestone>`, the language a ruling states. A `<seg>` holding a native
form's glyphs may never claim it: a rule may say what a string refers to, and never originate a
reading.

**A heading** is `<milestone resp="#mz">`: the ToC's printed `page_start` against the folio the
page itself prints. It holds an id and no words, since a page file has no divisions; the title
is in `edition/toc.json`, and the view resolves it. Where the compositor ran the head into its
paragraph the words are on the page, marked `<label>`, and the milestone is a bare anchor
beside it.

## Who writes what

| act | who | how |
|---|---|---|
| propose an entry | the entry agent, or whoever else | `entity add --by model:NAME`, `entity new` |
| write one | a human | `ruling edit`, off the names that have none; `entity new` |
| approve one | a human | `entity approve --commit`, or the browser |
| amend, rename or delete an entry | a human | the form on its card (`edition serve`), or the file by hand |
| name a form in any of these | whoever writes | its key, `{key}`, which is what the file keeps; a page shows the form |
| link a form by rule | `tei generate` | `resp="#mz"`, re-derived every run |
| rule what one occurrence names | a model, or the editor | a row of `rulings/entity_link`: `#llm` until its `review` is `ed`, `#gt` after |

**An entry says who wrote it and who has read it**, in the rulings' words: `- by:` is `ed`, `model:NAME`, or `unrecorded` for what stood here before anything said; `- review:` is `mz` where nobody has read it over, `model:NAME`, or `ed`, the editor's yes. A spelling stands at its entry's marks, unless its row has its own in two more columns, `by` and `review`: a model may add a spelling to an entry the editor approved. A link rests on both: it is `#mz` once the spelling and its entry are approved, and `#llm` till then.

**What a form means is a fact about a book**, so a card holds `## aliases`, which every text reads, and one `## aliases: STEM` per text, whose rows the others never see. A new text starts with only the shared forms. `entity approve` run from a text approves the entry and the spellings that text sees, and leaves another's as they stood. Two texts may each list a form in their own tables, each with its own mode and approval: *walrus* approved for *The Chukchee* is not thereby approved for another book. A form in `## aliases` stands in no other table.

The coordinator reads proposals **against each other**: two proposals meeting
the same man on two pages mint two slugs for him. Merge before approving, never
after — an approved id is one other pages' `@ref` may already point at.

### Mentions on the card

Every page the entry is on, one row a page with the counts, those linked apart from those
nobody has resolved: `entities.occurrences`, over the pages the view is serving
(`stores.text_leaves`), so no row names a page the view would refuse. `entity occurrences`
prints them all; the card shows eight, with the totals beside them, and prefers a line with an
unlinked one. An empty list says how many pages it looked at.

### The store is also the corpus's proper-noun dictionary

`detectors.entity_forms` reads every entry's name and spellings into the dictionary, split as
`lexicon_miss` splits a word, so a name in the store is no transcription candidate. It asks for
no approval: it writes nothing, and an entry deleted has its tokens missed again on the next
run. A native spelling is inert there, since `lexicon_miss` tests only plain letters, so an
entry cannot blind the one detector that could catch an unmarked romanized form.

What a dictionary cannot find is a name English already spells, `Wolf` or `Frost`:
`detectors.suggest_lexicon` looks for those by asking another question.

### A figure's parts keep their own widths

`figures.layout` gives each figure its placement against the text column, and it
used to give one width to the whole figure. That is wrong wherever the book letters
a figure *a, b, c*: the store spells it as several boxes under one caption,
`write_crops` cuts one image per box — deliberately, since "a bounding box over
boxes a human drew separately is a region no human drew" — and a renderer stacking
those images under the group's single width scales every one of them to the union.

Measured over this store: **16 multi-part groups, 32 parts, 24 of which would be
stretched**, worst `2-085`'s fig. 253 at **×3.95** — a 304 px woodcut drawn 1202 px
wide. So the sizing moved down one level and the grouping stayed where it was.
A figure carries the group's identity and **one `side`**, because it is one block in
the flow and floats as one; each part carries its own `left_frac`, `width_frac` and
`overflows`, taken from its own box. The union survives for ordering and for the
float decision, and is not a size. The crop and the space it is drawn in now come
from the same rectangle, which is the property that was missing.

## The reading view

`harness edition serve` (port 8734). Every page in `tei/`; what is unsettled
inside a page is marked span by span, on its `@resp`.

**What a model proposed is marked apart from what a rule applied.** `#mz` gets a
dashed underline. `#llm` gets a wavy underline and a fill, because a reader who
cannot tell the two apart will trust a model's guess as much as a checked list.
A band a model set is framed whole and badged *proposed*: a structure patch's
elements share one frame by their `@source`, and a `rulings/band` block has
a frame of its own. Ratifying the patch or the row removes the frame. **A
language span is the exception**. It is titled with its language ("Chukchi-language
text") and unmarked at any rank, because no row-by-row review of the language
rulings is coming (`docs/decisions.md`, "A model's language ruling stands"). A link that rests on an
entry or a spelling the editor has not approved is `#llm` (`entities.rank_of`), and is marked like
any other.

**What a reader is shown says nothing about how it was made.** No path, verb, field
or rank name reaches a reader's page; the proposed marks stay, since unfinished
work must look unfinished, and say so in plain words. **The one process word a
reader sees is *transcribed***: a chapter's row counts its leaves that are, and a
leaf that is not says *no transcription yet*. A static site (`app.state.static`) also leaves out the working furniture `edition
serve` keeps: the comment flags on a page, an alias's mode, the linked/unlinked
split on a mention, the `class:slug` and shape and authority keys, and an authority's
`note`. The ratified pill is gone from both, a settled entry being the quiet state.
**`entity check`'s `apparatus_mentions` is the store's half of this**, a worklist that
never gates. A question for an editor that has not been answered is an issue on the entry,
and no paragraph of its gloss.

### Pages that will never be prose

115 pages carry a **leaf kind**, all the editor's, in `gt/zones/` (a kind agents settled is in
`llm/zones/`, `leaf accept`) — and `dispatch.py` refuses them to every
reading track. **No amount of transcription will ever
produce a `tei/` page for one**, so leaving them to the "no page" 404 would
drop every plate, foldout and piece of front matter out of the book silently.
They are shown as what they are, threaded into the same scan-ordered listing as
the prose. Prev/next crosses a plate or a map that stands in no run, and skips the blanks
and covers ("Chapter runs", below).

**The kind decides the shape**, and the vocabulary is `zones.LEAF_KINDS`:

| kind | leaves | what the reader gets |
|---|---|---|
| `plate` | 44 | its figures, in the order the book numbers them |
| `blank` | 42 | the leaf at thumbnail size, labelled blank |
| `cover` | 7 | the whole leaf — a title or wrapper page |
| `map` | 1 | the whole leaf, through the Mixed Raster pair |
| `apparatus` | 21 | nothing: the leaf redirects into its run |

**One rule used to decide it — figures if the figure store had boxes, the whole
leaf if not — and that rule read a different store to answer this question.**
Whether somebody drew figure boxes is a fact, but it is a fact about `gt/fig/`,
and under it a blank verso and the volume's folding tribal-distribution map were
the same page: 113 of the 115 hold zero zones, so a full-page map nobody boxed
was indistinguishable from an empty sheet. `1-361` reached the reader as a bare
raster captioned "a human ruled scan 1-361 out of the transcription tracks", and
the index listed it as `1-361` with no tag.

The objection that rule answered was to *inference* — deciding what a page is
from evidence no store carries, which on this book would mean reading the
plate/text-figure split out of prose in a caption's adjudication note. That objection
stands and the kinds do not violate it. A kind is **declared**, not derived: it is written by
someone looking at the raster: the editor (`leaf edit`, `leaf answer --kind`), or agents (`leaf
accept`), whom the editor overrules. Nothing infers one from figure boxes or from a neighbouring
leaf, and a page
in no kind list is not a leaf at all — it renders as it always did.

What the page says is exactly what the store holds and no more. A `blank` is
still *served* — the ruling is a claim, and a reader who wants to check it
against the paper can — but at thumbnail size, because a blank verso at plate
size is a screenful of empty paper between two pictures somebody was paging
through. `plate` covers the 35 numbered Plates I–XXXV and 9 full-page text-figure
sheets together; that finer split is recoverable from the List of Illustrations
if it is ever wanted, and is not asserted here.

**Figures run in the order the book numbers them, not down the sheet.** A
rotated plate numbers as the *turned* page reads: `1-049` runs 3, 1, 2 down the
paper and `1-227` runs 2, 4, 1, 3, and 20 of the ruled leaves present their
figures in an order the book does not use. `figures.in_printed_order` sorts by
the printed number and only when every figure on the page has one — `1-215` has
a caption reading "Fig 2." without the point, which does not parse as a number,
so that page keeps its geometric order rather than having its odd one placed by
guess.

**A picture opens in the lightbox, never in the stack.** The stack is for what a
reader has to fetch and then read *beside* the text — an entity, a lexicon form,
the raster. A figure is already on the page and the only thing wanted from it is
to see it bigger.

**One store, so no view over a pair.** The edition once kept generated drafts
in `mz/tei/` beside signed pages in `tei/`, and a symlink farm of 274 links once
made every draft look signed — `expected_folio` then predicted a folio for a page
with nothing collated before it, the manufactured second witness CLAUDE.md's
firewall forbids. With one store there is nothing for a view to blend.

**Attestations come from the page's ruled languages.** An attestation says a
form was read in a language on a page; that language is a row in
`rulings/language`, at its rank, joined into every page by the
generator.

### The index is the Contents, with the rest of the binding between

The listing at `/edition/` was scan numbers with a word beside each — `1-031
I. Names and Habitat`, `1-361 map` — and the book's own shape was invisible in
it. It is now the printed Contents in the binding's order, under a heading per
part: a chapter's row links to its run and carries its sections nested as the
Contents nests them, and every leaf outside a chapter stands between the chapters:
the front matter as rows, the covers as a wrapping row of small pictures, the map
as a larger one. `edition._outline` builds it. A row's printed folio floats right,
the scan number as its tooltip, and the scan number itself where no folio is known;
its tags come before.

**A blank has no row, and prev/next skip it.** It is still served at its own address,
which the build writes (`build._doors`). A blank with a division placed on it
keeps its row, so no Contents entry is lost.

**A page with no division of its own joins the division before it**, which is how
`1-022` sits under *Introductory*. It is `chapters.py`'s arithmetic and carries its
limit: the leaf must follow directly, and the next Contents entry must be placed or
absent, since an unplaced one might open on that leaf. This groups the row and does
not make a run: each page is still its own document.

**A thumbnail is made on request, at `/thumb/{ref}.jpg`**, because the leaves
themselves would put about 7 MB on the index. `edition_ui.THUMBS` says which kinds
have one and how wide. It is downscaled and nothing else, from the editor's leaf
where there is one, and it is never read as evidence.

**Two overlays, each declared on an ordinary link whose `href` still works with no
script.** `data-lightbox` names a picture (with `data-lightbox-under`, `data-full`
and `data-caption`) and `data-modal` a fragment to show in a `<dialog>`. The bar's
*Map* and the map's thumbnail open the leaf a human ruled `map`, which is the book's
own map and not the footer's *atlas*. The bar's *Key* opens `/partial/alphabet`, on
every page but the Key's own. `build._derived` restates both attributes.

**One script, for every page of every edition.** `base.html` loads `edition.js` and
a page adds nothing of the reader's own: the head of that file lists the attributes
it acts on, which is the contract a later edition follows. A page with no stack
leaves the links that would open a card to their hrefs. The maps are the one thing kept
out, since they are about as large again and most pages have none: the pane is what imports
`map.js`, and an entry on the page `entrymap.js`. `entry.js`, which approves and changes an entry, is the editor's and in no static build.

**Two orders, and a division sits in both only where something places it.** The
scan order is the binding's; the Contents' order is the book's. A division is
placed by a run that declares it — a chapter run's `toc_id` is its milestone; a
declared run's is the editor's own word in `edition/runs.json`, which is how
*Authorities Quoted* and *Alphabet* merge with the stores that render them, and
`apparatus runs` fails on a `toc_id` that names no entry or that two runs claim —
or, where no run does, by the one leaf a milestone opens it on, or else by the
folio index: the served leaf that prints its `page_start`, which is what puts
*Introductory* on `1-021`. Nothing is matched
by title. A division nothing places is listed where the Contents puts it, just
before the next placed one, marked *not located* and linking nowhere: the nearest
chapter would be a guess indistinguishable from knowledge.

**A chapter the listing dropped is still in the outline.** A chapter with no
generated page has no leaf for prev/next to stand it on and `in_reading_order`
leaves it out; the Contents still has it, so its row stays, saying *0 of 22
transcribed* and sending a reader to the run, where every leaf is a gap that
says why. A chapter with some leaves untranscribed carries the same count. Only
text leaves are counted: a cover or the Contents is not text, so it is never
part of one.

### Runs: a span of leaves served as one document

Twenty-one of those leaves are ruled **`apparatus`**, and that kind is the one
that names a second store. They are the book's own lists — the printed Contents,
the List of Illustrations, Authorities Quoted and the Alphabet key — and the
repository already holds every one of them parsed, with the folio each entry
names and the scan it was printed on. A reader who opened `1-014` got a
photograph of a list this project could have rendered.

**So the two declarations check each other, in both directions.** A run's leaves
must be ruled `apparatus` and not merely be out of the tracks (`not-apparatus`):
a plate in a run would render as a list of entries it does not have, and the
looser test could not say so, a plate being out of the tracks exactly as the
Contents is. And a leaf ruled `apparatus` that no run names is an error too
(`apparatus-not-in-run`) — the kind promises the content is held parsed
somewhere, the run is what says which store, and without one the promise has no
reading behind it and the page falls back to a bare scan.

Six scans of List of Illustrations are **one printed list**, so the unit the view
serves is the **run**: an ordered contiguous span of scans presented as one
document. `edition/runs.json` declares them — `{id, kind, title, refs, source}` —
`harness/apparatus.py` reads them, and `apparatus runs` is the gate.

**Every leaf of a run redirects into it**, the first included, so a run has one
canonical URL rather than a head that renders and interior leaves that bounce.
`in_reading_order` drops the non-head refs, and prev/next crosses the
list in one step instead of six. The leaves are not lost in the process: each
keeps its anchor, its folio where one is known, and a link to its own raster.

**A run is one list, and the leaf breaks sit in its margin.** Rendering a `<ul>`
per scan would close and reopen the list at seven places that are facts about the
binding rather than about the list, breaking the indentation and the reader's eye
at each. So `_run_items` flattens the leaves into one stream and marks where each
opens: a small grey **printed folio** in the left margin, linking to *itself* —
a permalink to that point in the run, which is what a reader wants from a page
break. A leaf the store records nothing on still gets a row, because the anchor
has to exist for the redirect to land on.

The folio shown there is the **printed** one, out of `source.printed_folios`,
which is a different field from the one the folio index keys on: the front matter
is numbered in roman (Contents v–xi, List of Illustrations xii–xvii) and that is
what the leaf carries and what a reader recognises, while the index and every
`page_start` in the ToC are arabic. `printed_folios` is positional against
`source.refs` and is read only where the two agree in length — pairing them off
anyway when they disagree would attach a folio to the wrong leaf.

**Each leaf mark carries its own scan.** A run is one document whose scans are
several, and a reader consulting one is at one leaf of it, so the scan sign beside each
mark opens that leaf's scan in a card, and the bar has no button for the span. Page numbers are set hard right, as the book sets them, and
**without dot leaders**: those are typesetting rather than text — the printer
carrying the eye across a gap this layout does not have — and reproducing them
would put marks on the page that are in no store.

**`kind` is a closed vocabulary** and an unknown one is a gate failure, not a
silent fall back to the bare leaf — `figures`' `unknown-exemption` rule, for the
same reason. Adding a kind costs a template and an entry in `apparatus.KINDS`;
the next book declares the runs it has and no others.

**A leaf shows the entries the store records as printed on it, and there is no
fallback.** A store that cannot say which leaf an entry belongs to is reported
unrenderable rather than having its whole list attributed to one leaf. That is
why `edition/toc.json` had to gain provenance before the Contents could be served —
it was the one apparatus store not auditable back to a page, and
`tools/toc_provenance.py` records the reading that closed it.

**The span is stated three times and the three are checked against each other**:
`runs.json`'s `refs`, the store's own `source.refs`, and the set of per-entry
`ref` fields inside it. All three were already in the tree, so this costs a
comparison rather than a second pass, and a disagreement is a finding rather than
something to merge.

### The alphabet run: what replaced 1-030

Scan 1-030 is the p. 10 key, and it is the page a reader turns to on meeting
`taˊn˙ñɪtan`. It answers badly — fifty lines of "as in English", in no order,
with the structure of the system nowhere on it. Everything needed to answer well
was already in the repository, in four places that had never been in one room, so
the run's page is a **join** and `harness/alphabet.py` is the joiner:

| | |
|---|---|
| `edition/alphabet.json` | both printed accounts transcribed, and Mythology's arrangement of the sorts into grids |
| `ipa.RULES` | what each sort is worth on Bogoras's own account, with its grade and its hedge |
| `ipa.MODERN` | what a current description calls the same sound |
| `lookup.index` | how many keyed forms actually carry the sort |

**The grids are reproduced because the arrangement is the analysis.** Mythology
sets the vowels in three rows and five columns, and that shows at a glance what
p. 10's flat list hides completely: ä, ê and ɵ sit *over* a, e and o as their
long counterparts, and ŭ sits *under* u with the obscure short series rather than
beside it. **Its columns are unlabelled in the print and stay unlabelled here** —
naming them stop/affricate/fricative/nasal would put an analysis on the page that
Bogoras did not write.

**His place names are one step back from modern usage, and saying so is the most
useful thing on the page.** `k` and `ñ` are on his Palatal row while `q`, `g̣` and
`h` are on his Velar row, so his "velar" is what a modern description calls
uvular and his "palatal" what it calls velar. Reading that row label as a place
claim is exactly what made an audit of `ipa.py` argue `g̣` was uvular, which the
modern inventory does not support.

**Three things are shown rather than smoothed.** A sort that is no sound of Chukchi
today says what it is (`ipa.NOT_TODAY`): a dash read as not worked out. The hedges are
marked. And every gloss carries the key
it came from, because the two accounts are not one notation.

**The store and `keying_spec.md` state every codepoint twice**, and `edition
runs` compares them rather than merging. The spec owns the inventory (CLAUDE.md's
precedence table) and a chart needs machine-readable data; neither is derived
from the other, so the comparison is the only thing keeping them honest — 18
sorts cross-checked, the same idiom as a run's three statements of one span.
`alphabet.spec_codepoints` parses §2.2 and §2.3 **by column header and scoped to
those sections**, because §3's table has the identical shape and the opposite
meaning: a forbidden lookalike beside the codepoint that should have been keyed
instead.

Declaring the run also closed a hole. Folio 10 was the single gap between the
Authorities run's folio 9 and the body's folio 11, so `/edition/toc/front.alphabet`
refused; every sort is printed on that leaf and carries its folio, so the store
is now the witness and the ToC's own link resolves.

**The printed key is still the record.** It is binding apparatus — the firewall
names it — so the leaf is one click away on the scan sign, exactly as for the other runs.

### The anchors, and the chapter pages they are for

A chapter page is a run too, with its span derived rather than declared (the next
section). **Nothing downstream may care which kind it
got**, which is why the addressing was settled before the three renderers were
written. `apparatus.anchor(kind, key)` mints all of it, one function because the
template that emits an id and the locator that builds a URL at it live in
different modules and only this stops them drifting:

    leaf-PP-NNN   one per ref in a run, emitted whether or not the store holds an
                  entry printed on that leaf — a redirect must always land
    folio-N       where that leaf's folio is known
    toc-ID        on every heading carrying a `toc.json` id, which is what makes
                  a chapter link resolve before chapters have pages

`apparatus.locate(ref=| folio=| toc_id=)` is the single resolver, and every
redirect route goes through it: `/edition/page/{ref}`, `/edition/folio/{n}`,
`/edition/toc/{id}`. A heading link now resolves through the milestone first —
the anchor is the heading's own fragment (below), inside whichever run holds it —
and through its folio only where no page has opened it yet.

### Parts, and chapter numbers that begin again

**A chapter is level 1 in `edition/toc.json` in every book**, and a part is no level over it.
What a part is called is in `tei/corpus-header.xml` (`<listBibl type="parts">`), whether the
Contents prints it (*The Koryak*) or only the title pages do (*The Chukchee*), and the listing
heads each part with it, as the sidebar and the EPUB's Contents and menu do. The front matter
stands before Part I: it is the whole book's. Where the Contents prints the parts, `apparatus accept` takes those
headings out and each entry says its `part`.

**Whether the numbers begin again is read off the numbers** (`state.restarts`) and declared
nowhere: *The Chukchee* counts I to XXIII through three parts, *The Koryak* from I in each. Where
they do, `load_toc` gives each entry `counted_in`, and a number names a chapter only with its part:

| | through the book | in each part |
|---|---|---|
| address | `/chapter/xii/religious-ideas` | `/chapter/part-2/xii-family-life` |
| said | Chapter XII | Part II, Chapter XII |
| `See Chapter XII` | the one chapter XII | the citing page's own part's |
| `Part I, Chapter V` | the one chapter V | Part I's: `<ref cRef="Part I">`, by the pattern `chapter`/`within` |

A number two parts have, asked for with neither, is refused. An entry's `id` is never read for
its part. `chapter_level` (`docs/multitext.md`) is something else: a book read by units smaller
than a chapter.

### A chapter's address is its name

A chapter is served at `/chapter/xii/religious-ideas`: `chapters.slug`, the roman
and then the title as two segments, so `/chapter/xii` is the chapter by number.
`apparatus.run_url` is the one place a run's URL is built. A heading carries a
fragment by the same rule, `#animals-as-men` (`chapters.fragments`), and a
chapter's heading fragment is the two segments hyphenated, `#xii-religious-ideas`
(`chapters.heading`). **One rule
for both**, `chapters.slugify`: the title read in ASCII by `addresses.ascii_letters`
(the same table a lexicon stem uses), lowercase, apostrophes deleted, and
every run of what is not an ASCII letter or digit one `-`. So `Taˊn˙ñɪn Wars` is
`tannin-wars`, and the 1900 *Materials*' pre-reform Russian is romanized as the
Library of Congress does with its diacritics off: «Сказка. Два двоюродныхъ
брата.» ("Tale. Two cousins.") is `2-skazka-dva-dvoiurodnykh-brata`. A slug is
therefore always in `addresses.SAFE`. **An address, not a reading:** a Tier-1
form stripped of its marks is not a form, so a slug is never displayed.

**The roman is the segment that does not move.** `toc.json` is amended, so a title
can change under a link. `/chapter/{roman}/{title}` matches the roman
case-insensitively and renders only the derived chapter's own slug; every other
spelling — the number alone, `XII` as the prose prints it, a title from before an
amendment — goes through `locate`, which answers with the slug, or the head's leaf
for a chapter whose span is underived. It cannot loop: `locate` names a slug only
for a chapter that renders at it. **The text links the number, lowercased**
(`addresses.chapter_ref`): `See Chapter XII.` cannot know the name, so it goes
to `/chapter/xii`, which forwards, and the build writes that stub because the
page links it. Nothing else is kept. `/run/{id}`, a chapter's address before it
had a name, is a 404 naming the chapter's address, and no stub is written for
it or for the roman's printed case: there are no in-links to forward.

**A section title twice in the Contents is told apart by what holds it, never by
order.** Uniqueness is over the whole ToC, because a leaf in no run renders whatever
heads it holds. A colliding
group climbs one ancestor together, prefixing its title slug — `reindeer-races`
and `maritime-races` — and a chapter's slug carries its roman, so twins in two
chapters always part: `iii-trade-anui-fair` and `trade-anui-fair`, whose parents
are both titled *Trade*. What no ancestor parts keeps its toc id and is an
`apparatus runs` error, `fragment-collision`. Neither text's ToC has one.

**A printed number leads the address**, as a chapter's roman does. The 1900
*Materials* numbers its 168 items and titles dozens of them only «Сказка.» or
«Разсказъ.», so `18-skazka` and `30-skazka` part on the number the book itself
tells them apart by, and no. 168, printed with no title, is `168`. *The Chukchee*
numbers only its chapters, so none of its addresses carry a second number.

**An old fragment still lands.** A fragment never reaches the server, so no
redirect can carry it; instead each heading is preceded by an empty
`<span class="milestone legacy" id="chXII.3">`. The chapter split and the contents
tracker in `edition.js` still find a heading by that toc id. Amending a section
title moves its fragment, and old links still land, on the toc id.

### Chapter runs: the span is the milestones'

`harness/chapters.py` derives one run per chapter, and **the witness is the
milestone, not the folio index**. The milestone is already re-derived on every
`tei generate` from the ToC's `page_start` and the folio the page prints, and it
answers for all 23 chapters whatever the folio index has reached. A span is then arithmetic over scan indices: from the leaf a chapter's
milestone stands on to the leaf before the next one's, so a plate or blank between
them is in the chapter because the binding put it there. The last chapter of a part
ends at the part's last text leaf, and no chapter crosses a part.

**Leaves that are no chapter's are named by the editor**, in `edition/runs.json`'s
`text_runs`: `{id, title, refs, under}`. They are served as a chapter is, stand in the
Contents where the binding has them, and come off the chapter before them. *The Chukchee*'s
folded map and the note on its names are two such runs, after the last chapter of Part 1.
A run whose leaf is one picture names its `pictures`, the whole and any piece worth having
large (`box`, in pixels of the editor's leaf), for the EPUB, which has no scan to show.
A leaf with neither text nor `pictures` opens no division of the one-file edition.

**Read from the pages in `tei/`.** Where a chapter is, is a fact about the text;
whether a reader may see a leaf of it is the view's question, and the view
answers it leaf by leaf: a leaf with no page is a **gap**, said in place with its
scan linked, never closed over and never a reason to refuse the chapter.

**Nothing is derived past a hole.** An opener missing or found twice leaves that
chapter underived and the one before it too, since its end is the missing start;
`apparatus runs` reports both, and their leaves stay served one at a time. A span
that guessed its end would put one chapter's text under another's title.

**A leaf with text above the head belongs to both runs, and each shows only its own part**
(the editor, 2026-12-31): its text and the footnotes called in it (`edition._parted`,
`_own_notes`), under the leaf's mark, which both have. 119 leaves of the 1900 *Materials* are
shared, seven by three texts; every chapter of *The Chukchee* opens a fresh leaf. The
leaf's address, by number or scan, leads to the first run with it in
(`apparatus.run_for`). A link that is to words and not to a page goes to the run that shows
them: a heading's, an issue's, a search's in the omnibar (`edition.run_with`). Where the neighbour
has no run of its own, its part is shown here, greyed under its title, since nothing else
would show it.

**Prev and next go from run to run**, by the run's own address and its title
(`edition._neighbours`), so each step leaves the run it was in. A leaf of text in no run is a
step of its own, and so is a plate or a map. A blank is never one, and a cover, a section's
title page among them, only from another cover. **A leaf of apparatus in no run is passed over
as a blank is**, in the walk, the listing and a chapter's body (the editor, 2027-01-01): a bare
`PLATE I.` before its plate. It keeps its address, and `apparatus runs` still names it.

**A paragraph the leaf break cut is one paragraph again.** Whether a leaf continues
the paragraph before it is what that leaf already says — `tei_html.page_opens`, off
`@part` where the seam is written, else the measured `opens:`, else the keyed zone
label — and that is the whole test. Whatever stood between the halves, a figure, a
flag or a plate on a leaf of its own, moves to the top of the joined paragraph, and the
notices of untranscribed lines that gather there are made one (`_one_notice`):
`tei generate`'s rule for a figure the prose runs past, one level up. A gap leaf
never joins, since nothing says what its text did. A quotation joins by the paragraph it
opens with; **a list, a table or a quotation parted between two of its items, rows or
paragraphs joins too**, where the TEI links the halves (`@next`, the render's `runs_on`).
**A word the page turn cut is
whole already**, on the page it starts on (`docs/text.md`), so the view joins none and
the mark goes after it. **A name parted between two words is one link** (`Reindeer | Chukchee`,
3-133), with the mark after it, where both halves link to one entry and neither is a name of
it alone (`_one_name`). **The page number is set where
the leaf turns, inside the sentence if that is where it turned, and drawn in the
right margin** — Project Gutenberg's convention — which is why the chapter body is
assembled in `edition._chapter_body` rather than looped in the template.

**Notices, footnotes and supplements are pooled per chapter**: notices once at the
head, footnotes then supplements at the foot. A section's notice attaches to every
leaf in the section and pools to one. **Footnotes are grouped by leaf and keep their
printed numbers** under the page they were printed on. The marker in the text is the
printed superscript, adjudicated inventory, and the book numbers from 1 on every
page, so a running number would either rewrite the glyph or have the text say ¹
where the list says 14. The leaf's ref is folded into each note's ids, which is
what keeps two note 1s apart in one document.

### What a leaf is called

**A reader is shown a scan's code on the scan's own card alone** (the editor, 2026-12-31),
beside the page's number, which links back to the page. `page_names.names` turns every leaf of a book into
words, once, and everything goes by it: `p. 28`; `p. VI (Introduction)` where two parts of the
front matter have the number; `Plate IX, facing p. 167`; `back of Plate IX`; a run's title where
its page has no number; else what the leaf is and which page it follows. The code is in the
tooltip, which also says where the page does not print its number. No brackets mark that: the
book prints its own chapter openings as `[11]`, and the margins here bracket every number.

**Authored prose keeps the code**, which is exact and which `entity check` can hold to a page:
`page_names.Citer` puts the words in as it is rendered, pages cited together said together
(`pp. 28–33`). A template asks `pn[ref]`; a macro another template imports sees no context, so
its rows carry their own `name`. `stores.page_names_of` keeps the table in `mz/page_names.json`.

**A page's address is its number**: `/page/28`, `/page/vi` in either case, which leads into the
first run the page is in, or shows it where it is in none. `/folio/28` and `/page/1-048`, the addresses
a page had first, still lead there, and a published site writes all three for every page, linked
or not (`build._doors`). A number two pages have offers both.

### The omnibar

`/`, Ctrl-K or the field in the bar opens it over any page: type a page (`28`, `p 28`, `vi`), a
chapter (`ch 12` or `xii`), a figure or plate, a tale by number, a section, an entry by any of
its spellings, a word, one of the edition's own pages, or a scan (`1-05`, as far as it is typed), which is all
that tells one cover or blank from another. An exact number comes first, a page
before a figure before a plate before a chapter; then names that begin with what was typed. A
row found by another spelling says which. It takes plain letters for the notation and the
Russian (`omnibar.found_by`).

**A page fetches nothing for it.** `edition.js` holds the keys; `omnibar.js` and the list,
`/places.json`, are fetched when it is first opened. The server builds each file once
(`harness/web/omnibar.py`, kept in `mz/`) and sends it compressed, and the browser
keeps its copy between pages and visits: the bar opens on that and asks behind it for a newer
one, which is a 304 where there is none. It covers the book being read and no other, but where a
server has several it lists the rest by name (`/books.json`, `harness/web/shelf.py`).

**Words in quotation marks are looked for in the text**, and the last row offers what was typed
that way. The text is a second file, `/words.json`, fetched the first time: the passages
`text grep` searches (`search.passages`), whole across a page turn, notes and captions with them,
and a translated book's English (`omnibar.words`). Case does not count, nor which apostrophe is
typed. A result opens at the words and the browser marks them (a text fragment, `pointed`); one
that cannot goes to the page. The search page is still there, from the last row, for the first
200 with the encyclopedia beside them. A published site has none, and has the bar.

**A picture says its size** (`stores.crop`), so a page does not grow as its pictures arrive and
move what a link led to.

**An entry or a word opens as its card, over the page** (`EDITION.openCard`, the window the Key
opens in): the reader stays where they were. Another entry followed in it takes its place, with a
way back; a page, a picture or the map closes it first, since it would stand in front. Ctrl-Enter,
and the window's `¶`, go to the page itself; `/` goes back to the bar. **Either puts the card in the
sidebar instead** (`EDITION.toSidebar`): the arrow on the row, or Shift-Enter, and the arrow in the
window. A page with no sidebar has neither.

**A name is one line**, cut where it is longer. An ambiguous term goes by its card's title,
and is found by all its spellings, which its card lists by language (`_card_spellings`).

**A page's row says how the page begins** (`omnibar.opens`): its first words, after `…` where they
go on from the page before; a plate's caption; of a translated page the English.

It does not open from a field somebody is typing in, nor over a scan. On a page that opens its
links in a new tab, the issues page, so does it.

### The folio index, and its four witnesses

A scan index is not a folio and neither is derivable from the other, so a folio is
known only where a page said what page it is. Four witnesses say so, ranked, and
the index is re-derived on every call and never persisted — which is what makes
the lower ranks admissible at all: they assert nothing on their own authority
and fail rather than go stale.

| rank | witness | what it is |
|---|---|---|
| 1 | `tei` | the generated `<pb n>`, taken from `context._running_title`: one witness with rank 4, not two |
| 2 | `apparatus` | a store's own `ref`/`folio` pair, from `authorities.json` or `alphabet.json`, or its `printed_folios` |
| 3 | `leaf` | the number recorded for a leaf that is not text, `gt/zones/_folios.json` or an agent's in `llm/zones/` (`folios.py`) |
| 4 | `running-title` | `context._running_title` over `gt/ocr/` |

**Rank resolves; it does not silence.** The redirect follows the strongest
witness; two refs claiming one folio *at the same rank* is a refusal showing both,
not a tie to break; a weaker witness contradicting a stronger one is reported by
`apparatus runs` rather than dropped, since that is usually a misread running title
and is worth seeing. `apparatus runs` counts what is witnessed.

**A full-page figure counts in the numbering, and nobody reads its running title**: nine of *The
Chukchee*'s folios led nowhere until `leaf answer --folio` recorded them. `--unprinted` is for a
leaf that counts and prints nothing, a part's title page. `apparatus runs` warns of every number
between the first on file and the last that no leaf answers to (`folio-missing`).

**A roman folio is keyed as a small-letter numeral, an arabic one as a whole number**
(`folios.key`), and two parts of the front matter may each have it: the *Materials* count the
Contents and the Introduction apart, so VI is two pages and the locator offers both.

**Which witness a store supplies had to be declared and could not be guessed, and
this is the correction worth keeping.** The apparatus stores carry a `folio` beside a `ref`, and
only in `authorities.json` and `alphabet.json` do the two describe the same leaf. An
`authorities.json` entry says "this entry was printed on `1-023`, which is folio
3" — the entry *is* the thing on that page. An `loi.json` entry says "this figure
appears on folio 17" while its `ref` is the List-of-Illustrations leaf the caption
was *read from*: the folio is about the subject, the ref about the description,
and they are pages apart. Counted as a witness it placed `1-014` at folio 17 at a
rank above the running titles that had it right, and every folio in the book
resolved to the List of Illustrations. `KINDS[…]["folio_of_leaf"]` is that
distinction and a test holds it.

**A folio with no witness is refused**: most are witnessed once a book is read
through, few while it is being read. `/edition/folio/{n}` then renders a page naming the nearest recorded folios either side and reads as an
answer rather than an error. Nothing interpolates: a redirect is a resolution, and
a guessed one would be indistinguishable from a witnessed one at the URL.

### What a run links, and what it declines to link

Every link on a run page is a store already in the tree answering a question the
printed list poses, and each is **omitted rather than guessed** where it cannot.

- The ToC's `page_start` and the LoI's folio go through the folio index; an entry
  whose folio has no witness prints plain.
- **A plate's number is not its folio**, and the printed list says so: it heads
  that column *"Opp. page"*. A plate is an inserted leaf carrying no folio of
  its own, so the number is the page it faces, and the page prints `opp. 29`
  rather than a bare number in the same column a figure's own folio sits in.
  This was rendered as a folio at first, which sent a reader clicking Plate I's
  "29" to the page the plate faces as though the plate were on it.
- **A plate links through its caption**, since it has no number to resolve on:
  `figures.by_plate` matches the list's abbreviated segments against the keyed
  under-figure captions and names the leaf. All 35 resolve, and a test pins
  that. **Every segment must be found and exactly one leaf must qualify** — an
  earlier matcher took the best-scoring page and bound `1-227` and `1-231` to
  each other's plates on a shared word, and a picture under the wrong plate is
  worse than a plate with no picture. The comparison folds combining marks,
  because the list sets `Nuˊnligren` where the caption has `Nuˊnlig̣ren`; the
  fold lives inside one comparison and reaches no store. What it then links is
  **every picture zone on the leaf, not every figure**: two of the photographs
  under one caption are one folded figure keyed on the topmost box, so linking
  by figure showed the upper picture of Plate V and dropped the lower.
- An LoI figure number goes through `figures.by_number`, a corpus-wide fold of
  `figure_boxes`. **One link per printed number, not per entry** — two entries
  name several figures at once ("Figs. 214, 215, 216") and each numeral is a
  different picture. **The plate leaves come out of the pool first**, as
  `figrefs.resolve` takes them out for a reference in prose: the book restarts
  figure numbering on every plate, so 31 pictures print `Fig. 1`, and none of
  them is in the series this list enumerates. Leaving them in made 1–4 collide
  with a series they are not in, and the list's first four entries were dead
  links for it. A number resolving to more than one zone still prints plain,
  since choosing among a collision's candidates would invent the answer the
  collision is reporting. **All 302 resolve** — three of them through
  `rulings/figure_number`, the table `docs/apparatus.md`
  describes, because the leaves that defeat the derivation are the printer's
  oddities and not rules waiting to be widened. This is emphatically **not** the LoI reconciliation
  `plektron-wbo` defers — it links, and it gates nothing.
- An authority's siglum goes to `edition/entities/source/…` through the entity record's
  own `authority` field, never a match on the printed name: several sigla share a
  name, which would make that a guess.

**Printed is the record**, `apparatus authority`'s own rule: the Authorities run shows
the block the store copied off the page, and the parsed fields ride beneath it
rather than replacing it.

**A transcluded store is still a store, so the no-invisible-fields rule reaches
it.** A `source:` card printed two fields of its bibliography record — the key
and the title — and the casualty that mattered was `cited_as`, the field that
says how the *book* names the work and so the only one a reader holding a
footnote can match against; it appeared nowhere in the encyclopedia at all. The
whole record is on the card now, `printed` blocks first and the parsed fields
beneath, `AUTHORITY_FIELDS` and `AUTHORITY_SOURCED` naming which is which and
`test_edition.py` holding both against the live bibliography. Four fields are not
plain strings and none of them is flattened: `doi` and `url` are `{url,
provenance}` and **render with their rank**, since a scan a model found must not
look like one somebody opened; `author_printed` and `year_printed` qualify the
field above them, so an author the list carried down from the entry above says
so, and Lütke's printed `1834, 1835, 1836` is shown beside the `1834` the store
sorts on.

### An editor's own leaf

`edition/page-img/chukchi-PP-NNN.{svg,png,jpg}`, resolved by
`edition_ui.leaf_source` — `edition/fig-img/`'s doctrine (`docs/apparatus.md`) one
level up, for a whole leaf rather than a crop, with the rank travelling with the
answer as `crop_source` and `page_source` both do. **Vector before raster**,
because `1-361`, part 1's foldout map, is the leaf this exists for and may become
one; a resolver that assumed a raster would need rewriting the day it did.

Two boundaries, and both are the point. It is **reading view only**:
`zones.scan_for` is what the segmenters, the ink checks and `views build fig-crops` resolve
through, and it never consults this, because a sharpened or upscaled leaf is
manufactured evidence and must not reach anything that measures ink. And it is
**ruled-leaf only** — a file for a page the pipeline still owns is ignored and
reported, rather than being honoured quietly the day somebody adds a branch. Any
kind qualifies, not `map` alone: what licenses a hand-worked leaf is that the
page left the transcription tracks, not which sort of leaf it turned out to be,
and narrowing it to today's single user would refuse a touched-up plate for no
reason the doctrine gives.
`/edition/page/{ref}.png` keeps serving the real scan; the made artefact has its
own route and the page says which it is showing.

The store is tracked: a vouched-for artefact a clone does not get is not vouched
for. Drop a file in and the route serves it.

**Served by the shared web layer**, with the editors: one FastAPI app in one process listening on a
port for each, mounted at `/edition`. Its routes are
`harness/web/edition.py` and its markup the templates beside them;
`harness/edition_ui.py` keeps what a different front end would still need — the
little markup a gloss may use, what an imputed pronunciation may claim, which
fields of a record must reach a reader, and the two guarded writes.

**The templates autoescape, and that is a correctness property rather than a
tidiness one.** The page was built by concatenating f-strings, where a value was
escaped if whoever wrote that line remembered: `entity_card` escaped `canonical`
and `entity_index` interpolated the same field raw two functions later, so an
apostrophe in a gloss broke the encyclopedia index — and the search query reached
`<title>` unescaped. What is marked safe is a renderer's output that escapes its
own inputs — `tei_html`'s page HTML and the gloss markup `edition_ui.gloss_html`
builds among them.

**The stores are read through a cache keyed on their contents**
(`harness/web/cache.py`). Every request re-walked and re-parsed the whole
encyclopedia — `entity_index` did it twice, once for `load` and once for
`check` — and `search` re-rendered every page per query. Contents and
not mtime, because these stores are edited underneath the running server and a
timestamp key is not fine-grained enough to notice; the measurements are in that
module. A request that only reads asks each file once (`harness/look.py`), and a save ends
what it has kept.

**Two columns, and the second holds one of two things.** The text, and beside it a
sidebar holding **entities** — the map pane over the card stack described below —
or **contents**, the printed table of contents as a locator, laid over the cards by
the switch at the column's foot. One partial,
`harness/web/templates/edition/_sidebar.html`, because four views carry that
column and an idle rule that has to agree with the stylesheet's is not a thing to
write four times.

### The contents panel answers *where am I*

The printed Contents was a full-page run and nothing else, reached by a link that
opened another tab. So a reader who wanted to know which chapter they were in left
the book to find out, and came back to a page that had never said. The panel puts
the same store in the column: **every top-level division, and the one you are in
open**. A shut division is a plain row linking to it, its sections not served
(`_toc_panel.html`).

Every division, because a locator has to show what is *around* you: a panel holding
only the divisions it could place would answer a different question on every page.

**The division you are in is unrolled whole**, not merely opened along the path
down to the row that matched. A chapter opened to that one row shows you the row
you already had and hides its neighbours, which is the opposite of a locator; so
every `<details>` inside it opens, siblings included, and the divisions around it
stay shut. It applies where the page has a position and not to an entity's
mentions: those are spread over twenty chapters, and unrolling all of them would
serve the outline open.

**What is marked, and by which witness.** `state.toc_containing` folds
`edition/toc.json` over its own ordering: the list is ordered, `page_start` is
monotonic across all of them, so the divisions containing a folio are the
open chain of the entries that start at or before it, an entry at level L closing
everything at L and deeper. Level 0 is folded as level 1 — front matter emits no
milestone and so is absent from `MILESTONE_UNITS`, but it is a top-level division
all the same, and left at its own depth the Alphabet would stay open under every
chapter after it.

**A folio can be in two places at once, and both are marked.** The chain is where
the page *is*; the entries whose `page_start` is this folio are the heads the page
actually *prints*, and a page can print several — 1-249 sets both "Animal Food"
and "Methods of Cooking". A chain holds one entry per level by construction, so on
its own it named the second of them and said nothing about the first, which is a
locator telling a reader they are in one section of two.

This is **a different answer from `entry_state`'s `believed_open`**, and the two
must not be run together. That one folds the `<milestone>`s out of `tei/`
and says what the corpus witnesses; this one reads the book's own table of
contents and says what the printed list implies. It is admissible here for the
firewall's own reason — book-internal apparatus is evidence and it binds — and it
is a navigation aid: it asserts nothing about any page and nothing writes it to a
store.

**An unwitnessed folio marks nothing, and says so.** An unmarked panel is
indistinguishable on screen from one that could not place the page, so the refusal
is a sentence and not a silence. Nothing interpolates a
nearest chapter.

**On an entity's page the same panel says where the entry is talked about**, by
division and with a count, which is what forty page refs sorted by scan number
could not say. The fold is over the *untruncated* mention list: `_mentions` keeps
eight rows for the card, and a chapter is not reached by an entity's first eight
pages — a chapter left unmarked for that reason would read exactly like a chapter
the entity is absent from. `stores.folio_by_ref` inverts the folio index once for
it, since `apparatus.folio_of` is a scan of the whole index per ref; `_by_folio`
tallies a ref list onto folios, and a ref the index cannot place drops out, which
is the rule the marks follow everywhere else.

**And it holds only those rows** (`edition._sparse`): each one with a count, and
what holds it, in the printed order with its folio. The question here is not "where
am I", and a passing name's panel was twenty-five chapter titles around the one that
held it. A row gone now reads as "not in this chapter", so what could not be placed
is counted under the tree: *2 mentions of 380 not placed in the printed Contents*.
An entry with no placed mention keeps the whole outline, since there is nothing to
thin. A form's card does the same in pages.

**A form's card is marked the same way, by attestation**, and it needs no further
warrant than the entity's: the lexicon's identity *is* the form, so no alias table
stands between the word and the pages. There is nothing to be wrong about, and the
number moves only when a page it was read off is corrected.

**Out of the book's text, and `tei/` in addition.** The keyed corpus is the witness,
each form carrying the refs a human keyed it on, and the two are unioned
rather than chosen between, so a page either attests the form on is a page the
form is on. `keˊlet` lands in nine
chapters, 24 of its 73 pages in *Religious Ideas* and 21 in *Shamanism*.

**Pages, not occurrences.** Both stores record which leaves carry a form and
neither records how often on one, so a folio contributes 1 and a division's number
is the count of attested pages under it. `count` in the keyed store is per corpus,
which is not a fact about any division.

**The refusal is about placement, so it fires only where there was something to
place.** A form no store attests has not failed to be placed in the printed
Contents — it is not in the book, which the card's own rows say. Same guard on the
entity card, and `_mentions`' own reasoning for it: a bare zero cannot be told from
"never mentioned". The sentence itself is the caller's (`absent`), because a leaf
has a position, an entry has mentions and a form has attestations, and one sentence
covering all three would name none of them.

**The tab is per sitting**, in `sessionStorage`, on the rule the map selection
already follows: a Contents you opened to find your place is not a setting you
chose. It is read in the head script before the stylesheet, because the contents
tab holds the column open against the idle rule and reading it later would
collapse the column and then shove the text sideways on every page load. The
header's **ToC** link opens it and keeps its href, so the printed Contents is
still what a click reaches with no JS.

**The column still collapses when it is idle** — no cards, the pane shut, and the
contents tab not asked for. A tab bar is furniture, and furniture is not a reason
to hold a column open across a book nobody has clicked anything in. The atlas
keeps its own column and gets no tab bar: that `#secondary` is the map paired
with the location tree, never idle, and not this sidebar.

**Under 880px the column is a sheet at the foot of the window**, in every view that has
one: a bar saying what it holds (*Map · 2 cards*, or *Contents*), and above it, when the
bar is pressed or a link's card arrives, the column itself, at most 60% of the height and
scrolling inside. The idle rule, the fringes and their memory are about a column beside
the text and do not apply; a page always starts with the sheet shut, the bar's
`aria-expanded` being the whole state. The bar is not there where it would open nothing.

**The stack, unchanged.** Clicking an entity link or "consult the scan" pushes a
card to the top; the stack keeps what you opened, in the order you opened it, and
a pinned card stays above the rest.
It is what makes an annotated edition readable: what you consulted stays
consulted, and a footnote never costs you your place. Pins persist per page in
`localStorage`, because a pin is a deliberate act and losing it to a refresh
teaches you not to bother.

**The pinned map is not a card — it is a pane above the stack.** There is only
ever one, and as a card like any other it could be pushed out of sight by the
next three. So: one pane, at the top, shipped shut everywhere, and opened by the
sitting's selection or by an entry's map button. It is headed *Map* and framed as no card is,
and what is on it is named under the heading. Dismissal is "not this one" rather than a setting — nothing is
written down, and the next place put on it brings it back. An entity the atlas cannot
draw leaves the pane alone: swapping a map you were reading for a sentence about
an absence loses more than it says, and the card's own rows already say it.

### A footnote read where it is cited

**Nothing is fetched and nothing is re-rendered.** `page.html` already puts every
note into `#foot`, server-side, from `doc.notes`; `edition.js` floats that note's own
body beside the marker citing it. A popup with its own renderer would be a second
spelling of text the server has already sent.

**The marker is a switch, and the jump is in the note.** Hovering a `.noteref`
gives a look, gone when the pointer leaves; clicking keeps it; clicking again
closes it. That means the anchor's own jump — `.noteref` is an `<a
href="#note-N">` and travels with no script at all, which is what this degrades
to — is taken away, so it is offered back at the note's own foot as `jump ↓`,
under a dashed rule. A marker that opened on one click and travelled on the next
was two acts on one target, distinguished by nothing a reader can see.

**One shape, hovered or kept.** `show` takes no is-it-kept flag. Rendering the
jump row on the click alone made the popup grow under the pointer — the same note
in two shapes, the second arriving as a jolt at the moment of clicking. And the
row sits left, with the note's text: the popup is `width:max-content`, so a row
set against its right edge lands somewhere different for every note.

**A kept note is a place.** It is something you *read*, and a note routinely
holds an entity link of its own, so the price is the guard in the outside-click handler,
which spares clicks landing inside it. `edition.js` publishes its `place` on
`window.CARDS` so the two things that float beside a link in this text are put
there by one piece of arithmetic.

A hovered note can be reached the way the preview can: leaving the marker starts
the same `GRACE_MS`, published on `window.CARDS`, and the pointer arriving in the
note — or in a preview floated off one of its links — cancels it.

A kept note follows its marker as the page scrolls and goes when the marker
leaves the window: it is `position:fixed`, and `place` would otherwise peg it to
an edge, pointing at nothing.

### Two maps: an entry's own, and the pinned one

**An entry shows itself on a map of its own**, in its card, its preview and its page
(`.own-map`, drawn by `entrymap.js`): within the nearest container first, in to the entry
close up by the `+` under it, and out one container at a time by the `−`. The line beside the buttons names what is shown,
the container and what it was zoomed out from ("Chukotka › Chukchi Peninsula"), and the
tree below goes out with it: its top is the container the map has reached, and the whole
chain is the tree's to show. It chooses nothing and remembers nothing. **A name in its tree
is a step to that entry**: the card becomes the entry stepped to, where it stands, and on an
entry's own page the link goes to the next one's page. A shape on the map does what its name does.
The tree's links float no preview: resting on one lights the place on the map above. A preview has the map
and the zoom and leaves the tree to the card.

**A link to a place opens its entry**, as a link to anything does, and **the map button
beside the entry's name moves it to the pinned map**: the card goes as the place arrives.
On the entry's own page no card can go, and there the button takes the place off again. A click in the text used to
go to the pinned map first and open the entry only the second time, which was worth it while
the card had no map; now the card answers "where is this" too. **The atlas's tree is the
exception**, that page being for making a map: there a first click puts the place on the
pinned map and a second opens its entry.

In the pinned map's own tree and on its shapes a click adds a place or takes it off.
Reading the entry is the `¶` beside the name — a separate mark for a
separate act rather than a second meaning loaded onto the same click. An entity
the atlas cannot draw has no map act to perform, so there its click opens the card at
once; the composed map says which is which (`drawn`), off the store's own
answer to whether the entity has an extent. The pinned map zooms as an entry's does, out
through what holds everything on it, and a change of selection is a new map, within the nearest
place that holds it all.

**A people goes out through the region that covers it.** No record says a people is inside
anything, and its villages, like any places put on one map, may share no container, so `geomap.js`'s `around` takes the
smallest land, larger than it, whose extent covers most of it. That widens the view and claims nothing: the region is not
outlined and not in the tree.

**The map is composed in the page** (`harness/web/static/js/geomap.js`), so a static host
draws the same maps a live server does. What the store can answer about one
entity on its own — how big it is, what lies beneath it with a shape, what holds
it, how well founded its outline is — is computed in Python by the function that
owns each rule and served once as `/geo/atlas.json` (`edition_ui.atlas_data`);
the shapes are served by id. What depends on the selection — which members join
it, the frame, the layers, the pins, the tree, the projection — is the script's,
in one copy. The split is the line between a rule about the store and a
composition over it, and no store-walking rule is written twice. The port was
checked byte for byte against the Python it replaced over every entity and a set
of multi-selections before that was deleted.

**A second place joins the first rather than replacing it.** The question a
reader has after looking up two villages is where they are with respect to each
other, and a map that holds one place cannot be asked it. The selection is a
sitting's, kept in `sessionStorage`: it survives paging through the book, which
is the whole point of being able to build one up, and dies with the tab rather
than greeting you tomorrow with yesterday's map. Pins are `localStorage` for the
opposite reason.

### Within its container first, and close up when it is asked for

**A map opens framed on the nearest container** (`WITHIN` in `geomap.js`), since where a place
*is* is the first question: close up, a village is a dot on a coast nobody can name. `+` goes in
to the box that holds what is selected and nothing else, and each `−` widens the frame by one
more container. What nothing holds opens close up. A link-preview picture sets its own frame
(`mapshot.mjs`).

**The box on the page is one shape whatever the frame**, so that zooming moves no button
from under the pointer, and it shows what lies beside the frame. Where that is past the box the coastline
was cut to (`window` in `edition/geo/index.json`) the map is hatched: the store does not
know land from water there, and drawn plain it would be sea where Siberia goes on.

A declared `frame:` still wins for the one entity selected, that field existing
to say "look at this box" about exactly this map. **It no longer reaches a
child's map**, which it did while children framed on their parents — a frame is a
viewport authored for one subject, and the subject is now always what was
chosen.

**A pin is drawn for a place that was chosen, and for no other.** The same rule
again. Plotting two levels down, selecting the Chukchee Peninsula
put thirty-four village dots and thirty-four labels over the outline and named
all thirty-four in the tree — none of them asked for. Member *shapes* are still
drawn, because a region with nothing inside it is an empty outline and the nine
basins under Chukotka are the picture the hierarchy was authored for.

### The tree is the map's legend

**It runs from the container the map has been zoomed out to — close up, the nearest
that holds the whole selection — down through every record the map
drew** — the members and the extents nothing else can identify — and it is built
from the layer construction itself rather than from a second walk of the store,
because the two would agree today and diverge on the first change to either. A
shape on the map with no name under it is a shape a reader cannot ask about. Its
links light shapes exactly as the running text's do, and clicking one toggles
that place.

**And it lists what a chosen node offers, which is not the same set.** Since a
pin is drawn only for a chosen place, selecting the Chukchee Peninsula gives its
outline and no villages — and with the tree holding only what was drawn there was
nowhere left to find one. So the direct children of a selected node are listed
whether or not the map drew any of them: select a region, read what is in it,
choose one. Direct children and no deeper, and only under a node the reader
chose or a container the map has reached, or the tree would be the whole atlas with the map buried in it.

**Siblings are folded under the container they share, all alike.** One with an outline
used to be drawn and listed open while the rest went unmentioned, so the Marich, the one
river basin among some fifty places on the Chukchee Peninsula, stood beside every village there.
Resting on a folded name lights where it is: it is on the map unpainted, a place as a dot
and anything larger as its extent.

**Open is the legend; the fold is the offer.** A flat list makes the pane taller
than the map it explains — you scroll past the names to reach the picture — and
the peninsula's forty villages are exactly that list. Keying the fold on whether
a row is *drawn*, rather than on whose child it is, answers both at once: what is
on the picture is open, what is merely available is behind a count, and chosen
rows sort to the top. A node carrying a selection is never folded whatever else
is true of it, or a place the reader chose could be buried in a closed summary,
drawn on the map with no name anywhere to light it.

The fold is `<details>`, which opens without JavaScript and is keyboard-reachable
and screen-reader-announced for free. Which folds are open *is* remembered, in
the pane and not on disk: choosing a place from inside one repaints the tree, and
a fold that came back shut every time meant opening the same list once per
village. It is where you are in a list rather than a decision, so it does not
outlive the page any more than a scroll position does.

The one control left on a node, in the pinned map alone, is **hide** — do not paint this.
It used to move the frame as well, which is the selection's job and the zoom's now.

**Hiding re-composes nothing**: it is a style rule, and the frame stays where it is. Adding,
removing and zooming compose again, which takes about ten milliseconds.

**Every path on that map carries the entity it belongs to**, so resting on a
name anywhere — a `contains` row, a node in the atlas tree, a word in the
running text — lights up its shape. That identity has to be carried because
nothing about a path recovers it: a drawn member is the nearest descendant
*with* a shape, found by descending through those without, so it is not reliably
the child whose name you are on; and two entities may share one polygon outright
— a people and a subgroup inside it may both name one Asher shape — so the
shape could not name the member even in principle. `geo.member_shapes` returns the entity beside the shape for this reason, and
`geomap.js`'s `owned` is what attaches it. The coastline claims nothing, which is
correct: no record owns it.

**A descendant with nothing to draw is on the map anyway, unpainted.** A node
with neither a shape nor a point is skipped by that same descent — so Chukotka
appeared nowhere on the Russian Far East's map and its name lit up nothing. Its
extent is what there is to offer, and offering it is legal where inferring a
*boundary* would not be: computed from what lies beneath, and a rectangle, which
nothing mistakes for a coastline. The layer is drawn transparent and only the
highlight paints it, because a box on every such node at once is a field of
rectangles over the thing you were reading. The answer is there when the question
is asked and not before. What remains unanswerable is a node with no located
issue either — Kamchatka, Chaun Bay — which has no extent to draw and so lights
up nowhere. That is the absence `geo verify` already reports, and there is no
honest box to invent for it.

**An inherited extent draws the outline it came from, dashed.** A subgroup with
no shape and no village — the Reindeer Chukchi, the Kavraˊlɪt — is framed on its
people's extent, reached by `part-of:`. The containing outline is the tree's
root, which climbs `within:` alone and never reached it, so the map framed the
right box and drew nothing inside it, under a caption naming an extent that was
not there. The people's shapes are drawn in the context layer, not as the
subject: they bound the subgroup without being a boundary anyone claimed for it.

**The map prefetches no cards.** It used to fetch the card of every ancestor and descendant
of what was on it each time it was painted: 95 for Chukotka, 257 for the Russian Far East. A
live server builds a card in about a quarter of a second, one after another, so the card a
reader then clicked waited behind all of them (2027-01-01).

**Resting on a link fetches its card, and resting longer floats it**
(`static/js/edition.js`). Two behaviours over one fetch, memoised by URL — the one
string this and the stack both already hold, so a card rested on before it was
clicked opens with nothing to wait for. The preview renders the *same*
`/partial/` fragment the stack renders; there is one template per kind of card
and this adds no second one. **The fragment is found from the link's own
`href`**, its address with `/partial` after the base (`CARDS.partialOf`), and
never built from `data-ref`: the address is `addresses.py`'s to write, and a
pinned card stores the address it was filled from, not an id to rebuild one from. A figure link — `a.fig`, in the prose or on the
List of Illustrations — has no fragment to fetch: its card is built in the script
from the link's own attributes (`figureCard`), and the preview floats that card's
body, so resting on `Fig. 87` shows the crop before any click and the look and
the card cannot name two different pictures. Building the card sets the crops'
`src`, which is what the prefetch timer warms there in place of a fetch.

A floating preview used to be argued against here, and the argument was that a
tooltip which vanishes is no substitute for a stack. It is not, and the preview
does not try to be one: it never replaces the click on the link, and it holds
nothing the card would not. It answers the question you have *before* clicking —
is this the one I mean? — and the stack answers everything after.

**The preview can be reached**, because its own links are what a reader wants
from it. Leaving the link starts a grace period (`GRACE_MS`), entering
the preview cancels it, and a click inside lands on what was clicked. A link inside
a preview opens no preview of its own — one float at a time — which is what keeps
it safe on a page that is itself a card. **On touch the first tap is the hover**:
it shows the preview and is swallowed, and a second tap on the same link is the
click. Which it was is read off each tap's `pointerType`, not a media query, since
a touch-screen laptop has a mouse too.

**That fragment carries the place for the entry's map and not the map**, which is composed
in the page each time the card is shown. The map button beside an entry's
name floats no preview at all: its answer is the pinned map.

None of it is apparatus: reader view hides `.flag` and flattens `.unsettled`,
because those are the edition talking about itself, and a preview, a highlight
and a link's colour are the edition's own content.

**Prev/next at both ends of a page**, and the arrow keys. Neither anchor claims a
`tabindex`: they held 1 and 2 while `tei_html` numbered the text's links from 3,
one number in three files — and `edition.js` counted the anchors and then
addressed them by attribute value, so the first and last page of any listing,
which have only one neighbour, left a gap that put the last link on the page out
of reach. The up/down walk now indexes the list by position and the neighbours
have left it, which is what makes two copies of the block free.

**A link's colour says what class it points at**, in five families — geographic,
natural, human, abstract, and the lexicon's own orange — and a `disambig:` has its
own. A hue a class would be several pairs nobody could tell apart, twice over for dark
mode. Nothing new is emitted for it: the class is the prefix of `data-ref`, which
is the identity verbatim, so `edition.css` reads what the corpus already carries.
That makes the stylesheet a *third* copy of `ENTITY_CLASSES` — the corpus
header's `prefixDef` set is the second, held by `harness tei header` — so it gets
the same treatment, and `test_edition.py` fails on a class with no rule or with
two. The abstract family is deliberately not `--mark`: that is the apparatus
colour, and an event link drawn in it would read as an editorial mark on the
word.

**The encyclopedia index is a tree over the class**, and then over
`entities.kin_parent` inside it — `part-of:` first, `within:` after, and only
where the parent is in the same class. Following the field across classes would
file the rivers under *place* and leave *water* a list of orphans; such an entry
sits at the top of its own class and its card names the parent. Every class
appears, including the ones nothing is filed under: a list of only the populated
ones would show half the vocabulary while looking complete.

**It is set as the atlas is, a name to a row**: what an entry has is on its card. An entry nobody
has approved stands in its place and says *proposed*, a word's row names what it may mean.

**Both trees have a filter over them** (`_filter.html`, `edition.js`). A row stays where its name,
one of its spellings or what the row says of it has every word typed, anywhere in it; what holds
such a row stays too, grey; the rest goes, what stands under a match included unless it matches.
So `proposed` is the editor's worklist, and `river` on the atlas its rivers. Plain letters do, and
a row found by another spelling says which. The spellings are the omnibar's `/places.json`,
fetched when the field is first gone to.

**And a card carries the same tree, narrowed to one entry** —
`edition_ui.kin_tree`, rendered by `_kin.html` between the property rows and the
forms. The `part-of:` row above it names the parent and can say nothing about the
grandparent or about one sibling, which is the question a bare parent row raises:
a genus card said *Salmonidæ* and left a reader to guess whether the family sat
under anything and what else was in the genus. It is a **spine, not a subtree** —
every ancestor to the top of the class, each holding only the child on the path,
then the entry, then its direct children and no deeper, with what a node holds
below that said as a count. The map tree earns its breadth by being a legend for
a picture; a card that opened onto the whole of *animalia* would bury the entry it
is about, and a branch is one click away on the node that owns it. An entry that
belongs to nothing and holds nothing gets no tree at all, rather than its own
heading back in smaller type.

**Two hierarchies, drawn as one shape.** The card's tree is the encyclopedia's
edge and the pane's is the atlas's (`kin_parent` against `tree_parent`, kept
apart for the reason at `part-of:` above), so a located entry can show both at
once and they will disagree — `people:naukans` under a village on the map and
under `people:yupik` on the card, each right about its own question. They share
`.ent-tree` in `edition.css` and nothing else: the shape, the rails and the fold
are one rule because a reader who has read one of these lists has read the other,
while `.map-tree` in `geomap.css` holds only what a map means — the paint toggle
and the struck-through hidden row. A card's node has no controls, so its name is
the link rather than a toggle with `¶` beside it.

**Two audiences, one renderer, one toggle.** The apparatus is visible by default
— an unratified span is marked, an editorial comment is a flag that opens —
because the people reading this now are auditing it. **Reader view** hides all of
it. Both are the same HTML with a class on `<html>`, set before first paint so it
never flashes, so the audit view cannot drift into showing something the reading
view lacks.

**A comment in the file renders as a flag rather than as nothing.** A question
no ruling has answered yet is the honest state of the page, and an edition that
tidied it away would present unfinished work as finished — the failure this
project is arranged against, appearing at the last possible moment.

**A Tier-1 form is a link too**, into the lexicon — the next section is what it
opens. **Its address is the bare form's** (`addresses.lexicon`), never
`lang:form`: the handle's glyphs come off adjudicated ground truth, and the
lexicon does not key on language, so the same word opens the same card whatever
its ruling says, and a form no ruling has reached yet links all the same.

The discriminator for an unjudged span is **`@index`, not "has no language"**.
`<foreign xml:lang="de">Döring</foreign>` is a foreign span this edition does not
key, and the detector fires on a combining diaeresis exactly as on a Chukchee
form, so "link every lang-less `<foreign>`" would reach ordinary German the
moment one arrived unmarked. `lang` is emitted only where one is known: an empty
`lang=""` is a claim that an element has no language, which is a different and
wrong thing to say about a word nobody has judged yet.

Attestation is whole-element equality, not a substring search: `Qeˊñ` inside
`Qeˊñu` is the boundary the Tier-1 machinery protects everywhere else.

### Linking the handles found a disagreement about what Tier-1 is

Two arms select Tier-1 tokens out of the book's text: `detectors.native_corpus`, which
builds every frequency table, and `context.tier1_terms`, which builds the handles
the generator wraps. They disagreed about Russian.

Pre-1918 Russian sets `й`, which is `и` + U+0306 under NFD, and U+0306 is an
inventory member — so the selection fires on `Чукотскій` exactly as on a Chukchee
form. `native_corpus` excludes it, and the argument is written out in
`detectors.tier2`: in *The Chukchee* Russian is Tier-2, the ASCII policy does not
reach it, and no Cyrillic string is evidence about Bogoras's notation (which
scripts a text holds Tier-2 is its keying rules' `tier2_scripts`).
`tier1_terms` never applied that exclusion.

**It was invisible from both sides.** The corpus arm looked right because the
word was absent from its tables; the generator arm looked right because the word
genuinely does carry an inventory glyph. What made it visible was linking the
handles: the page offered a link into a lexicon that correctly held nothing for
it. `tier2` is public and both arms call it — one rule, two callers, the
shape `entities.match` is held to for the same reason.

### A form broken across a printed line is one handle

`1-033` sets `(Lhê-qoˊya-` at the end of one line and `yo-yêˊᵋḷhɪn).` at the
start of the next. The page and the lexicon both take their words from the one text
(`docs/text.md`), so the form is one handle on the line it starts on, and no half of
it is offered anywhere. **Its hyphen is `rulings/hyphen`'s to settle**: closed
under `close`, whole under `keep`, and as printed where nobody has ruled. Marking the
word native says nothing about the hyphen, which stays recorded as unsettled (the
word's `join` is `tier1`). Until 2026-12-26 an unruled break got no handle at all, and
94 native words stood unmarked on their pages.

### Issues: what is wrong with the page, said on the page

`edition serve` lets the editor say what is wrong where they see it: choose words, or press the ⚑ on
a picture, a card, a leaf or a note of the editor's. An agent says the same with `issue new`.
**An issue is no ruling.** It is a claim about the page, and nothing is built from it; the fix is a
ruling, and accepting an issue writes that one through the code that already does
(`issues.FIXES`). So the two tables stay out of `rulings_db.TABLES`, whose digests every page
carries: one issue filed would otherwise make every page look out of date.

**Words are found again by their letters**, in the book's one text: a line end, a page turn, a
stop or a note's raised number between them does not matter, and of two places the one with more
of the same around it is meant. The script marks them by the same rule, with the browser's own
highlights, so the page's markup stays as the renderer wrote it. An issue whose words are gone is
one to look at again, and only a person or an agent says what became of it.

**Every issue shows the print it is about**, cut from the scan (`issue_looks.py`): the line with a
bar under the words, never over them, since the question is often a single dot. A correction has
the text under the print, word under word, then the text corrected, what differs coloured. A coordinator
with many to ask hands the editor a list of them (`issue edit`), each with the paragraph it stands
in, since a mark that never closes is seen in the sentence and not on the line; the editor takes
out the wrong ones and accepts the rest at once. The list is in the page's address and is no store.

**Agents go over the edition in rounds** (`issue_rounds.py`, `/proofread-edition`), and what
they write is issues, with an `as_printed` ruling for each odd word that is good. What a list over the whole book shows is settled on the list: a link to the
wrong place reads well on its page and stands out among the entry's other links. So the words no
dictionary has, the links, what the lexicon says and the pictures go first, and whoever reads the pages afterwards is
told not to look for those. Wrong punctuation and a missing link are no list's: a search finds
only the mark that breaks a pattern, and whether a name wants a link is the sentence's to say
(the editor, 2026-12-28). What an issue says of the print is read a second time by somebody told
nothing, and nobody settles an issue they filed. A round's own misses are counted by having pages
read in full in a copy that holds no issue.

**The last save is taken back, and an issue or a reply deleted** (`undo.py`, `issues.remove`):
`undo last save…` on the book's list and under a page's issues, `delete…` on each issue, `×` on each
reply; `ruling undo` and `issue delete` in a terminal. Both are the editor's alone. An undo shows
what goes first, and is refused if something was saved since. Every press is one commit
(`rulings_db.one_save`), so an undo takes back all of it, and a save not yet pushed leaves the
history. It stops at an agent's save, and at one that wrote a file as well, a line's reading or a
spelling, which git holds and it would leave half undone. A deletion is a new save: the text stays
in the history, and the number is not used again.

**The public site has none.** The marks, the panel and the buttons come from a script the static
build leaves out, and a build with issues open is the same bytes as one with none
(`test_issues_web.py`).

### The static build is the served output, written down

`harness edition build OUT` writes the reading view as files a static host can
serve under `/jesup/bogoras-chukchee`, the prefix its folders give it (`--base`
overrides). `OUT` is that prefix's directory, so two texts can sit side by side (`harness/web/build.py`; flags in `VERBS.md`). **There is
no second renderer.** The build mounts the same router `edition serve` does,
asks it for each page through a `TestClient`, and writes the bytes it gets.

Three changes to the live view are what make that possible, and all three hold
for the live server too, so the two cannot drift into two URL schemes:

- **One mount prefix, passed as a string.** `edition_ui.BASE` is the default and
  the only definition. Every function that writes a link takes `base`, and the
  routes read it off `app.state`. That is how an app mounted at `/bogoras` gets
  links that agree with its routes. The static files' prefix, `assets`, follows
  the same rule.
- **An address is a file's address.** A card's bare fragment is `/partial/…`, not
  `?partial=1`, because a host ignores the query. An image or a sound carries its
  file's own extension (`/leaf/1-361.png`, `/leaf/1-361/colour.jpg`,
  `/lexicon/…/speech.wav`), because a host types a file by its name.
- **`app.state.static` drops what only a server answers**: the search page and
  the buttons on an entry's card. The omnibar is on both. The map is not among them: it
  is composed in the page, so the build writes `/geo/atlas.json` and every shape
  it names, at the address the file's `files` map records, and no map at all.

**It crawls from the index; the stores do not seed it.** A page's hrefs are
followed, along with the URLs its scripts build out of `data-` attributes.
`build._derived` restates each of those rules beside the script that owns it, so
a script asking for a new URL fails the build until the rule is restated. The
stores are read afterwards, to name what exists and was *not* reached. The
annotations index had no link from anywhere for its whole life, and the first
build is what said so.

A redirect becomes a stub that forwards, keeping its fragment. A locator's
refusal, such as a folio no witness places, is a page, and is written as one.
Two builds of one tree are byte-identical, so a refactor can be checked by
rebuilding and diffing.

**Every file name is in `addresses.SAFE`, or the build refuses it**: lowercase
`[a-z0-9._/-]`, pages and static files alike. Every address is
`harness/addresses.py`'s to write, so a name outside the alphabet is a writer
that went around it, and the gate is what keeps it that way. It replaced two
pieces of machinery that existed only because addresses had not been safe: a
probe for whether the output disk folds case (lowercase names cannot fold into
each other), and a normalizer reconciling `quote` against `encodeURIComponent`
(an address that needs no encoding has one spelling). The result checks out
onto any filesystem and can be packed into an epub as it stands, where EPUB 3.3
forbids a colon in a file name outright.

**A build holds the stores still** (`cache.frozen`). The live view digests every
file it reads on every request, which is right under an editor and was most of
a build's time. A build is one snapshot whatever the cache does, so inside it
each file is read and hashed once. **The crawl is pooled over processes**
(`--jobs`): each breadth-first level fans out to forked workers, which inherit
the parent's warmed corpus caches. The parent takes their results in the order
it handed them out, so the crawl follows links, refuses and writes exactly as
the serial one does. `--jobs 1` is that serial crawl, and the two build the
same bytes.

**A published text has a IIIF manifest**, `manifest.json`, linked from its index, so that a
library's own viewer can open the scans beside its own. `harness/web/iiif.py` makes it out of the
page names, the printed Contents and the header's scan credit. It has no zoom tiles, which would
pass the host's limit on files, and the transcription is not in it yet.

### The public site is those builds under one page

`harness site build OUT` writes `OUT/index.html` and runs that build for each text
whose `project.json` declares `publish`. Going public is a declared act, per text
and tracked, and a text saying nothing stays off: the front page has its name, its picture and how
far it has got, with no link (the editor, 2027-01-01). `harness/web/site.py` holds the rule that decides what
to rebuild, and `VERBS.md` the flags and marks.

**A text's picture is an editor's choice**, so `project.json` declares it, as a
figure and a caption, and nothing picks one by rule. The landing page shows a
downscaled copy linking to the text. In the licence text, `<hi rend="bold">` in the
header is what shows bold, so the header stays the one statement of it.

**A book's progress is a table of bars, a stage a bar and a rank a colour**, the ranks in order; a
part says what it is when pointed at (the editor, 2027-01-01). `VERBS.md`, `site progress`, says what counts. Being scanned is no
stage, since it takes minutes and every book here has been. What the editor found before there was a
tracker is `issues_before` in the manifest, worked out once.

**What the books were made from is said once**, at the foot. Each header keeps its whole statement,
since an EPUB and a PDF print their own; a source two headers word alike is shown once, and one
they word apart twice, so the difference is seen. A scan credit is a `<bibl type="scans">`.

**A rebuild is decided by timestamps, and the rule leans towards rebuilding.** A
false rebuild costs a minute; a false skip publishes a stale page that nothing
marks. So upstream is everything but what is shown to be unread, code included.
`test_every_store_a_build_reads_is_upstream` holds the set against what a build
reads through the cache. `cache.py` rejects mtimes as a cache key because a stale
hit there is silent; here they are tolerable only because a tie rebuilds and
`--force` exists, and the rule's blind spots are listed in `harness/web/site.py`.

**A withdrawn text comes down.** A folder this verb built that no text publishes
now is deleted, since leaving it would keep serving what the manifest took back.

**The index offers the EPUB where the manifest does** (`epub`, `docs/multitext.md`) **and
EPUBCheck can check it.** `serve` makes it when it is first asked for and again when a store
has moved; a static build on a host without EPUBCheck refuses the row, so the site is not
taken for whole. What is in the file is `docs/pipeline.md`'s, "Compilation".

## The prose points at itself, and now the pointing works

The book cross-references constantly — `(Plate XXVII, Fig. 3)`, `(see Plate
XXIII, Fig. 2; also Fig. 177)`, `Fig. 87 represents a knife used for` — and every
one of those names a picture the figure store already holds. `harness/figrefs.py`
finds them and `harness/targets.py` says which, for the reading view
(`web/edition.figref_rows`) and the joined TEI (`tei book`) alike. A resolved reference
becomes `a.fig`, which is the List of Illustrations' own class, so it opens a
stack card through `openFigure` and the behaviour is not written twice.

It points at its own **leaves** and its own **chapters** too — `See p. 15.`,
`Compare pp. 33, 161.`, `See Chapter XII.` — and those go through the folio index
rather than through `gt/fig/`. Four kinds of `<ref>` and one scan; the page is
the one not found on the same terms as the other three, and the section below is
about why.

**How a book prints a reference is that book's rulings, not code**: `rulings/reference_pattern`
holds a regular expression a row, for what opens a reference, what joins a run, what rules
one out, and how another author's work is cited, each with its reason in `note`. `figrefs` and
`citations` run them, and a new book brings its own (`harness/reference_patterns.py` lists the
rows a kind needs). A changed row reaches the pages with `tei generate --all`.

### The mark is in the page, because a link nobody reviews is not an assertion

**`tei generate` writes the reference into the TEI**, as
`<ref type="figure" n="3" cRef="Plate XXVII" resp="#mz">3</ref>` — the same rank,
the same licence and the same re-derivation as an entity link. `validate` scans
each block's own text on every run and checks both directions: a mark the text no
longer supports is an error, and a printed reference carrying no mark is a
worklist line.

A reference found only in the renderer would exist only in served HTML, where
`tei validate` has nothing to say about it, and the failure it can produce is not
a dead link but a *working* one — a number scoped to the wrong plate opens a real
leaf whose caption reads correctly under the wrong picture. The only witness
would be a reader who clicked.

**A reference the print has wrong is a misprint, and its link follows the correction**: the
`<corr>` carries a mark of its own, derived from the text as corrected, and the printed one
in `<sic>` points nowhere. A name put right takes its entry's link in the same way, inside the
`<corr>`. **One whose words are right and mean something else** is a row of
`rulings/reference_here`: `1-358`'s Fig. 525 is Boas's, so the page marks nothing there, and
the *Materials*' `№ 82, note 4` is a footnote on `1-276`, where its commentary has none.
Its `№ 4` on `1-203` is the fourth of the songs the note is on, and no text.

**What is in the page is the scan; what is not is the resolution.** Which
numerals the page prints as a reference is a fact about a string that no store
can invalidate. Which picture each names is a join over `gt/fig/` that a moved
box invalidates at once, and `stores.render` caches on the TEI's bytes alone — so
a `ref/key` written into the page would go on being served after the box moved.
The two halves of `figrefs` fall either side of that line, and the same cut
already governs `<figure>` and `_figures`. **It is a cache boundary and not a
no-script one**: `_hang_pictures` splices both joins into the served page per
request, off `harness/web/templates/edition/_figure.html`. They were assembled
on the client once, and
the pictures were then the one part of the edition a reader without JavaScript
never saw — an adjudicated caption over a blank space.

The authority guard sits with the scan, for the same reason in the other
direction: `tei generate` refuses to mark another author's plate at all, rather
than marking one the edition is bound to decline. `apparatus.authority_names`
is the one home of that lookup — the generator, the validator and the
resolver ask it the same question.

**The guard reads what stands in front of a reference, and that is a real
limit.** `Kroeber’s Fig. 52` is caught — the possessive is the printed evidence
and the store holds the name. `Fig. 525, a, in Boas’s Central Eskimo` is not: the
name comes *after* the number, and nothing in front of it says whose figure it
is. That one is a `<ref>` in the page, and the range guard below is what keeps
it from linking.

**The stack, not the lightbox**, which inverts the rule everywhere else and for
that rule's own reason: a picture goes to the lightbox because it is already on
the page, and a cross-reference is precisely a picture that is *not* here. The
card stays open beside the sentence that sent for it.

### Plate scoping is the whole of the difficulty

**The book restarts figure numbering at 1 on every plate.** So `Fig. 1` names 31
different pictures and the List of Illustrations has to print it plain — but
`Plate XXI, Fig. 1` names exactly one, because the plate scopes it. The prose has
the scope the list does not, and this is a join the list cannot make:
`by_plate` gives the leaf, and the picture is the one on that leaf whose caption
prints that number. Matched against the captions, never counted into a list — a
plate whose caption prints no number resolves to nothing rather than to its
neighbour, which is `in_printed_order`'s discipline one level up.

Scope ends at punctuation, and only punctuation. `Plate XXIII, Fig. 2; also Fig.
177` is two references: the `;` is what says the second is a text figure. Getting
this wrong is not cosmetic — it points a reader at a different leaf, with a
caption that reads correctly under the wrong picture.

**The same `;` also joins, inside one run**, and the two are not in tension: it
separates *members* and ends a *scope*, and what tells them apart is whether a
numeral follows it. `Figs. 44, a¹; 46, a¹; 46, b` (1-171) and `Figs. 188, a, i;
190, b; also Plate XXVIII` (1-334) are runs whose members carry sub-letters, so
the comma is spoken for inside a member and the printer raises the separator a
rank; `; also`, `; see also Fig. 177` and `Fig. 69; b` are not runs, and each
ends where it stops naming numbers. The licence is the figure run's alone — a
semicolon in the roman loop would read `Plate II; I have seen` as two plates,
`I` being a numeral.

The same fact runs the other way for a *bare* number. A plate's figure number
means nothing away from its plate, so it is never cited alone; a bare `Fig. 2` is
therefore the text-figure series, and dropping the plate leaves from `by_number`'s
answer turns ten of the list's unresolvable collisions into links. `Fig. 1` resolves through
`rulings/figure_number` alone, to the fold-out map on `1-037`.

### Another author's plate is not a link

Bogoras cites other people's plates in his footnotes in the same words he uses
for his own, and **`Sauer, Plate XIV` collides with this book's Plate XIV
outright**. Nothing in the reference tells them apart; the name in front of it
does, and `Authorities Quoted` is a store of exactly those names, keyed by a
human. Between the name and the reference only citation furniture may stand — a
comma, a short title, `in`, a page locator, an opening bracket, a reference the
same citation already governs — so a sentence's worth of prose ends the citation
and `Nordenskiöld wintered here. Fig. 88 shows the ship` links normally.

**A second guard stands beside it, and reads the number instead of the
sentence.** `figrefs.outside_the_book` asks whether the book prints a picture of
that number at all: the printed List of Illustrations carries plates I–XXXV and
figures 1–302, each complete with no gap, so `Schrenck, Plate XXXVI` and Boas's
`Fig. 525` are refused whatever the prose around them looks like. The numbers
come from the book's own apparatus and not from `gt/fig/` — taking the range off
the boxes would have made every unkeyed figure foreign. The two are independent
witnesses and both must pass: the first is silent on `Fig. 525`, which names its
author *after* the numeral, and the second is silent on every foreign citation
whose number happens to fall in range. `docs/decisions.md` has the sweep that
found the second one needed, and the seven fabricated links it turned up.

The prose guard is asked in three places on the same terms — `tei generate`
refuses to *mark* another author's plate, `tei validate` re-derives that refusal
as an `#mz` claim, and the reading view refuses to *link* one, so the refusal
does not rest on the generator alone. **The range guard is the resolver's alone** (`harness/targets.py`, for the reading view and `tei book` alike), because what it asks is
not a fact about the string the page prints: which numerals are set as a
reference cannot be invalidated by any store, and whether the book prints a
picture of that number is a join over an amendable List of Illustrations. It
falls on the resolution side of the cut for the reason the whole of `figrefs` is
cut that way.

So the two guards are not measured in one place. Over the generated corpus
after a regeneration: **779 of 794 marks link, 14 refuse because a store
declined, and 1 is outside the book's numbers** — Boas's `Fig. 525`, which names
its author after the numeral and so reaches the reading view for the range guard
to catch. None refuses as another author's, and that is the generator working
rather than the guard idling: the fourteen it would have caught are no longer
marked. Every refusal names what declined and shows it on
hover: a reader has to be able to tell a gap in `gt/fig/` from an edition that
does not link.

**`tei figrefs` is the census**, one row per mark with what became of it, and
`--refused` is the worklist. It goes through the same join the view serves rather
than asking the stores again, because two answers to one question are free to
disagree and to go on disagreeing unnoticed — which is the thing a census is for.
It exists because the seven fabricated links above were found by hand, by five
scripts that did not agree on what to count, after being servable for as long as
the marks existed.

### A page reference proves itself in the scan, because the guard cannot save it

`See p. 15.` is the same act as `Fig. 87` — the book pointing at itself — and it
carries the same mark, `<ref type="page" n="15" resp="#mz">15</ref>`, re-derived
by `validate` on the same terms. What differs is **where the discrimination
happens**, and it had to move.

A plate reference can be scanned permissively and disqualified afterwards,
because `Plate XIV` is the printer's furniture and the name in front of it is the
whole question. A page locator has no furniture at all. `p. 24` is `p. 24`
whoever's page it is, and in these footnotes it is usually not this book's: **268
page locators are printed across the generated corpus and only about a quarter
point here.** The rest close a citation — `Nelson, Fig. 93, p. 271`, `Ibid.,
p. 115`, `See Vol. VI, The Koryak, p. 123`, a `p. 1275` that is Middendorff's.

Handing those to the authority guard was measured rather than assumed, and it
does not hold: **155 of the 268 survive it.** The guard was built for plates,
where the author stands immediately in front; a page locator stands at the *end*
of the citation with `Plate LXXVI, Fig. 1,` in between, and the gap pattern
stops at the first full stop. Widening the gap to admit a figure run recovered
some of it and never all — and the residue is not noise. It is the failure this
whole apparatus is organised against: a mark on `Nelson, …, p. 271` opens leaf
271 **of this book**, under prose that reads perfectly well there, with no error
signal anywhere.

So the *construction* is matched instead of the locator. A cue — `See`,
`Compare`, `cf.` — opening its own clause, optionally `also`, and reaching the
locator with nothing between. That is a sentence pointing at this book, and it is
not a fact about Bogoras: it is how a self-reference is set in any monograph,
which is the part worth having. Anything richer is a citation and prints plain.

**71 marked, and the whole 71 were read against the printed text: no foreign
citation among them.** The cost is about fifteen page references that *are* this
book's and stay unmarked — `See Fig. 110, p. 190`, `Compare the Oˊnmɪlɪn Group,
p. 26` — which is the direction the List of Illustrations already takes on a
collision, and for its reason. An unmarked reference is a line on `validate`'s
worklist. A wrongly marked one is a working link nobody can see is wrong.

Two near-misses fixed the "nothing between" clause and are pinned as tests,
because both print a bare parenthesised locator that a looser rule would have
taken: `1-066`'s *He even asserts (p. 77)*, where the *He* is Maydell and the
sentence before it named his volume; and `1-068`'s *one of the texts published in
my “Chukchee Materials” (p. 52)*, which is Bogoras's other book.

**Resolution is an address, not a join**, which is why the renderer links it
directly to `/folio/{n}` — the route every other folio link in the edition goes
through — instead of building a handle for `figref_rows`. Nothing about it is
invalidated by a moved box, because no box is involved. 70 of the 71 reach a
witnessed folio today; the one that does not, `2-070`'s *Compare p. 339*, lands
on the folio route's own refusal page, which names 337 and 344 as the nearest
leaves that have a witness. That is the same reason there is no `unresolved`
state on `a.pageref` and there is one on `a.figref`: a figure handle can come
back empty, and a folio always leads somewhere.

### A chapter reference is scanned on the plate's terms, not the page's

`See Chapter XII.` is the fourth kind, and it goes back to the permissive scan:
`Chapter` is the printer's furniture, the roman is the handle, and the name in
front of it is once again the whole discriminator. `Compare Bogdanovitch,
Chapter V.` is Bogdanovitch's fifth chapter and `foreign_citation` catches it
standing exactly where it stands in front of a plate. **That is the difference
from a page locator in one sentence:** a plate and a chapter have furniture for a
name to govern, and `p. 24` has none.

19 chapter references printed across the generated corpus, 1 behind an authority,
and **every one of the remaining 18 names a roman `edition/toc.json` holds as a
chapter** — no misses, and no ambiguity to resolve.

Resolution is `/chapter/{roman}`, which looks the id up rather than building it.
`chXII` is the ToC's own spelling and concatenating `ch` with the roman would be
the route asserting the store's key scheme from outside it; the entry whose
`chapter` is that roman at the chapter level is what the store *says*. A roman
the ToC does not hold refuses at serve time rather than at scan time — the
reference is a fact about the printed page and where it points is a fact about a
store that can be incomplete, which is the division `figrefs` is built on
throughout. It inherits the locator's precursor property with it: the link
resolves today wherever a witness places the chapter's first folio, and keeps
resolving unchanged the day that chapter becomes a run with a page of its own —
which is the chapter's name, `/chapter/xii/religious-ideas`.

**The 1900 *Materials* cites its own texts by number**, `№ 57`, and their notes
as `№ 4, прим. 12`: 214 and 36 marks over the generated pages, 2026-12-25. `№` is furniture and the numeral the
handle, on the plate's terms; the numbers run 1–168 across all three Sections
with none repeated, so a numeral names one text, and a note is scoped by the text
before it (`cRef="№ 4"`) because every text numbers its notes from 1. `/text/{n}`
looks the number up in `edition/toc.json` at the run level and redirects to the
run **naming no fragment**, so the note's `#c-12`, the commentary's own anchor,
survives the redirect, here and in the static stub. Where the cited text prints
no note of that number the link still lands on the text: two are Section II
retellings whose notes are footnotes, with no anchor of their own in a run
(№ 49, № 82), and two cite a note the text does not have (`№ 5, прим. 26` on
1-100, `№ 16, прим. 2` on 1-421). The `стр.` that often follows is not
linked, for the reason the `commentary` row gives (`ruling list reference_pattern`).

**A chapter named by its title is deliberately not matched.** `See chapter on
shamanism.` would resolve — `Shamanism` is a level-1 title and nothing else — but
`See chapter on charms.` would have to choose among six entries carrying
*Charms*, of which `Charms and Sacred Objects` is merely the one that happens to
be a chapter. A rule that resolves the first and guesses the second is worse than
one that leaves both as worklist lines, and two attestations do not pay for the
machinery.

### A figure is not a box

16 figures are drawn in two — the print letters them *a* and *b* under one
caption, and `1-123`'s Plate V sets two pictures with one caption and no number
at all. `key` is the first of those boxes and is the figure's identity, which is
right for keying a reading and wrong for showing the thing: every path that built
a card from `key` alone drew the upper picture and silently dropped the lower,
the List of Illustrations' own links included. `figures.crop_keys` is the one
rule now, and `by_number`, `by_plate` and `resolve` all go through it.

## The editor's annotations: notices and supplements

Everything above is either the book or a handle on the book. `edition/annotations/`
is the one store where the editor speaks **as the editor**, and it has two classes
because the two things an editor needs to say want opposite placement:

    notice      retrospective context, or a correction. Renders **above** what it
                attaches to, in front of the reader before they meet the text.
    supplement  further material, mostly on the web. Renders **below**, offered
                after the reader is done.

**The class is the placement.** `annotations.ANNOTATION_CLASSES` maps one to the
other once, so no file and no template can disagree with the directory a file
sits in, and an author cannot put a block in the wrong half of the page by
typing a field. There is deliberately no `placement:` — the same ruling `auto`
makes for an alias, a closed vocabulary whose consequence is derived rather than
restated.

**Attachment is declared on the annotation and never on the target.** One file
carries the whole join, so adding a notice touches no page, no entity and no
`toc.json` entry, and the authored order of `attaches:` survives to become the
"attached to" list on the annotation's own page. The alternative — a `notices:`
field on each of fifteen pages — would state one fact fifteen times and give the
gate fifteen places to find it stale.

A target is namespaced, and there are three: `page:3-060`, `toc:chII.1`,
`entity:people:mongoloids`. One ordered list rather than three fields, because
`check`, `coverage` and every resolver want exactly that list; three fields
would be merged back into it at parse time, which is three spellings of one
structure. The entity form's second colon is harmless — the split is on the
first.

### `status:` gates attachment, not the annotation's own page

A `proposed` annotation is served at its own URL, with its pill, and attaches to
nothing. The asymmetry against the entity store is the point. An entity card is
reached by a click; **a notice is the editor's voice inserted at the top of the
artifact, unasked**, and rendering an unapproved one there would be the edition
asserting something no human signed. Reviewing it before approving is exactly
what the standalone page is for, and a store whose unapproved entries were
unreachable would have no review step at all.

### One picture

`image:`, with `image-source:` and `image-caption:` where it needs them, named as every
picture is ("Pictures"). It stands above the summary, in the block and on the annotation's
own page, for a person or a scene the book does not name, who therefore earns no entry to
hang a picture on.

### The prose points into the links table by alias

A `## links` row is `alias | url | title | note`, and `[[melodiya-1974]]` in the
summary or the long text resolves to it. This is the entity store's own
arrangement — a table of forms, and prose that points into it — applied to URLs,
and it beats both alternatives: a bare table asserts nothing about why a link is
worth an hour, and bare prose links put one URL in two places with nothing
holding them together.

**An alias never holds a colon and `entities.WIKILINK` requires one**, so
`[[people:mongoloids]]` is an entity and `[[melodiya-1974]]` is a link,
decidable by shape with no rule having to guess.

**`edition_ui` needed no change for this, and that is deliberate.**
`inline_html` resolves wikilinks through `_entity_link`, whose whole safety
argument is that its rule set is closed — it knows one store and escapes
everything else. `annotations.expand_links` rewrites the alias into an ordinary
`[title](url)` *before* `gloss_html` sees the text, so the result goes through
the `_LINK` rule and the `LINK_SCHEMES` allowlist that were already there. No
new markup path, and no fourth thing marked safe.

The table earns its place by being checkable, which is what prose links could
not answer. `check` refuses a non-`http(s)` URL, a duplicate alias, a duplicate
URL, a `]` in a title, whitespace or parens in a URL — the last two because
`_LINK` would then fail to match and leave raw brackets in a reader's prose —
and an alias the prose reaches for that no row defines. A row nothing references
is reported and never gated: a shelf may hold more than the summary discusses.

**`[[notice:…]]` is refused**, with a markdown link to
`/edition/annotation/<class>/<slug>` named as the alternative. It looks exactly like an entity reference and
`_entity_link` would render it as a dangling one, silently, in the reader's
prose. Teaching that function a second store is a change of its own.

### A native form in the prose is a link that names its language

`[yɪrkaˊᵋ-laˊul](#lang-ckt)` links the form to its lexicon card, as the same
`tier1 lex` anchor `tei_html` writes for a span in the book. **The mark is
explicit and never detected.** The inventory fires on `rôle` and `Müller` as
readily as on a Chukchi word, so a rule finding forms in an editor's prose would
put claims in it the editor never made. The link text is the form, which is the
lexicon's identity; the target is the language the author asserts it is a word
of. It is an ordinary markdown link, so `_LINK` carries it and no new markup
path exists.

`langs.LANG_LINK` is the one pattern, read by the renderer and both gates. A code
that names no language is printed as written; one that is not native is refused by both
`entity check` (native in no text here) and `annotation check` (not in this one). `annotation check` also
refuses a form `gt/ocr/` does not attest, whose card would be empty — which makes
the link a witness to the copy: a form retyped from the page with one mark
dropped fails here rather than reading correctly to everyone. The entity store
is shared across texts and has no one `gt/ocr/` to ask, so its gate checks the
code only.

### Reaching a section's pages, and the refusal that has to be spoken

A notice on `chII.1` must surface on that section's pages, and there is no
stored page→section map: `state.toc_containing` answers from a **folio**, and
its docstring forbids writing that to a store. So the chain is
`ref → folio → toc ids`, and the middle step can refuse.

**`annotations.for_page` takes the chain and never computes it**, and never
touches the filesystem. If the lookup lived there, an empty list would mean two
things at once — *nothing attaches here*, and *we cannot say whether anything
does*. Only the route holds the folio, so only the route can tell the template
which happened; where it cannot, `page.html` prints a sentence saying so, on the
same ruling the contents panel follows. Guarded by `has_toc_attachments`, so a
corpus holding no section attachment does not grow a banner about a kind of
annotation nobody has written.

`annotation coverage` is the report, and its `unwitnessed` column is **a bound,
not a miss**: without a witnessed folio a leaf cannot be shown to fall inside
the attached section *or* outside it, so the set a section attachment misses is
not computable at all — only its size is. Nothing interpolates a range between
two `page_start`s, either; a notice appearing on a page nothing placed would be
indistinguishable from one appearing on a page that was.

**The headings a leaf marks are the second witness, and the better one.** A
section the page marks is one it holds, folio or none; the Contents fold then
runs over every *other* entry, which gives what is open where the page begins.
Folding over all of them answered only for the folio's last heading — a section
opening and closing on one leaf, or the one the leaf begins in, reached no
annotation.

### Where in the view a block lands

**In the narrowest section of the view it is keyed to, once**: a notice at that
section's top, under its marker, and a supplement at its foot, where the next
heading at its level or above stands (`edition_ui.place_annotations`). Narrowest
is the deepest ToC level the view shows; two at one depth go to the first in the
text. So `supplement:pegtymel`, keyed to chapter XV and to section XV.8, is
printed once in chapter XV, at the end of XV.8. A section the view opens inside
has a foot and no top, so its notice stays above the text. A chapter shown whole
sets its own blocks above the text and below its footnotes, as a page-attached
block is set, and a chapter page places nothing in a neighbour's shared leaf.

The workflow this implies is the right one, and it matches the rest of the
project: **the section attachment is enrichment over an explicit page list**, not
the mechanism relied on. The author names the pages they care about, and
`coverage` says what the section adds on top — for
`notice:physical-anthropology` today, nothing, because both pages `chII.1`
reaches are already named. That is the honest answer and the verb exists to give
it.

## The lexicon, keyed on the form

**Americanist notation is phonetic.** A form's sound follows from the notation by
rule, without anyone knowing what language it is in — which is why `ipa.impute`
takes a form and no language, and why the lexicon stands on ground truth alone.
The book's text holds every adjudicated Tier-1 form with the pages and printed
lines it occurs on, captions included.

**So the identity is the exact surface form, NFD, and carries no language.** Two
things follow, both wanted. A form only becomes `ckt` when a ruling says so, so
an id holding a language would leave every unruled form unaddressable. And
the book sets one word two ways — `Čeˊwɪn` on 1-042, `Čeˊwin` on 1-052, ruled a
real ambiguity in `rulings/as_printed` — where a headword scheme would have
to pick a side, which is exactly what that ruling says not to do. Here they are
two cards, and the dictionary may file one as a spelling of the other.

**Everything on the card is derived on every load**: the imputed pronunciation, the pages
and printed lines from the text, the language and the meaning from their rulings.

**A longer note is a column of the dictionary**, `remark`: what the book could not say,
because it was written in 1904 and the reader is not. It is in the editor's voice, on the
word's card alone (the site's, the joined book's and the EPUB's), and marked unapproved
until the editor says yes to the row. Hardly a word has one, and a word nobody has ruled native has
a card only where it has. It was a store of its own until 2026-12-28, a file a word.

**The population is every attested form not ruled out as not native, and not only the addressable
ones.** That
distinction cost three forms before it was noticed. `lookup.index` buckets what
`handle_key` can spell and files the rest under `unkeyable`, which is right for
an instrument whose product *is* the key and wrong for a lexicon, whose question
is what the corpus contains — and `lookup.py`'s own docstring says why: "a caller
that reports 'not found' without saying so has converted a gap into a corpus-wide
negative." Building the index from the buckets alone did exactly that to `□ña`,
whose first character is a reader's mark for an unread glyph, and to
`Kereˊt-kun’s` / `Kereˊtkun’s`, a Tier-1 stem taking an English possessive in
U+2019. All three are real forms. `unkeyable` now carries the same record a
bucket's form does, so a caller wanting every attested form can union the two
without going back to the corpus, and the index prints `—` in the key column
rather than leaving it blank: the missing address is a limitation of the
instrument, not a gap in the row.

### A form's language is ruled once, by form

Which language a Tier-1 form is in is ruled once, by form, and the page carries
it by construction (`docs/decisions.md`, "The TEI is a join, and collation is not
a pass"). Asked per page it was 2,997 questions on 492 pages (2026-12-17), most
of them forms set once.

**The rulings are the book's**, in the rulings database (`harness ruling`):
`rulings/language` rules a form wherever the book
prints it, and `rulings/language_here` on one line, keyed by the line's ALTO `@ID`, for a form
the book sets in two languages or one only its places can be ruled for. `by` says who
made the row, `ed` or `model:NAME`; `review`, who has read it over, `ed` being the editor's yes. `lang` is a
`langs.py` code; or **several**, space-separated, for a form the book gives as a
word of each (`taˊn˙ñɪtan`, which "both tribes call each other"), which the page
writes as BCP-47's `mul` because `xml:lang` holds one tag; or **`und`**, the
contexts read and the book not settling it — an answer, where no row means
nobody has looked; or `none` for a form that is not foreign at all — `Döring`,
whose diaeresis the detector rightly fires on. The form is the lexicon's own
identity, exact and NFD.

**What a form means is a table of its own**, `rulings/dictionary`, one row a form. `gloss` is
the page's words for the form, copied as printed:
one piece bare (`rich in reindeer`), several with the page's own marks round each
so they stay apart (`“people,” “folk”`), pieces the page gives apart joined by `…`.
It holds a quote only where the quote means the form standing alone: `Keliˊlhu`
is the name of one beast of one legend, so "large beast" is no gloss of it.
`description` is for what `gloss` cannot carry — no gloss, or one that makes no
sense out of its context — in the row-writer's own words and the fewest, as a
dictionary would (the editor, 2026-12-27), from what the page says
round the form: whose self-name, which month, a male name, a root. **Of a person's name it says
only that** (the editor, 2026-12-27), never who bore it: an entity does, where the person has one, and
two books' one name is one word whoever they mean by it. Meanings the book gives
in different places are summed up there, not strung together in `gloss`. Where the gloss
suffices it is blank, except that a Russian gloss takes its English there unless `same_as` gives it,
the editor reading no Russian. A form is **glossed** when either is filled. **A plural, a genitive and the like is filed under
its word with a tag** (`tags`, from `harness/tags.py`; the editor, 2026-12-27), and the page
says the rest, "plural of êˊtɪn (“owner”)", the word's meaning in short with it (`rulings.in_short`), so that
nobody has to go and look. Its own cells then hold only a meaning beyond that. The word is the singular wherever the
book prints one, even where only the plural is explained. **A word another book of the
workspace has names it** (`same_as`, `chukchi:kɪˊtkaw`; the editor, 2026-12-27), and each
book's card shows what the other says (`stores.elsewhere`). It is written on one side only,
the later book's. A tag is about the native form
and the book must show it: neither an ending nor the case of a Russian gloss does. The dog-driving
calls of 1-147 (`Ho`, `Tax`), English words elsewhere, have a meaning here and their
language only in `rulings/language_here`.

**A sound word's description opens with its kind**: `interjection:`,
`onomatopoeia:` or `vocable:`, then what it expresses or imitates, never the scene
it is said in, which the card's passages already show. The kind is a lead word in
the cell, not a column of its own: nothing reads it yet, and a column is earned by
a reader of it. A form lengthened for expression (`Ђууу́к`) is a spelling of the
plain one (`Ђу́к`). A greeting of real words is an interjection with its literal
sense after it: `interjection: "hello"; literally "you came?"`.

**A phrase is a row of several words**, one space apart (`Qoˊrên vaˊɪrg̣ɪn`, "the
Reindeer Being"), and its gloss is the phrase's, so each word keeps only what the
page says of it. **A gloss of several words together is always the whole phrase's**
(the editor, 2026-12-27): Chukchi is polysynthetic, a part of a phrase may be inflected
for its place in it or never stand alone, and so no piece of the translation is a gloss
of one word, however plainly the two line up. No token is a phrase, so the row rules no word's language;
`generate` sets `<phr resp>` round the words wherever a block prints them in that
order, across a line too but never in a caption (TEI takes no `<phr>` in a `<figDesc>`) nor in an interlinear
gloss, which sets each word apart (there the phrase is found by its words standing together,
`tei_text.unmarked_phrases`, and has its entry, its card and its pages all the same), with each word's own `<foreign>` inside, and the rank
re-derives from the row as an erratum's does. `<phr>` carries no `xml:lang`: the
words carry theirs. A word the book uses only inside a phrase says so, "a word of {the phrase}", and nothing
else; a reader is shown that as "in" and a link to the phrase, whose own entry has what it means
(`rulings.described`, which also turns a description's straight marks). `ruling open --kind word` asks about an unglossed phrase row,
found by its words in order over the page's lines, on the line it opens.

**The reading view shows what the dictionary says, as a model's reading.** A form's
card sets its gloss in quotes and its description after, its own where its row
says anything and its word's where not (`rulings.meaning`), tagged `#llm`
at every rank, with the word it is a spelling of and the word's other spellings. A page's link and a phrase's span carry the same line on hover
(`rulings.gloss_line`); the page render is keyed on `rulings/dictionary`, so a change to it
re-renders rather than serving a stale gloss.

**A spelling that is another spelling of a word names it, in the same table.**
`word` is blank on a headword and names the headword on a variant (`Kukuˊlpɪn`
→ `Kukuˊlpin`, the printer's `На́рђынен` → `Ӈа́рђынен`), one step and never a
chain, and the variant is glossed by its word's gloss. It is one word set two ways,
not two words meaning the same (`Leˊutti`, `Naˊs˙kut`). It does not say which
spelling is right: the headword is whichever the book uses most or glosses, and
the editor's ruling that `Čeˊwɪn` / `Čeˊwin` is a real two-way spelling
(`rulings/as_printed`) stands beside it. The gloss pass asks by word, both
spellings' lines under the headword.

**A meaning is `#llm`, whatever its language's row carries.** Nobody proofreads the
meanings row by row, and the rank says so. `ruling add` refuses a gloss
whose words the book's text does not print. That check is a floor: the book printing
the words does not prove they gloss this form, and the pairing stays a reading.

**The gloss pass reads; nothing detects.** A gloss stands before the form or
after it, in parentheses, quotes, an apposition or a sentence ("signifies
literally"), or a paragraph away in a list's heading, and no pattern finds them
all without finding much else. The word agent gives a form's meaning with its
language, and what a page's reader noted, scan open, is put in front of it (`said`).

**Where no ruling stands, the entity store may answer.** An alias already says
what language a name is in; where every claim on a form is approved and names
one language (`entities.alias_langs`), the generator writes it at `#mz`. A
ruling on one line outranks a form's row, and a row outranks an alias.

**The language and the glyphs are two claims, so they are two elements.**

```xml
<foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Uweˊlen</seg></foreign>
```

The outer `@resp` is the language's rank and the element holds no text of its
own; the inner `<seg>` holds the glyphs, `#gt` against `gt/ocr/`. One `@resp`
speaking for both would carry the glyphs' `#gt` onto the language, and a model's
language would read as ratified. It is the shape
`<rs resp="#mz">` already has over a `<foreign>`. A ruling is `#llm` until the editor's yes
(`review`) and `#gt` after, whoever wrote it; an alias's is `#mz`; `validate` re-derives the last
two from
their stores on every run, so a ruling withdrawn or an alias unapproved fails
the page rather than standing.

**The proposals come by form, from a reader that sees every context.**
`ruling open --kind word` lists every word something is left to say of, with each line it stands on
and the dictionary words spelt like it; the word agent (`.claude/agents/word-agent.md`)
takes one batch and puts its rows in with `ruling add`, whole or not at all. The evidence
is the book's — the sentence that names the language, the people the passage is about —
and never a form's shape: deciding from spelling is the firewall's failure one category
over from glyphs. A form the reader cannot decide stays unjudged.

**A round is one dispatch of agents.** `ruling queue` cuts the open questions of some pages
into batches once, and keeps them, so its agents may start at any time; each takes one with
`ruling claim` and answers it whole, a row or a doubt for the editor to every question. **A
coordinator then reads every row**, one by one, handed them with the passages they rest on
(`ruling review`), the doubtful first; nobody reads their own, and no command marks more than
the rows named to it. Rounds on separate matters run side by side, and nothing waits for the
reading: an unread row is on the page meanwhile, at `#llm`, and being read does not raise it.
That is the editor's (`ruling answer`, `ruling doubts`). Rows marked before 2026-12-27 may
have been marked a round at a time, the coordinator having read a sample.
`ruling twice` has a share of the words ruled again blind, which is how many errors the
reading lets past.

### The address, and why it is not the key

A form's card is at `addresses.lexicon(form)`: `/edition/lexicon/kuluci-031cab7e`.
The last eight characters are the first eight hex digits of SHA-256 over the NFD
form; the rest is a **stem**, the form read in ASCII by one table (marks and
modifier letters dropped, `ɪ ᴇ ʟ ᴀ ᴜ ɵ` as `i e l a u o`, Russian romanized, and the 1900
notation's own letters as somebody would type them: `ђ` is `g`, `ӄ` `q`, `ӈ` `n`).
Changing the table renames every address it touches. The route finds the form by
the hash, then requires the whole address to be that form's, so a wrong stem is a
404. Nothing else is an address: not the form, not its handle key, not
`lang:form`.

**It had to be a function of the form alone.** The handle key was the canonical
address once, `/lexicon/Kulu'c^i`, and the page's own links could never use it:
the key is spelled by `config/handle.json`, and `stores.render` caches a page on
its TEI bytes, so a key written into a page would go on being served after the
table changed. The links sent the form instead, percent-encoded to twice its
length, and the site held both. A hash of the form is in those bytes. So is the
stem, which is why its table is code and not the keying config. The key stays
what it is good for: a typeable handle that `reading lookup` finds a form by, shown
beside each row of the index.

**Collisions are measured, not assumed.** Over the attested population a stem may
be shared by several forms (`keˊlet`, `Keˊlet`, `KEˊLET`) and no two forms
share a hash; `test_addresses` counts both. Eight digits keep a collision anywhere
in the population near 0.03%, which is the bar because the lookup is by hash
alone. If one ever appears, the index refuses to load
(`stores.lexicon_addresses`) and the build refuses the page: one card never opens
for another's address. The population is every form the book's text attests and no ruling says is
not native, every form a page in `tei/` sets, every phrase a page sets, as a `<phr>` or where it can set none, and
`rulings/dictionary` has a row for (`stores.phrases`), and every form whose `rulings/dictionary` row has a
`remark`, so every form the
reading view links has a card.

**A phrase's card** has its meaning, its ruling's language, its pages, its printed lines (both,
where it is broken over two) and its words, each linked. A word's card links the phrases it is
in. A phrase is no row of the index and not in the omnibar: it is reached from its words.

**The key is unusable as a filename**, and that is not a contradiction: URLs
are case-sensitive and filesystems are not reliably. The key yields **pairs
differing only in case** — `Ai'wan` and `ai'wan` — which a case-insensitive
filesystem collapses to one file, and **keys containing `:`**, the portability trap `entities.py` says the
class-as-directory layout exists to avoid. Worse, the obvious check cannot see
it: "the heading's form re-keys to the filename" passes on *both* of a colliding
pair while only one file can exist.

### The index is a glossary, grouped by language, unruled forms included

`/lexicon` is a word to a row (`edition._glossary`): the word, what it means in short
(`rulings.in_short`: the English, whichever cell has it), and under it its other spellings, its
plural and the like, as the dictionary files them, which have no row of their own. Two that differ
in a capital are one row where they are said to mean the same, or only one of them is said to mean
anything. A word that is only ever part of a phrase says which, with a link where the phrase has a card; one the dictionary says nothing of,
and an entry has for a name, leads to the entry, or to the disambiguation where several claim it,
as it does on a page. In the order of plain letters (`addresses.sort_key`), a long language divided
by them, with the encyclopedia's filter over it. How a form is typed is in its tooltip and how
often it is printed is not said.

What it lists is every form the text's glyphs give away and every one a page sets as native that
they do not (`inuk`); a suffix with its hyphen; no misprint a page corrects.

A heading for each of the book's native languages that has a word. **A word of several is under
*multiple languages* and says which**, by the rulings on the form and on single lines together
(`rulings.languages_of`), whichever of them a page's one tag could hold; a call that is no one
language's says none. *Unassigned* holds the words nobody has said the language of, which would
otherwise be hidden; `ruling open --kind word` is their worklist.

## The pronunciation on that card, and why it may be there

The card also carries `/uːweːleːn/` and a speaker. Both are **imputed**, labelled
so, and the label is the load-bearing part.

**The firewall is not what this answers to.** `harness/ipa.py` reads no scan and
proposes no glyph identity: it is a rule table applied to a form a human already
keyed and ratified, so nothing here can adopt a reading or promote one. What it
answers to is the other governing concern — fluent nonsense — because IPA *looks*
like a finding. Hence: the pill says imputed on every card, a character with no
row makes the whole form `partial`, its IPA withheld and the character named
rather than skipped or carried across, and the
speaker's tooltip says outright that espeak is reading the phonemes with no
Chukchi voice behind it. The sketch is two guesses deep and says which two.

**The table has three grades and one abstention rule.** `myth` is Bogoras's own
account of his notation in the front matter to *Chukchee Mythology* (1910),
described by the man who devised it — vowel and consonant grids on folio 3, a
gloss per sort on folio 4. `key` is the p. 10 key, already binding apparatus
here, and it supplies the unmarked ASCII sorts that account does not reach (`c`
is English *sh*, `j` is French *jour*, `x` is *Bach*) plus the seventh member of
the palatalization series. Where a source gives two values — `ʟ` is ɬʲ ≈ ɬ — the
**first** is emitted and the row is reported `hedged`; choosing per row by which
value looked better would be judgement dressed as a table. `read` is a sort the
p. 10 key only *describes* — `ë` "like *a* in *make*", `ṛ` "velar", `ḷ` by where the
tongue goes — with this edition's symbol for the description (the editor, 2026-12-30:
the gaps are filled). `š` alone has **no row**: the key's "like German *z*" is not what
its one word, `Poša`, Russian *пошёл*, can sound like. Same for U+0027, which is both
the spirant and the pause mark and which `keying_spec.md` says not to propose. What the
alphabet page says of these, and of `!`, is `ipa.SIGNS`, and no word is said by it.

**The two grades are not two spellings of one notation**, which this said and
`ipa.py` said with it. Mythology's is the *reduced* notation of a text volume:
p. 10 has `g x x˙ š c j ë ḷ ṛ` and the six-member spirant series, none of which
Mythology carries, and p. 10 has four laterals where Mythology has three. `myth`
means Bogoras described this sort, not that this volume sets it.

### Reconciled against the modern phonology

`ipa.MODERN` maps each sort to what current descriptions call the same sound
(/m n ŋ/, /p t t͡ʃ k q ʔ/, /β s ɣ ɬ/, /ɻ j/; /i u e₁ e₂ o a ə/ under
dominant/recessive harmony). **A second table and not a column, because the two
disagree systematically** — over length on nearly every form, over a whole
palatalization series, and over every voiced obstruent — and folding them
together would make one of them invisible. It is a witness about *value* with no
standing over the printed key about *glyph identity*, which is what the firewall
governs; it is a tertiary source; and Bogoras recorded c. 1900 speech across
dialects it does not separate, so a contrast he heard that it does not list is
not thereby his error. Several of his contrasts are one phoneme — three rhotics to
/ɻ/, the laterals to /ɬ/, `v` and `w` to /β/, `g g̣ h x` to /ɣ/. Where the descriptions
do not say which, the letters of the words that he and the dictionary of 1957 both print
decide (186 pairs, 2026-12-30): `h` is г in 26 places of 26, `l` л in 83 of 83, `ɵ` о in
5 of 5. Its empties are findings rather than gaps, and `ipa.NOT_TODAY` says in a word or
two what each is: no native voiced obstruents, so `b d ǰ j` are loanword sorts, and `ḷ`
and `ṛ` are in Koryak and Eskimo words alone.

**Length is kept where the two part hardest.** Bogoras says a, e, i, u are
"always long" and every one of them is emitted with `ː` — 567 of 606 attested
forms — where modern descriptions give Chukchi no phonemic length. The ruling is
that this table renders what Bogoras said his letters sound like; `MODERN` is
where the other reading is written down.

**Six things the audit against those three pages changed**, each of which had
been a plausible-looking row: plain `g` had no row at all, so every form
carrying one came back partial — `g̣iˊrgol` resolved its dotted g and choked on
the bare one two letters later; `g̣`'s `ɡ` alternative is withdrawn, since there
are no native voiced stops and ɡ is the value that belonged to the missing `g`;
ᴀ ᴇ ɪ are one vowel, ə, where they had been rendered three ways on a joint
gloss; `ᵉi` keeps the laryngeal Mythology says it *always* has and takes its
prominence on the closing element, as `keying_spec.md` §2.5 already said; `oi`
is ɔi̯, matching the same table's own `o`; and `ʟ`'s hedge was inverted — the
modern lateral led as the afterthought. `h` is aspiration on the preceding
segment rather than a segment (editor's ruling), which is what "used after č, t,
l" describes and where 74 of its 108 corpus occurrences sit.

Stress is dropped: U+02CA follows the stressed vowel where IPA's `ˈ` precedes the
stressed *syllable*, and placing it needs syllabification. It still earns its
keep on the way out — `au` is one diphthong and `aˊu` is two vowels, because
longest match sees the mark standing between them.

**Nearly every native form resolves completely** (`edition ipa --all` counts them;
1,520 of 1,559 on 2026-12-26, before the sorts that are only described had rows). Those
that do not are a worklist, not noise.

Two losses on the way to the speaker are worth naming, since neither is a gap in
the rule table: the connector hyphen and the short `ĭ` have no `speech.TABLE`
row, so 193 and 4 forms respectively reach espeak with a symbol dropped. The
hyphen is silent anyway; `ĭ` is not.

**The audio's phoneme table carries its own witness.** `harness/speech.py` is the
Moll reader's `tts.py` with a new table, and the one thing added to it is that
each row records *what espeak read that mnemonic back as*, measured in a frame,
with the test comparing the table against the installed binary rather than against
a symbol someone hoped it matched. The Moll pass found `gruut-ipa`'s truncation by
timing the audio, which is a symptom; asking espeak to say what it thinks a string
is shows the missing segments outright. It caught two rows here — a bare `r`
becomes the English approximant ɹ before any vowel, and `r^` renders while
swallowing whatever follows — and one sandhi, an English linking ɹ inserted
between a schwa and a following vowel, which five `-qäi`/`-qäu` forms hit and a
zero-length pause suppresses.

Speech needs **no Python dependency** — it shells out to the system `espeak-ng`,
which `edition serve` probes once at startup and reports on its banner. Without
it the speaker buttons disable themselves on the first press and everything else
works; that is a supported state, not a broken one.

**A form's sound lives under its card**, at `addresses.speech(form)`
(`/edition/lexicon/kuluci-031cab7e/speech.wav`). The route resolves the form as
the card does and speaks the IPA the card shows, so there is a sound only for a
form the lexicon holds, and none was ever named by its phonemes, a file name of
combining marks. Nothing from the URL reaches a command line: the phoneme string
handed to espeak is assembled only from table values.

**Crops are computed, never cut.** A figure or a line is the whole page raster,
scaled and offset inside a clipping box, in percentages (`tei_html.crop_style`).
The browser fetches one image per page however many crops the stack holds, and
nothing on disk has to be kept in step with the ALTO. Learned from the Moll
dictionary's reader in `scratch/`, which had a pixel-scaled version first and
lost the right-hand end of every crop to a panel that was never the assumed
width.

**It writes `edition/entities/`, and the click is the human act** — the `zones edit`
precedent, not a new licence: a loopback server, a tracked store, git as the
witness. Approving in the browser is the same act as `entity approve --commit`,
done where the evidence is. Every write runs `entity check` on the result and
**rolls back** one that would leave the store incoherent, because every `@ref` in
the corpus resolves against it and a broken store breaks pages nobody is looking
at.

## The atlas

`/atlas` draws the entries that are somewhere on the earth, each inside what holds it.

### The store: `edition/geo/`, compiled and tracked

Its sources are outside the repository: 24 watershed delineations, a world language atlas
(Asher 2007) and Natural Earth's coastline. `tools/build_geo.py` compiles them, and what it
compiles is tracked, since a clone could not. `edition/geo/SOURCES.md` is written by hand and
is a **precondition of the build**. Asher is CC BY 4.0, so its citation stands in the corpus
header's rights statement as well. The basins come from Global Watersheds over MERIT-Hydro,
**CC BY-NC 4.0 or ODbL 1.0**, and which of the two this edition takes is a human's decision,
open in `SOURCES.md`.

Each river network keeps its top two Strahler orders, simplified at 0.01°; base layers are
simplified ten times harder. **The antimeridian is settled in the build**: each shape is
clipped against a box either side of 180°, the western part shifted by +360 and the two
joined, so everything after it lives in one continuous window, `[60, 420)`, where more than 180
is west of the meridian. **The build never closes a shape up**: Asher's Chukchi area stops at
180°, with East Cape outside it, and is drawn so.

### Locating an entity: `tools/gazetteer.py`

- **`propose` reports and writes nothing.** It asks Wikidata and GeoNames for the entry's name
  and spellings, in both scripts, and tests each candidate: is it in the window, inside the
  shape of the nearest `within:` that has one, described as the entry's class is (GeoNames'
  feature code, or a word of Wikidata's description, which ranks and never drops), and, for
  an entry already located, how many kilometres from its own point.
- **`fill` derives `geo:` from an authored `link: wikidata:Q…` and nothing else.** The human's
  act is choosing the identity. Over a located entry it is an audit: `+` would write, `~` would
  replace, `=` compared only.
- **`--pairs`** prints the candidates the entry's own coordinate bears out, within `--near`
  kilometres and of its class, as `identify.py set --from` takes them. An entry with no point
  has no second witness, and is worked by a human from the report.

Names are folded by two rules, the 1918 spelling reform and the generic term (`Bukhta
Tkachen` for `Tkachen Bay`, a stripped name of at least four letters). Bogoras's romanization
against a modern one (`Gishiga`, `Gizhiginskaya`) is not folded: a human adds the modern name
as a spelling. A small run asks Wikidata's prefix search too and a sweep only SPARQL's exact
match, and the report says which ran. It is a script and no command because Wikidata is live
and the harness reads only what is committed.

### Identifying an entity: `tools/identify.py`

The same for `taxon:`, `person:`, `people:`, `institution:`, `source:`, `being:` and `event:`,
which have no geometry to check. `propose` reports, a human adopts, `set` writes `link:
wikidata:Q…` and derives `link: wikipedia:…` from that item; `fill` reads the item off an
article a human linked already.

**Every class carries a type gate**, since a name match is no identification: a `person:` must
be a human, a `people:` a people, an `institution:` an organisation, a `source:` a written
work, and a `taxon:` is matched on its scientific name (`P225`) and never a label. The entry's
name is asked first and alone; a row reached by a spelling prints `[alias]`, one by the prefix
search `[search]`. A `source:` is asked for by its title in `edition/authorities.json`.
`animal:` is not searched: a herder's reindeer is in no database.

### Pictures

**One way to name a picture, wherever one stands**: a book's cover (`image` in
`project.json`), a chapter's head (`edition/chapter_images.json`, by ToC id), an entry, an
annotation. Three fields with the same names in all four, a line each in an entry or an
annotation and a key each in the JSON:

| `image` | is | `image-source` | `image-caption` |
|---|---|---|---|
| `fig:chukchi-2-181/007` | a figure of a book here: its page, and its box's number there | — | the book's own, unless given |
| `leaf:chukchi-2-181` | a whole leaf | — | required |
| `file:edition/images/x.jpg` | a file kept here, under the text or the workspace | required, a URL | required: its credit |
| `commons:Title.jpg` | a file on Wikimedia Commons | — | optional, before the credit the ledger gives |

What is shown always says where it is from: a kept file links its source; a figure or a leaf
the page of the book it is on, in that book's own edition if it is another; a Commons file its
author, licence and page. A figure is the touched-up one of `edition/fig-img/` where there is
one, and stands upright by the turn its box records, which no record repeats. `entity check`
and `annotation check` refuse a figure no box is drawn for; `site build` refuses a cover with
no picture behind it. `harness/pictures.py` is the whole of it.

**What a picture shows, for a reader who cannot see it, is `rulings/picture_text`'s**
(`docs/apparatus.md`), by the same name, and is the `alt` wherever the picture stands. With no
row a figure says its caption and an entry's picture the entry's name. **It is never set on the
page**: the lightbox shows the caption, or for a figure with none its `data-name`, "Figure 3". A
card that a reference opens has the figure's label there still, over its caption. An entry's map
says what it is and what that is in, by rule (`entities.map_text`).

### Pictures from Commons: `tools/entity_images.py`

A `taxon:`, `person:`, `people:`, `place:`, `land:`, `water:`, `river:` or `sky:` entry that
names no picture shows its Wikidata item's, **hotlinked from Wikimedia Commons**, as every
`commons:` picture is.
`edition/entity-images.json` is the ledger of what the offline card cannot fetch: the file, its
thumbnail's address and size, its sha1, and its author, licence and page. The scope, the
licences and the gate are `harness/pictures.py`'s.

**Which picture is a rule, and the card says so**: the P18 of the Wikidata item the entry
links, a preferred claim before a normal one, the first among equals. It is `#mz`, captioned
"via Wikidata". An editor's own choice is the entry's `image:` ("The file").

**The ledger is keyed by item and file title, never by entity**, so a rename touches nothing in
it. Titles are stored NFD and asked for as NFC.

**Five licence families and no others**: public domain, CC0, CC BY, CC BY-SA, and "Copyrighted
free use", which a caption naming the author and linking the licence is known to satisfy. A
refused file is reported and left off. `entity check` tests every row by the same pattern, so
it catches a row edited by hand and nothing more.

**`--only taxon:ursus`**, as often as wanted, asks about those entries and leaves the rest of the
ledger as it is; without it every entry is asked about again.

**A failed lookup keeps the row it had**: `+` new, `~` changed, `-` dropped, `=` unchanged, `!`
failed. What no check here can see is a file changed on Commons since the last run.

**An EPUB cannot hotlink**, so `--keep` fetches each Commons picture shown, 500 px wide, into
the workspace's `cache/commons/`, which git ignores.

### One location field, and its three kinds of member

`geo:` is repeatable, and the field is the union of its members, told apart by spelling:

| written | is | resolved by |
|---|---|---|
| `64.4051 -172.2409` | a point | `geo.point_box` |
| `langarea:chuk1273` | a shape in `edition/geo/` | `geo.shape` |
| `place:naukan` | another entity, whose extent this one takes | `geo.extent_of` |

**A human writes it**: that a name Bogoras wrote in 1904 is a polygon a modern service returned
is an assertion about the world. A shape's kind is never an entity class, which is what makes
the third kind readable. `entity check` gates that a member resolves; everything geometric is
`geo verify`'s, and reports. Two entries may point at one shape. An entry that reaches a shape
through another's `geo:` does not claim it, so `unclaimed` stays honest.

**Three relations, three fields**: `within:` is what terrestrial thing holds this one,
`part-of:` what it belongs to, a `geo:` member whose extent it takes. A people that lives in one
village is not `within:` the village.

`entity locate` writes `geo:` and `frame:`. A bound is either drawn by a source, or the entry
has a point and its description says so. What this edition infers is said in the entry and not
in `edition/geo/`: `people:chukchi` is Asher's area with `base:chukotka-east-of-meridian`, land
that asserts nothing about speech, and joining them is the entry's word.

### What `geo verify` can witness

A basin delineated from a tributary's outlet lies in its trunk's by construction, so `within:`
on a `river:` can be checked against the shapes. **It names the pair, never a culprit.** Above
50,000 km² the delineator uses a coarser model of the land and says so in its file, so a true
tributary may measure 0.70 inside its parent: the floor stands between the relations the book
bears out (0.68–0.82) and those with nothing to do with each other (0.00–0.11).

### The map: one SVG, no tiles, ever

The shapes are the content, so there is no map library and no tile fetch: one `<svg>`, composed
in the page by `geomap.js`, equidistant cylindrical with a standard parallel for each map, so
that a declared frame is what gets drawn. A `viewBox` takes its frame's aspect, the longer side
1000 units. The outline of an entry whose `geo:` names a watershed is dark red, since a divide
is not a river.

**An entry with no shape is framed by its members, and the map says so**: no source holds a
boundary for Chukotka, and a frame is a viewport and no claim. **A node draws what lies beneath
it**, back to front: sea, land, members, the containers' outlines, the subject, its rivers;
its members are the nearest descendants that have a shape. Its extent always includes them,
even where it has a point of its own. An entry with nothing to draw says so, and
`edition/geo/index.json` records as `absent`, with the reason, what is known to have none.

### The tree

`/atlas` is the forest of `entities.tree_parent`, **scoped to located subtrees**: a root is an
entry with no such parent that has somewhere to put on a map, itself or below it. It is grouped
by class, since the peoples overlay the land and are no rung of it. The encyclopedia's index
nests by `entities.kin_parent`, `part-of:` first and then `within:`, and **only inside a
class**, so the rivers stay together; the atlas nests across classes.

### What is still open

The service that delineated the watersheds is not named in the files it returned. Tracing a
shape by hand over the book's own maps is not built.
