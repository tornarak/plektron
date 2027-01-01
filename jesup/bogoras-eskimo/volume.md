# *The Eskimo of Siberia* (Bogoras, 1913)

For the next session: what this book is, what has been done to it, and what the editor owes.
How far each page has got is `harness corpus state --all --tally --root jesup/bogoras-eskimo`.

## The book

- Memoirs of the Museum XII, Part III, which reprints Jesup Expedition VIII, Part III. Pages
  417 to 456, from the AMNH's PDF of 52 leaves, 600 dpi (`pdfs/M12Pt03.pdf`). Until
  2026-12-31 it was read from a DjVu made of that PDF at half its resolution (`docs/rasters.md`,
  "Look for the publisher's own file first"); pixel figures under Stages before that date are
  at 300 dpi.
- I. Folk-Tales, 1-013 to 1-030, in English only. II. Songs, 1-031 to 1-046: an English
  translation, then the Eskimo with a small English word under each of its own, often two lines
  deep. III. Text, 1-047 to 1-050: glossed throughout, with numbers in the margin and in
  brackets that refer to pages and lines of Nelson's text.
- **The letters.** The note at the foot of 1-050 says the notation is that of the Chukchee Texts
  and adds ten signs, ruled by the editor on 2026-12-30: ï, ᴜ, f, v, z, c, x and ṛ; aspiration is
  the turned comma `ʻ` (U+02BB), a letter, so that it is not an English quotation mark; and
  palatalization is `˙` (U+02D9), as in *The Chukchee*. A typed `‘` is a slip for `ʻ` here, where
  in the other books it is one for the stress mark. Keys: ᴜ is `u_`, ʻ is `a_1`.
- Two Contents: 1-007 lists the volume's three parts, 1-011 this part's tales.
- The first text the step skills are made on
  (`docs/superpowers/specs/2026-12-30-step-skills-design.md`).

## Stages

- **Scans**, 2026-12-30: 52 leaves, none refused. Each of the 48 with a type layer was compared
  with the DjVu's own, and no pixel differs. The four covers and flyleaves are pictures at 100
  dpi.

- **Leaves**, 2026-12-30: every leaf read by an agent, the fourteen it did not call text by a
  second or found to have no ink, and all 52 looked over on contact sheets. 38 pages of text,
  1-013 to 1-050, and 1-007, the volume's Contents, made text on the editor's word. 1-051, an
  empty sheet of the cover's paper, is a cover (the editor). No picture in the book.
- **Second readings**: a quarter of the pages (`read_twice` 0.25, the editor), since one in twenty
  comes to one or two in a book this short.

- **Apparatus**, 2026-12-30: the Contents (1-011) and the note on letters (1-050), each read by
  two agents. The Contents' twenty entries are the same in both and were read against the scan;
  the editor approved it the same day. The letters are in force. No list of illustrations, no works cited.

- **Lines and zones, by machine**, 2026-12-30: all 39 pages. The column was
  measured for `config/zones.json`: the ink is 1743 to 1759 px wide on every page from 1-013 to
  1-050. Twelve pages opened (1-007, 013, 014, 020, 030, 031, 035, 038, 045, 047, 049, 050):
  - The tales are nearly right. Some "Told by…" lines come out as paragraphs (1-014, 1-030), and
    a part's title as a running head (1-013, 1-031, 1-047).
  - On the glossed pages no box holds both a native line and its gloss, but a row of gloss was
    cut into several at its wide gaps. `lines.join_rows` was made for this and every page read
    again: one line a row on all 39. It also takes in 28 short words the segmenter had put in no
    line (`it`, `his`), which `lines gaps` had not seen. The bands are wrong all through: nearly every row a
    paragraph, some running from one song into the next (1-035).
  - A number in the margin is a line of its own on 1-047 (475) and joined to the native line
    elsewhere (476 to 479).
  - How glossed text, translations, margin numbers and rows of gloss are zoned: ruled by the
    editor the same day, in `config/zoning.md`. Which gloss is whose is the structure patcher's.
  - Song 3 on 1-035 sets two native lines over one line of gloss.

- **Zone review**, 2026-12-30: all 39 pages by agents (`zones-reviewer`), 32 of them changed;
  every page looked at as reviewed, and in `llm/zones/`. Put right by hand: a stanza break on
  1-032 and 1-033, the head of 1-007's list, and 1-043, where the glossed passage began in no
  band. Nine pages were reviewed again by agents told nothing of the first
  review, and none came out different.

- **Drafts made again**, 2026-12-30, with the recognizer trained on *The Chukchee*; every line
  is where it was. It is close to right in the English and most of the Eskimo. It cannot write
  `ʻ` or `ᴜ`, writes `ï` as `i`, and drops dots under `ṛ`.
- **Reading**: a trial by a cheaper model on five pages was thrown away (`docs/decisions.md`, "It
  cannot see a letter the recognizer does not know"). Claude reads this book, by `page-reader`.
  `config/reading.md` has the editor's rulings for readers, and `config/places.json` what the
  drafts get wrong.
- **All 39 pages read**, 2026-12-31, by Sonnet, five unlike ones first. On their 38 native lines (273
  words) the first four glossed pages agree in every word with another Claude session's own reading.
  Opened beside the scan: 1-007 and 1-014 whole, the lines of 1-031, 1-034 and 1-047, the native
  lines of 1-033, 1-038 and 1-050, and single lines of sixteen more. What came of it:
  - `accept` refused a page whose review had dropped a line, and `check` took a song's number,
    `1 (a).`, for a footnote's. Both put right.
  - 1-007's first row was boxed short of its page number.
  - Words with two stress marks (6) and long ones with none (6), looked at on the scan: all are
    printed so but `aiaˊbikunakiˊ` (1-043), whose first mark was a fleck (the editor).
  - The breve stands on small capitals, `ᴜ̆` and `ᴀ̆` (1-048): allowed by the editor for this book
    (`config/keying.json`). `ɪ̆` was allowed too, for 1-042, and taken back the same day: it cannot
    be told from `ĭ` there (the editor).
  - **Every page read twice**, the same day, since the book is so dense (`read_twice` is 1): 10 of 1,550
    lines read two ways, all settled by the editor (`reading twice`). Both readers misread two worn
    English words alike (`tho`, `tke`). Every native word on 1-031 to 1-050 was set beside the scan
    as well, with the text in view, and none was wrong. `lines strokes` and `lines reread` found
    nothing: the recognizer cannot write `ʻ` or `ᴜ`, so its list is nearly all its own misses.
  - The editor answered 20 questions on the first readings. Of seven misprints readers reported, three were misreadings of a
    worn or specked letter (`tho`, `tke`, `Uppeṛ`). A blind reader twice read the word beside the
    one asked about, which looks like a difference and is none.

- **A third reading**, 2026-12-31, by Opus, every page (`reading twice --third`): it differs from
  the text as the editor had left it on 2 of 1,550 lines. The readers had seen that `tho` and `tke`
  were once misread, so on 1-030 and 1-047 they are no fresh witness to those two words.
- **Cut again at 600 dpi**, 2026-12-31: each of the 48 type leaves lies under the old one at twice
  the size, with no shift, so every coordinate was doubled (`scans swap`).
- **The native words read again at 600 dpi**, the same day, blind, off strips of 306 lines (1,311
  words): two were wrong, both `Īˊyum` on 1-049, whose macron the 300 dpi scan had run into the
  capital. `ɪ̆` is told from `ĭ` there, and is a letter of this book again (1-042).
- **Five misprints** the editor ruled the same day, from how the endings go over the whole book:
  1-033, 1-035, 1-045, 1-047, 1-049. `-mɪ` is "with, from" and `-mi` "in, at": two endings, not
  two spellings. `x` stands before t p k č c s˙, `ṛ` before n m ñ y; `-luni` after x ṛ k g̣, `-lʻuni`
  elsewhere.

- **Glossed blocks set by rule**, 2026-12-31: 50 blocks of songs and text, each English gloss
  pointing at the word it is printed under (`harness/glossed.py`, `tei/patches/`), all proposed. A
  sung row is told from a gloss by the size of its type (44 to 46 dots against 30 to 33), a gloss's
  word by its place on the scan. 1-038 and 1-040, and parts of 1-031 to 1-035, 1-047, 1-048 and
  1-049, were looked at beside the scan. The end of 1-034 and the top of 1-035 stand three rows
  deep: the dialect of Nɪbuˊkak, that of Uñiˊsak, and English.
- **Words and layout ruled**, 2026-12-31, by Sonnet, every row read over by Opus: 878 words, 88
  bands, 8 page turns, the line-end hyphens. `ypk-x-spirit` is the spirits' language and `ike`
  Labrador (the editor). Song 1 (d), 1-032, is mostly Chukchee. About 75 meanings were put right in the
  reading over, most of them where the agent had been handed the gloss of the word beside.
- **Every word ruled twice**, the same day, the second time blind: the language is the same on all
  878; 68 differ otherwise, none in what the word means. They are in where a capitalised word is
  filed, a tag, a hyphen a row's end left, or which of two printed glosses is given. Settled by
  Opus; both rulings are in `data/rulings_twice.json`.
- **Words in plain letters**, which no rule finds (`yuk`, `kam`, `tok`, `igdlo`): 26 places ruled one by
  one by Opus, read over by nobody yet. The mock-English on 1-034 and 1-035 is left as English.
- **The editor's answers**, the same day: `Aiˊvanên ñeˊwänti niˊuqinet` (1-032) is Chukchi (Moll 1957
  has айван, н'эвъэнти and ивык). Undetermined (`und`): `Kakmaˊlik`, `Nuˊyak` and `Haiˊtɪ`, of the
  American side; `Kaaraˊmkak` and `Wʻoi-wʻoˊwminun`, taken from Chukchee; `Yuwuˊsik` and
  `yuwuˊs˙ika`, set against "usual speech".
- All 39 pages generate and pass.

- **Entries**, 2026-12-31: 114 names, seven Sonnet agents, every row read over by Opus. Nine new entries,
  eight once two villages were made one (two villages and a cape, Sea-God, Sedna, the jellyfish, the king
  eider, *Chukchee Mythology*) and some fifty spellings on entries there already, most of them animals.
  The rest earn none: figures of tales, words of English. `seals` is no spelling here: it stands only in
  "ringed-seals" and in a "thong-seals" broken over a row. A village named inside an inflected word
  (`Uñaˊzimun`) is not linked: that wants its case named in the dictionary, and this book does not settle
  its endings.
- **The song in two dialects** (1-034, 1-035) is set three rows deep, the word of Uñiˊsak and its English
  under the word of Nɪbuˊkak.
- **Proofread**, 2026-12-31, by Opus: the links as a list, then all 39 pages beside their scans. 26
  issues, two of them the coordinator's; nine went to the editor. Eight words the readers doubted went to
  a blind reader, and our text was right in every one: the slips are the print's. The lexicon was not
  gone over as a list, each word having been ruled twice, and no pages were read a second time to
  measure what this pass misses.
- **The editor's answers to those issues**, the same day: misprints on 1-017 ("last son"), 1-032, 1-035,
  1-042, 1-046, 1-047 ("thin", no part of Nelson's title) and 1-050. `awalaˊxpiya` stays as printed, with
  a note. `Nuiˊak` and `Nuˊyak` are one entry, `place:nuyak`, and the new entries are approved. Which
  village it is stays open: Nook, on the spit at Port Clarence, is the nearest name in D. J. Ray, "Eskimo
  Place-Names in Bering Strait and Vicinity", where *nuk* and *nuwak* are words for a point of land;
  nothing in the book ties the tales to it.
- **Pictures**, 2026-12-31, the editor's choice from the American Museum's Jesup photographs: the boat under
  sail for the book and its cover (AN1128975), the inside of a house for the tales (AN1128977), the drummers
  for the songs (AN1128976), a house on St. Lawrence Island for the text (AN1123680): the tale is of a man
  who finds no food, and that island starved in 1879-80 (Nelson 1899, p. 269). The book prints none.
- **The text's original** is in Nelson 1899, pp. 474-479, from St. Michael: his English, then his Eskimo with
  the English under each word, which Bogoras had put into the speech of Uñiˊsak. Nelson's page and line
  numbers stand in the margin. It settled `awalaˊxpiya` on 1-049: Nelson has "nearest" there.
  His English stands above the text as an editor's notice (`notice:nelsons-tale`).
- `-[x]lua` (1-048, note 1) is not marked as Eskimo: its brackets part the word.

## Waiting on the editor

- The 50 glossed blocks and the Contents table (1-007), proposed in `tei/patches/`.
