"""`harness issue` — what somebody thinks is wrong with the finished edition.

The same list the reading view shows and files into (`edition serve`). See
`harness/issues.py`.
"""
from __future__ import annotations

import re

import click

from .. import issues as I
from ..refs import norm_ref
from ..render import progress
from ._common import (
    action,
    arg,
    group,
    opt,
    out,
    page_refs,
    prose,
    refs_arg,
    require_exactly_one,
)

_BY = "who says so: `ed` for the editor, or `model:NAME`"
_ID = "\n\nID: the issue's number, as `issue list` gives it"


def register(cli):
    g = group(cli, "issue",
              "what is wrong with the finished edition: filed on a page, a picture or a card, "
              "by the editor or an agent, and kept until it is fixed or dismissed")

    p = action(g, "list", run_list,
               help="the issues of these pages that are still open, in the book's order. "
               "`again` marks one whose words are no longer there")
    refs_arg(p, all_="every issue of the book, those on a card and on no page among them")
    opt(p, "--state", type=click.Choice((*I.STATES, "any")), default=None,
        help="only those in this state; `any` for closed ones too [open and yours]")
    opt(p, "--kind", type=click.Choice(tuple(I.KINDS)), default=None, help="only this kind")
    opt(p, "--by", metavar="WHO", default="",
        help="only what one of them filed: `ed`, `model:NAME`, or `agents`")

    p = action(g, "show", run_show, help="issues whole, with what was said of them" + _ID)
    arg(p, "ids", type=int, nargs=-1, required=True, metavar="ID")

    p = action(g, "new", run_new,
               help="file an issue"
               "\n\nON: a page, `PP-NNN`; a picture of it, `PP-NNN/001`; a block of its English, "
               "`PP-NNN.N`; or an entry or an annotation, its `class:slug`")
    arg(p, "on", metavar="ON")
    opt(p, "--says", metavar="TEXT", default="", help="what is wrong")
    opt(p, "--words", metavar="TEXT", default="",
        help="the words it is about, as the page has them")
    opt(p, "--reads", metavar="TEXT", default="", help="what they should read")
    opt(p, "--kind", type=click.Choice(tuple(I.KINDS)), default="unsure", show_default=True,
        help="what sort of fault it is")
    opt(p, "--by", metavar="WHO", required=True, help=_BY)
    opt(p, "--commit", is_flag=True, help="file it; report otherwise")

    p = action(g, "reply", run_reply, help="say something of an issue, under it" + _ID)
    arg(p, "id", type=int, metavar="ID")
    arg(p, "text", metavar="TEXT")
    opt(p, "--by", metavar="WHO", required=True, help=_BY)
    opt(p, "--commit", is_flag=True, help="keep it; report otherwise")

    p = action(g, "answer", run_answer, constraints=(
        require_exactly_one("accept", "fixed", "dismiss", "yours", "reopen"),),
        help="settle an issue: write its fix where that belongs and build the pages again, or "
        "say it was mended by hand, that it is no fault, or that it waits for the editor" + _ID)
    arg(p, "id", type=int, metavar="ID")
    opt(p, "--accept", is_flag=True, help="write what it should read where its kind lives")
    opt(p, "--fixed", metavar="WHAT", default=None, help="it was mended by hand, and how")
    opt(p, "--dismiss", metavar="WHY", default=None, help="it is no fault, and why")
    opt(p, "--yours", metavar="WHY", default=None, help="it waits for the editor, and why")
    opt(p, "--reopen", is_flag=True, help="it is open again")
    opt(p, "--reads", metavar="TEXT", default="",
        help="with --accept, what it should read, where that is not what was filed")
    opt(p, "--kind", type=click.Choice(tuple(I.KINDS)), default=None,
        help="with --accept, the kind it is, where that is not what was filed")
    opt(p, "--spelling", is_flag=True,
        help="with --accept of a link, add its words to the entry where it lacks them")
    opt(p, "--by", metavar="WHO", required=True, help=_BY)
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")


def _row(x: dict) -> dict:
    return {"id": x["id"], "on": x["target"] if x["on"] != "words" else x["ref"],
            "words": x["quote"], "kind": x["kind"], "says": x["says"], "reads": x["reads"],
            "by": x["by"], "state": x["state"], "replies": len(x["notes"]),
            "again": x.get("again", False)}


def run_list(a) -> int:
    refs = page_refs(a)
    states = (I.OPEN, I.YOURS) if a.state is None else () if a.state == "any" else (a.state,)
    with progress("looking") as tick:
        rows = I.listed(a.root, set(refs) if refs else None, states, a.kind or "", a.by,
                        tick=tick)
    out(a, [_row(x) for x in rows])
    return 0


def run_show(a) -> int:
    got = [I.get(a.root, i) for i in a.ids]
    out(a, [{k: v for k, v in x.items() if k != "notes"} for x in got], "issues")
    out(a, [{"id": x["id"], **n} for x in got for n in x["notes"]], "replies", heading=True)
    return 0


def _on(a) -> tuple[str, str]:
    """What the ON of a command names: `(what it is, its target)`."""
    from ..annotations import ANNOTATION_CLASSES
    on = a.on.strip()
    if re.fullmatch(r"[\w-]+:[\w-]+", on):
        return ("annotation" if on.split(":")[0] in ANNOTATION_CLASSES else "entry"), on
    if "/" in on:
        return "figure", on
    if "." in on:
        from ..english import of_handle
        ref, unit = of_handle(a.root, on)
        return "english", f"{ref}/{unit['src']}"
    return ("words" if a.words else "page"), norm_ref(on)


def run_new(a) -> int:
    on, target = _on(a)
    got = I.file(a.root, on, target, prose(a, a.says, "--says"), a.by,
                 quote=prose(a, a.words, "--words"), reads=prose(a, a.reads, "--reads"),
                 kind=a.kind, commit=a.commit)
    out(a, {**_row(got), "committed": a.commit})
    return 0


def run_reply(a) -> int:
    got = I.reply(a.root, a.id, prose(a, a.text, "TEXT"), a.by, a.commit)
    out(a, {**_row(got), "committed": a.commit})
    return 0


def run_answer(a) -> int:
    if a.accept:
        if a.commit and (said := I.warns(a.root, I.get(a.root, a.id))):
            click.echo(said, err=True)
        try:
            got = I.accept(a.root, a.id, a.by, prose(a, a.reads, "--reads"), a.kind or "",
                           a.commit, a.spelling)
        except I.NoSpelling as e:
            raise I.IssueError(f"{e}. To add it: --spelling") from None
        out(a, {**_row(got["issue"]), "pages": " ".join(got["pages"]), "committed": a.commit})
        return 0
    if a.reads or a.kind or a.spelling:
        raise click.UsageError("--reads, --kind and --spelling go with --accept")
    state, why = next((s, w) for s, w in (
        (I.FIXED, a.fixed), (I.DISMISSED, a.dismiss), (I.YOURS, a.yours),
        (I.OPEN, "" if a.reopen else None)) if w is not None)
    got = I.settle(a.root, a.id, state, a.by, prose(a, why, "why"), a.commit)
    out(a, {**_row(got), "committed": a.commit})
    return 0
