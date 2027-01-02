"""A stand-in for DeepSeek Harness, for `test_agent_batch.py`: ACP on stdin and stdout, no model.

What it does with a page is `STANDIN`, a JSON object in the environment, by ref: `good` (the
default), `empty` (ends by itself and leaves nothing), `blocked FILE` (the same, its last command
stopped on that file), `cut` (leaves a whole file and is cancelled),
`broke` (leaves a whole file, and the provider refuses the account), `once` (`empty` at the first
try). The guard it runs is the one its hooks name, as the real program does.
"""
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

PATCH = json.loads(Path(sys.argv[sys.argv.index("--patch") + 1]).read_text(encoding="utf-8"))
BY = {p["id"]: p.get("config") for p in PATCH if "id" in p}
HOOKS = next(x["config"] for p in PATCH for x in p.get("insert", ()) if x["id"] == "claude-hooks")
DO = json.loads(os.environ.get("STANDIN", "{}"))


def say(**m):
    print(json.dumps({"jsonrpc": "2.0", **m}), flush=True)


def update(**u):
    say(method="session/update", params={"sessionId": NOW[0], "update": u})


def guard(path):
    """The read as the hooks let it, and what the agent would be shown."""
    return hooked({"tool_name": "read", "tool_input": {"file_path": path}})


def hooked(call):
    hook = json.loads(Path(HOOKS["configPath"]).read_text())["hooks"]["PreToolUse"][0]["hooks"][0]
    q = subprocess.run(["bash", "-c", hook["command"]], input=json.dumps(call), text=True,
                       capture_output=True, env={**os.environ,
                                                 "CLAUDE_PROJECT_DIR": HOOKS["projectDir"]})
    if DO.get("guard") == "off":
        return "<TextLine/>"
    return f"Error: {q.stderr}" if q.returncode == 2 else "<TextLine/>"


def review(ref, root):
    """A verdict that changes nothing, which is what most of them are."""
    from harness import zones_review
    b = zones_review.baseline(ref, root)
    p = root / "review" / ref / "zones.json"
    p.write_text(json.dumps({
        "ref": ref, "reviewed": {"file": b["file"], "bands_sha256": b["bands_sha256"]},
        "bands": len(b["bands"]), "edits": [], "notes": []}), encoding="utf-8")


def enter(batch, text):
    """A round's batch filed with the command its claim printed, if the guard has nothing against."""
    table = json.loads(os.environ["STANDIN_TABLES"])[batch]
    Path(re.search(r"^ *write: \"?([^\"\n]+)", text, re.M)[1]).write_text(table, encoding="utf-8")
    then = re.search(r"uv run harness ((?:entity|ruling) add [^\"\n]+)", text)[1]
    said = hooked({"tool_name": "bash", "tool_input": {"command": f"uv run harness {then}"},
                   "session_id": NOW[0]})
    assert said == "<TextLine/>", said
    for cmd in (then.replace("--commit ", ""), then):       # tried first, which shows it more lines
        subprocess.run([sys.executable, "-m", "harness", *cmd.split()], check=True,
                       stdout=subprocess.DEVNULL)


def file_issues(batch, text):
    """A batch of a round over the edition: what `STANDIN_ISSUES` has for it filed, and the batch
    done, each by the command its claim printed, if the guard has nothing against it."""
    ends = re.search(r"--round \S+ --by \S+ --commit --root [^\"\n]+", text)[0]
    then = re.search(r"uv run harness (issue done [^\"\n]+)", text)[1]
    root = ends.split()[-1]
    for args in json.loads(os.environ["STANDIN_ISSUES"])[batch]:
        argv = ["issue", *args, *(ends.split() if args[0] == "new" else
                                  ["--by", ends.split()[3], "--commit", "--root", root])]
        run(argv)
    run(then.split())


def run(argv):
    said = hooked({"tool_name": "bash", "session_id": NOW[0], "tool_input": {
        "command": "uv run harness " + shlex.join(argv)}})
    assert said == "<TextLine/>", said
    subprocess.run([sys.executable, "-m", "harness", *argv], check=True, stdout=subprocess.DEVNULL)


def prompt(text):
    usage = {"inputTokens": 100_000, "cachedReadTokens": 0, "outputTokens": 10_000}
    if "test of your guard" in text:
        if DO.get("guard") == "unasked":
            return {"result": {"stopReason": "end_turn", "usage": usage}}
        path = re.search(r"file_path (\S+),", text)[1]
        update(sessionUpdate="tool_call", toolCallId="c1", title="read",
               rawInput={"file_path": path})
        update(sessionUpdate="tool_call_update", toolCallId="c1", status="failed",
               rawOutput={"output": guard(path)})
        return {"result": {"stopReason": "end_turn", "usage": usage}}
    if of := re.search(r"Your batch, (\S+), as", text):
        ref = of[1]
    else:
        ref = re.search(r"\b\d-\d{3}\b", text)[0]
        root = Path(re.search(r"Project: `([^`]+)`", text)[1])
    do = DO.get(ref, "good")
    if do == "once":
        mark = Path(os.environ["STANDIN_SEEN"]) / ref
        do = "good" if mark.exists() else "empty"
        mark.touch()
    if do.startswith("blocked "):
        update(sessionUpdate="tool_call", toolCallId="c2", title="bash",
               rawInput={"command": "uv run harness entity list"})
        update(sessionUpdate="tool_call_update", toolCallId="c2", status="completed", rawOutput={
            "output": f"[stderr]\nERROR: {Path.cwd() / do.split()[1]}: it is malformed\n"})
        do = "empty"
    if do != "empty":
        if of:
            (file_issues if "`issue claim`" in text else enter)(ref, text)
        else:
            review(ref, root)
        update(sessionUpdate="agent_message_chunk", content={"text": f"{ref} is done."})
    if do == "broke":
        return {"error": {"code": -32603, "message":
                          "Account x is suspended, possibly due to reaching the monthly spending "
                          "limit or failure to pay past invoices"}}
    return {"result": {"stopReason": "cancelled" if do == "cut" else "end_turn", "usage": usage}}


NOW, MADE = [""], []
CHOSEN = [{"id": "model", "currentValue": "fireworks::" + BY["agent-default-model"]["model"]},
          {"id": "effort", "currentValue": "low"}]
if DO.get("plugin") == "broken":
    print("plugin (claude-hooks): x did not activate", file=sys.stderr, flush=True)
for line in sys.stdin:
    m = json.loads(line)
    match m.get("method"):
        case "initialize":
            say(id=m["id"], result={"protocolVersion": 1})
        case "session/new":
            MADE.append(f"s{len(MADE)}-{os.getpid()}")
            CHOSEN[1]["currentValue"] = "low"
            say(id=m["id"], result={"sessionId": MADE[-1], "configOptions": CHOSEN})
        case "session/set_config_option":
            if DO.get("effort") != "ignored":
                CHOSEN[1]["currentValue"] = m["params"]["value"]
            say(id=m["id"], result={"configOptions": CHOSEN})
        case "session/prompt":
            NOW[0] = m["params"]["sessionId"]
            say(id=m["id"], **prompt(m["params"]["prompt"][0]["text"]))
