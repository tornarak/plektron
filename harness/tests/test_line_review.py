"""One review of a page covers its lines as well as its zones (`line_review`)."""
from __future__ import annotations

import json

import pytest
from conftest import chukchi_zone_config, write_png, write_zone_config, write_zones
from test_line_fixes import BOXES, REF, SIZE, machine

from harness import corrections as corr
from harness import fixes
from harness import zones_review as Z
from harness.paths import verdict_path

#: The fixture's page, and a printed line at y 500 the machine missed.
MISSED = {"x0": 100, "y0": 505, "x1": 1100, "y1": 535}


@pytest.fixture
def root(tmp_path):
    cfg = chukchi_zone_config()
    cfg["columns"]["parts"]["1"]["measure"] = 1100
    write_zone_config(tmp_path, cfg)
    ink = [(110, 210, 1090, 230), (110, 310, 490, 330), (710, 310, 1090, 330),
           (110, 410, 1090, 430), (110, 510, 1090, 530)]
    write_png(tmp_path / "scans" / f"chukchi-{REF}.png", SIZE, "L", ink)
    write_zones(tmp_path, REF, [("MainZone-P", 100, 1000)], x0=50, x1=1150)
    zones = tmp_path / "gt/zones" / f"chukchi-{REF}.xml"
    (tmp_path / "mz/zones").mkdir(parents=True)
    zones.rename(tmp_path / "mz/zones" / zones.name)
    machine(tmp_path, BOXES)
    return tmp_path


def review(root, *edits, **over):
    b = Z.baseline(REF, root)
    v = {"ref": REF, "bands": len(b["bands"]), "notes": [],
         "reviewed": {k: b[k] for k in ("file", "bands_sha256", "lines_sha256")},
         "edits": [{"why": "w", **e} for e in edits], **over}
    p = verdict_path(REF, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v), encoding="utf-8")
    return Z.issues(REF, root)


def said(rec) -> str:
    return " | ".join(e["detail"] for e in rec["errors"])


def at(rec):
    return [(r["hpos"], r["vpos"]) for r in rec["lines"]]


@pytest.mark.parametrize("marks, listed", [(3, True), (1, False)])
def test_letters_called_no_type_are_shown_and_a_lone_blot_is_not(root, marks, listed):
    from PIL import Image, ImageDraw
    scan = root / "scans" / f"chukchi-{REF}.png"
    with Image.open(scan) as img:
        img = img.convert("L")
        for k in range(marks):
            ImageDraw.Draw(img).rectangle([300 + 60 * k, 600, 320 + 60 * k, 625], fill=0)
        img.save(scan)
    rec = review(root, {"op": "omit", "x0": 280, "y0": 590, "x1": 600, "y1": 640},
                 {"op": "omit", **MISSED})
    assert rec["errors"] == [] and [o["marks"] for o in rec["called_dirt"]] == [marks] * listed


def test_print_in_a_zone_and_in_no_line_is_shown_until_it_is_answered_for(root):
    rec = review(root)
    assert rec["errors"] == [] and [u["y0"] // 10 for u in rec["unlined"]] == [51]
    assert review(root, {"op": "add-line", **MISSED})["unlined"] == []
    assert review(root, {"op": "omit", **MISSED})["unlined"] == []


def test_a_missed_line_a_joined_one_and_an_order_in_one_review(root):
    rec = review(root, {"op": "add-line", **MISSED},
                 {"op": "split-line", "line": 1, "at": 600},
                 {"op": "move-line", "line": "1b", "after": 2})
    assert rec["errors"] == []
    assert at(rec) == [(100, 200), (100, 300), (100, 400), (600, 300), (100, 505)]
    assert not (root / "llm").exists()               # nothing is written by judging it


def test_a_line_in_three_parts(root):
    ink = [(110, 310, 390, 330), (510, 310, 690, 330), (810, 310, 1090, 330)]
    write_png(root / "scans" / f"chukchi-{REF}.png", SIZE, "L", ink)
    rec = review(root, {"op": "split-line", "line": 1, "at": 750},
                 {"op": "split-line", "line": 1, "at": 450},
                 {"op": "move-line", "line": "1c", "before": "1b"})
    assert rec["errors"] == []
    assert [x for x, y in at(rec) if y == 300] == [100, 750, 450]


def test_a_new_paragraph_may_open_on_a_line_the_review_adds(root):
    rec = review(root, {"op": "add-line", **MISSED},
                 {"op": "split", "y0": 505, "label": "MainZone-P"})
    assert rec["errors"] == []
    assert [(z["y0"], z["y1"]) for z in rec["zones"]] == [(100, 472), (472, 1000)]
    assert "no line this verdict adds" in said(review(
        root, {"op": "split", "y0": 505, "label": "MainZone-P"}))


@pytest.mark.parametrize("edit, why", [
    ({"op": "split-line", "line": 1, "at": 300}, "parts a letter"),
    ({"op": "split-line", "line": 1, "at": 2000}, "not inside the line"),
    ({"op": "split-line", "line": 9, "at": 600}, "not a line of the page"),
    ({"op": "add-line", "x0": 100, "y0": 300, "x1": 1100, "y1": 340}, "there already"),
    ({"op": "add-line", "x0": 100, "y0": 700, "x1": 1100, "y1": 740}, "no ink"),
    ({"op": "add-line", "x0": 100, "y0": 700, "x1": 9100, "y1": 740}, "not a box"),
    ({"op": "omit", "x0": 100, "y0": 300, "x1": 1100, "y1": 340}, "there already"),
    ({"op": "move-line", "line": 1, "before": 1}, "before or after itself"),
    ({"op": "move-line", "line": 1}, "one of `before` and `after`"),
    ({"op": "split-line", "line": 1}, "'at' is missing"),
])
def test_a_line_edit_the_page_cannot_hold_is_refused(root, edit, why):
    assert why in said(review(root, edit))


def test_a_smudge_the_machine_numbered_is_omitted_where_no_zone_holds_it(root):
    write_zones(root, REF, [("MainZone-P", 100, 380)], x0=50, x1=1150)
    name = f"chukchi-{REF}.xml"
    (root / "gt/zones" / name).rename(root / "mz/zones" / name)
    omit = {"op": "omit", "x0": 90, "y0": 395, "x1": 1110, "y1": 445}
    assert [o["line"] for o in review(root)["open"]][:1] == [2]
    assert [o["line"] for o in review(root, omit)["open"]] == [None]    # the print below it
    assert "there already" in said(review(root, {**omit, "x1": 500}))    # not the whole of it


def test_a_review_is_of_the_page_as_it_was_seen(root):
    edit = {"op": "split-line", "line": 1, "at": 600}
    assert review(root, edit)["errors"] == []
    # A line put right since, by hand or by taking this review in, moves no number it names.
    corr.add_line(REF, {"x0": 100, "x1": 1100, "y0": 120, "y1": 160}, root, commit=True)
    corr.split_line(REF, 2, 600, root=root, commit=True, by="model:a")
    fixes.freeze(REF, root)
    rec = Z.issues(REF, root)
    assert rec["errors"] == [] and Z.fresh(REF, root)
    assert [r["index"] for r in rec["base"]["lines"]] == [0, 1, 2]
    # Lines found again are another page, though each zone holds as many.
    machine(root, [(100, 200, 1100, 240), (100, 330, 1100, 370), (100, 400, 1100, 440)])
    assert "review the page again" in said(Z.issues(REF, root)) and not Z.fresh(REF, root)


def test_a_line_the_editor_put_right_stays_as_they_left_it(root):
    corr.box_line(REF, 1, {"x1": 1120}, "short", root, commit=True)
    assert "the editor's" in said(review(root, {"op": "split-line", "line": 1, "at": 600}))


def test_a_review_that_does_not_name_its_lines_may_not_change_them(root):
    b = Z.baseline(REF, root)
    old = {k: b[k] for k in ("file", "bands_sha256")}
    assert review(root, reviewed=old)["errors"] == []
    assert "lines_sha256" in said(review(root, {"op": "omit", **MISSED}, reviewed=old))


def test_a_page_that_is_read_keeps_its_lines(root):
    (root / "llm/ocr").mkdir(parents=True)
    (root / "llm/ocr" / f"chukchi-{REF}.xml").write_bytes(
        (root / "mz/ocr" / f"chukchi-{REF}.xml").read_bytes())
    assert "say in a note" in said(review(root, {"op": "omit", **MISSED}))


def test_what_a_review_put_right_before_the_page_was_read_stands(root):
    machine(root, [BOXES[0], (100, 300, 500, 340), BOXES[2]])
    edits = ({"op": "box-line", "line": 1, "x0": 100, "y0": 300, "x1": 1100, "y1": 340},
             {"op": "omit", **MISSED})
    rec = review(root, *edits)
    fixes.write(REF, rec["rows"], root, "model:m")
    corr.set_ink_exempt(REF, rec["omits"], root, "model:m")
    (root / "llm/ocr").mkdir(parents=True)
    (root / "llm/ocr" / f"chukchi-{REF}.xml").write_bytes(
        (root / "mz/ocr" / f"chukchi-{REF}.xml").read_bytes())
    # Read again off its own file, as `zones check` does: the fixes are in already.
    assert Z.issues(REF, root)["errors"] == []
    v = json.loads(verdict_path(REF, root).read_text(encoding="utf-8"))
    v["edits"].append({"op": "drop-line", "line": 2, "why": "w"})
    verdict_path(REF, root).write_text(json.dumps(v), encoding="utf-8")
    assert "say in a note" in said(Z.issues(REF, root))


def test_check_judges_the_review_until_the_editor_saves_the_page(root, capsys):
    from harness import zones
    from harness.cli import main
    argv = ["zones", "check", REF, "--root", str(root)]
    assert main(argv) == 1                           # nobody has reviewed it
    review(root, {"op": "omit", **MISSED})
    capsys.readouterr()
    assert main(argv) == 0
    assert "line_edits" in capsys.readouterr().out
    assert main(["zones", "check", "--all", "--root", str(root)]) == 0
    assert "1 reviews sound" in capsys.readouterr().out
    review(root, {"op": "split-line", "line": 1, "at": 300})
    assert main(argv) == 1
    zones.save_zones(REF, zones.read_zones(REF, root, store=zones.MZDIR), root)
    capsys.readouterr()
    assert main(argv) == 0                           # theirs is what counts now
    assert "line_edits" not in capsys.readouterr().out


def test_bands_shows_the_print_no_line_holds(root, capsys):
    from harness.cli import main
    assert main(["zones", "bands", REF, "--root", str(root)]) == 0
    said = capsys.readouterr().out
    assert "unlined" in said and "lines_sha256" in said


# ------------------------------------------------- a box put right, and a line that is none

def spans(rec):
    return [(r["hpos"], r["vpos"], r["hpos"] + r["width"], r["vpos"] + r["height"])
            for r in rec["lines"]]


def test_a_line_boxed_short_is_given_the_whole_of_its_type(root):
    machine(root, [BOXES[0], (100, 300, 500, 340), BOXES[2]])
    rec = review(root, {"op": "box-line", "line": 1, "x0": 100, "y0": 300, "x1": 1100, "y1": 340})
    assert rec["errors"] == [] and spans(rec)[1] == (100, 300, 1100, 340)
    assert [r["op"] for r in rec["rows"]] == ["box"]


def test_boxes_a_row_off_all_move_and_none_is_taken_for_another(root):
    rec = review(root, *({"op": "box-line", "line": i, "x0": 100, "y0": y, "x1": 1100, "y1": y + 40}
                         for i, y in enumerate((300, 400, 500))),
                 {"op": "add-line", "x0": 100, "y0": 200, "x1": 1100, "y1": 240},
                 {"op": "move-line", "line": 2, "before": 0})
    assert rec["errors"] == []
    assert [(r["line_id"][-2:], r["vpos"]) for r in rec["lines"] if r["src"] != "corr"] == [
        ("l3", 500), ("l1", 300), ("l2", 400)]


def test_a_second_box_on_one_line_goes(root):
    machine(root, [*BOXES, (120, 412, 900, 452)])
    rec = review(root, {"op": "drop-line", "line": 3})
    assert rec["errors"] == [] and spans(rec) == list(BOXES)
    # What only it held would be lost: that is a line's, or is said to be no type.
    drop = {"op": "drop-line", "line": 0}
    assert "print no other line holds" in said(review(root, drop))
    rec = review(root, drop, {"op": "omit", "x0": 90, "y0": 195, "x1": 1110, "y1": 245})
    assert rec["errors"] == [] and len(rec["lines"]) == 3 and rec["unlined"][0]["y0"] > 500


@pytest.mark.parametrize("edits, why", [
    ([{"op": "box-line", "line": 0, "x0": 100, "y0": 300, "x1": 1100, "y1": 340}],
     "line 1 is there already"),
    ([{"op": "box-line", "line": 0, "x0": 100, "y0": 200, "x1": 600, "y1": 240}], "a letter"),
    ([{"op": "box-line", "line": 0, "x0": 100, "y0": 700, "x1": 1100, "y1": 740}], "no ink"),
    ([{"op": "box-line", "line": 9, "x0": 100, "y0": 200, "x1": 1100, "y1": 240}],
     "not a line of the page"),
    ([{"op": "drop-line", "line": 1}, {"op": "split-line", "line": 1, "at": 600}],
     "one of split-line, box-line and drop-line"),
])
def test_a_box_or_a_drop_the_page_cannot_hold_is_refused(root, edits, why):
    assert why in said(review(root, *edits))


def test_the_editors_line_is_neither_boxed_nor_dropped(root):
    corr.box_line(REF, 1, {"x1": 1120}, "short", root, commit=True)
    box = {"op": "box-line", "line": 1, "x0": 90, "y0": 300, "x1": 1100, "y1": 340}
    for edit in (box, {"op": "drop-line", "line": 1}):
        assert "the editor's" in said(review(root, edit))


def test_a_line_added_below_a_band_is_outside_it_until_the_band_takes_it(root):
    write_zones(root, REF, [("MainZone-P", 100, 480)], x0=50, x1=1150)
    name = f"chukchi-{REF}.xml"
    (root / "gt/zones" / name).rename(root / "mz/zones" / name)
    add = {"op": "add-line", **MISSED}
    assert [o["y0"] for o in review(root, add)["open"]] == [505]
    rec = review(root, add, {"op": "absorb", "y0": 505, "into": "above"})
    assert rec["errors"] == [] and rec["open"] == []
    assert [(z["y0"], z["y1"]) for z in rec["zones"]] == [(100, 535)]
