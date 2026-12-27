"""What a page's reading actually cost, written by the tool rather than recalled.

**The count must not come from the reader**, whose report is written once the answer is
known and understates the search (`1-043`'s said "roughly 14 targeted zoom calls" over 32
images). A reason typed at the moment of the call holds up, which is what `--reason` is
for.

One line per image-producing call, so `reading calls` can hand the adjudicator the series:
which lines were opened, at what scale, in what order, and, for a zoom, why. Each also
holds what drawing that image again takes: the store the lines came from, `boxes` (one
`[index, x0, y0, x1, y1]` on the raster per crop, as the lines stood at the call), the
layout, and the ids of the glyph-key sets under it (`key`).

**Tracked**, alone of the `review/*/*.jsonl`: the images go once a page is accepted
(`paths.clean`), and `redraw` makes them again from this. Append-only: nothing here may
rewrite a line.
"""
from __future__ import annotations

import json
from pathlib import Path

from .paths import review_dir
from .refs import norm_ref


def calls_path(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "calls.jsonl"


def log_call(ref: str, action: str, root: Path = Path("."),
             reason: str = "", **detail) -> None:
    """Append one call. Silent on any failure: measurement never breaks a pass.

    A `detail` value `json` cannot encode (a `Path`, a `set`, a numpy scalar) is written
    as its `str`. A value of None, `""` or `False` is left out, but **zero is a count and
    is kept**: the filter tests `False` by identity, since `0 == False`.
    """
    try:
        p = calls_path(ref, root)
        p.parent.mkdir(parents=True, exist_ok=True)
        rec = {"action": action,
               **{k: v for k, v in detail.items()
                  if v is not None and v is not False and v != ""}}
        if reason:
            rec["reason"] = reason
        line = json.dumps(rec, ensure_ascii=False, default=str)
        with p.open("a", encoding="utf-8") as fh:
            # An interrupted append leaves a tail with no newline. Without this the next
            # record would join it on one unparseable line, and both would be lost.
            if fh.tell() and not _ends_with_newline(p):
                fh.write("\n")
            fh.write(line + "\n")
    except (OSError, TypeError, ValueError):
        pass


def _ends_with_newline(p: Path) -> bool:
    """Whether the ledger's last byte is a newline. Read, not remembered: another
    process may have appended since this one opened the file."""
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            if not fh.tell():
                return True
            fh.seek(-1, 2)
            return fh.read(1) == b"\n"
    except OSError:
        return True


def read_calls(ref: str, root: Path = Path(".")) -> list[dict]:
    """Every logged call for the page, in order. A line that does not parse is skipped."""
    p = calls_path(ref, root)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def call_summary(ref: str, root: Path = Path(".")) -> dict:
    """The counts an adjudicator reads first: how many images, and how concentrated.

    `repeats` counts each naming of a line already named, the re-aim signature: seven
    crops over seven lines is a careful page, seven over two is a reader that could not
    frame what it wanted.
    """
    calls = read_calls(ref, root)
    seen: set[str] = set()
    repeats = 0
    for c in calls:
        for tok in str(c.get("only", "")).replace(" ", "").split(","):
            line = tok.partition("@")[0]
            if not line:
                continue
            if line in seen:
                repeats += 1
            seen.add(line)
    # `.get`: a line can parse and still lack `action`.
    zooms = [c for c in calls if c.get("action") == "zoom"]
    return {"ref": norm_ref(ref), "calls": len(calls), "zooms": len(zooms),
            "at_4x": sum(1 for c in zooms if c.get("zoom") == 4),
            "lines_opened": len(seen), "repeats": repeats,
            "no_reason": sum(1 for c in zooms if not c.get("reason"))}
