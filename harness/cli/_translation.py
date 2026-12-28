"""`harness translation` — a book's English, for a text whose prose is not English: what is
left to do on it, the agents' rounds, the editor's screen, and the gate.

The group's domain is `edition/translations/` (`harness/translation.py`), which only
`harness/english.py` writes. A round of agents is `harness/english_rounds.py`'s.
"""
from __future__ import annotations

import sys
from pathlib import Path

import click

from .. import translation
from ..parallel import ptrack
from ..render import progress
from ..review import DEFAULT_FONT, DEFAULT_FONT_SIZE
from ._common import REF_HELP, action, add_all, arg, group, opt, out, page_refs, refs_arg, sit_down

AGENTS = ("translator", "english-editor")
KINDS = ("title", "missing", "changed", "name", "doubt", "source", "unedited", "unread", "yours")
DISPATCH = Path(".claude/skills/translate/dispatch.md")


def register(cli):
    g = group(cli, "translation", "a book's English, where its prose is another language: "
              "what is left to do, the rounds of agents who translate and edit it, and the "
              "editor's own screen",
              sections=("The pass", "By hand", "The gate"))
    commit = lambda p, what: opt(p, "--commit", is_flag=True, help=f"{what}; report otherwise")
    by = lambda p, what: opt(p, "--by", required=True, metavar="WHO", help=what)
    block = "BLOCK: PP-NNN.N, as `translation open` names it."

    p = action(g, "open", run_open, section="The pass",
               help="what is left to do on the English, counted by kind: titles and blocks "
               "with none, blocks whose source was corrected since, names not marked, "
               "doubts, what looks wrong with the source, English nobody has edited, edits "
               "nobody has read over, and new English for a block the editor had worded. "
               "With --kind, each by its block. Always exits 0")
    refs_arg(p, all_="every page with a text, and the Contents' titles")
    opt(p, "--kind", type=click.Choice(KINDS), default=None, help="list this kind [counts]")

    p = action(g, "queue", run_queue, section="The pass",
               help="cut the open work on these pages into batches for a new round, each one "
               "or more whole tales, and print the prompt to send to each agent. A tale "
               "longer than an agent reads at once is split where the print numbers its "
               "parts, and nowhere else; an introduction with none, between paragraphs. The English editor gets a tale once all of it is "
               "translated. A tale another round has out is left to it, and any number of "
               "rounds may run at once. Report by default"
               "\n\nROUND: a name for the round, new to this book.")
    arg(p, "round_", metavar="ROUND")
    refs_arg(p, all_="the whole book")
    opt(p, "--agent", type=click.Choice(AGENTS), required=True, help="who the round is for")
    opt(p, "--tale", "tales", multiple=True, metavar="ID",
        help="only this text, by its id in edition/toc.json; may be given several times "
        "[every one on the pages]")
    by(p, "what the agents run on, `model:NAME`")
    commit(p, "queue the round")

    p = action(g, "claim", run_claim, section="The pass",
               help="an agent's: take the round's next batch, write out what there is to read, "
               "and name the file to write the answer in. Exit 1 when every batch is taken")
    arg(p, "round_", metavar="ROUND")

    p = action(g, "put", run_put, section="The pass",
               help="an agent's: take its answer in, block by block. A block that fails the "
               "gate is refused with its reasons and holds up no other; the same file, set "
               "right, is put again. Exit 1 while a block is refused or has no answer. "
               "Report by default"
               "\n\nBATCH: as `translation claim` named it.")
    arg(p, "round_", metavar="ROUND")
    arg(p, "batch", metavar="BATCH")
    commit(p, "write edition/translations/")

    p = action(g, "reconcile", run_reconcile, section="The pass",
               help="what came back of a round: each batch waiting, out with an agent or back, "
               "what of it has no answer, and how many edited blocks nobody has read over. "
               "Bare, every round. Exit 1 while any of that is left")
    arg(p, "round_", required=False, metavar="[ROUND]")
    opt(p, "--release", is_flag=True,
        help="offer again each batch that was taken and has not come back, once its agent is "
        "known to be gone")
    commit(p, "release them")

    p = action(g, "review", run_review, section="The pass",
               help="a coordinator's reading of an English editor's round. Bare, writes out "
               "the next batch nobody has read over, the old wording above the new. With "
               "--answers, takes in what the coordinator says of a batch: `@right`, `@was` "
               "to put the old wording back, or the words set right, under each block's "
               "heading. A block nobody names stays unread. Never run by a dispatched agent")
    arg(p, "round_", metavar="ROUND")
    by(p, "who is reading, `model:NAME`. Nobody is handed what they edited")
    opt(p, "--answers", nargs=2, default=None, metavar="BATCH FILE",
        help="what they say of a batch's blocks [none]")
    commit(p, "write the answers")

    p = action(g, "edit", run_edit, section="By hand",
               help="the editor's screen, on 127.0.0.1: block after block, those with an open "
               "question first, each with its strip of the scan, its source and its English. "
               "Translate one, reword it, part it in paragraphs, mark its names, settle a "
               "doubt, hang a note on it, or say it is read over"
               f"\n\nPP-NNN: {REF_HELP}. Several may be given.")
    arg(p, "ref", metavar="PP-NNN", nargs=-1, required=False)
    add_all(p, "every page, as with none named")
    opt(p, "--kind", type=click.Choice(KINDS[1:]), default=None, help="this list alone [every one]")
    opt(p, "--port", type=int, default=8736, help="this page's door onto the shared server")
    opt(p, "--font", default=None, metavar="NAME", help=f"font of the boxes, before the "
        f"standing fallbacks [{DEFAULT_FONT}]")
    opt(p, "--font-size", type=int, default=None, metavar="PX",
        help=f"size of their text [{DEFAULT_FONT_SIZE}]")

    p = action(g, "mark", run_mark, section="By hand",
               help="say which English words stand for a name of the source, so that they "
               "carry its link. The words are left as they are. Report by default"
               f"\n\n{block}")
    arg(p, "block", metavar="BLOCK")
    arg(p, "printed", metavar="PRINTED")
    arg(p, "words", metavar="WORDS")
    by(p, "`ed`, or `model:NAME`")
    commit(p, "write the mark")

    p = action(g, "word", run_word, section="By hand",
               help="the dictionary's English for a word of the text's own prose, in whatever "
               "ending it is given; with ENGLISH, propose it where the dictionary has none, "
               "and give back the row there is where it has one. Exit 1 where there is none "
               "and none is proposed. Report by default")
    arg(p, "word", metavar="WORD")
    arg(p, "english", required=False, default="", metavar="[ENGLISH]")
    opt(p, "--by", default="", metavar="WHO", help="who proposes it: `ed`, or `model:NAME`")
    commit(p, "write the row")

    p = action(g, "note", run_note, section="By hand",
               help="add an editor's note to one block's English, inline after a phrase of it, "
               "in the rulings database: `ratified` as `ed`, `proposed` as a model. The "
               "translation file is untouched, so no revision of the English drops the note. "
               f"Report by default\n\n{block}")
    arg(p, "block", metavar="BLOCK")
    opt(p, "--after", default="", metavar="TEXT",
        help="the English the note follows; it must be in the block's English now "
             "[the block's end]")
    opt(p, "--note", "text", required=True, metavar="TEXT", help="the note's words")
    by(p, "`ed` for the editor's own, or `model:NAME` for a model's draft")
    commit(p, "write the row")

    p = action(g, "check", run_check, section="The gate",
               help="the gate on edition/translations/. Exit 1 on any error: a file that is "
               "not NFD, a resp other than #llm, a block that does not say who made it, an "
               "empty one, a native form in the source missing from the English verbatim, or "
               "a name of the source the English does not mark. Blocks translated from text "
               "since changed (`stale`) and blocks still to do (`missing`) are counted, "
               "never failed")
    refs_arg(p, all_="every page in tei/")


def _pages(a) -> list[str]:
    from ..english_rounds import pages
    return page_refs(a) or pages(a.root)


def _maker(by: str, ed: bool = True) -> str:
    from ..rulings_db import MAKER
    if not MAKER.fullmatch(by) or (by == "ed" and not ed):
        raise click.UsageError(f"--by {by!r}: " + ("`ed`, or " if ed else "") + "`model:NAME`")
    return by


def run_open(a) -> int:
    from ..english_rounds import KINDS as WHAT
    from ..english_rounds import left
    with progress("looking") as tick:
        got = left(a.root, _pages(a), tick)
    if a.kind:
        out(a, got[a.kind], name=a.kind)
    else:
        out(a, [{"kind": k, "open": len(v), "what": WHAT[k]} for k, v in got.items()])
    return 0


def run_queue(a) -> int:
    from .. import english_rounds as R
    _maker(a.by, ed=False)
    try:
        if (R.folder(a.root, a.round_) / "queue.json").exists():
            raise R.NoRound(f"round {a.round_} is queued already: name another")
        with progress("cutting") as tick:
            got = R.cut(a.root, a.round_, _pages(a), a.agent, a.by, set(a.tales) or None, tick)
        out(a, [{"batch": b["id"], "tales": " ".join(t["tale"] for t in b["tales"]),
                 "blocks": len(b["asks"]), "letters": b["letters"]} for b in got["batches"]],
            name="batches")
        if got["untranslated"]:
            click.echo(f"{len(got['untranslated'])} tale(s) not all in English yet: the "
                       "translators go first", err=True)
        if got["elsewhere"]:
            click.echo(f"{got['elsewhere']} tale(s) another round has out", err=True)
        if a.commit and got["batches"]:
            R.queue(a.root, got)
            _prompt(a, len(got["batches"]))
    except R.NoRound as e:
        raise click.ClickException(str(e)) from None
    return 0


def _prompt(a, n: int) -> None:
    """What to send, on stderr: the same words to every agent of the round."""
    from ..dispatch import repo_root, template
    text = template(repo_root(), (f"<!-- CLAIM:{a.agent} -->", f"<!-- /CLAIM:{a.agent} -->"),
                    DISPATCH).format(root=Path(a.root).resolve(), round=a.round_)
    click.echo(f"\nTo each of {n} `{a.agent}`(s), unedited:\n\n{text}", err=True)


def run_claim(a) -> int:
    from .. import english_rounds as R
    from ..layout import repo_root
    try:
        got = R.claim(a.root, a.round_, repo_root())
    except R.NoRound as e:
        raise click.ClickException(str(e)) from None
    if got is None:
        click.echo("every batch of the round is taken", err=True)
        return 1
    out(a, {**got, "conventions": " ".join(str(p) for p in conventions(a.root))})
    print(f"Put it: uv run harness translation put {a.round_} {got['batch']} --root "
          f"{Path(a.root).resolve()}", file=sys.stderr)
    return 0


def conventions(root: Path) -> list[Path]:
    """Where the workspace and the text say how it is put into English."""
    from ..layout import workspace_root
    at = [r / "config" / "translating.md" for r in (workspace_root(root), Path(root)) if r]
    return [p.resolve() for p in at if p.exists()]


def run_put(a) -> int:
    from .. import english_rounds as R
    from ..layout import repo_root
    p = repo_root() / R.answer(a.round_, a.batch)
    if not p.exists():
        raise click.ClickException(f"no {p}: the answer is written there")
    try:
        got = R.put(a.root, a.round_, a.batch, p.read_text(encoding="utf-8"), a.commit)
    except R.NoRound as e:
        raise click.ClickException(str(e)) from None
    return _said(a, got)


def _said(a, got: dict) -> int:
    out(a, {"filed" if got["committed"] else "would_file": len(got["filed"]),
            "refused": len({r["at"] for r in got["refused"]}), "no_answer": len(got["silent"])})
    if got["refused"]:
        out(a, got["refused"], name="refused", heading=True)
    if got["silent"]:
        out(a, [{"at": h} for h in got["silent"]], name="no_answer", heading=True)
    return 1 if got["refused"] or got["silent"] else 0


def run_reconcile(a) -> int:
    from .. import english_rounds as R
    try:
        rounds = [a.round_] if a.round_ else R.here(a.root)
        rows = [{"round": r, **row} for r in rounds for row in R.reconcile(a.root, r)]
        if a.release:
            if not a.round_:
                raise click.UsageError("--release: name the round")
            gone = [r["batch"] for r in rows if r["state"] == "out"]
            if a.commit:
                gone = R.release(a.root, a.round_)
            out(a, [{"batch": b, "offered_again": a.commit} for b in gone])
            return 0
    except R.NoRound as e:
        raise click.ClickException(str(e)) from None
    out(a, rows)
    return 1 if any(r["state"] == "out" or r["left"] or r["unread"] for r in rows) else 0


def run_review(a) -> int:
    from .. import english_rounds as R
    from ..layout import repo_root
    _maker(a.by, ed=False)
    try:
        if a.answers:
            batch, path = a.answers
            return _said(a, R.read_over(a.root, a.round_, batch,
                                        Path(path).read_text(encoding="utf-8"), a.by, a.commit))
        got = R.to_read(a.root, a.round_, a.by, repo_root())
    except (R.NoRound, OSError) as e:
        raise click.ClickException(str(e)) from None
    if got is None:
        click.echo("nothing of the round is left for you to read", err=True)
        return 0
    out(a, got)
    return 0


def run_edit(a) -> int:
    refs = page_refs(a) if a.ref else []
    return sit_down("english", a, {"refs": refs, "kinds": [a.kind] if a.kind else [],
                                   "font": a.font, "font_size": a.font_size},
                    "/blocks", f"the English of {', '.join(refs)}" if refs else "the English")


def _of(a) -> tuple[str, dict]:
    from ..english import of_handle
    try:
        return of_handle(a.root, a.block)
    except ValueError as e:
        raise click.UsageError(str(e)) from None


def run_mark(a) -> int:
    from ..english import Change, put
    ref, u = _of(a)
    got = put(a.root, ref, [Change(u["src"], marks=((a.printed.strip("«»"), a.words),))],
              _maker(a.by), "mark", a.commit)
    why = got["errors"].get(u["src"], [])
    out(a, {"block": a.block, "marked": not why, "committed": got["committed"],
            "why_not": "; ".join(why)})
    return 1 if why else 0


def run_word(a) -> int:
    from .. import english_words as W
    if not a.english:
        got = W.find(a.root, W.rows(a.root), a.word)
        out(a, got or {"word": a.word, "as": ""})
        return 0 if got else 1
    try:
        got = W.say(a.root, a.word, a.english, _maker(a.by), a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from None
    out(a, {**got, "errors": "; ".join(got["errors"]), "committed": bool(
        a.commit and got["state"] == "proposed" and not got["errors"])})
    return 1 if got["errors"] else 0


def run_note(a) -> int:
    from .. import editorial
    ref, u = _of(a)
    try:
        rep = editorial.add(a.root, ref, u["src"], a.after, a.text, a.by, a.commit)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_check(a) -> int:
    with progress("checking") as tick:
        rows = [translation.check(a.root, ref) for ref in ptrack(_pages(a), tick)]
    errors = [{"ref": r["ref"], "error": e} for r in rows for e in r["errors"]]
    out(a, {"pages": len(rows),
             "translated": sum(r["translated"] for r in rows),
             "missing": sum(r["missing"] for r in rows),
             "stale": sum(r["stale"] for r in rows),
             "russian": sum(r["russian"] for r in rows),
             "errors": len(errors)}, name="summary")
    # The words themselves, so the editor can tell one Bogoras discusses as a word from one
    # a translator left unrendered.
    russian = [{"ref": r["ref"], **w} for r in rows for w in r["russian_words"]]
    if russian:
        out(a, russian, name="russian")
    # An editor's note whose phrase the English lost, or whose unit is gone: the
    # note still shows, and this is where the editor finds it to move it.
    moved = ([{"ref": r["ref"], "state": "unplaced", **n} for r in rows
              for n in r.get("ed_unplaced", [])]
             + [{"ref": r["ref"], "state": "orphaned", **n} for r in rows
                for n in r.get("ed_orphaned", [])])
    if moved:
        out(a, moved, name="editorial")
    if errors:
        out(a, errors, name="errors")
    return 1 if errors else 0
