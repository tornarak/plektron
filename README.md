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

Read them at **[plectrum.press](https://plectrum.press)**.

## The Books

Two are published and four are on the way.
All but the *Materials* come from the
[Jesup North Pacific Expedition](https://en.wikipedia.org/wiki/Jesup_North_Pacific_Expedition),
which the American Museum of Natural History sent to both sides of the North Pacific in 1897-1902.

| book | | where it stands |
|---|---|---|
| [*The Chukchee*](jesup/bogoras-chukchee/) | Waldemar Bogoras, 1904-1909 (Jesup VII) | **Published.** Text at [`#gt`](#the-principle) |
| [«Матеріалы по изученію чукотскаго языка и фольклора»](jesup/bogoras-materials/) (*Materials for the Study of the Chukchee Language and Folklore*) | Bogoras, 1900 | **Published**, in Russian with an English translation. Text at `#gt`, English at `#llm` |
| [*The Eskimo of Siberia*](jesup/bogoras-eskimo/) | Bogoras, 1913 (Jesup VIII, part 3) | Built, not yet published. Text at `#llm` |
| [*The Koryak*](jesup/jochelson-koryak/) | Waldemar Jochelson, 1905-1908 (Jesup VI) | Built, not yet published. Text at `#llm` |
| [*Chukchee Mythology*](jesup/bogoras-mythology/) | Bogoras, 1910 (Jesup VIII, part 1) | Read, not yet built. Text at `#llm` |
| [*The Jesup North Pacific Expedition*, Volume I](jesup/boas-jesup-i/) | Franz Boas, Harlan I. Smith, James Teit and Livingston Farrand, 1898-1900 | Read, not yet built. Text at `#llm` |

The rest of Jesup,
[Boas](https://digitallibrary.amnh.org/items/188e9ba1-f563-44be-8737-53a00d654d50) and
[Swanton](https://digitallibrary.amnh.org/items/e9f6bc84-6d1e-4129-a30c-f2112d8c0b54)
at the very least, should follow in short order.

### Why Bogoras First

[*The Chukchee*](https://digitallibrary.amnh.org/items/91a87fd0-5989-4f79-b2ff-a939ef5533aa)
needs no translation layer,
and is otherwise a brutal stress-test of every stage of the pipeline:
~730 pages of dense, idiosyncratic phonetic transcription of eight languages -
Chukchi, Koryak, Yupik, Lamut (Even), Itelmen, Chuvan, Yukaghir, Inupiat -
several extinct or thinly attested in modern databases;
obsolete binomials;
toponyms absent from modern maps;
and a subject region straddling the antimeridian at subpolar latitudes,
where most map projections and bounding-boxes malfunction.

A pipeline that survives Bogoras can survive anything.

The *Materials* came second: the tales Bogoras took down on the Kolyma,
in Russian, with the Chukchee forms in his Cyrillic transcription.
*The Chukchee* cites it throughout, and it is the first book with a translation layer.

## Getting Started

You need [`uv`](https://docs.astral.sh/uv/) and [Dolt](https://github.com/dolthub/dolt),
which holds the rulings: every judgement about the books, kept in this repository
beside the branches, where a clone does not fetch them by itself.

Everything is driven by one console script, `harness`:

```
uv sync
cd jesup/bogoras-eskimo                  # the shortest book
uv run harness ruling create --commit    # fetch the rulings, once for all the books
uv run harness tei generate --all        # build its pages
uv run harness edition serve             # read it in the browser
```

A command works on the book whose folder you are in, or the one `--root` names.

The scans are not in the repository, so a clone can build and read the books
but shows no page images, and cannot read a page afresh.
They are cut from the source PDFs ([`docs/rasters.md`](docs/rasters.md)).

With the scans, `uv run harness corpus state --all --tally` says how far the book has got.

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

The first editions produced by this `harness` were [selected for difficulty](#why-bogoras-first),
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

Twelve steps take a book from its scans to an edition.
Each can be done whole by agents or whole by hand, and either can take any page from the other;
your word stands over an agent's.
[`/take-on-a-volume`](.claude/skills/take-on-a-volume/SKILL.md) is where an agent starts,
and [`docs/pipeline.md`](docs/pipeline.md) says what each step needs, makes, and takes for granted.

|      | step       | what happens | agents | by hand |
|------|------------|--------------|--------|---------|
| 1    | Scans      | The page images are cut out of the PDF's own layers, never rendered. Everything else rests on these, so look at them carefully. | by rule: `scans extract` | |
| 2    | Leaves     | What each leaf is (text, plate, map, blank, cover), where its pictures and captions are, and what the captions say. | [`/read-leaves`](.claude/skills/read-leaves/SKILL.md) | `leaf edit` |
| 3    | Apparatus  | What the book prints about itself: its contents, list of illustrations, works cited, and the key to its letters. You rule on every letter before any page is read. | [`/read-apparatus`](.claude/skills/read-apparatus/SKILL.md) | the files in `edition/` |
| 4, 5 | Lines and zones | Small neural networks find the lines and the paragraphs, headings, notes and tables. Agents or you put them right. | [`/review-zones`](.claude/skills/review-zones/SKILL.md) | `zones edit` |
| 6    | Reading    | Each page is read off the scan, line by line, exactly as printed. What two readers saw differently is brought to you. | [`/rebuild-groundtruth`](.claude/skills/rebuild-groundtruth/SKILL.md) | `reading edit` |
| 7    | The text   | The lines are joined into one running text, and every printed character is accounted for. | by rule: `text check` | |
| 8    | Rulings    | What no rule can decide: a word's language and meaning, whether a hyphen belongs to it, whether a paragraph runs on over the page, what a table's cells are, what a picture shows. | [`/rule-pages`](.claude/skills/rule-pages/SKILL.md) | `ruling edit` |
| 9    | Entries    | The encyclopedia: the people, places, species and things the book names, and the spellings that link to them. | [`/curate-entities`](.claude/skills/curate-entities/SKILL.md) | `ruling edit`, or an entry's card in `edition serve` |
| 10   | The page   | The TEI is built from everything above. Nobody edits a page; it is rebuilt on every run. | by rule: `tei generate` | |
| 11   | English    | A book in another language is translated, then edited as an English text. | [`/translate`](.claude/skills/translate/SKILL.md) | `translation edit` |
| 12   | The edition | Proofreading, then the reading view, the website and the EPUB. | [`/proofread-edition`](.claude/skills/proofread-edition/SKILL.md) | `edition serve`, `issue edit` |

Step 6 is the most stressful, tedious, token- and attention-demanding,
but done to a high standard it gets you ~80% of the edition for free.
Steps 6 to 8 go round: what is settled on one page is shown to the next page's reader,
so the readers make fewer mistakes as they go.

An answer given in step 8 is one row in a database, keyed by what it judges, and survives every rebuild.
A misprint is corrected beside the print, never over it.

The networks are trained on finished pages, and can be trained again as more are finished:
[zones](.claude/skills/train-zones/SKILL.md),
[letters](.claude/skills/train-ocr/SKILL.md),
[figures](.claude/skills/train-figures/SKILL.md).

To publish, `harness edition build` writes one book as a static site,
`harness site build` writes the landing page and every published book,
and `harness edition epub` makes the EPUB.

### Stages

`harness corpus state` says how far each page has got, and its `next` column what to run.
The stages are a ladder: a page's `stage` is the furthest rung it has reached,
and `skipped` names any rung below that it never passed through.

| stage          | meaning                                                              |
|----------------|----------------------------------------------------------------------|
| `absent`       | missing from the scans                                               |
| `scanned`      | cut from the source document into its own image                      |
| `zoned-exempt` | not a page of text, by the editor's word or two agents'; goes no further |
| `zoned-mz`     | zoned by a neural network                                            |
| `zoned-gt`     | its zones checked by a human                                         |
| `ocr-mz`       | its lines found and recognized by a neural network                   |
| `proposed`     | read off the scan by an agent                                        |
| `decided`      | the editor has answered for a line of it                             |
| `ocr-gt`       | its text checked whole                                               |
| `generated`    | built into the edition                                               |

### Web Interfaces

All interfaces are keyboard-driven
with heavily configurable bindings & behaviors -
ask your agent about the relevant config files.

| `harness` verb     | what it is                                                     | port |
|--------------------|----------------------------------------------------------------|------|
| `leaf edit`        | what each leaf is, its pictures and captions                   | 8733 |
| `zones edit`       | zones and lines                                                | 8732 |
| `reading edit`     | the questions a reading left open, or a whole page by hand     | 8731 |
| `ruling edit`      | what the text leaves to rule on                                | 8735 |
| `translation edit` | a book's English                                               | 8736 |
| `edition serve`    | the reading view, its encyclopedia and atlas                   | 8734 |
| `issue edit`       | the faults proofreading found, each with its fix, to accept or refuse | 8734 |

They share one server, one door apiece; `--port` moves a door.

## Documentation

| read | for |
|---|---|
| [`docs/pipeline.md`](docs/pipeline.md) | the twelve steps, one by one |
| [`docs/edition.md`](docs/edition.md) | the encyclopedia, the reading view, the site and the EPUB |
| [`docs/multitext.md`](docs/multitext.md) | adding a book, and what its `project.json` declares |
| [`docs/decisions.md`](docs/decisions.md) | why the rules are what they are |
| [`keying_spec.md`](keying_spec.md) | how each printed letter is typed |
| [`harness/VERBS.md`](harness/VERBS.md) | every command: what it reads, what it writes, its flags |
| [`harness/README.md`](harness/README.md) | the code, module by module |
| [`CLAUDE.md`](CLAUDE.md) | the project's invariants, and the index of every other document. Agents start here |

Each book's `volume.md` says what is odd about it, what has been done to it, and what waits on the editor.

### Rights

The books are in the public domain, and the transcriptions are released under
[CC0](https://creativecommons.org/publicdomain/zero/1.0/).
What the edition adds - the encyclopedia, lexicon, notices, links and mark-up - is
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The maps and the encyclopedia's pictures come from elsewhere, each on its own terms,
which are listed at the foot of [plectrum.press](https://plectrum.press)
and in each book's `tei/corpus-header.xml`.
