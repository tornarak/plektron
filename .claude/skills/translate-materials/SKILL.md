---
name: translate-materials
description: Translate pages of Bogoras's 1900 «Матеріалы» (jesup/bogoras-materials) into English — dispatch a batch of translator agents over the pages `translation pending` lists, gate what comes back with `translation check`, and hand it to the editor. Use when translating the 1900 Materials, filling in its English, or on /translate-materials. The contract lives in the translator agent, not here.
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

Each row is a run of consecutive pages. Split the runs into batches of **about
five pages per agent**, keeping consecutive pages together, since a translator
reads its neighbours' edge blocks for sense. Send **ten agents at a time**, all in
one message, `subagent_type: translator`. Each prompt names:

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

## After a batch

    uv run harness translation check --all --root jesup/bogoras-materials

Exit 0 is the gate. Then report to the editor: pages done, units translated, and
every `doubt` note, ref by ref (`jq` over the batch's files). Spot-read two or three
pages in the view (`harness edition serve --root jesup/bogoras-materials`)
with the source toggled on. The editor reads no Russian, so what they can judge is
the English and whether the native forms came through. Say that plainly rather
than implying the translation has been checked.
