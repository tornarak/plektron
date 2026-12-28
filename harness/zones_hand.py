"""What `zones edit` does beside drawing zones: a page's printed lines put right on the page,
the questions it is asked, and the editor's word on one thing in it.

A line put right here is saved as it is made, by the same functions as `harness lines` and as
the editor's (`fixes`). Saving the page makes the rest of it theirs too (`finish`).
"""
from __future__ import annotations

from pathlib import Path

from . import corrections as corr
from . import fixes, zone_questions, zones_accept
from . import zones as zmod
from . import zones_config as zc
from . import zones_review as zr
from .corrections import ED
from .fixes import box_of
from .lines import alto_for_lines, page_lines
from .paths import verdict_path
from .readings import text_source
from .refs import norm_ref

#: Why a line was set where it is, or its reading order changed, on the page itself.
NOTE = "put right on the page, in zones edit"


def _pending(ref: str, root: Path, shown: str, cfg: dict) -> dict | None:
    """The review on the screen, where its line edits are not in the text yet."""
    if shown != "llm" or fixes.in_text(ref, root):
        return None
    rec = zr.issues(ref, root, cfg)
    known = [fixes.said(r) for r in fixes.load(ref, root)]
    new = [r for r in rec["rows"] if fixes.said(r) not in known]
    omits = [o for o in rec["omits"] if not any(
        all(o[k] == r.get(k) for k in ("x0", "y0", "x1", "y1"))
        for r in corr.load_ink_exempt(root).get(ref, []))]
    return {**rec, "rows": new, "omits": omits} if new or omits else None


def line_state(ref: str, root: Path = Path("."), shown: str = "",
               cfg: dict | None = None) -> dict:
    """The page's lines as the screen draws them: `rows` numbered as every command numbers
    them, `unlined` the print in no line, `omits` the ink ruled no type, `key` what the
    numbers mean, and `locked`, why none may be changed here."""
    ref, cfg = norm_ref(ref), cfg or zc.load_config(root)
    rec = _pending(ref, root, shown, cfg)
    if rec:
        recs = rec["lines"]
    else:
        text = text_source(ref, root)[0]
        path = text if text.exists() else alto_for_lines(ref, root, zr.OCR_STORE)
        recs = page_lines(path, root, ref=ref) if path.exists() else []
    recs = [r for r in recs if box_of(r)]
    zones = rec["zones"] if rec else _zones(ref, root, shown)
    return {
        "rows": [{"i": r["index"], "by": r.get("fixed") or "",
                  **dict(zip(("x0", "y0", "x1", "y1"), map(round, box_of(r)), strict=True))}
                 for r in recs],
        "unlined": zr.unlined(ref, zones, recs, root, rec["omits"] if rec else ())
        if zones and recs else [],
        "omits": [{k: o.get(k) for k in ("x0", "y0", "x1", "y1", "note", "by")}
                  for o in corr.page_rulings(ref, root) if "x0" in o
                  and not ({"covered_by", "untranscribed"} & set(o))],
        "key": zr.lines_digest(recs),
        "locked": "this review's own line changes are not in yet: `harness zones accept "
                  f"{ref} --commit --by model:NAME` first, or save the page to make them yours"
        if rec else "",
    }


def _zones(ref: str, root: Path, shown: str) -> list[dict]:
    if zmod.has_zones(ref, root):
        return zmod.read_zones(ref, root)
    if shown == "llm":
        return zones_accept.standing(ref, root)["zones"] or []
    return zmod.read_zones(ref, root, store=zmod.MZDIR) if zmod.has_zones(
        ref, root, zmod.MZDIR) else []


def bare_near(ref: str, box: tuple, at: int, root: Path) -> int:
    """The x nearest `at` where the line in `box` may be cut, else `at` itself."""
    from .layout import px
    from .lines import ink_mask
    from .paths import scan_for
    x0, y0, x1, y1 = box
    clear = px(root, corr.SPLIT_CLEAR_PX)
    inked = ink_mask(scan_for(ref, root))[max(0, y0):y1].any(axis=0)
    bare = [x for x in range(x0 + clear + 1, x1 - clear)
            if not inked[x - clear:x + clear + 1].any()]
    return min(bare, key=lambda x: abs(x - at)) if bare else at


def line_edit(ref: str, body: dict, root: Path = Path("."), cfg: dict | None = None) -> dict:
    """One line put right, and the page's lines after it. `body` is `{op, key, shown, …}`:
    `add` a box; `box`, give `line` that box; `split` `line` at `at`; `move` `lines`, as they
    stand, `side` `anchor`; `omit` a box, or `drop`
    `line`, with a `note`; `back`, take back the fix or the ruling at a point."""
    ref, cfg = norm_ref(ref), cfg or zc.load_config(root)
    shown = body.get("shown", "")
    now = line_state(ref, root, shown, cfg)
    if now["locked"]:
        raise ValueError(now["locked"])
    if body.get("key") != now["key"]:
        raise ValueError("the page's lines have changed since it was opened: reload it")
    op, said = body["op"], ""
    box = {k: int(body[k]) for k in ("x0", "y0", "x1", "y1")} if "x0" in body else {}
    if op == "add":
        try:
            corr.add_line(ref, box, root, commit=True)
        except ValueError as e:
            if "lies in no zone" in str(e):
                raise ValueError("no zone of the page holds it yet: draw the zone, and save it "
                                 "or make it yours, then the line") from None
            raise
        said = "line added"
    elif op == "split":
        if fixes.in_text(ref, root):
            raise ValueError(f"{ref} is read, and its words are divided with the line: "
                             f"`harness lines split {ref} {body['line']} --at {body['at']} "
                             "--before WORD --by ed`")
        row = next(r for r in now["rows"] if r["i"] == body["line"])
        at = bare_near(ref, (row["x0"], row["y0"], row["x1"], row["y1"]), int(body["at"]), root)
        corr.split_line(ref, body["line"], at, root=root, commit=True)
        said = f"line {body['line']} split at x {at}"
    elif op == "box":
        corr.box_line(ref, body["line"], box, NOTE, root, commit=True)
        said = f"line {body['line']} has that box"
    elif op == "move":
        said = _move(ref, body["lines"], body["side"], body["anchor"], root)
    elif op == "omit":
        corr.omit_ink(ref, box, "ink", body.get("note", ""), root, commit=True)
        said = "ruled no type"
    elif op == "drop":
        said = _drop(ref, body["line"], body.get("note", ""), root, now)
    elif op == "back":
        said = _take_back(ref, int(body["x"]), int(body["y"]), root, now)
    else:
        raise ValueError(f"no such line edit: {op!r}")
    return {**line_state(ref, root, shown, cfg), "said": said}


def _move(ref: str, which: list[int], side: str, anchor: int, root: Path) -> str:
    """Several keep the order they are in: each is set after the one before it."""
    from .line_order import move_line
    ids = {r["index"]: r["line_id"] for r in corr._lines(ref, root)}
    if anchor in which or not set(which) | {anchor} <= set(ids):
        raise ValueError("point at a line that is not one of those selected")
    to, moved, where = ids[anchor], False, side
    for i in sorted(which):
        at = {r["line_id"]: r["index"] for r in corr._lines(ref, root)}
        moved |= move_line(ref, at[ids[i]], side, at[to], NOTE, root, commit=True)["moved"]
        to, side = ids[i], "after"
    many = f"{len(which)} lines are" if len(which) > 1 else f"line {which[0]} is"
    return f"{many} read {where} {anchor}" if moved else "read there already"


def _drop(ref: str, index: int, note: str, root: Path, now: dict) -> str:
    """The number goes, and what ink only it held is no type. A page that is read keeps the
    line, which its text has, and only the ink is ruled on."""
    from .lines import ink_mask
    from .paths import scan_for
    if not note.strip():
        raise ValueError("say why it is no printed line")
    at = {r["i"]: {k: r[k] for k in ("x0", "y0", "x1", "y1")} for r in now["rows"]}
    box, read = at.pop(index), fixes.in_text(ref, root)
    if read or corr.holds_alone(ink_mask(scan_for(ref, root)), tuple(box.values()),
                                [tuple(b.values()) for b in at.values()]):
        corr.omit_ink(ref, box, "ink", note, root, commit=True)
    if read:
        return "ruled no type"
    fixes.change(ref, root, ED, add={"op": "drop", "line": list(box.values()), "note": note})
    return f"line {index} is no printed line"


def _take_back(ref: str, x: int, y: int, root: Path, now: dict) -> str:
    def on(r) -> bool:
        return r["x0"] <= x <= r["x1"] and r["y0"] <= y <= r["y1"]
    if hit := next((o for o in now["omits"] if on(o)), None):
        corr.omit_ink(ref, {k: hit[k] for k in ("x0", "y0", "x1", "y1")}, "ink", "", root,
                      commit=True, withdraw=True)
        return "that ink is type again"
    row = next((r for r in now["rows"] if on(r)), None)
    gone = [] if fixes.in_text(ref, root) else [
        r for r, _ in fixes.hits(ref, root) if r["op"] == "drop"
        and on(dict(zip(("x0", "y0", "x1", "y1"), r["line"], strict=True)))]
    if row is None and gone:
        fixes.change(ref, root, gone[-1]["by"], drop=gone[-1])
        return "that line is back"
    if row is None:
        raise ValueError("no line and no ruling there")
    if fixes.in_text(ref, root):
        raise ValueError(f"{ref} is read, with its fixes in it: put the line right again instead")
    ident = next(r["line_id"] for r in corr._lines(ref, root) if r["index"] == row["i"])
    last = [r for r, i in fixes.hits(ref, root) if ident in (i, r.get("id"))]
    if not last and gone:
        last = gone
    if not last:
        raise ValueError(f"line {row['i']} is the machine's own: `i` rules it no type")
    fixes.change(ref, root, last[-1]["by"], drop=last[-1])
    return f"line {row['i']}: its last fix taken back"


# ---------------------------------------------------------------- the questions, and answers

def asks(ref: str, root: Path = Path("."), cfg: dict | None = None) -> dict:
    """What the page is asked (`zones_accept.asked`), and the open questions about the whole
    book that came up on it, each with its places here."""
    ref, cfg = norm_ref(ref), cfg or zc.load_config(root)
    if not verdict_path(ref, root).exists():      # nobody has been over it, so nobody asks
        return {"page": [], "book": []}
    v = zr.legible(ref, root)
    book = []
    if zone_questions.entries(v):
        lines = zr.baseline(ref, root, v.get("reviewed"))["lines"]
        zones = zones_accept.standing(ref, root, cfg)["zones"] or []
        spans = zone_questions.spans(v, zones, lines, root)
        have = zone_questions.book(root)
        for name in sorted({s["name"] for s in spans}):
            q = have.get(name)
            if q and not q["answer"]:
                book.append({"name": name, "ask": q["ask"],
                             "pages": len({r for r, _ in q["places"]}),
                             "at": [[s["y0"], s["y1"]] for s in spans if s["name"] == name]})
    return {"page": zones_accept.asked(ref, root, cfg), "book": book}


def answer(ref: str, body: dict, root: Path = Path(".")) -> dict:
    """The editor's word on some of the page, `{zones: [{label, y0, y1}], line, notes}`, the
    rest left an agent's."""
    ref = norm_ref(ref)
    if zmod.has_zones(ref, root):
        raise ValueError(f"{ref} is yours whole already: save it")
    for z in body.get("zones") or ():
        zones_accept.answer(ref, root, zone=0, label=z["label"], y0=round(z["y0"]),
                            y1=round(z["y1"]), commit=True)
    if body.get("line") is not None:
        zones_accept.answer(ref, root, line=int(body["line"]), commit=True)
    if body.get("notes"):
        zones_accept.answer(ref, root, notes=True, commit=True)
    return {"asks": asks(ref, root)}


def settle(body: dict, root: Path = Path(".")) -> dict:
    """`zones settle` off the page: `label` `""` is "part of the zone above it"."""
    return zone_questions.settle(body["name"], root, body.get("label") or None,
                                 not body.get("label"), body.get("rule", ""),
                                 bool(body.get("commit")))


def finish(ref: str, root: Path, shown: str, cfg: dict) -> dict | None:
    """What an agent did to the page's lines, to be made the editor's as the page is saved
    (`take`): read before the save, since it is judged on the zones the save replaces."""
    if fixes.in_text(ref, root):
        return None
    new = _pending(ref, root, shown, cfg) or {"rows": [], "omits": []}
    rows = [r for r in fixes.load(ref, root) if r["by"] != ED] + new["rows"]
    omits = corr._ink_of(root, "model").get(ref, []) + new["omits"]
    return {"rows": rows, "omits": omits} if rows or omits else None


def take(ref: str, root: Path, theirs: dict | None) -> None:
    if not theirs:
        return
    if theirs["rows"]:
        held = fixes.being_read(ref, root)
        if held:
            fixes.freeze(ref, root)
        own = [r for r in fixes.load(ref, root) if r["by"] == ED]
        said = [fixes.said(r) for r in own]
        fixes.write(ref, own + [{**r, "by": ED} for r in theirs["rows"]
                                if fixes.said(r) not in said], root, ED)
        fixes.write(ref, [], root, "model")
        if held:
            fixes._extend(ref, root)
    if theirs["omits"]:
        own = corr._ink_of(root, ED).get(ref, [])
        corr._set_ink(ref, own + [{k: v for k, v in o.items() if k != "by"}
                                  for o in theirs["omits"]], root, ED)
        corr._set_ink(ref, [], root, "model")


def to_do(root: Path, tick=None) -> tuple[list[str], str]:
    """The pages to open on where none is named: those something is asked about, else those
    nobody has finished; and which it is."""
    from .parallel import pmap
    from .paths import all_scans
    cfg = zc.load_config(root)
    refs = zones_accept.candidates(root)
    open_ = {r for q in zone_questions.book(root).values() if not q["answer"]
             for r, _ in q["places"]}
    asked = pmap(lambda r: r in open_ or bool(zones_accept.asked(r, root, cfg)), refs, None, tick)
    if some := [r for r, a in zip(refs, asked, strict=True) if a]:
        return some, "open questions"
    splits = zmod.own_splits(root)
    return [r for r in all_scans(root) if not zmod.keyed(r, root, splits)], "pages left to do"
