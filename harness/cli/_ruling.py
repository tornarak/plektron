"""`harness ruling` — the rulings database: who puts a row in, who says yes to it, and
the files git holds (`harness/rulings_db.py`)."""
from __future__ import annotations

from pathlib import Path

import click

from .. import rulings_db as db
from ._common import action, arg, group, opt, out, prose, with_key

_TABLES = click.Choice(tuple(db.TABLES))


def register(cli):
    g = group(cli, "ruling", "the rulings database: every judgement about the book, "
              "each row saying who made it and who has read it over, and "
              "the files git holds of them", section="The passes")
    commit = lambda p, what: opt(p, "--commit", is_flag=True, help=f"{what}; report otherwise")
    by = lambda p: opt(p, "--by", required=True, metavar="WHO",
                       help="whose rows these are: `model:NAME`, or `ed` for the editor's own, "
                       "which a dispatched agent never gives")

    p = action(g, "create", run_create,
               help="make the workspace's database at rulings/.dolt, or add the tables it "
               "lacks, and fill it from the files in git it has never seen. All a clone runs")
    commit(p, "make and fill it")

    for name, fn, what in (
            ("add", run_add, "put a batch of new rows in, whole or not at all. The same answer "
             "as a row already there is no news; a different one is refused, with the row that "
             "is there"),
            ("change", run_change, "replace rows already there, whole or not at all; a column "
             "the batch's table leaves out stays as it is. A ratified row changes only "
             "`--by ed`. The old answer stays in `ruling log`")):
        p = action(g, name, fn, help=what)
        arg(p, "batches", nargs=-1, required=True, metavar="FILE...")
        by(p)
        opt(p, "--round", "round_", default="", metavar="ID",
            help="the round this batch belongs to, which `ruling round` opened [none]")
        commit(p, "write the rows")

    p = action(g, "withdraw", run_withdraw,
               help="take rows out, so that their questions are asked again; a ratified one "
               "only `--by ed`")
    arg(p, "table", type=_TABLES)
    arg(p, "names", nargs=-1, required=True, metavar="ROW...")
    by(p)
    commit(p, "take them out")

    p = action(g, "review", run_review,
               help="say that a coordinator has read rows over: those named, or every one a "
               "round put in or changed. Read them first. Never run by a dispatched agent. A "
               "row the editor has ratified stays the editor's, and the rank on the page "
               "stays as it was")
    arg(p, "table", type=_TABLES, required=False)
    arg(p, "names", nargs=-1, metavar="[ROW...]")
    opt(p, "--round", "round_", default="", metavar="ID",
        help="this book's rows of the round, of TABLE alone where it is named [none]")
    opt(p, "--by", required=True, metavar="WHO", help="who read them, `model:NAME`")
    commit(p, "mark them read")

    p = action(g, "ratify", run_ratify,
               help="the editor's yes to rows as they stand. Run on the editor's word, never by "
               "a dispatched agent. Who proposed each row stays")
    arg(p, "table", type=_TABLES)
    arg(p, "names", nargs=-1, required=True, metavar="ROW...")
    commit(p, "ratify them")

    p = action(g, "list", run_list, help="this book's rows of one table")
    arg(p, "table", type=_TABLES)
    opt(p, "--review", type=click.Choice(("mz", "model", "ed")), default=None,
        help="only the rows nobody has read over, a coordinator has, or the editor has "
        "ratified [all]")
    opt(p, "--round", "round_", default="", metavar="ID",
        help="only the rows this round put in or changed [all]")

    p = action(g, "query", run_query,
               help="one SQL `select` over the rulings of every book: a table as in `ruling "
               "list`, its columns those at the head of its file with `book` before them. A "
               "form is named by its key, `'{ke'let}'`, and answered by it")
    arg(p, "sql", metavar="SQL")

    p = action(g, "log", run_log, help="everything one row has said, oldest first")
    arg(p, "table", type=_TABLES)
    arg(p, "name", metavar="ROW")

    p = action(g, "round", run_round,
               help="the rounds, one a dispatch of agents, with how many rows of each nobody has "
               "read over (`ruling review`); or open one with `--what`, or say with "
               "`--faults` what went wrong in it")
    arg(p, "id", required=False, metavar="[ID]")
    opt(p, "--what", default=None, metavar="TEXT", help="what the round was sent to do")
    opt(p, "--faults", default=None, metavar="TEXT", help="what kept going wrong")
    opt(p, "--audit", is_flag=True,
        help="the coordinator's nets over the languages the round put in: a `ckt` ruling on "
        "a form holding a sort rare among forms ruled Chukchee, a `ckt` ruling beside another "
        "people's name, and every quote more than three rows share. Questions, not verdicts")
    commit(p, "write the round")

    p = action(g, "files", run_files,
               help="the files git holds, against the database: which are behind it and which "
               "were edited, row by row. Every write puts its own files out, so this is for "
               "repairs: `--write` brings the files level, `--load` the database")
    opt(p, "--write", is_flag=True, help="write out every file the database has gone on from")
    opt(p, "--load", is_flag=True, help="take the rows of every file that was edited")
    opt(p, "--force", is_flag=True,
        help="with --write, write over a file that was edited, losing the edit")
    commit(p, "write that side")


def _reported(a, rep: dict) -> int:
    """A write's counts and its lists; 1 where anything was refused."""
    out(a, {k: v for k, v in rep.items() if not isinstance(v, list)}, "batch")
    if rep.get("elsewhere"):
        out(a, with_key(rep["elsewhere"], a.root), "elsewhere", heading=True)
    if rep["errors"]:
        out(a, [{"error": e} for e in rep["errors"]], "errors", heading=True)
    return 1 if rep["errors"] else 0


def _unlevel(a, fn) -> int:
    """`fn`'s report; a file out of step with the database is a refusal, not a slip."""
    try:
        return _reported(a, fn())
    except db.Unlevel as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return 1


def run_create(a) -> int:
    d = db.home(a.root)
    there = (d / ".dolt").is_dir()
    done, errors, stray = [], [], []
    if a.commit:
        db.create(a.root)
        done, errors = db.load(a.root, new=True, stray=stray)
    out(a, {"database": str(d), "was_there": there, "files_loaded": 0 if errors else len(done),
            "committed": a.commit})
    return _loaded(a, errors, stray)


def _loaded(a, errors: list[str], stray: list[str]) -> int:
    if stray:
        out(a, [{"row": s} for s in stray], "loaded, though its place is gone", heading=True)
    if errors:
        out(a, [{"error": e} for e in errors], "errors", heading=True)
    return 1 if errors else 0


def _batch(a, change: bool) -> int:
    rows, errors = db.parse(a.root, [Path(b) for b in a.batches])

    def put() -> dict:
        rep = db.write(a.root, rows, a.by, a.round_, change, commit=a.commit and not errors)
        return {**rep, "errors": errors + rep["errors"]}
    return _unlevel(a, put)


def run_add(a) -> int:
    return _batch(a, change=False)


def run_change(a) -> int:
    return _batch(a, change=True)


def run_withdraw(a) -> int:
    return _unlevel(a, lambda: db.withdraw(a.root, a.table, list(a.names), a.by, a.commit))


def run_review(a) -> int:
    if bool(a.names) == bool(a.round_):
        raise click.UsageError("name the rows of a TABLE, or a --round")
    return _unlevel(a, lambda: db.review(a.root, a.by, a.table or "", list(a.names), a.round_,
                                         a.commit))


def run_ratify(a) -> int:
    return _unlevel(a, lambda: db.ratify(a.root, a.table, list(a.names), a.commit))


def run_list(a) -> int:
    rows = (db.in_round(a.root, a.table, a.round_) if a.round_ else db.read(a.root, a.table))
    out(a, [{k: v for k, v in r.items() if k != "book"}
            for r in db.named(a.root, a.table, [r for r in rows
                                                if a.review in (
                                                    None, r["review"].split(":")[0])])])
    return 0


def run_query(a) -> int:
    # Only a form needs the book's words read, which takes seconds.
    plain = a.sql.isascii() and "{" not in a.sql
    out(a, db.query(a.root, a.sql if plain else prose(a, a.sql, "SQL")))
    return 0


def run_log(a) -> int:
    rows = db.log(a.root, a.table, a.name)
    if not rows:
        raise click.UsageError(f"{a.table} {a.name}: no such row, now or before")
    out(a, rows)
    return 0


def run_round(a) -> int:
    cells = {"what": a.what, "faults": a.faults}
    if a.id is None:
        if any(v is not None for v in cells.values()):
            raise click.UsageError("name the round")
        out(a, db.rounds(a.root))
        return 0
    if a.audit:
        from ..rulings import audit
        # Measurement for the coordinator; it never changes the exit code.
        for name, rows in audit(a.root, db.in_round(a.root, "language", a.id)).items():
            out(a, with_key(rows, a.root), name, heading=True)
        if all(v is None for v in cells.values()):
            return 0
    if all(v is None for v in cells.values()):
        raise click.UsageError("--what opens a round, --faults says what went wrong in it")
    for c in ("what", "faults"):
        if cells[c]:
            cells[c] = prose(a, cells[c], f"--{c}")
    out(a, db.set_round(a.root, a.id, commit=a.commit, **cells))
    return 0


def run_files(a) -> int:
    if a.write and a.load:
        raise click.UsageError("--write and --load go opposite ways; name one")
    if a.force and not a.write:
        raise click.UsageError("--force goes with --write")
    errors, stray = [], []
    if a.load:
        done, errors = db.load(a.root, commit=a.commit, stray=stray)
    elif a.write:
        try:
            done = db.write_files(a.root, a.force, commit=a.commit)
        except db.Unlevel as e:
            done, errors = [], [str(e)]
    else:
        files, rows = db.differences(a.root)
        out(a, files, "files")
        out(a, rows, "rows")
        return 1 if files else 0
    out(a, {"files": done, "committed": bool(a.commit and done and not errors)}, "wrote")
    return _loaded(a, errors, stray)
