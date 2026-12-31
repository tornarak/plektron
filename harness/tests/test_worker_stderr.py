"""A sweep's workers must not write to the terminal the progress bar is drawing on.

`_predict_pool`'s `spawn`ed children inherit the parent's fd 2, and kraken warns once per
recognition call that the pinned `blla.mlmodel` predates its polygon extractor. Rich
redirects only the parent's own writes, so a child's lands between two frames and the bar
looks frozen. The parent cannot intercept another process's fd, so the filter goes in
`_worker_init`.

No test here loads a model.
"""

from __future__ import annotations

import ast
import warnings
from importlib.util import find_spec
from pathlib import Path

import pytest

from harness import recognize
from harness.recognize import POLYGON_WARNING, _worker_init


@pytest.fixture
def bare_worker(monkeypatch, tmp_path):
    """`_worker_init` with the model loads stubbed out. `warnings.filters` is
    process-global, so it is restored after."""
    monkeypatch.setattr(recognize.Z, "load_segmenter", lambda *a, **k: (None, "seg"))
    monkeypatch.setattr(recognize, "load_recognizer", lambda *a, **k: (None, "rec"))
    monkeypatch.setattr(recognize, "_resolve_device", lambda d: "cpu")
    monkeypatch.chdir(tmp_path)
    saved = warnings.filters[:]
    yield tmp_path
    warnings.filters[:] = saved


def _installed():
    """The installed filters, as `(action, pattern, category)`.

    Read off the registry, not tested by raising the warning:
    `catch_warnings(record=True)` resets `warnings.filters`, so a test that re-added the
    filter there would pass with `_worker_init` doing nothing.
    """
    return [(f[0], f[1].pattern if f[1] else None, f[2]) for f in warnings.filters]


def test_the_polygon_warning_is_silenced_in_a_worker(bare_worker):
    before = _installed()
    _worker_init(bare_worker, "seg.mlmodel", "rec.mlmodel", "cpu")
    added = [f for f in _installed() if f not in before]
    assert ("ignore", POLYGON_WARNING, Warning) in added, added


def test_it_is_filtered_by_message_not_by_category(bare_worker):
    """A blanket filter would silence the next warning, which nobody has seen yet."""
    before = _installed()
    _worker_init(bare_worker, "seg.mlmodel", "rec.mlmodel", "cpu")
    added = [f for f in _installed() if f not in before]
    assert added, "installed nothing"
    assert all(pattern for _action, pattern, _cat in added), added


def test_the_guards_are_installed_before_the_models_load(monkeypatch, tmp_path):
    """kraken and torch both write to stderr during a load."""
    order: list[str] = []
    monkeypatch.setattr(recognize, "_capture_stderr",
                        lambda d: order.append("capture"))
    monkeypatch.setattr(warnings, "filterwarnings",
                        lambda *a, **k: order.append("filter"))
    monkeypatch.setattr(recognize.Z, "load_segmenter",
                        lambda *a, **k: (order.append("seg"), (None, "s"))[1])
    monkeypatch.setattr(recognize, "load_recognizer",
                        lambda *a, **k: (order.append("rec"), (None, "r"))[1])
    monkeypatch.setattr(recognize, "_resolve_device", lambda d: "cpu")
    monkeypatch.chdir(tmp_path)

    _worker_init(tmp_path, "seg.mlmodel", "rec.mlmodel", "cpu", tmp_path)
    assert order == ["capture", "filter", "seg", "rec"]


def test_a_worker_resolves_a_relative_root_where_its_parent_does(monkeypatch, tmp_path):
    """`--root jesup/TEXT` from the repo root: a worker inherits the parent's cwd, so one
    that moved into the root would look for the root inside itself."""
    from harness import zones
    monkeypatch.setattr(zones, "load_segmenter", lambda *a, **k: (None, "seg"))
    monkeypatch.setattr(recognize, "load_recognizer", lambda *a, **k: (None, "rec"))
    monkeypatch.setattr(recognize, "_resolve_device", lambda d: "cpu")
    monkeypatch.setattr(warnings, "filterwarnings", lambda *a, **k: None)
    root = Path("ws/text")
    (tmp_path / root).mkdir(parents=True)

    for start in (lambda: _worker_init(root, "seg.mlmodel", "rec.mlmodel", "cpu"),
                  lambda: zones._seg_worker_init(root, "seg.mlmodel", "cpu", "dp", {})):
        monkeypatch.chdir(tmp_path)
        start()
        assert root.is_dir(), f"{Path.cwd()} is not where the parent was"


# --- the capture itself ----------------------------------------------------

def test_capture_redirects_fd_2_not_the_python_object(monkeypatch, tmp_path):
    """Rebinding `sys.stderr` would leave fd 2 on the terminal, and scipy, shapely and
    torch have C code that writes to it."""
    import os

    calls = []
    # Only `dup2` is stubbed, so the fd this opens is closed. Patched on `os` itself, to
    # reach the function's own `import os`.
    monkeypatch.setattr(os, "dup2", lambda a, b: calls.append((a, b)))
    recognize._capture_stderr(tmp_path)
    assert len(calls) == 1
    assert calls[0][1] == 2, "must replace fd 2 itself"
    assert (tmp_path / f"worker-{os.getpid()}.log").exists(), \
        "named per process, so four workers cannot interleave into one file"


def test_worker_output_reports_what_a_worker_wrote(tmp_path):
    (tmp_path / "worker-1.log").write_text("boom\nsecond line\n", encoding="utf-8")
    rep = recognize.worker_output(tmp_path)
    assert rep["stderr_lines"] == 2
    assert rep["stderr_log"] == str(tmp_path)
    assert tmp_path.exists(), "a directory with something in it is kept"


def test_a_quiet_run_reports_nothing_and_leaves_nothing(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "worker-1.log").write_text("", encoding="utf-8")
    (logs / "worker-2.log").write_text("\n  \n", encoding="utf-8")
    assert recognize.worker_output(logs) == {"stderr_lines": 0,
                                             "stderr_log": ""}
    assert not logs.exists()


def test_worker_output_survives_a_directory_that_never_existed(tmp_path):
    """The serial path never makes one."""
    assert recognize.worker_output(tmp_path / "gone")["stderr_lines"] == 0


def test_the_message_is_the_one_kraken_actually_raises():
    """Read off the installed kraken's source: a filter that matches nothing fails
    silently."""
    src = Path(find_spec("kraken").origin).parent / "lib" / "vgsl" / "rpred.py"
    strings = [n.value for n in ast.walk(ast.parse(src.read_text(encoding="utf-8")))
               if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert any(s.startswith(POLYGON_WARNING) for s in strings)
