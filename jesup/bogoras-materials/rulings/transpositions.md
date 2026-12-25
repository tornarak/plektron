# Lines the print sets the wrong way round

Keyed by the page and the two lines' ALTO `@ID`s: `first` is the line the print sets above, `second` the one below it, and the text reads `second` then `first`. They must be consecutive lines of one block. `gt/ocr/` keeps the print's order; the page keeps it too, each line in a `<seg>`, with a `<listTranspose>` giving the reading order, and the reading view sets the lines in that order with a lettered note giving the print's. Written by `harness tei transpose`.

| ref | first | second | status | by | note |
|---|---|---|---|---|---|
| 1-349 | mz_1-349_l27 | mz_1-349_l28 | ratified | ed | the editor, 2026-12-25: the compositor set these two lines the wrong way round; read on the scan, and only this order closes all three seams (замужъ / вышла, носитъ / двойную кукашку, онъ / пришелъ) |
