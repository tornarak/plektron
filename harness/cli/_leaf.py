"""`harness leaf` — what is on each leaf, before anything is read (`harness/leaves.py`).

Its kind, its pictures and its captions, off the scan, by `leaf-reader` agents. Runs
first: `lines predict` and `zones predict` read a raster with these boxes painted out.
"""
from __future__ import annotations

import sys

import click

from .. import leaves
from ..parallel import ptrack
from ..render import progress
from ._common import action, arg, group, opt, out, page_refs, refs_arg, verdict


def register(cli):
    g = group(cli, "leaf", "what is on each leaf, before anything is read: its kind, its "
              "pictures and its captions, off the scan by a model",
              sections=("The pass", "Into the text", "The editor's", "The segmenter"))

    p = action(g, "queue", run_queue, section="The pass",
               help="validate a batch of leaves, give each the picture boxes its PDF "
               "places (mz/fig/), write the batch to review/_leaf_queue.txt, and "
               "print the one prompt every reader gets. Refuses a leaf a human boxed, one "
               "with no raster, and one already holding a fresh verdict. Exit 1 on a "
               "refusal")
    refs_arg(p, all_="every leaf a human has neither boxed nor ruled blank, a cover or "
                     "apparatus; a refused one is listed")
    opt(p, "--note", type=str, default=None,
        help="a sentence appended to every page block in this batch")

    action(g, "claim", run_claim, section="The pass",
           help="take the next unclaimed leaf off the queue, draw its grid.png and print "
           "its block. Takes no ref, which is the point. Exit 1 when the queue is out")

    p = action(g, "look", run_look, section="The pass",
               help="crop a claimed leaf's grid at full size into review/PP-NNN/look.png, "
               "to check an edge")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "box", metavar="X0,Y0,X1,Y1")

    p = action(g, "check", run_check, section="The pass",
               help="the gate on what is said of a leaf: the editor's boxes in gt/fig/, "
               "else a reader's verdict in review/PP-NNN/leaf.json. --all holds the whole "
               "store to itself and to the PDF's photographs too. Exit 1 on an error; "
               "warnings, and what a sound verdict leaves open, are listed")
    refs_arg(p, all_="every leaf holding boxes or a verdict, and the store as a whole")

    p = action(g, "reconcile", run_reconcile, section="The pass",
               help="what the batch came back with: each leaf read, CLAIMED but with no "
               "verdict, or unclaimed. Exit 1 naming those that produced nothing")
    refs_arg(p)

    p = action(g, "sheet", run_sheet, section="The editor's",
               help="whole leaves, downscaled and tiled onto contact sheets, each labelled "
               "with its ref and its kind: `plate` where the editor ruled it, `plate?` where "
               "it is out of the text on agents' word alone, `called plate` where it is still "
               "in. For what a leaf is, never for what it says")
    refs_arg(p, all_="every leaf of the book")
    opt(p, "--unanswered", is_flag=True,
        help="only the leaves a reader called something but text and the editor has said "
             "nothing of, grouped by what they were called")
    opt(p, "--out", metavar="DIR", help="write elsewhere [review/leaves/sheets]")

    p = action(g, "accept", run_accept, section="Into the text",
               help="take each leaf as its reader left it, unreviewed: boxes and captions "
               "into llm/fig/, and out of the text where a second reader agrees it isn't one "
               "or the scan has no ink. Repaints the leaf and cuts its pictures again. An "
               "open question holds nothing. Report by default. Exit 1 when a verdict fails "
               "its gate")
    refs_arg(p, all_="every leaf read and not saved by the editor; a failing one is listed "
                     "and the rest go in")
    opt(p, "--commit", is_flag=True, help="write them; report otherwise")

    p = action(g, "twice", run_twice, section="Into the text",
               help="the leaves a second reader sees: those called something but text, those "
               "with a native word in a caption, and a random share, which alone says how "
               "often a reader is wrong. --commit lays out a copy of the book without the "
               "first answers and prints the readers' prompt; again, it brings them home")
    opt(p, "--commit", is_flag=True, help="lay the copy out, or bring it home")

    p = action(g, "edit", run_edit, section="The editor's", pageable=False,
               help="every leaf by hand, in the browser: the whole book as a contact sheet, "
               "where a leaf is called a plate or a blank with one key, and each leaf "
               "opened to draw its pictures and captions and type what they say. What you "
               "change is yours, and a leaf marked done is yours whole, no picture among "
               "the things it can say")
    refs_arg(p, all_="every leaf of the book")
    opt(p, "--port", type=int, default=None, metavar="N",
        help="serve on this port instead of the editor's registered one")

    p = action(g, "doubts", run_doubts, section="The editor's",
               help="what is still asked about these leaves: two readers who differ, a "
               "photograph the PDF sets and nobody boxed, a picture that may lie on its "
               "side, a reader's note; and every leaf out of the text on agents' word alone")
    refs_arg(p, all_="every leaf read or saved")

    p = action(g, "answer", run_answer, section="The editor's",
               help="the editor's word on one thing: what leaves are (--kind), that a leaf "
               "has no picture (--no-pictures), its page number (--folio), or one picture or caption by its number "
               "(--item), the rest of the leaf left as it was. With none of these it "
               "lists the leaf's pictures and captions with their numbers. With --item and nothing else, it is right as it stands. Report by "
               "default")
    refs_arg(p, extra="; more than one only with --kind")
    opt(p, "--kind", type=click.Choice(leaves.KINDS), help="what these leaves are")
    opt(p, "--no-pictures", is_flag=True, help="there is no picture on this leaf")
    opt(p, "--folio", metavar="N", help="the page number of a leaf that is not text, 90 or "
        "VI; `none` takes it out. A page of text says its own")
    opt(p, "--unprinted", is_flag=True, help="with --folio: the leaf counts in the numbering "
        "and does not print its number")
    opt(p, "--item", metavar="N", help="a picture's or caption's number; `+picture` or "
        "`+caption` for one nobody boxed; `notes`, the reader's notes are dealt with")
    opt(p, "--box", metavar="X0,Y0,X1,Y1", help="where it is, in page pixels")
    opt(p, "--text", multiple=True, metavar="LINE",
        help="what a caption says, once for each printed line")
    opt(p, "--turn", type=int, metavar="DEGREES",
        help="the quarter turn clockwise that stands a picture up: 0, 90, 180 or 270")
    opt(p, "--gone", is_flag=True, help="there is no such thing on the leaf")
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "predict", run_predict, section="The segmenter",
               help="run the figure segmenter over the raw scans into mz/fig/, for a book "
               "whose PDF places no pictures of its own. No model is installed")
    refs_arg(p, all_="every page with a raster")
    opt(p, "--force", is_flag=True,
        help="overwrite an existing mz/fig/ page, whose file is the only record of what "
             "wrote it")
    opt(p, "--model", metavar="M", default=None, help="model path [the installed one]")
    opt(p, "--device", metavar="D", default="auto", help="torch device [auto]")


def _read(a) -> list[str]:
    """The leaves named, or every one a reader has been through and the editor has not
    saved."""
    from ..figures import saved
    from ..paths import leaf_path, page_refs_under
    return page_refs(a) or [r for r in page_refs_under(a.root)
                            if leaf_path(r, a.root).exists() and not saved(r, a.root)]


def run_queue(a) -> int:
    from ..dispatch import LEAVES, Unready, leaf_build, queue_refs
    refs = page_refs(a)
    leaves.propose(refs, a.root)
    if not refs:
        left = []
        wanted = leaves.candidates(a.root)
        with progress("looking for pictures") as tick:
            plain = set(leaves.find_plain(wanted, a.root, tick))
        wanted = [r for r in wanted if r not in plain]
        if plain:
            click.echo(f"{len(plain)} leaves have no picture placed and no mark taller than "
                       "type, and wait for no reader. Look them over (`leaf sheet --all`), and "
                       "name any that is not a page of the text, or draws in small marks, to "
                       "have it read.", err=True)
        leaves.propose(wanted, a.root)
        with progress("selecting") as tick:
            for r in ptrack(wanted, tick):
                try:
                    leaf_build(r, a.root)
                    refs.append(r)
                except Unready as e:
                    left.append({"ref": r, "why": str(e)})
        if left:
            out(a, left, name="left_out", heading=True)
        if not refs:
            raise click.ClickException("nothing to queue: every leaf was refused")
    try:
        rec = queue_refs(refs, a.root, note=a.note, track=LEAVES)
    except Unready as e:
        raise click.ClickException(str(e)) from None
    if getattr(a, "json", False):
        out(a, [rec])
        return 0
    click.echo(rec["prompt"])
    n = len(rec["queued"])
    click.echo(f"\n{n} queued. Send that prompt unedited and identical to each of "
               f"{-(-n // 8)} readers, staggering the first launch about ten seconds.",
               err=True)
    return 0


def run_claim(a) -> int:
    from ..dispatch import LEAVES, claim
    rec = claim(a.root, LEAVES)
    if rec is None:
        click.echo("nothing left to claim — the queue is empty or every ref on it is "
                   "taken. Stop and say so; do not pick a page yourself.", err=True)
        return 1
    leaves.write_grid(rec["ref"], a.root)
    if getattr(a, "json", False):
        out(a, [rec])
    else:
        click.echo(rec["page_block"])
    return 0


def _corners(said: str) -> list[int]:
    try:
        box = [int(n) for n in said.split(",")]
        if len(box) != 4:
            raise ValueError
    except ValueError:
        raise click.UsageError("a box is X0,Y0,X1,Y1 in page pixels") from None
    return box


def run_look(a) -> int:
    from ..refs import norm_ref
    try:
        path = leaves.look(norm_ref(a.ref), _corners(a.box), a.root)
    except (ValueError, OSError) as e:
        raise click.ClickException(str(e)) from None
    click.echo(path.resolve())
    return 0


def run_check(a) -> int:
    from .. import figures as F
    from ..paths import leaf_path, page_refs_under
    from ..zones_config import load_config
    refs, cfg, tables = page_refs(a), None, {k: [] for k in ("errors", "open", "warnings")}
    if a.all:
        refs = sorted({*F.fig_refs(a.root), *F.none_refs(a.root), *(r for r in page_refs_under(a.root)
                                             if leaf_path(r, a.root).exists())})
    rows = []
    with progress("checking") as tick:
        for r in ptrack(refs, tick):
            if F.saved(r, a.root):
                cfg = cfg or load_config(a.root)
                rep = F.validate_fig_page(r, a.root, cfg)
                row = {"by": "editor", "kind": "", "pictures": rep["figures"],
                       "captions": rep["captions"], "notes": 0}
                said = {k: [f"{f['rule']}: {f['detail']}" for f in rep[k]]
                        for k in ("errors", "warnings")}
            else:
                said = leaves.issues(r, a.root)
                v = said["verdict"] or {}
                row = {"by": "reader", "kind": v.get("kind") or "",
                       **{k: len(v.get(k) or []) for k in ("pictures", "captions", "notes")}}
            rows.append({"ref": r, **row, "errors": len(said["errors"])})
            for k, rs in tables.items():
                rs += [{"ref": r, "said": x} for x in said.get(k, ())]
    if a.all:
        out(a, {"leaves": len(rows), **{k: sum(r[k] for r in rows)
                                        for k in ("pictures", "captions")}})
        with progress("reconciling the store") as tick:
            store = F.reconcile(a.root, tick)
        out(a, store, "store", heading=True)
        tables["errors"] += [{"ref": m.split("|")[0], "said": f"caption {m} has no text"}
                             for m in store["missing"]]
        tables["errors"] += [{"ref": p.get("ref", ""), "said": f"figure number: {p}"}
                             for p in F.check_number_patches(a.root)]
    else:
        out(a, rows, name="pages")
    for k, rs in tables.items():
        if rs:
            out(a, rs, name=k, heading=True)
    bad = len({e["ref"] for e in tables["errors"]})
    return verdict(a, 1 if bad else 0, f"{bad} of {len(refs)} leaves fail" if bad
                   else f"{len(refs)} leaves sound")


def _item(ref: str, b: dict) -> dict:
    return {"ref": ref, "item": b["id"],
            "what": "picture" if b["label"].endswith("GraphicZone") else "caption",
            "box": ",".join(str(round(b[k])) for k in ("x0", "y0", "x1", "y1")),
            "turn": b["turn"] or "", "by": b["by"], "text": " / ".join(b["lines"])}


def run_reconcile(a) -> int:
    from ..dispatch import LEAVES, reconcile
    rows = reconcile(page_refs(a), a.root, LEAVES)
    out(a, rows, name="refs")
    missing = [r["ref"] for r in rows if r["state"] != LEAVES.done]
    return verdict(a, 1 if missing else 0,
                   f"{len(missing)} came back with no verdict: {', '.join(missing)}"
                   if missing else "every leaf was read")


def _unsettled(a) -> dict[str, str]:
    from ..paths import leaf_path, page_refs_under
    from ..zones import own_splits, text_ruled
    own, text = own_splits(a.root), text_ruled(a.root)
    return {r: k for r in page_refs_under(a.root) if leaf_path(r, a.root).exists()
            and (k := leaves.unsettled(r, a.root, own, text))}


def run_sheet(a) -> int:
    from pathlib import Path

    from ..paths import all_scans
    from ..scans import leaf_sheets
    from ..zones import LEAF_KINDS, agents_kinds, own_splits
    named, called = page_refs(a), _unsettled(a)
    if a.unanswered:
        if not called:
            return verdict(a, 0, "no leaf is waiting on its kind")
        # Grouped by what they were called, so the odd one out stands among its likes.
        refs = sorted(called, key=lambda r: (leaves.KINDS.index(called[r]), r))
    else:
        refs = named or all_scans(a.root)
    kinds = {r: k for r, k in own_splits(a.root).items() if k in LEAF_KINDS}
    kinds |= {r: f"called {k}" for r, k in called.items()}
    kinds |= {r: f"{k}?" for r, k in agents_kinds(a.root).items()}
    with progress("sheets") as tick:
        rows = leaf_sheets(refs, a.root, Path(a.out) if a.out else None, tick, kinds=kinds)
    out(a, rows, name="sheets")
    if called:
        by = {k: [r for r in refs if called.get(r) == k] for k in leaves.KINDS}
        out(a, [{"called": k, "refs": " ".join(rs)} for k, rs in by.items() if rs], "called",
            heading=True)
    return verdict(a, 0, f"{len(refs)} leaves. `leaf answer PP-NNN … --kind K --commit` says "
                         "what they are")


def run_accept(a) -> int:
    refs, ready, refused = _read(a), [], []
    with progress("checking") as tick:
        for r in ptrack(refs, tick):
            try:
                ready.append(leaves.accept(r, a.root))
            except (ValueError, OSError) as e:
                refused.append({"ref": r, "why": str(e)})
    if a.commit and (a.all or not refused):
        with progress("accepting") as tick:
            ready = [leaves.accept(row["ref"], a.root, commit=True)
                     for row in ptrack(ready, tick)]
    if ready:
        out(a, ready, name="leaves")
    if refused:
        out(a, refused, name="refused", heading=True)
        return verdict(a, 1, f"{len(refused)} of {len(refs)} leaves refused")
    stale = sum(bool(r["read off the old picture"]) for r in ready)
    return verdict(a, 0, f"{len(ready)} leaves " + ("accepted" if a.commit else
                   "ready; --commit writes them") + (
                   f". {stale} were read with other pictures painted out: read them again "
                   "(`lines predict PP-NNN --force`)" if stale else ""))


def run_twice(a) -> int:
    from .. import leaves_twice as T
    from ..dispatch import LEAVES, Unready, queue_refs
    if a.commit:
        with progress("bringing the second readings in"):
            held = {r["ref"]: r for r in T.take(a.root)}
    else:
        held = {r: {"state": "being read", "why": ""} for r in T.laid(a.root)}
    with progress("choosing") as tick:
        wanted = T.wanted(a.root, tick)
    rows = [{"ref": r, "for": why, "state": "read twice" if T.second_path(r, a.root).exists()
             else held.get(r, {}).get("state", "to be read"),
             "why": held.get(r, {}).get("why", "")} for r, why in wanted.items()]
    out(a, T.measure(a.root))
    out(a, rows, "leaves", heading=True)
    todo = [r["ref"] for r in rows if r["state"] == "to be read"]
    if not a.commit or not todo or any(r["state"] == "being read" for r in rows):
        return 0
    copy = T.lay(todo, a.root)
    try:
        prompt = queue_refs(todo, copy, track=LEAVES)["prompt"]
    except Unready as e:
        raise click.ClickException(str(e)) from None
    click.echo(prompt)
    click.echo(f"\n{len(todo)} leaves laid out in {copy}. Send the prompt above, unedited, to "
               f"{-(-len(todo) // 8)} readers, and run this again when they are done.", err=True)
    return 0


def run_edit(a) -> int:
    from ..paths import all_scans
    from ..web import Sessions
    from ..web import serve as web
    refs = page_refs(a) or all_scans(a.root)
    if not refs:
        print("no leaf has a scan here: harness scans extract", file=sys.stderr)
        return 1
    home = f"/page/{refs[0]}" if len(refs) == 1 else "/"
    session = {"queue": refs if len(refs) > 1 else all_scans(a.root)}
    if joined := web.handoff("leaf", session, open_at=home, port=a.port, root=a.root):
        import webbrowser
        print(f"leaf edit -> {joined}   (joined the running server)")
        webbrowser.open(joined)
        return 0
    web.serve("leaf", a.root, Sessions(root=a.root, by_editor={"leaf": session}),
              banner=[f"leaf edit, {len(session['queue'])} leaves -> "
                      f"{web.url_for('leaf', home, port=a.port, root=a.root)}   (ctrl-c when done)"],
              open_at=home, ports={"leaf": a.port} if a.port else None)
    return 0


def run_doubts(a) -> int:
    from ..figures import fig_refs
    from ..zones import agents_kinds
    refs = page_refs(a) or sorted({*_read(a), *fig_refs(a.root)})
    rows = []
    with progress("reading the leaves") as tick:
        for r in ptrack(refs, tick):
            rows += leaves.asked(r, a.root)
    out(a, rows, name="asked", heading=True)
    if alone := {r: k for r, k in agents_kinds(a.root).items() if r in refs or a.all}:
        out(a, [{"ref": r, "kind": k} for r, k in sorted(alone.items())],
            "out of the text on agents' word alone", heading=True)
    return 0


def run_answer(a) -> int:
    from ..refs import norm_ref
    said = [n for n, v in (("--kind", a.kind), ("--no-pictures", a.no_pictures),
                           ("--folio", a.folio), ("--item", a.item)) if v]
    if len(said) > 1:
        raise click.UsageError("say one thing: --kind, --no-pictures, --folio or --item")
    if (a.box or a.text or a.turn is not None or a.gone) and not a.item:
        raise click.UsageError("--box, --text, --turn and --gone say what --item is")
    if a.unprinted and not a.folio:
        raise click.UsageError("--unprinted says how --folio stands")
    refs = page_refs(a)
    if len(refs) > 1 and not a.kind:
        raise click.UsageError("one leaf at a time, but for --kind")
    if not said:
        if a.commit:
            raise click.UsageError("--commit what? Say --kind, --no-pictures, --folio or --item")
        out(a, [_item(refs[0], b) for b in leaves.items(refs[0], a.root)], "items")
    elif a.kind:
        out(a, leaves.answer_kind(refs, a.kind, a.root, a.commit), "answer")
    elif a.folio:
        try:
            said = leaves.answer_folio(refs[0], "" if a.folio == "none" else a.folio,
                                       not a.unprinted, a.root, a.commit)
        except ValueError as e:
            raise click.ClickException(str(e)) from None
        out(a, [said], "answer")
    elif a.no_pictures:
        ref = norm_ref(refs[0])
        off = leaves.save(ref, [], a.root) if a.commit else ""
        out(a, [{"ref": ref, "now": "no picture", "read off the old picture": off}], "answer")
    else:
        box = _corners(a.box) if a.box else None
        out(a, [leaves.answer(refs[0], a.item, a.root, box, list(a.text) or None, a.turn,
                              a.gone, a.commit)], "answer")
    return 0


def run_predict(a) -> int:
    from ..figures import predict
    from ..paths import all_scans
    with progress("segmenting figures") as tick:
        rows = predict(page_refs(a) or all_scans(a.root), a.root, model_path=a.model,
                       device=a.device, force=a.force, tick=tick)
    out(a, rows)
    return 0
