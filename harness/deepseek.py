"""One of this project's agents run on DeepSeek Harness (DSH): its settings, its profile, and a
session with it, over ACP, a JSON message a line on the program's own stdin and stdout.

The agent is the one Claude Code runs: its file in `.claude/agents/` is the system prompt, and its
guard sees every tool call. `agent_batch` sends a queue of pages through this, and `dsh` reads
the logs the program keeps.

What went wrong before, each of it silent, is refused here: a plugin that did not load (the one
that runs the guards is one), a setting shown as chosen and not sent, a model without a price.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import dsh
from .layout import shared
from .usage import PRICES

CONFIG = "config/deepseek.json"
PASSES = ("zones", "reading")
#: Of a pass: the model's whole name, how hard it thinks, and when its session is stopped.
FIELDS = {"model": str, "effort": str, "jobs": int, "minutes": (int, float), "calls": int}
#: The provider's words when the account has nothing left. Every later page would fail the same way.
BROKE = re.compile(r"suspended|spending limit|insufficient (?:balance|credit|fund|quota)"
                   r"|past invoices|payment required|\b402\b", re.I)
#: Plugins of the base profile a reader has no use for. Each that stays is in every prompt.
OFF = ("tool-agent-team", "agent-team", "session-title", "session-title-llm", "upstream-skills",
       "goal", "goal-round-driver", "command-feedback", "session-telemetry-otel",
       "repeat-tool-reminder", "web-search-deepseek", "web-deepseek-api", "web-fetch-http", "web")


class DeepSeekError(ValueError):
    """Settings, a profile or a program that must not be sent a page."""


def settings(root: Path) -> dict:
    """The book's or its workspace's `config/deepseek.json`, checked."""
    p = shared(root, CONFIG)
    if not p.exists():
        raise DeepSeekError(f"no {CONFIG}: it names the model each pass is sent to")
    cfg = json.loads(p.read_text(encoding="utf-8"))
    bad = []
    if not isinstance(cfg.get("profile"), str):
        bad.append("profile is the name of a DSH profile")
    limit = cfg.get("limit_usd")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float))
                              or limit <= 0):
        bad.append("limit_usd is the dollars a book may cost, or is absent for no limit")
    passes = cfg.get("passes") or {}
    for name in PASSES:
        one = passes.get(name) or {}
        bad += [f"passes.{name}.{k} is missing or no {getattr(t, '__name__', 'number')}"
                for k, t in FIELDS.items()
                if isinstance(one.get(k), bool) or not isinstance(one.get(k), t)]
        bad += [f"passes.{name} names {k}, which nothing reads" for k in one if k not in FIELDS]
        if isinstance(one.get("model"), str) and short(one["model"]) not in PRICES:
            bad.append(f"passes.{name}.model {short(one['model'])} has no price in usage.PRICES, "
                       "so nothing could say what it costs")
    if bad:
        raise DeepSeekError(f"{p}: " + "; ".join(bad))
    return cfg


def short(model: str) -> str:
    """A model by the last part of its name, which is the whole of what sets its price."""
    return model.rsplit("/", 1)[-1]


def usd(model: str, fresh: int, cached: int, out: int) -> float:
    """What these tokens cost, in dollars."""
    p = PRICES[short(model)]
    return (fresh * p[0] + cached * p[1] + out * p[2]) / 1e6


def profile(agent: Path, extra: str, into: Path, home: Path, model: str, effort: str) -> dict:
    """Write what DSH needs to be this agent: a patch over its profile and the hooks that guard it.

    `home` is the folder the agents work in, a copy laid out like the repository, and its `.claude`
    is the one the guard is run from. `extra` follows the agent's own text in the system prompt.
    Returns `{patch, contract, model}`, `contract` the digest of that prompt.
    """
    _, front, body = agent.read_text(encoding="utf-8").split("---\n", 2)
    body = body.strip("\n") + "\n" + extra
    if "{{" in body:
        raise DeepSeekError(f"{agent.name}: its contract holds `{{{{`, which DSH reads as a template")
    guard = re.search(r"^\s+command: (.*)$", front, re.M)
    if not guard:
        raise DeepSeekError(f"{agent.name} has no guard, and none is sent without one")
    into.mkdir(parents=True, exist_ok=True)
    hooks = into / "hooks.json"
    # Every tool, so that one the guard has no name for is refused there and not missed here.
    hooks.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [
        {"type": "command", "command":
         '"$CLAUDE_PROJECT_DIR"/.claude/hooks/in-copy.sh ' + json.loads(guard[1])}]}]}}, indent=1),
        encoding="utf-8")
    plugins = [
        {"id": "persona", "name": "@deepseek-ai/dsh-persona",
         "config": {"prefix": body, "complete": True, "includeRuntimeContext": False}},
        {"id": "bash", "name": "@deepseek-ai/dsh-tool-bash",
         "config": {"enableRunInBackground": False}},
        {"id": "fs", "name": "@deepseek-ai/dsh-tool-fs", "config": {"applyPatch": False}}]
    patch = [{"id": i, "disabled": True} for i in OFF] + [
        {"id": "llm-pi-ai", "config": {"providers": {"fireworks": {}}}},
        {"id": "agent-default-model", "config": {
            "provider": "fireworks", "model": model, "reasoningEffort": effort}},
        {"id": "agent-preset-registry", "disabled": False, "config": {"default": agent.stem}},
        {"insert": [
            {"id": "claude-hooks", "name": "@deepseek-ai/dsh-hooks-claude-code",
             "config": {"configPath": str(hooks), "projectDir": str(home),
                        "defaultTimeoutMs": 20000}},
            # The preset's name is how `dsh.logs` knows the session for an agent's.
            {"id": "preset-page-reader", "name": "@deepseek-ai/dsh-agent-preset", "config": {
                "id": agent.stem, "name": agent.stem, "plugins": plugins}}]}]
    at = into / "patch.yml"
    at.write_text(json.dumps(patch, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"patch": at, "model": model,
            "contract": hashlib.sha256(body.encode()).hexdigest()[:16]}


@dataclass
class Session:
    """One session, ended. **`ended` is `end_turn` only where the agent stopped by itself**: one
    cut off may have left a file that is there and is not its work."""
    id: str = ""
    ended: str = ""
    why: str = ""
    seconds: int = 0
    asked: int = 0
    said: str = ""
    usd: float = 0.0
    calls: list[dict] = field(default_factory=list)

    @property
    def done(self) -> bool:
        return self.ended == "end_turn"

    @property
    def broke(self) -> bool:
        return not self.done and bool(BROKE.search(self.why))


class _Wire:
    """The program, and what it has answered so far."""

    def __init__(self, cmd: list[str], cwd: Path, env: dict, stderr: Path):
        self.err = stderr
        self._out = open(stderr, "w", encoding="utf-8")  # noqa: SIM115 - closed in `close`
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, text=True, encoding="utf-8",
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=self._out)
        self.writing, self.news = threading.Lock(), threading.Condition()
        self.answers: dict = {}
        self.calls: dict[str, dict] = {}
        self.asked, self.said, self.closed = 0, [], False
        self.errors: list[str] = []
        threading.Thread(target=self._listen, daemon=True).start()

    def send(self, **m) -> None:
        with self.writing, contextlib.suppress(BrokenPipeError, ValueError):
            self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", **m}, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()

    def _listen(self) -> None:
        for line in self.proc.stdout:
            with contextlib.suppress(ValueError):
                self._heard(json.loads(line))
        with self.news:
            self.closed = True
            self.news.notify_all()

    def _heard(self, m: dict) -> None:
        method = m.get("method")
        if method == "session/request_permission":
            self.asked += 1
            no = [o for o in m["params"]["options"] if o["kind"] == "reject_once"]
            self.send(id=m["id"], result={"outcome": {
                "outcome": "selected", "optionId": no[0]["optionId"]}
                if no else {"outcome": "cancelled"}})
        elif method and "id" in m:
            self.send(id=m["id"], error={"code": -32601, "message": "not offered"})
        elif method == "session/update":
            u = m["params"]["update"]
            kind = u.get("sessionUpdate")
            if kind in ("tool_call", "tool_call_update"):
                self.calls.setdefault(u["toolCallId"], {}).update(
                    {k: v for k, v in u.items() if v is not None})
            elif kind == "agent_message_chunk":
                self.said.append(u["content"].get("text", ""))
        elif "id" in m:
            with self.news:
                self.answers[m["id"]] = m
                self.news.notify_all()

    def wait(self, i: int, until: float, stop=None) -> dict | None:
        """The answer to message `i`; None once `stop` says so. Raises where none will come."""
        with self.news:
            while i not in self.answers:
                noise = self.err.read_text(encoding="utf-8", errors="replace")
                # DSH starts without a plugin that would not load, and the guard is one.
                if "did not activate" in noise:
                    raise DeepSeekError("a plugin of the profile did not load: " + " | ".join(
                        x[:200] for x in noise.splitlines() if "): " in x)[:600])
                if self.closed:
                    raise DeepSeekError(f"dsh stopped: {noise.strip()[-400:] or 'without a word'}")
                if stop and stop():
                    return None
                if time.time() > until:
                    raise DeepSeekError("no answer in time")
                self.news.wait(0.5)
        m = self.answers[i]
        if "error" in m:
            raise DeepSeekError(json.dumps(m["error"], ensure_ascii=False)[:800])
        return m["result"]

    def close(self) -> None:
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self._out.close()


def environment(cwd: Path) -> dict:
    """What a command run in the copy sees: the copy's own `harness`, and nowhere else to write."""
    return {**os.environ, "DSH_PERMISSION_MODE": "workspace-write", "PYTHONPATH": str(cwd),
            "UV_NO_SYNC": "1", "UV_CACHE_DIR": f"{cwd}/.uv-cache"}


def session(blocks: list[dict], cwd: Path, made: dict, *, name: str, effort: str,
            minutes: float, calls: int, stderr: Path, dsh_bin: str = "dsh") -> Session:
    """Send one agent its first message and wait it out, refusing whatever it asks leave for.

    It never raises for what the agent or the provider did: `ended` and `why` say.
    """
    wire, s, t0 = _Wire([dsh_bin, "--profile", name, "--patch", str(made["patch"])], cwd,
                        environment(cwd), stderr), Session(), time.time()
    end = t0 + minutes * 60
    try:
        wire.send(id=1, method="initialize", params={"protocolVersion": 1, "clientCapabilities": {
            "fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}})
        wire.wait(1, t0 + 60)
        wire.send(id=2, method="session/new", params={"cwd": str(cwd), "mcpServers": []})
        new = wire.wait(2, t0 + 90)
        s.id = new["sessionId"]
        # Said on the session: the profile's own setting shows as chosen and is not sent.
        if any(o["id"] == "effort" for o in new.get("configOptions") or []):
            wire.send(id=3, method="session/set_config_option", params={
                "sessionId": s.id, "configId": "effort", "value": effort})
            new = {**new, **(wire.wait(3, t0 + 120) or {})}
        chosen = {o["id"]: o.get("currentValue") for o in new.get("configOptions") or []}
        if chosen.get("effort") != effort or short(made["model"]) != short(
                str(chosen.get("model", ""))):
            raise DeepSeekError(f"the session is not as asked: {chosen}")
        wire.send(id=4, method="session/prompt", params={"sessionId": s.id, "prompt": blocks})
        got = wire.wait(4, end + 60, lambda: len(wire.calls) > calls or time.time() > end)
        if got is None:
            wire.send(method="session/cancel", params={"sessionId": s.id})
            s.ended, s.why = "stopped", f"{len(wire.calls)} calls, {time.time() - t0:.0f}s"
            with contextlib.suppress(DeepSeekError):
                got = wire.wait(4, time.time() + 30)
        else:
            s.ended = got.get("stopReason") or "?"
        u = (got or {}).get("usage") or {}
        if u:
            s.usd = usd(made["model"], u.get("inputTokens") or 0, u.get("cachedReadTokens") or 0,
                        u.get("outputTokens") or 0)
    except DeepSeekError as e:
        s.ended, s.why = "failed", str(e)
    finally:
        wire.close()
    s.seconds, s.asked, s.calls = round(time.time() - t0), wire.asked, list(wire.calls.values())
    s.said = "".join(wire.said)
    if not s.usd and s.id:
        s.usd = logged(s.id)
    return s


def logged(ident: str) -> float:
    """What a session cost by DSH's own log of it, for one that never said: cut off, or failed."""
    for f in dsh.store().glob(f"--*--/{ident}/{dsh.LOG}"):
        reqs, _ = dsh.read(f)
        return sum(usd(q["model"], q["write"], q["read"], q["out"])
                   for q in reqs if q["model"] in PRICES)
    return 0.0
