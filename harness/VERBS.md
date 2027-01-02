# `harness` — every verb, every action

The complete surface. `harness/tests/test_cli_surface.py` holds this file and
the click command tree together: an action or a flag in one and not the other fails
the suite, in both directions. That gate exists because for most of this
project's life nothing pinned the CLI at all — no test touched it — so the
surface drifted silently into 21 top-level verbs whose flags formed subcommands
nobody had named.

Read `--help` for the reasoning behind a flag; read this for what an action
touches and what its exit code means.

## Conventions

**Two tiers.** A *group* names what the command touches; an *action* names what
it does to it. Every action that names a page takes a `PP-NNN` ref — part, and
scan index within that part — and rejects a bare integer, because the printed
folio is not derivable from the scan index.

**Refs are plural.** `REF [REF ...]` everywhere, so a batch is one invocation
rather than a shell loop. The actions that take one ref do so because the rest of
the command names something on that page: `reading context` (the payload is one page's
whole contract), `reading set` and `shift`,  `lines split`, `move`, `box`, `add` and `omit`, `leaf look`, `ruling note`.
A flag that names something only one page has — `--out`, `zones check --lines`,
`reading set --path` — refuses a second ref rather than picking one.

**One ref emits what it always did; several pool.** The records gain `ref` as
their first field and land in one table, which is the shape `emit.py` argues
for. An action emitting two tables emits two pooled tables; a list-valued field
becomes its own ref-keyed table, since a nested list degrades the whole outer
table to the verbose form. `tei validate` is the exception and prints one
rendered report per ref, `# REF` separated, because prose does not pool. The
aggregating actions — `reading corrections`, `reading check --pool`, `train diff zones`, `zones
paragraphs`, `corpus normalize` — take refs as a *scope* and return one report
however many were named. **Exit is the worst across refs**, and every ref is
parsed before any work is done, so a typo in the fifth cannot leave four pages
written.

**A corpus run is `--all`, never an omission.** Where an action has a
corpus-wide form, the flag says so and its help names *what it enumerates* —
"every page" is four different sets here. Naming nothing is a usage error.
`--all`, refs and `--itinerary` are three ways of naming a work-list and exactly
one may be used. Some plural actions deliberately have no `--all`;
`test_cli_surface.py`'s `NO_ALL_OK` lists them, each with why. **`--all` does not clobber prior work without `--force`** — `lines
predict` and `zones predict` skip what a store already holds, `lines blot` a page
whose blot is newer than its ALTO. `views build w-figs-blotted` repaints unconditionally: skip
policy there waits on the dependency graph, which is a sprint of its own.

**A listed form has its key beside it.** The listings a ruling is written from print `key`,
the ASCII spelling of `config/handle.json`, `""` where a form has none. Where a listing shows a
line to be quoted from, the forms in it stand as `{key}`. Another book's is `{chukchi:key}`.

**What is written after the ground truth names a form by that key** (`harness/names.py`).
An argument that is a form takes the key, braces or none; one that is prose, a title or a
note takes `{key}` in it, and `{=…}` for a name in such letters that no book prints, which
is let through and listed. A form typed outright, a key that names nothing and a stray
brace are refused, and the message says what to write.
**A file edited by hand holds the key itself**: an entity's, an
annotation's. The commands that write one write keys, and loading it makes each the form. An
unqualified key there is a word of the text that holds the file, or, in a store the texts
share, of the one `workspace.json` names as `text`, whichever text is being built. A key
that names no word, or several, stops the load, naming the file and line. The store's
`check` also refuses a form typed outright; a word a book prints that has no key (`séance`)
stands as it is, and a `{=…}` that differs from a book's word only in its marks is listed. Reading a page is not under this
rule: a reader may type what it sees.

**Report by default; `--commit` writes.** It is the only write-enable, and it
gates every tracked store: `gt/` with its split and exemption sidecars, `llm/`,
`edition/`, `rulings/`, `tei/patches/`, `data/`, `models/`, the readers' transcluded
blocks — and `zones propose`, whose `mz/zones/` is a rule's. Derived output writes on
invocation — the pages in `tei/`, crops, sheets, zoom, blots, `mz/` predictions,
the assemble scratch — because there the write *is* the action and the
same command rebuilds it. `proposal.json` is a working file of a live pass, kept with
a `.prev` and a journal, and its editors write directly. The browser editors (`zones edit`, `reading edit`, `leaf edit`, `ruling edit`, `issue edit`, `translation edit`, `edition serve`) save without `--commit` too: the save
is the human act the flag exists to demand, and a flag typed before the page was ever seen
would attest nothing.

**Every derived raster says what made it, in the file.** The blots, the line and
figure crops, the numbered page and every contact sheet carry their producer in a
PNG `tEXt` chunk — the same settings string an ALTO's `processingStepSettings`
carries, written by `provenance.png_meta` and read back by `provenance.read_producers`,
so `corpus provenance` counts a raster store exactly as it counts `tei/`. The
record names the master it was cut from **and its digest**, and the store it was
painted from: `lines blot` paints from the fixes *or `mz/ocr/`*, and a composite
of `#gt` and `#mz` lines that does not say which is a picture a human is asked to
ratify against with no way to tell what it asserts. Not repeated per verb below.
Link farms carry nothing of their own and need nothing — a symlink resolves to a
master that is already stamped.

**Exit codes.** `0` clean · `1` a documented gate failed · `2` usage error or a
caught exception. Measurement never gates: `zones check --store mz`, `train
score`, `train diff zones`, `zones paragraphs`, `apparatus toc`, `folio` and `authority`, `reading
counts` and `edition ipa` always exit 0.

**A closed set is written `{a,b,c}`, and the gate reads it.** One spelling, on
flags and positionals alike, because `test_cli_surface` holds every
`click.Choice` against its fence in both directions — a value the action rejects
and a value the fence omits are both caught. It went in reading three spellings
(`{gt,mz}`, `gt|mz`, and prose) and found seven drifts on its first run, of which
`views build FARM` was the one no hand-written fence could ever have tracked: five
of its farms are generated by a comprehension over `LEAF_KINDS`. So the
canonical form is not a style rule — it is what makes the values checkable at all.

**One meaning per flag name.** `--store {gt,mz}` names one of a group's two real
stores. A closed set of two, **never a free path** — a free path is how a check
ends up compared against its own input, which is the whole reason the set is
closed. It appears on `zones check` (none by default: the editor's zones, else the agent's review) and
in `lines` and `reading` (default `mz`: they are used while the page has only a
machine reading). `--force`
overwrites existing output. `--out` redirects a
write. `--commit` writes. An action name reused across groups means the same
kind of act.

**Three output modes, and the default is whether stdout is a terminal.** Down a
pipe it is **TOON** — the compact tabular encoding, and what every example in
this file and in the skills shows. At a **terminal** it is an aligned table,
with columns of numbers right-justified, section rules between a verb's several
tables, and nothing ever truncated: the console is built at the table's own
natural width and a line too wide for the screen runs off the edge rather than
losing a character (`--pager` is how you read the rest of it). **`--toon` forces
TOON at a terminal**, which is how a human reproduces exactly what a skill's
model saw. `--json` gives indented JSON.

**Colour is by type, not by verdict**, and the palette is rich's own `repr.*`
theme rather than one invented here: a null is dim, the two booleans take rich's
green and red, numbers are left plain, headers bold. The renderer knows a cell's type
and nothing about its meaning — it cannot tell `keyed: false` (an unread page)
from `ok: false` (a gate failed) — so a scheme claiming to say which would be a
judgement the display layer is not entitled to make. The exception is `tei
validate`/`tei header`, whose reports print `RESULT: PASS`/`FAIL` themselves;
painting those asserts nothing the text does not already say. `NO_COLOR` beats
`FORCE_COLOR` beats the TTY test.

`--json` and `--toon` are mutually exclusive, and both are on every action
alongside `--root` and `--pager`; the four share the trailing
`--root --json --toon --pager` line of each fence below rather than being
restated per entry.

**`--root` names one text's stores**, a directory holding a `project.json`, and
one that holds none is a usage error. Left out, the nearest such directory above
the cwd answers, and with none there the action exits 2 and names the texts it
found. `verbs`, `agents` and `site` read the repo and need no text, nor does `text grep`.

**Long sweeps draw a progress bar on stderr, and `--all` is the rule.** Every
action that takes `--all` reports the item it is on, how many are done and how
long it has taken — that flag being exactly the statement that the work-list is
however big the store is, which is the only durable criterion here. How long a
verb takes is a fact about a machine: the corpus is read on more than one, and a
sweep that is a second on a workstation is not a second on a laptop. So the
question the rule asks is not "is this slow" but "does the corpus decide the
size", and `test_cli_surface.test_every_corpus_wide_action_reports_progress`
holds it against the parser, so a new `--all` action cannot arrive silent.
Several verbs without `--all` report too — `lines crops`, `reading sheets`, `reading zoom`,
`lines numbered`, `train score zones`, `train install zones` — which is never a defect; the
rule is a floor. The exceptions are `leaf edit`, `reading edit`, `ruling edit` and `translation edit`, which open at once
and read no page before it is reached, and `agents usage` and `agents transcript`, whose
`--all` enumerates this project's sessions in `/tmp`, reaped between runs: a bar
whose appearance depends on when the machine last cleared its temp directory is
not a property of the verb.

**Where `--jobs` appears the sweep is pooled, and it means two different things** (and on `agents batch` a third, how many agents are out at once).
Threads on the raster sweeps — `zones check`, `zones doubts`, `zones paragraphs`, `zones opens`,
`lines gaps`, `lines blot`, `views build`, `scans info`, `scans census`,
`scans check` — where the per-page cost is a PNG decode and the
inflate releases the GIL. **Processes** on the model sweeps — `lines predict`, `lines reread`,
`train score`, `train install`, `train remap` — and on `scans extract`, `lines strokes`, `edition build` and
`site build`, where the work is single-core CPU-bound inside scipy, shapely, mupdf
or the renderer's own Python; the model sweeps cap on free VRAM as well as cores,
`scans extract`, `lines strokes`, `edition build` and `site build` on cores alone.
On the three `train` actions the flag is **zones only**, since only that track
segments a checkpoint in memory; naming it on another track exits 2.
`--jobs 1` is the control arm everywhere and builds no pool at all.
`test_the_progress_paragraph_names_every_pooled_action` holds that list against
the parser, since which kind of worker a flag spawns is the one thing about a
pooled sweep the parser cannot say.

**The three `scans` read sweeps are threaded for a machine this is not.** Locally
they are 0.5–1.8 s and most of that is the interpreter starting, so on this
workstation the flag buys nothing measurable and `parallel.py`'s own rule would
exclude them. They carry it for the VPS with the corpus on NFS, where each page's
`stat` and header read is a network round trip and the sweep is latency-bound
rather than CPU-bound — threads absorb latency whatever the GIL is doing, because
a syscall releases it. **That is reasoning, not a measurement**: no NFS mount was
benchmarked, and the honest claim is a predicted win rather than a demonstrated
one. What *was* measured is the round-trip count, which fell on its own: `info`
opened each raster twice and stat'd it twice, and now opens once — 3062 `openat`
to 2224 over 832 pages.

The bar appears only when stderr is a terminal and only once the work has run for
about half a second, so a short run stays silent and a redirected one is
byte-identical to a run with no bar at all. That is what lets the rule be
mechanical rather than a judgement about cost that has to be revisited every time
the corpus grows. stdout is untouched: `harness … > file` holds exactly the
payload.

**The pager is opt-in: `--pager`, `$PAGER`, default `less -SRFX`.** It was on by
default in table mode on git's reasoning — `-F` prints and exits when the content
already fits, so short output was supposed to pass straight through — and the
default is now off because the cost falls on the ordinary case: a table that fits
went through a subprocess and a pipe to arrive looking the same, and one that did
not took the terminal from someone who had not asked. `-S` chops rather than
wraps, which is what makes a wide table readable at all — columns stay aligned
and you scroll sideways — and `-R` carries the colour through. Table mode only,
so a pipe is unaffected. **The browser editors ignore it**: they print a URL and
block on a server, and a URL inside a pager on a command that does not return is a
URL nobody reads. So do the `train` actions and a few others marked
`pageable=False` in `harness/cli/`.

**`--json` swaps the serializer, not the payload** — except on `tei validate`
and `tei header`, where it swaps a rendered human report for the structured
verdict. Both are marked below. Several actions print two tables rather than
one, because TOON collapses a uniform record list and degrades on a ragged key
set, so two key sets must be two tables.

**`--json` is always exactly one document.** Where an action prints one table it
is that table, bare. Where it prints several they become one object keyed by
section — the first taking the action's own name, the rest their own:
`zones check REF --json` is `{"check": {…}, "zones": [...]}`, `corpus normalize`
is `{"normalize": {…}, "would_convert": {…}}`, `tei validate` with several refs
keys each report on its ref. It used to emit N documents on one stream with `#`
comment lines between them, which `json.load` rejects — 15 of 58 measured
invocations — on the one flag whose purpose is being parseable. TOON output is
unchanged either way, including those `#` lines.

Two things to know before consuming it. **The key set follows which sections had
content**, so an action whose second table is empty this run omits its key: use
`.get()`. And the object is emitted **whatever the exit code is** — `views
check` and `tei validate` legitimately return 1 with a full payload.

**Argument validation is the parser's.** Constrained values carry a closed
choice set or a validator; a conditionally-required flag is required. Where two
flags are contradictory the command **refuses** rather than preferring one —
`--json` with `--toon`, `reading answer --text` with `--dismiss` — because
precedence standing in for rejection is what the one-tier CLI was retired for.
A flag whose scope is narrower than its action says so in its entry here:
`zones check --ink` is a sweep flag, `--lines` a single-page one.

**The browser tools share one server.** `reading edit`, `zones edit`, `leaf edit`, `ruling edit`, `translation edit` and `edition serve` are one process on six ports, 8731 to 8736, so `--port` names an editor's
door onto it. A second invocation joins the
running server, prints `(joined the running server)` and opens a tab. **It has every
book of the workspace**, each at its public address (`/jesup/bogoras-chukchee/page/28`,
`/jesup/bogoras-chukchee/zones/`), and `--root` says which one opens; for a book of another
workspace it exits 2 naming both roots. **Done ends that sitting**, one book in one editor, and
the last sitting ended stops the server, unless `edition serve` was run, on it or joining it:
then ctrl-c does. A tab closed without Done still counts as a sitting. **A leftover process holds every port, not just
its own**, and the refusal says which editor is holding it. `harness/README.md` has
how it is built.

**Shell completion.** The parser is click (with `cloup`), so completion comes off
the tree itself — every group, action, flag and closed choice set. Add to your
shell rc:

    eval "$(_HARNESS_COMPLETE=zsh_source harness)"     # or bash_source / fish_source

**`--help` is Markdown, rendered.** These entries and the `--help` text are the
same prose; `**bold**` and backticks are shown as emphasis rather than printed.
Actions are grouped into sections (`harness zones --help` splits the store from
the segmenter), and the four globals sit in their own block below an action's own
flags. `NO_COLOR` turns the colour off; a pipe does too.

**`harness tui`** exists when `trogon` is installed — a form-filling terminal UI
over the whole tree, built by introspecting it. Not a declared dependency (it
pulls `textual`, and has had no release since 2024-10), so
`uv run --with trogon harness tui` is the whole cost of trying it.

**The groups stand in the order of the process**, here and in `harness --help`. What each step
is for, and which of its commands to run by hand and which with agents, is
`docs/pipeline.md`.

| step | groups |
|---|---|
| 1. Scans | `scans` |
| 2. Leaves | `leaf` |
| 3. Apparatus | `apparatus` |
| 4. Lines | `lines` |
| 5. Zones | `zones` |
| 6. Reading | `reading` |
| 7. The text | `text` |
| 8. Rulings | `ruling` |
| 9. Entries | `entity`, `annotation`, `geo` |
| 10. The page | `tei` |
| 11. English | `translation` |
| 12. The edition | `edition`, `issue`, `site` |
| At any step | `corpus`, `views`, `train`, `agents`, `verbs` |

---

## scans

The source rasters: the geometry the PDFs declare, what `scans/` actually holds,
and the swap that installs a re-cut tree together with every coordinate keyed to
it.

**`scans/` is derived and it is `#mz`.** It was `pdftoppm -r 300` over the *page
box* once, and the boxes these scans were wrapped in are arbitrary — part 1's
master sits centred with 43 px of white padding at a *fractional* offset, part 2's
was already the box and poppler smeared 247 grey values out of a 2-value source,
and part 3's was jammed onto A4 so the render was **cropped** ~35 px a side. Part 3
was segmented and OCR'd on that raster for twenty months. `extract` cuts from the
PDF's own MRC layers instead: the 1-bit JBIG2 master, with the embedded JPEGs
pasted back by repeating their own pixels, none blended.

**The group exists because none of this was reachable.** The cut was
`tools/extract_scans.py`, a script outside the package that no test could import,
and the geometry it wrote to `data/pdf_images.json` had no verb that read it back
— so "how big is this page, and in which coordinate space" was answered by
`identify`, a PIL one-liner or a guess. The three reporting actions are that
answer, and `space` is the standing version of a check that was previously made
once, by hand, during a migration.

**Provenance travels two ways.** The manifest's `_sources` block digests each
source PDF, and every cut raster carries a PNG `tEXt` chunk naming the file it came
out of and that file's sha256 — `harness/provenance.py`'s vocabulary (`harness`,
`kind`, `step`, `label`, `version`, `in.*`), because a raster copied out of the
tree leaves the manifest behind. Nothing in the chunk is a timestamp or an absolute
path, so two runs over the same PDFs are byte-identical and the tree stays diffable
against itself. `audit` re-reads the PDFs and makes a fuss if one changed.

### scans extract [PP-NNN...]
**Does** read the PDFs' own embedded layers and derive each page's geometry — the master, its placement, and every photograph on it — refusing any page it cannot read honestly. With `--rasters`, also cuts the tree. The geometry is derived **per page, never per part**: `1-303`'s master is 2824x3897 among 357 neighbours at 2781x3866, so a constant would be wrong there and silently.
**Reads** `pdfs/`. **Writes** `data/pdf_images.json` on `--commit`; `DIR/` and `DIR/pdf_images.json` on `--rasters`. **Exit** 0 clean · 1 a page was refused.
```
--all         every page of every PDF in pdfs/
--rasters DIR also cut the tree into DIR — a sibling, never scans/ — with the
              manifest it was cut at alongside it. Needs --all
--commit      write data/pdf_images.json. Needs --all
--jobs N      worker **processes**; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```
**Emits** `extract` (`pages`, `bitonal`, `composite`, `rendered`, `photographs`, `refused`, `manifest`, `rasters`) and `refused` where there is one.
**Note** **`--commit` and `--rasters` require `--all`, and refs are report-only.** A manifest is a statement about the whole corpus; written from three refs it would be a file that looks complete and holds three pages, which is worse than no file. The tree has the sharper version: a three-page tree carries a three-page manifest, so it would pass `swap`'s audit against its own manifest and install itself as `scans/`.
**Note** **it never writes `scans/`.** `swap` does. A raster is cheap and a bad one costs a re-run, but a raster in `scans/` whose geometry differs from the space the stores are keyed to is the defect this group exists to make impossible.
**Note** the refusals, each of which was a way of producing something plausible: two full-page images, a master not at scale 1.0, a photo rect outside its master, a photo finer than its page (pasting it would drop samples) or stretched one way, a decode whose size disagrees with the placement, and **a page named in `MASTERLESS` that turns out to carry a master**. That last is new. The set of three RGB leaves was asserted in two files and checked in neither, and it is exactly the set of pages whose two coordinate spaces differ by a *scale* — so a wrong member is every coordinate on that page wrong by a factor.
**Note** the `render` field is a **historical** number: the size poppler produced, recorded so that a store's old coordinates can still be recognised. It is not master + offset — that arithmetic misses by the right-hand margin — and it is read, never computed.
**Note** **`--jobs` is processes, not threads**: a `pymupdf.Document` is not safe across threads.

### scans import-djvu FILE
**Does** makes a PDF of a DjVu's own layers, which `scans extract` then cuts like any other: the type layer pixel for pixel at one bit, a leaf that is only a picture at the picture's own size, a blank as an empty type layer, and the hidden text the digitizer's OCR left. `docs/rasters.md` says why it is a PDF.
**Reads** `FILE`, through djvulibre's `ddjvu`, `djvused` and `djvudump`. **Writes** the PDF named. **Exit** 0 clean · 1 a page has both type and a picture, every such page named and nothing written, or the PDF is there already.
```
--out PDF  the PDF to write
--force    write over a PDF that is there [off]
--root --json --toon --pager
```
**Emits** `import_djvu` (`pages`, and how many are `type`, `picture`, `blank`) and `pages`, one row each. The `picture` ones are what `project.json`'s `masterless` must name.
**Note** the PDF's subject names the DjVu and its sha256, and two runs give one file, so the digest every raster records stands for the DjVu too.

### scans swap DIR
**Does** install a cut tree, and move everything keyed to its geometry with it: the zones, lines and figures of every store, the line fixes, the band ledgers, the boxes and the zone reviews under `review/`; the ink cache is dropped, and the painted farms and the review working set discarded. Reports by default; the report is the per-page shift between the two manifests, what each store would do, and what would be discarded.
**Reads** `DIR/`, `DIR/pdf_images.json`, `data/pdf_images.json`, the stores. **Writes** on `--commit`: `scans/`, the stores, `data/pdf_images.json`, `data/_migrated.json`. **Exit** 0 clean · 1 refused, nothing moved.
```
--commit  perform it
--root --json --toon --pager
```
**Emits** `swap` (the headline: rasters to install, pages shifted, stored files rewritten, derived files discarded), `shifts` (pages whose space changed), `stores`, `dependents`, `touched_up`, and `refusals` where there are any.
**Note** **the `dependents` table counts this run, not the dependency graph.** It listed every store as `translated` and every farm as `discarded` — true of what *depends on* the geometry, and printed directly above a `stores` block reading `migrated: 0`. A reader asking what a `--commit` would do got two answers in one report and the confident-looking one was wrong. Every row now carries `files` and `changes`, and `response` reads `—` where the answer is none; the `swap` block sums them so a no-op is legible without adding up a table. On a re-cut from the same PDFs the honest answer is 832 rasters installed, 0 pages shifted, 0 stored files rewritten.
**Note** **a book can be cut again from a finer scan.** Say the new `dpi` in `project.json`, cut with `scans extract --all --rasters DIR` and **no `--commit`** (which would write the new geometry down before anything has moved), and swap: every number is multiplied by the times the new resolution holds the old, `factor`, which must be whole. The pixel settings in `config/zones.json` are the text's own and are doubled by hand; then `zones opens --all --commit` and `tei generate`.
**Note** **a zone review that stood still stands** (`reviews_carried`): it names the bands and lines it was made over by their digest, so its numbers move and the digest with them, and the zones accepted from it still name it. One already stale stays so.
**Note** **the shift is manifest-to-manifest, not the manifest's `offset`.** That field records where a master sat in the legacy pdftoppm space and is *spent* — the stores left that space and `data/_migrated.json` is the receipt. What a re-cut needs is `new placement − old placement`, per page. Reading `offset` would re-apply a shift already applied once.
**Note** **what "atomic" can honestly mean across six trees.** Not one syscall. Every translation is computed and digest-checked before anything is written, any refusal aborts the whole run with nothing moved, and the receipt records which manifest the stores are now in. That last is not ceremony: a zero shift leaves a page byte-identical, so "correctly untouched" and "not yet reached" cannot be told apart by looking. It is part 2's lesson — 2550x3525 before and after — generalised.
**Note** **where the two spaces are the same size and the shift is not zero, the run aborts.** No page box can say which side of the shift a file is on, and both guesses are wrong: "already" leaves every coordinate stale, "source" may shift a page twice. The render→master migration never met this because every page that moved also changed size.
**Note** **the dependents are composed from what already declares itself** — `migrate.STORES` for coordinates, and the farms whose own `reads` names `scans/` for pixels. That rule *excludes* the `select` leaf farms (`scans/plate/` and the rest), which are links by filename and unaffected by a shift; a filter on `kind` would have discarded them for nothing. And it names `review/*/crops` and its siblings rather than `review/*/`, which holds tracked adjudications.
**Note** **`edition/page-img/` and `edition/fig-img/` are reported and never touched.** They are a human's touch-ups cut from a raster, so a geometry change makes them stale — but nothing mechanical may rewrite an authored image, and a tool that regenerated one would overwrite the only copy of work no script can reproduce. The report names them as work a human owes.
**Note** the tree must carry `pdf_images.json` or it is refused: a directory of PNGs with no geometry cannot be placed, and naming a space for it would be the guess this group exists to refuse.

### scans info [PP-NNN...]
**Does** one page's geometry from the manifest and from the file on disk, with **whether the two agree** — master size, bit depth, colourspace, the placement, the recorded legacy render size, the leaf kind, pixels, mode, bytes, and what the raster says it was cut from. Every photograph's rect, native size, paste scale and ppi follow in their own table.
**Reads** `data/pdf_images.json`, `scans/`, `gt/zones/`'s split lists. **Writes** — **Exit** 0.
```
--all  every page the manifest holds
--jobs N      worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```
**Emits** `info`, and `photos` where the pages named carry any.
**Note** **this is the verb instead of `identify` or a PIL one-liner.** Neither can see the manifest, and the manifest is where a photograph's own resolution, the placement and the source digest live. The two halves are in one table on purpose: `agrees` is a fact neither source can state alone.
**Note** the photographs are their own table because a list-valued field degrades the whole outer table to the verbose form — `emit.py`'s rule.
**Note** `cut_from`/`cut_sha` are empty for a raster cut before the provenance chunk existed.

### scans census [PP-NNN...]
**Does** the counts: bitonal, composite and rendered-at-own-size pages, photographs carried, master sizes and placements by population, and the bytes on disk.
**Reads** `data/pdf_images.json`, `scans/`. **Writes** — **Exit** 0.
```
--all  every page the manifest holds
--jobs N      worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```
**Emits** `census` and `classes`.
**Note** **one table of combinations, not three of marginals.** It printed master sizes and placements as separate distributions, and from those a reader cannot tell whether the single page at 2824x3897 is also the odd one placed at `(0, 0)` — it is, and it is `1-303`. The class is `(source file, colour, size, offset, photographs)`, which is `cut | sort | uniq -c` over the fields `pdfimages` reports, and the joint shape is what is worth reading: 16 classes over 832 pages, nine of them the ordinary body of one part and the rest exceptions.
**Note** **sorted by the class, not by its population.** Ordering by count interleaved the three parts and scattered the one-offs; sorted by key, each exception falls immediately after the class it is an exception to. The first page of a class breaks ties, so the order is total and two runs cannot differ.
**Note** **a class of five pages or fewer is named rather than counted.** A row reading `1 page` sends the reader away to find out which, and the singletons are the whole reason to look — the two covers, `1-303`, the foldout, `2-255`'s four photographs. `scans.NAME_AT_MOST` is the threshold.
**Note** **the counts are written down nowhere else, deliberately.** `CLAUDE.md` refuses to state them because a number in a file nothing regenerates goes stale; this is the command that answers instead. Today: 832 pages, 593 bitonal, 236 composite carrying 371 photographs, 3 rendered at their own size, 186 MB.
**Note** the offsets are the shape of the whole problem — 358 pages at (21, 15), 272 at (0, 0), 202 at (−35, −9). One scan, three arbitrary paper sizes.

### scans check [PP-NNN...]
**Does** the manifest against the tree on disk, the manifest against its own sources, and every coordinate store against the manifest: a page in one and not the other, a size that disagrees, a **mode** that does, a raster with no manifest entry, a source PDF whose digest has changed, a raster whose embedded provenance names a different source than the manifest records, and a store page whose own page box is not its master's.
**Reads** `data/pdf_images.json`, `scans/`, `pdfs/`, the six coordinate stores. **Writes** — **Exit** 0 clean · 1 a gating finding.
```
--all  every page the manifest holds, and of every coordinate store
--jobs N      worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```
**Emits** `check` (`checked`, `boxes`: the store pages looked at, `findings`, `gating`) and `findings`.
**Note** **`gates` is a column, not a filter, and the split is the point.** A size or mode mismatch is a disagreement and gates. A source PDF this machine cannot see is *unverifiable*, not wrong — every worktree's `pdfs/` links dangle, as does a fresh clone's — and a raster cut before the provenance chunk existed is unwitnessed rather than defective. An audit that failed on those is one people learn to run with `|| true`.
**Note** **mode is checked against what the source is**, not against a list of modes seen: a bitonal page that came back 8-bit means something resampled it, which is the whole failure the tree was re-cut to undo.
**Note** `unwitnessed` is **one row with a count**, not one per page. A tree cut before the chunk existed is entirely unwitnessed, and 832 identical rows would bury every finding that is about a page — but the count is stated, because a silence there would read as "every raster is witnessed".
**Note** `swap` runs the first half of this over the tree it is about to install, against the manifest that tree carries. One check, two callers: a finding that read differently depending on who asked would be two checks.
**Note** **a page box is in the master's space, the legacy render's, or neither**, by its size against the manifest, and all but the first gate: such a page silently misplaces every coordinate on it. It walks `migrate.STORES`, the six real stores.

---

## leaf

What is on each leaf, before anything is read: its kind, its pictures and its captions, off the scan by `leaf-reader` agents (`harness/leaves.py`). It runs **first**, since `lines predict` and `zones predict` read a raster with these boxes painted out. Dispatch is `.claude/skills/read-leaves/`.

### leaf queue [REF ...]
**Does** validates a batch of leaves, gives each that nobody has read the picture boxes its PDF places (`mz/fig/`, a rule's; a leaf that has a file there keeps it), writes the batch to `review/_leaf_queue.txt`, and prints **the one prompt every reader of the batch gets**, the `claim:begin`/`claim:end` block of `.claude/skills/read-leaves/dispatch.md`.
**Reads** `dispatch.md`, `.claude/agents/leaf-reader.md`, `scans/`, `mz/fig/`, `gt/fig/`, `review/`, the split marks.
**Writes** `mz/fig/`, `review/_leaf_queue.txt`, and clears `review/_leaf_claims/`. Prompt to stdout, everything operational to stderr.
**Exit** 0 with a prompt; 1 when a named leaf is refused, or `--all` leaves nothing.
**Note** refuses a leaf the editor has saved, one with no raster, and one already holding a verdict against the boxes `mz/fig/` holds now. Under `--all` a refused leaf is left out and listed.
**Note** `--all` also leaves out, and counts, the leaves with no picture placed by the PDF and no mark taller than type (kept in `mz/fig/`): they wait for no reader. Two pictures made of small marks passed it in 1,076 leaves of two books, and it says nothing of a cover or a list, so look the sheets over and name what should be read.
```
--all        every leaf a human has neither boxed nor ruled blank, a cover or apparatus
--note TEXT  a sentence appended to every page block in this batch
--root --json --toon --pager
```

### leaf claim
**Does** takes the next unclaimed leaf off the queue, draws `review/PP-NNN/grid.png` (the scan under a ruler every 200 px, `mz/fig/`'s boxes numbered in red) and prints its block with the boxes' digest, which the verdict must quote.
**Reads** the queue and claims, `dispatch.md`, `scans/`, `mz/fig/`. **Writes** `review/_leaf_claims/PP-NNN`, `review/PP-NNN/grid.png`.
**Exit** 0 with a block; 1 when the queue is out.
```
--root --json --toon --pager
```

### leaf look REF X0,Y0,X1,Y1
**Does** crops a claimed leaf's grid at full size and prints the image's path: where a reader checks an edge it placed, and reads a caption.
**Reads** `review/PP-NNN/grid.png`. **Writes** `review/PP-NNN/look.png`.
**Exit** 1 when the box is not on the page or the leaf has no grid; 2 for a malformed box.
```
--root --json --toon --pager
```

### leaf check [REF ...]
**Does** the gate on what is said of a leaf. Where the editor has saved it, `gt/fig/`'s boxes against the rules in `config/zones.json`. Else a reader's `review/PP-NNN/leaf.json`: it must quote the digest of the boxes `mz/fig/` holds now, name a declared kind, and give every picture as a machine box or a box on the page, and every caption its box, its pictures and its printed lines, a `{key}` or `{?key}` in one naming a form that resolves. `--all` also holds `gt/fig/` to itself (a caption box with no text) and to the PDF's own photographs, in both directions.
**Reads** `review/PP-NNN/leaf.json`, `gt/fig/` and its `_rule_exempt.json`, `mz/fig/`, `scans/`, `data/pdf_images.json`, `config/zones.json`, `rulings/figure_number`. **Writes** —
**Exit** 1 when any leaf has an error, or a named one has neither boxes nor a verdict; 0 otherwise.
**Note** says of a leaf that it is sound and never what is on it: a second reader runs this. `leaf answer PP-NNN` lists that.
**Note** **`open`** is where a second witness disagrees with a sound verdict: the PDF sets a photograph no picture touches, or `figures.paired` hangs a caption on another picture than the reader named. It fails nothing and holds nothing: `leaf doubts` asks it.
**Note** **four errors, and the list is short on purpose.** A label the store does not declare; a `Shape/Polygon` that is not the rectangle its own bbox claims; a box off the raster; a `ROTATION` that is not a quarter turn or sits on a caption (`bad-turn`). Each is unarguable — nothing could read the first, nothing does read the second, the third describes part of a page that does not exist, and the fourth is a turn the crop cannot draw.
**Note** everything else is a **warning**: configured in `config/zones.json`, exemptable per page, never gating. `captions-lte-figures` is a fact about *this book* (414 pictures to 395 captions, and every caption-heavy page this store ever held turned out to be a segmentation fault). `picture-overlap` and `tiny-picture` were briefly written as errors, on the zone track's model, and that was importing a rule from a geometry regime that does not apply: zones partition the page and form a chain, so an overlap there is unrepresentable and can be refused, while figures are freely placed — an inset sits inside the frame it insets, two pictures on a plate may abut, and a 14×38 px box is suspicious rather than impossible. Over the migrated store the two produce exactly three findings (`1-189`, `1-334`, `2-085`), every one a real thing to look at and not one a thing the store must refuse to hold.
**Note** `--all` also checks `rulings/figure_number`, the hand-keyed table for the figures whose number no rule can derive, and for the ones the book numbers nowhere (`docs/apparatus.md`). Each entry names picture zones on a leaf, so it is a claim about *this* store and is verified against it rather than trusted — re-box that leaf and the patch must fail, not go stale.
**Note** an exempted rule **still reports**, flagged, the way the zone track's do — a warning that vanished when excused would leave no way to notice the excuse had outlived its page. An exemption naming a rule the config does not declare is an *error*, since a typo would otherwise excuse nothing while reading as a considered judgement.
**Note** **the PDF section is a third store, and the only one no person and no model wrote.** `unaccounted` names a photograph the scanner separated out that no keyed picture overlaps; `unkeyed_photo_pages` is the same fault one level up, a page carrying photographs with no figure ALTO at all. Both are 0 today over 371 photographs, which is the completeness of the figure keying stated against evidence rather than against a count. `line_art_pictures` is the reverse direction — 21 keyed pictures the PDF never separated out, because the scanner left them in the bitonal master — and **never gates**: line work in the type layer is ordinary. `loose_boxes` reports rects lying well outside their boxes and never gates either; see `picture-outside-boxes`.
```
--all  every leaf holding boxes or a verdict, and the store as a whole
--root --json --toon --pager
```

### leaf reconcile REF [REF ...]
**Does** what the batch came back with: each leaf `read`, `CLAIMED, no verdict`, or `unclaimed`.
**Reads** `review/_leaf_claims/`, `review/PP-NNN/leaf.json`. **Writes** —
**Exit** 1 naming the leaves with no verdict; 0 otherwise.
```
--root --json --toon --pager
```

### leaf sheet [REF ...]
**Does** whole leaves, downscaled and tiled 6×4 onto contact sheets, each labelled with its ref and its kind: `plate` where the editor ruled it, `plate?` where it is out of the text on agents' word alone, `called plate` where a reader called it so and it is still in.
**Reads** `scans/`, the leaf lists of `gt/zones/` and `llm/zones/`, `review/PP-NNN/leaf.json`. **Writes** `review/leaves/sheets/` (derived), or `--out`.
**Exit** always 0.
**Note** **for what a leaf is, never for what it says.** Blank, cover, title, contents and prose are told apart at a glance; nothing on a sheet is legible at type size, and `reading sheets`/`reading zoom` are the rungs for type.
**Note** **6×4 at 300×430** comes to ~1870×1890 px, inside the size `reading sheets` measured as the largest image delivered unresampled. A sheet is named for its first and last ref. A raster missing from `scans/` is a tile saying so, never a gap, which would shift every later leaf one tile along.
```
--all         every leaf of the book
--unanswered  only the leaves a reader called something but text and the editor has said
              nothing of, grouped by what they were called
--out DIR     write elsewhere [review/leaves/sheets]
--root --json --toon --pager
```

### leaf accept [REF ...]
**Does** takes each leaf as its reader left it, at `#llm`: boxes and captions into `llm/fig/` (a leaf with no picture is named in its `_none.lst`), the editor's single answers in their place. A caption's box is grown 10 px a side and its text put in the editor's keying (`leaves.as_keyed`), **every digit of a catalogue number becoming `?`**; a picture beside a caption set on its side is recorded as turned. The leaf's painted page and cut-out pictures are redone.
**Reads** `review/PP-NNN/leaf.json`, `leaf_second.json` and `leaf_answers.json`, `mz/fig/`, `gt/fig/`, `scans/`, `data/pdf_images.json`, `gt/zones/`'s leaf lists. **Writes** under `--commit`, `llm/fig/`, `llm/zones/`'s lists and `_folios.json`, `scans/w-figs-blotted/`, `scans/fig-crops/`. Never `gt/`.
**Exit** 1 when a verdict fails its gate, or a leaf is one the editor saved; 0 otherwise. Under `--all` the rest go in; with refs named, one refused leaf writes nothing.
**Note** **a leaf leaves the text only on two witnesses**: a second reader told nothing of the first also says it isn't text, or, for a blank, the scan has no ink on it (`leaves.no_ink`). Until then, and where the two disagree, it is text; `why` says which.
**Note** **an open question holds nothing.** `leaf doubts` lists them.
**Note** `read off the old picture` names the stores holding lines or zones read while other pictures were painted out: `lines predict PP-NNN --force` reads them again.
```
--all     every leaf read and not saved by the editor
--commit  write them; report otherwise [off]
--root --json --toon --pager
```

### leaf twice
**Does** sends a share of the accepted leaves to a second reader, who works in a copy of the book holding nothing anyone has made of them. Three kinds go: a leaf called something but text (a blank with no ink on it aside), a leaf with a native word in a caption, and a random share of the rest. `--commit` lays the copy out and prints the readers' prompt; run again, it brings the readings home, takes those leaves again as `leaf accept` does, and removes the copy.
**Reads** `read_twice` in `project.json` (0.05 unless the book says otherwise), `llm/fig/`, `review/PP-NNN/`. **Writes** under `--commit`, `review/PP-NNN/leaf_second.json`, what `leaf accept` writes, and the copy, `scratch/leaves/`.
**Emits** `drawn`, `read_twice`, `differ`, `open` and `wrong` over the random leaves alone, `between` being the 95% interval on a first reading the editor changed; then every leaf sent, what for and how it stands.
**Exit** always 0: a measurement, and it stops nothing.
**Note** **the rate is a floor**: a mistake both readers make is never seen.
```
--commit  lay the copy out, or bring it home [off]
--root --json --toon --pager
```

### leaf doubts [REF ...]
**Does** what is still asked of the editor about each leaf: `kind` (two readers differ), `photograph` (the PDF sets one and no picture touches it), `read twice` (one reader of two drew a box, or they read a caption differently), `whose caption` (it hangs by its place on another picture than the reader said), `turn` (on a leaf the editor saved, a caption set on its side suggests one and nobody has ruled), `note` (the reader's). Then every leaf out of the text on agents' word alone.
**Reads** as `leaf accept`, and `gt/fig/`. **Writes** —
**Exit** always 0.
**Note** `item` is what `leaf answer --item` takes. An answered item is asked of no more, and a leaf the editor saved is asked only its turns.
**Note** **the turn is a question, not a record.** The only sideways pairing `figures.paired` makes implies a picture whose foot is to the right, so 90 is suggested. `1-154`'s fig. 35 is a sideways caption beside a drawing whose own lettering reads upright.
```
--all  every leaf read or saved
--root --json --toon --pager
```

### leaf answer REF [REF ...]
**Does** the editor's word on one thing, the rest of the leaf left at its rank: `--kind`, what these leaves are; `--no-pictures`, that one has none; `--folio`, the page number of a leaf that is not text, which nothing else reads; `--item`, one picture or caption by its number, moved, turned, retyped, or `--gone`. **With none of these it lists the leaf's pictures and captions with their numbers. With `--item` and nothing else it is right as it stands.** Redoes the painted page and pictures.
**Reads** as `leaf accept`. **Writes** under `--commit`: a kind into the leaf lists in `gt/zones/` (`gt/zones/_text.lst` for text); a page number into `gt/zones/_folios.json`; an item into `review/PP-NNN/leaf_answers.json` and the leaf's `llm/fig/` page, or into `gt/fig/` where the editor saved the leaf; `--no-pictures` into `gt/fig/_none.lst`, withdrawing the page `gt/fig/` holds (`.prev` kept).
**Exit** 1 when the leaf has no such item, the answer cannot be drawn, or the page or a printed list has a number for the leaf already; 0 otherwise.
**Note** **a human's act and nobody else's**: what it writes is `#ed`'s, and outlives another reading of the leaf.
**Note** a leaf ruled not text loses its zone files (`.prev` kept), since the mark is the record.
```
--kind {text,plate,blank,cover,map,apparatus}  what these leaves are
--no-pictures    there is no picture on this leaf
--folio N        its page number, 90 or VI; `none` takes it out
--unprinted      with --folio: it counts in the numbering and prints no number
--item N         its number; +picture or +caption for one nobody boxed; notes for
                 the reader's notes, dealt with
--box X0,Y0,X1,Y1  where it is, in page pixels
--text LINE      what a caption says, once for each printed line; {key} makes a form
--turn DEGREES   the quarter turn clockwise that stands a picture up: 0, 90, 180, 270
--gone           there is no such thing on the leaf
--commit         write it; report otherwise [off]
--root --json --toon --pager
```

### leaf edit [REF ...]
**Does** every leaf by hand, in the browser, with no agent needed before it. The book opens as a contact sheet: the arrows move from leaf to leaf, a letter chooses a type, and Enter marks the leaf as that type and moves to the next. With shift the arrows pick a run, space picks one leaf, and Enter on a picked leaf marks all of them; by mouse, click leaves (shift-click for a run) and then the type. A mark that no reader of the leaf agrees with stops, says what the reader called it, and marks nothing in the run until you say so. `o`, or a double click, opens a leaf. It opens on its reader's boxes and captions, or on the pictures its PDF sets where nobody has read it; draw and move boxes, turn a picture, type what a caption says, a printed line to a line.
**Reads** `scans/`, `gt/fig/`, `llm/fig/`, `review/PP-NNN/`, `data/pdf_images.json`, `config/zones.json`.
**Writes** on save, with no `--commit`: a kind as `leaf answer --kind` does, a page number as `--folio` does; a changed box or caption as `leaf answer --item` does, the rest of the leaf staying the reader's. **This leaf is done** makes the whole leaf the editor's: `gt/fig/`, or `gt/fig/_none.lst` where it has no picture, and its kind. A reason typed at a finding goes to `gt/fig/_rule_exempt.json`.
**Exit** 1 when the book has no scans; otherwise 0, on ctrl-c.
**Note** one ref opens that leaf and the whole book is walked from it; several are the book for this session.
**Note** a leaf nobody has read is taken by *done* alone: one box would otherwise stand on a leaf nobody had looked over.
**Note** a leaf that changed after its page was opened refuses the save. A leaf already read with other pictures painted out is named, for `lines predict --force`.
```
--all            every leaf of the book, which is also what no ref means
--port N         this editor's door onto the shared server [8733]
--root --json --toon --pager
```

### leaf predict [PP-NNN ...]
**Does** runs the figure segmenter and writes raw ALTO into `mz/fig/`.
**Reads** `scans/`, the model.
**Writes** `mz/fig/chukchi-PP-NNN.xml`, atomically, each carrying a processing step naming the model path, its sha256 and the device.
**Exit** always 0; a page with no raster is a row saying so.
```
PP-NNN...     which pages; several may be given
--all         every page with a raster
--force       overwrite an existing mz/fig/ page
--model M     model path [the installed one]
--device D    torch device [auto]
--root --json --toon --pager
```
**Note** for a book of flat scans; where the PDF places its own pictures, `leaf queue` takes them from it.
**Note** **`--all` is a corpus-wide inference sweep over 832 pages, and it draws a bar.** **Unmeasured**: `models/fig-seg/` does not exist yet, so this verb has never run and no honest per-page figure can be given. The zone segmenter, which is the same shape of model on the same rasters, runs ~1 s a page — so expect minutes rather than hours, and put the real number here once it has run. Contrast `train score fig` and `train install fig`, which are seconds: they read `mz/fig/` rather than segmenting, so the figure track predicts to a store first and scores the store afterwards. The zone track scores in memory instead, so that a checkpoint can be measured without touching a store — which is the whole reason `train install zones` is expensive and `train install fig` is not.
**Note** **no exempt skip.** Plates are exempt in the zone track and are exactly where figures live.
**Note** `--force` is required to overwrite, because that file's processing step is the store's only witness to which model wrote it.

---

## apparatus

What the book prints about itself, and the stores that hold it: the Contents, the
Authorities Quoted, the leaves its lists stand on, who told each tale. `toc`, `folio` and
`authority` look something up: each returns candidates a human then reads, none resolves
anything, and no hit is a legitimate outcome. `runs` and `informants` are the gates on two
of the stores.

### apparatus queue LIST PP-NNN [PP-NNN ...]
**Does** deals one printed list to two readers at once: `contents`, `illustrations`, `works` or `alphabet`, on every leaf it stands on. Each gets a copy of the book of their own, holding the scans, the settings and nothing anyone has made of the leaves, which are drawn there under a ruler. Prints the two prompts, for one `apparatus-reader` each.
**Reads** `scans/`, `mz/fig/`, `.claude/skills/read-apparatus/dispatch.md`. **Writes** the copies, `scratch/apparatus-LIST-1/` and `-2/`. Never the book.
**Exit** 1 where the list has been read already, is being read, or a leaf has no raster; 0 otherwise.
```
LIST  contents, illustrations, works, alphabet
--root --json --toon --pager
```
**Note** **every list is read twice, none by sample.** There are few such leaves, and headings, page references and the notation all rest on them.

### apparatus reconcile LIST
**Does** how each reader stands, `read` or `being read` with what its draft still lacks. Once both are sound, brings them home and removes the copies.
**Reads** the copies. **Writes** `review/_apparatus/LIST.json` and `LIST_second.json`, when both are in. **Exit** 0 both in · 1 one is out.
```
LIST  contents, illustrations, works, alphabet
--root --json --toon --pager
```

### apparatus check [LIST]
**Does** the gate on both readings of a list, or of every list read. An error: an entry that lacks a field or has one that is none, a leaf with no entry, a page that is no number or stands out of order with no `misprint` to say it is printed so. A warning: two entries of one title side by side, a figure listed that no leaf has or on a leaf and not listed.
**Reads** `review/_apparatus/`, `scans/`; `gt/fig/`, `llm/fig/`. With `--known`, `edition/toc.json`, `loi.json`, `authorities.json`. **Writes** — **Exit** 0 clean · 1 an error.
```
LIST     contents, illustrations, works, alphabet
--known  set each reading beside what edition/ holds of those leaves already, and gate
         nothing [off]
--root --json --toon --pager
```
**Note** `--known` is how the reader is tried on a book whose lists are known: `queue`, `reconcile`, `check --known`, and never `accept`.

### apparatus accept LIST
**Does** puts a list both readers have read into the store the edition has for it, the first reading with the editor's answers laid over it, at `#llm` (`source.resp`). Where every leaf it stands on is ruled `apparatus`, declares the run that serves them as one document; a list on part of a page of text is stored and not served apart.
**Reads** `review/_apparatus/`, the leaf lists, the store as it is. **Writes** under `--commit`, `edition/toc.json`, `loi.json`, `authorities.json` or `alphabet.json`, `edition/runs.json`, and `LIST_made.json` beside the readings; for the alphabet, what its letters change of the notation, `config/keying.json`, and `config/handle.json` where one has no key.
**Exit** 1 without two sound readings, over a store that is not a model's, or while a letter waits for the editor; 0 otherwise.
```
LIST      contents, illustrations, works, alphabet
--commit  write it; report otherwise [off]
--root --json --toon --pager
```
**Note** **an open question holds nothing**: the first reading stands, marked, until it is answered.
**Note** **run again, it keeps what a person has put into the file since**, a title in English, a link, a remark. What it wrote is kept beside the readings, `LIST_made.json`, so that the two can be told apart; where a person and the readings now say different things of one field it is refused, naming it. A store this command did not make is never written over, whatever its rank.
**Note** the letters are tried whole on a copy of the settings before anything is written: one that could have no key, or that the book would not load with, is refused.
**Note** a misprinted page goes in as it should be, the print beside it in `misprint`.

### apparatus doubts [LIST]
**Does** what is still asked of the editor: every place two readings part, an entry only one has as one question, and the readers' notes. `item` is what `answer` takes: an entry's number in the first reading, or `+N`, its number in the second for one the first lacks.
**Reads** `review/_apparatus/`. **Writes** — **Exit** 0; 2 where a list lacks two sound readings.
```
LIST  contents, illustrations, works, alphabet
--root --json --toon --pager
```

### apparatus answer LIST ITEM
**Does** the editor's word on one of them. With no flag the first reading is right, all of it but what is answered already, or the field named; a `+N` belongs in the list; `notes`, the notes are dealt with. A later answer takes the place of an earlier one. A letter ruled right is that alone, and no word on what the key says of it.
**Reads** `review/_apparatus/`. **Writes** under `--commit`, `review/_apparatus/LIST_answers.json`, which holds which two readings it answers. **Exit** 0; 2 where there is no such entry or field, or the answer is none the field can hold.
```
LIST          contents, illustrations, works, alphabet
--field NAME  which field of the entry
--value TEXT  what it says; names a work is cited by are parted with `; `
--as U+XXXX[+U+XXXX]  which character a letter of the alphabet is, by codepoint, a letter
              and its marks each by itself
--second      the second reader has it right
--gone        there is no such entry
--commit      write it; report otherwise [off]
--root --json --toon --pager
```
**Note** **a human's act and nobody else's.** It takes `accept` to carry it into the store.

### apparatus letters
**Does** every letter the book's key explains, on a page opened in the browser: cut from the scan where it stands, the character each reader proposes at a size to judge it, its codepoints and their names, what that character is to the workspace now, what the key says, and whether the editor has ruled it.
**Reads** `review/_apparatus/`, `scans/`, `config/keying.json`. **Writes** `review/_apparatus/letters.html`. **Exit** 0.
```
--root --json --toon
```
**Note** **which character stands for a letter is the editor's**, one by one, two readers agreeing or not: `apparatus answer alphabet ITEM`, `--as` for another than was proposed. Until all are ruled and `apparatus accept alphabet` has put them in, `reading queue` deals out no page of the book.

### apparatus approve LIST
**Does** the editor's yes to a whole list: takes `source.resp` off its store, so it is a model's no longer.
**Reads** `review/_apparatus/`, the store. **Writes** under `--commit`, the store. **Exit** 1 while anything is asked, or where the store is not what the readings and answers now make; 0 otherwise.
```
LIST      contents, illustrations, works, alphabet
--commit  write it; report otherwise [off]
--root --json --toon --pager
```

### apparatus toc QUERY
**Does** ToC entries whose title matches a heading read off the page (word-set match).
**Reads** `edition/toc.json`. **Writes** — **Exit** 0.
```
--folio N  sort matches near this folio first [unsorted]
--root --json --toon --pager
```

### apparatus folio N
**Does** ToC entries near a *known* folio — for once the printed folio has been read, not a substitute for `toc_window`'s prediction.
**Reads** `edition/toc.json`. **Writes** — **Exit** 0.
```
--span N  folios either side [4]
--root --json --toon --pager
```

### apparatus authority [QUERY...]
**Does** works matching a citation read in the body — siglum, bare name in prose, title, or a string off the printed entry. Every match returned and ranked by which field caught it: sigla outnumber the names they share (`docs/apparatus.md` counts them), so a single answer would be manufactured. A footnote form (`Dall, I, p. 375.`) goes in whole; the lifted volume is echoed on stderr, because a silently rewritten query is an unexplainable miss.
**Several queries pool into one table** with a leading `query` column, and a query that matched nothing gets a row saying so — dropping it would make "no such work" indistinguishable from "I forgot to ask". One query emits exactly what it always did. A page's footnotes name half a dozen works, and asking six times was six turns against a reader's budget. Bare, it lists every record — those printed on folios 3–9 plus the `source.unprinted` ones (`jochelson1905`, and the chapter XXIII footnote bibliography on `3-146`/`3-147`) — which is one small JSON file, not a corpus sweep. The two totals are `docs/apparatus.md`'s, and are the pair most often confused.
**Reads** `edition/authorities.json`. **Writes** — **Exit** 0.
```
--volume V    volume the citation names (II or 2); excludes on contradiction, not absence
--sigla       the resolution table instead: one row per cited_as, so collisions show. Refused with several queries, which the table has no column to distinguish
--key KEY     one record in full, printed blocks included
--unlocated   only works with neither doi nor url — the worklist
--root --json --toon --pager
```

### apparatus runs
**Does** the page-runs the reading view serves as one document instead of a leaf at a time — the printed Contents, List of Illustrations and Authorities Quoted, and each chapter — plus a census of what every leaf outside the transcription tracks was ruled, one row per leaf and per editor's leaf, and everything wrong with the declarations. Six scans of List of Illustrations are one printed list, and serving them as six pages is serving the binding rather than the book. Reports the folio count too: every folio link a run renders goes through the index, and that number says how much of the book the locator can reach at all.
**Reads** `edition/runs.json` and each run's `source`, `edition/toc.json`, `gt/zones/` split lists, `tei/`, `gt/ocr/`, `edition/page-img/`, `scans/`. **Writes** — **Exit** 0 clean / 1 on a declaration that cannot be true.
**Note** **a chapter's span is derived, not declared** (`chapters.py`): from the leaf its `<milestone unit="chapter">` stands on in `tei/` to the leaf before the next chapter's, and to a part's last text leaf for the last chapter in it. A leaf carrying text above the head is in both chapters. It is checked for what can be wrong with a derivation rather than a declaration: an opener missing or found twice (`chapter-no-opener`), which also leaves the chapter before it unended (`chapter-no-end`), an opener out of the ToC's order (`chapter-out-of-order`), a head with the next chapter's straight after it, which leaves it no text (`chapter-no-text`), and a chapter claiming a declared run's leaf or id. An underived chapter's leaves stay served one at a time. A derived chapter is served at its name, `/chapter/xii/religious-ideas`, and by number at `/chapter/xii`, and two headings whose titles no ancestor tells apart share no fragment: both keep their toc id and each is a `fragment-collision` error (`docs/edition.md`).
**Note** the fatal set: a run over a leaf not ruled `apparatus` (`not-apparatus`), a leaf ruled `apparatus` that no run names (`apparatus-not-in-run`), a ref that is no scan, a span that is discontiguous or that two runs both claim, a run that names no leaves (`empty-run`), a `kind` with no renderer, a `toc_id` that names no Contents entry (`unknown-toc-id`) or that two runs claim (`duplicate-toc-id`), an English title or remark in the Contents with a straight apostrophe (`straight-apostrophe`), a span its own store contradicts, a run leaf the store records no entry for (`unwitnessed-leaf`), two pages claiming one folio **at the same rank**, and an editor's leaf that names no page (`leaf-not-a-page`), is for a page still in the tracks or is a different shape from the scan (>0.5% aspect). A folio two witnesses of *different* rank disagree on is a **warning**: rank resolves it, and the disagreement is usually a misread running title worth seeing rather than a fault. So is a number no leaf answers to (`folio-missing`), counted from the first on file: a page nobody has read, or a leaf that is not text and wants `leaf answer --folio`. One roman number on two leaves is a fault only within one run.
**Note** **`apparatus` is checked in both directions, and only one of them used to be.** A run's leaves must be ruled `apparatus` rather than merely be out of the transcription tracks: a plate in a run would render as a list of entries it does not have, and the looser test could not say so, a plate having left the tracks exactly as the Contents did. The other direction is new — the kind promises the leaf's content is held parsed somewhere and the run is what names which store, so a leaf ruled `apparatus` with no run has a promise and no reading behind it, and falls back to a bare scan.
**Note** `leaf_kinds` is the census — one row per `zones.LEAF_KINDS` member and how many leaves carry it. **Measurement, never a gate**, and it is the frame the rest of the report is read in: a run is a span of `apparatus` leaves, so how many of each kind exist is what says whether the runs cover what they should.
**Note** `plates_located` is a **measurement and does not gate**: a plate carries no number on its own leaf, so `figures.by_plate` derives it by matching the printed list's abbreviated caption against the keyed under-figure one. What would be wrong is a plate resolving to two leaves, and that resolves to none by construction — the reading view then prints it plain.
**Note** **three statements of one span, and they are not all checked the same way.** `runs.json`'s `refs` and the store's own `source.refs` must **agree** — both are declarations about the printed section, and a disagreement means one of them is stale. The per-entry `ref` fields are checked in **one direction only: the run demands full presence, and the store may hold more.** Every leaf a run names must carry at least one entry (`unwitnessed-leaf`), because a run declaring a leaf its store says nothing about renders an empty apparatus page and nothing else could report it. An entry naming a leaf **outside** every run is not a fault: Authorities Quoted is an open list, folio 9's asterism admits a work printed anywhere in the book, and the chapter XXIII footnote on `3-146`/`3-147` is a second bibliography of twenty-one numbered works. Gating that direction made the run the store's boundary and forced such a record to drop its `ref` — discarding the leaf it is printed on to satisfy a check about rendering. Nothing is needed to keep it off a leaf: `entries_for` resolves the leaf to a run first and returns `[]` when there is none. A store with no per-entry `ref` **at all** is still reported unrenderable, because `entries_for` has no fallback: a leaf shows what the store says was printed on it, and attributing a whole list to one leaf would be inventing that.
```
--root --json --toon
```

### apparatus informants
**Does** the informant ledger — who each item was taken down from, where and when, one record per printed «Записано отъ …» line — as a census by narrator, and the store's gate.
**Reads** `edition/informants.json`, `edition/toc.json`, `data/pdf_images.json`, the shared `edition/entities/`. **Writes** — **Exit** 0 clean / 1 on a defect.
**Note** the fatal set: a record naming an undeclared narrator, a narrator no record names, a `form`, `where.printed` or `year` that does not occur in the record's `printed` line, an item that is no ToC entry, a ref that is no page of the text, two records at one `on_leaf` position, a `where.entity` the encyclopedia lacks, a `resp` outside `#llm`/`#ed`, and an item declared `unattributed` that has a record. **The parse is held to the line because `printed` is the record**: a field that could drift from the line it was read from would be a second, unchecked witness.
**Note** reported, not fatal: a record printed outside its item's span in the ToC — a misprinted ToC folio, as no. 121's was, or a misplaced item — and an item with neither a record nor an `unattributed` declaration, which is a worklist line.
**Note** a text with no ledger — a monograph has no narrators — reports an empty census and exits 0.
```
--root --json --toon
```

---

## lines

The printed lines of a page: found (`predict` off the scan, `import` out of a PDF's own
text layer), looked at, and repaired where one was missed or misjoined. A line is a box, a
number and a rough reading, and every later answer about the page names it by that number.
Correcting its text is `reading`'s.

Every read names a store — `mz/ocr/` unless `--store gt` says otherwise, since these are
used while the page has only a machine reading — **with the page's fixes on them** (`harness/fixes.py`). A line's
`zone` is derived by containment in the page's zones on every read; the ALTO carries no
label. What writes `gt/` or `llm/` takes `--commit`.

**A fix works wherever the page has got to.** On a page in the text it changes the text's own
file. Before that it is a row over the machine's lines, which any run of `predict` makes
again: the editor's in `gt/lines/PAGE.json`, an agent's in `llm/lines/PAGE.json`, each naming
its line by where it stands and not by number. The editor's go on first. `--by` says whose a
fix is; an agent's is refused on a checked page and on a line the editor has answered for or
fixed. One whose line the machine has since found otherwise is on the page nowhere, and
`gaps` lists it under `unfit`.

**Numbers.** A page's lines are numbered down the page until somebody starts to read it
(`reading claim`, `reading set`, a save in `reading edit`). Then `review/PP-NNN/lines.json`
holds the numbers fast: a line added later takes the next one, and `predict` and `import`
put new text on the same lines but never new lines.

### lines predict [REF ...]
**Does** a raster to text in one pass — baseline segmentation, then recognition — written as **bare lines**: one unlabelled block holding every line in geometric order, `blla`'s own regions discarded and nothing put in their place. `--all` sweeps every page that physically exists and is resumable: the worklist is read off `mz/ocr/`'s own provenance, and a page whose file already records **this recognizer** by sha is skipped without `--force`.
**Reads** `scans/w-figs-blotted/`, the two models, the split marks, `config/zones.json`. A page with no blot is refused. **No zone store**: it reads none and needs none.
**Writes** `mz/ocr/` (derived). **Never `gt/ocr/`.** One `<String CONTENT>` per `TextLine`, the shape `gt/ocr/` has, since a page's text is laid into this store's skeleton.
**Exit** 1 when a page had no blot or could not be read, listed under `failures` with the error and the rest still read; 0 otherwise. A page already read, or ruled no text page, is not a failure.
**Note** the input is the blotted raster, as `zones predict`'s is, so artwork raises no baselines. Nothing is lost to it: the blot fills the *declared* figure box and not a pixel more — the pad was rejected precisely because body text sits hard against an inset figure on pages like `1-283` — so the type survives and only the pictures go. Captions go too and should: they live on their own block in `gt/fig/`. Every line `blla` finds is kept, because a hole in a page is invisible and junk is not; a line the zoning does not cover is `lines gaps`' question, asked of the ink by containment.
**Note** **`lines.join_rows` in a book's `config/zones.json` makes each printed row one line** before it is read, off unless the book sets it. The segmenter ends a line at a wide gap, and *The Eskimo of Siberia* sets a small English gloss under each word: a row of it came out as up to six. A short word it missed altogether (`it`, `is`), which `lines gaps` is blind to between two close rows, is found by its ink and joined too. What stands in the margin joins no row, and a page with more than one column is left alone. The file records the step, with the lines before and after and the words found. Turned on for pages already read, it wants `--force`.
**Note** **the zones used to be baked in.** This pass wrote the keyed zones as labelled ALTO regions, so a line "arrived knowing" whether it sat in a running title or a footnote; that skeleton was then copied, labels included, into `gt/ocr/`. That was a stored copy of a fact whose home is `gt/zones/`, stale on the first re-cut — every consumer had already gone back to geometry for that reason, and `generate` says so in its own words. `harness lines list` still surfaces `zone`, derived by containment on every read; `tools/flatten_ocr.py` took the blocks out of every page written before the rule, and the page shape is one function, `recognize.flatten_page`, applied by this verb and by that script.
**Note** **`--all`'s skip is by sha, not by file.** "A file exists" made a store written by two different recognizers look finished; under this rule such a store *is* the non-empty worklist, and `--force` is what re-reads a page that is already current. The recognizer is found by its step label, since the flatten appended a rule step after it on every pre-rule page.
**Note** **a page somebody has started to read keeps its lines.** Its answers hang on them, so where every line comes out where it was the new text goes in under the old ids and order; where they come out different the old page stays and `kept` says so. With no old page there (a fresh clone) the new one goes in, each line it shares with what is known of the page under its old id. On a page nobody has read the new lines replace the old, and `unfit` counts the fixes that no longer find theirs.
**Note** stock CATMuS reads ~91% of the ASCII and **0% of the transcription inventory**. This store is a witness to line geometry and to English, and to nothing else.
**Note** **a worker never writes to the terminal, and the summary says if it tried.** A `spawn`ed child inherits the parent's fd 2, and rich redirects `stderr` only for Python-level writes *in the parent* — so anything a worker emits lands between two frames of the progress bar, leaving rich's cursor accounting wrong and the count apparently frozen while `mz/ocr/` fills normally. It presented as two faults and was one. Each worker's fd 2 is now `dup2`'d to a file of its own before the models load (`dup2`, not `sys.stderr =`, because scipy, shapely and torch all have C in them), and the pool reads those files when it closes: `stderr_lines` and `stderr_log` in the summary, both empty on a quiet run, and the directory removed when nothing landed in it. Nothing is silenced — an empty capture is what makes a non-empty one worth reading.
**Note** **the recognizer runs under kraken's new polygon extractor, and every page in this store was produced that way.** `models/blla.mlmodel` predates it, so kraken warns "Enforcing use of the new polygon extractor for models trained with old version. Accuracy may be affected." once per worker process. Stated here because it is a property of the pinned model rather than of any page, and filtered in the workers by message — never by category — so the capture stays empty in the ordinary case while the next unseen warning still reaches it. `--jobs 1` raises it in-process, where rich catches it and prints it above the bar.
**Note** the sweep runs **4 workers by default**, not `MAX_WORKERS`: `min(process_cpu_count(), 4)`, then capped by free VRAM at ~1.6 GB a worker. A `--jobs` you type wins outright, including one that will not fit. Measured over 8 pages: 14.16 s/page serial, 5.14 with four processes.
**Note** **several named refs go through the sweep, not a loop over the single-page form** — both models load once, which is most of the cost (~25 s standalone against ~17 s each in one process), and that is the whole reason to name them together. The single-page override travels with them: a named ref means *that page* even where a human ruled it exempt, so a named plate is refused loudly rather than dropped in silence by the command that named it. `--all` is the other case and there the exempt ruling holds.
```
--all            every scan not ruled a leaf that is no text page
--force          re-run over pages already in mz/ocr/ [off] — the file records both
                 models' sha256, the store's only witness to what produced it
--itinerary LST  recognize over a work-list instead of refs or --all
--seg-model PATH baseline segmentation model [models/blla.mlmodel]
--rec-model PATH recognition model [models/catmus-print-fondue-large.mlmodel]
--device DEV     torch device [auto]
--jobs N         worker **processes**; 1 keeps the single-process path [4 at most, capped by cores and free VRAM]
--root --json --toon --pager
```

### lines import [REF ...]
**Does** carries the master PDF's own OCR text layer into `mz/ocr/`, for a text whose PDFs carry a usable one, in `lines predict`'s page shape: one bare block, lines in geometric order, one `<String CONTENT>` per `TextLine`. The layer's fragments are rebuilt into **rows by rule** — fragments whose vertical centres lie within `textlayer.ROW_OVERLAP` of each other's height and whose extents do not overlap are one row — and boxes are the layer's points, less the master's placement origin, times `dpi / 72`. A rotated page is refused. `--all` skips a page ruled exempt; a named ref is imported regardless.
**Reads** `pdfs/` (the part's PDF, page = scan index), the master's placement on that page, `project.json`'s `dpi`, and `scans/` for the alignment.
**Writes** `mz/ocr/` (derived). **Never `gt/ocr/`.** A page already in the store, from either verb, is kept unless `--force`.
**Exit** 1 when a page was refused (no master, a rotated page, no PDF for its part), listed under `refused` and the rest still imported; 0 otherwise. A page already in the store is a skip.
**Note** **`kind: model`, and the PDF is the model.** The glyphs were inferred from a raster by the digitizer's OCR; this verb only carries them. So the file names the PDF as the model, by path and sha256, and the layer's own producer string in `in.text_layer_producer`. Nothing here ranks above a guess: the page reaches `gt/ocr/` through `reading edit` like any other.
**Note** **the boxes are font metrics, not ink.** The layer is set in `GlyphLessFont`, so a box is the engine's word box stretched to a nominal size. A consistently tall or short box is harmless, since zones and the generator place a line by its vertical centre; an offset one is not. Overlay a sample with `reading sheets` before importing a whole text.
**Note** **the boxes are moved vertically onto the scan's ink** (`textlayer.align`), because the layer's own drift against the raster runs to ±100 px by a page's foot on the 1900 *Materials*, though the master is placed exactly. Each full row votes how far its baseline sits from the nearest ink baseline; a line down the page is fitted through the votes, less the font metric's own 25 px drop; and each block of rows between gaps takes that drift, none, or a shift of its own, whichever lands most of its rows on their own line (ink starting and ending where their boxes do), since the layer places some blocks, footnotes most often, apart from the body. Only y moves: text, x and line indices are unchanged. A page whose fit is loose, or whose raster is not the master's size or missing, keeps the layer's geometry. The fit is recorded in `in.align`. Over the 451 text pages, rows sitting on another line's ink fell from 770 to 161.
```
--all      every page in scans/ not ruled exempt
--force    re-import over a page already in mz/ocr/, whatever produced it [off]
--root --json --toon --pager
```

### lines pair [REF ...]
**Does** pairs each master page with its page in a witness copy by the two text layers' words (`witness.PAGE_MIN`, `MARGIN`, `WINDOW`), never by index: copy B of the 1900 *Materials* is cropped differently and scanned two pages twice. A page whose best two candidates lie within `MARGIN` is **named under `ambiguous`, never chosen**, and is settled by the editor in the witness's `map` in `project.json` (`{"1-058": 60}`); a ruled page is taken as given and scored for the record. A page with too few words to pair on is `empty`.
**Reads** `pdfs/` (the master), the witness's PDF, `project.json`'s `witnesses`.
**Writes** `data/witness-b.json` (named for the witness's own id) under `--commit`, with the method and the witness PDF's sha256; `--commit` wants `--all`, since the receipt is the whole pairing.
**Exit** 0 — measurement; an ambiguous or unmatched page is reported, not a failure. 2 for an undeclared witness or a ruling past the PDF's end.
```
--witness ID   the witness's id in project.json (required)
--all          every scan of the text
--commit       write data/witness-b.json [off]
--root --json --toon --pager
```

### lines list [REF ...]
**Does** per-line id, geometry and text, in reading order, empties kept. The text is the last column: with one after it, readers took the table's comma for the line's own. `index` is an identity, not a position.
**Reads** the `--store` store, the page's fixes, both stores' `_ink_exempt.json`.
**Writes** —
**Exit** always 0.
**Note** **`annexed` is the count of ruled bands a human has said this line's box is short of** — a `covered_by` ruling naming this index, non-zero meaning the line is *printed wider than its box*, so key the whole of what the paper prints there. `PAD_X` is sized to carry it: every crop runs past the box far enough to show a strangled folio whole, which is why there is no flag to ask for that and no aim to guess. It is on the line because that is where it is needed: the ruling lives on the band and reads off `lines gaps`, but a reader keys from this table and crops from `sheets`/`zoom`, so the one view that mattered was the one that stayed silent. `1-073` line 1 is 11 px wide and holds `5` where the page prints `51`; its reader recovered the second digit from the under-30px strangulation heuristic alone, while the human ruling saying the same thing sat unread.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--full      include baseline and polygon points [off]
--root --json --toon --pager
```

### lines text [REF ...]
**Does** the page as plain text, one keyed line per line, in reading order with the empties dropped.
**Reads** the `--store` store, the page's fixes, both stores' `_ink_exempt.json`.
**Writes** —
**Exit** always 0.
**Note** **not a table.** Bare newline-separated lines, `corpus state --refs`'s shape and for its reason: the payload is a pipe target and structure is in the way of one. `--json` gives `{ref, lines}` records instead. Several refs print under a `# PP-NNN` heading each; **one ref prints the page and nothing else**, which is the form anything downstream is likeliest to be reading.
**Note** **the empties are dropped here and kept by `lines list`.** An empty record is a *box with nothing keyed in it* — a fact about the segmentation, and the corrector's table is where it belongs. In a dump it is a blank line carrying no information.
**Note** the apparatus lines stay in — a running head, a folio, a signature line is part of what the store holds for that page. `reading context`'s `ocr_lines` is the body-only reading, and it drops them for a reason that does not apply here: that list is the set of `@facs` targets, and this is not.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--root --json --toon --pager
```

### lines numbered REF [REF ...]
**Does** the whole page with each line's ALTO `index` drawn in an added left gutter. The reading pass's first image, and its only one on a page that raises no doubt.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/numbered.png` (derived), or `--out`.
**Exit** always 0; exit 2 for `--out` with more than one ref.
**Note** no `--all`, for `crops`' reason. The label is the **index**, the identity `sheets`, `zoom`, `proposal.json` and `accept` all join on — so the numbers are legitimately not consecutive down the page, and that is the tell `harness/README.md`'s caller invariants describe rather than a fault here. A page composite is delivered to a reader at about 0.64× whatever is sent, whatever its size, which is why `--font` is large and why this rung cannot answer a question about one mark: escalate to `sheets` on the doubted lines, then `zoom`.
```
--store {gt,mz}  which store to read [mz]
--gutter N    px added left of the page for the labels [160]
--font N      label px in the written image [64]
--out PATH    write elsewhere [review/PP-NNN/numbered.png]
--zones {gt,mz}  also bracket that store's zones in a right-hand gutter, each
              labelled with its number and its type's editor key [off]
--root --json --toon --pager
```

### lines crops REF [REF ...]
**Does** one PNG per line.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/crops/` (derived), or `--out`.
**Exit** always 0; exit 2 for `--out` with more than one ref, since one destination cannot hold two pages' images without the second overwriting the first.
**Note** **a line with a `covered_by` ruling is cropped wide**: across the print space, over the ruled span as well as its box, since the ruling says the box does not hold all the line's ink. `reading edit` cuts its crops the same way. Cut from the box alone, `1-363`'s footnote 1 showed the editor three of its nine words. A crop is recut when `gt/lines/_ink_exempt.json` is newer than it.
**Note** **no `--all`, deliberately.** Crops are expensive in time and disk and are written per page by a pass that is working on that page; a corpus form would be a great many bytes nobody asked for. `zones delete` and `reading sheets` carry the same declared absence, and `test_cli_surface.py` holds each by name.
```
--store {gt,mz}  which store to read [mz]
--out PATH  write elsewhere; also suppresses the page.png link [review/PP-NNN/crops]
--root --json --toon --pager
```

### lines blot [REF ...]
**Does** the page with every line box and figure zone painted out, so what remains is uncovered by construction. The visual counterpart to `gaps`. `scans/w-figs-blotted/` is the other recipe: pictures alone, painted white, for the segmenter.
**Reads** the `--store` store, `scans/`, `gt/fig/`; both `_ink_exempt.json` layers under `--exemptions`.
**Writes** `scans/w-blotted/` (derived), or `--out`.
**Exit** always 0; exit 2 for `--out` with more than one ref.
**Note** `--all` skips a page whose blot is already newer than its ALTO, and `--force` repaints it; naming a page always repaints it, since naming it is the request. **The mtime test is honest here in a way `views build w-figs-blotted`'s could not be**: this paints boxes read out of the ALTO, so an ALTO newer than the blot is exactly the change that matters — where a figure ALTO corrected after a `views build w-figs-blotted` leaves a raster whose staleness nothing can see, which is why that verb has no such test at all.
**Note** **`--exemptions` is on by default, because the standard this measures against is a blank leaf.** Accounting for the page's ink is what the recognition stage is *for* — zoning is the first pass at it, this is the last — so a finished page has nothing left that is not a line, a figure or a ruling, and all three are painted. It was off for most of this verb's life on the argument that a bare page answers independently of anybody's judgement, which is true and is why `--no-exemptions` remains; but it argued for the wrong default, since a view whose success condition is "blank except for some things" cannot be read at a glance, and reading it at a glance was the whole point of a picture over a threshold. **Near-blank, not blank**: scanner speckle and the odd printed rule survive, the eye discounts both and a threshold cannot, which is why nothing here scores the leftovers. Ruled bands paint **full width**, which is exactly the reach a ruling has in the check this illustrates — it is a `y` band with no `x` extent, matched on the band's midpoint alone.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--force     repaint pages whose blot is newer than their ALTO [off — only --all skips]
--out PATH  output directory [scans/w-blotted/ — corpus-level, unlike the other image actions]
--exemptions  also paint the bands a human ruled, both layers, so a finished
              page blots near-blank [on]
--no-exemptions  the bare page: lines and figures only, so what remains is
              uncovered by construction and no ruling can hide ink here
--jobs N    worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### lines gaps [REF ...]
**Does** bands of ink no TextLine covers — the dropped-line detector. A band is a place to look, not a verdict.
**Reads** the `--store` store, `scans/`, `gt/fig/`, `gt/zones/`, and both `_ink_exempt.json` layers.
**Writes** —
**Exit** always 0.
**Note** `--all` is the corpus dropped-line sweep, at a raster read per page, over the `--store` store — `mz/ocr/` by default, which is where the lines are while the loop runs. This verb neither gates nor publishes a rate; `reading accept` gates on the bands that look like print.
**Note** each band reports the `zone` containing it, or empty for none, resolved by overlap against `gt/zones/` (or `llm/zones/`, where the text publishes them). A page with no zoning yields no containment and every band reads out-of-zone — the honest degradation, not a gate; it is `lines add` that requires zoning, not this.
**Note** **authority runs downstream only, and `layer` names whichever ruled.** Zoning is the first stage of accounting for the page's ink and recognition is the last — `lines blot` over a finished page should leave a blank leaf — so `gt/lines/_ink_exempt.json` settles any band, in a zone or not, while `gt/zones/_ink_exempt.json` settles only what is already outside every zone. The upstream direction stays shut: one file used to serve both, so a band ruled "scanner smudge" while zoning — a claim about what the *zoning* need not cover — also stopped this check from ever reporting that strip again, and a folio dropped inside a `RunningTitleZone` is what that hid. Routing *both* directions by zone was the opposite error and left bands no editor could reach, since the two checks do not see the same ink: `zones.uncovered_ink` masks coverage by row, this masks by box, so a band beside a zone rather than below it is visible only here. `1-034`'s two were ruled in `lines add` and sat inert with nothing saying so.
**Note** **Flagged, never suppressed** — an exempted band still reports, carrying `exempted`, its `note` and its `layer`, because dropping it would make this the one place a wrong call could hide. Earlier this verb read no ruling at all, and an OCR-side reader re-adjudicated from the raster a band a human had already settled.
**Note** a **corrected** band is the one thing that does drop out, since the box now covers the ink — so a `pages_corrected` table reports each fix with its zone, position, size and whose it is, and an `unfit` one each whose line is gone. Without it a page that has been worked and a page nobody has opened both report nothing, and silence is what this detector exists to break. **The row carries geometry because a count sends the reader hunting**: it reported `corrections: 1` and nothing more, so `1-039`'s reader knew a box existed but not where, and spent half its zooms crossing the page for a line the store could have named — reading the renderer's own index label as printed ink on the way. The zone usually says what it is: a narrow correction in `RunningTitleZone` is a folio.
**Note** **a ruling carries which of two dispositions settled the band, in `reason`.** Without `covered_by` it is `not_type` — the ink is not printing. With it the reason is `covered` and `covered_by` names the line whose box strangled the ink, so the band is not a dropped line because it is not a *separate* line: a clipped folio is the standing case, its box being an identity and an anchor rather than a measurement. One disposition used to carry both claims, and the note people wrote said the opposite of the heading it was filed under — `1-051` still reads "half of undersized folio line" under a ruling meaning "not type". A box that plainly misses its ink can be corrected instead, with `lines box`.
**Note** **`covered_faults` is the half `not_type` could never have.** A ruling that ink is not printing rests on the paper alone and nothing here can weigh it; a ruling that ink is covered by line N names something the store can be asked about, so it is checked — `no_line` where the index is not in the store, `empty_line` where it is there and keys nothing, which means the reading really is missing and the exemption is hiding what it claims to account for. Reported after the bands, never gated, because measurement never gates. What it cannot check is whether N's text is the *right* text; that is a reading, and the strangulation rule in the reader contract covers it.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--jobs N    worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### lines strokes [REF ...]
**Does** lists the lines whose scan shows more dashes, or more stress marks over letters, than their text has. Readers leave both out unseen, since the words read well without them.
**Reads** the page's text (`gt/ocr/`, else `llm/ocr/`), `scans/`, `gt/fig/` or `llm/fig/`, and the text's keying inventory.
**Writes** —
**Exit** always 0.
**Note** by shape alone, so a line is a place to look: a broken letter or a speck is listed too. `near` is where along the line, estimated. Under the table it says how many of the strokes the text does have it saw on the scan, which is how much an empty list is worth.
**Note** stress is looked for only where the inventory has U+0301, a mark over the letter. *The Chukchee* prints `ˊ` beside it, which no shape tells from a speck.
```
--all       every page with text
--jobs N    worker processes; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### lines reread [REF ...]
**Does** reads the text's own lines again with the recognizer trained on them and lists each word it reads otherwise, by `kind`, what a reader misses first: `native` (any difference in a native word), `stress`, `dash`, `stop`, `letter`, `space`, `case`, and `habit`, a pair of letters the model's manifest says it confuses in this print (`habits`). A count of each kind follows, and what was read.
**Reads** the page's text (`gt/ocr/`, else `llm/ocr/`), `scans/w-figs-blotted/`, the model and its manifest and page lists, `review/PP-NNN/proposal.json` for the native words.
**Writes** —
**Exit** 0; 1 where there is no such model.
**Note** a row is a place to look, never a correction: the scan says which is right. `split` is `eval` on a page the model never saw, `train` on one it learnt from, where it may have learnt the text's mistake with the rest.
**Note** a page off a PDF's text layer has its lines fitted to their ink first, as they were for training (`linefit`). `no_outline` counts the lines that could not be, or that lie under another line's box, and were not read; `another_lines_ink` names those read as something else altogether, whose box is a line off.
```
--all             every page with text
--kind {native,stress,dash,stop,letter,space,case,habit}  only this kind [every one]
--rec-model PATH  recognition model [the book's own models/text-rec/, else the workspace's]
--device DEV      torch device [auto]
--jobs N          worker processes; 1 builds no pool [4 at most, capped by cores and free VRAM]
--root --json --toon --pager
```

### lines add PP-NNN
**Does** gives a printed line the segmenter missed a box of its own, off the box `lines gaps` prints. Every store then holds the line, empty, and its text is read like any other's.
**Reads** the page's zones (the editor's, else an agent's, else the machine's), its lines, its fixes. **Writes** a row of the page's fixes, with `--commit`. **Exit** 0; 2 on a box it refuses.
**Note** **a box in no zone is refused, and the refusal names `zones edit`.** Ink no region covers is a defect in the zoning; a line recorded inside no region would leave the region missing. It also keeps the two ink checks disjoint. A box over a line that is there is refused too: `box` moves that one's edges.
**Note** on a checked page the line waits with no text until `reading answer` reads it, which sets it into the page's file.
```
--x0 PX      the line's left edge, in raster coordinates
--x1 PX      the line's right edge
--y0 PX      the line's top edge
--y1 PX      the line's bottom edge
--withdraw   take back the added line whose box this is, if it is not keyed yet
--by WHO     whose fix it is: `ed` or `model:NAME`
--commit     write it, and the review files it moves; report otherwise
--root --json --toon --pager
```

### lines omit PP-NNN
**Does** says why a patch of ink has no line of its own, in `_ink_exempt.json` beside the fixes, so `gaps` stops asking. `--kind ink` is no type at all, a printed rule or a smudge; `--kind keyed --in LINE` is type that line already holds, its box having cut it off; `--kind column` is a column of type on one page deliberately not transcribed: a row in `gt/lines/_ink_exempt.json` with `untranscribed` and the column's `x0`/`x1`, the store's third disposition beside `not_type` and `covered`. `tei generate` sets a `<gap reason="not transcribed" unit="column">` where it stands, and `lines gaps` reports the column's bands with `reason: untranscribed`.
**Reads** the page's lines, both stores' `_ink_exempt.json`. **Writes** `gt/lines/_ink_exempt.json`, or `llm/lines/`'s for an agent, with `--commit`. **Exit** 0; 2 on a ruling it refuses.
**Note** **why a column and not a zone**: a zone is a full-width band, so a `DiscardZone` cannot hold one column of a parallel text. `1-203`'s oath sets its Chukchi beside the Russian and the edition keys only the Russian (the editor, 2026-12-23). The ruling is scoped to its column on both axes, so a line dropped from the keyed column beside it still reports. **Refused on a page in the text while a line with words lies wholly inside the column**: the two records would contradict each other. Before that the reader leaves those lines empty. An empty line there stands, as a `DiscardZone`'s are written empty, and so does one whose box runs on across the gutter, as `1-204`'s margin-numbered lines do to keep their `<lb n>`; `lines box` narrows the rest to their own column.
```
--x0 PX      the patch's left edge, in raster coordinates
--x1 PX      the patch's right edge
--y0 PX      the patch's top edge
--y1 PX      the patch's bottom edge
--kind {column,ink,keyed}  type left untranscribed, no type, or type line --in holds
--in LINE    with --kind keyed, the line that holds it
--by WHO     whose ruling it is: `ed` or `model:NAME`
--note TEXT  what stands there and who ruled it out
--withdraw   remove the ruling whose box this is
--commit     write gt/lines/_ink_exempt.json; report otherwise
--root --json --toon --pager
```

### lines split PP-NNN LINE
**Does** parts one line the segmenter ran across a gutter. The left part keeps the line's identity — its index and `@ID` — with its box cut at `--at`; the right part becomes a line of its own, under a `corr_` id.
**Reads** the page's lines, its review files, `scans/`. **Writes** a row of the page's fixes, or the text's file and the review files where the page is in the text, with `--commit`. **Exit** 0; 2 on a cut it refuses.
**Note** **on a page in the text** its words divide before `--before`, a substring that occurs once in the line and not at its start, normalized to NFD as the store is, so nothing is retyped. The right part stands straight after the left, every key after it moves down one, as `lines move`'s do, and the line's row in `decision.json` (and in `proposal.json`, on an unchecked page) divides with it, each half noting the other by its id. **Before that** both parts start empty; a reading or an answer the line already had is taken out and reported as `dropped`, since it reads neither.
**Note** **the cut must fall on bare paper**: the strip either side of `--at` across the line's height must hold no ink on the scan, or the cut would part a letter. **A printed column rule is not ink here**, and may be cut at: a table's cells stand nearer to it than the strip is wide. A refused cut names the nearest places the line may be cut, or says there is none, so the next aim is a measurement. `1-100`'s colour list is why it exists: four rows boxed as single lines from margin to margin, two entries in each, which no reading order can set apart until they are two lines. A page that reads the left column to its foot first then takes `lines move`.
```
--at X         the x of the cut, in the gutter, in the line's own coordinates
--before TEXT  on a page in the text, where its words divide: the right part starts here
--withdraw     take back the last split of LINE, on a page in no text yet
--by WHO       whose fix it is: `ed` or `model:NAME`
--commit       write it, and the review files it moves; report otherwise
--root --json --toon --pager
```

### lines move PP-NNN LINE
**Does** sets one line straight before or after another. LINE and the anchor are indices as `lines list` shows them, before the move.
**Reads** the page's lines and fixes, the review files. **Writes** a row of the page's fixes, or the text's file and the review files where the page is in the text, with `--commit`. **Exit** 0; 2 on a move it refuses — a line or anchor the page lacks, a line moved against itself, no note, exactly one of `--before`/`--after` not given, or, on a page in the text, a line added since that nobody has read.
**Note** **a page in the text is read in the order its file holds** (`harness/line_order.py`), so there the file is rewritten and the keys of `review/PP-NNN/decision.json`, `proposal.json` and an `_ink_exempt.json`'s `covered_by` move with their lines; the note is kept on the moved line's decision. Before that the order is geometry's and the row is laid over it.
**Note** **the brace is why it exists**: a value centred against a brace of three alternatives is level with the middle one, so geometry reads it between them — `3-171`'s price, `1-359`'s name against two Russian ones, `1-045`'s second line of a braced average. Which line goes where is a reading of the page, and the note is its record.
```
--before LINE  the line it goes straight before  } exactly one
--after LINE   the line it goes straight after   }
--note TEXT    why the page reads it there
--withdraw     take back the last move of LINE, on a page in no text yet
--by WHO       whose fix it is: `ed` or `model:NAME`
--commit       write it, and the review files it moves; report otherwise
--root --json --toon --pager
```

### lines box PP-NNN LINE
**Does** moves edges of one line's box onto its ink: each of `--x0 --x1 --y0 --y1` given replaces that edge, the rest stay. The text is untouched.
**Reads** the page's lines, zones and fixes, `scans/`, the decision. **Writes** a row of the page's fixes, or the text's file and the note on the line's row in `review/PP-NNN/decision.json` where the page is in the text, with `--commit`. **Exit** 0; 2 on a box it refuses.
**Note** **a line's identity is its `@ID` and its place on the page**, and this changes neither. What a new box can break is refused: a centre that moves into another zone, since a line's zone is the band holding its vertical centre and that is the keying's to change (`zones edit`); and an edge that falls on ink, the strip 4 px either side of it across the box, since it would cut a letter. `1-172`'s `25.`, boxed 50 px above its digits, is why it exists. A box a human leaves as it is takes a `covered_by` ruling instead (`lines omit --kind keyed`).
```
--x0 PX      the box's left edge, in raster coordinates [kept]
--x1 PX      the box's right edge [kept]
--y0 PX      the box's top edge [kept]
--y1 PX      the box's bottom edge [kept]
--note TEXT  what the box missed
--withdraw   take back the last box of LINE, on a page in no text yet
--by WHO     whose fix it is: `ed` or `model:NAME`
--commit     write it, and the review files it moves; report otherwise
--root --json --toon --pager
```

---

## zones

Three stores — `gt/zones/` (human, tracked), `llm/zones/` (accepted, unreviewed, tracked), `mz/zones/` (machine, derived) —
and the segmenter trained on the first. There was a view over the pair, `zones/`,
the human file winning; it went with `ocr/`'s, and the editor's store selector is
how a human looks at either.
`save_zones` takes no store argument at all, so writes cannot name anywhere but
`gt/zones/`. The only route from `mz/` to `gt/` is a human in the editor.

The sidecars are `gt/`-only and take no store: the split lists (train, eval, and one
per kind of leaf), `_rule_exempt.json`, `_ink_exempt.json`, `_para_exempt.json`,
`_ink_cache.json`. They record
judgements about *pages*, and there is no such thing as the machine store's
opinion of which pages are held out.

### zones check [REF ...]
**Does** the gate: on the editor's zones where they have saved the page, else on the agent's review of it (`review/PP-NNN/zones.json`). Named pages in full; `--all` sweeps both. A review must name the machine's file, its digests and its band count; each op must name a band or line the page has, carry only its own fields and a non-empty `why`; no two may conflict; a cut must fall on bare paper and a new line on ink no line holds; and the bands it yields must pass the zone errors a saved page is held to (`zones.zone_list_errors`).
**Reads** `gt/zones/`, or `review/PP-NNN/zones.json`, `mz/zones/`, `mz/ocr/` and the page's fixes; or the `--store` store; `config/zones.json`, the `gt/` sidecars, and `scans/` when ink runs.
**Writes** `gt/zones/_ink_cache.json` (derived) when it reads a raster.
**Exit** 1 if any page has errors, or a named one has neither the editor's zones nor a review; **always 0 under `--store mz`**, which is measurement.
**Emits** for reviews: `reviews` (ref, zone_edits, line_edits, notes, errors, labels — the applied labels in order), and where any `errors`, `inherited`, `open`, `unlined`, `called_dirt` (ref, x0, y0, x1, y1, marks: an `omit` that holds two marks or more the size of letters and in no line, to look at; it fails nothing), then the `verdict` row.
**Note** **a review's ops apply in a fixed order, each to the original numbering**: relabel, merge (into the band above, taking its label), split (at a line, the upper part keeping its label, the cut midway between the line and the one before it), absorb (a line in no band, into the band above or below), add (a new band over loose lines or uncovered ink, by the `y0`/`y1` `zones bands` printed), then the line edits (`harness/line_review.py`). Relabel and split on one band is legal; refused are two relabels of a band, a relabel of a merged band, a merge of band 1, two splits at a line or one at a band's first line, a split of a line in no band that no merge spans, and an absorb of a line a band holds.
**Note** **`open`** is printed text the applied bands still leave out: a line in no band, or ink nothing accounts for. It fails nothing here, since a reviewer may have no answer to a blot, and it holds the page from `zones accept`. **`unlined`** is print in a band and in no line.
**Note** **`inherited`** are zone errors the machine's own file already carries. An edit did not introduce them, so they fail nothing; they are the rule's to fix. **A stale review** — the machine's zones or lines are not the ones it was made of — is refused before anything else, since its band numbers name bands it never read.
**Note** **what a review's digests cover** (2026-11-15): `bands_sha256`, each band's label, y-range and lines and the lines no band holds; `lines_sha256`, where each numbered line stands. Neither covers the zones' x. A line fix made since is no staleness: the review is judged over the page as it saw it (`fixes.states`).
**Note** **on a text with a `text_rule` block, ink measured not to be a line is a `mark`, not a warning** (2026-11-15). `zones_rule.mark_reason` sets a band aside when it touches the leaf's top or bottom edge, is shorter than `missing_min_h`, or holds a printed rule; the band stays in `uncovered` with `mark` naming why, the ink cache counts it as `marks`, and the editor draws it faint. It is never `exempted`, which stays a human's ruling in `_ink_exempt.json`. Over the Materials' 169 keyed pages with uncovered ink, 188 of 189 bands were blots, dividers or scan edges.
**Note** **named pages always ink-check, however many.** `--ink` is a sweep economy — ~0.20 s a page against ~1 ms for the file-level checks — and naming two pages must not quietly buy a weaker check than naming one, since this is the only check that can see a *missing* zone. Pooled, `errors`/`warnings`/`uncovered` become counts in the row and each gets its own ref-keyed table; one ref prints the report exactly as it always did.
**Note** **`exempt-holds-zones` is the error behind `exempt => no zones`.** A ruled leaf has no text column, so ruling one clears its `gt/zones/` ALTO and any `mz/zones/` prediction, and the kind in the split lists is the whole record that a human looked. A page still carrying a file predates that rule or arrived by hand; re-saving the ruling in the editor clears it. The `mz/` arm is the one with teeth — a segmenter asked about a leaf finds a column anyway, and 32 predictions that outlived a ruling held 98 zones against 1 in ground truth, several of them paragraphs on blank paper.
**Note** **`--all` sweeps `settled_refs`, not the store census.** A ruled leaf holds no file and is still a page somebody has been through, so a sweep built on the files alone would drop all 115 of them and report less work as more done. `keyed` on the row means settled, which a ruling answers as fully as keying does.
```
--store {gt,mz}  that store alone, and no review [the editor's zones, else the review]
--all            every page a human has settled, keyed zones or a ruled leaf, and every other with a review
--itinerary LST  scope the sweep to a work-list [whole store]
--ink            SWEEP ONLY: read every raster for ink no zone accounts for [off; always on for named pages]
--lines          SINGLE PAGE ONLY: every zone's lines of type [off; costs a second raster decode]
--jobs N         worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### zones edit [REF ...]
**Does** a page's zones and its numbered lines by hand, on 127.0.0.1, with the questions it is asked. **With no page named** it opens on the pages something is asked about (`zones doubts`, a whole-book question included), or, with none, on those nobody has finished. `/` and `?` cycle the store shown (`gt`, `mz`, `llm`, `paras`); a machine page opens as an unsaved proposal.
**Reads** the zone and line stores, `review/PP-NNN/zones.json`, `config/zones.json`, `scans/`.
**Writes** `gt/zones/` on save, and how the page opens (`data/opens.json`, `zones opens`); `gt/lines/` as each line is put right; the answers `zones answer` and `zones settle` write. No `--commit`: the key is the human act.
**Exit** 0; 2 on a page that is not there.
**Note** **saving a page makes all of it the editor's**: its zones, and what an agent did to its lines, so long as it was saved off the agents' view (`llm`). Saved off the machine's own (`mz`), a review not taken in yet is left behind.
**Note** **one thing at a time**: `answer` (`y`) makes the selected zone theirs, or whatever they have changed on the page, and leaves the rest an agent's; on the line track, the selected line. A question about the whole book is answered in the panel, which shows the rule it will write and how many places it changes before it writes.
**Note** **the line track** (`w`): drag a box round a line with no number to add it; click a line, then drag, to give it a new box; `h` parts one at the bare paper nearest the pointer; click a line, or shift-click and shift-drag several, point at another, and `[` or `]` reads them before or after it; `i` says a mark is no type; `x` takes back the last fix under the pointer. Each is saved as it is made, as `lines add`, `box`, `split`, `move` and `omit` would. Splitting a line of a read page divides its words too, so it stays with `lines split`.
**Note** **several refs *are* an itinerary**: the session opens at the first and walks the list, which is the same work-list an `.lst` supplies. One ref is a page to start at, not the only page reachable. `--all` walks the book.
**Note** on the zone track `split_zone` (`h`) splits the zone at the line under the cursor, midway between it and the line above; body text below the cut becomes a paragraph start, any other type keeps its label, and the new zone is left selected. A page with no lines yet is cut at the pointer. `merge_down` (`j`) undoes it.
```
--all            every scan, in order
--itinerary LST  walk this work-list; name no ref to resume at its first unkeyed page
--port N         this editor's door onto the shared server [8732]
--root --json --toon --pager
```

### zones predict [REF ...]
**Does** runs the trained segmenter into `mz/zones/`. Input is always the blotted raster, since that is what the model was trained on.
**Reads** `models/zones-seg/`, `scans/w-figs-blotted/`, the split marks.
**Writes** `mz/zones/` (derived) — never `gt/`.
**Exit** 1 if any page lacked a blot or could not be read, the second listed under `failures` with the error and the rest still predicted; 0 otherwise.
**Note** an exempt mark does not stop a named ref — naming a page is the request — but an existing prediction does, unless `--force`: the mz file's sha256 is the store's only witness to which model wrote it. **Several named refs go through the sweep** so the model loads once, carrying that override with them; without it a named plate would be dropped in silence by the command that named it. Under `--all` the exempt ruling holds, which is what it is for.
**Note** **`--decode` defaults to `dp`, and used to default to `raw`.** On identical weights the three decodes score 61.3%, 80.1% and 90.8% precision, so leaving the argument off was worth more than any retrain has been — in the wrong direction. It cost a corpus sweep: a re-prediction taken with the old default replaced a dp-decoded store with a raw-decoded one, and the ~20% fall in zone count that followed was read as a property of the rasters it had just been run against. Each arm now names its decoder in the file's `processingStepDescription`, so a store can be asked rather than assumed.
```
--all            every page with a blotted raster
--force          re-run over pages that already have a prediction [off]
--itinerary LST  predict over a work-list [every page with a blot, minus the ruled leaves]
--model PATH     the segmentation model [models/zones-seg/zones-seg.safetensors]
--decode {raw,dp} the segmental DP over the page plus the paragraph split, or blob vectorisation [dp]
--device DEV     torch device [auto]
--root --json --toon --pager
```

### zones propose [REF ...]
**Does** derives a page's zones by rule off its text layer's rows (`mz/ocr/`, as `lines import` wrote it) and the scan, for a text calibrated for it. The rule and its measurements are `docs/multitext.md`, "Zoning by rule".
**Reads** `mz/ocr/`, `scans/`, `config/zones.json` (its `text_rule` block), the split marks.
**Writes** `mz/zones/` (derived) under `--commit` — never `gt/`. The file says `kind: rule`, and its inputs carry the rows' digest and every threshold used.
**Exit** always 0: a measurement. 2 when the text's config has no `text_rule` block.
**Emits** `pages` (ref, zones, labels, unzoned, numbers, offset, gutter, flags, skipped) and `unzoned` (ref, index, text, reason): a speck, or a line too wide to be one line. `numbers` counts the margin line numbers taken off lines, `offset` is the row column's left edge less the ink window's, and `gutter` is each parallel-column band as `width@offset-from-centre×lines`. `flags` are the page-level reasons a band may be wrong, hints in the reviewer's page block: `unzoned` (a too-wide line, not a speck), `parallel`, `continued` (a `MainZone-Continued` below the first body band and not under a full-width rule), `fallback` (the ink window fell back), `uncovered` (ink no zone covers that looks like a printed line, at least `missing_min_h` tall, holding no printed rule and clear of the leaf's edge: most often a line the text layer has no row for). The file records them too, empty where none fired.
**Note** **a ruled leaf is skipped even when named**, unlike `predict`: a leaf holds no zone file in either store (`zones check`'s `exempt-holds-zones`), and a rule has no "I mean this page" to excuse. So is a page marked neither train nor eval, and a page whose `mz/ocr/` a recognizer wrote rather than `lines import` — the rule reads a text layer's rows and nothing else.
**Note** **`predict` and `propose` share `mz/zones/`.** Each keeps the other's file unless `--force`, and the skip names the producer it found.
**Note** **two column measures.** Zones span the ink-anchored window `check` holds them to, `ink_pad_left` left of the ink and the part's `window` wide; the indent, centring, margin numbers and the gutter search are read against the rows' own column and the part's `measure`. The rows sit on the ink (median +1 px over 450 pages), so `offset` is the pad, and gates nothing.
```
--all      every page marked train or eval
--commit   write mz/zones/ [off]
--force    replace a page's existing mz/zones/ file, whichever producer wrote it [off]
--root --json --toon --pager
```

### zones heads [REF ...]
**Does** makes one `RunningTitleZone` of the bands over a page's running head, which a segmenter trained on another printer's book calls a heading or cuts in two. The head is known by its words: one of the book's `running_heads`, found in the first rows of the drafted lines, a misread letter or two allowed.
**Reads** `mz/zones/`, `mz/ocr/`, `config/zones.json` (`running_heads`).
**Writes** `mz/zones/` (derived) under `--commit`, this rule named after the producers already there.
**Exit** always 0. 2 when the book lists no `running_heads`.
**Emits** `heads` (`pages`, `changed`, `skipped`) and a row a page changed or skipped: its first two labels before and after.
**Note** **run it after `lines predict` and before `zones queue`.** A page reviewed, or in `llm/zones/` or `gt/zones/`, is left alone, since a review's numbers are to the bands it read.
**Note** a short head (`INTRODUCTION.`) is also a heading, and is taken for a running head only with a page number in its row.
```
--all     every page with a file in mz/zones/
--commit  write mz/zones/ [off]
--root --json --toon --pager
```

### zones bands REF [REF ...]
**Does** one page's `mz/zones/` file as the review pass edits it: the file, its digests (`bands_sha256` and `lines_sha256`, what a verdict names), producer and flags; each band numbered from 1 in `read_zones` order with the line indices whose vertical centre it holds (`lines.line_band`, the rule every reader of a zone label uses); the lines no band holds; the print no line holds; and the declared types with their editor keys and descriptions.
**Reads** `mz/zones/`, `mz/ocr/`, the page's fixes, `scans/`, `config/zones.json`.
**Writes** —
**Exit** 0: a measurement. 2 for a page with no `mz/zones/` or no `mz/ocr/` file.
**Emits** `files`, `bands` (ref, band, label, y0, y1, lines), `unbanded` (ref, index, y0, y1, text) where any, `uncovered` (ref, y0, y1) where any — ink no band, figure or line accounts for, blots and printed rules set aside where the text has a `text_rule` block to measure them by — `unlined` (ref, x0, y0, x1, y1) where any — print in a band and in no line (`lines.missing_print`) — and `types` (label, key, name, description).
**Note** **read off the file, never re-derived**, so it describes exactly the file a verdict names by digest. A hand-edited file is what it prints.
```
--root --json --toon --pager
```

### zones queue [REF ...]
**Does** validates a batch for the zone review pass, writes it to `review/_zones_queue.txt`, and prints **the one prompt every reviewer of the batch gets**, the `claim:begin`/`claim:end` block of `.claude/skills/review-zones/dispatch.md` with the text's root and its conventions laid in: the workspace's `config/zoning.md`, then the text's own. It names no page: each agent takes its own with `zones claim`.
**Reads** `dispatch.md`, `.claude/agents/zones-reviewer.md`, `config/zoning.md`, `mz/zones/`, `mz/ocr/`, `gt/zones/`, `review/`, the split marks.
**Writes** `review/_zones_queue.txt`, and clears `review/_zones_claims/`. Prompt to stdout, everything operational to stderr.
**Exit** 0 with a prompt; 1 when a named page is not a candidate, or `--all` leaves nothing; 2 for refs and `--all` together, or neither.
**Note** refuses a ruled leaf, a page keyed in `gt/zones/` (a human's, so the rule's file under it is nobody's to review), a page with no `mz/zones/` file, a rule file predating the flags (naming `propose --commit --force`; a segmenter's file has none and needs none), and a page already holding a fresh verdict. **Under `--all` a refused page is left out and listed** in `left_out`, since the selection is the tool's; a named page refuses the batch.
**Note** **`--all` is every page with an `mz/zones/` file, flagged or not**: the editor's ruling (2026-11-15) is that a reviewer looks at every page and the rule is confined to measurement, so a flag is a hint in the page's block, never a selection. A 20-page sample of unflagged pages had found edits on 4.
```
--all        every page with an mz/zones/ file, less those refused, which are listed
--note TEXT  a sentence appended to every page block in this batch
--root --json --toon --pager
```

### zones claim
**Does** takes the next unclaimed ref off `review/_zones_queue.txt` and prints that page's block: the ref, its band count, its unbanded lines, its flags, and the `zones bands` command; then what the editor has settled about the whole book since the batch was queued, and the questions still open.
**Reads** every `review/PP-NNN/zones.json`, `review/_zones_queue.txt`, `review/_zones_claims/`, `dispatch.md`, `mz/zones/`, `mz/ocr/`.
**Writes** `review/_zones_claims/PP-NNN`, stamped with the local time.
**Exit** 0 with a block; 1 when the queue is empty or every ref on it is taken.
**Note** the lock is `reading claim`'s, shared through `dispatch.Track` rather than reimplemented. A reviewer claims again after each page, up to its contract's limit.
```
--root --json --toon --pager
```

### zones reconcile REF [REF ...]
**Does** what the batch came back with — each named ref `reviewed`, `CLAIMED, no verdict` (an agent took it and did not come back), or `unclaimed`.
**Reads** `review/_zones_claims/`, `review/PP-NNN/zones.json`.
**Writes** —
**Exit** 0 when every named ref has a verdict; 1 naming those that do not.
**Note** presence only: whether a verdict is sound is `zones check`'s question.
```
--root --json --toon --pager
```

### zones accept [REF ...]
**Does** takes each page as its reviewer left it, at `#llm`: its zones into `llm/zones/`, the editor's single answers in their place, and its line fixes into `llm/lines/`. **Held** instead: a page whose leaf is neither accepted nor saved, whose review is missing, stale or has an error, or with print outside every zone; one the editor saved; a ruled leaf. A question holds nothing.
**Reads** `review/PP-NNN/zones.json` and `zones_answers.json`, `mz/zones/`, `mz/ocr/`, `gt/lines/`, `llm/lines/`, `llm/fig/`, `gt/fig/`, `scans/`, `config/zones.json`. **Writes** under `--commit`, `llm/zones/`, `llm/lines/` and how each page opens (`data/opens.json`, `zones opens`); without it, `review/PP-NNN/reviewed.png` for each page a review changed. Never `gt/zones/`, which the segmenter trains on.
**Exit** 1 when any page is held; 2 for `--commit` without `--by`; 0 otherwise. Under `--all` the rest go in; with refs named, one held page writes nothing.
**Note** **the coordinator looks at every page in `look` before `--commit`**: it is the page as the review would have it, zones and numbers drawn on.
**Note** the same review taken again changes nothing. A page somebody has started to read takes no new line: its numbers are fixed.
```
--all       every page reviewed and not saved by the editor
--by MODEL  whose reviews they are, model:NAME; with --commit
--commit    write them; report otherwise [off]
--root --json --toon --pager
```

### zones twice
**Does** sends a random share of the accepted pages to a second reviewer, who works in a copy of the book holding neither the first review nor what the editor made of the page. `--commit` lays the copy out and prints the reviewers' prompt; run again, it brings the reviews home and removes the copy. The first review stays the page's: where the two part is a question (`zones doubts`).
**Reads** `read_twice` in `project.json` (0.05 unless the book says otherwise), `llm/zones/`, `review/PP-NNN/`. **Writes** under `--commit`, `review/PP-NNN/zones_second.json` and the copy, `scratch/zones/`.
**Emits** `drawn`, `reviewed_twice`, `differ`, `open` and `wrong`, `between` being the 95% interval on a first review the editor changed; then every page drawn and how it stands.
**Exit** always 0: a measurement, and it stops nothing.
**Note** the two are compared by place and by what they make of the text. A paragraph cut into two `Continued` bands is the paragraph it was, and no difference.
**Note** **the rate is a floor**: a mistake both reviewers make is never seen.
```
--commit  lay the copy out, or bring it home [off]
--root --json --toon --pager
```

### zones doubts [REF ...]
**Does** what is still asked of the editor about each page: `held` (why `zones accept` will not take it), `print in no line`, `read twice` (what two reviewers made otherwise: a line, a zone, or the order), `note` (the reviewer's). With `--all`, first the questions asked of the whole book, each once, with its pages and what its places are zoned as for now (`zones settle`).
**Reads** as `zones accept`, and `review/PP-NNN/zones_second.json`. **Writes** —
**Exit** always 0.
**Note** nothing is asked of a page the editor saved, nor where they have answered: an answer about a zone settles a note on a line of it.
```
--all     every page reviewed and not saved
--jobs N  worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### zones settle NAME
**Does** answers a question about the whole book, by its name in `zones doubts`: what the thing is (`--label`), or that it is part of the zone above it (`--above`), with the rule in words (`--rule`). Every place it came up takes the answer, but on a page the editor saved or in a zone they answered for, and so does a page reviewed later; the rule goes into the book's `config/zoning.md`, under "Settled in review". Or, with `--same-as`, says two questions are one.
**Reads** every `review/PP-NNN/zones.json`, and as `zones accept`. **Writes** under `--commit`, `gt/zones/_questions.json`, `config/zoning.md` and the `llm/zones/` file of each place; `--same-as`, `llm/zones/_questions.json`.
**Exit** 2 when nobody has asked it, or the answer is no declared type or has no rule; 0 otherwise.
**Note** without `--commit` it shows the wording and every place, with what each is and becomes: show the editor both first.
**Note** settling it again changes the answer, its rule and its places. Where a place's page is read already, `ruling check` lists what the change unsettles.
```
--label TYPE    what it is
--above         it is part of the zone above it
--rule TEXT     the convention, in words
--same-as NAME  the question this one repeats
--by WHO        with --same-as: model:NAME, or ed
--commit        write it; report otherwise [off]
--root --json --toon --pager
```

### zones answer REF
**Does** the editor's word on one thing, the rest of the page left an agent's: `--zone`, one zone by its number, relabelled, moved or `--gone`; `--line`, a line is right as it stands. **With neither it lists the page's zones with their numbers. With `--zone` and nothing else it is right as it stands.** A line is put right with `lines add`, `split`, `move`, `box` and `omit`, `--by ed`; a smudge the machine numbered, or print outside every zone that is none, is an `omit`.
**Reads** as `zones accept`. **Writes** under `--commit`, `review/PP-NNN/zones_answers.json` and the page's `llm/zones/` file, or `gt/zones/` where the editor saved the page; a line into `gt/lines/`.
**Exit** 2 when the page has no such zone or line, or the answer leaves an overlap or an unknown label; 0 otherwise.
**Note** **a human's act and nobody else's**, and it outlives another review of the page. The page is no part of the segmenter's training set until it is saved whole.
```
--zone N      its number, or 0 for one nobody drew
--line N      the line is right as it stands
--label TYPE  what the zone is
--y0 PX       its top edge
--y1 PX       its bottom edge
--gone        it is part of the zone above it
--notes       the reviewer's notes are dealt with
--commit      write it; report otherwise [off]
--root --json --toon --pager
```

### zones delete REF [REF ...]
**Does** un-keys a page — removes its file and every mark that referred to it, but for `eval`: a page held out stays held out when it is keyed again (`kept`). The one thing the store could not express, `save_zones` refusing an empty save.
**Reads** `gt/zones/` and its sidecars.
**Writes** `gt/zones/` under `--commit`, keeping `.prev` and journalling the act.
**Exit** always 0.
**Note** **no `--all`, and here the absence is a safety property rather than a cost.** "Un-key the whole ground-truth store" must not be one flag away from a command someone types. It deletes authored work.
```
--commit  actually remove [off — previews]
--root --json --toon --pager
```

### zones paragraphs [REF ...]
**Does** audits the paragraph-boundary rule both ways. `false_negative` is a recall figure; `false_positive` is a **worklist, not a precision figure**, since gt cannot arbitrate a rule that corrects it. Then `set_in`: the lines that stand in like a paragraph's first inside a zone or a note where the finished page opens nothing, by the boxes of the lines and no raster (`shortfalls.set_in`).
**Reads** `gt/zones/`, `scans/w-figs-blotted/`, `config/zones.json`, `gt/zones/_para_exempt.json`; for `set_in`, the text and `tei/`.
**Writes** —
**Exit** always 0 — measurement.
**Note** an aggregate, like `train diff zones`.
**Note** **this is the check's only home, and the worklist is meant to empty.** It used to run inside `tei generate` as well, cutting keyed bands and later commenting on them; both put a raster measurement into a file that is downstream of `gt/zones/` and `gt/ocr/`. Every finding it makes is answered *here* — a real one by splitting the band in `zones edit`, which fixes the generated page and the segmenter's training data at once, and the rest by a ruling in `gt/zones/_para_exempt.json`. A ruled start still appears, `kind: ruled` with its note, and is counted by `ruled` rather than `false_positives`: "not a paragraph opening" is not "nothing here", and the six ruled so far run 87-1262 px of indent on 279-1085 px ink runs against a ~1740 px measure, which is a population worth being able to see.
```
--all            every keyed page
--itinerary LST  scope to a work-list [whole corpus]
--jobs N         worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### zones indents [REF ...]
**Does** the lines set in like a paragraph's first that open nothing, the paragraphs that open flush, and the zones that run on from the page before and are set in; also a zone with no line in it, and a paragraph cut in two zones with no picture between. By where each line's box starts beside its neighbours in the zone, and no raster (`zones_indents.faults`). **Run it after a batch of reviews and before `zones accept`**: a reviewer's word that it saw an indent is no evidence.
**Reads** the zones as they stand, or what `review/PP-NNN/zones.json` makes of them; `mz/ocr/`.
**Writes** —
**Exit** always 0 — measurement. Two false alarms in 250 pages of *The Koryak*, both beside a picture and since allowed for (2027-01-01).
```
--all  every page zoned or reviewed
--root --json --toon --pager
```

### zones opens [REF ...]
**Does** measures again what saving a page (`zones edit`) or taking one in (`zones accept`, `zones answer`, `zones settle`) has measured already: for a book whose indent setting or scans have changed. It is how each page's first prose line sits — `indented`, `flush to the measure`, or `no witness` where the first flow band is `MainZone-Other` and none labeled `Continued` follows it (the *Materials* set a tale's teller over the text that runs on) — and sets it beside what the keyed label of the same band asserts (`P` indented, `Continued` flush). Reports the tallies, and a row for every disagreement and every weld (a first line over 1.5× the page's median height, which can hide an indent).
**Reads** the page's zones (`gt/zones/`, else `llm/zones/`), `gt/fig/`, `scans/w-figs-blotted/`, `config/zones.json`.
**Writes** with `--commit`, `data/opens.json` — tracked: each page's value, indent, weld flag and the digest of the `gt/zones` file it was measured against, under a producer recording the method's parameters. `--all` rewrites the page table; named refs are merged into it.
**Exit** always 0 — measurement.
**Note** the seam's ink witness, independent of the label by construction: one reads ink, the other is a human's keying, and neither is derived from the other. On published zones a model set the label off the same indent, so the seam's basis reads `one witness`. A disagreement is either a keying slip or a misreading, and this cannot say which. Lines come from `zones paragraphs`' detector; a leading ink cluster at most 4 px wide and 70 px clear of the next is dropped as a speck.
**Note** **why a receipt rather than a read at generation.** `tei generate` reads no raster — a clone has no `scans/` and must build the same TEI — so the measurement is taken here and written down, and the generator transcribes it. Re-key a page and the digest no longer matches: the generator then writes no witness, and `validate` asks for this to be run again.
```
--all     every keyed page
--jobs N  worker threads; 1 runs serially and builds no pool [cores, capped]
--commit  write the measurements to data/opens.json; report otherwise
--root --json --toon --pager
```

---

## reading

A page's scan becoming its lines of text, in the order the work goes: the batch is dealt
out, a reader looks and looks words up, writes its proposal and checks it, and the reading
is accepted. A store is read as `lines` reads one: `mz/ocr/` unless `--store gt` says otherwise, with the page's fixes on its lines.
`accept` writes a page into `llm/ocr/` and `answer` amends one that is there, both under
`--commit`.

### reading queue [REF ...]
**Does** validates a batch of pages, writes it to the claim queue, and prints the **one prompt every reader of the batch gets** — the block between `<!-- claim:begin -->` and `<!-- claim:end -->` in the text's reading track's `dispatch.md`, the one under `.claude/skills/` whose `<!-- reader: NAME -->` line names the manifest's `reader`. That prompt names no page and carries no substitution: each reader takes its own ref with `reading claim`. All three dispatch verbs (`queue`, `claim`, `reconcile`) take the track from the manifest's `reader`, so a text's batch is never dealt against another pass's contract.
**Reads** `dispatch.md`, `gt/zones/` (and its split lists), `gt/fig/`, `gt/ocr/`, `mz/ocr/`.
**Writes** `review/_queue.txt`, and clears `review/_claims/`. Prompt to stdout as plain text, everything operational to stderr, so a pipe carries the prompt and nothing else.
**Exit** 0 with a prompt; 1 when any page in the batch is not a dispatch candidate, and the message names the remedy.
**Note** **send it unedited and identical to every reader.** Identity of the first turn is what caches: three readers dispatched with `moll-043`/`044`/`045` in their prompts all opened COLD at the same total — the totals matching because three refs of the same byte length cost the same — while a batch of byte-identical prompts shared. A ref in the prompt costs every sibling the whole shared context, however few characters it is, which is why the ref arrives from a tool call instead. **Stagger the first launch about ten seconds** so it writes the context the rest read; `agents usage` reports what that bought as `missed`.

**Run it from the repo root.** The readers start in the dispatcher's working directory, and the contract's relative `--root jesup/…` resolves only from the root; run from anywhere else, it prints a WARNING naming both directories. `reading claim`'s page block gives the root as an absolute path, so a reader is right from its second call onward wherever it started; the warning covers the first. 1-058–062 and 1-396–420 each lost every reader's first call to it.

**Never assemble either text by hand.** It was done twice in one session and the second time five clauses reached the agent that existed nowhere in `dispatch.md`, so the doc described a prompt nobody sent and the run measured something unwritten. Same fault as writing a glyph into a note instead of citing its codepoint.

Every page is checked before any is queued, and its block is rendered and thrown away — a page whose survey raises fails here, where the fix is still a command. Six refusals, five of them `dispatch.md`'s survey made mechanical rather than eyeballed: a ref named twice (one page, two readers, who overwrite each other); no zones in `gt/zones/` or `llm/zones/`; ruled a leaf kind (a human ruled it not a text page, and said which); **`gt/ocr/` already present** — the sharp one, since a reader sent at a keyed page reads the human text through every ALTO verb and its proposal stops being an independent witness, and a named range contains such a page sooner or later (`2-031`–`2-035` contained `2-034`); nothing in `mz/ocr/`, naming `lines predict`; and an `mz/ocr/` file holding no lines, naming `lines add` — `predict` writes the file whether or not the segmenter found a baseline, and `2-100` reached a reader that way.
```
--note TEXT  a sentence appended to the branch paragraph of every page block in
             this batch; per-page notes want separate queue calls
--order      queue nothing: list the unread pages in the order that front-loads the
             lexicon; with no refs, every unread page [off]
--limit N    with --order, only the first N pages [all]
--root --json --toon --pager
```

**`--order`** queues nothing and lists the unread pages in the order that front-loads the lexicon (`harness/reading_order.py`). Each step takes the page whose native forms not yet seen recur most on the other unread pages; every form on a page already in `gt/ocr/` counts as seen. A form is a copy-A token (`mz/ocr/`) outside the apparatus and any `DiscardZone` that the witness would call native, reduced by the lookup's near-miss reduction so the copies' misreadings of one word count once. A checked page's form also makes its `reduce.dropped` variant seen, so `Кэє` on an unread page is not new once `Кэ́lє` is ratified. A word broken across a line end is one form, rejoined and without the compositor’s hyphen.
Reads `mz/ocr/`, `gt/ocr/`, `gt/zones/` and the split marks, `config/keying.json`, `config/handle.json`.
Exit 0: a measurement. Emits `summary` (unread, occurrences, distinct, already_seen — occurrences whose form a checked page holds — and ceiling, the repeats of forms not yet seen, the most any order can pre-see) and `pages` (rank, ref, forms, new, buys — occurrences on the other unread pages of this page's new forms — and cumulative, the share of the ceiling bought so far).
**Note** **re-derived on every call, so the next batch is the next rows after each accepted one**: a page's forms join the seen set, and what was third may no longer buy anything.
**Note** **an order's evidence, never a census.** An inflected form is its own token and a confusion class folds two words together; and a block whose native column is not read (the oath, no. 47, keyed Russian column only) counts as if it were.

### reading brief
**Does** prints what is true of the book for a reader of any of its pages: its own `config/reading.md`; its letters and marks, each with its codepoint and key, and what may never stand for one; which recognizer made its drafts, and which of the book's letters that recognizer cannot write; and the use of each command a reader has.
**Reads** `config/reading.md`, `config/keying.json`, `config/handle.json`, `edition/alphabet.json`, the record in each `mz/ocr/` file, the recognizer's own file, this reference.
**Writes** nothing. Plain text to stdout.
**Exit** 0; 1 where the book has no `config/reading.md`, or no draft that says what made it.
**Note** a Claude reader gets it from `claim`, above its page, so that none can take a page and miss it; a reader of another program has the same text in its system prompt. Nothing in it is about a page, so every reader of a batch gets the same bytes.
```
--root --json --toon --pager
```

### reading claim
**Does** takes the next unclaimed ref off `review/_queue.txt` and prints the book's brief (`reading brief`), where the book has a `config/reading.md`, and under it that page's block — the ref, what the four-store survey found (line and zone counts, and which of the two things a `gaps` band means on this page), this page's own crop geometry, and the forms the pages just before it were adjudicated to hold, from between `<!-- prompt:begin -->` and `<!-- prompt:end -->`. The *Materials* track's block says what copy A's text layer holds instead of what a segmenter found, and offers the same nearby forms.
**Reads** `review/_queue.txt`, `review/_claims/`, `dispatch.md`, the four stores, `gt/ocr/` for the nearby forms.
**Writes** `review/_claims/PP-NNN`, stamped with the local time. Block to stdout as plain text.
**Exit** 0 with a block; 1 when the queue is empty or every ref on it is taken.
**Note** **takes no ref, and that is the point** — the page arrives from a tool result rather than from a prompt that would then differ between siblings. `O_CREAT|O_EXCL` is the whole lock: the kernel decides which of several readers created the marker first, so there is no window between the check and the take. Readers are dispatched simultaneously and cannot see each other, so a lock resting on politeness rests on nothing; eight concurrent claimers over a three-ref queue return three distinct refs.

**A claim is never released.** A reader that dies holding one leaves its page unread and its claim standing, which is the honest state rather than a silent retry — `reconcile` names the ref, and re-queueing it is a decision somebody makes. Exit 1 on an empty queue rather than an empty success: a reader handed silence at exit 0 has been told nothing, and picking a page for itself is exactly what a silence invites.

**The nearby forms are offered as handles, never as text** (`lookup.nearby`). A reader can only look up what it thinks to look up, and this says what the neighbourhood has recently been keyed as so it knows what is worth a `reading lookup`. Reaching for a handle writes `as_typed`, so leaning on the corpus is recorded where a pasted string would be indistinguishable from an independent reading.

**A word the book sets more than one way is shown as both spellings with their counts, and keyed as neither.** Refusing to pick a side is not a reason to conceal that there are two — a reader shown nothing reads its own page as though the word were settled. No row of such a bucket carries a key, so the block still cannot resolve an ambiguity, and the cap is per bucket rather than per row because half a contested pair read as a lone form is worse than showing none of it. What the list is *for* is standing text and lives in the agent body, not here — the block carries only the list.
```
--page-only  leave out the brief, for a reader that has it already [off]
--root --json --toon --pager
```

### reading reconcile REF [REF ...]
**Does** what the batch came back with — each named ref `keyed` (a proposal exists), `CLAIMED, no proposal` (a reader took it and did not come back), or `unclaimed` (nobody took it).
**Reads** `review/_claims/`, `review/PP-NNN/proposal.json`.
**Writes** nothing.
**Exit** 0 when every named ref is keyed; 1 naming those that produced nothing.
**Note** three states rather than two, because "no proposal" has two causes at scale and they want different answers: the queue outran the readers (or they were never sent), against a reader that died or ran out of turns. Only the second is worth chasing, and the claim stamp is there for that question alone. A page dealt twice or not at all is a *valid* ref and fails silently everywhere else.
```
--root --json --toon --pager
```

### reading sync
**Does** refills the transcluded blocks of every dispatched reader from the files they name, so the copy in its system prompt agrees with the source. Only the groundtruth-reader has any today. Bare form reports which blocks have drifted and writes nothing.
**Reads** `.claude/agents/groundtruth-reader.md` and each `<!-- transclude: SRC -->` it names. **Writes** `.claude/agents/groundtruth-reader.md`, under `--commit`. **Exit** always 0; 2 if a transcluded source does not exist.
```
--commit     actually rewrite the agent file — bare form only reports which
             sources its blocks have drifted from
--root --json --toon --pager
```
**Emits** one `transclusions` row per dispatched reader: the agent file, the count of `stale` blocks, the `sources` they came from, and whether this run wrote.
**Note** **the reader's contract has to be in its system prompt, and `keying_spec.md` has to stay one file.** The spec binds the human keying track too, so it cannot move into an agent definition; but a `Read` of it costs ~15k tokens per reader per page, behind the turn that varies, where nothing can share it. So it is copied in mechanically and `test_transclusion.py` fails when the checked-in copy and its source disagree — two copies with a gate between them, which is what this repo already does for `VERBS.md` and the click tree. What it forbids is two copies with a *comment* between them.
**Note** **`reading queue` syncs too, and this verb exists because that is the wrong moment.** A spec edit made between batches leaves the agent file stale until the next dispatch, so the gate fails on a commit that has nothing to do with dispatching and the fix is a command whose other effect is to deal out a queue. `queue` keeps its write regardless: a batch dispatched from a stale contract is exactly the failure the gate exists to prevent, and there is nobody to ask at that point.

### reading context REF
**Does** the whole per-page contract — everything about the page that is *not* in the page itself, which is `tei/` — and what `tei validate` checks the page against.
**Reads** `tei/`, `gt/ocr/`, `gt/zones/`, `gt/fig/`, `edition/toc.json`. **`gt/ocr/`**, or `llm/ocr/` where the text publishes its unreviewed reading, and never `mz/ocr/`: a machine reading would arrive with nothing in the payload saying so.
**Writes** —
**Exit** always 0.
**Note** **`generated` is the page's path in `tei/`, and no copy of its text rides beside it**: a second copy of the text beside the file built from it is the two-witnesses-that-are-one hazard (`docs/decisions.md`, "Collation moved behind ground truth").
**Note** **`tier1_terms` rows carry a `key` as well as an `index`, and they address different things.** The `index` names a token on *this* page; the `key` names the form anywhere, and `{key}` is what a ruling, a note or an alias takes for it (`harness/names.py`). A word the book spells two ways has a key for each spelling. An empty cell means the form has no key, and is typed exactly as printed.
**Note** **`page_ref` and `root` are the validator's.** `validate` builds its own context and reads exactly these two back: `root` for the full ToC id set (300-odd ids nobody would put in a prompt), and `page_ref` to re-read `tier1_terms` **from the store** rather than from this dict — which is what keeps the `#gt` provenance check a second witness instead of the same one twice.
**Note** `running_title` is the page's own statement of what page it is — `{text, folio, folio_from, bracketed, lines}` — and it is the **second witness** to `expected_folio`, which is a prediction from the preceding transcribed page and knows nothing about this one. The two disagreeing is the signal. The folio is looked for in the head line, then in a bracketed number at the foot of a chapter opening (`QuireMarksZone`), then in the old vocabulary's `NumberingZone`; `folio_from` says which answered. Nothing is repaired: a number that does not parse cleanly leaves `folio` null and stays in `text`, on the same "null means go and look" contract `expected_folio` keeps.
**Note** **`toc_window_folio` names which witness centred the window**, `{folio, witness}` over `expected_folio` / `running_title` / `none`. `toc_window` filters ToC entries by distance from the folio. `expected_folio` centres it, a prediction from the preceding page in `tei/`; where that is null, as it is wherever the chain breaks, the page's own running title does — the page saying what page it is. **`expected_folio` is deliberately not filled from it**: that is the prediction, and writing this page's folio into it would manufacture the second witness and leave `<pb>` checked against itself. `witness` is what separates an empty window meaning "nothing near this folio" from one meaning "no folio to be near".
**Note** `figures_on_page` is `{n, caption}` — one record per **printed figure**, `n` being the number the caption itself prints, which `validate` holds a page's `<figure n>` against. One per figure and not per box, because **the zone count is not the figure count in either direction** — `1-207` sets fig. 87 *a, b, c* in two boxes with `a` and `b` sharing one, and several boxes routinely tile one irregularly-shaped figure. `n` is null where the caption prints no number and where a figure has no caption at all (`3-006`, `3-007`); neither is an error and neither is referenced from the text.
**Note** `tier1_terms` is `{index, line, text}` — the Tier-1 tokens on this page a human has already keyed, from `gt/ocr/` and never from `mz/`, each wrapped in place by `tei generate`. What counts as Tier-1 here is `detectors.NON_ENGLISH_HITS` (an inventory glyph or a straight apostrophe), not the inventory alone, which omits U+0027 — the spirant and pause mark, one keystroke from the U+2019 in `lookalikes`. The list is a **floor**: an unmarked ASCII inventory member (`c`, `s`, `j`, `x`) is undetectable and gets no handle, which costs little for a structural reason — what makes a token undetectable is having no marks, and what makes it dangerous to retype is having marks. One token per handle.
**Note** `ocr_lines` is `{index, text}`, and **`index` is what `@facs` cites**. It carried the ALTO `@ID` as `line_id`, a currency no harness verb accepts: `reading zoom` has always taken the index, so acting on a citation meant translating it by hand first. Neither form resolves as a TEI URI today — there is no `<facsimile>` in the corpus — so nothing conformant was given up.
**Note** the three zones that can carry a folio (`context.APPARATUS_ZONES`) leave `ocr_lines`, and `tei generate` drops them from the body — they arrive as `running_title` and as `<pb n>` instead, so the information is restructured rather than discarded. Out of `ocr_lines` for a sharper reason than the body's: that list is the set of `@facs` pointer targets, and a running head, a folio or a signature line is never in the TEI body, so citing one would be a mistake by construction. A **caption** line leaves the body only, since it stays citable. The same filter still scopes `detector_flags`, which is what keeps a hit on a running head out of a payload whose body will never contain one.
**Note** **singular.** The payload is one page's whole contract, and every reader of it reads one page.
```
--root --json --toon --pager
```

### reading sheets PP-NNN [LINES ...]
**Does** labelled contact sheets, index in the margin, nothing downscaled. Emits the sheet/lines map, not the line table.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/sheets/` (derived), or `--out`.
**Exit** always 0; exit 2 for a second ref, or `--out` with more than one ref.
**Note** no `--all`, for `crops`' reason. **The line selection is the argument, not a flag**: `reading sheets 1-048 7,20,22-26` or `reading sheets 1-048 7 20 22-26`, the whole page if none is named. It was `--only`, which read as a filter over a default of "the whole page" when the whole page is the thing nobody wants, and which invited the plural positional beside it — where the same indices name unrelated lines on the next page, since a line index is an *identity* and not a position. One ref, then the lines on it. A second token spelled like a canonical ref (`1-049`) is refused rather than read as the range 1–49. Sheets are named for the lines on them (`lines-11-14.png`), so two selections over one page cannot overwrite each other and an overlapping one reuses what it agrees with.
```
--store {gt,mz}  which store to read [mz]
--per-sheet N lines per sheet, upper bound only [40]
--height N    max sheet height in px [1960 — the tallest a ~1900px-wide sheet can
              be and still fit the 4784-visual-token ceiling without being
              resampled on delivery]
--out PATH    write elsewhere [review/PP-NNN/sheets]
--root --json --toon --pager
```

### reading zoom PP-NNN [PLACES ...]
**Does** magnified lines — overlapping strips at an integer scale, packed into as few sheets as the height budget allows.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/zoom/` (derived), or `--out`.
**Exit** always 0; exit 2 for a second ref, for `--out` with more than one ref, for `--zoom` other than 2 or 4, for a missing `--reason`, and where every place named is a line in an apparatus zone or a `DiscardZone`: with others beside them, those are left out, said on stderr, and the rest is cut, which is not transcribed.

**A line in `FOLIO_ZONES` may not be zoomed at all.** The running title, the folio and a signature mark are plain type in a labelled zone, and nothing a crop says about them was not already legible on `lines numbered` — every other zoom on a page is a question about a letterform and this one never is. It has still been the pass's steadiest drain: four pages across two batches spent **42,620 tokens** hunting a folio at the ceiling (`1-051` 13,140 · `1-045` 11,261 · `1-054` 10,505 · `1-047` 7,714), one of them because a crop cut the number in half. The brief has told readers not to since the second batch and they kept doing it, which is the difference between a rule and a suggestion. **Zone-scoped, not line-scoped**: which of the three zones a page's folio landed in is exactly what a reader cannot know in advance, so a rule keyed to "line 1" would miss the pages where it is not. One such place among others is left out, and said so; it used to refuse the whole call, which cost 26 of 45 readers of *The Koryak* their first zoom. It does **not** claim to prevent a misread folio: `1-063` keyed `141` for a folio reading `41` without zooming at all.
**Note** no `--all`. **The places are the argument**: `reading zoom 1-048 11@70 13@40 23@60` is one ref then the places on it, comma- or space-separated. It was `--only`, and a flag invited the plural positional beside it, where the same indices name unrelated lines on the next page — a line index is an *identity*, not a position. A second token spelled like a canonical ref is refused rather than read as a line range.

**`--zoom` offers two steps, not a range, and the first call on a page reports what each one costs there.** It reported on *every* call until the arithmetic moved into the claim block: at 600–2,000 tokens of stderr apiece that was, measured over eight readings, the largest avoidable line item after the fixed contract. What still prints per call is what is about that call — a span narrower than one crop, and the ceiling warning at 4×. A ceiling alone left 1 and 3 legal and readers used them as places to hesitate; measured over one six-page batch, **236 crops were taken and not one was at the default 2×** — every call overrode it, 226 to 4× and 10 to 3×. Two of those pages were never finished: their readers spent 80 turns at two turns a crop (issue, then read the image) and had none left to write with. So the middle rungs are gone, and what replaces the prose is arithmetic from the page's own median line: at 2× one crop returns ~38% of a line and four fit a sheet; at 4×, ~19% and two. A whole line is 3 strips at 2× and 7 across two sheets at 4×.

**`--reason` is required, and it is required of a model rather than of a person.** Nothing about any single crop in that batch looked wasteful; the waste was only visible as a count, after the page had failed. A reason makes the sequence legible in `agents transcript` — where re-aiming a miss reads differently from asking the same question louder — and asks the caller to have a question before it has an image.

**`--zoom` is capped at 4 by the parser, not by prose.** At 300 dpi a character stands about 30 px, so at 4× every ink pixel is already a 4×4 block and there is no source detail left: what a higher number returns is the resampler's opinion, not the paper's. That was a rule in the pass doc for months and was broken anyway — `2-245` spent ten calls at 6× on a shape question, and the first reader dispatched under `queue`/`claim` went to 6× nine times and settled a laryngeal identity on one of them. A confident answer at a magnification carrying no more information than the one below it is worse than an unresolved one, because nothing downstream re-opens it. A doubt that survives 4× **is** the finding: put it in `note`.

**A span is widened, never obeyed literally, and that is deliberate.** A strip is a fixed `window` of source pixels and the sheet is padded to `--client-w` regardless, so a span narrower than one strip renders inside white space you have already paid for. It is therefore expanded symmetrically to fill the window — sliding rather than shrinking at a line edge — and then both edges snap outward to the nearest blank pixel column, bounded, so **no glyph is ever cut**. The rendered span, not the requested one, is what the label and filename record: two requests that widen onto the same region are one picture and must share one file.

This exists because clipping does not cost a bad image, it costs a *re-call*. `2-134` took ten zoom invocations, most of them the same doubt re-aimed after the previous span cut the word in half. Widening absorbs a few points of aiming error for free; it cannot absorb twenty, and a doubt that needs *locating* rather than resolving belongs at `reading sheets`.

**`@P` names one point and is the form to reach for; `@LO-HI` names a range.** A range asks for two numbers about a word whose extent the caller cannot see yet, and the second number is the one that goes wrong: a span too narrow is widened to the window anyway, and a span off-centre misses and costs a re-call. `1-041`'s reader spent three crops framing one word — `23@45-65`, then `23@70-90`, then `23@60-75` — where `23@60` is one. A point asks only where the word *is*, which is the part a reader can actually see from a composite, and the window is a fixed width of source pixels regardless. A range narrower than one crop is reported back as such, with the figure it was widened to.

**The edges are exact, and that retires the guess entirely for the two commonest doubts.** A span is slid rather than shrunk at a line boundary, so `N@0` is the head of the line and `N@100` its tail *whatever the line's length* — no estimate, no re-aim. A footnote reference marker is `@100`; its opener at the foot of the page, and a folio set hard against the left margin, are `@0`. These are the positions the pass returns to on nearly every page, and until they were written down readers were arriving at them by trial: `1-039`'s folio took five crops, four of them margin-widened, on a line whose number sits at one end of a 62px box.

**`@LO-HI` names a percentage of the line's width, and it is where the saving at this rung is.** A doubt is about a mark, not a line, and a mark is a few percent of a full measure — `3-063`'s footnote openers sat in the first characters of their lines, so `42-43` rendered four strips apiece of which three bore on nothing, where `42-43@0-25` renders one each. Percentages, not pixels: the caller is reading a report, not measuring a raster, and a pixel span would demand a measurement nobody has taken. **One line may be named at several places and renders one crop each** — `1@0 1@100` is a line's two ends, one call. That was refused for a while on the ground that unioning two spans returns the whole-line hull, which is true of a union and was the wrong conclusion: two places are two pictures, nothing is merged, and three readers in one batch each typed exactly this and were told to pick one and come back. A whole-line request absorbs the places on that line, since it already contains them. `reading sheets` refuses a span outright — it shows whole lines and has nowhere to honour one.

Each sheet is named for the lines it holds and the settings that drew them — `zoom2-26-27.png` is lines 26–27 at `--zoom 2`, `s` marks `--smooth`, and a line whose strips straddle two sheets takes a `-b` suffix. **Two selections over one page therefore cannot overwrite each other**, and an overlapping selection reuses the sheet it already agrees with. They could: sheets were numbered `-001` upward per call, so a second selection replaced the first's images while the first's returned index went on naming them — three parallel calls yielded one call's pictures and three reports of them. Finer overrides (`--window`, `--overlap`, `--client-w`, `--height`) are *not* in the name and do reuse it.

**A text with a glyph key gets it under every sheet** (`reading key`), at the sheet's own scale and inside `--height`, which is why the capacity line counts it. At 2× that is the key's `default` sets, one row; at 4× nothing unless `--key` names a set, since each set is then a row to itself. The key is what made the 4× warning's "not a comparison" too broad: the rule is against comparing one unsettled glyph with another, and a ratified print of the letter is not one.
```
--store {gt,mz}  which store to read [mz]
--reason TEXT why this crop, in a few words (required)
--zoom {2,4}  display px per source px, as delivered [2]
--window N    source px per strip [derived from --zoom; overriding upward breaks the scale]
--client-w N  px the reading client shows per image [1450]
--overlap N   px shared by consecutive strips [60]
--height N    max sheet height in px [1600]
--smooth      Lanczos instead of nearest-neighbour [off]
--out PATH    write elsewhere [review/PP-NNN/zoom]
--key ID[,ID]  glyph-key sets under each sheet [the key's default at 2x; none at 4x]
--root --json --toon --pager
```

### reading key
**Does** renders the text's glyph key, `config/glyph_key.json` — the cells `reading zoom` hangs under its sheets, each cut from a ratified line — drafts included and marked; or, with `--ruler`, one ratified line with ticks in ALTO coordinates, to read a cell's `x` off.
**Reads** `config/glyph_key.json` (the text's, else its workspace's, whole), `gt/ocr/`, `scans/`.
**Writes** into `review/_key/` (derived) the key as `key2.png` or `key4.png`, or a ruler as `ruler-` plus the ref and line; or `--out`.
**Exit** 0; exit 2 for a missing or malformed key, an unknown `--set`, or a cell the ratified line does not bear out — the glyph absent from its gt text, the line missing, or `x` outside its box.

**A cell is an example only once the editor has ruled it.** Each carries `ruled`, the editor's approval of that crop as that letter; a cell without one is a draft, shown here marked and attached to no zoom sheet. The loader checks that the letter is on the ratified line, which it can; whether the crop holds *that* occurrence of it is what only a look at this render settles, and that look is the ruling. Cells are aligned on each line's baseline, measured off the whole line's ink, since a text-layer box's bottom is the font's and not the print's. **No `--all` and no ref**: the key is one per text.
```
--zoom {2,4}  display px per source px, as `reading zoom` delivers [2]
--set ID      only this set; repeatable [every set]
--ruler REF N  gt line N of REF with ALTO-coordinate ticks, instead of the key
--out PATH    write elsewhere [review/_key/]
--root --json --toon --pager
```

### reading calls REF [REF ...]
**Does** every image the page's reading has opened, in order, each zoom with its stated reason — plus the counts that make a raw total mean something.
**Reads** `review/PP-NNN/calls.jsonl`, appended by `numbered`, `sheets`, `crops`, `zoom`, `check` and `blind` as they run.
**Writes** nothing; under `--redraw`, `review/PP-NNN/redrawn/` (derived).
**Exit** always 0. Reports; never gates.
**Note** **the tally cannot come from the reader, which is the whole reason this exists.** Every report in the batch that prompted it understated its own image ladder by two to five times, and none of them was lying: a report is written once the answer is known, and by then the search that produced it no longer feels like a search. `1-039`'s said the folio needed "no zoom beyond confirming the digit shapes" over a directory holding five crops of it, four margin-widened, two at 4×; `1-043`'s said "roughly 14 targeted zoom calls" over 32. A reason typed at the moment of the call survives that — a count recalled at the end does not.
**Note** `repeats` is the figure to read first, because a crop total alone is not interpretable: seven crops over seven lines is a careful page, seven over two is a reader that could not frame what it wanted. It counts calls naming a line an earlier call already named — the re-aim signature. `no_reason` should be 0, since `--reason` is required; a non-zero one means the ledger predates the flag.
**Note** **the log is tracked and the images are not.** They go once the page is accepted, and `--redraw` makes one again: the log keeps each crop's rectangle on the raster, the scale and the glyph key, so the picture is the one the reader was shown, whatever the line boxes have done since. A call from before the rectangles were kept (2026-12) is drawn off today's lines and says `exact` false. Append-only: a ledger the measured party can edit is not a ledger.
**Note** `--all` emits the per-page counts and **not** the series, which is the view that shows one reader as an outlier rather than as a number; pooling every call of every page into one table buries that in a few thousand rows. Name a ref to get its series.
```
--all         every page that has a ledger, counts only [omit: the refs named]
--redraw N[,N…]|all  draw these calls again, by their `n` in the log [none]
--root --json --toon --pager
```

### reading lookup QUERY...
**Does** finds a native form the book has by a typeable key and shows the lines it was printed on, so a form's sense is readable without opening the page — `Kuluˊči` alone is a string, "south of Kuluˊči Bay" is a place. The key is what a reader writes in braces for `reading set` to expand. Match is a substring of the key, the fold, the form, or the key's bare reduction, so `kulu` reaches it. A non-ASCII query is matched as its key too (`marks.handle_key`), so the form as the book prints it reaches it as well. An agent is shown only the start of an answer over about 30 KB: where one is cut, ask again with half the words, or `--context 0`.
**Note** **a miss is a fact about the query before it is one about the corpus**, and two shapes produced silent wrong negatives. The printed form matched nothing, because the bare reduction drops a small cap whole (`Taˊn˙ñɪn` → `tannn`) while its key spells the letter `i_` and keeps the `i` — the corpus's commonest glyph, parting the two sides the reduction exists to align. And a hyphenated compound the corpus holds only as its elements returned nothing with every element ratified; the elements are now retried **after** the whole misses, and `split` names them, so a widened search says so rather than answering a question nobody asked. `3-125` hand-keyed `Taˊn˙ñɪn` against ten occurrences on six pages for the first reason, and generalized the one miss across four lines. The floor line still holds on top of both: a form carrying no inventory glyph is invisible here whatever the query.
**Note** **per query, then merged.** Each query runs the whole cascade — whole, its elements, a near spelling — on its own, so one query’s exact hit hides no other query’s near match (it did, 1-386). A hyphened query is also asked without its hyphens, and what that adds is `near`: a word the compositor broke across a line end reaches a reader rejoined (`А́й-ђынто`) where the corpus sets it mid-line without one, and a real compound looks the same.
**Note** **a near spelling, last of all.** Once neither the query nor its compound's parts match, the query is compared through the near-miss check's reduction (marks dropped, the text's confusion classes folded: `config/handle.json` `reduce`), because the copies misread exactly the letters a reader looks a form up for: `Нардынен` finds `Ӈа́рђынен`. Every such row carries `near: true` and says to look at the scan before typing its key. A query reduced to four letters or more matches as a substring; one of three matches only a form with some of `reduce.dropped`'s letters taken out (`marks.dropped_reductions`, every subset), whole — a layer that drops the tall l reads `Кэє` for `Кэ́lє`, or `Lýмны` for `Lѵ́мӈыl` with the capital kept, and no confusion class can merge a letter that is not there.
**Reads** `gt/ocr/`, `llm/ocr/`, every page's `review/PP-NNN/proposal.json`, `review/_queue.txt`, `config/marks.json`, `config/handle.json` (the text's, else its workspace's). **Writes** — **Exit** 0.
**Note** **the key table is the text's**, `config/handle.json`, read whole. Both jesup tables are one-to-one: no two forms share a key and every key decodes to one form (`marks.form_from_key`, which validates and never expands). The workspace's is *The Chukchee*'s — the ASCII letters, `-` and `!` through, one marker per mark (`keying_spec.md` §2.15). The 1900 *Materials*' gives Cyrillic letters an ASCII letter, or one with `_1`–`_3`, the Latin letters `_0`, the marks one character each, so `Ајӈан̀ва́т` is `Ajn_1an.va't`. Under the *Materials*' `stem_boundary` a form is its stem (`Ајӈан̀ва́т’омъ` → `Ајӈан̀ва́т`), and a line's `native` list selects forms no glyph marks; `scope` says so in `floor`, and counts in `native_unmatched` the listed forms no restored line spells.
**Note** **every page read is searched, confirmed or not**, and each form says how many of its sightings are `confirmed`, on a page in `gt/ocr/`. A form with none is a hint: the scan still decides. An unconfirmed spelling never contests a confirmed one, and gets no key where the word has one. The batch being read stays out, since two of its readers who make up the same word are no witness to each other, and so does the page `--for` names.
```
QUERY...       any substring; several are an OR, and one call is one index
               build — a page's whole unglossed vocabulary belongs in it
--min-pages N  withhold the key from a word attested on fewer pages than this.
               Counted per fold, so it can never hide a conflict [1] — a hapax
               still gets a key
--context N    lines of surrounding text per matched form [2]
--for PP-NNN   append the queries and every form they reached (form, key, near,
               why) to review/PP-NNN/lookups.jsonl [none]. The readers' guard
               refuses a lookup without it
--root --json --toon --pager
```
**Note** **a lookup is recorded on the page it was for.** `counterpart` always logged what it showed; this logged nothing, so a reader's "the lookup found no key" could be neither checked nor disproved (three readers said it in one batch, 2026-11-16). `--for` is the record, and the guard makes it the only way a reader can call the verb.
**Emits** `scope` (the queries, the floor, `forms_indexed`, the standing `floor` caveat, how many forms could not be keyed, and `native_unmatched`), `matches` (one row per form: `key`, `form`, `count`, `confirmed`, `pages`, `refs`, `ambiguous`, `why`), and `context`.
**Note** **the key is marked ASCII and deliberately not pretty** — `Kuluˊči` is `Kulu'c^i`, `Kavraˊlɪt` is `Kavra'li_t`. A plain-ASCII key would spell the second `kavralit` and teach an `i` that is not there, to a reader who will key it from memory on a later page: `fold` collapses exactly the axes this pass gets wrong most often, dropped U+0323 being the largest single correction class and `i`/`ɪ`/`I` the largest family. So every character the table does not pass through leaves a visible marker, one per glyph, and the key cannot be read back as a spelling. Case passes through — it is legible at any zoom, unlike the dot-below, and lowercasing collided on 11 of the 499 forms.
**Note** **a word the book spells more than one way yields no key at all**, and a ruling in `rulings/as_printed` does not restore it. That ruling says the ambiguity is *real* — the book setting one word two ways rather than a keyer slipping — which is the strongest possible reason to refuse to pick a side. `Čeˊwɪn` (1-042) and `Čeˊwin` (1-052) are the live instance, and 1-042's reader flagged the disagreement rather than harmonizing to the older page's ground truth; a lookup answering with one spelling is a machine for erasing that.
**Note** **the floor counts pages per fold, over all a word's spellings together, and ambiguity is judged before it applies.** Per-form would delete that same instance rather than refuse it — one page each, both below the default — so a floor could hide a conflict. It may withhold a handle from a form the corpus barely attests; it may never do the other thing.
**Note** the `floor` row is printed on every run because **an empty result is not a corpus-wide negative**: selection requires an inventory glyph, so a native token carrying no mark at all (a bare `c`, `s`, `j`, `x`, `h`) is invisible here by construction. `unkeyable` counts forms carrying something the key table does not reach, an English possessive on a native name among them.

### reading counterpart REF FORM...
**Does** each native FORM's counterpart in the other text by the same author that the text's `config/counterpart.json` names — for the 1900 *Materials*, *The Chukchee* — with that text's pages and the first line it is printed on. `exact` where a spelling the table derives is a ratified form there; `near` where the letters agree once marks, an obscure vowel (*ᴀ ᴇ ɪ*), a hyphen or an ending of up to two letters are set aside, or where only a part of a compound matches; else `none`. Beside it, `dictionaries`: what the Chukchi dictionaries of 1937 and 1957 print for the word, `same` where the consonants are the same, `differs` where one is not, with both letters.
**Reads** `config/counterpart.json`, `config/dictionaries.json` and its table, the other text's `gt/ocr/` through its ratified index. **Writes** appends what it showed to `review/PP-NNN/counterparts.jsonl`. **Exit** 0; 2 for a text with no table.
**Note** **a witness against a misreading, never a source.** One author made both books from one set of notes, so a disagreement is where to look on the scan; a reading is still keyed off the scan, and agreement raises no rank. The editor allowed readers to see a counterpart before keying (2026-11-16) on condition that it is recorded, so the log is written by the verb, never by the reader, and `reading edit` marks every form whose counterpart the page's reader was shown: its agreement is no check. The design is `docs/multitext.md`, "Counterparts in *The Chukchee*".
```
REF       the page the forms are for; its record is appended to
FORM...   native forms as printed; a page's forms belong in one call
--root --json --toon --pager
```
**Emits** `forms` (each form, its status, its best counterpart, whether that is part of a compound, its pages, its line, and `gloss`: the editor's gloss of each short element the form holds, from the table's `elements`), and `also` (the other counterparts, when there are several).

### reading counts KIND...
**Does** how often the pages read so far set something, for a prior before the raster is opened. `native` is the commonest native word forms, for spotting a misspelling by comparison rather than by dictionary; `marks` each base letter bare against marked (is a bare `g` or a dotted `g̣` the likelier reading); `suffixes` word endings of 2–8 letters, marks stripped; `digraphs` letter pairs and triples, marks and the commonest endings stripped. Several kinds are several tables.
**Reads** `gt/ocr/`. **Writes** — **Exit** 0.
```
KINDS...     which counts, several being several tables: native, marks, suffixes, digraphs
--root --json --toon --pager
```

### reading set REF [LINE]
**Does** sets one line's field, or many lines' in one write when `LINE` is omitted. NFD-normalized on write, and in a `text` or `native` value `{key}` is expanded to the ratified form `reading lookup` names, and `{?key}` to the form it spells in the key alphabet (keying_spec §2.15), known or new. Characters typed outright are taken as they are. A field of pairs (`misprint`, `as_printed`, `doubt` …) is given as `teh => the` or as the object the file holds, `{"teh": "the"}`; written into the file the first way, `--fix` makes it the second.
**Reads** the proposal, `gt/ocr/` when a value carries a handle, and stdin when `--value`/`--values` is absent.
**Writes** the proposal, in place — keeping one `.prev` and journalling both sides of every edit to `proposal.jsonl`.
**Exit** 0; 2 if a handle does not resolve or a `{?key}` spells nothing.
**Note** **a handle is expanded here, on write, and that is the whole reason the field exists.** `text` gets the ratified glyphs and `as_typed` keeps the line as the reader wrote it, so the proposal and the decision go on comparing like with like. Expanding when the review server *serves* the line would do the same job for the adjudicator's eye and wreck the measurement behind it: every handled line would differ from what it is measured against, `save_decisions` would record a human edit nobody made, and `reading corrections` would grow classes the tooling manufactured — `'` → `ˊ` and `^` → U+030C among them, which is not merely noise but noise shaped like the corpus's real error classes.
**Note** **nothing half-expands, and a bulk write dry-runs every line before writing any.** One unresolvable handle refuses the whole call: a partly-expanded line records neither what was read nor what was meant, and a partly-authored page cannot be told from a finished one. Same rule as `reading accept` across refs.
**Note** `as_typed` is **cleared** when a handled line is later keyed by hand, because a provenance record that outlives its provenance is worse than none — the review UI would badge a hand-read line as a corpus match for good. A `{?key}` is kept in it and never badged: the reader spelled it, and the corpus supplied nothing. A note may mention a handle without meaning it.
**Note** **the bulk form is a budget fix, not a convenience.** A reader issues a command and reads its result as two separate turns, so a single-line write costs two of `maxTurns: 80`. `1-101` — a two-column numbered list of native names, nearly every line wanting Tier-1 keying — spent 23 `set`, 3 `replace` and 14 `Edit` calls over 21 distinct lines, hit the cap exactly, and was cut off mid-correction. One line was touched twice, so it was not thrash: forty corrections arriving one per turn on a page needing forty corrections. The class of page this fails on is the vocabulary list, which is the densest Tier-1 material in the book. It reports `changed` and `unchanged` per line, because re-sending a whole page most of which was already right is the ordinary use and a bulk write that says only "ok" cannot be checked.
**Note** **`--values` exists beside stdin because the reader cannot reach stdin.** Its guard refuses any unquoted operator, so `<` and `|` are both unavailable inside a reading pass. Same pairing as `--value` and stdin on the singular form, at a different scale.
**Note** **an empty value removes the field, for every field but `text`.** An empty `text` is a blank line, which is a reading; an empty `class`, `note`, `native` or `resolved` asserts nothing. `""` was written as is before, and for `class` refused as outside the vocabulary, so a class could not be withdrawn and a note moved to another line left its class behind.
```
--field {text,resolved,note,class,native,misprint,as_printed,doubt,language,meaning,breakdown,swapped,broken}  which field [text]. `native` the line's native forms, space separated; `class` takes the
                              closed note vocabulary — doubt, semantic, print,
                              draft, layout, artifact — and a value outside it
                              is exit 2 at the write
--value TEXT                  the replacement; omit to read stdin [stdin]
--values TEXT                 a {"line": "text"} object, used instead of LINE [stdin]
--old TEXT                    change this text inside the field, and nothing else in it
--new TEXT                    what --old becomes
--which OCC                   which --old: all, first, last, N, or N:M, from 1 [all]
--fix                         expand the page's handles and apply the one unambiguous correction [off]
--path FILE                   proposal file [review/PP-NNN/proposal.json]
--root --json --toon --pager
```
**Note** **`--old`/`--new` change one place** and leave the rest of the field alone: retyping a whole line to mend one character risks a second slip. `--new` takes `{key}` and `{?key}` as `--value` does, and the line's `as_typed` takes the same edit; a keyed word it reaches into is written out there, being no longer what its key says.
**Note** **a judgement is a field beside the line and never a change to it** (`harness/judgements.py`). It quotes this line: the end of a word the line before begins is said there, whole, and the next line is the one read next, whatever its number. `misprint` is `printed => corrected`; `as_printed` is `form => how it is known to be meant`; `doubt` is `form => what else it may be`, for a word the scan does not settle; `language`, `meaning` and `breakdown` are `form => what this page says of the word`: its code, its meaning in the page's words, its parts. Several pairs stand with ` | ` between, or as an object in `--values`. `swapped` is the next line's index, on the first of two lines printed the wrong way round; `broken` is a word this line and the next break with no hyphen printed, spelled whole. `reading check` holds each against the line.
**`--fix`** goes over the whole proposal: it expands every `{key}` and `{?key}` in a `text`, `native` or judgement field, then swaps a single mark `resolved` names and `text` lacks for the single mark `text` has that `resolved` lacks. Exit 0; a handle that does not resolve is an error and writes nothing.
**Note** **the expansion is here because this is the path a reader takes.** It lived only in `reading set` for as long as the handle existed, and over one measured day of 63 readers it fired zero times — they author `proposal.json` with `Write` (63 whole-file writes against 16 `reading set` calls, all of those later edits), so a handle typed per the contract would have reached the store as a literal brace. Four readers looked a form up, were handed its key, and retyped the glyphs by hand — the act the handle replaces, and the one that produced three `ᴇ` U+1D07 → `ᴀ` U+1D00 slips on a single name across three pages that day. `fix` runs on every page and already writes, so this costs no new step.
**Note** expansion runs **before** the mark swap: the swap reconciles `text` against `resolved`, and a line still holding a brace would be reconciling a handle against a codepoint list.
**Note** **nothing half-expands**, same rule as `reading set` — one unresolvable handle refuses the whole page, because `fix` writes and a half-expanded page reaches the adjudicator looking finished.

### reading shift REF FIRST LAST
**Does** moves the entries of lines `FIRST`..`LAST` one box, each whole — `text`, `class`, `note`, `native`, `resolved`, `as_typed` — for a block the text layer set a whole line off its print. `--move down` is a run set a line high: each entry moves to the next box, `LAST`'s into `--into`, and `FIRST` is left with an empty `text`. `--move up` is a run set a line low: each moves to the box before, `FIRST`'s into `--into`, and `LAST` is left empty. The page's `decision.json`, if there is one, moves by the same map.
**Reads** the proposal, the decision beside it, the page's lines.
**Writes** the proposal and the decision, in place — each keeping one `.prev` and journalling the map to its `.jsonl`.
**Exit** 0; 2 when `--into` lies inside the run, names no line on the page, or already holds text, or the run is not at least two lines — every check before either file is written.
**Note** **the shape.** One box of the run lies on blank paper or a rule, and one printed line has no box: `lines gaps` reports it as a full-width band in the text column. Give it that box with `lines add` first; it is appended after the page's last index, and that index is `--into`. `1-432` and `1-342` had it; a sweep of the 100 unread pages on 2026-12-01 found three more (`1-361`, `1-363`, `1-423`). A block set only *half* a line high is not this shape and needs no shift: each box still straddles its own line, so its text is already its own, and the half-line left beside it is ruled covered by that box (`1-387`'s footnotes).
**Note** **why not `set`.** A text written through `set` is a new reading, so it drops `as_typed` — rightly — and a field-by-field move leaves every `note` and `class` on the line its text left. `1-342` was moved that way and lost one record and stranded five notes; this moves entries, so nothing is re-read and nothing stays behind. The vacated box carries no class or note: what it is, and why, is said with `set`.
**Note** **the decision moves because an answer belongs to its text.** Left in place, the editor's answer about a line is laid onto its neighbour, which is a mispairing no gate catches — the texts are both real.
```
--into N           the drawn box's index, which takes the text leaving the run (required)
--move {down,up}   which way each text moves (required)
--path FILE        proposal file [review/PP-NNN/proposal.json]; the decision is read beside it
--root --json --toon --pager
```

---

### reading codepoints [REF ...] [LINE]
**Does** names every non-ASCII character in a line's field, or in every line of the page, and every ASCII letter inside a word that holds a letter of another script: the tall l and w the 1900 *Materials* key Latin inside Cyrillic words, and a Latin lookalike slipped into a Russian one (`Tоже`). A word wholly in Latin script, *The Chukchee*'s notation included, is listed as before.
**Reads** the proposal.
**Writes** —
**Exit** always 0.
**Note** **`LINE` is a trailing bare number, and the plural refs stay.** This was a `--line` flag on the argument that a variadic positional cannot tell an index from another ref — which is not true here: a ref is `PP-NNN`, a bare number is refused as one corpus-wide with its own message, and the two token shapes are therefore disjoint. The flag cost more than it bought, because `set` and `replace` take their `LINE` positionally and a reader reaches for all three in the same breath; one of them did, guessed the positional, and lost two turns to a usage error. Omitting `LINE` names every line, which is the more useful default besides — asking what a proposal actually contains rather than confirming one line at a time.
```
--all        every review/ page with a proposal
--field {text,resolved,note,class,native,misprint,as_printed,doubt,language,meaning,breakdown,swapped,broken}  which field [text]. `native` the line's native forms, space separated; `class` takes the
                              closed note vocabulary — doubt, semantic, print,
                              draft, layout, artifact — and a value outside it
                              is exit 2 at the write
--path FILE                   proposal file, one ref only [review/PP-NNN/proposal.json]
--root --json --toon --pager
```

### reading check [REF ...]
**Does** cross-checks `resolved` against the codepoints `text` actually contains, a plain capital inside a word among them unless the word is all capitals; flags a straight apostrophe, a dot-prone bare suffix, a note whose `class` is outside the closed set (doubt/semantic/print/draft/layout/artifact) or absent, a line ending in `, . ; :` where the draft ends in none, lines of the page the file leaves out, a note naming a lexicon key the line then types by hand, and — via `marks` — a rare form or a word spelled two ways against the store.
**Reads** `review/PP-NNN/proposal.json`, plus `gt/ocr/` and `config/marks.json` for the two corpus arms, the lexicon index where a note could name a key, and **`mz/ocr/` by name** for the draft the punctuation arm compares against — the recognizer's reading is the second witness and can never be the proposal's own output. It used to read the `ocr/` view, which on every finished page was this proposal's own adjudicated text, so the arm compared a reading with itself and went quiet: the shape `reading witness` refuses outright.
**Note** **the named-key arm tests the expansion against the line, not whether a key was mentioned.** It fires only where the proposal itself wrote the key — a brace in a `note`, where braces do nothing, or a bare key beside the word — *and* `text` already holds exactly what that key expands to. So a reader that read its page against the corpus and kept what it saw is silent by construction: `3-085`'s `Eiñeˊwg̣i` against a ratified `Eiñewg̣i`, `3-092`'s capital `Tatk-Omruˊwg̣ê`, `3-103`'s `Mɪˊs˙qän` against `Mɪˊs˙qᴀn` all expand to something the line does not contain. The general form of this arm — every hand-typed form a lookup could have supplied — is deliberately absent: it would fire on ordinary reading on nearly every Tier-1 line, and its only reading would be "use a handle here", which is pressure off the raster. Measured over chapter XX's twenty-seven pages, the narrow arm found eight, on five pages. Advisory, because a handle is a saving and not a reading.
**Note** **a new word a letter or a mark away from one the book has is asked about**, once a page: a word in the book's notation, one spelled `{?key}`, or one on a line's `native` list, of four letters or more, whole where a line's end breaks it. The page's `zoom/pairs-*.png` sets each over the known word it is close to, off that word's own page, at one scale. The answer is the line corrected, or the word kept with `as_printed` and what the scan shows; until one is given it is a defect, since either is the reader's to give. A page already in `gt/ocr/` is only told, and nothing is drawn. The pages of the batch are no evidence, as in `reading lookup`. A kept word goes to a second reader (`reading blind`). Of the words found on one page alone, 100 in *The Chukchee* and 219 in the *Materials* are this close to another (2026-12-27).
**Note** **a line's end is held against the draft whatever else on the line was corrected**, and shown on the same image; the answer is the mark taken out, or `as_printed` naming the word with its mark (`были, => a comma`), never a note. It once asked only where the rest of the line matched the draft and took any note for an answer, and 99 commas on no scan went into finished pages (2026-12-27). `--text` lists every finished line ending in a comma its draft lacks, and exits 1 on one.
**Note** **an ordinary word that parts from the draft by a letter or two is shown back**, on the same image, as an advisory: a misprint put right in silence and one invented are both good words, and only the draft tells them. A swap made three times or more on a page is the draft's habit and is not asked about; nor is a word under four letters, a native one, or one kept with `as_printed`. Over ten test pages it asks about 0 to 4 words a page (2026-12-27).
**Note** a word spelled `{?key}` that the book already has is told `{key}`, and a `native` form its line's `text` does not set is a reading that says two things. Both are advisories.
**Note** **a line index the store does not have is `accept`'s refusal, not this check's finding.** A proposal is keyed by the ALTO's indices and `accept` joins on them, so a key naming no `TextLine` is text with no box to land in, and is refused there. A top-level `segmenter_missed` block — the retired field that used to carry this inside the proposal — is still a defect here; an empty one `reading set --fix` strips silently, a non-empty one a human must disposition. This cannot see the neighbouring fault, a stray reading appended to a *real* line's text (`1-037`'s folio); that one is the reader contract's.
**Writes** `review/PP-NNN/zoom/pairs-*.png` and `calls.jsonl`, for a page being read.
**Exit** 1 on a **defect**, on any ref — one dirty page fails the batch, which is the contract a gate must have or a batch would launder a failure. Never on an advisory alone, unless `--strict`.
**Note** **the exit code is also printed, as a closing `verdict` section** — `exit` and a `means` line naming why it is what it is. A groundtruth-reader is refused shell operators, so `$?` is a fact about its own work it cannot obtain, and it was spending turns on `reading check REF; echo "EXIT: $?"` to get it — four such reaches across three readers in the `1-064`–`1-069` batch, a turn apiece against a budget of eighty. Relaxing the operator rule to admit one idiom would buy back one fact and give up the property that makes the surface auditable; printing the fact costs a row. And `means` carries what `$?` cannot: **the two exit-0 cases are not the same result** — nothing found, versus advisories found and deliberately not gated on — and only the second leaves the reader work to do, in the line's `note`. `corpus normalize` closes the same way, for the same reason and the same readers.
**Note** the corpus arms are `reading check --pool`'s two **deterministic** ones, run over the single page so a reader catches its own slip before writing its report. `ratio` is deliberately not among them: one page is a poor sample and it is the arm that cannot decide, so folding it into a per-page gate would assert exactly what `marks` refuses to. A repeated form is one issue naming its other lines, not one issue per occurrence — a keyer's single habit is one fault. The prior is leave-one-out here too, so a revision is not checked against its own descendant. Where `config/marks.json` is absent (a fresh clone), the arms are skipped and the rest still runs.

**Overlap with the suffix check is wanted, not deduplicated**: a bare `-gɪn` yields both a `bare suffix` and a `rare form` issue on the same line. They reach one defect from different directions — a measured shape and a corpus share — and a second witness this cheap is what the governing principle asks for.

**Two severities, and only one of them gates.** A **defect** claims something *is* wrong and is the reader's to fix: `resolved` naming codepoints the text lacks, notation with no `resolved` at all, a straight apostrophe, an unpaired footnote marker, a note class outside the closed set or asserting nothing, an added line-final comma. **A running head's reference keyed with a space**, `II, 134` for the printed `II,134.`, is a defect on any line whose zone is a folio zone: the reader keys the head from the copies, which space it, because `reading zoom` refuses the head. Counted 2026-12-08 on the 1900 *Materials*: 13 of 333 finished heads keyed spaced and 16 more in two batches, every one tight in print; *The Chukchee* sets none. **An unpaired marker gates only until the page's `footnotes` key says why** (a seam, a compositor's slip): the reason is everything a reader can do about a pairing the print broke, so it drops to an advisory carrying it. A bare ASCII digit opening a note stays a defect whatever the key says, since that is the keying and its remedy is the superscript. **The line-final comma likewise gates until `as_printed` names the word with its mark; a `note` does not answer it**: eleven instances across 93 proposals were on no page and in no draft, but a comma the recognizer genuinely dropped is a real correction, so the reader discharges it by looking and then either deleting the mark or keeping it in `as_printed`. An **advisory** is measurement — a corpus share saying "go look": a rare form, a dot-prone bare suffix, a word spelled two ways. **A note with no class is the one advisory that is not measurement**, and it is an advisory anyway: the class only picks the badge, while the part that fixes the failure it exists for — a noted line is never dimmed in review, the way a Tier-1 line never was — happens without it. Gating there would make an observation the reader cannot confidently classify cost the note itself, and the reader who resolves that by writing nothing has been made worse by the check. The rule is that **a gate must be satisfiable by the actor it gates**, and an advisory is not: a rare-but-correct form cannot be made common, and the second witness in a spelling conflict is another page, which the firewall forbids a reader to open. It gated anyway until the severity split, and eight of eighteen failing proposals failed on advisories alone — so `check` exiting 1 stopped distinguishing a mistyped mark from a rare surname, and the reading brief had been rewritten to teach readers that exit 1 is sometimes fine. An advisory still prints, at the same volume, in the same table; it just stops claiming to be a gate. `--strict` gates on both, for a sweep meant to chase every prompt.

**Every issue is one record shape — `line, issue, severity, token, context, detail` — whatever detector raised it** (`proposal_check.ISSUE_FIELDS`, and the `issue()` constructor is the only way one is built). `line` is `-` for a page-level finding; `token` is the flagged string where there is one; `context` is where it sits on the line; `detail` carries anything else as text, including the codepoint sets both `resolved` arms report and the footnote arm's `explained:` note. The six detectors each used to name their own fields, which made the list ragged, and a ragged list of records is not a table — TOON silently degrades it to the nested form, so a corpus sweep printed 265 findings as 51 KB of indented blocks and pooling two refs tripped the emitter's list guard. **No field holds a list.**
```
--all        every review/ page with a proposal
--path FILE  proposal file, one ref only [review/PP-NNN/proposal.json]
--strict     gate on advisories too — for a sweep meant to chase every prompt,
             not for a page pass, where a rare form that is simply rare would
             make the gate unpassable [off]
--pool       the batch's distribution instead, over every page named [off]
--decisions  with --pool, read decision.json instead of proposal.json [off]
--text       check the accepted text instead: decisions against gt/ocr/, line-end
             commas against the draft, and words spelled two ways [off]
--commit     with --text, write gt/ocr/'s text into each decision that differs
--root --json --toon --pager
```

**`--pool`** (`config/marks.json`; always exit 0, being measurement) asks whether a batch's character distribution is plausible, before a human opens it — three arms over the Tier-1 tokens of each page's proposal, plus a fourth that runs over *every* token because the other three cannot see outside their own population.
**Note** takes several refs, and "batch" means only that — the refs you pass. Most pages of this book carry a handful of Tier-1 terms, so a coordinator hands it every ref of a pass at once and gets a sample worth holding against the corpus. `dispatch.md` used to prescribe eyeballing `reading counts marks` here; this is that comparison computed, and `reading counts marks` could not do it — corpus-wide only, and grouped by base letter, so it cannot express `ɪ`/`i`, which is not a mark on a base.

**Note** **`traps[]{ref,line,token,candidate,seen,refs}` is the fourth arm and the only one that does not select Tier-1 tokens first.** The other three judge a population; this asks who left it. A form keyed with a glyph *outside* the inventory carries no inventory member, so it is never selected, so the page reports `tokens: 0, types: 0` and every other arm goes quiet on a wholly wrong reading — indistinguishable from honest English prose. So this one walks every token, folds the text's `tier1_traps` (`config/keying.json`) (`’ ‘ ' ´ ʼ ʻ` → U+02CA, `·` → U+02D9, `ı` → U+026A, `– ‐` → U+002D), and reports where the folded form is one the store already holds. It needs no knowledge of the notation, only of what has been ratified. **Not leave-one-out**, unlike every other arm here: it asks whether the corpus knows the word, so a sibling page in the same batch is a good witness — `3-199`'s `Ke’rek` is answerable by `3-178` keying it correctly an hour earlier. Matching is casefolded on both sides, a name being sentence-initial on one page and medial on another. A folded form the store has never seen is **not** reported: this is a lookup, not a reading, and inventing a candidate nobody witnessed is the failure the whole module exists against.
**The other three arms are not equally strong.** `rare[]{ref,form,count,lines,position,corpus_pct,corpus_n,spec,expected,confusable,ending}` lists every occurrence of a form whose confusable the corpus almost never sets — bare `g` at 6.1% of Tier-1 `g`, 8 occurrences on 4 pages. Deterministic, no statistics. **One row per (ref, form) carrying a count**, because a keyer repeats a slip along a page (13 dropped dots on `2-040`, 14 on `3-004`, then a tail of 1–3): four bare `g` on a page is one finding of weight four, not four independent hits. Which contrasts can reach this arm is **derived from the prior at run time**, not declared — plain `i` at ~34% of its axis never qualifies and does not need to.

`conflict[]{fold,form,source,ref,lines,count,in_batch}` finds one word spelled two ways. Fold collapses every contrast axis then casefolds; a bucket whose **casefolded** spellings differ is a hit. That suppresses `äˊmmê`/`Äˊmmê` while catching `Iᵋplɪˊlɪ`/`ɪᵋplɪˊlɪ`, because `casefold("I")` is `"i"` but `casefold("ɪ")` is `"ɪ"` — U+026A has no case mapping. Scoped to folds the batch touches: the store carries standing `i`/`ɪ` inconsistencies of its own and re-reporting them every run would bury the batch's news. `in_batch` separates the batch disagreeing with itself from the batch disagreeing with ground truth.

**One row per (fold, form, page), carrying `lines`** — so two rows sharing a fold *are* the conflict, and each says where to go. The row used to be one per fold with the spellings packed into `batch_forms`/`store_forms` and no line numbers at all, which told an adjudicator a word was keyed two ways and left them to grep for it. `source` is `batch` or `store`; a `store` row has no `lines`, because the prior is `(ref, token)` off the ALTO and carries no line — look it up with `harness lines list`, and none is invented. `reading check` still raises **one issue per fold**, since a word keyed two ways is one fault however many places it surfaces.

**No exemption applies here.** A conflict in a proposal is a *reader's* disagreement and `proposal.json` is the record of what they wrote — never rewritten after adjudication, because `edited` is computed against it. Silencing one would delete the measurement. `rulings/as_printed` rules on what the book prints: `reading check` without `--pool` does not ask about a form ruled there.

`ratio[]{scope,contrast,position,types,expected_pct,prior_pct,gt_min_pct,gt_max_pct,band_n,outside}` points and never decides. **Types, not tokens** — the marks are lexical, not independent, and a per-character binomial flags 19 page-base cells over 29 already-adjudicated pages (`2-036`'s 10% `ɪ`-share is `Pehiˊttin` ×4). `outside` is a rank against the band, never a p-value.

**`scope: ALL` is the refs you passed, pooled — nothing more**, and it is emitted only when you passed more than one. Most pages of this book carry a handful of Tier-1 terms, so one page is rarely a sample worth a verdict; pooling a coordinator's returned jobs gives a body of native text large enough to hold against the ground-truth corpus. Over a single ref it would restate that ref's own row, so it is absent, and that ref's rows are shown however thin they are — a table that is silently empty says nothing and looks clean.

**Read the per-ref rows against `ALL`, and `ALL` against `prior_pct`.** They answer different questions. One job adrift while the others sit on the prior is that reader, on that page. *Every* job leaning the same way, so that `ALL` itself parts from the prior, is **systemic** — the prompt or the keying spec, not anyone's reading. That second finding is the one nothing else in the loop can see, and it is why the pooled row exists.

The band is the **per-page** spread over ground-truth pages clearing `config/marks.json`'s `min_types`, and it is a fixed property of the store: it does not move with how many refs you passed. It is the right reference for a per-ref row and a conservative one for `ALL`, since a pooled share is a weighted mean of its members and varies less than any of them — `ALL` outside it is a strong signal, not a marginal one. `band_n` says how many pages it came from, which is not always many: the `g` axis clears `min_types` on 6 pages of the store. A band of fewer than two is no band, and `outside` reads `?` — as it does under `config/marks.json`'s `min_types`, and never blank, since an uncomputed verdict must not draw in the same column as a computed one.

`prior_pct` is the whole prior pooled, by the same type-level rule as `expected_pct` so the two columns are in one unit. `rare`'s `corpus_pct` is deliberately *occurrence*-level: "how often does the corpus set a bare `g`" is a different question, and 6.1% is the figure `keying_spec.md` §5.1 publishes.

**`position` is why the small caps are split into two contrasts each.** Word-medially an ASCII cap is essentially never right — 2 in the store against 509 medial small caps — and `detectors.MEDIAL_CAPS` already says so with a sharper claim than a share could. Word-initially both are ordinary: 63 ASCII caps (`Alaˊyon`, `Ilhiˊnin`) against 55 small caps (`ɪnp-luˊwleñ-yiˊᵋlhɪn`, `ᴇnmɪtaˊhɪn`), and frequency is the only handle. So `smallcap-i` (lowercase) counts everywhere and `smallcap-I` (uppercase) counts word-initial only.

**`ending` scopes a contrast to the letter before a word's last letters**, for a pair no mark separates. The 1900 *Materials*' `ђ` and `ӄ` are two letters, and only the ending carries a prior: `-ђын` 80 against `-ӄын` 0, the diminutive `-ӄај` 18 against `-ђај` 0 (2026-11-16), while word-initially both are ordinary. A contrast with `"ending": ["ын"]` counts a site only where, marks aside, one of the listed strings follows it and then the word ends (the token's end, a hyphen, or the `’` before a Russian case ending); `"prefix"` narrows that to words opening with one of its strings (`-ӄін` only after `ны-`/`ні-`/`не-`), and needs an `ending`. An ending-scoped contrast is left out of `conflict`'s fold, which collapses an axis everywhere in the word. The `rare` row then names the ending, and the advisory asks for the letter to be read rather than for a dropped mark.

**A hyphen inside a Tier-1 token does not make the next element word-initial**, and reading it that way is how `Hɪtoˊ-Lap` passed twice: the element-initial position sent it to `smallcap-l`, whose prior is 7 ASCII `L` against 0 `ʟ` and so endorsed the capital. `detectors.medial_cap_positions` is the one definition of the rule, gated on the token carrying an inventory glyph so that English compounds (`Baffin-Land`, `Chukchee-Eskimo`) stay word-initial as they should.

**The prior is leave-one-out, and it stopped being density-selected**; `prior_note` says the second half in every report. Leave-one-out unconditionally: a checked page's text *is* the adjudicated descendant of its own proposal, so a prior containing the page under test compares a proposal against its own output — the two-witnesses-that-are-one failure in a fourth place. On density, this line used to say `gt/ocr/`'s pages were chosen for Tier-1 density (median 13 types, range 2–56) and that the prior was therefore about dense pages rather than a population estimate. That was true of 29 pages; the store now holds **476 with a median of 3 types**, and the maximum has not moved (range 1–56) because the densest pages were already in. It leans dense at the top and is otherwise the ordinary body of the book, so the caveat is now much weaker than it was — and the `ratio` arm is silent on the majority of pages rather than a quarter of them, which is why a batch and not a page is the pooling unit.

**A page whose reading degraded to ASCII contributes no tokens and every arm goes silent on it**, which is why `pages[]{ref,source,tokens,types}` carries one row per ref whether or not anything was found. `types: 0` beside a page whose zones promise Tier-1 content is itself the finding.
**`--all` says less than a batch does**, which is the one place in this CLI where the corpus form is the *weaker* reading. The prior is leave-one-out over `gt/ocr/`, so pooling every proposal in the repo drives the sample towards its own prior and the `ratio` arm goes quiet. It is there for the `rare` and `conflict` arms, which are deterministic and gain from breadth.

**`--text`** lists every decision that does not say what its `gt/ocr/` line says (`review.decision_drift`): `text` where the two differ, `no line` where a key names no line of the page. They are one reading in two files, which `reading answer` writes together, so either one alone is a line half corrected. `harness/tests/test_decision_drift.py` holds both texts to zero.
Reads `gt/ocr/`, `mz/ocr/`, `gt/lines/`, `review/PP-NNN/decision.json`. Writes the decisions under `--commit`, through the review save (`.prev`, journal).
Exit 1 on any drift left after the run, or a line-end comma the draft lacks; 0 otherwise.
**Note** **it cannot say which file is the later act, so `--commit` is a ruling, not a repair.** It writes `gt/ocr/`'s text into each `text` row's decision and keeps what the decision read in its note, which is right where `gt/ocr/` was corrected since (`00f029ef`'s and `9d2536aa`'s 23, synced 2026-12-23). Where the decision is the later act, `reading answer` is the fix. A `no line` row is left as it is: what it named is not knowable from here.
It then lists one word spelled two ways across ground truth — the corpus-wide, store-side arm of `reading check --pool`' `conflict`.
**Note** rows are **one per (fold, form, page)** and carry `lines`, so a fold is a worklist rather than a notification: the fold is the word with every contrast axis collapsed, and two rows sharing one mean the corpus spells it two ways. `gt/ocr/` and not the `ocr/` view, on the rule that anything publishing a corpus-wide number names the store — through the view every predicted page would contribute, and CATMuS reads 0% of the inventory, so each of its Tier-1 tokens would be a spelling nobody keyed.

**Where the book itself sets a word two ways, each spelling takes an `as_printed` row** (`ruling add`), and a reason with it. A row is about one line, unless its line is blank, which rules the spelling for the whole book: leave the line in for a word that could be mis-keyed where nobody has looked, which is what this arm is for. A row counts once someone other than its writer has read it over.

A row ruled on every line it stands on, or for the whole book, is **kept and flagged** (`exempt: true`, carrying its `note`), never dropped. A ruling whose line no longer prints its form is `ruling check`' to list. A caption is a line too, `fig:002`, ruled on as `fig:2-030/002`.

**`reading check --pool` consults none of this, deliberately.** A conflict in a proposal is a *reader's* disagreement, and `proposal.json` is a record of what someone wrote — never rewritten after adjudication, because `edited` is computed against it. There is nothing there to silence: the conflict is the measurement. Only a conflict in ground truth is a claim about the corpus, and only that can be ruled on.

### reading blind [REF ...] [PLACE]
**Does** has a second reader look at the words the first says are meant as printed (`as_printed`) or is not sure of (`doubt`), told nothing. Without PLACE it lists every such word with its place (`line@percent`), what the second reader read and whether the two agree; cuts those nobody has read over out of their lines, onto `blind/strips-*.png` with the book's glyph key; and prints on stderr, for each page, the prompt for one `blind-reader` agent. With PLACE, `--value` and `--by` it keeps that agent's answer beside the line, as `second`.
**Reads** `review/PP-NNN/proposal.json`, the page's line boxes and raster, `config/handle.json`, the glyph key.
**Writes** `review/PP-NNN/blind/`, `calls.jsonl`; with `--value`, `proposal.json`, which keeps one `.prev`.
**Exit** 0; 2 for a place no word is waiting at, or an answer using `{key}`, which is a word the book has and so a hint.
**Note** **the line is never changed here.** Agreement is the second reading an `as_printed` row needs; two agents of one model can share a blind spot, so the word stays `#llm`. Where they differ `reading doubts` brings it to the editor.
**Note** with `--raised` the places are the issues' (`issue list`), `--all` is every page with one, a prompt serves several pages, and the answer is kept as a reply under the issue. A caption, and a passage of more than three words, are left to whoever settles the issue.
**Note** the words are compared case aside, and a letter two alphabets share is one letter whichever it was typed in; a word the line breaks off by the part that stands on it, and one in a hyphened word by the whole of it. A strip is cut at the gaps between the words of the print, at 2x where the gaps do not give the line's words.
```
--all             every page holding a proposal and no gt/ocr/ page
--value TEXT      what the picture shows at PLACE, the words either side with it
--by model:NAME   who read it. Goes with --value
--raised          instead, the few words an open issue on a finished page says are printed otherwise, or are a slip
--root --json --toon --pager
```

### reading witness [REF ...]
**Does** sets the master's lines (`mz/ocr/`) beside the paired witness page's, aligned by text (`witness.align`, a monotone alignment at `LINE_MIN`), each marked `same`, `spacing` (equal but for spaces — the layers disagree on space before punctuation far more than on a letter), `differ` or `alone`, with `native`: the tokens either copy reads as Tier-1 under the text's keying rules. `b_only` are witness lines with no master match.
**Reads** `mz/ocr/`, `data/witness-b.json`, the witness's PDF, `config/keying.json`.
**Writes** —
**Exit** 0; 2 for a page not paired (unpaired, ambiguous or empty in the receipt) or with no master reading.
**Note** **one engine read both copies**, so `same` lets a line of Russian prose stand and never settles a native form: on `1-022` both read `Ајңанват` where the print sets `Ајңаѝва́т`. The native forms go to the editor by rule.
**Note** **a line in a `DiscardZone` is no line of the page's reading** — the Chukchi stream, which is not transcribed. It is aligned with the rest and then left out, with the other copy's reading of it, so its index is absent from `lines` and the proposal; `discarded` counts them. A witness row the master has no row for cannot be tied to a zone, and still shows in `b_only`.
**Note** **a word broken across a line end is a candidate whole**, on the line it starts on and beside its halves (`detectors.joined_words` rejoins it, hyphen kept): a lookup of `А́й-` and of `ђынто` finds neither (1-322 l11–12).
```
--witness ID   a printed copy's id in project.json [the machine's own reading]
--differ       with --witness, only the lines the copies disagree on or that carry a
               native form [off]
--spans        without --witness, every difference singly, not grouped by class [off]
--store {gt,mz}  which store the machine's reading is in [mz]
--all          every page with a proposal and no decision; not with --witness
--root --json --toon --pager
```
**Without `--witness`** it is a span-level diff of each proposal against a second witness, grouped by substitution class.
Reads the `--store` store, `review/PP-NNN/proposal.json`.
Exit 1 if any ref's source resolves to the ground truth that proposal produced — a comparison whose two witnesses are one file refuses rather than reporting a clean 40/40. Checked over every ref before the first table prints, so the refusal cannot arrive after pages of reassuring output.

### reading twice
**Does** the pages drawn to be read twice, by a second reader told nothing of the first (`harness/twice.py`): how far each has got, the lines its two readings differ on and how many of those are `open`, and over them all what the editor's answers found wrong in the first readings, `lines_wrong_per_1000` with its 95% interval (`between`).
**Reads** `read_twice` in `project.json` (the share of the pages a model read, 0.05 unless the book says otherwise), `llm/ocr/`, `review/PP-NNN/`. **Writes** under `--commit`, `review/PP-NNN/second.json` (`third.json` with `--third`) and the second readers' copy of the book, `scratch/pages/`.
**Exit** always 0, or 1 where a page cannot be queued. It holds nothing up: the first reading is the page's, accepted already.
**Note** **`--commit` does what is next.** It brings home each second reading that `accept` would take; when none is outstanding it removes the copy, lays out another for the pages still to be read, queues them, and prints the text to send, which names the copy as the root. Run it before a batch of readers and again after.
**Note** **the copy holds nothing of the first reading**: links to everything the book has, but for the drawn pages' proposals, their text in `llm/ocr/`, and every ruling about a place on them. A page whose first reading changed while the copy was out is refused, since the two may be one reader's.
**Note** **which pages is not anyone's to choose**: a hash of the page's name, the same on every run. The lines two readers read two ways go to the editor (`reading doubts`, `read twice`), and a mistake both made is not seen, so the rate is a floor.
**Note** **`--third` is the same round once more**, for a book worth it: every page read twice, by a reader told nothing of either reading, into `review/PP-NNN/third.json`. `differ` then counts lines apart from the text as the editor's answers left it. A line they have answered is not asked again; one the third reader has otherwise still counts in `differ`, and not in `open`. Send another model than read the first two: what both misread alike is what is left.
```
--store {gt,mz}  which store supplies the line geometry [mz]
--commit         bring in what is done, then lay out what is left; report otherwise
--third          a third reading, of the pages read twice [the second]
--root --json --toon --pager
```

### reading doubts [REF ...]
**Does** lists what is still asked of the editor (`harness/doubts.py`), most pressing first. `letters`: a word the reader gave a `doubt` or kept with `as_printed`, which a second reader told nothing read otherwise (`second`); `why` is what the first said of it. `read twice`: a line of a page read twice (`reading twice`) that its two readers read two ways, `form` the first's words and `second` the other's. `native misprint`: a native word the reader takes for a misprint, whose print stands until answered. `misprint`: one in ordinary prose, which already shows, marked as a model's; `other` is the correction. What the editor could not tell (**???** on that screen) is a table by itself, and is asked no more. Another counts the words still waiting for a second reader. `reading edit` shows the same questions beside the scan, to answer there.
**Reads** `review/PP-NNN/proposal.json`, `review/PP-NNN/decision.json`, `rulings/misprint`, `rulings/as_printed`. **Writes** —
**Exit** 0.
**Note** **a question is closed by its answer and by nothing else**: a line by a decision on it, a misprint by a row of the editor's in either table, or by being dismissed. Nothing is stored as open but that the editor could not tell (`unsure`, on the line in `proposal.json`).
```
--all            every page whose text is a model's
--root --json --toon --pager
```

### reading answer PP-NNN LINE
**Does** records the editor's answer about one line. Bare, the line is right as it stands; `--text` gives what it reads. The answer is kept on its line and written into the page's text, and that line alone is then the editor's: `#ed` on the page (`<lb resp>`), its native words `#gt` and counted as confirmed. It is also how a line of a finished page is corrected, and how a line boxed on one (`lines add`) gets its text: it goes in where it is read, and the keys of the page's review files move with their lines. `--misprint` and `--meant` answer a misprint instead, in the rulings; `--dismiss` takes one away, the reader's or your own, and says nothing of the word.
**Reads** `gt/ocr/` or `llm/ocr/`, whichever holds the page; `gt/lines/`; `config/handle.json`, `config/keying.json`.
**Writes** under `--commit`: that page file and `review/PP-NNN/decision.json`, which keeps one `.prev`; or a row of `rulings/misprint` or `rulings/as_printed`, by `ed`, taking back the row that says the opposite. `--dismiss` writes no row: it takes out the word's `misprint` row, or an `as_printed` one of the editor's, and the reader's `misprint` in `proposal.json`, which would bring it back; that file's journal keeps it.
**Exit** 0; 2 for a page in no text yet, a line it does not have, a mark the notation does not allow, a misprint that does not stand once on its line, none there to dismiss, or a word typed that this refuses:
**Note** **a native word is given by its `{key}`, and one the book has nowhere else as `{?key}`**, in `--text` and in a correction; one already on the line may be typed again. A word that mixes two alphabets and a straight `'` for the printed mark are refused too, and a lookalike the text's `folds` name is put right. `reading edit` refuses none of these: it saves the line and says what looks a slip (`names.strange`).
**Note** **the editor's alone**: no reader may run it. A session runs it with what the editor said.
**Note** the English of a *Materials* paragraph is filed under its Russian, so a corrected line leaves that paragraph's English to be made again (`translation open --kind changed`).
**Note** a word the reader kept, which a second reader read otherwise and the answer leaves standing, becomes an `as_printed` row of the editor's, so no check asks about it again.
```
LINE                             the line's index
--text TEXT                      what the line reads, a native word by its {key}
--misprint 'PRINTED => CORRECTED'  yes, a misprint, and what it should be
--meant 'FORM => WHY'            no, it is meant as printed
--dismiss PRINTED                take the misprint away; nothing is ruled of the word
--note TEXT                      kept with the answer
--commit                         write it; report otherwise
--root --json --toon --pager
```

### reading settle [REF ...]
**Does** sets a cheap reader's pages beside the drafts they started from (`harness/settle.py`). Marked as a `doubt` of its line: each place where the two differ and no rule of the keying says which, and every native word, since the reader started from the draft and keeps its mistakes; a word on four lines or more where it first stands. Then `places`, the `readers` that takes and about what they cost, in Claude's `credits`.
**Reads** `review/PP-NNN/proposal.json`, `mz/ocr/`.
**Writes** under `--commit`, `review/PP-NNN/proposal.json` and the strips in `blind/`; and prints on stderr a prompt for each blind-reader, 25 places to one over as many pages as that takes.
**Exit** always 0.
**Note** **`--take` after they have answered**: the reading's words stand where the blind reader saw them, the draft's go in where it saw those, and letter by letter where two of three agree. What is `left` is for a look at the scan, and `--seen` takes the answers, all in one table and all or none. The page's own reader's doubts are asked too and are never cleared here.
**Note** send blind readers of another model than the reader: two of one model share what they cannot see.
```
--all     every page holding a proposal and no gt/ocr/ page
--take    lay in what the blind readers settled [off]
--seen F  lay in what you saw on the scan at the places left: a row each,
          `REF LINE | FORM | WHAT IS PRINTED`, the last empty where the form
          stands. Alone, without a REF [none]
--commit  write it [off]
--root --json --toon --pager
```

### reading accept [REF ...]
**Does** puts a page's reading into the text, in `llm/ocr/`, for `tei generate` to build at `#llm` (`harness/accept.py`). The proposal supplies every line, and a line the editor has answered for is laid over it. The table counts both: `read` lines and `answered` ones, and the `rulings` that go in with the page.
**Reads** `review/PP-NNN/proposal.json`, `review/PP-NNN/decision.json`, the `--store` store, `gt/lines/`, `scans/`, both `_ink_exempt.json` layers, and what `reading check` reads. **Writes** `llm/ocr/`, the rulings database and the reading's `by` (the model that made it, in `proposal.json`) under `--commit`; `written` is false where the page already said exactly this, and the file is left alone. Never `gt/ocr/`.
**Exit** 1 when any page is refused; 0 otherwise. Under `--all` a refused page is listed and the rest are written; with refs named, one refusal writes nothing.
**Note** **nobody's leave is needed, and no question may be open.** A page is refused, by line, while `reading check` has a defect its reader has not answered. The advisories hold nothing.
**Note** **the reading then says whose it is**, for good: accepted again under another name it is refused, and a page read afresh is a new file with no name in it. The readings from before 2026-12-30 have none.
**Note** **what the reader judged beside the lines becomes rulings** (`judgements.rulings`), by `--by`: a `misprint`, an `as_printed`, `swapped` lines, a word `broken` with no hyphen, and a `language` other than the one the word is ruled to be, which holds on that line alone. An `as_printed` a second reader agreed with is marked read over, so it counts; the name is `--by`'s with `/blind` after it. A place already ruled keeps its ruling. One the text no longer fits is listed, and the rest go in.
**Note** **four things wait instead**: a misprint in a native word and a word two readers read differently, for the editor (`reading doubts`); an `as_printed` that only keeps the mark a line ends on, which answers the check and is no odd spelling; and what the page says of a word (`language`, `meaning`, `breakdown`), for whoever rules the word.
**Note** **a page whose scan shows print no line holds is refused** (`lines.missing_print`), and so is one with no scan. A line missing from the machine's text is missing from the reading made of it, so nothing that compares the two can tell. The refusal gives each band's place; in `lines add` the line gets its box, or `lines omit` says what the mark is. With every sixth line of the checked pages left out, it saw 99.6% of them on *The Chukchee* and 98.9% on the *Materials*. On the machine's own lines it holds 22 of 717 pages, 20 of them truly short of print, and 21 of 451, most for text whose box sits off its line (2026-12-26).
**Note** **the page's working images go with it** (`paths.DERIVED`), but for the strips of a word still waiting for a second reader. `reading calls --redraw` brings one back.
**Note** a page `gt/ocr/` holds is refused: it is built from checked text.
```
--all                 every page holding a proposal and no gt/ocr/ page
--store {gt,mz}       which store supplies the line geometry [mz]
--by model:NAME       who read these pages; needed with --commit
--commit              write llm/ocr/ and the rulings; report otherwise
--root --json --toon --pager
```

### reading edit [REF ...]
**Does** the reading screen, on 127.0.0.1 (`harness/hand.py`, `harness/web/review.py`): each line beside its cut of the scan, with a box for what it reads and whatever is still asked about it (`reading doubts`). With nothing named, or `--all`, every open question of the book, page by page, to show whole or by kind; several pages, the questions on those. **One page opens whole**, whoever read it or nobody: on its text; else on a reading nobody has accepted; else on the recognizer's draft. A question leads to its page and the page back, and any page of the book opens from either. `--issues` lists lines of your choosing instead, on any page.
**Reads** `gt/ocr/`, else `llm/ocr/`, else `review/PP-NNN/proposal.json` over `mz/ocr/`; `review/PP-NNN/decision.json`, `rulings/misprint`, `rulings/as_printed`, `scans/`. **Writes** as each line is saved: for a page in the text, what `reading answer` writes; for one that is not, `decision.json` alone, until it is finished. **Finish page** writes `gt/ocr/` and takes the page out of `llm/ocr/`.
**Exit** 2 for a page with no lines (`lines predict` finds them), or a listed line that is not there.
**Note** **under each question, how the rest of the book spells the forms it is between** (`search.standing`): how often each stands as a whole word off this line, on how many pages, and the first few places with what is round them, checked pages first; a place already ruled a misprint says so. They stand open for a native word or a doubtful letter and folded for the rest, and follow a correction typed in the box. The book is gathered once, when the screen opens, so an answer given since does not show there. These, and what each native word is against the corpus, come in after the lines: at once out of `mz/text.json` and `mz/native.json`, and in a few seconds where the text has changed since those were kept.
**Note** **Done** saves what is typed and ends the sitting; it stays where a line could not be saved.
**Note** **by key**: up and down move from line to line; Enter takes the line as it reads and goes on; `alt-j` and `alt-k` give the first and the second of the two answers offered; `ctrl-s` saves what is typed; `alt-o` goes to the whole page and back; `alt-l` dismisses a misprint; `alt-m` says it was a misreading; `alt-u` puts a question aside; Escape takes away a misprint box opened by mistake. Choosing an answer saves it. **Enter never answers a misprint**, except from the box its correction is typed in: the keys stay on the line until one of the two is chosen.
**Note** **each line is saved by itself, and is refused where its text has changed since it was drawn**: a browser that refills its boxes by position after a crash puts one line's text in another's.
**Note** **a line whose reading is saved is the editor's and no other line is.** An answer about a misprint alone leaves the line whose it was. An answered question stays in view until the page is loaded again, and can be changed. A misprint the editor has ruled on shows whenever its page is open whole, on checked text too.
**Note** **`dismiss` is for what is no misprint to rule on**: the reader misread the line, or a box was filled by mistake. It leaves no ruling and is not asked again. An odd spelling the print really has is `meant as printed`.
**Note** **`misreading (speck)` is for a line the reader misread**, a speck taken for a full stop: in one save the line says what the correction does and the misprint is gone. Where the word stands on the line twice, or the line has been typed in already, it takes the line as typed. **`???`** puts a question aside that the editor cannot answer.
**Note** finishing takes the other lines as they stand, and the page is checked text, as a page a model read never is; with questions open it says how many first. It asks what `reading accept` asks of the scan and the notation, and none of what `reading check` asks a reader. It leads to the next page not yet checked.
**Note** a misprint, or a form meant as printed, is a ruling on a line of the text, so on a page not finished yet it waits with its line, and the line's reading is settled first.
**Note** a reader's own rulings on a page finished before `reading accept` took it are not brought in: accept it first to keep them.
```
--all            every open question, as with nothing named
--issues PATH    these lines instead: `PP-NNN:LINE what to look at` a line, `-` for stdin
--port N         this page's door onto the shared server [8731]
--font NAME      font of the boxes, before the standing fallbacks [Brill]
--font-size PX   size of their text [24]
--box-lines N    lines a box holds before it grows [1]
--root --json --toon --pager
```

### reading corrections [REF ...]
**Does** aggregates the character-level `proposal.json` → `decision.json` corrections across every answered line — what readers actually get wrong, ranked.
**Reads** every `review/*/` holding both files.
**Writes** —
**Exit** always 0 — measurement.
**Note** **an aggregate**: refs *scope* it and do not multiply it, so there is one report whether one page was named or forty, and `--all` is every page with both files. Its ref used to be a repeatable `--ref` flag, the one place in the CLI where naming a page was not a positional.

Opcodes come from difflib over **NFD** text, so a dropped combining mark ranks as an insert of the mark itself rather than as a replacement of its whole word — which is what makes the ranking legible: 37 dropped dots-below across eight pages collapse to one row instead of scattering over 37 nothing can match. An edit of 12 characters or more on either side reports as `<Nch> -> <Mch>`, since a whole-line retype would otherwise mint a row nothing will ever match again.

**The store spans this project's own history, so an unscoped run is not an error profile.** The leading class — 117 `'`→`ˊ` — is two pages keyed before a bare apostrophe became its own unconditional error, and cannot recur in that form; `--since 2026-07-31` leaves `i`→`ɪ` as the only recurring class, four times on three pages, which is the live picture and matches what `docs/decisions.md` claims about the residual. A page whose `decision.json` carries no `saved_at` is **excluded under `--since` and named in `skipped_unstamped`** rather than dropped, since a missing verdict must not draw in the same column as a clean one.

**It undercounts by construction**: `reading set`/`replace` overwrite the proposal in place, so a reader error a coordinator repaired *before* adjudication leaves no diff at all (`2-033`'s four bare `g` went that way). It measures what reached the adjudicator, never what the reader first wrote — and the earlier the loop catches a slip, the less of it appears here, which is the intended direction rather than a gap to close.
```
--all         every review/ page holding both files
--since T     only pages whose saved_at sorts at or after this: a duration back
              from now (30s, 5m, 2h, 1d, resolved in local time to match
              `saved_at`) or an ISO date. Unparseable is exit 2, never an empty
              report
--min N       drop changes seen fewer than N times [1]
--root --json --toon --pager
```

---

## text

The one text of a book, built from its lines (`harness/text.py`; the design is
`docs/text.md`). Nothing here writes a tracked file. `tei generate` builds the pages from it.

### text show PP-NNN [PP-NNN ...]
**Does** the page's text as built: one row per block with `kind`, `runs_on` (it goes on in the next page's) and `text`, words joined and corrections applied.
**Reads** what `text check` reads. **Writes** —. **Exit** always 0.
**Note** a word a page turn cuts is on the page it starts on, and not on the next.
```
--words   one row per word instead: what it reads, where it is printed, the join's verdict, and the print where an erratum corrected it
--all     every page with a text
--root --json --toon --pager
```

### text grep PATTERN [PP-NNN ...]
**Does** finds a regular expression in the finished text of every book: words a line end broke are whole, misprints corrected, notes and captions in. One row per hit: `book`, `page`, `line`, `rank`, the hit in its `text`, and `printed`, the print where an erratum corrected a word of it.
**Reads** what `text check` reads, for every book, or the one `--root` names; it runs from anywhere in the repo. Refs keep it to those pages. **Writes** `mz/text.json`, the text kept so that a second search need not build it (derived; gathered again when the text or the code changes). **Exit** 0, a search that found nothing included / 2 on a pattern that is no regular expression, a key no book has, or a page with no text.
**Note** **a paragraph is one string**, whole across line ends and page turns, so a phrase is found wherever the lines cut it. `^` and `$` are a paragraph's ends, and `.*` runs to the end of one. A hit stands on the line its first word starts on; a caption's line is its zone, `fig:002`.
**Note** a native form may be given by its key, as `{ke'let}`, `{chukchi:key}` for another book's, or typed as printed; `{2,4}` is still a count. Pattern and text are both NFD, and in `[…]` a letter with its mark counts as one.
**Note** **`scope` prints whatever was found.** `pages` were searched; `machine_read` of them nobody has read, their hits at rank `mz`; `not_text` are leaves ruled out of the text and not searched; `no_such_word` is a key the book has no word for. Running heads and folios are not in the text: `--print` has them.
**Note** plain letters that find nothing are answered with `spelled`: the marked words that have the same letters, by key (`kelet` finds `{ke'let}`).
**Note** not `reading lookup`, which says which checked spelling a reader means. The English of the *Materials* is not searched. `grep` over the XML is not this: a form can stand there in pieces, and is then not found.
```
PATTERN                a Python regular expression
--case-sensitive, -s   match case exactly [off: case is ignored]
--print                search the lines as they stand on the page, each by itself, misprints and running heads included
--root --json --toon --pager
```

### text check [PP-NNN ...]
**Does** the gate: puts each page's words back and compares them with its lines, so that every character printed is claimed once, in order. Lists every correction and transposition that could not be applied.
**Reads** `gt/ocr/`, `gt/zones/`, `gt/fig/` (`llm/` where the text publishes it), `gt/lines/`, `rulings/`, the dictionaries, the entity names. **Writes** —. **Exit** 0 clean / 1 on a character unaccounted for or a correction refused.
**Note** reads the whole book even for one page: how the book spells a word elsewhere decides a line-end hyphen. Seconds, not milliseconds.
```
--all  every page with a text
--root --json --toon --pager
```

---

## ruling

The rulings database, one for the workspace, in its `rulings/` (`harness/rulings_db.py`):
every judgement about a book that `tei generate` joins, the book in every key, and the
rounds of agents. Its tables: `language`, `dictionary`, `language_here`, `compound`,
`entity_link`, `misprint`, `line_swap`, `band`, `hyphen`, `page_join`, `note_runover`,
`as_printed`, `figure_number`, `reference_here`, `editorial_note`, `see_also`, `reference_pattern`, `picture_text`, and `doubt`, which is
a question for the editor and no ruling; what each says is `ruling about`. This reference writes a table as `rulings/language`.
**Everything reads the database**, in one query a run: a build keeps the rulings it started
with, whoever writes meanwhile. Where there is no database everything that needs one stops.

**Dolt tracks it, in the git repository's own remote**, under a ref no branch shows
(beside a small branch of Dolt's own, `__dolt_remote_info__`). `ruling push`
puts it there and `ruling create` in a clone fetches it; no git commit holds a ruling, and
going back to an older commit does not bring back its rulings.

`by` says who made a row, and `review` the highest reading over it has had: `mz`, only the
checks every row must pass to get in; `model:NAME`, a coordinator's; `ed`, the editor's yes.
Changing a row sets it back to `mz`. Only `ed` raises a row's rank on the page, `#llm` to
`#gt`; nothing is held back for being unread. A row is called `ratified` where `review` is `ed`, else
`proposed`. A TABLE is one
of those named above. A ROW is what it judges, `/` between the parts, a form by its key:
`ke'let`; `mz_1-147_l8/Toy`; `ruling list` prints each one's.

**One caller at a time.** Every action queues on a lock, so any number of agents may write at
once and each waits its turn. From a second checkout of the repository, all write to the
first one's database.

### ruling open [REF ...]
**Does** counts what the text of these pages leaves open for a ruling, a row a kind: how many questions, on how many pages, the first of them, and what is asked. Then how many rows are `doubted` (`ruling doubts`) and how many are `unread` (`ruling review`). With `--kind`, the questions themselves, each by the `row` its answer goes by.

| kind | the question | its answer goes in |
|---|---|---|
| `band` | what a `MainZone-Other` band no ruling answers is: its first and last line, its text, `seen`, and `small`, whether its lines stand as close as an extract's small type (under 0.88 of the body's step on the nearest pages; blank for one line) | `band`, or a structure patch |
| `page_join` | whether something runs across the turn before this page, where the measured indent of its first line (`opens`) and the zone label do not settle it | `page_join` |
| `note_runover` | whether foot-text with no marker runs on from the page before | `note_runover` |
| `compound` | which part of a hyphened native word that is also an English word is not native | `compound` |
| `word` | what language a native word is in, what the book says it means, or, where a page's reader noted more than its rows hold, a second look (`wants`) | `language`, `dictionary` |
| `hyphen` | whether the hyphen a line end left belongs to its word: with how the workspace's books print the word and its two halves away from a line end | `hyphen` |
| `spelling` | whether a word no dictionary and no store has is what the book prints. No agent is sent these | `as_printed` |
| `which_entry` | which entry a name means on its line, where no rule may say: its spelling is marked as meaning other things too, several entries have it, it is part of a longer native name, or the print sets a hyphen the entry has not. `entries` are the ones it could be | `entity_link` |
| `no_entry` | what entry a name should have that none covers in this book: a capital that opens no sentence, on a word the book never prints small, or several together; a Latin name of two words; a spelling an entry has for another book alone; a word the dictionary calls a place, a people, an animal or a plant, or whose meaning is an entry's name. `why` says which rule found it (`text`, `latin`, `other book`, `dictionary`), `entries` the ones it may belong to, `spellings` its other forms | an entry's file; or `entity_link` with no line, `none`: it needs no entry, in the whole book |
| `picture_text` | what a picture nobody has described shows, for a reader who cannot see it: each box of a figure on these pages, and with `--all` each picture an entry, an annotation, a chapter or a cover has | `rulings/picture_text` |

**Reads** every store `tei generate` reads, the book's text and captions, `review/PP-NNN/proposal.json`, and for `hyphen` every text of the workspace. **Writes** —. **Exit** 0.
**Note** **each list is asked again on every run**, of the generator or of the detector whose question it is, so an answered question is gone from it and nothing keeps a second record. A band the ToC or a ruling resolved is not here; a turn is `generate.seam_verdict` answering "unsettled". **By word, because the question is the word's**: a spelling is asked about under its word, and a word whose dictionary row says, in its `note` alone, that the book says nothing of it is not asked about again unless a page's reader noted something.
**Note** **what finds a name misses those spelled like any other word**: a man called Wolf, or the wolverene. A name ruled to need no entry stops counting once an entry has it, and `ruling check` lists the row as dead.
**Note** **a flag is not a verdict.** Chukchee has `ran` ("house"), `not` ("land"), `Ot`, `kama`: of the first 39 compounds listed 12 were half English. For a hyphen, a set word (`новорожденный`) is weaker evidence than a free formation (`ново-надѣтой`), and where the books set both the hyphen stays as printed (the editor, 2026-12-26).
```
--kind {band,page_join,note_runover,compound,word,hyphen,spelling,which_entry,no_entry,picture_text}  list the questions of this kind, each by the name its answer goes by [counts]
--all  every page with a text, and every leaf with a caption
--root --json --toon --pager
```

### ruling queue ROUND [REF ...]
**Does** cuts the open questions of these pages into batches for a new round of agents, and prints on stderr the prompt to send to each, one text for every agent of a kind. A `layout` batch is a run of about 20 pages, never parted at a turn that is asked about; a `word` batch is at most 20 words with every line each stands on, the hyphens shared out among them; an `entry` batch is at most 20 names, those that may be one thing kept together, each with every line it stands on, and lines whose name several entries have; a `picture` batch is at most 20 pictures, and one with no file here is dealt to nobody and named on stderr. All are kept short enough to be printed whole, but for a name with very many lines.
**Reads** what `ruling open` reads. **Writes** with `--commit`: `review/_rounds/ROUND/`, ignored, and the round in the database. **Exit** 0; 1 where the round is queued already.
**Note** **the batches are kept as they were cut**, so an agent may start at any time and has the questions it was meant to have. A question that another round has waiting or out is left to it, and counted on stderr. Any number of rounds may run at once.
```
--what TEXT  what the round is sent to do (required)
--agent {layout,word,entry,picture}  which agents the round is for; may be given twice. `entry` goes after `word`, since it starts from what a word is said to mean, and is told on stderr how many have no meaning yet; `picture` says what each picture shows, those of the entries too with `--all` [layout and word]
--names FILE  with `--agent entry`, ask of these names only, one on a line as `ruling open --kind no_entry` has them, a native one as its `{key}`; `#` begins a comment. A name nothing is asked of is refused [every name]
--by WHO     what the agents run on, `model:NAME` (required)
--all        every page with a text, and every leaf with a caption
--commit     open the round and queue it; report otherwise
--root --json --toon --pager
```

### ruling claim ROUND {layout|word|entry|picture}
**Does** takes the round's next batch, for the agent that runs it, and prints it whole: the file its rows are written in, the command that puts them in the database, and its questions, by kind. Every native form is named by its key. A picture's `look` is a copy to open, 1200 pixels at most.
**Reads** `review/_rounds/ROUND/`. **Writes** the claim there, and those copies in `scratch/rulings/`. **Exit** 0; 1 where every batch is taken.
```
AGENT       layout, word, entry, picture
--batch ID  that batch, and no other [the next]
--root --json --toon --pager
```

### ruling reconcile [ROUND]
**Does** says what came back of a round: each batch `waiting`, `out` with an agent or `back`, how many questions it was given, how many are `open` still, and which are `left`. Then whether the round is finished: every batch back and every row read over. Without ROUND, every round, with how many of its rows stand, how many are unread and what went wrong in it.
**Reads** the database, `review/_rounds/`, what `ruling open` reads. **Writes** with `--commit`, the faults, the release or the withdrawal. **Exit** 0 where the round is finished; 1 where it is not. Bare, 0.
**Note** a batch is back once `ruling add --round ROUND --commit` has taken in the file `ruling claim` named for it.
```
--faults TEXT  say what kept going wrong in the round
--release      offer again each batch that was taken and has not come back, once its agent is known to be gone
--withdraw    take out of the round each batch no agent has taken; what it asks is open to another round
--commit       write the faults, release, or withdraw; report otherwise
--root --json --toon --pager
```

### ruling review [ROUND]
**Does** a coordinator's reading of what a round wrote, row by row. Without `--answers`, hands over the next rows nobody has read, each with what it says and `at`, the places in the book it rests on: where its quote stands, and up to three places the form does. The doubtful come first, `look` saying why: a language left undetermined, a form tied to another as its spelling, a `ckt` ruling on a form with a letter rare among forms ruled Chukchee or beside another people's name, a quote more than three rows share. Questions, not verdicts. The entries and spellings the round filed (`entity add`) come first, as `entry` and `spelling` rows: an entry with its spellings, and up to eight of the `lines` they stand on.
With `--answers`, takes in the coordinator's file, all of it or none:
- `table | row | says`: `right`, or `drop` to take the row out;
- a row that should say something else, in a table of its own kind (`ruling add` has the headers): it replaces the one there, and is read; for an entry or a spelling, one of `entity add`'s tables with the columns that change;
- `about | named | answer | note`, a doubt: the row is left for the editor, and is read.

**Reads** the database, `edition/entities/`, the book's text. **Writes** the database and the entries, with `--commit`. **Exit** 0; 1 where an answer is refused, and then none is taken in: `drop` of an entry something points to, or of an approved one, is; 2 for `--by ed`, whose yes is `ruling answer`.
**Note** **a row nobody names stays unread**: nothing marks a round, or a table, at once. Nothing waits for it either, since an unread row is on the page meanwhile at `#llm`, and reading it over raises no rank. Nobody is handed, or may pass, a row they wrote; a coordinator on the model the agents ran on gives its name a suffix (`model:NAME/reads`). Never run by a dispatched agent.
```
--by WHO        who is reading, `model:NAME`. Nobody is handed a row they wrote (required)
--answers FILE  what they say of the rows [none]
--share K/N     this coordinator's part of the rows, where N read a round between them [1/1]
--size N        how many rows to hand over [40]
--commit        write the answers; report otherwise
--root --json --toon --pager
```

### ruling twice
**Does** has a random share of the words ruled again, by an agent that sees nothing of the first ruling, and says how many errors get past the coordinator. Drawn: `read_twice` in `project.json`, as a share of the words a model ruled and a coordinator has read; fixed by the word, so nobody can draw again. Reports how many are drawn, ruled `twice`, how many `differ`, how many of those the editor has yet to settle (`open`), and how often the first ruling was `wrong`.
**Reads** the database, `data/rulings_twice.json`. **Writes** with `--commit`: once every batch is back, both rulings of each word in `data/rulings_twice.json` and a doubt for each difference; else, where none is out, a copy of the book under `scratch/` whose database lacks the drawn words, a round over them in it, and the prompt on stderr. **Exit** 0.
**Note** two rulings differ in language, in the word they tie it to, or where neither gloss holds the other; how each describes a word is no difference. An error both make is not seen, so the rate is a floor.
```
--by WHO  what the second agents run on, `model:NAME`; wanted to lay a round out
--commit  bring in the second rulings once every batch is back; where none is out, lay out a copy and print the prompt to send. Report otherwise
--root --json --toon --pager
```

### ruling doubts
**Does** lists what the agents and the coordinator leave for the editor, a row once: what `stands`, who made it and who has read it, what each of them would say and why (`said`), and the places it rests on. A row with nothing under `stands` has no ruling yet.
**Reads** the database, the book's text. **Writes** —. **Exit** 0.
```
--root --json --toon --pager
```

### ruling answer TABLE ROW...
**Does** the editor's answer, in any table. Bare, the rows are right as they stand, and `by` goes on saying who proposed each; with `--set` they say that, are the editor's, and are made where there was none. Whatever was doubted of a row goes with the answer. **The editor's word, never a dispatched agent's.** Examples:

    ruling answer language "ke'let" --set lang=ckt
    ruling answer page_join 1-100 --set ruling=continues --note "opens mid-sentence"
    ruling answer misprint 1-101/teh --set corrected=the
    ruling answer line_swap mz_1-349_l3/mz_1-349_l4

**Reads** the database, the book's text. **Writes** the database, with `--commit`. **Exit** 0; 1 where any row is refused, and then none is written.
**Note** **a misprint is what the compositor got wrong.** The page keeps the print in `<sic>` and sets the correction in `<corr>`. What a recognizer misread is a correction to `gt/ocr/`, and so is a letter the type wore down: `1-046`'s "reguiarly" is an abraded l. `printed` must stand once on its line, read as the edition sets it: a word broken over a line end is whole on the line it starts on. Named by its page, it is found where one line prints it, and otherwise the lines that do are listed.
**Note** **a gloss is the book's own words**, and is refused where the book does not print them, the editor's as an agent's; what the editor says of a word is its `description`, and at length, for its card, its `remark`.
**Note** **a page turn has three answers**, for two questions: does the element run across, and does its unit, a quotation's paragraph, a list's item, a table's row? `continues` is yes to both, `resumes` yes and no, `fresh` no. It overrides what the page's own signs say, so a model's wants a note.
**Note** **two swapped lines are two consecutive lines of one block**, `first` the one the print sets above. The page keeps the print's order and states the reading order beside it (`<listTranspose>`).
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, reference_here, editorial_note, see_also, reference_pattern, picture_text, doubt
--set COLUMN=VALUE  what a column should say; may be given several times. `ruling about TABLE` lists them [as it stands]
--note TEXT         kept with the row [as it stands]
--dismiss           take away what is doubted of it, and rule nothing
--commit            write it; report otherwise
--root --json --toon --pager
```

### ruling note PP-NNN
**Does** sets a short note of the editor's below a paragraph, a footnote or a table's cell of any book, quoting the words it follows: an `editorial_note` row, the editor's own as `ed` and a draft as a model. The words are the book's as the edition reads it, or its English translation's; the note is on the one block of the page that has them. The view shows it as **Ed.**, or, a draft, marked as awaiting the editor (`ruling answer`). No page file or translation is touched, so no revision of either drops it.
**Reads** `tei/`, `edition/translations/`, the database. **Writes** the database, table `editorial_note`, with `--commit`. **Exit** 0; 1 where no block of the page has the words, or several do, or another note stands there (`ruling change` replaces it); 2 where `--by` is neither `ed` nor `model:NAME`.
**Note** **not an annotation**: those link a page to something outside it, a source or the state of a question, and are long. The English screen (`translation edit`) hangs the same note on words selected in the English.
**Note** a `[[class:slug]]` in it links an entry. `ruling check` lists a note whose words or whose paragraph are gone, which shows still at its block's end, and exits 1 for one that links to no entry.
```
--after TEXT the words the note follows; one block of the page has them (required)
--says TEXT  the note (required)
--by WHO     `ed` for the editor's own, or `model:NAME` for a model's draft (required)
--commit     write the row; report otherwise
--root --json --toon --pager
```

### ruling see PP-NNN
**Does** sets a line below a paragraph, a footnote or a table's cell of any book that leads to where its matter is told: a `see_also` row. The view shows `* See The Chukchee, Chapter XXI, section “Eskimo Wars”, p. 656 ↗`, a link, or, a model's, marked as awaiting the editor (`ruling answer`). The chapter, the section and the page are read off the other book as the page is drawn (`harness/see_also.py`).
**Reads** `tei/`, `edition/translations/`, `edition/toc.json` of the book it leads to, the database. **Writes** the database, table `see_also`, with `--commit`. **Exit** 0; 1 where no block of the page has the words, or several do, or the place is in no book of the workspace; 2 where `--by` is neither `ed` nor `model:NAME`.
**Note** for a place that explains what is told here, not for every mention. What needs saying in words is a note (`ruling note`). `ruling check` lists a line whose paragraph is gone, and exits 1 for one that leads nowhere. The EPUB and the PDF do not have them.
```
--after TEXT words of the paragraph; one block of the page has them (required)
--to PLACE   a section, `chukchi:chXXI.8`, by its id in that book's Contents; or a page, `chukchi-3-120` (required)
--by WHO     `ed` for the editor's own, or `model:NAME` for a model's proposal (required)
--commit     write the row; report otherwise
--root --json --toon --pager
```

### ruling edit [REF ...]
**Does** the rulings screen, on 127.0.0.1 (`harness/cards.py`, `harness/web/ruling.py`): one question after another, each with the places in the book that decide it, its strip of the scan where that helps, how the rest of the book uses the word, what stands and who made it, and what the agents would say and why. The doubts come first (`ruling doubts`), then everything the text leaves open (`ruling open`), to show whole or a list at a time. **It needs no round before it**: with no agent's row in the database it is the whole step by hand.
**Reads** the database, `edition/entities/`, the book's text, `scans/`. **Writes** the database, as each question is answered: what `ruling answer` writes; and `edition/entities/`, where a name is given its entry. **Exit** 0.
**Note** **a name with no entry** is given one that is there, by a press where it is like the name or by its `class:slug`; or a new one, by typing a `class:slug` nothing has, with what it is called, what it is inside and what it is; or none. How its lines link is `everywhere`, `once a page` or `ask on each line`. The entry is the editor's, approved as it is saved; the pages link it when they are next built (`tei generate`).
**Note** **the doubts show at once**, and each list fills as the book is gone through for it; what is on the screen stays where it is.
**Note** **by key**: up and down move from question to question; `alt` with the letter a button shows gives that answer and goes on; Enter saves what is typed in a question's boxes and goes on; `alt-l` dismisses; `ctrl-s` saves everything typed; `alt-o` opens the page in the reading screen, at the line. Letters are typed as in `reading edit`.
**Note** **"the book calls it"** lists every quoted meaning the whole book sets beside the word, each a button that puts it in the box. A meaning without quotation marks is not on it.
**Note** **the book's words come off an excerpt**: over quoted words, or words selected in one, an offer stands above them to put them in the box for the book's words, in place of what is there or added to it. They go in as the text has them, a word broken at a line's end whole.
**Note** **a word may be of several languages**: tick each. "none" and "undetermined" stand alone. A language with no box is typed by its code (`ckt ru`).
**Note** **a plural, a genitive and the like is filed under its word with a tag** (`#plural`), and the page says "plural of X" and what X means; "the book's words" is then only for what it means beyond that. The tags are `harness/tags.py`'s; one with no box is typed.
**Note** **a word another book has is filed under that book's**: "the same word in another book" offers those the correspondence table finds, and any other is typed, `chukchi:` and its key. Each book's card then shows what the other says of it.
**Note** **dismissing a doubt takes it away and leaves the row as it is.** A question nobody doubts only goes off the screen: it is still open the next time.
**Note** an answer that is refused stays on its question with the reason. A word's language and its meaning are two rows and one question, so one can be saved and the other refused.
**Note** a table, a list, verse or a dialogue is `ruling patch`'s, and a word misread or a note's lost marker is `reading edit`'s: the question says so.
```
--all            every page, as with none named
--kind {doubt,word,band,page_join,note_runover,compound,hyphen,which_entry,no_entry,spelling,picture_text}  this list alone [every one]
--port N         this page's door onto the shared server [8735]
--font NAME      font of the boxes, before the standing fallbacks [Brill]
--font-size PX   size of their text [24]
--root --json --toon --pager
```

### ruling patch [REF ...]
**Does** lists every `MainZone-Other` band a structure patch could set — each one no block ruling answers — with its anchor (`ref`, `first`, `last`, `seen`), its patch in `tei/patches/` if any and what the generator did with it (`state`: `spliced`, `refused: …`, `none`), and its draft in `review/PP-NNN/patches/` if any, checked as the store would check it (`check`: `ok`, `malformed: …`, `refused: …`, `stale: …` where the band has moved under the draft since it was written). A footnote or a caption takes a patch too, for its paragraphs, a list or a table; most are one paragraph, so one is listed only where it has a patch or a draft, or `--at` names it. `--by` writes a skeleton draft for each band holding neither a spliced patch nor a draft: the band's anchor at the rank `--by` implies, and its text as the generator builds it in one `<p>` — which the store refuses, so a skeleton nobody edited cannot be installed; for a refused patch, a copy of its file to revise. `--commit` installs each draft whose check is `ok` and removes it from `review/`. In a book glossed word by word (`interlinear` in `project.json`) a glossed block's draft comes whole, each gloss pointing at the word it stands under on the scan, and is ready to install once looked at.
**Reads** `tei/patches/`, `review/PP-NNN/patches/`, and every store `tei generate` reads.
**Writes** drafts in `review/PP-NNN/patches/` (ignored), with `--by` — a bare skeleton the band has moved under is drafted again, an edited draft is left and reported `stale`; `tei/patches/<first>.xml`, with `--commit`.
**Exit** 1 when a draft's check fails, or a patch in `tei/patches/` does not load; 0 otherwise.
**Note** **a patch says where the band's text breaks, never what it says.** `patch.splice` lays the generator's own marked-up text — Tier-1 forms, entity links, figure references, a run-in head — into the patch's elements and keeps none of the patch's characters. It refuses where the patch's text, whitespace aside, is not the band's in order (a word is `gt/ocr/`'s to correct, and so is an order: `lines move`). **An installed patch follows a line corrected since**: where the correction stands inside one cell the page keeps its layout, and `ruling check` lists the patch as moved; where it could belong to either of two cells, runs over a boundary, empties a cell or changes more than a quarter of the text, the band goes back to asking. A draft is held to the letter. It refuses too where something the generator marked would be cut in two by a cell. A phrase of the dictionary gives way instead: an interlinear gloss takes it apart, and it goes unmarked there. In a caption, `<p>` words stand bare, since a `<figDesc>` takes a list and no paragraph. Note markers are wrapped afterwards, in whatever cell they fall.
**Note** **what a patch may hold**: at its top `table`, `list`, `lg`, `sp` or `closer`, with `p` or `quote` beside them; one of the five, or several paragraphs, since a band that is one paragraph is a `rulings/band` row; inside, `row cell head item label l speaker trailer signed dateline p quote seg`, with only `@n @type @rend @role @rows @cols`, and `@xml:id @corresp` on a `seg` alone. Those two are an interlinear text's alignment (`<lg type="interlinear">`, `3-135`): a gloss `<seg corresp="#w4">` points at the source word `<seg xml:id="w4">` it is printed under. The ids are the patch's own, plain names each used once and each pointed at. The splice prefixes them with the patch's file, and the generator mints the page's positional `seg-PP-NNN-k` on the finished page (`ids`), pointers with them. The text stays in printed order. No `@resp` or `@source`: the generator writes each top-level element at the patch's rank (`#llm` proposed, `#gt` ratified) naming its file, and `tei validate` re-derives both. A model's draft enters at `proposed`; a human ratifies by changing the word in the file.
```
--by WHO  write a skeleton draft for each band holding neither a spliced patch nor a draft, as `ed` or `model:NAME` — a refused patch's file is copied for revision [none]
--at LINE  a footnote too, by the `@ID` of its first line (`lines list`), or a caption, by its box (`fig_2-030_002`). Repeatable [none]
--commit  install each draft that passes into tei/patches/ and remove it from review/; a model's at proposed only
--all     every page holding both gt/ocr/ and gt/zones/
--root --json --toon --pager
```

### ruling check
**Does** lists every ruling `tei generate` joins whose anchor no longer resolves, with a count of the live rows out of all per kind (`95/95 live`): a hyphen ruling no line-end break folds to, a note ruling whose line heads no markerless note, a language form no Tier-1 handle is, an override whose line no longer carries its form, a block ruling whose two end lines no unresolved band runs between, a seam ruling with no text page before its page to join, a patch whose band no unresolved band is or whose splice the generator refused, an erratum whose line does not print its string once, a spelling ruled as printed its line no longer prints, a figure number whose box is gone, an occurrence ruling no unlinked hit of its form starts on its line, one naming an entry for a form inside a longer native name, or an editor's note whose words or paragraph are gone. Under `moved`, the block rulings, patches, page joins, line swaps and note runovers that still apply but whose band's `seen` is no longer the one they were ruled on; and the occurrence rulings whose form an entry answers to now that did not then, approved or not: `seen` gives the entries then and now.
**Reads** `rulings/hyphen`, `rulings/note_runover`, `rulings/band`, `rulings/page_join`, `rulings/misprint`, `rulings/line_swap`, `rulings/entity_link`, `rulings/language`, `rulings/language_here`, `rulings/reference_pattern`, `rulings/reference_here`, `rulings/as_printed`, `rulings/figure_number`, `rulings/editorial_note`, `tei/patches/`, `tei/`, `edition/translations/`, and every store `tei generate` reads.
**Writes** —
**Exit** 1 on a dead override, erratum, transposition, figure number or reference ruling, an editor's note linking to no entry, or on a ruling table that does not parse; 0 otherwise, dead report-only rows included.
**Note** **the generator is the witness of "applies".** Every generatable page is built in memory with a collector, and a ruling is live where the rule that reads it reached it. A second derivation of the same question here could agree with itself and not with the page. That is also why it takes no refs: a ruling is consulted on whichever page reaches it, and a narrower scope would read live rows as dead.
**Note** **what a dead row costs decides whether it gates.** A dead hyphen, note or form row applies to nothing, and its question comes back on its own: `ruling open` lists the form again, the note comment returns. **A dead override does not ask again — it answers differently**, because lookup falls through to the form table, which is the answer the override was written to correct. That exits 1.
```
--root --json --toon --pager
```

### ruling create
**Does** fetches the database from the git remote `origin`: all a clone runs. Where the repository has no remote it makes one with no rows. One that is there is brought up to date: the tables it lacks, an older one's columns, and for each link ruled before its `seen` was kept, the entries its form could mean today.
**Reads** the git remote. **Writes** `rulings/`, with `--commit`; git ignores it. **Exit** 0; 2 where the remote holds no rulings, which is never taken for a book that has none.
```
--empty   make one with no rulings in it, for a new workspace whose remote has none
--commit  fetch or make it; report otherwise
--root --json --toon --pager
```

### ruling push
**Does** puts the database in the git remote `origin`, history and all; `changes` counts what it had not. The branches are left alone. **The editor's to run**, like any push.
**Reads** the database. **Writes** the git remote, with `--commit`. **Exit** 0; 2 where the remote has rulings this database has not (`ruling pull`).
```
--commit  push; report otherwise
--root --json --toon --pager
```

### ruling pull
**Does** takes in the rulings the git remote has and this database has not; `changes` counts them. Rows both sides changed are merged column by column; where one column says two things, nothing at all is taken in.
**Reads** the git remote. **Writes** the database, with `--commit`. **Exit** 0; 2 where the two differ on one answer.
```
--commit  take them in; report otherwise
--root --json --toon --pager
```

### ruling about [TABLE]
**Does** says what a table's rows judge and what each column holds; every table without one named.
**Reads** nothing. **Writes** —. **Exit** 0.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, reference_here, editorial_note, see_also, reference_pattern, picture_text, doubt
--root --json --toon --pager
```

### ruling add FILE...
**Does** puts a batch in, whole or not at all, `proposed` unless `--by ed`. A FILE is markdown tables, each known by its header: `form | lang | note`; `form | word | tags | same_as | gloss | description | note`, any of them but `form` left out; `line | form | lang | note`; `form | part | note`; `line | form | entity | note` (what a name means on its line; with the line blank and `none`, that it needs no entry); `line | printed | corrected | note`; `first | second | note` (two swapped lines); `first | last | kind | seen | note` (a band, as `ruling open --kind band` lists it); `word | ruling | note`, `close`, `keep` or `join`; `page | ruling | note`, `continues`, `resumes` or `fresh`; `line | note` (a note running over); `line | form | note` (a spelling as printed); `page | box | number | note` (a picture's figure, several for a box round several, or `none`); `page | cites | means | note` (what one page's reference means: a footnote, `note-PP-NNN-N`, or `none` for another work's); `page | src | after | says | note` (an editor's note); `kind | name | pattern | note` (how the book prints a reference: a regular expression, a `|` inside it written `\|`, a kind's rows all in one batch); `about | named | answer | note` (a doubt, for the editor). `lang` needs a note quoting the book in straight double quotes; `gloss` is the book's own words; a meaning needs its form's language ruled, here, in the batch or by a ratified alias, and a `word` that has a row and is no spelling itself. A row whose place could not take it is refused: a line the page has not, a misprint its line does not print once, two lines that do not follow each other, an entity with no entry.
**Reads** the files, the book's text. **Writes** the database, with `--commit`: one commit under the maker's name. **Exit** 0; 1 where any row is refused, and then none is written.
**Note** **a native word is written as its key, never in its own letters**: `| {Ai'g.i_nto} | ckt | "the tale of {Ai'g.i_nto}" |`, in a note as in a form (Conventions). Typed outright it is refused, and the refusal gives the key. Every line of a table stands between pipes: without them it is no table, and the count is `new: 0` with no error.
**Note** the same answer as a row already there is counted `same` and is no error; a description in other words is the same answer, and the first stays. A dictionary row that says nothing yet, there because spellings name it, is filled. A different one is refused with the row that is there. **A page join, a swap and a runover keep a fingerprint of the lines they were ruled on**, `seen`, taken as the row is written; `ruling check` lists one whose text has changed since, and the same row through `ruling change`, or the editor's `ruling answer`, says it was looked at again. A name's link on its line keeps the entries its form could mean in the same way, `none` where there was none. `elsewhere` lists what another book rules for the same letters: to be looked at, never applied.
```
--by WHO    whose rows these are: `model:NAME`, or `ed` for the editor's own, which a dispatched agent never gives (required)
--round ID  the round this batch belongs to, which `ruling queue` opened [none]
--commit    write the rows; report otherwise
--root --json --toon --pager
```

### ruling change FILE...
**Does** replaces rows already there, from the same tables `ruling add` takes. A column the table leaves out stays as it is; a blank cell blanks it. The row's `by` becomes WHO. A ratified row changes only `--by ed`.
**Reads** and **Writes** as `ruling add`. **Exit** 0; 1 where any row is refused or not there, and then none is written.
```
--by WHO    whose rows these are: `model:NAME`, or `ed` for the editor's own, which a dispatched agent never gives (required)
--round ID  the round this batch belongs to, which `ruling queue` opened [none]
--commit    write the rows; report otherwise
--root --json --toon --pager
```

### ruling withdraw TABLE ROW...
**Does** takes rows out, so that their questions are asked again; the log keeps them. A ratified row goes only `--by ed`, and a word only with the spellings that name it.
**Reads** the database. **Writes** it, with `--commit`. **Exit** 0; 1 where any row is refused or not there, and then none is taken out.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, reference_here, editorial_note, see_also, reference_pattern, picture_text, doubt
--by WHO  whose rows these are: `model:NAME`, or `ed` for the editor's own, which a dispatched agent never gives (required)
--commit  take them out; report otherwise
--root --json --toon --pager
```

### ruling undo
**Does** takes back the last save of rulings or issues, all that one press or one command saved, and builds again the pages it reached. The books share one database, so it may be another book's: it says whose. **The editor's to run.**
**Reads** the database, `edition/entities/`, the text. **Writes** the database and `tei/`, with `--commit`. **Exit** 0; 1 where it may not be taken back, and nothing is.
**Note** a save that was not pushed leaves the history, as if it had never been. One that was pushed is undone by a new save, and its old text stays public. Run again, it goes one save further back.
**Note** it stops at a save somebody else made, at a `pull`, at the database's upkeep, at one another save came into the middle of, and at a save that also wrote a file, naming it: a line's reading, a block's English, a page's zones, a spelling added to an entry or an entry's new name. A page that cannot be built afterwards is named, and the save is undone all the same.
```
--commit  take it back; report otherwise
--root --json --toon --pager
```

### ruling list [TABLE]
**Does** this book's rows of one table, `row` being the name the other actions take. Without a TABLE, how many rows each table has by who made them (`by`) and who has read them over (`review`); one with none is not listed.
**Reads** the database. **Writes** nothing. **Exit** 0.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, reference_here, editorial_note, see_also, reference_pattern, picture_text, doubt
--review {mz,model,ed}  only the rows nobody has read over, a coordinator has, or the editor has ratified [all]
--round ID              only the rows this round put in or changed [all]
--books                 count every book of the workspace, each by itself; takes no TABLE [this one]
--root --json --toon --pager
```

### ruling query SQL
**Does** answers one SQL `select` over the rulings of every book, so that one exact question need not load a table: `select l.book, l.lang, count(*) n from language l left join dictionary d using (book, form) where d.form is null group by 1, 2`. The tables are those above, their columns the ones `ruling about` gives, with `book` (a text's stem) before them. A form is written `{key}`, quoted or not, and answered by its key, in the columns `form`, `word`, `part` and `printed`.
**Reads** a copy of the database, so nothing it is asked can change the rulings. **Writes** nothing. **Exit** 0; 2 where it is no `select`, or no SQL.
```
--root --json --toon --pager
```

### ruling log TABLE ROW
**Does** everything one row has said, oldest first: when, what was done, the answer, who made it, and the commit's message.
**Reads** the database's history, which is this machine's alone. **Writes** nothing. **Exit** 0; 2 where there is and was no such row.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, reference_here, editorial_note, see_also, reference_pattern, picture_text, doubt
--root --json --toon --pager
```

---

## entity

The encyclopedia: one markdown file for each entry, `edition/entities/<class>/<slug>.md`,
identified as `class:slug`, which is what every `@ref` holds. Its spellings are what `tei
generate` links by. The file, the classes and the rule for a link are `docs/edition.md`'s; what
earns an entry is `.claude/agents/entry-agent.md`'s. Every action that writes waits for
`--commit`.

### entity alias ID FORM
**Does** adds one spelling to an entry that is there, written into the file as its key, and builds again every page whose text has it, listing those that changed: a second entry's claim can turn a name's link into the card that lists both.
**Reads** `edition/entities/`, `tei/`, and the text of every book a key names. **Writes** the entry, and under `--commit` those pages. **Exit** 0, or 2 on a refusal: a form listed twice, one the dictionary files under a name the entry lists (file it there, `ruling add`), a bad `--lang`.
```
--by WHO  who writes it: `ed` for the editor, or `model:NAME`. Required
--lang CODE  the language the form is a name in, from `harness/langs.py` [unstated]
--auto {yes,once,no,unprinted}  how widely a rule may link the form: `yes` every occurrence, `once` the first on each page and the rest bare, `no` never and a reader is asked on every hit; `unprinted`, a name no book here prints, never looked for [no]
--note TEXT  the note cell, shown to a reader: what else the form means, or what kind of spelling it is
--shared  put the row in `## aliases`, which every text reads, rather than this text's `## aliases: STEM` [off]
--commit  write it; without this the row is reported and not added
--root --json --toon --pager
```
**Note** FORM and `--note` are prose under the rule for names (Conventions): `{Kulu'c^i}` for a form in a book's notation, a plain word as itself.
**Note** **give the lowest case the book sets**: a row is reached by every case above its own and by none below (`docs/edition.md`, "How a form is matched").
**Note** `licensed` says whether a rule may now link the form: one entry's claim on it stands, and that is not `auto: no`.

### entity describe FILE...
**Does** gives many entries the descriptions a table has for them, whole or not at all, and prints each old beside new. The table is `entry | description`, in the store's own writing (`{key}`, `[[place:uelen]]`, `chukchi-1-044`); a blank cell leaves the entry without one.
**Reads** the tables, `edition/entities/`. **Writes** the entries, under `--commit`. No page shows a description, so none is built. **Exit** 0; 1 where anything is refused, and then nothing is written.
```
--commit  write it; without this the change is reported and not made
--root --json --toon --pager
```
**Note** an entry keeps who wrote it and who has read it: the table is what the editor has seen and agreed to.
**Note** refused: an entry that is not there or is named twice, a card (`disambig:`), and whatever `entity check` would find wrong afterwards.

### entity new ID
**Does** makes an entry, its `by` whoever writes it: the editor's own is approved, a model's is read by nobody yet. Its description is left `(unwritten)`.
**Reads** `edition/entities/`. **Writes** `edition/entities/<class>/<slug>.md` under `--commit`. **Exit** 0, or 1 if the entry is there already.
```
--by WHO  who writes it: `ed` for the editor, or `model:NAME`. Required
--canonical NAME  the display name, written into the heading. Not a spelling unless you also pass it as one. Required
--alias FORM  a form that means this entity, added at `auto: no`. Repeatable. A form in a book's notation is `{key}`; one no book prints, `{=…}`
--lang CODE  the language every `--alias` on this run is a name in [unstated]
--within ID  the place, land, river or water this one is inside, `class:slug`
--part-of ID  what this entity belongs to: a people of a people, a work of a larger work
--geo MEMBER  where this entity is: a point `LAT LON`, a shape in `edition/geo/` `kind:slug` (`geo list` names them), or another entity `class:slug` whose extent it takes. Repeatable
--authority KEY  the entry in `edition/authorities.json` this entity is the work of, e.g. `steller1774`
--commit  write it; without this the file is reported and not created
--root --json --toon --pager
```

### entity locate ID
**Does** sets or replaces an entry's `geo:` members, its `frame:`, or both. **A human's act**: that a name Bogoras wrote in 1904 is this point or that polygon is an assertion about the world. What there is to locate is `entity open --kind position`.
**Reads** `edition/entities/`, `edition/geo/index.json`. **Writes** the named file under `--commit`. **Exit** 0, or 1 if the entity does not exist.
```
--geo MEMBER  a point `LAT LON`, two decimal degrees, west negative; or a shape in `edition/geo/` `kind:slug`; or another entity `class:slug`, whose extent this one takes. Repeatable, and it **replaces rather than appends**: every `--geo` on one run is the complete new list
--frame "W S E N"  where the map should look, four decimal degrees, longitude first; east may exceed 180. `geo bounds` measures one
--commit  write it; without this the change is reported and not made
--root --json --toon --pager
```
**Note** at least one of the two is required. `was` shows the members a run displaces.
**Note** **`--geo` is where the thing is, `--frame` where the map looks**: a frame overrides the one that would be derived for this entry's map and nothing else.

### entity check
**Does** the store's gate. An error: a file that does not parse; a native word that is no key, or names no word (Conventions); an unknown class or language; a heading that disagrees with its directory or file name; a `within:`, `part-of:` or `geo:` that resolves to nothing or runs in a circle, or a `within:` between classes that are not geographic; a form linked by rule for two entities at once; a spelling listed beside the name the dictionary files it under (`docs/edition.md`, "An entry lists a name once"); a `[[link]]` to nothing; a row of the picture ledger that is incomplete or under a licence the card cannot attribute. It reports without failing: forms several entries claim, spellings with no language, pictures not yet fetched, and descriptions that name a file or command a reader would be shown (`apparatus_mentions`).
**Reads** `edition/entities/`, its `disambig/` card files, `edition/geo/index.json`, `edition/entity-images.json`, and the text of every book. **Writes** — **Exit** 0 clean, 1 on any error.
```
--root --json --toon --pager
```
**Note** **a card file** (`edition/entities/disambig/`) is refused where one of its forms stands on an entry's own table or on a second card, a member is no entry, it has fewer than two members or no forms, or its `title:` is none of the forms (`docs/edition.md`, "A contested form links to its disambiguation").
**Note** collisions are looked for up the case ladder, as `match` climbs it, and each is reported once, where its claimants first meet; `rows` names the spellings that met.
**Note** a name at `auto: unprinted` that a page of any book prints is an error, by the count `entity occurrences` makes. It names the page.
**Note** whether a child's shape lies inside its parent's is `geo verify`'s, and never fails.

### entity list
**Does** every entry: id, who wrote it and who has read it, name, and how many spellings it has and how many a rule may link. Unapproved first.
**Reads** `edition/entities/`. **Writes** — **Exit** 0.
```
--class {person,people,place,land,water,river,animal,being,event,sky,taxon,institution,source,disambig}  only the entries of this class [all]
--root --json --toon --pager
```

### entity show ID...
**Does** whole records, spellings and description included, a native form by its key. Of a `disambig:` id, what the word may mean: its members, its forms and its card's text.
**Reads** `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### entity rename OLD NEW
**Does** give an entry another identity, slug, class or both: the file, its heading, every entry, word card and note of any book that names it, and the rulings that do; then builds again the pages holding the old ref. `--canonical` changes the name too, and the old one stays as a spelling, since the book prints it.
**Reads** `edition/entities/`, `edition/annotations/` of every book, the database, `tei/`. **Writes** the moved file, all that named it and those pages, under `--commit`. **Exit** 0, or 2 on a refusal: an identity already taken, or a store `entity check` would refuse.
```
--canonical NAME  the new display name; the old one is filed as an alias
--commit  write it; without this every edit is reported and none is made
--root --json --toon --pager
```
**Note** a page that cannot be built again, having no text, is reported out of date.

### entity open
**Does** what the entries themselves lack, counted by kind, each with the command that supplies it; with `--kind`, those rows. What the *text* leaves open about a name is `ruling open`'s.
**Reads** `edition/entities/`, `edition/geo/`, `edition/authorities.json` where the book has one. **Writes** — **Exit** 0.
```
--kind {approval,reader,clash,description,position,printed_name}  list the rows of this kind [counts]
--root --json --toon --pager
```
**Emits** `open`, or the kind's own rows.
**Note** `approval` and `reader` have a row for an entry, and one for each spelling added to it since whose marks are its own (`spelling`). `reader` is the part of `approval` nobody but its writer has read.
**Note** `clash` is a name an unapproved entry claims beside another. An approved claim stands and the other gives way; two unapproved ones link nothing.
**Note** `position` is what nothing puts on the map: whatever sits in a part of the tree the atlas draws and has no `geo:` or `frame:`, and any place, land, water or river outside one. `wants` says what would settle it: something framed by its members, or a people inside its parent's extent, needs no coordinate of its own.
**Note** `printed_name` is a spelling the book's bibliography gives a work and its entry has not: `Maydell, I` and `Maydell I` both, since the book sets both. A bare surname is not one, as it names the man as readily; `citations.py` links it on its page number. `also_names` says who else has the form, and `entity alias` adds it.

### entity add FILE...
**Does** files an agent's batch, whole or not at all: its new entries, its spellings of new and old ones, and the rulings beside them (`ruling add`'s tables), any of which may name an entry of the batch. The file's own two tables are `entry | name | within | part_of | authority | description` and `entry | spelling | auto | note`; a column may be left out. A spelling goes in this book's table, its `lang` what the form is ruled to be. Then says which spellings another entry has too, and which entries there already are much like one it makes: questions, and no error.
**Reads** the batch, `edition/entities/`, the book's text, the round's queue. **Writes** with `--commit`: `edition/entities/`, the rulings database, and in the round's folder what was made. No page: `tei generate` links them. **Exit** 0; 1 where anything is refused, and then nothing is written.
**Note** refused: an entry that is there already, one with no spelling, a spelling the book prints on no line of its own, whatever `entity check` would find wrong afterwards.
**Note** with `--round`, a spelling at `yes` or `once` whose lines the batch did not show has them printed when the file is tried without `--commit`, and is refused until it has been. One on more than 150 lines takes `no`.
**Note** any number may run at once: they queue at the lock the rulings database has.
```
--by WHO     whose entries these are: `model:NAME`, or `ed` (required)
--round ID   the round this batch belongs to, which `ruling queue` opened [none]
--commit     write it; report otherwise
--root --json --toon --pager
```

### entity approve ID...
**Does** the editor's yes: `review: ed` on the entry and on every spelling this text sees, so that what a rule links by them goes from `#llm` to `#mz`. Another text's spellings keep the marks they had. Every page whose text has a name of the entry is built again, and those that changed are listed; without `--commit` they are built in memory and compared.
**Reads** `edition/entities/`, `tei/`. **Writes** the named files and the pages that changed, under `--commit`. **Exit** 0.
```
--commit
--root --json --toon --pager
```
**Note** a page that cannot be built again, having no text, is listed and fails nothing.
**Note** a card's id approves its account (`disambig:tannit`).

### entity occurrences [ID...]
**Does** where an entity appears in `tei/`: the links there are, and the names nobody has linked, each with the words either side; and its spellings that no page of this book has, but inside a longer name, and that do not say so (`auto: unprinted`). A name several entries share is not listed.
**Reads** `edition/entities/`, `tei/`. **Writes** — **Exit** 0.
```
--all
--root --json --toon --pager
```

---

## annotation

The editor's own voice over the book, one markdown file each at
`edition/annotations/<class>/<slug>.md`. A `notice` renders above what it attaches to, a
`supplement` below. What it attaches to is said on the annotation: `page:PP-NNN`, `toc:ID`,
`entity:class:slug`. Until it is approved it is served at its own address, with its status, and
attaches to nothing. The file's format is `docs/edition.md`, "The editor's annotations". The
three actions that write wait for `--commit`.

### annotation new ID
**Does** makes an annotation at `status: proposed`, both its sections `(unwritten)`.
**Reads** — **Writes** `edition/annotations/<class>/<slug>.md` under `--commit`. **Exit** 0, or 1 if it already exists.
```
--title NAME  the display title, written into the heading. Required
--attach TARGET  what this annotates: `page:PP-NNN`, `toc:ID` or `entity:class:slug`. Repeatable
--commit  write it; without this the file is reported and not created
--root --json --toon --pager
```

### annotation attach ID TARGET
**Does** adds one target to an annotation that is there, or drops one with `--remove`. One at a time, since a list replaced whole would lose fourteen to a typo; `was` and `now` show both lists.
**Reads** `edition/annotations/`. **Writes** the named file under `--commit`. **Exit** 0, or 2 if the annotation does not exist, or if `--remove` names a target that is not attached.
```
--remove  drop the target instead of adding it
--commit  write it; without this the change is reported and not made
--root --json --toon --pager
```

### annotation check
**Does** the store's gate. An error: a file that does not parse; a native word that is no key, or names no word (Conventions); a heading that disagrees with its directory or file name; an annotation that attaches to nothing, or to a section or entry there is not; no `## summary`; a picture misnamed, uncredited or not there (`docs/edition.md`, "Pictures"); a row of `## links` that cannot be a link; a `[[link]]` that resolves to nothing; a word link, `[form](#lang-ckt)`, whose language is not native or whose form the book does not print.
**Reads** `edition/annotations/`, `edition/entities/`, `edition/toc.json`, the text of every book. **Writes** — **Exit** 0 clean, 1 on any error.
```
--root --json --toon --pager
```
**Note** a `page:` is tested for its shape alone, since a clone has no list of leaves; `annotation coverage` reports one that is no leaf. A section that reaches no page is no error, and is measured there too.
**Note** `[[notice:…]]` is refused: one annotation refers to another by a plain link to `/edition/annotation/<class>/<slug>`.
**Note** a `## links` row nothing refers to is reported and is no error.

### annotation list
**Does** every annotation with its class, placement, status, title, and how many things it attaches to.
**Reads** `edition/annotations/`. **Writes** — **Exit** 0.
```
--class {notice,supplement}  one class only
--root --json --toon --pager
```

### annotation show ID
**Does** whole records, the summary and the long text included.
**Reads** `edition/annotations/`. **Writes** — **Exit** 0, or an error naming an identity the store does not hold.
```
--root --json --toon --pager
```

### annotation approve ID
**Does** `proposed` to `approved`, **which is what makes an annotation attach to anything**: its text has been read against what it will stand over.
**Reads** `edition/annotations/`. **Writes** the named files under `--commit`. **Exit** 0.
```
--commit  write the change
--root --json --toon --pager
```

### annotation coverage
**Does** which leaves each annotation reaches: `pages`, those a `page:` names, and `via_section`, those a `toc:` reaches through the folio the page prints.
**Reads** `edition/annotations/`, `edition/toc.json`, the named universe store, and the folio index. **Writes** — **Exit** 0.
```
--id ID  one annotation, `class:slug`. Repeatable; omitted means every one in the store
--refs  list the refs each annotation reaches instead of counting them
--universe STORE  the store whose refs are the denominator [mz/ocr]
--root --json --toon --pager
```
**Note** **`unwitnessed` is a bound and not a miss**: a leaf with no known folio cannot be shown to lie inside the section or outside it. Nothing fills in the range between two sections.

---

## geo

The shapes at `edition/geo/`, watersheds, language areas and coastline, and what they witness
of the hierarchy a human wrote. **`tools/build_geo.py` builds the store**, from sources outside
the repository, so it is tracked and nothing here writes; `edition/geo/SOURCES.md` has the
provenance and the licences. A shape is `kind:slug`, and a kind is never an entity class.

### geo bounds ID...
**Does** the box round each named entry or shape and round them all: **the measurement a `frame:` is written from**, spelled in `frame` as `entity locate --frame` takes it. An entry's box is what the atlas frames on: its own shapes and points, the entries its `geo:` names, and everything beneath it.
**Reads** `edition/geo/`, `edition/entities/`. **Writes** — **Exit** 0.
```
--margin DEG  degrees added on all four sides of the union
--root --json --toon --pager
```
**Note** `--margin` is how much more of the world to show; the drawn map has its own padding.
**Note** an id with no extent is a row reading null, and does not enter the union.

### geo list
**Does** every shape: id, kind, name, point count, area, source, and the entries that claim it; the entries that claim several (`composites`); and `absent`, what was looked for and has no shape, with where it was sought.
**Reads** `edition/geo/`, `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```
**Note** longitudes run in `[60, 420)`, so more than 180 is west of the antimeridian.

### geo verify
**Does** the shapes against the hierarchy, and the hierarchy against itself. Reports, and never fails.
**Reads** `edition/geo/`, `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```
**Emits** `scope`, and:

| report | a row is |
|---|---|
| `nesting` | a `within:` whose two classes cannot both be right: anything inside a point, a settlement or a basin inside open water. It needs no shapes, so it speaks of every entry |
| `meridian` | a shape its publisher cut at 180° whose halves the build did not join, which would draw a line down its middle |
| `containment` | a child and a parent that both have a shape, and how much of the child lies inside. It names the pair and never a culprit; `coarse` says which of them its source drew coarsely, where 0.7 is a true tributary's |
| `shared` | a shape several entries claim, which is allowed |
| `unclaimed` | a shape no entry points at. An entry nothing puts on the map is `entity open --kind position`'s |

---

## tei

The edition's pages: built from the stores and their rulings, checked, and joined into
one document.

**Nobody edits a page.** `tei/` is what `tei generate` builds from the text, the zones and
the rulings, the same bytes from the same stores, and git ignores it
(`docs/decisions.md`, "The TEI is a join, and collation is not a pass"). What is wrong with
a page is put right in the step that said it, and the page is built again.

### tei generate [REF ...]
**Does** builds each page, says which lines changed, then checks what it built as `tei validate` does.
**Reads** the text, zones and figures at the highest rank the text publishes (`gt/`, else `llm/`), `edition/toc.json`, `edition/authorities.json`, `edition/entities/`, `data/opens.json`, `tei/patches/`, every table of the rulings, and the keying rules. No raster: a clone has no `scans/` and builds the same pages.
**Writes** `tei/STEM-PP-NNN.xml`, where the page built differs from the file on disk; after a full build `tei/.rulings.json`, what the rulings were. Derived, so there is no `--commit`.
**Emits** `changed`, a row a line, `{ref, line, was, now}`, or past 60 lines a row a page, `{ref, lines}`; `not built`, each page it could not build and the command that would let it; `found`, each error and warning of the check, `{ref, kind, finding, step, fix}`; `built`, the counts. A section with nothing in it is left out. A finding whose `fix` is a fault in the builder is one no store can answer: the page was just built from them as they are.
**Exit** 1 where a page could not be built or fails its check, the rest still built. `--all` is every page with text, so one with no zones is refused by name; zones with no text yet are not asked for.
**Note** **a full build ends with the rulings it never reached**, under `dead` and `moved` as `ruling check` lists them, and leaves the exit code alone. Not for named pages, nor where a page could not be built, since what only that page reaches would read as dead.
**Note** **what no rule settles is left as a comment on the page naming its question**, and answered by a row in the table that judges it: `ruling open` lists them. An expected heading that is not printed is such a comment too, and says whether the zones, the text or the Contents is to be looked at.
**Note** past 24 pages the work goes over the processor's cores, in eight processes at most, with the same rows in the same order (`harness/pages.py`).

What each part of a page is made from. How a rule came to be as it is, with what it was measured on, is `docs/decisions.md`, "What the page's rules were measured on".

| on the page | from |
|---|---|
| `<pb n>` | the folio the page prints; none where it prints none |
| `opens:` and `zone-opens:` comments | the first line's measured indent (`zones opens`) and its zone label: two witnesses, neither derived from the other |
| `<p>` | the zone labels and nothing else: `MainZone-P` opens one, `MainZone-Continued` joins the one above |
| `<quote>` | `MainZone-Quote`, or `rulings/band` |
| `<gap>` | a `DiscardZone`, printed and not transcribed |
| `<milestone>`, `<label>` | the Contents opens a heading at this folio, and a block begins with its words; a head run into its paragraph is a `<label>` where it stands |
| `<label resp>`, `<p rend resp>` | `rulings/band`: `title`, `heading`, `attribution`, `paraphrase`, `p` |
| `<table>`, `<list>`, verse, dialogue | a patch in `tei/patches/`, the text the generator's own |
| `<note>` and its `<ref type="note">` | the printed marker, at the head of the note and where the same character stands in the prose; one with none is `rulings/note_runover`'s |
| `<figure>` | its box, at the head of a paragraph it stands inside; its caption's text and number |
| `<ref type n>` | how the book prints a reference (`rulings/reference_pattern`), never another author's; what it points at is found when it is read (`docs/edition.md`) |
| `<foreign xml:lang>` | a native word, its language from `rulings/language`; with none ruled, a handle that fails the check |
| `<rs ref>`, `<name ref>` | a name an entry holds (`#mz` where the entry is approved, `#llm` where not), or `rulings/entity_link`; a surname with a page number after it is the book cited (`docs/edition.md`) |
| `<choice>` | `rulings/misprint`; `<transpose>`, `rulings/line_swap` |
| a word broken at a line end | joined by how the book sets it elsewhere, then a dictionary, then `rulings/hyphen` (`docs/text.md`) |
| `@part`, `@prev`, `@next` | the two witnesses to the page turn where they agree, else `rulings/page_join` |
```
--all     every page with text, one whose zones are missing refused by name
--full    every changed line, however many: past 60 a page is a count of them
--root --json --toon --pager
```

### tei validate [REF ...]
**Does** checks pages without building them: each finding with the step that puts it right and the command.
**Reads** `tei/`, and every store a page is built from.
**Writes** —
**Exit** 1 where any page fails.
**Note** **an error is a page no store stands behind; a warning wants a look.** Every claim a rule made, `#mz`, and every one said to be approved, `#gt`, is derived again here from the store it came from, so a page a store has moved under fails or says so. `validate()`'s docstring lists the rules in the order they run, and `FIXES` beside it what each is put right by.
**Note** **a page behind its stores is a warning that starts `out of date`.** The page is built again and compared, and the entity links the file lacks are named. It says how old the page is, never whether it is right: the two are one builder's work.
**Note** `WORKLIST` is what a reader may want to know and nobody need act on.
**Note** `--schema` asks whether the page is TEI at all, against the committed `data/tei_all.rng` (P5 4.12.0), which the project's own rules cannot say. A page that fails it costs ~12 s once a run, for the whole grammar.
**Note** several pages are several reports under `# REF` lines; `--json` gives `{ok, errors, warnings, worklist, metrics}` for each.
```
--all        every page in tei/
--schema     also check the file is conformant TEI, against data/tei_all.rng [on]
--no-schema  skip conformance
--root --json --toon --pager
```

### tei book
**Does** joins the text's pages into one TEI document. A paragraph, quotation or list the page turn cut is whole, with the page mark where the page turned; the Contents nests the divisions; the printed List of Illustrations, Authorities Quoted and alphabet key stand on their own leaves; every page, note, picture, plate and text has an id and each reference names the one it points at (`harness/targets.py`, the reading view's own resolver); each entity named has its record, each native word its lexicon entry, and the editor's ratified notices and supplements stand at the back, what they attach to pointing at them. A text's English stands beside each block it translates (`harness/tei_english.py`), and `translated` counts them; a block that has none is listed.
**Reads** `tei/`, `edition/translations/`, `edition/toc.json`, `edition/runs.json`, `edition/loi.json`, `edition/authorities.json`, `edition/alphabet.json`, `edition/entities/`, `edition/annotations/`, the rulings, `gt/fig/`, `gt/zones/`.
**Writes** `tei/book.xml`, or `--out`. Derived, so there is no `--commit`.
**Exit** 1 where the result is not conformant TEI, which writes nothing, or the text has no header. What was left as the pages have it is listed under `left` and fails nothing.
**Note** the site serves the same document as `/STEM.xml`, made on request.
```
--out FILE   where to write it [tei/book.xml]
--root --json --toon --pager
```

### tei header
**Does** the gate on `tei/corpus-header.xml` — that the ranks it declares are exactly the ones `tei validate` enforces.
**Reads** `tei/corpus-header.xml`.
**Writes** —
**Exit** 1 on FAIL.
**Note** `--json` swaps the rendered report for the structured verdict.
**Note** `--schema` checks conformance too, as on `tei validate` and on by default, the bare header wrapped in a minimal `<TEI>` in memory.
```
--schema     also check the header is conformant TEI, wrapped in memory [on]
--no-schema  skip conformance
--root --json --toon --pager
```

### tei figrefs PP-NNN [PP-NNN ...]
**Does** every cross-reference the pages print at a picture — `(Plate XXVII, Fig. 3)`, `Fig. 87 represents a knife` — and what became of each: the crop it points at, or which of the three things stopped it. One row per mark, in the order the page prints them.
**Reads** `tei/`, `gt/fig/`, `gt/zones/`, `edition/loi.json`, `edition/authorities.json`, `edition/runs.json`. **Writes** — **Exit** 0.
**Note** **the four states are not equally interesting, and only one of them is a worklist.** `a store declined` is the figure track's — a plate `gt/fig/` has not boxed yet, or one where two boxes claim a number — and it clears as the keying proceeds. `another author's` and `outside the book's numbers` are the two guards working: the first is a plate of Nelson's or Schrenck's that `Authorities Quoted` named, refused by reading the prose in front of the numeral; the second is a number the printed List of Illustrations does not carry, this book stopping at Plate XXXV and Fig. 302. **The state to doubt is `link`**: a reference pointing at the wrong picture reads as correct under a caption that fits, and is the one outcome here with no error signal of its own.
**Note** it goes through the same join `edition serve` renders, deliberately. The join spans three stores and two guards, and a census that re-implemented it would be a second answer to the same question — free to disagree with the served page and to go on disagreeing unnoticed, which is the thing a census exists to prevent.
**Note** written after a hand sweep found seven references linking to this book's pictures under Nelson's, Hough's and Teit's numbers, each through a shape of citation furniture the guard had never been taught. The defect had been servable for as long as the marks existed, because nothing counted them. `docs/decisions.md` has it whole.
```
PP-NNN         a page; several are several pages
--all          every page the reading view can show
--refused      only the marks that do not link. The counts are over everything either way, so a filtered listing still says what it is a part of
--limit N      stop the listing after N rows; the counts are unaffected [all]
--root --json --toon --pager
```
**Emits** `figrefs` (one row per mark: `ref`, `rank`, `prints`, `state`, `points_at`, `why`) and `counts` (one row per state). `points_at` is the `ref/key` handle rather than a URL, so a row can be chased into `gt/fig/` or into `scans/fig-crops/`.

---

## translation

A book's English, for a text whose prose is another language (the 1900 *Materials*):
`edition/translations/<stem>-PP-NNN.json`, always `#llm`. Two agents make it, `translator`
and `english-editor`; the dispatch is `.claude/skills/translate/`, the design
`docs/multitext.md`, "The English translation".

**A block** is one `<p>`, `<note>` or smaller piece a patch sets, with a letter left in it
once its native forms are taken out. It is filed under the digest of its source's letters, and
named to a person or an agent by its place on the page, `PP-NNN.N`. Each says who put it into
English (`by`), who edited it (`edited`, blank for nobody) and who read the edit over
(`review`: `mz` for nobody, a coordinator, or `ed`).

### translation open [PP-NNN ...]
**Does** what is left to do on the English, counted by kind, or with `--kind` listed by block. `title`: a title of the Contents with no English (the whole book only). `missing`: a block with none. `changed`: one whose source was corrected since its English was made, which is kept beside it until it is made again. `name`: a name the source links and the English does not mark. `doubt`: what a translator was unsure of. `source`: what an agent thinks is wrong with the source itself. `unedited`: English no editor has had. `unread`: an edit nobody has read over. `yours`: new English for a block the editor had worded.
**Reads** `tei/`, `edition/translations/`, `edition/toc.json`. **Writes** —. **Exit** always 0.
```
--all        every page with a text, and the Contents' titles
--kind {title,missing,changed,name,doubt,source,unedited,unread,yours}  list this kind [counts]
--root --json --toon --pager
```

### translation queue ROUND [PP-NNN ...]
**Does** cuts the open work on these pages into batches for a new round and prints the prompt each agent is sent. A batch is whole tales, a text of the Contents with its footnotes and its title: short ones share one, and a tale over 30,000 letters is split where the print numbers its parts and nowhere else; an introduction, twice that long with no parts, between paragraphs. The translator's batches are the tales with a block or a title still to do; the English editor's, those all in English with a block nobody has edited, a name not marked or a doubt open. A tale another round has out is left to it, and any number of rounds run at once.
**Reads** `tei/`, `edition/translations/`, `edition/toc.json`, the other rounds. **Writes** `review/_rounds/english/ROUND/`, with `--commit`. **Exit** 0; 1 where the round is there already.
```
--all          the whole book
--agent {translator,english-editor}  who the round is for; required
--tale ID      only this text, by its id in edition/toc.json; may be given several times [every one on the pages]
--by WHO       what the agents run on, `model:NAME`; required
--commit       queue the round; report otherwise
--root --json --toon --pager
```

### translation claim ROUND
**Does** an agent's: takes the round's next batch and writes out what there is to read, `scratch/translation/ROUND-BATCH.given.md`: each block under its heading, native forms by key, the names to mark, the dictionary's English for the words that occur in it (whatever their ending), the old English of a block whose source changed. The English editor is given the English, and the source in a file apart. Names the file to answer in, and the book's `config/translating.md`.
**Reads** the round, `tei/`, `edition/translations/`, the dictionary. **Writes** the claim and `scratch/translation/`. **Exit** 0; 1 when every batch is taken.
```
--root --json --toon --pager
```

### translation put ROUND BATCH
**Does** an agent's: takes its answer in, `scratch/translation/ROUND-BATCH.md`, block by block. Under `## PP-NNN.N` stands the block's English, then any of `@same` (read, and left), `@mark PRINTED = the [ENGLISH] words`, `@doubt …`, `@source …`, `@settled`. A key becomes its form. Each block is held by itself to what `translation check` checks: one refused holds up no other, and the same file, set right, is put again. A translator may not touch English another made, nor an agent what the editor worded.
**Reads** the answer, the round, what `translation check` reads. **Writes** `edition/translations/`, and a title's English in `edition/toc.json`, with `--commit`; the first wording of each block the round changed, beside the round. **Exit** 0; 1 while a block is refused or has no answer.
```
--commit  write edition/translations/; report otherwise
--root --json --toon --pager
```

### translation reconcile [ROUND]
**Does** what came back of a round: each batch waiting, out with an agent or back, how many of its blocks have no answer, and how many edited ones nobody has read over. Bare, every round.
**Reads** the rounds, `edition/translations/`. **Writes** —; the claims, with `--release --commit`. **Exit** 0; 1 while any of that is left.
```
--release  offer again each batch that was taken and has not come back, once its agent is known to be gone
--commit   release them; report otherwise
--root --json --toon --pager
```

### translation review ROUND
**Does** a coordinator's reading of an English editor's round. Bare, writes out the next batch nobody has read over, `scratch/translation/ROUND-BATCH.read.md`, the old wording above the new. With `--answers`, takes in what the coordinator says of a batch's blocks: `@right`, `@was` to put the old wording back, or the words set right; `## the rest` is every block not named. A block nobody names stays unread.
**Reads** the round, `edition/translations/`. **Writes** `scratch/translation/`; `edition/translations/`, with `--commit`. **Exit** 0; 1 while a block is refused or unnamed.
**Note** nobody is handed what they edited themselves; a coordinator on the model the agents ran on gives its name a suffix (`model:NAME/reads`). The guards keep the verb from a dispatched agent.
```
--by WHO              who is reading, `model:NAME`; required
--answers BATCH FILE  what they say of a batch's blocks [none]
--commit              write the answers; report otherwise
--root --json --toon --pager
```

### translation edit [PP-NNN ...]
**Does** the editor's screen, on 127.0.0.1: block after block with its strip of the scan, its source, the dictionary's words for what is in it, and its English in a box. Pages named come whole and in order; bare, every block with something open, those that ask something before those that wait to be read. `ctrl-enter` saves what is typed, as the editor's, or says the block is read over and right, and goes on. English selected in the box is offered each name of the source not yet marked, or a note to hang on it. The reading view's `edit` beside a block opens its page here.
**Reads** `tei/`, `edition/translations/`, `gt/ocr/`, `scans/`, the dictionary. **Writes** `edition/translations/`; table `editorial_note`, for a note. **Exit** 0.
```
--all          every page, as with none named
--kind {missing,changed,name,doubt,source,unedited,unread,yours}  this list alone [every one]
--port N       this page's door onto the shared server [8736]
--font NAME    font of the boxes, before the standing fallbacks
--font-size PX size of their text
--root --json --toon --pager
```

### translation mark BLOCK PRINTED WORDS
**Does** says which English words stand for a name of the source, so that they carry its link: `{{PRINTED|WORDS}}` round words already there. Where they stand in the block more than once, `the [WORDS] here` says which. Nothing else of the English changes.
**Reads** `tei/`, `edition/translations/`. **Writes** `edition/translations/`, with `--commit`. **Exit** 0; 1 where the words are not in the English, or stand there twice, or the source has no such name unmarked.
```
--by WHO  `ed`, or `model:NAME`; required
--commit  write the mark; report otherwise
--root --json --toon --pager
```

### translation word WORD [ENGLISH]
**Does** the dictionary's English for a word of the text's own prose, in whatever ending it is given. With ENGLISH, proposes it where there is none, and gives back the row there is where there is one. Such a row wants no language ruled for it, and links nothing on the page.
**Reads** the dictionary. **Writes** the database, table `dictionary`, with `--commit`. **Exit** 0; 1 where there is none and none is proposed; 2 for a native form, which is `ruling add`'s.
```
--by WHO  who proposes it: `ed`, or `model:NAME`
--commit  write the row; report otherwise
--root --json --toon --pager
```

### translation check [PP-NNN ...]
**Does** the gate on `edition/translations/`. Errors: a file not NFD, a `ref` not the page's, a `resp` other than `#llm`, a block that does not say who made it, an empty one, and **a native form of the source missing from its English verbatim** (a form carrying `’` by its stem, `marks.stem`, so `Ку́ркыl’s` passes). Counted, never failed: `translated`, `missing` (blocks with no English yet) and `stale` (English whose source no block has any more).
**Reads** `edition/translations/`, `tei/`, the keying rules, `review/*/proposal.json`. **Writes** —. **Exit** 0 clean / 1 on any error.
**Note** **`stale` is measurement because it is the design working.** A block is keyed by its source's letters as printed, so a settled hyphen or an erratum leaves the English up, and a corrected `gt/ocr/` line, once the page is regenerated, orphans the English made from the old text: the view shows the source, marked untranslated, rather than English for words that are no longer there. Failing on it would make every correction a gate failure.
**Note** **`russian` counts words in plain Russian spelling left in the English** — Cyrillic with no mark of the notation (`Айванъ`) and not on the block's native list, which is what says `терк-арм` is Chukchi where its letters cannot, which the contract romanizes or translates (the editor, 2026-12-23). Measurement and never an error: a word Bogoras discusses as a word (`зимушка`) rightly stays as printed. Each is listed under the summary, by ref and block, since only the word can say which it is.
**Note** **The English may be paragraphed where the print is not**, by a blank line in it, and the view sets each as a paragraph. The gate errors on a break outside a block of prose (`kind` `p`), on one that does not follow the end of a sentence, and on one that is not exactly one blank line.
**Note** **an entity link passes from the source into the English, and is never found there again** (the editor, 2026-12-24). Each `<rs ref>` the source block carries is a mention, and the English marks where each lands, `{{таньгинскій|the Taˊn˙ñɪn lad}}`: the printed words, then the English that renders them, in whatever order the English has them. The view links those English words to the identity and rank the source's span holds now; the alias rule does not run over English. Errors: a mention the English does not mark, a mark naming none the source has, one spanning a line or holding a note, a stray `{{` or `}}`, and one inside a translator's note. An unmarked mention fails because the English is then behind its source's links, which an entry added since the English was made brings about: `translation mark` places one, an English editor's round many. Every other check reads the English with its marks reduced to their words, and so does an editor's note's phrase, which is never set inside a mark.
**Note** **inline notes** (the editor, 2026-12-23: locality over the foot). A translator's note is `⟦Tr. …⟧` inside the English, after what it is about, and the gate holds it: one line, no stray `⟦ ⟧`, a Cyrillic word only as this page prints it, and a form in the notation only as this page or *The Chukchee* prints it (that book's ratified forms), so a note cites a form and never writes one. The native-form and Cyrillic checks read the English without its notes. **A note's links are explicit**, an entity description's markup and code (`[[class:slug]]`, `*em*`, `edition_ui.inline_html`): the alias rule does not run inside a note, and a `[[…]]` the entity store does not hold is an error, in a translator's note here and in an editor's by `ruling check`. An editor's note is never in this file: it is a ruling (`ruling note`).
```
--all  every page in tei/
--root --json --toon --pager
```


---

## edition

The reading view. Its own group rather than an action under `tei` or `entity`,
because it is over neither one: the page, the entities it links and the raster it
was read from are three stores, and the point of the view is that they are in one
place.

### edition serve
**Does** open the reading view of every book in the workspace on 127.0.0.1, at the one `--root` names or the cwd is in, and from anywhere else at the page that lists them all — the edition's TEI in a main column, a stack of entity, note, map and scan cards beside it, plus the encyclopedia, its audit queue, and `/atlas`: the `within:` hierarchy as a navigable tree with each node drawn inside its parent's extent. Shows every page `tei generate` has built into `tei/`; what is still unsettled inside a page is marked span by span, on its `@resp`. An entry's card has `approve`, and `edit`, a form for its name, class, address, spellings, what it is inside, position and description, with `delete` where nothing names it. Words chosen on a page, and the ⚑ on a picture, a card, a leaf or a note of the editor's, file an issue; those open on what is in view are marked in the text and listed beside it, and `/issues` lists the book's (`issue`). What is saved there is the editor's and approved, written without `--commit`; nothing is written that `entity check` would refuse, and the pages it changes are built again and listed. Blocks until ctrl-c stops it.
**Reads** `tei/`, `edition/entities/`, `edition/geo/`, `scans/`. **Writes** the issues, and what accepting one writes (`issue answer`); `edition/entities/` on an explicit click, what names an entry whose address is changed (`entity rename`), and the pages behind it. **Exit** 0.
**Note** the atlas is **scoped to located subtrees** — a root is an entity with no `within:` that has somewhere to put on a map, itself or below it — otherwise every person and source in the store is an atlas root. A node with no `geo:` is framed by the union of what lies beneath it, and the map says so: no source draws a boundary for Chukotka, and a frame is a viewport rather than a claim.
```
--port N  this editor's door onto the shared server [8734]
--no-open  do not open a browser; print the URL and wait. For a headless run, and for the tests
--root --json --toon
```

### edition build OUT
**Does** write the reading view to `OUT` as a static site: every page a reader can reach from the index, the `/partial/` fragments the stack and the previews fetch, the scans, crops and speech those load, and for every redirect a stub that forwards with its fragment. Rendered through the routes `edition serve` mounts, so the site is the served output and not a second rendering of it. Search and what changes an entry are left out — a host serves files.
**Reads** what `edition serve` reads, `scans/fig-crops/` and `mz/page-img/` for the pictures, and `espeak-ng` on the host for the speech. **Writes** `OUT`, cleared first (derived: no `--commit`, `views build fig-crops`'s precedent), and refuses before deleting anything if `OUT` holds the text, or is not empty and carries no `.edition-build`, the mark a build leaves. **Exit** 0 clean / 1 on any refused row.
**Note** **it crawls from the index; the stores do not seed it.** What a page links to, and what its scripts build out of `data-` attributes (`build._derived` states each rule), is what gets written. The stores are read afterwards, to name what exists and was **not** reached: an entity, annotation, run or lexicon form nothing links to is an orphan row, which a site seeded from the stores would publish and so hide. Nothing is written for an old address: there are no in-links to forward.
**Note** the refused rows: **a file name outside lowercase `[a-z0-9._/-]`** (`addresses.SAFE`), page or static file alike; a link that answers with no page (a locator's refusal *is* a page, and is written as one); a query string a host ignores; a binary at an address with no extension; and two addresses landing on one file. Every address is written by `harness/addresses.py`, so one outside the alphabet is a writer that went around it. Lowercase means no two names fold together on any disk, and nothing needs encoding, so a link has one spelling: a build lands on any filesystem, a Windows checkout or an epub container unchanged.
**Note** two builds of one tree are byte-identical, at any `--jobs` — the crawl is breadth-first over sorted links, a pooled one takes its workers' answers back in the order it handed them out, and nothing written carries a time — which is what lets a refactor be checked by rebuilding and diffing.
```
OUT            the directory to write the site into
--base PATH    the path the site will be served under, which every link names [/workspace/text, from the folders]
--jobs N       worker **processes** for the crawl; 1 crawls in this process and builds no pool [cores, capped]
--root --json --toon --pager
```

### edition epub
**Does** makes the text's EPUB out of the joined book (`tei book`), and out of nothing else but its picture files and a cover drawn round the text's own picture: a file a chapter, each with its footnotes; the contents as the book nests them and its printed page numbers; the editor's notices and supplements where they attach, and whole at the back, a file each; an entry for each thing and each native word the text names, with the pages that name it and the picture and map its card shows on the site; an index of places. **A text that keeps a translation has three**: `en`, its English, where a block with nothing to translate stands as printed; its own language, `ru`; and `ru-en`, each paragraph, heading, note and cell with its English under it. The two with English open with the site's notice of who translated it. Entries, the word list and the editor's notes are in English in all three. It is made whether or not the site offers it, which is `project.json`'s `epub`.
**Reads** what `tei book` reads, `scans/fig-crops/`, `edition/fig-img/`, `edition/images/` (the text's and the workspace's), `edition/entity-images.json`, `edition/geo/`, the workspace's `cache/commons/` (`tools/entity_images.py --keep` fills it), `project.json` and the picture it names, cut to its `cover`.
**Writes** `tei/STEM.epub`, or `tei/STEM-LANG.epub` for each of three, or `--out`. Without `--out`, each file's cover by itself too, 1600 by 2560, for a shop that asks for one: `STEM-cover.jpg` or `STEM-LANG-cover.jpg` in the repository's `scratch/`. Derived, so there is no `--commit`.
**Exit** 1 where nothing is written: the text has none in `--text`, EPUBCheck finds an error or is not installed (`$EPUBCHECK`, its jar, or `epubcheck` on the path), a picture is not there, the maps cannot be painted (Node, a Chromium), Typst is not installed to set the cover (`uv sync`), an element has no rule, or the joined book is not TEI. The reason is on stderr. 2 where `--out` would name three files.
**Note** `left` lists what the join left unsettled, a block with no English among it, as `tei book` does, and refuses nothing; nor does a file over the 50 MB it is meant to stay under, which stderr says.
**Note** two builds of the same stores at one commit are the same bytes. The date in the file is the last commit's, and a ruling is in no commit.
```
--text LANG  one of the three: en, ru or ru-en [all of them]
--out FILE   where to write it [tei/STEM.epub, or tei/STEM-LANG.epub for each]
--root --json --toon --pager
```

### edition pdf
**Does** makes the text's PDF out of the joined book (`tei book`): the printed book page for page and line for line, its words where the scan has them, with the edition's links and running heads; then, numbered on from the last printed page, the edition's own pages as the EPUB has them, the notices, the entries, the lexicon and the index. The Contents, the List of Illustrations, Authorities Quoted and the alphabet are set in type, a printed leaf a page, with links; a cover and a map are their scans. A text with an English has it on the page opposite, and the file opens two pages at a time.
**Reads** what `edition epub` reads, `project.json`'s `pdf`, and `gt/ocr/` with `gt/zones/` (each line's place), `gt/fig/`, `scans/`, and for *The Chukchee* the Brill typeface installed on the machine, which is in no repository.
**Writes** `tei/STEM.pdf`, or `--out`. Derived, so there is no `--commit`.
**Exit** 1 where nothing is written: the text's `project.json` does not say `pdf`, Typst (`uv sync`) or the text's typeface is not installed, there is no Chromium to draw the entries' maps, a printed line is not in the joined book, an English page is too long for its page at 9 points, mending a text layer's lines lost letters, or the file, read back, lost a letter, a page or the place a link leads to, or has text over text. The reason is on stderr.
**Note** `tight` lists the printed lines whose letters had to be drawn together to keep the line's width, and by how many ems; `left` lists what the join left unsettled. Neither refuses anything.
**Note** the site does not offer it. It takes about four minutes.
```
--out FILE   where to write it [tei/STEM.pdf]
--root --json --toon --pager
```

### edition ipa [FORM...]
**Does** imputes IPA for a keyed native form, by rule. Feeds the pronunciation line and the speaker on a lexicon card in `edition serve`.
**Reads** `gt/ocr/` (with `--all`). **Writes** — **Exit** 0.
```
FORM...        a keyed form, NFD or not; several are several rows
--all          every native form in gt/ocr/ instead of the named ones [off]
--partial      only the forms that did not fully resolve [off]
--root --json --toon --pager
```
**Emits** `scope` (`forms`, `complete`, `partial`) and `forms` (one row per form: `form`, `ipa`, `state`, `unresolved`, `hedged`, `grades`).
**Note** **nothing here is evidence, and the firewall is not what is at stake.** The table reads no scan and proposes no glyph — it is applied to a form a human already keyed and ratified. What is at stake is the other failure mode: a pronunciation that reads as authoritative because it is spelled in IPA. So the card labels it imputed, and `state` goes `partial` the moment a character falls through, with `ipa` empty: a letter with no row is never carried across, which for a Cyrillic form of the 1900 *Materials* would print a Russian spelling as IPA.
**Note** rows are graded. `myth` is Bogoras's own account of his notation in the front matter to *Chukchee Mythology* (1910); `key` is the printed key at Part 1 p. 10, which supplies the unmarked ASCII sorts that account does not reach (`c` is English *sh*, `j` is French *jour*, `x` is *Bach*) and the seventh member of the palatalization series. A row whose source gives two values (`g̣` is ɣ ~ ɡ) emits the first and names itself in `hedged` rather than the choice being made by which value looked better.
**Note** **`š` has no row on purpose**: what the p. 10 key says of it is not what its one word, `Poša`, can sound like. It falls through and is named in `unresolved`, and `--partial` is the worklist. Likewise U+0027, which is both the spirant and the pause mark and which `keying_spec.md` says outright not to propose: it is refused rather than read in one direction for the sake of a complete-looking answer.
**Note** stress is dropped. U+02CA follows the stressed vowel where IPA's `ˈ` precedes the stressed *syllable*, so placing it needs syllabification and any rule for that is a guess. It still does work on the way out: `au` is one diphthong and `aˊu` is two vowels, because longest match sees the mark between them.
**Note** nearly every native form resolves completely (1,520 of 1,559 on 2026-12-26). What does not is the bare `g` above, a European name inside a Tier-1 span (`Nordenskiöld`, `Lütke`), a form carrying `ṛ`/`ḷ`/`š`, or one carrying a curly apostrophe — which the Tier-1 ASCII policy forbids and which is a ground-truth defect rather than a gap here.

---

## issue

What somebody thinks is wrong with the finished edition: on words of a page, a whole page, a picture, an entry, an annotation, a word's card or a block of English. It is kept in the rulings database beside the rulings and is none of them: no page is stamped with it, `edition build` knows nothing of it, and a second reader's copy holds none (`docs/edition.md`, "Issues"). The reading view files and settles the same ones.

**States**: `open`; `yours`, waiting for the editor; `fixed`; `dismissed`. **`again`** marks an open one whose words or picture are no longer there. It is worked out when it is listed.

### issue list [PP-NNN ...]
**Does** the issues of these pages still open, in the book's order: what each is on, its words, its kind, what it says, what it should read, who filed it, its state and how many replies it has.
**Reads** the rulings database, `tei/` for `again`. **Writes** — **Exit** 0.
```
PP-NNN        page refs, any number
--all         every issue of the book, those on a card and on no page among them
--state {open,yours,fixed,dismissed,any}  only those in this state, `any` for closed ones too [open and yours]
--kind {unsure,misprint,misreading,link,language,join,english,picture,note,card,layout}  only this kind
--by WHO      only what one of them filed: ed, model:NAME, or agents
--root --json --toon --pager
```

### issue show ID [ID ...]
**Does** issues whole, with what was said of each.
**Reads** the rulings database. **Writes** — **Exit** 0 / 1 where there is no such issue.
```
ID   the issue's number
--root --json --toon --pager
```

### issue edit [ID[:KIND][=TEXT] ...]
**Does** the editor's: issues in the browser, on the reading view's own server, one under another. Each has its line of the scan over the text as it is and as it would be, what differs coloured; the paragraph, note or caption it stands in, with the words marked; and what was said of it. Those named are ticked, and one button accepts the ticked together, each as it stands on the screen, once any that are wrong are unticked. One that is refused holds up no other, and says why. Each can also be answered by itself. With none named, every issue still open, none ticked.
**Reads** the rulings database, `tei/`, the scans. **Writes** what `issue answer --accept --by ed` does. **Exit** 0 / 1 where there is no such issue.
**Note** what is asked is in the page's address and is kept nowhere.
```
ID[:KIND][=TEXT]  the issue's number, its kind and what it should read, where they are not what was filed
--port N  the port to bind on 127.0.0.1 [8734]
--root --json --toon
```

### issue look ID[:KIND][=TEXT] [ID ...]
**Does** lay issues out on one image, two in a row and in the order given: each under its number and its kind, a misreading (our text is wrong) told from a misprint (the book is), with the line of the scan its words are on and a bar under them, or its picture with its box drawn, and what it says and would say. A correction of the wording has the text set under the print word by word, and under that the text corrected, with only what differs coloured. `ID:KIND` and `ID=TEXT` where it is of another kind, or should read something else, than was filed. It is a coordinator's own look at many before the editor is asked, with `issue edit`. It settles nothing.
**Reads** the rulings database, the text, the scans. **Writes** the images, which nothing keeps track of. **Exit** 0 / 1 where there is no such issue.
```
ID[:KIND][=TEXT]  the issue's number, its kind and what it should read, where they are not what was filed
--out DIR  write elsewhere [review/issues/sheets]
--root --json --toon --pager
```

### issue new ON
**Does** file an issue. ON is a page, `PP-NNN`; a picture of it, `PP-NNN/001`; a block of its English, `PP-NNN.N`; an entry or an annotation, its `class:slug`; or a word of the lexicon, its key in braces, `"{ke'let}"`. With `--words` it is on those words of the page, found by their letters whether or not they run over a line end or a page turn.
**Reads** the text, the store of what it is on. **Writes** the rulings database under `--commit`. **Exit** 1 where the page does not say the words, there is no such thing, or an open issue says the same already.
**Note** the kinds: `unsure`, `misprint` (the book's own slip), `misreading` (the book prints something else), `link`, `language`, `join` (a paragraph at a page turn), `english`, `picture`, `note`, `card`, `layout`.
```
ON            what it is on
--says TEXT   what is wrong
--words TEXT  the words it is about, as the page has them
--reads TEXT  what they should read
--kind {unsure,misprint,misreading,link,language,join,english,picture,note,card,layout}  what sort of fault it is [unsure]
--round ROUND/BATCH  the batch it was found in, `r1/pages-02`
--by WHO      who says so: ed, or model:NAME
--commit      file it; report otherwise
--root --json --toon
```

### issue reply ID TEXT
**Does** say something of an issue, under it.
**Reads** and, under `--commit`, **writes** the rulings database. **Exit** 0 / 1 where there is no such issue.
```
ID        the issue's number
TEXT      what is said
--by WHO  who says so: ed, or model:NAME
--commit  keep it; report otherwise
--root --json --toon
```

### issue delete ID
**Does** takes out an issue with its replies, or one reply. Says what that leaves: its text in the history, and what it fixed. Of the last save it says so, since `ruling undo` leaves no trace of one that was not pushed. **The editor's to run.** One that is no fault is dismissed, with the reason, so that no round files it again (`issue answer`).
**Reads** the rulings database. **Writes** it under `--commit`. **Exit** 0 / 1 where there is no such issue or reply.
**Note** the number is not given to another issue: a ruling's note may cite it.
```
ID         the issue's number
--reply N  only this reply, by its number in `issue show` [the issue and every reply]
--commit   take it out; report otherwise
--root --json --toon
```

### issue answer ID [ID ...]
**Does** settle an issue. `--accept` writes what it should read where its kind lives (a misprint, a link, a language or a page join as a ruling, a misreading as the line's text, English as the block's, `¶ ` and the first words of a paragraph the page runs on as a cut in its zone), builds the pages that reaches, and calls it fixed. Where a fix would run over a line end it is made on the words that differ. The other kinds have no store behind them: mend it, then say what was done with `--fixed`.
**Reads** the rulings database, the text. **Writes** under `--commit` the store the fix belongs to, the pages it reaches, the rulings database. **Exit** 1 where a fix is refused, the issue staying as it was.
**Note** several issues are answered alike, the pages built once at the end, and one refused holds up no other.
**Note** where the fix is written and no page comes out otherwise, the issue stays open with a reply that says so.
**Note** a link to an entry that does not list the words as a spelling is refused, saying which pages would change if it did; `--spelling` adds it. The words are then linked wherever the book prints them. Where another entry has the spelling it is not added, and none is needed: the words are its name, and are sent to this entry on this line alone. `--here` does the same for the one name in words that are wider.
**Note** a model may not close an issue the editor filed, open one the editor closed, accept a misreading, or accept a misprint in a native word; and what it writes is refused where a ruling of the editor's stands.
```
ID             the issue's number
--accept       write what it should read where its kind lives
--fixed WHAT   it was mended by hand, and how
--dismiss WHY  it is no fault, and why
--yours WHY    it waits for the editor, and why
--reopen       it is open again
--reads TEXT   with --accept, what it should read, where that is not what was filed
--kind {unsure,misprint,misreading,link,language,join,english,picture,note,card,layout}  with --accept, the kind it is, where that is not what was filed
--spelling     with --accept of a link, add its words to the entry where it lacks them
--here         with --accept of a link, send the one name in its words there on this line alone
--by WHO       who says so: ed, or model:NAME
--commit       write it; report otherwise
--root --json --toon
```

### issue queue ROUND WHAT [PP-NNN ...]
**Does** cut one of the lists over the book, or its pages, into batches for a new round of agents, and print the prompt to send to each. WHAT is `spelling`, the words no dictionary has and the native ones the text has in two spellings; `dictionaries`, the native words the Chukchi dictionaries of 1937 and 1957 have with another consonant, each with its lines to look at on the scan, whatever pages are named; `links`, every link by its entry; `names`, the links that stop short of a longer name, and the names that are a link elsewhere or an entry's title and stand on a page with no link to it; `lexicon`, what is said of each native word, those said alike together, whatever pages are named; `pictures`, on sheets with their captions; or `pages`, cut where a section of the Contents opens. In a translated book `names` goes through the English, and `pages` has each paragraph's English under it. The lists go first: the readers of the pages are told not to look for what is on them.
**Reads** the text, `tei/`, `edition/entities/`, `gt/fig/`, `.claude/skills/proofread-edition/dispatch.md`. **Writes** `review/_rounds/issues/ROUND/` and the round in the rulings database under `--commit`. **Exit** 1 where the round is queued already; 2 for `dictionaries` where the text has no `config/dictionaries.json`, or their table is not on this machine (it is not in git).
```
ROUND            a name for the round, new to this book
WHAT             spelling, dictionaries, links, names, lexicon, pictures, pages
PP-NNN           page refs, any number
--all            every page of the edition
--by model:NAME  what the agents run on
--commit         open the round and queue it; report otherwise
--root --json --toon --pager
```

### issue claim ROUND
**Does** an agent's: takes the round's next batch, writes out what it is to read under `scratch/issues/`, and prints where that is, the command to file with and the one to end on.
**Reads** `review/_rounds/issues/ROUND/`, the text, `tei/`, the issues of the batch's pages. **Writes** `scratch/issues/`, the claim. **Exit** 0 / 1 when every batch is taken.
```
ROUND       the round's name
--batch ID  that batch, and no other [the next]
--root --json --toon
```

### issue done BATCH
**Does** an agent's: notes that a batch is finished. Of the spellings and the dictionaries' words, takes in those its file calls good as `as_printed` rulings of the round, for the whole book.
**Reads** the batch, its issues, `scratch/issues/ROUND-BATCH.good.md`. **Writes** under `--commit` the note, and the rulings. **Exit** 1, taking nothing, while a word asked about is neither good nor filed, is both, or was not asked about, and where a word the book has two ways is called good.
```
BATCH      ROUND/BATCH, `r1/pages-02`
--commit   note it; report otherwise
--root --json --toon
```

### issue reconcile ROUND
**Does** what came back of a round: each batch `waiting`, `out` with an agent or `back`, how many issues it filed and how many of those are open.
**Reads** the round, the rulings database. **Writes** the claims it takes back, with `--release --commit`. **Exit** 0 when the round is finished / 1 while a batch is not back, an issue is open, or a word called good has not been read over.
```
ROUND       the round's name
--release   offer again each batch that was taken and has not come back, once its agent is known to be gone
--commit    release; report otherwise
--root --json --toon --pager
```

### issue review [ROUND]
**Does** the agents' open issues, for whoever reads them over: the words with what stands round them, what a second reader read there (`reading blind --raised`), what was replied, and `settles`, who may settle it. The editor's are a misreading, a picture, a native word, an annotation and an entry they approved.
**Reads** the rulings database, the text, `edition/entities/`. **Writes** — **Exit** 0.
```
ROUND            the round's name [every round's]
--by model:NAME  who is reading: what they filed themselves is left out
--root --json --toon --pager
```

### issue twice [PP-NNN ...]
**Does** has pages read again in full against the scan, in a copy of the book that holds no issue: what is found only there is what a round misses. Lays the copy out, queues a round over the pages in it and prints the prompts and the copy's root. One copy a book.
**Reads** the book. **Writes** `scratch/issues-twice/` under `--commit`: links to the book, and a rulings database of its own. **Exit** 1 where a copy is laid out already, or there is none to clear.
```
PP-NNN           page refs, any number
--all            every page of the edition
--one-in N       only one page of every N named, drawn at random and spread over them all
--clear          take the copy away, its issues with it; name no page
--by model:NAME  what the agents run on
--commit         lay the copy out, or clear it; report otherwise
--root --json --toon --pager
```

## site

The public site: every published text, under one landing page that shows how far every book has got. A repo-level group,
because it has no single text to be run inside; `--root` names the repo.

### site build OUT
**Does** write the public site to `OUT`: `index.html`, the landing page (the prose in `site/landing.html`, then every text of each workspace that publishes one, published or not, with how far it has got, `site progress`'s count made afresh; then the licences, scans and sources of the published ones' headers, what several word alike said once), and each text whose `project.json` says `publish` at `OUT/<workspace>/<text>/`, as `edition build` writes it. `"publish": "edition"` publishes the text's `tei/`; absent keeps it off the site. `"image": {"image": "fig:BOOK-PP-NNN/key", "image-caption": …}`, a picture named as every one is (`docs/edition.md`, "Pictures"), is the text's own — on the landing page, at the head of the text's own index, and as the link-preview image of the index, its pages, and any chapter `edition/chapter_images.json` gives none of its own (same shape, keyed by ToC id, served at `<base>/cover/<toc-id>-1200.jpg`), all served by the text at `<base>/cover-{640,1200}.jpg`; a declared figure with no crop refuses the run before anything builds. An entity's preview is its map, at `<base>/map/<id>.png`, which needs `node` and Chromium on `PATH`; without them it has none, and is otherwise its own picture.
**Reads** what `edition build` reads for each stale text, `project.json` and `workspace.json`, `site/landing.html`, and the mtime of everything upstream. **Writes** `OUT`, derived: no `--commit`. **Exit** 0 clean / 1 if any text's build refused anything, which means do not upload this.
**Note** **`OUT` is never cleared.** It refuses a non-empty `OUT` without `.edition-site`, the mark a site build leaves, and an `OUT` inside a text, a workspace or `harness/`. Each stale text clears only its own folder. A folder holding `.edition-build` that no text publishes now is removed and reported `withdrawn`; a folder without that mark is left alone.
**Note** **a text is fresh** only with a `.edition-built` stamp, which only a build with no refused row leaves, recording this run's base and drafts, and with every upstream path strictly older than its `.edition-build` mark, which goes down before the build reads anything. A tie rebuilds. **Upstream** is the whole text less `train/` and `pdfs/`, its workspace less `models/` and the other texts, and `harness/` less `tests/` and `harness/web/static/`, plus `uv.lock`; `__pycache__` never counts. Directories count, so a deletion is seen. `harness/web/site.py` says why the set is that wide. No render reads `harness/web/static/`, so a fresh text takes a new copy of it each run and an edit there rebuilds nothing; a file gone from it does rebuild, since a page may still link it.
**Note** it ends with how many files the site is, beside the 20,000 one upload may have on Cloudflare's free plan. It does not refuse a larger one: a paid plan takes 100,000.
**Note** what the rule cannot see, for which `--force` is the answer: a file put back with an old mtime (`cp -p`, `rsync -t`), a site directory copied without its mtimes, and `espeak-ng` on the host. `git checkout` stamps the present, so it is seen.
**Note** the rows are `built` (with why), `fresh`, `refused`, `unpublished` and `withdrawn`. The landing page, `404.html`, `.assetsignore`, `robots.txt`, `_headers`, the root `sitemap.xml` and each text's `<base>/sitemap.xml` are rewritten every run. `_headers` lets a viewer on another site fetch each text's IIIF manifest and scans. A sitemap lists the pages on disk less redirect stubs, `noindex` pages and `/partial/` fragments, at the address the text's header `<ptr>` gives; a text whose header gives none has no sitemap, and texts whose headers name two hosts refuse the run. `.edition-site`, `.edition-build` and `.edition-built` are the verb's own, and `.assetsignore` keeps them out of an upload. `site/deploy/README.md` says how the result goes live.
```
OUT       the directory to write the site into
--force   rebuild every published text, whatever the timestamps say
--jobs N  worker **processes** for the crawl; 1 crawls in this process and builds no pool [cores, capped]
--root --json --toon --pager
```
**Note** a text that is not published is on the landing page with its title, author, date, picture and count, and no link to anything the site does not hold. Its picture is written to `OUT/static/covers/`; one that cannot be cut is left out and refuses nothing.

### site progress [TEXT ...]
**Does** counts how far each book has got, in the words of the front page: the pages of text zoned, transcribed, ruled, translated where the book keeps translations, and proofread, with how much each rank did: `802/802 zoned (1 #gt, 801 #llm)`. About a minute for the longest book.
**Reads** what `corpus state` reads; what `ruling open` reads, for the pages built; `tei/`, for the rank of each mark; `review/_rounds/issues/`, which is not in git; the issues; `issues_before` in `project.json`. **Writes** the count to each book's `mz/progress.json`, derived: no `--commit`. **Exit** always 0. Measurement never gates.
**Note** **a page is ruled** where it is built and no `band`, `page_join`, `note_runover`, `compound`, `word`, `hyphen` or `which_entry` question stands on it, counted against every page it stands on. `no_entry` is not one: a name without an entry is no backlog. The ranks beside it are of marks (`@resp`), not pages.
**Note** **`proofread` is the pages agents' rounds have been over**, and the ranks beside it are of the issues filed: the editor's own reading leaves no record. `N/A` is said of a machine without the rounds as of a book that has had none.
```
TEXT   a text's folder; any number
--all  every text
--root --json --toon --pager
```

---

## corpus

Whole-corpus gates, and the census across every store. An action lands here only
if its subject is the corpus as a whole rather than one store. `state`,
`provenance`, `rules` and `mets` report and do not gate; they belong for the same
reason the gates do: no single store can answer them.

### corpus state PP-NNN [PP-NNN ...]
**Does** reports where each page has got to across every store at once, on one ladder: `scanned` → `zoned-mz` → `zoned-gt` → `ocr-mz` → `proposed` → `decided` → `ocr-gt` → `generated`. `stage` is the furthest rung reached; `skipped` names the rungs below it that are **not**, so a page that took a route the pipeline no longer offers stays visible instead of being summarised away. **`zoned-exempt` is a terminus off the side of the ladder**, not a rung on it.
**Reads** `project.json`'s rulings, and the presence of paths — `scans/`, `gt/zones/` + `mz/zones/` + the split lists, `gt/ocr/` + `mz/ocr/`, `gt/fig/`, `llm/`, `review/PP-NNN/`, `tei/`; what a leaf's verdict calls it, for a page not yet zoned — and, for a text that keeps translations, the page's TEI and `edition/translations/`. Otherwise never a file's contents, which is what makes it ~0.4 s over 832 pages and also why it cannot say whether a page's zoning is any *good*: that is `zones check`, and it costs a raster.
**Writes** —
**Exit** always 0. A census is measurement, not a gate.
**Note** **`next` is the command the page waits on**, with `(editor)` after it where only a human's act moves the page: `leaf queue`, `leaf accept`, `lines predict`, `zones predict`, `zones queue`, `zones accept`, `reading queue`, `reading accept`, `tei generate`; blank for a finished page. Read off which files exist, so it names the step and never says the step will pass. `--tally` counts them. `zones`, `ocr` and `fig` say `llm` for work that stands unreviewed, and the human rungs such a page goes without are not in `skipped`.
**Note** **the English is a track off the ladder, as `zoned-exempt` is.** A text that keeps translations (the 1900 *Materials*) has a second track after `generated`: `english` is `done`, `partial`, `none` or `stale` (a unit's source changed under its English, which outranks the rest), or `unreadable` for a file that is not JSON, which `translation check` fails, with `en_missing` and `en_stale` the unit counts `translation open` sums; blank for a text that keeps none, or a page with nothing to translate. `--tally` adds the pages in each state. It is the one column that reads contents — a unit is a digest of the text — and costs ~1.2 s over the *Materials*.
**Note** **`--all` enumerates `scans/`, not any store.** A page no store holds is the most interesting row this verb has, and enumerating a store would hide exactly those — which is also why `absent` is a stage rather than an omission.
**Note** **where the rulings have changed since the last full build it says so on stderr**, naming the tables, and that `tei generate --all` brings the pages up to date. It cannot name the pages: which ones a ruling reaches is known only by building them. `built` below is a page's own files alone.
**Note** **`generated` is the top rung**: a page in `tei/` that is `current`. `built` says how the page stands to its own files: `current`; `stale`, its text, zones or figure boxes written since; `orphan`, its text or zones gone. The last two drop to the rung their files reach, and `next` names the step. A changed ruling is not seen here, since it moves pages this cannot name without building them: `tei generate --all` rewrites whatever moved. It is the only rung one command fills corpus-wide, so a count below it at `ocr-gt` is a to-do rather than a finding.
**Note** **`zones` says `plate?` of a leaf out of the text on agents' word alone** (`llm/zones/`'s lists), and `plate` of one the editor ruled.
**Note** **`skipped` is the point of the ladder**: a page keyed with no prediction behind it, or zoned by hand with no machine zones, is a provenance fact no single store's verb could see. **A rung a route legitimately omits is not a skip**: `zoned-mz` first counted against every exempt page, which put 83 plates in the report and hid the one row that said something.
**Note** **`zoned-exempt` is where a ruled leaf stops, and it is deliberately not a rung.** A plate, blank, cover, map or apparatus leaf is *finished* the moment somebody rules it: it holds no zone file — `exempt => no zones`, the mark is the record — and there is no text on it to recognize, propose or generate, so it will never climb another step. It was reported as `zoned-gt` until this stage existed, which put 115 leaves in the column a reader scans for work still pending. It is kept out of `STAGES` because that tuple is the ladder and `skipped` is "every rung below the furthest that is absent" — a rung no text page can satisfy would read as a skip on all 717 of them, the same defect one column over. `skipped` is cleared on an exempt page for the same reason: the rungs above are steps that do not apply, not steps it failed to take.
**Note** **`--refs` and `--limit` are the worklist pair** — a bare ref list in scan order, capped, which is what a dispatch loop wants and what saved every caller from re-deriving it. Both are **refused with `--tally`** (exit 2) rather than quietly ignored: a tally lists no refs, and a count taken over a truncated row set is a census that is simply wrong while looking exactly like one that is right. `--limit` is not the silent truncation this project forbids — the caller named the number, so the bound sits at the call site, where every other cost here sits. `corpus state --all --stage ocr-gt --refs --limit 2` is "the first two pages ready to generate".
**Note** **`--context` windows over `scans/`, not over arithmetic.** `PP-NNN` says nothing about how long its part is, so a window is applied to the observed index list rather than computed — which clamps it at each part's end for free, steps over a gap in the sequence instead of counting it as a page, and never crosses a part boundary. `1-362` and `2-001` are neighbours in the binding and nowhere else, and a context spanning them would assert a continuity the scan index does not carry.
```
--all           every scan in scans/, whether or not any store holds it
--context SPEC  also the pages around those named, by scan index within the same
                part: N each way, +N ahead, -N behind, -N+M both. Counts are
                inclusive; a sign binds only its own side, so 5+3 is refused
                rather than guessed at. No-op with --all
--next STEP     only pages waiting on this step, as the `next` column names it;
                repeatable. `(editor)` may be left off
--stage NAME    only pages at this rung; repeatable. absent, scanned, zoned-mz,
                zoned-gt, ocr-mz, proposed, decided, ocr-gt, generated, zoned-exempt
--skipped       only pages that missed a rung below the one they reached
--tally         counts per rung instead of the rows; every rung listed, empty ones
                included — nothing-has-reached-it and everything-has-passed-it are
                different facts
--refs          the bare ref list instead of the rows, in scan order [off].
                Refused with --tally
--limit N       at most N rows, from the front of the scan order [no cap].
                Refused with --tally
--root --json --toon --pager
```

### corpus normalize REF|PATH [REF|PATH ...]
**Does** NFD conformance, §2.9 spacing, §2.10 marker spacing (a body reference sets tight, a note opener sets marker-space-text), and the lookalike census across every store. It prints the census **and** what a `--commit` would rewrite — two tables, because they are two code paths and a preview agreeing with itself is no preview.
**Scope of the census** the codepoint table sweeps every store whole; the **straight-quote and straight-apostrophe arms skip `edition/entities/` entirely**, because an entry is the editor's own voice and not a reproduction of the print, so "the book sets curly quotes" is not a premise that holds over it. NFD, marks and spacing still sweep that store — an alias spelled precomposed silently fails to match a page that spells it decomposed, which is the miss the whole gate exists for. **The ruling stores — a text's `rulings/` — are held to NFD alone**: a ruling names the very marks it rules on, so a fold, a lookalike or a spacing fix there would rewrite the evidence a row stands on.
**Reads** every corpus store, deduped by real path, so a file two globs reach is read once. Not `tei/book.xml`, whose pages it reads, and no mark in an English title of the Contents (`title_en`), which the edition spells its own way.
**Writes** corpus files in place under `--commit` — raw source, never a parsed tree, so element and attribute order cannot move.
**Exit** 1 on NFD drift, an unlicensed mark, spacing drift, or an unwritten fold (`fold_offenders`: a codepoint the text's `folds` ruling rewrites, located by line and token; `--commit` writes the sort, everywhere but `config/`). The lookalike census does **not** gate: it is a worklist needing a human ruling on what the page prints. `--commit` always exits 0. Exit 2 for nothing named, for targets together with `--all`, or for a **named path that does not exist**. **Also printed, as a closing `verdict` section** — see `reading check`; a clean scan and one whose findings do not block but which `--commit` would still rewrite are both exit 0 and are not the same result.
**Note** **the scope is a mixed positional list**, a `PP-NNN` ref or a path, and the two never collide because a ref's shape is closed. `harness corpus normalize 1-052 edition/authorities.json` scopes to both. It was `--path`, repeatable — a required file argument spelled as a flag, which is the smell the whole plural pass came out of.
**Note** **a path is checked for existence; a ref is not.** A ref fans out to six candidate files and most pages hold only some of them, so absence there is ordinary. A path typed out names one file, and the scoped walk starts from the corpus globs and *intersects* — so a mistyped or out-of-scope path contributes nothing and reports `files: 0` under a verdict reading "clean", which is indistinguishable from having passed. The pass depends on this: `/rebuild-groundtruth` normalizes `review/PP-NNN/decision.json` before restoring, and a clean verdict over a file nobody read is the one result that gate must never give.
**Note** **a named ref covers its own `proposal.json` where `--all` does not.** The corpus sweep excludes proposals on purpose (`normalize.PATH_ONLY_GLOBS`): a proposal for an already-finished page accumulates apostrophe hits that can never be resolved, so it would be permanent noise in a corpus-wide gate. Naming the page is the same explicit act `--path review/PP-NNN/proposal.json` was, so the mid-pass protection survives the change.
```
--all        every file the corpus globs reach
--commit     write the fixes; required to touch any file, scoped or not [off]
--root --json --toon --pager
```
**Note** **`--all` is ~8 s over ~2000 files and draws two bars, one per pass.** Two rather than one for the same reason there are two tables: a single bar spanning both would present two witnesses as one. It takes no `--jobs` — the sweep was benched twice, before and after a 2.2× optimization of `unlicensed_marks`, and is GIL-bound both times (`parallel.py`).

### corpus provenance
**Does** counts, per machine-written store, how many files record what produced them and which producers are present.
**Reads** `mz/zones/`, `mz/ocr/`, `mz/fig/`, `tei/`, and `scans/`. **Writes** —
**Exit** always 0. Measurement never gates, and an unwitnessed row is a fact about the store rather than a build failure.
**Note** **an unwitnessed file is one whose provenance cannot be *read back*, not one that is silent.** Every `mz/` store already carried something about its producer and no two carried it alike — four hand-built `<Processing>` blocks, one bare `f"{model} sha256:… device:…"`, one rule description, and an XML comment in `mz/tei/` that no XPath reached. A machine-readable block declares itself with a leading `harness: 1`; legacy free text counts as unwitnessed, deliberately, because that is what lets this number move when the stores are rebuilt and what stops a backfill being indistinguishable from a no-op. `producers` is the distinct set seen rather than a single row, so a store part-written by two versions of one command says so instead of averaging into one reassuring answer.
**Note** **`scans/` is in the count and is not under `mz/`.** It predates that split and every path in the repo names it where it is, but it is a rule's output like the rest — cut from the PDFs' own layers by `scans extract` — and each raster carries the same producer record in a PNG `tEXt` chunk that an ALTO carries in `processingStepSettings`. `read_producers` dispatches on the suffix, so this asks one question of three carriers. Leaving it out would have let the census answer "everything is witnessed" about the largest derived store in the corpus.
```
--root --json --toon --pager
```

### corpus rules
**Does** the keying rules this text is held to, one row per entry: its workspace's `config/keying.json` with the text's own laid over key by key (`keying.py`), each row naming the tier that set it and, for a text's own ruling, the attestation that licenses it.
**Reads** the workspace's and the text's `config/keying.json`. **Writes** — **Exit** 0, or 1 when the layers cannot be composed: a table the workspace does not define, a text override with no `_why`, a `_why` naming nothing the text sets, an orthographic base its mark is not licensed on.
**Note** **every gate that reads a notation table reads this**, and nothing reads a module constant: `corpus normalize`'s licence and lookalike checks, `tei validate`'s Tier-1 greps, `reading accept`'s refusal, `reading check`, `reading check --pool` and the transcription detectors all take the text's `Rules`. A file a workspace shares — `../edition/entities/` — is judged by the workspace's rules alone, never by whichever text ran the scan.
**Note** a text with no workspace is its own base: its file overrides nothing, so its entries need no `_why`. That is the fixture text's case, and a standalone text's.
```
--overrides  only the entries this text sets or deletes, not those it inherits
--root --json --toon --pager
```

### corpus mets STORE --out DIR
**Does** writes a METS manifest over one ALTO store, for importing that store into eScriptorium.
**Reads** the filenames in `STORE`. **Writes** `DIR/METS.xml`.
**Exit** always 0; a store holding no ALTOs is a usage error (2), as is a store outside the list.
```
STORE         gt/ocr, gt/fig, gt/zones, gt/lines, mz/ocr, mz/fig, mz/zones — or an
              ordered pair, gt/ocr,mz/ocr: every page either holds, the first
              winning, its file copied beside the manifest
--out DIR     where to write it; required, with no default
--root --json --toon --pager
```
**Note** **Was `fig mets`, and was never about figures.** `build_mets` takes filenames and returns markup; the `fig` group named the one caller it happened to have, while every ALTO store can be handed to eScriptorium. The store is a positional for `views build FARM`'s reason — a selector spelled as a flag is what that group already decided against. The old spelling errors with the new one.
**Note** **the combined export is a parameter, not a directory.** `ocr` and `zones` used to be accepted here as read views — symlink farms resolving each page to the human file where there was one — and were what you would hand to eScriptorium. They are gone; the same export is the pair form, and since no directory holds that set, `write_mets` copies each page's winning file beside the manifest and reports how many came from each store. A single store is a manifest only, as before. A pair refuses an out dir already holding page ALTOs, since a second run's leftovers would be manifested as this one's.
**Note** **`--out` is required so this cannot land back inside a store by omission**, and the file is always `METS.xml`, so two stores want two directories. Both stores that ever held a committed manifest proved why: `gt/fig/METS.xml` described a store rewritten under it, and `gt/ocr/METS.xml` — tracked from the baseline commit, missed when the `gt/fig` one was removed — manifested 20 files against a store of 663. A manifest is `#mz`, re-derived on every run so it fails rather than goes stale.

---

## views

The derived trees git does not carry: the scan farms (`scans/w-figs/`,
`scans/w-ocr/`), the segmenter's blotted rasters (`scans/w-figs-blotted/`), the
figure crops, and one farm per leaf kind (`scans/plate/`, `scans/blank/`,
`scans/cover/`, `scans/map/`, `scans/apparatus/`) holding the leaves ruled that
kind. A fresh clone has none of them. The group keeps its name from when two of
its members were read views over the paired stores — `ocr/` and `zones/`, the
human file winning — which were retired once every reader named a store.

The leaf farms are **registered from `zones.LEAF_KINDS` rather than listed**, so a
kind added to the vocabulary gets its farm by construction — an unregistered one
would read as a stray directory rather than a rebuildable tree. Their membership
is the split list, never the directory's contents, which is what lets a leaf
re-ruled `plate` → `blank` report `stale` on the farm it left instead of sitting
in both.

### views check [FARM ...]
**Does** one row per **named** derived tree: whether it exists, whether its membership still matches whatever decides it, and **how deep that comparison went**.
**Reads** the named farms' directories, plus the stores that decide each one's membership. Tests directories itself rather than going through a guarded enumerator — the verb that reports absence has to be callable in its presence.
**Writes** —
**Exit** 1 if any *named* farm `views build` can rebuild is `absent` or `stale`; 0 otherwise, so a missing `scans` or `train` is a row and not a failure. A gate rather than measurement: each is a real defect in this working copy with a one-command fix. Scoping the selection scopes the gate — asking about `w-figs` and getting exit 1 for a blot tree nobody mentioned would make the code unreadable. Exit 2 for nothing named, or for farms together with `--all`.
```
FARM...       which trees, space-separated: w-figs-blotted, w-figs, w-ocr,
              fig-crops, scans, train, plate, blank, cover, map, apparatus
--all         every farm this action handles
--root --json --toon --pager
```
**Note** the selector is a **positional, not a flag**. "Everything" must be *said* rather than implied, for symmetry with `build`, where the cost is real — a selector meaning "everything" on one action and needing to be spelled on the other is a difference the caller has to carry between two commands usually typed in sequence. It used to be spelled `all`, a *value* of the positional, which made this the one place in the CLI where everything was not `--all`; the old form is caught by the rename trap.
**Note** four states, and the fourth is the point. `absent` is the directory not existing; `stale` is membership disagreeing with the criterion, or a link pointing nowhere; `ok` is neither; **`?` is no verdict available** — `scans/` and `train/zones-seg/data/` have no criterion the harness can compute, and reporting `ok` there would be a clean bill of health nobody issued. `?` does not gate: it describes the check's reach, not the tree.
**Note** `verified` says how deep the comparison went, and `membership` is not a hedge — but it is a statement about *this verb*, not about what is knowable. Nothing here opens pixel data or the timestamps behind it, so `state: ok` must not be read as "up to date". What escapes any timestamp is a **deleted** figure ALTO, and that is a membership question anyway.
**Note** `dangling` counts links whose target has gone. On a machine without `scans/` the two selection farms report their whole membership as dangling, which is correct and deliberate — see `views build`.

### views build [FARM ...]
**Does** rebuilds the **named** derived trees, in registry order — never the order they were typed.
**Reads** the stores that decide each named farm's membership; `scans/` and `gt/fig/` for the blot.
**Writes** the named farms among `scans/w-figs-blotted/`, `scans/w-figs/`, `scans/w-ocr/`, `scans/fig-crops/` and the leaf farms — all derived. Writes on invocation with no `--commit`, like every other derived output: there the write *is* the action, and no authored store is touched.
**Exit** always 0 — a bare invocation naming no farm is a usage error (2), not a build of everything.
```
FARM...       which trees, space-separated: w-figs-blotted, w-figs, w-ocr,
              fig-crops, plate, blank, cover, map, apparatus
--all         every farm this action handles
--jobs N      worker threads for the per-page raster work; 1 runs serially and
              builds no pool [cores, capped]
--root --json --toon --pager
```
**Note** **the raster farms were always pooled here; what `--jobs` adds is the control arm.** `blot_all` and `crop_all` take a worker count and this verb passed none, which `parallel.workers` reads as "as many as the machine has" — so the sweep ran wide and there was no way to ask for the serial run a pooled one has to be diffable against. It draws a bar per farm now, too: one per farm rather than one across all of them, since each has its own denominator.
**Note** **`--all` must be said, and this verb is why.** Rebuilding `scans/w-figs-blotted/` repaints 252 page composites and is by a wide margin the most expensive thing in the harness — a cost entirely invisible at the call site, since nothing about `harness views build` suggests a corpus-wide raster pass. The caller who wanted one small farm rebuilt was the one paying it. **Name the farm**; `views build --all` is for a deliberate corpus-level sweep, the way `corpus normalize --all` is against naming the page.
**Note** **a farm whose builder must *read* an absent tree is skipped with a row**, never attempted and never silently dropped. The distinction is between what a builder opens and what its links merely point at: the blot builder reads pixels out of `scans/`, so with no `scans/` it cannot run; `w-figs` and `w-ocr` need only their tracked membership sources and build fine, leaving raster links that dangle — this repo's stated disposition for a link into an ignored tree. Hence exit 0 on a clone: building what can be built is the success case, and `views check` is what says what is still missing.
**Note** `scans/` and `train/zones-seg/data/` are reported by `check` and built by neither. `scans/` is cut by `scans extract` from `pdfs/`, whose entries are symlinks pointing outside the repo, so on a clone the rasters cannot be regenerated at all; `train/` is scratch that `train assemble zones` clobbers by design.

---

## train

The three models this project trains, one **track** each: the zone segmenter
(`zones`), the figure segmenter (`fig`) and the text recognizer (`ocr`). Four
acts apiece — mint the held-out split, lay out the training set, install a
checkpoint, score one — which is what makes this a group rather than three. For the
zones, `mark` also moves a page between the lists by hand, and `diff` sets the model's
bands beside yours page by page.

Everything about the *stores* stays behind: `zones predict`, `leaf predict` and
`lines predict` write `mz/` and are inference; `leaf queue` places a PDF's pictures by rule; `views
build` paints rasters; `check`/`edit`/`delete` are each store's own.

**TRACK is a positional with a per-action pool**, `views build FARM`'s shape and
for its reason — a selector spelled as a flag is what that group already decided
against. A one-value pool
(`train remap zones`) is honest: it says the act exists and applies to one track,
which is not the same statement as the act not existing. `ocr` is absent from
`install` and `score` because neither action exists for it: the recognizer is scored by the
`ketos test` that `assemble` reports, and installed by hand (`.claude/skills/train-ocr/`).

**No `--all` on what trains or installs.** Relinking every farm is one coherent act, which is why `views`
has one; assembling three unrelated training sets is not, and "everything" on the
most expensive verbs in the harness would be a trap.

**A flag that does not apply to the named track exits 2 rather than doing
nothing** — `--batch` is ocr's, `--min-iou` is fig's, `--model`/`--decode`/
`--jobs` are zones'.

**`--model` means one thing here, and Phase 1 of the fold is why it could.**
`train score zones --model` loads a checkpoint and segments in memory. `train score fig
--model` accepted a path, printed it in the report and **never opened it** — the
comparison is always `mz/fig/` against `gt/fig/`, so the report named a model it
had not consulted. Under one verb the flag means "score this checkpoint in
memory" and is refused for `fig`. What `train score fig` reports instead is the
producer read out of the store itself, which is the question `--model` was
pretending to answer; `corpus provenance` is the census over those records.

**Nothing here trains anything.** `assemble` reports the `ketos` invocation and
returns; a run holds the GPU for hours and belongs in the operator's own
terminal. The loops are `.claude/skills/train-zones/`, `train-figures/` and
`train-ocr/`.

### train mark TRACK SPLIT REF [REF ...]
**Does** puts each named page in the segmenter's `train` or `eval` list. What a leaf *is* — text, a plate, blank — is `leaf answer --kind`'s.
**Reads** `gt/zones/` split lists. **Writes** them under `--commit`.
**Exit** always 0.
**Emits** `marks` — `ref`, `was` (the mark it held, or empty), `now`, `dropped` (always 0 here).
**Note** a split may name a page nobody has keyed yet. Saving the page later keeps the mark it holds, so a held-out set drawn before keying stays held out.
```
TRACK     which model. One of: zones
SPLIT     one of: train, eval
--commit  actually write the marks [off — previews]
--root --json --toon --pager
```

### train diff TRACK [REF ...]
**Does** what differs between the two stores, paired by vertical overlap: `only_in_gt`, `only_in_mz`, `label`, `edge`. Prints a summary, then the rows, then a per-page **`departure`** table — a different question from the rows: not *what* differs but **how far the human went beyond the model**, on the scale `--remark-eval` selects held-out pages by (`identical` < `geometry only` < `a label differs` < `zone count differs` < `no prediction`, plus `exempt`, which is off the scale).
**Reads** both stores, `config/zones.json`, the split lists.
**Writes** —
**Exit** always 0 — measurement.
**Note** an aggregate: refs scope the summary rather than multiplying it, and the rows already carry `ref`.
**Note** **the `departure` section is scoped to `gt/zones/`, not to the intersection the rows above use**, so its page count is higher by exactly the pages nothing predicted. That is deliberate: `no prediction` is the strongest independence claim in the table, and a report visiting only pages that *have* a prediction can never emit it — a column advertising coverage it does not have.
**Note** **two thresholds meet in this output and they are not the same number.** `edge` fires above `min_zone_h_px` (30 px) and asks *is this a different segmentation*; `NUDGE_PX` (20 px) asks *did the human go beyond straightening edges*. So a page can report zero differences and still count independent — `1-052` does, at 22 px. Not a contradiction, but the looser question currently has the tighter bar, and moving either constant moves the eval set.
```
TRACK     which model. One of: zones
--all     every page present in both stores
--root --json --toon --pager
```

### train remark-eval TRACK
**Does** mints or extends a track's train/eval split — stratified per part, independent pages first, spread rather than taken off the front. **Additive**: a mark a human already made is never moved.
**Reads** *zones* — `gt/zones/`, the split lists.
**Reads** *fig* — `gt/fig/`, `gt/zones/`'s splits and `_ink_cache.json`.
**Reads** *ocr* — `gt/ocr/`, and the two split lists in it.
**Writes** *zones* — the split lists under `--commit`.
**Writes** *fig* — the two lists, with `--commit`.
**Writes** *ocr* — `gt/ocr/_train.lst`, `gt/ocr/_eval.lst` under `--commit`. Tracked — a split a model trained on is a record, not scratch.
**Exit** always 0 on every track — bookkeeping.
**Note** *fig* — the universe is **every page with a figure ALTO — exempt plates included** — plus the pages *witnessed* to have none. Exemption is a zone-track statement about the text column; plates are where figures live, so holding them out would hold out the corpus. Measured today: 252 positives, 506 negatives, and **44 of the positives are exempt pages**.
**Note** *fig* — **a negative is a keyed, non-exempt page whose ink verdict is `clean`, with no `gt/fig/` file.** The ink check is the witness — every band of ink accounted for by text zones alone, so there is nothing left for a figure to be. `1-191` is the proof it works: that check, not exemption status, is what exposed its undeclared photograph. A page whose bands were *excused* reads `ruled`, not `clean`, and is **unknown** rather than negative — an exemption makes the check read clean while hiding exactly the ink a figure would be. The live instances are `1-033`, `1-035`, `1-036`, all "scanner artifact".
**Note** *fig* — **the `unknown` count is reported, always.** The verdicts come from `gt/zones/_ink_cache.json`, which is derived and gitignored, and a stale entry reads unknown rather than clean — on a cold cache that is every page. A run that quietly trained on whatever negatives it happened to find would look exactly like a run on a small corpus, so the number is in the report and the note names `zones check --all --ink`.
**Note** *fig* — additive: a mark a human made is never moved. Held out has to stay held out, or the eval set drifts with whatever was keyed most recently and stops being one.
**Note** *ocr* — **the unit is the page, and this is the decision the track turns on.** kraken's own `--partition` divides the pooled *line* set and every recipe online uses it. Lines off one leaf share its ink weight, its wear, its bleed-through and the compositor's stick, so a model that has seen forty lines of a page has seen the conditions under which the other ten were printed. A line-level split then measures memorising a page rather than reading a new one — **and measures it high**, which is the direction nobody goes looking. `assemble` always passes `-t`/`-e`, which is what turns `--partition` off: kraken sets it to 1 when an evaluation set is named.
**Note** *ocr* — the default fraction is **0.10 against the two segmenters' 0.20**, because the unit here is a line: a tenth of 717 pages is ~3 000 held-out lines, where a tenth of the zone corpus would be a few dozen pages. Both tracks want an eval set big enough to separate two models; this one buys it for proportionally less of the training data.
```
TRACK         which model. One of: zones, fig, ocr
--fraction F  share to hold out [the track's own: 0.20 for the segmenters,
              0.10 for ocr, whose unit is a line]
--commit      write the split marks [off — reports]
--root --json --toon --pager
```

### train assemble TRACK
**Does** lays out a track's `train/zones-seg/data/`, `train/fig-seg/data/` or `train/text-rec/data/` from its split marks and **reports** the `ketos` invocation. Runs nothing.
**Reads** *zones* — `gt/zones/`, `scans/w-figs-blotted/`, the split lists.
**Reads** *fig* — `gt/fig/`, its split lists, `scans/`.
**Reads** *ocr* — `gt/ocr/`, the split lists, `scans/w-figs-blotted/`, `gt/lines/`; with `--right-lines`, `mz/ocr/`.
**Writes** *zones* — `train/zones-seg/data/` — the page links, the folded ALTOs and `train.lst`/`eval.lst` — and makes the empty `train/zones-seg/model/` the reported command writes its checkpoints into. Pure scratch, clobbered freely, because the split a model trained on travels in that model's own manifest.
**Writes** *fig* — `train/fig-seg/data/` — symlinks, synthesized ALTOs for the negatives, and `train.lst`/`eval.lst` — and makes `train/fig-seg/model/`, where the run's checkpoints go. Pure scratch; clobbered on every run.
**Writes** *ocr* — `train/text-rec/data/` (pure scratch, cleared on every run) and `train/text-rec/model/`, the latter empty so the reported `-o` runs as printed — kraken creates the output directory it is given but not its parents.
**Exit** *zones* — 1 if any listed page has no blotted raster.
**Exit** *fig* — always 0.
**Exit** *ocr* — 0 clean, 1 if any page's blot is missing.
**Note** *fig* — **the raster is the raw `scans/` page, never the blot.** `train assemble zones` links `scans/w-figs-blotted/` so the zone segmenter cannot learn figure-shaped body zones; here the blot paints this model's *target* white, so training on it would ask the model to find something that has been erased. It is also why these are two models rather than one with four classes: they read different rasters.
**Note** *fig* — **a negative page's ALTO is synthesized here and stored nowhere.** `gt/fig/` never holds an empty file — absence is how it records "no figures", and `views build w-figs-blotted`, `lines gaps` and the reader dispatch all read an existing file as "this page has figures". Verified against kraken 7.0.3 rather than assumed: an empty-region ALTO parses to a `baselines` container with no regions and `BaselineSet.add` accepts it as a page with none, which is what teaches the model that most pages are empty.
**Note** *fig* — the list entries are **relative and unresolved**. Resolving follows the symlink back to `gt/fig/` and silently trains on the store instead of the work dir — `train assemble zones` records that lesson and it applies verbatim.
**Note** *fig* — the command is **reported, not run**. Training holds the GPU for hours and belongs in your own terminal.
**Note** *ocr* — **the raster is the blot, the exact mirror of `train assemble fig`.** That track links the raw `scans/` because the blot paints *its* target white; this one links `scans/w-figs-blotted/` because that is what `lines predict` reads. One rule, opposite conclusions: a model is trained on the raster it will be asked to read. A line polygon abutting an inset figure — `1-283` is the standing case — is dewarped with that figure's ink in it on the raw page and with white in it on the blot. A page with no blot is refused rather than substituted.
**Note** *ocr* — **two silent shrinks, and neither fails.** kraken's `_validate_manifests` reads `-F`/`-t`/`-e` line by line, keeps what `os.path.isfile` accepts and **logs the rest as a warning**, so a `.lst` written with the wrong relative prefix compiles a smaller dataset and exits 0 — compare the line count `ketos compile` prints against `train_lines`/`eval_lines` here, which already exclude the empty lines `--skip-empty-lines` would drop. And a `gt/lines/` correction is a box a human drew over ink the segmenter left unboxed: `lines.page_lines` appends it at read time, so every other consumer in the harness sees it and `ketos compile -f alto` cannot. Reported apart as `corrections_excluded` rather than folded into a total — the one place in the harness where the merged view would overstate a set, by exactly the lines somebody went out of their way to add.
**Note** *ocr* — paths in the lists are **relative to the repo root and unresolved**. Resolving follows the symlink back into `gt/ocr/` and compiles the store instead of the work directory, which is `train assemble zones`'s recorded lesson and applies verbatim.
**Note** *ocr* — **the baseline `test` is reported with the run, and comes before the training.** It scores the installed `models/text-rec/text-rec.safetensors`, or `models/catmus-print-fondue-large.mlmodel` where none is installed, over the same eval manifest by the same command as the new model is scored by; `baseline` names which. It is scored again on every run because the held-out text is corrected between runs, and a score against the old text compares with nothing.
**Note** *ocr* — **going on from the installed model with the book it last learnt from trains at `-r 0.0001`**, a tenth of kraken's rate; its manifest's `text` says which book that is. With another book, from CATMuS or under `--scratch` the command names no rate, and kraken's 0.001 holds.
**Note** *ocr* — **a page off a PDF's text layer is laid out with its lines fitted to the ink** (`harness/linefit.py`), in the copy alone: that layer's boxes are font metrics, and leave final stops and dashes outside. `fitted` counts those lines. A line is left out of both lists where its box has no letters of its own or lies across two lines, where another line's box lies over it, or where the gaps in its ink are not where its text's spaces are, which shows a box standing a whole line off; so is one too short to tell that stands beside such a line. `fit_left_out` counts them and `train/text-rec/data/left_out.tsv` names each and why.
**Note** *ocr* — flags verified against `ketos --help` **and** kraken 7.0.3's own source, not against a tutorial. `-s`/`-d`/`--workers` are group-level, and on `ketos train` `-s` means `--spec`; `-u NFD` is said out loud because ketos normalizes nothing unless told and **`NFKC`/`NFKD` would destroy `ᵋ` U+1D4B and `˙` U+02D9**; `--resize union` keeps the base codec and appends the inventory where `new` would refit the output layer to this corpus alone, and kraken's installed `vgsl.py` trainer implements only `fail`/`union`/`new` — the help advertises `add` and `both` and `recognition.py`'s own mismatch error suggests `add`, and both crash, the trap `train assemble zones` already records for `segtrain`. `-e` takes a manifest naming a dataset, never a dataset, hence `data/eval.mft`.
**Note** *ocr* — **`--right-lines` compares the text with `mz/ocr/` to the character**, `¬` for a line-end hyphen counting as a mistake. A line with no draft is kept, since nothing says it was read right; the N are the same on every run; `right_left_out` counts the rest and `drafted_by` names the model whose mistakes these are. The held-out pages stay whole, or the score would compare with no other run's. A page laid out in part is a copy, never a link into `gt/ocr/`.
**Note** *ocr* — the loop, its measured state and the judgement in it are `.claude/skills/train-ocr/`. There is no `train install ocr` — `ocr` is absent from that action's pool; the skill gives the steps by hand.
```
TRACK      which model. One of: zones, fig, ocr
--scratch  train from random init: no -i, kraken's default spec — the one configuration
           in which the class-map permutation cannot arise [off]
--also BOOK=SHARE  *zones and ocr* — train on this share of another book's training pages too,
           the same ones every time; only this book's pages are held out. Repeatable
--unreviewed  *zones and ocr* — train on pages no human has checked as well: agents' zones in
           llm/zones/, and in llm/ocr/ the readings accepted from a model, this book's and
           for ocr those of `--also`. Of this book's, 0.2 and 0.15 are held out [off]
--no-gloss BOOK  *ocr only* — leave out that book's rows of gloss, the small type that
           translates the line above it. Repeatable
--batch N  *ocr only* — lines per forward pass in the reported command [8] — the first
           thing to lower if the run runs out of VRAM
--right-lines N  *ocr only* — train on every line the draft in mz/ocr/ got wrong and on N
           of those it got right [every line]
--epochs N  *ocr only* — train for exactly N epochs in the reported command [until 5 in a
           row score no better, and 10 at least]
--root --json --toon --pager
```

### train install TRACK CHECKPOINT
**Does** scores a checkpoint, **refuses a permuted class map**, then installs it into `models/zones-seg/` or `models/fig-seg/` with a manifest and the split it consumed.
**Reads** *zones* — the checkpoint, `gt/zones/`, the split lists.
**Reads** *fig* — the checkpoint, both stores, `train/fig-seg/data/*.lst`.
**Writes** *zones* — `models/zones-seg/` under `--commit`.
**Writes** *fig* — with `--commit`: `models/fig-seg/` — the weights, a manifest, and verbatim copies of the two split lists.
**Exit** *zones* — always 0; refuses a permuted map with an error.
**Exit** *fig* — 0; refuses by reporting rather than by exit code.
**Note** *zones* — **the preview costs what the commit costs — ~11 min — and that is not an oversight.** The score runs before the `--commit` check because it is a *precondition* of installing: the permutation refusal is derived from it and the manifest embeds it, so a preview is "run every check, print the numbers, stop before writing", not a cheaper mode. It cannot score `mz/zones/` instead, which holds a different model's output — a comparison whose two witnesses may be one. And there is no cheap subset: the permutation map is derived on the training pages, so the 580 cannot be skipped to reach the refusal. **The second run is free**: predictions are cached on the checkpoint's own sha256 (see `train score zones`), so the `--commit` that follows a preview replays in about five seconds.
**Note** *zones* — **it scores with `dp`, the same decoder `train score zones` shows you, and the manifest records which.** It scored `raw` until 2026-08-22 — not by choice but because `score`'s *function* default disagreed with its CLI default, so installing a model measured it undecoded (61.3% precision against 90.8% on identical weights) and wrote that into the manifest, where it silently failed to match what `train score zones` printed for the same checkpoint. Both defaults are now `dp`, a test holds them equal, and the manifest carries a `decode` field: a figure with a 30-point twin has to say which one it is. **Manifests written before that date hold `raw` scores and no `decode` key.**
**Note** *fig* — everything that makes a checkpoint trustworthy is a **precondition of installing it**, so the score runs first, the manifest is written before the weights, and the copy is last — `train install zones`'s shape and its reasoning.
**Note** *fig* — with two classes the permutation test degenerates to a **swap test**, and it is still worth running: `--resize new` renumbers the output layer, and a model that learned "caption" on the channel it calls "picture" scores plausibly on counts while being wrong about every box.
**Note** *fig* — **refuses if `train/fig-seg/data/*.lst` are gone.** The split a run consumed has to be frozen beside the model, or its scores belong to a division nobody kept. Manifest paths are relative to the repo root: it is committed, and a record of one machine's filesystem is no record.
```
TRACK        which model. One of: zones, fig
CHECKPOINT   the .safetensors a run wrote — `best_<score>.safetensors` in the
             run's own directory, ketos putting the accuracy in the filename
--name NAME  installed model name [the track's own]
--device DEV torch device [auto]
--jobs N     worker **processes** for the scoring pass; 1 keeps the
             single-process path [cores, capped by free VRAM]
--unreviewed  *zones only* — score the pages only agents have zoned as well, against
             llm/zones/, and say so in the manifest. For a model trained on them [off]
--commit     copy the checkpoint and its split into models/; preview otherwise
--root --json --toon --pager
```

### train score TRACK
**Does** compares a track's `mz/` store against its ground truth, per split and never blended.
**Reads** *zones* — `gt/zones/`, `mz/zones/` or `--model`, the frozen split lists.
**Reads** *fig* — both stores and the split lists.
**Writes** —
**Exit** *zones* — always 0 — measurement. Exit 2 if the frozen split lists are gone: without them the training pages cannot be told from the rest, and a comparison whose witnesses may be one witness must refuse.
**Exit** *fig* — always 0. Measurement never gates.
**Note** *zones* — **read the `independence` row before the recall figure above it.** A held-out set half of which is the model's own segmentation with the edges pulled straight measures how well the model agrees with itself, and the number cannot say so. `_independent` has been the rule `remark-eval` selects on since the set was drawn and nothing reported it afterwards; as of 2026-08-04 the frozen eval set is **64 independent of 138** (77 `geometry only`, 4 `identical`), i.e. the quota was filled past the independent pool. `no_prediction` reads 0 without `--model`, since the scored set is then the intersection of the two stores; with `--model` every keyed page is a candidate and the column is live.
**Note** *zones* — **`--model` is minutes, and a bare run is seconds.** Reading `mz/zones/` is ~0.1 s over the corpus; segmenting a checkpoint in memory is **~7 min under `dp`, ~11 min under `raw`** (measured warm against the installed model over 717 pages: 0.58 and 0.96 s a page), because that is what measuring a model *before* it is trusted costs. It draws a bar, and it ran silently until 2026-08-22, which is indistinguishable from a hung process. **Do not carry `lines predict`'s ~14 s/page over to this verb** — that sweep traces baselines and this model is region-only, and the mistake was made here first, putting "~2.8 h" in this file for an eleven-minute run.
**Note** *zones* — **`--jobs` here means processes, and the pool is worth it because the sweep is CPU-bound with the card idle.** Measured with `/usr/bin/time -v`: 123% of one CPU over a 90 s run on a 16-core machine, GPU utilization indistinguishable from the desktop's own idle. Four workers do 206 pages where one does 73 in the same 100 s — **2.8×**, the same figure `lines predict` measured for four processes. Each worker holds ~1.4 GB on the card, and the parent holds none: the cache key is the checkpoint's file hash, so nothing here loads a model unless it is going to segment with it.
**Note** *zones* — the predictions are **cached under `mz/zones/_pred_cache/`**, keyed on the checkpoint's sha256, the decoder, and (for `dp`) the config digest — so a re-run, or the `install` that follows, replays in about five seconds instead of segmenting again. `predictions_cached` in the report says how many pages came back that way. A stale entry is a miss, never a stale hit: each is stamped with its blot's mtime and size.
**Note** *fig* — **matched by area overlap, not by y.** `train score zones` pairs on vertical overlap because zones are bands; pairing figures that way would call two side-by-side pictures one match.
**Note** *fig* — **pictures and captions are scored apart.** They differ by an order of magnitude in area, so one blended figure recall would be carried by whichever class is commoner and would hide a model that finds every picture and no caption.
**Note** *fig* — **pages witnessed to have no figures are their own bucket.** Two thirds of the corpus is negatives, and a box predicted on one is a false positive with nowhere else to be counted; folding those into the picture precision would let a model that hallucinates on empty pages hide behind the pages that have some.
**Note** *fig* — per split and **never blended**, for `train score zones`'s reason: agreement on the trained-on pages is the editor's own judgement read back.
```
TRACK              which model. One of: zones, fig
--model PATH       *zones only* — segment this checkpoint in memory instead of reading mz/zones/ [read mz/]
--decode {raw,dp}  *zones only* — [dp]
--device DEV       torch device [auto]
--jobs N           *zones only* — worker **processes** for the segmentation; 1 keeps the single-process path [cores, capped by free VRAM]
--min-iou F        *fig only* — area overlap at which a predicted box counts as found [0.5]
--unreviewed       *zones only* — score the pages only agents have zoned as well, against llm/zones/ [off]
--root --json --toon --pager
```

### train remap TRACK
**Does** puts the learned names back on the model's output channels, when `score` shows a consistent relabelling rather than a weak model. Derives the map on the training pages and refuses unless it is 1-1 and holds out.
**Reads** *zones* — the model, `gt/zones/`.
**Writes** *zones* — the model's class map under `--commit`, keeping the original as `.bak`.
**Exit** *zones* — always 0.
```
TRACK         which model. One of: zones
--model PATH  *zones only* — the model to repair. One named here is measured itself, in
              memory, and not by mz/zones/, another model's work [models/zones-seg/zones-seg.safetensors]
--device DEV  torch device [auto]
--jobs N      worker **processes** for the measuring; 1 keeps the single-process path [cores, capped by free VRAM]
--unreviewed  *zones only* — measure on the pages only agents have zoned as well, against llm/zones/ [off]
--commit      rewrite the class map [off — previews]
--root --json --toon --pager
```

---

## agents

Cache telemetry over a dispatched batch. The only group that touches no corpus store: it reads Claude Code's task
transcripts, and DeepSeek Harness's logs of the agents run there, and writes nothing. Nothing here gates.

### agents usage
**Does** per-agent cache reads and writes for one session's dispatched agents, then groups them into cohorts. **The opening total is the diagnostic** — `read + write` on an agent's first request is what its context cost to establish, whatever the cache did with it, so siblings dispatched with identical prompts must open at the same number. Two agents join one cohort when they agree on model *and* opening, which is exactly the condition under which they could have shared a cached prefix. Six readers dispatched together should appear as one cohort of six; appearing as six singletons means a byte varies ahead of the shared block, and the openings say how much. A large `tail` write is ordinary by contrast: content behind the prefix was going to be written anyway.
**Reads** `/tmp/claude-*/<project-slug>/*/tasks/*.output`, or under `--tasks` any directory of `*.output` or `agent-*.jsonl` — the latter is all a Workflow run leaves, in `~/.claude/projects/<slug>/<session>/subagents/workflows/<run>/`, and the default discovery does not find it. And `~/.dsh/sessions/*/*/session.v*.jsonl.zstd` (`$DSH_HOME`), those that ran in this project. **Writes** — **Exit** always 0.
```
--session S  one session, by slug or id prefix — what tells two concurrent
             sessions apart when both are dispatching
--all        every session this project has transcripts for, not just the newest
--since T    only agents whose first request sorts at or after this: a duration
             back from now (30s, 5m, 2h, 1d) or an ISO date or stamp [no window]
--tasks DIR  the task-transcript directory [the newest session for --root's
             project that has any]
--plan {max20,max5,pro}  impute money as well as credits, against this subscription's
             published allowance — adds `pct_5h`, `pct_week` and `usd` to the
             cost section. One of `pro`, `max5`, `max20` [credits only]
--root --json --toon --pager
```
**Emits** seven sections, plus `also_dispatching` when it applies: `scope` (project, the session **names** in view, the agent types in them, the agent count, how many are `gone`, their transcripts cleaned away, and `unmetered`, the replies a log gives no token count for, which the totals are short by), `agents` (one row each — its `cohort`, type off `attributionAgent`, model, effort, TTL tier, `opening`, the `tail` written after it, terminal context `ctx`, `saved`, the calls its guard `refused`, and the agent's `first` and `last` request stamps), `preamble`, `cohorts`, `classes`, `cost`, `warmth`.
**Note** **an agent run on DeepSeek Harness is in the same tables** (`harness/dsh.py`). Its session's preset is named for its file in `.claude/agents/`, and any other session in the project is somebody working in DSH, and is left out. The folder it ran in stands for a session, `dsh:` and the folder's name, so a batch run from one place is one scope: `--session dsh:run`, with `--since` for the latest. Asked from a Claude session the default scope is usually that session's own, and `also_dispatching` names the other.
**Note** **what DSH's provider did not find in its cache counts as written to it**, since it caches by itself and reports no writes; `opening` then means what it does for Claude. Such a cache works in blocks, so an agent is `warm` where more of its opening was read than not. It promises no lifetime, and `warmth` says nothing of it.
**Note** **`api_usd` is money, for a model paid for by the token** (`PRICES`), by its whole name: the date in it and the tier (`-flex`, `-spot`) each change the price. `credits` is null there, and the two are never added. Cached input is `free_read` by name and is charged for in this column.
**Note** **`cost` is the batch's bill, in credits, one row per cohort and an `ALL` over the scope.** Credits and not tokens, because the two rank batches differently: output costs five times input at every tier, so a fan-out that reads much and writes little is cheap in credits and dear in tokens. The token total that sums cache reads is the worst of the three — reads are free on a subscription and here run 34× the billed volume — and three chapters of this project were first reported off exactly that column, wrong by more than an order of magnitude in the flattering direction. `billed_in` is `in + write` (the rate does not distinguish them) and `free_read` is excluded from it, which is what the whole `read`/`write` split in this verb is for. `per_agent` is the column a dispatcher acts on, since an agent here is a page: it makes two batches of different sizes comparable, and it is what moves when the contract or the spec changes. `out_pct` says how much of the bill was output — the half a prompt change has to shift.
**Note** **an unpriced model gets no number, not a neighbour's rate.** `usage.rates` matches the family substring off the recorded model string, so `sonnet-5` and any successor carrying its family resolve; a family the table has never been told about reports `credits` as null with the model named in `note`, and the `ALL` row says how many agents it could not price so a total is never quietly partial. The rates differ by more than 2× between tiers, so a guess is not a small error and nothing downstream would re-open it.
**Note** **the `ALL` row is summed from the cohort rows, never re-costed over the pooled agents.** A scope can hold two models and one rate cannot be applied to both; costing the pool with a blank model reported a null total for a scope every row of which was priced. Its `per_agent` divides by the agents actually priced rather than the headcount.
**Note** the rates, allowances and list prices are one sourced block in `usage.py` (`CREDIT_DENOM`, `FAMILY_RATES`, `PLANS`), from <https://she-llac.com/claude-limits>. The published rates are all fifteenths, so the denominator is named once and the table holds numerators — a rate change is a row to edit rather than six decimals to re-derive. `usd` converts the monthly list price at 12/52 rather than a quarter: a week is not a month over four and the 8% gap is wider than most differences this table gets read for. **Nothing in `--plan` is measured** — it is arithmetic on that block, and the credits are the figure with a witness.
**Note** **`classes` is the batch's context decomposed into what it is made of** — one row per class per cohort, largest first, plus an `ALL` row carrying the sum the shares are taken against. `opening` is the shared prefix; `raster` an image read; `text` a file read; `command` a tool's stdout; `write` a Write or Edit; `message` a turn someone sent; `none` a reply that called nothing; `mixed` calls of more than one class made in one reply, whose results come back as one figure. Every request's growth belongs to exactly one class and the growths sum to the terminal context, so `pct` is a share of something real rather than of a total invented for the table. `mean` and `max` are what separate a class that is large because it is expensive from one that is large because it recurs: a fan-out where `raster` has a high mean is reading big crops, one where it has a high count is reading many.
**Note** **`refused` and `failed` are split out of `command`, and they are not the same finding.** A refused call never ran — a guard hook stopped it — so every token it cost bought nothing. A failed one ran and exited non-zero, which includes a gate doing its job: `reading check` reporting an advisory lands in `failed` and is not waste. Only `refused` is unambiguously spend with no return, and it is the column to read when asking whether a standing brief and a guard allowlist agree. On the first batch measured this way, four readers spent 10 requests and 2,679 tokens on refusals — three of them trying `ls`, two `cat`, three a shell operator.
**Note** **`reply` is a column and not a class**, because it is orthogonal: every request has one and it belongs to no tool. Its `ALL` total is what the batch spent thinking and writing, as against what it read.
**Note** **requests are counted per `requestId`, not per record.** A request emits several usage records as it streams and the early ones carry a partial `output_tokens`; counting records ran `reqs` two to four times high and every sum with it.
**Note** **cohorts and preambles group by agent type**, not by model alone. Opening very nearly decides it — two types have different system prompts and so cannot open at the same total — but "very nearly" is not a grouping rule, and pooling two types' turn-1s reports a variant count for a batch that was fine.
**Note** the saving columns: `saved` is the prefix the warm siblings read instead of writing, `originated` what the batch made once, `if_all_cold` what it would have cost with no sharing, and `asymptote` the limit `(N-1)P / (N(P+W))` tends to, which is `P/(P+W)`. **An asymptote and not a ceiling, because it is never reached** — `(N-1)/N` is never 1, so even a batch where every sibling after the first opened warm reports a shortfall against it, and that shortfall is arithmetic rather than a defect to chase. `own` — the mean per-agent work beyond the prefix — sits beside it so the ratio is checkable rather than asserted: an asymptote near 50% means `opening` and `own` are near equal, which is a fact about the pass being measured and not a property of the arithmetic.
**Note** `ctx` is the agent's terminal context, which is the *shape* of the per-agent figure the harness itself reports — a terminal measure, not a sum, since an agent's context is re-sent every request — and lands within ~0.6% of it. It is **not** claimed as a reproduction; the exact composition is not established.
**Note** **`chars` is the one column not in tokens, and is signed because it is what a turn adds.** No per-message token count is recorded anywhere: `opening` covers the system prompt and the whole preamble undivided, and every preamble turn arrives before the first request, so there is no earlier measurement to diff against. A per-turn token figure would be a `chars/4` estimate beside nine measured counts, or a controlled experiment nobody has run — two agents of one type whose preambles differ in exactly one known way, with no memory write in between. That control matters: between two real batches the prompt shrank by 1,043 characters and the opening rose 154 tokens, because a reader had written a memory file and the memory index is in the system prompt.
**Note** **`preamble` is where a broken prefix is actually visible.** It is one row per user turn ahead of the first reply — the whole of what a launch order can affect — carrying that turn's label, its size, and how many *distinct* variants the agents in scope had of it. A cohort table says openings disagree; this says which turn disagrees, and since a prefix ends at the first differing byte, the first turn with more than one variant costs everything after it. A preloaded skill labels itself (`skill: read-moll-page`), so the question "what is the 21k?" is answered without opening a transcript.
**Note** **the default scope is one session, and `also_dispatching` says when that was a choice.** Two passes here fan out over pages — the Bogoras readers and the Moll ones — from different sessions, so both being out at once is ordinary. Bare `agents usage` reports the *newest* session, which with two batches running is a coin flip that can land differently between two runs of the command; every column would be right, about a batch you were not asking after. So any other session that has written within the subagent cache TTL is listed by id and quiet-time, and `--session` takes that id by prefix. It reports and never chooses: `scope` names the sessions actually in view rather than counting the directories searched, which under `--session` was every session the project has.
**Note** **the rows are ordered by `first`, not `last`.** Launch order is what the table is read for — one member of a cohort writes the shared prefix and the rest read it, so who opened first is who paid, and a stagger is a claim about `first` alone. Ordering by `last` let duration talk over launch order: an agent that opened first and ran long sorted below one dispatched minutes after it. Both stamps are in the row, so the gap between them is the agent's own span.
**Note** **the TTL is read, not assumed.** A request records which tier its write bought under `usage.cache_creation`, so `warmth` reports the measured clock rather than a constant taken from the documentation. Where agents in scope disagree the shortest wins: a prefix is warm only while every witness to it still is, and the optimistic reading would send a batch at a cold cache. `TTL` survives only as the fallback for a scope that wrote nothing, and says so in the row.
**Note** the system prompt is **not** in a transcript. It is inferred as `opening - preamble` and never reported as though it had been read, which is why `opening` is the figure this verb leads with.
**Note** **the cohorts are numbered, and the number is how a batch is named.** `c1` is the oldest cohort in scope and the newest has the highest number, matching the order `cohorts` prints in; the id appears on every `agents` row too, so which reader belongs to which fan-out is readable without matching openings by eye. **Scope-relative by construction** — the ids describe this invocation's grouping, so `--since` or `--all` renumbers them and nothing should store one. `agents transcript --cohort c4` is what they are for: a question about the batch rather than about one of its readers.
**Note** **a cohort of one claims nothing.** A lone agent had nobody to share with, so its opening is reported as `singleton — nothing to share` rather than as a shared prefix. Calling one agent's opening a shared prefix is the fabricated measurement this verb exists to catch, and it would be a poor thing for the verb to commit itself.
**Note** `missed` is `(agents - 1 - warm) x opening`: one member of a cohort must always write the prefix, so `agents - 1` reads is the ceiling. The gap is what staggering the first launch buys, and it is zero when every sibling after the first read what the first wrote.
**Note** **`warmth` is the only pre-flight signal there is.** The cache cannot be queried, so the age of the last request against the five-minute subagent TTL is the whole of what can be said — subagents cache on that clock even where the parent session holds a longer one.
**Note** **an unparseable `--since` is a usage error, not an empty result.** Comparison is lexicographic, so `5m` sorts *after* every ISO stamp there will ever be: before the relative form was supported, passing it filtered every agent out and printed an empty table at exit 0 — a wrong answer wearing the shape of a right one. The stamp is also truncated before comparison rather than carrying a `Z`, since transcript stamps have fractional seconds and `…:00Z` sorts after `…:00.5Z`.
**Note** the session is discovered from `--root`, whose path Claude Code slugs into the transcript directory name; the newest session *that has transcripts* wins, since a session that dispatched nothing has a `tasks/` directory too and picking it would report the empty batch as the batch.

### agents batch PASS
**Does** sends a queue of pages to DeepSeek, a page an agent, or a round's names or lists, a batch an agent, which is then the "page" below (`harness/agent_batch.py`): the queue `zones queue`, `reading queue`, `ruling queue --agent entry`, `ruling queue --agent word` (the pass `words`) or `issue queue` wrote, by the agent file and under the guard a Claude agent has. Without `--commit`, what it should cost: the pages times the mean of such pages before, failed tries counted, with the middle one and the middle eight tenths. No such page before, no figure.
**Reads** `review/_queue.txt` or the zoning queue, `config/deepseek.json` (the model and tier of each pass, how many at once, and a `limit_usd` if one is set), `data/agent_runs.jsonl`.
**Writes** under `--commit`: `review/PP-NNN/zones.json`, or `proposal.json` with the numbers and records beside it; for `entry` the entries and the rulings, by `entity add`, and each agent's report in `review/_rounds/ROUND/said/`; `data/agent_runs.jsonl`, a line a session; and while it runs a copy of the book under `scratch/`.
**Exit** 0 every page home, or an estimate; 1 a page left, nothing queued, or a guard that did not hold; 2 usage.
**Note** **nothing is sent until a live agent has been refused a page of `gt/ocr/`.** DSH starts without a plugin that fails to load, and the guards are one.
**Note** **a page comes home as its session ends, if the agent stopped by itself and the work is whole**: every line read, or a verdict `zones check` passes. A reading whose agent had it pass `reading check`, and changed nothing after, comes home though the session was cut off. It is tried twice, and the second agent is told what was wrong. A page with print no line holds is not sent, since no agent may mend that, and says so. What is left is on the queue still, unclaimed, for Claude's agents, and so is everything not sent when the account, or a `limit_usd`, ran out: do not wait for more.
**Note** **entry agents share one copy of the entries and file in it**, so each sees what the others wrote; what one filed is filed in the book after all that were filed before it. What the book refuses stays claimed, with its file in `scratch/rulings/`, to be mended and filed by hand. The round is queued `--by` the model, its name without the tier, and its rows are read over like any other's.
**Note** **`issues` agents file in a copy that has the book's issues**, and a batch's own are filed in the book when it is done, under numbers of the book's, with the replies and the words called good. An issue the book refuses is kept in `review/_rounds/issues/ROUND/refused/`.
**Note** **nothing more is sent once an agent fails on a file they all read**: a command of its stopped on one that is no page's and no draft, such as a book's `project.json` or an entry, and never ran again after. No agent may mend it, so each would work to the end and file nothing. Those out finish; `stopped` names the file and what is wrong with it.
**Note** `reading check` and `reading accept` are still to be run, as after any batch.
```
WHAT      zones, reading, entry, issues, words
--commit  send them [off]
--round ROUND  the round, of `entry`, `words` and `issues` only
--jobs N  how many agents at once [config/deepseek.json's]
--root --json --toon --pager
```

### agents spent
**Does** what DeepSeek has cost this book, by pass and model and in all: pages home, sessions, dollars, how much of it on tries that failed, and a page's share. Claude's agents are `agents usage`'s, in credits.
**Reads** `data/agent_runs.jsonl`. **Writes** — **Exit** always 0.
```
--pages  a row a page as well, the dearest first
--root --json --toon --pager
```

### agents transcript [AGENT ...]
**Does** one named agent's requests in order — or a whole cohort's under `--cohort` — with what each one added to its context and where that came from. **`added` is the column**: a request's whole context is `in + read + write`, so the difference between consecutive requests is what arrived between them. Reading down it catches a duplicated block, which no per-agent total can — a contract re-injected on resume showed up as +14,916 on request 2 of three separate readers, identical to the token, and was invisible in every summary. `note` and `detail` name the arrival from the tool the *previous* request called, since its result is what the growth is made of: `read raster moll-046.png`, `ran command … zoom moll-046:15,33`, `write file`. `via` says whether that growth was paid for — `read` is a context served whole from cache, `write` is the only kind that costs.
**Reads** as `agents usage`. **Writes** — **Exit** always 0; 2 if no transcript matches an AGENT, if no cohort matches `--cohort`, or if neither AGENT nor `--cohort` is given.
```
AGENT...     agent id, or its leading characters — what `usage` prints
--cohort ID  every agent of one cohort — a batch, as `usage` groups it (c1, c2,
             …); exactly one of AGENT or this
--session S  one session, by slug or id prefix — scopes --cohort, whose ids are
             relative to the agents in view
--all        every session this project has transcripts for, not just the newest
             — scopes --cohort
--tasks DIR  the task-transcript directory [the newest session for --root's
             project that has any]
--root --json --toon --pager
```
**Emits** `transcript`, then the same `classes` breakdown `usage` prints per cohort — over whatever was named, so `--cohort` gives the batch's and a list of ids gives those agents'.
**Note** **`added` splits into `reply` and `result`, and the split is measured rather than apportioned.** What arrives between two requests is the agent's own reply — which stays in context — plus what its tool returned, and the reply's size is recorded on the earlier request, so subtracting it leaves the result exactly. The subtraction is checkable, not assumed: two readers refused an identical `ls` after replies of 4,843 and 4,634 tokens both came out at **138** for the refusal. That is the reason for the column — in the raw delta that call reads as +4,981, and 138 of it was the tool's, so `added` alone makes a reader that thought hard before a cheap call look like an expensive call. `result` is left signed: a negative would mean the decomposition does not hold there, and clamping it to zero would hide the one case worth seeing.
**Note** an AGENT matching nothing is a usage error, not an empty table: a mistyped id and an agent that never ran are different facts and only one of them is the caller's to fix. `--cohort` refuses the same way, naming the ids that are in scope.
**Note** **`--cohort` reuses `usage`'s own grouping rather than re-deriving one.** The cohort is already what the transcripts hold that is closest to "the batch you dispatched", and the per-request decomposition is already taken to build it — so this flag reads that walk instead of a second pass over the same files, which would be two paths to one number with two chances to disagree.
**Note** request 1 has no predecessor, so its `added` is the opening itself — the system prompt and the whole preamble in one sum, undivided because nothing in the record divides them.

---

## verbs

This file, addressed by verb. The only group that documents the CLI rather than
touching the corpus, and the only one whose source is a document rather than a
store. Reports; nothing here gates.

### verbs show [GROUP [ACTION]]
**Does** prints one action's entry, or a whole group's plus the Conventions that bind every action, or — named with nothing — the list of every action there is.
**Reads** `harness/VERBS.md`.
**Writes** —
**Exit** 0; exit 2 for a name that matches no action, which reports the near misses rather than an empty table.
**Note** **it exists because reading the whole reference is expensive enough to distort a pass.** A `groundtruth-reader` mid-page wanted the surface of its own commands, `Read` this file twice — 22,517 tokens then 10,734 — and spent a fifth of that page's entire context on it, more than every folio hunt on the page put together. It was not misbehaving: its contract says the CLI is documented here, `--help` is thin in places, and nothing offered a way to consult one entry. `verbs show reading zoom` is under a thousand.
**Note** it slices the committed file on the `### group action` headings the file already carries, so there is no second copy and nothing to drift. `test_cli_surface.py` still gates the file against the click tree in both directions.
```
--root --json --toon --pager
```
