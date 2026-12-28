"""The image log holds what drawing the same image again takes, after the line boxes, the
store and the glyph key have all moved on."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from harness.calls import read_calls
from harness.cli import main
from harness.paths import clean
from harness.redraw import redraw
from harness.tests.test_line_repairs import ALTO_NS


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "scans").mkdir()
    rng = np.random.default_rng(1)
    ink = np.where(rng.random((1600, 1200)) < 0.05, 0, 255).astype("uint8")
    Image.fromarray(ink).save(tmp_path / "scans/chukchi-1-048.png", dpi=(300, 300))
    alto = tmp_path / "mz/ocr/chukchi-1-048.xml"
    alto.parent.mkdir(parents=True)
    line = ('<TextLine ID="l{0}" HPOS="100" VPOS="{1}" WIDTH="1000" HEIGHT="60">'
            '<String CONTENT="x"/></TextLine>')
    alto.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="1200" HEIGHT="1600"><PrintSpace '
        'HPOS="0" VPOS="0" WIDTH="1200" HEIGHT="1600"><TextBlock ID="b1">'
        + line.format(0, 300) + line.format(1, 900)
        + "</TextBlock></PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return tmp_path


def call(root, *argv) -> dict:
    assert main(["lines" if argv[0] == "numbered" else "reading", *argv, "--root", str(root), "--json"]) == 0
    return read_calls("1-048", root)[-1]


def test_a_zoom_records_the_rectangle_of_each_place_and_how_it_was_laid_out(root, capsys):
    rec = call(root, "zoom", "1-048", "0", "1@50", "--zoom", "4", "--reason", "x")
    assert rec["store"] == "mz/ocr"
    assert [b[0] for b in rec["boxes"]] == [0, 1]
    whole, part = (b[1:] for b in rec["boxes"])
    assert whole[0] <= 100 and whole[2] >= 1100 and whole[1] <= 300 and whole[3] >= 360
    assert whole[0] < part[0] < part[2] < whole[2]
    assert {"zoom", "window", "overlap", "sheet_h", "client_w"} <= set(rec)


def test_the_rectangle_is_the_one_that_was_drawn(root, capsys):
    """Cut from the scan by the log alone, it is the picture the reader was handed."""
    rec = call(root, "zoom", "1-048", "1@50", "--reason", "the mark", "--key", "")
    [sheet] = (root / "review/1-048/zoom").glob("*.png")
    n, *box = rec["boxes"][0]
    with Image.open(root / "scans/chukchi-1-048.png") as im:
        want = im.convert("L").crop(box)
    want = np.asarray(want.crop((0, 0, min(want.width, rec["window"]), want.height)))
    want = want.repeat(rec["zoom"], 0).repeat(rec["zoom"], 1)
    got = np.asarray(Image.open(sheet).convert("L"))
    at = [(y, x) for y in range(got.shape[0] - want.shape[0] + 1)
          for x in range(got.shape[1] - want.shape[1] + 1)
          if got[y, x] == want[0, 0] and (got[y, x:x + 40] == want[0, :40]).all()
          and (got[y:y + want.shape[0], x:x + want.shape[1]] == want).all()]
    assert len(at) == 1


def test_sheets_and_the_numbered_page_record_every_line_they_drew(root, capsys):
    for argv in (("sheets", "1-048"), ("numbered", "1-048")):
        rec = call(root, *argv)
        assert rec["store"] == "mz/ocr"
        assert [b[0] for b in rec["boxes"]] == [0, 1]


def test_the_log_names_the_key_sets_that_hung_under_the_sheet(root, capsys, monkeypatch):
    from harness import glyph_key
    monkeypatch.setattr(glyph_key, "load", lambda r: {
        "sets": [{"id": "hooks", "label": "", "cells": []},
                 {"id": "accents", "label": "", "cells": []}], "default": ["hooks"]})
    monkeypatch.setattr(glyph_key, "strip", lambda *a, **k: None)
    assert call(root, "zoom", "1-048", "0", "--reason", "r")["key"] == ["hooks"]
    assert call(root, "zoom", "1-048", "0", "--reason", "r",
                "--key", "accents")["key"] == ["accents"]


def test_the_series_a_person_reads_leaves_the_boxes_out(root, capsys):
    call(root, "zoom", "1-048", "0", "--reason", "the mark")
    capsys.readouterr()
    main(["reading", "calls", "1-048", "--root", str(root), "--json"])
    out = capsys.readouterr().out
    assert "the mark" in out and "boxes" not in out
    json.loads(out[:out.index("\n]") + 2] if out.startswith("[") else out[:out.index("\n}") + 2])


@pytest.mark.parametrize("argv", [
    ("numbered", "1-048"), ("sheets", "1-048", "1"),
    ("zoom", "1-048", "0", "1@50", "1@5", "--reason", "r", "--key", ""),
    ("zoom", "1-048", "1@50", "--zoom", "4", "--smooth", "--reason", "r")])
def test_an_image_comes_back_the_same_after_the_lines_have_moved(root, capsys, argv):
    call(root, "zoom", "1-048", "0", "--reason", "another call")
    call(root, *argv)
    page = root / "review/1-048"
    where = {"numbered": page / "numbered.png"}.get(argv[0])
    was = [where] if where else sorted((page / argv[0]).glob("*.png"), key=lambda p: p.stat(
        ).st_mtime_ns)[-1:]
    want = np.asarray(Image.open(was[0]).convert("L"))
    clean("1-048", root)
    assert not (page / argv[0]).exists() and (page / "calls.jsonl").exists()
    alto = root / "mz/ocr/chukchi-1-048.xml"
    alto.write_text(alto.read_text().replace('VPOS="900"', 'VPOS="700"'))

    assert main(["reading", "calls", "1-048", "--redraw", "2", "--root", str(root)]) == 0
    got, = (page / "redrawn").glob("002-*/*.png")
    assert np.array_equal(np.asarray(Image.open(got).convert("L")), want)


def test_a_call_from_before_the_boxes_is_drawn_off_todays_lines(root, capsys):
    call(root, "zoom", "1-048", "1", "--reason", "r", "--key", "")
    log = root / "review/1-048/calls.jsonl"
    rec = json.loads(log.read_text())
    log.write_text(json.dumps({k: rec[k] for k in ("action", "zoom", "only")}) + "\n")
    got, = redraw("1-048", root)
    assert got["exact"] is False and Path(got["images"]).exists()
    with pytest.raises(ValueError, match="no call 2"):
        redraw("1-048", root, {2})
