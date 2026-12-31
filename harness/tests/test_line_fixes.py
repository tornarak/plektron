"""Lines put right before a page is read, and on a page an agent has read (`fixes`)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_png, write_zone_config, write_zones
from lxml import etree

from harness import corrections as corr
from harness import fixes
from harness.accept import _lay
from harness.cli import main
from harness.fixes import settle
from harness.line_order import lay_out, move_line
from harness.lines import page_lines
from harness.ns import ALTO_NS

REF, SIZE = "1-100", (1200, 1600)
AGENT = "model:a"
#: Three lines, the second run across a gutter: ink at 100-500 and 700-1100.
BOXES = [(100, 200, 1100, 240), (100, 300, 1100, 340), (100, 400, 1100, 440)]


def page_xml(boxes, texts=None) -> str:
    lines = "".join(
        f'<TextLine ID="mz_{REF}_l{i}" HPOS="{x0}" VPOS="{y0}" WIDTH="{x1 - x0}" '
        f'HEIGHT="{y1 - y0}" BASELINE="{x0} {y1 - 5} {x1} {y1 - 5}"><Shape><Polygon POINTS='
        f'"{x0} {y0} {x1} {y0} {x1} {y1} {x0} {y1}"/></Shape><String HPOS="{x0}" VPOS="{y0}" '
        f'WIDTH="{x1 - x0}" HEIGHT="{y1 - y0}" CONTENT="{(texts or {}).get(i, f"line {i}")}"/>'
        '</TextLine>' for i, (x0, y0, x1, y1) in enumerate(boxes, 1))
    return (f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="{SIZE[0]}" HEIGHT="{SIZE[1]}">'
            f'<PrintSpace><TextBlock ID="b">{lines}</TextBlock></PrintSpace></Page></Layout>'
            '</alto>')


def machine(root: Path, boxes, texts=None) -> Path:
    p = root / "mz/ocr" / f"chukchi-{REF}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(page_xml(boxes, texts), encoding="utf-8")
    return p


@pytest.fixture
def root(tmp_path):
    write_zone_config(tmp_path)
    ink = [(110, 210, 1090, 230), (110, 310, 490, 330), (710, 310, 1090, 330),
           (110, 410, 1090, 430)]
    write_png(tmp_path / "scans" / f"chukchi-{REF}.png", SIZE, "L", ink)
    write_zones(tmp_path, REF, [("MainZone-P", 100, 1000)], x0=50, x1=1150)
    machine(tmp_path, BOXES)
    return tmp_path


def lines(root, store="mz/ocr"):
    return page_lines(root / store / f"chukchi-{REF}.xml", root, ref=REF)


def shape(root, store="mz/ocr"):
    return [(r["index"], r["hpos"], r["vpos"], r["hpos"] + r["width"], r["text"])
            for r in lines(root, store)]


def reading(root, texts: dict[int, str]) -> Path:
    p = root / "review" / REF / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ref": REF, "lines": {str(i): {"text": t}
                                                    for i, t in texts.items()}}),
                 encoding="utf-8")
    return p


def accept(root):
    """An agent's reading into the text, whatever it says."""
    fixes.freeze(REF, root)
    texts = {r["index"]: f"read {r['index']}" for r in lines(root)}
    reading(root, texts)
    _lay(REF, root, "mz/ocr", commit=True)


# --------------------------------------------------------------- on an unread page

def test_a_split_leaves_two_empty_halves_and_the_machines_file_alone(root):
    before = (root / "mz/ocr" / f"chukchi-{REF}.xml").read_bytes()
    corr.split_line(REF, 1, 600, root=root, commit=True)
    assert shape(root) == [(0, 100, 200, 1100, "line 1"), (1, 100, 300, 600, ""),
                           (2, 600, 300, 1100, ""), (3, 100, 400, 1100, "line 3")]
    assert (root / "mz/ocr" / f"chukchi-{REF}.xml").read_bytes() == before


def test_a_split_there_has_no_words_to_divide(root):
    with pytest.raises(ValueError, match="no words to divide"):
        corr.split_line(REF, 1, 600, "x", root)
    with pytest.raises(ValueError, match="ink at x 300"):
        corr.split_line(REF, 1, 300, root=root)


def test_a_line_is_moved_and_boxed_there_too(root):
    corr.split_line(REF, 1, 600, root=root, commit=True)
    move_line(REF, 2, "after", 3, "the right column is read last", root, commit=True)
    assert [r["hpos"] for r in lines(root)] == [100, 100, 100, 600]
    assert [r["index"] for r in lines(root)] == [0, 1, 2, 3]
    corr.box_line(REF, 2, {"x1": 1120}, "it stops short", root, commit=True)
    assert shape(root)[2] == (2, 100, 400, 1120, "line 3")


def test_a_line_is_added_inside_the_machines_own_zones(root):
    zones = root / "gt/zones" / f"chukchi-{REF}.xml"
    (root / "mz/zones").mkdir(parents=True)
    zones.rename(root / "mz/zones" / zones.name)
    box = {"x0": 100, "x1": 1100, "y0": 500, "y1": 540}
    corr.add_line(REF, box, root, commit=True, by=AGENT)
    assert shape(root)[-1] == (3, 100, 500, 1100, "")
    assert not (root / "gt/lines").exists() and (root / "llm/lines").exists()


def test_a_fix_is_taken_back(root):
    corr.split_line(REF, 1, 600, root=root, commit=True)
    corr.withdraw_fix(REF, "split", 2, root, True, "ed")
    assert shape(root)[1] == (1, 100, 300, 1100, "line 2")
    assert not fixes.fixes_path(REF, root).exists()
    with pytest.raises(ValueError, match="no split"):
        corr.withdraw_fix(REF, "split", 1, root, True, "ed")


# --------------------------------------------------------------------- whose it is

def test_the_editors_fix_wins_and_an_agents_later_one_is_refused(root):
    corr.split_line(REF, 1, 600, root=root, commit=True, by=AGENT)
    corr.withdraw_fix(REF, "split", 1, root, True, "ed")
    corr.box_line(REF, 1, {"x1": 1120}, "one line, and it stops short", root, commit=True)
    with pytest.raises(ValueError, match="the editor's"):
        corr.split_line(REF, 1, 600, root=root, by=AGENT)
    # And one written all the same, by a hand or a merge, finds its line taken.
    fixes.write(REF, [{"op": "box", "line": [100, 300, 1100, 340], "to": [100, 300, 700, 340],
                       "note": "", "by": AGENT}], root, AGENT)
    assert fixes.hits(REF, root)[0][0]["by"] == "ed"


def test_an_agent_touches_no_checked_text(root):
    (root / "gt/ocr").mkdir(parents=True)
    (root / "gt/ocr" / f"chukchi-{REF}.xml").write_text(page_xml(BOXES), encoding="utf-8")
    box = {"x0": 100, "x1": 1100, "y0": 500, "y1": 540}
    for act in (lambda: corr.split_line(REF, 1, 600, "2", root, by=AGENT),
                lambda: corr.add_line(REF, box, root, by=AGENT),
                lambda: corr.omit_ink(REF, box, "ink", "dirt", root, by=AGENT),
                lambda: move_line(REF, 1, "after", 2, "why", root, by=AGENT)):
        with pytest.raises(ValueError, match="checked text"):
            act()


def test_who_is_said_on_the_command_line(root, capsys):
    argv = ["lines", "split", REF, "1", "--at", "600", "--commit", "--root", str(root)]
    assert main(argv) == 2
    assert main([*argv, "--by", "somebody"]) == 2
    assert main([*argv, "--by", AGENT]) == 0
    assert main(["lines", "split", REF, "1", "--withdraw", "--by", AGENT, "--commit",
                 "--root", str(root)]) == 0
    assert len(lines(root)) == 3


# ------------------------------------------------------------ a page an agent has read

def test_an_unread_pages_fixes_go_into_the_text_with_it(root):
    corr.split_line(REF, 1, 600, root=root, commit=True, by=AGENT)
    accept(root)
    assert shape(root, "llm/ocr") == [
        (0, 100, 200, 1100, "read 0"), (1, 100, 300, 600, "read 1"),
        (2, 600, 300, 1100, "read 2"), (3, 100, 400, 1100, "read 3")]
    assert [r["line_id"] for r in lines(root)] == [r["line_id"] for r in lines(root, "llm/ocr")]


def test_a_line_dropped_before_the_reading_is_left_out_of_the_text(root):
    x0, y0, x1, y1 = BOXES[0]
    machine(root, [(x0, y0, x0 + 400, y1), (x0 + 410, y0, x1, y1), *BOXES[1:]])
    row = {"page": list(SIZE), "note": "a second box on a word of line 0"}
    fixes.change(REF, root, AGENT, add={**row, "op": "drop", "line": [x0 + 410, y0, x1, y1]})
    fixes.change(REF, root, AGENT, add={**row, "op": "box", "line": [x0, y0, x0 + 400, y1],
                                        "to": [x0, y0, x1, y1]})
    accept(root)
    assert shape(root, "llm/ocr") == [
        (0, 100, 200, 1100, "read 0"), (1, 100, 300, 1100, "read 1"),
        (2, 100, 400, 1100, "read 2")]


def test_a_line_lost_with_no_fix_to_drop_it_still_stops_the_page(root):
    recs = lines(root)
    tree = etree.parse(str(root / f"mz/ocr/chukchi-{REF}.xml"))
    with pytest.raises(ValueError, match="not in the order"):
        lay_out(tree, recs[1:], dropped={recs[2]["line_id"]})


def test_an_accepted_page_is_split_with_its_words_and_stays_so(root):
    accept(root)
    corr.split_line(REF, 1, 600, "1", root, commit=True, by=AGENT)
    want = [(0, "read 0"), (1, "read"), (2, "1"), (3, "read 2")]
    assert [(r["index"], r["text"]) for r in lines(root, "llm/ocr")] == want
    # Accepting the reading again lays the page anew, off the machine's lines.
    _lay(REF, root, "mz/ocr", commit=True)
    assert [(r["index"], r["text"]) for r in lines(root, "llm/ocr")] == want


def test_an_accepted_pages_order_is_its_files(root):
    accept(root)
    move_line(REF, 0, "after", 2, "a heading set at the foot", root, commit=True, by=AGENT)
    assert [r["text"] for r in lines(root, "llm/ocr")] == ["read 1", "read 2", "read 0"]
    _lay(REF, root, "mz/ocr", commit=True)
    assert [r["text"] for r in lines(root, "llm/ocr")] == ["read 1", "read 2", "read 0"]


def test_a_line_the_editor_answered_for_is_not_an_agents_to_change(root):
    from harness.doubts import answer
    accept(root)
    answer(REF, 1, root, text="mine", commit=True)
    with pytest.raises(ValueError, match="the editor's"):
        corr.split_line(REF, 1, 600, "n", root, by=AGENT)


# --------------------------------------------------------------------------- numbers

def test_the_numbers_run_down_the_page_until_somebody_reads_it(root):
    corr.split_line(REF, 1, 600, root=root, commit=True)
    assert [r["index"] for r in lines(root)] == [0, 1, 2, 3]
    fixes.freeze(REF, root)
    corr.add_line(REF, {"x0": 100, "x1": 1100, "y0": 500, "y1": 540}, root, commit=True)
    corr.box_line(REF, 0, {"x1": 1120}, "short", root, commit=True)
    assert [r["index"] for r in lines(root)] == [0, 1, 2, 3, 4]
    # A line that comes between takes the next number, and moves nobody else's.
    move_line(REF, 4, "before", 0, "why", root, commit=True)
    assert [r["index"] for r in lines(root)] == [4, 0, 1, 2, 3]


def test_a_line_parted_under_a_reader_loses_the_reading_that_ran_across_it(root):
    fixes.freeze(REF, root)
    p = reading(root, {0: "a", 1: "b c", 2: "d"})
    rep = corr.split_line(REF, 1, 600, root=root, commit=True)
    assert rep["dropped"] == {"proposal": "b c"}
    assert sorted(json.loads(p.read_text())["lines"]) == ["0", "2"]
    assert [r["index"] for r in lines(root)] == [0, 1, 3, 2]
    with pytest.raises(ValueError, match="no reading"):
        _lay(REF, root, "mz/ocr", commit=False)


def test_a_reading_goes_into_the_text_in_the_order_the_page_is_read(root):
    fixes.freeze(REF, root)
    corr.split_line(REF, 1, 600, root=root, commit=True)
    p = reading(root, {0: "a", 1: "b", 2: "d", 3: "c"})
    _lay(REF, root, "mz/ocr", commit=True)
    assert [(r["index"], r["text"]) for r in lines(root, "llm/ocr")] == [
        (0, "a"), (1, "b"), (2, "c"), (3, "d")]
    assert {i: v["text"] for i, v in json.loads(p.read_text())["lines"].items()} == {
        "0": "a", "1": "b", "2": "c", "3": "d"}
    assert [r[0] for r in fixes.numbers(REF, root)] == [r["line_id"] for r in lines(root)]


def test_claiming_a_page_fixes_its_numbers(root, monkeypatch):
    from harness import dispatch
    monkeypatch.setattr(dispatch, "claim_one", lambda *a: (REF, ""))
    dispatch.claim(root)
    assert len(fixes.numbers(REF, root)) == 3


# ------------------------------------------------------------------ lines found again

def found(root, boxes, texts=None):
    """What `lines predict` does with the page it has made."""
    tree = etree.fromstring(page_xml(boxes, texts).encode())
    goes, said = settle(tree, REF, root)
    if goes:
        (root / "mz/ocr" / f"chukchi-{REF}.xml").write_bytes(etree.tostring(tree))
    return goes, said


def test_a_fix_follows_its_line_to_another_number(root):
    corr.split_line(REF, 1, 600, root=root, commit=True)
    head = (100, 120, 1100, 160)
    assert found(root, [head, *BOXES]) == (True, "")
    assert [r[1:4] for r in shape(root)] == [
        (100, 120, 1100), (100, 200, 1100), (100, 300, 600), (600, 300, 1100),
        (100, 400, 1100)]
    assert fixes.unfit(REF, root) == []


def test_a_fix_whose_line_is_gone_is_listed_and_not_applied(root, capsys):
    corr.split_line(REF, 1, 600, root=root, commit=True)
    corr.add_line(REF, {"x0": 100, "x1": 1100, "y0": 500, "y1": 540}, root, commit=True)
    # This time the machine parts the two columns itself, and finds the last line.
    found(root, [BOXES[0], (100, 300, 500, 340), (700, 300, 1100, 340), BOXES[2],
                 (100, 500, 1100, 540)])
    assert len(lines(root)) == 5
    assert [r["op"] for r in fixes.unfit(REF, root)] == ["split", "add"]
    assert main(["lines", "gaps", REF, "--root", str(root)]) == 0
    assert "unfit" in capsys.readouterr().out


def test_a_page_being_read_keeps_its_lines_where_they_come_out_different(root):
    fixes.freeze(REF, root)
    goes, said = found(root, BOXES[:2])
    assert not goes and "kept" in said
    assert len(lines(root)) == 3


def test_and_takes_better_text_where_they_come_out_the_same(root):
    fixes.freeze(REF, root)
    # The same three, found in another order and a pixel off.
    again = [(100, 401, 1100, 441), BOXES[0], (101, 300, 1100, 340)]
    assert found(root, again, {1: "third", 2: "first", 3: "second"}) == (True, "")
    assert [(r["index"], r["line_id"], r["text"]) for r in lines(root)] == [
        (0, f"mz_{REF}_l1", "first"), (1, f"mz_{REF}_l2", "second"),
        (2, f"mz_{REF}_l3", "third")]


def test_a_fresh_copy_of_the_project_can_make_the_lines_again(root):
    fixes.freeze(REF, root)
    (root / "mz/ocr" / f"chukchi-{REF}.xml").unlink()
    assert found(root, BOXES) == (True, "")
    (root / "mz/ocr" / f"chukchi-{REF}.xml").unlink()
    goes, said = found(root, [BOXES[2], (100, 500, 1100, 540)])
    assert goes and "different" in said
    assert [(r["index"], r["vpos"]) for r in lines(root)] == [(2, 400), (3, 500)]


# ---------------------------------------------------------------- ink with no line

def test_ink_held_by_a_line_of_an_unread_page_names_it_by_place(root):
    box = {"x0": 1100, "x1": 1140, "y0": 300, "y1": 340}
    corr.omit_ink(REF, box, "keyed", "its last letter", root, commit=True, line=1, by=AGENT)
    [r] = corr.load_ink_exempt(root)[REF]
    assert r["line"] == [100, 300, 1100, 340] and r["by"] == AGENT and "covered_by" not in r
    found(root, [(100, 120, 1100, 160), *BOXES])
    assert corr.page_rulings(REF, root)[0]["covered_by"] == 2


def test_a_column_left_out_of_an_unread_page_needs_no_empty_lines(root):
    box = {"x0": 90, "x1": 1110, "y0": 190, "y1": 450}
    corr.omit_ink(REF, box, "column", "the Chukchi", root, commit=True)
    assert corr.untranscribed(REF, root)
