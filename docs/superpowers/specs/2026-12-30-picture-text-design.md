# Alternative text for every picture

Agreed with the editor, 2026-12-30.

## Why

A reader who cannot see a picture hears its caption twice, once as the picture's alternative
text and once below it, and never what the picture shows. On the website the text is "Figure 3".
The kinship tables on 3-006 and 3-007 have no caption, so they say nothing at all.

**Goals**: every picture of a book, and every picture on an entry of the encyclopedia, has
text saying what it shows, in the EPUB, the PDF and on the website; whoever wrote it is on
record, and the editor can change it.
**Not goals**: long descriptions shown on the page; rows for the entries' locator maps, whose
text a rule makes (below).
**It would fail** if a description said what the picture does not show, if it brought in a
native word the caption does not print, or if a book claimed more than it has.

## Approaches

| kept in | for | against |
|---|---|---|
| **a rulings table, keyed by the picture's name** (chosen) | ranks, rounds, review and history exist; one row serves a figure and an entry showing it; a picture that is replaced loses its text | one more table |
| `gt/fig/`, beside the caption | next to the box | that store is what Bogoras printed |
| the entry files | by the entry | a picture that comes by Wikidata is not named there, so its text could outlive it; does nothing for a book's figures |

## What is kept

Table `picture_text`: key `picture`, answers `alt` and `longer`, then `by`, `review`, `note`.

- `picture` is named as every picture is (`picture_names`): `fig:chukchi-3-006/001`,
  `commons:Franzboas.jpg`, `file:edition/images/amnh-AN1126381.jpg`. A figure in several boxes
  has a row for each.
- `alt` is at most 140 characters, Kindle's limit.
- `longer` is blank but where the picture says more than 140 characters hold: a diagram, a map,
  a table drawn as a picture. The website and the PDF give it in place of `alt`. The EPUB
  gives `alt`.
- **A row serves every book of the workspace.** This book's own is taken first, then any other's.

Where a picture has no row it says what it says today, but on the website the caption takes the
place of "Figure 3".

## The locator maps

A map says what it shows and what that is in: `Uelen, within Chukchi Peninsula` (the editor).
The parent is the one the map is framed on (`entities.tree_parent`). Of the 162 maps in the
books, 154 have one; the other eight, Russian Far East, Bering Sea and six peoples, stay
`Koryak, on the map`. Where the two have one name the parent's class is added: `Khatyrka,
within Khatyrka (river)`.

## What a reader is told

Descriptions go out before the editor has read them. The joined TEI has each as a `<desc>` in
its `<graphic>`, with its rank. Alternative text cannot show a rank, so the EPUB's
accessibility summary counts them:

- some picture has none: "N of M pictures have alternative text of their own; the rest are
  described by their captions alone.", and `alternativeText` is not claimed;
- all have, some unread: "Every picture has alternative text. N of the M descriptions were
  written by a language model and have not been checked by the editor.", and it is claimed;
- all read: "Every picture has alternative text, checked by the editor.", and it is claimed.

M leaves out the locator maps.

## Who writes them

A new agent, `picture`, dealt batches by `ruling queue` as the others are. It sees the picture,
its caption or its entry's name and gloss, and nothing else has to be read. A coordinator reads
every row beside its picture; the editor sees the same in `ruling edit`.

- What is there to be seen, and what the caption leaves out. It does not repeat the caption,
  and does not open with "picture of" or "image of".
- Lettered parts in the caption's order.
- A name, a use or a material only from the caption or the entry. A thing it cannot make out is
  named by its shape.
- People by what they wear, hold and do. No people, mood or character read off a face.
- A native word only as the caption or the entry spells it, written as its key.

The two kinship tables are written already, and the editor has approved both.
