"""Pages zoned twice: a random share, reviewed again by an agent who sees nothing of the
first review, to measure how often a review is wrong.

**It stops nothing.** The first review is the page's; where the two part is the editor's to
settle (`zones_accept.asked`), and the rate is what their answers show. A mistake both make is
not seen, so it is a floor.

The second reviewer works in a copy of the book (`lay`), as a page's second reader does
(`twice`). What it made of the page comes home as zones and lines in their places
(`zones_second.json`), not as edits: its numbers are its copy's.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from . import corrections as corr
from . import fixes, zone_answers, zone_questions
from . import twice as T
from . import zones as zmod
from . import zones_review as zr
from .atomic import write_atomic
from .layout import read_twice, stem_for, workspace_root
from .paths import all_refs, review_dir, verdict_path
from .readings import LLM_ZONES, draw
from .refs import norm_ref

SECOND = "zones_second.json"
#: What of a page's `review/` directory is no part of its zoning.
_BEFORE = ("leaf.json", "leaf_second.json", "leaf_answers.json")


def reviewed(root: Path) -> list[str]:
    """Every page taken in on an agent's review, the editor's save of it since or not."""
    return [r for r in all_refs(root, LLM_ZONES) if verdict_path(r, root).exists()]


def drawn(root: Path) -> list[str]:
    share = read_twice(root)
    return [r for r in reviewed(root) if draw(r, "zones twice", root) < share]


def second_path(ref: str, root: Path) -> Path:
    return review_dir(norm_ref(ref), root) / SECOND


def copy_of(root: Path) -> Path:
    return T.copy_of(root, "zones")


def _digest(ref: str, root: Path) -> str:
    return hashlib.sha256(verdict_path(ref, root).read_bytes()).hexdigest()


def lay(refs: list[str], root: Path) -> Path:
    """Lay out the copy for these pages, and return its root."""
    from . import rulings_db as db
    root, out, copy = Path(root), set(refs), copy_of(root)
    top, ws = T.top_of(copy, root), workspace_root(root)
    if top.exists():
        raise ValueError(f"{top} is laid out already")
    if ws:
        T.link(ws, top, lambda n: n in (root.resolve().name, db.DIR))
    T.link(root, copy, lambda n: n in ("review", "llm", "gt", db.DIR))
    T.link(root / "gt", copy / "gt", lambda n: n == "zones")
    T.link(root / "llm", copy / "llm", lambda n: n in ("zones", "lines"))
    stems = {stem_for(r, root) for r in out}
    for store in (zmod.ZONEDIR, LLM_ZONES, fixes.LLM_LINES):
        T.link(root / store, copy / store,
               lambda n: n.split(".")[0] in stems or n == corr.INK_EXEMPT_JSON)
    ink = {r: v for r, v in corr._ink_of(root, "model").items() if r not in out}
    if ink:
        corr.write_exemptions(copy / fixes.LLM_LINES, ink, corr.LINE_EXEMPT_ABOUT)
    T.link(root / "review", copy / "review", lambda n: n in out or n.startswith("_"))
    for r in refs:
        T.link(review_dir(r, root), review_dir(r, copy), lambda n: n not in _BEFORE)
    if db.exists(root):
        db.copy_without(root, copy, out)
    (copy / T.PAGES).write_text(json.dumps({r: _digest(r, root) for r in refs}, indent=1),
                                encoding="utf-8")
    return copy


def laid(root: Path) -> list[str]:
    p = copy_of(root) / T.PAGES
    return sorted(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else []


def take(root: Path) -> list[dict]:
    """Bring each finished second review home: `{ref, state, why}`. The copy goes once every
    page of it is in."""
    copy, out = copy_of(root), []
    for ref in laid(root):
        why = ""
        if not second_path(ref, root).exists():
            if json.loads((copy / T.PAGES).read_text())[ref] != _digest(ref, root):
                raise ValueError(
                    f"{ref}: its first review has changed since the copy was laid out, so the "
                    f"two may not be two reviews. If a second reviewer wrote to {root} and not "
                    f"to {copy}, put review/{ref}/zones.json back from git")
            rec = zr.issues(ref, copy)
            why = "; ".join(e["detail"] for e in rec["errors"])
            if not why:
                write_atomic(second_path(ref, root), json.dumps({
                    "zones": [{k: z[k] for k in ("label", "y0", "y1")} for z in rec["zones"]],
                    "lines": [[round(v) for v in fixes.box_of(r)] for r in rec["lines"]]},
                    separators=(",", ":")) + "\n")
        out.append({"ref": ref, "state": "being reviewed" if why else "reviewed twice",
                    "why": why})
    if out and not any(r["why"] for r in out):
        top = T.top_of(copy, root)
        shutil.rmtree(top)                          # links and all; nothing they point at
        if workspace_root(root):
            top.parent.rmdir()
    return out


def second(ref: str, root: Path) -> dict | None:
    """What the second review made of the page: its `zones` and `lines`."""
    p = second_path(ref, root)
    if not p.exists():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    return {"zones": doc["zones"], "lines": [
        {"hpos": x0, "vpos": y0, "width": x1 - x0, "height": y1 - y0}
        for x0, y0, x1, y1 in doc["lines"]]}


def differ(ref: str, root: Path, now: dict) -> list[dict]:
    """Where the page as it stands and its second review part (`zones_accept.compare`)."""
    from .zones_accept import compare
    b = second(ref, root)
    if not (b and now.get("zones") and now.get("lines")):
        return []
    asked = zone_questions.on_page(ref, root)       # of the whole book, and once
    return [d for d in compare(now, b) if not (d["what"] == "zone" and any(
        lo <= (d["y0"] + d["y1"]) / 2 <= hi for lo, hi in asked))]


def wrong(ref: str, root: Path) -> bool:
    """Did the editor change what the first review made of the page?"""
    from .zones_accept import compare, standing
    if not zmod.has_zones(ref, root) and not zone_answers.load(ref, root)["zones"] and not any(
            r["by"] == corr.ED for r in fixes.load(ref, root)):
        return False
    first = zr.issues(ref, root, answers=False)
    return not first["errors"] and bool(compare(first, standing(ref, root)))


def measure(root: Path) -> dict:
    """What the random pages say of the rest: how many are drawn and reviewed twice, on how
    many the two reviews `differ`, how many of those are `open`, and how many first reviews
    the editor has changed. The interval is a floor."""
    from .readings import wilson
    from .zones_accept import asked
    pages = drawn(root)
    done = [r for r in pages if second_path(r, root).exists()]
    apart = [r for r in done if differ(r, root, zr.issues(r, root, answers=False))]
    bad = sum(wrong(r, root) for r in done)
    lo, hi = wilson(bad, len(done))
    return {"drawn": len(pages), "reviewed_twice": len(done), "differ": len(apart),
            "open": sum(any(q["ask"] == "read twice" for q in asked(r, root)) for r in apart),
            "wrong": bad,
            "between": f"{100 * lo:.0f}% and {100 * hi:.0f}%" if done else ""}
