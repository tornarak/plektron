---
name: read-materials-page
description: Read pages of Bogoras's 1900 «Матеріалы» (jesup/bogoras-materials) into review/PP-NNN/proposal.json — dispatch a batch of materials-reader agents off the queue, check what comes back, and hand it to the editor; or do one page yourself. Use when reading, proposing or "doing" pages of the 1900 Materials, or on /read-materials-page PP-NNN. Not The Chukchee's pass — that is rebuild-groundtruth.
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

## Checking a batch, before the editor sees it

The readers cannot see each other, and the editor reads no Russian, so this is
the last look a Russian line gets. Per page:

- `reading check REF` exits 0, and `corpus normalize` is clean on the batch.
- `reading blind REF`, its prompt sent unedited to one `blind-reader` a page, reads over
  every word a reader kept (`as_printed`). Run it again when they return: a row that does
  not agree goes to the editor with both readings.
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
  answer it. The first census (2026-11-29, 245 restored pages) raised three:
  `ђрэ́н` 1-163 l13, ruled `ђрэ́п` (1-256 l36, and the plural `ђрэ́пыт` four
  times); `Пэрру́нэр` against `Пэрру́пэр` on one page (1-273 l12, l32), both kept
  as printed; and `һѵні́lыт` 1-257 l36 against 1-086's `ђѵпі́lын`, kept, which
  only the stem lookup reached, since two letters differ.
- The same name across the batch's pages is spelled one way, or the difference
  is in a `doubt`. Readers in one batch do not see each other's forms, so this is
  the only place two spellings meet before the editor's queue.
- No block of boxes sits a line off its print. `reading gaps` shows it as a
  full-width band in the text column: one printed line with no box, and one box
  of the block on blank paper or a rule. Give it its box
  with `reading add`; then `reading shift REF FIRST LAST --into N --move down|up` moves
  the block's entries, and `reading set` gives the vacated box `artifact` and
  why. `1-432`, `1-342`; a sweep on 2026-12-01 found `1-361` and `1-423` (body)
  and `1-363` (footnotes) among the unread pages. Draw the page first: a block
  only *half* a line high (`1-387`'s footnotes) has every box on its own line,
  needs no shift, and its bands are ruled covered by the box beside them.

Then the editor reviews the batch **in two passes, doubts first** (the editor,
2026-11-21):

1. `reading review --doubts REF …` — every `doubt` line of the batch on one
   document, each under the reader's note, each needing a ruling. A doubt read
   mid-page is one the editor has to carry through everything else on it; here
   it is the only question on screen. The save is a *partial* decision.
2. `reading review REF …` — each page whole, in its natural flow, with the doubt
   rulings shown as decided. This save completes the decision.

**Never hand over one pass without the other**, and say in the hand-off which
one is open. A page with only its doubt pass saved stays in the queue and
`restore` refuses it.

**After each save, read every note the editor wrote**, not only the edited
lines: each `decision.json` note that differs from the proposal's (the
editor, 2026-11-24). A note is often a request — "corpus check again", "check
graphs", "scan for barred l occurrences" — and one asked in the doubts pass is
answered before the page pass opens. Report each with what you did about it.
1-083 l6, 1-107 l16 and 1-146 l9 asked for checks across three batches, and none
was read until the editor said so. Then `reading restore … --commit` once the
editor has saved the second pass. **Restore before dispatching the next batch**: the next lookup
sees only restored pages.

## What the editor does with it

The editor's queue on a page is its `doubt` lines and the forms in `native`,
nothing else. Each native form is a model's reading until the editor ratifies it
against the scan (`#llm` until then, whatever both copies say). What a page
contributes to this text's own dictionary is its `native` list, with the gloss
where the prose gives one, in a `semantic` note.

`harness reading review` shows each line's `native` forms and confines the page's
queue to those lines, the `doubt` lines and any line outside the prose alphabet;
the standing prose is shown dimmed and never saved as the editor's. Its keyboard
is this text's `config/keyboard.json`, phonetic Cyrillic with the notation's
letters (`>` types the circumflex). Each native form carries its standing against
the forms other pages ratified: ✓ *seen*, ≠ a near miss with the ratified
spelling beside it (where to look on the scan), ⊕ a hyphened compound new whole
whose every part another page ratified (each part's spelling named; two ratified
parts do not ratify the compound), or *new*. Only Bogoras's hyphen splits a form:
an unhyphened word is never cut into elements (the editor, 2026-11-17). A page is in the index
once restored, so restoring after each review session is what grows it.
