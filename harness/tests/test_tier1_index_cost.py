"""`tier1_terms` builds the lexicon index only when someone reads the column.

`lookup.index` parses every keyed page, and that is nearly the whole cost of
`tier1_terms`. Only `build_context` reads the `key` column. The rows are otherwise
identical either way, so these tests count what gets built.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
PROJECT = Path(__file__).parent.parent.parent / "jesup" / "bogoras-chukchi"


@pytest.fixture
def page(tmp_path: Path) -> Path:
    """Ground truth carrying two Tier-1 forms, with the real `config/marks.json`:
    without one `lookup.index` raises `MarksConfigError`, which `_with_keys` turns into
    an empty column."""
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
    # A symlink view of the store.
    view = tmp_path / "ocr"
    view.mkdir(parents=True, exist_ok=True)
    (view / p.name).symlink_to(Path("..") / "gt" / "ocr" / p.name)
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
        """`key: ""` is a claim, that no key resolves back to this form."""
        from harness.context import tier1_terms
        rows = tier1_terms("1-151", page, keys=False)
        assert all("key" not in r for r in rows)
        with pytest.raises(KeyError):
            _ = rows[0]["key"]

    def test_keys_true_still_carries_the_column(self, page):
        from harness.context import tier1_terms
        assert all("key" in r for r in tier1_terms("1-151", page))


class TestWhatGetsBuilt:
    def test_keys_false_builds_no_index_at_all(self, page, monkeypatch):
        from harness.context import tier1_terms
        built = _count_index_builds(monkeypatch)
        tier1_terms("1-151", page, keys=False)
        assert built == []

    def test_keys_true_builds_one(self, page, monkeypatch):
        """If this is also zero, the spy is not wired up."""
        from harness.context import tier1_terms
        built = _count_index_builds(monkeypatch)
        tier1_terms("1-151", page)
        assert len(built) == 1

    def test_a_supplied_index_is_used_rather_than_rebuilt(self, page, monkeypatch):
        from harness.context import tier1_terms
        from harness.lookup import index
        idx = index(page)
        built = _count_index_builds(monkeypatch)
        tier1_terms("1-151", page, idx=idx)
        assert built == []

    def test_a_supplied_index_gives_the_same_rows(self, page):
        from harness.context import tier1_terms
        from harness.lookup import index
        assert tier1_terms("1-151", page) == \
            tier1_terms("1-151", page, idx=index(page))

    def test_a_page_with_no_terms_builds_nothing(self, tmp_path, monkeypatch):
        """`_with_keys` returns early on an empty list, so a caller that built the index
        up front would cost more here. The CLI does so only for more than one ref."""
        from harness.context import tier1_terms
        built = _count_index_builds(monkeypatch)
        assert tier1_terms("1-151", tmp_path) == []
        assert built == []


class TestTheLoopHoistsIt:
    """A multi-page run builds the index once, not once a ref."""

    def test_build_context_takes_a_prebuilt_index(self, page, monkeypatch):
        from harness.context import build_context
        from harness.lookup import index
        idx = index(page)
        built = _count_index_builds(monkeypatch)
        ctx = build_context("1-151", page, idx=idx)
        assert built == []
        assert ctx["tier1_terms"], "no terms — the assertion above is vacuous"
        assert all("key" in t for t in ctx["tier1_terms"])

    def test_build_context_still_builds_one_when_given_none(self, page, monkeypatch):
        from harness.context import build_context
        built = _count_index_builds(monkeypatch)
        build_context("1-151", page)
        assert len(built) == 1

    def test_a_two_ref_validate_builds_it_once(self, page, monkeypatch):
        """Two refs through the real CLI handler."""
        from types import SimpleNamespace

        from harness.cli._tei import run_validate

        src = page / "gt" / "ocr" / "chukchi-1-151.xml"
        for ref in ("1-151", "1-152"):
            name = f"chukchi-{ref}.xml"
            (page / "gt" / "ocr" / name).write_text(
                src.read_text(encoding="utf-8"), encoding="utf-8")
            link = page / "ocr" / name
            if not link.exists():
                link.symlink_to(Path("..") / "gt" / "ocr" / name)
            tei = page / "tei" / f"chukchi-{ref}.xml"
            tei.parent.mkdir(parents=True, exist_ok=True)
            tei.write_text(
                '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text>'
                "<body><p>plain English prose.</p></body></text></TEI>",
                encoding="utf-8")

        a = SimpleNamespace(root=page, ref=("1-151", "1-152"), all=False,
                            itinerary=None, ratified=False, schema=False,
                            json=False, toon=False, pager=False)
        built = _count_index_builds(monkeypatch)
        run_validate(a)
        assert len(built) == 1, f"built the index {len(built)} times, not once"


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
