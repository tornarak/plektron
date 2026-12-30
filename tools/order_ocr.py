#!/usr/bin/env python3
"""Write each `gt/ocr/` page's reading order into the file, once.

    uv run python tools/order_ocr.py --root jesup/bogoras-chukchee            # report
    uv run python tools/order_ocr.py --root jesup/bogoras-chukchee --commit   # write

`lines.page_lines` used to derive every page's order on every read: row banding by
geometry, then the column rulings (`gt/zones/_columns.json`), then the line moves
(`gt/zones/_order.json`). For a page a human has checked the order is a fact about
the page, and it now lives in the order of its `TextLine`s (`harness/line_order.py`).
This is the one-shot that writes the derived order into the pages written before
that rule, **and it must run under the code that still derives it** — the commit
that brings the rule in is the one after this has run.

Per page, through `line_order`, the same calls `restore` makes:

  * the lines are laid out in the order `page_lines` read them, and each
    `gt/lines/` correction becomes a `TextLine` at its place, its fragment removed;
  * every `decision.json`/`proposal.json` key and `covered_by` moves with its line,
    joined by `@ID`.

WHAT IS CHECKED, AND REFUSES THE PAGE. The page read back in file order must give
the `(@ID, text)` sequence `page_lines` gave, which is what `tei generate` lays out.
After the keys move, each decision's text must equal its line's text in `gt/ocr/`
— the witness that the join is right, since `restore` wrote one from the other.

**The keys' own numbering is not always the file's**: `2-068`'s captions left
`gt/ocr/` for `gt/fig/` (2026-11-02) and its review files were never renumbered,
so they are keyed in `mz/ocr/`'s order. A page whose keys name lines its `gt/ocr/`
lacks is joined through `mz/ocr/`'s `@ID`s instead, and the decision witness above
is what says whether that was right; the captions' keys are dropped.

Idempotent: a page already in order with nothing to fold reports nothing.

HISTORICAL. This has run, 2026-12-23, over both texts' `gt/ocr/`. In *The
Chukchee* it moved 1,574 lines on 365 of 717 pages and folded in 26 corrections,
and the review keys moved with them. 302 of those pages moved only their folio
and running title, which share a row. `2-068` was joined through `mz/`, and 23
decisions were reported stale. In the *Materials* it moved 295 lines on 76 of
451 pages and folded in 9. `tei generate` was unchanged on both texts, except for
the input digest and six line-end-hyphen comments that name a line by its index.
**It cannot run again as written**: `page_lines` no longer derives a `gt/` page's
order, so it would read every page as already in order and report nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path

from lxml import etree

from harness import corrections as corr
from harness import provenance
from harness.line_order import gt_alto, lay_out, rekey, write_tree
from harness.lines import page_lines
from harness.ns import ALTO_NS
from harness.paths import stem_for
from harness.refs import parse_ref, ref_in

#: Below this similarity a decision and its line are not one reading with a mark
#: corrected since, and the page is refused.
STALE_RATIO = 0.9

STEP = "tools/order_ocr.py"
IDENT = "OCR_tools-order-ocr"


def producer() -> provenance.Producer:
    return provenance.Producer(step=STEP, label="order", kind="rule",
                               version="harness line_order 1")


def _keys(path: Path) -> list[int]:
    if not path.exists():
        return []
    return [int(k) for k in json.loads(path.read_text(encoding="utf-8"))["lines"]]


def _ids(path: Path) -> list[str]:
    return [tl.get("ID") for tl in etree.parse(str(path)).iter("{*}TextLine")]


def page(ref: str, root: Path, commit: bool) -> dict:
    alto = gt_alto(ref, root)
    recs = page_lines(alto, root, ref=ref)
    rep = {"ref": ref, "lines": len(recs),
           "moved": sum(r["index"] != i for i, r in enumerate(recs)),
           "folded": sum(r["src"] == "corr" for r in recs),
           "decision": 0, "proposal": 0, "covered_by": 0, "space": "gt",
           "dropped": "", "stale": "", "refused": ""}

    # The numbering the review files were keyed in: the file's, as `page_lines`
    # assigns it, unless they name lines past it.
    old: list[str | None] = [None] * len(recs)
    for r in recs:
        old[r["index"]] = r["line_id"]
    keys = set(_keys(root / "review" / ref / "decision.json")) | set(
        _keys(root / "review" / ref / "proposal.json"))
    if keys and max(keys) >= len(old):
        mz = root / "mz" / "ocr" / f"{stem_for(ref, root)}.xml"
        if not mz.exists():
            rep["refused"] = "keys name lines past gt/ocr/, and there is no mz/ocr/"
            return rep
        old = _ids(mz)
        rep["space"] = "mz"

    tree = etree.parse(str(alto))
    try:
        new = lay_out(tree, recs)
    except ValueError as e:
        rep["refused"] = str(e)
        return rep
    back = [(tl.get("ID"), (tl.find("{*}String").get("CONTENT") or ""))
            for tl in tree.iter("{*}TextLine")]
    if back != [(r["line_id"], r["text"]) for r in recs]:
        rep["refused"] = "the page read back in file order is not the order it was read in"
        return rep

    try:
        k = rekey(ref, root, old, new, commit=False)
    except ValueError as e:
        rep["refused"] = str(e)
        return rep
    rep.update(decision=k["decision"], proposal=k["proposal"],
               covered_by=k["covered_by"], dropped=", ".join(k["dropped"]))

    # The witness: each decision, at its new key, against its line's text.
    dp = root / "review" / ref / "decision.json"
    if dp.exists():
        dec = json.loads(dp.read_text(encoding="utf-8"))["lines"]
        at = {i: n for n, i in enumerate(new)}
        text = {r["line_id"]: r["text"] for r in recs}
        off = [(int(o), v["text"], text[old[int(o)]]) for o, v in dec.items()
               if old[int(o)] in at and v["text"] != text[old[int(o)]]]
        # A decision a later `gt/` correction left behind differs by a mark or
        # two (`cdc3af7b`, `d7aa647a`): the join holds, and the line is reported
        # stale. One that differs by more names some other line.
        wrong = [o for o, a, b in off if SequenceMatcher(None, a, b).ratio() < STALE_RATIO]
        if wrong:
            rep["refused"] = f"decisions {wrong[:6]} differ from their line's text once moved"
            return rep
        rep["stale"] = ", ".join(f"{new.index(old[o])}" for o, _, _ in off)

    if not (rep["moved"] or rep["folded"] or k["decision"] or k["proposal"]
            or k["covered_by"]):
        return rep
    if commit:
        desc = tree.getroot().find(f"{{{ALTO_NS}}}Description")
        desc.append(provenance.alto_processing(producer(), IDENT))
        write_tree(tree, alto)
        rekey(ref, root, old, new, commit=True)
        if rep["folded"]:
            corr.save_lines(ref, [], root, withdraw=True)
    return rep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--commit", action="store_true",
                    help="write the pages and their keys; without it, report only")
    a = ap.parse_args()
    root = a.root
    refs = []
    for p in (root / "gt" / "ocr").glob("*.xml"):
        try:
            refs.append(ref_in(p.stem))
        except ValueError:
            continue
    refs.sort(key=parse_ref)

    rows = [page(ref, root, a.commit) for ref in refs]
    shown = [r for r in rows if r["moved"] or r["folded"] or r["decision"]
             or r["proposal"] or r["refused"] or r["stale"]]
    cols = ["ref", "lines", "moved", "folded", "decision", "proposal",
            "covered_by", "space", "dropped", "stale", "refused"]
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in shown:
        print("| " + " | ".join(str(r[c]) for c in cols) + " |")
    print()
    done = [r for r in shown if not r["refused"] and (
        r["moved"] or r["folded"] or r["decision"] or r["proposal"] or r["covered_by"])]
    print(f"gt/ocr pages: {len(rows)}; {'rewrote' if a.commit else 'to rewrite'}: "
          f"{len(done)}; lines moved: {sum(r['moved'] for r in done)}; "
          f"corrections folded: {sum(r['folded'] for r in done)}; "
          f"decision keys moved: {sum(r['decision'] for r in done)}; "
          f"proposal keys moved: {sum(r['proposal'] for r in done)}; "
          f"covered_by moved: {sum(r['covered_by'] for r in done)}; "
          f"stale decisions: {sum(bool(r['stale']) for r in rows)}; "
          f"refused: {sum(bool(r['refused']) for r in rows)}")
    if not a.commit:
        print("Nothing written. Re-run with --commit to write.")
    return 1 if any(r["refused"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
