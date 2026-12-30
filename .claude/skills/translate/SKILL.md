---
name: translate
description: Put a book whose prose is not English into English with models — dispatch translator agents over whole tales, then english-editor agents who smooth what came back as an English text, read each edited tale beside the old wording, and bring the user what is left. Use when translating a book, going over English already made, marking names the English has not caught up with, or on /translate. The contracts live in the translator and english-editor agents, not here.
---

# Putting a book into English

ROOT is the book, for example `jesup/bogoras-materials`; every command takes `--root ROOT`. The
unit, its digest, its rank and its marks are `docs/multitext.md`, "The English translation".

    uv run harness translation open --all --root ROOT

says what is left, by kind. Two passes, each a round of agents: the **translator** puts a
tale into English from the text; the **english-editor** then edits it as an English text.
You read what the second one changed.

## Before a book's first round

1. **The pages are current**: `tei generate --all`. A block is known by its source, so
   English made from a page that changes afterwards has to be made again.
2. **`config/translating.md`** says how this book should sound, how its names are spelled and
   what its references mean. Write it with the user, from a tale or two done as samples. What
   holds for every book in the workspace goes in the workspace's own `config/translating.md`,
   which is read first.
3. **The words that come back** (parts of a tent, clothing, kinds of sledge, classes of
   spirit) get rows in the dictionary before the round goes out: `translation word WORD "the
   English" --by model:NAME --commit`. Where another book of the workspace has the thing in
   English already, use its word: `text grep` there. You look; the agents never open another
   book.

## A round

    uv run harness translation queue ROUND --all --agent translator --by model:NAME --commit --root ROOT

A batch is whole tales, short ones together, a long one split only where the print numbers
its parts. NAME is the model the agents run on: the id `opus` in their
frontmatter means today, not the one it meant when the last round went out. It prints one prompt: send it
unedited to as many agents as there are batches, about ten at a time, all in one message,
`subagent_type` the agent's own name. An agent type made after this session started is not
there yet: ask the user to restart rather than send another agent told to read the contract.

    uv run harness translation reconcile ROUND --root ROOT

says what came back and what of it has no answer. A batch taken by an agent that is gone is
offered again with `--release --commit`. Then the same with `--agent english-editor`, which
takes a tale once all of it is in English. Any number of rounds may run at once.

## Reading it over

    uv run harness translation review ROUND --by model:YOU --root ROOT

writes out one batch, the old wording above the new wherever it was changed. **Read every
block of it, as a reader would.** You are looking for two things:

- **An edit that changes what happens**: who does it, to whom, in what order, whether it
  happened; an explanation or a link the old wording did not have. Smoother is not a reason
  to keep it.
- **English that still trips.** Set it right yourself.

It is not a check against the source. Answer in a file, a heading for each block or several
that take one word, and `## the rest` for those you name nowhere:

    ## 1-226.1
    @was

    ## 1-226.4
    The sentence as it should read.

    ## the rest
    @right

    uv run harness translation review ROUND --by model:YOU --answers BATCH FILE --commit --root ROOT

`@was` puts the old wording back. Nobody is handed what they edited
themselves: on the model the editors ran on, read as `model:NAME/reads`. Read the
dictionary rows the agents proposed as well: `ruling list dictionary --review mz`.

**If an editor's changes keep going wrong the same way**, stop the round, and mend the
contract or `translating.md` before the next. One batch's slips are not a rule.

## What to bring the user

- A sample first: a tale's old and new wording side by side, before a whole book is edited.
- `open --kind source`: places where the source itself looks wrong. Look at the scan
  (`reading zoom`), and bring the misprints and misreadings, never the untouched list.
- `open --kind doubt` once you have tried to settle each yourself.
- `open --kind yours`: a block they had worded, whose source was corrected since.

They may read no word of the source: gloss what you quote. The English stays `#llm` whatever
is read over, and the page says so.

## After entries or words are added

A name that gets an entry links in the source at once, and finished English that mentions it
fails `translation check` until it marks the name. That is the check working. A few:
`translation mark BLOCK PRINTED WORDS --by model:NAME --commit`. Many: an english-editor
round, which takes every tale with a name not marked.
