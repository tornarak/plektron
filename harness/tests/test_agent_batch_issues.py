"""`agents batch issues`: a round over the finished edition sent to DeepSeek, by the stand-in of
`test_agent_batch`."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from harness import agent_batch as B
from harness import deepseek as D
from harness import issue_rounds as R
from harness import issues as I
from harness.cli import main
from harness.generate import generate
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_rulings_db import made

REPO = Path(__file__).resolve().parents[2]
MODEL = "model:deepseek-v4p1-flash-1214"
TEXT = ["They came to Uwelen in the spring, and teh spirits",
        "were angry with them for it."]
SLIP = ["new", "1-021", "--words", "teh spirits", "--reads", "the spirits", "--kind", "misprint",
        "--says", "a slip"]

pytestmark = pytest.mark.skipif(not (shutil.which("jq") and shutil.which("dolt")),
                                reason="the guards need jq, and the issues dolt")


@pytest.fixture
def book(tmp_path, monkeypatch):
    """A workspace's one book of one page, an issue of the editor's on it, queued to be read."""
    (ws := tmp_path / "jesup").mkdir()
    root = made(ws)
    stores(root, "1-021", [("MainZone-P", lines_at([nfd(t) for t in TEXT]))])
    entry(ws, "place:uwelen", canonical="Uwelen", aliases=[("Uwelen", True)])
    (ws / "config").mkdir(exist_ok=True)
    for f in (D.CONFIG, "config/keying.json", "config/handle.json"):
        shutil.copyfile(REPO / "jesup" / f, ws / f)
    generate("1-021", root)
    (program := tmp_path / "dsh").write_text(
        f"#!/bin/sh\nexec {sys.executable} {REPO}/harness/tests/standin_dsh.py \"$@\"\n")
    program.chmod(0o755)
    (tmp_path / "seen").mkdir()
    monkeypatch.setenv("STANDIN_SEEN", str(tmp_path / "seen"))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr(D, "PROGRAM", str(program))
    monkeypatch.setattr(R, "FILES", tmp_path / "scratch/issues")
    I.file(root, "page", "1-021", "is this page whole?", "ed")
    assert main(["issue", "queue", "r1", "pages", "--all", "--by", MODEL, "--commit",
                 "--root", str(root)]) == 0
    return root


def send(root, monkeypatch, issues: list, **do) -> dict[str, str]:
    monkeypatch.setenv("STANDIN_ISSUES", json.dumps({"pages-01": issues}))
    monkeypatch.setenv("STANDIN", json.dumps({"pages-01": do["does"]} if do else {}))
    got = B.Batch("issues", root, 1, ahead=0, round_="r1").run()
    return {r["ref"]: r["state"] for r in got["pages"]}


def test_what_an_agent_files_in_the_copy_is_filed_in_the_book(book, monkeypatch):
    got = send(book, monkeypatch, [SLIP, ["reply", "1", "it is whole"]])
    assert got == {"pages-01": "home"}
    eds, slip = I.load(book)
    assert [n["text"] for n in eds["notes"]] == ["it is whole"]
    assert (slip["quote"], slip["reads"], slip["by"], slip["round"], slip["ref"]) == (
        "teh spirits", "the spirits", MODEL, "r1/pages-01", "1-021")
    assert R.reconcile(book, "r1")[0]["state"] == "back"
    assert not (book.parents[1] / "scratch/deepseek-issues/one").exists()


def test_the_first_message_has_the_pages_and_what_is_filed_on_them(book):
    p = B.pass_of("issues", "r1")
    copy, cwd = B.lay(p, ["pages-01"], book)
    try:
        said = p.first("pages-01", "", book, copy, cwd)[0]["text"]
    finally:
        B.remove("issues", book)
    assert "[Uwelen](place:uwelen)" in said and "is this page whole?" in said
    assert p.agent(book).name == "proofreader.md"
    assert list(p.waiting(book)) == ["pages-01"]


def test_a_batch_that_stopped_is_done_again_from_nothing(book, monkeypatch):
    """What the first try filed is not left for the second to be refused."""
    I.file(book, "words", "1-021", "a slip", MODEL, quote="teh spirits", reads="the spirits",
           kind="misprint", round_="r1/pages-01")
    I.forget(book, "r1/pages-01")
    assert [x["by"] for x in I.load(book)] == ["ed"]
    assert send(book, monkeypatch, [SLIP], does="once") == {"pages-01": "home"}
    assert len(I.load(book)) == 2


def test_what_the_book_has_already_is_not_filed_twice(book, monkeypatch):
    I.file(book, "words", "1-021", "seen", "ed", quote="teh spirits", reads="the spirits",
           kind="misprint")
    monkeypatch.setattr(B.Issues, "stores", lambda self, refs, root, copy: (
        B.Entries.stores(self, refs, root, copy), I.forget(copy, "")))
    assert send(book, monkeypatch, [SLIP]) == {"pages-01": "home"}
    assert [x["by"] for x in I.load(book)] == ["ed", "ed"]
