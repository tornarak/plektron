"""`harness agents` — what a dispatched batch paid, read off the transcripts.

It touches no corpus store: it reads Claude Code's own task transcripts, whichever dispatch
loop made them, and DeepSeek Harness's logs of the agents run there.

`usage` says whether the siblings shared a prefix and the ones after the first read it.
`transcript` is what to open when the answer is no, or when a total looks wrong: it walks
one agent request by request and shows what each one added.
"""
from __future__ import annotations

import click

from ..usage import (
    PLANS,
    batch,
    classes,
    cohort_classes,
    cohorts,
    cost,
    elsewhere,
    find_transcripts,
    gone,
    in_cohort,
    preamble,
    project,
    rows,
    transcript,
    warmth,
)
from ._common import (
    action,
    add_all,
    add_jobs,
    arg,
    exclusive,
    group,
    opt,
    out,
    require_exactly_one,
)


def register(cli):
    from ..deepseek import PASSES
    g = group(cli, "agents", "cache telemetry over a dispatched batch — "
              "whether the siblings shared a prefix, and what the fan-out "
              "actually paid for it")

    p = action(g, "usage", run_usage,
               help="per-agent cache reads and writes for the most recent "
               "session's batch, plus the derived verdict. **The opening total "
               "is the diagnostic**: read+write on an agent's first request is "
               "what its context cost to establish whatever the cache did, so "
               "siblings dispatched with identical prompts must open at the "
               "same number. Openings that disagree mean a byte varies ahead "
               "of the shared block, which no launch order fixes. A large "
               "tail write is ordinary by contrast — content behind the prefix "
               "was going to be written anyway. Reports; never gates",
               constraints=(exclusive("all", "session"),))
    opt(p, "--session", default=None,
        help="one session, by slug or id prefix — what tells two concurrent "
             "sessions apart when both are dispatching")
    add_all(p, "session this project has transcripts for, not just the newest")
    opt(p, "--since", default=None,
        help="only agents whose first request sorts at or after this "
             "(ISO date or stamp) [no window]")
    opt(p, "--tasks", type=str, default=None,
        help="the task-transcript directory [the newest session for --root's "
             "project that has any]")
    opt(p, "--plan", type=click.Choice(sorted(PLANS)), default=None,
        help="impute money as well as credits, against this subscription's "
             "published allowance — adds pct_5h, pct_week and usd to the cost "
             "section [credits only]")


    p = action(g, "batch", run_batch,
               help="send a queue of pages to DeepSeek, a page an agent, or a round's names, a "
               "batch an agent: the queue `zones queue`, `reading queue`, `ruling queue` or `issue queue` "
               "wrote, the same agent file and the same guard. Without --commit it says what that should cost, by what such pages "
               "have cost, and sends nothing. A page comes home as it ends, if its agent "
               "stopped by itself and the work is whole; any other stays on the queue for "
               "a Claude agent")
    arg(p, "what", type=click.Choice(PASSES), metavar="PASS")
    opt(p, "--commit", is_flag=True,
        help="send them, and bring the work home into review/PP-NNN/; an estimate only "
             "otherwise")
    opt(p, "--round", "round_", default="", metavar="ROUND",
        help="with `entry` and `issues`, and only there: the round `ruling queue --agent entry` "
             "or `issue queue` queued")
    add_jobs(p, help="how many agents at once [config/deepseek.json's]")

    p = action(g, "spent", run_spent,
               help="what DeepSeek has cost this book, by pass and in all, failed tries "
               "counted, off data/agent_runs.jsonl. Claude's agents are `agents usage`'s")
    opt(p, "--pages", is_flag=True, help="a row a page as well, the dearest first")

    p = action(g, "transcript", run_transcript,
               help="one named agent's requests, and what each one added to "
               "its context. **`added` is the column**: a request's whole "
               "context is `in + read + write`, so the difference between "
               "consecutive requests is what arrived between them — a tool "
               "result, a raster, a message. Reading down it catches a "
               "duplicated block, which no per-agent total can: a contract "
               "re-injected on resume showed up as +14,916 on request 2 of "
               "three separate readers, identical to the token. Request 1 has "
               "no predecessor, so its `added` is the opening itself. **`added` "
               "splits into `reply` and `result`** — the agent's own output, "
               "which stays in context, and what its tool actually returned — "
               "and a `classes` breakdown follows the requests, so the same "
               "decomposition can be read whole. Reports; never gates"
               "\n\nAGENT: an agent id, or the leading characters of one — "
               "what the `usage` table prints. `--cohort` takes a whole batch "
               "instead, by the id `usage` numbers it with.",
               constraints=(require_exactly_one("agents", "cohort"),))
    arg(p, "agents", nargs=-1, required=False, metavar="AGENT")
    opt(p, "--cohort", default=None, metavar="ID",
        help="every agent of one cohort — a batch, as `usage` groups it (c1, "
             "c2, …). The way to ask a question about a fan-out rather than "
             "about one of its readers")
    opt(p, "--session", default=None,
        help="one session, by slug or id prefix — scopes --cohort, whose ids "
             "are relative to the agents in view")
    add_all(p, "session this project has transcripts for, not just the newest — "
               "scopes --cohort")
    opt(p, "--tasks", type=str, default=None,
        help="the task-transcript directory [the newest session for --root's "
             "project that has any]")


def run_batch(a) -> int:
    from ..agent_batch import ROUNDS, Batch, estimate, pass_of, to_send
    from ..deepseek import DeepSeekError
    from ..dispatch import Unready
    from ..rounds import NoRound
    if (a.what in ROUNDS) != bool(a.round_):
        raise click.UsageError("--round names the round of `entry`, `words` or `issues`, and of no other pass")
    try:
        if a.jobs is not None and a.jobs < 1:
            raise click.UsageError("--jobs is how many agents at once: 1 or more")
        refs = to_send(pass_of(a.what, a.round_), a.root)
        if not refs:
            raise click.ClickException(
                f"no batch of {a.round_} waits: `{ROUNDS[a.what]} reconcile {a.round_}` says who "
                "has them"
                if a.round_ else
                f"no page waits on the {a.what} queue: `harness {a.what} queue PP-NNN …` first")
        out(a, estimate(a.what, len(refs), a.root), name="estimate")
        if not a.commit:
            click.echo("nothing sent: --commit sends them", err=True)
            return 0
        got = Batch(a.what, a.root, a.jobs, say=lambda s: click.echo(s, err=True),
                    round_=a.round_).run()
    except (DeepSeekError, Unready, NoRound) as e:
        raise click.ClickException(str(e)) from None
    left = [r for r in got["pages"] if r["state"] != "home"]
    out(a, {"sent": len(refs), "home": len(refs) - len(left), "left": len(left),
            "usd": got["usd"], "stopped": got["stopped"]}, name="batch", heading=True)
    if left:
        out(a, left, name="left", heading=True)
        click.echo("what is left is on the queue still, for Claude's agents", err=True)
    return 1 if left else 0


def run_spent(a) -> int:
    from ..agent_batch import costs, runs
    out(a, costs(a.root), name="spent")
    if a.pages:
        by: dict = {}
        for r in runs(a.root):
            x = by.setdefault((r["ref"], r["pass"]), {"ref": r["ref"], "pass": r["pass"],
                                                      "sessions": 0, "usd": 0.0, "home": False})
            x["sessions"] += 1
            x["usd"] = round(x["usd"] + r["usd"], 4)
            x["home"] |= r["home"]
        out(a, sorted(by.values(), key=lambda x: -x["usd"]), name="pages", heading=True)
    return 0


def run_transcript(a) -> int:
    from pathlib import Path
    tasks = Path(a.tasks) if a.tasks else None
    if a.cohort:
        # The walk `batch` already took to group the agents, never a second reading.
        _, agents = batch(a.root, tasks, session=a.session, all_=a.all)
        walk = [r for m in in_cohort(agents, a.cohort) for r in m["walk"]]
    else:
        paths = find_transcripts(a.root, list(a.agents), tasks)
        walk = [t for p in paths for t in transcript(p)]
    out(a, walk, name="transcript")
    out(a, classes(walk), name="classes", heading=True)
    return 0


def run_usage(a) -> int:
    from pathlib import Path
    dirs, agents = batch(a.root, Path(a.tasks) if a.tasks else None,
                         session=a.session, since=a.since, all_=a.all)
    # The sessions the agents came from, never `len(dirs)`, which is how many were
    # *searched*.
    named = sorted({x["session"] for x in agents})
    out(a, [{"project": project(a.root).name,
             "session": ", ".join(named) or "—",
             "sessions": len(named),
             "types": ", ".join(sorted({x["type"] for x in agents if x["type"]})) or "—",
             "agents": len(agents),
             "gone": gone(dirs, agents, a.session),
             "unmetered": sum(x["unmetered"] for x in agents)}], name="scope")
    if others := elsewhere(a.root, dirs, Path(a.tasks) if a.tasks else None):
        out(a, others, name="also_dispatching", heading=True)
    out(a, rows(agents), name="agents", heading=True)
    out(a, preamble(agents), name="preamble", heading=True)
    out(a, cohorts(agents), name="cohorts", heading=True)
    out(a, cohort_classes(agents), name="classes", heading=True)
    out(a, cost(agents, a.plan), name="cost", heading=True)
    out(a, warmth(agents), name="warmth", heading=True)
    return 0
