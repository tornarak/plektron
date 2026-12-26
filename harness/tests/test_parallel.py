"""`pmap`: order, the serial arm, and what happens to an exception."""
from __future__ import annotations

import threading

import pytest

from harness.parallel import (
    MAX_WORKERS,
    cpu_workers,
    pchunks,
    pmap,
    ptrack,
    workers,
)


def test_results_come_back_in_input_order():
    def slow_for_the_first(x):
        # The earliest item finishes last.
        threading.Event().wait(0.02 if x == 0 else 0)
        return x
    assert pmap(slow_for_the_first, range(8), jobs=4) == list(range(8))


def test_it_actually_runs_on_several_threads():
    seen: set[int] = set()
    lock = threading.Lock()

    def note(x):
        threading.Event().wait(0.01)
        with lock:
            seen.add(threading.get_ident())
        return x

    pmap(note, range(8), jobs=4)
    assert len(seen) > 1


def test_jobs_1_builds_no_pool():
    """A pooled run is checked by diffing it against `--jobs 1`, so the serial arm must
    be the calling thread, not a pool of one."""
    main = threading.get_ident()
    assert pmap(lambda _: threading.get_ident(), range(4), jobs=1) == [main] * 4


def test_one_item_needs_no_pool_either():
    main = threading.get_ident()
    assert pmap(lambda _: threading.get_ident(), ["1-048"]) == [main]


def test_an_empty_work_list_is_not_an_error():
    assert pmap(lambda _: 1 / 0, [], jobs=4) == []


@pytest.mark.parametrize("jobs", [1, 4])
def test_a_failure_names_the_item_and_keeps_its_type(jobs):
    """`cli.main` turns a few concrete types into a one-line `ERROR:`; a wrapper would
    get past it."""
    def boom(ref):
        if ref == "1-049":
            raise FileNotFoundError("no raster")
        return ref

    with pytest.raises(FileNotFoundError) as caught:
        pmap(boom, ["1-048", "1-049", "1-050"], jobs=jobs)
    assert "while processing '1-049'" in "; ".join(caught.value.__notes__)


def test_worker_count_honours_affinity_and_the_cap():
    assert workers(3) == 3
    assert 1 <= workers() <= MAX_WORKERS


def test_zero_jobs_is_a_usage_error():
    with pytest.raises(ValueError, match="at least 1"):
        workers(0)


# ------------------------------------------------------ tick, and what it costs
#
# `pmap` uses `submit` + `as_completed`, to report completions, so ordering and which
# failure surfaces are its own to keep.


@pytest.mark.parametrize("jobs", [1, 4])
def test_tick_fires_once_per_item_with_a_running_count(jobs):
    seen = []
    out = pmap(lambda x: x * 2, [1, 2, 3, 4], jobs,
               tick=lambda item, done, total: seen.append((item, done, total)))
    assert out == [2, 4, 6, 8]
    assert len(seen) == 4
    assert [d for _, d, _ in seen] == [1, 2, 3, 4], "count must be monotonic"
    assert {t for _, _, t in seen} == {4}
    assert sorted(i for i, _, _ in seen) == [1, 2, 3, 4], "every item reported"


def test_tick_is_called_on_the_calling_thread():
    """On the workers, rich's Progress would be touched concurrently."""
    here = threading.current_thread()
    threads = []
    pmap(lambda x: x, range(8), 4,
         tick=lambda *_: threads.append(threading.current_thread()))
    assert set(threads) == {here}


def test_results_stay_ordered_when_completion_order_is_reversed():
    import time

    def slow(i):
        time.sleep((8 - i) * 0.01)
        return i

    assert pmap(slow, range(8), 4) == list(range(8))


def test_the_earliest_item_wins_not_the_earliest_failure():
    """Item 5 fails instantly, item 1 slowly, and the report says 1: which page a sweep
    names must not depend on which finished first."""
    import time

    def fn(i):
        if i == 5:
            raise ValueError("fast")
        if i == 1:
            time.sleep(0.15)
            raise ValueError("slow")
        return i

    with pytest.raises(ValueError, match="slow"):
        pmap(fn, range(8), 4)


def test_no_tick_is_the_same_map_it_always_was():
    assert pmap(str, range(20), 4) == pmap(str, range(20), 1) == \
        [str(i) for i in range(20)]


# ---------------------------------------------------------------------- ptrack


def test_ptrack_ticks_after_the_body_not_before():
    """The count is work finished, as `pmap`'s is."""
    order = []
    for x in ptrack("ab", lambda item, done, total: order.append(("tick", item))):
        order.append(("body", x))
    assert order == [("body", "a"), ("tick", "a"),
                     ("body", "b"), ("tick", "b")]


def test_ptrack_without_a_tick_is_just_the_items():
    assert list(ptrack([1, 2, 3])) == [1, 2, 3]


# --- pchunks: the same contract, in processes ---------------------------------
#
# Processes, because `pymupdf`'s page read holds the GIL: threads make `scans extract`
# slower.


def _double(chunk):
    return [x * 2 for x in chunk]


def _boom(chunk):
    if 3 in chunk:
        raise ValueError("chunk with 3")
    return list(chunk)


def test_pchunks_returns_chunks_in_submission_order():
    got = pchunks(_double, [(0, 1), (2, 3), (4, 5)], jobs=3)
    assert got == [[0, 2], [4, 6], [8, 10]]


def test_pchunks_jobs_1_builds_no_pool():
    import os
    got = pchunks(lambda c: os.getpid(), [(1,), (2,)], jobs=1)
    assert got == [os.getpid(), os.getpid()]


@pytest.mark.parametrize("jobs", [1, 3])
def test_pchunks_reports_the_earliest_failing_chunk(jobs):
    """Item order, not completion order, as in `pmap`."""
    with pytest.raises(ValueError, match="chunk with 3"):
        pchunks(_boom, [(1,), (3,), (5,)], jobs=jobs)


@pytest.mark.parametrize("jobs", [1, 3])
def test_pchunks_ticks_once_per_chunk_with_a_running_count(jobs):
    seen = []
    pchunks(_double, [(0,), (1,), (2,)], jobs=jobs,
            tick=lambda c, done, total: seen.append((done, total)))
    assert seen == [(1, 3), (2, 3), (3, 3)] if jobs == 1 else len(seen) == 3


def test_cpu_workers_caps_on_cores_and_on_the_work():
    assert cpu_workers(None, 1) == 1                     # never more than the work
    assert cpu_workers(4, 100) == 4                      # a typed number wins
    assert cpu_workers(None, 10_000) <= MAX_WORKERS


def test_cpu_workers_refuses_zero():
    with pytest.raises(ValueError, match="at least 1"):
        cpu_workers(0, 10)
