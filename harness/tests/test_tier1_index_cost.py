"""`tier1_terms` never walks the corpus: its `key` column is the form's own spelling.

`lookup.index` parses every keyed page. These tests count what gets built.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
PROJECT = Path(__file__).parent.parent.parent / "jesup" / "bogoras-chukchee"


@pytest.fixture
def page(tmp_path: Path) -> Path:
    """Ground truth carrying two Tier-1 forms, with the real `config/marks.json`."""
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "marks.json").write_text(
        (PROJECT / "config" / "marks.json").read_text(encoding="utf-8"),
        encoding="utf-8")
    p = tmp_path / "gt" / "ocr" / "chukchi-1-151.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page><PrintSpace>'
        '<TextBlock ID="r1" TAGREFS="T1"><TextLine ID="l1">'
        '<String CONTENT="the ringed seal is called kełiˊlın here"/>'
        "</TextLine>"
        '<TextLine ID="l2"><String CONTENT="and the bearded seal uˊᵋnel"/>'
        "</TextLine></TextBlock>"
        "</PrintSpace></Page></Layout>"
        '<Tags><OtherTag ID="T1" TYPE="type" LABEL="MainZone-P"/></Tags>'
        "</alto>", encoding="utf-8")
    # `build_context` walks `scans/` for the page's neighbours, by name only, and
    # `farms.require` refuses an absent tree.
    (tmp_path / "scans").mkdir(parents=True, exist_ok=True)
    for n in ("1-151", "1-152"):
        (tmp_path / "scans" / f"chukchi-{n}.png").write_bytes(b"")
    return tmp_path


def _count_index_builds(monkeypatch) -> list[int]:
    """Record every `lookup.index` build `context` triggers."""
    import harness.lookup as lk

    built: list[int] = []
    real = lk.index

    def spy(root, exclude=None, **kw):
        built.append(1)
        return real(root, exclude, **kw)

    monkeypatch.setattr(lk, "index", spy)
    return built


class TestTheColumnIsOptional:
    def test_the_rows_are_identical_but_for_the_key(self, page):
        from harness.context import tier1_terms
        with_ = tier1_terms("1-151", page)
        without = tier1_terms("1-151", page, keys=False)
        assert [{k: v for k, v in r.items() if k != "key"} for r in with_] == without
        assert without, "the fixture produced no terms — this test proves nothing"

    def test_the_column_is_absent_rather_than_empty(self, page):
        """`key: ""` is a claim, that this form has none."""
        from harness.context import tier1_terms
        rows = tier1_terms("1-151", page, keys=False)
        assert all("key" not in r for r in rows)
        with pytest.raises(KeyError):
            _ = rows[0]["key"]

    def test_keys_true_still_carries_the_column(self, page):
        from harness.context import tier1_terms
        assert all("key" in r for r in tier1_terms("1-151", page))


class TestWhatGetsBuilt:
    @pytest.mark.parametrize("keys", [True, False])
    def test_no_index_is_built_for_the_terms(self, page, monkeypatch, keys):
        from harness.context import tier1_terms
        built = _count_index_builds(monkeypatch)
        assert tier1_terms("1-151", page, keys=keys)
        assert built == []

    def test_nor_for_a_pages_whole_context(self, page, monkeypatch):
        from harness.context import build_context
        built = _count_index_builds(monkeypatch)
        ctx = build_context("1-151", page)
        assert any(t["key"] for t in ctx["tier1_terms"])
        assert built == []


class TestValidateDoesNotRebuildIt:
    def test_validate_builds_no_index_for_its_adopted_set(self, page, monkeypatch):
        """`validate` re-reads the terms from the store on purpose, since taking them
        from `ctx` would make the two witnesses one, but needs no index for it."""
        from harness.validate import validate

        tei = page / "tei" / "chukchi-1-151.xml"
        tei.parent.mkdir(parents=True, exist_ok=True)
        tei.write_text(
            '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
            "<p>plain English prose with no marked spans at all.</p>"
            "</body></text></TEI>", encoding="utf-8")
        ctx = {"page_ref": "1-151", "root": str(page)}
        built = _count_index_builds(monkeypatch)
        validate(tei, ctx)
        assert built == [], "validate rebuilt the lexicon index"
