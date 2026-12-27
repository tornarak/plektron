"""`harness fig` — the figure and caption track in `gt/fig/`.

Apart from `zones`: a zone is a fixed-width band of the measured text column and a figure
a freely-placed rectangle. The two tracks share one editor and one keyboard; they share
no geometry, no split lists and no exemption files.

What gates the store is `leaf check`, and what runs its segmenter `leaf predict`.
"""
from __future__ import annotations

import click

from .. import figures as F
from ..parallel import ptrack
from ..render import progress
from ._common import (
    action,
    group,
    opt,
    out,
    page_refs,
    refs_arg,
)


def register(cli):
    g = group(cli, "fig", "the figure and caption track in gt/fig/ — freely "
              "placed rectangles over the picture and its caption, each caption "
              "block carrying its adjudicated text, and the "
              "segmenter trained on them",
              sections=("The store", "The segmenter"), section="The passes")

    p = action(g, "delete", run_delete, section="The store",
               help="withdraw a page from the figure store: its ALTO, its split "
               "mark and its rule exemptions. The counterpart to the store's "
               "refusal of an empty page — absence of a file is how this store "
               "records 'no figures here', so an emptied page has no other way "
               "to say so. Withdrawing a block withdraws the caption on it, which "
               "is why `save_figs` refuses a geometry save that would drop "
               "ratified text unless the caller says it means to")
    _refs(p)
    opt(p, "--commit", is_flag=True,
        help="actually delete. Without it the row is a preview and nothing is "
             "written")

    p = action(g, "turns", run_turns, section="The store",
               help="every picture that records a turn, or whose caption "
               "suggests one, and how the two stand: open (suggested, nobody has "
               "ruled), ruled, agrees, differs. A picture set sideways records "
               "the quarter turn clockwise that stands it up, as ALTO's own "
               "ROTATION, keyed in `zones edit` and never by rule; the suggestion "
               "reads a caption set on its side beside its picture, and is a "
               "question for the editor, not a record. Measurement: exits 0")
    _refs(p, "every page the figure store holds")

    p = action(g, "restore", run_restore, section="The store",
               help="write the adjudicated captions into gt/fig/ as "
               "String/@CONTENT — one String per printed line, inside one "
               "TextLine carrying the block's own bbox. **This is the "
               "one writer**: the store is populated by restoring rulings, which is "
               "what lets the text carry "
               "#gt. Refuses a block with neither a ruling nor a reading, a "
               "target that already holds text without --force, and any "
               "unlicensed mark")
    _refs(p, "every page the figure store holds")
    opt(p, "--force", is_flag=True,
        help="overwrite captions already in the store. Once this has run every "
             "FigDesc holds one, so a second pass is a deliberate act")
    opt(p, "--commit", is_flag=True,
        help="actually write. Without it the report comes back the same and "
             "nothing on disk changes")

    p = action(g, "review", run_review, section="The store",
               help="adjudicate the captions the two readings disagree on, in "
               "the browser — every one in a single document, each with its own "
               "strip and what the store already holds beside the box. This is "
               "`reading review --issues` with a different block builder and a "
               "different store: same page, same palette, same keyboard, same "
               "all-or-nothing and prior-text guards, because adjudicating "
               "flagged fields from many pages at once is the same act whatever "
               "the fields are")
    opt(p, "--verdict", type=click.Choice(("differ", "lines_differ", "all")),
        default="differ", help="which disagreements to carry [differ]")
    opt(p, "--port", type=int, default=None, metavar="N",
        help="serve on this port instead of the editor's registered one")

def _refs(p, all_: str | None = None):
    return refs_arg(p, all_=all_)


def run_delete(a) -> int:
    with progress("deleting") as tick:
        rows = [F.delete_figs(r, a.root, commit=a.commit)
                for r in ptrack(page_refs(a), tick)]
    out(a, rows)
    return 0


def run_turns(a) -> int:
    with progress("reading turns") as tick:
        rep = F.turn_census(page_refs(a) or None, a.root, tick)
    rows, open_refs = rep.pop("rows"), rep.pop("open_refs")
    out(a, {**rep, "open_refs": " ".join(open_refs)})
    if rows:
        out(a, rows, "pictures")
    return 0


def run_restore(a) -> int:
    from .. import captions as C
    with progress("restoring captions") as tick:
        rep = C.restore(a.root, refs=page_refs(a) or None,
                        force=a.force, commit=a.commit, tick=tick)
    out(a, rep)
    return 0


def run_review(a) -> int:
    from .. import captions as C
    from ..web import Sessions
    from ..web import serve as web

    # Resolved before the socket is bound, so a refusal comes before a browser opens.
    rep = C.witness(a.root)
    rows = [r for r in rep["rows"]
            if a.verdict == "all" or r["verdict"] == a.verdict]
    if not rows:
        print(f"nothing to adjudicate: {rep['agree']} of {rep['compared']} "
              f"captions agree and none is {a.verdict}")
        return 0

    session = {"verdict": a.verdict}
    banner = [
        f"adjudicate {len(rows)} caption(s) the two readings disagree on -> "
        f"{web.url_for('review', path='/captions', port=a.port)}   "
        "(Save all, then ctrl-c)",
        f"  blind read: {rep['blind']}   agree {rep['agree']}/{rep['compared']}",
    ]
    joined = web.handoff("review", session, port=a.port, root=a.root)
    if joined:
        import webbrowser

        url = f"{joined.rstrip('/')}/captions"
        print(f"{banner[0].split(' -> ')[0]} -> {url}   (joined the running server)")
        webbrowser.open(url)
        return 0
    web.serve("review", a.root,
              Sessions(root=a.root, by_editor={"review": session}),
              banner=banner, open_at="/captions",
              ports={"review": a.port} if a.port else None)
    return 0


def run_remark(a) -> int:
    out(a, F.remark_eval(a.root, fraction=a.fraction, commit=a.commit))
    return 0


def run_assemble(a) -> int:
    res = F.assemble(a.root, scratch=a.scratch)
    cmd = res.pop("command")
    out(a, res)
    # Reported and **never run**: training holds the GPU for hours and belongs in the
    # user's own terminal. Named, because `--json` refuses two unnamed sections.
    out(a, {"run this yourself": cmd}, "run this yourself")
    return 0


def run_score(a) -> int:
    res = F.score(a.root, model_path=a.model, min_iou=a.min_iou)
    out(a, {"model": res["model"], "min_iou": res["min_iou"]})
    rows = []
    for split, acc in res["splits"].items():
        for label in (F.GRAPHIC, F.FIGDESC):
            c = acc[label]
            rows.append({"split": split, "class": label, "truth": c["truth"],
                         "predicted": c["predicted"], "matched": c["matched"],
                         "recall": c["recall"], "precision": c["precision"]})
    out(a, rows, "classes")
    out(a, [{"split": s, "pages": v["pages"], "empty_pages": v["empty_pages"],
             "spurious_on_empty": v["spurious_on_empty"]}
            for s, v in res["splits"].items()], "negatives")
    return 0


def run_install(a) -> int:
    out(a, F.install_model(a.checkpoint, a.root, name=a.name,
                           commit=a.commit, device=a.device))
    return 0
