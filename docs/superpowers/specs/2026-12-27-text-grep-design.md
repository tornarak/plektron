# One search over the finished text: `harness text grep`

Approved by the editor, 2026-12-27 (bead `plektron-jzz`).

**Why.** `ocr grep` matched raw lines, so it missed a word cut at a line end (about 4,000
words stand on two lines), any phrase that runs over one, and a corrected word except as
misprinted. It wanted `--store gt --all` nearly every time. Models grepped the XML instead
and got false "not found" answers.

**What.** `harness text grep PATTERN [PP-NNN ...]`

- **Scope**: every page of every book, from anywhere in the repo. `--root` keeps to one
  book, refs to those pages. No `--all`: a search of the whole is what the command is.
- **Text**: the one text (`harness/text.py`): words joined, misprints corrected, notes and
  captions in. A paragraph is one string, across line ends and page turns.
- **Pattern**: a regular expression, NFD, case ignored unless `-s`. `{ke'let}` in it is a
  native form by its key; `{2,4}` stays a repeat count. `^` is a paragraph's start.
- **A hit**: `book, page, line, rank, text, printed`; `printed` only where an erratum
  corrected a word of the hit.
- **Nothing found**: the marked spellings with the same bare letters are listed by key.
- **`--print`**: the lines as they stand, running heads and folios included.
- **Rank** on every hit. A page with no text yet is searched in what lines it has, the
  machine's at `mz`. A leaf ruled out of the text is not searched, and the scope row counts them.
- **Speed**: the built text is kept in `mz/text.json`, as `mz/names.json` is, and gathered
  again when what it is built from changes.

`ocr grep` goes; the old name says where to look. `reading lookup` stays (which checked
spelling does a reader mean) and so does `find` (contents list, bibliography). The English
of the *Materials* is not searched.

**Approaches.** Chosen: a new verb over the built text. Not: `ocr grep` changed in place
(finished text under a group about raw lines); plain text files for ordinary grep (stale
unnoticed; no keys, ranks or print).
