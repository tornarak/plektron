"""A page behind its stores: how the check finds one, and the verbs that rebuild it.

Both ask the builder. There is no second reading of which names a page links.
"""
from __future__ import annotations

import re

import pytest
from conftest import write_project
from test_entities import entry
from test_generate import lines_at
from test_generate import stores as write_stores

from harness import entities
from harness import generate as gen
from harness.refresh import refresh_pages
from harness.validate import validate

REF = "1-021"
#: What `generate` reports of a page it wrote.
WROTE = {"written": True}


@pytest.fixture
def book(tmp_path):
    """One page that can be built, naming Markova twice, the second time over a line end."""
    write_stores(tmp_path, REF, [("MainZone-P", lines_at(
        ["He left Markova in June, and came to Mar-", "kova again with a raven."]))])
    entry(tmp_path, "place:markovo", canonical="Markovo", status="ratified",
          aliases=[("Markova", True)])
    gen.generate(REF, tmp_path)
    return tmp_path


def behind(root) -> list[str]:
    """What the check says of the page's age, the builder's stores in hand."""
    rep = validate(gen.gen_path(REF, root), {"page_ref": REF, "root": str(root)},
                   shared=gen.stores(root))
    return [w for w in rep.warnings if w.startswith("out of date")]


def test_a_page_just_built_is_never_out_of_date(book):
    assert '<name type="toponym" ref="place:markovo"' in gen.gen_path(REF, book).read_text("utf-8")
    assert behind(book) == []


def test_a_link_taken_out_is_the_link_named(book):
    p = gen.gen_path(REF, book)
    text = p.read_text("utf-8")
    p.write_text(re.sub(r"<name [^>]*>(Markova)</name>", r"\1", text, count=1), "utf-8")
    said, = behind(book)
    assert "1 link(s)" in said and "Markova → place:markovo" in said
    assert f"harness tei generate {REF}" in said


def test_an_entry_ratified_since_is_named(book):
    entry(book, "taxon:corvus-corax", canonical="Raven", status="ratified",
          aliases=[("raven", True)])
    said, = behind(book)
    assert "raven → taxon:corvus-corax" in said and "Markova" not in said


def test_a_page_the_stores_build_differently_says_so_where_no_link_is_missing(book):
    p = gen.gen_path(REF, book)
    p.write_text(p.read_text("utf-8").replace("in June", "in July"), "utf-8")
    said, = behind(book)
    assert "link(s)" not in said


def test_a_name_already_linked_is_rebuilt_when_a_second_entry_claims_it(book):
    """The link becomes the card listing both. Looking only for names with no link would
    leave the page naming one of the two."""
    entry(book, "river:markova", canonical="Markova", status="ratified",
          aliases=[("Markova", True)])
    assert refresh_pages(book, entities.load(book), ["river:markova"]) == [REF]
    page = gen.gen_path(REF, book).read_text("utf-8")
    assert 'ref="disambig:markova"' in page and 'ref="place:markovo"' not in page


def test_a_page_that_names_the_entry_and_does_not_change_is_not_listed(book):
    assert refresh_pages(book, entities.load(book), ["place:markovo"]) == []


def test_a_name_is_found_in_a_correction_and_beside_one(tmp_path):
    entry(tmp_path, "water:kuluchi", canonical="Kuluchi", status="ratified",
          aliases=[("Kuluchi Bay", True)])
    store = entities.load(tmp_path)
    for body in ("<choice><sic>Kulucin</sic><corr>Kuluchi</corr></choice> Bay",
                 "<choice><sic>Kuluchi</sic><corr>Kulucin</corr></choice> Bay"):
        _page(tmp_path, REF, f"<p>At {body}.</p>")
        assert entities.naming(["water:kuluchi"], [REF], store, tmp_path) == [REF], body


def _page(root, ref, body):
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>'
                 f"<text><body>{body}</body></text></TEI>", encoding="utf-8")
    return p


def test_both_ways_of_ratifying_regenerate_the_same_pages(tmp_path, monkeypatch):
    """`harness entity ratify` and the click in the reading view. Neither edits a page
    in place."""
    from types import SimpleNamespace

    from harness import edition_ui
    from harness.cli import _entity

    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None:
                        called.append((root.name, ref)) or WROTE)

    def fresh(root):
        entry(root, "place:markovo", status="proposed", canonical="Markovo",
              aliases=[("Markova", True)])
        return _page(root, "1-021", "<p>He left Markova in June.</p>")

    cli_root = write_project(tmp_path / "cli")
    page = fresh(cli_root)
    before = page.read_text(encoding="utf-8")
    _entity.run_ratify(SimpleNamespace(
        root=cli_root, idents=["place:markovo"], all=False, commit=True,
        json=False, toon=False, pager=False))
    assert page.read_text(encoding="utf-8") == before        # not edited

    web_root = write_project(tmp_path / "web")
    fresh(web_root)
    got = edition_ui._ratify("place:markovo", web_root)
    assert got["ok"] and got["pages"] == ["1-021"]
    assert called == [("cli", "1-021"), ("web", "1-021")]


def test_a_report_only_ratify_writes_nothing(tmp_path):
    from types import SimpleNamespace

    from harness.cli import _entity

    entry(tmp_path, "place:markovo", status="proposed", canonical="Markovo",
          aliases=[("Markova", True)])
    page = _page(tmp_path, "1-021", "<p>He left Markova in June.</p>")
    before = page.read_text(encoding="utf-8")
    _entity.run_ratify(SimpleNamespace(
        root=tmp_path, idents=["place:markovo"], all=False, commit=False,
        json=False, toon=False, pager=False))
    assert page.read_text(encoding="utf-8") == before


def test_the_endpoint_names_the_pages_it_regenerated(tmp_path):
    """So that "it linked nothing" does not look like "it did not run"."""
    from harness import edition_ui

    entry(tmp_path, "place:markovo", status="proposed", canonical="Markovo",
          aliases=[("Markova", True)])
    _page(tmp_path, "1-021", "<p>nothing about it here.</p>")
    p = _page(tmp_path, "1-035", "<p>He left Markova in June.</p>")

    got = edition_ui._ratify("place:markovo", tmp_path)
    assert got["ok"] and got["pages"] == ["1-035"]
    # The page has no `gt/ocr/` to rebuild from, which does not fail the ratifying.
    assert "ref=" not in p.read_text(encoding="utf-8")


def test_a_page_is_rebuilt_and_never_edited(tmp_path, monkeypatch):
    """A link added in place would stand beside the generator's comment that the entry
    is still `proposed`; `tei generate` rebuilds both."""
    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo",
          aliases=[("Markova", True)])
    d = tmp_path / "tei"
    d.mkdir(parents=True)
    src = ('<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
           "<p>He left Markova in June.</p>"
           "<!-- entity candidate: 'Markova' — place:markovo, whose entry is "
           "still `proposed` -->"
           "</body></text></TEI>")
    (d / "chukchi-1-035.xml").write_text(src, encoding="utf-8")

    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None: called.append(ref) or WROTE)
    assert refresh_pages(tmp_path, entities.load(tmp_path),
                           ["place:markovo"]) == ["1-035"]
    assert called == ["1-035"]
    assert (d / "chukchi-1-035.xml").read_text(encoding="utf-8") == src


def test_refresh_pages_writes_nothing_when_asked_not_to(tmp_path, monkeypatch):
    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo",
          aliases=[("Markova", True)])
    d = tmp_path / "tei"
    d.mkdir(parents=True)
    (d / "chukchi-1-035.xml").write_text(
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
        "<p>Markova</p></body></text></TEI>", encoding="utf-8")
    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None: called.append(ref) or WROTE)
    assert refresh_pages(tmp_path, entities.load(tmp_path),
                           ["place:markovo"], write=False) == ["1-035"]
    assert called == []


# ---------------------------------- the other two verbs that move the licence

def _args(root, **kw):
    from types import SimpleNamespace

    return SimpleNamespace(root=root, json=False, toon=False, pager=False,
                           **{"commit": False, "shared": True, **kw})


def _alias(root, ident, form, **kw):
    from harness.cli import _entity

    _entity.run_alias(_args(root, ident=ident, form=form,
                            **{"lang": "", "auto": "yes", "note": "", **kw}))


def _draft(root, ref, body):
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/>'
                 f"<text><body>{body}</body></text></TEI>", encoding="utf-8")
    return p


def test_an_auto_alias_on_a_ratified_entry_regenerates_the_pages_it_licenses(
        tmp_path, monkeypatch):
    """An `auto: yes` form added to a ratified entry widens what a rule may link, as
    ratifying does."""
    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo",
          aliases=[("Markova", True)])
    _page(tmp_path, "1-021", "<p>He left Markovo in June.</p>")
    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None: called.append(ref) or WROTE)
    _alias(tmp_path, "place:markovo", "Markovo", commit=True)
    assert called == ["1-021"]


def test_a_report_only_alias_writes_neither_the_entry_nor_a_page(tmp_path):
    p = entry(tmp_path, "place:markovo", status="ratified",
              canonical="Markovo", aliases=[("Markova", True)])
    page = _page(tmp_path, "1-021", "<p>He left Markovo in June.</p>")
    before = (p.read_text(encoding="utf-8"), page.read_text(encoding="utf-8"))
    _alias(tmp_path, "place:markovo", "Markovo")
    assert (p.read_text(encoding="utf-8"),
            page.read_text(encoding="utf-8")) == before


def test_an_alias_that_licenses_nothing_runs_no_pass(tmp_path, monkeypatch):
    """The trigger is `auto_forms`' answer, and this entry is only proposed."""
    entry(tmp_path, "place:markovo", status="proposed", canonical="Markovo",
          aliases=[("Markova", True)])
    _page(tmp_path, "1-021", "<p>He left Markovo in June.</p>")
    called = []
    monkeypatch.setattr("harness.refresh.refresh_pages",
                        lambda *a, **k: called.append(1) or [])
    _alias(tmp_path, "place:markovo", "Markovo", commit=True)
    assert called == []


def test_an_auto_alias_regenerates_the_drafts_that_print_it(tmp_path,
                                                            monkeypatch):
    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo",
          aliases=[("Markova", True)])
    _draft(tmp_path, "1-035", "<p>He left Markovo in June.</p>")
    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None: called.append(ref) or WROTE)
    _alias(tmp_path, "place:markovo", "Markovo", commit=True)
    assert called == ["1-035"]


def test_a_rename_rebuilds_the_drafts_holding_the_old_ref(tmp_path,
                                                          monkeypatch):
    from harness.cli import _entity

    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo")
    _draft(tmp_path, "1-035",
           '<p><rs ref="place:markovo" resp="#mz">Markova</rs></p>')
    called = []

    def built(ref, root=None, shared=None):
        called.append(ref)
        return {"written": True, "why": ""}
    monkeypatch.setattr("harness.generate.generate", built)
    _entity.run_rename(_args(tmp_path, old="place:markovo", new="place:markovo-1",
                             canonical="", commit=True))
    assert called == ["1-035"]


def test_a_report_only_rename_rebuilds_nothing(tmp_path, monkeypatch):
    from harness.cli import _entity

    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo")
    _draft(tmp_path, "1-035",
           '<p><rs ref="place:markovo" resp="#mz">Markova</rs></p>')
    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None: called.append(ref) or WROTE)
    _entity.run_rename(_args(tmp_path, old="place:markovo",
                             new="place:markovo-1", canonical=""))
    assert called == []


def test_a_draft_the_generator_will_not_build_does_not_fail_the_rename(
        tmp_path, monkeypatch):
    from harness.cli import _entity
    from harness.generate import Unready

    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo")
    _draft(tmp_path, "1-035",
           '<p><rs ref="place:markovo" resp="#mz">Markova</rs></p>')

    def unready(ref, root=None, shared=None):
        raise Unready(f"{ref}: no gt/ocr/")

    monkeypatch.setattr("harness.generate.generate", unready)
    _entity.run_rename(_args(tmp_path, old="place:markovo",
                             new="place:markovo-1", canonical="", commit=True))
    assert (tmp_path / "edition" / "entities" / "place" / "markovo-1.md").exists()


def test_an_alias_row_has_no_double_space_in_any_cell(tmp_path):
    """`corpus normalize` reads two spaces as sentence spacing (`keying_spec.md` §2.9),
    so an empty cell is `| |`."""
    p = entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo")
    for form, kw in (("Markova", {"lang": "ckt", "auto": "yes", "note": ""}),
                     ("Markovskoye", {"lang": "", "auto": "no", "note": ""}),
                     ("Markovo", {"lang": "ru", "auto": "no", "note": "1-021"})):
        _alias(tmp_path, "place:markovo", form, commit=True, **kw)
    text = p.read_text(encoding="utf-8")
    assert "|  |" not in text
    assert "| Markova | ckt | yes | |" in text
    assert "| Markovskoye | | no | |" in text
    assert "| Markovo | ru | no | 1-021 |" in text


def test_a_report_only_ratify_lists_the_pages_a_text_tables_forms_reach(tmp_path, capsys):
    """The table is still `proposed` when the preview runs; pages are found by every
    alias form, licensed or not."""
    from types import SimpleNamespace

    from harness.cli import _entity
    from harness.layout import stem

    root = write_project(tmp_path)
    p = entry(root, "place:markovo", status="proposed", canonical="Markovo")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "\n## gloss", f"\n## aliases: {stem(root)}\n\n- status: proposed\n\n"
                      "| form | lang | auto | note |\n|---|---|---|---|\n"
                      "| Markova | | yes | |\n\n## gloss"), encoding="utf-8")
    _page(root, "1-021", "<p>He left Markova in June.</p>")
    _entity.run_ratify(SimpleNamespace(
        root=root, idents=["place:markovo"], all=False, commit=False,
        json=False, toon=False, pager=False))
    shown = capsys.readouterr().out
    assert "pages this changes" in shown and "1-021" in shown
