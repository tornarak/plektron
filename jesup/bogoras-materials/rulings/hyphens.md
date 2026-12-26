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
| жертвопри-ношеніяхъ | close | broken by the turn 1-033 / 1-034 (the editor, 2026-12-26) |
| оленевода-волка | keep | broken by the turn 1-039 / 1-040 (the editor, 2026-12-26) |
| пожа-луюсь | close | broken by the turn 1-119 / 1-120 (the editor, 2026-12-26) |
| роз-маха | close | broken by the turn 1-297 / 1-298 (the editor, 2026-12-26) |
| нато-птала | close | broken by the turn 1-337 / 1-338 (the editor, 2026-12-26) |
| недвижно-живущаго | keep | broken by the turn 1-366 / 1-367 (the editor, 2026-12-26) |
| при-будемъ | close | broken by the turn 1-409 / 1-410 (the editor, 2026-12-26) |
| эйге-лина | close | broken by the turn 1-446 / 1-447 (the editor, 2026-12-26) |
| пока-жутся | close | broken by the turn 1-071 / 1-072 (the editor, 2026-12-26) |
| ут-тэкаю | close | broken by the turn 1-121 / 1-122 (the editor, 2026-12-26) |
| бо̀ль-шимъ | close | 1-263 breaks it at a line end (the editor, 2026-12-26) |
