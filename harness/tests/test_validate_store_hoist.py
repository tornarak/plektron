"""The entity store is read once per `tei validate` run, not twice per page.

`build_context` uses it for `entity_hits` and `validate` to resolve `@ref`. Only the
store is passed in: the other tables `validate` reads are cheap. The store is what
identity resolves against, not anything the page holds, so sharing it does not merge
two witnesses.
"""
from __future__ import annotations

from pathlib import Path

import pytest

TEI_NS = "http://www.tei-c.org/ns/1.0"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    d = tmp_path / "edition" / "entities" / "place"
    d.mkdir(parents=True)
    (d / "mariinsky-post.md").write_text(
        "# place:mariinsky-post — Mariinsky Post\n\n"
        "- by: ed\n- review: ed\n\n"
        "## aliases\n\n"
        "| form | lang | auto | note |\n"
        "|---|---|---|---|\n"
        "| Mariinsky Post | | yes | |\n",
        encoding="utf-8")
    # Without the page's ground truth `entity_hits` returns `[]` before it loads the
    # store, and a count of zero would prove nothing.
    g = tmp_path / "gt" / "ocr"
    g.mkdir(parents=True)
    (g / "chukchi-1-151.xml").write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page>'
        '<PrintSpace><TextBlock ID="r1" TAGREFS="T1" HPOS="100" VPOS="100" '
        'WIDTH="800" HEIGHT="40"><TextLine ID="l1" HPOS="100" VPOS="100" '
        'WIDTH="800" HEIGHT="40">'
        '<String CONTENT="The party reached Mariinsky Post that winter."/>'
        "</TextLine></TextBlock></PrintSpace></Page></Layout>"
        '<Tags><OtherTag ID="T1" TYPE="type" LABEL="MainZone-P"/></Tags>'
        "</alto>", encoding="utf-8")
    return tmp_path


def _page(repo: Path, body: str) -> Path:
    p = repo / "tei" / "chukchi-1-151.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'<TEI xmlns="{TEI_NS}"><teiHeader/><text><body><p>{body}</p>'
                 "</body></text></TEI>", encoding="utf-8")
    return p


def _count_loads(monkeypatch) -> list[int]:
    """Record every entity-store load. Patched at both names: `validate` imports `load`
    at module scope, `context.entity_hits` inside the function."""
    import harness.entities as E
    import harness.validate as V

    loads: list[int] = []
    real = E.load

    def spy(root=Path(".")):
        loads.append(1)
        return real(root)

    monkeypatch.setattr(E, "load", spy)
    monkeypatch.setattr(V, "load", spy)
    return loads


class TestValidateTakesASuppliedStore:
    def test_it_loads_nothing_when_handed_one(self, repo, monkeypatch):
        from harness.entities import load
        from harness.validate import validate

        store = load(repo)
        page = _page(repo, "The party reached Mariinsky Post that winter.")
        loads = _count_loads(monkeypatch)
        validate(page, {"page_ref": "1-151", "root": str(repo)}, store=store)
        assert loads == []

    def test_it_loads_one_when_handed_none(self, repo, monkeypatch):
        """If this is also zero, the spy is not wired up."""
        from harness.validate import validate

        page = _page(repo, "The party reached Mariinsky Post that winter.")
        loads = _count_loads(monkeypatch)
        validate(page, {"page_ref": "1-151", "root": str(repo)})
        assert len(loads) == 1

    def test_the_verdict_does_not_depend_on_where_the_store_came_from(self, repo):
        """An unmarked proper noun the store claims is a finding either way."""
        from harness.entities import load
        from harness.validate import validate

        page = _page(repo, "The party reached Mariinsky Post that winter.")
        ctx = {"page_ref": "1-151", "root": str(repo)}
        a = validate(page, ctx, store=load(repo))
        b = validate(page, ctx)
        assert (a.errors, a.warnings, a.worklist) == \
               (b.errors, b.warnings, b.worklist)
        assert a.metrics == b.metrics

    def test_a_supplied_store_is_not_remembered(self, repo):
        """The store is passed in, not cached."""
        from harness.entities import load
        from harness.validate import validate

        page = _page(repo, 'The party reached <rs ref="place:mariinsky-post" resp="#mz">'
                           "Mariinsky Post</rs> that winter.")
        ctx = {"page_ref": "1-151", "root": str(repo)}

        def named(rep):
            return [x for x in [*rep.errors, *rep.warnings, *rep.worklist]
                    if "mariinsky-post" in str(x)]
        assert not named(validate(page, ctx, store=load(repo)))
        (repo / "edition" / "entities" / "place" / "mariinsky-post.md").unlink()
        assert named(validate(page, ctx))        # the link names nothing now


class TestBuildContextTakesOneToo:
    def test_entity_hits_uses_the_supplied_store(self, repo, monkeypatch):
        from harness.context import entity_hits
        from harness.entities import load

        store = load(repo)
        loads = _count_loads(monkeypatch)
        entity_hits("1-151", repo, store)
        assert loads == []

    def test_entity_hits_loads_one_without(self, repo, monkeypatch):
        from harness.context import entity_hits

        loads = _count_loads(monkeypatch)
        entity_hits("1-151", repo)
        assert len(loads) == 1
