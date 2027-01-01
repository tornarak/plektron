---
name: review-zones
description: Zone a text's pages with models — dispatch a batch of zones-reviewer agents that correct the machine's bands and lines against the scan, each writing review/PP-NNN/zones.json; gate the verdicts; then put the zones into the text unreviewed and bring the editor what is left. Use for the zone review pass on any text, or on /review-zones. The review contract lives in the zones-reviewer agent, not here. Not the zone keying itself — a human does that in zones edit.
---

# Zone a text's pages with models

**This is the coordinator's document. The review contract is not in it**:
`.claude/agents/zones-reviewer.md` carries it whole, for every text. What differs
between texts is `config/zoning.md`, the workspace's and then the text's, which
`zones queue` lays into the prompt. Do not restate either here.

A machine finds a page's zones (`mz/zones/`) and its lines (`mz/ocr/`); a reviewer writes `review/PP-NNN/zones.json`
(`#llm`), edits against it; `zones accept` takes it into the text unreviewed, zones into
`llm/zones/` and line fixes into `llm/lines/`, and the page says so. The editor's own word,
on a page (`zones edit`) or on one thing in it (`zones answer`), stands over it. Why:
`docs/decisions.md`, "Unreviewed zones publish, marked".

## The loop

With `--root <text>` on each. The first two lines are the scan route, for any book. A
text whose PDF carries a good text layer and whose config has a `text_rule` block (the
1900 *Materials*) uses `lines import` and `zones propose --all --commit` instead.

    uv run harness zones predict --all          bands off the scan
    uv run harness lines predict --all            numbered lines off the scan
    uv run harness zones heads --all --commit   the running heads, by their words, where the
                                                book lists them (`running_heads`)
    uv run harness zones queue --all            validates, writes the queue, prints
                                                THE prompt
    …spawn ceil(n/8) zones-reviewer agents with that prompt, unedited and
      identical, staggering the first launch about ten seconds; or send the queue
      to DeepSeek (below)…
    uv run harness zones reconcile PP-NNN ...   what came back
    uv run harness zones check --all            the gate, every verdict
    uv run harness zones indents PP-NNN ...     paragraphs against where their lines start

    uv run harness zones accept --all           draws each page a review changed
    …look at every page it names (`review/PP-NNN/reviewed.png`); put a wrong
      review right in its file, or queue the page again…
    uv run harness zones accept --all --commit --by model:NAME
    uv run harness zones twice --commit         a random share, to second reviewers;
                                                again when they are done
    uv run harness zones doubts --all           what is left for the editor

**You look at every page a review changed before it goes in**: the picture is the page as the
review would have it, its zones and numbers drawn on. `--by` is the model that reviewed.

A page is held only for a leaf not settled, an error in its review, or print outside every
zone; the rest of a batch goes in. Bring the editor `zones doubts`, each with what the scan
shows and what you would do; they answer with `zones answer` or `lines … --by ed`. An answer
is one zone's or line's: the page stays the agents' until the editor saves it whole.

**A question about the whole book comes first** in `zones doubts --all`, once, with the pages
it came up on. Where two ask the same thing, `zones settle NAME --same-as OTHER`. Put it to the
editor with a picture of one place, what you would answer, and the wording of the rule you
would write; they answer once (`zones settle NAME --label TYPE --rule "…"`), and every place
takes it. A question answered while a batch is out reaches its reviewers with their next page.
Where such a page is read already, run `ruling check`: it lists the rulings the change unsettles.

`queue` refuses a ruled leaf, a page keyed in `gt/zones/`, a page with no machine file,
and a page already holding a fresh verdict. Under `--all` a refused page is left out and
listed; a named page refuses the batch. **Every page is reviewed**: a flag is a hint.

**On a new book, have the editor key the first pages.** The segmenter learned *The
Chukchee*; another layout may start worse.
A convention the editor settles goes in `config/zoning.md` (`zones settle` writes it), never in
the agent.

## Sending the queue to DeepSeek

    uv run harness agents batch zones             what it should cost; sends nothing
    uv run harness agents batch zones --commit    sends it, and brings each page home
    uv run harness agents spent                   what it has cost

In place of spawning agents, after `zones queue`. The same contract, guard and gate; one page to a
reviewer, 48 at once, half a cent to a cent a page. Run it in the background. Everything after it is
as above: **look at every page a review changed**, and `--by model:deepseek-v4p1-flash-1214`.

- **On a new book, twenty unlike pages first**, and look at all of them, the unchanged ones too.
- **What it says it saw is no evidence.** It "confirmed in zoom" indents that are not there. `zones indents`
  tests every page by the lines' boxes: run it before `zones accept`, and look at what it lists.
- **Nor is what it calls no type.** It called the last row of a table of letters a smudge. `zones check`
  lists under `called_dirt` each `omit` that holds marks the size of letters: look at every one.
- **A page left over is on the queue still**: send Claude reviewers for those, with the prompt `zones queue`
  printed. So too when the account runs out, which stops the batch: do not wait.
- A dense page, a table of letters or a long list, can reach the limit of calls twice. Give it to Claude.
- **An agent's program takes 600 MB**, so 48 are most of 30 GB. A batch sends no more while the machine has under 12 GB
  to spare, whoever's agents have it, so two batches at once go slower and no faster.

## After the batch

1. **`zones reconcile`** on the queued refs: `reviewed`, `CLAIMED, no verdict` (an
   agent took the page and did not come back), or `unclaimed`.
2. **`zones check --all`** must exit 0. A failing verdict is the agent's to fix
   only while it is running; afterwards, delete the file and re-queue the page.
3. **Read a few verdicts against the scan yourself.** An edit whose `why` names no
   convention or description is the contract failing, not the page. A page where the
   model and `gt/zones/` disagree may be `gt/zones/`' error: look before counting it.
4. **Hand the editor their pages** and wait for them to say they have saved. Never poll
   the server.

**Do not extend `zones propose` to catch what reviewers correct**: a rule fitted to
their edits makes its agreement with them one witness.

A verdict goes stale when the machine's file is rewritten, and is applied nowhere.
Re-run the pass on those pages; never edit its digest by hand, since the digest is the
witness that the bands it numbers are the bands it read.
