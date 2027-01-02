"""How far a book has got, a stage at a time and on whose word (`harness/progress.py`)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from harness import figures, layout, pipeline
from harness import progress as P
from harness.tests.conftest import write_project


def put(root: Path, rel: str, text: str = "x") -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture
def book(tmp_path):
    """Three pages of text and a plate: one page read by a person, two by a model, one of
    those not built."""
    root = write_project(tmp_path / "ws" / "b")
    for n in (21, 22, 23, 24):
        put(root, f"scans/chukchi-1-0{n}.png")
    put(root, "gt/zones/_plate.lst", "chukchi-1-024.xml\n")
    for store, n in (("gt", 21), ("llm", 22), ("llm", 23)):
        put(root, f"{store}/zones/chukchi-1-0{n}.xml")
        put(root, f"{store}/ocr/chukchi-1-0{n}.xml")
    put(root, "tei/chukchi-1-021.xml", '<p resp="#gt"/><p resp="#mz"/><p resp="#ed"/>')
    put(root, "tei/chukchi-1-022.xml", '<p resp="#llm"/>')
    return root


def asks(monkeypatch, **rows):
    monkeypatch.setattr(P, "ask", lambda root, refs, kinds: {k: rows.get(k, []) for k in kinds})


def stage(got: dict, name: str) -> dict:
    return next(s for s in got["stages"] if s["name"] == name)


def test_the_stages_count_pages_of_text_and_say_whose_work_they_are(book, monkeypatch):
    asks(monkeypatch)
    got = P.count(book)
    assert got["pages"] == 3                                    # not the plate
    assert [s["name"] for s in got["stages"]] == ["zoned", "transcribed", "ruled", "proofread"]
    for name in ("zoned", "transcribed"):
        assert stage(got, name) == {"name": name, "done": 3, "by": {"gt": 1, "llm": 2}}
    assert stage(got, "ruled") == {"name": "ruled", "done": 2, "of": "marks",
                                   "by": {"ed": 1, "gt": 1, "llm": 1, "mz": 1}}


def test_a_question_counts_against_every_page_it_stands_on(book, monkeypatch):
    word = {"ref": "1-021", "occurrences": [{"line": "mz_1-021_l1"}, {"line": "mz_1-022_l3"}]}
    asks(monkeypatch, word=[word])
    assert stage(P.count(book), "ruled")["done"] == 0
    asks(monkeypatch, hyphen=[{"ref": "1-021", "refs": ["1-021", "1-022"]}])
    assert stage(P.count(book), "ruled")["done"] == 0
    asks(monkeypatch, which_entry=[{"ref": "1-022"}])
    assert stage(P.count(book), "ruled")["done"] == 1


def test_names_with_no_entry_and_what_proofreading_settles_are_not_asked_about(book, monkeypatch):
    seen = []
    monkeypatch.setattr(P, "ask", lambda root, refs, kinds: seen.extend(kinds) or {})
    P.count(book)
    assert {"band", "word", "hyphen"} <= set(seen)
    assert not {"no_entry", "spelling", "picture_text"} & set(seen)


def test_a_book_not_built_has_none_ruled_and_is_not_asked(book, monkeypatch):
    shutil.rmtree(book / "tei")
    monkeypatch.setattr(P, "ask", lambda *a: pytest.fail("nothing is built to ask about"))
    assert stage(P.count(book), "ruled") == {"name": "ruled", "done": 0, "by": {}, "of": "marks"}


def _round(root: Path, name: str, what: str, back: dict[str, list[str]], out=()) -> None:
    at = f"review/_rounds/issues/{name}"
    put(root, f"{at}/queue.json", json.dumps({"what": what, "batches": [
        {"id": b, "asks": refs} for b, refs in [*back.items(), *out]]}))
    for b in back:
        put(root, f"{at}/back/{b}")


def test_agents_have_read_the_pages_that_came_back_each_once(book, monkeypatch):
    asks(monkeypatch)
    assert stage(P.count(book), "proofread")["done"] is None          # no round here: not 0
    _round(book, "r1", "pages", {"pages-01": ["1-021"]}, [("pages-02", ["1-023"])])
    _round(book, "r2", "pages", {"pages-01": ["1-021", "1-022", "1-024"]})
    _round(book, "r3", "links", {"links-01": ["place:x"]})
    assert stage(P.count(book), "proofread")["done"] == 2


def test_issues_are_told_apart_by_who_filed_them(book, monkeypatch):
    asks(monkeypatch)
    monkeypatch.setattr(P.issues, "load", lambda root: [
        {"by": "ed"}, {"by": "model:a"}, {"by": "model:a/reads"}])
    monkeypatch.setattr(P.rulings_db, "token", lambda root: b"x")
    assert stage(P.count(book), "proofread")["by"] == {"ed": 1, "llm": 2}
    monkeypatch.setattr(P.rulings_db, "token", lambda root: None)
    assert stage(P.count(book), "proofread")["by"] is None         # no database: nobody knows


def _said(root: Path, **more) -> None:
    p = root / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | more))
    layout._project.cache_clear()


def test_what_was_found_before_the_tracker_is_said_apart(book, monkeypatch):
    asks(monkeypatch)
    _said(book, issues_before={"n": 7, "until": "2026-12-28", "basis": "commits"})
    got = stage(P.count(book), "proofread")
    assert P.label(got | {"done": 3, "by": {"ed": 1, "llm": 2}}, 3) == \
        "3/3 proofread (1 #ed and at least 7 before the tracker, 2 #llm issues)"


@pytest.mark.parametrize("bad", [7, {"n": 7}, {"n": -1, "until": "2026-12-28", "basis": "x"},
                                 {"n": 7, "until": "then", "basis": "x"}])
def test_a_malformed_count_from_before_the_tracker_is_refused(book, bad):
    _said(book, issues_before=bad)
    with pytest.raises(layout.ProjectError, match="issues_before"):
        layout.issues_before(book)
    layout._project.cache_clear()


def test_what_is_printed_on_a_bar():
    say = lambda **s: P.label({"name": "zoned"} | s, 802)
    assert say(done=802, by={"llm": 802}) == "802/802 zoned (802 #llm)"
    assert say(done=802, by={"llm": 801, "gt": 1}) == "802/802 zoned (1 #gt, 801 #llm)"
    assert say(done=0, by={}) == "0/802 zoned"
    assert say(name="ruled", done=444, of="marks", by={"ed": 32, "llm": 18969}) == \
        "444/802 ruled (32 #ed, 18,969 #llm marks)"
    assert say(name="proofread", done=451, of="issues", by={"ed": 0, "llm": 642}) == \
        "451/802 proofread (0 #ed, 642 #llm issues)"
    assert say(name="proofread", done=None, of="issues", by={"ed": 4, "llm": 0}) == \
        "proofread: no round recorded (4 #ed, 0 #llm issues)"
    assert say(name="proofread", done=None, of="issues", by=None) == "proofread: no round recorded"


def test_a_bar_is_as_long_as_its_pages_and_divided_by_rank_in_order():
    bar = lambda **s: [(p["rank"], p["share"]) for p in P.bar({"name": "ruled"} | s, 10)]
    assert bar(done=5, by={"mz": 1, "llm": 2, "ed": 1}) == [
        ("ed", 12.5), ("llm", 25.0), ("mz", 12.5), ("none", 50.0)]
    assert bar(done=10, by={"ed": 0, "llm": 3}) == [("llm", 100.0)]
    # What was found before the tracker was the editor's.
    assert bar(done=10, by={"ed": 1, "llm": 5}, before=4) == [("ed", 50.0), ("llm", 50.0)]
    for nothing in ({"done": None, "by": {"ed": 4}}, {"done": 0, "by": {}}):
        assert bar(**nothing) == [("none", 100.0)]


def test_each_part_of_a_bar_says_what_it_is():
    said = lambda total=10, **s: [p["said"] for p in P.bar(s, total)]
    assert said(name="zoned", done=10, by={"gt": 1, "llm": 9}) == [
        "1 page, checked by a person against the scan (#gt)",
        "9 pages, by a model (#llm)"]
    assert said(name="ruled", done=4, of="marks", by={"ed": 1, "mz": 1999}) == [
        "1 of 2,000 marks, by the editor (#ed)", "1,999 of 2,000 marks, by rule (#mz)",
        "6 pages not done"]
    assert said(name="proofread", done=10, of="issues", by={"ed": 1, "llm": 9}, before=40) == [
        "41 issues, found by the editor (#ed), at least 40 of them before there was a tracker",
        "9 issues, found by a model (#llm)"]
    assert said(name="proofread", done=None, of="issues", by={"ed": 4, "llm": 0}) == [
        "No agent has proofread it on record. 4 issues, found by the editor (#ed)"]


def test_the_bar_itself_says_only_how_far():
    assert P.title({"name": "ruled", "done": 444, "by": {"llm": 3}}, 802) == "444/802 ruled"
    assert P.title({"name": "proofread", "done": None, "by": None}, 802) == "proofread: no round recorded"


def test_the_count_is_kept_and_read_back(book, monkeypatch):
    asks(monkeypatch)
    assert P.kept(book) is None
    got = P.count(book)
    P.keep(book, got)
    assert P.kept(book) == got
    from harness import provenance
    assert provenance.decode(json.loads((book / P.KEPT).read_text())["by"]).kind == "rule"
    (book / P.KEPT).write_text("{")
    assert P.kept(book) is None


def test_the_census_reads_each_list_once_however_many_pages(book, monkeypatch):
    """*The Koryak*'s took twenty seconds: its lists were read again for every page."""
    reads = []
    real = figures._read_lst
    monkeypatch.setattr("harness.zones._read_lst", lambda p: reads.append(p) or real(p))
    pipeline.survey(["1-022"], book)
    one = len(reads)
    reads.clear()
    pipeline.survey(["1-022", "1-023"], book)
    assert len(reads) == one


def test_a_last_count_is_made_again_when_old_and_one_at_a_time(book, monkeypatch):
    began = []

    class Counting:
        done = None

        def __init__(self, argv, **_):
            began.append(argv)

        def poll(self):
            return self.done
    monkeypatch.setattr(P.subprocess, "Popen", Counting)
    monkeypatch.setattr(P, "_counting", None)
    assert P.refresh([book]) and began[0][-3:] == ["site", "progress", str(book)]
    assert not P.refresh([book])                                # the first is still at it
    Counting.done = 0
    P.keep(book, {"pages": 0})
    assert not P.refresh([book])                                # and has just been
    monkeypatch.setattr(P, "FRESH", -1)
    assert P.refresh([book]) and len(began) == 2
