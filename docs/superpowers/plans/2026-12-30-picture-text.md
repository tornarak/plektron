# Picture Text Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every picture in both books and on the encyclopedia's entries has alternative text saying what it shows.

**Architecture:** One rulings table, `picture_text`, keyed by a picture's name. One module, `harness/picture_text.py`, looks a picture up in it; the joined TEI, the website and the PDF each ask that module, and the EPUB reads the joined TEI. A new kind of question deals undescribed pictures out to a new agent.

**Tech Stack:** Python 3.14, Dolt (the rulings database), lxml, Jinja, Typst, pytest.

**Spec:** `docs/superpowers/specs/2026-12-30-picture-text-design.md`

## Global Constraints

- `alt` is at most 140 characters, counted in NFC; stored NFD. Never NFKC.
- A model's row renders `#llm`; one with `review` `ed` renders `#gt` where a model wrote it and `#ed` where `by` is `ed`.
- Report by default, `--commit` writes. Refs are `PP-NNN`; a whole book is `--all`.
- Nothing is written into `gt/` or `edition/`. No page file in `tei/` changes.
- Tests never write to the live tree: `tmp_path` and the `book` and `two` fixtures.
- Stage files by name. `ruling push` and deploying are the editor's.
- Touched test files while working; the whole suite once a task, `uv run pytest -n auto --dist loadfile`.

## Review Focus

- A picture replaced on its entry (a new Wikidata pick): the old text must not appear. Task 1.
- One picture described in both books: the book's own row is taken, and neither write fails. Task 1.
- `"`, `&` or `<` in a description: whole in EPUB, HTML and PDF. Tasks 2 and 3.
- A figure in several boxes, some described: the others keep the caption. Task 2.
- A Commons picture not fetched into `cache/commons`: said by name when the round is cut, and never dealt out. Task 4.

---

### Task 1: The table and its lookup

**Files:**
- Create: `harness/picture_text.py`, `harness/tests/test_picture_text.py`
- Modify: `harness/rulings_db.py` (`TABLES`, `misplaced`, a read over all books), `harness/rulings.py` (`check_row`, `DEAD_COSTS`, the sweep and its counts), `harness/pages.py` (`_as_ruled`)

**Interfaces:**
- Produces: `picture_text.ALT = 140`; `class Said(NamedTuple): alt: str; longer: str; rank: str`, with property `full -> str` (`longer or alt`); `picture_text.said(root: Path) -> dict[str, Said]`, by picture name; `picture_text.figure(root: Path, ref: str, key: str) -> str`, giving `fig:<stem>-<ref>/<key>`; `rulings_db.everywhere(root: Path, table: str) -> list[dict]`, rows of every book, each with its `book`.

- [ ] **Step 1: Write the failing tests** in `test_picture_text.py`:
  - `test_a_row_is_found_by_its_picture`: after adding `fig:chukchi-1-044/001` with alt `A sledge.`, `said(root)[...] == Said("A sledge.", "", "#llm")`.
  - `test_the_editors_yes_raises_the_rank`: `review` `ed` gives `#gt`; `by` `ed` gives `#ed`.
  - `test_this_books_row_comes_before_anothers`: the same `commons:` picture in both books of `two`; each root gets its own, and a book with none gets the other's.
  - `test_alt_stops_at_140`: 140 characters pass, 141 raise `Malformed` naming the count; a composed letter counts as one.
  - `test_alt_is_required`, `test_longer_must_be_longer_than_alt`.
  - `test_a_bad_name_is_refused`: `fig:nowhere` is refused with `picture_names.image_value`'s reason; a `fig:` or `file:` that `pictures.missing` cannot find is refused.
  - `test_a_new_row_leaves_every_page_up_to_date`: `pages._as_ruled` is equal before and after.
  - `test_a_picture_no_longer_shown_is_reported`: `ruling check` lists a `commons:` row no entry of the workspace shows as dead, cost `report`; one an entry shows is live.
- [ ] **Step 2:** `uv run pytest harness/tests/test_picture_text.py`. Expected: FAIL, no module `harness.picture_text`.
- [ ] **Step 3: Implement.** `TABLES["picture_text"] = Table(("picture",), ("alt", "longer"), …)`, its `about` taken from the spec's "What is kept". Leave the table out of `_as_ruled`: no page file is built from it.
- [ ] **Step 4:** the same command, and `uv run pytest harness/tests/test_rulings_db.py harness/tests/test_rulings.py`. Expected: PASS.
- [ ] **Step 5:** Document the table in `docs/apparatus.md` and the module in `harness/README.md`; run the suite; commit.

### Task 2: The joined book and the EPUB

**Files:**
- Modify: `harness/entities.py` (`map_text`), `harness/tei_book.py` (`graphic`, `_figure`, `_shown`), `harness/pictures.py` (`resolve` puts the picture's name in `image` for Commons' too), `harness/epub/xhtml.py` (`_figure`, `_shown`), `harness/epub/package.py`
- Test: `harness/tests/test_tei_book.py`, `test_epub_xhtml.py`, `test_epub_back.py`, `test_epub.py`

**Interfaces:**
- Consumes: `picture_text.said`, `picture_text.figure`.
- Produces: `entities.map_text(ident: str, store: dict) -> str`, a locator map's text; `<graphic url="…"><desc type="alt" resp="#llm">…</desc><desc type="longer" resp="#llm">…</desc></graphic>`, the second only where there is one; `package.accessibility(described: int, unread: int, shown: int) -> list[tuple[str, str]]`, the `accessibilityFeature` (if claimed) and `accessibilitySummary` pairs, in the spec's exact words.

- [ ] **Step 1: Write the failing tests.**
  - The joined book has the `<desc>` with its rank, and validates against `data/tei_all.rng`.
  - Two boxes, one described: its `img` has the description, the other the caption cut at 140.
  - An `alt` of `A "bow" & <arrow>` comes back the same when the XHTML is parsed.
  - An entry's picture has its description; without one, the entry's name.
  - `map_text`: `Uelen, within Chukchi Peninsula`; a people hung by `part-of:`, `Naukans, within Siberian Yupik`; with no parent, `Koryak, on the map`; one name for both, `Khatyrka, within Khatyrka (river)`. The joined book and the EPUB say the same.
  - No `<desc>` text shows in the EPUB's visible text.
  - `accessibility(3, 1, 4)`, `(4, 1, 4)` and `(4, 0, 4)` give the spec's three summaries, the first without `alternativeText`.
- [ ] **Step 2:** Run those files. Expected: FAIL.
- [ ] **Step 3: Implement.** `ALT` moves to `picture_text`; `xhtml` imports it.
- [ ] **Step 4:** Run them again. Expected: PASS. Then `edition epub` for both books, to a scratch directory. Expected: no error, and *The Chukchee*'s summary begins "0 of ".
- [ ] **Step 5:** Suite; commit.

### Task 3: The website and the PDF

**Files:**
- Modify: `harness/web/stores.py` (`crop`), `harness/web/templates/edition/_figure.html`, `_chapter.html`, `exempt.html`, `_picture.html`; `harness/pictures.py` (`at` gives `alt`), `harness/web/edition.py` (`preview`, `_entity_preview`, `map_preview`); `harness/pdf/sheet.py` (`Shown.alt: str = ""`), `harness/pdf/make.py`
- Test: `harness/tests/test_edition.py`, `test_pdf_sheet.py`, `test_pdf.py`

**Interfaces:**
- Consumes: `Said.full`, `entities.map_text`.
- Produces: `crop(...)` and `pictures.at(...)` records have `alt`, blank where there is no row.

- [ ] **Step 1: Write the failing tests.** A described figure's `img` has `full`; one with none has its caption as plain text, and "Figure" only where there is no caption either. The quoted `alt` of Task 2 survives in HTML. A row that is changed is served without a restart. A map's link preview has `map_text`. A PDF picture's `alt` is `full`, else its caption; today a figure's is empty.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement.** The macro takes `p.alt or alt`. Add `_ruled(root, "picture_text")` of every book of the workspace to each cache key whose value now holds a description.
- [ ] **Step 4:** Run them. Expected: PASS. Open 3-006 in `edition serve` and read the `alt` off the page.
- [ ] **Step 5:** `docs/edition.md`, "Pictures"; suite; commit.

### Task 4: The questions, the agent and the editor's screen

**Files:**
- Create: `.claude/agents/picture-agent.md`
- Modify: `harness/questions.py`, `harness/rounds.py`, `harness/cards.py`, `harness/cli/_ruling.py`, `harness/VERBS.md`, `.claude/hooks/rulings-agent-guard.sh`, `.claude/skills/rule-pages/SKILL.md`, `CLAUDE.md` (its row for the agent)
- Test: `harness/tests/test_ruling_rounds.py`, `test_ruling_edit.py`, `test_reader_guards.py`

**Interfaces:**
- Consumes: `picture_text.said`, `pictures.source_path`.
- Produces: `KINDS["picture_text"] = Kind("picture_text", "picture", "what a picture shows")`; a question `{row, ref, picture, caption, entry, gloss, look}`, `look` the file to open, `entry` and `gloss` blank for a book's figure.

- [ ] **Step 1: Write the failing tests.**
  - Every undescribed figure on the pages is asked about once, in the pages' order; a described one is not.
  - Entries' pictures are asked for only when the pages are the whole book, with `ref` blank, once each however many entries share one. They are one job, never split among processes.
  - `cut(agents=("picture",))` deals at most 20 to a batch. A picture whose file is not here is listed as `not_here` and dealt to nobody.
  - `cut` with no `agents` deals no pictures.
  - The guard, called with `picture`, allows `ruling claim|add|about|list`, `text show|grep`, and reading images under `scans/fig-crops/`, `edition/fig-img/`, `edition/images/` and `cache/commons/`; it blocks a page of `scans/`, `gt/`, and `--by ed`.
  - `ruling edit --kind picture_text` shows each row the editor has not read with its picture and caption, and boxes for `alt` and `longer`; Enter keeps it at `review` `ed`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3: Implement**, and write the agent's contract from the spec's "Who writes them", with the two kinship tables as its worked examples.
- [ ] **Step 4:** Run them, `test_cli_surface.py`, `test_doc_budget.py` and `test_doc_refs.py`. Expected: PASS.
- [ ] **Step 5:** Suite; commit.

### Task 5: Describe the pictures

**Files:** none; rows in the rulings database.

- [ ] **Step 1:** Add the two kinship tables, `by` `model:claude-opus-5-6`, and record the editor's yes of 2026-12-30 on both. The text is what the editor approved, `longer` as one paragraph:
  - `fig:chukchi-3-006/001`, alt: `Consanguinity: a family tree from Ancestors down through Self to Descendants, with uncles, aunts and cousins on side branches.`
  - its longer: `Consanguinity. A dotted line runs from Ancestors to Linked grand-parents. Below them, one line has four branches. First: Linked cousins. Second: (Father’s cousins), and below them 2d cousins. Third: Grand-parents, and below them Father and Mother; under a brace joining those two come Elder brothers, Self, Younger brothers and Sisters, with Child directly below Self; lines from Elder brothers, Child, Younger brothers and Sisters meet and lead to Grand-children, then Linked grand-children, then by a dotted line to Descendants. Fourth: Uncles and Aunts, and under a brace joining them, Cousins.`
  - `fig:chukchi-3-007/001`, alt: `Affinity of Male: a man’s relatives by marriage, set round Self and Wife, with a brace below the couple to Son and Daughter.`
  - its longer: `Affinity of Male. Relatives-in-law (Father-in-law and Mother-in-law) stand above Wife, joined to her by a line. A brace under Self and Wife leads to Son and Daughter. Relatives-in-law (Brother-in-law and Sister-in-law) stand to the left and Wife’s sister’s husband to the right, neither joined to anything. At the far right, a line leads from Child-in-law’s parents to Daughter-in-law and Son-in-law.`
- [ ] **Step 2:** Queue *The Chukchee*, `--all`, for `picture`. Send two agents only. Read all their rows beside the pictures, count what is wrong by kind, and mend the contract where one kind recurs.
- [ ] **Step 3:** Send the rest. Read every row. Then the *Materials*, which asks only for what is still undescribed.
- [ ] **Step 4:** `ruling check` and `ruling open --kind picture_text`, both books. Expected: nothing dead, nothing open but pictures listed as `not_here`.
- [ ] **Step 5:** Build all four EPUBs, both PDFs and the site into a scratch directory. Expected: no refusals; no `alt` empty or reading "A picture with no caption"; every EPUB claims `alternativeText` with the second summary. `epubcheck` finds no error in any.
