"""Something a process keeps only while some run is asking for it."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import Lock


class WhileHeld[T]:
    """`kept` is `made()` from the first run that enters to the last that leaves, else None.

    Counted, and not put back to what each run found: a screen's requests are threads, and of
    two that overlap the first in may be the first out, which would leave it on for good. Every
    thread of the process shares it, since what a run asks may be answered on another."""

    def __init__(self, made: Callable[[], T]):
        self.kept: T | None = None
        self._made, self._runs, self._lock = made, 0, Lock()

    @contextmanager
    def __call__(self) -> Iterator[None]:
        with self._lock:
            self._runs += 1
            if self.kept is None:
                self.kept = self._made()
        try:
            yield
        finally:
            with self._lock:
                self._runs -= 1
                if not self._runs:
                    self.kept = None
