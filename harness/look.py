"""What one request that only reads has found the stores to hold, asked for once.

Every read of a store first asks whether its files have changed, which means reading them:
one page asked that of the encyclopedia hundreds of times. Within `look()` each such question
is answered once, so a page is built of the stores as it first found them.

**A look is one request's alone**, a context variable, where `web.cache.frozen` and
`text.held` are the whole process's: a save reads back what it wrote. And nothing is kept
across a save (`saving`), so no page is built half of what stood before it.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from typing import Any


class _Look:
    def __init__(self) -> None:
        self.kept: dict[Any, Any] = {}
        self.saves = _saves


_LOOK: ContextVar[_Look | None] = ContextVar("_LOOK", default=None)
_LOCK = Lock()
#: How many saves are being written now, and how many have been.
_saving = _saves = 0


@contextmanager
def look() -> Iterator[None]:
    """One look at the stores, until the block exits. Re-entrant."""
    if _LOOK.get() is not None:
        yield
        return
    token = _LOOK.set(_Look())
    try:
        yield
    finally:
        _LOOK.reset(token)


@contextmanager
def saving() -> Iterator[None]:
    """A store may be written until the block exits: every look open meanwhile asks afresh,
    and forgets what it had."""
    global _saving, _saves
    with _LOCK:
        _saving += 1
    try:
        yield
    finally:
        with _LOCK:
            _saving -= 1
            _saves += 1


def once[T](key: Any, compute: Callable[[], T]) -> T:
    """What `compute` gives, asked for once in this look; outside one, every time. Whoever
    is given it may not change it."""
    look = _LOOK.get()
    if look is None or _saving:
        return compute()
    if look.saves != _saves:
        look.kept, look.saves = {}, _saves
    kept = look.kept
    if key not in kept:
        kept[key] = compute()
    return kept[key]
