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

**An element across a page is the same kind on both pages, and the seam ruled
`continues`** (the editor, 2026-12-24). Each page states its own half — the
continuation's band is `MainZone-Other` with its own row here (or its own patch),
never `MainZone-Continued` — and `rulings/seams.md` says they are one element.
Nothing infers a kind from the neighbouring page. A page opening on a band ruled
here as anything but `heading` or `title` has no label witness for its seam, so
`harness tei gaps` lists it until the seam is ruled.

| ref | first | last | kind | status | by | seen | note |
|---|---|---|---|---|---|---|---|
| 1-021 | mz_1-021_l1 | mz_1-021_l1 | title | proposed | model:claude-opus-5-5 | e4089b4d7d | scan: the work’s own title, large small caps over a short rule |
| 1-021 | mz_1-021_l2 | mz_1-021_l2 | heading | proposed | model:claude-opus-5-5 | 42de38d201 | scan: centred capitals under the title’s rule; front matter, which takes no milestone |
| 2-007 | mz_2-007_l14 | mz_2-007_l23 | quote | proposed | model:claude-opus-5-5 | 08dee70083 | text: a quotation opening “, keyed apart from the body |
| 2-020 | mz_2-020_l41 | mz_2-020_l43 | quote | proposed | model:claude-opus-5-5 | f76c896bc7 | text: a quotation opening “, keyed apart from the body |
| 2-021 | mz_2-021_l5 | mz_2-021_l7 | quote | proposed | model:claude-opus-5-5 | 26f2590a18 | text: a quotation opening “, keyed apart from the body |
| 2-021 | mz_2-021_l10 | mz_2-021_l18 | quote | proposed | model:claude-opus-5-5 | f675cfd913 | text: a quotation opening “, keyed apart from the body |
| 2-021 | mz_2-021_l23 | mz_2-021_l30 | quote | proposed | model:claude-opus-5-5 | f05516bd29 | text: a quotation opening “, keyed apart from the body |
| 2-022 | mz_2-022_l3 | mz_2-022_l7 | quote | proposed | model:claude-opus-5-5 | cff1b8839f | text: a quotation opening “, keyed apart from the body |
| 2-054 | mz_2-054_l14 | mz_2-054_l18 | paraphrase | proposed | model:claude-opus-5-5 | c97059b9f0 | scan: small type, no quotation marks; its note ¹ cites Jochelson, The Koryak, p. 26 |
| 2-056 | mz_2-056_l28 | mz_2-056_l31 | paraphrase | proposed | model:claude-opus-5-5 | 2fb54f6d06 | scan: small type, no quotation marks; its notes cite Jochelson, The Koryak, p. 27 (²) and Schrenck (³) |
| 2-145 | mz_2-145_l39 | mz_2-145_l43 | quote | proposed | model:claude-opus-5-5 | 68dc6e6766 | text: a quotation opening “, keyed apart from the body |
| 2-146 | mz_2-146_l11 | mz_2-146_l14 | quote | proposed | model:claude-opus-5-5 | 22a7090ce4 | text: a quotation opening “, keyed apart from the body |
| 2-146 | mz_2-146_l17 | mz_2-146_l19 | quote | proposed | model:claude-opus-5-5 | 10eef0910c | text: a quotation opening “, keyed apart from the body |
| 2-194 | mz_2-194_l36 | mz_2-194_l43 | quote | proposed | model:claude-opus-5-5 | c29442464d | scan: a small-type extract under “I will cite only the part …”, no quotation marks |
| 2-216 | mz_2-216_l5 | mz_2-216_l8 | quote | proposed | model:claude-opus-5-5 | 0f0cb09d9d | text: a quotation opening “, keyed apart from the body |
| 2-226 | mz_2-226_l4 | mz_2-226_l5 | heading | proposed | model:claude-opus-5-5 | 6f12af319a | text: an incantation’s numbered head, not in the ToC |
| 2-227 | mz_2-227_l8 | mz_2-227_l8 | attribution | proposed | model:claude-opus-5-5 | c4e048a16f | text: the informant line an incantation was told by |
| 2-227 | mz_2-227_l28 | mz_2-227_l28 | attribution | proposed | model:claude-opus-5-5 | b443d1754d | text: the informant line an incantation was told by |
| 2-227 | mz_2-227_l29 | mz_2-227_l29 | heading | proposed | model:claude-opus-5-5 | 15d3b6e39f | text: an incantation’s numbered head, not in the ToC |
| 2-228 | mz_2-228_l13 | mz_2-228_l14 | attribution | proposed | model:claude-opus-5-5 | 9711ee5d38 | text: the informant line an incantation was told by |
| 2-228 | mz_2-228_l15 | mz_2-228_l15 | heading | proposed | model:claude-opus-5-5 | 7e1d7c1aae | text: an incantation’s numbered head, not in the ToC |
| 2-228 | mz_2-228_l21 | mz_2-228_l21 | attribution | proposed | model:claude-opus-5-5 | 493bf0d75c | text: the informant line an incantation was told by |
| 2-228 | mz_2-228_l22 | mz_2-228_l22 | heading | proposed | model:claude-opus-5-5 | 632d8c9970 | text: an incantation’s numbered head, not in the ToC |
| 2-228 | mz_2-228_l27 | mz_2-228_l28 | attribution | proposed | model:claude-opus-5-5 | 2c9dba5b73 | text: the informant line an incantation was told by |
| 2-228 | mz_2-228_l33 | mz_2-228_l33 | attribution | proposed | model:claude-opus-5-5 | 0f04b4b871 | text: the informant line an incantation was told by |
| 2-228 | mz_2-228_l34 | mz_2-228_l34 | heading | proposed | model:claude-opus-5-5 | 4d91a7bb9d | text: an incantation’s numbered head, not in the ToC |
| 2-229 | mz_2-229_l12 | mz_2-229_l12 | attribution | proposed | model:claude-opus-5-5 | 771763e494 | text: the informant line an incantation was told by |
| 2-229 | mz_2-229_l35 | mz_2-229_l35 | attribution | proposed | model:claude-opus-5-5 | ff933f7683 | text: the informant line an incantation was told by |
| 2-229 | mz_2-229_l39 | mz_2-229_l39 | attribution | proposed | model:claude-opus-5-5 | eba6fef9e8 | text: the informant line an incantation was told by |
| 2-230 | mz_2-230_l6 | mz_2-230_l6 | attribution | proposed | model:claude-opus-5-5 | ffa55f0756 | text: the informant line an incantation was told by |
| 2-230 | mz_2-230_l10 | mz_2-230_l10 | attribution | proposed | model:claude-opus-5-5 | 86c38e4607 | text: the informant line an incantation was told by |
| 2-230 | mz_2-230_l11 | mz_2-230_l11 | heading | proposed | model:claude-opus-5-5 | 62c9e2228e | text: an incantation’s numbered head, not in the ToC |
| 2-230 | mz_2-230_l14 | mz_2-230_l14 | heading | proposed | model:claude-opus-5-5 | 36cb8d12e4 | text: an incantation’s numbered head, not in the ToC |
| 2-230 | mz_2-230_l18 | mz_2-230_l18 | attribution | proposed | model:claude-opus-5-5 | 6e35bf440c | text: the informant line an incantation was told by |
| 2-230 | mz_2-230_l19 | mz_2-230_l19 | heading | proposed | model:claude-opus-5-5 | 51722473b5 | text: an incantation’s numbered head, not in the ToC |
| 2-231 | mz_2-231_l39 | mz_2-231_l39 | attribution | proposed | model:claude-opus-5-5 | 819d7b2034 | text: the informant line an incantation was told by |
| 2-233 | mz_2-233_l6 | mz_2-233_l6 | attribution | proposed | model:claude-opus-5-5 | bd8f7902be | text: the informant line an incantation was told by |
| 2-233 | mz_2-233_l12 | mz_2-233_l12 | attribution | proposed | model:claude-opus-5-5 | fe3982acda | text: the informant line an incantation was told by |
| 2-233 | mz_2-233_l17 | mz_2-233_l17 | attribution | proposed | model:claude-opus-5-5 | 6e3810a1c9 | text: the informant line an incantation was told by |
| 2-233 | mz_2-233_l25 | mz_2-233_l25 | attribution | proposed | model:claude-opus-5-5 | f2cfe40e3c | text: the informant line an incantation was told by |
| 2-234 | mz_2-234_l34 | mz_2-234_l34 | attribution | proposed | model:claude-opus-5-5 | fc9711749b | text: the informant line an incantation was told by |
| 2-234 | mz_2-234_l39 | mz_2-234_l39 | attribution | proposed | model:claude-opus-5-5 | 45dfa896b9 | text: the informant line an incantation was told by |
| 2-235 | mz_2-235_l17 | mz_2-235_l17 | attribution | proposed | model:claude-opus-5-5 | ffe11a1abc | text: the informant line an incantation was told by |
| 2-235 | mz_2-235_l22 | mz_2-235_l22 | attribution | proposed | model:claude-opus-5-5 | c12312e41c | text: the informant line an incantation was told by |
| 2-235 | mz_2-235_l28 | mz_2-235_l28 | attribution | proposed | model:claude-opus-5-5 | e18189744f | text: the informant line an incantation was told by |
| 2-235 | mz_2-235_l40 | mz_2-235_l40 | attribution | proposed | model:claude-opus-5-5 | e946fe96f8 | text: the informant line an incantation was told by |
| 2-236 | mz_2-236_l3 | mz_2-236_l3 | heading | proposed | model:claude-opus-5-5 | 4f86d06445 | text: an incantation’s numbered head, not in the ToC |
| 2-236 | mz_2-236_l19 | mz_2-236_l19 | attribution | proposed | model:claude-opus-5-5 | 4d4d9523f2 | text: the informant line an incantation was told by |
| 2-236 | mz_2-236_l27 | mz_2-236_l27 | attribution | proposed | model:claude-opus-5-5 | 172ec0bb60 | text: the informant line an incantation was told by |
| 2-236 | mz_2-236_l37 | mz_2-236_l37 | attribution | proposed | model:claude-opus-5-5 | 9bc65f264d | text: the informant line an incantation was told by |
| 2-236 | mz_2-236_l38 | mz_2-236_l38 | heading | proposed | model:claude-opus-5-5 | 75aca65183 | text: an incantation’s numbered head, not in the ToC |
| 2-237 | mz_2-237_l6 | mz_2-237_l6 | attribution | proposed | model:claude-opus-5-5 | 841745455c | text: the informant line an incantation was told by |
| 2-237 | mz_2-237_l7 | mz_2-237_l7 | heading | proposed | model:claude-opus-5-5 | 86be1eed5e | text: an incantation’s numbered head, not in the ToC |
| 2-237 | mz_2-237_l15 | mz_2-237_l15 | attribution | proposed | model:claude-opus-5-5 | 619f95b811 | text: the informant line an incantation was told by |
| 2-237 | mz_2-237_l25 | mz_2-237_l25 | attribution | proposed | model:claude-opus-5-5 | 808e782d0d | text: the informant line an incantation was told by |
| 2-237 | mz_2-237_l26 | mz_2-237_l26 | heading | proposed | model:claude-opus-5-5 | 827e11df50 | text: an incantation’s numbered head, not in the ToC |
| 2-238 | mz_2-238_l9 | mz_2-238_l9 | attribution | proposed | model:claude-opus-5-5 | e7410757db | text: the informant line an incantation was told by |
| 2-238 | mz_2-238_l10 | mz_2-238_l10 | heading | proposed | model:claude-opus-5-5 | 00cee65261 | text: an incantation’s numbered head, not in the ToC |
| 2-238 | mz_2-238_l25 | mz_2-238_l25 | attribution | proposed | model:claude-opus-5-5 | 36ee4f53e0 | text: the informant line an incantation was told by |
| 2-238 | mz_2-238_l26 | mz_2-238_l26 | heading | proposed | model:claude-opus-5-5 | 02ee31bceb | text: an incantation’s numbered head, not in the ToC |
| 2-238 | mz_2-238_l33 | mz_2-238_l33 | attribution | proposed | model:claude-opus-5-5 | be89ae227d | text: the informant line an incantation was told by |
| 2-238 | mz_2-238_l38 | mz_2-238_l38 | attribution | proposed | model:claude-opus-5-5 | e028d4bad9 | text: the informant line an incantation was told by |
| 2-243 | mz_2-243_l23 | mz_2-243_l27 | quote | proposed | model:claude-opus-5-5 | c3f923c5e1 | text: a quotation opening “, keyed apart from the body |
| 3-031 | mz_3-031_l9 | mz_3-031_l35 | quote | proposed | model:claude-opus-5-5 | 19b5bc6387 | text: a quotation opening “, keyed apart from the body |
| 3-031 | mz_3-031_l38 | mz_3-031_l45 | quote | proposed | model:claude-opus-5-5 | 7d23fe66af | text: a quotation opening “, keyed apart from the body |
| 3-036 | mz_3-036_l25 | mz_3-036_l30 | quote | proposed | model:claude-opus-5-5 | 4eb48ad902 | text: a quotation opening “, keyed apart from the body |
| 3-040 | mz_3-040_l3 | mz_3-040_l11 | quote | proposed | model:claude-opus-5-5 | 21687bc296 | text: a quotation opening “, keyed apart from the body |
| 3-054 | mz_3-054_l20 | mz_3-054_l49 | quote | proposed | model:claude-opus-5-5 | eb5139db0d | text: a quotation opening “, keyed apart from the body |
| 3-067 | mz_3-067_l31 | mz_3-067_l39 | quote | proposed | model:claude-opus-5-5 | cd075ed722 | text: a quotation opening “, keyed apart from the body |
| 3-069 | mz_3-069_l43 | mz_3-069_l44 | quote | proposed | model:claude-opus-5-5 | 1b0d26682e | text: a quotation opening “, keyed apart from the body |
| 3-081 | mz_3-081_l5 | mz_3-081_l32 | quote | proposed | model:claude-opus-5-5 | a2d221f8a3 | text: a quotation opening “, keyed apart from the body |
| 3-084 | mz_3-084_l42 | mz_3-084_l44 | quote | proposed | model:claude-opus-5-5 | fe8629429c | text: a quotation opening “, keyed apart from the body |
| 3-092 | mz_3-092_l28 | mz_3-092_l48 | quote | proposed | model:claude-opus-5-5 | bb133af7b8 | text: a quotation opening “, keyed apart from the body |
| 3-094 | mz_3-094_l9 | mz_3-094_l16 | quote | proposed | model:claude-opus-5-5 | 261283dc01 | text: a quotation opening “, keyed apart from the body |
| 3-100 | mz_3-100_l32 | mz_3-100_l45 | quote | proposed | model:claude-opus-5-5 | 0e7e40cf72 | text: a quotation opening “, keyed apart from the body |
| 3-109 | mz_3-109_l5 | mz_3-109_l41 | quote | proposed | model:claude-opus-5-5 | cae02d04af | scan: a small-type extract, the informant “in his own words” |
| 3-109 | mz_3-109_l49 | mz_3-109_l49 | quote | proposed | model:claude-opus-5-5 | 679105c118 | scan: a small-type extract, the informant “in his own words” |
| 3-114 | mz_3-114_l35 | mz_3-114_l45 | quote | proposed | model:claude-opus-5-5 | fe372c4a0e | text: a quotation opening “, keyed apart from the body |
| 3-115 | mz_3-115_l18 | mz_3-115_l47 | quote | proposed | model:claude-opus-5-5 | 1be0fa029e | text: a quotation opening “, keyed apart from the body |
| 3-116 | mz_3-116_l3 | mz_3-116_l5 | quote | proposed | model:claude-opus-5-5 | 1da60dc803 | text: a quotation opening “, keyed apart from the body |
| 3-117 | mz_3-117_l25 | mz_3-117_l29 | quote | proposed | model:claude-opus-5-5 | 7c0bd6fb34 | text: a quotation opening “, keyed apart from the body |
| 3-118 | mz_3-118_l3 | mz_3-118_l11 | quote | proposed | model:claude-opus-5-5 | bf3b50eda5 | text: a quotation opening “, keyed apart from the body |
| 3-122 | mz_3-122_l36 | mz_3-122_l44 | quote | proposed | model:claude-opus-5-5 | d817723fbc | text: a quotation opening “, keyed apart from the body |
| 3-124 | mz_3-124_l7 | mz_3-124_l19 | quote | proposed | model:claude-opus-5-5 | 480c7cb900 | text: a quotation opening “, keyed apart from the body |
| 3-124 | mz_3-124_l37 | mz_3-124_l46 | quote | proposed | model:claude-opus-5-5 | a41351d1bb | text: a quotation opening “, keyed apart from the body |
| 3-132 | mz_3-132_l5 | mz_3-132_l51 | quote | proposed | model:claude-opus-5-5 | cfc20b88c5 | text: a quotation opening “, keyed apart from the body |
| 3-133 | mz_3-133_l21 | mz_3-133_l30 | quote | proposed | model:claude-opus-5-5 | ad4d64dbf8 | text: a quotation opening “, keyed apart from the body |
| 3-137 | mz_3-137_l30 | mz_3-137_l46 | quote | proposed | model:claude-opus-5-5 | 8fa8cc20ca | text: a quotation opening “, keyed apart from the body |
| 3-157 | mz_3-157_l3 | mz_3-157_l53 | quote | proposed | model:claude-opus-5-5 | 3676b22c6c | text: a quotation opening “, keyed apart from the body |
| 3-158 | mz_3-158_l19 | mz_3-158_l45 | quote | proposed | model:claude-opus-5-5 | a5fcceb194 | text: a quotation opening “, keyed apart from the body |
| 3-188 | mz_3-188_l38 | mz_3-188_l44 | quote | proposed | model:claude-opus-5-5 | a524d88644 | text: a quotation opening “, keyed apart from the body |
| 3-196 | mz_3-196_l24 | mz_3-196_l44 | quote | proposed | model:claude-opus-5-5 | c4eec411dc | text: a quotation opening “, keyed apart from the body |
| 2-146 | mz_2-146_l3 | mz_2-146_l9 | quote | proposed | model:claude-opus-5-5 | 53486723d6 | scan: small type at the head of the page, the extract 2-145 closes on running on mid-sentence |
| 2-195 | mz_2-195_l3 | mz_2-195_l5 | quote | proposed | model:claude-opus-5-5 | f96e5b5966 | scan: small type at the head of the page, the extract 2-194 closes on running on mid-sentence |
| 3-032 | mz_3-032_l3 | mz_3-032_l54 | quote | proposed | model:claude-opus-5-5 | a7be1bd1a7 | scan: small type filling the page, the extract 3-031 closes on running on mid-sentence |
| 3-055 | mz_3-055_l3 | mz_3-055_l44 | quote | proposed | model:claude-opus-5-5 | a8ecde8f66 | scan: small type at the head of the page, the tale 3-054 closes on running on mid-sentence |
| 3-033 | mz_3-033_l3 | mz_3-033_l24 | quote | proposed | model:claude-opus-5-5 | 255588f70d | scan: small type at the head of the page, the story 3-032 sets whole running on mid-sentence |
| 3-070 | mz_3-070_l3 | mz_3-070_l14 | quote | proposed | model:claude-opus-5-5 | 85219db201 | scan: small type at the head of the page, the tale 3-069 closes on running on mid-sentence |
| 3-085 | mz_3-085_l3 | mz_3-085_l24 | quote | proposed | model:claude-opus-5-5 | 268c6802bb | scan: small type at the head of the page, the story 3-084 closes on running on mid-sentence |
| 3-093 | mz_3-093_l3 | mz_3-093_l5 | quote | proposed | model:claude-opus-5-5 | 5bebfb62c6 | scan: small type at the head of the page, the story 3-092 closes on running on mid-sentence |
| 3-110 | mz_3-110_l3 | mz_3-110_l19 | quote | proposed | model:claude-opus-5-5 | cdca724b2f | scan: small type at the head of the page, the tale 3-109 closes on running on mid-sentence |
| 3-123 | mz_3-123_l3 | mz_3-123_l27 | quote | proposed | model:claude-opus-5-5 | 5f74028a3a | scan: small type at the head of the page, the tale 3-122 closes on running on mid-sentence |
| 3-125 | mz_3-125_l3 | mz_3-125_l7 | quote | proposed | model:claude-opus-5-5 | 6693334da9 | scan: small type at the head of the page, the tale 3-124 closes on running on mid-sentence |
| 3-133 | mz_3-133_l3 | mz_3-133_l9 | quote | proposed | model:claude-opus-5-5 | 9bd11f7022 | scan: small type at the head of the page, the story 3-132 closes on running on mid-sentence |
| 3-158 | mz_3-158_l3 | mz_3-158_l17 | quote | proposed | model:claude-opus-5-5 | e3af00a692 | scan: small type at the head of the page, the tale 3-157 closes on running on mid-sentence |
| 3-189 | mz_3-189_l3 | mz_3-189_l35 | quote | proposed | model:claude-opus-5-5 | 8f5f1f8661 | scan: small type at the head of the page, the tradition 3-188 closes on running on mid-sentence |
