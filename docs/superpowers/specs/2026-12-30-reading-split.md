# What a reader is told: every book, one notation, or one book

A draft for the editor, 2026-12-30. It serves step 6 of `2026-12-30-step-skills-design.md`,
which leaves "how `keying_spec.md` is divided" to the builder. Read for it: `keying_spec.md`,
the two readers' contracts, the reading checklist, and each book's `config/`.

## Three kinds, not two

*The Eskimo of Siberia* prints *The Chukchee*'s notation with ten signs more. So between
"every book" and "this book" there is a third kind, the notation, which several books share.
The 1900 *Materials* have another notation altogether.

| kind | its home | how a reader gets it |
|---|---|---|
| **every book** | the body of `page-reader` | its system prompt |
| **the notation** | `keying_spec.md`, which becomes the spec of Bogoras's Latin notation and says so | `reading brief` |
| **this book** | the book's `config/reading.md` | `reading brief` |
| **the letters** | nobody writes them: `keying.json` and `handle.json` hold them, workspace and book laid over each other | made into a table by `reading brief` |

No book names its notation: that field was retired, the tables being the notation
(`docs/multitext.md`). What must be said in words of a notation stands in the book's own
`config/reading.md` until a second book needs it said.

**One builder makes the last three, and they reach a reader two ways.** A Claude reader has
them from `reading claim`, above its page, so none can take a page and miss them. In the prompt
itself the coordinator would write the whole of it out again for every reader. A DeepSeek reader is sent
its prompt by a script, which costs nothing to repeat, so it has them in its system prompt.
Two readers of one page work to the same rules only if there is one builder.

**What is shared comes first and the page last**: every book's rules, the notation, the book,
the use of the commands, and only then the page's lines and pictures. A cache matches up to the
first byte that differs.

**The use of the commands is in the brief**, cut from `VERBS.md`: what each does and its flags.
In the first batch the manual was about a third of all the text the readers were given back
(66 pages, 2026-12-30).

## What a page's own part holds

- What `claim`, `lines gaps`, `lines list` and a first `lookup` print, the numbered page, and
  larger strips of the lines with native words, all made before the reader starts.
- **Places to look at, made from the draft and the book's letters.** For *Eskimo*: every `ˊ`
  after a consonant, which may be `ʻ`, and every native word with a `u`, which may be `ᴜ`; the
  recognizer can write neither. **A list names places and never an answer**, or two readers
  given it lean the same way.

## Where `keying_spec.md`'s sections go

A section that leaves keeps its number, its title and a line saying where it went: 208 places
in 55 files cite the spec by section.

| § | every book | the notation | this book |
|---|---|---|---|
| 1 Doctrine | read from the ink, never from the system; NFD; key what is printed; a species name as set | | *Chukchee*: curly quotes. *Materials*: `« »`, `„ “`, `‚ ‘` |
| 2.1–2.5 letters and marks | | all of it | a letter the book adds comes from its `keying.json` |
| 2.6 what a mark may sit on | never a sequence nobody licensed | the list | each book's own stamps, with their attestation |
| 2.7 Russian before 1918 | the five letters, **given only where the book's `prose_langs` has `ru`** | | *Materials*: a printed stress is keyed; `ъ` against `ь` |
| 2.8 catalogue numbers | | | *Chukchee* |
| 2.9 spaces before stops | all of it | | |
| 2.10 footnote marks | key both ends; one run a page; supply a worn opener and say so | | the form: *Chukchee* `¹`, *Materials* `1)` |
| 2.11 dashes | `—` and never `–` or `--` | | a range: *Chukchee* `-`, *Materials* `—`. Spacing: *Chukchee* as printed, *Materials* always ` — ` |
| 2.12 roman numerals | plain Latin capitals | no small-capital `V` or `X` | where the folio stands; how plates and figures are numbered |
| 2.13 headings | the Contents are no witness to a heading | | *Chukchee*'s two levels |
| 2.14 printer's errors | all of it; `f`/`t` is told by the sense in any prose | | the attestations |
| 2.15 the lexicon key | what a key is, and `{…}` and `{?…}` | | the table, made from `handle.json` |
| 2.16 leaders | all of it | | |
| 3 lookalikes | | | made from `keying.json` |
| 4 validation | *not a reader's*: it stays in the spec for whoever builds the checks | | |
| 5.1–5.3 priors on `g̣`, `ɪ`, `ä` | what a prior is, and when it may be used | | *Chukchee*, for its Chukchee words |
| 5.4 capital or small capital | | all of it | |
| 5.5 one stress a root | | *see question 3* | |

## Where the two contracts' own words go

**Every book**, and nearly the same in both already: the page print against what is said beside
it; the fields; certain misprints only; `doubt` naming its word; one page, `claim`, stop at
`proposal.json`; lines and boxes; the ladder of images and what a zoom is for; the lookup and
its keys; writing the file; answering `check`; what to report.

| said now | to become |
|---|---|
| `--root jesup/bogoras-chukchee` in every command | the root the prompt names |
| the list of language codes | made from the book's `native_langs` |
| "the machine's draft reads none of the special letters" | **made from the draft's own record**: which engine, and which of this book's letters it cannot write |
| R1, the settled rules by section | "what `brief` gives as settled is applied, never confirmed at the scan" |
| R2, what `r`, `ɪ`, `i` and `g̣` look like | the notation |
| R4 stress, R8 priors | the notation, and the book |
| where the page number stands | this book |
| *Materials*: a second copy of the text to compare | every book, where the manifest declares one |
| *Materials*: `ӄ` and `ђ`, the endings' counts, `н` and `п`, hooks, the discarded stream | this book |

The line about the draft matters most. It was true of CATMuS. The recognizer trained on *The
Chukchee* writes every one of that book's letters, and on *Eskimo* it cannot write `ʻ` or `ᴜ`.
A reader told neither lets a wrong letter stand (`docs/decisions.md`, "A cheaper model reads
the page").

## What the spec says today that is false of *Eskimo*

1. §2.3: "These four are the whole small-cap inventory." `ᴜ` is a fifth.
2. §3: `ʻ` U+02BB is an error everywhere. There it is a letter, aspiration.
3. §3: a typed `‘` is a slip for the stress mark. There it is a slip for `ʻ`.
4. §5: the priors on `g̣`, `ɪ` and `ä` were counted on Chukchee.
5. §2.2 has no `ï`, and §2.4 gives values for `c`, `x` and others from *The Chukchee*'s key,
   where this book prints its own (1-050).

The harness's tables are right on the first three already. Only the words are wrong, and the
present reader would be sent out with them.

## What the editor settled for *Eskimo* (2026-12-30)

1. **Dashes in prose**: spaced as printed.
2. **Ranges**: the hyphen, of numbers and of letters (`1 (a-d)`).
3. **Stress**: readers are told nothing. After the reading, words with two marks and long words
   with none are listed and looked at.
4. **`native`** lists every native word on the line.
5. **A letter keyed because it is the usual one** has a `doubt` beside it, always.

## How it is known to have worked

- The brief for *The Chukchee* with the general contract says all that its reader is told now:
  each rule of the old contract is ticked against where it went, and none is in two places.
- A test fails where `page-reader` names a book, a page or a letter of a notation; where a
  `config/reading.md` repeats a sentence of the spec; and where a moved section's number leads
  nowhere.
- The trial against the two old readers, as the step-skills design has it.

## Order

1. The editor's answers above.
2. The builder and `reading brief`, printing the letters, and the draft's own record.
3. `page-reader`, and `config/reading.md` for *Eskimo* first, being short and new.
4. The five pages, then the rest of *Eskimo*.
5. *The Chukchee*'s and the *Materials*' `reading.md`, only when the trial needs them. Their
   readers and `keying_spec.md` stay as they are until then.
