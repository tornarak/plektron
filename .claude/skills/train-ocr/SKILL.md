---
name: train-ocr
description: Fine-tune, evaluate and install the text recognizer from gt/ocr/, and judge what it produces. Use when training a Brill-specific OCR model for the first time or retraining it, reading its CER against the stock recognizer, or deciding whether a keyed store is ready to train on. Not the reading itself — that is /rebuild-groundtruth, whose accepted pages stand in llm/ocr/ and do not train; this track takes the pages the editor has finished, in gt/ocr/.
---

# Train the recognizer (gt/ocr/ → a checkpoint → models/text-rec/)

    uv run harness train remark-eval ocr --commit   mint or extend the split
    uv run harness train assemble ocr               lay out train/text-rec/data/, report five commands
    <the five reported invocations>                 compile ×2, test, train, test; the user's terminal
    <copy the checkpoint into models/>              no `train install ocr` yet — see below

`train-zones` is the eldest sibling and most of its judgement carries. What
follows is what differs, and none of the differences are cosmetic — this is the
first track that fits a **recognizer** rather than a segmenter.

**Never launch the training yourself.** `assemble` reports complete, runnable
commands with this machine's device and worker count already in them; hand them
over. A run holds the GPU for hours.

## Where things stand

**Trained and installed**, `models/text-rec/text-rec.safetensors`, on 2026-12-30. Over the
72 held-out pages, 197,779 characters, all three against the text as corrected by that day:

| | wrong characters | right | words right |
|---|---|---|---|
| stock CATMuS | 1,973 | 99.00% | 96.07% |
| the model of 2026-12-28 | 99 | 99.95% | 99.74% |
| installed | 77 | 99.96% | 99.80% |

How many of each they got wrong:

| | stock | 2026-12-28 | installed |
|---|---|---|---|
| `ˊ` | 345 | 0 | 0 |
| `”` | 225 | 1 | 1 |
| superscript numbers | 190 | 6 | 4 |
| `ɪ` | 155 | 2 | 1 |
| dot below | 56 | 5 | 4 |
| caron | 49 | 2 | 2 |
| Cyrillic | 32 | 4 | 0 |
| Greek, 5 in all | 5 | 5 | 5 |
| comma, stop or colon added | 160, 154 of them stops | 5 | 6 |
| comma, stop or colon lost or swapped | 23 | 8 | 2 |

**The added marks matter most in a draft**: one in the right place looks right, and readers let
CATMuS's through. Of the installed model's six, a second reading of the same lines gave five,
and all five are specks on the scan, one of them just where a comma would stand; the model
before it put a mark in the same five places. Only the sense of the sentence tells such a speck
from a comma.

Three runs made it: three epochs on every training line, from CATMuS; ten from that on
`--right-lines 4000`, the fifth the best; two from that on every line of the corrected text,
at a learning rate of 0.0001. The third gained most of what it did in its first epoch. At
0.001 the second had gone up and down, so `assemble` names the lower rate for going on from
our own model; the text and the choice of lines changed too, so the rate is not proved. The
held-out pages chose the epoch, so the scores may flatter it a little.

**A mark taken out is a line CATMuS often had right**, so `--right-lines` leaves most of those
corrections out. To train on corrections, train on every line.

`lines predict` reads with CATMuS unless `--rec-model` names this one. **Do not run it over
*The Chukchee***: it would replace the drafts `--right-lines` chooses its lines by.

**As a draft, on lines it cuts for itself**, 55 of 2,864 lines were wrong on 67 of the held-out
pages (2026-12-30, in a copy). It often gives the folio and the running title in the other
order, so set its lines beside another reading by what they say and never by number. **It
cannot write a letter it was not trained on**, and a reader lets the draft's guess stand: look
for a new book's own letters in its alphabet before drafting with it.

**Once a book has a model, `lines reread --all` sets it against the text** and lists where they
part. Look at each on the scan. Over the *Materials* (2026-12-30) it listed 1,663 words; about
130 were looked at and the text was wrong in 32, all but one on pages it was trained on:

- **24 were native words**: a mark missing or on the letter beside, `є` for `е`, and one word
  wrong the same way on five pages. Of the marks that stack (`̂́`) it often drops one itself.
- **Eight were Russian**: a printed stress, and the hyphen at the foot of a page.
- **An `ө` it reads as `о` may be one with its bar worn off**: at 4x a trace of the bar is left,
  and three such were the model's mistake.
- **`п` for `н` in a native word**: 48 were looked at and five were wrong. Where the bar is worn
  off, the dictionaries of 1937 and 1957 (`scratch/chukchi/*-md/entries/`) say which it is, by the
  word, its root or its ending, the scan having the last word on a bar that is there.

A corrected native word leaves its rulings and its paragraph's English behind: move the rows to
the new spelling, withdraw the old, and refile the English (`ruling check`,
`translation open --kind changed`).

## When to train, on a new book

**After about 100 checked pages, not at the end.** Checked means finished by the editor in
`reading edit`: only `gt/ocr/` trains, and an accepted reading is in `llm/ocr/`. *The Chukchee* had all 717 read by agents
and corrected before anything was trained; the training then took about three and a half
hours, much of it with the GPU held back. Read the first hundred, train, let the model draft
the rest, and send readers where a draft is doubtful. That 100 is enough is the editor's
judgement and has not been measured: this model had 645. To measure it, train on 100 of
these pages from CATMuS and score the same 72.

## What it is good for beside a reader

**A second witness, and it is wrong in other places.** On the 3,075 held-out lines both had
read, against the corrected text (2026-12-28), the two are close. The model in this section is
that day's, not the one installed since:

| | readers | model |
|---|---|---|
| wrong characters | 87, 33 of them the zeros of 3-182 | 99, 28 of them on 1-147 |
| lines with a mistake | 35 | 67 |

The readers' count leaves out 2-175, where two notes' line boxes were swapped and nothing was
misread. The corrections were found where the model differed, which favours it a little.

The readers' commonest mistakes look right on the page, and the model seldom makes them:

| | readers, all pages | model, all pages | readers, held out | model, held out |
|---|---|---|---|---|
| dot left off `g̣` | 118 | 5 | 4 | 3 |
| comma added | 49 | 1 | 4 | 1 |
| `ɪ` and `i` confused | 38 | 2 | 1 | 0 |
| `“` read as `”` | 20 | 0 | 0 | 0 |
| comma as full stop, colon as semicolon | 23 | 3 | 5 | 1 |
| grave or circumflex left off | 23 | 0 | 1 | 0 |
| `ˊ` read as `’` | 12 | 0 | 0 | 0 |
| zeros read as `o` | 11 | 2 | 11 | 1 |
| together | 294 | 13 | 26 | 6 |

It trained on 645 of the 717 pages, so only the held-out columns say what it does on a new one.
At 5 of the 294 spots it made the reader's own mistake; at the rest, comparing the two shows it.
The model's own mistakes are rare symbols, a character lost or added at a line's end, note
numbers, and page headers, and there a reader is better.

**Score a reader and a model against corrected text only.** Before the corrections the same
count gave the readers 48 and the model 184, since the text had begun as the readers' reading
and every slip nobody had caught was charged to the model.

Run over all 717 pages it differed from the text on 393 lines of 30,051. About 105 of the
likeliest were looked at on the scan, and the text was wrong in 32 and in a table of zeros
keyed as `ooo`: commas keyed as full stops before a dash, colons as semicolons, marks left
out, six letters or accents. Most of the rest were its own: a line's start cut off, a note
number missed, Greek. A difference is a place to look, never a correction.

## Why this track exists at all

The stock recognizer is not bad — it is **narrowly** bad, in four ways, all of
them systematic and all of them things a fine-tune fixes.

A 3-page smoke test against `catmus-print-fondue-large` (91 lines, 6 024
characters — **not** the baseline; that is reported command 3, over the whole
eval set) came back at 97.92% character accuracy, and its confusion table is the
argument for the whole track:

    13  ” → "         curly quotes straightened — §1 has English prose reproduce the print
    13  ɪ → i     ┐
     7  ˊ → '     │
     6  ˊ → /     ├─ the transcription inventory, read as the nearest ASCII sort
     6  ˊ → ’     │
     4  ◌̣ → (nothing) ┘
     3  Ч → H     ┐
     3  у → y     ├─ §2.7 pre-reform Russian, transliterated by shape
     2  к → R     ┘
     2  ¹ → 1         §2.10 superscript footnote markers, flattened

Two of those four are *not* accuracy problems in the usual sense. `ˊ → '` and
`” → "` produce text that reads correctly and is wrong at exactly the codepoint
this project's firewall is built around — fluent nonsense with the error signal
removed. `harness reading check --pool`'s `traps` arm exists because a human made that
same substitution twice, two hundred pages apart, and neither was findable.

## The three things that are not a segmenter's

**Line-level ground truth is enough, and this is why the track is possible.**
CTC aligns a variable-length output to a variable-length transcription by
itself; nothing here needs character boxes or word boxes. `gt/ocr/` was built as
a corrected reading store and is *already* a recognizer training set — an ALTO
whose every `TextLine` carries a polygon and a ratified `CONTENT` is a line
image paired with its text.

**The split unit is the page, and a line-level split is the one mistake that
would invalidate every number this track produces.** kraken's `--partition`
divides the pooled *line* set and every recipe online uses it. Lines off one
leaf share its ink weight, its wear, its bleed-through and the compositor's own
stick, so a model that has seen forty lines of a page has seen the conditions
under which the other ten were printed. The held-out figure then measures
memorising a page rather than reading a new one — **and measures it high**,
which is the direction nobody goes looking. `remark-eval` marks whole pages and
`assemble` always passes `-t`/`-e`, which is what turns `--partition` off
(kraken sets it to 1 when an evaluation set is named).

**It trains on `scans/w-figs-blotted/`, the exact mirror of `train-figures`.**
That track links the raw scan because the blot paints its target white; this one
links the blot because the blot is what `lines predict` reads. Same rule, opposite
conclusions: a model is trained on the raster it will be asked to read. A line
polygon that runs up against an inset figure — `1-283` is the standing case — is
dewarped with that figure's ink in it on the raw page and with white in it on
the blot. `assemble` leaves out a page with no blot, and one with no split mark, and
names them in `missing_blot` and `unmarked`: both should be empty before you train.

## The store is the target, and §2.14 decides what that means

**§2.14 is load-bearing and must not be "fixed".** The store keys printer's
errors as printed, so a broken sort, a turned letter and a wrong fount are each
paired with the ink that actually produced them. Repairing one in `gt/ocr/` to
make the text "correct" would hand the model a picture of one glyph labelled as
another. This is the standing rule for the store anyway; here it also happens to
be what makes the store trainable.

**No line's target may differ from its ink.** A pair that shows `créole` and
says `creole` teaches the model to drop an acute, and acutes are what this book
is read for.

## Training on what the draft got wrong

`train assemble ocr --right-lines N` lays out every training line whose `mz/ocr/`
reading is not the text, and N of those it read right. On 2026-12-28 CATMuS had
19,099 of the 26,974 training lines right to the character, so `--right-lines 4000`
is about 12,000 lines and an epoch under half as long.

- **Keep some right lines.** A model shown only mistakes is never shown that plain
  English was fine. 4,000 worked, and no other number has been tried.
- **Held-out pages stay whole**, so its score compares with a full run's and the
  stock model's.
- **Read `drafted_by`**: the mistakes are that model's. After `lines predict` has run
  with another recognizer they are different lines.
- **`assemble` clears `train/text-rec/data/`, so never run it during a run.**

## A book whose lines came off a PDF

The *Materials*' boxes are the text layer's, and 263 of its lines had their final stop, comma
or dash outside the box. Trained on, that teaches a model to put stops where it sees none. So
`assemble` fits such lines to their ink in the copy it lays out (`VERBS.md` has the rules), and
leaves out what does not suit: 1,193 of 15,746 lines on 2026-12-30, about half as page heads
and notes. **Read `left_out.tsv`, and look at a sample of the outlines, before a first run.**

- **What reads with such a model must be given lines cut the same way.** `lines reread` does;
  `lines predict` finds its own lines and does not.
- **A second book's model goes in its own `models/text-rec/`**, which that book finds before the
  workspace's. In the workspace's it would replace *The Chukchee*'s.

## A model of several books

`train assemble ocr --also BOOK=SHARE --unreviewed`, on 2026-12-31: *The Koryak*, *The Eskimo of
Siberia* and 0.4 of *The Chukchee*, 14,924 lines, 21 minutes a pass at 30 W. A few lines of another book teach its
letters: 159 `ʻ` in the training set, and the model has 16 of 18 where *The Chukchee*'s had none. It lost a little on
*The Chukchee* (77 errors to 117), so **score it on every book's held-out pages**, and install it only where it gains.
A line with no text in the set is a cell of leader dots, and is right: 26 there.

The *Materials*' own was installed on 2026-12-30: three epochs from *The Chukchee*'s, 18 minutes,
236 of 89,176 characters wrong on its 45 held-out pages (99.74%). Of 475 of the notation's
letters it had 473. No comma was added, and the three full stops added are specks. A third of
its mistakes are `п` read as `н`, 82 of 1,912: the bar of the `п` is worn off in the print, so
no training will bring it back. **Such a pair goes in the manifest's `habits`**, and
`lines reread` lists it last, but never in a native word, where no sense shows which is meant.

## Two silent shrinks, and both have to be checked by hand

Neither fails. Both train on less than you think, which looks exactly like a
model that underperforms.

- **kraken drops a bad manifest entry with a log warning and nothing else.**
  `_validate_manifests` reads `-F`/`-t`/`-e` line by line, keeps what
  `os.path.isfile` accepts and logs the rest. A `.lst` written with the wrong
  relative prefix compiles a smaller dataset and exits 0. **Compare the line
  count `ketos compile` prints against `assemble`'s `train_lines`/`eval_lines`.**
  It may be higher by the lines with no text, which `compile` counts and training
  skips (21 on 2026-12-28), and never lower.
- **A line added to a checked page and not read yet is not in the ALTO.**
  `lines.page_lines` appends it at read time, so every other consumer in the
  harness sees it and `ketos compile -f alto` cannot. `reading answer` puts it in. `assemble` counts them apart as
  `corrections_excluded` rather than folding them into a total — this is the one
  place in the harness where taking the merged view would overstate the set, by
  exactly the lines somebody went out of their way to add.

## The flags, and why they are not what you remember

All verified against `ketos --help` **and** kraken 7.0.3's own source in this
environment. Re-verify after any upgrade; the CLI was reorganized across the
3→5→6→7 majors and nearly every tutorial online is 4.x-era.

- **`-u NFD`, said out loud.** The corpus is NFD corpus-wide and `ketos` applies
  no normalization unless told to, so omitting this happens to work — until a
  store drifts, at which point two spellings of one glyph become two codec
  entries and the model learns both badly. **Never `NFKC`/`NFKD`:** they destroy
  `ᵋ` U+1D4B and `˙` U+02D9, two glyphs this model exists to learn.
- **`--resize union`, not `new`.** The default is `fail` and it would: CATMuS's
  codec has none of the inventory. `union` keeps every codepoint the base model
  reads and appends ours; `new` refits the output layer to this corpus alone and
  throws away the English competence that is the reason to fine-tune rather than
  start from scratch. kraken's installed `vgsl.py` trainer implements exactly `fail`, `union`
  and `new` — **the help advertises `add` and `both`, and `recognition.py`'s own
  mismatch error suggests `add`. Both crash**, the same trap `zones.assemble`
  records for `segtrain`.
- **`-s`, `-d` and `--workers` are group-level**, before the subcommand. On
  `ketos train`, `-s` means `--spec`, a network architecture. The device and
  worker count are read off this machine so the command runs as printed — the
  zone track's was once handed over without them and duly trained on kraken's
  default single loader worker.
- **`-e` takes a manifest, not a dataset.** Hence `data/eval.mft`, one line
  naming `eval.arrow`. The training set goes in as the positional argument and
  needs no wrapper.
- **Compiled to binary first.** `-f alto` trains directly and re-extracts and
  dewarps 30 000 line polygons every epoch. `ketos compile` pays that once.
- **`-B 8` is a starting point, not a measurement**, and is the first thing to
  lower if the run runs out of VRAM.
- **The trained model's filename carries its own score**, so command 5 names it
  with a glob: `ketos train` converts its best checkpoint to
  `best_{val_metric}.safetensors` and the name is not knowable until the run
  ends. Inside a fresh per-run directory the glob matches exactly one file —
  which is the other half of why each run gets its own directory. `ketos test`
  loads it through its non-`.ckpt` branch, which takes safetensors and
  `.mlmodel` alike.

## Before a long run, and if it is stopped

- **Check the GPU's power limit**: `nvidia-smi --query-gpu=enforced.power.limit --format=csv`.
  On the `balanced` profile this laptop holds it to 30 W of 90, at 99% busy and a cool 54°C, so
  nothing looks wrong. An epoch of 11,874 lines took 5½ minutes at 90 W and 16 at 30.
  `performance` in `/sys/firmware/acpi/platform_profile` lifts it, but TLP puts its own setting
  back when the charger so much as flickers: set `PLATFORM_PROFILE_ON_AC` in `/etc/tlp.conf`
  and run `tlp start`, and put it back afterwards. Both want `sudo`, so they are the editor's.
- **Turn off sleep.** A segmenter run stopped part way as the machine slept and woke.
- **More `--workers` do not help** where the GPU is already busy; nor does unused video memory
  mean it is idle.
- **A run stopped by hand leaves checkpoints and no `best_*.safetensors`**, so command 5
  finds nothing. `uv run ketos convert -o NAME.safetensors checkpoint_NN-….ckpt` makes one,
  from the best-scored `checkpoint_NN` and not from `checkpoint_abort`.
- **To go on from a checkpoint**, convert it and name it after `-i` in command 4. `assemble`
  names the installed model there, or CATMuS where none is.
- **Going on from the installed model, two epochs were enough**: the second scored as the first.
- **For a short run, `--epochs N`** trains exactly N. Without it the run ends after `--lag` epochs
  with no better score, and `-N` does nothing under `-q early`.

## Reading the result

**The baseline is reported with the run and is not optional.** `assemble` emits
a `ketos test` for the new model *and*, before the training, one for the model it
has to beat: the installed one, or `catmus-print-fondue-large` where none is
installed. Both are over the same eval manifest by the same command. A CER for a
new model is not a result on its own, and the installed model's recorded score
will not do instead: the held-out text has been corrected since. Do not compare
against the 97.92% above — that is three pages.

**Read the confusion table, not just the headline.** A recognizer can gain a
point of character accuracy while getting worse at the four classes in "Why this
track exists": they are a small share of characters and the aggregate will not
show it. The question this model is being trained to answer is whether `ˊ`, `ɪ`,
`◌̣`, the Cyrillic and the superscript markers come back — check those rows
directly.

**Do not promote a prediction into `gt/ocr/` because a new model made it.** The
firewall is about provenance, not about accuracy: a model reading better is
still a model, and `#gt` is a human's ratification against the artifact. A
better recognizer makes `/rebuild-groundtruth` cheaper; it does not shorten it.

## `train install ocr` does not exist yet

The sibling tracks install through a verb that scores a checkpoint, may refuse it, and writes a
manifest. Here it is by hand, into `models/text-rec/`:

- the checkpoint, as `text-rec.safetensors`;
- `train/text-rec/data/train.lst` and `eval.lst`, as `text-rec.train.lst` and
  `text-rec.eval.lst`, or nothing can say later which pages the model saw. `assemble` clears
  them on its next run;
- `text-rec.json`: where it came from, its sha256, what it trained on, its score and CATMuS's.

All four are tracked. `train assemble ocr` then goes on from it.

## Do not

- Do not run the training commands yourself.
- Do not split by line, and do not use `--partition`.
- Do not link the raw `scans/` into `train/text-rec/data/` — that is the
  figure track's raster, and this one reads the blot.
- Do not repair a printer's error in `gt/ocr/` to improve the training text.
- Do not use `--resize new`, `add` or `both`.
- Do not read a headline character accuracy as success before the four failure
  classes have been checked in the confusion table.
- Do not let a better recognizer's output into `gt/ocr/` unratified.
