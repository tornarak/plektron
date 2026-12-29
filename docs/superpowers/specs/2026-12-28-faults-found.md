# Faults found so far, and what looks for each

For the proofreading pass (`plektron-6ud`, Part 2). Every number is as of 2026-12-28.
*Chukchee* is the 1904–09 book, *Materials* the 1900 one.

## In short

- **The checks hold what can be counted.** Every character on a line is claimed once, every
  page validates, no line ends in a comma its draft lacks.
- **They cannot see a fault that reads well**: a real word that is the wrong word, a link to
  the wrong thing, a missing line nobody marked, a note that says too much, English that
  misleads. Almost all of these were found by somebody reading, or by chance.
- **Punctuation was about half of what changed in finished *Chukchee* text**, and the text
  alone does not show it. The retrained recognizer found 44 word changes, mostly
  punctuation, after a chapter read and a rereading had both been over the book.
- **Spelling is open, and real misprints or misreadings are in it.** 641 spellings wait in
  *The Chukchee*. Most are good words, but at least twenty are plainly wrong as they stand.
- **Many of these need no page reader.** A list over the whole book shows them side by side;
  "Where each fault shows" sorts them.
- **A claim about a word holds up when a second reader is told nothing.** 198 of 225 stood,
  31 were unsettled in that round's own count, 2 were refused (`121d1cf4`; its three figures
  add up to 231, so some claims must be counted twice).

## Where this comes from

| source | read |
|---|---|
| commits | all 1,292 subjects; about 170 messages in full; the opening of some 400 more |
| closed beads | all 25 |
| word changes to pages already finished | all 641, three bulk rewrites left out |
| misprint rulings | all 236 |
| readers' errors | every answered page, by `reading corrections --all` |

**Not covered:** the old to-do lists, which were never tracked; past session transcripts;
147 commits that only add a batch of maps, scans or pages. A commit rarely says who noticed
a fault, so what found it is given for groups of changes, not for each fault.

**Two words used strictly below.** A *misprint* is the printer's: the print stays and a ruling
gives the correction. A *misreading* is ours: the text is put right. Correcting a misprint
without saying so is itself a fault.

## The faults

"Nothing" in the last column means no check exists; a person or an agent has to notice.

### Letters and marks

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| dot under g̣ dropped | 2-033, 2-035, 2-046, 3-004 | the commonest slip: a dot put back 125 times | `reading check`, by ending and by how rare a bare `g` is |
| ɪ read as i, or i as ɪ | 2-046, 2-047, 3-081 | 16 and 22 | `reading check --text`, only where the word also stands elsewhere |
| ᴇ, ɵ and e confused | 1-075, 1-098 anqaˊtɵl | about 10 | the same |
| capital for a small capital inside a word | 2-040 Hɪtoˊ-Lap, 2-058 | a handful | `reading check` |
| an accent the notation lacks | 1-099 Kuvár for Kuvaˊr | 1 | `corpus normalize` for known marks on a wrong letter; nothing for an unknown mark |
| ь read for ъ (soft sign for hard) | *Materials* throughout | 181 | nothing; both spell a word |
| н/п, ӄ/ђ, w/ш confused | *Materials* | 29 н/п, 15 ӄ/ђ | nothing where both are words, as «но» "but" and «по» "along" |
| accents on English words stripped | séance, rôle, cortège | 47, by a rule since withdrawn | not needed: the print is kept |
| o for 0, l or I for 1 | 3-182, 1-143 | 11 zeros on one page | nothing |
| one word spelled two ways | Mêˊwet 3-057, Meˊwet 3-050 | 27 rows open in *Chukchee*, 2 in *Materials*, some already ruled | `reading check --text` |

### Punctuation

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| comma added at a line's end | throughout | 99 taken out, 25 of them in *Chukchee* | `reading check --text`: none left |
| comma or stop added within a line | 1-146, `are. not`, `boys, remain` | part of 49 commas and 34 stops removed | nothing but the recognizer, run once |
| full stop for a comma, semicolon for a colon | 2-064, 3-128 | 12 and 9 | the same |
| a blot or speck keyed as a mark | 1-359 | five readers in one batch | the same |
| quotation mark or question mark missing | 2-232, 3-047 | few | nothing |
| ditto marks | 1-044, 1-045 | 22, two pages | nothing |
| dialogue dash dropped | *Materials* | 12 | nothing |

### Misprints

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| turned, wrong, doubled or dropped letter | `spririts`, 3-184 "Russiɐn" | most of 236 rulings, 207 in *Materials* | `ruling open --kind spelling`, where no dictionary has the word |
| a word printed twice | "and and other" | few | nothing |
| wrong number, figure or initial | 1-022 plate VII for VIII; 2-014 N. for G. Dyachkoff | few | nothing |
| wrong name | «чуванцами» "Chuvans" for «чукчами» "Chukchi" | few | nothing |
| two lines swapped | *Materials* 1-349 | 1 ruled | nothing |
| a misprint corrected without a word | ten pages; twelve native words | 8, then 12 | `reading check`, for new readings only |
| a worn letter taken for a misprint | 1-046 | few | the scan, by hand |

### Text missing or out of order

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| a line dropped | 1-053, 1-048, 3-005; *Materials* 1-043 | 3 in the first 20 pages | `lines gaps`, which gives places to look |
| heading or column head left out | *Materials* 1-092, 172, 177, 178, 180 | about 6 | nothing |
| rows of dots left out | *Materials* 1-215, 1-333 | few | nothing |
| columns read straight across | 1-048, 1-100, 1-101, 1-147, 1-359 | 5 pages | nothing |
| halves of a line reversed | *Materials* 1-294, 1-398 | 2 | nothing |
| margin number inside a word | «мерт-12 ваго» | 4 | a rule lifts them |
| picture after the paragraph it belongs in | Fig. 36 on 1-157 | 27, now 3, each truly below the text | a rule places them |
| a page of text set aside as a picture | eight leaves | 8 | two witnesses per leaf |

### Footnotes

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| second note on one line swallowed by the first | 2-018, 2-038, 2-056 | 3 pages; **nothing had said so** | a rule cuts them; `tei validate` pairs marks and notes |
| marker joined to a word | "west-¹" 1-075, 1-091, 1-203, 1-243 | 4 | a rule |
| note running on without a mark | 2-039, 2-267, 3-045, 3-147 | 4 ruled | `ruling open --kind note_runover` |
| reference that means another text | *Materials* | 7 of 36 | nothing |

### Broken words, paragraphs, headings

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| line-end hyphen kept in a word | "Chuk-chee", "con-sidered" | 958 closed, 219 kept | the book's own spelling; the rest by `ruling open --kind hyphen` |
| word broken over a page | "In-deed", "consider-able" | about 94 native words had stood unmarked | the same |
| paragraph cut in two | 1-056, 1-242, 2-117 | 18 | `ruling open --kind page_join`, at a page turn only |
| two paragraphs run together | 1-152, 1-206 | few | nothing |
| quotation dropped after a page turn | | 13 | `page_join` |
| list or paraphrase set as a paragraph or quotation | 1-074, 2-054, 2-056 | few | `band`, only where a zone was left unnamed |
| heading missed | 1-096, 1-249, 2-167, 3-146 | about 8 | headings matched to the printed Contents; nothing for one the Contents omits |

### Links, entries, notes

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| link to the wrong place | Kolyuchin Bay to the village | 11 pairs | nothing |
| link to the wrong kind of thing | "Chukchee River" to the people; Raven the bird or the being | recurring | nothing, unless two entries claim the name |
| author taken for another thing | 4 of 10 Kjellmann links were not about plants | few | nothing |
| figure link to this book for another author's picture | 1-277 "Ibid., Fig. 33" | 7 | a guard on authors' names and Ibid. |
| wrong caption on a picture | 239 and 240 on 2-068 | 2 | a rule and a hand-kept table |
| link missing | "Tangi" in the English | unknown | `ruling open --kind no_entry`, for unknown names only |
| two entries for one thing | Kamenskoye and Vaikenan | several | `entity add`, for names spelled alike |
| entry matched to something else on Wikidata | *Kyber* an encryption scheme | 7 | type and title rules, when an entry is made |
| card or note claims more than the source | iteˊyun as trichinellosis; Arctic hysteria as piblokto | several | nothing |
| card leaves out a sense, or puts the wrong one first | Taˊn˙ñɪt | few | nothing |
| note names the wrong pages | physical anthropology, 3-060 and 3-093 | 1 | nothing |
| tooling words shown to a reader | paths, `(unwritten)` | 240 notes emptied | `entity check` |

### Native words

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| English ’s taken into the word | Kereˊtkun’s | 41 | a rule |
| English half of a compound taken in | keˊlᴇ-husband | 12 of 39 looked at | `ruling open --kind compound` |
| Russian ending taken in | *Materials* | recurring | nothing |
| wrong language | Koryak, Eskimo and Russian words as Chukchi | recurring | `ruling open --kind word` asks once; nothing doubts an answer |

### Pictures

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| picture on its side | 26 leaves; a cover and twelve chapters | 65 | the turn is kept with the box; nothing asks whether it is right |
| caption missing or with marks the print lacks | Fig. 213 | 58 missing at one time | `leaf check`, for an empty caption |

### The English (*Materials*)

| fault | cases | how often | what looks for it now |
|---|---|---|---|
| says something else | 1-404 "Will he beat us" for "Shall we beat him" | 1 recorded | nothing |
| "he" where the tale settles who | No. 134 | about 140 places | the English editor |
| paragraph a page long | several tales | recurring | the same |
| literal to the point of nonsense | "food-seeking weapons" | recurring | the same |
| halves of a sentence that do not meet over a page | 1 "hos-" / "hostile" | few | nothing |
| a name keeping its Russian ending | several | recurring | `translation check`, which asks for the opposite (below) |
| left behind by a correction of the Russian | | recurring | `translation open`: none now |

## What each way of looking found

Word changes to finished pages. One commit often had more than one source, so the rows are
the main ones and do not add up to the whole.

| *Chukchee*, 210 on 128 pages | | *Materials*, 431 on 209 pages | |
|---|---|---|---|
| accents given back, by reading every answer | 48 | hard signs, off the scan | 175 |
| retrained recognizer | 44 | proofreaders and a second reader | 93 |
| line-end commas against the draft | 26 | line-end commas | 74 |
| reading by chapter | 22 | translators' remarks | 22 |
| ditto marks | 22 | rereading | 14 |
| native words as printed | 12 | held-back readings | 7 |

- **Reading for sense** finds structure, links and order. It passes over punctuation.
- **A machine reading set beside the text** finds punctuation. It says nothing about sense.
- **Translating** finds words that make no sense where they stand, as a by-product.
- **Confirming the wrong thing** is the commonest way a careful look failed: on 2-046 a
  reader doubted `qeêraˊlhɪn`, checked its marks, found them right, and left the extra `e`.

## Where each fault shows

A fault goes to whoever can see it with the least to hold in mind. If a list drawn from the
whole text shows it, no page reader is asked to spot it: side by side, the odd one out is
plain; alone on its page it reads well. The passes already divide this way. A page's reader
notes what only the open scan shows, and `word-agent` rules on a word from every line it
stands on.

**1. On a list over the whole book.** One agent a list, one row a question. It opens a page
only for a row that needs it.

| list | what it shows | size in *Chukchee* | there now |
|---|---|---|---|
| spellings no dictionary has | misprints and misreadings that make no word | 641 | `issue queue ROUND spelling` |
| a word spelled two ways | dropped marks, ɪ/i, wrong names | 27 rows | yes |
| each entry's links, in their lines | the wrong place, bird or being, author or book; an odd initial, as "N. Dyachkoff" on 2-014 among four without it | 7,045 links, 501 entries | `issue queue ROUND links` |
| all pictures on sheets, with their captions | on its side, another's caption | 304 pictures | `issue queue ROUND pictures` |

The recognizer's reading set beside the text is a list too, and has been gone through once.

**Not part of this pass** (the editor, 2026-12-28): the cards and the editor's notes, whose
writing and checking are for an open-ended session and not for many agents at once. The
language, meaning and extent of native words are `/rule-pages`', which has 521 rulings in *The
Chukchee* that nobody has read over, words among them.

**2. On a glance at the scan, a page at a time.** Text missing or out of order; columns read
across; a paragraph, list or quotation that is not what the page shows.

**3. In reading on, a chapter or a tale at a time.** A real word that is the wrong word; a
sentence that does not follow; punctuation that does not fit its sentence; a name that should
be linked and is not, or is linked only in part; a wrong number, as plate VII for VIII; English
that says something else or does not join.

**Two of these look like lists and are not** (the editor, 2026-12-28). *Punctuation*: a search
finds only a mark that breaks a pattern, and most wrong commas break none. *Missing and partial
links*: whether a name wants a link, and how much of the phrase it takes, is the sentence's and
the page's to say. `entity occurrences` lists 3,885 unlinked places in *The Chukchee*, and does
not say which of them ought to be links.

**What searching for punctuation does give, 2026-12-28.** Five patterns with `text grep` gave
these after every reading so far. They are slips a reader passed over, not a measure of how
many there are. None has been looked at on the scan:

| | |
|---|---|
| stop inside a sentence | 1-157 "begins to creep. towards it" |
| two marks together | 3-126 "Chukchee Materials,. p. 241" |
| quotation never closed | 1-077, 3-035, 3-074; perhaps 1-109 and 3-155 |
| odd opening mark | 3-158 „Hummocky-Heads” |
| word twice | *Materials* 1-093 «какъ какъ» ("as as") |

## Settled: not to be raised

- English accents as printed: séance, rôle, cortège, vice versâ.
- Anything in `rulings/as_printed`, and a misprint that already has its ruling.
- A name printed two ways where both are ruled.
- Old species and people's names in the text. The card carries the present name.
- Leader dots, and spaces before `!` and `?`: never reproduced.
- Links in headings: left out by the editor. A card links once a page for each spelling.
- Hyphens the editor ruled on.
- The English compounds that render a Chukchi compound literally.

## Open today

| | *Chukchee* | *Materials* |
|---|---|---|
| spelling no dictionary has | 641 on 331 pages | 25 on 17 |
| name with no entry | 724 on 261 | 367 on 159 |
| which entry a name means | 1 | 144 on 76 |
| unnamed block of text | 3 | 160 on 149 |
| page turn | 1 | 32 |
| native word's language or meaning | 5 | 49 on 30 |
| half-English compound | 11 | 3 |
| line-end hyphen | 5 | 5 |
| note running over | 0 | 2 |
| rulings nobody has read over | 521 | 1,726 |

Names with no entry are not a backlog: only what is pertinent gets one.

**Spellings that look wrong as they stand**, from the list of 641 and not looked at on the
scan: acquaintaces, commucation, competewith, corcerning, decribe, everyhting, exceedly,
exeedingly, fcelings, greath, insistance, intented, mattcr, obeisanse, offerer, pertainig,
ranson, repect, spririts, unintentially, unsually. Each is a misprint to rule or a misreading
to correct; `spririts` is known to be printed so.

## Seen while writing this, not acted on

- **`translation check` fails with 51 errors on the *Materials*.** Nearly all are names whose
  Russian ending the English dropped on purpose, where the print has no ’ before the ending.
  The check looks wrong, not the English.
- **15 rulings no longer reach anything**: 13 in *The Chukchee* (nine entity links, all for
  "Anthropologist"; three phrases on 3-135; one word), 2 in the *Materials*.
- **`corpus normalize` fails on the *Materials***: one answer on 1-429 holds a letter in
  its composed form, and the notation's rules are applied to *Chukchee* names in `book.xml`.

## What came of it

The pass is built on "Where each fault shows": lists over the whole book first, then readers of
whole sections who are told not to look for what the lists cover. The design is
`2026-12-28-issues-design.md`, Part 2; how a round is run is `/proofread-edition`.
