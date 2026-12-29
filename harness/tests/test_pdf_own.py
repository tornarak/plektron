"""The edition's own pages as the PDF is given them (`harness/pdf/own.py`)."""
from __future__ import annotations

import pytest
from lxml import html

from harness.pdf import own


def _node(said: str, picture=None):
    return own.node(html.fromstring(said), picture or (lambda src: (src, 100, 50)), (200, 120))


def _said(n) -> str:
    return n if isinstance(n, str) else "".join(map(_said, n["k"]))


def test_an_element_is_its_tag_its_classes_and_what_is_in_it():
    n = _node('<p class="also x" id="a">One <b>two</b>.</p>')
    assert (n["t"], n["c"], n["id"]) == ("p", ["also", "x"], "a")
    assert n["k"][0] == "One " and n["k"][1]["t"] == "b" and n["k"][2] == "."


def test_the_space_between_blocks_and_at_a_paragraphs_ends_is_no_text():
    n = _node("<section>\n  <p>\n One\n  two </p>\n  <p><i>a</i> <b>b</b></p>\n</section>")
    assert [k["t"] for k in n["k"]] == ["p", "p"]
    assert _said(n["k"][0]) == "One two"
    assert _said(n["k"][1]) == "a b"


def test_a_no_break_space_is_kept():
    assert _said(_node("<p>p.\u00a07</p>")) == "p.\u00a07"


def test_a_link_says_where_and_what_kind():
    n, = _node('<p><a class="ent people" href="#people.x">X</a></p>')["k"]
    assert (n["to"], n["c"]) == ("#people.x", ["ent", "people"])


@pytest.mark.parametrize("said, size, set_as", [
    ('<figure class="map"><img src="a"></figure>', (400, 100), (200, 50)),
    ('<figure class="map"><img src="a"></figure>', (300, 300), (120, 120)),
    ('<figure class="portrait"><img src="a"></figure>', (400, 200), (120, 60))])
def test_a_picture_is_as_large_as_it_has_room_for(said, size, set_as):
    img, = _node(said, lambda src: (f"{src}.jpg", *size))["k"]
    assert img["src"] == "a.jpg" and (img["w"], img["h"]) == set_as
