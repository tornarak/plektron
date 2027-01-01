# The pipeline

The process, stage by stage, as it should be; what is not built yet is in
`docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`. The per-pass rules live
in the skills. Under the table is the design reasoning behind the stages that are built. A
text whose PDFs carry their own OCR layer enters at stage 4's result by `harness lines import`
instead; that, and everything else a second text added, is `docs/multitext.md`'s.

Each stage reads what the stages above it made; 6, 7 and 8 are the one loop. The commands of
each are its own groups, in the same order in `harness --help` and `harness/VERBS.md`, and
each stage below opens with what to run: **by hand**, for a person with no model, and **with
agents**, for a session that sends them out. Either can take any page from the other, and a
person's word stands over an agent's. "Look again"
says what a change to that stage's result puts in doubt.

| stage | needs | makes | takes for granted | the editor | look again |
|---|---|---|---|---|---|
| 1. Cut the scans | the PDFs, the manifest | a raster a page, the photographs apart | type is a black-and-white layer; 300 dpi, or the manifest says | the manifest | everything |
| 2. Leaves | rasters | each leaf's kind; boxes for pictures and captions; caption text; the raster with pictures painted out | pictures are rectangles; a caption is below or beside its picture | any leaf by hand; what two readers call a leaf differently, a photograph nobody boxed | 4 to 6 on that page |
| 3. Apparatus | the scans, and from 2 which leaves are apparatus | what the book prints about itself: its Contents, list of illustrations, works cited, alphabet key | the lists are right about the book; one Contents covers it | rules each letter; what two readers make differently; approves each list | 2 where the list of illustrations has a picture no leaf does; 6, 10 and 11 where the Contents changed; 9 where a work did |
| 4. Lines | painted rasters | line boxes with fixed ids; a rough reading | lines run straight across; the recognizer knows no notation | nothing | **every decision on that page**: they are keyed by line |
| 5. Zones | painted rasters, lines | labelled bands | seven labels are enough; the page looks like *The Chukchee*'s, the only book the model has seen | corrects them, or lets them stand unreviewed | paragraphs, notes, block decisions |
| 6. Reading | 2 to 5, the scan, a second witness if there is one | each line as printed, and beside it what only the page can tell: a misprint, a spelling that is meant, what the page says of a word | the notation is written down, every letter with a key | answers the lines two readers left in doubt; any new letter | every decision that saw the line |
| 7. The text | 6, and every decision in 8 that bears on how it reads | one text a book, and its keys | notes are at the foot under raised marks; the page number is in the running title | hyphens nothing settles; misprints | 8 to 11 where a word changed |
| 8. Rulings | 7, the scan | rows: languages, meanings, which entity a name is, bands, page joins | native forms can be told by their notation; the languages are on our list | ratifies, or leaves proposed | 7 for its page and the pages beside it; for a word decided everywhere, each page that has it |
| 9. Entries | 7 and 8 | an entry for each person, place, people, creature and work the book names; a note on a word; a notice over a passage | a spelling means one thing wherever it stands, unless its entry says otherwise | ratifies each | 8 where a name now has two owners; 10 on every page that has it |
| 10. The page | 7, 8 and 9 | the TEI, by rule | nothing new: it only joins | nothing | 11 and 12 |
| 11. English | 10, if the book is not in English | the translation, block by block | the block is the unit | reads it, or leaves it marked as a model's | 12 |
| 12. The edition | 9, 10 and 11 | the reading view, the book in one file, the public site | nothing new: it only shows | reads it | nothing |

**6, 7 and 8 go round.** The words of an accepted page are what the next reader looks up,
and what is settled about a word is shown to them. A page join, a hyphen, a misprint, a run-over note, a band or a
language can change how the text reads, and the text is what the next decision is made on.
The text is built by rule, so going round costs a rebuild and no reading.

Training a model is beside the stages, not one of them (`harness train`, the `/train-…`
skills). So are the commands that serve any stage: `corpus state`, which says how far each
page has got and what to run next, `views`, `agents` and `verbs`.

**Between stages:** some pages are opened beside the scan, by the stage's own rules in
`/take-on-a-volume`. **For a new book, "takes for granted" is the checklist**: each entry is
tested on a few unlike pages before the stage is run, and what fails is written in the
book's `volume.md`. A stage whose assumption fails is changed, not worked around on pages.

## The stages

### 1. Cut the scans

**By rule, the same either way**: `scans extract --all --rasters DIR`, `scans swap DIR --commit`,
then `scans check --all`, and look at a
few pages from each part. Nothing in it is a judgement. A DjVu is made into a PDF of its own layers
first, `scans import-djvu`. `docs/rasters.md`.

### 2. Leaves

**By hand** `leaf edit`: the whole book as a contact sheet, each leaf's kind a key, its
pictures and captions drawn on it. **With agents** `/read-leaves`: `leaf queue`, `leaf accept`,
`leaf twice`; `leaf doubts` is what is left, and `leaf answer` or the same screen settles it.

Either may do the whole book, or part of it. Agents' boxes
and captions stand unreviewed; a leaf leaves the text when two of them, or the editor, say it
is not text (`docs/decisions.md`, "A leaf leaves the text on two witnesses, and no question
holds a page").

### 3. Apparatus

**With agents** `/read-apparatus`: `apparatus queue` deals a list to two readers at once, neither
seeing the other or any answer, and `apparatus accept` puts it in, a model's until `apparatus
approve`; `apparatus doubts` is what the two make differently. **By hand** each list is keyed into its
own file under `edition/`, off the leaf; a screen for it is not built (plektron-v3i).

**Which character stands for a printed letter is the editor's**, whoever read the key: `apparatus
letters` shows each beside the scan, and until all are ruled `reading queue` deals out no page.

It needs the scans and which leaves are apparatus, so it can be done as soon as 2 is and beside 4
and 5. Reading is the first to use it.

- **The alphabet key** is what the notation is written down from (`edition/alphabet.json`;
  `config/keying.json`, with `config/handle.json` for a letter that needs a key).
- **The Contents** says where a reader is in the book, which lines are headings, what runs across
  a page turn, and which pages make one tale to translate (`edition/toc.json`).
- **The list of illustrations** says how many pictures 2 should have found
  (`edition/loi.json`).
- **The works cited** are what a citation links to, and each is an entry
  (`edition/authorities.json`).
- **Which leaves each list stands on** is declared in `edition/runs.json`, and `apparatus runs` is
  the gate.

It is no part of 2: that asks the same few things of every leaf, and this reads a few leaves
closely for something true of the whole book. **Two lists come later**: who told each tale stands
at the end of each, so it is read out of the text (`edition/informants.json`, `apparatus
informants`), and the picture that stands for a chapter is the edition's.
`docs/apparatus.md` owns the stores.

### 4. Lines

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

### 5. Zones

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

**Either pass of agents may be DeepSeek's** (`agents batch zones`, `agents batch reading`), which takes the
same queue under the same contract and guard for cents a page, and leaves what it did not finish for
Claude's. What it reads is checked by something that did not read it: zones by where the lines stand
(`zones indents`) and a look at each page changed, readings by a third reader of each place they part
from the draft (`reading settle`). How: `/review-zones` and `/rebuild-groundtruth`.

### 6. Reading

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

By either road, `lines strokes` then lists the dashes and stress marks the scan has and the text
lacks, and `lines reread` the words that a recognizer trained on the book reads otherwise.

### 7. The text

**By rule, the same either way**: it is built from the lines each time it is read. `text show`
is a page of it, `text grep` searches every book's, `text check` is its gate. `docs/text.md`.

### 8. Rulings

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
  `rulings/band` (`ruling open --kind band`). A quotation of several paragraphs is parted by
  rule: where a line opens with “ and is set in from the lines on both sides
  (`generate._quoted_paragraphs`);
- an entity hit no alias may link: page, line `@ID` and form,
  `rulings/entity_link` (below);
- a misprint, and two lines set the wrong way round: `rulings/misprint` and
  `rulings/line_swap` (`ruling answer misprint`, `ruling answer line_swap`), a reader's at `#llm` or
  the editor's; a native word's correction, the editor's alone;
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
marked-up text into it, refusing a patch whose text is not the band's, but for a
line corrected since inside one cell — so a
patch adds structure and cannot change a word (`ruling patch`; the contract is
`.claude/agents/structure-patcher.md`). A table is a reading, not a rule (the
editor's ruling, 2026-12-18): `1-147`'s dog-call table has cells running over
three lines and segmenter lines merging up to four cells, which a model
rebuilds off the scan where a grid rule would first need a dozen line splits.

**No pass reads every page.** A defect no comment prompts — a Tier-1 form
that is a name, a figure reference scoped to the wrong plate, an English OCR
slip — is found only by a worklist built for it (`docs/decisions.md`, the same
entry).

### 9. Entries

**It starts from the words**: what the dictionary says a name is decides which entry it has.

**By hand**

- `ruling edit --kind no_entry` shows each name no entry covers with every line it stands on,
  to be given one that is there, a new one, or none; `--kind which_entry` the lines whose name
  could mean several.
- An entry is changed, moved, approved or deleted in the form on its card (`edition serve`).
- `annotation new` is a note over a passage.

**With agents** `/curate-entities`: `ruling queue --agent entry` deals out the same questions,
`entity add` files what an agent makes of its batch, all of it or nothing, and `ruling review`
hands every entry, spelling and answer to a coordinator.

**Either way** a model's entry links at once, at `#llm`, until the editor approves it (`entity
approve`, or its card). `tei generate` puts the links on the page: by rule where a spelling
means one entry, to a card where several approved entries have it, and by a ruling where only
the line says (`docs/edition.md`, "When a rule may link a form, and when it must ask"). So a
spelling added today reaches every page without one being read again, and a careless one
propagates just as widely.

**Then** `entity check` and `annotation check` are the gates; `entity open` counts what the
entries lack: approval, a second reader, a description, a position. A position is `entity
locate`'s, off `tools/gazetteer.py`; a picture `tools/entity_images.py`'s.

**Not built**: the published indices, of places and of species, and the link to D-PLACE.

### 10. The page

**By rule, the same either way**: `tei generate`. It builds each page from the text, the
zones and the rulings, says which lines changed, and checks what it built; each finding
names the step it is put right in. `tei validate` checks pages without building them.
Nobody edits a page: what is wrong with one is put right in the step that said it, and the
page is built again.

**The page is a function of the tracked stores and reads no raster**, so a clone builds the
same bytes. What each part of a page is made from is a table in `harness/VERBS.md`, `tei
generate`; how the rules came to be as they are is `docs/decisions.md`, "What the page's
rules were measured on".

**What the printer marked is a rule; what a reader must decide is not.** A paragraph begins
where a zone's label says, a note where its raised figure stands, a heading where the
Contents and the page agree. What no rule can say — whether a block is a heading or a
table, what language a word is — is a ruling's, and until there is one the page carries a
comment naming the question (`ruling open`).

**No adjudicated fact is derived twice.** Reading where paragraphs begin off the scan, on
pages whose zones record exactly that, would be a second answer nothing downstream could
weigh against the first. `zones paragraphs` asks that of the zones, before the page.

### 11. English

**With agents** `/translate`: `translator` agents put whole tales into English, `english-editor`
agents then edit each as an English text, and a coordinator reads every edited tale beside its
old wording. **By hand** `translation edit`: every block beside its scan and its source, to
translate, reword, mark or say is right; `translation mark` and `word`, and `ruling note`, do one
such thing from the command line.

`translation open` is the worklist, by kind: what has no English, what its source has since left
behind, a name not marked, a doubt. A block is keyed by its source's letters, and each says who
made it, who edited it and who read that over; all of it is `#llm`. How a book should sound is its
`config/translating.md`, and the English of a word that comes back through it a row of the
dictionary. `docs/multitext.md`, "The English translation", owns the design.

### 12. The edition

**By rule, the same either way**: `edition serve` to read it, `tei book` for the one file,
`site build` for the public site.

**Compilation** — `harness tei book` joins a text's pages into one TEI document,
`tei/book.xml` (derived, ignored), and the site serves the same as `/STEM.xml`. The
**reading view** is the other surface: `harness edition serve` renders `tei/` in two
columns with the entities, notes and scan crops beside it, and `harness edition build`
writes the same routes out as a static site. The **EPUB**, `harness edition epub`, is
made from the joined document and served as `/STEM.epub`, or as `/STEM-en.epub`,
`/STEM-ru.epub` and `/STEM-ru-en.epub`; the **PDF**, `harness edition pdf`, is made from it
and the scans, and is not served.

**Faults found on the finished page** are issues (`edition.md`, "Issues"): filed where they are
seen in `edition serve`, or with `issue new`, and accepted or dismissed there or with
`issue answer`. Agents file them in rounds, lists over the book first and then its pages
(`/proofread-edition`). The public site shows none.

What the join does (`harness/tei_book.py`):

- **What a page turn cut is whole**, by the pages' own `@part` and `@next`, with the
  `<pb>` where the page turned, inside a cut word where it cut one (`break="no"`). What
  stood between the halves, a plate's leaf or a figure, stands there. Halves that do not
  meet are left as the pages have them and listed.
- **The Contents nests the divisions**, and a heading is said once: the page's own lines,
  else the run-in `<label>`, else the Contents' title at `type="supplied"`. A chapter's that
  its page keeps only for the footnote on it is worded as the Contents have it.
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
  it, the rule for an author just named as `———`, and pointing at its entry, which has its
  title in full, and page 10's alphabet key, with the edition's two IPA values beside each
  sign (`harness/ipa.py`, `#mz`). The leaves' own marks stand in the lists, the Contents'
  too, each division opening on its first.
- **Each native word points at its lexicon entry** in `<back>` (`@corresp`): what the site's
  card says of it, each part at its own rank (`harness/word_cards.py`).
  **So does a phrase**, whose entry names its words; in a translation or the editor's prose,
  where no page marks one, it is found by its words standing together (`#mz`).
- **The editor's notices and supplements stand in `<back>`**, each once and whole; the
  division, page or record one attaches to points at it (`@ana`). Ratified ones only, as on
  the site.
- **A translation stands beside what it translates** (`harness/tei_english.py`): in each
  paragraph, heading, note and cell, after its own words, a `<seg type="translation"
  xml:lang="en" resp="#llm">` for each paragraph of the English. A paragraph the page turn
  cut is one in both, an `<anchor type="turn">` saying where in the English. Its names and
  native words point where the book's own do. A block with none has `@rend="untranslated"`
  and is listed.
- **A short note stands in the block it is on**, saying whose it is: `<note
  type="translator" resp="#llm">` in the English, and the editor's, `type="editorial"
  resp="#ed"`, approved ones only.

Not in it: what a word means in another book.

What the EPUB does with it (`harness/epub/`); a site offers the file where the text's `project.json` says `epub`:

- **It is made of the joined document**, the picture files it names and the cover, and of
  no store: what the EPUB should say goes in the TEI first.
- **A text that keeps a translation has three** (`make.texts`): its English, its own words,
  and the two together. Each is a copy of the one joined book with a language taken out, or
  neither (`tei_english.one`), so they say the same thing. Which pages name a thing is the
  book's own words' to say in all three. In the English one a misprint is noted only on a
  native word, since the English was made from the correction.
- **EPUBCheck is the gate.** A file it faults is not written, and none is where it is not
  installed: `$EPUBCHECK` names its jar, which needs Java, or `epubcheck` is on the path.
- **The editor's essays have the book's curly quotation marks** (`xhtml.curl`), though their
  files are keyed with straight ones.
- **Nothing is lost in silence.** An element with no rule is refused by name, and so are a
  link that would not land and a picture that is not there.
- **A phrase with an entry is one link**, to that, and the entry links its words; in a caption
  or an interlinear gloss too, where the TEI marks none. So is a name the page turn cut
  (`back.join_links`).
- **A file a chapter**, its footnotes at its end with a way back to each mark, its printed
  page numbers where they fall and in the page list, and a line where a notice or a supplement
  attaches, which opens it. Then each notice and supplement whole, on a page of its own; the
  encyclopedia, an entry with its picture and its map, but for a map that would show no land or
  paint land as sea (`tei_book.map_shows`); the lexicon, a word with its spellings and forms
  under it as on the site, and a long language's prefixes and suffixes together after its
  letters (`back._is_affix`); an index of places.
- **It carries the bytes**, being read with no network. A picture the site takes from
  Wikimedia Commons is a copy in `jesup/cache/commons/`, which git ignores:
  `tools/entity_images.py --keep` fetches those not there yet. The maps are painted as the
  site's previews are, which needs Node and a Chromium.
- **A link's colour says what it leads to**, in the values of the site's light theme, and
  nothing is underlined (the editor, 2026-12-30). **The title a library files it by ends on
  "(Annotated)" or "(Translated)"**, which Kindle asks of a book in the public domain.
- **A rank shows where it is `#llm`**, as on the site, but in the lexicon, whose head says it
  of every meaning.
- **The same stores at one commit make the same bytes.** Its date is the last commit's.
- **Charis SIL is embedded whole**, for the letters a reader's own faces lack. The few Greek
  letters of an etymology are not in it and fall to the reader's.

What the PDF does with it (`harness/pdf/`), for a text whose `project.json` says `pdf`:

- **It is the printed book again**: the same leaves in the same order, each line where the
  scan has it and as wide. `gt/ocr/` says only where a line stands and where it breaks; the
  words, the links and the italics are the joined document's.
- **The printed lists are held to less.** The Contents, the List of Illustrations,
  Authorities Quoted and the alphabet have no lines in `gt/ocr/`; they are set from the
  joined document, a printed leaf a page under its own number, as large as there is room
  for, every entry a link. Covers and the map are their scans.
- **A line that is not in the joined document is an error**, never set from `gt/ocr/`.
- **A book's shape is its `project.json`'s** (`harness/pdf/shape.py`): its page, its sizes, its
  typeface, its running heads. *The Chukchee* is the default. Its type is Brill's own of today,
  by its installed name, whose licence does not let it be carried here, so a machine without it
  makes no PDF of that book. The *Materials* are in the Charis SIL the EPUB carries.
- **A book with an English has it on the page opposite**, the original always at the left: what
  stands on a printed leaf faces its own English, each heading level with its own where there
  is room, at 10 points and never under 9, below which nothing is written; footnotes are a
  point smaller. The dialogue of a page that would not fit is run on, as the print's is. A
  block with no English says so. **`harness edition pdf` does not pass the English yet**: the
  code that joins it (`tei book`'s) is not on this branch, so the verb cannot yet
  make such a book.
- **The Contents gives the pages the print does**, its parts and remarks too (`toc.json`); the
  English beside it gives the page a text is on where the print has another.
- **Its title leaves are set anew in both languages** from the setting's `titles`, whose words
  are a reading of the scan at `#llm`. Leaves with nothing on them and no number are left out.
- **A text layer's boxes are mended first** (`prints.mended`), since they are looser than lines
  drawn on their letters: a line in pieces is one, a box as wide as the leaf is its column's.
  Letters lost in the mending stop the build, but for a sliver that repeats its own line.
- **What was not transcribed is said in its place**, in brackets, with how many lines it is.
- **The running heads name the chapter and the section**, which *The Chukchee*'s do not. The
  printed page number stays where it was, and is the PDF's page label.
- **The edition's own pages come after the last printed one**, numbered on from it, set by
  the EPUB's rules. A mark in the margin says where a notice or supplement attaches and
  which page has it.
- **Typst sets it**, by `harness/pdf/book.typ`, out of one JSON file that says what stands on
  each page. That file is the whole of what the two sides share.
- **It is read back before it is written**, the edition's own pages too: every line's letters,
  and every link, since Typst sets nothing with a link that lands nowhere. Text over text
  stops it too, which reading back cannot tell.
- **Photographs are JPEGs at 150 dots to the inch**, which is what the scans hold; line art
  stays as it is, at 300.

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
   byte on every run. The seam (`@part`) is the generator's, from the two witnesses where they agree
   and `rulings/page_join` where they do not.
6. ???
7. PROFIT!
