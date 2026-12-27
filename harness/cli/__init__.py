"""CLI entry: the verbs the model and the editor call from Claude Code.

**Two tiers: a group, then an action.** The group names what the command
touches, the action names what it does to it:

    harness ocr predict 1-048

`harness --help` lists the groups and `harness <group> --help` a group's actions.
The full reference — what each action reads, what it writes, and what its exit
code means — is `harness/VERBS.md`, and a test holds that file and this parser
together.

Pages are addressed by **PP-NNN** ref — part, and scan index within that part —
never by a bare page number. The printed folio is not derivable from the scan
index (see context.py), so a bare integer would silently name the wrong page.

Four conventions hold across every group:

  - **Report by default; `--commit` writes.** It is the only write-enable, and
    it gates exactly the authored stores. Derived output — crops, sheets, zoom,
    blots, `mz/` predictions, the pages of `tei/` — writes on invocation, because
    there the write *is* the action and the same command rebuilds it.
  - **Exit 0 clean, 1 a documented gate failed, 2 usage error.** Measurement
    never gates.
  - **One meaning per flag name.** `--store gt|mz` names one of a group's two
    real stores — a closed set, never a free path; `--force` overwrites existing
    output; `--out` redirects a write.
  - **`--json` swaps the serializer, not the payload** — except on `tei
    validate` and `tei header`, where it swaps a rendered human report for the
    structured verdict. The exit code is the contract either way.

Output is TOON (see emit.py): a tabular encoding that collapses a uniform record
list to a header row plus data rows. Anything emitting a list of records keeps
one fixed key set across them, because a ragged list degrades to the verbose
nested form — which is also why several actions print two tables rather than one.
"""
from __future__ import annotations

import sys

import click
import cloup
from lxml import etree

from . import (
    _agents,
    _annotation,
    _corpus,
    _edition,
    _entity,
    _fig,
    _find,
    _geo,
    _leaf,
    _lexicon,
    _ocr,
    _proposal,
    _ruling,
    _scans,
    _site,
    _tei,
    _text,
    _train,
    _translation,
    _verbs,
    _views,
    _zones,
)
from ._common import (
    CONTEXT,
    _actions,
    _Group,
    check_renamed,
    die_renamed,
    exclusive,
    globals_params,
    seal,
    walk_surface,
)

GROUPS = (_tei, _text, _ocr, _proposal, _leaf, _zones, _fig, _lexicon, _ruling, _entity,
          _annotation, _geo, _edition, _site, _find, _corpus, _scans, _views, _train, _agents,
          _translation, _verbs)


def build_parser() -> click.Group:
    """The whole two-tier command tree. Separate from `main` so the surface test
    can walk it without running anything.

    **`invoke_without_command` plus an explicit refusal**, not click's `no_args_is_help`,
    which exits 0: a bare `harness` must exit 2.
    """
    @click.pass_context
    def root(ctx, **_):
        if ctx.invoked_subcommand is None:
            raise click.UsageError("name a group, then an action", ctx)

    cli = _Group("harness", help=__doc__, callback=root,
                      context_settings=CONTEXT,
                      params=globals_params(),
                      constraints=[exclusive("json", "toon")],
                      invoke_without_command=True, no_args_is_help=False)
    # The three sections are the ones this repo's own docs draw.
    for title in ("The passes", "Apparatus and reports", "Whole-corpus"):
        cli.add_section(cloup.Section(title))
    for mod in GROUPS:
        mod.register(cli)
    # Constraints name parameters that only exist once every `opt`/`arg` has run, so they
    # are bound here rather than at construction.
    for cmd in _actions(cli).values():
        seal(cmd)
    return _with_tui(cli)


def _with_tui(cli: click.Group) -> click.Group:
    """`harness tui`, if `trogon` happens to be installed.

    A form-filling terminal UI over the whole command tree. **Not** a declared dependency,
    since it pulls in `textual`: `uv run --with trogon harness tui` tries it.
    """
    try:
        from trogon import tui
    except ImportError:
        return cli
    return tui(help="explore the whole command tree in a terminal UI")(cli)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cli = build_parser()

    # The rename trap runs before parsing, so a retired spelling gets told where its command
    # went. It needs the tree's own action names *and* flags to tell an old form from a new
    # one: `--ink` is a retired `zones` flag and a live `zones check` flag.
    if not any(t in ("-h", "--help") for t in argv):
        new = check_renamed(argv, walk_surface(cli))
        if new:
            return die_renamed(new)

    try:
        # `standalone_mode=False` so a command's return value reaches us as the exit code
        # and click does not call `sys.exit`: the tests call `main` directly. The pager and
        # the `--json` flush live in the per-action callback.
        return cli.main(argv, prog_name="harness", standalone_mode=False) or 0
    except click.ClickException as e:
        e.show()
        return e.exit_code
    except click.exceptions.Exit as e:
        # `--help` and `--version` land here, having already printed.
        return e.exit_code
    except click.exceptions.Abort:
        print("Aborted.", file=sys.stderr)
        return 1
    except (ValueError, FileNotFoundError, KeyError, OSError) as e:
        # `OSError` covers the parsers: `etree.parse` raises it, not `FileNotFoundError`,
        # for a missing file.
        #
        # Notes are printed because that is where the *page* is: `parallel.pmap` attaches
        # the item it was working on.
        note = "; ".join(getattr(e, "__notes__", ()) or ())
        print(f"ERROR: {e}{f' ({note})' if note else ''}", file=sys.stderr)
        return 2
    except etree.XMLSyntaxError as e:
        # A page file cut short. lxml's error is a `SyntaxError`, which the clause above
        # does not catch.
        print(f"ERROR: {e.filename or 'an XML file'} is damaged: {e.msg}", file=sys.stderr)
        return 2
