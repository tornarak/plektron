# The process, and one record for every decision

Agreed with the editor, 2026-12-26. Steps 1 and 2 of the order of work are built; the rest
is not.

## Why

Each book so far has been bespoke, and each stretched the harness over what was already
there. When the collator was retired, its judgements were split off one at a time, each
into its own table with its own columns. Two things follow:

- No one place says what each stage needs, makes and takes for granted, so a mistake made
  early is built on without anyone seeing it.
- Nine tables answer the same question, "what did someone decide about this spot?", in
  nine shapes. Some say who decided and some do not.

The harness must also be safe with a weaker model than the ones used so far. Models as a
kind garble rare characters; that today's rarely do is luck in the choice of model.

**Wanted:** the process written once, by what passes between stages; one shape for a
decision; no model typing a special character once a page is in the ground truth.

**Not wanted:** a command or a prompt that runs a book from end to end. The editor's input
between stages is what stops an early mistake from setting hard.

## Settled with the editor

- The process is written as it should be, and the present books are brought to it.
- Decisions live in a tracked database, Dolt. Issues live in beads.
- A decision is `proposed` or `ratified`. No finer grades. The editor's yes ratifies.
- Rows that exist keep the status they have.
- After the ground truth, a model names a book form by its key and never types it. The
  ground truth sets which keys exist; where a book's text is published unreviewed, that
  text sets them too, and stays marked as unreviewed.
- Reading a page is the one step that can meet a new word, so it is the one way in, and
  keys are optional there.

## The process

Each stage reads what the stages above it made; 6 and 7 are the one loop. "Look again"
says what a change to that stage's result puts in doubt.

| stage | needs | makes | takes for granted | the editor | look again |
|---|---|---|---|---|---|
| 1. Cut the scans | the PDFs, the manifest | a raster a page, the photographs apart | type is a black-and-white layer; 300 dpi, or the manifest says | the manifest | everything |
| 2. Leaves | rasters | each leaf's kind; boxes for pictures and captions; caption text; the raster with pictures painted out | pictures are rectangles; a caption is below or beside its picture | what each leaf is; whether boxes may stand unreviewed | 3 to 5 on that page |
| 3. Lines | painted rasters | line boxes with fixed ids; a rough reading | lines run straight across; the recognizer knows no notation | nothing | **every decision on that page**: they are keyed by line |
| 4. Zones | painted rasters, lines | labelled bands | seven labels are enough; the page looks like *The Chukchee*'s, the only book the model has seen | corrects them, or lets them stand unreviewed | paragraphs, notes, block decisions |
| 5. Reading | 2 to 4, the scan, a second witness if there is one | the ground truth, line by line | the notation is written down, every letter with a key | reviews lines, or lets them stand unreviewed; any new letter | every decision that saw the line |
| 6. The text | 5, and every decision in 7 that bears on how it reads | one text a book, and its keys | notes are at the foot under raised marks; the page number is in the running title | hyphens nothing settles; misprints | 7 to 9 where a word changed |
| 7. Decisions | 6, the scan | rows: languages, meanings, entities, bands, page joins | native forms can be told by their notation; the languages are on our list | ratifies, or leaves proposed | 6 for its page and the pages beside it; for a word decided everywhere, each page that has it |
| 8. The page | 6 and 7 | the TEI, by rule | nothing new: it only joins | nothing | 9 |
| 9. English | 8, if the book is not in English | the translation, block by block | the block is the unit | reads it, or leaves it marked as a model's | the reading view |

**6 and 7 go round.** A page join, a hyphen, a misprint, a run-over note, a band or a
language can change how the text reads, and the text is what the next decision is made on.
The text is built by rule, so going round costs a rebuild and no reading.

Training a model is beside the stages, not one of them. The reading view shows 8 and 9.

**Between stages:** some pages are opened beside the scan, by the stage's own rules in
`/take-on-a-volume`. **For a new book, "takes for granted" is the checklist**: each entry is
tested on a few unlike pages before the stage is run, and what fails is written in the
book's `volume.md`. A stage whose assumption fails is changed, not worked around on pages.

When this is agreed the table goes to the head of `docs/pipeline.md`. What that file says of
each stage stays under it; what repeats the table goes. The skill keeps the judgement.

## One record

Every decision is one row in one table.

| field | holds |
|---|---|
| `kind` | what sort of question, from the list below |
| `book` | the book, or `*` for a decision that holds in all of them |
| `page`, `line`, `to_line` | where; as much of it as the kind needs |
| `form` | the word or form decided about, as the text has it |
| `seen` | a fingerprint of the text that was judged |
| `ruling` | the answer |
| `by` | `ed`, or `model:NAME` |
| `status` | `proposed` or `ratified` |
| `note` | why |

Nothing but `seen` and `note` may be left out where the kind calls for it, and the database
refuses the row. Two rows of one kind may not answer for the same spot. When a row was
written, and what it said before, is the database's own history.

| kind | where | the ruling |
|---|---|---|
| `language` | a form in all books, or one form on one line | one or more language codes, `und`, `mul`, `none` |
| `headword` | the same | the form it belongs under |
| `gloss` | the same | the meaning the page prints |
| `sense` | the same | what the form is, in a model's words |
| `compound` | a form | the part that is not native, or `none` |
| `entity` | a form on a line | an entity, or `none` |
| `hyphen` | a word | `close`, `keep`, `join` |
| `note` | a line | `continues` |
| `block` | first and last line | what the band is |
| `patch` | first and last line | the name of its structure file |
| `seam` | a page | what the join before it is |
| `erratum` | a word on a line | the word as corrected |
| `transposition` | two lines | `swap` |

A new book may add a kind. It may not add a shape.

**A structure file holds structure only.** Its status, maker, fingerprint and note move to
its row, so its rank is in one place. An agent's draft still carries them; installing it
takes them out.

**Ratifying** is a command of its own, run when the editor says yes and never by a
dispatched agent. It changes `status` and leaves `by` alone, which goes on saying who
proposed the row. `by` is always given: no command assumes the editor. As now, it is the
rule and not a lock that keeps a model from ratifying.

**`seen`** covers the lines named; for a `seam`, the last line before the turn and the first
after it. A decision on a word wherever it stands has none: the word is what was seen, and
the row is listed if the word leaves the text. When the lines no longer match, the row
**still applies and is listed** to be looked at, as block decisions do now.

**Left as they are:** entity articles, translations, editorial notes, structure files, the
settings in `config/`, and the exemptions in `gt/` that quiet a check. The readings in
`review/` are fourteen times the size of all decisions and are a question of their own.

## Keys

The key is the ASCII spelling `lexicon lookup` already uses. The two schemes there are turn
a key back into its form exactly.

**After the ground truth** (or the text published unreviewed in its place):

- A command that lists forms prints the key beside the form.
- A model names a form by page, line and key. A key not on that line is refused. For a
  decision that holds everywhere, a key not in the book is refused.
- **Any word of the text can be named**, and a run of words, not only what `lexicon lookup`
  lists: decisions already stand on suffixes (`-ñaˊut`), plain-letter dog calls (`Ho`) and
  English words (`bear`). A word in ordinary letters is its own key, and must be on the line
  all the same.
- A misprint is named as printed. Any other decision names the word as corrected. The
  correction itself is ordinary text: native forms are not corrected by erratum
  (`docs/text.md`).
- In a note, a gloss or a translation it writes `{key}`; for another book's form,
  `{chukchi:key}`. What is stored and shown is the form.
- Notation typed outright is refused. Ordinary letters are not: English, and the plain
  Cyrillic of Russian prose.
- A key names one exact spelling, capitals and marks included. Where the book spells a word
  two ways, each has its key. (A page reader's lookup still declines to choose.)
- A name the book never prints is not a book form, and is ordinary text.

This holds for whatever writes: agents, the coordinator, an entity's name and aliases. The
editor, in the browser, types what they like.

**Reading a page:** a known word is `{key}`, as now, and only a word from the ground truth
is offered as known: a misreading published unreviewed must not be handed to the next
reader as fact. **Keys are optional here** (the editor, 2026-12-26): a reader may type the
characters, or spell a new word in the same ASCII inside a different marker, which code turns
into characters. The marker differs so that "the book already has this" and "this is what I
see" are never confused. Typed or spelled, a new word is flagged when a known word is close.
It becomes a key when its page enters the ground truth, or is published unreviewed.

**This does not catch a wrong word spelled perfectly.** That is for the scan, a second
reader or the editor.

**To mend first:** 36 of the 3,441 native forms have no key. In *The Chukchee*, two are
quoted from another author with his own apostrophe and one holds the sign for an unread
letter. In the *Materials* most of the 33 want one mark, the caron, which its scheme lacks.
The scheme gains what is the book's; the rest stay unnameable and are listed.

## Where it lives

    a command  ->  Dolt database  ->  export, one file a kind and book  ->  every reader
                   (not in git)       (in git, one row a line)

- **One database for the workspace**, `jesup/rulings/.dolt/`. One writer can open it in
  place. While agents are out, a local server runs, on this machine only: without one, the
  first to open the database shuts the rest out.
- **One way in:** a harness command checks the rows, saves them and commits them to Dolt
  under who made them. Reports by default; `--commit` writes.
- **Dispatched agents write for themselves**, through that command, wherever their checkout
  is. A dispatched agent's rows are always `proposed`. A batch goes in whole or not at all.
- **Two agents on one spot:** the same answer twice is one row. A different answer is
  refused, and the command shows the row that is there, so a disagreement is seen and
  never overwritten.
- **The export is written when a round of agents is done**, by the session that sent them.
  Lists of what is still to do ask the database.
- **Pages are built from the export**, so a fresh clone builds every page without Dolt, and
  going back to an older commit brings its decisions back with it.
- **The two may not part.** Each export carries the database commit it came from. If they
  differ when a round begins, or when a page is built, the command stops and says which way
  to bring them level. An export can always be loaded back; that loses only the row history
  before it.
- **Nothing is pushed** from Dolt. Git carries the export.

**Checking a round.** A round is one dispatch of agents over a set of pages or forms.

- Before a batch goes in, the command checks what a rule can: the key is on its line, the
  answer is one the kind allows, the quoted words are in the book.
- Afterwards the coordinator reads over the round. It is a model too, so its check raises
  nothing: a row it changes stays `proposed`, `by` names the coordinator's model, and the
  first answer stays in the history.
- The check is recorded once for the round, not on its rows: how many were read, how many
  changed, what kept going wrong. Rounds are a small table of their own, exported like the
  rest, and each batch's commit names its round. A round nobody has checked is listed.

**A throwaway index** beside it makes questions cheap: every form on every line, with its
key, and which decisions each page's build used. It is SQLite, never in git, and rebuilt
page by page as pages change. "Which decisions reach nothing?" takes 16 seconds now,
rebuilding 717 pages, and prints 144 KB; from the index it is a lookup, with a short answer.

Dolt was tried on the 3,258 language rows: about 0.05 seconds a command, 540 KB on disk,
and a status that is not one of the two words is refused. Then twelve writers at once, 60
batches of 20 rows. With a local server all went in, in 1.2 seconds, each under its own
maker. With no server, 5 of the 60 went in and the rest were refused.

## Bringing the present books over

| table | what is missing |
|---|---|
| hyphens | who and status: become `ratified`, `by` recorded as `unrecorded` |
| notes | the same |
| seams | status: `ratified`. `seen` |
| languages | `by: llm` becomes `model:unrecorded`, `proposed`; `by: ed` becomes `ed`, `ratified` |
| headwords, glosses, senses | split from the language rows. **All `proposed`, `model:unrecorded`**, whatever the language row says: `forms.md` rules that a yes to the language is not one to the meaning |
| overrides | as the two rows above; the page's prefix becomes `book` |
| compounds | as languages |
| errata, transpositions, occurrences | `seen` |
| blocks | nothing |
| patches | nothing; moved out of the files |

- `unrecorded` is for these rows alone. A new row must name its maker.
- An old row's `seen` stays empty. Filling it from today's text would claim something nobody
  checked.
- **The proof is the pages, and the rows**: every page of both books is generated before and
  after and must be byte for byte the same; and since glosses are not in the pages, every
  field of every old row is compared with what it became.

## Order of work

1. The process table into `docs/pipeline.md`, on the editor's yes. **Built.**
2. Keys: the missing marks, printed beside forms, `{key}` accepted, typed notation refused.
   **Built.**
3. The record and the database, with languages as the first kind over.
4. The other kinds, a kind at a time, each old table and its reader deleted as it goes.
5. The index, and `tei rulings` answered from it.

Each step ends with the pages unchanged and can be stopped after.

## Ways considered

- **Tidy the markdown tables to one shape.** Least work. Every question still reads whole
  files, and nothing but our own code refuses a bad row.
- **Tables in git, with SQLite built from them.** The same cheap questions and one tool
  fewer. No history by row.
- **Dolt, with an export in git.** Chosen. Row history, rules the database
  enforces, many agents writing at once. It costs a second copy, which is why the two are
  checked level, and a server while agents run.

## For the builder to settle

The command names, the marker for a newly spelled word, the export's exact format, the
index's tables, and how a page is known to have changed.
