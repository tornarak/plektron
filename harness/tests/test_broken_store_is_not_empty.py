"""A store that will not parse must not read as a store with nothing in it.

For `zones._figure_rects` and `detectors._restored_refs` the empty answer is also the
common one, so nothing downstream would notice.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_scan

from harness import detectors, zones


def _fig_alto(root: Path, ref: str, body: str) -> Path:
    p = root / "gt" / "fig" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


class TestFigureRects:

    def test_a_page_with_no_figure_file_is_still_empty(self, tmp_path):
        assert zones._figure_rects("1-021", tmp_path) == []

    def test_an_unparseable_figure_file_is_not_an_empty_page(self, tmp_path):
        """lxml's own error, which `cli.main` prints with the file's name
        (`test_unattended.py`)."""
        from lxml import etree

        _fig_alto(tmp_path, "1-021", "<alto><TextBlock")
        with pytest.raises(etree.XMLSyntaxError):
            zones._figure_rects("1-021", tmp_path)

    def test_a_well_formed_file_still_yields_its_rects(self, tmp_path):
        _fig_alto(tmp_path, "1-021",
                  '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">'
                  '<Layout><Page><PrintSpace>'
                  '<TextBlock ID="b1" HPOS="10" VPOS="20" WIDTH="30" HEIGHT="40"/>'
                  '</PrintSpace></Page></Layout></alto>')
        assert zones._figure_rects("1-021", tmp_path) == [(10, 40, 20, 60)]


class TestRestoredRefs:

    def test_an_empty_shell_is_excluded_quietly(self, tmp_path):
        """A page with no `CONTENT` is not keyed, which is no fault."""
        write_scan(tmp_path, "1-021")
        p = tmp_path / "gt" / "ocr" / "chukchi-1-021.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">'
                     '<String CONTENT=""/></alto>', encoding="utf-8")
        assert detectors._restored_refs(tmp_path) == []

    def test_an_unparseable_page_is_not_an_unkeyed_page(self, tmp_path):
        write_scan(tmp_path, "1-021")
        p = tmp_path / "gt" / "ocr" / "chukchi-1-021.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("<alto><String", encoding="utf-8")

        with pytest.raises(ValueError, match="1-021"):
            detectors._restored_refs(tmp_path)

    def test_the_refusal_is_one_cli_main_can_print(self, tmp_path):
        """`ValueError`, not lxml's `XMLSyntaxError`, which subclasses `SyntaxError`."""
        write_scan(tmp_path, "1-021")
        p = tmp_path / "gt" / "ocr" / "chukchi-1-021.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("<alto><String", encoding="utf-8")

        with pytest.raises(ValueError) as e:
            detectors._restored_refs(tmp_path)
        assert not isinstance(e.value, SyntaxError)

    def test_a_keyed_page_still_comes_back(self, tmp_path):
        write_scan(tmp_path, "1-021")
        p = tmp_path / "gt" / "ocr" / "chukchi-1-021.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">'
                     '<String CONTENT="word"/></alto>', encoding="utf-8")
        assert detectors._restored_refs(tmp_path) == ["1-021"]
