---
name: read-leaves
description: Find what is on each leaf of a scanned book with models, before OCR or zoning — which leaves are not text (plates, blanks, covers, maps, apparatus), where the pictures and captions are, and what the captions say. Dispatches leaf-reader agents, gates their verdicts, puts the non-text leaves on a contact sheet for the editor, and publishes the boxes unreviewed where the text's ruling allows it. Use for the first pass on a new volume, or on /read-leaves. The contract lives in the leaf-reader agent, not here.
---

# Say what is on each leaf, with models

**This is the coordinator's document.** The contract is `.claude/agents/leaf-reader.md`,
whole, for every text; do not restate it here. Why the pass is shaped as it is:
`docs/decisions.md`, "Unreviewed figures publish, marked; a leaf's kind never does".

It runs **first**. OCR and zoning read a raster with the pictures painted out, so both wait
for it.

## The loop

With `--root <text>` on each:

    uv run harness fig propose --all            the PDF's own photographs, where it has them
    uv run harness leaf queue --all             writes the queue, prints THE prompt
    …spawn ceil(n/8) leaf-reader agents with that prompt, unedited and identical,
      staggering the first launch about ten seconds…
    uv run harness leaf reconcile PP-NNN ...    what came back
    uv run harness leaf verdict --all           the gate
    uv run harness leaf sheet --all             the leaves called something but text

**Stop here and give the editor the sheets.** They say which leaves on them are text after
all; the rest are what they were called. Only their answer removes a leaf from the text, so
never run `leaf mark --commit` before they give it.

    uv run harness leaf mark --all --text PP-NNN --commit
    uv run harness leaf publish --all --commit  under the text's `figures_publish` ruling
    uv run harness views build w-figs-blotted   the raster everything after this reads
    uv run harness zones edit $(uv run harness leaf triage --all --refs)
                                                the editor's share of the boxes, not yours

Then `ocr predict`, `zones predict`, and `/review-zones`. Without the ruling, skip
`publish` and hand the editor every leaf with a picture.

## After the batch

1. A failing verdict is the agent's to fix only while it is running; afterwards delete the
   file and queue the leaf again.
2. **Read a few verdicts against the scan yourself**, and every `open` row: the PDF sets a
   photograph where no picture was boxed, or a caption hangs on another picture than the
   reader said.
3. A caption's text cannot be corrected in `zones edit`. A leaf the editor saves there
   keeps the model's caption, at `#llm`, until `fig restore` puts a ratified one in its place.

**A book that comes as flat scans** has no photographs to propose from and no bitonal
layer; `.claude/skills/train-figures/SKILL.md` says what is kept for it.
