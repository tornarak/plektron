"""A folio may not be zoomed: it is legible on the numbered composite, and readers told
not to kept spending tokens on it.

The refusal is by zone and not by line, since a reader cannot know which of
`FOLIO_ZONES` holds a page's folio. It saves the spending; it does not prevent a
misread folio.
"""
from __future__ import annotations

import pytest

from harness.cli._reading import apparatus_hits
from harness.lines import parse_spans
from harness.refs import FOLIO_ZONES


def page(*zones) -> list[dict]:
    """A page as `page_lines` yields it, cut to the two fields used."""
    return [{"index": i, "zone": z} for i, z in enumerate(zones)]


ORDINARY = page("RunningTitleZone", "RunningTitleZone", "MainZone-P", "MainZone-P")


def test_a_folio_line_is_refused():
    assert apparatus_hits(ORDINARY, parse_spans("1@50")) == [1]


def test_the_running_title_is_refused_too():
    assert apparatus_hits(ORDINARY, parse_spans("0@0")) == [0]


def test_body_lines_are_untouched():
    assert apparatus_hits(ORDINARY, parse_spans("2@40,3@60")) == []


def test_one_apparatus_line_in_a_batch_is_found():
    assert apparatus_hits(ORDINARY, parse_spans("1@50,2@40")) == [1]


def test_a_discarded_line_is_refused_and_the_prose_beside_it_is_not():
    """The 1900 *Materials*' Chukchi stream is not transcribed."""
    from harness.cli._reading import discard_hits
    p = page("RunningTitleZone", "DiscardZone", "DiscardZone", "MainZone-Continued")
    assert discard_hits(p, parse_spans("1@50,3@20")) == [1]
    assert discard_hits(p, parse_spans("3@20")) == []


def test_every_folio_zone_counts_not_just_the_running_title():
    """The folio sits in the head line on an ordinary page and in the signature line at
    the foot of a gathering."""
    for zone in FOLIO_ZONES:
        assert apparatus_hits(page("MainZone-P", zone), parse_spans("1@0")) == [1]


def test_hits_come_back_in_index_order():
    p = page("RunningTitleZone", "MainZone-P", "QuireMarksZone")
    assert apparatus_hits(p, parse_spans("2@10,0@90")) == [0, 2]


def test_a_line_the_page_does_not_have_is_not_apparatus():
    """It is a different error, with its own message."""
    assert apparatus_hits(ORDINARY, parse_spans("99@50")) == []


def test_a_zone_the_page_does_not_label_is_not_apparatus():
    """An unlabelled line is a gap in the segmentation."""
    assert apparatus_hits([{"index": 0, "zone": None}], parse_spans("0@0")) == []


def test_the_other_places_of_a_call_are_zoomed(monkeypatch, capsys):
    from types import SimpleNamespace

    from harness import lines
    from harness.cli import _reading as R
    monkeypatch.setattr(lines, "page_lines", lambda *a, **k: ORDINARY)
    monkeypatch.setattr(R, "alto_for_lines", lambda *a: None)
    monkeypatch.setattr(R, "_store_dir", lambda a: "mz/ocr")
    a = SimpleNamespace(root=None)
    assert R._without_apparatus("1-048", "1@50,2@40,3@10-60", a) == "2@40,3@10-60"
    assert "left out: line 1," in capsys.readouterr().err
    with pytest.raises(ValueError, match="is refused"):
        R._without_apparatus("1-048", "1@50", a)
