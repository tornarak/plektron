# Reading and rulings

Agreed with the editor, 2026-12-27. For the next volumes; the two finished books are not
read again.

## The problem

A reader has the scan open and notices what later passes need: a misprint, a spelling that
looks wrong and is right, what the page says a word means. It writes them in a note, and no
note becomes a ruling. Later agents find the same things again and go back to the scan.
Of the 101 misprints ruled so far, 45 are on lines whose reader had left a note; of eleven
of those looked at, ten named the misprint.

**Whoever has the page open records what only the page can tell. Everything else is worked
out from the text, without the scan.**

## The loop

    reading  -> text      the checked lines
    text     -> reading   words already read, letter counts
    reading  -> rulings   misprints, checked spellings, what the page says of a word
    rulings  -> reading   what is already settled
    text     -> rulings   the questions still open
    rulings  -> text      hyphens, joins, misprints

A page's rulings land when its reading is accepted, never before: a form can change until
then. Two do not land: a misprint in a native word waits for the editor's answer, and an
`as_printed` that only keeps a mark at a line's end answers the check and makes no row. Rounds stay concurrent, and nothing waits on another round.

## Who answers what

| who | sees | tables |
|---|---|---|
| the reader | the scan | `misprint`, `line_swap`, `as_printed`, `language_here`; observations toward `language` and `dictionary`; a word broken with no hyphen printed (`hyphen`, `join`) |
| a layout agent | the text of a run of pages | `band`, `compound`, `note_runover`, `page_join` |
| a word agent | the text of the whole book, and every page's observations | `language`, `dictionary`, `hyphen` (`close`, `keep`) |
| Leaves | the scan | `figure_number` |
| after Entries | the text | `entity_link` |
| English | the translation | `editorial_note` |
| once a book, from a sample of its text | the text | `reference_pattern` |

**The reader** types the line exactly as printed, mistakes included, and only then judges
it. A judgement is a field beside the line and never changes its text:

- *misprint*: the print is wrong, it should be X;
- *as printed*: it looks wrong and is meant;
- the native words on the line, and what the page says of each: a language, a printed
  meaning, a literal breakdown.

A reader shown an answer already given still records whatever its own page adds: a later
page is often the one that explains a word.

**Observations stay with the page**, in its proposal, by line. One row a word is written
from all of them by the word agent, so two readers never write the same row.

**The layout agent's lists are automatic** (`tei blocks`, `tei compounds`, `tei gaps`,
foot-text with no marker) and are one job, since each is a question about how the same
pages are laid out. It opens the scan for the rare band the text does not settle: 4 of 294
so far, once small type, which decided 19 more, is measured from the line boxes and listed.

## `as_printed`

A row says the form is deliberate: take it as it stands and question it in no check, the
dictionary, inventory, lookalike, spelling-conflict and unknown-word checks alike.

- `line` may be blank, for the whole book.
- **It silences questions and nothing else.** A native form is still marked, linked and
  given its language. It matches the exact form only.
- **It takes effect once someone other than its writer has read it over** (`review` a model
  or `ed`). Otherwise a reader that misread a letter could switch off the check that would
  catch it. Until then the form is only listed again; nothing is blocked.
- `dictionary.word` says two spellings are one word; a row here says the print has this
  one. A pair keeps both.

`config/lexicon_extra.txt` goes. The four words it joins at a line end become `hyphen`
rows; the other 32 become whole-book rows here.

## Misprints

- A reader's correction in ordinary prose goes through to the page at once, at `#llm`, with
  the print in its erratum note.
- Only the editor approves one, at `#ed`. A coordinating model's reading over approves
  nothing.
- A native word is corrected by the editor alone, whole, as now; until then the page shows
  the print.

## A new form earns its place

A reader's usual mistake is to invent a form, not to copy one. Set against each book as it
now stands, the native words the editor corrected were:

| the reader wrote | *The Chukchee* | *Materials* |
|---|---|---|
| a form found nowhere else in the book | 267 | 117 |
| of those, where the right form was on another page | 114 | 31 |
| a form found elsewhere, where the print had a new one | 1 | 9 |
| all corrections counted | 276 | 130 |

This counts only the mistakes that were caught. So:

- **Lookups cover every page read, confirmed or not**, and say which: "seen 4 times, none
  confirmed". Otherwise a book nobody reads page by page teaches its readers nothing.
- **A form a letter or a mark away from a known one is shown beside it**, both strips cut
  from the print at one scale, by `reading check`.
- **If the reader keeps its form, or doubts it, a second agent looks blind** (`reading
  blind`): the strip alone, with no word that anything is in dispute. Where the two agree the form stands, as an `as_printed` row
  read over by the second. Where they differ it goes to the editor.
- **Nothing is changed to match a known form.** In 239 of the 406 the right form was new to
  the book as well, so the check asks and never answers.

## Accepting a reading

The editor answers the questions brought to them and does not go through pages.

- An accepted reading goes into the text at once, at `#llm`.
- The lines in doubt go to the editor with the reader's question and the candidates.
- An answer is recorded on its line, and that line alone becomes `#ed`. **The rank is each
  line's**, not the page's.
- A page is refused while a question of `reading check`'s is open.
- Doubts cover only what a reader noticed. A second reader reads a share of the pages, told
  nothing of the first (`reading twice`); the editor sees the lines where the two differ, and
  the rate says how far the rest can be trusted. A mistake both make is not seen, so the rate
  is a floor. The share is all a book sets (`read_twice`, 5% unless it says), a hash of the
  page's name draws the pages, and nothing waits for the second reading.
- An accepted page is never checked text: it stays in `llm/ocr/`, out of training and out of
  the confirmed counts, but for the lines the editor answered. So a new book's recognizer has
  nothing of its own to train on. If one needs it, which pages to check whole is decided then.

## Commands

The groups follow the steps of the process. `ruling` stands beside them, since every step
writes there. What each other group keeps is decided step by step, after this.

Reading, 39 commands to 29:

| for | commands |
|---|---|
| handing out | `queue` (takes in `order`), `claim`, `reconcile`, `sync` |
| looking | `context`, `numbered`, `zoom`, `sheets`, `key`, `calls` |
| looking up | `lookup`, `counts` (native words, marks, suffixes, digraphs) |
| writing | `set` (takes in `replace`, `fix`), `shift`, `codepoints` |
| checking | `check` (takes in the proposal's marks, drift, conflicts), `witness` (takes in `diff`), `blind` (new) |
| repairing lines | `gaps`, `split`, `move`, `box`, `omit`, `add` (new: a missed line) |
| accepting | `doubts` (for `triage`, `review`), `answer` (new), `accept` (for `publish`, `restore`), `twice` (new), `corrections` |

- `doubts` lists the questions and can show each line's strip in the browser.
- The browser line editor goes, since `add` exists.
- `clean` goes: `accept` deletes the images a reader opened, and `calls` draws them again
  from the log. For that the log also records the rectangle, the letter samples and the
  line store, and is tracked. An older entry is drawn from today's line boxes and says so.
  No image already on disk is deleted until redrawn ones have been compared with originals.

## The test before it is used

About ten finished pages, unlike each other, are read again blind under the new
instructions, and compared with the ground truth and the rulings. The same model reads them
under the old instructions too, since the first readings do not say which model made them:

- letter accuracy, against the first reading of the same pages;
- lines where the text holds a correction in place of the print. This is the failure to
  fear, and one is enough to change the instructions;
- how many of the pages' known misprints, checked spellings and meanings were recorded, and
  how many recorded were wrong.

If accuracy drops, the judgements go to a second agent working while the page's images are
at hand.

## Later, not now

- The English dictionary is whatever the computer has installed, so a line-end join can
  differ between machines. Moving a copy into the project is deferred by the editor.
- The finished books' reader notes could be read once for misprints and checked spellings
  nobody ruled.
