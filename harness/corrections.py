"""Human line corrections, and the line half of the ink question.

Two ink checks run over these pages and they ask **different questions**:

- `zones check --ink` asks *is this ink inside any zone?* Ink outside every
  region is a defect in the zoning — a column the segmenter missed, a marginal
  note nobody boxed.
- `ocr gaps` asks *is this ink inside any line?* Ink no `TextLine` covers is a
  dropped line — the fault that is invisible to every text-level check, because
  the text that is there is correct and so nothing disagrees with anything.

They were sharing one exemption file, and that made a ruling about one question
silently answer the other. A band marked "scanner smudge" during zoning — a
statement about what the *zoning* need not cover — also stopped the line check
from ever reporting that strip of paper again. The two are now one file each,
written by their own editor, and **overlaid rather than merged**, with each editor
showing the other layer so a human can see that the neighbouring check has already
spoken.

**Authority runs downstream only.** Zoning is the first stage of accounting for
the ink and recognition is the last — the standard `ocr blot` sets is a finished
page rendering blank — so a line-layer ruling settles any band, in a zone or not,
while a zone-layer ruling settles only what is already outside every zone. The
upstream direction is the one that did the damage above and stays shut.

Routing *both* directions by zone was the opposite error, and it left bands no
editor could reach: the two checks do not see the same ink. `zones.uncovered_ink`
masks coverage by row, `lines.line_gaps` masks by box, so a band sitting *beside*
a zone rather than below it is covered to the first and reported by the second —
`1-034`'s two, which `ocr edit` then refused as out-of-zone while `zones edit`
never offered them at all. Two rulings were written for them and were inert.

What survives of the boundary is the part that was always right: `ocr edit` still
refuses to record a *correction* — a drawn line — outside every zone, naming
`zones edit`. Ruling ink accounted-for and asserting a line exists inside no
region are different acts, and only the second would leave a region missing.

**The mechanism is shared, the meaning is not.** A ruling is band-scoped and
carries a required reason in both layers, so that core lives here and `zones.py`
calls it for its own directory. What differs is only which question the file
answers, which is what the `_about` blurb in each file says.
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


# Provenance travelling with the data, as `zones.ID_PREFIX` does. A line whose id
# starts with this was drawn by a human in `ocr edit` over ink the segmenter left
# unboxed; nothing else in any store carries it.
CORR_ID_PREFIX = "corr_"

LINE_EXEMPT_ABOUT = (
    "Bands of ink **inside a zone** that a human has ruled are not a dropped "
    "line. Three dispositions: without `covered_by` the ruling says the ink is not "
    "type — a printed rule, a footnote separator, a smudge the zoning covers. "
    "With `covered_by: N` it says the ink IS type and IS keyed, in line N, whose "
    "box strangled it; a clipped folio is the standing case. With `untranscribed` "
    "it says the ink IS type and is deliberately NOT keyed, and `x0`/`x1` name "
    "its column: the Chukchi column of a parallel text (`1-203`). Each carries the "
    "reason it was ruled so, and each is scoped to its own band: exempting a "
    "whole page would hide the next dropped line on it. A matched band still "
    "reports, flagged `exempted` and carrying its note. This is the *line* "
    "layer; ink outside every zone is the zoning's question and lives in "
    "gt/zones/_ink_exempt.json. Keyed PP-NNN.")


def lines_dir(root: Path = Path(".")) -> Path:
    """The line-correction store. Authored and tracked, like `gt/zones/`."""
    return Path(root) / "gt" / "lines"


def lines_path(ref: str, root: Path = Path(".")) -> Path:
    return lines_dir(root) / f"{stem_for(ref, root)}.xml"


# --------------------------------------------------------------- the fragment

def load_lines(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's corrections, in raster coordinates. `[]` when there are none.

    No file means no human has drawn a line on this page — the same
    file-existence-is-the-record rule `gt/zones/` follows. There is deliberately
    no way to express "looked and found nothing" here: unlike a zoning, which
    partitions the whole page and can legitimately be empty, a correction store
    with no corrections in it says exactly what its absence says.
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
    """The store's ALTO, in the dialect `page_lines` already parses.

    Lifted from the late `lines.adopt_gaps`, which built exactly this shape
    in-place inside `gt/ocr/`. What changes is only where it lands: a file of its
    own, at raster scale, folded over whichever store answers for the page — so a
    correction is reachable on the ~690 pages that have no ground truth, which is
    the whole reason that verb could not do this job.

    **The `String` is empty by construction**, and the legitimacy of this writer
    rests on it exactly as it rested on `adopt_gaps`: the editor draws a box, and
    nothing here originates a reading. Text arrives later, from `restore`, out of
    an adjudicated decision.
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
    """Write this page's corrections. No **store** parameter, on purpose.

    `save_zones`' property: there is no argument in which to name somewhere else,
    so nothing can write a human's geometry into a machine store by passing the
    wrong string. Durability is that function's too — `.prev` beside the file,
    write to `.tmp`, `replace`.

    **An empty save deletes the file, and `withdraw` is how that is said.** The
    deletion is the right behaviour and stays: here the file's *existence* is the
    whole record, so a file holding no corrections would claim a human drew
    something when in fact they withdrew everything. Withdrawing the last
    correction is a real act. What changed is that it must now be *stated*.

    An empty list is not a statement. It is what an absent key, a malformed
    payload, a mistyped ref or a probe all look like by the time they reach here
    — and one of those deleted `1-097`'s only record of the folio "71", a box a
    human drew over ink the segmenter missed, through `POST /lines/save` carrying
    `{"lines": []}`. The `.prev` beside the file is one save deep and was the only
    reason it came back.

    So the flag, and not a confirmation elsewhere: this is the last place that can
    tell the two apart, and it has callers — the CLI, `restore`, whatever comes
    next — that no browser dialog protects. `figures.save_figs` refuses an empty
    page outright and names `harness fig delete`; that store can, because it has a
    withdrawal verb. This one has none, the editor *is* the way a correction is
    withdrawn, so the intent travels with the call instead.

    **Text already in the store is carried forward by id**, never taken from the
    caller for a line that already exists. The editor is geometry-only and has no
    business round-tripping an adjudicated reading through a browser; but a human
    who nudges a box after `restore` has written its text must not thereby lose
    it. The id is minted from the position where the line was first drawn and
    then travels with it, so moving a box keeps its text.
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


# --------------------------------------------------------------- splitting a line

#: Half-width of the strip at the cut that must hold no ink: a cut through a
#: letter would part a glyph between two lines.
SPLIT_CLEAR_PX = 4


def split_line(ref: str, index: int, at: int, before: str, root: Path = Path("."),
               commit: bool = False) -> dict:
    """Part one `gt/ocr/` line that the segmenter ran across a gutter into two.

    `1-100`'s colour list is two columns, and the segmenter boxed four of its rows
    as single lines from the left margin to the right — "1. Teñ-uweˊlᴇ … 9.
    Čêˊčhên-yaˊqɪlhɪn …" in one string — so no reading order can set the lists
    apart. This divides it: **the left part keeps the line's identity** (`index`,
    `@ID`), its box cut at x `at` and its text cut before `before`; **the right
    part becomes a line of its own** in `gt/ocr/`, under a `corr_` id, set
    straight after the left — where `ocr move` takes it if the page reads the
    right column after the left one.

    **Nothing is retyped**: the text is divided at a substring that must occur once
    in the line and not at its start, so no glyph is read afresh. **The cut must
    fall on bare paper** — no ink in the strip `SPLIT_CLEAR_PX` either side of `at`
    across the line's height, on the scan — or it would part a letter.

    The adjudicated record moves with it: `review/<ref>/decision.json`'s text for
    the line becomes the left part and the new line's the right, each with a note
    saying so, so a revision `ocr restore` (which reads `gt/ocr/`'s geometry and
    the decision's text) cannot put the merged line back; every key after the
    line moves down one (`line_order.rekey`). Report by default; `commit` writes.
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
        # Say where the paper is bare, so the next aim is a measurement rather
        # than a guess: the widest runs of inkless columns across the line.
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
            # What was already said of the line stays, the split after it. The
            # other half is named by its id: an index moves with the next edit.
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

    `1-172`'s `25.` was boxed 50 px above its digits, and the box is what every
    crop and every ink check is cut from. A line's identity is its `@ID` and its
    place in the file, neither of which this touches, so a box that misses its
    ink is corrected rather than recorded around. Two things a new box could
    break, and both are refused:

    - **the line's zone**: a line belongs to the band holding its vertical centre
      (`lines._line_zone`), so an edge that moves the centre into another band
      would re-assign the line by geometry alone;
    - **a letter**: every moved edge must fall on bare paper, the strip
      `SPLIT_CLEAR_PX` either side of it across the box, on the scan, or the new
      box would cut a glyph in two (`split_line`'s rule).

    Box, baseline, polygon and the line's one `String` move together. The note
    goes on the line's row in `decision.json` where it has one, as `ocr move`'s
    does. Report by default; `commit` writes.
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


def omit_column(ref: str, x0: int, x1: int, y0: int, y1: int, note: str,
                root: Path = Path("."), commit: bool = False) -> dict:
    """Rule a column of type deliberately not transcribed: `untranscribed`, the
    third disposition of `gt/lines/_ink_exempt.json`.

    `1-203`'s oath is set in two columns, the Chukchi beside its Russian, and the
    edition keys only the Russian (the editor, 2026-12-23). A zone is a full-width
    band and cannot hold one column, so a `DiscardZone` cannot say it; this says
    it of the column, and `tei generate` sets a `<gap>` where it stands.

    **Refused where a keyed line stands in the column**: a line with text whose
    box lies wholly inside it says the column was transcribed, and the two
    records would contradict each other. An empty line there stands, as a
    `DiscardZone`'s lines are written empty; so does one whose box runs on across
    the gutter into the keyed column — `1-204`'s margin numbers, `<lb n>` of the
    rows both columns share, keep their lines' boxes in the margin.
    """
    ref = norm_ref(ref)
    region = clean_regions(ref, [{"x0": x0, "x1": x1, "y0": y0, "y1": y1,
                                  "note": note, "untranscribed": True}])[0]
    alto = Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"
    if not alto.exists():
        raise ValueError(f"{ref}: no gt/ocr/ page")
    inside = []
    for i, tl in enumerate(etree.parse(str(alto)).iter("{*}TextLine")):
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
    have = load_ink_exempt(root).get(ref, [])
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

    **Damaged is not empty.** Every one of these files holds all its pages' rulings, and
    its writer reads the whole, changes one page and writes the whole back: read as
    empty, a file cut short became, at the next save, a file holding that one page.
    Reading it as no rulings was meant as the safe direction for a detector, and it is
    for the reader; it was never safe for the save."""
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

    `name` because the *shape* of a ruling ledger is shared and the question each
    one answers is not — the ink layers ask what the zoning legitimately fails to
    cover, `_para_exempt.json` asks which measured indents are not paragraph
    openings. Same file shape, same corrupt-file reading, different question.
    """
    data = read_rulings(Path(store) / name)
    return {k: list(v) for k, v in data.items() if not k.startswith("_")}


def clean_regions(ref: str, regions: list[dict] | None) -> list[dict]:
    """Validate and normalise one page's rulings.

    **A reason is required and is the point of the file.** Every suppression is a
    claim that something on the paper is not what the check took it for, and
    "the tool complained and I made it stop" is not a record of anything. A year
    from now the note is the only thing that distinguishes a ruled artifact from
    a hidden mistake.

    **Two dispositions, and `covered_by` is what tells them apart.** Without it a
    ruling says *not type* — a smudge, a gutter blob, offset from the facing page.
    With it the ruling says *type, and already keyed*: this ink is the part of
    line N that N's box strangled, so the band is not a dropped line because it is
    not a separate line at all. Both stop `gaps` reporting a finding; only one of
    them is true of a clipped folio, and the file used to have to say the false
    one. `1-051` carries the note "half of undersized folio line" under a
    disposition that reads "not type", which is the contradiction this field
    exists to end.

    `covered_by` is the record for a box a human leaves as it is; one that plainly
    misses its ink can be corrected instead (`box_line`, `ocr box`).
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
            # The third disposition: type, and deliberately not keyed. Scoped to
            # its column, since the lines beside it are keyed and a dropped one
            # among them must still report.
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

    **Through `atomic.write_atomic`**, because this file holds *every* page's
    rulings and both callers read the whole thing, change one key and write it
    all back. A `POST /zones/save` and a CLI sweep are an ordinary pair here, and
    a torn write leaves the file unparseable for all 832 pages at once — where
    each ruling carries a required reason a human typed. `_ink_exempt.json` has
    no `.prev` and no journal, so there is nothing to recover it from.

    The rename does not make the read-modify-write safe; the last writer still
    wins. It makes the file always whole, which is the half that is cheap.
    """
    p = Path(store) / INK_EXEMPT_JSON
    doc: dict = {"_about": about}
    doc.update({k: data[k] for k in sorted(data, key=parse_ref)})
    write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return p


def ink_excuse(band: dict, regions: list[dict]) -> dict | None:
    """The recorded region covering this band, if any.

    Matched on the band's **midpoint**, not on its edges: the band is re-measured
    from the raster on every run and its exact extent moves by a pixel or two with
    any change to a neighbouring zone, so an edge test would silently stop matching.
    The midpoint is stable, and regions are stored tight enough that it cannot
    wander into a neighbouring finding.
    """
    mid = band["vpos"] + band["height"] / 2
    for r in regions:
        if not r["y0"] <= mid <= r["y1"]:
            continue
        # A region scoped to a column answers only the ink in it: the lines beside
        # it are keyed, and a band dropped among them is still a finding.
        if "x0" in r and not r["x0"] <= band["hpos"] + band["width"] / 2 <= r["x1"]:
            continue
        return r
    return None


def untranscribed(ref: str, root: Path = Path(".")) -> list[dict]:
    """This page's rulings that a column of type is deliberately not keyed —
    what `tei generate` sets as a `<gap>` where the column stands."""
    return [r for r in load_ink_exempt(root).get(norm_ref(ref), [])
            if r.get("untranscribed")]


# --------------------------------------------------------------- the line layer

def load_ink_exempt(root: Path = Path(".")) -> dict[str, list[dict]]:
    """Line-level rulings: bands inside a zone that are not dropped lines."""
    return load_exemptions(lines_dir(root))


def set_ink_exempt(ref: str, regions: list[dict],
                   root: Path = Path(".")) -> dict:
    """Record bands inside a zone that a human has ruled are not a line.

    Scoped to a band, never to the page: the next dropped line on the same leaf
    must still report. The zone layer's equivalent is `zones.set_ink_exempt`, and
    the two files are never merged — see this module's docstring for why.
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
