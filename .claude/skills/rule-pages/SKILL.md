---
name: rule-pages
description: Settle what a book's pages leave open once their text is in — what each native word is and means, which line-end hyphens belong, what an unlabelled band is, what runs across a page turn. Dispatches layout-agent and word-agent over a run of pages, reads every row they write, and brings the editor what is left. Also picture-agent, which says what each picture shows, as alternative text. Use after pages are accepted, when `ruling open` lists anything, or on /rule-pages.
---

# Rule what the pages leave open

**The contracts are `.claude/agents/layout-agent.md` and `.claude/agents/word-agent.md`,
whole.** Neither is repeated here. What a page's reader could judge with the scan open
(misprints, kept spellings, a word's language on one line) went in with the page, at
`reading accept`; these two take what is asked of the text. The editor can answer any of it by
hand instead, before or after (`ruling edit`), and their answer stands.

    uv run harness ruling open --all --root ROOT

counts what there is to do, for the whole book or for the pages just accepted.

## Dispatch

    uv run harness ruling queue ROUND PP-NNN … --what "…" --by model:NAME --root ROOT

shows how the questions would be dealt; with `--commit` it keeps the batches and prints the
prompt for each kind of agent. Send as many agents as there are batches, each the prompt
unedited. `--by` names the model they run on. A round is one book's; any number may run at
once, and a question one has out is left to it. If the agent type is not available, the
session is older than its file: ask the editor to restart it.

**The words may go to DeepSeek**: queue them alone, `--agent word --by model:` and the name of
the model in `config/deepseek.json`, without its tier. Then

    uv run harness agents batch words --round ROUND --root ROOT             what it should cost
    uv run harness agents batch words --round ROUND --commit --root ROOT    sends it

A word whose hyphen is asked about is left for the next round, so queue once more after it.

    uv run harness ruling reconcile ROUND --root ROOT

says which batches are back. One whose agent is gone is offered again with
`--release --commit`.

## Read every row over

Every row an agent writes is read by a coordinator, one by one: you, or several sharing the
round (`--share 2/3`). Nobody reads a row they wrote.

    uv run harness ruling review ROUND --by model:NAME --root ROOT

hands you the next 40 with the places each rests on, the doubtful first. Read each against
those places, and the page where they do not decide it (`text show`, `text grep`). Then say,
in `scratch/rulings/ROUND-review-NN.md`:

    | table | row | says |
    |---|---|---|
    | language | Uwe'len | right |
    | doubt | language/Kuva'r/ypk | drop |

and a table of its own kind for each row that should say something else, with what it should
say; or one of `about | named | answer | note` where it is the editor's to decide. An agent's
doubt is `right` where the editor is needed and `drop` where you have settled it. Then

    uv run harness ruling review ROUND --by model:NAME --answers FILE --commit --root ROOT

takes them in and the next 40 are yours. An agent's `ROUND-word-KK-change.md` that you agree
with goes in the same way, as a FILE of its own. **A row you did not read is not to be
named.** Your reading is no ratification: the rows stay `#llm` until the editor answers.

Nothing waits for you: the rows are on the pages meanwhile. The round is finished when
`ruling reconcile ROUND` says so. Say what kept going wrong with
`--faults "…" --commit`. Then generate the
pages and validate them.

## Read twice

    uv run harness ruling twice --by model:NAME --commit --root ROOT

has a random share of the words ruled again by an agent that sees nothing of the first
ruling. Run it when a round is finished, send its prompt, and run it again when they are done.
It says how many errors get past you, and stops nothing.

## Say what each picture shows

    uv run harness ruling queue ROUND --all --agent picture --what "…" --by model:NAME --root ROOT

deals out every picture nobody has described, the book's figures and what its entries show, to
`picture-agent`s (`.claude/agents/picture-agent.md`). It waits for nothing but the figures and
their captions. **Send two first, and read all they write beside the pictures** (the claim's
copies are in `scratch/rulings/`), before you send the rest. `ruling review` hands you the rows
as it does any other. What goes wrong is a thing named that nobody could make out, a caption said
again, parts in another order than the caption's, and a use or a people guessed at. The other
book then asks only for what is still undescribed. The words go out unread by the editor, and the
EPUB says so; `ruling edit --kind picture_text` puts each to them beside its picture.

## What is left

- **The names no entry covers**, and a name that could mean several: `/curate-entities`, now
  that the words are ruled.
- **`ruling doubts` is the editor's list.** Bring it to them, or they open `ruling edit`,
  which puts it first and then what no agent has answered.
- **A doubt that wants a table, list, verse or dialogue**: `structure-patcher` first, then
  drop the doubt.
- **From the reports, a zone wrongly labelled or cut**: `/review-zones`, or the editor in
  `zones edit`. **A word that looks misread, a note whose marker was lost**: look at the scan,
  and bring the editor what it shows; a finished line is not yours to change.
