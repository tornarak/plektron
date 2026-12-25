# Line-end hyphens: the editor's rulings

A word the print breaks at a line end that the corpus cannot account for. `close`
and `keep` rule a hyphen standing at the line end; `join` rules a word broken
with **no hyphen printed at all**, which nothing on the line can tell from two
words, and the row spells it whole, its own hyphen included. The ruling is about
the word, matched without regard to case, and holds wherever the word breaks.
Read by `harness/rulings.py`.

| token | ruling | note |
|---|---|---|
| ђоон-каlе́ | join | 1-370 l27–28 sets «ђоон» / «каlе́» with no hyphen at the break; the page sets ђоон-каlе́ whole four times (the editor, 2026-12-25) |
| э́рмэ-чын | close | 1-401 l6 breaks it at «э́рмэ-» / «чын»; э́рмэчын is the word wherever it is set whole (the editor, 2026-12-25) |
