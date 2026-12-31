"""What is on each leaf, before anything is read: its kind, its pictures, its captions.

**The first model pass on a scan.** `lines predict` and `zones predict` read a raster with
the pictures painted out, so a picture nobody boxed is read as type. A `leaf-reader` agent
looks at the leaf (`review/PP-NNN/grid.png`: the scan under a ruler, `mz/fig/`'s boxes
numbered) and writes `review/PP-NNN/leaf.json`, `#llm`. Two things come of it:

- **Its boxes and caption text go in unreviewed** (`accept`), into `llm/fig/`, and stand
  wherever the editor has not saved the leaf (`readings.fig_source`).
- **Its kind counts once a second reader agrees** (`agents_say`): a leaf called blank or a
  plate leaves the text whole, and nothing downstream could say a page is missing. Until
  then it is text (the editor, 2026-12-27).

What is left to ask is `asked`'s; `answer` makes one thing the editor's, `save` the whole
leaf.

Measured blind against *The Chukchee*'s own keying on 24 unseen leaves (2026-12-26): every
kind right, 27 of 27 pictures and 23 of 23 captions found, none invented.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from functools import partial
from pathlib import Path

from . import figures as F
from . import folios, provenance
from . import zones as zmod
from .atomic import write_atomic
from .layout import px, stem_for
from .paths import all_refs, all_scans, leaf_path, review_dir, scan_for
from .readings import LLM_FIGS
from .refs import norm_ref

STEP = "harness leaf accept"
KINDS = ("text", *zmod.LEAF_KINDS)
#: Beside `leaf.json` in `review/PP-NNN/`: a second reader's verdict, and what the editor has
#: said of single pictures and captions.
SECOND, ANSWERS = "leaf_second.json", "leaf_answers.json"
#: Px added round a caption box, whose edges the readers clip: of 51 captions 17 lost ink
#: at 0, none at 8 (2026-12-26).
CAPTION_PAD = 10
#: A museum's catalogue number, `(70/5637 b)`: a stacked fraction a few pixels high.
_CATALOGUE = re.compile(r"[\d?]{2,3}/[\d?]{3,5}(?![\d?])")
_SCALE = re.compile(r"(?<![\d/?])\d{1,2}/\d{1,2}(?![\d/?])")
_FRACTIONS = {"1/2": "½", "1/3": "⅓", "2/3": "⅔", "1/4": "¼", "3/4": "¾", "1/5": "⅕",
              "2/5": "⅖", "3/5": "⅗", "4/5": "⅘", "1/6": "⅙", "5/6": "⅚", "1/7": "⅐",
              "1/8": "⅛", "3/8": "⅜", "5/8": "⅝", "7/8": "⅞", "1/9": "⅑", "1/10": "⅒"}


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
    """The leaf as the reader sees it: a ruler every 200 px, the machine's boxes in red. Its
    numbers grow with the resolution, since the reader sees every leaf scaled to one size."""
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    from .lines import NUMBER_FONT_PATH
    ref = norm_ref(ref)
    src = scan_for(ref, root)
    with Image.open(src) as im:
        img = im.convert("RGB")
    ruler = Image.new("RGB", img.size, "white")
    d = ImageDraw.Draw(ruler)
    try:
        font = ImageFont.truetype(NUMBER_FONT_PATH, px(root, 34))
    except OSError:
        font = ImageFont.load_default()
    w, h = img.size
    for x in range(0, w, 200):
        d.line([(x, 0), (x, h)], fill=(168, 200, 226))
        d.text((x + 4, 2), str(x), fill=(20, 100, 160), font=font)
    for y in range(200, h, 200):
        d.line([(0, y), (w, y)], fill=(168, 200, 226))
        d.text((4, y - px(root, 40)), str(y), fill=(20, 100, 160), font=font)
    img = ImageChops.darker(img, ruler)         # under the ink, so no line hides a stroke
    d = ImageDraw.Draw(img)
    for i, b in enumerate(machine_boxes(ref, root), 1):
        d.rectangle([b["x0"], b["y0"], b["x1"], b["y1"]], outline=(220, 0, 0), width=px(root, 5))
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


def load(ref: str, root: Path = Path("."), name: str = "leaf.json") -> dict | None:
    p = review_dir(ref, root) / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def candidates(root: Path = Path(".")) -> list[str]:
    """Every leaf the editor has neither saved nor ruled to hold no picture."""
    splits = zmod.own_splits(root)
    keyed = {*all_refs(root, F.FIGDIR), *F.none_refs(root)}
    return [r for r in all_scans(root) if r not in keyed
            and splits.get(r) not in ("blank", "cover", "apparatus")]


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


def folded(line: str, root: Path) -> str:
    """`line` (NFD) in the text's own codepoints: its folds, and a dot above a `g` set below
    where the notation has only that one."""
    from . import keying
    from .detectors import DOT_ABOVE_G
    rules = keying.rules(root)
    line = rules.fold(line)
    return DOT_ABOVE_G.sub("g\u0323", line) if rules.on("dot_above_g") else line


def caption_line(line: str, root: Path) -> tuple[str, list[str]]:
    """`as_keyed` and `folded`, any `{key}` or `{?key}` in the line made the form it names
    first; and why one could not be."""
    refused: list[str] = []
    if "{" in line or "}" in line:
        from .lookup import expand
        line, refused = expand(line, root)
    return folded(as_keyed(line), root), refused


def _box(v, size: tuple[int, int]) -> list[int] | None:
    if not (isinstance(v, list) and len(v) == 4
            and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v)):
        return None
    x0, y0, x1, y1 = (round(n) for n in v)
    return ([x0, y0, x1, y1] if 0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1]
            else None)


def issues(ref: str, root: Path = Path("."), name: str = "leaf.json") -> dict:
    """`{ref, verdict, blocks, errors, open, photographs, hung}`. `errors` are the verdict's
    own faults and fail the gate; `open` is where a sound one and a second witness differ, in
    words, and the last two the same as boxes. `name` is `SECOND` for the second reading."""
    ref = norm_ref(ref)
    out = {"ref": ref, "verdict": None, "blocks": [], "errors": [], "open": [],
           "photographs": [], "hung": []}
    err = out["errors"].append
    try:
        v = load(ref, root, name)
    except ValueError as e:
        err(f"not JSON: {e}")
        return out
    if v is None:
        err(f"no review/{ref}/{name}")
        return out
    if not isinstance(v, dict):
        err("not an object")
        return out
    out["verdict"] = v
    if extra := set(v) - {"ref", "kind", "boxes_sha256", "folio", "pictures", "captions",
                         "notes"}:
        err(f"unknown field(s): {', '.join(sorted(extra))}")
    if v.get("ref") != ref:
        err(f"names {v.get('ref')!r}")
    if v.get("kind") not in KINDS:
        err(f"kind must be one of {', '.join(KINDS)}, not {v.get('kind')!r}")
    if v.get("folio") and folios.key(v["folio"]) is None:
        err(f"folio is the page number the leaf prints, 90 or VI, not {v['folio']!r}")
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
    out["photographs"], out["hung"] = _open(ref, root, out["blocks"], [o for o, _ in named])
    out["open"] = [*(f"the PDF sets a photograph at {','.join(map(str, r))} and no picture "
                     "touches it" for r in out["photographs"]), *(w for _, w in out["hung"])]
    return out


def _hung(pic: dict, blocks: list[dict]) -> dict | None:
    """The caption block `figures.paired` will hang on this picture."""
    def block(b):
        return {"hpos": b["x0"], "vpos": b["y0"],
                "width": b["x1"] - b["x0"], "height": b["y1"] - b["y0"]}
    reach = [(g, i, b) for i, b in enumerate(blocks) if b["label"] == F.FIGDESC
             and (g := F._gap(block(pic), block(b))) is not None]
    return min(reach)[2] if reach else None


def _open(ref: str, root: Path, blocks: list[dict], of: list[set]) -> tuple[list, list]:
    """Where a second witness disagrees: the PDF's photographs, and the page's geometry, each
    of these with the picture's box."""
    pics = [b for b in blocks if b["label"] == F.GRAPHIC]
    caps = [b for b in blocks if b["label"] == F.FIGDESC]
    missed = [im["rect"] for im in F.pdf_images_for(ref, root).get("images") or []
              if not any(F._overlaps(im["rect"], tuple(xy(p))) for p in pics)]
    out = []
    # `figures.paired` hangs captions by geometry, so the edition would show the picture
    # under the caption that picks, whatever the reader said.
    for i, p in enumerate(pics, 1):
        hung = [j for j, c in enumerate(caps, 1) if c is _hung(p, blocks)]
        said = [j for j, names in enumerate(of, 1) if i in names]
        if hung != said:
            out.append((xy(p), f"picture {i}: the reader gives it caption {said or 'none'} "
                        f"and its place on the page {hung or 'none'}"))
    return missed, out


def unsettled(ref: str, root: Path = Path("."), splits: dict | None = None,
              ruled: set[str] | None = None) -> str:
    """The kind but text a reader gave this leaf, which the editor has said nothing of; or
    `""`. `splits` is an `own_splits` the caller holds, `ruled` a `text_ruled`."""
    kind = (load(ref, root) or {}).get("kind") or "text"
    if (kind == "text" or ref in (zmod.own_splits(root) if splits is None else splits)
            or ref in (zmod.text_ruled(root) if ruled is None else ruled)):
        return ""
    return kind


#: The least mark that counts as ink, in square px at 300 dpi, and the share of the page's
#: short side at each edge that is the scanner's.
SPECK, EDGE = 30, 0.03


def no_ink(ref: str, root: Path = Path(".")) -> bool:
    """Is there nothing at all on the scan? Bitonal leaves only: a photograph of paper is
    never empty. Of the two finished books' 54 blanks it knows 43 and calls nothing else one
    (2026-12-27); a blank with a stray mark on it goes to a second reader."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage

    from .layout import dpi
    with Image.open(scan_for(norm_ref(ref), root)) as im:
        if im.mode != "1":
            return False
        dark = ~np.asarray(im)
    h, w = dark.shape
    m = int(EDGE * min(h, w))
    marks, n = ndimage.label(dark, structure=np.ones((3, 3)))
    if not n:
        return True
    size, least = np.bincount(marks.ravel())[1:], SPECK * (dpi(root) / 300) ** 2
    return not any(size[i] >= least and y.start > m and x.start > m
                   and y.stop < h - m and x.stop < w - m
                   for i, (y, x) in enumerate(ndimage.find_objects(marks)))


#: The leaves a rule finds no picture on, `{by, refs}`.
PLAIN = Path(F.MZFIGDIR) / "_plain.json"
#: Taller than any type, in px at 300 dpi: 0.3 inch. So are a table's lines, a brace, a scratch on
#: the paper and a blot that joins two lines of type, and those leaves go to a reader for nothing.
TALL = 90


def tall_mark(ref: str, root: Path = Path(".")) -> bool:
    """Is there a connected mark on the scan taller than type, or no telling? The scanner's own
    marks in the margin (`EDGE`) are no picture; one that reaches in from it may be."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage

    from .layout import dpi
    with Image.open(scan_for(norm_ref(ref), root)) as im:
        if im.mode != "1":
            return True
        dark = ~np.asarray(im)
    k = max(1, dpi(root) // 150)                    # any ink in the square: no stroke is lost
    h, w = (n // k * k for n in dark.shape)
    dark = dark[:h, :w].reshape(h // k, k, w // k, k).any((1, 3))
    h, w = dark.shape
    m, marks = int(EDGE * min(h, w)), ndimage.label(dark, structure=np.ones((3, 3)))[0]
    return any((y.stop - y.start) * k > px(root, TALL)
               and y.stop > m and x.stop > m and y.start < h - m and x.start < w - m
               for y, x in ndimage.find_objects(marks))


def plain(root: Path = Path(".")) -> set[str]:
    p = Path(root) / PLAIN
    return set(json.loads(p.read_text(encoding="utf-8"))["refs"]) if p.exists() else set()


def find_plain(refs: list[str], root: Path = Path("."), tick=None) -> list[str]:
    """The leaves of these that hold no picture by two tests nobody need rule on: the PDF sets
    none, and no mark is taller than type. Kept in `mz/fig/`, and they wait for no reader.

    **It cannot see a picture made of small marks.** Of the 1,076 leaves of *The Chukchee* and
    the *Materials* whose PDFs set none it passes two that have one, a chart of stars and a
    family tree in type (2026-12-31), so a book's contact sheets are still looked over."""
    from .parallel import pmap
    placed = F.pdf_images(root)
    todo = [r for r in map(norm_ref, refs) if (e := placed.get(r)) and e.get("master")
            and not e.get("images") and scan_for(r, root).exists()]
    tall = pmap(partial(tall_mark, root=root), todo, tick=tick)
    got = [r for r, t in zip(todo, tall, strict=True) if not t]
    p = Path(root) / PLAIN
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps({"by": provenance.encode(provenance.Producer(
        step="harness leaf queue", label="no picture placed and no mark taller than type",
        kind="rule", version="1", inputs={"manifest": F.PDF_IMAGES})),
        "refs": sorted(plain(root) - set(refs) | set(got))}, indent=1) + "\n")
    return got


def agents_say(ref: str, root: Path = Path(".")) -> tuple[str, str]:
    """`(kind, why)`: what agents make of this leaf. **Anything but text takes two**: a
    second reader told nothing of the first (`leaves_twice`), or, for a blank, a scan with no
    ink on it. Until then, and where the two disagree, it is text."""
    first = (load(ref, root) or {}).get("kind") or "text"
    if first == "text":
        return "text", ""
    second = (load(ref, root, SECOND) or {}).get("kind")
    if second and second != "text":
        return first, "" if second == first else f"or {second}: two readers differ"
    if second:
        return "text", f"called {first}, and text by a second reader"
    if first == "blank" and no_ink(ref, root):
        return "blank", ""
    return "text", f"called {first}; waits for a second reader"


# --- the editor's answers, an item at a time ---------------------------------

def answers(ref: str, root: Path = Path(".")) -> dict:
    """`{blocks, notes}`: what the editor has said of single pictures and captions of a leaf
    whose rest is a reader's. A block is `{id, label, over, gone, box, lines, turn}`: it
    stands in place of what a reader boxed at `over`, whatever reading that is."""
    p = review_dir(ref, root) / ANSWERS
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"blocks": [],
                                                                        "notes": False}


def answered(ref: str, root: Path = Path(".")) -> set[str]:
    """The block numbers of the leaf that are the editor's."""
    return {b["id"] for b in answers(ref, root)["blocks"] if not b["gone"]}


def xy(b: dict) -> list[int]:
    return [b[k] for k in ("x0", "y0", "x1", "y1")]


def same_box(a: list[int], b: list[int]) -> bool:
    """Are these two boxes one picture? They share half their area."""
    return F._iou(*(dict(zip(("x0", "y0", "x1", "y1"), v, strict=True)) for v in (a, b))) >= 0.5


def _over(blk: dict, said: list[dict]) -> dict | None:
    return next((a for a in said if a["label"] == blk["label"] and a["over"]
                 and same_box(a["over"], xy(blk))), None)


def items(ref: str, root: Path = Path("."), rec: dict | None = None) -> list[dict]:
    """The leaf's pictures and captions as they stand: `{id, label, x0 … y1, lines, turn,
    by}`, the reader's numbered down the page, the editor's answers in place of theirs."""
    ref = norm_ref(ref)
    if F.saved(ref, root):
        text, turned = F._caption_text(ref, root, F.FIGDIR), F.turns(ref, root)
        return [{**F.to_rect(b), "id": (z := F.zone_suffix(b["id"])), "label": b["label"],
                 "lines": (text.get(z) or {}).get("lines") or [],
                 "turn": turned.get(b["id"]), "by": "editor"} for b in F.zones(ref, root)]
    rec = issues(ref, root) if rec is None else rec
    said = answers(ref, root)["blocks"]
    base = [dict(b, id=f"{n:03d}") for n, b in enumerate(
        sorted(rec["blocks"], key=lambda b: (b["y0"], b["x0"])), 1)]
    for b in base:
        # A picture whose caption is set on its side stands up with a quarter turn
        # (`figures.suggest_turns`' rule): its caption is the one its place gives it.
        c = _hung(b, base) if b["label"] == F.GRAPHIC else None
        b |= {"lines": b.get("lines") or [], "by": "reader",
              "turn": 90 if c and c["y1"] - c["y0"] > c["x1"] - c["x0"] else None}
    taken = {a["id"] for a in said}
    free = max((int(i) for i in {*taken, *(b["id"] for b in base)}), default=0)
    out = []
    for b in base:
        if _over(b, said):
            continue
        if b["id"] in taken:                # another reading's numbers
            free += 1
            b["id"] = f"{free:03d}"
        out.append(b)
    out += [{"id": a["id"], "label": a["label"], "lines": a["lines"], "turn": a["turn"],
             "by": "editor", **dict(zip(("x0", "y0", "x1", "y1"), a["box"], strict=True))}
            for a in said if not a["gone"]]
    return sorted(out, key=lambda b: (b["y0"], b["x0"]))


def _keep(ref: str, root: Path, said: dict) -> None:
    write_atomic(review_dir(ref, root) / ANSWERS,
                 json.dumps(said, ensure_ascii=False, indent=1) + "\n")


def answer_kind(refs: list[str], kind: str, root: Path = Path("."),
                commit: bool = False) -> list[dict]:
    """The editor's word on what these leaves are. A leaf that is not text loses its zone
    files, `.prev` kept (`zones.clear_leaf`)."""
    refs = [norm_ref(r) for r in refs]
    if kind != "text":
        return zmod.mark(refs, kind, root, commit=commit)
    was = zmod.load_splits(root)
    if commit:
        zmod.rule_text(refs, root)
    return [{"ref": r, "was": was.get(r, ""), "now": "text", "dropped": 0} for r in refs]


def contradicted(refs: list[str], kind: str, root: Path = Path(".")) -> str:
    """What readers called these leaves, where `kind` is what none of them said and the editor
    has not said already; or `""`. A leaf two readers call differently is the editor's to
    settle, so either word is no contradiction."""
    own, text, said = zmod.own_splits(root), zmod.text_ruled(root), {}
    for ref in map(norm_ref, refs):
        if (own.get(ref) or ("text" if ref in text else "")) == kind:
            continue
        read = [v["kind"] for n in ("leaf.json", SECOND) if (v := load(ref, root, n))]
        if read and kind not in read:
            said.setdefault(read[0], []).append(ref)
    return "; ".join(f"{', '.join(rs)}: a reader called {'it' if len(rs) == 1 else 'them'} {k}"
                     for k, rs in said.items())


def answer_folio(ref: str, n: str, printed: bool, root: Path = Path("."),
                 commit: bool = False) -> dict:
    """The editor's word on a leaf's page number, `""` that it has none on file. Refused for
    a leaf something else already numbers: a number has one home."""
    ref = norm_ref(ref)
    was = folios.recorded(root).get(ref)
    if n and folios.key(n) is None:
        raise ValueError(f"{n!r} is no page number: 90, or VI")
    if n and (other := numbered(ref, root)):
        raise ValueError(f"{ref} is numbered already: {other}")
    if commit:
        folios.record(ref, n, printed, root)
    return {"ref": ref, "was": folios.shown(was.n) if was else "",
            "now": folios.shown(folios.key(n) or "") if n else "none",
            "printed": printed if n else ""}


def numbered(ref: str, root: Path) -> str:
    """The number the page itself, or a printed list's store, gives this leaf; or ""."""
    from . import apparatus
    from .state import _tei_facts
    facts = _tei_facts(Path(root) / "tei" / f"{stem_for(ref, root)}.xml") or {}
    if facts.get("n"):
        return facts["n"]
    return next((n for run in apparatus.load_runs(root) for r, n in apparatus.printed_folios(
        apparatus.store_for(run, root)["source"]).items() if r == ref), "")


def answer(ref: str, item: str, root: Path = Path("."), box: list[int] | None = None,
           lines: list[str] | None = None, turn: int | None = None, gone: bool = False,
           commit: bool = False, redo: bool = True) -> dict:
    """Make one picture or caption the editor's, the rest of the leaf left as it was. With
    nothing changed, it is right as it stands. `item` is its number (`items`),
    `+picture` or `+caption` for one nobody boxed, or `notes`: the reader's notes are dealt
    with. `redo` false leaves the leaf to be taken again by the caller's last answer."""
    ref, saved = norm_ref(ref), F.saved(ref, root)
    rec = {"errors": [], "blocks": []} if saved else issues(ref, root)
    if rec["errors"]:
        raise ValueError(f"{ref}: {'; '.join(rec['errors'])}")
    said = answers(ref, root)
    if item == "notes":
        if commit:
            _keep(ref, root, said | {"notes": True})
        return {"ref": ref, "item": item, "now": "dealt with"}
    size, have = zmod.raster_size(ref, root), items(ref, root, rec)
    if box is not None and (box := _box(box, size)) is None:
        raise ValueError(f"not a box on the {size[0]}x{size[1]} page")
    if item in ("+picture", "+caption"):
        if box is None:
            raise ValueError(f"{item}: where is it? --box")
        old = {"label": F.GRAPHIC if item == "+picture" else F.FIGDESC, "lines": [],
               "turn": None, "id": f"{_free(ref, root, have, said):03d}"}
        over = box if gone else None
    else:
        old = next((b for b in have if b["id"] == item), None)
        if old is None:
            raise ValueError(f"{ref} has no {item}: it holds "
                             f"{', '.join(b['id'] for b in have) or 'no picture'}")
        was = next((a for a in said["blocks"] if a["id"] == item and not a["gone"]), None)
        over = was["over"] if was else xy(old)
    caption = old["label"] == F.FIGDESC
    if lines is not None:
        if not caption:
            raise ValueError(f"{item} is a picture: only a caption has text")
        lines = [typed(s, root) for s in lines]
    if turn is not None and (caption or turn not in F.TURNS):
        raise ValueError(f"a turn is one of {', '.join(map(str, F.TURNS))}, and a picture's")
    new = {"id": old["id"], "label": old["label"], "over": over, "gone": gone,
           "box": box or xy(old), "lines": old["lines"] if lines is None else lines,
           "turn": old["turn"] if turn is None else turn}
    if caption and not gone and not any(new["lines"]):
        raise ValueError(f"{item}: a caption says something. --text, a line at a time")
    row = {"ref": ref, "item": new["id"], "what": "caption" if caption else "picture",
           "now": "gone" if gone else ",".join(map(str, new["box"])),
           "turn": new["turn"] or "", "text": " / ".join(new["lines"]),
           "read off the old picture": ""}
    if not commit:
        return row
    if saved:
        rest = [b for b in have if b["id"] != new["id"]]
        if not gone:
            rest.append(new | dict(zip(("x0", "y0", "x1", "y1"), new["box"], strict=True)))
        row["read off the old picture"] = save(ref, rest, root)
        return row
    kept = [a for a in said["blocks"] if a["id"] != new["id"]]
    _keep(ref, root, said | {"blocks": [*kept, new]})
    if redo and F.accepted(ref, root):
        row["read off the old picture"] = accept(ref, root, commit=True)["read off the old picture"]
    return row


def _free(ref: str, root: Path, have: list[dict], said: dict) -> int:
    return max(F.highest(ref, root), *(int(b["id"]) for b in [*have, *said["blocks"]])) + 1


def typed(line: str, root: Path) -> str:
    """A caption line as the editor types it: `{key}` and `{?key}` made their forms, and a
    mark no letter of the notation carries refused."""
    from . import keying
    from .detectors import unlicensed_marks
    from .lookup import expand
    line, refused = expand(line, root) if "{" in line or "}" in line else (line, [])
    if refused:
        raise ValueError("; ".join(refused))
    line = folded(unicodedata.normalize("NFD", line.strip()), root)
    if bad := unlicensed_marks(line, keying.rules(root)):
        raise ValueError("unlicensed mark: " + "; ".join(
            f"{h['mark']} on {h['base']} in {h['context']!r}" for h in bad))
    return line


def save(ref: str, blocks: list[dict], root: Path = Path(".")) -> str:
    """The editor's word on the whole of a leaf's pictures and captions, none among them:
    into `gt/fig/`, its painted page and crops redone. Returns `accept`'s last column."""
    ref = norm_ref(ref)
    blocks = [b | ({"lines": [typed(s, root) for s in b["lines"]]} if b.get("lines") else {})
              for b in blocks]
    was = drawn(ref, root)
    if blocks:
        F.save_figs(ref, [b | {"id": f"fig_{ref}_{b['id']}"} if b.get("id") else b
                          for b in blocks], root, drop_text=True)
    else:
        F.rule_none(ref, root)
    return redraw(ref, root, was)


# --- into the text -----------------------------------------------------------

def drawn(ref: str, root: Path) -> list:
    return sorted((b["label"], b["hpos"], b["vpos"], b["width"], b["height"])
                  for b in F.page_zones(ref, root))


def redraw(ref: str, root: Path, was: list) -> str:
    """Paint the leaf's boxes out of its raster and cut its pictures again, and say which of
    its lines were read off the raster as it was before."""
    zmod.blot_one(ref, root)
    crops = Path(root) / F.CROPDIR
    F.write_crops(ref, crops, root)
    want = {F.crop_name(ref, F.zone_suffix(b["id"]), root)
            for b in F.page_zones(ref, root) if b["label"] == F.GRAPHIC}
    for p in crops.glob(f"{stem_for(ref, root)}-*.png"):
        if p.name not in want:
            p.unlink()
    if was == drawn(ref, root):
        return ""
    return " ".join(s for s in ("mz/ocr", "llm/ocr", "gt/ocr", "mz/zones")
                    if (Path(root) / s / f"{stem_for(ref, root)}.xml").exists())


def accept(ref: str, root: Path = Path("."), commit: bool = False) -> dict:
    """Take a reader's leaf as it stands, `#llm`, the editor's answers in it: its boxes and
    captions into `llm/fig/`, what it is into `llm/zones/`'s lists. **No question holds it**
    (`asked` lists them); a verdict that fails its gate is a `ValueError`, as is a leaf the
    editor has saved."""
    ref = norm_ref(ref)
    if F.saved(ref, root):
        raise ValueError(f"{ref}: the editor has saved it")
    rec = issues(ref, root)
    if rec["errors"]:
        raise ValueError(f"{ref}: {'; '.join(rec['errors'])}")
    kind, why = agents_say(ref, root)
    own = zmod.own_splits(root).get(ref) or ("text" if ref in zmod.text_ruled(root) else "")
    own = "text" if own in zmod.TEXT_SPLITS else own
    blocks = items(ref, root, rec)
    row = {"ref": ref, "kind": own or kind, "by": "editor" if own else "agents",
           "why": "" if own else why,
           "pictures": sum(b["label"] == F.GRAPHIC for b in blocks),
           "captions": sum(b["label"] == F.FIGDESC for b in blocks),
           "read off the old picture": ""}
    if not commit:
        return row
    if own != kind:
        zmod.set_agents_kinds({ref: "" if kind == "text" else kind}, root)
    # A page of text says its own number, off its running title.
    out_of_text = row["kind"] != "text" and not numbered(ref, root)
    folios.record(ref, rec["verdict"].get("folio") if out_of_text else None, True, root,
                  folios.AGENTS)
    was, new = drawn(ref, root), not F.accepted(ref, root)
    if _lay(ref, root, rec, blocks) or new:
        row["read off the old picture"] = redraw(ref, root, was)
    return row


def _lay(ref: str, root: Path, rec: dict, blocks: list[dict]) -> bool:
    """Write `llm/fig/`'s page, or its name in the list of leaves with no picture. False
    where the page already said so."""
    dest, highest = F.alto_for(ref, root, LLM_FIGS), F.highest(ref, root)
    F.set_none(ref, root, LLM_FIGS, not blocks)
    if not blocks:
        had = dest.exists()
        dest.unlink(missing_ok=True)
        F.spend(ref, root, highest, LLM_FIGS)
        return had
    blocks = [b | {"id": f"fig_{ref}_{b['id']}"} for b in blocks]
    by = {b["id"]: b for b in blocks}
    tree = zmod.build_alto(ref, blocks, zmod.raster_size(ref, root), id_prefix="fig_",
                           root=root)
    for blk in tree.iter("{*}TextBlock"):
        b = by[blk.get("ID")]
        if b["label"] == F.FIGDESC:
            F._add_text_line(blk, b["lines"])
        elif b["turn"] is not None:
            blk.set("ROTATION", str(b["turn"]))
    desc = tree.getroot().find(f"{{{zmod.ALTO_NS}}}Description")
    said = review_dir(ref, root) / ANSWERS
    desc.append(provenance.alto_processing(provenance.Producer(
        step=STEP, label="a model's verdict applied", kind="rule", version="2",
        inputs={"boxes_sha256": rec["verdict"]["boxes_sha256"],
                "verdict": f"review/{ref}/leaf.json",
                "verdict_sha256": provenance.digest(leaf_path(ref, root)),
                **({"answers_sha256": provenance.digest(said)} if said.exists() else {})})))
    from lxml import etree
    doc = etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=True)
    if dest.exists() and dest.read_bytes() == doc:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = zmod.tmp_for(dest)
    tmp.write_bytes(doc)
    tmp.replace(dest)
    F.spend(ref, root, highest, LLM_FIGS)
    return True


def unready(ref: str, root: Path = Path(".")) -> str:
    """Why this page may not be zoned yet, or `""`. Asked by `zones accept`: a page nobody
    has looked at for pictures was read with them still in it. An open question is no
    reason."""
    ref = norm_ref(ref)
    if (F.saved(ref, root) or F.accepted(ref, root)
            or zmod.alto_for(ref, root, "llm/zones").exists()):
        return ""
    if leaf_path(ref, root).exists():
        return "its leaf is read and not accepted (`harness leaf accept`)"
    return ("" if ref in plain(root) else
            "nobody has looked for pictures on it (`harness leaf queue`)")


# --- what is asked of the editor ---------------------------------------------

ASKS = ("kind", "photograph", "read twice", "whose caption", "turn", "note")


def native(ref: str, root: Path = Path("."), rec: dict | None = None) -> list[str]:
    """The numbers of the leaf's captions that hold a native word nobody but one reader has
    read: letters a model's reading never settles alone."""
    from . import keying
    from .review import tier1_glyphs
    rules = keying.rules(root)
    return [b["id"] for b in items(ref, root, rec) if b["by"] == "reader"
            and any(tier1_glyphs(s, rules) for s in b["lines"])]


def asked(ref: str, root: Path = Path(".")) -> list[dict]:
    """The leaf's open questions: `{ref, ask, item, said, other, box}`, `box` being where
    the thing nobody or only one reader boxed is. An item the editor has
    answered is asked of no more, nor anything of a leaf they have saved but its turns."""
    ref, out = norm_ref(ref), []

    def ask(kind: str, item: str, said: str, other: str = "", box=()) -> None:
        out.append({"ref": ref, "ask": kind, "item": item, "said": said, "other": other,
                    "box": [round(n) for n in box]})
    if F.saved(ref, root):
        ruled = F.turns(ref, root)
        for zid, hint in F.suggest_turns(ref, root).items():
            if ruled.get(zid) is None:
                ask("turn", F.zone_suffix(zid), hint["why"], str(hint["turn"]))
        return out
    first = issues(ref, root)
    if first["errors"]:
        return out
    second = issues(ref, root, SECOND) if (review_dir(ref, root) / SECOND).exists() else None
    if ref not in zmod.own_splits(root) and ref not in zmod.text_ruled(root) and second:
        a, b = first["verdict"]["kind"], (second["verdict"] or {}).get("kind")
        if b and a != b:
            ask("kind", "", a, b)
    said, now = answers(ref, root), items(ref, root, first)
    mine = {b["id"]: b for b in now if b["by"] == "reader"}
    shut = [a["over"] for a in said["blocks"] if a["over"]] + [a["box"] for a in said["blocks"]]
    for rect in first["photographs"]:
        if not any(F._overlaps(rect, tuple(s)) for s in shut):
            ask("photograph", "+picture", "the PDF sets one here, and no picture touches it",
                box=rect)
    for box, why in first["hung"]:
        got = next((i for i, b in mine.items() if xy(b) == box), "")
        if got:
            ask("whose caption", got, why)
    if second and not second["errors"]:
        apart(ask, mine, second["blocks"], shut)
    if not said["notes"]:
        for n in first["verdict"]["notes"]:
            ask("note", "notes", n)
    return sorted(out, key=lambda q: ASKS.index(q["ask"]))


def apart(ask, mine: dict, theirs: list[dict], shut: list) -> None:
    """Ask of each box one reader of two drew, and each caption they read differently."""
    left = [dict(b) for b in theirs]
    for i, b in mine.items():
        hit = next((t for t in left if t["label"] == b["label"] and same_box(xy(t), xy(b))), None)
        if hit is None:
            ask("read twice", i, "a box here", "nothing here")
            continue
        left.remove(hit)
        if b["label"] == F.FIGDESC and words(b["lines"]) != words(hit["lines"]):
            ask("read twice", i, " / ".join(b["lines"]), " / ".join(hit["lines"]))
    for t in left:
        if not any(same_box(xy(t), s) for s in shut):
            ask("read twice", "+caption" if t["label"] == F.FIGDESC else "+picture",
                "the first reader has nothing here",
                " / ".join(t.get("lines") or []), box=xy(t))


def words(lines: list[str]) -> str:
    return " ".join(" ".join(lines).split())
