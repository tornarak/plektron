"""What `leaf predict` passes to `zones.load_segmenter` and to `_predict_one`.

`load_segmenter` takes `(model_path, root)` and returns `(net, sha256)`; a device or a
sha in the wrong slot raises nowhere near the mistake. There is no output to assert on,
since `models/fig-seg/` is not trained, so the assertions are on the calls.

`_predict_one` is faked rather than `blla.segment`, to keep kraken out. Its `dev` goes
straight to `blla.segment(device=)` and into the `ProcessingStep`.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_scan

from harness import figures as F
from harness import zones as zn


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_scan(tmp_path, "1-021", size=(2824, 3897))
    return tmp_path


@pytest.fixture
def calls(monkeypatch):
    """Capture both boundaries `predict` crosses, and run neither."""
    seen: dict = {}

    def fake_load(model_path, root_arg=None, *a, **k):
        seen["load"] = (model_path, root_arg)
        return object(), "0123456789abcdef" * 4

    def fake_one(ref, root_arg, net, dev, model_path, sha, dest):
        seen["one"] = {"dev": dev, "sha": sha, "model_path": model_path}
        return {"ref": ref, "wrote": True}

    monkeypatch.setattr(zn, "load_segmenter", fake_load)
    monkeypatch.setattr(F, "_predict_one", fake_one)
    return seen


def test_the_segmenter_is_asked_for_the_root_and_not_the_device(root, calls):
    F.predict(["1-021"], root, device="cpu")
    model_path, root_arg = calls["load"]
    assert root_arg == root, f"load_segmenter got {root_arg!r} in the root slot"
    assert model_path == F.DEFAULT_MODEL


def test_the_device_reaches_the_page_and_the_sha_does_not(root, calls):
    F.predict(["1-021"], root, device="cpu")
    assert calls["one"]["dev"] == "cpu"
    assert calls["one"]["sha"] == "0123456789abcdef" * 4
    assert calls["one"]["dev"] != calls["one"]["sha"]


def test_auto_is_resolved_before_it_reaches_the_page(root, calls, monkeypatch):
    """`blla.segment` wants a torch device. CUDA is denied here so that the answer is `cpu`
    on any machine."""
    import torch
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    F.predict(["1-021"], root, device="auto")
    assert calls["one"]["dev"] == "cpu"


def test_a_page_with_no_raster_never_loads_the_model(root, calls):
    out = F.predict(["1-099"], root, device="cpu")
    assert out == [{"ref": "1-099", "wrote": False, "note": "no raster"}]
    assert "load" not in calls
