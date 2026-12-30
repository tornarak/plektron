"""Store reads memoised on the file's own contents.

**The key is a digest of the bytes, never an mtime.** The stores are edited underneath a
running server, and a stale entry would look current with nothing to signal it. An
`st_mtime_ns` key does not prevent that: the kernel stamps inodes from a clock of about
1 ms, and on this repo's ext4 190 of 200 immediate rewrites kept an identical
`st_mtime_ns`. A write and a re-read inside one request, which `_guarded` does, falls
inside that window.

A digest costs a read and a hash per call, which is affordable because parsing a TEI page
costs about 22× that.

Nothing here caches a write path, and nothing caches across processes.

**A request that only reads digests each file once** (`harness/look.py`): affordable a
call is not affordable four hundred thousand times a page.

**A static build is the exception.** It is one snapshot by contract, and re-reading per
request was most of its cost. Inside `frozen()` each file is digested once, each stamp
folded once, and each `@listing` globbed once; on exit everything is forgotten.
"""
from __future__ import annotations

import functools
import hashlib
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..look import once

# Entries per reader. Above a whole book's ~730 pages, so a corpus sweep (`search`) does
# not evict its own working set.
MAXSIZE = 1024

# Digest size in bytes. For identity, not integrity: the inputs are this repo's own files.
_DIGEST = 16


#: The snapshot's memo while `frozen()` holds one, else None.
_snapshot: dict | None = None


@contextmanager
def frozen() -> Iterator[None]:
    """Treat the stores as unchanging until the block exits. Re-entrant: an
    inner block joins the outer snapshot rather than starting a second one."""
    from ..text import held
    global _snapshot
    outer = _snapshot is not None
    if not outer:
        _snapshot = {}
    try:
        with held():
            yield
    finally:
        if not outer:
            _snapshot = None


def _memo(key, compute: Callable[[], Any]) -> Any:
    if _snapshot is None:
        return once(key, compute)
    try:
        return _snapshot[key]
    except KeyError:
        out = _snapshot[key] = compute()
        return out


def listing(fn: Callable[..., list]) -> Callable[..., list]:
    """A file-set listing, globbed once per snapshot or look and every call outside one.
    Returns a copy, since callers concatenate onto what they are given."""

    @functools.wraps(fn)
    def wrapper(*args):
        return list(_memo((fn, *args), lambda: fn(*args)))
    return wrapper


def digest(data: bytes) -> bytes:
    return hashlib.blake2b(data, digest_size=_DIGEST).digest()


def file_digest(path: Path) -> bytes | None:
    """One file's digest, or None for a file that is not there."""
    def read() -> bytes | None:
        try:
            return digest(Path(path).read_bytes())
        except OSError:
            return None
    return _memo(("file", str(path)), read)


def stamp(paths: Iterable[Path]) -> bytes:
    """One digest over a file set — the key for a *directory* read.

    Folds in each file's path and contents, so a rename, an edit, a deletion and an added
    file all change it. The paths must arrive in a stable order (sort them), or the same
    directory hashes differently per call.

    A file that vanishes between the glob and the read is folded in as absent, not raised.
    """
    paths = tuple(str(p) for p in paths)

    def fold() -> bytes:
        h = hashlib.blake2b(digest_size=_DIGEST)
        for p in paths:
            h.update(p.encode("utf-8"))
            h.update(file_digest(Path(p)) or b"\0missing")
        return h.digest()
    return _memo(("stamp", paths), fold)


class by_file:  # noqa: N801 — used as a decorator, so it reads as one
    """Memoise a one-file reader on that file's contents.

    A missing file is not cached: absence is ordinary for a derived tree, and a cached
    absence would outlive the build that fixes it.

    A class, so a type checker can see `cache_clear` and `cache_info`.
    """

    def __init__(self, fn: Callable[[Path], Any]) -> None:
        self.fn = fn
        self._cached = lru_cache(maxsize=MAXSIZE)(
            lambda path, _key: fn(Path(path)))
        self.__doc__ = fn.__doc__
        self.__name__ = getattr(fn, "__name__", "by_file")

    def __call__(self, path: Path) -> Any:
        p = Path(path)
        key = file_digest(p)
        if key is None:
            return self.fn(p)
        return self._cached(str(p), key)

    def cache_clear(self) -> None:
        self._cached.cache_clear()

    def cache_info(self):
        return self._cached.cache_info()
