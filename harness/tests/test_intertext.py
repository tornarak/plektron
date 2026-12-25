"""A page citation of another text in the workspace, linked by rule."""
from __future__ import annotations

from pathlib import Path

from harness import intertext

CITED = {"source:bogoras-1900": Path("/ws/bogoras-materials")}


def _rs(ref: str, body: str) -> str:
    return (f'<a class="rs ent" tabindex="1" href="/edition/entity/x" '
            f'data-ref="{ref}" data-type="source" title="{ref}">{body}</a>')


def _place(monkeypatch, placed: set[int]) -> None:
    monkeypatch.setattr(intertext, "folio_url", lambda t, n: (
        f"/jesup/bogoras-materials/chapter/ii/x#folio-{n}" if n in placed else None))


def test_a_page_after_a_text_linked_source_links_to_that_folio(monkeypatch):
    _place(monkeypatch, {350})
    html = _rs("source:bogoras-1900", "Bogoras, Chukchee Materials") + ", p. 350."
    out, linked, unplaced = intertext.link_citations(html, Path("."), CITED)
    assert (linked, unplaced) == (1, 0)
    assert out.endswith(', <a class="pageref intertext" target="_blank" '
                        'href="/jesup/bogoras-materials/chapter/ii/x#folio-350">p. 350</a>.')


def test_the_print_s_variants_are_read(monkeypatch):
    _place(monkeypatch, {75, 120, 33})
    for tail, n in ((", pp. 75- 76.", "75"), (",. p. 120.", "120"), (", p 33.", "33")):
        out, linked, _ = intertext.link_citations(
            _rs("source:bogoras-1900", "Chukchee Materials") + tail, Path("."), CITED)
        assert linked == 1 and f"#folio-{n}" in out


def test_a_folio_the_cited_edition_cannot_place_stays_print(monkeypatch):
    _place(monkeypatch, set())
    html = _rs("source:bogoras-1900", "Chukchee Materials") + ", p. 385."
    out, linked, unplaced = intertext.link_citations(html, Path("."), CITED)
    assert (out, linked, unplaced) == (html, 0, 1)


def test_another_source_s_page_is_not_this_text_s(monkeypatch):
    _place(monkeypatch, {762})
    html = _rs("source:schrenck", "Die Völker des Amur Landes") + ", p. 762."
    assert intertext.link_citations(html, Path("."), CITED) == (html, 0, 0)


def test_a_page_after_a_later_link_is_not_handed_to_an_earlier_source(monkeypatch):
    """The span's body holds no other link, so a lazy match cannot stretch from
    the cited source across a later link to that link's page."""
    _place(monkeypatch, {5})
    html = (_rs("source:bogoras-1900", "Chukchee Materials") + " and "
            + _rs("source:schrenck", "Schrenck") + ", p. 5.")
    assert intertext.link_citations(html, Path("."), CITED) == (html, 0, 0)


def test_a_text_link_names_a_sibling_or_nothing(tmp_path):
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "project.json").write_text(f'{{"stem": "{name}"}}')
    (tmp_path / "workspace.json").write_text("{}")
    assert intertext.target("two/n4", tmp_path / "one") == (tmp_path / "two", "n4")
    assert intertext.target("two", tmp_path / "one") == (tmp_path / "two", "")
    assert intertext.target("three", tmp_path / "one") is None


def test_a_page_in_parentheses_after_the_title_is_read(monkeypatch):
    """3-036's `my “Chukchee Materials” (p. 60)` and 1-068's `(p. 52)`."""
    _place(monkeypatch, {60, 52})
    for tail, n in (("” (p. 60), he tells", "60"), (" (p. 52), a man", "52")):
        out, linked, _ = intertext.link_citations(
            "my “" + _rs("source:bogoras-1900", "Chukchee Materials") + tail,
            Path("."), CITED)
        assert linked == 1 and f"#folio-{n}" in out
        assert f'>p. {n}</a>)' in out, "the parenthesis stays print"
