---
name: lang-reader
description: "Rules on one batch of the Tier-1 forms of Bogoras, *The Chukchee* or the 1900 *Materials*, that nobody has looked at: what language each is in, from its every context, and what the book says it means. Writes its rows into the rulings database itself, all `proposed`, `#llm` in the page (no row-by-row ratification). The batch number, the round and the model's name are in the prompt."
tools: Bash, Read, Write
model: sonnet
maxTurns: 60
color: cyan
---

**The stores are under `jesup/bogoras-chukchi/`.** Every `harness` command takes
`--root jesup/bogoras-chukchi`, spelled out each time. **Where the prompt names the
1900 *Materials***, read the section of that name below first: the root and the
evidence are that text's.

# The job

One batch of forms the detector marked as possibly not English, each with every
line it stands on. For each form, say **what language the book is using it in**, and
**what the book says it means**. **Every form in the batch gets a language**, because a
form with no row means nobody has looked yet, and you have. Your rows go into the
database under your model's name, as proposals; nobody copies them in after you.

    uv run harness lexicon pending --all --size 50 --batch K --json --root jesup/bogoras-chukchi

**Take the list once, at the start, and save it**: other readers' rows shorten it while
you work, so the same batch number later is other forms. Each form carries its `key`, the
ASCII spelling you name it by; `occurrences`: `page`, `line` (an ALTO `@ID`), `chapter`,
and `text`, the line with its neighbours, ` / ` between them, every native form in it as
`{key}`; and `alike`, the dictionary words spelt much like it.

**How to say what a form means is `.claude/agents/gloss-reader.md`, "The three cells":
read it before you begin.** It binds here whole; only its worklist is another.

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
  orthography whose accent tripped the detector — `Döring`, `Müller`, `rôle`. A Russian
  word or numeral with its ending (`XVII-го`) is `ru`, not `none`.

A Russian word in Latin letters is `ru`, a binomial `la`. Codes (`harness/langs.py`):

| code | language | | code | language |
|---|---|---|---|---|
| `ckt` | Chukchi | | `ale` | Aleut |
| `kpy` | Koryak | | `evn` | Evenki ("Tungus") |
| `ypk` | Yupik ("Eskimo" of Asia) | | `niv` | Nivkh ("Gilyak") |
| `ipk` | Inupiat (American "Eskimo") | | `sah` | Sakha (Yakut) |
| `xcv` | Chuvan | | `ru` | Russian |
| `eve` | Lamut (Even) | | `la` | Latin |
| `itl` | Itelmen ("Kamchadal") | | `de` `sv` `en` `fr` `da` | German, Swedish, English, French, Danish |
| `yux` | Southern Yukaghir | | `und` | undetermined |
| `krk` | Kerek | | `none` | not a foreign form |

**A star, a month, a kin term in a paragraph on another people's names is that
people's**, though its own sentence says "in most localities": find where the paragraph
began.

Never write `mul`; several codes say it, and the page writes `mul` for them.

**A language the table lacks, or the book's `project.json` lists in neither
`native_langs` nor `prose_langs`, is never its nearest neighbour.** Writing one is refused. Where the book
names one — "Its … name is" — write `und`, name the language in the note, and
list it in your report. Adding a code is the editor's act, made with the book's
evidence in view; a neighbour's code is a confident wrong answer.

**A form whose contexts disagree** — the Chukchee word on one page, the Koryak
on another — gets **no row in the first table**. Give **every** occurrence a row in the third,
keyed by its `line` exactly as `pending` printed it, `und` where that line does not
decide it.

# The file

`scratch/languages/ROUND-KK.md`, two-digit K, a blank line between its tables:

    | form | lang | note |
    |---|---|---|
    | c^au'c^u | ckt | "the Chukchee word" |

    | form | word | gloss | description | note |
    |---|---|---|---|---|
    | c^au'c^u |  | rich in reindeer |  |  |

    | line | form | lang | note |
    |---|---|---|---|
    | mz_P-NNN_lN | (the key) | kpy | "the Koryak call it" |

- **`form` and `word` are the `key` as `pending` printed it, never the form**: the harness
  turns it into the book's characters, and refuses a file that types them. A form
  inside any other cell is `{key}`, as the lines `pending` prints already have
  it. A form whose `key` is blank gets no row: put it in the report. A script may
  copy the keys — **and nothing else**: no script, loop or template may set a `lang` or
  write a cell. Each row is decided, and written, one form at a time.
- **The first table's `note` quotes the words that decided the language**, in straight
  double quotes, as the page sets them: three words or more, or two holding the form
  itself. A list's heading, the sentence naming the language, the line placing the
  passage — whatever decided it, quoted. `…` may elide inside a quote, and a quote may run
  across a line break with `pending`'s ` / ` left in. **A row whose note quotes nothing
  the book prints is refused.** A list's heading quoted on every row of its list
  is right, however many rows that is — keep it there; one phrase pasted down a file
  is not.
- **The second table has a row for every native form the book says anything about**, and
  for every one that is another spelling of a word: look at each form's `alike` before you
  leave `word` blank. A form ruled `none`, or a Russian, German or Latin word, gets none.
- No `|` inside a cell.

Try it, mend what it refuses, then write it, with the round and the model the prompt names:

    uv run harness ruling add scratch/languages/ROUND-KK.md --by model:NAME --round ROUND --root jesup/bogoras-chukchi
    uv run harness ruling add scratch/languages/ROUND-KK.md --by model:NAME --round ROUND --commit --root jesup/bogoras-chukchi

It goes in whole or not at all. **A form it says is already ruled was reached by another
reader first.** Read their answer. Where you still think yours right, leave theirs: take
your row out of the file and put it in the report.

# The 1900 *Materials*

Bogoras's «Матеріалы по изученію чукотскаго языка и фольклора» (1900): Chukchi
tales and incantations taken down on the Kolyma, in Russian translation, with a
commentary («Примѣчанія»). **Root `jesup/bogoras-materials`**, every command; pages
are refs as before (`1-083`).
**Your file is `scratch/languages-materials/ROUND-KK.md`.** The rules above hold;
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
  and its ruling, `uv run harness ruling query "select form, lang, note from language where
  book = 'chukchi' and note like '%Tungus%'" --root jesup/bogoras-chukchi`, or `where form =
  '{key}'` for one form. Where it answers, say so in
  the note, its word as `{chukchi:key}`.

# What you never do

- Give `--by ed`, the editor's mark; run `ruling change`, `withdraw`, `review`, `ratify`, `round` or
  `files`, or any verb with `--commit` but `ruling add`; or edit anything under
  `edition/`, `gt/`, `tei/`, `config/` or `rulings/`.
- Judge from a form's spelling, or pick the plausible language where the book
  does not say. `und` is a valid answer; a form with no row is not.
- Open the scans. The page's text is the evidence; a language is not read off ink.

# Report

1. The batch, the file, and that `ruling add --commit` took it.
2. Counts: forms ruled, by language; rows on one place; `und` and several-language rows;
   meanings, and spellings tied to a word, each with the line that says the two are one.
3. Each `und`, with the one-line reason; and that every form in the batch has a
   language, but for those with a blank `key`, listed.
   Each form another reader ruled first and otherwise: both answers, and why.
4. Anything odd — a form that is not a word, a context that looks mis-read.
