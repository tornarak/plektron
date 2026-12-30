"""Shared CLI machinery: the declaration helpers, the emitter, and the rename trap.

**The parser is click**, built programmatically: each group module has a `register()`
that declares its actions with `group`/`action`/`opt`/`arg`, each pointing at a `run_*`
function, which takes one namespace object packed from click's keywords.

**The rename trap.** The CLI has no aliases, and click's own error for a retired
spelling does not say where the thing went. The `RENAMED_*` tables do; `check_renamed`
reads them against raw `argv` before any parsing.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import click
import cloup
from cloup._option_groups import get_option_group_of
from cloup.constraints import mutually_exclusive, require_one
from cloup.constraints._support import BoundConstraintSpec

from ..layout import ProjectError, project_root, repo_root
from ..render import collect, colour, flush, mode, render, rule
from ..render import pager as paged

OUTPUT_GROUP = cloup.OptionGroup(
    "Output", help="accepted at every tier — before the group, before the action, "
                   "or after it")

def _markdown(text: str, width: int) -> str:
    """A help string rendered as the Markdown it is written in."""
    import io

    from rich.console import Console
    from rich.markdown import Markdown

    console = Console(file=io.StringIO(), width=max(width, 20),
                      force_terminal=colour(), highlight=False)
    console.print(Markdown(text))
    return console.file.getvalue().rstrip("\n")


class _Formatter(cloup.HelpFormatter):
    """cloup's formatter, with the command help body rendered as Markdown.

    Only the body: cloup wraps an option's one-line help into a measured second column,
    and pre-wrapped ANSI there would be wrapped twice.
    """

    def write_command_help_text(self, cmd) -> None:
        text = cmd.help or ""
        if not text.strip():
            return
        self.write_paragraph()
        rendered = _markdown(text, self.width - self.current_indent - 2)
        pad = " " * (self.current_indent + 2)
        for line in rendered.split("\n"):
            # rich pads every line to the console width.
            line = line.rstrip()
            self.write(f"{pad}{line}\n" if line else "\n")


THEME = cloup.HelpTheme(
    invoked_command=cloup.Style(fg="bright_white", bold=True),
    heading=cloup.Style(fg="bright_white", bold=True),
    constraint=cloup.Style(fg="magenta"),
    section_help=cloup.Style(fg="bright_black"),
    col1=cloup.Style(fg="green"),
)

class _Context(cloup.Context):
    """Carries the formatter. `Context.settings` has no `formatter_class` — it is a
    class attribute — and a subcommand builds its context from *its own*
    `context_class`, so `_Command`/`_Group` below name this one too."""
    formatter_class = _Formatter


CONTEXT = cloup.Context.settings(
    formatter_settings=_Formatter.settings(theme=THEME),
    help_option_names=["-h", "--help"],
)


class _Command(cloup.Command):
    context_class = _Context


class _Group(cloup.Group):
    context_class = _Context


def globals_params() -> list[click.Parameter]:
    """`--root`/`--json`/`--toon`/`--pager`, for the top group and every action.

    **Declared at all three tiers** (root, group, action), so they may be typed anywhere
    on the line. Everything defaults to **None rather than False**, so `_namespace` can
    tell which tier actually spoke. The shared `OptionGroup` only gives them their own
    section in `--help`.
    """
    return [
        cloup.Option(["--root"], type=click.Path(path_type=Path),
                     group=OUTPUT_GROUP,
                     help="the text's stores; every path resolves against it "
                          "(default: the ones the cwd is in)"),
        cloup.Option(["--json"], is_flag=True, default=None, group=OUTPUT_GROUP,
                     help="indented JSON instead of TOON"),
        cloup.Option(["--toon"], is_flag=True, default=None, group=OUTPUT_GROUP,
                     help="TOON even at a terminal, where an aligned table is the "
                          "default — what a skill's model sees, reproduced by hand"),
        cloup.Option(["--pager"], is_flag=True, default=None, group=OUTPUT_GROUP,
                     help="page the output through $PAGER (default `less -SRFX`, "
                          "which chops rather than wraps, so a table wider than "
                          "the screen scrolls sideways with its columns intact). "
                          "Table mode only, so it does nothing down a pipe"),
    ]


def exclusive(*names: str) -> BoundConstraintSpec:
    """`names` may not be given together. Declared, never checked in a handler: argument
    validation is the parser's. A violation is a `UsageError`, exit 2."""
    return BoundConstraintSpec(mutually_exclusive, list(names))


def require_any(*names: str) -> BoundConstraintSpec:
    """At least one of `names`, and two is fine. Refuses the invocation that would change
    nothing and report the no-op as a success."""
    return BoundConstraintSpec(cloup.constraints.require_any, list(names))


def require_exactly_one(*names: str) -> BoundConstraintSpec:
    """Exactly one of `names`, neither zero nor two (`reading answer`'s)."""
    return BoundConstraintSpec(require_one, list(names))


GLOBAL_NAMES = ("root", "json", "toon", "pager")

#: The groups about the harness itself, which read no text's stores and answer
#: from anywhere.
REPO_GROUPS = frozenset({"agents", "site", "verbs"})


def _namespace(ctx, group_name: str, action_name: str, kw: dict, anywhere: bool = False):
    """The parsed arguments as one object, the shape every `run_*` already reads.

    Parameter names are click's own, `all` and `json` included. A usage error where no
    text's stores can be resolved, except for `REPO_GROUPS`, and for an action declared
    `anywhere`, whose `root` is None unless `--root` named one.
    """
    a = SimpleNamespace(group=group_name, action=action_name,
                        **{k: v for k, v in kw.items() if k not in GLOBAL_NAMES})
    # A global may be typed at any of the three tiers: the first non-None, walking
    # outward from the innermost context.
    chain = []
    c = ctx
    while c is not None:
        chain.append(c.params)
        c = c.parent
    for name in GLOBAL_NAMES:
        setattr(a, name, next((p[name] for p in chain
                               if p.get(name) is not None), None))
    a.json, a.toon, a.pager = bool(a.json), bool(a.toon), bool(a.pager)
    if group_name in REPO_GROUPS:
        a.root = Path(a.root) if a.root else repo_root()
        return a
    if anywhere and not a.root:
        return a
    try:
        a.root = project_root(Path(a.root) if a.root else None)
    except ProjectError as e:
        raise click.UsageError(str(e), ctx) from None
    return a


#: The process, and the groups of each step of it (`docs/pipeline.md`): the order of
#: `harness --help` and of `VERBS.md`.
STEPS = (
    ("1. Scans", ("scans",)),
    ("2. Leaves", ("leaf",)),
    ("3. Apparatus", ("apparatus",)),
    ("4. Lines", ("lines",)),
    ("5. Zones", ("zones",)),
    ("6. Reading", ("reading",)),
    ("7. The text", ("text",)),
    ("8. Rulings", ("ruling",)),
    ("9. Entries", ("entity", "annotation", "geo")),
    ("10. The page", ("tei",)),
    ("11. English", ("translation",)),
    ("12. The edition", ("edition", "issue", "site")),
    ("At any step", ("corpus", "views", "train", "agents", "verbs")),
)


def group(cli: cloup.Group, name: str, help: str,
          sections: tuple[str, ...] = ()) -> cloup.Group:
    """One tier-1 group. A bare `harness zones` refuses, as a bare `harness` does.

    `sections` names the headings a group's actions are listed under, in order. **Only
    where the group's own module docstring already draws the line**: an invented heading
    teaches a distinction the code does not make.
    """
    g = _Group(name, help=help, no_args_is_help=True,
                    params=globals_params(), callback=lambda **_: None)
    for title in sections:
        g.add_section(cloup.Section(title))
    cli.add_command(g, section=_section(cli, next(t for t, gs in STEPS if name in gs)))
    return g


def action(grp: cloup.Group, name: str, func, *, help: str, pageable: bool = True,
           section: str | None = None, anywhere: bool = False,
           constraints: tuple[BoundConstraintSpec, ...] = ()) -> cloup.Command:
    """Declare one action: its name, its handler, its help, and the four globals.

    Returns the `cloup.Command`, for a caller to hang parameters on with `arg`/`opt`.

    `pageable=False` is for actions that print a URL and then block on a server: they
    refuse `--pager`, which would hide the URL. `anywhere` is for one that works on every
    text unless `--root` names one. Every action gets the `--json`/`--toon`
    exclusivity without asking.
    """
    @click.pass_context
    def callback(ctx, **kw):
        a = _namespace(ctx, grp.name, name, kw, anywhere)
        a._pageable = pageable
        # The mode is resolved before the pager can replace `sys.stdout`
        # (`render.mode`), and the flush runs whatever the exit code is, since a failed
        # gate returns 1 with a full payload.
        mode(a)
        with paged(a):
            rc = func(a)
        if (doc := flush()) is not None:
            print(doc)
        return rc

    # The handler, reachable from the command, since every callback is this one wrapper;
    # `test_the_progress_paragraph_names_every_instrumented_action` reads its source.
    callback._handler = func

    cmd = _Command(name, help=help, params=globals_params(),
                   callback=callback)
    # **Stored, not passed to the constructor**: cloup resolves a constraint's parameter
    # *names* at construction, and the params arrive afterwards through `opt`/`arg`.
    # `build_parser` runs `seal` over the whole tree once registration is finished.
    cmd._specs = (exclusive("json", "toon"), *constraints)
    grp.add_command(cmd, section=_section(grp, section))
    return cmd


def seal(cmd: cloup.Command) -> None:
    """Bind `cmd`'s deferred constraints, now that all its parameters exist."""
    specs = getattr(cmd, "_specs", ())
    if not specs:
        return
    cmd._params_by_name = {p.name: p for p in cmd.params}
    cmd.param_constraints = tuple(s.resolve_params(cmd) for s in specs)
    cmd.all_constraints = cmd.optgroup_constraints + cmd.param_constraints


def _section(grp: cloup.Group, title: str | None):
    """The named section of `grp`, or None for the default one."""
    if title is None:
        return None
    for s in grp._user_sections:
        if s.title == title:
            return s
    raise KeyError(f"{grp.name}: no section {title!r} — declare it in `group()`")


def opt(cmd: cloup.Command, *decls, **kw) -> cloup.Command:
    """One option. `decls` is click's: the flags, plus a bare name to set the dest.

    **The second append is not redundant.** cloup splits `params` into grouped and
    ungrouped options *once*, in `OptionGroupMixin.__init__`, and renders `--help` off
    that split, while click parses off `params`. Without it an option hung on after
    construction works and appears in no help output.
    """
    o = cloup.Option(list(decls), **kw)
    cmd.params.append(o)
    if get_option_group_of(o) is None and hasattr(cmd, "ungrouped_options"):
        cmd.ungrouped_options = [*cmd.ungrouped_options, o]
    return cmd


def arg(cmd: cloup.Command, name: str, **kw) -> cloup.Command:
    """One positional. `nargs=-1` is one-or-more or any-number, by `required`."""
    cmd.params.append(cloup.Argument([name], **kw))
    return cmd


def out(a, obj, name: str | None = None, heading: bool = False) -> None:
    """Emit one section. Aligned table at a terminal, TOON down a pipe, JSON under `--json`.

    A verb emitting several sections calls this several times: TOON collapses a uniform
    record list to a header row plus data rows, and a ragged key set degrades it to the
    verbose nested form. Two key sets, two tables.

    The mode (`render.mode`) is decided per invocation, by the two flags and
    `sys.stdout.isatty()`.

    **`name` is a section's key, not a heading.** Under `--json` the sections become one
    keyed document, so a verb printing a second table has to name it or `render.flush`
    refuses. In TOON, which every skill and model reads, a `# name` line is printed only
    with `heading`; table mode labels every named section.
    """
    m = mode(a)
    if m == "json":
        collect(name, obj, getattr(a, "action", None))
        return
    if name and (heading or m == "table"):
        print(f"# {name}" if m == "toon" else rule(name))
    print(render(obj, m))


def with_key(rows: list[dict], root: Path, form: str = "form",
             key: str = "key") -> list[dict]:
    """Each row with the key that names its form beside it, `""` where it has none."""
    from ..names import key_of
    out_ = []
    for r in rows:
        row = {}
        for k, v in r.items():
            row[k] = v
            if k == form:
                row[key] = key_of(v, root) if v else ""
        out_.append(row)
    return out_


def prose(a, text: str, what: str = "", allowed: str = "",
          line: tuple[str, str] | None = None) -> str:
    """An option's words with each `{key}` made its form (`names.expand`). A refusal is a
    usage error that says what to write, and a name no book prints is let through and said
    on stderr."""
    from ..names import Unnamed, expand
    e = expand(text or "", a.root, allowed=allowed, line=line)
    if e.refused:
        raise Unnamed(f"{what}: " * bool(what) + "; ".join(e.refused))
    for form in e.unprinted:
        print(f"no book prints {form}", file=sys.stderr)
    return e.text


def say_unread(root: Path) -> None:
    """On stderr, how many of the book's rulings nobody has read over."""
    from ..rulings_db import unread
    if n := unread(root):
        print(f"{n} ruling{'s' * (n > 1)} nobody has read over (`ruling list TABLE --review mz`)",
              file=sys.stderr)


def verdict(a, code: int, means: str) -> int:
    """Emit a gating action's exit code as a row, and return it.

    A reader agent is refused shell operators, `; echo $?` included, so the code has to
    be printed. `means` says *why* it is what it is: a clean run and one with only
    advisories both exit 0. Emit it last, after the findings.
    """
    out(a, {"exit": code, "means": means}, "verdict", heading=True)
    return code


REF_HELP = "page ref: part and scan index, e.g. 1-048"

ALL_HELP = ("Required for a corpus-wide run: naming nothing is a usage error "
            "rather than a silent sweep, because the cost of a sweep should be "
            "at the call site and not inferred from an omission")


def add_all(p, what: str):
    """`--all`, whose help states *what it enumerates*: "every page" may be the scans, the
    pages with zones, the pages a store holds or the review directories."""
    return opt(p, "--all", is_flag=True, help=f"{what}. {ALL_HELP}")


JOBS_HELP = ("worker threads for the per-page raster work; 1 runs serially and "
             "builds no pool [cores, capped]")
# For the model sweeps, whose workers are processes and whose ceiling is the card as well
# as the cores.
JOBS_HELP_PROC = ("worker **processes** for the segmentation; 1 keeps the "
                  "single-process path [cores, capped by free VRAM]")
# For the crawl: processes, on cores alone.
JOBS_HELP_CRAWL = ("worker **processes** for the crawl; 1 crawls in this process "
                   "and builds no pool [cores, capped]")


def add_jobs(p, processes: bool = False, help: str = ""):  # noqa: A002 — click's name
    """`--jobs N`, on the actions whose per-page cost is a raster decode.

    Declared per action and not with the globals: the parser should reject a flag where it
    does nothing. `--jobs 1` is the control arm: concurrency may move wall clock and
    nothing else, so its output must match. `processes=True` for the model sweeps.
    """
    return opt(p, "--jobs", type=int, default=None, metavar="N",
               help=help or (JOBS_HELP_PROC if processes else JOBS_HELP))


def refs_arg(p, *, all_: str | None = None, extra: str = ""):
    """The `PP-NNN [PP-NNN ...]` positional, plus `--all` where there is a corpus form.

    The positional is **required**, or optional where `--all` is the other way to say what
    to work on. There is no third case: an optional ref with no `--all` would be a sweep
    spelled as an omission.

    A click Argument takes no `help`, so the ref's own help and `extra` ("each the page
    AFTER its gap") are appended to the *command's*.
    """
    arg(p, "ref", metavar="PP-NNN", nargs=-1, required=not all_)
    p.help = f"{p.help}\n\nPP-NNN: {REF_HELP}. Several may be given{extra}."
    if all_:
        add_all(p, all_)
    return p


def page_refs(a) -> list[str]:
    """The refs this invocation names, normalized — `[]` when it named `--all`.

    **Every ref is parsed before the caller does any work**: a typo in the fifth must not
    leave four pages written.

    Refs, `--all`, `--itinerary`, `--issues` and `--unanswered` each name a work-list and
    at most one may be used; an action that has `--all` and was given none of them is a usage error. So
    for such an action `[]` never means that nothing was named.
    """
    from ..refs import norm_ref

    refs = getattr(a, "ref", None)
    refs = [refs] if isinstance(refs, str) else list(refs or [])
    given = [name for name, v in (("refs", refs),
                                  ("--all", getattr(a, "all", False)),
                                  ("--itinerary", getattr(a, "itinerary", None)),
                                  ("--issues", getattr(a, "issues", None)),
                                  ("--unanswered", getattr(a, "unanswered", False)))
             if v]
    if len(given) > 1:
        raise ValueError(
            f"{' and '.join(given)}: each names a work-list, and exactly one may be used")
    if not given and hasattr(a, "all"):
        raise ValueError("nothing named: give one or more PP-NNN refs, or --all "
                         "for the whole corpus")
    return [norm_ref(r) for r in refs]


def one_page_only(a, flags: dict[str, str], refs: list[str]) -> None:
    """Refuse a flag that names something only one page has, given several refs.

    `--only` is one page's line indices, `--path` one file, and `--out` one directory in
    which a second page would overwrite the first. `flags` maps the attribute name to the
    spelling to print.
    """
    if len(refs) <= 1:
        return
    for attr, spelling in flags.items():
        if getattr(a, attr, None):
            raise ValueError(f"{spelling} names one page's own — give one ref, "
                             f"not {len(refs)}")


def out_per_ref(a, pairs, name: str | None = None) -> None:
    """Emit one payload per ref: as-is for one, pooled with a `ref` column for N.

    `name` is `out`'s: an action calling this twice has two sections and must name them.

    **A list-valued field is split out, not pooled into the row**, since one nested list
    degrades the *whole* TOON table to the verbose form. The row carries a list of
    records' **length**, and each non-empty one becomes its own ref-keyed table under a
    `# field` line.

    **`--all` always pools, even where it matched one page**: the shape follows what was
    asked for, not what the store happened to contain.

    **The field set is decided over every payload, never the first**: a field may be
    absent from page one and a list on page five.

    **A list *inside* a record of a list-valued payload is not handled here**: `_pool`
    raises, and the verb must emit one key set per finding instead.
    """
    if len(pairs) == 1 and not getattr(a, "all", False):
        out(a, pairs[0][1], name)
        return
    if not pairs:
        out(a, [], name)
        return

    # A dict as an **ordered** set: a set of strings iterates in a different order per
    # process, which would shuffle the `# field` blocks between runs.
    listy: dict[str, None] = {}
    for _, rep in pairs:
        if isinstance(rep, dict):
            for k, v in rep.items():
                if isinstance(v, list):
                    listy.setdefault(k)
    if not listy:
        _pool(a, pairs, name)
        return

    # A list of **records** becomes a count, the records following in their own table; a
    # list of **scalars** is space-joined into the cell. Decided per field over every
    # page, never per cell, since an *empty* list cannot say which it is.
    tabular = [k for k in listy
               if any(rep.get(k) and isinstance(rep[k][0], dict)
                      for _, rep in pairs)]

    def _cell(key, v):
        if key not in listy:
            return v
        return len(v) if key in tabular else " ".join(map(str, v))

    _pool(a, [(r, {k: _cell(k, v) for k, v in rep.items()}) for r, rep in pairs],
          name)
    for key in tabular:
        found = [(r, rep[key]) for r, rep in pairs if rep.get(key)]
        if found:
            # Pooled even when one page contributed: the caller named several, so
            # without the `ref` column the rows would belong to no named page.
            _pool(a, found, name=key, heading=True)


def _pool(a, pairs, name: str | None = None, heading: bool = False) -> None:
    """Flatten `[(ref, payload)]` into one table with `ref` first, unconditionally."""
    rows = []
    for ref, payload in pairs:
        for item in (payload if isinstance(payload, list) else [payload]):
            for k, v in item.items():
                if isinstance(v, list):
                    raise ValueError(
                        f"cannot pool {ref}: field {k!r} is a list, which would "
                        "degrade the table — emit it as its own ref-keyed table")
            rows.append({"ref": ref, **item})
    out(a, rows, name, heading)


def sit_down(editor: str, a, session: dict, path: str, what: str,
             more: list[str] | None = None) -> int:
    """Open a screen that saves as it goes: on the server already running, or one of its
    own until Done is pressed."""
    import webbrowser

    from ..web import Sessions
    from ..web import serve as web
    if joined := web.handoff(editor, session, open_at=path, port=a.port, root=a.root):
        print(f"{what} -> {joined}   (joined the running server)")
        webbrowser.open(joined)
        return 0
    web.serve(editor, a.root, Sessions(root=a.root, by_editor={editor: session}),
              banner=[f"{what} -> {web.url_for(editor, path=path, port=a.port, root=a.root)}   "
                      "(saved as you go; Done when finished)", *(more or ())],
              open_at=path, ports={editor: a.port} if a.port else None)
    return 0


# Retired tier-1 verbs -> where each went. Keys are what `argv[1]` used to be.
RENAMED_VERBS = {
    "context": "reading context REF",
    "validate": "tei validate REF",
    "state": "reading context REF  (its `expected_folio` and `toc_window`)",
    "ids": "tei validate REF",
    "seam": "ruling answer page_join REF --set ruling=fresh",
    "header": "tei header",
    "ledger": "corpus state --all  (page turns nothing settles: `ruling open --kind "
              "page_join`)",
    "pages": "corpus state --all  (its `ocr` and `stage` columns)",
    "zoom": "reading zoom REF",
    "review": "reading edit [REF]",
    "restore": "reading accept REF",
    "clean": "reading accept REF",
    "proposal-check": "reading check REF  (--set/--fix/--replace are now `reading set`, "
                      "--codepoints `reading codepoints`)",
    "toc-search": "apparatus toc QUERY",
    "toc-near": "apparatus folio N",
    "authority": "apparatus authority QUERY",
    "figures": "leaf check --all",
    "normalize": "corpus normalize  (--convert is now --commit)",
}

# Retired flag spellings under a group name that survived. Keyed by the group,
# because `--blot` is a live flag nowhere and an action in two places.
RENAMED_FLAGS = {
    ("reading", "--browser"): "reading edit  (lines you list: `reading edit --issues PATH`)",
    ("reading", "--issues"): "reading edit --issues PATH",
    ("zones", "--serve"): "zones edit [REF]",
    ("zones", "--predict"): "zones predict [REF]",
    ("zones", "--score"): "train score zones",
    ("zones", "--assemble"): "train assemble zones",
    ("zones", "--install"): "train install zones CHECKPOINT",
    ("zones", "--remap-model"): "train remap zones",
    ("zones", "--remark-eval"): "train remark-eval zones",
    ("zones", "--delete"): "zones delete REF",
    ("zones", "--diff"): "train diff zones [REF]",
    ("zones", "--paragraphs"): "zones paragraphs [REF]",
    ("zones", "--blot"): "views build w-figs-blotted",
    ("zones", "--ink"): "zones check --ink",
    ("zones", "--lines"): "zones check --lines",
    ("zones", "--from"): "zones check --store gt|mz",
    ("ocr", "--ref"): "reading corrections PP-NNN [PP-NNN ...]  (or --all)",
    ("lexicon", "--native"): "reading counts native",
    ("lexicon", "--marks"): "reading counts marks",
    ("lexicon", "--suffixes"): "reading counts suffixes",
    ("lexicon", "--digraphs"): "reading counts digraphs",
    ("corpus", "--path"): "corpus normalize REF|PATH [REF|PATH ...]  (or --all)",
    # Covers `entity new` as well as `entity locate`.
    ("entity", "--area"): "entity locate ID --geo KIND:SLUG  (--geo takes a "
                          "point, a shape or another entity, and repeats)",
}

# Retired *positional values*, keyed by group and value.
RENAMED_VALUES = {
    ("views", "all"): "views {action} --all",
}

# Retired *actions* under a group that survived. An action retired with no successor
# (`ocr link`, `zones link`) is not listed: click's "No such command" is the whole truth.
RENAMED_ACTIONS = {
    ("entity", "ratify"): "entity approve",
    ("annotation", "ratify"): "annotation approve",
    ("entity", "sigla"): "entity open --kind printed_name  (`entity alias` adds one)",
    ("fig", "mets"): "corpus mets gt/fig",
    # The first step's commands, one group since 2026-12-27.
    ("fig", "check"): "leaf check",
    ("fig", "propose"): "leaf queue  (it gives each leaf its PDF's pictures itself)",
    ("fig", "predict"): "leaf predict",
    ("fig", "crops"): "views build fig-crops",
    ("fig", "restore"): "leaf edit",
    ("fig", "review"): "leaf edit",
    ("fig", "turns"): "leaf doubts",
    ("fig", "delete"): "leaf answer PP-NNN --no-pictures",
    ("leaf", "verdict"): "leaf check",
    ("leaf", "publish"): "leaf accept",
    ("leaf", "triage"): "leaf doubts  (what the random leaves say: `leaf twice`)",
    ("leaf", "mark"): "leaf answer PP-NNN ... --kind KIND",
    ("corpus", "figures"): "leaf check --all",
    ("scans", "sheet"): "leaf sheet",
    ("zones", "blot"): "views build w-figs-blotted",
    ("scans", "audit"): "scans check",
    ("scans", "space"): "scans check",
    ("zones", "remark-eval"): "train remark-eval zones",
    ("zones", "assemble"): "train assemble zones",
    ("zones", "install"): "train install zones",
    ("zones", "score"): "train score zones",
    ("zones", "remap"): "train remap zones",
    ("fig", "remark-eval"): "train remark-eval fig",
    ("fig", "assemble"): "train assemble fig",
    ("fig", "install"): "train install fig",
    ("fig", "score"): "train score fig",
    ("ocr", "remark-eval"): "train remark-eval ocr",
    ("ocr", "assemble"): "train assemble ocr",
    # The page-reading commands, one group since 2026-12-27.
    ("ocr", "grep"): "text grep PATTERN  (every book, every page; the lines as printed: "
                     "--print)",
    ("ocr", "gaps"): "lines gaps",
    ("ocr", "split"): "lines split",
    ("ocr", "move"): "lines move",
    ("ocr", "box"): "lines box",
    ("ocr", "omit"): "lines omit",
    ("ocr", "queue"): "reading queue",
    ("ocr", "claim"): "reading claim",
    ("ocr", "reconcile"): "reading reconcile",
    ("ocr", "numbered"): "lines numbered",
    ("ocr", "sheets"): "reading sheets",
    ("ocr", "calls"): "reading calls",
    ("ocr", "zoom"): "reading zoom",
    ("ocr", "key"): "reading key",
    ("ocr", "review"): "reading edit  (a plain list: `reading doubts`)",
    ("ocr", "triage"): "reading doubts",
    ("ocr", "restore"): "reading accept",
    ("ocr", "publish"): "reading accept",
    ("reading", "publish"): "reading accept",
    ("reading", "triage"): "reading doubts",
    ("reading", "review"): "reading edit  (a plain list: `reading doubts`)",
    ("reading", "restore"): "reading accept  (a line of a finished page: `reading answer`)",
    # The commands over a page's lines, one group since 2026-12-27.
    ("ocr", "lines"): "lines list",
    ("ocr", "text"): "lines text",
    ("ocr", "crops"): "lines crops",
    ("ocr", "blot"): "lines blot",
    ("ocr", "predict"): "lines predict",
    ("ocr", "import"): "lines import",
    ("ocr", "pages"): "corpus state --all  (its `ocr` and `stage` columns)",
    ("ocr", "pair"): "lines pair",
    ("reading", "pair"): "lines pair",
    ("reading", "gaps"): "lines gaps",
    ("reading", "numbered"): "lines numbered",
    ("reading", "split"): "lines split",
    ("reading", "move"): "lines move",
    ("reading", "box"): "lines box",
    ("reading", "add"): "lines add",
    ("reading", "omit"): "lines omit",
    ("zones", "verdict"): "zones check",
    ("zones", "publish"): "zones accept",
    ("zones", "triage"): "zones doubts  (what the pages reviewed twice say: `zones twice`)",
    ("zones", "mark"): "train mark zones",
    ("zones", "diff"): "train diff zones",
    ("ocr", "corrections"): "reading corrections",
    ("ocr", "clean"): "reading accept",
    ("reading", "clean"): "reading accept  (the images go with the page; `reading calls "
                          "REF --redraw N` brings one back)",
    ("ocr", "witness"): "reading witness",
    ("ocr", "order"): "reading queue --order",
    ("ocr", "drift"): "reading check --text",
    ("ocr", "diff"): "reading witness",
    ("ocr", "edit"): "lines add",
    # A word's longer note is in the dictionary since 2026-12-28, and the group is gone.
    ("lexicon", "new"): "ruling answer dictionary FORM --set remark=TEXT",
    ("lexicon", "ratify"): "ruling answer dictionary FORM",
    ("lexicon", "show"): "ruling list dictionary",
    ("lexicon", "check"): "ruling check",
    ("lexicon", "link"): "ruling answer dictionary FORM --set same_as=BOOK:FORM",
    ("lexicon", "counterpart"): "reading counterpart",
    ("lexicon", "ipa"): "edition ipa",
    ("lexicon", "misses"): "ruling open --kind spelling",
    ("lexicon", "glosses"): "ruling open --kind word",
    ("lexicon", "lookup"): "reading lookup",
    ("lexicon", "conflicts"): "reading check --text",
    ("lexicon", "native"): "reading counts native",
    ("lexicon", "marks"): "reading counts marks",
    ("lexicon", "suffixes"): "reading counts suffixes",
    ("lexicon", "digraphs"): "reading counts digraphs",
    ("agents", "sync"): "reading sync",
    # What the book prints about itself, one group since 2026-12-29.
    ("find", "toc"): "apparatus toc",
    ("find", "folio"): "apparatus folio",
    ("find", "authority"): "apparatus authority",
    ("edition", "runs"): "apparatus runs",
    ("edition", "informants"): "apparatus informants",
    ("edition", "figrefs"): "tei figrefs",
    ("tei", "context"): "reading context",
    # The commands over the rulings, one group since 2026-12-27.
    ("tei", "blocks"): "ruling open --kind band",
    ("tei", "state"): "reading context REF  (its `expected_folio` and `toc_window`)",
    ("tei", "ids"): "tei validate REF",
    ("tei", "ledger"): "corpus state --all  (page turns nothing settles: `ruling open "
                       "--kind page_join`)",
    ("tei", "gaps"): "ruling open --kind page_join",
    ("tei", "compounds"): "ruling open --kind compound",
    ("text", "hyphens"): "ruling open --kind hyphen",
    ("lexicon", "pending"): "ruling open --kind word  (a batch for an agent: `ruling queue`)",
    ("tei", "erratum"): "ruling answer misprint PP-NNN/PRINTED --set corrected=TEXT",
    ("tei", "transpose"): "ruling answer line_swap FIRST/SECOND",
    ("tei", "seam"): "ruling answer page_join PP-NNN --set ruling=continues|resumes|fresh",
    ("tei", "patch"): "ruling patch",
    ("tei", "rulings"): "ruling check",
    ("ruling", "ratify"): "ruling answer TABLE ROW ...",
    ("ruling", "round"): "ruling queue ROUND ...  (how one stands: `ruling reconcile`)",
    ("proposal", "check"): "reading check",
    ("proposal", "marks"): "reading check --pool",
    ("proposal", "fix"): "reading set --fix",
    ("proposal", "set"): "reading set",
    ("proposal", "replace"): "reading set --old TEXT --new TEXT",
    ("proposal", "shift"): "reading shift",
    ("proposal", "codepoints"): "reading codepoints",
}


def walk_surface(parser) -> dict[tuple[str, str], set[str]]:
    """`{(group, action): {flags}}` for the whole two-tier parser.

    The rename trap and the VERBS.md gate test both read it.
    """
    return {key: {o for p in cmd.params if isinstance(p, click.Option)
                  for o in p.opts + p.secondary_opts
                  if o.startswith("--") and o != "--help"}
            for key, cmd in _actions(parser).items()}


def _actions(cli: click.Group):
    """`{(group, action): Command}`: the one place that knows the tree is two-tier."""
    return {(gname, aname): cmd
            for gname, g in cli.commands.items()
            if isinstance(g, click.Group)
            for aname, cmd in g.commands.items()}


def walk_positionals(parser) -> dict[tuple[str, str], dict[str, object]]:
    """`{(group, action): {positional name: nargs}}` for the whole parser.

    For the gate on whether a ref positional is plural. `nargs` is reported in argparse's
    vocabulary (`"+"`, `"*"`, `"?"` or `None`), which the convention is stated in, since
    click spells every variadic `-1`.
    """
    return {key: {p.name: _argparse_nargs(p) for p in cmd.params
                  if isinstance(p, click.Argument)}
            for key, cmd in _actions(parser).items()}


def walk_choices(parser) -> dict[tuple[str, str], dict[str, tuple[str, ...]]]:
    """`{(group, action): {param name: (choice, ...)}}` for every closed set.

    For the gate on the values `harness/VERBS.md` lists. Options and arguments in one map,
    keyed by an option's flag, `-` as `_`, and an argument's name.
    """
    out = {}
    for key, cmd in _actions(parser).items():
        # Stringified: a `Choice` may be built over ints, and the reference is text.
        got = {(max(p.opts, key=len).lstrip("-").replace("-", "_") if isinstance(p, click.Option)
                else p.name): tuple(str(c) for c in p.type.choices) for p in cmd.params
               if isinstance(p.type, click.Choice)}
        if got:
            out[key] = got
    return out


def _argparse_nargs(p: click.Argument) -> str | None:
    if p.nargs == -1:
        return "+" if p.required else "*"
    return None if p.required else "?"


def check_renamed(argv: list[str], surface: dict[tuple[str, str], set[str]]
                  ) -> str | None:
    """The new spelling for a retired one, or None if nothing matched.

    Runs before the parser. Only the first match is reported.

    **A retired flag is reported even when a live action was named (`zones check --from`),
    but only if it is not a flag of that action**: `--ink` and `--lines` are retired
    spellings under `zones` *and* live flags of `zones check`.

    Retired positional values (`RENAMED_VALUES`) are looked for only after a live action,
    so a group or action sharing the word is not caught.
    """
    if not argv:
        return None
    head = argv[0]
    if head in RENAMED_VERBS:
        return RENAMED_VERBS[head]
    actions = {a for (g, a) in surface if g == head}
    if len(argv) > 1 and argv[1] not in actions and (head, argv[1]) in RENAMED_ACTIONS:
        return RENAMED_ACTIONS[(head, argv[1])]
    named = argv[1] if len(argv) > 1 and argv[1] in actions else None
    live = surface.get((head, named), set()) if named else set()
    for tok in argv[1:]:
        if not tok.startswith("-"):
            if named and tok != named and (head, tok) in RENAMED_VALUES:
                return RENAMED_VALUES[(head, tok)].format(action=named)
            continue
        flag = tok.split("=", 1)[0]
        if flag in live:
            continue
        if (head, flag) in RENAMED_FLAGS:
            return RENAMED_FLAGS[(head, flag)].format(action=named or "<action>")
    return None


def die_renamed(new: str) -> int:
    print(f"That spelling is gone. This is now:\n\n    harness {new}\n\n"
          "The verbs are two-tier since the reorganization: a group "
          "(leaf/lines/zones/reading/ruling/tei/corpus) then an action. "
          "`harness --help`, or harness/VERBS.md for the full reference.",
          file=sys.stderr)
    return 2
