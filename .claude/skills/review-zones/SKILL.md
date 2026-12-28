---
name: review-zones
description: Zone a text's pages with models — dispatch a batch of zones-reviewer agents that correct the machine's bands and lines against the scan, each writing review/PP-NNN/zones.json; gate the verdicts; then publish the zones unreviewed where the text's ruling allows it, or hand the pages to the editor. Use for the zone review pass on any text, or on /review-zones. The review contract lives in the zones-reviewer agent, not here. Not the zone keying itself — a human does that in zones edit.
---

# Zone a text's pages with models

**This is the coordinator's document. The review contract is not in it**:
`.claude/agents/zones-reviewer.md` carries it whole, for every text. What differs
between texts is `config/zoning.md`, the workspace's and then the text's, which
`zones queue` lays into the prompt. Do not restate either here.

A machine finds a page's zones (`mz/zones/`) and its lines (`mz/ocr/`); a reviewer writes `review/PP-NNN/zones.json`
(`#llm`), edits against it; then either the editor saves the page in `zones edit`
(`gt/zones/`), or, under the text's `zones_publish` ruling, `zones publish` lays it in
`llm/zones/` and the page says so. Why: `docs/decisions.md`, "Unreviewed zones publish,
marked".

## The loop

With `--root <text>` on each. The first two lines are the scan route, for any book. A
text whose PDF carries a good text layer and whose config has a `text_rule` block (the
1900 *Materials*) uses `lines import` and `zones propose --all --commit` instead.

    uv run harness zones predict --all          bands off the scan
    uv run harness lines predict --all            numbered lines off the scan
    uv run harness zones queue --all            validates, writes the queue, prints
                                                THE prompt
    …spawn ceil(n/8) zones-reviewer agents with that prompt, unedited and
      identical, staggering the first launch about ten seconds…
    uv run harness zones reconcile PP-NNN ...   what came back
    uv run harness zones check --all            the gate, every verdict

Then, for a text with the `zones_publish` ruling:

    uv run harness zones publish --all --commit         what may; the rest are held
    uv run harness zones opens --all --commit           the seams' ink witness
    uv run harness zones edit $(uv run harness zones triage --all --refs)
                                                        the editor's share, not yours

and for any other, `zones edit PP-NNN ...` over every reviewed page.

`queue` refuses a ruled leaf, a page keyed in `gt/zones/`, a page with no machine file,
and a page already holding a fresh verdict. Under `--all` a refused page is left out and
listed; a named page refuses the batch. **Every page is reviewed**: a flag is a hint.

**On a new book, have the editor key the first pages.** The segmenter learned *The
Chukchee*; another layout may start worse, and the sample only says so after publishing.
A convention the editor settles goes in `config/zoning.md`, never in the agent.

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
