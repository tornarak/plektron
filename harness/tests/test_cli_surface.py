"""The CLI surface, held against `harness/VERBS.md` in both directions.

The reference is written by hand, not generated: which stores an action reads and
writes, and what its exit code means, are not in the parser.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness.cli import build_parser
from harness.cli._common import (
    RENAMED_FLAGS,
    RENAMED_VERBS,
    walk_choices,
    walk_positionals,
    walk_surface,
)

VERBS_MD = Path(__file__).resolve().parent.parent / "VERBS.md"
# The two paragraphs the progress tests read, each by its opening sentence.
PROGRESS_PARA = "**Long sweeps draw a progress bar on stderr, and `--all` is the rule.**"
JOBS_PARA = "**Where `--jobs` appears the sweep is pooled"

# `### group action [ARGS]`, the heading every entry uses. The positionals in it are
# not checked: a metavar and the prose may differ (`REF`, `PP-NNN`).
_HEADING = re.compile(r"^### (\w+) ([\w-]+)", re.M)
# The fenced block under each heading, one flag per line, `--name ... [default]`.
_FENCE = re.compile(r"^```\n(.*?)^```", re.M | re.S)
# Anchored at line start: `--window`'s note mentions `--zoom`.
_FLAG = re.compile(r"^(--[\w-]+)", re.M)
# On every action by construction, and held by test_every_action_takes_the_globals.
# Only a flag that means something on every action belongs here; `--jobs` does not
# (`_common.add_jobs`). `--pager` is on `zones edit` too, which
# refuse it because they block on a server.
GLOBALS = {"--root", "--json", "--toon", "--pager"}


# A `click.Choice` flag documents its set inline: `--decode {raw,dp}`.
_CHOICE_FLAG = re.compile(r"^(--[\w-]+)\s+\{([^}]*)\}", re.M)
# A positional documents its set as a comma list on the fence line that names it and
# its continuations, sometimes after a clause ending in a colon: `STORE  gt/ocr, …`,
# `FARM...  which trees, space-separated: ocr, …`. The clause is cut at the last
# colon, so its own commas are not read as values.
_CHOICE_POS = re.compile(r"^([A-Z][A-Z_]*)(?:\.\.\.)?[ \t]+(\S.*(?:\n[ \t]+\S.*)*)",
                         re.M)


def _fence_choices(fence: str) -> dict[str, tuple[str, ...]]:
    """The closed sets one entry's fenced block declares, by the parser's (lowercase)
    param name."""
    got = {}
    for name, values in _CHOICE_FLAG.findall(fence):
        got[name.lstrip("-").replace("-", "_")] = tuple(
            v.strip() for v in values.split(",") if v.strip())
    for name, body in _CHOICE_POS.findall(fence):
        text = " ".join(body.split())
        if ":" in text:
            text = text.rsplit(":", 1)[1]
        vals = tuple(v.strip() for v in text.split(",") if v.strip())
        # A value with a space in it means the line is prose, not a list.
        if vals and all(" " not in v for v in vals):
            got[name.lower()] = vals
    return got


def _documented_choices() -> dict[tuple[str, str], dict[str, tuple[str, ...]]]:
    """`{(group, action): {param: (value, ...)}}` as VERBS.md declares it."""
    text = VERBS_MD.read_text(encoding="utf-8")
    entries = {}
    marks = [(m.start(), m.group(1), m.group(2)) for m in _HEADING.finditer(text)]
    for i, (pos, group, action) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        fence = _FENCE.search(text[pos:end])
        if fence:
            entries[(group, action)] = _fence_choices(fence.group(1))
    return entries


def _documented() -> dict[tuple[str, str], set[str]]:
    """`{(group, action): {flags}}` as VERBS.md declares it."""
    text = VERBS_MD.read_text(encoding="utf-8")
    entries = {}
    marks = [(m.start(), m.group(1), m.group(2)) for m in _HEADING.finditer(text)]
    for i, (pos, group, action) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        block = text[pos:end]
        fence = _FENCE.search(block)
        flags = set(_FLAG.findall(fence.group(1))) if fence else set()
        entries[(group, action)] = flags
    return entries


@pytest.fixture(scope="module")
def parser_surface():
    return walk_surface(build_parser())


@pytest.fixture(scope="module")
def doc_surface():
    return _documented()


def test_verbs_md_exists_and_parses():
    assert VERBS_MD.exists(), f"{VERBS_MD} is missing"
    assert _documented(), "no `### group action` headings found — the format moved"


def test_every_action_is_documented(parser_surface, doc_surface):
    undocumented = sorted(set(parser_surface) - set(doc_surface))
    assert not undocumented, (
        "actions exist in the CLI but not in harness/VERBS.md: "
        + ", ".join(f"{g} {a}" for g, a in undocumented))


def test_every_documented_action_exists(parser_surface, doc_surface):
    phantom = sorted(set(doc_surface) - set(parser_surface))
    assert not phantom, (
        "harness/VERBS.md documents actions the CLI does not have: "
        + ", ".join(f"{g} {a}" for g, a in phantom))


def test_flags_match_both_directions(parser_surface, doc_surface):
    problems = []
    for key in sorted(set(parser_surface) & set(doc_surface)):
        real = parser_surface[key] - GLOBALS
        documented = doc_surface[key] - GLOBALS
        missing, phantom = real - documented, documented - real
        if missing:
            problems.append(f"{key[0]} {key[1]}: undocumented {sorted(missing)}")
        if phantom:
            problems.append(f"{key[0]} {key[1]}: documented but absent {sorted(phantom)}")
    assert not problems, "\n".join(problems)


def test_every_closed_set_matches_its_fence(parser_surface):
    """The values a `click.Choice` admits, in both directions. Some sets are generated
    (`farms.py`, from `LEAF_KINDS`), so a fence goes stale when a vocabulary grows."""
    real = walk_choices(build_parser())
    documented = _documented_choices()
    problems = []
    for key in sorted(real):
        for param, values in sorted(real[key].items()):
            fence = documented.get(key, {}).get(param)
            if fence is None:
                problems.append(
                    f"{key[0]} {key[1]}: {param} is a closed set the fence does "
                    f"not list. Accepts: {', '.join(values)}")
                continue
            missing = [v for v in values if v not in fence]
            phantom = [v for v in fence if v not in values]
            if missing:
                problems.append(f"{key[0]} {key[1]}: {param} accepts "
                                f"{missing} — undocumented")
            if phantom:
                problems.append(f"{key[0]} {key[1]}: {param} fence lists "
                                f"{phantom} — the action rejects them")
    assert not problems, "\n".join(problems)


def test_every_action_takes_the_globals(parser_surface):
    """On the action and not the group, or `harness zones predict --json` would not
    parse."""
    for key, flags in parser_surface.items():
        assert GLOBALS <= flags, f"{key[0]} {key[1]} is missing a global"


def test_the_output_modes_are_exclusive(capsys):
    """`--json` and `--toon`: the constraint on every action, then the exit code once."""
    from harness.cli import build_parser, main
    from harness.cli._common import _actions

    for (gname, aname), cmd in _actions(build_parser()).items():
        pairs = {frozenset(p.name for p in bc.params) for bc in cmd.all_constraints}
        assert {"json", "toon"} in pairs, \
            f"{gname} {aname}: --json/--toon are not constrained"

    assert main(["reading", "counts", "marks", "--json", "--toon"]) == 2
    err = capsys.readouterr().err
    assert "--json" in err and "--toon" in err and "mutually exclusive" in err


def test_every_action_has_help(parser_surface):
    from harness.cli import build_parser
    from harness.cli._common import _actions

    cli = build_parser()
    groups = {g for g, _ in parser_surface}
    for name, cmd in cli.commands.items():
        assert name in groups, f"group {name} has no actions"
        assert (cmd.help or "").strip(), f"group {name} has no help"
    for (gname, aname), cmd in _actions(cli).items():
        assert (cmd.help or "").strip(), f"{gname} {aname} has no help"


def test_renamed_tables_point_at_real_actions(parser_surface):
    live = {f"{g} {a}" for g, a in parser_surface}
    by_group: dict[str, set[str]] = {}
    for g, a in parser_surface:
        by_group.setdefault(g, set()).add(a)
    for old, new in list(RENAMED_VERBS.items()) + list(RENAMED_FLAGS.items()):
        if "{action}" in new:
            # Retired across a whole group: a template the trap fills from what was
            # typed, so every action of the group must make a real command.
            group = new.split()[0]
            assert group in by_group, f"rename for {old!r} names group {group!r}"
            for a in by_group[group]:
                assert f"{group} {a}" in live
            continue
        head = " ".join(new.split()[:2])
        assert head in live, f"rename for {old!r} points at {head!r}, which does not exist"


def test_no_renamed_verb_is_also_a_live_group(parser_surface):
    """The trap would make the group unreachable."""
    groups = {g for g, _ in parser_surface}
    clash = groups & set(RENAMED_VERBS)
    assert not clash, f"these are both retired verbs and live groups: {sorted(clash)}"


def test_the_trap_does_not_fire_on_a_valid_new_command(parser_surface):
    """`--ink` is a retired `zones` flag and a live `zones check` flag, so the trap has
    to look at where the flag stands."""
    from harness.cli._common import check_renamed
    s = parser_surface
    assert check_renamed(["zones", "check", "--ink"], s) is None
    assert check_renamed(["zones", "check", "--lines", "1-048"], s) is None
    assert check_renamed(["zones", "check", "--store", "mz"], s) is None
    assert check_renamed(["lines", "list", "--store", "mz"], s) is None
    # ...while the old forms still route.
    assert check_renamed(["zones", "--ink"], s) == "zones check --ink"
    assert check_renamed(["zones", "1-048", "--serve"], s) == "zones edit [REF]"
    assert check_renamed(["validate", "1-101"], s) == "tei validate REF"


def test_a_flag_retired_under_a_live_action_is_still_caught(parser_surface):
    """`--from` is retired in the `zones` group while its actions live."""
    from harness.cli._common import check_renamed
    s = parser_surface
    assert check_renamed(["zones", "check", "1-048", "--from", "gt/zones"], s) == \
        "zones check --store gt|mz"


def test_a_name_moved_twice_goes_to_where_it_is_now(parser_surface):
    """The line commands were `ocr`'s, then partly `reading`'s, then `lines`'s own. No hint
    may name a command that is itself retired."""
    from harness.cli._common import RENAMED_ACTIONS, RENAMED_FLAGS, RENAMED_VERBS, check_renamed
    s = parser_surface
    assert check_renamed(["ocr", "gaps", "1-048"], s) == "lines gaps"
    assert check_renamed(["reading", "gaps", "1-048"], s) == "lines gaps"
    assert check_renamed(["ocr", "lines", "1-048"], s) == "lines list"
    for new in (*RENAMED_ACTIONS.values(), *RENAMED_FLAGS.values(), *RENAMED_VERBS.values()):
        assert tuple(new.split()[:2]) in s, new


def test_the_seam_and_id_reports_say_what_to_use_instead(parser_surface):
    """`tei state`, `tei ids` and `tei ledger` went on 2026-12-28, under both spellings."""
    from harness.cli._common import check_renamed
    s = parser_surface
    for old, new in (("state", "reading context"), ("ids", "tei validate"),
                     ("ledger", "corpus state")):
        assert ("tei", old) not in s
        for argv in ([old, "1-048"], ["tei", old, "1-048"]):
            assert (check_renamed(argv, s) or "").startswith(new), argv


def test_write_enable_is_commit_everywhere(parser_surface):
    retired = {"--convert", "--dry-run"}
    for key, flags in parser_surface.items():
        overlap = flags & retired
        assert not overlap, f"{key[0]} {key[1]} still carries {sorted(overlap)}"


# The actions that may name only one page, and why. A new one has to be added here.
SINGLE_REF_OK = {
    ("leaf", "look"):
        "BOX is one rectangle of one leaf; a second ref would need its own",
    ("reading", "counterpart"):
        "the ref says whose record the counterparts shown are appended to, and "
        "a reader holds one page; the forms after it are the plural",
    ("zones", "answer"):
        "--zone and --line are numbers on one page, and the answer is about that one",
    ("reading", "answer"):
        "LINE names one line of one page, and the answer is about that line",
    ("ruling", "note"):
        "--after is words of one block of one page, and the note is set below it",
    ("ruling", "see"):
        "--after is words of one block of one page, and the line is set below it",
    ("reading", "context"):
        "the payload is one page's collation prompt, built to hand to one model "
        "for one page; a merged stream is not consumable by what it exists for",
    ("reading", "set"):
        "LINE/--field/--value name one entry of one proposal, and a line index is "
        "an identity belonging to exactly one page",
    ("lines", "split"):
        "LINE/--at/--before name one cut in one line of one page; a second ref "
        "would need its own line, x and text, which is a second call",
    ("lines", "move"):
        "LINE and --before/--after name two lines of one page, and a line index "
        "is an identity belonging to exactly one page",
    ("lines", "box"):
        "LINE and its edges are one box on one page; a second ref would need its "
        "own line and its own measurements, which is a second call",
    ("translation", "note"):
        "--unit and --after name one unit and a phrase of one page's English; "
        "another page's is a second call",
    ("lines", "add"):
        "the edges are one line measured on one page, which `omit`'s are too",
    ("lines", "omit"):
        "the edges are one patch measured on one page; another page's patch is "
        "its own measurement, which is a second call",
    ("reading", "shift"):
        "the same; FIRST, LAST and --into are line indices of one page",
}

# Plural actions with no corpus form, and why. Every other plural one carries `--all`.
NO_ALL_OK = {
    ("translation", "put"):
        "installs the drafts of the pages a translator was given; a draft lives only "
        "until then, so there is no corpus of them",
    ("leaf", "reconcile"):
        "reports on the refs of one batch, as `zones reconcile` does",
    ("apparatus", "queue"):
        "a list stands on the few leaves named; every leaf of a book is no list",
    ("lines", "crops"):
        "expensive in time and disk, and written per page by a pass working on "
        "that page; a corpus form is a great many bytes nobody asked for",
    ("reading", "sheets"): "the same as crops",
    ("lines", "numbered"):
        "the same as crops — one composite per page, written by the pass reading "
        "that page. 832 of them is a gigabyte nobody asked for",
    ("reading", "zoom"): "magnifies selected lines *of* a page",
    ("zones", "bands"):
        "one page's rule file, numbered for the agent about to edit it; every "
        "band of the book at once is a table no reviewer reads, and `propose` "
        "already reports the corpus",
    ("zones", "delete"):
        "un-keying the whole ground-truth store must not be one flag away from a "
        "command someone types: it deletes authored work",
    ("train", "mark"):
        "one kind for the whole book is not a ruling anyone means, and a leaf "
        "kind clears every keyed page it names — `zones delete`'s reason",
    ("leaf", "answer"): "the editor's word on leaves they have looked at",
    ("text", "grep"): "with no refs it searches every page: see STAR_WITHOUT_ALL_OK",
    ("reading", "queue"):
        "a batch is what you are about to spend that many agents on, so it is "
        "named page by page and never implied. `--all` here would deal out every "
        "unread page in the corpus to however many readers happened to be "
        "dispatched, and the ones nobody claimed would sit in the queue looking "
        "queued",
    ("reading", "reconcile"):
        "it checks the batch that was just dealt, and the refs are the claim "
        "being made — that THESE pages went out. Reconciling 'everything' cannot "
        "distinguish a page this batch lost from one never sent",
    ("tei", "queue"): "the same as `reading queue`, and for the same reason",
    ("tei", "reconcile"): "the same as `reading reconcile`",
    ("zones", "reconcile"): "the same as `reading reconcile`",
}


def test_a_ref_positional_is_plural_unless_declared_otherwise():
    """`walk_surface` collects only options, hence `walk_positionals`."""
    for key, positionals in walk_positionals(build_parser()).items():
        nargs = positionals.get("ref")
        if nargs is None and "ref" not in positionals:
            continue                       # takes no ref at all
        if key in SINGLE_REF_OK:
            assert nargs is None, \
                f"{key[0]} {key[1]} is listed as single-ref but takes {nargs!r}"
            continue
        assert nargs in ("+", "*"), \
            (f"{key[0]} {key[1]} takes one ref. Make it plural, or add it to "
             f"SINGLE_REF_OK with the reason.")


def test_a_plural_action_has_a_corpus_form_unless_declared_otherwise(parser_surface):
    positionals = walk_positionals(build_parser())
    for key, flags in parser_surface.items():
        if positionals.get(key, {}).get("ref") not in ("+", "*"):
            continue
        if key in NO_ALL_OK:
            assert "--all" not in flags, \
                f"{key[0]} {key[1]} is listed as having no corpus form but has --all"
            continue
        assert "--all" in flags, \
            (f"{key[0]} {key[1]} is plural but has no --all. Add one, or add it "
             f"to NO_ALL_OK with the reason.")


# Actions whose empty invocation is a cheap default and not a sweep of the corpus.
STAR_WITHOUT_ALL_OK = {
    ("verbs", "show"): "lists the action names; touches no store",
    ("text", "grep"): "a search of everything is what it is for, and reads one kept file",
    ("reading", "queue"): "refused without --order, whose no refs is every unread page",
    ("ruling", "review"): "refused: it takes named rows or a --round",
    ("apparatus", "authority"): "lists edition/authorities.json; walks no store",
    ("issue", "edit"):
        "the editor's screen; named nothing it is the list of what is open, a page of the "
        "reading view",
}


def test_a_star_positional_always_has_all():
    """`nargs="*"` and no `--all` is a sweep spelled as an omission."""
    surface = walk_surface(build_parser())
    for key, positionals in walk_positionals(build_parser()).items():
        if key in STAR_WITHOUT_ALL_OK:
            continue
        for name, nargs in positionals.items():
            if nargs == "*":
                assert "--all" in surface[key], \
                    (f"{key[0]} {key[1]}: {name} accepts nothing at all but the "
                     f"action has no --all, so an empty invocation means a sweep "
                     f"nobody asked for")


def test_the_source_flag_is_always_a_closed_set(parser_surface):
    """Never a free path, which is how a check ends up compared against its own input."""
    import click

    from harness.cli._common import _actions

    for (gname, aname), cmd in _actions(build_parser()).items():
        assert "--from" not in {o for p in cmd.params for o in p.opts}, \
            f"{gname} {aname} still carries the retired --from"
        for p in cmd.params:
            if "--store" in p.opts:
                assert isinstance(p.type, click.Choice), \
                    f"{gname} {aname}: --store is not a closed set"
                assert tuple(p.type.choices) == ("gt", "mz"), \
                    f"{gname} {aname}: --store is not the closed pair"


def test_every_flag_that_parses_also_renders_in_help():
    """cloup splits the options for `--help` once, at construction, while click parses
    off `params`: an option added later parses and never shows (`_common.opt`)."""
    import click

    from harness.cli import build_parser
    from harness.cli._common import _actions

    cli = build_parser()
    ctx = click.Context(cli)
    for (gname, aname), cmd in _actions(cli).items():
        shown = {o.name for o in cmd.get_ungrouped_options(ctx)}
        for grp in getattr(cmd, "option_groups", ()):
            shown |= {o.name for o in grp.options}
        for p in cmd.params:
            if isinstance(p, click.Option):
                assert p.name in shown, (
                    f"{gname} {aname}: {p.opts} parses but renders in no "
                    "--help section")


# --- the prose enumerations --------------------------------------------------

REPO = Path(__file__).resolve().parent.parent.parent


def _groups() -> set[str]:
    return set(build_parser().commands)


def test_claude_md_names_every_group():
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines()
                if ln.startswith("**Two tiers: a group, then an action**"))
    # The sentence wraps; take the backticked names from it and the next two.
    idx = text.splitlines().index(line)
    named = set(re.findall(r"`([a-z]+)`",
                           "\n".join(text.splitlines()[idx:idx + 3])))
    missing = _groups() - named
    assert not missing, f"CLAUDE.md's group list omits {sorted(missing)}"


def test_the_readme_names_every_cli_module():
    text = (REPO / "harness" / "README.md").read_text(encoding="utf-8")
    idx = next(i for i, ln in enumerate(text.splitlines())
               if ln.startswith("**`cli/`** —"))
    named = set(re.findall(r"_([a-z]+)",
                           "\n".join(text.splitlines()[idx:idx + 4])))
    # `_common` is shared machinery, not a group; `__init__` matches the glob.
    on_disk = {p.stem.lstrip("_") for p in (REPO / "harness" / "cli").glob("_*.py")
               if p.stem not in ("_common", "__init__")}
    missing = on_disk - named
    assert not missing, f"harness/README.md's cli/ list omits {sorted(missing)}"


def _reports_progress(handler) -> bool:
    """Does this handler open a progress bar, itself or through a helper in its own
    module? One level only: a full walk would find `progress` through `out()`."""
    import inspect

    try:
        src = inspect.getsource(handler)
    except (OSError, TypeError):
        return False
    if "progress(" in src:
        return True
    mod = inspect.getmodule(handler)
    for name in set(re.findall(r"\b(_\w+)\s*\(", src)):
        helper = getattr(mod, name, None)
        if not callable(helper):
            continue
        try:
            if "progress(" in inspect.getsource(helper):
                return True
        except (OSError, TypeError):
            continue
    return False


def test_every_corpus_wide_action_reports_progress():
    """Every action with `--all`, however fast: `render.progress` draws nothing for a
    short run. The exemptions are read out of `VERBS.md`, in both directions."""
    from harness.cli._common import _actions

    text = VERBS_MD.read_text(encoding="utf-8")
    start = text.index(PROGRESS_PARA)
    para = re.sub(r"\s+", " ", text[start:text.index("\n\n", start)])
    m = re.search(r"The exceptions are (.*?)(?:\.|$)", para)
    assert m, ("the progress paragraph no longer names its exceptions — the "
               "exemption list has exactly one home and this is it")
    exempt = set(re.findall(r"`([a-z]+) ([a-z-]+)`", m.group(1)))

    sweeps, reporting = set(), set()
    for (gname, aname), cmd in _actions(build_parser()).items():
        if "all" not in {p.name for p in cmd.params}:
            continue
        sweeps.add((gname, aname))
        handler = getattr(cmd.callback, "_handler", None)
        if handler is not None and _reports_progress(handler):
            reporting.add((gname, aname))
    assert sweeps, "no action declares --all — the parser walk found nothing"
    assert reporting, "no action resolved a handler — the _handler seam is gone"

    silent = sweeps - reporting - exempt
    assert not silent, (
        "these actions take --all — a work-list the corpus's size decides — and "
        f"open no progress bar: {sorted(silent)}. Either instrument them, or "
        "name them among the exceptions in VERBS.md and say why")
    unknown = exempt - sweeps
    assert not unknown, (
        "VERBS.md exempts these from the progress rule and they take no --all, "
        f"so the exemption names nothing: {sorted(unknown)}")
    settled = exempt & reporting
    assert not settled, (
        "VERBS.md exempts these from the progress rule and they now draw a bar "
        f"anyway: {sorted(settled)}. Drop them from the exception list")


def test_the_progress_paragraph_names_every_pooled_action():
    """The paragraph says whether `--jobs` means threads (the raster verbs) or processes
    (the model verbs, capped by free VRAM too), which the parser cannot."""
    from harness.cli._common import _actions

    text = VERBS_MD.read_text(encoding="utf-8")
    start = text.index(JOBS_PARA)
    para = re.sub(r"\s+", " ", text[start:text.index("\n\n", start)])
    named = set(re.findall(r"`([a-z]+) ([a-z-]+)`", para))

    pooled = {(g, a) for (g, a), cmd in _actions(build_parser()).items()
              if "jobs" in {p.name for p in cmd.params}}
    assert pooled, "no action declares --jobs — the parser walk found nothing"

    missing = pooled - named
    assert not missing, (
        "these actions take --jobs and the VERBS.md progress paragraph does not "
        f"name them, so it does not say whether they spawn threads or "
        f"processes: {sorted(missing)}")


def test_the_help_the_reference_and_the_pipeline_go_step_by_step_in_one_order():
    """A command is looked for where its step is, in whichever of the three is open."""
    from harness.cli._common import STEPS
    groups = [g for _, gs in STEPS for g in gs]
    assert list(build_parser().commands) == groups
    text = VERBS_MD.read_text(encoding="utf-8")
    assert re.findall(r"(?m)^## ([a-z]+)$", text) == groups
    for step, gs in STEPS:
        assert f"| {step} | {', '.join(f'`{g}`' for g in gs)} |" in text
    pipeline = (VERBS_MD.parent.parent / "docs/pipeline.md").read_text(encoding="utf-8")
    stages = re.findall(r"(?m)^### (\d+)\. (.+)$", pipeline)
    assert [int(n) for n, _ in stages] == list(range(1, 13))
    assert [int(s.split(".")[0]) for s, _ in STEPS[:-1]] == list(range(1, 13))
    for n, _ in stages:                      # each opens with what to run
        body = pipeline.split(f"\n### {n}. ")[1].split("\n### ")[0]
        assert re.search(r"\*\*(By hand|By rule|With agents|The machine first)", body[:260]), n
