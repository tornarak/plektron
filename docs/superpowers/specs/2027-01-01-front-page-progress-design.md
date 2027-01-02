# The front page: progress on every volume, and one statement of sources

Approved by the editor, 2027-01-01.

## Why

The public page lists two books and says "TBD" of the rest, though four more are read. A visitor
should see that the whole series is under way, and what state each book is in.

## Goals

- Every volume of the series shows how far it has got, whether or not it is public.
- Sources and licences are said once, not once a book.

Not goals: a new look; publishing any further book; changing what `publish` means.
It would be a failure if a book nobody has checked looked finished, or if a count were typed by hand.

## Approaches

1. **A bar a stage, divided by rank** (picked). Says how far a book is, and on whose word.
2. One "pages read" bar. Every text page of all six books is read, so all would be full.
3. "In preparation" alone. Hides how far each has got.

For the sources:

1. **Each header keeps its full statement, and the page shows an identical entry once** (picked).
   The EPUB and the PDF print theirs from the header.
2. One list in the workspace. A book's own file would no longer carry its credits.

## Progress

- **A table of tall bars with nothing between them**, each divided by provenance, a dark saturated colour a rank,
  in the order `#ed`, `#gt`, `#llm`, `#mz`, what is not done near black. On it in white, only how far: `802/802 zoned`.
- **Pointing at a part outlines it in white and says what it is**, by CSS alone; so does a tap, or the tab key. There is
  no key and no breakdown on the page beside that (the editor, 2027-01-02).
- The stages, in the README's order: **zoned, transcribed, ruled, translated, proofread**. Translated is only for a
  text that keeps translations. Scanning is no stage: it takes minutes, and every book here has been through it.
- The total is the text's pages of text: no plates, blanks, covers, maps or apparatus.

  | stage | a page counts when | its provenance |
  |---|---|---|
  | Zoned | its zones are in `gt/zones/` or `llm/zones/` | `#gt`, `#llm` |
  | Transcribed | its text is in `gt/ocr/` or `llm/ocr/` | `#gt`, `#llm` |
  | Ruled | its page is built, and `ruling open` has no `band`, `page_join`, `note_runover`, `compound`, `word`, `hyphen` or `which_entry` question on it | the book's marks by `@resp`, all four |
  | Translated | its English is `done` | the rank of its units |
  | Proofread | a `pages` round of agents that came back had it | the issues filed, `#ed` and `#llm` |

- **Ruled is fuzzy**, so its rule is the one above and nothing else. `no_entry` does not count: names without
  an entry are no backlog. Nor do `spelling`, which proofreading settles, and `picture_text`.
- Its provenance counts marks and not pages, since one page holds marks of every rank; the row says so.
- **Proofread is never complete as the others are**, and the editor's own reading leaves no record: the bar is the
  agents' coverage, and its parts count issues. No command marks a page as proofread.
- The rounds that list those pages are not in git. With none on the machine the label says "no round
  recorded", and not 0.
- What the editor found in *The Chukchee* before the tracker is one number in its `project.json`, worked out once
  from beads and commits and approved by the editor. What the part says has it apart. It is the one count not made afresh.
- An open question counts against every page it stands on, not only the first.
- Counted on every build by the code that already answers each question (`corpus state`, `ruling open`), never
  a second count and never typed in. The live front page must not wait on a count.
- The public books come first, whole, and link. The others follow under "In progress", a short row each: a small
  cover, title, volume, author, date. They are a little faded, the bars still in colour (the editor, 2027-01-02), with no link to anything the site does not hold, and no text. The live server links
  every book.
- Every book, public or not, has its stages side by side in one strip (the editor, 2027-01-02). The strip
  names the stages; the counts are in what a part says when it is pointed at.
- The volumes with no book in the workspace are one line at the end, "TBD".
- Full steps never publish a book: `publish` is still the editor's act.

## The build

- The landing page is given every book of a workspace that publishes one, and told which are public.
- A public book serves its own cover. For the others the build writes the thumbnail under
  `static/covers/`, which it clears first on every run.
- The sitemap, `robots.txt`, the preview image and the withdrawal rule go on seeing public books only.
- An unpublished book without a cover crop is shown without a picture, and refuses nothing.

## Sources and licences

One section at the foot, with its own anchor, for the public books:

- **Licences, always visible**: the words of the books, CC0; what the edition adds, CC BY 4.0; the river
  basins, ODbL 1.0; the encyclopedia's pictures, each its own.
- **Scans**: a line a public book, linked to the scans it was read from.
- **Maps, places and pictures**, folded: name, what it is for, licence. An entry two headers word alike
  is shown once; where they differ, both are shown, so a difference is seen and not hidden.
- Each book's contents page links to the section.

### The *Materials*' header

- Its list of sources is brought into line with the other five. It lacks Wikidata, Wikimedia Commons, the
  Operational Navigation Charts and Natural Earth.
- It gains its scan credit. Both addresses are the link annotations in the PDFs themselves, and
  Google's pages name the same libraries the header does (2027-01-01):
  - copy A, which the scans are cut from: <https://books.google.com/books?id=62pLCLgygl0C>, Oxford
  - copy B, the second witness: <https://books.google.com/books?id=pF5AAQAAMAAJ>, University of California

*Chukchee Mythology* and *The Eskimo of Siberia* have no scan credit either, and each needs one before it is
published.

## Left to the builder

The mark-up and the CSS of the steps and the table, within the page's present look, in both themes and
on a phone; the steps must read as text to a screen reader. Tests first: counts against a fixture text, no
link and no text of an unpublished book in the output, and a shared source shown once.
