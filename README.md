# Plektron

![One page of Bogoras, The Chukchee (scan 2-036), through the pipeline: the scan; its zones; machine OCR corrected to ground truth on the phonetic forms; the rulings kept once for every page; the TEI built from all three; the reading view with an encyclopedia card open](docs/pipeline.png)

> καὶ ὥσπερ ὄργανον πρὸ ὀργάνων πᾶς ὑπηρέτης· εἰ γὰρ ἠδύνατο ἕκαστον τῶν
> ὀργάνων κελευσθὲν ἢ προαισθανόμενον ἀποτελεῖν τὸ αὑτοῦ ἔργον, ὥσπερ τὰ
> Δαιδάλου φασὶν ἢ τοὺς τοῦ Ἡφαίστου τρίποδας, οὕς φησιν ὁ ποιητὴς αὐτομάτους
> θεῖον δύεσθαι ἀγῶνα, **οὕτως αἱ κερκίδες ἐκέρκιζον αὐταὶ καὶ τὰ πλῆκτρα
> ἐκιθάριζεν**, οὐδὲν ἂν ἔδει οὔτε τοῖς ἀρχιτέκτοσιν ὑπηρετῶν οὔτε τοῖς
> δεσπόταις δούλων.
>
> [E]very one that can minister of himself is more valuable than any other instrument; for if every instrument, at command, or from a preconception of its master's will, could accomplish its work (as the story goes of the statues of Daedalus; or what the poet tells us of the tripods of Vulcan, "that they moved of their own accord into the assembly of the gods"), **the shuttle would then weave, and the [plectrum](https://en.wikipedia.org/wiki/Plectrum) itself strike the [kithara](https://en.wikipedia.org/wiki/Kithara)**; nor would the architect want servants, or the master slaves.
>
> — [Aristotle, *Politics* 1253b (trans. William Ellis, adapted)](https://www.gutenberg.org/cache/epub/6762/pg6762-images.html#link2HCH0004)

Annotated digital editions of public-domain ethnographies:
the text reproduced as printed,
with its entities -
people, places, rivers, species, institutions -
identified and cross-referenced, native-language forms indexed,
and the whole linked outward to modern databases, taxonomies, and gazetteers.

In order to produce

1. Quality editions of the originals that read, spread, and index well on the Web,
providing inline all necessary context for their comprehension.
2. Proof-of-concept for an LLM-curated ethnographic graph database of similar shape to [D-PLACE](https://d-place.org/).

I suspect (or at least hope) that the end-product will have at least as many AI consumers as the tooling.
My aim is to dignify the primary sources in a world of increasingly mediated and interpolated knowledge.

Targets: Web, EPUB. Print is a reach.

## Getting Started

Everything is driven by one console script, `harness`, run from the repo root:

```
uv sync
uv run harness corpus state
```

### AI-First

The `harness` was written from the ground up for use & maintenance by agentic AI.

The pipeline is designed to self-improve.
It becomes more accurate (and easier to use)
as instructions are fine-tuned
and additional context ratified by the human in the loop.

Its core interfaces are textual in nature,
designed to minimize redundant tool-calls
and hallucination surface.
[TOON](https://toonformat.dev/) is the default output format for non-interactive terminals.

While every step of [the pipeline](#the-pipeline) can *technically* be worked by
your slow, fallible human hands, I do not expect such Stakhanovism of Normal People
in our Age of Technological Upheaval.

You are encouraged to ask your agent[s] to
explain to you the tools at your disposal,
carry out rote tasks,
and modify the pipeline to fit the demands of your current project.

The first editions produced by this `harness` were [selected for difficulty](#the-first-title),
and the resulting pipeline & precedents are
the product of a lot of careful thought, iteration, and optimization on my part;
but if you find them a Procrustean bed then by all means change things up.

## The Principle

ALL text that goes into an edition is given a **provenance**,
either as metadata within a file, or implicitly by its containing directory.

There are four provenance levels:

- `#mz`: Produced mechanically by a "dumb" algorithm (regex, lookup table, OCR, CNN). Untracked. Regenerated *ad libitum*. Not expected to be stable; softly expected to be idempotent.
- `#llm`: Produced by an LLM explicitly instructed by a human to furnish the relevant information. A page read by a model and not checked by a person stands at this level whole, and is marked so on the page. The same is true of how a page is divided into paragraphs, headings and notes.
- `#gt`: Produced by a machine (a "dumb" `#mz` algorithm or heavily-restricted LLM subagent) as a reproduction of the "ground truth" of an artifact, such as the text, figures, or paragraph boundaries of a page. Reviewed and ratified by a human comparing it to the original through a CLI, coding agent, and/or `harness` [web interface](#web-interfaces). Tracked. All changes gated by explicit overwrite flags. Expected to be stable, and to converge on a "right answer" with successive review passes.
- `#ed`: Produced (or individually promoted from `#llm`) by a human editor.

## The Pipeline

1. Create project. Insert source document[s] into `pdfs/`
2. Extract images from PDF[s] into `scans/`. This is the base of everything else so it's worth carefully inspecting and migrating with the `harness scans` tool; ask your agent for a more thorough analysis. DJVU, PS TBD. A PDF that carries a usable OCR text layer skips recognition: `harness lines import` reads it into `mz/ocr/` (see `docs/multitext.md`).
3. Ask your agent to parse important metadata pages from the front matter, such as the table of contents, list of figures, bibliography, notes, et al.; these are often specific to the document so the format is quite permissive.
4. Configure your project's zone types and start annotating the pages in `harness zones edit`. The editor is designed to be fast and frictionless to use; please modify it if it becomes a burden! After ~100 representative pages are labelled you'll have enough data to [train a small neural network](.claude/skills/train-zones/SKILL.md) to classify the remainder. The resulting `#mz` drafts can be approved at a glance, with the push of a button. Figures are annotated and [recognized](.claude/skills/train-figures/SKILL.md) by an identical track.
5. Generate `#mz` OCR, patch segmenter lacunae with `harness lines add`, then [deploy swarms](.claude/skills/rebuild-groundtruth/SKILL.md) of [groundtruth-reader](.claude/agents/groundtruth-reader.md) agents to read it into the text, line by line. What two readers saw differently is brought to you (`harness reading doubts`), and a line is yours, `#ed`, once you answer for it; or read a page yourself, whole, with `harness reading edit`. As the swarms progress through the document they will build up an internal lexicon and base of domain-knowledge that allow them to make fewer and fewer mistakes as the pass progresses. This is the most stressful, tedious, token- and attention-demanding stage of the pipeline, but if done up to a high standard gets you ~80% of the edition for free.
6. Generate the TEI. `harness tei generate` builds every page by rule, joining the ground truth with every ruling store below, and `harness tei validate` gates it. Nobody edits a page in `tei/`; it is rebuilt on every run. You will probably want document-specific code to exploit the full structure of your meticulously-worked OCR from the last step (e.g. setting footnotes and figures, auto-linking sources or intra-document citations).
7. Rule what no rule can decide. The generator marks what it can't settle: what language a form is, whether a line-end hyphen belongs to the word, which note a markerless footnote is, whether a paragraph runs across a page turn, what an odd band of text is. Each answer is one row in `rulings/`, keyed by what it judges (the form, the word, the line), so it survives every regeneration. Agents write the rows at `#llm` ([layout-agent](.claude/agents/layout-agent.md) for bands and page turns, [word-agent](.claude/agents/word-agent.md) for words; [rule-pages](.claude/skills/rule-pages/SKILL.md) sends them out); you make one yours with `harness ruling answer`. Tables, verse and lists are set by [structure-patcher](.claude/agents/structure-patcher.md) agents as patches the generator lays its own text into. Misprints are corrected beside the print (`harness ruling answer misprint`), never over it. `harness ruling open` lists what is still to be ruled, and `harness ruling check` the rows that no longer reach anything.
8. Populate the encyclopedia. Read the pages in `harness edition serve`, taking note of the most frequent references to things that require context or explanation, like obscure places or peoples or recondite historical events. Ask your agent to produce entities from the names the text uses most. We're not writing XML schemas here - outside of basic top-level coherence checks (unique names, non-circular parent-child relations) the encyclopedia is quite liberal in what it can represent. Perhaps its most important function is its table of aliases that are auto-linked in the text. See [curate-entities](.claude/skills/curate-entities/SKILL.md).
9. Gloss the native forms. The same [word-agent](.claude/agents/word-agent.md) writes what each form means, from what the page itself says; the reading view shows it on hover. `harness ruling open --kind word` is the worklist.
10. Translate, if the text isn't in English. [translator](.claude/agents/translator.md) agents put each tale into English at `#llm`, native forms verbatim, beside the source the reader can toggle back to; [english-editor](.claude/agents/english-editor.md) agents then edit it as an English text, and what they changed is read beside the old wording ([translate](.claude/skills/translate/SKILL.md) sends both out). `harness translation open` lists what is left.
11. Publish. `harness edition build` writes the reading view as a static site; `harness site build` writes the landing page and every published text; `harness edition epub` makes the EPUB, which the site offers beside the TEI.

### Stages

As given by `harness corpus state`. The stages are a **ladder** — each rung's input is
the one below it — so a page's `stage` is the furthest rung it has reached, and
`skipped` names any rung below that it never passed through.

| state          | meaning                                                                             |
|----------------|-------------------------------------------------------------------------------------|
| `absent`       | lacuna in page list                                                                 |
| `scanned`      | page extracted from source document into its own image                              |
| `zoned-exempt` | page ruled a special case by the editor, or by two agents: "exempt" from the zone track and all downstreams |
| `zoned-mz`     | scan zoned by NN                                                                    |
| `zoned-gt`     | human has been through the zones                                                    |
| `ocr-mz`       | lines detected and recognized off the scan                                          |
| `proposed`     | agent has read the page off the raster into a line-keyed reading proposal           |
| `decided`      | the editor has answered for a line of it                                            |
| `ocr-gt`       | the page's text has been checked whole                                              |
| `generated`    | the edition's TEI page, built by rule from that ground truth and every ruling store |

#### Stage Transitions

| `harness` verb                                                        | from        | to          |
|-----------------------------------------------------------------------|-------------|-------------|
| `zones predict`                                                       | `scanned`   | `zoned-mz`  |
| `zones edit`                                                          | `scanned`   | `zoned-gt`  |
| `zones edit`                                                          | `zoned-mz`  | `zoned-gt`  |
| `lines predict`                                                         | `scanned`   | `ocr-mz`    |
| [`/rebuild-groundtruth`](.claude/skills/rebuild-groundtruth/SKILL.md) | `ocr-mz`    | `proposed`  |
| `reading accept --commit`, then `tei generate`                        | `proposed`  | `generated` |

One rung is worked by an agent swarm rather than by a single verb; the skill that
dispatches it is linked above. `harness lines add` advances nothing: it gives a box to a line the
segmenter missed *within* `ocr-mz`, and the recovered lines are read like
any other.

### Web Interfaces

All interfaces are keyboard-driven
with heavily configurable bindings & behaviors -
ask your agent about the relevant config files.

| `harness` verb       | stages                              | what it is                                 | port |
|----------------------|-------------------------------------|--------------------------------------------|------|
| `leaf edit`          | `scanned`                           | what each leaf is, its pictures, captions  | 8733 |
| `zones edit`         | `scanned`, `zoned-mz` -> `zoned-gt` | segmentation editor                        | 8732 |
| `reading edit`       | any, from `ocr-mz` -> `ocr-gt`      | what is asked of a reading; a page by hand | 8731 |
| `ruling edit`        | `ocr-gt`                            | what the text leaves to rule on, by hand   | 8735 |
| `translation edit`   | `generated`                         | a book's English, by hand                  | 8736 |
| `edition serve`      | reads `generated`                   | the reading view                           | 8734 |

They share one server, one door apiece; `--port` moves a door.

## Documentation

[`CLAUDE.md`](CLAUDE.md) is the authoritative, agent-facing statement of the project's
invariants and the router to every other document — each fact has exactly one
home, and a test holds the routing table to that. Start there.

## Status

A working proof of concept, in motion. Both texts are read to ground truth and
generated end to end. The active front is the rulings, the encyclopedia, the
glosses and the *Materials*' English. For counts, run `harness corpus state`,
which stays current.

## The First Title

Waldemar Bogoras, **_The Chukchee_** —
Memoirs of the American Museum of Natural History XI / Jesup North Pacific Expedition VII,
Parts 1–3 (Brill, 1904/1907/1909),
~730 pages.
[Public domain](https://digitallibrary.amnh.org/items/91a87fd0-5989-4f79-b2ff-a939ef5533aa).

Bogoras first, because it needs no translation layer,
and is otherwise a brutal stress-test of every stage of the pipeline:
dense, idiosyncratic phonetic transcription of eight languages -
Chukchi, Koryak, Yupik, Lamut (Even), Itelmen, Chuvan, Yukaghir, Inupiat -
several extinct or thinly attested in modern databases;
obsolete binomials;
toponyms absent from modern maps;
and a subject region straddling the antimeridian at subpolar latitudes,
where most map projections and bounding-boxes malfunction.

A pipeline that survives Bogoras can survive anything.

The rest of Jesup (or at the very least
[Jochelson](https://digitallibrary.amnh.org/items/adc6d4e0-f978-4e88-80b4-00e1cb98aced),
[Boas](https://digitallibrary.amnh.org/items/188e9ba1-f563-44be-8737-53a00d654d50), and
[Swanton](https://digitallibrary.amnh.org/items/e9f6bc84-6d1e-4129-a30c-f2112d8c0b54))
should follow in short order.

### The Second Title

Waldemar Bogoras, «Матеріалы по изученію чукотскаго языка и фольклора» (*Materials for the Study of the Chukchee Language and Folklore*), St Petersburg, 1900: the tales Bogoras took down on the Kolyma, in Russian, with the Chukchee forms in his Cyrillic transcription. *The Chukchee* cites it throughout. It is the first text with a translation layer. The English is a model's, at `#llm`, and is labelled as such.

### Rights

The source text is in the public domain. The scans derive from the AMNH's own
digitization of the Memoirs.
