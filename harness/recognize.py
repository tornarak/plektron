"""A raster to text in one pass: blot → lines → OCR → `mz/ocr/`.

    gt/ocr/     what a human has been through. Tracked.
    mz/ocr/     what the models emitted. Derived, ignored.

**This module writes `mz/ocr/` and never the ground truth.** A page's text is
`reading accept`'s to write, and the editor's answers'.

## Bare lines, and no zones at all

`blla`'s regions are discarded and nothing replaces them: a page is one unlabelled block
holding every line in geometric order (`flatten_page`). A line's zone is `page_lines`' to
derive by containment against `gt/zones/`; a stored label would go stale when a band is
re-cut. So this pass reads no zone store and records none in its provenance.

## The blotted raster, for both steps

Input is `scans/w-figs-blotted/`, as for `zones predict`, and a page with no blot is
**refused**: artwork raises baselines that are not type. The blot fills the *declared*
figure box and not a pixel more, since body text sits hard against an inset figure
(`1-283`). Captions go with the pictures; they live in `gt/fig/`.

**Every line `blla` finds is kept.** Junk in a draft is visible to the human reading it; a
dropped line is a hole that no detector sees. `lines gaps` and `zones check --ink` ask which
lines and bands disagree.

## What work remains is read off `mz/ocr/`, not off an input

A sweep's worklist is every page that physically exists, less what `predict_skip` leaves
alone.
"""
from __future__ import annotations

import dataclasses
from functools import lru_cache
from pathlib import Path

from . import paths as P
from . import provenance, train
from . import zones as Z
from .atomic import tmp_for
from .layout import (
    page_files,
    px,
    recorded,
    ref_of,
    shared,
    shared_rel,
    stem,
    stem_for,
    workspace_root,
)
from .parallel import capture_stderr as _capture_stderr
from .parallel import failed, gpu_workers, worker_output
from .refs import norm_ref, parse_ref

# `_capture_stderr` keeps its name here: `test_worker_stderr.py` monkeypatches it.

# The machine store and its human counterpart. There is no view over the pair:
# every reader names one of these two.
GTDIR = "gt/ocr"
#: The pages accepted from a model's reading. They train only where `assemble` is asked.
LLMDIR = "llm/ocr"
MZDIR = "mz/ocr"

# Stock blla, named explicitly rather than left to kraken's bundled default, so a
# sha256 can travel in the file.
DEFAULT_SEG_MODEL = "models/blla.mlmodel"
# CATMuS print, large: ~91% on ASCII and **0% of the transcription inventory**, measured
# against a human reading of `1-151`. So `mz/ocr/` is a witness to line geometry and to
# English, and to nothing else: **no Tier-1 form in it is a reading** (docs/pipeline.md).
DEFAULT_REC_MODEL = "models/catmus-print-fondue-large.mlmodel"

# How many of a page's lines go through one forward pass, and how many worker processes
# extract them. Neither matters much: `blla.segment` on one CPU core is ~15 s of a 17 s
# page (`.claude/rules/zones.md`). A page is 30-60 lines, so 16 is a few batches.
#
# No line workers: the pool does not pay for itself, and it needs a real `__main__`, so it
# dies under `python -`.
REC_BATCH = 16
REC_LINE_WORKERS = 0

# Prefixes every line id this pass mints, so a line merged out of context says what made it.
ID_PREFIX = "mz_"

# The label the recognition step is written under, and the one `recognized_by` looks for.
# If the two disagreed, every sweep would recognize every page again.
REC_LABEL = "recognition"


def mz_dir(root: Path = Path(".")) -> Path:
    return root / MZDIR


def alto_for(ref: str, root: Path = Path("."), store: str = MZDIR) -> Path:
    return root / store / f"{stem_for(ref, root)}.xml"


def recognized_by(ref: str, rec_sha: str, root: Path = Path(".")) -> bool:
    """Whether `mz/ocr/` holds this page as read by the recognizer with this sha.

    The step is found by its label, not taken as the file's *last* producer: a rule step
    (`tools/flatten_ocr.py`'s) may follow it. A file with no such step is False.
    """
    p = alto_for(ref, root, MZDIR)
    if not p.exists():
        return False
    return any(s.label == REC_LABEL and s.sha256 == rec_sha
               for s in provenance.read_producers(p))


def presence(refs: list[str], root: Path = Path(".")) -> list[dict]:
    """Per ref: which real stores hold it. `{ref, gt, mz}`, one fixed key set."""
    out = []
    for ref in refs:
        ref = norm_ref(ref)
        out.append({"ref": ref, "gt": alto_for(ref, root, GTDIR).exists(),
                    "mz": alto_for(ref, root, MZDIR).exists()})
    return out


def ocr_refs(root: Path = Path("."), store: str = MZDIR) -> list[str]:
    """Every ref with a page in this store, in (part, scan index) order.

    Deduped by **real path**, as `zones.zone_refs` is.
    """
    out, seen = [], set()
    for p in page_files(root / store, ".xml", root):
        try:
            if not p.exists():          # follows the link: a dangling entry is not a page
                continue
            real = p.resolve()
        except OSError:
            continue
        if real in seen:
            continue
        seen.add(real)
        try:
            out.append(ref_of(p.stem, root))
        except ValueError:
            continue
    return sorted(set(out), key=parse_ref)


def load_recognizer(model_path: str | Path = DEFAULT_REC_MODEL,
                    root: Path = Path("."), device: str = "cpu"):
    """The recognition model, plus the sha256 that travels in every file.

    **`kraken.tasks.RecognitionTaskModel`, not `rpred.rpred`**, which kraken removes in 8,
    which takes one line per forward pass, and which cannot take the bare model
    `load_models` returns.

    `device` is unused: placement is the inference config's, per call.
    """
    from kraken.models.loaders import load_models
    from kraken.tasks import RecognitionTaskModel

    p = _model_path(model_path, root)
    return RecognitionTaskModel(load_models(str(p))), Z._model_sha256(p)


def _model_path(model_path: str | Path, root: Path) -> Path:
    p = Path(model_path)
    if not p.is_absolute():
        p = shared(root, p)
    if not p.exists():
        raise FileNotFoundError(
            f"no recognition model at {p}. `models/` carries stock CATMuS print "
            f"(large and tiny); {DEFAULT_REC_MODEL} is the default.")
    return p


def recognizer_sha(model_path: str | Path = DEFAULT_REC_MODEL,
                   root: Path = Path(".")) -> str:
    """The sha256 a page written by this recognizer records — **without loading
    it**, so a sweep can decide its worklist first."""
    return Z._model_sha256(_model_path(model_path, root))


def _fabric_placement(dev: str) -> tuple[str, object]:
    """A torch device string as Lightning Fabric's `(accelerator, devices)`.

    kraken hands `config.device` straight to `Fabric(devices=...)`, which wants `"auto"`,
    an int count or a list of indices; `"cuda:0"` fails there with `invalid literal for
    int()`. The rest of this module speaks torch's spelling, as `blla.segment` does.
    """
    if dev.startswith("cuda"):
        _, _, idx = dev.partition(":")
        return "gpu", [int(idx)] if idx else "auto"
    return "cpu", "auto"


@lru_cache(maxsize=4)
def _resolve_device(device: str) -> str:
    """Cached: `torch.cuda.is_available()` initializes CUDA and costs ~1 s."""
    if device != "auto":
        return device
    try:
        import torch
        return "cuda:0" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


#: The page shape's version, which the rule step `tools/flatten_ocr.py` appends
#: records. Bump it if `flatten_page` ever changes what it writes.
FLATTEN_VERSION = 1


def block_id(ref: str) -> str:
    """The one block a flattened page holds. Not `mz_`-prefixed: it is the page's shape,
    not a pass's finding. Starts with a letter because an ALTO `ID` is an `xs:ID`."""
    return f"text_{norm_ref(ref)}"


def flatten_page(alto, ref: str) -> bool:
    """One unlabelled `TextBlock` holding every `TextLine`, in document order.

    `alto` is a parsed tree's root element, edited in place; returns whether anything
    changed. The one definition of the page shape, for `predict` and
    `tools/flatten_ocr.py`.

    **Document order and line ids must not change.** `page_lines` assigns `index` from the
    order, and `proposal.json`/`decision.json` are keyed on that, so a line that moved
    would silently re-key every adjudication on the page.

    The block's rectangle is the union of its lines', and it carries no label (module
    docstring). `<Tags>` keeps every `OtherTag` something still references, such as
    kraken's line type, and loses the rest.
    """
    ps = alto.find(".//{*}PrintSpace")
    if ps is None:
        return False
    want = block_id(ref)
    lines = list(alto.iter("{*}TextLine"))
    blocks = list(ps.iter("{*}TextBlock"))
    if (len(blocks) == 1 and blocks[0].get("ID") == want
            and blocks[0].get("TAGREFS") is None
            and all(ln.getparent() is blocks[0] for ln in lines)):
        return False

    from lxml import etree

    from .ns import ALTO_NS
    tb = etree.Element(f"{{{ALTO_NS}}}TextBlock", {"ID": want})
    boxes = [tuple(int(float(ln.get(k))) for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT"))
             for ln in lines if all(ln.get(k) for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT"))]
    if boxes:
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        x1 = max(b[0] + b[2] for b in boxes)
        y1 = max(b[1] + b[3] for b in boxes)
        for k, v in (("HPOS", x0), ("VPOS", y0), ("WIDTH", x1 - x0), ("HEIGHT", y1 - y0)):
            tb.set(k, str(v))
    for ln in lines:                    # moving an element re-parents it; order kept
        tb.append(ln)
    for b in blocks:
        parent = b.getparent()
        if parent is not None:
            parent.remove(b)
    ps.append(tb)

    tags = alto.find(".//{*}Tags")
    if tags is not None:
        used = set()
        for el in alto.iter():
            if el.get("TAGREFS"):
                used.update(el.get("TAGREFS").split())
        for t in list(tags):
            if t.get("ID") not in used:
                tags.remove(t)
    return True


# Type in no line, for a book whose rows are joined: `missed_words`. Pixels at 300 dpi.
# A letter's height and width; the most that can stand between two letters of a word; what
# a lone mark must measure to be a letter (`I`) and no comma or speck, which reach 21; and
# the air a line's own box carries, so that a word's centre is its row's.
_LETTER_H, _LETTER_W, _LETTER_GAP, _LONE_H, _WORD_PAD = (12, 70), (5, 80), 22, 22, 8


def missed_words(ink, lines: list, x0: int, x1: int, scale: float = 1.0) -> list[tuple]:
    """The boxes of words between `x0` and `x1` that no line's outline holds.

    The segmenter misses a short word set alone (`it`, `is`, `my` in a row of gloss), and
    `lines gaps` cannot say so: the lines above and below leave less of it bare than
    `MIN_BAND_H`.
    """
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy import ndimage
    held = Image.new("1", (ink.shape[1], ink.shape[0]))
    pen = ImageDraw.Draw(held)
    for ln in lines:
        if ln.boundary and len(ln.boundary) > 2:
            pen.polygon([tuple(p) for p in ln.boundary], fill=1)
    marks, n = ndimage.label(ink, structure=np.ones((3, 3)))
    every = range(1, n + 1)
    total = ndimage.sum(ink, marks, every)
    inside = ndimage.sum(np.asarray(held) & ink, marks, every)
    words: list[list] = []
    for (ys, xs), a, b in sorted(zip(ndimage.find_objects(marks), total, inside, strict=True),
                                 key=lambda m: m[0][1].start):
        h, w = ys.stop - ys.start, xs.stop - xs.start
        if (b >= 0.3 * a or not _LETTER_H[0] * scale <= h <= _LETTER_H[1] * scale
                or not _LETTER_W[0] * scale <= w <= _LETTER_W[1] * scale
                or xs.start < x0 or xs.stop > x1):
            continue
        for q in words:
            if xs.start - q[2] < _LETTER_GAP * scale and ys.start < q[3] and ys.stop > q[1]:
                q[1:] = min(q[1], ys.start), max(q[2], xs.stop), max(q[3], ys.stop), q[4] + 1
                break
        else:
            words.append([xs.start, ys.start, xs.stop, ys.stop, 1])
    pad = round(_WORD_PAD * scale)
    return [(a - pad, b - pad, c + pad, d + pad) for a, b, c, d, letters in words
            if letters > 1 or d - b >= _LONE_H * scale]


def _outline(row: list) -> list[tuple[int, int]]:
    """One closed outline round a row's pieces, a thread across each gap."""
    from itertools import pairwise

    from shapely import LineString, Polygon, make_valid, unary_union
    parts = [make_valid(Polygon([tuple(p) for p in ln.boundary])) for ln in row]
    # From inside one piece to inside the next: a thread that only met their edges could
    # part from them when the corners are rounded.
    threads = [LineString([a.representative_point(), b.representative_point()]).buffer(3)
               for a, b in pairwise(parts)]
    whole = unary_union([*parts, *threads])
    return [(round(x), round(y)) for x, y in whole.exterior.coords]


def box_line(box: tuple[int, int, int, int]):
    """A line the size of a box, for a word the segmenter missed."""
    from kraken.containers import BaselineLine
    a, b, c, d = box
    return BaselineLine(id="", baseline=[(a, d - _WORD_PAD), (c, d - _WORD_PAD)],
                        boundary=[(a, b), (c, b), (c, d), (a, d), (a, b)])


def join_rows(lines: list, x0: int) -> list:
    """The lines with each printed row's pieces made one, for a book that asks for it
    (`zones_config.joins_rows`): the segmenter ends a line at a wide gap, and a gloss is
    set under its words with little else.

    What stands in the margin, its middle left of the column's edge `x0`, joins no row.
    """
    from .textlayer import row_groups
    frags, out = [], []
    for ln in lines:
        if not ln.boundary or not ln.baseline:
            out.append(ln)
            continue
        xs, ys = zip(*ln.boundary, strict=True)
        if (min(xs) + max(xs)) / 2 < x0:
            out.append(ln)
        else:
            frags.append({"line": ln, "box": (min(xs), min(ys), max(xs), max(ys))})
    for group in row_groups(frags):
        row = [f["line"] for f in group]
        out.append(row[0] if len(row) == 1 else dataclasses.replace(
            row[0], baseline=[tuple(p) for ln in row for p in ln.baseline],
            boundary=_outline(row)))
    return out


def predict(ref: str, root: Path = Path("."), seg_net=None, seg_sha: str = "",
            rec_net=None, rec_sha: str = "",
            seg_model: str | Path = DEFAULT_SEG_MODEL,
            rec_model: str | Path = DEFAULT_REC_MODEL,
            device: str = "auto", batch_size: int = REC_BATCH,
            line_workers: int = REC_LINE_WORKERS) -> dict:
    """Segment lines, recognize them, and write ALTO into `mz/ocr/`: `kept` says why not, or
    what is odd about it (`fixes.settle`), and `unfit` how many fixes no longer fit.

    A loaded model may be passed in, but then its sha must come with it: an empty
    `sha256` in the file would read as recorded and say nothing.
    """
    # The refusal precedes the imports: `from kraken import ...` pulls in torch, ~1.9 s.
    ref = norm_ref(ref)
    blot = Z.blot_dir(root) / f"{stem_for(ref, root)}.png"
    if not blot.exists():
        raise FileNotFoundError(
            f"no blotted raster for {ref} at {blot} — run `harness views build w-figs-blotted` "
            "first. Falling back to `scans/` would put a page in the store whose "
            "lines were found under different conditions from every other one, "
            "with nothing in the file saying so.")

    from kraken import blla, serialization
    from kraken.configs import RecognitionInferenceConfig
    from PIL import Image

    if seg_net is None:
        seg_net, seg_sha = Z.load_segmenter(seg_model, root)
    elif not seg_sha:
        raise ValueError("predict(seg_net=...) needs the model's sha256 too")
    if rec_net is None:
        rec_net, rec_sha = load_recognizer(rec_model, root, _resolve_device(device))
    elif not rec_sha:
        raise ValueError("predict(rec_net=...) needs the model's sha256 too")
    dev = _resolve_device(device)

    with Image.open(blot) as src:
        page = src.convert("RGB")
    size = page.size

    seg = blla.segment(page, model=seg_net, device=dev)

    from .columns import cut
    whole = list(seg.lines or [])
    found, joined = cut(whole, ref, root), None
    cfg = Z.zc.load_config(root)
    if Z.zc.joins_rows(cfg, ref):
        columns = Z.measure_frame(ref, root, cfg)["columns"]
        # A page set in columns has rows that are not one line.
        if len(columns) == 1:
            from .lines import ink_mask
            window, scale = columns[0], px(root, 1000) / 1000
            missed = missed_words(ink_mask(page), found, window["x0"], window["x1"], scale)
            joined = join_rows(found + [box_line(w) for w in missed], window["x0"])

    # Document order is geometric: down the page, then across. It is *not* reading order
    # on a two-column or footnoted page, and nothing downstream may assume it is, of
    # either store; `page_lines` sorts by `reading_order`.
    def sort_key(ln):
        pts = ln.baseline or ln.boundary or [(0, 0)]
        return (min(p[1] for p in pts), min(p[0] for p in pts))

    lines = [dataclasses.replace(ln, regions=[], id=f"{ID_PREFIX}{ref}_l{i}")
             for i, ln in enumerate(sorted(found if joined is None else joined, key=sort_key), 1)]

    bound = dataclasses.replace(seg, lines=lines, regions={},
                                imagename=f"{stem_for(ref, root)}.png")
    # **The records are what gets serialized, not the lines with `text` set on them**:
    # `serialization.serialize` reads `record.prediction` and nothing else, and a
    # `BaselineLine` carrying `text` gives `CONTENT=""` with no error. The records keep the
    # `id` and `regions` set above.
    #
    # `no_legacy_polygons` must be set: by default the config takes the slow polygon path.
    accel, devices = _fabric_placement(dev)
    how = RecognitionInferenceConfig(
        batch_size=batch_size, num_line_workers=line_workers,
        no_legacy_polygons=True, accelerator=accel, device=devices)
    records = list(rec_net.predict(page, bound, how))
    text = [r.prediction or "" for r in records]

    # Two models, so two producers, in the order they acted.
    kv = provenance.kraken_version()
    steps = [
        provenance.kraken_step(provenance.Producer(
            step="harness lines predict", label="baseline segmentation",
            kind="model", version=kv, model=recorded(root, seg_model), sha256=seg_sha,
            device=dev,
            inputs={"raster": f"{Z.BLOTDIR}/{stem_for(ref, root)}.png"}),
            ident="harness-ocr-predict-lines"),
        *([] if len(found) == len(whole) else [provenance.kraken_step(provenance.Producer(
            step="harness lines predict", label="lines cut between the columns", kind="rule",
            version="1", inputs={"lines_found": len(whole), "lines_cut": len(found)}),
            ident="harness-ocr-predict-columns")]),
        *([] if joined is None else [provenance.kraken_step(provenance.Producer(
            step="harness lines predict", label="rows joined", kind="rule", version="1",
            inputs={"lines_found": len(found), "words_missed": len(missed),
                    "lines_joined": len(joined)}),
            ident="harness-ocr-predict-rows")]),
        provenance.kraken_step(provenance.Producer(
            step="harness lines predict", label=REC_LABEL,
            kind="model", version=kv, model=recorded(root, rec_model), sha256=rec_sha,
            device=dev), ident="harness-ocr-predict-text"),
    ]
    # **`sub_line_segmentation=False` because this store must be shaped like `gt/ocr/`**,
    # one `<String CONTENT>` per `TextLine`: `accept` copies this skeleton. The
    # default, True, writes a `<String>` per word and a `<Glyph>` per character.
    xml = serialization.serialize(
        dataclasses.replace(bound, lines=records),
        image_size=size, template="alto", processing_steps=steps,
        sub_line_segmentation=False)

    # Whatever kraken's template does with region-less lines, the page on disk is one
    # unlabelled block.
    from lxml import etree
    tree = etree.fromstring(xml.encode("utf-8"))
    flatten_page(tree, ref)
    from .fixes import settle, unfit
    goes, said = settle(tree, ref, root)
    if not goes:
        return {"ref": ref, "path": str(alto_for(ref, root, MZDIR)), "lines": len(lines),
                "chars": 0, "unfit": 0, "kept": said}
    xml = etree.tostring(tree, xml_declaration=True, encoding="UTF-8",
                         pretty_print=True).decode("utf-8")

    out = mz_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    dest = alto_for(ref, root, MZDIR)
    tmp = tmp_for(dest)
    tmp.write_text(xml, encoding="utf-8")
    tmp.replace(dest)

    chars = sum(len(t) for t in text)
    return {"ref": ref, "path": str(dest), "lines": len(lines), "chars": chars,
            "unfit": len(unfit(ref, root)), "kept": said}


#: The one refusal of `predict_skip` that is a page not done, so the command fails on it.
NO_BLOT = "no blot (run `harness views build w-figs-blotted`)"


def predict_skip(ref: str, root: Path = Path("."), force: bool = False,
                 single: bool = False, rec_sha: str = "") -> str:
    """Why this page should not be recognized, or `""` to go ahead.

    - **a page ruled `exempt` is refused**, `force` or not, unless `single` (a ref named on
      the command line): a recognized plate would look like any other reading;
    - **a page imported from the PDF's text layer is kept unless `force`**;
    - **a page with no blot is refused**, since `predict` reads nothing else;
    - **a page this recognizer has already read is kept unless `force`.** The test is the
      sha the file records, not the file's existence, so a store written by two models
      does not look finished.
    """
    if not single and Z.is_exempt(ref, root):
        return "ruled not a text page"
    # The PDF's own text layer is a different witness and the better reading; a sweep
    # must not replace it in silence.
    from .textlayer import imported
    if not force and imported(ref, root):
        return "imported from the PDF's text layer (`lines import`)"
    if not (Z.blot_dir(root) / f"{stem_for(ref, root)}.png").exists():
        return NO_BLOT
    if not force and recognized_by(ref, rec_sha, root):
        return "already recognized by this model"
    return ""


def predict_all(root: Path = Path("."), refs: list[str] | None = None,
                seg_model: str | Path = DEFAULT_SEG_MODEL,
                rec_model: str | Path = DEFAULT_REC_MODEL,
                device: str = "auto", force: bool = False,
                named: bool = False, jobs: int | None = None, tick=None) -> dict:
    """Recognize over a work-list, or over every page that physically exists.

    What is skipped and why is `predict_skip`'s. A sweep is **resumable**: run it again and
    it picks up what this recognizer has not read, off `mz/ocr/`'s own provenance.

    Both models load once **per worker**. The pages run in parallel processes because the
    segmenter is CPU work on one core (`.claude/rules/zones.md`); `jobs=1` stays in this
    process.

    **`named` is `predict_skip`'s `single`**: a ref a human typed means that page even if
    it is ruled exempt. A corpus sweep leaves it off.
    """
    if refs is None:
        refs = P.all_scans(root)
    refs = [norm_ref(r) for r in refs]

    # The work-list is decided before either model is loaded, so re-running a finished
    # sweep is cheap.
    rec_sha = recognizer_sha(rec_model, root)
    todo, skipped = [], []
    for ref in refs:
        why = predict_skip(ref, root, force, single=named, rec_sha=rec_sha)
        (skipped.append({"ref": ref, "why": why}) if why else todo.append(ref))

    done, failures, chatter = [], [], {"stderr_lines": 0, "stderr_log": ""}
    if todo:
        n = predict_workers(jobs, len(todo))
        if n == 1:
            dev = _resolve_device(device)
            seg_net, seg_sha = Z.load_segmenter(seg_model, root)
            rec_net, rec_sha = load_recognizer(rec_model, root, dev)
            from .parallel import ptrack
            for ref in ptrack(todo, tick):
                # One page that cannot be read is a row, not the end of the run.
                try:
                    done.append(predict(ref, root, seg_net, seg_sha, rec_net, rec_sha,
                                        seg_model, rec_model, dev))
                except Exception as e:                           # noqa: BLE001
                    failures.append(failed(ref, e))
        else:
            done, failures, chatter = _predict_pool(todo, n, root, seg_model,
                                                    rec_model, device, tick)
    return {"predicted": len(done), "failed": len(failures), "skipped": len(skipped),
            "workers": predict_workers(jobs, len(todo)) if todo else 0,
            "lines": sum(d["lines"] for d in done),
            **chatter,
            "pages": done, "failures": failures, "skips": skipped}


# The models a worker process loads once, then keeps. Module-level because a
# `spawn`ed worker has to reach them by import rather than by closure.
_WORKER: dict = {}


# kraken raises this once per recognition call. It is a property of the pinned
# `models/blla.mlmodel`, not of any page (`VERBS.md`, `lines predict`). Filtered in the pool's
# workers alone: a child's stderr goes straight to the terminal and breaks the progress
# bar, where rich catches the serial path's (`.claude/rules/zones.md`). Defined in `zones`,
# which filters it too and may not import this module.
POLYGON_WARNING = Z.POLYGON_WARNING


def _worker_init(root: Path, seg_model, rec_model, device: str,
                 log_dir=None) -> None:
    import warnings

    # **Both of these must run before the models load**: kraken and torch both write to
    # stderr during a load.
    if log_dir is not None:
        _capture_stderr(log_dir)
    # By message, not by category, so a warning nobody has seen yet still reaches the
    # capture file, which is otherwise empty.
    warnings.filterwarnings("ignore", message=POLYGON_WARNING)

    dev = _resolve_device(device)
    seg_net, seg_sha = Z.load_segmenter(seg_model, root)
    rec_net, rec_sha = load_recognizer(rec_model, root, dev)
    _WORKER.update(root=root, dev=dev, seg_net=seg_net, seg_sha=seg_sha,
                   rec_net=rec_net, rec_sha=rec_sha,
                   seg_model=seg_model, rec_model=rec_model)


#: How often a page is tried again where the card was full, and the seconds between.
FULL = (20, 15)


def _when_there_is_room(page, tries: int = FULL[0], wait: float = FULL[1]):
    """`page()`, tried again where the graphics card was full. That is no fault of the page's:
    another program has the card, and a run that went on failed 238 pages in a row in the time
    it takes to read two (2027-01-01). What torch keeps for itself goes back after every page,
    or the one who waits is waiting for us."""
    import time

    import torch
    for left in range(tries, -1, -1):
        try:
            return page()
        except torch.OutOfMemoryError:
            if not left:
                raise
        finally:
            torch.cuda.empty_cache()                    # nothing, where there is no card
        time.sleep(wait)


def _worker_predict(ref: str) -> dict:
    w = _WORKER
    return _when_there_is_room(lambda: predict(
        ref, w["root"], w["seg_net"], w["seg_sha"], w["rec_net"], w["rec_sha"],
        w["seg_model"], w["rec_model"], w["dev"]))


def _predict_pool(todo, n, root, seg_model, rec_model, device,
                  tick=None) -> tuple[list[dict], list[dict], dict]:
    """`todo` across `n` processes, each loading the models once: the pages read, the
    pages that failed, and what the workers wrote to stderr.

    A page's own error is a row; the pool dying (`BrokenExecutor`: a worker killed,
    or the models not loading in it) is raised, since then no page was asked.

    **Processes, not the thread pool the raster sweeps use**: the segmenter holds the GIL
    for much of its time (2.8x with 4 processes, 1.8x with 4 threads).

    **`spawn`, not fork.** A forked child inherits a CUDA context it cannot use.

    Results come back in `todo` order; `as_completed`, not `ex.map`, so that `tick` can
    report as pages finish.
    """
    import multiprocessing as mp
    import tempfile
    from concurrent.futures import BrokenExecutor, ProcessPoolExecutor, as_completed

    results: list = [None] * len(todo)
    failures = []
    log_dir = Path(tempfile.mkdtemp(prefix="harness-predict-"))
    with ProcessPoolExecutor(
            max_workers=n, mp_context=mp.get_context("spawn"),
            initializer=_worker_init,
            initargs=(root, seg_model, rec_model, device, log_dir)) as ex:
        futures = {ex.submit(_worker_predict, r): i for i, r in enumerate(todo)}
        for done, fut in enumerate(as_completed(futures), 1):
            i = futures[fut]
            try:
                results[i] = fut.result()
            except BrokenExecutor:
                raise
            except Exception as e:                               # noqa: BLE001
                failures.append((i, failed(todo[i], e)))
            if tick:
                tick(todo[i], done, len(todo))
    return ([r for r in results if r is not None],
            [f for _, f in sorted(failures, key=lambda f: f[0])],
            worker_output(log_dir))


def predict_workers(jobs: int | None, n_pages: int) -> int:
    """How many processes this sweep will use: `parallel.gpu_workers`, under the name
    `harness/README.md` and `VERBS.md` cite."""
    return gpu_workers(jobs, n_pages)


# ==========================================================================
# Training a recognizer on the keyed corpus
# ==========================================================================
#
# A `TextLine` of `gt/ocr/`, its polygon and its ratified `CONTENT`, is a line image paired
# with its transcription, which is all a CTC recognizer needs. The stock model fails
# systematically here: the transcription inventory, Cyrillic, superscript footnote markers
# and curly quotes. `.claude/skills/train-ocr/` has the loop.
#
# Nothing here trains anything. `assemble` lays out the directory and reports the
# invocation; a run holds the GPU for hours and belongs in the operator's own terminal.

#: From `train.OCR`, the track record. `data/` is the training set, its two page lists and
#: the compiled datasets; `model/` holds a run's checkpoints, apart so that a glob over the
#: training set cannot pick one up.
WORKDIR = train.OCR.workdir
DATADIR = train.OCR.datadir
RUNDIR = train.OCR.rundir
MODELDIR = train.OCR.modeldir
MODEL_NAME = train.OCR.model_name
INSTALLED_MODEL = train.OCR.default_model

#: The split marks live in the store they divide, and `figures`' helpers read and write
#: them for every track.
SPLIT_STORE = train.OCR.split_store


def rec_splits(root: Path = Path(".")) -> dict[str, str]:
    """`{ref: "train"|"eval"}` over `gt/ocr/_train.lst` and `_eval.lst`."""
    from .figures import load_splits
    return load_splits(root, SPLIT_STORE)


def remark_eval(root: Path = Path("."), fraction: float = 0.10,
                commit: bool = False) -> dict:
    """Mint or extend the recognizer's train/eval split over `gt/ocr/`.

    **The unit is the page, never the line.** kraken's own `-p/--partition` divides the
    pooled *line* set, and lines off one leaf share its ink, wear and bleed-through, so the
    held-out score would come out falsely high. Naming an evaluation set (`-e`) turns
    `--partition` off, and `assemble` always does.

    Additive, stratified per part, and spread, as `zones.remark_eval` is. **A mark already
    made is never moved**, or the held-out set stops being held out.

    The fraction is 0.10 and not the segmenters' 0.20 because this track scores lines: a
    tenth of the pages is already ~3000 of them.
    """
    from .figures import set_split
    from .zones import _spread

    seen = rec_splits(root)
    universe = ocr_refs(root, GTDIR)
    fresh = [r for r in universe if r not in seen]

    by_part: dict[str, list[str]] = {}
    for r in fresh:
        by_part.setdefault(r.split("-")[0], []).append(r)
    picked: set[str] = set()
    for _part, refs in by_part.items():
        picked.update(_spread(refs, int(round(len(refs) * fraction))))

    plan = {r: ("eval" if r in picked else "train") for r in fresh}
    out = {
        "keyed_pages": len(universe),
        "already_marked": len(seen),
        "newly_marked": len(plan),
        "to_eval": sum(1 for v in plan.values() if v == "eval"),
        "committed": commit,
    }
    if not commit:
        out["preview"] = "nothing written — pass --commit"
        return out
    for ref, split in plan.items():
        set_split(ref, split, root, SPLIT_STORE)
    return out




#: The invocations `assemble` reports. **Every flag was verified against `ketos --help` and
#: kraken 7.0.3's own source**; verify again after an upgrade. The traps:
#:
#: - **`-u NFD`.** `ketos` applies no normalization unless told to, and two spellings of
#:   one glyph would become two codec entries. **Never `NFKC`/`NFKD`**: they destroy `ᵋ`
#:   U+1D4B and `˙` U+02D9, inventory glyphs this model exists to learn.
#: - **`--resize union`** keeps every codepoint the base model reads and appends ours. The
#:   default, `fail`, stops on the inventory; `new` throws the English competence away.
#:   The help also advertises `add` and `both`, and both crash.
#: - **Compiled to binary first**: `-f alto` re-extracts every line polygon on every epoch.
#: - **`-s` is group-level and means the seed**; on `ketos train` it means `--spec`. `-d`
#:   and `--workers` are group-level too; without `--workers` kraken loads with one.
COMPILE_CMD = (
    "uv run ketos compile -f alto --linetype baselines"
    " -F {work}/{split}.lst -o {work}/{split}.arrow"
)
TRAIN_CMD = (
    "uv run ketos -s 42 -d {device} --workers {workers} train"
    " -f binary -u NFD{load}"
    " {work}/train.arrow -e {work}/eval.mft"
    " -o {out} --augment -B {batch}{rate}{stop}"
)
#: When a run ends. No `-N` beside `-q early`: kraken reads it only under `fixed`.
STOP_EARLY = " -q early --min-epochs 10 --lag 5"
STOP_FIXED = " -q fixed -N {epochs}"
#: For going on from our own model on the book it learnt from. At kraken's 0.001 its score went up and down for ten
#: epochs (run 2); at this it rose in the first and held (run 3). From CATMuS, kraken's.
GO_ON_RATE = " -r 0.0001"
TEST_CMD = (
    "uv run ketos -d {device} --workers {workers} test"
    " -f binary -u NFD -m {model} -e {work}/eval.mft"
)


#: Fixed, so two runs of `assemble --right-lines N` lay out one training set.
SAMPLE_SEED = 42


def _taught_by(root: Path) -> str:
    """The text the installed model was trained on last, as its manifest names it."""
    import json
    at = shared(root, INSTALLED_MODEL).with_suffix(".json")
    return json.loads(at.read_text(encoding="utf-8")).get("text", "") if at.exists() else ""


def _raw_lines(p: Path) -> dict[str, str]:
    """A page's text by line id, NFD and otherwise as the file has it.

    Not `lines._line_text`, which folds CATMuS's `¬` into the printed hyphen: here that is
    a mistake to train out.
    """
    import unicodedata

    from lxml import etree
    return {tl.get("ID"): unicodedata.normalize("NFD", " ".join(
                s.get("CONTENT") or "" for s in tl.iter("{*}String"))).strip()
            for tl in etree.parse(str(p)).iter("{*}TextLine")}


def _right_lines_dropped(refs: list[str], keep: int,
                         root: Path) -> tuple[dict[str, set[str]], str]:
    """The lines `mz/ocr/` already had right, less `keep` of them: `{ref: ids}`.

    With it, the models that read those drafts. A line with no draft is not in it: nothing
    says it was read right.
    """
    import random

    right: list[tuple[str, str]] = []
    models: set[str] = set()
    for ref in refs:
        mz = alto_for(ref, root, MZDIR)
        if not mz.exists():
            continue
        models |= {s.model for s in provenance.read_producers(mz)
                   if s.label == REC_LABEL and s.model}
        draft = _raw_lines(mz)
        right += [(ref, i) for i, text in _raw_lines(alto_for(ref, root, GTDIR)).items()
                  if text and draft.get(i) == text]
    kept = set(random.Random(SAMPLE_SEED).sample(right, min(keep, len(right))))
    dropped: dict[str, set[str]] = {}
    for ref, i in right:
        if (ref, i) not in kept:
            dropped.setdefault(ref, set()).add(i)
    return dropped, " ".join(sorted(models))


#: The share of a book only a model has read that is held out, drawn by the page's name. Such
#: a page carries no split mark: marks are in `gt/`.
HELD_OUT = 0.15


def _trainable(root: Path, unreviewed: bool) -> dict[str, tuple[str, str | None]]:
    """`{ref: (store, split)}` over the pages a run may use: the checked ones by their marks
    and, where asked for, those only a model has read."""
    from .readings import draw
    marks = rec_splits(root)
    out = {r: (GTDIR, marks.get(r)) for r in ocr_refs(root, GTDIR)}
    if unreviewed:
        for r in ocr_refs(root, LLMDIR):
            out.setdefault(r, (LLMDIR, "eval" if draw(r, "text held out", root) < HELD_OUT
                               else "train"))
    return dict(sorted(out.items(), key=lambda kv: parse_ref(kv[0])))


def _lent(name: str, share: float, root: Path,
          unreviewed: bool) -> tuple[Path, dict[str, str]]:
    """`(book, {ref: store})`: this share of the pages another book of the workspace trains
    on, the same ones on every run, and none it holds out."""
    from .readings import draw
    from .textlayer import LABEL as TEXT_LAYER
    book = (workspace_root(root) or Path(root)) / name
    if book.resolve() == Path(root).resolve() or not (book / "project.json").is_file():
        raise ValueError(f"no book {name!r} beside this one")
    refs = {r: st for r, (st, split) in _trainable(book, unreviewed).items()
            if split == "train" and draw(r, "text lent", book) < share}
    if any(s.label == TEXT_LAYER for r, st in refs.items()
           for s in provenance.read_producers(alto_for(r, book, st))):
        raise ValueError(f"{name}'s lines are cut as its PDF's text layer has them, and only "
                         "its own run fits them to the ink")
    return book, refs


def gloss_rows(ref: str, root: Path, store: str) -> set[str]:
    """The lines of small type that translate the row above, by id: in a band that holds a
    line its reader called native for the most part, the lines that are not."""
    import json

    from .lines import page_lines
    said = root / "review" / ref / "proposal.json"
    if not said.is_file():
        return set()
    native = {int(i): str(x.get("native") or "").split() for i, x in
              json.loads(said.read_text(encoding="utf-8")).get("lines", {}).items()}
    bands = [z for z in Z.read_zones(ref, root) or Z.read_zones(ref, root, store="llm/zones")
             if z["label"] == "MainZone-Other"]
    held: dict[int, list[tuple[str, bool]]] = {}
    for rec in page_lines(alto_for(ref, root, store), root, ref):
        mid, words = rec["vpos"] + rec["height"] / 2, (rec.get("text") or "").split()
        for n, z in enumerate(bands):
            if words and z["y0"] <= mid < z["y1"]:
                held.setdefault(n, []).append(
                    (rec["line_id"], 2 * len(native.get(rec["index"], ())) >= len(words)))
    return {i for rows in held.values() if any(n for _, n in rows) for i, n in rows if not n}


def _write_without(src: Path, dst: Path, ids: set[str]) -> None:
    """A copy of an ALTO page less the named lines."""
    from lxml import etree
    tree = etree.parse(str(src))
    for tl in list(tree.iter("{*}TextLine")):
        if tl.get("ID") in ids:
            tl.getparent().remove(tl)
    dst.unlink(missing_ok=True)         # never through a link into the store
    tree.write(str(dst), encoding="UTF-8", xml_declaration=True)


#: How many letters astray (`linefit.astray`) a line's words may lie from its ink and be
#: trained on. Over the Materials the median is 0.3; every box known to be a line off is
#: past 2, with 6% of the lines, most of them page heads whose text is in two boxes.
ASTRAY = 2.0


def overlaid(line_id: str, box, said: list[tuple]) -> bool:
    """Whether another line's box lies over this one's, as where a page head came in two:
    `said` is `(id, box)` of every line with text."""
    x0, y0, x1, y1 = box
    return any(j != line_id and min(x1, b[2]) - max(x0, b[0]) > 0
               and min(y1, b[3]) - max(y0, b[1]) > .4 * min(y1 - y0, b[3] - b[1])
               for j, b in said)


def _fit_page(job: tuple[str, str]) -> tuple[dict, list[tuple[str, str, str]]]:
    """A text layer's page with its lines fitted to the ink: `{id: Fit}` for those to train
    on, and `(id, why, text)` for those left out."""
    from lxml import etree

    from .figures import _scale_for
    from .linefit import astray, fit
    from .lines import ink_mask
    xml, blot = job
    tree = etree.parse(xml)
    ink = ink_mask(blot)
    if _scale_for(tree.find(".//{*}Page"), ink.shape[::-1]) != (1.0, 1.0):
        raise ValueError(f"{xml}: not in its raster's own pixels")
    recs = []
    for tl in tree.iter("{*}TextLine"):
        x, y, w, h = (int(float(tl.get(k))) for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT"))
        recs.append((tl.get("ID"), (x, y, x + w, y + h), " ".join(
            s.get("CONTENT") or "" for s in tl.iter("{*}String")).strip()))
    fits = fit(ink, [box for _, box, _ in recs])
    said = [(i, b, t, f) for (i, b, t), f in zip(recs, fits, strict=True) if t]
    boxed = [(i, b) for i, b, _, _ in said]
    why: list[str | None] = []
    for i, box, text, line in said:
        off = None if line is None else astray(ink, line, text)
        why.append("no letters of its own" if line is None
                   else "under another line's box" if overlaid(i, box, boxed)
                   else "words not where the ink's are" if (off or 0) > ASTRAY
                   else "" if off is not None else None)
    # A line too short to tell stands or falls with those beside it: the boxes of a whole
    # block of notes can be a line off together.
    good, left = {}, []
    for k, (i, _, text, line) in enumerate(said):
        said_no = why[k] if why[k] is not None else next(
            ("beside such a line" for n in (k - 1, k + 1) if 0 <= n < len(said)
             and why[n] in ("no letters of its own", "words not where the ink's are")), "")
        if said_no:
            left.append((i, said_no, text))
        else:
            good[i] = line
    return good, left


def _write_fitted(src: Path, dst: Path, out: set[str], fits: dict) -> None:
    """`_write_without`, with the lines' outlines and baselines as `fits` has them."""
    from lxml import etree
    _write_without(src, dst, out)
    tree = etree.parse(str(dst))
    for tl in tree.iter("{*}TextLine"):
        line = fits.get(tl.get("ID"))
        if line is None:
            continue
        x0, y0, x1, y1 = line.box
        for k, v in (("HPOS", x0), ("VPOS", y0), ("WIDTH", x1 - x0), ("HEIGHT", y1 - y0)):
            tl.set(k, str(v))
        tl.set("BASELINE", " ".join(f"{x} {y}" for x, y in line.baseline))
        tl.find("{*}Shape/{*}Polygon").set(
            "POINTS", " ".join(f"{x} {y}" for x, y in line.points))
    tree.write(str(dst), encoding="UTF-8", xml_declaration=True)


def assemble(root: Path = Path("."), scratch: bool = False,
             batch: int = 8, right_lines: int | None = None,
             epochs: int | None = None, tick=None, also: dict[str, float] | None = None,
             unreviewed: bool = False, no_gloss: tuple[str, ...] = ()) -> dict:
    """Lay out `train/text-rec/data/` for `ketos`, and report the invocations.

    `also` is a share of other books' training pages, by the book's folder; **only this
    book's pages are held out**. `unreviewed` takes the pages only a model has read as well,
    in this book and those. `no_gloss` names books whose rows of gloss are left out.

    `epochs` is exactly how many to train for; `None` stops when the score does.

    **`right_lines` trains on what the draft got wrong**: every line whose `mz/ocr/`
    reading is not the text, and that many of the rest, so that plain English is still
    seen. `None` trains on every line. The held-out pages are whole either way, or the
    score would cover the hard lines alone and compare with nothing.

    ketos resolves a line's image through the ALTO's own
    `sourceImageInformation/fileName`, relative to the XML, so each page's ground truth
    and its raster are symlinked side by side under the name the ALTO carries.

    **The raster is `scans/w-figs-blotted/`, because that is what `predict` reads**: a
    model is trained on the raster it will be asked to read (`figures.assemble` links the
    raw scan by the same rule). **A page with no blot is left out and named** in
    `missing_blot`, never taken from the raw scan.

    **`eval.mft` exists because `-e` takes a manifest, not a dataset**; `train.arrow` is
    the positional ground truth and needs none. **A manifest entry that is not a file is
    dropped with a log warning and nothing else**, so a wrong prefix trains on less,
    silently: compare the line count `ketos compile` reports against `lines` below.

    Paths in the lists are **relative to the repo root and unresolved.** Resolving them
    follows the symlink back into `gt/ocr/` and compiles the store instead of the work
    directory.

    **A page off a PDF's text layer is laid out with its lines fitted to the ink**
    (`linefit`), as a copy: its own boxes are font metrics, and cut off final stops and
    dashes. A line whose words do not suit its ink is in neither list, and `left_out.tsv`
    beside the lists names it.
    """
    from .lines import page_lines
    from .parallel import pchunks, ptrack
    from .textlayer import LABEL as TEXT_LAYER
    from .zones import _runtime_flags, blot_dir

    work = root / DATADIR
    for p in sorted(work.glob("*")) if work.exists() else []:
        if p.is_file() or p.is_symlink():
            p.unlink()
    work.mkdir(parents=True, exist_ok=True)
    # `ketos -o` creates the output directory it is given but not its parents.
    (root / RUNDIR).mkdir(parents=True, exist_ok=True)

    listed: dict[str, list[str]] = {"train": [], "eval": []}
    lines = {"train": 0, "eval": 0}
    chars = {"train": 0, "eval": 0}
    missing: list[str] = []
    unmarked: list[str] = []
    corrections = glosses = 0
    pages = _trainable(root, unreviewed)
    refs = list(pages)
    splits = {r: s for r, (_, s) in pages.items() if s}
    dropped: dict[str, set[str]] = {}
    drafted_by = ""
    if right_lines is not None:
        dropped, drafted_by = _right_lines_dropped(
            [r for r in refs if splits.get(r) == "train" and pages[r][0] == GTDIR
             and (blot_dir(root) / f"{stem_for(r, root)}.png").exists()],
            right_lines, root)
    layered = [r for r in refs if r in splits
               and (blot_dir(root) / f"{stem_for(r, root)}.png").exists()
               and any(s.label == TEXT_LAYER
                       for s in provenance.read_producers(alto_for(r, root, pages[r][0])))]
    fitted = dict(zip(layered, pchunks(
        _fit_page, [(str(alto_for(r, root, pages[r][0])),
                     str(blot_dir(root) / f"{stem_for(r, root)}.png")) for r in layered],
        tick=tick), strict=True))

    unread = 0
    for ref in ptrack(refs, tick):
        split = splits.get(ref)
        # A page nobody has marked is left out of both lists and named, never defaulted
        # into train: that would change the training set between a `remark-eval` and a run.
        if split is None:
            unmarked.append(ref)
            continue
        blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
        if not blot.exists():
            missing.append(ref)
            continue
        # Counted from the store, to compare with what `ketos compile` reports. Empty
        # lines are excluded because `--skip-empty-lines` is kraken's default.
        #
        # **`src: "corr"` lines are counted apart and do not train**: added since and not
        # read yet, they are not in the ALTO `ketos compile` reads.
        fits, astray = fitted.get(ref, ({}, []))
        store = pages[ref][0]
        gloss = gloss_rows(ref, root, store) if Path(root).resolve().name in no_gloss else set()
        glosses += len(gloss)
        out = dropped.get(ref, set()) | {i for i, _, _ in astray} | gloss
        used = 0
        for rec in page_lines(alto_for(ref, root, store), root, ref):
            if rec.get("src") == "corr":
                corrections += 1
                continue
            text = (rec.get("text") or "").strip()
            if not text or rec["line_id"] in out:
                continue
            used += 1
            chars[split] += len(text)
        lines[split] += used
        if out and not used:
            continue                    # every line of it was read right
        name = f"{stem_for(ref, root)}"
        img = work / f"{name}.png"
        if not img.exists():
            img.symlink_to(blot.resolve())
        xml = work / f"{name}.xml"
        if fits:
            _write_fitted(alto_for(ref, root, store), xml, out, fits)
        elif out:
            _write_without(alto_for(ref, root, store), xml, out)
        elif not xml.exists():
            xml.symlink_to(alto_for(ref, root, store).resolve())
        listed[split].append(f"{DATADIR}/{name}.xml")
        unread += store == LLMDIR

    lent = []
    for book_name, share in (also or {}).items():
        book, theirs = _lent(book_name, share, root, unreviewed)
        held = 0
        for ref, store in theirs.items():
            name = stem_for(ref, book)
            blot = blot_dir(book) / f"{name}.png"
            if not blot.exists():
                missing.append(name)
                continue
            out = gloss_rows(ref, book, store) if book_name in no_gloss else set()
            glosses += len(out)
            said = [t for rec in page_lines(alto_for(ref, book, store), book, ref)
                    if rec.get("src") != "corr" and rec["line_id"] not in out
                    and (t := (rec.get("text") or "").strip())]
            if not said:
                continue
            lines["train"] += len(said)
            chars["train"] += sum(map(len, said))
            (work / f"{name}.png").symlink_to(blot.resolve())
            if out:
                _write_without(alto_for(ref, book, store), work / f"{name}.xml", out)
            else:
                (work / f"{name}.xml").symlink_to(alto_for(ref, book, store).resolve())
            listed["train"].append(f"{DATADIR}/{name}.xml")
            unread += store == LLMDIR
            held += 1
        lent.append(f"{book_name} {held}")

    for split, names in listed.items():
        (work / f"{split}.lst").write_text(
            "".join(n + "\n" for n in sorted(names)), encoding="utf-8")
    left = [(ref, *row) for ref, (_, rows) in fitted.items() for row in rows]
    if fitted:
        (work / "left_out.tsv").write_text("ref\tline\twhy\ttext\n" + "".join(
            "\t".join(r) + "\n" for r in left), encoding="utf-8")
    (work / "eval.mft").write_text(f"{DATADIR}/eval.arrow\n", encoding="utf-8")

    device, workers = _runtime_flags()
    rate = ""
    if scratch:
        load, base, why = "", "scratch (asked for)", (
            "random init on kraken's default recognition spec. Nothing is "
            "resized because there is no codec to reconcile")
    elif shared(root, INSTALLED_MODEL).exists():
        load, base, why = (f" -i {shared_rel(root, INSTALLED_MODEL)} --resize union",
                           INSTALLED_MODEL,
                           "continuing this project's own recognizer; `union` "
                           "so a codepoint keyed since the last run is added "
                           "rather than the codec being refitted")
        # Another book's letters are to be learnt, not settled.
        if _taught_by(root) == stem(root):
            rate = GO_ON_RATE
    elif shared(root, DEFAULT_REC_MODEL).exists():
        load, base, why = (f" -i {shared_rel(root, DEFAULT_REC_MODEL)} --resize union",
                           DEFAULT_REC_MODEL,
                           "CATMuS print large: the ~91% ASCII competence is "
                           "kept and the inventory is appended to its codec")
    else:
        # Says so: a from-scratch run by way of a missing file is one nobody chose.
        load, base, why = "", "scratch (no base model found)", (
            f"no {DEFAULT_REC_MODEL} and nothing installed, so the reported "
            "command trains from random init — pass --scratch to mean that")

    # What the new model has to beat: the one in use.
    baseline = (INSTALLED_MODEL if shared(root, INSTALLED_MODEL).exists()
                else DEFAULT_REC_MODEL)
    stop = STOP_EARLY if epochs is None else STOP_FIXED.format(epochs=epochs)

    out_dir = f"{RUNDIR}/{train.next_run(train.OCR, root)}"
    rep = {
        "dir": str(work),
        "train_pages": len(listed["train"]), "eval_pages": len(listed["eval"]),
        "train_lines": lines["train"], "eval_lines": lines["eval"],
        "train_chars": chars["train"], "eval_chars": chars["eval"],
        "also": " ".join(lent),
        "unreviewed": unread,
        "gloss_left_out": glosses,
        "corrections_excluded": corrections,
        "right_left_out": sum(map(len, dropped.values())),
        "drafted_by": drafted_by,
        "fitted": sum(len(g) for g, _ in fitted.values()),
        "fit_left_out": len(left),
        "unmarked": " ".join(unmarked),
        "missing_blot": " ".join(missing),
        "base": base,
        "base_why": why,
        "baseline": baseline,
        "raster": "scans/w-figs-blotted/ — what `lines predict` reads",
        "note": ("flags verified against `ketos --help` and kraken 7.0.3's own "
                 "source, not against a tutorial: -s/-d/--workers are "
                 "group-level, --resize implements only fail/union/new, and -e "
                 "takes a manifest naming the dataset. Re-verify after any "
                 "kraken upgrade. Compare the line count `ketos compile` "
                 "reports against train_lines/eval_lines — a manifest entry "
                 "that is not a file is dropped with a warning and nothing "
                 "else, so a bad prefix trains on less rather than failing."),
    }
    rep["commands"] = [
        COMPILE_CMD.format(work=DATADIR, split="train"),
        COMPILE_CMD.format(work=DATADIR, split="eval"),
        # Scored again on every run, and not read off its manifest: the held-out text is
        # corrected between runs, and a score against the old text compares with nothing.
        TEST_CMD.format(device=device, workers=workers, work=DATADIR,
                        model=shared_rel(root, baseline)),
        TRAIN_CMD.format(device=device, workers=workers, load=load,
                         work=DATADIR, out=out_dir, batch=batch,
                         rate=rate, stop=stop),
        # A glob, because `ketos train` names its best checkpoint by its score,
        # `best_{val_metric:.4f}.safetensors`. It matches one file because every run has a
        # fresh directory (`train.next_run`).
        TEST_CMD.format(device=device, workers=workers, work=DATADIR,
                        model=f"{out_dir}/best_*.safetensors"),
    ]
    if unmarked:
        rep["note"] += (f" {len(unmarked)} keyed pages carry no split mark and "
                        "are in neither list — run `train remark-eval ocr --commit`.")
    if corrections:
        rep["note"] += (f" {corrections} lines were added to these pages and are "
                        "not read yet, so not in the ALTO: they are excluded and "
                        "counted, not silently folded in.")
    return rep
