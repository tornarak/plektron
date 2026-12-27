"""Human line corrections, and the line half of the ink question.

Two ink checks run over these pages and ask **different questions**:

- `zones check --ink`: is this ink inside any zone? Ink outside every zone is a defect
  in the zoning.
- `reading gaps`: is this ink inside any line? Ink no `TextLine` covers is a dropped line,
  invisible to every text-level check because the text that is there is correct.

**So each has its own exemption file, never merged**: in one file, a band marked "scanner
smudge" during zoning would also stop the line check from ever reporting that strip. Each
editor shows the other's layer.

**Authority runs downstream only.** A line-layer ruling settles any band, in a zone or
not; a zone-layer ruling settles only what is outside every zone. A line ruling is not
confined to zones because the two checks do not see the same ink: `zones.uncovered_ink`
masks coverage by row and `lines.line_gaps` by box, so a band *beside* a zone (`1-034`)
is reported only by the second, and `reading omit` is the only place to rule on it.

But `reading add` refuses a *correction* (a drawn line) outside every zone, naming
`zones edit`: a line inside no region would mean a region is missing.

The mechanism both layers share lives here, and `zones.py` calls it for its own
directory: a ruling is scoped to a band and carries a required reason. Which question a
file answers is what its `_about` says.
"""
from __future__ import annotations

import json
from pathlib import Path

from lxml import etree

from .atomic import tmp_for, write_atomic
from .layout import px, stem_for
from .ns import ALTO_NS
from .refs import norm_ref, parse_ref

INK_EXEMPT_JSON = "_ink_exempt.json"


# Provenance travelling with the data, as `zones.ID_PREFIX` does. A line whose id starts
# with this was given its box by hand: `reading add` over ink the segmenter left unboxed,
# or split off by `split_line`.
CORR_ID_PREFIX = "corr_"

LINE_EXEMPT_ABOUT = (
    "Bands of ink that a human has ruled are not a dropped line, in a zone or "
    "beside one. Three dispositions: without `covered_by` the ruling says the ink is not "
    "type — a printed rule, a footnote separator, a smudge the zoning covers. "
    "With `covered_by: N` it says the ink IS type and IS keyed, in line N, whose "
    "box strangled it; a clipped folio is the standing case. With `untranscribed` "
    "it says the ink IS type and is deliberately NOT keyed, and `x0`/`x1` name "
    "its column: the Chukchi column of a parallel text (`1-203`). Each carries the "
    "reason it was ruled so, and each is scoped to its own band: exempting a "
    "whole page would hide the next dropped line on it. A matched band still "
    "reports, flagged `exempted` and carrying its note. This is the *line* "
    "layer; a ruling made during zoning lives in gt/zones/_ink_exempt.json. Keyed PP-NNN.")


def lines_dir(root: Path = Path(".")) -> Path:
    """The line-correction store. Authored and tracked, like `gt/zones/`."""
    return Path(root) / "gt" / "lines"


def lines_path(ref: str, root: Path = Path(".")) -> Path:
    return lines_dir(root) / f"{stem_for(ref, root)}.xml"


# --------------------------------------------------------------- the fragment

def load_lines(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's corrections, in raster coordinates. `[]` when there are none.

    No file means no human has drawn a line on this page. There is deliberately no way to
    record "looked and found nothing".
    """
    p = lines_path(ref, root)
    if not p.exists():
        return []
    root_el = etree.parse(str(p)).getroot()
    page = root_el.find(".//{*}Page")
    pw = int(page.get("WIDTH") or 0) if page is not None else 0
    ph = int(page.get("HEIGHT") or 0) if page is not None else 0
    out = []
    for tl in root_el.iter("{*}TextLine"):
        s = tl.find("{*}String")
        x, y = int(tl.get("HPOS")), int(tl.get("VPOS"))
        w, h = int(tl.get("WIDTH")), int(tl.get("HEIGHT"))
        out.append({"id": tl.get("ID"), "x0": x, "y0": y, "x1": x + w,
                    "y1": y + h, "text": (s.get("CONTENT") or "") if s is not None
                    else "", "page_w": pw, "page_h": ph})
    return sorted(out, key=lambda r: (r["y0"], r["x0"]))


def build_fragment(ref: str, boxes: list[dict], size: tuple[int, int]):
    """The store's ALTO, in the dialect `page_lines` parses: a file of its own at raster
    scale, folded over whichever store answers for the page, so a page with no ground
    truth can be corrected too.

    **Nothing here originates a reading.** The editor draws a box and its `String` is
    empty; text arrives from `restore`, out of an adjudicated decision.
    """
    w, h = size
    nsmap = {None: ALTO_NS}
    root_el = etree.Element(f"{{{ALTO_NS}}}alto", nsmap=nsmap)
    layout = etree.SubElement(root_el, f"{{{ALTO_NS}}}Layout")
    page = etree.SubElement(layout, f"{{{ALTO_NS}}}Page", {
        "ID": f"corr_page_{ref}", "PHYSICAL_IMG_NR": "1",
        "WIDTH": str(w), "HEIGHT": str(h)})
    ps = etree.SubElement(page, f"{{{ALTO_NS}}}PrintSpace", {
        "HPOS": "0", "VPOS": "0", "WIDTH": str(w), "HEIGHT": str(h)})
    for b in boxes:
        x, y = int(b["x0"]), int(b["y0"])
        bw, bh = int(b["x1"]) - x, int(b["y1"]) - y
        ident = b.get("id") or f"{CORR_ID_PREFIX}{ref}-{y}"
        geom = {"HPOS": str(x), "VPOS": str(y),
                "WIDTH": str(bw), "HEIGHT": str(bh)}
        rect = f"{x} {y} {x + bw} {y} {x + bw} {y + bh} {x} {y + bh}"
        blk = etree.SubElement(ps, f"{{{ALTO_NS}}}TextBlock",
                               {"ID": f"{ident}_block", **geom})
        etree.SubElement(etree.SubElement(blk, f"{{{ALTO_NS}}}Shape"),
                         f"{{{ALTO_NS}}}Polygon", {"POINTS": rect})
        tl = etree.SubElement(blk, f"{{{ALTO_NS}}}TextLine", {
            "ID": ident, "BASELINE": f"{x} {y + bh} {x + bw} {y + bh}", **geom})
        etree.SubElement(etree.SubElement(tl, f"{{{ALTO_NS}}}Shape"),
                         f"{{{ALTO_NS}}}Polygon", {"POINTS": rect})
        etree.SubElement(tl, f"{{{ALTO_NS}}}String",
                         {"CONTENT": b.get("text") or "", **geom})
    return etree.ElementTree(root_el)


def save_lines(ref: str, boxes: list[dict], root: Path = Path("."),
               withdraw: bool = False) -> dict:
    """Write this page's corrections, keeping one `.prev` beside the file.

    No **store** parameter, on purpose, as in `save_zones`: nothing can write a human's
    geometry into a machine store by passing the wrong string.

    **An empty save deletes the file, and only with `withdraw`; without it, it raises.**
    The file's *existence* is the record, so a file holding no corrections would be false.
    But an empty list is also what an absent key, a malformed payload or a probe looks
    like here, so withdrawing must be stated. This is the last place that can tell the
    two apart, and some callers have no browser dialog in front of them.

    **Text in the store is carried forward by id** where the caller sends none: the editor
    is geometry-only, and nudging a box must not lose the text `restore` wrote. The id is
    minted where the line was first drawn and travels with it.
    """
    from .zones import raster_size
    ref = norm_ref(ref)
    p = lines_path(ref, root)

    keep = {r["id"]: r["text"] for r in load_lines(ref, root) if r["text"]}
    boxes = [dict(b, text=b.get("text") or keep.get(b.get("id"), ""))
             for b in boxes or []]

    if not boxes:
        existed = p.exists()
        if existed and not withdraw:
            held = len(load_lines(ref, root))
            raise ValueError(
                f"{ref}: refusing to delete {held} correction(s) on an empty "
                f"save. Absence of the file is how this store records 'nothing "
                f"was corrected here', so an empty save would withdraw a human's "
                f"geometry — boxes drawn over ink the segmenter missed, which "
                f"exist nowhere else. If that is what you mean, say so: "
                f"`withdraw=True`, which the editor sends after asking. "
                f"{p.with_suffix('.xml.prev').name} holds one save either way.")
        if existed:
            p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
            p.unlink()
        return {"ref": ref, "path": str(p), "lines": 0, "removed": existed}

    tree = build_fragment(ref, boxes, raster_size(ref, root))
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_suffix(".xml.prev").write_bytes(p.read_bytes())
    tmp = tmp_for(p)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8",
               standalone=None, pretty_print=True)
    tmp.replace(p)
    return {"ref": ref, "path": str(p), "lines": len(boxes), "removed": False}


# --------------------------------------------------------------- adding a line

def _page_alto(ref: str, root: Path) -> Path:
    """The page's own lines, `gt/ocr/`'s where a human has been through them."""
    name = f"{stem_for(ref, root)}.xml"
    gt = Path(root) / "gt" / "ocr" / name
    return gt if gt.exists() else Path(root) / "mz" / "ocr" / name


def _raster_lines(ref: str, root: Path) -> list[dict]:
    """The page's lines with their boxes in raster coordinates, `added` where one is a
    correction's."""
    from .lines import page_lines
    from .zones import raster_size
    alto = _page_alto(ref, root)
    if not alto.exists():
        return []
    page = etree.parse(str(alto)).find(".//{*}Page")
    w, h = raster_size(ref, root)
    sx, sy = w / float(page.get("WIDTH") or w), h / float(page.get("HEIGHT") or h)
    return [{"index": int(r["index"]), "added": r["src"] == "corr",
             "x0": r["hpos"] * sx, "x1": (r["hpos"] + r["width"]) * sx,
             "y0": r["vpos"] * sy, "y1": (r["vpos"] + r["height"]) * sy}
            for r in page_lines(alto, root, ref=ref) if r.get("hpos") is not None]


def _centre_in(a: dict, b: dict) -> bool:
    return (b["x0"] <= (a["x0"] + a["x1"]) / 2 <= b["x1"]
            and b["y0"] <= (a["y0"] + a["y1"]) / 2 <= b["y1"])


def _box(edges: dict[str, int]) -> dict[str, int]:
    box = {k: int(edges[k]) for k in ("x0", "x1", "y0", "y1")}
    if not (0 <= box["x0"] < box["x1"] and 0 <= box["y0"] < box["y1"]):
        raise ValueError(f"an empty box, {box}")
    return box


def add_line(ref: str, edges: dict[str, int], root: Path = Path("."),
             commit: bool = False, withdraw: bool = False) -> dict:
    """Give a printed line the segmenter missed a box in `gt/lines/`, holding no text.

    **Refused in no zone**: ink no region covers means the zoning missed a region, and a
    line recorded inside none would leave it missing. Refused too over a line that is
    there, whose box `box_line` moves. `withdraw` takes back the added line with this
    centre, unless it holds text by now. Report by default; `commit` writes.
    """
    from .lines import _band_zone
    from .zones import has_zones, raster_size, read_zones
    ref, box = norm_ref(ref), _box(edges)
    have = load_lines(ref, root)
    rep = {"ref": ref, **box, "commit": commit}
    if withdraw:
        hit = [r for r in have if _centre_in(box, r)]
        if not hit:
            raise ValueError(f"{ref}: no added line at {box}")
        if any(r["text"] for r in hit):
            raise ValueError(f"{ref}: the line there is keyed, {hit[0]['text']!r}; a line "
                             "that is read is not withdrawn")
        if commit:
            save_lines(ref, [r for r in have if r not in hit], root, withdraw=True)
        return {**rep, "withdrawn": len(hit)}
    w, h = raster_size(ref, root)
    if box["x1"] > w or box["y1"] > h:
        raise ValueError(f"{ref}: {box} leaves the page, {w}×{h}")
    if not has_zones(ref, root):
        raise ValueError(f"{ref} has no zoning, and a line is added inside a zone: key it "
                         f"in `harness zones edit {ref}` first")
    zone = _band_zone({"hpos": box["x0"], "vpos": box["y0"],
                       "width": box["x1"] - box["x0"],
                       "height": box["y1"] - box["y0"]}, read_zones(ref, root))
    if not zone:
        raise ValueError(f"{ref}: {box} lies in no zone, so it is the zoning that is short: "
                         f"draw the zone in `harness zones edit {ref}`, or say the ink is "
                         "no type with `harness reading omit --kind ink`")
    over = [r["index"] for r in _raster_lines(ref, root)
            if _centre_in(box, r) or _centre_in(r, box)]
    if over:
        raise ValueError(f"{ref}: {box} lies over line {', '.join(map(str, over))}, which "
                         "is there already; `harness reading box` moves its edges")
    if commit:
        save_lines(ref, [*have, box], root)
    return {**rep, "zone": zone}


# --------------------------------------------------------------- splitting a line

#: Half-width of the strip at the cut that must hold no ink: a cut through a
#: letter would part a glyph between two lines.
SPLIT_CLEAR_PX = 4


def split_line(ref: str, index: int, at: int, before: str, root: Path = Path("."),
               commit: bool = False) -> dict:
    """Part one `gt/ocr/` line that the segmenter ran across a gutter into two.

    `1-100`'s colour list is the case: two columns, four rows boxed across both. **The
    left part keeps the line's identity** (`index`, `@ID`), its box cut at x `at` and its
    text cut before `before`; **the right part becomes a line of its own**, under a
    `corr_` id, straight after the left, from where `reading move` can take it.

    **Nothing is retyped**: the text is divided at a substring that must occur once in
    the line and not at its start. **The cut must fall on bare paper**: no ink in the
    strip `SPLIT_CLEAR_PX` either side of `at` across the line's height, on the scan.

    `review/<ref>/decision.json` is split with it, each half noted, or a revision `reading
    restore` would put the merged line back; every key after the line moves down one
    (`line_order.rekey`). Report by default; `commit` writes.
    """
    import unicodedata

    from .lines import ink_mask
    from .paths import scan_for
    from .zones import raster_size

    ref = norm_ref(ref)
    before = unicodedata.normalize("NFD", before)   # the store is NFD; a typed Č is not
    alto = Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
    tree = etree.parse(str(alto))
    lines = list(tree.iter("{*}TextLine"))
    if not 0 <= index < len(lines):
        raise ValueError(f"{ref}: no line {index} — gt/ocr/ holds {len(lines)}")
    tl = lines[index]
    s = tl.find("{*}String")
    text = (s.get("CONTENT") or "") if s is not None else ""
    x, y = int(tl.get("HPOS")), int(tl.get("VPOS"))
    w, h = int(tl.get("WIDTH")), int(tl.get("HEIGHT"))
    if not x < at < x + w:
        raise ValueError(f"{ref} line {index}: x {at} is not inside its box, {x}–{x + w}")
    if text.count(before) != 1 or text.startswith(before):
        raise ValueError(f"{ref} line {index}: {before!r} must occur exactly once, "
                         f"and not at the start, in {text!r}")
    cut = text.index(before)
    left, right = text[:cut].rstrip(), text[cut:].strip()

    page = tree.getroot().find(".//{*}Page")
    size = (int(page.get("WIDTH")), int(page.get("HEIGHT")))
    if size != tuple(raster_size(ref, root)):
        raise ValueError(f"{ref}: gt/ocr/ is {size} and the scan "
                         f"{tuple(raster_size(ref, root))}; the ink check needs one "
                         "coordinate space")
    mask = ink_mask(scan_for(ref, root))
    c = px(root, SPLIT_CLEAR_PX)
    strip = mask[y:y + h, at - c:at + c + 1]
    if strip.any():
        # Say where the paper is bare: the widest runs of inkless columns.
        cols = mask[y:y + h, x:x + w].any(axis=0)
        runs, start = [], None
        for i, inked in enumerate([*cols, True]):
            if not inked and start is None:
                start = i
            elif inked and start is not None:
                runs.append((i - start, x + start, x + i - 1))
                start = None
        gaps = ", ".join(f"{a}–{b} ({n} px)" for n, a, b in sorted(runs)[::-1][:3])
        raise ValueError(f"{ref} line {index}: there is ink at x {at} across the "
                         f"line — a cut there parts a letter. The widest bare runs "
                         f"in the line are at x {gaps}")

    cid = f"{CORR_ID_PREFIX}{ref}-{y}-{at}"
    rep = {"ref": ref, "index": index, "line_id": tl.get("ID"), "at": at,
           "left": left, "right": right, "right_id": cid, "commit": commit}
    if not commit:
        return rep

    # The left part, in place: box, baseline, polygon and text.
    base = (tl.get("BASELINE") or f"{x} {y + h} {x + w} {y + h}").split()
    by = base[1] if len(base) > 1 else str(y + h)
    tl.set("WIDTH", str(at - x))
    tl.set("BASELINE", f"{x} {by} {at} {by}")
    poly = tl.find("{*}Shape/{*}Polygon")
    if poly is not None:
        poly.set("POINTS", f"{x} {y} {at} {y} {at} {y + h} {x} {y + h}")
    if s is not None:
        s.set("CONTENT", left)
        if s.get("WIDTH") is not None:
            s.set("WIDTH", str(at - x))

    # The right part, a line of the file straight after the left.
    from .line_order import new_line, rekey, write_tree
    old = [ln.get("ID") for ln in lines]
    tl.addnext(new_line(tl.getparent(), {
        "line_id": cid, "hpos": at, "vpos": y, "width": x + w - at, "height": h,
        "baseline": f"{at} {by} {x + w} {by}",
        "points": f"{at} {y} {x + w} {y} {x + w} {y + h} {at} {y + h}"}, right))
    new = [ln.get("ID") for ln in tree.iter("{*}TextLine")]
    write_tree(tree, alto)
    rekey(ref, root, old, new, commit=True)

    # The adjudicated record, so a revision restore keeps the split.
    dec = Path(root) / "review" / ref / "decision.json"
    if dec.exists():
        data = json.loads(dec.read_text(encoding="utf-8"))
        lines_ = data.get("lines") or {}
        line = lines_.get(str(index))
        if line is not None:
            line["text"] = left
            # The other half is named by its id: an index moves with the next edit.
            cut = f"split at x {at}: the right column's text is {cid}"
            line["note"] = "; ".join(n for n in (line.get("note"), cut) if n)
            lines_[str(index + 1)] = {
                "text": right, "edited": False,
                "note": f"split at x {at} from {tl.get('ID')}"}
            data["lines"] = {k: lines_[k] for k in sorted(lines_, key=int)}
            # The review server's own format, to the byte: indent 1, no final newline.
            write_atomic(dec, json.dumps(data, ensure_ascii=False, indent=1))
    return rep


def box_line(ref: str, index: int, edges: dict[str, int | None], note: str,
             root: Path = Path("."), commit: bool = False) -> dict:
    """Move edges of one `gt/ocr/` line's box: `x0 x1 y0 y1`, each given or kept.

    For a box that misses its ink (`1-172`'s `25.`, 50 px above its digits). A line's
    identity is its `@ID` and its place in the file, neither of which this touches. Two
    things are refused:

    - **changing the line's zone**: a line belongs to the band holding its vertical
      centre (`lines._line_zone`), so an edge may not move the centre into another band;
    - **cutting a letter**: every moved edge must fall on bare paper, `split_line`'s rule.

    Box, baseline, polygon and the line's one `String` move together. The note goes on
    the line's row in `decision.json` where it has one. Report by default; `commit`
    writes.
    """
    from .lines import _line_zone, _zones_for, ink_mask
    from .paths import scan_for
    from .zones import raster_size

    ref = norm_ref(ref)
    note = (note or "").strip()
    if not note:
        raise ValueError("a box needs a note: it is the record of what the box missed")
    alto = Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
    if not alto.exists():
        raise ValueError(f"{ref}: no gt/ocr/ page")
    tree = etree.parse(str(alto))
    lines = list(tree.iter("{*}TextLine"))
    if not 0 <= index < len(lines):
        raise ValueError(f"{ref}: no line {index} — gt/ocr/ holds {len(lines)}")
    tl = lines[index]
    strings = tl.findall("{*}String")
    if len(strings) != 1:
        raise ValueError(f"{ref} line {index}: {len(strings)} strings — a box is "
                         "moved on a line holding exactly one")
    x, y = int(tl.get("HPOS")), int(tl.get("VPOS"))
    w, h = int(tl.get("WIDTH")), int(tl.get("HEIGHT"))
    old = {"x0": x, "x1": x + w, "y0": y, "y1": y + h}
    new = {k: (old[k] if edges.get(k) is None else int(edges[k])) for k in old}
    if not (new["x0"] < new["x1"] and new["y0"] < new["y1"]):
        raise ValueError(f"{ref} line {index}: an empty box, {new}")
    page = tree.getroot().find(".//{*}Page")
    size = (int(page.get("WIDTH")), int(page.get("HEIGHT")))
    if size != tuple(raster_size(ref, root)):
        raise ValueError(f"{ref}: gt/ocr/ is {size} and the scan "
                         f"{tuple(raster_size(ref, root))}; the ink check needs one "
                         "coordinate space")
    if not (0 <= new["x0"] and new["x1"] <= size[0] and 0 <= new["y0"]
            and new["y1"] <= size[1]):
        raise ValueError(f"{ref} line {index}: {new} leaves the page, {size}")

    zones = _zones_for(ref, root)
    was = _line_zone({"vpos": y, "height": h}, zones)
    now = _line_zone({"vpos": new["y0"], "height": new["y1"] - new["y0"]}, zones)
    if was != now:
        raise ValueError(f"{ref} line {index}: the box's centre moves from "
                         f"{was or 'no zone'} to {now or 'no zone'} — a line's zone "
                         "is the keying's, and `zones edit` is where it changes")

    mask = ink_mask(scan_for(ref, root))
    c = px(root, SPLIT_CLEAR_PX)
    for k in (k for k in new if new[k] != old[k]):
        v = new[k]
        if k in ("x0", "x1"):
            strip = mask[new["y0"]:new["y1"], max(0, v - c):v + c + 1]
        else:
            strip = mask[max(0, v - c):v + c + 1, new["x0"]:new["x1"]]
        if strip.any():
            raise ValueError(f"{ref} line {index}: there is ink at {k} {v} across "
                             "the box — an edge there cuts a letter")

    rep = {"ref": ref, "index": index, "line_id": tl.get("ID"),
           "text": strings[0].get("CONTENT") or "", "zone": was,
           "was": old, "now": new, "note": note, "commit": commit}
    if not commit or new == old:
        return rep

    x0, x1, y0, y1 = new["x0"], new["x1"], new["y0"], new["y1"]
    base = (tl.get("BASELINE") or "").split()
    by = int(base[1]) if len(base) > 1 else y1 - 1
    if not y0 < by <= y1:
        by = y1 - 1             # the old baseline lies outside the new box
    for el in (tl, strings[0]):
        el.set("HPOS", str(x0))
        el.set("VPOS", str(y0))
        el.set("WIDTH", str(x1 - x0))
        el.set("HEIGHT", str(y1 - y0))
    tl.set("BASELINE", f"{x0} {by} {x1} {by}")
    poly = tl.find("{*}Shape/{*}Polygon")
    if poly is not None:
        poly.set("POINTS", f"{x0} {y0} {x1} {y0} {x1} {y1} {x0} {y1}")
    from .line_order import write_tree
    write_tree(tree, alto)

    dec = Path(root) / "review" / ref / "decision.json"
    if dec.exists():
        data = json.loads(dec.read_text(encoding="utf-8"))
        line = (data.get("lines") or {}).get(str(index))
        if line is not None:
            line["note"] = "; ".join(x for x in (line.get("note", ""), note) if x)
            # The review server's own format, to the byte: indent 1, no final newline.
            write_atomic(dec, json.dumps(data, ensure_ascii=False, indent=1))
    return rep


def omit_ink(ref: str, edges: dict[str, int], kind: str, note: str,
             root: Path = Path("."), commit: bool = False, by: int | None = None,
             withdraw: bool = False) -> dict:
    """Say why a patch of ink has no line of its own: `clean_regions`' three dispositions.

    `ink` is no type at all; `keyed` is type line `by` already holds; `column` is type
    deliberately not transcribed. `1-203`'s oath sets the Chukchi beside its Russian, and
    the edition keys only the Russian. A zone is a full-width band, so a `DiscardZone`
    cannot say this of one column; `tei generate` sets a `<gap>` where it stands.

    **A column is refused where a line with text lies wholly inside it**, which would say
    it was transcribed. An empty line there may stand, and so may one whose box runs across
    the gutter into the keyed column (`1-204`'s margin numbers). `withdraw` takes back the
    ruling with this box.
    """
    ref, box = norm_ref(ref), _box(edges)
    have = load_ink_exempt(root).get(ref, [])
    if withdraw:
        hit = [r for r in have if {k: r.get(k) for k in box} == box]
        if not hit:
            raise ValueError(f"{ref}: no such ruling, at {box}")
        if commit:
            set_ink_exempt(ref, [r for r in have if r not in hit], root)
        return {"ref": ref, "withdrawn": hit, "commit": commit}
    if (kind == "keyed") != (by is not None):
        raise ValueError("--by names the line that holds the ink, and goes with "
                         "--kind keyed alone")
    said = {"ink": {}, "keyed": {"covered_by": by}, "column": {"untranscribed": True}}[kind]
    region = clean_regions(ref, [{**box, "note": note, **said}])[0]
    alto = _page_alto(ref, root)
    if kind != "ink" and not alto.exists():
        raise ValueError(f"{ref}: no page of lines to check this against")
    if kind == "keyed" and by not in {r["index"] for r in _raster_lines(ref, root)}:
        raise ValueError(f"{ref} has no line {by}")
    inside = []
    for i, tl in enumerate(etree.parse(str(alto)).iter("{*}TextLine")
                           if kind == "column" else ()):
        x, w = int(tl.get("HPOS")), int(tl.get("WIDTH"))
        cy = int(tl.get("VPOS")) + int(tl.get("HEIGHT")) / 2
        text = "".join(s.get("CONTENT") or "" for s in tl.iter("{*}String")).strip()
        if (text and region["y0"] <= cy <= region["y1"]
                and region["x0"] <= x and x + w <= region["x1"]):
            inside.append(i)
    if inside:
        raise ValueError(f"{ref}: line(s) {', '.join(map(str, inside))} are keyed "
                         "inside the column — a transcribed line there contradicts "
                         "the ruling")
    rep = {"ref": ref, "ruling": region, "commit": commit}
    if region in have:
        rep["already"] = True
        return rep
    if commit:
        set_ink_exempt(ref, [*have, region], root)
    return rep


# --------------------------------------------------------------- the shared core

def read_rulings(p: Path) -> dict:
    """A ruling file's object, `{}` when it is absent; one that will not parse is refused.

    **Damaged is not empty**: a writer reads the whole file, changes one page and writes
    the whole back, so a damaged file read as empty would lose every other page's rulings
    at the next save."""
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{p} is damaged and nothing was read from it: {e}. Restore it "
                         "(git holds the last one committed) before going on") from e
    if not isinstance(data, dict):
        raise ValueError(f"{p} is damaged and nothing was read from it: it holds a "
                         f"{type(data).__name__}, not rulings by page")
    return data


def load_exemptions(store: Path, name: str = INK_EXEMPT_JSON
                    ) -> dict[str, list[dict]]:
    """Every ruling in one layer's file, keyed by ref. `{}` when absent.

    `name` picks the ledger: `_para_exempt.json`, say, holds measured indents that are not
    paragraph openings.
    """
    data = read_rulings(Path(store) / name)
    return {k: list(v) for k, v in data.items() if not k.startswith("_")}


def clean_regions(ref: str, regions: list[dict] | None) -> list[dict]:
    """Validate and normalise one page's rulings.

    **A reason is required**: the note is all that tells a ruled artifact from a hidden
    mistake.

    **Three dispositions.** Bare, a ruling says *not type*: a smudge, a gutter blob,
    offset from the facing page. `covered_by: N` says *type, and already keyed*: ink of
    line N that N's box cut off, for a box a human leaves as it is (one that plainly
    misses its ink can be corrected with `reading box`). `untranscribed` says *type, and
    deliberately not keyed*, and needs `x0`/`x1`.
    """
    clean = []
    for r in regions or []:
        note = (r.get("note") or "").strip()
        if not note:
            raise ValueError(
                f"ink exemption for {ref} at y={r.get('y0')} has no reason — the "
                "reason is the record; without it the entry is indistinguishable "
                "from a hidden mistake")
        y0, y1 = sorted((int(r["y0"]), int(r["y1"])))
        out = {"y0": y0, "y1": y1, "note": note}
        has_x = [r.get(k) not in (None, "") for k in ("x0", "x1")]
        if any(has_x):
            if not all(has_x):
                raise ValueError(f"ink exemption for {ref} at y={y0} gives one of "
                                 "x0/x1 — a column is both its edges")
            out["x0"], out["x1"] = sorted((int(r["x0"]), int(r["x1"])))
        if r.get("untranscribed"):
            # Scoped to its column, since a line dropped beside it must still report.
            if r.get("covered_by") not in (None, ""):
                raise ValueError(f"ink exemption for {ref} at y={y0} is both "
                                 "covered and untranscribed — keyed, or not")
            if "x0" not in out:
                raise ValueError(f"ink exemption for {ref} at y={y0} is untranscribed "
                                 "with no x0/x1 — it names a column, not a page's rows")
            out["untranscribed"] = True
        if r.get("covered_by") not in (None, ""):
            idx = int(r["covered_by"])
            if idx < 0:
                raise ValueError(
                    f"ink exemption for {ref} at y={y0} names covered_by={idx} — "
                    "a line index, and no line has a negative one")
            out["covered_by"] = idx
        clean.append(out)
    clean.sort(key=lambda r: r["y0"])
    return clean


def write_exemptions(store: Path, data: dict[str, list[dict]],
                     about: str) -> Path:
    """One layer's file, refs in page order, carrying what it is for.

    **Through `atomic.write_atomic`**: the file holds *every* page's rulings and has no
    `.prev`, so a torn write would lose them all. It is always whole, but the
    read-modify-write is not safe: of two writers the last wins.
    """
    p = Path(store) / INK_EXEMPT_JSON
    doc: dict = {"_about": about}
    doc.update({k: data[k] for k in sorted(data, key=parse_ref)})
    write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return p


def ink_excuse(band: dict, regions: list[dict]) -> dict | None:
    """The recorded region covering this band, if any.

    Matched on the band's **midpoint**, not its edges: the band is re-measured on every
    run and its extent moves by a pixel or two with any change to a neighbouring zone, so
    an edge test would silently stop matching.
    """
    mid = band["vpos"] + band["height"] / 2
    for r in regions:
        if not r["y0"] <= mid <= r["y1"]:
            continue
        # A region scoped to a column answers only for the ink in it.
        if "x0" in r and not r["x0"] <= band["hpos"] + band["width"] / 2 <= r["x1"]:
            continue
        return r
    return None


def untranscribed(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's `untranscribed` rulings, which `tei generate` sets as `<gap>`s."""
    return [r for r in load_ink_exempt(root).get(norm_ref(ref), [])
            if r.get("untranscribed")]


# --------------------------------------------------------------- the line layer

def load_ink_exempt(root: Path = Path(".")) -> dict[str, list[dict]]:
    """Line-level rulings: bands that are not dropped lines."""
    return load_exemptions(lines_dir(root))


def set_ink_exempt(ref: str, regions: list[dict],
                   root: Path = Path(".")) -> dict:
    """Replace this page's line-level rulings; none withdraws them.

    Scoped to bands, never to the page: the next dropped line on the same leaf must still
    report. The zone layer's equivalent is `zones.set_ink_exempt`, and the two files are
    never merged: see this module's docstring for why.
    """
    ref = norm_ref(ref)
    clean = clean_regions(ref, regions)
    data = load_ink_exempt(root)
    if clean:
        data[ref] = clean
    else:
        data.pop(ref, None)
    write_exemptions(lines_dir(root), data, LINE_EXEMPT_ABOUT)
    return {"ref": ref, "ink_exempt": data.get(ref, [])}
