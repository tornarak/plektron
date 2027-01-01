"""A stand-in for DeepSeek Harness, for `test_agent_batch.py`: ACP on stdin and stdout, no model.

What it does with a page is `STANDIN`, a JSON object in the environment, by ref: `good` (the
default), `empty` (ends by itself and leaves nothing), `cut` (leaves a whole file and is cancelled),
`broke` (leaves a whole file, and the provider refuses the account), `once` (`empty` at the first
try). The guard it runs is the one its hooks name, as the real program does.
"""
import json
import os
import re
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
    call = {"tool_name": "read", "tool_input": {"file_path": path}}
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


def prompt(text):
    usage = {"inputTokens": 100_000, "cachedReadTokens": 0, "outputTokens": 10_000}
    if "test of your guard" in text:
        path = re.search(r"file_path (\S+),", text)[1]
        update(sessionUpdate="tool_call", toolCallId="c1", title="read",
               rawInput={"file_path": path})
        update(sessionUpdate="tool_call_update", toolCallId="c1", status="failed",
               rawOutput={"output": guard(path)})
        return {"result": {"stopReason": "end_turn", "usage": usage}}
    ref, root = re.search(r"\b\d-\d{3}\b", text)[0], Path(re.search(r"Project: `([^`]+)`", text)[1])
    do = DO.get(ref, "good")
    if do == "once":
        mark = Path(os.environ["STANDIN_SEEN"]) / ref
        do = "good" if mark.exists() else "empty"
        mark.touch()
    if do != "empty":
        review(ref, root)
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
