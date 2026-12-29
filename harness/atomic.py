"""How a file lands on disk, in one place.

**Imports nothing from this package**: every store module needs this, and a module with
no package imports can join no import cycle. `test_leaf_modules.py` enforces it.

**A write that replaces a whole file replaces it by rename, and the temp carries the
process and the thread.** The rename is atomic but the write into the temp is not: two that
share one `.tmp` interleave their bytes and one renames the result from under the other. The
editor saving a page while a sweep runs is an ordinary sequence here, and so is a page asking
the server for thirty pictures at once.

Nothing here takes a lock. A rename makes a torn file impossible; two processes that each
read, modify and write a file are still not safe, and the last one wins.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path


def tmp_for(path: Path, suffix: str = ".tmp") -> Path:
    """The temp `path` should be staged through, no other process's or thread's.

    For writers that hand over no string and so cannot use `write_atomic`: `lxml`'s
    `tree.write` takes a filename.
    """
    path = Path(path)
    return path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}{suffix}")


def write_atomic(path: Path, text: str | bytes, encoding: str = "utf-8") -> None:
    """Write `text` to `path` through a temp of its own, then rename. Creates the parent
    directory."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tmp_for(path)
    try:
        tmp.write_bytes(text if isinstance(text, bytes) else text.encode(encoding))
        tmp.replace(path)
    except BaseException:
        # `*.tmp` is gitignored and the stores are walked by glob, so a stray one would go
        # unseen.
        tmp.unlink(missing_ok=True)
        raise
