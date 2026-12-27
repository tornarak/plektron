"""`harness/rulings.py`: the tables load, and a malformed one refuses to."""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import rulings
from harness.tests.test_generate import ruled
from harness.tests.test_lexicon_tokens import nfd


def test_absent_tables_are_empty(tmp_path):
    assert rulings.hyphens(tmp_path) == {}
    assert rulings.note_runovers(tmp_path) == set()


def test_a_hyphen_table_loads_by_lowered_word(tmp_path):
    ruled(tmp_path, "hyphen", "Sea-coast | close", "powder-meat | keep")
    assert rulings.hyphens(tmp_path) == {"sea-coast": True, "powder-meat": False}


@pytest.mark.parametrize("row", [
    "powder-meat | maybe",           # not a ruling
    "powdermeat | keep",             # no hyphen to rule on
    "powder-meat",                   # a cell short
])
def test_a_malformed_hyphen_row_raises_rather_than_drops(tmp_path, row):
    ruled(tmp_path, "hyphen", row)
    with pytest.raises(rulings.Malformed):
        rulings.hyphens(tmp_path)


def test_a_join_row_is_its_own_set_and_no_line_end_hyphen(tmp_path):
    """`join` rules a break with no hyphen printed, so its word need not carry
    one, and it is not among the `close`/`keep` answers about a line-end hyphen."""
    ruled(tmp_path, "hyphen", "Ђоон-каlе́ | join", "sometimes | join", "sea-coast | close")
    assert rulings.hyphen_joins(tmp_path) == {nfd("ђоон-каlе́"), "sometimes"}
    assert rulings.hyphens(tmp_path) == {"sea-coast": True}


def test_a_word_ruled_twice_raises_whatever_its_case(tmp_path):
    ruled(tmp_path, "hyphen", "Shooting-stars | keep", "shooting-stars | close")
    with pytest.raises(rulings.Malformed, match="ruled twice"):
        rulings.hyphens(tmp_path)


def test_a_runover_is_its_page_and_line(tmp_path):
    ruled(tmp_path, "note_runover", "mz_2-039_l20 | ")
    assert rulings.note_runovers(tmp_path) == {("2-039", "mz_2-039_l20")}


def test_a_line_that_does_not_say_its_page_raises(tmp_path):
    ruled(tmp_path, "note_runover", "l20 | ")
    with pytest.raises(rulings.Malformed, match="its page"):
        rulings.note_runovers(tmp_path)


def test_the_repositorys_own_tables_load():
    root = Path(__file__).resolve().parent.parent.parent / "jesup" / "bogoras-chukchi"
    assert len(rulings.hyphens(root)) > 0
    assert len(rulings.note_runovers(root)) == 4
