"""`harness train` — the three model-training tracks under one verb.

An action lands here if its subject is *training a model*; everything about the
**stores**, `predict` included, stays in `leaf`, `zones` and `lines`.

**TRACK is a positional with a per-action pool.** What spends the GPU has no `--all`: these are
the most expensive verbs in the harness, and three training sets are not one act.

**A flag that does not apply to the named track is refused, never ignored**
(`_track_only`). `--model` means "score this checkpoint in memory", so it is refused for
`fig`, whose score always reads `mz/fig/` against `gt/fig/` and reports the producer that
store names.
"""
from __future__ import annotations

import click

from .. import figures as F
from .. import train as T
from ..parallel import ptrack
from ..render import progress
from ..zones import TEXT_SPLITS
from ._common import action, arg, group, opt, out, page_refs, refs_arg
from ._common import add_jobs as _add_jobs
from ._zones import DECODE_HELP, DEVICE_HELP, MODEL_HELP


def register(cli):
    g = group(cli, "train", "train, score and install this project's models — "
              "the zone segmenter, the figure segmenter and the text "
              "recognizer, one track each")

    p = action(g, "mark", run_mark, pageable=False, help="put each named page in the "
               "track's `train` or `eval` list. What a leaf is, plate or blank or text, "
               "is `leaf answer --kind`'s to say")
    _track_arg(p, ("zones",))
    arg(p, "split", type=click.Choice(TEXT_SPLITS), metavar="SPLIT")
    # No `--all`: it would put every page in one list.
    refs_arg(p)
    opt(p, "--commit", is_flag=True, help="actually write the marks; preview otherwise")

    p = action(g, "diff", run_diff, help="what differs between a track's ground truth and "
               "its mz/ store — paired by vertical overlap, reported as only_in_gt (a "
               "missed region), only_in_mz (an invented one), label (paired but named "
               "differently) or edge (same region, cut elsewhere, beyond min_zone_h_px). "
               "Measurement — exit 0")
    _track_arg(p, ("zones",))
    refs_arg(p, all_="every page present in both stores")

    p = action(g, "remark-eval", run_remark_eval, pageable=False,
               help="mint or extend a track's train/eval split. Stratified per "
               "part, independent pages first, spread rather than taken off the "
               "front. **Additive**: a mark a human already made is never moved, "
               "or the held-out set drifts with whatever was keyed last and "
               "stops being held out")
    _track_arg(p, T.SPLITTABLE)
    opt(p, "--fraction", type=float, default=None, metavar="F",
        help="share to hold out [the track's own: 0.20 for the segmenters, "
             "0.10 for ocr, whose unit is a line rather than a page]")
    opt(p, "--commit", is_flag=True,
        help="write the split marks; without it, a preview")

    p = action(g, "assemble", run_assemble, pageable=False,
               help="lay out a track's train/<track>/data/ from its split "
               "marks and report the ketos invocation. **Runs nothing** — a run "
               "holds the GPU for hours and belongs in your own terminal. Pure "
               "scratch: the split a model trained on travels in that model's "
               "own manifest, so this may be clobbered freely")
    _track_arg(p, T.ASSEMBLABLE)
    opt(p, "--scratch", is_flag=True,
        help="train from random init rather than fine-tuning the base model. "
             "For the segmenters it is also the one configuration in which the "
             "class-map permutation cannot arise, there being no output layer "
             "to renumber")
    opt(p, "--also", multiple=True, metavar="BOOK=SHARE",
        help="zones and ocr: train on this share of another book's training pages too, "
             "bogoras-chukchee=0.5, the same pages every time. Only this book's own pages "
             "are held out")
    opt(p, "--unreviewed", is_flag=True,
        help="zones and ocr: train on pages no human has checked as well, the zones agents "
             "made (llm/zones/) and the readings accepted from a model (llm/ocr/). A share of "
             "them is held out")
    opt(p, "--no-gloss", multiple=True, metavar="BOOK",
        help="ocr only: leave out that book's rows of gloss, the small type that translates "
             "the line above it")
    opt(p, "--batch", type=int, default=None, metavar="N",
        help=f"ocr only: lines per forward pass in the reported command "
             f"[{T.BATCH}]. The first thing to lower if the run runs out of VRAM")
    opt(p, "--right-lines", type=click.IntRange(min=0), default=None, metavar="N",
        help="ocr only: train on every line the machine's draft in mz/ocr/ got "
             "wrong and on N of those it got right, not on every line [every "
             "line]. The held-out pages stay whole")
    opt(p, "--epochs", type=click.IntRange(min=1), default=None, metavar="N",
        help="ocr only: train for exactly N epochs in the reported command "
             "[until 5 in a row score no better, and 10 at least]")

    p = action(g, "install", run_install, pageable=False,
               help="score a checkpoint, **refuse a permuted class map**, then "
               "install it into models/<track>/ with a manifest and the split "
               "it consumed. Everything that makes a checkpoint trustworthy is a "
               "precondition of the artifact existing, so the copy is last")
    _track_arg(p, T.INSTALLABLE)
    arg(p, "checkpoint", metavar="CHECKPOINT")
    p.help += ("\n\nCHECKPOINT: the .safetensors a run wrote. It is named "
               "best_<score>.safetensors in the run's own directory — ketos puts "
               "the checkpoint's own accuracy in the filename, so it is not "
               "knowable until the run ends.")
    opt(p, "--name", default=None,
        help="installed model name [the track's own]. The accuracy stays out of "
             "it: a default path that changes every retrain is a default nobody "
             "can use")
    opt(p, "--device", default="auto", help=DEVICE_HELP)
    opt(p, "--unreviewed", is_flag=True,
        help="zones only: score the pages only agents have zoned as well, against "
             "llm/zones/. For a model trained on them")
    opt(p, "--commit", is_flag=True,
        help="copy the checkpoint and its split into models/; preview otherwise")
    _add_jobs(p, processes=True)

    p = action(g, "score", run_score, pageable=False,
               help="compare a track's mz/ store against its ground truth, per "
               "split and never blended — agreement on the trained-on pages is "
               "the editor's own judgement read back. Measurement: exit 0")
    _track_arg(p, T.SCORABLE)
    opt(p, "--model", default=None,
        help=f"zones only: {MODEL_HELP}. Given, the checkpoint is segmented in "
             "memory rather than read out of mz/zones/. Refused for fig, whose "
             "score always reads mz/fig/")
    opt(p, "--decode", type=click.Choice(("raw", "dp")), default=None,
        help=f"zones only: {DECODE_HELP}")
    opt(p, "--device", default="auto", help=DEVICE_HELP)
    opt(p, "--min-iou", type=float, default=None, metavar="F",
        help=f"fig only: area overlap at which a predicted box counts as "
             f"found [{T.MIN_IOU}]")
    opt(p, "--unreviewed", is_flag=True,
        help="zones only: score the pages only agents have zoned as well, against "
             "llm/zones/. For a model trained on them")
    _add_jobs(p, processes=True)

    p = action(g, "remap", run_remap, pageable=False,
               help="put the learned names back on the model's output channels, "
               "when `score` shows the disagreement is a consistent relabelling "
               "rather than a weak model. Derives the map on the training pages, "
               "refuses unless it is 1-1 and holds out; the original is kept "
               "as .bak")
    _track_arg(p, T.REMAPPABLE)
    opt(p, "--model", default=None,
        help=f"{MODEL_HELP}. Given, it is measured itself, in memory, and not by "
             "mz/zones/")
    opt(p, "--device", default="auto", help=DEVICE_HELP)
    opt(p, "--unreviewed", is_flag=True,
        help="measure on the pages only agents have zoned as well, against "
             "llm/zones/. For a model trained on them")
    opt(p, "--commit", is_flag=True,
        help="rewrite the model's class map; preview otherwise")
    _add_jobs(p, processes=True)


def _track_arg(p, pool):
    """The track selector, identical on every action but for its pool."""
    arg(p, "track", metavar="TRACK", type=click.Choice(pool))
    p.help = (f"{p.help}\n\nTRACK: which model. One of: {', '.join(pool)}.")


def _track_only(a, flags: dict[str, tuple[str, ...]]) -> None:
    """Refuse a flag the named track has no way to use.

    `flags` maps the attribute to `(spelling, *tracks that accept it)`. A flag silently
    ignored would mean a run configured by something never read.
    """
    for attr, spec in flags.items():
        spelling, tracks = spec[0], spec[1:]
        given = getattr(a, attr, None)
        if given is not None and given is not False and given != () and a.track not in tracks:
            raise ValueError(
                f"{spelling} does not apply to the {a.track} track — it is "
                f"{'/'.join(tracks)} only. One meaning per flag name, so a flag "
                "that means nothing here is an error rather than an omission")


def _fill(a, **defaults):
    """Put a track's own default on the namespace where the caller named none.

    A shared flag parses with `default=None`, since the tracks' defaults differ and
    `_track_only` must see whether it was typed.
    """
    for k, v in defaults.items():
        if getattr(a, k, None) is None:
            setattr(a, k, v)
    return a


#: The runners below only dispatch: each track's body, and its report's shape, is in its
#: own CLI module, but for the figure track's, which are at the foot of this one.


def run_mark(a) -> int:
    from .. import zones as zmod
    rows = zmod.mark(page_refs(a), a.split, a.root, commit=a.commit)
    out(a, rows, name="marks")
    return 0


def run_diff(a) -> int:
    from collections import Counter

    from .. import zones as zmod
    from ..zones_config import load_config
    cfg = load_config(a.root)
    # An aggregate: refs scope it and do not multiply it.
    scope = page_refs(a) or sorted(
        set(zmod.zone_refs(a.root)) & set(zmod.zone_refs(a.root, zmod.MZDIR)),
        key=zmod.parse_ref)
    with progress("diffing zones") as tick:
        rows = [r for ref_ in ptrack(scope, tick)
                for r in zmod.zone_diff(ref_, a.root, cfg)]
    out(a, {"pages": len(scope), "differences": len(rows),
            "pages_differing": len({r["ref"] for r in rows}),
            "by_kind": " ".join(f"{k}:{v}" for k, v in
                                sorted(Counter(r["kind"] for r in rows).items()))})
    if rows:
        out(a, rows, "differences")
    # Per-page departure: not *what* differs but **how far the human went beyond the
    # model**, the scale `_independent` reads.
    #
    # **Its scope is the keyed store, not the intersection the rows above use**, or `no
    # prediction`, the strongest independence claim in the table, could never appear. The
    # two sections' page counts rightly differ by the pages nothing predicted.
    with progress("measuring departure") as tick:
        dep = zmod.departures(page_refs(a) or zmod.zone_refs(a.root), a.root,
                              tick=tick)
    out(a, dep, "departure")
    return 0


def run_remark_eval(a) -> int:
    a = _fill(a, fraction=T.BY_NAME[a.track].fraction)
    if a.track == "zones":
        from ._zones import run_remark_eval as delegate
    elif a.track == "fig":
        delegate = _fig_remark
    else:
        from ._lines import run_remark_eval as delegate
    return delegate(a)


def shares(said) -> dict[str, float]:
    """`--also BOOK=SHARE`, as `{book: share}`."""
    out = {}
    for one in said or ():
        book, _, share = one.partition("=")
        try:
            out[book] = float(share)
        except ValueError:
            out[book] = 0.0
        if not 0 < out[book] <= 1:
            raise click.UsageError(f"--also {one}: say BOOK=SHARE, a share over 0 and up to 1")
    return out


def run_assemble(a) -> int:
    _track_only(a, {"also": ("--also", "zones", "ocr"),
                    "unreviewed": ("--unreviewed", "zones", "ocr"),
                    "no_gloss": ("--no-gloss", "ocr"),
                    "batch": ("--batch", "ocr"),
                    "right_lines": ("--right-lines", "ocr"),
                    "epochs": ("--epochs", "ocr")})
    a = _fill(a, batch=T.BATCH)
    if a.track == "zones":
        from ._zones import run_assemble as delegate
    elif a.track == "fig":
        delegate = _fig_assemble
    else:
        from ._lines import run_assemble as delegate
    return delegate(a)


def run_install(a) -> int:
    _track_only(a, {"jobs": ("--jobs", "zones"),
                    "unreviewed": ("--unreviewed", "zones")})
    a = _fill(a, name=T.BY_NAME[a.track].model_name)
    if a.track == "zones":
        from ._zones import run_install as delegate
    else:
        delegate = _fig_install
    return delegate(a)


def run_score(a) -> int:
    _track_only(a, {"model": ("--model", "zones"),
                    "unreviewed": ("--unreviewed", "zones"),
                    "decode": ("--decode", "zones"),
                    "jobs": ("--jobs", "zones"),
                    "min_iou": ("--min-iou", "fig")})
    a = _fill(a, decode=T.DECODE, min_iou=T.MIN_IOU)
    if a.track == "zones":
        from ._zones import run_score as delegate
    else:
        delegate = _fig_score
    return delegate(a)


def run_remap(a) -> int:
    from ._zones import run_remap as delegate
    return delegate(a)


# --- the figure track, which has no command group of its own ---

def _fig_remark(a) -> int:
    out(a, F.remark_eval(a.root, fraction=a.fraction, commit=a.commit))
    return 0


def _fig_assemble(a) -> int:
    res = F.assemble(a.root, scratch=a.scratch)
    cmd = res.pop("command")
    out(a, res)
    # Reported and **never run**: training holds the GPU for hours and belongs in the
    # user's own terminal. Named, because `--json` refuses two unnamed sections.
    out(a, {"run this yourself": cmd}, "run this yourself")
    return 0


def _fig_score(a) -> int:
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


def _fig_install(a) -> int:
    out(a, F.install_model(a.checkpoint, a.root, name=a.name,
                           commit=a.commit, device=a.device))
    return 0
