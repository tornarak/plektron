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
the command names something on that page: `tei context` (the payload is one page's
whole contract), `proposal set`, `replace` and `shift`, `tei erratum` and
`transpose`, `ocr split`, `move`, `box` and `omit`, `leaf look`, `translation note`.
A flag that names something only one page has — `--out`, `zones check --lines`,
`proposal --path` — refuses a second ref rather than picking one.

**One ref emits what it always did; several pool.** The records gain `ref` as
their first field and land in one table, which is the shape `emit.py` argues
for. An action emitting two tables emits two pooled tables; a list-valued field
becomes its own ref-keyed table, since a nested list degrades the whole outer
table to the verbose form. `tei validate` is the exception and prints one
rendered report per ref, `# REF` separated, because prose does not pool. The
aggregating actions — `ocr corrections`, `proposal marks`, `zones diff`, `zones
paragraphs`, `corpus normalize` — take refs as a *scope* and return one report
however many were named. **Exit is the worst across refs**, and every ref is
parsed before any work is done, so a typo in the fifth cannot leave four pages
written.

**A corpus run is `--all`, never an omission.** Where an action has a
corpus-wide form, the flag says so and its help names *what it enumerates* —
"every page" is four different sets here. Naming nothing is a usage error.
`--all`, refs and `--itinerary` are three ways of naming a work-list and exactly
one may be used. Some plural actions deliberately have no `--all`;
`test_cli_surface.py`'s `NO_ALL_OK` lists them, each with why. **`--all` does not clobber prior work without `--force`** — `ocr
predict` and `zones predict` skip what a store already holds, `ocr restore`
skips a page whose ground truth is newer than its decision, `ocr blot` a page
whose blot is newer than its ALTO. `zones blot` repaints unconditionally: skip
policy there waits on the dependency graph, which is a sprint of its own.

**A listed form has its key beside it.** The listings a ruling is written from print `key`,
the ASCII spelling of `config/handle.json`, `""` where a form has none. Where a listing shows a
line to be quoted from, the forms in it stand as `{key}`. Another book's is `{chukchi:key}`.

**What is written after the ground truth names a form by that key** (`harness/names.py`).
An argument that is a form takes the key, braces or none; one that is prose, a title or a
note takes `{key}` in it, and `{=…}` for a name in such letters that no book prints, which
is let through and listed. A form typed outright, a key that names nothing and a stray
brace are refused, and the message says what to write. Reading a page is not under this
rule: a reader may type what it sees.

**Report by default; `--commit` writes.** It is the only write-enable, and it
gates every tracked store: `gt/` with its split and exemption sidecars, `llm/`,
`edition/`, `rulings/`, `tei/patches/`, `data/`, `models/`, the readers' transcluded
blocks — and `zones propose`, whose `mz/zones/` is a rule's. Derived output writes on
invocation — the pages in `tei/`, crops, sheets, zoom, blots, `mz/` predictions,
`review.html`, the assemble scratch — because there the write *is* the action and the
same command rebuilds it. `proposal.json` is a working file of a live pass, kept with
a `.prev` and a journal, and its editors write directly. The browser editors (`zones
edit`, `ocr edit`, `ocr review`, `fig review`, `edition serve`) save without
`--commit` too: the save click is the human act the flag exists to demand, and a flag
typed before the page was ever seen would attest nothing.

**Every derived raster says what made it, in the file.** The blots, the line and
figure crops, the numbered page and every contact sheet carry their producer in a
PNG `tEXt` chunk — the same settings string an ALTO's `processingStepSettings`
carries, written by `provenance.png_meta` and read back by `provenance.read_producers`,
so `corpus provenance` counts a raster store exactly as it counts `tei/`. The
record names the master it was cut from **and its digest**, and the store it was
painted from: `ocr blot` paints from `gt/lines/` *or `mz/ocr/`*, and a composite
of `#gt` and `#mz` lines that does not say which is a picture a human is asked to
ratify against with no way to tell what it asserts. Not repeated per verb below.
Link farms carry nothing of their own and need nothing — a symlink resolves to a
master that is already stamped.

**Exit codes.** `0` clean · `1` a documented gate failed · `2` usage error or a
caught exception. Measurement never gates: `zones check --store mz`, `train
score`, `zones diff`, `zones paragraphs`, everything under `find`, and every
`lexicon` action that only reports always exit 0.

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
closed. It appears in `zones` (default `gt`: the checks gate on ground truth) and
in `ocr` (default `mz`: every verb there is used while the page has only a
machine reading, and `restore` needs `mz/ocr/` as its skeleton). There used to be
a third value the flag could not spell — omitted, an `ocr` verb read the `ocr/`
view, gt-where-present-else-mz — and it is gone with the view: a blend of ranks
was the default in front of the one layer whose subject is rank. `--force`
overwrites existing output. `--out` redirects a
write. `--commit` writes. An action name reused across groups means the same
kind of act: `ocr blot` and `zones blot` both paint a page's raster, and the
group carries which recipe.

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
green and red, numbers are cyan, headers bold. The renderer knows a cell's type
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
found. `verbs` and `agents` read the repo and need no text.

**Long sweeps draw a progress bar on stderr, and `--all` is the rule.** Every
action that takes `--all` reports the item it is on, how many are done and how
long it has taken — that flag being exactly the statement that the work-list is
however big the store is, which is the only durable criterion here. How long a
verb takes is a fact about a machine: the corpus is read on more than one, and a
sweep that is a second on a workstation is not a second on a laptop. So the
question the rule asks is not "is this slow" but "does the corpus decide the
size", and `test_cli_surface.test_every_corpus_wide_action_reports_progress`
holds it against the parser, so a new `--all` action cannot arrive silent.
Several verbs without `--all` report too — `ocr crops`, `ocr sheets`, `ocr zoom`,
`ocr numbered`, `train score zones`, `train install zones` — which is never a defect; the
rule is a floor. The exceptions are `agents usage` and `agents transcript`, whose
`--all` enumerates this project's sessions in `/tmp`, reaped between runs: a bar
whose appearance depends on when the machine last cleared its temp directory is
not a property of the verb.

**Where `--jobs` appears the sweep is pooled, and it means two different things.**
Threads on the raster sweeps — `zones check`, `zones paragraphs`, `zones opens`, `zones blot`,
`ocr gaps`, `ocr blot`, `fig crops`, `views build`, `scans info`, `scans census`,
`scans audit`, `scans space` — where the per-page cost is a PNG decode and the
inflate releases the GIL. **Processes** on the model sweeps — `ocr predict`,
`train score`, `train install` — and on `scans extract`, `edition build` and
`site build`, where the work is single-core CPU-bound inside scipy, shapely, mupdf
or the renderer's own Python; the model sweeps cap on free VRAM as well as cores,
`scans extract`, `edition build` and `site build` on cores alone.
On the two `train` actions the flag is **zones only**, since only that track
segments a checkpoint in memory; naming it on another track exits 2.
`ocr edit` takes it for the measuring pass `--unsettled` runs before it binds.
`--jobs 1` is the control arm everywhere and builds no pool at all.
`test_the_progress_paragraph_names_every_pooled_action` holds that list against
the parser, since which kind of worker a flag spawns is the one thing about a
pooled sweep the parser cannot say.

**The four `scans` read sweeps are threaded for a machine this is not.** Locally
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
`--json` with `--toon`, `tei seam --continues` with `--fresh` — because
precedence standing in for rejection is what the one-tier CLI was retired for.
A flag whose scope is narrower than its action says so in its entry here:
`zones check --ink` is a sweep flag, `--lines` a single-page one.

**The four browser tools share one server.** `ocr review`, `zones edit`, `ocr
edit` and `edition serve` are one process on four ports, 8731–8734, so `--port`
names an editor's door onto it. A second invocation for the same text joins the
running server, prints `(joined the running server)` and opens a tab; for another
text it exits 2 naming both roots. **A leftover process holds every port, not just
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

---

## tei

The edition's TEI, the rulings the generator joins into it, its structural ids,
and the seam state.

**One store, and nobody edits it.** `tei/` is what `tei generate` builds from
`gt/zones/`, `gt/ocr/` and every ruling store, rebuilt on every run and ignored by
git (`docs/decisions.md`, "The TEI is a join, and collation is not a pass"). A
judgement a page needs lives once, in a store keyed by what it judges; `tei
blocks` and `tei rulings` are the worklist and the check over those stores.
Structure no kind name carries — a table, verse — is a patch in `tei/patches/`
(`tei patch`).

### tei generate [REF ...]
**Does** builds the edition's TEI page into `tei/`, by rule — the join of the stores, which no one edits afterwards (`docs/decisions.md`, "The TEI is a join, and collation is not a pass"). Paragraph boundaries from the keyed `MainZone-P`/`MainZone-Continued` labels and from nothing else; `<pb n>` from the running title's folio; each ToC heading the printed folio opens here, and whose title a block prints at its front, marked `<milestone unit n resp="#mz">`; apparatus zones and caption lines dropped; a `DiscardZone` (printed, not transcribed) as `<gap reason="not transcribed" unit="line" quantity="N"/>`, closing the paragraph; `MarginTextZone-Notes` split at its printed markers, each note emitted at the foot with its `@n` and each printed marker in the prose wrapped in `<ref type="note" n resp="#mz">`; figures emitted as `<figure n><figDesc>` where their boxes sit; `MainZone-Quote` → `<quote>`; every ratified `tier1_terms` hit wrapped in place — where `rulings/language`, `rulings/language_here` or an alias rules its language, as `<foreign xml:lang resp><seg resp="#gt">…</seg></foreign>`, the language at its ruling's rank and the adjudicated glyphs at `#gt`, which `validate` re-derives from `gt/ocr/`; where nothing rules it, as `<foreign index="N">…</foreign>`, the language absent; every printed cross-reference marked as `<ref type n cRef resp="#mz">` over the numeral alone.
**Reads** `gt/ocr/` (its lines in the order they are read), `gt/zones/`, `gt/lines/`, `gt/fig/` (geometry and captions both) — or `llm/`'s copy of the text, zones or figures where the text's manifest publishes them unreviewed — `edition/toc.json`, `edition/authorities.json`, `rulings/figure_number`, `data/opens.json` (the measured opening), the editor's rulings in `rulings/hyphen`, `rulings/note_runover`, `rulings/band`, `rulings/page_join`, `rulings/misprint`, `rulings/line_swap` and `rulings/entity_link` (`harness/rulings.py`), `tei/patches/`, the keying rules, the entity and lexicon stores and the languages (`rulings/language`, `rulings/language_here`, `rulings/compound`), how the book prints a reference (`rulings/reference_pattern`) — none of them derived, and no raster.
**Writes** `tei/chukchi-PP-NNN.xml` — derived, gitignored — wherever the page built differs from the file on disk; `written: false, why: unchanged` where it does not.
**Exit** 1 when any page could not be built, reported `written: false` with the verb that fixes it, the rest still built; 0 otherwise. `--all` is every page with text, so one whose zones are missing is refused by name; zones with no text yet are not asked for.
**Note** **a full build ends with the rulings it never reached**, under `dead` and `moved` as `tei rulings` lists them: every page was just built, so it adds about a second. They leave the exit code alone, which is the build's; `tei rulings` is the gate. Not listed for named pages, nor where a page could not be built, since what only that page reaches would read as dead.
**Note** **no `--commit`.** The conventions reserve it for the authored stores, and this writes a derived one: same inputs, same bytes. Nothing guards a page against regeneration, since nothing in it is anybody's work but the stores'.
**Note** **a sweep reads the stores that are the same on every page once, not once a page.** `generate.Stores` carries them, and `build` constructs its own only when given none, so a single-page call is unchanged. Read per page, `entities.load` alone was 68% of a full sweep. `tei validate` does the same for `lookup.index` and the entity store: the loop hoisting its own invariant, never a cache.
**Note** **it authors nothing the stores already hold, and guesses nothing they do not.** Every judgement it cannot make leaves a comment naming itself — `unresolved zone (MainZone-Other)` for the catch-all that holds headings, tables, verse and captions alike; a note whose marker reads nowhere in the prose or reads in two places. A comment is answered by a row in the store that judges it, never by editing the page.
**Note** **a heading is linked by joining the ToC to the folio the page prints, and the folio only chooses which title to look for.** `edition/toc.json` prints which folio opens each heading, the running title prints which folio this is, and where a block then begins with that heading's own title — word-sequence equality, anchored at the front of the block, set off by the compositor's own mark (`TITLE. — `, or the line end) — three printed witnesses agree and the milestone is a rule's. 126 of the 128 headings the ToC opens on a generated page link this way, with **no ambiguous case at all**: scoping to the folio is what removes the three titles the book prints twice (`Names`, `Anui Fair`, `Taboos`), which matching against the whole ToC has nothing mechanical to choose between. Not the ToC window's `starts_here`, which is keyed to a *predicted* folio; this is the printed one, and even so the heading on the page is the whole of the evidence a heading is there. A page whose folio zones hold text and no arabic folio says `ToC join did not run`, which is a finding about this page's inputs and not about the book. A page with no folio zone at all prints none (`1-359`, the map's Explanatory Note). It gets a bare `<pb/>`, opens no heading and asks nothing: the zones and lines are human-checked, so the absence is their record.
**Note** **a head may run into the next one on a bare period, and only then.** `2-129` prints `CEREMONIALS OF ASIATIC ESKIMO. Ceremonial of Kaˊcak. — Among`, a section head and its first subsection's in one breath. A period ends every sentence in the book, so it sets a head off only where another ToC entry for that folio follows at once, and the chain must close on a real mark (`state._next_head`); `Wars. They were frequent.` stays a sentence.
**Note** **a block that is nothing but a heading stops being a reader's question.** `MainZone-Other`'s `rank: null` says the store cannot tell a heading from a table from verse from a caption, so the generator normally declines too — but where the join consumes the *whole* block, that question has a printed answer and the comment and the block both go. 14 blocks over the corpus. The printed text is not carried across beside the milestone: a page file is div-less, so `<milestone>` is TEI's heading here and it holds an id, not words — `edition/toc.json` holds the title and the reading view resolves it, which is why `stores.render`'s cache names the ToC among its inputs. The words are still in `gt/ocr/`, where the page's own words live.
**Note** **a band the ToC leaves unresolved can be answered in `rulings/band`**, keyed by its first and last line `@ID` (`tei blocks` lists them). `quote` writes `<quote resp><p>…</p></quote>`, the shape `MainZone-Quote` writes; `paraphrase` the same with `type="indirect"`, for another author's matter in Bogoras's words, cited by a note; `attribution` writes `<p rend="attribution" resp>`, which the reading view leaves where the print sets it; `title` writes `<p><label type="title" resp>`, the work's own title where its text begins; `p` writes `<p resp>`; `heading` writes `<p><label type="heading" resp>`, the commentary heading's shape, since a div-less page has no mid-body `<head>`. In a translated text a ruled heading or title is still a translation unit: the band keeps the digest it had as a paragraph, and the reading view sets its English with the print behind the toggle. `@resp` is the ruling's rank: `#llm` proposed, `#gt` ratified, which `tei validate` re-derives from the store. A table, a gloss list and verse have no kind: their rows, entries and lines are a reading of the scan, and a structure patch's (`tei patch`).
**Note** **a head the printer ran into its paragraph is marked `<label>` where it stands, and carries no `@rend`.** The book sets its two deeper levels run-in (`SEAL-HUNTING. — The Maritime Chukchee …`), so those words *are* on the page and the milestone beside them renders as a bare anchor rather than setting the heading twice. The label says which words are the head — the boundary the join already found — and nothing about how they look: this reads no raster, so naming small caps or italics would be asserting the print off the ToC's level. How each of the four levels sets is `edition.css`'s, keyed on the milestone's `@unit`, and which of the two shapes arrived is in the markup rather than in the level, so a chapter head the compositor happened to run in still comes out right.
**Note** **an expected heading that is not printed is a named question, and it names its cause.** `expected milestone for chVIII (Food) not found on this page` says the ToC opens it at the folio this page prints and no block begins with its title. Where the head *is* in `gt/ocr/` on a line no band covers, the comment says that instead and sends the reader to `harness zones edit` — 2 of the corpus's 2 refusals are that, and both are findings about `gt/zones/` rather than about the page.
**Note** **a `Continued` band joins the paragraph above it.** Both labels used to map to `p` with a block per band, so a paragraph running across a band boundary came out broken mid-sentence — 15 of them over the 274 generated pages. The other 213 `Continued` bands are page-initial and still open a `<p>`, there being nothing above them on their own page to join. A figure whose box falls inside a paragraph is emitted *after* it for the same reason the merge exists.
**Note** **the seam is written by rule, on both pages.** `generate.seam_verdict` judges each gap: the first line's measured indent (`data/opens.json`) and the zone label, where they agree; the label alone where it says `fresh`; `rulings/page_join` where they do not settle it. A `continued` gap sets `@part` — `F` on this page's first flow element, `I` on the previous text page's last, `M` where one element does both — stepping over a footnote or figure at the foot and over a leaf ruled not a text page between the two. A gap nothing settles writes nothing and is on `tei gaps`.
**Note** **the footnote rules are the printer's marks, so the generator applies them.** A note begins where its superscript is set and anchors where the same character stands in the body: character identity, not inference. `@n` is the digit (`¹` → `n="1"`), the glyph and any thin space before it are consumed since the element stands in for the marker, and 241 of the corpus's 250 notes place this way. The 9 that do not are the refusals — a marker that reads nowhere, or in more than one place — and each says which.

**Note** **a note begins at its marker, and a line head is not the only place the printer sets one.** Where two notes are short the compositor runs them onto one line, and cutting at line heads only lost three of them — `2-018`, `2-038`, `2-056`. Nothing said so, which is what made it worth fixing over the other note faults: the second note's words stayed inside the first's element, the body's `²` was left plain because no note existed for it, and `validate` compared marks against notes with both sides missing the same note. A page that had lost a footnote read exactly like a page that never printed one. An interior marker carries a second witness the head cut does not need — whitespace on both sides *and* a digit exactly one more than the note currently open — because a mid-line superscript can be a figure's locant. It cuts on 3 pages and nowhere else.

**Note** **a chapter cross-reference is marked too**, `type="chapter"` over the roman, on the permissive scan the plate uses: `Chapter` is furniture and `Compare Bogdanovitch, Chapter V.` is refused by the same authority guard. 19 printed, 1 another author's, and all 18 of the rest name a roman `edition/toc.json` holds. A chapter named by its title (`See chapter on shamanism.`) is deliberately not matched — `docs/edition.md` has why.
**Note** **the 1900 *Materials*' references to its own texts are marked too**: `type="text"` over the numeral of `№ 57` (and each of `№№ 2, 3, 18—20`), and `type="commentary"` over the `12` of `№ 4, прим. 12`, scoped `cRef="№ 4"` as a plate scopes a figure, since every text numbers its notes from 1. A `№` after a volume (`т. X, № 3`, `Tome III, №10`) is a journal issue and is not marked, nor a number past three digits (`№8712`, a document's); neither is the `стр.` after a text, a line in Section I and a folio in II–III. Both resolve through `/text/{n}` (`docs/edition.md`).
**Note** **a figure is placed by its box, and the placement stands.** The box puts the figure on the right part of the right page; where the prose says "(Fig. 87, a)" is a `<ref type="figure">` the generator marks and the reading view resolves, so the two facts are recorded apart.
**Note** **a cited name is linked to the work, on the printed citation form.** `Nelson` is a man and a book and the entity store says so, which is why `auto_forms` withholds a link to either. A page locator attached to a name is what a citation is, so `Nelson, pp. 27, 28` resolves to `source:nelson-1899`, and `Nelson. Fig. 22, b, shows a sled` links to `disambig:nelson` — the card listing both, which a form several entries claim gets on the first occurrence of each spelling on a page (`docs/edition.md`, "A contested form links to its disambiguation"). A cited occurrence does not spend that link. Two human-keyed tables must agree — `Authorities Quoted`'s printed sigla, and the `authority:` on a `source:` entry — and the work has to be an entity that already claims the form, so the rule chooses among the store's claims and never adds one. 123 citations resolve, 181 mentions stay prose, 5 refuse because the page prints a discriminator the store does not match. `harness/citations.py`, re-derived by `validate`.
**Note** **the compositor's hyphen is closed where the corpus itself accounts for it**, and `hyphens_closed`/`hyphens_open` are the count. The text settles each word cut by a line end by how the book sets it elsewhere, then by a dictionary; what neither settles is asked about, and `rulings/hyphen` answers it (`text hyphens` lists them). A form in native notation is never closed by rule. `docs/text.md` has the steps, `docs/decisions.md` the measurement.
**Note** **a name the compositor broke across a line is linked like any other.** A hyphen the store lacks sitting *mid-line* is still a candidate, and its comment names the two things it can be. `docs/edition.md` has the reasoning.
**Note** **a cross-reference is marked here rather than found at serve time**, and it is the same act as an entity link: a rule reads printed text, applies a store a human keyed, and stamps `#mz` on what it wrote, which `validate` re-derives on every run. Scanned out of the served HTML, nothing would check it — and the failure it can produce is a *working* link to the wrong picture, the book restarting its figure numbering at 1 on every plate. What the mark holds is the scan (`@type`, `@n`, and the scoping `@cRef`) and never the resolution: which picture a number names is a join over `gt/fig/`, which moves. Another author's plate is not marked at all, on `edition/authorities.json`'s own names — `Sauer, Plate XIV` collides with this book's Plate XIV outright.

**Note** **a page cross-reference is scanned on the deictic, not on the locator**, and it is the one kind that has to prove itself before the guard rather than after. 268 page locators are printed across the generated corpus and only about a quarter are this book's — the rest close a citation, and `p. 24` carries nothing for the authority guard to read: scanned permissively, 155 of the 268 survived it, and every survivor would have opened a real leaf of this book under prose that reads correctly there. So the *construction* is matched — a cue (`See`, `Compare`, `cf.`) opening its own clause and reaching the locator with nothing between — and anything richer prints plain, including page references that are this book's (`See Fig. 110, p. 190`, `Compare the Oˊnmɪlɪn Group, p. 26`). 71 marked, `type="page"` and no `@cRef`, resolving through `apparatus.folio_index` at serve time as every other folio link does. The cue is the book's own, the `page` rows of `rulings/reference_pattern`; `docs/edition.md` has the measurement and the two near-misses that shaped it.
**Note** **the `opens:` witness is transcribed, never derived from the label.** `zones opens --commit` measures the first prose line's indent off the raster into `data/opens.json` with the `gt/zones` digest it measured against, and this writes it after `<pb>` as `<!-- opens: VALUE (measured off the raster: data/opens.json) -->`. Deriving it from the zone label would leave `tei seam` comparing a value with itself; the label goes in as `<!-- zone-opens: … -->`, the *other* witness. A page never measured, or re-keyed since, gets no `opens:` and a comment saying so, and `validate` refuses it — a stale measurement would stand beside the label as a second opinion it no longer is.
**Note** **a lang-less `<foreign>` is deliberate and is a `validate` error.** `tier1_terms` is a floor over inventory marks with no language awareness — it fires on a German surname carrying a combining diaeresis exactly as on a Chukchee form — so naming a language would be inferring one from the shape of a word. The wrap says only "a ratified token sits here", and the gate turns each into a question with two answers: rule the form's language (`ruling add`) and the generator writes the adjudicated glyphs at `#gt`, or rule it `none` because it was never a foreign form.
**Note** **the page is a pure function of the tracked stores, and reads no raster.** `zones.paragraph_starts` reads first-line indents off the scan and used to split a keyed band it read as holding two paragraphs — a measurement adding structure on top of a human's assertion, in a file that recorded no difference between them; on `1-160` a speck of dirt in the gutter took the page's margin, every line then measured as indented, and 20 paragraphs appeared the keying never had. Reporting them as comments instead of cutting failed the same test one level up: every finding that check makes is answered by editing `gt/zones/`, so a ruling had nowhere to live and returned on every run, and the generated page depended on a derived, untracked tree — a fresh clone built *different TEI* from identical stores. The check is `zones paragraphs` now. What is left here depends on the tracked stores **Reads** lists and nothing else, so the same inputs give the same bytes.
```
--all     every page with text, one whose zones are missing refused by name
--root --json --toon --pager
```

### tei blocks [REF ...]
**Does** lists the `MainZone-Other` bands no ruling answers: per band its `ref`, the `first` and `last` line `@ID`, the `seen` hash, how many lines it sets, whether a ToC milestone stands at its front, and its text with ` / ` at each line end. These are what a `band` row is written against (`ruling add`).
**Reads** every store `tei generate` reads.
**Writes** —
**Exit** always 0.
**Note** **the generator's own list.** Each page is built in memory and every band left unresolved is recorded at the point the `unresolved zone` comment would be written, through the same `generate.block_anchor` the ruling is looked up by. A second derivation could disagree about which lines a band sets. A band the ToC resolved, or a ruling answers, is not here.
**Note** **the anchor is the band's two end lines**, which `gt/ocr/` never renumbers: re-cut the band in `zones edit` and the ruling applies to nothing, and the band is back on this list. `seen` hashes the band's line `@ID`s and their own text, before the hyphen join, which reads other pages. It is a juncture and not an anchor: a ruling whose band's `seen` has moved still applies, and `tei rulings` lists it under `moved`.
```
--all     every page holding both gt/ocr/ and gt/zones/
--root --json --toon --pager
```

### tei compounds [REF ...]
**Does** lists the first pass over compounds the print sets half in English (`keˊlᴇ-husband`, `Dog-kavraˊlɪt`): every hyphenated Tier-1 form with a part the English lexicon holds, which `rulings/compound` does not rule yet, with how often it stands, the English-looking part and the pages. A row there names the non-native part, a hyphen-joined prefix or suffix, and `tier1_terms` cuts the handle to the rest, so the page, the language rulings and the lexicon all see the native form. A row whose non-native part is `none` records a compound read as wholly native.
**Reads** `gt/ocr/`, `rulings/compound`, the English lexicon.
**Writes** —
**Exit** always 0.
**Note** **a flag, not a verdict.** Chukchi has `ran` ("house"), `not` ("land"), `Ot`, `kama`: of the first 39 flagged, 12 were half English. Which part is English is a reading of the sentence, and the row is the reading's record.
```
--all     every generated page
--root --json --toon --pager
```

### tei patch [REF ...]
**Does** lists every `MainZone-Other` band a structure patch could set — each one no block ruling answers — with its anchor (`ref`, `first`, `last`, `seen`), its patch in `tei/patches/` if any and what the generator did with it (`state`: `spliced`, `refused: …`, `none`), and its draft in `review/PP-NNN/patches/` if any, checked as the store would check it (`check`: `ok`, `malformed: …`, `refused: …`, `stale: …` where the band has moved under the draft since it was written). `--by` writes a skeleton draft for each band holding neither a spliced patch nor a draft: the band's anchor at the rank `--by` implies, and its text as the generator builds it in one `<p>` — which the store refuses, so a skeleton nobody edited cannot be installed; for a refused patch, a copy of its file to revise. `--commit` installs each draft whose check is `ok` and removes it from `review/`.
**Reads** `tei/patches/`, `review/PP-NNN/patches/`, and every store `tei generate` reads.
**Writes** drafts in `review/PP-NNN/patches/` (ignored), with `--by` — a bare skeleton the band has moved under is drafted again, an edited draft is left and reported `stale`; `tei/patches/<first>.xml`, with `--commit`.
**Exit** 1 when a draft's check fails, or a patch in `tei/patches/` does not load; 0 otherwise.
**Note** **a patch says where the band's text breaks, never what it says.** `patch.splice` lays the generator's own marked-up text — Tier-1 forms, entity links, figure references, a run-in head — into the patch's elements and keeps none of the patch's characters. It refuses where the patch's text, whitespace aside, is not the band's in order (a word is `gt/ocr/`'s to correct, and so is an order: `ocr move`), and where something the generator marked would be cut in two by a cell. Note markers are wrapped afterwards, in whatever cell they fall.
**Note** **what a patch may hold**: at its top `table`, `list`, `lg`, `sp` or `closer`, with `p` or `quote` beside them and at least one of the five, since a band that is only paragraphs is a `rulings/band` row; inside, `row cell head item label l speaker trailer signed dateline p quote seg`, with only `@n @type @rend @role @rows @cols`, and `@xml:id @corresp` on a `seg` alone. Those two are an interlinear text's alignment (`<lg type="interlinear">`, `3-135`): a gloss `<seg corresp="#w4">` points at the source word `<seg xml:id="w4">` it is printed under. The ids are the patch's own, plain names each used once and each pointed at. The splice prefixes them with the patch's file, and the generator mints the page's positional `seg-PP-NNN-k` on the finished page (`ids`), pointers with them. The text stays in printed order. No `@resp` or `@source`: the generator writes each top-level element at the patch's rank (`#llm` proposed, `#gt` ratified) naming its file, and `tei validate` re-derives both. A model's draft enters at `proposed`; a human ratifies by changing the word in the file.
```
--by WHO  write a skeleton draft for each band holding neither a spliced patch nor a draft, as `ed` or `model:NAME` — a refused patch's file is copied for revision [none]
--commit  install each draft that passes into tei/patches/ and remove it from review/; a model's at proposed only
--all     every page holding both gt/ocr/ and gt/zones/
--root --json --toon --pager
```

### tei erratum REF
**Does** corrects one of the source's own misprints, as the editor: a row in `rulings/misprint` keyed by the page, the line's ALTO `@ID` (`--line`) and the printed string (`--printed`), at `ratified`. The generator keeps the print in `<sic>`, with every span the rule set inside it, refuses a row touching a Tier-1 form unless it is the editor’s and corrects that one word whole, and sets the correction beside it in `<corr resp>` at the row's rank; the reading view shows the correction with a lettered note at the foot giving the print. Without `--line`, lists the page's lines that print the string, with their `@ID`, index, how many times each prints it and its text — the row's anchor, found. **A line is read as the edition sets it**, the text the generator matches the row against: a word broken across a line end is whole on the line it starts on, so `1-031`'s «спу-» / «скающемся» is ruled on the first line as «спускающемся».
**Reads** `gt/ocr/`, the rulings database, and every store `tei generate` reads to set a page's lines.
**Writes** the rulings database, table `misprint`, under `--commit`.
**Exit** 0; 2 where the line does not print the string exactly once, or the row is malformed.
**Note** **a misprint is not a misread, and not a damaged sort either.** What the recognizer got wrong is a `gt/ocr/` correction, and so is a letter the type wore down: `1-046`'s "reguiarly" was an abraded l whose damage reads as a dot, and `gt/` keys the letter the sort is. `gt/` keeps what the page prints; this corrects what Bogoras's compositor got wrong, and never deletes it. A row whose line no longer prints its string reaches nothing, and `tei rulings` reports it as an error, for the override's reason: the misprint would read as printed and nothing would ask about it again. A model's correction is a row at `proposed`, written into the table; this verb writes the editor's.
```
--printed TEXT    the string as the page prints it; it must stand once on the line
--line ID         the line's ALTO @ID; omitted, the lines printing the string are listed [none]
--corrected TEXT  what it should read; required with --line
--note TEXT       why, for the editor; the reader sees the print, not this [none]
--commit          write rulings/misprint; without it, report what would change
--root --json --toon --pager
```

### tei transpose REF
**Does** rules, as the editor, that the print sets two consecutive lines the wrong way round: a row in `rulings/line_swap` keyed by the page and the two lines' ALTO `@ID`s, `--first` the line the print sets above and `--second` the one below, which the text reads first, at `ratified`. The page keeps the print's order, each line in a `<seg type="transposed">`, and a `<listTranspose>` gives the reading order at the row's rank (TEI's `<transpose>`, an ordered list of pointers); the reading view sets the two in that order, with a lettered note in the errata's sequence giving the print's.
**Reads** `gt/ocr/`, the rulings database.
**Writes** the rulings database, table `line_swap`, under `--commit`.
**Exit** 0; 2 where the page has no such line, the second is not the line after the first, or the row is malformed.
**Note** **the print's order is kept, and is not an erratum.** `gt/ocr/` keys the page as the compositor set it, and the page does too; what the edition adds is a statement of the order the sense needs, which a reader can check against the scan. An erratum corrects a string on one line and cannot say this: `1-349`'s two lines, «двойную кукашку…» set above «вышла. Самый сильный…», read only the other way round, where all three seams close (`замужъ / вышла`, `носитъ / двойную кукашку`, `онъ / пришелъ`).
**Note** **two consecutive lines of one block, and no markup across either edge**: a swap of anything else is not a transposition of two lines, and a segment would cut a span that crosses its edge. The generator refuses either, and the row is dead, an error for an erratum's reason: the lines read as printed and nothing on the page asks again.
```
--first ID    the ALTO @ID of the line the print sets above
--second ID   the ALTO @ID of the line the print sets below it, which the text reads first
--note TEXT   why, for the editor [none]
--commit      write rulings/line_swap; without it, report what would change
--root --json --toon --pager
```

### tei rulings
**Does** lists every ruling `tei generate` joins whose anchor no longer resolves, with a count of the live rows out of all per kind (`95/95 live`): a hyphen ruling no line-end break folds to, a note ruling whose line heads no markerless note, a language form no Tier-1 handle is, an override whose line no longer carries its form, a block ruling whose two end lines no unresolved band runs between, a seam ruling with no text page before its page to join, a patch whose band no unresolved band is or whose splice the generator refused, an erratum whose line does not print its string once, a spelling ruled as printed its line no longer prints, a figure number whose box is gone, an occurrence ruling no unlinked hit of its form starts on its line, or one naming an entry for a form inside a longer native name. Under `moved`, the block rulings and patches that still apply but whose band's `seen` is no longer the one they were ruled on.
**Reads** `rulings/hyphen`, `rulings/note_runover`, `rulings/band`, `rulings/page_join`, `rulings/misprint`, `rulings/line_swap`, `rulings/entity_link`, `rulings/language`, `rulings/language_here`, `rulings/reference_pattern`, `rulings/as_printed`, `rulings/figure_number`, `tei/patches/`, and every store `tei generate` reads.
**Writes** —
**Exit** 1 on a dead override, erratum, transposition or figure number, or on a ruling table that does not parse; 0 otherwise, dead report-only rows included.
**Note** **the generator is the witness of "applies".** Every generatable page is built in memory with a collector, and a ruling is live where the rule that reads it reached it. A second derivation of the same question here could agree with itself and not with the page. That is also why it takes no refs: a ruling is consulted on whichever page reaches it, and a narrower scope would read live rows as dead.
**Note** **what a dead row costs decides whether it gates.** A dead hyphen, note or form row applies to nothing, and its question comes back on its own: `lexicon pending` lists the form again, the note comment returns. **A dead override does not ask again — it answers differently**, because lookup falls through to the form table, which is the answer the override was written to correct. That exits 1.
```
--root --json --toon --pager
```

### tei context REF
**Does** the whole per-page contract — everything about the page that is *not* in the page itself, which is `tei/` — and what `tei validate` checks the page against.
**Reads** `tei/`, `gt/ocr/`, `gt/zones/`, `gt/fig/`, `data/*.json`. **`gt/ocr/`**, or `llm/ocr/` where the text publishes its unreviewed reading, and never `mz/ocr/`: a machine reading would arrive with nothing in the payload saying so.
**Writes** —
**Exit** always 0.
**Note** **`generated` is the page's path in `tei/`, and no copy of its text rides beside it**: a second copy of the text beside the file built from it is the two-witnesses-that-are-one hazard (`docs/decisions.md`, "Collation moved behind ground truth").
**Note** **`tier1_terms` rows carry a `key` as well as an `index`, and they address different things.** The `index` names a token on *this* page; the `key` names the form anywhere, and `{key}` is what a ruling, a note or an alias takes for it (`harness/names.py`). A word the book spells two ways has a key for each spelling. An empty cell means the form has no key, and is typed exactly as printed.
**Note** **`page_ref` and `root` are the validator's.** `validate` builds its own context and reads exactly these two back: `root` for the full ToC id set (300-odd ids nobody would put in a prompt), and `page_ref` to re-read `tier1_terms` **from the store** rather than from this dict — which is what keeps the `#gt` provenance check a second witness instead of the same one twice.
**Note** `running_title` is the page's own statement of what page it is — `{text, folio, folio_from, bracketed, lines}` — and it is the **second witness** to `expected_folio`, which is a prediction from the preceding transcribed page and knows nothing about this one. The two disagreeing is the signal. The folio is looked for in the head line, then in a bracketed number at the foot of a chapter opening (`QuireMarksZone`), then in the old vocabulary's `NumberingZone`; `folio_from` says which answered. Nothing is repaired: a number that does not parse cleanly leaves `folio` null and stays in `text`, on the same "null means go and look" contract `expected_folio` keeps.
**Note** **`toc_window_folio` names which witness centred the window**, `{folio, witness}` over `expected_folio` / `running_title` / `none`. `toc_window` filters ToC entries by distance from the folio. `expected_folio` centres it, a prediction from the preceding page in `tei/`; where that is null, as it is wherever the chain breaks, the page's own running title does — the page saying what page it is. **`expected_folio` is deliberately not filled from it**: that is the prediction, and writing this page's folio into it would manufacture the second witness and leave `<pb>` checked against itself. `witness` is what separates an empty window meaning "nothing near this folio" from one meaning "no folio to be near".
**Note** `figures_on_page` is `{n, caption}` — one record per **printed figure**, `n` being the number the caption itself prints, which `validate` holds a page's `<figure n>` against. One per figure and not per box, because **the zone count is not the figure count in either direction** — `1-207` sets fig. 87 *a, b, c* in two boxes with `a` and `b` sharing one, and several boxes routinely tile one irregularly-shaped figure. `n` is null where the caption prints no number and where a figure has no caption at all (`3-006`, `3-007`); neither is an error and neither is referenced from the text.
**Note** `tier1_terms` is `{index, line, text}` — the Tier-1 tokens on this page a human has already keyed, from `gt/ocr/` and never from `mz/`, each wrapped in place by `tei generate`. What counts as Tier-1 here is `detectors.NON_ENGLISH_HITS` (an inventory glyph or a straight apostrophe), not the inventory alone, which omits U+0027 — the spirant and pause mark, one keystroke from the U+2019 in `lookalikes`. The list is a **floor**: an unmarked ASCII inventory member (`c`, `s`, `j`, `x`) is undetectable and gets no handle, which costs little for a structural reason — what makes a token undetectable is having no marks, and what makes it dangerous to retype is having marks. One token per handle.
**Note** `ocr_lines` is `{index, text}`, and **`index` is what `@facs` cites**. It carried the ALTO `@ID` as `line_id`, a currency no harness verb accepts: `ocr zoom` has always taken the index, so acting on a citation meant translating it by hand first. Neither form resolves as a TEI URI today — there is no `<facsimile>` in the corpus — so nothing conformant was given up.
**Note** the three zones that can carry a folio (`context.APPARATUS_ZONES`) leave `ocr_lines`, and `tei generate` drops them from the body — they arrive as `running_title` and as `<pb n>` instead, so the information is restructured rather than discarded. Out of `ocr_lines` for a sharper reason than the body's: that list is the set of `@facs` pointer targets, and a running head, a folio or a signature line is never in the TEI body, so citing one would be a mistake by construction. A **caption** line leaves the body only, since it stays citable. The same filter still scopes `detector_flags`, which is what keeps a hit on a running head out of a payload whose body will never contain one.
**Note** **singular.** The payload is one page's whole contract, and every reader of it reads one page.
```
--root --json --toon --pager
```

### tei validate [REF ...]
**Does** the gate on a page's TEI — output contract, `@facs` resolution, a
`@resp` rank on every Tier-1 span.
**Reads** `tei/`, plus everything `context` reads.
**Writes** —
**Exit** 1 on FAIL — the worst across refs, so one failing page fails the batch.
**Note** a Tier-1 span that is **neither glossed nor identified** is a warning, plus the metric `tier1_unglossed`. Glossed means a `<gloss target>` points at its `xml:id`, and nothing else — a span with no id is unglossed exactly, since the id scheme's own rule is that an id exists iff something points at it, so there is no containment fallback to write. Identified means a `<name>` with a declared `@type`, or an entity `@ref` on the span or its wrapper; a bare `<name>` does not clear it, deliberately and unlike `names_untyped`, because "a name of some kind" places a native word nowhere. A form the same page glosses elsewhere does not warn again. A **warning** and not an error: the book leaves forms bare, and no model may write a gloss the page does not carry.
**Note** **every `#mz` claim is re-derived here, and there are two kinds of them.** An entity link is re-derived from `edition/entities/` — the entry still exists, is still ratified, the alias is still uncontested, the text still matches; or, where the form is contested and the page *cites* it, that the locator is still printed after the name, the sigla still resolve it to one work, and that work's entry is still this one. A `<ref>` cross-reference is re-derived from the page's own text: block by block, the same scan the generator ran, with the same `Authorities Quoted` guard. Both directions are checked and the asymmetry is deliberate — a mark the text no longer supports is an **error**, since it is a working link the page does not make, and a printed reference carrying no mark is a **worklist** line. The block cut matters: an anchored `<note>` is scanned as its own block and puts its printed marker back where the element stands, or `illustrated by Nelson.¹ Fig. 22` reads as `Nelson.` in front of this book's own figure and the guard refuses a mark the rule correctly wrote. Metrics `figrefs` and `figrefs_unmarked`.
**Note** `--json` swaps the rendered report for `{ok, errors, warnings, worklist, metrics}`.
**Note** **the one action that does not pool.** Its payload is a rendered report and prose does not tabulate, so several refs print several reports under `# REF` lines. One ref prints exactly what it always did, with no header.
**Note** **every page carries one `<!-- opens: … -->`**, immediately after `<pb>` and ahead of any other comment, from the closed set `indented` / `flush to the measure` / `no witness`. It is the seam's third witness — the first line's indent — and the only one that does not survive into the TEI on its own: the previous page's tail is in its own file and this page's opening text is in this one, while the indent is on the raster. `zones opens` measures it and `tei generate` transcribes it; a value may carry a parenthetical saying where it came from, and the value before it is what is checked. **Witness, not verdict**: `@part` is the verdict, written where the witnesses agree or `rulings/page_join` rules, so the two are not one fact stated twice. Checked as the first *comment after* `<pb>` rather than the first node — a comment is not an element, so the "pb is first" rule steps over one placed before it, and starting the walk at `<pb>` is what keeps a fixed form from quietly becoming two. `no witness` is in the set because a heading or a plate has no measure to judge against, and left to the comment's absence that answer is indistinguishable from a page nobody measured.
**Note** `--schema` adds the **conformance** check — is this actually TEI — against the committed `data/tei_all.rng` (P5 4.12.0). It catches what no project rule can: an invented attribute, a value of the wrong datatype. The two are complementary and neither subsumes the other — every project rule is expressible in conformant TEI, so the schema is silent on all of them, and a file can satisfy all of them while using an attribute TEI never defined. **On by default** here, off in the library function `validate()`, which the test suite calls hundreds of times. A page is checked against the grammar cut to the elements it holds, milliseconds, and only one that fails is put to the whole of `tei_all`, which costs ~12 s to compile, once per process. `tei_all` and not `tei_lite`: the smaller customizations are strict subsets, so one would reject markup this project legitimately writes, and a gate that fails correct input teaches a reader to ignore it. An unruled form's `index=` is not a TEI attribute, so a page carrying one fails here too, as it fails the project rules.
```
--all        every page in tei/
--ratified   expect '#ed' instead of '#llm'; a remaining '#llm' becomes a worklist line [off]
--schema     also check the file is conformant TEI, against data/tei_all.rng [on]
--no-schema  skip conformance — a page that fails it costs ~12 s, the whole grammar's compile
--root --json --toon --pager
```

### tei state REF [REF ...]
**Does** one page's seam record — predicted folio, what it rests on, headings believed open.
**Reads** `tei/`.
**Writes** —
**Exit** always 0.
**Note** **no `--all`** — `tei ledger` *is* the corpus form of this, and a second spelling of one report is how two answers to one question start to drift.
```
--root --json --toon --pager
```

### tei ids [REF ...]
**Does** checks structural ids against `{kind}-{PP-NNN}-{ordinal}`, listing each move with the neighbours' `@prev`/`@next` that name the old id.
**Reads** `tei/` (the page and its neighbours).
**Writes** — the generator mints these ids, and a page is rebuilt on every run, so a move is a generator defect to fix there.
**Exit** always 0.
```
--all     every page in tei/
--root --json --toon --pager
```

### tei gaps [REF ...]
**Does** lists the gaps between text pages that no verdict settles: per gap, the page after it (`ref`), its predecessor (`prev`, stepping over leaves ruled not a text page), the measured first-line indent (`opens`, and what it `means`), and the zone label (`label`). A gap is settled where the two witnesses agree, where the label alone says `fresh`, or where `rulings/page_join` rules it; these are the rest. **A page opening on a `MainZone-Other` band ruled as flow** — a `rulings/band` kind other than `heading`/`title`, or a patch — has no label witness, since it may continue an element of the same kind on the page before (`rulings/band`'s convention), so its gap is always here until ruled.
**Reads** `gt/ocr/`, `gt/zones/` and its split lists, `data/opens.json`, `rulings/page_join`, `rulings/band`, `tei/patches/`; under `--edges`, every store `tei generate` reads.
**Writes** —
**Exit** always 0.
**Note** **one rule with the generator**: each row is `generate.seam_verdict` answering "unsettled", the same function the generator writes `@part` from. The label alone may say `fresh`, which is what an unwritten seam means anyway; it may not alone say `continued`, which writes markup on two pages.
**Note** **`--edges` is the census of what stands either side of every gap, settled or not**: the band the page before closes on (`prev_closes`) and the page after opens on (`opens_on`), the verdict and its `basis`, and `witnessed`, false where either side is a band the witnesses do not read. A prose band is its label; a `MainZone-Other` band is what the generator resolved it to — a `rulings/band` kind, `heading` by the ToC, `patch`, `unresolved`. It exists because the witnesses skip an Other band: `zones opens` reads no indent off one, and the label witness reads the first prose band *below* it, so a page opening on a quotation's continuation is judged by the paragraph after the quotation and comes out `fresh` by the label alone, settled and never listed above. Built in memory, each named page with its predecessor (`rulings.seam_edges`, off `Consulted.edges`), so it is slower than the bare list.
```
--all     every page holding both gt/ocr/ and gt/zones/
--edges   instead, every gap with the bands either side, the verdict and its basis [off]
--root --json --toon --pager
```
**Emits** under `--edges`: `ref`, `prev`, `prev_closes`, `opens_on`, `witnessed`, `verdict`, `basis`.

### tei seam REF [REF ...]
**Does** rules whether an element runs across the gap *before* this page, as a row in `rulings/page_join` — for a gap `tei gaps` lists, or to overrule the witnesses. The generator writes the seam on both sides from the ruling: `@part` on a paragraph; on a `<quote>`, `<list>` or `<table>`, none of them in `att.fragmentable`, `@next` on the half before the gap and `xml:id` on the half after it.
**Note** **two questions, three answers.** Does the element run across, and does its unit — a quotation's paragraph, a list's item, a table's row? `--continues` is yes to both (mid-sentence, mid-entry), `--resumes` yes and no (a list going on at its next item, a quotation at a new paragraph), `--fresh` no. No witness reads a container, so `resumes` is a ruling's alone. Under `continues` the unit is parted or linked the way its container is; under `resumes` only the container is linked. The convention behind a linked container is `rulings/band`'s: the same kind on both pages, each page stating its own half.
**Reads** the text either side of the gap, the rulings database.
**Writes** the rulings database, table `page_join`, under `--commit`.
**Exit** 0; 2 on a usage error, including a ruling with no `--note`.
**Note** **it writes a ruling, not a page.** Every page is the generator's, and an edit to one would not survive the next run. A ruling overrides the witnesses, so it says why; `by` is `ed`.
**Note** **no `--all`**: `--continues`/`--resumes`/`--fresh` is an assertion about *this* seam, and a corpus-wide "everything continues" is not a claim anyone could mean. Several refs each get their own ruling, the flag applying to each.
```
--continues  an element carries across: this page opens mid-element                  } required,
--resumes    an element carries across and this page opens a new unit of it         } exclusive
--fresh      clean break: this page opens a new element                              }
--note TEXT  why — a ruling overrides the witnesses, so it says what the page shows; required
--commit     write rulings/page_join [off]
--root --json --toon --pager
```

### tei ledger
**Does** the seam table across every scan — folio, heading fold, boundary state.
**Reads** `tei/`.
**Writes** —
**Exit** always 0.
```
--part N        restrict to one part [all]
--untranscribed refs with no page in tei/: bare lines, or a JSON array under --json [off]
--root --json --toon --pager
```

### tei header
**Does** the gate on `tei/corpus-header.xml` — that the ranks it declares are exactly the ones `tei validate` enforces.
**Reads** `tei/corpus-header.xml`.
**Writes** —
**Exit** 1 on FAIL.
**Note** `--json` swaps the rendered report for the structured verdict.
**Note** `--schema` checks conformance too, as on `tei validate` and on by default. The header is a bare `<teiHeader>` and `teiCorpus` requires a `TEI` child, so there is no conformant container for it — it is wrapped in a minimal `<TEI>` **in memory** to be checkable, never on disk, since inventing a container there would settle the assembly scheme by accident. This found the first defect on its first run: `version="stock"` on `<application>`, where `teidata.versionNumber` is a pattern that does not match it, in a file read by hand more than once.
```
--schema     also check the header is conformant TEI, wrapped in memory [on]
--no-schema  skip conformance
--root --json --toon --pager
```

---

## text

The one text of a book, built from its lines (`harness/text.py`; the design is
`docs/text.md`). Nothing here writes. `tei generate` builds the pages from it.

### text show PP-NNN [PP-NNN ...]
**Does** the page's text as built: one row per block with `kind`, `runs_on` (it goes on in the next page's) and `text`, words joined and corrections applied.
**Reads** what `text check` reads. **Writes** —. **Exit** always 0.
**Note** a word a page turn cuts is on the page it starts on, and not on the next.
```
--words   one row per word instead: what it reads, where it is printed, the join's verdict, and the print where an erratum corrected it
--all     every page with a text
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

### text expand FILE [FILE ...]
**Does** turns the names in a file edited by hand into the forms they name (Conventions), and lists each with its line: for an article, an annotation, or a lexicon note. A ruling's file is never edited: `ruling add` takes names itself.
**Reads** the files, their last commit, every text of the workspace. **Writes** the files, with `--commit`. **Exit** 0; 1 if anything is refused, and that file is not written; 2 on a `.json` file.
**Note** **a typed form passes where a book prints exactly it**, or where the file's last commit holds it, or where an earlier run wrote it from `{=…}` (kept in `.git/harness-expanded.json`, this checkout's alone): the forms this wrote last time look the same as typed ones. So a garbled form is caught here and a correctly typed one is not.
```
--commit  write the files; report otherwise
--root --json --toon --pager
```

### text hyphens [PP-NNN ...]
**Does** the words a line end broke whose hyphen nothing has settled, each with how the workspace's books print its two halves elsewhere: the evidence for a row in `rulings/hyphen`. `whole` is the word itself, joined or hyphenated; `first_*` the words its first half opens, `last_*` those its second half ends; `other_book` the word in the other text's notation, where `config/counterpart.json` maps one; `native` a word in the book's notation, whose hyphen no rule may close.
**Reads** what `text check` reads, for every text of the workspace. **Writes** —. **Exit** always 0.
**Note** only words no line end cut are counted, so no break is evidence for another, and a half under three letters is not looked for. **It decides nothing**: a set word (`новорожденный`) is weaker evidence than a free formation (`ново-надѣтой`), and where the books set both the hyphen stays as printed (the editor, 2026-12-26).
```
--all  every page with a text
--root --json --toon --pager
```

## ocr

The ALTO stores and the correction loop. Every read names a store — `mz/ocr/`
unless `--store gt` says otherwise, since every verb here is used while the page
has only a machine reading — **plus the `gt/lines/` overlay**: a page's lines are
the store's plus the boxes a human drew over ink the segmenter left unboxed. A
line's `zone` is derived by containment against `gt/zones/` on every read; the
ALTO carries no label. `restore` writes a page into `gt/ocr/`, and `split`, `move`
and `box` amend one already there, all under `--commit`; `edit` writes the overlay,
and geometry only.

There was a read view, `ocr/`, resolving per page to the human file where there
was one, and omitting `--store` read through it. It is gone: a reader that took
no store was handed a blend of ranks, in the one layer whose subject is rank, and
on a finished corpus `proposal check`'s draft comparison had quietly become a
proposal compared with its own restored text.

### ocr pages
**Does** every ref with a page in the store read.
**Reads** the `--store` store.
**Writes** —
**Exit** always 0.
**Note** `mz` by default: what the recognizer has read, which is the reading pass's worklist. `--store gt` is what a human has been through.
**Note** `--show-store` turns the bare list into `{ref, gt, mz}`. `--store` still picks the rows; the flag adds the columns.
```
--store {gt,mz}  which store to read [mz]
--show-store     a row per ref — which of the two stores hold it [off]
--root --json --toon --pager
```

### ocr lines [REF ...]
**Does** per-line id, geometry and text, in reading order, empties kept. `index` is an identity, not a position.
**Reads** the `--store` store, `gt/lines/_ink_exempt.json`.
**Writes** —
**Exit** always 0.
**Note** **`annexed` is the count of ruled bands a human has said this line's box is short of** — a `covered_by` ruling naming this index, non-zero meaning the line is *printed wider than its box*, so key the whole of what the paper prints there. `PAD_X` is sized to carry it: every crop runs past the box far enough to show a strangled folio whole, which is why there is no flag to ask for that and no aim to guess. It is on the line because that is where it is needed: the ruling lives on the band and reads off `ocr gaps`, but a reader keys from this table and crops from `sheets`/`zoom`, so the one view that mattered was the one that stayed silent. `1-073` line 1 is 11 px wide and holds `5` where the page prints `51`; its reader recovered the second digit from the under-30px strangulation heuristic alone, while the human ruling saying the same thing sat unread.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--full      include baseline and polygon points [off]
--root --json --toon --pager
```

### ocr text [REF ...]
**Does** the page as plain text, one keyed line per line, in reading order with the empties dropped.
**Reads** the `--store` store, `gt/lines/_ink_exempt.json`.
**Writes** —
**Exit** always 0.
**Note** **not a table.** Bare newline-separated lines, `tei ledger --untranscribed`'s shape and for its reason: the payload is a pipe target and structure is in the way of one. `--json` gives `{ref, lines}` records instead. Several refs print under a `# PP-NNN` heading each; **one ref prints the page and nothing else**, which is the form anything downstream is likeliest to be reading.
**Note** **the empties are dropped here and kept by `ocr lines`.** An empty record is a *box with nothing keyed in it* — a fact about the segmentation, and the corrector's table is where it belongs. In a dump it is a blank line carrying no information.
**Note** the apparatus lines stay in — a running head, a folio, a signature line is part of what the store holds for that page. `tei context`'s `ocr_lines` is the body-only reading, and it drops them for a reason that does not apply here: that list is the set of `@facs` targets, and this is not.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--root --json --toon --pager
```

### ocr grep PATTERN [REF ...]
**Does** lines matching a regular expression, across whichever pages are named — the corpus text search. Measurement; never gates.
**Reads** the `--store` store, `gt/lines/_ink_exempt.json`.
**Writes** —
**Exit** always 0, a search that found nothing included. Nothing here is a gate, and an absent form is not a defect.
**Note** **the pattern is normalized to NFD before it compiles.** The store is NFD corpus-wide and a pattern typed or pasted anywhere else may not be: a composed `č` would match nothing and report a clean corpus-wide negative, which is the worst answer this verb could give. Never NFKC — it destroys two inventory glyphs.
**Note** **the `scope` row prints on every run, empty result or not.** A search that found nothing has two readings — the corpus does not say this, or the pages searched do not hold it — and only `store` and `pages` separate them. An unkeyed page is not searched and cannot be, so `--store gt --all` is a search of the pages a human has been through and **not of the book**; the default, `mz`, is a search of what the recognizer read, at that reading's rank. The row names the store directory, never a bare rank.
**Note** **case is folded by default**, and `-s` stops it. What this verb is asked is whether the corpus prints a thing at all, and the same form differs by case alone between the head of a sentence, a heading and mid-line — so a case-sensitive default answered a narrower question than the one being put and did it silently, which for a search is the same defect as a false negative. Case is significant where it is *the question*, and that is what the flag is for.
**Note** `--context N` adds the surrounding lines, carrying `hit: false`, on `lexicon lookup --context`'s reasoning — `Kuluˊči` alone is a string, "around Kuluˊči Bay" is a place. Rows are keyed by `(ref, index)`, so two hits whose windows overlap yield one row each rather than one per window, and a line that is both a hit and another hit's context stays a hit.
**Note** **`grep` over `gt/ocr/*.xml` is not this, and it answers a clean false negative.** ALTO holds one word per `<String CONTENT=…>`, so a form the page prints is in the file as several attributes with markup between them and a literal search for it matches nothing — not an error, not an empty store, a *zero*, which reads as "the corpus does not print this". Four forms were ruled unattested that way and all four are in the gazetteer. This verb assembles the line before matching, which is the whole reason it exists; the same holds for `mz/ocr/`, and for the same reason `find`'s searches go through a verb rather than through a path.
**Note** **`lexicon lookup` is the other search and is not this one.** That one is over *ratified native forms*, reached by a typeable ASCII key and folded across the axes this pass gets wrong; this one is over raw line text, reaches English prose, and knows nothing about spelling variants — a word the book sets two ways answers here twice and there not at all.
```
PATTERN          a Python regular expression, normalized to NFD before it compiles
--store {gt,mz}  which store to read [mz]
--all            every page the store read holds
--case-sensitive, -s  match case exactly [off — case is folded by default]
--context N      lines of surrounding text per hit [0]
--root --json --toon --pager
```
**Emits** `scope` (`pattern`, `store`, `pages`, `lines`, `hits`) and `matches` (`ref`, `index`, `zone`, `hit`, `text`).

### ocr gaps [REF ...]
**Does** bands of ink no TextLine covers — the dropped-line detector. A band is a place to look, not a verdict.
**Reads** the `--store` store, `scans/`, `gt/fig/`, `gt/zones/`, and both `_ink_exempt.json` layers.
**Writes** —
**Exit** always 0.
**Note** `--all` is the corpus dropped-line sweep, at a raster read per page, over the `--store` store — `mz/ocr/` by default, which is where the lines are while the loop runs. This verb neither gates nor publishes a rate; `ocr publish` gates on the bands that look like print.
**Note** each band reports the `zone` containing it, or empty for none, resolved by overlap against `gt/zones/` (or `llm/zones/`, where the text publishes them). A page with no zoning yields no containment and every band reads out-of-zone — the honest degradation, not a gate; it is `ocr edit` that requires zoning, not this.
**Note** **authority runs downstream only, and `layer` names whichever ruled.** Zoning is the first stage of accounting for the page's ink and recognition is the last — `ocr blot` over a finished page should leave a blank leaf — so `gt/lines/_ink_exempt.json` settles any band, in a zone or not, while `gt/zones/_ink_exempt.json` settles only what is already outside every zone. The upstream direction stays shut: one file used to serve both, so a band ruled "scanner smudge" while zoning — a claim about what the *zoning* need not cover — also stopped this check from ever reporting that strip again, and a folio dropped inside a `RunningTitleZone` is what that hid. Routing *both* directions by zone was the opposite error and left bands no editor could reach, since the two checks do not see the same ink: `zones.uncovered_ink` masks coverage by row, this masks by box, so a band beside a zone rather than below it is visible only here. `1-034`'s two were ruled in `ocr edit` and sat inert with nothing saying so.
**Note** **Flagged, never suppressed** — an exempted band still reports, carrying `exempted`, its `note` and its `layer`, because dropping it would make this the one place a wrong call could hide. Earlier this verb read no ruling at all, and an OCR-side reader re-adjudicated from the raster a band a human had already settled.
**Note** a **corrected** band is the one thing that does drop out, since the box now covers the ink — so a `pages_corrected` table reports each correction with its zone, position, size and whether anything is keyed in it. Without it a page that has been worked and a page nobody has opened both report nothing, and silence is what this detector exists to break. **The row carries geometry because a count sends the reader hunting**: it reported `corrections: 1` and nothing more, so `1-039`'s reader knew a box existed but not where, and spent half its zooms crossing the page for a line the store could have named — reading the renderer's own index label as printed ink on the way. `keyed: ""` is a box waiting to be read; the zone usually says what it is, and a narrow correction in `RunningTitleZone` is a folio.
**Note** **a ruling carries which of two dispositions settled the band, in `reason`.** Without `covered_by` it is `not_type` — the ink is not printing. With it the reason is `covered` and `covered_by` names the line whose box strangled the ink, so the band is not a dropped line because it is not a *separate* line: a clipped folio is the standing case, its box being an identity and an anchor rather than a measurement. One disposition used to carry both claims, and the note people wrote said the opposite of the heading it was filed under — `1-051` still reads "half of undersized folio line" under a ruling meaning "not type". A box that plainly misses its ink can be corrected instead, with `ocr box`.
**Note** **`covered_faults` is the half `not_type` could never have.** A ruling that ink is not printing rests on the paper alone and nothing here can weigh it; a ruling that ink is covered by line N names something the store can be asked about, so it is checked — `no_line` where the index is not in the store, `empty_line` where it is there and keys nothing, which means the reading really is missing and the exemption is hiding what it claims to account for. Reported after the bands, never gated, because measurement never gates. What it cannot check is whether N's text is the *right* text; that is a reading, and the strangulation rule in the reader contract covers it.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds
--jobs N    worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### ocr split PP-NNN LINE
**Does** parts one `gt/ocr/` line the segmenter ran across a gutter. The left part keeps the line's identity — its index and `@ID` — with its box cut at `--at` and its text cut before `--before`; the right part becomes a line of `gt/ocr/` straight after it, under a `corr_` id of its own. The adjudicated record follows: the line's text in `review/PP-NNN/decision.json` becomes the left part and the new line's the right, each with a note naming the other half by its id, after whatever note the line already had, so a revision `ocr restore` cannot put the merged line back; every key after the line moves down one, as `ocr move`'s do.
**Reads** `gt/ocr/`, the decision, `scans/`. **Writes** `gt/ocr/` and the review files, with `--commit`. **Exit** 0; 2 on a cut it refuses.
**Note** **nothing is retyped and the cut must fall on bare paper.** The text divides at a substring that occurs once in the line and not at its start, normalized to NFD as the store is, so no glyph is read afresh; and the strip either side of `--at` across the line's height must hold no ink on the scan, or the cut would part a letter. A refused cut reports the line's widest bare runs, so the next aim is a measurement. `1-100`'s colour list is why it exists: four rows boxed as single lines from margin to margin, two entries in each string, which no reading order can set apart until they are two lines. The right part is set straight after the left; a page that reads the left column to its foot first then takes `ocr move`.
```
--at X         the x of the cut, in the gutter, in the line's own coordinates
--before TEXT  where the text divides: the right part starts here
--commit       write gt/ocr/ and the review files; report otherwise
--root --json --toon --pager
```

### ocr drift [REF ...]
**Does** lists every decision that does not say what its `gt/ocr/` line says (`review.decision_drift`): `text` where the two differ, `no line` where a key names no line of the page. They are one reading in two files — `restore` writes the one from the other — so a line corrected in `gt/ocr/` alone is undone by the page's next revision restore, and a decision saved and never restored is ground truth that does not hold what was adjudicated. `harness/tests/test_decision_drift.py` holds both texts to zero.
**Reads** `gt/ocr/`, `gt/lines/`, `review/PP-NNN/decision.json`. **Writes** the decisions under `--commit`, through the review save (`.prev`, journal).
**Exit** 1 on any drift left after the run; 0 otherwise.
**Note** **it cannot say which file is the later act, so `--commit` is a ruling, not a repair.** It writes `gt/ocr/`'s text into each `text` row's decision and keeps what the decision read in its note, which is right where `gt/ocr/` was corrected since (`cdc3af7b`'s and `d7aa647a`'s 23, synced 2026-12-23). Where the decision is the later act, `ocr restore` is the fix. A `no line` row is left as it is: what it named is not knowable from here.
```
--all     every page with ground truth and a decision
--commit  write gt/ocr/'s text into each drifted decision; report otherwise
--root --json --toon --pager
```

### ocr move PP-NNN LINE
**Does** sets one `gt/ocr/` line straight before or after another. A checked page is read in the order its file holds (`harness/line_order.py`), so this is how that order is corrected; the keys of `review/PP-NNN/decision.json`, `proposal.json` and `gt/lines/_ink_exempt.json`'s `covered_by` move with their lines, and `--note` is kept on the moved line's decision. LINE and the anchor are indices as `ocr lines --store gt` shows them, before the move.
**Reads** `gt/ocr/`, `gt/lines/`, the review files. **Writes** `gt/ocr/` and the review files, with `--commit`. **Exit** 0; 2 on a move it refuses — no `gt/` page, a line or anchor the page lacks, a line moved against itself, no note, exactly one of `--before`/`--after` not given, or corrections in `gt/lines/` not yet laid into the page by a restore.
**Note** **the brace is why it exists**: a value centred against a brace of three alternatives is level with the middle one, so geometry reads it between them — `3-171`'s price, `1-359`'s name against two Russian ones, `1-045`'s second line of a braced average. Which line goes where is a reading of the page, and the note is its record.
```
--before LINE  the line it goes straight before  } exactly one
--after LINE   the line it goes straight after   }
--note TEXT    why the page reads it there; kept on the line in decision.json
--commit       write gt/ocr/ and the review files; report otherwise
--root --json --toon --pager
```

### ocr box PP-NNN LINE
**Does** moves edges of one `gt/ocr/` line's box onto its ink: each of `--x0 --x1 --y0 --y1` given replaces that edge, the rest stay. The box, baseline, polygon and the line's one `String` move together; the text is untouched.
**Reads** `gt/ocr/`, `gt/zones/`, `scans/`, the decision. **Writes** `gt/ocr/`, and the note on the line's row in `review/PP-NNN/decision.json` where it has one, with `--commit`. **Exit** 0; 2 on a box it refuses.
**Note** **a line's identity is its `@ID` and its place in the file**, and this changes neither. What a new box can break is refused: a centre that moves into another zone, since a line's zone is the band holding its vertical centre and that is the keying's to change (`zones edit`); an edge that falls on ink, the strip 4 px either side of it across the box, since it would cut a letter; and a line holding other than one `String`. `1-172`'s `25.`, boxed 50 px above its digits, is why it exists. A box a human leaves as it is takes a `covered_by` ruling instead (`ocr edit`).
```
--x0 PX      the box's left edge, in raster coordinates [kept]
--x1 PX      the box's right edge [kept]
--y0 PX      the box's top edge [kept]
--y1 PX      the box's bottom edge [kept]
--note TEXT  what the box missed; kept on the line in decision.json
--commit     write gt/ocr/; report otherwise
--root --json --toon --pager
```

### ocr omit PP-NNN
**Does** rules a column of type on one page deliberately not transcribed: a row in `gt/lines/_ink_exempt.json` with `untranscribed` and the column's `x0`/`x1`, the store's third disposition beside `not_type` and `covered`. `tei generate` sets a `<gap reason="not transcribed" unit="column">` where it stands, and `ocr gaps` reports the column's bands with `reason: untranscribed`.
**Reads** `gt/ocr/`, `gt/lines/_ink_exempt.json`. **Writes** `gt/lines/_ink_exempt.json`, with `--commit`. **Exit** 0; 2 on a ruling it refuses.
**Note** **why a column and not a zone**: a zone is a full-width band, so a `DiscardZone` cannot hold one column of a parallel text. `1-203`'s oath sets its Chukchi beside the Russian and the edition keys only the Russian (the editor, 2026-12-23). The ruling is scoped to its column on both axes, so a line dropped from the keyed column beside it still reports. **Refused while a line with text lies wholly inside the column**: the two records would contradict each other. An empty line there stands, as a `DiscardZone`'s are written empty, and so does one whose box runs on across the gutter, as `1-204`'s margin-numbered lines do to keep their `<lb n>`; `ocr box` narrows the rest to their own column.
```
--x0 PX      the column's left edge, in raster coordinates
--x1 PX      the column's right edge
--y0 PX      the column's top edge
--y1 PX      the column's bottom edge
--note TEXT  what stands there and who ruled it out
--commit     write gt/lines/_ink_exempt.json; report otherwise
--root --json --toon --pager
```

### ocr edit [REF ...]
**Does** the line-correction editor in the browser — the human end of `gaps`, and `zones edit`'s sibling one stage down. Adopt a band as a line, rule it not type, or rule it already keyed by a line whose box strangled it; the verdicts in one sitting, because deciding between them is one act.
**Reads** the `--store` store, `scans/`, `gt/zones/` and `gt/lines/` with both `_ink_exempt.json` layers, `gt/fig/`, `config/zones.json`.
**Writes** `gt/lines/` and `gt/lines/_ink_exempt.json` on save. **No `--commit`** — the save click is the human act, the same contract `zones edit` and `ocr review` have.
**Exit** 2 if nothing supplies a start page.
**Note** **it draws and never keys.** A recovered line's text is adjudicated in `ocr review` like any other line's and written by `restore`; duplicating that machinery here would be a second place a reading could be originated, and this store exists on the argument that its writer cannot originate one.
**Note** **a box in no zone is refused, and the refusal names `zones edit`.** Ink no region covers is a defect in the *zoning*, not a line this editor can adopt — recording a line inside no region would leave the region missing. It is also what keeps the two ink checks disjoint. A page with no zoning at all is refused outright: line correction comes after zoning, which is a stage-order invariant rather than a statement about this corpus.
**Note** `b` toggles the blotted view, rendered on demand with **both** ruling layers painted, so what is left is what nobody has settled. That is deliberately the opposite of `ocr blot`'s default, which stays an independent witness.
**Note** **every colour and every key is `config/lines.json`'s**, `config/zones.json`'s shape and validated the same way — a key bound twice, a layer the editor paints by name and the config does not declare, a `zoom_step` of 1, are each refused at load rather than met as a dead key three pages into a sitting. The overlay's stylesheet and the panel's key list are both *generated* from it, so a rebound key moves in one place and the help cannot lie about the tool.
**Note** **the panel is a control surface, not a legend**: every action's row does the thing when clicked, so it is reachable without knowing its shortcut or having kept one. A key may be set to `null` — the shortcut comes off the keyboard, the control stays. Rows whose action has nothing to act on (delete with no selection, withdraw with no ruling) draw dimmed and stay put, since a control that comes and goes is harder to learn than one that is visibly not applicable.
**Note** zoom is the instrument, not a convenience: the subject is a mark ~40 px wide on a 2824 px leaf, which at fit is some 17 screen pixels — too small to tell a numeral from a printed rule. `frame_band` jumps straight to the first undecided band at a legible step.
**Note** a ruling can be **withdrawn**, as in `zones edit`, and the page's rulings are listed with their reasons beside the keys — each showing *which* disposition it is, not only its note, since two rulings that silence the same band for opposite reasons must not render alike. A reason recorded once through a prompt and never shown again is a record nobody can check, and the whole argument for requiring one is that a year later it is all that separates a ruled artifact from a hidden mistake.
**Note** **`cover_band` picks the covering line by clicking it, never by typing an index.** The overlay draws no line numbers, so an index typed into a prompt is a number a human cannot read off the page — they would be guessing, and a guessed reference is the silent wrong answer the field exists to make checkable. So the key arms the pick, every store line lights up in `line_pick` carrying its index and its text on hover, and the click settles it; Escape cancels. It is the editor's only mode, held for exactly one click, because a mode a human can forget they are in is how a drag becomes a ruling.
**Note** several refs are the walk — `zones edit`'s rule: the session opens at the first and steps through the list, so one ref is a page to *start at* rather than the only page reachable. `--all` is the store's pages and **not every scan**: this corrects lines a segmentation missed, so a page with no ALTO has nothing to be missing from and would open an editor with nothing in it. A page the store cannot answer for is skipped by `--unsettled` rather than crashing it.
**Note** **`--unsettled` is a filter over `--all`, and deliberately not a saved work-list.** The obvious itinerary here is "the pages `gaps` still leaves live", and writing that to an `.lst` would freeze it: every page worked makes the file wrong, and a stale work-list is a claim about the corpus that nothing checks. It is measured when asked instead — a raster read per page, the same cost the census pays — so the answer is true when it is used. `l` in the editor opens the same view as a table, measured per row on request, with `?` until a row is fetched because blank is indistinguishable from none.
```
--store {gt,mz}  which store to read [mz]
--all       every page the store read holds — the editor walks them with the arrow keys
--unsettled  narrow --all to pages still carrying a band nobody has settled
--port N    this editor's door onto the shared server [8733]
--jobs N    worker threads for --unsettled; 1 runs serially [cores, capped]
--root --json --toon --pager
```

### ocr crops REF [REF ...]
**Does** one PNG per line.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/crops/` (derived), or `--out`.
**Exit** always 0; exit 2 for `--out` with more than one ref, since one destination cannot hold two pages' images without the second overwriting the first.
**Note** **a line with a `covered_by` ruling is cropped wide**: across the print space, over the ruled span as well as its box, since the ruling says the box does not hold all the line's ink. `ocr review` cuts its crops the same way. Cut from the box alone, `1-363`'s footnote 1 showed the editor three of its nine words. A crop is recut when `gt/lines/_ink_exempt.json` is newer than it.
**Note** **no `--all`, deliberately.** Crops are expensive in time and disk and are written per page by a pass that is working on that page; a corpus form would be a great many bytes nobody asked for. `zones delete` and `ocr sheets` carry the same declared absence, and `test_cli_surface.py` holds each by name.
```
--store {gt,mz}  which store to read [mz]
--out PATH  write elsewhere; also suppresses the page.png link [review/PP-NNN/crops]
--root --json --toon --pager
```

### ocr queue REF [REF ...]
**Does** validates a batch of pages, writes it to the claim queue, and prints the **one prompt every reader of the batch gets** — the block between `<!-- claim:begin -->` and `<!-- claim:end -->` in the text's reading track's `dispatch.md`: `.claude/skills/rebuild-groundtruth/dispatch.md`, or `.claude/skills/read-materials-page/dispatch.md` for a text whose manifest names `"reader": "materials-reader"`. That prompt names no page and carries no substitution: each reader takes its own ref with `ocr claim`. All three dispatch verbs (`queue`, `claim`, `reconcile`) take the track from the manifest's `reader`, so a text's batch is never dealt against another pass's contract.
**Reads** `dispatch.md`, `gt/zones/` (and its split lists), `gt/fig/`, `gt/ocr/`, `mz/ocr/`.
**Writes** `review/_queue.txt`, and clears `review/_claims/`. Prompt to stdout as plain text, everything operational to stderr, so a pipe carries the prompt and nothing else.
**Exit** 0 with a prompt; 1 when any page in the batch is not a dispatch candidate, and the message names the remedy.
**Note** **send it unedited and identical to every reader.** Identity of the first turn is what caches: three readers dispatched with `moll-043`/`044`/`045` in their prompts all opened COLD at the same total — the totals matching because three refs of the same byte length cost the same — while a batch of byte-identical prompts shared. A ref in the prompt costs every sibling the whole shared context, however few characters it is, which is why the ref arrives from a tool call instead. **Stagger the first launch about ten seconds** so it writes the context the rest read; `agents usage` reports what that bought as `missed`.

**Run it from the repo root.** The readers start in the dispatcher's working directory, and the contract's relative `--root jesup/…` resolves only from the root; run from anywhere else, it prints a WARNING naming both directories. `ocr claim`'s page block gives the root as an absolute path, so a reader is right from its second call onward wherever it started; the warning covers the first. 1-058–062 and 1-396–420 each lost every reader's first call to it.

**Never assemble either text by hand.** It was done twice in one session and the second time five clauses reached the agent that existed nowhere in `dispatch.md`, so the doc described a prompt nobody sent and the run measured something unwritten. Same fault as writing a glyph into a note instead of citing its codepoint.

Every page is checked before any is queued, and its block is rendered and thrown away — a page whose survey raises fails here, where the fix is still a command. Six refusals, five of them `dispatch.md`'s survey made mechanical rather than eyeballed: a ref named twice (one page, two readers, who overwrite each other); no `gt/zones/` entry (not a keyed text page); ruled a leaf kind (a human ruled it not a text page, and said which); **`gt/ocr/` already present** — the sharp one, since a reader sent at a keyed page reads the human text through every ALTO verb and its proposal stops being an independent witness, and a named range contains such a page sooner or later (`2-031`–`2-035` contained `2-034`); nothing in `mz/ocr/`, naming `ocr predict`; and an `mz/ocr/` file holding no lines, naming `ocr edit` — `predict` writes the file whether or not the segmenter found a baseline, and `2-100` reached a reader that way.
```
--note TEXT  a sentence appended to the branch paragraph of every page block in
             this batch; per-page notes want separate queue calls
--root --json --toon --pager
```

### ocr order [REF ...]
**Does** the unread pages in the order that front-loads the lexicon (`harness/reading_order.py`). Each step takes the page whose native forms not yet seen recur most on the other unread pages; every form on a page already in `gt/ocr/` counts as seen. A form is a copy-A token (`mz/ocr/`) outside the apparatus and any `DiscardZone` that the witness would call native, reduced by the lookup's near-miss reduction so the copies' misreadings of one word count once. A restored page's form also makes its `reduce.dropped` variant seen, so `Кэє` on an unread page is not new once `Кэ́lє` is ratified. A word broken across a line end is one form, rejoined and without the compositor’s hyphen.
**Reads** `mz/ocr/`, `gt/ocr/`, `gt/zones/` and the split marks, `config/keying.json`, `config/handle.json`.
**Writes** —
**Exit** 0: a measurement.
**Emits** `summary` (unread, occurrences, distinct, already_seen — occurrences whose form a restored page holds — and ceiling, the repeats of forms not yet seen, the most any order can pre-see) and `pages` (rank, ref, forms, new, buys — occurrences on the other unread pages of this page's new forms — and cumulative, the share of the ceiling bought so far).
**Note** **re-derived on every call, so the next batch is the next rows after each restore**: a restored page's forms join the seen set, and what was third may no longer buy anything.
**Note** **an order's evidence, never a census.** An inflected form is its own token and a confusion class folds two words together; and a block whose native column is not read (the oath, no. 47, keyed Russian column only) counts as if it were.
```
--all        every text page with a text layer and no ground truth
--limit N    print only the first N pages [all]
--root --json --toon --pager
```

### ocr claim
**Does** takes the next unclaimed ref off `review/_queue.txt` and prints that page's block — the ref, what the four-store survey found (line and zone counts, and which of the two things a `gaps` band means on this page), this page's own crop geometry, and the forms the pages just before it were adjudicated to hold, from between `<!-- prompt:begin -->` and `<!-- prompt:end -->`. The *Materials* track's block says what copy A's text layer holds instead of what a segmenter found, and offers the same nearby forms.
**Reads** `review/_queue.txt`, `review/_claims/`, `dispatch.md`, the four stores, `gt/ocr/` for the nearby forms.
**Writes** `review/_claims/PP-NNN`, stamped with the local time. Block to stdout as plain text.
**Exit** 0 with a block; 1 when the queue is empty or every ref on it is taken.
**Note** **takes no ref, and that is the point** — the page arrives from a tool result rather than from a prompt that would then differ between siblings. `O_CREAT|O_EXCL` is the whole lock: the kernel decides which of several readers created the marker first, so there is no window between the check and the take. Readers are dispatched simultaneously and cannot see each other, so a lock resting on politeness rests on nothing; eight concurrent claimers over a three-ref queue return three distinct refs.

**A claim is never released.** A reader that dies holding one leaves its page unread and its claim standing, which is the honest state rather than a silent retry — `reconcile` names the ref, and re-queueing it is a decision somebody makes. Exit 1 on an empty queue rather than an empty success: a reader handed silence at exit 0 has been told nothing, and picking a page for itself is exactly what a silence invites.

**The nearby forms are offered as handles, never as text** (`lookup.nearby`). A reader can only look up what it thinks to look up, and this says what the neighbourhood has recently been keyed as so it knows what is worth a `lexicon lookup`. Reaching for a handle writes `as_typed`, so leaning on the corpus is recorded where a pasted string would be indistinguishable from an independent reading.

**A word the book sets more than one way is shown as both spellings with their counts, and keyed as neither.** Refusing to pick a side is not a reason to conceal that there are two — a reader shown nothing reads its own page as though the word were settled. No row of such a bucket carries a key, so the block still cannot resolve an ambiguity, and the cap is per bucket rather than per row because half a contested pair read as a lone form is worse than showing none of it. What the list is *for* is standing text and lives in the agent body, not here — the block carries only the list.
```
--root --json --toon --pager
```

### ocr reconcile REF [REF ...]
**Does** what the batch came back with — each named ref `keyed` (a proposal exists), `CLAIMED, no proposal` (a reader took it and did not come back), or `unclaimed` (nobody took it).
**Reads** `review/_claims/`, `review/PP-NNN/proposal.json`.
**Writes** nothing.
**Exit** 0 when every named ref is keyed; 1 naming those that produced nothing.
**Note** three states rather than two, because "no proposal" has two causes at scale and they want different answers: the queue outran the readers (or they were never sent), against a reader that died or ran out of turns. Only the second is worth chasing, and the claim stamp is there for that question alone. A page dealt twice or not at all is a *valid* ref and fails silently everywhere else.
```
--root --json --toon --pager
```

### ocr numbered REF [REF ...]
**Does** the whole page with each line's ALTO `index` drawn in an added left gutter. The reading pass's first image, and its only one on a page that raises no doubt.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/numbered.png` (derived), or `--out`.
**Exit** always 0; exit 2 for `--out` with more than one ref.
**Note** no `--all`, for `crops`' reason. The label is the **index**, the identity `sheets`, `zoom`, `proposal.json` and `restore` all join on — so the numbers are legitimately not consecutive down the page, and that is the tell `harness/README.md`'s caller invariants describe rather than a fault here. A page composite is delivered to a reader at about 0.64× whatever is sent, whatever its size, which is why `--font` is large and why this rung cannot answer a question about one mark: escalate to `sheets` on the doubted lines, then `zoom`.
```
--store {gt,mz}  which store to read [mz]
--gutter N    px added left of the page for the labels [160]
--font N      label px in the written image [64]
--out PATH    write elsewhere [review/PP-NNN/numbered.png]
--zones {gt,mz}  also bracket that store's zones in a right-hand gutter, each
              labelled with its number and its type's editor key [off]
--root --json --toon --pager
```

### ocr sheets PP-NNN [LINES ...]
**Does** labelled contact sheets, index in the margin, nothing downscaled. Emits the sheet/lines map, not the line table.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/sheets/` (derived), or `--out`.
**Exit** always 0; exit 2 for a second ref, or `--out` with more than one ref.
**Note** no `--all`, for `crops`' reason. **The line selection is the argument, not a flag**: `ocr sheets 1-048 7,20,22-26` or `ocr sheets 1-048 7 20 22-26`, the whole page if none is named. It was `--only`, which read as a filter over a default of "the whole page" when the whole page is the thing nobody wants, and which invited the plural positional beside it — where the same indices name unrelated lines on the next page, since a line index is an *identity* and not a position. One ref, then the lines on it. A second token spelled like a canonical ref (`1-049`) is refused rather than read as the range 1–49. Sheets are named for the lines on them (`lines-11-14.png`), so two selections over one page cannot overwrite each other and an overlapping one reuses what it agrees with.
```
--store {gt,mz}  which store to read [mz]
--per-sheet N lines per sheet, upper bound only [40]
--height N    max sheet height in px [1960 — the tallest a ~1900px-wide sheet can
              be and still fit the 4784-visual-token ceiling without being
              resampled on delivery]
--out PATH    write elsewhere [review/PP-NNN/sheets]
--root --json --toon --pager
```

### ocr calls REF [REF ...]
**Does** every image the page's reading has opened, in order, each zoom with its stated reason — plus the counts that make a raw total mean something.
**Reads** `review/PP-NNN/calls.jsonl`, appended by `numbered`, `sheets`, `crops` and `zoom` as they run.
**Writes** nothing.
**Exit** always 0. Reports; never gates.
**Note** **the tally cannot come from the reader, which is the whole reason this exists.** Every report in the batch that prompted it understated its own image ladder by two to five times, and none of them was lying: a report is written once the answer is known, and by then the search that produced it no longer feels like a search. `1-039`'s said the folio needed "no zoom beyond confirming the digit shapes" over a directory holding five crops of it, four margin-widened, two at 4×; `1-043`'s said "roughly 14 targeted zoom calls" over 32. A reason typed at the moment of the call survives that — a count recalled at the end does not.
**Note** `repeats` is the figure to read first, because a crop total alone is not interpretable: seven crops over seven lines is a careful page, seven over two is a reader that could not frame what it wanted. It counts calls naming a line an earlier call already named — the re-aim signature. `no_reason` should be 0, since `--reason` is required; a non-zero one means the ledger predates the flag.
**Note** the ledger is outside `paths.DERIVED`, so `ocr clean` takes the images and leaves the record of having opened them. Gitignored under `review/*/*.jsonl`. Append-only: a ledger the measured party can edit is not a ledger.
**Note** `--all` emits the per-page counts and **not** the series, which is the view that shows one reader as an outlier rather than as a number; pooling every call of every page into one table buries that in a few thousand rows. Name a ref to get its series.
```
--all         every page that has a ledger, counts only [omit: the refs named]
--root --json --toon --pager
```

### ocr zoom PP-NNN [PLACES ...]
**Does** magnified lines — overlapping strips at an integer scale, packed into as few sheets as the height budget allows.
**Reads** the `--store` store, `scans/`.
**Writes** `review/PP-NNN/zoom/` (derived), or `--out`.
**Exit** always 0; exit 2 for a second ref, for `--out` with more than one ref, for `--zoom` other than 2 or 4, for a missing `--reason`, for any place naming a line in an apparatus zone, and for any place naming a line in a `DiscardZone`, which is not transcribed.

**A line in `FOLIO_ZONES` may not be zoomed at all.** The running title, the folio and a signature mark are plain type in a labelled zone, and nothing a crop says about them was not already legible on `ocr numbered` — every other zoom on a page is a question about a letterform and this one never is. It has still been the pass's steadiest drain: four pages across two batches spent **42,620 tokens** hunting a folio at the ceiling (`1-051` 13,140 · `1-045` 11,261 · `1-054` 10,505 · `1-047` 7,714), one of them because a crop cut the number in half. The brief has told readers not to since the second batch and they kept doing it, which is the difference between a rule and a suggestion. **Zone-scoped, not line-scoped**: which of the three zones a page's folio landed in is exactly what a reader cannot know in advance, so a rule keyed to "line 1" would miss the pages where it is not. One apparatus place refuses the whole call rather than dropping it silently — the call is one image, so a partly-served request returns a crop nobody asked for. It does **not** claim to prevent a misread folio: `1-063` keyed `141` for a folio reading `41` without zooming at all.
**Note** no `--all`. **The places are the argument**: `ocr zoom 1-048 11@70 13@40 23@60` is one ref then the places on it, comma- or space-separated. It was `--only`, and a flag invited the plural positional beside it, where the same indices name unrelated lines on the next page — a line index is an *identity*, not a position. A second token spelled like a canonical ref is refused rather than read as a line range.

**`--zoom` offers two steps, not a range, and the first call on a page reports what each one costs there.** It reported on *every* call until the arithmetic moved into the claim block: at 600–2,000 tokens of stderr apiece that was, measured over eight readings, the largest avoidable line item after the fixed contract. What still prints per call is what is about that call — a span narrower than one crop, and the ceiling warning at 4×. A ceiling alone left 1 and 3 legal and readers used them as places to hesitate; measured over one six-page batch, **236 crops were taken and not one was at the default 2×** — every call overrode it, 226 to 4× and 10 to 3×. Two of those pages were never finished: their readers spent 80 turns at two turns a crop (issue, then read the image) and had none left to write with. So the middle rungs are gone, and what replaces the prose is arithmetic from the page's own median line: at 2× one crop returns ~38% of a line and four fit a sheet; at 4×, ~19% and two. A whole line is 3 strips at 2× and 7 across two sheets at 4×.

**`--reason` is required, and it is required of a model rather than of a person.** Nothing about any single crop in that batch looked wasteful; the waste was only visible as a count, after the page had failed. A reason makes the sequence legible in `agents transcript` — where re-aiming a miss reads differently from asking the same question louder — and asks the caller to have a question before it has an image.

**`--zoom` is capped at 4 by the parser, not by prose.** At 300 dpi a character stands about 30 px, so at 4× every ink pixel is already a 4×4 block and there is no source detail left: what a higher number returns is the resampler's opinion, not the paper's. That was a rule in the pass doc for months and was broken anyway — `2-245` spent ten calls at 6× on a shape question, and the first reader dispatched under `queue`/`claim` went to 6× nine times and settled a laryngeal identity on one of them. A confident answer at a magnification carrying no more information than the one below it is worse than an unresolved one, because nothing downstream re-opens it. A doubt that survives 4× **is** the finding: put it in `note`.

**A span is widened, never obeyed literally, and that is deliberate.** A strip is a fixed `window` of source pixels and the sheet is padded to `--client-w` regardless, so a span narrower than one strip renders inside white space you have already paid for. It is therefore expanded symmetrically to fill the window — sliding rather than shrinking at a line edge — and then both edges snap outward to the nearest blank pixel column, bounded, so **no glyph is ever cut**. The rendered span, not the requested one, is what the label and filename record: two requests that widen onto the same region are one picture and must share one file.

This exists because clipping does not cost a bad image, it costs a *re-call*. `2-134` took ten zoom invocations, most of them the same doubt re-aimed after the previous span cut the word in half. Widening absorbs a few points of aiming error for free; it cannot absorb twenty, and a doubt that needs *locating* rather than resolving belongs at `ocr sheets`.

**`@P` names one point and is the form to reach for; `@LO-HI` names a range.** A range asks for two numbers about a word whose extent the caller cannot see yet, and the second number is the one that goes wrong: a span too narrow is widened to the window anyway, and a span off-centre misses and costs a re-call. `1-041`'s reader spent three crops framing one word — `23@45-65`, then `23@70-90`, then `23@60-75` — where `23@60` is one. A point asks only where the word *is*, which is the part a reader can actually see from a composite, and the window is a fixed width of source pixels regardless. A range narrower than one crop is reported back as such, with the figure it was widened to.

**The edges are exact, and that retires the guess entirely for the two commonest doubts.** A span is slid rather than shrunk at a line boundary, so `N@0` is the head of the line and `N@100` its tail *whatever the line's length* — no estimate, no re-aim. A footnote reference marker is `@100`; its opener at the foot of the page, and a folio set hard against the left margin, are `@0`. These are the positions the pass returns to on nearly every page, and until they were written down readers were arriving at them by trial: `1-039`'s folio took five crops, four of them margin-widened, on a line whose number sits at one end of a 62px box.

**`@LO-HI` names a percentage of the line's width, and it is where the saving at this rung is.** A doubt is about a mark, not a line, and a mark is a few percent of a full measure — `3-063`'s footnote openers sat in the first characters of their lines, so `42-43` rendered four strips apiece of which three bore on nothing, where `42-43@0-25` renders one each. Percentages, not pixels: the caller is reading a report, not measuring a raster, and a pixel span would demand a measurement nobody has taken. **One line may be named at several places and renders one crop each** — `1@0 1@100` is a line's two ends, one call. That was refused for a while on the ground that unioning two spans returns the whole-line hull, which is true of a union and was the wrong conclusion: two places are two pictures, nothing is merged, and three readers in one batch each typed exactly this and were told to pick one and come back. A whole-line request absorbs the places on that line, since it already contains them. `ocr sheets` refuses a span outright — it shows whole lines and has nowhere to honour one.

Each sheet is named for the lines it holds and the settings that drew them — `zoom2-26-27.png` is lines 26–27 at `--zoom 2`, `s` marks `--smooth`, and a line whose strips straddle two sheets takes a `-b` suffix. **Two selections over one page therefore cannot overwrite each other**, and an overlapping selection reuses the sheet it already agrees with. They could: sheets were numbered `-001` upward per call, so a second selection replaced the first's images while the first's returned index went on naming them — three parallel calls yielded one call's pictures and three reports of them. Finer overrides (`--window`, `--overlap`, `--client-w`, `--height`) are *not* in the name and do reuse it.

**A text with a glyph key gets it under every sheet** (`ocr key`), at the sheet's own scale and inside `--height`, which is why the capacity line counts it. At 2× that is the key's `default` sets, one row; at 4× nothing unless `--key` names a set, since each set is then a row to itself. The key is what made the 4× warning's "not a comparison" too broad: the rule is against comparing one unsettled glyph with another, and a ratified print of the letter is not one.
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

### ocr key
**Does** renders the text's glyph key, `config/glyph_key.json` — the cells `ocr zoom` hangs under its sheets, each cut from a ratified line — drafts included and marked; or, with `--ruler`, one ratified line with ticks in ALTO coordinates, to read a cell's `x` off.
**Reads** `config/glyph_key.json` (the text's, else its workspace's, whole), `gt/ocr/`, `scans/`.
**Writes** into `review/_key/` (derived) the key as `key2.png` or `key4.png`, or a ruler as `ruler-` plus the ref and line; or `--out`.
**Exit** 0; exit 2 for a missing or malformed key, an unknown `--set`, or a cell the ratified line does not bear out — the glyph absent from its gt text, the line missing, or `x` outside its box.

**A cell is an example only once the editor has ruled it.** Each carries `ruled`, the editor's approval of that crop as that letter; a cell without one is a draft, shown here marked and attached to no zoom sheet. The loader checks that the letter is on the ratified line, which it can; whether the crop holds *that* occurrence of it is what only a look at this render settles, and that look is the ruling. Cells are aligned on each line's baseline, measured off the whole line's ink, since a text-layer box's bottom is the font's and not the print's. **No `--all` and no ref**: the key is one per text.
```
--zoom {2,4}  display px per source px, as `ocr zoom` delivers [2]
--set ID      only this set; repeatable [every set]
--ruler REF N  gt line N of REF with ALTO-coordinate ticks, instead of the key
--out PATH    write elsewhere [review/_key/]
--root --json --toon --pager
```

### ocr blot [REF ...]
**Does** the page with every line box and figure zone painted out, so what remains is uncovered by construction. The visual counterpart to `gaps`. See `zones blot` for the other recipe.
**Reads** the `--store` store, `scans/`, `gt/fig/`; both `_ink_exempt.json` layers under `--exemptions`.
**Writes** `scans/w-blotted/` (derived), or `--out`.
**Exit** always 0; exit 2 for `--out` with more than one ref.
**Note** `--all` skips a page whose blot is already newer than its ALTO, and `--force` repaints it; naming a page always repaints it, since naming it is the request. **The mtime test is honest here in a way `zones blot`'s could not be**: this paints boxes read out of the ALTO, so an ALTO newer than the blot is exactly the change that matters — where a figure ALTO corrected after a `zones blot` leaves a raster whose staleness nothing can see, which is why that verb has no such test at all.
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

### ocr diff [REF ...]
**Does** a span-level diff of each proposal against a second witness, grouped by substitution class.
**Reads** the `--store` store, `review/PP-NNN/proposal.json`.
**Writes** nothing.
**Exit** 1 if any ref's source resolves to the ground truth that proposal produced — a comparison whose two witnesses are one file refuses rather than reporting a clean 40/40. Checked over every ref before the first table prints, so the refusal cannot arrive after pages of reassuring output.
**Note** **split out of `ocr review` 2026-08-21**, which had been returning a TOON table, a live editor and a written HTML file from one action with flags to tell them apart — a shape nothing else in this CLI has, and against the rule that the action names what it does to the thing. Measuring a proposal against a witness and adjudicating one are not the same verb. Two key sets, two tables, **pooled across refs** rather than printed as N `# ref`-separated pairs: a pooled table parses as one document and the separated form parsed as nothing. `--store mz` is the independent witness once a page has ground truth, which is why that is the default.
```
--spans   every span individually, not grouped by class
--all     every page with a proposal and no decision
--store {gt,mz}  which store to read [mz — the diff needs an independent
                 witness, and gt is the proposal's own once it is restored]
--root --json --toon --pager
```

### ocr review [REF ...]
**Does** adjudicate reading proposals in the browser.
**Reads** the `--store` store, `review/PP-NNN/proposal.json`, `scans/`.
**Writes** `review/PP-NNN/decision.json`; `review/PP-NNN/review.html` under `--html`.
**Exit** 0.
**Note** the **first action to take more than one ref**, for a reason the rest of the CLI has since caught up with: its cost is a human's attention rather than a process's. `--all` is the pending-adjudication queue — every page holding a proposal and no decision. One server runs over the whole batch, one page on screen at a time, reached by navigation — never several pages merged into one document, since a field belonging to a page other than the one you think you are keying is this pass's oldest failure. (`--issues` is the single, guarded exception; see below.) **Adjudicated-ness is read off the disk** (`decision.json` exists), never held in the process, so a reload, a second tab or a restart cannot contradict it; a re-run therefore resumes the batch rather than restarting it, and a page that already carried decisions shows done and stays reachable from the strip. `Done` advances to the next unadjudicated page and stops the server only on the last one. A single ref renders and behaves exactly as before — no strip, no navigation.

Each line carries a **`+ note` button** and, once asked for, a note field: the adjudicator's own record, saved into `decision.json` as `note` beside `text`. **Opt-in in both places** — a field on all 45 lines would be 45 empty boxes competing with the 45 that matter, and an empty `note` written on every line would make "which lines were remarked on" unfindable, the key existing being the only way anyone asks. Distinct from `proposal.json`'s `note`, which is the reader's account of its own work; these live in different files so a human ruling is never mistaken for a model's. A note is not an edit, so a page saved with only notes reports `0/N edited` and `restore` is a no-op on it.

**The entry boxes are set in Brill by default, and the type is a knob.** A review is an hour of comparing a crop against a box directly under it, so the face is an ergonomic parameter: the Memoirs are a Brill, and matching the entry to the printed face makes that comparison two renderings of one design rather than a translation between two. The fallback stays DejaVu Serif, which keeps its own argument — a single-storey `g` with a short descender, so a U+0323 under the bowl stays legible where a tighter face crowds it, which is the one thing Brill is worse at and worth knowing when a dot is the question. Nothing is fetched: the families are locally installed, and a remote webfont can substitute a face missing a glyph, which is the same failure as a box in a terminal — the text looks fine and is not what it says. `--font` is *prepended* to the fallbacks rather than replacing them, so an uninstalled name still renders.

**The three flags decide where a page starts; the page itself carries live steppers.** Size and box height move without a reload and persist per browser, because the right size for a face is something you find by looking at it beside a crop rather than by predicting it at a command line — and Brill runs small for its em, which is why a face change alone was not enough. `reset` returns to the values the server was started with, not to a constant, so it never quietly undoes a flag. `--box-lines` is a floor: the box still autogrows past it.

**`--issues` is the one mode that merges pages into one document, and it is a patch tool.** It takes a worklist — `PP-NNN:LINE issue text` per line, from a path or from stdin for `-`, `#` comments skipped — and serves every listed line on one page, each with its issue, its crop, and a read-only context line either side in reading order. It is a third way of naming a work-list and is refused alongside refs or `--all`. Three things hold it to the invariant it crosses. **It saves whole or not at all**: a payload short of the list is refused, so a half-filled form cannot leave some lines patched and the rest silently as they were. **Every listed line needs a ruling** — a note, not a text edit; the reading arrives pre-filled and most flagged lines will not need it changed, so what a flag actually owes is a verdict, and *that's fine* is a finding rather than a non-answer (two quick buttons fill the commonest two, and the text stays editable afterwards). **Each field carries the prior text the server sent it**, and a save whose prior no longer matches the store is refused naming both — which is what catches the incident the one-page-at-a-time rule exists for, a browser restoring textareas *by position* after a crash, where naming the ref in the payload does not, since a positional refill lands in fields whose server-rendered labels never moved. It **patches only**: a ref with no `decision.json` is refused at the command line rather than at the save, because merging a few edited lines over a proposal would write every *unlisted* line as though a human had read it — outside a `prose_stands` text, where `--doubts` (below) says why the list may come first. The write still goes through the ordinary decision path with the ref's whole line set, so `restore`'s "refuses on any missing line" stays true and `edited` is still computed against the proposal.

**Under a text's `prose_stands` the page's queue is what does not stand** (`restore`'s rule, below): each line listing a native form, carrying a `doubt`, or holding a letter outside the prose alphabet, badged with which, and alt-j / alt-k walk those. Prose that stands is shown dimmed without its crop and **is posted with nothing**, since `decision.json` records human acts alone. `overrule` makes a standing line one to decide, saved as the editor's from then on, and a decided line renders as decided. A page where every line stands has nothing to save, and restore takes it on its reading.

**The keyboard is the text's**, `config/keyboard.json` (the text's, else its workspace's, whole): `keys` binds what a key types in kbd mode (ctrl-space), `palette` the panel's buttons, each showing its key. The workspace's is *The Chukchee*'s Latin notation; the 1900 *Materials* holds a phonetic Cyrillic one with the pre-1918 letters and its notation's. A text with neither file refuses to render rather than borrowing a layout, and a bound glyph no button shows is refused.

**`--doubts` is the issue list a batch's readers already wrote**, and under `prose_stands` it runs *before* the page review rather than after it. Its issues are every `doubt`-class line of the named pages (`review.doubt_items`), each headed by the reader's note, so a doubt is ruled with its own question in front of it instead of being carried in memory through a page read in its natural flow (the editor, 2026-11-21). The patch-only refusal is lifted there, and where the text publishes its unreviewed reading (`readings_publish`): a decision under `prose_stands` holds only lines a human ruled on, so a file of the listed lines claims nothing about the rest. It is written **`partial`** (`review.is_partial`), which `adjudicated` reads as not finished, `--all` re-queues, and `restore` refuses, until the page review posts the page whole and the mark goes with that save. The doubt pass's rulings show in the page review as decided, notes open.

The header links to the **full page scan**, new tab — the crops say what a line sets and cannot say what is around it, which is what settling a speck or a dropped line needs. Served from `/scan/<ref>`, scoped to the session's refs like `/p/`; `--html` writes a relative path to `scans/` instead, since a browser will not follow `file://` from an http origin.
```
--html    write review.html per ref instead of serving  } mutually exclusive
--issues PATH  serve one document of flagged lines      }
               (`PP-NNN:LINE issue`, `-` for stdin) instead of a page at a time;
               patches only (but see prose_stands), each line needs a ruling,
               saves whole or not at all                }
--doubts  the --issues document, built from the named   }
          pages' `doubt` lines — the pass before the page go-over
--all     every page with a proposal and no decision, or only a partial one
--port N  this editor's door onto the shared server [8731]
--font NAME     entry-box family, prepended to the fallbacks [Brill]
--font-size PX  entry text size [24]
--box-lines N   lines a box holds before it grows — a floor, not a cap [1]
--store {gt,mz}  which store to read [mz — the bare diff needs an independent
                 witness, and gt is the proposal's own once it is restored]
--root --json --toon --pager
```

### ocr restore [REF ...]
**Does** writes adjudicated decisions into `gt/ocr/`, keeping the source geometry. Reports `mode=restoration` or `mode=revision`.
**Reads** `review/PP-NNN/decision.json`, the `--store` store, `gt/lines/`; under a text's `prose_stands`, `review/PP-NNN/proposal.json` and `config/keying.json` too.
**Writes** `gt/ocr/` under `--commit`, **in the order the page is read**: a `gt/` source's own, an `mz/` source's by geometry, as it was reviewed. Each `gt/lines/` correction, which `corrections` counts, becomes a line of the page and leaves `gt/lines/`; the keys of `review/PP-NNN/decision.json`, `proposal.json` and `gt/lines/_ink_exempt.json`'s `covered_by` move with their lines (`rekeyed`). A write that does not read back as adjudicated, in geometry, order or text, is refused and nothing is committed.
**Note** **a partial decision is refused** (`review.is_partial`, written by `ocr review --doubts`): it holds a doubt pass's lines, and the page has not been reviewed whole. `--all` skips it with that reason.
**Note** **a line in a `DiscardZone` is written empty and needs no decision**: the edition does not transcribe it, and the zone is the record of why. A decision giving one text is refused (exit 2), since either the zone or the text is wrong.
**Note** **under `prose_stands` in `project.json`, plain prose needs no decision.** That field is the editor's ruling, in words, that the text's prose may reach ground truth on a model's reading; only the 1900 *Materials* carries it. A proposal line stands when it lists no `native` form, carries no `doubt` note, and has only letters of the text's `prose_alphabet` (capital roman numerals excepted). Every other line still needs a decision, and a decision always overrides a standing line. `stood` lists the lines that went in on the reading. It is derived from the proposal and the rules on every run and stored nowhere, so `decision.json` stays a record of human acts alone. Under `--all`, a page with no decision is restored once every one of its lines stands, and its proposal's mtime is the one the skip test compares.
**Note** **each line's text goes to the store that line came from.** A page's lines are the ALTO's plus `gt/lines/`'s: the ALTO's own are matched by position, a correction by its `corr_` id, since the fragment is ordered by geometry and a box may have been nudged since. The correction moves into `gt/ocr/` and out of `gt/lines/` in one write, since two records of one line would be free to disagree. A correction with no decision is a partial restore exactly as an unadjudicated ALTO line is.
**Exit** 0 when it runs — `geometry_drift` and `text_mismatch` are reported, not gated. It **refuses** in these cases, none of them a judgement to weigh (exit 2 for named pages; under `--all` the page is listed under `refused`, the rest are written, and the exit is 1): print no line holds, on a page with no human decision at all (`ocr publish`'s note); no decisions at all; **any line without one**; **any decision without a line** — a key past the page's last index is text with no box, which the write loop and the correction join used to drop in silence, and which `proposal check` used to flag at the reader, whose remedy it never was; a line without exactly one `String`; an unlicensed mark in the adjudicated text (§2.6).

**A revision is a whole-page act, and the second refusal is why.** `decision.json` must cover every line, so there is no path that edits one word of a finished page: revising `gt/ocr/` means a `proposal.json` for the whole page, adjudicated, then `restore --force`. That is deliberate — a partial write is ground truth with invisible holes — but it means a page carrying ground truth and **no proposal** cannot enter the loop at all. `2-030` was in that state, adjudicated by the eScriptorium route before this pass existed, until it was read through in 2026-08; every page in `gt/ocr/` has a proposal now. The constraint stands whether or not anything is currently caught by it.
**Note** `mode` follows the store the caller named. `mz` (the default) is a `restoration`: the prediction's skeleton, `gt/ocr/` filled in from it — the ordinary case at the stage this verb runs, since a page reaches adjudication with a machine reading and no ground truth. `--store gt` is a `revision`: a finished page reading its own geometry and writing its own text back, and it needs `--force` besides. The mode used to be *discovered*, by resolving the `ocr/` view onto whichever real file it reached; it is stated now.

**`--all` is every page holding a `decision.json`, and it asks a sharper question than `--force` does.** Every page in `gt/ocr/` holds text, so the bare guard would refuse the whole store and a sweep that refuses everything is not a sweep. So it skips a page whose ground truth is **already newer than its decision** — that page has been restored since it was adjudicated and there is nothing to write — and restores the rest, carrying `force` on the adjudicator's behalf: the timestamps establish the same intent the flag does. `--force` under `--all` means the other half, *ignore the mtime test*, which is the same "do it anyway" the flag always meant. A skipped page is named in a `skipped` table, never silently. Deliberately not keyed on the *proposal*'s mtime: a proposal is a reading, not an adjudication, and re-authoring one licenses no write.

With more than one page named and `--commit`, **every page is checked before any page is written** — a dry pass runs the whole refusal set first, so an unadjudicated line on the fourth page cannot arrive with three pages of ground truth already replaced.

Two tables describe what the human did, and they are separate because a note is not an edit. `edits[]{line,proposal,decision}` is the text that changed; `notes[]{line,note}` is every line the adjudicator remarked on, **edited or not** — the commonest note sits on a line whose text nobody touched (`2-036`'s speck, ruled "ink smudge" and left empty), so a list keyed on `edited` showed it nowhere and the ruling appeared in no report about the page. Neither table gates, and the note never reaches the ALTO: `decision.json` is its record.
```
--store {gt,mz}  which store supplies the line geometry — mz is a restoration,
                 gt a revision [mz]
--all       every page holding a decision.json, skipping those whose ground
            truth is already newer than it
--force     overwrite a target that already holds text; every page does, so a revision needs it [off].
            Under --all it carries the same intent one step further: ignore the mtime skip too
--commit    actually write gt/ocr/ [off — previews the report]
--root --json --toon --pager
```

### ocr publish [REF ...]
**Does** lays a page's reading into `llm/ocr/` unreviewed, for `tei generate` to build at `#llm` (`harness/readings.py`). `restore`'s write and its mechanical refusals with the human taken out: the proposal supplies every line, and any decision made is laid over it.
**Reads** `project.json`'s `readings_publish`, `review/PP-NNN/proposal.json`, `review/PP-NNN/decision.json`, the `--store` store, `gt/lines/`, `scans/` and both `_ink_exempt.json` layers. **Writes** `llm/ocr/` under `--commit`. Never `gt/ocr/`, and no review file.
**Exit** 1 when the checked sample says `stop`, and nothing is written; 1 when any page is refused; 2 for a text without the ruling; 0 otherwise. Under `--all` a refused page is listed and the rest are written; with refs named, one refusal writes nothing.
**Note** **a page whose scan shows print no line holds is refused** (`lines.missing_print`), and so is one with no scan. A line missing from the machine's text is missing from the reading made of it, so nothing that compares the two can tell. The refusal gives each band's place; in `ocr edit` the editor draws the line's box or rules what the mark is. With every sixth line of the checked pages left out, it saw 99.6% of them on *The Chukchee* and 98.9% on the *Materials*. On the machine's own lines it holds 22 of 717 pages, 20 of them truly short of print, and 21 of 451, most for text whose box sits off its line (2026-12-26).
**Note** a page `gt/ocr/` holds is refused: it is built from ground truth. `ocr restore` removes a page's published reading when it writes the ground truth.
```
--all                 every page holding a proposal and no gt/ocr/ page
--store {gt,mz}       which store supplies the line geometry [mz]
--commit              write llm/ocr/; report otherwise
--root --json --toon --pager
```

### ocr triage [REF ...]
**Does** sorts each proposal line of a `readings_publish` text into `flagged` (a note, a class or a native form), `tier1` (inventory notation), `sample` (the random draw) or `plain` (published unseen), and says what the sample ruled on so far shows about the plain lines: `pass`, `stop` or `undecided`, on a 95% interval against the ruling's `max_error`.
**Reads** `project.json`, the proposals and decisions, `config/keying.json`. **Writes** —
**Exit** 1 on `stop`; 2 for a text without the ruling; 0 otherwise, `undecided` included.
**Note** `harness ocr triage --all --issues | harness ocr review --issues -` is the human's whole share of such a text. A ruled line leaves the list; the save is partial, so `ocr restore` still refuses the page until it is reviewed whole.
**Note** the draw is a hash of the text, page and line, so it is the same on every run, and raising `sample` keeps every line a smaller one drew.
```
--all     every page holding a proposal and no gt/ocr/ page
--issues  print the list alone, to pipe into `ocr review --issues -`
--root --json --toon --pager
```

### ocr corrections [REF ...]
**Does** aggregates the character-level `proposal.json` → `decision.json` corrections across every adjudicated page — what readers actually get wrong, ranked.
**Reads** every `review/*/` holding both files.
**Writes** —
**Exit** always 0 — measurement.
**Note** **an aggregate**: refs *scope* it and do not multiply it, so there is one report whether one page was named or forty, and `--all` is every page with both files. Its ref used to be a repeatable `--ref` flag, the one place in the CLI where naming a page was not a positional. It sits in this group rather than under `proposal` because it reads *both* files, and `review`/`restore` own the other one. `restore` computes this same diff per page (`edits`) and discards it, so the pass's own error profile was the one thing in the loop with no record.

Opcodes come from difflib over **NFD** text, so a dropped combining mark ranks as an insert of the mark itself rather than as a replacement of its whole word — which is what makes the ranking legible: 37 dropped dots-below across eight pages collapse to one row instead of scattering over 37 nothing can match. An edit of 12 characters or more on either side reports as `<Nch> -> <Mch>`, since a whole-line retype would otherwise mint a row nothing will ever match again.

**The store spans this project's own history, so an unscoped run is not an error profile.** The leading class — 117 `'`→`ˊ` — is two pages keyed before a bare apostrophe became its own unconditional error, and cannot recur in that form; `--since 2026-07-31` leaves `i`→`ɪ` as the only recurring class, four times on three pages, which is the live picture and matches what `docs/decisions.md` claims about the residual. A page whose `decision.json` carries no `saved_at` is **excluded under `--since` and named in `skipped_unstamped`** rather than dropped, since a missing verdict must not draw in the same column as a clean one.

**It undercounts by construction**: `proposal set`/`replace` overwrite the proposal in place, so a reader error a coordinator repaired *before* adjudication leaves no diff at all (`2-033`'s four bare `g` went that way). It measures what reached the adjudicator, never what the reader first wrote — and the earlier the loop catches a slip, the less of it appears here, which is the intended direction rather than a gap to close.
```
--all         every review/ page holding both files
--since T     only pages whose saved_at sorts at or after this: a duration back
              from now (30s, 5m, 2h, 1d, resolved in local time to match
              `saved_at`) or an ISO date. Unparseable is exit 2, never an empty
              report
--min N       drop changes seen fewer than N times [1]
--root --json --toon --pager
```

### ocr clean [REF ...]
**Does** removes a page's derived working files, leaving `proposal.json` and `decision.json` and the `page.png` link.
**Reads** `review/PP-NNN/`.
**Writes** deletes `crops/`, `sheets/`, `zoom/`, `numbered.png`, `review.html`.
**Exit** always 0.
**Note** no `--commit`, `--all` included: it removes only derived, regenerable output, which is the same reason `crops` writes without one. The verb that deletes an *authored* file is `zones delete`, and that one has no `--all` at all.
```
--all       every review/ page
--root --json --toon --pager
```

### ocr predict [REF ...]
**Does** a raster to text in one pass — baseline segmentation, then recognition — written as **bare lines**: one unlabelled block holding every line in geometric order, `blla`'s own regions discarded and nothing put in their place. `--all` sweeps every page that physically exists and is resumable: the worklist is read off `mz/ocr/`'s own provenance, and a page whose file already records **this recognizer** by sha is skipped without `--force`.
**Reads** `scans/w-figs-blotted/`, the two models, the split marks. A page with no blot is refused. **No zone store**: it reads none and needs none.
**Writes** `mz/ocr/` (derived). **Never `gt/ocr/`.** One `<String CONTENT>` per `TextLine`, the shape `gt/ocr/` has, since `restore` copies this store's skeleton into it.
**Exit** 1 when a page had no blot or could not be read, listed under `failures` with the error and the rest still read; 0 otherwise. A page already read, or ruled no text page, is not a failure.
**Note** the input is the blotted raster, as `zones predict`'s is, so artwork raises no baselines. Nothing is lost to it: the blot fills the *declared* figure box and not a pixel more — the pad was rejected precisely because body text sits hard against an inset figure on pages like `1-283` — so the type survives and only the pictures go. Captions go too and should: they live on their own block in `gt/fig/`. Every line `blla` finds is kept, because a hole in a page is invisible and junk is not; a line the zoning does not cover is `ocr gaps`' question, asked of the ink by containment.
**Note** **the zones used to be baked in.** This pass wrote the keyed zones as labelled ALTO regions, so a line "arrived knowing" whether it sat in a running title or a footnote; `restore` then copied that skeleton, labels included, into `gt/ocr/`. That was a stored copy of a fact whose home is `gt/zones/`, stale on the first re-cut — every consumer had already gone back to geometry for that reason, and `generate` says so in its own words. `harness ocr lines` still surfaces `zone`, derived by containment on every read; `tools/flatten_ocr.py` took the blocks out of every page written before the rule, and the page shape is one function, `recognize.flatten_page`, applied by this verb and by that script.
**Note** **`--all`'s skip is by sha, not by file.** "A file exists" made a store written by two different recognizers look finished; under this rule such a store *is* the non-empty worklist, and `--force` is what re-reads a page that is already current. The recognizer is found by its step label, since the flatten appended a rule step after it on every pre-rule page.
**Note** document order is geometric, and `proposal.json`/`decision.json` are keyed on it (`index`). A page **re-predicted** after the bare-lines rule may therefore renumber against an adjudication made before it — nothing in the store is affected, and a re-predict of an adjudicated page always carried this hazard; it is named here rather than guarded.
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

### ocr import [REF ...]
**Does** carries the master PDF's own OCR text layer into `mz/ocr/`, for a text whose PDFs carry a usable one, in `ocr predict`'s page shape: one bare block, lines in geometric order, one `<String CONTENT>` per `TextLine`. The layer's fragments are rebuilt into **rows by rule** — fragments whose vertical centres lie within `textlayer.ROW_OVERLAP` of each other's height and whose extents do not overlap are one row — and boxes are the layer's points, less the master's placement origin, times `dpi / 72`. A rotated page is refused. `--all` skips a page ruled exempt; a named ref is imported regardless.
**Reads** `pdfs/` (the part's PDF, page = scan index), the master's placement on that page, `project.json`'s `dpi`, and `scans/` for the alignment.
**Writes** `mz/ocr/` (derived). **Never `gt/ocr/`.** A page already in the store, from either verb, is kept unless `--force`.
**Exit** 1 when a page was refused (no master, a rotated page, no PDF for its part), listed under `refused` and the rest still imported; 0 otherwise. A page already in the store is a skip.
**Note** **`kind: model`, and the PDF is the model.** The glyphs were inferred from a raster by the digitizer's OCR; this verb only carries them. So the file names the PDF as the model, by path and sha256, and the layer's own producer string in `in.text_layer_producer`. Nothing here ranks above a guess: the page reaches `gt/ocr/` through `ocr review` and `ocr restore` like any other.
**Note** **the boxes are font metrics, not ink.** The layer is set in `GlyphLessFont`, so a box is the engine's word box stretched to a nominal size. A consistently tall or short box is harmless, since zones and the generator place a line by its vertical centre; an offset one is not. Overlay a sample with `ocr sheets` before importing a whole text.
**Note** **the boxes are moved vertically onto the scan's ink** (`textlayer.align`), because the layer's own drift against the raster runs to ±100 px by a page's foot on the 1900 *Materials*, though the master is placed exactly. Each full row votes how far its baseline sits from the nearest ink baseline; a line down the page is fitted through the votes, less the font metric's own 25 px drop; and each block of rows between gaps takes that drift, none, or a shift of its own, whichever lands most of its rows on their own line (ink starting and ending where their boxes do), since the layer places some blocks, footnotes most often, apart from the body. Only y moves: text, x and line indices are unchanged. A page whose fit is loose, or whose raster is not the master's size or missing, keeps the layer's geometry. The fit is recorded in `in.align`. Over the 451 text pages, rows sitting on another line's ink fell from 770 to 161.
```
--all      every page in scans/ not ruled exempt
--force    re-import over a page already in mz/ocr/, whatever produced it [off]
--root --json --toon --pager
```

### ocr pair [REF ...]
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

### ocr witness REF [REF ...]
**Does** sets the master's lines (`mz/ocr/`) beside the paired witness page's, aligned by text (`witness.align`, a monotone alignment at `LINE_MIN`), each marked `same`, `spacing` (equal but for spaces — the layers disagree on space before punctuation far more than on a letter), `differ` or `alone`, with `native`: the tokens either copy reads as Tier-1 under the text's keying rules. `b_only` are witness lines with no master match.
**Reads** `mz/ocr/`, `data/witness-b.json`, the witness's PDF, `config/keying.json`.
**Writes** —
**Exit** 0; 2 for a page not paired (unpaired, ambiguous or empty in the receipt) or with no master reading.
**Note** **one engine read both copies**, so `same` lets a line of Russian prose stand and never settles a native form: on `1-022` both read `Ајңанват` where the print sets `Ајңаѝва́т`. The native forms go to the editor by rule.
**Note** **a line in a `DiscardZone` is no line of the page's reading** — the Chukchi stream, which is not transcribed. It is aligned with the rest and then left out, with the other copy's reading of it, so its index is absent from `lines` and the proposal; `discarded` counts them. A witness row the master has no row for cannot be tied to a zone, and still shows in `b_only`.
**Note** **a word broken across a line end is a candidate whole**, on the line it starts on and beside its halves (`detectors.joined_words` rejoins it, hyphen kept): a lookup of `А́й-` and of `ђынто` finds neither (1-322 l11–12).
```
--witness ID   the witness's id in project.json (required)
--differ       only lines the copies disagree on or that carry a native form [off]
--root --json --toon --pager
```

### proposal marks REF [REF ...]
**Does** asks whether a batch's character distribution is plausible, before a human opens it — three arms over the Tier-1 tokens of each page's proposal, plus a fourth that runs over *every* token because the other three cannot see outside their own population.
**Reads** `review/PP-NNN/proposal.json` (or `decision.json` under `--decisions`), `gt/ocr/` for the prior, `config/marks.json`.
**Writes** —
**Exit** always 0 — measurement. An outlier is a page to re-read, never a page to correct by ratio. Refuses (exit 2) only when a named ref has no source file.
**Note** takes several refs, like `ocr review`, and "batch" means only that — the refs you pass. Most pages of this book carry a handful of Tier-1 terms, so a coordinator hands it every ref of a pass at once and gets a sample worth holding against the corpus. `dispatch.md` used to prescribe eyeballing `lexicon marks` here; this is that comparison computed, and `lexicon marks` could not do it — corpus-wide only, and grouped by base letter, so it cannot express `ɪ`/`i`, which is not a mark on a base.

**Note** **`traps[]{ref,line,token,candidate,seen,refs}` is the fourth arm and the only one that does not select Tier-1 tokens first.** The other three judge a population; this asks who left it. A form keyed with a glyph *outside* the inventory carries no inventory member, so it is never selected, so the page reports `tokens: 0, types: 0` and every other arm goes quiet on a wholly wrong reading — indistinguishable from honest English prose. So this one walks every token, folds the text's `tier1_traps` (`config/keying.json`) (`’ ‘ ' ´ ʼ ʻ` → U+02CA, `·` → U+02D9, `ı` → U+026A, `– ‐` → U+002D), and reports where the folded form is one the store already holds. It needs no knowledge of the notation, only of what has been ratified. **Not leave-one-out**, unlike every other arm here: it asks whether the corpus knows the word, so a sibling page in the same batch is a good witness — `3-199`'s `Ke’rek` is answerable by `3-178` keying it correctly an hour earlier. Matching is casefolded on both sides, a name being sentence-initial on one page and medial on another. A folded form the store has never seen is **not** reported: this is a lookup, not a reading, and inventing a candidate nobody witnessed is the failure the whole module exists against.
**The other three arms are not equally strong.** `rare[]{ref,form,count,lines,position,corpus_pct,corpus_n,spec,expected,confusable,ending}` lists every occurrence of a form whose confusable the corpus almost never sets — bare `g` at 6.1% of Tier-1 `g`, 8 occurrences on 4 pages. Deterministic, no statistics. **One row per (ref, form) carrying a count**, because a keyer repeats a slip along a page (13 dropped dots on `2-040`, 14 on `3-004`, then a tail of 1–3): four bare `g` on a page is one finding of weight four, not four independent hits. Which contrasts can reach this arm is **derived from the prior at run time**, not declared — plain `i` at ~34% of its axis never qualifies and does not need to.

`conflict[]{fold,form,source,ref,lines,count,in_batch}` finds one word spelled two ways. Fold collapses every contrast axis then casefolds; a bucket whose **casefolded** spellings differ is a hit. That suppresses `äˊmmê`/`Äˊmmê` while catching `Iᵋplɪˊlɪ`/`ɪᵋplɪˊlɪ`, because `casefold("I")` is `"i"` but `casefold("ɪ")` is `"ɪ"` — U+026A has no case mapping. Scoped to folds the batch touches: the store carries standing `i`/`ɪ` inconsistencies of its own and re-reporting them every run would bury the batch's news. `in_batch` separates the batch disagreeing with itself from the batch disagreeing with ground truth.

**One row per (fold, form, page), carrying `lines`** — so two rows sharing a fold *are* the conflict, and each says where to go. The row used to be one per fold with the spellings packed into `batch_forms`/`store_forms` and no line numbers at all, which told an adjudicator a word was keyed two ways and left them to grep for it. `source` is `batch` or `store`; a `store` row has no `lines`, because the prior is `(ref, token)` off the ALTO and carries no line — look it up with `harness ocr lines`, and none is invented. `proposal check` still raises **one issue per fold**, since a word keyed two ways is one fault however many places it surfaces.

**No exemption applies here.** A conflict in a proposal is a *reader's* disagreement and `proposal.json` is the record of what they wrote — never rewritten after adjudication, because `edited` is computed against it. Silencing one would delete the measurement. `rulings/as_printed` rules on ground truth and is read only by `lexicon conflicts`.

`ratio[]{scope,contrast,position,types,expected_pct,prior_pct,gt_min_pct,gt_max_pct,band_n,outside}` points and never decides. **Types, not tokens** — the marks are lexical, not independent, and a per-character binomial flags 19 page-base cells over 29 already-adjudicated pages (`2-036`'s 10% `ɪ`-share is `Pehiˊttin` ×4). `outside` is a rank against the band, never a p-value.

**`scope: ALL` is the refs you passed, pooled — nothing more**, and it is emitted only when you passed more than one. Most pages of this book carry a handful of Tier-1 terms, so one page is rarely a sample worth a verdict; pooling a coordinator's returned jobs gives a body of native text large enough to hold against the ground-truth corpus. Over a single ref it would restate that ref's own row, so it is absent, and that ref's rows are shown however thin they are — a table that is silently empty says nothing and looks clean.

**Read the per-ref rows against `ALL`, and `ALL` against `prior_pct`.** They answer different questions. One job adrift while the others sit on the prior is that reader, on that page. *Every* job leaning the same way, so that `ALL` itself parts from the prior, is **systemic** — the prompt or the keying spec, not anyone's reading. That second finding is the one nothing else in the loop can see, and it is why the pooled row exists.

The band is the **per-page** spread over ground-truth pages clearing `--min-types`, and it is a fixed property of the store: it does not move with how many refs you passed. It is the right reference for a per-ref row and a conservative one for `ALL`, since a pooled share is a weighted mean of its members and varies less than any of them — `ALL` outside it is a strong signal, not a marginal one. `band_n` says how many pages it came from, which is not always many: the `g` axis clears `min_types` on 6 pages of the store. A band of fewer than two is no band, and `outside` reads `?` — as it does under `--min-types`, and never blank, since an uncomputed verdict must not draw in the same column as a computed one.

`prior_pct` is the whole prior pooled, by the same type-level rule as `expected_pct` so the two columns are in one unit. `rare`'s `corpus_pct` is deliberately *occurrence*-level: "how often does the corpus set a bare `g`" is a different question, and 6.1% is the figure `keying_spec.md` §5.1 publishes.

**`position` is why the small caps are split into two contrasts each.** Word-medially an ASCII cap is essentially never right — 2 in the store against 509 medial small caps — and `detectors.MEDIAL_CAPS` already says so with a sharper claim than a share could. Word-initially both are ordinary: 63 ASCII caps (`Alaˊyon`, `Ilhiˊnin`) against 55 small caps (`ɪnp-luˊwleñ-yiˊᵋlhɪn`, `ᴇnmɪtaˊhɪn`), and frequency is the only handle. So `smallcap-i` (lowercase) counts everywhere and `smallcap-I` (uppercase) counts word-initial only.

**`ending` scopes a contrast to the letter before a word's last letters**, for a pair no mark separates. The 1900 *Materials*' `ђ` and `ӄ` are two letters, and only the ending carries a prior: `-ђын` 80 against `-ӄын` 0, the diminutive `-ӄај` 18 against `-ђај` 0 (2026-11-16), while word-initially both are ordinary. A contrast with `"ending": ["ын"]` counts a site only where, marks aside, one of the listed strings follows it and then the word ends (the token's end, a hyphen, or the `’` before a Russian case ending); `"prefix"` narrows that to words opening with one of its strings (`-ӄін` only after `ны-`/`ні-`/`не-`), and needs an `ending`. An ending-scoped contrast is left out of `conflict`'s fold, which collapses an axis everywhere in the word. The `rare` row then names the ending, and the advisory asks for the letter to be read rather than for a dropped mark.

**A hyphen inside a Tier-1 token does not make the next element word-initial**, and reading it that way is how `Hɪtoˊ-Lap` passed twice: the element-initial position sent it to `smallcap-l`, whose prior is 7 ASCII `L` against 0 `ʟ` and so endorsed the capital. `detectors.medial_cap_positions` is the one definition of the rule, gated on the token carrying an inventory glyph so that English compounds (`Baffin-Land`, `Chukchee-Eskimo`) stay word-initial as they should.

**The prior is leave-one-out, and it stopped being density-selected**; `prior_note` says the second half in every report. Leave-one-out unconditionally: after `restore` a page's ground truth *is* the adjudicated descendant of its own proposal, so a prior containing the page under test compares a proposal against its own output — the two-witnesses-that-are-one failure in a fourth place. On density, this line used to say `gt/ocr/`'s pages were chosen for Tier-1 density (median 13 types, range 2–56) and that the prior was therefore about dense pages rather than a population estimate. That was true of 29 pages; the store now holds **476 with a median of 3 types**, and the maximum has not moved (range 1–56) because the densest pages were already in. It leans dense at the top and is otherwise the ordinary body of the book, so the caveat is now much weaker than it was — and the `ratio` arm is silent on the majority of pages rather than a quarter of them, which is why a batch and not a page is the pooling unit.

**A page whose reading degraded to ASCII contributes no tokens and every arm goes silent on it**, which is why `pages[]{ref,source,tokens,types}` carries one row per ref whether or not anything was found. `types: 0` beside a page whose zones promise Tier-1 content is itself the finding.
**`--all` says less than a batch does**, which is the one place in this CLI where the corpus form is the *weaker* reading. The prior is leave-one-out over `gt/ocr/`, so pooling every proposal in the repo drives the sample towards its own prior and the `ratio` arm goes quiet. It is there for the `rare` and `conflict` arms, which are deterministic and gain from breadth.
```
--all            every review/ page with a proposal
--decisions      read decision.json instead of proposal.json — the last state
                 before restore writes [off]
--min-types N    types a scope needs before ratio judges it [config/marks.json]
--rare-max PCT   a confusable at or below this share of its axis is rare enough
                 to list every occurrence [config/marks.json]
--root --json --toon --pager
```

### proposal check [REF ...]
**Does** cross-checks `resolved` against the codepoints `text` actually contains; flags a straight apostrophe, a dot-prone bare suffix, a note whose `class` is outside the closed set (doubt/semantic/print/draft/layout/artifact) or absent, a line ending in sentence punctuation the draft does not end in, a note naming a lexicon key the line then types by hand, and — via `marks` — a rare form or a word spelled two ways against the store.
**Reads** `review/PP-NNN/proposal.json`, plus `gt/ocr/` and `config/marks.json` for the two corpus arms, the lexicon index where a note could name a key, and **`mz/ocr/` by name** for the draft the punctuation arm compares against — the recognizer's reading is the second witness and can never be the proposal's own output. It used to read the `ocr/` view, which on every restored page was this proposal's own adjudicated text, so the arm compared a reading with itself and went quiet: the shape `ocr diff` refuses outright.
**Note** **the named-key arm tests the expansion against the line, not whether a key was mentioned.** It fires only where the proposal itself wrote the key — a brace in a `note`, where braces do nothing, or a bare key beside the word — *and* `text` already holds exactly what that key expands to. So a reader that read its page against the corpus and kept what it saw is silent by construction: `3-085`'s `Eiñeˊwg̣i` against a ratified `Eiñewg̣i`, `3-092`'s capital `Tatk-Omruˊwg̣ê`, `3-103`'s `Mɪˊs˙qän` against `Mɪˊs˙qᴀn` all expand to something the line does not contain. The general form of this arm — every hand-typed form a lookup could have supplied — is deliberately absent: it would fire on ordinary reading on nearly every Tier-1 line, and its only reading would be "use a handle here", which is pressure off the raster. Measured over chapter XX's twenty-seven pages, the narrow arm found eight, on five pages. Advisory, because a handle is a saving and not a reading.
**Note** **a word the corpus did not supply is held against it, both advisories.** One spelled `{?key}` that the book already has is told `{key}`; one with the letters of a form the book has under other marks (`Kavraˊlit`, `Kavraˊlɪt`), typed or spelled, is reported once a page with that form's key. Leave-one-out like the arms beside it.
**Note** **a line's `native` list is checked twice, both advisories.** A listed form its `text` does not set is a reading that says two things. And a listed form that is not a ratified spelling but differs from one only by an accent or within the text's confusion classes (`config/handle.json` `reduce`: the hooks, the forked `d`, the tall and barred `l`, the shapes Latin and Cyrillic share) is reported with the ratified spelling and its pages, leave-one-out over the batch. It never decides: the scan settles it, and a reading that keeps its spelling takes a `doubt`. A text whose key table declares no `reduce` (*The Chukchee*) gets the first check only.
**Note** **a line index the store does not have is `restore`'s refusal, not this check's finding.** A proposal is keyed by the ALTO's indices and `restore` joins on them, so a key naming no `TextLine` is text with no box to land in. This used to flag it at the reader, whose remedy it never was — "that is upstream human action and not yours to correct" — while `restore` dropped the key in silence. The join is `restore`'s, so both halves of it refuse there now. A top-level `segmenter_missed` block — the retired field that used to carry this inside the proposal — is still a defect here; an empty one `proposal fix` strips silently, a non-empty one a human must disposition. This cannot see the neighbouring fault, a stray reading appended to a *real* line's text (`1-037`'s folio); that one is the reader contract's.
**Writes** —
**Exit** 1 on a **defect**, on any ref — one dirty page fails the batch, which is the contract a gate must have or a batch would launder a failure. Never on an advisory alone, unless `--strict`.
**Note** **the exit code is also printed, as a closing `verdict` section** — `exit` and a `means` line naming why it is what it is. A groundtruth-reader is refused shell operators, so `$?` is a fact about its own work it cannot obtain, and it was spending turns on `proposal check REF; echo "EXIT: $?"` to get it — four such reaches across three readers in the `1-064`–`1-069` batch, a turn apiece against a budget of eighty. Relaxing the operator rule to admit one idiom would buy back one fact and give up the property that makes the surface auditable; printing the fact costs a row. And `means` carries what `$?` cannot: **the two exit-0 cases are not the same result** — nothing found, versus advisories found and deliberately not gated on — and only the second leaves the reader work to do, in the line's `note`. `corpus normalize` closes the same way, for the same reason and the same readers.
**Note** the corpus arms are `proposal marks`'s two **deterministic** ones, run over the single page so a reader catches its own slip before writing its report. `ratio` is deliberately not among them: one page is a poor sample and it is the arm that cannot decide, so folding it into a per-page gate would assert exactly what `marks` refuses to. A repeated form is one issue naming its other lines, not one issue per occurrence — a keyer's single habit is one fault. The prior is leave-one-out here too, so a revision is not checked against its own descendant. Where `config/marks.json` is absent (a fresh clone), the arms are skipped and the rest still runs.

**Overlap with the suffix check is wanted, not deduplicated**: a bare `-gɪn` yields both a `bare suffix` and a `rare form` issue on the same line. They reach one defect from different directions — a measured shape and a corpus share — and a second witness this cheap is what the governing principle asks for.

**Two severities, and only one of them gates.** A **defect** claims something *is* wrong and is the reader's to fix: `resolved` naming codepoints the text lacks, notation with no `resolved` at all, a straight apostrophe, an unpaired footnote marker, a note class outside the closed set or asserting nothing, an added line-final comma. **A running head's reference keyed with a space**, `II, 134` for the printed `II,134.`, is a defect on any line whose zone is a folio zone: the reader keys the head from the copies, which space it, because `ocr zoom` refuses the head. Counted 2026-12-08 on the 1900 *Materials*: 13 of 333 restored heads keyed spaced and 16 more in two batches, every one tight in print; *The Chukchee* sets none. **An unpaired marker gates only until the page's `footnotes` key says why** (a seam, a compositor's slip): the reason is everything a reader can do about a pairing the print broke, so it drops to an advisory carrying it. A bare ASCII digit opening a note stays a defect whatever the key says, since that is the keying and its remedy is the superscript. **The line-final comma likewise gates only while the line says nothing about it** and drops to an advisory once the line carries a `note`: eleven instances across 93 proposals were on no page and in no draft, but a comma the recognizer genuinely dropped is a real correction, so the reader discharges it by looking and then either deleting the mark or saying what it saw. An **advisory** is measurement — a corpus share saying "go look": a rare form, a dot-prone bare suffix, a word spelled two ways. **A note with no class is the one advisory that is not measurement**, and it is an advisory anyway: the class only picks the badge, while the part that fixes the failure it exists for — a noted line is never dimmed in review, the way a Tier-1 line never was — happens without it. Gating there would make an observation the reader cannot confidently classify cost the note itself, and the reader who resolves that by writing nothing has been made worse by the check. The rule is that **a gate must be satisfiable by the actor it gates**, and an advisory is not: a rare-but-correct form cannot be made common, and the second witness in a spelling conflict is another page, which the firewall forbids a reader to open. It gated anyway until the severity split, and eight of eighteen failing proposals failed on advisories alone — so `check` exiting 1 stopped distinguishing a mistyped mark from a rare surname, and the reading brief had been rewritten to teach readers that exit 1 is sometimes fine. An advisory still prints, at the same volume, in the same table; it just stops claiming to be a gate. `--strict` gates on both, for a sweep meant to chase every prompt.

**Every issue is one record shape — `line, issue, severity, token, context, detail` — whatever detector raised it** (`proposal_check.ISSUE_FIELDS`, and the `issue()` constructor is the only way one is built). `line` is `-` for a page-level finding; `token` is the flagged string where there is one; `context` is where it sits on the line; `detail` carries anything else as text, including the codepoint sets both `resolved` arms report and the footnote arm's `explained:` note. The six detectors each used to name their own fields, which made the list ragged, and a ragged list of records is not a table — TOON silently degrades it to the nested form, so a corpus sweep printed 265 findings as 51 KB of indented blocks and pooling two refs tripped the emitter's list guard. **No field holds a list.**
```
--all        every review/ page with a proposal
--path FILE  proposal file, one ref only [review/PP-NNN/proposal.json]
--strict     gate on advisories too — for a sweep meant to chase every prompt,
             not for a page pass, where a rare form that is simply rare would
             make the gate unpassable [off]
--root --json --toon --pager
```

### proposal fix [REF ...]
**Does** expands every `{key}` in a `text` or `native` field to the ratified form and every `{?key}` to the form it spells, recording a `text` as typed in `as_typed`; then applies the one unambiguous correction — a single mark `resolved` names that `text` lacks, swapped for the single mark `text` has that `resolved` lacks.
**Reads** the proposal, and `gt/ocr/` + `config/marks.json` when a line carries a handle.
**Writes** the proposal, in place — keeping one `.prev` and journalling both sides of every edit to `proposal.jsonl`.
**Exit** always 0; raises on a handle that does not resolve, and writes nothing.
**Note** nothing to clobber under `--all`: it repairs only what is already wrong, so a page with nothing to fix is untouched.
**Note** **the expansion is here because this is the path a reader takes.** It lived only in `proposal set` for as long as the handle existed, and over one measured day of 63 readers it fired zero times — they author `proposal.json` with `Write` (63 whole-file writes against 16 `proposal set` calls, all of those later edits), so a handle typed per the contract would have reached the store as a literal brace. Four readers looked a form up, were handed its key, and retyped the glyphs by hand — the act the handle replaces, and the one that produced three `ᴇ` U+1D07 → `ᴀ` U+1D00 slips on a single name across three pages that day. `fix` runs on every page and already writes, so this costs no new step.
**Note** expansion runs **before** the mark swap: the swap reconciles `text` against `resolved`, and a line still holding a brace would be reconciling a handle against a codepoint list.
**Note** **nothing half-expands**, same rule as `proposal set` and `ocr restore` — one unresolvable handle refuses the whole page, because `fix` writes and a half-expanded page reaches the adjudicator looking finished.
```
--all        every review/ page with a proposal
--path FILE  proposal file, one ref only [review/PP-NNN/proposal.json]
--root --json --toon --pager
```

### proposal codepoints [REF ...] [LINE]
**Does** names every non-ASCII character in a line's field, or in every line of the page, and every ASCII letter inside a word that holds a letter of another script: the tall l and w the 1900 *Materials* key Latin inside Cyrillic words, and a Latin lookalike slipped into a Russian one (`Tоже`). A word wholly in Latin script, *The Chukchee*'s notation included, is listed as before.
**Reads** the proposal.
**Writes** —
**Exit** always 0.
**Note** **`LINE` is a trailing bare number, and the plural refs stay.** This was a `--line` flag on the argument that a variadic positional cannot tell an index from another ref — which is not true here: a ref is `PP-NNN`, a bare number is refused as one corpus-wide with its own message, and the two token shapes are therefore disjoint. The flag cost more than it bought, because `set` and `replace` take their `LINE` positionally and a reader reaches for all three in the same breath; one of them did, guessed the positional, and lost two turns to a usage error. Omitting `LINE` names every line, which is the more useful default besides — asking what a proposal actually contains rather than confirming one line at a time.
```
--all        every review/ page with a proposal
--field {text,resolved,note,class,native}  which field [text]. `native` the line's native forms, space separated; `class` takes the
                              closed note vocabulary — doubt, semantic, print,
                              draft, layout, artifact — and a value outside it
                              is exit 2 at the write
--path FILE                   proposal file, one ref only [review/PP-NNN/proposal.json]
--root --json --toon --pager
```

### proposal set REF [LINE]
**Does** sets one line's field, or many lines' in one write when `LINE` is omitted. NFD-normalized on write, and in a `text` or `native` value `{key}` is expanded to the ratified form `lexicon lookup` names, and `{?key}` to the form it spells in the key alphabet (keying_spec §2.15), known or new. Characters typed outright are taken as they are.
**Reads** the proposal, `gt/ocr/` when a value carries a handle, and stdin when `--value`/`--values` is absent.
**Writes** the proposal, in place — keeping one `.prev` and journalling both sides of every edit to `proposal.jsonl`.
**Exit** 0; 2 if a handle does not resolve or a `{?key}` spells nothing.
**Note** **a handle is expanded here, on write, and that is the whole reason the field exists.** `text` gets the ratified glyphs and `as_typed` keeps the line as the reader wrote it, so the proposal and the decision go on comparing like with like. Expanding when the review server *serves* the line would do the same job for the adjudicator's eye and wreck the measurement behind it: every handled line would differ from what it is measured against, `save_decisions` would record a human edit nobody made, and `ocr corrections` would grow classes the tooling manufactured — `'` → `ˊ` and `^` → U+030C among them, which is not merely noise but noise shaped like the corpus's real error classes.
**Note** **nothing half-expands, and a bulk write dry-runs every line before writing any.** One unresolvable handle refuses the whole call: a partly-expanded line records neither what was read nor what was meant, and a partly-authored page cannot be told from a finished one. Same rule as `ocr restore` across refs.
**Note** `as_typed` is **cleared** when a handled line is later keyed by hand, because a provenance record that outlives its provenance is worse than none — the review UI would badge a hand-read line as a corpus match for good. A `{?key}` is kept in it and never badged: the reader spelled it, and the corpus supplied nothing. A note may mention a handle without meaning it.
**Note** **the bulk form is a budget fix, not a convenience.** A reader issues a command and reads its result as two separate turns, so a single-line write costs two of `maxTurns: 80`. `1-101` — a two-column numbered list of native names, nearly every line wanting Tier-1 keying — spent 23 `set`, 3 `replace` and 14 `Edit` calls over 21 distinct lines, hit the cap exactly, and was cut off mid-correction. One line was touched twice, so it was not thrash: forty corrections arriving one per turn on a page needing forty corrections. The class of page this fails on is the vocabulary list, which is the densest Tier-1 material in the book. It reports `changed` and `unchanged` per line, because re-sending a whole page most of which was already right is the ordinary use and a bulk write that says only "ok" cannot be checked.
**Note** **`--values` exists beside stdin because the reader cannot reach stdin.** Its guard refuses any unquoted operator, so `<` and `|` are both unavailable inside a reading pass. Same pairing as `--value` and stdin on the singular form, at a different scale.
**Note** **an empty value removes the field, for every field but `text`.** An empty `text` is a blank line, which is a reading; an empty `class`, `note`, `native` or `resolved` asserts nothing. `""` was written as is before, and for `class` refused as outside the vocabulary, so a class could not be withdrawn and a note moved to another line left its class behind.
```
--field {text,resolved,note,class,native}  which field [text]. `native` the line's native forms, space separated; `class` takes the
                              closed note vocabulary — doubt, semantic, print,
                              draft, layout, artifact — and a value outside it
                              is exit 2 at the write
--value TEXT                  the replacement; omit to read stdin [stdin]
--values TEXT                 a {"line": "text"} object, used instead of LINE [stdin]
--path FILE                   proposal file [review/PP-NNN/proposal.json]
--root --json --toon --pager
```

### proposal replace REF LINE
**Does** replaces occurrences of `--old` with `--new` in one line's field — the surgical alternative to `set`, which retypes the whole field. `--new` takes `{key}` and `{?key}` as `set` does, and the line's `as_typed` takes the same edit; a keyed word it reaches into is written out there, being no longer what its key says.
**Reads** the proposal, and `gt/ocr/` when `--new` carries a handle.
**Writes** the proposal, in place — keeping one `.prev` and journalling both sides of every edit to `proposal.jsonl`.
**Exit** always 0.
```
--old TEXT   text to find [required]
--new TEXT   text to substitute [required]
--field {text,resolved,note,class,native}  which field [text]. `native` the line's native forms, space separated; `class` takes the
                              closed note vocabulary — doubt, semantic, print,
                              draft, layout, artifact — and a value outside it
                              is exit 2 at the write
--which SPEC all | first | last | an occurrence number (3) | an inclusive range (2:4), 1-based [all]
--path FILE  proposal file [review/PP-NNN/proposal.json]
--root --json --toon --pager
```

### proposal shift REF FIRST LAST
**Does** moves the entries of lines `FIRST`..`LAST` one box, each whole — `text`, `class`, `note`, `native`, `resolved`, `as_typed` — for a block the text layer set a whole line off its print. `--move down` is a run set a line high: each entry moves to the next box, `LAST`'s into `--into`, and `FIRST` is left with an empty `text`. `--move up` is a run set a line low: each moves to the box before, `FIRST`'s into `--into`, and `LAST` is left empty. The page's `decision.json`, if there is one, moves by the same map.
**Reads** the proposal, the decision beside it, the page's lines (`mz/ocr/` and `gt/lines/`).
**Writes** the proposal and the decision, in place — each keeping one `.prev` and journalling the map to its `.jsonl`.
**Exit** 0; 2 when `--into` lies inside the run, names no line on the page, or already holds text, or the run is not at least two lines — every check before either file is written.
**Note** **the shape.** One box of the run lies on blank paper or a rule, and one printed line has no box: `ocr gaps` reports it as a full-width band in the text column. Draw that box in `ocr edit` first; it is appended after the page's last index, and that index is `--into`. `1-432` and `1-342` had it; a sweep of the 100 unread pages on 2026-12-01 found three more (`1-361`, `1-363`, `1-423`). A block set only *half* a line high is not this shape and needs no shift: each box still straddles its own line, so its text is already its own, and the half-line left beside it is ruled covered by that box (`1-387`'s footnotes).
**Note** **why not `set`.** A text written through `set` is a new reading, so it drops `as_typed` — rightly — and a field-by-field move leaves every `note` and `class` on the line its text left. `1-342` was moved that way and lost one record and stranded five notes; this moves entries, so nothing is re-read and nothing stays behind. The vacated box carries no class or note: what it is, and why, is said with `set`.
**Note** **the decision moves because an adjudication belongs to its text.** Left in place, the editor's ruling on a line is restored onto its neighbour, which is a mispairing no gate catches — the texts are both real.
```
--into N           the drawn box's index, which takes the text leaving the run (required)
--move {down,up}   which way each text moves (required)
--path FILE        proposal file [review/PP-NNN/proposal.json]; the decision is read beside it
--root --json --toon --pager
```

---

## leaf

What is on each leaf, before anything is read: its kind, its pictures and its captions, off the scan by `leaf-reader` agents (`harness/leaves.py`). It runs **first**, since `ocr predict` and `zones predict` read a raster with these boxes painted out. Dispatch is `.claude/skills/read-leaves/`.

### leaf queue [REF ...]
**Does** validates a batch of leaves, writes it to `review/_leaf_queue.txt`, and prints **the one prompt every reader of the batch gets**, the `claim:begin`/`claim:end` block of `.claude/skills/read-leaves/dispatch.md`.
**Reads** `dispatch.md`, `.claude/agents/leaf-reader.md`, `scans/`, `mz/fig/`, `gt/fig/`, `review/`, the split marks.
**Writes** `review/_leaf_queue.txt`, and clears `review/_leaf_claims/`. Prompt to stdout, everything operational to stderr.
**Exit** 0 with a prompt; 1 when a named leaf is refused, or `--all` leaves nothing.
**Note** refuses a leaf boxed in `gt/fig/`, one with no raster, and one already holding a verdict against the boxes `mz/fig/` holds now. Under `--all` a refused leaf is left out and listed.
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

### leaf verdict [REF ...]
**Does** the gate on `review/PP-NNN/leaf.json`: it must quote the digest of the boxes `mz/fig/` holds now, name a declared kind, and give every picture as a machine box or a box on the page, and every caption its box, its pictures and its printed lines, a `{key}` or `{?key}` in one naming a form that resolves.
**Reads** `review/PP-NNN/leaf.json`, `mz/fig/`, `scans/`, `data/pdf_images.json`. **Writes** —
**Exit** 1 when any named verdict fails or is missing; 0 otherwise.
**Note** **`open`** is where a second witness disagrees with a sound verdict: the PDF sets a photograph no picture touches, or `figures.paired` hangs a caption on another picture than the reader named. It fails nothing here and holds the leaf from `leaf publish`.
```
--all  every leaf holding a verdict and no human's boxes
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
**Does** tiles every leaf a model called something other than text, and no human has answered, onto contact sheets, grouped by the kind proposed and labelled with it (`plate?`).
**Reads** `review/PP-NNN/leaf.json`, the split marks, `config/leaf_text.txt`, `scans/`. **Writes** `review/leaves/sheets/proposed-*.png`.
**Exit** always 0.
```
--all  every such leaf
--root --json --toon --pager
```

### leaf mark [REF ...]
**Does** records the human's answer to the sheet: each leaf becomes the kind it was called, through `zones mark`, and each under `--text` is ruled a text page after all.
**Reads** `review/PP-NNN/leaf.json`, the split marks. **Writes** the leaf-kind lists in `gt/zones/` and `config/leaf_text.txt`, under `--commit`.
**Exit** 1 when a named leaf has no kind waiting; 0 otherwise.
**Note** **a human's act and nobody else's.** A leaf that is not text leaves the edition whole and nothing downstream can say so, which is why no ruling lets a model's kind stand.
```
--all          every leaf the sheet shows
--text PP-NNN  a leaf on the sheet that is a text page; repeatable
--commit       write the marks [off]
--root --json --toon --pager
```

### leaf publish [REF ...]
**Does** lays a leaf's boxes and caption text into `llm/fig/`, to be painted out, cropped and built on at `#llm`. A caption's box is grown 10 px a side and its text put in the editor's keying (`leaves.as_keyed`), **every digit of a catalogue number becoming `?`**; a picture beside a caption set on its side is recorded as turned. A leaf with no picture gets no file. **Held** instead: a failing or missing verdict, anything `open`, a kind no human has answered, a leaf boxed in `gt/fig/`.
**Reads** `project.json`'s `figures_publish`, `review/PP-NNN/leaf.json`, `mz/fig/`, `gt/fig/`, `scans/`, `data/pdf_images.json`. **Writes** `llm/fig/` under `--commit`. Never `gt/fig/`.
**Exit** 1 when the checked sample says `stop`, and nothing is written; 1 when any leaf is held; 2 for a text without the ruling; 0 otherwise. Under `--all` the rest are written; with refs named, one held leaf writes nothing.
**Note** rebuild `w-figs-blotted` after it: every later pass reads that raster. A human's save in `zones edit` outranks the published file, and a caption they have not read keeps the model's text at `#llm`.
```
--all     every leaf holding a verdict and no human's boxes
--commit  write llm/fig/ [off]
--root --json --toon --pager
```

### leaf triage [REF ...]
**Does** sorts each leaf of a `figures_publish` text into `held`, `kind` (waiting on the sheet), `noted` (the reader left a doubt), `native` (a caption bears inventory notation), `sample` (the random draw) or `plain`, and says what the sampled leaves saved so far show about the plain ones: `pass`, `stop` or `undecided`.
**Reads** as `leaf publish`, and `llm/fig/`. **Writes** —
**Exit** 1 on `stop`; 2 for a text without the ruling; 0 otherwise.
**Note** **the sample is of leaves with a picture**: a save cannot record that a human looked and found none. A picture the reader missed is ink outside every band, which holds the page at `zones publish`.
```
--all   every leaf holding a verdict and no human's boxes
--refs  the waiting refs alone, one a line, for `zones edit`; those waiting on a kind are left out
--root --json --toon --pager
```

## zones

Two stores — `gt/zones/` (human, tracked), `mz/zones/` (machine, derived) —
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
**Does** the gate. Named pages in full; `--all` sweeps every keyed page.
**Reads** the `--store` store, `config/zones.json`, the `gt/` sidecars, and `scans/` when ink runs.
**Writes** `gt/zones/_ink_cache.json` (derived) when it reads a raster.
**Exit** 1 if any named page has errors and `--store gt`; **always 0 under `--store mz`**, which is measurement.
**Note** **on a text with a `text_rule` block, ink measured not to be a line is a `mark`, not a warning** (2026-11-15). `zones_rule.mark_reason` sets a band aside when it touches the leaf's top or bottom edge, is shorter than `missing_min_h`, or holds a printed rule; the band stays in `uncovered` with `mark` naming why, the ink cache counts it as `marks`, and the editor draws it faint. It is never `exempted`, which stays a human's ruling in `_ink_exempt.json`. Over the Materials' 169 keyed pages with uncovered ink, 188 of 189 bands were blots, dividers or scan edges.
**Note** **named pages always ink-check, however many.** `--ink` is a sweep economy — ~0.20 s a page against ~1 ms for the file-level checks — and naming two pages must not quietly buy a weaker check than naming one, since this is the only check that can see a *missing* zone. Pooled, `errors`/`warnings`/`uncovered` become counts in the row and each gets its own ref-keyed table; one ref prints the report exactly as it always did.
**Note** **`exempt-holds-zones` is the error behind `exempt => no zones`.** A ruled leaf has no text column, so ruling one clears its `gt/zones/` ALTO and any `mz/zones/` prediction, and the kind in the split lists is the whole record that a human looked. A page still carrying a file predates that rule or arrived by hand; re-saving the ruling in the editor clears it. The `mz/` arm is the one with teeth — a segmenter asked about a leaf finds a column anyway, and 32 predictions that outlived a ruling held 98 zones against 1 in ground truth, several of them paragraphs on blank paper.
**Note** **`--all` sweeps `settled_refs`, not the store census.** A ruled leaf holds no file and is still a page somebody has been through, so a sweep built on the files alone would drop all 115 of them and report less work as more done. `keyed` on the row means settled, which a ruling answers as fully as keying does.
```
--store {gt,mz}  which store [gt]
--all            every page a human has settled: keyed zones or a ruled leaf
--itinerary LST  scope the sweep to a work-list [whole store]
--ink            SWEEP ONLY: read every raster for ink no zone accounts for [off; always on for named pages]
--lines          SINGLE PAGE ONLY: every zone's lines of type [off; costs a second raster decode]
--jobs N         worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### zones edit [REF ...]
**Does** the segmentation editor on 127.0.0.1, arrow keys walking the corpus. `/` and `?` cycle the store shown (`gt`, `mz`, `paras`); a machine page opens as an unsaved proposal.
**Reads** both stores, `config/zones.json`, `scans/`.
**Writes** `gt/zones/` on save — no `--commit`, the save click is the human act.
**Exit** 2 if nothing supplies a start page. This is the one argument check the parser cannot express.
**Note** **several refs *are* an itinerary**: the session opens at the first and walks the list, which is the same work-list an `.lst` supplies, spelled for the two-page case that would otherwise want a scratch file. One ref is a page to start at, not the only page reachable. `--all` walks the book.
**Note** `split_zone` (`h`) splits the zone at the line under the cursor, midway between it and the line above; body text below the cut becomes a paragraph start, any other type keeps its label, and the new zone is left selected. A page with no lines yet is cut at the pointer. `merge_down` (`j`) undoes it.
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
**Does** derives a page's zones by rule off its text layer's rows (`mz/ocr/`, as `ocr import` wrote it) and the scan, for a text calibrated for it. The rule and its measurements are `docs/multitext.md`, "Zoning by rule".
**Reads** `mz/ocr/`, `scans/`, `config/zones.json` (its `text_rule` block), the split marks.
**Writes** `mz/zones/` (derived) under `--commit` — never `gt/`. The file says `kind: rule`, and its inputs carry the rows' digest and every threshold used.
**Exit** always 0: a measurement. 2 when the text's config has no `text_rule` block.
**Emits** `pages` (ref, zones, labels, unzoned, numbers, offset, gutter, flags, skipped) and `unzoned` (ref, index, text, reason): a speck, or a line too wide to be one line. `numbers` counts the margin line numbers taken off lines, `offset` is the row column's left edge less the ink window's, and `gutter` is each parallel-column band as `width@offset-from-centre×lines`. `flags` are the page-level reasons a band may be wrong, hints in the reviewer's page block: `unzoned` (a too-wide line, not a speck), `parallel`, `continued` (a `MainZone-Continued` below the first body band and not under a full-width rule), `fallback` (the ink window fell back), `uncovered` (ink no zone covers that looks like a printed line, at least `missing_min_h` tall, holding no printed rule and clear of the leaf's edge: most often a line the text layer has no row for). The file records them too, empty where none fired.
**Note** **a ruled leaf is skipped even when named**, unlike `predict`: a leaf holds no zone file in either store (`zones check`'s `exempt-holds-zones`), and a rule has no "I mean this page" to excuse. So is a page marked neither train nor eval, and a page whose `mz/ocr/` a recognizer wrote rather than `ocr import` — the rule reads a text layer's rows and nothing else.
**Note** **`predict` and `propose` share `mz/zones/`.** Each keeps the other's file unless `--force`, and the skip names the producer it found.
**Note** **two column measures.** Zones span the ink-anchored window `check` holds them to, `ink_pad_left` left of the ink and the part's `window` wide; the indent, centring, margin numbers and the gutter search are read against the rows' own column and the part's `measure`. The rows sit on the ink (median +1 px over 450 pages), so `offset` is the pad, and gates nothing.
```
--all      every page marked train or eval
--commit   write mz/zones/ [off]
--force    replace a page's existing mz/zones/ file, whichever producer wrote it [off]
--root --json --toon --pager
```

### zones discard [REF ...]
**Does** relabels a saved `gt/zones/` page's Chukchi stream as `DiscardZone`, the type a text declares for printed matter the edition does not transcribe. The bands are `zones_rule.chukchi_bands`, the same walk `propose` makes in `mz/zones/`: up from each full-width stream rule, past at most one Other band (the «Записано…» line), then the run of `MainZone-P`/`-Continued`/`-Quote` bands until a band that is none of them. Every other band is left as saved.
**Reads** `gt/zones/`, `mz/ocr/`, `scans/`, `config/zones.json`, the split marks.
**Writes** `gt/zones/` under `--commit`, through `save_zones`: `.prev` and a journal line, as any save.
**Exit** always 0. 2 when the text's config has no `text_rule` block.
**Emits** `relabelled` (ref, stream_y, relabelled, skipped) — `stream_y` each rule's y, `relabelled` each band as `N:old-label`, N counted from 1 in reading order — and `left`, the pages with nothing to relabel and why (`no stream rule`, a leaf, no `gt/zones/` file, a text declaring no `DiscardZone`).
**Note** **a judgement the walk cannot make is left, never guessed.** A parallel-column block on the rule is Other, so the walk stops there; an attribution line saved as `MainZone-P` is taken for Chukchi. Name the pages to commit, and settle the rest in `zones edit`.
```
--all      every page marked train or eval
--commit   save the relabelled pages to gt/zones/ [off]
--parallel also take a parallel-column block on the rule as stream: a saved Other band most of whose height lies in a block the rule found by its gutter. For pages whose two columns are both Chukchi, named from the ToC — the oath's block (no. 47) sets Russian beside the Chukchi in the same shape [off]
--root --json --toon --pager
```

### zones bands REF [REF ...]
**Does** one page's `mz/zones/` file as the review pass edits it: the file, its bands' digest (`bands_sha256`, what a verdict names), producer and flags; each band numbered from 1 in `read_zones` order with the line indices whose vertical centre it holds (`lines.line_band`, the rule every reader of a zone label uses); the lines no band holds; and the declared types with their editor keys and descriptions.
**Reads** `mz/zones/`, `mz/ocr/`, `config/zones.json`.
**Writes** —
**Exit** 0: a measurement. 2 for a page with no `mz/zones/` or no `mz/ocr/` file.
**Emits** `files`, `bands` (ref, band, label, y0, y1, lines), `unbanded` (ref, index, y0, y1, text) where any, `uncovered` (ref, y0, y1) where any — ink no band, figure or line accounts for, blots and printed rules set aside where the text has a `text_rule` block to measure them by — and `types` (label, key, name, description).
**Note** **read off the file, never re-derived**, so it describes exactly the file a verdict names by digest. A hand-edited file is what it prints.
```
--root --json --toon --pager
```

### zones verdict [REF ...]
**Does** the gate on `review/PP-NNN/zones.json`, the review agent's edits against the machine's file. The verdict must name the file, its bands' current digest (`bands_sha256`) and its band count; each op (`relabel`, `merge`, `split`, `absorb`, `add`) must name a band or line the file has (`add`, the rows of loose text), carry only its own fields and a non-empty `why`; no two ops may conflict; and the bands it yields must pass the zone errors `check` raises (`zones.zone_list_errors`).
**Reads** `review/PP-NNN/zones.json`, `mz/zones/`, `mz/ocr/`, `scans/`, `config/zones.json`.
**Writes** —
**Exit** 0 when every named verdict passes; 1 when any fails or is missing.
**Emits** `pages` (ref, edits, notes, errors, labels — the applied labels in order), `errors` (ref, rule, detail) where any, `inherited` where any, `open` where any, and the `verdict` row.
**Note** **ops apply in a fixed order, each to the original numbering**: relabel, merge (into the band above, taking its label), split (at a line, the upper part keeping its label, the cut midway between the line and the one before it), absorb (a line in no band, into the band above or below), add (a new band over loose lines or uncovered ink, by the `y0`/`y1` `zones bands` printed). Relabel and split on one band is legal; refused are two relabels of a band, a relabel of a merged band, a merge of band 1, two splits at a line or one at a band's first line, a split of a line in no band, and an absorb of a line a band holds.
**Note** **`open`** is printed text the applied bands still leave out: a line in no band, or ink nothing accounts for. It fails nothing here, since a reviewer may have no answer to a blot, and it holds the page from `zones publish`.
**Note** **`inherited`** are zone errors the machine's own file already carries. An edit did not introduce them, so they fail nothing; they are the rule's to fix. **A stale verdict** — the bands' digest moved — is refused before anything else, since its band numbers name bands it never read.
**Note** **the digest is of the bands, not the file** (2026-11-15): each band's label, y-range and lines, and the lines no band holds, which is all an edit's meaning depends on. The whole-file digest also covered the zones' x, so correcting the column window staled 448 verdicts with every band unchanged. **`--restamp`** migrates a verdict that names the old whole-file `sha256`, and only where that is the rule file's current digest, so the verdict was checked against exactly these bands; any other is left stale. A report by default; `--commit` writes.
```
--all      every page holding a review/PP-NNN/zones.json
--restamp  migrate whole-file-digest verdicts to the bands digest, on their witness [off]
--commit   with --restamp, write the verdicts [off]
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
**Does** takes the next unclaimed ref off `review/_zones_queue.txt` and prints that page's block: the ref, its band count, its unbanded lines, its flags, and the `zones bands` command.
**Reads** `review/_zones_queue.txt`, `review/_zones_claims/`, `dispatch.md`, `mz/zones/`, `mz/ocr/`.
**Writes** `review/_zones_claims/PP-NNN`, stamped with the local time.
**Exit** 0 with a block; 1 when the queue is empty or every ref on it is taken.
**Note** the lock is `ocr claim`'s, shared through `dispatch.Track` rather than reimplemented. A reviewer claims again after each page, up to its contract's limit.
```
--root --json --toon --pager
```

### zones reconcile REF [REF ...]
**Does** what the batch came back with — each named ref `reviewed`, `CLAIMED, no verdict` (an agent took it and did not come back), or `unclaimed`.
**Reads** `review/_zones_claims/`, `review/PP-NNN/zones.json`.
**Writes** —
**Exit** 0 when every named ref has a verdict; 1 naming those that do not.
**Note** presence only: whether a verdict is sound is `zones verdict`'s question.
```
--root --json --toon --pager
```

### zones publish [REF ...]
**Does** lays a page's bands, the review agent's verdict applied, into `llm/zones/`, for the page to be read and built on at `#llm` (`harness/zones_publish.py`). **Held** instead: a page with no verdict, a failing or stale one, a zone error, or any text outside every band; a page whose figures are not settled, for a text with a `figures_publish` ruling; one a human keyed in `gt/zones/`; a ruled leaf.
**Reads** `project.json`'s `zones_publish`, `review/PP-NNN/zones.json`, `mz/zones/`, `mz/ocr/`, `gt/fig/`, `scans/`, `config/zones.json`. **Writes** `llm/zones/` under `--commit`. Never `gt/zones/`, which the segmenter trains on.
**Exit** 1 when the checked sample says `stop`, and nothing is written; 1 when any page is held; 2 for a text without the ruling; 0 otherwise. Under `--all` a held page is listed and the rest are written; with refs named, one held page writes nothing.
**Note** a human's save in `zones edit` outranks the published file and leaves it standing, since the pair is what `zones triage` scores. Run `zones opens --commit` on what was published: the page's seam reads it.
```
--all     every page with an mz/zones/ file and no human's
--commit  write llm/zones/; report otherwise
--root --json --toon --pager
```

### zones triage [REF ...]
**Does** sorts each page of a `zones_publish` text no human has keyed into `held` (may not publish, and why), `noted` (the reviewer left a doubt), `sample` (the random draw) or `plain` (published unseen), and says what the sampled pages keyed so far show about the plain ones: `pass`, `stop` or `undecided`, on a 95% interval against the ruling's `max_error`.
**Reads** `project.json`, `review/PP-NNN/zones.json`, `mz/zones/`, `mz/ocr/`, `llm/zones/`, `gt/zones/`, `scans/`, `config/zones.json`. **Writes** —
**Exit** 1 on `stop`; 2 for a text without the ruling; 0 otherwise, `undecided` included.
**Note** `harness zones edit $(harness zones triage --all --refs)` is the human's whole share. The editor opens each on the model's bands, so an error passed over counts as right and the rate is a floor.
**Note** a page is wrong where any line's label or paragraph differs. A paragraph cut into two `Continued` bands is the paragraph it was, and counts as right.
```
--all   every page with an mz/zones/ file and no human's
--refs  the waiting refs alone, one a line, to hand to `zones edit`
--root --json --toon --pager
```

### zones delete REF [REF ...]
**Does** un-keys a page — removes its file and every mark that referred to it. The one thing the store could not express, `save_zones` refusing an empty save.
**Reads** `gt/zones/` and its sidecars.
**Writes** `gt/zones/` under `--commit`, keeping `.prev` and journalling the act.
**Exit** always 0.
**Note** **no `--all`, and here the absence is a safety property rather than a cost.** "Un-key the whole ground-truth store" must not be one flag away from a command someone types. `ocr clean` has `--all` precisely because it deletes only derived output; this deletes authored work.
```
--commit  actually remove [off — previews]
--root --json --toon --pager
```

### zones mark SPLIT REF [REF ...]
**Does** puts each named page in `SPLIT`: a text page's split (`train`, `eval`) or a leaf kind (`plate`, `blank`, `cover`, `map`, `apparatus`). The editor's ruling for many leaves at once, as off a `scans sheet` contact sheet.
**Reads** `gt/zones/` split lists, and the zone files of a page being ruled a leaf kind.
**Writes** `gt/zones/` under `--commit`. A leaf kind goes through `clear_leaf`, the editor's own act: both stores' zone files dropped with `.prev`, the journal written. A text split rewrites each list once.
**Exit** always 0.
**Emits** `marks` — `ref`, `was` (the mark it held, or empty), `now`, `dropped` (gt zones a leaf ruling removes).
**Note** **no `--all`**, for `zones delete`'s reason: one kind for the whole book is not a ruling anyone means, and it would clear every keyed page.
**Note** a text split may name a page nobody has keyed yet. Saving the page later keeps the mark it holds, so a held-out set drawn before keying stays held out.
```
SPLIT     what the leaf is. One of: train, eval, plate, blank, cover, map, apparatus
--commit  actually write the marks [off — previews]
--root --json --toon --pager
```

### zones diff [REF ...]
**Does** what differs between the two stores, paired by vertical overlap: `only_in_gt`, `only_in_mz`, `label`, `edge`. Prints a summary, then the rows, then a per-page **`departure`** table — a different question from the rows: not *what* differs but **how far the human went beyond the model**, on the scale `--remark-eval` selects held-out pages by (`identical` < `geometry only` < `a label differs` < `zone count differs` < `no prediction`, plus `exempt`, which is off the scale).
**Reads** both stores, `config/zones.json`, the split lists.
**Writes** —
**Exit** always 0 — measurement.
**Note** an aggregate: refs scope the summary rather than multiplying it, and the rows already carry `ref`.
**Note** **the `departure` section is scoped to `gt/zones/`, not to the intersection the rows above use**, so its page count is higher by exactly the pages nothing predicted. That is deliberate: `no prediction` is the strongest independence claim in the table, and a report visiting only pages that *have* a prediction can never emit it — a column advertising coverage it does not have.
**Note** **two thresholds meet in this output and they are not the same number.** `edge` fires above `min_zone_h_px` (30 px) and asks *is this a different segmentation*; `NUDGE_PX` (20 px) asks *did the human go beyond straightening edges*. So a page can report zero differences and still count independent — `1-052` does, at 22 px. Not a contradiction, but the looser question currently has the tighter bar, and moving either constant moves the eval set.
```
--all     every page present in both stores
--root --json --toon --pager
```

### zones paragraphs [REF ...]
**Does** audits the paragraph-boundary rule both ways. `false_negative` is a recall figure; `false_positive` is a **worklist, not a precision figure**, since gt cannot arbitrate a rule that corrects it.
**Reads** `gt/zones/`, `scans/w-figs-blotted/`, `config/zones.json`, `gt/zones/_para_exempt.json`.
**Writes** —
**Exit** always 0 — measurement.
**Note** an aggregate, like `zones diff`.
**Note** **this is the check's only home, and the worklist is meant to empty.** It used to run inside `tei generate` as well, cutting keyed bands and later commenting on them; both put a raster measurement into a file that is downstream of `gt/zones/` and `gt/ocr/`. Every finding it makes is answered *here* — a real one by splitting the band in `zones edit`, which fixes the generated page and the segmenter's training data at once, and the rest by a ruling in `gt/zones/_para_exempt.json`. A ruled start still appears, `kind: ruled` with its note, and is counted by `ruled` rather than `false_positives`: "not a paragraph opening" is not "nothing here", and the six ruled so far run 87-1262 px of indent on 279-1085 px ink runs against a ~1740 px measure, which is a population worth being able to see.
```
--all            every keyed page
--itinerary LST  scope to a work-list [whole corpus]
--jobs N         worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

### zones opens [REF ...]
**Does** measures how each page's first prose line sits — `indented`, `flush to the measure`, or `no witness` where the first flow band is `MainZone-Other` — and sets it beside what the keyed label of the same band asserts (`P` indented, `Continued` flush). Reports the tallies, and a row for every disagreement and every weld (a first line over 1.5× the page's median height, which can hide an indent).
**Reads** the page's zones (`gt/zones/`, or `llm/zones/` under `zones_publish`), `gt/fig/`, `scans/w-figs-blotted/`, `config/zones.json`.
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

### zones blot [REF ...]
**Does** the figure-blotted training raster — the page's figure boxes (`gt/fig/`, or `llm/fig/` under `figures_publish`) painted **white**, the declared box and not a pixel more, and the PDF's own photographs with them. An embedded image the boxes do not account for is the leaf itself, type and all: it is left standing and cut to two values (`lines.WHOLE_LEAF_SHARE`). Distinct from `ocr blot`, which paints in conspicuous colours for a human; this one has to look like blank paper.
**Reads** `scans/`, `gt/fig/`.
**Writes** `scans/w-figs-blotted/` (derived).
**Exit** always 0.
**Note** **`--all` carries no mtime skip, because skip policy here is undecided** — it belongs with the dependency graph, a sprint of its own that has not run. Not because a stale blot is undetectable: a corrected figure ALTO is *newer* than the blot, so a test against both inputs would catch it. What no mtime test can see is a **deleted** figure ALTO, absence having no timestamp; that is a membership question, and it is why `views check` verifies this farm by membership and its `state: ok` may not be read as "up to date". `ocr blot` does carry a skip, its inputs being an ALTO it compares against directly.
```
--all     all 832 scans
--jobs N  worker threads for the pages that paint; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```

---

## lexicon

Two halves. **The store** — `new`, `check`, `show`, `ratify` — is `edition/lexicon/`,
one entry per Tier-1 form an editor has written a note about; it takes the
`--commit` discipline and `check` exits 1 on a defect. **The reports** are
frequency arms over the native corpus in restored `gt/ocr/`, plus `glosses`,
which reads `tei/` instead; those are report-only and exit 0.

An entry is deliberately thin. The identity is the **exact surface form**, NFD,
carrying no language — a form's language is a ruling in `rulings/language`,
not part of the form, so an id holding a language would leave an unruled form
unaddressable in a store whose premise is that Americanist notation is
phonetic and a form is readable before anyone knows its language. Everything a
card shows except the note is derived on every load: the pronunciation by rule
from the notation, the attesting pages and printed lines from `gt/ocr/`, the
language and the printed gloss from `tei/`. A copy of any of it here
would go stale in the direction that hides it — the entry would still read as an
entry.

### lexicon new FORM
**Does** scaffolds an entry at `status: proposed`, named by the form's address (`addresses.lexicon_name`): the same `<stem>-<hash8>` its card is served at.
**Reads** `edition/lexicon/`. **Writes** `edition/lexicon/<stem>-<hash8>.md`, with `--commit`.
**Exit** 0, or 1 if the file exists.
**Note** the name is **not** the key, and nobody chooses it. `handle_key` yields pairs differing only in case (`Aiˊwan`/`aiˊwan` → `Ai'wan`/`ai'wan`), which a case-insensitive filesystem collapses to one file, and keys containing `:`. An address is lowercase and colon-free, and its hash keeps such a pair two files on any disk.
**Note** `--see` is a pointer and never a claim that two forms are one word. The book sets `Čeˊwɪn` and `Čeˊwin`, and `rulings/as_printed` rules that ambiguity real; nothing in this store overrides that ruling.
```
--see FORM       another form in the store this one points at
--commit         write it
--root --json --toon --pager
```

### lexicon check
**Does** the store gate: every file parses, every identity is unique, every file is named by its heading's address, every `see:` resolves, and every `counterpart:` names a ratified form of the other text (`lexicon link`).
**Reads** `edition/lexicon/`. **Writes** — **Exit** 1 on any defect.
**Note** a form `handle_key` cannot spell is **reported, never fatal**. A few carry a character outside the inventory (`Kereˊt-kun’s`, `□ña`). The entry is fine and has its address; what it has not got is a typeable key, so `lexicon lookup` cannot reach it by one.
```
--root --json --toon --pager
```

### lexicon pending [REF ...]
**Does** the language pass's worklist: every Tier-1 form on the named pages, their captions and a plate's included, that no `language` row, no `language_here` row on that line and no ratified single-language alias covers, each with every line it stands on — the line and its neighbours, the page, the line's ALTO `@ID` and the chapter — in the order the forms first occur, cut into batches of `--size`. Under `--batch`, each form also has `alike`: the dictionary words spelt most like it, marks and case dropped, for the reader to say whether it is one of them.
**Reads** `gt/ocr/`, `gt/fig/`, the entity store, `edition/toc.json`, and the rulings database where there is one, else its files: a round's rows count at once. **Writes** — **Exit** 0.
**Note** **by form, because the question is the form's.** Three quarters of the untagged forms are set once, and where a form recurs the reader sees every context at once — which is also how a form set in two languages shows itself, and why each occurrence carries the line a `language_here` row would be keyed by.
**Note** **`--glosses` is the gloss pass's worklist, by word**: the native forms with a language ruling (a Tier-1 language; not `none`, German, Russian), everywhere or on that line, that stand on the named pages and that the dictionary says nothing of, on their row or their `word`'s — two lines either side because a gloss is often the sentence before the form, each with its ruling's `lang`, `status` and `note`. A spelling is listed under its word, its occurrences joined to the word's with the `spelling` each is, so a word is read once. A phrase row (several words) is listed too, found by its words in order over the page's lines and placed on the line it opens, since no handle is ever a phrase. A name the entity store gives a language is not asked about: its entry says what it is.
```
--all      every page gt/ocr/ holds, and every leaf with a caption
--size N   forms per batch [50]
--batch K  emit batch K's forms, 1-based [none — the summary alone, which counts them all]
--glosses  the gloss pass's worklist instead of the language pass's
--root --json --toon --pager
```

### lexicon show FORM...
**Does** whole records, the editor's note included.
**Reads** `edition/lexicon/`. **Writes** — **Exit** 0, or 2 if a named form is not in the store.
```
--root --json --toon --pager
```

### lexicon ratify FORM...
**Does** `proposed` → `ratified`.
**Reads** `edition/lexicon/`. **Writes** `edition/lexicon/<stem>-<hash8>.md`, with `--commit`. **Exit** 0.
**Note** unlike `entity ratify` this licenses no rule — nothing links a form because its note was ratified. It says the note has been read against the pages the form occurs on.
```
--commit         write the change
--root --json --toon --pager
```

### lexicon link FORM OTHER
**Does** the editor's link: FORM, as this text prints it, is the same word as OTHER, as the other text prints it. Written as FORM's `counterpart:`, creating its entry (at `proposed`, as `lexicon new` writes one) where it has none, or replacing the link it had.
**Reads** `edition/lexicon/`, `config/counterpart.json` and the other text's ratified index. **Writes** `edition/lexicon/<stem>-<hash8>.md`, with `--commit`. **Exit** 0; 1 where OTHER is no ratified form of the other text, with a case-folded near miss offered.
**Note** **the one link the English takes over the rule.** The correspondence table can only find what it can derive: `та́ньга` is a Russianization of *taˊn˙ñɪt* (the editor, 2026-12-23), and no pair turns `нь` into *n˙ñ*, so the rule imputed *\*taˊnga*. A linked form is set **confirmed**, upright and linked to the other text's card, titled as the editor's (`counterpart.reading`). Unlike `see:` it claims the two are one word. Only this verb writes the field, and only with `--commit`, so the link is `#ed` whatever the entry's status says about its note.
```
--commit         write the link
--root --json --toon --pager
```

### lexicon misses
**Does** frequency-ranked `lexicon_miss` tokens, for bulk approval — a proper noun into `edition/entities/`, anything else into `config/lexicon_extra.txt`. Two lists: `tokens` is what neither source accounts for, `suppressed` what the entity store already does.
**Reads** the one text (`docs/text.md`), checked pages and captions only, `config/lexicon_extra.txt`, `edition/entities/`. **Never a machine's reading**: every recognizer error is a token no dictionary carries, i.e. a `lexicon_miss`, and this list feeds committed human-edited stores that suppress the detector meant to catch them.
**Writes** — **Exit** 0.
**Note** `suppressed` exists because the entity store is the *second* source and could otherwise absorb a name silently. Detection runs against the dictionary and `lexicon_extra.txt` alone; each hit is then re-tested against the store's canonicals and alias forms, so what the move to `edition/entities/` took off this list is on it, named. A Tier-1 form in either source is inert regardless — `lexicon_miss` tests only ASCII components of length > 3.
**Note** **`--common N` asks the other question**, and exists because the dictionary is a floor in the sense CLAUDE.md means: it accounts for every proper noun English happens to spell the same way as a word — `Wolf`, `Frost`, `Bering`, a man called `Ten` — which is precisely the class of entity candidate the default arm cannot see. So the flag drops the dictionary and `lexicon_extra.txt` and reports every token the corpus prints, less the N commonest word forms and less what `edition/entities/` accounts for. The result is a **worklist and not a finding**: most of it is ordinary English, and the reader is scanning for the proper nouns. Measured on today's 275 restored pages at N=1000: 8,237 distinct forms, 1,030 cut, 7,462 reported, 205 suppressed and 17 held back as sentence heads. `scope` carries `forms` and `spellings` both, because either alone reads as the other — the cut ranks folded forms and the rows are spellings, so more spellings than forms can survive it without anything being wrong.
**Note** the flag changes **which lexicon counts as accounting for a word**, and one thing about what counts as a word. The shape floor is the same call with an empty lexicon — still alphabetic, still longer than three characters, still split on the internal hyphen and apostrophe — but it runs `admit_foreign=True`, which is the one axis the two arms differ on. Which is also why the stoplist is ranked over *reportable* tokens only: `the`, `of` and `and` never reach this report, and ranking over raw tokens would spend most of N on words that were already invisible.
**Note** **`admit_foreign` exists because the shared floor was hiding names, and it hid taxa first.** As a detector `lexicon_miss` is ASCII-only for a good reason — a non-ASCII token is the *inventory* branch's business and this branch's silence is deliberate — but as a worklist floor that same test silently said "this is not a word" of `Œstrus`. A Latin binomial is where this book keeps its ligatures, so what it cost was `Salmonidæ`, `Coregonidæ`, `Œstrus`, `Œdemagena` and `chamæmorus`, none of which had ever appeared in any report; `Coregonidæ` is printed once, at 1-188, and names a fish family the entity store did not hold. **The axis is not ASCII**: dropping `isascii` outright takes `forms` from 9,367 to 9,860, five hundred of them the corpus's own Tier-1 romanizations, which are not English word forms. What widens is *a word carrying no inventory mark* — measured on one corpus with one call, both settings, **+80 forms and +31 rows, no ASCII row moving**. Eight are the ligatures and 23 are Russian (`нерпа`, `ларга`, `лахтакъ` off 1-151, beside the `акипка` the store already holds as an alias), which is wanted: this list feeds two stores that hold Russian. `test_lexicon_tokens.py` holds the two floors apart in both directions, as `test_lookalike_scope.py` does for the lookalike tables.
**Note** **N is a request; the cut lands on a frequency boundary.** Splitting a tie by sort order would stoplist one word and keep its equally frequent neighbour on nothing but alphabet, so every form as frequent as the Nth is cut and `scope.cut` says how many that was — 1,027 for a requested 1,000, at a `floor` of 11 occurrences. Asking for more than the corpus has forms cuts all of them and reports nothing, which is the honest answer to the question as asked. The cut folds case (`The` and `the` are one word for a stoplist) where the rows do not (`Frost` and `frost` are two findings, one of which may be a person).
**Note** the stoplist is **the corpus's own frequency table and not an imported list**, and its tail is printed back as `boundary` — the twenty least frequent forms N swallowed, which is the part that says whether N was well chosen. The head is a count, because a thousand rows of `which`/`their`/`reindeer` at a terminal every run is noise; a stoplist nobody can see at all would be the defect this group already refuses in a whitelist.
**Note** **two things `--common` has to fold, because dropping the dictionary exposes them.** Both were invisible while the dictionary did the filtering, and each turned one name into two findings or into a hundred. **A possessive is not a form**: `EDGE_PUNCT` cannot reach the apostrophe in `Orion’s` — the token ends in `s`, so the strip stops before it — and a name the book mostly sets possessively ranked twice. It is folded, so the count and the `first_seen` are the name's own; an apostrophe *inside* a compound (`Raven’s-Beak`, `cat’s-cradle`) is untouched. **And a capital at a sentence head is the printer's**: `Nevertheless`, `Nowadays`, `Regarding`, `Meanwhile`, `Owing` were the largest single noise class in the report. Every row now carries `initial`, how many of its occurrences opened a sentence, and a row seen **more than once**, whose occurrences are **all** initial, and whose form the dictionary carries, moves to a third list, `sentence_heads` — 17 of them at N=1000, led by `Nevertheless` and `Nowadays` at six each.
**Note** **the drop takes all three conditions and never any alone**, because each on its own is wrong in the direction that loses a name silently. On position alone, a toponym that happens never to fall mid-sentence disappears. On the dictionary alone, so does `Wolf`, `Frost` and `Bering` — what this flag exists not to do — and the word list is not a test for ordinary English anyway: it carries `allen`, `ross`, `parry`, `peters`. **And without the repetition floor the other two are not evidence at all**: "every occurrence opens a sentence" is a coin that came up heads once, and the first cut without it held back `Birch`, `Goose`, `Ross`, `Peters`, `Rudolf`, `Walruses`, `Ptarmigans` and `Hildebrand`, each seen exactly once. The floor costs most of the filter's reach — 152 of 169 were singletons — and is still right, because what survives it is what *ranks*, and because `initial` is on every row: a reader who wants to skim the singletons can, on evidence the report shows them rather than on a rule applied behind their back. `sentence_heads` is a list beside the others rather than a silence — `suppressed`'s argument exactly. A line break is not a sentence break: the scan walks the joined draft, since asking "first token of its line" would call every line's opening word a head, which is most of the page.
**Note** **the possessive fold is `--common`'s alone and must stay there.** `detect_all`'s tokenizer is the obvious place for it and is the wrong one: U+0027 survives that strip deliberately, because inside a Tier-1 form it is a mistyped stress mark (`keying_spec.md` §2.1) and has to be reported, so folding a trailing `'s` there would hide it. Only this branch is asking about English word forms.
**Note** `suppressed` catches more under `--common` than under the default arm, because `entity_forms` contributes each *component* of a multi-word name: `Bering Sea` accounts for a bare `sea`, and a person called `Wolf` would be suppressed by a `Wolf Creek`. That is the same rule both arms use rather than a second one invented here, and the list is printed for exactly this reason.
**Note** **under `--common` a Russian word is counted once, not once per case, and the Russian dictionary is the floor the English one is** (`russian.lemma`). A word in Russian prose letters is put in the 1918 spelling (`russian.modern`: ѣ → е, the final ъ gone, «-аго» → «-ого») and looked up in pymorphy3: a known word counts under its lemma, so «бѣжали», «бѣжалъ» and «бѣжать» are one row; an unknown one, a native name declined in Russian, loses the longest ending of `russian.py`'s declension table instead of taking the analyser's guess, which varies with the ending. A row is named by its commonest spelling, with `key` and `spellings`. A row the dictionary holds as a common word, with no capital the sentence heads leave unexplained, moves to `known`; a capital elsewhere keeps it, as `Frost` is kept. A hyphen the dictionary explains folds too: joined, a known word is a line-break hyphen left inside it (`known`, and a worklist for `gt/ocr/`); apart, known words are the particles the old spelling hyphenates («тотъ-же»). A card accounts for a row by key, so «Павлуцкій» suppresses «Павлуцкаго». A word after an opening quotation mark is a sentence head (`opens_sentence`). Measured on the *Materials* at `--common 1000` (2026-12-25): 20,047 spellings, 10,510 words; 1,553 `tokens`, 7,283 `known`, 125 `suppressed`. Only Russian prose is looked up; a native form, which carries a stress mark or a native letter, and English are their own keys.
```
--common N       report every token instead of the dictionary misses, less the
                 N commonest word forms and less what edition/entities/ accounts for.
                 Bare, N is 1000 [off]
--root --json --toon --pager
```

### lexicon native
**Does** the most frequent native (Tier-1) word forms, for spotting a likely misspelling by comparison rather than by dictionary.
**Reads** `gt/ocr/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### lexicon lookup QUERY...
**Does** finds a ratified native form by a typeable key and shows the lines it was printed on, so a form's sense is readable without opening the page — `Kuluˊči` alone is a string, "south of Kuluˊči Bay" is a place. The key is what a reader writes in braces for `proposal set` to expand. Match is a substring of the key, the fold, the form, or the key's bare reduction, so `kulu` reaches it. A non-ASCII query is matched as its key too (`marks.handle_key`), so the form as the book prints it reaches it as well.
**Note** **a miss is a fact about the query before it is one about the corpus**, and two shapes produced silent wrong negatives. The printed form matched nothing, because the bare reduction drops a small cap whole (`Taˊn˙ñɪn` → `tannn`) while its key spells the letter `i_` and keeps the `i` — the corpus's commonest glyph, parting the two sides the reduction exists to align. And a hyphenated compound the corpus holds only as its elements returned nothing with every element ratified; the elements are now retried **after** the whole misses, and `split` names them, so a widened search says so rather than answering a question nobody asked. `3-125` hand-keyed `Taˊn˙ñɪn` against ten occurrences on six pages for the first reason, and generalized the one miss across four lines. The floor line still holds on top of both: a form carrying no inventory glyph is invisible here whatever the query.
**Note** **per query, then merged.** Each query runs the whole cascade — whole, its elements, a near spelling — on its own, so one query’s exact hit hides no other query’s near match (it did, 1-386). A hyphened query is also asked without its hyphens, and what that adds is `near`: a word the compositor broke across a line end reaches a reader rejoined (`А́й-ђынто`) where the corpus sets it mid-line without one, and a real compound looks the same.
**Note** **a near spelling, last of all.** Once neither the query nor its compound's parts match, the query is compared through the near-miss check's reduction (marks dropped, the text's confusion classes folded: `config/handle.json` `reduce`), because the copies misread exactly the letters a reader looks a form up for: `Нардынен` finds `Ӈа́рђынен`. Every such row carries `near: true` and says to look at the scan before typing its key. A query reduced to four letters or more matches as a substring; one of three matches only a form with some of `reduce.dropped`'s letters taken out (`marks.dropped_reductions`, every subset), whole — a layer that drops the tall l reads `Кэє` for `Кэ́lє`, or `Lýмны` for `Lѵ́мӈыl` with the capital kept, and no confusion class can merge a letter that is not there.
**Reads** `gt/ocr/`, `config/marks.json`, `config/handle.json` (the text's, else its workspace's); under `prose_stands`, the restored pages' `review/PP-NNN/proposal.json` too. **Writes** — **Exit** 0.
**Note** **the key table is the text's**, `config/handle.json`, read whole. Both jesup tables are one-to-one: no two forms share a key and every key decodes to one form (`marks.form_from_key`, which validates and never expands). The workspace's is *The Chukchee*'s — the ASCII letters, `-` and `!` through, one marker per mark (`keying_spec.md` §2.15). The 1900 *Materials*' gives Cyrillic letters an ASCII letter, or one with `_1`–`_3`, the Latin letters `_0`, the marks one character each, so `Ајӈан̀ва́т` is `Ajn_1an.va't`. Under the *Materials*' `stem_boundary` a form is its stem (`Ајӈан̀ва́т’омъ` → `Ајӈан̀ва́т`), and under `prose_stands` a restored line's `native` list selects forms no glyph marks; `scope` says so in `floor`, and counts in `native_unmatched` the listed forms no restored line spells.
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
**Emits** `scope` (the queries, the floor, `forms_indexed`, the standing `floor` caveat, how many forms could not be keyed, and `native_unmatched`), `matches` (one row per form: `key`, `form`, `count`, `pages`, `refs`, `ambiguous`, `why`), and `context`.
**Note** **the key is marked ASCII and deliberately not pretty** — `Kuluˊči` is `Kulu'c^i`, `Kavraˊlɪt` is `Kavra'li_t`. A plain-ASCII key would spell the second `kavralit` and teach an `i` that is not there, to a reader who will key it from memory on a later page: `fold` collapses exactly the axes this pass gets wrong most often, dropped U+0323 being the largest single correction class and `i`/`ɪ`/`I` the largest family. So every character the table does not pass through leaves a visible marker, one per glyph, and the key cannot be read back as a spelling. Case passes through — it is legible at any zoom, unlike the dot-below, and lowercasing collided on 11 of the 499 forms.
**Note** **a word the book spells more than one way yields no key at all**, and a ruling in `rulings/as_printed` does not restore it. That ruling says the ambiguity is *real* — the book setting one word two ways rather than a keyer slipping — which is the strongest possible reason to refuse to pick a side. `Čeˊwɪn` (1-042) and `Čeˊwin` (1-052) are the live instance, and 1-042's reader flagged the disagreement rather than harmonizing to the older page's ground truth; a lookup answering with one spelling is a machine for erasing that.
**Note** **the floor counts pages per fold, over all a word's spellings together, and ambiguity is judged before it applies.** Per-form would delete that same instance rather than refuse it — one page each, both below the default — so a floor could hide a conflict. It may withhold a handle from a form the corpus barely attests; it may never do the other thing.
**Note** the `floor` row is printed on every run because **an empty result is not a corpus-wide negative**: selection requires an inventory glyph, so a native token carrying no mark at all (a bare `c`, `s`, `j`, `x`, `h`) is invisible here by construction. `unkeyable` counts forms carrying something the key table does not reach, an English possessive on a native name among them.

### lexicon counterpart REF FORM...
**Does** each native FORM's counterpart in the other text by the same author that the text's `config/counterpart.json` names — for the 1900 *Materials*, *The Chukchee* — with that text's pages and the first line it is printed on. `exact` where a spelling the table derives is a ratified form there; `near` where the letters agree once marks, an obscure vowel (*ᴀ ᴇ ɪ*), a hyphen or an ending of up to two letters are set aside, or where only a part of a compound matches; else `none`.
**Reads** `config/counterpart.json`, the other text's `gt/ocr/` through its ratified index. **Writes** appends what it showed to `review/PP-NNN/counterparts.jsonl`. **Exit** 0; 2 for a text with no table.
**Note** **a witness against a misreading, never a source.** One author made both books from one set of notes, so a disagreement is where to look on the scan; a reading is still keyed off the scan, and agreement raises no rank. The editor allowed readers to see a counterpart before keying (2026-11-16) on condition that it is recorded, so the log is written by the verb, never by the reader, and `ocr review` marks every form whose counterpart the page's reader was shown: its agreement is no check. The design is `docs/multitext.md`, "Counterparts in *The Chukchee*".
```
REF       the page the forms are for; its record is appended to
FORM...   native forms as printed; a page's forms belong in one call
--root --json --toon --pager
```
**Emits** `forms` (each form, its status, its best counterpart, whether that is part of a compound, its pages, its line, and `gloss`: the editor's gloss of each short element the form holds, from the table's `elements`), and `also` (the other counterparts, when there are several).

### lexicon ipa [FORM...]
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
**Note** **five sorts have no row on purpose** — `š`, `ë`, `ṛ`, `ḷ` and plain `g`. Each has a *gloss* in the p. 10 key and no IPA value, and turning "like *a* in *make*" into a symbol is a judgement rather than a lookup. They fall through, are named in `unresolved`, and `--partial` is the worklist. Likewise U+0027, which is both the spirant and the pause mark and which `keying_spec.md` says outright not to propose: it is refused rather than read in one direction for the sake of a complete-looking answer.
**Note** stress is dropped. U+02CA follows the stressed vowel where IPA's `ˈ` precedes the stressed *syllable*, so placing it needs syllabification and any rule for that is a guess. It still does work on the way out: `au` is one diphthong and `aˊu` is two vowels, because longest match sees the mark between them.
**Note** nearly every native form resolves completely (1,520 of 1,559 on 2026-12-26). What does not is the bare `g` above, a European name inside a Tier-1 span (`Nordenskiöld`, `Lütke`), a form carrying `ṛ`/`ḷ`/`š`, or one carrying a curly apostrophe — which the Tier-1 ASCII policy forbids and which is a ground-truth defect rather than a gap here.

### lexicon marks
**Does** bare-vs-marked frequency per base letter — is a bare `g` or a dotted `g̣` the likelier reading, prior to the raster.
**Reads** `gt/ocr/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### lexicon suffixes
**Does** weighted suffix frequency (length 2–8), marks stripped before counting.
**Reads** `gt/ocr/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### lexicon digraphs
**Does** weighted digraph/trigraph frequency, marks and the corpus's own top suffixes stripped first.
**Reads** `gt/ocr/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### lexicon conflicts
**Does** one word spelled two ways across ground truth — the corpus-wide, store-side arm of `proposal marks`' `conflict`.
**Reads** `gt/ocr/`, `config/marks.json`, `rulings/as_printed`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```
**Note** rows are **one per (fold, form, page)** and carry `lines`, so a fold is a worklist rather than a notification: the fold is the word with every contrast axis collapsed, and two rows sharing one mean the corpus spells it two ways. `gt/ocr/` and not the `ocr/` view, on the rule that anything publishing a corpus-wide number names the store — through the view every predicted page would contribute, and CATMuS reads 0% of the inventory, so each of its Tier-1 tokens would be a spelling nobody keyed.

**Where the book itself sets a word two ways, each spelling takes an `as_printed` row** (`ruling add`), and a reason with it. A row is about one line, never a word everywhere: the same word mis-keyed where nobody has looked is exactly what this arm is for.

A row ruled on every line it stands on is **kept and flagged** (`exempt: true`, carrying its `note`), never dropped. A ruling whose line no longer prints its form is `tei rulings`' to list. A caption is a line too, `fig:002`, ruled on as `fig:2-030/002`.

**`proposal marks` consults none of this, deliberately.** A conflict in a proposal is a *reader's* disagreement, and `proposal.json` is a record of what someone wrote — never rewritten after adjudication, because `edited` is computed against it. There is nothing there to silence: the conflict is the measurement. Only a conflict in ground truth is a claim about the corpus, and only that can be ruled on.

### lexicon glosses
**Does** the term↔gloss dictionary from `tei/`. Pairs come from `@target`, never from containment, so terms nobody linked are a count rather than a guess. `scope` is the frame the gloss list supplies once, resolved back through `@prev` across a seam.
**Reads** `tei/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

---

## ruling

The rulings database, one for the workspace, in its `rulings/` (`harness/rulings_db.py`):
every judgement about a book that `tei generate` joins, the book in every key, and the
rounds of agents. Its tables: `language`, `dictionary`, `language_here`, `compound`,
`entity_link`, `misprint`, `line_swap`, `band`, `hyphen`, `page_join`, `note_runover`,
`as_printed`, `figure_number`, `editorial_note`, `reference_pattern`; what each says is `ruling about`. This reference writes a table as `rulings/language`.
**Everything reads the database**, in one query a run: a build keeps the rulings it started
with, whoever writes meanwhile. Where there is no database everything that needs one stops.

**Dolt tracks it, in the git repository's own remote**, under a ref no branch shows
(beside a small branch of Dolt's own, `__dolt_remote_info__`). `ruling push`
puts it there and `ruling create` in a clone fetches it; no git commit holds a ruling, and
going back to an older commit does not bring back its rulings.

`by` says who made a row, and `review` the highest reading over it has had: `mz`, only the
checks every row must pass to get in; `model:NAME`, a coordinator's; `ed`, the editor's yes.
Changing a row sets it back to `mz`. Only `ed` raises a row's rank on the page, `#llm` to
`#gt`; nothing is held back for being unread but a meaning asked of a form whose language is
(`lexicon pending --glosses`). A row is called `ratified` where `review` is `ed`, else
`proposed`. A TABLE is one
of those named above. A ROW is what it judges, `/` between the parts, a form by its key:
`ke'let`; `mz_1-147_l8/Toy`; `ruling list` prints each one's.

**One caller at a time.** Every action queues on a lock, so any number of agents may write at
once and each waits its turn. From a second checkout of the repository, all write to the
first one's database.

### ruling create
**Does** fetches the database from the git remote `origin`: all a clone runs. Where the repository has no remote it makes one with no rows. One that is there is brought up to date: the tables it lacks, an older one's columns.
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
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, editorial_note, reference_pattern
--root --json --toon --pager
```

### ruling add FILE...
**Does** puts a batch in, whole or not at all, `proposed` unless `--by ed`. A FILE is markdown tables, each known by its header: `form | lang | note`; `form | word | gloss | description | note`; `line | form | lang | note`; `form | part | note`; `line | form | entity | note`; `line | printed | corrected | note`; `first | second | note` (two swapped lines); `first | last | kind | seen | note` (a band, as `tei blocks` lists it); `word | ruling | note`, `close`, `keep` or `join`; `page | ruling | note`, `continues`, `resumes` or `fresh`; `line | note` (a note running over); `line | form | note` (a spelling as printed); `page | box | number | note` (a picture's figure, or `none`); `page | src | after | says | note` (an editor's note); `kind | name | pattern | note` (how the book prints a reference: a regular expression, a `|` inside it written `\|`, a kind's rows all in one batch). A form is its key and prose takes `{key}` (Conventions). `lang` needs a note quoting the book in straight double quotes; `gloss` is the book's own words; a meaning needs its form's language ruled, here, in the batch or by a ratified alias, and a `word` that has a row and is no spelling itself. A row whose place could not take it is refused: a line the page has not, a misprint its line does not print once, two lines that do not follow each other, an entity with no entry.
**Reads** the files, the book's text. **Writes** the database, with `--commit`: one commit under the maker's name. **Exit** 0; 1 where any row is refused, and then none is written.
**Note** the same answer as a row already there is counted `same` and is no error; a description in other words is the same answer, and the first stays. A dictionary row that says nothing yet, there because spellings name it, is filled. A different one is refused with the row that is there. **A page join, a swap and a runover keep a fingerprint of the lines they were ruled on**, `seen`, taken as the row is written; `tei rulings` lists one whose text has changed since, and the same row through `ruling change` says it was looked at again. `elsewhere` lists what another book rules for the same letters: to be looked at, never applied.
```
--by WHO    whose rows these are: `model:NAME`, or `ed` for the editor's own, which a dispatched agent never gives (required)
--round ID  the round this batch belongs to, which `ruling round` opened [none]
--commit    write the rows; report otherwise
--root --json --toon --pager
```

### ruling change FILE...
**Does** replaces rows already there, from the same tables `ruling add` takes. A column the table leaves out stays as it is; a blank cell blanks it. The row's `by` becomes WHO. A ratified row changes only `--by ed`.
**Reads** and **Writes** as `ruling add`. **Exit** 0; 1 where any row is refused or not there, and then none is written.
```
--by WHO    whose rows these are: `model:NAME`, or `ed` for the editor's own, which a dispatched agent never gives (required)
--round ID  the round this batch belongs to, which `ruling round` opened [none]
--commit    write the rows; report otherwise
--root --json --toon --pager
```

### ruling withdraw TABLE ROW...
**Does** takes rows out, so that their questions are asked again; the log keeps them. A ratified row goes only `--by ed`, and a word only with the spellings that name it.
**Reads** the database. **Writes** it, with `--commit`. **Exit** 0; 1 where any row is refused or not there, and then none is taken out.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, editorial_note, reference_pattern
--by WHO  whose rows these are: `model:NAME`, or `ed` for the editor's own, which a dispatched agent never gives (required)
--commit  take them out; report otherwise
--root --json --toon --pager
```

### ruling review [TABLE] [ROW...]
**Does** says that a coordinator has read rows over: those named, or with `--round` every one the round put in or changed. Put right what is wrong first (`ruling change`), since a change sets a row back. A ratified row stays the editor's and is counted `ratified_already`. Never run by a dispatched agent.
**Reads** the database. **Writes** it, with `--commit`. **Exit** 0; 1 where a row is not there, and then none is marked; 2 for `--by ed`, whose yes is `ruling ratify`.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, editorial_note, reference_pattern
--round ID  this book's rows of the round, of TABLE alone where it is named [none]
--by WHO    who read them, `model:NAME` (required)
--commit    mark them read; report otherwise
--root --json --toon --pager
```

### ruling ratify TABLE ROW...
**Does** the editor's yes to rows as they stand; `by` goes on saying who proposed each. Run on the editor's word, never by a dispatched agent.
**Reads** the database. **Writes** it, with `--commit`. **Exit** 0; 1 where a row is not there, and then none is ratified.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, editorial_note, reference_pattern
--commit  ratify them; report otherwise
--root --json --toon --pager
```

### ruling list TABLE
**Does** this book's rows of one table, `row` being the name the other actions take.
**Reads** the database. **Writes** nothing. **Exit** 0.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, editorial_note, reference_pattern
--review {mz,model,ed}  only the rows nobody has read over, a coordinator has, or the editor has ratified [all]
--round ID              only the rows this round put in or changed [all]
--root --json --toon --pager
```

### ruling query SQL
**Does** answers one SQL `select` over the rulings of every book, so that one exact question need not load a table: `select l.book, l.lang, count(*) n from language l left join dictionary d using (book, form) where d.form is null group by 1, 2`. The tables are those above, their columns the ones `ruling about` gives, with `book` (a text's stem) before them. A form is written `'{key}'` and answered by its key, in the columns `form`, `word`, `part` and `printed`.
**Reads** a copy of the database, so nothing it is asked can change the rulings. **Writes** nothing. **Exit** 0; 2 where it is no `select`, or no SQL.
```
--root --json --toon --pager
```

### ruling log TABLE ROW
**Does** everything one row has said, oldest first: when, what was done, the answer, who made it, and the commit's message.
**Reads** the database's history, which is this machine's alone. **Writes** nothing. **Exit** 0; 2 where there is and was no such row.
```
TABLE  language, dictionary, language_here, compound, entity_link, misprint, line_swap, band, hyphen, page_join, note_runover, as_printed, figure_number, editorial_note, reference_pattern
--root --json --toon --pager
```

### ruling round [ID]
**Does** lists the rounds, one a dispatch of agents, each with how many of its rows stand and how many nobody has read over (`ruling review --round`); with an ID, opens it (`--what`) or says what went wrong in it (`--faults`). Any number may be open at once.
**Reads** the database. **Writes** it, with `--commit`. **Exit** 0.
**Note** **`--audit` is the coordinator's nets**, each a second witness that looks where a reader may not, and none of them a ruling: `rare_sorts`, a `ckt` ruling on a form holding a sort of the p. 10 key that at most two forms ruled Chukchee carry and other languages carry more — a census of the readers' own rulings, so it singles out an outlier and proves no pattern; `beside_another_people`, a `ckt` ruling where a context names another people or language from `langs.py` (often right, the neighbour's form being given beside the Chukchee); and `shared_quotes`, a quote more than three rows carry — a list's heading, or a phrase pasted down a file. Measurement; it never changes the exit code. **A reader is not shown it**: shown the shared quotes, readers took them for a fault and cut list headings out of the rows they decided.
```
--what TEXT       what the round was sent to do
--faults TEXT     what kept going wrong
--audit         the coordinator's nets over the languages the round put in
--commit          write the round; report otherwise
--root --json --toon --pager
```

## entity

The encyclopedia: one markdown file per entity at `edition/entities/<class>/<slug>.md`,
identified as `class:slug`. It is the referent of every `@ref` in the corpus and
the source of the alias vocabulary `tei generate` applies by rule.

**An alias may declare its language**, from the vocabulary in `harness/langs.py`
— `ckt`, `ru`, `la`, shortest BCP-47, the same string a page writes in
`xml:lang`. It is optional and blank means *unstated*, which `check` counts as
`aliases_untagged` and never gates on; a code outside the vocabulary is an error,
because that is a typo rather than a gap. The column records the fact and nothing
infers from it — in particular an alias suppresses `lexicon_miss` whatever its
language, exactly as before.

**`check` also lists `apparatus_mentions`**: a gloss or an alias note naming a
path, a verb or a field, which a reader would be shown. A worklist that never
gates. A paragraph opening `**Open:` is an outstanding question for an editor and
is not listed; `grep '\*\*Open:'` over the store is the list of those.

**An identity is always class-prefixed.** `person:jochelson` is the man and
`source:jochelson-yukaghir` is the book he wrote; the same string names both on
the same page, and a scheme without the class could not hold them apart. The
class lives twice — as the directory and as the first half of the heading — and
`check` compares them, because a file whose role lives only in its directory
name is the shape that cost this project 18 pages.

Human-authored and tracked, so `--commit` gates every action that writes.

### entity alias ID FORM
**Does** add one alias row to an entry that exists. The form may be given as a **lexicon handle in braces** — `{Kulu'c^i}` — which is expanded to the ratified form the corpus prints; a literal form is normalized to NFD and otherwise trusted. Parses the file before writing, so a bad `--lang` or a duplicate form fails as a message.
**Reads** `edition/entities/`, `tei/` when the new form is rule-linkable, and the lexicon index only when the form is braced. **Writes** the entry, and under `--commit` every page holding the form unlinked, regenerated. **Exit** 0, or 2 on a refusal.
```
--lang CODE  the language the form is a name in, from `harness/langs.py`. Omitted means unstated, which most of the store says and which is a different claim from a wrong code
--auto {yes,once,no}  how widely a rule may link the form: `yes` every occurrence, `once` the first on each page and the rest bare, `no` never and a reader is asked on every hit [no]. On a ratified entry `yes` and `once` license a link, so the corpus pass runs
--note TEXT  the note cell, shown to a reader — what else the form means, or what kind of spelling it is. Attestation is the card's
--shared  put the row in `## aliases`, which every text reads, rather than this text's `## aliases: STEM` [off]
--commit  write it; without this the row is reported and not added
--root --json --toon --pager
```
**Note** **this verb exists for the form's fidelity and for nothing else.** A `link:` or a `within:` is a line of ASCII that a text editor sets as well as a flag would. An alias is a *native form*, and typing one is where this store gets hurt: an `i` for an `ɪ` is the corpus's largest correction family, an apostrophe for `ˊ` is one keystroke, and neither is visible in the file afterwards.
**Note** FORM and `--note` are prose under the rule for names (Conventions): `{Kulu'c^i}` for a form in a book's notation, a plain word as itself. A word the book spells two ways is two keys, so each can be an alias.
**Note** a duplicate form is refused with a message rather than left to `parse`, which refuses a form listed twice and would otherwise break the file this had just written.
**Note** **`entity new` writes no placeholder row**: with no `--alias` the table is header-only, and the first alias lands directly under it. A row with no form is refused by `parse`, note or not — `entity new` used to write `| | | no | |` so the table had a body, `parse` skipped it as too short to be a row, and 36 stood in the store claiming nothing.
**Note** **an auto form on a ratified entry runs `entity ratify`'s page pass**, for the same reason and by the same code: the rule links what the store held when the generator ran, and a licence added afterwards would otherwise link the form on no page until something unrelated regenerated it — silently, `tei validate` having nothing to say about a link a page *lacks*. The pages are regenerated (`relink.refresh_pages`).
**Note** **a row is reached by every case above its own and by none below**, so the case to key is the *lowest* the book sets — `sables` reaches the `Sables` that opens a sentence and the `SABLES` of a run-in heading, and a second row for either is not a second form but the compositor's line break entering the store. A row keyed capitalized claims only the capitalized page, which is what a proper name wants. `lookup.case_variants` holds the ladder, shared with the lexicon handles; a shape it cannot rank (`Brown Bear`) is reached only as itself. Where the exact spelling is another entity's row, the two **collide** rather than one winning — sentence-initial case is the compositor's and settles nothing, so the hit goes to a reader as a candidate and `entity check` reports the pair.
**Note** **the trigger is `auto_forms`' own answer** and not its three conditions restated. A form is rule-linkable when exactly one entity claims it, that claim is not `auto: no`, and the entity is ratified; asking whether the form came out of `auto_forms` tests all three at once and cannot drift from them. `once` licenses exactly as `yes` does — the two differ in how many of a page's occurrences take the link, which is `entities.rule_links`' business, not this one's. `licensed: false` — a collision, or an entry still proposed — means no page can change and the pass does not run. A form claimed twice is `entity check`'s to gate, and it does.

**Note** **a row goes in this text's table unless `--shared` says otherwise.** An entity is ratified once, for the workspace; what a form means is a fact about a book, so a card holds `## aliases`, which every text reads, and one `## aliases: STEM` per text, ratified by its own `- status:` line. A text's table this verb opens starts at `proposed`, whatever the entity's status: ratifying it is that text's act (`entity ratify`, run from it). A form stands in one table of a card, so a form two texts share is one row, in `## aliases` (`docs/edition.md`, "An entity is ratified once; its aliases per text").

### entity new ID
**Does** scaffold an entry at `status: proposed`. Nothing mints one ratified — a form a rule may link has to have been read by a human first, and `entity ratify` is that act. Parses the result before writing, so a bad `--within` fails as a message rather than as a file.
**Reads** — **Writes** `edition/entities/<class>/<slug>.md` under `--commit`. **Exit** 0, or 1 if the entry already exists.
**Note** **there is no `--since`.** Both stores carried one — the page whose reading prompted the entry — required on the argument that an apparatus store which cannot be traced back to a page is unauditable. That argument was right and its answer got better: the card derives *every* page the entry is attested on, from the corpus, on every load. **A `since:` is satisfied by typing a plausible ref and a derived attestation list is not**, so the field was the weaker witness while keeping out entries the book plainly contains whose attesting page is not transcribed yet. `entity occurrences --all` is where an unwitnessed entry shows now, as a row reading 0 and 0.
```
--canonical NAME  the display name, written into the heading. Not an alias unless you also pass it as one. Required
--alias FORM  a form that means this entity, added at `auto: no`. Repeatable. Raising one to `auto: once` or `auto: yes` is a separate act, in the file or the browser, because it licenses a link nobody will be asked about. A form in a book's notation is `{key}`; one no book prints, `{=…}`
--lang CODE  the language every `--alias` on this run is a name in. Left off, they are filed with the language unstated
--within ID  the entity that contains this one, `class:slug`. The atlas's whole structure, and the only thing that puts a location somewhere rather than merely on a map
--part-of ID  what this entity *belongs to*, where `--within` says where it *is*. A subgroup of a people, a work inside a larger work. Nothing drawing a map reads it; a `people:` with no geography of its own falls back along it for a bound, which is the one place the two meet
--geo MEMBER  where this entity is: a point `LAT LON`, a shape in `edition/geo/` `kind:slug`, or another entity `class:slug` whose extent it takes. Repeatable, and the field is the union of its members. Identifying a name Bogoras wrote in 1904 with a polygon a modern service returned is a human's act, which is why a shape is typed rather than matched by name — `watershed:main` and the English word are one keystroke apart. `geo list` names every shape
--authority KEY  the entry in `edition/authorities.json` this entity is the work of, e.g. `steller1774`. What puts the printed title on the card without the entry restating it
--commit  write it; without this the file is reported and not created
--root --json --toon --pager
```

### entity locate ID
**Does** set or replace an existing entry's `geo:` members, its `frame:` box, or both. **The act that puts a name on the map**, and it is a human's: a coordinate for a toponym Bogoras wrote in 1904, or the judgement that two sourced polygons are one speaker area, is an assertion about the world no rule may make. Re-parses the file before writing, as `entity new` does, and refuses a member naming a shape `edition/geo/` does not hold or an entity the store does not.
**Reads** `edition/entities/`, `edition/geo/index.json`. **Writes** the named file under `--commit`. **Exit** 0, or 1 if the entity does not exist.
```
--geo MEMBER  a point `LAT LON` — two WGS84 decimal degrees, latitude then longitude, negative longitudes west as the store's sources write them, the shift into the atlas's continuous window being the reader's; or a shape in `edition/geo/` `kind:slug`; or another entity `class:slug`, whose extent this one takes. Repeatable, and it **replaces rather than appends**: every `--geo` on one run is the complete new member list
--frame "W S E N"  four WGS84 decimal degrees, west south east north, saying where the map should look. Longitude first, unlike a `--geo` point, because it is a box; east may exceed 180
--commit  write it; without this the change is reported and not made
--root --json --toon --pager
```
**Note** at least one of `--geo`/`--frame` is required, and together is the normal case rather than a conflict. What is refused is the invocation that names an entity and changes nothing.
**Note** **`--geo` replaces the whole member list.** A flag that only appended would have no way to take a member off, so the run states the field entire and the reported `was` column joins every member it is displacing.
**Note** **`--area` is gone**, and `geo:` absorbed it. The two were one question with two spellings — a shape where the other held a point — and `parse` carried a rule forbidding a record to answer it twice. A composite `area:` is now simply several `--geo` members, and needs no canonical sorted spelling because there is no union to name.
**Note** **`--frame` is where the map looks; `--geo` is where the thing is.** It overrides whichever frame would otherwise have been derived and nothing else — `extent_of` is untouched, so an ancestor still sizes itself on the real geometry, and every member is still drawn. Two cases earn one, and both are defaults being wrong rather than missing: a container with no shape takes the union of everything beneath it, so `place:russian-far-east` reached 103°E and 41.7°N on the strength of the Lena and the Amur; a shape frames on its *parent*, which is what makes a shape mean something, but `place:chukchi-peninsula` is dense with villages and Chukotka's box packs them into a corner. A declared frame descends: the children of a framed entity frame on it, or the field would fix one page and leave every page under it drawn to the box just declared wrong.
**Note** singular ID, because the flags name one entity's fields — the same reason `proposal set` is singular. A new action rather than a flag on `entity new`, because creating an entry and amending one are different acts and `new` exits 1 on an entry that already exists.
**Note** the worklist it answers is `geo verify`'s `unlocated`.

### entity check
**Does** the store gate: every file parses, every class is known, every heading agrees with its directory and its filename, every `within:` resolves, is acyclic and has one of the four geographical classes at **both** ends, every `geo:` member resolves — as a shape in `edition/geo/` or as an entity — and no `geo:` chain cycles, no form is rule-linked (`auto: yes` or `auto: once`) for two entities at once, and every alias's `lang` is in the vocabulary, as is every lexicon link's (`[form](#lang-ckt)`, Tier-1 codes only — whether the form is attested is `annotation check`'s, this store being shared across texts). Also checks the picture ledger: an `image:` line only on a class `pictures.IMAGE_CLASSES` names, every P18 pointing at a file row, every file row complete and under a licence the card can attribute. Collisions that are not errors are reported anyway — an ambiguous form is the normal state, and the generator surfaces it as a question rather than resolving it — and so are pictures awaiting a fetch and ledger rows nothing reaches.
**Reads** `edition/entities/`, its `disambig/` card files, `edition/geo/index.json`, `edition/entity-images.json`. **Writes** — **Exit** 0 clean, 1 on any defect.
**Note** **a card file is a word, stated once** (a file under `edition/entities/disambig/`, named by its slug): `- members:` the entries it can mean, the usual first; `## forms`, a `| form | lang |` table of its spellings; `## gloss`, the account. Each member claims each form at the card's status (`entities.card_claims`), and the card is `disambig:SLUG`. Refused: a card form on an entry's own alias table, a form on two cards, a casefold variant of a card's form on a non-member's table, a member the store does not hold, fewer than two members, no forms, a `title:` that is none of the forms, a section other than those two, a link that resolves to nothing. Two contested spellings sharing a card's address with different claimants are an error until one card file lists both (`docs/edition.md`, "A contested form links to its disambiguation").
**Note** **the collision census climbs the case ladder**, because `match` does: `raven` and `Raven` on two entities meet at the `Raven` a sentence opens with, and a census keyed on the spellings an editor typed calls such a store coherent right up to the page it is not. Two `auto` claims meeting one rung up are the same error they are at a form. Reported **once, at the rung where the claimants first meet** — a variant that merely re-spells a collision the store already holds is not a second one, and `rows` names the spellings that met where the variant is not itself a row. Two rows of *one* entity meeting is one claimant and no collision.
**Note** a `geo:` member **resolving** is gated here and everything *geometric* is `geo verify`'s. Resolution is a fact about names, like `within:`; whether a child's shape actually falls inside its parent's is a fact about two delineations, and a gate there would reject true rows on the strength of a coarseness the source declared in advance.
**Note** **the three edge kinds are walked separately** — `within:`, `part-of:` and `geo:` — so a cycle message names the field a reader has to go and edit. A cycle that *crosses* two of them is deliberately not gated: `extent_of`'s path guard makes it terminate rather than hang, and an error naming no single line is one nobody can act on.
**Note** **`within:` is geography's alone.** It answers what terrestrial thing contains this one, which `geo verify`'s nesting check can test and the atlas walks. What a thing belongs to is `part-of:`; whose extent it takes is a `geo:` member. Two peoples were filed inside a village to borrow a box, which cost them their place in their own ethnicity's extent.
```
--root --json --toon --pager
```

### entity list
**Does** every entry — id, status, canonical name, alias and auto-alias counts. Proposed first: the list is read as a worklist more often than as a census.
**Reads** `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### entity show ID...
**Does** whole records, aliases included; the gloss is left to the file.
**Reads** `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```

### entity rename OLD NEW
**Does** move an entity to a new identity: the file, its heading, every `within:`, `part-of:`, `geo:` and `[[wikilink]]` in the store that names it, every `attaches:` and `[[wikilink]]` in `edition/annotations/`, and every `@ref` in a **`tei/` page**. With `--canonical`, files the old display name as an alias — `detectors.entity_forms` splits canonicals into the corpus's proper-noun dictionary, so retitling without it would drop the book's own spelling out of the dictionary and start reporting it as a transcription candidate. Skipped where the entry already lists the form, since `parse` refuses a form listed twice.
**Reads** `edition/entities/`, `tei/`, and `gt/ocr/` + `gt/zones/` for the pages it rebuilds. **Writes** the moved file, every re-pointed entry and annotation, and every page holding the old ref, regenerated, under `--commit`. **Exit** 0, or 2 on a refusal.
```
--canonical NAME  the new display name; the old one is filed as an alias
--commit  write it; without this every edit is reported and none is made
--root --json --toon --pager
```
**Note** **the pages are regenerated, never rewritten.** Every page in `tei/` is the generator's, so editing one would only race the next run. An `@ref` asserts "this string names that entity", and a rename changes neither side of it, only the spelling of the pointer — so leaving the pointer behind is what would break the assertion, since the ref would resolve to nothing, which `tei validate` calls worse than no ref at all.
**Note** **so it runs the generator**, on exactly the pages holding the old ref, once the store has moved. Scoped by the refs already found rather than through `relink.refresh_pages`, which asks `occurrences` for pages holding an *unlinked mention*: the right question after a ratify and the wrong one here, where the pages are known by name and an already-linked mention is precisely what has to be reached. A page that cannot be rebuilt — no `gt/ocr/` — is reported still out of date rather than raised.
**Note** the class may change **only where the `<name @type>` does not**. What a page asserts is its `@type` — a reader saw a place-name — and whether that name denotes a point (`place:`) or a region (`land:`) is a fact about the store that no page ever recorded, so a move within one type leaves every page true. Across types it is refused: `place:` → `water:` is toponym to hydronym, the ref would contradict the type beside it, and that is a re-reading of the page rather than a rename. In practice the licence is exactly `place:`↔`land:` and `water:`↔`river:`, which is the split the geographical classes were made by; the 54 entries were migrated through this verb, one invocation each.
**Note** this is cheap only while the corpus holds few `@ref`s. It is the verb that makes an identity decision reversible, which is why the modern-romanization pass could be made at all.

### entity sigla
**Does** carries `Authorities Quoted`'s printed sigla onto the `source:` entries — as the entry's name, and as alias rows. **The siglum is how the book names a work**: a footnote sets `Maydell, I`, and the entry was called `Maydell 1893`, a string printed nowhere in the volume. Adds and renames; never removes a row a human wrote.
**Reads** `edition/authorities.json`, `edition/entities/`. **Writes** the `source:` entries under `--commit`, plus every page an added `auto` form links, exactly as `entity ratify` does. **Exit** 0.
```
--commit  write them; without this every change is reported and none made
--root --json --toon --pager
```
**Note** **the name is `[Cited, MAYDELL, I, II.]`'s and the aliases are its spellings.** A two-volume work is one work, so the name joins the volumes; the aliases split them, because a footnote cites one volume at a time. Each volume yields two rows, comma and no comma — `Maydell I, p. 331.` and `Maydell, I, pp. 627-680.` sit in the same apparatus, which is the fact `parse_citation` was built around, so the comma carries no information and both spellings are the store's.
**Note** **a bare surname is raised to `auto: yes` where no other entry claims it, and never renames.** Where a `person:` claims it too (`person:wrangell`), the alias table cannot decide — an alias is a context-free string match — so the row stays `no` and `citations.py` links `Wrangell, p. 338` on the locator. Where the book only ever quotes the man there is no person entry (`docs/edition.md`), the surname is the work's alone, and an existing row at `no` with an empty note is raised; a row carrying a note is a ruling and stands. The rename follows from what a siglum is worth as a heading rather than from ambiguity: `Maydell, I` says which work, `Steller` does not, so a surname never renames. `Boas, Central Eskimo` is claimed by one entry, so it links whole by the ordinary alias rule with no citation evidence needed.
**Note** `auto` is `yes` only where nothing else in the store already claims the form — `entity check`'s own rule, applied before the row is written rather than left for it to catch afterwards.

### entity ratify ID...
**Does** `proposed` → `ratified` for the entry and for this text's alias table (`## aliases: STEM`), whichever was still proposed, **and regenerates every page that ratification licenses a link on**. The entry's status is the workspace's; the table's is this text's, so ratifying from one book licenses no other book's rows. **The human act**, and the only thing that lets a rule link the entry's forms without asking — so it means the entry has been read against the pages it claims, not that it looks plausible.
**Reads** `edition/entities/`, `tei/`. **Writes** the named files and every page that gained a link, under `--commit`. **Exit** 0.
```
--commit
--root --json --toon --pager
```
**Note** the page pass is why this is one act and not two. `tei generate` links every auto form the store held *when it ran*, so an entry ratified afterwards would leave plain text on every page built before, invisibly, because `tei validate` re-derives the links a page *has*. Both directions are checked: validate reports the gap as a worklist line, and this closes it.
**Note** **the pages are regenerated, never relinked in place.** A page carries the generator's own questions beside its text, so applying the link without answering the comment would leave a fresh `<rs>` next to a note saying no rule may write one — two halves of a file contradicting each other with neither marked stale. `tei generate` rebuilds both from the same store in one pass, scoped to the pages holding an unlinked mention of the entity rather than sweeping the corpus on every ratify. A page that cannot be rebuilt — no `gt/ocr/` — is reported still out of date rather than raised: ratifying an entry is not the act that should fail because a derived file will not build.
**Note** without `--commit` the page rows are a preview of what ratifying would apply, computed against the store as it would be.
**Note** **a card's id ratifies its account** (`disambig:tannit`): the card file's `- status:` goes `proposed` → `ratified`, one status for the card and not one per text, since an account licenses no rule. No page follows, and a card with no file is refused before anything is written. The card's button in the browser is the same act.

### entity occurrences [ID...]
**Does** where an entity appears, by two routes: the `@ref` links already in `tei/`, and the alias hits nobody has linked. The second is the interesting half — a large unlinked count on a ratified entity means pages generated before the entry was ratified, and `tei generate` will link them on the next run. Measurement; never gates.
**Reads** `edition/entities/`, `tei/`. **Writes** — **Exit** 0.
**Note** **`tei/`, every page.** `entities.occurrences` takes its page list from its caller; this action and the reading view pass the same one.
```
--all
--root --json --toon --pager
```

---

## geo

The compiled shape store at `edition/geo/` — watersheds, language areas and the
coastline the atlas draws — and the geometry checked against the hierarchy a
human authored.

**The store is built by `tools/build_geo.py`, not by this group.** Its sources
live outside the repository (`scratch/`, which is gitignored, and a symlink into
a download directory), so the compiled store is **tracked** and nothing here
writes. That is the split `scans/` has: a `tools/` script builds from what only
one machine holds, the harness reads what is committed. `edition/geo/SOURCES.md`
is the provenance record and carries the one licence condition — Asher 2007 is
CC BY 4.0, so its citation is in the corpus `teiHeader` as well.

**A shape id is `kind:slug` and a kind is never an entity class.** `langarea:`,
not any live entity class: an entity file carries `within: place:chukotka` two lines from
`geo: langarea:chuk1273`, and a reader who cannot tell the two apart by looking
is one keystroke from a `geo:` that borrows an entity's extent by mistake.
`entities.parse` refuses a kind that collides.

### geo bounds ID...
**Does** the bounding box of each named region and their union — **the measurement a `frame:` is written from**. Takes entity ids and shape ids in one list. An entity's box is `geo.extent_of`: the union of its own shapes and points, the entities its `geo:` names and everything beneath it, which is what the atlas frames on; a shape's is the polygon's own. The union row carries `span_lon`/`span_lat` and a `frame` field spelled exactly as `entity locate --frame` takes it.
**Reads** `edition/geo/`, `edition/entities/`. **Writes** — **Exit** 0.
```
--margin DEG  degrees added on all four sides of the union
--root --json --toon --pager
```
**Note** the two vocabularies are told apart **by their prefix, with no flag**, and that is decidable only because a shape kind may never be an entity class — the rule `entities.parse` enforces so that a member spelt `kind:slug` cannot quietly read as an entity reference. The invariant pays for itself here.
**Note** `--margin` is **content, not breathing room**: `geomap.js` already pads a drawn map on every side, so this answers the different question of how much more of the world to show. Degrees rather than a percentage, because a percentage of a box 60° wide and 20° tall is two distances and the caller would have to know which.
**Note** longitudes are the store's shifted window — the same one `--frame` and `frame:` read — so the printed string pastes straight through.
**Note** an id with no extent is a **row reading null, not a silence**, and it does not enter the union. `place:cape-prince-of-wales` is named by the book and located by nothing, and it is the east edge of `place:northeast-siberia`'s frame: that edge was estimated by hand, and a tool that dropped the row would have made the estimate look like a measurement. An unknown id says which vocabulary it was looked for in.

### geo list
**Does** every shape in the store — id, kind, name, point count, area, source, and the entity that claims it. **Also the absences**: four speaker areas this edition sought in Asher 2007 have no polygon there — Siberian Yupik, Chuvan, Kerek and Tundra Yukaghir, two of them (`ypk`, `xcv`) Tier-1 codes — and they are rows here rather than silences, because an entity pointing at nothing and an entity nobody has got to yet look identical from outside.
**Reads** `edition/geo/`, `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```
**Emits** `scope` (`shapes`, `claimed`, the longitude `window`, `absent`, `composites`), `shapes`, `composites`, and `absent`.
**Note** **a composite (several `geo:` shapes on one entry) counts as a claim on each of its members.** A union is a fact about `edition/entities/` and this census is a fact about `edition/geo/`, so the unions are listed after the store's own rows and never among them — nothing mints a shape by naming one.
**Note** **the `absent` block holds two kinds of absence and says which.** It began as "a Tier-1 code Asher 2007 draws no polygon for"; it now also holds a feature no gazetteer in hand carries at all — Bering Strait, which is in neither Natural Earth layer at 10m. A row therefore carries `sought` and `source`, what was looked for and where, so the second is not read as the first.
**Note** longitudes are normalized into `[60, 420)`, so anything above 180 is west of the antimeridian and Chukotka runs continuously rather than tearing from +179 to −179. It is what lets every planar operation downstream treat a meridian-spanning shape as an ordinary one.

### geo verify
**Does** the geometry against the authored hierarchy, and the hierarchy against itself. Six reports, none of which gates.
**Reads** `edition/geo/`, `edition/entities/`. **Writes** — **Exit** 0.
```
--root --json --toon --pager
```
**Emits** `scope`, `nesting`, `meridian`, `containment` (one row per child/parent pair that both carry a shape), `shared`, `unclaimed`, `unlocated`.
**Note** `meridian` **is the one finding here that is about the drawing rather than the world.** A publisher cutting a shape at 180 leaves two halves and `build_geo.prepare` welds them — when they meet. Natural Earth's 10m Wrangel Island left its halves 0.011° apart and its Bering Sea flush but unmerged, so the store held two rings where the world has one thing, and `geomap.js` draws one stroked path per ring: a line down the middle of the shape, on every map that drew it. Nothing measured it; a reader found it by looking at the atlas. A ring that *crosses* 180 is welded and is the healthy case; a shape with more than one outer ring **ending at** the meridian is cut into pieces. One such ring is not reported — `langarea:chuk1273` stops where Asher drew it, with nothing to weld to — and composites are not walked, since `people:chukchi` abuts two shapes at 180 by a decision `SOURCES.md` records.
**Note** `nesting` **needs no geometry**, which is why it comes first: it speaks about every `within:` in the store, where `containment` can only speak about the pairs both of whose members somebody drew. A row is a `within:` whose two classes cannot both be true — a child under a `place:`, which is a point and contains nothing, or a settlement or drainage basin under a `water:`, which is open water. `land:` under `water:` is **not** a row: an island in a strait is exactly that and has nowhere else to be filed. `geo.NESTING` carries the table and the argument.
**Note** `unlocated` **is `unclaimed` from the other side** — entities inside a subtree the atlas can draw that carry no `geo:` **or `frame:`**. A frame settles a row as surely as a shape does: it is an authored statement of where the map should look, written in exactly the cases where the derived box was wrong, so listing it asks for work already done. `unclaimed` says what the store has that nobody points an entity at; this says what the tree names that nothing puts on a map, which is the worklist a human supplying coordinates actually has. `entity locate` answers a row of it. Scoped by the tree rather than by class, because every person and source in the store is unlocated and always will be, and a worklist mostly made of rows nobody will act on is one nobody reads. `wants` distinguishes an entity that needs a coordinate from one already framed by its members — asking for a boundary for Chukotka is exactly what the atlas refuses to do.
**Note** it is **scoped to located subtrees and so has a blind spot**: a geographical entity with no `within:` and nothing located beneath it is on no subtree the atlas can draw, so it appears here not at all, and is invisible to the atlas for the same reason. `tools/gazetteer.py propose --unlocated` takes the wider set — every `place:`/`land:`/`water:`/`river:` entry with no `geo:` or `frame:` — which is what a human filling the store in actually wants.
**Note** **containment names the pair, never a culprit.** A basin delineated from a tributary's outlet is contained in its trunk's by construction, so this is a real second witness on the river chain — but a disagreement says one of two authored facts is wrong and the geometry cannot say which.
**Note** **the reading respects the source's own declaration of precision.** The delineator reverts to a coarse DEM above 50,000 km² and says so in the file; a coarse parent's boundary wanders by tens of kilometres, and a true tributary measured against one lands at 0.70–0.87 rather than 1.00. Measured on the real shapes: relations the book and the map both support land at 0.68–0.82, and a river paired with a basin it has nothing to do with lands at 0.00–0.11 — so the floor sits in the gap, and `coarse` names the member that put it there.
**Note** a shape two entities claim is legal and reported — a people and a subgroup inside it may both point at one Asher polygon, and forcing a choice would be this edition deciding something the source does not. Nothing in the store shares one today: every case was a `language:` entry duplicating its people's claim, and that class is retired.

---

## annotation

The editor's own voice over the book: one markdown file per annotation at
`edition/annotations/<class>/<slug>.md`, identified as `class:slug`. Everything
else `edition/` serves is the book or a handle on the book; this is the one store
where the editor speaks as the editor.

**Two classes, and the class is the placement.** A `notice` renders *above* what
it attaches to — retrospective context, or a correction, put in front of the
reader before they meet the text. A `supplement` renders *below* — further
material, mostly on the web, offered after the reader is done. Nothing authored
says which: `annotations.ANNOTATION_CLASSES` maps the class to the placement
once, so no file and no template can disagree with the directory a file sits in.

**Attachment is declared on the annotation, never on the target.** One file
carries the whole join, so adding a notice touches no page, no entity and no
`toc.json` entry, and the authored order of `attaches:` survives to become the
"attached to" list a reader sees. A target is namespaced — `page:PP-NNN`,
`toc:ID`, `entity:class:slug` — because every resolver, the gate and `coverage`
all want one ordered list of targets rather than three fields merged back into
one at parse time.

**`status:` gates attachment, not the annotation's own page.** A `proposed`
annotation is served at its own URL, with its status pill, and attaches to
nothing. The asymmetry is the point: an entity card is reached by a click, but a
notice is the editor's voice inserted at the top of the artifact *unasked*, and
rendering an unratified one there would be the edition asserting something no
human signed. Reviewing it before ratifying is what the standalone page is for.

**The prose points into the links table by alias.** A `## links` row carries
`alias | url | title | note`, and `[[melodiya-1974]]` in the summary or the long
text resolves to it. An alias never holds a colon and `entities.WIKILINK`
requires one, so `[[people:mongoloids]]` is an entity and `[[melodiya-1974]]` is
a link, decidable by shape and never by guess. The table is the record and the
prose refers to it, which is the entity store's own arrangement applied to URLs.

**An annotation may carry one picture**, a file the repository keeps, above its
summary: `- image: file:edition/images/<file>`, `- image-source:` (the record's URL)
and `- image-caption:` (the credit), all three or none.

Human-authored and tracked, so `--commit` gates the three actions that write.

### annotation new ID
**Does** scaffold an annotation at `status: proposed`. Nothing mints one ratified, and until it is ratified it attaches to nothing. Parses the result before writing where any target was given, so a bad `--attach` fails as a message rather than as a file the next `check` has to explain.
**Reads** — **Writes** `edition/annotations/<class>/<slug>.md` under `--commit`. **Exit** 0, or 1 if it already exists.
```
--title NAME  the display title, written into the heading. Required
--attach TARGET  what this annotates: `page:PP-NNN`, `toc:ID` or `entity:class:slug`. Repeatable
--commit  write it; without this the file is reported and not created
--root --json --toon --pager
```
**Note** the scaffold writes `(unwritten)` into both prose sections, as `entity new` and `lexicon new` do. It attaches to nothing until a target is given, and `check` refuses that state — which is the worklist row, not a defect in the scaffold.

### annotation attach ID TARGET
**Does** add one target to an annotation that exists, or drop one with `--remove`. Re-parses the file before writing.
**Reads** `edition/annotations/`. **Writes** the named file under `--commit`. **Exit** 0, or 2 if the annotation does not exist, or if `--remove` names a target that is not attached.
```
--remove  drop the target instead of adding it
--commit  write it; without this the change is reported and not made
--root --json --toon --pager
```
**Note** **one target per call, and this is the one place this group is deliberately more verbose than `entity locate`.** That verb's `--geo` replaces the whole member list, over two or three members. An annotation carries ten or fifteen attachments, and a flag that replaced the list would let a single typo drop fourteen of them with nothing but git to witness it. The `was`/`now` columns print both lists whole.
**Note** singular ID and singular TARGET, because the call names one edit to one file — `proposal set`'s reason. Neither positional is a page ref, so the plural-ref rule does not reach them.

### annotation check
**Does** the store gate: every file parses, every heading agrees with its directory and its filename, no two files claim one identity, no `.md` sits outside a class directory, every `attaches:` resolves — an id in `edition/toc.json` for `toc:`, an entry the entity store holds for `entity:` — every annotation attaches to at least one thing, every `## summary` is present and non-empty, every `image:` is a kept file with its source and caption, every `## links` row can render as a markdown link, and every `[[wikilink]]` resolves. A lexicon link, `[form](#lang-ckt)`, must name a Tier-1 code and a form `gt/ocr/` attests.
**Reads** `edition/annotations/`, `edition/entities/`, `edition/toc.json`, and `gt/ocr/` when some prose links a form. **Writes** — **Exit** 0 clean, 1 on any defect.
```
--root --json --toon --pager
```
**Note** **a `page:` target is gated for shape and never for existence.** `norm_ref` refuses a bare integer and folds `1-55` and `1-055` into one attachment, so a ref cannot name two leaves or none. Whether the leaf *exists* is not asked here: there is no leaf universe a clone can read — `scans/` is derived and ignored — and the per-part maxima are a fact `seam.next_ref` declines to write down twice, on the ground that a number in two places is a number that will drift. `annotation coverage` reports an unknown ref, where the folio index is being read anyway.
**Note** **a section attachment that reaches no page is not a defect.** It is the unwitnessed-folio problem, `coverage` measures it, and failing here would make an editor delete a correct attachment to quiet a gate.
**Note** **`[[notice:…]]` is refused with its alternative named.** An annotation reference looks exactly like an entity reference, and `edition_ui._entity_link` knows one store — it would render as a dangling entity link in the reader's prose, silently. The message says to write a markdown link to `/edition/annotation/<class>/<slug>` instead. Teaching that function a second store is a change of its own: its whole safety argument is that its rule set is closed.
**Note** a `## links` row nothing in the prose references is reported and never gated. A shelf is allowed to hold more than the summary discusses.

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

### annotation ratify ID
**Does** `proposed` -> `ratified`, and **this is the act that makes an annotation attach to anything**. It means the text has been read against what it will appear over.
**Reads** `edition/annotations/`. **Writes** the named files under `--commit`. **Exit** 0.
```
--commit  write the change
--root --json --toon --pager
```
**Note** through `annotations.set_status` and never a substring replace. `_FIELD` accepts `- status:proposed` with no space and fields are read only above the first `##`, so a literal search can land inside the long text — rewriting that prose, leaving the status alone, and reporting a ratification that did not happen. `lexicon ratify` carries the same note because the bug was found there first.

### annotation coverage
**Does** which leaves each annotation actually reaches, and by what route: `pages` are the leaves a `page:` target names directly, `via_section` the leaves a `toc:` target reaches through a witnessed folio. Reports; never gates.
**Reads** `edition/annotations/`, `edition/toc.json`, the named universe store, and the folio index — `tei/`, the apparatus stores, and running titles over the OCR store. **Writes** — **Exit** 0.
```
--id ID  one annotation, `class:slug`. Repeatable; omitted means every one in the store
--refs  list the refs each annotation reaches instead of counting them, so a row is a worklist rather than a notification
--universe STORE  the store whose refs are the denominator [mz/ocr]
--root --json --toon --pager
```
**Note** **`unwitnessed` is a bound and not a miss.** Placing a leaf in a section runs `ref -> folio -> toc ids`, and without a witnessed folio a leaf cannot be shown to fall inside the attached section *or* outside it. So the set a section attachment misses is not computable at all — only its size is. A column read as "pages this annotation misses" would be a confident guess wearing a count. It is `0` for an annotation carrying no `toc:` target, because the question does not arise there.
**Note** **nothing interpolates a section's page range.** `page_start` is monotonic and scan refs are monotonic within a part, so a range between two ToC entries looks derivable; `state.toc_containing` refuses an unknown folio on purpose, and a notice appearing on a page nothing placed would be indistinguishable from one appearing on a page that was.
**Note** the denominator is named rather than implied, because every count here is against one store's refs and a number whose denominator is unstated describes nothing.

---

## edition

The reading view. Its own group rather than an action under `tei` or `entity`,
because it is over neither one: the page, the entities it links and the raster it
was read from are three stores, and the point of the view is that they are in one
place.

### edition serve
**Does** open the reading view on 127.0.0.1 — the edition's TEI in a main column, a stack of entity, note, map and scan cards beside it, plus the encyclopedia, its audit queue, and `/atlas`: the `within:` hierarchy as a navigable tree with each node drawn inside its parent's extent. Shows every page `tei generate` has built into `tei/`; what is still unsettled inside a page is marked span by span, on its `@resp`. Ratifying an entry in the browser writes `edition/entities/` without `--commit`, as the other editors write their stores — the click is the human act, the store is tracked, git is the witness — and every write is rolled back if `entity check` would fail on the result. Blocks until the page or ctrl-c stops it.
**Reads** `tei/`, `edition/entities/`, `edition/geo/`, `scans/`. **Writes** `edition/entities/` on an explicit click. **Exit** 0.
**Note** the atlas is **scoped to located subtrees** — a root is an entity with no `within:` that has somewhere to put on a map, itself or below it — otherwise every person and source in the store is an atlas root. A node with no `geo:` is framed by the union of what lies beneath it, and the map says so: no source draws a boundary for Chukotka, and a frame is a viewport rather than a claim.
```
--port N  this editor's door onto the shared server [8734]
--no-open  do not open a browser; print the URL and wait. For a headless run, and for the tests
--root --json --toon
```

### edition build OUT
**Does** write the reading view to `OUT` as a static site: every page a reader can reach from the index, the `/partial/` fragments the stack and the previews fetch, the scans, crops and speech those load, and for every redirect a stub that forwards with its fragment. Rendered through the routes `edition serve` mounts, so the site is the served output and not a second rendering of it. Search and the ratify button are left out — a host serves files.
**Reads** what `edition serve` reads, `scans/fig-crops/` and `mz/page-img/` for the pictures, and `espeak-ng` on the host for the speech. **Writes** `OUT`, cleared first (derived: no `--commit`, `fig crops`'s precedent), and refuses before deleting anything if `OUT` holds the text, or is not empty and carries no `.edition-build`, the mark a build leaves. **Exit** 0 clean / 1 on any refused row.
**Note** **it crawls from the index; the stores do not seed it.** What a page links to, and what its scripts build out of `data-` attributes (`build._derived` states each rule), is what gets written. The stores are read afterwards, to name what exists and was **not** reached: an entity, annotation, run or lexicon form nothing links to is an orphan row, which a site seeded from the stores would publish and so hide. Nothing is written for an old address: there are no in-links to forward.
**Note** the refused rows: **a file name outside lowercase `[a-z0-9._/-]`** (`addresses.SAFE`), page or static file alike; a link that answers with no page (a locator's refusal *is* a page, and is written as one); a query string a host ignores; a binary at an address with no extension; and two addresses landing on one file. Every address is written by `harness/addresses.py`, so one outside the alphabet is a writer that went around it. Lowercase means no two names fold together on any disk, and nothing needs encoding, so a link has one spelling: a build lands on any filesystem, a Windows checkout or an epub container unchanged.
**Note** two builds of one tree are byte-identical, at any `--jobs` — the crawl is breadth-first over sorted links, a pooled one takes its workers' answers back in the order it handed them out, and nothing written carries a time — which is what lets a refactor be checked by rebuilding and diffing.
```
OUT            the directory to write the site into
--base PATH    the path the site will be served under, which every link names [/workspace/text, from the folders]
--jobs N       worker **processes** for the crawl; 1 crawls in this process and builds no pool [cores, capped]
--root --json --toon --pager
```

### edition runs
**Does** the page-runs the reading view serves as one document instead of a leaf at a time — the printed Contents, List of Illustrations and Authorities Quoted, and each chapter — plus a census of what every leaf outside the transcription tracks was ruled, one row per leaf and per editor's leaf, and everything wrong with the declarations. Six scans of List of Illustrations are one printed list, and serving them as six pages is serving the binding rather than the book. Reports the folio count too: every folio link a run renders goes through the index, and that number says how much of the book the locator can reach at all.
**Reads** `edition/runs.json` and each run's `source`, `edition/toc.json`, `gt/zones/` split lists, `tei/`, `gt/ocr/`, `edition/page-img/`, `scans/`. **Writes** — **Exit** 0 clean / 1 on a declaration that cannot be true.
**Note** **a chapter's span is derived, not declared** (`chapters.py`): from the leaf its `<milestone unit="chapter">` stands on in `tei/` to the leaf before the next chapter's, and to a part's last text leaf for the last chapter in it. A leaf carrying text above the head is in both chapters. It is checked for what can be wrong with a derivation rather than a declaration: an opener missing or found twice (`chapter-no-opener`), which also leaves the chapter before it unended (`chapter-no-end`), an opener out of the ToC's order (`chapter-out-of-order`), a head with the next chapter's straight after it, which leaves it no text (`chapter-no-text`), and a chapter claiming a declared run's leaf or id. An underived chapter's leaves stay served one at a time. A derived chapter is served at its name, `/chapter/xii/religious-ideas`, and by number at `/chapter/xii`, and two headings whose titles no ancestor tells apart share no fragment: both keep their toc id and each is a `fragment-collision` error (`docs/edition.md`).
**Note** the fatal set: a run over a leaf not ruled `apparatus` (`not-apparatus`), a leaf ruled `apparatus` that no run names (`apparatus-not-in-run`), a ref that is no scan, a span that is discontiguous or that two runs both claim, a run that names no leaves (`empty-run`), a `kind` with no renderer, a `toc_id` that names no Contents entry (`unknown-toc-id`) or that two runs claim (`duplicate-toc-id`), a span its own store contradicts, a run leaf the store records no entry for (`unwitnessed-leaf`), two pages claiming one folio **at the same rank**, and an editor's leaf that names no page (`leaf-not-a-page`), is for a page still in the tracks or is a different shape from the scan (>0.5% aspect). A folio two witnesses of *different* rank disagree on is a **warning**: rank resolves it, and the disagreement is usually a misread running title worth seeing rather than a fault.
**Note** **`apparatus` is checked in both directions, and only one of them used to be.** A run's leaves must be ruled `apparatus` rather than merely be out of the transcription tracks: a plate in a run would render as a list of entries it does not have, and the looser test could not say so, a plate having left the tracks exactly as the Contents did. The other direction is new — the kind promises the leaf's content is held parsed somewhere and the run is what names which store, so a leaf ruled `apparatus` with no run has a promise and no reading behind it, and falls back to a bare scan.
**Note** `leaf_kinds` is the census — one row per `zones.LEAF_KINDS` member and how many leaves carry it. **Measurement, never a gate**, and it is the frame the rest of the report is read in: a run is a span of `apparatus` leaves, so how many of each kind exist is what says whether the runs cover what they should.
**Note** `plates_located` is a **measurement and does not gate**: a plate carries no number on its own leaf, so `figures.by_plate` derives it by matching the printed list's abbreviated caption against the keyed under-figure one. What would be wrong is a plate resolving to two leaves, and that resolves to none by construction — the reading view then prints it plain.
**Note** **three statements of one span, and they are not all checked the same way.** `runs.json`'s `refs` and the store's own `source.refs` must **agree** — both are declarations about the printed section, and a disagreement means one of them is stale. The per-entry `ref` fields are checked in **one direction only: the run demands full presence, and the store may hold more.** Every leaf a run names must carry at least one entry (`unwitnessed-leaf`), because a run declaring a leaf its store says nothing about renders an empty apparatus page and nothing else could report it. An entry naming a leaf **outside** every run is not a fault: Authorities Quoted is an open list, folio 9's asterism admits a work printed anywhere in the book, and the chapter XXIII footnote on `3-146`/`3-147` is a second bibliography of twenty-one numbered works. Gating that direction made the run the store's boundary and forced such a record to drop its `ref` — discarding the leaf it is printed on to satisfy a check about rendering. Nothing is needed to keep it off a leaf: `entries_for` resolves the leaf to a run first and returns `[]` when there is none. A store with no per-entry `ref` **at all** is still reported unrenderable, because `entries_for` has no fallback: a leaf shows what the store says was printed on it, and attributing a whole list to one leaf would be inventing that.
```
--root --json --toon
```

### edition informants
**Does** the informant ledger — who each item was taken down from, where and when, one record per printed «Записано отъ …» line — as a census by narrator, and the store's gate.
**Reads** `edition/informants.json`, `edition/toc.json`, `data/pdf_images.json`, the shared `edition/entities/`. **Writes** — **Exit** 0 clean / 1 on a defect.
**Note** the fatal set: a record naming an undeclared narrator, a narrator no record names, a `form`, `where.printed` or `year` that does not occur in the record's `printed` line, an item that is no ToC entry, a ref that is no page of the text, two records at one `on_leaf` position, a `where.entity` the encyclopedia lacks, a `resp` outside `#llm`/`#ed`, and an item declared `unattributed` that has a record. **The parse is held to the line because `printed` is the record**: a field that could drift from the line it was read from would be a second, unchecked witness.
**Note** reported, not fatal: a record printed outside its item's span in the ToC — a misprinted ToC folio, as no. 121's was, or a misplaced item — and an item with neither a record nor an `unattributed` declaration, which is a worklist line.
**Note** a text with no ledger — a monograph has no narrators — reports an empty census and exits 0.
```
--root --json --toon
```

### edition figrefs PP-NNN [PP-NNN ...]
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

## site

The public site: every published text, under one landing page. A repo-level group,
because it has no single text to be run inside; `--root` names the repo.

### site build OUT
**Does** write the public site to `OUT`: `index.html`, the landing page (the prose in `site/landing.html`, then each workspace and its texts, with each text's page counts and the sources, then the licences, of its header), and each text whose `project.json` says `publish` at `OUT/<workspace>/<text>/`, as `edition build` writes it. `"publish": "edition"` publishes the text's `tei/`; absent keeps it off the site. `"image": {"fig": "PP-NNN/key", "caption": …, "turn": 90}` names the text's one picture — on the landing page, at the head of the text's own index, and as the link-preview image of the index, its pages, and any chapter `edition/chapter_images.json` gives none of its own (same shape, keyed by ToC id, served at `<base>/cover/<toc-id>-1200.jpg`), all served by the text at `<base>/cover-{640,1200}.jpg` — `turn` being optional and clockwise; a declared figure with no crop refuses the run before anything builds. An entity's preview is its map, at `<base>/map/<id>.png`, which needs `node` and Chromium on `PATH`; without them it has none, and is otherwise its own picture.
**Reads** what `edition build` reads for each stale text, `project.json` and `workspace.json`, `site/landing.html`, and the mtime of everything upstream. **Writes** `OUT`, derived: no `--commit`. **Exit** 0 clean / 1 if any text's build refused anything, which means do not upload this.
**Note** **`OUT` is never cleared.** It refuses a non-empty `OUT` without `.edition-site`, the mark a site build leaves, and an `OUT` inside a text, a workspace or `harness/`. Each stale text clears only its own folder. A folder holding `.edition-build` that no text publishes now is removed and reported `withdrawn`; a folder without that mark is left alone.
**Note** **a text is fresh** only with a `.edition-built` stamp, which only a build with no refused row leaves, recording this run's base and drafts, and with every upstream path strictly older than its `.edition-build` mark, which goes down before the build reads anything. A tie rebuilds. **Upstream** is the whole text less `train/` and `pdfs/`, its workspace less `models/` and the other texts, and `harness/` less `tests/` and `harness/web/static/`, plus `uv.lock`; `__pycache__` never counts. Directories count, so a deletion is seen. `harness/web/site.py` says why the set is that wide. No render reads `harness/web/static/`, so a fresh text takes a new copy of it each run and an edit there rebuilds nothing; a file gone from it does rebuild, since a page may still link it.
**Note** what the rule cannot see, for which `--force` is the answer: a file put back with an old mtime (`cp -p`, `rsync -t`), a site directory copied without its mtimes, and `espeak-ng` on the host. `git checkout` stamps the present, so it is seen.
**Note** the rows are `built` (with why), `fresh`, `refused`, `unpublished` and `withdrawn`. The landing page, `404.html`, `.assetsignore`, `robots.txt`, the root `sitemap.xml` and each text's `<base>/sitemap.xml` are rewritten every run. A sitemap lists the pages on disk less redirect stubs, `noindex` pages and `/partial/` fragments, at the address the text's header `<ptr>` gives; a text whose header gives none has no sitemap, and texts whose headers name two hosts refuse the run. `.edition-site`, `.edition-build` and `.edition-built` are the verb's own, and `.assetsignore` keeps them out of an upload. `site/deploy/README.md` says how the result goes live.
```
OUT       the directory to write the site into
--force   rebuild every published text, whatever the timestamps say
--jobs N  worker **processes** for the crawl; 1 crawls in this process and builds no pool [cores, capped]
--root --json --toon --pager
```

## translation

The edition's English translation of a text whose prose is not English (the 1900
*Materials*): `edition/translations/<stem>-PP-NNN.json`, at `#llm`, authored by the
`translator` agent and gated here. Nothing in this group writes the store. The
design is `docs/multitext.md`, "The English translation".

### translation units PP-NNN [PP-NNN ...]
**Does** the translator's input. One row per translatable block of each page's TEI (a `<p>`, a `<note>`, read through `tei_html.page_source`, from `tei/`), in page order: `src` is the digest of the block's letters as printed and the key its English is filed under, `kind` is `p`, `quote`, `footnote` or `commentary`, `text` is the source with its printed line breaks, `native` is the forms that must reach the English verbatim, `mentions` the printed words of each entity link the source carries, in order, ` | ` between them, each to be marked in the English (`translation check`). Rows with `role: context` are the last unit of the page before and the first of the page after, in the view's reading order: read for sense across the seam, never translated there.
**Reads** `tei/`, the keying rules, `review/PP-NNN/proposal.json` for the reader's `native` lists. **Writes** —. **Exit** always 0.
**Note** **a block is a unit when a letter is left once its native forms are taken out.** A line that is all native form (the Chukchi title above a Section I text) has nothing to translate and renders as printed. A `<label>` is never source: a commentary note's `21 (стр. 81).` is rendered by rule from its numbers, and a heading line the ToC's `title_en` covers. Comments are skipped by hand, `itertext` would read the generator's questions as prose.
```
--all  every page in tei/
--root --json --toon --pager
```

### translation pending [PP-NNN ...]
**Does** the pages with units missing from the store or translated from text since changed (`stale`), grouped into runs of consecutive pages, two scans' gap at most — what a batch of translators is dispatched over.
**Reads** what `translation check` reads. **Writes** — (no queue file: `review/_queue.txt` is `ocr queue`'s, and a skill names each agent's refs). **Exit** always 0.
```
--all  every page in tei/
--root --json --toon --pager
```

### translation check [PP-NNN ...]
**Does** the gate on `edition/translations/`. Errors: a file not NFD, a `ref` not the page's, a `resp` other than `#llm`, a `producer` without `agent`, `model` and `date`, a unit without `src` and `en`, an empty English, and **a native form of the unit's source missing from its English verbatim** (a form carrying `’` by its stem, `marks.stem`, so `Ку́ркыl’s` passes). Counted, never failed: `translated`, `missing` (units with no English yet) and `stale` (English whose `src` no unit has any more).
**Reads** `edition/translations/`, `tei/`, the keying rules, `review/*/proposal.json`. **Writes** —. **Exit** 0 clean / 1 on any error.
**Note** **`stale` is measurement because it is the design working.** A unit is keyed by its source's letters as printed, so a settled hyphen or an erratum leaves the English up, and a corrected `gt/ocr/` line, once the page is regenerated, orphans the English made from the old text: the view shows the source, marked untranslated, rather than English for words that are no longer there. Failing on it would make every correction a gate failure.
**Note** **`russian` counts words in plain Russian spelling left in the English** — Cyrillic with no mark of the notation (`Айванъ`) and not on the unit's native list, which is what says `терк-арм` is Chukchi where its letters cannot, which the contract romanizes or translates (the editor, 2026-12-23). Measurement and never an error: a word Bogoras discusses as a word (`зимушка`) rightly stays as printed. Each is listed under the summary, by ref and unit, since only the word can say which it is.
**Note** **The English may be paragraphed where the print is not**, by a blank line inside a unit's `en`, and the view sets each as a paragraph. The gate errors on a break outside a block of prose (`kind` `p`), on one that does not follow the end of a sentence, and on one that is not exactly one blank line. **`--breaks-only REV` is the gate on a pass that only paragraphs**: every unit's English must have REV's words, compared with all whitespace folded, and no unit may be added or dropped. REV is read with `git show`; one that names no commit is a usage error, since a typo would otherwise report every unit of every page as changed.
**Note** **an entity link passes from the source into the English, and is never found there again** (the editor, 2026-12-24). Each `<rs ref>` the source block carries is a mention (`translation units` lists them), and the English marks where each lands, `{{таньгинскій|the Taˊn˙ñɪn lad}}`: the printed words, then the English that renders them. The view links those English words to the identity and rank the source's span holds now; the alias rule does not run over English. Errors: a mention the English does not mark, a marker naming no mention left in the source's order, a marker spanning a line or holding a note, a stray `{{` or `}}`, and a marker inside a translator's note. An unmarked mention fails because the English is then behind its source's links, which an alias added since the English was made brings about; placing the marker is a light pass in place. Every other check reads the English with its markers reduced to their words, and so does an editor's note's phrase, which is never set inside a marker. **`--marks-only REV` is the gate on that pass**: `--breaks-only`'s comparison with every marker reduced to its English on both sides.
```
--all              every page in tei/
--breaks-only REV  the English must have the same words as at commit REV, whitespace aside [off]
--marks-only REV   the same, with entity markers reduced to their English on both sides [off]
--root --json --toon --pager
```
**Note** **inline notes** (the editor, 2026-12-23: locality over the foot). A translator's note is `⟦Tr. …⟧` inside a unit's `en`, after what it is about, and the gate holds it: one line, no stray `⟦ ⟧`, a Cyrillic word only as this page prints it, and a form in the notation only as this page or *The Chukchee* prints it (that book's ratified forms), so a note cites a form and never writes one. The native-form and Cyrillic checks read the English without its notes. **A note's links are explicit**, an entity description's markup and code (`[[class:slug]]`, `*em*`, `edition_ui.inline_html`): the alias rule does not run inside a note, and a `[[…]]` the entity store does not hold is an error, in a translator's note and an editor's alike. An editor's note is never in this file: `translation note` writes it to the `editorial_note` rulings, and this lists one whose phrase the English has lost (`unplaced`) or whose unit is gone (`orphaned`) — reported, since the note still shows, at the unit's end.

### translation put PP-NNN [PP-NNN ...]
**Does** installs a page's draft, `review/PP-NNN/translation.json`, in `edition/translations/`. Each unit's `en` and `note.text` names a form by its key (Conventions), which is made the form; the result is then held to what `translation check` checks. The draft is removed once installed.
**Reads** the draft, what `translation check` reads, every text of the workspace. **Writes** `edition/translations/`, with `--commit`. **Exit** 0; 1 on any error, and that page is not written; 2 where a page has no draft.
**Note** a form the stored unit of the same `src` already holds may stand as typed, so a correction can start from a copy of the stored file. A draft is the whole page: one that leaves out a stored unit the page still has is an error.
```
--commit           write edition/translations/; report otherwise
--breaks-only REV  install only if every unit has the same words as at commit REV, whitespace aside [off]
--marks-only REV   the same, with entity markers reduced to their English on both sides [off]
--root --json --toon --pager
```

### translation note PP-NNN
**Does** adds an editor's note to one unit's English, inline after a phrase of it: an `editorial_note` row in the rulings database, `ratified` as `ed` and `proposed` as a model; one a place, and a second is refused (`ruling change` replaces it). The view sets it below the paragraph its phrase is in, quoting the phrase, as **Ed.**, or, a model's draft, marked as awaiting the editor; the translation file is never touched, so no revision of the English drops it. A translator's note is set below its paragraph the same way (the editor, 2026-12-24: inline was too distracting).
**Reads** `edition/translations/`, the rulings database. **Writes** the database, table `editorial_note`, with `--commit`. **Exit** 0; 2 where the unit has no English, the phrase is not in it, or `--by` is neither `ed` nor `model:NAME`.
**Note** **`ed` writes `ratified`, a model `proposed`**, as the rulings' tables do; ratifying is `ruling ratify`. Not an annotation: those link a page to something outside it, a source or the state of a question. This is the editor's reading of the story, set where it applies.
```
--unit SRC   the unit's digest, as `translation units` gives it
--after TEXT the English the note follows; it must be in the unit's English now [the unit's end]
--note TEXT  the note's words
--by WHO     `ed`, or `model:NAME`
--commit     write the row; report otherwise
--root --json --toon --pager
```

## find

Apparatus lookups. Every one returns candidates a human then reads; none
resolves anything, and no hit is a legitimate outcome.

### find toc QUERY
**Does** ToC entries whose title matches a heading read off the page (word-set match).
**Reads** `edition/toc.json`. **Writes** — **Exit** 0.
```
--folio N  sort matches near this folio first [unsorted]
--root --json --toon --pager
```

### find folio N
**Does** ToC entries near a *known* folio — for once the printed folio has been read, not a substitute for `toc_window`'s prediction.
**Reads** `edition/toc.json`. **Writes** — **Exit** 0.
```
--span N  folios either side [4]
--root --json --toon --pager
```

### find authority [QUERY...]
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
**Note** **`next` is the command the page waits on**, with `(editor)` after it where only a human's act moves the page: `leaf queue`, `leaf mark (editor)`, `leaf publish`, `ocr predict`, `zones predict`, `zones queue`, `zones publish` or `zones edit (editor)`, `ocr queue`, `ocr publish` or `ocr review (editor)`, `ocr restore`, `tei generate`; blank for a finished page. The text's `*_publish` rulings decide which of a pair it is. Read off which files exist, so it names the step and never says the step will pass. `--tally` counts them. `zones`, `ocr` and `fig` say `llm` for work published unreviewed, and the human rungs such a page goes without are not in `skipped`.
**Note** **the English is a track off the ladder, as `zoned-exempt` is.** A text that keeps translations (the 1900 *Materials*) has a second track after `generated`: `english` is `done`, `partial`, `none` or `stale` (a unit's source changed under its English, which outranks the rest), or `unreadable` for a file that is not JSON, which `translation check` fails, with `en_missing` and `en_stale` the unit counts `translation pending` sums; blank for a text that keeps none, or a page with nothing to translate. `--tally` adds the pages in each state. It is the one column that reads contents — a unit is a digest of the text — and costs ~1.2 s over the *Materials*.
**Note** **`--all` enumerates `scans/`, not any store.** A page no store holds is the most interesting row this verb has, and enumerating a store would hide exactly those — which is also why `absent` is a stage rather than an omission.
**Note** **`generated` is the top rung**: a page in `tei/` that is `current`. `built` says how the page stands to its own files: `current`; `stale`, its text, zones or figure boxes written since; `orphan`, its text or zones gone. The last two drop to the rung their files reach, and `next` names the step. A changed ruling is not seen here, since it moves pages this cannot name without building them: `tei generate --all` rewrites whatever moved. It is the only rung one command fills corpus-wide, so a count below it at `ocr-gt` is a to-do rather than a finding.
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
**Reads** every corpus store, deduped by real path, so a file two globs reach is read once.
**Writes** corpus files in place under `--commit` — raw source, never a parsed tree, so element and attribute order cannot move.
**Exit** 1 on NFD drift, an unlicensed mark, spacing drift, or an unwritten fold (`fold_offenders`: a codepoint the text's `folds` ruling rewrites, located by line and token; `--commit` writes the sort, everywhere but `config/`). The lookalike census does **not** gate: it is a worklist needing a human ruling on what the page prints. `--commit` always exits 0. Exit 2 for nothing named, for targets together with `--all`, or for a **named path that does not exist**. **Also printed, as a closing `verdict` section** — see `proposal check`; a clean scan and one whose findings do not block but which `--commit` would still rewrite are both exit 0 and are not the same result.
**Note** **the scope is a mixed positional list**, a `PP-NNN` ref or a path, and the two never collide because a ref's shape is closed. `harness corpus normalize 1-052 edition/authorities.json` scopes to both. It was `--path`, repeatable — a required file argument spelled as a flag, which is the smell the whole plural pass came out of.
**Note** **a path is checked for existence; a ref is not.** A ref fans out to six candidate files and most pages hold only some of them, so absence there is ordinary. A path typed out names one file, and the scoped walk starts from the corpus globs and *intersects* — so a mistyped or out-of-scope path contributes nothing and reports `files: 0` under a verdict reading "clean", which is indistinguishable from having passed. The pass depends on this: `/rebuild-groundtruth` normalizes `review/PP-NNN/decision.json` before restoring, and a clean verdict over a file nobody read is the one result that gate must never give.
**Note** **a named ref covers its own `proposal.json` where `--all` does not.** The corpus sweep excludes proposals on purpose (`normalize.PATH_ONLY_GLOBS`): a proposal for an already-restored page accumulates apostrophe hits that can never be resolved, so it would be permanent noise in a corpus-wide gate. Naming the page is the same explicit act `--path review/PP-NNN/proposal.json` was, so the mid-pass protection survives the change.
```
--all        every file the corpus globs reach
--commit     write the fixes; required to touch any file, scoped or not [off]
--root --json --toon --pager
```
**Note** **`--all` is ~8 s over ~2000 files and draws two bars, one per pass.** Two rather than one for the same reason there are two tables: a single bar spanning both would present two witnesses as one. It takes no `--jobs` — the sweep was benched twice, before and after a 2.2× optimization of `unlicensed_marks`, and is GIL-bound both times (`parallel.py`).

### corpus figures
**Does** checks `gt/fig/` against itself — a FigDesc block carrying no caption text is `missing` — and against the source PDFs' own photograph placements in both directions.
**Reads** `gt/fig/`, `data/pdf_images.json`. **Not `edition/loi.json`**, which this line claimed for as long as the entry existed: `figures.reconcile` has never opened it, and the per-entry List of Illustrations check `docs/apparatus.md` describes is a hand check living in no code. Building it waits on chapter assembly — an LoI entry places a figure by *folio*, which is a question about the assembled book — and `bd show plektron-wbo` carries the reasoning and the measured state.
**Writes** —
**Exit** 1 if `missing` is non-empty. The counts alone never decide it: 250 pages was once the expected total *and* wrong in two compensating directions at once.
**Note** **the PDF section is a third store, and the only one no person and no model wrote.** `unaccounted` names a photograph the scanner separated out that no keyed picture overlaps; `unkeyed_photo_pages` is the same fault one level up, a page carrying photographs with no figure ALTO at all. Both are 0 today over 371 photographs, which is the completeness of the figure keying stated against evidence rather than against a count. `line_art_pictures` is the reverse direction — 21 keyed pictures the PDF never separated out, because the scanner left them in the bitonal master — and **never gates**: line work in the type layer is ordinary. `loose_boxes` reports rects lying well outside their boxes and never gates either; see `fig check`'s `picture-outside-boxes`.
```
--root --json --toon --pager
```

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
**Note** **every gate that reads a notation table reads this**, and nothing reads a module constant: `corpus normalize`'s licence and lookalike checks, `tei validate`'s Tier-1 greps, `ocr restore`'s refusal, `proposal check`, `proposal marks` and the transcription detectors all take the text's `Rules`. A file a workspace shares — `../edition/entities/` — is judged by the workspace's rules alone, never by whichever text ran the scan.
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

## fig

The figure and caption track in `gt/fig/`: one `GraphicZone` per picture and one
`GraphicZone-FigDesc` per caption, **freely-placed rectangles** rather than the
zone track's fixed-width bands of the measured column. The caption *text* is not
here — it is adjudicated onto its own FigDesc block, keyed by the last field of a
block id, and `harness corpus figures` is what reconciles the two stores.

Its own group rather than actions under `zones`, because the geometry regime
differs: a zone's x comes from the page's column and a hand-drawn width would be
a lie the trainer learns, while a picture's x is exactly what a human saw. The
two tracks share one editor and one keyboard (`harness zones edit`); they share
no geometry, no split lists and no exemption files.

**There is no view over `gt/fig/` and `mz/fig/`**, deliberately. A consumer of
figure geometry reads `gt/fig/`, or `llm/fig/` where the text publishes it
unreviewed, and never `mz/fig/`; the one thing a view would buy is the one thing
that must not happen: `zones blot`
painting `scans/w-figs-blotted/` from *machine* figure claims, and the zone
segmenter then training on them. A proposal reaches a human through the editor,
which asks, or not at all.

### fig check [PP-NNN ...]
**Does** the gate. Named pages give their errors, warnings and exemptions in full; `--all` sweeps the store and lists only the pages with something to say.
**Reads** `gt/fig/` or `mz/fig/` per `--store`, `gt/fig/_rule_exempt.json`, the split lists, `config/zones.json`, `rulings/figure_number`, and each page's raster for its dimensions.
**Writes** —
**Exit** 1 if any page in `gt/` has an **error**, or if the figure-number patch table names a zone the store does not hold; 0 otherwise. Always 0 for `--store mz`, which is measurement.
```
PP-NNN...     which pages; several may be given
--all         every page the store holds
--store {gt,mz} which store to read [gt]
--root --json --toon --pager
```
**Note** **four errors, and the list is short on purpose.** A label the store does not declare; a `Shape/Polygon` that is not the rectangle its own bbox claims; a box off the raster; a `ROTATION` that is not a quarter turn or sits on a caption (`bad-turn`). Each is unarguable — nothing could read the first, nothing does read the second, the third describes part of a page that does not exist, and the fourth is a turn the crop cannot draw.
**Note** everything else is a **warning**: configured in `config/zones.json`, exemptable per page, never gating. `captions-lte-figures` is a fact about *this book* (414 pictures to 395 captions, and every caption-heavy page this store ever held turned out to be a segmentation fault). `picture-overlap` and `tiny-picture` were briefly written as errors, on the zone track's model, and that was importing a rule from a geometry regime that does not apply: zones partition the page and form a chain, so an overlap there is unrepresentable and can be refused, while figures are freely placed — an inset sits inside the frame it insets, two pictures on a plate may abut, and a 14×38 px box is suspicious rather than impossible. Over the migrated store the two produce exactly three findings (`1-189`, `1-334`, `2-085`), every one a real thing to look at and not one a thing the store must refuse to hold.
**Note** a corpus sweep of `gt/` also checks `rulings/figure_number`, the hand-keyed table for the figures whose number no rule can derive, and for the ones the book numbers nowhere (`docs/apparatus.md`). Each entry names picture zones on a leaf, so it is a claim about *this* store and is verified against it rather than trusted — re-box that leaf and the patch must fail, not go stale.
**Note** an exempted rule **still reports**, flagged, the way the zone track's do — a warning that vanished when excused would leave no way to notice the excuse had outlived its page. An exemption naming a rule the config does not declare is an *error*, since a typo would otherwise excuse nothing while reading as a considered judgement.

### fig delete PP-NNN ...
**Does** withdraws pages from the figure store: the ALTO, the split mark, the rule exemptions.
**Reads** `gt/fig/` and its sidecars.
**Writes** with `--commit`: removes `gt/fig/chukchi-PP-NNN.xml`, keeping one `.xml.prev` deep, and appends to `gt/fig/_journal.jsonl`. Without it, nothing.
**Exit** always 0; deleting what is not there is a row saying so, not a failure.
```
PP-NNN...     which pages; several may be given
--commit      actually delete; without it the row is a preview
--root --json --toon --pager
```
**Note** **the counterpart to the store's refusal of an empty page.** Absence of a file is how this store records "no figures here" — read that way by `zones blot`, `ocr gaps` and the reader dispatch alike — so an empty ALTO would assert the opposite of what it means, and a page whose last box was deleted has no other way to say so.
**Note** **withdrawing a block withdraws the caption on it**, the two being one file now. That is why `save_figs` refuses a geometry save that would drop a block holding ratified text unless the caller says it means to: the quietest destructive path in this store is a well-formed save that deletes every caption and breaks no check.
**Note** no `--all`, for `zones delete`'s reason and one more: a corpus form would strand all 395 hand-read captions in one keystroke.

### fig extend [PP-NNN ...]
**Does** grows keyed pictures to cover the photograph the source PDF separated out, so nothing is left of a photo outside the box that describes it.
**Reads** `gt/fig/`, `data/pdf_images.json`.
**Writes** with `--commit` **and** `--max-growth`: `gt/fig/chukchi-PP-NNN.xml` through `save_figs`, keeping the `.xml.prev` and appending to `gt/fig/_journal.jsonl`. Without both, nothing.
**Exit** always 0, except 2 when `--commit` is given with no `--max-growth`.
**Note** **union only, never intersection.** A box that stops inside its photograph leaves an antialiased rim the blot then paints around; a box *larger* than its photograph is left exactly as it is, because some figures carry line work outside the JPEG — rules, lettering, a plate border, all living in the bitonal master — and contracting onto the rect would uncover them. 85 of this corpus's 371 photographs sit inside a box already, which is that rule earning itself 85 times.
**Note** **1:1 correspondences only, and that is the scope of the verb rather than a stage of it.** The photograph must overlap exactly one picture and that picture be overlapped by exactly one photograph. 14 figures here are one photograph spanning several keyed boxes — a figure the book letters *a, b, c* under one caption — and there is no correct mechanical answer for them: unioning each part with the whole rect makes them duplicates and destroys the grouping `figure_boxes` folds on, while apportioning the rect between parts invents boundaries the source does not draw. They report as `out_of_scope` and stay there; the editor is the remedy.
**Note** **`--max-growth` has no default, and `--commit` without it is a usage error.** The ceiling is a judgement about how far a mechanical rule may move a rectangle a person drew, and a default would make that judgement silently and then let it read as the operator's. A report run prints what every box would gain and the p50/p90/max of the distribution, so the number is chosen from the evidence. Measured over the 272 that move: p50 +0.59 %, p90 +1.74 %, max +9.81 %.
**Note** **refuses any page whose growth would change which caption goes with which picture.** `_gap` pairs a picture to a caption by distance, so growing a picture downward moves it toward one; the growth is far below any plausible gap, but that is a prediction and the diff is a fact. `figures.paired` is recomputed and the page is restored if it moved.
```
PP-NNN...        which pages; several may be given
--all            every page with a photograph in the manifest
--max-growth PCT largest area increase allowed on any one picture; required to commit
--commit         write gt/fig/; without it, report what would grow and by how much
--root --json --toon --pager
```

### fig propose [PP-NNN ...]
**Does** writes `mz/fig/` proposals from the source PDF's own embedded-image placements.
**Reads** `data/pdf_images.json`.
**Writes** `mz/fig/chukchi-PP-NNN.xml` (derived, ignored). Never `gt/fig/`.
**Exit** always 0.
**Note** **`GraphicZone` only.** The PDF layer says where a *picture* is and says nothing whatever about captions, so minting a `GraphicZone-FigDesc` here would author a claim the source does not make — the one thing a proposal must not do, since what reaches `gt/fig/` is painted into the rasters the zone segmenter trains on.
**Note** **not the segmenter, and not a better one.** `fig predict` writes this store from a model; this writes it from the scanner's own MRC segmentation, the decision taken when the book was digitised about which pixels were photograph and which were type. A different kind of witness, and its processing step names `data/pdf_images.json` rather than a model so the two are never confused.
**Note** **on this book it is correctly invisible.** All 371 photographs sit on pages `gt/fig/` already covers, and the editor shows `mz/fig/` only where `gt/fig/` is absent, so nothing here surfaces. It is the first pass on a book nobody has keyed, and here it is the input to `fig extend`.
**Note** **writes master-space coordinates** — the manifest's space and the one the rasters are moving to. Until `scans/` is rebuilt that is not the space `gt/fig/` is in, so run this after the rebuild, not before.
```
PP-NNN...     which pages; several may be given
--all         every page with a photograph in the manifest
--force       overwrite an existing mz/fig/ page
--root --json --toon --pager
```

### fig crops [PP-NNN ...]
**Does** cuts every declared picture out of its raster — one PNG per `GraphicZone`, named `chukchi-PP-NNN-KKK.png` after the zone's own id suffix.
**Reads** `gt/fig/`, `scans/`, and `edition/fig-img/` to report which pictures a human has already replaced.
**Writes** `scans/fig-crops/` (derived). **Never `edition/fig-img/`.**
**Exit** always 0. A page whose box falls off the raster is a row saying so, not a crash — `fig check` is where that gates.
**Note** **no `--commit`, because the tree is derived** — `--commit` gates the authored stores, and `zones blot` is the precedent for a raster tree that writes on invocation. Named pages get their per-page rows; `--all` reports totals only, since 252 rows of mostly zeroes bury the one number that answers "did the sweep run".
**Note** **pad 0 — the declared box and not a pixel more.** The blot's rule and for its reason, which `docs/pipeline.md` records: the pad was "rejected precisely because body text sits hard against an inset figure on `1-283`". The opposite choice from `lines.line_box`, which pads `PAD_X = 56` on purpose, a line crop being for a human to read *in context*.
**Note** **one crop per box, not one per printed figure.** A union was tried first — the book calls `1-276`'s fig. 140 one figure and letters its parts inside a single caption, and the worst union measured only 1.75× the area of its parts. The output refuted it: fig. 140's two boxes are stacked at different widths, so their bounding rectangle spans the text column beside the upper one and the crop came out carrying six lines of body prose. **1.75× of area was 1.75× of page, and the page there is text.** A bounding box over boxes a human drew separately is a region no human drew. Holding a figure's parts together is the reader's job, and `figures.figure_boxes` is what groups them; every crop carries its `group` so nothing has to re-derive that.
**Note** **a crop newer than both its inputs is left alone**, `lines.write_line_crops`' rule verbatim: served as files, an unconditional re-save gives every crop a new mtime and a new `ETag` on every build, so nothing ever caches. `--force` overrides it. There is no mtime *skip* beyond that, for `zones blot`'s reason — skip policy belongs with the dependency graph, which is a sprint of its own.
**Note** **enhancement is manual, and `edition/fig-img/` is where a manual one lives.** Nothing here sharpens, denoises or upscales: a crop is the raster's own pixels inside a box a human drew, asserted by a test against a gradient. A picture somebody touches up is a new artefact they vouch for, so it goes in a **tracked** store that this verb never writes to and `figures.crop_source` resolves *first*. Editing a file in `scans/fig-crops/` instead would lose it to the next `--force` with no copy anywhere, in a tree git does not carry — this repository's one catastrophic failure, re-enacted. The `human` count is reported on every run so a rebuild can never quietly shadow the work.
```
PP-NNN...     which pages; several may be given
--all         every page the figure store holds
--force       re-cut crops that are newer than both their inputs
--out DIR     where to write them [scans/fig-crops/]
--jobs N      worker threads for the per-page raster work; 1 runs serially and
              builds no pool [cores, capped]
--root --json --toon --pager
```
**Note** **a picture that records a turn is cut, then stood upright** (`fig turns`). The crop is the picture, and a reader on a screen cannot turn the volume. A turn of 0 draws what the crop always drew, so `RASTER_VERSION` holds and the crop's provenance records `turn` instead. The page raster is never turned.

### fig turns [PP-NNN ...]
**Does** every picture that records a turn, or whose caption suggests one, and how the two stand: `open` (suggested, nobody has ruled), `ruled` (no suggestion), `agrees`, `differs`.
**Reads** `gt/fig/`, its captions.
**Writes** —
**Exit** always 0: a measurement.
**Emits** the counts, `open_refs` (the pages still open, space-separated — several refs are an itinerary, so `zones edit` takes the list as it stands), and `pictures` (ref, zone, n, turn, suggested, state).
**Note** **the record is ALTO's own `ROTATION`** on the picture's block — degrees counterclockwise the content sits at, which is the quarter turn clockwise that stands it up, so the attribute and the turn are one number. Absent is "nobody has said"; `0` is a human ruling it upright as printed. Keyed in `zones edit` on the figure track (`R`, a quarter clockwise; an arrow points at the edge it calls the picture's top), carried through every geometry save that does not mention it, and never written by a rule.
**Note** **the suggestion is a question, not a record.** A caption set on its side to its picture's right — the only sideways pairing `figures.paired` makes — implies a picture whose foot is to the right, so it suggests 90. It is drawn on the box in the editor and listed here, and moves into the store only by a keystroke. `1-154`'s fig. 35 is why: a sideways caption beside a drawing whose own lettering reads upright. `differs` is that case ruled, listed so a ruling against a witness gets a second look, never overruled.
```
PP-NNN...     which pages; several may be given
--all         every page the figure store holds
--root --json --toon --pager
```

### fig sheets [PP-NNN ...]
**Does** tiles every `GraphicZone-FigDesc` on the named pages onto contact sheets for reading — ~12 padded, upright strips apiece, each labelled with its `<ref>|<zone-suffix>` key — plus a `manifest.json` mapping every key to its sheet, strip index, orientation and pad.
**Reads** `gt/fig/` and `scans/`.
**Writes** `review/captions/sheets/` (derived).
**Exit** always 0. A page with no caption block contributes nothing rather than erroring; `fig check` is where geometry gates.
**Note** **the sheet is the unit of work, and the census is the argument.** 151 of the 250 captioned pages hold exactly one caption, 68 hold two; the median caption is 66 characters over one or two printed lines, and 34 of the 395 carry a Tier-1 glyph at all. The whole store is ~26 KB of mostly plain English. Dealing that out a page at a time — a directory, a queue entry and an agent apiece, as the line pass does — would be scaffolding standing in for a store; twelve strips to a sheet puts the corpus in **33 images**. The line pass is heavy because a page there is forty lines of dense phonetic type, which is a fact about that pass and not about this one.
**Note** **padded vertically, which is the opposite of `fig crops` and for the opposite reason.** A picture crop wants the picture, so a pad there pulls body prose in. A caption strip exists for somebody to *read the type*, and the commonest defect in this store is a box drawn round the wrong number of printed lines — the very failure that stripped the `TextLine`s from `gt/fig/` in the first place. A strip cut at the declared edge cannot show a line the box excluded, so the reader would reproduce the segmentation's mistake with no way to see it. The declared edge is **ruled on the strip** instead: between the rules is what the store claims, outside is context. `--pad 0` restores the old blindness and is offered only so the choice is visible.
**Note** **rotated plate captions are turned upright, by `paired`'s own discriminator.** A plate sets its caption rotated beside the picture, reading bottom-to-top — `1-049`'s three are 86×457, 92×506, 82×636 against a text figure's 610×96 — so `width >= height` decides it, exactly as `_gap` uses it to choose whether to look below a picture or beside it. Measured over the store, **64 blocks are portrait and the narrowest is 4.3× taller than wide**: there is no borderline case, so the test is unambiguous rather than a threshold anyone has to calibrate. The pad follows the reading axis, so a rotated caption is padded on x. **Rotation is presentation and reaches no store** — the manifest records `orientation` so a reading keys back, and `gt/fig/` keeps saying what it said.
**Note** **not the `scans/fig-crops/` farm, deliberately.** That farm's membership is computed by `crops_wanted`, which enumerates `GraphicZone` only, and it and `write_crops` must enumerate the same set or `views check fig-crops` reports drift against itself forever. Caption strips are review ephemera and live with the pass that reads them, so the farm is untouched and no membership question arises.
**Note** no `--commit`: the tree is derived, `fig crops`' rule.
```
PP-NNN...     which pages; several may be given
--all         every page the figure store holds
--out DIR     where to write them [review/captions/sheets/]
--per-sheet N strips per sheet [12]
--pad F       vertical pad as a multiple of the block's own height [0.6]. 0 cuts at the declared edge and hides exactly the defect the pad is for
--root --json --toon --pager
```

### fig witness
**Does** compares the fresh caption reading against the caption already in `gt/fig/`, block for block on the `<ref>|<zone-suffix>` key, and classifies every one: `agree` (NFD-identical), `lines_differ` (same words, different printed-line division), `differ` (a character differs), and orphans either way.
**Reads** `review/captions/` — the adjudication where there is one, `review/captions/proposal.json` otherwise — plus `gt/fig/`.
**Writes** nothing.
**Exit** always 0. **Measurement never gates**, and here there is also nothing a caller could fix to make it pass: a disagreement is answered by a human ruling in `fig review`, never by editing either store toward the other — a store edited toward the thing being compared to it stops being a witness.
**Note** **`blind` is the report's load-bearing field and prints first.** "A comparison whose witnesses may be one witness must say so" (CLAUDE.md), and `docs/decisions.md` records the instance: `gt/ocr/` and the caption text corroborated three commas the machine had invented, because both descended from the same recognizer pass, and only a fresh raster read separated them. That is the hazard this verb now runs *closer* to, the caption having moved into the store it is compared against — so a run whose reader had the store open prints exactly this table and means nothing, so whether the reading declared itself blind travels with the numbers. Three-valued — true, false, and *unstated*, which is not the same claim as false.
**Note** **two ratified readings disagreeing is a finding, not an error.** The caption in the store is a human reading and so is the fresh one; which is right is settled against the scan, one caption at a time.
**Note** `lines_differ` is separated from `differ` because it is not a disagreement about the book: a caption's box decides where it wraps, so a moved line division is a fact about the segmentation.
```
--verdict {differ,lines_differ,all}  which rows to list [differ]
--root --json --toon --pager
```

### fig restore [PP-NNN ...]
**Does** writes the adjudicated caption text into `gt/fig/` — one `<String>` per printed line, inside one `<TextLine>` carrying the FigDesc block's own bbox. **This is the migration.**
**Reads** `review/captions/` (the ruling where there is one, the reading otherwise) and `gt/fig/`.
**Writes** `gt/fig/*.xml`, each with a `.prev` beside it and a line in `_journal.jsonl`, with `--commit`.
**Exit** 0, or raises on the refusals below. The report is the same with or without `--commit`, so a dry run answers "what would this change".
**Note** **the store is populated by restoring rulings, never by transcribing an earlier reading** — which is the whole point of having read the captions twice. What lands is what a human ratified against the scan, so the text can carry `#gt`: machine-shaped output a human confirmed, transcluded from its store and re-derived on every run. A caption in a markdown file could not claim that rank.
**Note** **the geometry is parsed and edited, never rebuilt.** `save_figs` goes through `zones.build_alto`, which mints a whole file from `{label, box, id}` — right for boxes and fatal here, since a rebuild is how the ids this text is keyed by would move. Every coordinate in the file afterwards is the one that was already there.
**Note** **one `String` per printed line, and the break is load-bearing.** 31 of the 196 multi-line captions carry a hyphen at the break and they are not the same hyphen: `Leaf-Tobacco`, `Netting-Shuttles`, `Ice-Scoop` are compounds a join must keep tight, while `Walrus-Hunt-ing` and `attach-ing` are wrap artifacts whose hyphen a join must drop. Nothing mechanical separates them, so the division is the evidence that the question exists. A line's own *indentation* is not: that is the compositor's, and `save_decisions` folds it away.
**Note** **geometry-less `String` is this corpus's universal practice** — 27,595 of 27,595 in `gt/ocr/` carry no `HPOS`. Several under one `TextLine` is the new part, and it is new because a caption's printed lines are a property of its one box: the segmenter that would have given each its own baseline is the one that dropped whole lines, which is why they were stripped in the first place.
**Note** **four refusals, `ocr restore`'s.** A block with neither a ruling nor a reading stops the page — a partial restore leaves holes `fig check` cannot see, since it can find an absent block but never an absent caption nobody expected. A target already holding text needs `--force`. An unlicensed mark (the text's `mark_license`, §2.6) refuses, catching what a human pass can miss rather than what it never saw. And `--commit` gates the write.
```
PP-NNN...     which pages; several may be given
--all         every page the figure store holds
--force       overwrite captions already in the store
--commit      actually write
--root --json --toon --pager
```

### fig review
**Does** serves every caption the two readings disagree on as one document — each with its own strip, the store's current caption beside the box, and the fresh reading in it — and saves the rulings into `review/captions/`.
**Reads** `review/captions/`, `gt/fig/`, `scans/`.
**Writes** the adjudication into `review/captions/` — `decision.json`, one `.prev` and an append-only journal — on save.
**Exit** 0. A run with nothing to adjudicate says so and serves nothing rather than opening a browser on an empty page — resolved **before the socket is bound**, `ocr review`'s rule.
**Note** **this is `ocr review --issues` with a different block builder and a different store, and that is the whole design.** The issues page is already "every flagged field across many pages, in one guarded document", which is exactly what adjudicating caption disagreements is. A caption's key is a ref and a **zero-padded integer**, so it lands in the `(ref, index)` key space the template, `review-issues.js` and the save protocol already speak — no second template, no second palette, no second keyboard, no second save protocol. `review.review_context`'s block shape is reproduced key for key by `captions.review_context`, and `test_captions.py` holds the two together.
**Note** **the box opens on the reading that has *not* been ratified.** The store already holds the ratified one, so putting the fresh reading in the field makes letting it stand an act rather than an omission — and the old reading sits beside it read-only, where the line pass puts the previous line. A caption has no previous line; it has a second witness.
**Note** **every field needs a ruling, including "fine".** The page saves whole or not at all and refuses a blank note, `ocr review --issues`' guards and for their reason: on a document whose fields belong to different keys, a half-filled form is the one thing worth refusing outright. The prior-text check is carried from the first commit rather than after the first incident, every document here being cross-page by construction.
```
--verdict {differ,lines_differ,all}  which disagreements to carry [differ]
--port N      serve on this port instead of the editor's registered one
--root
```

### fig zoom KEY
**Does** magnifies one caption block and slices it into overlapping strips sized so `zoom`× fills the client exactly, packed onto as few sheets as fit.
**Reads** `gt/fig/` and `scans/`.
**Writes** `review/captions/zoom/` (derived).
**Exit** always 0; a key naming no caption block is a usage error.
**Note** **for a Tier-1 glyph the contact sheet could not settle, and for nothing else.** 34 of the 395 captions carry a Tier-1 glyph at all — the store is ~26 KB of mostly plain English at a 66-character median — so the other 361 are settled at 1× and magnifying one spends images re-reading what has already been read. The stipulation is stated rather than enforced: a mechanical gate was built first and measurement killed it. `detect_all` flags every *correctly transcribed* Tier-1 form (`Uñiˊsak`, `Nuˊnlig̣ren`, `Valkaˊʟᴇn` all return `inventory_glyph`) and flags **nothing** on the partial reading a reader can actually type before they can read it — `Ka'ka`, `Kere?tkun`, `gin` and `qaa` all detect clean. A gate on that would refuse precisely the calls the verb exists to serve, which is the shape of gate this project has already rejected once: one the actor it gates cannot satisfy.
**Note** **`--reason` is required**, `ocr zoom`'s rule and for its reason: a zoom nobody has to justify is one nobody counts, and the reading pages that failed there did so at 59 and 81 crops apiece, each individually plausible. Naming the question before the call is also what separates re-aiming a miss from asking the same thing louder.
**Note** **pad 0, unlike `fig sheets`.** The contact sheet pads to show a printed line the box may have missed; a zoom answers a question about a glyph *inside* the box, so padding would spend magnification on the neighbours.
**Note** 2× default and **4× the ceiling**, the project's rule: at 300 dpi a character is ~30 px and every ink pixel is already a 4×4 block, so past it a magnifier returns the resampler rather than the page. Nothing is sharpened, denoised or upscaled beyond the integral resize — filtering manufactures evidence rather than revealing it, and isolation is the whole benefit.
**Note** the region is `caption_strips`' own, so a zoom is the *same* block enlarged rather than a second guess at where it is. That is the point of the verb existing: the alternative readers reach for is `convert` with hand-typed pixel bounds, which no later reader can check and which names the wrong region the moment a coordinate is fat-fingered.
```
KEY           the caption's PP-NNN|<zone-suffix>, as `fig sheets` labels every strip
--reason TEXT which glyph, and what you are trying to settle (required)
--zoom N      magnification, 1..4 [2]
--out DIR     where to write them [review/captions/zoom/]
--root --json --toon --pager
```

### fig predict [PP-NNN ...]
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
**Note** **`--all` is a corpus-wide inference sweep over 832 pages, and it draws a bar.** **Unmeasured**: `models/fig-seg/` does not exist yet, so this verb has never run and no honest per-page figure can be given. The zone segmenter, which is the same shape of model on the same rasters, runs ~1 s a page — so expect minutes rather than hours, and put the real number here once it has run. Contrast `train score fig` and `train install fig`, which are seconds: they read `mz/fig/` rather than segmenting, so the figure track predicts to a store first and scores the store afterwards. The zone track scores in memory instead, so that a checkpoint can be measured without touching a store — which is the whole reason `train install zones` is expensive and `train install fig` is not.
**Note** **no exempt skip.** Plates are exempt in the zone track and are exactly where figures live.
**Note** `--force` is required to overwrite, because that file's processing step is the store's only witness to which model wrote it.
**Note** there is **no `fig/` view** over `gt/fig/` and `mz/fig/`. A prediction reaches a human through the editor, which shows it as a proposal and asks, or not at all — see the group note above.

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
**Note** the selector is a **positional, not `--only`**, because `--only` already means "line indices" throughout `ocr` and the harness holds to one meaning per flag name. "Everything" must be *said* rather than implied, for symmetry with `build`, where the cost is real — a selector meaning "everything" on one action and needing to be spelled on the other is a difference the caller has to carry between two commands usually typed in sequence. It used to be spelled `all`, a *value* of the positional, which made this the one place in the CLI where everything was not `--all`; the old form is caught by the rename trap.
**Note** four states, and the fourth is the point. `absent` is the directory not existing; `stale` is membership disagreeing with the criterion, or a link pointing nowhere; `ok` is neither; **`?` is no verdict available** — `scans/` and `train/zones-seg/data/` have no criterion the harness can compute, and reporting `ok` there would be a clean bill of health nobody issued. `?` does not gate: it describes the check's reach, not the tree.
**Note** `verified` says how deep the comparison went, and `membership` is not a hedge — but it is a statement about *this verb*, not about what is knowable. Nothing here opens pixel data or the timestamps behind it, so `state: ok` must not be read as "up to date". This entry used to justify the column by calling the blot tree's freshness *uncheckable*, which was false: see `zones blot`. What genuinely escapes any timestamp is a **deleted** figure ALTO, and that is a membership question anyway.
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
checkpoint, score one — which is what makes this a group rather than three.

Everything about the *stores* stays behind: `zones predict`, `fig predict` and
`ocr predict` write `mz/` and are inference; `fig propose` is a rule; `zones
blot` paints rasters; `check`/`edit`/`delete` are each store's own.

**TRACK is a positional with a per-action pool**, `views build FARM`'s shape and
for its reason — a selector spelled as a flag is what that group already decided
against, `--only` meaning "line indices" throughout `ocr`. A one-value pool
(`train remap zones`) is honest: it says the act exists and applies to one track,
which is not the same statement as the act not existing. `ocr` is absent from
`install` and `score` because the recognizer has never been trained and neither
action exists for it yet.

**No `--all`.** Relinking every farm is one coherent act, which is why `views`
has one; assembling three unrelated training sets is not, and "everything" on the
most expensive verbs in the harness would be a trap.

**A flag that does not apply to the named track exits 2 rather than doing
nothing** — `--batch` is ocr's, `--min-iou` is fig's, `--model`/`--decode`/
`--jobs` are zones'. This is the capability objection that kept `zones blot` and
`fig crops` out of the `views` fold, and the refusal is what answers it: nothing
became inexpressible, and asking for it where it means nothing is an error.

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
**Reads** *ocr* — `gt/ocr/`, the split lists, `scans/w-figs-blotted/`, `gt/lines/`.
**Writes** *zones* — `train/zones-seg/data/` — the page links, the folded ALTOs and `train.lst`/`eval.lst` — and makes the empty `train/zones-seg/model/` the reported command writes its checkpoints into. Pure scratch, clobbered freely, because the split a model trained on travels in that model's own manifest.
**Writes** *fig* — `train/fig-seg/data/` — symlinks, synthesized ALTOs for the negatives, and `train.lst`/`eval.lst` — and makes `train/fig-seg/model/`, where the run's checkpoints go. Pure scratch; clobbered on every run.
**Writes** *ocr* — `train/text-rec/data/` (pure scratch, cleared on every run) and `train/text-rec/model/`, the latter empty so the reported `-o` runs as printed — kraken creates the output directory it is given but not its parents.
**Exit** *zones* — 1 if any listed page has no blotted raster.
**Exit** *fig* — always 0.
**Exit** *ocr* — 0 clean, 1 if any page's blot is missing.
**Note** *fig* — **the raster is the raw `scans/` page, never the blot.** `train assemble zones` links `scans/w-figs-blotted/` so the zone segmenter cannot learn figure-shaped body zones; here the blot paints this model's *target* white, so training on it would ask the model to find something that has been erased. It is also why these are two models rather than one with four classes: they read different rasters.
**Note** *fig* — **a negative page's ALTO is synthesized here and stored nowhere.** `gt/fig/` never holds an empty file — absence is how it records "no figures", and `zones blot`, `ocr gaps` and the reader dispatch all read an existing file as "this page has figures". Verified against kraken 7.0.3 rather than assumed: an empty-region ALTO parses to a `baselines` container with no regions and `BaselineSet.add` accepts it as a page with none, which is what teaches the model that most pages are empty.
**Note** *fig* — the list entries are **relative and unresolved**. Resolving follows the symlink back to `gt/fig/` and silently trains on the store instead of the work dir — `train assemble zones` records that lesson and it applies verbatim.
**Note** *fig* — the command is **reported, not run**. Training holds the GPU for hours and belongs in your own terminal.
**Note** *ocr* — **the raster is the blot, the exact mirror of `train assemble fig`.** That track links the raw `scans/` because the blot paints *its* target white; this one links `scans/w-figs-blotted/` because that is what `ocr predict` reads. One rule, opposite conclusions: a model is trained on the raster it will be asked to read. A line polygon abutting an inset figure — `1-283` is the standing case — is dewarped with that figure's ink in it on the raw page and with white in it on the blot. A page with no blot is refused rather than substituted.
**Note** *ocr* — **two silent shrinks, and neither fails.** kraken's `_validate_manifests` reads `-F`/`-t`/`-e` line by line, keeps what `os.path.isfile` accepts and **logs the rest as a warning**, so a `.lst` written with the wrong relative prefix compiles a smaller dataset and exits 0 — compare the line count `ketos compile` prints against `train_lines`/`eval_lines` here, which already exclude the empty lines `--skip-empty-lines` would drop. And a `gt/lines/` correction is a box a human drew over ink the segmenter left unboxed: `lines.page_lines` appends it at read time, so every other consumer in the harness sees it and `ketos compile -f alto` cannot. Reported apart as `corrections_excluded` rather than folded into a total — the one place in the harness where the merged view would overstate a set, by exactly the lines somebody went out of their way to add.
**Note** *ocr* — paths in the lists are **relative to the repo root and unresolved**. Resolving follows the symlink back into `gt/ocr/` and compiles the store instead of the work directory, which is `train assemble zones`'s recorded lesson and applies verbatim.
**Note** *ocr* — **the baseline `test` is reported with the run rather than left to be remembered.** Command 5 scores `models/catmus-print-fondue-large.mlmodel` over the same eval manifest by the same command as command 4 scores the fine-tune. A CER for a new model is not a result on its own; it is a result against what the corpus is read with today, taken the same way.
**Note** *ocr* — flags verified against `ketos --help` **and** kraken 7.0.3's own source, not against a tutorial. `-s`/`-d`/`--workers` are group-level, and on `ketos train` `-s` means `--spec`; `-u NFD` is said out loud because ketos normalizes nothing unless told and **`NFKC`/`NFKD` would destroy `ᵋ` U+1D4B and `˙` U+02D9**; `--resize union` keeps the base codec and appends the inventory where `new` would refit the output layer to this corpus alone, and kraken's installed `vgsl.py` trainer implements only `fail`/`union`/`new` — the help advertises `add` and `both` and `recognition.py`'s own mismatch error suggests `add`, and both crash, the trap `train assemble zones` already records for `segtrain`. `-e` takes a manifest naming a dataset, never a dataset, hence `data/eval.mft`.
**Note** *ocr* — the loop, its measured state and the judgement in it are `.claude/skills/train-ocr/`. There is no `train install ocr` yet — `ocr` is absent from that action's pool; it waits on a first run, there being no checkpoint to score and no evidence about what an install ought to refuse.
```
TRACK      which model. One of: zones, fig, ocr
--scratch  train from random init: no -i, kraken's default spec — the one configuration
           in which the class-map permutation cannot arise [off]
--batch N  *ocr only* — lines per forward pass in the reported command [8] — the first
           thing to lower if the run runs out of VRAM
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
**Note** *zones* — **`--model` is minutes, and a bare run is seconds.** Reading `mz/zones/` is ~0.1 s over the corpus; segmenting a checkpoint in memory is **~7 min under `dp`, ~11 min under `raw`** (measured warm against the installed model over 717 pages: 0.58 and 0.96 s a page), because that is what measuring a model *before* it is trusted costs. It draws a bar, and it ran silently until 2026-08-22, which is indistinguishable from a hung process. **Do not carry `ocr predict`'s ~14 s/page over to this verb** — that sweep traces baselines and this model is region-only, and the mistake was made here first, putting "~2.8 h" in this file for an eleven-minute run.
**Note** *zones* — **`--jobs` here means processes, and the pool is worth it because the sweep is CPU-bound with the card idle.** Measured with `/usr/bin/time -v`: 123% of one CPU over a 90 s run on a 16-core machine, GPU utilization indistinguishable from the desktop's own idle. Four workers do 206 pages where one does 73 in the same 100 s — **2.8×**, the same figure `ocr predict` measured for four processes. Each worker holds ~1.4 GB on the card, and the parent holds none: the cache key is the checkpoint's file hash, so nothing here loads a model unless it is going to segment with it.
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
--root --json --toon --pager
```

### train remap TRACK
**Does** puts the learned names back on the model's output channels, when `score` shows a consistent relabelling rather than a weak model. Derives the map on the training pages and refuses unless it is 1-1 and holds out.
**Reads** *zones* — the model, `gt/zones/`.
**Writes** *zones* — the model's class map under `--commit`, keeping the original as `.bak`.
**Exit** *zones* — always 0.
```
TRACK         which model. One of: zones
--model PATH  *zones only* — [models/zones-seg/zones-seg.safetensors]
--commit      rewrite the class map [off — previews]
--root --json --toon --pager
```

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
pasted back nearest at their integral scale.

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
**Note** the refusals, each of which was a way of producing something plausible: two full-page images, a master not at scale 1.0, a photo rect outside its master, a non-integral paste, a decode whose size disagrees with the placement, and **a page named in `MASTERLESS` that turns out to carry a master**. That last is new. The set of three RGB leaves was asserted in two files and checked in neither, and it is exactly the set of pages whose two coordinate spaces differ by a *scale* — so a wrong member is every coordinate on that page wrong by a factor.
**Note** the `render` field is a **historical** number: the size poppler produced, recorded so that a store's old coordinates can still be recognised. It is not master + offset — that arithmetic misses by the right-hand margin — and it is read, never computed.
**Note** **`--jobs` is processes, not threads**: a `pymupdf.Document` is not safe across threads.

### scans swap DIR
**Does** install a cut tree, and move everything keyed to its geometry with it: the six coordinate stores translated, the band ledgers y-shifted, the ink cache dropped, the painted farms and the review working set discarded. Reports by default; the report is the per-page shift between the two manifests, what each store would do, and what would be discarded.
**Reads** `DIR/`, `DIR/pdf_images.json`, `data/pdf_images.json`, the stores. **Writes** on `--commit`: `scans/`, the stores, `data/pdf_images.json`, `data/_migrated.json`. **Exit** 0 clean · 1 refused, nothing moved.
```
--commit  perform it
--root --json --toon --pager
```
**Emits** `swap` (the headline: rasters to install, pages shifted, stored files rewritten, derived files discarded), `shifts` (pages whose space changed), `stores`, `dependents`, `touched_up`, and `refusals` where there are any.
**Note** **the `dependents` table counts this run, not the dependency graph.** It listed every store as `translated` and every farm as `discarded` — true of what *depends on* the geometry, and printed directly above a `stores` block reading `migrated: 0`. A reader asking what a `--commit` would do got two answers in one report and the confident-looking one was wrong. Every row now carries `files` and `changes`, and `response` reads `—` where the answer is none; the `swap` block sums them so a no-op is legible without adding up a table. On a re-cut from the same PDFs the honest answer is 832 rasters installed, 0 pages shifted, 0 stored files rewritten.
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

### scans audit [PP-NNN...]
**Does** the manifest against the tree on disk, and the manifest against its own sources: a page in one and not the other, a size that disagrees, a **mode** that does, a raster with no manifest entry, a source PDF whose digest has changed, and a raster whose embedded provenance names a different source than the manifest records.
**Reads** `data/pdf_images.json`, `scans/`, `pdfs/`. **Writes** — **Exit** 0 clean · 1 a gating finding.
```
--all  every page the manifest holds
--jobs N      worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```
**Emits** `audit` (`checked`, `findings`, `gating`) and `findings`.
**Note** **`gates` is a column, not a filter, and the split is the point.** A size or mode mismatch is a disagreement and gates. A source PDF this machine cannot see is *unverifiable*, not wrong — every worktree's `pdfs/` links dangle, as does a fresh clone's — and a raster cut before the provenance chunk existed is unwitnessed rather than defective. An audit that failed on those is one people learn to run with `|| true`.
**Note** **mode is checked against what the source is**, not against a list of modes seen: a bitonal page that came back 8-bit means something resampled it, which is the whole failure the tree was re-cut to undo.
**Note** `unwitnessed` is **one row with a count**, not one per page. A tree cut before the chunk existed is entirely unwitnessed, and 832 identical rows would bury every finding that is about a page — but the count is stated, because a silence there would read as "every raster is witnessed".
**Note** `swap` runs this same function over the tree it is about to install, against the manifest that tree carries. One check, two callers: a finding that read differently depending on who asked would be two checks.

### scans space [PP-NNN...]
**Does** which coordinate space each store's pages declare, read from each file's own page box against the manifest: `master`, the legacy `render`, or neither.
**Reads** the six coordinate stores, `data/pdf_images.json`. **Writes** — **Exit** 0 clean · 1 a page is not in master space.
```
--all  every page of every coordinate store
--jobs N      worker threads; 1 runs serially and builds no pool [cores, capped]
--root --json --toon --pager
```
**Emits** `space` (`files`, then a count per space) and `not_master`.
**Note** **this gates, where measurement usually does not.** The migration into master space is complete and has a receipt, so a page still declaring the old box will silently mis-place every coordinate on it. Reporting that at exit 0 would file a fault as a fact.
**Note** it walks `migrate.STORES` — the six real stores.
**Note** three answers and no fourth. `master` when the box is the master's own size, `render` when it is the recorded legacy size, and neither otherwise — a guess here would be a comparison between two coordinate systems presented as a fact.

### scans sheet [PP-NNN...]
**Does** whole leaves, downscaled and tiled 6×4 onto contact sheets, each tile labelled with its ref and the leaf kind `gt/zones/` rules it, if any.
**Reads** `scans/`, `gt/zones/`'s split lists. **Writes** `review/leaves/sheets/` (derived), or `--out`. **Exit** 0.
```
--all       every page the manifest holds
--out PATH  write elsewhere [review/leaves/sheets]
--root --json --toon --pager
```
**Emits** `sheets` (`sheet`, `first`, `last`, `leaves`, `ruled`).
**Note** **for what a leaf is, never for what it says.** Blank, cover, title, contents and prose differ in shape and are told apart at a glance; nothing on a sheet is legible at type size, and `ocr sheets`/`ocr zoom` are the rungs for type. Sorting a new text's front matter cost one image per leaf before this; twenty-four leaves are one image now.
**Note** **the label is the ruling, so one sheet does two jobs**: sorting leaves nobody has ruled, and auditing ones somebody has. A tile is what a reader reports against, and its label says what the store already claims.
**Note** **6×4 at 300×430** comes to ~1870×1890 px, inside the size `ocr sheets` measured as the largest image delivered unresampled. A sheet is named for its first and last ref, so two selections cannot overwrite each other. A raster missing from `scans/` is a tile saying so, never a gap, which would shift every later leaf one tile along.

---

## agents

Cache telemetry over a dispatched batch, and the contract the batch is dispatched
with. The only group that touches no corpus store: it reads Claude Code's task
transcripts, and writes one tracked file under `.claude/`. Nothing here gates.

### agents usage
**Does** per-agent cache reads and writes for one session's dispatched agents, then groups them into cohorts. **The opening total is the diagnostic** — `read + write` on an agent's first request is what its context cost to establish, whatever the cache did with it, so siblings dispatched with identical prompts must open at the same number. Two agents join one cohort when they agree on model *and* opening, which is exactly the condition under which they could have shared a cached prefix. Six readers dispatched together should appear as one cohort of six; appearing as six singletons means a byte varies ahead of the shared block, and the openings say how much. A large `tail` write is ordinary by contrast: content behind the prefix was going to be written anyway.
**Reads** `/tmp/claude-*/<project-slug>/*/tasks/*.output`, or under `--tasks` any directory of `*.output` or `agent-*.jsonl` — the latter is all a Workflow run leaves, in `~/.claude/projects/<slug>/<session>/subagents/workflows/<run>/`, and the default discovery does not find it. **Writes** — **Exit** always 0.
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
**Emits** seven sections, plus `also_dispatching` when it applies: `scope` (project, the session **names** in view, the agent types in them, and the agent count), `agents` (one row each — its `cohort`, type off `attributionAgent`, model, effort, TTL tier, `opening`, the `tail` written after it, terminal context `ctx`, `saved`, and the agent's `first` and `last` request stamps), `preamble`, `cohorts`, `classes`, `cost`, `warmth`.
**Note** **`cost` is the batch's bill, in credits, one row per cohort and an `ALL` over the scope.** Credits and not tokens, because the two rank batches differently: output costs five times input at every tier, so a fan-out that reads much and writes little is cheap in credits and dear in tokens. The token total that sums cache reads is the worst of the three — reads are free on a subscription and here run 34× the billed volume — and three chapters of this project were first reported off exactly that column, wrong by more than an order of magnitude in the flattering direction. `billed_in` is `in + write` (the rate does not distinguish them) and `free_read` is excluded from it, which is what the whole `read`/`write` split in this verb is for. `per_agent` is the column a dispatcher acts on, since an agent here is a page: it makes two batches of different sizes comparable, and it is what moves when the contract or the spec changes. `out_pct` says how much of the bill was output — the half a prompt change has to shift.
**Note** **an unpriced model gets no number, not a neighbour's rate.** `usage.rates` matches the family substring off the recorded model string, so `sonnet-5` and any successor carrying its family resolve; a family the table has never been told about reports `credits` as null with the model named in `note`, and the `ALL` row says how many agents it could not price so a total is never quietly partial. The rates differ by more than 2× between tiers, so a guess is not a small error and nothing downstream would re-open it.
**Note** **the `ALL` row is summed from the cohort rows, never re-costed over the pooled agents.** A scope can hold two models and one rate cannot be applied to both; costing the pool with a blank model reported a null total for a scope every row of which was priced. Its `per_agent` divides by the agents actually priced rather than the headcount.
**Note** the rates, allowances and list prices are one sourced block in `usage.py` (`CREDIT_DENOM`, `FAMILY_RATES`, `PLANS`), from <https://she-llac.com/claude-limits>. The published rates are all fifteenths, so the denominator is named once and the table holds numerators — a rate change is a row to edit rather than six decimals to re-derive. `usd` converts the monthly list price at 12/52 rather than a quarter: a week is not a month over four and the 8% gap is wider than most differences this table gets read for. **Nothing in `--plan` is measured** — it is arithmetic on that block, and the credits are the figure with a witness.
**Note** **`classes` is the batch's context decomposed into what it is made of** — one row per class per cohort, largest first, plus an `ALL` row carrying the sum the shares are taken against. `opening` is the shared prefix; `raster` an image read; `text` a file read; `command` a tool's stdout; `write` a Write or Edit; `message` a turn someone sent; `none` a reply that called nothing. Every request's growth belongs to exactly one class and the growths sum to the terminal context, so `pct` is a share of something real rather than of a total invented for the table. `mean` and `max` are what separate a class that is large because it is expensive from one that is large because it recurs: a fan-out where `raster` has a high mean is reading big crops, one where it has a high count is reading many.
**Note** **`refused` and `failed` are split out of `command`, and they are not the same finding.** A refused call never ran — a guard hook stopped it — so every token it cost bought nothing. A failed one ran and exited non-zero, which includes a gate doing its job: `proposal check` reporting an advisory lands in `failed` and is not waste. Only `refused` is unambiguously spend with no return, and it is the column to read when asking whether a standing brief and a guard allowlist agree. On the first batch measured this way, four readers spent 10 requests and 2,679 tokens on refusals — three of them trying `ls`, two `cat`, three a shell operator.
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

### agents sync
**Does** refills the transcluded blocks of every dispatched reader from the files they name, so the copy in its system prompt agrees with the source. Only the groundtruth-reader has any today. Bare form reports which blocks have drifted and writes nothing.
**Reads** `.claude/agents/groundtruth-reader.md` and each `<!-- transclude: SRC -->` it names. **Writes** `.claude/agents/groundtruth-reader.md`, under `--commit`. **Exit** always 0; 2 if a transcluded source does not exist.
```
--commit     actually rewrite the agent file — bare form only reports which
             sources its blocks have drifted from
--root --json --toon --pager
```
**Emits** one `transclusions` row per dispatched reader: the agent file, the count of `stale` blocks, the `sources` they came from, and whether this run wrote.
**Note** **the reader's contract has to be in its system prompt, and `keying_spec.md` has to stay one file.** The spec binds the human keying track too, so it cannot move into an agent definition; but a `Read` of it costs ~15k tokens per reader per page, behind the turn that varies, where nothing can share it. So it is copied in mechanically and `test_transclusion.py` fails when the checked-in copy and its source disagree — two copies with a gate between them, which is what this repo already does for `VERBS.md` and the click tree. What it forbids is two copies with a *comment* between them.
**Note** **`ocr queue` syncs too, and this verb exists because that is the wrong moment.** A spec edit made between batches leaves the agent file stale until the next dispatch, so the gate fails on a commit that has nothing to do with dispatching and the fix is a command whose other effect is to deal out a queue. `queue` keeps its write regardless: a batch dispatched from a stale contract is exactly the failure the gate exists to prevent, and there is nobody to ask at that point.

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

## verbs

This file, addressed by verb. The only group that documents the CLI rather than
touching the corpus, and the only one whose source is a document rather than a
store. Reports; nothing here gates.

### verbs show [GROUP [ACTION]]
**Does** prints one action's entry, or a whole group's plus the Conventions that bind every action, or — named with nothing — the list of every action there is.
**Reads** `harness/VERBS.md`.
**Writes** —
**Exit** 0; exit 2 for a name that matches no action, which reports the near misses rather than an empty table.
**Note** **it exists because reading the whole reference is expensive enough to distort a pass.** A `groundtruth-reader` mid-page wanted the surface of its own commands, `Read` this file twice — 22,517 tokens then 10,734 — and spent a fifth of that page's entire context on it, more than every folio hunt on the page put together. It was not misbehaving: its contract says the CLI is documented here, `--help` is thin in places, and nothing offered a way to consult one entry. `verbs show ocr zoom` is under a thousand.
**Note** it slices the committed file on the `### group action` headings the file already carries, so there is no second copy and nothing to drift. `test_cli_surface.py` still gates the file against the click tree in both directions.
```
--root --json --toon --pager
```
