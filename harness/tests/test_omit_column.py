"""`reading omit`: a column of type deliberately not transcribed, the third
disposition of `gt/lines/_ink_exempt.json`, and the `<gap>` it sets.

`1-203`'s oath is printed in two columns, the Chukchi beside its Russian, and only
the Russian is keyed. A zone is a full-width band and cannot hold one column, so
the record is a column-scoped ruling in the line layer.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness import corrections as corr
from harness import generate as gen
from harness.tests.test_generate import LINE_H, lines_at, stores
from harness.tests.test_lexicon_tokens import nfd

NOTE = "the Chukchi column, not transcribed (the editor)"
COLUMN = {"x0": 590, "x1": 1400, "y0": 900, "y1": 1300}


def _alto(tmp_path: Path, ref: str, lines: list[tuple[int, int, str]]) -> None:
    p = tmp_path / "gt" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextLine ID="l{i}" HPOS="{x}" VPOS="{1000 + 100 * i}" WIDTH="{w}" '
        f'HEIGHT="80"><String CONTENT="{t}"/></TextLine>'
        for i, (x, w, t) in enumerate(lines))
    p.write_text('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
                 '<Page WIDTH="2824" HEIGHT="3897"><PrintSpace><TextBlock ID="b">'
                 f'{body}</TextBlock></PrintSpace></Page></Layout></alto>',
                 encoding="utf-8")


def test_an_untranscribed_ruling_names_its_column():
    with pytest.raises(ValueError, match="names a column"):
        corr.clean_regions("1-203", [{"y0": 1, "y1": 9, "note": NOTE,
                                      "untranscribed": True}])
    with pytest.raises(ValueError, match="keyed, or not"):
        corr.clean_regions("1-203", [{"y0": 1, "y1": 9, "x0": 0, "x1": 5,
                                      "note": NOTE, "untranscribed": True,
                                      "covered_by": 3}])


def test_a_column_answers_only_the_ink_inside_it():
    """The keyed column beside it is still checked: a band dropped there is a
    finding, whatever the ruling next door says."""
    region = corr.clean_regions("1-203", [{"y0": 1000, "y1": 2000, "x0": 600,
                                           "x1": 1400, "note": NOTE,
                                           "untranscribed": True}])
    left = {"vpos": 1200, "height": 60, "hpos": 700, "width": 500}
    right = {"vpos": 1200, "height": 60, "hpos": 1500, "width": 600}
    assert corr.ink_excuse(left, region) == region[0]
    assert corr.ink_excuse(right, region) is None


def test_a_keyed_line_inside_the_column_refuses_the_ruling(tmp_path):
    _alto(tmp_path, "1-203", [(600, 700, "Гумъ"), (1500, 600, "Я,")])
    with pytest.raises(ValueError, match="line.s. 0 are keyed inside the column"):
        corr.omit_ink("1-203", COLUMN, "column", NOTE, tmp_path)


def test_empty_lines_and_lines_running_across_the_gutter_stand(tmp_path):
    """An empty line there is the `DiscardZone` convention; a margin-numbered
    line keeps its box in the margin for its `<lb n>`, across the column."""
    _alto(tmp_path, "1-204", [(600, 700, ""), (580, 1600, "5 лаевичу"),
                              (1500, 600, "Я прямо")])
    rep = corr.omit_ink("1-204", COLUMN, "column", NOTE, tmp_path, commit=True)
    assert rep["ruling"]["untranscribed"] is True
    assert corr.untranscribed("1-204", tmp_path) == [rep["ruling"]]
    again = corr.omit_ink("1-204", COLUMN, "column", NOTE, tmp_path,
                             commit=True)
    assert again.get("already") and len(corr.untranscribed("1-204", tmp_path)) == 1


def test_the_page_sets_a_gap_where_the_column_stands(tmp_path):
    stores(tmp_path, "1-021", [
        ("MainZone-P", lines_at([nfd("Жилъ одинъ человѣкъ.")], 200)),
        ("MainZone-P", lines_at([nfd("Я, обѣщаюсь Богу.")], 200 + LINE_H))])
    d = tmp_path / "gt" / "lines"
    d.mkdir(parents=True, exist_ok=True)
    (d / corr.INK_EXEMPT_JSON).write_text(json.dumps({"1-021": [{
        "y0": 200 + LINE_H, "y1": 200 + 2 * LINE_H, "x0": 0, "x1": 900,
        "note": NOTE, "untranscribed": True}]}), encoding="utf-8")
    doc, _ = gen.build("1-021", tmp_path)
    body = doc.split("<body>")[1]
    gap = body.index('<gap reason="not transcribed" unit="column" quantity="1"/>')
    assert body.index(nfd("Жилъ")) < gap < body.index(nfd("обѣщаюсь"))
    assert body.count("<gap") == 1


def test_a_column_gap_says_column():
    from harness import tei_html
    r = tei_html.Renderer.__new__(tei_html.Renderer)
    r.ref = "1-203"
    from lxml import etree
    el = etree.fromstring('<gap xmlns="http://www.tei-c.org/ns/1.0" reason="not '
                          'transcribed" unit="column" quantity="1"/>')
    assert "A printed column not transcribed here" in r.el_gap(el)
