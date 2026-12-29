"""The document printed, numbered and read back (`harness/pdf/press.py`)."""
from __future__ import annotations

import shutil
import subprocess
from functools import cache
from pathlib import Path

import pymupdf
import pytest

from harness.epub.make import Unequipped
from harness.pdf import press, sheet
from harness.web import mapshots

REPO = Path(__file__).resolve().parents[2]


@cache
def _printed(words: str, more: str = "") -> tuple[bytes, list]:
    if not any(map(shutil.which, mapshots.BROWSERS)):
        pytest.skip("no Chromium here")
    try:
        press.font()
    except Unequipped:
        pytest.skip("no Brill here")
    css = (REPO / "harness/pdf/pdf.css").read_text(encoding="utf-8")
    line = ('<div class="l full" data-w="100" style="left:90pt;top:90pt;font-size:13.6pt">'
            f"{words}</div>")
    return press.printed(
        f'<!doctype html><meta charset="utf-8"><title>x</title><style>{css}</style>'
        f'<div class="leaf" id="leaf-1-044">{line}<a href="#n">n</a></div>'
        f'<div class="leaf" id="leaf-1-045"><span class="id" id="n"></span>{more}</div>'
        f"<script>{sheet.FIT}</script>")


def _plain(*pages: str) -> bytes:
    doc = pymupdf.open()
    for words in pages:
        doc.new_page().insert_text((72, 72), words)
    return doc.tobytes()


def test_a_dotted_letter_survives():
    data, _ = _printed("Attɪˊg̣ɪtkɪ")
    assert press.faults(data, [(0, "1-044", ["Attɪˊg̣ɪtkɪ"])]) == []


def test_a_lost_dot_is_a_fault_that_names_its_page():
    data, _ = _printed("Attɪˊgɪtkɪ")
    fault, = press.faults(data, [(0, "1-044", ["Attɪˊg̣ɪtkɪ"])])
    assert "1-044" in fault and "Attɪˊg̣ɪtkɪ" in fault


def test_a_line_on_the_wrong_page_is_a_fault():
    data = _plain("He came.", "He left.")
    assert press.faults(data, [(0, "1-044", ["He came."]), (1, "1-045", ["He left."])]) == []
    assert len(press.faults(data, [(1, "1-045", ["He came."])])) == 1


def test_small_letters_and_line_end_hyphens_read_back_as_the_words():
    data = _plain("stages of devel-opment.")
    assert press.faults(data, [(0, "1-044", ["STAGES OF DEVEL-", "OPMENT."])]) == []


def test_lines_drawn_together_are_told():
    _, tight = _printed("a line of far too many words for the room it is given here")
    (leaf, by, words), = tight
    assert leaf == "1-044" and by < -.02 and words.startswith("a line of")
    assert _printed("Attɪˊg̣ɪtkɪ")[1] == []


def test_every_font_in_the_file_is_brill():
    data, _ = _printed("Attɪˊg̣ɪtkɪ", '<i class="it">Phoca</i>')
    assert {f.rpartition("+")[2].partition("-")[0] for f in press.fonts(data)} == {"Brill"}


def test_an_id_is_found_on_its_page():
    data, _ = _printed("x")
    assert press.where(data, ["n"]) == {"n": 1}


def test_a_link_to_nothing_is_told():
    # An anchor with no size inside a box that clips: Chromium takes it for the next thing
    # painted, and where nothing is, makes no place of it.
    data, _ = _printed("x", '<a href="#z">z</a>')
    assert press.dead(data) == []
    leaf = '<div style="position:relative;height:700px;overflow:hidden;break-after:page">'
    data, _ = press.printed(f'<title>[]</title>{leaf}<a href="#z">z</a><a href="#y">y</a></div>'
                            f'{leaf}<b id="y">x</b><i style="position:absolute" id="z"></i></div>')
    assert press.dead(data) == ["z"]


def test_no_font_is_refused_by_name(monkeypatch):
    def match(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0, "DejaVu Sans|/usr/share/DejaVuSans.ttf", "")
    monkeypatch.setattr(press.subprocess, "run", match)
    with pytest.raises(Unequipped, match="Brill.*brill.com/brill-typeface"):
        press.font()


def test_no_browser_is_refused_by_name(monkeypatch):
    monkeypatch.setattr(mapshots.shutil, "which", lambda name: None)
    with pytest.raises(Unequipped, match="[Cc]hromium"):
        press.printed("<p>x")


def test_the_book_opens_at_a_printed_number():
    data = press.finish(
        _plain(*"abcdef"), {"title": 0, "leaf-1-044": 1, "leaf-1-045": 2, "leaf-1-046": 3,
                            "notice.souls": 4, "chI": 1},
        [("title", "Title page"), ("leaf-1-044", "306"), ("leaf-1-045", "307"),
         ("leaf-1-046", "Plate I"), ("notice.souls", "733")],
        [(1, "Of names", "chI"), (1, "Notices", "notice.souls")],
        {"title": "The Chukchee", "author": "Waldemar Bogoras"})
    doc = pymupdf.open(stream=data)
    assert [doc[i].get_label() for i in range(6)] == \
        ["Title page", "306", "307", "Plate I", "733", "734"]
    assert doc.get_page_numbers("307") == [2]
    assert [row[:3] for row in doc.get_toc()] == [[1, "Of names", 2], [1, "Notices", 5]]
    assert (doc.metadata["title"], doc.metadata["author"]) == \
        ("The Chukchee", "Waldemar Bogoras")
