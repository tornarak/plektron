# What a MainZone-Other band is

The zone store's catch-all holds headings, tables, verse and quotations alike and declines
to tell them apart. A row here tells one band apart, by the `@ID` of its first and last
line: re-cut the band in `zones edit` and the row applies to nothing, and `harness tei
blocks` lists the band again.

- **kind**: `quote` (`<quote>`), `paraphrase` (`<quote type="indirect">`, another author's
  matter in Bogoras's words, cited by a note), `p`, `title` (`<label type="title">`, the
  work's own title where its text begins), `heading` (`<label type="heading">`, outside the
  ToC), `attribution` (`<p rend="attribution">`, the line a text was told by). A table, a
  gloss list and verse have no kind: each is a structure patch (`tei patch`).
- **seen**: the band's lines as ruled (`tei blocks` prints it). Where the band has moved
  since, the row still applies and `tei rulings` lists it under `moved`.
- **note**: what the ruling rests on — `scan:` where the page image was read, `text:` where
  the ground truth's words alone decided it.

**An element across a page is the same kind on both pages, and the turn ruled `continues`**
(the editor, 2026-12-24). Each page states its own half: the continuation's band is
`MainZone-Other` with its own row here (or its own patch), never `MainZone-Continued`, and
`page_join.md` says they are one element. Nothing infers a kind from the neighbouring page.
A page opening on a band ruled here as anything but `heading` or `title` has no label
witness for its turn, so `harness tei gaps` lists it until the turn is ruled.

| first | last | kind | seen | by | status | note |
|---|---|---|---|---|---|---|
| corr_1-092-1290 | corr_1-092-1290 | heading | 6634fe1eeb | model:claude-opus-5-6 | proposed | scan: a title on its own line, centred, under the tale's number |
| mz_1-021_l1 | mz_1-021_l1 | heading | 5ea6986a89 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-058_l4 | mz_1-058_l4 | heading | a81ee993ad | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-063_l12 | mz_1-063_l12 | heading | f085c20930 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-068_l15 | mz_1-068_l15 | heading | bec1d6c36a | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-075_l3 | mz_1-075_l3 | heading | 1f2023a37f | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-075_l20 | mz_1-075_l20 | heading | 2f61fa5343 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-086_l35 | mz_1-086_l35 | heading | 51ce610d3f | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-100_l18 | mz_1-100_l18 | heading | 9a8f1888e8 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-105_l4 | mz_1-105_l4 | heading | 0b365c0cfa | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-108_l4 | mz_1-108_l4 | heading | 5dd97bbf06 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-115_l3 | mz_1-115_l3 | heading | 38315fd976 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-127_l29 | mz_1-127_l29 | heading | 581a7adf06 | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-127_l30 | mz_1-127_l30 | heading | 6cc0a430cc | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-131_l19 | mz_1-131_l19 | heading | 6d4f991493 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-135_l3 | mz_1-135_l3 | heading | cb43418642 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-137_l3 | mz_1-137_l3 | heading | d7cb614c2c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-147_l30 | mz_1-147_l30 | heading | ded7ebbf78 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-150_l20 | mz_1-150_l20 | heading | b48cac5385 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-151_l12 | mz_1-151_l12 | heading | 69e78da06d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-152_l18 | mz_1-152_l18 | heading | 782a8fb6d2 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-154_l4 | mz_1-154_l4 | heading | d931e77e7c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-155_l12 | mz_1-155_l12 | heading | 7e1f4ae437 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-157_l28 | mz_1-157_l28 | heading | 1dab0f8edb | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-157_l33 | mz_1-157_l33 | heading | a7526888bd | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-164_l3 | mz_1-164_l3 | heading | 7ea36397bf | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-166_l28 | mz_1-166_l28 | heading | 70898e0921 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-169_l3 | mz_1-169_l3 | heading | 524d58a328 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-172_l24 | mz_1-172_l24 | heading | 24f1b95b3e | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-180_l4 | mz_1-180_l4 | heading | a6e8fc7f59 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-182_l36 | mz_1-182_l36 | heading | ad81a853ed | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-185_l3 | mz_1-185_l3 | heading | 0b8cd151ce | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-185_l23 | mz_1-185_l23 | heading | fd14e89bfb | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-185_l27 | mz_1-185_l27 | heading | 4477d27cb5 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-187_l3 | mz_1-187_l3 | heading | 0ca2ad9906 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-188_l10 | mz_1-188_l10 | heading | 3048ef7932 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-191_l3 | mz_1-191_l3 | heading | ef7c03ff8e | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-191_l10 | mz_1-191_l10 | heading | d8d5b9de06 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-191_l22 | mz_1-191_l22 | heading | 108be3914d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-191_l25 | mz_1-191_l25 | heading | 5bc91b0ca1 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-192_l19 | mz_1-192_l19 | heading | 08a9b831fa | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-192_l26 | mz_1-192_l26 | heading | 6e560c3e95 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-193_l3 | mz_1-193_l3 | heading | ac65d10ee9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-193_l11 | mz_1-193_l11 | heading | 8a44df9b4a | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-193_l24 | mz_1-193_l24 | heading | 87980624be | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-195_l3 | mz_1-195_l3 | heading | d749845c9b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-196_l14 | mz_1-196_l14 | heading | 682dab395a | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-198_l5 | mz_1-198_l5 | heading | eaf3da4d7c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-198_l25 | mz_1-198_l25 | heading | 6cde85dd08 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-199_l8 | mz_1-199_l8 | heading | 08a7ce63eb | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-200_l17 | mz_1-200_l17 | heading | cb10b221d4 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-200_l22 | mz_1-200_l22 | attribution | a71c596a18 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-200_l23 | mz_1-200_l23 | heading | dfe89e39d3 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-201_l10 | mz_1-201_l10 | heading | 61075dbca5 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-201_l16 | mz_1-201_l16 | attribution | 0db5b327e7 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-201_l17 | mz_1-201_l17 | heading | fb4d1d4442 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-202_l24 | mz_1-202_l24 | heading | 07f5ee3dc3 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-203_l17 | mz_1-203_l18 | heading | bd8578df1c | model:claude-opus-5-5 | proposed | scan: the Russian column’s title over the oath, two centred letterspaced lines; the Chukchi column’s title beside it is not transcribed |
| mz_1-205_l12 | mz_1-205_l13 | heading | 69e2c5f35c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-214_l4 | mz_1-214_l4 | heading | eaf5dd4580 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-216_l16 | mz_1-216_l16 | heading | 24688b6f28 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-218_l22 | mz_1-218_l23 | heading | 14c3bde67d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-219_l28 | mz_1-219_l28 | heading | 1f71400319 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-220_l20 | mz_1-220_l20 | heading | 2511faa141 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-221_l7 | mz_1-221_l7 | heading | e128393685 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-222_l4 | mz_1-222_l5 | heading | 4381c6d1e6 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-222_l22 | mz_1-222_l23 | heading | 3fcd7445fb | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-223_l19 | mz_1-223_l19 | heading | f2e53be7ee | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-225_l27 | mz_1-225_l27 | heading | 278d5dc6fd | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-227_l3 | mz_1-227_l3 | heading | 071537e390 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-230_l18 | mz_1-230_l18 | heading | e53c331b3a | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-231_l19 | mz_1-231_l19 | heading | 6295b72e47 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-232_l6 | mz_1-232_l6 | heading | 203cc566a9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-232_l24 | mz_1-232_l24 | heading | 94bafe0810 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-234_l18 | mz_1-234_l18 | heading | ece4ae9cb1 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-236_l4 | mz_1-236_l4 | heading | 20be064ddc | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-237_l11 | mz_1-237_l11 | heading | b8da4b9668 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-238_l10 | mz_1-238_l10 | heading | 551f33c2c9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-239_l25 | mz_1-239_l25 | heading | 7f2c3f4281 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-240_l28 | mz_1-240_l28 | heading | 0ff2b0a3e7 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-244_l4 | mz_1-244_l4 | heading | f93fe43d80 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-245_l3 | mz_1-245_l3 | heading | 8a77d488e0 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-246_l4 | mz_1-246_l4 | heading | 41b5129602 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-248_l22 | mz_1-248_l22 | heading | aeac6f1304 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-250_l3 | mz_1-250_l3 | heading | ae43dfc10f | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-252_l13 | mz_1-252_l13 | heading | 28b287d7d4 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-255_l24 | mz_1-255_l24 | heading | 921d74d7ab | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-256_l3 | mz_1-256_l3 | heading | ed95361f6b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-257_l25 | mz_1-257_l25 | heading | 9ee589530c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-257_l26 | mz_1-257_l26 | heading | d21ed5986b | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-263_l20 | mz_1-263_l20 | heading | 2e7cfadaac | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-268_l32 | mz_1-268_l32 | heading | e8707d5e9b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-271_l4 | mz_1-271_l4 | heading | d9391d1da9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-272_l30 | mz_1-272_l30 | heading | 9e47a33ca5 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-276_l12 | mz_1-276_l12 | heading | e0b2ee12a4 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-280_l24 | mz_1-280_l24 | heading | 1e59aff172 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-283_l22 | mz_1-283_l22 | heading | 37b99719b9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-286_l36 | mz_1-286_l36 | heading | 3bd757dea2 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-288_l4 | mz_1-288_l4 | heading | 6797964818 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-291_l7 | mz_1-291_l7 | heading | 0cd806c32e | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-294_l10 | mz_1-294_l10 | heading | 6817c9734a | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-296_l4 | mz_1-296_l4 | heading | d2ffe6c20b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-297_l25 | mz_1-297_l25 | heading | 2a057f5c7c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-300_l10 | mz_1-300_l10 | heading | 0c5280748c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-303_l16 | mz_1-303_l16 | heading | d663751491 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-305_l25 | mz_1-305_l25 | heading | 7d7a4b95d3 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-306_l34 | mz_1-306_l34 | heading | b0dc52ce6f | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-311_l15 | mz_1-311_l15 | heading | 5791599f4c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-312_l18 | mz_1-312_l18 | heading | 32ca6eaa42 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-314_l14 | mz_1-314_l14 | heading | e47423639b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-315_l28 | mz_1-315_l28 | heading | 81b4f3105c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-316_l33 | mz_1-316_l33 | heading | fb9d180b2b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-322_l30 | mz_1-322_l30 | heading | 291cd5d8f2 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-331_l27 | mz_1-331_l27 | heading | 9d3eb1b7ed | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-332_l16 | mz_1-332_l16 | heading | ccb6c54534 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-332_l26 | mz_1-332_l26 | heading | 790f91ecea | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-333_l13 | mz_1-333_l13 | heading | 4b3abb6022 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-335_l26 | mz_1-335_l26 | heading | 2d860e82d6 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-337_l7 | mz_1-337_l7 | heading | d391874efb | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-337_l31 | mz_1-337_l31 | heading | 9b063fb7ed | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-339_l3 | mz_1-339_l3 | heading | 01dd530342 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-341_l25 | mz_1-341_l25 | heading | 7b06d75e5f | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-344_l7 | mz_1-344_l8 | heading | 9bc0fb5ef9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-346_l26 | mz_1-346_l26 | heading | d823303312 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-348_l16 | mz_1-348_l16 | heading | ba311ca514 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-350_l11 | mz_1-350_l11 | heading | c5636d15b8 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-353_l19 | mz_1-353_l19 | heading | 6b2d506780 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-355_l18 | mz_1-355_l18 | heading | 5d0ad00fad | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-357_l25 | mz_1-357_l25 | heading | 3618fbf306 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-360_l12 | mz_1-360_l12 | heading | d5d5cc5658 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-361_l24 | mz_1-361_l24 | heading | ad01fd19fa | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-367_l24 | mz_1-367_l24 | heading | 5171df9d7b | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-375_l3 | mz_1-375_l3 | heading | 78851ea013 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-379_l9 | mz_1-379_l9 | heading | aaa291d37d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-380_l17 | mz_1-380_l17 | heading | b56cd16c4d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-383_l15 | mz_1-383_l15 | heading | 0e4d4a8892 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-385_l3 | mz_1-385_l3 | heading | d0d952f1cc | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-386_l19 | mz_1-386_l19 | heading | 816b6fb0e9 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-388_l30 | mz_1-388_l30 | heading | 3e881d002c | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-389_l26 | mz_1-389_l26 | heading | 8c4565023d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-390_l18 | mz_1-390_l18 | heading | 9b4adf0e9d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-391_l21 | mz_1-391_l21 | heading | 66a8e3e686 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-392_l31 | mz_1-392_l31 | heading | b2d80e2372 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-394_l10 | mz_1-394_l10 | heading | 8856967000 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-395_l13 | mz_1-395_l13 | heading | 8cc2385693 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-395_l14 | mz_1-395_l14 | heading | e0d3de66a4 | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-399_l22 | mz_1-399_l22 | heading | 67a53433cc | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-406_l18 | mz_1-406_l18 | heading | 26e9444a73 | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-409_l22 | mz_1-409_l22 | heading | c65ef4f09d | model:claude-opus-5-5 | proposed | text: the part numeral of a text printed in parts, centred (scan: 1-395) |
| mz_1-415_l23 | mz_1-415_l23 | heading | 6b1e068e6e | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-421_l8 | mz_1-421_l8 | heading | d503259eba | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-422_l3 | mz_1-422_l3 | heading | 627e01ba5e | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-425_l11 | mz_1-425_l11 | heading | f53f01a76d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-427_l29 | mz_1-427_l29 | heading | fa8cfaba5d | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-429_l19 | mz_1-429_l19 | heading | 74022e1b65 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-433_l13 | mz_1-433_l13 | heading | 2b1b9e1529 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-435_l28 | mz_1-435_l28 | heading | b8d80d5bd7 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-439_l28 | mz_1-439_l28 | heading | f8a4e989dd | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-441_l5 | mz_1-441_l6 | attribution | df44422f78 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-441_l8 | mz_1-441_l8 | heading | 26b0b75442 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-442_l15 | mz_1-442_l15 | attribution | dfc3ae2207 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-445_l4 | mz_1-445_l4 | attribution | 77c05da130 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-447_l24 | mz_1-447_l24 | attribution | 68980a3874 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-448_l11 | mz_1-448_l11 | attribution | 9af5e180d1 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-448_l23 | mz_1-448_l23 | attribution | 5e27b9279d | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-449_l18 | mz_1-449_l18 | attribution | a804d0e924 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-450_l5 | mz_1-450_l5 | attribution | 0449e9ace8 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-450_l23 | mz_1-450_l23 | attribution | 8066b73686 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-451_l38 | mz_1-451_l38 | attribution | 17d0913bea | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-452_l4 | mz_1-452_l4 | heading | 84d0ee25f6 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-453_l40 | mz_1-453_l40 | attribution | 27c91ef966 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-454_l4 | mz_1-454_l4 | heading | dd35a052b2 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-455_l17 | mz_1-455_l17 | attribution | 62821cd572 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-457_l29 | mz_1-457_l29 | attribution | cab5261145 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-458_l23 | mz_1-458_l23 | attribution | b1be183745 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-458_l35 | mz_1-458_l35 | attribution | f85ea7b885 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-459_l37 | mz_1-459_l37 | attribution | ec26b5fbbf | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-460_l13 | mz_1-460_l13 | attribution | cde26c3611 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-460_l15 | mz_1-460_l15 | heading | c208e0fd42 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-460_l24 | mz_1-460_l24 | attribution | aa27ec3561 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-461_l40 | mz_1-461_l40 | attribution | 8ca664145a | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-463_l37 | mz_1-463_l37 | attribution | 7aae95dae2 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-464_l35 | mz_1-464_l35 | attribution | a3a6ffb1de | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-467_l26 | mz_1-467_l26 | attribution | 40c0a9650c | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-467_l28 | mz_1-467_l28 | heading | ae85e4eec2 | model:claude-opus-5-5 | proposed | text: a title on its own line, centred: a text’s, under its number, or a section’s (scan: 1-058, 1-205, 1-245, 1-395, 1-460) |
| mz_1-471_l4 | mz_1-471_l4 | attribution | be7f93846b | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-472_l22 | mz_1-472_l22 | attribution | b9382bbca5 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
| mz_1-473_l18 | mz_1-473_l18 | attribution | 71a3aeed16 | model:claude-opus-5-5 | proposed | text: who told the text, set small and indented under its end, as «Записано отъ …» is (scan: 1-200, 1-441, 1-447) |
