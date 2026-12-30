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
    from .text import _stamp
    p = root / rel
    with _GATHERING:        # who asks while it is being gathered waits for it
        if (had := _HERE.get(p)) is None or had[0] != (seen, also):
            had = _HERE[p] = (seen, also), _gathered(p, root, seen, step, label, compute,
                                                     also, _stamp)
        return had[1]


#: `{file: ((its glance, its also), what it holds)}`, as this process last had it. A server
#: goes by the code it was started with: going by the file, it gathered the whole book again
#: whenever a command of newer code had written it, and the command again after it.
_HERE: dict[Path, tuple[tuple[str, str], Any]] = {}

#: One gathering at a time in a process: a screen's many requests ask for the same thing, and
#: one gathering may ask for another.
_GATHERING = RLock()


def _gathered(p: Path, root: Path, seen: str, step: str, label: str,
              compute: Callable[[], Any], also: str, _stamp: Callable) -> Any:
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        rec = {}
    code = _code() + also
    if (rec.get("glance"), rec.get("code")) != (seen, code):
        if (now := _stamp(root), code) != (rec.get("text"), rec.get("code")):
            with look():
                rec = {"of": compute()}
        rec = {"by": provenance.encode(provenance.Producer(
                   step=step, label=label, kind="rule", version=provenance.SCHEMA)),
               "glance": seen, "text": now, "code": code, "of": rec["of"]}
        write_atomic(p, json.dumps(rec, ensure_ascii=False) + "\n")
    return rec["of"]


@lru_cache(maxsize=1)
def _code() -> str:
    """The modules a text may be built by, as they stand."""
    from .text import _digest
    return _digest(sorted((p.name, (st := p.stat()).st_size, st.st_mtime_ns)
                          for p in Path(__file__).parent.glob("*.py")))
