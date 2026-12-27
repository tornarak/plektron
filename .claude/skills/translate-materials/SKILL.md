---
name: translate-materials
description: Translate pages of Bogoras's 1900 «Матеріалы» (jesup/bogoras-materials) into English — dispatch a batch of translator agents over the pages `translation pending` lists, which gate and install their own drafts, check the batch with `translation check`, and hand it to the editor. Use when translating the 1900 Materials, filling in its English, or on /translate-materials. The contract lives in the translator agent, not here.
---

# Translate pages of the 1900 *Materials*

The stores are under `jesup/bogoras-materials/`; every command takes
`--root jesup/bogoras-materials`.

**The contract is `.claude/agents/translator.md`, whole.** It is not repeated
here. The design (unit, digest, rank, disclaimer) is `docs/multitext.md`, "The
English translation".

## Before a batch

The TEI the units are cut from must be current, since a unit is keyed by its
source text. After any `gt/ocr/` correction or generator change:

    uv run harness tei generate --all --root jesup/bogoras-materials

An unchanged page regenerates byte-identical and keeps its English. A changed
block's English stops matching and shows in `pending` as `stale`.

## Dispatch

    uv run harness translation pending --all --root jesup/bogoras-materials

Each row is a run of consecutive pages. **Batch by text: one agent, one whole
text** (a ToC section, `edition/toc.json`), from its first page to its last
(the editor, 2026-12-24). There is no natural unit between the page and the
text: a batch cut mid-text splits one story between two translators, who then
render its recurring terms and its voice two ways and see the other half only
as context rows. Several short texts on consecutive pages may share an agent; a
long one keeps a translator of its own (No. 134 is 20 pages; watch the agent's
turn budget, and split only at a part numeral the print sets, never mid-part).
Send **ten agents at a time**, all in one message, `subagent_type: translator`.
Each prompt names:

- its refs, in order;
- the model id for `producer.model`: the id the `translator` agent runs on
  (its frontmatter says `opus`, which is `claude-opus-5-5` today);
- today's date for `producer.date`.

Nothing else. The agent body is the system prompt: never send a general-purpose
agent told to read the contract instead. If `translator` is not an available agent
type (a session started before the file existed), say so and ask the user to
restart the session.

## Paragraphing English already made

English made before 2026-12-23 is one paragraph per printed block. The same
agent paragraphs it (its contract's "Paragraphing English already made"). Commit
the store first: the commit is what the gate compares against. Each prompt names
its refs, the words **paragraph only**, and that commit's id (`git rev-parse
--short HEAD`). Batch and send as above. After the batch,
`translation check --all --breaks-only <REV>` at exit 0 is the gate.

## Marking entity links in English already made

The English carries the source's entity links as markers (the contract's
"Marking English already made"). English made before 2026-12-24 has none, and a
page whose source gained a link since has one fewer than it needs: `translation
check` fails both on the mention it lists. Regenerate the TEI, commit the store,
then send the same agent with its refs, the words **marks only**, and the
commit's id, batched as above. `translation check --all --marks-only <REV>` at
exit 0 is the gate.

## After a batch

A translator installs each page itself (`translation put --commit`); a
`review/PP-NNN/translation.json` still standing is a page it did not finish.

    uv run harness translation check --all --root jesup/bogoras-materials

Exit 0 is the gate. Then report to the editor: pages done, units translated, and
every `doubt` note, ref by ref (`jq` over the batch's files). Spot-read two or three
pages in the view (`harness edition serve --root jesup/bogoras-materials`)
with the source toggled on. The editor reads no Russian, so what they can judge is
the English and whether the native forms came through. Say that plainly rather
than implying the translation has been checked.
