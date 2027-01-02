# *The Jesup North Pacific Expedition*, Volume I (Boas, ed., 1898–1900)

For the next session: what this book is, what has been done to it, and what the editor owes.
How far each page has got is `harness corpus state --all --tally --root jesup/boas-jesup-i`.

## The book

- Memoirs of the American Museum, Volume II. Six parts by four authors, each issued on its own and
  paged as one volume, 1 to 454. **One book of six parts** (the editor, 2027-01-01), since the lists
  below are the whole volume's.

  | part | scans | what | by | cover |
  |---|---|---|---|---|
  | 1 | 62 | Facial Paintings of the Indians of Northern British Columbia | Boas | June 16, 1898 |
  | 2 | 132 | The Mythology of the Bella Coola Indians | Boas | November, 1898 |
  | 3 | 44 | Archæology of Lytton | Smith | May 25, 1899 |
  | 4 | 254 | The Thompson Indians of British Columbia | Teit | April, 1900 |
  | 5 | 26 | Basketry Designs of the Salish Indians | Farrand | 1900 |
  | 6 | 66 | Archæology of the Thompson River Region | Smith | May, 1900 |

- The PDFs are the editor's copies in the editor's library, linked as `scratch/amnh/M02Pt01.pdf` to
  `M02Pt06.pdf`. They are made as the AMNH's own are (`Apex PDFWriter`, type at 600 dpi, photographs
  at 400), but were not checked against the museum's md5s: its catalogue was not answering on
  2027-01-01. Its item addresses are wanted for `tei/corpus-header.xml` too.
- **Three Contents**: the volume's, 1-005, and those of two parts, 2-005 and 4-005 to 4-006. Parts I,
  III, V and VI have none. Chapters begin again at I in each part.
- **The list of illustrations** (1-007 to 1-010) is the volume's. So is **the index**, 6-055 to 6-066.
- **The key to the letters is printed twice**: 1-026 (p. 12, 1898) and 1-011, in the front matter of
  1900, whose sign for the laryngeal is cut differently. 1-011 also has the errata, for pp. 183 and 223.
- No list of works cited.
- Plates stand at the back of each part, each behind a leaf "PLATE I." and a leaf "EXPLANATION OF
  PLATE I.", which has a good deal of text and native names in Parts I and II.
- **Pages 391 and 392 are printed twice**: 4-233 and 4-234, the Thompson appendix, and 5-005 and 5-006,
  Farrand's opening. `apparatus runs` refuses two leaves of one number, and will want teaching.
- **Two leaves have a black blot over the text**, 6-009 and 6-010: a few words of each cannot be read.
- **Music**: a stave on 2-051, 2-062, 2-073 and 2-079, with the sung words under three of them.
- On about a dozen pages the scanner stored type and pictures as one grey image (4-043, 4-105, 6-021).
- The cover of Part V (5-001) is typewritten, so it is not the printed one.

## Stages

- **Scans**, 2027-01-01: 584 leaves, none refused. Seven are pictures of a whole leaf: the covers
  1-001, 3-001, 4-001, 5-001 and 6-001, and the backs 3-043 and 4-253.

- **Leaves**, 2027-01-01: the 230 with a picture, or a mark taller than type, read by 29 agents, sixteen at
  a time, in about ten minutes; 420 pictures, 401 captions.
  - Every one of the 381 figures in the book's list has a caption, and none was invented.
  - All 184 leaves with a picture were looked at with the boxes drawn on. Mended by hand: the staves of 2-073
    and 2-079, whose boxes took in the sung words, and the captions of 5-021 and 5-025.
  - The other 354 were looked over on contact sheets: none has a picture.
  - **Painted pages**: none of the 584 has lost ink outside its boxes, where a box was the reader's own (a
    machine's box that was kept was not measured); 16 of the grey pages were looked at, and are whole.
  - `leaf accept` paints one page after another, near two seconds each at this size; `views build
    w-figs-blotted` did all 584 in a minute.
- **Column** measured for `config/zones.json`, 2027-01-01: 3504 px in every part.
- **Apparatus**, 2027-01-01, each list read by two agents.
  - Contents, 124 entries, the same in both. A part's own Contents now goes under its heading in the
    volume's, and a part with no chapters is one itself (`harness/apparatus_read.py`, `_under_parts`). One
    entry has four pages (`pages`).
  - Illustrations, 295 entries, 381 figures and 26 plates, the same in both.
  - **Letters**, 57 (1-026), ruled by the editor and in force: the same in both readings but the dash that parts
    two vowels, which is the hyphen. Two marks are in no key: the slanting stroke is stress, `ˊ`; the curled
    comma inside a word (`mᴇntaʟtʼaˊts`, 2-009) is a letter of this book, `ʼ` (U+02BC), and a typed `’` is a slip
    for it. `ç`'s cedilla is typed `%`.
- **Second readings of leaves**, 2027-01-01: 82 by 11 agents. Of the 17 drawn at random 3 differ, and in all 82 only two
  differ in what the leaf is (3-043, 6-048).
- **Kinds**, by the editor, 2027-01-01: 46 empty leaves are blank; the 19 bare "PLATE I." leaves are apparatus, since covers
  break up the listing, and are passed over in the edition; 3-043, 1-004 and 1-013 are covers; 6-048 is a plate, and goes with Plate XXIV,
  which it explains. `apparatus runs` names the 19 as in no run until the plates are built.
- **The words sung under a stave are text**, and only the stave a picture (the editor, 2027-01-01).
- **Plates and their explanations** (the editor, 2027-01-01): each explanation is the caption of the plate it
  faces, and the plates go among the pages of their runs as in the earlier volumes. **Not built yet.**
  - The explanations: 1-040, 1-044, 1-048, 1-052, 1-056, 1-060, 2-110, 2-114, 2-118, 2-122, 2-126, 2-130, 3-040,
    4-246, 4-250, 5-016, 5-020, 5-024. Each describes its plate figure by figure. They are read as pages of text
    first, by the page readers, and the captions are made from those lines; then they leave the text.
  - A caption can so far stand only on its picture's own leaf (`figures.readings`), and one picture has one.
  - The binding does not place a plate here as it did there: all stand at the back of their part, and the list
    gives no facing page. Every plate is cited in its own part, so it can go after the page that first cites it by
    its own number, a range (`Plates I-VI`) not counting. That rule is proposed, off the PDFs' own text layer.
  - **Part I's are spread** (the editor, 2027-01-01), since p. 15 cites five of them: each goes after the page where Boas takes
    up its Fig. 1, I after p. 15, II p. 16, III p. 18, IV p. 20, V p. 21, VI p. 22. The last three were read off small pictures: check
    them against the keyed text.
- **Recognizer**: *The Koryak*'s, tried against *The Chukchee*'s on 1-030, 2-009, 2-040 and 4-012. The English is as
  good in both; *The Chukchee*'s writes `ä` for `ā`. Both read this book's `!` as `l`.

- **Zones by machine**, 2027-01-01, with *The Koryak*'s model, 451 pages; `zones predict` takes one page after another, so it
  was run as four lists at once (`--itinerary`), some 50 pages a minute for 12. 24 unlike pages were looked at:
  - Paragraphs, tables, songs and the words under a stave come out right.
  - **The running head is wrong on 329 pages**, called a heading or cut in two or three: the head of this printer's page
    is not Brill's. `zones heads` puts it right by its words (`running_heads` in `config/zones.json`), after `lines predict`
    and before `zones queue`.
  - Left to the reviewers: the first band of a page called a new paragraph where it runs on (4-035); the hung entries of a
    plate's explanation cut anyhow (1-040); a list of numbered signs taken for paragraphs (4-125).
- **Lines** with *The Koryak*'s recognizer (`lines predict --itinerary`), three workers to the graphics card at most, and one
  while another session has it. Then `zones heads --all --commit`, `zones queue --all`, `agents batch zones --commit`.
- **Zones reviewed by DeepSeek**, 2027-01-01, half a cent to a cent a page, in batches as the lines came. **Every page a review
  changed was looked at**, and every page tested for indents (`zones indents`), for running heads against the book's list,
  and for paragraphs cut with no picture between. Of the 451, fifteen were put right by hand: a paragraph cut beside a picture,
  an empty band at a printed rule, a word of a margin taken for dirt. **Two pages with big tables beat it**, 4-022 and 4-071
  (100 calls each): the recognizer cuts a table by its columns, and they were recut by hand, one line a printed row. Column windows of 1-017,
  1-021, 1-023 and 1-029 are set by their own lines, since the black edge of the scan was taken for type.
- **Read by DeepSeek and settled** (the editor, 2027-01-01), after a pilot of 16 pages; Claude read six of them as well, and the two
  came out the same once settled. `reading settle`, blind readers, `--take`, then a look at the scan at each place left
  (`--seen`).
  - **Three rounds**: 2,700 places read blind, some 250 left to a look. Of 30 native words drawn at random
    from the second round and looked at, all 30 were as printed.
  - **What settling cannot see is where DeepSeek and the draft go wrong together**, so each round was swept for it and every word
    looked at: `ɪ` for a printed `ī` or `ꞁ`, a vowel with `ʼ` for the stress, a breve for a macron, `â` for `û` in Part IV.
  - **Figures printed apart are easily in no line's box**: 21 lines were widened (page numbers of Part I, the letters of 1-026, a table's
    last column). The reader then drops them without a doubt. Every page was searched for such ink.
  - **Near words are the book's own**: it spells a name more than one way (`Sōnx˙`, `Sōnx`), and all the 50 or so that the gate asked
    about were as printed (`as_printed`).
  - **Read twice**: 22 pages drawn at random, read again by Claude, told nothing of the first. Of 974 lines DeepSeek's settled reading was
    wrong on 8, and only one of those a native word: three quotation marks dropped on one page (3-009), a turned bracket, a mark on an `i`, two
    specks taken for commas, a spaced hyphen. All are put right, and every page was then searched for quotation marks with no partner:
    one more was found (4-133). A mistake both made does not show, so the rate is a floor.
  - A word spaced out to fill a narrow column beside a picture is keyed plain (`gooseberry`).
  - **On one page, 2-041, it wrote `ʼ` for nearly every `ˊ`**, and doubted none. Settling asks about each, as the draft has them right.
  - **The museum's numbers can be read off this scan**, and are keyed with their digits (the editor).
  - In the captions they still stand as `(??/????)`, since a leaf reader's digits are not kept: to be read by themselves.

## Where it stands, 2027-01-01

**The reading is done**: all 449 text pages are in the text. **The rulings** are round `jesup1`, over all but the 18
explanation leaves: words by DeepSeek, layout by Claude. All 56 word batches are in, and Claude has read the rows over
but for those of the last four, 31, 32, 35 and 38 (`ruling review jesup1`: about 175, all Bella Coola, hyphens to look at first).
The 28 doubts that say `patch:` stay open until their table, list or verse is set; 4-084, a page with a caption alone, has
the one page turn still to settle. DeepSeek's languages and meanings were sound. Its hyphens were not: it kept 21 that are line breaks (`Pseu-dotsuga`) and dropped 8 that are
compounds (`buffalo-robes`). `data/opens.json` has 8 first lines flush that the scan shows indented (1-029, 1-033,
3-016, 4-091, 4-168, 4-171, 4-200, 4-222), each ruled `fresh`.

**Stopped here by the editor, 2027-01-01.** Next, in order: those rows; `ruling reconcile jesup1`; tables and verse
(structure patches); the plates (bd `plektron-xyr`; the first, 1-041, is one picture with its title for a caption, and its
explanation keyed a paragraph to a figure); entries; `tei generate`.

`harness agents batch words --round ROUND` sends word batches to DeepSeek. It takes the place of `scratch/jesup-i/words_ds.py`,
whose agents read this book's live `project.json`: 23 batches lost their commands for ten minutes (2027-01-01).

**The cover** is the painting on a boulder near Spences Bridge, Plate XIX, Fig. 1 (4-246), whole (the editor, 2027-01-01).

## Waiting on the editor

- **Languages** go in when a word of one is found, each shown to the editor with its line. `project.json` has those
  that are in; the Nicola Athapascan names (`Stuwix˙`, `Nkwalaˊ`) stay `und`. None has turned up yet of
  Heiltsuk, Chilcotin, Carrier, Quinault or Chinook Jargon.
- **Lost under ink**, and keyed as far as can be seen: 2-024 line 42, 6-009 line 28, 6-010 line 28.
- The header's publication details, a model's reading of the covers, 1-003 and 1-005.
