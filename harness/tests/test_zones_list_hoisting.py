"""`zones_ui.list_context` reads the split lists and the ink cache once, not per row.

Read per row, they took most of the response at `/zones/list?scope=all`. Nothing is
remembered across calls, and each page's ink stamp is still compared with live mtimes.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_zone_config

from harness import zones as zn

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
PROJECT = Path(__file__).parent.parent.parent / "jesup" / "bogoras-chukchi"


@pytest.fixture
def cfg() -> dict:
    from harness import zones_config as zc
    return zc.load_config(PROJECT)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    # `validate_page` and `list_context` both refuse without a config.
    write_zone_config(tmp_path)
    d = tmp_path / "gt" / "zones"
    d.mkdir(parents=True)
    for ref in ("1-001", "1-002"):
        (d / f"chukchi-{ref}.xml").write_text(
            f'<alto xmlns="{ALTO_NS}"><Layout><Page><PrintSpace>'
            '<TextBlock ID="z1" TAGREFS="T1" HPOS="100" VPOS="100" '
            'WIDTH="800" HEIGHT="200"/></PrintSpace></Page></Layout>'
            '<Tags><OtherTag ID="T1" TYPE="type" LABEL="MainZone-P"/></Tags>'
            "</alto>", encoding="utf-8")
    # Real images: `validate_page` opens the raster to measure the column.
    from PIL import Image
    (tmp_path / "scans").mkdir(parents=True)
    for ref in ("1-001", "1-002"):
        Image.new("1", (1000, 1400), 1).save(
            tmp_path / "scans" / f"chukchi-{ref}.png")
    return tmp_path


class TestASuppliedSplitMapIsUsed:
    def test_it_matches_the_map_built_internally(self, repo, cfg):
        splits = zn.load_splits(repo)
        for ref in ("1-001", "1-002"):
            assert zn.validate_page(ref, repo, cfg, ink=False, splits=splits) == \
                zn.validate_page(ref, repo, cfg, ink=False)

    def test_the_split_column_still_reports_what_the_lists_say(self, repo, cfg):
        (repo / "gt" / "zones" / "_plate.lst").write_text(
            "chukchi-1-002.xml\n", encoding="utf-8")
        splits = zn.load_splits(repo)
        assert splits["1-002"] == "plate"
        assert zn.validate_page("1-002", repo, cfg, ink=False,
                                splits=splits)["split"] == "plate"

    def test_it_is_not_remembered_between_calls(self, repo, cfg):
        assert zn.validate_page("1-002", repo, cfg, ink=False)["split"] != "plate"
        (repo / "gt" / "zones" / "_plate.lst").write_text(
            "chukchi-1-002.xml\n", encoding="utf-8")
        assert zn.validate_page("1-002", repo, cfg, ink=False)["split"] == "plate"


class TestASuppliedInkCacheIsUsed:
    def _cache(self, repo: Path, ref: str, stamp) -> None:
        p = zn.zone_dir(repo) / zn.INK_CACHE_JSON
        p.write_text(json.dumps(
            {ref: {"state": "clean", "bands": 0, "ruled": 0, "stale": 0,
                   "note": "", "stamp": stamp}}), encoding="utf-8")

    def test_a_live_entry_reads_the_same_either_way(self, repo):
        self._cache(repo, "1-001", zn.ink_stamp("1-001", repo))
        cache = zn.load_ink_cache(repo)
        assert zn.cached_ink("1-001", repo, cache) == zn.cached_ink("1-001", repo)
        assert zn.cached_ink("1-001", repo, cache)["state"] == "clean"

    def test_a_stale_entry_is_still_refused_from_a_hoisted_cache(self, repo):
        self._cache(repo, "1-001", [1, 1])          # a stamp no file has
        cache = zn.load_ink_cache(repo)
        assert zn.cached_ink("1-001", repo, cache) is None
        assert zn.cached_ink("1-001", repo) is None

    def test_a_page_absent_from_the_cache_is_unknown_either_way(self, repo):
        self._cache(repo, "1-001", zn.ink_stamp("1-001", repo))
        cache = zn.load_ink_cache(repo)
        assert zn.cached_ink("1-002", repo, cache) is None

    def test_an_empty_dict_is_not_taken_for_absent(self, repo):
        """`{}` is a cache holding nothing, and must not cause a re-read; `None` is no
        cache supplied."""
        self._cache(repo, "1-001", zn.ink_stamp("1-001", repo))
        assert zn.cached_ink("1-001", repo, {}) is None
        assert zn.cached_ink("1-001", repo) is not None


class TestTheListItself:
    def test_it_reads_each_invariant_once(self, repo, cfg, monkeypatch):
        """Counts the reads, since the rows are identical either way."""
        splits_built: list[int] = []
        cache_read: list[int] = []
        real_splits, real_cache = zn.load_splits, zn.load_ink_cache

        monkeypatch.setattr(zn, "load_splits",
                            lambda root=Path("."): (splits_built.append(1),
                                                    real_splits(root))[1])
        monkeypatch.setattr(zn, "load_ink_cache",
                            lambda root=Path("."): (cache_read.append(1),
                                                    real_cache(root))[1])

        from harness import zones_ui
        ctx = zones_ui.list_context(repo, cfg, scope="stores")
        assert len(ctx["rows"]) == 2, "fixture produced no rows"
        assert len(splits_built) == 1, f"built the split map {len(splits_built)}x"
        assert len(cache_read) == 1, f"read the ink cache {len(cache_read)}x"
