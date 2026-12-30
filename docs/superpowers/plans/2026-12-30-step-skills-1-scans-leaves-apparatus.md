# Step Skills, Part 1: Scans, Leaves, Apparatus — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** *The Eskimo of Siberia* stands in the workspace with its scans cut, its leaves named, its Contents read and its letters ruled, and the apparatus is a step any book can take.

**Architecture:** `harness/djvu.py` turns a DjVu into a PDF of the same layers, so `scans extract` runs unchanged. `harness/apparatus_read.py` holds what two blind readers made of one printed list, compares them, and writes the agreed list into the stores there are. Each step is run on the book before its skill is written.

**Tech Stack:** Python 3.14, pymupdf, Pillow, djvulibre (`ddjvu`, `djvused`, `djvudump`), click, pytest.

**Spec:** `docs/superpowers/specs/2026-12-30-step-skills-design.md`

## Global Constraints

- The book is `jesup/bogoras-eskimo/`, stem `eskimo`, one part, pages `1-001` to `1-052`, 300 dpi, not published.
- Report by default; `--commit` writes. Refs are `PP-NNN`. Exit 0 clean, 1 gate failed, 2 usage.
- Text is NFD. Never NFKC. Any `normalize()` names its form.
- A model's work is marked as a model's (`#llm`); only the editor's word raises it. No agent runs `apparatus answer` or `apparatus approve` except to record what the editor said.
- No step skill or its agent names one book's folder, letters or pages, but as an example.
- Every new action has its entry in `harness/VERBS.md`; every new document is reached from `CLAUDE.md`'s table; `CLAUDE.md` stays under 20,000 bytes.
- Tests never write to the live tree. Stage files by name, never `git add -A`. Do not push.
- Work in the primary tree, on `main` (the editor, 2026-12-30). Another session is ruling there at the same time: commit only this plan's files, by name, never stash, reset or check out, and read a shared file again before editing it.
- Touched test files while working; the whole suite once a task, in the background: `uv run pytest -n auto --dist loadfile`.

## Review Focus

- A DjVu page with type *and* a picture behind it (the Yukaghir volumes will have them): refused by name, never flattened. Task 1.
- An apparatus list whose two readings have a different number of entries: the extra or missing entry is one question, and the entries after it still line up. Task 3.
- A Contents that prints two entries with the same title (the *Materials* has "Разсказъ." twice): listed, never refused. Task 3.
- A reader that finds an answer already in the book: neither copy may hold `toc.json`, `loi.json`, `authorities.json`, `alphabet.json` or `runs.json`, or the other reader's file. Task 3.
- `reading queue` run on a book with letters nobody has ruled: refused, naming the command that shows them. Task 5.

---

### Task 1: A DjVu as a PDF of the same layers

**Files:**
- Create: `harness/djvu.py`, `harness/tests/test_djvu.py`
- Modify: `harness/cli/_scans.py`, `harness/VERBS.md`, `harness/README.md`, `docs/rasters.md`

**Interfaces:**
- Produces: `djvu.KINDS = ("type", "picture", "blank")`; `djvu.kind(ink: bool, background: bool) -> str`, raising `djvu.Mixed(ValueError)` when both; `djvu.convert(src: Path, out: Path, tick=None) -> list[dict]`, rows `{page, kind, w, h, words}`; the action `scans import-djvu FILE --out PDF [--force]`.

- [ ] **Step 1: Write the failing tests.** The fixture makes a real DjVu with `cjb2` (type), `c44` (picture) and `djvm -c`; skip the module if those tools are absent.
  - `test_type_and_a_picture_on_one_page_is_refused`: `kind(True, True)` raises `Mixed`; `kind(True, False) == "type"`, `kind(False, True) == "picture"`, `kind(False, False) == "blank"`.
  - `test_the_type_layer_is_the_djvus_own_pixels`: the PDF's image, decoded, equals `ddjvu -mode=mask` with no pixel different, is 1 bit, and is placed at (0, 0) at 300 dpi.
  - `test_a_picture_leaf_keeps_its_own_size`: a background stored at a third of the page comes out at that size, not the page's.
  - `test_the_hidden_text_is_carried`: `page.get_text("words")` gives the words of `djvused print-txt` in order, each left edge within 2 px; a word with an octal-escaped letter comes out as the letter.
  - `test_two_runs_give_one_file`: equal sha256.
  - `test_it_will_not_write_over_a_pdf`: exit 1 without `--force`.
  - `test_the_pdf_scans_as_any_other`: `scans extract --all --rasters DIR` over it refuses nothing, with the picture leaf in `masterless`.
- [ ] **Step 2:** `uv run pytest harness/tests/test_djvu.py`. Expected: FAIL, no module `harness.djvu`.
- [ ] **Step 3: Implement.** A page's background is blank when no pixel of `ddjvu -mode=background` is under 250. The picture's own size is that of its first `BG44` chunk in `djvudump`, got with `ddjvu -subsample=N`. Text goes in with a `TextWriter`, font `pymupdf.Font("cjk")`, `render_mode=3`, each word's size set so its width is the box's. Save with `no_new_id=True`; the metadata's `subject` holds the DjVu's name and sha256. Every page is classed before the PDF is written, so a refusal names all the mixed pages and leaves no file.
- [ ] **Step 4:** the same command, and `uv run pytest harness/tests/test_scans.py harness/tests/test_cli_surface.py`. Expected: PASS.
- [ ] **Step 5:** `docs/rasters.md` gains a short section on DjVu sources. Run the suite; commit.

### Task 2: The book, its scans and its leaves

**Files:**
- Create: `jesup/bogoras-eskimo/{project.json,volume.md,pdfs/bogoras-eskimo-of-siberia.pdf,tei/corpus-header.xml,data/pdf_images.json}`; what `leaf` writes under `review/` and `llm/`
- Modify: `.claude/skills/read-leaves/SKILL.md`, `docs/multitext.md` and `README.md` (three texts, not two), the spec (below)

- [ ] **Step 1:** Convert into `scratch/amnh/bogoras-eskimo-of-siberia.pdf`, and link it from `pdfs/` relatively, as the other books' are. Expected: 52 pages; 1, 2, 51 and 52 `picture`; 4, 6, 8, 10 and 12 `blank`; none refused.
- [ ] **Step 2:** Write `project.json`:

```json
{
  "stem": "eskimo",
  "prose_langs": ["en"],
  "native_langs": ["ypk", "ckt"],
  "parts": [{"n": 1, "pdf": "bogoras-eskimo-of-siberia"}],
  "masterless": ["1-001", "1-002", "1-051", "1-052"]
}
```

- [ ] **Step 3:** Write `tei/corpus-header.xml` on *The Chukchee*'s pattern, its bibliography read off leaves 1-005, 1-007 and 1-011 and marked `#llm`. `uv run harness tei header --root jesup/bogoras-eskimo` exits 0; `uv run pytest harness/tests/test_tier1_scope.py harness/tests/test_corpus_header.py` passes.
- [ ] **Step 4:** `scans extract --all --rasters DIR --commit`, `scans swap DIR --commit`, `scans check --all`, with `--root jesup/bogoras-eskimo`. Expected: 52 pages, 0 refused, check exits 0. Open 1-011, 1-031, 1-047 and 1-050 beside the DjVu's own pages.
- [ ] **Step 5:** Follow `/read-leaves` as it is written, noting each place it does not fit. Seven readers for 52 leaves, then the second readers.
- [ ] **Step 6: Stop for the editor.** Bring `leaf doubts --all` and the contact sheet, each question with what you would answer. One is known: 1-009, the volume's Contents, is to be text, which the approved design says; record it with `leaf answer 1-009 --kind text --commit`. 1-011 is `apparatus`.
- [ ] **Step 7:** Edit `/read-leaves`: what Step 5 found, and one line saying that no book has yet tried it on pictures from a DjVu. In the spec, take out "like the title pages": the leaf readers call a title page a cover, so it is shown and not read. Start `volume.md` with **The book**, **Stages** (with how many pages were opened) and **Waiting on the editor**.
- [ ] **Step 8:** Run the suite; commit.

### Task 3: Two blind readings of a printed list

**Files:**
- Create: `harness/apparatus_read.py`, `harness/tests/test_apparatus_read.py`, `.claude/agents/apparatus-reader.md`, `.claude/hooks/apparatus-reader-guard.sh`, `.claude/skills/read-apparatus/dispatch.md`
- Modify: `harness/cli/_apparatus.py`, `harness/VERBS.md`, `harness/README.md`, `harness/tests/test_reader_guards.py`, `harness/tests/test_cli_surface.py` (`NO_ALL_OK`: a list stands on the leaves named)

**Interfaces:**
- Consumes: `twice.copy_of(root, what)`, `twice.link(src, dst, skip)`, `twice.top_of(copy, root)`; `leaves.write_grid(ref, root)`; `dispatch.template(root, markers, doc_path)`.
- Produces: `LISTS = ("contents", "illustrations", "works", "alphabet")`; `draft_path(name: str, root: Path, second: bool = False) -> Path`, `review/_apparatus/NAME.json` and `NAME_second.json`; `load(name, root, second=False) -> dict | None`; `lay(name: str, refs: list[str], root: Path) -> list[Path]`, the two copies; `take(name, root) -> list[dict]`, rows `{reader, state, why}`; `issues(name, root, second=False) -> dict` with `errors` and `warnings`; `differ(name: str, a: dict, b: dict) -> list[dict]`, rows `{item, field, first, second}`. Actions `apparatus queue LIST REF [REF ...]`, `apparatus reconcile LIST`, `apparatus check [LIST] [--store]`.

A draft is `{"list", "refs", "entries", "notes"}`. What an entry holds, each value as printed:

| list | fields |
|---|---|
| `contents` | `ref`, `level` (0 front matter, 1, 2 …), `number` (without its point, or null), `title`, `page` |
| `illustrations` | `ref`, `kind` (`figure`, `plate`), `number`, `caption`, `page` |
| `works` | `ref`, `text` (the whole entry), `lang`, `author`, `title`, `year`, `place`, `cited_as` (a list) |
| `alphabet` | `ref`, `printed` (the letter), `codepoints` (`["U+0072", "U+0323"]`), `gloss`, `box` |

Any entry may have `misprint`, `printed => right`. An `alphabet` draft also has `says`: `{ref, text}`, each sentence of the note that defines no one letter.

- [ ] **Step 1: Write the failing tests.**
  - `test_neither_copy_holds_an_answer`: after `lay`, both copies lack the five `edition/` files, `review/_apparatus/` and the rulings database; `review/PP-NNN/` of each named leaf is a real directory with `grid.png`, not a link into the book.
  - `test_both_come_home_and_the_copies_go`: `take` says `being read` for a missing or failing draft, then `read`; the copies are removed once both are in.
  - `test_one_missing_entry_is_one_question`: `b` lacks the third of six entries; `differ` returns one row, `{"item": "3", "field": "entry", …}`. An entry only `b` has is item `+N`, its place in `b`.
  - `test_what_is_no_difference`: composed against decomposed letters, runs of spaces, and leaders (`. . . .`) give no row.
  - `test_a_leaf_with_no_entry_is_an_error`, `test_a_ref_outside_the_list_is_an_error`, `test_an_unknown_field_is_an_error`.
  - `test_pages_out_of_order_need_a_misprint`: 420 then 402 is an error; with `misprint` on either, none. Roman pages come before arabic.
  - `test_two_entries_of_one_title_are_a_warning`: same level, same parent: in `warnings`, `errors` empty.
  - `test_the_list_against_the_book`: a listed figure no leaf has, and a boxed figure the list lacks, are both in `warnings`; none on a book whose leaves are unread.
  - `test_check_store_sets_a_draft_against_the_store`: with `--store`, one row for each entry of the draft's leaves that `edition/`'s file has otherwise.
  - Guard, in `test_reader_guards.py`: allowed are `uv run harness leaf look` and `apparatus check`, reading `grid.png`, `look.png` and its own draft, writing `review/_apparatus/NAME.json`; refused are any other path, `--store`, and a pipe.
- [ ] **Step 2:** `uv run pytest harness/tests/test_apparatus_read.py harness/tests/test_reader_guards.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the module and the three actions. `queue` lays the copies out, draws each leaf's grid in both, and prints two prompts, alike but for the root. Both readers write `NAME.json`, each in its own copy; `take` names the second's `NAME_second.json`. `differ` lines entries up with `difflib.SequenceMatcher` over `(number, title or caption or text or printed)`.
- [ ] **Step 4: Write the agent**, on `leaf-reader`'s pattern: `model: sonnet`, tools Bash, Read, Write; one list, whole; read off crops, never off the whole leaf; the table above; type what is printed and never mend it; leaders are not typed; a letter it cannot name is `?` with a note. For `alphabet`: one entry a letter, a box tight round the letter, and the character it proposes, told that it is only a proposal. No book is named.
- [ ] **Step 5:** the command of Step 2, and `test_cli_surface.py`, `test_doc_refs.py`, `test_doc_budget.py`. Expected: PASS. Run the suite; commit.

### Task 4: A list into its store

**Files:**
- Modify: `harness/apparatus_read.py`, `harness/cli/_apparatus.py`, `harness/VERBS.md`, `docs/apparatus.md`
- Test: `harness/tests/test_apparatus_read.py`

**Interfaces:**
- Consumes: Task 3's `load`, `issues`, `differ`.
- Produces: `answers(name, root) -> dict`, off `review/_apparatus/NAME_answers.json`; `asked(name, root) -> list[dict]`, rows `{list, item, field, first, second, why}`; `answer(name, item, root, field=None, value=None, gone=False, commit=False) -> dict`; `entries(name, root) -> list[dict]`, the first reading with the answers laid over it; `accept(name, root, commit=False) -> dict`; `approve(name, root, commit=False) -> dict`. Actions `apparatus accept`, `doubts`, `answer`, `approve`.

- [ ] **Step 1: Write the failing tests.**
  - `test_it_needs_two_readings`: `accept` with one draft exits 1; with an error in either, exits 1; nothing is written.
  - `test_a_difference_is_asked_and_holds_nothing`: the first reading goes in, and `asked` lists the row until it is answered.
  - `test_an_answer`: with a value it changes the field; with none the first reading is right; `gone` takes the entry out; `+3` puts the second's entry in at its place. Answers outlive another `accept`.
  - `test_the_contents_store`: from the entries I (level 1, 419), 1 "The Dead Bride" (level 2, 419) and II (level 1, 437), `toc.json` has ids `secI`, `secI.1`, `secII`; `page_start` integers; `chapter` `I`, `I`, `II`; each its `ref`; and `source.resp.title` `#llm`. A level 0 entry's id is `front.` and its title in kebab case.
  - `test_the_run_is_declared`: `runs.json` gains `{"id": "contents", "kind": "toc", "title": "Contents", "refs": [...], "source": "edition/toc.json"}` and keeps what it held; `apparatus runs` has no error but the chapters' `no-opener`.
  - `test_a_store_the_editor_has_is_not_written_over`: a `toc.json` without `source.resp` is refused.
  - `test_approve`: takes `source.resp` out; refused while anything is asked.
  - `test_the_illustrations_store` and `test_the_works_store`: one entry each comes out with the fields *The Chukchee*'s `loi.json` and `authorities.json` have; a work's `key` is its author's surname and year, with `a`, `b` where two share it.
- [ ] **Step 2:** `uv run pytest harness/tests/test_apparatus_read.py`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** the same, with `test_apparatus.py`, `test_chapters.py` and `test_cli_surface.py`. Expected: PASS. Run the suite; commit.

### Task 5: The letters

**Files:**
- Create: `harness/letters.py`, `harness/tests/test_letters.py`
- Modify: `harness/apparatus_read.py` (`accept` for `alphabet`), `harness/cli/_apparatus.py`, `harness/dispatch.py` (`queue_refs`, reading tracks only), `harness/VERBS.md`, `docs/multitext.md` ("Keying rules, workspace over text")

**Interfaces:**
- Consumes: `apparatus_read.entries`, `answers`; `keying.workspace_rules(root)`, `keying.rules(root)`.
- Produces: `letters.waiting(root: Path) -> list[str]`, the printed letters nobody has ruled; `letters.notation(rows: list[dict], root: Path) -> dict`, the book's `config/keying.json`; `letters.sheet(root: Path) -> Path`, `review/_apparatus/letters.html`. Action `apparatus letters`; `apparatus answer alphabet ITEM [--as U+XXXX[+U+XXXX]]`.

- [ ] **Step 1: Write the failing tests**, on a workspace whose `keying.json` is a copy of the live one.
  - `test_a_letter_the_workspace_calls_a_slip_is_a_letter_here`: ruled U+2018, "aspiration": the result deletes it from `tier1_traps` and `lookalike_greps`; ruled U+00B7: from `lookalikes`, `tier1_traps`, `lookalike_chars` and `lookalike_greps`; each is in `inventory` under its Unicode name.
  - `test_a_marked_letter`: `r` + U+0323 changes nothing, the mark being in the inventory; `i` + U+0308 is taken out of `orthographic_bases`.
  - `test_a_plain_letter_changes_nothing`: `f` adds no row.
  - `test_every_change_says_why`: each has its `_why`, the leaf and the printed gloss; written to the book, `keying.rules(root)` loads.
  - `test_nothing_is_in_force_until_every_letter_is_ruled`: with one of three unruled, `accept alphabet --commit` exits 1 and there is no `config/keying.json`; `waiting` names it.
  - `test_no_page_is_queued_meanwhile`: `reading queue` raises `Unready` with `harness apparatus letters` in its message; after `accept`, and on a book with no alphabet draft, it does not.
  - `test_the_sheet`: a row a letter: its crop off the scan, the character proposed at 48 px, its codepoints and Unicode names, the printed gloss, and what the workspace makes of that character now.
  - `test_the_alphabet_store`: `edition/alphabet.json` has a `sorts` entry a letter with `"ipa": false`, and `says` under `rules`; no run is declared, and the leaf stays text.
- [ ] **Step 2:** `uv run pytest harness/tests/test_letters.py`. Expected: FAIL.
- [ ] **Step 3: Implement.** `letters` writes the sheet and opens it in the browser.
- [ ] **Step 4:** the same, with `test_keying.py`, `test_alphabet.py` and `test_dispatch_prompt.py`. Expected: PASS. Run the suite; commit.

### Task 6: The apparatus step, run

- [ ] **Step 1:** `apparatus queue contents 1-011` and `apparatus queue alphabet 1-050` on the book; four readers, their prompts unedited. `reconcile`, `check`, `doubts`.
- [ ] **Step 2:** Read both lists against the scan yourself. The Contents has 20 entries: I, II and III, sixteen tales under I, one text under III.
- [ ] **Step 3: The trial on the other two lists.** On *The Chukchee*: `apparatus queue illustrations 1-014 1-018` and `apparatus queue works 1-023 1-024`, then `reconcile` and `check NAME --store`. Look at every row on the scan and count whose mistake it is. **Never `accept` there.** Where one kind of mistake recurs, mend the agent's instructions and read those leaves again with fresh readers.
- [ ] **Step 4: Stop for the editor.** Bring the letters' sheet, the differences in the Contents, and the trial's count. Nobody rules a letter but the editor.
- [ ] **Step 5:** Record the answers, `accept` both, `approve` what they approve. `corpus rules --root jesup/bogoras-eskimo` shows the changes as the text's. Commit the book's files; `volume.md` says what was ruled and why.

### Task 7: The skill, the index and the proof

**Files:**
- Create: `.claude/skills/read-apparatus/SKILL.md`, `harness/tests/test_step_skills.py`
- Modify: `.claude/skills/take-on-a-volume/SKILL.md`, `docs/pipeline.md` (3, and 1 for a DjVu), `docs/apparatus.md`, `CLAUDE.md` (the table; the second text's layout lines where they say two)

- [ ] **Step 1: Write the failing tests.**
  - `test_the_index_names_every_step_skill`: every directory under `.claude/skills/` with a `SKILL.md` is named in `take-on-a-volume`, but for `BESIDE = {"take-on-a-volume", "read-moll-page", "read-b1937-page"}`.
  - `test_a_step_skill_is_no_books`: `read-leaves`, `read-apparatus`, `review-zones`, `rule-pages`, `curate-entities`, `translate` and `proofread-edition`, with the agents each dispatches, have no `--root jesup/<book>` outside a line saying "for example". Those that fail now go in a `YET` set, each with the part of this work that mends it.
- [ ] **Step 2:** `uv run pytest harness/tests/test_step_skills.py`. Expected: FAIL on the index.
- [ ] **Step 3: Write `/read-apparatus`** from what Task 6 did, in the order the spec sets for every step skill: what it makes and needs; what it takes for granted and how to test that; by hand; with agents; what a failure looks like; when to stop for the editor; what to write down and where. It says that the list of illustrations and the works cited were proved on two leaves each of one book, with Task 6's count. Under 120 lines.
- [ ] **Step 4: Rewrite the head of `/take-on-a-volume`** as the summary and index: the twelve steps in a table, each with its skill or its commands and its screen, reading showing the two books' own skills until `/read-pages` is written, and English and the edition no longer missing; then where a book stands, setting up a new book (DjVu and the header file included), and scans. What it says of looking after each stage and stopping for the editor stays.
- [ ] **Step 5: Ask a fresh agent**, given the repository and "take on `jesup/bogoras-eskimo`, what comes next?", to change nothing and answer. It should say lines and zones, by `/review-zones`, on three unlike pages first. If it does not, mend the skill, not the question.
- [ ] **Step 6: The other books are unchanged.** `tei generate --all` for *The Chukchee* and the *Materials* here; the sha256 of every file in both `tei/` directories is as it was before Task 1 (`scratch/step-skills/tei-before.txt`, taken first), but for pages the other session's rulings changed, each of which is named.
- [ ] **Step 7:** Run the suite; commit. On plektron-v3i, note that the agents' half is done and the screen is what is left.
