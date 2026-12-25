"""`harness/rulings.py`: the tables load, and a malformed one refuses to."""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import rulings


def _write(tmp_path: Path, name: str, rows: list[str], header: str) -> None:
    d = tmp_path / rulings.DIR
    d.mkdir(parents=True, exist_ok=True)
    cols = header.count("|") - 1
    (d / name).write_text(
        "# prose above the table is ignored\n\n" + header + "\n"
        + "|" + "---|" * cols + "\n" + "\n".join(rows) + "\n", encoding="utf-8")


HYPH = "| token | ruling | note |"
NOTE = "| ref | line | ruling | note |"


def test_absent_tables_are_empty(tmp_path):
    assert rulings.hyphens(tmp_path) == {}
    assert rulings.note_runovers(tmp_path) == set()


def test_a_hyphen_table_loads_by_lowered_token(tmp_path):
    _write(tmp_path, rulings.HYPHENS,
           ["| Sea-coast | close | 17 to 1 |", "| powder-meat | keep | |"], HYPH)
    assert rulings.hyphens(tmp_path) == {"sea-coast": True, "powder-meat": False}


@pytest.mark.parametrize("row", [
    "| powder-meat | maybe | |",          # not a ruling
    "| powdermeat | keep | |",            # no hyphen to rule on
    "| powder-meat | keep |",             # a cell short
])
def test_a_malformed_hyphen_row_raises_rather_than_drops(tmp_path, row):
    _write(tmp_path, rulings.HYPHENS, [row], HYPH)
    with pytest.raises(rulings.Malformed):
        rulings.hyphens(tmp_path)


def test_a_join_row_is_its_own_set_and_no_line_end_hyphen(tmp_path):
    """`join` rules a break with no hyphen printed, so its word need not carry
    one, and it is not among the `close`/`keep` answers about a line-end hyphen."""
    _write(tmp_path, rulings.HYPHENS,
           ["| Ђоон-каlе́ | join | 1-370 |", "| sometimes | join | |",
            "| sea-coast | close | |"], HYPH)
    assert rulings.hyphen_joins(tmp_path) == {"ђоон-каlе́", "sometimes"}
    assert rulings.hyphens(tmp_path) == {"sea-coast": True}


def test_a_token_ruled_twice_raises_whatever_its_case(tmp_path):
    _write(tmp_path, rulings.HYPHENS,
           ["| Shooting-stars | keep | |", "| shooting-stars | close | |"], HYPH)
    with pytest.raises(rulings.Malformed, match="ruled twice"):
        rulings.hyphens(tmp_path)


def test_a_note_table_loads_as_ref_and_line(tmp_path):
    _write(tmp_path, rulings.NOTES,
           ["| 2-039 | mz_2-039_l20 | continues | runs on |"], NOTE)
    assert rulings.note_runovers(tmp_path) == {("2-039", "mz_2-039_l20")}


def test_a_note_ruling_must_say_continues(tmp_path):
    _write(tmp_path, rulings.NOTES, ["| 2-039 | mz_2-039_l20 | dropped | |"], NOTE)
    with pytest.raises(rulings.Malformed):
        rulings.note_runovers(tmp_path)


def test_the_repositorys_own_tables_load():
    root = Path(__file__).resolve().parent.parent.parent / "jesup" / "bogoras-chukchi"
    assert len(rulings.hyphens(root)) > 0
    assert len(rulings.note_runovers(root)) == 4
