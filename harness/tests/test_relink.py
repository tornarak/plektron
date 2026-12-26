"""The rule-applied links a page lacks, and the verbs that rebuild such a page.

`validate` checks only the `#mz` links a page has.
"""
from __future__ import annotations

from conftest import write_project
from test_entities import entry

from harness import entities, relink

HEAD = "<TEI><text><body>"
FOOT = "</body></text></TEI>"


def store(tmp_path, *, status="ratified", auto=True, form="Markova"):
    entry(tmp_path, "place:markovo", status=status, canonical="Markovo",
          aliases=[(form, auto)])
    return entities.load(tmp_path)


def test_a_form_in_plain_prose_is_linked(tmp_path):
    s = store(tmp_path)
    got, applied, _ = relink.relink(f"{HEAD}<p>He left Markova in June.</p>{FOOT}", s)
    assert ('<name type="toponym" ref="place:markovo" resp="#mz">Markova</name>'
            in got)
    assert applied == [{"form": "Markova", "id": "place:markovo"}]


def test_everything_the_rule_did_not_touch_comes_back_byte_identical(tmp_path):
    """So it rewrites the source text; a parse tree would re-indent and re-quote it."""
    s = store(tmp_path)
    src = (f'{HEAD}\n  <p rend="odd"   n=\'3\'>He left Markova in June.</p>\n'
           f"  <!-- a note with a > in it, and the word Markova -->\n{FOOT}")
    got, _a, _sk = relink.relink(src, s)
    assert got.replace(
        '<name type="toponym" ref="place:markovo" resp="#mz">', "").replace(
        "</name>", "") == src


def test_a_comment_is_not_page_text(tmp_path):
    """A naive `<[^>]*>` ends at the `>` inside the comment and reads the rest as text."""
    s = store(tmp_path)
    got, applied, _ = relink.relink(
        f"{HEAD}<p>x</p><!-- 3 > 2, and Markova is here -->{FOOT}", s)
    assert applied == []
    assert "ref=" not in got


def test_an_already_linked_form_is_left_alone(tmp_path):
    s = store(tmp_path)
    src = (f'{HEAD}<p><rs ref="place:markovo" resp="#mz">Markova</rs></p>{FOOT}')
    got, applied, _ = relink.relink(src, s)
    assert got == src and applied == []


def test_a_tier1_handle_is_enclosed_and_never_pierced(tmp_path):
    entry(tmp_path, "place:uelen", status="ratified", canonical="Uelen",
          aliases=[("Uelen", True)])
    s = entities.load(tmp_path)
    src = f'{HEAD}<p><foreign index="1">Uelen</foreign></p>{FOOT}'
    got, applied, _ = relink.relink(src, s)
    assert ('<name type="toponym" ref="place:uelen" resp="#mz">'
            '<foreign index="1">Uelen</foreign></name>') in got
    assert [a["id"] for a in applied] == ["place:uelen"]
    assert '<foreign index="1">Uelen</foreign>' in got


def test_the_innermost_handle_is_enclosed_and_not_its_wrapper(tmp_path):
    """The shape `tei generate` writes. The reference is an `<rs>` though the class is
    geographic: the page's own `<name>` already says a proper noun stands here."""
    entry(tmp_path, "place:uelen", status="ratified", canonical="Uelen",
          aliases=[("Uelen", True)])
    s = entities.load(tmp_path)
    src = (f'{HEAD}<p><term xml:id="t1"><name xml:lang="ckt">Uelen</name>'
           f'</term></p>{FOOT}')
    got, _applied, _ = relink.relink(src, s)
    assert '<term xml:id="t1"><rs ref="place:uelen" resp="#mz">' \
        '<name xml:lang="ckt">Uelen</name></rs></term>' in got
    assert got.count("<rs ") == 1


def test_a_form_already_inside_a_ruled_name_is_not_linked_again(tmp_path):
    """A geographic rule link is a `<name ref>`, not an `<rs>`."""
    s = store(tmp_path)
    src = (f'{HEAD}<p><name type="toponym" ref="place:markovo" resp="#mz">'
           f"Markova</name></p>{FOOT}")
    got, applied, _ = relink.relink(src, s)
    assert got == src and applied == []


def test_a_once_form_first_linked_as_a_name_is_spent(tmp_path):
    """The `once` count reads the links a page already has, under both tags."""
    s = store(tmp_path, auto="once")
    src = (f'{HEAD}<p><name type="toponym" ref="place:markovo" resp="#mz">'
           f"Markova</name> and then Markova again.</p>{FOOT}")
    got, applied, _ = relink.relink(src, s)
    assert got == src and applied == []


def test_a_bare_name_is_still_a_handle_a_reference_may_enclose(tmp_path):
    """A `<name>` without a `@ref` marks a proper noun; it is not a link."""
    entry(tmp_path, "place:uelen", status="ratified", canonical="Uelen",
          aliases=[("Uelen", True)])
    s = entities.load(tmp_path)
    src = f'{HEAD}<p><name xml:lang="ckt">Uelen</name></p>{FOOT}'
    got, applied, _ = relink.relink(src, s)
    assert '<rs ref="place:uelen" resp="#mz"><name xml:lang="ckt">Uelen' \
        "</name></rs>" in got
    assert [a["id"] for a in applied] == ["place:uelen"]


def test_a_handle_that_is_only_part_of_its_element_is_refused_with_a_row(tmp_path):
    """Enclosure needs the element's whole content to be the form; where a longer span
    ends is `generate._entity_spans`' judgement."""
    entry(tmp_path, "place:uelen", status="ratified", canonical="Uelen",
          aliases=[("Uelen", True)])
    s = entities.load(tmp_path)
    src = f'{HEAD}<p><foreign index="1">Uelen and beyond</foreign></p>{FOOT}'
    got, applied, skipped = relink.relink(src, s)
    assert got == src and applied == []
    assert [k["form"] for k in skipped] == ["Uelen"]
    assert "whole content" in skipped[0]["why"]


def test_an_unratified_entry_is_not_applied(tmp_path):
    s = store(tmp_path, status="proposed")
    got, applied, _ = relink.relink(f"{HEAD}<p>Markova</p>{FOOT}", s)
    assert applied == [] and "<rs" not in got


def test_an_auto_no_alias_is_not_applied(tmp_path):
    s = store(tmp_path, auto=False)
    _got, applied, _ = relink.relink(f"{HEAD}<p>Markova</p>{FOOT}", s)
    assert applied == []


def test_a_once_alias_takes_the_first_occurrence_and_leaves_the_rest(tmp_path):
    s = store(tmp_path, auto="once")
    got, applied, _ = relink.relink(
        f"{HEAD}<p>Markova, and again Markova, and Markova.</p>{FOOT}", s)
    assert got.count(' ref="place:markovo"') == 1 and len(applied) == 1


def test_a_once_alias_counts_the_links_the_page_already_has(tmp_path):
    """Counted over unlinked text alone, the second occurrence would read as the first
    and be linked too."""
    s = store(tmp_path, auto="once")
    src = (f'{HEAD}<p><rs ref="place:markovo" resp="#mz">Markova</rs> and '
           f"then Markova again.</p>{FOOT}")
    got, applied, _ = relink.relink(src, s)
    assert got == src and applied == []


def test_a_once_alias_sees_through_the_markup_of_an_existing_link(tmp_path):
    """The first occurrence may be a Tier-1 handle inside the reference."""
    s = store(tmp_path, auto="once")
    src = (f'{HEAD}<p><rs ref="place:markovo" resp="#mz"><name>Markova</name>'
           f"</rs> and then Markova again.</p>{FOOT}")
    _got, applied, _ = relink.relink(src, s)
    assert applied == []


def test_nothing_outside_the_body_is_touched(tmp_path):
    s = store(tmp_path)
    src = f"<TEI><teiHeader><title>Markova</title></teiHeader>{HEAD}{FOOT}</TEI>"
    got, applied, _ = relink.relink(src, s)
    assert got == src and applied == []


def test_missing_is_the_worklist_and_writes_nothing(tmp_path):
    s = store(tmp_path)
    src = f"{HEAD}<p>Markova</p>{FOOT}"
    assert [r["form"] for r in relink.missing(src, s)] == ["Markova"]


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
                        lambda ref, root=None, shared=None: called.append((root.name, ref)))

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
    assert page.read_text(encoding="utf-8") == before        # not relinked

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


def test_a_page_is_regenerated_and_not_relinked(tmp_path, monkeypatch):
    """A link added in place would stand beside the generator's comment that the entry
    is still `proposed`; `tei generate` rebuilds both."""
    from harness import relink as R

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
                        lambda ref, root=None, shared=None: called.append(ref))
    assert R.refresh_pages(tmp_path, entities.load(tmp_path),
                           ["place:markovo"]) == ["1-035"]
    assert called == ["1-035"]
    assert (d / "chukchi-1-035.xml").read_text(encoding="utf-8") == src


def test_refresh_pages_writes_nothing_when_asked_not_to(tmp_path, monkeypatch):
    from harness import relink as R

    entry(tmp_path, "place:markovo", status="ratified", canonical="Markovo",
          aliases=[("Markova", True)])
    d = tmp_path / "tei"
    d.mkdir(parents=True)
    (d / "chukchi-1-035.xml").write_text(
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body>'
        "<p>Markova</p></body></text></TEI>", encoding="utf-8")
    called = []
    monkeypatch.setattr("harness.generate.generate",
                        lambda ref, root=None, shared=None: called.append(ref))
    assert R.refresh_pages(tmp_path, entities.load(tmp_path),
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
                        lambda ref, root=None, shared=None: called.append(ref))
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
    from harness import relink as R

    entry(tmp_path, "place:markovo", status="proposed", canonical="Markovo",
          aliases=[("Markova", True)])
    _page(tmp_path, "1-021", "<p>He left Markovo in June.</p>")
    called = []
    monkeypatch.setattr(R, "refresh_pages",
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
                        lambda ref, root=None, shared=None: called.append(ref))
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
                        lambda ref, root=None, shared=None: called.append(ref))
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
    assert "pages out of date" in shown and "1-021" in shown
