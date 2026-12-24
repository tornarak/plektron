# What a MainZone-Other band is: the editor's rulings

The zone store's catch-all holds headings, tables, verse and quotations alike and
declines to tell them apart. A row here tells one band apart, keyed by the ALTO
`@ID` of its first and last line: re-cut the band in `zones edit` and the row
applies to nothing, and `harness tei blocks` lists the band again. Read by
`harness/rulings.py`; the generator writes the kind at the row's rank.

- **kind**: `quote` (`<quote>`), `paraphrase` (`<quote type="indirect">`, another
  author's matter in Bogoras's words, cited by a note), `p`, `title`
  (`<label type="title">`, the work's own title where its text begins), `heading`
  (`<label type="heading">`, outside the ToC), `attribution`
  (`<p rend="attribution">`, the line a text was told by).
  A table, a gloss list and verse have no kind: each is a structure patch
  (`tei patch`, `tei/patches/`).
- **status**: `proposed` renders `#llm`; `ratified` renders `#gt`, which
  `tei validate` re-derives from this table. Ratifying is a human's act: change
  the word.
- **by**: who proposed the row — `ed`, or `model:NAME`.
- **seen**: the band's lines as ruled (`tei blocks` prints it). Where the band has
  moved since, the row still applies and `tei rulings` lists it under `moved`.
- **note**: what the ruling rests on — `scan:` where the page image was read,
  `text:` where the ground truth's words alone decided it.

| ref | first | last | kind | status | by | seen | note |
|---|---|---|---|---|---|---|---|
