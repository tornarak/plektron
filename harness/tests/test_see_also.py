"""A line below a paragraph that leads to where its matter is told (`harness/see_also.py`)."""
from __future__ import annotations

import json
import shutil

import pytest

from harness import rulings, see_also
from harness import rulings_db as db
from harness.layout import site_base
from harness.tests.test_issues import book  # noqa: F401
from harness.tests.test_shelf import at, shelf, two  # noqa: F401

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
BY = "model:tester"
TOC = [{"id": "chXXI", "level": 1, "chapter": "XXI", "number": "XXI", "title": "Strong Men",
        "page_start": 639},
       {"id": "chXXI.10", "level": 2, "chapter": "XXI", "number": "", "title": "Slaves",
        "page_start": 659}]


def test_a_place_is_called_by_its_chapter_and_section():
    assert see_also.words(TOC, 1, "chXXI.10", None) == ["Chapter XXI", "section “Slaves”"]
    assert see_also.words(TOC, 1, "chXXI", None) == ["Chapter XXI"]
    quoted = [TOC[0], TOC[1] | {"title": "“Strong Men”"}]
    assert see_also.words(quoted, 1, "chXXI.10", None)[1] == "section “Strong Men”"
    assert see_also.words(TOC, 1, "", 660) == ["Chapter XXI"]
    assert see_also.words(TOC, 1, "", None) == []


def test_a_chapter_counted_in_its_part_is_called_with_it():
    toc = [e | {"counted_in": 2} for e in TOC]
    assert see_also.words(toc, 1, "chXXI", None) == ["Part II, Chapter XXI"]


def test_a_numbered_text_is_called_by_its_number_and_title():
    toc = [{"id": "secII", "level": 1, "number": "", "title": "Отдѣлъ II"},
           {"id": "n49", "level": 2, "number": "49", "title": "Вѣсть", "title_en": "Tidings"}]
    assert see_also.words(toc, 2, "n49", None) == ["No. 49, “Tidings”"]


def _words(root) -> str:
    """Some words only one block of the page has."""
    from harness.editorial import blocks, find
    for said in blocks(root, "1-021").values():
        for t in said:
            words = " ".join(t.split()[:4])
            try:
                find(root, "1-021", words)
            except ValueError:
                continue
            return words
    raise AssertionError("no block to hang a line on")


def test_a_line_stands_below_its_paragraph_and_leads_to_the_other_book(two, shelf):  # noqa: F811
    one, other = two
    (other / "edition").mkdir(exist_ok=True)
    (other / "edition" / "toc.json").write_text(json.dumps({"entries": TOC}), encoding="utf-8")
    after = _words(one)
    got = see_also.add(one, "1-021", after, "second:chXXI.10", BY, commit=True)
    assert got["status"] == "proposed"
    see_also.add(one, "1-021", after, "second-1-021", "ed", commit=True)
    html = at(shelf).get(f"{site_base(one)}/page/1-021").text
    assert "Chapter XXI, section “Slaves”, p. 659 ↗" in html and "data-see" not in html
    # The section's heading stands nowhere in that text, so its line has no link; the page's has.
    assert f'href="{site_base(other)}/page/' in html
    assert html.count('class="inote see proposed"') == 1 and html.count('class="inote see"') == 1


def test_a_line_to_nowhere_is_refused_and_one_that_lost_its_place_is_an_error(two):  # noqa: F811
    one, other = two
    after = _words(one)
    for bad, why in (("second:chXXX", "no chXXX"), ("third-1-021", "no book 'third'"),
                     ("second-1-999", "no scan 1-999"), ("p. 420", "is no place")):
        with pytest.raises(ValueError, match=why):
            see_also.add(one, "1-021", after, bad, BY, commit=True)
    assert db.stored(one, "see_also") == []
    see_also.add(one, "1-021", after, "second-1-021", BY, commit=True)
    assert see_also.lost(one, ["1-021"]) == []
    (other / "project.json").unlink()
    from harness import layout
    layout._project.cache_clear()
    (row,) = see_also.lost(one, ["1-021"])
    assert (row["kind"], row["cost"]) == ("see_also", "error")
    assert rulings.DEAD_COSTS["see_also"] == "report"
