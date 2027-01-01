"""Every long sweep reports the page it is on, and the report survives forwarding.

`render.progress` yields `None` unless stderr is a terminal, which under pytest it never
is, so a test of the output could not fail. A recorder is injected as `tick` instead.
The forwarding tests assert that the caller's own `tick` arrives, by identity.

A skipped page is ticked too: the total is the pages the caller named.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
from conftest import write_scan

from harness import farms
from harness import figures as F
from harness import zones as zn


class Recorder:
    """A `tick(item, done, total)` that remembers, and can be identity-checked."""

    def __init__(self):
        self.calls: list[tuple] = []

    def __call__(self, item, done: int, total: int) -> None:
        self.calls.append((str(item), done, total))

    @property
    def items(self) -> list[str]:
        return [i for i, _, _ in self.calls]

    def assert_counts_up_to(self, n: int) -> None:
        assert [d for _, d, _ in self.calls] == list(range(1, n + 1)), \
            "the count must be monotonic and start at 1"
        assert {t for _, _, t in self.calls} == {n}, \
            "the total must be the work-list the caller named, and must not move"


# ------------------------------------------------------------ figures.predict

@pytest.fixture
def fig_root(tmp_path: Path, monkeypatch) -> Path:
    """Three pages, one of which has no raster at all."""
    for ref in ("1-021", "1-022"):
        write_scan(tmp_path, ref, size=(2824, 3897))

    monkeypatch.setattr(
        zn, "load_segmenter", lambda *a, **k: (object(), "0" * 64))
    monkeypatch.setattr(
        F, "_predict_one",
        lambda ref, *a, **k: {"ref": ref, "wrote": True})
    return tmp_path


def test_fig_predict_ticks_every_page_including_the_ones_it_skips(fig_root):
    """`2-999` has no raster."""
    tick = Recorder()
    refs = ["1-021", "1-022", "2-999"]
    rows = F.predict(refs, fig_root, device="cpu", tick=tick)

    assert [r["ref"] for r in rows] == refs
    assert tick.items == refs
    tick.assert_counts_up_to(3)


def test_fig_predict_without_a_tick_is_the_old_behaviour(fig_root):
    assert len(F.predict(["1-021", "1-022"], fig_root, device="cpu")) == 2


# --------------------------------------------------------- zones.predicted_zones

def test_predicted_zones_ticks_every_ref_including_the_blotless(tmp_path,
                                                                monkeypatch):
    """A page with no blot returns `[]` and is still counted."""
    blots = tmp_path / "scans" / "w-figs-blotted"
    blots.mkdir(parents=True)
    write_scan(tmp_path, "1-021", size=(64, 64))
    (blots / "chukchi-1-021.png").write_bytes(
        (tmp_path / "scans" / "chukchi-1-021.png").read_bytes())

    (tmp_path / "m.safetensors").write_bytes(b"pretend weights")
    monkeypatch.setattr(zn, "load_segmenter", lambda *a, **k: (object(), "0" * 64))

    # `predicted_zones` does `from kraken import blla` inside the function, so a stub in
    # `sys.modules` avoids importing torch.
    class _Seg:
        regions: dict = {}

    fake_kraken = types.ModuleType("kraken")
    fake_blla = types.ModuleType("kraken.blla")
    fake_blla.segment = lambda *a, **k: _Seg()
    fake_kraken.blla = fake_blla
    monkeypatch.setitem(sys.modules, "kraken", fake_kraken)
    monkeypatch.setitem(sys.modules, "kraken.blla", fake_blla)

    tick = Recorder()
    refs = ["1-021", "1-099"]          # the second has no blot
    # `raw`, because only `blla.segment` is stubbed.
    out = zn.predicted_zones(refs, tmp_path, cfg={"min_zone_h_px": 30},
                             model_path="m.safetensors", device="cpu",
                             decode="raw", tick=tick)

    assert out["1-099"] == []
    # Sorted, because a page needing no work is reported when found and a segmented one
    # when it finishes.
    assert sorted(tick.items) == sorted(refs)
    tick.assert_counts_up_to(2)


def _one_blotted_page(tmp_path: Path, ref: str = "1-021") -> Path:
    blots = tmp_path / "scans" / "w-figs-blotted"
    blots.mkdir(parents=True, exist_ok=True)
    write_scan(tmp_path, ref, size=(64, 64))
    blot = blots / f"chukchi-{ref}.png"
    blot.write_bytes((tmp_path / "scans" / f"chukchi-{ref}.png").read_bytes())
    return blot


@pytest.fixture
def fake_segmenter(tmp_path, monkeypatch):
    """A counting stand-in for the segmentation call, so a cache hit is observable.

    Writes a real `m.safetensors` too, because the cache key is the file's sha256: the
    parent hashes the bytes and never opens a CUDA context of its own.
    """
    (tmp_path / "m.safetensors").write_bytes(b"pretend weights")
    calls = {"n": 0}

    class _Seg:
        regions: dict = {}

    def segment(*a, **k):
        calls["n"] += 1
        return _Seg()

    fake_kraken = types.ModuleType("kraken")
    fake_blla = types.ModuleType("kraken.blla")
    fake_blla.segment = segment
    fake_kraken.blla = fake_blla
    monkeypatch.setitem(sys.modules, "kraken", fake_kraken)
    monkeypatch.setitem(sys.modules, "kraken.blla", fake_blla)
    monkeypatch.setattr(zn, "load_segmenter", lambda *a, **k: (object(), "ab" * 32))
    # Both decoders are counted, so the cache tests do not depend on the default one.
    def dp(*a, **k):
        calls["n"] += 1
        return []

    monkeypatch.setattr(zn, "_dp_zones", dp)
    return calls


CFG = {"min_zone_h_px": 30}


def test_the_second_run_reads_the_cache_instead_of_segmenting(tmp_path,
                                                              fake_segmenter):
    """`install_model` calls `score`, so scoring a model and then installing it runs this
    sweep twice over one checkpoint."""
    _one_blotted_page(tmp_path)
    first: dict = {}
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", stats=first)
    assert fake_segmenter["n"] == 1 and first["cached"] == 0

    second: dict = {}
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", stats=second)
    assert fake_segmenter["n"] == 1, "the second run must not segment again"
    assert second["cached"] == 1


def test_a_repainted_blot_is_a_miss_not_a_stale_hit(tmp_path, fake_segmenter):
    """The blot stamps the entry: `corpus_digest` covers `gt/zones/` geometry, which a
    repainted raster does not move."""
    blot = _one_blotted_page(tmp_path)
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu")
    assert fake_segmenter["n"] == 1

    blot.write_bytes(blot.read_bytes() + b"\0")      # repainted: size and mtime move
    stats: dict = {}
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", stats=stats)
    assert fake_segmenter["n"] == 2 and stats["cached"] == 0


def test_a_different_checkpoint_cannot_read_another_ones_cache(tmp_path,
                                                               monkeypatch):
    """The key is the weights file's sha256, so these are two real files with different
    bytes."""
    _one_blotted_page(tmp_path)
    (tmp_path / "a.safetensors").write_bytes(b"weights A")
    (tmp_path / "b.safetensors").write_bytes(b"weights B")
    calls = {"n": 0}

    class _Seg:
        regions: dict = {}

    fake_kraken = types.ModuleType("kraken")
    fake_blla = types.ModuleType("kraken.blla")

    def segment(*a, **k):
        calls["n"] += 1
        return _Seg()

    fake_blla.segment = segment
    fake_kraken.blla = fake_blla
    monkeypatch.setitem(sys.modules, "kraken", fake_kraken)
    monkeypatch.setitem(sys.modules, "kraken.blla", fake_blla)

    monkeypatch.setattr(zn, "load_segmenter", lambda *a, **k: (object(), "x" * 64))
    for name in ("a.safetensors", "b.safetensors"):
        zn.predicted_zones(["1-021"], tmp_path, CFG, model_path=name,
                           device="cpu", decode="raw")
    assert calls["n"] == 2, "the second checkpoint must segment for itself"
    assert len(list((zn.zone_dir(tmp_path, zn.MZDIR) / zn.PRED_CACHE).iterdir())) == 2


def test_the_cache_hides_from_every_store_reader(tmp_path, fake_segmenter):
    """It lives under `mz/zones/`, but its entries are a candidate model's and must never
    count as the installed one's."""
    _one_blotted_page(tmp_path)
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu")
    assert (zn.zone_dir(tmp_path, zn.MZDIR) / zn.PRED_CACHE).is_dir()
    assert zn.zone_refs(tmp_path, zn.MZDIR) == []


def test_cache_false_is_the_control_arm(tmp_path, fake_segmenter):
    _one_blotted_page(tmp_path)
    for _ in range(2):
        zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                           device="cpu", cache=False)
    assert fake_segmenter["n"] == 2
    assert not (zn.zone_dir(tmp_path, zn.MZDIR) / zn.PRED_CACHE).exists()


def test_the_dp_decode_is_cached_under_its_config(tmp_path, fake_segmenter,
                                                  monkeypatch):
    """`_dp_zones` reads the config, so the config is part of the key."""
    calls = {"n": 0}

    def fake_dp(*a, **k):
        calls["n"] += 1
        return []

    _one_blotted_page(tmp_path)
    monkeypatch.setattr(zn, "_dp_zones", fake_dp)

    for _ in range(2):
        zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                           device="cpu", decode="dp")
    assert calls["n"] == 1, "the second dp run must read the cache"

    zn.predicted_zones(["1-021"], tmp_path, {**CFG, "min_zone_h_px": 31},
                       model_path="m.safetensors", device="cpu", decode="dp")
    assert calls["n"] == 2, "a changed config must miss, never hand back stale zones"


def test_the_two_decoders_never_share_an_entry(tmp_path, fake_segmenter,
                                               monkeypatch):
    """The same weights over the same page give different zones under `raw` and `dp`."""
    monkeypatch.setattr(zn, "_dp_zones", lambda *a, **k: [{"label": "dp-shaped"}])
    _one_blotted_page(tmp_path)

    raw = zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                             device="cpu", decode="raw")
    dp = zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                            device="cpu", decode="dp")
    assert raw["1-021"] == [] and dp["1-021"] == [{"label": "dp-shaped"}]

    again: dict = {}
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", decode="raw", stats=again)
    assert again["cached"] == 1, "raw must still find its own entry, not dp's"


def test_jobs_1_is_the_serial_path_and_spawns_nothing(tmp_path, fake_segmenter,
                                                      monkeypatch):
    """`--jobs 1` is the control a pooled sweep is diffed against, so it may not be a pool
    of one."""
    _one_blotted_page(tmp_path)
    _one_blotted_page(tmp_path, "1-022")

    def refuse(*a, **k):
        raise AssertionError("--jobs 1 must not build a pool")

    monkeypatch.setattr(zn, "_segment_pool", refuse)
    stats: dict = {}
    zn.predicted_zones(["1-021", "1-022"], tmp_path, CFG,
                       model_path="m.safetensors", device="cpu", jobs=1,
                       stats=stats)
    assert stats["workers"] == 1 and fake_segmenter["n"] == 2


def test_a_pool_returns_pages_in_the_order_they_were_asked_for(tmp_path,
                                                               fake_segmenter,
                                                               monkeypatch):
    """Against a stand-in pool that completes backwards."""
    for r in ("1-021", "1-022", "1-031"):
        _one_blotted_page(tmp_path, r)
    refs = ["1-021", "1-022", "1-031"]

    def fake_pool(todo, n, root, model_path, device, decode, cfg, tick=None,
                  done_before=0, total=0, on_done=None):
        for k, (ref, blot) in enumerate(reversed(todo), 1):
            if on_done:
                on_done(ref, blot, [{"label": ref}])
            if tick:
                tick(ref, done_before + k, total)
        return [[{"label": ref}] for ref, _b in todo], {"stderr_lines": 0}

    monkeypatch.setattr(zn, "_segment_pool", fake_pool)
    monkeypatch.setattr(zn, "gpu_workers", lambda jobs, n: 4)

    tick = Recorder()
    out = zn.predicted_zones(refs, tmp_path, CFG, model_path="m.safetensors",
                             device="cpu", jobs=4, tick=tick)
    assert [out[r][0]["label"] for r in refs] == refs, "results follow the ask"
    tick.assert_counts_up_to(3)


def test_a_pooled_run_still_writes_the_cache(tmp_path, fake_segmenter,
                                             monkeypatch):
    """The parent writes the cache, never a worker."""
    _one_blotted_page(tmp_path)

    def fake_pool(todo, n, root, model_path, device, decode, cfg, tick=None,
                  done_before=0, total=0, on_done=None):
        rows = []
        for ref, blot in todo:
            zones = [{"label": "MainZone-P"}]
            rows.append(zones)
            # Per completion, which is the pool's contract.
            if on_done:
                on_done(ref, blot, zones)
        return rows, {"stderr_lines": 0}

    monkeypatch.setattr(zn, "_segment_pool", fake_pool)
    monkeypatch.setattr(zn, "gpu_workers", lambda jobs, n: 4)
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", jobs=4)

    stats: dict = {}
    again = zn.predicted_zones(["1-021"], tmp_path, CFG,
                               model_path="m.safetensors", device="cpu",
                               jobs=1, stats=stats)
    assert stats["cached"] == 1 and again["1-021"] == [{"label": "MainZone-P"}]


def test_a_killed_pooled_run_keeps_the_pages_it_finished(tmp_path,
                                                         fake_segmenter,
                                                         monkeypatch):
    """Each page is stored as it finishes, not at the end of the sweep. This pool lands two
    pages and then dies."""
    for r in ("1-021", "1-022", "1-031"):
        _one_blotted_page(tmp_path, r)

    def dying_pool(todo, n, root, model_path, device, decode, cfg, tick=None,
                   done_before=0, total=0, on_done=None):
        for k, (ref, blot) in enumerate(todo):
            if k == 2:
                raise KeyboardInterrupt("killed mid-sweep")
            on_done(ref, blot, [{"label": "MainZone-P"}])
        raise AssertionError("unreachable")

    monkeypatch.setattr(zn, "_segment_pool", dying_pool)
    monkeypatch.setattr(zn, "gpu_workers", lambda jobs, n: 4)
    with pytest.raises(KeyboardInterrupt):
        zn.predicted_zones(["1-021", "1-022", "1-031"], tmp_path, CFG,
                           model_path="m.safetensors", device="cpu", jobs=4)

    cached = list((zn.zone_dir(tmp_path, zn.MZDIR) / zn.PRED_CACHE).glob("*/*.json"))
    assert sorted(p.stem for p in cached) == ["chukchi-1-021", "chukchi-1-022"]


def test_cached_pages_never_reach_the_pool(tmp_path, fake_segmenter, monkeypatch):
    """Sending a hit to another process would cost more than reading it."""
    for r in ("1-021", "1-022"):
        _one_blotted_page(tmp_path, r)
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", jobs=1)          # 1-021 now cached

    seen: dict = {}

    def fake_pool(todo, n, root, model_path, device, decode, cfg, tick=None,
                  done_before=0, total=0, on_done=None):
        seen["todo"] = [ref for ref, _b in todo]
        for ref, blot in todo:
            if on_done:
                on_done(ref, blot, [])
        return [[] for _ in todo], {"stderr_lines": 0}

    monkeypatch.setattr(zn, "_segment_pool", fake_pool)
    monkeypatch.setattr(zn, "gpu_workers", lambda jobs, n: 4)
    stats: dict = {}
    zn.predicted_zones(["1-021", "1-022"], tmp_path, CFG,
                       model_path="m.safetensors", device="cpu", jobs=4,
                       stats=stats)
    assert seen["todo"] == ["1-022"] and stats["cached"] == 1


def test_every_default_decoder_is_the_same_decoder():
    """`install_model` calls `score` without naming a decoder and writes the figure into
    the manifest, so a default differing from `train score zones`'s would give one
    checkpoint two figures (61.3% precision under `raw`, 90.8% under `dp`).

    One `--decode` serves several tracks, so the flag parses to `None` and
    `_train._fill` applies `train.DECODE`; a value on the flag would override it.
    """
    import inspect

    from harness import train as T
    from harness.cli import build_parser
    from harness.cli._common import _actions

    cli = _actions(build_parser())[("train", "score")]
    flag = next(p for p in cli.params if "--decode" in p.opts)
    assert flag.default is None, (
        "--decode carries a parser default again. It serves a pool of tracks now, "
        "so the default belongs to `train.DECODE`, which is what the functions "
        "below are held against")
    assert T.DECODE == "dp"
    for fn in (zn.score, zn.predicted_zones, zn.install_model):
        got = inspect.signature(fn).parameters["decode"].default
        assert got == T.DECODE, (
            f"{fn.__name__} defaults to {got!r} where `train score zones --decode` "
            f"defaults to {T.DECODE!r}")


def test_the_manifest_records_which_decoder_scored_the_model(tmp_path,
                                                             monkeypatch):
    import json

    monkeypatch.setattr(zn, "score", lambda *a, **k: {
        "permutation": {"bijective": False, "is_identity": True, "holds_out": 0},
        "splits": [], "pages_compared": 0})
    monkeypatch.setattr(zn, "corpus_digest", lambda *a, **k: "d" * 16)

    lists = tmp_path / zn.DATADIR
    lists.mkdir(parents=True)
    for split in ("train", "eval"):
        (lists / f"{split}.lst").write_text(
            f"{zn.DATADIR}/chukchi-1-021.xml\n", encoding="utf-8")
    ckpt = tmp_path / "best.safetensors"
    ckpt.write_bytes(b"w")

    zn.install_model(ckpt, tmp_path, cfg={"min_zone_h_px": 30}, commit=True)
    man = json.loads(
        (tmp_path / "models/zones-seg/zones-seg.json").read_text(encoding="utf-8"))
    assert man["decode"] == "dp"


def test_a_books_first_model_of_its_own_leaves_the_workspaces_alone(tmp_path, monkeypatch):
    from conftest import write_project
    monkeypatch.setattr(zn, "score", lambda *a, **k: {
        "permutation": {"bijective": False, "is_identity": True, "holds_out": 0},
        "splits": [], "pages_compared": 0})
    (tmp_path / "workspace.json").write_text("{}")
    theirs = tmp_path / "models/zones-seg/zones-seg.safetensors"
    theirs.parent.mkdir(parents=True)
    theirs.write_bytes(b"the workspace's")
    theirs.with_suffix(".json").write_text('{"text": "chukchi"}')
    book = write_project(tmp_path / "book", "koryak")
    (book / zn.DATADIR).mkdir(parents=True)
    for split in ("train", "eval"):
        (book / zn.DATADIR / f"{split}.lst").write_text("x.xml\n")
    ckpt = book / "best.safetensors"
    ckpt.write_bytes(b"the book's")
    with pytest.raises(ValueError, match="fitted to"):
        zn.install_model(ckpt, book, cfg={"min_zone_h_px": 30}, commit=True)
    (book / "models/zones-seg").mkdir(parents=True)
    zn.install_model(ckpt, book, cfg={"min_zone_h_px": 30}, commit=True)
    assert theirs.read_bytes() == b"the workspace's"
    own = book / "models/zones-seg"
    assert (own / "zones-seg.safetensors").read_bytes() == b"the book's"
    assert sorted(p.name for p in own.iterdir()) == [
        "zones-seg.eval.lst", "zones-seg.json", "zones-seg.safetensors", "zones-seg.train.lst"]


def test_the_store_branch_takes_no_tick_and_wants_none(tmp_path):
    """Deliberate: reading `mz/zones/` takes ~0.1 s over the whole corpus."""
    tick = Recorder()
    zn.predicted_zones(["1-021"], tmp_path, model_path=None, tick=tick)
    assert tick.calls == []


# ------------------------------------------------------------------ forwarding

def test_score_hands_its_tick_to_the_sweep(tmp_path, monkeypatch):
    seen = {}

    def fake_preds(refs, root, cfg, model_path, decode, device, tick=None,
                   **kw):
        seen["tick"] = tick
        return {}

    monkeypatch.setattr(zn, "predicted_zones", fake_preds)
    monkeypatch.setattr(zn, "_frozen_splits", lambda root: {"1-021": "train"})
    monkeypatch.setattr(zn, "zone_refs", lambda root, store=None: [])

    tick = Recorder()
    zn.score(tmp_path, {"min_zone_h_px": 30}, model_path="m.safetensors",
             tick=tick)
    assert seen["tick"] is tick, "the sweep must get the caller's own callback"


def test_install_hands_its_tick_through_score(tmp_path, monkeypatch):
    seen = {}

    def fake_score(root, cfg=None, model_path=None, decode="raw",
                   device="auto", tick=None, **kw):
        seen["tick"] = tick
        raise RuntimeError("far enough")

    monkeypatch.setattr(zn, "score", fake_score)
    ckpt = tmp_path / "best.safetensors"
    ckpt.write_bytes(b"x")

    tick = Recorder()
    with pytest.raises(RuntimeError, match="far enough"):
        zn.install_model(ckpt, tmp_path, cfg={"min_zone_h_px": 30}, tick=tick)
    assert seen["tick"] is tick


def test_crop_all_hands_its_tick_to_pmap(tmp_path, monkeypatch):
    seen = {}
    # Patched on `parallel`: `crop_all` imports `pmap` from there inside the function.
    from harness import parallel

    def fake_pmap(fn, items, jobs=None, tick=None):
        seen["tick"] = tick
        return []

    monkeypatch.setattr(parallel, "pmap", fake_pmap)

    tick = Recorder()
    F.crop_all([], tmp_path, tick=tick)
    assert seen["tick"] is tick


def test_views_build_hands_jobs_and_tick_to_the_raster_builders(tmp_path,
                                                                monkeypatch):
    seen = {}
    (tmp_path / "scans").mkdir()

    def fake_blot_all(root, jobs=None, tick=None):
        seen["jobs"], seen["tick"] = jobs, tick
        return {"dir": "x", "total": 0}

    monkeypatch.setattr(zn, "blot_all", fake_blot_all)

    tick = Recorder()
    farms.build("w-figs-blotted", tmp_path, 3, tick)
    assert seen["jobs"] == 3 and seen["tick"] is tick


def test_the_dp_decoder_runs_on_the_device_asked_for(tmp_path, monkeypatch, fake_segmenter):
    _one_blotted_page(tmp_path)
    seen = []
    monkeypatch.setattr(zn, "_dp_zones",
                        lambda ref, root, cfg, net, page, device="cuda:0": seen.append(device) or [])
    zn.predicted_zones(["1-021"], tmp_path, CFG, model_path="m.safetensors",
                       device="cpu", decode="dp")
    assert seen == ["cpu"]
