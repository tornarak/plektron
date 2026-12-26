"""`harness leaf` — what is on each leaf, before anything is read (`harness/leaves.py`).

Its kind, its pictures and its captions, off the scan, by `leaf-reader` agents. Runs
first: `ocr predict` and `zones predict` read a raster with these boxes painted out.
"""
from __future__ import annotations

from collections import Counter

import click

from .. import leaves
from ..parallel import ptrack
from ..render import progress
from ._common import action, arg, group, opt, out, page_refs, refs_arg, verdict


def register(cli):
    g = group(cli, "leaf", "what is on each leaf, before anything is read: its kind, its "
              "pictures and its captions, off the scan by a model", section="The passes",
              sections=("The pass", "The human's share"))

    p = action(g, "queue", run_queue, section="The pass",
               help="validate a batch of leaves, write it to review/_leaf_queue.txt, and "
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

    p = action(g, "verdict", run_verdict, section="The pass",
               help="the gate on review/PP-NNN/leaf.json. Exit 1 when any named verdict "
               "fails or is missing; what a sound one leaves open is listed")
    refs_arg(p, all_="every leaf holding a verdict")

    p = action(g, "reconcile", run_reconcile, section="The pass",
               help="what the batch came back with: each leaf read, CLAIMED but with no "
               "verdict, or unclaimed. Exit 1 naming those that produced nothing")
    refs_arg(p)

    p = action(g, "sheet", run_sheet, section="The human's share",
               help="contact sheets of every leaf a model called something other than text "
               "and no human has answered, each under its proposed kind")
    refs_arg(p, all_="every such leaf")

    p = action(g, "mark", run_mark, section="The human's share",
               help="record the human's answer to the sheet: each leaf is the kind it was "
               "called, except those under --text. Report by default")
    refs_arg(p, all_="every leaf the sheet shows")
    opt(p, "--text", multiple=True, metavar="PP-NNN",
        help="a leaf on the sheet that is a text page after all; repeatable")
    opt(p, "--commit", is_flag=True, help="write the marks; report otherwise")

    p = action(g, "publish", run_publish, section="The human's share",
               help="lay a leaf's boxes and captions into llm/fig/, to be built on at "
               "#llm: only under the text's `figures_publish` ruling, never into gt/fig/, "
               "and never once the checked sample says stop. Report by default. Exit 1 "
               "when a leaf is held or the sample says stop")
    refs_arg(p, all_="every leaf holding a verdict and no human's boxes; a held one is "
                     "listed and the rest are written")
    opt(p, "--commit", is_flag=True, help="write llm/fig/; report otherwise")

    p = action(g, "triage", run_triage, section="The human's share",
               help="the leaves a human still owes a `figures_publish` text, and what the "
               "sampled ones saved so far say of the ones nobody opens. Exit 1 on `stop`")
    refs_arg(p, all_="every leaf holding a verdict and no human's boxes")
    opt(p, "--refs", is_flag=True,
        help="the waiting refs alone, one a line, to hand to `zones edit`; those waiting "
             "on their kind are the sheet's and left out")


def _judged(a) -> list[str]:
    from ..figures import FIGDIR
    from ..paths import all_refs, leaf_path, page_refs_under
    if refs := page_refs(a):
        return refs
    keyed = set(all_refs(a.root, FIGDIR))
    return [r for r in page_refs_under(a.root)
            if r not in keyed and leaf_path(r, a.root).exists()]


def run_queue(a) -> int:
    from ..dispatch import LEAVES, Unready, leaf_build, queue_refs
    refs = page_refs(a)
    if not refs:
        left = []
        with progress("selecting") as tick:
            for r in ptrack(leaves.candidates(a.root), tick):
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


def run_look(a) -> int:
    from ..refs import norm_ref
    try:
        box = [int(n) for n in a.box.split(",")]
        if len(box) != 4:
            raise ValueError
    except ValueError:
        raise click.UsageError("a box is X0,Y0,X1,Y1 in page pixels") from None
    try:
        path = leaves.look(norm_ref(a.ref), box, a.root)
    except (ValueError, OSError) as e:
        raise click.ClickException(str(e)) from None
    click.echo(path.resolve())
    return 0


def run_verdict(a) -> int:
    refs, pages, errors, left = _judged(a), [], [], []
    with progress("judging") as tick:
        recs = [leaves.issues(r, a.root) for r in ptrack(refs, tick)]
    for rec in recs:
        v = rec["verdict"] or {}
        pages.append({"ref": rec["ref"], "kind": v.get("kind") or "",
                      "pictures": len(v.get("pictures") or []),
                      "captions": len(v.get("captions") or []),
                      "notes": len(v.get("notes") or []), "errors": len(rec["errors"])})
        errors += [{"ref": rec["ref"], "error": e} for e in rec["errors"]]
        left += [{"ref": rec["ref"], "open": e} for e in rec["open"]]
    out(a, pages, name="pages")
    if errors:
        out(a, errors, name="errors", heading=True)
    if left:
        out(a, left, name="open", heading=True)
    bad = len({e["ref"] for e in errors})
    return verdict(a, 1 if bad else 0, f"{bad} of {len(refs)} verdicts fail" if bad
                   else f"{len(refs)} verdict(s) sound")


def run_reconcile(a) -> int:
    from ..dispatch import LEAVES, reconcile
    rows = reconcile(page_refs(a), a.root, LEAVES)
    out(a, rows, name="refs")
    missing = [r["ref"] for r in rows if r["state"] != LEAVES.done]
    return verdict(a, 1 if missing else 0,
                   f"{len(missing)} came back with no verdict: {', '.join(missing)}"
                   if missing else "every leaf was read")


def _unsettled(a) -> dict[str, str]:
    from ..zones import load_splits
    splits, ruled = load_splits(a.root), leaves.text_ruled(a.root)
    return {r: k for r in _judged(a) if (k := leaves.unsettled(r, a.root, splits, ruled))}


def run_sheet(a) -> int:
    from ..scans import leaf_sheets
    kinds = _unsettled(a)
    if not kinds:
        return verdict(a, 0, "no leaf is waiting on its kind")
    # Grouped by what they were called, so the odd one out stands among its likes.
    refs = sorted(kinds, key=lambda r: (leaves.KINDS.index(kinds[r]), r))
    with progress("sheets") as tick:
        rows = leaf_sheets(refs, a.root, None, tick, kinds=kinds)
    out(a, rows, name="sheets")
    return verdict(a, 0, f"{len(refs)} leaves. `leaf mark --all --text PP-NNN … --commit` "
                         "records which of them are text after all")


def run_mark(a) -> int:
    from ..refs import norm_ref
    text = [norm_ref(r) for r in a.text]
    refs = page_refs(a) or list(_unsettled(a))
    try:
        with progress("marking"):
            rows = leaves.mark(refs, a.root, text, commit=a.commit)
    except ValueError as e:
        raise click.ClickException(str(e)) from None
    out(a, rows, name="leaves")
    return verdict(a, 0, f"{len(rows)} "
                         + ("marked" if a.commit else "to mark; --commit writes them"))


def _estimate(a) -> dict:
    try:
        est = leaves.estimate(a.root)
    except ValueError as e:
        raise click.UsageError(str(e)) from None
    return est


def run_publish(a) -> int:
    est = _estimate(a)
    out(a, est, "sample")
    if est["state"] == "stop":
        return verdict(a, 1, "the checked sample is worse than `max_error` allows: nothing "
                             "is published until the boxes are better")
    refs, rows, held = _judged(a), [], []
    with progress("checking") as tick:
        for r in ptrack(refs, tick):
            try:
                rows.append(leaves.publish(r, a.root))
            except (ValueError, OSError) as e:
                held.append({"ref": r, "why": str(e)})
    if a.commit and (not held or a.all):
        for row in rows:
            leaves.publish(row["ref"], a.root, commit=True)
    if rows:
        out(a, rows, "pages")
    if held:
        out(a, held, "held", heading=True)
        return verdict(a, 1, f"{len(held)} of {len(refs)} leaves held")
    return verdict(a, 0, f"{len(rows)} leaves "
                         + ("published" if a.commit else "ready; --commit writes them"))


def run_triage(a) -> int:
    est = _estimate(a)
    with progress("judging") as tick:
        rows = leaves.triage(_judged(a), a.root, tick)
    waiting = [r for r in rows if r["class"] != "plain"]
    if a.refs:
        for r in waiting:
            if r["class"] != "kind":
                print(r["ref"])
        return 1 if est["state"] == "stop" else 0
    n = Counter(r["class"] for r in rows)
    out(a, {"leaves": len(rows), **{c: n[c] for c in leaves.CLASSES},
            "waiting": len(waiting)})
    out(a, est, "sample")
    if waiting:
        out(a, waiting, "waiting", heading=True)
    if est["state"] == "stop":
        return verdict(a, 1, "the sample's error rate is over `max_error`")
    return verdict(a, 0, "the sample is within `max_error`" if est["state"] == "pass"
                   else "too few sampled leaves are saved to say")
