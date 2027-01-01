"""`harness zones` — the seven-type page segmentation, and the segmenter over it.

    gt/zones/     what a human has been through. Tracked.
    mz/zones/     what the model or the rule emitted. Derived, ignored.

`--store` picks which of the two an action reads: a closed set, never a free directory
path, which is how a check ends up compared against its own input, and never the two
blended under one exit code.

**gt gates, mz measures.** `check --store mz` runs the same checks and always exits 0:
nothing there is ratified, and a raw predicted polygon fails the fixed-measure width
check by construction.

The only route from `mz/` to `gt/` is a human in the editor: `save_zones` takes no store
argument.

**The review pass** sits between the two. An agent reads the `mz/zones/` file and writes
`review/PP-NNN/zones.json`, edits against it (`#llm`); the editor shows them applied, and
a save still writes `gt/zones/`. It may put the page's lines right with them
(`line_review`). `bands` is what the agent reads, `check` the gate on what it wrote, and `queue`/`claim`/`reconcile` the dispatch.
"""
from __future__ import annotations

import sys

import click

from ..parallel import ptrack
from ..render import progress
from ._common import (
    action,
    add_jobs,
    arg,
    group,
    one_page_only,
    opt,
    out,
    out_per_ref,
    page_refs,
    refs_arg,
)

ITIN_HELP = ("a work-list to walk instead of scan order: an .lst file "
             "(`chukchi-1-019.xml` per line; bare refs and paths also read), or "
             "a directory taken to mean every page file in it, so "
             "`--itinerary gt/zones` walks the whole store and "
             "`--itinerary gt/zones/_train.lst` walks one split. A work-list, "
             "not a filter — a page not on it still opens and still saves, it "
             "simply has no neighbours")
MODEL_HELP = "the segmentation model (default models/zones-seg/zones-seg.safetensors)"
DEVICE_HELP = "torch device — 'auto' takes cuda:0 when it is available, else cpu"
DECODE_HELP = (
    "how a prediction becomes zones [dp]. 'dp' decodes the page as a chain of "
    "bands by exact dynamic programming, which makes overlaps and sub-minimum "
    "slivers unrepresentable and merges a fragmented band — the mechanical rules "
    "built in rather than checked afterwards — and then applies the paragraph "
    "split. 'raw' vectorises each class heatmap blob-wise, as kraken does, and is "
    "kept for measuring the model apart from the decoder. The order rules are "
    "deliberately left out of 'dp': they are warnings, and a decoder that could "
    "not break them would make them unfalsifiable. "
    "**The default is 'dp' because the decode matters more than the model has** — "
    "on identical weights, blob vectorisation scores 61.3% precision, the DP "
    "80.1%, and the DP plus the paragraph split 90.8%. It was 'raw', and that made "
    "the 30-point decode the thing you got by leaving an argument off, which is "
    "the hazard `--all` exists to prevent one line further up this file")


def register(cli):
    g = group(cli, "zones", "the seven-type page segmentation in "
              "gt/zones/ — a vertical partition of the text column, two "
              "clicks per zone, x taken from config/zones.json and "
              "never from the pointer — plus the segmenter trained on it",
              sections=("The segmenter", "The review pass", "Into the text",
                        "The editor's", "The store"))

    def store_flag(p):
        return opt(p, "--store", type=click.Choice(("gt", "mz")), default=None,
                   help="read one store and no review: 'gt' is the editor's, and "
                        "errors set the exit code; 'mz' is the machine's and is "
                        "measurement, which always exits 0")

    p = store_flag(action(g, "check", run_check, section="The store", help="the gate, on the editor's "
                   "zones where they have saved the page and else on the agent's review of "
                   "it, its line edits included. Named pages give their errors "
                   "and warnings in full; --all sweeps every page with either. "
                   "Errors are mechanical (a width no column offers, two zones on "
                   "top of each other) and set the exit code; the ordering "
                   "assumptions are warnings, configurable and exemptible, "
                   "because a page that breaks them is the interesting page "
                   "rather than the rejected one"))
    refs_arg(p, all_="every page the editor has saved and every other with a review")
    add_jobs(p)
    opt(p, "--itinerary", metavar="LST", default=None,
                   help=f"scope the sweep to a work-list. {ITIN_HELP}")
    opt(p, "--ink", is_flag=True,
                   help="SWEEP ONLY: also read every raster and report ink no "
                        "zone accounts for. Off by default because it costs "
                        "~0.20 s a page against ~1 ms for the file-level checks. "
                        "Always on for named pages, however many — naming two "
                        "must not quietly buy a weaker check than naming one — "
                        "where it is what catches a dropped zone")
    opt(p, "--lines", is_flag=True,
                   help="SINGLE PAGE ONLY: every zone's lines of type — 1-based "
                        "zone and line, y, height, indent against the page's own "
                        "body margin, width. `h` is the tell for the two "
                        "line-detection failures: ~6 px is a speck that passed "
                        "the floor, ~100 px is two lines a descender welded. Off "
                        "by default: it is only wanted when something inside a "
                        "zone is in question, and it costs a second raster decode")

    p = action(g, "edit", run_edit, section="The store", pageable=False, help="a page's zones and its numbered lines by hand, in the "
            "browser, with the questions it is asked: with no page named, the pages "
            "something is asked about, or, with none, those nobody has finished. The "
            "session steps through pages with the arrow keys and saving a page makes it "
            "yours whole, in gt/zones/, so the ref is where to start, not the only "
            "page reachable. `/` and `?` cycle the store shown (gt, mz, llm, "
            "paras); a machine page opens as an unsaved proposal and promoting it "
            "takes an edit or an explicit save")
    refs_arg(p, all_="every scan, in order",
             extra=", and several *are* an itinerary: the session opens at the "
                   "first and walks the list. One ref is a page to start at, not "
                   "the only page reachable")
    opt(p, "--itinerary", metavar="LST", default=None, help=ITIN_HELP)
    opt(p, "--port", type=int, default=8732,
                   help="port (default 8732; `reading edit` holds 8731, so "
                        "both can run at once)")

    p = action(g, "predict", run_predict, section="The segmenter", help="run the trained segmenter and write raw ALTO into "
            "mz/zones/ — the machine store, never gt/. Input is always the "
            "blotted raster, since that is what the model was trained on. A page "
            "that already has a prediction is left alone unless --force, so a "
            "sweep is resumable and a retrain cannot silently replace the model "
            "sha each file records")
    refs_arg(p, all_="every page with a blotted raster",
             extra=". An exempt mark does not stop a named page — naming it is "
                   "the request — and several go through one process, the model "
                   "loading once")
    opt(p, "--itinerary", metavar="LST", default=None,
                   help=f"predict over a work-list. {ITIN_HELP}")
    opt(p, "--force", is_flag=True,
                   help="re-run over pages that already have a prediction. What "
                        "you want after installing a new model, and only then — "
                        "the mz file's sha256 is the store's only witness to "
                        "which model wrote it")
    opt(p, "--model", default=None, help=MODEL_HELP)
    opt(p, "--decode", type=click.Choice(("raw", "dp")), default="dp",
                   help=DECODE_HELP)
    opt(p, "--device", default="auto", help=DEVICE_HELP)

    p = action(g, "propose", run_propose, section="The segmenter", help="derive zones by rule off the text layer's rows "
            "(mz/ocr/, as `lines import` wrote it) into mz/zones/ — the machine "
            "store, never gt/. A rule, not a model: its file says `kind: rule` "
            "and carries every threshold it used. Only a text whose "
            "config/zones.json holds a `text_rule` block can be proposed")
    refs_arg(p, all_="every page marked train or eval",
             extra=". A ruled leaf is skipped even when named: it holds no zone "
                   "file in either store, and a rule has no case to excuse")
    opt(p, "--commit", is_flag=True,
                   help="write mz/zones/; report only otherwise")
    opt(p, "--force", is_flag=True,
                   help="replace a page's existing mz/zones/ file, whichever "
                        "producer wrote it")

    p = action(g, "heads", run_heads, help="make one running head of the bands over a "
            "page's head, known by its words: `running_heads` in config/zones.json and the "
            "first lines of mz/ocr/. The machine store, by rule; a page already reviewed is "
            "left alone")
    refs_arg(p, all_="every page with a file in mz/zones/")
    opt(p, "--commit", is_flag=True, help="write mz/zones/; report only otherwise")

    p = action(g, "bands", run_bands, section="The review pass",
               help="one page's mz/zones/ file as the review pass edits it: its "
               "digest and flags, each band numbered with the line indices whose "
               "vertical centre it holds, the lines no band holds, the print no line "
               "holds, and the declared types. Read off the file, never re-derived, so it describes the "
               "file a verdict is against. Measurement — exit 0; exit 2 for a page "
               "with no mz/zones/ or mz/ocr/ file")
    refs_arg(p)

    p = action(g, "queue", run_queue, section="The review pass",
               help="validate a batch for the zone review pass, write it to "
               "review/_zones_queue.txt, and print the one prompt every reviewer "
               "gets. Refuses a ruled leaf, a page keyed in gt/zones/, a page with "
               "no mz/zones/ file, a rule file predating the flags, and a page already holding "
               "a fresh verdict, naming the remedy. Exit 1 on a refusal")
    refs_arg(p, all_="every page with an mz/zones/ file, less those refused, which "
                     "are listed")
    opt(p, "--note", type=str, default=None,
        help="a sentence appended to every page block in this batch")

    action(g, "claim", run_claim, section="The review pass",
           help="take the next unclaimed ref off review/_zones_queue.txt and print "
           "that page's block. Takes no ref, which is the point. Exit 1 when the "
           "queue is out")

    p = action(g, "reconcile", run_reconcile, section="The review pass",
               help="what the batch came back with — each ref reviewed, CLAIMED "
               "but with no verdict, or unclaimed. Exit 1 naming those that "
               "produced nothing")
    refs_arg(p)

    p = action(g, "accept", run_accept, section="Into the text",
               help="take each page as its reviewer left it, unreviewed by you: zones into "
               "llm/zones/, line fixes into llm/lines/. Held: a page whose leaf is not "
               "settled, whose review has an error, or with print outside every zone "
               "(`doubts` lists them); a question holds nothing. The report draws each page a "
               "review changed, for the coordinator to look at first. Report by default. "
               "Exit 1 when a page is held")
    refs_arg(p, all_="every page reviewed and not saved by the editor; a held one is listed "
                     "and the rest go in")
    opt(p, "--by", metavar="MODEL", default="", help="whose reviews they are, `model:NAME`; "
        "with --commit")
    opt(p, "--commit", is_flag=True, help="write them; report otherwise")

    p = action(g, "twice", run_twice, section="Into the text",
               help="a random share of the pages (`read_twice` in the manifest), reviewed "
               "again by an agent who sees nothing of the first review, which says how often "
               "one is wrong. It stops nothing. --commit lays out a copy of the book without "
               "the first reviews and prints the reviewers' prompt; again, it brings them home")
    opt(p, "--commit", is_flag=True, help="lay the copy out, or bring it home")

    p = action(g, "doubts", run_doubts, section="The editor's",
               help="what is still asked about these pages: why one is held, print in no "
               "line, where two reviews part, a reviewer's note. With --all, first the "
               "questions asked of the whole book")
    refs_arg(p, all_="every page reviewed and not saved")
    add_jobs(p)

    p = action(g, "settle", run_settle, section="The editor's",
               help="the editor's answer to a question about the whole book, by its name in "
               "`doubts`: what the thing is (--label), or that it is part of the zone above "
               "it (--above), and the rule in words (--rule). Every place it came up is "
               "relabelled but where the editor has spoken, and the rule goes into the "
               "book's config/zoning.md. Or, --same-as, that two names are one question. "
               "Reports the wording and the places; --commit writes")
    arg(p, "name", metavar="NAME")
    opt(p, "--label", metavar="TYPE", help="what it is")
    opt(p, "--above", is_flag=True, help="it is part of the zone above it")
    opt(p, "--rule", metavar="TEXT", default="", help="the convention, in words")
    opt(p, "--same-as", metavar="NAME", help="the question this one repeats")
    opt(p, "--by", metavar="WHO", default="", help="with --same-as: model:NAME, or ed")
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "answer", run_answer, section="The editor's",
               help="the editor's word on one zone (--zone) or line (--line), the rest of the "
               "page left an agent's. With neither it lists the page's zones with their "
               "numbers; with nothing else said, the thing is right as it stands. A line is "
               "put right with `lines add`, `split`, `move`, `box` and `omit`, `--by ed`. "
               "Report by default")
    arg(p, "ref", metavar="PP-NNN")
    opt(p, "--zone", type=int, metavar="N", help="its number, or 0 for one nobody drew")
    opt(p, "--line", type=int, metavar="N", help="the line is right as it stands")
    opt(p, "--label", metavar="TYPE", help="what the zone is")
    opt(p, "--y0", type=int, metavar="PX", help="its top edge")
    opt(p, "--y1", type=int, metavar="PX", help="its bottom edge")
    opt(p, "--gone", is_flag=True, help="it is part of the zone above it")
    opt(p, "--notes", is_flag=True, help="the reviewer's notes are dealt with")
    opt(p, "--commit", is_flag=True, help="write it; report otherwise")

    p = action(g, "delete", run_delete, section="The store", help="un-key a page — remove its file from gt/zones/ and "
            "every mark that referred to it (split, rule and ink exemptions). The "
            "one thing the store could not express: `save_zones` refuses an empty "
            "save, so a page keyed in error could be corrected but not withdrawn. "
            "Keeps `.prev` and records the act in the journal")
    # **No `--all`, for safety**: this deletes authored work, and un-keying the whole
    # ground-truth store must not be one flag away.
    refs_arg(p)
    opt(p, "--commit", is_flag=True,
                   help="actually remove; preview otherwise")

    p = action(g, "paragraphs", run_paragraphs, section="The store", help="audit the paragraph-boundary rule, both "
            "directions. `false_negative` = a boundary gt asserts that the rule "
            "would not recover, which is a trustworthy recall figure; "
            "`false_positive` = the rule firing inside a zone, a worklist and NOT "
            "a precision figure, since each is either a keying slip or a false "
            "alarm and gt cannot arbitrate. The segmenter cannot do this check at "
            "all: two abutting MainZone-P rectangles rasterize to one target. "
            "Measurement — exit 0")
    refs_arg(p, all_="every keyed page")
    add_jobs(p)
    opt(p, "--itinerary", metavar="LST", default=None, help=ITIN_HELP)

    p = action(g, "indents", run_indents,
               help="the lines set in like a paragraph's first that open nothing, and the "
               "paragraphs that open flush, by where each line's box starts. Of pages in the "
               "text, and of those reviewed and not yet taken in")
    refs_arg(p, all_="every page zoned or reviewed")

    p = action(g, "opens", run_opens, section="The store", help="how each page's first "
            "prose line sits, measured off the raster — indented, flush to the "
            "measure, or no witness — beside what the keyed label of the same band "
            "says. The seam's ink witness, independent of the label. --commit writes "
            "it to data/opens.json, which `tei generate` reads. Exit 0")
    refs_arg(p, all_="every keyed page")
    add_jobs(p)
    opt(p, "--commit", is_flag=True,
        help="write the measurements to data/opens.json; report otherwise")



def _mod():
    from .. import zones as zmod
    from ..zones_config import load_config
    return zmod, load_config


def _itin(a, zmod):
    return (zmod.load_itinerary(a.itinerary, a.root)
            if getattr(a, "itinerary", None) else None)


def run_check(a) -> int:
    from ..paths import page_refs_under, verdict_path
    from ._common import verdict
    zmod, load_config = _mod()
    cfg, refs = load_config(a.root), page_refs(a)
    one_page_only(a, {"lines": "--lines"}, refs)

    def saved(r: str) -> bool:
        return zmod.has_zones(r, a.root) or zmod.is_exempt(r, a.root)
    if refs and not a.store and not a.lines:
        theirs = [r for r in refs if not saved(r)]
        refs = [r for r in refs if r not in theirs]
    elif a.all and not a.store:
        theirs = [r for r in page_refs_under(a.root)
                  if verdict_path(r, a.root).exists() and not saved(r)]
    else:
        theirs = []
    store = zmod.MZDIR if a.store == "mz" else zmod.ZONEDIR
    bad = []
    if refs:
        # **Named pages always ink-check, however many**: it is the only check that can
        # see a *missing* zone. `--ink` is for sweeps, where it costs ~0.20 s a page.
        reps = [(r, zmod.validate_page(r, a.root, cfg, ink=True, store=store))
                for r in refs]
        out_per_ref(a, reps)
        rows = [(r, zmod.page_zone_lines(r, a.root, cfg, store=store) if a.lines
                 else zmod.page_zones_table(r, a.root, store=store))
                for r in refs]
        if any(v for _, v in rows):
            out_per_ref(a, rows, "lines" if a.lines else "zones")
        bad = [r for r, rep in reps if rep["errors"]]
    elif not theirs or a.all:
        with progress("checking zones") as tick:
            summary, rows = zmod.validate_corpus(a.root, cfg, ink=a.ink,
                                                 refs=_itin(a, zmod), store=store,
                                                 jobs=a.jobs, tick=tick)
        out(a, summary)
        if rows:
            out(a, rows, "pages")
        bad = [r["ref"] for r in rows if r["errors"]] or ["?"] * bool(summary["errors"])
    if store == zmod.MZDIR:
        return 0
    if not theirs:
        return 1 if bad else 0
    failed = _reviews(a, theirs)
    return verdict(a, 1 if bad or failed else 0,
                   f"{len(failed)} of {len(theirs)} reviews fail: {', '.join(failed)}" if failed
                   else f"{len(theirs)} reviews sound" + (", and a saved page fails" if bad else ""))


def run_edit(a) -> int:
    from ..paths import scan_for
    zmod, _ = _mod()
    refs = page_refs(a) if a.ref or a.all or a.itinerary else []
    if gone := [r for r in refs if not scan_for(r, a.root).exists()]:
        raise ValueError(f"no scan of {', '.join(gone)}")
    # Refs *are* an itinerary, the same work-list an `.lst` supplies.
    itin, name = refs or _itin(a, zmod), a.itinerary or ""
    if not itin and not a.all:
        from ..zones_hand import to_do
        with progress("finding what is left") as tick:
            itin, name = to_do(a.root, tick)
        if not itin:
            print("nothing is asked and every page is yours: name a page to open it")
            return 0
        print(f"{len(itin)} pages: {name}")
    if getattr(a, "all", False):
        from ..paths import all_scans
        itin = all_scans(a.root)
    start = itin[0] if refs else None
    if not start and itin:
        # Resume: the first page on the list nobody has keyed, or its head once all are.
        # **`keyed`, not `has_zones`**: a leaf ruled `plate` holds no zone file, and the
        # file test would send every session back to the same plate.
        with progress("finding where to resume") as tick:
            splits = zmod.own_splits(a.root)
            start = next((r for r in ptrack(itin, tick)
                          if not zmod.keyed(r, a.root, splits)), itin[0])
    if not start:
        print("zones edit needs a page to start at: name one or more refs, or "
              "--itinerary to take one from, or --all for the whole book",
              file=sys.stderr)
        return 2
    from ..web import Sessions
    from ..web import serve as web

    session = {"start": start, "itinerary": itin,
               "itinerary_name": name}
    joined = web.handoff("zones", session, open_at=f"/?ref={start}", port=a.port,
                         root=a.root)
    if joined:
        import webbrowser

        print(f"zones {start} -> {joined}   (joined the running server)")
        webbrowser.open(joined)
        return 0

    banner = [f"zones {start} -> "
              f"{web.url_for('zones', f'/?ref={start}', port=a.port, root=a.root)}"
              "   (Done button on the page, or ctrl-c)"]
    if itin:
        with progress("counting the itinerary") as tick:
            splits = zmod.own_splits(a.root)
            done = sum(1 for r in ptrack(itin, tick)
                       if zmod.keyed(r, a.root, splits))
        banner.append(
            f"{name or 'itinerary'}: {len(itin)} pages, {done} keyed")
    banner.append(f"store -> {zmod.zone_dir(a.root)}")
    web.serve("zones", a.root, Sessions(root=a.root, by_editor={"zones": session}),
              banner=banner, open_at=f"/?ref={start}",
              ports={"zones": a.port} if a.port else None)
    return 0


def run_predict(a) -> int:
    zmod, _ = _mod()
    model = a.model or zmod.DEFAULT_MODEL
    named = page_refs(a)
    if len(named) == 1:
        # Naming a page overrides the exempt skip, but not the skip of a page already
        # predicted: its file's model sha is the only witness to which model spoke, so
        # overwriting it takes `--force`.
        ref = named[0]
        why = zmod.predict_skip(ref, a.root, force=a.force, single=True)
        if why:
            out(a, {"ref": ref, "predicted": 0, "skipped": why})
            return 1 if why == "no blotted raster" else 0
        net, sha = zmod.load_segmenter(model, a.root)
        fn = zmod.predict_dp if a.decode == "dp" else zmod.predict
        out(a, fn(ref, a.root, net=net, sha=sha, model_path=model,
                  device=a.device))
        return 0
    # Several named refs go through the sweep, so the model loads once; `named` carries the
    # same override of the exempt skip.
    with progress("segmenting") as tick:
        rep = zmod.predict_all(a.root, refs=named or _itin(a, zmod),
                               model_path=model, device=a.device,
                               decode=a.decode, force=a.force,
                               named=bool(named), tick=tick)
    failures = rep.pop("failures")
    out(a, rep)
    if failures:
        out(a, failures, "failures")
    # A page the model could not be shown is a gap in the run, as `assemble`'s missing_blot.
    return 1 if rep["skipped_no_blot"] or failures else 0


def run_propose(a) -> int:
    from .. import zones_rule
    from ..zones_config import ConfigError

    zmod, _ = _mod()
    refs = page_refs(a)
    if not refs:
        splits = zmod.load_splits(a.root)
        refs = sorted((r for r, s in splits.items() if s in zmod.TEXT_SPLITS),
                      key=zmod.parse_ref)
    try:
        with progress("proposing") as tick:
            rows, unzoned = zones_rule.propose_many(refs, a.root, commit=a.commit,
                                                    force=a.force, tick=tick)
    except ConfigError as e:
        raise click.UsageError(str(e)) from None
    out(a, rows, name="pages")
    if unzoned:
        out(a, unzoned, name="unzoned", heading=True)
    return 0


def run_heads(a) -> int:
    from .. import zones_heads
    from ..paths import all_refs
    from ..zones_config import ConfigError

    zmod, _ = _mod()
    refs = page_refs(a) or all_refs(a.root, zmod.MZDIR)
    try:
        with progress("finding the heads") as tick:
            rows = zones_heads.settle_many(refs, a.root, commit=a.commit, tick=tick)
    except ConfigError as e:
        raise click.UsageError(str(e)) from None
    out(a, {"pages": len(rows), "changed": sum(bool(r["now"]) for r in rows),
            "skipped": sum(bool(r["skipped"]) for r in rows)}, name="heads")
    out(a, [r for r in rows if r["now"] or r["skipped"]], name="pages", heading=True)
    return 0


def run_bands(a) -> int:
    from .. import zones_review as zr
    from ..zones_config import load_config

    cfg = load_config(a.root)
    heads, bands, unbanded, uncovered, unlined = [], [], [], [], []
    for ref in page_refs(a):
        try:
            b = zr.baseline(ref, a.root)
        except zr.Missing as e:
            raise click.UsageError(str(e)) from None
        # Ink no band covers: what the review pass must be shown, since no line index
        # can point at a line the machine never found.
        uncovered += [{"ref": b["ref"], "y0": o["y0"], "y1": o["y1"]}
                      for o in zr.loose(b["ref"], b["zones"], b["lines"], a.root, cfg)
                      if o["line"] is None]
        unlined += [{"ref": b["ref"], **u}
                    for u in zr.unlined(b["ref"], b["zones"], b["lines"], a.root)]
        heads.append({"ref": b["ref"], "file": b["file"],
                      "bands_sha256": b["bands_sha256"], "lines_sha256": b["lines_sha256"],
                      "bands": len(b["bands"]), "producer": b["producer"],
                      "version": b["version"],
                      "flags": "(predates flags)" if b["flags"] is None
                      else b["flags"] or "none"})
        bands += [{"ref": b["ref"], **r} for r in b["bands"]]
        unbanded += [{"ref": b["ref"], **r} for r in b["unbanded"]]
    out(a, heads, name="files")
    out(a, bands, name="bands", heading=True)
    if unbanded:
        out(a, unbanded, name="unbanded", heading=True)
    if uncovered:
        out(a, uncovered, name="uncovered", heading=True)
    if unlined:
        out(a, unlined, name="unlined", heading=True)
    out(a, zr.types_table(cfg), name="types", heading=True)
    return 0


def _reviews(a, refs: list[str]) -> list[str]:
    """Judge the agents' reviews of these pages; the pages that fail."""
    from .. import line_review
    from .. import zones_review as zr
    from ..zones_config import load_config

    cfg = load_config(a.root)
    with progress("judging") as tick:
        recs = [zr.issues(ref, a.root, cfg) for ref in ptrack(refs, tick)]
    pages, tables = [], {"errors": [], "inherited": [], "open": [], "unlined": [], "called_dirt": []}
    for rec in recs:
        v, got = rec["verdict"] or {}, rec["zones"]
        edits = [e for e in v.get("edits") or [] if isinstance(e, dict)]
        lines = sum(e.get("op") in line_review.FIELDS for e in edits)
        pages.append({"ref": rec["ref"], "zone_edits": len(edits) - lines, "line_edits": lines,
                      "notes": len(v.get("notes") or []), "errors": len(rec["errors"]),
                      "labels": " ".join(z["label"] for z in got) if got else ""})
        for k in ("errors", "inherited", "unlined", "called_dirt"):
            tables[k] += [{"ref": rec["ref"], **e} for e in rec[k]]
        tables["open"] += [{"ref": rec["ref"], "outside every band": zr.where(o)}
                           for o in rec["open"]]
    out(a, pages, name="reviews")
    for k, rows in tables.items():
        if rows:
            out(a, rows, name=k, heading=True)
    return sorted({e["ref"] for e in tables["errors"]})


def _candidates(a) -> list[str]:
    """`queue --all`: every page with an `mz/zones/` file. The editor's ruling
    (2026-11-15) is that a reviewer looks at every page, so a flag is a hint in the page's
    block and never selects."""
    zmod, _ = _mod()
    return sorted(zmod.zone_refs(a.root, zmod.MZDIR), key=zmod.parse_ref)


def run_queue(a) -> int:
    from ..dispatch import ZONING, Unready, queue_refs, zoning_build

    refs = page_refs(a)
    if not refs:
        # A refused page is left out of an --all batch rather than failing it:
        # the selection is the tool's, so the refusal is too. Named refs refuse.
        refs, left = [], []
        with progress("selecting") as tick:
            for r in ptrack(_candidates(a), tick):
                try:
                    zoning_build(r, a.root)
                    refs.append(r)
                except Unready as e:
                    left.append({"ref": r, "why": str(e)})
        if left:
            out(a, left, name="left_out", heading=True)
        if not refs:
            raise click.ClickException("nothing to queue: every page was refused")
    try:
        rec = queue_refs(refs, a.root, note=a.note, track=ZONING)
    except Unready as e:
        raise click.ClickException(str(e)) from None
    if getattr(a, "json", False):
        out(a, [rec])
        return 0
    click.echo(rec["prompt"])
    if rec["resynced"]:
        click.echo(f"\nthe reviewer's transcluded contract was out of date and has "
                   f"been rewritten from {', '.join(rec['resynced'])}. The agent "
                   "file is tracked; commit it.", err=True)
    n = len(rec["queued"])
    click.echo(f"\n{n} queued: {', '.join(rec['queued'])}. Send that prompt "
               f"unedited and identical to each of {-(-n // 8)} reviewers, "
               "staggering the first launch about ten seconds.", err=True)
    return 0


def run_claim(a) -> int:
    from ..dispatch import ZONING, claim
    rec = claim(a.root, ZONING)
    if rec is None:
        click.echo("nothing left to claim — the queue is empty or every ref on it "
                   "is taken. Stop and say so; do not pick a page yourself.",
                   err=True)
        return 1
    if getattr(a, "json", False):
        out(a, [rec])
    else:
        click.echo(rec["page_block"])
    return 0


def run_accept(a) -> int:
    from .. import zones_accept as Z
    from ..zones_config import load_config
    from ._common import verdict

    refs, cfg = page_refs(a) or Z.candidates(a.root), load_config(a.root)
    if a.commit and not a.by:
        raise click.UsageError("--commit whose reviews? --by model:NAME")
    rows, held = [], []
    with progress("checking") as tick:
        for r in ptrack(refs, tick):
            try:
                rows.append(Z.accept(r, a.root, cfg=cfg))
            except (ValueError, OSError) as e:
                held.append({"ref": r, "why": str(e)})
                continue
            if not a.commit:
                changed = rows[-1]["zone_edits"] or rows[-1]["line_edits"]
                rows[-1]["look"] = str(Z.picture(r, a.root)) if changed else ""
    if a.commit and (not held or a.all):
        with progress("accepting") as tick:
            for row in ptrack(rows, tick):
                Z.accept(row["ref"], a.root, a.by, cfg, commit=True)
    if rows:
        out(a, rows, "pages")
    if held:
        out(a, held, "held", heading=True)
        return verdict(a, 1, f"{len(held)} of {len(refs)} pages held")
    return verdict(a, 0, f"{len(rows)} pages " + ("accepted" if a.commit else
                   "ready; look at each changed one, then --commit --by model:NAME"))


def run_twice(a) -> int:
    from .. import zones_twice as T
    from ..dispatch import ZONING, Unready, queue_refs
    held = ({r["ref"]: r for r in T.take(a.root)} if a.commit else
            {r: {"state": "being reviewed", "why": ""} for r in T.laid(a.root)})
    rows = [{"ref": r, "state": "reviewed twice" if T.second_path(r, a.root).exists()
             else held.get(r, {}).get("state", "to be reviewed"),
             "why": held.get(r, {}).get("why", "")} for r in T.drawn(a.root)]
    out(a, T.measure(a.root))
    out(a, rows, "pages", heading=True)
    todo = [r["ref"] for r in rows if r["state"] == "to be reviewed"]
    if not a.commit or not todo or any(r["state"] == "being reviewed" for r in rows):
        return 0
    copy = T.lay(todo, a.root)
    try:
        prompt = queue_refs(todo, copy, track=ZONING)["prompt"]
    except Unready as e:
        raise click.ClickException(str(e)) from None
    click.echo(prompt)
    click.echo(f"\n{len(todo)} pages laid out in {copy}. Send the prompt above, unedited, to "
               f"{-(-len(todo) // 8)} reviewers, and run this again when they are done.",
               err=True)
    return 0


def run_doubts(a) -> int:
    from ..parallel import pmap
    from ..zones_accept import asked, candidates
    from ..zones_config import load_config
    refs, cfg = page_refs(a) or candidates(a.root), load_config(a.root)
    with progress("reading the pages") as tick:
        rows = [q for qs in pmap(lambda r: asked(r, a.root, cfg), refs, a.jobs, tick)
                for q in qs]
    if a.all:
        from ..zone_questions import listed
        out(a, listed(a.root, cfg), name="of the whole book", heading=True)
    out(a, rows, name="asked", heading=True)
    return 0


def run_settle(a) -> int:
    from .. import zone_questions as Q
    if a.same_as:
        if a.label or a.above or a.rule:
            raise click.UsageError("--same-as answers nothing: settle the one it repeats")
        out(a, [Q.join(a.name, a.same_as, a.root, a.by, a.commit)], "joined")
        return 0
    with progress("the places") as tick:
        rec = Q.settle(a.name, a.root, a.label, a.above, a.rule, a.commit, tick)
    out(a, {k: v for k, v in rec.items() if k != "places"} | {"commit": a.commit})
    out(a, rec["places"], "places", heading=True)
    return 0


def run_answer(a) -> int:
    from ..zones_accept import answer, items
    if sum((a.zone is not None, a.line is not None, a.notes)) > 1:
        raise click.UsageError("say one thing: --zone, --line or --notes")
    if a.zone is None and (a.label or a.y0 is not None or a.y1 is not None or a.gone):
        raise click.UsageError("--label, --y0, --y1 and --gone say what --zone is")
    if a.zone is None and a.line is None and not a.notes:
        if a.commit:
            raise click.UsageError("--commit what? Say --zone, --line or --notes")
        out(a, items(a.ref, a.root), "zones")
        return 0
    out(a, [answer(a.ref, a.root, a.zone, a.line, a.label, a.y0, a.y1, a.gone, a.notes,
                   a.commit)], "answer")
    return 0


def run_reconcile(a) -> int:
    from ..dispatch import ZONING, reconcile
    rows = reconcile(page_refs(a), a.root, ZONING)
    out(a, rows, name="refs")
    missing = [r["ref"] for r in rows if r["state"] != ZONING.done]
    if missing:
        click.echo(f"{len(missing)} of {len(rows)} came back with no verdict: "
                   f"{', '.join(missing)}. `zones check` judges the rest.", err=True)
        return 1
    return 0


def run_score(a) -> int:
    zmod, _ = _mod()
    # The bar must close before anything is printed: a table written into a live transient
    # bar strands the frame.
    with progress("scoring") as tick:
        rep = zmod.score(a.root, model_path=a.model, decode=a.decode,
                         device=a.device, tick=tick, jobs=a.jobs,
                         unreviewed=a.unreviewed)
    conf = rep.pop("confusion")
    scored = rep.pop("scored_refs")
    out(a, rep)
    out(a, conf)
    # **What each split is made of, beside what the model scored on it.** Over held-out
    # pages keyed from the model's own segmentation, recall measures how well the model
    # agrees with itself, and the number cannot say so.
    with progress("measuring departure") as tick:
        dep = zmod.departures(scored, a.root, tick=tick)
    out(a, zmod.departure_composition(dep), "independence")
    # A consistent relabelling has a different remedy from a weak model.
    p = rep["permutation"]
    if p["bijective"] and not p["is_identity"] and p["holds_out"] >= 90:
        print(f"\nRELABELLING, not a weak model: a 1-1 map derived on the "
              f"training pages predicts {p['holds_out']}% of the held-out zones. "
              f"The geometry was learned; the names on the output channels are "
              f"wrong. `harness train remap zones --commit` renames them.",
              file=sys.stderr)
    return 0


def run_assemble(a) -> int:
    zmod, _ = _mod()
    from ._train import shares
    with progress("assembling") as tick:
        rep = zmod.assemble(a.root, scratch=a.scratch, tick=tick, also=shares(a.also),
                            unreviewed=a.unreviewed)
    out(a, rep)
    return 1 if rep["missing_blot"] else 0


def run_install(a) -> int:
    zmod, load_config = _mod()
    with progress("scoring") as tick:
        rep = zmod.install_model(a.checkpoint, a.root, name=a.name,
                                 cfg=load_config(a.root), commit=a.commit,
                                 device=a.device, tick=tick, jobs=a.jobs,
                                 unreviewed=a.unreviewed)
    out(a, rep)
    return 0


def run_remap(a) -> int:
    zmod, _ = _mod()
    with progress("scoring") as tick:
        rep = zmod.remap_model(a.root, a.model or zmod.DEFAULT_MODEL, commit=a.commit,
                               unreviewed=a.unreviewed, device=a.device, tick=tick,
                               jobs=a.jobs)
    ch = rep.pop("channels")
    out(a, rep)
    out(a, ch)
    return 0


def run_remark_eval(a) -> int:
    zmod, _ = _mod()
    with progress("measuring independence") as tick:
        rep = zmod.remark_eval(a.root, a.fraction, commit=a.commit, tick=tick)
    out(a, rep)
    return 0


def run_delete(a) -> int:
    zmod, _ = _mod()
    with progress("deleting") as tick:
        rows = [(r, zmod.delete_zones(r, a.root, commit=a.commit))
                for r in ptrack(page_refs(a), tick)]
    out_per_ref(a, rows)
    return 0


def run_paragraphs(a) -> int:
    zmod, load_config = _mod()
    scope = page_refs(a) or _itin(a, zmod)
    with progress("auditing paragraphs") as tick:
        summary, rows = zmod.paragraph_audit(a.root, load_config(a.root),
                                             refs=scope, jobs=a.jobs, tick=tick)
    out(a, summary)
    if rows:
        out(a, rows, "boundaries")
    from ..issue_rounds import pages
    from ..shortfalls import set_in
    named = page_refs(a)
    with progress("lines set in") as tick:
        run_on = set_in(a.root, [r for r in pages(a.root) if not named or r in named], tick)
    out(a, run_on, "set_in")
    return 0


def run_indents(a) -> int:
    from ..paths import all_refs, verdict_path
    from ..readings import zone_refs
    from ..zones_indents import over
    refs = page_refs(a) or sorted({*zone_refs(a.root), *(
        r for r in all_refs(a.root, "mz/zones") if verdict_path(r, a.root).exists())})
    with progress("measuring the lines") as tick:
        rows = over(refs, a.root, tick)
    out(a, {"pages": len(refs), "flagged": len({r["ref"] for r in rows}), "lines": len(rows)},
        name="indents")
    if rows:
        out(a, rows, name="lines", heading=True)
    return 0


def run_opens(a) -> int:
    zmod, load_config = _mod()
    from ..parallel import pmap
    from ..readings import zone_refs, zone_source
    refs = page_refs(a) or zone_refs(a.root)
    cfg = load_config(a.root)
    with progress("measuring openings") as tick:
        rows = [r for r in pmap(lambda r: zmod.page_opens(
                                    r, a.root, cfg, store=zone_source(r, a.root)[0]), refs,
                                a.jobs, tick) if r is not None]
    for r in rows:
        r["agree"] = (None if r["opens"] == "no witness" or r["label_says"] is None
                      else r["opens"] == r["label_says"])
    out(a, {"pages": len(rows),
            "agree": sum(r["agree"] is True for r in rows),
            "disagree": sum(r["agree"] is False for r in rows),
            "no_witness": sum(r["opens"] == "no witness" for r in rows),
            "welded": sum(r["welded"] for r in rows)})
    # Rows only where there is something to read: a disagreement or a weld.
    shown = [r for r in rows if r["agree"] is False or r["welded"]]
    if shown:
        out(a, shown, "findings")
    if a.commit:
        path = zmod.write_opens(rows, a.root, cfg, replace=not page_refs(a))
        out(a, {"wrote": str(path), "pages": len(rows)}, "receipt")
    return 0


