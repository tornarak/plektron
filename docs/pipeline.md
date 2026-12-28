# The pipeline

The process, stage by stage, as it should be; what is not built yet is in
`docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`. The per-pass rules live
in the skills. Under the table is the design reasoning behind the stages that are built. A
text whose PDFs carry their own OCR layer enters at stage 3's result by `harness lines import`
instead; that, and everything else a second text added, is `docs/multitext.md`'s.

Each stage reads what the stages above it made; 5, 6 and 7 are the one loop. The commands of
each are its own groups, in the same order in `harness --help` and `harness/VERBS.md`, and
each stage below opens with what to run: **by hand**, for a person with no model, and **with
agents**, for a session that sends them out. Either can take any page from the other, and a
person's word stands over an agent's. "Look again"
says what a change to that stage's result puts in doubt.

| stage | needs | makes | takes for granted | the editor | look again |
|---|---|---|---|---|---|
| 1. Cut the scans | the PDFs, the manifest | a raster a page, the photographs apart | type is a black-and-white layer; 300 dpi, or the manifest says | the manifest | everything |
| 2. Leaves | rasters | each leaf's kind; boxes for pictures and captions; caption text; the raster with pictures painted out | pictures are rectangles; a caption is below or beside its picture | any leaf by hand; what two readers call a leaf differently, a photograph nobody boxed | 3 to 5 on that page |
| 3. Lines | painted rasters | line boxes with fixed ids; a rough reading | lines run straight across; the recognizer knows no notation | nothing | **every decision on that page**: they are keyed by line |
| 4. Zones | painted rasters, lines | labelled bands | seven labels are enough; the page looks like *The Chukchee*'s, the only book the model has seen | corrects them, or lets them stand unreviewed | paragraphs, notes, block decisions |
| 5. Reading | 2 to 4, the scan, a second witness if there is one | each line as printed, and beside it what only the page can tell: a misprint, a spelling that is meant, what the page says of a word | the notation is written down, every letter with a key | answers the lines two readers left in doubt; any new letter | every decision that saw the line |
| 6. The text | 5, and every decision in 7 that bears on how it reads | one text a book, and its keys | notes are at the foot under raised marks; the page number is in the running title | hyphens nothing settles; misprints | 7 to 10 where a word changed |
| 7. Rulings | 6, the scan | rows: languages, meanings, which entity a name is, bands, page joins | native forms can be told by their notation; the languages are on our list | ratifies, or leaves proposed | 6 for its page and the pages beside it; for a word decided everywhere, each page that has it |
| 8. Entries | 6 and 7 | an entry for each person, place, people, creature and work the book names; a note on a word; a notice over a passage | a spelling means one thing wherever it stands, unless its entry says otherwise | ratifies each | 7 where a name now has two owners; 9 on every page that has it |
| 9. The page | 6, 7 and 8 | the TEI, by rule | nothing new: it only joins | nothing | 10 and 11 |
| 10. English | 9, if the book is not in English | the translation, block by block | the block is the unit | reads it, or leaves it marked as a model's | 11 |
| 11. The edition | 8, 9 and 10 | the reading view, the book in one file, the public site | nothing new: it only shows | reads it | nothing |

**5, 6 and 7 go round.** The words of an accepted page are what the next reader looks up,
and what is settled about a word is shown to them. A page join, a hyphen, a misprint, a run-over note, a band or a
language can change how the text reads, and the text is what the next decision is made on.
The text is built by rule, so going round costs a rebuild and no reading.

Training a model is beside the stages, not one of them (`harness train`, the `/train-…`
skills). So are the commands that serve any stage: `corpus state`, which says how far each
page has got and what to run next, `find`, `views`, `agents` and `verbs`.

**Between stages:** some pages are opened beside the scan, by the stage's own rules in
`/take-on-a-volume`. **For a new book, "takes for granted" is the checklist**: each entry is
tested on a few unlike pages before the stage is run, and what fails is written in the
book's `volume.md`. A stage whose assumption fails is changed, not worked around on pages.

## The stages

### 1. Cut the scans

**By rule, the same either way**: `scans extract --commit`, then `scans check`, and look at a
few pages from each part. Nothing in it is a judgement. `docs/rasters.md`.

### 2. Leaves

**By hand** `leaf edit`: the whole book as a contact sheet, each leaf's kind a key, its
pictures and captions drawn on it. **With agents** `/read-leaves`: `leaf queue`, `leaf accept`,
`leaf twice`; `leaf doubts` is what is left, and `leaf answer` or the same screen settles it.

Either may do the whole book, or part of it. Agents' boxes
and captions stand unreviewed; a leaf leaves the text when two of them, or the editor, say it
is not text (`docs/decisions.md`, "A leaf leaves the text on two witnesses, and no question
holds a page").

### 3. Lines

**The machine first**: `lines predict`, with `zones predict` beside it. Then its lines and its
zones are put right together, since the fault that needs a line cut is seen while zoning.
**By hand** in `zones edit`, on its line track (`w`): add one it missed, give one a new box,
split one run across two columns, put them in the order they are read, or say a mark is no
type. **With agents** the zone reviewers do it in the same look (`/review-zones`). One line at a
time, at any stage: `lines add`, `split`, `move`, `box`, `omit`, `--by ed` or `--by model:NAME`.
On a page of checked text, only the editor's go in. `lines gaps` lists print in no line.

**Lines + recognition, one pass** — `harness lines predict` → `mz/ocr/`. `blla`
finds baselines off `scans/w-figs-blotted/`, the same raster `zones predict`
reads, so artwork raises no baselines; **its regions are discarded and nothing
replaces them.** The page is written as bare lines — one unlabelled block,
lines in geometric order — and a line's `zone` is derived by containment
against `gt/zones/` on every read (`lines.page_lines`), which is how it
surfaces in `harness lines list` and reaches the generated page. A stored
label goes stale on the first re-cut (`docs/decisions.md`, "The views were a
second name for one store"). Document order is geometric in this store, the
machine's guess at reading order; a `gt/ocr/` page's order is its reading
order, checked with its text (`docs/decisions.md`, "A checked page's order is
its file's").

**Nothing is lost to the blot**, and that is a property of how it paints rather
than a cost accepted: it fills the *declared* figure box and not a pixel more,
the pad having been rejected precisely because body text sits hard against an
inset figure on `1-283`. Figure captions do go, and should — they live in
`gt/fig/` on the block that captions them, and are not body text.

**It also paints the source's own photograph rects**, from
`data/pdf_images.json`, and that buys two things the old blot argued for
instead of having. A human box stopping a few pixels inside a photograph used
to leave a rim of antialiased halftone at its edge; the rect is the
photograph's exact extent as the scanner recorded it, so the region is blank by
construction. And what remains after painting is the bitonal master's two
values plus white, so the tree converts to mode `1` losslessly and **every one
of the 829 trainable pages has the same colour depth**. The old rule — keep the
source mode, or depth correlates with "has a figure" — was managing exactly the
confound this removes. The 3 RGB pages have no master, carry a leaf kind, and
reach no trainer. 18 MB for the tree, against 726 MB of rasters before the rebuild.

The human boxes stay authoritative: 21 keyed pictures are line work the scanner
left in the master and have no rect, and every caption is type and has none.
The manifest supplements the store; it does not replace it.

**A store keeps every line the page sets; a consumer filters by zone label.**
That rule has been derived three times from scratch — for `mz/ocr/`, for
`reading context`'s `ocr_lines`, and for the reading proposal — so it is stated
here once. **Which side a thing is on is decided by what it writes, not by what it
looks like**: `reading accept` *writes* a page's text, so a proposal
is a store path and keys the apparatus like everything else. One that omitted it could not
go in anyway, since `accept` refuses a page with a line unread.

So `refs.APPARATUS_ZONES` — running title, quire marks, and the old
vocabulary's numbering zone — leave the **generated page, not the store**. The
filter sits at the consumer rather than at `lines predict` because those zones
**carry the printed folio**, and the folio is where page numbering enters the
project; dropping it at write time would take the OCR's only record of it and
cost a re-run of the page. An *unlabelled* block is kept, since a store may
label none and treating blank as apparatus would empty the page for every leaf
of it.

They leave **`ocr_lines`** as well, and for a sharper reason than the page's:
that list is the set of `@facs` pointer targets, and a running head, a folio or
a signature line is never in the TEI body, so citing one is a mistake by
construction. A **caption** is different and stays — it is dropped from the
page's prose only, because the project already holds a human reading of it on
the FigDesc block in `gt/fig/`, and it remains legitimately citable.

**They leave the page's prose and arrive as `running_title`**, carrying
`{text, folio, folio_from, bracketed, lines}` — restructured rather than
discarded, and the source of `<pb n>`. That folio is the **second witness** to
`expected_folio`, which is a prediction from the preceding transcribed page and
knows nothing about this one; the two disagreeing is the signal, and a second
witness this cheap is what the governing principle asks for.

**The book prints the number in three places and the corpus spells them in two
vocabularies**, so it is looked for in order of confidence: the head line of an
ordinary page; then a **bracketed** number at the *foot* of a chapter opening,
which is `QuireMarksZone` in the current scheme (`1-151` reads `[115]` at vpos
3231 of a 3897 px page, and its TEI gives `<pb n="115"/>`); then
`NumberingZone`, the full-SegmOnto zone `gt/ocr/` descends from, last because it
names a store's spelling rather than a place on the page — it appears at the
head on `1-048` and at the foot on `1-151`. `folio_from` records which answered.
Nothing is repaired: `2S` for `28` leaves `folio` null and stays in `text`.

Recognition is stock CATMuS — a witness to line geometry and English and to
nothing else (it reads 0% of the inventory; the measurement and its
substitution table live with the passes that use it). The `Processing` block
names both models and both sha256s — two of them, one per act, because the
segmenter and the recognizer are different models and collapsing the pair
would lose whichever a reader was not asking about. `harness/provenance.py`
is the one writer behind every `mz/` store's block, and `corpus provenance`
is the census over them.

**A line `blla` finds outside every zone is kept, not dropped**, its `zone` empty.
Artwork produces these and they are visible junk; a dropped line is invisible, and
that asymmetry is the whole reason for the rule. Many on an ordinary text page
means the artwork was mis-zoned or a zone is missing — the same finding `zones
check --ink` reaches from the other side.

### 4. Zones

**By hand** `zones edit`: with no page named it opens on what is asked, or, with nothing asked,
on the pages nobody has finished; saving a page makes all of it the editor's. **With agents**
`/review-zones`: `zones queue`, `zones accept`, `zones twice`; `zones doubts` is what is left.
A doubt is answered on the page, or by `zones answer`, which makes that one thing the editor's
and leaves the rest an agent's; a question that came up all over the book is answered once
(`zones settle`), and its rule is written where the next reviewer reads it.

**Zoning** — this project's own segmenter (`harness zones predict` →
`mz/zones/`), corrected in the editor into `gt/zones/`, or by review agents, lines and
all, into `llm/zones/` (`zones accept`, `/review-zones`). **These
regions carry semantic value**, which is the difference from the old pipeline: a
small set of declared types, a vertical partition of a measured column. The LADaS regions
they replaced had none and existed only to impose a reading order.

### 5. Reading

**By hand** `reading edit PP-NNN`, every line beside its cut of the scan, from the recognizer's
draft or from any later state of it; a page finished there is checked text, in `gt/ocr/`.
**With agents** `/rebuild-groundtruth`, or the text's own reader; the contract is the reading
agent's:

1. A reader types each line as printed (`reading set`), mistakes included, and notes beside it
   what only the page can tell. `reading check` asks about a new form a letter or a mark away
   from a known one.
2. A second agent, told nothing, reads the words the first kept or doubts
   (`reading blind`).
3. `reading accept` puts the page in the text at `#llm`, its judgements in the rulings.
4. `reading twice` has a share of the pages read again from nothing, for the error rate.
5. What is left is the editor's: `reading edit` puts each question beside its cut of the scan,
   and `reading doubts` lists them plainly. A line answered becomes `#ed`, and no other.

Nobody need go through a page. The reasoning is
`docs/superpowers/specs/2026-12-27-reading-and-rulings-design.md`.

### 6. The text

**By rule, the same either way**: it is built from the lines each time it is read. `text show`
is a page of it, `text grep` searches every book's, `text check` is its gate. `docs/text.md`.

### 7. Rulings

**By hand** `ruling edit`: every open question of the pages named, one after another.
**With agents** `/rule-pages`: `ruling queue`, `ruling review`, `ruling twice`, over the lists
`ruling open` makes; `ruling doubts` is what is left, and `ruling answer` or the same screen
settles it.

What a page's reader settles lands with the page. What the text alone settles is two agents'
work, the layout agent's and the word agent's, every row read over by a coordinator.

**Rulings and structure patches** — what no rule decides, answered once in a
store keyed by what it judges and joined by `tei generate` on every run
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass").
Nobody edits a page. An edit to a generated page would go stale at the next
upstream change; a ruling keyed by what it judges outlives regeneration by
construction. The judgements and their keys (formats in `harness/rulings.py`):
- a form's language: the form, `rulings/language`, with `rulings/language_here` for
  one line that sets it otherwise and `rulings/compound` for a compound half in English
  (`ruling open --kind compound`); `ruling open --kind word` lists the words no row answers. What each
  means is `rulings/dictionary`. All of these, and all below but the patches, are the
  rulings database's (`harness ruling`);
- a line-end hyphen the corpus cannot decide, or a break with no hyphen
  printed: the word, `rulings/hyphen`;
- foot-text with no marker: its first line's `@ID`, `rulings/note_runover`;
- a gap between pages the two witnesses do not settle: the page after it,
  `rulings/page_join` (`ruling open --kind page_join`, `ruling answer page_join`); the ink witness is measured
  into `data/opens.json` as a page is saved in `zones edit` or taken in by `zones accept`
  (`zones opens` measures a whole book again);
- what a `MainZone-Other` band is: its first and last line `@ID`,
  `rulings/band` (`ruling open --kind band`);
- an entity hit no alias may link: page, line `@ID` and form,
  `rulings/entity_link` (below);
- a misprint, and two lines set the wrong way round: `rulings/misprint` and
  `rulings/line_swap` (`ruling answer misprint`, `ruling answer line_swap`), the editor's;
- a figure its caption does not number: its box, `rulings/figure_number`;
- a reference that means something its words do not say, a footnote or another work's
  picture: the page and the reference, `rulings/reference_here`;
- a spelling that looks like a slip and is not: line and form, or the form alone for the
  whole book, `rulings/as_printed`;
- how the book prints a reference to itself or to another's work: the kind and which part
  of it, `rulings/reference_pattern`, a regular expression a row.

**Keyed by line, never by zone.** A line's ALTO `@ID` is minted at
segmentation and no act renumbers or deletes one — an unwanted line is kept
empty, an added one gets its own id — so a ruling keyed by it outlives every
edit but one to the thing it judged. Zone ids are re-minted on every save,
deliberately, so a band ruling keys on the band's end lines, and re-cutting
the band orphans it, as it should. Not chosen: zone ids carried through every
save, or a label refinement in `gt/zones/`, whose vocabulary is the
segmenter's training target.

**An anchor decides whether a ruling applies; `seen` decides when someone
looks.** A row whose anchor no longer resolves applies to nothing, and its
question returns to the page. `ruling check` lists such rows, and fails on the
kinds that would answer differently rather than ask again. A block ruling or a
patch also records `seen`, a hash of its band, and is listed when the band has
moved since.

**Rank is the row's.** A model's row enters at `proposed`, names its producer
in `by`, and renders `#llm`; a human ratifies (`ruling answer`), and the
page renders `#gt`, which `tei validate` re-derives from the store. The
language rows are the word agent's, which writes them with `ruling add`, and
stand at `#llm` with no row-by-row ratifying (`docs/decisions.md`, "A model's
language ruling stands").

**Structure no kind name carries is a patch.** A table, a list with headings
inside it, verse or a dialogue is one TEI file per band in `tei/patches/`: a
model reads the band's shape off the scan, and the generator lays its own
marked-up text into it, refusing a patch whose text is not the band's — so a
patch adds structure and cannot change a word (`ruling patch`; the contract is
`.claude/agents/structure-patcher.md`). A table is a reading, not a rule (the
editor's ruling, 2026-12-18): `1-147`'s dog-call table has cells running over
three lines and segmenter lines merging up to four cells, which a model
rebuilds off the scan where a grid rule would first need a dozen line splits.

**No pass reads every page.** A defect no comment prompts — a Tier-1 form
that is a name, a figure reference scoped to the wrong plate, an English OCR
slip — is found only by a worklist built for it (`docs/decisions.md`, the same
entry).

### 8. Entries

**By hand** `entity new`, then the gloss in any editor, `entity alias` and `entity locate`;
`lexicon new` for a note on a word, `annotation new` for one over a passage. **With agents**
`/curate-entities`, the same commands. Either way an entry is `proposed` until the editor
ratifies it (`entity ratify`, or its card in the reading view). `entity check`,
`lexicon check` and `annotation check` are the gates; `geo verify` reports a shape that does
not fit its entry.

**Annotation** — a store the generator consults, not a pass over finished
TEI. `edition/entities/` holds one markdown record per entity; `tei generate`
links the unambiguous forms by rule at `#mz`, a form several ratified entries
claim links to its disambiguation card, and a hit no alias may license stays a
candidate comment until a `rulings/entity_link` row answers it — an entry,
linked at the row's rank, or `none`.

**The store is the unit of work, not the page.** `harness lexicon misses
--common` ranks the tokens no English lexicon accounts for across every OCR'd
page — a candidate list drawn from ground truth alone, and the reason the
entity store suppresses `lexicon_miss` and nothing else. `entity new` scaffolds at `proposed`, `entity occurrences` finds the rest
of a form once one instance is understood, `entity alias` and `entity locate`
fill the record, and `entity check` gates the lot. `#mz` links are re-derived
from `edition/entities/` on every `tei generate`, so an alias written today
reaches every page, retroactively and without re-reading one. It also sets the
failure mode — a careless alias propagates just as widely, which is what
`auto: no` and `licensed: false` are for, and why a proposal is inert until a
human ratifies it.

**What a form means** is its row in `rulings/dictionary`, at `#llm`: the word
agent's (`.claude/agents/word-agent.md`), with its language.
`edition/lexicon/` holds the forms an editor has noted.

What is not built is the **published indices** — the toponym gazetteer, the
species list, the D-PLACE linkage — which are derivable from the stores plus
the generated TEI and want an ordering nothing has yet chosen. `docs/edition.md`
owns the store and the rule; `bd list -l entities` is what is left.

### 9. The page

**By rule, the same either way**: `tei generate`, then `tei validate`. Nobody edits a page:
what is wrong with one is put right in the stage that said it, and the page is built again.

**Generation** — `harness tei generate` → `tei/`, by rule and no model.
Paragraph boundaries come from the keyed `MainZone-P`/`MainZone-Continued`
labels and from nothing else, and **the stage reads no raster at all** — its
output is a pure function of the tracked stores, so a fresh clone reproduces it.
`zones.paragraph_starts` measures first-line indents off the scan and once cut a
keyed band it read as holding two, which let a speck of dirt in `1-160`'s gutter
add 20 paragraphs the keying never had; commenting instead of cutting failed the
same way, since every finding it makes is answered by editing `gt/zones/`. It is
a gate on the zone store now (`harness zones paragraphs`, ruled in
`gt/zones/_para_exempt.json`); `<pb n>` from
the running title's folio; apparatus zones and caption lines dropped;
`MarginTextZone-Notes` split at its printed markers and each note anchored at
the matching marker in the prose; figures emitted as `<figure n><figDesc>`
where their boxes sit; every ratified `tier1_terms` hit wrapped in `<foreign>`
under its ruled language, or left a handle (`@index`) where none is ruled; and
every store of stage 7 joined. The
generator builds a page only where `gt/ocr/` holds it, or `llm/ocr/` where the text
publishes its readings unreviewed.

**No adjudicated fact is derived twice.** Reading where paragraphs begin off the
raster, on pages whose `gt/zones/` records exactly that, keyed by a human, is a
second derivation that can disagree with the first; nothing downstream can tell
which is right, and the disagreement is invisible because both look like prose.

**A `Continued` band joins the paragraph above it.** Obvious from the label and
wrong here for a long time: both labels mapped to `p` and each band emitted its
own block, so a paragraph the printer ran across a band boundary came out broken
mid-sentence. The store had said so all along, which is this stage's whole
premise, applied to itself.

Most `Continued` bands are the *first* body band on their page — a paragraph
running over from the page before — and those still open a `<p>` here, because
there is nothing above them on this page to join. Rejoining across the page
boundary is the seam's (`@part`).

**What the printer marked is a rule; what a reader must decide is not**, and
the footnotes are where that line moved. Splitting the apparatus at its
superscripts and anchoring each note at the same character in the body are both
character identity — the compositor set both marks and the recognizer read
both — so the generator does them, and the reading view gets one clickable
marker instead of a single `<note>` carrying three notes' text. A marker printed
twice is two references to one note. A note whose head carries no marker is the one
it asks about: the recognizer dropped the marker, or the text runs over from the
page before (`rulings/note_runover`).

**Figures are placed by geometry, and the placement is final.** The box's
position is real evidence and puts the figure on the right part of the right
page; where the prose says "(Fig. 87, a)" is a *link*, written by `figrefs` and
resolved when the page is served, so neither fact has to be traded for the
other and no figure carries a comment asking to be moved. A figure whose box
falls inside a paragraph comes out at the *head* of it rather than splitting
it — which would undo what `MainZone-Continued` records. Note that
`context._figures_on_page` withholds geometry from the *model* on purpose and
this stage keeps it: a rule may use what a model may not, because a rule cannot
be persuaded by what it sees.

**What it will not do is the other half.** Headings, tables, verse and captions
all land in `MainZone-Other`, whose `rank: null` says the store declines to tell
them apart; language is a judgement no inventory-mark detector can make. Where
no ruling answers one, the page carries a comment naming the question, rebuilt
with the page, and the set of those comments is stage 7's worklist.

### 10. English

**With agents** `/translate-materials`. **By hand** there is no screen yet: a draft is a file,
`review/PP-NNN/translation.json`, written off `translation units` and installed by
`translation put`. `translation note` puts the editor's own note in it.

**Translation** — the 1900 *Materials* only, Russian into English.
`translation units` cuts a page's TEI into blocks keyed by digest, the
`translator` agent drafts each page with its native forms named by key,
`translation put` gates the draft and installs it in `edition/translations/` at `#llm`, and `translation pending` is the worklist (`/translate-materials`).
`docs/multitext.md`, "The English translation", owns it.

### 11. The edition

**By rule, the same either way**: `edition serve` to read it, `tei book` for the one file,
`site build` for the public site.

**Compilation** — `harness tei book` joins a text's pages into one TEI document,
`tei/book.xml` (derived, ignored), and the site serves the same as `/STEM.xml`. The
**reading view** is the other surface: `harness edition serve` renders `tei/` in two
columns with the entities, notes and scan crops beside it, and `harness edition build`
writes the same routes out as a static site. The **EPUB**, `harness edition epub`, is
made from the joined document and served as `/STEM.epub`; print is TBD.

What the join does (`harness/tei_book.py`):

- **What a page turn cut is whole**, by the pages' own `@part` and `@next`, with the
  `<pb>` where the page turned, inside a cut word where it cut one (`break="no"`). What
  stood between the halves, a plate's leaf or a figure, stands there. Halves that do not
  meet are left as the pages have them and listed.
- **The Contents nests the divisions**, and a heading is said once: the page's own lines,
  else the run-in `<label>`, else the Contents' title at `type="supplied"`.
- **Everything a reference can point at has an id, and the reference names it.** The page
  files keep only what the print says (`docs/edition.md`, "What is in the page is the
  scan; what is not is the resolution"); `harness/targets.py` resolves it, for the reading
  view and for this file, and `test_tei_book.py` holds the two to one answer.
- **Footnotes stand at the end of the division a text is read in**, each with its page; one
  that ran over is one note.
- **Each entity named has a record** in `<standOff>`, with what it rests on: what a place
  is within, what a contested word may mean. It names the picture its card shows on the
  site, with what is owed for it, and the map drawn of it, each at its own rank.
- **The printed lists stand on their own leaves**, set out of their stores: each illustration
  pointing at its picture and its page, each work of Authorities Quoted as the page prints
  it and pointing at its entry, which has its title in full, and page 10's alphabet key.
- **Each native word points at its lexicon entry** in `<back>` (`@corresp`): what the site's
  card says of it, each part at its own rank (`harness/word_cards.py`).
- **The editor's notices and supplements stand in `<back>`**, each once and whole; the
  division, page or record one attaches to points at it (`@ana`). Ratified ones only, as on
  the site. Nothing of the editor's is set inside Bogoras's text.

Not in it: the *Materials*' English, and what a word means in another book.

What the EPUB does with it (`harness/epub/`), for a text whose `project.json` says `epub`:

- **It is made of the joined document**, the picture files it names and the cover, and of
  no store: what the EPUB should say goes in the TEI first.
- **EPUBCheck is the gate.** A file it faults is not written, and none is where it is not
  installed: `$EPUBCHECK` names its jar, which needs Java, or `epubcheck` is on the path.
- **Nothing is lost in silence.** An element with no rule is refused by name, and so are a
  link that would not land and a picture that is not there.
- **A file a chapter**, its footnotes at its end with a way back to each mark, its printed
  page numbers where they fall and in the page list, its notices and supplements in brief
  where they attach. Then each notice and supplement whole, on a page of its own; the
  encyclopedia, an entry with its picture and its map; the lexicon; an index of places.
- **It carries the bytes**, being read with no network. A picture the site takes from
  Wikimedia Commons is a copy in `jesup/cache/commons/`, which git ignores:
  `tools/entity_images.py --keep` fetches those not there yet. The maps are painted as the
  site's previews are, which needs Node and a Chromium.
- **A link's colour says what it leads to**, in the values of the site's light theme.
- **A rank shows where it is `#llm`**, as on the site, and an imputed pronunciation says so.
- **The same stores at one commit make the same bytes.** Its date is the last commit's.
- **Charis SIL is embedded whole**, for the letters a reader's own faces lack. The few Greek
  letters of an etymology are not in it and fall to the reader's.

## Final Product

1. **Original Scan Page** - `scans/chukchi-PP-NNN.png`
2. **Figures, geometry and caption together** - `gt/fig/chukchi-PP-NNN.xml`. ALTO containing only `GraphicZone` and `GraphicZone-FigDesc` blocks, as **bounding boxes**, each FigDesc carrying its caption as one `String` per printed line. Written by `harness leaf edit`, boxes and text both; `zones edit`'s figure track (`b`) moves the same boxes. Checked by `harness leaf check`. It never holds an empty file: a leaf the editor says has no picture is listed in `gt/fig/_none.lst`. `docs/apparatus.md` is the track's record.
3. **What was said of *The Chukchee*'s captions** - `review/captions/`: the second reading its captions were ruled on, and the rulings. Kept as the record; the text is `gt/fig/`'s, which has been corrected since.
4. **OCR transcript** - `gt/ocr/chukchi-PP-NNN.xml` where a human has been through
   the page, `mz/ocr/` otherwise, and every reader names which. Bare lines in one
   unlabelled block; the zone a line sits in is `gt/zones/`'s to say and
   `page_lines`' to derive. There is no view over the pair: a reader handed one
   could not see the rank of what it held. `tei generate` reads `gt/ocr/`, or
   `llm/ocr/` where the page stands on an accepted reading (`reading accept`), never `mz/ocr/`, and the structure patcher's guard hook refuses it the raw
   ALTO: the text a patch is checked against is the generator's.
5. **TEI** - `tei/chukchi-PP-NNN.xml`. The edition's page: `tei generate`'s join of
   `gt/` and every ruling store, rebuilt on every run, derived and gitignored, and
   edited by nobody. It records its producer in `<appInfo>`, with the generator's
   version; the page is its own freshness witness, rebuilt and compared byte for
   byte on every run. `harness tei ledger` folds the pages into the per-ref seam ledger;
   the seam (`@part`) is the generator's, from the two witnesses where they agree
   and `rulings/page_join` where they do not.
6. ???
7. PROFIT!
