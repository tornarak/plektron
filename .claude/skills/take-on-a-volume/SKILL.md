---
name: take-on-a-volume
description: The whole process from a book's scans to its edition, in twelve steps, and which skill does each. Use when starting a new volume, resuming one, asked what comes next or how far one has got, unsure which skill a job belongs to, or on /take-on-a-volume. Also how to set up a new book's folder and scans, what to look at before trusting a step, when to stop for the editor, and where to write down what the book turned out to be. The passes themselves are the other skills.
---

# Take on a volume

**The process from scans to edition, and the index of its skills.** You run it. The passes are
commands and other skills; what joins them is judgement, and **there is deliberately no command
that runs a volume end to end**. A command that succeeds is not a page that is right, and both bad
surprises of the first volume passed every gate:

- Eight text pages went to every model **blank**, each command exiting 0. A reader found it
  by looking at one and rejecting the box the machine had drawn round it.
- Readers gave **digits for catalogue numbers the scan does not hold**. The gate passed
  them. Setting the captions beside the editor's found it.

So what is yours is to look, to doubt a good result, and to change the plan for this book.

## The twelve steps

Each reads what those above it made. **Agents** is what sends them out; **by hand** is where a
person does the same, and either may take any page from the other. What a step needs, makes and
takes for granted is the table in `docs/pipeline.md`, and the numbers are its.

| | step | agents | by hand | why there |
|---|---|---|---|---|
| 1 | Scans | by rule, below | | everything reads the rasters |
| 2 | Leaves: what each is; pictures and captions | `/read-leaves` | `leaf edit` | lines and zones read a raster with the pictures painted out |
| 3 | Apparatus: the Contents, the list of illustrations, the works cited, the letters | `/read-apparatus` | its files in `edition/` | headings, page references and the notation rest on it; **no page is read before the letters are ruled** |
| 4, 5 | Lines and zones, put right together | `/review-zones` | `zones edit` | a line's zone tells the reader what it is, and zone labels are the page's paragraphs |
| 6 | Reading | the book's reader: `/rebuild-groundtruth` or `/read-materials-page` | `reading edit` | |
| 7 | The text | by rule: `text show`, `text check` | | built from the lines each time it is read |
| 8 | Rulings: words, bands, page turns, tables, what a picture shows | `/rule-pages` | `ruling edit` | they judge what the text says |
| 9 | Entries: the people, places and things it names | `/curate-entities` | `ruling edit`, an entry's card | an entry links every page that prints its name |
| 10 | The page | by rule: `tei generate` | | from every store; it lists what changed and checks what it built |
| 11 | English, where the book is in another language | `/translate` | `translation edit` | |
| 12 | The edition, and going over it | `/proofread-edition` | `edition serve`, `issue edit` | a fault goes back to the step that made it |

**6, 7 and 8 go round.** Beside the steps are the trained models, `/train-zones`, `/train-ocr` and
`/train-figures`: retrain one when a book's pages have been put right and the next would gain.

In step 6 *The Chukchee* and the *Materials* have a reader each of their own; `page-reader` is the one for
any other book, named in its manifest (`reader`) and told what is odd about it by the book's
`config/reading.md`.

## Where a book stands

    uv run harness corpus state --all --tally --root <text>
    uv run harness corpus state --all --next 'zones queue' --refs --root <text>

`next` is what each page waits on. Then read `<text>/volume.md`: what earlier sessions found and
what the editor still owes. `apparatus check` and `apparatus doubts` say the same of step 3.

## A new book, and its scans

1. **Its folder** in the workspace, `<author>-<short title>`, with a `project.json` (its fields:
   `docs/multitext.md`, "What a manifest declares"). The stem goes into every page's name and
   address, so settle it with the editor first. List under `native_langs` every language it
   transcribes.
2. **`tei/corpus-header.xml`**, on the pattern of the last book's, its bibliography read off the
   title pages and marked `#llm`. The tests want one of every book from its first day; `tei header`
   checks it.
3. **The PDF** under `scratch/`, with a link to it in `pdfs/`. A DjVu is made into one first:
   `scans import-djvu FILE --out PDF`, which lists the leaves that are only a picture. Those go in
   `masterless`.
4. `scans extract --all --rasters DIR --commit`, `scans swap DIR --commit`, `scans check --all`.
5. **`volume.md`** (below), begun now.

**Then look, before running anything over it**: a page from the front, the middle, the back, and
the oddest you can find. Settle these, asking where the book does not answer:

- Is the scan bitonal type with the photographs apart, or one flat image a page? Flat scans
  need splitting first, and nothing here does that yet (`.claude/skills/train-figures/`).
- What resolution? The thresholds in `lines.py` and `zones.py` assume 300 dpi.
- Does its layout look like *The Chukchee*'s? The zone model has seen no other book.
- Has it more than one Contents, or a list on part of a page of text?

Then **a pilot: about 30 pages, chosen to be unlike each other, through every step to the
reading view**, before the book is run. A book of fifty pages is its own pilot: three pages of each
step, then the rest. What the pilot gets wrong is cheap to fix in an instruction, and dear to fix
on 700 pages. Depart from the order where the book gives a reason, and write the reason down.

## Once the text is keyed

**Line-end hyphens.** `ruling open --all --kind hyphen` lists the words no rule
settled, each half looked up in every book, and the word agent rules them: `close` where the books
join the half on, `keep` where they hyphenate it, and **a tie keeps the print**. A half that
is no word at all may be a misread letter, or a speck taken for a hyphen: look at the scan
before ruling. The editor gets the list with its evidence, glossed, not a bare guess.

**Dashes and stress.** `lines strokes --all` lists the lines whose scan
shows one the text lacks, which readers leave out unseen. Look at each on the scan. A native
word is the editor's. Where the book has a recognizer of its own (`/train-ocr`),
`lines reread --all` lists every word the two read differently, and is asked the same way.

## After every stage, look

A clean exit says the work is well formed. Before going on:

1. **Open some pages**, the scan beside what the stage made: a few at random, a few of the
   oddest, and any with a count unlike its neighbours'. Look at what the next stage will
   actually read, not only at what this one reports.
2. **Ask what a failure here would look like, and look for that.** Empty output, the same
   answer everywhere, a rate too good for the scan, detail the scan cannot hold.
3. **Compare against a second witness** where there is one: the PDF's photographs, a text
   layer, a second copy, the book's own list of illustrations, a page read twice blind.
4. **Fix the cause.** One mistake on many pages is an instruction, a setting or a bug.
   Correct it, rerun a sample, then the rest. Never patch the pages by hand.

Say how many pages you opened. "Checked" without a number is not a report.

## What agents cost

A book is hundreds of agents, so the waste in one is multiplied (`harness agents usage` measures it).

- **The step's own agent, never a general one.** A general agent opens at about 38,000 tokens and
  one of these at 18,000, on a cheaper model and behind a guard (2026-12-30).
- **None where a command, a count or your own look at the scan answers it.** Look at a short list or
  a contact sheet yourself. Never send an agent to confirm what a gate has said.
- **Identical prompts, sent as the command prints them, the first about ten seconds ahead.** Eight
  sent at once each wrote the whole prefix; staggered, all but the first read about 5,000 tokens
  of it from the cache.
- **Try a changed instruction on two agents before a batch**, and from a new session: one sent out in
  the session that changed it still has the old. Two rounds of four went to waste on that.
- **Start a step in a new session** where the last one's is long: every request sends the whole of
  it again. `volume.md` is what carries over.
- **A cheaper model goes where something independent catches its mistakes**: a recognizer's own
  draft, a second reader, finished pages to score it on. Where a mistake leaves no trace (a
  smooth mistranslation, a fault not found) it is a second pair of eyes and never the only one.
  It read *The Chukchee* well and *The Eskimo of Siberia* badly, whose new letters neither it
  nor the recognizer could tell: try it on those first (`docs/decisions.md`, "It cannot see a
  letter the recognizer does not know").
- **What a book cost** (to 2026-12-30, in quota credits, by the files each request touched, so
  rough): reading was 47% of *The Chukchee* and 43% of the *Materials*, over 40% of that the
  coordinator's checking and not the readers. The *Materials*' English was 25%.

## Stop for the editor

Theirs alone, whatever the book:

- what `leaf doubts` asks: a leaf two readers call differently, a photograph nobody boxed
- anything that would write `gt/`, or raise a rank
- a new letter, sound or convention of the notation (`apparatus letters`)
- a problem that runs through the book, or a plan you want to change

**Save questions up and ask them together**, each with what you saw, what you would do, and
the refs; put the editor's pages in one worklist. Go on meanwhile with whatever does not
depend on the answer. Do not wait on the editor for what you can look up or test.

## Write it down

`<text>/volume.md`, tracked, short, for the next session:

- **The book**: what is unlike the others, and what was changed because of it.
- **Stages**: what ran, how many pages were opened, what they showed.
- **Waiting on the editor**: each question and its refs, struck when answered.

A zoning convention goes in the text's `config/zoning.md`, which the reviewers are given. A
fault in a pass goes in that pass's skill or its agent, whose changed file reaches no
agent sent out from this session: a new session's have it. Page counts go nowhere: `corpus state` has them.
