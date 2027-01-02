"""`agents batch`: a queue sent to DeepSeek, by a stand-in for its program that costs nothing
(`standin_dsh.py`). The copy, the guard and the gate are the real ones."""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import chukchi_zone_config, write_zone_config
from test_zones_review import _page
from test_zones_rule import FX_RULE

from harness import agent_batch as B
from harness import deepseek as D
from harness import dispatch
from harness.cli import main

REPO = Path(__file__).resolve().parents[2]
REFS = ["1-002", "1-003", "1-004"]
MODEL = "deepseek-v4p1-flash-1214-flex"
#: 100,000 tokens in and 10,000 out, at that model's price.
EACH = 0.0135

pytestmark = pytest.mark.skipif(shutil.which("jq") is None, reason="the guards need jq")


@pytest.fixture
def book(tmp_path, monkeypatch):
    """A workspace's one book, three of its pages zoned by the machine and queued for review."""
    ws = tmp_path / "jesup"
    root = ws / "book"
    root.mkdir(parents=True)
    (ws / "workspace.json").write_text("{}")
    (root / "project.json").write_text(json.dumps({"stem": "chukchi"}))
    cfg = chukchi_zone_config()
    cfg["text_rule"] = FX_RULE
    write_zone_config(root, cfg)
    for r in REFS:
        _page(root, r)
    (ws / "config").mkdir()
    shutil.copyfile(REPO / "jesup" / D.CONFIG, ws / D.CONFIG)
    dispatch.queue_refs(REFS, root, track=dispatch.ZONING)
    program = tmp_path / "dsh"
    program.write_text(f"#!/bin/sh\nexec {sys.executable} {REPO}/harness/tests/standin_dsh.py "
                       '"$@"\n')
    program.chmod(0o755)
    monkeypatch.setenv("STANDIN_SEEN", str(tmp_path / "seen"))
    (tmp_path / "seen").mkdir()
    monkeypatch.setattr(D, "PROGRAM", str(program))
    # A page's pictures are `test_the_first_message…`'s, and take the harness twice to make.
    monkeypatch.setitem(B.PASS, "zones", dataclasses.replace(
        B.PASS["zones"], pack=lambda ref, block, copy, cwd: [B._text(block)]))
    return root


def send(root, monkeypatch, jobs=1, **do) -> dict:
    monkeypatch.setenv("STANDIN", json.dumps({k.replace("_", "-").lstrip("r"): v
                                              for k, v in do.items()}))
    got = B.Batch("zones", root, jobs, ahead=0).run()
    return {**got, "by": {r["ref"]: r["state"] for r in got["pages"]}}


def limit(root, usd) -> None:
    p = root.parent / D.CONFIG
    p.write_text(json.dumps(json.loads(p.read_text()) | {"limit_usd": usd}))


def waiting(root) -> list[str]:
    return list(B.to_send(B.PASS["zones"], root))


def test_every_page_comes_home_and_the_copy_goes(book, monkeypatch):
    got = send(book, monkeypatch, jobs=3)
    assert got["by"] == dict.fromkeys(REFS, "home") and not got["stopped"]
    assert all((book / f"review/{r}/zones.json").exists() for r in REFS)
    assert waiting(book) == []
    assert not (book.parent.parent / "scratch/deepseek-zones/book").exists()
    rows = B.runs(book)
    assert sorted(r["ref"] for r in rows) == [*REFS, "guard"]
    assert {r["model"] for r in rows} == {MODEL} and all(r["usd"] == EACH for r in rows)
    assert got["usd"] == pytest.approx(4 * EACH)


def test_nothing_is_sent_where_the_guard_lets_a_read_through(book, monkeypatch):
    with pytest.raises(D.DeepSeekError, match="nothing was sent"):
        send(book, monkeypatch, guard="off")
    assert [r["ref"] for r in B.runs(book)] == ["guard"] and waiting(book) == REFS


def test_an_agent_that_did_not_try_the_guard_is_asked_once_more(book, monkeypatch):
    with pytest.raises(D.DeepSeekError, match="nothing was sent"):
        send(book, monkeypatch, guard="unasked")
    assert [r["ref"] for r in B.runs(book)] == ["guard"] * 2 and waiting(book) == REFS


def test_nothing_is_sent_where_a_plugin_did_not_load(book, monkeypatch):
    with pytest.raises(D.DeepSeekError, match="did not load"):
        send(book, monkeypatch, plugin="broken")
    assert waiting(book) == REFS


def test_nothing_is_sent_where_a_setting_was_not_taken(book, monkeypatch):
    """The profile said thinking was on, and the requests said `off`."""
    with pytest.raises(D.DeepSeekError, match="not as asked"):
        send(book, monkeypatch, effort="ignored")


def test_a_whole_file_of_a_session_cut_off_does_not_come_home(book, monkeypatch):
    got = send(book, monkeypatch, **{"r1_003": "cut"})
    assert got["by"]["1-002"] == got["by"]["1-004"] == "home"
    assert got["by"]["1-003"].startswith("cancelled")
    assert not (book / "review/1-003/zones.json").exists()
    # Tried twice, paid for twice, and a Claude reviewer's to take.
    assert sum(r["ref"] == "1-003" for r in B.runs(book)) == B.TRIES
    assert waiting(book) == ["1-003"]


def test_an_errors_paths_are_recorded_without_this_machines_directories(book):
    batch = B.Batch("zones", book, 1, ahead=0)
    batch.made = {"contract": "c"}
    batch._record("1-002", D.Session(), f"{REPO}/scratch/a.json is damaged: {Path.home()}/c/b")
    assert B.runs(book)[-1]["why"] == "scratch/a.json is damaged: b"


def test_a_page_that_failed_once_is_sent_again(book, monkeypatch):
    got = send(book, monkeypatch, jobs=2, **{"r1_002": "once"})
    assert set(got["by"].values()) == {"home"}
    assert [r["home"] for r in B.runs(book) if r["ref"] == "1-002"] == [False, True]


def test_nothing_more_is_sent_once_a_shared_file_stops_every_command(book, monkeypatch):
    got = send(book, monkeypatch, r1_002="blocked jesup/book/project.json")
    assert "jesup/book/project.json: it is malformed" in got["stopped"]
    assert got["by"]["1-003"] == got["by"]["1-004"] == "not sent"
    assert waiting(book) == REFS


def test_a_page_s_own_broken_file_stops_nobody_else(book, monkeypatch):
    monkeypatch.setattr(B.Batch, "_guard", lambda self: (
        self.copy / "review/1-002/proposal.json").write_text("{"))
    got = send(book, monkeypatch, r1_002="blocked jesup/book/review/1-002/proposal.json")
    assert not got["stopped"] and got["by"]["1-003"] == got["by"]["1-004"] == "home"


def test_no_page_is_sent_to_an_account_with_nothing_left(book, monkeypatch):
    got = send(book, monkeypatch, **{"r1_003": "broke"})
    assert "nothing left" in got["stopped"]
    assert got["by"]["1-002"] == "home" and got["by"]["1-004"] == "not sent"
    assert waiting(book) == ["1-003", "1-004"]
    assert not (book / "review/1-003/zones.json").exists()


def test_no_more_agents_are_out_than_the_machine_has_memory_for(book, monkeypatch):
    """Two batches at once took it all, and the kernel killed what else was open."""
    most, out, real = [], [], D.session

    def session(*a, **k):
        out.append(1)
        most.append(len(out))
        try:
            return real(*a, **k)
        finally:
            out.pop()
    monkeypatch.setattr(D, "session", session)
    monkeypatch.setattr(B, "free_gb", lambda: B.SPARE)      # none to spare: one at a time
    assert set(send(book, monkeypatch, jobs=3)["by"].values()) == {"home"}
    assert max(most) == 1


def test_agents_share_a_program_and_each_has_its_own_answers(book, monkeypatch):
    """435 MB with one agent in it, and 438 with eight."""
    made, real = [], D._Wire
    monkeypatch.setattr(D, "_Wire", lambda *a: made.append(real(*a)) or made[-1])
    got = send(book, monkeypatch, jobs=3, **{"r1_003": "cut"})
    assert got["by"]["1-002"] == got["by"]["1-004"] == "home"
    assert got["by"]["1-003"].startswith("cancelled") and len(made) == 1
    assert len({r["session"] for r in B.runs(book)}) == len(B.runs(book)) == 5
    assert made[0].proc.poll() is not None and not made[0].open


def test_a_program_that_has_served_enough_makes_way_for_another(book, monkeypatch):
    made, real = [], D._Wire
    monkeypatch.setattr(D, "_Wire", lambda *a: made.append(real(*a)) or made[-1])
    monkeypatch.setattr(D, "SERVES", 2)
    assert set(send(book, monkeypatch)["by"].values()) == {"home"}
    assert len(made) == 2                                   # the guard's and three pages


def test_an_agent_just_started_is_counted_before_it_has_grown(book, monkeypatch):
    monkeypatch.setattr(B, "free_gb", lambda: B.SPARE + 2.5 * B.AN_AGENT)
    b = B.Batch("zones", book)
    assert b._room()
    b.started = [B.time.time()] * 2
    assert not b._room()
    b.started = [B.time.time() - B.YOUNG - 1] * 2
    assert b._room()


def test_with_no_limit_set_every_page_is_sent(book, monkeypatch):
    """The account is prepaid, and stops by itself (`test_no_page_is_sent_to_an_account…`)."""
    limit(book, None)
    send(book, monkeypatch)
    assert B.estimate("zones", 1, book)["limit"] is None and waiting(book) == []


def test_the_limit_is_not_gone_over(book, monkeypatch):
    send(book, monkeypatch)                                 # so that a page's cost is known
    for r in REFS:
        (book / f"review/{r}/zones.json").unlink()
    dispatch.queue_refs(REFS, book, track=dispatch.ZONING)
    limit(book, 4 * EACH + 2.5 * EACH)                      # the guard's and one page more
    got = send(book, monkeypatch, jobs=3)
    assert got["stopped"].startswith("$") and B.spent(book) <= 6.5 * EACH
    assert sorted(got["by"].values()) == ["home", "not sent", "not sent"]


def test_work_that_is_there_already_is_not_written_over(book, monkeypatch):
    (book / "review/1-003").mkdir(parents=True, exist_ok=True)
    (book / "review/1-003/zones.json").write_text("somebody's")
    assert waiting(book) == ["1-002", "1-004"]
    copy, _ = B.lay(B.PASS["zones"], ["1-003"], book)
    (copy / "review/1-003/zones.json").write_text("another's")
    with pytest.raises(D.DeepSeekError, match="of its own"):
        B.home(B.PASS["zones"], "1-003", copy, book)
    B.remove("zones", book)


def test_a_page_somebody_has_claimed_is_left_to_them(book):
    assert dispatch.claim(book, dispatch.ZONING)["ref"] == "1-002"
    assert waiting(book) == ["1-003", "1-004"]


def test_the_copy_holds_nothing_made_of_its_pages(book):
    for r in ("1-002", "1-003"):
        (book / f"review/{r}").mkdir(parents=True, exist_ok=True)
        (book / f"review/{r}/zones.json").write_text("{}")
        (book / "llm/zones").mkdir(parents=True, exist_ok=True)
        (book / f"llm/zones/chukchi-{r}.xml").write_text("<a/>")
    copy, cwd = B.lay(B.PASS["zones"], ["1-002"], book)
    assert not (copy / "review/1-002/zones.json").exists()
    assert not (copy / "llm/zones/chukchi-1-002.xml").exists()
    assert (copy / "llm/zones/chukchi-1-003.xml").is_symlink()
    # Real files: a verb prints a path resolved, and a link's is the live book's.
    mine = copy / "mz/zones/chukchi-1-002.xml"
    assert mine.is_file() and not mine.is_symlink()
    assert (cwd / "harness/cli/__init__.py").is_file() and not (cwd / "harness").is_symlink()
    B.remove("zones", book)
    assert (book / "llm/zones/chukchi-1-003.xml").exists()


def test_the_copy_of_a_batch_that_is_running_is_not_taken_away(book):
    _, cwd = B.lay(B.PASS["zones"], ["1-002"], book)
    (cwd / B.OWNER).write_text(json.dumps({"pid": os.getppid()}))
    with pytest.raises(D.DeepSeekError, match="is running"):
        B.remove("zones", book)
    (cwd / B.OWNER).write_text(json.dumps({"pid": 2 ** 22 + 1}))
    B.remove("zones", book)                                 # its process is gone
    assert not cwd.exists()


@pytest.mark.parametrize("call,held", [
    ({"file_path": "{live}/jesup/book/review/1-002/zones.json"}, True),
    ({"file_path": "{copy}/jesup/book/review/../../../../../x"}, True),
    ({"command": "uv run harness zones check 1-002 --root {live}/jesup/book"}, True),
    ({"command": "uv run harness zones check 1-002 --root jesup/book", "workdir": "{live}"}, True),
    ({"command": "uv run harness zones check 1-002 --root jesup/book", "workdir": "{copy}"}, False),
    ({"command": "uv run harness zones check 1-002 --root jesup/book",
      "justification": "it stopped on {live}/jesup/rulings/harness.lock"}, False),
    ({"file_path": "{copy}/jesup/book/review/1-002/numbered.png"}, False),
    ({"command": "uv run harness zones check 1-002 --root jesup/book"}, False)])
def test_no_path_leads_back_to_the_live_book(tmp_path, call, held):
    live = tmp_path / "repo"
    copy = live / "scratch/deepseek-zones/book"
    shutil.copytree(REPO / ".claude/hooks", copy / ".claude/hooks")
    said = {k: v.format(live=live, copy=copy) for k, v in call.items()}
    q = subprocess.run(
        [copy / ".claude/hooks/in-copy.sh", copy / ".claude/hooks/zones-reviewer-guard.sh"],
        input=json.dumps({"tool_name": "read" if "file_path" in said else "bash",
                          "tool_input": said}),
        text=True, capture_output=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(copy)})
    assert (q.returncode == 2 and "outside your copy" in q.stderr) is held, q.stderr
    assert held or '"allow"' in q.stdout


def test_the_first_message_is_the_page_and_its_groundwork(book):
    copy, cwd = B.lay(B.PASS["zones"], ["1-002"], book)
    text, picture = B._pack_zones("1-002", "THE BLOCK", copy, cwd)
    assert text["text"].startswith("THE BLOCK") and "MainZone-P" in text["text"]
    assert picture["mimeType"] == "image/png"
    B.remove("zones", book)


def test_an_estimate_is_by_what_pages_have_cost_failures_and_all(book, monkeypatch):
    assert B.estimate("zones", 10, book)["usd"] is None     # nothing known, and no figure
    send(book, monkeypatch, **{"r1_003": "cut"})
    got = B.estimate("zones", 10, book)
    # Two pages home for five sessions, the guard's and both vain tries among them.
    assert got["by"] == 2 and got["middle"] == EACH
    assert got["usd"] == pytest.approx(10 * 5 * EACH / 2, abs=0.01)
    total = B.costs(book)[-1]
    assert total["pass"] == "ALL" and total["failed"] == 2 and total["pages"] == 2


def test_the_command_reports_and_sends_nothing_without_commit(book, capsys):
    assert main(["agents", "batch", "zones", "--root", str(book)]) == 0
    assert "nothing sent" in capsys.readouterr().err
    assert B.runs(book) == [] and waiting(book) == REFS


@pytest.mark.parametrize("change,said", [
    ({"limit_usd": 0}, "limit_usd"), ({"profile": None}, "profile"),
    ({"passes": {}}, "passes.zones.model")])
def test_settings_that_say_too_little_are_refused(book, change, said):
    p = book.parent / D.CONFIG
    p.write_text(json.dumps(json.loads(p.read_text()) | change))
    with pytest.raises(D.DeepSeekError, match=said):
        D.settings(book)


def test_a_model_without_a_price_is_refused(book):
    """The undated name is an older model at twice the price."""
    p = book.parent / D.CONFIG
    cfg = json.loads(p.read_text())
    cfg["passes"]["zones"]["model"] = "accounts/fireworks/models/deepseek-v4p1-flash"
    p.write_text(json.dumps(cfg))
    with pytest.raises(D.DeepSeekError, match="has no price"):
        D.settings(book)


def test_every_pass_is_on_the_flex_tier():
    """The same model at a lower price (the editor, 2027-01-01). The zone review ran on the
    standard one for a day, and it was the bill that said so."""
    for cfg in (REPO / "jesup").rglob("config/deepseek.json"):
        for name, one in json.loads(cfg.read_text(encoding="utf-8"))["passes"].items():
            assert one["model"].endswith("-flex"), f"{cfg}: {name}"


def _call(command: str, said: str) -> dict:
    return {"title": "bash", "rawInput": {"command": f"uv run harness {command}"},
            "rawOutput": {"output": said}}


def test_a_shared_file_s_fault_is_seen_past_a_command_that_does_not_read_it(tmp_path):
    (tmp_path / "jesup/edition").mkdir(parents=True)
    (tmp_path / "jesup/edition/x.md").write_text("")
    bad = _call("entity add f.md", f"ERROR: {tmp_path}/jesup/edition/x.md: no heading")
    other, again = _call("ruling list", "[0]:"), _call("entity add f.md", "committed: true")
    assert "no heading" in B.blocked_by(D.Session(calls=[bad, other]), tmp_path)
    assert B.blocked_by(D.Session(calls=[bad, again, other]), tmp_path) == ""   # mended since
    lock = _call("ruling add f.md", "ERROR: [Errno 30] Read-only file system: '/x/harness.lock'")
    assert "Read-only" in B.blocked_by(D.Session(calls=[lock, other]), tmp_path)


def test_a_reading_that_passed_its_check_is_done_though_it_was_cut_off():
    wrote = {"title": "write", "rawInput": {"file_path": "x/review/1-002/proposal.json"}}
    looked = {"title": "read", "rawInput": {"file_path": "x/review/1-002/proposal.json"}}
    good = _call("reading check 1-002 --path x/review/1-002/proposal.json", "# verdict\nexit: 0\n")
    bad = _call("reading check 1-002", "# verdict\nexit: 1\n")
    keyed = _call("reading set 1-002 4 --value x", "ok")
    for calls, done in (([wrote, good, looked], True), ([wrote, good, keyed], False),
                        ([good, wrote], False), ([wrote, bad], False), ([wrote], False),
                        ([keyed, good, {**_call("reading check 1-002", ""), "rawOutput": None}],
                         False)):
        assert B.checked(D.Session(calls=calls)) is done


def test_a_page_no_agent_could_have_accepted_is_not_sent(book, monkeypatch):
    monkeypatch.setitem(B.PASS, "zones", dataclasses.replace(
        B.PASS["zones"], bars=lambda ref, root: "a blot" if ref == "1-003" else ""))
    got = send(book, monkeypatch)
    assert got["by"] == {"1-002": "home", "1-003": "not sent: a blot", "1-004": "home"}
    assert waiting(book) == ["1-003"] and not any(r["ref"] == "1-003" for r in B.runs(book))


def test_the_next_agent_is_told_why_the_last_one_s_work_was_not_taken(book, monkeypatch):
    notes, real = [], B.Pass.first
    monkeypatch.setattr(B.Pass, "first", lambda self, ref, note, *a: (
        notes.append(note), real(self, ref, note, *a))[1])
    send(book, monkeypatch, r1_002="once")
    assert [n for n in notes if "an agent before you did not finish" in n]


@pytest.mark.parametrize("extra,has", [
    (B._entry_extra, "entity list|show|add"), (B._words_extra, "ruling claim|add|change"),
    (B._issues_extra, "issue claim|new|reply")])
def test_an_agent_is_told_its_commands_as_its_guard_has_them(extra, has):
    assert has in extra(Path("x"))
