"""`harness scans` — the rasters: what the PDFs hold, what the tree holds, the swap.

A verb belongs here if it opens PDFs, PNGs and the geometry manifest. What does not
land here: cropping (`reading zoom` and `views build fig-crops`; a third cropper would be a third set
of padding and scaling rules to keep in step), rebuilding the derived farms (`views
build`, whose command `swap` names rather than calls), and blotting (`zones`).
"""
from __future__ import annotations

from pathlib import Path

from .. import render, scans
from ._common import (
    action,
    add_jobs,
    arg,
    group,
    opt,
    out,
    page_refs,
    refs_arg,
    verdict,
)


def register(cli):
    g = group(cli, "scans",
              "the source rasters: the geometry the PDFs declare, what "
              "`scans/` actually holds, and the swap that installs a re-cut "
              "tree together with every coordinate keyed to it",
              sections=("Building the tree", "What the rasters are"))

    p = action(g, "extract", run_extract, section="Building the tree",
               help="read the PDFs' own embedded layers and derive each page's "
               "geometry: the 1-bit JBIG2 master, where it is placed, and every "
               "photograph pasted onto it. **Cuts from the layers; never "
               "renders** — rendering samples the *page box*, and the boxes "
               "these scans were wrapped in are arbitrary, which is how part 3 "
               "came to be read ~35 px short on every side for twenty months. "
               "The geometry is derived per page, never per part: `1-303`'s "
               "master is 2824x3897 among 357 neighbours at 2781x3866. "
               "**Refuses rather than guesses** — two full-page images, a "
               "master not at scale 1.0, a photo rect outside its master, a "
               "photo finer than its page or stretched one way, or a page named masterless that turns out "
               "to have one. Exit 1 if any page was refused")
    refs_arg(p, all_="every page of every PDF in pdfs/")
    opt(p, "--rasters", metavar="DIR",
        help="also cut the tree, into DIR — **a sibling, never `scans/`**, "
             "carrying its own `pdf_images.json` so that a directory of PNGs is "
             "never separable from the geometry it was cut at. `scans swap` is "
             "what installs it. Requires --all: a manifest is a statement about "
             "the whole corpus")
    opt(p, "--commit", is_flag=True,
        help="write data/pdf_images.json, the one tracked output. Requires "
             "--all, for the same reason --rasters does: a partial manifest "
             "would silently drop the 800 pages it did not walk")
    add_jobs(p, processes=True)

    p = action(g, "import-djvu", run_import_djvu, section="Building the tree",
               help="make a PDF of a DjVu's own layers, for `scans extract` to cut: the "
               "type pixel for pixel, a leaf that is only a picture at the picture's own "
               "size, and the hidden text. Lists what each page is; the picture leaves go "
               "in the manifest's `masterless`. Exit 1, with nothing written, if a page "
               "has both type and a picture"
               "\n\nFILE: the DjVu.")
    arg(p, "file", metavar="FILE", nargs=1, required=True)
    opt(p, "--out", metavar="PDF", required=True, help="the PDF to write")
    opt(p, "--force", is_flag=True, help="write over a PDF that is there")

    p = action(g, "swap", run_swap, section="Building the tree",
               help="install a cut tree, and move everything keyed to its "
               "geometry with it. **The rasters are the cheap half** — they are "
               "derived and a bad one costs a re-run; the point of the verb is "
               "the six coordinate stores, the band ledgers, the ink cache, the "
               "painted farms and the review working set, all of which describe "
               "pixels in the old master's space. Reports by default, and the "
               "report is the real one: the per-page shift between the two "
               "manifests, what each store would do, what would be discarded "
               "and what rebuilds it. **The shift is manifest-to-manifest**, "
               "not the manifest's `offset` field, which records the spent "
               "pdftoppm-era placement. Exit 1 if anything was refused")
    arg(p, "tree", metavar="DIR", nargs=1, required=True)
    p.help = f"{p.help}\n\nDIR: a tree cut by `scans extract --rasters`, holding " \
             "its own `pdf_images.json`."
    opt(p, "--commit", is_flag=True,
        help="perform it. Stage-verify-move plus a receipt: every translation "
             "is computed and digest-checked before anything is written, any "
             "refusal aborts with nothing moved, and `data/_migrated.json` "
             "records which manifest the stores are now in — a zero shift "
             "leaves a page byte-identical, so 'correctly untouched' and 'not "
             "yet reached' cannot be told apart by looking")

    p = action(g, "info", run_info, section="What the rasters are",
               help="one page's geometry, from the manifest and from the file "
               "on disk, with **whether the two agree**. Master size, bit "
               "depth, colourspace, the placement, the leaf kind if the page "
               "has one, and every photograph's rect, native size and ppi. "
               "This is the verb to reach for instead of `identify` or a PIL "
               "one-liner: neither of those can see the manifest, which is "
               "where a photograph's own resolution and the shift live. "
               "Reports; never gates")
    refs_arg(p, all_="every page the manifest holds")
    add_jobs(p)

    p = action(g, "census", run_census, section="What the rasters are",
               help="the counts, which are deliberately written down nowhere, "
               "and **one table of combinations rather than three of "
               "marginals**: every distinct `(source file, colour, size, "
               "offset, photographs)` with how many pages hold it, sorted by "
               "the class so each one-off falls beside the class it is an "
               "exception to. Separate distributions could not say whether "
               "the one page at 2824x3897 was also the odd one at (0,0) — it "
               "is. **A class of five pages or fewer is named**, since a row "
               "reading `1 page` is the one worth looking at. A number in a "
               "file nothing regenerates goes stale, so this is the command "
               "that answers instead. Reports; never gates")
    refs_arg(p, all_="every page the manifest holds")
    add_jobs(p)

    p = action(g, "check", run_check, section="What the rasters are",
               help="the manifest against the tree on disk: a page in one and "
               "not the other, a size that disagrees, a **mode** that does — a "
               "bitonal page that came back 8-bit means something resampled it "
               "— a source PDF that changed underneath, and a raster cut from "
               "another. And the page box of every file in the six coordinate "
               "stores against its master: one still in the legacy render's "
               "space misplaces every coordinate on it. Findings only; a page "
               "that is present and right says nothing. Exit 1 on any finding "
               "that gates")
    refs_arg(p, all_="every page the manifest holds, and of every coordinate store")
    add_jobs(p)

# --- Building the tree --------------------------------------------------------

def run_extract(a) -> int:
    refs = page_refs(a)
    if refs and (a.commit or a.rasters):
        # A manifest describes the corpus; one written from a few refs would look
        # complete.
        raise ValueError("--commit and --rasters describe the whole corpus: "
                         "use --all, or drop them to report on the refs named")
    rasters = Path(a.rasters) if a.rasters else None
    with render.progress("extract") as tick:
        manifest, records = scans.extract(a.root, refs or None, rasters, tick,
                                          jobs=a.jobs)

    ok = [r for r in records if not r["refuse"]]
    bad = [r for r in records if r["refuse"]]
    photos = sum(len(r["images"]) for r in ok)
    summary = {
        "pages": len(records),
        "bitonal": sum(1 for r in ok
                       if not r["images"] and not (r["master"] or {}).get("rendered")),
        "composite": sum(1 for r in ok if r["images"]),
        "rendered": sum(1 for r in ok if (r["master"] or {}).get("rendered")),
        "photographs": photos,
        "refused": len(bad),
        # Counted, so a leaf the manifest declares the digitizer's is visibly
        # passed over rather than silently missing from `pages`.
        "omitted": len(scans.project(a.root).get("omit", ())),
        "manifest": "", "rasters": str(rasters) if rasters else "",
    }
    if a.commit:
        scans.write_manifest(manifest, a.root / scans.PDF_IMAGES)
        summary["manifest"] = scans.PDF_IMAGES
    if rasters is not None:
        # The cut tree always carries the geometry it was cut at: `swap` reads from it
        # what space the PNGs are in.
        scans.write_manifest(manifest, rasters / scans.TREE_MANIFEST)

    out(a, summary, name="extract")
    if bad:
        out(a, [{"ref": r["ref"], "why": r["refuse"]} for r in bad],
            name="refused", heading=True)
    return verdict(a, 1 if bad else 0,
                   "a page was refused rather than turned into something "
                   "plausible" if bad else "every page read")


def run_import_djvu(a) -> int:
    from .. import djvu
    to = Path(a.out)
    if to.exists() and not a.force:
        raise ValueError(f"{to} is there already, and rasters may be cut from it: --force "
                         "writes over it")
    with render.progress("import-djvu") as tick:
        rows = djvu.convert(Path(a.file), to, tick)
    out(a, {"pdf": str(to), "pages": len(rows),
            **{k: sum(r["kind"] == k for r in rows) for k in djvu.KINDS}}, name="import_djvu")
    out(a, rows, name="pages", heading=True)
    return 0


def run_swap(a) -> int:
    rep = scans.swap(Path(a.tree), a.root, commit=a.commit)
    out(a, rep["swap"], name="swap")
    if rep["shifts"]:
        out(a, rep["shifts"], name="shifts", heading=True)
    if rep.get("stores"):
        out(a, rep["stores"], name="stores", heading=True)
    out(a, rep["dependents"], name="dependents", heading=True)
    out(a, rep["touched_up"], name="touched_up", heading=True)
    if rep["refusals"]:
        out(a, rep["refusals"], name="refusals", heading=True)
    sw = rep["swap"]
    would = (f"--commit would install {sw.get('rasters', 0)} rasters, "
             f"shift {sw.get('pages_shifted', 0)} pages, rewrite "
             f"{sw.get('files_changing', 0)} stored files and discard "
             f"{sw.get('files_discarded', 0)} derived ones")
    return verdict(a, 1 if rep["refusals"] else 0,
                   "refused; nothing moved" if rep["refusals"]
                   else "swapped" if a.commit else would)


# --- What the rasters are -----------------------------------------------------

def _scope(a) -> list[str]:
    """The refs named, or every page the manifest holds."""
    return page_refs(a) or sorted(scans.pdf_images(a.root))


def run_info(a) -> int:
    refs = _scope(a)
    with render.progress("info") as tick:
        rows = scans.info(refs, a.root, tick, jobs=a.jobs)
    out(a, rows, name="info")
    ph = scans.photos(refs, a.root)
    if ph:
        out(a, ph, name="photos", heading=True)
    return 0


def run_census(a) -> int:
    with render.progress("census") as tick:
        r = scans.census(page_refs(a) or None, a.root, tick, jobs=a.jobs)
    out(a, r["census"], name="census")
    out(a, r["classes"], name="classes", heading=True)
    return 0


def run_check(a) -> int:
    with render.progress("check") as tick:
        findings, boxes = scans.check(page_refs(a) or None, a.root, tick, jobs=a.jobs)
    # **`gates` is a column, not a filter.** A source PDF this machine cannot see
    # (every worktree has dangling `pdfs/` links) and a raster with no provenance
    # chunk are worth saying, and neither is a disagreement.
    gating = [f for f in findings if f["gates"]]
    out(a, {"checked": len(_scope(a)), "boxes": boxes, "findings": len(findings),
            "gating": len(gating)}, name="check")
    if findings:
        out(a, findings, name="findings", heading=True)
    return verdict(a, 1 if gating else 0,
                   "the tree, the manifest and the stores disagree" if gating
                   else "every page present, sized and moded as recorded, and every "
                        "store page in its master's space")
