"""Leaves read twice, by a reader told nothing of the first.

Three kinds of leaf are sent (`wanted`): one called something other than text, which leaves
the text only on a second reader's word; one with a native word in a caption; and a random
share of the rest of the book (`read_twice` in its manifest). **Only the random ones give the
error rate**, the others being the hard ones, and it stops nothing.

The second reader works in a copy of the book (`lay`), as a page's does (`twice`), in which
nothing anyone has made of the leaves sent is to be found.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from . import figures as F
from . import leaves as L
from . import twice as T
from . import zones as zmod
from .layout import read_twice, workspace_root
from .paths import all_refs, leaf_path, review_dir
from .readings import LLM_FIGS, draw


def taken(root: Path) -> list[str]:
    """Every accepted leaf the editor has not saved."""
    got = {*all_refs(root, LLM_FIGS), *F.none_refs(root, LLM_FIGS)}
    return sorted(r for r in got if not F.saved(r, root) and leaf_path(r, root).exists())


def sampled(ref: str, root: Path) -> bool:
    return draw(ref, "leaves twice", root) < read_twice(root)


def wanted(root: Path, tick=None) -> dict[str, str]:
    """`{ref: why}`: the leaves a second reader sees, read twice already or not."""
    from .parallel import ptrack
    own, text, out = zmod.own_splits(root), zmod.text_ruled(root), {}
    for r in ptrack(taken(root), tick):
        kind = L.unsettled(r, root, own, text)
        if sampled(r, root):
            out[r] = "random"
        elif kind and not (kind == "blank" and L.no_ink(r, root)):
            out[r] = f"called {kind}"
        elif L.native(r, root):
            out[r] = "a native word in a caption"
    return out


def second_path(ref: str, root: Path) -> Path:
    return review_dir(ref, root) / L.SECOND


def copy_of(root: Path) -> Path:
    return T.copy_of(root, "leaves")


def _digest(ref: str, root: Path) -> str:
    return hashlib.sha256(leaf_path(ref, root).read_bytes()).hexdigest()


def lay(refs: list[str], root: Path) -> Path:
    """Lay out the copy for these leaves, and return its root."""
    from . import rulings_db as db
    root, out, copy = Path(root), set(refs), copy_of(root)
    top, ws = T.top_of(copy, root), workspace_root(root)
    if top.exists():
        raise ValueError(f"{top} is laid out already")
    if ws:
        T.link(ws, top, lambda n: n in (root.resolve().name, db.DIR))
    T.link(root, copy, lambda n: n in ("review", "llm", db.DIR))
    T.link(root / "llm", copy / "llm", lambda n: n in ("fig", "zones"))
    T.link(root / "review", copy / "review", lambda n: n in out or n.startswith("_"))
    for r in refs:
        review_dir(r, copy).mkdir(parents=True)
    if db.exists(root):
        db.copy_without(root, copy, out)
    (copy / T.PAGES).write_text(json.dumps({r: _digest(r, root) for r in refs}, indent=1),
                                encoding="utf-8")
    return copy


def laid(root: Path) -> list[str]:
    p = copy_of(root) / T.PAGES
    return sorted(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else []


def take(root: Path) -> list[dict]:
    """Bring each finished second reading home and take the leaf again, which is when one
    called a plate twice leaves the text: `{ref, state, why}`. The copy goes once every leaf
    of it is in."""
    copy, out = copy_of(root), []
    for ref in laid(root):
        why = ""
        if not second_path(ref, root).exists():
            if json.loads((copy / T.PAGES).read_text())[ref] != _digest(ref, root):
                raise ValueError(
                    f"{ref}: its first reading has changed since the copy was laid out, so the "
                    f"two may not be two readings. If a second reader wrote to {root} and not "
                    f"to {copy}, put review/{ref}/leaf.json back from git")
            why = "; ".join(L.issues(ref, copy)["errors"])
            if not why:
                shutil.copyfile(leaf_path(ref, copy), second_path(ref, root))
                if not F.saved(ref, root):
                    L.accept(ref, root, commit=True)
        out.append({"ref": ref, "state": "being read" if why else "read twice", "why": why})
    if out and not any(r["why"] for r in out):
        top = T.top_of(copy, root)
        shutil.rmtree(top)                          # links and all; nothing they point at
        if workspace_root(root):
            top.parent.rmdir()
    return out


def wrong(ref: str, root: Path) -> bool:
    """Did the editor change what the first reader made of the leaf? A box nudged is no
    change; two are one while they share half their area."""
    first = L.issues(ref, root)
    now = zmod.own_splits(root).get(ref)
    now = now if now in zmod.LEAF_KINDS else "text" if now or ref in zmod.text_ruled(root) else ""
    if now and now != first["verdict"]["kind"]:
        return True
    then, left = first["blocks"], L.items(ref, root)
    if F.saved(ref, root) or L.answers(ref, root)["blocks"]:
        if len(then) != len(left):
            return True
        for b in then:
            hit = next((x for x in left if x["label"] == b["label"]
                        and L.same_box(L.xy(x), L.xy(b))), None)
            if hit is None or L.words(hit["lines"]) != L.words(b.get("lines") or []):
                return True
    return False


def measure(root: Path) -> dict:
    """What the random leaves say of the rest: how many were read twice, on how many the two
    readers `differ`, how many of those are `open`, and how many first readings the editor
    has changed. The interval is a floor: a mistake both readers make is not seen."""
    from .readings import wilson
    drawn = [r for r in {*taken(root), *(r for r in F.fig_refs(root) if leaf_path(r, root).exists()),
                         *(r for r in F.none_refs(root) if leaf_path(r, root).exists())}
             if sampled(r, root)]
    done = [r for r in drawn if second_path(r, root).exists()]
    differ = [r for r in done if _differ(r, root)]
    bad = sum(wrong(r, root) for r in done)
    lo, hi = wilson(bad, len(done))
    return {"drawn": len(drawn), "read_twice": len(done), "differ": len(differ),
            "open": sum(bool(L.asked(r, root)) for r in differ), "wrong": bad,
            "between": f"{100 * lo:.0f}% and {100 * hi:.0f}%" if done else ""}


def _differ(ref: str, root: Path) -> bool:
    a, b = L.issues(ref, root), L.issues(ref, root, L.SECOND)
    if a["errors"] or b["errors"]:
        return bool(a["errors"]) != bool(b["errors"])
    said: list = []
    mine = {str(i): dict(x, lines=x.get("lines") or []) for i, x in enumerate(a["blocks"])}
    L.apart(lambda *q, **_: said.append(q), mine, b["blocks"], [])
    return a["verdict"]["kind"] != b["verdict"]["kind"] or bool(said)
