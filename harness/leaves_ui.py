"""What `harness leaf edit` shows and saves: every leaf by hand, with no agent before it.

What the editor changes is theirs and nothing else of the leaf is (`leaves.answer`). A leaf
marked **done** is theirs whole (`leaves.save`), "text, no pictures" among the things they
may say. A leaf no agent has read opens on the pictures its PDF sets.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import figures as F
from . import folios
from . import leaves as L
from . import zones as zmod
from . import zones_config as zc
from .paths import leaf_path
from .refs import norm_ref

#: The kinds whose leaf holds no picture as a rule: the kind alone settles one.
BARE = ("blank", "cover", "apparatus")


def standing(refs: list[str], root: Path) -> list[dict]:
    """One row a leaf, for the contact sheet: `{ref, kind, by, called, done}`. A plate, a map
    or a page of text is done when its pictures are settled too. `called` is a kind only one
    reader gives it. Reads no picture and no verdict but an unsettled one's."""
    own, agents, ruled = zmod.own_splits(root), zmod.agents_kinds(root), zmod.text_ruled(root)
    out = []
    for r in refs:
        kind = own.get(r) if own.get(r) in zmod.LEAF_KINDS else agents.get(r) or "text"
        by = "editor" if r in own or r in ruled else "agents" if r in agents else ""
        called = "" if by or not leaf_path(r, root).exists() else L.unsettled(r, root, own, ruled)
        out.append({"ref": r, "kind": kind, "by": by, "called": called,
                    "done": by == "editor" and (kind in BARE or F.saved(r, root)
                                                or zmod.alto_for(r, root).exists())})
    return out


def _placed(ref: str, root: Path) -> list[dict]:
    """The pictures the PDF sets on a leaf nobody has read, in the raster's own pixels."""
    if got := L.machine_boxes(ref, root):
        return got
    entry = F.pdf_images_for(ref, root)
    m, size = entry.get("master") or {}, zmod.raster_size(ref, root)
    if size != (m.get("w"), m.get("h")):
        return []
    return [dict(zip(("x0", "y0", "x1", "y1"), im["rect"], strict=True), label=F.GRAPHIC)
            for im in entry.get("images") or []]


def state(ref: str, root: Path) -> dict:
    """Everything the page needs of one leaf. `mark` is what it was opened on: a save that
    names another is refused."""
    ref, root = norm_ref(ref), Path(root)
    now = standing([ref], root)[0]
    rec = {"errors": [], "verdict": None} if now["done"] or F.saved(ref, root) \
        else L.issues(ref, root)
    saved, read = F.saved(ref, root), rec["verdict"] is not None and not rec["errors"]
    if saved or read:
        figs = L.items(ref, root, None if saved else rec)
    else:
        figs = [b | {"id": "", "lines": [], "turn": None, "by": "pdf"} for b in _placed(ref, root)]
    hint = {F.zone_suffix(k): v for k, v in F.suggest_turns(ref, root).items()} if saved else {}
    figs = [{k: b[k] for k in ("id", "label", "x0", "y0", "x1", "y1", "lines", "turn", "by")}
            | {"turn_hint": hint.get(b["id"]) if b["turn"] is None else None} for b in figs]
    w, h = zmod.raster_size(ref, root)
    exempt = F.load_rule_exempt(root).get(ref, {})
    out = {"ref": ref, "page": {"w": w, "h": h}, **now, "saved": saved, "read": read,
           "wrong": rec["errors"] if leaf_path(ref, root).exists() else [],
           "figs": figs, "asked": L.asked(ref, root), "fig_exempt": exempt}
    known, said = L.numbered(ref, root), folios.recorded(root).get(ref)
    # `known` is a number the page or a printed list has already, which is not this one's to set.
    out["folio"] = {"n": known or (folios.shown(said.n) if said else ""),
                    "printed": not said or said.printed, "known": bool(known)}
    out["mark"] = hashlib.sha256(json.dumps(
        [out[k] for k in ("kind", "by", "saved", "read", "figs", "asked", "fig_exempt", "folio")],
        sort_keys=True).encode()).hexdigest()[:16]
    out["findings"] = findings(ref, root) if saved else []
    return out


def findings(ref: str, root: Path) -> list[dict]:
    """What the figure rules say of a leaf that is done, the excused ones among them."""
    if not F.saved(ref, root):
        return []
    found = F.validate_fig_page(ref, root, zc.load_config(root))
    return [f | {"kind": k} for k in ("errors", "warnings", "exempted") for f in found.get(k, [])]


def save(body: dict, root: Path) -> dict:
    """Take what the page says of a leaf, all or none: `{ref, mark, whole, kind, figs, right,
    dismissed, notes, fig_exempt, folio, sure}`. `figs` are the boxes as they stand now, `right` the
    numbers of those the editor has looked at and left, `dismissed` boxes they say hold
    nothing. With `whole`, the leaf is done and all of it theirs.

    `{ref, done, findings, asked, stale}`, or `{ask}` where it would clear zones and `sure` is not
    given."""
    ref = norm_ref(body["ref"])
    was = state(ref, root)
    if body.get("mark") != was["mark"]:
        raise ValueError(f"{ref} has changed since this page was opened. Nothing was written: "
                         "reload, and do it again")
    kind, whole = body.get("kind") or was["kind"], bool(body.get("whole"))
    figs, exempt = body.get("figs") or [], body.get("fig_exempt")
    if kind not in L.KINDS:
        raise ValueError(f"{kind!r} is no kind of leaf")
    if whole and kind == "blank" and figs:
        raise ValueError(f"{ref}: a blank leaf holds no picture")
    number = body.get("folio") or {}
    renumber = bool(number) and not was["folio"]["known"] and (
        (number["n"].strip(), number["printed"]) != (was["folio"]["n"], was["folio"]["printed"]))
    if renumber:
        L.answer_folio(ref, number["n"].strip(), number["printed"], root)
    new_kind = kind != was["kind"] or (whole and was["by"] != "editor")
    if new_kind and not body.get("sure"):
        if said := L.contradicted([ref], kind, root):
            return {"ask": f"{said}. Call it {kind} all the same?"}
        lost = sum(r["dropped"] for r in L.answer_kind([ref], kind, root))
        if lost:
            return {"ask": f"{ref} has {lost} zones, and a leaf that is not text holds none. "
                           f"Call it {kind} and clear them?"}
    boxed = _changes(ref, was, body, root)
    if whole or was["saved"]:
        for b in figs:
            b["lines"] = [L.typed(s, root) for s in b.get("lines") or [] if s.strip()]
            if b["label"] == F.FIGDESC and not b["lines"]:
                raise ValueError(f"{ref}: caption {b.get('id') or 'just drawn'} has no text")
    elif boxed and not was["read"]:
        raise ValueError(f"{ref}: no agent has read this leaf, so there is nothing for a "
                         "single change to stand in. Done takes the whole of it as yours")
    else:
        for a in boxed:
            L.answer(ref, **a, root=root)               # each may refuse, before any is written
    if new_kind:
        L.answer_kind([ref], kind, root, commit=True)
    stale = ""
    if whole or (was["saved"] and boxed):
        stale = L.save(ref, [{k: b.get(k) for k in ("id", "label", "x0", "y0", "x1", "y1",
                                                    "lines", "turn")} for b in figs], root)
    elif boxed:
        for n, a in enumerate(boxed, 1):
            stale = L.answer(ref, **a, root=root, commit=True,
                             redo=n == len(boxed)).get("read off the old picture", "")
    if renumber:
        L.answer_folio(ref, number["n"].strip(), number["printed"], root, commit=True)
    if exempt is not None and exempt != was["fig_exempt"]:
        F.set_rule_exempt(ref, exempt, root)
    done = standing([ref], root)[0]["done"]
    return {"ref": ref, "done": done, "stale": stale, "findings": findings(ref, root),
            "asked": L.asked(ref, root)}


def _changes(ref: str, was: dict, body: dict, root: Path) -> list[dict]:
    """What of the boxes is not as the page was opened on, as `leaves.answer`'s arguments."""
    old, out = {b["id"]: b for b in was["figs"] if b["id"]}, []
    now = {b["id"]: b for b in body.get("figs") or [] if b.get("id")}
    for i, b in old.items():
        n = now.get(i)
        if n is None:
            out.append({"item": i, "gone": True})
            continue
        lines = [s for s in n.get("lines") or [] if s.strip()]
        arg = {"item": i}
        if L.xy(n) != [round(v) for v in L.xy(b)]:
            arg["box"] = L.xy(n)
        if b["label"] == F.FIGDESC and lines != b["lines"]:
            arg["lines"] = lines
        if n.get("turn") is not None and n["turn"] != b["turn"]:
            arg["turn"] = n["turn"]
        if len(arg) > 1 or i in (body.get("right") or []):
            out.append(arg)
    for b in body.get("figs") or []:
        if not b.get("id"):
            pic = b["label"] == F.GRAPHIC
            out.append({"item": "+picture" if pic else "+caption", "box": L.xy(b)}
                       | ({"turn": b["turn"]} if pic and b.get("turn") is not None else {})
                       | ({} if pic else {"lines": [s for s in b.get("lines") or []
                                                    if s.strip()]}))
    if not was["read"]:                 # the PDF's own boxes, left as they were, are no change
        placed = [L.xy(b) for b in was["figs"]]
        if placed == [a.get("box") for a in out]:
            out = []
    out += [{"item": "+picture" if d["picture"] else "+caption", "box": d["box"], "gone": True}
            for d in body.get("dismissed") or []]
    return out + ([{"item": "notes"}] if body.get("notes") else [])


def after(ref: str, queue: list[str], root: Path) -> dict:
    """Where a leaf stands in its queue: `{prev, next, open, index, total, left}`, `open`
    being the next that is not done, round to the start."""
    i = queue.index(ref) if ref in queue else -1
    left = [r["ref"] for r in standing(queue, root) if not r["done"]]
    later = [r for r in left if queue.index(r) > i and r != ref] if i >= 0 else left
    return {"prev": queue[i - 1] if i > 0 else None,
            "next": queue[i + 1] if 0 <= i < len(queue) - 1 else None,
            "open": (later or [r for r in left if r != ref] or [None])[0],
            "index": i + 1, "total": len(queue), "left": len(left)}
