# Issues on the edition, and a proofreading pass

Agreed with the editor, 2026-12-28 (`plektron-6ud`). Part 1 is the tracker, Part 2 the
agents' pass over it; the editor uses the first before the second is built.

## Why

No pass reads a finished page whole. The proofreading of 2026-12-24 did, by hand: 198 of its
225 claims about readings were upheld, and it found 88 misprints and two swapped lines. A
fault that is found needs a place to be until somebody rules on it, and some have no store
of their own at all: a wrong note, a bad layout. The editor also wants to file one from the
page itself.

**Goals**: one list for the editor's issues and the agents'; each kept until it is fixed or
dismissed with a reason; a fix goes where its judgement already lives.
**Not goals**: reports from the public site; the editor's short notes in the text
(`plektron-aki`).
**It would fail** if the list became a second place for rulings, if an issue could change a
page by itself, or if a dismissed one were raised again every round.

## Approaches

| kept in | for | against |
|---|---|---|
| **the rulings database** (chosen) | many writers, rounds, next to the fixes | two tables and a group of commands |
| beads | already the tracker | knows no page and no word; hundreds of small issues bury the rest |
| `doubt` | exists | each is about a ruling, and goes when it is answered, so agents would raise it again |

## Part 1: the tracker

**Two tables, `issue` and `issue_note`, that are not ruling tables** (`harness/issues.py`,
never `rulings_db.TABLES`). `pages.py` stamps every page with a digest of each ruling table,
so in that list each issue filed would make every page look out of date. Nothing builds from
them.

**What an issue is on**: `words` of a page, a `page`, a `figure`, an `entry` or an
`annotation` by its `class:slug`, a lexicon `word`, or a block of `english`. Words are kept as
they were quoted with a little of what stands either side, and found again by their letters in
the book's one text (`search.passages`), whatever cuts the lines. `line` is the line they start
on. Words that are no longer there make an open issue **look again**: said when it is listed,
never stored, so it cannot go stale.

**States**: `open`, `yours` (waiting for the editor), `fixed`, `dismissed`. The last two say
why.

**Accept** puts the proposed reading where its kind lives, through the code that already does
it, builds the pages it reaches, and only then calls the issue fixed:

| kind | goes to |
|---|---|
| `misprint` | `rulings/misprint` |
| `misreading` | the line, as `reading answer`: the editor's alone |
| `link` | `rulings/entity_link`; where the entry lacks the spelling, the spelling, once asked |
| `language` | `rulings/language` |
| `join` | `rulings/page_join` |
| `english` | the block's English |
| `picture`, `note`, `card`, `layout`, `unsure` | nowhere: it is mended by hand and marked fixed |

A model may accept what a model may rule, at `#llm`, and neither close what the editor filed
nor change what the editor ruled.

**On the page**, `edition serve` only: words selected, or a button on a picture, a card or an
annotation, open the form; open issues are marked by the browser over the text (no change to
the markup, none to the TEI) and listed in the sidebar; `/edition/issues` is the whole book's.
A static build has none of it, its script and style included.

## Part 2: the pass

What past faults there were, and where each kind shows, is `2026-12-28-faults-found.md`.

**Lists over the whole book first**, one `list-reader` a batch: the words no dictionary has,
with the native words in two spellings; every link by its entry, in its line; the pictures on
sheets with their captions. A good word becomes an `as_printed` ruling, anything else an issue.
A spelling that links wrongly everywhere is one issue, on the entry.

**Then the pages**, whole sections to a `proofreader`, as a reader sees them, with one look at
each scan. It reads for punctuation, missing and partial links, a real word that is the wrong
one, a wrong number, a sentence that does not follow; and it looks into the editor's own issues
on its pages. It is told not to look for what the lists cover.

**Rounds** (`issue queue`, `claim`, `done`, `reconcile`, `review`) run on the code of the rulings
rounds. A guard lets both agents file and reply and nothing else. Every claim about how a word
is printed is read by a second reader told nothing, and the answer kept on the issue. A
coordinator reads the rest, never an issue of their own.

What stands unreviewed, at `#llm`: a misprint in an ordinary word, a link on its line or a
spelling added to an entry, a language, a page join, English. What waits for the editor: every
misreading (both books are checked text), anything in a native word, a picture, an entry they
approved, a ruling of theirs.

**A pilot**: the three lists over all of *The Chukchee*, then about 30 pages in whole sections,
which others read again in full from a copy that holds no issue (`issue twice`). The full run,
and the share of it read in full, is the editor's decision on those numbers.

Not in it: cards and the editor's notes, native words nobody has read over (`/rule-pages`),
short notes in the text (`plektron-aki`), reports from the public site.
