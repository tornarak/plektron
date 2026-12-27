"""What is on each leaf, before anything is read: its kind, its pictures, its captions.

**The first model pass on a scan.** `ocr predict` and `zones predict` read a raster with
the pictures painted out, so a picture nobody boxed is read as type. A `leaf-reader` agent
looks at the leaf (`review/PP-NNN/grid.png`: the scan under a ruler, `mz/fig/`'s boxes
numbered) and writes `review/PP-NNN/leaf.json`, `#llm`. Two things come of it:

- **Its boxes and caption text publish unreviewed** into `llm/fig/`, under the text's
  `figures_publish` ruling, and stand wherever `gt/fig/` holds no page
  (`readings.fig_source`).
- **Its kind never does.** A leaf called blank or a plate leaves the text whole, and
  nothing downstream could say a page is missing. So such a leaf waits: a human looks at
  the contact sheet (`leaf sheet`) and `leaf mark` records their ruling (the editor,
  2026-12-26).

Measured blind against *The Chukchee*'s own keying on 24 unseen leaves (2026-12-26): every
kind right, 27 of 27 pictures and 23 of 23 captions found, none invented.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from . import figures as F
from . import provenance
from . import zones as zmod
from .layout import figures_publish, px
from .paths import all_refs, all_scans, leaf_path, review_dir, scan_for
from .readings import LLM_FIGS, draw, judge
from .refs import norm_ref

STEP = "harness leaf publish"
KINDS = ("text", *zmod.LEAF_KINDS)
CLASSES = ("held", "kind", "noted", "native", "sample", "plain")
#: The editor's rulings that a leaf a model called something else is text.
TEXT_RULED = Path("config/leaf_text.txt")
#: Px added round a caption box, whose edges the readers clip: of 51 captions 17 lost ink
#: at 0, none at 8 (2026-12-26).
CAPTION_PAD = 10
#: A museum's catalogue number, `(70/5637 b)`: a stacked fraction a few pixels high.
_CATALOGUE = re.compile(r"\d{2,3}/\d{3,5}(?!\d)")
_SCALE = re.compile(r"(?<![\d/?])\d{1,2}/\d{1,2}(?![\d/?])")
_FRACTIONS = {"1/2": "½", "1/3": "⅓", "2/3": "⅔", "1/4": "¼", "3/4": "¾", "1/5": "⅕",
              "2/5": "⅖", "3/5": "⅗", "4/5": "⅘", "1/6": "⅙", "5/6": "⅚", "1/7": "⅐",
              "1/8": "⅛", "3/8": "⅜", "5/8": "⅝", "7/8": "⅞", "1/9": "⅑", "1/10": "⅒"}
NO_RULING = ("this text carries no `figures_publish` ruling in project.json, so no page "
             "of it may stand on figure boxes nobody has keyed")


def machine_boxes(ref: str, root: Path = Path(".")) -> list[dict]:
    """`mz/fig/`'s pictures, in the order the grid numbers them P1, P2 …"""
    return [F.to_rect(b) for b in F.zones(ref, root, F.MZFIGDIR)
            if b["label"] == F.GRAPHIC]


def propose(refs: list[str], root: Path = Path(".")) -> None:
    """Give each leaf nobody has read the boxes its PDF places. Not one that is read: a
    verdict's `P1` is one of the boxes it was read against."""
    F.propose_from_pdf([r for r in refs if not leaf_path(r, root).exists()], root)


def boxes_sha(ref: str, root: Path = Path(".")) -> str:
    """What a verdict's `P1` meant: the digest of the boxes the grid numbered."""
    got = [[round(b[k]) for k in ("x0", "y0", "x1", "y1")]
           for b in machine_boxes(ref, root)]
    return hashlib.sha256(json.dumps(got).encode()).hexdigest()[:16]


def write_grid(ref: str, root: Path = Path(".")) -> Path:
    """The leaf as the reader sees it: a ruler every 200 px, the machine's boxes in red."""
    from PIL import Image, ImageDraw, ImageFont

    from .lines import NUMBER_FONT_PATH
    ref = norm_ref(ref)
    src = scan_for(ref, root)
    with Image.open(src) as im:
        img = im.convert("RGB")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(NUMBER_FONT_PATH, 34)
    except OSError:
        font = ImageFont.load_default()
    w, h = img.size
    for x in range(0, w, 200):
        d.line([(x, 0), (x, h)], fill=(168, 200, 226))
        d.text((x + 4, 2), str(x), fill=(20, 100, 160), font=font)
    for y in range(200, h, 200):
        d.line([(0, y), (w, y)], fill=(168, 200, 226))
        d.text((4, y - 40), str(y), fill=(20, 100, 160), font=font)
    for i, b in enumerate(machine_boxes(ref, root), 1):
        d.rectangle([b["x0"], b["y0"], b["x1"], b["y1"]], outline=(220, 0, 0), width=5)
        d.text((b["x0"] + 12, b["y0"] + 8), f"P{i}", fill=(220, 0, 0), font=font)
    out = review_dir(ref, root) / "grid.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, pnginfo=provenance.png_meta(F._sheet_producer(
        "harness leaf claim", "the leaf under a ruler, the machine's boxes numbered",
        {"ref": ref, "boxes_sha256": boxes_sha(ref, root)})))
    return out


def look(ref: str, box: list[int], root: Path = Path(".")) -> Path:
    """`box` of the grid at full size: where the reader checks an edge it placed."""
    from PIL import Image
    d = review_dir(norm_ref(ref), root)
    with Image.open(d / "grid.png") as im:
        x0, y0, x1, y1 = box
        got = (max(0, x0), max(0, y0), min(im.width, x1), min(im.height, y1))
        if got[0] >= got[2] or got[1] >= got[3]:
            raise ValueError(f"{box} is not on the {im.width}x{im.height} page")
        im.crop(got).save(d / "look.png")
    return d / "look.png"


def load(ref: str, root: Path = Path(".")) -> dict | None:
    p = leaf_path(ref, root)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def candidates(root: Path = Path(".")) -> list[str]:
    """Every leaf a human has neither boxed nor ruled to hold no picture."""
    splits, keyed = zmod.load_splits(root), set(all_refs(root, F.FIGDIR))
    return [r for r in all_scans(root) if r not in keyed
            and splits.get(r) not in ("blank", "cover", "apparatus")]


def text_ruled(root: Path = Path(".")) -> set[str]:
    p = Path(root) / TEXT_RULED
    if not p.exists():
        return set()
    return {norm_ref(s) for ln in p.read_text(encoding="utf-8").splitlines()
            if (s := ln.split("#")[0].strip())}


def as_keyed(line: str) -> str:
    """A model's caption line in the editor's keying.

    **A catalogue number's digits are never a model's to say.** The scans do not hold
    them, the editor keys `(??/????)`, and readers invent them, so each digit becomes a
    `?`. The rest is spelling: a printed fraction is one character, and a prime after a
    letter is the stress mark."""
    line = unicodedata.normalize("NFD", line.strip()).replace("\u2044", "/")
    line = _CATALOGUE.sub(lambda m: re.sub(r"\d", "?", m[0]), line)
    line = _SCALE.sub(lambda m: _FRACTIONS.get(m[0], m[0]), line)
    return re.sub("(?<=[^\\W\\d_])([\u0300-\u036f]*)[\u2032\u00b4]", "\\1\u02ca", line)


def caption_line(line: str, root: Path) -> tuple[str, list[str]]:
    """`as_keyed`, any `{key}` or `{?key}` in the line made the form it names first; and
    why one could not be."""
    refused: list[str] = []
    if "{" in line or "}" in line:
        from .lookup import expand
        line, refused = expand(line, root)
    return as_keyed(line), refused


def _box(v, size: tuple[int, int]) -> list[int] | None:
    if not (isinstance(v, list) and len(v) == 4
            and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v)):
        return None
    x0, y0, x1, y1 = (round(n) for n in v)
    return ([x0, y0, x1, y1] if 0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1]
            else None)


def issues(ref: str, root: Path = Path(".")) -> dict:
    """`{ref, verdict, blocks, errors, open}`. `errors` are the verdict's own faults and
    fail the gate; `open` is what a sound verdict still leaves for a human."""
    ref = norm_ref(ref)
    out = {"ref": ref, "verdict": None, "blocks": [], "errors": [], "open": []}
    err = out["errors"].append
    try:
        v = load(ref, root)
    except ValueError as e:
        err(f"not JSON: {e}")
        return out
    if v is None:
        err(f"no review/{ref}/leaf.json")
        return out
    if not isinstance(v, dict):
        err("not an object")
        return out
    out["verdict"] = v
    if extra := set(v) - {"ref", "kind", "boxes_sha256", "pictures", "captions", "notes"}:
        err(f"unknown field(s): {', '.join(sorted(extra))}")
    if v.get("ref") != ref:
        err(f"names {v.get('ref')!r}")
    if v.get("kind") not in KINDS:
        err(f"kind must be one of {', '.join(KINDS)}, not {v.get('kind')!r}")
    if v.get("boxes_sha256") != boxes_sha(ref, root):
        err("stale: `boxes_sha256` is not the digest of the boxes mz/fig/ holds now")
        return out
    lists = {k: v.get(k) for k in ("pictures", "captions", "notes")}
    if bad := [k for k, x in lists.items() if not isinstance(x, list)]:
        err(f"{', '.join(bad)} must be a list")
        return out
    if any(not (isinstance(n, str) and n.strip()) for n in v["notes"]):
        err("a note is a sentence")

    size, machine, pics = zmod.raster_size(ref, root), machine_boxes(ref, root), []
    for i, p in enumerate(v["pictures"], 1):
        got = None
        if isinstance(p, dict) and set(p) == {"keep"}:
            names = {f"P{n}": [round(b[k]) for k in ("x0", "y0", "x1", "y1")]
                     for n, b in enumerate(machine, 1)}
            got = names.get(p["keep"])
        elif isinstance(p, dict) and set(p) == {"box"}:
            got = _box(p["box"], size)
        if got is None:
            err(f"picture {i}: neither a machine box the grid numbers nor a box on the "
                f"{size[0]}x{size[1]} page: {p!r}")
        else:
            pics.append(got)
    caps, named = [], []
    for i, c in enumerate(v["captions"], 1):
        if not isinstance(c, dict) or set(c) != {"of", "box", "lines"}:
            err(f"caption {i}: takes `of`, `box` and `lines`")
            continue
        got = _box(c["box"], size)
        if got is None:
            err(f"caption {i}: not a box on the {size[0]}x{size[1]} page: {c['box']!r}")
        of = c["of"]
        if not (isinstance(of, list) and of
                and all(isinstance(n, int) and 1 <= n <= len(v["pictures"]) for n in of)):
            err(f"caption {i}: `of` lists the pictures it names, from 1: {of!r}")
            of = []
        lines = c["lines"]
        if not (isinstance(lines, list) and lines
                and all(isinstance(s, str) and s.strip() for s in lines)):
            err(f"caption {i}: `lines` is its text, one string a printed line")
            lines = []
        if got:
            read = [caption_line(s, root) for s in lines]
            for why in (w for _, refused in read for w in refused):
                err(f"caption {i}: {why}")
            caps.append(got)
            named.append((set(of), [s for s, _ in read]))
    if v.get("kind") in ("blank", "cover") and (pics or caps):
        err(f"a {v['kind']} holds no picture")
    if out["errors"]:
        return out

    out["blocks"] = [dict(zip(("x0", "y0", "x1", "y1"), b, strict=True), label=F.GRAPHIC)
                     for b in pics]
    pad = px(root, CAPTION_PAD)
    for b, (_, lines) in zip(caps, named, strict=True):
        out["blocks"].append({
            "label": F.FIGDESC, "lines": lines,
            "x0": max(0, b[0] - pad), "y0": max(0, b[1] - pad),
            "x1": min(size[0], b[2] + pad), "y1": min(size[1], b[3] + pad)})
    out["open"] = _open(ref, root, out["blocks"], [of for of, _ in named])
    return out


def _hung(pic: dict, blocks: list[dict]) -> dict | None:
    """The caption block `figures.paired` will hang on this picture."""
    def block(b):
        return {"hpos": b["x0"], "vpos": b["y0"],
                "width": b["x1"] - b["x0"], "height": b["y1"] - b["y0"]}
    reach = [(g, i, b) for i, b in enumerate(blocks) if b["label"] == F.FIGDESC
             and (g := F._gap(block(pic), block(b))) is not None]
    return min(reach)[2] if reach else None


def _open(ref: str, root: Path, blocks: list[dict], of: list[set]) -> list[str]:
    """Where a second witness disagrees: the PDF's photographs, and the page's geometry."""
    pics = [b for b in blocks if b["label"] == F.GRAPHIC]
    caps = [b for b in blocks if b["label"] == F.FIGDESC]
    out = []
    for im in F.pdf_images_for(ref, root).get("images") or []:
        if not any(F._overlaps(im["rect"], (p["x0"], p["y0"], p["x1"], p["y1"]))
                   for p in pics):
            out.append("the PDF sets a photograph at "
                       f"{','.join(map(str, im['rect']))} and no picture touches it")
    # `figures.paired` hangs captions by geometry, so the edition would show the picture
    # under the caption that picks, whatever the reader said.
    for i, p in enumerate(pics, 1):
        hung = [j for j, c in enumerate(caps, 1) if c is _hung(p, blocks)]
        said = [j for j, names in enumerate(of, 1) if i in names]
        if hung != said:
            out.append(f"picture {i}: the reader gives it caption {said or 'none'} and "
                       f"its place on the page {hung or 'none'}")
    return out


def unsettled(ref: str, root: Path = Path("."), splits: dict | None = None,
              ruled: set[str] | None = None) -> str:
    """The kind a model gave this leaf that no human has answered, or `""`."""
    v = load(ref, root) or {}
    kind = v.get("kind") or "text"
    if (kind == "text" or zmod.is_exempt(ref, root, splits)
            or ref in (text_ruled(root) if ruled is None else ruled)):
        return ""
    return kind


def mark(refs: list[str], root: Path = Path("."), text: list[str] = (),
         commit: bool = False) -> list[dict]:
    """The human's answer to the contact sheet: each leaf in `refs` is what the model
    called it, each in `text` is a text page after all."""
    text = [norm_ref(r) for r in text]
    rows = []
    for ref in dict.fromkeys([*map(norm_ref, refs), *text]):
        kind = unsettled(ref, root)
        if not kind:
            raise ValueError(f"{ref}: no model's kind is waiting on it")
        rows.append({"ref": ref, "called": kind, "now": "text" if ref in text else kind})
    if commit:
        for kind in {r["now"] for r in rows} - {"text"}:
            zmod.mark([r["ref"] for r in rows if r["now"] == kind], kind, root, commit=True)
        if text:
            p = Path(root) / TEXT_RULED
            p.parent.mkdir(parents=True, exist_ok=True)
            head = "" if p.exists() else ("# Leaves a model called something else and the "
                                          "editor ruled text (`harness leaf mark --text`).\n")
            with p.open("a", encoding="utf-8") as fh:
                fh.write(head + "".join(f"{r}\n" for r in text))
    return rows


def check(ref: str, root: Path = Path(".")) -> dict:
    """`issues`, and `held`: why the page may not publish, empty where it may."""
    ref = norm_ref(ref)
    if F.alto_for(ref, root).exists():
        return {"ref": ref, "verdict": None, "blocks": [], "errors": [], "open": [],
                "held": ["a human keyed it in gt/fig/"]}
    rec = issues(ref, root)
    held = rec["errors"] + rec["open"]
    if kind := unsettled(ref, root):
        held = [*held, f"called {kind}: a human settles that (`harness leaf sheet`)"]
    return {**rec, "held": held}


def publish(ref: str, root: Path = Path("."), commit: bool = False) -> dict:
    """Lay one leaf's boxes and captions into `llm/fig/`. A held leaf is a `ValueError`.

    **A leaf with no picture gets no file**, the store's own way of saying so, and one
    left from an earlier verdict is removed."""
    if not figures_publish(root):
        raise ValueError(NO_RULING)
    rec = check(ref, root)
    ref, blocks = rec["ref"], [dict(b) for b in rec["blocks"]]
    if rec["held"]:
        raise ValueError(f"{ref}: {'; '.join(rec['held'])}")
    row = {"ref": ref, "pictures": sum(b["label"] == F.GRAPHIC for b in blocks),
           "captions": sum(b["label"] == F.FIGDESC for b in blocks),
           "notes": len(rec["verdict"]["notes"])}
    if not commit:
        return row
    dest = F.alto_for(ref, root, LLM_FIGS)
    if not blocks:
        dest.unlink(missing_ok=True)
        return row
    for n, b in enumerate(sorted(blocks, key=lambda b: (b["y0"], b["x0"])), 1):
        b["id"] = f"fig_{ref}_{n:03d}"
    text = {b["id"]: b["lines"] for b in blocks if "lines" in b}
    # A picture whose caption is set on its side stands up with a quarter turn
    # (`figures.suggest_turns`' rule): its caption is the one its place gives it.
    turned = {b["id"] for b in blocks if b["label"] == F.GRAPHIC
              and (c := _hung(b, blocks)) and c["y1"] - c["y0"] > c["x1"] - c["x0"]}
    tree = zmod.build_alto(ref, blocks, zmod.raster_size(ref, root), id_prefix="fig_",
                           root=root)
    for blk in tree.iter("{*}TextBlock"):
        if blk.get("ID") in text:
            F._add_text_line(blk, text[blk.get("ID")])
        if blk.get("ID") in turned:
            blk.set("ROTATION", "90")
    desc = tree.getroot().find(f"{{{zmod.ALTO_NS}}}Description")
    desc.append(provenance.alto_processing(provenance.Producer(
        step=STEP, label="a model's verdict applied", kind="rule", version="1",
        inputs={"boxes_sha256": rec["verdict"]["boxes_sha256"],
                "verdict": f"review/{ref}/leaf.json",
                "verdict_sha256": provenance.digest(leaf_path(ref, root))})))
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = zmod.tmp_for(dest)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", pretty_print=True)
    tmp.replace(dest)
    return row


def unready(ref: str, root: Path = Path(".")) -> str:
    """Why this page's figures are not settled enough to build on, or `""`. Asked by
    `zones publish`, for a text under the ruling: a page nobody looked at for pictures
    was read with them still in it."""
    ref = norm_ref(ref)
    if not figures_publish(root) or F.alto_for(ref, root).exists():
        return ""
    if held := check(ref, root)["held"]:
        return f"its figures: {'; '.join(held)}"
    if check(ref, root)["blocks"] and not F.alto_for(ref, root, LLM_FIGS).exists():
        return "its figure boxes are not published (`harness leaf publish`)"
    return ""


def _sampled(ref: str, root: Path) -> bool:
    ruling = figures_publish(root)
    return bool(ruling) and draw(ref, "figures", root) < ruling["sample"]


def triage(refs: list[str], root: Path = Path("."), tick=None) -> list[dict]:
    """`{ref, class, why}` for each leaf. `native` is a caption bearing inventory notation,
    which a model's reading never settles. **The sample is of leaves with a picture**: a
    save cannot record that a human looked and found none, and a picture missed is ink
    outside every band, which holds the page at `zones publish`."""
    from . import keying
    from .parallel import ptrack
    from .review import tier1_glyphs
    rules, rows = keying.rules(root), []
    for ref in ptrack(refs, tick):
        rec, kind = check(ref, root), unsettled(ref, root)
        notes = (rec["verdict"] or {}).get("notes") or []
        native = [s for b in rec["blocks"] for s in b.get("lines", ())
                  if tier1_glyphs(s, rules)]
        if rec["errors"] or rec["open"] or (rec["held"] and not kind):
            cls, why = "held", "; ".join(rec["errors"] + rec["open"] or rec["held"])
        elif kind:
            cls, why = "kind", f"called {kind}"
        elif notes:
            cls, why = "noted", "; ".join(notes)
        elif native:
            cls, why = "native", "; ".join(native)
        else:
            cls, why = ("sample" if rec["blocks"] and _sampled(rec["ref"], root)
                        else "plain"), ""
        rows.append({"ref": rec["ref"], "class": cls, "why": why})
    return rows


def differs(ref: str, root: Path = Path(".")) -> bool:
    """Did the human's save add, drop or move a box the model published? An edge nudged
    is not an error: two boxes are one while they share half their area."""
    a, b = (F.zones(ref, root, s) for s in (LLM_FIGS, F.FIGDIR))
    for label in (F.GRAPHIC, F.FIGDESC):
        x, y = ([F.to_rect(z) for z in s if z["label"] == label] for s in (a, b))
        if len(x) != len(y) or any(max(F._iou(p, q) for q in y) < 0.5 for p in x):
            return True
    return False


def estimate(root: Path = Path(".")) -> dict:
    """What the sampled leaves a human has since saved say of the ones nobody opens."""
    ruling = figures_publish(root)
    if not ruling:
        raise ValueError(NO_RULING)
    drawn = n = k = 0
    for ref in all_refs(root, LLM_FIGS):
        if (load(ref, root) or {}).get("notes") or not _sampled(ref, root):
            continue
        drawn += 1
        if F.alto_for(ref, root).exists():
            n, k = n + 1, k + differs(ref, root)
    return judge(k, n, drawn, ruling["max_error"])
