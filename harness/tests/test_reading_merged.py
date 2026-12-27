"""`harness reading`: the options that took in a command of their own, and what each
refuses to be combined with."""
from __future__ import annotations

import json

import pytest

from harness.cli import main
from harness.tests.test_names import CHUKCHEE

ALTO = ('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page WIDTH="1200" '
        'HEIGHT="1600"><PrintSpace><TextBlock ID="b">{}</TextBlock></PrintSpace></Page>'
        '</Layout></alto>')
LINE = ('<TextLine ID="l{0}" HPOS="100" VPOS="{1}" WIDTH="900" HEIGHT="60">'
        '<String CONTENT="{2}"/></TextLine>')


@pytest.fixture
def root(tmp_path):
    """1-048 proposed over the machine's reading; 1-049 decided and in `gt/ocr/`."""
    def page(store, ref, *texts):
        p = tmp_path / store / f"chukchi-{ref}.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(ALTO.format("".join(LINE.format(i, 100 + 100 * i, t)
                                         for i, t in enumerate(texts))), encoding="utf-8")
    page("mz/ocr", "1-048", "the hcuse", "a river")
    page("mz/ocr", "1-049", "the tent")
    page("gt/ocr", "1-049", "the tent")
    for ref, name, text in (("1-048", "proposal", "the house"),
                            ("1-049", "proposal", "the tint"), ("1-049", "decision", "the tint")):
        d = tmp_path / "review" / ref
        d.mkdir(parents=True, exist_ok=True)
        lines = {"0": {"text": text}}
        if ref == "1-048":
            lines["1"] = {"text": "a river"}
        (d / f"{name}.json").write_text(json.dumps({"ref": ref, "lines": lines}))
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config/marks.json").write_text((CHUKCHEE / "config/marks.json").read_text())
    return tmp_path


def run(root, *argv):
    return main(["reading", *argv, "--root", str(root), "--json"])


def line(root, n):
    doc = json.loads((root / "review/1-048/proposal.json").read_text())
    return doc["lines"][str(n)]["text"]


def test_set_changes_one_place_in_a_line(root, capsys):
    assert run(root, "set", "1-048", "1", "--old", "river", "--new", "lake") == 0
    assert line(root, 1) == "a lake"


@pytest.mark.parametrize("argv", [
    ("set", "1-048", "1", "--old", "river"),
    ("set", "1-048", "--old", "river", "--new", "lake"),
    ("set", "1-048", "1", "--old", "river", "--new", "lake", "--value", "x"),
    ("set", "1-048", "1", "--fix"),
    ("check", "1-048", "--commit"),
    ("check", "1-048", "--decisions"),
    ("check", "1-048", "--pool", "--text"),
    ("witness", "1-048", "--differ"),
    ("witness", "1-048", "--witness", "b", "--spans"),
    ("queue",),
    ("queue", "1-048", "--limit", "3"),
])
def test_an_option_that_does_not_go_with_the_rest_is_refused(root, capsys, argv):
    before = (root / "review/1-048/proposal.json").read_bytes()
    assert run(root, *argv) == 2
    assert (root / "review/1-048/proposal.json").read_bytes() == before


def test_check_text_finds_and_mends_a_decision_the_text_has_left_behind(root, capsys):
    assert run(root, "check", "1-049", "--text") == 1
    assert "the tint" in capsys.readouterr().out
    assert run(root, "check", "1-049", "--text", "--commit") == 0
    doc = json.loads((root / "review/1-049/decision.json").read_text())
    assert doc["lines"]["0"]["text"] == "the tent"
    assert run(root, "check", "--all", "--text") == 0


def test_witness_without_a_copy_is_the_machines_reading(root, capsys):
    assert run(root, "witness", "1-048") == 0
    out = capsys.readouterr().out
    assert '"c"' in out and '"o"' in out


def test_counts_prints_each_kind_asked_for(root, capsys):
    assert run(root, "counts", "marks", "suffixes") == 0
    out = capsys.readouterr().out
    assert "marks" in out and "suffixes" in out
    assert run(root, "counts") == 2


def test_the_order_queues_nothing(root, capsys):
    run(root, "queue", "--order", "--limit", "1")
    assert not (root / "review/_queue.txt").exists()
