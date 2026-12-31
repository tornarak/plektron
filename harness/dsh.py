"""DeepSeek Harness's session logs, read as `usage` reads Claude Code's transcripts.

DSH keeps one compressed log a session, under `~/.dsh/sessions/`, in a folder named for the
directory the session ran in. An agent this project dispatched is a session of its own there,
so a folder of them is what a Claude session's `tasks/` directory is: a batch's agents.

**A log is an agent's only if it ran as one.** DSH records the preset a session ran under, and
a dispatched agent's preset is named for its file in `.claude/agents/`. Any other session in
the project is somebody working in DSH, and is left out.

`read` returns what `usage._read` does, so every table is made by the same code from either.
"""
from __future__ import annotations

import json
import os
import re
from compression import zstd
from datetime import UTC, datetime
from hashlib import sha1
from pathlib import Path

LOG = "session.v*.jsonl.zstd"
#: How a guard's refusal reaches the model: every guard opens with the word.
REFUSED = "Error: Blocked:"
#: DSH's tools under the names the tables class a request's growth by.
TOOLS = {"bash": "Bash", "read": "Read", "read_image": "Read", "write": "Write", "edit": "Edit"}


def store() -> Path:
    return Path(os.environ.get("DSH_HOME") or Path.home() / ".dsh") / "sessions"


def is_log(path: Path) -> bool:
    return path.name.endswith(".jsonl.zstd")


def _header(path: Path) -> dict:
    """The log's first record: the session's id, its directory and its preset."""
    try:
        with zstd.open(path, "rt", encoding="utf-8") as fh:
            rec = json.loads(fh.readline())
    except (OSError, EOFError, ValueError, zstd.ZstdError):
        return {}
    return rec if rec.get("type") == "session" else {}


def _is_agent(head: dict) -> bool:
    """Whether the preset is one of the project's agents: a file of that name in the
    `.claude/agents/` of the directory it ran in, or of one above it."""
    name, cwd = head.get("agentPreset") or "", Path(head.get("cwd") or "/")
    return bool(re.fullmatch(r"[\w-]+", name)) and any(
        (d / ".claude/agents" / f"{name}.md").exists() for d in (cwd, *cwd.parents))


def logs(d: Path) -> list[Path]:
    """The dispatched agents' logs in one folder of the store."""
    return [f for f in sorted(d.glob(f"*/{LOG}")) if _is_agent(_header(f))]


def folders(project: Path) -> list[Path]:
    """The store's folders for sessions run in `project`, or anywhere under it.

    Asked of the logs, never of the folder's name: `/` and `-` are both written `-` in it, so
    a project's name also begins its neighbour's.
    """
    out = []
    for d in store().glob("--*--"):
        for f in d.glob(f"*/{LOG}"):
            if head := _header(f):
                if Path(head.get("cwd") or "/").is_relative_to(project) and logs(d):
                    out.append(d)
                break
    return out


def ident(path: Path) -> str:
    return path.parent.name


def _stamp(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _text(message: dict) -> str:
    return " ".join(b.get("text", "") for b in message.get("content") or []
                    if b.get("type") == "text").strip()


def _model(name: str) -> str:
    """`accounts/fireworks/routers/deepseek-v4p1-flash-1214-flex` by its last part, which is
    the whole of what sets its price: the tier is in the name."""
    return name.rsplit("/", 1)[-1]


def read(path: Path) -> tuple[list[dict], dict]:
    """One agent's requests, in order, and its provenance.

    **What was not read from the cache is counted as written to it.** The provider caches by
    itself and reports no writes, and an agent's opening is `read + write`: the size of its
    context, which must come out the same whether the cache had it or not.

    A session that is still running, or was stopped dead, ends mid-frame. What was written
    before that is read.
    """
    reqs: list[dict] = []
    meta: dict = {"pre": [], "refused": 0, "unmetered": 0, "auto_cache": True}
    calls: dict[str, dict] = {}

    def arrived(label: str, text: str) -> None:
        meta["pre"].append({"chars": len(text), "label": label, "after": len(reqs),
                            "hash": sha1(text.encode()).hexdigest()[:8]})

    with zstd.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        while True:
            try:
                line = fh.readline()
            except (EOFError, zstd.ZstdError):
                break
            if not line:
                break
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind, data = rec.get("type"), rec.get("data") or {}
            if kind == "session":
                cwd = Path(rec.get("cwd") or "/")
                meta |= {"session": f"dsh:{cwd.name}", "sid": rec.get("id", ""),
                         "type": rec.get("agentPreset") or ""}
            elif kind == "system/message":
                # Claude Code's transcripts leave this out. Here it can be compared.
                arrived("system prompt", _text(data.get("message") or {}))
            elif kind == "request/header":
                head = data.get("header") or {}
                meta["effort"] = (head.get("config") or {}).get("reasoningEffort") or ""
                arrived("tools", json.dumps(head.get("tools"), sort_keys=True))
            elif kind == "user/message":
                text = _text(data)
                label = next((x.strip() for x in text.splitlines() if x.strip()), "")
                label = re.sub(r"[`*]", "", label)[:48]
                arrived(label, text)
                meta.setdefault("task", label)
            elif kind == "hook/result":
                # `block` is exit 2; `deny` the same said in JSON. It names no call, and the
                # result of the one it stopped says so itself.
                meta["refused"] += data.get("decision") in ("block", "deny")
            elif kind == "tool/result":
                message = data.get("message") or {}
                if message.get("isError") and (c := calls.get(message.get("toolCallId"))):
                    c["outcome"] = "refused" if _text(message).startswith(REFUSED) else "failed"
            elif kind == "assistant/message":
                message = data.get("message") or {}
                u = data.get("usage")
                if not u:
                    meta["unmetered"] += 1
                    continue
                made = []
                for b in message.get("content") or []:
                    if b.get("type") == "tool-call":
                        try:
                            args = json.loads(b.get("arguments") or "{}")
                        except json.JSONDecodeError:
                            args = {}
                        c = {"tool": TOOLS.get(b.get("name", ""), b.get("name", "")),
                             "detail": (Path(args["file_path"]).name if args.get("file_path")
                                        else str(args.get("command", ""))[:60]),
                             "id": b.get("id", ""), "outcome": ""}
                        made.append(c)
                        calls[c["id"]] = c
                reqs.append({
                    "in": 0,
                    "read": u.get("cacheReadTokens") or 0,
                    "write": (u.get("inputTokens") or 0) + (u.get("cacheWriteTokens") or 0),
                    "tier": "",
                    "out": u.get("outputTokens") or 0,
                    "model": _model((message.get("source") or {}).get("model") or ""),
                    "at": _stamp(rec.get("time") or 0),
                    "calls": made,
                })
    return reqs, meta
