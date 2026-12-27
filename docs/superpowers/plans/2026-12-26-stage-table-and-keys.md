# Stage Table and Keys Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the process in one table at the head of `docs/pipeline.md`, and make every model name a book form by its ASCII key instead of typing its characters.

**Architecture:** One new module, `harness/names.py`, turns a form into its key, a key into the form the book prints, and refuses typed notation. It works forwards only: it keys the words the text holds and compares, so nothing is ever decoded into a form the book lacks. The commands that list forms and the commands that take them call it. Reading a page keeps `harness/lookup.py`, which gains a second marker for a word the book has not shown yet.

**Tech Stack:** Python 3.14, click, pytest. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`, "The process" and "Keys" (steps 1 and 2 of its "Order of work"). Steps 3 to 5, the database, are not in this plan.

## Global Constraints

- `tei/` of both books is byte for byte the same at the end as at the start.
- A key names one exact spelling, capitals and marks included.
- Words are named as corrected. Only `tei erratum --printed` names the print.
- Keys come from the ground truth and from text published unreviewed. **A page reader is offered only the ground truth.**
- The editor's browser pages are untouched: they type what they like.
- No existing row, note, article or translation is rewritten.
- NFD everywhere; every `normalize()` names its form; never NFKC.
- Report by default, `--commit` writes. Exit 0 clean, 1 gate failed, 2 usage error.
- Every new action or flag gets its `harness/VERBS.md` entry in the same task (`test_cli_surface.py`).
- `CLAUDE.md` is 19,996 bytes of 20,000: do not add to it.
- `uv run python`, `uv run pytest`. Tests write only under `tmp_path`; the live books are read, never written.
- Commit locally after each task, staging files by name. Never push. End messages with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## The notation of a name

| written | means | where |
|---|---|---|
| `{Kulu'c^i}` | the word of this book with that key | everywhere |
| `{key key}` | a run of words | after the ground truth |
| `{chukchi:key}` | another book's word; the prefix is a `stem` from `project.json` | after the ground truth |
| `{=Bergström}` | these characters as they are: a name the book never prints, or a slip no key can spell | everywhere |
| `{?Kulu'c^i}` | this is what I see: a new word, spelled in the key alphabet | reading a page only |

A field that holds nothing but a form (`form`, `word`) takes the bare key, braces optional. A field of prose, and an entity's name or alias, needs the braces.

`=` cannot open a real key: it is a combining mark in both schemes, and no form starts with one. `?` is in neither alphabet.

**Measured 2026-12-26, both books:** no two words share a key; every override and occurrence row names a word on its line; the text of a book loads in 2 to 4 seconds.

## Review Focus

1. **A key left without braces in a note** (`the word Kulu'c^i`) would be shown to a reader as it stands. It is refused, naming the braces. (Task 4)
2. **A reader copies a line of context holding forms into a quote.** The context is printed with keys in place, so the copied quote works. (Tasks 5, 6)
3. **An English or Russian ending on a form**: `{Kere'tkun}’s`, `{Kuva'r}'s`, `{Ajn_1an.va't}’омъ`. All pass. (Task 4)
4. **The few printed words no key can spell** (`□ña`, `l’Académie`). They may be typed, but only exactly as the book prints them. (Task 4)
5. **A page published unreviewed** gives keys to later steps and is never offered to a page reader as known. (Tasks 3, 9)

## Files

| file | part |
|---|---|
| `harness/names.py` (new) | forms to keys, keys to forms, refusal of typed notation |
| `harness/lookup.py` | reading a page: `{?…}` and `{=…}` beside `{key}` |
| `harness/rulings.py`, `harness/cli/_lexicon.py` | language and gloss batches |
| `harness/cli/_text.py` | `text expand` |
| `harness/translation.py`, `harness/cli/_translation.py` | `translation put` |
| `harness/cli/_entity.py`, `_tei.py`, `harness/editorial.py`, `harness/context.py`, `harness/counterpart.py` | listings and single forms |
| `harness/proposal_check.py`, `harness/review.py`, `harness/leaves.py` | what a page reader writes |
| `harness/tests/test_names.py` (new) | the module |

---

### Task 0: The baseline

- [ ] **Step 1:** `uv run harness tei generate --all --root jesup/bogoras-chukchi` and the same for `jesup/bogoras-materials`, at once.
- [ ] **Step 2:** `find jesup/*/tei -name '*.xml' | sort | xargs sha256sum > "$SCRATCH/tei-before.sha256"`, where `$SCRATCH` is the session's scratch folder, and note the line count. Every later comparison uses this file.

### Task 1: The stage table

**Files:** Modify `docs/pipeline.md`, `docs/apparatus.md:4`, `.claude/skills/take-on-a-volume/SKILL.md`.

- [ ] **Step 1:** Put the spec's nine-row table at the head of `docs/pipeline.md` word for word, then its three paragraphs: "6 and 7 go round", "Training a model is beside the stages", "Between stages". Say in one line that the table is the process as it should be, and link the design for what is not built.
- [ ] **Step 2:** Delete the opening's second paragraph (the order of leaves, zones, lines), which the table now says. Keep the sentence on a text whose PDFs carry their own OCR.
- [ ] **Step 3:** Regroup what the file says under `### N. Name` headings matching the table. Move text; do not rewrite it.

| now | goes under |
|---|---|
| 1 Zoning | 4 Zones |
| 2 Lines + recognition | 3 Lines |
| 3 Generation | 8 The page |
| 4 Rulings and patches, 5 Annotation | 7 Decisions |
| 6 Translation | 9 English |
| 7 Compilation | "Beside the stages" |
| nothing | 1 → `docs/rasters.md`; 2 → `/read-leaves`; 5 → `/rebuild-groundtruth`; 6 → `docs/text.md`: a line each |

- [ ] **Step 4:** Mend the stage numbers that moved: inside the file ("stage 4", "stage 5", "this stage") and `docs/apparatus.md:4` (stage 3 becomes 8). Find others with `command grep -rn "pipeline.md" --include='*.md' --include='*.py' .`
- [ ] **Step 5:** In the skill, keep its table (it says how, and why there) and add the stage number to each row. Link the pipeline table where it says what a stage takes for granted.
- [ ] **Step 6:** Run `uv run pytest harness/tests/test_doc_refs.py harness/tests/test_doc_budget.py -q`. Expected: pass.
- [ ] **Step 7:** Commit: `docs: the stage table at the head of the pipeline`.

### Task 2: The marks the *Materials*' scheme lacks

**Files:** Modify `jesup/bogoras-materials/config/handle.json`, `docs/multitext.md` ("The lexicon key"). Test `harness/tests/test_handle_table.py`.

- [ ] **Step 1: Write the failing test.** Add `"ја́нр̌а-ка́lат"`, `"э́ј̌ӈы"`, `"ӄа́јӯ"` and `"Јӓӄа̄́к"` to `MATERIALS_FORMS`, and:

```python
UNNAMEABLE = {"l’Académie", "St.-Pétersbourg", "энэӈ/аӈаӈ", "э́тэl/а́таl",
              "јӓӄа-(ј)ак", "Ѡктября", "м҃ц"}

def test_the_materials_forms_with_no_key_are_these_and_no_others():
    assert set(lookup.index(MATERIALS)["unkeyable"]) == {nfd(f) for f in UNNAMEABLE}
```

- [ ] **Step 2:** Run it. Expected: FAIL, 33 forms against 7, and "no handle marker for U+030C".
- [ ] **Step 3:** Add `"\u030c": "+"` and `"\u0304": "*"` to `tokens`, the two mark tokens this scheme has not used. No existing key changes.
- [ ] **Step 4:** Run `uv run pytest harness/tests/test_handle_table.py harness/tests/test_lookup_materials.py -q`. Expected: pass.
- [ ] **Step 5:** In `docs/multitext.md`, name the two marks and list the seven that stay without a key, with *The Chukchee*'s three (`kin-ĭ-g’un`, `nulĭ-u’-yûk`, `□ña`).
- [ ] **Step 6:** Commit: `keys: the caron and the macron in the Materials' scheme`.

### Task 3: A form's key, and the form a key names

**Files:** Create `harness/names.py`, `harness/tests/test_names.py`.

**Interfaces:**
- Consumes: `marks.handle_table`, `marks.handle_key`, `marks.stemmer`, `text.book`, `detectors.EDGE_PUNCT`, `layout.stem_for`.
- Produces:

```python
class Unnamed(ValueError): ...                       # why a name reaches no word
def ordinary(text: str, root: Path) -> bool
def key_of(form: str, root: Path) -> str             # "" where no key can spell it
def keyed(text: str, root: Path) -> str              # prose, each notation word as {key}
def on_line(root: Path, ref: str, line: str, name: str, printed: bool = False) -> str
def anywhere(root: Path, name: str) -> str
```

**Rules**
- `ordinary` is false where any character is, after NFD, a non-ASCII member of a workspace book's key table, or any other non-ASCII letter or mark. The exceptions are the plain Russian alphabet (`абвгдежзиклмнопрстуфхцчшщъыьэюяіѣѳѵ` and capitals) and a mark on a base that `orthographic_bases` names (`й`, `ö`, `ü`, `ï`). Punctuation is ordinary.
- `key_of` is `handle_key` where that succeeds, else the form itself if it is ordinary, else `""`.
- A name matches a word if it is that word's `key_of`, or, for a name in ordinary letters that are not ASCII (plain Russian), the word itself. In the *Materials* an ASCII name is therefore always a key.
- What can be named on a line: each word without its edge punctuation, with and without an edge hyphen; its stem, where an ending is cut off; any run of its hyphenated parts; any run of words, going on to the next line where the form does. `line` is a line `@ID`, or `fig:` and a caption's zone.
- `printed=True` compares a corrected word's `sic`.
- `anywhere` also accepts one letter of the notation by itself (`{n~}`).
- The whole-book word set is kept on the `Book` object, so it is built once and goes when the text changes.

- [ ] **Step 1: Write the failing tests**, building small books with `stores` and `lines_at` from `test_generate`:

```python
def test_a_word_is_named_by_its_line_and_key(book):          # "They came to Uweˊlen in spring."
    assert on_line(book, "1-048", LINE, "Uwe'len") == nfd("Uweˊlen")

def test_a_key_not_on_the_line_is_refused(book):
    with pytest.raises(Unnamed, match="not on"):
        on_line(book, "1-048", OTHER_LINE, "Uwe'len")

@pytest.mark.parametrize("line, name, form", [
    ("the suffix -ñaˊut means", "-n~a'ut", "-ñaˊut"),
    ("they shout Ho! at dogs", "Ho", "Ho"),
    ("a bear came", "bear", "bear"),
    ("near Nat-ᴇnmɪtaˊhɪn there", "e_nmi_ta'hi_n", "ᴇnmɪtaˊhɪn"),
    ("my “Chukchee Materials,” p. 3", "Chukchee Materials", "Chukchee Materials"),
    ("Kereˊtkun’s net", "Kere'tkun", "Kereˊtkun")])
def test_any_word_part_or_run_can_be_named(tmp_path, line, name, form): ...

def test_a_capital_and_a_small_letter_are_two_names(book): ...      # Keˊlet, keˊlet
def test_a_word_the_book_spells_two_ways_has_a_key_for_each():      # live book, read only
    for form in ("Čeˊwɪn", "Čeˊwin"):
        assert anywhere(CHUKCHEE, key_of(nfd(form), CHUKCHEE)) == nfd(form)

def test_a_word_is_named_as_corrected_and_a_misprint_as_printed(book): ...
def test_plain_russian_is_its_own_name():
    assert anywhere(MATERIALS, "медвѣдь") == "медвѣдь"

@pytest.mark.parametrize("word, is_ordinary", [("Nordenskiöld", True), ("Чукотскій", True),
    ("don’t", True), ("Kuluˊči", False), ("Kuvár", False), ("кэlílђу", False)])
def test_what_counts_as_notation(word, is_ordinary): ...

def test_an_unreviewed_page_gives_keys_here_and_none_to_a_page_reader(tmp_path):
    ...  # published in llm/ocr: anywhere() finds it; lookup.index()["by_key"] does not

@pytest.mark.parametrize("root", [CHUKCHEE, MATERIALS])
def test_no_two_words_of_a_book_share_a_name(root): ...
@pytest.mark.parametrize("root", [CHUKCHEE, MATERIALS])
def test_every_override_and_occurrence_row_can_be_named_on_its_line(root): ...
```

- [ ] **Step 2:** Run `uv run pytest harness/tests/test_names.py -q`. Expected: FAIL, no module `harness.names`.
- [ ] **Step 3:** Write the five functions. Two different forms on one line that a name fits equally raise `Unnamed`, showing both.
- [ ] **Step 4:** Run again. Expected: pass. If a sweep over a live book fails, list the rows and find out why; do not except them.
- [ ] **Step 5:** Commit: `names: a book form by page, line and key`.

### Task 4: Keys in prose, and typed notation refused

**Files:** Modify `harness/names.py`, `harness/tests/test_names.py`.

**Interfaces:**
- Consumes: Task 3.
- Produces:

```python
@dataclass(frozen=True)
class Expansion:
    text: str
    named: list[tuple[str, str]]     # (as written, form)
    unprinted: list[str]             # what {=…} let through, for the coordinator
    refused: list[str]               # non-empty: the caller writes nothing

def expand(text: str, root: Path, allowed: Collection[str] = (),
           markers: bool = False) -> Expansion
```

`allowed` is the notation words already stored in the thing being changed. `markers=True` lets the translation's `{{printed|English}}` stand, with names inside it.

- [ ] **Step 1: Write the failing tests.** Each refusal must say what to write instead:

```python
OK = [("the word {Kulu'c^i} here", "the word Kuluˊči here"),
      ("{Kere'tkun}’s net", "Kereˊtkun’s net"),
      ("{Kere'tkun}'s net", "Kereˊtkun's net"),
      ("by {=Bergström}", "by Bergström"),
      ("the letter {n~}", "the letter ñ"),
      ("«Чукотскій» and Nordenskiöld", "«Чукотскій» and Nordenskiöld")]
REFUSED = [("the word Kuluˊči", "{Kulu'c^i}"),        # typed, and the book has it
           ("the word Kulu'c^i", "braces"),            # a bare key
           ("the word {Kulu'x^i}", "no word"),         # not in the book
           ("the word {?Kulu'c^i}", "reading"),        # a page reader's marker
           ("by {=Kulŭči}", "{Kulu'c^i}"),             # differs from a book word by marks alone
           ("a { stray", "brace")]

def test_another_books_form():
    assert expand("the {chukchi:Ta'n*n~i_n} lad", MATERIALS).text == nfd("the Taˊn˙ñɪn lad")
def test_a_case_ending_stays_outside_the_braces(): ...       # {Ajn_1an.va't}’омъ
def test_a_printed_word_with_no_key_may_be_typed_exactly(): ...   # l’Académie yes, l’Académié no
def test_notation_already_stored_there_may_stand(): ...      # allowed=
def test_an_entity_marker_may_hold_names(): ...              # {{{key}|{chukchi:key}}}, markers=True
def test_nothing_is_half_expanded(): ...                     # one refusal: .text is the input
def test_keyed_prose_comes_back_the_same():                  # 200 live lines from each book
    assert expand(keyed(line, root), root).text == line
```

- [ ] **Step 2:** Run. Expected: FAIL, `expand` not defined.
- [ ] **Step 3:** Write `expand`. Match the innermost braces only. The book prefix is tried against the workspace's stems, longest first, before the name is read as a key, since `:` is also a mark. "Differs by marks alone" is `lookup.bare` equal for Latin words and `marks.reduction` equal for Cyrillic. A bare key is a word matching `proposal_check._KEY_MARK` that `anywhere` finds.
- [ ] **Step 4:** Run. Expected: pass.
- [ ] **Step 5:** Commit: `names: {key} in prose, and typed notation refused`.

### Task 5: The key beside every listed form

**Files:** Modify `harness/rulings.py`, `harness/detectors.py`, `harness/context.py`, `harness/counterpart.py`, `harness/cli/_lexicon.py`, `_entity.py`, `_tei.py`, `_text.py`, `_translation.py`, `harness/VERBS.md`. Tests: `test_names.py`, `test_tier1_index_cost.py`, `test_lexicon_tokens.py`.

**Interfaces:** Consumes `names.key_of`, `names.keyed`. Produces a `key` column, `""` where a form has none, in these listings:

| command | also |
|---|---|
| `lexicon pending`, `--glosses` | each occurrence's `text`, and the row's `note`, through `keyed` |
| `lexicon native`, `lexicon conflicts`, `lexicon counterpart` | `counterpart` gets `counterpart_key`, `chukchi:` in front |
| `tei context`, `tei compounds`, `tei rulings` (its rows that name a form) | |
| `entity occurrences`, `entity show` (aliases) | |
| `text show --words` | |
| `translation units` | `text` and `mentions` through `keyed`; `native` as `form {key}` pairs |

`lexicon lookup` is a page reader's and stays as it is, still declining to choose between two spellings.

- [ ] **Step 1: Write the failing test**, one case a command through the CLI on a small book: every row with a form has a `key`, and `anywhere(root, key)` gives the form back. Add one that a `pending` context line, copied out and passed to `expand`, gives the printed line.
- [ ] **Step 2:** Run. Expected: FAIL, no `key` column.
- [ ] **Step 3:** Add the columns. `context._with_keys` becomes `key_of` a row, so its index and the `idx` argument passed down to it go. Change the tests that hold the old rule (an empty key where the book spells a word two ways) to the new one: each spelling has its key.
- [ ] **Step 4:** Check that `generate`, `validate` and the translation digests still read the plain form: only what is printed is keyed. Run `uv run pytest harness/tests/test_names.py harness/tests/test_tier1_index_cost.py harness/tests/test_lexicon_tokens.py harness/tests/test_translation.py harness/tests/test_cli_surface.py -q`. Expected: pass.
- [ ] **Step 5:** Commit: `keys: printed beside every form a command lists`.

### Task 6: Language and gloss batches

**Files:** Modify `harness/rulings.py` (`merge_language_batches`, `_batch_lang_rows`, `audit`), `.claude/agents/lang-reader.md`, `.claude/agents/gloss-reader.md`, `harness/VERBS.md`. Tests: `test_language_rulings.py`, `test_gloss_gate.py`.

**Interfaces:** Consumes `on_line`, `anywhere`, `expand`. Produces `_named_tables(root, path) -> tuple[list[str], list[str]]`: a batch file's tables with every name turned into its form, and the errors. The merge and `audit` both read a batch through it.

- `form` and `word` cells: a name. With `page` and `line` in the row, `on_line`; otherwise `anywhere`.
- `gloss`, `gloss-note`, `note`: `expand`, before the checks that a quote or a gloss is the book's words. `allowed` is the notation in the stored row's note, which a gloss row may cut down but must keep the quotes of.

- [ ] **Step 1: Write the failing tests**: a batch in keys merges to the same rows, byte for byte, as the same batch in forms does today; a key not on the override's line refuses the batch; a typed form refuses it and the error gives the key; a quote copied from `pending` with keys in it passes; a suffix and a dog call can be ruled; one bad row and nothing is written.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Write `_named_tables` and use it in both places. Existing tests that write forms into batches change to keys.
- [ ] **Step 4:** In both contracts, "The form exactly as `pending` printed it" becomes "the `key` as `pending` printed it, never the form", with the example tables in keys; "a Tier-1 form inside a cell" becomes `{key}`; a form whose `key` is blank goes in the report and gets no row.
- [ ] **Step 5:** Run `uv run pytest harness/tests/test_language_rulings.py harness/tests/test_gloss_gate.py harness/tests/test_tier1_scope.py harness/tests/test_doc_refs.py -q`. Expected: pass.
- [ ] **Step 6:** Commit: `languages and glosses: batches name forms by key`.

### Task 7: Single forms, and files edited by hand

**Files:** Modify `harness/cli/_entity.py`, `_lexicon.py`, `_annotation.py`, `_tei.py`, `_text.py`, `harness/editorial.py`, `harness/VERBS.md`, `.claude/skills/curate-entities/SKILL.md`, `docs/edition.md`. Tests: `test_entities.py`, `test_lexicon_writers.py`, `test_inline_notes.py`, `test_errata.py`, `test_names.py`.

**Flags.** These go through `names`; a refusal is a usage error, exit 2:

| command | value | by |
|---|---|---|
| `entity new` | `--canonical`, `--alias` | `expand` |
| `entity alias` | FORM, `--note` | `expand`, in place of `lookup.expand` |
| `entity rename` | `--canonical` | `expand` |
| `lexicon new`, `show`, `ratify`, `link` | FORM, `--see`; OTHER in the other book | `anywhere` |
| `translation note` | `--after`, `--note` | `expand`; `allowed` is the unit's own English |
| `tei erratum` | `--printed` | `on_line(printed=True)`, or `expand` without `--line` |
| `tei erratum`, `transpose`, `seam`; `annotation new` | `--corrected`, `--note`, title | `expand` |

**Files.** Articles, annotations, lexicon notes, and the ruling tables no command writes (`occurrences.md`, `compounds.md`, `hyphens.md`, `notes.md`, `blocks.md`) are edited in place. For these:

`harness text expand FILE [FILE ...] [--commit]` turns the names in a file into forms and lists each with its line. Exit 1 if anything is refused, and that file is then not written. A `.json` file is a usage error.

It cannot tell a form it wrote earlier from one a model typed. So in these files a form typed outright passes **if some book of the workspace prints exactly that**, or if it is in the file's last commit; anything else is refused. A garbled form is caught; a correctly typed one is not.

- [ ] **Step 1: Write the failing tests**: each row of the table, one accepted and one refused; `entity alias` now takes both spellings of a word the book spells two ways, each by its key; `text expand` over an article: names turned into forms, a second run changes nothing, a garbled form refused with its line, a form from the last commit left alone, a refused file untouched.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Write them. `Expansion.unprinted` is printed by every one, as its own list.
- [ ] **Step 4:** Run `text expand` without `--commit` over `jesup/edition/entities/*/*.md` and the annotations. Expected: nothing refused, nothing changed.
- [ ] **Step 5:** `curate-entities`: "never a lexicon handle key" becomes `{key}` for a form a book prints, `{=…}` for one no book prints, then `text expand FILE --commit` after editing a file. The same in `docs/edition.md` and in the `--alias` help.
- [ ] **Step 6:** Run the five test files and `test_cli_surface.py`. Expected: pass.
- [ ] **Step 7:** Commit: `names: entities, notes and errata by key; text expand`.

### Task 8: Translations

**Files:** Modify `harness/translation.py`, `harness/cli/_translation.py`, `harness/VERBS.md`, `.claude/agents/translator.md`, `.claude/skills/translate-materials/SKILL.md`, `docs/multitext.md`, `.gitignore`. Test: `test_translation.py`.

**Interfaces:** Consumes `expand(…, markers=True)`. Produces `translation.put(root, ref, commit=False) -> dict` with `ref`, `units`, `named`, `unprinted`, `errors`, `committed`; and `check(root, ref, …, data: dict | None = None)`, which checks `data` instead of the stored file.

A translator writes a draft at `review/PP-NNN/translation.json`, in today's shape with names in place of forms. `harness translation put PP-NNN [...] [--commit]` expands each unit's `en` and `note.text`, folds to NFD, runs `check` on the result and installs it, then removes the draft, as `tei patch` does. `allowed` is the notation the stored unit with the same `src` already has, so a correction can start from the stored English.

- [ ] **Step 1: Write the failing tests**: a draft in keys installs with the forms in place and passes `check`; `{chukchi:Ta'n*n~i_n}` installs as `Taˊn˙ñɪn`; `{{{key}|English}}` installs as a marker on the printed words; a typed form is refused with its key and the store is untouched; a form already in the stored unit may stay; a draft that fails `check` is not installed; without `--commit` nothing changes.
- [ ] **Step 2:** Run. Expected: FAIL, no command `put`.
- [ ] **Step 3:** Write `put`, and give `check` its `data` argument. Ignore the drafts in `.gitignore`.
- [ ] **Step 4:** In the contract: the draft's path; "Native forms pass through exactly as printed" becomes "copy the `{key}` the unit's text has"; the case-ending rule keeps the braces up to `’`; `Taˊn˙ñɪn` and `Taˊn˙ñɪt` become `{chukchi:…}`; the `corpus normalize` step goes; `put` without `--commit` is the translator's gate and `--commit` its install; "marks only" works on a copy of the stored file as the draft.
- [ ] **Step 5:** Run `uv run pytest harness/tests/test_translation.py harness/tests/test_inline_notes.py harness/tests/test_doc_refs.py harness/tests/test_cli_surface.py -q`. Expected: pass.
- [ ] **Step 6:** Commit: `translation: drafts name forms by key; translation put`.

### Task 9: Reading a page

**Files:** Modify `harness/lookup.py` (`expand`), `harness/proposal_check.py` (`_expanded`, `_keyed_by_hand`, `_handle_issues`, `replace_in_field`, `fix`), `harness/review.py` (two `typed_html`), `harness/leaves.py`, `tools/rekey_handles.py`, `.claude/agents/groundtruth-reader.md`, `materials-reader.md`, `leaf-reader.md`, `.claude/skills/read-captions/SKILL.md`, `keying_spec.md` §2.15 with its copy in `groundtruth-reader.md`, `harness/VERBS.md`. Tests: `test_lookup.py`, `test_lookup_materials.py`, `test_named_key.py`, `test_verbs_and_codepoints.py`, `test_leaves.py`.

**Rules**
- `{key}` is as now: ground truth only, may raise a capital, declines between two spellings.
- `{?key}` is decoded with `marks.form_from_key`. It is how a new word is written, and either spelling of a word the book sets two ways.
- `{=…}` holds characters as printed, for a slip no key can spell (`Kuvár`). Refused where a key could spell it.
- `text` and `native` take all three. `as_typed` keeps the line as written. **Only `{key}` is a claim that the book supplied the form**, so only it is badged in the review page and counts in `_keyed_by_hand`; `{?…}` counts as the reader's own.
- Notation typed outright in `text` or `native` is refused by `proposal set`, `proposal replace` and `proposal fix`. `fix` refuses a line with typed notation and no `as_typed`, except on a page that already has a `decision.json`: those were read before this rule. `check` says nothing about typed notation, so stored proposals are not re-judged.
- `proposal replace` on a line with `as_typed` edits that and expands it again, so the record stays true.
- `note` in a proposal is a reader's note to the editor about shapes on the page. It is left as it is.
- A caption a leaf reader reports goes through the same expansion where `leaves` folds its lines.

- [ ] **Step 1: Write the failing tests:**

```python
def test_a_new_word_is_spelled_in_the_key_alphabet(page):
    set_field(page, "0", "text", "at {?Zu'n~i_k} they", root)
    assert text_of(page, "0") == nfd("at Zuˊñɪk they")

def test_a_new_word_is_not_badged_as_the_books(page): ...
def test_a_new_word_close_to_a_known_one_is_flagged(page): ...  # check: advisory, names the key
def test_a_new_word_the_book_already_has_is_flagged(page): ...  # check: "write {Kulu'c^i}"
def test_a_contested_word_can_be_spelled_either_way(page): ...  # {?C^e'wi_n}, no refusal
def test_typed_notation_is_refused_and_nothing_is_written(page): ...    # set, replace, fix
def test_a_slip_no_key_can_spell(page): ...                     # {=Kuvár} yes, {=Kuluˊči} no
def test_replace_keeps_the_record_true(page): ...
def test_fix_twice_is_fix_once(page): ...
def test_a_stored_proposal_with_typed_forms_still_checks(page): ...
```

"Close" is the same `marks.fold` bucket for *The Chukchee* and `standing_of(...)["near"]` for the *Materials*, whose table declares the confusions.

- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Write them.
- [ ] **Step 4:** Update the contracts. In all three readers: a known word `{key}`, a new one `{?key}`, a slip `{=…}`, never the character. The mark table of §2.15 is what a reader spells from; add `{?…}` and `{=…}` there and copy it into `groundtruth-reader.md` (`test_transclusion.py`). `materials-reader.md` needs the *Materials*' own token table, which it does not have now: add it, with a test that it matches `config/handle.json`. Replace every worked example that types a form.
- [ ] **Step 5:** Run the reader guards on a command with each marker (`test_reader_guards.py`): `{?` and `{=` must pass as `{` does now. If one refuses, change what the contract tells the reader to run, not the guard, and tell the editor.
- [ ] **Step 6:** Run the task's test files with `test_transclusion.py`, `test_reader_guards.py`, `test_cli_surface.py`. Expected: pass.
- [ ] **Step 7:** Commit: `reading: a new word is spelled in keys, never typed`.

### Task 10: Proof

- [ ] **Step 1:** Generate both books again and compare: `sha256sum --quiet -c "$SCRATCH/tei-before.sha256"`, and the same line count. Expected: no output.
- [ ] **Step 2:** `git diff --stat c5994385 -- jesup/rulings jesup/edition 'jesup/*/rulings' 'jesup/*/edition' 'jesup/*/gt'`. Expected: empty.
- [ ] **Step 3:** Run the full Python suite, split into parts at once, and the 21 browser tests, then `uv run ruff check harness tools`. Expected: all pass.
- [ ] **Step 4: One small trial with a weaker model** (haiku): 20 language rows from one `lexicon pending` batch, copied to scratch, checked with `lexicon propose` and **never** `--commit`. Count refusals and what they were. A refusal the message did not let it mend is a fault in the message.
- [ ] **Step 5:** `docs/decisions.md` gets one entry: why a model never types a form, what still gets through (a wrong word spelled perfectly; a correct form typed in a file edited in place), and the trial's count. Mark steps 1 and 2 built in the design. Commit: `docs: keys, and what they do not catch`.

## Left to the later plans

- A command that writes `occurrences.md`, `compounds.md` and the other hand-edited tables. Step 3's one way in replaces all of them; until then `text expand` checks them.
- Storing keys rather than forms. What is stored and shown stays the form.
