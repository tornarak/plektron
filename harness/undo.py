"""The last save taken back: `ruling undo`, and the button on the reading view.

Every save of the rulings and the issues is one commit in the workspace's database, which
all its books share, so the last one may be another book's. One nobody has yet is dropped from
the history; one that was pushed is undone by a new save, since the remote keeps its history.

**Only the editor's own saves, and only the newest.** It stops at an agent's save, at a
merge, at the database's upkeep, and at a save that wrote a file too (`rulings_db.FILES`),
which it would leave as it is. Design: `docs/superpowers/specs/2027-01-01-undo-delete-design.md`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from . import issues, layout
from . import rulings_db as db
from .refs import ref_of_line

#: How the message of a save that undoes a pushed one begins: `undo HASH: what it undid`.
_UNDOES = re.compile(r"undo ([0-9a-v]{32}): ")
_AUTHOR = "ed <harness@example.invalid>"
#: The cells that say when and by whom, which tell the editor nothing of what goes.
_UNSAID = ("made", "before", "after", "seen", "line", "ref", "on")


class UndoError(ValueError):
    """Why the last save was not taken back."""


@dataclass(frozen=True)
class Last:
    """The newest save that is not undone already."""
    commit: str = ""
    book: str = ""
    made: str = ""
    what: str = ""
    #: `{table, row, did, was, now}`, the last two in words.
    rows: list[dict] = field(default_factory=list)
    #: What is built again after it: the book's root and the page.
    pages: list[tuple[Path, str]] = field(default_factory=list)
    pushed: bool = False
    refused: str = ""


def _newest(d: Path) -> tuple[dict, str]:
    """The commit that would be undone, and why it may not be."""
    log = db._sql(d, "select l.commit_hash, l.committer, l.date, l.message, count(a.parent_hash) "
                     "as parents, min(a.parent_hash) as parent from (select * from dolt_log limit "
                     "400) l left join dolt_commit_ancestors a on a.commit_hash = l.commit_hash "
                     "group by l.commit_hash, l.committer, l.date, l.message, l.commit_order "
                     "order by l.commit_order desc;")
    gone: set[str] = set()
    for r in log:
        if m := _UNDOES.match(r["message"]):
            gone |= {r["commit_hash"], m[1]}
        elif r["commit_hash"] not in gone:
            return r | {"head": log[0]["commit_hash"]}, _why_not(r)
    raise UndoError("everything lately saved is undone already")


def _local(said: str) -> str:
    """Dolt's time, which is UTC, by this machine's clock."""
    at = datetime.fromisoformat(said[:19]).replace(tzinfo=UTC)
    return at.astimezone().strftime("%Y-%m-%dT%H:%M:%S")


def _why_not(r: dict) -> str:
    what, *more = r["message"].split("\n")
    files = next((x.removeprefix(db.FILES) for x in more if x.startswith(db.FILES)), "")
    if r["committer"] == "harness" or r["parents"] != 1 or what in ("tables", db._CHANGED) \
            or ": a column for " in what:
        return f"the newest save is the harness's own, and not one of yours ({what})"
    if r["committer"] != "ed":
        return f"the newest save is not yours but {r['committer']}'s ({what})"
    if files:
        return (f"it changed {files} too, which this cannot put back: change it where it was "
                "changed, the line in `reading edit`, the paragraph in `zones edit`, the English or "
                "the entry on its own screen")
    if db.PARTED in more:
        return ("another save came into the middle of it, and it is in parts: undone, its first part "
                f"would stay. Change it by hand ({what})")
    return ""


def _moved(d: Path, r: dict) -> list[dict]:
    """Every row the commit added, changed or took out: `{table, book, did, was, now}`, the
    last two its cells, empty where it was not there."""
    has, out = db._has(d), []
    tables = [t for t in (*db.TABLES, *issues.TABLES[::-1]) if t in has]
    got = db._answers(d, "\n".join(
        f"select * from dolt_diff({db._q(r['parent'])}, {db._q(r['commit_hash'])}, {db._q(t)});"
        for t in tables))
    for t, rows in zip(tables, got, strict=True):
        for x in rows:
            was, now = ({c: str(x[f"{side}_{c}"]) for c in has[t] if x.get(f"{side}_{c}") is not None}
                        for side in ("from", "to"))
            out.append({"table": t, "book": (now or was)["book"], "was": was, "now": now,
                        "did": "changed" if was and now else "added" if now else "removed"})
    return out


def _named(root: Path, x: dict) -> str:
    r = x["now"] or x["was"]
    if x["table"] == "issue":
        return f"#{r['id']}"
    if x["table"] == "issue_note":
        return f"#{r['issue']}, reply {r['n']}"
    return "/".join(r.get(c, "") for c in db.TABLES[x["table"]].key)


def _said(x: dict, side: str) -> str:
    """One side of a row in words: all it says, or, of one that was changed, what differs."""
    r, other = x[side], x["now" if side == "was" else "was"]
    keys = ("id", "issue", "n") if x["table"] in issues.TABLES else db.TABLES[x["table"]].key
    return " · ".join(f"{c}: {v}" for c, v in r.items()
                      if v and c not in (*keys, *_UNSAID, "book") and other.get(c) != v)


def _pages(books: dict[str, Path], moved: list[dict]) -> list[tuple[Path, str]]:
    """The pages these rows reach: where a row is of a place, that page and those beside it;
    where it is of a form, every page that prints it."""
    from .generate import gen_path
    from .readings import text_refs
    from .search import passages, standing
    out: dict[tuple[Path, str], None] = {}
    for book in dict.fromkeys(x["book"] for x in moved):
        root, refs, forms = books[book], set(), set()
        for x in (x for x in moved if x["book"] == book and x["table"] in db.TABLES
                  and x["table"] not in (db.DOUBT, *db.OFF_THE_PAGE)):
            r, key = x["now"] or x["was"], db.TABLES[x["table"]].key
            if at := next((p for c in key if c in db._PLACES and (p := ref_of_line(r.get(c, "")))), ""):
                refs |= issues._beside(root, at)
            elif form := r.get("form") or r.get("word"):
                forms |= {form, form.replace("-", "")}      # the page may have it either way
            else:
                refs |= set(text_refs(root))                # how the book prints a reference
        if forms:
            refs |= {h["page"] for f in standing(passages(root), sorted(forms), ("", -1))
                     for h in f["hits"]}
        out |= dict.fromkeys((root, ref) for ref in sorted(refs) if gen_path(ref, root).exists())
    return list(out)


def _lost(books: dict[str, Path], moved: list[dict]) -> str:
    """Why what would be put back no longer fits the encyclopedia."""
    from .entities import load
    for x in moved:
        to = x["was"].get("entity", "none") if x["table"] == "entity_link" else "none"
        if to != "none" and to not in load(books[x["book"]]):
            return f"it would link to {to} again, and there is no such entry now"
    return ""


def last(root: Path, keyed: bool = False) -> Last:
    """What `undo` would take back; `refused` says why it would not. `keyed` writes each
    native form as its key, for a terminal a model may read."""
    from .names import keyed as as_keys
    books = db.books(root)
    with db._alone(root) as d:
        try:
            r, why = _newest(d)
        except UndoError as e:
            return Last(refused=str(e))
        moved = _moved(d, r) if not why else []
        pushed = db._published(d, [r["commit_hash"]])
    if not why and (odd := {x["book"] for x in moved} - set(books)):
        why, moved = f"it is of {', '.join(sorted(odd))}, a book that is not here", []
    why = why or _lost(books, moved)
    rows = [{"table": x["table"], "row": _named(root, x), "did": x["did"], "was": _said(x, "was"),
             "now": _said(x, "now")} for x in moved]
    if keyed:
        rows = [{k: as_keys(v, books[x["book"]]) for k, v in row.items()}
                for row, x in zip(rows, moved, strict=True)]
    return Last(commit=r["commit_hash"], made=_local(r["date"]), pushed=pushed, refused=why,
                book=", ".join(dict.fromkeys(x["book"] for x in moved)), rows=rows,
                what=r["message"].split("\n")[0],
                pages=[] if why else _pages(books, moved))


def undo(root: Path, commit: str) -> dict:
    """Take back the save `commit`, which `last` showed, and build again the pages it reached.
    Refused where it is not the newest any more, and nothing is changed. Once it is taken back
    nothing raises: `unbuilt` says which pages could not be built, and why."""
    was = last(root)
    if was.refused:
        raise UndoError(was.refused)
    with db._alone(root) as d:
        r, why = _newest(d)
        if r["commit_hash"] != commit or was.commit != commit:
            raise UndoError("something was saved since this was shown: look at it again")
        if why or db._sql(d, "select table_name from dolt_status;"):
            raise UndoError(why or "the database holds a write that was never finished: "
                                   "`harness ruling create --commit` finishes it")
        pushed = db._published(d, [commit])
        if r["head"] == commit and not pushed:
            db._sql(d, f"call dolt_reset('--hard', {db._q(r['parent'])});")
        else:
            try:
                db._sql(d, f"call dolt_revert({db._q(commit)}, '--author', {db._q(_AUTHOR)}); "
                           f"call dolt_commit('--amend', '-m', {db._q(f'undo {commit}: {was.what}')}, "
                           f"'--author', {db._q(_AUTHOR)});")
            except db.DbError as e:
                db._sql(d, f"call dolt_reset('--hard', {db._q(r['head'])});")
                raise UndoError(f"it could not be taken back, and nothing was changed: {e}") from None
        db._reread(d)
    here, built, unbuilt = Path(root).resolve(), [], []
    for book in dict.fromkeys(b for b, _ in was.pages):
        refs = {ref for b, ref in was.pages if b == book}
        try:
            at = issues._build(book, refs)
        except Exception as e:                  # whatever it was, the save is undone
            unbuilt.append(f"{layout.stem(book)} {' '.join(sorted(refs))}: {e}")
            continue
        built += at if book.resolve() == here else [f"{layout.stem(book)}-{ref}" for ref in at]
    return {"undone": commit, "what": was.what, "book": was.book, "pages": built, "pushed": pushed,
            "unbuilt": "; ".join(unbuilt)}
