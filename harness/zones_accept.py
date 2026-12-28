"""An agent's zones and lines into the text, unreviewed; what is asked of the editor about
them, and their answer.

`accept` puts a reviewed page's zones into **`llm/zones/`** and its line fixes into
`llm/lines/`, where every consumer reads them at `#llm` (`readings.zone_source`) until the
editor saves the page. `gt/zones/` is never written: it is the segmenter's training set, and a
model's zones in it would teach the segmenter its own output.

**Three things hold a page, and no question does**: its leaf is not settled, its review has an
error, or print lies outside every zone. Nothing downstream could see that such a line is
missing. Over *The Chukchee*'s 138 held-out pages (2026-12-26) the segmenter left such a hole
on 6, every one real; the editor's own zones leave a line out on none.

`asked` is what waits on the editor: why a page is held, print still in no line, what a second
reviewer made otherwise (`zones_twice`), and the reviewer's notes. `answer` makes one zone or
line theirs, and a question about the whole book is `zone_questions`'; **the page stays an agent's until they save it whole**, so the segmenter never
trains on a page they have checked in part.
"""
from __future__ import annotations

from pathlib import Path

from . import fixes, leaves, provenance, zone_answers, zone_questions
from . import zones as zmod
from . import zones_config as zc
from . import zones_review as zr
from .corrections import ED, _ink_of, _set_ink
from .fixes import box_of
from .lines import alto_for_lines, line_band, page_lines
from .paths import all_refs, review_dir, verdict_path
from .readings import LLM_ZONES
from .refs import norm_ref

STEP = "harness zones accept"
BODY = ("MainZone-P", "MainZone-Continued")
ASKS = ("held", "print in no line", "read twice", "note")


def candidates(root: Path = Path(".")) -> list[str]:
    """Every reviewed page that is the agents': not saved by the editor, not ruled a leaf."""
    splits, saved = zmod.load_splits(root), set(all_refs(root, zmod.ZONEDIR))
    return [r for r in all_refs(root, zmod.MZDIR) if r not in saved
            and verdict_path(r, root).exists() and not zmod.is_exempt(r, root, splits)]


def accepted(ref: str, root: Path = Path(".")) -> bool:
    """Whether the page's zones in the text are this review of it."""
    p, v = zmod.alto_for(ref, root, LLM_ZONES), verdict_path(norm_ref(ref), root)
    if not (p.exists() and v.exists()):
        return False
    made = provenance.read_producer(p)
    return bool(made) and made.inputs.get("verdict_sha256") == provenance.digest(v)


def check(ref: str, root: Path = Path("."), cfg: dict | None = None) -> dict:
    """The review's record (`zones_review.issues`) and `held`: why the page may not go in,
    empty where it may."""
    ref = norm_ref(ref)
    for no, why in ((zmod.is_exempt(ref, root), "ruled not a text page"),
                    (zmod.has_zones(ref, root), "the editor has saved it")):
        if no:
            return {"ref": ref, "verdict": None, "zones": None, "held": [why]}
    rec = zr.issues(ref, root, cfg)
    held = [f"{e['rule']}: {e['detail']}" for e in rec["errors"] + rec["inherited"]]
    if why := leaves.unready(ref, root):
        held.append(why)
    held += [f"print outside every zone: {zr.where(o)}" for o in rec["open"]]
    return {**rec, "held": held}


def accept(ref: str, root: Path = Path("."), by: str = "", cfg: dict | None = None,
           commit: bool = False) -> dict:
    """Take one reviewed page in, the editor's answers in it. A held page is a `ValueError`.
    `by` is the model whose review it is; taking the same review again changes nothing."""
    rec = check(ref, root, cfg)
    ref = rec["ref"]
    if rec["held"]:
        raise ValueError(f"{ref}: {'; '.join(rec['held'])}")
    there = [fixes.said(r) for r in fixes.load(ref, root)]
    new = [r for r in rec["rows"] if fixes.said(r) not in there]
    inked = _ink_of(root, "model").get(ref, [])
    omits = [o for o in rec["omits"] if not any(
        all(o[k] == have.get(k) for k in ("x0", "y0", "x1", "y1")) for have in inked)]
    if new and fixes.being_read(ref, root):
        raise ValueError(f"{ref}: somebody has started to read it, and its lines may not "
                         "change under them: `harness lines` puts one right at a time")
    v, lines = rec["verdict"], len(rec["rows"]) + len(rec["omits"])
    row = {"ref": ref, "zones": len(rec["zones"]),
           "zone_edits": len(v["edits"]) - lines, "line_edits": lines,
           "notes": len(v.get("notes") or [])}
    if not commit:
        return row
    if not by.startswith("model:"):
        raise ValueError("whose review is it? --by model:NAME")
    if new:
        have = [r for r in fixes.load(ref, root) if r["by"] != ED]
        fixes.write(ref, have + [{**r, "by": by} for r in new], root, by)
    if omits:
        _set_ink(ref, [*inked, *({**o, "by": by} for o in omits)], root, by)
    base = rec["base"]
    _lay(ref, root, rec["zones"], {
        "bands": base["file"], "bands_sha256": base["bands_sha256"],
        "bands_by": base["producer"], "verdict": f"review/{ref}/zones.json",
        "verdict_sha256": provenance.digest(verdict_path(ref, root)), "verdict_by": by})
    return row


def lay_again(ref: str, root: Path, cfg: dict | None = None) -> None:
    """The zones of a page taken in, once more, with what the editor has said since in them."""
    made = provenance.read_producer(zmod.alto_for(ref, root, LLM_ZONES))
    rec = zr.issues(ref, root, cfg)
    if rec["errors"]:
        raise ValueError(f"{ref}: {'; '.join(e['detail'] for e in rec['errors'])}")
    _lay(ref, root, rec["zones"], {k: v for k, v in made.inputs.items() if k != "answers_sha256"})


def _lay(ref: str, root: Path, zones: list[dict], inputs: dict) -> None:
    tree = zmod.build_alto(ref, zones, zmod.raster_size(ref, root), id_prefix="llm", root=root)
    desc = tree.getroot().find(f"{{{zmod.ALTO_NS}}}Description")
    answers = zone_answers.path(ref, root)
    # A `rule`: this step applies a verdict and judges nothing. Whose judgement the
    # verdict is, the input names, and the store is what makes the page `#llm`.
    desc.append(provenance.alto_processing(provenance.Producer(
        step=STEP, label="a model's verdict applied", kind="rule", version="2",
        inputs={**inputs, **({"answers_sha256": provenance.digest(answers)}
                             if answers.exists() else {})})))
    dest = zmod.alto_for(ref, root, LLM_ZONES)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = zmod.tmp_for(dest)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", pretty_print=True)
    tmp.replace(dest)
    zmod.measure_opens(ref, root)


def picture(ref: str, root: Path = Path("."), rec: dict | None = None) -> Path:
    """The page as its review would have it, zones and numbers drawn on: what the coordinator
    looks at before taking a changed page in."""
    from .lines import write_numbered_page
    rec = rec or check(ref, root)
    keys = {k: t.get("key", "?") for k, t in zc.types_by_label(zc.load_config(root)).items()}
    out = review_dir(ref, root) / "reviewed.png"
    write_numbered_page(ref, out, root, zr.OCR_STORE, zone_store="review", zones=[
        {**z, "band": i, "key": keys.get(z["label"], "?")}
        for i, z in enumerate(rec["zones"], 1)], given=[
        [r["index"], *(round(v) for v in box_of(r))] for r in rec["lines"]])
    return out


# ------------------------------------------------------------- two makings of a page

def shape(zones: list[dict], lines: list[dict]) -> list[tuple[str, bool]]:
    """`(label, opens)` for each of `lines`: what a zoning makes of the page's text.

    **Paragraphs, not rectangles.** A `Continued` band joins what is above it
    (`tei generate`), so a paragraph cut into two Continued bands is one paragraph, and
    `Continued` differs from `P` in one line only: whether its first line opens one."""
    out: list[tuple[str, bool]] = [("", False)] * len(lines)
    seen = set()
    for n in sorted(range(len(lines)), key=lambda n: (lines[n]["vpos"], n)):
        i = line_band(lines[n], zones)
        label = zones[i]["label"] if i is not None else ""
        opens = i is not None and i not in seen and label != "MainZone-Continued"
        seen.add(i)
        out[n] = ("MainZone-P" if label in BODY else label, opens)
    return out


def _makes(it: tuple[str, bool]) -> str:
    return (it[0] or "no zone") + (", opening it" if it[1] else "")


def compare(a: dict, b: dict) -> list[dict]:
    """Where two makings of a page, each its `zones` and `lines`, part: `{what, first, second,
    y0, y1}`, `what` a `line` one of them lacks or parts, a line's `zone`, or the `order`.
    Lines are matched by place, so neither's numbers matter."""
    ax, bx = [box_of(r) for r in a["lines"]], [box_of(r) for r in b["lines"]]
    pairs, out = fixes.match(ax, bx), []

    def tell(what: str, first: str, second: str, boxes) -> None:
        out.append({"what": what, "first": first, "second": second,
                    "y0": round(min(x[1] for x in boxes)), "y1": round(max(x[3] for x in boxes))})
    alone = sorted([(x, 0) for i, x in enumerate(ax) if i not in pairs]
                   + [(x, 1) for j, x in enumerate(bx) if j not in pairs.values()],
                   key=lambda s: s[0][1] + s[0][3])
    rows: list[list] = []
    for x, whose in alone:
        if rows and x[1] <= (rows[-1][-1][0][1] + rows[-1][-1][0][3]) / 2 <= x[3]:
            rows[-1].append((x, whose))
        else:
            rows.append([(x, whose)])
    for r in rows:
        n = [sum(w == k for _, w in r) for k in (0, 1)]
        tell("line", *(f"{k} line{'s' * (k != 1)}" if k else "no line" for k in n),
             [x for x, _ in r])
    sa, sb = shape(a["zones"], a["lines"]), shape(b["zones"], b["lines"])
    last = None
    for i in sorted(pairs, key=lambda i: ax[i][1]):
        said = (_makes(sa[i]), _makes(sb[pairs[i]]))
        if said[0] == said[1]:
            last = None
        elif last == said:
            out[-1]["y1"] = round(ax[i][3])
        else:
            tell("zone", *said, [ax[i]])
            last = said
    order = [pairs[i] for i in sorted(pairs)]
    if moved := [i for i, j, k in zip(sorted(pairs), order, sorted(order), strict=True)
                 if j != k]:
        tell("order", "read in one order", "read in another", [ax[i] for i in moved])
    return out


# ---------------------------------------------------------------- what the editor is asked

def standing(ref: str, root: Path = Path("."), cfg: dict | None = None) -> dict:
    """The page's `zones` and `lines` as they stand, whoever's, and what is wrong with them:
    `held`, and `unlined`, the print in no line. Of a page not taken in yet, what its review
    makes of it."""
    ref, cfg = norm_ref(ref), cfg or zc.load_config(root)
    mine = zmod.has_zones(ref, root)
    if not mine and not accepted(ref, root):
        return check(ref, root, cfg)
    store = zmod.ZONEDIR if mine else LLM_ZONES
    zones = zmod.read_zones(ref, root, store=store)
    lines = [r for r in page_lines(alto_for_lines(ref, root, zr.OCR_STORE), root, ref=ref)
             if box_of(r)]
    out = {"ref": ref, "zones": zones, "lines": lines, "held": [], "unlined": []}
    if not mine:
        out["held"] = [f"print outside every zone: {zr.where(o)}"
                       for o in zr.loose(ref, zones, lines, root, cfg)]
        out["unlined"] = zr.unlined(ref, zones, lines, root)
    return out


def asked(ref: str, root: Path = Path("."), cfg: dict | None = None) -> list[dict]:
    """The page's open questions: `{ref, ask, said, other, y0, y1}`. Nothing of a page the
    editor has saved, nor of what they have answered."""
    from .zones_twice import differ
    ref, out = norm_ref(ref), []
    if zmod.has_zones(ref, root) or zmod.is_exempt(ref, root):
        return out
    now, said = standing(ref, root, cfg), zone_answers.load(ref, root)

    def ask(kind: str, text: str, other: str = "", y0="", y1="") -> None:
        out.append({"ref": ref, "ask": kind, "said": text, "other": other, "y0": y0, "y1": y1})
    for why in now["held"]:
        ask("held", why)
    for u in now.get("unlined") or ():
        ask("print in no line", f"x {u['x0']}-{u['x1']}", y0=u["y0"], y1=u["y1"])
    theirs = [(a["y0"], a["y1"]) for a in said["zones"]] + [
        (b[1], b[3]) for r in now.get("lines") or () if r.get("fixed") == ED and (b := box_of(r))]
    def settled(y0: float, y1: float) -> bool:
        return any(lo <= (y0 + y1) / 2 <= hi for lo, hi in theirs)
    for d in differ(ref, root, now):
        if not settled(d["y0"], d["y1"]):
            ask("read twice", f"{d['what']}: {d['first']}", d["second"], d["y0"], d["y1"])
    v = zr.legible(ref, root)
    seen = {r["index"]: box_of(r) for r in zr.baseline(ref, root, v.get("reviewed"))["lines"]
            } if theirs and v.get("notes") else {}
    for n in v.get("notes") or ():
        at = seen.get(n.get("line"))
        if n["text"] not in said["notes"] and not (at and settled(at[1], at[3])):
            ask("note", (f"line {n['line']}: " if "line" in n else "") + n["text"])
    return out


def items(ref: str, root: Path = Path("."), now: dict | None = None) -> list[dict]:
    """The page's zones as they stand, numbered from 1 down the page: `{zone, label, y0, y1,
    lines, by}`."""
    now = now or standing(ref, root)
    if not now["zones"]:
        raise ValueError(f"{ref}: {'; '.join(now['held']) or 'no zones'}")
    said = {(a["y0"], a["y1"], a["label"]) for a in zone_answers.load(ref, root)["zones"]}
    whole = zmod.has_zones(ref, root)
    ruled = [] if whole else zone_questions.settled(ref, root, now["zones"])
    return [{"zone": i, "label": z["label"], "y0": z["y0"], "y1": z["y1"],
             "lines": " ".join(str(r["index"]) for r in now["lines"]
                               if line_band(r, now["zones"]) == i - 1),
             "by": "editor" if whole or (z["y0"], z["y1"], z["label"]) in said
             or i - 1 in ruled else "agent"}
            for i, z in enumerate(now["zones"], 1)]


def answer(ref: str, root: Path = Path("."), zone: int | None = None, line: int | None = None,
           label: str | None = None, y0: int | None = None, y1: int | None = None,
           gone: bool = False, notes: bool = False, commit: bool = False) -> dict:
    """Make one zone or line the editor's, the rest of the page left as it was. With nothing
    changed, it is right as it stands. `zone` is its number (`items`), or 0 for one nobody
    drew, which wants a `label`, `y0` and `y1`; `gone`, it is part of the zone above it."""
    ref, cfg = norm_ref(ref), zc.load_config(root)
    said = zone_answers.load(ref, root)
    if notes:
        new = {**said, "notes": [n["text"] for n in zr.legible(ref, root).get("notes") or ()]}
        if commit:
            zone_answers.keep(ref, new, root)
        return {"ref": ref, "notes": len(new["notes"]), "now": "dealt with", "commit": commit}
    if line is not None:
        return _keep_line(ref, line, root, commit)
    now = standing(ref, root, cfg)
    if not now["zones"] or not now.get("lines"):
        raise ValueError(f"{ref}: {'; '.join(now['held']) or 'nothing to answer about'}")
    if zone:
        if not 1 <= zone <= len(now["zones"]):
            raise ValueError(f"{ref} has no zone {zone}: it holds 1-{len(now['zones'])}")
        old = now["zones"][zone - 1]
    elif label is None or y0 is None or y1 is None or gone:
        raise ValueError("a new zone wants --label, --y0 and --y1")
    else:
        old = {}
    if gone and zone == 1:
        raise ValueError(f"{ref}: zone 1 has none above it to be part of")
    if (label or old.get("label")) not in zc.types_by_label(cfg):
        raise ValueError(f"{label!r} is not one of {', '.join(zc.types_by_label(cfg))}")
    new = {"y0": old.get("y0") if y0 is None else y0, "y1": old.get("y1") if y1 is None else y1,
           "label": label or old["label"], "gone": gone}
    if not new["y0"] < new["y1"]:
        raise ValueError(f"an empty zone, y {new['y0']}-{new['y1']}")
    zones = zone_answers.overlay(now["zones"], [new], now["lines"])
    size = zmod.raster_size(ref, root)
    before = {e["detail"] for e in zmod.zone_list_errors(now["zones"], cfg, *_geo(ref, root, cfg))}
    if bad := [e["detail"] for e in zmod.zone_list_errors(zones, cfg, *_geo(ref, root, cfg))
               if e["detail"] not in before] or (["it leaves the page"] * (new["y1"] > size[1])):
        raise ValueError(f"{ref}: {'; '.join(bad)}")
    row = {"ref": ref, "was": old.get("label", ""), **new, "commit": commit}
    if not commit:
        return row
    clean = [{k: v for k, v in z.items() if k not in ("by", "why")} for z in zones]
    if zmod.has_zones(ref, root):
        zmod.save_zones(ref, clean, root)
        return row
    zone_answers.keep(ref, {**said, "zones": zone_answers.add(said["zones"], new)}, root)
    if accepted(ref, root):
        lay_again(ref, root, cfg)
    return row


def _geo(ref: str, root: Path, cfg: dict):
    from .lines import ink_mask
    return zr.geometry(ref, root, cfg, ink_mask(zmod.scan_for(ref, root)))


def _keep_line(ref: str, line: int, root: Path, commit: bool) -> dict:
    """The line is right as it stands: a fix of the editor's that changes nothing, which no
    agent's then does."""
    if fixes.in_text(ref, root):
        raise ValueError(f"{ref} is read: its lines are its text's now, `harness reading answer`")
    recs = {r["index"]: r for r in page_lines(
        alto_for_lines(ref, root, zr.OCR_STORE), root, ref=ref)}
    if line not in recs:
        raise ValueError(f"{ref} has no line {line}")
    box = [round(v) for v in box_of(recs[line])]
    if commit:
        fixes.change(ref, root, ED, add={"op": "box", "line": box, "to": box,
                                         "note": "right as it stands"})
    return {"ref": ref, "line": line, "now": "right as it stands", "commit": commit}
