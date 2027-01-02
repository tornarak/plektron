"""A round of rulings: cut once, claimed by its agents, read over row by row, and what is left
of it answered by the editor."""
from __future__ import annotations

import json
import shutil

import pytest

from harness import rounds as R
from harness import rulings_db as db
from harness.cli import main
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_rulings_db import SPIRITS, UWELEN, batch, made, rows, run

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
A, C = "model:a", "model:c"


@pytest.fixture
def book(tmp_path):
    return made(tmp_path)


def said(capsys, root, *argv) -> dict:
    capsys.readouterr()
    code = main(["ruling", *argv, "--json", "--root", str(root)])
    return {"code": code, "out": json.loads(capsys.readouterr().out or "null")}


def queue(root, id_="r1") -> None:
    assert run(root, "queue", id_, "--all", "--what", "a trial", "--by", A, "--commit") == 0


def answers(root, *lines: str, name="r.md", also: tuple[str, ...] = ()) -> str:
    return batch(root, "| table | row | says |\n" + "\n".join(lines), *also, name=name)


def test_a_round_is_cut_once_and_each_batch_claimed_once(book, capsys):
    queue(book)
    before = R.load(book, "r1")
    got = said(capsys, book, "claim", "r1", "word")
    words = [w["key"] for w in got["out"]["word"]]
    assert "Uwe'len" in words and got["out"]["batch"]["batch"] == "word-01"
    assert run(book, "claim", "r1", "word") == 1            # one batch, and it is taken
    # What another agent answers meanwhile does not move the batches under anyone.
    assert run(book, "add", batch(book, UWELEN), "--by", "model:b", "--commit") == 0
    assert R.load(book, "r1") == before
    assert run(book, "queue", "r1", "--all", "--what", "x", "--by", A, "--commit") != 0


def test_two_rounds_never_ask_one_question(book, capsys):
    queue(book)
    assert said(capsys, book, "queue", "r2", "--all", "--what", "x", "--by", A)["out"] == []
    # What a round's agent came back without is there to be asked again.
    b = R.load(book, "r1")["batches"][-1]
    f = batch(book, UWELEN, name=f"r1-{b['id']}.md")
    assert run(book, "claim", "r1", "word") == 0
    assert run(book, "add", f, "--by", A, "--round", "r1", "--commit") == 0
    got, = said(capsys, book, "queue", "r2", "--all", "--what", "x", "--by", A)["out"]
    assert got["word"] == len(b["asks"]["word"])            # its language, and now a meaning


def test_a_batch_nobody_brought_back_is_offered_again(book, capsys):
    queue(book)
    assert run(book, "claim", "r1", "word") == 0
    got = said(capsys, book, "reconcile", "r1")
    assert got["code"] == 1 and got["out"]["batches"][-1]["state"] == "out"
    assert run(book, "reconcile", "r1", "--release", "--commit") == 1
    assert run(book, "claim", "r1", "word") == 0


def test_only_a_row_somebody_answered_by_name_is_read(book, capsys):
    queue(book)
    f = batch(book, UWELEN, SPIRITS, name="r1-word-01.md")
    assert run(book, "add", f, "--by", A, "--round", "r1", "--commit") == 0
    got = said(capsys, book, "review", "r1", "--by", C)["out"]
    assert got["left"]["unread"] == 3 and len(got["rows"]) == 3
    assert any("Uwe'len" in s for r in got["rows"] for s in r["at"])
    assert run(book, "review", "r1", "--by", C, "--commit") == 2    # nothing marks a round
    assert run(book, "review", "r1", "--by", C, "--commit", "--answers", answers(
        book, "| language | Uwe'len | right |",
        also=('| form | lang | note |\n| ke\'let | kpy | "or spirits, went there" |',))) == 0
    now = rows(book, "language")
    assert (now[nfd("Uweˊlen")]["by"], now[nfd("Uweˊlen")]["review"]) == (A, C)
    assert (now[nfd("keˊlet")]["lang"], now[nfd("keˊlet")]["review"]) == ("kpy", C)
    assert now[nfd("Keˊlet")]["review"] == "mz"
    assert "1 row(s) nobody" in json.dumps(said(capsys, book, "reconcile", "r1")["out"])


def test_nobody_reads_over_what_they_wrote(book, capsys):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    got = said(capsys, book, "review", "--by", A)["out"]
    assert got["left"]["written_by_you"] == 1 and got["rows"] == []
    f = answers(book, "| language | Uwe'len | right |")
    assert run(book, "review", "--by", A, "--answers", f, "--commit") == 1
    assert run(book, "review", "--by", "ed", "--answers", f, "--commit") == 2


def test_an_answer_that_cannot_stand_takes_none_of_them_in(book, capsys):
    assert run(book, "add", batch(book, UWELEN, SPIRITS), "--by", A, "--commit") == 0
    f = answers(book, "| language | Uwe'len | right |", "| language | no'body | right |")
    assert run(book, "review", "--by", C, "--answers", f, "--commit") == 1
    f = answers(book, "| language | Uwe'len | fine |")
    assert run(book, "review", "--by", C, "--answers", f, "--commit") == 1
    assert {r["review"] for r in db.read(book, "language")} == {"mz"}


def test_coordinators_share_a_round_between_them(book, capsys):
    assert run(book, "add", batch(book, UWELEN, SPIRITS), "--by", A, "--commit") == 0
    parts = [[r["row"] for r in said(capsys, book, "review", "--by", C, "--share",
                                     f"{k}/2")["out"]["rows"]] for k in (1, 2)]
    assert sorted(parts[0] + parts[1]) == ["Ke'let", "Uwe'len", "ke'let"]


DOUBT = "| about | named | answer | note |\n| language | Uwe'len | ypk | the Eskimo live there |"


def test_a_hyphens_word_is_no_word_of_the_lexicon(book):
    """`rulings/hyphen` is keyed by a `word`, and has no form to be a spelling of it."""
    rows_ = [("hyphen", {"word": "foot-hold", "ruling": "keep"}),
             ("dictionary", {"form": "tala", "word": "tale"})]
    assert R._doubtful(book, rows_) == {
        ("dictionary", "tala"): "tied to another word as its spelling"}


def test_a_doubt_waits_for_the_editor_and_goes_with_the_answer(book, capsys):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    assert run(book, "add", batch(book, DOUBT), "--by", "model:b", "--commit") == 0
    q, = said(capsys, book, "doubts")["out"]
    assert (q["row"], q["stands"]["lang"], q["said"][0]["answer"]) == ("Uwe'len", "ckt", "ypk")
    assert run(book, "answer", "language", "Uwe'len", "--set", "lang=ypk", "--commit") == 0
    r = rows(book, "language")[nfd("Uweˊlen")]
    assert (r["lang"], r["by"], r["review"]) == ("ypk", "ed", "ed")
    assert db.read(book, "doubt") == []


def test_a_doubt_is_dismissed_or_the_row_stands_as_it_is(book, capsys):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    for settle in (["--dismiss"], []):
        assert run(book, "add", batch(book, DOUBT), "--by", "model:b", "--commit") == 0
        assert run(book, "answer", "language", "Uwe'len", *settle, "--commit") == 0
        assert db.read(book, "doubt") == []
    r = rows(book, "language")[nfd("Uweˊlen")]
    assert (r["lang"], r["by"], r["review"]) == ("ckt", A, "ed")


def test_the_coordinator_can_leave_a_row_for_the_editor(book, capsys):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    f = batch(book, DOUBT, name="r.md")
    assert run(book, "review", "--by", C, "--answers", f, "--commit") == 0
    assert rows(book, "language")[nfd("Uweˊlen")]["review"] == C
    assert db.unread(book) == 0 and len(said(capsys, book, "doubts")["out"]) == 1


def test_a_database_made_before_there_were_doubts_is_read_as_it_is(book):
    d = db.home(book)
    db._sql(d, "drop table doubt; call dolt_commit('-Am', 'older');")
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    assert db.read(book, "doubt") == [] and db._fresh(d).lacks == {"doubt"}
    assert run(book, "add", batch(book, DOUBT), "--by", "model:b", "--commit") == 0
    assert len(db.read(book, "doubt")) == 1


@pytest.mark.parametrize("table, name, given", [
    ("misprint", "1-021/spring", ["corrected=springs"]),
    ("page_join", "1-021", ["ruling=fresh", "note=a new sentence"]),
    ("line_swap", "mz_1-021_l1_1/mz_1-021_l1_2", []),
    ("band", "mz_1-021_l1_1/mz_1-021_l1_2", ["kind=quote"]),
    ("compound", "ke'let-wife", ["part=wife"]),
    ("dictionary", "Uwe'len", ["description=a village"]),
])
def test_one_command_answers_in_every_table(book, table, name, given):
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    say = [x for g in given for x in ("--set", g)] or ["--note", "read them in turn"]
    assert run(book, "answer", table, name, *say, "--commit") == 0
    r, = db.read(book, table)
    assert (r["by"], r["review"]) == ("ed", "ed")
    assert all(r[g.split("=")[0]] == g.split("=")[1] for g in given)


def test_a_misprint_on_two_lines_of_a_page_wants_its_line(book, capsys):
    assert run(book, "answer", "misprint", "1-021/the", "--set", "corrected=teh") == 1
    assert "mz_1-021_l1_1" in capsys.readouterr().out


def test_a_word_the_book_says_nothing_of_is_asked_about_once(book, capsys):
    from harness import questions as Q
    assert run(book, "add", batch(book, UWELEN), "--by", A, "--commit") == 0
    row = lambda: [r["row"] for r in Q.ask(book, ["1-021"], ("word",))["word"]]
    assert "Uwe'len" in row()
    assert run(book, "add", batch(book, "| form | word | gloss | description | note |\n"
                                  "| Uwe'len | | | | a bare name in a list |"),
               "--by", A, "--commit") == 0
    assert "Uwe'len" not in row()


def test_a_word_is_ruled_twice_by_an_agent_that_sees_nothing_of_the_first(
        book, capsys, monkeypatch):
    from harness import rulings_twice as W
    monkeypatch.setattr(W, "read_twice", lambda root: 1.0)
    assert run(book, "add", batch(book, UWELEN, SPIRITS), "--by", A, "--commit") == 0
    assert run(book, "add", batch(book, "| about | named | answer | note |\n"
                                  "| language | Uwe'len | ypk | it may be |"),
               "--by", A, "--commit") == 0
    names = ["Uwe'len", "ke'let", "Ke'let"]
    assert run(book, "review", "--by", C, "--commit", "--answers", answers(
        book, *(f"| language | {n} | right |" for n in names))) == 0
    (book / "tei").mkdir(exist_ok=True)
    (book / "tei" / f"{W.stem(book)}-1-021.xml").write_text("<foreign xml:lang='ckt'/>")
    (book / "tei" / "corpus-header.xml").write_text("<teiHeader/>")
    assert run(book, "twice", "--by", "model:b", "--commit") == 0
    copy, id_ = W.copy_of(book), W.laid(book)
    assert [p.name for p in (copy / "tei").iterdir()] == ["corpus-header.xml"]
    assert db.read(copy, "language") == [] and len(db.read(book, "language")) == 3
    assert db.read(copy, "doubt") == []
    assert run(copy, "claim", id_, "word") == 0
    f = batch(book, UWELEN.replace("| ckt", "| ypk"), SPIRITS, name=f"{id_}-word-01.md")
    assert run(copy, "add", f, "--by", "model:b", "--round", id_, "--commit") == 0
    got = said(capsys, book, "twice", "--commit")["out"]
    assert (got["twice"], got["differ"], got["open"], got["wrong"]) == (3, 1, 1, 0)
    assert not copy.exists() and rows(book, "language")[nfd("Uweˊlen")]["lang"] == "ckt"
    q, = said(capsys, book, "doubts")["out"]
    assert (q["row"], q["said"][0]["answer"]) == ("Uwe'len", "lang=ypk")
    assert run(book, "answer", "language", "Uwe'len", "--set", "lang=ypk", "--commit") == 0
    got = said(capsys, book, "twice")["out"]
    assert (got["open"], got["wrong"], got["to_rule"]) == (0, 1, 0)


def test_a_batch_is_no_longer_than_an_agent_is_shown_of_it(tmp_path, monkeypatch):
    """Measured in bytes: 16 words of the *Materials*, 22,000 letters of Cyrillic, printed 31
    KB, and an agent saw one of them."""
    monkeypatch.setattr(R.Q, "full", lambda kind, rows, root: rows)
    words = [{"key": f"w{i}", "lines": "ы" * 3000} for i in range(12)]
    got = R._words(tmp_path, {"word": words, "hyphen": []})
    assert [len(b["word"]) for b in got] == [3, 3, 3, 3]


def test_a_word_on_hundreds_of_lines_is_claimed_with_some_of_them():
    """`Emeˊmqut` of *The Koryak* stands on 926 lines: its batch printed 467 KB, and the agent
    saw neither them nor the five hyphens after them."""
    lines = [{"line": f"l{i}", "text": "x" * 300, "said": "his name" if i == 501 else ""}
             for i in range(900)]
    asked = {"word": [{"key": "Eme'mqut", "called": ["a"], "occurrences": lines}],
             "hyphen": [{"row": "dog-skin"}]}
    got = R._in_one_print(asked)
    w, = got["word"]
    at = [int(o["line"][1:]) for o in w["occurrences"]]
    assert R._size(got) <= R.BYTES and got["hyphen"] == asked["hyphen"]
    assert len(at) + w["more_lines"] == 900 and len(at) > 40
    assert 501 in at and at == sorted(at) and at[0] < 50 and at[-1] > 850
    few = {"word": [{"key": "a", "occurrences": lines[:5]}]}
    assert R._in_one_print(few) is few


def test_a_word_waits_until_its_hyphen_is_ruled(tmp_path, monkeypatch):
    asked = {"word": [{"row": f, "form": f} for f in ("dog-skin", "sled")],
             "hyphen": [{"row": "dog-skin", "word": "dog-skin"}]}
    monkeypatch.setattr(R.Q, "ask", lambda *a: asked)
    monkeypatch.setattr(R.Q, "full", lambda kind, rows, root: rows)
    got = R.cut(tmp_path, "r1", ["1-001"], A)
    assert got["after_hyphen"] == ["dog-skin"]
    assert [b["asks"] for b in got["batches"]] == [{"word": ["sled"], "hyphen": ["dog-skin"]}]
