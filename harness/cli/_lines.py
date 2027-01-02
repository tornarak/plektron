"""`harness lines` — finding a page's printed lines, looking at them, repairing them.

A line is a box, a number and a rough reading (`mz/ocr/`), and every later answer about
the page names it by that number. Correcting its *text* is `harness reading`'s.

`--store gt|mz` names the store a verb reads, `mz` where it is left out
(`DEFAULT_STORE_NAME`). A closed set and never a free path, which is how a check ends up
compared against its own input.

The repairs (`add`, `split`, `move`, `box`, `omit`) write under `--commit`, in the name
`--by` gives: into the text's own file on a page in the text, else as a row over the
machine's lines (`fixes`).
"""
from __future__ import annotations

import sys
from pathlib import Path

import click

from ..calls import log_call
from ..layout import stem_for
from ..lines import (
    NUMBER_FONT,
    NUMBER_GUTTER,
    alto_for_lines,
    line_gaps,
    page_lines,
    write_blot,
    write_line_crops,
    write_numbered_page,
    zone_brackets,
)
from ..parallel import ptrack
from ..paths import (
    all_refs,
    crops_dir,
    ensure_page_link,
    numbered_path,
)
from ..recognize import DEFAULT_REC_MODEL, DEFAULT_SEG_MODEL
from ..refs import norm_ref
from ..render import progress
from ..reread import KINDS as REREAD_KINDS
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
from ._zones import DEVICE_HELP

STORE_HELP = ("which store to read: 'gt' is what a human has been through, 'mz' "
              "what the recognizer read")
STORES = {"gt": "gt/ocr", "mz": "mz/ocr"}
# **The default follows the lifecycle, not the census.** These verbs are used while a page
# has *only* a machine reading, and `accept` takes `mz/ocr/`
# as its skeleton. `--store gt` points one at ratified text, for a revision or for
# crops off ground truth. That a finished corpus is all in `gt/` is no reason to change it.
DEFAULT_STORE_NAME = "mz"
OUT_HELP =("write the images somewhere other than the page's own review/PP-NNN/ "
            "subdirectory — for a one-off comparison, not for the pass, whose "
            "files the other actions expect to find in the default place")


def _store(p):
    """`--store gt|mz`, resolved to a directory through `_store_dir`."""
    opt(p, "--store", type=click.Choice(tuple(STORES)), default=DEFAULT_STORE_NAME,
        help=STORE_HELP + f" [default: {DEFAULT_STORE_NAME}]")
    return p


def _store_dir(a) -> str:
    return STORES[getattr(a, "store", None) or DEFAULT_STORE_NAME]


def register(cli):
    g = group(cli, "lines", "the printed lines of a page: find them and make a rough "
              "reading, look at them, and repair what was missed or misjoined",
              sections=("Finding", "Looking", "Repairing"))

    def adder(section):
        return lambda name, **kw: action(
            g, name, globals()[f"run_{name}"], section=section, **kw)

    add = adder("Finding")
    p = add("predict", help="raster to text in one pass — baseline segmentation "
            "and recognition over scans/w-figs-blotted/, written to mz/ocr/ as "
            "bare lines. Reads no zones. Never gt/ocr/. --all sweeps every text "
            "page and resumes where it stopped")
    refs_arg(p, all_="every page not ruled a leaf",
             extra=", and several go through one process — both models load once, "
                   "which is most of the cost")
    opt(p, "--force", is_flag=True,
                   help="re-run over pages already in mz/ocr/ — the file records "
                        "both models' sha256, which is the store's only witness "
                        "to what produced it, so a rerun replaces that record")
    opt(p, "--itinerary", metavar="LST",
                   help="recognize over a work-list rather than the whole store")
    opt(p, "--seg-model", default=DEFAULT_SEG_MODEL,
                   help=f"the baseline segmentation model [{DEFAULT_SEG_MODEL}]")
    opt(p, "--rec-model", default=DEFAULT_REC_MODEL,
                   help=f"the recognition model [{DEFAULT_REC_MODEL}]. Stock "
                        "CATMuS reads ~91%% of the ASCII and 0%% of the "
                        "transcription inventory — a witness to geometry and to "
                        "English, and to nothing else")
    opt(p, "--device", default="auto", help="torch device [auto]")
    # Processes here, where the other `--jobs` are threads: the cost is CPU-side
    # vectorization inside kraken. The default is capped by free VRAM as well as by cores,
    # since each worker holds ~1.4 GB of CUDA context.
    add_jobs(p, processes=True)

    p = add("import", help="the source PDF's own text layer into mz/ocr/, as "
            "ALTO shaped like predict's — for a text whose PDFs carry a usable "
            "OCR layer. Rows rebuilt from the layer's fragments by rule; boxes in "
            "master pixels. Never gt/ocr/")
    refs_arg(p, all_="every page in scans/ not ruled exempt")
    opt(p, "--force", is_flag=True,
        help="re-import over a page already in mz/ocr/, whatever produced it")

    p = add("pair", help="pair each master page with its page in a witness copy, "
            "by the two text layers' words, never by index. A page matching two "
            "equally is named, never chosen: rule it in the witness's `map` in "
            "project.json")
    refs_arg(p, all_="every scan of the text")
    opt(p, "--witness", "wid", metavar="ID", required=True,
        help="the witness's id in project.json")
    opt(p, "--commit", is_flag=True,
        help="write the pairing to data/witness-ID.json — bare form only reports")

    add = adder("Looking")
    p = _store(refs_arg(add("list", help="per-line records for a page — line id, "
              "geometry and text, in reading order with empties kept. `index` is "
              "an identity, not a position: it stays what ALTO document order "
              "assigned, so labels are not consecutive in a banded listing"),
              all_="every page the store read holds"))
    opt(p, "--full", is_flag=True,
                   help="include baseline and polygon points, which are long "
                        "enough to make the table unreadable by default")

    _store(refs_arg(add("text", help="the page as plain text, one keyed line per "
           "line, in reading order with the empties dropped. The dump `lines list` "
           "was being run through jq for: the same reading, with the geometry and "
           "the identities taken off"),
           all_="every page the store read holds",
           extra=", and several print under a `# PP-NNN` heading each"))

    p = _store(refs_arg(add("numbered", help="the whole page with each line's index "
              "drawn in a left gutter, into review/PP-NNN/numbered.png — the "
              "reading pass's first image, and its only one on a page that raises "
              "no doubt. A third of what the page's contact sheets cost to read")))
    opt(p, "--gutter", type=int, default=NUMBER_GUTTER,
                   help=f"px added left of the page for the labels (default "
                        f"{NUMBER_GUTTER}) — added, not overlaid, so a label never "
                        "covers the marginal material a crop's padding recovers")
    opt(p, "--font", "font_size", type=int, default=NUMBER_FONT,
                   help=f"label px in the written image (default {NUMBER_FONT}); a "
                        "full page is delivered at roughly 0.64x whatever is sent, "
                        "so this is about 1.5x the size you want to read")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output file (default review/PP-NNN/numbered.png)")
    opt(p, "--zones", type=click.Choice(("gt", "mz")), default=None,
        help="also bracket each zone of this store in a right-hand gutter, "
             "labelled with its number and its type's editor key, as `zones "
             "bands` numbers them. --store still names the line store")

    # **No `--all` on the image writers, deliberately**: crops and sheets are expensive, and
    # a reading pass wants them for the page it is on. `--out` is why they need
    # `one_page_only`: a second ref would overwrite the first page's files.
    p = _store(refs_arg(add("crops", help="one PNG per line, into review/PP-NNN/crops/")))
    opt(p, "--out", type=click.Path(path_type=Path), default=None, help=OUT_HELP)

    p = _store(refs_arg(add("blot", help="write the page to scans/w-blotted/ with every "
              "line box and figure zone painted out, so whatever remains is "
              "uncovered by construction. The visual counterpart to `gaps`, and "
              "a check on it: nothing is thresholded here, only covered. Not to "
              "be confused with `views build w-figs-blotted`, which paints figures white for the "
              "segmenter to train on"),
              all_="every page the store read holds"))
    opt(p, "--force", is_flag=True,
                   help="repaint pages whose blot is already newer than their "
                        "ALTO. Only --all skips those; naming a page means it")
    opt(p, "--out", type=click.Path(path_type=Path), default=None,
                   help="output directory (default scans/w-blotted/ — a "
                        "corpus-level destination, unlike the other image "
                        "actions, because the blotted page is not review material)")
    opt(p, "--exemptions/--no-exemptions", default=True,
                   help="paint the bands a human ruled as well as the lines and "
                        "figures, both layers, so a finished page blots to a "
                        "near-blank leaf — the standard the recognition stage "
                        "exists to reach. --no-exemptions keeps the bare page, "
                        "which answers independently of anybody's judgement")
    add_jobs(p)

    add = adder("Repairing")
    # Before the text the row is `gt/lines/`'s or `llm/lines/`'s, and in it the text's own.
    commit = lambda p: opt(p, "--commit", is_flag=True,
                           help="write it, and the review files it moves; report otherwise")
    whose = lambda p: opt(p, "--by", required=True, metavar="WHO",
                          help="whose fix it is: `model:NAME`, or `ed` for the editor's own. "
                               "An agent's never touches what the editor has checked")
    back = lambda p, what: opt(p, "--withdraw", is_flag=True,
                               help=f"take back the last {what} of LINE, on a page in no "
                                    "text yet")
    p = _store(refs_arg(add("gaps", help="bands of ink on the raster that no TextLine "
              "covers — the dropped-line detector. The segmentation this corpus "
              "was built from drops whole printed lines and nothing else "
              "notices, because the text that IS there is correct. Measured off "
              "the page, so the geometry a repair needs comes with the report. "
              "Expect running heads and folios among the hits: a band is a place "
              "to look, not a verdict"),
              all_="every page the store read holds — the corpus dropped-line "
                   "sweep, at a raster read per page"))
    add_jobs(p)

    p = refs_arg(add("strokes", help="lines whose scan shows more dashes, or more stress "
                     "marks over letters, than their text has: what every reader leaves out "
                     "unseen. Found by shape, so a line is a place to look, not a verdict"),
                 all_="every page with text")
    add_jobs(p)

    p = refs_arg(add("reread", help="the text's own lines read again by the recognizer "
                     "trained on it, and each word it reads otherwise. A place to look, not "
                     "a verdict. What a reader misses comes first: native words, stress, "
                     "dashes, stops"),
                 all_="every page with text")
    opt(p, "--kind", type=click.Choice(REREAD_KINDS), default=None,
        help="only this kind [every one]")
    opt(p, "--rec-model", default=None, metavar="PATH",
        help="recognition model [the book's own models/text-rec/, else the workspace's]")
    opt(p, "--device", default="auto", help=DEVICE_HELP)
    add_jobs(p)

    p = add("split", help="part one line the segmenter ran across a gutter: "
            "the left part keeps the line's identity, its box cut at --at; the right "
            "part becomes a line of its own. In the text its words divide at --before, "
            "and nothing is retyped; before that both parts start empty. The cut must "
            "fall on bare paper. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "index", type=int, metavar="LINE")
    opt(p, "--at", type=int, metavar="X",
        help="the x of the cut, in the gutter, in the line's own coordinates")
    opt(p, "--before", metavar="TEXT",
        help="on a page in the text, where its words divide: the right part starts here. "
             "Must occur once in the line, and not at its start")
    back(p, "split")
    whose(p)
    commit(p)

    p = add("move", help="set one line straight before or after another, where the page is "
            "read in another order than its lines were found in. In the text the review "
            "files' keys move with their lines. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "index", type=int, metavar="LINE")
    opt(p, "--before", type=int, metavar="LINE",
        help="the line it goes straight before")
    opt(p, "--after", type=int, metavar="LINE",
        help="the line it goes straight after")
    opt(p, "--note", metavar="TEXT", help="why the page reads it there")
    back(p, "move")
    whose(p)
    commit(p)

    p = add("box", help="move edges of one line's box onto its ink: each "
            "of --x0 --x1 --y0 --y1 given replaces that edge, the rest stay. "
            "Refused where the box's centre would change zone or an edge would "
            "cut a letter. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    arg(p, "index", type=int, metavar="LINE")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, metavar="PX",
            help=f"the box's {what} edge, in raster coordinates [kept]")
    opt(p, "--note", metavar="TEXT", help="what the box missed")
    back(p, "box")
    whose(p)
    commit(p)

    p = add("add", help="give a printed line the segmenter missed a box of its own, "
            "off the box `gaps` prints. Every store then holds the line, empty: "
            "its text is read like any other's. Refused outside every zone (the zoning is "
            "what is short) and over a line that is there. "
            "Report by default")
    arg(p, "ref", metavar="PP-NNN")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, required=True, metavar="PX",
            help=f"the line's {what} edge, in raster coordinates")
    opt(p, "--withdraw", is_flag=True, help="take back the added line whose box this is, if it is not keyed yet")
    whose(p)
    commit(p)

    p = add("omit", help="say why a patch of ink has no line of its own, in "
            "_ink_exempt.json beside the fixes, so `gaps` stops asking: not type, already keyed "
            "in another line, or a column deliberately left out — the Chukchi column of a "
            "parallel text — where `tei generate` sets a gap. That last is refused while "
            "a keyed line stands in the column. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    for edge, what in (("x0", "left"), ("x1", "right"), ("y0", "top"),
                       ("y1", "bottom")):
        opt(p, f"--{edge}", type=int, required=True, metavar="PX",
            help=f"the patch's {what} edge, in raster coordinates")
    opt(p, "--kind", type=click.Choice(("column", "ink", "keyed")), required=True,
        help="`column` type left untranscribed, `ink` no type at all, `keyed` type that "
             "the line --in already holds")
    opt(p, "--in", "in_line", type=int, default=None, metavar="LINE",
        help="with --kind keyed, the line that holds it")
    opt(p, "--note", required=True, metavar="TEXT",
        help="what stands there and who ruled it out")
    opt(p, "--withdraw", is_flag=True, help="remove the ruling whose box this is")
    opt(p, "--commit", is_flag=True,
        help="write _ink_exempt.json; report otherwise")
    whose(p)


def run_import(a) -> int:
    """No model loads, so one loop serves a page and a sweep alike."""
    from ..paths import all_scans
    from ..textlayer import TextLayerError, import_page
    from ..zones import is_exempt

    named = page_refs(a)
    refs = named or all_scans(a.root)
    pages, skips, refused = [], [], []
    with progress("importing") as tick:
        for i, ref in enumerate(refs, 1):
            if tick:
                tick(ref, i, len(refs))
            if not named and is_exempt(ref, a.root):
                skips.append({"ref": ref, "why": "ruled not a text page"})
                continue
            try:
                rec = import_page(ref, a.root, force=a.force)
            except (TextLayerError, OSError) as e:
                refused.append({"ref": ref, "why": str(e)})
                continue
            if "skipped" in rec:
                skips.append({"ref": ref, "why": rec["skipped"]})
            else:
                pages.append(rec)
    out(a, {"imported": len(pages), "skipped": len(skips), "refused": len(refused),
             "lines": sum(p["lines"] for p in pages)})
    if pages:
        out(a, pages, "pages")
    if skips:
        out(a, skips, "skips")
    if refused:
        out(a, refused, "refused")
    return 1 if refused else 0


def run_remark_eval(a) -> int:
    from ..recognize import remark_eval
    out(a, remark_eval(a.root, a.fraction, commit=a.commit))
    return 0


def run_assemble(a) -> int:
    from ..recognize import assemble
    from ._train import shares
    with progress("assembling") as tick:
        rep = assemble(a.root, scratch=a.scratch, batch=a.batch,
                       right_lines=a.right_lines, epochs=a.epochs, tick=tick,
                       also=shares(a.also), unreviewed=a.unreviewed,
                       no_gloss=tuple(a.no_gloss or ()))
    cmds = rep.pop("commands")
    out(a, rep)
    # Printed apart from the row so the block can be copied whole. Reported, never run: see
    # the action's help.
    out(a, [{"step": i, "command": c} for i, c in enumerate(cmds, 1)],
        "run these yourself")
    return 1 if rep["missing_blot"] else 0


def _store_refs(a) -> list[str]:
    """The pages this invocation works on: the ones named, or under `--all` every page the
    `--store` store holds."""
    return page_refs(a) or all_refs(a.root, _store_dir(a))


def run_list(a) -> int:
    from ..lines import annexed_bands

    def one(r: str) -> list[dict]:
        recs = page_lines(alto_for_lines(r, a.root, _store_dir(a)), a.root, ref=r)
        # `annexed` counts the ruled bands naming this index. Non-zero means a human has
        # ruled the printed line wider than its box; a crop's padding carries the rest.
        annexed = annexed_bands(r, a.root)
        for rec in recs:
            rec["annexed"] = len(annexed.get(int(rec["index"]), []))
        if not a.full:
            # Dropped from every record, never some: a ragged key set collapses the table
            # to the verbose nested form (see emit.py).
            drop = ("baseline", "points", *(() if any(r["fixed"] for r in recs) else ("fixed",)))
            recs = [{k: v for k, v in rec.items() if k not in drop} for rec in recs]
        # The text last: with a column after it, the table's comma reads as the line's own.
        return [{**{k: v for k, v in rec.items() if k != "text"}, "text": rec["text"]}
                for rec in recs]

    with progress("reading lines") as tick:
        pairs = [(r, one(r)) for r in ptrack(_store_refs(a), tick)]
    out_per_ref(a, pairs)
    return 0


def _keyed_lines(a, ref: str) -> list[dict]:
    """One page's non-empty lines, in reading order. `lines list` keeps the empties: a box
    with nothing keyed in it is a fact about the segmentation."""
    recs = page_lines(alto_for_lines(ref, a.root, _store_dir(a)), a.root, ref=ref)
    return [rec for rec in recs if (rec.get("text") or "").strip()]


def run_text(a) -> int:
    from ..emit import emit_lines

    refs = _store_refs(a)
    with progress("reading text") as tick:
        pages = [(r, [rec["text"] for rec in _keyed_lines(a, r)])
                 for r in ptrack(refs, tick)]
    if getattr(a, "json", False):
        out(a, [{"ref": r, "lines": lines} for r, lines in pages])
        return 0
    # Plain lines, not a table: this is a pipe target. One page prints with no heading.
    for r, lines in pages:
        if len(pages) > 1:
            print(f"# {r}")
        print(emit_lines(lines))
    return 0


def _page_link(a, ref: str | None = None) -> None:
    """Link the page's own raster into its working directory. A convenience, which
    `paths.clean` leaves; nothing is linked under `--out`.

    Pass `ref` wherever `a.ref` is a list."""
    if not getattr(a, "out", None):
        ensure_page_link(ref or a.ref, a.root)


def run_crops(a) -> int:
    refs = page_refs(a)
    one_page_only(a, {"out": "--out"}, refs)
    pairs = []
    with progress("cropping") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            pairs.append((r, write_line_crops(
                r, a.out or crops_dir(r, a.root), a.root, _store_dir(a))))
            log_call(r, "crops", a.root, images=len(pairs[-1][1]))
    out_per_ref(a, pairs)
    return 0


def run_blot(a) -> int:
    refs = _store_refs(a)
    one_page_only(a, {"out": "--out"}, refs)
    from ..parallel import pmap

    dest = a.out or (a.root / "scans" / "w-blotted")

    # **Named pages are always repainted; only a sweep skips**, where the blot is newer than
    # the ALTO whose boxes it paints. `views build w-figs-blotted` skips nothing: see `zones.blot_all` for
    # what an mtime test there can and cannot see.
    def _stale(r: str) -> bool:
        if not (getattr(a, "all", False) and not a.force):
            return True
        src = alto_for_lines(r, a.root, _store_dir(a))
        painted = dest / f"{stem_for(r, a.root)}.png"
        return not (painted.exists() and src.exists()
                    and painted.stat().st_mtime >= src.stat().st_mtime)

    todo = [r for r in refs if _stale(r)]
    skipped = [r for r in refs if r not in set(todo)]
    with progress("blotting") as tick:
        done = pmap(lambda r: write_blot(r, dest, a.root, _store_dir(a),
                                         exemptions=a.exemptions),
                    todo, a.jobs, tick)
    out_per_ref(a, list(zip(todo, done, strict=True)))
    if skipped:
        out(a, {"skipped_fresh": len(skipped), "refs": " ".join(skipped)},
            "skipped_fresh")
    return 0


def run_predict(a) -> int:
    """One page, or a resumable sweep. The import stays in here: it pulls in torch, which
    would slow the whole group."""
    from ..recognize import NO_BLOT, predict, predict_all, predict_skip
    from ..zones import load_itinerary

    named = page_refs(a)
    if len(named) == 1:
        # A named ref is `single`: it overrides the exempt skip, but not an existing file,
        # which takes `--force`.
        ref = named[0]
        why = predict_skip(ref, a.root, a.force, single=True)
        if why:
            print(f"{ref}: {why}", file=sys.stderr)
            return 1 if why == NO_BLOT else 0
        out(a, predict(ref, a.root, seg_model=a.seg_model,
                       rec_model=a.rec_model, device=a.device))
        return 0

    # Several named refs go through the sweep, so both models load once. `named=` carries
    # the single-page override with them.
    refs = named or (load_itinerary(a.itinerary, a.root) if a.itinerary else None)
    with progress("recognizing") as tick:
        rep = predict_all(a.root, refs, a.seg_model, a.rec_model, a.device,
                          a.force, named=bool(named), jobs=a.jobs, tick=tick)
    pages, skips, failures = rep.pop("pages"), rep.pop("skips"), rep.pop("failures")
    out(a, rep)
    # Separate tables, since their key sets differ (see emit.py).
    if pages:
        out(a, pages, "pages")
    if skips:
        out(a, skips, "skips")
    if failures:
        out(a, failures, "failures")
    # A page nobody could show the model is a gap in the run, as `zones predict` counts
    # it; one already read, or ruled no text page, is not.
    return 1 if failures or any(s["why"] == NO_BLOT for s in skips) else 0


def run_gaps(a) -> int:
    from .. import fixes
    from ..parallel import pmap
    refs = _store_refs(a)
    with progress("measuring ink") as tick:
        done = pmap(lambda r: line_gaps(r, a.root, _store_dir(a)), refs, a.jobs,
                    tick)
    out_per_ref(a, list(zip(refs, done, strict=True)))
    # A corrected band is covered by its box and drops out of the table, so the corrections
    # are listed apart: otherwise a worked page looks like one nobody has opened. Each with
    # its zone and box, since a bare count sends a reader hunting for it by zoom.
    from ..lines import _band_zone
    from ..readings import zone_source
    from ..zones import read_zones
    rows, gone = [], []
    with progress("reading corrections") as tick:
        for r in ptrack(refs, tick):
            zs = read_zones(r, a.root, store=zone_source(r, a.root)[0])
            for c in fixes.load(r, a.root):
                x0, y0, x1, y1 = c["box" if c["op"] == "add" else "line"]
                box = {"hpos": x0, "vpos": y0, "width": x1 - x0, "height": y1 - y0}
                rows.append({"ref": r, "op": c["op"], "zone": _band_zone(box, zs) or "-",
                             "vpos": box["vpos"], "hpos": box["hpos"],
                             "width": box["width"], "height": box["height"], "by": c["by"]})
            gone += [{"ref": r, "op": c["op"], "by": c["by"],
                      "box": " ".join(str(v) for v in c.get("line") or c["box"]),
                      "note": c.get("note", "")} for c in fixes.unfit(r, a.root)]
    if rows:
        out(a, {"pages_corrected": len({x["ref"] for x in rows}),
                "corrections": len(rows), "corrected": rows}, "pages_corrected")
    # Fixes to lines the machine has since found otherwise: on the page they are nowhere.
    if gone:
        out(a, {"unfit": gone}, "unfit")
    # A `covered` ruling names a line index, so the store can falsify it; "not type" rests on
    # the paper alone and cannot be checked here. Reported, never gated: `gaps` is
    # measurement (VERBS.md, Conventions).
    from ..lines import covered_faults
    with progress("checking covered rulings") as tick:
        faults = [f for r in ptrack(refs, tick)
                  for f in covered_faults(r, a.root, _store_dir(a))]
    if faults:
        out(a, {"covered_faults": faults}, "covered_faults")
    return 0


def _strokes(pages: list[tuple[str, Path]]) -> list[dict]:
    from ..strokes import missing
    return [missing(ref, root) for ref, root in pages]


def run_strokes(a) -> int:
    from ..parallel import pchunks
    from ..readings import text_refs
    refs = [(r, Path(a.root)) for r in page_refs(a) or text_refs(a.root)]
    with progress("measuring ink") as tick:
        done = [d for part in pchunks(_strokes, [refs[i:i + 8] for i in range(0, len(refs), 8)],
                                      a.jobs, tick=tick and (lambda c, *n: tick(c[-1][0], *n)))
                for d in part]
    out(a, [r for d in done for r in d["rows"]])
    # How well it sees this book's print, off the strokes the text does have.
    for m in dict.fromkeys(m for d in done for m in d["seen"]):
        has, got = (sum(d["seen"][m][i] for d in done if m in d["seen"]) for i in (0, 1))
        if has:
            print(f"{m}: of {has} the text has, {got} were seen on the scan "
                  f"({got / has:.0%}); of those it lacks, about as many would be",
                  file=sys.stderr)
    return 0


def run_reread(a) -> int:
    from ..readings import text_refs
    from ..reread import KINDS, reread
    with progress("reading again") as tick:
        rep = reread(page_refs(a) or text_refs(a.root), Path(a.root), a.rec_model,
                     a.device, a.jobs, tick=tick)
    pages = rep.pop("pages")
    rows = [{"ref": r["ref"], "line": r["line"], "kind": r["kind"], "text": r["text"],
             "read": r["read"], "split": p["split"]} for p in pages for r in p["rows"]]
    rows.sort(key=lambda r: KINDS.index(r["kind"]))      # stable: pages stay in order
    out(a, [r for r in rows if a.kind in (None, r["kind"])], "differences")
    out(a, [{"kind": k, "words": sum(r["kind"] == k for r in rows)} for k in KINDS], "kinds")
    out(a, {**rep, "lines": sum(p["lines"] for p in pages),
            "no_outline": sum(p["without"] for p in pages),
            "another_lines_ink": " ".join(f"{p['ref']}:{i}" for p in pages
                                          for i in p["astray"])}, "read")
    return 0


def _taken_back(a, op: str) -> bool:
    if not a.withdraw:
        return False
    from ..corrections import withdraw_fix
    out(a, withdraw_fix(a.ref, op, a.index, a.root, a.commit, a.by))
    return True


def run_split(a) -> int:
    from ..corrections import split_line
    if _taken_back(a, "split"):
        return 0
    if a.at is None:
        raise click.UsageError("--at says where the line is cut")
    try:
        rep = split_line(norm_ref(a.ref), a.index, a.at, a.before, a.root, a.commit, a.by)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_move(a) -> int:
    from ..line_order import move_line
    if _taken_back(a, "move"):
        return 0
    if (a.before is None) == (a.after is None):
        raise click.UsageError("name exactly one of --before and --after")
    side, anchor = ("before", a.before) if a.before is not None else ("after", a.after)
    try:
        rep = move_line(norm_ref(a.ref), a.index, side, anchor, a.note, a.root, a.commit,
                        a.by)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_box(a) -> int:
    from ..corrections import box_line
    if _taken_back(a, "box"):
        return 0
    edges = {"x0": a.x0, "x1": a.x1, "y0": a.y0, "y1": a.y1}
    if all(v is None for v in edges.values()):
        raise click.UsageError("name at least one of --x0 --x1 --y0 --y1")
    try:
        rep = box_line(norm_ref(a.ref), a.index, edges, a.note, a.root, a.commit, a.by)
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_numbered(a) -> int:
    refs = page_refs(a)
    one_page_only(a, {"out": "--out"}, refs)
    rows = []
    with progress("numbering") as tick:
        for r in ptrack(refs, tick):
            _page_link(a, r)
            drawn: list = []
            rows.append(write_numbered_page(
                r, a.out or numbered_path(r, a.root), a.root, _store_dir(a),
                gutter=a.gutter, font_size=a.font_size,
                zones=zone_brackets(r, a.root, a.zones) if a.zones else None,
                zone_store=a.zones or "", drawn=drawn))
            log_call(r, "numbered", a.root, images=1, store=_store_dir(a),
                     zones=a.zones, gutter=a.gutter, font_size=a.font_size, boxes=drawn)
    out(a, rows)
    return 0


def _edges(a) -> dict[str, int]:
    return {"x0": a.x0, "x1": a.x1, "y0": a.y0, "y1": a.y1}


def run_add(a) -> int:
    from ..corrections import add_line
    out(a, add_line(norm_ref(a.ref), _edges(a), a.root, a.commit, withdraw=a.withdraw,
                    by=a.by))
    return 0


def run_omit(a) -> int:
    from ..corrections import omit_ink
    out(a, omit_ink(norm_ref(a.ref), _edges(a), a.kind, a.note, a.root, a.commit,
                    line=a.in_line, withdraw=a.withdraw, by=a.by))
    return 0


def run_pair(a) -> int:
    """Measurement unless --commit; a named or unmatched page is not a failure."""
    from ..witness import WitnessError, pair, write

    try:
        with progress("pairing") as tick:
            res = pair(a.root, a.wid, page_refs(a) or None, tick)
    except WitnessError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    out(a, {"paired": len(res["map"]), "ruled": len(res["ruled"]),
            "ambiguous": len(res["ambiguous"]), "unmatched": len(res["unmatched"]),
            "empty": len(res["empty"]),
            "low": min(res["score"].values(), default=None)})
    if res["ambiguous"]:
        out(a, [{"ref": r, "candidates": " ".join(f"{c['page']}@{c['score']}" for c in cs)}
                for r, cs in res["ambiguous"].items()], "ambiguous")
    if res["unmatched"]:
        out(a, [{"ref": r} for r in res["unmatched"]], "unmatched")
    if a.commit:
        if page_refs(a):
            print("ERROR: --commit writes the whole pairing; run it with --all",
                  file=sys.stderr)
            return 2
        out(a, {"wrote": str(write(a.root, a.wid, res))})
    return 0
