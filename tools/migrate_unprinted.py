#!/usr/bin/env python
"""One-off: a spelling whose note says no book prints it is `auto: unprinted`, and the note
says only the rest. Reports; `--commit` writes.

Until 2027-01-01 such a name stood at `no`, which asks a reader on every line that has it, and
only its note said there is none.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from harness.entities import DISAMBIG, UNPRINTED  # noqa: E402
from harness.entity_file import EntryFile  # noqa: E402

SAYS = re.compile(r"(?:^|[;,] )not printed in the book$")
#: What the marker says already.
SAID = {"the modern name", "the modern spelling", "the modern Russian name"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--commit", action="store_true")
    a = ap.parse_args()
    for p in sorted((REPO / "jesup/edition/entities").glob("*/*.md")):
        if p.parent.name == DISAMBIG:
            continue
        e, n = EntryFile.read(p.read_text("utf-8")), 0
        for r in (r for rows in e.tables.values() for r in rows):
            if r[2] == "no" and SAYS.search(r[3]):
                note = SAYS.sub("", r[3])
                r[2:4] = UNPRINTED, "" if note in SAID else note
                print(f"{e.ident}: {r[0]}" + (f" ({r[3]})" if r[3] else ""))
                n += 1
        if n and a.commit:
            p.write_text(e.text(), "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
