# A skill for each step, built on *The Eskimo of Siberia*

Agreed with the editor, 2026-12-30.

## Why

The process was rebuilt as twelve steps (`docs/pipeline.md`). The commands follow it; the
skills do not yet. They grew out of two books: reading has one skill and one agent for each
book, the apparatus has neither, and `/take-on-a-volume` stops before English and the finished
edition. Step skills were put off until there was a new text to build them on. This is the text.

**Goals**

- One skill for each step that needs judgement, good for any book.
- `/take-on-a-volume` is the summary of the process and the index of the skills.
- The apparatus is a full step: a skill, an agent, a second reader, checks.
- *The Eskimo of Siberia* goes from its scan to the reading view by those skills.

**Not goals**

- A command or prompt that runs a book from end to end.
- A screen for keying the apparatus. By hand it stays typing into the files (plektron-v3i
  stays open for the screen).
- Changing the English skill, or proving Leaves on pictures: this book tests neither.
- Rewriting skills that already serve any book. They are edited where this book shows a fault.
- Training a model. The dictionary skills (`read-moll-page`, `read-b1937-page`) and the
  `train-` skills stay as they are, beside the steps.

**It would fail** if a step skill named one book's letters, pages or paths as if they were
every book's; if a skill were written before its step had been run on this book; or if either
finished book's pages changed because of this work.

## The book

`08_3_eskimo_of_siberia.djvu`, a link into the library. 52 leaves, 300 dpi.

| leaves | what |
|---|---|
| 1, 2, 51, 52 | covers and flyleaves: a photograph of the whole leaf, no type layer |
| 3, 5, 7, 9 | half title, the volume's title page, its Contents (three parts, this one the third), this part's temporary title page |
| 11 | this part's own title and Contents, p. [417] |
| 4, 6, 8, 10, 12 | blank |
| 13–30 | I. Folk-Tales, pp. 419–436, in English |
| 31–46 | II. Songs, pp. 437–452: a free translation, then the Eskimo with glosses under it |
| 47–50 | III. Text, pp. 453–456: glossed throughout, with numbers in the margin and in brackets that refer to Nelson's text; the note on letters is at the foot of p. 456 |

Looked at closely: leaves 11, 31, 45, 47 and 50. The rest only as a contact sheet or by the
text layer, so the table is to be confirmed in Leaves.

What it asks that the other two did not:

- **DjVu.** `harness/scans.py` opens PDFs only. On the nine leaves tried, the type layer comes
  out of the DjVu whole, black and white at 2550 × 3525, and the background is blank white
  wherever there is type.
- **Letters.** P. 456 says the notation is that of the Chukchee Texts, and adds: ï, a small
  capital u, *f v z c x*, r with a dot below, `‘` for aspiration, `·` for palatalization. The
  workspace's rules (`jesup/config/keying.json`) take `‘` and `·` for slips of the stress mark
  and the dot above: they are flagged wherever text is checked, and a blind reader's `·` is
  replaced outright. This book overrides that in every table that says so.
- **Glosses.** About 20 of the 38 pages have small English under each native word, often two
  lines deep. `structure-patcher` has a form for it (`<lg type="interlinear">`), used so far
  on four short passages of *The Chukchee* (3-081, 3-135).
- **Languages.** Mostly Asiatic Eskimo (`ypk`). Song 1 (d) is largely Chukchee; a note cites
  Labrador; and some words belong to "the so-called language of the to'rnaraks", the spirits,
  which has no code.

## Approaches

| | for | against |
|---|---|---|
| **Run a step on the book, then write its skill** (chosen) | each skill records what worked, and is tried as it is written | the index is complete only at the end |
| Write all the skills first, then run the book | the whole set is seen at once | guesses, which is how the present ones came to fit two books |
| Give this book skills of its own | quickest | a third set to keep up, and the fourth book starts again |

For the scans:

| | for | against |
|---|---|---|
| **Turn the DjVu into a PDF of the same layers, once** (chosen) | everything after it stays as it is; four more parts of the series are DjVu (Koryak II, Yukaghir I–III) | one more derived file to vouch for |
| Teach `scans extract` to read DjVu | no file between | two readers inside the code that everything rests on |
| Look for a PDF of the same volume | no code | the other four would each need one too |

## The skills

| step | skill | now | change |
|---|---|---|---|
| all | `/take-on-a-volume` | the order, and what to look at | **rewritten**: summary and index |
| 1 Scans | in `/take-on-a-volume` | | a short section; setting up a book is here |
| 2 Leaves | `/read-leaves` | any book | edited; says it is untried on pictures from a DjVu |
| 3 Apparatus | **`/read-apparatus`** | none | **new**, with the agent `apparatus-reader` |
| 4, 5 Lines, zones | `/review-zones` | any book | edited: glossed passages |
| 6 Reading | **`/read-pages`** | one skill a book | **new**, with the agent `page-reader` |
| 7 Text | in `/take-on-a-volume` | | a short section |
| 8 Rulings | `/rule-pages` | any book | edited: glosses as a source of meanings, tables and verse |
| 9 Entries | `/curate-entities` | any book | edited if needed |
| 10 Page | in `/take-on-a-volume` | | a short section |
| 11 English | `/translate` | any book | none |
| 12 Edition | `/proofread-edition` | any book | edited if needed |

**Each step skill says the same things in the same order**: what the step makes and what it
needs first; what it takes for granted, and how to test that on a few unlike pages; by hand;
with agents; what a failure looks like here; when to stop for the editor; what to write down
and where. The agent's contract stays in the agent, and long dispatch detail in `dispatch.md`.

**`/take-on-a-volume`** has: the twelve steps in a table, each with its skill or its commands
and its screen; how to see where a book stands (`corpus state`, `volume.md`); setting up a new
book; scans, text and page; what to do between any two steps; when to stop for the editor;
`volume.md`. `docs/pipeline.md` keeps the table of what each step needs and takes for granted,
and the reasoning. Where it now says how to run a step that has a skill, it names the skill.

**What is true of one book is in the book.** Its folder holds the notation
(`config/keying.json`), the zoning habits (`config/zoning.md`), a new `config/reading.md` for
what a reader of this book must know, and `volume.md` for its history and open questions.

## 1. Scans, from a DjVu

A command, `scans import-djvu FILE`, writes a PDF into `pdfs/` with one page a leaf:

- the type layer exactly as the DjVu holds it, one bit a pixel, never re-rendered;
- a leaf with no type layer but a picture on it, as that picture whole. The manifest names
  such leaves under `masterless`, as it does now;
- a blank leaf as an empty type layer;
- the DjVu's own hidden text, which 47 of the leaves have. It costs nothing to carry, and could
  not be added later without changing the file every raster records. Nothing uses it unless the
  three-page trial (4, 5) shows it helps.

**It refuses a leaf that has both type and a background that is not blank**, naming it.
Photographs beside type are for the first book that has them. The PDF records the DjVu's name
and digest. `scans extract` then runs unchanged. Proof: every raster's pixels equal the
DjVu's own type layer.

The book is `jesup/bogoras-eskimo/`, stem `eskimo`, one part, so its pages are `1-001` to
`1-052`. It is not published until the editor says so.

## 3. The apparatus

Four lists can be read: the Contents, the list of illustrations, the works cited, the alphabet
key. The stores are those there are (`edition/toc.json`, `loi.json`, `authorities.json`,
`alphabet.json`, `runs.json`).

**With agents.** The commands follow the pattern of `leaf`: queue, claim, check, reconcile,
accept, doubts, answer.

1. The coordinator says which leaves hold which list. A list may share a leaf with text, as
   the note on p. 456 does.
2. An `apparatus-reader` takes one list whole, however many leaves it runs over, and types
   each entry as printed: its number, title, page, level and leaf.
3. **Every list is read again by a second agent told nothing**, not a sample: there are few
   leaves, and everything after rests on them.
4. Where the two agree the list goes into its store, marked as a model's. Where they differ
   it is the editor's question, and the first reading stands meanwhile, marked.
5. An entry never gets a correction in its printed text. A misprint is noted beside it.

**Checks**: page numbers in order; no title twice at one level; every leaf the list stands on
has an entry; a list of illustrations against the pictures Leaves boxed, both ways; and once
pages are read, each Contents title against the heading on its page.

**The alphabet key is the one hard stop.** The agent types what the key says and drafts the
book's changes to the notation, each with its reason. The draft waits in `review/`: a file in
`config/` is in force at once, and counts as the editor's ruling. Which character stands for a
printed letter is theirs to say. They see each letter cut from the scan beside the character
proposed; their yes writes `config/keying.json`, and **`reading queue` refuses while a draft
waits**.

**By hand**: the same files typed, and the same checks.

**In this book:**

- `toc.json` is this part's Contents, leaf 11. Leaf 7 lists the volume's three parts and is read
  as ordinary text.
- The note on p. 456 goes into `alphabet.json` with no run of its own, and its leaf stays a page
  of the text. A list on part of a leaf is stored and never served apart.
- `alphabet.json` holds what p. 456 prints and no more: the letters it adds, and that the rest
  are those of the Chukchee Texts. Letters it adds are not given *The Chukchee*'s sound values.

There is no list of illustrations and no works cited. So the agent is also tried on two leaves of each from *The Chukchee*, in a copy without the
answers, and set against its stores. The skill says that is all the proof those two have.

## 4, 5. Lines and zones

The two models have seen only *The Chukchee*. Three pages are tried first and shown to the
editor: a tale (1-014), songs (1-031), the glossed text (1-047). What is to be settled on them,
then written in the book's `config/zoning.md`:

- a native line and each line of gloss under it are lines of their own, never one box;
- what band a glossed passage is. Proposed: `MainZone-Other`, one for each song or stretch
  between headings, the free translation above it an ordinary paragraph;
- the margin numbers on pp. 453–456: lines of their own.

## 6. Reading

`page-reader` is the general contract: type what is printed, mistakes included; note beside
the line what only the page can tell; how closely to look and when to stop; footnote marks,
dashes and misprints. It names no book.

What is the book's comes in the prompt `reading queue` prints, the same for every reader in a
batch: the root, `config/reading.md`, and the letters, made from the book's effective
notation. (`zones queue` already carries `config/zoning.md` this way.) A second copy of the
text is used where the manifest declares one.

For a glossed line the reader types the gloss as printed, words apart by one space. Which
gloss belongs to which word is not theirs.

**Replacing the two old readers.** After this book is read, both kinds of reader are tried on
pages already checked by the editor, in copies without the answers, on the same model:

- five pages of each book, unlike each other, none used in writing the new contract;
- wherever either reader differs from the checked text, the place is settled on the scan by a
  blind reader told nothing, and by the editor for a native word. The checked text alone cannot
  judge: much of the *Materials*' Russian went in on the old reader's word;
- counted: wrong characters, and native words wrong, apart;
- **the general reader takes over a book if it has no more of either than the book's own
  reader has on the same pages.** Then the old agent and skill are deleted, and what was true
  of that book goes to its `config/reading.md`.
- If it fails for a book, that book keeps its reader, and the reason is recorded in
  `docs/decisions.md`.

## 8. Rulings

- **Glossed passages** are patched by `structure-patcher`: 1-031 and 1-047 first, looked at
  with the editor. If words and glosses are paired wrongly, a command drafts the pairs from
  where they stand across the line, and the agent only corrects them. That is built only if
  needed.
- **A gloss is the page saying what a word means**, so the word agent takes it as the word's
  meaning, in the page's words.
- The spirits' language, and the Labrador word, are put to the editor before the words are
  ruled.

## Order of work

Each step ends the same way: run it on the book, open pages beside the scan, show the editor,
then write or edit the skill, then its line in the index.

1. The book's folder, the DjVu command, the scans.
2. Leaves.
3. Apparatus: agent, commands, skill, and the letters ruled.
4. Lines and zones, three pages, then the rest.
5. `page-reader` and `/read-pages`: five unlike pages, then the rest.
6. Rulings and the glossed passages.
7. Entries.
8. The pages built, read over, `/proofread-edition`.
9. The trial against the two old readers, and their retirement if it is passed.
10. `/take-on-a-volume` finished, and the documents that name the old skills.

Steps 1 to 3 are the first plan. Each later stretch is planned when the one before has shown
what the book does.

## How we know

- Every page of *The Chukchee* and the *Materials* is byte for byte the same before and after
  each step but Entries. The encyclopedia is shared, so an entry approved for this book can
  change a link in the others: after Entries, each page that changed is listed with the entry
  that changed it, and nothing else may have.
- A test fails if a skill for a step is missing from the index, or if a step skill or its
  agent has a book's folder in it other than as an example.
- A fresh agent, given only the repository and "take on this book", is asked at three points
  what comes next. It should name the right skill, and stop where the editor is needed.
- The reading view shows all 38 pages, with every glossed word over its gloss.

## Left to the builder

The shape of the apparatus commands' files; how `keying_spec.md` is divided between the
general contract and a book's letters, so long as each rule has one home; the wording of the
prompts; which five pages are tried.
