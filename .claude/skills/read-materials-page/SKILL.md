---
name: read-materials-page
description: Read pages of Bogoras's 1900 «Матеріалы» (jesup/bogoras-materials) into review/PP-NNN/proposal.json — dispatch a batch of materials-reader agents off the queue, check what comes back, put the readings into the text unreviewed, and bring the editor what two readers could not settle; or do one page yourself. Use when reading, proposing or "doing" pages of the 1900 Materials, or on /read-materials-page PP-NNN. Not The Chukchee's pass — that is rebuild-groundtruth.
---

# Read pages of the 1900 *Materials*

The stores are under `jesup/bogoras-materials/`; run every command from the repo
root with `--root jesup/bogoras-materials`, which is where the readers inherit it.

**The reading contract is `.claude/agents/materials-reader.md`, whole**: the pass,
the keying conventions and the editor's rulings. It is not repeated here. To do
a page yourself, follow it as written, skipping only `reading claim`.

**Dispatching a batch** is `dispatch.md` beside this file: `reading queue`, one
`materials-reader` per page with the one prompt it prints, `reading reconcile`. The
text's manifest names its reader (`project.json` `reader`), which is how those
verbs know this track from *The Chukchee*'s.

## Checking a batch, before it goes in

The readers cannot see each other, and the editor reads no Russian, so this is
the last look a Russian line gets. Per page:

- `reading check REF` exits 0, and `corpus normalize` is clean on the batch.
- `reading blind REF`, its prompt sent unedited to one `blind-reader` a page, reads over
  every word a reader kept (`as_printed`) or doubts (`doubt`). Run it again when they return.
- Every `doubt` is one the contract allows: a mark or letter the rules do not
  cover, or a native form the scan leaves open. A `doubt` on a ruled letter, or
  on Russian, is the reader handing its work on: settle it at the scan.
- Every line whose text departs from both copies has a reason a reader of the
  note could check. A native form that both copies agree on and the reader
  changed is the place to zoom yourself.
- **Zoom every `ӄ Ӄ ӈ Ӈ ђ Ђ` in a native form the reader keyed by hand** — one
  `as_typed` does not cover with a key — whether or not it carries a doubt. The
  readers have the ҕ-shape rule and still miss it: the editor's go-over of the
  2026-11-21 batch turned four of them to `ђ`/`Ђ` (1-063 l11, 1-103 l16 and l29,
  1-172 l13), none of which the check had zoomed, against five ђ/ӄ calls the
  check did zoom and found right. A form typed from a key is the ratified
  spelling and needs no second look for its letters, **unless its line carries a
  `doubt`**. A key typed over a letter the reader doubted is a contradiction:
  the contract forbids a key where the scan leaves the form open. Read that
  letter yourself and key what the print sets. 1-220 l4 reached the editor as
  the key `Кэ́lє` with a doubt on its vowel; the print has `Кє́lє`. Read each
  against the glyph key under the sheet (`reading key`; at 4× name the set,
  `--key q` or `--key Q`), which is the face's print, not a description of it.
- **A lone mark is a speck until its shape and seat match the face's accent**,
  which is the key's set `a` under every 2× sheet.
  An acute here is a tapered slant centred over the letter it marks; a grave
  mirrors it. That letter may be a consonant (`н̀` in `Та́н̀ӈен`, `р̌` in
  `ја́нр̌а-ка́lат`), so the seat is any letter, not only a vowel. A mark
  off-centre, round, or between letters is not keyed on the
  coordinator's 2× alone: key without it and say what was seen in the note.
  The editor ruled specks on both such marks in the 2026-11-24 batches: 1-066
  l21 «припекѣ», which the coordinator keyed as an acute, and 1-082 l21 `таӈ`,
  whose dot a reader keyed and the coordinator let stand.
- **Every `н` and `п` in a native form gets a corpus check** (the editor,
  2026-11-29; the contract's rule, run again across the batch).
  `reading check --pool` folds the pair (`en-pe` in `config/marks.json`), so its
  `conflict` rows are the batch's н/п spellings against the store and against
  each other; `reading check --text` is the same over all of `gt/ocr/`. For each
  form, look up both spellings and the stem, and read the counterpart. A split
  goes to the editor as a `doubt` naming both spellings and their pages, and the
  editor keys what the print sets: the check finds the question, it does not
  answer it. The first census (2026-11-29, 245 finished pages) raised three:
  `ђрэ́н` 1-163 l13, ruled `ђрэ́п` (1-256 l36, and the plural `ђрэ́пыт` four
  times); `Пэрру́нэр` against `Пэрру́пэр` on one page (1-273 l12, l32), both kept
  as printed; and `һѵні́lыт` 1-257 l36 against 1-086's `ђѵпі́lын`, kept, which
  only the stem lookup reached, since two letters differ.
- The same name across the batch's pages is spelled one way, or the difference
  is in a `doubt`. Readers in one batch do not see each other's forms, so this is
  the only place two spellings meet before the editor's queue.
- No block of boxes sits a line off its print. `lines gaps` shows it as a
  full-width band in the text column: one printed line with no box, and one box
  of the block on blank paper or a rule. Give it its box
  with `lines add`; then `reading shift REF FIRST LAST --into N --move down|up` moves
  the block's entries, and `reading set` gives the vacated box `artifact` and
  why. `1-432`, `1-342`; a sweep on 2026-12-01 found `1-361` and `1-423` (body)
  and `1-363` (footnotes) among the unread pages. Draw the page first: a block
  only *half* a line high (`1-387`'s footnotes) has every box on its own line,
  needs no shift, and its bands are ruled covered by the box beside them.

Then `reading accept REF … --by model:NAME --commit`, NAME being the readers' model: the
pages go into the text at `#llm`, their misprints and kept spellings into the rulings, and
nothing waits for a human. **Accept a batch before dispatching the next**: the next lookup sees
its words, as unconfirmed ones.

Then `reading twice --commit`: a share of the pages goes to a second reader told nothing of
the first. It prints the text to send, whose root is a copy of the book without the first
readings; run it again when they return. Nothing waits for them.

## What the editor is brought

`reading doubts --all`: a word or a line two readers read differently, and a misprint in a native
word, first; misprints in the Russian after them, which already show. The editor reads no
Russian, so say in English what each word means and what each reader saw. `reading edit` shows
the same questions beside the scan and saves each answer as they give it: run it in the
background and hand over the URL. Each native word stands there with its standing against the forms
other pages confirmed: ✓ *seen*, ≠ a near miss with the confirmed spelling beside it (where
to look on the scan), ⊕ a hyphened compound new whole whose every part another page
confirmed (two such parts do not confirm the compound), or *new*. Only Bogoras's hyphen
splits a form: an unhyphened word is never cut into elements (the editor, 2026-11-17).

`reading answer REF LINE … --commit` records what they say to you instead. **Read every note the editor writes**: a
note is often a request ("corpus check again", "scan for barred l occurrences"), and is
answered before the next batch (the editor, 2026-11-24).
