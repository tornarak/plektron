# The one text of a book

`harness/text.py`. The editor's decision of 2026-12-26: one canonical text, built from
the ground truth, which every later step reads. **Nothing after it joins, corrects or
rereads a line.** The keyed lines stay as they are: `gt/ocr/` says what is printed
where, the text says what it reads. It is built, never edited; a wrong word is fixed in
the line or in a ruling.

    gt/ocr, gt/fig (llm/ where published)  ->  1 load the lines
                                               2 set aside page numbers, running
                                                 titles, margin line numbers
    gt/zones, seams.md, notes.md           ->  3 group into blocks
                                               4 cut into words
    hyphens.md, the book's own whole
      words, the dictionaries              ->  5 join the broken words
    errata.md, transpositions.md           ->  6 apply the corrections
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
| group | the keyed zones; at a page turn a seam ruling, else label and indent agreeing | not joined, and asked |
| join | a ruling; never by rule inside native notation; the book's own whole words; a dictionary | the hyphen stays, and asked |
| correct | an erratum. Never a native form, unless `forms.md` rules the word `none` | the print stands, and `text check` fails |

- **A word is one thing wherever it is printed**, across a line end or a page turn. It
  belongs to the page it starts on.
- **The text reads the correction.** The print is kept on the word, and a reader is
  shown it in a generated erratum, in the original and beside the English alike. A
  correction does not take the English down (the editor, 2026-12-26).
- **Captions are blocks of the text**, off `gt/fig/`.
- **The spelling census counts only words nothing cut**, so no join feeds the evidence
  for another.
- **Marks are kept apart from the words.** One leak stands: the entity store's names are
  in the word list that closes a hyphen, so an alias can still change a word.

## The check

`text check` puts the pieces back and compares them with the lines read straight from
the stores: every printed character claimed once, in order. It shares nothing with the
builder but the file format.

## Moving over

Nothing reads the text yet. Each step deletes the join it replaces, and each difference
is explained before the switch: the page (`generate.page_blocks`), the native forms
(`context.tier1_terms`), the lexicon and the census (`detectors`), the reading view's
page-turn joins (`web/edition`), then the English, whose units are to be keyed by the
words and not by how a hyphen was settled. The reading-order check and the second-copy
comparison run on a machine's lines, before there is ground truth, and take the same
steps over those.
