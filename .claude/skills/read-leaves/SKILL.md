---
name: read-leaves
description: Find what is on each leaf of a scanned book with models, before OCR or zoning — which leaves are not text (plates, blanks, covers, maps, apparatus), where the pictures and captions are, and what the captions say. Dispatches leaf-reader agents, gates their verdicts, puts them into the text unreviewed, sends a share to a second reader, and brings the editor what is left to settle. Use for the first pass on a new volume, or on /read-leaves. The contract lives in the leaf-reader agent, not here.
---

# Say what is on each leaf, with models

**This is the coordinator's document.** The contract is `.claude/agents/leaf-reader.md`,
whole, for every text; do not restate it here. Why the pass is shaped as it is:
`docs/decisions.md`, "A leaf leaves the text on two witnesses, and no question holds a page".

It runs **first**. OCR and zoning read a raster with the pictures painted out, so both wait
for it.

## The loop

With `--root <text>` on each:

    uv run harness leaf queue --all             gives each leaf the pictures its PDF places,
                                                writes the queue, prints THE prompt
                                                (a page with no picture placed and no mark
                                                taller than type is left out: nobody need read it)
    …spawn ceil(n/8) leaf-reader agents with that prompt, unedited and identical,
      staggering the first launch about ten seconds…
    uv run harness leaf reconcile PP-NNN ...    what came back
    uv run harness leaf check --all            the gate
    uv run harness leaf accept --all --commit   into the text, unreviewed; and the raster
                                                everything after this reads
    uv run harness leaf twice --commit          a second copy of the book, and THE prompt
    …spawn as many fresh leaf-reader agents as it says, with that prompt, unedited…
    uv run harness leaf twice --commit          home again; what two readers call a plate
                                                leaves the text here

Nothing waits for the second readers but the leaves they were sent: go on to `lines predict`,
`zones predict` and `/review-zones`.

**Look over the leaves nobody was sent**, `leaf sheet --all`: a cover, a list or a blank among
them goes to a reader by name (`leaf queue PP-NNN ...`) or to the editor, and so does a picture made of
small marks, a star chart or a family tree, which the rule cannot see. The book's own list of
illustrations is the other check: every figure in it has a caption on some leaf that was read.

**Then bring the editor what is left**, together and with your own reading of each:

    uv run harness leaf doubts --all            the open questions, and every leaf out of
                                                the text on agents' word alone
    uv run harness leaf sheet --unanswered      those and every other leaf a reader called
                                                something but text, to look over

`leaf edit` shows them the same questions on the leaves themselves; `leaf answer` records what
they say here, and is run only on their word.

**The editor may do any leaf, or the whole book, by hand** in `leaf edit`, before the readers
or after them. A leaf they have marked done is refused to the queue.

## After the batch

1. A failing verdict is the agent's to fix only while it is running; afterwards delete the
   file and queue the leaf again.
2. **Read a few verdicts against the scan yourself**, and every row of `leaf doubts`. A short
   book is looked at whole, `leaf sheet --all`: the share read twice at random (`read_twice`,
   one leaf in twenty) comes to one or two of fifty, and says nothing of how good the rest is.
3. Once the text is in, `apparatus runs` warns of page numbers no leaf answers to. Look at the
   leaves between their neighbours: `leaf answer PP-NNN --folio N`, with `--unprinted` where the
   leaf counts and prints nothing.
4. A caption's text cannot be corrected in `zones edit`, only in `leaf edit` or by
   `leaf answer --item N --text`.

**A book from a DjVu** (`docs/rasters.md`) goes through as any other. The one tried so far,
52 leaves, has no pictures: no leaf that sets a photograph beside type has come out of a DjVu
yet, and `scans import-djvu` refuses one.

**A book that comes as flat scans** has no photographs to propose from and no bitonal
layer; `.claude/skills/train-figures/SKILL.md` says what is kept for it.
