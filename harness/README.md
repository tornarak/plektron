# `harness/` — the tooling, module by module

The console script (`harness`, `[project.scripts]`). Every path resolves against
one text's stores: `--root`, else the nearest directory above the cwd holding a
`project.json`. Neither is an error only for `verbs`, `agents` and `site`, which read the repo, and
`text grep`. `uv run python -m
harness <group> <action>` is the same thing.

This file covers **structure**: what each module owns, which stores it touches, and
the invariants that bind a caller. For what an action *does* — what it reads, what
it writes, what its exit code means — **`harness/VERBS.md` is the source of record**,
held against the click command tree by `harness/tests/test_cli_surface.py`; `harness <group>
<action> --help` carries the same contract per flag and is deliberately verbose. For
the project's rules, `CLAUDE.md` governs; for the character inventory,
`keying_spec.md`.

## Stores, and which are writable

| path | what | written by |
|---|---|---|
| `scans/` | 832 rasters at 300 dpi, bitonal where the page has no photograph, each carrying a PNG `tEXt` chunk naming the PDF it was cut from. **Derived** from `pdfs/`, not in git | `scans extract --all --rasters DIR`, then `scans swap DIR` |
| `gt/ocr/` | human ground truth — the pages a reader has been through and the editor has finished. **Bare lines**: one unlabelled block a page, a line's zone derived by containment against `gt/zones/` on every read and never stored here. **The lines stand in reading order**, which is stored and never re-derived (`line_order.py`) | `reading edit`'s Finish page, and a finished page's repairs: `reading answer`, `lines split`, `lines move`, `lines box` |
| `gt/lines/`, `llm/lines/` | a page's **line fixes**, the editor's and agents' (`fixes.py`): a line added, split, given another box, read in another place or dropped as no printed line, one row each in `PAGE.json`, naming its line by its place in raster pixels; `+ _ink_exempt.json`, ink with no line and why. `lines.page_lines` lays them over the machine's lines, so whatever reads a page has them; once the page is in the text they are in its file | `lines add`, `split`, `box`, `move`, `omit` |
| `review/<ref>/lines.json` | the numbers a page's lines have had since somebody started to read it, by `@ID` and box. Tracked, since its reading is keyed by them | `reading claim`, `reading set`, `reading edit` |
| `mz/ocr/` | what the models emitted: lines from `blla`, text from CATMuS, the same bare-lines shape as `gt/ocr/` — `accept` copies this skeleton. Derived, ignored | `lines predict` |
| `gt/fig/` | figure ALTOs: boxes for pictures and captions, each caption block holding its adjudicated text | `leaf edit` (`leaves_ui.save` → `leaves.save` → `figures.save_figs`), and `zones edit`'s figure track for the boxes |
| `gt/zones/` | the **current** segmentation: the types the text's `config/zones.json` declares, fixed-width bands, `+ gt/zones/_train.lst gt/zones/_eval.lst`, one list per leaf kind (`gt/zones/_plate.lst gt/zones/_blank.lst gt/zones/_cover.lst gt/zones/_map.lst gt/zones/_apparatus.lst` — `zones.LEAF_KINDS`, asked through `is_exempt`),  `gt/zones/_rule_exempt.json gt/zones/_ink_exempt.json gt/zones/_para_exempt.json` | `zones edit` |
| `mz/zones/` | the machine's bands: configured-width ones, `dp_` ids off the segmenter or `rule_` off a text layer. Under `--decode raw`, kraken's own free polygons and ids. Derived, ignored | `zones predict`, `zones propose` |
| `mz/fig/` | figure boxes as a model emitted them, or as the PDF places them, by rule. Derived, ignored | `leaf predict`, `leaf queue` |
| `llm/ocr/` `llm/zones/` `llm/fig/` | unreviewed, and never ground truth (`readings.py`): text and figures once their reading is accepted, zones and line fixes once their review is. `llm/zones/`'s lists are the leaves out of the text on agents' word alone. `llm/fig/_catalogue.json` is the captions' museum numbers, read by two models apart (`figures._with_numbers`). Tracked | `reading accept`, `zones accept`, `leaf accept` |
| `tei/` | the edition's pages, by rule from the ground truth (`llm/` where the text publishes it) + every ruling store, rebuilt on every run and edited by nobody. Derived, ignored — except `corpus-header.xml`, which is a tracked fragment, not a page | `tei generate` |
| `tei/patches/` | structure patches: a `MainZone-Other` band's table, list, verse or dialogue, which the generator lays its own text into (`patch.py`). Tracked | `ruling patch --commit` |
| `rulings/` | the rulings database, the workspace's (`rulings_db.py`): the judgements `tei generate` joins, one table per kind, keyed by what each judges. No branch holds it: Dolt tracks it, in the git remote under a ref of its own (`ruling push`) | every `ruling` write, `ruling create --commit`, `ruling pull --commit`, `reading accept --commit`, `reading answer --commit`, `reading edit`, `translation edit` |
| `edition/entities/` | the encyclopedia: one markdown record per entity under its class directory. The referent of every `@ref`, and the source of the alias vocabulary a rule links by | `entity new --commit`, `entity approve --commit`, `edition serve` |
| `edition/annotations/` | the editor's own voice (`annotations.py`) | `annotation new --commit`, `edition serve` |
| `edition/translations/` | a non-English text's English at `#llm` | `english.py` alone, for the two agents and by hand |
| `edition/` | the book's apparatus, amended and so no part of `gt/`: `edition/toc.json` `edition/loi.json` `edition/authorities.json` `edition/alphabet.json` `edition/runs.json` `edition/chapter_images.json`, and for a text of recorded folklore `edition/informants.json` | by hand |
| `config/` | what a pass is tuned by — `config/zones.json` `config/marks.json`, validated at load | by hand |
| `data/` | nothing authored: `data/pdf_images.json`, `data/_migrated.json` and `data/opens.json` are machine receipts, `data/tei_all.rng` the vendored TEI schema | `scans extract --commit`, `zones opens --commit`, and not by hand |
| `edition/page-img/` | an editor's own version of a whole leaf, `edition/fig-img/`'s doctrine one level up. Resolved by `edition_ui.leaf_source`, **reading view only and ruled leaves only** (any `LEAF_KINDS` member, not `map` alone). **Derived but tracked**, `edition/geo/`'s split: `1-361`'s master is ChaiNNer work no script here rebuilds | by hand |
| `mz/page-img/` | what a leaf is *delivered* as — an anti-aliased linework PNG over a colour JPEG at a third scale, Mixed Raster Content. Derived and gitignored, `tei/`'s pages' disposition; `edition_ui.leaf_layers` returns both or neither | `tools/build_leaf_layers.py` |
| `mz/names.json` | the words of the book's text by key, so that loading a file that names one need not read every page (`names.py`). Derived, ignored | whatever reads a key first |
| `mz/text.json` | the book's text by passage, so that a search need not build it (`search.py`). Derived, ignored | `text grep` |
| `mz/census.json` | how often the book spells each word, which settles a line-end hyphen, so that one caption need not wait for every page (`text.Book.census`). Derived, ignored | whatever joins a broken word first |
| `mz/page_names.json`, `mz/folios.json`, `mz/plates.json`, `mz/figures.json`, `mz/mentions.json`, `mz/maps.json` | what each leaf is called, the leaves that have each page number, where each plate and each numbered figure is, where each entry is named, and each entry's map, so that the first page of the reading view does not wait for them (`stores._on_disk`). Derived, ignored | the reading view |
| `mz/native.json` | every native word of the text with the line it stands on, checked pages and unchecked apart, so that a lookup need not read every page (`detectors.native_corpus_context`). Derived, ignored | `reading lookup`, `reading edit`, whatever asks how a word is spelled |
| `edition/geo/` | the compiled shape store the atlas draws: watersheds, language areas, coastline, `+ index.json SOURCES.md`. **Derived but tracked** — its sources are outside the repository, so a clone cannot rebuild it | `tools/build_geo.py --commit` |
| `data/pdf_images.json` | the source PDFs' own embedded-image geometry: each page's master, the photographs on it, the shift from the legacy render space, and `_sources`, which digests the PDFs themselves. **Derived but tracked**, `edition/geo/`'s split and for its reason. The one witness to a figure's place that no person and no model produced | `scans extract --all --commit` |
| `review/<ref>/` | `proposal.json` + `decision.json` authored; crops/sheets/zoom/html derived | `reading set`, `reading answer`, `lines crops`, `reading zoom` |
| `scans/w-figs-blotted/` | training rasters: figures painted **white**. Derived, ignored; the 580 figure-less pages are symlinks | `views build w-figs-blotted` |
| `scans/w-figs/` | the raster of every page carrying a `gt/fig/` ALTO — a selection, not a view. Derived, ignored | `views build w-figs` |
| `scans/w-ocr/` | raster beside ALTO for every page a human has been through. Membership is `gt/ocr/`, and so is the ALTO the link names. Derived, ignored | `views build w-ocr` |
| `train/zones-seg/` | training scratch, in two halves: `data/` is the symlink farm and its two `.lst` files, `model/` each run's checkpoints. Nothing sits in the base. Derived, ignored, **read by nothing once training ends** | `train assemble zones`, `ketos segtrain` |
| `models/zones-seg/` | the models this project trains — **tracked**, each with the split it saw as `<model>.train.lst`/`.eval.lst` and a small `<model>.json` | `train install zones --commit` |
| `models/` (rest) | downloaded third-party weights, 675 MB, ignored | not authored here |

**A file's role must not live only in the directory holding it.** Blocks written by
`zones` carry an `mz_` id prefix, so a file identifies itself even out of context.

**Every read names its store, and there is no view over any pair** — a view blending
the human file with the machine's would put a blend of ranks in front of the one
layer whose subject is rank. The OCR library's `store` parameters have no default,
the `lines` CLI group defaults to `mz` (every verb there runs while the page has only
a machine reading), a corpus count names `gt/ocr/`, and a reader of one page's text
asks `readings.text_source`, which answers with the rank beside the path. `accept`
writes `llm/ocr/` by name. The one surface that chooses a store for a human — the
zones editor, opening on `gt` where a page is keyed and `mz` otherwise — reports
the store it chose and that it was not pinned.

**For zones, writes name `gt/zones/`.** `save_zones` takes no store parameter at all, which is the strongest
form of that — there is no argument in which a caller could name somewhere else. The
predictor writes `mz/zones/` through its own path and never touches `gt/`, and the
one route from one store to the other is a human in the editor: a page with no
ground truth of its own opens on the machine's reading as an *unsaved proposal*,
labelled as one, and saving it writes `gt/zones/` through the same `save_zones` every
other page uses.

`zones check --store` is `gt` or `mz`, never a free directory path, because a free
path is how a check ends up compared against its own input by typo. Over `gt/` errors gate; over `mz/` the identical
report is measurement and always exits 0, because nothing there is ratified.

## Modules

**`cli/`** — the two-tier command tree, **click**, one module per group: `_tei _lines
_reading _leaf _zones _ruling _entity _annotation _geo _edition _issue _site _apparatus _corpus
_scans _text _views _train _agents _translation _verbs`, each exposing `register(cli)` and
one `run_*` handler per action, which returns the exit code. `__init__.py` holds
`main`, `build_parser` (separate so the surface test can walk the tree without
running anything), and the rename trap. `_common.py` holds the declaration
helpers, the `out` printer, the two walkers, the rename tables, and the
multi-ref machinery.

**The tree is built programmatically, not by decorator** — `group`/`action`/
`opt`/`arg` — because that is the shape the eight modules already had, and
because it keeps the **`run_*` functions untouched**: `action`'s callback packs
click's keywords into the one namespace object they have always read. The claim
worth being able to make about a parser migration is that only the declaration
changed, and rewriting 54 handlers is the one thing that could quietly falsify
it. Measured: across 142 captured invocations, every payload and every exit code
came out byte-identical; only error wording and `--help` layout moved.

What the move buys: **shell completion** off the tree itself
(`_HARNESS_COMPLETE=zsh_source harness`); the globals parse at **all three tiers**
rather than two, so `harness zones --json check` works where argparse made it an
error; and `harness tui` appears if `trogon` is installed, guarded rather than
depended on.

**Constraints and help sections are `cloup`'s**, and they are why it is here
rather than plain click. Click has no mutually-exclusive group at all, which for
a few hours meant hand-rolled checks in `_namespace` and in `run_seam` — the
convention's own anti-pattern ("argument validation is the parser's, not an
if-chain's") with better manners. `exclusive(...)` and `require_exactly_one(...)`
put it back at the declaration: `--json`/`--toon` on **every** action, `reading
answer --text`/`--misprint`/`--meant`/`--dismiss`, and two in `agents`. The plain-click conversion had
silently dropped one such group, which is the reason to be glad of the gate.

Two mechanical notes. Click's own paired-flag form (`--continues` with `--fresh` as its off switch) was tried
first and rejected: it makes giving *both* legal, last one wins, on a verb that
writes two pages on the answer. And a constraint names parameters, which cloup
resolves against `cmd.params` **at construction** — where these modules add params
afterwards, through `opt`/`arg`. So specs are stored on the command and bound by
`seal()`, which `build_parser` walks the whole tree to call; no call site can
forget it.

**Sections** group the actions in `--help` — `zones` splits into "The store",
"The review pass" and "The segmenter". They are only
where a group's own module docstring already draws the line: a heading invented
here would teach a reader a distinction the code does not make, and most groups
have too few actions to want one. The four globals likewise sit in their own
`OptionGroup` so they stop crowding out the flags an action is actually about.

**Help text is Markdown and is rendered as such.** These strings have always been
written that way — `**bold**` for the sentence that matters, backticks for every
path and flag — because they are read in the source at least as often as on
screen, and they were being printed with the asterisks in them. `rich` renders
them (`_markdown`); a pair of regexes here would be the one-off reimplementation
this project's own rules call a tell. Only the *body* goes through it: an option's
one-line help stays cloup's, which wraps it into a measured second column, and
handing that back pre-wrapped would have the two of them wrapping to different
widths. The theme is `cloup.HelpTheme`; `NO_COLOR` and a pipe both turn it off
through `render.colour`.

**The cost, stated because it is on the hot path.** click is 28 ms of import and
cloup another 36 ms, and unlike rich they cannot be deferred — the command tree is
built out of their classes. A payload invocation went **0.11 s → 0.20 s**, which
every model invocation pays. `rich.markdown` is another 75 ms but only on
`--help`, which is a human action. That is the migration's one real regression,
and it buys completion, declared constraints, sectioned help and the TUI.

| helper | what it is for |
|---|---|
| `refs_arg(p, all_=…)` | the `PP-NNN [PP-NNN ...]` positional. `nargs` is `+`, or `*` with a `--all` whose help must name *what it enumerates* — "every page" is four different sets here |
| `page_refs(a)` | the refs named, `[]` for `--all`. **Parses every one before the caller does any work**, and holds the three-way exclusion between refs, `--all` and `--itinerary` |
| `one_page_only(a, …)` | refuses a per-page flag given several refs. `--out` is why it exists: nothing errored before, the second page overwrote the first's images |
| `out_per_ref(a, pairs)` | one ref emits what it always did; several pool with `ref` first. A list-valued field is **split out**, never left in the row: a list of records becomes a count with its own ref-keyed table, a list of scalars is space-joined into the cell |
| `walk_positionals` | `walk_surface` sees only `option_strings`, so it cannot see a positional at all; the plural gate needs this second walk |

Four things about it that are load-bearing rather than stylistic. **The globals
parent attaches to every *action* parser**, not to the group parsers: with two tiers
the last parser to run is the action's, so a group-tier registration would make
`harness zones predict --json` a parse error. **The rename trap consults the
parser's own action names** before matching a retired flag, because `--ink` is both
a retired `zones` flag and a live `zones check` flag, and a positional trap would
reject the correct new spelling. **A retired positional *value* needs its own
table** (`RENAMED_VALUES`), the flag scan only looking at tokens that begin with
`-`. And **`build_parser` takes no side effects**, so the gate test can build it
in-process.

**`out_per_ref`'s one-pair shortcut is correct at the top level and wrong in a
sub-table**, which is worth knowing before reusing it. At the top level the count
decides the shape because the caller named one page. In a split-out sub-table the
caller named several and the rows are a *subset* of them, so dropping the `ref`
column would leave a table whose rows belong to a page it does not name. `_pool`
is the unconditional form and is what the sub-tables use.

**Which treatment a list field gets is decided per field over every page, never
per cell.** An empty list cannot say whether it would have held records or
scalars, so a per-cell rule prints `errors: ""` beside `warnings: 1` in one row
and the column means two things.

This splitting used to be a second function, and `out_per_ref` *raised* on a list
field to make the caller choose. That was the wrong trade — the split is exactly
what the thinking caller writes, so refusing bought nothing and left every plural
verb whose payload happened to carry a list broken until somebody ran it with two
refs.

**The field set is decided over every payload, never `pairs[0]`** — a field absent
from page one and a list on page five reached `_pool` unsplit and tripped its guard
after all the work was done. And the `# field` sub-tables come out in the records'
own order rather than a `set`'s, since Python randomises string hashing per
process and they were reordering between runs of one unchanged command; CLAUDE.md
records the same hazard permuting a model's class map.

**A list inside a record of a list-valued payload is deliberately not handled.**
Where a payload is already one row per finding, a list in a cell means the verb is
emitting a shape that is not a table, and `_pool`'s guard firing is the right
outcome rather than something to absorb. `reading check` was found that way and
fixed at the source — its six detectors now share one key set
(`proposal_check.ISSUE_FIELDS`, built only through `issue()`), where before they
each named their own fields and a corpus sweep printed 265 findings as 51 KB of
nested blocks.

It was one module and a 1,000-line `main` until the reorganization, with `zones`
alone accounting for 38% of the dispatch. The module docstring is still the parser
`description`, so it reaches `--help`; keep it current. Action help is prose, not
labels, because these encode judgements a one-word gloss cannot carry.

**`farms.py`** — the derived trees as a declared set. `FARMS` names each one once
(path, kind, what its builder must read, what builds it, how deep a check can look);
`relink`/`rebuild` are the linking every builder shares. `survey` is what `views
check` prints.

Two things a caller must know. **`relink` follows a target that is itself a symlink**
and links the real file; a test of where a link points must assert on `readlink`, since
either link opens the same bytes.

And **`require` is the scope of the absence rule, not a general guard.** It raises
only for a registered farm path. A store that holds nothing is a record that is
empty, which is a true statement about the corpus and the ordinary state of a fresh
clone; a farm that does not exist is a question nobody asked. `paths._refs_under`
routes both through this, which is why a walk of `scans/` refuses on a clone while
an empty `mz/ocr/` answers empty.

**`parallel.py`** — one ordered map, `pmap(fn, items, jobs)`, for the sweeps whose
per-page cost is a raster decode. A **thread** pool: PNG inflate is ~0.16 s of a
page against ~0.02 s of measuring, and zlib/PIL/numpy release the GIL for it, so
threads buy the concurrency without an interpreter and a fresh `lxml`/`numpy`
import per worker — the trade that matters on a 4-core VPS, where N × the resident
set binds long before N × the CPU. Workers come from `os.process_cpu_count()`,
which honours affinity, so a run confined by `taskset` asks for what it has.

Three properties callers depend on. **Results are ordered**, because every caller
pools into a ref-keyed table or accumulates rows in scan order and completion order
would reshuffle the report by which page decoded first. **`jobs=1` builds no pool
at all** — it is the control arm, not a debug switch: the claim these verbs rest on
is that concurrency moves wall clock and nothing else, and saying so means running
both sides and diffing. And **an exception keeps its type**, gaining the item as a
note, because `cli.main` catches four concrete types to turn them into a one-line
`ERROR:` rather than a traceback; `main` prints notes for the same reason.

**A pool is the second thing to reach for.** Both sweeps that looked like
candidates had a larger win in the hot path — `unlicensed_marks` asking a one-entry
dict about every character in the corpus, `validate_page` re-reading all three
split lists twice a page — and the second was also the GIL-bound share capping the
pool's own speedup. The module docstring carries the measurements, including which
verbs were benched and left serial (pure-Python scanning gets *slower*; 0.12 ms of
lxml per page is under the dispatch cost) and the trap that cProfile's per-call
overhead overstates call-heavy code by 6×.

**`lines predict`, `scans extract` and the zone scoring pass use processes, not
this.** Recognition's cost is not a decode but baseline vectorization on one core, which is only partly GIL-free — so
threads plateau where processes do not. The measurements are `recognize.py`'s
entry below, once.

**`layout.py`** — which text a store belongs to: `project.json`'s kebab-case
`stem`, and through it `stem_for`, `ref_of` (refuses another text's stem) and
`page_files`, the listing a glob cannot express. Above the text, `workspace_root`, `shared` (the
composition: a store under the text if there, else under the workspace, by one
relative path) and `site_base`, the static site's prefix from the folders.

**`textlayer.py`** — `lines import`: a source PDF's own OCR layer into `mz/ocr/`,
rows rebuilt by rule, provenance `kind=model` with the PDF as its checkpoint.
`docs/multitext.md` has why the PDF is the model.

**`witness.py`** — `lines pair` and `reading witness`: a second copy's text layer set
beside the master's, pages paired and lines aligned by text, never by index. An
ambiguous page is named for the editor's `map` in `project.json`, never chosen;
the receipt is `data/witness-b.json`. Both copies were read by one engine, so
agreement lets a Russian line stand and never settles a native form.

**`keying.py`** — the keying rules a text is held to: `config/keying.json` at
the workspace with the text's own laid over key by key (`layout.layered`), built
once per text as a `Rules` and passed to every reader — `detectors`,
`normalize`, `validate`, `marks`, `proposal_check`, `review` —
rather than read from a module constant. Three tables are rules rather than
glyphs: `detectors` (which of the Jesup-only checks run), `tier2_scripts` and
`prose_alphabet` (what a token's script says about whether it is Tier-1).
`rules_for` judges a workspace-shared file by the workspace's rules alone. `docs/multitext.md` has the composition.

**`langs.py`** — the languages the edition can name, in one table: BCP-47 shortest
codes and their names. Which are native is each book's, by its manifest
(`layout.native_langs`), so `is_tier1` takes that set. The reading view's names and the
alias vocabulary derive from the table. A leaf, so `layout` can check a manifest's `lang`
against it; `entity check` refuses an alias in a language it lacks.

**`tags.py`** — what a native form is of the word it is filed under, in one list for every
book: `plural`, `genitive`, `diminutive`. A dictionary row's `tags`; `rulings.gloss_line`
writes "plural of X (what X means)" from it. A leaf.

**`dictionaries.py`** — what the Chukchi dictionaries of 1937 and 1957 print for a
native word: the same consonants, or one other. `config/dictionaries.json` puts the
three alphabets into one. A witness as `counterpart.py`'s is, by the same rule; its
table is not in git, and `NoDictionaries` says so.

**`counterpart.py`** — a native form's counterpart in another text by the same
author, by rule: `config/counterpart.json` maps the *Materials*' sequences to *The
Chukchee*'s, matched against the other text's ratified index as `exact`, `near` or
`none`. `#mz`, computed on every call and stored nowhere — a witness against a
misreading, never a source of a glyph.

**`informants.py`** — the informant ledger, `edition/informants.json`: its load,
its census by narrator and its gate, `apparatus informants`. The parse of each
record is held to the printed line it came from; `docs/apparatus.md` owns the
shape. The reading view sets it as the tellers' page, `/informants`
(`web/edition.informants_page`): one section per teller, each text with its
place linked where `where.entity` names a card. The tellers stay the ledger's,
not the encyclopedia's (the editor, 2026-12-25).

**`refs.py`** — the `PP-NNN` contract: `parse_ref`, `norm_ref`, `ref_in`,
`parse_context`, `figure_number`, the folio reader `_folio_in`, and the
`FOLIO_ZONES`/`APPARATUS_ZONES` vocabularies. **A leaf**, and the most load-bearing
one: `norm_ref` and `parse_ref` are the two most-imported names in the harness, and
while they lived in `context.py` every module that wanted to spell a ref had to
reach into the module that assembles a whole page's context — through a function
body, to avoid closing a loop. Splitting them out took the package from 19 mutual
import cycles to 10, `context.py` from 10 of them to 1, and function-local imports
from 392 to 259. `test_leaf_modules.py` holds it to importing nothing.

**`train.py`** — the three model-training tracks as one record: `Track`
(workdir, modeldir, split store, `mz_store`, `fraction`, ketos subcommand), the
`TRACKS` registry, the per-action pools `harness/cli/_train.py` builds its `TRACK`
positionals from, `next_run`, and the shared flag defaults `DECODE`/`MIN_IOU`/
`BATCH`. **A leaf** — `farms.TRAIN_WORK` reads its path from here rather than the
reverse, since the path is a property of the zone track and the farm is only the
half of it that has members. `next_run` replaced three copies of five lines, one
of which returned an `int` while the other two returned `"run-N"`. **The split
helpers are deliberately not merged**: `zones.load_splits`/`set_split` carry a
seven-value vocabulary (`TEXT_SPLITS + LEAF_KINDS`) against `figures`' two, so
merging them would cost the five leaf kinds. The record generalizes; the bodies
do not — `farms.build`'s name-keyed chain settled for the same shape.

**`provenance.py`** — what made an `mz/` file, as a record rather than a format:
`Producer`, the two emitters (`alto_processing` for a hand-built tree,
`kraken_step` for kraken's own serializer, `tei_appinfo` for TEI), `read_producer`
and the `census` behind `corpus provenance`. **Canopy, not a leaf** — it imports
`ns.py` and nothing else, which is acyclic for a leaf's own reason and is what lets
`zones`, `figures`, `recognize` and `generate` all take it at module scope;
`test_leaf_modules.py` holds it to that. Six writers spelled this fact six ways
before it existed, and the one that mattered was `mz/fig/`: a `propose` page
derives from the scanner's MRC segmentation and a `predict` page is a model's
guess, and the store could not say which it held. **`kind` is that field**, and its
absence is what let `train score fig --model M` name a checkpoint it never loaded.
`sha256` is always the *model file's* — a digest of the output would restate the
file and witness nothing.

**`paths.py`** also gained the page census — `all_refs`, `all_scans`,
`with_context` — for the reason its own docstring gives: finding pages needs
`farms.require` to tell an unbuilt derived tree from an empty store, which a leaf
must not carry.

**`pages.py`** — many pages built and checked over the processor's cores, for `tei
generate` and `tei validate`: `Pages`, whose processes are forked once the stores are read
and used for both passes. The caller holds the stores still (`text.held`). `remember`
and `moved` say whether the rulings have changed since the last full build, for `corpus
state`.

**`context.py`** — `build_context`, the per-page contract `reading context` prints;
`expected`, the part of it `tei validate` checks a page against; and `tier1_terms`, the Tier-1 tokens a human
has keyed on a page, which `tei generate` copies into it and stamps `#gt`.
Everything in it is deterministic and precomputed: a reader that re-derived any of
it could disagree with the validator that checks it.

Also `_running_title`, the page's own folio, read from the three zones a number can
print in — `FOLIO_ZONES`, in order of confidence — and the second witness to
`state.py`'s prediction. `APPARATUS_ZONES` is the same three, kept out of the body
and out of the text `detector_flags` reads; the exclusion is `text.py`'s and
`build_context`'s, and **not** `lines.page_lines`', which reports every line a store
holds.

`tier1_terms` is the other selection of Tier-1 tokens, and it calls
`detectors.tier2` for the same reason `native_corpus` does: `й` is `и` + U+0306 and
U+0306 is an inventory member, so an arm that skipped the test would hand
`Чукотскій` a handle the other excluded, invisibly from both sides. Both read
the one text (`text.Book`), so a form a line end or page turn broke is whole in each.

**`generate.py`** — the edition's TEI page, by rule, into `tei/`. Reads
`gt/zones/` for the paragraph boundaries (`MainZone-P` opens one,
`MainZone-Continued` does not) and `gt/ocr/` for the text, each from `llm/` where
the text publishes it unreviewed. A `Continued` band joins
the paragraph above it rather than opening one. **The keyed bands are the
paragraphs, no rule adds to them, and this module opens no raster** — its output is
a pure function of the tracked stores, so a clone reproduces it byte for byte.
`zones.paragraph_starts` gates `gt/zones/`, that being the store its findings are
answered in. **`Stores` is every page-invariant store, read once for a sweep**,
`build` constructing its own when a caller hands none, and `text.Book` holds the
rest. A store read per page changes no output, only the time, so
`test_sweep_reads_once.py` counts the reads. Splits the footnote
apparatus at its printed markers and anchors each note at the matching marker in
the body — both the printer's own marks, so both rules — and emits `<figure
n><figDesc>` where each box sits. Joins every ruling store (`rulings.py`) and lays
the text of each band a structure patch covers into the patch's elements
(`patch.py`). Where neither a rule
nor a ruling answers — an unruled `MainZone-Other` band, a note with no marker at
its head, an unmeasured opening, an entity candidate — it emits a comment
naming the question, which a ruling answers. The provenance stamp is
`<appInfo><application>` (`provenance.tei_appinfo`), an element rather than a
comment so that XPath, the schema and `tei validate` can see it.

**`entity_file.py`** — one entry's file in parts, and the only writer of one: `EntryFile` is read,
changed and written back with the rest as it stood. What a file means stays `entities.parse`'s.
**`entity_edit.py`** is an entry changed by hand: the form on its card (`harness/web/edition.py`,
`harness/web/static/js/entry.js`), another identity for it (`renamed`, which `entity rename` shares),
its deletion, and many descriptions at once (`describe`). A change is tried on the store (`entities.check`, `would`) before it is written.

**`entities.py`** — the encyclopedia store, and the one matcher over it. Parses
`edition/entities/<class>/<slug>.md` on the caption store's old pattern (heading-sliced, NFD on
read, absence is `{}`); an identity is `class:slug` and lives twice, as the
directory and in the heading, so `check` can compare them — a file's role must not
live only in its directory name. `auto_forms` is the whole bar for a machine link
to an entry: one claimant among the claims that stand (approved ones before the rest), not `auto:
no`, at `#mz` where it is approved and `#llm` where not; a form two or more standing entries claim
links instead to its derived `disambig:` card (`disambiguations`,
`link_owner`). **`match` is called by three modules** —
`generate` links with it, `context` reports with it, `validate` re-derives `#mz`
against it — because three implementations of one rule would be three witnesses
that are one. **`rule_links` is the same argument one step on**, for the
positional half `auto: once` added: it reduces a `once` form to the page's first
occurrence, and `generate` and `validate` both hold to it, because a placer and a
re-deriver that disagreed on "first" would raise a stale-stamp error on a page nobody
edited.
**`link_tags` is the third of that family**, and the one place a rule link's tag
is chosen: a geographic class takes `<name>` carrying the type its class maps to,
every other class takes a bare `<rs>`, and enclosing a span the page already
marked `<name>` takes `<rs>` whatever the class. `validate` holds the other end,
erroring on `#mz` at a `<name>` outside `GEO_CLASSES`. `children`/`ancestors`/`roots` walk the tree — which is
containment in general and not the geography's: they read no coordinate and no
shape, and they lived in `geo.py` until a caller wanting a people inside a
people had to import the atlas to get one. `geo` re-exports the first two.
**`tree_parent` is the edge those walks follow**, `within:` if there is one and
`part-of:` otherwise, the fallback scoped to `people:`. One function because
five callers must agree exactly — the three above plus `geo.extent_of` and
`geo.unlocated` — and a tree disagreeing with the extent would draw a node in
one place and frame it on another. **`kin_parent` is the other edge, and `kin_children` inverts it** — `part-of:`
first and same-class only, the encyclopedia's hierarchy against the atlas's. Two
callers, the class index and a card's own tree (`edition_ui.kin_tree`), and one
inversion for the same reason `tree_parent` is one function: they draw the same
tree and two walks of the same field would eventually draw two different ones.
`within:` is now held to the four
geographical classes at both ends and `entity check` gates it: a people filed
inside a village was borrowing an extent, which `geo:` says directly, and it hung
from that village in the tree as the price. The parser refuses an unknown field
rather than dropping it, `RETIRED_FIELDS` excepted: `part-of:` was silently
discarded by a `[a-z]+` key pattern that could not match a hyphen, and every gate
passed. `area:` is retired there too — a second location field beside `geo:`,
which now repeats and holds a point, a shape or another entity's extent.
`occurrences` finds where an entity appears across a **caller-supplied** page
list: its links, and the alias hits nobody has linked.
`harness entity rename` and the form on an entry's card are the only things that move an identity,
and each regenerates every page that names the old one.

**`refresh.py`** — pages behind their stores, both ways of asking put to the builder.
`behind` builds a page again and names the entity links the one on disk lacks: `tei
validate`'s `out-of-date` rule, which says how old a page is and never whether it is right,
the two being one builder's work. `refresh_pages` rebuilds every page whose text has a name
of the entities given (`entities.naming`) and returns those that changed: `entity alias`,
`entity approve` and an approval in the reading view all go through it. `rebuild` is a saved
form's, a rename's and a deletion's: the pages naming the entry as it was or as it is. **A save
that changes only what no page is built of builds none** (`UNSEEN`: the description, where it
is, its pictures); a field the builder comes to read must leave that list, which
`test_entity_edit.py` holds it to.

**`picture_text.py`** — what each picture shows, for a reader who cannot see it: the rows of
`rulings/picture_text` in every book of the workspace, this one's first, and the rows whose
picture is gone (`docs/apparatus.md`).

**`pictures.py`** — the one way a picture is named, wherever the edition hangs one: a
cover, a chapter's head, an entry, an annotation (`docs/edition.md`, "Pictures"). Every
reader of an `image` field goes through it, the EPUB and the joined book too; the grammar
is `picture_names.py`'s, a leaf. An entry
that names none takes Wikidata's P18 through its own `link: wikidata:` (`#mz`). Commons'
bytes stay on Commons; `edition/entity-images.json` is the ledger of which file and under
what licence, keyed by Wikidata and Commons ids so `entity rename` never has to touch it.

**`addresses.py`** — every address the edition writes for a thing whose identity
is not already one, and a leaf. An identity (`person:bogoras`, a form's exact NFD
string) is what the stores hold; an address (`entity/<class>/<slug>`,
`lexicon/<stem>-<hash8>`) is what a reader, a static host and an epub see, and is
always lowercase `[a-z0-9._/-]`. A lexicon address is the form's SHA-256 prefix
behind a legible stem, both functions of the form alone, so `tei_html` can write
one into a render cached on the page's bytes. The scripts and the crawler read
addresses off the page and never build one from an id.

**`annotations.py`** — the editor's own voice, `edition/annotations/`: a `notice`
renders above what it attaches to, a `supplement` below, and the class *is* the
placement (`ANNOTATION_CLASSES`). Attachment — to pages, ToC sections or entities —
is declared on the annotation and never on its target, and `status:` gates it: a
`proposed` annotation has its own page and attaches to nothing. `annotation check`
gates the store.

**`issues.py`** — what somebody thinks is wrong with the finished edition: `issue` and
`issue_note`, two tables of the rulings database that are not in `rulings_db.TABLES`, since
every page carries those tables' digests. `find` is the one rule for where words stand, and
`FIXES` what accepting an issue writes, through the module that owns each fix.
`harness/web/issues.py` is its screen, on the reading view.

**`issue_looks.py`** — an issue's own piece of the scan: its line with a bar under the words, or
its picture with the box drawn. The screen shows one with each issue, and `issue look` lays
several out on one image for a coordinator.

**`issue_rounds.py`** — agents over the finished edition: a list or a run of pages cut into
batches, kept and claimed by `rounds.py`'s code under `review/_rounds/issues/`. A batch is
written out when it is claimed, so its agent sees the issues filed since the round was cut.
`done` is where a spelling batch's good words become rulings, all of them or none.

**`shortfalls.py`** — what a finished book leaves out line after line: a link on part of a longer
name, a name with no link, a paragraph run into the one before. Measured, never written.

**`proof_page.py`** — a finished page as lines of text for whoever proofreads it, links and
corrected misprints written out, and a translated paragraph's English under it. A block of a kind it does not know is text all the same: no
page may come out shorter than it is (`test_issue_rounds.py`).

**`translation.py`** — a non-English text's English, `edition/translations/`, at
`#llm` and never more. A unit is a `<p>` or `<note>` of the page's TEI keyed by the
letters of its source as printed, so a corrected line unmatches the English rather
than leaving it stale in front of a reader; a settled hyphen or an erratum does not. Every native form in a unit's
source must stand verbatim in its English. `translation check` gates it;
`docs/multitext.md` owns the design. `english.py` is its one writer, judging each block by
itself; `english_rounds.py` cuts a book into tales, hands them to the two agents and to the
coordinator who reads the edits, and says what is left; `english_words.py` is how a word of the
text's own prose is put, a row of the dictionary found by any of its endings.

**`editorial.py`** — the editor's short notes, the `editorial_note` rulings: each on a
block of any book, after words of it or of its English, laid in when the page is drawn and
ranked as the rulings are. One whose words are gone sets at the block's end, and `ruling
check` lists it (`lost`). `ruling note` writes one. **`see_also.py`** is its sibling: a line
that leads to a section or a page of any book of the workspace, its words read off that book as
the page is drawn. `ruling see` writes one.

**`english_text.py`** — a block's English cut into its pieces: its names, native words,
note marks and short notes. The reading view and the joined book each set what it gives,
so neither reads the marks for itself.

**`tei_html.py`** — `tei/`'s pages to HTML, for the reading view. The apparatus is
rendered rather than tidied away: an unratified rank is marked and an editorial
comment becomes a flag, because a page with an open question must not look
finished. `crop_style` places a raster box inside a clipping frame in percentages
only, so a crop scales to whatever width the panel has.

A Tier-1 span becomes a lexicon link **keyed by the bare form**, ruled or not: the
handle is lang-less by design, and the lexicon does not key on language. `_is_tier1` is the discriminator — a native
`xml:lang`, *or* no language and an `@index`, which is the generator's handle. Not
"no language" alone: the detector fires on a combining diaeresis, so that would
link ordinary German.

**`ipa.py`** — a keyed Bogoras form to imputed IPA, by rule. Reads no scan and
proposes no glyph, so the firewall is not what it answers to; what it answers to is
fluent nonsense, which is why a character with no row makes the whole form
`partial` and is *named* rather than skipped. A sort the p. 10 key only describes has
this edition's symbol for it, graded `read`.

**`speech.py`** — that IPA to a WAV, by shelling out to `espeak-ng`. Lifted from the
Moll reader's `tts.py` (in gitignored `scratch/`, so absent from a fresh clone),
so its rejected-library reasoning is not re-argued here; what
is new is that **every row of the phoneme table carries the readback espeak actually
gave it**, measured in a frame, and the test compares the table against the installed
binary. That is what caught a bare `r` becoming the English approximant before any
vowel, and `r^` rendering while swallowing what came after.

**`geo.py`** — the compiled shape store, read-only, and the checks over it. Imports
no geometry library: the store's longitudes are already normalized into one
continuous window, so what is left is arithmetic — the heavy work happened once, at
build time. `entity check` gates that a `geo:` member *resolves*; everything geometric is
`geo verify` and **reports**, because a containment disagreement says one of two
authored facts is wrong and cannot say which.

**`harness/web/static/js/geomap.js`** — a selection of places composed into an inline SVG
map, in the page, so a static host draws what a live one does. It is handed the
store's per-entity facts (`edition_ui.atlas_data`, served as `/geo/atlas.json`) and
the shapes by id, and owns only what depends on the selection and how far out it is zoomed:
members joining it, the frame, the layers, pins, the tree, the projection. `mapdata.js`
fetches for both maps, `entrymap.js` is an entry's own and `map.js` the pinned one. Equidistant
cylindrical with a standard parallel per map, so a lat/lon box is a rectangle. One
1000-unit `viewBox` on the longer side, which is what lets one decimal place be
enough at every zoom and keeps a pixel dimension out of it. `render`'s `mark` is
carried, never computed: `compose` decides `basin` from the shapes' *type*. Every
path carries the entity it belongs to (`owned`), because nothing about a path
recovers it — and that is what a hover highlights on. Tested under bun.

**`edition_ui.py`** — the reading view's domain layer; its routes are
`harness/web/edition.py`. Two columns, a stack of entity/lexicon/scan cards under one map pane, the encyclopedia as a tree over the class, and its audit queue. A footnote marker is not a card — it keeps its href and jumps to the note at the foot, which is already on the page. An entry's card has a map of its own; the pinned map is not a card but the pane, and the map button on an entry's card moves the entry to it. A hover *is* a card, fetched early and floated pointer-inert, which is why it never competes with the stack. Serves every page in
`tei/`; what is unsettled inside a page is marked span by span, on `@resp`.
Writes `edition/entities/` on a click without `--commit`, as the other editors
write their stores, and **rolls a write back if `entity check` fails on the
result** — every `@ref` in the corpus resolves against that store.

**`alphabet.py`** — the alphabet key as a chart. Joins `edition/alphabet.json` (both
printed accounts of Bogoras's notation, and Mythology's arrangement of them) to
`ipa.RULES`, `ipa.MODERN` and the corpus's own attestation counts. **It settles
nothing**: where the witnesses disagree the chart shows all of them. `check` also
compares the store's codepoints against `keying_spec.md` §2.2-2.3, which owns the
inventory — the fact is held twice on purpose and the comparison is what makes
that safe.

**`apparatus.py`** — page-runs: spans of scans the edition serves as one document
(`edition/runs.json`), the anchor vocabulary, the folio index over three ranked
witnesses, and `locate`, the single resolver every redirect route goes through.
**The locator and the anchors are the load-bearing part, not the renderers**: a
chapter is a run with a derived span, and nothing downstream may care which kind
it got. `apparatus runs` is the gate. `docs/edition.md` has the model.

**`chapters.py`** — the chapter runs `apparatus.runs()` folds in: each span from
the leaf its chapter milestone stands on to the leaf before the next one's, read
off the page the edition renders (`tei_html.page_source`). Refuses, rather than guesses an end, where
an opener is missing or doubled. Uncached by design — it reads every page — so
a caller holding `harness/web/stores.py`' copy passes it in (`run_for(among=)`,
`locate(among=, heads=)`), and a caller wanting only store-backed runs reads
`load_runs`.

**`state.py`** — derived seam state. Folio comes from a page's `<pb n>` in `tei/` and
propagates forward; `expected_folio` is null wherever the chain breaks, and null is
the answer, not a failure. Also the ToC lookups (`toc_window`, `toc_search`,
`toc_starts`, `toc_containing`).

**`entry_state` reads two bounded things**: a backward walk stopping at the first
untranscribed page, and the milestone fold over its **own part** up to itself, since
`tei validate --all` and every `reading context` pay it per page. The only memo is a dict
local to one call, so nothing is stored and nothing needs invalidating;
`test_folio_fold.py` holds it by spying on `_tei_facts` and asserting what gets *opened*.

**`ids.py`** — structural ids, `{kind}-{PP-NNN}-{ordinal}`. The ordinal is the
element's **position** among same-kind elements in document order, not a tally of
ids minted — so ids are sparse, every one is verifiable by counting the tree alone,
and adding a referrer to one element never renumbers another. Kinds are exactly
what something can point at (`ids.KINDS`); a kind no referrer can name would be
dead surface in the gate. `page_glossary` reads the term↔gloss pairs off
`@target` alone and counts, never guesses, a term with none. Note the trap the ordinal
creates: it is not the printed item number, since `1-100`'s item 4 holds two terms.

**`seam.py`** — reading a seam back. A gap carries one fact — is an element open
across it — and that fact lands on two elements, one per page, as `@part`: two
independent bits (begins-before, runs-past) spelled as nothing/`I`/`M`/`F`. The
generator writes it (`generate.seam_verdict`, `_mark_seams`) where the measured
indent and the zone label agree, and from `rulings/page_join` where they do not.
What stays here is the flow elements a seam marks, the neighbouring refs, and
`tail()`, which `context` surfaces as `prev_tail` — the previous page's last element
as *markup*, since a flattened excerpt loses the `@n` and `xml:lang` that are the
seam's actual witnesses.

**`validate.py`** — the gate. `validate()` plus `Report`, whose `at(rule)` files what is
found under the rule that found it, and `FIXES`, the step and command that put it right.
Exit 1 on FAIL. Also
`check_corpus_header()`, behind `harness tei header`, which holds `RESP_RANKS` and
`tei/corpus-header.xml` to each other: two files carry one fact, and per-page
validation deliberately never resolves `@resp` locally, so nothing else could notice
them drifting apart.

**`schema.py`** — the *conformance* check, against committed `data/tei_all.rng`
(TEI P5 4.12.0). Answers "is this actually TEI", which `validate.py` cannot: every
project rule there is expressible in conformant TEI, so a file can satisfy all of
them while using an attribute TEI never defined. Neither subsumes the other.
`check()` for a page, `check_header()` for the bare `<teiHeader>`, which has no
conformant container and is wrapped in a minimal `<TEI>` in memory — never on
disk: the document it heads is `tei_book`'s. The
page goes first to the grammar **cut** to the elements it holds, which gives the
same verdict in milliseconds; what that refuses goes to the whole of `tei_all`,
~12 s to compile, once per process. `validate()` and `check_corpus_header()`
default `schema=False` and only the CLI turns it on.

**`detectors.py`** — two jobs, deliberately: (a) speculative triage, `detect_all`,
whose output is a flag meaning "worth a look"; (b) the corpus-frequency mining behind
`reading counts` and `ruling open --kind spelling`. Plus `unlicensed_marks` over the text's `mark_license`, which is **not**
triage — it answers "impossible", is reported as an error, and is the one check here
that can block a write.

**`normalize.py`** — corpus normal form: NFD (never NFKC), §2.9 spacing, and the
lookalike census. The bare form reports; `--commit` writes.
NFD and spacing are mechanical so they may be written unattended; every lookalike is
report-only, because it is a human ruling.

**`text.py`** — the one text of a book, built from the lines: `Book(root).page(ref)`,
and `unaccounted`, the check that puts it back together. The page is built from it;
`docs/text.md` says what still joins for itself. A book outlives a misprint ruled and a name
added to an entry (`recorrected`): its lines stay cut, and what was worked out of its words
is worked out again.

**`search.py`** — the search over that text, and over the lines as printed (`text grep`).

**`kept.py`** — what is gathered from the whole of a text (`mz/names.json`,
`mz/text.json`, `mz/native.json`, `mz/census.json` and the reading view's indexes), kept on
disk until the text or the code changes. Whatever a gathering reads beside the text is the
caller's to name, in `also`.

**`hyphens.py`** — the evidence for a line-end hyphen nobody has ruled: how the
workspace's books print the word's two halves elsewhere (`ruling open --kind hyphen`).

**`lines.py`** — line identity as the addressable unit, plus the crop/sheet/zoom
writers. Best-documented module; read it before touching geometry.

**`line_order.py`** — a `gt/ocr/` page's reading order is the order of its lines in
the file: `page_lines` reads it so and never re-sorts it, where an `mz/` page is
ordered by geometry (`lines.reading_order`). Two halves every act that moves a line
shares — `lay_out`, setting a tree's lines in an order, and `rekey`, moving every
key that names a line by index (`decision.json`, `proposal.json`, `covered_by`) with
its line by `@ID` — and `move_line`, `lines move`. Caller invariant: **a write that
moves a line moves its keys in the same act**; a key left behind names whatever line
comes to stand at its index, which is what `2-068`'s review held for seven weeks.
An `mz/` read of a checked page takes the checked page's indices by `@ID`
(`lines.renumber`), so `reading witness`'s default witness joins the lines its keys
mean.

**`reading_order.py`** — `reading queue --order`: the unread pages in the order that
front-loads the lexicon, greedily, re-derived from the stores on every call. Each
step takes the page whose not-yet-seen forms recur most on the other unread pages;
the forms are the text layer's, merged by `marks.reduction`, so the numbers are an
order's evidence and never a census of the lexicon.

**`glyph_key.py`** — a text's glyph key, `config/glyph_key.json`: crops of the
face's confusable letters cut from `gt/ocr/` lines, which `reading zoom` hangs under
its sheets and `reading key` renders. A cell without the editor's `ruled` is a draft
and reaches no sheet; the loader holds each cell to its ratified line (the glyph
in the line's text, the crop inside its box) and aligns cells on a baseline
measured off each line's ink.

**`linefit.py`** — a line's outline and baseline from its ink, for pages whose boxes are a
text layer's font metrics. `fit` takes every box of a page, textless ones too, and never
the text, so a line can be cut the same for training and for reading; `astray` sets the
text's spaces beside the ink's gaps, for training alone.

**`recognize.py`** — a raster to text: `blla` baselines and CATMuS recognition over
the blotted raster, written to `mz/ocr/` as bare lines, one unlabelled block a page
(`flatten_page`). It reads no zone store: a line's zone is `page_lines`' to derive
by containment against `gt/zones/`.

Three caller invariants. **It cannot name `gt/ocr/`** — there is no `store` or
`out` parameter, the property `save_zones` has and for its reason: a write
landing in a store nobody meant to touch. **What gets serialized is the
`ocr_record` list the recognizer returns, never the lines with `text` set on
them**: `serialization.serialize` reads `record.prediction` and nothing else, so
the obvious spelling writes `CONTENT=""` on every line, a well-formed page with no
words on it, which is the `gt/fig/` failure exactly.

Third, **`serialize`'s `sub_line_segmentation` defaults to `True`** and must be
turned off: handed `ocr_record`s it emits a `<String>` per word, an `<SP>` per space
and a `<Glyph>` per character, which is 3375 glyphs and a 1.4 MB file where
`gt/ocr/` holds 49 strings in 30 KB. The size is the symptom; the rule is that
`accept` copies this store's skeleton into the page's text, so the two must be the same
shape. They read alike either way — `page_lines` concatenates a line's `String`s —
which is how the divergence survives until something reads `String/@CONTENT`
expecting a line.

Both serializer traps were found by reading a written page back rather than by
trusting what the writer reported about itself; neither raised an error, and the
file looked right from the outside.

**Recognition goes through `kraken.tasks.RecognitionTaskModel`**, not the
deprecated `rpred.rpred` that kraken 8 removes. Two traps in the swap. The config's
`device` is **Lightning Fabric's**, handed straight to `Fabric(devices=…)`, so
`"cuda:0"` fails as `invalid literal for int()` naming neither the field nor the
model — `_fabric_placement` translates, and the rest of the module keeps torch's
spelling because `blla.segment` does. And `no_legacy_polygons` moved from an
`rpred` argument to a config field **with its default flipped**, so leaving it
unset silently restores the slow polygon path.

**`predict_all` parallelizes across processes, and `predict_workers` says how
many.** It is not the only such sweep any more — `zones.predicted_zones` does the
same for `train score zones` and `train install zones`, on the same evidence — so the sizing
rule, the VRAM constant and the worker stderr capture now live in
`parallel.py` (`gpu_workers`, `VRAM_PER_WORKER`, `capture_stderr`,
`worker_output`), which sits under both; `zones` cannot import `recognize`, the
graph running the other way. `predict_workers` remains as the name this document
and `VERBS.md` cite. What the two share is that their cost is not a decode: a page is ~17 s, `blla.segment` ~15 of it and
recognition ~1.5, and the segmenter's time is scipy `correlate1d`, shapely
`intersection` and kraken's own boundary tracing — vectorization on one core, with
the GPU at ~4.5% throughout. Only ~55% of that is GIL-free, so threads plateau at
1.8× where four processes give 2.8×. Consequently `batch_size` is nearly inert
(17.4 s/page at 1, 16.8 at 32) and `num_line_workers` is 0, since it spawns
processes to feed a 1.5 s phase.

`spawn`, not fork — a forked child inherits a CUDA context it cannot use. The
worker count is capped by **free VRAM as well as cores**, read off the card at run
time: a worker holds ~1.6 GB of CUDA context (the weights are 22 MiB of it), and a
constant here would be wrong on the next machine, the same argument the column
measure rests on. An explicit `--jobs` wins outright, including one that will not
fit, which is `predict_skip`'s `single` rule applied to a different resource.

**It also holds the recognizer's own training track** — `remark_eval` and
`assemble`, the `zones`/`figures` pair a third time. Here rather than in a module
of its own for the reason those two are where they are: a track's layout belongs
beside the model it fits, and this is the module that loads and runs the
recognizer. The split marks live in `gt/ocr/` and are read and written by
`figures`' `load_splits`/`set_split`, which take a `store` parameter for exactly
this — a second track need not carry a second copy of the same four functions.
The import runs `recognize` → `figures`, which is a direction the graph already
allows.

Two caller invariants, and both are inversions of a sibling's. **`assemble`
links `scans/w-figs-blotted/`, where `figures.assemble` links the raw scan** —
one rule, that a model trains on the raster it will be asked to read, and `ocr
predict` reads the blot. **An unmarked page goes into neither list**, where both
segmentation tracks default one to `train`: harmless there, but here it would
enlarge the training set between a `remark_eval` and a run, so two figures
compared across that boundary would have been taken over different sets. Nothing
in this module trains anything; `assemble` reports the invocations and runs none
of them. The loop and its judgement are `.claude/skills/train-ocr/`.

**`accept.py`** — a page's reading put into the text at `#llm` (`reading accept`): refused
while `reading check` has a question its reader has not answered. `land` puts what the
reader judged beside the lines into the rulings, one batch for all the pages accepted.

**`doubts.py`** — what is still asked of the editor about a reading (`reading doubts`) and
the editor's answer, kept on its line and written into the page (`reading answer`). A line
answered on a page a model read is the editor's, and no other line of it is.

**`hand.py`** — what the reading screen (`reading edit`) shows and saves: which pages have
questions open, a page whole with its questions on their lines, a line saved as the editor's,
a misprint ruled on, and the page finished into `gt/ocr/`, the one way a page gets there now.
Its routes are `harness/web/review.py`, its keys `harness/web/static/js/reading.js`.
Finishing stores the lines in reading order, so an index may name another line after it.

**`readings.py`** — which store a page is built from and at what rank, and which lines of a
model's page the editor has answered for (`checked`).
Every reader of a *page's* text goes through `text_source`; every *corpus* count names
`gt/ocr/` and must go on doing so. `zone_source` is the same for the page's zones, and
`fig_source` for its figures: `figures.page_zones`, `page_alto` and `page_refs` read
through it, and `figures.zones` never does.

**`folios.py`** — a page number: how one is looked up (`key`), and the numbers of leaves that
are not text, which nothing else records (`recorded`, `record`). `apparatus.folio_index`
joins them to the page's own.

**`harness/web/omnibar.py`** — the two files the omnibar goes through, every place in a book and its
words (`places`, `words`), each kept in `mz/` and sent once (`send`); `harness/web/static/js/omnibar.js` is
the bar.

**`page_names.py`** — what a leaf is called to a reader, `p. 28` or `Plate IX, facing p. 167`
(`names`), and the pages authored prose cites by their scan, in those words (`Citer`).

**`leaves.py`** — what is on each leaf, before anything is read: the leaf pass's grid,
the gate on its verdicts, and what takes one into `llm/fig/` (`accept`). A reader's boxes and
captions stand at once; its *kind* takes a second witness (`agents_say`). `asked` is what is
left to ask, `answer` one thing the editor's, `save` the whole leaf. `dispatch.LEAVES` is its
track.

**`leaves_ui.py`** — `leaf edit`: what the page is shown of a leaf (`state`) and what a save
makes of it. Only what differs from the state it was opened on is the editor's, unless the
leaf is marked done. Its routes are `harness/web/leaf.py`; the boxes are `harness/web/static/js/boxes.js`, which
`zones edit` loads too.

**`apparatus_read.py`** — a list the book prints about itself, read by two agents: `lay`
makes each a copy of the book holding the scans and no answer, `take` brings both drafts home to
`review/_apparatus/`, `issues` is a draft's gate, `differ` pairs the entries of two readings and
says where they part, `against_store` sets a reading beside the list a book has already.
`accept` writes the edition's store off the first reading and the editor's answers (`asked`,
`answer`), at `#llm` until `approve`. The driver is `harness apparatus`.

**`three_way.py`** — `merge`: a file a command writes and a person edits, written again with both
keeping their own, a contradiction named and not settled. `apparatus_read` lays the stores and a
book's notation by it.

**`letters.py`** — the letters a book's key explains: `sheet` shows each beside the character
proposed, `waiting` which the editor has not ruled, `unready` why no page may be read yet
(`dispatch.queue_refs` asks), `notation` what the ruled ones change of the workspace's keying
rules.
`docs/apparatus.md`, "Reading a printed list".

**`leaves_twice.py`** — the leaves a second reader sees (`leaf twice`), in `twice`'s manner:
which they are, the copy they are read in, and what the random ones say of the rest.

**`zones_accept.py`** — an agent's zones and lines into the text (`accept`): what holds a
page back, what is asked of the editor (`asked`), their `answer`, and `compare`, two makings
of a page by what they make of its text. The zone editor, the trainer and every measurement
of the segmenter name `gt/zones/` and must go on doing so.

**`zone_answers.py`** — the editor's word on single zones of an agent's page
(`review/PP-NNN/zones_answers.json`), kept by place and laid over whatever review comes after.

**`zones_hand.py`** — what `zones edit` does beside drawing zones: the page's lines as the
line track draws them (`line_state`) and each put right (`line_edit`, through `corrections`
and `line_order`, as the editor's), the page's questions (`asks`) and the editor's word on
one thing (`answer`, `settle`), the pages to open on where none is named (`to_do`). A line
edit carries a digest of the lines it was made on, so one made on a page that has changed
since is refused. **Saving a page makes an agent's line fixes the editor's** (`finish` before
the save, `take` after). The script is `harness/web/static/js/zone-lines.js`.

**`zone_questions.py`** — a question about how the whole book is zoned, asked once: its places
are in the reviews that name it, the editor's answer in `gt/zones/_questions.json`, laid over
each as it is read, and an agent's word that two are one in `llm/zones/_questions.json`.

**`zones_twice.py`** — pages zoned twice (`zones twice`), in `twice`'s manner. The second
review comes home as zones and lines in their places, not as edits: its numbers are its copy's.

**`review.py`** — span diffing, the answers' file (`save_decisions`: temp-then-rename, a
`.prev`, and an append-only `.jsonl` journal), a line as the reading screen draws it
(`line_blocks`), and `corrections`. `corrections` lives here
rather than in `proposal_check` because it reads *both* `proposal.json` and
`decision.json`.

**`calls.py`** — what a page's reading cost, written by the tool rather than
recalled: one line per image-producing call, appended to
`review/<ref>/calls.jsonl`, which `reading calls` hands the adjudicator. A reader's own
tally comes out flattering, so the count is never the reader's. Append-only
and tracked. The images themselves go once the page is accepted (`paths.clean`).

**`redraw.py`** — an image a reader was shown, made again from that log (`reading calls
--redraw`): each crop's rectangle on the raster is in it, so nothing that moved since
changes the picture.

**`twice.py`** — the pages read twice (`reading twice`): which they are, the copy of the
book the second reader works in, the lines the two readings differ on, and the error rate
the editor's answers show. The second reading is `review/<ref>/second.json`, tracked; a third (`--third`), `third.json`.

**`intertext.py`** — links from one text of the workspace into another. An entity
card's `link: text:NAME` says which sibling text is a source's edition (and
`text:NAME/TOC-ID` which tale in it); `link_citations` makes `p. N` after such a
source a link to wherever that edition places folio N, through its own
`apparatus.locate`. Applied in `edition._leaf_doc`, after the memoised render, for
`figrefs`' reason: where the other text places a folio is its stores' answer.
`site.upstream` reads the cited text for the same reason.

**`targets.py`** — what a marked reference points at, as an id or the reason there is none,
never an address: a page, a chapter, a numbered text and its notes, a footnote, a plate, a
figure. `Targets` holds a text's lookups; `of` fills them off the stores and
`web/stores.targets` off the server's caches. The reading view makes a URL of the answer and
`tei_book` a `@target`, so the two cannot part.

**`tei_english.py`** — the English and the short notes in the joined book, beside each
block (`docs/pipeline.md`); and `one`, a copy of the book in one of its languages, or in
both, which the EPUBs are made of.

**`tei_book.py`** — the pages joined into one TEI document (`tei book`; the site's
`/STEM.xml`): page turns closed, the Contents' divisions, ids and targets, the printed lists,
entity records, the lexicon, the editor's annotations.
It decides nothing: where two pages do not meet it leaves them and says so in
`Book.problems`. Never read back.

**`epub/`** — the joined book as an EPUB (`edition epub`; the site's `/STEM.epub`, or three for a translated text).
`xhtml.py` cuts it into parts and sets each as XHTML, `back.py` makes the entries, the
lexicon and the place index, and `package.py` the contents, the file and EPUBCheck's
verdict; `cover.py` draws the cover round the text's picture, set by Typst (`cover.typ`) in
the Century of `cover-fonts/`.
**Those four are given what they set and import no store** (`test_epub.py`);
`make.py` alone knows the text's folder: which EPUBs it has (`texts`), and the pictures, the
maps, the cover's picture and the date.

**`pdf/`** — the joined book as a PDF, paged as the print is (`edition pdf`). `place.py`
says where each printed line stands, off `gt/ocr/`; `stream.py` finds its words, links and
italics in the joined book; `sheet.py` says what is on a leaf, `lists.py` on a leaf of the
lists the book prints, `own.py` on one of the edition's own pages, out of `epub/`'s, and
`book.py` puts the whole in one dict. `book.typ` sets that; `press.py` runs Typst on it and
reads the file back. **Those import no store.** `make.py` alone knows the text's folder.

**`word_cards.py`** — what a native word's card says, off the dictionary's rows: the site's
card and `tei_book`'s lexicon entry are one reading.

**`figrefs.py`** — the cross-references the prose sets at its own pictures:
`(Plate XXVII, Fig. 3)`, `Fig. 87 represents a knife`. `scan` reads a string and
reports what the page prints; `resolve` takes those spans plus `figures.by_number`
and `figures.by_plate` and says which crop each names. **The two halves never
meet in one caller by accident** — `tei_html` calls only the first, because
`stores.render` is cached on the TEI's bytes and a crop handle baked into that
HTML would outlive the box it named. The join is `targets.py`'s, asked by `figref_rows` in
`harness/web/edition.py`, as `<figure>`'s is `_figures`'s; `_hang_pictures`
renders both into the served page, so the cut is a cache boundary and not a
no-script one.

**Two guards, and they are independent witnesses.** Bogoras cites Nelson's and
Sauer's plates in the same words as his own, and `Sauer, Plate XIV` collides with
this book's Plate XIV outright. `foreign_citation` reads the prose in front of
the numeral and refuses where an authority's name governs it, stepping over
the book's `furniture` pattern to reach the name; the names come from `Authorities Quoted`, so
telling them apart is a lookup in a store a human keyed. `outside_the_book` asks
a question with no judgement in it — does the book print a picture of that number
at all — off the printed List of Illustrations, which carries plates I–XXXV and
figures 1–302. One reads the sentence and one reads the number, and neither can
be talked out of its answer by the other's blind spot: the first is silent on
Boas's `Fig. 525`, which names its author *after* the numeral, and the second is
silent on every foreign citation that happens to fall in range. Both must pass
before a reference is treated as this book's. `docs/decisions.md` has what the
sweep that found the second one turned up, and `tei figrefs` is that sweep as
a verb — the census, through the join the view serves rather than a second
reading of the same stores.

**`reference_patterns.py`** — what `figrefs` and `citations` match by: the rows of
`rulings/reference_pattern`, compiled (`rulings.reference_patterns(root)`), and `NAMES`, the
rows each kind must have. Neither module holds a pattern of any book's.

**`citations.py`** — which work a printed citation names, for the one case no
alias reaches: a bare surname the man and the book share (`Wrangell, p. 338` is
the book, `in conversation with Wrangell` the man). The page locator after the
name decides it, through `Authorities Quoted`'s sigla and each `source:` entry's
`authority:`. It only chooses among entities already claiming the form; where
either lookup is not exactly one answer, the citation stays unlinked and the
generator's question stands.

**`figures.py`** — the figure track whole: `gt/fig/` geometry *and* caption text,
checked by `reconcile()` (`leaf check --all`); the
store's writes (`save_figs`, `delete_figs`, its own split lists and
`_rule_exempt.json` under `gt/fig/`, never shared with `gt/zones/`); the checks
(`validate_fig_page`); and the segmenter quartet (`remark_eval`, `assemble`,
`predict`, `score`, `install_model`). Also the generic sheet compositor `lines.py`
reuses, and `read_blocks` — **the one reader of the `OtherTag/@LABEL` + `TAGREFS`
zone encoding**, store-agnostic, with `zones()` and `zones.read_zones` as its two
bindings.

Two caller invariants are this module's alone, and both are silent when broken:

- **A block id's last field keys the caption on it**, so `save_figs` preserves ids
  where `save_zones` re-mints them by position — and refuses outright a save that
  would drop a block still holding ratified text. A new box
  is numbered past the highest the page ever had (`figures.highest`), a model's
  page counted: a picture's description, its issues and the entries that show it
  are kept by its number. Where no box has that number any more, the store's
  `_spent.json` does, tracked. A leaf read anew by a model is numbered afresh
  down the page. Re-minting produces a well-formed
  file with the same counts and the same *set* of suffixes, so `leaf check --all`
  still reconciles; only the pairing moves.
- **An empty figure ALTO is never written.** Absence of the file is how this store
  records "no figures on this page", and `zones.blot_one`, `lines.line_gaps` and
  `dispatch.survey` all read an existing file as the opposite. `save_figs` refuses
  and names `leaf answer --no-pictures`, which lists the leaf in `gt/fig/_none.lst`; the empty region sets a segmenter needs are synthesized
  in `assemble` and land only in `train/`.

**`zones_config.py`** — loads and checks `config/zones.json`: the zone types
with their keys and colours, the per-part text measure and anchor calibration, the
declarative order rules. `order_warnings` is pure and is transcribed into the
editor's JS, with `harness/tests/test_zones_order.py` holding the two together. Every rule
here is a *warning* — nothing in this config can refuse a save.

**`zones.py`** — the zone stores, and the lists that say what a leaf is: `own_splits` is the
editor's, `load_splits` those with the agents' under them. What writes, trains or gates asks
the first. The rest of it: the ALTO writer (eScriptorium dialect, no
`TextLine`, `mz_` ids, atomic with a `.prev` and a journal), the split lists, the
exemptions, `validate_page`/`validate_corpus`, the blot sweep, the segtrain
assembly and the predictor. **Errors are mechanical and set the exit code;
the ordering assumptions are warnings.**

**`zones_heads.py`** — `zones heads`: one running-head band where the machine's bands over a page's
head are wrong, the head known by the book's own words (`running_heads`).

**`zones_indents.py`** — `zones indents`: paragraphs held to where their lines start.

**`zones_rule.py`** — `zones propose`: a page's zones by rule off its text
layer's rows and the scan, for a text whose config carries a `text_rule` block.
`derive` is pure (rows and a mask in, bands out); `propose` refuses a ruled leaf,
an unmarked page and rows a recognizer wrote, and stamps `kind: rule` with every
threshold it read, and the page's `flags`. The rule itself is `docs/multitext.md`'s.

**`line_review.py`** — the line edits of a zone review (`add-line`, `split-line`,
`move-line`, `box-line`, `drop-line`, `omit`): each checked against the scan and made the row the same act by hand
leaves (`fixes`). Writes nothing.

**`zones_review.py`** — the zone review pass: `review/PP-NNN/zones.json`, an
agent's edits against a page's `mz/zones/` file (`#llm`). `baseline` reads the file
numbered, never re-derived; `apply` is pure, and every op names an original band
or line, so no edit's meaning depends on another's; `issues` is the gate `zones check` runs, through
`zones.zone_list_errors`, the same zone errors a save is
checked by, and `loose` lists the text its bands leave out. Nothing here writes a
zone file: the editor's `llm` view shows the edits applied, a human save is what
reaches `gt/zones/`, and `zones_accept` is what writes `llm/zones/`. `dispatch.ZONING` is
its track.

**`exempt => no zones`, and three predicates keep that honest.** Ruling a leaf a
`plate`/`blank`/`cover`/`map`/`apparatus` calls `clear_leaf`: `.prev` on both
stores, delete both, keep the mark, journal it — the kind in the split lists is
the whole record that a human looked, and an empty ALTO beside it was the older
spelling from before the kinds existed. `save_zones` routes there whenever the
effective split is a leaf kind, so the editor and the CLI perform one act, and
`validate_page` errors `exempt-holds-zones` on a page that drifted out of it.
`has_zones` is the **file** question and `keyed` is "has a human been through" —
a ruled leaf answers the second without the first, `settled_refs` is that union
for a sweep or a page list, and substituting either for the other has already
gone wrong in both directions. `.claude/rules/zones.md` has which to ask where.

`zone_dir`/`alto_for` take a `store`, defaulting to `gt/zones/`, and the **default is
the design**: every sidecar reader calls `zone_dir(root)` bare and so keeps resolving
to the human store without a line of change. That is not an accident to tidy up
later — a split, a rule exemption and an ink ruling are statements about a *page*, and
there is no such thing as the machine store's opinion of which pages are held out.
`_ink_cache.json` is gt-only for a sharper version of the same reason: it is keyed by
ref alone, so a machine verdict landing there would sit in the page list's column
indistinguishable from one about work a human has actually done.

**A sweep writes that cache once, through `record_ink_many`; only the editor uses
`record_ink`.** Both reduce through `_ink_verdict` and write through
`_write_ink_cache`, so there is one reduction and one writer rather than two that
can drift. The per-page form is a read-modify-write of the *whole* file — load
every entry, replace one, re-serialize all of them — which made a corpus sweep
quadratic in the size of the store, and which is the shape that cannot survive
being parallelized: N workers would each load the file, add their entry and write
the lot back, dropping every verdict but the last. The batched form reads once and
writes once, and a test pins the resulting file byte-identical to the per-page
loop's. The temp file carries the pid, because `replace()` is atomic and the write
into the temp is not — an editor saving while a sweep runs is an ordinary sequence.

**A block's id prefix says who drew it.** `mz_` marks a band a human drew against a
configured column, **despite the machine store's name**; `dp_` is the segmenter's,
decoded to a chain of configured-width bands, and `rule_` a text layer's. `--decode
raw` keeps kraken's own free polygons and ids, for measuring the model apart from the
decoder.

`score` and `remap_model` exist because the first trained model scored **0.2% label
agreement on its own training data** — below the ~14% that guessing among seven
classes gives, which is the signature of a wrong mapping rather than a weak model.
`--resize` had permuted the class names while the geometry was learned correctly.
`score` establishes which of the two it is by deriving a 1-1 map on the training
pages and testing it on the held-out ones (93.9%, so: relabelling); `remap_model`
renames the output channels, refusing unless the map is bijective, holds out, and
covers every declared class. **Run `train score zones` after every training run** — nothing
else can see this fault, because the ALTO is well-formed and the boxes are right.

`load_segmenter` exists mostly to work round three faults in kraken 7.0.3's own
loading, which `.claude/rules/zones.md` lists; re-verify after any kraken upgrade.

Three exemption sidecars, and they answer different questions. `_rule_exempt.json`
says a page arranges itself unusually and the order rules may stop saying so.
`_ink_exempt.json` says a particular *band* of ink is not type — a smudge, a gutter
blob, offset from the facing page — and carries the reason as a required field.
`_para_exempt.json` says a measured first-line indent is not a paragraph opening,
which is the other answer to `zones paragraphs`: the real findings are answered by
splitting the band in the editor, and without somewhere to put the rest the same
questions came back on every run. All three are scoped to a band and never to a
page — the checks are the only thing that can see a dropped zone or a lumped
paragraph, and a page-wide suppression would hide the next one. All three keep
reporting what they excuse, flagged and carrying the note.

**Reading order is no ruling here**: a checked page's order is stored in
`gt/ocr/` itself, its lines in the order they are read (`line_order.py`).

The editor's **store selector** (`/`, or the HUD pills) is orthogonal to the
itinerary: the itinerary chooses the pages, the selector chooses whose reading of
them is drawn — `gt`, `mz`, `llm` (`mz` with a zone reviewer's edits applied) or
`paras` (`gt` with the paragraph rule applied), the last two computed live and
stored nowhere (`zones_ui.STORES`). `page_state(store=...)` resolves it server-side,
including the snapping and the presence counts, so the client never re-derives the
store rule.

**`corrections.py`** — human line corrections, and the line half of the ink
question. Two checks run over these pages: `zones check --ink` asks whether ink is
inside any zone, `lines gaps` asks whether *in-zone* ink is inside any line. They
shared one exemption file, so a band ruled "scanner smudge" while zoning — a claim
about what the zoning need not cover — also stopped the line check from ever
reporting that strip again, and a folio dropped inside a `RunningTitleZone` is
what that hid. One file each now, **overlaid rather than merged**: each band is
settled by the layer whose question it is, and `line_gaps` reports which. The
store *mechanism* is shared and lives here — band-scoped, reason-required,
midpoint-matched — with `zones.py` calling it for its own directory; what differs
is only which question the file answers, which is what each file's `_about` says.

**`web/`** — the web layer: one process, one FastAPI app a book, one socket per editor.
The browser tools were hand-rolled `http.server` handlers with their
HTML in f-strings and their CSS and JS in Python string constants; they are one
app with templates (`harness/web/templates/`), static files (`harness/web/static/`) and declared
request bodies. Five things in it are load-bearing:

  * **`shelf.py` hands each request to the book its path names**, at the address the public
    site has it (`layout.site_base`), making that book's app when it is first asked for. Two
    books have pages of the same number, so a save goes by the address and by nothing else;
    `X-Book`, which a page's saves carry, refuses one that has reached the wrong book. The
    port says which editor and the path says which book: `/jesup/bogoras-chukchee/zones/` on
    8732. An editor asks `base_of` for its own address and `screen` for another editor's, and
    writes neither.
    `/` is the public site's front page, with every book on it (`site.landing_html`).
    `/edition/…` and `/zones/…`, the old addresses, redirect to the book the server was
    started on. `Shelf.done` is what Done means. `create_app` by itself is one book, at `/edition`, which is
    what most tests stand on.

  * **Endpoints are declared `def`, not `async def`.** Every handler body here
    blocks — lxml parses a page, PIL opens a raster, the zones segmenter runs a
    torch forward pass. Starlette runs a *sync* endpoint in the anyio worker
    threadpool, which is the thread-per-request behaviour the stdlib shell gave,
    so the bodies came across unchanged. One `async def` doing any of that stalls
    the event loop for every editor at once.
  * **`serve()` binds the ports of the editors in `EDITORS`**, and
    `uvicorn.Server.serve(sockets=[…])` takes them all — so 8731–8736 are six
    doors into one app rather than four servers. That is what lets them share a
    template tree, a store cache and a `Sessions`, and what lets a second
    invocation hand its work to the process already running. Derived from the
    registry rather than written as a literal, which is what let the four move
    over one at a time.
  * **Each door admits one editor.** `port_editor` reads the receiving socket out
    of `scope["server"]`, and a request for another editor's prefix is refused
    naming the port that owns it — every route used to answer on every port, so
    one editor's port served another's save route. The routers are still all
    mounted, because four apps would mean four `uvicorn.Server`s and lose
    everything the shared process buys; the isolation is per request instead.
    `/static` and the shell's `/`, `/session/{editor}` and `/stop` stay reachable
    everywhere — they belong to the process, and `handoff` posts to the *target*
    editor's port. With no port resolvable the middleware falls open, since a
    `TestClient` has none and the guard is about real sockets.
  * **`errors.fetched` marks a route the page `fetch`es** rather than navigates
    to. Its failures are reported as `{"error": …}` because an HTML traceback
    raises inside the `fetch` and throws away the very reason the page was
    trying to show. The mark is on the endpoint, so a re-pathed route cannot
    drift away from its own error shape.
  * **`files.send_file` is how a file is served**, and not `FileResponse`
    directly: that sets `ETag` and `Last-Modified` and does *not* check
    `If-None-Match` — the conditional logic lives only in `StaticFiles` — so a
    bare `FileResponse` re-sends the whole body behind headers saying it need
    not.

**Two rules for adding a template or an editor**, both learned the hard way:

  * **Never name a context key `items`, `keys`, `values`, `get`, `pop`, `copy`,
    `update` or `clear`.** Jinja resolves `row.items` to the dict *method* before
    it looks for the key, so the loop silently iterates a bound method instead of
    failing. It cost the entity card's `contains` row and the review palette's
    key grid; both were renamed (`entries`, `glyphs`) rather than written as
    `row['items']`, because the next person adding a row would hit it again.
  * **A test that asserts on behaviour reads the `.js` file, not the page.** The
    scripts are static assets now, so grepping the HTML for a handler finds
    nothing — and the tempting fix is to re-inline the script, which undoes the
    change. `test_zones_ui.py` reads `harness/web/static/js/` directly for
    this reason.

**`harness/web/site.py`** — `site build`: every text whose `project.json` declares
`publish` (`layout.publish`), built by `harness/web/build.py` at its own prefix, under
a landing page from `harness/web/templates/site/index.html` and the prose in
`site/landing.html`. That page sets a workspace's public texts first, in the order of their
series; then the others, a short row each, under "In progress"; then a line, *TBD*, of the
volumes with no text here (`_shelves`). `workspace.json` gives the `series` its
`title` and how many `volumes`, each text's header its volume and part, and `under`,
`{stem: stem}`, sets a text of no volume small beneath another.
Every text of a workspace that publishes one is there, one that is not published without a
link; `out` tells `landing_html` it is writing the public page.
It rebuilds a text only if something upstream is newer than the last clean build.
The rule and what it cannot see are in its docstring. It also writes `_headers` (for `harness/web/iiif.py`'s manifests) and the sitemaps
and `robots.txt`, from the pages on disk rather than the crawl, so a fresh text's
are whole.

**`harness/web/meta.py`** — what a reading-view page says about itself in its
`<head>`: description, canonical address, link preview, `citation_*` tags and
schema.org JSON-LD, rendered by `harness/web/templates/edition/_meta.html`. Every value is read from the
corpus teiHeader (`stores.work`) or the stores; a field the header lacks emits no
tag. A page number is cited only where a leaf recorded its folio, and an absolute
address only for a text that is published. **A view names its own preview picture
or has none**: the text's `image` on its index and pages, a chapter's own from
`edition/chapter_images.json` else the text's, an entity's map else its picture,
and nothing on a lexicon, annotation or index view.

**`harness/web/mapshots.py`** — an entity's map as a picture, for its link preview:
`harness/web/static/js/geomap.js`'s `compose` run under Node (`harness/web/mapshot.mjs`) for
every located entity at once, painted by headless Chromium with the real
stylesheets, a few screenshots of stacked maps. Cached on its inputs as
`stores.mapshots`; without Node or Chromium an entity has no map preview.

**`harness/web/cache.py`** — store reads memoised on a **digest of the file's contents**,
not on its mtime. Measured on this filesystem: 190 of 200 immediate rewrites
produce an identical `st_mtime_ns`, because inode timestamps come from a coarse
~1 ms clock and the nanosecond field reports that granularity rather than
removing it. A timestamp key would not have narrowed the staleness window, only
made it hard to reproduce — and these are tools whose stores are edited
underneath the running server. What makes hashing affordable is measured too:
parsing a TEI page costs ~22× reading and hashing it. `harness/web/stores.py` applies it,
and lives in the web layer because a cache is a property of a *server*: the CLI
reads a store once and exits.

**`zones_ui.py`** — the segmentation editor's state and writes; its routes are
`harness/web/zones.py` and its markup the templates beside it. `GET /page/<ref>.png` is a
route because a full page as a data URI is ~10 MB of markup.
The client sends a column index and never an x — the geometry is re-measured
server-side on save, so a zone of the wrong measure has no field to travel in.

**`authorities.py`** — search over the book's own bibliography. Returns every hit
ranked and resolves nothing: sigla outnumber the names they share, so one answer
would be manufactured, and no hit at all is legitimate because the list is
explicitly open. The counts are `docs/apparatus.md`'s, which owns this store.

**`strokes.py`** — the dashes, and the stress marks over letters, that a page's scan shows
and its text lacks, by shape (`lines strokes`). Its sizes are shares of a small letter's
height, so type of another size needs no numbers of its own.

**`reread.py`** — a text's own lines read again by the recognizer trained on it, and each
word the two differ by (`lines reread`). It cuts the lines as `recognize.assemble` did for
training, and writes nothing.

**`marks.py`** — is a reading's character distribution plausible, before a human
opens it. Four arms of unequal strength: `rare` (a form whose character the corpus
almost never sets), `conflict` (one word spelled two ways against the store),
`ratio`, which points and never decides, and `traps` (a native form keyed with a
character outside the inventory, which the other three cannot see). Two properties bind callers. The prior is
**leave-one-out unconditionally** — a checked page's text *is* the descendant of its own proposal, so including it is the two-witnesses-that-are-one
collapse — and it is drawn from **density-selected** pages, which every report states
in `prior_note`. `is_medial` generalises `detectors.medial_cap_positions` to the small caps
rather than copying its lookbehind class; the two agree on every live position and a
test holds them together. **Both read the hyphen rule off that one definition** —
inside a Tier-1 token a hyphen is word-internal, so a compound's element-initial
capital is medial, while in English (`Baffin-Land`) it is not. They once agreed on
the opposite and were wrong together, which `Hɪtoˊ-Lap` cost two pages.

**`russian.py`** — a `ru` alias row's spellings in every case and capitalization,
from a closed table of the pre-reform endings: the de-inflector `entities.match`
reads through `entities.form_variants` (`docs/edition.md`, "A Russian row reaches
every case of its word").

**`judgements.py`** — what a reader judges about a line, as fields beside it (`misprint`,
`as_printed`, `language` …): their spelling, each held against the line, and which of them
are rulings (`rulings`).

**`columns.py`** — a page that sets a text beside its translation, a line printed between them
(`two_columns` in the manifest). `stretches` reads that line off the scan, `places` says which column
and which pair of paragraphs each line of the page is in, `order` reads the page pair by pair, `cut`
parts a line that ran across, and `structure` is the page's table as a patch. It reads `scans/`, so
in a clone without them the page has no columns.

**`glossed.py`** — a book that prints a translation in small type under each word of a text
(`interlinear` in its manifest): `under` is the gloss a word stands over, by place on the scan,
which the word agents are handed with each line, and `printed` every gloss whole, for the check
that a gloss is the book's own words. Evidence for a ruling, never one. `native_rows` tells
`text` which rows a broken word goes on over, and `structure` sets a whole block as a structure
patch, each gloss pointing at its word (`ruling patch --by`).

**`strips.py`** — one word cut out of its line. `write_pairs` sets a new word over the known
one it is close to, and shows back an ordinary word the reader changed from the draft
and a line's end given a mark the draft lacks (`reading check`); `write_blind` and `record` are the second reading of a
word a reader kept (`reading blind`), which is kept at its place on the line, `second`, and
goes stale when the line's text moves the word. Where a word stands is found by the
gaps in the print (`words_at`), and guessed from its share of the letters where they do not
tell.

**`lookup.py`** — a ratified native form found by a typeable key, and the handle a
reader writes instead of retyping its glyphs. **Two strings, and conflating them is
the trap.** `marks.fold` is the *bucket*: it collapses every contrast axis, which is
what makes `Čeˊwɪn` and `Čeˊwin` one word and lets the conflict be seen at all.
`marks.handle_key` is the *key*: it marks every character the text's table does not
pass through, one-to-one, so the key cannot be read back as a spelling and cannot
teach a reader an `i` that is not there.
Marking distinguishes, so the two spellings have different keys — which is why the
ambiguity refusal lives on the bucket, and a precise key pointing into a contested
one is refused all the same. Three invariants for callers: expansion happens **on
write**, so the proposal and the decision compare like with like and `reading
corrections` never sees a correction the tooling manufactured; `as_typed` is the
provenance record and the review badge is **derived** from it, never asserted by the
reader whose claim it describes; and **nothing half-expands** — one refused handle
aborts the whole write.

**`paths.py`** — the `review/<ref>/` layout authority, and `DERIVED`. Also
`page_dirs`, because `review/` has children that are not pages: the dispatch queue
and its claim markers live beside the directories they deal out, so **no caller may
glob `review/*` and assume a ref**. Five did, and three survived only by filtering
on `proposal.json` existing.

**`while_held.py`** — what a process keeps only while some run asks for it, counted over its
threads: the rulings a run is pinned to (`rulings_db.pinned`) and the text it reads
(`text.held`). Imports nothing from this package.

**`look.py`** — what one request that only reads has found the stores to hold, asked for
once: a page asked whether the encyclopedia had changed hundreds of times. A request's own,
where `while_held` is the process's, and dropped at any save. A store read many times a page
goes through `look.once`. Imports nothing from this package.

**`mets.py`** — a METS manifest over any ALTO store, for eScriptorium import, and
`ALTO_STORES`, the pool `corpus mets` accepts. **Imports nothing from this
package**, like `ns.py` and `atomic.py`: a manifest is a function of a filename
list and nothing else. It sat in `figures.py` while `gt/fig/` was its only
caller, which made a store-agnostic builder look like part of the figure track.
Never written into the store it describes — `write_mets` requires the output
directory — because both stores that ever held a committed manifest went stale
under it, `gt/ocr/METS.xml` reaching 20 files against a store of 663.

**`djvu.py`** — a DjVu's layers as a PDF, which `scans extract` then cuts like any other:
`leaves` reads each page's size off `djvudump`, `kind` says which of its layers holds anything
and refuses a page where both do, `convert` writes the PDF. The driver is `harness scans
import-djvu`.

**`scans.py`** — the raster substrate: `extract` **cuts** each page's bitonal master
and its photographs out of the PDFs' own MRC layers, never renders, and refuses,
by name, a page whose layers do not fit the measured geometry; `info`, `census`,
`audit` and `space` answer what was cut and in which coordinate space. **`swap` is
the one writer to `scans/`**: `extract --rasters DIR` cuts a sibling with its own
manifest, and `swap` installs it with everything that has to move with it.
`docs/rasters.md` has the geometry.

**`migrate.py`** — moving every stored coordinate from the legacy `pdftoppm`
render's space into the extracted master's. A **translation**, taken as one rounded
integer per page from `data/pdf_images.json`, and that is what makes it checkable:
extents do not move, so a width that changed means the operation was not the one
this module claims. Where a text's `dpi` has gone up, everything is first multiplied by one
whole `factor`, extents too, and the digests are held to that. ALTOs, and the line fixes, say
their page's size and so their space; the band ledgers and the boxes under `review/` do not,
and the receipt says it for them. Two gates, because the obvious one is vacuous here —
`content_digest` hashes `String/@CONTENT`, which `gt/zones/`, `gt/fig/` and
`mz/zones/` have none of, so a **structural** digest carries them: the block-id set,
the label multiset, and every box's extent. Ids are never re-minted (395 captions
key on a `gt/fig/` id, and a `gt/lines/` correction id encodes the y it was made
at). `data/_migrated.json` is the receipt, and it exists because **part 2 does not
move** — 2550×3525 before and after, so no size check can tell "correctly untouched"
from "not yet reached". The driver is `harness scans swap`, on
`migrate_fig_bboxes.py`'s rule that a migration argued for only inside a script
nobody imports is a migration nobody can check — and the move to a verb is also
the generalisation: this translates between **any two manifests**, the legacy
render→master pair being the default arguments rather than a separate path.

**`dispatch.py`** — a dispatched pass's fan-out: `queue` validates a batch and
writes its queue file, `claim` takes the next ref off it with `O_CREAT|O_EXCL`,
`reconcile` says what came back. Two templates, both living in a track's
`dispatch.md` rather than here, and the module only substitutes and refuses.

**One `Track` value for every pass.** A reading track deals pages to one reader out of
its own text's `review/`: `reading_tracks` finds each by the `<!-- reader: NAME -->` line
of its `dispatch.md`, and `reading_track` follows the manifest's `reader`. `LEAVES`
deals leaves to `leaf-reader` and `ZONING` pages to `zones-reviewer`, each off its own
queue, whatever the text: the conventions
that differ come in the prompt (`zoning_conventions`). What varies is the paths, the
per-page block and the deliverable `reconcile` looks for — so it is a frozen
dataclass rather than a second module, because the locking is the part it would be
worst to have two of: a bug there deals one page twice and nothing says so until
the batch comes back wrong. Every public function takes `track=READING`.

What the tracks do *not* share is the refusal set. Reading refuses a page with
ground truth (a reader sent at one stops being an independent witness), a ruled
leaf, and a page with no zones or no predicted lines; zoning refuses a ruled leaf,
a page a human has keyed, and one already holding a verdict against its current
file.

**The prompt every reader gets names no page**, and that is the invariant the
module exists to hold: identity of a subagent's first turn is what makes its
context cacheable, so a ref written into a prompt costs every sibling the whole
shared prefix. Anything that varies between readers must arrive from a tool call —
which is what `claim` is. `sync_transcludes` is the other half: it refills the
agent definition's marked blocks from `keying_spec.md` and the checklist, so the
contract sits in the system prompt without the spec becoming two files. It is a
verb writing a tracked file with no `--commit`, deliberately, and the exception is
stated in `VERBS.md`: the write is a byte-copy under a test
(`test_transclusion.py`), not a judgement.

**`usage.py`** — cache telemetry over a dispatched batch, read from the agents'
transcripts (`agents usage`). The diagnostic is the **opening** total: siblings
sent identical prompts must open at the same number, so a disagreement says some
byte ahead of the shared block varied. Measurement; never gates.

**`settle.py`** — `reading settle`: a cheap reader's page beside its draft, what differs asked of a third
reader, and two of three laid in.

**`agent_batch.py`** — `agents batch`: a queue of pages sent to DeepSeek, each page brought home as its
session ends, the record of what each cost and the estimate made from it. **`deepseek.py`** — one session of it:
`config/deepseek.json`, an agent file made into a DeepSeek Harness profile, and the program spoken to.

**`dsh.py`** — the same requests read off DeepSeek Harness's logs, for an agent run there.
`usage` makes every table from what either reader returns, so a third program is a third
reader and nothing else.

**`rulings.py`** — reading the rulings: one function a table over `stored`, which reads
the database (`rulings_db.py`, whose `TABLES` has each one's columns and what it says).
Where there is none it raises: a page without its rulings is not a page. The whole database is one query and is
kept until it changes, so ask as often as you like; inside `rulings_db.pinned` it is kept
regardless. Key a cache of anything derived from a table on `rulings_db.digest`. A row is checked by itself (`check_row`) and beside
the others (`clash`), by the same two whether it is read or written. A model's row enters at
`proposed` and renders `#llm`; the editor's yes is `ruling answer`. Each is answered once
and read on every run, so regeneration carries it. A ruling whose
anchor no longer resolves applies to nothing and the question returns; a malformed
table raises rather than drop a row. `dead` (`ruling check`) lists those rows, by
building every page with a `Consulted` collector, so the generator itself says
which rulings it reached. A dead override is an error, because it does not ask
again: it falls through to the form table's answer. `rulings/misprint` corrects the
source's own misprints, keyed by line `@ID` and printed string: the page
keeps the print in `<sic>` beside the `<corr>` (`generate._errata_spans`), and a
dead row is an error for the override's reason. `rulings/line_swap` says two consecutive lines are printed the wrong way round: the page keeps the print's order, each line in a `<seg>`, with a `<listTranspose>` giving the reading order (`generate._transpose_spans`), and the reading view sets them so (`tei_html.el_seg`). `rulings/entity_link` says what one
occurrence of an entity's form means where no rule may (an `auto: no` alias,
several claimants, a form inside a longer native name): an entry, linked at the
row's rank, or `none`, left bare. Keyed as an override is, by line `@ID`
and form; `validate` re-derives a link at `#llm` or `#gt` from its row.

**The rulings step** is `questions.py`, what the text leaves open (`ruling open`), with
`unlisted.py`, the names no entry covers, and `entity_batch.py`, what an entry agent is handed of
them and files;
`rounds.py`, those questions cut into batches, claimed, and read over row by row;
`evidence.py`, the places in the book a row rests on; `answers.py`, the editor's answer in any
table; `rulings_twice.py`, the share ruled again; and `cards.py`, a question as the rulings
screen puts it (`ruling edit`), whose routes are `harness/web/ruling.py` and whose keys
`harness/web/static/js/ruling.js`. What the entries themselves lack is `lacks.py`'s (`entity
open`). A new kind of question is a row of `questions.KINDS` and a
function in `cards._ABOUT`.

**`patch.py`** — structure patches (`tei/patches/`, loaded by `rulings.patches`):
a `MainZone-Other` band's table, list, verse or dialogue, one TEI file per band,
anchored like a block ruling. `splice` lays the generator's own marked-up band
into the patch's elements and keeps none of the patch's characters, refusing
(`Refused`) a patch whose text, whitespace aside, is not the band's in order (a line
corrected since inside one cell is followed, `_followed`), or
that would cut something the generator marked in two. `report` is `ruling patch`:
drafts in `review/PP-NNN/patches/`, checked as the store checks them, installed
with `--commit`.

**`progress.py`** — how far each book has got, for the front page and `site progress`. It counts
nothing a second way: stages are `pipeline.survey`'s, open questions `questions.ask`'s. The live
server shows the last count, kept in `mz/progress.json`, and has another made in a process of
its own, because a count holds the book still (`text.held`) while saves come in.

**`pipeline.py`** — the lifecycle census: where each page has got to across every
store at once, on one ladder (`scanned` → `zoned-mz` → `zoned-gt` → `ocr-mz` →
`proposed` → `decided` → `ocr-gt` → `generated`). `STAGES` is the whole content —
`stage` is the furthest rung reached and `skipped` everything below it that is
absent, both derived from that one tuple so they cannot disagree. **`skipped` is
why the module exists**: `stage` is a summary, and a summary that can hide the
anomaly it summarises is the shape this project is organised against. A rung a
route legitimately omits is not a skip, and getting that wrong costs the column
its value — `zoned-mz` first counted against every exempt page, 83 plates
drowning the one page that really had no prediction behind it. A ruled leaf
stops off the ladder at `zoned-exempt`, finished rather than pending. The ladder
reads **path presence**, which is what it cannot see past — whether a page's zoning is
any *good* is `zones check`'s question and costs a raster. Its top rung is
`generated`, a page in `tei/` that is current (`readings.built`); a page with ground
truth and none is a to-do, and `next` names the step the page waits on. The column
that reads contents is `english`, a translated text's second track after
`generated`: a unit is a digest of its text, which no path can say.

**`proposal_check.py`** — a proposal's `resolved` field against its `text`, plus the
field-editing verbs; `check` also runs `marks`' two deterministic arms when given a
ref. **Every issue is one record shape** — `ISSUE_FIELDS`, built only through
`issue()`, and `marks.page_issues` imports that constructor rather than writing
literals. Several detectors feed one list, and a ragged list of records is not a table:
they used to name their own fields (`context`, `in_text`, `in_text_not_resolved`,
`explained`), which silently degraded the whole report to TOON's nested form. No
field holds a list; codepoint sets and the footnote arm's note are rendered into
`detail` as text. **`codepoints.py`** — one job.

**`verbs.py`** — `harness verbs show`: one entry of `VERBS.md`, or a group's with
the Conventions block, sliced on the `### group action` headings the file already
carries, so a caller need not read the whole reference and there is no second copy
to drift.

**`emit.py`** — the serializers, TOON and JSON, and nothing else. It does not know
what a terminal is and must not learn: **`render.py`** owns that half, and the split
is what keeps the model's view and the human's view from being one negotiation.

**`render.py`** — the human view. `mode(a)` returns one of `json`/`toon`/`table`
and is the only place the choice is made; the default is `sys.stdout.isatty()`, so
a model piping the output keeps getting TOON byte-for-byte while a human gets
columns and neither has to say so. Four properties bind callers:

- **Nothing truncates.** rich ellipsizes a cell that will not fit; prototyped over
  `views check --all` (169 columns natural) at 80 it also wrapped one field across
  five rows. A `…` inside a page ref or a Tier-1 form is a value that reads as a
  value and is not. The console is therefore built at the table's *own* measured
  width and never narrower, so rich is never in the position of having to shrink a
  column. Output wider than the screen is the pager's problem, not the renderer's.
- **Colour says what type a cell is, never what it means.** The palette is rich's
  own `repr.*` theme rather than one invented here: null dim-magenta, the two
  booleans green and red, headers bold. The renderer knows a cell's type and
  nothing else — it cannot tell `keyed: false` (an unread page) from `ok: false`
  (a gate failed) — so any scheme claiming to say which is a verdict the display
  layer is not entitled to make. **Numbers are deliberately unpainted**, and that
  is the half worth knowing: the grid already right-justifies an all-numeric
  column, so painting it encodes one fact twice, and since numbers are most of the
  cells in most of these tables the first cut turned `views check --all` into a
  wall of cyan zeros with the two informative marks lost inside it. Colour earns
  its place by being rare. The one exception is `render.report`, which paints
  `tei validate`'s `RESULT: PASS`/`FAIL` — that report states its own verdict, so
  colouring it asserts nothing the text does not. It is also the only painted path
  reachable outside table mode, hence gated on the mode rather than on `colour()`,
  and it renders through `Style.render` rather than a `Console` because a console
  has a width and a width crops: the first cut cut `METRICS:` off at the eightieth
  column.
- **A payload that TOON would degrade falls back to TOON.** Uniform records, a flat
  record, and a list of scalars are drawn; a ragged key set, a nested value or a
  list in a cell is not. Drawing one would mean leaving a hole and saying nothing
  about it.
- **Scalars are spelled as TOON spells them** — `null`, `true`, `false`. Two
  renderings disagreeing about the word for a value would put `None` in front of a
  human and `null` in front of the model for the same ledger cell.
- **`--json` is one document per invocation.** Sections buffer through `collect`
  and `main` emits them with `flush`: bare when a verb printed one, an object
  keyed by section when it printed several, the first key defaulting to the
  action's own name so a verb names only its *extra* tables. It used to emit N
  documents on one stream — 15 of 58 measured invocations were not
  `json.load`-able, on the one flag whose purpose is being parseable. A **name
  collision refuses**, because two sections sharing a key would drop a whole
  table into the other's slot and leave a consumer a plausible document missing
  half its content. Known limit, stated rather than half-fixed: the key set
  follows which sections had content, so consumers should use `.get()`; making
  the shape a pure function of the verb would mean each declaring a schema.
- **Progress goes to stderr, and `render.progress(label)` is the only place that
  knows what a bar is.** It yields a `tick(item, done, total)` for
  `parallel.pmap`/`ptrack`, or **None** when stderr is not a terminal — in which
  case `pmap` skips the call entirely, so a redirected run is exactly what it was
  before the bar existed. That is what keeps the four benched sweeps diffable
  against `--jobs 1`, and it is measured: 11.8 / 11.0 / 0.7 s against the 11.2 /
  10.9 / 0.7 s baselines. The bar starts on **elapsed time** (`PROGRESS_AFTER`),
  never item count — a count cannot tell a 4-page raster sweep from a 40-page
  `lines list`, one being seconds and the other milliseconds — and it is
  `transient`, so what stays on screen is the payload.
- **The pager is opt-in — `--pager`, `$PAGER`, default `less -SRFX`, table mode
  only.** It was on by default on git's reasoning, `-F` printing and exiting when
  the content already fits; the default is off because that reasoning charges the
  *ordinary* case. A table that fits went through a subprocess and a pipe to
  arrive looking the same, and one that did not took the terminal from someone who
  had not asked for it. `pager(a)` replaces `sys.stdout` rather than pushing
  sections through, so every print reaches it, including `tei validate`'s prose,
  which never went through `out()`; `less` renders progressively, so a long
  multi-ref run still shows its first report immediately. An absent pager falls
  back to printing rather than failing. **`zones edit` refuses it
  at registration** (`pageable=False`), because it prints a URL and blocks on a
  server.
  Consequence that bites: **`mode(a)` is resolved and cached before the
  redirect.** Asked afterwards, `isatty()` is False and every table silently
  comes back as TOON — the terminal's output format decided by the fact that we
  are showing it to the terminal.
- **A section's `name` is a JSON key, not a heading.** TOON prints a `# name`
  line only where one was already printed (`out_per_ref`'s split-out list
  fields), because TOON is what every skill and every model reads and naming a
  section must not change it. Table mode labels every named section, having no
  legacy and needing the label: several aligned tables in a row are otherwise
  indistinguishable from one table that changed shape.
- **rich is imported lazily and only in table mode**, because it costs 38 ms
  against `harness.cli`'s 55 ms on a CLI whose whole `--help` is 110 ms. It has to
  be rich rather than a hand-rolled aligner for this corpus's own reason:
  `len("g̣")` is 2 where its display width is 1, the store being NFD corpus-wide,
  so a character-counting aligner would misalign every column of Tier-1 forms.

## Invariants that bind callers

- **Nothing tracked holds an absolute path, or a person's own folder spelled `~/…`**: the
  repository is public. Spell a path from the repository or the text, and a file outside
  both by its name. Code that writes a tracked file puts a path it was handed through
  `layout.recorded`, and takes them out of an error it logs (`test_no_machine_paths.py`).
- **Dedupe by real path when walking stores.** Wherever two globs can reach one
  file — the farms are links into the stores — a naive walk sees it twice, and a
  writer meets it again under the second name, finds it already done, and skips
  silently — the report then undercounts exactly what it touched.
  `normalize.scoped_files` does this.
- **A page's non-empty texts are not its lines**: a list that drops empty lines
  and `@ID` has positions that are *not* ALTO indices. Join through
  `lines.page_lines`. `detector_flags` carries `index`, the ALTO identity, so a
  flag joins `ocr_lines` and resolves with `reading zoom REF LINE` (`detectors.detect_all`).
- **A line polygon can exclude printed text.** `1-074` prints `5.` and `9.` outside
  their boxes; `1-073` puts its `5.` and its folio outside *every* box on the page.
  The omission is horizontal, so vertical padding never reaches it — `PAD_X` is
  sized for it, wide enough that a box strangling a folio still renders the whole
  number. It was a `--margins` flag widening to the `PrintSpace`, which failed
  twice over: it made the ordinary case conditional on asking, and since the
  widened crop spans the sheet it silently redefined what a `@P` span was a
  percentage of, so the aim that would have hit the folio became unguessable.
- **Reading `String/@CONTENT` out of `gt/fig/` returns `""` for every zone.** Not an
  error — nothing, which is worse. Caption text comes from `figures.readings()`.
- **The three lookalike tables differ by scope and must not be merged.** See
  `harness/tests/test_lookalike_scope.py`, which exists because a consolidation was very
  nearly carried out on the strength of an audit that called the difference drift.
- **Keep one fixed key set across a list of records.** The TOON encoder collapses a
  uniform list to a header plus rows; one ragged record de-tabularizes the whole
  table into the verbose nested form. It does not error, so nothing tells you: a
  detector-per-shape list read fine one page at a time and printed 265 findings as
  51 KB of nested blocks over the corpus. If several producers feed one list, give
  them one constructor (`proposal_check.issue`) rather than one convention.
- **A sweep measures in the pool and folds outside it.** Counters, caches and
  label censuses stay single-threaded and in ref order, so `--jobs` changes wall
  clock and nothing else. A read-modify-write of a shared file inside the loop is
  the shape that breaks silently under a pool — every writer but the last is lost —
  and it is usually also quadratic before anyone parallelizes it; batch it
  (`zones.record_ink_many`).
- **A sweep reports completions; it does not draw them.** `pmap`'s `tick` is
  called from the *calling* thread via `as_completed`, never from a worker: a
  counter inside the mapped function would put display work on N workers while the
  caller sat blocked, with a shared object touched concurrently to do it. That
  swap moved two previously-free properties into `parallel.py`'s hands, and both
  are pinned by `test_parallel.py` — results land by **submission index** (the
  yield order is completion order), and an exception is re-raised in **item**
  order, because `pool.map` surfaced the earliest failing *item* and a sweep over
  832 pages must not start naming a different page than it used to.
- **Profile before reaching for cores, and check the profile against a stopwatch.**
  The two sweeps that looked like pool candidates each had a larger single-threaded
  win in the hot path, and in one case that same work was what capped the pool.
  cProfile's per-call overhead overstates call-heavy code — it reported one of them
  at 19% where the wall clock said 3%.
- **Resolve a zone's type by `OtherTag/@LABEL`, never by tag ID.** eScriptorium
  assigns those per export (`BT55`/`BT56` in one, `BT68`/`BT69` in the next), so
  hardcoding them fails silently rather than loudly: it once left a migration that
  "quietly became a no-op that reported success"
  (`git log -- tools/strip_graphiczone_lines.py`). `figures._labels` /
  `_block_label` are the only implementation; `read_blocks` is their main caller
  and `lines.py` imports them directly.
- **There is no empty zone file.** A plate has no text column, and its leaf kind in
  the split lists is the record that somebody looked; a text page saved with no zones
  is refused. Ask `zones.settled_refs` who has been through a page, never
  `has_zones` alone.
- **Overlap tests need both axes.** Two-column pages put zones side by side at the
  same height on purpose. A y-only test reports every row of `3-005` as a
  collision, which is the mirror of the bug that made `lines` read 14 body lines of
  `1-151` as caption.
- **The text measure is constant; its position on the raster is not.** The column
  is ~1780 px wide everywhere, but its left edge drifts up to 236 px inside a
  single part — scan registration, not typography. Anything drawing or checking a
  column must anchor per page (`zones.measure_columns`), never from a per-part
  constant, and never from scan-index parity: parity explains only part of the
  drift, which is why verso/recto is not a concept in this code.

## Tests

`uv run pytest -n auto --dist loadfile` for the whole suite, and `uv run pytest
harness/tests/test_<x>.py` for the files a change touches. `loadfile` keeps a
module on one worker, so a module-scoped fixture is built once — and so a slow
module holds the run open: a walk of the live corpus gets a file of its own
(`test_figref_census.py`). The whole suite also runs `ruff check` (`test_lint.py`); one file does
not. The ten slowest tests print under every run
(`addopts` in `pyproject.toml`). A whole-corpus answer, such as `lookup.index`
over the real text or `figrefs --all`, belongs in a session- or module-scoped
fixture, never recomputed per test; `conftest._memoised_corpus_index` is the
pattern. And **`bun test
harness/tests/js`** for the browser logic that has tests: the map composed from a selection
(`harness/web/static/js/geomap.js`) and the zone list (`zones-list.js`). Separate runners on
purpose: pytest says whether the atlas data is right, bun whether a map is
composed from it correctly, and neither suite pays for the other's runtime.
A figure in prose is gated by `test_store_census.py` only where the set it counts is
closed, like the rasters; for a set that grows, delete the figure.
Fixtures live in `tmp_path`, not the live corpus — a test asserting
over `gt/ocr/` or `data/` fails the day the corpus legitimately changes, which trains
everyone to ignore it. The exceptions are explicit and are facts about the printed
book or about committed configuration rather than about any code: the
citation-resolution tests, the `DERIVED`-versus-`.gitignore` check, and the
`config/zones.json` checks — that file is data two modules trust, and nothing
else would notice a stray comma in it.

`test_cli_surface.py` is the other exception and is the newest: it builds the real
parser and holds it against `VERBS.md` in both directions. Until it existed **nothing
tested the CLI at all** — every other test imports module functions directly, so a
verb could be renamed or a documented mode could vanish with a green suite
throughout. That is not a hypothetical: it is how the surface this file describes
drifted into needing a reorganization.

**Two kinds of test here hold a property nothing in the output can show.**
`test_parallel.py` pins that `jobs=1` runs in the *calling thread* rather than a
pool of one — a serial arm that still went through an executor would compare the
executor with itself, which is this project's oldest failure shape. And
`test_folio_fold.py`'s spy asserts which TEI files `entry_state` opens: its
narrowing was byte-identical in every output, so only a test of what gets read can
keep it from growing back. Where a change is invisible by construction, test the
work rather than the answer.

## No ad-hoc Python

If a one-off script is the answer, an action is missing or an existing one is being
under-used. `harness reading codepoints` instead of `python3 -c "...ord(ch)..."`;
`harness reading zoom` instead of a crop script; `harness reading set` instead of a
heredoc patching one JSON field — a hand-typed `Edit` can silently fail to match the
file's own NFD form. This has been stated and not followed more than once here, and
part of why is that the surface was hard to search: 21 verbs, most carrying several
unnamed modes. `harness/VERBS.md` is the answer to "is there already a verb for
this", and it is one file to scan.


## Lint and types

`ruff` gates; `ty` does not. Both are dev dependencies, and **the reasoning lives
beside the settings in `pyproject.toml`** — including every measured count, which
is why they are not repeated here. This section used to restate that argument in
full, and the two copies drifted identically: both said 161 ruff findings, 152
RUF001 hits and 71 `ty` diagnostics long after the real figures were 160, ~1,500
and 284. A fact stated twice is a defect, and this was the worked example.

Two things worth having at this end, because they are about the code rather than
the configuration. `ruff` earned its place on the first run: `B905` found
the page writer's post-write verification comparing source against written page with a
bare `zip`, so a write that **dropped a line** would have been checked over the
common prefix and reported clean — the repo's cardinal failure inside the
function meant to catch it. And what `ty` found that is not a type error at all:
**`numpy` and `pillow` were imported directly at twenty-odd sites and declared as
dependencies nowhere**, reaching the harness only through kraken, so a kraken
release dropping either would have broken this package with an ImportError naming
neither it nor the reason.

`ty` stays a hand tool. What remains is dominated by untyped `dict` records, whose
fix is TypedDicts through the record-passing layer — a design change, not a lint
fix — and the count has grown while that stayed deferred. Revisit at `ty` 1.0.
