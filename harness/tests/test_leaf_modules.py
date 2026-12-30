"""The leaf modules import nothing from this package, so that none can join an import
cycle and their callers can import them at module scope."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parent.parent

#: Adding a module here is how a new leaf declares itself.
LEAVES = ("refs.py", "ns.py", "atomic.py", "mets.py", "train.py", "langs.py",
          "addresses.py", "tei_text.py", "tags.py", "picture_names.py", "look.py")

#: Modules that import only leaves, and so cannot join a cycle either.
#: `provenance.py` takes its namespaces from `ns.py`.
CANOPY = ("provenance.py", "layout.py")


def _package_imports(path: Path) -> list[str]:
    """Relative imports in one module: `from .x import y` and `from . import x`."""
    out = []
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.level:
            out.append(n.module or ", ".join(a.name for a in n.names))
        elif isinstance(n, ast.Import):
            out += [a.name for a in n.names if a.name.startswith("harness.")]
    return out


@pytest.mark.parametrize("name", LEAVES)
def test_the_leaf_imports_nothing_from_the_package(name):
    """Function bodies included: a deferred import is how a cycle gets routed around."""
    got = _package_imports(HARNESS / name)
    assert not got, (
        f"{name} imports {got} from this package. It is declared a leaf — its "
        "whole value is that it cannot join an import cycle, and one import is "
        "all that takes. Move what it needs into it, or move the caller out."
    )


@pytest.mark.parametrize("name", CANOPY)
def test_the_canopy_module_imports_only_leaves(name):
    stems = {n.removesuffix(".py") for n in LEAVES}
    got = _package_imports(HARNESS / name)
    bad = [g for g in got if g.split(".")[0] not in stems]
    assert not bad, (
        f"{name} imports {bad}, which are not leaves. It is declared canopy — it "
        f"may import {sorted(stems)} and nothing else, because that is the whole "
        "of why its callers can take it at module scope."
    )


def test_refs_is_where_the_ref_primitives_actually_live():
    """The tests above constrain what a leaf imports, not what it contains."""
    from harness import refs
    for name in ("REF_RE", "parse_ref", "norm_ref", "ref_in", "parse_context",
                 "figure_number", "FOLIO_ZONES", "APPARATUS_ZONES"):
        assert hasattr(refs, name), f"refs.{name} is gone"
    assert refs.norm_ref("1-48") == "1-048"
