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
| 1-045 | fresh |  | ed | ratified | a new element opens at the head of the page |
| 1-047 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 1-051 | fresh |  | ed | ratified | a new gazetteer entry, hanging indent: 'Valka'ḷên (…)' |
| 1-052 | resumes |  | ed | ratified | the element runs on and this page opens a new entry, row or paragraph of it |
| 1-053 | resumes |  | ed | ratified | the element runs on and this page opens a new entry, row or paragraph of it |
| 1-101 | resumes |  | ed | ratified | the element runs on and this page opens a new entry, row or paragraph of it |
| 1-191 | continues |  | ed | ratified | flush first line, 'However, no Chukchee has patience…' ends the sentence |
| 1-323 | continues |  | ed | ratified | opens mid-sentence: 'mentioned, but reminds one rather…' |
| 1-334 | continues |  | ed | ratified | flush first line, 'This is probably true…' continues the paragraph |
| 1-359 | fresh |  | ed | ratified | opens on the heading 'EXPLANATORY NOTE.' |
| 2-022 | fresh |  | ed | ratified | a new element opens at the head of the page |
| 2-085 | continues |  | ed | ratified | flush first line, 'The head is made of very thin skin…' continues the drum description |
| 2-100 | continues |  | ed | ratified | opens mid-sentence: 'are used less frequently.' |
| 2-122 | continues |  | ed | ratified | opens mid-sentence: 'paddles, with the bodies of four sea-gulls…' |
| 2-146 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 2-195 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 2-198 | continues |  | ed | ratified | opens mid-sentence beside the figure: 'of various pendants and tassels…' |
| 2-205 | continues |  | ed | ratified | opens mid-sentence: 'given to me by a native fellow-traveller…' |
| 3-005 | resumes |  | ed | ratified | the element runs on and this page opens a new entry, row or paragraph of it |
| 3-032 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-033 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-040 | fresh |  | ed | ratified | a new element opens at the head of the page |
| 3-055 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-070 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-085 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-093 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-110 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-116 | resumes |  | ed | ratified | the element runs on and this page opens a new entry, row or paragraph of it |
| 3-118 | fresh |  | ed | ratified | a new element opens at the head of the page |
| 3-123 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-125 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-133 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-157 | fresh |  | ed | ratified | indented opening quotation: 'It was in the Chukochya…' |
| 3-158 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
| 3-189 | continues |  | ed | ratified | runs on mid-sentence or mid-entry from the page before |
