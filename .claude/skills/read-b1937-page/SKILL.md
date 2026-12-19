---
name: read-b1937-page
description: Dispatch and check a batch of readers over Bogoraz 1937, «Луораветланско-русский словарь». Use when reading pages of the 1937 Chukchi–Russian dictionary into scratch/chukchi/b1937-md/entries/, or on /read-b1937-page. The reading contract itself lives in the b1937-reader agent, not here. Not a Bogoras corpus pass — nothing it produces may enter gt/ or tei/.
---

# Run a batch over the 1937 dictionary

**This is the coordinator's document. The reading contract is not in it.** It
is the body of `.claude/agents/b1937-reader.md`, for the reason
`read-moll-page` gives: an agent's system prompt is the only context siblings
share. **Do not restate any of it here.**

The contract is a **pilot**, amended after each batch from the readers' reports
of where it did not fit. That section of every report is the batch's most
useful output; read it before adjudicating anything else.

Rasters, encoding and the page range: `scratch/chukchi/b1937-md/README.md`. The
tool for every step below is `scratch/chukchi/b1937.py`; `--help` lists its verbs.
Which pages are keyed is the `entries/` directory itself.

## Before dispatch

- **Start the session at the repo root.** The guard hook resolves against
  `$CLAUDE_PROJECT_DIR`, and so does the agent's memory. From `scratch/` the hook
  path does not exist and **the guard silently never runs**: no reader is blind
  to the text layer, and nothing says so.
- **Dispatch with the shell at the repo root.** Readers inherit the
  coordinator's working directory. From `entries/` the zoom command's
  relative path does not resolve, and a reader then reads the whole page
  unzoomed (batch 14). The guard now also accepts the absolute path, but the
  memory and raster paths a reader builds are still relative.
- **An edit to the agent file reaches readers only after a restart.** If the
  contract was amended this session, the next batch runs the old one.
- Pages are `b1937-NNN`, the PDF page; the body is 049–212. **The contract's
  examples come only from pages already keyed and checked.** An example taken
  from an unread page would show that page's reader a reading of its own page
  — one that no second witness has checked. Any new example follows the same
  rule.
- **Prefer a contiguous run.** It exercises the seam, which scattered pages
  never do.

One `b1937-reader` per page, all in one message, page named in the prompt:

    Your page is b1937-NNN. Its raster is scratch/chukchi/b1937-scans/b1937-NNN.png;
    write scratch/chukchi/b1937-md/entries/b1937-NNN.md under your contract.

## When they come back

    uv run python scratch/chukchi/b1937.py normalize REF...            # report
    uv run python scratch/chukchi/b1937.py normalize REF... --commit
    uv run python scratch/chukchi/b1937.py check REF...
    uv run python scratch/chukchi/b1937.py witness REF...
    uv run --with rapidfuzz python scratch/chukchi/b1937.py moll REF...      # derived words vs Moll headwords
    uv run --with rapidfuzz python scratch/chukchi/b1937.py chukchee REF...  # every word vs The Chukchee, spelling only
    uv run python scratch/chukchi/b1937.py order            # stem headers across the run, in the book's collation

What `check`, `witness` and `order` are witnesses to (`moll` and `chukchee` are cross-witness joins,
for linking, not for checking a reading):

- **`check`** reads the book's own redundancy. Its **stem-pair** warning is
  the strongest signal it has: a stem printed in both vowel rows that does not
  map is a misread letter more often than a misprint (a blotted `ii` keyed `il`
  was caught this way). A harmony warning alone is weak — loans and `u` forms
  fire it constantly.
- **`witness`** compares the Russian against the PDF's text layer, and only the
  Russian: on the Chukchi the layer is no witness. Most disagreements are the
  layer's own garbles. A **long `keyed only` run** is a stretch the layer does
  not have (a lacuna), and there the scan is the only check: read the block
  yourself. On the Chukchi the layer cannot say which letter, but it can say
  **how many strokes**: for `ƅl` against `ƅll`, or `m` against `n`, its line
  (`pdftotext -f N -l N -layout` on the PDF) counted the uprights without
  knowing the language, and twice settled what a 4× crop did not.
- **`order`** files every stem header by the book's collation (front matter,
  p. V) and checks each `см.` target against the headers and derived words. A
  misread first or middle letter sorts out of place or orphans a cross-reference
  even when the page reads smoothly: on its first run (2026-12-18) 12 of 16
  out-of-order headers were misreads (`ŋaa` for `paa`, `ororo` for `opopo`).
  It sees stem headers only — derived words are ordered by currency, not
  alphabet. Pairs the book itself misfiles go in `b1937-md/_order_exempt.md`,
  with the reason; they still print.
- **The reports.** A reader that says it guessed without marking `{?}` has
  told you where to look; a reader that reports no doubt on a poor raster has
  not. A report of two or three zooms for a whole page means the page was read
  from the overview: set the file aside and dispatch a second reader, then

      uv run python scratch/chukchi/b1937.py compare REF path/to/first-attempt.md

  lists every row where the two readings part, for the text layer and the scan
  to settle. Agreement is not proof; disagreement always marks an error.

Then the seam: each page's `head:` against its first and last stems, the
rows before a page's first header against the previous page's last stem, and
the folios for a gap.

## Adjudicating

The editor rules on the scan: show the crop and the keyed row side by side
rather than describing either. A ruling goes into the row's `note` with
`(editor, date)`; a coordinator fix that two witnesses agree on (the scan and
the text layer) is marked `(coordinator)`. A reader failure mode that is a
letterform lesson goes in the agent's memory, so the next reader loads it; one
that is a rule gap is a contract edit.

**The entry files are NFD.** An `Edit` whose anchor contains a precomposed
accent will not match. Anchor on unaccented text, and run `normalize --commit`
after any hand edit. `sed` reads byte escapes (`a\xcc\x81`) but `grep` does
not, so a `grep -n` meant to find a row's line number comes back empty. **Never
pass an unchecked line number to `sed -i`**: an empty `${n}s/…/` address edits
every line, and on b1937-181 it overwrote the whole note column. Test `[ -n "$n" ]`
first, or anchor the substitution itself.

## The English

Last, after keying and the cross-witness joins. The contract is the
`b1937-translator` agent (`.claude/agents/b1937-translator.md`); its output is
`b1937-md/en/b1937-NNN.en.md`, one row per glossed row, filed by line and by a
digest of the Russian (`en-units` lists both).

    uv run python scratch/chukchi/b1937.py en-units REF...   # the worklist
    uv run python scratch/chukchi/b1937.py en-check REF...   # the gate

Size: about 1,400 characters of Russian a page, so one translator takes a run
of about fourteen pages, model id and date in the prompt:

    Your pages are b1937-NNN through b1937-MMM. Model: <id>. Date: <date>.

**Serially, one run at a time**, not a parallel batch: the output is open
enough that a run teaches rules, and a run takes minutes. Between runs, fold
what it taught into `b1937-md/translation-conventions.md` — the word table
from the report's **Choices**, a shape rule from a doubt that recurs — which
the next translator reads first. That file, not the contract, is where a
convention goes: it reaches the next run without a restart.

`en-check` checks form, never sense: the Chukchi carried verbatim, no Cyrillic
left, the `‖`/`{?}`/sense-number counts. A re-keyed gloss turns its English
**stale** by digest, and stale English is re-translated, never edited to fit.
The doubt notes are the pass's second use: a translator reading the Russian
closely is a witness to its misreadings, so check each doubt against the scan
before the English is trusted. **Read the row's `note` first**: a word the
translator doubts may already carry a ruling against the scan (165's
`охончательно`, ruled as printed, was nearly "corrected" back to the text
layer's `окончательно` off a 3× crop; at 5× it is plainly `х`). The text layer
corrects as it reads, so where it alone disagrees with a careful note, the
note stands.

## If you are reading a page yourself

You are not a `b1937-reader`, so you do not have the contract: read the agent
file and follow it as written. Its blindness rule assumes the guard hook, which
fires only for the subagent; by hand, keeping off the PDF's text layer is yours
to do.
