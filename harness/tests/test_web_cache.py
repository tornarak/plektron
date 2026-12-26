"""The store cache: a stale entry must be unreturnable, not merely unlikely.

`st_mtime_ns` cannot be the key. Inode timestamps come from a coarse clock of about
1 ms, so most immediate rewrites leave it identical.
"""
from __future__ import annotations

import os

from harness.web import cache


def test_a_second_read_of_an_unchanged_file_is_not_a_second_parse(tmp_path):
    calls = []

    @cache.by_file
    def read(p):
        calls.append(p)
        return p.read_text()

    f = tmp_path / "a.md"
    f.write_text("one")
    assert read(f) == "one"
    assert read(f) == "one"
    assert len(calls) == 1


def test_an_edit_under_a_running_server_is_picked_up(tmp_path):
    @cache.by_file
    def read(p):
        return p.read_text()

    f = tmp_path / "a.md"
    f.write_text("one")
    assert read(f) == "one"
    f.write_text("two")
    assert read(f) == "two"


def test_a_rewrite_inside_one_clock_tick_is_seen(tmp_path):
    """`_guarded` writes the entity store and re-checks it inside one request."""

    @cache.by_file
    def read(p):
        return p.read_text()

    f = tmp_path / "a.md"
    f.write_text("one")
    assert read(f) == "one"
    before = f.stat().st_mtime_ns
    f.write_text("two")
    # Force the collision rather than hoping for it.
    os.utime(f, ns=(before, before))
    assert f.stat().st_mtime_ns == before
    assert read(f) == "two"


def test_a_same_length_edit_is_seen(tmp_path):
    """A key of `(mtime, size)` would miss it."""

    @cache.by_file
    def read(p):
        return p.read_text()

    f = tmp_path / "a.md"
    f.write_text("aaa")
    assert read(f) == "aaa"
    before = f.stat().st_mtime_ns
    f.write_text("bbb")
    os.utime(f, ns=(before, before))
    assert read(f) == "bbb"


def test_a_missing_file_is_not_cached(tmp_path):
    """`scans/` is absent in a fresh clone; a cached absence would outlive the build
    that makes it."""
    seen = []

    @cache.by_file
    def read(p):
        seen.append(p)
        return p.read_text() if p.exists() else None

    f = tmp_path / "later.png"
    assert read(f) is None
    assert read(f) is None
    assert len(seen) == 2, "the absence was cached"
    f.write_text("here")
    assert read(f) == "here"


def test_two_files_do_not_share_an_entry(tmp_path):
    """The path is part of the key as well as the contents."""
    calls = []

    @cache.by_file
    def read(p):
        calls.append(p.name)
        return p.name

    for name in ("a.md", "b.md"):
        (tmp_path / name).write_text("same bytes")
    assert read(tmp_path / "a.md") == "a.md"
    assert read(tmp_path / "b.md") == "b.md"
    assert calls == ["a.md", "b.md"]


def test_the_stamp_notices_a_deletion(tmp_path):
    for name in "abc":
        (tmp_path / f"{name}.md").write_text(name)
    before = cache.stamp(sorted(tmp_path.glob("*.md")))
    (tmp_path / "c.md").unlink()
    assert cache.stamp(sorted(tmp_path.glob("*.md"))) != before


def test_the_stamp_notices_a_rename(tmp_path):
    """An entity's slug is its filename, so a rename is a different store."""
    (tmp_path / "a.md").write_text("body")
    before = cache.stamp(sorted(tmp_path.glob("*.md")))
    (tmp_path / "a.md").rename(tmp_path / "b.md")
    assert cache.stamp(sorted(tmp_path.glob("*.md"))) != before


def test_the_stamp_is_stable_across_calls(tmp_path):
    for name in "abc":
        (tmp_path / f"{name}.md").write_text(name)
    files = sorted(tmp_path.glob("*.md"))
    assert cache.stamp(files) == cache.stamp(files)


def test_a_file_that_vanishes_mid_walk_is_folded_in_not_raised(tmp_path):
    gone = tmp_path / "gone.md"
    assert cache.stamp([gone]) == cache.stamp([gone])
    gone.write_text("back")
    assert cache.stamp([gone]) != cache.stamp([tmp_path / "never.md"])


def test_a_snapshot_holds_until_its_block_exits_and_no_longer(tmp_path):
    """`frozen()` is the one place a stale answer is allowed."""

    @cache.listing
    def files(d):
        return sorted(d.glob("*.md"))

    f = tmp_path / "a.md"
    f.write_text("one")
    with cache.frozen():
        key, listed = cache.stamp([f]), files(tmp_path)
        f.write_text("two")
        (tmp_path / "b.md").write_text("new")
        assert cache.stamp([f]) == key
        assert files(tmp_path) == listed
    assert cache.stamp([f]) != key
    assert len(files(tmp_path)) == 2
