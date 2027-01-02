"""`harness ruling` — the rulings database: who puts a row in, who says yes to it, and
where it is kept (`harness/rulings_db.py`)."""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import click

from .. import rulings_db as db
from ..cards import LISTS
from ..questions import KINDS
from ..render import progress
from ..review import DEFAULT_FONT, DEFAULT_FONT_SIZE
from ..rounds import ROWS
from ._common import (
    REF_HELP,
    action,
    add_all,
    arg,
    exclusive,
    group,
    opt,
    out,
    page_refs,
    prose,
    refs_arg,
    say_unread,
    sit_down,
    verdict,
    with_key,
)

AGENTS = ("layout", "word", "entry", "picture")
_TABLES = click.Choice(tuple(db.TABLES))


def register(cli):
    g = group(cli, "ruling", "the rulings database: every judgement about the book, "
              "each row saying who made it and who has read it over, and every question "
              "the text leaves open for one",
              sections=("The pass", "The editor's answers", "The database"))
    commit = lambda p, what: opt(p, "--commit", is_flag=True, help=f"{what}; report otherwise")
    by = lambda p: opt(p, "--by", required=True, metavar="WHO",
                       help="whose rows these are: `model:NAME`, or `ed` for the editor's own, "
                       "which a dispatched agent never gives")

    p = action(g, "open", run_open, section="The pass",
               help="what the text leaves open for a ruling, counted by kind: what an "
               "unlabelled block is, what runs across a page turn, which note runs over, "
               "which half of a compound is English, what a native word is and means, whether "
               "a line-end hyphen belongs, which words no dictionary has, and what a picture nobody "
               "has described shows. With --kind, "
               "those questions; and what is doubted, and what nobody has read over. Always "
               "exits 0")
    refs_arg(p, all_="every page with a text, and every leaf with a caption")
    opt(p, "--kind", type=click.Choice(tuple(KINDS)), default=None,
        help="list the questions of this kind, each by the name its answer goes by [counts]")

    p = action(g, "queue", run_queue, section="The pass",
               help="cut the open questions of these pages into batches for a new round of "
               "agents, and print the prompt to send to each. The batches are kept as cut, so "
               "an agent may start at any time; a question another round has out is left to it. "
               "Any number of rounds may run at once. Report by default"
               "\n\nROUND: a name for the round, new to this book.")
    arg(p, "round_", metavar="ROUND")
    refs_arg(p, all_="every page with a text, and every leaf with a caption")
    opt(p, "--what", required=True, metavar="TEXT", help="what the round is sent to do")
    opt(p, "--agent", "agents", type=click.Choice(AGENTS), multiple=True,
        help="which agents the round is for; may be given twice. `entry` goes after `word`, "
        "since it starts from what a word is said to mean; `picture` says what each picture "
        "shows, those of the entries too with --all [layout and word]")
    opt(p, "--names", default=None, metavar="FILE",
        help="with `--agent entry`, ask of these names only, one on a line as `ruling open "
        "--kind no_entry` has them, a native one as its `{key}`; `#` begins a comment "
        "[every name]")
    by(p)
    commit(p, "open the round and queue it")

    p = action(g, "claim", run_claim, section="The pass",
               help="an agent's: take the round's next batch and print it whole, its questions "
               "and where their answers go. Exit 1 when every batch is taken")
    arg(p, "round_", metavar="ROUND")
    arg(p, "agent", type=click.Choice(AGENTS))
    opt(p, "--batch", default="", metavar="ID", help="that batch, and no other [the next]")

    p = action(g, "reconcile", run_reconcile, section="The pass",
               help="what came back of a round: each batch waiting, out with an agent or back, "
               "what of it is open still, and how many of its rows nobody has read over. Bare, "
               "every round. Exit 1 where a batch was taken and has not come back, or a row is "
               "unread: the round is not finished")
    arg(p, "round_", required=False, metavar="[ROUND]")
    opt(p, "--faults", default=None, metavar="TEXT",
        help="say what kept going wrong in the round")
    opt(p, "--release", is_flag=True,
        help="offer again each batch that was taken and has not come back, once its agent is "
        "known to be gone")
    opt(p, "--withdraw", is_flag=True,
        help="take out of the round each batch no agent has taken; what it asks is open to "
        "another round")
    commit(p, "write the faults, release, or withdraw")

    p = action(g, "review", run_review, section="The pass",
               help="a coordinator's reading of what a round wrote. Bare, hands over the next "
               "rows nobody has read, the doubtful first, each with the places it rests on; "
               "with --answers, takes in what the coordinator says of them. An entry comes with its "
               "spellings, and a spelling of an older entry by itself. Each row is "
               "answered by name: `right` or `drop` in a table of `table | row | says`, a row "
               "of its own table where it should say something else, a row of `doubt` where it "
               "is the editor's to say. A row nobody names stays unread. Never run by a "
               "dispatched agent"
               "\n\nROUND: without one, every unread row of the book.")
    arg(p, "round_", required=False, metavar="[ROUND]")
    opt(p, "--by", required=True, metavar="WHO",
        help="who is reading, `model:NAME`. Nobody is handed a row they wrote")
    opt(p, "--answers", default=None, metavar="FILE", help="what they say of the rows [none]")
    opt(p, "--share", default="1/1", metavar="K/N",
        help="this coordinator's part of the rows, where N read a round between them [1/1]")
    opt(p, "--size", type=click.IntRange(1), default=ROWS, metavar="N",
        help=f"how many rows to hand over [{ROWS}]")
    commit(p, "write the answers")

    p = action(g, "twice", run_twice, section="The pass",
               help="the words drawn to be ruled twice, by an agent that sees nothing of the "
               "first ruling: `read_twice` in project.json is their share of the words a model "
               "ruled and a coordinator read. Where the two differ is a doubt for the editor, "
               "and the editor's answers give the rate of errors that got past the "
               "coordinator. Holds nothing up; always exits 0")
    opt(p, "--by", default="", metavar="WHO",
        help="what the second agents run on, `model:NAME`; wanted to lay a round out")
    opt(p, "--commit", is_flag=True, help="bring in the second rulings once every batch is "
        "back; where none is out, lay out a copy of the book with the drawn words unruled and "
        "print the prompt to send. Report otherwise")

    p = action(g, "doubts", run_doubts, section="The editor's answers",
               help="what the agents and the coordinator leave for the editor: each row, what "
               "stands, what each of them would say and why, and the places it rests on. "
               "Always exits 0")

    p = action(g, "answer", run_answer, section="The editor's answers",
               constraints=(exclusive("set_", "dismiss"), exclusive("note", "dismiss")),
               help="the editor's answer, in any table. Bare, the row is right as it stands; "
               "with --set, it says that, and is made where there was none. What was doubted "
               "of it is settled. Run on the editor's word, never by a dispatched agent. "
               "Report by default"
               "\n\nROW: as `ruling list`, `ruling open` and `ruling doubts` name it. A "
               "misprint may be named PP-NNN/PRINTED where one line of the page prints it.")
    arg(p, "table", type=_TABLES)
    arg(p, "names", nargs=-1, required=True, metavar="ROW...")
    opt(p, "--set", "set_", multiple=True, metavar="COLUMN=VALUE",
        help="what a column should say; may be given several times. `ruling about TABLE` "
        "lists them [as it stands]")
    opt(p, "--note", default=None, metavar="TEXT", help="kept with the row [as it stands]")
    opt(p, "--dismiss", is_flag=True,
        help="take away what is doubted of it, and rule nothing")
    commit(p, "write it")

    p = action(g, "note", run_note, section="The editor's answers",
               help="set a short note of the editor's below a paragraph, a footnote or a "
               "table's cell, quoting the words it follows. They are the book's as the edition "
               "reads it, or its English translation's. The page file is not touched. Report "
               "by default"
               f"\n\nPP-NNN: {REF_HELP}.")
    arg(p, "ref", metavar="PP-NNN")
    opt(p, "--after", required=True, metavar="TEXT",
        help="the words the note follows; one block of the page has them")
    opt(p, "--says", required=True, metavar="TEXT", help="the note")
    opt(p, "--by", required=True, metavar="WHO",
        help="`ed` for the editor's own, or `model:NAME` for a model's draft")
    commit(p, "write the row")

    p = action(g, "see", run_see, section="The editor's answers",
               help="set a line below a paragraph, a footnote or a table's cell that leads to "
               "where its matter is told elsewhere: a section or a page of any book of the "
               "workspace. The line names the chapter, the section and the page itself. Report "
               "by default"
               f"\n\nPP-NNN: {REF_HELP}.")
    arg(p, "ref", metavar="PP-NNN")
    opt(p, "--after", required=True, metavar="TEXT",
        help="words of the paragraph; one block of the page has them")
    opt(p, "--to", "goes_to", required=True, metavar="PLACE",
        help="a section, `chukchi:chXXI.8` (its id in that book's Contents), or a page, "
        "`chukchi-3-120`")
    opt(p, "--by", required=True, metavar="WHO",
        help="`ed` for the editor's own, or `model:NAME` for a model's proposal")
    commit(p, "write the row")

    p = action(g, "edit", run_edit, section="The editor's answers",
               help="the editor's screen, on 127.0.0.1: one question after another, each with "
               "the places in the book that decide it, its strip of the scan where that helps, "
               "and its answers. What the agents doubt first, then what the text leaves open. "
               "Every save is a row of the editor's. By hand alone it needs no round before "
               f"it\n\nPP-NNN: {REF_HELP}. Several may be given.")
    arg(p, "ref", metavar="PP-NNN", nargs=-1, required=False)
    add_all(p, "every page, as with none named")
    opt(p, "--kind", type=click.Choice(list(LISTS)), default=None,
        help="this list alone [every one]")
    opt(p, "--port", type=int, default=8735, help="this page's door onto the shared server")
    opt(p, "--font", default=None, metavar="NAME", help=f"font of the boxes, before the "
        f"standing fallbacks [{DEFAULT_FONT}]")
    opt(p, "--font-size", type=int, default=None, metavar="PX",
        help=f"size of their text [{DEFAULT_FONT_SIZE}]")

    p = refs_arg(action(g, "patch", run_patch, section="The editor's answers",
               help="the MainZone-Other bands a structure patch could set — each "
               "band's patch in tei/patches/ and whether the generator spliced it, "
               "and its draft in review/PP-NNN/patches/, checked the same way: it "
               "loads, and its text is the band's with nothing the generator marked "
               "cut in two. A footnote or a caption, most of which are one paragraph, "
               "only where it has one of the two or --at names it. --by writes a skeleton draft for each band with none; "
               "--commit installs each draft that passes. Exit 1 on a refused draft"),
               all_="every page holding both gt/ocr/ and gt/zones/")
    opt(p, "--by", type=str, default=None, metavar="WHO",
        help="write a skeleton draft for each band holding neither a spliced "
             "patch nor a draft, as `ed` or `model:NAME` — a refused patch's file "
             "is copied for revision [none]")
    opt(p, "--at", multiple=True, metavar="LINE",
        help="a footnote too, by the @ID of its first line (`lines list`), or a caption, "
             "by its box (fig_2-030_002). Repeatable [none]")
    opt(p, "--commit", is_flag=True,
        help="install each draft that passes into tei/patches/ and remove it "
             "from review/; a model's at proposed only")

    action(g, "check", run_check, section="The editor's answers",
           help="every ruling whose place in the text is gone: a hyphen no line-end break "
           "reaches, a note line that heads no markerless note, a form no handle is, a ruling "
           "on a place whose line no longer carries its form, a band, page join, patch, "
           "misprint, line swap or entity link whose anchor is gone. Builds every generatable "
           "page in memory and asks the generator which rulings it consulted; writes nothing. "
           "Exit 1 on a dead ruling on a place, misprint or line swap, which answer "
           "differently rather than ask again")

    p = action(g, "create", run_create, section="The database",
               help="fetch the workspace's database into rulings/ from the git remote "
               "`origin`, all a clone runs; make one where there is no remote; or bring one "
               "that is there up to date")
    opt(p, "--empty", is_flag=True,
        help="make one with no rulings in it, for a new workspace whose remote has none")
    commit(p, "fetch or make it")

    for name, fn, what in (
            ("add", run_add, "put a batch of new rows in, whole or not at all. The same answer "
             "as a row already there is no news; a different one is refused, with the row that "
             "is there"),
            ("change", run_change, "replace rows already there, whole or not at all; a column "
             "the batch's table leaves out stays as it is. A ratified row changes only "
             "`--by ed`. The old answer stays in `ruling log`")):
        p = action(g, name, fn, section="The database", help=what + (
            ". FILE is markdown tables, every line between pipes. A native word is written "
            "as its key, `{Ai'g.i_nto}`, in a note as in a form, and never in its own "
            "letters; a `lang` row's note quotes the book, three words or more, in straight "
            "double quotes"))
        arg(p, "batches", nargs=-1, required=True, metavar="FILE...")
        by(p)
        opt(p, "--round", "round_", default="", metavar="ID",
            help="the round this batch belongs to, which `ruling queue` opened [none]")
        commit(p, "write the rows")

    p = action(g, "withdraw", run_withdraw, section="The database",
               help="take rows out, so that their questions are asked again; a ratified one "
               "only `--by ed`")
    arg(p, "table", type=_TABLES)
    arg(p, "names", nargs=-1, required=True, metavar="ROW...")
    by(p)
    commit(p, "take them out")

    p = action(g, "undo", run_undo, section="The database",
               help="the editor's: take back the last save, of whichever book, and build again "
               "the pages it reached; without --commit, what that is")
    commit(p, "take it back")

    p = action(g, "list", run_list, section="The database",
               help="this book's rows of one table; without a table, how many rows each has, by "
               "who made them and who has read them over")
    arg(p, "table", type=_TABLES, required=False)
    opt(p, "--review", type=click.Choice(("mz", "model", "ed")), default=None,
        help="only the rows nobody has read over, a coordinator has, or the editor has "
        "ratified [all]")
    opt(p, "--round", "round_", default="", metavar="ID",
        help="only the rows this round put in or changed [all]")
    opt(p, "--books", is_flag=True,
        help="count every book of the workspace, each by itself; takes no TABLE [this one]")

    p = action(g, "query", run_query, section="The database",
               help="one SQL `select` over the rulings of every book: a table as in `ruling "
               "list`, its columns those `ruling about` gives with `book` before them. A "
               "form is named by its key, `'{ke'let}'`, and answered by it")
    arg(p, "sql", metavar="SQL")

    p = action(g, "log", run_log, section="The database", help="everything one row has said, oldest first")
    arg(p, "table", type=_TABLES)
    arg(p, "name", metavar="ROW")

    p = action(g, "about", run_about, section="The database", help="what a table's rows judge, and what each column says")
    arg(p, "table", type=_TABLES, required=False)

    p = action(g, "push", run_push, section="The database",
               help="put the database, history and all, in the git remote `origin`, under a ref "
               "no branch shows. The editor's to run, like any push")
    commit(p, "push")

    p = action(g, "pull", run_pull, section="The database",
               help="take in the rulings the git remote has and this database has not; where the "
               "two rule one thing differently, nothing")
    commit(p, "take them in")


def _reported(a, rep: dict) -> int:
    """A write's counts and its lists; 1 where anything was refused."""
    out(a, {k: v for k, v in rep.items() if not isinstance(v, list)}, "batch")
    if rep.get("elsewhere"):
        out(a, with_key(rep["elsewhere"], a.root), "elsewhere", heading=True)
    if rep["errors"]:
        out(a, [{"error": e} for e in rep["errors"]], "errors", heading=True)
    return 1 if rep["errors"] else 0


def run_create(a) -> int:
    d = db.home(a.root)
    if a.commit:
        how = db.create(a.root, a.empty)
    elif db.exists(a.root):
        how = "there"
    else:
        how = "fetched" if not a.empty and db.origin(a.root) else "empty"
    out(a, {"database": str(d), "was": how, "committed": a.commit})
    return 0


def run_about(a) -> int:
    for t in (a.table,) if a.table else db.TABLES:
        out(a, {"table": t, "columns": " ".join(db.columns(t)), "about": db.TABLES[t].about})
    return 0


def run_push(a) -> int:
    out(a, db.push(a.root, a.commit))
    return 0


def run_pull(a) -> int:
    out(a, db.pull(a.root, a.commit))
    return 0


def _batch(a, change: bool) -> int:
    rows, errors = db.parse(a.root, [Path(b) for b in a.batches])

    def put() -> dict:
        rep = db.write(a.root, rows, a.by, a.round_, change, commit=a.commit and not errors)
        if a.round_ and a.commit and not (errors or rep["errors"]):
            from ..rounds import came_back
            came_back(a.root, a.round_, [Path(b) for b in a.batches])
        return {**rep, "errors": errors + rep["errors"]}
    return _reported(a, put())


def run_add(a) -> int:
    return _batch(a, change=False)


def run_change(a) -> int:
    return _batch(a, change=True)


def run_withdraw(a) -> int:
    return _reported(a, db.withdraw(a.root, a.table, list(a.names), a.by, a.commit))


def run_undo(a) -> int:
    from .. import undo as U
    was = U.last(a.root, keyed=True)
    out(a, {"save": was.what, "book": was.book, "made": was.made, "pushed": was.pushed,
            "pages": " ".join(ref for _, ref in was.pages), "refused": was.refused}, "last")
    if was.rows:
        out(a, was.rows, "takes back", heading=True)
    if was.refused:
        return 1
    if was.pushed:
        click.echo("this was pushed: the old text stays in the public history", err=True)
    if a.commit:
        got = U.undo(a.root, was.commit)
        out(a, {"undone": got["what"], "built": " ".join(got["pages"])}, "undone", heading=True)
        if got["unbuilt"]:
            click.echo(f"undone, but these pages could not be built: {got['unbuilt']}", err=True)
    return 0


def run_list(a) -> int:
    if a.table and a.books:
        raise click.UsageError("--books counts every table: leave the TABLE out")

    def rows(root: Path) -> dict[str, list[dict]]:
        got = db.in_round(root, a.round_) if a.round_ else {
            t: db.read(root, t) for t in ((a.table,) if a.table else db.TABLES)}
        return {t: [r for r in rs if a.review in (None, r["review"].split(":")[0])]
                for t, rs in got.items()}
    if a.table:
        out(a, [{k: v for k, v in r.items() if k != "book"}
                for r in db.named(a.root, a.table, rows(a.root).get(a.table, []))])
        return 0
    out(a, [{**({"book": book} if a.books else {}), "table": t, "by": by, "review": read, "rows": n}
            for book, root in (db.books(a.root) if a.books else {"": a.root}).items()
            for t, rs in rows(root).items()
            for (by, read), n in sorted(Counter((r["by"], r["review"]) for r in rs).items(),
                                        key=lambda x: (-x[1], x[0]))])
    return 0


def _quoted(sql: str) -> str:
    """The query with each `{key}` a string of SQL's, whether or not it was written as one,
    and an apostrophe doubled in a key, as SQL has it, single."""
    out, inside = [], False
    for part in re.split(r"(\{[^}]*\})", sql):
        if part.startswith("{") and part.endswith("}"):
            key = part.replace("''", "'")
            out.append(key if inside else f"'{key}'")
        else:
            inside ^= part.count("'") % 2 == 1
            out.append(part)
    return "".join(out)


def run_query(a) -> int:
    # Only a form needs the book's words read, which takes seconds.
    plain = a.sql.isascii() and "{" not in a.sql
    out(a, db.query(a.root, a.sql if plain else prose(a, _quoted(a.sql), "SQL")))
    return 0


def run_log(a) -> int:
    rows = db.log(a.root, a.table, a.name)
    if not rows:
        raise click.UsageError(f"{a.table} {a.name}: no such row, now or before")
    out(a, rows)
    return 0


def run_open(a) -> int:
    from .. import questions as Q
    refs = page_refs(a) or Q.pages(a.root)
    with progress("asking") as tick:
        got = Q.ask(a.root, refs, (a.kind,) if a.kind else tuple(Q.KINDS), tick)
    if a.kind:
        out(a, [Q.short(a.kind, r, a.root) for r in got[a.kind]], a.kind)
        return 0
    rows = [{"kind": k, "open": len(rs), "pages": len({r["ref"] for r in rs}),
             "first": rs[0]["ref"] if rs else "", "asks": Q.KINDS[k].asks}
            for k, rs in got.items()]
    out(a, rows, "open")
    doubted = {(r["about"], r["named"]) for r in db.stored(a.root, db.DOUBT)}
    out(a, {"doubted": len(doubted), "unread": db.unread(a.root)}, "answered", heading=True)
    return 0


def _new_round(a, commit: bool, **cells) -> dict:
    return db.set_round(a.root, a.round_, commit=commit,
                        **{k: prose(a, v, f"--{k}") for k, v in cells.items() if v})


def run_queue(a) -> int:
    from .. import questions as Q
    from ..dispatch import Unready
    from ..rounds import NoRound, cut, folder, queue, read_names
    if a.by == "ed" or not db.MAKER.fullmatch(a.by):
        raise click.UsageError(f"--by {a.by!r}: `model:NAME`, what the agents run on")
    if a.names and tuple(a.agents) != ("entry",):
        raise click.UsageError("--names is for --agent entry, by itself")
    try:
        if (folder(a.root, a.round_) / "queue.json").exists():
            raise NoRound(f"round {a.round_} is queued already: name another")
        with progress("asking") as tick:
            agents = tuple(a.agents) or AGENTS[:2]
            refs = page_refs(a) or Q.pages(a.root)
            got = cut(a.root, a.round_, refs, a.by, tick, agents=agents,
                      names=read_names(Path(a.names)) if a.names else None)
        out(a, [{"batch": b["id"], "questions": sum(map(len, b["asks"].values())),
                 **{k: len(b["asks"].get(k, ())) for k, v in Q.KINDS.items()
                    if v.agent in agents}}
                for b in got["batches"]], "batches")
        if "entry" in agents and (n := len(Q.ask(a.root, refs, ("word",))["word"])):
            print(f"{n} word(s) of these pages have no meaning yet: the word agents go first",
                  file=sys.stderr)
        if got["elsewhere"]:
            print(f"{got['elsewhere']} question(s) another round has out", file=sys.stderr)
        if got["not_here"]:
            print(f"{len(got['not_here'])} picture(s) with no file here, dealt to nobody: "
                  f"{', '.join(got['not_here'])}", file=sys.stderr)
        if not a.commit or not got["batches"]:
            return 0
        _new_round(a, True, what=a.what)
        queue(a.root, got)
        _prompts(a.root, a.round_, got["batches"], a.by)
    except (NoRound, Unready) as e:
        raise click.ClickException(str(e)) from None
    return 0


def _prompts(root: Path, id_: str, batches: list[dict], by: str) -> None:
    """What to send, on stderr: the same words to every agent of a kind."""
    from ..dispatch import repo_root, template
    for agent in dict.fromkeys(b["agent"] for b in batches):
        text = template(repo_root(), (f"<!-- CLAIM:{agent} -->", f"<!-- /CLAIM:{agent} -->"),
                        Path(".claude/skills/rule-pages/dispatch.md")).format(
            root=Path(root).resolve(), round=id_, by=by)
        n = sum(b["agent"] == agent for b in batches)
        click.echo(f"\nTo each of {n} `{agent}-agent`(s), unedited:\n\n{text}", err=True)


def run_twice(a) -> int:
    from .. import rounds as R
    from .. import rulings_twice as W
    from ..readings import wilson
    if a.commit and not a.by and not W.laid(a.root):
        raise click.UsageError("--by: what the second agents run on, `model:NAME`")
    got = W.take(a.root) if a.commit else {
        "state": "being ruled" if W.laid(a.root) else "none out"}
    m, words = W.measure(a.root), W.drawn(a.root)
    todo = [f for f in words if f not in W.load(a.root)]
    settled = m["twice"] - m["open"]
    lo, hi = wilson(m["wrong"], settled)
    out(a, {"drawn": len(words), **m, "to_rule": len(todo), "now": got["state"],
            "wrong_per_1000": round(1000 * m["wrong"] / settled, 1) if settled else "",
            "between": f"{1000 * lo:.0f} and {1000 * hi:.0f}" if settled else ""})
    if a.commit and todo and got["state"] != "being ruled" and a.by:
        with progress("asking") as tick:
            copy, id_ = W.lay(todo, a.root, a.by, tick)
        _prompts(copy, id_, R.load(copy, id_)["batches"], a.by)
        click.echo(f"\nThe book is at {copy}. Run this again when they are done.", err=True)
    return 0


def run_claim(a) -> int:
    from ..rounds import NoRound, claim
    try:
        b = claim(a.root, a.round_, a.agent, a.batch)
    except NoRound as e:
        raise click.ClickException(str(e)) from None
    if b is None:
        click.echo(f"{a.batch} is taken, or the round has no such batch" if a.batch else
                   "nothing left to claim: every batch of the round is taken")
        return 1
    root = Path(a.root).resolve()
    out(a, {"batch": b["id"], "round": b["round"], "write": b["file"],
            "then": f"uv run harness {'entity' if a.agent == 'entry' else 'ruling'} add {b['file']} --by {b['by']} --round {b['round']} "
                    f"--commit --root {root}"}, "batch")
    for kind, rows in b["questions"].items():
        out(a, rows, kind, heading=True)
    return 0


def run_reconcile(a) -> int:
    from .. import rounds as R
    if a.round_ is None:
        if a.faults or a.release or a.withdraw:
            raise click.UsageError("name the round")
        here = set(R.here(a.root))
        out(a, [{**r, "queued_here": r["id"] in here} for r in db.rounds(a.root)])
        return 0
    try:
        if a.faults:
            _new_round(a, a.commit, faults=a.faults)
        gone = R.release(a.root, a.round_) if a.release and a.commit else []
        out_of_it = R.withdraw(a.root, a.round_) if a.withdraw and a.commit else []
        with progress("asking") as tick:
            rows = R.reconcile(a.root, a.round_, tick)
    except R.NoRound as e:
        raise click.ClickException(str(e)) from None
    out(a, rows, "batches")
    n = R.to_read(a.root, a.round_, "", size=0)["unread"]
    waits = [r["batch"] for r in rows if r["state"] != "back"]
    if gone:
        print(f"offered again: {', '.join(gone)}", file=sys.stderr)
    if out_of_it:
        print(f"taken out of the round: {', '.join(out_of_it)}", file=sys.stderr)
    return verdict(a, 1 if n or waits else 0,
                   "; ".join(filter(None, (
                       f"not back: {', '.join(waits)}" if waits else "",
                       f"{n} row(s) nobody has read over (`ruling review {a.round_}`)"
                       if n else ""))) or "finished: every batch is back and every row read")


def run_review(a) -> int:
    from .. import rounds as R
    if a.answers:
        got = R.answered(a.root, a.by, Path(a.answers), a.round_ or "", a.commit)
        if got is None:
            raise click.UsageError(f"{a.answers} answers nothing: tables of "
                                   f"{' | '.join(db.VERDICTS)}, or of the rows changed")
        return _reported(a, got)
    if a.commit:
        raise click.UsageError("--commit writes --answers; there are none")
    m = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)", a.share)
    if not m or int(m[1]) > int(m[2]):
        raise click.UsageError(f"--share {a.share!r}: K/N, K from 1 to N")
    with progress("gathering what they rest on"):
        got = R.to_read(a.root, a.round_ or "", a.by, (int(m[1]), int(m[2])), a.size)
    rows = got.pop("rows")
    out(a, {**got, "here": len(rows)}, "left")
    out(a, rows, "rows", heading=True)
    return 0


def run_doubts(a) -> int:
    from ..answers import doubts
    with progress("gathering what they rest on"):
        rows = doubts(a.root)
    out(a, rows)
    say_unread(a.root)
    return 0


def run_answer(a) -> int:
    from ..answers import answer, dismiss
    if a.dismiss:
        return _reported(a, dismiss(a.root, a.table, list(a.names), a.commit))
    given = {}
    for s in a.set_:
        col, eq, val = s.partition("=")
        if not eq:
            raise click.UsageError(f"--set {s!r}: COLUMN=VALUE")
        given[col.strip()] = val.strip()
    if a.note is not None:
        given["note"] = a.note
    return _reported(a, answer(a.root, a.table, list(a.names), given, a.commit))


def run_note(a) -> int:
    from .. import editorial
    from ..rulings_db import MAKER
    if not MAKER.fullmatch(a.by):
        raise click.UsageError(f"--by {a.by!r}: `ed`, or `model:NAME`")
    try:
        got = editorial.add(a.root, a.ref, "", a.after, a.says, a.by, a.commit)
    except ValueError as e:
        out(a, {"errors": str(e)})
        return 1
    out(a, got)
    return 0


def run_see(a) -> int:
    from .. import see_also
    from ..rulings_db import MAKER
    if not MAKER.fullmatch(a.by):
        raise click.UsageError(f"--by {a.by!r}: `ed`, or `model:NAME`")
    try:
        got = see_also.add(a.root, a.ref, a.after, a.goes_to, a.by, a.commit)
    except ValueError as e:
        out(a, {"errors": str(e)})
        return 1
    out(a, got)
    return 0


def run_edit(a) -> int:
    refs = page_refs(a) if a.ref else []
    return sit_down("ruling", a, {"refs": refs, "kinds": [a.kind] if a.kind else [],
                                  "font": a.font, "font_size": a.font_size}, "/questions",
                    f"what is open on {', '.join(refs)}" if refs else "what is left to rule on")


def run_patch(a) -> int:
    """Exit 1 where a draft is refused: it is the gate a draft passes to enter
    the store. A refused *installed* patch is `ruling check`'s report."""
    from ..patch import report
    from ..rulings import _BY, Malformed

    if a.by is not None and not _BY.fullmatch(a.by):
        raise click.UsageError(f"--by {a.by!r}: `ed`, or `model:NAME`")
    from ._tei import _generatable
    refs = page_refs(a) or _generatable(a.root)
    try:
        with progress("reading bands") as tick:
            rows = report(a.root, refs, by=a.by, commit=a.commit, tick=tick, at=a.at)
    except ValueError as e:
        if not isinstance(e, Malformed):
            raise click.UsageError(str(e)) from e
        out(a, [{"error": str(e)}], "errors", heading=True)
        return verdict(a, 1, "a patch in tei/patches/ does not load")
    out(a, rows)
    bad = [r for r in rows if r["check"] not in ("", "ok")]
    return verdict(a, 1 if bad else 0,
                   f"{len(bad)} draft(s) refused" if bad else "every draft passes")


def run_check(a) -> int:
    """Corpus-wide by nature: a ruling is consulted on whichever page reaches it,
    so a scope narrower than every generatable page would read live rows as dead."""
    from ..rulings import Malformed, dead
    from ._tei import _generatable, dead_and_moved

    refs = _generatable(a.root)
    try:
        with progress("consulting") as tick:
            r = dead(a.root, refs, tick)
    except (Malformed, ValueError) as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return verdict(a, 1, "a ruling table does not parse")
    out(a, r["summary"])
    dead_and_moved(a, r)
    if r["unbuilt"]:
        out(a, r["unbuilt"], "unbuilt", heading=True)
    return verdict(a, 0 if r["ok"] else 1,
                   "every ruling that answers differently when dead still applies"
                   if r["ok"] else "a dead ruling answers differently from the one written")
