"""Every exception this package raises on purpose lands inside `cli.main`'s net.

`cli.main` catches `(ValueError, FileNotFoundError, KeyError, OSError)` and no project
class, so one that subclasses plain `Exception` reaches the user as a traceback from any
verb with no handler of its own.
"""
from __future__ import annotations

import inspect
import pkgutil
from importlib import import_module

import pytest

import harness
from harness.cli import main as cli_main

#: The tuple `cli.main` nets; the last test holds it to the source.
CAUGHT = (ValueError, FileNotFoundError, KeyError, OSError)


def _project_exceptions() -> list[tuple[str, type]]:
    """Every exception class defined in this package. Walked, because a list would miss a
    class added later."""
    out: list[tuple[str, type]] = []
    for mod in pkgutil.walk_packages(harness.__path__, "harness."):
        # `__main__` calls `sys.exit(main())` at import, which would take pytest down.
        if ".tests" in mod.name or mod.name.endswith((".tests", ".__main__")):
            continue
        try:
            m = import_module(mod.name)
        except BaseException:                                 # noqa: BLE001
            continue          # optional deps; not this gate's business
        for name, obj in vars(m).items():
            if (inspect.isclass(obj) and issubclass(obj, BaseException)
                    and obj.__module__ == m.__name__):
                out.append((f"{m.__name__}.{name}", obj))
    return sorted(set(out), key=lambda p: p[0])


def test_the_walk_actually_finds_the_known_classes():
    """An import failure or a wrong module filter would leave the test below an empty
    list."""
    found = {n for n, _ in _project_exceptions()}
    for expected in ("harness.entities.Malformed", "harness.lexicon.Malformed",
                     "harness.dispatch.Unready", "harness.generate.Unready",
                     "harness.lines_config.ConfigError",
                     "harness.zones_config.ConfigError",
                     "harness.marks.MarksConfigError",
                     "harness.speech.Unspeakable"):
        assert expected in found, f"{expected} not found by the walk"


@pytest.mark.parametrize("name,cls", _project_exceptions(),
                         ids=[n for n, _ in _project_exceptions()])
def test_every_project_exception_is_caught_by_main(name, cls):
    assert issubclass(cls, CAUGHT), (
        f"{name} subclasses {cls.__bases__[0].__name__}, which `cli.main` does "
        f"not catch — it will surface as a traceback. Subclass ValueError.")


def test_main_still_nets_what_this_gate_assumes():
    """`CAUGHT` is a copy, so it is checked against the function's own source."""
    src = inspect.getsource(cli_main)
    for exc in CAUGHT:
        assert exc.__name__ in src, (
            f"`cli.main` no longer names {exc.__name__}; this gate is stale")
