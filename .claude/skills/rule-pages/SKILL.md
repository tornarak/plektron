---
name: rule-pages
description: Settle what a book's pages leave open once their text is in — what each native word is and means, which line-end hyphens belong, what an unlabelled band is, what runs across a page turn. Dispatches layout-agent and word-agent over a run of pages, reads their rows over, and brings the editor what is left. Use after pages are accepted, when `lexicon pending` or `tei blocks` lists anything, or on /rule-pages.
---

# Rule what the pages leave open

**The contracts are `.claude/agents/layout-agent.md` and `.claude/agents/word-agent.md`,
whole.** Neither is repeated here. What a page's reader could judge with the scan open
(misprints, kept spellings, a word's language on one line) went in with the page, at
`reading accept`; these two take what is asked of the text.

## What there is to do

For the pages just accepted, or `--all`:

    uv run harness tei blocks PP-NNN … --root ROOT
    uv run harness tei gaps PP-NNN … --root ROOT
    uv run harness tei compounds PP-NNN … --root ROOT
    uv run harness lexicon pending PP-NNN … --root ROOT      # the count, and how many batches
    uv run harness text hyphens PP-NNN … --root ROOT

## Dispatch

One round, both kinds at once: neither reads the other's rows. A round is one book's, and its
name says which: the agents' files are named after it.

    uv run harness ruling round ROUND --what "…" --root ROOT

- **`layout-agent`: a run of about 20 consecutive pages each**, cut where a chapter or a
  tale ends, so that no band or turn is split between two agents.
- **`word-agent`: one batch of `lexicon pending` each**, every agent given the same list of
  pages and its own batch number. The batches are cut from the list as it stands when each
  agent asks, so send them all in one message. The breaks `text hyphens` lists go to the first.

Each prompt names the book's root, the pages, the agent's number, the round, and the model id
the agent runs on. Nothing else: the agent file is its system prompt. If the type is not
available, the session is older than the file: ask the editor to restart it.

## Read their rows over

    uv run harness ruling round ROUND --audit --root ROOT
    uv run harness ruling list TABLE --round ROUND --root ROOT

Look at every `und`, every row on one place, each `word` that ties two spellings, and a
sample of the rest against the page (`text show`). Put right what is wrong (`ruling change`),
write each `ROUND-word-KK-change.md` you agree with, then mark the round read
(`ruling review --round ROUND`), all `--by model:NAME`, yours. Your reading is no
ratification: the rows stay `#llm` until the editor says yes.

Then generate the pages and validate them, and run the lists again.

## What goes where from the reports

- **A band that wants a table, list, verse or dialogue**: `structure-patcher`.
- **A zone wrongly labelled or cut**: `/review-zones`, or the editor in `zones edit`.
- **A word that looks misread, a note whose marker was lost**: look at the scan. Bring it to
  the editor with what the scan shows; a finished line is not yours to change.
- **What two agents answered differently, and a word at `ed` that a page says more of**: the
  editor's.
