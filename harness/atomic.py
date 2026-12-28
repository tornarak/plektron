"""How a file lands on disk, in one place.

**Imports nothing from this package**: every store module needs this, and a module with
no package imports can join no import cycle. `test_leaf_modules.py` enforces it.

**A write that replaces a whole file replaces it by rename, and the temp carries the
pid.** The rename is atomic but the write into the temp is not: two processes sharing one
`.tmp` interleave their bytes and one renames the result into place. The editor saving a
page while a sweep runs is an ordinary sequence here.

Nothing here takes a lock. A rename makes a torn file impossible; two processes that each
read, modify and write a file are still not safe, and the last one wins.
"""
from __future__ import annotations

import os
from pathlib import Path


def tmp_for(path: Path, suffix: str = ".tmp") -> Path:
    """The temp `path` should be staged through, carrying this process's pid.

    For writers that hand over no string and so cannot use `write_atomic`: `lxml`'s
    `tree.write` takes a filename.
    """
    path = Path(path)
    return path.with_name(f"{path.name}.{os.getpid()}{suffix}")


def write_atomic(path: Path, text: str | bytes, encoding: str = "utf-8") -> None:
    """Write `text` to `path` through a pid-named temp, then rename. Creates the parent
    directory."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(text if isinstance(text, bytes) else text.encode(encoding))
        tmp.replace(path)
    except BaseException:
        # `*.tmp` is gitignored and the stores are walked by glob, so a stray one would go
        # unseen.
        tmp.unlink(missing_ok=True)
        raise
