"""The rulings in one Dolt database for the workspace, and the markdown files git holds.

A ruling is one answer about a book, so the book is in every key. Each table has its own
columns (`TABLES`), and each row also says who made it (`by`), who has read it over
(`review`), and why (`note`). The design is
`docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`.

    a batch of rows -> the database (`rulings/.dolt`, not in git) -> every reader
                    -> one markdown file a table and book, git's copy

**Everything goes through the `dolt` command, one caller at a time** (`_alone`): Dolt shuts
out a second process, so callers queue on a lock file. A batch is one transaction and one
Dolt commit under its maker's name, in whole or not at all.

**A file is only ever the database's copy.** The database remembers what it last wrote in each
(`written`). A file holding anything else was edited, or belongs to another git commit, and
every write stops until someone says which side is right (`differences`, `load`).

**Every reader reads the database** (`stored`), in one query a run (`_copy`): the pages, the
word lists, the reading view. A clone without one reads the files (`rulings.stored`).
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
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from . import layout
from .atomic import write_atomic
from .refs import ref_of_line
from .rulings import DIR, UNREAD, Malformed, check_row, clash, seen_now, stands

#: Who may make a row; only a file's may be older (`rulings.MADE_BY`).
MAKER = re.compile(r"ed|model:[^\s:|]+")
#: The tables that keep a fingerprint of the text judged, taken when a row is written, so
#: that `tei rulings` lists one whose text has changed since. A `band` keeps its own, which
#: whoever ruled it was shown (`tei blocks`).
FINGERPRINTED = ("page_join", "line_swap", "note_runover")
#: The key columns that say where a row stands, not what.
_PLACES = ("line", "first", "second", "last", "page", "box", "src")


class DbError(ValueError):
    """What the database refused, or why it could not be asked."""


class Table(NamedTuple):
    key: tuple[str, ...]            # what the row judges, beside its book
    answer: tuple[str, ...]
    head: str                       # the prose a new file opens with


TABLES = {
    "language": Table(("form",), ("lang",), """\
# Languages: one ruling per form

Which language each native form is in, wherever this book prints it. `lang` is a code from
`harness/langs.py`; several, space-separated, for a word of each (the page says `mul`);
`und` where the book names no language for it; `mul` for a word used across the region's
languages and owned by none; `none` for a form that is not foreign at all. `note` quotes
what decided it."""),
    "dictionary": Table(("form",), ("word", "gloss", "description"), """\
# Dictionary: what each form means

`word` is blank, or names the form this one is a spelling of, whose own `word` is blank.
`gloss` is what the page prints for the form, in the book's own words; `description` says
what the form is, in the row-writer's. A spelling with neither has its word's."""),
    "language_here": Table(("line", "form"), ("lang",), """\
# Languages: one ruling per place

A form ruled on one line apart from its row in `language.md`, or one only its places can be
ruled for. `line` is the line's `@ID` in `gt/ocr/`. Wins over the form's row and over an
entity alias's language."""),
    "compound": Table(("form",), ("part",), """\
# Compounds set half in English

`part` is the piece of a printed compound that is not native, a hyphen-joined prefix or
suffix; the page, the language rulings and the lexicon see the rest. `none` records a
compound read as wholly native, so it is not asked about again. Moves no rank."""),
    "entity_link": Table(("line", "form"), ("entity",), """\
# What one occurrence of an entity's form means

Where no rule may say: the alias is `auto: no`, several entries claim it, or the form stands
inside a longer native name. `form` is as the page sets it, on the line it starts on.
`entity` is the entry the occurrence names, or `none`. An entry links at the row's rank
(`#llm` proposed, `#gt` ratified); `none` leaves the word bare. A form inside a longer
native name takes `none` only."""),
    "misprint": Table(("line", "printed"), ("corrected",), """\
# The source's own errors, corrected

`printed` must stand once on its line. The page keeps the print in `<sic>` and sets the
correction beside it in `<corr>` at the row's rank; the reading view shows the correction
with a lettered note giving the printed reading. A recognizer's misread is not a misprint:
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
witness for its turn, so `harness tei gaps` lists it until the turn is ruled."""),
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
alone calls `fresh`; `harness tei gaps` lists the rest. A `MainZone-Other` element runs
across a turn only by this table: the same kind on both pages (`band.md`) and the turn ruled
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
two ways, or one quoted in another author's notation. `lexicon conflicts` marks it and
`tei validate` no longer asks about its lookalikes, on that line alone. `note` says how it
is known."""),
    "figure_number": Table(("page", "box"), ("number",), """\
# Figure numbers a caption cannot give

For a leaf the printer set his own way, where the rule that pairs a picture with its caption
goes wrong. `box` is a picture's zone in `gt/fig/`; a figure in several boxes has a row for
each. `number` is the figure's, or `none` for artwork the book numbers nowhere. A number here
replaces whatever the rule gave it. `note` says what the rule saw."""),
    "editorial_note": Table(("page", "src", "after"), ("says",), """\
# The editor's notes in the English

Set inline in a translation, where each applies: `src` is the unit's digest
(`translation units`), `after` the English the note follows, blank for the unit's end.
`says` is the note. The editor's own shows as `Ed.`, a model's as `Ed?` until ratified. If a
revision of the English loses the phrase the note goes to the unit's end, and `translation
check` lists it."""),
}
_SHARED = ("by", "review", "note")
_ROUND = ("id", "what", "faults")
_ROUND_HEAD = """\
# Rounds: each dispatch of agents

`faults` is what kept going wrong, as whoever read the round over found it. Who read which
row is the row's own `review`."""

_BASE = """
create table if not exists `written` (file varchar(255) primary key, sha varchar(64) not null);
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


def _bring_up(d: Path) -> bool:
    """An older database's tables in today's shape; whether any was not."""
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
    return bool(old)


def _schema() -> str:
    out = [_BASE]
    for name, t in TABLES.items():
        cols = ["book varchar(60) not null"]
        cols += [f"`{c}` varchar(255) not null" for c in t.key]
        for c in t.answer:
            cols.append("word varchar(255)" if c == "word" else f"`{c}` text not null")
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
    return _top_of((layout.workspace_root(root) or Path(root)).resolve())


def home(root: Path) -> Path:
    return _top(root) / DIR


def _books(root: Path) -> dict[str, Path]:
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
    if not (d / ".dolt").is_dir():
        raise _none_at(d)
    with _MINE:                                 # this process's threads, then every other's
        if d in _HOLDING:                       # a write reads the text, which reads rulings
            yield d
            return
        with open(d / ".dolt" / "harness.lock", "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            _HOLDING.add(d)
            try:
                yield d
            finally:
                _HOLDING.discard(d)


def _none_at(d: Path) -> DbError:
    return DbError(f"no rulings database at {d}: `harness ruling create --commit` makes it "
                   "and fills it from the files")


_MINE = threading.RLock()
_HOLDING: set[Path] = set()


#: Dolt otherwise reports its use to its makers, from a process it leaves behind.
_ENV = {**os.environ, "DOLT_DISABLE_EVENT_FLUSH": "true"}


def _answers(d: Path, text: str) -> list[list[dict]]:
    """The rows of each statement of `text`. One that fails leaves nothing written."""
    try:
        got = subprocess.run(["dolt", "sql", "-r", "json"], cwd=d, input=text, text=True,
                             encoding="utf-8", capture_output=True, check=False, env=_ENV)
    except FileNotFoundError:
        raise DbError(f"the rulings are in a Dolt database, {d}, and `dolt` is not "
                      "installed") from None
    if got.returncode != 0:
        why = (got.stderr.strip() or got.stdout.strip()).splitlines()
        raise DbError(why[-1] if why else "dolt failed and said nothing")
    return [json.loads(ln).get("rows", []) for ln in got.stdout.splitlines() if ln.strip()]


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


def create(root: Path) -> bool:
    """Make the database, or bring one up to date: the tables it lacks, and an older one's
    columns. True if it was not there."""
    d = home(root)
    new = not (d / ".dolt").is_dir()
    if new:
        d.mkdir(parents=True, exist_ok=True)
        got = subprocess.run(["dolt", "init", "--name", "harness", "--email",
                              "harness@example.invalid"], cwd=d, capture_output=True,
                             text=True, check=False, env=_ENV)
        if got.returncode != 0:
            raise DbError(got.stderr.strip() or got.stdout.strip())
    with _alone(root):
        moved = _bring_up(d)
        _sql(d, _schema())
        if _sql(d, "select table_name from dolt_status;"):
            _sql(d, "call dolt_commit('-Am', 'tables');")
        if moved:
            c = _fresh(d)
            _put(d, root, [p for p, s in _states(c, root) if s == "behind"])
    return new


def _order(table: str, r: dict) -> tuple:
    return tuple([int(n) if n.isdigit() else n for n in re.split(r"(\d+)", r[c])]
                 if c in _PLACES else r[c] for c in TABLES[table].key)


# --- the copy a run reads ----------------------------------------------------------------

@dataclass
class Copy:
    """Every row of the database, taken in one query, and what each file last held."""
    token: bytes
    rows: dict[tuple[str, str], list[dict]]              # by table and book, in file order
    rounds: list[dict]
    written: dict[str, str]
    seen_whole: set[str] = field(default_factory=set)    # the books `_never_read` has passed
    digests: dict[tuple[str, str], bytes] = field(default_factory=dict)

    def of(self, table: str, book: str) -> list[dict]:
        return self.rows.get((table, book), [])


_COPIES: dict[Path, Copy] = {}
#: The databases whose copy stays as it is until `pinned` exits, else None.
_PINNED: set[Path] | None = None


def _token(d: Path) -> bytes | None:
    """What Dolt changes on every write and on no read; None where there is no database."""
    try:
        return (d / ".dolt" / "noms" / "manifest").read_bytes()
    except FileNotFoundError:
        return b"" if (d / ".dolt").is_dir() else None


def _take(d: Path) -> Copy:
    """The whole database as it stands. The caller holds it (`_alone`)."""
    token = _token(d) or b""
    asked = [f"select {', '.join(f'`{c}`' for c in ('book', *columns(t)))} from `{t}`;"
             for t in TABLES]
    try:
        got = _answers(d, "\n".join([*asked, "select * from `round` order by id;",
                                     "select * from `written`;"]))
    except DbError as e:
        raise DbError(f"{e}: `harness ruling create --commit` brings an older database up to "
                      "date") from None
    rows: dict[tuple[str, str], list[dict]] = {}
    for table, part in zip(TABLES, got, strict=False):
        cols = ("book", *columns(table))
        for r in part:
            rows.setdefault((table, r["book"]), []).append({c: r.get(c) or "" for c in cols})
    for (table, _), part in rows.items():
        part.sort(key=lambda r, t=table: _order(t, r))
    return Copy(token, rows, [{c: r.get(c, "") for c in _ROUND} for r in got[-2]],
                {r["file"]: r["sha"] for r in got[-1]})


def _fresh(d: Path) -> Copy:
    """The database as it stands, whatever is pinned: what a write works from, holding it."""
    c = _COPIES.get(d)
    if c is None or c.token != _token(d):
        c = _take(d)
        if _PINNED is None or d not in _PINNED:
            _COPIES[d] = c
    return c


def _copy(root: Path) -> Copy | None:
    """The run's copy, taken again when the database has changed; None where there is no
    database. Inside `pinned` it changes only by this process's own writes."""
    d = home(root)
    if _PINNED is not None and d in _PINNED:
        return _COPIES[d]
    if (token := _token(d)) is None:
        return None
    if (c := _COPIES.get(d)) is None or c.token != token:
        with _alone(root):
            c = _fresh(d)
    if _PINNED is not None:
        _PINNED.add(d)
    return c


@contextmanager
def pinned() -> Iterator[None]:
    """One run, one set of rulings: agents write while a book is built. Re-entrant."""
    global _PINNED
    before, _PINNED = _PINNED, set() if _PINNED is None else _PINNED
    try:
        yield
    finally:
        _PINNED = before


def copies(root: Path) -> dict[Path, Copy]:
    """The run's copy, to hand to a worker process (`adopt`)."""
    return {home(root): c} if (c := _copy(root)) else {}


def adopt(given: dict[Path, Copy]) -> None:
    """Read from the copies another process took, for as long as this one is `pinned`."""
    _COPIES.update(given)
    if _PINNED is not None:
        _PINNED.update(given)


def _never_read(c: Copy, root: Path) -> None:
    """Refuse a book with a file of rows the database never read or wrote: a table or a book
    newer than it, which would else read as no rulings at all."""
    book = layout.stem(root)
    if book in c.seen_whole:
        return
    for path, (_, b) in _files(root).items():
        if b == book and _rel(root, path) not in c.written and _split(path)[1]:
            raise DbError(f"{_rel(root, path)}: the rulings database has never read it. "
                          "`harness ruling create --commit` does")
    c.seen_whole.add(book)


def stored(root: Path, table: str) -> list[dict] | None:
    """This book's rows of one table, for every reader; None where there is no database, and
    the file is read instead (`rulings.stored`)."""
    if (c := _copy(root)) is None:
        return None
    _never_read(c, root)
    return c.of(table, layout.stem(root))


def digest(root: Path, table: str) -> bytes | None:
    """What a cache of anything read from `table` is keyed on; None with no database."""
    if (rows := stored(root, table)) is None:
        return None
    known, at = _COPIES[home(root)].digests, (table, layout.stem(root))
    if at not in known:
        known[at] = hashlib.sha256(repr([tuple(r.values()) for r in rows]).encode()).digest()
    return known[at]


def read(root: Path, table: str) -> list[dict]:
    """This book's rows of one table, in the order its file holds them."""
    return [dict(r) for r in _made(root).of(table, layout.stem(root))]


def rounds(root: Path) -> list[dict]:
    """The rounds, each with how many of its rows stand in any book and how many of those
    nobody has read over."""
    c = _made(root)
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
    c = _copy(root)
    return sum(r["review"] == UNREAD for t in TABLES
               for r in c.of(t, layout.stem(root))) if c else 0


def _made(root: Path) -> Copy:
    if (c := _copy(root)) is None:
        raise _none_at(home(root))
    return c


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
            shutil.copytree(d / ".dolt", to / ".dolt")
        before = _token(to)
        got = _sql(to, sql + ";")
        if _token(to) != before:
            raise DbError("a query only reads: that one would have written, and nothing has "
                          "been changed")
    books = _books(root)
    cols = list(dict.fromkeys(c for r in got for c in r))        # dolt leaves a null out
    return [{c: (key_of(v, books.get(r.get("book", ""), root)) or v)
             if (v := r.get(c, "")) and c in _FORMS else v for c in cols} for r in got]


# --- a batch file, its forms named by key ---------------------------------------

def _asked(table: str) -> tuple[str, ...]:
    """The answer columns whoever rules fills in; the rest the harness does."""
    return tuple(c for c in TABLES[table].answer
                 if c != "seen" or table not in FINGERPRINTED)


def _which(cols: tuple[str, ...]) -> str:
    for name, t in TABLES.items():
        rest, asked = [c for c in cols[len(t.key):] if c != "note"], _asked(name)
        if cols[:len(t.key)] == t.key and (rest or not asked) and (
                rest == [c for c in asked if c in rest]):
            return name
    shapes = "; ".join(" | ".join((*t.key, *_asked(n), "note")) for n, t in TABLES.items())
    raise Malformed(f"header {' | '.join(cols)!r} is no table this takes: {shapes}")


def _cells(line: str) -> list[str]:
    line = line.strip().removeprefix("|").removesuffix("|")
    return [unicodedata.normalize("NFD", c.strip()) for c in line.split("|")]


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


def parse(root: Path, paths: list[Path]) -> tuple[dict[str, list[dict]], list[str]]:
    """Agents' batch files as rows by table, every key made the form it names, and why each
    row that could not be is refused. A row holds only the columns its table had."""
    from .text import held
    with held():
        return _parse(root, paths)


def _parse(root: Path, paths: list[Path]) -> tuple[dict[str, list[dict]], list[str]]:
    from .names import expand
    from .rulings import _book_text, unprinted, unquoted
    book = _book_text(root)
    rows: dict[str, list[dict]] = {}
    errors: list[str] = []
    for p in map(Path, paths):
        for cols, body in _tables(p.read_text(encoding="utf-8")):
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
                for c in ("gloss", "description", "note"):
                    if c in r and table != "editorial_note":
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


def name_forms(root: Path, table: str, r: dict) -> None:
    """Make each form a batch's row names by key the form it names."""
    from .names import expand, form, on_line

    def text(name: str, line=None, allowed: str = "") -> str:
        e = expand(name, root, line=line, allowed=allowed)
        if e.refused:
            raise ValueError("; ".join(e.refused))
        return e.text
    page = ref_of_line(r["line"]) if "line" in r else ""
    if "line" in r and not page:
        raise ValueError(f"line {r['line']!r} does not say its page")
    if "form" in r:
        r["form"] = (on_line(root, page, r["line"], r["form"]) if page
                     else form(root, r["form"]))
    if table == "dictionary" and r.get("word"):
        r["word"] = form(root, r["word"])
    elif table == "hyphen":
        r["word"] = text(r["word"])
    elif table == "misprint":
        r["printed"] = text(r["printed"], (page, r["line"]))
        r["corrected"] = text(r["corrected"], allowed=r["printed"])
    elif table == "editorial_note":
        # Either may quote the English it stands in.
        english = _unit(root, r)
        for c in ("after", "says", "note"):
            if r.get(c):
                r[c] = text(" ".join(r[c].split()), allowed=english)


def _unit(root: Path, r: dict) -> str:
    """The English an editor's note stands in, as it is now."""
    from .translation import lookup
    english = lookup(root, r["page"]) or {}
    if r["src"] not in english:
        raise ValueError(f"{r['page']}: no English filed under {r['src']}")
    return english[r["src"]]


def misprint_lines(root: Path, ref: str, printed: str) -> list[dict]:
    """The page's lines that print a string, each with how often. **Read as the edition
    sets them** (`generate.page_blocks`), which is what a misprint is matched against: a
    word broken across a line end is whole on the line it starts on, and the line after no
    longer holds its second half («спу-» / «скающемся», 1-031)."""
    from .generate import page_blocks
    ids = {r["index"]: r.get("line_id") or "" for r in _page(root, ref)}
    recs = [{"line": ids.get(i, ""), "index": i, "text": unicodedata.normalize("NFD", t)}
            for _, rows in page_blocks(ref, root)[0] for i, t in rows]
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
    for line in at:
        ref = ref_of_line(line)
        if not ref:
            return f"line {line!r} does not say its page"
        if line.startswith("fig:") and table != "as_printed":
            return f"{line}: a caption takes a row of as_printed alone"
        if not line.startswith("fig:") and line not in {
                x.get("line_id") for x in _page(root, ref)}:
            return f"{ref} has no line {line}"
    if table == "as_printed" and not stands(root, r["line"], r["form"]):
        return f"{r['line']} does not print {r['form']}"
    if table == "figure_number":
        from .figures import crop_keys, figure_boxes
        if r["box"] not in {k for f in figure_boxes(r["page"], root) for k in crop_keys(f)}:
            return f"{r['page']} has no picture box {r['box']}"
    if table == "editorial_note" and r["after"]:
        from .translation import end_of
        if end_of(_unit(root, r), r["after"]) < 0:
            return f"{r['page']}: {r['after']!r} is not in that unit's English"
    if table == "misprint":
        got = next((x for x in misprint_lines(root, ref_of_line(r["line"]), r["printed"])
                    if x["line"] == r["line"]), None)
        if (n := got["times"] if got else 0) != 1:
            return (f"{r['line']} prints {r['printed']!r} {n} times; a misprint names a "
                    "string that stands once")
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
    if bad := next((c for c in columns(table) if "|" in r[c] or "\n" in r[c]), ""):
        return f"{bad} holds a | or a line break, which the file cannot"
    return ""


def _bad_words(rows: dict[tuple, dict], touched: set[tuple],
               ruled: set[str] | None = None) -> dict[tuple, str]:
    """What is wrong with the dictionary once `touched` is in it. `ruled` is every form with
    a language, not asked about where it is None."""
    out = {}
    named = {r["word"] for r in rows.values() if r["word"]}
    for k in touched & set(rows):
        r = rows[k]
        head = rows.get((r["word"],))
        if ruled is not None and r["form"] not in ruled:
            out[k] = "no language is ruled for it in this book: rule that first"
        elif not (r["word"] or r["gloss"] or r["description"] or r["form"] in named):
            out[k] = "the row says nothing: give a word, a gloss or a description"
        elif r["word"] == r["form"]:
            out[k] = "its word is itself: leave word blank"
        elif r["word"] and head is None:
            out[k] = f"its word {r['word']} has no row here: add it in the same batch"
        elif head and head["word"]:
            out[k] = f"its word {r['word']} is itself a spelling of {head['word']}: name that"
        elif r["word"] and r["form"] in named:
            out[k] = "other forms name it as their word, so it cannot be a spelling"
    return out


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
          change: bool = False, commit: bool = True, put: bool = False) -> dict:
    """Put a batch in, whole or not at all.

    A row for a spot nobody has ruled goes in. The same answer again is no news. A
    different one is refused, unless this is a `change`, which must find a row there and
    may touch a ratified one only as `ed`. `put` is either, as the row is there or not.
    What `ed` writes is reviewed by `ed`; any other write is one nobody has read over."""
    if not MAKER.fullmatch(by):
        raise DbError(f"--by {by!r}: `ed`, or `model:NAME`")
    book, review_ = layout.stem(root), "ed" if by == "ed" else UNREAD
    rep: dict = {"new": 0, "changed": 0, "same": 0, "errors": [], "elsewhere": [],
                 "committed": False}
    errors, sql = rep["errors"], []
    with _alone(root) as d:
        c = _fresh(d)
        _level(c, root)
        if round_ and round_ not in {r["id"] for r in c.rounds}:
            raise DbError(f"no round {round_!r}: `harness ruling round {round_} --what …` "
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
                was, what = after[t].get(k), f"{t} {_name(root, t, given)}"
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
                if t in FINGERPRINTED:
                    new["seen"] = seen_now(root, t, new)
                if why := _bad_row(t, new):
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
                    was[c] for c in TABLES[t].answer)      # there for its spellings' sake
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
                ruled |= set(alias_langs(alias_index(load(root))))
            for k, why in sorted(_bad_words(after["dictionary"], set(touched["dictionary"]),
                                            ruled).items()):
                r = after["dictionary"][k]
                errors.append(f"dictionary {_name(root, 'dictionary', r)}: {why}")
        if any(r["entity"] != "none" for r in rows.get("entity_link", ())):
            from .entities import load
            known = load(root)
            errors += [f"entity_link {_name(root, 'entity_link', r)}: no entry {r['entity']}"
                       for r in rows["entity_link"] if r["entity"] not in ("none", *known)]
        errors += [f"{t}: {why}" for t in asked
                   if touched[t] and (why := clash(t, list(after[t].values())))]
        for t in asked:
            new = [after[t][k] for k, there in touched[t].items() if not there]
            old = [after[t][k] for k, there in touched[t].items() if there]
            rep["new"] += len(new)
            rep["changed"] += len(old)
            sql += _insert(t, new) + [_update(t, r) for r in old]
        if new_forms := [k[0] for k, there in touched.get("language", {}).items() if not there]:
            rep["elsewhere"] = _sql(d, "select form, book, lang, review from language where "
                                       f"book <> {_q(book)} and form in "
                                       f"({', '.join(map(_q, new_forms))}) order by form, book;")
        if commit and sql and not errors:
            what = ", ".join(f"{t} {len(touched[t])}" for t in asked if touched[t])
            _sql(d, _commit(sql, f"{f'round {round_}: ' if round_ else ''}"
                                 f"{'change ' if change else ''}{book} {what}", by))
            _put_out(d, root, book, [t for t in asked if touched[t]])
            rep["committed"] = True
    return rep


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


def _name(root: Path, table: str, r: dict) -> str:
    """How a row is named on the command line: its key's cells with `/` between, a form or
    a word by its key."""
    from .names import key_of, keyed
    out = []
    for c in TABLES[table].key:
        v = r[c]
        if c == "form":
            v = key_of(v, root) or v
        elif c not in _PLACES:
            v = _unbraced(keyed(v, root))
        out.append(v)
    return "/".join(out)


def _unbraced(s: str) -> str:
    return s.replace("{", "").replace("}", "")


def named(root: Path, table: str, rows: list[dict]) -> list[dict]:
    """Rows with the name each is asked for by, first."""
    return [{"row": _name(root, table, r), **r} for r in rows]


def _insert(table: str, rows: list[dict]) -> list[str]:
    """The words before their spellings, which the database checks point at a row."""
    cols, out = ("book", *columns(table)), []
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


def _update(table: str, r: dict) -> str:
    sets = ", ".join(f"`{c}` = {_q(_cell(c, r[c]))}"
                     for c in (*TABLES[table].answer, *_SHARED))
    return f"update `{table}` set {sets} where {_where(table, r)};"


# --- rows named one by one ---------------------------------------------------------

def _named(c: Copy, root: Path, table: str, names: list[str]) -> tuple[list[dict], list[str]]:
    """The rows `names` name, and why each of the rest names none. Read off the table, not
    the book: a ruling on a word the text no longer has must still be reachable."""
    by_name = {_name(root, table, r): r for r in c.of(table, layout.stem(root))}
    rows, errors = [], []
    for n in names:
        n = _unbraced(n.strip())
        if n in by_name:
            rows.append(by_name[n])
        else:
            errors.append(f"{table} {n}: no such row")
    return rows, errors


def ratify(root: Path, table: str, names: list[str], commit: bool = True) -> dict:
    """The editor's yes to rows as they stand; who proposed each stays."""
    with _alone(root) as d:
        c = _fresh(d)
        _level(c, root)
        rows, errors = _named(c, root, table, names)
        rows = [{**r, "review": "ed"} for r in rows if r["review"] != "ed"]
        done = bool(commit and rows and not errors)
        if done:
            _sql(d, _commit([_update(table, r) for r in rows],
                            f"ratify {layout.stem(root)} {table} {len(rows)}", "ed"))
            _put_out(d, root, layout.stem(root), [table])
    return {"ratified": len(rows), "errors": errors, "committed": done}


def review(root: Path, by: str, table: str = "", names: list[str] | None = None,
           round_: str = "", commit: bool = True) -> dict:
    """Say that `by`, a coordinator, has read rows over: those named, or all a round put in
    or changed. One the editor has ratified stays theirs."""
    if by == "ed":
        raise DbError("--by ed: the editor's yes is `ruling ratify`")
    if not MAKER.fullmatch(by):
        raise DbError(f"--by {by!r}: `model:NAME`")
    book = layout.stem(root)
    with _alone(root) as d:
        c = _fresh(d)
        _level(c, root)
        errors: list[str] = []
        if round_:
            if round_ not in {r["id"] for r in c.rounds}:
                raise DbError(f"no round {round_!r}")
            keys = _by_round(d).get(round_, set())
            rows = [(t, r) for t in ([table] if table else TABLES)
                    for r in c.of(t, book) if (t, book, key(t, r)) in keys]
        else:
            named_, errors = _named(c, root, table, names or [])
            rows = [(table, r) for r in named_]
        kept = sum(r["review"] == "ed" for _, r in rows)
        rows = [(t, {**r, "review": by}) for t, r in rows if r["review"] not in ("ed", by)]
        done = bool(commit and rows and not errors)
        if done:
            _sql(d, _commit([_update(t, r) for t, r in rows],
                            f"review {book} {round_ or table} {len(rows)}", by))
            _put_out(d, root, book, list(dict.fromkeys(t for t, _ in rows)))
    return {"reviewed": len(rows), "ratified_already": kept, "errors": errors,
            "committed": done}


def withdraw(root: Path, table: str, names: list[str], by: str, commit: bool = True) -> dict:
    """Take rows out, so that their questions are asked again. The history keeps them."""
    if not MAKER.fullmatch(by):
        raise DbError(f"--by {by!r}: `ed`, or `model:NAME`")
    with _alone(root) as d:
        c = _fresh(d)
        _level(c, root)
        rows, errors = _named(c, root, table, names)
        errors += [f"{table} {_name(root, table, r)}: ratified, so only the editor "
                   "withdraws it"
                   for r in rows if r["review"] == "ed" and by != "ed"]
        if table == "dictionary":
            gone = {r["form"] for r in rows}
            errors += [f"dictionary {_name(root, table, r)} is a spelling of {r['word']}: "
                       "withdraw it too, or change its word"
                       for r in c.of(table, layout.stem(root))
                       if r["word"] in gone and r["form"] not in gone]
        rows.sort(key=lambda r: not r.get("word"))              # spellings before their word
        done = bool(commit and rows and not errors)
        if done:
            _sql(d, _commit([f"delete from `{table}` where {_where(table, r)};" for r in rows],
                            f"withdraw {layout.stem(root)} {table} {len(rows)}", by))
            _put_out(d, root, layout.stem(root), [table])
    return {"withdrawn": len(rows), "errors": errors, "committed": done}


def log(root: Path, table: str, name: str) -> list[dict]:
    """What one row has said, oldest first, one entry a change."""
    t = TABLES[table]
    name = _unbraced(name)
    with _alone(root) as d:
        got = _entries(d, root, table, name, "review")
        cut = _sql(d, "select l.commit_order n, a.parent_hash p, database() db from dolt_log l "
                      "join dolt_commit_ancestors a on a.commit_hash = l.commit_hash "
                      f"where l.message = {_q(_CHANGED)};")
        if cut:                                 # before it, Dolt shows no `status`: ask there
            got = _entries(d, root, table, name, "status", f"{cut[0]['db']}/{cut[0]['p']}") + [
                r for r in got if r["commit_order"] >= cut[0]["n"]]
    out = []
    for r in got:
        side = "from" if r["diff_type"] == "removed" else "to"
        row = {c: r.get(f"{side}_{c}") or "" for c in (*t.key, *t.answer, *_SHARED)}
        if _name(root, table, row) == name:
            out.append({"date": r["date"][:19], "did": r["diff_type"],
                        **{c: row[c] for c in (*t.answer, *_SHARED)}, "in": r["message"]})
    return out


def _entries(d: Path, root: Path, table: str, name: str, review_: str,
             at: str = "") -> list[dict]:
    """The changes that may be one row's, `review_` the column that said who had read it, in
    the database or as it stood at a commit."""
    t, first = TABLES[table], TABLES[table].key[0]
    sel = ", ".join(f"d.`{side}_{review_ if c == 'review' else c}` as `{side}_{c}`"
                    for side in ("to", "from") for c in (*t.key, *t.answer, *_SHARED))
    return _sql(d, (f"use `{at}`; " if at else "")
                + f"select d.diff_type, l.date, l.message, l.commit_order, {sel} from "
                  f"`dolt_diff_{table}` d join dolt_log l on l.commit_hash = d.to_commit where "
                  f"coalesce(d.to_book, d.from_book) = {_q(layout.stem(root))} "
                + (f"and coalesce(d.to_{first}, d.from_{first}) = {_q(name.split('/')[0])} "
                   if first in _PLACES else "") + "order by l.commit_order, l.date;")


# --- rounds --------------------------------------------------------------------------

def set_round(root: Path, id_: str, by: str = "harness", commit: bool = True,
              **cells) -> dict:
    """Open a round (`what`), or say what kept going wrong in it (`faults`)."""
    if not re.fullmatch(r"[\w.-]+", id_):
        raise DbError(f"round {id_!r}: letters, digits, `.`, `_` and `-`")
    given = {k: v for k, v in cells.items() if v is not None}
    if bad := next((k for k, v in given.items() if "|" in str(v) or "\n" in str(v)), ""):
        raise DbError(f"{bad} holds a | or a line break, which the file cannot")
    with _alone(root) as d:
        c = _fresh(d)
        _level(c, root)
        was = next((r for r in c.rounds if r["id"] == id_), None)
        if was is None and not given.get("what"):
            raise DbError(f"no round {id_!r}: --what says what it is and opens it")
        row = {"id": id_, "what": "", "faults": "", **(was or {}), **given}
        done = commit and row != was
        if done:
            _sql(d, _commit([f"replace into `round` ({', '.join(_ROUND)}) values "
                             f"({', '.join(_q(row[c]) for c in _ROUND)});"],
                            f"{'faults of' if was else 'open'} round {id_}", by))
            _put_out(d, root, "", ["round"])
    return {**row, "committed": bool(done)}


def in_round(root: Path, table: str, id_: str) -> list[dict]:
    """This book's rows that a round put in or changed, as they stand now."""
    book = layout.stem(root)
    with _alone(root) as d:
        keys = _by_round(d).get(id_, set())
        return [r for r in _fresh(d).of(table, book) if (table, book, key(table, r)) in keys]


def _by_round(d: Path) -> dict[str, set[tuple[str, str, tuple[str, ...]]]]:
    """`{round: the (table, book, key) of every row it put in or changed}`, off the message
    each batch was committed with."""
    got = _answers(d, "\n".join(
        f"select distinct l.message, d.to_book, {', '.join(f'd.`to_{c}`' for c in x.key)} from "
        f"`dolt_diff_{t}` d join dolt_log l on l.commit_hash = d.to_commit "
        "where l.message like 'round %' and d.to_book is not null;" for t, x in TABLES.items()))
    out: dict[str, set] = {}
    for (t, x), rows in zip(TABLES.items(), got, strict=True):
        for r in rows:
            out.setdefault(r["message"][6:].split(":")[0], set()).add(
                (t, r["to_book"], key(t, {c: r[f"to_{c}"] for c in x.key})))
    return out


# --- the files in git -------------------------------------------------------------------

def _files(root: Path) -> dict[Path, tuple[str, str]]:
    """Every file the database writes, to its table and book."""
    out = {p / DIR / f"{t}.md": (t, book) for book, p in _books(root).items() for t in TABLES}
    return {**out, home(root) / "round.md": ("round", "")}


def _grid(cols: tuple[str, ...], rows: list[dict]) -> str:
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols),
                      *("| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows)])


def _rendered(c: Copy, table: str, book: str) -> str:
    """The table as its file holds it, or `""` where the book has no row of it."""
    if table == "round":
        cols, rows = _ROUND, c.rounds
    else:
        cols, rows = columns(table), c.of(table, book)
    return _grid(cols, rows) if rows else ""


def _split(path: Path) -> tuple[str, str]:
    """A file's prose and its table; blank where it has none."""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    lines = text.splitlines()
    grid = [ln for ln in lines if ln.startswith("|")]
    return "\n".join(ln for ln in lines if not ln.startswith("|")).strip(), "\n".join(grid)


def _sha(grid: str) -> str:
    return hashlib.sha256(grid.encode()).hexdigest()


def _states(c: Copy, root: Path, only_moved: bool = False) -> Iterator[tuple[Path, str]]:
    """Each file that does not hold what the database does: `behind`, the database having
    gone on since it was written, or `edited`, holding what was never written."""
    for path, (table, book) in _files(root).items():
        grid = _split(path)[1]
        as_written = _sha(grid) == c.written.get(_rel(root, path), _sha(""))
        if as_written and only_moved:
            continue
        if grid != _rendered(c, table, book):
            yield path, "behind" if as_written else "edited"


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(_top(root)).as_posix()


def _level(c: Copy, root: Path) -> None:
    """Refuse to write while a file holds rows the database never wrote there."""
    if bad := [_rel(root, p) for p, _ in _states(c, root, only_moved=True)]:
        raise Unlevel(f"{', '.join(bad)}: not as the database last wrote it. `harness ruling "
                      "files` shows the rows; `--load` takes the file's, `--write --force` the "
                      "database's")


class Unlevel(DbError):
    """A file and the database disagree, and someone must say which is right."""


def _brought_up(head: tuple[str, ...], body: list[list[str]]
                ) -> tuple[tuple[str, ...], list[list[str]]]:
    """An older commit's file in today's columns."""
    gone = {i for i, c in enumerate(head) if c in ("checked_by", "rows_read", "rows_changed")}
    status = head.index("status") if "status" in head else -1
    return (tuple("review" if c == "status" else c for i, c in enumerate(head) if i not in gone),
            [[_BEFORE.get(v, v) if i == status else v for i, v in enumerate(r) if i not in gone]
             for r in body])


def _file_rows(path: Path, table: str, book: str) -> tuple[list[dict], list[str]]:
    """A file's rows, and what is wrong with any."""
    cols = _ROUND if table == "round" else columns(table)
    rows: list[dict] = []
    errors: list[str] = []
    for head, body in _tables(_split(path)[1]):
        if "status" in head or "checked_by" in head:          # from before `review`
            head, body = _brought_up(head, body)
        if head != cols:
            return [], [f"{path.name}: header {' | '.join(head)!r}, not {' | '.join(cols)!r}"]
        for cells in body:
            if len(cells) != len(cols):
                errors.append(f"{path.name}: {cells[0]!r}: {len(cells)} cells, not {len(cols)}")
                continue
            r = dict(zip(cols, cells, strict=True))
            if table != "round":
                r["book"] = book
                if why := _bad_row(table, r):
                    errors.append(f"{path.name}: {'/'.join(key(table, r))}: {why}")
            rows.append(r)
    keys = [r["id"] if table == "round" else key(table, r) for r in rows]
    errors += [f"{path.name}: {k} is there twice" for k in sorted({k for k in keys
                                                                if keys.count(k) > 1})]
    if table != "round" and (why := clash(table, rows)):
        errors.append(f"{path.name}: {why}")
    if table == "dictionary" and not errors:
        by_key = {key(table, r): r for r in rows}
        errors += [f"{path.name}: {k[0]}: {why}"
                   for k, why in sorted(_bad_words(by_key, set(by_key)).items())]
    return rows, errors


def differences(root: Path) -> tuple[list[dict], list[dict]]:
    """The files out of step with the database, and the rows they part on."""
    files, rows = [], []
    with _alone(root) as d:
        c = _fresh(d)
        for path, state in _states(c, root):
            table, book = _files(root)[path]
            files.append({"file": _rel(root, path), "state": state})
            at = _books(root).get(book, root)
            there = {_label(at, table, r): r for r in _file_rows(path, table, book)[0]}
            here = {_label(at, table, r): r for r in (c.rounds if table == "round"
                                               else c.of(table, book))}
            cols = _ROUND if table == "round" else columns(table)
            for n in sorted(there.keys() | here.keys()):
                f, b = there.get(n), here.get(n)
                parts = [x for x in cols if f is None or b is None or str(f[x]) != str(b[x])]
                if parts:
                    rows.append({"file": _rel(root, path), "row": n,
                                 "in_file": _said(f, parts), "in_database": _said(b, parts)})
    return files, rows


def out_of_step(root: Path) -> list[dict]:
    """This book's files that do not hold what the database does, for a build to name: it
    reads the database. `[]` where there is none, and the files are what is read."""
    if _token(home(root)) is None:
        return []
    with _alone(root) as d:
        return [{"file": _rel(root, p), "state": state} for p, state in
                _states(_fresh(d), root) if _files(root)[p][1] == layout.stem(root)]


def _label(root: Path, table: str, r: dict) -> str:
    return r["id"] if table == "round" else _name(root, table, r)


def _said(r: dict | None, cols: list[str]) -> str:
    return "no row" if r is None else "; ".join(f"{c} {r[c]}" for c in cols if r[c] != "")


def _put_out(d: Path, root: Path, book: str, tables: list[str]) -> None:
    """Write out the files a write has just made old. After its commit, never before: cut
    off here, a file is behind, and is brought level by the next write of its table."""
    at = {tb: path for path, tb in _files(root).items()}
    _put(d, root, [at[t, book] for t in tables])


def _put(d: Path, root: Path, paths: list[Path]) -> Copy:
    c, sql = _take(d), []
    for path in paths:
        table, book = _files(root)[path]
        grid = _rendered(c, table, book)
        prose = _split(path)[0] or (_ROUND_HEAD if table == "round" else TABLES[table].head)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, f"{prose}\n\n{grid}".rstrip("\n") + "\n")
        sql.append(_wrote(root, path, grid))
        c.written[_rel(root, path)] = _sha(grid)
    if sql:
        _sql(d, _commit(sql, "files written", "harness"))
    c.token, c.digests = _token(d) or b"", {}
    _COPIES[d] = c                              # a run sees its own writes, pinned or not
    return c


def write_files(root: Path, force: bool = False, commit: bool = True) -> list[str]:
    """Write out every file that is not as the database has it; the paths written. A
    repair: each write puts out its own files (`_put_out`)."""
    with _alone(root) as d:
        c = _fresh(d)
        if not force:
            _level(c, root)
        paths = [p for p, _ in _states(c, root)]
        if commit:
            _put(d, root, paths)
    return [_rel(root, p) for p in paths]


def _wrote(root: Path, path: Path, grid: str) -> str:
    return f"replace into `written` values ({_q(_rel(root, path))}, {_q(_sha(grid))});"


def load(root: Path, commit: bool = True, new: bool = False,
         stray: list[str] | None = None) -> tuple[list[str], list[str]]:
    """Make the database say what the files that were edited say: `(files, errors)`. A file
    the database has only gone on from is left alone, so nothing newer is undone. `new` takes
    only the files the database has never seen, which is what filling it is.

    A row whose place is gone from the text goes in all the same, as it would have stayed,
    and is named in `stray`: a clone must fill, whatever the text has become."""
    errors: list[str] = []
    sql: list[str] = []
    done = []
    with _alone(root) as d:
        c = _fresh(d)
        for path, _ in _states(c, root, only_moved=True):
            if new and _rel(root, path) in c.written:
                continue
            table, book = _files(root)[path]
            rows, bad = _file_rows(path, table, book)
            errors += bad
            if bad:
                continue
            if table == "round":
                sql.append("delete from `round`;")
                sql += [f"insert into `round` ({', '.join(_ROUND)}) values "
                        f"({', '.join(_q(r[x]) for x in _ROUND)});" for r in rows]
            else:
                here = f"delete from `{table}` where book = {_q(book)}"
                sql += [f"{here} and word is not null;"] if table == "dictionary" else []
                sql += [f"{here};", *_insert(table, rows)]
            done.append(path)
        if commit and done and not errors:
            _sql(d, _commit(sql, f"load {', '.join(_rel(root, p) for p in done)}"[:200],
                            "harness"))
            c = _put(d, root, done)
            # Only now: a place is found in the text, and the text is built with the rulings.
            for table, book in (_files(root)[p] for p in done if stray is not None):
                if book:
                    at = _books(root)[book]
                    stray += [f"{table} {_name(at, table, r)}: {why}" for r in c.of(table, book)
                              if (why := misplaced(at, table, r))]
    return [_rel(root, p) for p in done], errors
