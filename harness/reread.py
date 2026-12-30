"""A text's own lines read again by the recognizer trained on it, and where the two differ.

**A place to look, never a correction**: the model learnt from this text, and the text was
read by better readers than it. It is worth asking because it slips in other places than
they do. A reader passes over a missing dash or a stress on the wrong letter, since the
sentence reads well without; a model has no sentence to read well.

It reports and writes nothing. On a page it was trained on (`split`: train) it may have
learnt the text's mistake along with its letters, so silence there says less.
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from .layout import shared, stem_for
from .refs import norm_ref

#: What a difference is in, the ones a reader misses first. `habit` is a pair of letters the
#: model's own manifest says it confuses in this print; in a native word it is `native`
#: still, since no sense is there to show which is meant.
KINDS = ("native", "stress", "dash", "stop", "letter", "space", "case", "habit")
_STRESS = frozenset("\u0301\u0300ˊ")
_DASH = frozenset("—–-")
_STOP = frozenset(".,;:!?…")
#: Less alike than this, and the box stood on another line's ink.
ALIKE = 0.6
#: Pages handed to a worker at a time.
CHUNK = 6


def habits(model: Path) -> frozenset[tuple[str, str]]:
    """The `(printed, read)` pairs a model's manifest lists as its habits."""
    at = Path(model).with_suffix(".json")
    if not at.exists():
        return frozenset()
    return frozenset((a, b) for a, b in json.loads(
        at.read_text(encoding="utf-8")).get("habits", ()))


def kind(was: str, read: str, native: bool,
         known: frozenset[tuple[str, str]] = frozenset()) -> str:
    """Which of `KINDS` a word and its reading differ by."""
    if native:
        return "native"
    lost, got = [], []
    pairs = []
    for op, a, b, c, d in difflib.SequenceMatcher(None, was, read,
                                                  autojunk=False).get_opcodes():
        if op != "equal":
            lost += was[a:b]
            got += read[c:d]
            pairs.append((was[a:b], read[c:d]))
    if all(p in known for p in pairs):
        return "habit"
    ink = set(lost) | set(got)
    if ink & _STRESS:
        return "stress"
    if ink & _DASH:
        return "dash"
    if not ink - _STOP - {" "} and ink & _STOP:
        return "stop"
    if ink == {" "}:
        return "space"
    if was.lower() == read.lower():
        return "case"
    return "letter"


def differences(text: str, read: str, native: set[str],
                known: frozenset[tuple[str, str]] = frozenset()) -> list[dict]:
    """`{kind, text, read, at}` for each run of words the two do not share, `at` its place
    in the text by characters."""
    was, got = (unicodedata.normalize("NFD", s).strip() for s in (text, read))
    # Words with the space before each, so that a space lost or added stays in sight.
    a, b = (re.findall(r"\s*\S+", s) for s in (was, got))
    at = [0]
    for w in a:
        at.append(at[-1] + len(w))
    out = []
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        # As many words on either side are the same words, each read otherwise.
        pairs = ([(n, n + 1, k + n - i, k + n - i + 1) for n in range(i, j)]
                 if j - i == m - k else [(i, j, k, m)])
        for i0, i1, k0, k1 in pairs:
            w, r = "".join(a[i0:i1]).strip(), "".join(b[k0:k1]).strip()
            if w != r:
                out.append({"kind": kind(w, r, any(n in w for n in native), known),
                            "text": w, "read": r, "at": at[i0]})
    return out


def _outlined(ref: str, root: Path) -> tuple[list[tuple[dict, object]], int]:
    """The page's lines of text with an outline to read each by, cut as the lines the model
    learnt from were (`recognize.assemble`); and how many have none."""
    from kraken.containers import BaselineLine

    from . import provenance
    from .linefit import fit
    from .lines import ink_mask, page_lines
    from .readings import text_source
    from .recognize import overlaid
    from .textlayer import LABEL
    from .zones import blot_dir
    path = text_source(ref, root)[0]
    recs = [r for r in page_lines(path, root, ref=ref) if r.get("hpos") is not None]
    boxes = [tuple(int(v) for v in (r["hpos"], r["vpos"], r["hpos"] + r["width"],
                                    r["vpos"] + r["height"])) for r in recs]
    said = [(r["line_id"], b) for r, b in zip(recs, boxes, strict=True)
            if (r.get("text") or "").strip()]
    fits: list = [None] * len(recs)
    if any(s.label == LABEL for s in provenance.read_producers(path)):
        fits = fit(ink_mask(blot_dir(root) / f"{stem_for(ref, root)}.png"), boxes)
        shapes = [None if f is None else (list(f.baseline), f.points) for f in fits]
    else:
        def points(s: str | None) -> list[tuple[int, int]]:
            v = [int(float(n)) for n in (s or "").replace(",", " ").split()]
            return list(zip(v[::2], v[1::2], strict=False))
        shapes = [(points(r.get("baseline")), points(r.get("points"))) for r in recs]
    out, without = [], 0
    for r, box, shape in zip(recs, boxes, shapes, strict=True):
        if not (r.get("text") or "").strip():
            continue
        if shape is None or len(shape[0]) < 2 or len(shape[1]) < 3 \
                or overlaid(r["line_id"], box, said):
            without += 1
            continue
        out.append((r, BaselineLine(id=r["line_id"], baseline=shape[0], boundary=shape[1])))
    return out, without


_WORKER: dict = {}


def _start(model: str, device: str, log_dir=None) -> None:
    from .parallel import capture_stderr
    from .recognize import _resolve_device, load_recognizer
    if log_dir is not None:
        capture_stderr(log_dir)
        import torch
        torch.set_num_threads(1)        # the workers are the cores; threads would fight
    dev = _resolve_device(device)
    _WORKER.update(net=load_recognizer(Path(model).resolve(), Path("."), dev)[0], dev=dev,
                   known=habits(Path(model)))


def _read(chunk: list[tuple[str, str]]) -> list[dict]:
    """The pages of a chunk: `{ref, lines, without, astray, rows}`."""
    from kraken.configs import RecognitionInferenceConfig
    from kraken.containers import Segmentation
    from PIL import Image

    from .keying import rules
    from .recognize import REC_BATCH, REC_LINE_WORKERS, _fabric_placement
    from .translation import listed_native, native_forms
    from .zones import blot_dir
    accel, devices = _fabric_placement(_WORKER["dev"])
    cfg = RecognitionInferenceConfig(batch_size=REC_BATCH, num_line_workers=REC_LINE_WORKERS,
                                     no_legacy_polygons=True, accelerator=accel,
                                     device=devices)
    done = []
    for ref, at in chunk:
        root = Path(at)
        lines, without = _outlined(ref, root)
        page = {"ref": ref, "lines": len(lines), "without": without, "astray": [], "rows": []}
        done.append(page)
        if not lines:
            continue
        blot = blot_dir(root) / f"{stem_for(ref, root)}.png"
        with Image.open(blot) as im:
            img = im.convert("RGB")
        seg = Segmentation(type="baselines", imagename=blot.name,
                           text_direction="horizontal-lr", script_detection=False,
                           lines=[ln for _, ln in lines], regions={}, line_orders=[])
        listed = listed_native(root, ref)
        for (rec, _), got in zip(lines, _WORKER["net"].predict(img, seg, cfg), strict=True):
            text = unicodedata.normalize("NFD", rec["text"]).strip()
            read = unicodedata.normalize("NFD", got.prediction or "").strip()
            if read == text:
                continue
            if difflib.SequenceMatcher(None, text, read, autojunk=False).ratio() < ALIKE:
                page["astray"].append(rec["index"])
                continue
            native = set(native_forms(text, rules(root), listed))
            page["rows"] += [{"ref": ref, "line": rec["index"], **d}
                             for d in differences(text, read, native, _WORKER["known"])]
    return done


def reread(refs: list[str], root: Path, model: str | Path | None = None,
           device: str = "auto", jobs: int | None = None,
           tick: Callable | None = None) -> dict:
    """`{model, taught, pages, stderr…}`: these pages read by `model`, the book's own where
    none is named, `pages` as `_read` gives them and each with its `split`."""
    import multiprocessing as mp
    import tempfile
    from concurrent.futures import ProcessPoolExecutor

    from .parallel import gpu_workers, pchunks, worker_output
    from .recognize import INSTALLED_MODEL
    at = Path(model) if model else shared(root, INSTALLED_MODEL)
    if not at.exists():
        raise FileNotFoundError(f"no recognizer at {at}: train one, or name one")
    refs = [norm_ref(r) for r in refs]
    chunks = [[(r, str(root)) for r in refs[i:i + CHUNK]] for i in range(0, len(refs), CHUNK)]
    named = tick and (lambda c, *n: tick(c[-1][0], *n))
    said: dict = {}
    n = gpu_workers(jobs, len(chunks)) if chunks else 1
    if n == 1:
        _start(str(at), device)
        pages = [p for c in pchunks(_read, chunks, 1, named) for p in c]
    else:
        # `spawn`: a forked child inherits a CUDA context it cannot use.
        logs = Path(tempfile.mkdtemp(prefix="harness-reread-"))
        with ProcessPoolExecutor(n, mp_context=mp.get_context("spawn"), initializer=_start,
                                 initargs=(str(at), device, logs)) as pool:
            pages = [p for c in pchunks(_read, chunks, n, named, pool) for p in c]
        said = worker_output(logs)
    taught = {}
    for split in ("train", "eval"):
        lst = at.with_name(f"{at.stem}.{split}.lst")
        for name in lst.read_text(encoding="utf-8").split() if lst.exists() else ():
            taught[Path(name).stem] = split
    for p in pages:
        p["split"] = taught.get(stem_for(p["ref"], root), "")
    return {"model": str(at), "pages": pages, **said}
