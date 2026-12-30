"""Many pages, built and checked, over the processor's cores.

`generate` builds one page and `validate` checks one; this runs either over a list and
gives back what one process would, in the list's order.

**Processes, forked once the stores are read** (`generate.Stores`): the work holds the GIL,
and each process reading those stores for itself took longer than its share of the pages.
Forked, they have the caller's, the rulings among them, so that agents may write while a
book is built and every page is built from the same ones. **Every page is built before any
is checked**, since a check follows a page's pointers onto the pages beside it.
"""
from __future__ import annotations

import dataclasses
import gc
import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from difflib import SequenceMatcher
from itertools import zip_longest
from multiprocessing import get_context
from pathlib import Path
from typing import NamedTuple

from lxml import etree

from . import generate as gen
from . import rulings_db
from .atomic import write_atomic
from .parallel import cpu_workers, pchunks, ptrack
from .rulings import Consulted
from .validate import Report, validate

#: Fewer pages than this are done in this process: starting another costs more.
APART = 24


class Built(NamedTuple):
    """What building a page did. `why` is set where it could not be built."""
    ref: str
    #: `(line, was, now)` for each line that differs from the page on disk.
    changed: list[tuple[int, str, str]]
    new: bool
    why: str = ""


#: The run's stores, set before its processes are forked and theirs from then on.
_STORES: gen.Stores | None = None


def lines_changed(was: str, now: str) -> list[tuple[int, str, str]]:
    """The lines that differ, side by side: `(line in the new page, was, now)`."""
    a, b = was.splitlines(), now.splitlines()
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            out += [(j1 + n + 1, (x or "").strip(), (y or "").strip())
                    for n, (x, y) in enumerate(zip_longest(a[i1:i2], b[j1:j2]))]
    return out


def _build(root: Path, ref: str, shared: gen.Stores, used: Consulted | None) -> Built:
    path = gen.gen_path(ref, root)
    was = path.read_text(encoding="utf-8") if path.exists() else None
    try:
        rep = gen.generate(ref, root, shared=shared, consulted=used)
    except gen.Unready as e:
        return Built(ref, [], False, str(e))
    if was is None or not rep["written"]:
        return Built(ref, [], was is None)
    return Built(ref, lines_changed(was, path.read_text(encoding="utf-8")), False)


def _check(root: Path, ref: str, shared: gen.Stores, schema: bool, behind: bool) -> Report:
    from .context import expected
    return validate(gen.gen_path(ref, root), expected(ref, root), schema=schema,
                    store=shared.store, shared=shared if behind else None)


def _run(job: tuple) -> tuple[list, Consulted | None]:
    what, root, refs, arg = job
    shared, out = _STORES, []
    used = Consulted() if what == "build" and arg else None
    for ref in refs:
        try:
            out.append(_build(root, ref, shared, used) if what == "build" else
                       _check(root, ref, shared, **arg))
        except etree.XMLSyntaxError as e:
            # lxml's own cannot be handed from one process to another.
            raise ValueError(f"{ref}: a file it is made from is not XML ({e})") from None
        except Exception as e:
            e.add_note(f"while processing {ref!r}")
            raise
    return out, used


def _merge(into: Consulted, more: Consulted) -> None:
    for f in dataclasses.fields(Consulted):
        a, b = getattr(into, f.name), getattr(more, f.name)
        a.extend(b) if isinstance(a, list) else a.update(b)


class Pages:
    """A run over `n` pages, in as many processes as pay for themselves. The caller holds
    the stores still (`text.held`)."""

    def __init__(self, root: Path, n: int, jobs: int | None = None):
        self.root = Path(root)
        self.jobs = cpu_workers(jobs, n) if jobs or n > APART else 1
        self._pool = None

    def __enter__(self) -> Pages:
        global _STORES
        _STORES = gen.stores(self.root)
        if self.jobs > 1:
            _STORES.text.warm()
            # A collector's pass writes to every object it looks at, and each process would
            # copy the stores to do it.
            gc.freeze()
            self._pool = ProcessPoolExecutor(self.jobs, mp_context=get_context("fork"))
        return self

    def __exit__(self, *_) -> None:
        global _STORES
        _STORES = None
        if self._pool:
            self._pool.shutdown(cancel_futures=True)
            gc.unfreeze()

    def build(self, refs: list[str], used: Consulted | None = None,
              tick: Callable | None = None) -> list[Built]:
        """Each page built, and written where it differs. `used` collects the rulings the
        pages reached (`rulings.unreached`)."""
        return self._over("build", refs, used is not None, tick, used)

    def check(self, refs: list[str], schema: bool = False, behind: bool = False,
              tick: Callable | None = None) -> list[Report]:
        """Each page's report. `behind` builds it again to see how old it is, which a page
        just built need not be asked."""
        return self._over("check", refs, {"schema": schema, "behind": behind}, tick)

    def _over(self, what: str, refs: list[str], arg, tick, used=None) -> list:
        # A page at a time here, so the bar moves; a run of them to each process, several
        # times as many runs as processes, so that one slow run is not waited for.
        size = max(1, len(refs) // (self.jobs * 6)) if self._pool else 1
        jobs = [(what, self.root, refs[i:i + size], arg)
                for i in range(0, len(refs), size)]
        done = tick and (lambda job, n, total: tick(job[2][-1], min(n * size, len(refs)),
                                                    len(refs)))
        if self._pool:
            got = pchunks(_run, jobs, tick=done, pool=self._pool)
        else:
            got = [_run(job) for job in ptrack(jobs, done)]
        out = []
        for rows, reached in got:
            out += rows
            if reached is not None:
                _merge(used, reached)
        return out


# --------------------------------------------- the rulings the pages were built from

#: What the rulings were at the last full build. Derived, like the pages beside it.
RECORD = Path("tei") / ".rulings.json"


def _as_ruled(root: Path) -> dict[str, str]:
    """Every table of the book's rulings by a digest of its rows, and the patches."""
    import hashlib
    patches = hashlib.sha256()
    for p in sorted((root / "tei" / "patches").glob("*.xml")):
        patches.update(p.name.encode() + p.read_bytes())
    return {**{t: rulings_db.digest(root, t).hex()[:16] for t in rulings_db.TABLES
               if t not in rulings_db.OFF_THE_PAGE},
            "patch": patches.hexdigest()[:16]}


def remember(root: Path) -> None:
    """After a full build: these are the rulings its pages have."""
    write_atomic(root / RECORD, json.dumps(_as_ruled(root), indent=1) + "\n")


def moved(root: Path) -> list[str] | None:
    """The tables that say something else than at the last full build, or None where there
    is no record of one. Which pages they reach is known only by building them."""
    try:
        then = json.loads((root / RECORD).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    now = _as_ruled(root)
    return sorted(t for t in now.keys() | then.keys() if now.get(t) != then.get(t))
