---
name: read-apparatus
description: Read what a book prints about itself — its Contents, its list of illustrations, the works it cites, the key to its letters — with two agents a list, put it into the edition's stores as a model's, and bring the editor the letters to rule and whatever the two made differently. Use for the third step of a new book, after its leaves are named and before anybody reads a page; when `reading queue` refuses over letters nobody has ruled; or on /read-apparatus. The contract lives in the apparatus-reader agent, not here.
---

# Read the lists a book prints about itself

**This is the coordinator's document.** The contract is `.claude/agents/apparatus-reader.md`, whole,
for every text; do not restate it here. The stores and the shape of a reading are
`docs/apparatus.md`, "Reading a printed list".

**It makes** `edition/toc.json`, `loi.json`, `authorities.json`, `alphabet.json` and `runs.json`, and
from the letters `config/keying.json` and `config/handle.json`. **It needs** the scans and the
leaves' kinds (`/read-leaves`); it can go on beside lines and zones. Everything after rests on it:
headings, page references, how many pictures to expect, which characters exist. So **every list is
read twice, none by sample**, by two agents who see neither each other nor any answer.

## What it takes for granted

Look at each list yourself before dealing it out, and settle:

- **Which leaves each stands on.** A key to the letters is often a note at the foot of a page of
  text, not a leaf of its own; name that leaf all the same. It stays a page of the text.
- **Which Contents is the book's**, where it has two. A volume's list of its parts is no Contents of
  one part: that leaf is text (`leaf answer PP-NNN --kind text`, the editor's word).
- **Whether the book has a key at all.** One that says "as in my other work" means that work's
  letters, and adds only its own.
- A list that is not in Latin or Cyrillic letters, or is set in several columns that read across,
  has not been tried.

## With agents

With `--root <text>` on each, for each list the book has (`contents`, `illustrations`, `works`,
`alphabet`):

    uv run harness apparatus queue LIST PP-NNN ...   every leaf it stands on; prints TWO prompts
    …send each prompt, unedited, to one apparatus-reader, the first alone and every other
      about ten seconds after it, all the book's lists together…
    uv run harness apparatus reconcile LIST          brings both home, once both are sound
                                                     (and removes their copies: run it only when both
                                                     agents have reported, or one still at work loses its own)
    uv run harness apparatus check LIST              the gate; its warnings are worth reading
    uv run harness apparatus doubts LIST             what the editor is asked
    uv run harness apparatus accept LIST --commit    into its store, a model's; an open question
                                                     holds nothing

**The alphabet goes last and stops for the editor.** `apparatus letters` opens a page with each
letter cut from the scan beside the character proposed. They rule each one, agreed on or not:

    uv run harness apparatus answer alphabet ITEM --commit                right as proposed
    uv run harness apparatus answer alphabet ITEM --as U+02BB --commit    another character
    uv run harness apparatus accept alphabet --commit                     in force

Until then `reading queue` deals out no page of the book. After it, **run something on each other
book of the workspace**: they share the notation, and a letter that stops one stops all.

**An answer is the editor's and run only on their word**: `apparatus answer LIST ITEM` with
`--field` and `--value`, `--second` where the second reader is right, `--gone`; then `accept` again.
`apparatus approve LIST` is their yes to a whole list.

## By hand

Each file is typed off its leaf, in the shape the other books' have, with no `source.resp`: it is
the editor's then, and no reading is written over it. `apparatus runs` is its gate. There is no
screen for it (plektron-v3i).

## What to look at before the editor does

1. **Read the list against the scan yourself**, all of a short one. Count its entries before you
   look at the readers'.
2. **Two readers who agree can both be wrong the same way**, where the instructions send them
   wrong. Set the lists beside something else: the page a chapter opens on, the figures found.
3. **Where they part, ask what the instructions left open** before asking who misread. So far
   that has been the whole of it (below).
4. **The mark that looks right is the dangerous one.** A raised dot, a turned comma and a quotation
   mark look alike at any size; the readers part on just these. Tell the editor what each choice
   does: what the workspace makes of the character now, whether it can be confused with English
   punctuation, what the book this one follows uses for the same sound.
5. A character turned down becomes a slip for the one ruled, so that whoever types it later is
   told. Look at `corpus rules` for what the letters changed.

`apparatus runs` says `chapter-no-opener` for every chapter until its pages are read, and exits 1.
That is expected here.

## How well it is proved

2026-12-30, on two finished leaves of *The Chukchee* for each list, set beside its own stores:
**illustrations**, 108 entries, both readers right in 107, and the one miss, small capitals inside a
native word, was the contract's; both saw a dot there that the store lacked. **Works cited**, 17
works of 3,500 letters, no letter wrong in any of eight readings; what differed was what the
contract had not settled, a translation under its entry, a rule for an author. The **Contents** and the
**letters** are proved on *The Eskimo of Siberia* alone: 20 entries and 10 signs, the two readers
apart on the two signs that have lookalikes. A long list, a poor scan and a book by another author
are untried.

`apparatus check LIST --known` sets a reading beside the list a book has already. That is how to
try a changed instruction: `queue`, `reconcile`, `check --known` on a finished book, and **never
`accept` there**. A changed agent file reaches no agent
sent out from this session: try it from a new one.

## Write it down

In the book's `volume.md`: which leaves, what the two readers made differently, how each letter was
ruled and why. A mistake that recurs is the contract's: mend it, and read those leaves again with
fresh readers.
