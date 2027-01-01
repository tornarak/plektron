---
name: curate-entities
description: Give the names a book prints their entries — send entry-agents over the names no entry covers and the lines whose name could mean several, read every entry they write, and bring the editor what is left; or write or amend an entry by hand. Use after the words are ruled, when `ruling open` lists `no_entry` or `which_entry`, before `entity new`, `entity alias` or any edit under edition/entities/, or on /curate-entities. Not the link rule or the card — that is docs/edition.md.
---

# Curate entities

**What earns an entry, its class, its spellings and their modes, and what its description
says and how it is worded are `.claude/agents/entry-agent.md`'s, whole**, and hold for whoever
writes one. Its rules on wording hold for the editor's notices and supplements too. This
says how to send that agent, and what only the editor or you do.

    uv run harness ruling open --all --kind no_entry --root ROOT
    uv run harness ruling open --all --kind which_entry --root ROOT

lists the names there are, **not work to be finished**: most earn no entry, no page waits for
one, and nobody need go through them all. **The words come first** (`/rule-pages`): an entry starts from what
the dictionary says a name is.

## Dispatch

    uv run harness ruling queue ROUND --all --agent entry --what "…" --by model:NAME --root ROOT

shows how the names would be dealt; with `--commit` it keeps the batches and prints the prompt.
Name pages instead of `--all` for a part of the book. Send as many agents as there are
batches, each the prompt unedited. A new book has hundreds of names: send the first few
batches, read what they wrote, and ask the editor whether they want more. If the agent type is not available, the session
is older than its file: ask the editor to restart it.

`ruling reconcile ROUND` says which batches are back, and `--release --commit` offers a lost one
again.

## Read every entry over

    uv run harness ruling review ROUND --by model:NAME --root ROOT

hands you entries and spellings beside the round's other rows, forty at a time: an entry with
its spellings and eight of the lines they stand on, a spelling added to an older entry by
itself. Ask of each:

- **Is it there already**, under another name or class? `look` names an entry that has the
  same spelling; `entity list --class CLASS` shows the rest. Two entries for one thing
  is the commonest fault, and the costliest: each takes half the book's links.
- **Does it pertain to the book's region and subject?** Drop an India or a Washington, which
  a reader knows and the book adds nothing to, however often it is printed.
- **Does every line mean it?** A spelling at `yes` links all of them. `text grep` the name
  where `lines` is more than you were shown.
- **Is the class right**, and what it is `within` or `part_of`?
- **Is a `taxon:` under the Latin name used now?** The book's is a century old: look it up, and
  look for a split since, which leaves the name to a kind that lives somewhere else. The
  book's own name stays as a spelling, `lang` `la`.
- **Does the description say something the passages and the card do not**, and nothing the book
  does not bear out? Blank is better than a retelling, or a name by itself.
- **A `none`**: does the word on that line truly mean none of the entries?

Then, in `scratch/rulings/ROUND-review-NN.md`:

    | table | row | says |
    |---|---|---|
    | entry | place:gambell | right |
    | spelling | river:kolyma/Колыма | right |
    | entity_link | mz_1-040_l12/bear | drop |

An entry `right` takes its spellings with it. **What should say something else** is a row in a
table of its own, with only the columns that change: `| entry | description |`, or
`| entry | spelling | auto |`. `drop` takes out an entry nothing points to; of two for one
thing, drop the second and give the first its spellings. A doubt for the editor is `| about |
named | answer | note |`. File it with `--answers FILE --commit`.

Your reading is no approval: they stay `#llm` until the editor's `entity approve`. Generate
the pages when the round is done, and validate them.

## By hand

The editor has `ruling edit --kind no_entry` (or `which_entry`) for the names left open, and the
form on an entry's card in the reading view (`edition serve`) to change, move or delete it. You
have `entity new` and `entity alias`, whose `--by` says who, `entity locate`, and the gloss in any
editor.
What is the editor's own is approved as it is written. `entity check` exits 0 before you stop,
and `entity open` lists what the entries still lack.

- **A page is cited with its book**, `chukchi-1-044`: the entries are shared by a workspace.
- **A form in a book's notation is its key, `{key}`**, never typed; another book's is
  `{chukchi:key}`, and a name in such letters that no book prints is `{=…}`. The file keeps
  the key and the edition shows the form. `lang` is the shortest BCP-47 code, blank for
  unstated: a guess is worse (`docs/edition.md`, "An alias says what language it is a name in").
- **A native name is listed once**, by its main spelling, the singular where the book prints
  one. Its other spellings, plurals and cases are rows of the dictionary (`ruling add`, `word`),
  and link with it (`docs/edition.md`, "An entry lists a name once"). Read the entries'
  reports for spellings to file there.
- **A word whose meanings want explaining has a card**, `edition/entities/disambig/SLUG.md`: its
  spellings (`## forms`) and the entries it means (`- members:`). They live there and nowhere
  else. A new sense is a name added to `members:`, a new Russian or English spelling a row under
  `## forms`, a native one the dictionary's, never a row of a member's own, which `entity check` refuses. A spelling only one entry has stays that
  entry's.
- **Every sense of a contested name is given its entry**: a reader is shown exactly the entries
  that claim it, so one with none is left out. Read where the name stands (`text grep`) to
  find them all.
- **A group above a species earns an entry** only where it holds two or more entries, or the
  book names the group itself (`Gadi`, "various species of Gadi", chukchi-1-191).
- **A name no book prints**, a river's modern one or a bird's common one, is a spelling at
  `auto: unprinted` (`entity alias --auto unprinted --shared`), never a description.
- **Paring a description down** (the editor, 2027-01-01): cut what retells the book and what the
  card shows. **What the edition brings from outside stays, at its length**: the diagnoses an
  illness may have, how a species is classed now, a man's other names, why a place is uncertain.
  Show the editor old beside new, then `entity describe FILE` puts the table in.
- **A gloss is for a reader, whole** (the editor, 2026-12-30): what tells the thing from others,
  and what a reader would not find in the passages. No history of the entry, no command, nothing of where it is filed, what has
  an entry or a link and what has none, or how its map was framed. That a point or an
  identification is uncertain is said plainly, as of the place. A decision the editor still
  owes is an issue on the entry (`issue new place:SLUG`), never a paragraph of it. What a
  reader would trip on, such as a lichen filed under no kingdom, is said and not explained.
