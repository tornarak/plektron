"""What a book's PDF is measured by (`harness/pdf/shape.py`)."""
from __future__ import annotations

import pytest

from harness import layout
from harness.pdf import shape
from harness.pdf.place import place


def _rec(text, x, right, y, zone="MainZone-P", index=0):
    return {"text": text, "hpos": x, "width": right - x, "vpos": y - 40, "height": 50,
            "zone": zone, "index": index, "baseline": f"{x} {y} {right} {y}"}


def test_a_text_that_only_says_yes_is_set_as_the_chukchee_is():
    assert shape.of(True) == shape.Shape()
    assert shape.Shape().page == (612, 846) and shape.Shape().face == "Brill"


def test_a_text_may_say_its_own():
    own = shape.of({"page": [574, 835], "face": "Charis SIL", "sizes": {"body": 11}})
    assert (own.page, own.face, own.middle) == ((574, 835), "Charis SIL", 287)
    assert own.sizes["body"] == 11 and own.sizes["note"] == shape.Shape().sizes["note"]


def test_a_setting_nobody_reads_is_refused():
    with pytest.raises(ValueError, match="pgae"):
        shape.of({"pgae": [1, 2]})


@pytest.mark.parametrize("name", ["bogoras-chukchee", "bogoras-materials"])
def test_the_setting_of_each_text_is_read(name):
    assert shape.of(layout.pdf(layout.repo_root() / "jesup" / name))


def test_a_scan_twice_as_fine_gives_the_same_page():
    at_300 = [_rec("w" * 60, 366, 2146, 640 + i * 60, index=i) for i in range(6)]
    at_600 = [_rec("w" * 60, 732, 4292, 1280 + i * 120, index=i) for i in range(6)]
    for r in at_600:
        r |= {"vpos": r["vpos"] - 40, "height": 100}

    def measure(words, size):
        return 1780 * .24 * size / 15
    fine = shape.at_300(at_600, 600)
    assert place("1-001", fine, 518, measure).lines == place("1-001", at_300, 518, measure).lines
    assert shape.at_300(at_300, 300) == at_300


def test_a_page_of_another_size_has_its_text_in_its_own_middle():
    recs = [_rec("w" * 60, 366, 2146, 640 + i * 60, index=i) for i in range(6)]
    leaf = place("1-001", recs, 518, lambda w, s: 1780 * .24 * s / 15,
                 shape.of({"page": [500, 700], "head": 70}))
    assert (leaf.left + leaf.right) / 2 == pytest.approx(250)
    assert leaf.lines[0].y == pytest.approx(70 + (640 - 518) * .24 * 1.045)
