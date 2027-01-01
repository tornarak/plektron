# *The Koryak* (Jochelson, 1905–1908)

For the next session: what this book is, what has been done to it, and what the editor owes.
How far each page has got is `harness corpus state --all --tally --root jesup/jochelson-koryak`.

## The book

- Jesup Expedition VI, which is the Memoirs' Volume X. Part I, *Religion and Myths* (1905), is
  430 leaves; Part II, *Material Culture and Social Organization*, is 514. The pages run through
  both, 1 to 842, and Part II opens on [383].
- **From the AMNH's own PDFs** (`scratch/amnh/M10Pt01.pdf`, `M10Pt02.pdf`, checked against the
  museum's md5s), not the copies in the editor's library: the DjVu there of Part II is a conversion
  at 300 dpi with photographs at 100, where the original has 600 and 400.
- **Two resolutions.** Part I was scanned at 300 dpi and Part II at 600. The book is at 600, and
  Part I's pixels are each shown as a 2×2 block (`scan_dpi`; `docs/multitext.md`, "Resolution"). So
  a 2x zoom of Part I shows what 1x would at its own size.
- **The front matter is all in Part I**, for both parts: the Contents from 1-007, then the list of
  illustrations, the Authorities Quoted (pp. 3–11) and the alphabet, 1-030 (p. 12).
- **The letters are *The Chukchee*'s** (the editor, 2026-12-31): 1-030 prints that book's p. 10 key
  again, row for row, and is ruled as there but for one mark. The spirant of `bʻ pʻ dʻ tʻ gʻ kʻ` is the
  turned comma `ʻ` (U+02BB), a letter, as in *The Eskimo of Siberia*, for distinctness; a typed `‘` is
  a slip for it. The raised e of `ᵉi` failed to print in its own row and stands in the gloss, `ᵉiᵋ`.
- **Tale 79 is `Loˊčex`**: the Contents' caron is abraded and looks like an acute (the editor).
- **Chapters start again at I in Part II**, so a chapter's number alone names two (`bd`: "A book
  whose chapters start again in each part").
- **Incantations** are glossed: an English word under each Koryak one, then a free translation
  (1-084 to 1-088, of which 1-086 was looked at closely).
- Tables (2-010, 2-012, 2-073, 2-441); text set round a figure (2-087).
- **The back of Part II**: 2-485, "List of Koryak and Allied Names", with Chukchee and Kamchadal
  names in parentheses, and from 2-489 the index, to 2-514. Both are in two columns.
- 1-429 is a folding map, a picture of a whole leaf.

## Stages

- **Scans**, 2026-12-31: 944 leaves, none refused; 219 have photographs on them, and 1-001 and
  1-429 are pictures only. 29 leaves were compared with `pdfimages`' own decoding of the PDFs: the
  25 without a photograph are the same in every pixel, and four with one were looked at instead.
  Contact sheets of 1-001 to 1-108, 2-001 to 2-108 and 2-433 to 2-514 were looked at; the rest were not.

- **Leaves**, 2026-12-31: the 234 with a picture, or tried in the pilot, read by one agent each and
  accepted; not read twice. Several pages are one grey image, type and all (1-051, 1-055, 1-058
  and others): the machine's box there is the whole page, and every reader turned it down.
  - The PDF places a picture on every leaf that has one but 2-150, 2-365, 2-394, 2-395 and 2-396,
    drawn in the type layer; and misses Figs. 198 and 200, beside others on 2-345 and 2-349.
  - All 251 figures of the book's list have a caption on a page and none is invented; 40 plates.
  - Looked at beside the scan: the 37 leaves where a reader drew a box, 12 others, and 17 captions
    with type close by. Four were wrong and read again (1-055, 1-077, 2-227, 2-266).
  - **The other 710 have no picture**, and nobody need rule on it: the PDF places none, and the 667 with
    print were looked over on contact sheets. `leaf queue --all` lets those through whose marks are
    no taller than type; ten it kept back have no picture either (the
    editor): table and column lines (2-168, 2-441, 2-485 to 2-488), a brace (2-425), a scratch on the
    paper (1-227, 1-228) and a blot (2-446).
  - **Kinds**, by the editor on the sheet, every page: 44 plates, 46 blanks, 4 covers, the map, and as
    apparatus the front lists, the alphabet and the index (2-489 to 2-514). The place-name note
    (1-427) and the list of Koryak names (2-485 to 2-488) are text.
- **Apparatus**, 2026-12-31: each list read by two agents and in its store, a
  model's. Contents (1-007 to
  1-013), 328 entries, the same in both; two leaves read against the scan. Illustrations (1-014 to
  1-017), 287, the same in both. Works cited (1-021 to 1-029), 95, four small differences. Letters
  (1-030), 64, ruled and in force.

- **Museum numbers** are kept (the editor), in `llm/fig/_catalogue.json`, 2026-12-31: 349, each read
  twice. The two agreed on 2,027 digits of 2,093, one declined 61, and they differ on five. Whole:
  269 of Part II's 272, and 33 of Part I's 77, which was scanned at 300 dpi.

- **A sample of 103 pages, to train on**, 2026-12-31, chosen to be unlike each other (tales, glossed
  text, tables, lists, text round figures, openings of chapters). The rest wait for the models made from it.
  - **Lines and zones by machine**, with *The Chukchee*'s two models. The column is 3,490 dots of ink;
    `lines.join_rows` is on for the nine glossed pages alone. Four workers at once run out of video
    memory at this resolution: `--jobs 2`.
  - **Zone review**: every page by an agent, 51 of them changed, and all of those but 1-019 looked at as
    reviewed. Tables were the work (2-012, 2-168, 2-441). Two pages were put back, where text below a
    figure had been joined to the band above it. Five were reviewed again by an agent told nothing,
    and none came out different. 102 are in `llm/zones/`. 1-019 is held: the foot of its large title
    is outside the band, and only `zones edit` can stretch one.
  - **Zone training set**: `train assemble zones --also bogoras-chukchee=0.5 --unreviewed`, 362 pages (77
    of this book) and 25 of this book held out. **Trained and installed for this book alone**,
  2026-12-31, `models/zones-seg/`. On the 25 pages it finds 98.8% of the zones where *The Chukchee*'s model
  finds 95.6, at a precision of 96.8 for 93.7; what it gained is `MainZone-Other`, 24 of 24 for 19. Those pages
  were zoned by correcting the old model's bands, which favours the old. On *The Chukchee*'s 138 held-out pages it finds
  98.4% for 98.5, at a precision of 95.8 for 97.0, so that book keeps its own.
  It came out of kraken with its class names shuffled, and `train remap` put them back.
  - **The other 699 pages are zoned by it**, 2026-12-31, drafted by this book's own recognizer, and reviewed by
    DeepSeek (`deepseek-v4p1-flash-1214`), one page to a reviewer, in 25 minutes. Tried first on 30 pages Claude had reviewed, 18 of them
    ones it had changed: 22 came out the same. It changed 185 of the 699; every one was looked at, and 15 put right.
  - **What it says it saw is no evidence.** On 1-251, 2-456 and 2-483 it opened paragraphs at indents that are not
    there, twice "confirmed in zoom". So every line of the 699 pages was tested by its `hpos`: none set in is left
    unsplit, and no paragraph opens flush.
  - **44 pages were zoned twice**, blind to each other: every zone the same, and one line's box different on two
    (1-103, 2-121).
  - **`ʻ` is the one letter of this book that *The Chukchee*'s recognizer lacks.** In its drafts of the
    sample about a dozen native words have a mark after a consonant, and those looked at are stress.
  - **Read by DeepSeek**, 102 pages, 4,160 lines, in `llm/ocr/` as `deepseek-v4p1-flash-1214`: 32 at a time,
    97 pages in 33 minutes, none failed. Where it and the draft differ, or it had a doubt, a Claude reader
    who saw only the word was asked (434 places), and two of the three decided: DeepSeek 292 times,
    the draft 28. The rest were cut one word off in the wide rows of gloss, or are settled by a rule,
    or were looked at on the scan.
  - **Where the two agree they can share a mistake**, since DeepSeek starts from the draft: three native
    words of 1-088 were wrong in both. So every native word not yet read blind was, but for forms on
    four lines or more: 331 strips, 320 the same, and two corrections.
  - **It reports a `ʻ` it was told of.** It gave one in four words: two have apostrophes (`Edzilʼ`,
    `Tsʼetsʼāˊut`), one is Cyrillic (`Куˊтху`), and 1-317 is open (below).
  - Six tables were set beside the scan, every figure (2-009, 2-010, 2-012, 2-073, 2-168, 2-441): none wrong.
  - **Text training set**, for a model of every Jesup book: 15,000 lines, of which *The Chukchee* 10,407 (0.4
    of its pages), this book 3,349, *The Eskimo of Siberia* 1,168 without its rows of gloss. 21 pages of this book are
    held out (805 lines). `ʻ` stands in it 159 times, all in the *Eskimo*, and `ᴜ` 11.
  - **Trained and installed for this book alone**, 2026-12-31, `models/text-rec/`, from *The Chukchee*'s, 3½
    hours. Held-out characters right, the old model's in brackets: this book 99.83% (99.59), *The Eskimo of
    Siberia* 99.86 (97.91), *The Chukchee* 99.94 (99.96), which therefore keeps its own. It writes `ʻ`, wrongly
    in 2 of the *Eskimo*'s held-out ones, and puts none where none is printed. The held-out text of the first two is a
    model's reading, of this book one made from the old model's draft, so the gain here is if anything understated.

- **The rest, read by DeepSeek**, 2026-12-31, off the new recognizer's drafts, 48 at a time. The Fireworks account was
  suspended after 517 of the 699 pages ("monthly spending limit, or failure to pay past invoices").
  The other 185 were read the same evening, the account topped up (next).
  - **A reading that is there is not a reading that was made.** 19 pages cut off by the suspension held every line, since a
    reading starts from the draft; how each session ended told them apart. Three more held only the lines
    their reader had changed, which `reading accept` would have refused. All 22 are among the 185.
  - Where it and the draft differ, or it had a doubt, a Claude reader who saw only the word was asked (776
    places). Of 525 differences: DeepSeek 396, the draft 72. The other 57 were looked at on the scan.
  - **Specks and worn type are what it gets wrong**: it keys the mark (`diffičulty`, `intô`, `Ilad` for *Had*) or
    calls it the printer's misprint. Of 33 of its misprints looked at, 12 were damage.
  - **Page numbers** were set against the order of the leaves: five were wrong, and 2-161 read 513 for 515 in the draft and
    the reading both. So the figures of 1-168, 1-404 and 2-011 were read against the scan, and none was wrong.
  - **`lines.missing_print` does not see a lone `0` or a ditto mark.** 19 had no box on those three pages, and were
    added. Look at any table for them.
  - **Native words read by DeepSeek alone: 640 strips.** Of a sample of 184 read blind, spread over the book, 3 were
    wrong (1.6%), so about ten of the 640 are.
  - 2-485 to 2-488, the list of names, hold more pictures than one request to DeepSeek may; split them.

- **Layout ruled**, 2026-12-31, on the 615 pages in the text (rounds `koryak-layout-1` to `-2`): 15 Sonnet agents,
  every row read over beside its text. Nearly all are the "Told by ..." lines and the numbered heads of the tales.
  - **Tables and lists** are patches, read off the scan by `structure-patcher`: 40 or so, the longest the list of episodes
    (1-407 to 1-426). **Two agents called that list two things**, a list and plain paragraphs: for a run of pages
    that is one thing, settle the shape on two of them first, and show the rest the result.
  - **Agents who read for the layout find misreadings**, and were right in nearly all they reported: `Outkɪn-` for
    `Qutkɪn-`, *Chier's* for *Chief's*, a tale numbered II for 11. **The small italic pages are the worst read**: look
    at 1-407 to 1-426 again when proofreading. A raised dot after `k` (`Tsʼak˙`) was missed in five places of seven.
  - A batch of whole pages prints more than an agent is shown: deal such pages out seven to a round.
- **The words are ruled**, 2027-01-01, in `koryak-words-1`: 1,318 of them and 401 line-end hyphens, by 91 agents, every row read
  over. What went wrong is in the round (`ruling reconcile`). One word could not be ruled, having a stop
  caught in it (1-397; plektron-dko), and its page fails `tei validate` for it.
  - **`ʼ` (U+02BC) is a letter of this book**, as of Jesup Volume I: the curled comma of American names quoted from Boas and
    Petitot (`Tsʼak˙`, `Tsʼetsʼāˊut`, `Edzilʼ`), 20 places, on 1-400 to 1-424 and 2-097. Its key is `a_1` (the editor, 2027-01-01).
  - **Languages added for the peoples the book compares**, by the editor the same day: Tundra Yukaghir, Tlingit,
    Tsimshian, Tsetsaut, Chilcotin, Ainu, Buryat, Altai, Mongolian, Samoyedic, Eastern Canadian Inuktitut. What is
    still `und` is an American name whose people the book does not say, but for the Quinault `Hōhōkōs`, which has no code here.
  - **Ruled twice**: 67 words, by agents who saw nothing of the first rulings. 61 agree; the six that differ do so in what a word
    is filed under or linked to. The editor kept the first answer in five and took the second for `n˙aqu`, 2027-01-01.
  - **Five native words corrected by the editor** as the printer's slips, each against the book's own spelling elsewhere: on
    1-247, 1-253, 1-318, 1-378 and 2-426. `Koˊrak`, Jochelson's own proposal (2-024), is `und`.
  - **The list of names says which entries are Chukchee or Kamchadal by parentheses, and does not keep to it**: names of the
    Kamchadal tales (1-371 to 1-384) stand without. They are `itl`, as the tales are.
  - **A page reader's guess at the language was often wrong**, `krk` or `ckt` where the page says *Koryak*.
  - **122 ruled words still show as open**, where the reader's note says the same in other words (plektron-zcm). All were
    set beside their rulings, and none wants a change.
- **The editor went through the reading questions**, 2027-01-01, 108 of them, nearly all misprints. Seven were the reader's: a
  speck taken for a full stop, a comma or a hyphen, now out of the text. Four doubts about native words (1-103, 1-175,
  1-206, 1-342) had a second reading of other words than the ones asked about, and were no doubts.
- **`ĭ` is rare**: 180 of it against 1,197 `ɪ`, 173 of them in one name, `Kĭluˊ`. The rest begin a word, all with `tĭ-`
  (1-087, 1-088, 2-265).
- **Every picture has its number.** Five captions print *Fig* with no full stop or a comma (2-187, 2-223, 2-247, 2-392), and are
  corrected; the bracelet on 1-063 and the comb on 1-139 are given theirs by the `figure_number` rulings.
- **References link**, 2027-01-01: 22 patterns and 17 exceptions. *See Chapter V* leads to the chapter of its own part. Of 301
  page references 295 resolve; the other six cite pp. 106 and 107, which no leaf is known to be.

- **The last 185 pages**, 2026-12-31: 181 by DeepSeek in 38 minutes, and by Claude 2-379, 1-019 and the list of names (2-485
  to 2-488). **All 802 pages of text are in.** 195 places asked of nine blind readers; of 139 differences DeepSeek was
  right in 71, the draft in 32, one was made up of both, and 35 were looked at on the scan, 24 of them museum numbers.
  - **Again one page held only the lines its reader had changed**, 2-379, 4 of 44, and `reading check` passed it: count a
    reading's lines against the page's boxes before taking it.
  - **Cost**, by DeepSeek's own count and Fireworks' prices: zones 0.4 cents a page, reading 3, of pages nearly all
    English 1.5. Some 1,000 million tokens and $30 for the whole book, trials and The Eskimo of Siberia's pages in it.
  - **Museum numbers in the running text**, 27 in Part II, are plain at 600 dpi and are keyed as printed (the editor).
  - **The list of names is a second printing of every name.** Of 351 with marks 242 are spelled so throughout. 79 places
    where the text has another spelling once or twice, and the list's 36 found nowhere else, were set beside the
    scan: 3 had lost a dot under a letter (1-255 twice, 1-265); the others the book does spell two ways.
  - 2-305 prints a note `¹` twice; its second, *See Steller*, answers the `³` at the head of 2-306, which now leads to that
    page's own third note.
- **The glossed songs are set word by word** (12 blocks on nine pages), by the rule made for *The Eskimo of Siberia*:
  `interlinear` in `project.json`, which names the nine: on the list of names the rule took an English line for the
  gloss of the name above it. It also joined four words broken at a row's end that had run into their gloss.
- **The layout is ruled for the whole book**, the last pages in `koryak-layout-3`. The list of names and the lists of 2-395
  and 2-396 were cut into entries by rule, off each line's place in its column, and looked over.
- **Fourteen pages had lost their number**: title and number one line (`62 JOCHELSON, THE KORYAK.`). `generate.folio` in
  `config/zones.json` reads it there now. 1-427 prints none.
- **A note with no mark at its foot has lost it to wear** (2-015, 2-352, 2-414: one mark in the text, one note): it is keyed
  with its `¹` (the editor, 2026-12-31).
- **`Ɵ` is a letter of this book**, the capital of `ɵ` (1-285, 2-487); the small capital N that ends `Kičhɪn` on 2-228 is the
  printer's slip, keyed `n` (the editor, 2026-12-31).
- **Cover**, the editor's choice, 2026-12-31: Plate XII, Fig. 1, the village guardian among sacrificed antlers (1-137).
- **The contents page**, 2026-12-31: the two parts were stored as entries over the chapters, so no chapter was
  found and the page listed bare numbers. Chapters are level 1 now and say their `part`, whose titles are in
  `tei/corpus-header.xml`. Their numbers begin again in Part II (`docs/edition.md`). The List of Episodes, the
  note on the map's names, the map, the list of names and the Index are `text_runs`. The numbers printed on the
  front matter and the Index are in `llm/zones/_folios.json`, read off the leaves.

## Waiting on the editor

- **The list of names (2-485 on) is a second witness for every native name**, with its pages. (1-317 `Attaˊgen`: the
  mark after the g is a speck, and `ă` is allowed in Steller's `Nāmălăn`, 2-025: the editor, 2026-12-31.)
- **2-394, line 3**: a drawn sign for a hundred rubles, a circle with eight spokes, keyed `⊛` for now.
- **Conventions marked "proposed"** in `config/zoning.md`.

- The bibliography in `tei/corpus-header.xml` is a model's reading of 1-001, 1-003, 2-001 and 2-514.
