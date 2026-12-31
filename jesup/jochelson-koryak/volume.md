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
    of this book) and 25 of this book held out. Not trained yet.
  - **`ʻ` is the one letter of this book that *The Chukchee*'s recognizer lacks.** In its drafts of the
    sample about a dozen native words have a mark after a consonant, and those looked at are stress.

## Waiting on the editor

- The bibliography in `tei/corpus-header.xml` is a model's reading of 1-001, 1-003, 2-001 and 2-514.
- `native_langs` in `project.json` is a guess from which peoples the book names, not yet from its
  words: Koryak, Chukchi, Itelmen, Kerek, Yukaghir, Even, Evenki, Sakha, Yupik, Nivkh.
