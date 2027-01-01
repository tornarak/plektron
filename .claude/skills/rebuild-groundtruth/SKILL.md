---
name: rebuild-groundtruth
description: Dispatch a batch of readers over Bogoras, turning rasters into line-keyed proposals, put the readings into the text unreviewed, and bring the editor what two readers could not settle. Use for reading pages of The Chukchee, answering doubts about them, or /rebuild-groundtruth. The reading contract itself lives in the groundtruth-reader agent, not here. Not the TEI pages — those are generated (`tei generate`).
---

# Run a batch of readers over the rebuild

**This is the coordinator's document. The reading contract is not in it.**

> A reader's context has exactly one block its siblings can share — its system
> prompt, the only part ahead of every user turn. A `skills:` preload arrives as a
> *message*, behind the turn that varies, so every reader writes it in full; and
> resuming an agent re-injects a preloaded skill whole, which ate half of what a
> two-phase handshake saved. The agent body **is** the system prompt, so the
> contract lives there. Measured on the sibling pass over Moll: ~118k tokens of
> fixed overhead for three readers, down to ~50k.

So `.claude/agents/groundtruth-reader.md` carries the loop, the image ladder, the
proposal contract, the hard rules, and — transcluded whole, gated by
`harness/tests/test_transclusion.py` — the reading checklist and `keying_spec.md`.
**Do not restate any of it here.** The division is by audience: that file is read by
readers, this one by whoever dispatches them, and neither repeats the other.

## Dispatching

`dispatch.md`, beside this file, is the whole procedure: what `queue` refuses and
why each refusal exists, what the two templates carry, and what to check when the
batch returns. In short:

    uv run harness lines predict PP-NNN ...     in the parent — it wants the GPU
    uv run harness reading queue PP-NNN ...       validates, writes the queue, prints
                                              THE prompt
    …spawn one groundtruth-reader per page with that prompt, unedited and
      identical, staggering the first launch about ten seconds…
    uv run harness reading reconcile PP-NNN ...   what came back
    uv run harness reading check --pool PP-NNN ...  the batch read distributionally
    uv run harness agents usage               what the fan-out actually paid,
                                              and what its context was made of

**Profile the batch before the transcripts age out** — they live in `/tmp`, and
every change to the prompt or the guard is an experiment whose control arm was
the batch before it. `dispatch.md`'s "Profile the batch" section names the five
rows worth reading and what a rise in each one means.

**A queue may go to DeepSeek instead**, where the recognizer writes the book's letters: `agents batch
reading` says what it should cost, and with `--commit` sends it. Then, before `reading accept`:

    uv run harness reading settle PP-NNN ... --commit          marks what to ask, prints the prompts
    …send each prompt to one blind-reader, unedited…
    uv run harness reading settle PP-NNN ... --take --commit   lays in what two of three saw

and look on the scan at every place it lists as `left`. It asks where the reading and the draft differ,
and every native word, since the reader starts from the draft and keeps its mistakes. **It does not see a
letter the recognizer lacks** (`docs/decisions.md`): on a new book read twenty unlike pages both ways
first. What is not read stays on the queue for Claude's readers.

**The prompt names no page.** Each reader runs `reading claim`, which takes the next ref
off the queue atomically and prints that page's survey. Identity of the first turn
is what caches, so a ref written into a prompt costs every sibling the whole shared
context.

## After the batch

1. **`harness reading check --pool PP-NNN ...` over every ref at once**, the moment the
   agents return, and read the per-ref rows against `scope: ALL`. One page adrift is
   a page to re-read; all of them leaning the same way is *systemic* — the prompt or
   the spec, not the readers. `dispatch.md` holds what each arm means.
2. **`harness reading blind PP-NNN ...`**, and send each page's prompt to one
   `blind-reader`, unedited: it reads the words the page's reader kept (`as_printed`) or
   doubts (`doubt`), told nothing. Run it again when they return.
3. **`harness reading accept PP-NNN ... --by model:NAME --commit`**, NAME being the readers'
   model: the pages go into the text at `#llm`, what the readers judged beside the lines into
   the rulings, and nothing waits for a human. It refuses a page with a question of `check`'s still open
   or print no line holds; send that page back to a reader rather than answering for it.
   **Accept a batch before dispatching the next**: the next lookup sees its words.
   The images go with the page; `reading calls REF --redraw N` draws one again.
4. **`harness reading twice --commit`**: a share of the pages, drawn by their names, is read
   again by a reader told nothing of the first. It prints the text to send, whose root is a
   copy of the book with the first readings left out. Send those readers with the next batch
   and run it again after. Nothing waits for them; the lines the two readers read two ways
   join the editor's list, and their answers are the book's error rate.
5. **`harness reading doubts --all`** is what is left for the editor. Bring it to them in
   plain words, with what each reader saw: words and lines two readers read differently, and
   misprints in native words, first. **`harness reading edit`** shows the same questions beside
   the scan and saves each answer as they give it; `--issues PATH` shows lines you list. It
   blocks, so run it in the background, and hand over the URL.
6. **`harness reading answer PP-NNN LINE … --commit`** records what they say to you instead, one line at
   a time. Never answer for them, and never on what a reader says.

**Do not rewrite an accepted proposal's `text` fields.** `reading corrections` measures the
readers against it, so revising it afterwards erases the measurement.

**Check the returned reports against the raster** where a reader makes a claim about
a Tier-1 disposition. `dispatch.md` records what a batch has actually got wrong, and
the classes recur.

## If you are reading a page yourself

Read `.claude/agents/groundtruth-reader.md` and follow it; it stands alone. The one
thing that does not carry over is the guard hook, which is frontmatter on that agent
— the blindness and write rules it enforces mechanically become yours to keep.
