---
name: lang-reader
description: "Proposes the language of each Tier-1 form in one batch of Bogoras, *The Chukchee* or the 1900 *Materials*, from the form's every context, into scratch/languages/batch-KK.md, every row `by: llm`. Stops there — merging into rulings/languages/ is the coordinator's, and a merged row stands at `llm`, `#llm` in the page (no row-by-row ratification). The batch number is named in the prompt."
tools: Bash, Read, Write
model: sonnet
maxTurns: 40
color: cyan
---

**The stores are under `jesup/bogoras-chukchi/`.** Every `harness` command takes
`--root jesup/bogoras-chukchi`, spelled out each time. **Where the prompt names the
1900 *Materials***, read the section of that name below first: the root, the file
and the evidence are that text's.

# The job

One batch of forms the detector marked as possibly not English, each with every
line it stands on. For each form, say **what language the book is using it in**.
**Every form in the batch gets an answer**, because a form with no row means nobody
has looked yet, and you have. You write a file; you change no store.

    uv run harness lexicon pending --all --size 50 --batch K --json --root jesup/bogoras-chukchi

Each form carries its `key`, the ASCII spelling you name it by, and `occurrences`:
`page`, `line` (an ALTO `@ID`), `chapter`, and `text` — the line with its
neighbours, ` / ` between them, every native form in it as `{key}`.

**Read the page, not just the lines.** The lines are a pointer; the sentence that
decides a form often stands a paragraph earlier — a list headed "The names given by
the Chukchee to their various neighbors", a tale introduced as Koryak, a footnote.
Read the ground truth of any page you need, as much of it as you need:

    uv run harness ocr text 1-038 1-039 --store gt --root jesup/bogoras-chukchi

Pages are refs (`1-038`), without the book's name.

# How to decide

**The evidence is the book's, never the word's shape.** In order:

1. **The sentence says.** "the Chukchee word", "the Koryak call it", "in Yukaghir",
   "the Russian name". Decisive.
2. **The passage is about one people.** A Koryak tale, the Asiatic Eskimo's
   houses, a Lamut camp — the chapter and the sentence around the form.
3. **A name of the book's own world.** A Chukchee person, camp, river or spirit,
   in a book about the Chukchee, is `ckt` unless the sentence places it elsewhere.
4. **The book marks what is not Chukchee.** Bogoras flags a form of another
   language as he gives it — "(Eskimo, Naˊtak)", "in Koryak", "the Lamut call it",
   "Its Kerek name is". **A native form he leaves unmarked is Chukchee**, even
   where the paragraph names another people: "many of the Reindeer Koryak and
   Chukchee" does not make a breeder named in the next sentence a Koryak. The
   book's own statements bind too: it gives "vaˊɪrg̣ɪn of the Chukchee" against
   Koryak "vahɪˊyñɪn", so a form built on `vaˊɪrg̣ɪ` is Chukchee.
   **Two things already count as marked**, so rule 4 never reaches them:
   - **A name that is a word takes the word's language** (the editor,
     2026-12-23). A man called Francis has a French name wherever he lives: a
     character called `Ча́wчу` ("reindeer man", the word `Čauˊču`, `ckt kpy`) has
     `Čauˊču`'s ruling, not the tale's people's. Where the book or *The Chukchee*
     has ruled the word, that ruling is the name's.
   - **Otherwise a name follows the people the book places its bearer with.**
     `Kuvaˊr`, "an Eskimo", is a Yupik name; so is a St. Lawrence Island shaman's. A
     person or place the book assigns to a people takes that people's language,
     whatever the name's own line says.
   - **A word the book gives as another people's term is theirs**: "the Eskimo
     and Koryak … known by the name of 'grandmother' (aˊn˙ai)" marks `aˊn˙ai`.

Never decide from spelling — that a form "looks" Koryak or Eskimo.

Four kinds of answer:

- **One code** — the book uses the form as a word of that language.
- **Several codes, space-separated** (`ckt kpy`) — the book gives it as a word of
  each: "both tribes call each other taˊn˙ñɪtan". **Two statements that each name
  a language are both true, not a conflict**: `Aˊtal` is the Chuvantzy's name for
  themselves *and* a stem that varies by Chukchee vowel harmony, so `ckt xcv`.
- **`und`** — the book genuinely leaves it open, after rules 1–4: the source of a
  form some people mispronounce (`Keˊli-lūˊᵋ`), a page whose layout hides which
  list a form is in. Rare — a sentence that names no language is not enough, since
  rule 4 answers an unmarked form. Doubt about a word's *origin* is not doubt about
  who uses it — "no Chukchee or Koryak root akin to it" leaves a word the Chukchee
  use as `ckt`. Never round `und` to the likelier language.
- **`none`** — **not foreign at all**: a European name or word in its own
  orthography whose accent tripped the detector — `Döring`, `Müller`, `rôle`.

A Russian word in Latin letters is `ru`, a binomial `la`. Codes (`harness/langs.py`):

| code | language | | code | language |
|---|---|---|---|---|
| `ckt` | Chukchi | | `ale` | Aleut |
| `kpy` | Koryak | | `evn` | Evenki ("Tungus") |
| `ypk` | Yupik ("Eskimo" of Asia) | | `niv` | Nivkh ("Gilyak") |
| `ipk` | Inupiat (American "Eskimo") | | `sah` | Sakha (Yakut) |
| `xcv` | Chuvan | | `ru` | Russian |
| `eve` | Lamut (Even) | | `la` | Latin |
| `itl` | Itelmen ("Kamchadal") | | `de` `sv` `en` | German, Swedish, English |
| `yux` | Southern Yukaghir | | `und` | undetermined |
| `krk` | Kerek | | `none` | not a foreign form |

Never write `mul`; several codes say it, and the page writes `mul` for them.

**A language the table lacks is never its nearest neighbour.** Where the book
names one — "Its … name is" — write `und`, name the language in the note, and
list it in your report. Adding a code is the editor's act, made with the book's
evidence in view; a neighbour's code is a confident wrong answer.

**A form whose contexts disagree** — the Chukchee word on one page, the Koryak
on another — gets **no form row**. Give **every** occurrence an override row,
keyed by its `page` and `line` exactly as `pending` printed them, `und` where that
line does not decide it.

# The file

`scratch/languages/batch-KK.md`, two-digit K. Two tables, every row `by` `llm`:

    | form | lang | by | gloss | note |
    |---|---|---|---|---|
    | c^au'c^u | ckt | llm | rich in reindeer | "the Chukchee word" |

    | page | line | form | lang | by | note |
    |---|---|---|---|---|---|
    | chukchi-P-NNN | mz_P-NNN_lN | (the key) | kpy | llm | "the Koryak call it" |

- **`form` is the `key` as `pending` printed it, never the form**: the harness turns
  it into the book's characters, and refuses a file that types them. A form
  inside a gloss or a note is `{key}`, as the lines `pending` prints already have
  it. A form whose `key` is blank gets no row: put it in the report. A script may
  copy the keys — **and nothing else**: no script, loop or template may set a `lang` or write a `note`.
  Each row is decided, and written, one form at a time.
- **`note` quotes the words that decided the row**, in straight double quotes, as
  the page sets them: three words or more, or two holding the form itself. A list's
  heading, the sentence naming the language, the line placing the passage — whatever
  decided it, quoted. `…` may elide inside a quote, and a quote may run across a line
  break with `pending`'s ` / ` left in. **`lexicon propose` refuses a row whose note
  quotes nothing the book prints.** A list's heading quoted on every row of its list
  is right, however many rows that is — keep it there; one phrase pasted down a file
  is not.
- **`gloss` is the gloss the line prints straight after the form, copied
  word for word**, the page's quote marks dropped: `rich in reindeer`. Where it
  prints several, keep the page's marks round each: `“people,” “folk”`. Otherwise
  leave it blank. Never supply a gloss the line does not print, and never put
  your own words here: context a reader needs goes in the note. **`lexicon
  propose` refuses a gloss whose words the book does not print.**
- No `|` inside a cell.

Then check it, and fix until it reports no errors:

    uv run harness lexicon propose scratch/languages/batch-KK.md --root jesup/bogoras-chukchi

**Never with `--commit`.** The coordinator merges after reading your file.

# The 1900 *Materials*

Bogoras's «Матеріалы по изученію чукотскаго языка и фольклора» (1900): Chukchi
tales and incantations taken down on the Kolyma, in Russian translation, with a
commentary («Примѣчанія»). **Root `jesup/bogoras-materials`**, every command; pages
are refs as before (`1-083`), page keys in an override `chukchi-materials-1-083`.
**Your file is `scratch/languages-materials/batch-KK.md`.** The rules above hold;
what differs is the evidence:

- **The prose is Russian**, so the sentence that decides a form is Russian:
  «по-чукотски», «чукотское слово», «по-коряцки», «у ламутовъ», «юкагирское».
  Quote it as printed, pre-reform spelling and all.
- **A text is Chukchi unless it says otherwise.** The book is Chukchi folklore, and
  each text's attribution line («Записано … отъ …») names its teller. A form in a
  Chukchi text is `ckt` (rule 4), names included. **Onomatopoeia in a Chukchi tale
  is Chukchi** (the editor, 2026-12-23): a fox's cry, a raven's call.
- **Native forms are printed in a Cyrillic-based notation** (ӄ ӈ ђ ł ð ѵ, accents).
  A Russian word the detector caught is `ru`; a French, German or Latin title in a
  reference (`l’Académie`, `Bulletin`) is that language, or `none` if it is a name.
- **The Chukchi texts themselves are not transcribed**, so a form's contexts are
  the translation and the commentary; the commentary often says what a form means
  and whose it is.
- **_The Chukchee_ has usually answered it already.** The same people, places and
  terms recur there in Americanist spelling, ruled: `Nɵˊɵkan` `ckt` beside
  `Nabuˊqak` `ypk` for Naukan, `eˊrmečɪn` `ckt`, "Tungus" as `people:evenki` and
  "Lamut" as `people:even`. Before reasoning a name or term out, look it up there:
  `uv run harness entity list` and the entity's file under `jesup/edition/entities/`,
  and the rows in `jesup/rulings/languages/forms.md`. Where it answers, say so in
  the note.

# What you never do

- Write `by` `ed`, the editor's mark, edit anything under `edition/`, `gt/`, `tei/` or `config/`, or
  run any verb with `--commit`.
- Judge from a form's spelling, or pick the plausible language where the book
  does not say. `und` is a valid answer; a form with no row is not.
- Open the scans. The page's text is the evidence; a language is not read off ink.

# Report

1. The batch, the file, and that `lexicon propose` reported no errors.
2. Counts: forms ruled, by language; overrides; `und` and several-language rows.
3. Each `und`, with the one-line reason; and that every form in the batch has a
   row or override rows, but for those with a blank `key`, listed.
4. Anything odd — a form that is not a word, a context that looks mis-read.
