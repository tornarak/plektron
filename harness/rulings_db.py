"""The rulings: one Dolt database for the workspace.

A ruling is one answer about a book, so the book is in every key. Each table has its own
columns (`TABLES`), and each row also says who made it (`by`), who has read it over
(`review`), and why (`note`). The design is
`docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`.

    a batch of rows -> the database (`rulings/`) -> every reader

**Everything goes through the `dolt` command, one caller at a time** (`_alone`): Dolt shuts
out a second process, so callers queue on a lock file. A batch is one transaction and one
Dolt commit under its maker's name, in whole or not at all.

**Every reader reads the database** (`stored`), in one query a run (`_copy`): the pages, the
word lists, the reading view. Where there is none they stop: a book built without its rulings
would look like a book with none.

**It is tracked by Dolt, in the git repository the code is in**: `push` puts it and its whole
history under a ref of its own (`refs/dolt/data`), which no branch shows, and `create` in a
clone fetches it from there. No git commit holds a ruling.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
from collections.abc import Iterable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from . import layout, look
from .kept import ONE_AT_A_TIME
from .picture_names import image_value
from .refs import ref_of_line
from .rulings import BOOKWIDE, DIR, UNREAD, Malformed, check_row, clash, seen_by, stands
from .while_held import WhileHeld

#: Who may make a row; one from before the database may be `unrecorded` (`rulings.MADE_BY`).
MAKER = re.compile(r"ed|model:[^\s:|]+")
#: The tables that keep a fingerprint of the text judged, taken when a row is written, so
#: that `ruling check` lists one whose text has changed since. A `band` keeps its own, which
#: whoever ruled it was shown (`ruling open --kind band`).
FINGERPRINTED = ("page_join", "line_swap", "note_runover")
#: The tables whose `seen` the harness fills in: those, and a link's, the entries its form
#: could mean when it was ruled (`rulings.seen_by`).
SEEN = (*FINGERPRINTED, "entity_link")
#: The one table that is a question and no ruling: nothing is built from it.
DOUBT = "doubt"
#: What no page file is built from: a picture and its text are put to a page as it is served
#: or bound (`picture_text`).
OFF_THE_PAGE = ("picture_text",)
#: The tables made since there were databases: one without gets each with its first row.
_SINCE = (DOUBT, "picture_text", "see_also")
#: The key columns that say where a row stands, not what.
_PLACES = ("line", "first", "second", "last", "page", "box", "src")


class DbError(ValueError):
    """What the database refused, or why it could not be asked."""


class Table(NamedTuple):
    key: tuple[str, ...]            # what the row judges, beside its book
    answer: tuple[str, ...]
    about: str                      # what its rows say, for whoever writes or reads one


TABLES = {
    "language": Table(("form",), ("lang",), """\
# Languages: one ruling per form

Which language each native form is in, wherever this book prints it. `lang` is a code from
`harness/langs.py` that the book's `project.json` lists; several, space-separated, for a word of each (the page says `mul`);
`und` where the book names no language for it; `mul` for a word used across the region's
languages and owned by none; `none` for a form that is not foreign at all. `note` quotes
what decided it."""),
    "dictionary": Table(("form",), ("word", "tags", "same_as", "gloss", "description",
                                    "remark"), """\
# Dictionary: what each form means

`word` is blank, or names the form this one is of, whose own `word` is blank: a spelling of
it, or where `tags` says so its `plural`, its `genitive` (`harness/tags.py`), which the page
then says for itself, with what the word means. `tags` stands alone where the book has no
such word. `gloss` of a tagged form is only what it means beyond that.
`same_as` names the same word in another book of the workspace, `chukchi:kɪˊtkaw`, whose
meaning there is then shown here and this one's there; its own cells hold what this book says.
`gloss` is what the page prints for the form, in the book's own words; `description` says
what the form is, in the row-writer's. A spelling with neither has its word's. `remark` is
a longer note in the editor's voice, shown on the word's card alone: blank for nearly every
word."""),
    "language_here": Table(("line", "form"), ("lang",), """\
# Languages: one ruling per place

A form ruled on one line apart from its row in `language`, or one only its places can be
ruled for. `line` is the line's `@ID` in `gt/ocr/`. Wins over the form's row and over an
entity alias's language."""),
    "compound": Table(("form",), ("part",), """\
# Compounds set half in English

`part` is the piece of a printed compound that is not native, a hyphen-joined prefix or
suffix; the page, the language rulings and the lexicon see the rest. `none` records a
compound read as wholly native, so it is not asked about again. Moves no rank."""),
    "entity_link": Table(("line", "form"), ("entity", "seen"), """\
# What one occurrence of an entity's form means

Where no rule may say: the alias is `auto: no`, several entries claim it, or the form stands
inside a longer native name. `form` is as the page sets it, on the line it starts on.
`entity` is the entry the occurrence names, or `none`. An entry links at the row's rank
(`#llm` proposed, `#gt` ratified); `none` leaves the word bare. A form inside a longer
native name takes `none` only. With `line` blank the row is for the whole book, and says of a
name no entry has that it needs none. A name its line prints twice is ruled for one of them as
`NAME#1` or `NAME#2`. `seen` is the entries the form could mean as ruled, `none` where no entry
had it: `ruling check` lists the row once another has."""),
    "misprint": Table(("line", "printed"), ("corrected",), """\
# The source's own errors, corrected

`printed` must stand once on its line, or in its caption (`fig:2-030/002`). The page keeps
the print in `<sic>` and sets the correction beside it in `<corr>` at the row's rank; the
reading view shows the correction with a lettered note giving the printed reading. Only the
editor corrects a native word, and only whole. A recognizer's misread is not a misprint:
it is a `gt/ocr/` correction."""),
    "line_swap": Table(("first", "second"), ("seen",), """\
# Lines the print sets the wrong way round

`first` is the line the print sets above, `second` the one below it, and the text reads
`second` then `first`. They must be consecutive lines of one block. `gt/ocr/` keeps the
print's order; the page keeps it too, each line in a `<seg>`, with a `<listTranspose>`
giving the reading order, and the reading view sets the lines in that order with a lettered
note giving the print's. `seen` is a fingerprint of the two lines as ruled."""),
    "band": Table(("first", "last"), ("kind", "seen"), """\
# What a MainZone-Other band is

The zone store's catch-all holds headings, tables, verse and quotations alike and declines
to tell them apart. A row here tells one band apart, by the `@ID` of its first and last
line: re-cut the band in `zones edit` and the row applies to nothing, and `harness ruling
open --kind band` lists the band again.

- **kind**: `quote` (`<quote>`), `paraphrase` (`<quote type="indirect">`, another author's
  matter in Bogoras's words, cited by a note), `p`, `title` (`<label type="title">`, the
  work's own title where its text begins), `heading` (`<label type="heading">`, outside the
  ToC), `attribution` (`<p rend="attribution">`, the line a text was told by). A table, a
  gloss list and verse have no kind: each is a structure patch (`ruling patch`).
- **seen**: the band's lines as ruled (`ruling open --kind band` prints it). Where the band has moved
  since, the row still applies and `ruling check` lists it under `moved`.
- **note**: what the ruling rests on — `scan:` where the page image was read, `text:` where
  the ground truth's words alone decided it.

**An element across a page is the same kind on both pages, and the turn ruled `continues`**
(the editor, 2026-12-24). Each page states its own half: the continuation's band is
`MainZone-Other` with its own row here (or its own patch), never `MainZone-Continued`, and
`page_join` says they are one element. Nothing infers a kind from the neighbouring page.
A page opening on a band ruled here as anything but `heading` or `title` has no label
witness for its turn, so `harness ruling open --kind page_join` lists it until the turn is ruled."""),
    "hyphen": Table(("word",), ("ruling",), """\
# Words a line end breaks

A word the print breaks at a line end that the corpus cannot account for: it sets neither
spelling away from a line end, or both. `close` and `keep` rule a hyphen standing at the
line end, which the scan cannot decide either; `join` rules a word broken with **no hyphen
printed at all**, which nothing on the line can tell from two words, and spells it whole,
its own hyphen included. The ruling is about the word, matched without regard to case, and
holds wherever it breaks: on a page, in a caption, at a page turn, and with an ending the
print attached (`Kereˊt-kun` for `Kereˊt-kun’s`). It is read before the corpus counts, and
before the refusal of any word in the native notation: that keeps a count from deciding a
hyphen inside a native form, and a row here is not a count."""),
    "page_join": Table(("page",), ("ruling", "seen"), """\
# What runs across a page turn

`page` is the one *after* the turn. `continues`: an element runs across it, and so does its
unit — mid-sentence, mid-entry; `resumes`: the element runs across and the page opens a new
unit of it — a list at its next item, a table at its next row, a quotation at a new
paragraph; `fresh`: nothing runs across. The generator writes `@part` on a paragraph and
links a quotation, list or table by `@next`. A turn the measured first-line indent
(`data/opens.json`) and the zone label agree on needs no row, and neither does one the label
alone calls `fresh`; `harness ruling open --kind page_join` lists the rest. A `MainZone-Other` element runs
across a turn only by this table: the same kind on both pages (`band`) and the turn ruled
`continues` here. `note` says what the page shows, since a ruling overrides the witnesses;
`seen` is a fingerprint of the line either side of the turn as ruled."""),
    "note_runover": Table(("line",), ("seen",), """\
# Notes running over from the page before

Foot-text with no marker at its head, ruled to be a note running over from the previous page
and not one whose marker the recognizer dropped. `line` is the note's first; `seen` is a
fingerprint of it as ruled."""),
    "as_printed": Table(("line", "form"), (), """\
# Odd spellings the book does print

`form` stands on `line` just so, however much it looks like a slip: a word the book spells
two ways, one quoted in another author's notation, or a word no dictionary has. With `line`
blank it is so in the whole book. No check asks about the form there: not the dictionary's,
nor any about its letters, marks or other spellings. It silences questions and nothing else,
and only once someone other than its writer has read the row over. `note` says how it is
known."""),
    "figure_number": Table(("page", "box"), ("number",), """\
# Figure numbers a caption cannot give

For a leaf the printer set his own way, where the rule that pairs a picture with its caption
goes wrong. `box` is a picture's zone in `gt/fig/`; a figure in several boxes has a row for
each. `number` is the figure's, or `none` for artwork the book numbers nowhere; several,
space-separated, for one box drawn round several figures. A plate's figures are numbered on
their own plate, whether or not the print says which is which. A number here replaces
whatever the rule gave it. `note` says what the rule saw."""),
    "reference_here": Table(("page", "cites"), ("means",), """\
# What one page's reference means

For a reference whose words alone point at the wrong thing or at nothing. `cites` is the
reference as `tei book` lists it: `Fig. 525`, `Plate II, Fig. 3`, `№ 82, note 4`; the row is
for every one of them on the page. `means` is the footnote a note reference names
(`note-1-276-4`: note 4 on scan 1-276), or `none` where it is to another work or to an item of
the text it stands in (`№ 2` for the second of its songs), and the page then marks no
reference there. `note` says how that is known. A number the print has wrong is
no row here: it is a `misprint`, and the link follows the correction."""),
    "editorial_note": Table(("page", "src", "after"), ("says",), """\
# The editor's short notes

Each set below the paragraph, note or cell it is about: `src` is the block's digest
(`translation.key`), `after` the words the note follows, of the block or of its English,
blank for its end. `says` is the note. The editor's own shows as `Ed.`, a model's as `Ed?`
until ratified. If the words go, the note stays at the block's end, and `ruling check` lists
it."""),
    "see_also": Table(("page", "src", "goes_to"), ("after",), """\
# Where else a paragraph's matter is told

A line below the paragraph, note or cell, that leads there: `* See The Chukchee, Chapter XXI,
section “Eskimo Wars”, p. 656`. `src` is the block's digest (`translation.key`), `after` the
words of it, or of its English, that say which paragraph, blank for its end. `goes_to` is a
section, by its book and its id in that book's Contents, `chukchi:chXXI.8`; or a page, by its
scan, `chukchi-3-120`: of any book of the workspace, this one too. The line's words are read
off that book when the page is drawn. It is for a place that explains what is told here, not
for every mention. `note` says why."""),
    "reference_pattern": Table(("kind", "name"), ("pattern",), """\
# How the book prints a reference

To its own figures, plates, chapters, pages and texts, and to other people's works. `kind` is
what is referred to and `name` what the pattern finds of it; `harness/reference_patterns.py`
lists them (`NAMES`). `pattern` is a regular expression, matched as Python's `re` does. A kind
has all its rows or none, so a new kind goes in as one batch. In a batch's table a `|` inside
a pattern is written `\\|`. After a change, `tei generate --all` puts it on the pages. What a
pattern finds is marked `#mz`, whoever made the row."""),
    "picture_text": Table(("picture",), ("alt", "longer"), """\
# What each picture shows, for a reader who cannot see it

`picture` is named as every picture is: `fig:chukchi-3-006/001`, a figure in several boxes
having a row for each; `commons:Franzboas.jpg`; `file:edition/images/…`. `alt` is at most 140
letters, Kindle's limit: what is there to be seen, and what the caption, which is read out
too, leaves out. `longer` is blank but for a diagram, a map or a table drawn as a picture that
140 letters cannot hold; the website and the PDF give it in place of `alt`. A name, a use or a
material comes from the caption or the entry alone, and a native word as its key. A row serves
every book of the workspace, and a book's own comes first."""),
    DOUBT: Table(("about", "named", "answer"), (), """\
# What is left for the editor

An answer somebody would give, or would not, and could not settle: two agents' different
answers, a word the pages leave undetermined, a ruling of the editor's that a later page says
more about, a block that wants a structure patch. `about` is the table the ruling is in or
would go in, `named` the row, as `ruling list` names it, and `answer` what whoever wrote this
would say, blank where they would say nothing. `note` says why, for the editor. It moves
nothing on a page, and goes when the editor rules the row (`ruling answer`) or dismisses it."""),
}
_SHARED = ("by", "review", "note")
_ROUND = ("id", "what", "faults")

_BASE = """
create table if not exists `round` (id varchar(80) primary key, what text not null,
  faults text not null, check (id <> '')) collate utf8mb4_0900_bin;
"""


def columns(table: str) -> tuple[str, ...]:
    t = TABLES[table]
    return (*t.key, *t.answer, *_SHARED)


_REVIEWS = f"review in ('{UNREAD}','ed') or review like 'model:_%'"
#: What a row's `status` meant, before 2026-12-27, when `review` took its place: one
#: coordinator had read every round. Its commit is where `log` changes from one to the other.
_BEFORE = {"ratified": "ed", "proposed": "model:claude-opus-5-5"}
_CHANGED = "review in place of status: who has read each row over"
#: Columns added since, a table's each: `(table, column, the one it follows, how long)`. A
#: database without one is read as saying nothing there, and gets it with the first row that
#: does.
_ADDED = (("dictionary", "tags", "word", 255), ("dictionary", "same_as", "tags", 255),
          ("dictionary", "remark", "description", 4000), ("entity_link", "seen", "entity", 4000))


def _bring_up(d: Path) -> None:
    """An older database's tables in today's shape."""
    old = [r["t"] for r in _sql(d, "select table_name as t from information_schema.columns "
                                   "where table_schema = database() and column_name = 'status' "
                                   f"and table_name in ({', '.join(map(_q, TABLES))});")]
    sql = []
    for t in old:
        sql += [f"alter table `{t}` add column review varchar(80) not null default '{UNREAD}' "
                "after `by`;",
                *(f"update `{t}` set review = {_q(new)} where status = {_q(was)};"
                  for was, new in _BEFORE.items()),
                f"alter table `{t}` drop column status;",
                f"alter table `{t}` add constraint `{t}_review` check ({_REVIEWS});"]
    if old:
        sql += [f"alter table `round` drop column {c};"
                for c in ("checked_by", "rows_read", "rows_changed")]
        _sql(d, "\n".join([*sql, f"call dolt_commit('-Am', {_q(_CHANGED)});"]))
    _sql(d, "drop table if exists `written`;")      # what each file last held, while there were
    has = _has(d)
    for t, c, after, most in _ADDED:
        if t in has and c not in has[t]:
            _sql(d, f"alter table `{t}` add column `{c}` varchar({most}) not null default '' "
                    f"after `{after}`; call dolt_commit('-Am', {_q(f'{t}: a column for {c}')});")


def _fill_seen(root: Path, d: Path) -> None:
    """Give each link from before its `seen` was kept the entries its form could mean now.
    The caller holds the database."""
    rows = _sql(d, "select book, line, form from entity_link where line <> '' and seen = '';")
    sql = []
    for book, at in books(root).items() if rows else ():
        seen = seen_by(at)
        sql += [f"update entity_link set seen = {_q(seen('entity_link', r))} "
                f"where {_where('entity_link', r)};" for r in rows if r["book"] == book]
    if sql:
        _sql(d, _commit(sql, "entity_link: what each could mean, by the entries of today",
                        "harness"))


def _has(d: Path) -> dict[str, set[str]]:
    """Each table's columns, as the database has them."""
    out: dict[str, set[str]] = {}
    for r in _sql(d, _COLUMNS):
        out.setdefault(r["t"], set()).add(r["c"])
    return out


_COLUMNS = ("select table_name as t, column_name as c from information_schema.columns "
            "where table_schema = database();")


def _schema() -> str:
    out, most = [_BASE], {a[:2]: a[3] for a in _ADDED}
    for name, t in TABLES.items():
        cols = ["book varchar(60) not null"]
        cols += [f"`{c}` varchar(255) not null" for c in t.key]
        for c in t.answer:
            cols.append("word varchar(255)" if c == "word" else
                        f"`{c}` varchar({most[name, c]}) not null default ''"
                        if (name, c) in most else f"`{c}` text not null")
        cols += ["`by` varchar(80) not null",
                 f"review varchar(80) not null default '{UNREAD}'", "note text not null",
                 f"primary key (book, {', '.join(t.key)})",
                 "check (`by` in ('ed','unrecorded') or `by` like 'model:_%')",
                 f"constraint `{name}_review` check ({_REVIEWS})"]
        if "word" in t.answer:
            cols += ["foreign key (book, word) references dictionary (book, form)",
                     "check (word is null or word <> form)"]
        out.append(f"create table if not exists `{name}` ({', '.join(cols)}) "
                   "collate utf8mb4_0900_bin;")
    return "\n".join(out)


# --- where it is, and asking it ------------------------------------------------

@lru_cache(maxsize=64)
def _top_of(top: Path) -> Path:
    """The workspace, or the text where it is in none; from a second checkout of the
    repository, the first one's, so that every agent writes to the one database."""
    got = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--show-toplevel",
                          "--git-common-dir"], cwd=top, capture_output=True, text=True,
                         check=False)
    if got.returncode == 0:
        here, common = map(Path, got.stdout.splitlines())
        main = common.parent / top.relative_to(here)
        if common.name == ".git" and main.is_dir():
            return main
    return top


def _top(root: Path) -> Path:
    return look.once(("top", root), lambda: _top_of(
        (layout.workspace_root(root) or Path(root)).resolve()))


def home(root: Path) -> Path:
    return _top(root) / DIR


def books(root: Path) -> dict[str, Path]:
    """`{stem: root}` for every text the database covers."""
    top = _top(root)
    if not (top / layout.WORKSPACE_JSON).is_file():
        return {layout.stem(top): top}
    return {layout.stem(p.parent): p.parent
            for p in sorted(top.glob(f"*/{layout.PROJECT_JSON}"))}


@contextmanager
def _alone(root: Path) -> Iterator[Path]:
    """The database, with no other caller in it until this one is done."""
    d = home(root)
    if not _there(d):
        raise _none_at(d)
    with ONE_AT_A_TIME:                         # this process's threads, then every other's
        if d in _HOLDING:                       # a write reads the text, which reads rulings
            yield d
            return
        with open(d / "harness.lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            _HOLDING.add(d)
            try:
                yield d
            finally:
                _HOLDING.discard(d)


def _none_at(d: Path) -> DbError:
    return DbError(f"no rulings database at {d}: `harness ruling create --commit` fetches "
                   "it in a clone, and makes it in a new workspace")


_HOLDING: set[Path] = set()


#: Dolt otherwise reports its use to its makers, from a process it leaves behind.
_ENV = {**os.environ, "DOLT_DISABLE_EVENT_FLUSH": "true"}


def _there(d: Path) -> bool:
    return (d / "noms").is_dir()


def exists(root: Path) -> bool:
    return _there(home(root))


def _dolt(d: Path, *args: str, text: str | None = None) -> str:
    """What one `dolt` command says of the database `d`. Dolt will only have its files in a
    `.dolt` where it is run, so it is run beside a link of that name."""
    with tempfile.TemporaryDirectory() as tmp:
        at = Path(tmp) / DIR                    # Dolt calls the database by its directory
        at.mkdir()
        (at / ".dolt").symlink_to(d.resolve())
        return _run(at, *args, text=text)


def _run(d: Path, *args: str, text: str | None = None) -> str:
    try:
        got = subprocess.run(["dolt", *args], cwd=d, input=text, text=True,
                             encoding="utf-8", errors="replace",    # it cuts a letter in an error
                             capture_output=True, check=False, env=_ENV)
    except FileNotFoundError:
        raise DbError("the rulings are in a Dolt database, and `dolt` is not installed: "
                      "https://docs.dolthub.com") from None
    if got.returncode != 0:
        raise DbError(got.stderr.strip() or got.stdout.strip()
                      or "dolt failed and said nothing")
    return got.stdout


def _answers(d: Path, text: str) -> list[list[dict]]:
    """The rows of each statement of `text`. One that fails leaves nothing written."""
    try:
        got = _dolt(d, "sql", "-r", "json", text=text)
    except DbError as e:
        raise DbError(str(e).splitlines()[-1]) from None
    return [json.loads(ln).get("rows", []) for ln in got.splitlines() if ln.strip()]


def _sql(d: Path, text: str) -> list[dict]:
    """The rows of the last statement of `text`."""
    return (_answers(d, text) or [[]])[-1]


def _q(v: object) -> str:
    if v is None:
        return "null"
    if isinstance(v, int):
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def _commit(statements: list[str], message: str, by: str) -> str:
    return "\n".join(["start transaction;", *statements,
                      f"call dolt_commit('-Am', {_q(message)}, '--skip-empty', '--author', "
                      f"{_q(by + ' <harness@example.invalid>')});"])


#: What begins the last line of the message of a save that wrote files too, which an undo of
#: the database would leave as they are.
FILES = "files: "
#: What ends that of an action somebody else's save came into the middle of: an undo would
#: take back its last part alone.
PARTED = "parted"


class Save:
    """One action of somebody's, while it runs: the commits it has made, and the files."""

    def __init__(self, d: Path, top: Path):
        #: `top` is where the text is, which a second checkout's database is not.
        self.d, self.top = d, top.resolve()
        self.made: list[str] = []
        self.files: dict[str, None] = {}

    def wrote(self, *paths: Path) -> None:
        """A file git tracks that this action changed. Never raises: the file is written."""
        at = (Path(p).resolve() for p in paths)
        self.files |= dict.fromkeys(
            str(p.relative_to(self.top) if p.is_relative_to(self.top) else p) for p in at)


_SAVING = threading.local()                     # a screen's requests are threads


@contextmanager
def one_save(root: Path) -> Iterator[Save]:
    """All that is saved inside is one commit, so that one undo takes it back. Inside another
    it is part of that one.

    **The database is not held meanwhile**: accepting builds pages. Where somebody else has
    saved in between, or some of it is in the git remote already, its commits stay as they
    are, and the last says so (`PARTED`)."""
    d, outer = home(root), getattr(_SAVING, "save", None)
    if outer is not None and outer.d == d:
        yield outer
        return
    save = _SAVING.save = Save(d, layout.workspace_root(root) or Path(root))
    try:
        yield save
    finally:
        _SAVING.save = outer
        if len(save.made) > 1 or (save.made and save.files):
            _as_one(root, save)


def _as_one(root: Path, save: Save) -> None:
    n, named = len(save.made), f"\n{FILES}{', '.join(save.files)}" if save.files else ""
    with _alone(root) as d:
        copy = _COPIES.get(d)
        fresh = copy is not None and copy.token == _token(d)
        top = _sql(d, f"select commit_hash, committer, message from dolt_log limit {n + 1};")
        ours = not _published(d, save.made)
        whole = ours and [r["commit_hash"] for r in top[:n]] == save.made[::-1]
        if not whole and n > 1:
            named = f"\n{PARTED}{named}"
        if whole or (ours and top[0]["commit_hash"] == save.made[-1]):
            last, to = top[0], top[n if whole else 1]["commit_hash"]
        else:                                   # a commit of its own, which an undo comes to first
            last, to = _sql(d, "select committer, message from dolt_log where commit_hash = "
                               f"{_q(save.made[-1])};")[0], ""
        if whole or named:
            author = _q(f"{last['committer']} <harness@example.invalid>")
            _sql(d, (f"call dolt_reset('--soft', {_q(to)}); " if to else "")
                 + f"call dolt_commit('-Am', {_q(last['message'] + named)}, "
                   f"{_q('--allow-empty' if named else '--skip-empty')}, '--author', {author});")
        if copy is not None and fresh:
            copy.token = _token(d) or b""       # no row has moved


def _published(d: Path, made: list[str]) -> bool:
    """Whether any of these commits is in the git remote, as last heard from."""
    there = f"remotes/origin/{_BRANCH}"
    return bool(_sql(d, f"select name from dolt_remote_branches where name = {_q(there)};")
                and _sql(d, f"select commit_hash from dolt_log('origin/{_BRANCH}') where "
                            f"commit_hash in ({', '.join(map(_q, made))});"))


def _put(d: Path, statements: list[str], message: str, by: str) -> None:
    """One transaction and one commit, which is part of the action that is running."""
    got = _sql(d, _commit(statements, message, by))
    save = getattr(_SAVING, "save", None)
    if save is not None and save.d == d and got and got[0].get("hash"):
        save.made.append(got[0]["hash"])


def create(root: Path, empty: bool = False) -> str:
    """Fetch the database from the git remote, or make one where there is no remote or
    `empty` asks for it; bring one that is there up to date, the tables it lacks and an older
    one's columns. `there`, `fetched` or `empty`.

    **A remote holding no rulings is refused, never taken for a book with none.**"""
    from . import issues
    d = home(root)
    if _there(d):
        how = "there"
    else:
        url = "" if empty else origin(root)
        how = "fetched" if url else "empty"
        with tempfile.TemporaryDirectory(dir=d.parent, prefix=".rulings-") as tmp:
            if url:
                _fetch(url, Path(tmp))
            else:
                _run(Path(tmp), "init", "-b", _BRANCH, "--name", "harness", "--email",
                     "harness@example.invalid")
            (Path(tmp) / ".dolt").rename(d)     # whole or not at all
    with _alone(root):
        _bring_up(d)
        _sql(d, _schema())
        _sql(d, issues.SCHEMA)
        if _sql(d, "select table_name from dolt_status;"):
            _sql(d, "call dolt_commit('-Am', 'tables');")
        _fill_seen(root, d)
    return how


# --- the copy in the git repository ------------------------------------------------------

_BRANCH = "main"


def origin(root: Path) -> str:
    """The git remote `origin`, as Dolt is told of it; `""` where there is none."""
    got = subprocess.run(["git", "remote", "get-url", "--push", "origin"], cwd=_top(root),
                         capture_output=True, text=True, check=False)
    url = got.stdout.strip()
    if got.returncode != 0 or not url:
        return ""
    if "://" in url:
        return f"git+{url}"
    if re.match(r"[^/]+:", url):                # git@host:owner/repo.git, which Dolt knows
        return url
    return f"git+file://{(_top(root) / url).resolve()}"


def _fetch(url: str, d: Path) -> None:
    try:
        _run(d, "clone", "-b", _BRANCH, url, ".")
    except DbError as e:
        if "contains no Dolt data" not in str(e):
            raise
        raise DbError(f"{url} holds no rulings: `harness ruling push --commit`, where "
                      "they are, puts them there. For a workspace that has none yet, "
                      "`harness ruling create --empty --commit`") from None


def _origin(root: Path) -> str:
    if not (url := origin(root)):
        raise DbError("the git repository has no remote `origin` to keep the rulings in")
    return url


def _remote(d: Path, root: Path) -> str:
    """`origin`, with Dolt told of it if it was not, or of another."""
    url = _origin(root)
    known = {r["name"]: r["url"] for r in _sql(d, "select name, url from dolt_remotes;")}
    if known.get("origin") != url:
        if "origin" in known:
            _dolt(d, "remote", "remove", "origin")
        _dolt(d, "remote", "add", "origin", url)
    return url


def _apart(d: Path) -> tuple[int, int]:
    """How many changes are only here, and only in the remote as last heard from."""
    there = f"remotes/origin/{_BRANCH}"
    if not _sql(d, f"select name from dolt_remote_branches where name = {_q(there)};"):
        return _sql(d, "select count(*) n from dolt_log;")[0]["n"], 0
    mine, theirs = _answers(d, f"select count(*) n from dolt_log('origin/{_BRANCH}..HEAD');"
                               f"select count(*) n from dolt_log('HEAD..origin/{_BRANCH}');")
    return mine[0]["n"], theirs[0]["n"]


def push(root: Path, commit: bool = True) -> dict:
    """Put the database and its history in the git remote. Only what `commit` says goes."""
    with _alone(root) as d:
        url, ahead = _origin(root), _apart(d)[0]
        if commit:
            _remote(d, root)
            try:
                _dolt(d, "push", "origin", _BRANCH)
            except DbError as e:
                if "rejected" not in str(e):
                    raise
                raise DbError("the remote has rulings this database has not: `harness ruling "
                              "pull --commit` first") from None
    return {"to": url, "changes": ahead, "pushed": commit}


def pull(root: Path, commit: bool = True) -> dict:
    """Take in what the git remote has and this database has not. Rows changed on both sides
    are merged column by column; where one column says two things nothing is taken in."""
    with _alone(root) as d:
        url = _remote(d, root)
        _dolt(d, "fetch", "origin")
        behind = _apart(d)[1]
        if commit and behind:
            try:
                _dolt(d, "merge", f"origin/{_BRANCH}")
            except DbError as e:
                _dolt(d, "merge", "--abort")
                raise DbError("the two databases rule something differently, and nothing was "
                              f"taken in: {e}") from None
            _reread(d)
    return {"from": url, "changes": behind, "pulled": bool(commit and behind)}


def _order(table: str, r: dict) -> tuple:
    return tuple([int(n) if n.isdigit() else n for n in re.split(r"(\d+)", r[c])]
                 if c in _PLACES else r[c] for c in TABLES[table].key)


# --- the copy a run reads ----------------------------------------------------------------

@dataclass
class Copy:
    """Every row of the database, taken in one query."""
    token: bytes
    rows: dict[tuple[str, str], list[dict]]              # by table and book, in order
    rounds: list[dict]
    #: The tables this database was made before, and the columns, `dictionary.tags`.
    lacks: frozenset[str] = frozenset()
    digests: dict[tuple[str, str], bytes] = field(default_factory=dict)

    def of(self, table: str, book: str) -> list[dict]:
        return self.rows.get((table, book), [])


_COPIES: dict[Path, Copy] = {}
#: The databases whose copy stays as it is until `pinned` exits.
_PINNED: WhileHeld[set[Path]] = WhileHeld(set)


def _token(d: Path) -> bytes | None:
    """What Dolt changes on every write and on no read; None where there is no database."""
    try:
        return (d / "noms" / "manifest").read_bytes()
    except FileNotFoundError:
        return b"" if _there(d) else None


def token(root: Path) -> bytes | None:
    """What changes on every write to the database, had without a query."""
    return _token(home(root))


def _take(d: Path) -> Copy:
    """The whole database as it stands. The caller holds it (`_alone`)."""
    token = _token(d) or b""
    late: set[tuple[str, str]] = set()

    def ask(tables: list[str]) -> list[list[dict]]:
        return _answers(d, "\n".join(
            [*(f"select {', '.join(f'`{c}`' for c in ('book', *columns(t)) if (t, c) not in late)}"
               f" from `{t}`;" for t in tables), "select * from `round` order by id;"]))
    asked = list(TABLES)
    try:
        try:
            got = ask(asked)
        except DbError:
            # One made before a table of `_SINCE` gets it with its first row; so with a
            # column.
            has = _has(d)
            late |= {(t, c) for t, c, *_ in _ADDED if c not in has.get(t, {c})}
            made_since = [t for t in _SINCE if t not in has]
            asked = [t for t in asked if t not in made_since]
            if not (made_since or late):
                raise
            got = ask(asked)
    except DbError as e:
        raise DbError(f"{e}: `harness ruling create --commit` brings an older database up to "
                      "date") from None
    rows: dict[tuple[str, str], list[dict]] = {}
    for table, part in zip(asked, got, strict=False):
        cols = ("book", *columns(table))
        for r in part:
            rows.setdefault((table, r["book"]), []).append({c: r.get(c) or "" for c in cols})
    for (table, _), part in rows.items():
        part.sort(key=lambda r, t=table: _order(t, r))
    return Copy(token, rows, [{c: r.get(c, "") for c in _ROUND} for r in got[-1]],
                frozenset(TABLES) - {*asked} | {f"{t}.{c}" for t, c in late})


def _fresh(d: Path) -> Copy:
    """The database as it stands, whatever is pinned: what a write works from, holding it."""
    c = _COPIES.get(d)
    if c is None or c.token != _token(d):
        c = _take(d)
        if d not in (_PINNED.kept or ()):
            _COPIES[d] = c
    return c


def _reread(d: Path) -> None:
    """After a write: a run sees its own, pinned or not."""
    _COPIES[d] = _take(d)


def _absent(d: Path) -> Copy:
    """What is read where there is no database: nothing, said aloud."""
    raise _none_at(d)


def _copy(root: Path) -> Copy:
    """The run's copy, taken again when the database has changed. Inside `pinned` it changes
    only by this process's own writes; in one `look` it is asked after once."""
    return look.once(("rulings", root), lambda: _copy_now(root))


def _copy_now(root: Path) -> Copy:
    d = home(root)
    if d in (_PINNED.kept or ()):
        return _COPIES[d]
    if (token := _token(d)) is None:
        return _absent(d)
    if (c := _COPIES.get(d)) is None or c.token != token:
        with _alone(root):
            c = _fresh(d)
    if (pin := _PINNED.kept) is not None:
        pin.add(d)
    return c


def pinned() -> AbstractContextManager[None]:
    """One run, one set of rulings: agents write while a book is built. Re-entrant."""
    return _PINNED()


def copies(root: Path) -> dict[Path, Copy]:
    """The run's copy, to hand to a worker process (`adopt`)."""
    return {home(root): _copy(root)}


def adopt(given: dict[Path, Copy]) -> None:
    """Read from the copies another process took, for as long as this one is `pinned`."""
    _COPIES.update(given)
    if (pin := _PINNED.kept) is not None:
        pin.update(given)


def stored(root: Path, table: str) -> list[dict]:
    """This book's rows of one table, for every reader."""
    return _copy(root).of(table, layout.stem(root))


def root_of(root: Path, stem: str) -> Path:
    """Where the workspace's book of this stem is; KeyError where it has none."""
    return books(root)[stem]


def of_book(root: Path, stem: str, table: str) -> list[dict]:
    """Another book's rows of one table, by its stem."""
    return _copy(root).of(table, stem)


def everywhere(root: Path, table: str) -> list[dict]:
    """Every book's rows of one table, each saying its `book`."""
    return [{**r, "book": book} for (t, book), rows in _copy(root).rows.items() if t == table
            for r in rows]


def digest(root: Path, table: str) -> bytes:
    """What a cache of anything read from `table` is keyed on."""
    rows, known = stored(root, table), _copy(root).digests
    at = (table, layout.stem(root))
    if at not in known:
        known[at] = hashlib.sha256(repr([tuple(r.values()) for r in rows]).encode()).digest()
    return known[at]


def read(root: Path, table: str) -> list[dict]:
    """This book's rows of one table, in order."""
    return [dict(r) for r in _copy(root).of(table, layout.stem(root))]


def rounds(root: Path) -> list[dict]:
    """The rounds, each with how many of its rows stand in any book and how many of those
    nobody has read over."""
    c = _copy(root)
    if not c.rounds:
        return []
    with _alone(root) as d:
        at, c = _by_round(d), _fresh(d)
    now = {(t, b, key(t, r)): r["review"] for (t, b), rows in c.rows.items() for r in rows}
    out = []
    for r in c.rounds:
        reviews = [now[k] for k in at.get(r["id"], ()) if k in now]
        out.append({"id": r["id"], "what": r["what"], "rows": len(reviews),
                    "unread": reviews.count(UNREAD), "faults": r["faults"]})
    return out


def unread(root: Path) -> int:
    """How many of this book's rows nobody has read over."""
    return sum(r["review"] == UNREAD for t in TABLES for r in stored(root, t))


#: The columns that hold a form, which a query answers with by its key.
_FORMS = ("form", "word", "part", "printed")


def query(root: Path, sql: str) -> list[dict]:
    """The rows one `select` finds, over every book. **Asked of a copy**, so that nothing it
    says can touch the rulings: a read-only session lets `drop database` through."""
    from .names import key_of
    sql = sql.strip().removesuffix(";")
    if not re.match(r"(?i)(select|with)\b", sql) or ";" in sql:
        raise DbError("a query only reads: one `select`")
    d = home(root)
    with tempfile.TemporaryDirectory() as tmp:
        to = Path(tmp) / DIR
        with _alone(root):
            shutil.copytree(d, to)
        before = _token(to)
        got = _sql(to, sql + ";")
        if _token(to) != before:
            raise DbError("a query only reads: that one would have written, and nothing has "
                          "been changed")
    roots = books(root)
    cols = list(dict.fromkeys(c for r in got for c in r))        # dolt leaves a null out
    return [{c: (key_of(v, roots.get(r.get("book", ""), root)) or v)
             if (v := r.get(c, "")) and c in _FORMS else v for c in cols} for r in got]


# --- a batch file, its forms named by key ---------------------------------------

def _asked(table: str) -> tuple[str, ...]:
    """The answer columns whoever rules fills in; the rest the harness does."""
    return tuple(c for c in TABLES[table].answer
                 if c != "seen" or table not in SEEN)


def _which(cols: tuple[str, ...]) -> str:
    for name, t in TABLES.items():
        rest, asked = [c for c in cols[len(t.key):] if c != "note"], _asked(name)
        if cols[:len(t.key)] == t.key and (rest or not asked) and (
                rest == [c for c in asked if c in rest]):
            return name
    shapes = "; ".join(" | ".join((*t.key, *_asked(n), "note")) for n, t in TABLES.items())
    raise Malformed(f"header {' | '.join(cols)!r} is no table this takes: {shapes}")


def _cells(line: str) -> list[str]:
    """A row's cells. A `|` inside one is written `\\|`."""
    line = line.strip().removeprefix("|").removesuffix("|")
    return [unicodedata.normalize("NFD", c.strip().replace("\\|", "|"))
            for c in re.split(r"(?<!\\)\|", line)]


def _tables(text: str) -> Iterator[tuple[tuple[str, ...], list[list[str]]]]:
    """Each markdown table of `text`: its header and its rows."""
    run: list[str] = []
    for line in [*text.splitlines(), ""]:
        if line.strip().startswith("|"):
            run.append(line)
        elif run:
            yield tuple(_cells(run[0])), [_cells(r) for r in run[1:]
                                          if not set(r.strip()) <= set("|-: ")]
            run = []


#: The header of a coordinator's answers: which row, and `right` or `drop` (`read_over`).
VERDICTS = ("table", "row", "says")


def verdicts(paths: list[Path]) -> list[dict]:
    """The answers a coordinator's file gives of rows as they stand."""
    return [dict(zip(VERDICTS, cells, strict=False)) for p in paths
            for cols, body in _tables(Path(p).read_text(encoding="utf-8"))
            if cols == VERDICTS for cells in body]


def parse(root: Path, paths: list[Path], reading: bool = False,
          but: str = "") -> tuple[dict[str, list[dict]], list[str]]:
    """Agents' batch files as rows by table, every key made the form it names, and why each
    row that could not be is refused. A row holds only the columns its table had. A
    coordinator's file, `reading`, has its `verdicts` beside them. A table whose first column
    is `but` is somebody else's (`entity_batch`)."""
    from .look import look
    from .text import held
    with held(), look():
        return _parse(root, paths, reading, but)


def _parse(root: Path, paths: list[Path], reading: bool, but: str) -> tuple[dict[str, list[dict]], list[str]]:
    from .names import expand
    from .rulings import _book_text, unprinted, unquoted
    book = _book_text(root)
    rows: dict[str, list[dict]] = {}
    errors: list[str] = []
    for p in map(Path, paths):
        for cols, body in _tables(p.read_text(encoding="utf-8")):
            if (reading and cols == VERDICTS) or (but and cols[0] == but):
                continue
            try:
                table = _which(cols)
            except Malformed as e:
                errors.append(f"{p.name}: {e}")
                continue
            for cells in body:
                if len(cells) != len(cols):
                    errors.append(f"{p.name}: {cells[0]!r}: {len(cells)} cells, not "
                                  f"{len(cols)}")
                    continue
                r = dict(zip(cols, cells, strict=True))
                named, bad = "/".join(key(table, r)), []
                try:
                    name_forms(root, table, r)
                    if why := misplaced(root, table, r):
                        bad.append(why)
                except ValueError as e:
                    bad.append(str(e))
                for c in ("gloss", "description", "remark", "alt", "longer", "note"):
                    if c in r and table not in ("editorial_note", "see_also"):
                        e = expand(r[c], root)
                        bad += [f"{c}: {w}" for w in e.refused]
                        r[c] = e.text
                if not bad and "lang" in r and unquoted(r.get("note", ""), r["form"], book):
                    bad.append("the note quotes nothing the book prints: put the words that "
                               "decided it, three or more, in straight double quotes")
                if not bad and unprinted(r.get("gloss", ""), book):
                    bad.append("the gloss is not the book's words: copy it as the page "
                               "prints it, put your own in description, or leave it blank")
                errors += [f"{p.name}: {named}: {b}" for b in bad]
                if not bad:
                    rows.setdefault(table, []).append(r)
    return rows, errors


def _listed(root: Path, name: str) -> str:
    """The form of the dictionary's row that is listed as `name`, or `""`."""
    name = " ".join(_unbraced(name).split())
    return next((r["form"] for r in stored(root, "dictionary")
                 if row_name(root, "dictionary", r) == name), "")


def name_forms(root: Path, table: str, r: dict) -> None:
    """Make each form a batch's row names by key the form it names."""
    from .names import expand, form, on_line

    def text(name: str, line=None, allowed: str = "") -> str:
        e = expand(name, root, line=line, allowed=allowed)
        if e.refused:
            raise ValueError("; ".join(e.refused))
        return e.text
    page = ref_of_line(r["line"]) if "line" in r else ""
    if "line" in r and not page and (r["line"] or table not in BOOKWIDE):
        raise ValueError(f"line {r['line']!r} does not say its page")
    if "form" in r:
        try:
            r["form"] = (on_line(root, page, r["line"], r["form"]) if page
                         else form(root, r["form"]))
        except ValueError:
            # A Russian phrase is a row of the dictionary though no page prints it so.
            held = _listed(root, r["form"]) if table == "dictionary" else ""
            if not held:
                raise
            r["form"] = held
    if table == "picture_text":
        r["picture"] = image_value(r["picture"])
    if table == "dictionary" and r.get("word"):
        r["word"] = form(root, r["word"])
    if table == "dictionary" and r.get("same_as"):
        r["same_as"] = same_word(root, r["same_as"])
    elif table == "hyphen":
        r["word"] = text(r["word"])
    elif table == "misprint":
        r["printed"] = text(r["printed"], (page, r["line"]))
        r["corrected"] = text(r["corrected"], allowed=r["printed"])
    elif table in ("editorial_note", "see_also"):
        # Either may quote the block it stands in.
        here = "\n".join(_block(root, r))
        for c in ("after", "says", "note"):
            if r.get(c):
                r[c] = text(" ".join(r[c].split()), allowed=here)


def same_word(root: Path, name: str) -> str:
    """`chukchi:kI'tkaw` as `chukchi:kɪˊtkaw`, or why it names no word of another book."""
    from .names import form
    stem, _, key_ = _unbraced(name).partition(":")
    there = books(root).get(stem.strip())
    if there is None or stem.strip() == layout.stem(root) or not key_:
        raise ValueError(f"same_as {name!r}: another book's word is named by the book and its "
                         f"key, one of {', '.join(f'{s}:…' for s in books(root) if s != layout.stem(root)) or 'none here'}")
    try:
        return f"{stem.strip()}:{form(there, key_.strip())}"
    except ValueError as e:
        raise ValueError(f"same_as {name!r}: {e}") from None


def _block(root: Path, r: dict) -> list[str]:
    """What an editor's note stands in, as it is now: the block's English and its own text."""
    from .editorial import blocks
    said = blocks(root, r["page"])
    if r["src"] not in said:
        raise ValueError(f"{r['page']}: no block is filed under {r['src']}")
    return said[r["src"]]


def misprint_lines(root: Path, ref: str, printed: str) -> list[dict]:
    """The page's lines and captions that print a string, each with how often. **Read as
    the edition sets them** (`generate.page_blocks`), which is what a misprint is matched against: a
    word broken across a line end is whole on the line it starts on, and the line after no
    longer holds its second half («спу-» / «скающемся», 1-031)."""
    from .generate import page_blocks
    from .text import book
    ids = {r["index"]: r.get("line_id") or "" for r in _page(root, ref)}
    recs = [{"line": ids.get(i, ""), "index": i, "text": unicodedata.normalize("NFD", t)}
            for _, rows in (page_blocks(ref, root)[0] if ids else ()) for i, t in rows]
    recs += [{"line": f"fig:{ref}/{z}", "index": f"fig:{z}",
              "text": unicodedata.normalize("NFD", c["printed"])}
             for z, c in book(root).captions(ref).items()]
    return [r | {"times": r["text"].count(printed)} for r in recs if printed in r["text"]]


def _page(root: Path, ref: str) -> list[dict]:
    from .lines import page_lines
    from .readings import text_source
    path = text_source(ref, root)[0]
    return page_lines(path, root, ref=ref) if path.exists() else []


def misplaced(root: Path, table: str, r: dict) -> str:
    """Why a row's place is not one it could apply to, or `""`: refused here, where it is
    written, and not found dead later."""
    at = [r[c] for c in ("line", "first", "second", "last") if c in r]
    for line in filter(None, at):
        ref = ref_of_line(line)
        if not ref:
            return f"line {line!r} does not say its page"
        if line.startswith("fig:") and table not in ("as_printed", "misprint"):
            return f"{line}: a caption takes a row of as_printed or misprint alone"
        if not line.startswith("fig:") and line not in {
                x.get("line_id") for x in _page(root, ref)}:
            return f"{ref} has no line {line}"
    if (table == "as_printed" or (table == "entity_link" and not r["line"])) \
            and not stands(root, r["line"], r["form"]):
        return f"{r['line'] or 'the book'} does not print {r['form']}"
    if table == "picture_text":
        from .pictures import missing
        if why := missing(r["picture"], root):
            return why
    if table == "figure_number":
        from .figures import crop_keys, figure_boxes
        if r["box"] not in {k for f in figure_boxes(r["page"], root) for k in crop_keys(f)}:
            return f"{r['page']} has no picture box {r['box']}"
    if table == "see_also":
        from .see_also import place
        try:
            place(root, r["goes_to"])
        except ValueError as e:
            return str(e)
    if table in ("editorial_note", "see_also") and r["after"]:
        from .translation import end_of
        if all(end_of(t, r["after"]) < 0 for t in _block(root, r)):
            return f"{r['page']}: that block does not have {r['after']!r}"
    if table == "misprint":
        got = next((x for x in misprint_lines(root, ref_of_line(r["line"]), r["printed"])
                    if x["line"] == r["line"]), None)
        if (n := got["times"] if got else 0) != 1:
            return (f"{r['line']} prints {r['printed']!r} {n} times; a misprint names a "
                    "string that stands once, and the end of a word broken over a line or "
                    "a page is on the line that begins it")
    if table == "line_swap":
        ids = [x.get("line_id") for x in _page(root, ref_of_line(r["first"]))]
        if r["second"] not in ids or ids.index(r["second"]) != ids.index(r["first"]) + 1:
            return (f"{r['second']} is not the line after {r['first']}: a transposition "
                    "swaps two consecutive lines")
    return ""


# --- what a row must be, whoever writes it ---------------------------------------

def _bad_row(table: str, r: dict) -> str:
    """Why a full row cannot stand by itself, or `""`."""
    try:
        check_row(table, table, r)
    except Malformed as e:
        return str(e).removeprefix(f"{table}: ")
    if bad := next((c for c in columns(table)
                    if "\n" in r[c] or ("|" in r[c] and c != "pattern")), ""):
        return f"{bad} holds a | or a line break, which a batch cannot"
    return ""


def _bad_words(rows: dict[tuple, dict], touched: set[tuple], ruled: set[str] | None = None,
               elsewhere: dict[str, dict] | None = None,
               called: frozenset[str] | set[str] = frozenset()) -> dict[tuple, str]:
    """What is wrong with the dictionary once `touched` is in it. `ruled` is every form with
    a language, not asked about where it is None; `elsewhere` every row of the other books,
    by `same_as`'s name for it; `called` this book's forms that another book names so."""
    out = {}
    named = {r["word"] for r in rows.values() if r["word"]}
    for k in touched & set(rows):
        r = rows[k]
        head = rows.get((r["word"],))
        if ruled is not None and r["form"] not in ruled:
            out[k] = ("no language is ruled for it in this book: rule that first, or mend its "
                      "language row, if one in this file was refused")
        elif not (any(r[c] for c in (*TABLES["dictionary"].answer, "note")) or r["form"] in named):
            out[k] = ("the row says nothing: give a word, a tag, a gloss or a description, or, "
                      "where the book says nothing of the word, a note of what it does say")
        elif (re.search("[а-яѣіѳѵ]{2}", r["gloss"])
              and not (r["description"] or r["word"] or r["same_as"])):
            out[k] = ("its gloss is Russian, which a reader may not know: begin description with "
                      'the English of it, in "straight quotes"')
        elif r["word"] == r["form"]:
            out[k] = "its word is itself: leave word blank"
        elif r["word"] and head is None:
            out[k] = f"its word {r['word']} has no row here: add it in the same batch"
        elif head and head["word"]:
            out[k] = (f"its word {r['word']} is itself a spelling of {head['word']}"
                      f"{', its ' + head['tags'] if head['tags'] else ''}: name that"
                      f"{', with its tags' if head['tags'] else ''}")
        elif r["word"] and r["form"] in named:
            out[k] = "other forms name it as their word, so it cannot be a spelling"
        elif r["word"] and not r["tags"] and r["same_as"]:
            out[k] = f"a spelling is the same word as its word is: give {r['word']} the same_as"
        elif r["word"] and not r["tags"] and r["form"] in called:
            out[k] = "another book names it as the same word, so it cannot be a spelling"
        elif r["same_as"] and elsewhere is not None:
            there = elsewhere.get(r["same_as"])
            if there is None:
                out[k] = f"{r['same_as']} has no row in that book's dictionary"
            elif there["word"] and not there["tags"]:
                out[k] = f"{r['same_as']} is there a spelling of {there['word']}: name that"
            elif there["same_as"]:
                out[k] = f"{r['same_as']} is the same word as {there['same_as']}: name that"
            elif r["form"] in called:
                out[k] = "another book names it as the same word already"
    return out


def _elsewhere(c: Copy, book: str) -> tuple[dict[str, dict], set[str]]:
    """Every dictionary row of the other books by the name `same_as` has for it, and this
    book's forms that one of them names."""
    others = {f"{b}:{r['form']}": r for (t, b), rs in c.rows.items()
              if t == "dictionary" and b != book for r in rs}
    return others, {s.removeprefix(f"{book}:") for r in others.values()
                    if (s := r["same_as"]).startswith(f"{book}:")}


def _unrepeated(given: list[dict], stored: dict[tuple, dict]) -> list[dict]:
    """Dictionary rows, a spelling's meaning blank where it is only its word's again."""
    heads = {**{k[0]: r for k, r in stored.items()},
             **{r["form"]: {**stored.get((r["form"],), {}), **r} for r in given}}
    out = []
    for r in given:
        head = heads.get(heads[r["form"]].get("word"))
        if head and r.get("gloss") and r["gloss"] == head.get("gloss") and (
                r.get("description", "") in ("", head.get("description", ""))):
            r = {**r, "gloss": "", "description": ""}
        out.append(r)
    return out


def write(root: Path, rows: dict[str, list[dict]], by: str, round_: str = "",
          change: bool = False, commit: bool = True, put: bool = False,
          read: bool = False, known: Iterable[str] = ()) -> dict:
    """Put a batch in, whole or not at all. `known` is the entries that go in with it.

    A row for a spot nobody has ruled goes in. The same answer again is no news. A
    different one is refused, unless this is a `change`, which must find a row there and
    may touch a ratified one only as `ed`. `put` is either, as the row is there or not.
    What `ed` writes is reviewed by `ed`; any other write is one nobody has read over, but
    a coordinator's as it reads (`read_over`), which is `read`."""
    if not MAKER.fullmatch(by):
        raise DbError(f"--by {by!r}: `ed`, or `model:NAME`")
    # A row is found by its key: one spelled in another form of Unicode would match nothing.
    rows = {t: [{c: v if v is None else unicodedata.normalize("NFD", v) for c, v in r.items()}
                for r in rs] for t, rs in rows.items()}
    book, review_ = layout.stem(root), by if read or by == "ed" else UNREAD
    rep: dict = {"new": 0, "changed": 0, "same": 0, "errors": [], "elsewhere": [],
                 "committed": False}
    errors, sql, seen = rep["errors"], [], seen_by(root)
    with _alone(root) as d:
        c = _fresh(d)
        if round_ and round_ not in {r["id"] for r in c.rounds}:
            raise DbError(f"no round {round_!r}: `harness ruling queue {round_} …` "
                          "opens it")
        after: dict[str, dict[tuple, dict]] = {}
        asked = [t for t in TABLES if t in rows]
        reads = {*asked, *(("language", "language_here") if "dictionary" in rows else ())}
        for t in reads:
            after[t] = {key(t, r): r for r in c.of(t, book)}
        if "dictionary" in rows:
            rows = {**rows, "dictionary": _unrepeated(rows["dictionary"], after["dictionary"])}
        touched: dict[str, dict[tuple, bool]] = {t: {} for t in asked}   # key: was it there
        for t in asked:
            for given in rows[t]:
                k = key(t, given)
                was, what = after[t].get(k), f"{t} {row_name(root, t, given)}"
                answer = [c for c in _asked(t) if c in given]
                replaces = change or (put and was is not None)
                if change and was is None:
                    errors.append(f"{what}: no such row to change")
                    continue
                if replaces and was["review"] == "ed" and by != "ed":
                    errors.append(f"{what}: ratified, so only the editor changes it")
                    continue
                new = {**(was or dict.fromkeys(columns(t), "")), "book": book, **given,
                       "by": by, "review": review_}
                if was:                              # a hyphen's word in other capitals
                    new |= {c: was[c] for c in TABLES[t].key}
                if t in SEEN:
                    new["seen"] = seen(t, new)
                if why := _bad_row(t, new) or _unlisted(t, new, root):
                    errors.append(f"{what}: {why}")
                    continue
                # Two agents never describe a word alike: that is no disagreement.
                # Nor is a ruling another one for its text having moved since.
                judged = [c for c in TABLES[t].answer if replaces or c != "seen" and (
                    c != "description" or not was or not was[c])]
                if was and all(new[c] == was[c] for c in judged) and (
                        not replaces or (new["note"], by == "ed")
                        == (was["note"], was["review"] == "ed")):
                    rep["same"] += 1
                    continue
                empty = t == "dictionary" and was and was["review"] != "ed" and not any(
                    was[c] for c in (*TABLES[t].answer, "note"))  # there for its spellings
                if was and not replaces and not empty:
                    said = "; ".join(f"{c} {was[c]!r}" for c in answer)
                    errors.append(f"{what}: already ruled {said} by {was['by']}, review "
                                  f"{was['review']}. `ruling change` replaces a row the "
                                  "editor has not ratified")
                    continue
                if replaces and touched[t].get(k):
                    errors.append(f"{what}: changed twice in this batch")
                    continue
                touched[t][k] = was is not None
                after[t][k] = new
        if touched.get("dictionary"):
            ruled = {r["form"] for t in ("language", "language_here")
                     for r in after[t].values()}
            if {k[0] for k in touched["dictionary"]} - ruled:
                # An entity's ratified names have its language, and no row here.
                from .entities import alias_index, alias_langs, load
                names = set(alias_langs(alias_index(load(root))))
                ruled |= names
                if by == "ed":          # an unapproved spelling lends a page no language
                    ruled |= {k[0] for k in touched["dictionary"]
                              if after["dictionary"][k]["word"] in names}
                # A word of the text's own prose is in its language.
                from .english_words import own_word
                ruled |= {k[0] for k in touched["dictionary"] if own_word(root, k[0])}
            for k, why in sorted(_bad_words(after["dictionary"], set(touched["dictionary"]),
                                            ruled, *_elsewhere(c, book)).items()):
                r = after["dictionary"][k]
                errors.append(f"dictionary {row_name(root, 'dictionary', r)}: {why}")
        if any(r["entity"] != "none" for r in rows.get("entity_link", ())):
            from .entities import load
            known = {*known, *load(root)}
            errors += [f"entity_link {row_name(root, 'entity_link', r)}: no entry {r['entity']}"
                       for r in rows["entity_link"] if r["entity"] not in ("none", *known)]
        errors += [f"{t}: {why}" for t in asked
                   if touched[t] and (why := clash(t, list(after[t].values()),
                                                   _plates(root, t)))]
        if by == "ed":
            sql += _settled(c, root, {(t, row_name(root, t, after[t][k]))
                                      for t in asked for k in touched[t]})
        more: set[str] = set()                      # columns the database is to get first
        for t in asked:
            new = [after[t][k] for k, there in touched[t].items() if not there]
            old = [after[t][k] for k, there in touched[t].items() if there]
            rep["new"] += len(new)
            rep["changed"] += len(old)
            late = _late(c, t, [*new, *old])
            more |= {x for x in c.lacks if x.startswith(f"{t}.")} - {f"{t}.{x}" for x in late}
            sql += _insert(t, new, late) + [_update(t, r, late) for r in old]
        if commit and sql and not errors and more:
            _bring_up(d)
            if "entity_link.seen" in more:
                _fill_seen(root, d)
        if commit and sql and not errors and c.lacks & {*asked}:
            _sql(d, _schema())
        if new_forms := [k[0] for k, there in touched.get("language", {}).items() if not there]:
            rep["elsewhere"] = _sql(d, "select form, book, lang, review from language where "
                                       f"book <> {_q(book)} and form in "
                                       f"({', '.join(map(_q, new_forms))}) order by form, book;")
        if commit and sql and not errors:
            what = ", ".join(f"{t} {len(touched[t])}" for t in asked if touched[t])
            _put(d, sql, f"{f'round {round_}: ' if round_ else ''}"
                                 f"{'change ' if change else ''}{book} {what}", by)
            _reread(d)
            rep["committed"] = True
    return rep


def file(root: Path, paths: list[Path], by: str, round_: str = "", change: bool = False,
         commit: bool = False) -> dict:
    """Agents' batch files put in, whole or not at all, and the round told that they are back."""
    rows, errors = parse(root, paths)
    rep = write(root, rows, by, round_, change, commit=commit and not errors)
    if round_ and commit and not (errors or rep["errors"]):
        from .rounds import came_back
        came_back(root, round_, paths)
    return {**rep, "errors": errors + rep["errors"]}


def _plates(root: Path, table: str) -> frozenset[str]:
    """The leaves ruled plates, for the one table that asks: a plate numbers its own."""
    if table != "figure_number":
        return frozenset()
    from .figures import plate_leaves
    return plate_leaves(root)


def _unlisted(table: str, row: dict, root: Path) -> str:
    """What is wrong with a language ruling in a language the book's manifest does not
    list, or blank."""
    if table not in ("language", "language_here") or row["lang"] == "none":
        return ""
    if not (odd := layout.unlisted_langs(row["lang"].split(), root)):
        return ""
    return (f"{' '.join(odd)} is in neither `native_langs` nor `prose_langs` of the book's "
            "project.json, and adding one there is the editor's")


def rule(root: Path, table: str, row: dict, by: str = "ed", commit: bool = True,
         put: bool = True) -> dict:
    """One ruling made or replaced: what the commands that rule a single thing do. The row as it now stands, with the one it replaced as `was`. Without
    `put` a row already there is refused, not replaced."""
    k = key(table, row)
    was = next((r for r in read(root, table) if key(table, r) == k), None)
    row = {c: " ".join(unicodedata.normalize("NFD", v).split()).replace("|", "/")
           if c == "note" else unicodedata.normalize("NFD", v) for c, v in row.items()}
    rep = write(root, {table: [row]}, by, commit=commit, put=put)
    if rep["errors"]:
        raise Malformed("; ".join(rep["errors"]))
    return {**row, "by": by, "review": "ed" if by == "ed" else UNREAD,
            "was": was, "committed": commit}


def key(table: str, r: dict) -> tuple[str, ...]:
    """What a row judges. A word a line end breaks is one word in any capitals."""
    k = tuple(r[c] for c in TABLES[table].key)
    return tuple(c.lower() for c in k) if table == "hyphen" else k


def row_name(root: Path, table: str, r: dict) -> str:
    """How a row is named on the command line: its key's cells with `/` between, a form or
    a word by its key."""
    from .names import key_of, keyed
    out = []
    for c in TABLES[table].key:
        v = r[c]
        if c == "form":
            v = key_of(v, root) or v
        elif c not in (*_PLACES, "picture"):       # a file's name, whatever its letters
            v = _unbraced(keyed(v, root))
        out.append(v)
    return "/".join(out)


def of_name(root: Path, table: str, name: str) -> dict:
    """An empty row for a name nothing is ruled under, its key as the book has it. ValueError
    where the name is no such row's, saying why."""
    cells = name.strip().split("/", len(TABLES[table].key) - 1)
    if len(cells) != len(TABLES[table].key):
        raise ValueError(f"{name!r} names no word or place of this book "
                         f"({' / '.join(TABLES[table].key)})")
    r = {**dict.fromkeys(columns(table), ""), **dict(zip(TABLES[table].key, cells,
                                                         strict=True))}
    if table == "hyphen" and "{" not in name:      # listed bare, it may be a native word's key
        from .names import expand
        if expand(name, root).refused:
            r["word"] = f"{{{name.strip()}}}"
    name_forms(root, table, r)
    return r


def withdraw_row(root: Path, table: str, r: dict, by: str) -> None:
    """Take out the one row in hand (`withdraw`), or say why it stays."""
    if errors := withdraw(root, table, [row_name(root, table, r)], by)["errors"]:
        raise DbError("; ".join(errors))


def _unbraced(s: str) -> str:
    """A row's name as it is stored: no braces, and NFD however it was typed."""
    return unicodedata.normalize("NFD", s.replace("{", "").replace("}", ""))


def named(root: Path, table: str, rows: list[dict]) -> list[dict]:
    """Rows with the name each is asked for by, first."""
    return [{"row": row_name(root, table, r), **r} for r in rows]


def _late(c: Copy, table: str, rows: list[dict]) -> frozenset[str]:
    """The columns this database lacks and none of these rows has a use for: not written."""
    return frozenset(x for t, x, *_ in _ADDED if t == table and f"{t}.{x}" in c.lacks
                     and not any(r.get(x) for r in rows))


def _insert(table: str, rows: list[dict], late: frozenset[str] = frozenset()) -> list[str]:
    """The words before their spellings, which the database checks point at a row."""
    cols, out = tuple(x for x in ("book", *columns(table)) if x not in late), []
    for some in ([r for r in rows if not r.get("word")], [r for r in rows if r.get("word")]):
        for i in range(0, len(some), 500):
            vals = ",\n".join("(" + ", ".join(_q(_cell(c, r[c])) for c in cols) + ")"
                              for r in some[i:i + 500])
            out.append(f"insert into `{table}` ({', '.join(f'`{c}`' for c in cols)}) values "
                       f"{vals};")
    return out


def _cell(col: str, v: str) -> str | None:
    return None if col == "word" and not v else v


def _where(table: str, r: dict) -> str:
    return " and ".join(f"`{c}` = {_q(r[c])}" for c in ("book", *TABLES[table].key))


def _update(table: str, r: dict, late: frozenset[str] = frozenset()) -> str:
    sets = ", ".join(f"`{c}` = {_q(_cell(c, r[c]))}"
                     for c in (*TABLES[table].answer, *_SHARED) if c not in late)
    return f"update `{table}` set {sets} where {_where(table, r)};"


def renamed(root: Path, old: str, new: str) -> int:
    """Each ruling, of any book, that names an entry by its identity now names it `new`, in
    its `seen` too. Whose it is and who has read it stay, since the answer does. How many
    rule for it."""
    if not _there(home(root)):
        return 0
    with _alone(root) as d:
        c = _fresh(d)
        rows = [r for b in books(root) for r in c.of("entity_link", b)]
        n = sum(r["entity"] == old for r in rows)
        now = [{**r, "entity": new if r["entity"] == old else r["entity"],
                "seen": " ".join(sorted(new if i == old else i for i in r["seen"].split()))}
               for r in rows if old in (r["entity"], *r["seen"].split())]
        if now:
            late = _late(c, "entity_link", now)
            _put(d, [_update("entity_link", r, late) for r in now],
                            f"{old} is {new}", "ed")
            _reread(d)
    return n


# --- rows named one by one ---------------------------------------------------------

def _named(c: Copy, root: Path, table: str, names: list[str]) -> tuple[list[dict], list[str]]:
    """The rows `names` name, and why each of the rest names none. Read off the table, not
    the book: a ruling on a word the text no longer has must still be reachable."""
    by_name = {row_name(root, table, r): r for r in c.of(table, layout.stem(root))}
    rows, errors = [], []
    for n in names:
        n = _unbraced(n.strip())
        if n in by_name:
            rows.append(by_name[n])
        else:
            errors.append(f"{table} {n}: no such row")
    return rows, errors


def _settled(c: Copy, root: Path, ruled: set[tuple[str, str]]) -> list[str]:
    """What takes out every doubt about rows the editor has now ruled."""
    return [f"delete from `{DOUBT}` where {_where(DOUBT, r)};"
            for r in c.of(DOUBT, layout.stem(root))
            if (r["about"], _unbraced(r["named"])) in ruled]


def ratify(root: Path, table: str, names: list[str], commit: bool = True) -> dict:
    """The editor's yes to rows as they stand, and to what `seen` keeps as it is now; who
    proposed each stays."""
    seen = seen_by(root)
    with _alone(root) as d:
        c = _fresh(d)
        rows, errors = _named(c, root, table, names)
        doubts = _settled(c, root, {(table, row_name(root, table, r)) for r in rows})
        rows = [new for r in rows if (new := {**r, "review": "ed", **(
            {"seen": seen(table, r) or r["seen"]} if table in SEEN and r["seen"] else {})}) != r]
        done = bool(commit and (rows or doubts) and not errors)
        if done:
            _put(d, [*doubts, *(_update(table, r, _late(c, table, rows)) for r in rows)],
                            f"ratify {layout.stem(root)} {table} {len(rows)}", "ed")
            _reread(d)
    return {"ratified": len(rows), "errors": errors, "committed": done}


def review(root: Path, by: str, table: str, names: list[str], commit: bool = True) -> dict:
    """Mark the rows named as read over by `by`, a coordinator (`read_over`). One the editor
    has ratified stays theirs."""
    with _alone(root) as d:
        c = _fresh(d)
        rows, errors = _named(c, root, table, names)
        rows = [{**r, "review": by} for r in rows if r["review"] not in ("ed", by)]
        done = bool(commit and rows and not errors)
        if done:
            _put(d, [_update(table, r, _late(c, table, rows)) for r in rows],
                            f"review {layout.stem(root)} {table} {len(rows)}", by)
            _reread(d)
    return {"reviewed": len(rows), "errors": errors, "committed": done}


def read_over(root: Path, by: str, rows: dict[str, list[dict]], says: list[dict],
              round_: str = "", commit: bool = True) -> dict:
    """What a coordinator says of rows it has read, all of it or none: each named `right` or
    `drop` (taken out), and each in `rows` changed to that, or put in where there was none.
    A row nobody names stays unread. A `doubt` in `rows` leaves its row for the editor."""
    if by == "ed" or not MAKER.fullmatch(by):
        raise DbError(f"--by {by!r}: `model:NAME`, whoever read them. The editor's is "
                      "`ruling answer`")
    errors: list[str] = []
    by_table: dict[str, dict[str, list[str]]] = {"right": {}, "drop": {}}
    for v in says:
        if v.get("says") not in by_table or v["table"] not in TABLES:
            errors.append(f"{v['table']} {v.get('row', '')}: says {v.get('says', '')!r} of a "
                          "row of a table, `right` or `drop`; a change is a row in a table "
                          "of its own")
        else:
            by_table[v["says"]].setdefault(v["table"], []).append(v["row"])
    with _alone(root) as d:
        c, book = _fresh(d), layout.stem(root)
        for t, names in by_table["right"].items():
            for r in _named(c, root, t, names)[0]:
                if r["by"] == by and r["review"] == UNREAD:
                    errors.append(f"{t} {row_name(root, t, r)}: {by} wrote it, so somebody "
                                  "else reads it")
        # A doubt's row was read to doubt it.
        for x in rows.get(DOUBT, ()):
            if any(r["review"] == UNREAD and r["by"] != by and row_name(root, x["about"], r)
                   == _unbraced(x["named"]) for r in c.of(x["about"], book)):
                by_table["right"].setdefault(x["about"], []).append(x["named"])
        done = {"right": 0, "changed": 0, "dropped": 0}
        for now in (False, True):               # every part tried before any is written
            if now and (errors or not commit):
                break
            if rows:
                got = write(root, rows, by, round_, commit=now, put=True, read=True)
                errors += got["errors"]
                done["changed"] = got["new"] + got["changed"] + got["same"]
            for t, names in by_table["right"].items():
                got = review(root, by, t, names, commit=now)
                errors += got["errors"]
                done["right"] += 0 if now else got["reviewed"]
            for t, names in by_table["drop"].items():
                got = withdraw(root, t, names, by, commit=now)
                errors += got["errors"]
                done["dropped"] += 0 if now else got["withdrawn"]
    return {**done, "errors": errors, "committed": bool(commit and not errors)}


def withdraw(root: Path, table: str, names: list[str], by: str, commit: bool = True) -> dict:
    """Take rows out, so that their questions are asked again. The history keeps them."""
    if not MAKER.fullmatch(by):
        raise DbError(f"--by {by!r}: `ed`, or `model:NAME`")
    with _alone(root) as d:
        c = _fresh(d)
        rows, errors = _named(c, root, table, names)
        errors += [f"{table} {row_name(root, table, r)}: ratified, so only the editor "
                   "withdraws it"
                   for r in rows if r["review"] == "ed" and by != "ed"]
        if table == "dictionary":
            gone = {r["form"] for r in rows}
            errors += [f"dictionary {row_name(root, table, r)} is a spelling of {r['word']}: "
                       "withdraw it too, or change its word"
                       for r in c.of(table, layout.stem(root))
                       if r["word"] in gone and r["form"] not in gone]
            errors += [f"dictionary {row_name(root, table, r)} is the same word as another "
                       "book's: change that row's same_as first" for r in rows
                       if r["form"] in _elsewhere(c, layout.stem(root))[1]]
        gone = {key(table, r) for r in rows}
        if rows and (why := clash(table, [r for r in c.of(table, layout.stem(root))
                                          if key(table, r) not in gone],
                                  _plates(root, table))):
            errors.append(f"{table}: {why}")
        rows.sort(key=lambda r: not r.get("word"))              # spellings before their word
        done = bool(commit and rows and not errors)
        if done:
            _put(d, [f"delete from `{table}` where {_where(table, r)};" for r in rows],
                            f"withdraw {layout.stem(root)} {table} {len(rows)}", by)
            _reread(d)
    return {"withdrawn": len(rows), "errors": errors, "committed": done}


def copy_without(root: Path, other: Path, refs: set[str]) -> None:
    """Copy the database to where the text at `other`, a copy of this one, looks for its
    own, without any row about a place on these pages."""
    copy_less(root, other, [(t, r) for t in TABLES for r in stored(root, t)
                            if any(ref_of_line(r[k]) in refs for k in TABLES[t].key)])


def copy_less(root: Path, other: Path, gone: list[tuple[str, dict]], issues_too: bool = False
              ) -> None:
    """Copy the database to where the text at `other`, a copy of this one, looks for its
    own, without these rows, each with its table. **Nor any issue**: a second reader who sees
    what the first found is no second reader. `issues_too` keeps them, for who is a first one."""
    from . import issues
    with _alone(root) as d:
        shutil.copytree(d, home(other), ignore=shutil.ignore_patterns("harness.lock"))
    if not issues_too and issues.there(home(other)):
        _sql(home(other), _commit([f"delete from `{t}`;" for t in issues.TABLES],
                                  "leave the issues out", "harness"))
    if gone:
        gone = sorted(gone, key=lambda x: not x[1].get("word"))   # a spelling before its word
        _sql(home(other), _commit([f"delete from `{t}` where {_where(t, r)};"
                                   for t, r in gone], "leave out what is asked again",
                                  "harness"))


def log(root: Path, table: str, name: str) -> list[dict]:
    """What one row has said, oldest first, one entry a change."""
    t = TABLES[table]
    name = _unbraced(name)
    with _alone(root) as d:
        got = _entries(d, root, table, name)
        cut = _sql(d, "select l.commit_order n, a.parent_hash p, database() db from dolt_log l "
                      "join dolt_commit_ancestors a on a.commit_hash = l.commit_hash "
                      f"where l.message = {_q(_CHANGED)};")
        if cut:                                 # before it, Dolt shows no `status`: ask there
            got = _entries(d, root, table, name, f"{cut[0]['db']}/{cut[0]['p']}") + [
                r for r in got if r["commit_order"] >= cut[0]["n"]]
    out = []
    for r in got:
        side = "from" if r["diff_type"] == "removed" else "to"
        row = {c: r.get(f"{side}_{c}") or "" for c in (*t.key, *t.answer, *_SHARED)}
        if row_name(root, table, row) == name:
            out.append({"date": r["date"][:19], "did": r["diff_type"],
                        **{c: row[c] for c in (*t.answer, *_SHARED)}, "in": r["message"]})
    return out


def _entries(d: Path, root: Path, table: str, name: str, at: str = "") -> list[dict]:
    """The changes that may be one row's, in the database or as it stood at the commit `at`:
    with `status` for `review`, blank for a column it had not yet, none for a table."""
    t, first = TABLES[table], TABLES[table].key[0]
    use, shown = f"use `{at}`; " if at else "", {c: c for c in (*t.key, *t.answer, *_SHARED)}
    if at:
        had = {r["c"] for r in _sql(d, use + _COLUMNS) if r["t"] == table}
        if not had:
            return []
        shown = {c: x for c in shown if (x := "status" if c == "review" else c) in had}
    sel = ", ".join(f"d.`{side}_{x}` as `{side}_{c}`"
                    for side in ("to", "from") for c, x in shown.items())
    return _sql(d, use + f"select d.diff_type, l.date, l.message, l.commit_order, {sel} from "
                  f"`dolt_diff_{table}` d join dolt_log l on l.commit_hash = d.to_commit where "
                  f"coalesce(d.to_book, d.from_book) = {_q(layout.stem(root))} "
                + (f"and substring_index(coalesce(d.to_{first}, d.from_{first}), '/', 1) = "
                   f"{_q(name.split('/')[0])} "
                   if first in _PLACES else "") + "order by l.commit_order, l.date;")


# --- rounds --------------------------------------------------------------------------

def set_round(root: Path, id_: str, by: str = "harness", commit: bool = True,
              **cells) -> dict:
    """Open a round (`what`), or say what kept going wrong in it (`faults`)."""
    if not re.fullmatch(r"[\w.-]+", id_):
        raise DbError(f"round {id_!r}: letters, digits, `.`, `_` and `-`")
    given = {k: v for k, v in cells.items() if v is not None}
    if bad := next((k for k, v in given.items() if "|" in str(v) or "\n" in str(v)), ""):
        raise DbError(f"{bad} holds a | or a line break, which a batch cannot")
    with _alone(root) as d:
        c = _fresh(d)
        was = next((r for r in c.rounds if r["id"] == id_), None)
        if was is None and not given.get("what"):
            raise DbError(f"no round {id_!r}: --what says what it is and opens it")
        row = {"id": id_, "what": "", "faults": "", **(was or {}), **given}
        done = commit and row != was
        if done:
            _put(d, [f"replace into `round` ({', '.join(_ROUND)}) values "
                             f"({', '.join(_q(row[c]) for c in _ROUND)});"],
                            f"{'faults of' if was else 'open'} round {id_}", by)
            _reread(d)
    return {**row, "committed": bool(done)}


def in_round(root: Path, id_: str) -> dict[str, list[dict]]:
    """This book's rows that a round put in or changed, by table, as they stand now."""
    book = layout.stem(root)
    with _alone(root) as d:
        c = _fresh(d)
        if id_ not in {r["id"] for r in c.rounds}:
            raise DbError(f"no round {id_!r}")
        keys = _by_round(d).get(id_, set())
        return {t: got for t in TABLES
                if (got := [r for r in c.of(t, book) if (t, book, key(t, r)) in keys])}


def _by_round(d: Path) -> dict[str, set[tuple[str, str, tuple[str, ...]]]]:
    """`{round: the (table, book, key) of every row it put in or changed}`, off the message
    each batch was committed with."""
    has = {t: x for t, x in TABLES.items() if t not in _fresh(d).lacks}
    got = _answers(d, "\n".join(
        f"select distinct l.message, d.to_book, {', '.join(f'd.`to_{c}`' for c in x.key)} from "
        f"`dolt_diff_{t}` d join dolt_log l on l.commit_hash = d.to_commit "
        "where l.message like 'round %' and d.to_book is not null;" for t, x in has.items()))
    out: dict[str, set] = {}
    for (t, x), rows in zip(has.items(), got, strict=True):
        for r in rows:
            out.setdefault(r["message"][6:].split(":")[0], set()).add(
                (t, r["to_book"], key(t, {c: r[f"to_{c}"] for c in x.key})))
    return out
