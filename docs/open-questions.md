# Open questions

The standing record of what is deliberately unresolved. An entry leaves this
file by being settled, and the commit that removes it says how; a confident
reason standing in for an open question is the same failure as a confident
reading standing in for an unread glyph.

## Open

- **The oysters and shells of 1-249 have no entity, and no rank to hang one
  from.** The chapter's opening page has the Maritime Chukchee "gather oysters and
  shells on sandy beaches or in shallow waters", and that is the whole of the
  evidence: no binomial, no second mention, no Chukchee form beside it. Two things
  block an entry. **No true oyster inhabits Chukotkan waters** — Ostreidae do not
  reach the Bering and Chukchi seas — so "oysters" is either a loose English word
  for the mussels and cockles that do, or a report Bogoras took on trust; either
  way the identification would be the store's invention rather than the page's.
  And **the store holds no mollusc anywhere**: minting `taxon:mollusca` for one
  clause would add a rank carrying a single unresolved member, which is what
  [[taxon:animalia]]'s admission rule refuses. Left out of the Chapter VIII pass
  deliberately. **Waits on a second attestation** — another page naming a shellfish,
  or a Chukchee form for one — which would say what the word is doing and give the
  rank something to hold.
- **One curly apostrophe sits inside a Tier-1 span, and nothing exempts it.** The
  book quotes an Iñupiaq form from another author, in that author's notation, and
  the form carries an ordinary U+2019: `3-070` L37, `kin-ĭ-g’un`. `ipk` is a
  Tier-1 code, so the span falls under §3's Tier-1 greps, which since 2026-08-21
  name U+2019 as a trap for stress. The reading is right and the gate is right;
  what is missing is a way to say "this form is in a cited system, not Bogoras's"
  that the grep can see — a notation attribute on the span, or an allow-list keyed
  by ref and line. Waits on a decision about the mechanism.
- **The List of Illustrations has no reader, and the cross-check waits on chapter
  assembly.** `docs/apparatus.md` describes a per-entry reconciliation — every LoI
  text-figure located on a page, no caption numbering outside the LoI, all 35
  plates placed — and it is a hand check living in no code: `figures.reconcile`
  opens `gt/fig/` only. Building it was scoped and deferred rather than attempted,
  and the reason is sequencing: an LoI entry says which *folio* a figure falls on,
  so checking it is a question about where a figure sits in the assembled book,
  and the book is not assembled. The same holds for `edition/toc.json`. Both wait
  on chapter assembly, when there is a running text for a folio to be a position
  in.

  Two things not to lose in the meantime. The reconciliation is also the most
  book-specific work in the figure track — plate numbering restarting at 1 per
  plate, the 35-plates/9-full-page-figures split, the LoI's own segment
  conventions — so whatever is built should be reachable only from a book that
  *has* a List of Illustrations, not assumed by the pipeline. And the measured
  state is worth keeping: of 302 LoI text-figures, 300 resolve to exactly one
  page and none to two, with no caption numbering outside the LoI. The two that
  do not are fig. 1 on `1-037`, whose number the printer set below the title, and
  figs. 239 and 240 on `2-068`, which `edition/figure_numbers.json` pairs by hand.
  Both are correct as recorded, so a flat gate on "unlocated is empty" would fail
  on the day it was written.

  **The LoI now has a reader, and it is not the cross-check.** `edition serve`
  renders `edition/loi.json` as a run (`docs/edition.md`), linking each printed
  figure number to its zone through `figures.by_number`. It links and it gates
  nothing, so the reconciliation above is untouched — but the join it needs now
  exists, which is worth knowing when it is finally built.

  **The two the 300 above loses are now keyed by hand, so a reconciliation must
  not read them as derived.** The view folds `figure_boxes` over the figure store
  with the located plate leaves taken out — the book restarts figure numbering on
  every plate, so leaving them in made 1–4 collide with a series they are not in
  — and then applies `edition/figure_numbers.json`, where an editor has named the
  zones for fig. 1 and for `2-068`'s 239 and 240. All **302 of 302** resolve on
  that footing. It remains a different count from the 300 above: this one counts
  LoI numbers against zones, that one text-figures against pages, and only this
  one is patched. Whichever the reconciliation ends up wanting, it should say
  which it is measuring and whether the patches are in or out of scope.

- **The toponym index is not built** — the published, ordered thing. Its
  authority is `edition/entities/`, authored rather than derived, so it cannot go
  stale against a store it was computed from; the alias index is recomputed from
  it on every run, and `lexicon lookup` stays a reader's instrument over ratified
  ground truth. `entity occurrences --all` is most of the index's data. `1-359` is
  the densest single source, a two-column gazetteer setting native names against
  their pre-reform Russian equivalents. Waits on an ordering.
- **No part is named by a part title page** — the surrogate has none. Parts II and III
  are named by librarian typescript over an archival sheet that contradicts itself
  (typed 1907/1909 against a printed 1904 imprint), and part I only by the AMNH
  catalogue record, which is its single witness. The catalogue corroborates II and III,
  so those are settled; part I is not, and a copy with part title pages would beat all
  of it. See the teiHeader's `listBibl`, where `@source` points at the catalogue and
  `@resp` is reserved for the model's reading of the rasters.
- **The AMNH catalogue record independently corroborates two apparatus stores**, having
  been consulted for neither: `"Authorities quoted": p. 3-9` against
  `edition/authorities.json`'s folios 3–9, and `35 pl.` against `edition/loi.json`'s plates
  I–XXXV. Cheap second witnesses, and both agree.
- **The ratified build does not exist.** The `--ratified` mode of `validate` reports an
  unratified span as a worklist line, which is the right shape for a page in progress
  but is not a gate: nothing yet *refuses* to publish a `#llm` span. Until it does,
  provenance is recorded and inspectable but not enforced downstream.
- **A note running across a page seam has no markup.** `rulings/notes.md` rules
  foot-text with no marker to be a note continued from the previous page, and the
  generator then stops asking; but the page sets it as a note of its own, joined
  to nothing. `<note>` is nested rather than a top-level body element, so the
  seam's `@part`/`@next` machinery does not reach it. Waits on a decision about
  the encoding.
- **A word cut by a page turn has no markup either.** The chapter view joins
  pages, so `consider-|able` across a leaf break is something a reader meets.
  TEI's encoding is `<pb break="no"/>` on the second page, and it is a seam fact,
  so the generator should write it. Until then the reading view decides each word
  at render time by the line-end rule (`resolve_break_hyphens`). That is a
  frequency count, re-derived on every render, and a recorded `@break` would
  outrank it. Waits on a seam ruling that can say it: `rulings/seams.md` gaining a
  column, and `tei seam` the flag.
- **Only a block ruling or a patch records what it was judged against.** Each
  records `seen`, a hash of its band's line ids and text, and `tei rulings` lists
  one whose band has moved since; the other kinds record nothing, so a ruling
  whose anchor still resolves goes on applying unremarked after the evidence
  under it changed. `seen` hashes the band alone, not the entity store, so a
  ruling that depends on the store would need it in. Waits on a ratification
  pass.
- **`corpus provenance` reads no ruling table.** A row's `by` names its
  producer (`ed`, or `model:NAME`) and `status` its rank, but nothing counts
  them, and nothing can list what was ruled under a contract since rewritten.
- **Nothing enforces that a `#mz` link was *wanted*, only that it derives.** The
  gate re-checks that the store still supports every rule-applied link, which is
  what makes the rank honest about provenance. It cannot check that the sentence
  means that entity, and no ruling unlinks one: `rulings/occurrences.md` answers
  only a hit no rule may link, and no pass reads every page. This is by design and
  is why `#mz` renders as unsettled in the reading view, but it means **the
  corpus-wide link count is not a correctness measure** and should not be
  reported as one.
- **There is no ordinal scheme.** Structural `xml:id`s move when content is
  inserted, so a pointer to one held outside the page breaks silently; they are
  stable only within a page file's current version, and nothing outside the
  corpus may cite one. An entity `@ref` is not affected — it names a file, not a
  position (`docs/edition.md`).
- **The segmenter's open questions live with its skill.** The measured state, the
  `unseen`-row collapse and its recurrence condition, `split_from`, the decode
  gains, part 1's deliberate overrepresentation, the unproven `--resize`
  mechanism and the hand-corrected `class_mapping` on the installed model are all
  `.claude/skills/train-zones/SKILL.md`'s — they are training-loop state, and two
  copies of a number is how one goes stale.
- **Whether a `gt/lines/` correction can ever be Tier-1, and what that would take.**
  `tier1_terms`, whose glyphs the generator stamps `#gt`, and `tei validate`'s
  re-derivation of that claim both read `gt/ocr/` by name, so a native form keyed
  into a corrected line would be invisible to them. Deferred rather than solved
  because the census says the class is numerals: ~35 unsegmented folios, ~9
  printed rules, a handful of unknowns, and not one Tier-1 span among them.
  Extending it is real design — the stamp and the re-derivation both assume one
  store — and doing it now would be building a mechanism against no attested
  case. It leaves this list when a Tier-1 correction actually exists, and the
  entry will say which page made it.
- **Who marks value and who draws a citation's boundary.** Nothing writes
  `<measure>`, `<measureGrp>` or `<bibl>`: no store rules one and no generator
  comment asks for one. Neither needs the raster — a `<bibl>` boundary is drawn by
  reading a note, the barter/currency/weight distinction by reading a sentence,
  and both texts are in the TEI. Both are concentrated rather than spread: the
  value registers are essentially one chapter (*Units and Prices*,
  `1-079`–`1-094`) and citations sit inside `<note>`, which is a query. So a pass
  that goes looking for them will find them without reading 730 pages.

  `validate.MEASURE_TYPES`, `MEASURE_IDENTITY_ATTRS`, `BIBL_IDENTITY_ATTRS` and the
  `<measureGrp>`-needs-a-`<measure>` rule stay in the gate, unchanged. The
  reasoning that produced the vocabulary — three registers because the book names
  three, "is this thing doing money's job here" as the firing rule, `<measureGrp>`
  read as "one priced object" rather than "these are equal" — is in the git
  history of `.claude/agents/collator.md` (retired in `fd0a920f`) and should be
  recovered from there rather than re-derived, since it was settled against pages
  (`1-079`, `1-093`, `1-094`) and the settling is the expensive part. Waits on a
  store that rules them, or a pass that writes one.
- **`train score fig` cannot score a checkpoint in memory, and the zone track
  can.** `train score zones --model X` loads the checkpoint and segments the
  corpus, so a model is measurable *before* it is installed; the figure track's
  score is always `mz/fig/` against `gt/fig/`, so measuring a checkpoint there
  means predicting to the store first — which overwrites whatever the store
  held, and makes the two operations one where the zone track keeps them apart.

  Under the folded verb `--model` therefore means one thing, "segment this
  checkpoint in memory", and **exits 2 for `fig`**. It used to be accepted there
  and silently ignored: `figures.score` took a `model_path`, printed it in the
  report and never opened it, so the report named a model it had not consulted.
  The refusal is not the resolution — it is the honest statement of a gap.

  Closing it means either giving `figures.score` an in-memory path of its own,
  or giving `fig predict` a scratch destination so a checkpoint can be predicted
  somewhere that is not the store. Neither is urgent: `models/fig-seg/` does
  not exist yet, so nothing has ever been scored on this track. **It waits on the
  first figure-segmenter run**, which is when the shape of the answer becomes
  arguable from evidence rather than from symmetry with the zone track.
