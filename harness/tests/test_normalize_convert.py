"""`normalize.convert`'s structure gate.

An XML or JSON file that does not parse is refused, since nothing could then tell the
rewrite from a corruption. A suffix with no shape check, `.txt` or `.md`, still converts.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.normalize import convert

#: Precomposed, so NFD changes the bytes; otherwise `convert` skips the file.
PRECOMPOSED = "café"


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path


class TestTheRefusal:

    def test_unparseable_xml_is_refused_and_left_alone(self, root):
        p = _write(root, "gt/ocr/chukchi-1-001.xml", f"<alto><nope {PRECOMPOSED}")
        before = p.read_text(encoding="utf-8")

        out = convert(root)

        assert out["changed"] == []
        assert len(out["failed"]) == 1
        assert "REFUSED" in out["failed"][0]["note"]
        assert "XML" in out["failed"][0]["note"]
        assert p.read_text(encoding="utf-8") == before, "refused, so untouched"

    def test_unparseable_json_is_refused_and_left_alone(self, root):
        p = _write(root, "edition/toc.json", '{"a": "' + PRECOMPOSED + '"')
        before = p.read_text(encoding="utf-8")

        out = convert(root)

        assert out["changed"] == []
        assert len(out["failed"]) == 1
        assert "REFUSED" in out["failed"][0]["note"]
        assert p.read_text(encoding="utf-8") == before

    def test_the_refusal_names_the_file(self, root):
        _write(root, "gt/ocr/chukchi-1-001.xml", f"<alto><nope {PRECOMPOSED}")
        out = convert(root)
        assert out["failed"][0]["path"] == "gt/ocr/chukchi-1-001.xml"

    def test_a_refusal_is_reported_in_dry_run_too(self, root):
        _write(root, "gt/ocr/chukchi-1-001.xml", f"<alto><nope {PRECOMPOSED}")
        out = convert(root, dry_run=True)
        assert out["changed"] == []
        assert len(out["failed"]) == 1


class TestTheRefusalDoesNotOverreach:

    def test_a_plain_text_file_still_converts(self, root):
        p = _write(root, "config/lexicon_extra.txt", PRECOMPOSED + "\n")

        out = convert(root)

        assert out["failed"] == []
        assert len(out["changed"]) == 1
        assert p.read_text(encoding="utf-8") == "café\n"

    def test_an_entity_markdown_file_still_converts(self, root):
        p = _write(root, "edition/entities/place/x.md", f"# x\n\n{PRECOMPOSED}\n")

        out = convert(root)

        assert out["failed"] == []
        assert len(out["changed"]) == 1
        assert "́" in p.read_text(encoding="utf-8")

    def test_parseable_xml_still_converts(self, root):
        p = _write(root, "gt/ocr/chukchi-1-001.xml",
                   f'<alto><String CONTENT="{PRECOMPOSED}"/></alto>')

        out = convert(root)

        assert out["failed"] == []
        assert len(out["changed"]) == 1
        assert "́" in p.read_text(encoding="utf-8")

    def test_json_that_parses_but_has_no_lines_key_still_converts(self, root):
        """`_json_shape` answers `None` both for a file that does not parse and for one
        with no `lines` key, so the refusal cannot read it."""
        # `ensure_ascii=False`, or the escaped file is ASCII and is skipped.
        p = _write(root, "edition/toc.json",
                   json.dumps({"a": PRECOMPOSED}, ensure_ascii=False))

        out = convert(root)

        assert out["failed"] == []
        assert len(out["changed"]) == 1
        assert "́" in p.read_text(encoding="utf-8")

    def test_a_lines_shaped_json_converts_and_is_shape_checked(self, root):
        p = _write(root, "review/1-001/decision.json",
                   json.dumps({"ref": "1-001",
                               "lines": {"0": {"text": PRECOMPOSED}}},
                              ensure_ascii=False))

        out = convert(root)

        assert out["failed"] == []
        assert len(out["changed"]) == 1
        assert "́" in p.read_text(encoding="utf-8")
