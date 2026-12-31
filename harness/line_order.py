"""The reading order of a page in the text is the order of its lines in the file.

`lines.page_lines` reads a page of `gt/ocr/` or `llm/ocr/` in file order and never re-sorts
it; only `mz/` is ordered by geometry (`lines.reading_order`), and what a person says of
that order is a row over it (`fixes`). In the text, order is changed by writing the file:
`lines move` moves one line, `lines split` sets a new line beside its source, and
`reading answer` sets one boxed since where it is read.

**A line's `index` is its place in that order**, and `index` keys every
`review/PP-NNN/decision.json` and `proposal.json` line and every `covered_by` in
`gt/lines/_ink_exempt.json`. So every act that moves a line must move those keys too,
joined by `@ID` (`rekey`), in the same act: a key left behind silently names another
line. On a page in the text the `mz/` read takes the same numbering, by `@ID`.
"""
from __future__ import annotations

import json
import re
from collections.abc import Collection
from pathlib import Path

from lxml import etree

from .atomic import tmp_for, write_atomic
from .paths import stem_for
from .refs import norm_ref


def gt_alto(ref: str, root: Path) -> Path:
    return Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"


def set_shape(tl, rec: dict) -> None:
    """Give a `TextLine` the record's box, on every element that states it."""
    box = {k.upper(): str(rec[k]) for k in ("hpos", "vpos", "width", "height")}
    for el in (tl, *(s for s in tl.findall("{*}String") if s.get("HPOS") is not None)):
        for k, v in box.items():
            el.set(k, v)
    tl.set("BASELINE", rec["baseline"])
    if (poly := tl.find("{*}Shape/{*}Polygon")) is not None:
        poly.set("POINTS", rec["points"])


def _block(tree):
    lines = list(tree.iter("{*}TextLine"))
    blocks = {tl.getparent() for tl in lines}
    if len(blocks) > 1:
        raise ValueError(f"{len(blocks)} TextBlocks hold lines; a page's order is "
                         "one sequence, so it needs one block (tools/flatten_ocr.py)")
    if blocks:
        return blocks.pop(), lines
    block = tree.getroot().find(".//{*}PrintSpace/{*}TextBlock")
    if block is None:
        raise ValueError("no TextBlock to hold the lines")
    return block, lines


def new_line(block, rec: dict, text: str):
    """A `TextLine` for a record no ALTO holds yet — a correction a human drew,
    the right part of a split — shaped like every other: one `String` whose box
    mirrors the line's, a baseline, a polygon."""
    ns = etree.QName(block).namespace
    tl = etree.Element(f"{{{ns}}}TextLine")
    tl.set("ID", rec["line_id"])
    box = {k.upper(): str(rec[k]) for k in ("hpos", "vpos", "width", "height")}
    for k, v in box.items():
        tl.set(k, v)
    if rec.get("baseline"):
        tl.set("BASELINE", rec["baseline"])
    if rec.get("points"):
        shape = etree.SubElement(tl, f"{{{ns}}}Shape")
        etree.SubElement(shape, f"{{{ns}}}Polygon").set("POINTS", rec["points"])
    s = etree.SubElement(tl, f"{{{ns}}}String")
    for k, v in box.items():
        s.set(k, v)
    s.set("CONTENT", text)
    return tl


def lay_out(tree, recs: list[dict], texts: dict[str, str] | None = None,
            dropped: Collection[str] = ()) -> list[str]:
    """Set the tree's lines in `recs`' order, in place, and return the `@ID`s in it.

    A record whose line the tree lacks (one a fix added) becomes a line of
    its own, and one a fix gave another box takes it. A line of the tree that no record names
    is refused, never dropped, unless a fix took it off the page (`dropped`). `texts`
    sets `CONTENT` by `@ID`; a line it does not name keeps its own.
    """
    block, lines = _block(tree)
    by_id = {tl.get("ID"): tl for tl in lines}
    named = {r["line_id"] for r in recs}
    left = [i for i in by_id if i not in named and i not in dropped]
    if left:
        raise ValueError(f"lines {left[:6]} are in the file and not in the order")
    texts = texts or {}
    for tl in lines:
        block.remove(tl)
    for r in recs:
        tl = by_id.get(r["line_id"])
        if tl is None:
            tl = new_line(block, r, texts.get(r["line_id"], r.get("text", "")))
        else:
            if r.get("fixed"):
                set_shape(tl, r)
            if r["line_id"] in texts:
                _set_text(tl, texts[r["line_id"]])
        block.append(tl)
    return [r["line_id"] for r in recs]


def _set_text(tl, text: str) -> None:
    s = tl.findall("{*}String")
    if len(s) != 1:
        raise ValueError(f"{tl.get('ID')} has {len(s)} String elements, expected exactly 1")
    s[0].set("CONTENT", text)


def lay_text(tree, texts: dict[str, str]) -> None:
    """Set the text of the lines named by `@ID`, in place, and move nothing."""
    by_id = {tl.get("ID"): tl for tl in tree.iter("{*}TextLine")}
    if gone := [i for i in texts if i not in by_id]:
        raise ValueError(f"line {gone[0]} is not in the file")
    for i, text in texts.items():
        _set_text(by_id[i], text)


def write_tree(tree, path: Path) -> None:
    """Temp-then-rename. No `.prev`: git has the store's
    pre-image, and nothing ignores one there."""
    tmp = tmp_for(path)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", standalone=None)
    tmp.replace(path)


# ------------------------------------------------------------------------- keys

_KEY = re.compile(r'^(\s*)"(\d+)"(\s*:)', re.M)


def _rekey_text(text: str, data: dict, move: dict[int, int | None]) -> str | None:
    """`text` with each `lines` key renamed by `move` and nothing else touched, since a
    re-serialised `proposal.json` would be a diff of every line. A key starting a line is
    a key: JSON escapes a newline inside a string. Verified by parsing the result; `None`
    when it cannot be done so (a key mid-line, a dropped key), for the caller to
    re-serialise instead."""
    if any(v is None for v in move.values()):
        return None
    out = _KEY.sub(lambda m: f'{m[1]}"{move.get(int(m[2]), int(m[2]))}"{m[3]}', text)
    try:
        got = json.loads(out)
    except json.JSONDecodeError:
        return None
    want = dict(data, lines={str(move.get(int(k), int(k))): v
                             for k, v in data["lines"].items()})
    if got != want:
        return None
    return out


def _moves(old: list[str | None], new: list[str]) -> dict[int, int | None]:
    """Old index → new index, joined by `@ID`; `None` for a line the page no
    longer holds."""
    at = {i: n for n, i in enumerate(new)}
    return {o: at.get(i) for o, i in enumerate(old) if i is not None}


def rekey(ref: str, root: Path, old: list[str | None], new: list[str],
          commit: bool = False) -> dict:
    """Move every key that names a line by index from `old` (the `@ID` at each old
    index) to `new` (the `@ID`s in their new order). Identity moves write nothing.

    A `decision.json` or `proposal.json` key whose line the page no longer holds is
    **dropped and reported**, never kept, since it would name another line. A key outside
    `old` altogether is refused. So is a `covered_by` whose line has gone: it is a human's
    ruling about a line, and only a human can say where it goes.
    """
    ref = norm_ref(ref)
    move = _moves(old, new)
    rep: dict = {"ref": ref, "decision": 0, "proposal": 0, "covered_by": 0,
                 "dropped": [], "commit": commit}
    writes: list[tuple[Path, str]] = []
    for name in ("decision", "proposal"):
        p = Path(root) / "review" / ref / f"{name}.json"
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        data = json.loads(text)
        keys = [int(k) for k in data.get("lines", {})]
        stray = [k for k in keys if k not in move]
        if stray:
            raise ValueError(f"{ref}: {p.name} keys {stray[:6]} name no line in "
                             f"the order it was keyed in ({len(old)} lines)")
        moved = [k for k in keys if move[k] != k]
        if not moved:
            continue
        rep[name] = len(moved)
        gone = [k for k in keys if move[k] is None]
        rep["dropped"] += [f"{name} {k}" for k in gone]
        out = _rekey_text(text, data, move)
        if out is None:
            lines = {str(move[k]): data["lines"][str(k)]
                     for k in sorted(keys, key=lambda k: (move[k] is None, move[k] or 0))
                     if move[k] is not None}
            out = json.dumps(dict(data, lines=lines), ensure_ascii=False,
                             indent=1 if name == "decision" else 2)
            if text.endswith("\n"):
                out += "\n"
        writes.append((p, out))

    from . import corrections as corr
    from . import fixes
    inks = []
    for store in (fixes.GT_LINES, fixes.LLM_LINES):
        ink = corr.load_exemptions(Path(root) / store)
        rows = ink.get(ref, [])
        if not (cov := [r for r in rows if "covered_by" in r]):
            continue
        lost = [r["covered_by"] for r in cov if move.get(r["covered_by"]) is None]
        if lost:
            raise ValueError(f"{ref}: covered_by {lost} in {store}/_ink_exempt.json "
                             "names a line the page no longer holds — a ruling about "
                             "a line, so a human says where it goes")
        n = sum(move[r["covered_by"]] != r["covered_by"] for r in cov)
        if n:
            rep["covered_by"] += n
            ink[ref] = [dict(r, covered_by=move[r["covered_by"]])
                        if "covered_by" in r else r for r in rows]
            inks.append((Path(root) / store, ink))
    if commit:
        for p, out in writes:
            p.with_suffix(".json.prev").write_bytes(p.read_bytes())
            write_atomic(p, out)
        for store, ink in inks:
            corr.write_exemptions(store, ink, corr.LINE_EXEMPT_ABOUT)
        fixes.reorder(ref, root, new)
    return rep


# ------------------------------------------------------------------------- move

SIDES = ("before", "after")


def move_line(ref: str, index: int, side: str, anchor: int, note: str,
              root: Path = Path("."), commit: bool = False, by: str = "ed") -> dict:
    """Set line `index` straight `side` ("before"/"after") line `anchor`.

    For what no geometry reads, such as a value centred against a brace of three
    alternatives. It is a reading of the page, so it carries a required `note`. Indices are
    the page's as `lines list` shows them, before the move. In the text every key moves
    with its line (`rekey`), and the note goes in `decision.json` beside any note the line
    had; before that it is a row over the machine's order (`fixes`). Report by default;
    `commit` writes.
    """
    from . import corrections as corr
    from . import fixes
    ref = norm_ref(ref)
    if side not in SIDES:
        raise ValueError(f"side is one of {SIDES}, not {side!r}")
    note = (note or "").strip()
    if not note:
        raise ValueError("a move needs a note: it is the record of why the page "
                         "reads the line there")
    if index == anchor:
        raise ValueError(f"{ref}: a line cannot move {side} itself")
    recs = corr._lines(ref, root)
    at = {r["index"]: r for r in recs}
    for name, i in (("line", index), ("anchor", anchor)):
        if i not in at:
            raise ValueError(f"{ref}: no {name} {i} — the page holds {len(recs)} lines")
    corr.may_fix(ref, root, by, at[index])
    in_text = fixes.in_text(ref, root)
    if in_text and any(r["src"] == "corr" for r in recs):
        raise ValueError(f"{ref}: a line added since is not yet laid into the page; answer "
                         f"it first (`harness reading answer {ref} LINE --text …`), so "
                         "every line has a place in the file")
    was = [r["line_id"] for r in recs]
    now = [i for i in was if i != at[index]["line_id"]]
    now.insert(now.index(at[anchor]["line_id"]) + (side == "after"), at[index]["line_id"])
    rep = {"ref": ref, "line": index, "line_id": at[index]["line_id"], side: anchor,
           "anchor_id": at[anchor]["line_id"], "to": now.index(at[index]["line_id"]),
           "moved": now != was, "note": note, "commit": commit}
    if not commit or now == was:
        return rep
    path = corr._page_alto(ref, root)
    if in_text:
        tree = etree.parse(str(path))
        lay_out(tree, [{"line_id": i} for i in now])
        write_tree(tree, path)
        keys = rekey(ref, root, was, now, commit=True)
        rep["rekeyed"] = keys["decision"] + keys["proposal"] + keys["covered_by"]
        corr._note(ref, root, rep["to"], note)
        if path == gt_alto(ref, root):
            return rep
    sx, sy = corr._scale(ref, root)
    row = {"op": "move", "line": [round(v) for v in fixes.box_of(at[index], sx, sy)],
           side: [round(v) for v in fixes.box_of(at[anchor], sx, sy)], "note": note}
    fixes.change(ref, root, by, add=row)
    return rep
