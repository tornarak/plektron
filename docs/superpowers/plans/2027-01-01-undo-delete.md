# Undo and Delete Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The editor can take back the last save to the rulings database, and delete any issue or reply, from the reading view and the command line.

**Architecture:** `rulings_db.one_save` makes each action one Dolt commit and records any file it also wrote. A new `harness/undo.py` describes the newest save and takes it back: a hard reset where it is unpushed, `dolt_revert` where it is pushed. `issues.remove` deletes as an ordinary new save.

**Tech Stack:** Python 3.14, Dolt 2.9.1 through `rulings_db._dolt`/`_sql`, click, FastAPI, Jinja, plain JS, pytest.

**Spec:** `docs/superpowers/specs/2027-01-01-undo-delete-design.md`

## Global Constraints

- Run Python as `uv run …`. Tests write only under `tmp_path`, never to the live database.
- Commands report by default and write with `--commit`. Exit 0 clean / 1 refused / 2 usage.
- Undo and delete are the editor's alone: neither takes `--by`, and both commit as `ed`.
- Nothing of either is in the static build.
- Every new action is in `harness/VERBS.md` (`test_cli_surface.py` fails otherwise).
- Work on a branch, `undo-delete`. Stage files by name. Commit messages end with the session's attribution line.

Tried on a throwaway database, 2027-01-01: `dolt_reset('--soft', X)` then `dolt_commit` squashes; `dolt_reset('--hard', X)` drops; `dolt_revert(H, '--author', …)` restores rows under the author given, with the message `Revert "…"`.

## Review Focus

1. An agent commits between the two halves of the editor's accept: its commit must not be squashed or dropped (Task 1).
2. A save arrives between the preview and the yes: refused, nothing lost (Task 2).
3. Undo pressed again after undoing a pushed save: goes further back, never undoes the undo (Task 2).
4. A reply is deleted from the middle, then another is added: no key collision (Task 3).
5. Undo in one book's reading view when the newest save is in another book: the other book is named, and its pages are the ones built (Tasks 2 and 4).

---

### Task 1: One action, one save

**Files:**
- Modify: `harness/rulings_db.py` (beside `_commit`), `harness/issues.py` (`accept`, `accept_each`, `FIXES` functions), `harness/doubts.py` (`answer`, `rule`, and the writers near lines 235 and 260), `harness/entity_edit.py:230`, `harness/cli/_entity.py:539`
- Test: `harness/tests/test_one_save.py`

**Interfaces:**
- Produces: `rulings_db.one_save(root: Path) -> ContextManager[Save]`; `Save.wrote(path: Path) -> None`, which records a tracked file the action changed; `rulings_db.FILES = "files: "`, the prefix of the message's last line, followed by the paths relative to the workspace, joined by `, `.

Rules for `one_save`:
- Nested calls join the outermost. It does **not** hold `_alone` while the body runs, since accepting builds pages.
- It notes the hash of each commit this action makes. On leaving, under `_alone`, it squashes them only if they are exactly the newest N commits; otherwise it leaves them as they are.
- The squashed commit takes the last commit's message and author. One commit with no file is left alone. Where a file was written, the message gets the `FILES` line: of the squashed commit, or, where they could not be squashed, of the action's last commit if it is still HEAD. If it is not, a commit of no rows (`--allow-empty`) carries the line, so that undo still stops there.
- If the body raises, what was committed stays, squashed by the same rule, and the exception goes on.
- After a rewrite it calls `_reread`, and the issues cache (`issues._KEPT`) must not serve the old token.

`Save.wrote` is called by: `_misreading`, `_english`, `_layout`, and the spelling branch of `_link`; `doubts.answer` and whatever else writes a line and a ruling together; both callers of `db.renamed`. `accept_each` is one save for all that were ticked.

- [ ] **Step 1: Write the failing tests**, using the `book` fixture and `filed` from `test_issues.py`, and a helper `log(root)` giving `(committer, message)` newest first:

```python
def test_accepting_a_misprint_is_one_save(book):
    filed(book, "teh", reads="the", kind="misprint")
    n = len(log(book))
    I.accept(book, 1, "ed")
    assert len(log(book)) == n + 1
    assert log(book)[0] == ("ed", "chukchi issue 1: fixed")
    assert db.stored(book, "misprint") and I.get(book, 1)["state"] == "fixed"

def test_a_fix_in_a_file_says_so(book):
    filed(book, "teh", reads="the", kind="misreading")
    I.accept(book, 1, "ed")
    assert log(book)[0][1].splitlines()[-1].startswith(db.FILES)

def test_another_makers_save_in_between_is_left_alone(book, monkeypatch):
    filed(book, "teh", reads="the", kind="misprint")
    build = I._build
    def meanwhile(root, refs):
        I.file(root, "page", "1-021", "odd", M)
        return build(root, refs)
    monkeypatch.setattr(I, "_build", meanwhile)
    I.accept(book, 1, "ed")
    assert [w for w, _ in log(book)[:3]] == ["ed", M, "ed"]
    assert I.get(book, 2)["by"] == M

def test_several_accepted_together_are_one_save(book): ...   # two misprints, accept_each: n + 1
def test_a_spelling_ruled_as_printed_over_a_misprint_is_one_save(book): ...  # doubts.rule(meant=True) after a misprint row: n + 1
def test_what_was_written_before_a_failure_is_kept(book): ...  # body writes one reply, then raises: reply stands, error propagates
```

The three with `...` assert exactly what their comment says.

- [ ] **Step 2:** `uv run pytest harness/tests/test_one_save.py -q`. Expected: failures on commit counts and on `db.FILES`.
- [ ] **Step 3:** Implement `one_save` and wrap the actions named above.
- [ ] **Step 4:** `uv run pytest harness/tests/test_one_save.py harness/tests/test_issues.py harness/tests/test_rulings_db.py harness/tests/test_ruling_edit.py -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `One action of the editor's is one save`.

### Task 2: Undo, and `ruling undo`

**Files:**
- Create: `harness/undo.py`
- Modify: `harness/cli/_ruling.py` (section "The database"), `harness/VERBS.md`
- Test: `harness/tests/test_undo.py`

**Interfaces:**
- Consumes: `rulings_db.FILES`, and the one-commit actions of Task 1.
- Produces:

```python
@dataclass(frozen=True)
class Last:
    commit: str              # the save's hash; "" where there is none to take back
    book: str                # its stem
    made: str
    what: str                # its message without the FILES line
    rows: list[dict]         # {table, did: added|changed|removed, was: str, now: str}
    pages: list[tuple[Path, str]]   # (the book's root, ref)
    pushed: bool
    refused: str             # why it cannot be undone, or ""

class UndoError(ValueError): ...
def last(root: Path) -> Last
def undo(root: Path, commit: str) -> dict   # {"undone", "book", "pages": [...], "pushed"}
```

Rules:
- `last` walks back from HEAD, skipping each commit whose message starts `undo HASH` and the HASH it names. The first other commit is the one.
- `refused` is set where its author is not `ed` ("the newest save is WHO's"), it has two parents, its message has a `FILES` line (name the files, and say the reading, zone, English or entry screen is where it is put right), or it is upkeep: `tables`, `rulings_db._CHANGED`, a column, the filling of `seen`.
- `pushed` is whether the commit is in `origin/main` as last fetched; with no remote branch, it is not.
- `rows` come from `dolt_diff_<table>` for every table in `rulings_db.TABLES` and `issues.TABLES` at that commit. Native forms print as their keys, as `ruling list` prints them.
- `pages`: a row keyed by a place reaches `issues._beside` of its page; one keyed by a form, the pages `search.standing` finds, as `issues._language` does. An issue or reply row reaches none.
- `undo` holds `_alone`, calls `last` again and raises `UndoError` if `commit` is not what it finds or it is refused. Unpushed: `reset --hard` to its parent. Pushed: `dolt_revert`, then amend the message to `undo HASH: WHAT`; on a conflict, abort and raise. Then `_reread`, and build the pages once the lock is let go.

`harness ruling undo [--commit]` prints `Last`; with `--commit` it undoes what it has just printed. Where `pushed`, it says: `this was pushed: the old text stays in the public history`. Exit 1 where refused or there is nothing.

- [ ] **Step 1: Write the failing tests**:

```python
def test_an_unpushed_save_leaves_the_history(book):
    before = head(book)
    filed(book, "teh", "a slip")
    U.undo(book, U.last(book).commit)
    assert head(book) == before and I.load(book) == []

def test_undoing_an_accepted_misprint_takes_back_all_of_it(book):
    was = page(book)
    filed(book, "teh", reads="the", kind="misprint"); I.accept(book, 1, "ed")
    assert U.undo(book, U.last(book).commit)["pages"] == ["1-021"]
    assert page(book) == was and I.get(book, 1)["state"] == "open"
    assert db.stored(book, "misprint") == []

def test_a_save_since_the_preview_refuses(book):
    filed(book, "teh", "a slip"); seen = U.last(book).commit
    I.reply(book, 1, "more", "ed")
    with pytest.raises(U.UndoError): U.undo(book, seen)
    assert len(I.get(book, 1)["notes"]) == 1

def test_pushed_saves_are_undone_one_after_another(book, remote):   # remote: a bare git repo as origin, then db.push
    filed(book, "teh", "first"); filed(book, "dog", "second"); db.push(book)
    U.undo(book, U.last(book).commit); U.undo(book, U.last(book).commit)
    assert I.load(book) == [] and db._apart(db.home(book)) == (2, 0)
```

Also: an agent's newest save is refused and named; a misreading's fix is refused and its file named; a save in a second book of the workspace is reported under that book's stem and its page is the one built; `ruling undo` without `--commit` changes nothing and exits 0. `remote` follows the push tests already in `test_rulings_db.py`.

- [ ] **Step 2:** `uv run pytest harness/tests/test_undo.py -q`. Expected: import error.
- [ ] **Step 3:** Implement `harness/undo.py`, the command and its VERBS entry.
- [ ] **Step 4:** `uv run pytest harness/tests/test_undo.py harness/tests/test_cli_surface.py -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `ruling undo takes back the last save`.

### Task 3: `issue delete`

**Files:**
- Modify: `harness/issues.py` (beside `reply`; `file`'s numbering; `_noted`), `harness/cli/_issue.py`, `harness/VERBS.md`
- Test: `harness/tests/test_issues.py`, `harness/tests/test_agent_batch_issues.py`

**Interfaces:**
- Produces: `issues.remove(root: Path, id_: int, note: int | None = None, commit: bool = True) -> dict`, the issue as it was. Each entry of an issue's `notes` gains its `n`. Messages: `STEM issue N deleted`, `STEM issue N: reply K deleted`.

Rules:
- A new issue's number is one past the highest of those there and those a `STEM issue N deleted` message in `dolt_log` names.
- A new reply's `n` is one past the highest there.
- `issue delete ID [--reply N] [--commit]` prints the issue and the replies that go. It says that the text stays in the history, or, where `undo.last` is this issue's own save, that `ruling undo` would leave none. Deleting a dismissed issue says a later round may file it again; a fixed one, that its fix stays.

- [ ] **Step 1: Write the failing tests**:

```python
def test_a_deleted_issue_takes_its_replies_and_keeps_its_number(book):
    filed(book, "teh", "a"); I.reply(book, 1, "b", "ed")
    I.remove(book, 1)
    assert I.load(book) == []
    assert filed(book, "teh", "a")["id"] == 2

def test_a_reply_after_one_deleted_from_the_middle(book):
    filed(book, "teh", "a")
    for t in "xyz": I.reply(book, 1, t, "ed")
    I.remove(book, 1, note=2)
    I.reply(book, 1, "w", "ed")
    assert [(n["n"], n["text"]) for n in I.get(book, 1)["notes"]] == [(1, "x"), (3, "z"), (4, "w")]
```

Also: no such issue, or no such reply, raises `IssueError`; a fixed issue's `misprint` row outlives it; without `--commit` nothing changes; the issues guard refuses an agent `issue delete … --commit` and `ruling undo --commit`.

- [ ] **Step 2:** `uv run pytest harness/tests/test_issues.py harness/tests/test_agent_batch_issues.py -q`. Expected: the new tests fail, except any guard test that holds already.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run step 2's command with `harness/tests/test_cli_surface.py harness/tests/test_issue_rounds.py` added. Expected: all pass.
- [ ] **Step 5:** Commit: `issue delete takes out an issue or one reply`.

### Task 4: Both in the reading view

**Files:**
- Modify: `harness/web/issues.py`, `harness/web/templates/edition/{_issue,_issues,issues}.html`, `harness/web/static/js/issues.js`, `harness/web/static/css/issues.css`, `docs/edition.md` ("Issues")
- Create: `harness/web/templates/edition/_undo.html`
- Test: `harness/tests/test_issues_web.py`

**Interfaces:**
- Consumes: `undo.last`, `undo.undo`, `issues.remove`.
- Produces: `GET /partial/undo` (the preview, holding the hash in `data-commit`); `POST /undo` `{commit}`; `POST /issue/delete` `{id, note?}`. Both posts are `@fetched`, and answer 409 with the reason when refused.

What the editor sees:
- `undo last save…` at the top of the issues page and at the foot of a page's issue panel. With no issue open there the panel stays away, as now, and the issues page has the button.
- It opens a dialog: the book, the time, the rows that go and the pages to be built. Buttons `undo it` and `cancel`. Where refused, the reason and only `cancel`. Where pushed, the line from Task 2.
- After an undo the page reloads. After a 409 the dialog shows the reason and a fresh preview.
- `delete…` on each issue beside `reply…`, and a small `×` titled `delete this reply` on each reply. Each asks in the card's own form, with Task 3's warnings, before it posts. On the issues page the card is removed in place, so that no half-written answer is lost.

- [ ] **Step 1: Write the failing tests**: the preview names the book and holds the newest hash; a post with a stale hash is 409 and changes nothing; a post with the right one removes the issue; `/issue/delete` removes a reply by `note` and an issue without it; the issues page offers undo with no issue open, and the panel stays empty; the preview names the second book when the newest save is there. Extend the test that compares a static build with and without issues to assert that no built file contains `partial/undo` or `issue/delete`.
- [ ] **Step 2:** `uv run pytest harness/tests/test_issues_web.py -q`. Expected: the new tests fail.
- [ ] **Step 3:** Implement, and add a paragraph on both to `docs/edition.md`, "Issues".
- [ ] **Step 4:** Run step 2's command. Expected: all pass.
- [ ] **Step 5:** Look at it in a browser on a **copy** of a book with its own database: file, reply, delete the reply, accept a misprint, undo twice.
- [ ] **Step 6:** Full suite once, in the background: `uv run pytest -q`. Expected: no failure that is not on `main` already.
- [ ] **Step 7:** Commit: `Undo and delete in the reading view`. The editor restarts their own `edition serve`.
