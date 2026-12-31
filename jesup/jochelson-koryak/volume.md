# *The Koryak* (Jochelson, 1905–1908)

For the next session: what this book is, what has been done to it, and what the editor owes.
How far each page has got is `harness corpus state --all --tally --root jesup/jochelson-koryak`.

## The book

- Jesup Expedition VI, which is the Memoirs' Volume X. Part I, *Religion and Myths* (1905), is
  430 leaves; Part II, *Material Culture and Social Organization*, is 514. The pages run through
  both, 1 to 842, and Part II opens on [383].
- **From the AMNH's own PDFs** (`scratch/amnh/M10Pt01.pdf`, `M10Pt02.pdf`, checked against the
  museum's md5s), not the copies in the editor's library: the DjVu there of Part II is a conversion
  at 300 dpi with photographs at 100, where the original has 600 and 400.
- **Two resolutions.** Part I was scanned at 300 dpi and Part II at 600. The book is at 600, and
  Part I's pixels are each shown as a 2×2 block (`scan_dpi`; `docs/multitext.md`, "Resolution"). So
  a 2x zoom of Part I shows what 1x would at its own size.
- **The front matter is all in Part I**, for both parts: the Contents from 1-007, then the list of
  illustrations, the Authorities Quoted (pp. 3–11) and the alphabet, 1-030 (p. 12).
- **The letters are not *The Chukchee*'s.** 1-030 has signs that book does not: l, r and others
  with marks below, small capitals, a spirant sign after b p d t g k, a raised dot for
  palatalization. All of it is the editor's to rule before a page is read.
- **Incantations** are glossed: an English word under each Koryak one, then a free translation
  (1-084 to 1-088, of which 1-086 was looked at closely).
- Tables (2-010, 2-012, 2-073, 2-441); text set round a figure (2-087).
- **The back of Part II**: 2-485, "List of Koryak and Allied Names", with Chukchee and Kamchadal
  names in parentheses, and from 2-489 the index, to 2-514. Both are in two columns.
- 1-429 is a folding map, a picture of a whole leaf.

## Stages

- **Scans**, 2026-12-31: 944 leaves, none refused; 219 have photographs on them, and 1-001 and
  1-429 are pictures only. 29 leaves were compared with `pdfimages`' own decoding of the PDFs: the
  25 without a photograph are the same in every pixel, and four with one were looked at instead.
  Contact sheets of 1-001 to 1-108, 2-001 to 2-108 and 2-433 to 2-514 were looked at; the rest were not.

## Waiting on the editor

- The bibliography in `tei/corpus-header.xml` is a model's reading of 1-001, 1-003, 2-001 and 2-514.
- `native_langs` in `project.json` is a guess from which peoples the book names, not yet from its
  words: Koryak, Chukchi, Itelmen, Kerek, Yukaghir, Even, Evenki, Sakha, Yupik, Nivkh.
