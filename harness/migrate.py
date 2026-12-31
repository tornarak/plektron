"""Move every stored coordinate from one cut of the rasters into another's space.

When `harness scans swap` replaces `scans/`, a page's master may sit elsewhere in its page
box, and every coordinate in `STORES` has to follow. `docs/rasters.md` has the geometry.

**TRANSLATE; SCALE ONLY WHERE THE TEXT'S RESOLUTION CHANGED.** Every master is placed at
scale 1.0 and is exactly its text's dpi, so between two cuts at one resolution the operation is
`x - dx`, `y - dy`, with one shift per page. Where a book is cut again from a finer scan, every
number is first multiplied by the whole number of times the new resolution holds the old
(`factor`), one for the text and never one a page; nothing else is a scale.

  - **extents change by the factor and nothing else**, which is what the structural digest
    checks.
  - **the shift is a single rounded integer per page**, not a per-coordinate rounding: the
    true offsets are fractional (part 1's is 21.375 px), and rounding each coordinate would
    spread that as drift.

A page may not move at all (part 2, 2550x3525 before and after), so **a size check cannot
be the idempotence guard**: it cannot tell "correctly untouched" from "not yet reached".
Hence the receipt.

TWO INTEGRITY GATES. The text digest hashes nothing in a store without text (`gt/zones/`,
`gt/fig/`, `mz/zones/`), so a **structural** digest covers what a translation cannot
change: the ids, the `OtherTag/@LABEL`s, and every box's width and height.

IDS ARE NEVER RE-MINTED. Captions are keyed on block ids, and a line's rulings
go by its id. A `gt/lines/` correction id encodes the y it was made at
(`corr_PP-NNN-671`) and is left alone: it is a key, not a measurement. The report names
those pages.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from lxml import etree

from .figures import PDF_IMAGES, pdf_images
from .layout import page_files, ref_of
from .refs import norm_ref, parse_ref, ref_in

#: Stores holding raster-pixel coordinates.
STORES = ("gt/zones", "gt/ocr", "gt/fig", "gt/lines", "llm/zones", "llm/ocr", "llm/fig",
          "mz/zones", "mz/ocr", "mz/fig")

#: Line fixes (`harness/fixes.py`): JSON, a page a file, with the `page` size its boxes are in.
FIX_STORES = ("gt/lines", "llm/lines")
#: What of a fix is a box.
FIX_BOXES = ("line", "box", "to", "before", "after")

#: `review/PP-NNN/` files with boxes and no page size anywhere, so the receipt has to say
#: which space each is in, as for the band ledgers.
REVIEW_FILES = ("lines.json", "zones_second.json")

#: Band ledgers: `{y0, y1}`, and `{x0, x1}` where the ruling has them, with no page box
#: anywhere in the file, matched by midpoint.
BAND_FILES = ("gt/zones/_para_exempt.json", "gt/zones/_ink_exempt.json",
              "gt/lines/_ink_exempt.json", "llm/lines/_ink_exempt.json")

#: The receipt's record of them.
BANDS_KEY = "_bands"

#: Deleted rather than migrated. Its `stamp` is the mtimes of a page's ALTO and of
#: `_ink_exempt.json`, never the raster, so on a page whose ALTO does not move a verdict
#: about the old raster would go on looking valid. The editor refills it.
DROP_FILES = ("gt/zones/_ink_cache.json",)

RECEIPT = "_migrated.json"

EXTENTS = ("WIDTH", "HEIGHT")


def _fmt(value: float, source: str) -> str:
    """Put a number back in the spelling its source used.

    eScriptorium writes `Page/@WIDTH` as `"1412"` and `TextBlock/@HPOS` as `"365.0"`; this
    keeps the diff to what moved.
    """
    return f"{value:.1f}" if "." in source else str(int(round(value)))


def render_space(manifest: dict[str, dict]) -> dict[str, dict]:
    """The legacy pdftoppm space, expressed as a manifest: `master` is the recorded render
    size and `offset` is `(0, 0)`. So "render -> master" is one manifest to another, by the
    same code as any re-cut."""
    out = {}
    for ref, e in manifest.items():
        w, h = e.get("render") or [0, 0]
        m = e.get("master") or {}
        out[ref] = {"master": {"w": w, "h": h, "rendered": bool(m.get("rendered"))},
                    "offset": [0, 0], "render": [w, h], "images": []}
    return out


def plan(old: dict[str, dict], new: dict[str, dict], factor: int = 1) -> dict[str, dict]:
    """Per ref: the page boxes either side, the shift between them, `factor` and `scaled`.

    **The shift is the difference of two placements, not either manifest's `offset`**: a
    coordinate at `x` in the old master is at `x + old_offset` in the page space both
    manifests describe, and at `x + old_offset - new_offset` in the new one. Reading
    `offset` directly would re-apply a shift already applied. With a `factor` the old
    numbers are multiplied first, so the shift is in the new space's pixels.

    `scaled` marks the pages where the two spaces differ by a **ratio**: the masterless RGB
    leaves, taken at the photograph's own ppi. `migrate_file` refuses such a page if it
    carries any coordinate.
    """
    out = {}
    for ref, n in new.items():
        o = old.get(ref)
        nm = n.get("master") or {}
        to = (nm.get("w", 0), nm.get("h", 0))
        if o is None:
            # A page the old manifest never had: nothing to translate, and marked `new`.
            out[ref] = {"from": to, "to": to, "shift": (0, 0), "scaled": False,
                        "factor": factor, "new": True}
            continue
        om = o.get("master") or {}
        frm = (om.get("w", 0), om.get("h", 0))
        ox, oy = o.get("offset") or [0, 0]
        nx, ny = n.get("offset") or [0, 0]
        # A scale when either side is a page taken at its own ppi and the sizes disagree.
        scaled = ((bool(om.get("rendered")) or bool(nm.get("rendered")))
                  and frm != to)
        out[ref] = {"from": frm, "to": to, "shift": (nx - factor * ox, ny - factor * oy),
                    "scaled": scaled, "factor": factor, "new": False}
    return out


def shifts(root: Path = Path(".")) -> dict[str, tuple[int, int]]:
    """Every page's legacy `(dx, dy)`, such that `master = render - (dx, dy)`."""
    return {ref: tuple(e.get("offset") or [0, 0])
            for ref, e in pdf_images(root).items()}


def text_digest(tree) -> str:
    """SHA-256 over every `String/@CONTENT` in document order."""
    h = hashlib.sha256()
    for el in tree.iter("{*}String"):
        h.update((el.get("CONTENT") or "").encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def structural_digest(tree, factor: int = 1) -> str:
    """SHA-256 over what a move cannot change: ids, labels, and extents, these `factor`
    times over.

    The gate for the geometry-only stores, where `text_digest` hashes nothing. Sorted, so
    it does not check document order.
    """
    ids, labels, ext = [], [], []
    for el in tree.iter("{*}OtherTag"):
        labels.append(el.get("LABEL") or "")
    for el in tree.iter():
        if el.get("ID"):
            ids.append(el.get("ID"))
        # `Page` and `PrintSpace` state the raster's size rather than describe a box on it,
        # so they are *supposed* to change: set from the manifest, not translated.
        if etree.QName(el).localname in ("Page", "PrintSpace"):
            continue
        w, h = el.get("WIDTH"), el.get("HEIGHT")
        if w is not None and h is not None and el.get("HPOS") is not None:
            ext.append(f"{float(w) * factor:.1f}x{float(h) * factor:.1f}")
    h = hashlib.sha256()
    for part in (sorted(ids), sorted(labels), sorted(ext)):
        for s in part:
            h.update(s.encode("utf-8"))
            h.update(b"\0")
        h.update(b"\1")
    return h.hexdigest()


def _shift_pairs(raw: str, dx: int, dy: int, w: int, h: int,
                 factor: int = 1) -> tuple[str, int]:
    """`POINTS`/`BASELINE`: whitespace-separated alternating x y."""
    out, clamped = [], 0
    for i, t in enumerate(raw.split()):
        try:
            v = float(t)
        except ValueError:
            out.append(t)
            continue
        limit = w if i % 2 == 0 else h
        moved = v * factor - (dx if i % 2 == 0 else dy)
        fixed = min(max(moved, 0.0), float(limit))
        clamped += fixed != moved
        out.append(_fmt(fixed, t))
    return " ".join(out), clamped


def _shift_box(el, dx: int, dy: int, w: int, h: int, factor: int = 1) -> int:
    """Move an origin; an extent changes by the factor alone (`structural_digest` refuses
    any other change). Returns how many values clamped."""
    clamped = 0
    for attr in EXTENTS if factor != 1 else ():
        if (raw := el.get(attr)) is not None:
            el.set(attr, _fmt(float(raw) * factor, raw))
    for attr, d, limit in (("HPOS", dx, w), ("VPOS", dy, h)):
        raw = el.get(attr)
        if raw is None:
            continue
        try:
            v = float(raw)
        except ValueError:
            continue
        moved = v * factor - d
        # A box drawn into a margin the master does not include is clamped and counted.
        ext = float(el.get(EXTENTS[0 if attr == "HPOS" else 1]) or 0)
        fixed = min(max(moved, 0.0), max(0.0, float(limit) - ext))
        clamped += fixed != moved
        el.set(attr, _fmt(fixed, raw))
    return clamped


def migrate_tree(tree, dx: int, dy: int, size: tuple[int, int], factor: int = 1) -> dict:
    """Move one parsed ALTO in place. Returns a per-file record."""
    w, h = size
    clamped = 0
    for el in tree.iter():
        tag = etree.QName(el).localname
        if tag in ("Page", "PrintSpace"):
            continue
        if el.get("HPOS") is not None or el.get("VPOS") is not None:
            clamped += _shift_box(el, dx, dy, w, h, factor)
        for attr in ("POINTS", "BASELINE"):
            raw = el.get(attr)
            if raw:
                moved, n = _shift_pairs(raw, dx, dy, w, h, factor)
                el.set(attr, moved)
                clamped += n
    # The page box is *set* from the manifest, never translated.
    for el in tree.iter():
        tag = etree.QName(el).localname
        if tag == "Page":
            el.set("WIDTH", _fmt(w, el.get("WIDTH") or "0"))
            el.set("HEIGHT", _fmt(h, el.get("HEIGHT") or "0"))
        elif tag == "PrintSpace":
            el.set("HPOS", _fmt(0, el.get("HPOS") or "0"))
            el.set("VPOS", _fmt(0, el.get("VPOS") or "0"))
            el.set("WIDTH", _fmt(w, el.get("WIDTH") or "0"))
            el.set("HEIGHT", _fmt(h, el.get("HEIGHT") or "0"))
    return {"clamped": clamped}


def page_box(tree) -> tuple[int, int]:
    page = tree.find(".//{*}Page")
    if page is None:
        return (0, 0)
    try:
        return (int(float(page.get("WIDTH"))), int(float(page.get("HEIGHT"))))
    except (TypeError, ValueError):
        return (0, 0)


def migrate_file(path: Path, step: dict, commit: bool) -> dict:
    """One ALTO, from one manifest's space into another's.

    `step` is one entry of `plan`. Reports rather than raises; the caller decides what
    gates.
    """
    ref = ref_in(path.stem)
    rec = {"ref": ref, "path": str(path), "action": "", "clamped": 0, "why": ""}
    try:
        tree = etree.parse(str(path))
    except etree.XMLSyntaxError as e:
        rec["action"] = "ABORTED"
        rec["why"] = f"unparseable: {e}"
        return rec

    box = page_box(tree)
    # **Where the two spaces are the same size and the shift is not zero, nothing in the
    # file says which it is in.** Refused: "already" could leave every coordinate stale,
    # and "source" could shift the page twice.
    if step["from"] == step["to"] and step["shift"] != (0, 0):
        rec["action"] = "ABORTED"
        rec["why"] = (f"page box {box[0]}x{box[1]} is both the source and the "
                      f"target size, and the shift is {step['shift']}: no box can "
                      "say which side of it this file is on")
        return rec
    if box == step["to"]:
        rec["action"] = "already"
        return rec
    if box != step["from"]:
        # Neither space. Refused: assuming the old one is how a store is shifted twice.
        rec["action"] = "ABORTED"
        rec["why"] = (f"page box {box[0]}x{box[1]} is neither the source "
                      f"{step['from']} nor the target {step['to']}")
        return rec

    # **Where the two spaces differ by a scale, a translation is the wrong operation**, so
    # such a page passes only if it holds no coordinate, and has its page box set. `Page`
    # and `PrintSpace` do not count, for `structural_digest`'s reason.
    if step.get("scaled") and any(
            etree.QName(el).localname not in ("Page", "PrintSpace")
            and (el.get("HPOS") is not None or el.get("POINTS") is not None
                 or el.get("BASELINE") is not None)
            for el in tree.iter()):
        rec["action"] = "ABORTED"
        rec["why"] = ("masterless page carries coordinates; the two spaces "
                      "differ by a scale and this migration only translates")
        return rec

    by = step.get("factor", 1)
    before = (text_digest(tree), structural_digest(tree, by))
    out = migrate_tree(tree, step["shift"][0], step["shift"][1], step["to"], by)
    after = (text_digest(tree), structural_digest(tree))
    if before != after:
        rec["action"] = "ABORTED"
        rec["why"] = ("content or structure changed: "
                      + ("text" if before[0] != after[0] else "structure"))
        return rec

    rec["clamped"] = out["clamped"]
    rec["action"] = "migrated"
    if commit:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tree.write(str(tmp), xml_declaration=True, encoding="UTF-8",
                   standalone=None)
        tmp.replace(path)
    return rec


def _moved(box: list, step: dict) -> list:
    """`[x0, y0, x1, y1]` in the new space."""
    by, (dx, dy) = step["factor"], step["shift"]
    return [v * by - (dy if i % 2 else dx) for i, v in enumerate(box)]


def migrate_fixes(path: Path, step: dict, commit: bool, ref: str) -> dict:
    """One page's line fixes. The `page` they state is the witness of their space, as an
    ALTO's page box is. An `id` is a key and stays."""
    from . import fixes
    rec = {"ref": ref, "path": str(path), "action": "", "clamped": 0, "why": ""}
    doc = json.loads(path.read_text(encoding="utf-8"))
    size = tuple(doc.get("page") or ())
    if step["from"] == step["to"] and step["shift"] != (0, 0):
        return rec | {"action": "ABORTED", "why": "the old page and the new are one size, so "
                      "nothing says which its boxes are on"}
    if size == step["to"]:
        return rec | {"action": "already"}
    if size != step["from"] or step["scaled"]:
        return rec | {"action": "ABORTED", "why": f"its page is {size}, neither the source "
                      f"{step['from']} nor the target {step['to']}, or no scan of type"}
    rows = [{**r, **{k: _moved(r[k], step) for k in FIX_BOXES if k in r},
             **({"at": _moved([r["at"]], step)[0]} if "at" in r else {}),
             "page": list(step["to"])} for r in doc["fixes"]]
    if commit:
        by = fixes.ED if path.parent.parent.name == "gt" else "model"
        fixes.write(ref, rows, path.parents[2], by)
    return rec | {"action": "migrated"}


def migrate_reviews(root: Path, steps: dict, commit: bool, space: str) -> list[dict]:
    """The boxes of `REVIEW_FILES`, under the receipt as the band ledgers are."""
    out, recorded = [], read_receipt(root).get(BANDS_KEY, {})
    for name in REVIEW_FILES:
        for p in sorted((root / "review").glob(f"*/{name}")):
            rel, ref = str(p.relative_to(root)), p.parent.name
            rec = {"path": rel, "ref": ref, "action": "already", "why": ""}
            step, was = steps.get(ref), recorded.get(rel, {})
            if step is None or (step["factor"] == 1 and step["shift"] == (0, 0)) or (
                    was.get("space") == space and was.get("from") != _sha(p)):
                out.append(rec)
                continue
            src = p.read_text(encoding="utf-8")
            doc = json.loads(src)
            # A line is `[id, x0, y0, x1, y1]` in the one and `[x0, y0, x1, y1]` in the other;
            # one that has gone from the page is all noughts, and stays so.
            doc["lines"] = [[*r[:-4], *(_moved(r[-4:], step) if any(r[-4:]) else r[-4:])]
                            for r in doc.get("lines") or []]
            for z in doc.get("zones") or []:
                z["y0"], z["y1"] = _moved([0, z["y0"], 0, z["y1"]], step)[1::2]
            out.append(rec | {"action": "migrated"})
            if commit:
                got = read_receipt(root)
                got.setdefault(BANDS_KEY, {})[rel] = {"space": space, "from": _sha(p)}
                _write_receipt(root, got)
                if name == "lines.json":
                    body = ('{"lines": [\n' + ",\n".join(" " + json.dumps(r)
                                                         for r in doc["lines"]) + "\n]}\n")
                else:
                    body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
                    body += "\n" if src.endswith("\n") else ""
                tmp = p.with_suffix(p.suffix + ".tmp")
                tmp.write_text(body, encoding="utf-8")
                tmp.replace(p)
    return out


def _alto_files(root: Path, store: str) -> list[Path]:
    d = root / store
    if not d.is_dir():
        return []
    out = []
    for p in sorted(page_files(d, ".xml", root)):
        # A store may hold a stray METS manifest, which must not be rewritten.
        if b"alto" in p.read_bytes()[:2048].lower():
            out.append(p)
    return out


def _space(manifest: dict) -> str:
    """A digest of where `manifest` puts every page: its size and its offset."""
    rows = [[ref, m["master"]["w"], m["master"]["h"], list(m["offset"])]
            for ref, m in sorted(manifest.items()) if not ref.startswith("_")]
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _write_receipt(root: Path, doc: dict) -> Path:
    p = receipt_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    tmp.replace(p)
    return p


def migrate_bands(root: Path, steps: dict, commit: bool,
                  space: str) -> list[dict]:
    """The band ledgers, which record no page box and so cannot self-check.

    **The receipt says it for them** (`_bands`), or a swap stopped partway and run
    again would move them twice: before a ledger is replaced, the `space` it is moving
    to is written down with the digest of the file it is moving `from`. A ledger
    recorded in this space and no longer that file has moved. In the receipt and not
    the ledger, because the editors' saves keep no key of a ledger's but `_about`.

    Pixel measurements quoted in a human's `note` are **left exactly as written** and
    reported: a width there is still true, a y is not.
    """
    out = []
    recorded = read_receipt(root).get(BANDS_KEY, {})
    for rel in BAND_FILES:
        p = root / rel
        if not p.exists():
            continue
        was = recorded.get(rel, {})
        if was.get("space") == space and was.get("from") != _sha(p):
            out.append({"path": rel, "action": "already", "bands": 0,
                        "why": "the receipt has it in this space",
                        "notes_with_px": []})
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            out.append({"path": rel, "action": "ABORTED", "bands": 0,
                        "why": "unparseable", "notes_with_px": []})
            continue
        moved, notes = 0, []
        for ref, bands in data.items():
            if ref.startswith("_") or not isinstance(bands, list):
                continue
            step = steps.get(norm_ref(ref)) or {"factor": 1, "shift": (0, 0)}
            (dx, dy), by = step["shift"], step["factor"]
            for b in bands:
                if not isinstance(b, dict):
                    continue
                if dy or by != 1 or (dx and "x0" in b):
                    for k, d in (("x0", dx), ("y0", dy), ("x1", dx), ("y1", dy)):
                        if isinstance(b.get(k), (int, float)):
                            b[k] = max(0, b[k] * by - d)
                    moved += 1
                if "px" in str(b.get("note", "")):
                    notes.append(f"{ref}: {b.get('note', '')[:60]}")
        out.append({"path": rel, "action": "migrated" if moved else "already",
                    "bands": moved, "why": "", "notes_with_px": notes})
        if commit and moved:
            doc = read_receipt(root)
            doc.setdefault(BANDS_KEY, {})[rel] = {"space": space, "from": _sha(p)}
            _write_receipt(root, doc)
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n",
                           encoding="utf-8")
            tmp.replace(p)
    return out


def receipt_path(root: Path) -> Path:
    return root / "data" / RECEIPT


def read_receipt(root: Path) -> dict:
    p = receipt_path(root)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def run(root: Path = Path("."), stores: tuple[str, ...] = STORES,
        refs: list[str] | None = None, commit: bool = False,
        old: dict | None = None, new: dict | None = None, factor: int = 1) -> dict:
    """Move every store from one manifest's space into another's, `factor` times as fine.

    The default pair is the legacy render space into the committed manifest's masters.
    `scans swap` passes the committed manifest as `old` and the cut tree's as `new`.
    """
    manifest = pdf_images(root) if new is None else new
    if not manifest:
        return {"error": f"no {PDF_IMAGES}; run `harness scans extract --all "
                         "--commit`",
                "files": [], "bands": [], "dropped": [], "receipt": ""}
    source = render_space(manifest) if old is None else old
    steps = plan(source, manifest, factor)
    want = {norm_ref(r) for r in refs} if refs else None

    files, corr_pages = [], []
    for store in stores:
        for p in _alto_files(root, store):
            ref = ref_of(p.stem, root)
            if want is not None and ref not in want:
                continue
            if ref not in steps:
                files.append({"ref": ref, "path": str(p), "action": "ABORTED",
                              "clamped": 0, "why": "no manifest entry"})
                continue
            rec = migrate_file(p, steps[ref], commit)
            rec["store"] = store
            files.append(rec)
            if store == "gt/lines" and rec["action"] == "migrated":
                corr_pages.append(ref)
    for store in FIX_STORES if stores is STORES else ():
        for p in sorted(page_files(root / store, ".json", root)) if (root / store).is_dir() else ():
            ref = ref_of(p.stem, root)
            if want is not None and ref not in want:
                continue
            rec = (migrate_fixes(p, steps[ref], commit, ref) if ref in steps else
                   {"ref": ref, "path": str(p), "action": "ABORTED", "clamped": 0,
                    "why": "no manifest entry"})
            files.append(rec | {"store": store})
            if rec["action"] == "migrated":
                corr_pages.append(ref)

    bands = migrate_bands(root, steps, commit, _space(manifest))
    reviews = migrate_reviews(root, steps, commit, _space(manifest))

    dropped = []
    for rel in DROP_FILES:
        p = root / rel
        if p.exists():
            dropped.append(rel)
            if commit:
                p.unlink()

    moved = [f for f in files if f["action"] == "migrated"]
    aborted = [f for f in files if f["action"] == "ABORTED"]
    rec_path = ""
    if commit and not aborted:
        doc = read_receipt(root)
        doc.setdefault("_about", (
            "Which manifest's space each page's stored coordinates are in, and the "
            "shift that put them there. A page whose shift is [0, 0] is recorded "
            "rather than omitted — the whole point is that 'correctly untouched' "
            "and 'not yet reached' must be distinguishable, and page dimensions "
            "cannot tell them apart."))
        for f in files:
            if f["action"] in ("migrated", "already"):
                doc[f["ref"]] = {"shift": list(steps[f["ref"]]["shift"]),
                                 **({"factor": factor} if factor != 1 else {}),
                                 "size": list(steps[f["ref"]]["to"])}
        rec_path = str(_write_receipt(root, doc))

    return {
        "files": files,
        "migrated": len(moved),
        "already": sum(1 for f in files if f["action"] == "already"),
        "aborted": len(aborted),
        "clamped": sum(f["clamped"] for f in files),
        # Counted apart: a clamped prediction is noise, but a *human's* box losing pixels
        # is a keyed judgement altered, and wants looking at before anything is written.
        "clamped_gt": sum(f["clamped"] for f in files
                          if f.get("store", "").startswith("gt/")),
        "bands": bands,
        "reviews": reviews,
        "dropped": dropped,
        "correction_pages_with_y_in_ids": sorted(set(corr_pages),
                                                 key=parse_ref),
        "receipt": rec_path,
    }
