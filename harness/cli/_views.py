"""`harness views` — the derived trees git does not carry.

An action lands here only if it is about a **whole derived tree** (derived, gitignored,
absent on a fresh clone) rather than about the pages inside one.
"""
from __future__ import annotations

import click

from .. import farms as F
from ..render import progress
from ._common import action, add_all, add_jobs, arg, group, out


def register(cli):
    g = group(cli, "views", "the derived trees git does not carry — the "
              "scan farms and the segmenter's blotted rasters: what state "
              "each is in, and one command to rebuild them",
              section="Whole-corpus")

    p = action(g, "check", run_check,
               help="one row per named derived tree: whether it exists, "
               "whether its membership still matches the stores that decide it, "
               "and how deep that comparison went. Exits 1 on anything absent or "
               "stale — the defect is mechanical and the fix is one command")
    _farm_arg(p, F.NAMES)

    p = action(g, "build", run_build,
               help="rebuild the named derived trees. Writes on invocation "
               "like every other derived output, since there the write is the "
               "action; a farm whose source tree is absent is skipped with a row "
               "rather than attempted")
    _farm_arg(p, F.BUILDABLE)
    # The raster farms are pooled by default; `--jobs 1` is the serial run a pooled one has
    # to be diffable against.
    add_jobs(p)


def _farm_arg(p, pool):
    """The farm selector, identical on both actions.

    A **positional**, never `--only`, which means "line indices" throughout `lines`: one
    meaning per flag name.

    "Everything" is `--all` and must be *said*, never implied by a bare invocation: on
    `build` because repainting the blot tree is expensive, on `check` to match.
    """
    arg(p, "farm", nargs=-1, required=False, metavar="FARM",
        type=click.Choice(pool))
    p.help = (f"{p.help}\n\nFARM: which trees, space-separated. "
              f"One or more of: {', '.join(pool)}.")
    add_all(p, "every farm this action handles")


def _farms(a) -> list[str]:
    """The farms named, or every one under `--all`; both or neither is an error."""
    if a.farm and a.all:
        raise ValueError("farms and --all: name one or the other, not both")
    if not a.farm and not a.all:
        raise ValueError("nothing named: give one or more farms, or --all")
    return a.farm or [F.ALL]


def run_check(a) -> int:
    wanted = F.select(_farms(a))
    with progress("surveying farms") as tick:
        rows = [r for r in F.survey(a.root, tick) if r["farm"] in wanted]
    out(a, rows)
    # A gate, but **only over the farms `build` can fix**: `scans/` and
    # `train/zones-seg/data/` are reported and never built here, so gating on them would
    # demand a fix `views build` cannot perform. `?` is not a failure either: no verdict
    # was available.
    return 1 if any(r["state"] in ("absent", "stale")
                    for r in rows if r["farm"] in F.BUILDABLE) else 0


def run_build(a) -> int:
    # One bar per farm: each has its own denominator.
    rows = []
    for n in F.select(_farms(a), buildable_only=True):
        with progress(f"building {n}") as tick:
            rows.append(F.build(n, a.root, a.jobs, tick))
    out(a, rows)
    # Always 0: with no `scans/`, building what can be built *is* success, and `views check`
    # says what is still missing.
    return 0
