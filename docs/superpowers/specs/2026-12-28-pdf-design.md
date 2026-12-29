# The edition as a PDF, page for page

Approved by the editor, 2026-12-28 (bead `plektron-5w3`). It follows the EPUB (`2026-12-27-epub-design.md`), and is made from
the same joined TEI.

**Why.** The EPUB is for reading on a device. The PDF is the book: to print, to cite by
Bogoras's own page numbers, and to hold against a scan. The editor, 2026-12-28: "we should just
about try to replicate the original here".

## What a reader gets

- **One file a book**, `harness edition pdf`, *The Chukchee* first.
- **Brill's pages and Brill's lines.** Page 307 holds what the printed 307 holds, and every line
  ends where the printed one does. A viewer sent to page 307 lands on it.
- **The Brill typeface, in the EPUB's colours** (the editor, 2026-12-28): a link's colour says
  what it leads to, a reference inside the book is underlined, and a heading links nowhere.
- **Fuller running heads** than the original's. A left page has the book's title in the
  middle and the chapter at the inner edge; a right page has the section in the middle and the
  chapter at the inner edge. The page number is at the outer edge, as printed. A page that
  opens a chapter has no running head and its number at the foot, as printed.
- **Nothing of the edition's stands among Bogoras's paragraphs.** A small mark in the outer
  margin names a notice or a supplement and the page it is on. They follow his last page,
  whole, with the entries, the native words and the place index, all on pages numbered on
  from his.
- **Pictures** at the scans' own sharpness, where the original has them: photographs at 150
  dots to the inch and drawings at 300. The file is to be smaller than the scans' 66 MB.
- **A caption whose museum numbers nobody has read is cut from the scan**: 162 figure files
  hold such numbers. The rest are set in type.

## How it is made

- **The words and links are the TEI's; the places are the scan's.** `gt/ocr/` says where each
  line stands. Each of its lines is found in its page's TEI, letter for letter, leaving out
  spaces and line-end hyphens, and takes its links from there.
- **A line that is not found stops the build, by name.** The two are one text by two roads,
  so a difference is a fault in one of them. Tried on the whole book, 30,051 lines: all were
  found but folios, running heads, sheet marks, 862 footnotes whose number the TEI keeps apart
  (and 9 with one inside), and 37 others, each with its cause: headings set in capitals, words
  split over a page turn, and one note run over from the page before. The rules cover them all.
- **Lines are straightened, not traced**: margins and indents are drawn together and the lines
  of a paragraph evenly spaced, so a crooked scan does not make a crooked page.
- **Each line is spaced out to its printed width.** Where it will not fit, its letters are
  drawn together slightly, and the build lists those lines. Of about 24,000 in the book 61 need
  it, at least 14 of them on 2-038, before its smaller type is allowed for.
- **Type sizes** are 13.6 pt for the text, 11 for tables and 9.5 for notes, and smaller where
  Brill set a page smaller (2-038). The lines stand 4.5% further apart than the original's.
  Closer, the dot under `g̣` hangs over the next line's letters and reads as theirs. It is not
  moved by hand: a word copied out would lose it.
- **Small capitals and italics follow rules**, since the text does not record them: a run-in
  heading by its level (`keying_spec.md` §2.13), a figure's letters (Fig. 32, *a*), and a
  species' Latin name, where the link is to a `taxon:` by one of its Latin spellings. That
  catches 69 names, and 7 more once two spellings are marked `la` in their entries and a third
  is moved to this book's own list, the only one the TEI carries.
- **Covers, title pages and the map** are shown as scans. Plates are set: their pictures,
  captions and headings. So are the printed Contents, List of Illustrations, Authorities
  Quoted and alphabet, out of the TEI, a leaf a page, with links; they need not match the
  scan line for line, since the edition adds to them (the editor, on seeing them as scans).
- **Typst sets it** (`harness/pdf/book.typ`), out of one file that says what stands on every
  page. Links, bookmarks, title and authors are its own. PyMuPDF adds only what the viewer
  calls each page ("Plate II"), which Typst cannot say.

## Checks

- Every line found in the TEI, every link landing, every picture there; otherwise no file.
- **The finished PDF's text is read back** and compared with the store's, page by page, marks
  included, and so are the edition's own pages. That is what catches a font or a typesetter
  dropping a dot, or saying it twice. Text that lies over other text is refused as well.
- Lines drawn together are listed, and so is any letter the font lacks. Brill has every one
  in the book itself; 21 Japanese characters in the edition's own notes need a second font.

## The font's licence

The licence inside the font files (version 2.06) allows non-commercial use, and a PDF with the
font in it on one's own website. It also says that "Open Access publications are also considered
commercial products", which need Brill's written permission. This edition is CC0 and CC BY. So:

- **The PDF is for the editor's own use for now** (the editor, 2026-12-28), and the site offers
  none. Offering or selling it would need Brill's agreement in writing first
  (`brill-typeface@brill.com`). The EPUB, which may be sold, is set in Charis SIL.
- **The font is never in the repository**, since it may not be passed on. The command uses the
  installed one, and says so by name where there is none.
- The terms on Brill's site could not be read from here, and may be newer.

## Approaches

- **Chosen: the same pages and lines.** Old citations hold, a page can be checked against its
  scan, and what fits on a page is settled already.
- Not: the same pages with lines of our own. A tight page overflows, and nothing is simpler.
- Not: the look alone, the text flowing. Its page numbers would be new ones.
- Not WeasyPrint or LaTeX: both are for deciding where lines break, which Brill did.
- **Not Chromium, which was built first and dropped** (the editor, 2026-12-28: "a bad ad-hoc hack
  for building PDFs"). It prints web pages: the book was printed twice to learn its own page
  numbers, links were hidden in it to make it keep its places, its lines were fitted by a
  script in the page, and its title and outline were put in afterwards. The file was 104 MB,
  and the title page had printed over the colophon.

## My calls, for the editor to correct

- The page is 8½ × 11¾ inches, as most of the scans are, with the text centred on it.
- The printer's sheet marks at the foot ("36—JESUP NORTH PACIFIC EXPED.") are left out.
- Misprints stand as printed. What was meant is listed in the back, by page; the EPUB has it at
  the end of the chapter.
- Table cells the store holds as one line are parted where the TEI has two cells.
- The back matter flows freely in the same type. Its order is the EPUB's.
- A new title page and a short note on the edition stand before the old cover, so nobody takes it
  for Brill's. The sources and licences are the last page.
- The *Materials* were left for after. They have their English on the page opposite, not line
  for line: `docs/pipeline.md` says how.
