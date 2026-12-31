# Zoning *The Eskimo of Siberia*

The editor's rulings (2026-12-30) on what this book sets and *The Chukchee* does not. Where
one differs from a type's description, the ruling holds.

- **A glossed passage is one `MainZone-Other` band**: the Eskimo lines and the small English
  under each, together, however many rows there are. In the Songs it runs from under the
  full-width rule down to the last row of gloss, one band a song. In part III (1-047 to 1-050)
  it is the page's whole glossed text. A passage running on from the page before is
  `MainZone-Other` too, and so is a line in it with no gloss under it.
- **The English translation over a song is a paragraph**, though it is set with a hanging
  indent: its first line flush, the rest set in. It is `MainZone-P`, a band for each stanza
  (below), and its later lines open nothing. Only one that begins on the page before is
  `MainZone-Continued`.
- **Each printed row is one line**, a row of gloss included, however wide its gaps. Which gloss
  belongs to which word is not asked here. A second row of gloss under the first is a line of
  its own.
- **A number in the margin of part III (475 to 479) is a line of its own**, read just before the
  Eskimo line it stands beside, and in the same band. It is a page of Nelson's book. Where the
  machine joined it to that line, `split-line` between the number and the first word. The
  numbers in brackets inside a line are part of the line.

## What the machine gets wrong here

- On a glossed page it makes nearly every row a band, and may run one song into the next. Expect
  to merge most of a page's body bands.
- It calls a part's title (`II. — SONGS.`) a running title. The running title is
  `BOGORAS, THE ESKIMO OF SIBERIA.` with the page number, and a page that opens a part has none:
  the title is `MainZone-Other`, a band of its own. On 1-007 `CONTENTS.` heads a list, and is in
  the list's band.
- It calls some "Told by…" and "Sung by…" lines paragraphs. Each is a `MainZone-Other` band of
  its own, its second line with it, and so is a song's number (`5 (a).`) or a tale's title.
- A short word of gloss may have a second number of its own beside its row's (1-048, `his`).
  Box the row's line round the whole row and drop the other.

## Settled in review

- The English translation over a song has one MainZone-P for each stanza the print parts
  with white space, each stanza's first line flush and the rest set in. A translation with
  no such space is one MainZone-P. The Eskimo under it stays one band, whatever its stanzas.
  (the editor, 2026-12-30)
