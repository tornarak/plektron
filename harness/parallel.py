"""One parallel map, for the sweeps whose per-page work is a raster decode.

**Threads, not processes, for a raster sweep.** Its cost is PNG inflate, and zlib, PIL
and numpy release the GIL for the duration; a process pool would charge an interpreter
and its imports per worker, on machines where memory is the binding constraint. Work that
holds the GIL needs processes: `pchunks`, below.

**Ordered results.** Callers build tables in ref or scan order, so results must not come
back in finishing order: the report would change from run to run.

**`jobs=1` builds no pool at all.** It is the control arm: running both and diffing is how
a sweep shows that parallelism changed nothing but wall clock, and a serial path through
an executor would test the executor against itself.

Not a work queue, a scheduler or a progress bar, and not to be grown into one. `pmap`'s
`tick` only reports completions to a callable the caller supplies.

**A page has to be doing something that *releases* the GIL before a thread pool can
help.** Benched, serial against pooled:

  views build w-figs-blotted         114.4s -> 15.2s   PNG decode + paint + encode
  zones check --all --ink  100.5s -> 25.7s   PNG decode, then measuring
  zones paragraphs --all    87.9s -> 21.8s   PNG decode, then measuring
  corpus normalize          0.30s -> 0.31s   **slower**: pure-Python scanning
  832 x read_zones         0.098s -> 0.096s  noise: 0.12 ms of lxml per page

lxml does drop the GIL, but a page parses in less time than it takes to hand it to
another thread. So the verbs whose page cost is milliseconds carry no `--jobs`.

**Profile before reaching for a pool.** `corpus normalize` was 57% one dict lookup per
character, and `zones check --ink` re-read all three split lists twice a page, which also
capped the pool's speedup there. cProfile's per-call overhead distorts call-heavy code (it
put `load_splits` at 19% where the stopwatch said ~3%), so confirm its finding by the
clock.
"""
from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from concurrent.futures import Executor, ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from pathlib import Path

# The default cap. Past roughly this many threads the GIL-bound part of a page (parsing
# its ALTO, walking its zones) queues, so the speedup flattens while the memory does not:
# each worker holds a decoded ~11 M-pixel boolean mask.
MAX_WORKERS = 8


def workers(jobs: int | None = None) -> int:
    """How many threads a sweep will actually use.

    `os.process_cpu_count()`, not `os.cpu_count()`: it honours CPU affinity, so a run
    confined to two cores on a shared machine asks for two threads.
    """
    if jobs is not None:
        if jobs < 1:
            raise ValueError(f"--jobs must be at least 1, got {jobs}")
        return jobs
    return max(1, min(os.process_cpu_count() or 1, MAX_WORKERS))


def pmap(fn: Callable, items: Iterable, jobs: int | None = None,
         tick: Callable | None = None) -> list:
    """`[fn(x) for x in items]`, concurrently, in order.

    Raises whatever `fn` raised, with the item that raised it added as a note. The type
    must be preserved: `cli.main` catches four concrete types to turn them into a one-line
    `ERROR:`, and a wrapper would get past it.

    **`tick(item, done, total)` is called once per completion, from the calling thread**,
    so a caller can draw a progress bar without touching it from N workers. It is given
    the total because the sweeps compute their own work-list, which the caller would
    otherwise have to derive again.

    `as_completed` yields by completion, so two things are restored here: results land by
    submission index, and exceptions are collected and the earliest *item*'s re-raised, so
    the page named does not depend on which worker finished first. A failure does not stop
    the sweep; it runs out.
    """
    items = list(items)
    n = workers(jobs)
    total = len(items)
    if n == 1 or total < 2:
        out = []
        for done, x in enumerate(items, 1):
            out.append(_call(fn, x))
            if tick:
                tick(x, done, total)
        return out

    results: list = [None] * total
    errors: dict[int, BaseException] = {}
    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = {pool.submit(_call, fn, x): i for i, x in enumerate(items)}
        for done, fut in enumerate(as_completed(futures), 1):
            i = futures[fut]
            try:
                results[i] = fut.result()
            except BaseException as exc:      # noqa: BLE001 — re-raised below
                errors[i] = exc
            if tick:
                tick(items[i], done, total)
    if errors:
        raise errors[min(errors)]
    return results


def ptrack(items: Iterable, tick: Callable | None = None):
    """`items`, reporting each one to `tick` as the loop body finishes it.

    The serial counterpart of `pmap`'s `tick`, for loops that are slow without being
    poolable. It ticks **after** the body, so the count is work finished, as `pmap`'s is.
    """
    items = list(items)
    for i, x in enumerate(items, 1):
        yield x
        if tick:
            tick(x, i, len(items))


def failed(ref: str, e: Exception) -> dict:
    """A sweep's row for a page it could not do. The type is said because what an image
    library raises often has an empty message."""
    return {"ref": ref, "why": f"{type(e).__name__}: {e}"}


def _call(fn: Callable, item):
    try:
        return fn(item)
    except Exception as exc:
        # Otherwise a failure does not say which page of the sweep it was.
        exc.add_note(f"while processing {item!r}")
        raise


# ------------------------------------------------- the CPU-worker machinery
#
# Processes, for work that is CPU-bound and *holds the GIL*, where threads lose outright:
# `pymupdf`'s page read over 120 pages is 20.6 s serial, 25.0 with 8 threads, 2.9 with 8
# processes (`docs/decisions.md`, "A pool rule that was measured on the wrong axis").
#
# **Chunked, because the per-item cost is small and the hand-off is not.** A task is a
# contiguous run of items, so a worker opens its handle (a PDF, a store) once. Make several
# times as many chunks as workers, so one straggler does not own the tail and the progress
# bar keeps moving.


def cpu_workers(jobs: int | None, n_items: int) -> int:
    """How many processes a CPU-bound sweep will use.

    Capped by cores and `MAX_WORKERS`. A `jobs` a human typed wins outright.
    """
    if jobs is not None:
        if jobs < 1:
            raise ValueError(f"--jobs must be at least 1, got {jobs}")
        return max(1, min(jobs, n_items))
    return max(1, min(os.process_cpu_count() or 1, MAX_WORKERS, n_items))


def pchunks(fn: Callable, chunks: list, jobs: int | None = None,
            tick: Callable | None = None, pool: Executor | None = None) -> list:
    """`[fn(c) for c in chunks]`, in **processes**, in order.

    `pmap`'s contract with a process pool underneath, `tick` taking the chunk.

    `fn` and every chunk must be picklable: pass plain tuples of paths and integers and let
    the worker open its own handle, never a closure over an open `Document`. `pool` is for
    a caller whose processes hold something worth keeping from one call to the next.
    """
    chunks = list(chunks)
    n = cpu_workers(jobs, len(chunks))
    total = len(chunks)
    if pool is None and (n == 1 or total < 2):
        out = []
        for done, c in enumerate(chunks, 1):
            out.append(_call(fn, c))
            if tick:
                tick(c, done, total)
        return out

    from concurrent.futures import ProcessPoolExecutor

    results: list = [None] * total
    errors: dict[int, BaseException] = {}
    with nullcontext(pool) if pool else ProcessPoolExecutor(max_workers=n) as pool:
        futures = {pool.submit(fn, c): i for i, c in enumerate(chunks)}
        for done, fut in enumerate(as_completed(futures), 1):
            i = futures[fut]
            try:
                results[i] = fut.result()
            except BaseException as exc:      # noqa: BLE001 — re-raised below
                errors[i] = exc
            if tick:
                tick(chunks[i], done, total)
    if errors:
        raise errors[min(errors)]
    return results


# ----------------------------------------------------- the GPU-worker machinery
#
# Processes too: a neural sweep here is a brief forward pass and then a long stretch of
# single-core Python (scipy, shapely, kraken's tracing), only partly GIL-free. `ocr
# predict` over 8 pages: 14.16 s/page serial, 7.89 with 4 threads, 5.14 with 4 processes.
#
# Here rather than in `recognize` because `zones` needs it too and **`zones` cannot import
# `recognize`**, which imports it. `recognize` binds its own names to these, which its
# tests monkeypatch.

# What one worker costs on the card, measured: ~1.6 GB, nearly all of it CUDA context
# rather than weights. Divides the *free* VRAM at run time, since how many workers fit is a
# property of the card.
VRAM_PER_WORKER = 1.6 * 1024 ** 3


def gpu_workers(jobs: int | None, n_items: int) -> int:
    """How many processes a model sweep will use.

    Capped by free VRAM as well as cores, and at four by default: past that the pages queue
    behind one another on the card. A `jobs` a human typed wins outright, including one
    that will not fit.
    """
    if jobs is not None:
        if jobs < 1:
            raise ValueError(f"--jobs must be at least 1, got {jobs}")
        return min(jobs, n_items)
    n = max(1, min(os.process_cpu_count() or 1, 4))
    try:
        import torch
        if torch.cuda.is_available():
            free, _total = torch.cuda.mem_get_info()
            n = max(1, min(n, int(free / VRAM_PER_WORKER)))
    except Exception:
        pass
    return max(1, min(n, n_items))


def capture_stderr(log_dir) -> None:
    """Point this process's fd 2 at a file of its own, and never at the terminal.

    **A worker must not be able to write where the parent is drawing a progress bar.**
    Filtering a known warning by message cannot promise that; this closes the channel.

    `dup2` and not `sys.stderr =`: rebinding the Python object leaves fd 2 pointing at the
    terminal, and scipy, shapely and torch all write from C.

    Nothing is silenced: `worker_output` reports what the files hold.
    """
    fd = os.open(Path(log_dir) / f"worker-{os.getpid()}.log",
                 os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    os.dup2(fd, 2)
    os.close(fd)


def worker_output(log_dir) -> dict:
    """What the workers wrote to their captured stderr, and where it is.

    Call it after the pool closes: this text must not reach the terminal while the bar is
    live. Empty files are removed, and the directory with them if nothing is left, so a
    path in the report always exists.
    """
    log_dir = Path(log_dir)
    files = sorted(log_dir.glob("worker-*.log")) if log_dir.exists() else []
    kept, lines = [], 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        if text.strip():
            kept.append(f)
            lines += len(text.strip().splitlines())
        else:
            f.unlink()
    if not kept:
        if log_dir.exists():
            log_dir.rmdir()
        return {"stderr_lines": 0, "stderr_log": ""}
    return {"stderr_lines": lines, "stderr_log": str(log_dir)}
