"""The issues on the finished edition (`harness issue`, and the reading view's own form): what
somebody thinks is wrong with a page, a picture or a card, kept until it is fixed or
dismissed with a reason (`docs/edition.md`, "Issues").

**An issue is no ruling, and its tables are not among `rulings_db.TABLES`.** Every page is
stamped with a digest of each of those (`pages.py`), so one issue filed would make every page
look out of date. They stand in the same database for its lock, its history and its copy in
the git remote, and nothing is built from them.

**Words are found again by their letters**, in the book's one text (`search.passages`), so a
line end, a page turn or a note's marker inside them does not matter. An open issue whose words
are gone is one to look at again: worked out when it is listed, never stored.

**Accepting one writes the fix through the code that owns it** (`FIXES`), builds the pages it
reaches, and only then calls the issue fixed. What is wrong with no store behind it stays open
until somebody mends it by hand and says so.
"""
from __future__ import annotations

import re
import time
import unicodedata
from bisect import bisect_right
from collections.abc import Callable, Sequence
from functools import cached_property, lru_cache
from pathlib import Path
from typing import NamedTuple

from . import layout
from . import rulings_db as db
from .parallel import ptrack
from .refs import norm_ref

#: Begins what a `layout` issue should read where a paragraph opens and the page opens none:
#: the words after it are the new paragraph's first.
OPENS = "¶"

OPEN, YOURS, FIXED, DISMISSED = STATES = ("open", "yours", "fixed", "dismissed")
#: What an issue may be on. `words` and `page` name a page; `figure` a box, `2-026/001`;
#: `entry` and `annotation` a `class:slug`; `word` a form's lexicon card; `english` a block,
#: `1-226/` and the digest of its source.
ON = ("words", "page", "figure", "entry", "annotation", "word", "english")
#: The kinds, and what each says.
KINDS = {
    "unsure": "something is wrong, and what is for whoever looks into it",
    "misprint": "the book prints it so, and it is a slip",
    "misreading": "the book prints something else",
    "link": "a name leads to the wrong entry, or to none",
    "language": "a word is said to be of the wrong language",
    "join": "a paragraph is wrongly cut, or run on, at the turn onto this page",
    "english": "the English is wrong or reads badly",
    "picture": "a wrong picture, box or caption",
    "note": "a note is wrong, or in the wrong place",
    "card": "what an entry or a word's card says is wrong",
    "layout": "the page is set wrongly",
}
#: The kinds that say something of how words are printed, for a second reader to look at, and
#: how a reply begins that is what that reader saw.
PRINTED = ("misprint", "misreading", "unsure")
SECOND = "Shown the place alone, a second reader reads: "
#: How much is kept of what stands either side of the words.
AROUND = 60

_COLUMNS = ("id", "kind", "on", "target", "ref", "line", "quote", "before", "after", "says",
            "reads", "by", "round", "state", "why", "closed_by", "made")
SCHEMA = f"""
create table if not exists `issue` (book varchar(60) not null, `id` int not null,
 `kind` varchar(20) not null, `on` varchar(20) not null, `target` varchar(255) not null,
 `ref` varchar(20) not null, `line` varchar(120) not null, `quote` text not null,
 `before` text not null, `after` text not null, `says` text not null, `reads` text not null,
 `by` varchar(80) not null, `round` varchar(80) not null, `state` varchar(20) not null,
 `why` text not null, `closed_by` varchar(80) not null, `made` varchar(30) not null,
 primary key (book, `id`), check (`by` = 'ed' or `by` like 'model:_%'),
 check (`state` in ({", ".join(f"'{s}'" for s in STATES)}))) collate utf8mb4_0900_bin;
create table if not exists `issue_note` (book varchar(60) not null, `issue` int not null,
 `n` int not null, `by` varchar(80) not null, `text` text not null, `made` varchar(30) not null,
 primary key (book, `issue`, `n`)) collate utf8mb4_0900_bin;
"""
#: The tables, for whoever must leave them out of a copy (`rulings_db.copy_less`).
TABLES = ("issue_note", "issue")


class IssueError(ValueError):
    """What was asked of an issue and may not be done, for whoever asked."""


class NoSpelling(IssueError):
    """The entry a link should lead to does not list the words as a spelling: to be asked
    about, since adding it links them wherever the book prints them. `name` is the one name
    in the words that links elsewhere, where there is one: it may be sent there on this line
    and no other (`here`)."""

    def __init__(self, entry: str, form: str, pages: list[str], name: str = ""):
        super().__init__(
            f"{entry} has no spelling {form!r}. Adding it links the words wherever the book "
            f"prints them, and changes {len(pages)} page(s): {', '.join(pages)}")
        self.pages, self.name = pages, name


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def _line(s: str) -> str:
    return _nfd(" ".join(s.split()))


# --- the store ---------------------------------------------------------------------------

#: `{database: (its token, {book: its issues by id})}`: Dolt is asked again after a write.
_KEPT: dict[Path, tuple[bytes, dict[str, dict[int, dict]]]] = {}


def there(d: Path) -> bool:
    """Whether the database at `d` has the tables: one made before them has not."""
    return bool(db._sql(d, "select table_name as t from information_schema.tables where "
                           "table_schema = database() and table_name = 'issue';"))


def _all(root: Path) -> dict[int, dict]:
    d = db.home(root)
    if (token := db.token(root)) is None:
        return {}                                   # no database: nothing has been filed
    kept = _KEPT.get(d)
    if kept is None or kept[0] != token:
        books: dict[str, dict[int, dict]] = {}
        with db._alone(root):
            token = db.token(root) or b""
            if there(d):
                cells = ", ".join(f"`{c}`" for c in _COLUMNS)
                rows, notes = db._answers(
                    d, f"select book, {cells} from `issue` order by `id`; select * from "
                       "`issue_note` order by `issue`, `n`;")
                for r in rows:
                    books.setdefault(r["book"], {})[int(r["id"])] = {
                        **{c: r.get(c) or "" for c in _COLUMNS}, "id": int(r["id"]), "notes": []}
                for n in notes:
                    # One deleted here and replied to in another clone leaves its reply.
                    if x := books.get(n["book"], {}).get(int(n["issue"])):
                        x["notes"].append({"n": int(n["n"]), **{
                            c: n.get(c) or "" for c in ("by", "text", "made")}})
        kept = _KEPT[d] = token, books
    return kept[1].get(layout.stem(root), {})


def load(root: Path) -> list[dict]:
    """This book's issues, oldest first, each with its `notes`."""
    return list(_all(Path(root)).values())


def get(root: Path, id_: int) -> dict:
    if (got := _all(Path(root)).get(int(id_))) is None:
        raise IssueError(f"no issue #{id_}")
    return got


def _write(root: Path, sql: list[str], what: str, by: str) -> None:
    with db._alone(root) as d:
        if not there(d):
            db._sql(d, SCHEMA)
        before = db._COPIES.get(d)
        fresh = before is not None and before.token == db._token(d)
        db._put(d, sql, f"{layout.stem(root)} {what}", by)
        if before is not None and fresh:
            # No ruling moved, so the copy the run reads stands for the database as it is now.
            before.token = db._token(d) or b""


def _maker(by: str) -> str:
    if not db.MAKER.fullmatch(by or ""):
        raise IssueError(f"by {by!r}: `ed`, or `model:NAME`")
    return by


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# --- finding the words -------------------------------------------------------------------

class Place(NamedTuple):
    ref: str
    line: str                       # the line's `@ID`; a caption's `fig:2-030/002`
    index: int | str                # its index on the page; a caption's `fig:002`
    words: str                      # the whole words they stand in
    onto: str                       # the page they run over onto, `""` where they do not
    on_line: str                    # as much of them, and what follows, as is on that line
    above: str = ""                 # what that line prints before them
    at: tuple = ()                  # the passage, by where it starts, and which of its words


def letters(text: str) -> str:
    """What words are compared by: their letters with their marks, and ordinary figures. A
    note's raised number is none of them, and neither is a space or a stop."""
    return "".join(ch for ch in _nfd(text) if unicodedata.category(ch)[0] in "LM"
                   or unicodedata.category(ch) in ("Nd", "Sk"))


@lru_cache(maxsize=4096)
def _of_word(word: str) -> str:
    return letters(word)


def _alike(a: Sequence[str], b: Sequence[str]) -> int:
    n = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        n += 1
    return n


def _line_id(root: Path, ref: str, index: int | str) -> str:
    if isinstance(index, str):
        return f"fig:{ref}/{index.removeprefix('fig:')}"
    return next((r.get("line_id") or "" for r in db._page(root, ref) if r["index"] == index), "")


def _bare(words: str) -> str:
    """Words without the marks round them."""
    return re.sub(r"^\W+|\W+$", "", " ".join(words.split()))


class Book:
    """What an issue is looked up in, each part read once and only if it is asked for: a
    caller with many issues hands one of these round."""

    def __init__(self, root: Path):
        self.root = root

    @cached_property
    def pages(self) -> dict[str, list[dict]]:
        """The text's passages, by each page they stand on."""
        from .search import passages
        out: dict[str, list[dict]] = {}
        for p in passages(self.root):
            for ref in dict.fromkeys(at[0] for at in p["at"]):
                out.setdefault(ref, []).append(p)
        return out

    @cached_property
    def entries(self) -> dict[str, dict]:
        from .entities import load as entries
        return entries(self.root)


def find(root: Path, ref: str, quote: str, before: str = "", after: str = "",
         book: Book | None = None, within: Place | None = None) -> Place | None:
    """Where on the page these words start. Where they stand more than once, a place that
    spells them so, whole, before one that does not, then the one with most of the same on
    either side of it, and of two alike in that, the one with the same stops. Only among the
    words of a place found already, `within`."""
    want, left, right = letters(quote), letters(before)[::-1], letters(after)
    if not want:
        raise IssueError("choose at least one word")
    best: tuple[tuple[bool, int, bool], dict, int, int] | None = None
    for p in (book or Book(root)).pages.get(ref, ()):
        said = [_of_word(w) for w in p["words"]]
        text = "".join(said)
        starts: list[int] = []
        lines: list[int] = []
        at = text.find(want)
        while at >= 0:
            if not starts:
                n = 0
                for w in said:
                    starts.append(n)
                    n += len(w)
                k = 0
                for *_, many in p["at"]:
                    k += many
                    lines.append(k)
            i = bisect_right(starts, at) - 1
            j = bisect_right(starts, at + len(want) - 1)
            if p["at"][bisect_right(lines, i)][0] == ref and (
                    within is None or within.at[0] == p["at"][0]
                    and within.at[1] <= i and j <= within.at[2]):
                here = " ".join(p["words"][i:j])
                like = (_bare(here) == _bare(_nfd(quote)),
                        _alike(text[:at][::-1], left) + _alike(text[at + len(want):], right),
                        here == _line(quote))
                if best is None or like > best[0]:
                    best = like, p, i, j
                    row, end = (p["at"][bisect_right(lines, k)] for k in (i, j - 1))
                    n = bisect_right(lines, i)
                    line = " ".join(p["words"][i:lines[n]])
                    above = " ".join(p["words"][lines[n - 1] if n else 0:i])
            at = text.find(want, at + 1)
    if best is None:
        return None
    _, p, i, j = best
    return Place(ref, _line_id(root, ref, row[1]), row[1], " ".join(p["words"][i:j]),
                 end[0] if end[0] != ref else "", line, above, (p["at"][0], i, j))


def lost(root: Path, issue: dict, book: Book | None = None) -> bool:
    """Whether what the issue is on is no longer there."""
    on, target = issue["on"], issue["target"]
    if on == "words":
        return bool(issue["line"]) and find(root, issue["ref"], issue["quote"], issue["before"],
                                            issue["after"], book) is None
    return not _exists(book or Book(root), on, target)


def _exists(book: Book, on: str, target: str) -> bool:
    root = book.root
    if on == "entry":
        return target in book.entries
    if on == "annotation":
        from .annotations import load as annotations
        return target in annotations(root)
    if on == "figure":
        from .figures import crop_keys, figure_boxes
        ref, _, key = target.partition("/")
        return key in {k for f in figure_boxes(ref, root) for k in crop_keys(f)}
    if on == "english":
        from .translation import units
        ref, _, src = target.partition("/")
        return src in {u["src"] for u in units(root, ref)}
    return True


# --- filing, replying, closing -----------------------------------------------------------

def file(root: Path, on: str, target: str, says: str, by: str, *, quote: str = "",
         before: str = "", after: str = "", reads: str = "", kind: str = "unsure",
         round_: str = "", commit: bool = True) -> dict:
    """A new issue, as it is kept. The same thing said of the same place twice while the
    first is open is refused."""
    root = Path(root)
    _maker(by)
    if on not in ON:
        raise IssueError(f"{on!r}: an issue is on {', '.join(ON)}")
    if kind not in KINDS:
        raise IssueError(f"{kind!r} is no kind: {', '.join(KINDS)}")
    says, reads, quote = _nfd(says.strip()), _line(reads), _line(quote)
    if not (says or reads):
        raise IssueError("say what is wrong, or what it should read")
    if reads and reads == quote:
        raise IssueError("what it should read is what it says")
    ref = line = ""
    if on in ("words", "page", "figure", "english"):
        page, slash, rest = target.partition("/")
        ref = norm_ref(page)
        target = ref + slash + rest
    if on == "words":
        if (at := find(root, ref, quote, before, after)) is None:
            raise IssueError(f"{ref} does not say {quote!r}")
        line = at.line
    elif not _exists(Book(root), on, target):
        raise IssueError(f"there is no {on} {target}")
    row = {"kind": kind, "on": on, "target": target, "ref": ref, "line": line, "quote": quote,
           "before": _line(before)[-AROUND:], "after": _line(after)[:AROUND], "says": says,
           "reads": reads, "by": by, "round": round_, "state": OPEN, "why": "",
           "closed_by": "", "made": _now()}
    with db._alone(root):
        same = ("on", "target", "line", "quote", "kind", "reads")
        for x in load(root):
            if x["state"] in (OPEN, YOURS) and all(x[c] == row[c] for c in same) and (
                    reads or x["says"] == says):
                raise IssueError(f"#{x['id']} says that already")
        got = {"id": max(_deleted(root), *(x["id"] for x in load(root)), 0) + 1, **row}
        if commit:
            _write(root, [f"insert into `issue` (book, {', '.join(f'`{c}`' for c in got)}) "
                          f"values ({db._q(layout.stem(root))}, "
                          f"{', '.join(map(db._q, got.values()))});"], f"issue {got['id']}", by)
    return got | {"notes": []}


def reply(root: Path, id_: int, text: str, by: str, commit: bool = True) -> dict:
    """Something said of an issue, under it."""
    root, text = Path(root), _nfd(text.strip())
    _maker(by)
    if not text:
        raise IssueError("a reply says something")
    with db._alone(root):
        x = get(root, id_)
        if commit:
            _write(root, [_noted(root, x, text, by)], f"issue {id_}: a reply", by)
            x = get(root, id_)
    return x


def _deleted(root: Path) -> int:
    """The highest number of a deleted issue, which a ruling's note may still cite."""
    said = re.compile(rf"{re.escape(layout.stem(root))} issue (\d+) deleted")
    with db._alone(root) as d:
        got = db._sql(d, "select message from dolt_log where message like '% deleted';")
    return max((int(m[1]) for r in got if (m := said.fullmatch(r["message"]))), default=0)


def remove(root: Path, id_: int, note: int | None = None, commit: bool = True) -> dict:
    """Take out an issue with its replies, or the one reply `note`: the editor's alone. The
    issue as it was. What it fixed stays, and so does its text in the history."""
    root = Path(root)
    with db._alone(root):
        x = get(root, id_)
        if note is not None and note not in {n["n"] for n in x["notes"]}:
            raise IssueError(f"#{id_} has no reply {note}")
        at = f"where book = {db._q(layout.stem(root))} and"
        sql = [f"delete from `issue_note` {at} `issue` = {x['id']}"
               + (";" if note is None else f" and `n` = {int(note)};")]
        if note is None:
            sql.append(f"delete from `issue` {at} `id` = {x['id']};")
        if commit:
            _write(root, sql, f"issue {x['id']} deleted" if note is None else
                   f"issue {x['id']}: reply {note} deleted", "ed")
    return x


def leaves(root: Path, x: dict, note: int | None = None) -> list[str]:
    """What deleting an issue, or its reply `note`, does not take away, to be said first."""
    from .undo import last
    row = f"#{x['id']}" if note is None else f"#{x['id']}, reply {note}"
    was = last(root)
    newest = (was.book == layout.stem(root) and not was.pushed
              and [(r["row"], r["did"]) for r in was.rows] == [(row, "added")])
    out = ["It is the last save: undone, it leaves no trace (`ruling undo`). Deleted, its text "
           "stays in the history." if newest else
           "Its text stays in the history, which is public once it is pushed."]
    if note is None and x["state"] == DISMISSED:
        out.append("It was dismissed: with it gone, a later round may file it again.")
    if note is None and x["state"] == FIXED:
        out.append("What it fixed stays as it is.")
    return out


def forget(root: Path, round_: str) -> None:
    """Take out what one batch filed, `r1/pages-02`, with what was said of it: for a copy of the
    book, where a batch that broke off is done again."""
    with db._alone(root):
        if ids := [x["id"] for x in load(root) if x["round"] == round_]:
            at = f"book = {db._q(layout.stem(root))} and"
            among = f"({', '.join(map(str, ids))})"
            _write(root, [f"delete from `issue_note` where {at} `issue` in {among};",
                          f"delete from `issue` where {at} `id` in {among};"],
                   f"{round_} begun again", "harness")


def second(x: dict) -> str:
    """What a second reader read there, the last of them, or blank."""
    return next((n["text"].removeprefix(SECOND) for n in reversed(x["notes"])
                 if n["text"].startswith(SECOND)), "")


def _noted(root: Path, x: dict, text: str, by: str) -> str:
    n = max((n["n"] for n in x["notes"]), default=0) + 1
    return ("insert into `issue_note` (book, `issue`, `n`, `by`, `text`, `made`) values "
            f"({db._q(layout.stem(root))}, {x['id']}, {n}, {db._q(by)}, "
            f"{db._q(text)}, {db._q(_now())});")


def settle(root: Path, id_: int, state: str, by: str, why: str = "", commit: bool = True) -> dict:
    """Give an issue its state. One closed says why; only the editor closes the editor's."""
    root, why = Path(root), _nfd(why.strip())
    _maker(by)
    if state not in STATES:
        raise IssueError(f"{state!r}: {', '.join(STATES)}")
    with db._alone(root):
        x = get(root, id_)
        if by != "ed" and x["by"] == "ed" and state in (FIXED, DISMISSED):
            raise IssueError(f"#{id_} is the editor's to close: reply to it")
        if by != "ed" and x["closed_by"] == "ed":
            raise IssueError(f"#{id_} was closed by the editor")
        if state in (FIXED, DISMISSED) and not why:
            raise IssueError("say why it is dismissed" if state == DISMISSED
                             else "say what was done")
        closed = by if state in (FIXED, DISMISSED) else ""
        if commit:
            _write(root, [f"update `issue` set `state` = {db._q(state)}, `why` = {db._q(why)}, "
                          f"`closed_by` = {db._q(closed)} where book = "
                          f"{db._q(layout.stem(root))} and `id` = {x['id']};"],
                   f"issue {id_}: {state}", by)
            return get(root, id_)
    return {**x, "state": state, "why": why, "closed_by": closed}


# --- accepting one -----------------------------------------------------------------------

def _differing(quote: str, reads: str) -> tuple[int, int]:
    """How many of the words chosen stand alike at the head and at the end of both, at least
    one of them being left between."""
    was, now = quote.split(), reads.split()
    end = _alike(was[::-1], now[::-1])
    end = min(end, len(was) - 1, len(now) - 1)
    head = _alike(was[:len(was) - end], now[:len(now) - end])
    return min(head, len(was) - end - 1, len(now) - end - 1), end


def in_question(x: dict) -> tuple[str, str, str]:
    """The words of an issue that it says are wrong, and those it quotes before and after
    them: the ones that would change, or all where it does not say what they should read."""
    if not x["reads"]:
        return x["quote"], "", ""
    was = x["quote"].split()
    head, end = _differing(x["quote"], x["reads"])
    while not letters(" ".join(was[head:len(was) - end])) and head + end:
        # A mark by itself is found by the word beside it.
        head, end = (head, end - 1) if end else (head - 1, end)
    return (" ".join(was[head:len(was) - end]), " ".join(was[:head]),
            " ".join(was[len(was) - end:]))


def asked(root: Path, x: dict) -> tuple[Place, str] | None:
    """Where the words an issue says are wrong stand, and those words."""
    form, head, tail = in_question(x)
    at = find(root, x["ref"], form, f"{x['before']} {head}", f"{tail} {x['after']}")
    return at and (at, form)


def _on_a_line(root: Path, x: dict, reads: str) -> tuple[Place, str, str]:
    """Where a fix that is made on one line goes, the words it changes and what they become:
    the words chosen, or, where those run over a line end or stand on the line twice, the ones
    that differ, with as many beside them as make them stand there once."""
    at = _found(root, x)
    was, now = x["quote"].split(), reads.split()
    head, end = _differing(x["quote"], reads)
    if not was or not now or _once(root, at, x["quote"]):
        return at, x["quote"], reads
    for wide in range(4):
        for h, e in dict.fromkeys(((head, max(end - wide, 0)), (max(head - wide, 0), end),
                                   (max(head - wide, 0), max(end - wide, 0)))):
            some = " ".join(was[h:len(was) - e])
            if not letters(some):
                continue
            for ref in filter(None, (at.ref, at.onto)):
                got = find(root, ref, some, " ".join([x["before"], *was[:h]]),
                           " ".join([*was[len(was) - e:], x["after"]]), within=at)
                if got and _once(root, got, some):
                    return got, some, " ".join(now[h:len(now) - e])
    return at, x["quote"], reads


def _once(root: Path, at: Place, words: str) -> bool:
    if isinstance(at.index, str):
        return words in at.on_line
    from .doubts import page_line
    return _nfd(page_line(at.ref, at.index, root).get("text") or "").count(words) == 1


def _found(root: Path, x: dict) -> Place:
    if x["on"] != "words":
        raise IssueError(f"a {x['kind']} is of words on a page: choose them and file it there")
    if (at := find(root, x["ref"], x["quote"], x["before"], x["after"])) is None:
        raise IssueError(f"{x['ref']} no longer says {x['quote']!r}: look at it again")
    return at


def _ruled(root: Path, table: str, row: dict, by: str, commit: bool) -> None:
    if why := db.misplaced(root, table, {**dict.fromkeys(db.columns(table), ""), **row}):
        raise IssueError(why)
    db.rule(root, table, row, by=by, commit=commit)


def _misprint(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    at, was, now = _on_a_line(root, x, reads)
    row = {"line": at.line, "printed": was, "corrected": now, "note": f"issue #{x['id']}"}
    if isinstance(at.index, int):
        from . import doubts
        if by == "ed":
            doubts.rule(at.ref, at.index, root, f"{was} => {now}", meant=False,
                        note=row["note"], commit=commit)
            return _beside(root, at.ref)
        if doubts.is_native(was, doubts.page_line(at.ref, at.index, root), root):
            raise IssueError("only the editor corrects a native word")
        row["printed"], row["corrected"] = doubts.whole_word(
            was, now, doubts.page_line(at.ref, at.index, root).get("text") or "")
    _ruled(root, "misprint", row, by, commit)
    return _beside(root, at.ref)


def _misreading(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    if by != "ed":
        raise IssueError("only the editor changes what a line reads")
    from . import doubts
    at, was, now = _on_a_line(root, x, reads)
    if not isinstance(at.index, int):
        raise IssueError("it is in a caption, which is put right in `leaf edit`")
    text = _nfd(doubts.page_line(at.ref, at.index, root)["text"] or "")
    if text.count(was) != 1:
        raise IssueError(f"line {at.index} of {at.ref} does not hold {was!r} once and whole: "
                         f"put it right in the reading screen (`reading edit {at.ref}`)")
    doubts.answer(at.ref, at.index, root, text.replace(was, now), f"issue #{x['id']}",
                  commit=commit)
    return _beside(root, at.ref)


def _name_in(root: Path, x: dict, names: list[dict]) -> tuple[Place, str]:
    """Where the one name that links stands in the words chosen, and the name: a ruling is of
    a name, and the words are often wider."""
    from .rulings import nth_form
    quote = x["quote"]
    if len(names) != 1:
        raise IssueError(f"{quote!r} links nothing" if not names else
                         f"{quote!r} holds several names ({', '.join(h['text'] for h in names)}): "
                         "file it on the one")
    start, end = names[0].get("core", (names[0]["start"], names[0]["end"]))
    name = quote[start:end]
    at = find(root, x["ref"], name, f"{x['before']} {quote[:start]}", f"{quote[end:]} {x['after']}")
    if at is None:
        raise IssueError(f"{x['ref']} no longer says {name!r}: look at it again")
    if f"{at.above} {at.on_line}".count(name) > 1:
        name = nth_form(name, at.above)     # the others on the line are not this one
    return at, name


def _link(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    from . import entity_edit
    from .entities import alias_index, match
    from .entities import load as entries
    from .refresh import refresh_pages
    at, form = _found(root, x), x["quote"]
    row = {"line": at.line, "form": form, "entity": reads, "note": f"issue #{x['id']}"}
    store = entries(root)
    if reads == "none":
        at, row["form"] = _name_in(root, x, match(form, alias_index(store)))
        row["line"] = at.line
        _ruled(root, "entity_link", row, by, commit)
        return {at.ref}
    if reads.startswith("disambig:"):
        raise IssueError(f"{reads} is the card of a word with several meanings: it links by its "
                         "spellings, which the dictionary or the card's file gives it. File this "
                         "word there as a spelling, or name the one entry meant here")
    if reads not in store:
        raise IssueError(f"no entry {reads}")
    index = alias_index(store)
    names = [h for h in match(form, index) if reads in h["ids"]]
    whole = [h for h in names if h["end"] - h["start"] == len(form)]
    # Words wider than the name mean the name, where no rule sends it to the entry already.
    asked = [h for h in names if len(h["ids"]) > 1 or not h["auto"]]
    if whole or (len(asked) == 1 and not x.get("spelling")):
        at, row["form"] = _name_in(root, x, whole or asked)
        row["line"] = at.line
        _ruled(root, "entity_link", row, by, commit)
        return {at.ref}
    # Another entry's name, which means this one here: ruled on this line, and nowhere else.
    others = [] if x.get("spelling") else [
        h for h in match(form, index) if reads not in h["ids"] and not h["hyphenated"]]
    exact = [h for h in others if h["end"] - h["start"] == len(form)]
    if exact or x.get("here"):
        at, row["form"] = _name_in(root, x, exact or others)
        row["line"] = at.line
        _ruled(root, "entity_link", row, by, commit)
        return {at.ref}
    if other := index.get(form):
        raise IssueError(f"{', '.join(c['id'] for c in other)} has the spelling {form!r}, and a "
                         f"name two entries have leads to a card listing both. Take it from one "
                         "of them on its card first")
    p, text, after = entity_edit.with_spelling(root, store, reads, form, by, auto="yes")
    pages = refresh_pages(root, after, [reads], write=False)
    if not pages:
        raise IssueError(f"{reads} has no spelling {form!r}, and with it no page would come out "
                         "otherwise")
    if not x.get("spelling"):
        raise NoSpelling(reads, form, pages, others[0]["text"] if len(others) == 1 else "")
    if commit:
        with entity_edit.lock(root), db.one_save(root) as save:
            entity_edit.lay({p: text})
            save.wrote(p)
    return set(pages)


def _language(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    if x["on"] == "word":
        form = x["target"]
    else:
        from . import keying
        from .detectors import EDGE_PUNCT, bears_inventory
        at = _found(root, x)
        form = x["quote"].strip(EDGE_PUNCT)
        if x["quote"].startswith("-"):
            form = "-" + form
        if at.line and " " not in form and not bears_inventory(form, keying.rules(root)):
            # In plain letters a native word is known by its place alone.
            _ruled(root, "language_here", {"line": at.line, "form": form, "lang": reads,
                                           "note": f"issue #{x['id']}"}, by, commit)
            return {x["ref"]}
    _ruled(root, "language", {"form": form, "lang": reads, "note": f"issue #{x['id']}"}, by,
           commit)
    from .search import passages, standing
    hits = standing(passages(root), [form], ("", -1))[0]["hits"]
    return {h["page"] for h in hits} | ({x["ref"]} if x["ref"] else set())


def _join(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    # A join is ruled under the page after the turn (`rulings_db`, "page_join").
    page = x["ref"] if x["on"] == "page" else _found(root, x).onto
    if not page:
        raise IssueError("its words do not run over a page turn: file it on words that do, or "
                         "on the page after the turn")
    _ruled(root, "page_join", {"page": page, "ruling": reads, "note": f"issue #{x['id']}"}, by,
           commit)
    return _beside(root, page)


def _english(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    from . import english, translation
    if x["on"] != "english":
        raise IssueError("it is on no block of English")
    ref, _, src = x["target"].partition("/")
    en = next((u["en"] for u in translation.load(root, ref).get("units") or []
               if u["src"] == src), None)
    if en is None or not x["quote"] or _nfd(en).count(x["quote"]) != 1:
        raise IssueError("those words do not stand once in the block as it is written, a "
                         "marked name among them perhaps: put it right on its own screen")
    got = english.put(root, ref, [english.Change(src, _nfd(en).replace(x["quote"], reads))], by,
                      "hand" if by == "ed" else "edit", commit=commit)
    if why := got["errors"].get(src):
        raise IssueError("; ".join(why))
    if commit:
        with db.one_save(root) as save:
            save.wrote(translation.path_for(root, ref))
    return set()                                    # no page is built from the English


def _layout(root: Path, x: dict, reads: str, by: str, commit: bool) -> set[str]:
    """A paragraph the page runs on from the one before: its zone is cut above its first
    line, midway to the line before, and the lower part is a paragraph of its own."""
    from . import zones
    from .doubts import page_line
    from .lines import line_boxes
    from .zones_config import load_config
    if by != "ed":
        raise IssueError("only the editor changes the zones of a page")
    if not reads.startswith(OPENS):
        raise IssueError(f"of the layout, only a paragraph is opened from here: `{OPENS} ` and "
                         "its first words. Anything else, mend it, then mark it fixed")
    first = _line(reads.removeprefix(OPENS))
    at = find(root, x["ref"], first, x["before"], x["after"])
    if at is None or not isinstance(at.index, int):
        raise IssueError(f"{x['ref']} does not say {first!r} in its text")
    printed = letters(page_line(at.ref, at.index, root).get("text") or "")
    if not printed.startswith(letters(first)[:len(printed)]):
        raise IssueError(f"{first!r} does not begin a line of {at.ref}")
    if not zones.has_zones(at.ref, root):
        raise IssueError(f"{at.ref} has no zones of the editor's: open it in `zones edit`")
    boxes, kept = line_boxes(at.ref, root), zones.read_zones(at.ref, root)
    top, foot = boxes[at.index]
    here = next((z for z in kept if z["y0"] <= (top + foot) / 2 < z["y1"]), None)
    if here is None or here["label"] not in ("MainZone-P", "MainZone-Continued"):
        raise IssueError(f"{first!r} is in no paragraph of {at.ref}")
    over = [b for n, b in boxes.items() if n != at.index
            and here["y0"] <= sum(b) / 2 < (top + foot) / 2]
    if over:
        cut = round((max(b for _, b in over) + top) / 2)
        now = [{**here, "y1": cut}, {**here, "label": "MainZone-P", "y0": cut, "id": ""}]
    elif here["label"] == "MainZone-P":
        raise IssueError(f"{first!r} opens a paragraph already")
    else:                               # the first of a zone said to run on, below a picture
        now = [{**here, "label": "MainZone-P"}]
    if commit:
        put = zones.save_zones(at.ref, [z for z in kept if z is not here] + now, root)
        # What is said of how the page opens is of its zones as they are (`data/opens.json`).
        zones.measure_opens(at.ref, root, load_config(root))
        with db.one_save(root) as save:
            save.wrote(Path(put["path"]))
    return _beside(root, at.ref)


def _beside(root: Path, ref: str) -> set[str]:
    """The page and the text pages either side: a word or a paragraph may run over."""
    from .generate import text_neighbour
    return {ref} | {r for step in (-1, 1) if (r := text_neighbour(ref, root, step))}


#: What accepting an issue of a kind writes. A kind that is not here has no store behind it.
FIXES: dict[str, Callable[[Path, dict, str, str, bool], set[str]]] = {
    "misprint": _misprint, "misreading": _misreading, "link": _link,
    "language": _language, "join": _join, "english": _english, "layout": _layout}


def warns(root: Path, x: dict) -> str:
    """What accepting this undoes elsewhere, to be said first."""
    from .translation import has_store
    if x["kind"] == "misreading" and has_store(root):
        return "The paragraph's English will have to be made again."
    return ""


def _build(root: Path, refs: set[str]) -> list[str]:
    """Build these pages again; those that changed or could not be built."""
    from . import generate
    shared, out = None, []
    for ref in sorted(refs):
        try:
            shared = shared or generate.stores(root)
            if generate.generate(ref, root, shared)["written"]:
                out.append(ref)
        except generate.Unready:
            out.append(ref)
    return out


def accept(root: Path, id_: int, by: str, reads: str = "", kind: str = "",
           commit: bool = True, spelling: bool = False, here: bool = False) -> dict:
    """Write the fix where its kind lives, build the pages it reaches, and call the issue
    fixed: `{issue, pages}`. Where no page changed it stays open, with a note of that.
    `reads` and `kind` where whoever accepts says otherwise than whoever filed it;
    `spelling` lets a link add its words to the entry, which is else asked (`NoSpelling`);
    `here` sends the one name in them there on this line alone."""
    with db.one_save(root):
        x, refs = _written(Path(root), id_, by, reads, kind, commit, spelling, here)
        if not commit:
            return {"issue": x, "pages": sorted(refs)}
        return _called_fixed(Path(root), x, refs, _build(Path(root), refs), by)


def accept_all(root: Path, ids: Sequence[int], by: str, reads: str = "", kind: str = "",
               commit: bool = True, spelling: bool = False, here: bool = False,
               tick: Callable | None = None) -> list[dict]:
    """`accept_each`, all of them the same way."""
    return accept_each(root, [(i, kind, reads) for i in dict.fromkeys(ids)], by, commit,
                       spelling, here, tick)


def accept_each(root: Path, asked: Sequence[tuple[int, str, str]], by: str, commit: bool = True,
                spelling: bool = False, here: bool = False,
                tick: Callable | None = None) -> list[dict]:
    """`accept` for each of several, `(number, kind, what it should read)`, a blank as it was
    filed, the pages built once, after the last is written: `{issue, pages, refused}`, a refused
    one left as it was."""
    root, did, out = Path(root), {}, {}
    with db.one_save(root):
        for id_, kind, reads in ptrack(asked, tick):
            try:
                did[id_] = _written(root, id_, by, reads, kind, commit, spelling, here)
            except ValueError as e:
                out[id_] = {"issue": get(root, id_), "pages": [], "refused": str(e)}
        built = _build(root, set().union(*(r for _, r in did.values()))) if commit and did else []
        for id_, (x, refs) in did.items():
            got = (_called_fixed(root, x, refs, [r for r in built if r in refs], by) if commit
                   else {"issue": x, "pages": sorted(refs)})
            out[id_] = {**got, "refused": ""}
        return [out[i] for i, *_ in asked]


def _written(root: Path, id_: int, by: str, reads: str, kind: str, commit: bool,
             spelling: bool, here: bool) -> tuple[dict, set[str]]:
    """The issue as accepted, its fix written, and the pages that reaches."""
    _maker(by)
    x = get(root, id_)
    if x["state"] not in (OPEN, YOURS):
        raise IssueError(f"#{id_} is {x['state']} already")
    if by != "ed" and x["by"] == "ed":
        raise IssueError(f"#{id_} is the editor's to close: reply to it")
    x = {**x, "kind": kind or x["kind"], "reads": _line(reads) or x["reads"],
         "spelling": spelling, "here": here}
    if x["kind"] not in FIXES:
        raise IssueError(f"nothing holds a fix of this kind ({x['kind']}): mend it, then mark "
                         "it fixed, saying what was done")
    if not x["reads"]:
        raise IssueError("say what it should read")
    if x["reads"] == x["quote"]:
        raise IssueError("what it should read is what it says")
    return x, FIXES[x["kind"]](root, x, x["reads"], by, commit)


def _layout_refused(root: Path, ref: str) -> bool:
    """Does the page, as just built, set a band plain because its patch no longer fits?"""
    page = Path(root) / "tei" / f"{layout.stem_for(ref, root)}.xml"
    return page.exists() and "<!-- patch refused" in page.read_text(encoding="utf-8")


def _called_fixed(root: Path, x: dict, refs: set[str], pages: list[str], by: str) -> dict:
    if refs and not pages:
        # Written, and no page says otherwise than it did: nobody is told it is mended.
        said = f"{x['kind']}: {x['reads']} was written, and no page changed"
        return {"issue": reply(root, x["id"], said, by), "pages": []}
    why = f"{x['kind']}: {x['reads']}"
    if broke := [r for r in pages if _layout_refused(root, r)]:
        why += f" (a layout on {' '.join(broke)} no longer fits its text: `ruling check`)"
    with db._alone(root):
        _write(root, [f"update `issue` set `kind` = {db._q(x['kind'])}, `reads` = "
                      f"{db._q(x['reads'])}, `state` = '{FIXED}', `why` = "
                      f"{db._q(why)}, `closed_by` = {db._q(by)} "
                      f"where book = {db._q(layout.stem(root))} and `id` = {x['id']};"],
               f"issue {x['id']}: {FIXED}", by)
    return {"issue": get(root, x["id"]), "pages": pages}


# --- listing them ------------------------------------------------------------------------

_KEYED = re.compile(r"\d+")


def order(x: dict) -> tuple:
    """A page's issues where the page has them, those on no page last."""
    return (not x["ref"], x["ref"], [int(n) for n in _KEYED.findall(x["line"])][-1:], x["id"])


def listed(root: Path, refs: set[str] | None = None, states: tuple[str, ...] = (OPEN, YOURS),
           kind: str = "", by: str = "", target: str = "",
           tick: Callable | None = None, book: Book | None = None) -> list[dict]:
    """The issues that fit, in the book's order, each with `again` where what it is on has
    gone since. `by` is `ed`, a `model:NAME`, or `agents` for every one of those."""
    out = [x for x in load(root) if (not states or x["state"] in states)
           and (refs is None or x["ref"] in refs) and (not kind or x["kind"] == kind)
           and (not target or x["target"] == target)
           and (not by or x["by"] == by or (by == "agents" and x["by"] != "ed"))]
    said, book = [], book or Book(root)
    for n, x in enumerate(sorted(out, key=order), 1):
        said.append({**x, "again": x["state"] in (OPEN, YOURS) and lost(root, x, book)})
        if tick:
            tick(x["ref"] or x["target"], n, len(out))
    return said
