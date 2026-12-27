"""What a book's text leaves open, by kind, each question named as its answer is."""
from __future__ import annotations

from harness import questions as Q
from harness.tests.test_block_rulings import BLOCKS
from harness.tests.test_generate import ruled, stores

REF = "1-021"


def test_a_question_goes_once_its_answer_is_in_the_table_it_names(tmp_path):
    stores(tmp_path, REF, BLOCKS)
    got = Q.ask(tmp_path, [REF], ("band",))["band"]
    assert [(r["ref"], r["row"]) for r in got] == [(REF, f"{got[0]['first']}/{got[0]['last']}")]
    ruled(tmp_path, Q.KINDS["band"].table,
          f"{got[0]['first']} | {got[0]['last']} | quote | {got[0]['seen']}")
    assert Q.ask(tmp_path, [REF], ("band",)) == {"band": []}


def test_every_kind_is_asked_and_only_the_kinds_named(tmp_path):
    stores(tmp_path, REF, BLOCKS)
    assert set(Q.ask(tmp_path, [REF])) == set(Q.KINDS)
    assert set(Q.ask(tmp_path, [REF], ("word", "page_join"))) == {"word", "page_join"}


def test_every_kind_names_a_table_its_answer_goes_in():
    from harness.rulings_db import TABLES
    assert {k.table for k in Q.KINDS.values()} <= set(TABLES)


def test_a_spelling_is_asked_about_only_on_the_pages_named(tmp_path):
    from harness.tests.test_generate import lines_at
    stores(tmp_path, REF, [("MainZone-P", lines_at(["The provenienze is known."]))])
    stores(tmp_path, "1-022", [("MainZone-P", lines_at(["The fortifyer is known."]))])
    rows = Q.ask(tmp_path, ["1-022"], ("spelling",))["spelling"]
    assert "provenienze" not in [r["token"] for r in rows]


def test_the_same_questions_whether_the_pages_are_asked_together_or_apart(tmp_path, monkeypatch):
    refs = ["1-021", "1-022", "1-023"]
    for r in refs:
        stores(tmp_path, r, BLOCKS)
    whole = Q.ask(tmp_path, refs)
    monkeypatch.setattr(Q, "_APART", 1)
    monkeypatch.setattr(Q, "pchunks", lambda fn, them, **_: [fn(j) for j in them])
    assert Q.ask(tmp_path, refs) == whole and len(whole["band"]) == 3


def test_a_plate_has_captions_and_no_page_to_build(tmp_path):
    stores(tmp_path, REF, BLOCKS)
    assert len(Q.ask(tmp_path, ["1-020", REF], ("band", "page_join"))["band"]) == 1
