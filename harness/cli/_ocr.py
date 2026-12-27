"""`harness ocr` — the ALTO stores, the line instruments, and the correction loop.

`--store gt|mz` names the store a verb reads, `mz` where it is left out
(`DEFAULT_STORE_NAME`). A closed set and never a free path, which is how a check ends up
compared against its own input.

Writes name `gt/ocr/` explicitly, under `--commit`: `restore`, and the repairs to
a restored page's lines (`split`, `move`, `box`). A line the segmenter dropped is
given a box by a human in `edit`, into `gt/lines/`: geometry only, folded over
whichever store answers for the page.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import click

from ..calls import log_call
from ..layout import stem_for
from ..lines import (
    alto_for_lines,
    page_lines,
    write_blot,
    write_line_crops,
)
from ..parallel import ptrack
from ..paths import (
    all_refs,
    crops_dir,
    ensure_page_link,
)
from ..recognize import DEFAULT_REC_MODEL, DEFAULT_SEG_MODEL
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

STORE_HELP = ("which store to read: 'gt' is what a human has been through, 'mz' "
              "what the recognizer read")
STORES = {"gt": "gt/ocr", "mz": "mz/ocr"}
# **The default follows the lifecycle, not the census.** These verbs are used while a page
# has *only* a machine reading, and `gt/ocr/` is the loop's output; `restore` takes
# `mz/ocr/` as its skeleton. `--store gt` points one at ratified text, for a revision or for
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
    g = group(cli, "ocr", "the ALTO stores and the correction loop — "
              "line records, the dropped-line detector, crops and "
              "contact sheets, the browser review, and the write back "
              "into gt/ocr/",
              sections=("Reading a page", "The correction loop", "Recognition",
                        "The recognizer"), section="The passes")
    add = lambda name, **kw: action(g, name, globals()[f"run_{name.replace('-','_')}"], **kw)

    p = _store(add("pages", help="every ref with a page in the store read — "
              "mz by default, i.e. what the recognizer has read; --store gt for "
              "what a human has been through"))
    opt(p, "--show-store", is_flag=True,
                   help="a row per ref instead of a bare list: which of the two "
                        "real stores hold the page")

    p = _store(refs_arg(add("lines", help="per-line records for a page — line id, "
              "geometry and text, in reading order with empties kept. `index` is "
              "an identity, not a position: it stays what ALTO document order "
              "assigned, so labels are not consecutive in a banded listing"),
              all_="every page the store read holds"))
    opt(p, "--full", is_flag=True,
                   help="include baseline and polygon points, which are long "
                        "enough to make the table unreadable by default")

    _store(refs_arg(add("text", help="the page as plain text, one keyed line per "
           "line, in reading order with the empties dropped. The dump `ocr lines` "
           "was being run through jq for: the same reading, with the geometry and "
           "the identities taken off"),
           all_="every page the store read holds",
           extra=", and several print under a `# PP-NNN` heading each"))

    # **The pattern must be declared before the refs**: `ref` is variadic, and click hands
    # a variadic everything it can reach.
    p = add("grep", help="lines matching a regular expression, across whichever "
            "pages are named — the corpus text search `ocr lines --all | rg` was "
            "standing in for. The pattern is normalized to NFD before it "
            "compiles, so a composed character pasted from anywhere matches the "
            "decomposed text the store holds. **`grep` over the store's files "
            "is not this and will lie to you**: ALTO holds one word per "
            "`<String CONTENT=…>`, so a form the page prints sits in the file "
            "as several attributes with markup between them, and a literal "
            "search for it returns a clean zero that reads as *the corpus does "
            "not print this*. This assembles the line before matching")
    arg(p, "pattern", metavar="PATTERN")
    _store(refs_arg(p, all_="every page the store read holds"))
    opt(p, "-s", "--case-sensitive", is_flag=True,
        help="match case exactly. Folding is the default: a search is for "
             "whether the corpus prints a thing at all, and a form sought at "
             "the head of a sentence, in a heading, or mid-line differs by "
             "case alone. Reach for this where the case itself is the question")
    opt(p, "--context", type=int, default=0, metavar="N",
        help="lines of surrounding text per hit, on `reading lookup --context`'s "
             "reasoning — a form alone is a string, a form in its line is a "
             "sense. Context rows carry hit=false [0]")








    # **No `--all` on the image writers, deliberately**: crops and sheets are expensive, and
    # a reading pass wants them for the page it is on. `--out` is why they need
    # `one_page_only`: a second ref would overwrite the first page's files.
    p = _store(refs_arg(add("crops", help="one PNG per line, into review/PP-NNN/crops/")))
    opt(p, "--out", type=click.Path(path_type=Path), default=None, help=OUT_HELP)










    p = _store(refs_arg(add("blot", help="write the page to scans/w-blotted/ with every "
              "line box and figure zone painted out, so whatever remains is "
              "uncovered by construction. The visual counterpart to `gaps`, and "
              "a check on it: nothing is thresholded here, only covered. Not to "
              "be confused with `zones blot`, which paints figures white for the "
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
    add_jobs(p)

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


def run_remark_eval(a) -> int:
    from ..recognize import remark_eval
    out(a, remark_eval(a.root, a.fraction, commit=a.commit))
    return 0


def run_assemble(a) -> int:
    from ..recognize import assemble
    with progress("assembling") as tick:
        rep = assemble(a.root, scratch=a.scratch, batch=a.batch, tick=tick)
    cmds = rep.pop("commands")
    out(a, rep)
    # Printed apart from the row so the block can be copied whole. Reported, never run: see
    # the action's help.
    out(a, [{"step": i, "command": c} for i, c in enumerate(cmds, 1)],
        "run these yourself")
    return 1 if rep["missing_blot"] else 0


def run_pages(a) -> int:
    refs = all_refs(a.root, _store_dir(a))
    if a.show_store:
        from ..recognize import presence
        out(a, presence(refs, a.root))
        return 0
    out(a, refs)
    return 0


def _store_refs(a) -> list[str]:
    """The pages this invocation works on: the ones named, or under `--all` every page the
    `--store` store holds."""
    return page_refs(a) or all_refs(a.root, _store_dir(a))


def run_lines(a) -> int:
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
            drop = ("baseline", "points")
            recs = [{k: v for k, v in rec.items() if k not in drop} for rec in recs]
        return recs

    with progress("reading lines") as tick:
        pairs = [(r, one(r)) for r in ptrack(_store_refs(a), tick)]
    out_per_ref(a, pairs)
    return 0


def _keyed_lines(a, ref: str) -> list[dict]:
    """One page's non-empty lines, in reading order. `ocr lines` keeps the empties: a box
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


def run_grep(a) -> int:
    import unicodedata

    # NFD, as the store is: a composed `č` would match nothing and report a clean negative.
    # Never NFKC, which destroys two inventory glyphs (CLAUDE.md, "Encoding").
    pattern = unicodedata.normalize("NFD", a.pattern)
    try:
        rx = re.compile(pattern, 0 if a.case_sensitive else re.IGNORECASE)
    except re.error as e:
        raise ValueError(f"{a.pattern!r}: not a regular expression — {e}") from None
    if a.context < 0:
        raise ValueError("--context: a count of lines, so not negative")

    refs = _store_refs(a)
    rows: dict[tuple[str, int], dict] = {}
    hits = read = 0
    with progress("searching") as tick:
        for r in ptrack(refs, tick):
            recs = _keyed_lines(a, r)
            read += len(recs)
            for i, rec in enumerate(recs):
                if not rx.search(rec["text"]):
                    continue
                hits += 1
                lo = max(0, i - a.context)
                for j in range(lo, min(len(recs), i + a.context + 1)):
                    # One row per line where context windows overlap, and a line that is
                    # both a hit and another hit's context stays a hit.
                    key = (r, int(recs[j]["index"]))
                    if j == i or key not in rows:
                        rows[key] = {"ref": r, "index": recs[j]["index"],
                                     "zone": recs[j]["zone"], "hit": j == i,
                                     "text": recs[j]["text"]}
    # **The scope row prints on every run, empty result or not**: only `pages`/`store` tell
    # "the corpus does not say this" from "the pages searched do not".
    out(a, [{"pattern": a.pattern, "store": _store_dir(a), "pages": len(refs),
             "lines": read, "hits": hits}], name="scope", heading=True)
    out(a, list(rows.values()), name="matches", heading=True)
    return 0


def _page_link(a, ref: str | None = None) -> None:
    """Link the page's own raster into its working directory. A convenience, which
    `reading clean` leaves; nothing is linked under `--out`.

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
    # the ALTO whose boxes it paints. `zones blot` skips nothing: see `zones.blot_all` for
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


