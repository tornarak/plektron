"""`agents batch entry`: a round of names sent to DeepSeek, by the stand-in of `test_agent_batch`."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from harness import agent_batch as B
from harness import deepseek as D
from harness import entities as E
from harness import rounds as R
from harness.cli import main
from harness.tests.test_entities import entry
from harness.tests.test_generate import lines_at, stores
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_rulings_db import made, run

REPO = Path(__file__).resolve().parents[2]
MODEL = "model:deepseek-v4p1-flash-1214"
TEXT = ["In spring he met Stadukhin at the fair of Pantelikha.",
        "There was no news of Stadukhin from the sea."]
#: It names what the batch before it makes.
STADUKHIN = """| entry | name | within | description |
|---|---|---|---|
| person:stadukhin | Stadukhin | | A Cossack who was at [[place:pantelikha]]. |

| entry | spelling | auto | note |
|---|---|---|---|
| person:stadukhin | Stadukhin | yes | |
"""
PANTELIKHA = """| entry | name | within | description |
|---|---|---|---|
| place:pantelikha | Pantelikha | | A village with a fair. |

| entry | spelling | auto | note |
|---|---|---|---|
| place:pantelikha | Pantelikha | yes | |
"""

pytestmark = pytest.mark.skipif(not (shutil.which("jq") and shutil.which("dolt")),
                                reason="the guards need jq, and the rulings dolt")


@pytest.fixture
def book(tmp_path, monkeypatch):
    """A workspace's one book, two names of it queued, each a batch of its own."""
    (ws := tmp_path / "jesup").mkdir()
    root = made(ws)
    stores(root, "1-022", [("MainZone-P", lines_at([nfd(t) for t in TEXT]))])
    entry(ws, "place:markova", canonical="Markova", aliases=[("Markova", True)])
    (ws / "config").mkdir()
    for f in (D.CONFIG, "config/keying.json", "config/handle.json"):
        shutil.copyfile(REPO / "jesup" / f, ws / f)
    (program := tmp_path / "dsh").write_text(
        f"#!/bin/sh\nexec {sys.executable} {REPO}/harness/tests/standin_dsh.py \"$@\"\n")
    program.chmod(0o755)
    (tmp_path / "seen").mkdir()
    monkeypatch.setenv("STANDIN_SEEN", str(tmp_path / "seen"))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr(D, "PROGRAM", str(program))
    monkeypatch.setattr(R, "WORDS", 1)
    assert run(root, "queue", "e1", "1-022", "--agent", "entry", "--what", "x", "--by", MODEL,
               "--commit") == 0
    return root


def batches(root) -> dict[str, str]:
    """`{the name asked about: its batch}`."""
    return {b["questions"]["no_entry"][0]["name"]: b["id"] for b in R.load(root, "e1")["batches"]}


def send(root, monkeypatch, tables: dict[str, str], **do) -> dict[str, str]:
    of = batches(root)
    monkeypatch.setenv("STANDIN_TABLES", json.dumps({of[k]: v for k, v in tables.items()}))
    monkeypatch.setenv("STANDIN", json.dumps({of[k]: v for k, v in do.items()}))
    got = B.Batch("entry", root, 1, ahead=0, round_="e1").run()
    return {r["ref"]: r["state"] for r in got["pages"]}


def test_what_two_agents_filed_in_the_copy_is_filed_in_the_book(book, monkeypatch):
    got = send(book, monkeypatch, {"Stadukhin": STADUKHIN, "Pantelikha": PANTELIKHA},
               Stadukhin="cut")                         # filed is done, however it ended
    assert set(got.values()) == {"home"}
    store = E.load(book)
    assert {"person:stadukhin", "place:pantelikha"} <= set(store)
    assert {r["state"] for r in R.reconcile(book, "e1")} == {"back"}
    assert R.filed(book, "e1")["entries"] == ["place:pantelikha", "person:stadukhin"]
    assert (book / "review/_rounds/e1/said/entry-01.md").read_text() == "entry-01 is done.\n"
    assert not (book.parents[1] / "scratch/deepseek-entry/one").exists()


def test_the_lines_an_agent_was_shown_in_the_copy_are_not_asked_about_again(book, monkeypatch):
    """A spelling its batch did not show is filed once its lines are read, and they were."""
    table = PANTELIKHA + "| place:pantelikha | spring | yes | |\n"
    got = send(book, monkeypatch, {"Pantelikha": table, "Stadukhin": STADUKHIN})
    assert set(got.values()) == {"home"}


def test_a_batch_brings_home_those_filed_before_it(book, monkeypatch):
    """Their agents may be writing their reports still, and it may name what they made."""
    real, first = B.Entries.home, batches(book)["Pantelikha"]
    monkeypatch.setattr(B.Entries, "home", lambda self, ref, *a: ref != first and real(self, ref, *a))
    send(book, monkeypatch, {"Stadukhin": STADUKHIN, "Pantelikha": PANTELIKHA})
    assert R.filed(book, "e1")["entries"] == ["place:pantelikha", "person:stadukhin"]


def test_a_batch_that_filed_nothing_is_offered_again(book, monkeypatch):
    got = send(book, monkeypatch, {"Stadukhin": STADUKHIN, "Pantelikha": PANTELIKHA},
               Stadukhin="empty")
    left = batches(book)["Stadukhin"]
    assert got[left] == "it stopped, and filed nothing"
    assert list(B.pass_of("entry", "e1").waiting(book)) == [left]
    assert "place:pantelikha" in E.load(book) and "person:stadukhin" not in E.load(book)


def test_what_the_book_refuses_is_kept_and_not_done_again(book, monkeypatch):
    """Somebody wrote the entry in the book while the agent wrote it in the copy."""
    real = B.Entries.home

    def home(self, ref, copy, root):
        entry(book.parent, "place:pantelikha", canonical="Pantelikha", aliases=[("Pantelikha", True)])
        real(self, ref, copy, root)
    monkeypatch.setattr(B.Entries, "home", home)
    got = send(book, monkeypatch, {"Stadukhin": STADUKHIN, "Pantelikha": PANTELIKHA},
               Stadukhin="empty")
    mine = batches(book)["Pantelikha"]
    assert "the book refused" in got[mine]
    assert sum(r["ref"] == mine for r in B.runs(book)) == 1
    assert mine not in B.pass_of("entry", "e1").waiting(book)
    assert (book.parents[1] / R.file_of("e1", mine)).read_text() == PANTELIKHA


def test_the_copy_s_entries_and_rulings_are_its_own(book):
    copy, _ = B.lay(B.pass_of("entry", "e1"), ["entry-01"], book)
    for p in ("edition/entities/place/markova.md", "rulings"):
        assert not (copy.parent / p).is_symlink()
        assert (copy.parent / p).resolve() != (book.parent / p).resolve()
    assert all(not p.is_symlink() for p in (copy / "mz").glob("*.json"))
    B.remove("entry", book)


def test_what_is_settled_of_a_book_beside_it_meanwhile_is_not_the_copy_s(book):
    """A language given to one book stopped every agent at work on another."""
    (other := book.parent / "two").mkdir()
    (other / "project.json").write_text('{"stem": "other"}')
    (other / "gt").mkdir()
    (other / "mz/ocr").mkdir(parents=True)
    (other / "mz/census.json").write_text("{}")
    for name in ("entry", "zones"):
        copy, _ = B.lay(B.pass_of(name, "e1"), [], book)
        (other / "project.json").write_text('{"stem": "other", "native_langs": ["new"]}')
        assert (copy.parent / "two/project.json").read_text() == '{"stem": "other"}'
        assert (copy.parent / "two/gt").is_symlink()
        mz = copy.parent / "two/mz"                     # a verb writes there as it reads
        assert (mz / "ocr").is_symlink() and not (mz.is_symlink() or (mz / "census.json").is_symlink())
        assert not any((p / "config").is_symlink() for p in (copy, copy.parent))
        (other / "project.json").write_text('{"stem": "other"}')
        B.remove(name, book)


def test_a_round_is_sent_under_the_model_s_own_name(book, capsys):
    assert run(book, "queue", "e2", "1-021", "--agent", "entry", "--what", "x", "--by", "model:a",
               "--commit") == 0
    with pytest.raises(D.DeepSeekError, match="queue it --by model:deepseek"):
        B.to_send(B.pass_of("entry", "e2"), book)
    ask = ["agents", "batch", "entry", "--root", str(book)]
    assert main(ask) == 2
    assert main([*ask, "--round", "e1"]) == 0
    assert "nothing sent" in capsys.readouterr().err


def test_one_batch_s_refusal_is_not_said_of_another(book, monkeypatch, tmp_path):
    """The batch whose agent ends files those before it, and is held to its own errors."""
    import dataclasses
    import os
    p = B.pass_of("entry", "e1")
    copy = tmp_path / "copy"
    for root in (copy, book):
        (p._round(root) / "back").mkdir(parents=True, exist_ok=True)
    for n, b in enumerate("abc"):
        f = p._round(copy) / "back" / b
        f.write_text("")
        os.utime(f, (n + 1, n + 1))
    monkeypatch.setattr(B.Entries, "_file", lambda self, ref, *a: ["a's own"] if ref == "a" else [])
    p = dataclasses.replace(p, done={})
    p.home("c", copy, book)
    p.home("b", copy, book)
    with pytest.raises(B.Refused, match="a's own"):
        p.home("a", copy, book)


def test_a_batch_the_book_has_back_is_not_offered(book):
    p, one = B.pass_of("entry", "e1"), batches(book)["Stadukhin"]
    (p._round(book) / "back").mkdir(parents=True, exist_ok=True)
    (p._round(book) / "back" / one).write_text("")
    assert one not in p.waiting(book)


LANGUAGE = """| form | lang | note |
|---|---|---|
| Uwe'len | ckt | "the fair of {Uwe'len} where they met" |
"""


def test_a_round_of_words_goes_out_and_comes_home(book, monkeypatch):
    from harness import rulings_db as db
    line = nfd("In spring he came to the fair of Uweˊlen where they met.")
    stores(book, "1-023", [("MainZone-P", lines_at([line]))])
    assert run(book, "queue", "w1", "1-023", "--agent", "word", "--what", "x", "--by", MODEL,
               "--commit") == 0
    of = [b["id"] for b in R.load(book, "w1")["batches"]]
    monkeypatch.setenv("STANDIN_TABLES", json.dumps({of[0]: LANGUAGE}))
    monkeypatch.setenv("STANDIN", "{}")
    got = B.Batch("words", book, 1, ahead=0, round_="w1").run()
    assert [r["state"] for r in got["pages"]] == ["home"], got
    assert [r["form"] for r in db.read(book, "language")] == [nfd("Uweˊlen")]
    assert B.runs(book)[-1]["pass"] == "words"
