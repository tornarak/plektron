"""Cache telemetry over a dispatch batch — what the fan-out actually paid.

Read off the agents' transcripts, which record `cache_read_input_tokens` and
`cache_creation_input_tokens` per request. A batch is cheap only if the siblings share a
prefix.

**The diagnostic is the opening total, not the saving.** An agent's first request costs
`read + write` whatever the cache did, so agents dispatched with identical prompts
*must* open at the same number. Where openings differ, some byte varies ahead of the
shared block, the whole block is paid for per agent, and no launch order will fix it.

What comes *behind* the shared prefix (replies, the page block, rasters) is free to vary
and would be written anyway. So a large tail write is ordinary and a disagreeing opening
is a defect, and the report never sums the two.

An agent run on DeepSeek Harness is read off that program's own logs (`dsh.py`), into the
same tables.

Nothing here gates.
"""
from __future__ import annotations

import json
import math
import re
from datetime import UTC, datetime, timedelta, timezone
from hashlib import sha1
from pathlib import Path

from . import dsh

# Seconds per cache tier. Which one a write bought is read off the request
# (`usage.cache_creation`), not assumed.
TTLS = {"5m": 300, "1h": 3600}
TTL = TTLS["5m"]  # the fallback when a scope wrote nothing and so named no tier

# **Every figure in this file is tokens, measured, except the preamble's per-turn size,
# which is characters.** A transcript counts tokens per request, never per message, and
# every preamble turn arrives before the first request, so there is nothing to diff one
# against. Never convert with a guessed characters-per-token divisor: comparing two real
# batches gave a negative one, because the memory index in the system prompt had grown.

#: Credits per token, as published at https://she-llac.com/claude-limits:
#: `credits = ceil(input x input_rate + output x output_rate)`, and on a subscription
#: **cache reads charge nothing while cache writes charge the ordinary input rate**. So
#: never add the `read` and `write` columns into one total.
#:
#: The published rates are all fifteenths: the table holds the numerators.
CREDIT_DENOM = 15
FAMILY_RATES: dict[str, tuple[int, int]] = {
    "haiku": (2, 10),
    "sonnet": (6, 30),
    "opus": (10, 50),
}

#: What a plan buys, same source. `usd` is the list price **per month**; a run's money
#: figure is its share of the *weekly* allowance, so convert at 12/52, not 1/4.
PLANS: dict[str, tuple[int, int, int]] = {
    #        5-hour,     weekly,     usd/month
    "pro":   (550_000, 5_000_000, 20),
    "max5":  (3_300_000, 41_666_700, 100),
    "max20": (11_000_000, 83_333_300, 200),
}


#: Dollars per million tokens, `(input, cached input, output)`, for a model paid for by the
#: token: https://fireworks.ai/pricing, 2026-12-30. The whole name, since the date and the
#: tier in it each change the price.
PRICES: dict[str, tuple[float, float, float]] = {
    "deepseek-v4p1-flash-1214":           (0.15, 0.003, 0.60),
    "deepseek-v4p1-flash-1214-flex":      (0.075, 0.0, 0.60),
    "deepseek-v4p1-flash-1214-spot":      (0.075, 0.0015, 0.30),
    "deepseek-v4p1-flash-1214-flex-spot": (0.0375, 0.0, 0.30),
    "deepseek-v4p1-flash-1214-ultrafast": (0.375, 0.0075, 1.50),
}


def rates(model: str) -> tuple[float, float] | None:
    """`(input, output)` credits per token for `model`, or None if unrecognised.

    **None rather than a default**, and the caller must carry the None through to the
    report: a guessed rate would be a plausible number nothing downstream re-opens.
    Matching is on the family substring of what the transcript recorded
    (`haiku-4-5-20251001`), so a new family reports itself as unpriced.
    """
    for family, (rin, rout) in FAMILY_RATES.items():
        if family in model:
            return rin / CREDIT_DENOM, rout / CREDIT_DENOM
    return None


def project(root: Path) -> Path:
    """The repository `root` sits in, or `root` itself outside one.

    Transcripts are filed by *project* directory, not by cwd, so this group alone climbs:
    a run from a subdirectory must find the same session a run from the top does.
    """
    root = root.resolve()
    for d in (root, *root.parents):
        if (d / ".git").exists():
            return d
    return root


def _slug(root: Path) -> str:
    """The session-directory name Claude Code derives from a project path."""
    return re.sub(r"[/_]", "-", str(project(root)))


def _outputs(d: Path) -> list[Path]:
    """The `*.output` files of a task directory whose transcript is still there. The links
    outlive what they point at: Claude Code clears old transcripts and leaves them."""
    return [f for f in d.glob("*.output") if f.exists()]


def _newest(d: Path) -> float:
    return max((f.stat().st_mtime for f in (*_outputs(d), *dsh.logs(d))), default=0)


def find_tasks(root: Path, tasks: Path | None = None) -> list[Path]:
    """Every task-transcript directory for `root`'s project, newest last, and every folder
    of DSH's that holds agents run in it.

    Newest *by transcript*, not by directory mtime: a session that never dispatched
    anything has a `tasks/` dir too.
    """
    if tasks is not None:
        if not tasks.is_dir():
            raise FileNotFoundError(f"no such directory: {tasks}")
        return [tasks]
    cands = [(_newest(d), d)
             for d in (*Path("/tmp").glob(f"claude-*/{_slug(root)}/*/tasks"),
                       *dsh.folders(project(root)))]
    live = sorted((m, d) for m, d in cands if m)
    if not live:
        raise FileNotFoundError(
            f"no task transcripts for {project(root)} — looked in "
            f"/tmp/claude-*/{_slug(root)}/*/tasks and {dsh.store()}. "
            "Name one with --tasks.")
    return [d for _, d in live]


# **The classes a request's growth can belong to**, in the order the breakdown prints them
# when tokens tie. Named for *what arrived*, not for which tool asked.
#
# A `refused` call never ran (the guard hook stopped it), so its tokens bought nothing. A
# `failed` one ran and exited non-zero, which includes a gate doing its job (`reading
# check`) and is not waste. Never fold the two together.
#
# `mixed` is a request that made calls of more than one class: what came back is one figure,
# and nothing in the record divides it.
CLASSES = ("opening", "raster", "text", "command", "write", "refused", "failed",
           "mixed", "message", "none")


def _outcome(result) -> str:
    """Whether the tool result that came back was refused, failed, or ordinary.

    A refusal arrives as a bare string, `Error: PreToolUse:Bash hook error: ...`, and a
    non-zero exit as `Error: Exit code N`; anything that worked is a dict. Match the
    prefix, never the guard's prose, which is edited often.
    """
    if not isinstance(result, str) or not result.startswith("Error:"):
        return ""
    return "refused" if "PreToolUse" in result[:40] else "failed"


def _text(rec: dict) -> str:
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, list):
        return " ".join(c.get("text", "") for c in content
                        if isinstance(c, dict) and c.get("type") == "text")
    return str(content or "")


def _label(rec: dict) -> str:
    """A one-line description of the task: the first non-empty line of its opening
    prompt, since no field carries the dispatcher's `description`. Two agents of a cohort
    showing the same label is the shared prefix, not a collision."""
    text = _text(rec)
    # A preloaded skill arrives as a user turn opening with its own name.
    if m := re.search(r"<command-name>([^<]+)</command-name>", text):
        return f"skill: {m.group(1)}"
    for line in text.splitlines():
        if line.strip():
            return re.sub(r"[`*]", "", line.strip())[:48]
    return ""


def _read(path: Path) -> tuple[list[dict], dict]:
    """One transcript's assistant requests, in order, plus its provenance.

    Read line by line and filtered before parsing: a transcript carries whole rasters as
    base64.
    """
    if dsh.is_log(path):
        return dsh.read(path)
    # **Keyed by `requestId`, last event wins.** A request emits several usage records as
    # it streams, the early ones with a partial `output_tokens`, so never count lines.
    by_id: dict[str, dict] = {}
    order: list[str] = []
    meta: dict = {"pre": [], "refused": 0}
    # A shell command's output lies beside the transcripts, and may be cut inside a letter:
    # it holds no request, and must not stop the report.
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            # Three fields are worth parsing a line for: the usage block, a user turn,
            # and a tool result. `"role":"user"` matches only while the runtime writes
            # compact JSON, so `toolUseResult` is named on its own.
            if ('"cache_read_input_tokens"' not in line
                    and '"role":"user"' not in line
                    and '"toolUseResult"' not in line):
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "session" not in meta:
                meta |= {"session": rec.get("slug") or rec.get("sessionId", "")[:8],
                         "sid": rec.get("sessionId", ""),
                         "branch": rec.get("gitBranch", "")}
            # `attributionAgent` names the agent type. It appears on assistant records
            # only, so it is picked up wherever it first shows.
            for k, field in (("type", "attributionAgent"), ("effort", "effort")):
                if not meta.get(k) and rec.get(field):
                    meta[k] = rec[field]
            # A tool result's fate is filed against the call it answers, by id, and where the
            # record names none against the last request's last call: the result cannot arrive
            # before that request's last usage record. `_klass` reads it for the next
            # request's growth.
            if rec.get("type") == "user" and "toolUseResult" in rec:
                fate = _outcome(rec["toolUseResult"])
                meta["refused"] += fate == "refused"
                if order:
                    calls = by_id[order[-1]]["calls"]
                    ids = {b.get("tool_use_id") for b in _blocks(rec)} - {None}
                    if not calls:
                        calls.append(call("", ""))
                    next((c for r in by_id.values() for c in r["calls"] if c["id"] in ids),
                         calls[-1])["outcome"] = fate
                continue
            # Messages sent *to* the agent, not results coming back to it: a tool result
            # is a user-role record too. The system prompt is not in the transcript, so
            # it can only be inferred and must never be reported as read.
            if (rec.get("type") == "user" and "toolUseResult" not in rec
                    and (text := _text(rec).strip())
                    and not text.startswith("[Image:")):
                # `after` is how many requests had been sent when this message arrived.
                # Only requests are token-counted, so messages sharing a value cannot be
                # sized apart.
                meta["pre"].append({"chars": len(text), "label": _label(rec),
                                    "after": len(order),
                                    "hash": sha1(text.encode()).hexdigest()[:8]})
                if "task" not in meta:
                    meta["task"] = meta["pre"][0]["label"]
            u = (rec.get("message") or {}).get("usage")
            if not u:
                continue
            # The calls this request made: their results are what the next request's growth is
            # made of. A record holds one block of a reply, so they gather over its records.
            calls = by_id.get(rec.get("requestId"), {}).get("calls", [])
            for blk in _blocks(rec):
                if blk.get("type") == "tool_use":
                    inp = blk.get("input") or {}
                    c = call(blk.get("name", ""),
                             Path(inp["file_path"]).name if inp.get("file_path")
                             else str(inp.get("command", ""))[:60], blk.get("id", ""))
                    if not (c["id"] and any(c["id"] == x["id"] for x in calls)):
                        calls = [*calls, c]
            tiers = u.get("cache_creation") or {}
            rid = rec.get("requestId") or f"_{len(order)}"
            if rid not in by_id:
                order.append(rid)
            by_id[rid] = {
                "in": u.get("input_tokens", 0),
                "read": u.get("cache_read_input_tokens", 0),
                "write": u.get("cache_creation_input_tokens", 0),
                "tier": ("1h" if tiers.get("ephemeral_1h_input_tokens")
                         else "5m" if tiers.get("ephemeral_5m_input_tokens") else ""),
                "out": u.get("output_tokens", 0),
                "model": rec.get("model") or (rec.get("message") or {}).get("model", ""),
                "at": rec.get("timestamp", ""),
                "calls": calls,
            }
    return [by_id[r] for r in order], meta


RASTER = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def call(tool: str, detail: str, ident: str = "") -> dict:
    """One tool call of a request, as both readers of a transcript record it. `outcome` is
    `refused`, `failed`, or empty."""
    return {"tool": tool, "detail": detail, "id": ident, "outcome": ""}


def _blocks(rec: dict) -> list[dict]:
    content = (rec.get("message") or {}).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _arrival(prev: dict | None) -> tuple[str, str]:
    """What arrived between the previous request and this one, and from where, named off
    the tools the previous request called."""
    if prev is None:
        return "system prompt + preamble", ""
    calls = prev["calls"]
    if len(calls) > 1:
        return f"{len(calls)} calls", "; ".join(c["detail"] for c in calls)[:120]
    tool, detail = (calls[0]["tool"], calls[0]["detail"]) if calls else ("", "")
    if not tool:
        return "reply, no tool called", ""
    if tool == "Read":
        kind = "read raster" if detail.lower().endswith(RASTER) else "read text"
        return kind, detail
    if tool in ("Write", "Edit"):
        return f"{tool.lower()} file", detail
    if tool == "Bash":
        return "ran command", detail
    return tool.lower(), detail


def _klass(prev: dict | None) -> str:
    """Which class the growth after `prev` belongs to.

    Keyed on the *previous* request, as `_arrival` is: the growth is that request's
    results. Calls of one class are that class, and of several `mixed`.
    """
    if prev is None:
        return "opening"
    kinds = {_kind(c) for c in prev["calls"]} or {"none"}
    return kinds.pop() if len(kinds) == 1 else "mixed"


def _kind(c: dict) -> str:
    """A call's class. A fate, refused or failed, outranks the tool."""
    if c["outcome"]:
        return c["outcome"]
    tool, detail = c["tool"], c["detail"]
    if not tool:
        return "none"
    if tool == "Read":
        return "raster" if detail.lower().endswith(RASTER) else "text"
    if tool in ("Write", "Edit"):
        return "write"
    if tool == "Bash":
        return "command"
    return "message"


def _walk(reqs: list[dict], agent: str = "", atype: str = "") -> list[dict]:
    """One agent's requests with their growth decomposed into reply and result.

    What arrives between two requests (`added`) is the agent's own reply, which stays in
    context, plus whatever its tool returned (`result`). The reply's size is recorded
    (`output_tokens` on the earlier request), so the subtraction is exact: two readers
    refused an identical `ls` after replies of 4,843 and 4,634 tokens both came out at
    138. `added` alone makes a long reply before a cheap call look like a dear call.

    `result` is left signed. Never clamp it: a negative means the decomposition does not
    hold for that request.
    """
    out, prev_ctx, prev = [], 0, None
    for i, r in enumerate(reqs, 1):
        ctx = r["in"] + r["read"] + r["write"]
        note, detail = _arrival(prev)
        added = ctx if i == 1 else ctx - prev_ctx
        reply = prev["out"] if prev else 0
        out.append({
            "agent": agent,
            "type": atype,
            "req": i,
            # Paid for (`write`, by that amount) or served free from cache.
            "via": "read" if not r["write"] else "write",
            "read": r["read"],
            "write": r["write"],
            "ctx": ctx,
            "added": added,
            "reply": reply,
            "result": added - reply,
            "class": _klass(prev),
            "out": r["out"],
            "note": note,
            "detail": detail,
        })
        prev_ctx, prev = ctx, r
    return out


def _requests(path: Path) -> list[dict]:
    return _read(path)[0]


def _transcripts(d: Path) -> list[Path]:
    """The agent transcripts in one directory, under either name they go by.

    An Agent-tool dispatch leaves `tasks/<id>.output`, a symlink to
    `subagents/agent-<id>.jsonl`; a Workflow run leaves only the latter, under
    `subagents/workflows/<run>/`, with no link in `tasks/`. Same bytes, one parser. A
    folder of DSH's holds a directory an agent.
    """
    return sorted([*_outputs(d), *d.glob("agent-*.jsonl"), *dsh.logs(d)])


def gone(dirs: list[Path], agents: list[dict], session: str | None = None) -> int:
    """How many agents in scope have lost their transcript, so that a total never passes for
    the whole. Under a session, those of its own directory, which is named by its id."""
    ours = {a["sid"] for a in agents}
    return sum(not f.exists() for d in dirs
               if session is None or d.parent.name.startswith(session) or d.parent.name in ours
               for f in d.glob("*.output"))


def _ident(path: Path) -> str:
    if dsh.is_log(path):
        return dsh.ident(path)
    return path.stem.removeprefix("agent-")


def _agent(path: Path) -> dict | None:
    reqs, meta = _read(path)
    if not reqs:
        return None
    first = reqs[0]
    # A cache the provider keeps by itself works in blocks, so an agent that found the whole
    # prefix there still pays for the piece after the last one.
    warm = bool(first["read"]) and (first["read"] > first["write"] if meta.get("auto_cache")
                                    else not first["write"])
    return {
        "session": meta.get("session", ""),
        "sid": meta.get("sid", ""),
        "agent": _ident(path)[:8],
        "type": meta.get("type", ""),
        "task": meta.get("task", "")[:32],
        "pre": meta["pre"],
        "model": first["model"].removeprefix("claude-"),
        "effort": meta.get("effort", ""),
        # The tier this agent's writes bought. Empty when it wrote nothing.
        "ttl": next((r["tier"] for r in reqs if r["tier"]), ""),
        "reqs": len(reqs),
        # read+write on the first request: what the context cost to establish,
        # independent of what the cache did with it.
        "opening": first["read"] + first["write"],
        "opened": "warm" if warm else "COLD",
        "tail": sum(r["write"] for r in reqs[1:]),
        # What the agent carried at the end: its last request's whole input, which is the
        # figure the *harness* reports per agent (within ~0.6%, see VERBS.md). Never a
        # sum over requests: each re-sends the context.
        "ctx": reqs[-1]["in"] + reqs[-1]["read"] + reqs[-1]["write"],
        # Every request's whole context, so `turns` can difference them.
        "ctxs": [r["in"] + r["read"] + r["write"] for r in reqs],
        # Tokens this agent read that it would have written had it gone first.
        # Zero for the cold one, which had to write them for the others.
        "saved": first["read"] if warm else 0,
        "out": sum(r["out"] for r in reqs),
        # What the agent was charged input for: `in` (neither cached nor served from
        # cache) and `write`, billed at one rate. `read` is free on a subscription.
        "billed_in": sum(r["in"] + r["write"] for r in reqs),
        "read": sum(r["read"] for r in reqs),
        # Calls the guard stopped, every one, where a class counts the requests they ended.
        "refused": meta["refused"],
        # Replies the log gives no token count for: the totals are short by them.
        "unmetered": meta.get("unmetered", 0),
        "auto_cache": meta.get("auto_cache", False),
        # The decomposed requests, kept so a cohort's breakdown is its members' joined.
        "walk": _walk(reqs, _ident(path)[:8], meta.get("type", "")),
        "first": min(r["at"] for r in reqs),
        "last": max(r["at"] for r in reqs),
    }


RELATIVE = re.compile(r"^(\d+)([smhd])$")
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def since_stamp(spec: str, *, tz: timezone | None = UTC) -> str:
    """`--since` as a comparable stamp: `5m`/`2h`/`1d`, or an ISO date or time.

    An unparseable value raises ValueError. It must: comparison is lexicographic, and a
    raw `5m` sorts after every ISO stamp, which would answer with an empty table.

    Returned without a trailing `Z` on purpose: transcript stamps carry fractional
    seconds, and `...:00Z` sorts *after* `...:00.5Z`, which would drop a record inside
    the window.

    **`tz` names the clock the store being filtered writes in**: a task transcript stamps
    UTC with a `Z`, `decision.json` local time with an offset
    (`2026-07-31T16:19:04-0400`), and a duration resolved in the wrong one silently moves
    the window. `tz=None` gives local wall-clock time. Absolute dates pass through either
    way.
    """
    spec = spec.strip()
    if m := RELATIVE.match(spec):
        ago = timedelta(seconds=int(m.group(1)) * UNITS[m.group(2)])
        return (datetime.now(tz) - ago).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        return datetime.fromisoformat(spec.removesuffix("Z")).isoformat()
    except ValueError:
        raise ValueError(
            f"--since {spec!r} is neither a duration nor a date. Use a relative"
            " form (30s, 5m, 2h, 1d) or an ISO date or stamp"
            " (2026-08-04, 2026-08-04T21:45)") from None


def _age(stamp: str) -> float | None:
    try:
        return (datetime.now(UTC) - datetime.fromisoformat(stamp)).total_seconds()
    except ValueError:
        return None


def batch(root: Path, tasks: Path | None = None, *, session: str | None = None,
          since: str | None = None, all_: bool = False) -> tuple[list[Path], list[dict]]:
    """The agents to report on, newest last, with the directories they came from.

    Scope is the newest session by default, every session under `--all`, and one named
    session under `--session`, which matches the slug or the id, by prefix.

    `--since` sorts ISO stamps lexicographically, as `reading corrections` does. An agent with
    no stamp is **kept**, its `first` blank, never dropped.
    """
    found = find_tasks(root, tasks)
    dirs = found
    if not all_ and tasks is None and session is None:
        dirs = dirs[-1:]
    # Ordered by when each agent OPENED, not when it finished: launch order decides which
    # one wrote the shared prefix.
    agents = sorted((a for d in dirs for f in _transcripts(d)
                     if (a := _agent(f))), key=lambda a: a["first"])
    # **One session, one label.** A session gains its slug partway through, so its earlier
    # transcripts carry the bare id. The slug wins wherever any agent carries it, and
    # `--session` matches the label or the id.
    label = {}
    for a in agents:
        if a["sid"] and (a["sid"] not in label or a["session"] != a["sid"][:8]):
            label[a["sid"]] = a["session"]
    for a in agents:
        a["session"] = label.get(a["sid"], a["session"])
    if session:
        agents = [a for a in agents
                  if a["session"].startswith(session) or a["sid"].startswith(session)]
    if since:
        cut = since_stamp(since)
        agents = [a for a in agents if not a["first"] or a["first"] >= cut]
    return dirs, agents


def elsewhere(root: Path, dirs: list[Path], tasks: Path | None = None,
              window: int = TTLS["5m"]) -> list[dict]:
    """Sessions dispatching right now that the current scope does NOT cover.

    The default scope is the newest session, and with two batches out at once (the
    Bogoras and Moll passes run from different sessions) that is a coin flip, so the
    scope names what it excluded while that is still plausibly live. The window is the
    subagent cache TTL. Choosing the other with `--session` is left to the human.
    """
    if tasks is not None:
        return []
    now = datetime.now(UTC).timestamp()
    scoped = {d.resolve() for d in dirs}
    out = []
    for d in find_tasks(root, None):
        if d.resolve() in scoped:
            continue
        age = now - _newest(d)
        if age <= window:
            # `d.parent.name` is the session id, which is exactly what
            # `--session` matches on by prefix.
            runs = dsh.logs(d)
            out.append({"session": _read(runs[0])[1]["session"] if runs else d.parent.name[:8],
                        "quiet_for_s": int(age), "agents": len(_outputs(d)) + len(runs)})
    return sorted(out, key=lambda r: r["quiet_for_s"])


def find_transcripts(root: Path, idents: list[str],
                     tasks: Path | None = None) -> list[Path]:
    """Transcripts whose agent id starts with one of `idents`.

    Prefixes, because the `agents` table prints eight characters of the id. An ident that
    matches nothing raises: a typo must not read as an agent that never ran.
    """
    found: dict[str, Path] = {}
    dirs = find_tasks(root, tasks)
    for d in dirs:
        for f in _transcripts(d):
            for ident in idents:
                if _ident(f).startswith(ident):
                    found[_ident(f)] = f
    if missing := [i for i in idents
                   if not any(s.startswith(i) for s in found)]:
        if lost := [i for i in missing if any(f.is_symlink() for d in dirs
                                              for f in d.glob(f"{i}*.output"))]:
            raise ValueError(f"{', '.join(lost)} ran, and its transcript has been cleaned away")
        raise ValueError(f"no transcript for {', '.join(missing)} — "
                         "`agents usage` lists the ids this project has")
    return [found[k] for k in sorted(found)]


def transcript(path: Path) -> list[dict]:
    """One transcript, request by request, with what each one added.

    **The column that matters is `added`** (`_walk`): reading down it catches a block
    loaded twice, the same large number on request 2 of every reader. Request 1's `added`
    is the opening itself, the system prompt and the whole preamble in one sum.
    """
    reqs, meta = _read(path)
    return _walk(reqs, _ident(path)[:8], meta.get("type", ""))


def classes(walk: list[dict], scope: str = "") -> list[dict]:
    """What a context is made of, by class, largest first, with an `ALL` row.

    Every request's `result` belongs to exactly one class, and `pct` is a class's share
    of their sum, which the `ALL` row carries.

    `reply` is a column rather than a class: every request has one and it belongs to no
    tool. `calls` counts requests, not tool invocations, since the turn budget is
    denominated in requests.
    """
    agg: dict[str, dict] = {}
    for r in walk:
        a = agg.setdefault(r["class"], {"calls": 0, "tokens": 0, "reply": 0, "max": 0})
        a["calls"] += 1
        a["tokens"] += r["result"]
        a["reply"] += r["reply"]
        a["max"] = max(a["max"], r["result"])
    total = sum(a["tokens"] for a in agg.values())
    rows_ = [{**({"scope": scope} if scope else {}),
              "class": k,
              "calls": a["calls"],
              "tokens": a["tokens"],
              "pct": f"{a['tokens'] / total:.1%}" if total else "n/a",
              "mean": a["tokens"] // a["calls"],
              "max": a["max"],
              "reply": a["reply"]}
             for k, a in agg.items()]
    rows_.sort(key=lambda r: (-r["tokens"], CLASSES.index(r["class"])
                              if r["class"] in CLASSES else 99))
    if rows_:
        rows_.append({**({"scope": scope} if scope else {}),
                      "class": "ALL", "calls": sum(r["calls"] for r in rows_),
                      "tokens": total, "pct": "100.0%",
                      "mean": total // max(1, sum(r["calls"] for r in rows_)),
                      "max": max(r["max"] for r in rows_),
                      "reply": sum(r["reply"] for r in rows_)})
    return rows_


def _cohort_key(a: dict) -> tuple[str, str, int]:
    """What decides two agents could have shared a prefix: type, model, opening."""
    return (a["type"], a["model"], a["opening"])


def cohort_ids(agents: list[dict]) -> dict[tuple[str, str, int], str]:
    """`c1`, `c2`, … over the cohorts in scope, oldest batch first.

    What `--cohort` takes. Ordered by when the cohort last spoke, as `cohorts` prints
    them. Scope-relative: the ids describe this invocation's grouping, and nothing should
    store one.

    Ties are broken on the key itself: a set's iteration order moves with the hash seed,
    and the same transcripts must number the same batches alike on every run.
    """
    keys = sorted({_cohort_key(a) for a in agents},
                  key=lambda k: (max(a["last"] for a in agents
                                     if _cohort_key(a) == k), k))
    return {k: f"c{i}" for i, k in enumerate(keys, 1)}


def cohort_classes(agents: list[dict]) -> list[dict]:
    """The class breakdown per cohort: a whole batch's context, pooled and decomposed.
    `transcript` is the per-agent view."""
    ids = cohort_ids(agents)
    out_rows = []
    for key, cid in sorted(ids.items(), key=lambda kv: kv[1]):
        members = [a for a in agents if _cohort_key(a) == key]
        out_rows += classes([r for a in members for r in a["walk"]], scope=cid)
    return out_rows


def in_cohort(agents: list[dict], want: str) -> list[dict]:
    """The agents of cohort `want`, or a ValueError naming the ones there are."""
    ids = cohort_ids(agents)
    members = [a for a in agents if ids[_cohort_key(a)] == want]
    if not members:
        raise ValueError(
            f"no cohort {want!r} in scope — `agents usage` numbers them "
            f"{', '.join(sorted(set(ids.values()))) or '(none)'}")
    return members


def rows(agents: list[dict]) -> list[dict]:
    """The per-agent table.

    `pre`, `ctxs` and `walk` are dropped: a list-valued field degrades TOON to the
    verbose nested form. `auto_cache` is `warmth`'s. The order is `batch`'s, by `first`: who opened first is who paid
    for the prefix.
    """
    ids = cohort_ids(agents)
    return [{"cohort": ids[_cohort_key(a)],
             **{k: v for k, v in a.items() if k not in ("pre", "ctxs", "walk", "auto_cache")}}
            for a in agents]


def preamble(agents: list[dict]) -> list[dict]:
    """The user turns ahead of the first reply, one row per turn position.

    The cohort table says that openings disagree; this says *which turn* does. A prefix
    ends at the first differing byte, so the first turn with more than one variant costs
    everything after it.

    `variants` counts distinct content, not distinct agents: one variant across six
    agents is the shared case, and the only shape that caches.
    """
    if not agents:
        return []
    # Grouped by agent type: two types have different standing instructions and were
    # never candidates to share a prefix.
    out_rows = []
    for atype, members in _by_type(agents).items():
        for i in range(max(len(a["pre"]) for a in members)):
            turns = [a["pre"][i] for a in members if len(a["pre"]) > i]
            variants = {t["hash"] for t in turns}
            out_rows.append({
                "type": atype,
                "turn": i + 1,
                "label": turns[0]["label"],
                "agents": len(turns),
                "variants": len(variants),
                # Tokens, measured, or a dash; never a chars/4 estimate. The growth
                # includes the preceding reply, so this is "added since the last
                # request" and not "this message".
                "tokens": _turn_tokens(members, i),
                "shared": "yes" if len(variants) == 1 and len(turns) > 1
                          else "n/a" if len(turns) == 1 else "NO",
            })
    return out_rows


def _turn_tokens(members: list[dict], i: int) -> str:
    """Turn `i`'s size in tokens across `members`, or `-` where it is not one.

    The growth from one request's context to the next belongs to a single message only
    when a single message arrived; otherwise it is a sum nothing in the record divides.
    The first block always is one, since the system prompt is in it.
    """
    deltas = []
    for a in members:
        if len(a["pre"]) <= i:
            continue
        after = a["pre"][i]["after"]
        # Shares its request with another message, or is the opening block.
        if after == 0 or sum(1 for t in a["pre"] if t["after"] == after) > 1:
            return "-"
        if after >= len(a["ctxs"]):
            return "-"
        deltas.append(a["ctxs"][after] - a["ctxs"][after - 1])
    if not deltas:
        return "-"
    lo, hi = min(deltas), max(deltas)
    return f"{lo:+}" if lo == hi else f"{lo:+}..{hi:+}"


def _by_type(agents: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for a in agents:
        out.setdefault(a["type"], []).append(a)
    return out


def cohorts(agents: list[dict]) -> list[dict]:
    """Agents grouped by the context they opened with — one row per cohort.

    Grouped rather than pooled, because a session holds several fan-outs. Two agents
    belong to one cohort when they agree on type, model *and* opening total, the condition
    under which they could have shared a cached prefix.

    The diagnostic is the shape of the table, not a verdict: six readers dispatched
    together should appear as one cohort of six. If they appear as two, something varied
    ahead of the shared block, and the two openings say how much.

    A cohort of one claims nothing: a lone agent had nobody to share with.
    """
    if not agents:
        return [{"cohort": "", "type": "", "model": "", "opening": 0, "own": 0, "agents": 0, "sessions": 0, "warm": 0,
                 "saved": 0, "missed": 0, "originated": 0, "if_all_cold": 0, "saved_pct": "n/a", "asymptote": "n/a", "note": "no agents in scope"}]
    keyed: dict[tuple[str, str, int], list[dict]] = {}
    for a in agents:
        keyed.setdefault(_cohort_key(a), []).append(a)
    ids = cohort_ids(agents)
    rows = []
    for (atype, model, opening), members in sorted(
            keyed.items(), key=lambda kv: max(a["last"] for a in kv[1])):
        warm = sum(1 for a in members if a["opened"] == "warm")
        # One member must always write the prefix; (n-1) reads is the ceiling,
        # and the gap between that and what happened is what a stagger buys.
        missed = (len(members) - 1 - warm) * opening
        # `own` is the work beyond the prefix. With N agents, prefix P and own work W each,
        # the saving against every sibling cold is (N-1)P / (N(P+W)), which TENDS TO
        # P/(P+W). That is an asymptote no batch reaches, so a shortfall is not a defect.
        own = sum(a["ctx"] - opening for a in members)
        per = own // len(members)
        rows.append({
            "cohort": ids[(atype, model, opening)],
            "type": atype,
            "model": model,
            "opening": opening,
            # Mean per-agent work beyond the prefix, beside `opening` so that
            # `asymptote`, which is computed from the two, can be checked.
            "own": per,
            "agents": len(members),
            "originated": opening + own,
            "if_all_cold": len(members) * opening + own,
            # `saved_pct` is measured, `asymptote` the limit it never attains.
            "saved_pct": f"{warm * opening / (len(members) * opening + own):.1%}"
                         if len(members) > 1 and own else "n/a",
            "asymptote": f"{opening / (opening + per):.1%}"
                         if len(members) > 1 and own else "n/a",
            # The cache is content-addressed, so a cohort spanning sessions really does
            # share its prefix.
            "sessions": len({a["session"] for a in members}),
            "warm": warm,
            "saved": warm * opening,
            "missed": missed,
            "note": "" if len(members) > 1 else "singleton — nothing to share",
        })
    return rows


def cost(agents: list[dict], plan: str | None = None) -> list[dict]:
    """What each cohort was charged, in credits, plus an `ALL` row over the scope.

    Credits and not tokens, because output costs five times input at every tier and cache
    reads, free on a subscription, run thirty to a hundred times the billed volume.

    `per_agent` is the column to act on: an agent here is a page. The `ALL` row's is a
    mean over every agent it priced, across unrelated fan-outs too.

    **An unpriced model does not get a number.** Where `rates` returns None the cohort
    reports `credits` as None with the model named in `note`, and the `ALL` row says how
    many agents it could not price, so a total is never quietly partial.

    `api_usd` is money, for a model paid for by the token (`PRICES`), whose cached input is
    cheap and not free. The two bills are never added: a scope with both kinds of agent has a
    total of each, over the agents that pay that way.

    With `plan`, three more columns: share of that plan's five-hour and weekly allowance,
    and the money that share is worth at list price. All are arithmetic on `PLANS`.
    """
    if not agents:
        return []
    ids = cohort_ids(agents)
    keyed: dict[tuple[str, str, int], list[dict]] = {}
    for a in agents:
        keyed.setdefault(_cohort_key(a), []).append(a)
    allow = PLANS.get(plan or "")
    rows, unpriced = [], 0

    def row(name: str, model: str, members: list[dict]) -> dict:
        nonlocal unpriced
        billed_in = sum(a["billed_in"] for a in members)
        out_ = sum(a["out"] for a in members)
        read = sum(a["read"] for a in members)
        r = rates(model) if model else None
        # The published formula takes the ceiling per request; this takes it once per
        # cohort, an imputation from aggregates.
        credits = math.ceil(billed_in * r[0] + out_ * r[1]) if r else None
        p = PRICES.get(model)
        if r is None and p is None:
            unpriced += len(members)
        d = {
            "cohort": name,
            "model": model or "mixed",
            "agents": len(members),
            "billed_in": billed_in,
            "out": out_,
            "free_read": read,
            # Context served free against what was billed: whether the prefix discipline
            # is working.
            "read_ratio": (round(read / (billed_in + out_), 1)
                           if billed_in + out_ else 0),
            "credits": credits,
            "per_agent": round(credits / len(members)) if credits else None,
            # Output's share of the credits.
            "out_pct": (round(out_ * r[1] / credits * 100, 1)
                        if credits else None),
            "api_usd": (round((billed_in * p[0] + read * p[1] + out_ * p[2]) / 1e6, 4)
                        if p else None),
        }
        if allow:
            five, week, usd_month = allow
            d["pct_5h"] = round(credits / five * 100, 2) if credits else None
            d["pct_week"] = round(credits / week * 100, 2) if credits else None
            # Monthly list price at 12/52 (`PLANS`).
            d["usd"] = (round(credits / week * usd_month * 12 / 52, 2)
                        if credits else None)
        d["note"] = "" if r or p else f"no published rate for {model!r} — not costed"
        return d

    for key, members in sorted(keyed.items(),
                               key=lambda kv: max(a["last"] for a in kv[1])):
        rows.append(row(ids[key], key[1], members))
    # **Summed from the cohort rows, never re-costed over the pooled agents**: a scope can
    # hold two models at two rates. Summing also keeps `unpriced` counted once.
    priced = [r for r in rows if r["credits"] is not None]
    credits = sum(r["credits"] for r in priced) or None
    billed_in = sum(r["billed_in"] for r in rows)
    out_ = sum(r["out"] for r in rows)
    read = sum(r["free_read"] for r in rows)
    models = sorted({r["model"] for r in rows})
    total = {
        "cohort": "ALL",
        "model": models[0] if len(models) == 1 else "mixed",
        "agents": len(agents),
        "billed_in": billed_in,
        "out": out_,
        "free_read": read,
        "read_ratio": (round(read / (billed_in + out_), 1)
                       if billed_in + out_ else 0),
        "credits": credits,
        # Over the agents this total actually covers, so a partly-priced scope
        # does not divide its credits by a headcount it could not cost.
        "per_agent": (round(credits / sum(r["agents"] for r in priced))
                      if credits else None),
        "out_pct": (round(sum(r["out"] * (rates(r["model"]) or (0, 0))[1]
                              for r in priced) / credits * 100, 1)
                    if credits else None),
        "api_usd": (round(sum(r["api_usd"] for r in rows if r["api_usd"] is not None), 4)
                    if any(r["api_usd"] is not None for r in rows) else None),
    }
    if allow:
        five, week, usd_month = allow
        total["pct_5h"] = round(credits / five * 100, 2) if credits else None
        total["pct_week"] = round(credits / week * 100, 2) if credits else None
        total["usd"] = (round(credits / week * usd_month * 12 / 52, 2)
                        if credits else None)
    total["note"] = (f"{unpriced} of {len(agents)} agents on an unpriced model — "
                     "this total covers the rest") if unpriced else ""
    rows.append(total)
    return rows


def warmth(agents: list[dict]) -> list[dict]:
    """Whether the most recent cohort's prefix is still cached, on the TTL clock.

    The cache cannot be queried, so the age of the last request is all there is. A provider
    that caches by itself promises no lifetime, so its agents are on no clock and are left out.
    """
    agents = [a for a in agents if not a.get("auto_cache")]
    if not agents:
        return []
    age = _age(max(a["last"] for a in agents))
    if age is None:
        return []
    # Where the agents' tiers disagree the shortest wins, or a batch could be sent at a
    # cold cache.
    tiers = {a["ttl"] for a in agents if a["ttl"]}
    ttl = min((TTLS[t] for t in tiers), default=TTL)
    return [{"since_last_request_s": round(age),
             "ttl_s": ttl,
             "tier": "/".join(sorted(tiers)) or "unrecorded — assuming 5m",
             "state": "warm" if age < ttl else "EXPIRED"}]
