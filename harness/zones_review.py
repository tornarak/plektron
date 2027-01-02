"""The zone review pass: an agent's verdict on the rule's zones.

`zones propose` writes `mz/zones/` by rule (`#mz`). An agent reviewing that file
writes `review/PP-NNN/zones.json` (`#llm`): **edits against the file, never a
restatement of it** — a model never authors structure a store already holds
(CLAUDE.md, "Rulings"). The editor opens the rule's bands with the edits
applied (`zones edit`, the `llm` view), and a human save is what writes `gt/zones/`.
Nothing here writes a zone file.

**It covers the page's lines too**: a verdict may add a line, part one, give one another box
or place, drop a number that is no line's, or say a mark is no type (`line_review`). `zones accept` puts both in.

**Edits name band numbers and line indices.** A band is numbered 1… in
`zones.read_zones` order; a line is its `page_lines` index; a line belongs to the
band holding its vertical centre (`lines.line_band`). The verdict names the **bands'
digest** (`bands_digest`), and its lines' (`lines_digest`), so it goes stale visibly when
what it numbers changes. **A fix made to a line since does not stale it**: `baseline` goes
back to the page as the review saw it (`fixes.states`), and what it says is laid by place.

**The digest is of the bands, not the file** (the editor, 2026-11-15). An edit's
meaning depends on each band's label, its y-range and the lines it holds, and on
the lines no band holds. The file's digest also covers the zones' x, so moving the
column window would stale every verdict with its bands unchanged.

**Ops apply in a fixed order and always to the original numbering**: relabel,
then merge, then split, then absorb, then add; the line edits after them. Each refers to the bands and lines `zones
bands` printed, never to a band an earlier op made, so no edit's meaning depends
on another's.

**`add` names pixels**, being for text the machine zoned nothing over. Its `y0`/`y1`
are the ones `zones bands` printed beside the loose lines or the uncovered ink, and the
bands it yields may not overlap another's. A `split` or an `absorb` names one, `y0` in place of
`line`, where the line is one the verdict itself adds.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import fixes, line_review, provenance, zone_answers, zone_questions
from . import zones as zmod
from . import zones_config as zc
from .atomic import write_atomic
from .layout import px
from .lines import alto_for_lines, line_band, page_lines
from .paths import all_refs, verdict_path
from .readings import LLM_ZONES
from .refs import norm_ref

OPS = ("relabel", "merge", "split", "absorb", "add", *line_review.FIELDS)
#: Each op's fields beyond `op` and `why`. A field outside these is refused.
FIELDS = {"relabel": ("band", "label"), "merge": ("band",),
          "split": ("line", "label"), "absorb": ("line", "into"),
          "add": ("y0", "y1", "label"), **line_review.FIELDS}
KEYS = ("ref", "reviewed", "bands", "edits", "notes", "questions")
OCR_STORE = "mz/ocr"


class Missing(ValueError):
    """A store the pass reads holds nothing for this page."""


def bands_digest(bands: list[dict], unbanded: list[int]) -> str:
    """sha256 over what a verdict's band numbers mean: each band's label, y-range
    and lines in `read_zones` order, and the lines no band holds."""
    import hashlib
    doc = {"bands": [[b["label"], int(b["y0"]), int(b["y1"]), b["lines"]] for b in bands],
           "unbanded": sorted(int(i) for i in unbanded)}
    blob = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def lines_digest(lines: list[dict]) -> str:
    """sha256 over what a verdict's line numbers mean: where each stands."""
    import hashlib
    doc = sorted([int(r["index"]), *(round(v) for v in fixes.box_of(r) or ())] for r in lines)
    return hashlib.sha256(json.dumps(doc, separators=(",", ":")).encode()).hexdigest()


def _rel(p: Path, root: Path) -> str:
    """`p` from `root`, as it is named there. **A link is not followed**: a copy of a book for a
    second reviewer reaches `mz/` by one, and the live book's path sent reviewers into it, where
    the first review lies."""
    r, p = Path(root).absolute(), Path(p).absolute()
    if p.is_relative_to(r):
        return str(p.relative_to(r))
    r, p = r.resolve(), p.resolve()
    return str(p.relative_to(r)) if p.is_relative_to(r) else str(p)


def baseline(ref: str, root: Path = Path("."), reviewed: dict | None = None) -> dict:
    """One page's `mz/zones/` file as the agent edits it, read and never re-derived. With a
    verdict's `reviewed`, the page as that review saw it, where it can be had back; else as it
    stands, whose digests are then not the verdict's.

    `bands` are numbered from 1 with their line indices; `unbanded` are the lines
    whose centre no band holds. `zones` and `lines` are the raw inputs `apply` takes,
    `rows` the fixes on those lines.
    """
    ref = norm_ref(ref)
    src = zmod.alto_for(ref, root, zmod.MZDIR)
    if not src.exists():
        raise Missing(f"{ref}: no mz/zones/ file. `harness zones predict {ref}` "
                      "writes one off the scan, or `zones propose --commit` off a "
                      "PDF's text layer")
    ocr = alto_for_lines(ref, root, OCR_STORE)
    if not ocr.exists():
        raise Missing(f"{ref}: no {OCR_STORE}/ file, so no line can be placed in a "
                      "band. `harness lines predict` writes one off the scan, or "
                      "`lines import` from a PDF's text layer")
    zones = zmod.read_zones(ref, root, store=zmod.MZDIR)
    p = provenance.read_producer(src)
    head = {
        "ref": ref, "file": _rel(src, root), "sha256": provenance.digest(src),
        "producer": p.step if p else "", "version": p.version if p else "",
        # None, not "", where the file predates the flags: "" means none fired.
        "flags": p.inputs.get("flags") if p else None, "zones": zones}
    now = head | _over(zones, page_lines(ocr, root, ref=ref)) | {
        "rows": fixes.load(ref, root)}
    said = {k: v for k, v in (reviewed or {}).items() if k in ("bands_sha256", "lines_sha256")}
    if not said or all(now[k] == v for k, v in said.items()):
        return now
    for rows in fixes.states(ref, root):
        then = _over(zones, page_lines(ocr, root, ref=ref, rows=rows))
        if all(then[k] == v for k, v in said.items()):
            return head | then | {"rows": rows}
    return now


def _over(zones: list[dict], lines: list[dict]) -> dict:
    """`lines` told off to the `zones` that hold them, and the digests of both."""
    # A line with no box cannot be in a band.
    lines = [r for r in lines if r.get("vpos") is not None and r.get("height") is not None]
    members: dict[int, list[int]] = {i: [] for i in range(len(zones))}
    unbanded = []
    for r in lines:
        i = line_band(r, zones)
        if i is None:
            unbanded.append(r)
        else:
            members[i].append(int(r["index"]))
    bands = [{"band": i + 1, "label": z["label"], "y0": z["y0"], "y1": z["y1"],
              "lines": " ".join(str(k) for k in members[i])}
             for i, z in enumerate(zones)]
    return {
        "bands_sha256": bands_digest(bands, [int(r["index"]) for r in unbanded]),
        "lines_sha256": lines_digest(lines),
        "bands": bands,
        "unbanded": [{"index": int(r["index"]), "y0": r["vpos"],
                      "y1": r["vpos"] + r["height"], "text": r.get("text") or ""}
                     for r in unbanded],
        "lines": lines,
    }


def types_table(cfg: dict) -> list[dict]:
    """The declared types as the agent judges against them, from the config."""
    return [{"label": t["label"], "key": t.get("key", ""), "name": t.get("name", ""),
             "description": t.get("description", "")} for t in cfg["types"]]


def load(ref: str, root: Path = Path(".")) -> dict | None:
    """The page's verdict file parsed, or None where there is none. Raises `ValueError` on
    a file that is not JSON, which is a finding and not an unreviewed page."""
    p = verdict_path(norm_ref(ref), root)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{_rel(p, root)} is not JSON: {e}") from None


def legible(ref: str, root: Path = Path(".")) -> dict:
    """What can be read of the page's verdict, for a screen or a list that must open whatever
    an agent wrote: `{}` of a file that is no object, its `notes` only those with words.
    `issues` is what says a verdict is written wrong."""
    try:
        v = load(ref, root)
    except ValueError:
        return {}
    if not isinstance(v, dict):
        return {}
    notes = v.get("notes")
    return {**v, "notes": [n for n in notes if isinstance(n, dict)
                           and isinstance(n.get("text"), str)] if isinstance(notes, list) else []}


def _cy(r: dict) -> float:
    return float(r["vpos"]) + float(r["height"]) / 2


def apply(zones: list[dict], lines: list[dict], edits: list[dict]) -> list[dict]:
    """The rule's bands with the edits applied. Pure; `edits` already passed `issues`.

    Every band an edit touched carries `why`, the list of reasons; a band no edit
    touched comes back exactly as it went in.
    """
    out = [dict(z) for z in zones]
    why: list[list[str]] = [[] for _ in zones]
    member: dict[int, int] = {}
    by_idx: dict[int, dict] = {}
    for r in lines:
        by_idx[int(r["index"])] = r
        i = line_band(r, zones)
        if i is not None:
            member[int(r["index"])] = i

    for e in edits:
        if e["op"] == "relabel":
            out[e["band"] - 1]["label"] = e["label"]
            why[e["band"] - 1].append(e["why"])

    merged = {e["band"] - 1: e["why"] for e in edits if e["op"] == "merge"}
    groups: list[list[int]] = []
    for i in range(len(out)):
        if i in merged and groups:
            groups[-1].append(i)
        else:
            groups.append([i])

    splits: dict[int, dict] = {e["line"]: e for e in edits if e["op"] == "split"}
    result: list[tuple[dict, list[str]]] = []
    for g in groups:
        head = dict(out[g[0]])
        head["y1"] = out[g[-1]]["y1"]
        reasons = list(why[g[0]]) + [merged[i] for i in g[1:]]
        # A loose line the merge spans is in the band too, and a split may fall on it.
        mine = sorted((r for k, r in by_idx.items() if member.get(k) in g
                       or (k not in member and head["y0"] <= _cy(r) <= head["y1"])), key=_cy)
        cuts = []
        for pos, r in enumerate(mine):
            e = splits.get(int(r["index"]))
            if e is None or pos == 0:
                continue
            prev = mine[pos - 1]
            cut = (int(prev["vpos"]) + int(prev["height"]) + int(r["vpos"])) // 2
            # Between the two centres whatever the boxes do, so each line stays in
            # the band it was split into.
            cut = max(int(_cy(prev)) + 1, min(int(_cy(r)) - 1, cut))
            cuts.append((cut, e))
        if not cuts:
            result.append((head, reasons))
            continue
        top = dict(head, y1=cuts[0][0])
        result.append((top, reasons + [cuts[0][1]["why"]]))
        for k, (cut, e) in enumerate(cuts):
            y1 = cuts[k + 1][0] if k + 1 < len(cuts) else head["y1"]
            piece = dict(head, label=e["label"], y0=cut, y1=y1)
            piece.pop("id", None)
            result.append((piece, [e["why"]]))

    for e in edits:
        if e["op"] != "absorb":
            continue
        r = by_idx[e["line"]]
        cy = _cy(r)
        # A merge across the line has already taken it in: the band that holds it
        # now is the one it was absorbed into, and only the reason is added.
        inside = [i for i, (z, _) in enumerate(result) if z["y0"] <= cy <= z["y1"]]
        if inside:
            result[inside[0]][1].append(e["why"])
            continue
        if e["into"] == "above":
            k = max(i for i, (z, _) in enumerate(result) if z["y1"] < cy)
            result[k][0]["y1"] = max(result[k][0]["y1"], int(r["vpos"]) + int(r["height"]))
        else:
            k = min(i for i, (z, _) in enumerate(result) if z["y0"] > cy)
            result[k][0]["y0"] = min(result[k][0]["y0"], int(r["vpos"]))
        result[k][1].append(e["why"])

    final = []
    for z, reasons in result:
        if reasons:
            z["why"] = reasons
        final.append(z)
    for e in edits:
        if e["op"] == "add":
            # The page's one column, off any band: `x` is never an edit's to say.
            x = {k: zones[0][k] for k in ("x0", "x1")} if zones else {}
            final.append({"label": e["label"], **x, "y0": e["y0"], "y1": e["y1"],
                          "why": [e["why"]]})
    return sorted(final, key=lambda z: z["y0"])


def loose(ref: str, zones: list[dict], lines: list[dict], root: Path = Path("."),
          cfg: dict | None = None, windows: list[dict] | None = None,
          ink=None, omits: list[dict] = ()) -> list[dict]:
    """Printed text no band holds: lines whose centre is in none, and ink that no band,
    figure or line accounts for, less what a ruling or `omits` says of its ink. `{line, y0,
    y1}`, `line` None for bare ink."""
    from .corrections import page_rulings
    from .lines import ink_mask
    from .zones_rule import missing_lines
    cfg = cfg or zc.load_config(root)
    ink = ink_mask(zmod.scan_for(ref, root)) if ink is None else ink
    windows = windows or zmod.page_windows(ref, root, cfg, ink)
    said = [[o.get("x0", 0), o["y0"], o.get("x1", ink.shape[1]), o["y1"]]
            for o in (*page_rulings(ref, root), *omits)]

    def settled(b) -> bool:
        return any(fixes.covers(o, b) for o in said)
    out = [{"line": int(r["index"]), "y0": int(r["vpos"]),
            "y1": int(r["vpos"]) + int(r["height"])}
           for r in lines if line_band(r, zones) is None
           # A line somebody added or cut has no text yet, and is print all the same.
           and ((r.get("text") or "").strip() or r.get("fixed"))
           and not r.get("in_figdesc") and not r.get("in_graphic") and not settled(fixes.box_of(r))]
    # A text with measured mark sizes sets blots and rules aside; elsewhere every band
    # of ink counts, and a blot costs a human one look.
    bare = (missing_lines(ref, zones, root, cfg, windows, ink) if "text_rule" in cfg
            else [dict(zip(("x0", "y0", "x1", "y1"), map(int, fixes.box_of(b)), strict=True))
                  for b in zmod.uncovered_ink(ref, zones, root, cfg, windows, ink)])
    out += [{"line": None, "y0": b["y0"], "y1": b["y1"]} for b in bare
            if not settled((b["x0"], b["y0"], b["x1"], b["y1"])) and not any(o["y0"] < b["y1"] and b["y0"] < o["y1"] for o in out)]
    return sorted(out, key=lambda o: o["y0"])


def unlined(ref: str, zones: list[dict], lines: list[dict], root: Path = Path("."),
            omits: list[dict] = ()) -> list[dict]:
    """Print inside a zone and in no line, `{x0, y0, x1, y1}`: `lines.missing_print` over the
    page as `zones` and `lines` would have it, less the ink `omits` say is no type."""
    from .corrections import ink_excuse
    from .lines import _band_zone, missing_print
    from .refs import DISCARD_ZONES
    return [{"x0": int(b["hpos"]), "y0": int(b["vpos"]), "x1": int(b["hpos"] + b["width"]),
             "y1": int(b["vpos"] + b["height"])}
            for b in missing_print(ref, root, OCR_STORE, recs=lines)
            if (z := _band_zone(b, zones)) and z not in DISCARD_ZONES
            and not ink_excuse(b, list(omits))]


#: How high and wide a mark is that may be a letter, at 300 dpi.
LETTER = ((11, 55), (5, 60))


def called_dirt(ref: str, lines: list[dict], omits: list[dict],
                root: Path = Path("."), ink=None) -> list[dict]:
    """The `omits` that hold marks the size of letters and in no line, two at least, with how
    many: `{x0, y0, x1, y1, marks}`. A reviewer called the last row of a table of letters, `w y`,
    a smudge (*Chukchee Mythology*, 1-005), and nothing else would have said that it was print."""
    import numpy as np
    from scipy import ndimage

    from .columns import printed_line
    from .lines import ink_mask
    out = []
    if not omits:
        return out
    ink = ink_mask(zmod.scan_for(ref, root)) if ink is None else ink
    held = [fixes.box_of(r) for r in lines if r.get("vpos") is not None and r.get("width")]
    held += [(x, y, x + w, y + h) for x, y, w, h in printed_line(ref, root)]
    (low, high), (thin, wide) = ([px(root, v) for v in pair] for pair in LETTER)
    for o in omits:
        x0, y0, x1, y1 = (int(o[k]) for k in ("x0", "y0", "x1", "y1"))
        here = ink[y0:y1, x0:x1].copy()
        for a, b, c, d in held:
            here[max(0, round(b) - y0):max(0, round(d) - y0), max(0, round(a) - x0):max(0, round(c) - x0)] = False
        found = ndimage.find_objects(ndimage.label(here, np.ones((3, 3)))[0])
        n = sum(low <= v.stop - v.start <= high and thin <= u.stop - u.start <= wide
                for v, u in found)
        if n > 1:
            out.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "marks": n})
    return out


def _edit_errors(v: dict, base: dict, cfg: dict, added: list[dict]) -> list[dict]:
    """Everything wrong with the verdict before it is applied, but what its line edits are
    held to (`line_review.rows`). `added` are the lines those add, numbered below 0."""
    errors: list[dict] = []

    def err(rule: str, detail: str):
        errors.append({"rule": rule, "detail": detail})

    for k in sorted(set(v) - set(KEYS)):
        err("unknown-key", f"{k!r} is not a verdict field ({', '.join(KEYS)})")
    if v.get("ref") != base["ref"]:
        err("wrong-ref", f"names {v.get('ref')!r}, but the file is {base['ref']}'s")
    rev = v.get("reviewed") or {}
    if rev.get("file") != base["file"]:
        err("wrong-file", f"reviewed {rev.get('file')!r}, not {base['file']}")
    if "bands_sha256" not in rev:
        err("stale", "names no bands_sha256: review the page again")
        return errors
    if off := [k for k in ("bands_sha256", "lines_sha256") if rev.get(k, base[k]) != base[k]]:
        err("stale", "; ".join(f"{k} is {rev[k]!r} here and {base[k]!r} in `zones bands`"
                               for k in off)
            + f". Either it is miscopied, or the page of {base['file']} has changed under the "
              "verdict, whose numbers then mean nothing: review the page again")
        return errors
    n = len(base["zones"])
    if v.get("bands") != n:
        err("band-count", f"says {v.get('bands')!r} bands; the file holds {n}")

    labels = set(zc.types_by_label(cfg))
    member = {}
    lines = [*base["lines"], *added]
    for r in lines:
        i = line_band(r, base["zones"])
        member[int(r["index"])] = i
    centre = {int(r["index"]): _cy(r) for r in lines}
    across = {e.get("band") for e in (v.get("edits") or ()) if isinstance(e, dict) and e.get("op") == "merge"}

    def spanned(ln: int) -> bool:
        """Whether a loose line lies between two bands this verdict merges."""
        return any(b in across and base["zones"][b - 2]["y1"] < centre[ln]
                   < base["zones"][b - 1]["y0"] for b in range(2, n + 1))
    openers = set()
    for i in range(n):
        mine = sorted((r for r in lines if member[int(r["index"])] == i), key=_cy)
        if mine:
            openers.add(int(mine[0]["index"]))

    edits = v.get("edits")
    if not isinstance(edits, list):
        err("edits", "`edits` must be a list, empty where the bands stand")
        edits = []
    relabelled, merged, split_at, absorbed = set(), set(), set(), set()
    absorbs = {e.get("line") for e in edits
               if isinstance(e, dict) and e.get("op") == "absorb"}
    for k, e in enumerate(edits, 1):
        at = f"edit {k}"
        if not isinstance(e, dict) or e.get("op") not in OPS:
            err("op", f"{at}: op must be one of {', '.join(OPS)}")
            continue
        op = e["op"]
        if op in line_review.FIELDS and "lines_sha256" not in rev:
            err("stale", f"{at} ({op}): `reviewed` names no lines_sha256, so no line number "
                         "can be trusted")
            continue
        want = {"op", "why", *FIELDS[op]}
        by_top = op in ("split", "absorb") and "y0" in e
        if by_top:
            want = want - {"line"} | {"y0"}
        if op == "move-line":
            want |= {s for s in line_review.SIDES if s in e}
        for f in sorted(set(e) - want):
            err("field", f"{at} ({op}): {f!r} is not one of its fields")
        for f in sorted(want - set(e)):
            err("field", f"{at} ({op}): {f!r} is missing")
        if not isinstance(e.get("why"), str) or not e["why"].strip():
            err("why", f"{at} ({op}): `why` must say which ruling or type "
                       "description the band contradicts")
        if "band" in FIELDS[op]:
            b = e.get("band")
            if not isinstance(b, int) or isinstance(b, bool) or not 1 <= b <= n:
                err("band-range", f"{at} ({op}): band {b!r} is not 1..{n}")
                continue
        if op in line_review.FIELDS:
            continue
        ln = e.get("line")
        if by_top:
            ln = next((int(r["index"]) for r in added if r["vpos"] == e["y0"]), None)
            if ln is None:
                err("line-range", f"{at} ({op}): no line this verdict adds has its top at "
                                  f"y {e['y0']!r}")
                continue
        elif "line" in FIELDS[op]:
            if not isinstance(ln, int) or isinstance(ln, bool) or ln not in member:
                err("line-range", f"{at} ({op}): line {ln!r} is not a line of the page")
                continue
        if "label" in FIELDS[op] and e.get("label") not in labels:
            err("label", f"{at} ({op}): {e.get('label')!r} is not a declared type")
        if op == "relabel":
            b = e["band"]
            if b in relabelled:
                err("conflict", f"{at}: band {b} is relabelled twice")
            relabelled.add(b)
            if e.get("label") == base["zones"][b - 1]["label"]:
                err("no-op", f"{at}: band {b} is already {e['label']}")
        elif op == "merge":
            b = e["band"]
            if b == 1:
                err("conflict", f"{at}: band 1 has no band above to merge into")
            if b in merged:
                err("conflict", f"{at}: band {b} is merged twice")
            merged.add(b)
        elif op == "split":
            if member[ln] is None and not spanned(ln):
                err("conflict", f"{at}: line {ln} is in no band; absorb it instead")
            # Merged into the one above, its first line opens nothing, and the cut falls between
            # the lines: how a band that holds half a title is put right.
            elif ln in openers and member[ln] + 1 not in across:
                err("conflict", f"{at}: line {ln} already opens band {member[ln] + 1}")
            if ln in split_at:
                err("conflict", f"{at}: two splits at line {ln}")
            split_at.add(ln)
        elif op == "absorb":
            if member[ln] is not None:
                err("conflict", f"{at}: line {ln} is in band {member[ln] + 1} already")
            if ln in absorbed:
                err("conflict", f"{at}: line {ln} is absorbed twice")
            absorbed.add(ln)
            into = e.get("into")
            if into not in ("above", "below"):
                err("field", f"{at}: `into` is above or below, not {into!r}")
            else:
                r = next(x for x in lines if int(x["index"]) == ln)
                side = [z for z in base["zones"]
                        if (z["y1"] < _cy(r) if into == "above" else z["y0"] > _cy(r))]
                if not side:
                    err("conflict", f"{at}: no band {into} line {ln}")
        elif op == "add":
            y0, y1 = e.get("y0"), e.get("y1")
            if not all(isinstance(y, int) and not isinstance(y, bool)
                       for y in (y0, y1)) or not 0 <= y0 < y1:
                err("field", f"{at}: `y0` and `y1` are page rows, top above bottom; "
                             f"got {y0!r}, {y1!r}")
            elif not n:
                err("conflict", f"{at}: the page has no band to take its column from")
            else:
                taken = sorted(int(r["index"]) for r in base["lines"]
                               if y0 <= _cy(r) <= y1
                               and (member[int(r["index"])] is not None
                                    or int(r["index"]) in absorbs))
                if taken:
                    err("conflict", f"{at}: lines {taken} are in a band already; an "
                                    "added band holds only loose text")
    for b in sorted(relabelled & merged):
        err("conflict", f"band {b} is both relabelled and merged; a merge takes the "
                        "label of the band above, so the relabel would be lost")

    notes = v.get("notes", [])
    if not isinstance(notes, list):
        err("notes", "`notes` must be a list")
        notes = []
    for k, note in enumerate(notes, 1):
        if not isinstance(note, dict) or not str(note.get("text") or "").strip():
            err("notes", f"note {k}: needs a `text`")
            continue
        for f in sorted(set(note) - {"line", "text"}):
            err("notes", f"note {k}: {f!r} is not a note field (line, text)")
        if "line" in note and note["line"] not in member:
            err("notes", f"note {k}: line {note['line']!r} is not a line of the page")
    return errors


def geometry(ref: str, root: Path, cfg: dict,
              ink) -> tuple[int, list | None, list, int]:
    measure = zc.window_width(zc.part_spec(cfg, ref))
    over = zc.override_windows(cfg, ref)
    windows = over if over is not None else zmod.page_windows(
        ref, root, cfg, ink)
    _, page_h = zmod.raster_size(ref, root)
    return measure, over, windows, page_h


def where(o: dict) -> str:
    """One of `loose`'s, in words."""
    return (f"line {o['line']}" if o["line"] is not None else "ink") + f" at {o['y0']}-{o['y1']}"


def issues(ref: str, root: Path = Path("."), cfg: dict | None = None,
           answers: bool = True) -> dict:
    """The gate on one page's verdict: `errors` empty is a verdict that may be shown.

    `inherited` are zone errors the rule's own file already carries, which an edit
    did not introduce and the verdict is not failed for; `zones` is the applied
    result, `None` wherever an error stopped it being computed. `lines` are the page's lines
    with the verdict's fixes on them, `rows` those fixes and `omits` the ink it calls no type.
    `open` is text the applied bands still leave out (`loose`), which fails nothing here and
    holds the page from `zones accept`; `unlined` is print in a band and in no line, and
    `called_dirt` what an `omit` may hold of print (`called_dirt`). The
    editor's answers to the book's questions are in it (`zone_questions`), and, unless
    `answers` is off, what they have said of single zones (`zone_answers`).
    """
    ref = norm_ref(ref)
    cfg = cfg or zc.load_config(root)
    rec = {"ref": ref, "errors": [], "inherited": [], "verdict": None, "zones": None,
           "base": None, "open": [], "lines": [], "rows": [], "omits": [], "unlined": [],
           "called_dirt": []}
    try:
        v = load(ref, root)
    except ValueError as e:
        rec["errors"].append({"rule": "malformed", "detail": str(e)})
        return rec
    if v is None:
        rec["errors"].append({"rule": "missing",
                              "detail": f"no {_rel(verdict_path(ref, root), root)}"})
        return rec
    if not isinstance(v, dict):
        rec["errors"].append({"rule": "malformed", "detail": "not a JSON object"})
        return rec
    rec["verdict"] = v
    try:
        rev = v.get("reviewed")
        base = baseline(ref, root, rev if isinstance(rev, dict) else None)
    except Missing as e:
        rec["errors"].append({"rule": "no-baseline", "detail": str(e)})
        return rec
    rec["base"] = base
    edits = v.get("edits") if isinstance(v.get("edits"), list) else []
    said = [(k, e) for k, e in enumerate(edits, 1)
            if isinstance(e, dict) and e.get("op") in line_review.FIELDS]
    from .lines import ink_mask
    ink = ink_mask(zmod.scan_for(ref, root))
    added = [{"index": -k, "vpos": e["y0"], "height": e["y1"] - e["y0"]} for k, e in said
             if e["op"] == "add-line" and all(isinstance(e.get(y), int) for y in ("y0", "y1"))]
    rec["errors"] = _edit_errors(v, base, cfg, added)
    if not any(e["rule"] == "stale" for e in rec["errors"]):
        rec["errors"] += [{"rule": "question", "detail": q} for q in zone_questions.errors(
            v, ref, root, {int(r["index"]) for r in base["lines"]})]
    if not rec["errors"] and said:
        rows, rec["omits"], wrong = line_review.rows(
            ref, said, base["lines"], root, ink, frozenset(
                r["index"] for r in base["lines"] if line_band(r, base["bands"]) is None))
        rec["errors"] = [{"rule": "line", "detail": w} for w in wrong]
        size = list(zmod.raster_size(ref, root))
        rec["rows"] = [{**r, "by": "model", "page": size} for r in rows]
    if rec["errors"]:
        return rec
    tops = {r["vpos"]: r["index"] for r in added}
    got = apply(base["zones"], [*base["lines"], *added],
                [{**e, "line": tops[e["y0"]]} if e["op"] in ("split", "absorb") and "y0" in e else e
                 for e in edits if e["op"] not in line_review.FIELDS])
    # Over the page as it is now, or, without the editor's answers, as the review saw it.
    have = fixes.load(ref, root) if answers else base["rows"]
    known = [fixes.said(r) for r in have]
    fixed = have + [r for r in rec["rows"] if fixes.said(r) not in known]
    rec["lines"] = base["lines"] if fixed == base["rows"] else page_lines(
        alto_for_lines(ref, root, OCR_STORE), root, ref=ref, rows=fixed)
    got = zone_questions.overlay(v, got, base["lines"], root)
    if answers and (said_by_editor := zone_answers.load(ref, root)["zones"]):
        got = zone_answers.overlay(got, said_by_editor, rec["lines"])
    geo = geometry(ref, root, cfg, ink)
    before = {(e["rule"], e["detail"]) for e in zmod.zone_list_errors(base["zones"], cfg, *geo)}
    for e in zmod.zone_list_errors(got, cfg, *geo):
        if (e["rule"], e["detail"]) in before:
            rec["inherited"].append(e)
        else:
            rec["errors"].append({"rule": f"applied {e['rule']}", "detail": e["detail"]})
    rec["zones"] = got
    rec["open"] = loose(ref, got, rec["lines"], root, cfg, geo[2], ink, rec["omits"])
    rec["unlined"] = unlined(ref, got, rec["lines"], root, rec["omits"])
    rec["called_dirt"] = called_dirt(ref, rec["lines"], rec["omits"], root, ink)
    return rec


def applied(ref: str, root: Path = Path("."), cfg: dict | None = None) -> dict:
    """What the editor's `llm` view shows: the applied bands, or why there are none.

    `stale` is reported apart because the editor draws it apart: its one remedy is to
    review the page again.
    """
    rec = issues(ref, root, cfg)
    v = rec["verdict"] or {}
    return {"zones": rec["zones"] if not rec["errors"] else None,
            "edits": v.get("edits") or [], "notes": v.get("notes") or [],
            "stale": any(e["rule"] == "stale" for e in rec["errors"]),
            "errors": rec["errors"],
            "present": verdict_path(norm_ref(ref), root).exists()}


#: A number of an edit that is a place on the page.
_PLACE = re.compile(r'"(x0|x1|y0|y1|at)":(\s*)(\d+)')


def over(root: Path = Path(".")) -> dict[str, int]:
    """Each page whose verdict still stands, and which of its `fixes.states` that was made
    over. Asked before the rasters move, for `carry`."""
    out = {}
    for ref in all_refs(root, zmod.MZDIR):
        try:
            rev = load(ref, root)["reviewed"]
            base = baseline(ref, root, rev)
            if all(rev.get(k, base[k]) == base[k] for k in ("bands_sha256", "lines_sha256")):
                out[ref] = fixes.states(ref, root).index(base["rows"])
        except (KeyError, TypeError, ValueError, Missing):
            continue
    return out


def carry(steps: dict[str, dict], stood: dict[str, int], root: Path) -> list[str]:
    """After the rasters moved (`scans swap`): the verdicts that stood (`over`) say the same
    of the same bands and lines in their new place, and the zones accepted from one still
    name it. Returns their refs."""
    done = []
    for ref, state in stood.items():
        path, step = verdict_path(ref, root), steps[ref]
        src, was = path.read_text(encoding="utf-8"), provenance.digest(path)
        then = _over(zmod.read_zones(ref, root, store=zmod.MZDIR), page_lines(
            alto_for_lines(ref, root, OCR_STORE), root, ref=ref,
            rows=fixes.states(ref, root)[state]))

        def put(m, step=step) -> str:
            d = step["shift"][m[1] in ("y0", "y1")]
            return f'"{m[1]}":{m[2]}{int(m[3]) * step["factor"] - d}'
        new, rev = _PLACE.sub(put, src), json.loads(src)["reviewed"]
        swaps = {rev[k]: then[k] for k in ("bands_sha256", "lines_sha256") if k in rev}
        for a, b in swaps.items():
            new = new.replace(a, b)
        write_atomic(path, new)
        took = zmod.alto_for(ref, root, LLM_ZONES)
        if took.exists() and was in (text := took.read_text(encoding="utf-8")):
            for a, b in {**swaps, was: provenance.digest(path)}.items():
                text = text.replace(a, b)
            write_atomic(took, text)
        done.append(ref)
    return done


def fresh(ref: str, root: Path = Path(".")) -> bool:
    """Whether a verdict exists and names the rule's bands as they now are."""
    try:
        v = load(ref, root)
        rev = (v if isinstance(v, dict) else {}).get("reviewed") or {}
        base = baseline(ref, root, rev)
    except (ValueError, Missing):
        return False
    return (rev.get("bands_sha256") == base["bands_sha256"]
            and rev.get("lines_sha256", base["lines_sha256"]) == base["lines_sha256"])

