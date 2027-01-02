# More than one text

The workspace `jesup/` holds six texts: *The Chukchee* (`bogoras-chukchee/`,
stem `chukchi`), Bogoras's 1900 Kolyma *Materials* (`bogoras-materials/`, stem
`chukchi-materials`), his *The Eskimo of Siberia*, 1913 (`bogoras-eskimo/`, stem `eskimo`), his *Chukchee Mythology*,
1910 (`bogoras-mythology/`, stem `chukchi-mythology`),
Jochelson's *The Koryak*, 1905–1908 (`jochelson-koryak/`, stem `koryak`), and Volume I of the
Jesup series, six papers edited by Boas, 1898–1900 (`boas-jesup-i/`, stem `jesup-i`). The last four
are in progress: how far each has got is its `volume.md`'s. The plumbing that composes a text over its workspace —
`layout.shared`, per-text ratification, stem-qualified citations, `site build` —
is `layout.py`'s and `docs/edition.md`'s. This file owns what a second text
added.

## What a manifest declares

Each field is optional, and absent means what *The Chukchee* has always meant,
so the first text's manifest needed no edit. `layout._project` checks them all.

| field | absent means | what it is |
|---|---|---|
| `lang` | `en` | the language of the book's prose, one of `prose_langs` |
| `prose_langs` | English alone | the languages the book is written and cited in, by code (`harness/langs.py`) |
| `native_langs` | none | the languages the book transcribes: its Tier-1, ranked, held to the inventory, given lexicon cards. **A ruling in a language on neither list is refused**, and `validate` fails a page that holds one. `tei/corpus-header.xml` declares the same two sets (`test_tier1_scope.py`) (`docs/decisions.md`, "Which languages are native is each book's to say") |
| `dpi` | 300 | the resolution the PDFs place their masters at |
| `scan_dpi`, on one of `parts` | the text's `dpi` | what that part's PDF was scanned at, where it is coarser than the rest ("Resolution", below) |
| `witnesses` | none | second copies, `{id, pdf, label}`, under `pdfs/witness/` |
| `omit` | none | leaves the *digitizer* added, never cut |
| `masterless` | none | leaves taken at their own size; the copy's, not the digitizer's |
| `image` | no picture | the editor's picture for the text, on the landing page, its index and link previews. An object of the fields every picture has: `image`, `image-source`, `image-caption` (`docs/edition.md`, "Pictures") |
| `cover` | the whole of `image` | the part of `image` an EPUB's cover shows, `{"crop": [left, top, right, foot]}` in its pixels: a scan's margin or a negative's edge is left out (`harness/epub/cover.py`). `"drawing": true` is for lines on paper: the sheet's grain is cleared and nothing fades, so they stand on the cover itself |
| `epub` | false | the text's site offers an EPUB of it, or three where it keeps a translation. `edition epub` makes them either way |
| `pdf` | false | a PDF is made of the text, paged as the print is (`edition pdf`); the site does not offer it. True for *The Chukchee*'s shape, or an object of what differs from it (`harness/pdf/shape.py`): its page, sizes, typeface, running heads, title leaves |
| `publish` | not published | the public site includes the text (`docs/edition.md`, "The public site is those builds under one page") |
| `issues_before` | nothing | what the editor found in the text before there was an issue tracker, `{"n", "until": "YYYY-MM-DD", "basis"}`: worked out once from the record, and shown apart on the front page |
| `hyphen_leads` | false | the printer sets a compound broken at its own hyphen with the hyphen opening the next line (`тен` / `-ко́јӈын`), so the line join takes the `-`-opened token whole and records no cut (`detectors.joined_words`), `tier1_terms` offers the compound on the line it starts on, and a hyphen at both ends is one printed twice (`Чело-` / `-вѣкъ`). The *Materials*' print, read off `1-091`'s scan: 20 compounds, each given a language row and its readers' `native` lists rejoined when it was set (2026-12-23). The Chukchee sets a cited suffix there instead (`the word` / `-ret`) |
| `interlinear` | false | true where the book prints a translation in small type under each word of a text (*The Eskimo of Siberia*, Parts II and III), or a list of the pages that do (*The Koryak*: nine): the word agents are then handed what stands under each word, a word broken at a row's end goes on in the next native row and not in its gloss, and `ruling patch --by` drafts each such block whole (`harness/glossed.py`) |
| `two_columns` | none | the pages that set a text beside its translation with a line printed between them (*Chukchee Mythology*: 71), by ref. `lines predict` then cuts a line that ran over the printed one, the page is read a pair of paragraphs at a time, a broken word goes on in its own column, and `ruling patch --by` drafts the table whole (`harness/columns.py`). Named, because a table and a page of notes stand in columns too |
| `read_twice` | 0.05 | the share of the pages a model reads that a second reader reads too, told nothing of the first (`reading twice`), of the leaves (`leaf twice`), the reviewed zones (`zones twice`) and the ruled words (`ruling twice`): what the book's error rate is measured on. It stops nothing |
| `reader` | `groundtruth-reader` | the agent `reading queue`, `reading claim` and `reading reconcile` dispatch for this text, which a pass's own `dispatch.md` names in a `<!-- reader: NAME -->` line (`dispatch.reading_tracks`); `page-reader` is the one for any book, below |

`omit` and `masterless` are two rules, not one with two names. A QR code or a
Google usage notice is no part of the book or of the copy, so it is never read.
A library's own cover or flyleaf belongs to the copy, so it is cut, at its own
size and in its own colour space (`1-003` is grey, *The Chukchee*'s three are
RGB). `1-002` was first put under `masterless` and the carve-out's own check
refused it: it does carry a master at scale. That is the check working.

A witness lives under `pdfs/witness/` because `scans` matches part names by
substring over `pdfs/*.pdf`, and copy B's filename contains copy A's.

## Resolution

`scans extract` takes the text's `dpi` for the scale test and records it in
`data/pdf_images.json` as `_dpi`; `scans swap` refuses a tree cut at another
resolution, because a shift plan cannot express a factor of two. Rasters are
kept at 600 dpi rather than decimated: a 2:1 resample of a bitonal master is a
render, and `scans/` is cut, never rendered. `layout.px(root, n)` scales a
300-dpi-calibrated pixel threshold to the text, and a raster-reading check goes
through it.

**A text has one resolution, the finest of its parts'.** *The Koryak*'s Part I was scanned at
300 dpi and its Part II at 600, so the text is at 600 and Part I says `"scan_dpi": 300`. The cut
shows each of that part's pixels as an exact 2×2 block, as a photograph's are, and the manifest's
sizes and rects are in the raster's own pixels, with `repeat` beside them. Nothing is lost
or invented, and nothing sharpened: a zoom of such a page shows no more than half the zoom
would have. A resolution for each part would have had to reach every pixel threshold in the
code and every pixel setting in `config/zones.json` (the editor, 2026-12-31).

## The text layer

`harness lines import` carries the master PDF's own OCR layer into `mz/ocr/`, in
`lines predict`'s page shape, so the ladder runs on unchanged from `ocr-mz`. The
layer's fragments are rebuilt into rows by rule (`textlayer.ROW_OVERLAP`); boxes
are the layer's points less the master's placement origin, times `dpi / 72`.

**`kind: model`, and the PDF is the model.** The glyphs were inferred from a
raster by the digitizer's OCR, and the importer only carries them; `kind` names
the witness to the content, so it is a model's, with the PDF as its checkpoint by
path and digest. `leaf queue` is a rule because an image placement is a fact of
the PDF; a glyph in its text layer is a guess.

**The boxes are font metrics, not ink.** Checked on printed p. 144 (`1-200`)
with `reading sheets`: every crop holds its whole line. The running head splits —
"В." falls out of its row, being set in another size — and the layer's own
space before punctuation comes through as the OCR read it.

**But the boxes drift against the scan, and the import corrects it.** The
master is placed at exactly `dpi / 72` on every page, yet the layer's boxes sit
up to ~100 px off the ink by a page's foot, by an amount that differs page to
page, runs both ways, and can differ between the body and its footnotes: the
digitizer's OCR placed its words with a drift of its own. A zone's edge drawn
from a drifted box cut off the ink of the line it held (`1-440`), and a page's
source note looked like a line with no row (`1-243`). `lines import` moves each
box vertically onto the ink (`textlayer.align`: a line fitted down the page
through each full row's baseline-to-ink offset, then a shift per block of rows),
recording the fit; `VERBS.md` has the method. Over the 451 text pages, rows
sitting on another line's ink fell from 770 to 161, and the zones' uncovered
wide bands from 65 to 48. The residue is mostly footnotes that follow the body
with no gap (`1-299`), which the `uncovered` flag sends to the review pass.

**The layer is unreliable exactly where the firewall says it will be.** The
printed Chukchi mixes scripts inside a word — a hooked `Ӄ`, Latin `a l w j`,
stress accents (`Ӄaalbàт-éwђан`) — and the layer flattens much of it
(`Қаават-éwђан`). Copy B's layer errs differently, word by word, which is what
makes it a second witness; both come from one engine, which is what makes it a
weaker one than it looks.

## Keying rules, workspace over text

The tables every gate reads — the inventory, the lookalike traps at their three
scopes, which bases a mark is licensed on — are data: `config/keying.json`, at
the workspace and optionally at the text. `layout.layered` composes them as an
object over its prototype, **key by key**: a text names only what its book does
differently, inherits every key it does not name, replaces a leaf it does, and
removes one with `{"_delete": why}`. `keying.rules(root)` is the one place the
tables are built, and every reader takes the result as an argument rather than
reading a module constant (`test_keying.py` refuses one). `corpus rules` shows a
text's effective table and which tier set each entry.

**A new book's first override is written by rule**, off the letters its own key explains
(`harness/letters.py`). Two agents propose a character for each, the editor rules each
(`apparatus letters`, `apparatus answer alphabet`), and `apparatus accept alphabet` writes the
file: a letter the workspace took for a slip comes out of the tables that say so, a new one goes
into the inventory, a base a mark was not licensed on gets it, and the key's own words are the
attestation. Until then the draft stays in `review/`, since a file here binds at once, and no page
is dealt to a reader. It writes `config/handle.json` with it where a letter has no key there, the
workspace's table whole and a token for each new letter, because **a letter in a text's inventory
with no token stops the commands of every book in the workspace**, not of its own alone.

There is no code layer beneath the workspace's. A notation held in code would be
handed to every workspace, including one whose books were never printed in it,
and a workspace with no rules is refused rather than defaulted.

**A text's override is a ruling, and says so.** Each leaf it sets or deletes has
an entry in its `_why` naming the attestation (`keying_spec.md` §2.6: "licensed
only on attestation the editor has stamped"); an unattested override, or a `_why`
for nothing the text sets, is refused. A text with no workspace layer beneath it
is its own base and attests nothing, since it overrides nothing.

**A file is judged by the rules of where it lives.** `corpus normalize` reaches the
workspace's shared stores (`../edition/entities/`) from a text; those are held to
the workspace's rules alone, because a file every text reads cannot take the
rulings of whichever text happened to run the scan. `keying.rules_for` decides.

The manifest's `notation` field is retired and refused: the rules *are* the
notation, and a name beside them would be the same fact stated twice.

### A reader for any book, and the book's brief

`.claude/agents/page-reader.md` is a reading contract that names no book. What is true of the
book is its **brief**, `reading brief` (`harness/brief.py`):

- **`config/reading.md`**, by hand: how the book prints what others print otherwise, and the
  editor's rulings on it.
- **The letters**, made from the keying tables and the lexicon key and written nowhere.
- **What its drafts cannot write**, off the recognizer's own file. A letter it was never trained
  on comes out as another, clean and plausible.
- **The use of each command**, cut from `VERBS.md`.

`config/places.json` is the list of what the drafts are known to get wrong, as patterns.
`reading claim` finds them on the page and gives them as places to look at, never with the
answer: two readers told the same answer are one witness.

### The lexicon key, a table of its own

`reading lookup` addresses a ratified form by an ASCII key, and the key scheme is
`config/handle.json`, read **whole**, the text's else its workspace's, like
`config/keyboard.json`. Not key by key as `keying.json` is: the two books' schemes
spend the same ASCII characters on different things (`.` is a dot below in one and
a grave in the other), so neither can inherit from the other.

- **Both are one-to-one**, and the loader proves it (`marks.handle_table`):
  - **A letter token** is an ASCII letter, or one followed by `_` and at most one
    digit.
  - **A mark token** is one character of `marks.MARK_TOKENS`. A combining mark
    must take one; a spacing character may (`ˊ` is a mark token, `ᵋ` a letter
    token, both modifier letters).
  - **The passthrough** stands for itself, and may hold only what no token begins
    or ends with: an ASCII letter only if no token is that bare letter, a digit
    only if no token ends in a bare `_`.

  So a key parses one way. No two codepoints share a token, and a capital is its
  lowercase token in upper case. So no two forms share a key, and
  `marks.form_from_key` is the exact inverse.
- **The workspace's is *The Chukchee*'s.** Its ASCII letters, `-` and `!` pass
  through; an atomic letter is its base and `_` (the small caps) or `_` and a
  digit (`ᵋ` `e_1`, `ᵉ` `e_2`); each combining mark is one marker
  (`keying_spec.md` §2.15).
- **The *Materials*'**: the common Cyrillic letters take a bare letter, the rest
  `_1`–`_3`, the Latin letters `_0`, so the tall `l` (Latin) and `л` never share
  a key; the hyphen and the digits pass through.
  Its marks are `'` acute, `.` grave, `:` diaeresis, `~` breve, `)` cedilla, `=` ogonek,
  `^` circumflex, `+` caron, `*` macron. Seven printed words have no key: `l’Académie`,
  `St.-Pétersbourg`, `энэӈ/аӈаӈ`, `э́тэl/а́таl`, `јӓӄа-(ј)ак`, `Ѡктября`, `м҃ц`; and three in
  *The Chukchee*: `kin-ĭ-g’un`, `nulĭ-u’-yûk`, `□ña`. A name stops at an
  apostrophe or a slash, so most of these are written in parts, `□{n~a}`; the two in
  plain Russian letters are typed.

  `marks.form_from_key` validates and never expands a reader's handle, which
  resolves only against ratified forms. A census over the *Materials*' 12,019
  machine-read native candidates in `mz/ocr/` (2026-11-16)
  found no key shared and no failed round trip. 11,665 key. Of the 354 that do
  not, most carry the straight `'` that keyed text writes `’` (85), Latin schwa
  for the printed `э` (94), or other OCR noise (`ү`, `ҫ`, a caron, `ŋ`). An
  unkeyable form is reported, never keyed approximately. 816 were unkeyable before
  the corpus walk stripped `«` and `»` from a token's edges (340 and 154 of them
  stuck there) and before the stem boundary took `’` and its ending off.
- **The near-miss reduction is the same file's `reduce`**, and is deliberately
  not derived from the key. The key's letters follow sound; a reader's confusions
  follow shape. So the classes are declared, each with its attestation: the hooks,
  the forked `d`, the tall and barred `l`, and the shapes both scripts share.
  `lookup.standing_of` reports a form *seen*, *near* (with the ratified spelling)
  or *new*, and `reading check` and `reading edit` show it. The latter adds
  *parts* for a hyphened compound new whole whose every part is ratified on
  another page, as a form or as a part of a ratified compound
  (`lookup.parts_standing`). Only the compositor's hyphen splits: Bogoras hyphens a
  compound whose parts are words, and cutting an unhyphened form would be a
  morphological analysis under incorporation and vowel harmony, no rule's to make
  (the editor, 2026-11-17).
- **The *Materials*' `config/marks.json` sets `stem_boundary: "’"`**: the book
  prints `’` between a native stem and its Russian ending, so the stem is the form
  (`marks.stem`) wherever a native form is read.

## Language tags

A tag may carry a script subtag, `ckt-Cyrl`; the 1900 book's pages carry plain `ckt`, though it
prints Chukchi in Cyrillic. Every membership test goes through `langs.is_tier1` and
`langs.is_known`, which read the base, because a bare
test on `ckt-Cyrl` is False and every gate on a Tier-1 span would fall silent on it with no error.
`test_tier1_scope.py` refuses a bare membership test anywhere outside
`langs.py`.

## Witness B, and the reading flow

Copy B (`pdfs/witness/`) is a second reading of the same print by the same
engine on another scan. `lines pair` maps each copy-A page to its copy-B page by
the text alone, never by index; a page that matches two (copy B scanned pp. 2–3
twice, so 1-058 and 1-059 do) is named and settled by the editor in the witness's
`map` in `project.json`, never chosen. `reading witness` then sets the two copies'
lines side by side and names the native forms in each.

The reading over that: where both copies agree and the Russian is sound, the
line stands; where they differ, or the sense does not hold, the reader settles it
at the scan; a word still baffling after that takes a `doubt`.
The reader lists the native forms on every line in the line's `native` field, including the ones no
glyph marks, which no rule can find. The contract is the `materials-reader`
agent, dispatched by `/read-materials-page`.
`1-022` is the first page read this way. One engine read both copies, so their agreement is weaker than
it looks (`docs/decisions.md`) — which is why agreement lets a Russian line stand
and never a native form.

**Every line reaches the text on the reading, at `#llm`** (`reading accept`), and a line
becomes the editor's when they answer for it (`reading answer`). Until 2026-12-27 this
text's Russian prose reached `gt/ocr/` on the reading instead, by the editor's ruling of
2026-11-07 ("normal prosaic text in tier-2 languages without interspersed native forms can
stand on your reading"); the pages finished under it are confirmed text and stay so.

## Counterparts in *The Chukchee*

**Built:** the table (`config/counterpart.json`), the match
(`harness/counterpart.py`), the reader's verb (`reading counterpart`, logged per
page), the flag and context in `reading edit`, and the link (the dictionary's `same_as`).

The 1900 *Materials* and *The Chukchee* are one author's transcriptions, set from
the same field notes, so a native word in one is very often in the other:
`ва́ырђын` is *vaˊɪrg̣ɪn*, `та́н̀ӈыт` is *taˊn˙ñɪt*, `Ку́ркыl` is *Kuˊrkɪl*. A reading
of the 1900 pilot batch (1-026 to 1-030) found a ratified *Chukchee* form for
most of its native forms. Because one person made both, the correspondence can be
expected to be regular, and where a pair disagrees (`кама́к` against *kaˊmak*), a
misreading is the likelier cause.

What the link is for: the edition shows each inlined Materials term in Bogoras's
own Americanist spelling, and the *Chukchee* card behind it brings its English
gloss, its pronunciation and its pages, so the Russian book's terms gain a
translation and both books' attestations without anyone retyping them.

**A correspondence table**, in the text's config, maps a Materials sequence to
the Americanist sequences it stands for, each pair with its attestation: в *v*,
ы *ɪ*, ӈ *ñ*, ӄ *q*, ө *ɵ*, ł *ʟ*, the acute *ˊ*, and ђ *g̣*. The grave is two
marks (`keying.json`, `inventory.̀`): on a vowel it is secondary stress in a
compound, which *The Chukchee* writes *ˊ* like the primary (`Аӈа̀ӈ-ва́ырђын`,
*añaˊñ-vaˊɪrg̣ɪn*; the editor, 2026-11-16), so it maps to *ˊ*. On a consonant it
stands where *The Chukchee* sometimes writes its palatalization dot (`та́н̀ӈыт`,
*taˊn˙ñɪt*), but it is printed inconsistently (`Эlэ́нд̀і` in the introduction,
`Эlэ́нді` six times in the tale and in *The Chukchee*), so it maps to *˙* and a
disagreement on it is near, never more. It is a
table and not a transliteration function because some pairs are one to many: э
is *e* in `Кэ́lэт` (*Keˊlet*) and *ê* elsewhere; є is *ᴇ* in `Кэ́lє` (*Keˊlᴇ*); ђ
is *g̣* in `рђ` (*rg̣*) and stands where *The Chukchee* has *h* in three forms
three readers keyed independently (`еlђ` *êlh*, `кајтака́lђын` *Kaitakaˊlhɪn*,
`Мээ́мђына` *Meeˊmhɪn*). The editor's reading (2026-11-16, not a ruling): one
Materials letter where the Jesup notation tells a continuum or positional
allophones apart, which the 1900 print's paring-down of the 1899 key makes
likely. So ђ maps to both, and the match tries each. That the three are ђ in the
print and not a misread `һ` is still the scan's to say.

**The obscure vowels are a near miss, never an exact match.** The key's *ᴀ ᴇ ɪ*
are "obscure vowels (short)" (keying_spec §2), and *ɪ* is usually `ы` in the
Materials (`пы́ӈыlте`, *pɪˊñɪltê*). But `та́н̀ӈен wе́т̀һаw` is *Taˊn˙ñɪn-wêˊthaw*, `е`
for *ɪ* in an ending, where a vowel each book wrote its own way and an ending
that differs (vowel harmony, a compound against two words) are both open. So an
obscure vowel matches any vowel as a near miss (≠, look), and the editor decides
with both books' lines in view.

**A short element is matched only as the editor lists it.** A compound's part
needs four letters to be tried (`counterpart.MIN_LETTERS`), since three match
nearly anything, and that skipped exactly the short, productive elements: `ӄор`
"reindeer" in `ӄор-емте́` (*qor-êmtêˊ-qaˊa-raˊmkɪt*), `lые` "true, genuine" in
`lые-та́н̀ӈыт` (*Lɪˊê-taˊn˙ñɪt*). The table's `elements` lists them, each with the
editor's gloss and its ruling. A listed element is tried at any length, matches
with its marks set aside and so near at best, and its gloss is shown with every
form that holds it (`reading counterpart` `gloss`, the review page's context
line). The list grows only by a gloss the editor gives; no element is inferred.

**What this witness is.** Unlike the two text-layer copies, which one engine read,
*The Chukchee* is independent where reading goes wrong: another print, another
notation, other compositors, and a human's ratified keying. What it shares is
the author and his notes, so it witnesses against a misreading of the scan and
not against Bogoras's own hearing, which both books inherit. A pilot-batch check
(2026-11-16, a crude skeleton match, not this design) found a counterpart for 42
of the Materials' 69 ratified forms, 35 whole and 7 as part of a compound; three
of the batch's corrections were disagreements with one (`wét̀haw`, the stress of
`кама́к` against *kaˊmak*, the grave of `Эlэ́нд̀і` against *Eleˊndi*).

So it does three things and never a fourth. A disagreement beyond the table is a
**flag** on the line, as a near miss against a ratified Materials form is. Its
line is **context** beside the reading in review. A confirmed **link** carries the
gloss and the pages into the edition. It is **never a source**: a counterpart may
send the editor back to the scan, but a reading corrected to match it is a glyph
inferred from another corpus, which the firewall forbids, and agreement raises no
rank.

**Candidates are rule output.** A native form is expanded through the table and
matched against *The Chukchee*'s ratified index, exactly or by the lookup's near
miss. A candidate is `#mz`, re-derived on every run and stored nowhere. It is
shown in `reading edit` beside the reading, with the other text's line, and a
disagreement (≈) is a flag. It is never a key and never enters a proposal.

**A reader may see it before keying, recorded** (the editor, 2026-11-16): the
English line is the best context a `semantic` note can have. `reading counterpart`
appends what it showed to `review/PP-NNN/counterparts.jsonl`, written by the verb
and never by the reader, and `reading edit` marks each form whose counterpart that
page's reader saw ("reader saw it"). Its agreement is then no check, since a
reading made with the other spelling in view agrees by construction: two
witnesses collapsed into one, and the page says so. The reader's contract keeps
the scan as the source and forbids respelling a form to match.

**The dictionary links the two** (the editor, 2026-12-27): a *Materials* row's `same_as`
names *The Chukchee*'s word, judged by what the two mean, and brings its meaning; the
*Chukchee* card derives the inverse. The English sets a link **confirmed** where the editor
has approved its row, as `та́ньга` is *Taˊn˙ñɪt*, a Russianization no pair derives, and
*linked*, at `#llm`, where nobody has. Both go ahead of every rule-made reading. A spelling
names only its word, so it is linked as that is (`stores.linked`): `кэ́lэ` is `Кэ́lє`, *keˊlᴇ*.

**The English shows every form's counterpart, by rule** (the editor,
2026-12-23). After a Chukchi form's first occurrence on a page, the English
sets its spelling in *The Chukchee*'s notation (`counterpart.reading`),
titled as rule output and linked to that text's card where it has one:

- **attested**, upright: *The Chukchee* prints the word as the table derives it.
  The link is the rule's, not yet the editor's;
- **uncertain**, `cf.`: the nearest form it prints, which differs, or of which
  this form is only a part (`ан̀а́ӈыlы-ва́ырђын`, cf. *vaˊɪrg̣ɪn*). Of several, the one on
  most pages; of those on as many, the one with fewest letters more or less than the word
  (`counterpart.match`), so `е́wђанте` is *êˊwg̣an* and not *oiwaˊčirg̣-êˊwg̣an*;
- **imputed**, `*` and italic: it prints none, and the spelling is the table's,
  each sequence by its first spelling, the ones it hedged named in the title.
  Bogoras never wrote it so. **None is shown** where a glyph falls through the
  table (a breve, `с̧`), as `harness/ipa.py` withholds an incomplete IPA.

All three are `#mz`, worked out from the table and *The Chukchee*'s ratified
index on every render and stored nowhere. The source is untouched, and the
printed form stays the word: the counterpart is apparatus beside it. Over the
translated pages (2026-12-23), 822 forms: 148 attested (378 occurrences), 245
uncertain (332), 407 imputed (497), 22 shown nothing (25). A running server
reads *The Chukchee*'s index once (`stores._counterparts_once`, for
`_known_once`'s reason), so a correction there shows after a restart.


## The dictionaries

**Built** (the editor, 2026-12-30: they are mature enough to corroborate the *Materials*' native
readings): `harness/dictionaries.py`, `config/dictionaries.json`, a column in `reading
counterpart`, and the list `issue queue ROUND dictionaries`.

Bogoraz's dictionary of 1937 and Moll and Inenlikej's of 1957 are a second witness beside *The
Chukchee*, and stand further off: other alphabets, and in 1957 another author, who went over the
words with Chukchi speakers. They also explain in Russian, as the *Materials* do, so a match can be
judged on its letters and its meaning apart.

Measured on 2026-12-30 over the 1,713 single Chukchi words: 452 are in a dictionary consonant for
consonant, and half of those share a word of the Russian too, a floor, since the two gloss in
different words. 57 differ by one consonant and no more. The rest are in neither, or differ by more.

**What is compared.** The consonants. The 1900 print writes its short vowels every way, so any
vowel matches any other, and the last letter is an ending's. One consonant that differs is asked
about where the meanings share a word, or where the two letters are a tail apart in the print, ӄ
and к, ӈ and н, whether or not the meanings can be compared.

**What it may do** is what a counterpart may: send somebody to the scan. It supplies no letter and
raises no rank. 1900 is thirty and fifty years older than its witnesses, and most of what differs
is how Bogoras then heard the word. A word the scan bears out goes into `rulings/as_printed`, and
is not asked about again.

**The table is not in git** (`scratch/chukchi/unified/`, plektron-nby), so a clone has no such
witness: the list refuses and says why, and the column is blank. The 1900 *Materials* stay out of
that table (the editor, 2026-12-30), which keeps the witness from being made of what it judges.

## Citations between texts

*The Chukchee* cites the 1900 *Materials* 85 times, 82 of them as
`Bogoras, Chukchee Materials, p. N`, and names six of its tales. Both are
editions here, so each citation can land where it points (`harness/intertext.py`).

- **The source card says which text it is**: `source:bogoras-1900` carries
  `link: text:bogoras-materials`. Nothing infers it from a title.
- **A tale's card names its entry**, `text:bogoras-materials/n134`, each with two
  witnesses (2026-12-01): its title, and either a page *The Chukchee* cites
  inside that tale (Warts p. 222 in No. 82; Transformed p. 241 in No. 88) or the
  same episode in both books (the Happy Suitor's pasture arrow in No. 93, the
  Scabby Shaman's soul bound in iron in No. 78).
- **A page citation is linked by rule**, `#mz`, at render time: `p. N` after a
  text-linked source goes to the run and folio anchor the Materials' own locator
  gives. A folio it cannot place stays print: 72 linked and 8 not on
  2026-12-01, the 8 all on leaves not yet keyed. The page may also stand in
  parentheses after the title, `my “Chukchee Materials” (p. 60)` (3-036, the
  autobiography that is No. 10) and `(p. 52)` (1-068), and is linked the same
  way. `Ibid.` and a plate are left as print.

**A paragraph leads to where another book explains it** by a row of `rulings/see_also`
(`ruling see`): a line below it, `* See The Chukchee, Chapter XXI, section “Eskimo Wars”,
p. 656 ↗`. The row names a section by its Contents id or a page by its scan, and the line's
words are read off the other book when the page is drawn.

## Zoning by rule, off the text layer

The editor's call (2026-11-07): the 1900 book is set formulaically enough that
its zones can be derived from `mz/ocr/` (the text layer's rows, `lines import`)
and the scan, so no segmenter is trained on it and none is keyed from scratch.
**`harness zones propose`** is that derivation (`harness/zones_rule.py`). It is
a **rule**, so its output goes to `mz/zones/`, `#mz`, with `kind: rule` and
every threshold it used in its provenance, and it reaches `gt/zones/` only
through `zones edit`, where the editor ratifies or corrects each page. Reviewed by agents it goes
into `llm/zones/` (`zones accept`), and the pages stand on that at `#llm` until then. The
thresholds are this book's, in its `config/zones.json` `text_rule` block, each
beside what it was measured on: `lines list` over all 451 text pages, the rule's
own report, and six pages read band by band (`1-021`, `1-022`, `1-100`,
`1-177`, `1-200`, `1-205`).

What the rows show (600 dpi), and what the rule does with it:

- **Two column measures.** The column is ~2980–2995 px wide on every full row,
  and its left edge moves with the scan. Zones span the ink-anchored window
  `zones check` holds them to; the indent, centring, a margin number and the
  gutter search are read against the rows' own column, the median left edge of
  the full rows. **The rows sit on the ink** (row edge against ink, median +1 px
  left and −2 px right over 450 pages), so the type's width (`measure`) and a
  zone's (`window`, the ink's span plus air) are two numbers here, where *The
  Chukchee*'s line boxes, carrying their own air, made them one. The 33–38 px
  this passage once called a font-metric offset was the window's own pad, *The
  Chukchee*'s 17 doubled: every window sat 34 px left of the type and cut its line
  ends, until the editor saw it (2026-11-15). The pad is now 12 px and the window
  3035, from the anchor's measured spans.
- **A line, not a row, is the unit.** The layer can leave two rows on one
  printed line (the head's `В.`, set in another size; a broken row), and rows
  whose centres coincide are one line. Neighbouring full lines overlap often and
  harmlessly: a quote mark or an accent makes a box ~150 px tall against ~100,
  and 852 adjacent pairs overlap by more than 16 px. So overlap refuses nothing,
  and where two bands' lines overlap they meet at the midpoint.
- **A speck** (a row with no letter or digit: `/`, `.`, `-`) is left unzoned, so
  it cuts no gap.
- **The running head** is the first line when it starts above y = 700 (449 of
  451 pages); the chapter openers have none.
- **A paragraph's first line** is indented ~210 px. The line before one is often
  short, but a full line can end a paragraph too, so only the indent is evidence.
- **A heading** is a short line centred in the column (`7.`, `Бумнін ваырӄын.`,
  `Примѣчанія къ №43.`, all within 20 px of centre). No gap is required: `44.`
  sits 86 px over its title.
- **A gap of 80 px or more ends a band.** It is the break that nothing else
  marks: on a **Section I** page the Chukchi runs first, then its Russian
  translation full-width, each continuing from the page before, and the
  Russian often resumes unindented under a rule the layer does not read (87–300
  px). Leading within a stream reaches 61–63 px in the front matter and
  dialogue.
- **The footnotes** sit under the footnote rule: a short printed rule from the
  column's left edge, found as the longest horizontal ink run between two
  lines, centre to centre, breaks of up to 10 px bridged and the run at least
  `rule_fill_min` inked. Every one of the 188 blocks opening `N)` under a gap
  carries one, 513–999 px from within 213 px of the edge, and none of the six
  that are not footnotes does (the proverbs of `1-200`, the numbered texts of
  `1-201`, `1-202`). The block and everything below it is the apparatus: on
  `1-048` the two documents a footnote introduces are printed in it. **The rule
  is the only evidence** (2026-11-15): the block's first line is not read, since
  the layer misreads `1)` and `1-049`'s document opens with none, and a block
  with no rule over it is the reviewer's. The search runs between every two
  lines, not only in a gap, because the boxes' drift can close the white the
  rule sits in (`1-387`, 10 px), and the fill is what keeps the bridge from
  joining a long word in close bold type into a run of the same length
  (`1-179`).
- **A full-width rule** separates the Chukchi from its Russian on a Section I
  page (~2940–2985 px). A `MainZone-Continued` band under one is expected and
  raises no `continued` flag. It is searched between every two lines, over
  `stream_rule_band_px` rows at once with its own bridge, since on some scans it
  is skewed or broken once (`1-058`, `1-109`); a page can carry two (`1-200`).
- **The Chukchi stream is `DiscardZone`** (the editor, 2026-11-16: the Chukchi
  is not read). Not everything above a rule is Chukchi: a page that ends one
  text's Russian notes and opens the next sets the notes there too (`1-100`).
  So `chukchi_bands` walks up from each rule: past at most one Other band (the
  «Записано…» line; a second would be a parallel block's heading, `1-172`),
  then the run of body bands until one that is not. A one-off command, since removed, brought the
  same walk to the saved `gt/zones/`, 107 pages (2026-11-16); the
  parallel-column pages (`1-173`–`181`, `1-202`–`211`), whose Chukchi is one
  Other band, were left alone.
The editor's rulings on what each of this book's structures is zoned as — margin
line numbers, the *Примѣчанія* notes, parallel columns, foot matter — are
the text's `config/zoning.md`, their one home, since the review pass's prompt
carries that file whole. What the rule does to follow them:

- **Foot matter**: walking up from the last line, up to two lines that are a lone
  number or numeral, at most 200 px wide and inside the column.
- **Margin numbers**: a number leading a row that starts 40 px or more left of
  the column, or trailing one that ends as far right (`5 чашчушачһын…`, 60–104 px
  left; `… нумэкэт- 5`, a row 3102 px wide against the 2990 px measure, on a
  recto), or a row of its own outside the column (`15`, `1-177` l34). The line is
  measured as if the number were off it.
- **The notes**: the page is in them from a «Примѣчанія къ №» heading, or from
  its top when its first marker is an opener (a note carried over), until a
  heading that is not a notes heading. In them, only an opener or an indented
  fresh line starts a band. **The rule reads one page at a time**, so a page
  wholly inside one long note shows neither sign and falls to the indent rule.
- **Parallel columns**: the text layer reads each row across both columns
  (`1-177` l8: `Эпээ - цэмкын нумэкэткін, ъмыló Энээ-рэмкын нумэкэткін, ъмыó`), so
  the band is found by the gutter, a vertical white run through the band's middle
  on the scan, which the rows cannot show: three or more lines sharing one at
  least 60 px wide, with ink on both sides of it in each line, within 300 px of
  the column's centre. The parallel texts' gutters measure 63–113 px and sit
  within 18 px of centre (`1-172`–`181`, `1-202`–`211`), and the two-column billet
  on `1-048` at +216; the one river of word spaces that lines up over three lines
  (`1-351`) sits at +443. **Two lines are not enough**, so the oath's two-line
  tail on `1-205` is not found.

The text layer joins margin marks to rows: `1-100` l13 spans 4220 px from
x = −6 because a `}` in the margin opens it. A row that overhangs the column on
one side by more than 40 px, with a token of at most three characters at that
end, carries a margin mark, and is measured as if the mark were off it: 13 of
the 14 rows rule version 2 found too wide were one (`зо` for 30, `5.`, `-70`,
`/`, `}`, `L`, `T`, `•`). A line still wider than the column is reported and
left unzoned, and the band it falls in ends there; the one left is `1-088` l8,
whose number the layer fused into the word (`30јанөт`). It is not split by
guesswork.

**The review pass, between the rule and the editor.** The editor read the rule's
output on six pages and found it sound, with rough edges an agent could smooth.
An agent's edit is `#llm`, so it cannot live in `mz/`, which the next `propose
--force` regenerates: it lives in `review/PP-NNN/zones.json`, tracked, as edits
against the rule's numbered bands (relabel, merge, split at a line, absorb an
unzoned line), each with its reason, and naming the rule file's digest so it goes
stale visibly. `zones check` gates it; `zones edit` shows it applied in the
`llm` view, `zones accept` puts it in `llm/zones/`, which the page is built from meanwhile, and a
human save is what writes `gt/zones/`. The rule records
`flags`, its page-level reasons a band may be wrong (`unzoned`, `parallel`,
`continued`, `fallback`, `uncovered`), as hints in the reviewer's page block.

**Every page is reviewed, and the rule is measurement** (the editor, 2026-11-15).
The first batch dealt out the flagged pages and a sample of 20 unflagged ones,
and 4 of the 20 needed edits, so the flags could not stand in for a look. And a
rule extended to catch what reviewers corrected would be fitted to their edits,
after which its agreement with them is one witness counted twice. So `zones
queue --all` is every page, and the rule measures — rows, gaps, indents, centring,
gutters, printed rules — and reads no words: a Примѣчанія note's opener, a
footnote's `N)`, a colophon or a title are judged by the reviewer against
`config/zoning.md`. The agent reviewed the rule's
output, so its agreement is not a second witness. Dispatch is
`.claude/skills/review-zones/`, the contract `.claude/agents/zones-reviewer.md`.

**Two streams on one page, settled by the discard.** A page-top
`MainZone-Continued` could continue either stream while both were prose. With
the Chukchi a `DiscardZone`, `tei generate` writes a `<gap>` for it and the
page's first prose band is the Russian, which is what the page before's last
paragraph continues.

## Generating the TEI: the book's own conventions

`tei generate` was written against *The Chukchee*, and four of its rules took
that book's conventions for everyone's. Each is now the text's to declare, and
*The Chukchee* declares none, so it regenerates byte-identical but for the page's
`xml:lang` (all 717 pages, 2026-12-01).

- **The folio is on the head line**: first on a verso (`2 Г. БОГОРАЗЪ, I,1.`),
  last on a recto (`… ФОЛЬКЛОРА. 121`), in all 348 heads keyed by 2026-12-01.
  `config/zones.json` `generate.folio.running_title: "edge"` lets `refs._folio_in`
  take a bare numeral standing at either edge. A head with one at both edges
  answers nothing. **`QuireMarksZone` is the gathering signature here**, `I`, `II`,
  `III` eight leaves apart and `16` under folio 121, so `quire_marks: false` keeps
  it out of the folio search. The one keyed page whose head is absent, `1-021`,
  then has no folio. Its `I` equals the Введеніе's first folio only by
  coincidence.
- **A Cyrillic title joins its ToC entry.** `state._WORD_RE` reads Cyrillic as
  word letters, and nothing else new. `[^\W_]+` was tried and made *The
  Chukchee*'s stress mark `ˊ` (a modifier letter) part of a word, which cost five
  milestones. A title the compositor set over two lines arrives as two
  `MainZone-Other` bands, so the run of them is tried as one heading, and taken
  only if the ToC's title then accounts for all of it.
- **A heading keeps its keyed line where the ToC's title is a model's reading.**
  `toc.json` declares `source.resp.title: "#llm"`, so the milestone's `<label>`
  keeps the `#gt` line instead of standing in for it. A ToC with no declared rank
  is the editor's apparatus and replaces the line, as before.
- **Footnotes open `1)`**, by the editor's ruling (`footnote_paren_opener`). The
  prose's `языка¹)` is marked as the reference.
- **Margin line numbers become `<lb n>`**, taken out of the line before the
  hyphen join, which otherwise read `по-` + `5` as one word. Two witnesses: a
  multiple of five at the line's edge, and the box overhanging the column by
  `text_rule.number_pad`. A bare number inside the column is prose.
- **A numbered text opens on its number line where its title does not join.**
  The book sets each text's number alone (`4.`) above its Chukchi title, on the
  folio the ToC gives. That is two printed witnesses, so the milestone stands
  there, and only for an entry the title join left unfound. With it, 129 texts
  open where 38 did (2026-12-01).
- **The run is the numbered text.** `edition/runs.json` `chapter_level: 2`
  (`chapters.level`) derives one run per text, its notes included. A Section of
  up to 230 pages is no reading unit. In a run, each leaf's `<gap>` floats above
  the translation (`edition._is_float`) and is no flow element (`tei_html.
  _NOT_FLOW`), so the Russian joins across the page turn as one paragraph,
  English to English and source to source.
- **The attribution follows the translation.** A `«Записано отъ …»` line
  (`generate.attribution`) is printed at the foot of the Chukchi, above the rule.
  Where it closes the discarded stream it is held and set after the Russian below
  it on its leaf, as `<p rend="attribution">`. A run carries it on to where the
  text ends, before the next heading (`edition._place_attributions`). That covers
  the 11 of 41 whose Russian runs onto the next leaf. Section II's already follow
  their text: each is marked where the print sets it, as `<p rend="attribution
  in-place">`, and does not move (91 lines, 2026-12-23). Section III's
  «Разсказано …», «Отъ разныхъ лицъ.» and «То-же, что и предыдущая.» match no
  pattern, and are `rulings/band` rows.
- **The «Примѣчанія»** are `<note type="commentary">`, each with its opener as
  `<label>`, by two patterns in `generate.commentary`. The heading is a `<label
  type="notes">` in a `<p>`. A page file is div-less, and TEI has no mid-body
  `<head>`. Their heading's folio is checked against the ToC's `notes` folio.
  **A note the page turn cut** has no opener on its second page, so it is
  known by the Contents instead: where a page opens continued and its folio
  lies after an item's `notes` folio and up to the next item's first, its first
  block is the note's tail, set as a note and numbered as the last opener on the
  pages before numbers it (`generate._commentary_tail`). The seam's `@part` is
  on the note's `<ab>`, and the chapter view joins the two halves as one note.

## The English translation

The corpus header declares it: "an annotated digital edition, with a translation
into English", authored by this edition at `#llm`, licensed with the apparatus,
in `edition/translations/`. The editor reads neither Russian nor Chukchi, so a
human Save over it would be a stamp and not a check (`docs/decisions.md`,
"Russian prose is on English's tier"). **It stays `#llm` for good**, and every
page and run that sets English, and the text's index, carry the editor's
disclaimer, which is the Chukchi dictionaries' (2026-12-30): "This is a good-faith
attempt at AI transcription and translation, supervised by an individual with no
working knowledge of Russian or Chukchi. Do NOT cite this in serious academic work, and
consult the original scan if something looks doubtful!" It shows where a block says a
model made it (`translation.disclaimer_models`).

**A unit is a block, keyed by its source text.** Each `<p>`, `<note>` and smaller
piece a patch sets (a cell, a list item, a line of verse, a signature) of a page's
TEI with a letter left once its native forms are taken out is one unit,
filed under the digest of its letters **as printed** (`translation.key`: the block
without nested notes, labels and comments, NFD, spaces and hyphens left out). The
view finds the English by the same digest. A corrected `gt/ocr/` line, once the page
is regenerated, changes it, and the English made from the old words stops matching:
the block shows its Russian, marked untranslated, and `translation open` lists it,
with the old English kept beside it for whoever makes the new. **A translation can fail, but it cannot go stale in front of a reader.** Two
changes leave it up, because neither changes what the page prints: settling a
line-end hyphen, and an erratum. The text reads the correction; the reader of the
English is shown the misprint too, in the same lettered note, its marker at the end of
the paragraph (the editor, 2026-12-26).

**Native forms are the one thing the gate reads in the English.** Every form in
a unit's source (an inventory glyph as notation, or the page reader's `native`
list) must stand in its English verbatim, a form with a Russian ending after `’`
by its stem. An agent writes none: it is given each form as `{key}`, keeps it so, and
`translation put` sets the form. Respelling one would carry a model's spelling of a Tier-1 form into
the served edition. A gloss the Russian does not give is the contract's to
forbid, since no rule can see one.

**Labels are set by rule, from their numbers.** A commentary note's `21 (стр.
81).` renders as `21 (line 81).`, the notes heading as `Notes to No. 1`, and a
ToC heading from `title_en`. The printed source sits beside each behind the
toggle.

**The English is paragraphed where the print is not** (the editor, 2026-12-23).
Bogoras sets a whole tale as one block, and English set that way was hard to
read. A unit of prose may carry blank lines where the translator breaks it, and
the view sets each as a paragraph, the first keeping the printed block's indent
class. The source is untouched, so the digest and the toggle are too. The gate
holds a break to a block of prose and to the end of a sentence.

**The English carries the source's links; it is never matched itself** (the
editor, 2026-12-24). Each `<rs ref>` in a source block, and each `<name ref>` (a place, a
river), is a mention (`translation.mentions`), listed for whoever translates it, and the
English marks where each lands: `{{таньгинскій|the Taˊn˙ñɪn lad}}`, the printed words, then
the English. The view links the English words to the identity and rank the
source's span holds now (`Renderer._english_name`), so a link is found once, in
the Russian, by the rule, and a ruling on it reaches both languages at once.
**This replaced matching the English against the alias store**
(2026-12-23 to -24), which needed every romanized spelling as an alias as well
as a row in the romanization table, and agreed with the Russian only where the
translator's wording happened to hit one: "Tangi" linked, and "the Taˊn˙ñɪn lad"
did not. The table now says only how a word is spelled in English. **Keyed by the
printed words, not by position**, so a mention gained or lost elsewhere moves no
other marker. The gate fails a mention the English does not mark: an alias added
after the English was made leaves it behind its source, which is the point of the
check. `translation mark` places one without touching a word. Every other
check, and an editor's note's phrase, reads the English with its markers reduced
to their words (`translation.unmark`, `end_of`).

**English first, the source on a toggle.** The view sets each translated block's
English and hides its source as `.src` until the reader asks (`Аа`, stored like
the reader view). A block with no English is never hidden.

**Two passes, and the second is an edit** (the editor, 2026-12-28). The first
English followed the Russian's word order, which in Section I is the Chukchi's.
The `english-editor` works from the English, as an editor of an English book
would, and opens the source only for a sentence it cannot follow. It is not a
check of the translation: "the chance of the English being nonsense is
infinitesimal". A coordinator reads its tale beside the old wording and takes
back what alters the story. Each block says who did which: `by`, `edited`,
`review`, a block's own and not a page's, since one is redone without the rest.

**What holds for one book is not in the agents.** They are any text's. How this
one sounds, spells names and refers is `config/translating.md`, and how a word
that comes back is put is a row of the dictionary (`harness/english_words.py`),
handed out with the batches whose Russian has the word, in any ending. Such a row
is of the text's own prose: no language is ruled for it, and it links nothing.
The agents never open *The Chukchee*; whoever coordinates puts its word for a
thing in the row.

**The batch is a tale**, with its title and its footnotes
(`harness/english_rounds.py`). Cut mid-text, one story goes to two translators,
who render its terms and its voice two ways. A long one is parted only at a
numeral the print sets.

`harness/english.py` is the one writer. It judges a block by itself, so one
refused holds up no other, and nobody but the editor rewords what the editor
worded: where such a block's source is corrected, the new English shows, and the
editor's is kept for `translation open --kind yours`. The agents' contracts are
`.claude/agents/translator.md` and `.claude/agents/english-editor.md`, dispatch
`.claude/skills/translate/`.

## Waits on the editor

- **The 1900 notation key: found in the 1899 «Образцы», not yet reconciled with
  the reading.** The 1900 book prints no key. Its introduction (1-023, p. III)
  says only that the transcription "was changed and simplified on Academician
  Salemann's instructions". Bogoras's 1899 «Образцы матеріаловъ…» (*Извѣстія ИАН*
  X, 3, pp. 269–318; mathnet.ru im4641) opens with one: §§ 1–10, «Предварительныя
  замѣчанія о фонетикѣ», pp. 270–275. The PDF, its page images and a transcription
  of the key (#llm, by page) are in `scratch/chukchi/` (`bogoraz-1899-*`,
  `obraztsy-1899/`), which is untracked.
  - It is the same author's key to the same notation, but another publication:
    evidence about the 1900 book, not the book's own apparatus.
  - **The 1900 text tends to pare down distinctions the key draws** (the
    editor, 2026-11-07). So a letter the key lists is not presumed in the
    1900 print. Each one is reconciled against the scan as pages are read, and
    the keying rules change only on that reading.
  - The questions it raises:
    - `ҕ` and `ђ` are two letters in the key, and the OCR reads both as `ђ`.
    - The key says Chukchi has no hard л, so any `л` in a native form may be `l`.
    - The grave marks secondary stress on a vowel and softness on a consonant.
    - `ł` is t + l and `ď` is dl, values found after the editor chose `ł` and `ð`.
    - The key lists letters the 1900 rules lack: `к̧`/`wк̧`, `h̦`, nasal
      `w̰` and `ы̨`, and the marks `^ ˘ ¯`. Its `р̌` is printed and licensed
      (the editor, 2026-11-17, `mark_license`).
    - The hooked `є` may be §8's nasal hook.
  - Book-internal evidence binds meanwhile: 1-098 l46 calls the acute stress;
    1-175 l29 names `с̧` beside ч.
- **The letters still unruled.** The editor classified the text's letters off the
  scan on 2026-11-07. The rulings and their evidence are in the 1900
  `config/keying.json`.
  - Folds: hooked `К` is `ӄ`, hooked `Н` is `ӈ`, the layer's `ә` is a printed `э`,
    the palochka is the tall `l`, the forked `d` is keyed `ð` (its sound unknown),
    and `ä` is Cyrillic `ӓ`.
  - Letters of the notation: `ђ` (the `ҕ`-like letter is `ђ` too), `һ`, `ѵ`, `с̧`,
    `ł` (the barred `l`, Polish for its sound) and the grave.
  - Ignored (2026-11-16): a hook below `є` or `һ`, printed inconsistently and
    with no discernible phonetic or semantic content; the layer's `ę` folds to
    `є`. The "barred `т`" was the barred `l`, which
    the layer reads as plain `т` (`єта́` for `єłа́`, 1-102 l4). A real `т` is
    printed in the same word elsewhere, so no fold can separate them. None needs to be ruled before
    review: `prose_alphabet` (below) sends every form carrying one to it.
  - The tall `l` has no codepoint of its own in the layer, which reads it as `l`,
    `л`, `һ` or `I` as well as the palochka. Only the palochka is folded, since
    Russian prose sets the other three legitimately.

## Rules that are switches, not glyphs

Three tables hold rules rather than characters. **`detectors`** names the checks a
notation runs, from the closed set `keying.DETECTORS`: word-medial `[AEIL]`,
dot-above-g, the bare-g suffix and the straight apostrophe as a mistyped stress
are each one notation's facts, so a book that prints none of them deletes the
switch. `apostrophe_hiatus` is the other way about: a book whose key gives `'` to a pause
between two vowels (the *Mythology*) switches it on, and the mark is licensed there alone. **`tier2_scripts`** names scripts no token of which is Tier-1: *The
Chukchee*'s Russian is Tier-2 prose, so `Cyrl` is there in the workspace, and the
1900 book, which prints its Chukchi in Cyrillic, deletes it. **`prose_alphabet`**
names a script's prose letters; in a token of that script any other letter or
mark is notation, or an error — an exclusion list, so a glyph nobody listed is a
loud question. The 1900 text declares the pre-1918 Russian alphabet, leaving out
`ѵ` (a letter of its native forms) on purpose. Every Tier-1 selection —
`bears_inventory`, `detect_all`'s inventory arm, the native-corpus prior, the
batch, the generator's handles — reads the result, so they still agree.

The 1900 text's rulings, each with its leaf in `_why`: `ө` unflagged in the four
trap tables; the curly `’` it prints between a native stem and a Russian ending
(`Ајңаѝва́т’омъ`, 1-022) is no trap, and a straight `'` is a slip for it; the acute
and grave are notation; all four detectors are off.

**`folds`** maps what an OCR emits for a sort to what the editor identified it
as. Each side is a letter, or a letter and its marks, in NFD, so `ď` (d + U+030C)
folds to one `ð`. The 1900 text's, each with its capital: `қ`→`ӄ`, `ң`→`ӈ`,
`ә`→`э`, the palochka `ӏ`→`l`, `ď`→`ð`, `ę`→`є` and Latin `ä`→Cyrillic `ӓ`. Two more fold by
context: `script_folds` turns a Latin letter inside a Cyrillic word into the Cyrillic one of its
shape, all but `l` and `w`, and `numeral_folds` sets the `І` and `Х` of a Roman numeral in Latin. `part_initial` names a letter
a native word has only at its start or after a hyphen (ъ); `tei validate` lists one standing
anywhere else, unless it is the print's in a corrected misprint.
Each fold is an identity, so only the editor's ruling may add one. It takes the longest key
first, and it never chains or lands on a lookalike trap. It is applied wherever text enters
a store: `lines import` (and its producer records the folds), `reading witness` for
both copies, and `corpus normalize`, which reports an unwritten fold as blocking
and writes it under `--commit`. Normalize never folds `config/`, whose rulings
name the codepoints they fold.
