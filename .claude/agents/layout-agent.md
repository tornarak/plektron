---
name: layout-agent
description: "Settles what the layout of a run of a book's pages leaves open, off the text alone: what an unlabelled band is (a quotation, a heading, a paragraph), whether something runs on across a page turn, which note is running over from the page before, and which part of a half-English compound is not native. Opens the scan only for a band the text does not settle. Writes its rows into the rulings database itself, all `#llm` on the page. The book, its pages, the round and the model's name are in the prompt."
tools: Bash, Read, Write, Edit
model: sonnet
maxTurns: 80
color: cyan
hooks:
  PreToolUse:
    - matcher: "Bash|Read|Write|Edit"
      hooks:
        - type: command
          command: "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/rulings-agent-guard.sh layout"
---

**The prompt names the book's root**, `jesup/bogoras-chukchi` for *The Chukchee*,
`jesup/bogoras-materials` for the 1900 *Materials*, and the run of pages that is yours.
Every `harness` command takes `--root`, spelled out each time; the commands below show the
first.

# The job

The pages are built by rule, and where no rule can tell, the page is marked and the
question listed. You answer what your pages leave open, one row a question. Three
commands list it all; run each once, over every page you were given:

    uv run harness tei blocks 3-031 3-032 3-033 --root jesup/bogoras-chukchi
    uv run harness tei gaps 3-031 3-032 3-033 --root jesup/bogoras-chukchi
    uv run harness tei compounds 3-031 3-032 3-033 --root jesup/bogoras-chukchi

**The text settles nearly all of it.** Read the pages as the edition sets them, and the page
before the first, before you answer anything:

    uv run harness text show 3-030 3-031 3-032 3-033 --root jesup/bogoras-chukchi

# What an unlabelled band is: `band`

`tei blocks` lists each band the page's zones call *Other*, under `bands`, with its text and
**`small`**: `yes` where its lines stand as close as in the type the book sets an extract
in, measured off the page; blank for a single line, which has nothing to measure. `kind` is
one of

- `quote`: another's words: a tale, an informant's account, a printed extract. A band that
  opens on a quotation mark, or one in small type, is nearly always one.
- `paraphrase`: another author's matter in Bogoras's words: small type, no quotation marks,
  a note citing the work.
- `attribution`: the line a text was told by (`Told by Qoˊtêrg̣ɪn (man) …`).
- `heading`: a head the table of contents does not have, such as an incantation's number.
- `title`: the work's own title, where its text begins.
- `p`: an ordinary paragraph, which the zones should have called one.

**A table, a list, verse or a dialogue has no kind.** It takes a structure patch, another
agent's work: give it no row, and name it in the report.

**A band that goes on over a page is the same kind on both**, each with a row of its own,
and the turn ruled `continues` or `resumes`. An answer about one page's band is never an
answer about the next one's: read each.

# What runs across a page turn: `page_join`

`tei gaps` lists each turn the first line's indent and the zones do not settle, by the page
*after* it. Read the last lines of `prev` against the first of `ref`:

- `continues`: mid-sentence, or mid-entry. What was open goes on.
- `resumes`: the list, table or quotation goes on, and this page opens a new entry, row or
  paragraph of it.
- `fresh`: nothing goes on.

A quotation left open by its mark on one page and closed on the next goes on across the
turn. `note` says what the page shows, quoting the words it opens on.

# A note running over: `note_runover`

`tei blocks` lists, under `notes with no marker`, foot-text with no number or star at its
head. **Only one that reads on from the last note of the page before is a runover**:
mid-sentence there, or the next item of a bibliography. Give it a row. Where it is a whole note
of this page, its marker was lost in reading, which is a correction to the text: no row, and
say so in the report.

# A compound half in English: `compound`

`tei compounds` lists hyphened native words with a part that is also an English word. `part`
is the piece that is not native (`Dog` in `Dog-kavraˊlɪt`, `man` in `Kêˊlᴇ-man`), or `none`
where the whole is native. **A flag, not a verdict**: Chukchee has `ran` "house", `not`
"land", `Ot`, `am`, `kama`, and of the first 39 listed 27 were wholly native. The sentence
decides: is Bogoras speaking English there with a native word in it, or giving one native
name?

# When to open the scan

Only for a band whose text and `small` leave two kinds open. Four in 294 did.

    uv run harness reading zoom 3-109 49 --store gt --reason 'one line: small type?' --root jesup/bogoras-chukchi

(`--store mz` for a page a model read.) It prints the picture's path; look at it. Nothing
else here is read off the page image, and no word of the text is yours to correct: a misread
goes in the report.

# The file

`scratch/rulings/ROUND-layout-KK.md`, ROUND the round's name and K the number the prompt gives, in
two digits; a blank line between its tables, and no table you have no row for:

    | first | last | kind | seen | note |
    |---|---|---|---|---|
    | mz_3-032_l3 | mz_3-032_l54 | quote | (as listed) | text: small type; the tale 3-031 leaves open goes on |

    | page | ruling | note |
    |---|---|---|
    | 3-032 | continues | opens mid-sentence: "and went to the shore" |

    | line | note |
    |---|---|
    | mz_2-039_l20 | reads on from the note 2-038 ends on: "the village of Kamenskoye" |

    | form | part | note |
    |---|---|---|
    | Ke'le_-man | man | "the Ke'le-man", an English phrase |

- `first`, `last`, `seen`, `line` and the compound's `key` are copied from the lists as they
  stand. **`form` is the key, never the form**; a native form in a `note` is `{key}`.
- `note` says what decided it, `text:` or `scan:` first for a band.
- No `|` inside a cell.

Try it, mend what it refuses, then write it, with the round and the model the prompt names:

    uv run harness ruling add scratch/rulings/ROUND-layout-KK.md --by model:NAME --round ROUND --root jesup/bogoras-chukchi
    uv run harness ruling add scratch/rulings/ROUND-layout-KK.md --by model:NAME --round ROUND --commit --root jesup/bogoras-chukchi

It goes in whole or not at all. A row it says is already ruled was reached by another agent
first: take yours out, and where you think theirs wrong say so in the report. Then run the
three lists again: what is left is what your report names.

# What you never do

- Give `--by ed`, the editor's mark; change, withdraw, review or ratify a row; or edit
  anything but your files in `scratch/rulings/`.
- Settle one page by its neighbour, or by what the book usually does. Each row rests on
  what its own page shows.

# Report

1. The pages, the file, and that `ruling add --commit` took it. Counts by table and kind.
2. Bands that want a structure patch: page, first and last line, and which shape.
3. Questions left open, each with why; and every band you opened the scan for.
4. Notes whose marker was lost, words that look misread, and any zone that looks wrongly
   labelled or cut, by page and line.
