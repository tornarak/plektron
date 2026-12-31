"""The raster substrate: what the PDFs hold, what `scans/` holds, and the swap.

`scans/` is derived. The PDFs are MRC-layered: a 1-bit JBIG2 master per page, plus
separate embedded JPEGs for the photographs. `extract` copies those layers out; it never
renders the page, whose box is arbitrary and would resample the master.

Every master is placed at scale 1.0 and is exactly the text's dpi, measured against its
own placement and **never against the page box**. Coordinates keyed to the legacy
`pdftoppm` render differ from the master's by a translation only; `docs/rasters.md` has
each part's.

A page is refused, named and left unwritten when it has two full-page images; a master
not at scale 1.0; an embedded image whose rect falls outside its master; a photo finer
than its page, or stretched one way; or a place in `project.json`'s `masterless` while
carrying a master after all. The masterless pages (*The Chukchee*'s covers `1-001`,
`1-002` and foldout `1-361`) are each one photograph of a whole leaf, written at its own
size.

**The one writer to `scans/` is `swap`.** A raster there whose geometry differs from the
one the stores are keyed to puts every box off, so `extract --rasters DIR` always cuts a
*sibling* carrying its own manifest, and `swap` installs it together with everything that
has to move with it.
"""
from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

from . import farms, parallel, paths, provenance
from .layout import dpi as text_dpi
from .layout import page_files, project, ref_of, stem, stem_for
from .layout import repeat as text_repeat
from .refs import norm_ref, parse_ref

#: The source PDFs' own embedded-image geometry. **Derived but tracked**: `pdfs/` are
#: symlinks outside the repository, so a clone cannot rebuild it.
PDF_IMAGES = "data/pdf_images.json"

#: A cut tree carries its own manifest under this name, the only record of what space
#: its PNGs are in. `swap` diffs it against the committed one.
TREE_MANIFEST = "pdf_images.json"

#: *The Chukchee*'s resolution, and the default for a text whose manifest names none.
#: A text's own is `layout.dpi(root)`: the 1900 *Materials* are at 600.
DPI = 300
PT = DPI / 72.0                      # device px per PostScript point at 300 dpi

SCALE_TOL = 0.001      # a master's px-per-pt against dpi/72
PASTE_TOL = 0.02       # a photo's scale: across against down, and short of 1
#: Page pixels a photo's placement may be out by on its short side before that is a
#: stretch: `1-202`'s second, 57 samples wide, is out by one and a half.
PASTE_SLACK = 2
#: Tolerance, in px, for treating a rect edge as landing on an integer. PyMuPDF parses
#: PDF numbers at float32 precision, so an edge that is exactly 435 computes as
#: 434.9999897 (`1-037`): `1e-6` would not catch it, and a bare `floor` would grow the
#: rect by a pixel. The smallest genuine fraction is 0.01 pt, 0.0417 px at 300 dpi.
SNAP = 1e-3

#: The largest class whose pages `census` names instead of only counting.
NAME_AT_MOST = 5

# --- provenance ---------------------------------------------------------------
#
# `scans/` is `#mz`, a rule's output, so it says what made it, twice: the manifest's
# `_sources` block digests the PDFs, and a tEXt chunk in every PNG travels with the file
# when it is copied out of the tree. The record is `provenance.Producer`; never spell
# its wire format here.
#
#: The tEXt keyword, `provenance.py`'s, whose `read_producers` reads it back.
PNG_KEY = provenance.PNG_KEY

STEP = "harness scans extract --all --rasters DIR"
LABEL = "raster cut from the PDF's own MRC layers"


#: SHA-256 of a file. All of `pdfs/` takes 0.13 s, so no check here hides behind a flag.
_digest = provenance.digest


def sources(root: Path = Path("."), pdfs: list[Path] | None = None) -> dict:
    """Each source PDF, by part: its name, digest, size and page count.

    **The name is the basename, never the path**: where the library sits differs per
    machine, and the manifest is tracked.
    """
    pdfs = sorted((root / "pdfs").glob("*.pdf")) if pdfs is None else pdfs
    import pymupdf

    out = {}
    for pdf in pdfs:
        with pymupdf.open(pdf) as doc:
            pages = doc.page_count
        out[str(part_of(pdf, root))] = {"file": pdf.name, "sha256": _digest(pdf),
                                  "bytes": pdf.stat().st_size, "pages": pages}
    return out


def _producer(source: dict, rec: dict) -> provenance.Producer:
    """What one page's raster records about the act that cut it.

    The digest carried is the **PDF's**, never the PNG's own: a file's hash of itself
    witnesses nothing.
    """
    m = rec.get("master") or {}
    return provenance.Producer(
        step=STEP, label=LABEL, kind="rule", version=_pymupdf_version(),
        inputs={
            "ref": rec["ref"],
            "source": source.get("file", ""),
            "source_sha256": source.get("sha256", ""),
            "master_xref": m.get("xref", ""),
            "master": f"{m.get('w')}x{m.get('h')}",
            "offset": ",".join(str(v) for v in rec.get("offset") or []),
            "photos": len(rec.get("images") or []),
        })


def _pymupdf_version() -> str:
    import pymupdf
    return f"pymupdf {pymupdf.version[0]}"


def read_png_provenance(path: Path) -> provenance.Producer | None:
    """What a raster says made it, or `None` where it is absent, unreadable or
    carries no record."""
    if not path.exists():
        return None
    from PIL import Image
    try:
        with Image.open(path) as im:
            raw = (im.info or {}).get(PNG_KEY, "")
    except OSError:
        return None
    return provenance.decode(str(raw))


ABOUT = (
    "Derived but tracked, on edition/geo/'s precedent: pdfs/ are symlinks outside the "
    "repository, so a clone cannot rebuild this. Built by "
    "`harness scans extract --all --commit`. Per page: `master` is the full-page "
    "image scans/ is cut from, `offset` is the integer shift from the legacy "
    "pdftoppm render space into master space (master = render - offset), and "
    "`images` are the embedded photographs with `rect` in MASTER pixels, rounded "
    "outward. `rendered: true` marks the three masterless RGB pages, which are "
    "rasterised at 300 dpi as before and do not move. `_sources` digests the PDFs "
    "these pages were cut from, and `harness scans check` re-reads them: a source "
    "that changed underneath this file is a finding, not a silence."
)


# --- the manifest -------------------------------------------------------------

def _strip(data: dict) -> dict[str, dict]:
    return {k: v for k, v in data.items() if not k.startswith("_")}


def manifest_meta(path: Path) -> dict:
    """The manifest's underscore keys — `_about`, `_sources` — which `read_manifest`
    strips because every other caller wants pages and only pages."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return {k: v for k, v in data.items() if k.startswith("_")}


def read_manifest(path: Path) -> dict[str, dict]:
    """Any manifest file, by path. Missing or unparseable is `{}`.

    A corpus that has never run the extractor must show none rather than fail. A caller
    that needs one present says so, as `swap` does.
    """
    if not path.exists():
        return {}
    try:
        return _strip(json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError:
        return {}


def pdf_images(root: Path = Path(".")) -> dict[str, dict]:
    """`data/pdf_images.json` — the source PDFs' own embedded-image geometry.

    **The one witness to a figure's place that no model and no human produced**: the
    scanner's own segmentation decided which pixels were photograph.

    Per ref: `master` (`w`, `h`, `bpc`, `cs`, `rendered`), `offset` — the integer
    shift from the legacy `pdftoppm` render space into master space, such that
    `master = render - offset` — and `images`, each with `rect` in **master** pixels.

    `offset` is history: the stores are already out of that space, and
    `data/_migrated.json` is the receipt. A re-extraction's shift is the difference
    between two manifests' placements (`migrate.plan`), never this field.
    """
    return read_manifest(root / PDF_IMAGES)


def pdf_images_for(ref: str, root: Path = Path(".")) -> dict:
    """One page's manifest entry, or `{}`."""
    return pdf_images(root).get(norm_ref(ref), {})


def rects_in(entry: dict, page_w: int, page_h: int) -> tuple[list[list[int]], str]:
    """This page's photo rects in the coordinate space a store of size `page_w` x
    `page_h` is using, plus the name of that space.

    The space is decided from the file's own declared page box, never assumed: `master`
    when the box is the master's own size, `render` when it is the legacy render's (up
    to 35 px off), and `""` when it is neither, for which the caller reports `skip`.

    **The render size is read from the manifest, never computed as master + offset**,
    which misses the right-hand margin: part 1's master is 2781x3866 at (21, 15) inside
    a 2824x3897 page. Getting it wrong does not raise; it silently files every part 1
    page as an unrecognised space.
    """
    m = entry.get("master") or {}
    mw, mh = m.get("w"), m.get("h")
    rw, rh = entry.get("render") or [0, 0]
    dx, dy = entry.get("offset") or [0, 0]
    rects = [list(im["rect"]) for im in entry.get("images") or []]
    if (page_w, page_h) == (mw, mh):
        return rects, "master"
    if (page_w, page_h) == (rw, rh):
        return [[r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy] for r in rects], "render"
    return [], ""


# --- reading the PDFs ---------------------------------------------------------

def _out(v: float, up: bool) -> int:
    """Round a rect edge outward, having first snapped off the parse error.

    Outward, because a rect one pixel short of its photo leaves an antialiased fringe;
    snapped, because float32 error must not grow it (`SNAP`).
    """
    if abs(v - round(v)) < SNAP:
        return int(round(v))
    return math.ceil(v) if up else math.floor(v)


def part_of(pdf: Path, root: Path = Path(".")) -> int:
    """Which part a source PDF is, from its filename and the manifest's `parts`.

    The names carry the part in Roman numerals. Longest fragment first, so `Part I`
    cannot match `Part II`.
    """
    for p in sorted(project(root)["parts"], key=lambda p: -len(p["pdf"])):
        if p["pdf"] in pdf.name:
            return p["n"]
    raise ValueError(f"cannot tell which part this is: {pdf.name}")


def page_images(page) -> list[dict]:
    """Every embedded image on the page with its placement, largest first.

    `bbox` from PyMuPDF is already y-down, as a raster is, though the PDF's own y runs
    the other way: never flip an axis here.
    """
    out = []
    for im in page.get_image_info(xrefs=True):
        x0, y0, x1, y1 = im["bbox"]
        out.append({"xref": im["xref"], "w": im["width"], "h": im["height"],
                    "bpc": im["bpc"], "cs": im["cs-name"],
                    "pt": (x0, y0, x1, y1)})
    out.sort(key=lambda i: -(i["w"] * i["h"]))
    return out


def page_record(page, ref: str, masterless: frozenset[str] = frozenset(),
                dpi: int = DPI, repeat: int = 1) -> dict:
    """One page's manifest entry, or a refusal, for masters placed at `dpi / repeat`.

    The entry is in the pixels of the raster `cut_page` writes, at `dpi`: a coarser
    master's size is given as it stands once each pixel is repeated.

    The geometry is derived **per page**, never from a per-part table: `1-303`'s
    master is the whole media box, 2824x3897 at (0, 0), among neighbours at 2781x3866
    placed at (21, 15).
    """
    rec: dict = {"ref": ref, "refuse": "", "master": None, "offset": [0, 0],
                 "render": [0, 0], "images": []}
    imgs = page_images(page)
    if not imgs:
        rec["refuse"] = "no embedded image"
        return rec

    m = imgs[0]
    mx0, my0, mx1, my1 = m["pt"]
    PT = dpi / 72.0  # noqa: N806 — the module's name, at this text's resolution
    sx = m["w"] / (mx1 - mx0) if mx1 > mx0 else 0.0
    sy = m["h"] / (my1 - my0) if my1 > my0 else 0.0
    at_scale = abs(sx - PT / repeat) <= SCALE_TOL and abs(sy - PT / repeat) <= SCALE_TOL

    # `masterless` is `project.json`'s: pages that carry no JBIG2 master, to which the
    # scale-1.0 refusal below does not apply.
    if ref in masterless:
        # Checked, not trusted: these pages' two coordinate spaces differ by a *scale*,
        # so a wrong entry puts every coordinate out by a factor. A page missing from
        # the set refuses below.
        if at_scale:
            rec["refuse"] = ("named in `masterless` but carries a master at scale 1.0; "
                             "the set and the source disagree")
            return rec
        # Taken at its own size, despite the key `rendered`. `render` is the legacy
        # render's size, by which old coordinates are recognised.
        rec["master"] = {"w": m["w"], "h": m["h"], "bpc": m["bpc"], "cs": m["cs"],
                         "xref": m["xref"], "rendered": True}
        rec["render"] = [_out(page.rect.width * PT, True),
                         _out(page.rect.height * PT, True)]
        return rec

    big = [i for i in imgs
           if (i["w"] * i["h"]) >= 0.5 * (m["w"] * m["h"])
           and (i["pt"][2] - i["pt"][0]) >= 0.9 * page.rect.width]
    if len(big) > 1:
        rec["refuse"] = f"{len(big)} full-page images"
        return rec

    if not at_scale:
        at = dpi // repeat
        rec["refuse"] = (f"master not at scale 1.0 at {at} dpi "
                         f"({sx * 72 / at:.5f}, {sy * 72 / at:.5f})")
        return rec

    w, h = m["w"] * repeat, m["h"] * repeat
    rec["master"] = {"w": w, "h": h, "bpc": m["bpc"], "cs": m["cs"],
                     "xref": m["xref"], "rendered": False,
                     **({"repeat": repeat} if repeat > 1 else {})}
    # render -> master is `master = render - offset`. The render sampled the media
    # box at 300 dpi from (0, 0); the master starts at its own bbox origin.
    rec["offset"] = [round(mx0 * PT), round(my0 * PT)]
    # The legacy render's own size, the media box at 300 dpi and *not* the master plus
    # the offset (`rects_in`). It must reproduce poppler, which ceils: 935.1 pt gives
    # 3897, where `round` gives 3896. A bare `ceil` is wrong too, since 667.44/72*300
    # computes as 2781.0000000000005 and poppler renders 2781; hence `_out`'s snap.
    rec["render"] = [_out(page.rect.width * PT, True),
                     _out(page.rect.height * PT, True)]

    for im in imgs[1:]:
        x0, y0, x1, y1 = im["pt"]
        # `PT`, never the measured `sx`: the refusal above has established the scale,
        # and `sx` carries float32 error.
        rect = [_out((x0 - mx0) * PT, False), _out((y0 - my0) * PT, False),
                _out((x1 - mx0) * PT, True), _out((y1 - my0) * PT, True)]
        if (rect[0] < 0 or rect[1] < 0
                or rect[2] > w or rect[3] > h):
            rec["refuse"] = f"image xref {im['xref']} falls outside the master"
            return rec
        across = (x1 - x0) * PT / max(1, im["w"])
        down = (y1 - y0) * PT / max(1, im["h"])
        # In the scan's own pixels: showing each one twice makes nothing more stretched.
        if (abs(across - down) / repeat
                > max(PASTE_TOL, PASTE_SLACK / max(1, min(im["w"], im["h"])))):
            rec["refuse"] = (f"image xref {im['xref']} is stretched: "
                             f"{across:.4f}x across, {down:.4f}x down")
            return rec
        if max(across, down) < 1 - PASTE_TOL:
            rec["refuse"] = (f"image xref {im['xref']} is finer than the page and would "
                             f"lose samples: {across:.4f}x")
            return rec
        rec["images"].append({
            "xref": im["xref"], "w": im["w"], "h": im["h"], "bpc": im["bpc"],
            "cs": im["cs"], "ppi": round(im["w"] / ((x1 - x0) / 72.0), 1),
            "rect": rect})
    return rec


def _pil(pix):
    """A PyMuPDF pixmap as a PIL image, without a temp file."""
    from PIL import Image
    mode = {1: "L", 3: "RGB", 4: "CMYK"}[pix.n - pix.alpha]
    return Image.frombytes(mode, (pix.width, pix.height), pix.samples)


def cut_page(doc, rec: dict, out_dir: Path, source: dict | None = None,
             *, stem: str) -> dict:
    """Write one page's raster: the master, with its photographs pasted back.

    Mode `1` where the page has no photograph, as the master is; `L` where it has one,
    since a halftone is not two-valued. The photographs go back **by repeating their own
    pixels**: at 2x every JPEG sample is an exact block, at 1.5x it is shown once or twice,
    and at neither is a value invented between two of them.
    """
    import pymupdf
    from PIL import Image

    ref = rec["ref"]
    m = rec["master"]
    dest = out_dir / f"{stem}-{ref}.png"
    # No timestamp or absolute path goes in the chunk, so two runs over the same PDFs
    # produce byte-identical files.
    meta = _png_meta(_producer(source or {}, rec))
    pix = pymupdf.Pixmap(doc, m["xref"])
    if m.get("rendered"):
        # A whole-leaf photograph, written at its own size and in its own mode, never
        # assumed RGB: a flyleaf in the 1900 *Materials* is 8-bit grey.
        img = _pil(pix)
        img.save(dest, pnginfo=meta)
        return {"ref": ref, "mode": img.mode, "photos": 0}

    img = _pil(pix)
    if img.mode != "L":
        img = img.convert("L")
    if (by := m.get("repeat", 1)) > 1:
        # A part scanned coarser than its text: each pixel an exact block, none invented.
        img = img.resize((img.width * by, img.height * by), Image.NEAREST)
    if (img.width, img.height) != (m["w"], m["h"]):
        return {"ref": ref, "mode": "", "photos": 0,
                "refuse": f"master decoded {img.width}x{img.height}, "
                          f"expected {m['w']}x{m['h']}"}

    for im in rec["images"]:
        x0, y0, x1, y1 = im["rect"]
        photo = _pil(pymupdf.Pixmap(doc, im["xref"]))
        if photo.mode not in ("L", "RGB"):
            photo = photo.convert("L")
        target = (x1 - x0, y1 - y0)
        if photo.size != target:
            photo = photo.resize(target, Image.NEAREST)
        if photo.mode != "L":
            photo = photo.convert("L")
        img.paste(photo, (x0, y0))

    if not rec["images"]:
        # Lossless: the master holds two values.
        img = img.convert("1")
    img.save(dest, pnginfo=meta)
    return {"ref": ref, "mode": img.mode, "photos": len(rec["images"])}


#: The producer as a PNG `tEXt` chunk.
_png_meta = provenance.png_meta


#: Pages per task: 832 pages make ~52 tasks, several times the worker count, so a
#: straggler cannot own the tail and the bar keeps moving.
CHUNK = 16


def _read_chunk(chunk: tuple) -> list[dict]:
    """One contiguous run of pages, in a worker process.

    Module-level and taking only plain data, because `ProcessPoolExecutor` pickles
    both. The `Document` is opened **here**, one per chunk: PyMuPDF's may not be shared.
    """
    pdf, part, pages, rasters, source, stem, masterless, dpi, repeat = chunk
    import pymupdf

    out = []
    dest = Path(rasters) if rasters else None
    with pymupdf.open(pdf) as doc:
        for i in pages:
            ref = f"{part}-{i:03d}"
            rec = page_record(doc[i - 1], ref, masterless, dpi, repeat)
            if not rec["refuse"] and dest is not None:
                cut = cut_page(doc, rec, dest, source, stem=stem)
                rec["mode"] = cut.get("mode", "")
                if cut.get("refuse"):
                    rec["refuse"] = cut["refuse"]
            out.append(rec)
    return out


def extract(root: Path = Path("."), refs: list[str] | None = None,
            rasters: Path | None = None, tick=None,
            jobs: int | None = None) -> tuple[dict, list[dict]]:
    """Walk the PDFs. Returns `(manifest, records)`; writes only under `rasters`.

    Processes, never threads: the page read holds the GIL. Over 120 pages, 20.6 s
    serial, 22.6 s on 4 threads, 5.8 s on 4 processes (`docs/decisions.md`).
    """
    import pymupdf

    pdf_dir = root / "pdfs"
    if not pdf_dir.is_dir():
        raise FileNotFoundError(f"no {pdf_dir}")
    want = {norm_ref(r) for r in refs} if refs else None

    pdfs = sorted(pdf_dir.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"no PDFs in {pdf_dir}")
    # The digitizer's leaves, declared in the manifest: never read, never cut,
    # never a refusal. Absence is their record, and the report counts them.
    omit = frozenset(norm_ref(r) for r in project(root).get("omit", ()))
    # `pdfs/` holds relative links that dangle in a git worktree. Caught here because
    # PyMuPDF's own `FileNotFoundError` is not the builtin and would escape `cli.main`
    # as a traceback. `glob` finds the link; `exists()` follows it.
    missing = [p for p in pdfs if not p.exists()]
    if missing:
        raise FileNotFoundError(
            f"{len(missing)} of {len(pdfs)} PDFs cannot be opened: "
            f"{missing[0].name!r} — the links in pdfs/ are relative to the primary "
            "checkout, so they dangle in a worktree; run with --root pointing at a "
            "root whose pdfs/ resolves")

    # Digested before a page is read, so that what every raster records as its
    # source is the file this run actually opened.
    src = sources(root, pdfs)
    dpi = text_dpi(root)
    # The resolution travels with the tree, so `swap` can refuse one cut at another.
    manifest: dict = {"_about": ABOUT, "_sources": src, "_dpi": dpi}
    records: list[dict] = []
    if rasters is not None:
        rasters.mkdir(parents=True, exist_ok=True)

    # The work-list first, for the bar's total. `page_count` opens no page.
    chunks: list[tuple] = []
    for pdf in pdfs:
        part = part_of(pdf, root)
        with pymupdf.open(pdf) as doc:
            n_pages = doc.page_count
        pages = [i for i in range(1, n_pages + 1)
                 if (want is None or f"{part}-{i:03d}" in want)
                 and f"{part}-{i:03d}" not in omit]
        for lo in range(0, len(pages), CHUNK):
            chunks.append((str(pdf), part, tuple(pages[lo:lo + CHUNK]),
                           str(rasters) if rasters else "", src.get(str(part), {}),
                           stem(root),
                           frozenset(project(root).get("masterless", ())), dpi,
                           text_repeat(root, part)))

    # The bar counts pages and names one, where the pool counts chunks and hands back
    # the whole tuple.
    n_pages = sum(len(c[2]) for c in chunks)
    seen_pages = 0

    def by_page(chunk, _done, _total):
        nonlocal seen_pages
        seen_pages += len(chunk[2])
        tick(f"{chunk[1]}-{chunk[2][0]:03d}", seen_pages, n_pages)

    for batch in parallel.pchunks(_read_chunk, chunks, jobs,
                                  by_page if tick else None):
        records.extend(batch)
    for rec in records:
        if rec["refuse"]:
            continue
        manifest[rec["ref"]] = {"master": rec["master"], "offset": rec["offset"],
                                "render": rec["render"], "images": rec["images"]}
    return manifest, records


def write_manifest(manifest: dict, path: Path) -> None:
    """Atomically, and in the one spelling both readers expect."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f"{path.suffix}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(manifest, indent=1, sort_keys=False) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


# --- what the rasters are -----------------------------------------------------

def _labelled(tick, label):
    """Wrap a bar's `tick` so it shows `label(item)`: `pmap` hands it the whole
    work-item, a page's geometry record here, and `rich` prints that with `str()`."""
    if tick is None:
        return None

    def inner(item, done, total):
        tick(label(item), done, total)
    return inner


def _raster_facts(path: Path) -> dict:
    """A raster's own account of itself, or why there is none.

    Header only (PIL is lazy until `load()`), in one `stat` and one open, provenance
    included: on NFS each further touch is a network round trip per page.
    """
    from PIL import Image

    try:
        st = path.stat()
    except OSError:
        return {"on_disk": False, "px": "", "mode": "", "bytes": 0, "prov": None}
    try:
        with Image.open(path) as im:
            size, mode = im.size, im.mode
            prov = provenance.decode(str((im.info or {}).get(PNG_KEY, "")))
    except OSError as e:
        return {"on_disk": True, "px": "", "mode": "", "bytes": st.st_size,
                "prov": None, "why": f"unreadable: {e}"}
    return {"on_disk": True, "px": f"{size[0]}x{size[1]}", "mode": mode,
            "bytes": st.st_size, "prov": prov}


def _leaf_kinds(root: Path) -> dict[str, str]:
    """Ref -> the split it is ruled, for the leaf kinds only.

    A leaf kind is why a page may legitimately hold no coordinate at all.
    `train`/`eval` say nothing about the raster and are left out.
    """
    from .zones import LEAF_KINDS, load_splits
    return {r: s for r, s in load_splits(root).items() if s in LEAF_KINDS}


def info(refs: list[str], root: Path = Path("."), tick=None,
         jobs: int | None = None) -> list[dict]:
    """Per page: the manifest's geometry against the file on disk.

    What the manifest knows (master, placement, photographs), what the tree holds
    (pixels, mode, bytes), and `agrees`: whether the two match.

    Threaded for a corpus on NFS, where the sweep is latency-bound; on a local disk
    that buys nothing (`docs/decisions.md`).
    """
    manifest = pdf_images(root)
    leaves = _leaf_kinds(root)

    def one(ref: str) -> dict:
        entry = manifest.get(ref, {})
        m = entry.get("master") or {}
        facts = _raster_facts(paths.scan_for(ref, root))
        want = f"{m.get('w')}x{m.get('h')}" if m else ""
        rec = {
            "ref": ref,
            "in_manifest": bool(entry),
            "master": want,
            "bpc": m.get("bpc", 0),
            "cs": m.get("cs", ""),
            "rendered": bool(m.get("rendered")),
            "offset": ",".join(str(v) for v in entry.get("offset") or []),
            "render": "x".join(str(v) for v in entry.get("render") or []),
            "leaf": leaves.get(ref, ""),
            "photos": len(entry.get("images") or []),
            **{k: v for k, v in facts.items() if k != "prov"},
        }
        # What the file itself says made it, `""` where it says nothing.
        prov = facts["prov"]
        rec["cut_from"] = prov.inputs.get("source", "") if prov else ""
        rec["cut_sha"] = (prov.inputs.get("source_sha256", "")[:16]
                          if prov else "")
        rec["agrees"] = bool(entry) and facts["on_disk"] and facts["px"] == want
        return rec

    return parallel.pmap(one, [norm_ref(r) for r in refs], jobs, tick)


def photos(refs: list[str], root: Path = Path(".")) -> list[dict]:
    """Every embedded photograph on the named pages, in master pixels.

    Its own table rather than a column of `info`: a list-valued field degrades the
    whole outer table to the verbose form, which is `emit.py`'s rule.
    """
    manifest = pdf_images(root)
    out = []
    for ref in refs:
        ref = norm_ref(ref)
        for n, im in enumerate(manifest.get(ref, {}).get("images") or [], start=1):
            x0, y0, x1, y1 = im["rect"]
            out.append({"ref": ref, "n": n, "rect": f"{x0},{y0},{x1},{y1}",
                        "px": f"{x1 - x0}x{y1 - y0}",
                        "native": f"{im['w']}x{im['h']}",
                        "scale": round((x1 - x0) / max(1, im["w"]), 3),
                        "ppi": im.get("ppi", 0), "bpc": im.get("bpc", 0),
                        "cs": im.get("cs", "")})
    return out


def census(refs: list[str] | None = None, root: Path = Path("."),
           tick=None, jobs: int | None = None) -> dict:
    """The corpus's rasters counted, from the manifest: a summary, and a table of the
    classes pages fall into. Never stored, since a stored count goes stale. Threaded
    for `info`'s reason, the `stat` per page."""
    manifest = pdf_images(root)
    want = {norm_ref(r) for r in refs} if refs else None
    rows = [(ref, e) for ref, e in manifest.items()
            if want is None or ref in want]

    src_of = {part: rec.get("file", f"part {part}")
              for part, rec in (manifest_meta(root / PDF_IMAGES).get("_sources")
                                or {}).items()}

    def one(row: tuple) -> dict:
        ref, e = row
        m = e.get("master") or {}
        imgs = e.get("images") or []
        p = paths.scan_for(ref, root)
        # One `stat`, not `exists()` and then another: each is a round trip on NFS.
        try:
            size = p.stat().st_size
        except OSError:
            size = -1
        part = ref.split("-")[0]
        return {
            "ref": ref,
            "photos": len(imgs),
            "kind": ("rendered" if m.get("rendered")
                     else "composite" if imgs else "bitonal"),
            "bytes": size,
            # The class this page belongs to, in the order the table is sorted by.
            "key": (src_of.get(part, f"part {part}"),
                    f"{m.get('bpc')}-bit {m.get('cs')}",
                    f"{m.get('w')}x{m.get('h')}",
                    ",".join(str(v) for v in e.get("offset") or [0, 0]),
                    len(imgs)),
        }

    kinds: dict[str, int] = {}
    classes: dict[tuple, dict] = {}
    photo_n = 0
    total_bytes = 0
    on_disk = 0
    for got in parallel.pmap(one, rows, jobs, _labelled(tick, lambda r: r[0])):
        photo_n += got["photos"]
        kinds[got["kind"]] = kinds.get(got["kind"], 0) + 1
        if got["bytes"] >= 0:
            on_disk += 1
            total_bytes += got["bytes"]
        cl = classes.setdefault(got["key"], {"pages": 0, "bytes": 0, "refs": []})
        cl["pages"] += 1
        cl["bytes"] += max(0, got["bytes"])
        cl["refs"].append(got["ref"])

    summary = {"pages": len(rows), "photographs": photo_n,
               "on_disk": on_disk, "bytes": total_bytes,
               "classes": len(classes)}
    summary.update({k: kinds.get(k, 0)
                    for k in ("bitonal", "composite", "rendered")})
    return {
        "census": summary,
        "classes": [
            {"src": k[0], "color": k[1], "size": k[2], "offset": k[3],
             "photos": k[4], "pages": v["pages"], "bytes": v["bytes"],
             "refs": ", ".join(sorted(v["refs"], key=parse_ref))
                     if v["pages"] <= NAME_AT_MOST else ""}
            # By the class, not its count, so a one-off falls next to the class it is an
            # exception to.
            for k, v in sorted(classes.items(),
                               key=lambda kv: (kv[0], parse_ref(kv[1]["refs"][0])))],
    }


def check_sources(root: Path = Path("."), meta_path: Path | None = None) -> list[dict]:
    """The PDFs on disk against the digests the manifest recorded.

    The PDFs live outside the repository, so they can be replaced with nothing else
    noticing, while every store's coordinates are keyed to pixels cut from particular
    bytes.

    `source-changed` is a digest mismatch and gates. `source-absent` (the PDF is not on
    this machine) and `unrecorded` (the manifest has no digests) do **not**: neither is
    a disagreement, and the links dangle in every worktree and most clones.
    """
    meta = manifest_meta(meta_path if meta_path is not None else root / PDF_IMAGES)
    recorded = meta.get("_sources") or {}
    if not recorded:
        return [{"ref": "", "finding": "unrecorded", "gates": False,
                 "detail": "the manifest records no source digests; re-run "
                           "`scans extract --all --commit` to add them"}]
    out = []
    on_disk = {}
    for p in sorted((root / "pdfs").glob("*.pdf")):
        if p.exists():
            on_disk[p.name] = p
    for part, rec in sorted(recorded.items()):
        name = rec.get("file", "")
        p = on_disk.get(name)
        if p is None:
            out.append({"ref": f"part {part}", "finding": "source-absent",
                        "gates": False, "detail": f"{name} is not in pdfs/ (a worktree's links "
                                  "dangle; not a defect by itself)"})
            continue
        got = _digest(p)
        if got != rec.get("sha256"):
            out.append({"ref": f"part {part}", "finding": "source-changed",
                        "gates": True, "detail": f"{name} is sha256 {got[:16]}…, the manifest "
                                  f"recorded {str(rec.get('sha256'))[:16]}… — "
                                  "the rasters were cut from a different file"})
    return out


def audit(refs: list[str] | None = None, root: Path = Path("."),
          tree: Path | None = None, manifest: dict | None = None,
          tick=None, jobs: int | None = None) -> list[dict]:
    """The manifest against a tree of rasters, findings only.

    `check` runs it over `scans/` and the committed manifest; `swap` runs it
    over the cut tree and the manifest that tree carries, before it moves anything.
    """
    tree = tree if tree is not None else root / farms.SCANS
    meta_path = (tree / TREE_MANIFEST) if manifest is not None else root / PDF_IMAGES
    manifest = manifest if manifest is not None else pdf_images(root)
    want = {norm_ref(r) for r in refs} if refs else None

    out = check_sources(root, meta_path)
    # Reported as one row with a count: a tree is usually all witnessed or none, and one
    # row per page would bury the other findings.
    unwitnessed: list[str] = []
    # Part number -> the digest the manifest says that part's pages were cut from,
    # which is what each raster's own chunk is checked against.
    recorded_sha = {part: (rec.get("sha256") or "") for part, rec
                    in (manifest_meta(meta_path).get("_sources") or {}).items()}
    todo = [(r, e) for r, e in manifest.items() if want is None or r in want]
    seen = {r for r, _ in todo}

    def one(row: tuple) -> tuple[list[dict], str]:
        """This page's findings, and its ref if the raster is unwitnessed.

        Returns rather than appends to `out`, so the report's order does not depend on
        which thread finished first.
        """
        found: list[dict] = []
        ref, e = row
        m = e.get("master") or {}
        facts = _raster_facts(tree / f"{stem_for(ref, root)}.png")
        if not facts["on_disk"]:
            found.append({"ref": ref, "finding": "missing", "gates": True,
                          "detail": f"manifest has {m.get('w')}x{m.get('h')}, "
                                    "no raster"})
            return found, ""
        if facts.get("why"):
            found.append({"ref": ref, "finding": "unreadable", "gates": True,
                          "detail": facts["why"]})
            return found, ""
        want_px = f"{m.get('w')}x{m.get('h')}"
        if facts["px"] != want_px:
            found.append({"ref": ref, "finding": "size", "gates": True,
                          "detail": f"raster {facts['px']}, manifest {want_px}"})
        # A bitonal page that came back `L` was resampled by something. A leaf taken at
        # its own size keeps its source's colour space, which is not always RGB; a grey
        # one is spelled `DeviceGray` or `ICCBased(Gray,…)`.
        own = "L" if "Gray" in (m.get("cs") or "") else "RGB"
        expect = (own if m.get("rendered")
                  else "L" if e.get("images") else "1")
        if facts["mode"] != expect:
            found.append({"ref": ref, "finding": "mode", "gates": True,
                          "detail": f"raster {facts['mode']}, expected {expect}"})
        # The raster's own chunk against the manifest: a disagreement means one of them
        # belongs to a different run. No chunk is `unwitnessed`, not wrong.
        prov = facts["prov"]
        cut_sha = prov.inputs.get("source_sha256", "") if prov else ""
        if prov is None:
            return found, ref
        if (recorded_sha and cut_sha
                and cut_sha != recorded_sha.get(ref.split("-")[0], "")):
            found.append({"ref": ref, "finding": "source-mismatch", "gates": True,
                          "detail": f"raster was cut from sha256 {cut_sha[:16]}…, "
                                    "the manifest records another for this part"})
        return found, ""

    # `pmap` guarantees submission order.
    for found, unwit in parallel.pmap(one, todo, jobs,
                                      _labelled(tick, lambda r: r[0])):
        out.extend(found)
        if unwit:
            unwitnessed.append(unwit)

    if tree.is_dir():
        for p in sorted(page_files(tree, ".png", root)):
            ref = ref_of(p.stem, root)
            if want is not None and ref not in want:
                continue
            if ref not in seen and ref not in manifest:
                out.append({"ref": ref, "finding": "orphan", "gates": True,
                            "detail": "raster with no manifest entry"})

    if unwitnessed:
        shown = ", ".join(unwitnessed[:3])
        out.append({"ref": "", "finding": "unwitnessed", "gates": False,
                    "detail": f"{len(unwitnessed)} rasters carry no provenance "
                              f"chunk ({shown}…): cut before the block existed. "
                              "Re-cut and swap to witness them"})
    return out


def space(refs: list[str] | None = None, root: Path = Path("."),
          tick=None, jobs: int | None = None) -> list[dict]:
    """Which coordinate space every store page declares, by its own page box."""
    from lxml import etree

    from .migrate import STORES, page_box

    manifest = pdf_images(root)
    want = {norm_ref(r) for r in refs} if refs else None
    todo = [(store, p) for store in STORES
            if (root / store).is_dir()
            for p in sorted(page_files(root / store, ".xml", root))
            if want is None or ref_of(p.stem, root) in want]
    def one(item: tuple) -> dict:
        store, p = item
        ref = ref_of(p.stem, root)
        try:
            box = page_box(etree.parse(str(p)))
        except etree.XMLSyntaxError as e:
            return {"ref": ref, "store": store, "box": "",
                    "space": "unparseable", "detail": str(e)[:60]}
        entry = manifest.get(ref, {})
        _, name = rects_in(entry, box[0], box[1])
        return {"ref": ref, "store": store,
                "box": f"{box[0]}x{box[1]}",
                "space": name or ("no-entry" if not entry else "neither"),
                "detail": ""}

    return parallel.pmap(one, todo, jobs,
                         _labelled(tick, lambda it: ref_of(it[1].stem, root)))


def check(refs: list[str] | None = None, root: Path = Path("."), tick=None,
          jobs: int | None = None) -> tuple[list[dict], int]:
    """`(findings, how many store pages were looked at)`: `audit` over `scans/`, and every
    store page whose box is not its master's. **That gates**: every coordinate on such a
    page is silently out of place."""
    found = audit(refs, root, tick=tick, jobs=jobs)
    rows = space(refs, root, tick, jobs)
    return found + [{"ref": r["ref"], "finding": "space", "gates": True,
                     "detail": f"{r['store']}: {r['box'] or r['detail']} is "
                               + {"render": "the legacy render's space",
                                  "neither": "no space the manifest knows",
                                  "no-entry": "of a page the manifest does not hold",
                                  "unparseable": "why it does not parse"}[r["space"]]}
                    for r in rows if r["space"] != "master"], len(rows)


# --- the swap -----------------------------------------------------------------

def geometry_dependents(root: Path = Path("."), dry: dict | None = None
                        ) -> list[dict]:
    """Everything keyed to the rasters' geometry, and what **this run** would do.

    Composed from what already declares itself, never listed here: the coordinate stores
    are `migrate.STORES`, the painted trees the `raster` farms whose `reads` names
    `scans/`. The `select` farms are links by filename, which a shift does not touch;
    `swap` still takes them, since they live inside `scans/`, and reports them as
    `farms_replaced`.

    Each row says how many files it holds and how many **this run** would touch, `0`
    included; `response` is `—` where that is none.

    `edition/page-img/` and `edition/fig-img/` are absent on purpose and reported by
    `swap` separately (`TOUCHED_UP`): a geometry change makes them stale, but nothing
    mechanical may rewrite an authored image.
    """
    from .migrate import BAND_FILES, DROP_FILES, FIX_STORES, REVIEW_FILES, STORES

    files = (dry or {}).get("files") or []
    moved: dict[str, int] = {}
    held: dict[str, int] = {}
    for f in files:
        store = f.get("store", "")
        held[store] = held.get(store, 0) + 1
        if f["action"] == "migrated":
            moved[store] = moved.get(store, 0) + 1

    def row(dep, kind, n, changes, verb, rebuild=""):
        return {"dependent": dep, "kind": kind, "files": n, "changes": changes,
                "response": verb if changes else "—", "rebuild": rebuild}

    out = [row(st, "coordinates", held.get(st, 0), moved.get(st, 0), "moved")
           for st in dict.fromkeys((*STORES, *FIX_STORES))]
    reviews = (dry or {}).get("reviews") or []
    for name in REVIEW_FILES:
        mine = [r for r in reviews if r["path"].endswith(f"/{name}")]
        out.append(row(f"review/*/{name}", "coordinates", len(mine),
                       sum(r["action"] == "migrated" for r in mine), "moved"))

    bands = {b["path"]: b for b in (dry or {}).get("bands") or []}
    for b in BAND_FILES:
        got = bands.get(b)
        out.append(row(b, "bands", 1 if got else 0,
                       (got or {}).get("bands", 0), "moved"))

    dropped = set((dry or {}).get("dropped") or [])
    for d in DROP_FILES:
        out.append(row(d, "cache", 1 if (root / d).exists() else 0,
                       1 if d in dropped else 0, "dropped",
                       "refilled on next use"))

    for f in farms.FARMS:
        if f.kind == "raster" and farms.SCANS in f.reads:
            n = sum(1 for _ in (root / f.path).iterdir()) \
                if (root / f.path).is_dir() else 0
            out.append(row(f.path, "painted", n, n, "discarded", f.builder))

    # `paths.DERIVED`, never `review/` whole: a review directory also holds the tracked
    # `proposal.json` and `decision.json`, a pass's adjudicated readings.
    for d in paths.DERIVED:
        n = sum(1 for _ in (root / "review").glob(f"*/{d}")) \
            if (root / "review").is_dir() else 0
        out.append(row(f"review/*/{d}", "derived images", n, n, "discarded",
                       "harness lines crops / sheets / zoom"))
    return out


#: Authored images cut from a raster. **Reported, never touched.**
TOUCHED_UP = ("edition/page-img", "edition/fig-img")


def _tree_manifest(tree: Path) -> dict[str, dict]:
    return read_manifest(tree / TREE_MANIFEST)


def swap(tree: Path, root: Path = Path("."), commit: bool = False) -> dict:
    """Install a cut tree, and move everything keyed to its geometry with it.

    The coordinate stores, band ledgers, a cache whose stamp cannot see a raster change,
    the painted farms and the review images all describe pixels in the *old* master's
    space; a tree installed without them puts every box silently off.

    Not one atomic syscall but stage, verify, move, and a receipt: every store's
    translation is computed and digest-checked before anything is written, any refusal
    aborts the whole run with nothing moved, and `data/_migrated.json` records which
    manifest the stores are in. The receipt is needed because a zero shift leaves a page
    byte-identical, so "correctly untouched" and "not yet reached" look the same.
    """
    from . import migrate

    new = _tree_manifest(tree)
    rep: dict = {"swap": {"tree": str(tree), "committed": False},
                 "refusals": [], "shifts": [], "dependents": [],
                 "touched_up": [], "stores": {}}
    if not new:
        rep["refusals"].append({"what": str(tree / TREE_MANIFEST),
                                "why": "no manifest; a tree of rasters with no "
                                       "geometry cannot be placed"})
        return rep
    # A tree must be cut at what the text's manifest says. A tree with no `_dpi` predates the
    # field and was cut at `DPI`, as were the rasters in place where they do not say.
    tree_dpi = manifest_meta(tree / TREE_MANIFEST).get("_dpi", DPI)
    if tree_dpi != text_dpi(root):
        rep["refusals"].append({"what": str(tree / TREE_MANIFEST),
                                "why": f"cut at {tree_dpi} dpi, and this text's "
                                       f"manifest says {text_dpi(root)}"})
        return rep

    old = pdf_images(root)
    # The text may be cut finer than it was: every coordinate is then so many times itself.
    # Never coarser, which would throw away what the finer scan was measured on.
    was = manifest_meta(root / PDF_IMAGES).get("_dpi", DPI) if old else tree_dpi
    factor, left = divmod(tree_dpi, was)
    if left:
        rep["refusals"].append({"what": str(tree / TREE_MANIFEST),
                                "why": f"cut at {tree_dpi} dpi over rasters at {was}, which "
                                       "does not go into it a whole number of times"})
        return rep
    rep["swap"]["factor"] = factor
    plan = migrate.plan(old, new, factor)
    rep["shifts"] = [{"ref": r, "shift": f"{p['shift'][0]},{p['shift'][1]}",
                      "from": "x".join(str(v) for v in p["from"]),
                      "to": "x".join(str(v) for v in p["to"]),
                      "scaled": p["scaled"]}
                     for r, p in sorted(plan.items(), key=lambda kv: parse_ref(kv[0]))
                     if p["shift"] != (0, 0) or p["from"] != p["to"]]

    # The tree must be what its own manifest says. Gating findings only: a tree swapped
    # on a machine without the PDFs is an ordinary state.
    for f in audit(None, root, tree=tree, manifest=new):
        if f["gates"]:
            rep["refusals"].append({"what": f["ref"],
                                    "why": f"{f['finding']}: {f['detail']}"})

    # Always dry-run the migration first: its refusals must stop the move.
    dry = migrate.run(root, refs=None, commit=False, old=old, new=new, factor=factor)
    rep["stores"] = {k: dry.get(k, 0) for k in
                     ("migrated", "already", "aborted", "clamped", "clamped_gt")}
    rep["files"] = [f for f in dry["files"] if f["action"] == "ABORTED"]
    for f in rep["files"]:
        rep["refusals"].append({"what": f"{f.get('store', '')}/{f['ref']}",
                                "why": f["why"]})

    rep["dependents"] = geometry_dependents(root, dry)
    rep["touched_up"] = [{"path": t, "files": len(list((root / t).glob("*")))
                          if (root / t).is_dir() else 0,
                          "note": "authored; re-cut by hand if the geometry moved"}
                         for t in TOUCHED_UP]

    # The headline: whether anything would happen at all, and how much.
    rep["swap"]["pages_shifted"] = len(rep["shifts"])
    rep["swap"]["files_changing"] = sum(d["changes"] for d in rep["dependents"]
                                        if d["kind"] in ("coordinates", "bands"))
    rep["swap"]["files_discarded"] = sum(
        d["changes"] for d in rep["dependents"]
        if d["kind"] in ("painted", "derived images", "cache"))
    rep["swap"]["rasters"] = len(new)
    # The farms inside `scans/` go with it whatever the shift; `views build` remakes them.
    rep["swap"]["farms_replaced"] = sum(
        1 for f in farms.FARMS
        if f.path.startswith(f"{farms.SCANS}/") and (root / f.path).is_dir())

    if not commit or rep["refusals"]:
        return rep

    # --- past this line the stage has been verified; what follows is the move ----
    from . import zones_review
    stood = zones_review.over(root)
    migrate.run(root, refs=None, commit=True, old=old, new=new, factor=factor)
    rep["swap"]["reviews_carried"] = len(zones_review.carry(plan, stood, root))
    # `read_manifest` strips the underscore keys, so `_sources` must be put back: without
    # it `audit` silently loses its check on what the rasters were cut from. Taken from
    # the tree, never recomputed: the digests belong to the run that cut those pixels.
    meta = manifest_meta(tree / TREE_MANIFEST)
    write_manifest({"_about": ABOUT, "_sources": meta.get("_sources", {}),
                    **({"_dpi": meta["_dpi"]} if "_dpi" in meta else {}), **new},
                   root / PDF_IMAGES)

    # The old tree is moved aside, not deleted, until the new one is in place, so a
    # failed move cannot lose both. A symlink is unlinked, **never walked**: a worktree's
    # `scans/` commonly points at the primary checkout's, the real corpus.
    dest = root / farms.SCANS
    aside = None
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.is_dir():
        aside = dest.with_name(f"{dest.name}.swapping.{os.getpid()}")
        dest.rename(aside)
    try:
        shutil.move(str(tree), str(dest))
    except OSError:
        if aside is not None:
            aside.rename(dest)
        raise
    if aside is not None:
        shutil.rmtree(aside)
    (dest / TREE_MANIFEST).unlink(missing_ok=True)

    discarded = []
    for dep in rep["dependents"]:
        if dep["kind"] not in ("painted", "derived images"):
            continue
        pat = dep["dependent"]
        for p in (sorted(root.glob(pat)) if "*" in pat else [root / pat]):
            if p.is_symlink() or p.is_file():
                p.unlink()
            elif p.is_dir():
                shutil.rmtree(p)
            else:
                continue
            discarded.append(str(p.relative_to(root)))
    rep["swap"]["discarded"] = len(discarded)
    rep["swap"]["committed"] = True
    return rep


# --- whole-leaf contact sheets ------------------------------------------------

#: A tile's box, in px. 6 x 4 of these come to ~1870 x 1890, inside the ~1900 x 1960
#: measured as the largest image delivered without being resampled (VERBS.md, `ocr
#: sheets --height`).
SHEET_COLS, SHEET_ROWS = 6, 4
TILE_W, TILE_H = 300, 430
TILE_LABEL_H, TILE_GAP = 28, 10


def leaf_sheets(refs: list[str], root: Path = Path("."), out_dir: Path | None = None,
                tick=None, kinds: dict[str, str] | None = None) -> list[dict]:
    """Tile whole leaves, downscaled, into labelled contact sheets.

    For sorting leaves by what they are (blank, cover, title, prose), never for reading:
    nothing here is legible at type size.

    Each tile is labelled with its ref and what `kinds` calls it, or without one with the
    kind `gt/zones/`'s lists rule it. A sheet is named for its first and last
    ref. A raster missing from `scans/` is a tile saying so, since a gap would move
    every later leaf one tile along.
    """
    from PIL import Image, ImageDraw, ImageFont

    from .figures import FONT_PATH, _sheet_producer

    out_dir = Path(out_dir) if out_dir else paths.leaf_sheets_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype(FONT_PATH, 20)
    except OSError:
        font = ImageFont.load_default()
    kinds = _leaf_kinds(root) if kinds is None else kinds
    per = SHEET_COLS * SHEET_ROWS
    cell_w, cell_h = TILE_W + TILE_GAP, TILE_H + TILE_LABEL_H + TILE_GAP
    rows = []
    for start in range(0, len(refs), per):
        chunk = refs[start:start + per]
        n_rows = -(-len(chunk) // SHEET_COLS)
        sheet = Image.new("RGB", (SHEET_COLS * cell_w + TILE_GAP,
                                  n_rows * cell_h + TILE_GAP), (204, 204, 204))
        draw = ImageDraw.Draw(sheet)
        for i, ref in enumerate(chunk):
            x = TILE_GAP + (i % SHEET_COLS) * cell_w
            y = TILE_GAP + (i // SHEET_COLS) * cell_h
            p = paths.scan_for(ref, root)
            try:
                with Image.open(p) as im:
                    im.draft("RGB", (TILE_W * 2, TILE_H * 2))
                    im = im.convert("RGB")
                    im.thumbnail((TILE_W, TILE_H), Image.Resampling.LANCZOS)
                sheet.paste(im, (x + (TILE_W - im.width) // 2, y))
            except OSError:
                draw.rectangle([x, y, x + TILE_W, y + TILE_H], fill=(255, 255, 255))
                draw.text((x + 10, y + 10), "no raster", fill=(160, 0, 0), font=font)
            kind = kinds.get(ref, "")
            draw.text((x + 2, y + TILE_H + 3), f"{ref}  {kind}".rstrip(),
                      fill=(0, 0, 0), font=font)
            if tick:
                tick()
        name = f"leaves-{chunk[0]}_{chunk[-1]}.png"
        path = out_dir / name
        sheet.save(path, pnginfo=provenance.png_meta(_sheet_producer(
            "harness leaf sheet", "whole leaves tiled for sorting",
            {"scans": str(farms.SCANS), "n": len(chunk), "first": chunk[0], "last": chunk[-1]})))
        rows.append({"sheet": str(path), "first": chunk[0], "last": chunk[-1],
                     "leaves": len(chunk),
                     "ruled": sum(1 for r in chunk if r in kinds)})
    return rows
