"""What is gathered from the whole of a book's text, kept on disk until the text changes:
gathering reads every page, and a command wants one word."""
from __future__ import annotations

import json
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any

from . import provenance
from .atomic import write_atomic
from .look import look


def gathered(root: Path, rel: str, seen: str, step: str, label: str,
             compute: Callable[[], Any], also: str = "") -> Any:
    """What `compute` gives, which JSON must hold, out of `root / rel` where that is still
    good. `seen` is `text.glance`, which settles most calls; where it has moved the file
    still holds if the text it was gathered from does, and the code. `also` stands for
    whatever `compute` reads that no text is built from. Whoever is given it may not change
    it: the process keeps it (`_HERE`)."""
    p = root / rel
    with ONE_AT_A_TIME:        # who asks while it is being gathered waits for it
        had = _HERE.get(p)
        if had is None or had["seen"] != (seen, also):
            had = _HERE[p] = _gathered(p, root, seen, step, label, compute, also, had) | {
                "seen": (seen, also)}
        return had["of"]


#: `{file: what it holds, and the glance and the `also` it was last good for}`, as this
#: process last had it. A server goes by the code it was started with: going by the file, it
#: gathered the whole book again whenever a command of newer code had written it, and the
#: command again after it.
_HERE: dict[Path, dict[str, Any]] = {}

#: One gathering at a time in a process: a screen's many requests ask for the same thing, and
#: one gathering may ask for another. **The rulings database takes its turns by the same lock**
#: (`rulings_db._alone`): a gathering reads rulings and a save gathers names, and with a lock
#: each, two threads could wait for each other for good.
ONE_AT_A_TIME = RLock()


def _gathered(p: Path, root: Path, seen: str, step: str, label: str,
              compute: Callable[[], Any], also: str, had: dict | None) -> dict:
    from .text import _stamp
    rec = had or _read(p)
    code = _code() + also
    if (rec.get("glance"), rec.get("code")) == (seen, code):
        return rec
    if (now := _stamp(root), code) == (rec.get("text"), rec.get("code")):
        if rec is had:
            return rec                  # and the file is as good as it was
    else:
        with look():
            of = compute()
        rec = {"of": had["of"] if had and had["of"] == of else of}
    rec = {"by": provenance.encode(provenance.Producer(
               step=step, label=label, kind="rule", version=provenance.SCHEMA)),
           "glance": seen, "text": now, "code": code, "of": rec["of"]}
    write_atomic(p, json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


@lru_cache(maxsize=1)
def _code() -> str:
    """The modules a text may be built by, as they stand."""
    from .text import _digest
    return _digest(sorted((p.name, (st := p.stat()).st_size, st.st_mtime_ns)
                          for p in Path(__file__).parent.glob("*.py")))
