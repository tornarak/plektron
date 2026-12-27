"""A `gt/ocr/` page's reading order is the order of its lines in the file.

`lines.page_lines` reads a `gt/` page in file order and never re-sorts it; only `mz/` is
ordered by geometry (`lines.reading_order`). Order is changed by writing the file:
`restore` sets it when it builds the page, `reading move` moves one line, `reading split` sets a
new line beside its source.

**A line's `index` is its place in that order**, and `index` keys every
`review/PP-NNN/decision.json` and `proposal.json` line and every `covered_by` in
`gt/lines/_ink_exempt.json`. So every act that moves a line must move those keys too,
joined by `@ID` (`rekey`), in the same act: a key left behind silently names another
line. On a page with ground truth the `mz/` read takes the same numbering, by `@ID`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from lxml import etree

from .atomic import tmp_for, write_atomic
from .paths import stem_for
from .refs import norm_ref


def gt_alto(ref: str, root: Path) -> Path:
    return Path(root) / "gt" / "ocr" / f"{stem_for(ref, root)}.xml"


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


def lay_out(tree, recs: list[dict], texts: dict[str, str] | None = None) -> list[str]:
    """Set the tree's lines in `recs`' order, in place, and return the `@ID`s in it.

    A record whose line the tree lacks (a `gt/lines/` correction) becomes a line of
    its own. A line of the tree that no record names is refused, never dropped. `texts`
    sets `CONTENT` by `@ID`; a line it does not name keeps its own.
    """
    block, lines = _block(tree)
    by_id = {tl.get("ID"): tl for tl in lines}
    named = {r["line_id"] for r in recs}
    left = [i for i in by_id if i not in named]
    if left:
        raise ValueError(f"lines {left[:6]} are in the file and not in the order")
    texts = texts or {}
    for tl in lines:
        block.remove(tl)
    for r in recs:
        tl = by_id.get(r["line_id"])
        if tl is None:
            tl = new_line(block, r, texts.get(r["line_id"], r.get("text", "")))
        elif r["line_id"] in texts:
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
        raise ValueError(f"line {gone[0]} is not in the file: it is still a box in "
                         "gt/lines/")
    for i, text in texts.items():
        _set_text(by_id[i], text)


def write_tree(tree, path: Path) -> None:
    """Temp-then-rename, as `restore` writes `gt/ocr/`. No `.prev`: git has the store's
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
    ink = corr.load_ink_exempt(root)
    rows = ink.get(ref, [])
    cov = [r for r in rows if "covered_by" in r]
    if cov:
        lost = [r["covered_by"] for r in cov if move.get(r["covered_by"]) is None]
        if lost:
            raise ValueError(f"{ref}: covered_by {lost} in gt/lines/_ink_exempt.json "
                             "names a line the page no longer holds — a ruling about "
                             "a line, so a human says where it goes")
        n = sum(move[r["covered_by"]] != r["covered_by"] for r in cov)
        if n:
            rep["covered_by"] = n
            ink[ref] = [dict(r, covered_by=move[r["covered_by"]])
                        if "covered_by" in r else r for r in rows]
    if commit:
        for p, out in writes:
            p.with_suffix(".json.prev").write_bytes(p.read_bytes())
            write_atomic(p, out)
        if rep["covered_by"]:
            corr.write_exemptions(corr.lines_dir(root), ink, corr.LINE_EXEMPT_ABOUT)
    return rep


# ------------------------------------------------------------------------- move

SIDES = ("before", "after")


def move_line(ref: str, index: int, side: str, anchor: int, note: str,
              root: Path = Path("."), commit: bool = False) -> dict:
    """Set `gt/ocr/` line `index` straight `side` ("before"/"after") line `anchor`.

    For what no geometry reads, such as a value centred against a brace of three
    alternatives. It is a reading of the page, so a human's act with a required `note`,
    kept on the moved line in `decision.json` beside any note it had. Indices are the
    page's as `ocr lines --store gt` shows them, before the move. Every key moves
    with its line (`rekey`). Report by default; `commit` writes.
    """
    ref = norm_ref(ref)
    if side not in SIDES:
        raise ValueError(f"side is one of {SIDES}, not {side!r}")
    note = (note or "").strip()
    if not note:
        raise ValueError("a move needs a note: it is the record of why the page "
                         "reads the line there")
    path = gt_alto(ref, root)
    if not path.exists():
        raise ValueError(f"{ref}: no gt/ocr/ page — a machine page's order is "
                         "geometry's, and a move is a ruling on a checked one")
    from . import corrections as corr
    if corr.load_lines(ref, root):
        raise ValueError(f"{ref}: gt/lines/ holds corrections not yet laid into the "
                         f"page; `harness reading restore {ref} --store gt --force "
                         "--commit` first, so every line has a place in the file")
    tree = etree.parse(str(path))
    _, lines = _block(tree)
    n = len(lines)
    for name, i in (("line", index), ("anchor", anchor)):
        if not 0 <= i < n:
            raise ValueError(f"{ref}: no {name} {i} — gt/ocr/ holds {n} lines")
    if index == anchor:
        raise ValueError(f"{ref}: a line cannot move {side} itself")
    old = [tl.get("ID") for tl in lines]
    moving, at = lines[index], lines[anchor]
    (at.addprevious if side == "before" else at.addnext)(moving)
    new = [tl.get("ID") for tl in tree.iter("{*}TextLine")]
    rep = {"ref": ref, "line": index, "line_id": old[index], side: anchor,
           "anchor_id": old[anchor], "to": new.index(old[index]),
           "moved": new != old, "note": note, "commit": commit}
    if not commit or new == old:
        return rep
    write_tree(tree, path)
    keys = rekey(ref, root, old, new, commit=True)
    rep["rekeyed"] = keys["decision"] + keys["proposal"] + keys["covered_by"]
    dp = Path(root) / "review" / ref / "decision.json"
    if dp.exists():
        data = json.loads(dp.read_text(encoding="utf-8"))
        line = data.get("lines", {}).get(str(rep["to"]))
        if line is not None:
            line["note"] = "; ".join(x for x in (line.get("note", ""), note) if x)
            # The review server's own format, to the byte: indent 1, no final newline.
            write_atomic(dp, json.dumps(data, ensure_ascii=False, indent=1))
    return rep
