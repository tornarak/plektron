# The one text of a book

`harness/text.py`. The editor's decision of 2026-12-26: one canonical text, built from
the ground truth, which every later step reads. **Nothing after it joins or rereads a
line.** The page alone sets a correction beside its print. The keyed lines stay as they are: `gt/ocr/` says what is printed
where, the text says what it reads. It is built, never edited; a wrong word is fixed in
the line or in a ruling.

    gt/ocr, gt/fig (llm/ where published)  ->  1 load the lines
                                               2 set aside page numbers, running
                                                 titles, margin line numbers
    gt/zones, page_join, note_runover      ->  3 group into blocks
                                               4 cut into words
    hyphen, the book's own whole
      words, the dictionaries              ->  5 join the broken words
    misprint, line_swap                    ->  6 apply the corrections
                                                      |
                                                  THE TEXT  -> check, against the lines
                                                      |
    entities, languages, phrases,
      citations, contents page             ->  7 mark
                                                      |
                             page, lexicon, English, agents, reports

## Who decides

| step | authority, in order | if none can |
|---|---|---|
| set aside | the zone's label; for a margin number, its offset into the margin | it stays in the text |
| group | the keyed zones; at a page turn a seam ruling, else label and indent agreeing, else a hyphen at the foot and a block labelled `Continued` | not joined, and asked |
| join | a ruling; never by rule inside native notation; the book's own whole words; a dictionary; a misprinted word is looked up as corrected | the hyphen stays, and asked |
| correct | an erratum. A native word only by the editor, one whole word for another, or what stands beside it | the print stands, and `text check` fails |

- **A word is one thing wherever it is printed**, across a line end or a page turn. It
  belongs to the page it starts on.
- **The text reads the correction.** The print is kept on the word, and a reader is
  shown it in a generated erratum, in the original and beside the English alike. A
  correction does not take the English down (the editor, 2026-12-26).
- **In a text glossed word by word** (`interlinear` in the manifest) a word broken at a row's
  end goes on in the next native row, over the small type between; a word of the small type
  carries `gloss`.
- **Captions are blocks of the text**, off `gt/fig/`.
- **The spelling census counts only words nothing cut**, so no join feeds the evidence
  for another.
- **Marks are kept apart from the words.** One leak stands: the entity store's names are
  in the word list that closes a hyphen, so an alias can still change a word.

## The check

`text check` puts the pieces back and compares them with the lines read straight from
the stores: every printed character claimed once, in order. It shares with the builder
the file readers and which store answers for the page, and none of the steps above, so
it cannot see a page read from the wrong store.

## Moving over

Each step deletes the join it replaces, and each difference is explained before the
switch. **Moved** (2026-12-26): the page (`generate.page_blocks`), the reading view,
which joins no word of its own now, the English, matched on letters, the native forms
(`context.tier1_terms`), the lexicon's walk (`detectors.native_corpus_context`) and the
captions (`Book.captions`), a plate's among them, whose native forms are marked, linked
and counted like the page's own, and the word lists (`Book.passages`). The reading-order
check and the second-copy comparison run on a machine's lines, before there is ground
truth, and take the same steps over those.
