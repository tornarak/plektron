"""`gt/zones/_order.json`: a line moved before or after another, where a brace
puts it in a row banding reads wrongly."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.lines import moved_order, order_rulings
from harness.rulings import _dead_orders


def _rec(i: int, line_id: str, text: str) -> dict:
    return {"index": i, "line_id": line_id, "text": text}


#: `3-171` in miniature: three braced alternatives and their one price, which
#: banding sets level with the middle alternative.
PAGE = [
    _rec(0, "l32", "1 pud tobacco, or"),
    _rec(1, "l33", "1 pud of iron kettles, or"),
    _rec(2, "l34", "10 red foxes."),
    _rec(3, "l35", "1 pud of copper kettles"),
    _rec(4, "l36", "1 black fox 20 red foxes."),
]


def _texts(recs):
    return [r["text"] for r in recs]


def test_a_move_after_sets_the_price_below_the_brace():
    got = moved_order([dict(r) for r in PAGE],
                      [{"line": "l34", "after": "l35", "note": "brace"}])
    assert _texts(got) == ["1 pud tobacco, or", "1 pud of iron kettles, or",
                           "1 pud of copper kettles", "10 red foxes.",
                           "1 black fox 20 red foxes."]


def test_a_move_before_and_the_ranks_follow():
    got = moved_order([dict(r) for r in PAGE],
                      [{"line": "l35", "before": "l34", "note": "brace"}])
    assert _texts(got)[2:4] == ["1 pud of copper kettles", "10 red foxes."]
    assert [r["y_rank"] for r in got] == list(range(len(PAGE)))


def test_moves_apply_in_file_order():
    got = moved_order([dict(r) for r in PAGE],
                      [{"line": "l32", "after": "l36", "note": "a"},
                       {"line": "l36", "before": "l33", "note": "b"}])
    assert [r["line_id"] for r in got] == ["l36", "l33", "l34", "l35", "l32"]


def test_a_move_naming_a_line_the_page_lacks_moves_nothing():
    got = moved_order([dict(r) for r in PAGE],
                      [{"line": "l99", "after": "l35", "note": "gone"}])
    assert _texts(got) == _texts(PAGE)


def _ruling_file(tmp_path: Path, body: str) -> None:
    d = tmp_path / "gt" / "zones"
    d.mkdir(parents=True, exist_ok=True)
    (d / "_order.json").write_text(body, encoding="utf-8")


def test_no_file_is_no_rulings(tmp_path):
    assert order_rulings("3-171", tmp_path) == []


@pytest.mark.parametrize("row", [
    {"line": "l34", "after": "l35"},                                  # no note
    {"line": "l34", "note": "x"},                                     # no side
    {"line": "l34", "before": "l33", "after": "l35", "note": "x"},    # both sides
    {"line": "l34", "after": "l34", "note": "x"},                     # itself
    {"after": "l35", "note": "x"},                                    # no line
])
def test_a_ruling_that_cannot_be_read_raises_rather_than_vanishes(tmp_path, row):
    """A lost ruling would silently reorder its page."""
    _ruling_file(tmp_path, json.dumps({"3-171": [row]}))
    with pytest.raises(ValueError):
        order_rulings("3-171", tmp_path)


def test_unreadable_json_raises(tmp_path):
    _ruling_file(tmp_path, "{not json")
    with pytest.raises(ValueError):
        order_rulings("3-171", tmp_path)


def test_a_move_on_a_page_with_no_ground_truth_is_dead(tmp_path):
    (tmp_path / "project.json").write_text(json.dumps({"stem": "chukchi"}),
                                           encoding="utf-8")
    _ruling_file(tmp_path, json.dumps(
        {"3-171": [{"line": "l34", "after": "l35", "note": "brace"}]}))
    dead = _dead_orders(tmp_path)
    assert [d["cost"] for d in dead] == ["error"]
    assert "no gt/ocr/" in dead[0]["why"]


def test_the_repositorys_own_rulings_load_and_name_lines_the_pages_hold():
    root = Path(__file__).resolve().parent.parent.parent / "jesup" / "bogoras-chukchi"
    assert _dead_orders(root) == []
