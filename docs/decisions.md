# Decisions and their reasoning

The record of what was settled the hard way — kept intact because the
reasoning is what stops a rule being "fixed" by someone who does not know
why it exists. Headings kept verbatim so citations resolve. Nothing here is
a rule a pass executes; those live in `CLAUDE.md`, the skills and the specs.

**Each entry keeps the names of its day.** A command, file or store named below may since have been
renamed or dropped: the rulings were files, `rulings/*.md`, and are tables of one database now
(`harness ruling`), and `harness/VERBS.md` has the commands there are.

## What the firewall is not

**What the firewall is not** — stated because it was stated the other way for most of
this project's life: it is *not* "reproduce the draft verbatim". That version enforced
the canonicity of whatever `ocr/` happened to hold, and so was **unsatisfiable** over
real recognizer output (CATMuS emits 0% of the inventory, so every correct TEI failed)
and a **tautology** over a model's own reading, comparing a file against its own source
and rendering the result as a verified PASS. Removed from `validate.py` and from
the collation skill.

## The ground-truth loss

Rebuilt and closed, but the design fault it exposed still governs the store layout.
An archive extraction over `gt/ocr/` replaced 17 of the 20 hand-keyed pages with
~1977-byte export shells, and there was no copy anywhere in the repo. **The cause
was that a file's role — machine output or human ground truth — lived only in the
directory name**, while `ocr/` symlinks into `gt/ocr/`, so anything written into
one wrote through to the other. Nothing in an ALTO says which it is: the
`Description` block of a hand-keyed page and of an empty shell are byte-identical.

Hence the rule of the time, which is the whole lesson (the views have gone since, "The views were a
second name for one store"): **`gt/` is what a human has been
through, `ocr/` is only a view over it, and nothing writes through a view.**

The rebuild ran as `/rebuild-groundtruth PP-NNN` and its skill remains normative
for the pass — which is now a *revision* loop rather than a restoration one, since
every page has text. `restore` reports which of the two it did.

The three line invariants that came out of the rebuild — `_lines_from_alto` drops
empty lines, a line polygon can exclude printed text, and `index` is an identity
rather than a position — bind anything touching lines and are stated in full in
`harness/README.md`'s caller invariants.

## The ground-truth rebuild, and what 2-030 settled

**The ground-truth rebuild is finished, and the store has outgrown it.** All 20
pilot pages carry text, and `gt/ocr/` now holds **30** — the balance restored
from `mz/ocr/` predictions rather than from eScriptorium shells, which is the
standing route now that the shells are gone. **The reading half now fans out to
a subagent per page** (`.claude/skills/rebuild-groundtruth/dispatch.md`), each
stopping at a normalized `proposal.json`, with one `harness reading review` server
over the whole batch; `2-045`–`2-047` and `2-031`–`2-036` went that way.
**`2-030` was the one page with ground truth and no `proposal.json`**, and is
not any more — it was adjudicated by the eScriptorium route before the review
loop existed, which left it unrevisable: `restore` refuses a decision set that
does not cover every line, so there was no patch path and the whole of its text
predated every detector now in the loop. It was also the densest Tier-1 page in
the pilot set (fig. 213's 27-line gloss list), i.e. the worst page to have
unexamined. Read through in 2026-08 and corrected in six places. **Every page in
`gt/ocr/` now has a proposal**, so the state is closed rather than merely rare —
but the shape that produced it is not, and a `gt`-with-no-proposal page is
invisible to the store's page list, which reports the store rather than the review
directory.

What that page settled is worth more than its six corrections: **`gt/ocr/` and the
caption text are not independent witnesses on a figure page.** This
ground truth was hand-corrected from CATMuS and the caption block descends from
the same recognizer pass, so three commas the machine invented sat in both
corroborating each other, and only a fresh raster read separated them. Nothing
in either file records the shared ancestor. Same fault as the verbatim firewall,
`review`'s span diff and `train score zones`'s `unseen` row — two inputs that turn out
to be one — arriving through provenance nobody wrote down.

What that measured is worth carrying: **the residual error classes are
`keying_spec.md` §5.1's dropped `g̣` and §5.2's `ɪ`-as-`i`, they survive readers who explicitly report
checking them, and the only safeguard that does not depend on a reader
remembering anything is distributional** — `harness reading counts marks` puts `g̣` at
93.9% of Tier-1 `g` and `ɪ` at nearly 2:1 over `i`, so a page against the grain
is visible without opening a scan.

**That claim is now measured rather than asserted, and computed rather than
eyeballed.** `harness reading corrections` aggregates what adjudicators actually
changed across all 29 reviewed pages: scoped past 2026-07-31 the only class
recurring across pages is `i`→`ɪ`. And `harness reading check --pool` runs the
comparison `dispatch.md` used to ask a coordinator to do by eye — pass a whole
pass's refs, since most pages carry a handful of Tier-1 terms and one page is
rarely a sample worth a verdict. Its `scope: ALL` row against the per-ref rows
is what separates **one reader's slip from a lean every job shares**, and the
second is the dispatch prompt or the keying spec rather than anybody's reading
— the one finding nothing else in the loop can reach.

Two of its three arms are deterministic and also run inside `harness reading
check`, so a reader meets them on its own page. Its prior is leave-one-out
(after `restore` a page's gt **is** the adjudicated descendant of its own
proposal, so including it would be the two-witnesses-that-are-one collapse in
a fourth place) and drawn from density-selected pages, which every report
states in `prior_note`.

## The 1-100/1-101 seam

`1-100`/`1-101` are the corpus's only **adjacent** pair, and adjacency is what makes
them worth more than two pages. The seam between them is a live run-on: `1-100` ends
`<item n="14">`, `1-101` opens at 15, and a `<list>` is not fragmentable, so `harness
seam --continues` linked `list-1-100-1` ↔ `list-1-101-1` rather than writing `@part`.
That is also the first time the ledger's `boundary` column has held a value other
than `unknown` — and it reads `open` off `@next`, which is exactly what a
`@part`-only derivation would have missed.

## Dropped lines

**The segmenter drops whole printed lines, and nothing text-level can see it.**
Whatever text is present is correct, so no lookalike grep, lexicon miss, mark
licence or CER figure disagrees with anything — the page simply has less on it than
the paper does. `1-053` reached restored ground truth missing a two-line closing
paragraph, found only because the footnote-marker check reported a marker whose
body reference did not exist.

`harness lines gaps PP-NNN` is the detector: row-wise ink off the raster, masked
by the existing line boxes *and* by `gt/fig/` zones, contiguous bands reported with
measured geometry. It found **three** of the 20 restored pages and was silent on
the other seventeen. All three are now repaired and the corpus reports **zero**:

- `1-053` — two body lines, a whole closing paragraph. Its `¹` body reference was
  on one of them, which is why the footnote check saw an unpaired marker;
- `1-048` — the centred `CHUKCHEE.` heading, on a page that had been revised and
  restored the same day without anyone noticing;
- `3-005` — the centred `AFFINITY.` heading, 23 px of ink and the smallest
  confirmed dropped line in the corpus.

**The two headings are a class, not accidents** — short, centred, small-caps
section headings — so expect the same across the remaining 812 pages. Figure zones
must be masked or every illustrated page reports its own artwork (`3-006` gave 12
bands, `2-030` two; both go to zero). It is report-only and deliberately **not**
folded into `normalize`: reading rasters costs ~0.19 s/page against that gate's
0.83 s for the whole corpus, so it belongs in the per-page loop and in deliberate
sweeps. `--blot` is the visual counterpart — the page with every line box and zone
painted out, so what remains is uncovered by construction and no threshold can
hide it.

Repairing one *was* `harness ocr adopt-gap`, which appended an empty `TextLine`
to `gt/ocr/`. It is retired, and the reasoning is worth keeping because the
detector outgrew its repair.

**2026-08-05 — the census, and why the repair route changed.** Fixing the ink
detector's blind spot (it masked *rows* rather than boxes, so a line missed
horizontally inside an accounted-for row band was invisible) and sweeping the
book turned three known cases into dozens: ~35 unsegmented folio numerals, ~9
printed rules, a handful of unknowns. That is a different problem from the one
`adopt-gap` was built for.

Three things were wrong with it at that scale, and only the first is about
convenience. It resolved its target to `gt/ocr/` explicitly, so it could not run
on the ~690 pages holding only machine output — and a dropped folio matters most
exactly there, because `reading context` turns the folio into the page's `<pb n>`
witness and nothing infers a page number. Its full route (adopt → review →
restore) was a whole-page adjudication cycle bought to key one marginal numeral.
And it was used **once**, on three pages, in its entire life: the orchestration
doc that should have invoked it never mentioned it, so the route depended on a
human remembering this file.

What replaced it is a store and an editor (since 2026-12-27 the store holds every kind of
line fix, an agent's too: `harness/fixes.py`). `gt/lines/` holds boxes a human drew
over ink the segmenter left unboxed, in raster coordinates, folded into every
page's lines by `lines.page_lines` — so a correction is reachable whichever store
answers for the page. `harness lines add` is where one is given its box, or rules
that a band is not a line at all; it draws and never keys, because the text of a
recovered line is adjudicated in `reading review` and written by `restore` like any
other line's. The three lines `adopt-gap` did create stay exactly as they are:
ratified, adjudicated ALTO. The mechanism died; the data stands.

The same census forced the two ink checks apart. `zones check --ink` asks whether
ink is inside any zone; `lines gaps` asks whether *in-zone* ink is inside any line.
They had been sharing one exemption file, so a band ruled "scanner smudge" while
zoning — a claim about what the zoning need not cover — also stopped the line
check from ever reporting that strip again. A folio dropped inside a
`RunningTitleZone` is what that hid. One file each now, overlaid and never
merged; `harness/corrections.py` carries the argument.

## A detector census over "the 20 GT pages" was really a census over two

**Consequence worth stating because it reads as success: a detector census over
"the 20 GT pages" was really a census over two.** At the start of the rebuild, 17
of the 20 were empty shells (11 still are), so they reported zero flags because
there was nothing to flag, not because they were clean. Any baseline taken before
a page's own rebuild is worthless for the same reason — `1-074` went from 0 flags
to 15 `inventory_glyph` the moment it was restored.

## The error class that survives review

The error class that survives review is the one with no internal signal. A dropped mark
inside an otherwise plausible form reads as correct in the TEI, so nothing flags it and
only re-collation against the page finds it. `1-074` is the measurement: two dropped U+0323
under a `g`, neither caught by my own re-read, both caught by the editor. "Don't normalize"
therefore means *read harder*, not *worry less* — an unexpected form sends you back to the
raster to settle what is on the paper, never to file the oddity as authorial and move on.

## What the detectors learned

**The cut is shared and happens once, at the tokenizer.** `detect_all` used to
publish the raw whitespace-delimited token and strip `EDGE_PUNCT` only inside
the one check that needed it, so a flag reached the collation payload as
`"mêˊmêl),"` — the printer's parentheses glommed onto a Tier-1 form in the one
field a reader acts on. It sent `reading codepoints` and a raster look after
characters that are not in the word, and it meant the string did not compare
equal to the *same form* in `tier1_terms`, which is what let one page's evidence
reach the pass twice in two spellings. U+0027 survives the cut deliberately: it
is the spirant mark, not punctuation.

**`reading context` then suppresses a flag on a token that page has already
ratified**, on the `(line, token)` pair rather than the token alone, so
`detector_flags` is the *residue* — Tier-1 material with no adjudicated reading
behind it, plus the ordinary English triage. `1-151` goes 4 flags → 0. What
survives on a ground-truth page is the floor's own blind spot, which is the
right thing for a triage list to hold.

**That exposed `apostrophe_adjacency` as almost pure noise**, and the fix is the
shape of every filter here. With Tier-1 forms no longer flagged, all 31 surviving
hits over the ground-truth corpus were ordinary English possessives — `wife’s`,
`Krause’s`, `reindeer’s`. But **position cannot decide it**: `keˊlet` mis-keyed as
`ke’let` puts U+2019 between two lowercase ASCII letters, exactly where a
possessive sits. So `english_genitive` requires the shape *and* a stem the lexicon
**positively knows** — not `not _unknown_word(...)`, which passes anything under
four characters and would clear `ke’let` and `kun’s` alike. It fails closed with
no lexicon, and it declines the possessive on an unknown proper noun rather than
guessing. The corpus now reports **one** such flag, `2-045`'s `kun’s`, the tail of
a broken `Kereˊtkun’s` — a Tier-1 stem taking an English genitive, which is
precisely what a shape-only rule would have thrown away.

**The payload's flags now read the joined text**, which both `lexicon` arms have
done since 2026-08-03; this arm builds its own draft and was simply never
included, so it went on reporting `Chuk`/`chee`, `Penin`/`sula`, `direc`/`tions`
as words no dictionary knows — 82 flags → 44 over the ground-truth corpus. **The
draft itself stays line-per-line**: the model reads the raster beside it, and a
draft that silently reflowed would stop being checkable against the page. Safe
only because `index` is carried alongside rather than being a position in either
list. Emptied lines drop with their index, which also keeps `_balance` seeing one
paragraph per page.

**And that surfaced a live hazard in `tier1_terms`: a half of a broken word was
being offered as a form.** `1-101` prints `Torwaˊwaq` as `(Tor-` / `waˊwaq)`, so
the list held `waˊwaq` — a whole token on its line, ratified, and half the word.
A pass naming it gets a truncated form filled in and stamped `#gt`, and every
guard passes, because it really is a token in this page's ground truth: the same
boundary the whole-token check protects at one end (`Qeˊñ` ⊂ `Qeˊñu`), broken at
the other by the compositor's measure. A term is now offered only if it survives
the join as a whole token. **The rejoined form is not offered in its place** —
`Tor-waˊwaq` is a string no line holds, and whether that hyphen is the word's or
the printer's is the ambiguity the join preserves rather than decides. So a
broken form gets no handle and arrives as a flag on the joined text, which is
the correct answer: read the page. Eight forms across the store are in this
state. **Reversed 2026-12-26**: the text now holds each broken word whole, so the
form is offered as printed and its hyphen left to `rulings/hyphens.md`; the hazard was
the half, and no half is offered (`docs/text.md`).

## Licence and bibliographic witnesses

**Licence: two, because this is not one work.** The transcribed text is **CC0** —
a faithful transcription of a 1904 book carries no fresh copyright (EU DSM Art. 14;
US law has never protected slavish reproduction), so licensing it CC BY would assert
a right the edition does not hold, which is the provenance overclaim pointed at the
law instead of at the glyphs. The apparatus — `loi.json`, `toc.json`,
`authorities.json` and their research, the TEI structure, the adjudications, the
annotation layer — is original editorial work and is **CC BY 4.0**. Scopes are
stated on each `<licence>`; where a reuse cannot separate them, treat it as CC BY.
`harness tei header` errors on a settled `@status` granting no `<licence>` at all, that
being the one licence state that reads as finished while saying nothing.

**Bibliographic detail in the header was read off the rasters, and the witnesses
disagree.** The title page (`1-005`) gives the Jesup series as Volume VII and names
no Memoirs volume; "Volume XI" comes off the parts' archival sheets and off the AMNH
catalogue. Both series statements are recorded, since dropping either makes a
citation in it unresolvable. `@source` in the header points at the catalogue record,
`@resp` only ever at a model's reading of a raster — the rank machinery is about
reading pages and says nothing about a catalogue's authority.

## The reading-discipline record (the reader contract's R-items, formerly keying_spec.md §5)

The `§5.n` numbers below are the spec's old reading-discipline classes. On
2026-08-21 that section left the spec for the reader contract, as R1–R10, and §5
became the priors; the map is §5.1 → §5.1/R2, §5.2 → §5.2/R2, §5.5 → R4,
§5.9 → R5, §5.11/§5.12 → R7. Moved here 2026-08-05, when §5 was compressed to
rule → instrument → record per class. The reason for the move is itself a finding: the 1-039…1-044 reader batch
showed that a class restated at length in the system prompt is not thereby
checked — one reader quoted §5.1's 93.9% prior *and* named `vaˊɪrg̣ɪn/vaˊɪrg̣ɪt`
as the documented trap in its own note, then bare-keyed the suffix twice on the
page it was writing about. Emphasis had demonstrably failed; the spec now names
each class's *instrument* instead, and the narratives that established each
class live here, intact, because they are the evidence the compressed register
lines point at.

**§5.1, the bare `g` (five occurrences and counting).** `1-074` is above ("The
error class that survives review"): two dropped U+0323, caught only by the
editor. `3-004` restated it at scale: `-g̣ɪ`/`-g̣ɪn`/`-g̣ɪt` are common
noun-forming suffixes, not merely a kinship-vocabulary pattern (`va'ɪrg̣ɪn`,
"spirit"), and that proposal bare-keyed the suffix across nearly every headword
— the single largest error class on the page. `3-005`, the fourth occurrence,
read several `-mgɪn`/`-mgälqäl` clusters as bare `g` after a genuine 4× look
that seemed to show no dot — and was still wrong on more than one, per the
human reviewer: the 90% figure is a real prior to weight against your own
raster impression, and a "no dot" reading must clear a higher bar than a "dot"
reading precisely because the base rate runs the other way. The fifth
occurrence was the 2026-08 five-reader batch: five drops across three pages
(`2-033`: `Attɪˊg̣ɪtkɪ` ×2 and `vaˊɪrg̣ɪt` ×2; `2-035`: `Čig̣eiˊ-veˊem`),
including the prior-quoting reader above. What finally worked was the contrast
method — both `2-033` and `2-035` corrections came from holding the doubtful
`g` against a plain English `g` on the same line (`danger`/`ger.`,
`representing`) after their readers had looked hard and got it wrong. A sixth
instance, `1-042`'s `Nɪg̣čɪˊen`, was caught at adjudication in 2026-08 by
`reading check --pool`' distributional arm (g-dot at 0.0% across 3 types against the
corpus prior) after four clean mechanical gates had passed the page.

**The corrections themselves, 2026-08 onward.** Moved out of `keying_spec.md`
2026-08-21, when §5.1 had accreted sixty lines of case history for a rule with
two clauses. The rule is a count; these are what the count was built from.

*Record.* The most-corrected class in the project's history: `1-074` ×2,
`3-004` (nearly every headword — the page's largest error class), `3-005`,
`2-033` ×4, `2-035`, and `1-042` at adjudication — five restatements
survived, including a reader that quoted the prior and the trap word, then
bare-keyed it on the page it was writing about. Both `2-033` and `2-035`
were corrected to dotted after 4× stares had failed; `1-042`'s was caught by
`reading check --pool` after four clean mechanical gates. Then `2-104`
(`vaˊɪrgɪn`) and `2-117` (`vaˊɪrgɪn`, `ɪˊê-mñêˊɪrg̣ɪn`) in the chapter-XIV
pass, all three overturned the same way. Each of those corrections was
credited at the time to a contrast crop; §5.13 says why that credit was
unearned — every one of them moved toward the prior, which is the only
direction the method has ever been right in. Those
readers did everything else right — refused the ratified handle, flagged the
line — which is why the rule above is now a count and not an exhortation:
the disciplined disposition still produced the wrong character. Fifteen more
followed across five part-3 batches (`3-004` ×2, `3-005` ×3, `3-011`,
`3-017` ×3, `3-018`, `3-023`, `3-042`, `3-050`, `3-062`, `3-076`), **none of them
word-final** and none caught by a crop: fourteen were named by `reading check --pool`
before a scan was opened, and the fifteenth fell inside the same crop as one that
was. `3-042`'s reader wrote in its own note that *both* `g` in the gloss carried
the dot and then keyed only the second — the class survives even a reader that
has already seen it. `3-005`'s reader argued
the dot away from morphology — "not the `-gɪn` suffix, it is a bare root
`gêl`" — a glyph inferred from what the system ought to contain, which the
ink refused twice on one page. The same
adjudication ran the other way once, and that is the more useful half:
`2-118` had keyed `naˊrg̣ɪn-` dotted, and the dot came off. A rule stated as
"always" would have made that correction unwriteable, which is why §5.1's count
is scoped to word-final and says where it stops.

The suffix-frequency snapshot that §5.1 used to carry (recompute with `harness
reading counts suffixes` / `reading counts digraphs` before citing — 11/20 pilot pages
restored):

| Suffix | Weighted count | | Digraph | Count | | Trigraph | Count |
|---|---|---|---|---|---|---|---|
| `-ɪn` | 89 | | `ne` | 34 | | `gɪn` | 10 |
| `-hɪn` | 28 | | `ɪn` | 32 | | `ini` | 9 |
| `-en` | 27 | | `en` | 31 | | `ute` | 9 |
| `-gɪn` | 21 | | `na` | 29 | | `Nut` | 8 |
| `-lɪn` | 21 | | `an` | 27 | | `erg` | 8 |
| `-lhɪn` | 20 | | `el` | 27 | | `enu` | 7 |
| `-rgɪn` | 16 | | `in` | 26 | | `m-g` | 7 |
| `-ak` | 15 | | `et` | 25 | | `nel` | 7 |
| `-an` | 12 | | `te` | 24 | | | |
| `-un` / `-ut` | 11 | | `ɪt` | 24 | | | |
| `-ɪrgɪn` | 11 | | | | | | |

`-hɪn`/`-lɪn`/`-lhɪn` together are comparably common to the mark-stripped
`-g̣ɪn` family — a second noun-forming family worth the same "assume it, don't
bare-key it" discipline — and `g̣` itself (marks kept for this one figure) is
corpus-wide the 6th most common digraph.

**§5.2, `ɪ`/`i`/`r`.** Word-initial: `1-101`'s `Iᵋplɪˊlɪ` twice on one page,
both corrected at adjudication to `ɪᵋplɪˊlɪ` — and word-initially the corpus
genuinely splits (63 ASCII capitals against 55 small caps), which is exactly
why `detectors.MEDIAL_CAPS`, sharp on medial position (2:509), was blind to the
pair. From the recognizer: a 2026-08 reader keyed `2-033`'s `Attɪˊg̣ɪtkɪ` as
`Attrˊgɪtkɪ`, taking CATMuS's `r` — and the standing "CATMuS is not a witness
to any *non-ASCII* glyph" rule did not reach it, because the recognizer's error
*is* ASCII; the rule was rescoped to "not a witness to what any character is
wherever an inventory glyph could stand". The residual class: four instances
over two 2026-08 batches survived into adjudication (`2-047` lines 15 and 17,
`empeiˊkɪn`/`hɪshoˊlan`; `2-031` line 33, `Uˊnpɪñe`; `2-035` line 14,
`velerkileˊlɪt`), and every one was on a line whose reader had explicitly
narrated the check — `2-031`'s wrote "checked closely against the ɪ elsewhere
on the page and read as plain ASCII i (x-height, dotted)" and was wrong. A
confident negative here carries no more weight than an unexamined one.

**§5.5, stress reasoned in `resolved` and not typed in `text`.** `3-004`'s
proposal reasoned "post-vowel, not-in-b/p/d/t/g/k, not V_V → stress U+02CA, not
apostrophe" correctly in `resolved` on line after line — and `text` kept the
literal `'` anyway, on 33 of 71 lines. `reading check` reported the exact
signature (`resolved/text mismatch`, `in resolved not text: U+02CA`) on nearly
every affected line, and the reader dismissed it as narrative-formatting noise.
The same diff class repeating across many lines is the tool reporting something
systematic; and after writing `resolved`, `text` must be re-read character by
character against it, because reasoning about a mark and typing it are two
different acts and nothing enforces that the second followed the first.

**§5.9, the convenient smudge (two rulings).** `1-048` prints
`reindeér-breeding`, and at 4× the mark over the second `e` is a solid tapered
wedge at type weight and slant — categorically unlike the round artifact dots
littering the page, and so read as ink from the forme. The editor's ruling: a
serendipitously shaped smudge. The lesson is not that the observation was
careless; it is that *shape quality at magnification cannot by itself separate
a sort from a smudge*, so it is never evidence enough to adopt an uncatalogued
codepoint on. What worked was suspending judgement: the proposal keyed the
letter as printed and said in `note` that U+0301 is catalogued nowhere in the
inventory and would be the corpus's first combining acute — which put the call
in front of a human instead of into the corpus. `1-060` made it a class: CATMuS
read a combining acute over the `e` of `“Chief of the Chaun Chukchee”`; at 4×
the mark is an irregular blob touching the `f`'s ascender, and the same page
supplies a control in the clean tapered ˊ of `tɪkêˊ-vaˊg̣lɪñɪn`. Keyed `Chief`,
flagged, ruled: another conveniently diacritic-shaped smudge. The disposition
is the same whichever way the shape argument points, because the codepoint
being uncatalogued is what decides it, not the ink — and it was the *second
witness* that made `1-060` cheap: recognizer saw a mark, reading pass did not,
and the disagreement surfaced itself, which is an argument for reading against
`mz/ocr/` rather than alone.

**§5.11, the note that argues correct text wrong.** `2-031` keyed its three
footnote openers correctly as `¹ ² ³` and attached notes claiming plain ASCII
digits had been keyed, "per the precedent recorded for 2-034 in keying_spec.md
§2.10", predicting the half-open-pairing check would flag the page and that
this was expected. Almost certainly the text was repaired mid-pass and the note
never re-read; left standing, an adjudicator reading a confident rationale
beside correct text is being argued into breaking it. The first diagnosis of
this blamed the reader, and was wrong: §2.10 then named `2-034` and printed its
defective opener as a worked example, so a *record of the error* read as a
*statement of the convention*, and both readers of that batch cited the section
in full for opposite conclusions. The passage was rewritten, and the standing
caution came out of it: **when a reader misapplies a rule, read the rule before
concluding it was ignored.** The quotation requirement (§5.11) is the check
that "I read it" is not — neither reader could have quoted a sentence
supporting a plain-digit opener, because there is none.

**§5.12, the invented second witness (two in one batch, different readers).**
`1-022` keyed `Plates V` — correct — and wrote that the first numeral
"measured against the V of VII in the same strip the two are the same height";
they are not (the `v` sits at plain x-height, `VII`/`XIV` are visibly taller
small caps). `1-021` ruled a speck over the `t` of `list` to be dirt — correct
— and wrote that "CATMuS read it as an apostrophe (`list'`)"; the machine text
reads `1 See list of authorities quoted, p. 3.` and contains no apostrophe.
Both claims were one command from being checked and neither was. An invented
corroboration is worse than no note, because it is exactly the thing that
stops the next reader looking — and it will be believed, since the text beside
it is right.

**§2.10, the worked example that read as a convention.** `2-034` printed body
reference `dances.¹` against opener `1 See Chapter XIV.` — the defect the
half-open-pairing check was written against, since repaired
(`gt/ocr/chukchi-2-034.xml` keys `¹ See Chapter XIV.`). While §2.10 recorded
that history with the defective opener printed inline, a 2026-08 reader keyed
a page's openers as plain ASCII and justified them as "the precedent recorded
for 2-034" — the §5.11 story above. The spec's statement is now scoped flat:
no plain-digit convention for footnote markers exists anywhere in the corpus,
no page is a precedent for one, and a detector firing on your output is the
rule working, never a convention you have joined.

**The spec was consolidated on 2026-08-21, and why.** It had grown to 1063
lines, half of them case history, with the same rule patched in two or three
places at different scopes as exceptions were met — and the transcriber error
rate rose as it grew. The specific mechanism, in the editor's words: a narrated
one-off exception teaches the model that exceptions exist, and it starts finding
them. The spec had said word-final `-gɪn` was never bare; a bare one turned up
*compound-medially* (`2-118` L25, `naˊrgɪn-mñêˊɪrg̣ɪn` — a root that happens to
end in those letters, dotted at the true word end); it was written up as an
exception in two places, and readers read the patch as licence and began
undotting blatant word-final `-gɪn` across two part-3 batches. The rule's
*scope* was what needed correcting — "word-final" means the last letters of
the word — and the spec now says that and nothing about the case. The general
rule the rewrite follows: an exception is either a scope correction to the
rule or it is not spec material; one `Attested:` line per rule, and the
narratives live here. The reading-discipline items left the spec altogether
(a reader's instruments are not character inventory) and became R1–R10 in the
contract, which was deduplicated in the same pass: the reader's system prompt
went from ~124 KB to ~72 KB.

**Spirant and pause left the inventory in the same pass.** The p. 10 key (scan
`1-030`) prints them as two distinct sorts — the spirant row `b‘ p‘ d‘ “ g‘ k‘`
with a raised *turned* comma, the pause row `yiñe’a` with a raised comma — and
the spec had encoded both as U+0027 on the ASCII-policy argument that their
environments are disjoint. Neither has ever been seen in the corpus: every
raised comma-shaped mark examined in either environment was stress on
adjudication, and `3-004` alone mistyped stress as `'` on 33 lines while the
detector passed a `'` after b/p/d/t/g/k in silence as "licensed spirant". The
one legitimate apostrophe in the whole book is an ordinary curly one in an
Iñupiaq form quoted from another author in that author's notation. So the spec
no longer assigns the two marks a codepoint or a row; U+0027 joined §3's
forbidden list inside Tier-1 spans with stress as what it traps, and
`detectors.apostrophe_licensing` now reports every straight apostrophe in a
Tier-1 token as unlicensed. The key's rows remain the record of what Bogoras
*declared*; the corpus is the record of what he set. The ᵉi row of the same key
prints its onglide with a mark that resembles the spirant's turned comma more
than a superscript *e* — noted, not acted on; U+1D49 is settled.

## Collation moved behind ground truth, and the generator that made it possible

The collation pass used to run on "whatever draft is current" — `ocr/`, the view,
resolving to `gt/ocr/` where a human had been and `mz/ocr/` otherwise. That was
written down as a feature: ground truth was **a better input rather than a
disqualifying one**, the inverse of the reading loop's rule, and it meant collation
did not have to wait.

What it cost was a pass that could not see the rank of its own input. The same bytes
arrived whether an editor had adjudicated every mark at the raster or CATMuS had read
the page once at ~91% on the ASCII and **0% on the inventory**, and nothing in the
payload distinguished them — an empty `tier1_terms` meant "no ground truth" on 802
pages and "ground truth with no marked forms" on `3-063`, which call for opposite
work. So `page_state` existed to say which, and the contract carried a section headed
"the tautology hazard" telling the model that what reached it under a machine label
was usually a careful human's reading, and that treating it as confirmation compared
a file against something already agreeing with it.

All of that was defence. **A comparison whose witnesses may be one witness must say
so** — and the honest response, once the ground-truth loop had run far enough, was to
stop having two rather than to keep describing the hazard. `tei queue` now refuses a
page without `gt/ocr/`, and `page_state` and `catmus_draft` are both gone from the
collation payload: the first could only ever report one value, and the second was a
lower-ranked second copy of the page's text sitting beside the file under review.

The second half is what made the reversal worth making rather than merely safe.
`gt/zones/` records, on all 832 pages and keyed by a human, **where every paragraph
begins** — `MainZone-P` against `MainZone-Continued` — plus which blocks are
apparatus, which is the footnote apparatus, and which is a block quote. A collator
was re-deriving all of it by eye from the raster. A second derivation of an
adjudicated fact can disagree with the first, nothing downstream can tell which is
right, and the disagreement is invisible because both readings look like prose.

So `harness tei generate` builds the page by rule into `mz/tei/` and the pass reviews
it. Three consequences worth recording:

- **The pass acquired a baseline.** `harness tei diff` compares the generated file
  against the collated one, which makes "did the collator invent this structure?" a
  question with an answer for the first time. It was unanswerable for every page the
  authoring pass produced.
- **`claim` copies the baseline into `tei/`,** because the collator's Bash surface is
  an allowlist with no `cp` in it and must stay that way: a copy it could perform is
  one it could perform in the wrong direction, back over the baseline. The guard hook
  refuses writes to `mz/tei/` outright — its existing `*/tei/chukchi-*.xml` allow
  matched that path exactly as well, which is the over-broad-arm failure
  `test_reader_guards.py` was written against, found in the act.
- **`reconcile` grew a fourth state.** Once claiming creates the deliverable, the
  deliverable's presence stops meaning the agent came back — a collator that died on
  its first turn leaves a file that a presence check reports as finished work.
  `CLAIMED, unedited` is byte equality against the baseline saying otherwise.

**What the generator will not do is the load-bearing part.** Headings, tables, verse
and captions all fall into `MainZone-Other`, whose `rank: null` is the store
declining to tell them apart; note anchoring, figure placement and language identity
are readings. Each leaves a comment naming itself, and `tei diff`'s `gen_comments`
counts the ones still standing — so an unfinished page is detectable rather than
merely unfinished.

The sharpest case is the last. Every ratified Tier-1 token is lifted into an empty
`<foreign index="N"/>` carrying **no `xml:lang`**, and `validate` errors on a
lang-less `<foreign>` — which turns each into a question with exactly two answers:
name the language and let `tei expand` write the adjudicated glyphs in, or unwrap,
because it was never a foreign form. `tier1_terms` is a floor over inventory marks
with no language awareness, and U+0308 combining diaeresis *is* an inventory mark
(`ë`, `ä`), so it fires on `Döring` — ordinary German in English prose — exactly as
on a Chukchee form. A generator that named a language there would be inferring one
from the shape of a word, which is the firewall's failure mode one category over from
glyphs. The gate closes a hole that predates all of this besides: a hand-written
`<foreign>` with text and no language used to pass in silence.

## The request models were rewritten from memory, and two of three failures were silent

Splitting `webui.py` into `harness/web/` moved each editor's routes into its own
module and gave each POST a Pydantic model. The zones save model was written from
recollection of the payload rather than from the file that builds it, and got
three fields wrong at once: `exempt` declared a `bool` where the client sends the
list of exempted order rules, `anchor` where it sends `nudge`, and `figures` where
it sends `figs`.

**Only the first was loud.** A type mismatch is a 422, so `Enter` saved nothing and
the editor was visibly broken — annoying, immediately noticed, fixed in a line.
The other two are the shape worth recording: **Pydantic drops undeclared fields
silently**, so once the type error was gone the save would have returned 200,
printed its usual `saved gt/zones/…: 5 zones` line, and written neither the column
nudge nor anything at all from the figure track. A save that reports success and
stores less than it was handed is this project's defining failure in miniature.

Two things made it possible and both are now closed.

**Nothing tested the route.** Every existing zones test calls `save_payload`
directly with a hand-built dict — the right shape for testing the store writer, and
it means the model was in no test's path. `test_web_contracts.py` goes through the
router, against a `tmp_path` root because `gt/zones/` is tracked and somebody may
have the page open while the suite runs.

**The contract is written twice in files that do not import each other**, so
agreement was nobody's property. The same file now holds each endpoint's real
client body beside its model and asserts in three directions: the model accepts
what the client sends, drops none of it, and declares every field the server-side
consumer reads. The third direction found a second live bug on its first run —
the edition server's entity-creation route reads `triggers` and `since` off a
model that declared neither, so an entry created with either would have been
written with the placeholder trigger row and no `since:`, and would have looked
complete.

**A default is not always harmless, and `figs` is the case.** `save_payload` asks
`"figs" not in payload` to decide whether the figure store is touched at all,
because `views build w-figs-blotted` keys the segmenter's training rasters off `gt/fig/`'s mtimes
and rewriting 252 identical files during ordinary zone keying would stale every one
of them. A `list[dict] = []` default puts the key in *every* dump, which on a
figure-less page trips the store's deliberate refusal to write an empty figure file
and fails the save outright. The field defaults to `None` and the route dumps with
`exclude_unset=True`; both halves are pinned, since either alone restores the bug.

The same refactor left `nav()` and `navStore()` navigating to a bare `/` while the
editors are mounted under `/zones` — so the arrow keys walked to the shell's front
door and read as dead keys. Every other URL in every editor's JS was already built
from `B`, which is what made the two exceptions easy to miss and easy to find once
looked for.

## An empty list meant "delete everything", in six places

A probe of the editors' HTTP endpoints posted `{"ref": "1-097", "lines": []}` to
`/lines/save` against the working tree. `lines_ui.save_payload` writes before it
reaches the call that then raised, so the request deleted
`gt/lines/chukchi-1-097.xml` — a box a human had drawn over the folio "71", ink
the segmenter missed — and the unrelated `OSError` that followed read as a
session-state problem. Nothing was lost: `.prev` is written before the unlink and
the file was committed. The `.prev` and `_ink_exempt.json` mtimes, both 19:14, are
what identified it, after the cause was first reported as unknown and the user
went looking for a bug in their editor.

**The defect is a collapse of two different things into one value**, and it was
in six places. `corrections.save_lines` deleted the file on an empty list.
`corrections.set_ink_exempt`, `zones.set_ink_exempt`, `zones.set_exempt` and
`figures.set_rule_exempt` all pop the page's entry and rewrite their JSON on one —
with no `.prev` and no journal, so they are *less* protected than the thing that
actually broke. `review.save_decisions({})` replaces a page's whole adjudication
with nothing, in the store this project has already lost work in once.

**This is the `figs` presence rule with its siblings unlooked-for.** One commit
earlier, `/zones/save` learned to send `exclude_unset=True` precisely because an
always-present `figs: []` would have meant "the figure track was emptied". The
same reasoning was never carried to the neighbouring keys, and it could not have
worked there anyway: `payload.get("ink_exempt") or []` turns an absent key back
into an empty one on the very next line. A guard at the model that the consumer
undoes is not a guard.

**The rule that replaced it has two layers, chosen by what the destruction
costs.** A *route* may never manufacture an intention: absent is not empty,
enforced with `if "k" in payload` rather than `or []`. A *store* that destroys an
authored artifact demands explicit intent: `save_lines` and `save_decisions` take
`withdraw=`, and refuse an unstated empty save naming what it would have taken.
The four exemption sidecars get only the first layer, and that asymmetry is
deliberate rather than an oversight — an exemption is a ruling that can be
re-asserted by making it again, while a box drawn over unrecognised ink exists
nowhere else.

The two existing precedents were already right and were not generalised in time.
`figures.save_figs` refuses an empty page and names `harness leaf answer --no-pictures`;
`zones.save_zones` refuses one and names three verbs that say different things.
Both could refuse outright because both stores have a withdrawal verb.
`gt/lines/` has none — the editor *is* how a correction is withdrawn — so the
intent travels with the call instead, and the browser asks before sending it.

**A refusal that cannot be read is a refusal that did not happen.** None of this
would have reached a human: `errors.install` answers in JSON only for endpoints
marked `@fetched`, and every write endpoint was unmarked, so a raised `ValueError`
came back as an HTML page. `lines.js` parsed the body before checking the status
and `zones.js` parsed it on the error path, so both turned the message into a JSON
parse error. Two carefully worded refusals — "no zoning", "boxes lie in no zone" —
had been unreadable since they were written. The write endpoints are marked now
and both clients check the status first.

The message bar moved with it. It was a `<span>` in a `white-space:nowrap` top bar
with `margin-left:auto`, so a sentence was clipped to whatever room the counts
left, and on a crowded bar to nothing. It is a full-width strip at the foot now,
absent until there is something to say, dismissed by a click, with the issue strip
riding above it on a measured offset rather than under it.

**And the process lesson, which is mine.** The probe should never have run against
the working tree. `gt/` is tracked, a page was open in a browser, and I had
refused this exact call for the zones store in the same script one case earlier —
the reasoning was available and applied too narrowly. Endpoint probing belongs
against a temp root, or in a test, or not at all.

## The double-duty toponym, and the alias that swallowed its own link

This book names a bay, a cape and an island off the village on it. `Kuluˊči` is
the village; `Kuluˊči Bay` is the bay, eight times over; `Čeˊčin Bay` is the bay
at `Čeˊčin`, `Karagha Bay` the bay opposite the island `Karagha`, `Kanchalan
Hills` the hills above the `Kanchalan`. There are eleven of them. Until this
sweep the store held only the inland member of each pair, so every one of those
spans linked the wrong referent — and the reading view showed the reader an
encyclopedia entry for a village where the sentence said a bay.

Adding the bay looked like it would fix it and did the opposite. `match` is
non-overlapping and longest-first, so `Kuluˊči Bay` claimed the span; and
`_entity_spans` refused any hit that overlapped a Tier-1 handle without exactly
coinciding with it, so the claim was then dropped. The refusal was correct on the
rule as written. It was also silent: the page lost the bay's link, lost the
village's link along with it, and said nothing about either. **A rule that
refuses has to say so, or an editor reads the absence as "no name here".**

Two changes, and they are different in kind.

**Containment now encloses.** The old rule admitted only coincidence, on the
argument that it is the only relation needing no opinion about where the form
ends. Containment needs none either — *both* of the handle's ends are inside the
alias — and it is what every one of these eleven looks like: an English feature
word wrapped around a native form. What is written is the coincide case one step
out:

    <rs ref="water:kolyuchin-bay" resp="#mz"
      ><foreign index="2">Kuluˊči</foreign> Bay</rs>

with the alias's remaining text required to be ASCII, so the `#mz` element still
carries no glyph a rule would be originating, and the inner `<foreign>` untouched
and keeping its own rank. `_emit` learned to nest for it, and nests only on
containment — a partial overlap is still first-one-wins.

**A partial overlap is still refused, and now leaves a comment.** It is
reachable: `_AFTER` forbids a following letter or combining mark but not a
hyphen, so an alias can cover the first half of a hyphenated handle and stop
inside it. Nothing may pick the extent there. What changed is that the reader
hears about it.

Alongside them, a smaller instance of the same failure. `auto_forms` withholds a
link for three reasons — contested form, `auto: no`, unratified entry — and the
generator's comment named the second whatever the reason was. Forty-two entries
scaffolded in one afternoon are all `proposed`, so the ordinary message was
telling an editor to raise an `auto:` field that already read `yes`. Each reason
now says itself, and the unratified one prints the verb that settles it.

The same afternoon turned up a third: `map_context` read `edition/geo/`'s `absent`
block as strings when its rows are records, so `.lower()` raised on every entity
with no extent. It had been latent since the block widened, because almost every
entry had a shape; a batch of bays and capes with neither `area:` nor `geo:` made
it the common path, and the map view 500'd. `geo.absent_row` was already the
flattener and already tolerated both forms — it simply had one caller too few.

## The atlas drew a box nobody could have declared

`land:russian-far-east` has no shape, so its map's viewBox came from the union
of every descendant's extent. Two of them set three of its four sides: the
[[river:lena]] reaching 103°E and 72.9°N, the [[river:amur]] reaching 41.7°N —
rivers Bogoras names ten times between them, as distant comparanda. The map was
a quarter of the northern hemisphere, bent round the pole, with Alaska in shot,
and every one of the sixty-odd entries under it inherited that frame.

**Three separate defects, found one behind the other, each hiding the next.**

**A frame that could be declared.** New optional `frame:` on an entity — four
degrees, west south east north — overriding whichever frame would otherwise have
been derived and nothing else. `extent_of` is untouched, so an ancestor still
sizes itself on the real geometry and `member_shapes` still draws everything
beneath: *where to look*, not *what is there*. Both defaults have a case they get
wrong, and one field answers both — a shapeless container sized by whichever
descendant strayed farthest, and a shape framed on its parent, which is what
makes a shape mean something until the shape is `land:chukchi-peninsula` and
Chukotka's box packs thirty-four villages into a corner. A parent's declared
frame is what its children frame on, or the field would fix one page and leave
every page under it drawn to the box just declared wrong.

**A viewBox that was always square.** With the frame declared, the map barely
changed. `Frame` scaled to `max(width, height)` and emitted a 1000-unit square,
so a wide frame was zoomed to its width and padded with empty sea: measured, the
Northeast Siberia box filled 89% of the square horizontally and 42% vertically.
More than half the picture was margin, and the map came out at very nearly the
zoom of the thing it was drawn to improve on. The viewBox takes the frame's
aspect now; `svg.map` is `width:100%; height:auto`, so that is simply a shorter
map. `CULL` had to learn the same lesson — culling y against the width would
keep half a coastline nothing can see.

**And the projection, which is why no declared frame could have worked.**
Lambert azimuthal equal-area, centred per map. Meridians converge toward the
pole, so a latitude/longitude box is a curved trapezoid: on the Northeast
Siberia box the west bound projected **twice as far out at its southern end as
at its northern one**. A viewBox is a rectangle and had to be fitted to the
bounding box of that, so it was sized by the southern corners — which is how a
frame declared from the Yana to Cape Prince of Wales reached Manchuria. The box
was not what got drawn, and no number a human wrote in it would have been.

It is equidistant cylindrical now, standard parallel per map: meridians parallel,
parallels horizontal, **a latitude/longitude box a rectangle**. The cost is equal
area, which was the old projection's second argument — comparing this basin
against that one inside one frame. It is real and bounded: scale error is
`cos(lat0)/cos(lat)`, so across the 21° of the widest frame in the store a shape
is at worst about a third too wide at the north edge, and the ordinary case — one
basin, one village — is a zoom at which every projection agrees. The old
projection's *first* argument was never load-bearing: the antimeridian is safe
because `tools/build_geo.py` normalizes longitudes into one continuous window and
welds across 180 before anything is drawn. `project` wraps the longitude
difference into (−180, 180] anyway, so 185 and −175 still land on one point
whatever window a caller holds.

**Then the map became legible and turned out not to be.** Land regions,
watersheds, open water and settlements all drew in one accent, which on a narrow
frame is one or two shapes and on a wide one is fourteen watersheds, five regions
and three stretches of sea in a single field of outlines. The shape kind is
declared in `edition/geo/` and now travels on the path as `data-kind`, one hue each.
Deliberately **not** the prose vocabulary, which then grouped `place:` and
`water:` into one hue because in a sentence "place or person" is the question —
and on a map that was the wrong axis twice over, `place:` covering a peninsula
and a mountain range alike. The pins took `--pin`, a theme token that had been
declared and never used.

**That "wrong axis twice over" was the first statement of the defect, and it was
about the classes and not about the map.** Colouring by shape kind was correct
and remains so, but it had been *forced*: the entity class could not tell a
coastline from a drainage divide because two classes were carrying four kinds of
thing. Splitting them into `place:`/`land:`/`river:`/`water:` — a point, a
region, a basin, a body of water — put the class 1:1 against the shape kind it is
drawn from, so `geomap.css` keys off `data-kind` by choice now rather than for
want of an alternative, and `edition.css` can separate land from water in prose
with the map already agreeing. Fixing that also uncovered a plain CSS defect the
palette had been hiding: `a.node` declared its own `--link` fallback at the same
specificity as the family rules and two hundred lines below them, so every node
in the atlas tree came out accent-coloured whatever its class. A default that
ties with the rule overriding it is not a default; the default moved to `:root`
and no consumer declares `--link` at all any more.

**What this cost, and the lesson.** Four rounds, each fix revealing that the
previous symptom had a second cause underneath it, and each round I reported the
thing fixed rather than checking whether the picture had actually changed. The
frame and the aspect were both real defects and neither was *the* defect; a
render compared against the previous render, rather than against the
description of what should happen, would have found the projection two rounds
earlier. `harness/tests/test_geomap.py` now holds the box-is-a-rectangle
property directly, which is the assertion none of the three rounds could have
been argued past.

## Part 3 was read below source resolution for twenty months

`scans/` was `pdftoppm -r 300` over `pdfs/`, and nobody had read what was inside
the PDFs. They are MRC-layered: a 1-bit JBIG2 master per page, plus separate
embedded JPEGs for the photographs. **Every master is placed at scale 1.0 and is
exactly 300 dpi.** The parts differ only in the arbitrary paper size each scan was
wrapped in, and rendering the *page box* resampled a master that could have been
copied.

What that cost, per part:

- **Part 1** — the master sits centred in a box 43 px wider, so the extra is white
  padding. Harmless in itself, but the offset is *fractional*: 5.13 pt is 21.375 px,
  so poppler resampled every pixel of every page for a shift of three-eighths of one.
- **Part 2** — the box already was the master's size, and poppler smeared it anyway.
  247 grey values out of a 2-value source, 550 KB where the master is 125 KB, 10.2 %
  RMSE against it with the letterforms perfectly aligned. All of that difference is
  fabricated edge antialiasing.
- **Part 3** — part 2's layout jammed onto A4, so the render is **cropped, not
  squeezed**: ~35 px off each side. Every part 3 page was segmented and OCR'd on a
  raster missing 2.7 % of its width. Those pixels are verified blank on all 202
  pages, so nothing was lost — but that was luck, and nothing had checked.

**The doc had the number and the number was wrong.** `docs/rasters.md` said part 1
was "295.5 dpi" and part 3 "308.4 against an A4 page box". Both came from dividing
the master's pixel count by the *mediabox* rather than by the image's own placed
width. It is the arithmetic that made the corpus look like three different scans
needing a per-page ratio, when it was one uniform scan needing a per-part
translation. A figure derived from the wrong denominator is worse than no figure: it
had been sitting there, precise and quotable, for as long as the tree existed.

The correction is `tools/extract_scans.py`, which cuts the rasters from the layers
instead of rendering them, and `harness/migrate.py`, which translates every stored
coordinate rather than scaling it. Two things worth keeping from how it went:

**The idempotence guard could not be the dimensions.** Part 2 is 2550×3525 before
and after. A size check cannot distinguish "correctly untouched" from "not yet
reached", so a partial run would have looked complete — which is why there is a
receipt at `data/_migrated.json` instead.

**The integrity gate that came for free was the vacuous one.** The existing
migration hashed `String/@CONTENT` before and after. `gt/zones/`, `gt/fig/` and
`mz/zones/` carry no `String` at all, so that digest would have passed on 1,450 of
the ~2,000 files it touched while checking nothing. What actually holds is a
structural digest — ids, labels, and every box's extent — and it holds *because* the
operation is a translation: an extent that moved would mean the code had stopped
doing what it says. The first version of it also hashed `Page` and `PrintSpace`,
which are supposed to change, and duly aborted all 832 pages. A gate whose first run
fails everything is either a real finding or a wrong gate, and the way to tell is to
name what it should be blind to *before* looking at the count.

## Six spellings of "what made this", and the one that let a report name a model it never loaded

Every `mz/` store already recorded something about its producer and no two
recorded it alike. `mz/zones/` and `mz/ocr/` wrote a `<Processing>` block from
four hand-built places; `mz/fig/` wrote a bare
`f"{model_path} sha256:{sha[:16]} device:{dev}"` from a fifth and a rule
description from a sixth; `mz/tei/` wrote an XML comment, which no XPath reaches,
no schema constrains and `tei validate` could not see.

**The cost was not the duplication.** It was that `mz/fig/` held two kinds of
claim — a segmenter's guess from `leaf predict`, and the scanner's own MRC
segmentation from `leaf queue` — as two free-text strings no reader could tell
apart without matching prose. `figures.score` took a `model_path`, used it only in
the returned dict and always compared `mz/fig/` against `gt/fig/`. So
`train score fig --model M` named a checkpoint it never opened, over a store that might
hold no model's work at all: a diagnostic answering a question it had not asked,
in the store's own report. Fluent nonsense inside the instrument built to detect it.

The correction is one record with a **`kind`** field (`harness/provenance.py`) and
one writer behind all six sites. A rule's output and a model's guess are both
`#mz` and neither outranks a human; they are not the same witness, and the store
now says which it holds.

**A machine-readable block declares itself, and legacy free text reads as
unwitnessed.** This is the part worth keeping. `read_producer` could have scraped
`model:` out of the old prose — it is right there, and the parse is four lines.
Then `corpus provenance` would have reported every store fully witnessed before a
single file was rewritten, the backfill would have been indistinguishable from a
no-op, and the one instrument built to prove the change would have been the thing
that concealed it. A census whose number cannot move is not a census. The marker
is a leading `harness: 1`; the number moved 0 → 236, 0 → 717, 0 → 749 as each
store was rebuilt, which is what proved the rebuild.

**Moving `mz/tei/`'s stamp into `<appInfo>` nearly broke `tei diff`, and the test
that should have caught it was the test that hid it.**
`test_diff_says_it_cannot_tell_rather_than_saying_no` built its "page with no
stamp" by regex-stripping the XML comment. Once the stamp was an element, that
setup produced a page that still carried one, so the test asserted nothing about
the case it names. It failed loudly here only because the *assertion* happened to
still bite; a differently-worded assertion would have gone green and stayed green.
A test whose setup constructs its precondition by removing a specific encoding
decays silently the day the encoding changes. `_producer_stamp` reads both forms —
every page collated before the move carries the comment, and `SURVIVING` still
lists `generated:` for that reason — and the fallback is pinned by a test that was
mutation-checked by deleting it.

## A ruling that did not clear what it made false, and a docstring that outlived its mechanism

Ruling a leaf `plate` or `blank` in the editor saved the ruling *and* whatever
zones were on the canvas, and never touched `mz/zones/` at all. So 32 leaves kept
a segmenter's guess at a text column they do not have — 98 zones against 1 in
ground truth, 57 of them `MainZone-P`, several on paper with no ink on it — and
two kept a human's. `1-325`, a plate, carried eleven paragraphs decoded out of a
photograph's tonal bands. Nothing read any of it, because `gt/` outranks `mz/` in
the view; that is a fact about today's consumers rather than a property of the
store, and it is the reason the residue survived a year without a symptom.

The rule is `exempt => no zones`: a leaf has no text column, so there is nothing
for a zone to be, and the kind in the split lists is the whole record that a human
looked. Ruling one now clears both stores, after a confirmation that fires only
when there is something to lose.

**The empty ALTO was the older spelling of that record, and a docstring still said
so.** `has_zones` read: *"A plate carries no text column, so its correct
segmentation is zero zones; an empty file is that record… Only the file's
existence separates 'looked at, holds nothing' from 'not looked at'."* That was
true before the leaf kinds existed and false after — the kinds took over both jobs
— but the prose stayed, and it was cited here as the reason the files had to be
kept. **Prose in this repo carries a date it does not print.** A comment that
describes a mechanism is evidence about the mechanism *as it was*, and the
question to ask of one is not "is this well argued" but "is what it describes
still what happens". The cost of not asking was an argument for preserving 115
files whose whole justification had been superseded.

What replaced it is two predicates, and keeping them apart is the point.
`has_zones` is a **file** question — the editor's store selector and its
paragraph pill ask it, and gating those on the other one drew `gt — 0` for a page
whose ALTO had just been deleted, the old convention coming back as a live-looking
number. `keyed` is "has a human been through", which a ruling answers as fully as
keying does; the Done button, the progress count and the itinerary's resume ask
it, and reading them off the file reported every plate in the corpus as unfinished
and sent the resume back to the same plate every session. `settled_refs` is the
same distinction one level up, for the sweep and the page list.

**Reading the ink is not the same as reading the policy.** `1-245` is a plate
carrying a real running title — "BOGORAS, THE CHUKCHEE." and folio 189 — with a
`RunningTitleZone` sitting exactly on it. Looking at the raster, that zone is
correct, and it was defended here as correct human work the rule would destroy.
It is not: most plates carry a running title, they are deliberately ignored, and
the folio propagates through the seam ledger instead. Zoning one records nothing
the corpus reads and leaves a text-page label on a leaf that is not a text page.
The ink was evidence about the ink and about nothing else; the store's rule was
the question, and it is not answerable from the page.

The counterpart failure is on the same two leaves. `1-316` is blank — no ink at
all bar two specks of scanner dust — and its keyed `MainZone-P` was read here as
"a folio number or a signature mark, and the human keyed exactly it". A
justification was invented for a mark that has nothing under it, in the middle of
a report about other instances of exactly that. Look at the page.

## The geometry change was a transaction nobody had written down

"Part 3 was read below source resolution for twenty months" ends with the
correction: cut the rasters from the layers, translate every stored coordinate.
What it does not say is how that correction was *performed*, and the answer is a
PEP 723 script, a hand `mv`, and a receipt written afterwards.

The script could not be tested. `tools/extract_scans.py` declared `pymupdf` inline so
that it ran in an environment with no harness in it, and the isolation was argued for
here as a firewall: a script that cannot import the package cannot drift into being
part of a loop. That argument was about a hazard nobody had met. What the isolation
actually cost was the assertion that mattered — no test could say that a master placed
at a known offset came back at that offset — and it cost it for the whole twenty months
the wrong rasters were in use. **A firewall around the one piece of code with no second
witness is not a firewall.** The cut is `harness/scans.py` now and
`harness/tests/test_scans.py` holds the arithmetic: the placement, the snap, the
integral paste, and each of the six refusals firing.

**The manifest had no reader, so its numbers went unchecked.** `data/pdf_images.json`
was written by the script and read by `figures.py` for one check; nothing printed it,
so nothing compared it to what the docs said. Two errors sat in it undisturbed. The
first is the one the entry above is about — "295.5 dpi", divided by the mediabox. The
second is smaller and was still there when this group was built: the comment claiming
`1-303`'s master is 2824×3866, among neighbours at 2781×3866. It is 2824×3897, which
`scans census` prints in a table of five rows. Both numbers were precise, quotable and
never read back off the thing they described.

**The swap was the missing verb.** `--rasters DIR` wrote a sibling tree and a human
was expected to move it into place; the coordinate migration was a second command; the
farms were rebuilt by a third, if anyone remembered. Those are one operation — every
box in six stores, two band ledgers, a cache, the painted farms and the review images
describe pixels in a particular master's space — and performing it in three steps means
each step can be the last one that ran. `scans swap` is the transaction: stage, verify,
move, receipt.

Three things fell out of writing it down that were not visible while it was three
commands.

**The shift is manifest-to-manifest, and `offset` is not it.** `offset` records where
a master sat inside the legacy pdftoppm space. It is spent — the stores left that space
— and a re-cut needs `new placement − old placement`, per page. Reaching for the field
that is already in the file would re-apply a shift that had been applied once. The
legacy migration is now that same function with its arguments defaulted, which is what
keeps the tested path and the path that will actually run next from being two paths.

**Part 2's hazard has a second form, and it aborts.** "No size check can distinguish
'correctly untouched' from 'not yet reached'" was recorded above as a reason for the
receipt. It is also a reason to refuse: where two manifests give the same page-box size
and a *non-zero* shift, nothing in the file says which side of the shift it is on, and
both available guesses corrupt something. The render→master migration never met this
because every page that moved also changed size. The generalisation met it in its first
test run, as a page that quietly reported "already".

**The dependency set had to be composed, not listed.** A hand-written list of what a
geometry change invalidates is a list that goes stale the day a farm is added. It is
built from `migrate.STORES` and from the farms whose own `reads` names `scans/` — and
that rule is doing work: it excludes the `select` leaf farms, which are links by
filename and do not move under a shift, where a filter on `kind` would have thrown them
away. The one thing it must *not* touch it also names: `edition/page-img/` and `edition/fig-img/`
are a human's touch-ups cut from a raster, so a shift makes them stale, and nothing
mechanical may rewrite an authored image. They are reported as work a human owes.

**And `scans/` now says what made it.** Each PNG carries a `tEXt` chunk in
`provenance.py`'s vocabulary naming the PDF it was cut from and that file's sha256, and
the manifest digests the three sources; `scans check` re-reads them. The sources live
outside the repository behind a symlink and can be replaced with nothing noticing,
which is the same class of thing as the wrong render: not a disaster, but a fact that
must not be discovered afterwards. The chunk carries no timestamp and no absolute path,
so two cuts of the same PDFs are byte-identical — which is what let the port be checked
by cutting all 832 pages and diffing them against the tree in use. They matched exactly,
as did every page entry of the regenerated manifest.

## A pool rule that was measured on the wrong axis

`parallel.py` carries a bench table and a rule drawn from it: a page has to be
doing something that *releases* the GIL before a thread pool can help, and the
cheap sweeps were measured and deliberately left serial. Both halves were true and
the rule was still wrong twice.

**It read as "threads or nothing".** `harness scans extract` was documented as
unpoolable, on the grounds that a `pymupdf.Document` is not thread-safe. That is
true of *sharing* one and beside the point — a worker can open its own — and it
was never the real obstacle. The real one is that the page read holds the GIL, so
threads lose outright:

    serial       20.6 s        4 processes   5.8 s
    4 threads    22.6 s        8 processes   2.9 s
    8 threads    25.0 s

Over the corpus that is 133 s at 101 % CPU — one core saturated on a sixteen-core
machine — against ~20 s. The docstring had stated a real constraint, checked
nothing against it, and used it to close the question. **When the answer to "do
threads help" is no, the next question is processes, not resignation.**

**And "is it slow here" is not the criterion.** The four `scans` read sweeps are
0.5–1.8 s locally, almost all of it the interpreter starting, so the measured rule
excluded them correctly *for this machine*. The corpus is going to be read on a
VPS with the store on NFS, where the per-page cost is not CPU at all — it is a
`stat` and a header read, two network round trips, and the sweep is latency-bound.
Threads absorb latency whatever the GIL is doing, because a syscall releases it.
The bench table measured CPU on a local SSD and the rule inherited that scope
without saying so.

That is recorded in `VERBS.md` as **reasoning rather than measurement**: no NFS
mount was benchmarked here, so the honest claim is a predicted win. What the
prediction did buy was a real fix. Counting the round trips to argue about them
showed `info` touching each raster five times — `exists()`, an open for the size,
a `stat` for the bytes, then a second open for the provenance chunk — where two
do. Measured: 3062 `openat` to 2224 over 832 pages, and no threads involved.
**The optimisation that survives a slow disk was found by asking what the slow
disk would charge for, not by adding workers.**

One thing the pool broke on its way in, worth keeping because it is a class.
`pchunks` hands the caller's `tick` the work-item, and a chunk here is a tuple of
a PDF path, sixteen page numbers and the source record with its sha256 — which
`rich` rendered with `str()` into the bar's item field, eight times a second. The
bar also counted 52 where the report counted 832. **A progress bar's unit is the
one the human asked in, and its label is a name, not the object.** Three of the
four threaded sweeps had the same fault for the same reason, since their items are
`(ref, entry)` and `(store, path)` pairs; `scans._labelled` is the one wrapper and
`test_scans.py` holds every bar to a ref-shaped label.

## The hyphen the corpus could account for all along

`join_broken_words` rejoined a word the compositor broke across a line end and
kept the hyphen it broke across. That was deliberate and had a measurement behind
it: dropping the hyphen is what a modern de-hyphenator does, and doing it here
manufactured nine words the book does not contain — `reindeerowner`, `treetrunk`,
`beaconlamp`, `Shootingstars` — because a real compound hyphen falling at a line
end is indistinguishable from a break. The docstring closed with *nothing in the
ALTO can separate the two*, and for the flag arms that was the right answer:
`lexicon_miss` resolves `Chuk-chee` by **testing** the concatenation, which reads
the token rather than editing it, and needs the token to keep saying where it was
cut.

The generated TEI inherited the same text, and there it was not a preserved
ambiguity but a defect a reader met: `of the Chuk-chee people`, `con-sidered`,
`some-times`, set in the middle of sentences the edition asks people to read.

**Nothing in the ALTO had to separate them.** `gt/ocr/` sets these same words
*away from a line end* on other pages, where the measure does not account for a
hyphen and the spelling is therefore the book's own. That is a second witness, and
it was sitting in the store the whole time. `sometimes` 316 times mid-line and
`some-times` never; `seal-skin` 81 and `sealskin` never. So the claim was not
weak, it was **an evidence problem asserted as an ambiguity** — the same failure
`docs/edition.md` records one section earlier, where the position of the hyphen
turned out to be in the ALTO and the generator was throwing it away. Twice now, in
the same paragraph of the same book, the answer to "nothing can tell these apart"
has been *something already in the record can*.

The rule: offer each joined token to the index twice, as it stands and with the
cut closed, and take the spelling ground truth sets mid-line **on some other
page**. Measured over 717 pages and 1,350 breaks — 958 closed, 219 confirmed as
the book's own hyphen, 173 asked about, 30 refused as Tier-1. 87% decided.

**The dictionary was the obvious witness and is the wrong one.** It was the first
proposal — drop the hyphen where the halves form a common word — and against the
corpus's own spelling it agrees 97.4% of the time. The 2.6% is not noise; it is a
class, and it is the class this book is made of. `newborn`, `sealskin`,
`summertime`, `earrings`, `everyday`, `crosspiece` are all words of modern
English, and this is a book of 1904 that sets every one of them with the hyphen,
81 times in the case of `seal-skin`, against zero witnesses for the closed form. A
plain `/usr/share/dict` is worse again — 89.8%, its 99 misses every one a proper
name it has never heard of, `Chuk-chee` at the head of them with 2,931 mid-line
witnesses to `Chukchee`. **A general dictionary is a statement about the language;
the corpus is a statement about the book.**

**A ratio would decide 12 more of them and is deliberately not used.** `sea-coast`
is set once mid-line against 17 `seacoast`, and a rule reading "ten to one is
decisive" would close it. That number would be a threshold nobody measured,
tippable by one mis-keyed page, and the whole of what this rule has over the
dictionary is that it asserts nothing it cannot point at. Twelve reader questions
is not a cost worth buying it with.

Three things the rule needed that the idea did not come with.

**The cut has to be recorded, not re-found.** `Chuk-chee` and `so-called` are the
same string shape and a different hyphen, and the only thing that separates them
is the offset the join knew and discarded. `joined_words` returns it now and
`join_broken_words` was its text-only face, kept because six callers wanted exactly
that. A word broken twice carries two offsets, and they follow the text through
both splices — which is also what lets the multi-hyphen cases resolve, `rein-` /
`deer-breeding` closing to the `reindeer-breeding` the corpus sets 93 times rather
than being refused for having a hyphen the rule could not place.

**The two witnesses can be one file.** `gt/ocr/` is both the text being set and
the corpus deciding it, so a page that broke `Chuk-chee` would attest `Chuk-chee`
mid-line and confirm every break in itself. Two guards, and they are different:
the index refuses any token *carrying a cut* as a witness at all, and a form is
consulted only where some page **other than this one** sets it. The index keeps
two refs per form because two is exactly what answers that question. This is the
hazard `CLAUDE.md` names — a comparison whose witnesses may be one witness — found
in a new place, which is where it keeps being found.

**`mz/ocr/` is not in it, and the reason is a measurement rather than a rank
argument.** English prose spelling is not what the firewall governs, so the
recognizer's pages were admissible; adding all 717 of them moved not one verdict
of 1,350, because the recognizer's pages are the keyed pages. A witness that
changes nothing is not worth the rank question it raises.

What did not change: **a token bearing an inventory glyph is refused before any
count is consulted.** Inside the notation U+002D is a licensed sort
(`keying_spec.md` §1), a line-end hyphen in a form is an anomaly to reproduce and
comment, and an index reading `Torwaˊwaq` ninety times would not make closing one
a reading a rule may originate. The refusal is `bears_inventory`, the project's one
definition of a token carrying the notation, and the verdict records zero counts
rather than a losing tally — refused, not outvoted.

**The dictionary came back for the one case the corpus cannot speak to.** What it
lost to above was the corpus: where the book sets a spelling, the book wins. That
argument says nothing about the words the book sets neither way, and those were
left standing as questions: `com-plexion`, `red-dened`, `in-vent`. So where the
corpus is silent and the closed form is a word (`detectors._lexicon`, the entity
store's names included), the hyphen closes, inside a compound too, `rein-deer-hunts`
closing to the word `reindeer`. That took the questions from 173 to 106, of which
nearly all are real compounds. **Its cost is the 2.6% class, in the small:** with no
mid-line witness it has closed `to-night`, `home-made`, `foot-ball` and `wood-pecker`,
which this book may well have hyphenated. An editor's ruling, 2026-11-02: a stray
hyphen in the middle of a word costs a reader more than a modern spelling does.

## The views were a second name for one store, and a default was their last defender

`ocr/` and `zones/` were symlink farms over the paired stores, the human file
winning. They were built for a real state of the corpus: collation could run ahead
of the reading loop, a machine-read page was workable, and a reader wanted "whatever
this page's OCR currently is" without asking who produced it. The entry above on
the tautology hazard records the reversal of that premise — `tei queue` came to
refuse a page without `gt/ocr/`, and `dispatch.collate_build` says **`gt/` by name,
never the view** — but the reversal stopped at the collation gate. Everything below
it kept the view: `lines.DEFAULT_STORE = "ocr"` was the default for the entire
correction and review layer, `context.build_context` opened the view directly, and
`paths.all_refs` defaulted to it on a docstring arguing for the blend.

**The corpus showed the blend no longer fired.** All 832 leaves settled, 717 text
pages at `gt` for zones and OCR, zero mz-only refs in either pair, and every one
of the 1,434 view links resolving into `gt/` — not one into `mz/`. The views were an
exact second name for `gt/ocr/` and `gt/zones/`, carrying a semantics that had
nothing left to resolve, in front of the one layer whose subject is rank. And the
hazard was live where it was quietest: `proposal_check`'s punctuation arm read the
view for "the recognizer's draft", and on a finished corpus that was this
proposal's own restored text, so the check compared a reading with itself and went
silent — the shape `reading witness` refuses outright, one verb over.

**The default was sized to the census, and that was the wrong measure.** The first
replacement put `gt/ocr` where the view had been, because every page was restored.
But the `lines` group's verbs are used while a page has *only* a machine reading — a
fresh book has no `gt/ocr/` when `lines`, `crops`, `review` and `restore` are
running, and `restore` needs `mz/ocr/` as its skeleton. So the group defaults to
`mz`, the library takes no default at all, and the readers of the loop's output
name `gt/ocr/`. A default follows the lifecycle stage a verb runs at, not what the
finished corpus happens to hold; the census is evidence that a blend has stopped
firing, never for what a default should be.

**The baked line→zone association was the same defect in the ALTO.** `lines predict`
wrote the keyed zones in as labelled regions, and `restore` copied that skeleton
into `gt/ocr/` — so the ratified store held 717 pages of `TAGREFS` while two
docstrings said it held none. Every consumer had already gone back to geometry for
the reason `generate._assign` records: the bands may have been cut since the
blocks were written. Measured before the labels were removed: 30,026 lines agreed
with containment and 16 did not, on two pages, every one a band re-labelled or
added since prediction — the staleness exactly. `page_lines` derives `zone` by
containment for every record now, `lines predict` writes bare lines, and
`tools/flatten_ocr.py` gave every earlier page the same shape, refusing on any
drift in line ids, boxes or text.

**And a worklist read off an input store made a mixed output store silent.**
`predict_all` took its worklist from the zone view and skipped any page with a
file; a store written by two recognizers looked finished. The worklist is every
page that exists, and `predict_skip` skips a page whose `mz/ocr/` file records
*this* recognizer by sha — so a mixed store *is* the non-empty worklist.

What survived, in the open: the zones editor still opens an unkeyed page on its
prediction and a keyed one on ground truth, because that is the editor's modal use.
It reports the store it chose and that it was not pinned; there is no third name
for the choice, and no reader anywhere else makes it.

## A rule may type a geographic name, and the two-witness worry was misplaced

Every rule link was an untyped `<rs>`, on the argument that `<name @type>` records
what a reader saw on the page and generating it from the class would leave
`validate`'s type-against-class check comparing the store with itself. That is the
firewall's own reasoning applied one category too far.

**A rule link is not a reading.** The check adjudicates a *collator's* `@type`
against the store, and that pairing is untouched. What `#mz` writes is the store's
ruling applied — re-derived from `edition/entities/` on every run, failing rather
than going stale — and a rule links only a form exactly one entity claims, so the
double-duty case that looked like the hazard (`river:anadyr` against
`water:anadyr-bay`) cannot reach it: `entity check`'s collision gate refuses two
claimants outright, and the alias table settled it before the generator ran.

**What was really at stake was the common noun.** `<name>` asserts the page marked
a proper noun; `<rs>` asserts only reference. The aliases that make the first claim
false are *the Expedition*, *the Reindeer people*, `taxon:`'s vernaculars — none of
them geographic. So the promotion is scoped to `GEO_CLASSES`, whose aliases are
named things by construction, and `validate` errors on `#mz` at a `<name>` anywhere
else. A human may still mark a `<name>` in any class: the refusal is about the rank,
not the tag.

**One exception, and it is the same argument.** Enclosing a span the page already
marked `<name>` stays an `<rs>`. There the inner element *is* a reader's witness
that a proper noun stands here, and a `#mz` `<name>` round it would state that a
second time from the store — one span, two categories, nothing to say which was
read. A `<foreign>` or `<term>` asserts nothing of the kind and takes the typed
`<name>` like bare prose.

(`relink` went on 2026-12-28; the check asks the builder.)

`entities.link_tags` is the single writer, because `generate` and `relink` both emit
rule links and a collated page that disagreed with its own regeneration is the drift
the rank exists to prevent. Two guards in `relink` had known only the tag: the
"already a reference" test and the `once` count, both of which would have read a
`<name ref>` link as unlinked text and put a second reference on the page. 1,710 of
5,395 links moved; the toponym index, which filters on `<name>`, could not see any
of them before.

## A prose rule applied to prose that was never reproducing anything

`corpus normalize`'s lookalike census stood at 516 rows and was described, in
`test_corpus_nfd.py`, as "a standing editorial backlog, not drift". It was
neither. Nearly every row was in `edition/entities/`, and the premise the two
prose arms rest on — §1's "English prose reproduces the print, curly quotes
included" — has no purchase there. A page file reproduces an artifact and owes
the artifact its quotation marks. An entry is the editor's own voice about that
artifact and owes it nothing.

The module had already drawn the line and then stopped halfway: `_quote_hits`
skipped an entity file's `@note` lines and its alias table rows, on the reasoning
that those "are editorial commentary *about* the corpus, not print-reproduction
content, and can legitimately quote something verbatim that a curly conversion
would misrepresent". A gloss is the same kind of text as the note directly above
it. The exemption stopped at the line prefix rather than at the reason.

What the census was actually hiding is that four classes of straight quote in
that store are **correct and must not be folded**: a `link:` value
(`wikipedia:Addison's_disease`), a romanization where U+0027 is the soft sign ь
(`Medvezh'ya`), a possessive clinging to a backticked path or verb
(`` `watershed:opuka`'s ``), and a nested quotation (`Krause made 'Marcus
Bay'`, which wants the ‘ ’ pair and not two U+2019). None is distinguishable
from a genuine defect by a codepoint rule, so the worklist could never have been
cleared mechanically, and 600 rows of it were never going to be cleared by hand.

The `link:` class had already cost something. The NFD arm — which is correct to
sweep the store, and stays — rewrote a hand-added
`wikipedia:Adolf_Erik_Nordenskiöld` into NFD, leaving a stored identifier that no
longer matches the canonical article title. It still resolves, because MediaWiki
normalizes titles on lookup, so this is a warning and not a loss.

The two prose arms no longer read `edition/entities/` at all; `_is_entity` went
with them, having no other caller. The codepoint table still sweeps the store,
and what it now shows was invisible under the noise: 17 en-dashes where §2.11
wants a hyphen, most of them date ranges (`1900–01`, `1897–1902`). The
corpus-wide census is 20.

## The guard against another author's plate was leaking through its furniture

`figrefs.foreign_citation` exists because Bogoras cites Nelson, Schrenck, Murdoch
and Sauer by plate number in the same words he uses for his own, and `Sauer,
Plate XIV` collides with this book's Plate XIV outright. It reads the prose in
front of a numeral and refuses the link where an authority's name governs it,
stepping over the `furniture` pattern — citation punctuation, a short title, a page
locator — on the way back to the name.

It was found leaking after the reading view started serving figure references as
real links rather than building them in the browser, which put every one of them
somewhere a sweep could count. Two questions were asked of the corpus's 808
marks. The first was mechanical: the printed List of Illustrations carries
plates I–XXXV and figures 1–302, both complete with no gap, so any number past
either cannot be this book's whatever the sentence says. Seven marks were
outside, and every one of the seven was foreign — Schrenck ×3, Nelson ×3, Boas
×1. That is a clean result and a harmless one: an out-of-range reference finds
nothing to link to and prints plain either way. It is now
`figrefs.outside_the_book`, asked beside the prose guard rather than instead of
it, so the two witnesses are independent — one reads the sentence, one reads the
number, and neither can be talked out of its answer by the other's blind spot.
Its numbers come from the book's own apparatus and not from `gt/fig/`: taking
the range off the boxes would have made every unkeyed figure foreign.

The second question was the one that mattered. Where does a mark carry an
authority's name that the guard did not act on, *and* a number this book does
print? Seven, and all seven were linking:

    1-226  Nelson, Fig. 22, 1, 2            -> this book's Fig. 2   (1-086)
    1-241  Hough, Lamp, Plate 15, Fig. 3    -> this book's Fig. 3   (1-087)
    1-242  Hough, Lamp, Plate 9, Fig. 4     -> this book's Fig. 4   (1-096)
    1-259  Nelson, ... ; also Fig. 94, 95   -> this book's 94, 95
    1-278  Teit, Fig. 127, p. 185; and 128  -> this book's Fig. 128 (1-267)
    2-071  Nelson, p. 448, Figs. 162-164    -> this book's Fig. 164 (1-294)

A working link, a caption that reads plausibly under it, and no error signal:
the exact failure the guard was written to prevent, surviving inside it. Five
shapes of furniture it had never been taught — a run past its second member, the
words `and` and `also`, the semicolon, an arabic plate number, and the dash of a
numeral range — are each recorded against the page that leaked, in the `furniture` pattern.

**Widening furniture can only ever withdraw a link.** Furniture is what the
guard steps over on its way to a name, so admitting more of it makes the guard
refuse more and link less. That is what makes this list safe to grow on
evidence, and it is why the growth is not hedged.

**It cost one true link, and the cost was taken rather than special-cased.**
`1-358` compares Bogoras's figures with Boas's and Kroeber's clause by clause,
and one of its four references to his own Fig. 199 now prints plain, because
`Boas’s Central Eskimo, p. 569;` stands between it and the numeral and every
piece of that is furniture. Dropping the semicolon again would recover it and
re-leak three of the seven, and a rule that admitted `;` only when `and` follows
would be a sentence of special pleading fitted to one page. The other three
references to Fig. 199 on that page still link, so the picture is a line away.
A guard whose whole contract is that refusing is the safe direction has to be
allowed to refuse where it genuinely cannot tell, and this sentence is the
hardest in the corpus: it alternates authors clause by clause with no cue the
furniture rule can see.

The corpus went from 787 links to 779: eight withdrawn, seven of them
fabrications, none added.

**One stated contract changed with it.** `test_another_authors_plate_is_not_marked`
had `compare Sauer, Plate XIV, p. 321 / and Plate XIV of this book` and expected
the second to be marked. Admitting `and` refuses it too, and the guard cannot do
otherwise: that sentence and `Nelson, Plates LXXXVIII and LXXXIX` are the same
shape — a name, citation furniture, `and`, a plate numeral — and what separates
them is `of this book`, which is meaning and not furniture. No sentence of that
shape occurs in the corpus, so the cost is a designed case rather than a page,
while the three references `and` catches are live. The test now records what the
guard does and why, and a companion test fixes the boundary: a full stop still
ends a citation, so `Sauer, Plate XIV, p. 321. The drum is drawn in Plate XIV`
marks the second.

**Regenerating moved the fix upstream.** The counts above are the reading view's,
measured against drafts carrying the old marks. `tei generate` asks the same
prose guard before it writes a `<ref>` at all, so a regeneration removes the
fourteen foreign marks from `mz/tei/` outright — `Teit, Fig. 127, p. 185; and
Fig. 128` is now plain text on 1-278, and the reading view has nothing left to
refuse there. The corpus stands at 794 marks, 779 linking. What still reaches the
view is Boas's `Fig. 525`, which no prose guard can catch and the range guard
does.

## A row per sentence-start is the compositor's line breaks in the encyclopedia

The alias matcher was case-sensitive, on the reasoning that "these are proper
nouns in running prose, and a case-insensitive match on a short form would fire
on ordinary words". The premise is right and the conclusion did not follow: the
choice was never between exact case and no case, because the lexicon had already
built the third thing and written down why.

`lookup._resolve_cased` holds a **case ladder** — an attestation enables its own
case and every case above it, and never descends. `lookup.spellings` states the
principle it rests on: *case is position, not spelling*. `keˊlet` in the body,
`Keˊlet` opening a sentence and `KEˊLET` as a run-in heading are one word set
three ways, and what the ambiguity refusal exists for is the book disagreeing
about marks, not about where a sentence began.

The alias store had no such rule and was paying for it in vocabulary.
`taxon:ursus-arctos` carried `brown bears` and `Brown bears` as separate rows,
`black bear` and `Black bears`, each capitalized twin noted "sentence-initial" —
which is a fact about the compositor and not about the bear. That backlog does
not converge: every page still to be keyed can start a sentence with any word in
the book, so the store would have gone on accreting a row per position for as
long as anyone kept reading. The first instinct on meeting the next instance
(`Sables` at 3-152 n. 1) was to mint the row, which is what made the shape
visible.

`entities._matcher` now expands each row over `lookup.case_variants`, the same
ladder the handles climb, imported rather than restated — `resolve` and `search`
had already drifted once by each computing "case aside" for itself, and two
definitions of one rule is the defect `spellings` exists to have fixed.

**Measured before shipping, because the change is a licence to link and not a
report.** Regenerating all 717 pages of `mz/tei/` either side of it: **+122
links across 119 pages, and not one link lost** — no entity's count fell, no
surface form appeared that was not a case-raise of a row the store already
held. That last is the check that matters, since it is what distinguishes a
ladder from a fold.

Three things keep the licence narrow.

**It never descends.** A capitalized row is a proper name, and reaching a
lower-case page from it would edit a ratified identity by a keystroke nobody
reviewed — `_resolve_cased`'s own reason, and refused here for it.

**A shape the ladder cannot rank gets only itself.** `Brown Bear` is neither the
capitalization of `brown bear` nor its uppercase; `_case_rank` returns `None`,
and the entry's ruling that the `Brown Bear` at 1-184 is the river
Keiˊñu-weˊem and not the animal survives the change without being restated as an
exception. A rule that cannot rank a shape must not guess it into one.

**A Tier-1 variant is dropped rather than approximated.** `_raise_case` already
refused to uppercase `ɪ` U+026A, whose capital is a letter the keying spec does
not contain, so `vaˊɪrgɪt` reaches `Vaˊɪrgɪt` and stops. The alias matcher
inherits that refusal by inheriting the function.

**What the measurement surfaced is the more interesting half.** 51 of the 122 are
capitalized `Raven` and 14 are `Eagle`, and those are the creator Raven of the
myths, the Raven of the children's game at 1-351, and the Eagle of the constellation
and of the exchange-marriage tale at 3-071 — not the bird `taxon:corvus-corax`
and not `taxon:aves`. The conflation was there before, latent; strict case was
hiding it behind an accident of position rather than deciding anything. The
first answer was that the exact spelling should win, so a `being:raven` claiming
`Raven` would take the personage back the moment someone minted it.

**That answer was wrong, and wrong in the project's signature way.** At the head
of a sentence the capital is the compositor's; it is the one position where case
carries no information at all. Letting the exact row win there does not resolve
the ambiguity, it *conceals* it — a confident link with no error signal, chosen
by a rule that had nothing to go on. `Raven first made the world` and `a raven
flew over` are not the same evidence, and only the second is evidence.

So the store's spelling does not evict the rows raised into it; it only goes
first. Both claims ride and the hit is contested, which is already this store's
word for ambiguous and already arrives as a candidate rather than a guess. Going
first still does one job: **one entity** may reach a spelling through two of its
own rows, and an entity is not in doubt about itself — one claimant, and the row
spelled at the page's case carries the licence.

`entity check`'s collision census had to climb too, or a store whose two rows
meet only one rung up reports coherent right until the page where it is not, and
the standing error — two entities cannot both own a form unconditionally — would
go unsaid at the exact spelling where it bites. It reports **once, at the lowest rung
where the claimants meet**, grouped on the rows that met and the entities that
claim them. Two earlier rules were not enough: censusing every rung listed all 34
existing collisions a second time as their own uppercase, and suppressing only a
variant whose claimants one source form already carried still printed `Eagle` and
`EAGLE` as two findings once a genuine collision existed. One collision is one
row however many cases it can be spelled in.

**Minting the three entries settled it, and the arithmetic is the check.**
`being:raven`, `sky:aquila` (the Eagle, which 2-033 measures the Chukchee asterism
out of) and `sky:lynx` (2-036's "the Elk-Hunter (Lynx)"), each claiming its
capitalized form at `auto: no`. `taxon:corvus-corax` fell from 81 links to **30**
and `taxon:lynx-lynx` from 6 to **3** — in both cases exactly the count they held
before the ladder, so every capitalized occurrence of either was a conflation and
none was the animal. `taxon:aves` went 14 → 28 → **15**, keeping one: 2-009's
"Eagles have a separate country. One family of eagles has a slave called", where
the sentence sets the same birds twice and only the capital had been invisible.
That single retained link is the ladder's case in one line.

`sky:lynx` was not asked for. It is the same defect the same measurement found,
three links wide, and it is `proposed` like everything else — it asserts nothing
until someone ratifies it.

The corpus stands at **6142 links, +58 on the 6084 before the ladder**, with the
store now saying out loud, in `entity check`'s census, that `Raven`, `Eagle` and
`Lynx` are each claimed by two entities.

**The sweep is a verb now.** `tei figrefs` prints one row per mark and what
became of it, `--refused` narrowing it to the worklist. It runs through
`figref_rows` — the join the reading view serves — rather than reading the stores
a second time, so it cannot report one thing while the page shows another; a test
asserts that agreement page by page. What made the seven so long-lived was not
that they were hard to see but that nothing counted them: a census that could
only be had by writing a script is a census nobody runs.

## A picture is hotlinked, taken by rule, and keyed by what does not move

Entity cards gained pictures (`harness/pictures.py`, `tools/entity_images.py`,
docs/edition.md "Pictures"). Three choices shaped them, and each had a
plausible alternative.

**Hotlinked, not vendored.** Copying thumbnails into a tracked store would
have kept the edition self-contained and pinned each file's version. Instead
the repository carries a ledger of titles and attribution and no bytes, and
the cost is stated rather than hidden: a file overwritten on Commons is
served before the next run reports it.

**P18 by rule, shown at once, overridable.** The other design held every
picture back until a human had picked it from a contact sheet. P18 off a QID a
human already set is mechanical, so it renders straight away. It renders at
its rank, though: the caption's "via Wikidata" is the `#mz` mark, and an
`image:` line in the entry is the `#ed` act that overrides it or, as `none`,
refuses it.

**Seven classes.** `being:` is out because its entries are filed under
editorial readings — `iteˊyun` at *Trichinellosis* — so the item's picture
would illustrate the reading, not the being. `sky:`, `event:`, `institution:`,
`source:` and `animal:` are out because no picture would add anything a name
does not. `people:` is in, by the editor's decision, after the question of
ethnographic photographs of identifiable individuals was raised.

**One way to name a picture (the editor, 2026-12-28).** A cover and a chapter took a figure
of the book or a kept file, an entry a kept file or Commons', an annotation a kept file only,
each checked and served by code of its own; so a shaman whose portrait is a plate of the
book could not be shown it. All four now take all four sources, through `harness/pictures.py`.
The old form had each cover and chapter state the turn that stands its plate upright. Once
the boxes recorded the turn and the crops were cut by it, the two were applied together, and
the cover and twelve chapters' pictures lay on their sides for three days.

**Keyed by QID and file title, never by entity id.** An entity-keyed ledger
would have been one more store for `entity rename` to rewrite, and it would
orphan pictures silently the first time a rename missed it. The class is read
at render instead, so a move out of scope needs no ledger edit either.

## Russian prose is on English's tier, and the firewall is Tier-1's

The firewall read "no non-English glyph identity may be adopted on a model's
authority". It was written when the only prose was English and every other
script on the page was a Tier-1 transcription, so "non-English" and "Tier-1"
named the same spans. The 1900 *Materials* split them: ninety-odd percent of
the book is Russian prose.

**The editor's ruling: Russian is on English's tier.** It is a global language
with a documented grammar and a training corpus no Tier-1 code approaches, so a
model's errors in it are evident to the model, and with the scan in hand a
reading checked against it may be promoted. The editor does not read Russian,
which is the other half of the argument: a human Save over a Russian line would
be a stamp, not a check, and a rank that claims a check nobody made is the
thing this project is arranged against. The firewall now names Tier-1.

**What it does not license.** The Chukchi forms inside that prose stay Tier-1,
under the firewall whole: a model proposes, a human ratifies glyph by glyph.
And mapping a 1900 Cyrillic form onto *The Chukchee*'s Americanist one is an
inference about what Bogoras's other system "would" write. It is offered as a
`#llm` correspondence between two attested forms, and never as a glyph of
either page.

## Keying rules are a prototype chain, and a named notation was the wrong shape

The first plan for a second notation was `notation.py`: a registry of named rule
sets, one per transcription system, each text naming one in its manifest. The
1900 book's first real question — may `ў` carry its breve? — showed why that is
the wrong shape. The answer is "yes, in this book", and a named notation can
only say "yes, in every book of notation X", which is a claim nobody has the
evidence for: a second Kolyma-1900 text would inherit a licence attested on the
first one's leaves. The editor's direction was the prototype pattern instead,
**workspace → text**: the workspace holds the rules its texts share, and a text
overrides only what its own book prints, key by key.

**What the shape buys.** A licence is scoped to the leaves that attest it; the
other texts' gates do not move; and `corpus rules` can say, per entry, which tier
set it. The `notation` field was retired rather than kept as a label, because
the override file is the notation and a name beside it would be one fact stated
twice.

**Three choices inside it, each with a plausible alternative.**

- **No code layer under the workspace.** Keeping the Jesup tables as built-in
  defaults would have been fewer moving parts, and it would have handed the
  Americanist notation to every future workspace silently. A workspace with no
  rules is refused instead.
- **Objects merge; a leaf replaces.** Every table is an object keyed by what it
  rules on, so licensing `у` names one key under the breve and inherits the four
  beside it, and nothing is appended to a value the reader cannot see. Deletion
  is `{"_delete": why}`, not `null`, so it carries its reason like every other
  ruling.
- **A shared file takes the workspace's rules.** `corpus normalize` reaches
  `../edition/entities/` from inside a text. Judging those files by the scanning
  text's rules would make the entity store's validity depend on which text ran
  the check.

The move was held to identity on *The Chukchee*: the workspace file was
generated from the constants and checked equal to them before the constants
were deleted, and `corpus normalize` over the whole text and `validate` over
its 717 drafts gave the same findings before and after.

## Two copies, one engine: what their agreement may settle

The 1900 *Materials* arrived as two Google Books copies, each with an OCR text
layer, and the cheap reading of that is two witnesses. They are one: the same
engine read both scans. **A comparison whose witnesses may be one witness must say
so**, and here it showed on the first page compared. On `1-022` both copies set a
space before every comma, where the print sets none, and both read `Ајңанват`
where the print sets `Ајңан̀ва́т`: a hooked `н`, a grave, an acute, all dropped
identically.

So the copies are a pointer, not a vote. Where they part, a reader looks at the
scan. Where they agree, a line of Russian prose may stand, because a second check
sits behind it — the sense of the sentence, which the engine does not supply —
and Russian is outside the firewall. A native form never stands on agreement: it
is read off the scan, listed in the line's `native` field, and ruled by the
editor, since the agreement the copies offer is exactly the engine's habit the
form was most likely to suffer from.

The pages are paired by their text for the same reason a line is: copy B
scanned two of its pages twice, and a fixed offset would compare a page with its
neighbour and report nothing. `lines pair` names a page that matches two (`1-058`,
`1-059`, and the title page the book prints twice) and leaves the choice to the
editor's `map`.

**The rules had to move first.** Before the keying rules were layered,
`detectors.cyrillic` excluded every Cyrillic token from Tier-1 selection, which
was right for *The Chukchee*'s Russian and would have hidden every native form in
this book. It is now `tier2_scripts`, a table the 1900 text deletes, and the
text's `prose_alphabet` (the pre-1918 Russian letters) selects instead any token
carrying a letter or mark outside them. That is an exclusion list on purpose: the
print's hooked and barred letters have no settled identity yet, and an exclusion
list sends every form carrying one to review without anyone ruling first which
letter it is.

## The Chukchee's key merged glyphs on a premise that was false

The lexicon key exists to tell apart what `fold` merges, so that a reader cannot
name `Kavraˊlɪt` as `kavralit` and learn an `i` that is not there. The table
nevertheless merged three pairs: `˙` with the dot below (`.`), the caron with
the circumflex (`^`), and `ᵋ` with `ᵉ` (`e^`). The note beside them said the
merges were deliberate and that inventing a marker for a collision the corpus
did not attest would be guesswork. But `ê` is a §2.2 sort marked corpus-attested,
and it keyed `e^` beside `ᵋ`: the collision was attested all along, and
`docs/edition.md` already called the pair real. A refusal at lookup was the
table's merge showing up as an error message, not a safeguard, and fewer markers
to learn bought nothing that a nine-row table needed.

So the key is one-to-one (2026-11-16): `˙` is `*`, the circumflex `+`, `ᵋ`
`e_1` and `ᵉ` `e_2`, while the dot below and the caron keep `.` and `^`, the
commoner of each pair, so most keys already written did not move. The grammar
`marks._check_injective` proved for the *Materials* widened to admit it: a bare
`_` after a letter, letters in the passthrough when no token is a bare letter,
and a spacing character such as `ˊ` taking a mark token. Narrowing the
passthrough to the letters, `-` and `!` settled a second contradiction in the
same place. The docstring called U+0027 load-bearing inside Tier-1, but §3 lists
it as a trap for the stress mark, and with `'` as the stress marker a form
carrying one would have keyed as the stressed form it imitates.

The handles already typed in the old alphabet were re-spelled rather than kept,
because `reading check` re-expands `as_typed` against `text`. The reader's act
was the same; only its spelling changed. `tools/rekey_handles.py` read the old
table out of git rather than retyping it.

## The seam's ink witness is measured, not read

`<!-- opens: … -->` records whether a page's first line is indented, the one seam
witness that exists only on the raster. It was a collator's to read by eye on
every page, and the generator was forbidden to write it: seeded from the zone
label, it would have left `tei seam` comparing a value with itself.

That reason stands, and it never required a *reader*. It required a witness
independent of the label. `zones opens` measures the indent off the raster with
the line finder `zones paragraphs` already uses, so ink is set against a
human's keying and neither is derived from the other. Over the corpus on
2026-12-18 it agreed with the label on 663 of 671 pages that had a witness. Four
of the eight disagreements were 1–3 px specks in the margin, which a speck filter
now drops. Three were keying slips (`1-065`, `1-068`, `1-255` keyed `Continued`
over an indented line), and one was a hanging-indent list (`1-047`), re-keyed
`Other`. After those, it agrees on every page that has a witness. The five welded
first lines all opened flush, mid-sentence, and were right.

The measurement lives in a tracked receipt, `data/opens.json`, because the
generator reads no raster. Each entry carries the digest of the `gt/zones` file it
was measured against: re-key a page and the generator writes no witness, rather
than a stale one standing beside the label as a second opinion it no longer is.

What was given up is a reader's eye on cases the filter cannot see: a hanging
indent, a page set in some unusual way. Those surface as disagreements, and the seam
reports a disagreement rather than resolving it.

## The TEI is a join, and collation is not a pass

Settled 2026-12-18. **No page of the TEI is authored.** Every judgement a page
needs lives once, in a store keyed by what it judges. The generator joins the
stores on every run, and its output is the edition. `tei/` as a store of
hand-edited pages, and collation as a pass that writes them, are retired.

**How it was reached: by subtraction, one judgement at a time.** The collator
used to answer every question a page raised, on a copy of the generated page.
Each question turned out to have a key outside the page:
- a form's language, the form (`rulings/language`);
- a line-end hyphen, or a break with no hyphen printed, the word (`rulings/hyphens.md`);
- a markerless note, its first line's `@ID` (`rulings/notes.md`);
- the seam's ink witness, a measurement (`data/opens.json`);
- an unnumbered figure, its zones (`edition/figure_numbers.json`);
- a checked page's reading order, the page itself: its lines stand in `gt/ocr/`
  in the order they are read (below, "A checked page's order is its file's");
- what a `MainZone-Other` band is, its two end lines (`rulings/blocks.md`).

**The stores have a directory of their own**, `rulings/` in the text and in the
workspace (2026-12-19). They had been put in `config/` beside the files that tune
a pass, and the language rulings in `edition/`, which holds only what a reader is
served. Neither is a ruling's kind: a ruling judges the book, at whoever's rank
made it, so a model's proposal sits there too, which also keeps it out of `gt/`.

**Structure is a patch whose text is not its own** (2026-12-19). A table, a list,
verse or a dialogue is one TEI file per band in `tei/patches/`, tracked beside the
corpus header (both are authored TEI the generator draws on). The hard part was the
generator's own markup inside a cell: entity links, Tier-1 forms, note markers. The
answer is that a patch carries structure and plain text only, and the splice keeps
none of its characters: it cuts the generator's marked-up band at the patch's
boundaries. So the patch's text is a guard, compared whitespace aside and in order,
and a patch cannot correct, drop or reorder a word. A link a boundary would cut in
two refuses the patch rather than choosing a half. Each element a patch sets
carries its rank and names its file in `@source`, so `validate` re-derives both,
and a table no patch set is refused.

**A misprint is corrected beside itself, never over it** (2026-12-23). The
header had said the source's errors were "recorded as printed and adjudicated in a
note", but there was no store behind the words. Errata are rows in
`rulings/errata.md`, keyed by line `@ID` and printed string. They are not patches,
because a patch's worth is that it cannot change a word: corrections stay where a
model's word must be ratified row by row, and patches stay checkable. The page
keeps the print in `<sic>`, which keeps every span the rule set there. A row
touching a Tier-1 form is refused (the editor's ruling, 2026-12-23): such a form
is keyed mark by mark and never emended, so a correction beside it would be a
glyph identity the print does not carry. **Narrowed 2026-12-27**: the editor may
correct a native word, whole, where the book shows its own slip. *Materials*
1-273 prints `Пэрру́нэр` where the same page, 1-275 and *The Chukchee* have the
bird as `Пэрру́пэр`. A model's row on a native word is still refused. The refusal
reaches only the forms the detector finds, the floor's limit. **The store's own
exception went with it** (2026-12-28): since 2026-08-06 `keying_spec.md` §2.14 had
let `gt/ocr/` itself be put right where a native form broke the notation, so that a
slip would not enter the lexicon. Twelve words had been, seven of them recorded
nowhere but in a page's review, and some were ordinary misspellings the exception
never covered. They are keyed as printed again, ten with a `misprint` row and two
(`Tatk-Omruˊwg̣ê`, 3-042) as a spelling the book has elsewhere. The row does what
the exception was for, and the line image keeps its true text. A patch is written against the print,
so the two compose.

**Two lines printed the wrong way round are ruled, not re-keyed** (2026-12-25).
On `1-349` the compositor set «двойную кукашку; лежитъ навзничь…» above «вышла.
Самый сильный…»; read in that order the passage is nonsense, and only the other
order closes all three of its seams. `gt/ocr/` keys the page as the scan shows
it, so re-ordering the ground truth would make it disagree with the artifact it
reproduces, and an erratum corrects one string on one line and cannot say it.
`rulings/transpositions.md` names the two lines; the page keeps the print's
order, each in a `<seg type="transposed">`, and TEI's own `<listTranspose>`, an
ordered list of pointers, gives the reading order at the row's rank, so the
print and the reading both stand and `validate` re-derives the second from the
row. The editor read the scan; the swap was found by the 2026-12-24
proofreading.

**A page that prints no folio needs no ruling to say so** (the editor,
2026-12-23). `1-359`, the map's Explanatory Note, prints no folio, and the count
runs past it (276 on 1-358, 277 on 2-003). `gt/zones/` and `gt/ocr/` are
human-checked, so a page keyed with no folio zone is already the record that it
prints none: the generator writes a bare `<pb/>` and asks nothing. A folio zone
whose text will not parse (`2S` for `28`) still asks.

After those, the census of 2026-12-18 left 35 bands needing structure (tables,
lists with headings inside them, verse), one folio, and the entity candidates.
That is about 40 pages of work, not a pass over 717. Meanwhile every
upstream edit left a hand-edited copy `drifted`, its answers to be carried
across by hand. That merge is the cost the stores remove: a ruling keyed by
what it judges outlives regeneration by construction.

**The stores are the normalized side; the TEI is the denormalized one.** A fact
lives once, in its store. The page is a view over the stores, rebuilt and never
edited. So:
- `tei diff` and `drifted` lose their purpose, since there is no hand-edited
  copy to compare;
- the seam's `@part`, `@prev` and `@next` need a store of their own;
- `tei ledger` reads stores, not committed pages. (It went on 2026-12-28 with
  `tei state` and `tei ids`: nothing ran them.)

**Each store carries its own provenance.** A row says who proposed it (`by`), at
what rank (`status`: proposed renders `#llm`, ratified renders `#gt`, which
`tei validate` re-derives from the store), and what it was judged against
(`seen`, where the store has it). An anchor that no longer resolves applies to
nothing, and its question comes back: `tei rulings` lists such rows and fails
on the kinds that would answer differently. The firewall is unchanged. No row
adopts a glyph, and a rank rises only by a human changing `proposed` to
`ratified`.

**Structure no kind name can carry becomes a patch with a text guard.** A table,
a list or verse is a TEI fragment for its band, keyed like a block ruling. The
fragment's text, with tags stripped, must equal the band's text. So a patch can
add structure but cannot change a character, and a model writing one cannot
smuggle in a reading.

**What was given up: a reader of every page.** Three of the collator's duties
had no comment to prompt them: a Tier-1 form that is a name, a figure reference
scoped to the wrong plate, and an English OCR slip. A whole-page reader would
have caught such things in passing. They become targeted worklists, not a
reason to read 717 pages. That is a real loss for any defect no worklist
anticipates.

## A checked page's order is its file's

**The order of a `gt/ocr/` page's lines is a fact about the page, like its text,
and it is stored where the text is** (2026-12-23). `page_lines` used to derive every
page's order on every read: row banding by geometry, then two ruling stores laid over
it for what banding gets wrong. `gt/zones/_columns.json` read a span down two lists
instead of across them (`1-100`'s colours, `1-359`'s gazetteer, `2-244`'s men's
names). `gt/zones/_order.json` set one line before or after another, for the brace:
a value centred against three braced alternatives is level with the middle one, so
banding reads it between them. Each was a join the generator had to make, over a
fact a human had already checked. Neither is needed once the page holds its own
order. Banding still orders an `mz/` page, which is the machine's guess.
`tools/order_ocr.py` wrote the order that was derived then into every page
already in `gt/ocr/`, under the code that still derived it. The regenerated TEI
was unchanged, except for its input digest and six comments that name a line by
its index.

**Why it was a join at all: `index` was identity.** A line's place in the file
keys every `decision.json` and `proposal.json` line and every `covered_by`. Moving
a line in the file renumbered the review of every line after it. So order was kept
out of the file, and a ruling about it went elsewhere. That only moved the problem.
`3c37c94e` took `2-068`'s two captions out of `gt/ocr/` for `gt/fig/`, and the
page's review files went on naming lines by their old places. From line 37 on,
each pointed at the line two after it, for seven weeks. Nothing noticed: `restore`
refused the page, and the review editor would have shown the wrong text against
each line. The cure was the rule this kept out of reach: **an act that moves a line
moves its keys, in the same act, joined by `@ID`** (`line_order.rekey`). `restore`,
`lines split` and `lines move` all do it.

**One numbering per page, whichever store is read.** `reading review` and `reading witness`
read `mz/` by default, even on a checked page, because it is the independent
witness. They join it to the review files by index. So an `mz/` read of a page
with ground truth takes the checked page's indices by `@ID` (`lines.renumber`).
`mz/` cannot hold the numbering itself: it is derived and untracked.

**What the migration found.** 23 decisions differed by a mark or two from the line
they name. Two later commits had corrected `gt/ocr/` and left `decision.json` as it
was: `cdc3af7b` (the chapter read's 22) and `d7aa647a` (`3-129`, where the decision
carried line 13's dot on line 0). The join was right and the decisions were stale,
so a revision `restore` would have put the old readings back, and reported
success. They were synced to `gt/ocr/`, each keeping its old reading in its note
(`reading check --text --commit`). Since a fault with no symptom needs something that looks,
`test_decision_drift.py` now holds every decision in both texts to its line, on
every suite run.

## A model's language ruling stands

**A language ruling is not ratified row by row, and stays at `#llm`** (the editor,
2026-12-23). `rulings/languages/` holds about 1,500 rows from lang-reader agents
that read every context a form stands in, and reading them all back was a review
that would never happen. A row that waits for a review that never comes is no
better checked than one that does not wait. So the rows stay `proposed`, and the
TEI says `#llm`, as the firewall requires. The reading view
no longer frames each form as unchecked: its title names the language
("Chukchi-language text"), the way a reference work marks a foreign word. Checking
happens where a reader notices a misattribution while rereading. Then the editor
orders a second reading of the form, or rules it in place, at `ratified`.

This changes the workflow and not the rank. A model's row renders `#llm` and
nothing higher, nothing promotes a row by itself, and `validate` still refuses a
higher claim. Patches and block
rulings are not covered. A band's structure keeps its frame and its badge.

The tables then said so (the editor, 2026-12-25): their `status` column, whose
`proposed` read as a queue nobody would work, became `by`, `llm` or `ed` — whose
ruling the row is, which is all the column still records. The rank follows it
as before.

## Unreviewed text publishes, marked

The editor's ruling, 2026-12-26: for a new volume, a model's reading may be published
at `#llm`, never as ground truth, with the human seeing the flagged lines, the Tier-1
lines and a random sample of the rest. A bad sample stops the volume. It ends "every
page is human-checked" for a text that carries the ruling, and for no other.

**Why.** `tei generate` read `gt/ocr/` alone, so a human was a gate in front of every
later stage. Over *The Chukchee*'s 30,139 adjudicated lines, 24,705 were plain and
unflagged; review changed 34 of them, and 54 more were corrected afterwards, so on those
lines it missed more than it caught. The 5,434 flagged or Tier-1 lines held 333 of its
367 corrections. The *Materials* had run the other way already, under `prose_stands`:
of 13,142 lines nobody reviewed, 245 (1.9%) were corrected later. Both error counts are
floors, being what was found.

**A third store, `llm/ocr/`.** The frequency tables, the training splits and the
attestation counts all name `gt/ocr/`, so a reading in there would be cited as ground
truth by each of them. The generator takes text and rank together
(`readings.text_source`), which is what keeps this from being the view that was deleted.

**The mark is on `<body>`**, since a page's prose carries no rank of its own, and `tei
validate` holds it to the store both ways. The Tier-1 firewall is unchanged: the glyphs
are proposals, say so, and rise by `reading restore` alone.

**Amended 2026-12-27: no switch and no stop, for text.** Every book's pages now go in when
their reading is accepted (`reading accept`), and `readings_publish`, `reading publish`
and `reading triage` are gone. The editor answers the questions brought to them and does
not go through pages, so a rate that halted publishing would hold up work running
alongside. What holds a page back is an open question of `reading check`'s: 99 commas on
no scan had gone into finished pages past a check that asked and did not insist. Zones and
figures keep their rulings, and the paragraph below is about those.

**And no page of lines to sign off.** `reading review`, `reading restore` and the
*Materials*' `prose_stands` are gone. A line rises by `reading answer`, one at a time, to
`#ed` on that line and no other, and a finished page is corrected the same way. The pages
in `gt/ocr/` stay as they are, those read under `prose_stands` included.

**`undecided` is not `pass`.** Forty clean lines are consistent with a 9% error rate.
Publishing goes on while the sample is undecided, because the pages say what they are.

**What it does not cover.** Zones, which have a ruling of their own (next).

## Unreviewed zones publish, marked (2026-12-26)

**Since 2026-12-27 it is every text's, with no setting**, as leaves and readings are:
`zones accept` takes a reviewed page in, `zones twice` measures a random share by a second
reviewer instead of the editor, and the rate stops nothing.

**The ruling.** Under a text's `zones_publish` a page may stand on zones no human keyed:
the machine's bands, corrected by a model against the scan, in `llm/zones/` and marked
`resp="#llm"` on `<text>`. The editor's words were that models could discern the zones,
and that zones must be discernible from the scan alone.

**The scan route is the general one.** `zones propose` reads the rows of a PDF's text
layer, which the *Materials* have; a score of it says nothing about a book without one.
`zones predict` and `lines predict` read the raster, and the review agent corrects them
over the page image.

**Measured on *The Chukchee*'s held-out pages.** The segmenter alone is wrong on 37 of
138 (27%), by line label or paragraph. On 32 of them (16 it had wrong, 16 right), Sonnet
readers blind to `gt/zones/` spoiled none and brought 8 into agreement. Of the 8 left, 2
carried a note. The other 6: two were errors in `gt/zones/` itself, paragraphs opening
beside a figure on `1-152` and `1-206`, since keyed; one was a paragraph in two
`Continued` bands, the same text; three were conventions nobody had written down, now in
`config/zoning.md`. No silent error was the model's, **over 28 pages**, which is
consistent with a rate near 10%, so the sample is not optional.

**Text outside every band holds the page.** A dropped line leaves a page that reads as
whole. The segmenter left one on 6 of the 138, each real; the editor's zones on none.

**A model's label is not a second witness to the indent.** A seam is settled by the ink
and the label agreeing, and a model judged the label off that ink. The verdict stands,
its basis reads `one witness`, and the page is `#llm`.

**What still waited for a human** was which leaves are plates, blanks or covers (next).

## A leaf leaves the text on two witnesses, and no question holds a page (2026-12-27)

**The ruling**, reversing part of the next entry: agents may settle what a leaf is, every
step being one that can be done whole by hand and whole by agents. A leaf called a plate
still leaves the text without a trace, so one reader's word is not enough: a second, who
works in a copy of the book without the first answer, must also say it isn't text. For a
blank, a scan with no ink on it will do. Where they disagree it stays text, since a plate
read as a page shows and a page taken for a plate does not.

**Kept apart from the editor's.** An agent's kind goes into `llm/zones/`'s lists and never
`gt/zones/`'s, deletes nothing, and is shown as `plate?` wherever leaves are listed.

**The switch and the stop went.** `figures_publish` turned a book's unreviewed boxes on or
off, and its sample could stop the rest. Now an accepted leaf stands, what is doubtful is
asked (`leaf doubts`) while the work goes on, and the random leaves read twice measure the
error rate and stop nothing.

**No ink** means no connected mark of 30 square pixels at 300 dpi further than 3% of the
short side in from the edge, on a bitonal scan. It knows 39 of *The Chukchee*'s 42 blanks
and 4 of the *Materials*' 12, and calls no other leaf blank.

## Unreviewed figures publish, marked; a leaf's kind never does (2026-12-26; the kind reversed above)

**The ruling.** Under a text's `figures_publish`, the figure boxes and captions a model
read off the scan may stand, in `llm/fig/` and marked on each `<figure>`. What a leaf
*is* may not: a leaf called blank leaves the text whole, and nothing downstream can say a
page is missing. The editor looks over those leaves on one contact sheet, 115 of *The
Chukchee*'s 832, and `leaf mark` records the answer.

**A reader and not the figure segmenter.** The PDF states most photographs' places
(`leaf queue`: 357 of 414 pictures, 357 of its 371 boxes right), so a model is wanted for
the rest: line drawings, captions, and a leaf the scanner stored as one image. The
segmenter is kept for a book of flat scans (`.claude/skills/train-figures/SKILL.md`).

**Measured blind against the editor's own keying**, Sonnet readers. On 40 leaves chosen
hard, 13 of 54 pictures went unmatched, every one by the instructions' fault: 11 were
figures in parts, asked for as one box though text ran between the parts, and 2 the
kinship charts. Rewritten, and run on 24 leaves they were not written from: every kind
right, 27 of 27 pictures and 23 of 23 captions, none invented, no running text boxed.
On 26 more, with the captions transcribed: 26 kinds, 33
of 33 pictures, 31 of 31 captions. **The words agreed and the catalogue numbers were
invented**: where the editor keyed `(??/????)`, the scan not holding the digits, the readers
gave digits every time and a note only sometimes. `leaves.as_keyed` turns every such digit
into `?` whatever the reader wrote, a contract being no proof against a plausible number. The contract now asks
for the `?`; on eight more leaves the reader gave no such digit, and 15 of 15 captions
read as the editor keyed them.

**A photograph's place in the PDF is not always a picture's.** Eight text leaves are one
embedded image, type and all, and `views build w-figs-blotted` painted that image out: every raster the
segmenter trained on and the recognizer read was blank there, found only because a reader
rejected the box. A rect the figure boxes do not account for is now left standing
(`lines.WHOLE_LEAF_SHARE`).

## Past the ground truth, a model names a form and never types it (2026-12-26)

**The ruling.** The two key schemes were built so that a reader need not output `ɪ`, `ˊ` or
a hook, and then every later pass was left to type them into table cells. Now only the page
reader and the editor may. Whatever else writes gives `{key}`, code sets the form
(`harness/names.py`), and notation typed outright is refused with the key to write. The
good models rarely garble a form; the rule is for the weaker ones a large run would use.

**The ground truth sets what a key can name**, so nothing is a key until its page is read.
While one is being read keys are optional (the editor): typed characters are taken, `{?key}`
spells a new word, and a word close to a known one is reported. On 60 of *The Chukchee*'s
readings that report came up 7 times.

**What still gets through.** A wrong word spelled perfectly: a key proves the word is in the
book, never that it is the word on this line's scan.

**A file edited by hand keeps the key; what only a command writes holds the form** (the
editor, 2026-12-27). An agent editing an entity, an annotation or a dictionary note could
garble the rare letters round its edit, and a stored copy went stale when its page's
reading was corrected. So those files hold `{key}` and `entities.load` and its like make
it the form; the rulings database and `edition/translations/` hold forms. **A key that
names no word stops the load**: a warning would leave a page showing braces or a wrong
word. **An unqualified key in a store the texts share is *The Chukchee*'s**
(`workspace.json`, `text`), whichever text is built, or one file would say two things.
A key is read against the text, so the text's own word list takes only the names the store
writes in plain letters: a keyed one is native, and no word list closes a native word's
hyphen.

**Tried on a small model** (Haiku, 20 of *The Chukchee*'s language rows, on a copy). Told to
copy the keys, it typed all 20 forms anyway, and the first check refused 43 of its cells,
each with the key to write; it mended every one from the message. It then dropped a
footnote's number from a quotation and took two tries to see it, the one message that did
not say how. The languages agreed with the stored rows on 19 of 20; the other is a ruling of
the editor's that no page states. The trial also found that a form with a footnote's number
against it was listed without its key.

## The rulings are a database, and Dolt tracks it

*2026-12-26. The commands are `harness/VERBS.md`, `ruling`; the design is
`docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`.*

Every judgement about a book stood in some markdown file, ten kinds in nine shapes, some
with a rank and some without, a gloss column in two of them; most were edited by hand, and
each batch of readers was merged by hand. They are now fourteen tables of one Dolt database,
keyed by the book and what the row judges.

**What goes in is a short answer about a place or a word in the text.** Positions on the
scan (the ink and paragraph exemptions, a leaf's kind) and long written pieces
(translations, structure patches, encyclopedia entries) stay files. By that rule the last
three came in from `config/` and `edition/`: odd spellings the book does print, figure
numbers no caption gives, and the editor's notes in the English. **What two facts depend on decides whether they are one
table**: a meaning is the form's, so it has one row a form and is not repeated beside every
place the form is ruled.

**A reader writes its own rows.** Who made a row and who has read it over are two columns
(`by`; `review`: `mz`, a model, `ed`), and no batch waits on a coordinator to copy it. The
reading over was first to be one record a round, and then a gate between rounds; the first
could not say which rows were read, and the second would have queued the part that runs best
side by side. An answer already there is never
overwritten: the second reader is shown it.

**Everything reads the database, and no file mirrors it.** It had markdown files beside it
for two days: first what pages were built from, so that a clone needed no Dolt; then "git's
copy", written with every change, checked before every write, loaded back into a clone. The
editor asked each time what the database was for. The mirror rested on one belief nobody had
tested, that Dolt could be tracked only on a server of its own: it keeps a database, history
and all, in any git remote, under a ref beside the branches. So the files went, with the code
that held them level.

The price: a change to a ruling is in no git commit and no diff (`ruling log` has it), going
back to an older commit does not bring its rulings back, and a clone needs Dolt. **A missing
database is refused and never read as an empty one**, in a build as in `ruling create`: a
book built without its rulings carries no sign of it. Until `ruling push` has run, the
database is this machine's alone; the last files are in git's history, at `2421424b`.

**The page is not stored beside a line**, whose id says it (every line of both books was
checked), and a page join, a swapped pair and a note running over now keep a fingerprint of
the lines they were ruled on, as a band did. The rows from before have none.

**A ruling on a word of a line keeps none** (`entity_link`, `language_here`, `as_printed`,
`misprint`; 2026-12-30). It dies with its word, and `ruling check` says so; the question was a
correction elsewhere on its line. 507 lines had been corrected since the database began, and 43
such rows stood on one of them still: 30 misprints written along with the correction, 7 others,
and 6 links. All 43 were right. A fingerprint would have asked for each to be looked at again, for
nothing. What it would catch is a second copy of the word arriving on the line, before one ruled
by number (`NAME#1`); there were five such rows, and it had not happened.

**Nor does a figure's number**, keyed by its box. A box keeps its id however it is redrawn, and a
row whose box is gone fails the check. Two things pass unseen: a box moved to another picture, and
the last box of a leaf deleted in one save and a new one drawn in the next, which takes its id.
A fingerprint of the box would ask after every nudge of an edge as well, for 18 rows on 11
leaves, none of them redrawn since the rows went into the database.

**The conversion was proved row by row**: all 4,238 old rows were made again out of the new
ones and compared, and both books' pages were built from each. They differ in eighteen
rulings of the editor's that had stood as a model's. Hyphens and runovers had never said who
ruled them: they are `unrecorded`, and ratified, their files
having been the editor's.

**Tried first on 59 forms**, two models, four readers at once, blind to the old answers: 53
languages of 58 agreed. The faults were a spelling not tied to its word, which is why
`lexicon pending` now shows the words spelt like each form, and a list of Koryak star names
read as Chukchee because the sentence did not say whose they were.

## An entry nobody has approved links at once, and says so (2026-12-28)

An entry was `proposed` until the editor ratified it, and a rule linked nothing by it before.
The ground was that a proposal must be inert. Rulings had long since worked the other way: a
model's row is on the page at once, at `#llm`, and nothing waits for the coordinator or the
editor. So an entry does the same, on the editor's word, and the cost is known: a wrong
spelling links wrongly on every page that prints it until somebody reads it. Three things
bound it. An approved claim on a form is the only one asked, so nothing new changes an old
link; two unapproved claims make a question and no link; and a ruling on the line outranks a
link that rests on nothing approved. It added 13 links on 7 pages the day it began.

The third was widened the same day: a ruling on a line outranks an approved spelling too. The
first list of links showed approved spellings that lead wrongly on a single line (the *seals*
on 3-178 that were not broken), and a row that took such a link off did nothing. An
approval says what a spelling means as a rule, a row what it means there. One line changed
that nobody had just ruled on, 1-053, where an earlier row now does what it says.

`status:` became `by:` and `review:`, the rulings' own words, on the entry and where they
differ on a spelling, since agents will mostly add spellings to entries already approved. The
status line each book's alias table had is gone with it: every one of the 704 agreed with its
entry's. Who wrote the 605 files there were is recorded nowhere, and they say `unrecorded`.
Notices and supplements kept `proposed` and `ratified`, and still wait: they speak in the
editor's voice.

## A long note on a word is a cell of its dictionary row (2026-12-28)

The editor's notes on words were a store of their own, a file for each form, with its own
status, its own links to another book's word and five commands. It came to hold six files: five
notes on dog-driving calls and one link, та́ньга = *Taˊn˙ñɪt*, which the dictionary had by
then as well. The notes are the `remark` of the dictionary's rows, read and approved as any row
is, and the link is a `same_as` the editor has approved.

## Which languages are native is each book's to say (2026-12-27)

**A book's manifest lists its native languages, `native_langs`, beside those it is written
and cited in, `prose_langs`** (the editor, 2026-12-27). It had been one flag a language in
`harness/langs.py`, for every book at once, set from what *The Chukchee* needed: a book on
the Sakha would have wanted a code change, and `Uˊnkuul`, a man's name in Bogoras's
notation, skipped every check because the book calls him a Tungus. One list for all books
is no better, since one book's prose is another's transcribed speech.

**Both lists are written out, and a language on neither is refused.** Were everything
outside `prose_langs` native, a word wrongly ruled Aleut in a book with no Aleut in it
would pass.

The table of codes stays shared: a code means one language everywhere. The entity store is
shared too, so its check takes a language native in any text of the workspace.

## What the page's rules were measured on

The reasoning behind `tei generate`'s rules, moved here from its reference on 2026-12-28.
The counts are *The Chukchee*'s, as they stood when each rule was settled.

**A heading is three printed witnesses agreeing.** The Contents says which folio opens it,
the page prints its folio, and a block begins with its words, set off by the compositor's
own mark. 126 of the 128 headings due on a generated page joined, with no ambiguous case:
scoping to the folio is what removes the three titles the book prints twice (`Names`, `Anui
Fair`, `Taboos`). It is the folio the page prints and never the one predicted for it. A page
whose folio zones hold text and no arabic folio says so, which is a finding about that page.

**A head may run into the next on a bare period, and only then.** 2-129 prints `CEREMONIALS
OF ASIATIC ESKIMO. Ceremonial of Kaˊcak. — Among`, two heads in one breath. A period ends
every sentence in the book, so it sets a head off only where another heading due on that
folio follows at once and the chain closes on a real mark: `Wars. They were frequent.` stays
a sentence. Where the join takes a whole `MainZone-Other` block, 14 of them, the block's
question has its answer and both go.

**A run-in head is a `<label>` with no `@rend`.** The generator reads no raster, so naming
small caps would be asserting the print off the heading's level. The label says which words
are the head, and how each level sets is the stylesheet's.

**A `Continued` band joins the paragraph above it.** Both labels once made a `<p>` each, so
a paragraph the printer ran across two bands came out broken mid-sentence, 15 times over 274
pages. The other 213 such bands open their page and still open a `<p>`; joining those is the
page turn's business.

**The page reads no raster.** `zones.paragraph_starts` once cut a keyed band it read as two
paragraphs, and a speck of dirt in 1-160's gutter added 20 the keying never had. Leaving a
comment instead failed the same way: every such finding is answered in the zones, so it came
back on every run, and a clone with no `scans/` built other pages from the same stores. The
check is `zones paragraphs`, and the one measurement a page carries, `opens:`, is a stored
receipt naming the zones it was taken on.

**A note begins at its marker, and a line head is not the only place there is one.** Cutting
at line heads alone lost three notes the compositor ran on behind another, on 2-018, 2-038
and 2-056, and nothing said so: the second note's words stayed in the first, and the check
compared marks with notes where both sides lacked the same one. A marker inside a line needs
a second witness, since a raised figure can be a picture's sub-part: space on both sides, and
a number exactly one more than the note then open. 241 of 250 notes placed by the marker
alone; the rest say why not.

**A reference to a page has to prove itself, where one to a plate need not.** 268 page
locators are printed and about a quarter are this book's; `p. 24` carries nothing to say
whose it is, and 155 of the 268 passed the guard that keeps another author's plate out. So
the construction is matched, a cue (`See`, `Compare`, `cf.`) opening its clause and reaching
the locator with nothing between: 71 marked, and what is richer stays plain, some of it this
book's (`See Fig. 110, p. 190`). `docs/edition.md` has the rest.

**The *Materials*' `№` is a text's unless it follows a volume.** `т. X, № 3` and `Tome III,
№10` are journal issues, and a number past three digits is a document's.

**A word's language is not inferred from its shape.** What marks a word as native is
a floor over the notation's letters and fires on a German surname with a diaeresis as on a
Chukchee form, so an unruled one goes on the page with no language, which fails the check:
the question has two answers, and `none` is one.

**The check asks conformance of `tei_all` and not `tei_lite`.** The smaller schemas are
subsets, and a gate that fails markup the project rightly writes teaches a reader to ignore
it. The header's first conformance run found `version="stock"` where TEI takes a number, in a
file several people had read.

## What the entries' rules were settled on

The reasoning behind the entry store and its links, moved here from its reference on
2026-12-28. The counts are *The Chukchee*'s, as they stood when each rule was settled.

**The store came before the pointer.** `tei validate` refused `@ref` outright until there was
something for it to resolve to: a pointer to nothing reads as resolved.

**There is no field for the page an entry came from.** `since:` was required, so that every
entry could be traced to a page. A plausible ref satisfied it, and it kept out eleven authors
the bibliography had already settled, because no page then transcribed named them. The card's
derived list of pages is the better witness.

**`place:` and `water:` were two classes for four things.** A village and a peninsula stood
under one, the Anadyr and the Bering Sea under the other, so the atlas could not colour what it
drew, and nothing testable could be said of `within:`. Split in four, the first run of the
nesting check found Kamenskoye filed under the bay it stands above.

**`language:` was a class and earned nothing.** Nine of its ten entries drew the map their
people already drew, no code read them, and nine descriptions were empty. It made "Chukchee"
ambiguous by construction: 423 of 1,363 open questions, 31%. A sentence that means the language
now links to the people, which is the cost.

**`within:` was one field for two questions.** `within: people:yupik` drew the whole Yupik
language area for the Naukans' one village, and `within: place:naukan` lost that they are
Yupik. Hence `part-of:`. `geo:` and `area:` were the opposite case, two fields for one
question, and are one.

**The titles that moved were those the repository could witness**: a linked article titled
otherwise, or a shape whose name carries both. Seven entries that put the book's name first were
turned round, so that the convention holds. *Gilyak*, *Lamut*, *Kamchadal* and *Tungus* waited
until the language areas said the same, and moved on the editor's word. A model's recall is no
witness for an identity.

**The entry's link wins over the word's.** A linked native name was once an anchor inside an
anchor, which HTML has none of: the browser dropped the outer, so every linked native
place-name opened the word and not the place, and nothing said so.

**A shared name was a question asked per page about the store.** `Eskimo` was put to a reader
191 times; 513 such questions over 37 names (2026-12-17). Linked to a card, 3 were left. A card
file states the word, its spellings, members and account (the editor, 2026-12-24, over their
ruling of the day before that it hold no members): an alphabetical list set the Americans first
under *taˊn˙ñɪt*, which named the Koryak, and eleven spellings on four entries were 44 rows
restating one account. Forms that are one word share a card (2026-12-23): the *Materials*'
«таньги» had had seven.

**A hyphen's place says whose it is.** 54 names stood open because a hyphen in them might have
been the word's own; all 54 were at a line's end. Nothing had looked at where the hyphen was.

**`once` is for a name nobody doubts.** The store had only `yes` and `no`, `Chukchee` stands
some five thousand times, and the one way to keep a page readable was `no`, which says the name
needs a reader. Seven names of peoples were 730 of 1,363 open questions on that footing.

**A locator tells the book from the man.** `Wrangell` asked 250 times over the corpus. 65 lines
of `Nelson` were read: three about the man, about sixty about the book, so the man has no
entry. Of 130 links to works on 274 pages, 64 are this rule's; it refuses six citations, each
the store's to put right (`Hough, Armor` against its `Armour`).

**Matching climbs the case ladder.** Matching strict case cost 122 links on 119 pages, and the
store had begun to hold rows recording where a sentence happened to start (`Brown bears` beside
`brown bears`). Preferring the row spelled at the very case of a word that opens a sentence
would decide where the evidence runs out, so both entries claim it.

**A Russian row goes down the ladder too**, and pays the price the ladder was built to refuse:
on 2026-12-24 the *Materials* had 110 lines with «Парень», a village and "lad", and 32 with
«Красная», a river and "red". Both rows ask on each line.

**A native name links by being enclosed.** The generator dropped every link that touched a
native form, on the ground that a rule may not name its letters. That is true of reaching
inside one. Enclosing it asserts nothing of the letters, and a human had already written the
form into the entry.

**The book's proper nouns were a word list, and are the entries.** Twenty of the list's lines
were already an entry's name, one fact in two hand-kept files. 107 lines became entries, and the
list of missed words is 361 long before and after.

**A location was two fields.** `geo:` held a point and `area:` a shape, with a rule refusing an
entry that had both, since the point would never be read. A rule against a store contradicting
itself should not have been needed. The one field also took the third member kind, another
entry's extent, whose absence had been paid for in `within:`: a people filed inside its village
to borrow the village's box hung there in the tree too, and the map of the Yupik left two
Yupik peoples out.

**Identifying off a name is where a confident guess is cheapest.** Natural Earth's `King I.` is
in Tasmania. A label query for `Parry` gives six painters and a cricketer; asked with the
surnames the page prints, `Franz Boas` came back with a Danish zoologist, and 14 of the first 21
doubtful persons were that alone; and `Kyber, I`, a footnote's short name, matched an encryption
scheme that passes for a written work. Hence the type gates, the entry's own name asked first,
and a work asked for by its title. 82 of 109 taxa came back with one candidate, by scientific
name. Two hand-read chart positions checked against Wikidata were 0.5 km off and one 0.4, which
is what made distance a witness; a description offered the power station of St. Michael for the
village.

**One question for every name, not a question for each.** Three hundred searches one by one were
refused after the first few, and cost forty seconds an entry; one query with every name took 3.1
seconds for 73, at the price of exact matching.

**Extents include the children always.** Stopping at the first source found framed the Chukchee
Peninsula on its own point, with Uelen, inside it, off its map; no number showed it, and the
first map did.

**What the first entry agents ran into.** Nine batches, 2026-12-28, on a copy: 30 entries the
editor had approved, taken out and written again, and 80 open names. Of the 30, 26 came back
as the same thing in the same class. *Deshneff* and *Semen Deshnev* went to two agents at once,
who each made an entry for the man: names spelled nearly alike are now dealt to one agent, and
`entity add` names an entry much like a new one. Most batches had a spelling refused that the
agent had just read on its own line, since the question was of another (*Even Herbert Spencer*):
`entity add` now prints the lines of such a spelling, and takes it once they have been shown.
And the finder ran names on past a note's mark, a full stop and a change of script. The same
hard names, dealt again, came back with one Dezhnev and 33 spellings to 10 entries.

## The English is edited as English, and a tale at a time

**A second reading against the source was the wrong second pass** (the editor, 2026-12-28). It
was designed as a check of the translation, and the editor's answer was that "the chance of the
english being nonsense is infinitesimal": what the English wanted was an editor of English. The
first pass had followed the Russian's word order, itself the Chukchi's in Section I, so that a
tale opened "Two with a cousin feed (it), former (of old) food-seekers". So the
`english-editor` works from the English, and the coordinator reads the edit for what it does to
the story and not for its fidelity.

**Two passes had grown modes to be gated by.** Paragraphing the finished English and marking its
links were each sent out as a whole agent's round, and `check` and `put` each took a revision to
compare words with (`--breaks-only`, `--marks-only`). A mark is now placed by the tool round
words already there, which cannot reword anything, and the two modes are gone. 980 names had
piled up unmarked on 143 pages meanwhile, since marking one meant filing the page again.

**The contract held one book's facts**: its spelling, how it cites lines, the word for a people.
They are `config/translating.md`'s, and a recurring word's English is a dictionary row, which a
separate word list would have been a second home for.

**The context a translator was given could be the wrong page's.** `translation units` took a
block's neighbour from the reading order, which lists a run of pages once: 183 of 451. Tales are
walked over every page.

## A catalogue number is read twice, and neither reader guesses (2026-12-30)

The museum's numbers in *The Chukchee*'s captions stood as `(??/????)`, 448 of them, because
a reader of a whole leaf invented them (above). The editor asked for them to be read. What
had failed was the asking: one reader, a whole caption, no way to say a digit was unsure.

Each number was cut out by itself off the bar of its fraction, checked against the letter
printed before it, and shown at four times its size to two readers of different models, the
second in shuffled order, each told to write `?` for a digit it could not tell from its
lookalike. **A digit stands where both gave it.** Of 2,688 digits they agreed on 2,097, one
or both declined 568, and where both answered they differed on 23, 17 of those a 6 against an
8. 101 numbers came out whole, 174 lack one digit, 173 more. Two are not whole in the print
(`1-201`, Fig. 80, *b*; `1-229`, Fig. 99, *d*).

`llm/fig/_catalogue.json` holds them, by caption box, in the order the caption has them.
`figures._with_numbers` lays them over the literal where a page is built, as
`<num resp="#llm">`; **`gt/fig/` keeps the literal and the caption editor opens that**, so no
save makes a model's digit the editor's, and a number the editor keys there wins. The PDF
goes on showing such a caption as a picture of itself. `leaves.as_keyed` still turns a leaf
reader's digits into `?`. The museum's catalogue would settle the rest, and turns away
anything but a browser.

## A cheaper model reads the page, and what two readings differ on is what gets checked (2026-12-30)

DeepSeek V4.1 Flash (the 1214 model, on Fireworks) read pages of *The Chukchee* under the
Sonnet reader's own contract and guard, in a program of DeepSeek's (DSH). Each page was read
in a copy of the book with its checked text, its first reading and its rulings left out. The
67 pages are those the book's recognizer never saw, less five read first as a trial.

| 2,864 lines, 225 with a native word | lines wrong | native lines wrong |
|---|---|---|
| the recognizer alone | 55 | 14 |
| DeepSeek, starting from it | 42 | 12 |
| Sonnet's first readings | 33 | 9 |
| **the two set side by side, and the differences read blind** | **24** | **3** |

DeepSeek mended 37 of the recognizer's lines and spoiled 24. **The two seldom make the same
mistake**: 12 lines. So the places where they differ, 68 of them, went to blind readers
(Sonnet, `reading blind`), who took DeepSeek's reading at 37, the recognizer's at 22 and
neither's at 9, which are the editor's. What both got wrong nobody is asked about: specks
read as stops, a dot missing under a letter.

It cost 2.1 cents a page, and 1,700 of Claude's credits for the blind readers where a Sonnet
reader takes 43,000. 32 at once read the 67 in 14 minutes; Sonnet's best hour was 53 pages.

**What the figures do not say.** The recognizer knew this book. Sonnet had started from
CATMuS's worse drafts, and a coordinator may have mended some of its readings before they
were kept. 42 against 33 is too near to rank the two models.

**A draft's alphabet decides a weaker reader's page.** The first page tried, `3-135`, was
drafted by CATMuS, which has no `ɪ`. DeepSeek kept its `i` on most of them, once with the
letter clear before it at 4×, and wrote on three lines that the book sets a full `i` there.
Ten lines of 46 were wrong, against Sonnet's three. It had also been read with thinking off
(below), so the page tells nothing of either cause by itself.

**A rule nobody had written read as a model's mistake.** It keyed ranges with the dash, five
lines, as its spec said of every dash, while the text keys all 65 ranges with a hyphen. The
blind readers, who are given no spec, wrote the hyphen. The rule is in the spec now (§2.11).

What went wrong in the setting up, each of it silent:

- **The guards let its file tools through.** DSH says `read` and `read_image` where Claude
  Code says `Read`, and a guard that did not know the name allowed the call. They know both
  now, and refuse a name they do not know (`.claude/hooks/tool-name.sh`).
- **DSH starts without a plugin that fails to load**, the one that runs the guards included.
  So a batch opens by asking a live reader for a page of `gt/ocr/`, and sends nothing unless
  it is refused.
- **A setting shown as chosen was not sent.** The profile said thinking was on, and the log of
  the requests said `off`. The log is the witness (`agents usage`, `effort`).
- **Scored by line number, most of what looked wrong was order.** Two recognizers cut a page's
  lines differently. Lines are paired by what they say.
- **The undated model name is an older model at twice the price.** The date and the tier
  (`-flex`, `-spot`) are part of the name, and `agents usage` prices by the whole of it.

**Its readings are a model's like any other**, `#llm` until the editor's own act, under the
model's dated name; none of these was accepted into the text. The blind readers stay on
another model than the reader, since two of one model share what they cannot see.

The scripts were a prototype, outside git; they are `agents batch` and `reading settle` now
(2027-01-01, below). *The Eskimo of Siberia* was tried and is
not one (below).

## It cannot see a letter the recognizer does not know (2026-12-31)

*The Eskimo of Siberia* prints *The Chukchee*'s letters and ten more. The recognizer trained on
*The Chukchee* has no `ʻ` and no `ᴜ`, and wrote every `ï` as `i`. DeepSeek read four glossed
pages twice from its drafts. The 38 Eskimo lines were scored against a model's reading of
enlarged strips, and not the editor's:

| | draft | first reading | second reading |
|---|---|---|---|
| words wrong, of 273 | 65 | 89 | 41 |
| `ʻ` found, of 38 | 0 | 34 | 36 |
| `ᴜ` found, of 6 | 0 | 6 | 0 |
| `u` made `ᴜ` | 0 | 97 | 26 |
| `ï` found, of 5 | 0 | 0 | 0 |

The first reading had a false description of `ᴜ` from this side, and followed it. The second
had a true one and the book's own printed key as a picture, and still guessed.

**So the letters were asked about alone**: each word with a `u` cut out, three times its size,
under a printed `u` and `ᴜ`. Of the 111 letters DeepSeek answered for before it was stopped, 60
were right. Sonnet had 87 of 87, all six `ᴜ` among them, and declined three pictures that had
been cut wrongly. On *The Chukchee* the recognizer had supplied the letters, which is why the
want of sight had shown only on `3-135`.

**The whole book, for comparison**, once Claude had read it twice and the editor had settled what
differed. DeepSeek read all 39 pages again in a copy without that text, by the same rules:

| words wrong | the draft | DeepSeek | Claude's first reading |
|---|---|---|---|
| native lines, 1,151 words | 290 | 208 | 2 |
| the same, `u` and `ᴜ` taken as one letter | 284 | 89 | 2 |
| English lines, 15,384 words | 221 | 36 | 7 |

It found none of the ten `ᴜ`, made 146 of other letters, and found two of 26 `ï`. Of its 36 in the
English lines one is a misread English word (`afor` for `afar`), 26 are native names, and the
rest are small words of gloss on the wrong row, or spacing. The settled text grew out of Claude's
readings, so what both missed counts for Claude.

- **A cheap reader is for a book whose letters the recognizer already writes.** Before a batch,
  cut out twenty of a new letter beside its lookalike and ask.
- **Found where it was told to look is not seen.** `ʻ` came out right where the list of places
  named it, and the places it missed in the first reading were ones the list had not.
- **Two readers given one false rule are one witness.** The description of `ᴜ` would have gone to
  the second reader as well. A few pages looked at on the scan is what caught it.
- **A page's groundwork put in the first message saved nothing.** On `1-039` and `1-147` of *The
  Chukchee*, three readings each way, it cost 35% and 84% more: the reader thought through the
  whole page before its first look, and zoomed as often after. No gain in the text was seen.

## Two readings that share a start share its mistakes (2026-12-31)

*The Koryak* was the book the cheap reader wants: of its letters the recognizer of *The Chukchee* lacks
one, `ʻ`, and that is rare. DeepSeek read 102 unlike pages, 4,160 lines, 97 of them in 33 minutes, 32 at
once. Where it and the draft parted, or it had a doubt, a Claude reader was shown the word and nothing
else, 434 places, and two of the three decided, letter by letter. It was right 292 times and the
draft 28.

- **Agreement is weak where one started from the other.** On 1-088 three native words were wrong in
  both, and nobody was asked. So every native word was then read blind, but for a form on four lines
  or more: 331 strips, 320 the same, two corrected. That page was the worst, and the check is cheap.
- **Told of a letter, it finds it.** The brief named `ʻ` and it reported four. Two are apostrophes, one
  is Cyrillic, and the last nobody can tell. The draft cannot write the letter, so each was a
  difference and was asked about.
- **A blind reader is not told the rules**, so on a minus sign, a range or small capitals its answer is
  no vote: two ranges and a note's number had gone wrong by it before that was seen. What a rule
  settles is taken out before anyone is asked.
- **A strip is cut by the text's spaces**, and in a row of gloss, whose gaps are wide, it lands a word off.
  Such an answer matches neither reading, and is looked at on the scan. One hid a dropped word.
- **A copy's readings go home with `review/PP-NNN/lines.json`**, the numbers they are keyed by. Without it
  43 of 102 pages were refused, some because two lines had changed places.

- **It reviews zones as well as Claude does**, 22 of 30 pages alike and the rest nearly all convention, and
  its reasons are worth nothing: it reported indents that are not there and a zoom that showed them.
  What geometry can test is tested by geometry, on every page and not on those it changed.
- **A copy that links to the live book leads back to it.** `zones bands` printed the resolved path of a linked
  file, 17 of 30 reviewers followed it, and one read the answer it was being tested against. A copy's
  machine files are real files, a guard refuses any path outside, and the verb now names its own.
- **A reader cut short may leave an empty verdict, and an empty verdict is a sound one** to the gate. Its
  work counts only where its session ended by itself.

## DeepSeek is a sender, and nothing else is new (2027-01-01)

Three books were read by scripts in `scratch/`. They are `agents batch`, `agents spent` and `reading
settle` now, on what the three taught, and these were chosen on the way:

- **The queue is Claude's own.** A page sent is claimed on it and a page failed is put back, so "what is
  left" is no list anyone must carry over, and running out of money needs no plan.
- **A page comes home as it ends**, not with its batch: a crash costs the pages that were out.
- **How a session ended is asked before what it left.** 214 sessions of *The Koryak* had been cut off and
  nowhere written down; `data/agent_runs.jsonl` has every one, with what it cost.
- **An estimate is by the mean, not the middle page.** The dearest tenth of readings cost twice the
  middle one and more, and failed tries are paid for.
- **A native word on four lines or more is asked about once**, where the scripts passed it over: a letter
  misread everywhere would have been agreed on everywhere.
- **Indents are measured**, on every page (`zones indents`). It flagged two of 250 finished pages of *The
  Koryak*, both beside pictures, and 67 of 250 of Volume I as the machine left them.
- **What settling costs is the blind readers**: 22,500 credits each, some 1,000 a place, and not the 25 that
  "1,700 for the blind readers" above would make it. A page of plain English has a place or five and costs next
  to nothing so; a page full of native names has 35 to 60, and costs what a Claude reader would (48,000).
- **Six pages read by both, blind to each other, came out word for word alike once DeepSeek's were settled.** Before,
  they parted at 39 places, and Claude was right at each one looked at; on one page DeepSeek had `ʼ` for nearly every
  `ˊ`, with no doubt of it. It found a letter the draft lacks (`ᵷ`) and doubted it, as it should.
- **The first batch**: 20 unlike pages of Jesup Volume I. 19 came back, for 20 cents; 18 were looked at, and none
  was wrong. The table of letters (1-026) ran out of calls, and the limit went from 60 to 100.
