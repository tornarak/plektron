---
name: proofread-edition
description: Go over a finished edition for what is still wrong — lists over the whole book first (words no dictionary has, links by entry, what the lexicon says, pictures with their captions), then agents reading pages as a reader sees them — and settle what they file, or leave it for the editor. Use when pages are generated and ruled, when asked to proofread, or on /proofread-edition. Not for reading a page off its scan the first time (/rebuild-groundtruth), nor for ruling words (/rule-pages).
---

# Go over the finished edition

**The contracts are `.claude/agents/list-reader.md` and `.claude/agents/proofreader.md`,
whole.** What an issue is, and what accepting one writes, is `docs/edition.md`, "Issues". The
editor can do all of it by hand: every issue is filed, answered and settled in `edition serve`
too.

**What a list over the book can show, no page reader is asked to spot.** So the lists go
first and are settled before the pages go out: the readers are given what is filed already.

## A round

    uv run harness issue queue ROUND spelling|dictionaries|links|names|lexicon|pictures|pages --all --by model:NAME --root ROOT

shows the batches; `--commit` keeps them and prints the prompt. Send as many agents as there are
batches, each the prompt unedited. `pages` takes a run of pages as well as `--all`. If the agent
type is not available, the session is older than its file: ask the editor to restart it.

`dictionaries` is for a book with a `config/dictionaries.json`, the *Materials* so far: the
Chukchi words the dictionaries of 1937 and 1957 have with another consonant. A misreading it
finds is the editor's to accept, as any in a native word.

`zones paragraphs --all` gives one more list, `set_in`: the lines the print indents as a
paragraph's first and the edition runs on. It is short and yours to go through: look at each on
the scan, and file what is one as an issue, `--kind layout --reads '¶ first words'`.

    uv run harness issue reconcile ROUND --root ROOT

says what came back. One whose agent is gone is offered again with `--release`.

**Or send the round to DeepSeek**, in place of spawning agents: queue it `--by
model:deepseek-v4p1-flash-1214`, then, in the background and one round of a book at a time,

    uv run harness agents batch issues --round ROUND --root ROOT             what it should cost
    uv run harness agents batch issues --round ROUND --commit --root ROOT    sends it

The contracts, the guard and the lists are the same, and each batch's issues are in the book when
it ends. A batch it could not finish is on the round still: send a Claude agent, with the prompt
`issue queue` printed.

## A second look at the print

Before anything is settled, whatever is said of how a few words are printed goes to a reader who
is told nothing:

    uv run harness reading blind --raised --all --root ROOT

prints a prompt for each `blind-reader`, to be sent as it stands: they can open nothing but the
pictures it names. Their answers are kept under the issues.

## Settle each issue

    uv run harness issue review ROUND --by model:NAME --root ROOT

lists them with the words round each, what the second reader saw and **who settles it**. You
never settle one you filed. Read every one. Where it is about more than a few words, or the
second reader saw something else, open the scan yourself.

**What the lexicon says** has no `--accept`: put the new wordings you agree with in one table,
`ruling change FILE --by model:NAME`, try it, read every row beside the old one, then `--commit`
and close the issues with `--fixed`. A wording that is new still needs a reader who did not write
it (`ruling review`).

**Yours**, at `#llm`: a misprint in an ordinary word, a link on its line, a spelling added to an
entry, a language, a page join, English. Dismiss a comma or a wording the author may have
chosen: a misprint is a slip of the press. A number that is wrong as a fact, a year or a page,
is the editor's, with what the rest of the book says of it.

    uv run harness issue answer ID --accept --by model:NAME --commit --root ROOT

or `--dismiss WHY`. **The scan decides between a misprint and a misreading**: one a list-reader
filed as `misprint` is a misreading where the second reader saw the word right.

**The editor's**: a misreading, anything in a native word, a picture, an entry they approved,
and whatever would change a ruling of theirs. Say what you found, and leave it:

    uv run harness issue answer ID --yours 'the scan has: …' --by model:NAME --commit --root ROOT

It stays marked on its page, and no reader raises it again. The editor's own issues are theirs
to close, whatever the agents replied.

**The words a spelling batch called good** are read over like any ruling, `ruling review ROUND`.

**Ask the editor about many at once.** Give them the command to run:

    uv run harness issue edit ID ID:KIND=TEXT … --root ROOT

It opens the issues you name in the browser, ticked, each with its line of the scan, what it would
read, its paragraph and what was said of it, and they accept those they leave ticked. Name only
what you have looked at yourself (`issue look` puts the same lines on one image for you) and would
say yes to: what is a real choice is asked by itself, in words. The agents of a round ask nothing.

## A fault that could happen twice

Search the whole book for it (`text grep`, `entity occurrences`) before you settle the one in
front of you. Where it recurs, or the code makes it, it is one bead (`bd create`) and its issues
say so: `--yours 'plektron-xyz'`. Where a list should have shown what a page reader tripped
over, mend the list.

## What a round misses

    uv run harness issue twice PP-NNN … --by model:NAME --commit --root ROOT

lays out a copy of the book with no issue in it and prints the prompt for readers who set the
same pages against the scan in full. When they are done, put `issue list --all --state any
--root COPY` beside the book's own. What only the copy has was missed: check it on the scan,
file what holds, and count it against the list or the reader that should have caught it, with
punctuation apart. `issue twice --clear --commit` takes the copy away.

Do this on a book's first pages, about 30 in whole sections with tables, lists and notes among
them, and **stop there**: bring the editor what was found, wrongly raised and missed. How much
of the rest is read, and what share in full, is theirs to say. `issue twice PP-NNN … --one-in N`
draws the share, single pages from all over; lay it out before the round it measures is settled.

## When it is done

`issue reconcile ROUND` says the round is finished. Then `tei validate --all`, and tell the
editor what waits for them: `issue list --all --state yours`.
