# Bogoras, *The Chukchee* — annotated digital edition

Memoirs of the AMNH XI / Jesup North Pacific Expedition VII, Parts 1–3
(Brill 1904/1907/1909), ~730 pp. Public domain.

Proof-of-concept for an open ethnographic-atlas effort: web and epub editions of
public-domain ethnographies with annotated entities, indices for toponyms, species
and transcribed forms, and linkage to D-PLACE.

# Governing principle

**The failure mode that matters is fluent nonsense** — plausible output carrying no
error signal. Every design decision below follows from it. Prefer mechanical,
auditable rules over judgement; prefer "unresolved" over a confident guess; prefer
two independent witnesses to one confident one wherever a second is cheap.

**Firewall.** A rule about **hierarchies of provenance**, not about agreement with any
upstream file. No Tier-1 glyph identity may be *adopted* on a model's authority: a
model may read a scan and propose, but the reading carries its rank with it and rank rises
only by a human act. Nothing may promote a proposal, and nothing may infer a glyph from
what Bogoras's system "should" contain, from a neighbouring page, or from any corpus-wide
pattern. Book-internal apparatus (the p. 10 key, the List of Illustrations, the printed
TOC) is *not* subject to this — it is evidence, and it binds. A text's prose language is
outside it too: English, and the 1900 *Materials*' Russian, which a model reading
against the scan may promote (`docs/decisions.md`).

In the TEI this is `@resp`, naming one of the four provenance levels README.md
defines, on every Tier-1 `xml:lang` and every entity reference: `#ed` a human's
own act, `#llm` a model's work awaiting ratification, `#gt` machine output a
human ratified against the artifact (transcluded from its store), `#mz`
mechanical rule output. The last two assert nothing on their own —
**re-derived from their store on every run**, so they fail rather than go stale,
which is the whole of what admits a rank no human wrote directly.
The ranks are declared once, in the corpus teiHeader, never in a page file. A
model's ruling enters a store at `proposed` and renders `#llm`, and nothing else;
`harness tei validate` errors on a higher claim and on a missing `@resp` equally, because an unmarked span is
indistinguishable from a ratified one to anything that does not check.

**An `mz/` file names what produced it, machine-readably** — one writer,
`harness/provenance.py`, censused by `corpus provenance`. Provenance that cannot
be read back counts as none. `kind` is load-bearing: a **rule**'s output and a
**model**'s guess are both `#mz` and neither outranks a human, but they are not
the same witness.

**A comparison whose witnesses may be one witness must say so.** The hazard
recurs wherever a check's two inputs can turn out to be the same file, and keeps
being found in new places; `docs/decisions.md` records the instances.

**LLM remit.** Models read, triage, propose, restructure. A glyph they read is a
proposal until ratified; an entry or a spelling they add links at `#llm` until the editor approves it.

# Environment

- `uv` project, **Python 3.14.3**; torch 2.12.0+cu130, `cuda.is_available()`
  True in the env. `uv.lock` committed.
- `kraken` 7.0.3, pinned. **The CLI was reorganized across the 3→5→6→7 majors and
  nearly every tutorial online is 4.x-era.** Verify flags against `kraken --help` /
  `ketos --help` rather than trusting remembered or documented syntax, including
  anything asserted in this file.
- eScriptorium is **out of the loop** — keying is `zones edit` in the
  browser. The ALTO stores keep its shape and `corpus mets` still exports any
  of them for it.
- GPU: Turing card, ~100× over CPU.

# Encoding

**NFD, corpus-wide** (`keying_spec.md` §1). `harness corpus normalize` is the
gate; `--commit` writes the fixes.

**Never NFKC.** It has compatibility decompositions for two inventory glyphs and
destroys them: `ᵋ` U+1D4B → plain U+025B, `˙` U+02D9 → space + combining dot.
Any `normalize()` call must name its form.

**The ASCII policy is scoped to Tier-1** (`keying_spec.md` §1). Inside a
Tier-1 code U+002D is the only hyphen and U+0027 a trap for stress (§3); English prose
reproduces the print, **curly quotes included**. The lookalike tables differ by
scope and **must not be merged** — `test_lookalike_scope.py` holds them apart.

# Source rasters

**`scans/` is derived, not source** — `harness scans extract` **cuts** it from the
PDFs' own layers, a bitonal master per page plus its photographs, never rendered.
`docs/rasters.md` has the geometry, the coordinate migration, and what a rebuild
must swap whole.

**Page refs are `PP-NNN`** — part, and scan index within that part (`1-048`).
A page file is `<stem>-PP-NNN.*`: one kebab-case stem per text (`chukchi`,
`chukchi-mythology`, `koryak`), declared in `project.json`. NNN is a *scan
index*, not a printed folio. Part 1 runs 001–362, part 2 001–268, part 3
001–202; the printed folio runs continuously 1–733 across the volume, with
plates and front matter unpaginated. **Neither is derivable from the other**, so
a bare page number names no page and the harness rejects one. The folio is known
only where a transcribed page recorded one, and propagates via the seam ledger
(`harness/state.py`): the page says what page it is, and nothing infers it.

# Where things stand

Layout of a text, `jesup/bogoras-chukchee/` (`project.json` marks one). The
workspace `jesup/` holds `edition/{entities,geo,entity-images.json}` and
`models/` by the same relative paths, read through `layout.shared`:

    scans/  the 832 rasters, 300 dpi, bitonal but for the 236 with a photograph. Derived; not in git. The farms over it (w-figs/, w-ocr/, w-figs-blotted/,
            fig-crops/, and one per leaf kind) are derived too and point into it: a clone gets dangling links.
    gt/     the artifact reproduced or annotated, human-checked **whatever share
            a machine proposed first**: ocr/, fig/ (boxes for pictures and
            captions; no lines), zones/ (the segmentation, and the split that
            says a leaf is a plate/blank/cover/map/apparatus rather
            than a text page at all — **and such a leaf holds no zone file in
            either store: the mark is the record**), lines/ (corrections), and
            every page exemption beside them. Tracked. Caller invariants in
            `harness/README.md`.
    mz/     not-yet-human: zones/, ocr/ and fig/ as the models emitted them,
            and page-img/ as a leaf is *served*: two
            layers built from the tracked master. Derived; ignored. **No view over
            any pair**: every read names `gt/` or `mz/`, and the `ocr/` and
            `zones/` symlink views that once blended them are gone.
    llm/{ocr,zones,fig,lines}/  unreviewed: accepted readings, zones, figures, line fixes,
            and in lists in `llm/zones/` the leaves out of the text on agents'
            word alone. Never ground truth. Tracked.
    tei/    the edition's pages: `tei generate`'s join of gt/ and every ruling
            store, rebuilt on every run. **Nobody edits one**; derived, ignored.
            Plus, tracked: corpus-header.xml, gated by `harness tei header`, and
            patches/, a band's structure the generator lays its text into.
    edition/  what is served to a reader, and nothing else — a **layer**, not a
            rank: `#ed` lives in `@resp` and also covers rulings no reader sees.
            Tracked; no rule writes here but the two tools below. `docs/edition.md`.
            toc/loi/authorities/alphabet/runs/informants.json — the
              book's apparatus, amended, which is why none of it is `gt/`.
            entities/  the encyclopedia, one file per entity under its class
              (person/, place/ …). An identity is `class:slug`, which is what
              every `@ref` holds; `entity check` gates it.
            annotations/  the editor's own voice — notice/ renders above what it
              attaches to, supplement/ below; each attaches to pages, ToC
              sections or entities. `annotation check` gates it.
            fig-img/, page-img/  the touch-ups. An improvement on the page is
              what `gt/` may not be (`docs/apparatus.md`).
            translations/  a non-English text's English, at `#llm`, by two
              agents; `translation check` gates it. `docs/multitext.md`.
              The editor's own notes are rulings (`ruling note`).
            geo/  the atlas — watersheds, language areas, named features,
              coastline. **Derived but tracked**: its sources are outside
              the repo, so a clone cannot rebuild it.
              tools/build_geo.py builds, SOURCES.md records provenance,
              `geo list` is the census.
            entity-images.json  the picture ledger, derived but tracked for
              geo/'s reason; tools/entity_images.py writes it.
    config/ what a pass is tuned by, validated at load — zones.json
            marks.json. keying.json
            is the notation's tables: the workspace's, with a text's attested
            overrides laid over key by key (`docs/multitext.md`).
    rulings/ judgements about the book, keyed by what each judges, saying who
            made it, joined into every page by `tei generate`. All are in one
            database, the workspace's (`harness ruling`), which Dolt tracks in the git remote.
            No branch holds it: a clone runs `ruling create`. `ruling push` is the editor's.
            Not gt/: a row may be a model's.
    data/   machine receipts: pdf_images.json _migrated.json.
    review/ one directory per page: proposal.json (a reading, not truth) and
            decision.json (the editor's answers, by line) are tracked; the images are derived and
            ignored. See harness/paths.py.
    models/ recognizers and segmenters; fig-seg is declared, not yet trained.
    pdfs/   symlinks to the three AMNH source PDFs, outside the repo.
    train/  pure scratch, ignored; artifacts go to models/.
    At the repo root: harness/ (tests in harness/tests/) tools/ docs/ site/ concordance.md
    keying_spec.md data/tei_all.rng, the vendored TEI schema.

Counts deliberately absent — they go stale in a file nothing regenerates.
**`harness corpus state` answers**, across every store at once as no store's own
verb can; `--stage`/`--refs`/`--limit` make it a worklist, and a page is ready to
generate when its `next` is `tei generate`.

## Page segmentation

Declared types, fixed-width bands of a per-page-measured column. The design and its reasoning are
`docs/segmentation.md`; the training loop is `.claude/skills/train-zones/`;
the code-facing internals load from `.claude/rules/zones.md` when the zones
modules are open.

# Harness

`harness/` is a console script; every path resolves against the text's
directory: `--root`, else the one the cwd is in.

**Two tiers: a group, then an action** — `scans`, `leaf`, `lines`, `zones`, `reading`, `text`,
`tei`, `views`, `train`, `ruling`, `entity`, `annotation`, `geo`, `edition`, `issue`,
`site`, `apparatus`, `corpus`, `agents`, `translation`, `verbs`. The group names what it touches; the
action what it does.

**`harness/VERBS.md` is the reference** — one entry per action: what it does,
what it reads, what it writes, what its exit code means, and every flag with
its default. Its Conventions section carries the rules that hold across every
group. The reference cannot go stale unnoticed:
`harness/tests/test_cli_surface.py` walks the click command tree and fails on any
action or flag present in one and not the other, in both directions.

The conventions in one paragraph, because an agent that reads nothing else can
still violate them: **report by default, `--commit` writes**, and it gates exactly
the authored stores; **exit 0 clean / 1 gate failed / 2 usage error**, and
measurement never gates; **refs are plural** and every ref is `PP-NNN`, never a
bare integer; **a corpus run is `--all`, never an omission**; one meaning per
flag name; argument validation is the parser's.

**No ad-hoc Python for anything the harness already does** — not `python3 -c`
for a codepoint (`reading codepoints`), not a crop script (`reading zoom`), not a
heredoc onto a JSON field (`reading set`). A one-off script is a tell that a
tool is missing or under-used; reach for the verb, or extend it. The cases are in the `groundtruth-reader` agent.

**Doc precedence.** This file is authoritative on the project's invariants and
is the router to everything else. It is deliberately **not** the place for how
a pass is run, for a track's record, or for any number a command can answer —
each has exactly one home below, and a fact stated twice is a defect.
`test_doc_budget.py` holds the size and the routing; every subagent pays for
every byte of this file on every page.

| document | owns |
|---|---|
| `CLAUDE.md` | project invariants, the store layout, and this table |
| `keying_spec.md` | the character inventory. Binds both passes and human keying |
| `.claude/agents/structure-patcher.md` | a band's table, list, verse or dialogue as a patch in `tei/patches/`: the contract, whole |
| `.claude/agents/groundtruth-reader.md` | the raster→ALTO reading contract, whole — a reader's system prompt, spec transcluded |
| `.claude/skills/rebuild-groundtruth/` | dispatching a batch of readers and accepting what they read |
| `.claude/skills/train-zones/` | the zone segmenter's train→score→install loop and its measured state |
| `.claude/skills/train-figures/` | the same for the figure segmenter, dormant — trains on raw scans; its negatives |
| `.claude/skills/train-ocr/` | the recognizer fine-tune off `gt/ocr/` — why the split unit is the page, and what the stock model is narrowly bad at |
| `.claude/rules/zones.md` | code-facing zones/raster internals; loads itself when those modules are open |
| `harness/VERBS.md` | the CLI surface: every action, its reads, writes, exit contract and flags. Gated by `test_cli_surface.py` |
| `harness/README.md` | the package: modules, stores, caller invariants |
| `concordance.md` | the evidence behind the spec: aligned pairs, flags, attestation |
| `docs/segmentation.md` | the second segmentation attempt: the design and why each piece is shaped as it is |
| `.claude/skills/rule-pages/` | the layout and word agents; their rows read over |
| `.claude/skills/take-on-a-volume/` | a volume, scans to pages: order, what to look at, when to stop |
| `docs/pipeline.md` | the pipeline stage by stage |
| `docs/text.md` | the one text of a book: steps, authority, migration |
| `docs/apparatus.md` | the figure track and its editor, the List of Illustrations, Authorities Quoted and informant stores |
| `docs/edition.md` | the entity and annotation stores, issues, a word's card, the rule that links a form, `#mz`, and the reading view |
| `.claude/agents/entry-agent.md` | writing an entry, whole: whether it is earned, its class, its spellings, its gloss |
| `.claude/skills/curate-entities/` | sending entry agents and reading them over; an entry by hand |
| `docs/rasters.md` | the source rasters, the derived trees and the `tools/` scripts |
| `docs/multitext.md` | what a second text added: manifest fields, resolution, the text-layer import, language tags |
| `docs/rendition.md` | typeface inside a line (italic, small caps, letterspacing): the design, waiting on the editor |
| `docs/decisions.md` | what was settled the hard way, intact — the reasoning behind the rules |
| `bd list` | issues: what is open or to do. Never `bd dolt push` |
| `README.md` | the four provenance levels, and the edition for a reader |
| `.claude/agents/materials-reader.md` | the 1900 *Materials* reading contract, whole: two text-layer copies, the scan, the Russian; native forms listed for the editor |
| `.claude/agents/blind-reader.md` | the second reading of a word a reader kept: strips, told nothing (`reading blind`) |
| `.claude/skills/read-materials-page/` | dispatching and checking a batch of Materials readers |
| `.claude/agents/translator.md`, `.claude/agents/english-editor.md` | putting a tale into English; editing that as an English text |
| `.claude/skills/translate/` | sending both out, and reading the edits |
| `config/translating.md` | how a book's English sounds and spells |
| `.claude/agents/leaf-reader.md`, `.claude/skills/read-leaves/` | the first pass: each leaf's kind, pictures, captions; and its dispatch |
| `.claude/agents/zones-reviewer.md` | the zone review contract, any text: edits against `mz/zones/` off the scan |
| `.claude/skills/review-zones/` | dispatching zone reviewers and publishing their zones |
| `config/zoning.md` | zoning conventions: the workspace's, then the text's; the review prompt carries both |
| `.claude/agents/proofreader.md`, `.claude/agents/list-reader.md`, `.claude/skills/proofread-edition/` | faults left in the finished edition: lists, then pages |
| `.claude/skills/read-moll-page/` | the Moll & Inenlikej 1957 pass, whole. Nothing it produces enters `gt/` or `tei/` |
| `.claude/skills/read-b1937-page/` | the same for Bogoraz 1937 |

One pass reads pages: the ground-truth loop (raster → ALTO, `llm/ocr/`), one agent
per page off a queue, contract in the agent body. **No pass writes a page**
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"): every
judgement a page needs lives once in a store keyed by what it judges, and the
generator joins them. What no kind name carries — a table, verse — is a
structure patch (`ruling patch`), its text the generator's own.

What crosses a page boundary is ruled on by its two witnesses. A page
carries `<!-- opens: … -->`, the first line's indent as `zones opens` measured it
off the raster, beside the keyed label's `zone-opens:`. Where the two agree the
generator writes the seam (`@part`) on both pages; `ruling open --kind page_join` lists the gaps they
do not settle, and `ruling answer page_join` rules one in `rulings/page_join`.

# Current pipeline

A new or half-done book: `/take-on-a-volume`. `leaf queue` first; `zones predict` → `/review-zones` → `llm/zones/`; `lines predict` → `mz/ocr/`;
both → `/rebuild-groundtruth` → `llm/ocr/`; by hand, `gt/` (bare lines: a line's zone is derived by containment, never stored) → **`tei generate` → `tei/`** (by rule: the keyed
zone labels are the paragraph boundaries, every ruling store joined; it lists the lines
that changed and checks what it built) → `harness edition serve`, the reading view.

# Rulings

**A model never authors structure a store already holds.** It proposes what no
rule can decide — what language a form is, what a `MainZone-Other` band is — as a
row in that judgement's store, at `proposed`; a human ratifies,
and `ruling check` says which rows no longer reach anything. The stores are
`harness/rulings.py`'s.

**Transcription Detection** (speculative, mechanical, no judgement): inventory-glyph
match ∪ word-medial `[AEIL]` ∪ dot-above-g ∪ apostrophe-adjacency ∪ **English-lexicon
miss**. A **floor**: unmarked ASCII inventory members (`c` = English *sh*, plain `s`,
`j`, `x`) are undetectable by construction, and a hit is never a verdict — an
inventory mark fires on ordinary German too. A floor is not licence for noise above
it: the entity store's names **suppress no detector but `lexicon_miss`**. Only a spelling
ruled deliberate and read over by a second (`rulings/as_printed`) silences the rest.

**Density, measured** on the two densest pages: inventory glyphs are **3.3% of
characters** but fall in **43.8% of lines** — the expensive act is re-orienting to a
new line, not reading one already open, so **review is line-based**.

**Entities**, the **lexicon**, and the reading view are `docs/edition.md`'s.

**One file per book**: `tei book` joins the pages under `tei/corpus-header.xml`
(`docs/pipeline.md`).

