"""`harness issue` — what somebody thinks is wrong with the finished edition.

The same list the reading view shows and files into (`edition serve`). See
`harness/issues.py`.
"""
from __future__ import annotations

import re
from pathlib import Path

import click

from .. import issue_rounds as R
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
    sit_down,
    verdict,
)

_BY = "who says so: `ed` for the editor, or `model:NAME`"
_ID = "\n\nID: the issue's number, as `issue list` gives it"
_ROUND = "\n\nROUND: the round's name"


def register(cli):
    g = group(cli, "issue",
              "what is wrong with the finished edition: filed on a page, a picture or a card, "
              "by the editor or an agent, and kept until it is fixed or dismissed",
              sections=("The issues", "A round of agents"))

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

    p = action(g, "edit", run_edit, pageable=False,
               help="the editor's: issues in the browser, one under another, each with its line "
               "of the scan over the text as it is and as it would be, the paragraph it stands "
               "in and what was said of it. Those named are ticked, to be accepted together "
               "once any that are wrong are unticked; with none named, every one still open, "
               "none ticked"
               "\n\nID: the issue's number; `ID:KIND`, `ID=TEXT` or `ID:KIND=TEXT` where it "
               "is of another kind, or should read something else, than was filed")
    arg(p, "ids", nargs=-1, required=False, metavar="[ID[:KIND][=TEXT]]")
    opt(p, "--port", type=int, default=None, metavar="N",
        help="the port to bind on 127.0.0.1 [8734]")

    p = action(g, "look", run_look,
               help="lay issues out on one image, two in a row: each under its number, the line "
               "of the scan its words are on with a bar under them, or its picture with its box "
               "drawn, and what it says and would say: a correction word by word under the print, "
               "what differs coloured. A coordinator's, to look at many before asking the "
               "editor; it settles nothing"
               "\n\nID: the issue's number, as `issue list` gives it; `ID:KIND`, `ID=TEXT` or "
               "`ID:KIND=TEXT` where it is of another kind, or should read something else, than "
               "was filed")
    arg(p, "ids", nargs=-1, required=True, metavar="ID[:KIND][=TEXT]")
    opt(p, "--out", type=click.Path(path_type=Path), default=None, metavar="DIR",
        help="write elsewhere [review/issues/sheets]")

    p = action(g, "new", run_new,
               help="file an issue"
               "\n\nON: a page, `PP-NNN`; a picture of it, `PP-NNN/001`; a block of its English, "
               "`PP-NNN.N`; an entry or an annotation, its `class:slug`; or a word of the "
               "lexicon, its key in braces")
    arg(p, "on", metavar="ON")
    opt(p, "--says", metavar="TEXT", default="", help="what is wrong")
    opt(p, "--words", metavar="TEXT", default="",
        help="the words it is about, as the page has them")
    opt(p, "--reads", metavar="TEXT", default="", help="what they should read")
    opt(p, "--kind", type=click.Choice(tuple(I.KINDS)), default="unsure", show_default=True,
        help="what sort of fault it is")
    opt(p, "--round", "round_", metavar="ROUND/BATCH", default="",
        help="the batch it was found in, `r1/pages-02`")
    opt(p, "--by", metavar="WHO", required=True, help=_BY)
    opt(p, "--commit", is_flag=True, help="file it; report otherwise")

    p = action(g, "reply", run_reply, help="say something of an issue, under it" + _ID)
    arg(p, "id", type=int, metavar="ID")
    arg(p, "text", metavar="TEXT")
    opt(p, "--by", metavar="WHO", required=True, help=_BY)
    opt(p, "--commit", is_flag=True, help="keep it; report otherwise")

    p = action(g, "delete", run_delete,
               help="the editor's: take out an issue with its replies, or one reply" + _ID)
    arg(p, "id", type=int, metavar="ID")
    opt(p, "--reply", type=int, metavar="N", default=None,
        help="only this reply, by its number in `issue show` [the issue and every reply]")
    opt(p, "--commit", is_flag=True, help="take it out; report otherwise")

    p = action(g, "answer", run_answer, constraints=(
        require_exactly_one("accept", "fixed", "dismiss", "yours", "reopen"),),
        help="settle an issue: write its fix where that belongs and build the pages again, or "
        "say it was mended by hand, that it is no fault, or that it waits for the editor. "
        "Several are answered alike, and the pages built once" + _ID)
    arg(p, "ids", type=int, nargs=-1, required=True, metavar="ID")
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
    opt(p, "--here", is_flag=True,
        help="with --accept of a link, send the one name in its words there on this line alone")
    opt(p, "--by", metavar="WHO", required=True, help=_BY)
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    rounds = "A round of agents"
    p = action(g, "queue", run_queue, section=rounds,
               help="cut one of the lists over the book, or its pages, into batches for a new "
               "round of agents, and print the prompt to send to each. The lists go before the "
               "pages, which are then read without them"
               "\n\nROUND: a name for the round, new to this book."
               "\n\nWHAT: `spelling`, the words no dictionary has and those the text has in two "
               "spellings; `dictionaries`, the native words a Chukchi dictionary has with another "
               "letter; `links`, every link by its entry; `names`, the links that stop short of "
               "a longer name and the names left with none; `lexicon`, what is said of each word, "
               "those said alike together; `pictures`, on sheets with their captions; or `pages`, cut where a section opens.")
    arg(p, "round_", metavar="ROUND")
    arg(p, "what", type=click.Choice(tuple(R.WHAT)))
    refs_arg(p, all_="every page of the edition")
    opt(p, "--by", metavar="model:NAME", required=True, help="what the agents run on")
    opt(p, "--commit", is_flag=True, help="open the round and queue it; report otherwise")

    p = action(g, "claim", run_claim, section=rounds,
               help="an agent's: take the round's next batch and print where it is written out. "
               "Exit 1 when every batch is taken" + _ROUND)
    arg(p, "round_", metavar="ROUND")
    opt(p, "--batch", default="", metavar="ID", help="that batch, and no other [the next]")

    p = action(g, "done", run_done, section=rounds,
               help="an agent's: a batch is finished. Of the spellings, take in the words its "
               "file calls good as `as_printed` rulings, once every word asked about is good "
               "or has an issue\n\nBATCH: ROUND/BATCH, `r1/pages-02`")
    arg(p, "batch", metavar="BATCH")
    opt(p, "--commit", is_flag=True, help="note it; report otherwise")

    p = action(g, "reconcile", run_reconcile, section=rounds,
               help="what came back of a round: each batch waiting, out with an agent or back, "
               "and what it filed. Exit 1 where a batch is not back, an issue is open, or a "
               "word called good has not been read over: the round is not finished" + _ROUND)
    arg(p, "round_", metavar="ROUND")
    opt(p, "--release", is_flag=True,
        help="offer again each batch that was taken and has not come back, once its agent is "
        "known to be gone")
    opt(p, "--commit", is_flag=True, help="release; report otherwise")

    p = action(g, "review", run_review, section=rounds,
               help="the agents' open issues for whoever reads them over: the words with what "
               "stands round them, what a second reader read there (`reading blind --raised`), "
               "and who may settle each\n\nROUND: the round's name [every round's]")
    arg(p, "round_", required=False, metavar="[ROUND]")
    opt(p, "--by", metavar="model:NAME", required=True,
        help="who is reading: what they filed themselves is left out")

    p = action(g, "twice", run_twice, section=rounds,
               help="have pages read again in full against the scan, in a copy of the book that "
               "holds no issue: what is found only there is what a round misses. Prints the "
               "prompts, and the copy's root for `issue list`")
    refs_arg(p, all_="every page of the edition")
    opt(p, "--one-in", type=click.IntRange(min=2), default=None, metavar="N",
        help="only one page of every N named, drawn at random and spread over them all")
    opt(p, "--clear", is_flag=True, help="take the copy away, its issues with it; name no page")
    opt(p, "--by", metavar="model:NAME", default=None, help="what the agents run on")
    opt(p, "--commit", is_flag=True, help="lay the copy out, or clear it; report otherwise")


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


def _asked(a) -> list[tuple[int, str, str]]:
    from ..issue_looks import asked
    return [(id_, kind, prose(a, reads, "TEXT") if reads else "") for id_, kind, reads in
            (asked(a.root, said) for said in a.ids)]


def run_edit(a) -> int:
    from urllib.parse import urlencode
    said = [f"{id_}{kind and ':' + kind}{reads and '=' + reads}" for id_, kind, reads in _asked(a)]
    return sit_down("edition", a, {}, "/issues" + (said and "?" + urlencode(
        [("ask", x) for x in said]) or ""), f"{len(said) or 'the open'} issue(s)")


def run_look(a) -> int:
    from ..issue_looks import looks_dir, sheet
    asked = _asked(a)
    with progress("cutting") as tick:
        paths = sheet(a.root, asked, a.out or looks_dir(a.root), tick)
    out(a, [{"sheet": str(p)} for p in paths])
    return 0


def _on(a) -> tuple[str, str]:
    """What the ON of a command names: `(what it is, its target)`."""
    from ..annotations import ANNOTATION_CLASSES
    on = a.on.strip()
    if on.startswith("{"):
        from ..rulings import dictionary
        rows = dictionary(a.root)
        # The list shows a Russian phrase in braces, though no page may print it so.
        form = I._nfd(on[1:-1])
        if form not in rows:
            form = prose(a, on, "ON")
        if form not in rows:
            raise I.IssueError(f"{on}: no such word in the lexicon")
        return "word", form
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
    if a.round_:
        R.batch_of(a.root, a.round_)
    got = I.file(a.root, on, target, prose(a, a.says, "--says"), a.by,
                 quote=prose(a, a.words, "--words"), reads=prose(a, a.reads, "--reads"),
                 kind=a.kind, round_=a.round_, commit=a.commit)
    out(a, {**_row(got), "committed": a.commit})
    return 0


def run_reply(a) -> int:
    got = I.reply(a.root, a.id, prose(a, a.text, "TEXT"), a.by, a.commit)
    out(a, {**_row(got), "committed": a.commit})
    return 0


def run_delete(a) -> int:
    x = I.remove(a.root, a.id, a.reply, commit=False)
    said = I.leaves(a.root, x, a.reply)
    if a.commit:
        I.remove(a.root, a.id, a.reply)
    gone = [n for n in x["notes"] if a.reply in (None, n["n"])]
    if a.reply is None:
        out(a, {**_row(x), "committed": a.commit}, "issue")
    out(a, [{"id": x["id"], **n} for n in gone], "replies", heading=True)
    for line in said:
        click.echo(line, err=True)
    return 0


def _answer_each(a) -> int:
    """Several at once: the pages are built once, and one refused holds up no other."""
    if a.accept:
        with progress("writing") as tick:
            got = I.accept_all(a.root, a.ids, a.by, prose(a, a.reads, "--reads"), a.kind or "",
                               a.commit, a.spelling, a.here, tick)
    else:
        state, why = _state(a)
        got = []
        with I.db.one_save(a.root):
            for i in dict.fromkeys(a.ids):
                try:
                    got.append({"issue": I.settle(a.root, i, state, a.by, prose(a, why, "why"),
                                                  a.commit), "pages": [], "refused": ""})
                except I.IssueError as e:
                    got.append({"issue": I.get(a.root, i), "pages": [], "refused": str(e)})
    out(a, [{**_row(g["issue"]), "pages": " ".join(g["pages"]), "refused": g["refused"]}
            for g in got])
    return int(any(g["refused"] for g in got))


def _state(a) -> tuple[str, str]:
    if a.reads or a.kind or a.spelling or a.here:
        raise click.UsageError("--reads, --kind, --spelling and --here go with --accept")
    return next((s, w) for s, w in (
        (I.FIXED, a.fixed), (I.DISMISSED, a.dismiss), (I.YOURS, a.yours),
        (I.OPEN, "" if a.reopen else None)) if w is not None)


def run_answer(a) -> int:
    if len(a.ids) > 1:
        return _answer_each(a)
    a.id = a.ids[0]
    if a.accept:
        if a.commit and (said := I.warns(a.root, I.get(a.root, a.id))):
            click.echo(said, err=True)
        try:
            got = I.accept(a.root, a.id, a.by, prose(a, a.reads, "--reads"), a.kind or "",
                           a.commit, a.spelling, a.here)
        except I.NoSpelling as e:
            only = f"; to link only {e.name!r}, on this line: --here" if e.name else ""
            raise I.IssueError(f"{e}. To add it: --spelling{only}") from None
        out(a, {**_row(got["issue"]), "pages": " ".join(got["pages"]), "committed": a.commit})
        return 0
    state, why = _state(a)
    got = I.settle(a.root, a.id, state, a.by, prose(a, why, "why"), a.commit)
    out(a, {**_row(got), "committed": a.commit})
    return 0


# --- a round of agents ----------------------------------------------------------------------

def _model(by: str | None) -> str:
    if not by or not by.startswith("model:") or not I.db.MAKER.fullmatch(by):
        raise click.UsageError(f"--by {by!r}: `model:NAME`, what the agents run on")
    return by


def _prompts(root: Path, round_: dict) -> None:
    """What to send, on stderr: the same words to every agent of a round."""
    from ..dispatch import repo_root, template
    agent = R.WHAT[round_["what"]]
    text = template(repo_root(), (f"<!-- CLAIM:{agent} -->", f"<!-- /CLAIM:{agent} -->"),
                    Path(".claude/skills/proofread-edition/dispatch.md")).format(
        root=Path(root).resolve(), round=round_["round"], by=round_["by"])
    click.echo(f"\nTo each of {len(round_['batches'])} `{agent}`(s), unedited:\n\n{text}",
               err=True)


def _batches(a, round_: dict) -> None:
    out(a, [{"batch": b["id"], "asked": len(b["asks"]), "first": b["asks"][0] if b["asks"] else "",
             "last": b["asks"][-1] if b["asks"] else ""} for b in round_["batches"]], "batches")


def _pages(a) -> list[str]:
    """The pages named, or all of them. A leaf with no page in the edition is said and left out."""
    built, named = R.pages(a.root), page_refs(a)
    if gone := [r for r in named if r not in built]:
        click.echo(f"no page of the edition: {', '.join(gone)}", err=True)
    return [r for r in named if r in built] if named else built


def run_queue(a) -> int:
    refs = _pages(a)
    with progress("cutting the round") as tick:
        got = R.cut(a.root, a.round_, a.what, refs, _model(a.by), tick=tick)
    _batches(a, got)
    if a.commit and got["batches"]:
        R.queue(a.root, got)
        _prompts(a.root, got)
    return 0


def run_claim(a) -> int:
    if (b := R.claim(a.root, a.round_, a.batch)) is None:
        click.echo(f"{a.batch} is taken, or the round has no such batch" if a.batch else
                   "nothing left to claim: every batch of the round is taken")
        return 1
    root, look = Path(a.root).resolve(), b.pop("look")
    ends = f"--round {b['name']} --by {b['by']} --commit --root {root}"
    out(a, {**b, "file": f"uv run harness issue new ON --words '…' --says '…' {ends}",
            "then": f"uv run harness issue done {b['name']} --commit --root {root}"}, "batch")
    if look:
        out(a, [{"look": p} for p in look], "pictures", heading=True)
    return 0


def run_done(a) -> int:
    out(a, R.done(a.root, a.batch, a.commit))
    return 0


def run_reconcile(a) -> int:
    gone = R.release(a.root, a.round_) if a.release and a.commit else []
    rows = R.reconcile(a.root, a.round_)
    out(a, rows, "batches")
    if gone:
        click.echo(f"offered again: {', '.join(gone)}", err=True)
    waits = [r["batch"] for r in rows if r["state"] != "back"]
    left, words = sum(r["open"] for r in rows), R.unread(a.root, a.round_)
    return verdict(a, 1 if waits or left or words else 0, "; ".join(filter(None, (
        f"not back: {', '.join(waits)}" if waits else "",
        f"{left} issue(s) nobody has settled (`issue review {a.round_}`)" if left else "",
        f"{words} word(s) called good and not read over (`ruling review {a.round_}`)"
        if words else ""))) or "finished: every batch is back and every issue settled")


def run_review(a) -> int:
    with progress("looking"):
        rows = R.to_settle(a.root, _model(a.by), a.round_ or "")
    out(a, {"open": len(rows), "yours": sum(r["settles"] == "you" for r in rows),
            "not_looked_at_again": sum(not r["second"] and r["kind"] in I.PRINTED
                                       for r in rows)}, "left")
    out(a, rows, "issues", heading=True)
    return 0


def run_twice(a) -> int:
    if a.clear:
        if a.ref or a.all or a.by:
            raise click.UsageError("--clear takes the copy away: name no page")
        copy = R.copy_of(a.root)
        out(a, {"copy": str(R.clear(a.root) if a.commit else copy), "issues":
                len(I.load(copy)) if copy.exists() else 0, "cleared": a.commit})
        return 0
    refs = _pages(a)
    _model(a.by)
    if a.one_in:
        refs = R.drawn(refs, a.one_in, a.root.resolve().name)
    if not a.commit:
        out(a, {"copy": str(R.copy_of(a.root)), "pages": len(refs), "laid": False,
                **({"drawn": " ".join(refs)} if a.one_in else {})})
        return 0
    with progress("laying the copy out") as tick:
        copy, id_ = R.lay(refs, a.root, a.by, tick)
    got = R.load(copy, id_)
    _batches(a, got)
    _prompts(copy, got)
    click.echo(f"\nThe copy is at {copy}.", err=True)
    return 0
