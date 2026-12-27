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
              sections=("The pass", "The human's share", "The segmenter"))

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

    p = action(g, "sheet", run_sheet, section="The human's share",
               help="whole leaves, downscaled and tiled onto contact sheets, each labelled "
               "with its ref and its kind: `plate` where the editor ruled it, `plate?` where "
               "a model called it so and nobody has answered. For what a leaf is, never for "
               "what it says")
    refs_arg(p, all_="every leaf of the book")
    opt(p, "--unanswered", is_flag=True,
        help="only the leaves waiting on the editor, grouped by what they were called")
    opt(p, "--out", metavar="DIR", help="write elsewhere [review/leaves/sheets]")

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

    p = action(g, "predict", run_predict, section="The segmenter",
               help="run the figure segmenter over the raw scans into mz/fig/, for a book "
               "whose PDF places no pictures of its own. No model is installed")
    refs_arg(p, all_="every page with a raster")
    opt(p, "--force", is_flag=True,
        help="overwrite an existing mz/fig/ page, whose file is the only record of what "
             "wrote it")
    opt(p, "--model", metavar="M", default=None, help="model path [the installed one]")
    opt(p, "--device", metavar="D", default="auto", help="torch device [auto]")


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
    leaves.propose(refs, a.root)
    if not refs:
        left = []
        wanted = leaves.candidates(a.root)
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


def run_check(a) -> int:
    from .. import figures as F
    from ..paths import leaf_path, page_refs_under
    from ..zones_config import load_config
    refs, cfg, tables = page_refs(a), None, {k: [] for k in ("errors", "open", "warnings")}
    if a.all:
        refs = sorted({*F.fig_refs(a.root), *(r for r in page_refs_under(a.root)
                                             if leaf_path(r, a.root).exists())})
    rows = []
    with progress("checking") as tick:
        for r in ptrack(refs, tick):
            if F.alto_for(r, a.root).exists():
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
    from pathlib import Path

    from ..paths import all_scans
    from ..scans import leaf_sheets
    from ..zones import LEAF_KINDS, load_splits
    called = _unsettled(a)
    if a.unanswered:
        if not called:
            return verdict(a, 0, "no leaf is waiting on its kind")
        # Grouped by what they were called, so the odd one out stands among its likes.
        refs = sorted(called, key=lambda r: (leaves.KINDS.index(called[r]), r))
    else:
        refs = page_refs(a) or all_scans(a.root)
    kinds = {r: k for r, k in load_splits(a.root).items() if k in LEAF_KINDS}
    kinds |= {r: f"{k}?" for r, k in called.items()}
    with progress("sheets") as tick:
        rows = leaf_sheets(refs, a.root, Path(a.out) if a.out else None, tick, kinds=kinds)
    out(a, rows, name="sheets")
    return verdict(a, 0, f"{len(called)} leaves wait on the editor. `leaf mark --all --text "
                         "PP-NNN … --commit` records which of them are text after all"
                   if called else f"{len(refs)} leaves")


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


def run_predict(a) -> int:
    from ..figures import predict
    from ..paths import all_scans
    with progress("segmenting figures") as tick:
        rows = predict(page_refs(a) or all_scans(a.root), a.root, model_path=a.model,
                       device=a.device, force=a.force, tick=tick)
    out(a, rows)
    return 0
