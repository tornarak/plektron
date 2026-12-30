# *The Eskimo of Siberia* (Bogoras, 1913)

For the next session: what this book is, what has been done to it, and what the editor owes.
How far each page has got is `harness corpus state --all --tally --root jesup/bogoras-eskimo`.

## The book

- Memoirs of the Museum XII, Part III, which reprints Jesup Expedition VIII, Part III. Pages
  417 to 456, from a **DjVu** of 52 leaves, 300 dpi (`docs/rasters.md`, "A source that is a
  DjVu"). The PDF in `pdfs/` is made from it.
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
  1-013 to 1-050, and 1-007, the volume's Contents, made text on the editor's word. No picture
  in the book.

- **Apparatus**, 2026-12-30: the Contents (1-011) and the note on letters (1-050), each read by
  two agents. The Contents' twenty entries are the same in both and were read against the scan;
  it is in at `#llm`. The letters are in force. No list of illustrations, no works cited.

## Waiting on the editor

- Whether the Contents is approved (`apparatus approve contents`), and that the mark in "The
  Shaman Aˊbla" is the stress mark.
- `read_twice`: at 0.05 one or two pages of this book are read twice; 0.2 is proposed.

- 1-051, an empty sheet of the cover's paper: one reader called it a cover, one a blank.

- The bibliography in `tei/corpus-header.xml` is a model's reading of 1-005, 1-009 and 1-011.
- What to call two languages the book names: "the so-called language of the to'rnaraks" (the
  spirits; note on 1-031), and Labrador Eskimo (one word, note on 1-047). Asked when the words
  are ruled.
