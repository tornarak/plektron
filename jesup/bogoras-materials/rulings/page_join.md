# What runs across a page turn

`page` is the one *after* the turn. `continues`: an element runs across it, and so does its
unit — mid-sentence, mid-entry; `resumes`: the element runs across and the page opens a new
unit of it — a list at its next item, a table at its next row, a quotation at a new
paragraph; `fresh`: nothing runs across. The generator writes `@part` on a paragraph and
links a quotation, list or table by `@next`. A turn the measured first-line indent
(`data/opens.json`) and the zone label agree on needs no row, and neither does one the label
alone calls `fresh`; `harness tei gaps` lists the rest. A `MainZone-Other` element runs
across a turn only by this table: the same kind on both pages (`band.md`) and the turn ruled
`continues` here. `note` says what the page shows, since a ruling overrides the witnesses;
`seen` is a fingerprint of the line either side of the turn as ruled.

| page | ruling | seen | by | status | note |
|---|---|---|---|---|---|
| 1-163 | fresh |  | ed | ratified | opens note 14 (стр. 44), indented; 1-162 closes note 13 with a full stop. The measured flush is the speck in the left margin before 14 (the editor, 2026-12-23) |
| 1-362 | fresh |  | ed | ratified | opens the song 1-361 introduces with «запѣлъ:», a verse block set in with no first-line indent of its own (the editor, 2026-12-23) |
