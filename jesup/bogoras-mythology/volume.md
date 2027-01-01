# *Chukchee Mythology* (Bogoras, 1910)

For the next session: what this book is, what has been done to it, and what the editor owes.
How far each page has got is `harness corpus state --all --tally --root jesup/bogoras-mythology`.

## The book

- Jesup Expedition VIII, Part I, which is the Memoirs' Volume XII, Part I; *The Eskimo of Siberia* is
  Part III of the same volume. Pages 1 to 197, 202 leaves, no picture. The printed page is the scan
  less two all through.
- The PDF is the editor's copy in the editor's library, kept as `scratch/amnh/M12Pt01.pdf`. It is made as the
  AMNH's own are (`Apex PDFWriter`, type at 600 dpi, the covers at 400), but was not checked against the
  museum's. The scan has no title page, only the cover.
- **Three layouts**:
  - **Glossed**, 1-009 to 1-066 and 1-126 to 1-129: English across the top of the page, a rule, then the Chukchee
    with a small English word under each of its own, often two rows deep. The two halves of a page do not
    cover the same stretch of the tale. The songs, proverbs, riddles and short tales, 1-140 to 1-151, are
    glossed too, each piece with its English over it.
  - **Two columns**, 1-066 to 1-125 and 1-129 to 1-139: English on the left, Chukchee on the right with no
    gloss, a line between. Paragraphs start level, so one column often has a gap of many lines. 1-066 and
    1-129 are glossed above and in columns below.
  - **English alone**, 1-153 to 1-199.
- Every fifth line of Chukchee is numbered in the right margin, outside the column.
- "Told by…", with the place and date, closes each tale.
- **The letters** are on 1-005 and 1-006, and look like *The Chukchee*'s. 1-007 has one that
  key leaves out, `š`, in the speech of women, which the songs of the Kolyma may use. It is in *The Chukchee*'s key.
- Some songs are partly in Eskimo ("Ai'wan": 1-142 to 1-146). The native languages are `ckt`, `ypk` and `kpy` (the
  editor, 2027-01-01), and another goes in when a word of it is found.

## Stages

- **Scans**, 2027-01-01: 202 leaves, none refused. The four covers are pictures of a whole leaf.
- **Leaves**, 2027-01-01, by the editor on the sheet, every leaf: 4 covers, 3 blanks (1-008, 1-152, 1-200), the
  Contents (1-003, 1-004) apparatus, the rest text, the Introduction and its letters (1-005 to 1-007) among it. All 202 were looked over on contact sheets afterwards: nothing is a plate or a
  picture, and the PDF places none.
  `leaf queue --all` keeps back 71, the two-column pages to a page, for the line between the columns; they
  have no picture (the editor).
- **Column** measured for `config/zones.json`, 2027-01-01, on 190 pages: 3501 px of ink.
- **Recognizer**: *The Chukchee*'s (the editor), `--rec-model models/text-rec/text-rec.safetensors`. Tried on
  1-009, 1-064 and 1-128, read beside the scan in part: the English is clean and the Chukchee close to right. It
  puts stray marks in the wide gaps of a row of gloss, reads the margin's 1 and 5 as `I` and `⁶`, and `“I!”` as
  `“1!”`.
- **Two-column trial**, 1-070, 2027-01-01: the line segmenter ends its lines at the rule between the columns, but for the
  first line, which ran across. In the draft the lines of the two columns alternate. *The Chukchee*'s zone model sees
  one column: a running head, and the whole page under it as two paragraphs.
- **Apparatus**, 2027-01-01, each list read by two agents.
  - Contents (1-003, 1-004), 68 entries, the same in both, read against the scan, and approved by the editor. One misprint,
    `Incantion`.
  - Letters (1-005, 1-006), 49, the same characters in both, ruled by the editor and in force. They are the key that *The Chukchee*'s
    `edition/alphabet.json` already held from this volume (`myth`), one for one, so this book has no `config/keying.json`. The full
    pause is `'` (U+0027), as in *The Koryak*.
  - **The pause mark is not used in the texts**, 2027-01-01: every mark between two letters on 1-009 to 1-151 was sorted by its
    shape on the scan, and the 246 in the Chukchee parts that could be a comma were looked at. One is, `Ya’nɵt` (1-101, line 25), before
    a consonant, where no pause belongs; 1-125, line 20, has the same word with stress, `Yaˊnɵt`. It is a misprint (the editor). The key's own example is printed with stress in
    the text (1-009, `yiñeˊi`). Not searched: 1-153 to 1-199, and a mark that touches its letter.
- **Two columns**, 2027-01-01, as the editor approved: a stretch is one `MainZone-Other` band (`config/zoning.md`), read a pair
  of paragraphs at a time and shown as a table of two columns, one under the other on a phone. `harness/columns.py` does it by
  rule, off the line printed between the columns, for the pages `two_columns` names in the manifest.
  - The line was found on all 71, and breaks only at the title of a tale, on 15 of them.
  - Measured off the scans: of 306 paragraphs in the left column 261 open level with one in the right, some 33 a row to three
    off it, and about a dozen beside none; such a one stays with the paragraph over it. Those pairs want looking at: 1-067, 1-077, 1-081,
    1-085, 1-086, 1-090, 1-099, 1-104, 1-113, 1-134, 1-136.
  - Looked at on nine drafted pages. One opening is missed, on 1-134, and its pair is right all the same. No page has gone through
    reading and `tei generate` yet.
  - It reads `scans/`, so a clone without them would join words across the columns of these pages.
- **Cover**, 2027-01-01, the editor's choice for now: two of the expedition at lunch on a sled, Chukchi Peninsula (AMNH
  AN1127396). The cover leaves out the negative's edge and the numbers written along its top.
- **Zone review: by DeepSeek, its work checked** (the editor, 2027-01-01). On *The Koryak* it reported indents that are not
  there, so `zones indents` is run on every page, and every page it changed is looked at.
- **DeepSeek trial**, 2027-01-01: twenty unlike pages, $0.41, two cents a page (the estimate was $0.14). All twenty were looked at.
  - Right as they came: the six pages in two columns, the four glossed, 1-129, 1-007, 1-177 and 1-184.
  - Put right by hand: 1-148 and 1-153, a part's title called the running title; 1-144, the English of a song called a
    continuation; 1-066, rows of gloss left in pieces; 1-005, where it called the table's last row, `w y`, a smudge. That one
    was missed on the first look. `zones check` now lists such places (`called_dirt`).
  - 1-005 and 1-141 follow two rulings of the editor: the key to the letters is one band, and a song's English set as verse is
    `MainZone-Other`. `config/zoning.md` has both, and a line for each mistake.
  - All twenty are in `llm/zones/`. The editor has approved sending the rest (2027-01-01).
- **Reading: by Claude, not by DeepSeek** (the editor, 2027-01-01): the book is too dense for it. `page-reader` is the agent, and
  `config/reading.md` is written. DeepSeek does the zone review only.
- **Reading, the first six pages** (2027-01-01; 1-009, 1-067, 1-104, 1-129, 1-141, 1-177), by `page-reader`. The coordinator set each
  line holding Chukchee letters beside the scan on the first five and found no misreading; blind readers agreed on all 13 words asked.
  The recognizer's drafts scored against them: Chukchee 99.80% of characters, English 99.86%, gloss 99.19%; *The Koryak*'s got the
  Chukchee 99.35%. Its mistakes are mostly the dot under a letter.
- **A number in the margin beside a short row** can fall outside the line's box: 1-035, 1-053, 1-129. `lines box` widens it.
- **Zones, the whole book** (2027-01-01): all 193 text pages reviewed by DeepSeek for $2.26, none failed. The coordinator looked at
  every page, the thirty it left alone too. Put right by hand: an empty band on 1-029 and 1-057, a title cut in half on 1-149 and
  1-151, and a number or a mark outside its line on 1-007, 1-018, 1-035, 1-041, 1-053. `zones check` and `zones doubts` are clean but
  for one question of the whole book: is *Free Translation.* under a tale's title (1-044) a band of its own? It is zoned as one.
- **A bowl over `e` or `ᴇ`**: readers key the letter bare and flag the word. Hold such a page back from `reading accept` until the
  editor rules.
- **`reading queue --order` lists nothing here**: it knows only books zoned by hand. Read in page order.

## Waiting on the editor

- The header's publication details, a model's reading of the cover and the Contents.
- **A bowl over `e` and over `ᴇ`**: printed clearly in `euˊrrek·lin` (1-064), `Aaˊlomk·lên` (1-101), and with the small capital in
  `aaˊlomk·lên` (1-085), where the dot here stands for the letter in question. The book's key says very short vowels take
  the breve. The notation licenses it on `i` and `u` alone, and *The Chukchee*'s one `e` with a bowl was ruled a misprint. Proposed: license
  both for this book. **No page that has one can go into the text until then.**
- **A raised i, `ⁱ`**, 1-046 line 39, `ⁱeᵋˊnnepita`: plain at any size, and not in the key, which has `ᵉi`. The printer's slip, or a letter?
- **The pause mark on 1-006**: the editor ruled `'`, and the gate of every book refuses one inside a native word. Two places, both there.
- **Read, and held from the text**: 1-006, 1-046, and every page whose reading flags a bowl over `ᴇ` (`grep -l "bowl over the ᴇ" review/*/proposal.json`).
- **1-064 is in the text with a bowl over `e` keyed bare**, line 18, `euˊrrekelin`: it was to be held, and the filter missed it. Its
  doubt is open; correct it when the breve is ruled.
- **1-063 line 14**: the text has `Plägiˊ!`, and the scan has a dot under the g, `Pläg̣iˊ!`. The blind reader found it and the coordinator
  sees it too. The editor's to confirm.
- **Where the breve over `ᴇ` stands**: nearly always in `-kᴇ̆l-`, mostly in words glossed "not …": 1-022, 1-028, 1-030, 1-047, 1-049, 1-056 (eight times), 1-058, 1-059.
- **The dot under g, counted** (2027-01-01, 84 pages read): of about 2,100 native `g`s, every one typed bare was looked at on the scan
  (50), and every one the line draft disputes (172). Five dots were missed: 1-080 and 1-083, put right before they went in; **1-045
  lines 19 and 22, `Egeiˊ` for `Eg̣eiˊ`, and 1-063 line 14, in the text, for the editor to confirm**. No dot was typed that the scan lacks.
  The coordinator's comparison pictures cut this dot off the typed line, so the earlier spot checks never covered it. Look at the bare
  `g`s of each batch before accepting it.
- **1-085 line 45**: the stroke before `Teiuˊäᵋk` is the broken arm of the T, not a stress.
- **Held for the breve over `ᴇ`, besides those above**: 1-075, 1-083, 1-085.
- **1-096 line 51 has a breve over `a`**, `Ilukăl-Eñeˊr`, clear on the scan; held with the others. 1-094 held for `kᴇ̆l-`.
- **The sixth batch, 1-086 to 1-101**: one dot missed, 1-101 line 67 `g̣eu`, put right before it went in. Held for a breve: 1-089, 1-094,
  1-101 over `e` or `ᴇ`; 1-096 and 1-097 over `a`, both in `Iluˊkăl-Eñeˊr`.
- **Every mark tested against the scan by its shape** (2027-01-01, the 116 pages read, by a program that knows neither the draft nor the
  text). This replaces the count above, whose second witness made the readers' own mistake.
  - Dot under `g`: 21 typed where none is printed, and 4 left out besides the 3 already found. `G̣` and `ʟ̣`: one wrong in 1,103.
  - Every free-standing mark (tilde, caron, bowl, stress, raised letter, raised dot, the dot of `i` against `ɪ`): 32,754, no misreading.
    Not tested: quotation marks, a roof that touches its `e`, about 100 lines too worn to measure, and lines mostly English.
  - **In the text and wrong, for the editor to confirm.** No dot is printed: 1-024 L18 `ᴇʟɪˊgɪčhä`, 1-025 L26 `qarêmênaiˊ-gŭm`, 1-037 L37
    `pŭkiˊrgäᵋt`, 1-057 L37 `rɪggeuˊninet` (both), 1-065 L28 `awgêntoyaˊnvuka`, 1-066 L39 `geˊlhɪlinet`, 1-070 L56 `gemñiničuˊlin`, 1-071
    L78 `geˊlhɪlin`, 1-076 L55 `ᴇʟɪˊgä`, 1-081 L25 `Pŭkiˊrgäᵋt`, 1-087 L35 `tɪgtɪˊg̣ɪt`, 1-091 L22 `geˊtčɪg̣ɪt`, 1-092 L25 `mɪˊg-` and L26
    `gɪtokalêˊqai`. A dot is printed: 1-045 L19 and L22 `Eg̣eiˊ`, 1-063 L14 `Pläg̣iˊ`.
  - Put right before they went in: 1-059, 1-094, 1-103, 1-107, 1-114, 1-115, 1-118.
- **1-109 line 22** prints a raised `3` for `ᵋ`, `res˙qiˊwkwi³`: kept, and marked a misprint. Held for a breve: 1-103 (`ᴇ`), 1-116 (`ᴇ` and `a`).
- **The eighth batch, 1-119 to 1-135**, by the same test: three dots under `g` wrong in 467, put right before it went in (1-120, 1-121, 1-135); none under
  `G` or `ʟ`; no other mark wrong. 1-135's note 4 lacks its own mark in print: supplied, and the file says so.
