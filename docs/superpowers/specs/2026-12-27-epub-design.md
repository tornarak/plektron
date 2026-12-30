# The whole edition in one TEI file, and an EPUB made from it

Approved by the editor, 2026-12-27 (bead `plektron-4o0`; the PDF, `plektron-5w3`, follows).

**Why.** A reader should be able to take the whole edition away and read it offline: the
book, and what the edition says about it. The joined TEI (`tei book`) is what every export
is made from, so what it lacks every export lacks.

## 1. What `tei book` gains

- **The lexicon**: `<back><div type="lexicon">`, one `<entry>` for each native form the text
  sets that has a card on the site, for each word those are spellings or plurals of, and for
  each phrase the dictionary explains, which the entries of its words point at. It
  says the form, its language, the imputed IPA, the gloss and description, what it is of
  which word, the entity it names, and the editor's note. The word in the text points at its
  entry (`@corresp`).
- **Notices and supplements**: `<div type="annotations">`, each ratified one once, whole:
  summary, full text, links, picture. What it attaches to (a division, a page, an entity's
  record) points at it (`@ana`). Not set inside the chapters: one supplement attaches to
  six places, and Bogoras's text stays his.
- **The printed lists** (the editor, 2026-12-27): the List of Illustrations, each entry
  pointing at its picture and its page; Authorities Quoted, as printed, with the full title
  on each work's record; and the alphabet key of p. 10.
- **Ranks** as the stores have them: a dictionary row `#llm`, IPA `#mz`, a ratified note or
  annotation `#ed`, an unratified lexicon note `#llm`. An unratified annotation is left out,
  since on the site it attaches to nothing.

## 2. The EPUB: `harness edition epub`

- **Made from the joined TEI alone**, with the picture files it names and the text's cover.
  It asks no store what the edition says.
- **One file a chapter**, the nested Contents, the printed page numbers as the page list.
- **Footnotes** pop up where the reader app can, and link back where it cannot.
- **Entity names look like the text around them** and open the entity's entry: its gloss,
  its other spellings, the pages that name it. **A native word** opens its lexicon entry.
  Where a word has both, the entity wins. Words and names in a heading link nowhere.
- **A notice or a supplement is one line where it attaches**, a mark and a link to the whole at
  the back, as the PDF has it (2026-12-30; it was its summary in a box). Films and music are
  web links.
- **A place index**, alphabetical, spellings and pages, in place of the atlas.
- **Charis SIL embedded** (OFL, whole, not subset). It lacks Greek and `□`, eight characters
  in the book, which fall to the reader's own font.
- **Under 50 MB**: pictures as JPEG, longest side 1200 px (an entry's, 640), quality 75 (about 35 MB on a
  sample of 50; 74 MB as they stand).
- **EPUBCheck is the gate**: a file it finds an error in is not written, and neither is one
  where it is not installed.
- **On the site**, a download link beside the TEI's. So the machine that builds the site
  needs Java and EPUBCheck; without them the build says so and exits 1.

*The Chukchee* first. A text is offered as an EPUB when its `project.json` says so, and the
*Materials* does not until its English is finished.

## Approaches

- **Chosen: complete the TEI, build the EPUB from it.** One file holds the edition, and the
  PDF starts from the same place.
- Not: read the stores directly. The TEI stays incomplete and the PDF does the work again.
- Not: pack the static site into an EPUB. Its pages lean on scripts, popovers and the
  network, and it links about 7,450 names to pages of their own.

## My calls, for the editor to correct

- The `#llm` tag stays on each lexicon reading, as on the site.
- What a word means in the *Materials* is not in *The Chukchee*'s file: the file is one book.
- The cover is drawn round the picture the text's manifest names for the site. It is declared
  and is no page of the book, or Kindle shows it twice (2026-12-30).
- Two builds of the same stores at one commit are byte-identical: the file's date is the
  commit's. The rulings are in no commit, so a ruling changes the file and not its date.
- Your essays cite scans (`2-003`), which a reader of the EPUB cannot look up. They link, and
  show the printed page instead.
- An entry shows the picture its card does on the site, with its credit, and the map drawn
  for its link preview; the TEI names both (the editor's ruling, 2026-12-27, over my call to
  leave them out). Commons' pictures are fetched once into a folder git ignores.
- Each notice and supplement is a page of its own, and a block leads to it with "Read more"
  (the editor's, 2026-12-27).
- Links take the site's light colours by what they lead to (the editor's, 2026-12-27).
- Page 10's printed alphabet key goes in with the two lists. It was missing in the same way,
  and it is what says how every native form is read.
