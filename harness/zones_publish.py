"""Unreviewed zones: what a page publishes on a model's zoning, and what a human sees.

`readings`' rule one stage earlier. Under a text's `zones_publish` ruling
(`layout.zones_publish`) a page need not wait for `zones edit`: the machine's bands
with the review agent's verdict applied go to **`llm/zones/`**, and every consumer that
builds a page reads them through `readings.zone_source`, at `#llm`. `gt/zones/` is never
written: it is the segmenter's training set, and a model's bands in it would teach the
segmenter its own output.

**A page with text outside every band is held, not published.** Whatever text is present
reads as correct, so a line the zoning dropped is an omission nothing downstream can
see. Over *The Chukchee*'s 138 held-out pages (2026-12-26) the segmenter left such a
hole on 6, every one real; the editor's own zones leave a line out on none.

**The human's share is `triage`**: the held pages, the pages the reviewer left a note
on, and a random sample of the rest. The published file stays when a human then keys
the page, since the pair is what `estimate` compares.
"""
from __future__ import annotations

from pathlib import Path

from . import leaves, provenance
from . import zones as zmod
from . import zones_config as zc
from . import zones_review as zr
from .layout import zones_publish
from .lines import alto_for_lines, line_band, page_lines
from .paths import all_refs, verdict_path
from .readings import LLM_ZONES, draw, judge
from .refs import norm_ref

STEP = "harness zones publish"
BODY = ("MainZone-P", "MainZone-Continued")
CLASSES = ("held", "noted", "sample", "plain")


def candidates(root: Path = Path(".")) -> list[str]:
    """Every page a machine zoned that no human has keyed or ruled a leaf."""
    splits = zmod.load_splits(root)
    keyed = set(all_refs(root, zmod.ZONEDIR))
    return [r for r in all_refs(root, zmod.MZDIR)
            if r not in keyed and not zmod.is_exempt(r, root, splits)]


def check(ref: str, root: Path = Path("."), cfg: dict | None = None) -> dict:
    """The verdict's record (`zones_review.issues`) and `held`: why the page may not
    publish, empty where it may."""
    ref = norm_ref(ref)
    if zmod.is_exempt(ref, root):
        return {"ref": ref, "verdict": None, "zones": None,
                "held": ["ruled not a text page"]}
    if zmod.has_zones(ref, root):
        return {"ref": ref, "verdict": None, "zones": None,
                "held": ["a human keyed it in gt/zones/"]}
    rec = zr.issues(ref, root, cfg)
    held = [f"{e['rule']}: {e['detail']}" for e in rec["errors"] + rec["inherited"]]
    if why := leaves.unready(ref, root):
        held.append(why)
    held += [f"text outside every band: {h}" for h in rec["open"]]
    return {**rec, "held": held}


def publish(ref: str, root: Path = Path("."), cfg: dict | None = None,
            commit: bool = False) -> dict:
    """Lay one page's reviewed bands into `llm/zones/`. A held page is a `ValueError`."""
    if not zones_publish(root):
        raise ValueError("this text carries no `zones_publish` ruling in project.json, "
                         "so no page of it may stand on zones nobody has keyed")
    rec = check(ref, root, cfg)
    ref = rec["ref"]
    if rec["held"]:
        raise ValueError(f"{ref}: {'; '.join(rec['held'])}")
    base, v = rec["base"], rec["verdict"]
    row = {"ref": ref, "bands": len(rec["zones"]), "edits": len(v["edits"]),
           "notes": len(v.get("notes") or [])}
    if commit:
        tree = zmod.build_alto(ref, rec["zones"], zmod.raster_size(ref, root),
                               id_prefix="llm", root=root)
        desc = tree.getroot().find(f"{{{zmod.ALTO_NS}}}Description")
        # A `rule`: this step applies a verdict and judges nothing. Whose judgement the
        # verdict is, the input names, and the store is what makes the page `#llm`.
        desc.append(provenance.alto_processing(provenance.Producer(
            step=STEP, label="a model's verdict applied", kind="rule", version="1",
            inputs={"bands": base["file"], "bands_sha256": base["bands_sha256"],
                    "bands_by": base["producer"],
                    "verdict": f"review/{ref}/zones.json",
                    "verdict_sha256": provenance.digest(verdict_path(ref, root))})))
        dest = zmod.alto_for(ref, root, LLM_ZONES)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = zmod.tmp_for(dest)
        tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", pretty_print=True)
        tmp.replace(dest)
    return row


def shape(zones: list[dict], lines: list[dict]) -> dict[int, tuple[str, bool]]:
    """`{line: (label, opens)}`: what a zoning makes of the page's text.

    **Paragraphs, not rectangles.** A `Continued` band joins what is above it
    (`tei generate`), so a paragraph cut into two Continued bands is one paragraph, and
    `Continued` differs from `P` in one line only: whether its first line opens one."""
    out: dict[int, tuple[str, bool]] = {}
    seen = set()
    for r in sorted(lines, key=lambda r: (r["vpos"], r["index"])):
        i = line_band(r, zones)
        label = zones[i]["label"] if i is not None else ""
        opens = i is not None and i not in seen and label != "MainZone-Continued"
        seen.add(i)
        out[int(r["index"])] = ("MainZone-P" if label in BODY else label, opens)
    return out


def differs(ref: str, root: Path = Path(".")) -> list[int]:
    """The lines the published zones and the human's make something else of."""
    lines = [r for r in page_lines(alto_for_lines(ref, root, zr.OCR_STORE), root, ref=ref)
             if r.get("vpos") is not None and r.get("height") is not None]
    a, b = (shape(zmod.read_zones(ref, root, store=s), lines)
            for s in (LLM_ZONES, zmod.ZONEDIR))
    return [i for i in a if a[i] != b[i]]


def _sampled(ref: str, root: Path) -> bool:
    ruling = zones_publish(root)
    return bool(ruling) and draw(ref, "zones", root) < ruling["sample"]


def triage(refs: list[str], root: Path = Path("."), tick=None) -> list[dict]:
    """`{ref, class, why}` for each page no human has keyed."""
    from .parallel import ptrack
    cfg = zc.load_config(root)
    rows = []
    for ref in ptrack(refs, tick):
        rec = check(ref, root, cfg)
        notes = [str(n["text"]) for n in (rec["verdict"] or {}).get("notes") or []
                 if isinstance(n, dict) and n.get("text")]
        if rec["held"]:
            cls, why = "held", "; ".join(rec["held"])
        elif notes:
            cls, why = "noted", "; ".join(notes)
        else:
            cls, why = ("sample" if _sampled(ref, root) else "plain"), ""
        rows.append({"ref": rec["ref"], "class": cls, "why": why})
    return rows


def estimate(root: Path = Path(".")) -> dict:
    """What the sampled pages a human has since keyed say about the pages nobody opens.

    A page is wrong where any line's label or paragraph changed. The human's save
    starts from the model's bands, so an error they pass over counts as right: the
    rate is a floor."""
    ruling = zones_publish(root)
    if not ruling:
        raise ValueError("this text carries no `zones_publish` ruling in project.json, "
                         "so no page of it may stand on zones nobody has keyed")
    drawn = n = k = 0
    for ref in all_refs(root, LLM_ZONES):
        noted = (zr.load(ref, root) or {}).get("notes")
        if noted or not _sampled(ref, root):
            continue
        drawn += 1
        if zmod.has_zones(ref, root):
            n += 1
            k += bool(differs(ref, root))
    return judge(k, n, drawn, ruling["max_error"])
