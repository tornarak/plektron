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

| first | last | kind | seen | by | review | note |
|---|---|---|---|---|---|---|
| mz_1-021_l1 | mz_1-021_l1 | title | e4089b4d7d | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: the work’s own title, large small caps over a short rule |
| mz_1-021_l2 | mz_1-021_l2 | heading | 42de38d201 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: centred capitals under the title’s rule; front matter, which takes no milestone |
| mz_2-007_l14 | mz_2-007_l23 | quote | 08dee70083 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-020_l41 | mz_2-020_l43 | quote | f76c896bc7 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-021_l5 | mz_2-021_l7 | quote | 26f2590a18 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-021_l10 | mz_2-021_l18 | quote | f675cfd913 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-021_l23 | mz_2-021_l30 | quote | f05516bd29 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-022_l3 | mz_2-022_l7 | quote | cff1b8839f | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-054_l14 | mz_2-054_l18 | paraphrase | c97059b9f0 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type, no quotation marks; its note ¹ cites Jochelson, The Koryak, p. 26 |
| mz_2-056_l28 | mz_2-056_l31 | paraphrase | 5cbe67dc15 | model:claude-opus-5-6 | model:claude-opus-5-5 | scan: small type, no quotation marks; its notes cite Jochelson, The Koryak, p. 27 (²) and Schrenck (³) |
| mz_2-145_l39 | mz_2-145_l43 | quote | 68dc6e6766 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-146_l3 | mz_2-146_l9 | quote | 53486723d6 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the extract 2-145 closes on running on mid-sentence |
| mz_2-146_l11 | mz_2-146_l14 | quote | 22a7090ce4 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-146_l17 | mz_2-146_l19 | quote | 10eef0910c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-194_l36 | mz_2-194_l43 | quote | c29442464d | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: a small-type extract under “I will cite only the part …”, no quotation marks |
| mz_2-195_l3 | mz_2-195_l5 | quote | f96e5b5966 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the extract 2-194 closes on running on mid-sentence |
| mz_2-216_l5 | mz_2-216_l8 | quote | 0f0cb09d9d | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_2-226_l4 | mz_2-226_l5 | heading | 6f12af319a | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-227_l8 | mz_2-227_l8 | attribution | c4e048a16f | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-227_l28 | mz_2-227_l28 | attribution | b443d1754d | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-227_l29 | mz_2-227_l29 | heading | 15d3b6e39f | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-228_l13 | mz_2-228_l14 | attribution | 9711ee5d38 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-228_l15 | mz_2-228_l15 | heading | 7e1d7c1aae | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-228_l21 | mz_2-228_l21 | attribution | 493bf0d75c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-228_l22 | mz_2-228_l22 | heading | 632d8c9970 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-228_l27 | mz_2-228_l28 | attribution | 2c9dba5b73 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-228_l33 | mz_2-228_l33 | attribution | 0f04b4b871 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-228_l34 | mz_2-228_l34 | heading | 4d91a7bb9d | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-229_l12 | mz_2-229_l12 | attribution | 771763e494 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-229_l35 | mz_2-229_l35 | attribution | ff933f7683 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-229_l39 | mz_2-229_l39 | attribution | eba6fef9e8 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-230_l6 | mz_2-230_l6 | attribution | ffa55f0756 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-230_l10 | mz_2-230_l10 | attribution | 86c38e4607 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-230_l11 | mz_2-230_l11 | heading | 62c9e2228e | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-230_l14 | mz_2-230_l14 | heading | 36cb8d12e4 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-230_l18 | mz_2-230_l18 | attribution | 6e35bf440c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-230_l19 | mz_2-230_l19 | heading | 51722473b5 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-231_l39 | mz_2-231_l39 | attribution | 819d7b2034 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-233_l6 | mz_2-233_l6 | attribution | bd8f7902be | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-233_l12 | mz_2-233_l12 | attribution | fe3982acda | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-233_l17 | mz_2-233_l17 | attribution | 6e3810a1c9 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-233_l25 | mz_2-233_l25 | attribution | f2cfe40e3c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-234_l34 | mz_2-234_l34 | attribution | fc9711749b | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-234_l39 | mz_2-234_l39 | attribution | 45dfa896b9 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-235_l17 | mz_2-235_l17 | attribution | ffe11a1abc | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-235_l22 | mz_2-235_l22 | attribution | c12312e41c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-235_l28 | mz_2-235_l28 | attribution | e18189744f | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-235_l40 | mz_2-235_l40 | attribution | e946fe96f8 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-236_l3 | mz_2-236_l3 | heading | 4f86d06445 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-236_l19 | mz_2-236_l19 | attribution | 4d4d9523f2 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-236_l27 | mz_2-236_l27 | attribution | 172ec0bb60 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-236_l37 | mz_2-236_l37 | attribution | 9bc65f264d | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-236_l38 | mz_2-236_l38 | heading | 75aca65183 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-237_l6 | mz_2-237_l6 | attribution | 841745455c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-237_l7 | mz_2-237_l7 | heading | 86be1eed5e | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-237_l15 | mz_2-237_l15 | attribution | 619f95b811 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-237_l25 | mz_2-237_l25 | attribution | 808e782d0d | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-237_l26 | mz_2-237_l26 | heading | 827e11df50 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-238_l9 | mz_2-238_l9 | attribution | e7410757db | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-238_l10 | mz_2-238_l10 | heading | 00cee65261 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-238_l25 | mz_2-238_l25 | attribution | 36ee4f53e0 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-238_l26 | mz_2-238_l26 | heading | 02ee31bceb | model:claude-opus-5-5 | model:claude-opus-5-5 | text: an incantation’s numbered head, not in the ToC |
| mz_2-238_l33 | mz_2-238_l33 | attribution | be89ae227d | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-238_l38 | mz_2-238_l38 | attribution | e028d4bad9 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: the informant line an incantation was told by |
| mz_2-243_l23 | mz_2-243_l27 | quote | c3f923c5e1 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-031_l9 | mz_3-031_l35 | quote | 19b5bc6387 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-031_l38 | mz_3-031_l45 | quote | 7d23fe66af | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-032_l3 | mz_3-032_l54 | quote | a7be1bd1a7 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type filling the page, the extract 3-031 closes on running on mid-sentence |
| mz_3-033_l3 | mz_3-033_l24 | quote | 255588f70d | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the story 3-032 sets whole running on mid-sentence |
| mz_3-036_l25 | mz_3-036_l30 | quote | 4eb48ad902 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-040_l3 | mz_3-040_l11 | quote | 21687bc296 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-054_l20 | mz_3-054_l49 | quote | e5cdd47761 | model:claude-opus-5-6 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-055_l3 | mz_3-055_l44 | quote | a8ecde8f66 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tale 3-054 closes on running on mid-sentence |
| mz_3-067_l31 | mz_3-067_l39 | quote | cd075ed722 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-069_l43 | mz_3-069_l44 | quote | 1b0d26682e | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-070_l3 | mz_3-070_l14 | quote | 85219db201 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tale 3-069 closes on running on mid-sentence |
| mz_3-081_l5 | mz_3-081_l32 | quote | a2d221f8a3 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-084_l42 | mz_3-084_l44 | quote | fe8629429c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-085_l3 | mz_3-085_l24 | quote | 268c6802bb | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the story 3-084 closes on running on mid-sentence |
| mz_3-092_l28 | mz_3-092_l48 | quote | bb133af7b8 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-093_l3 | mz_3-093_l5 | quote | 5bebfb62c6 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the story 3-092 closes on running on mid-sentence |
| mz_3-094_l9 | mz_3-094_l16 | quote | 261283dc01 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-100_l32 | mz_3-100_l45 | quote | 0e7e40cf72 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-109_l5 | mz_3-109_l41 | quote | cae02d04af | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: a small-type extract, the informant “in his own words” |
| mz_3-109_l49 | mz_3-109_l49 | quote | 679105c118 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: a small-type extract, the informant “in his own words” |
| mz_3-110_l3 | mz_3-110_l19 | quote | cdca724b2f | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tale 3-109 closes on running on mid-sentence |
| mz_3-114_l35 | mz_3-114_l45 | quote | fe372c4a0e | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-115_l18 | mz_3-115_l47 | quote | 1be0fa029e | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-116_l3 | mz_3-116_l5 | quote | 1da60dc803 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-117_l25 | mz_3-117_l29 | quote | 7c0bd6fb34 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-118_l3 | mz_3-118_l11 | quote | bf3b50eda5 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-122_l36 | mz_3-122_l44 | quote | d817723fbc | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-123_l3 | mz_3-123_l27 | quote | 5f74028a3a | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tale 3-122 closes on running on mid-sentence |
| mz_3-124_l7 | mz_3-124_l19 | quote | 480c7cb900 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-124_l37 | mz_3-124_l46 | quote | a41351d1bb | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-125_l3 | mz_3-125_l7 | quote | 6693334da9 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tale 3-124 closes on running on mid-sentence |
| mz_3-132_l5 | mz_3-132_l51 | quote | cfc20b88c5 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-133_l3 | mz_3-133_l9 | quote | 9bd11f7022 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the story 3-132 closes on running on mid-sentence |
| mz_3-133_l21 | mz_3-133_l30 | quote | ad4d64dbf8 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-137_l30 | mz_3-137_l46 | quote | 8fa8cc20ca | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-157_l3 | mz_3-157_l53 | quote | 3676b22c6c | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-158_l3 | mz_3-158_l17 | quote | e3af00a692 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tale 3-157 closes on running on mid-sentence |
| mz_3-158_l19 | mz_3-158_l45 | quote | a5fcceb194 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-188_l38 | mz_3-188_l44 | quote | a524d88644 | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
| mz_3-189_l3 | mz_3-189_l35 | quote | 8f5f1f8661 | model:claude-opus-5-5 | model:claude-opus-5-5 | scan: small type at the head of the page, the tradition 3-188 closes on running on mid-sentence |
| mz_3-196_l24 | mz_3-196_l44 | quote | c4eec411dc | model:claude-opus-5-5 | model:claude-opus-5-5 | text: a quotation opening “, keyed apart from the body |
