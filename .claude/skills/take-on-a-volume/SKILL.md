---
name: take-on-a-volume
description: Take a book from its scans to finished pages, or pick one up half done — what to do next, what to look at before trusting a stage, when to stop for the editor, and where to write down what the book turned out to be. Use when starting a new volume, resuming one, or asked how far one has got, or on /take-on-a-volume. The passes themselves are other skills; this is the judgement between them.
---

# Take on a volume

You run this. The passes are commands and other skills; what joins them is judgement, and
**there is deliberately no command that runs a volume end to end**. A command that succeeds
is not a page that is right, and both bad surprises of the first volume passed every gate:

- Eight text pages went to every model **blank**, each command exiting 0. A reader found it
  by looking at one and rejecting the box the machine had drawn round it.
- Readers gave **digits for catalogue numbers the scan does not hold**. The gate passed
  them. Setting the captions beside the editor's found it.

So what is yours is to look, to doubt a good result, and to change the plan for this book.

## Where it stands

    uv run harness corpus state --all --tally --root <text>
    uv run harness corpus state --all --next 'zones queue' --refs --root <text>

`next` is what each page waits on. Then read `<text>/volume.md`, if it is there: what
earlier sessions found and what the editor still owes.

## A new text

A directory in the workspace with a `project.json` (its fields: `docs/multitext.md`, "What a
manifest declares"), its PDF under `pdfs/`, then
`scans extract --all --rasters DIR` and `scans swap DIR --commit`. **Look before running
anything over it**: a page from the front, the middle, the back, and the oddest you can
find. Settle these, asking where the book does not answer:

- Is the scan bitonal type with the photographs apart, or one flat image a page? Flat scans
  need splitting first, and nothing here does that yet (`.claude/skills/train-figures/`).
- What resolution? The thresholds in `lines.py` and `zones.py` assume 300 dpi.
- What notation, and does the book print a key? `keying_spec.md` is *The Chukchee*'s.
- Does its layout look like *The Chukchee*'s? The zone model has seen no other book.
- Who reads it? The reading agents are written for the two texts there are. A third book
  wants its own contract, or a trial showing that one of them fits.

Then **a pilot: about 30 pages, chosen to be unlike each other, through every stage to the
reading view**, before the book is run. What the pilot gets wrong is cheap to fix in an
instruction, and dear to fix on 700 pages.

## The order, and why

What each stage needs, makes and takes for granted is the table in `docs/pipeline.md`; the
numbers are its.

| | stage | how | why there |
|---|---|---|---|
| 2 | what each leaf is; pictures, captions | `/read-leaves`, or by hand `leaf edit` | OCR and zoning read a raster with the pictures painted out |
| 2 | the painted raster | `views build w-figs-blotted` | everything after reads it |
| 3 | the apparatus: Contents, list of illustrations, works cited, alphabet key | by hand, into `edition/` | the notation is written down from the key; readers are told where they are by the Contents; the list says how many pictures there are |
| 4, 5 | lines and bands | `lines predict`, `zones predict` | a zone reviewer works against both |
| 5 | zones | `/review-zones` | zone labels are the page's paragraphs |
| 6 | the text | `/rebuild-groundtruth`, or the text's own reader | a line's zone tells the reader what it is |
| 10 | the page | `tei generate` | by rule, from every store; it lists what changed and checks what it built |
| 8 | words, bands, page turns; tables | `/rule-pages`, `ruling patch` | they judge what the text says |
| 9 | the people, places and things it names | `/curate-entities` | an entry links every page that prints its name |

**Line-end hyphens, once the text is keyed.** `ruling open --all --kind hyphen` lists the words no rule
settled, each half looked up in every book, and the word agent rules them: `close` where the books
join the half on, `keep` where they hyphenate it, and **a tie keeps the print**. A half that
is no word at all may be a misread letter, or a speck taken for a hyphen: look at the scan
before ruling. The editor gets the list with its evidence, glossed, not a bare guess.

**Dashes and stress, once the text is keyed.** `lines strokes --all` lists the lines whose scan
shows one the text lacks, which readers leave out unseen. Look at each on the scan. A native
word is the editor's. Where the book has a recognizer of its own (`/train-ocr`),
`lines reread --all` lists every word the two read differently, and is asked the same way.

Depart from it where the book gives a reason, and write the reason down.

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

## Stop for the editor

Theirs alone, whatever the book:

- what `leaf doubts` asks: a leaf two readers call differently, a photograph nobody boxed
- anything that would write `gt/`, or raise a rank
- a new letter, sound or convention of the notation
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
fault in a pass goes in that pass's skill. Page counts go nowhere: `corpus state` has them.
