"""`gt/zones/_columns.json`: two lists side by side read down, not across."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.lines import column_rulings, columned_order, reading_order


def _rec(i: int, x: int, y: int, text: str, w: int = 150) -> dict:
    return {"index": i, "hpos": x, "vpos": y, "width": w, "height": 40,
            "baseline": None, "text": text}


#: `1-359` in miniature: a prose line, then two lists of name and Russian.
PAGE = [
    _rec(0, 450, 900, "Names of native villages", w=1700),
    _rec(1, 450, 1000, "Iˊlir"), _rec(2, 830, 1000, "Култусно"),
    _rec(3, 1340, 1000, "Kuluˊči"), _rec(4, 1710, 1000, "Колючинъ"),
    _rec(5, 450, 1050, "Aˊlut"), _rec(6, 830, 1050, "Олюторскъ"),
    _rec(7, 1340, 1050, "Forest Border"), _rec(8, 1710, 1050, "Край Лѣсовъ"),
    _rec(9, 450, 1200, "¹ The Russians call", w=1700),
]
RULING = [{"y0": 950, "y1": 1150, "split": 1275, "note": "two lists"}]


def _texts(recs):
    return [r["text"] for r in recs]


def test_banding_alone_reads_the_two_lists_across():
    """The fault: a row of the left list, then the same row of the right."""
    assert _texts(reading_order([dict(r) for r in PAGE]))[1:5] == [
        "Iˊlir", "Култусно", "Kuluˊči", "Колючинъ"]


def test_a_ruled_span_reads_down_the_left_list_then_the_right():
    got = _texts(columned_order([dict(r) for r in PAGE], RULING))
    assert got == ["Names of native villages",
                   "Iˊlir", "Култусно", "Aˊlut", "Олюторскъ",
                   "Kuluˊči", "Колючинъ", "Forest Border", "Край Лѣсовъ",
                   "¹ The Russians call"]


def test_the_ranks_follow_the_new_order():
    got = columned_order([dict(r) for r in PAGE], RULING)
    assert [r["y_rank"] for r in got] == list(range(len(PAGE)))


def _ruling_file(tmp_path: Path, body: str) -> None:
    d = tmp_path / "gt" / "zones"
    d.mkdir(parents=True, exist_ok=True)
    (d / "_columns.json").write_text(body, encoding="utf-8")


def test_no_file_is_no_rulings(tmp_path):
    assert column_rulings("1-359", tmp_path) == []


@pytest.mark.parametrize("body", [
    "{not json",
    json.dumps({"1-359": [{"y0": 950, "y1": 1150, "split": 1275}]}),          # no note
    json.dumps({"1-359": [{"y0": 1150, "y1": 950, "split": 1275, "note": "x"}]}),  # y0 ≥ y1
])
def test_a_ruling_that_cannot_be_read_raises_rather_than_vanishes(tmp_path, body):
    """A lost ruling would silently reorder its page."""
    _ruling_file(tmp_path, body)
    with pytest.raises(ValueError):
        column_rulings("1-359", tmp_path)


def test_the_repositorys_own_rulings_load():
    root = Path(__file__).resolve().parent.parent.parent / "jesup" / "bogoras-chukchi"
    assert [r["split"] for r in column_rulings("1-359", root)] == [1275]
